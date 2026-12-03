# Khi đơn giản hóa làm mất control

## 1. Economy of mechanism không có nghĩa là bỏ bớt bảo vệ

**Economy of mechanism** là nguyên tắc thiết kế an toàn khuyến khích cơ chế bảo mật **đơn giản, nhỏ gọn, dễ hiểu, dễ kiểm tra và ít trạng thái không cần thiết**. Càng nhiều nhánh xử lý, ngoại lệ, đường cấu hình và bản sao logic, càng khó đánh giá mọi trường hợp mà hệ thống có thể đi qua.

Tuy nhiên, “ít mã hơn” không tự động đồng nghĩa “an toàn hơn”. Một nhóm có thể rút ngắn 50 dòng phân quyền xuống một điều kiện kiểm tra vai trò, nhưng vô tình bỏ điều kiện **đúng tenant**, **đúng tài nguyên**, **đúng trạng thái** hoặc **quyền còn hiệu lực**. Thiết kế dễ đọc hơn trên bề mặt nhưng **tính chất bảo mật không còn giữ được**.

**Control** trong bài này là một biện pháp kiểm soát có tác dụng cụ thể đối với một mối đe dọa hoặc bất biến an toàn: xác thực danh tính, kiểm tra quyền trên tài nguyên, xác minh nguồn webhook, tách quyền quản trị, giới hạn mạng, kiểm tra đầu vào, xác minh chữ ký, mã hóa hoặc ngăn tác động lặp. Control có thể nằm trong mã, chính sách, hạ tầng hoặc quy trình vận hành. Nó không nhất thiết là một hàm riêng.

Chủ đề **“Khi đơn giản hóa làm mất control”** thuộc chương **Economy of mechanism** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Bài học liên kết trực tiếp với **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **ranh giới tin cậy**, **giảm bề mặt tấn công** và **đánh giá kiến trúc trước khi triển khai**.

Sau khi học, bạn có thể:

1. Phân biệt **loại bỏ độ phức tạp vô ích** với **loại bỏ một thuộc tính bảo mật cần thiết**.
2. Tìm những control ẩn trong mã cũ, cấu hình hoặc tầng hạ tầng trước khi refactor.
3. Xây danh sách bất biến và ánh xạ control–mối đe dọa–ranh giới để đánh giá thay đổi.
4. Thiết kế cơ chế dùng chung mà vẫn giữ kiểm tra theo **chủ thể, hành động, tài nguyên và ngữ cảnh**.
5. Phát hiện control bị mất trong đường lỗi, queue, cache, endpoint mới hoặc luồng gọi trực tiếp.
6. Viết bộ kiểm thử và ADR để chứng minh một phương án đơn giản hơn **không suy giảm khả năng bảo vệ đã yêu cầu**.

## 2. Hai cách hiểu khác nhau của “đơn giản hơn”

Ví dụ, một nền tảng quản lý đơn hàng nhiều tenant có luồng hoàn tiền:

- Người dùng phải được xác thực.
- Chỉ nhân viên có quyền hoàn tiền mới được gửi yêu cầu.
- Nhân viên chỉ thao tác trên tenant được giao.
- Đơn phải ở trạng thái có thể hoàn và số tiền không vượt hạn mức.
- Lệnh thanh toán không được phát hai lần cho cùng một yêu cầu.

Nếu mỗi endpoint tự chép lại logic kiểm tra, hệ thống có nhiều đoạn mã trùng, dễ sai lệch. **Tập trung hóa phần kiểm tra chung** là một hình thức đơn giản hóa tích cực. Nhưng nếu thay toàn bộ bằng điều kiện “có role support thì được hoàn tiền”, ta đã giảm số dòng mã **bằng cách bỏ bảo vệ**.

| Đặc điểm | Đơn giản hóa có kiểm soát | Đơn giản hóa làm mất control |
| --- | --- | --- |
| Mục tiêu | Giảm trùng lặp, giảm nhánh không cần thiết, thống nhất chính sách | Giảm số bước, độ trễ hoặc khối lượng mã bằng cách bỏ kiểm tra |
| Hành vi khi thiếu quyền | Vẫn mặc định từ chối | Có thể cho qua vì không còn rule |
| Ranh giới tin cậy | Vẫn có điểm thực thi kiểm soát phù hợp tại ranh giới | Phụ thuộc một giả định “tầng trước đã kiểm tra” |
| Kiểm tra tài nguyên | Giữ điều kiện tenant, sở hữu, trạng thái và phạm vi | Chỉ kiểm tra vai trò chung |
| Tình huống lỗi | Vẫn không thực thi thao tác nhạy cảm khi không xác minh được | Timeout, thiếu config hoặc exception thành bypass |
| Bằng chứng nghiệm thu | Kiểm thử đúng quyền, sai quyền và lỗi; so sánh bất biến | Chỉ kiểm tra luồng thành công và thời gian đáp ứng |

**Nguyên tắc cần nhớ:** tối giản **cơ chế thực thi** mà không tối giản **yêu cầu bảo mật**. Một control dư thừa hoàn toàn có thể được gỡ, nhưng chỉ sau khi chứng minh nó không tạo ra bảo vệ độc lập mà tổ chức vẫn cần.

### Vì sao “đã có tầng khác kiểm tra” chưa đủ?

Giả sử gateway xác thực token và kiểm tra người gọi có vai trò **support**. Tầng dịch vụ hoàn tiền từng kiểm tra thêm tenant và giới hạn tiền. Nếu xóa kiểm tra ở dịch vụ để giảm chi phí, có thể xảy ra:

- Một route mới đi vòng qua gateway cũ.
- Một workload nội bộ có token hợp lệ nhưng không được phép hoàn tiền cho khách này.
- Gateway chỉ biết role, không có trạng thái đơn hiện tại.
- Policy hoặc định tuyến gateway bị cấu hình sai.
- Kẻ tấn công dùng một tài khoản hỗ trợ để đổi **order_id** sang tenant khác.

Đây không phải hai kiểm tra hoàn toàn giống nhau: **xác thực/vai trò** tại edge và **phân quyền theo đối tượng nghiệp vụ** là những nghĩa vụ khác nhau.

## 3. Bắt đầu từ bất biến, không bắt đầu từ số dòng mã

**Bất biến bảo mật (security invariant)** là điều phải luôn đúng trong mọi đường thực thi quan trọng, kể cả khi xảy ra lỗi hoặc luồng gọi bất thường. Trước khi đơn giản hóa, hãy ghi rõ những bất biến mà hệ thống cần duy trì.

Ví dụ với dịch vụ đơn hàng:

