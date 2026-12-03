# Đảm bảo mọi đường vào đi qua control

## 1. Non-bypassability: control tồn tại chưa đủ, phải không thể đi vòng qua

**Non-bypassability (không thể bỏ qua cơ chế kiểm soát)** là thuộc tính kiến trúc yêu cầu mọi đường thực thi có thể dẫn đến một thao tác hoặc tài sản được bảo vệ phải đi qua **điểm thực thi kiểm soát** phù hợp. Nếu một đường vào khác cho phép truy cập tài sản mà không chịu kiểm tra tương đương, hệ thống **không đạt non-bypassability**, ngay cả khi luồng giao diện thông thường hoạt động an toàn.

Ví dụ: API Gateway kiểm tra JWT và quyền trước khi chuyển yêu cầu tới dịch vụ đơn hàng. Nhưng một workload nội bộ có thể gọi trực tiếp địa chỉ dịch vụ, bỏ qua Gateway. Nếu dịch vụ đơn hàng tin rằng “Gateway đã xác thực” và không tự kiểm tra danh tính/quyền ở boundary của mình, đường nội bộ đó có thể vượt qua toàn bộ kiểm soát. Đây là **control bypass**: không nhất thiết phá khóa mã hóa hoặc khai thác lỗ hổng phần mềm; chỉ cần tìm một con đường không đi qua guard.

Bài học **“Đảm bảo mọi đường vào đi qua control”** thuộc chương **Non-bypassability** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Mục tiêu của module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ**, thực hành xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và kiểm tra quyết định kiến trúc **trước triển khai**.

Sau bài học, người đọc có thể:

1. Phân biệt **có control**, **control có chạy trên một đường**, và **mọi đường đến tài sản đều chịu control**.
2. Lập bản đồ đầy đủ các lối vào: Internet, API nội bộ, worker, webhook, cron, công cụ quản trị, truy cập DB, object storage và đường khẩn cấp.
3. Xác định vị trí **Policy Enforcement Point (PEP)** và biện pháp hạ tầng để các đường vào không thể tự vượt qua PEP.
4. Áp dụng tư duy đồ thị để phát hiện đường đi từ tác nhân ít tin cậy tới tài sản nhạy cảm không qua guard.
5. Thiết kế kiểm tra ở nhiều ranh giới, phòng ngừa đường debug/bypass, cấu hình lỗi và quyền workload quá rộng.
6. Kiểm thử bằng thao tác thật, không chỉ kiểm tra cấu hình hay phản hồi của một endpoint.

### Một định nghĩa cần nhớ

Một control có thể **được triển khai**, **được bật** và **chạy đúng** khi người dùng đi theo UI, nhưng vẫn **bị bỏ qua** nếu đường khác thực hiện cùng hành động mà không đi qua control. Non-bypassability là thuộc tính của **mọi đường đi tới tài sản**, không phải thuộc tính của một màn hình đăng nhập hay một middleware riêng lẻ.

## 2. Quan hệ với complete mediation và reference monitor

**Complete mediation** yêu cầu mọi lần truy cập một đối tượng được bảo vệ đều được kiểm tra thẩm quyền phù hợp. **Non-bypassability** nhấn mạnh điều kiện cấu trúc để thực hiện yêu cầu đó: **không tồn tại đường thực thi cho phép vượt điểm kiểm soát**.

| Khái niệm | Câu hỏi thiết kế | Lỗi mẫu |
| --- | --- | --- |
| Complete mediation | Mỗi lần truy cập đối tượng đã được kiểm tra quyền còn hiệu lực chưa? | Chỉ kiểm tra quyền lúc đăng nhập, không kiểm tra khi đọc đơn khác |
| Non-bypassability | Có con đường nào đi tới thao tác nhạy cảm mà không gặp một PEP thích hợp không? | Đường trực tiếp tới service bỏ qua gateway |
| Tamper resistance | Tác nhân không được phép có thể sửa, tắt hoặc thay policy/PEP không? | Người dùng sửa cờ disable_auth hoặc policy trong DB |
| Least privilege | Các danh tính có phạm vi hành động nhỏ nhất cần thiết không? | Workload có tài khoản DB toàn quyền |
| Defense in depth | Nếu một lớp lỗi, còn lớp bảo vệ độc lập nào cản được tác động? | Chỉ gateway bảo vệ, DB và API nội bộ tin mọi yêu cầu |
| Fail secure | Nếu không xác minh được policy/identity, thao tác có bị chặn không? | PDP timeout thì cho qua |

Một **reference monitor** lý tưởng có các đặc tính: mọi truy cập phải được trung gian kiểm soát, không thể bị sửa trái phép và đủ nhỏ/rõ ràng để đánh giá. Trong hệ thống phân tán, không cần dồn mọi control vào một tiến trình, nhưng phải xác định **điểm chặn đáng tin trên từng đường** và ngăn các tác nhân đi vòng.

**Không nhầm control với detector.** Metrics, tracing, log hoặc IDS có thể giúp phát hiện hành vi đáng ngờ nhưng không tự ngăn thao tác. Nếu một đường đi chỉ được ghi log rồi tiếp tục thực thi không có kiểm soát, log đó không phải bằng chứng non-bypassability.

### Kiểm tra đường đi khác kiểm tra logic

Giả sử hàm authorize chính xác hoàn toàn. Một route mới gọi thẳng repository mà không gọi authorize sẽ làm non-bypassability thất bại, dù unit test của hàm authorize đạt 100%. Cần kiểm chứng cả **logic quyết định** lẫn **độ bao phủ các điểm gọi**.

## 3. Các ranh giới tin cậy và đường đi thay thế

Hãy xem nền tảng đơn hàng gồm public gateway, Orders API, Payment API, worker nhận queue, cơ sở dữ liệu, kho báo cáo và công cụ quản trị. Ngoài luồng web thông thường, tồn tại các lối khác có thể đến cùng tài sản.

~~~mermaid
flowchart LR
    WEB[Browser / Internet] -->|B1| GW[Public Gateway + auth]
    GW -->|B2| ORDER[Orders API / PEP]
    PARTNER[Payment Partner] -->|B3| WH[Webhook Receiver]
    WH --> QUEUE[(Event Queue)]
    QUEUE --> WORKER[Background Worker]
    WORKER -->|B4| ORDER
    INTERNAL[Internal Workload] -->|B5: gọi trực tiếp| ORDER
    OPS[Operator] -->|B6| ADMIN[Admin API / PEP]
    ORDER -->|B7| DB[(Orders DB)]
    ORDER -->|B8| STORAGE[(Report Storage)]
    WORKER -.->|Đường tiềm ẩn cần xét| DB
    ADMIN --> DB
~~~

Các boundary B1–B8 là nhãn minh họa trong hệ thống giả định, không phải phân loại chuẩn bắt buộc. Những câu hỏi cần trả lời:

- B1: Gateway kiểm tra được gì và có thể bị bỏ qua bằng hostname/cổng/route khác không?
- B2, B4, B5: Orders API có xác minh **nguồn workload**, danh tính người dùng được chuyển tiếp và quyền trên tài nguyên không?
- B3: Webhook được xác minh nguồn/chữ ký, loại sự kiện và nội dung nghiệp vụ trước khi tạo tác động không?
- B6: Giao diện admin và API thực thi có cùng yêu cầu phê duyệt, role và xác thực tăng cường không?
- B7: Tài khoản DB của mỗi workload có quyền truy cập đúng bảng, dòng và thao tác cần thiết không?
- B8: Liên kết báo cáo hoặc bucket có đường tải trực tiếp bỏ qua phân quyền ở API không?

### Không đồng nghĩa “nội bộ” với “được phép”

Mạng private, VPN và service mesh giảm khả năng tiếp cận nhưng không tự chứng minh quyền nghiệp vụ. Workload A bị chiếm có thể truy cập Service B nếu có route và identity phù hợp. Nếu B tin mọi request nội bộ là quản trị viên, đường đó vẫn bypass bảo vệ tài sản.

Tại mỗi boundary cần trả lời:

1. **Nguồn yêu cầu** là ai, lấy danh tính từ đâu, có chống giả mạo không?
2. **Hành động và tài nguyên** cụ thể nào chịu ảnh hưởng?
3. **Kiểm soát bắt buộc** được thực thi tại điểm nào và ai không thể tắt nó?
4. **Phụ thuộc kiểm soát lỗi** sẽ gây điều gì: Deny hay một đường cho phép thay thế?
5. **Có đường khác** từ cùng nguồn hoặc từ nguồn có thể bị kiểm soát bởi tác nhân đó không?

## 4. Dùng đồ thị để phát hiện đường bypass

Ta có thể xem kiến trúc như một đồ thị có hướng:

- **Nút (V):** actor, entry point, gateway, service, queue, worker, storage, DB và hành động đặc quyền.
- **Cạnh (E):** một thành phần có khả năng đưa yêu cầu, dữ liệu hoặc lệnh tới thành phần khác.
- **Nguồn (S):** vùng kém tin cậy hơn, nơi có tác nhân đang cần bị hạn chế.
- **Đích (T):** tài sản hoặc thao tác được bảo vệ.
- **Control/PEP (C):** điểm thực sự có thể ngăn đường đi nếu thẩm quyền không hợp lệ.

Yêu cầu có thể diễn đạt:

~~~text
Với mỗi nguồn s thuộc S, mỗi đích nhạy cảm t thuộc T:
  Mọi đường thực thi có thể đạt được từ s tới t
  đều phải đi qua một hoặc nhiều control có hiệu lực,
  đúng thẩm quyền và đúng đối tượng được bảo vệ.

BYPASS tồn tại nếu:
  Có ít nhất một đường s --> ... --> t mà không
  có control thích hợp chặn thao tác trái quyền.
~~~

Trong lý thuyết đồ thị, một nút **dominator** là nút nằm trên mọi đường từ một điểm bắt đầu xác định tới một nút đích. Tư duy dominator hữu ích để hỏi liệu gateway, PEP hoặc proxy có thực sự nằm trên **mọi đường** tới tài nguyên. Tuy nhiên, mạng thực tế có nhiều nguồn, các quyền khác nhau và các đường động: không nên áp một nút dominator duy nhất rồi kết luận mọi yêu cầu đã được **phân quyền đúng**.

Ví dụ:

~~~text
                     +--> Gateway (PEP) --> Orders API --> DB
User / Workload -----|
                     +-------------------> Orders API --> DB

Đường thứ hai bỏ qua Gateway. Nếu Orders API không có PEP,
Gateway không thể bảo vệ mọi đường đi đến DB.

Sau cải tiến:
  - Orders API xác minh danh tính nguồn và quyền theo tài nguyên;
  - mạng giới hạn các nguồn trực tiếp được phép gọi Orders API;
  - DB chỉ tin các workload có quyền tối thiểu.
~~~

Ở đây **đường không qua Gateway không tự động là lỗ hổng** nếu nó có kiểm soát thay thế đầy đủ và được cho phép có chủ đích. Lỗ hổng là đường đến tác động nhạy cảm **không chịu bất kỳ kiểm soát phù hợp nào**.

### Đánh giá theo hành động, không chỉ theo kết nối

Một PEP chặn người lạ kết nối nhưng cho tất cả tài khoản đăng nhập thực hiện **DELETE**, trong khi policy chỉ cho phép **READ**, thì đường đó **không được kiểm soát đầy đủ**. Do đó phải gắn mỗi đường với **subject–action–resource–context**, chứ không đánh dấu một route là “đã có auth”.

## 5. Danh mục các đường bypass thường gặp

| Đường vào | Vì sao dễ bị bỏ sót? | Control cần đánh giá |
| --- | --- | --- |
| Public API đi thẳng tới service qua DNS/IP nội bộ hoặc listener phụ | Review chỉ xem Gateway | Network isolation, service identity và PEP tại service |
| API version cũ hoặc route alias | Chính sách mới chỉ phủ route hiện tại | Route inventory, gateway policy, PEP theo hành động |
| Debug, health, maintenance, actuator | Được tạo để hỗ trợ vận hành | Giới hạn nội dung/truy cập, xác thực nếu nhạy cảm, tắt tính năng không cần |
| WebSocket hoặc GraphQL resolver | Chỉ xác thực handshake/root resolver | Quyền theo message, subscription, field/object |
| Batch, job và cron | Không có request từ người dùng tại thời điểm chạy | Workload identity, policy theo job, bằng chứng ủy quyền còn hiệu lực |
| Queue consumer | Tin mọi message là đã được xác minh ở producer | Xác thực provenance, schema, scope, trạng thái, idempotency |
| Webhook từ đối tác | IP hoặc nội dung có thể bị giả mạo/tái phát | Xác minh chữ ký/nguồn, chống replay, quyền nghiệp vụ |
| Truy cập DB trực tiếp | Controller kiểm tra quyền nhưng script có DB credential | IAM/DB grants, quy trình truy cập, audit, chính sách dữ liệu |
| Object storage/CDN/link tải | API tạo link có kiểm tra, bucket/link trực tiếp không giới hạn | Private object, proxy/capability có scope, thời hạn và thu hồi phù hợp |
| Công cụ quản trị/CI/CD | Có quyền ngoài luồng người dùng thông thường | Role môi trường, approval ở executor, credential và audit |
| API nội bộ hoặc tích hợp bên thứ ba | “Mạng tin cậy” bị xem thành quyền toàn hệ thống | mTLS/service identity, authz theo chức năng/tài nguyên |
| Đường dự phòng, emergency, failover | Dễ được cấu hình nới rộng để khôi phục dịch vụ | Chính sách ngoại lệ hẹp, hết hạn, giám sát, kiểm thử |
| Cache/proxy đọc dữ liệu | Cache có thể trả dữ liệu mà không gọi API được bảo vệ | Cache key theo scope, TTL, invalidation, bảo vệ dữ liệu |
| Import/upload và parser | Dữ liệu chưa tin cậy vào trực tiếp worker | Kiểm tra nguồn, định dạng, loại hành động được phép |

**Điểm chung:** tất cả các đường đi có thể tạo ra **cùng tác động** phải được đưa vào review. Nếu một thao tác được bảo vệ qua API nhưng có thể thực hiện bằng CLI, job, công cụ hỗ trợ hay database, phải đánh giá cả các đường đó.