| Mã | Bất biến | Control đang giúp duy trì |
| --- | --- | --- |
| I-01 | Không chấp nhận thao tác bảo vệ từ danh tính chưa xác thực | Xác minh token/phiên đáng tin |
| I-02 | Không xem/sửa đơn ngoài tenant và quyền sở hữu/phân công | Kiểm tra quyền trên từng tài nguyên tại service |
| I-03 | Không hoàn tiền nếu đơn và số tiền không hợp lệ | Kiểm tra bất biến nghiệp vụ và giao dịch |
| I-04 | Không tạo hai lệnh hoàn tiền do gửi lại cùng yêu cầu | Idempotency key, ràng buộc trạng thái, đối soát |
| I-05 | Khi policy hoặc nguồn thuộc tính lỗi, không tự cấp quyền | Default deny, xử lý fail secure |
| I-06 | Không kết nối đến dịch vụ thanh toán bằng quyền vượt mục đích | Service identity, quyền mạng và API tối thiểu |
| I-07 | Không làm lộ dữ liệu nhạy cảm qua thông báo lỗi hoặc log | Chuẩn hóa error mapping và phân quyền log |

Mỗi bất biến phải đi kèm **đường kiểm chứng**. Nếu một đề xuất refactor không chỉ ra bất biến nào được giữ ở đâu và bằng chứng nào chứng minh, việc rút gọn có thể chưa đủ điều kiện triển khai.

### Ánh xạ mối đe dọa → control → bằng chứng

| Mối đe dọa | Control liên quan | Bằng chứng thực tế cần có |
| --- | --- | --- |
| Khách A sửa ID để đọc đơn của B | Phân quyền theo resource và tenant | Test cross-tenant, không trả dữ liệu |
| Nhân viên hỗ trợ vượt hạn mức hoàn tiền | Giới hạn theo role, số tiền, trạng thái đơn | Test vượt hạn mức, không phát lệnh thanh toán |
| Token hợp lệ nhưng quyền bị thu hồi | Kiểm tra hiệu lực quyền và cơ chế thu hồi/cache | Test với quyền cũ và chính sách hiện hành |
| Queue lặp một event hoàn tiền | Idempotent consumer hoặc constraint ở đích | Cùng event xử lý lại không tạo hoàn tiền lặp |
| Policy engine timeout | Default deny và thông báo sự cố | Không thực hiện thao tác; có metric lỗi |
| Service bị chiếm quyền truy cập DB ngoài scope | Quyền dữ liệu/workload tối thiểu | Thử từ danh tính workload không đủ quyền |

Nếu loại bỏ một control vì “đã có control khác”, hãy kiểm tra chúng có thực sự chống **cùng mối đe dọa** với **cùng phạm vi dữ liệu**, **cùng trạng thái lỗi** và **cùng điểm thực thi** hay không. Phép so sánh chỉ dựa trên tên như “auth check” dễ gây nhầm.

## 4. Vẽ các ranh giới tin cậy trước khi hợp nhất kiểm soát

Một cải tiến có thể làm sơ đồ ít hộp hơn nhưng khiến đường gọi không kiểm soát xuất hiện ở một boundary khác.

~~~mermaid
flowchart LR
    U[Khách hàng / nhân viên] -->|B1: Internet vào edge| G[API Gateway: xác thực]
    G -->|B2: edge vào service| O[Order Service: phân quyền theo đơn]
    O -->|B3: service vào dữ liệu| DB[(Orders DB)]
    O -->|B3: tác động ngoài| PAY[Payment Provider]
    Q[Queue / worker] -->|B4: async vào nghiệp vụ| O
~~~

Các điểm cần đánh dấu:

1. **B1 – Client → Gateway:** yêu cầu, token, tham số, dữ liệu chưa tin cậy. Gateway xác thực nguồn hoặc danh tính theo hợp đồng.
2. **B2 – Gateway → Service:** dù đến từ nội bộ, service vẫn phải kiểm tra quyền **trên đơn cụ thể** và xác minh nguồn gọi. Quyền ở gateway có thể chỉ là điều kiện thô.
3. **B3 – Service → Dữ liệu/đối tác:** tài khoản DB và credential thanh toán chỉ được thực hiện thao tác nghiệp vụ cần thiết; trạng thái phải nhất quán.
4. **B4 – Queue/Job → Service:** thông điệp có thể cũ, lặp, thay đổi quyền trong lúc chờ hoặc đến từ nguồn bị lỗi. Không lấy trạng thái “đã kiểm tra khi enqueue” làm bằng chứng vô thời hạn.

**Cơ chế tập trung hóa** có thể giảm mã tại nhiều nơi, nhưng phải giữ **điểm thực thi chặn hành động** ở nơi phù hợp. Thí dụ: chuyển logic phân quyền thành một thư viện hoặc dịch vụ dùng chung, nhưng Order Service vẫn **gọi và tuân thủ kết quả** trước khi truy cập DB hay phát lệnh hoàn tiền. Một policy engine không có PEP đáng tin ở nghiệp vụ không tự bảo vệ được dữ liệu.

### “Một chỗ duy nhất” không phải lúc nào cũng là “một lớp duy nhất”

*Single source of truth* đối với **định nghĩa chính sách** giúp giảm lệch nhau giữa API. Nhưng điều này không yêu cầu chỉ có một tầng kiểm tra tất cả:

- Gateway có thể xác thực, giới hạn tốc độ, áp dụng quy tắc mạng.
- Service thực thi phân quyền theo tenant và đối tượng nghiệp vụ.
- Database dùng quyền workload tối thiểu và ràng buộc tính nhất quán.
- Hệ thống đích kiểm tra giới hạn, chữ ký hoặc idempotency tương ứng.

Các lớp có thể dùng chung chính sách, danh tính và cấu phần kiểm thử mà vẫn giữ những nghĩa vụ **không thể thay thế nhau**.

## 5. Những control thường bị mất trong một đợt “cleanup”

| Thay đổi được đề xuất | Lợi ích ngắn hạn | Control có thể mất | Cần giữ lại hoặc thay bằng gì? |
| --- | --- | --- | --- |
| Bỏ resource authorization ở service, tin gateway | Ít lời gọi policy | Kiểm tra tenant, owner, trạng thái theo đối tượng | PEP trong service, dùng policy dùng chung |
| Gộp mọi vai trò thành admin/user | Mô hình role đơn giản hơn | Phân tách đặc quyền và phạm vi công việc | Role tối thiểu, ABAC/quan hệ nếu cần |
| Xóa kiểm tra schema vì “frontend đã validate” | Giảm code backend | Ranh giới kiểm tra dữ liệu không tin cậy | Schema validation phía server tại entry point |
| Bỏ kiểm tra chữ ký webhook vì có IP allowlist | Tiết kiệm crypto/secret | Xác minh nguồn và tính toàn vẹn thông điệp | Kết hợp xác minh chữ ký và kiểm soát mạng theo thiết kế |
| Dùng một service account chung nhiều dịch vụ | Dễ cấp credential | Giới hạn quyền theo workload, truy vết nguồn | Workload identity riêng và least privilege |
| Bỏ transaction hoặc idempotency vì “ít thấy retry” | Luồng đơn giản, nhanh | Chống xử lý lặp, bảo vệ bất biến trạng thái | Ràng buộc dữ liệu và xử lý idempotent phù hợp |
| Gỡ audit sự kiện nhạy cảm vì quá nhiều log | Giảm dung lượng lưu | Khả năng truy vết, phát hiện lạm dụng, đáp ứng yêu cầu kiểm toán | Audit tối thiểu có cấu trúc, giới hạn dữ liệu nhạy cảm |
| Dùng mặc định allow khi policy mất kết nối | Giảm lỗi 503 | Default deny/fail secure | Không thực thi thao tác bảo vệ nếu không xác minh được Permit |
| Dùng cache quyền vô thời hạn | Giảm độ trễ | Thu hồi quyền hiệu quả và trạng thái hiện hành | TTL, invalidation và kiểm tra quyền theo mức nhạy cảm |
| Gộp duyệt và thực thi thành một thao tác | Giảm bước vận hành | Separation of duties cho hành động rủi ro cao | Quy trình maker–checker, điều kiện độc lập và audit |
| Xóa network policy vì đã có authentication | Ít cấu hình mạng | Giới hạn đường tiếp cận và blast radius | Chỉ mở những đường, nguồn, cổng cần thiết |
| Gộp mọi exception thành một nhánh success | Ít mã xử lý lỗi | Chặn theo nguyên nhân, nghĩa vụ ghi lỗi | Xử lý lỗi có kiểu, mặc định không cấp quyền |

Không phải mọi control nêu trên đều bắt buộc với mọi tính năng. Ví dụ một endpoint công khai được thiết kế để trả nội dung public không cần kiểm tra tài khoản người dùng; **phạm vi công khai phải được xác định tường minh**. Điều cần phê bình là **bỏ một yêu cầu bảo mật đang cần thiết chỉ để làm code ngắn hơn**.

## 6. Case study: refactor phân quyền hoàn tiền bị mất tenant guard

### Trước thay đổi

Hệ thống nhận request hoàn tiền. Sau khi xác thực và kiểm tra role tại gateway, service còn xác minh đơn tồn tại, cùng tenant, quyền trên đơn, trạng thái và giới hạn hoàn tiền trước khi phát lệnh.

~~~python
# Mã minh họa: các hàm phụ thuộc phải được triển khai theo hệ thống thật.
def refund_order(actor, order_id, amount):
    if not actor or not actor.authenticated:
        return deny("unauthenticated")
    order = order_repository.get_by_id(order_id)
    if order is None:
        return deny("not_found")
    if actor.tenant_id != order.tenant_id:
        return deny("cross_tenant")
    if not authorization.can(
        actor, "orders.refund", order
    ):
        return deny("insufficient_scope")
    if not is_refundable(order, amount):
        return deny("invalid_business_state")
    return execute_refund_with_consistency_guards(order, amount)
~~~

### Sau thay đổi sai

Một lần tối ưu đề xuất rằng gateway đã kiểm tra role, nên service chỉ cần:

~~~python
# SAI: Role không thay thế quyền trên đơn cụ thể.
def refund_order(actor, order_id, amount):
    if actor.role == "support":
        return payment_provider.refund(order_id, amount)
    return deny("not_support")
~~~

Đoạn mã ngắn hơn, nhưng đã mất hàng loạt nghĩa vụ:

- **Không xác minh resource:** actor có thể gửi ID của đơn khác tenant.
- **Không kiểm tra quyền theo hành động và phạm vi:** support không đồng nghĩa có quyền hoàn tiền cho mọi đơn.
- **Không kiểm tra trạng thái và số tiền:** có thể hoàn nhiều lần hoặc vượt hạn mức.
- **Không xác định ranh giới tin cậy:** actor và order_id có thể chưa được đối chiếu với danh tính và dữ liệu máy chủ.
- **Không xử lý lỗi policy theo hướng an toàn:** hoàn toàn không còn phụ thuộc policy cần thiết.
- **Không bảo vệ tác động ngoài:** gửi lệnh trực tiếp khi chưa kiểm tra nhất quán và idempotency.

### Phương án đơn giản hóa đúng

Thay vì sao chép nhiều điều kiện ở mỗi endpoint, tạo một **điểm kiểm tra quyền dùng chung** có hợp đồng rõ ràng. Service vẫn gọi điểm kiểm tra đó và bộ thực thi nghiệp vụ vẫn kiểm tra trạng thái cùng tính nhất quán.

~~~python
def refund_order(actor, order_id, amount):
    order = order_repository.get_by_id(order_id)
    try:
        decision = refund_policy.evaluate(
            principal=actor,
            action="orders.refund",
            resource=order,
            context={"amount": amount},
        )
    except (TimeoutError, ConnectionError, ValueError):
        return deny_without_side_effect()
    if decision != "Permit":
        return deny_without_side_effect()
    return execute_refund_with_consistency_guards(order, amount)
~~~

**Hợp đồng của refund_policy phải bắt buộc** danh tính đã xác thực, tenant, quyền trên tài nguyên, trạng thái/giới hạn liên quan, và phải trả về quyết định từ chối khi thiếu dữ liệu hoặc lỗi. Nó không được mặc định cho phép đối với order rỗng hay kết quả policy không xác định. Khi thực thi, tầng giao dịch vẫn phải chống thay đổi trạng thái đồng thời và lệnh lặp. Nếu chia trách nhiệm giữa policy và nghiệp vụ, hãy viết rõ điều kiện nào được kiểm ở đâu để không tạo khoảng trống.

**Lợi ích thật sự:** các endpoint dùng cùng ngôn ngữ quyền và chính sách nhất quán; người review có ít cơ chế khác nhau phải kiểm chứng, nhưng **các bất biến không bị giảm**.

## 7. Bốn loại “control trùng” không nên đánh đồng

Khi một refactor muốn gỡ hai bước trông giống nhau, cần xem chúng có phải **cùng một kiểm soát** về bản chất hay không. Một hệ thống có thể cố tình kiểm tra hai lần vì mỗi lần nằm ở một ranh giới, xử lý một loại lỗi hoặc dựa vào nguồn dữ liệu khác.