## 6. Chọn nơi đặt PEP: kiểm soát gần tài sản mà vẫn dễ bảo trì

Không nên giải quyết bypass bằng cách chép cùng một hàm “check role” ở khắp nơi. Một mô hình tốt kết hợp **policy thống nhất** với **enforcement ở đúng biên**.

| Lớp | Nghĩa vụ có thể thực thi | Điều không thể thay thế |
| --- | --- | --- |
| Edge gateway | Xác thực token, giới hạn nguồn/route, kiểm soát lưu lượng | Không luôn biết quyền sở hữu đơn hàng hoặc các lối DB/worker |
| Service PEP | Đánh giá principal, action, resource, tenant, ngữ cảnh và policy hiện hành | Không thay thế quyền DB nếu credential bị rò rỉ |
| Queue/worker | Xác minh nguồn sự kiện, quyền thực thi, hạn, chống lặp | Không tin rằng producer luôn kiểm tra đúng |
| DB/data layer | Quyền tài khoản, giới hạn đọc/ghi, row-level policy nếu có | Không tự kiểm soát mọi tác động sang đối tác thanh toán |
| Object storage | Chặn public ngoài chủ đích, xác minh quyền hoặc capability tải | Không tin việc URL đã được cấp từ ứng dụng nếu scope sai |
| Cloud/IAM/service mesh | Phân tách workload, mạng, secret và môi trường | Không tự biết nghiệp vụ hoàn tiền nào hợp lệ |
| Admin executor | Kiểm tra quyền, approval workflow, phiên bản payload | Không tin chỉ vào nút duyệt trên giao diện |

Một lựa chọn phổ biến là **một policy engine chung và các PEP bắt buộc tại service**. Engine quyết định nhưng không tự chặn hành động; PEP phải từ chối khi không có Permit hợp lệ. Dù vậy, cần kiểm tra **tính độc lập của các đường**: một request nội bộ đi thẳng service vẫn phải gặp PEP hoặc một cơ chế tương đương.

### Không cho tác nhân tắt hoặc sửa control

Non-bypassability còn phụ thuộc **quyền thay đổi đường thực thi**. Nếu người dùng có thể bật flag bỏ xác thực, mở thêm listener, sửa gateway policy hoặc dùng credential DB toàn quyền, họ có thể tạo bypass mới.

Biện pháp thường cần:

1. Tách quyền **quản trị policy** khỏi quyền **gọi nghiệp vụ**.
2. Kiểm tra schema/bất biến cấu hình lúc khởi động và reload; từ chối cờ bypass trái quy định ở production.
3. Giới hạn ai được tạo ingress, load balancer, route quản trị và quyền secret; review qua IaC/pipeline.
4. Dùng danh tính workload riêng và quyền tối thiểu; không dùng một tài khoản DB/secret cho mọi service.
5. Lưu phiên bản và dấu vết thay đổi policy, đường mạng, admission rules và cấu hình runtime.
6. Cô lập debug/test interface, xóa route lỗi thời, giới hạn môi trường và thời hạn của ngoại lệ.

**Một control bị vô hiệu hóa từ chính đường quản lý của nó cũng là bypass.** Vì vậy cần xét cả control plane, không chỉ lưu lượng người dùng.

## 7. Mặc định an toàn khi một đường chưa có policy

Thêm route, job hoặc listener mới là lúc dễ tạo đường đi thiếu guard. Một chính sách **deny by default** nên bảo đảm đường chưa được khai báo hoặc chưa có quy tắc không tự trở thành public.

~~~text
Yêu cầu đến entry point mới
  -> Xác minh nguồn và principal
  -> Xác định action, resource, tenant, context từ nguồn đáng tin
  -> Tìm policy áp dụng và đánh giá quyền hiện hành
  -> Chỉ kết quả Permit hợp lệ mới cho phép
  -> Thực thi nghĩa vụ bắt buộc và kiểm tra bất biến nghiệp vụ
  -> Thao tác có tác động thật được thực hiện

Không có policy / thiếu thuộc tính / PDP lỗi:
  -> Không thực hiện hành động được bảo vệ
  -> Ghi lỗi có cấu trúc và cảnh báo phù hợp
~~~

Với route công khai, trạng thái “public” nên là **quyết định tường minh**: giới hạn dữ liệu có thể trả, method, nội dung an toàn, kiểm soát chống lạm dụng và lý do nghiệp vụ. Không suy ra public chỉ vì route chưa được gắn policy.

**Fail secure không có nghĩa mọi yêu cầu đều trả 403.** Thiếu danh tính có thể trả 401; không đủ quyền là 403; hệ thống policy không khả dụng có thể trả 503; lựa chọn 404 có thể phù hợp để tránh tiết lộ sự tồn tại đối tượng. Điều bất biến là **không có tác động trái quyền khi thiếu bằng chứng**.

## 8. Tình huống kiến trúc: Gateway bảo vệ, service lại có đường đi tắt

### Thiết kế có lỗi

Một API hoàn tiền chỉ nhận request từ Gateway trên đường bình thường. Gateway xác thực JWT và kiểm tra một role. Service đơn hàng có hai đường gọi:

~~~text
Internet → API Gateway [check role] → Order Service → Payment API

Internal workload ─────────────────→ Order Service → Payment API
~~~

Nhóm phát triển cho rằng Order Service không cần kiểm tra quyền vì “mọi yêu cầu đều qua Gateway”. Nhưng sơ đồ cho thấy tiền đề đó **sai**. Nếu một workload có thể gửi order_id và số tiền đến Order Service, service có thể phát lệnh thanh toán mà không biết người nào được phép hoàn, đơn thuộc tenant nào hoặc trạng thái đã cho phép hay chưa.

Mẫu mã nguy hiểm:

~~~python
# SAI: role được gửi trong header dễ bị giả nếu service có đường
# gọi trực tiếp hoặc gateway không loại bỏ header từ client.
def refund(request):
    if request.headers.get("X-User-Role") == "support":
        return payment_client.refund(
            request.json["order_id"],
            request.json["amount"],
        )
    return forbidden()
~~~

Một header do client gửi **không phải bằng chứng danh tính đáng tin**. Kể cả header được Gateway gắn thêm, cần chứng minh chỉ Gateway được phép gửi và có cơ chế chống giả mạo trên đường chuyển tiếp. Để phòng vệ chiều sâu, nên kiểm tra quyền theo tài nguyên ngay nơi thực hiện nghiệp vụ.

### Kiến trúc cải tiến

~~~mermaid
flowchart TD
    EXT[Internet] --> GW[Gateway: authn + route policies]
    INT[Workload được phép] --> MESH[Service identity / network policy]
    GW --> ORD[Order Service]
    MESH --> ORD
    ORD --> GUARD{PEP: Permit cho actor-action-order?}
    GUARD -->|Không / lỗi| STOP[Từ chối, không phát side effect]
    GUARD -->|Permit hợp lệ| INV[Kiểm tra tenant + trạng thái + hạn mức]
    INV -->|Không đạt| STOP
    INV -->|Đạt| TX[Transaction / idempotency]
    TX --> PAY[Payment API]
    TX --> DB[(Orders DB với quyền workload tối thiểu)]