| Loại | Đặc điểm | Có thể đơn giản hóa như thế nào? |
| --- | --- | --- |
| **Trùng lặp cùng nghĩa vụ trong cùng boundary** | Hai đoạn code kiểm tra cùng điều kiện quyền, dựa cùng nguồn, tại cùng điểm thực thi | Hợp nhất thành một hàm có hợp đồng và test rõ |
| **Hai kiểm soát bảo vệ khác nghĩa vụ** | Gateway xác thực; service phân quyền tài nguyên | Không xóa một lớp vì tên đều là “auth”; giảm trùng logic dùng chung nếu có |
| **Phòng vệ chiều sâu có chủ đích** | API kiểm tra tenant; DB giới hạn quyền hoặc RLS phù hợp | Có thể thống nhất policy, nhưng giữ lớp độc lập theo threat model |
| **Kiểm soát bù hoặc dự phòng** | Kiểm soát tạm nhằm giảm rủi ro khi một thành phần yếu | Chỉ gỡ khi nguyên nhân đã được khắc phục và rủi ro còn lại được chấp thuận |

Hai control được xem là tương đương **chỉ khi** chứng minh được chúng có cùng mục đích và đầu vào tin cậy, xử lý cùng trường hợp lỗi, che phủ cùng đường truy cập, đồng thời không tạo ra **khả năng ngăn chặn độc lập** có giá trị.

### Câu hỏi phản biện cho mỗi control muốn gỡ

1. Control này đang bảo vệ **tài sản, hành động và thuộc tính** nào?
2. Control này thực thi ở **boundary** nào? Có đường nào khác bỏ qua boundary đó?
3. Nếu một component hoặc một danh tính bị chiếm quyền, control còn lại có tiếp tục ngăn được tác động không?
4. Khi chính sách, dữ liệu thuộc tính, khóa hoặc mạng bị lỗi, control còn lại phản ứng ra sao?
5. Có rủi ro mới do **tập trung hóa** không, ví dụ điểm lỗi chung, cache không nhất quán hoặc một service account quyền quá rộng?
6. Có thể đo **hành vi trước và sau** để chứng minh không mất điều kiện bảo vệ không?

Không nhất thiết giữ hai bản sao kiểm tra trong mã chỉ để nói có defense in depth. Hai bản sao gọi cùng một hàm có cùng lỗi không tự tạo lớp độc lập. Điều quan trọng là **mức độc lập và hiệu quả bảo vệ**, không phải số nhãn “security check” trên sơ đồ.

## 8. “Một chỗ kiểm tra” có thể thành điểm lỗi chung

Centralization thường giảm sự phân tán chính sách nhưng cũng có thể trở thành **single point of failure**. Ví dụ, toàn bộ API gọi một Policy Decision Point (PDP) dùng chung. Nếu PDP lỗi hoặc được cấu hình với rule quá rộng, nhiều hệ thống cùng chịu ảnh hưởng.

Một thiết kế tinh gọn vẫn cần tách trách nhiệm:

| Thành phần | Trách nhiệm giữ lại | Khi gặp lỗi |
| --- | --- | --- |
| Policy Administration | Quản lý chính sách, version, phê duyệt thay đổi | Không tự phân phối policy chưa duyệt hoặc thiếu rule |
| PDP / Policy engine | Đánh giá subject, action, resource và context | Không trả Permit khi thiếu dữ liệu hoặc không quyết định được |
| PEP ở service | Kiểm tra quyết định cho đúng request và chặn trước hành động | Không thực thi nếu không nhận Permit hợp lệ |
| Tầng dữ liệu/nghiệp vụ | Bảo vệ tenant, trạng thái, giới hạn, giao dịch và quyền workload | Không để lỗi ở policy tạo tác động trái quyền |
| Quan sát và audit | Phát hiện thay đổi policy, lỗi quyết định và truy cập bất thường | Lỗi quan sát quan trọng được phân loại/điều phối, không bị nuốt im lặng |

**Một bản policy dùng chung** có thể là quyết định tốt, nhưng PEP phải kiểm soát đường thực thi. Không để một webhook, job hoặc service nội bộ tự cho phép tác vụ chỉ vì gateway không nằm trên đường đi của chúng.

### Fail-secure sau khi gom logic

Giả sử thư viện phân quyền mới trả về bốn giá trị khái niệm: Permit, Deny, NotApplicable và Indeterminate. Nếu code cũ dùng logic “không phải Deny là cho phép” thì khi hợp nhất, phản hồi không xác định trở thành cửa mở.

~~~python
# SAI: NotApplicable, Indeterminate và decision bị thiếu
# đều bị hiểu thành "không bị cấm".
if getattr(result, "decision", None) != "Deny":
    perform_sensitive_action()

# TỐT HƠN: chỉ Permit hợp lệ, đúng yêu cầu mới qua.
if (
    valid_decision_context(result, request)
    and result.decision == "Permit"
    and required_obligations_satisfied(result)
):
    perform_sensitive_action()
else:
    refuse_action_and_record_reason()
~~~

Đây là ví dụ nguyên tắc, không phải API hoàn chỉnh. Cần xác minh phản hồi đến từ nguồn đáng tin, còn hiệu lực, đúng principal/action/resource, và các nghĩa vụ bắt buộc đã được thực thi. Nếu thiếu policy, timeout hoặc parse lỗi, đường nhạy cảm giữ trạng thái **không cho thao tác**, đồng thời báo lỗi vận hành thích hợp.

**Không đánh đổi an toàn lấy availability một cách âm thầm.** Có thể giữ tuyến public được phê duyệt độc lập khi PDP gián đoạn; không thể từ sự cố đó suy ra cho phép xuất dữ liệu khách hàng hay thay quyền quản trị.

## 9. Đơn giản hóa cấu hình, trạng thái và đường ngoại lệ

Độ phức tạp lớn không chỉ đến từ mã. Một hệ thống có thể có nhiều cờ với cách kết hợp nguy hiểm:

~~~yaml
# Ví dụ về cấu hình cần review; KHÔNG nên dùng như production policy.
auth_enabled: true
skip_auth_when_internal: true
allow_when_policy_unavailable: true
debug_bypass: false
legacy_allow_all: false
~~~

Ngay cả khi đa số cờ hiện đang false, tổ hợp thay đổi cấu hình hoặc trường vắng mặt có thể tạo đường cho phép ngoài ý định. Đơn giản hóa hữu ích là **loại đường bypass, giảm số lựa chọn trạng thái**, và thay bằng chính sách có schema, phạm vi, owner và hành vi khi lỗi rõ ràng.

Ví dụ cấu hình minh họa hướng tối giản an toàn:

~~~yaml
security:
  authorization:
    default: deny
    policy_bundle: policy://orders/approved-version
  authentication:
    required_for_protected_routes: true
  internal_service_identity:
    verification_required: true
  security_config_validation: strict
~~~

Đây là **cấu hình khái niệm**, không phải định dạng chuẩn của một framework. Tất cả trường bắt buộc phải được kiểm tra lúc khởi động, đối chiếu điều kiện không mâu thuẫn và chỉ áp dụng bản đã xác minh. Nếu thiếu policy hoặc tham chiếu khóa, đừng tự chuyển sang Permit để tiến trình “khỏe”.

### Giảm trạng thái nhưng không xóa trạng thái cần phân biệt

Một hệ thống duyệt thay đổi cấu hình có thể từng có **Pending**, **Approved**, **Rejected**, **Expired**, **Cancelled**, **Executing**, **Succeeded** và **Failed**. Rút thành hai trạng thái **approved=true/false** làm code ngắn nhưng mất khả năng phân biệt:

- Đã duyệt nhưng đã hết hạn.
- Đã duyệt rồi bị hủy.
- Đã chạy hay chưa chạy, có được chạy lặp không.
- Đang thực thi thì bị lỗi ở đâu.
- Bị từ chối với chưa được xem xét.

Nếu các trạng thái khác nhau có **quy tắc bảo mật và tác động khác nhau**, không nên xóa chúng chỉ để giảm số enum. Một cách tốt hơn là **một máy trạng thái tập trung** với chuyển trạng thái có guard và kiểm thử, thay vì mỗi màn hình tự diễn giải cờ.

## 10. Chỉ số nào phản ánh đơn giản hóa an toàn?

Các chỉ số kỹ thuật như số dòng mã, số module, độ phức tạp nhánh hoặc độ trễ p95 có thể hữu ích để đánh giá bảo trì và hiệu năng, nhưng **không chứng minh một control có thể bị loại bỏ**.

| Chỉ số | Có thể hỗ trợ quyết định gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| Số đoạn logic phân quyền trùng | Có cơ hội hợp nhất API thư viện | Có thể xóa kiểm tra tại mọi boundary |
| Số nhánh exception/bypass | Có thể giảm trạng thái bất ngờ | Mọi nhánh đều không cần thiết |
| Độ phức tạp điều khiển | Mã dễ review hơn khi ít đường đi | Kiểm tra quyền đã đầy đủ |
| Số entry point công khai | Bề mặt tương tác có thể giảm | Rủi ro giảm tỷ lệ thuận với số điểm |
| Độ trễ PDP/authorization | Cần tối ưu, caching hoặc kết cấu quyền | Có thể mặc định cho phép nếu timeout |
| Tỷ lệ ca kiểm thử âm đạt | Các đường trái quyền có được kiểm tra không | Không tồn tại mọi đường bypass ngoài phạm vi test |
| Tỷ lệ thay đổi policy có review | Quy trình bảo vệ có được áp dụng | Chính sách được duyệt chắc chắn đúng |
| Số bất biến có kiểm thử tự động | Có bằng chứng bảo vệ trong CI | Những rủi ro chưa nhận diện đã biến mất |

Một mục tiêu tốt cho refactor bảo mật có thể ghi:

> Giảm số bản sao logic đánh giá quyền từ năm xuống một, đồng thời giữ năm điểm thực thi ở những API khác nhau và giữ nguyên các bất biến I-01 đến I-07. Không có luồng truy cập trái quyền hoặc tác động nghiệp vụ bị bỏ lọt trong các ca kiểm thử đã nêu.

Như vậy, nhóm có cả mục tiêu **giảm cơ chế** và điều kiện **không giảm bảo vệ**. Quan trọng hơn, việc đạt điều kiện cần có bằng chứng từ test và review, không chỉ mô tả mong muốn.

## 11. Quy trình quyết định giữ, hợp nhất, thay thế hay gỡ control

Không nên bắt đầu một đợt tối ưu bằng câu hỏi “Bỏ được bao nhiêu bước?”. Nên bắt đầu từ những nghĩa vụ bảo mật cần giữ.

~~~mermaid
flowchart TD
    A[Đề xuất đơn giản hóa] --> B[Xác định tài sản, bất biến, ranh giới tin cậy]
    B --> C[Kiểm kê control và mọi đường thực thi]
    C --> D{Control trùng nghĩa vụ và cùng vùng bảo vệ?}
    D -->|Có| E[Cân nhắc hợp nhất cơ chế]
    D -->|Không| F[Giữ control hoặc thiết kế thay thế phù hợp]
    E --> G[Phân tích lỗi, bypass, policy và quyền]
    F --> G
    G --> H[Kiểm thử allow, deny, lỗi và luồng ngoài dự kiến]
    H --> I{Mọi bất biến giữ được?}
    I -->|Không| J[Không triển khai; sửa thiết kế]
    I -->|Có| K[Review, ADR, rollout kiểm soát và giám sát]
~~~

### Bước 1 — Khoanh phạm vi và xác định bất biến

Ghi rõ: “Đang hợp nhất kiểm tra quyền đọc đơn” khác với “đang thiết kế lại toàn bộ xác thực và ủy quyền”. Xác định hệ thống, môi trường, endpoint, queue, job, tài khoản máy và kho dữ liệu bị ảnh hưởng. Liệt kê mối đe dọa cụ thể và bất biến có liên quan.

### Bước 2 — Kiểm kê control theo đường thực thi

Đọc các trường hợp thành công và thất bại: yêu cầu không có token, token hết hạn, vai trò sai, resource thuộc tenant khác, cache stale, phụ thuộc lỗi, event lặp hoặc tác vụ gọi trực tiếp. Mỗi control cần ghi:

- Tên và owner.
- Vị trí thực thi và trust boundary.
- Mối đe dọa/bất biến đang bảo vệ.
- Điều kiện đầu vào, nguồn dữ liệu đáng tin và quyết định cho phép.
- Tình huống lỗi hoặc phụ thuộc bên ngoài.
- Kiểm thử hiện có và tác động khi bỏ đi.

### Bước 3 — So sánh ý nghĩa, không chỉ so sánh code

Hai hàm đều có tên authorize nhưng một hàm kiểm tra role, hàm kia kiểm tra tenant và resource: **không tương đương**. Hai lớp firewall chặn các nguồn khác nhau: **không tương đương**. Hai bản sao một hàm validate cùng schema và cùng biên xử lý có thể hợp nhất, miễn không bỏ trống các entry point.

### Bước 4 — Chọn phương án và so sánh rủi ro