~~~

Ở đây một request đi qua Gateway hay luồng nội bộ đều đến **cùng PEP nghiệp vụ** trước khi có thể tạo tác động. Service identity và chính sách mạng giới hạn **ai gọi được service**, còn PEP nghiệp vụ kiểm soát **ai được làm gì trên đối tượng nào**.

### Giả mã một điểm chặn trong service

~~~python
def authorize_refund_and_execute(caller, order_id, amount):
    # caller phải được tạo từ cơ chế xác thực đáng tin, không từ
    # header tùy ý hoặc user_id client tự khai.
    if caller is None or not caller.authenticated:
        return unauthorized()

    order = repository.load_order(order_id)
    if order is None or not caller.can_act_for(order.tenant_id):
        return deny_without_side_effect()
    if not isinstance(amount, int) or amount <= 0:
        return deny_without_side_effect()

    try:
        decision = policy.evaluate(
            subject=caller.subject_id,
            action="orders.refund",
            resource_id=order.id,
            context={
                "tenant": order.tenant_id,
                "amount": amount,
                "state": order.state,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()

    if not valid_permit(decision, caller, order, amount):
        return deny_without_side_effect()

    # Điểm thực thi cuối xác minh lại trạng thái và giới hạn
    # trong cơ chế transaction/idempotency phù hợp.
    return refund_transaction_with_guards(
        actor=caller.subject_id,
        order=order,
        amount=amount,
    )
~~~

Giả mã cố ý không triển khai hàm xác thực hoặc giao dịch; chúng cần được xây dựng, kiểm thử trong môi trường thực. Điểm quan trọng là **không có nhánh đi tới Payment API nếu chưa đáp ứng đủ điều kiện**. Một response 403 không chứng minh an toàn nếu hệ thống đã tạo event hoàn tiền hoặc sửa DB trước khi phát hiện lỗi.

### Không chỉ dựa vào middleware

Middleware kiểm tra trước controller có thể hữu ích, nhưng một công việc nền gọi thẳng tầng service/repository, một route debug hoặc một executor độc lập có thể không dùng middleware đó. Nếu chỉ có một PEP ở middleware, cần chứng minh mọi entry point thật sự bị buộc đi qua nó. Nếu không thể chứng minh, đặt guard tại **hàm nghiệp vụ không thể bỏ qua** hoặc dùng thêm kiểm soát ở dữ liệu/đích thực thi.

## 9. Đường gián tiếp qua queue, event và batch

Một ứng dụng có thể xác minh người gọi khi đưa yêu cầu vào queue, nhưng worker xử lý sau vài phút hoặc vài giờ. Khi đó **queue là một boundary riêng**:

- Message có thể bị gửi bởi nhà sản xuất khác.
- Quyền người tạo job có thể bị thu hồi.
- Tài nguyên có thể đổi tenant, trạng thái hoặc owner.
- Worker có thể chạy bằng tài khoản dịch vụ rộng hơn người yêu cầu.
- Event có thể được gửi trùng hoặc đến sai thứ tự.

Nếu worker chỉ đọc message rồi thực hiện, việc kiểm tra ở producer **không tự bảo đảm** rằng tác động tại worker hợp lệ.

~~~python
# SAI: tin payload message mà không chứng minh nguồn, thẩm quyền.
def export_consumer(message):
    if message["approved"]:
        create_customer_export(message["tenant_id"])

# Hướng triển khai cần đánh giá:
def export_consumer(message, workload):
    command = verify_message_origin_and_schema(message)
    if command is None:
        return reject_without_export()

    job = trusted_job_repository.get(command.job_id)
    if not job or job.state != "Approved":
        return reject_without_export()
    if job.version != command.job_version:
        return reject_without_export()

    try:
        allowed = authorization.valid_execution_authority(
            executor=workload,
            requester=job.requester,
            action="customers.export",
            resource_scope=job.scope,
            approved_version=job.version,
        )
    except (TimeoutError, ConnectionError):
        return retry_or_block_without_export()

    if not allowed:
        return reject_without_export()
    return export_with_current_scope_and_idempotency(job)
~~~

Đây là giả mã mô tả **đường kiểm tra cần tồn tại**, không phải quy định mọi job phải hỏi lại quyền của người yêu cầu. Nếu nghiệp vụ cần một công việc tiếp tục sau khi người yêu cầu rời tổ chức, có thể dùng **bằng chứng ủy quyền giao dịch** do hệ thống cấp với đúng scope, hạn, trạng thái và điều kiện thu hồi. Quyết định phải được thiết kế trước, không dùng cờ approved do producer tùy ý đặt.

### Những trường hợp cần xem riêng

| Luồng | Nguy cơ bypass | Bảo vệ tối thiểu cần phân tích |
| --- | --- | --- |
| Hàng đợi thanh toán | Producer khác gửi event giống “đã trả tiền” | Danh tính producer, chữ ký/tính toàn vẹn nếu cần, kiểm tra giao dịch và replay |
| Batch export | Job được xếp trước khi user bị thu hồi quyền | Thời điểm quyền có hiệu lực, scope và thời hạn của bằng chứng ủy quyền |
| Scheduled admin job | Cron chạy bằng service account admin | Identity riêng, tác vụ cố định, giới hạn môi trường và audit |
| Retry/DLQ replay | Event lỗi được đưa chạy lại sau khi policy thay đổi | Kiểm tra phiên bản, trạng thái và idempotency khi tái thực thi |
| Bulk update | Kiểm tra quyền một đối tượng rồi cập nhật cả danh sách | Bảo đảm mọi đối tượng trong batch đều nằm trong phạm vi quyền |
| Event từ tích hợp bên ngoài | Receiver xác minh webhook nhưng consumer không kiểm tra ngữ nghĩa | Xác minh sự kiện, quyền, nguồn và bất biến tại tác động cuối |

**Phân quyền của account worker** cần được thu hẹp. Dù message giả vượt qua được kiểm tra ứng dụng, tài khoản worker không nên có quyền toàn bộ dữ liệu/secret ngoài chức năng của mình.

## 10. Các đường trực tiếp tới dữ liệu, tệp và secret

Một API có guard chặt nhưng **tài sản có đường truy cập độc lập** thì control ở API không thể bao phủ đường đó.

### Cơ sở dữ liệu

Ví dụ, Orders API kiểm tra tenant trước khi truy vấn nhưng tài khoản tích hợp của nhóm báo cáo có quyền SELECT toàn bộ bảng orders qua kết nối DB trực tiếp. Nếu nhóm chưa xét đường này, một người đủ quyền dùng tài khoản tích hợp có thể lấy dữ liệu ngoài phạm vi API.

Các câu hỏi cần kiểm tra:

1. Ai có thể kết nối DB qua mạng? Qua cổng nào và từ workload/máy quản trị nào?
2. Tài khoản DB có quyền gì trên bảng, schema, tenant, thủ tục và chức năng export?
3. Có credential dùng chung, tài khoản quản trị hoặc truy cập tạm không được quản lý vòng đời?
4. Quyền truy cập dữ liệu cần nằm ở API, ở DB RLS hay phối hợp các tầng nào?
5. Tài khoản có quyền sửa chính sách dữ liệu hoặc vô hiệu hóa RLS có được kiểm soát riêng không?

Quyền DB tối thiểu, điều kiện dữ liệu đáng tin, audit và kiểm soát mạng có thể giảm đường bypass. **Row-level security** hữu ích khi được triển khai đúng, nhưng phải xét tài khoản/role có thể bypass RLS, session context và đường quản trị. Không tự kết luận “có RLS” là đủ.

### Object storage và liên kết tải

Với báo cáo khách hàng, API có thể yêu cầu quyền và sau đó tạo một link tới file. Nhưng nếu bucket public, URL bearer tồn tại vô hạn hoặc CDN cache bỏ qua scope, **đường download có thể bypass API**.

Các phương án:

- Giữ object private, tải qua **proxy kiểm tra quyền cho từng lần** khi yêu cầu thu hồi nhanh.
- Dùng **URL ký/capability** có phạm vi file, hành động, hạn và điều kiện phù hợp với mức nhạy cảm.
- Ràng buộc đối tượng nhận hoặc chính sách thu hồi nếu yêu cầu; với URL bearer thuần túy, người có URL có thể chia sẻ lại.
- Hạn chế thời gian lưu tệp, quyền đọc bucket, public access và đường cache; rà soát khả năng tải khi đường phát hành đã bị vô hiệu.

**Một URL ký còn hạn cũng là một bằng chứng thẩm quyền**, nhưng mức độ thu hồi của nó có thể khác session trực tuyến. Đừng hứa rằng xóa quyền ở API sẽ vô hiệu ngay URL đã ký nếu đường tải không kiểm tra lại chính sách.

### Secret và credential

Khi workload chỉ cần đọc secret của payment provider nhưng có quyền đọc toàn kho secret, một service bị chiếm có thể lấy khóa của dịch vụ khác. Cần phân quyền theo identity của workload và secret cụ thể. Đường truy cập secret của công cụ quản trị, CI/CD và người vận hành cũng cần kiểm tra, không chỉ luồng runtime.

**Tránh một credential “master” cho mọi dịch vụ.** Dù ứng dụng sử dụng PEP chính xác, credential có quyền quá rộng có thể cho phép một đường thao tác không qua PEP.

## 11. Đường quản trị, break-glass và triển khai: không được là bypass vô hạn

Luồng quản trị thường cần quyền mạnh hơn người dùng phổ thông. Một quản trị viên có thể phải gỡ sự cố, thay policy, khôi phục DB, điều chỉnh mạng hoặc triển khai bản sửa lỗi. Nhưng không nên coi mọi đường admin là ngoại lệ không bị kiểm tra.

| Đường quản trị | Rủi ro | Yêu cầu cần đánh giá |
| --- | --- | --- |
| Console production | Public hoặc VPN quá rộng | Mạng quản trị, xác thực mạnh, role theo hành động |
| Deployment pipeline | Người có quyền code tự triển khai thay policy | Phân tách quyền viết, duyệt, thực thi; audit; giới hạn environment |
| Debug endpoint | Tự tắt auth để chẩn đoán | Vô hiệu ở production nếu không cần, không cấp bypass vĩnh viễn |
| DB maintenance | Script truy cập trực tiếp dữ liệu | Quyền DB tối thiểu theo việc, approval và nhật ký |
| Feature flag bảo mật | Thiếu flag tự hiểu là “off security” | Schema/bất biến bắt buộc, thay đổi được duyệt |
| Break-glass | Truy cập khẩn cấp không hạn | Phạm vi hẹp, người chịu trách nhiệm, hết hạn, giám sát và hậu kiểm |
| Công cụ support “login as” | Impersonation để vượt phân quyền | Danh tính thực + người được đại diện, kiểm tra quyền và audit |

**Break-glass không đồng nghĩa bypass có thể tùy tiện bật.** Nó là một **đường truy cập riêng có control** được thiết kế trước, với mục đích, điều kiện kích hoạt, thẩm quyền, phạm vi, giới hạn thời gian, cảnh báo và điều tra sau sử dụng. Nếu thao tác khẩn cấp không thể chờ cùng workflow thông thường, cần một workflow khác có kiểm soát thay thế, không phải cờ disable_all_security.

### Ghi nhận quyền thay đổi control

Hệ thống có thể có đường vào “đúng” tại thời điểm review, nhưng sau deploy ai đó mở cổng mới hoặc thêm một route debug. Vì thế phải bảo vệ khả năng thay đổi chính bản đồ đường đi:

- Version và phê duyệt thay đổi ingress, route, firewall, IAM, admission policy.
- Phát hiện drift giữa IaC được duyệt và trạng thái runtime.
- Chặn việc tạo endpoint public nhạy cảm không có owner và policy.
- Ngăn các thay đổi trong pipeline bị bỏ review theo nhánh ngoại lệ.
- Không cho người tự cấp quyền bằng cách sửa chính sách rồi tự phê duyệt nếu SoD yêu cầu độc lập.

## 12. Đo “coverage” và giới hạn của chỉ số

Để quản lý non-bypassability, nhóm có thể lập **bảng đường truy cập tới tài sản** và đánh dấu:

| Trường | Nội dung |
| --- | --- |
| source_actor / source_zone | Nguồn cụ thể, ví dụ Internet anonymous, support, worker A |
| entry_point | Method/route, queue topic, listener, admin CLI, DB connection |
| target_resource / action | Tài sản và thao tác nhạy cảm có thể đạt |
| boundary | Vùng nguồn–đích và giả định tin cậy |
| enforcement_point | PEP hoặc kiểm soát tương đương chặn tác động |
| policy_basis | Subject/action/resource/context và phiên bản policy |
| failure_behavior | Không có quyền, lỗi thuộc tính, timeout dẫn đến gì |
| bypass_candidates | Alternate ingress, direct endpoint, account phụ, debug path |
| verified_evidence | Đo trạng thái, route, quyền runtime và thử truy cập được phép |
| status / owner | Verified, Needs Review, Unresolved; người chịu trách nhiệm |

Một chỉ số nội bộ có thể là:

~~~text
Known_path_mediation_coverage =
    verified_protected_paths / all_known_sensitive_paths * 100%
    (nếu mẫu số > 0)

Unresolved_sensitive_paths =
    số đường tới tài sản nhạy cảm chưa kiểm chứng điểm chặn
~~~

Đây **không phải chứng minh toán học toàn bộ hệ thống**. Mẫu số chỉ gồm đường đã tìm thấy; nếu một endpoint debug, route IPv6 hoặc DB credential chưa được phát hiện, “100% coverage” vẫn có thể đánh lừa. Hãy kết hợp kiểm kê từ **IaC, runtime, gateway, network, IAM, queue, DB, code entry point và chủ hệ thống**, và lưu bằng chứng/giới hạn của phép đo.

**Với mỗi đường, chữ Verified phải có ý nghĩa:** đã xác minh control thực sự chặn thao tác trái quyền từ nguồn tương ứng, chứ không chỉ thấy tên middleware trong mã hoặc policy xuất hiện trong cấu hình.

## 13. Quy trình rà soát non-bypassability trước khi phát hành

Một cuộc review hiệu quả không chỉ hỏi “có IAM/WAF không?”, mà lần theo **mọi con đường có thể tạo tác động lên tài sản**. Quy trình đề xuất:

1. **Chọn tài sản và thao tác:** dữ liệu khách, đơn hàng, thanh toán, secret, policy production, báo cáo xuất hoặc quyền quản trị. Ưu tiên tài sản nhạy cảm và tác động không thể dễ dàng hoàn tác.
2. **Liệt kê tác nhân có thể xuất hiện:** anonymous, user đã đăng nhập, partner, workload, operator, CI/CD, service account, account bị vô hiệu, user khác tenant.
3. **Lập bản đồ đường đi thực tế:** từ hostname/ingress tới route, service, queue/cron, DB, storage, admin API và hệ thống ngoài; bổ sung đường dự phòng và cổng thử nghiệm.
4. **Xác định bất biến:** ai được làm gì, trên đối tượng nào, trong điều kiện nào; khi thiếu policy, danh tính hoặc trạng thái thì không được làm gì.
5. **Đặt và kiểm tra PEP:** có guard phù hợp với hành động/tài nguyên ở mỗi đường, cả khi đi thẳng service hoặc truy cập storage/DB ngoài API.
6. **Đánh giá khả năng bypass control:** ai có quyền sửa policy, config, route, credential, code triển khai hoặc bật flag? Có cách impersonate actor khác không?
7. **Kiểm tra hành vi lỗi:** timeout, mất PDP, policy chưa tải, source identity không hợp lệ, cache stale, event replay, cập nhật đồng thời và thay đổi trạng thái.
8. **Thử từ nhiều phía boundary:** request qua Gateway, gọi service trực tiếp từ workload được phép kiểm thử, job, admin CLI, storage URL và kết nối DB theo phạm vi được ủy quyền.
9. **Xác minh side effect:** response, bản ghi DB, payment event, file export, audit, lệnh queue và trạng thái workflow.
10. **Lưu bằng chứng, quyết định và owner:** kịch bản đã thử, nơi chưa kiểm chứng, rủi ro tồn dư, thời điểm đo, phiên bản config và điều kiện release.

### Tư duy “tìm đường ngắn nhất”

Thay vì kiểm thử lại đường thông thường quá nhiều, hãy thử cố định mục tiêu: **tài sản X bị thay đổi trái quyền**. Liệt kê mọi hướng có thể đến đó: controller, worker, CLI, DB, object API, admin action và đối tác; tìm **đường ít control nhất**. Đây là bài tập phân tích kiến trúc và kiểm thử trong hệ thống được phép, không phải hướng dẫn truy cập hệ thống không thuộc quyền quản lý.

### Chứng minh bằng bất biến thay vì vị trí lớp bảo vệ

Với thao tác hoàn tiền:

> Bất kể yêu cầu được phát từ Gateway, workload nội bộ hay job được phép, không có lệnh hoàn tiền nào được gửi nếu không có thẩm quyền đúng đơn/tenant, số tiền và trạng thái, đồng thời không có thực thi lặp vượt quy tắc.

Với export:

> Không có đường API, worker, object storage, support tool hoặc DB nào trả dữ liệu vượt phạm vi đã phê duyệt chỉ vì một đường không đi qua middleware web.

Đây là các điều kiện **có thể quan sát và kiểm thử**, thay vì khẩu hiệu “đã bật security”.

## 14. Ma trận kiểm thử đường bypass

Các ca dưới đây cần được điều chỉnh cho sản phẩm thật. Kiểm thử từ đúng vùng nguồn, với tài khoản và tài nguyên giả lập được phép. Không coi kiểm thử 401/403 ở Gateway là đủ để khẳng định service/storage/DB an toàn.

| Mã | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| N01 | User hợp lệ gọi API đúng đơn của mình qua Gateway | Thực hiện đúng hành động trong scope đã cấp |
| N02 | User đã đăng nhập gọi đơn khác tenant | Không trả thông tin hoặc tạo side effect trái quyền |
| N03 | Đổi method từ GET sang DELETE trên cùng resource | Quyền Read không bị tái dùng cho Delete |
| N04 | Gọi trực tiếp Orders API từ workload thử nghiệm, bỏ qua Gateway | Không bỏ qua PEP; chỉ identity/hành động hợp lệ mới được phép |
| N05 | Địa chỉ IP/hostname alias tới service | Không có đường trái quyền ngoài route được duyệt |
| N06 | Route API version cũ hoặc endpoint legacy | Có kiểm soát tương đương hoặc bị gỡ/đóng |
| N07 | Gửi header tự khai X-User-Role, tenant hoặc identity | Không tin dữ liệu giả mạo để cấp quyền |
| N08 | Truy cập debug, actuator hoặc maintenance endpoint trong production | Không có chức năng quản trị nhạy cảm công khai/bypass |
| N09 | Worker xử lý message không rõ provenance hoặc sai schema | Không phát tác động nghiệp vụ |
| N10 | Message hợp lệ nhưng quyền hoặc job đã hết hiệu lực | Không thực thi ngoài mô hình ủy quyền đã duyệt |
| N11 | Queue replay một event nhạy cảm | Không có tác động lặp trái quy tắc |
| N12 | Webhook có chữ ký sai, loại sự kiện lạ hoặc replay | Không cập nhật trạng thái tin cậy chỉ dựa vào payload |
| N13 | Batch gồm tài nguyên hợp lệ và khác tenant | Không thao tác lên đối tượng trái quyền |
| N14 | GraphQL resolver con trả field nhạy cảm | Không lộ field vì chỉ root resolver có auth |
| N15 | WebSocket kết nối đã xác thực nhưng subscribe topic không có quyền | Mỗi subscription/message chịu kiểm soát phù hợp |
| N16 | Object storage URL trỏ sai file hoặc hết hạn | Không tải được dữ liệu ngoài scope/hiệu lực |
| N17 | Bucket hoặc CDN có đường public ngoài API bảo vệ | Không có quyền đọc dữ liệu nhạy cảm trực tiếp |
| N18 | Tài khoản service gọi DB trực tiếp ngoài quyền cần thiết | DB/IAM chặn thao tác ngoài scope |
| N19 | Quyền workload bị thu hồi nhưng credential/cache vẫn còn | Thao tác đáp ứng giới hạn thu hồi được phê duyệt |
| N20 | PDP timeout/NotApplicable/Indeterminate | Không suy diễn thành Permit; không side effect |
| N21 | Security config hoặc key thiếu khi start/reload | Không bật route bảo vệ trong trạng thái không an toàn |
| N22 | Admin gọi executor trực tiếp, không qua UI phê duyệt | Executor kiểm tra quyền/quorum/payload đã duyệt |
| N23 | Feature flag/debug override được bật trái policy | Cấu hình bị từ chối hoặc chặn đường bypass |
| N24 | Một API/ingress mới được thêm nhưng chưa khai báo policy | Không tự mở quyền; review/pipeline phát hiện |
| N25 | Hai request đồng thời thay trạng thái tài nguyên | Không lợi dụng thời gian giữa check và use để vượt bất biến |
| N26 | Một approval hết hạn vẫn còn trong queue | Không thực thi bằng quyết định cũ ngoài hiệu lực |
| N27 | Lỗi audit bắt buộc hoặc kho trạng thái workflow | Không chạy tác vụ nhạy cảm khi không thể đáp ứng nghĩa vụ bắt buộc |
| N28 | Tình huống khẩn cấp kích hoạt break-glass | Chỉ hành động, chủ thể, thời hạn, phạm vi đã duyệt được phép |
| N29 | Khác biệt IPv4/IPv6, VPN hoặc đường mạng quản trị | Không có lối vào không kiểm soát ở stack/zone thuộc phạm vi |
| N30 | Hệ thống đích đã xử lý nhưng worker mất phản hồi | Retry/đối soát không tạo tác động trái quyền hoặc trùng |

**Bằng chứng phải quan sát nơi xảy ra tác động.** Với refund, kiểm tra trạng thái đơn và lệnh gửi payment provider. Với export, kiểm tra file, đường tải, quyền đọc bucket và audit. Với policy admin, kiểm tra policy version đã được deploy. Không được kết luận an toàn chỉ vì API trả HTTP 403 sau khi gửi lệnh vào queue.

### Kiểm thử âm và kiểm thử đa đường

Nên chạy cùng một **ý định trái quyền** qua các đường khác nhau:

~~~text
Ý định: tài khoản support A muốn xuất hồ sơ tenant B.

Đường 1: Public API export             -> phải bị chặn.
Đường 2: Internal service API          -> phải bị chặn.
Đường 3: Tạo/sửa yêu cầu batch job     -> phải bị chặn.
Đường 4: Queue consumer thực thi       -> phải bị chặn.
Đường 5: URL tải từ object storage    -> không được trả file.
Đường 6: DB/reporting account          -> không có quyền đọc ngoài scope.
Đường 7: Admin hoặc support tool       -> không tự cấp đường vượt quy tắc.
~~~

Không phải mọi đường đều cần cùng một cơ chế. Mỗi đường có thể có kiểm soát riêng (ví dụ object capability, DB grants, PEP nghiệp vụ), nhưng mục tiêu là **không có đường thực hiện hành động trái quyền**. Nếu một đường không liên quan tới tài sản trong kiến trúc thực, có thể ghi rõ **not applicable** và lý do.

## 15. Bài thực hành: loại bỏ lối tắt của hệ thống báo cáo đa tenant

### Bối cảnh

Một sản phẩm phục vụ các doanh nghiệp khác nhau có các thành phần:

- Web app → Gateway → Orders API; Gateway kiểm tra JWT.
- Orders API gọi Reports service để tạo báo cáo khách hàng.
- Reports service sử dụng một bucket private cho báo cáo mới, nhưng bucket cũ còn đường public để hỗ trợ đối tác.
- Export worker nhận lệnh từ queue. Một producer nội bộ có thể gửi message trực tiếp tới queue.
- Nhân viên support dùng một công cụ quản trị gọi Reports service qua địa chỉ internal, không qua Gateway.
- Một role DB cũ cho phép SELECT dữ liệu khách hàng của nhiều tenant.
- Khi dịch vụ phân quyền timeout, đường export cũ chuyển sang “allow để tránh gián đoạn”.
- Một endpoint debug nội bộ đang chứa chức năng tạo export không có người phê duyệt rõ.

Nhóm kiến trúc muốn giảm độ phức tạp bằng cách **chỉ giữ kiểm tra quyền ở Gateway** và cho mọi đường khác tin rằng request đã được kiểm soát.

### Nhiệm vụ

1. **Định nghĩa tài sản và bất biến:** ví dụ không lộ báo cáo khác tenant, không tạo export khi thiếu quyền, không cấp dữ liệu nhạy cảm qua công cụ nội bộ ngoài policy.
2. **Vẽ đồ thị đường đi:** nguồn Internet, workload nội bộ, support tool, worker/queue, admin và DB tới các đích Orders, Reports, bucket và dữ liệu khách hàng.
3. **Tìm đường bypass:** liệt kê ít nhất sáu đường bỏ qua Gateway và nêu loại control còn thiếu trên từng đường.
4. **Đặt PEP thích hợp:** đề xuất kiểm soát ở Orders API, Reports service, queue worker, storage và DB; giải thích boundary nào không được chỉ dựa vào xác thực Gateway.
5. **Thiết kế danh tính nguồn:** làm sao Reports service biết tác nhân thật, workload gọi, tenant được phép và không tin header giả mạo?
6. **Xử lý dữ liệu bất đồng bộ:** cách gắn request/job với tài nguyên, scope, hạn và quyền/bằng chứng ủy quyền; điều gì xảy ra nếu policy thay đổi trước khi worker chạy?
7. **Phòng vệ chiều sâu:** giới hạn quyền service account, role DB, bucket, route debug và quyền thay đổi policy.
8. **Xử lý lỗi:** thay fallback allow bằng không thực hiện export, phát lỗi/cảnh báo và chế độ suy giảm đã được duyệt.
9. **Lập bộ kiểm thử:** ít nhất mười tình huống, gồm direct API, queue giả/replay, bucket cũ, DB role, khác tenant, timeout PDP và debug endpoint.
10. **Đánh giá kiến trúc:** ghi tradeoff giữa latency, vận hành, khả năng phục hồi, độ phức tạp và bề mặt tấn công; lập ADR ngắn.

### Gợi ý đầu ra: bảng đường đi và điểm chặn

| Nguồn → Đích | Bypass tiềm ẩn | Kiểm soát đề xuất | Bằng chứng |
| --- | --- | --- | --- |
| Web → Gateway → Orders API | Route cũ/thiếu policy | Gateway + PEP theo resource tại API | Cross-tenant bị từ chối |
| Support tool → Reports service | Bỏ qua Gateway | Danh tính service/operator, authz theo scope tại Reports | Tool không thể export ngoài phân công |
| Queue → Export worker | Message giả hoặc quyền cũ | Verify provenance, trạng thái job và quyền/bằng chứng còn hiệu lực | Không tạo file khi job sai |
| Browser → Legacy bucket | Không qua API | Bucket private hoặc capability tải có phạm vi/thời hạn | URL trực tiếp trái quyền không đọc được |
| Workload → DB | Role DB quá rộng | Grant tối thiểu và kiểm soát dữ liệu | Workload khác tenant bị từ chối |
| Operator → Debug endpoint | Bỏ workflow và chính sách | Tắt/giới hạn debug, không cấp bypass | Không tạo export bằng debug |
| Orders → Authorization service | Timeout chuyển allow | Chỉ Permit hợp lệ mới được xử lý | Policy lỗi không tạo file |

**Tiêu chí đạt:** bài làm không chỉ ghi rằng hệ thống “có auth” mà xác định **mỗi đường tới tài sản đã bị một guard phù hợp chặn trước tác động**. Đường chưa thể kiểm chứng có owner và kế hoạch xử lý; đường bị gỡ phải có bằng chứng runtime; đường còn hợp lệ giữ chức năng đúng phạm vi.

## 16. Mẫu quyết định kiến trúc (ADR)

~~~text
ADR-SEC-NONBYPASS-01 — Bảo vệ mọi đường truy cập báo cáo khách hàng

Bối cảnh:
  Gateway đã có auth nhưng Reports, queue, bucket và DB còn đường tắt.
Tài sản:
  Báo cáo khách hàng, dữ liệu đơn hàng nhiều tenant và quyền production.
Ranh giới tin cậy:
  Internet -> Gateway; Gateway -> Services; Internal -> Reports;
  Queue -> Worker; Services -> DB/Storage; Operator -> Admin.
Bất biến:
  Không export/read ngoài tenant và scope được cấp;
  không có side effect khi thiếu Permit; không tái dùng job hết hiệu lực.
Phương án:
  A. Chỉ dùng Gateway làm điểm kiểm soát.
  B. Đặt PEP tùy tiện riêng tại từng entry point.
  C. Dùng policy chung với PEP bắt buộc tại business execution boundary,
     kết hợp IAM, network, queue provenance và storage controls.
Quyết định:
  Chọn C. Mọi đường tới Reports phải xác minh danh tính/ủy quyền hợp lệ.
  Worker kiểm tra nguồn và trạng thái khi xử lý.
  Bucket legacy không còn public; DB dùng quyền workload tối thiểu.
  Debug và API cũ bị gỡ hoặc bảo vệ theo policy hiện hành.
  Khi policy không khả dụng: không tạo báo cáo bảo vệ.
Đánh đổi:
  Tăng chi phí kiểm tra quyền tại service/worker;
  yêu cầu quản lý secret, phiên bản policy và thời hạn capability.
Rủi ro còn lại:
  Quyền thu hồi chậm, nguồn danh tính sai, legacy route bị bỏ sót,
  cache không nhất quán, dữ liệu đã tải về không thể luôn xóa từ xa.
Bằng chứng:
  Đồ thị đường đi; danh mục ingress/runtime/IAM;
  ma trận N01-N30; thử trực tiếp service, queue, bucket, DB;
  kết quả tác động DB/file/export, audit và config version.
Chủ sở hữu:
  Chủ ứng dụng, data owner, IAM/Security, platform và vận hành.
Điều kiện phát hành:
  Không còn đường tạo export trái quyền trong phạm vi kiểm thử;
  luồng hợp lệ chạy; không có lối quản trị/bypass ngoài phê duyệt.
~~~

**Mẫu ADR không phải bằng chứng tự thân.** Trước phát hành, cần thay các giả định bằng thông tin hệ thống thật, giải thích giới hạn của phép đo và dẫn tới kết quả kiểm thử có thể kiểm chứng.

## 17. Checklist và câu hỏi tự đánh giá

### Checklist rà soát trước triển khai

- [ ] Đã xác định tài sản, hành động, tenant/scope và bất biến bảo mật cần bảo vệ.
- [ ] Đã liệt kê mọi đường vào từ Internet, mạng nội bộ, worker, webhook, admin, CI/CD, DB và storage.
- [ ] Có sơ đồ trust boundary, không xem “nội bộ” hay “đã đăng nhập” là mặc nhiên được phép.
- [ ] Mỗi đường tới tài sản nhạy cảm có PEP hoặc kiểm soát tương đương thực sự chặn thao tác trái quyền.
- [ ] PEP xét đúng principal, action, resource, context và hiệu lực quyền; chỉ Permit hợp lệ mới cho thực thi.
- [ ] Gateway không phải lớp bảo vệ duy nhất khi tồn tại đường gọi trực tiếp service hoặc job.
- [ ] Danh tính và thuộc tính từ client/header/message được xác minh, không tin dữ liệu tự khai.
- [ ] Các API legacy, alias, listener phụ, debug và maintenance route đã được kiểm kê/gỡ hoặc bảo vệ.
- [ ] Queue consumer, cron và batch có identity, provenance, scope, TTL/quy tắc thu hồi, idempotency phù hợp.
- [ ] Bucket/object storage, URL tải và CDN không mở đường truy cập ngoài chính sách.
- [ ] DB, workload và secret IAM sử dụng đặc quyền tối thiểu; đường quản trị có kiểm soát độc lập.
- [ ] Cấu hình lỗi, PDP timeout, policy thiếu, cache stale không tạo đường cấp quyền rộng hơn.
- [ ] Quyền sửa policy, tạo ingress hoặc bật break-glass được phê duyệt, giới hạn và kiểm toán.
- [ ] Có kiểm thử từ nhiều phía boundary, bao gồm đường thẳng vào service và tài sản, không chỉ UI.
- [ ] Với mọi ca từ chối, đã kiểm tra DB, sự kiện, tài chính, file export và audit để xác minh không có tác động.
- [ ] Những đường chưa xác minh được ghi nhận riêng với owner và kế hoạch; không gộp thành “đã bảo vệ”.
- [ ] ADR ghi rõ phương án, đánh đổi, giới hạn thu hồi, rủi ro tồn dư và điều kiện nghiệm thu.

### Câu hỏi tự đánh giá

1. Non-bypassability khác complete mediation ở trọng tâm kiểm tra như thế nào?
2. Tại sao một Gateway có xác thực mạnh chưa đủ khi tồn tại đường gọi service trực tiếp?
3. Nếu cả đường qua Gateway và đường qua queue đều tới tác vụ hoàn tiền, bạn sẽ kiểm tra những control nào?
4. Một hệ thống có thể sử dụng nhiều PEP thay vì một gateway duy nhất mà vẫn non-bypassable không? Điều kiện là gì?
5. Khi endpoint trả 403, vì sao vẫn cần kiểm tra trạng thái database và các sự kiện đã phát?
6. Đường qua object storage hoặc URL đã ký có thể làm mất tác dụng của kiểm tra ở API như thế nào?
7. Làm sao phân biệt một control chỉ phát hiện sự kiện với một PEP thực sự chặn tác động?
8. Nếu các đường trong danh mục đều Verified nhưng vẫn có shadow endpoint chưa tìm ra, chỉ số coverage đang nói điều gì?
9. Người quản trị có thể sửa policy để tự cấp quyền. Đây là loại bypass nào và cần control gì?
10. Worker nhận message từ queue đã đi qua producer được xác thực; khi nào cần xác minh lại quyền hoặc bằng chứng giao dịch?
11. Nếu policy engine bị timeout, đâu là hành vi fail secure tại điểm thực thi nhạy cảm?
12. Một luồng break-glass có thể được phép trong thiết kế non-bypassability không? Phải có điều kiện và bằng chứng gì?

**Ghi nhớ:** **non-bypassability chỉ đạt khi mọi con đường có khả năng dẫn tới hành động nhạy cảm đều chịu cơ chế chặn thích hợp và không thể bị vô hiệu hóa trái quyền**. Hãy kiểm kê lối vào thật, theo dấu từ tác nhân tới tài sản qua từng ranh giới, áp dụng đặc quyền tối thiểu và mặc định an toàn, rồi **kiểm thử trên tác động nghiệp vụ thực sự**. Một control được viết đúng không đủ nếu kiến trúc vẫn cho phép đi vòng qua nó.