| Phương án | Khi nào phù hợp? | Bằng chứng cần thiết |
| --- | --- | --- |
| **Giữ nguyên** | Control còn bảo vệ một boundary hoặc failure mode độc lập | Threat model và kiểm thử bảo vệ |
| **Hợp nhất cơ chế** | Code/chính sách lặp, nhưng có thể dùng chung cùng hợp đồng | Tất cả PEP còn gọi đúng; kiểm thử tương đương |
| **Thay bằng control khác** | Control cũ quá phức tạp, tồn tại cơ chế thay thế bảo vệ tốt hơn | Phân tích tương đương, lỗi mới, tương thích và vận hành |
| **Gỡ bỏ** | Không còn tài sản/luồng hoặc control thật sự thừa sau khi đánh giá | Chứng minh không còn đường tác động, test âm và phê duyệt |
| **Giới hạn lại** | Control quá rộng hoặc nhiều tùy chọn nguy hiểm | Test phạm vi quyền, route và cấu hình theo mặc định an toàn |

### Bước 5 — Kiểm chứng, phát hành từng bước và quan sát

Triển khai theo đường đi an toàn, giữ điều kiện rollback đã duyệt, thêm metrics cho lỗi policy và quyền bị từ chối, rà soát dấu hiệu tăng truy cập trái quyền hoặc suy giảm hoạt động hợp lệ. **Rollback không được phép khôi phục một cấu hình hoặc khóa đã bị thu hồi vì mất an toàn.**

Khi kết quả kiểm thử chỉ che phủ một phần hệ thống, ghi rõ giới hạn và rủi ro chưa xác minh. Không biến “chưa thấy lỗi” thành “chứng minh không có lỗi”.

## 12. Kiểm thử hồi quy để phát hiện control bị mất

Kiểm thử một refactor liên quan tới bảo mật không nên chỉ xác nhận **happy path**. Một lớp kiểm soát có thể bị bỏ mà các ca hợp lệ vẫn đạt, bởi người dùng có quyền không cần cơ chế kiểm tra để thành công. Chính **ca âm, ca thiếu dữ liệu, ca lỗi hạ tầng và đường gọi khác** mới giúp phát hiện chỗ mất bảo vệ.

Ví dụ dành cho hệ thống đơn hàng:

| Mã | Tình huống thử | Bất biến / control kiểm tra | Kết quả cần quan sát |
| --- | --- | --- | --- |
| T01 | Nhân viên đủ quyền hoàn đúng đơn trong tenant, trạng thái hợp lệ | I-01, I-02, I-03 | Một lệnh hoàn tiền hợp lệ được thực hiện |
| T02 | Không có token hoặc phiên xác thực | Xác thực | Không phát lệnh; phản hồi không tiết lộ dữ liệu |
| T03 | Token không hợp lệ, hết hạn, sai issuer/audience | Xác minh danh tính | Không thực thi, không tin claim chưa xác minh |
| T04 | Đúng role support nhưng đơn thuộc tenant khác | Phân quyền theo resource/tenant | Không đọc/sửa đơn hoặc hoàn tiền |
| T05 | Đúng tenant nhưng không được phân công xử lý đơn | Phạm vi quyền theo đối tượng | Không thực hiện thao tác |
| T06 | Nhân viên hỗ trợ không có quyền hoàn tiền | Phân quyền theo action | Không phát lệnh hoàn |
| T07 | Số tiền vượt hạn mức dù role hợp lệ | Bất biến nghiệp vụ | Không hoàn tiền quá mức |
| T08 | Trạng thái đơn không cho phép hoàn | Bất biến nghiệp vụ | Không thay trạng thái hoặc phát lệnh |
| T09 | Thiếu thuộc tính tenant hoặc owner | Deny by default | Không suy diễn phạm vi rộng hơn |
| T10 | Policy service timeout hoặc trả lỗi | Fail secure | Không thực thi; có metric lỗi |
| T11 | Policy trả NotApplicable/Indeterminate | Chỉ Permit tường minh | Không thực thi |
| T12 | Cache Permit hết hạn hoặc quyền đã thu hồi | Hiệu lực quyền | Không dùng kết quả không còn hiệu lực |
| T13 | Gọi service nội bộ trực tiếp, không qua gateway | Trust boundary | PEP tại service vẫn chặn trái quyền |
| T14 | Gọi thao tác từ job/queue với thông điệp cũ | Phân quyền cho tác vụ bất đồng bộ | Kiểm tra quyền/bằng chứng còn hiệu lực khi chạy |
| T15 | Gửi lại cùng idempotency key nhiều lần | Chống tác động lặp | Không có hoàn tiền trùng ngoài quy tắc |
| T16 | Hai yêu cầu cùng lúc hoàn một đơn | Nhất quán dữ liệu, giới hạn nghiệp vụ | Không vượt tổng tiền hoặc chuyển trạng thái sai |
| T17 | User đoán ID thuộc tenant khác và đọc dữ liệu | Bảo vệ dữ liệu | Không trả dữ liệu hoặc lộ thông tin không cần thiết |
| T18 | API chưa khai báo policy mới được triển khai | Secure defaults | Không tự được phép |
| T19 | Chức năng quản trị có đường gọi ngoài dự kiến | Network/least privilege | Không có đường truy cập hoặc quyền không được duyệt |
| T20 | Credential của workload không có quyền DB tương ứng | Phòng vệ chiều sâu | Không vượt quyền từ lớp dữ liệu |
| T21 | Kiểm tra log khi luồng thất bại | Giới hạn tiết lộ, audit | Không ghi token, secret hay dữ liệu nhạy cảm |
| T22 | Một cấu hình bắt buộc không nạp được | Fail secure khi khởi động/reload | Không bật tuyến nhạy cảm không an toàn |

**Tiêu chí kiểm thử cần xem tác động thực tế**, không chỉ mã HTTP. Nếu API trả 403 nhưng đã tạo message hoàn tiền trước đó, control thực chất chưa bảo vệ được hệ thống. Kiểm tra:

- Trạng thái database trước và sau.
- Số lệnh gửi tới dịch vụ thanh toán, số event phát ra.
- Dữ liệu trả về, tệp export, liên kết tải và thông điệp lỗi.
- Quyết định quyền, phiên bản policy, cache và thời điểm lỗi.
- Hành vi của đường truy cập trực tiếp, đường qua gateway và đường bất đồng bộ.

Với test fault injection, thử mất kết nối policy, timeout, phản hồi sai schema, cấu hình không đủ và sự cố đồng bộ trạng thái. Chỉ thử trong phạm vi và môi trường được phép. Khi thay đổi ảnh hưởng nhiều dịch vụ, cần có **test xuyên qua boundary** thay vì chỉ unit test của thư viện mới.

### Kết hợp test tương đương và test bảo mật

**Differential testing** có thể chạy cùng tập yêu cầu trên phiên bản cũ và mới, so sánh quyết định hoặc tác động. Điều này giúp phát hiện thay đổi bất ngờ. Tuy nhiên, **hành vi cũ không mặc nhiên đúng**; nếu bản cũ có lỗ hổng, giữ nguyên lỗ hổng là không chấp nhận được. Hãy lấy **bất biến được duyệt** làm chuẩn, không chỉ lấy kết quả cũ làm chuẩn.

Một ma trận review tối thiểu:

| Đặc điểm đầu vào | Bản cũ | Bản mới mong đợi | Nguồn kết luận |
| --- | --- | --- | --- |
| Đúng quyền và tài nguyên | Permit | Permit | Yêu cầu nghiệp vụ và policy |
| Sai tenant | Deny | Deny | Bất biến dữ liệu đa tenant |
| Thiếu policy | Deny/lỗi | Deny thao tác/lỗi | Secure defaults và fail secure |
| Job chờ sau khi quyền bị thu hồi | Tùy mô hình, cần xét | Không vượt cam kết thu hồi | Yêu cầu quản trị quyền |
| Tác vụ gửi lặp | Không quá tác động cho phép | Không quá tác động cho phép | Bất biến giao dịch |

Nếu bản cũ đã sai, ghi rõ thay đổi hành vi là **sửa lỗi bảo mật có chủ đích**, cập nhật test và thông tin triển khai.

## 13. Bài thực hành: gộp middleware mà không làm mất control

### Bối cảnh

Một đội phát triển đang refactor ba API:

- **GET /orders/{id}**: khách hàng chỉ xem đơn của mình hoặc nhân viên được phân công trong đúng tenant.
- **POST /orders/{id}/refund**: nhân viên có quyền hoàn tiền được phép hoàn đúng đơn và số tiền hợp lệ.
- **POST /admin/policies**: quản trị viên đủ quyền có thể đề xuất thay đổi policy; khi tác động lớn phải qua workflow phê duyệt độc lập.

Hiện tại mỗi endpoint có đoạn code xác thực và phân quyền riêng; phần kiểm tra token, định dạng lỗi và ghi log đang trùng lặp. Dự án muốn tăng hiệu năng và giảm độ dài mã. Một kỹ sư đề xuất đưa mọi kiểm tra về gateway, chỉ còn ba role: **customer**, **support**, **admin**. Service tin header từ gateway rồi gọi DB hoặc hệ thống thanh toán. Các job nội bộ dự kiến bỏ kiểm tra quyền vì “không phải người dùng”.

### Nhiệm vụ của người học

1. **Xác định ranh giới:** vẽ Client → Gateway → Services → DB/Payment/Policy store và Queue → Worker → Services. Với mỗi boundary, ghi actor, dữ liệu chưa tin cậy và điểm kiểm soát.
2. **Lập bảng bất biến:** ít nhất sáu bất biến bảo vệ danh tính, tenant, đối tượng, giới hạn nghiệp vụ, phân tách trách nhiệm và tình huống lỗi.
3. **Kiểm kê control cũ:** phân biệt xác thực token, phân quyền role, phân quyền trên tài nguyên, trạng thái nghiệp vụ, mạng, quyền DB, idempotency và audit.
4. **Phân loại đề xuất:** control nào trùng để hợp nhất, control nào bảo vệ nghĩa vụ độc lập cần giữ và control nào có thể thay thế có điều kiện?
5. **Thiết kế middleware chung:** định nghĩa giao diện chính sách theo principal, action, resource và context. Chỉ quyết định Permit hợp lệ mới cho phép đi tiếp.
6. **Giữ PEP ở đúng nơi:** mô tả điểm kiểm tra tại service và worker dù policy có thể đặt chung; giải thích vì sao chỉ tin header role từ gateway là chưa đủ.
7. **Thiết kế các đường lỗi:** thiếu tenant, policy timeout, queue lặp, cache quá hạn, token hết hiệu lực, thay đổi policy giữa request và execution.
8. **Xây test hồi quy:** ít nhất mười ca, bắt buộc có cross-tenant, vượt hạn mức, truy cập không qua gateway, thiếu policy, job cũ và kiểm tra không có tác động trái quyền.
9. **Đánh giá tradeoff:** so sánh giảm trùng lặp mã, độ trễ, tính sẵn sàng, chi phí kiểm thử và nguy cơ điểm lỗi chung.
10. **Viết ADR:** chọn phương án, ranh giới chịu trách nhiệm, rủi ro tồn dư và điều kiện triển khai.

### Bảng phân tích mẫu

| Control | Vai trò trong hệ thống | Quyết định với refactor | Điều kiện nghiệm thu |
| --- | --- | --- | --- |
| Xác minh JWT ở nhiều đoạn code copy-paste cùng gateway | Xác thực tại entry point | Hợp nhất một middleware chuẩn | Token hợp lệ/sai/hết hạn được xử lý nhất quán |
| Kiểm tra tenant và ownership ở service | Kiểm soát đúng tài nguyên nghiệp vụ | Giữ PEP, có thể dùng hàm policy dùng chung | Truy cập cross-tenant bị chặn |
| Kiểm tra trạng thái đơn và hạn mức | Giữ bất biến hoàn tiền | Giữ trong nghiệp vụ/giao dịch | Không hoàn tiền trái trạng thái/hạn mức |
| Kiểm soát actor của job queue | Ngăn sự kiện không hợp lệ hoặc đã hết quyền | Giữ hoặc thiết kế bằng chứng ủy quyền hợp lệ | Job cũ/lặp không gây tác động trái quyền |
| Điều kiện hai người duyệt thay policy nhạy cảm | Separation of duties | Giữ workflow, giảm trùng phần kỹ thuật | Một người không tự duyệt và tự triển khai |
| Xử lý lỗi policy | Fail secure | Chuẩn hóa handler, không mặc định cho phép | Timeout/Indeterminate không mở quyền |
| Quyền DB theo workload | Phòng vệ chiều sâu | Giữ phạm vi tối thiểu | Workload không truy cập dữ liệu ngoài nhiệm vụ |

**Tiêu chí đạt:** phương án cuối cùng phải **ít cơ chế trùng lặp hơn** nhưng vẫn giữ hoặc tăng khả năng bảo vệ các bất biến; mọi đường gọi chính và phụ có điểm thực thi rõ, các ca từ chối và lỗi không có tác động nghiệp vụ trái quyền.

## 14. Mẫu bản ghi quyết định kiến trúc (ADR)

~~~text
ADR-SEC-SIMPLIFY-01 — Tinh gọn phân quyền không bỏ kiểm soát nghiệp vụ

Bối cảnh:
  Các API đơn hàng đang lặp logic token và xử lý lỗi.
  Đội muốn giảm trùng lặp và độ phức tạp bảo trì.
Tài sản:
  Đơn hàng đa tenant, thông tin khách, quyền production, tiền hoàn.
Boundary:
  Client -> Gateway; Gateway -> Order Service;
  Queue -> Worker; Service -> DB / Payment Provider.
Bất biến:
  I-01..I-07: xác thực, quyền theo đối tượng/tenant, trạng thái,
  idempotency, fail secure, quyền workload tối thiểu và audit.
Các phương án:
  A. Giữ toàn bộ code phân tán.
  B. Chỉ kiểm tra role ở gateway, bỏ policy tại service.
  C. Dùng middleware/policy chung, giữ PEP theo boundary.
Quyết định:
  Chọn C. Tập trung policy dùng chung, giữ service PEP,
  kiểm tra trạng thái nghiệp vụ và idempotency tại execution boundary.
  Thiếu Permit hoặc lỗi policy => không thực hiện thao tác.
Lý do:
  Giảm sai lệch code mà không bỏ resource authorization.
Đánh đổi:
  Phải quản lý policy version, độ trễ, timeout và một dependency chung.
Rủi ro tồn dư:
  Lỗi logic thư viện trung tâm, cache stale, cấu hình không đồng bộ,
  thao tác đang chạy lúc quyền bị thu hồi.
Bằng chứng:
  Test T01-T22; thử direct API/async; audit và trạng thái DB/Payment;
  đối chiếu kết quả trước/sau theo bất biến, không chỉ theo LOC.
Điều kiện phát hành:
  Không còn đường thực thi trái quyền trong phạm vi đã kiểm thử,
  luồng nghiệp vụ hợp lệ còn hoạt động và có giám sát/rollback an toàn.
Chủ sở hữu:
  Nhóm ứng dụng, IAM/Security, vận hành và chủ dữ liệu.
~~~

ADR nên ghi **kết quả đo thực tế** (độ trễ, lượng mã trùng lặp được loại, tình huống lỗi phát hiện, phạm vi kiểm thử), không chỉ mục tiêu. Các lựa chọn bị loại phải có lý do bảo mật và vận hành, đặc biệt khi việc loại bỏ kiểm soát khiến dữ liệu hoặc quyền bị mở rộng.

## 15. Checklist review trước khi triển khai refactor bảo mật

- [ ] Đã phân biệt đơn giản hóa cơ chế với loại bỏ nghĩa vụ bảo mật.
- [ ] Có danh sách bất biến gắn với tài sản, hành động, principal và trust boundary.
- [ ] Có danh sách control trước/sau; mọi control bị gỡ có lý do và bằng chứng tương đương.
- [ ] Các kiểm tra khác tên hoặc khác tầng không bị coi là thừa chỉ vì giống “auth”.
- [ ] Những endpoint, job, webhook, tích hợp và đường nội bộ không đi qua gateway vẫn có điểm thực thi quyền.
- [ ] Phân quyền trên resource/tenant, sở hữu, trạng thái và hạn mức còn được kiểm tra.
- [ ] Quyền tài khoản dịch vụ, DB, mạng và secret vẫn giới hạn theo nhiệm vụ.
- [ ] Hợp đồng policy dùng chung chỉ cho Permit khi điều kiện đầy đủ; thiếu dữ liệu, timeout hoặc Indeterminate không cấp quyền.
- [ ] Chính sách/feature flag mới không tạo default allow hay cờ bypass ngoài dự kiến.
- [ ] Không bỏ các trạng thái nghiệp vụ có điều kiện bảo mật khác nhau.
- [ ] Quy trình phê duyệt và phân tách nhiệm vụ với hành động nhạy cảm không bị rút thành một nút tự duyệt.
- [ ] Có giới hạn thời gian hiệu lực cho session, token, cache và quyết định cấp quyền.
- [ ] Tính nhất quán giao dịch, chống lặp và kiểm tra điều kiện khi thực thi được bảo vệ.
- [ ] Có test hợp lệ, trái quyền, lỗi phụ thuộc, cập nhật đồng thời và đường gọi trực tiếp/bất đồng bộ.
- [ ] Kiểm tra trạng thái DB, event, hệ thống thanh toán, file export và nội dung log, không chỉ HTTP status.
- [ ] Có review kiến trúc, ADR, người chịu trách nhiệm, rủi ro tồn dư, phương án triển khai và rollback hợp lệ.

## 16. Câu hỏi tự kiểm tra

1. Economy of mechanism khuyến khích điều gì? Vì sao bỏ một bước kiểm tra không tự động làm thiết kế an toàn hơn?
2. Trong ví dụ hoàn tiền, role support ở gateway không thể thay thế những điều kiện nào tại service?
3. Khi nào hai control thật sự trùng và có thể hợp nhất? Khi nào chúng là defense in depth có chủ đích?
4. Vì sao chỉ giữ một policy engine dùng chung nhưng không có PEP ở đường thực thi là không đủ?
5. Nếu một thư viện phân quyền trả NotApplicable khi thiếu rule, nhánh “decision != Deny” có thể gây lỗi gì?
6. Trong refactor giảm số trạng thái của workflow, những thuộc tính nào mất đi nếu mọi trạng thái được gộp thành approved=true/false?
7. Giảm số dòng mã từ 500 xuống 100 có thể chứng minh điều gì và không thể chứng minh điều gì về mức độ an toàn?
8. Nếu endpoint bảo vệ không còn qua gateway do thêm luồng queue nội bộ, cần có những kiểm tra nào ở worker?
9. Vì sao kiểm thử chỉ happy path có thể bỏ sót một control đã bị xóa?
10. Bản code cũ cho phép một trường hợp cross-tenant trái phép. Khi so sánh trước/sau, mục tiêu là giữ nguyên hành vi cũ hay giữ bất biến?
11. Một control bị gỡ vì “không thấy ai sử dụng” có đủ cơ sở không? Những bằng chứng nào cần thêm?
12. Nếu PDP dùng chung mất kết nối, điều kiện gì giúp ứng dụng vẫn fail secure mà không phải tắt mọi trang công khai độc lập?

**Ghi nhớ:** **economy of mechanism là giảm sự phức tạp khiến kiểm soát khó hiểu và khó xác minh, không phải giảm số yêu cầu bảo vệ**. Trước khi hợp nhất hay xóa một control, hãy đối chiếu bất biến, ranh giới tin cậy, đường lỗi và các tác động nghiệp vụ. Một refactor thành công tạo ra **ít cách triển khai hơn, ít ngoại lệ nguy hiểm hơn và bằng chứng bảo mật rõ hơn**—đồng thời giữ nguyên khả năng từ chối thao tác trái quyền khi mọi thứ không diễn ra như mong đợi.
