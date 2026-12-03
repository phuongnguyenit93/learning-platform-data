# Xử lý lỗi Policy Decision Point (PDP)

## 1. Mục tiêu: lỗi phân quyền không được biến thành quyền truy cập

Trong hệ thống áp dụng **fail secure**, khi thành phần đưa ra quyết định phân quyền bị lỗi, ứng dụng phải giữ được các bất biến bảo mật: dữ liệu không bị đọc trái phép, trạng thái nghiệp vụ không bị thay đổi trái quyền, và thao tác nhạy cảm không được thực thi chỉ vì hệ thống chưa thể xác minh điều kiện cho phép.

**Policy Decision Point (PDP)** là thành phần đánh giá một yêu cầu phân quyền theo chính sách và trả về quyết định, chẳng hạn `Permit` hoặc `Deny`. **Policy Enforcement Point (PEP)** là nơi thực thi quyết định đó bằng cách cho phép hoặc chặn thao tác. Khi PDP gặp timeout, mất kết nối, thiếu thuộc tính hoặc không thể đánh giá chính sách, PEP phải xử lý sự cố theo thiết kế trước; **không suy diễn rằng “không nhận được Deny” nghĩa là Permit**.

Bài học thuộc chương **Fail secure** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, hướng tới việc vận dụng **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

Học xong bài, bạn có thể:

- Giải thích vai trò PDP, PEP và nguồn thuộc tính chính sách trong một quyết định truy cập.
- Phân biệt một quyết định từ chối hợp lệ với lỗi kỹ thuật, kết quả không áp dụng và quyết định không xác định.
- Thiết kế nhánh xử lý `timeout`, lỗi mạng, lỗi chính sách, thiếu dữ liệu và lỗi định dạng phản hồi theo hướng **không cấp quyền**.
- Xác định điều kiện sử dụng cache, chế độ suy giảm và cơ chế truy cập khẩn cấp mà không vô tình tạo đường bỏ qua phân quyền.
- Thiết kế kiểm thử lỗi, quan sát vận hành và các tiêu chí nghiệm thu có thể kiểm chứng.

## 2. PDP nằm ở đâu trong kiến trúc kiểm soát truy cập?

Trong mô hình phân quyền tách biệt, thường có các vai trò sau:

| Thành phần | Trách nhiệm | Điều không nên nhầm lẫn |
| --- | --- | --- |
| **PEP** (Policy Enforcement Point) | Chặn hoặc cho phép hành động thực tế sau khi nhận quyết định hợp lệ | PEP không được tự chuyển lỗi PDP thành `Permit` |
| **PDP** (Policy Decision Point) | Đánh giá chính sách theo người gọi, hành động, tài nguyên, ngữ cảnh | PDP ra quyết định, nhưng không tự ngăn được API ghi dữ liệu nếu PEP bỏ qua |
| **PIP** (Policy Information Point) | Cung cấp thuộc tính đáng tin cho quyết định: vai trò, tenant, quyền sở hữu, trạng thái tài nguyên | Thuộc tính do client gửi chưa xác minh không tự trở thành nguồn tin cậy |
| **PAP** (Policy Administration Point) | Quản lý và phân phối chính sách, phiên bản, quy trình phê duyệt | Thay đổi policy phải được kiểm soát; file policy chưa nạp không phải lý do bỏ kiểm tra |

```mermaid
flowchart LR
    U[Người dùng hoặc dịch vụ] --> API[API / PEP]
    API -->|subject, action, resource, context| PDP[PDP]
    PDP <-->|Thuộc tính đáng tin| PIP[PIP]
    PAP[PAP / chính sách được duyệt] --> PDP
    PDP -->|Permit / Deny / Không áp dụng / Lỗi| API
    API -->|Chỉ khi Permit hợp lệ| B[(Thao tác nghiệp vụ)]
    API -->|Mọi trường hợp khác| X[Từ chối thao tác / báo lỗi phù hợp]
```

**Ranh giới tin cậy quan trọng** nằm giữa yêu cầu đầu vào và PEP, PEP và PDP, PDP và PIP, cùng PEP và dữ liệu nghiệp vụ. Một kết nối có TLS hoặc nằm trong mạng nội bộ không tự bảo đảm rằng phản hồi phân quyền đúng với hành động và đối tượng hiện tại. PEP phải biết phản hồi nào thuộc yêu cầu nào, đến từ nguồn đáng tin nào, còn hiệu lực hay không và có đủ điều kiện để thực thi hay không.

**Ví dụ xuyên suốt:** hệ thống quản lý đơn hàng nhiều tenant có API `POST /orders/{id}/refund`. Nhân viên hỗ trợ chỉ được hoàn tiền cho đơn thuộc tenant của mình, có quyền `orders.refund`, số tiền trong giới hạn đã phê duyệt và trạng thái đơn cho phép hoàn. PEP yêu cầu PDP xác minh các điều kiện trước khi phát lệnh hoàn tiền. Nếu PDP im lặng, thiếu `tenant_id` hoặc trả một kết quả không hiểu được, API không được phát lệnh hoàn tiền.

## 3. Phân biệt bốn kết quả logic của việc đánh giá chính sách

Một số bộ máy chính sách hỗ trợ các kết quả tương tự `Permit`, `Deny`, `NotApplicable`, `Indeterminate`; tên gọi và ngữ nghĩa cụ thể tùy công nghệ. Bài này dùng chúng làm **mô hình khái niệm** để thiết kế PEP.

| Kết quả | Ý nghĩa ở tầng quyết định | PEP có thực thi hành động bảo vệ không? | Hướng xử lý |
| --- | --- | --- | --- |
| **Permit** | Có chính sách cho phép phù hợp và các điều kiện cần đã đạt | **Có**, nếu phản hồi hợp lệ, đúng yêu cầu và các nghĩa vụ bắt buộc đã đáp ứng | Tiếp tục trong đúng phạm vi được cấp |
| **Deny** | Chính sách xác định rằng người gọi không được phép | **Không** | Từ chối có kiểm soát |
| **NotApplicable** | Không có quy tắc nào áp dụng | **Không** | Từ chối theo mặc định; rà soát thiếu rule nếu cần |
| **Indeterminate** | Không thể kết luận do thiếu dữ liệu hoặc lỗi đánh giá | **Không** | Từ chối thao tác; ghi nhận và khắc phục lỗi |

Ngoài bốn kết quả trên, các tình huống như HTTP timeout, kết nối bị đóng, phản hồi sai schema, chữ ký/nguồn phản hồi không hợp lệ, hoặc thiếu ràng buộc bắt buộc đều phải dẫn tới trạng thái **không có quyết định Permit sử dụng được**.

Quy tắc thực thi cốt lõi:

```text
permit_to_execute =
    authenticated_request
    AND trustworthy_request_attributes
    AND valid_pdp_response_for_exact_request
    AND decision == Permit
    AND all_required_constraints_and_obligations_satisfied

if NOT permit_to_execute:
    do_not_perform_protected_operation
```

Điểm tinh tế là **“không cấp quyền” không nhất thiết phải trả cùng một mã HTTP**. PEP có thể trả `403 Forbidden` khi chính sách từ chối hợp lệ, còn `503 Service Unavailable` khi PDP đang gián đoạn. Dù mã lỗi khác nhau, **tác động nghiệp vụ được bảo vệ vẫn không xảy ra**. Nếu không xác thực được người gọi, `401 Unauthorized` thường phù hợp. API có thể dùng `404 Not Found` theo chính sách để không tiết lộ sự tồn tại của tài nguyên; lựa chọn này phải thống nhất và không làm lộ thông tin ở chỗ khác.

## 4. Lập bảng lỗi trước khi viết mã

Nếu chưa xác định ứng dụng phản ứng ra sao khi PDP không thể hoạt động, một nhánh `except` thuận tiện có thể vô tình xóa sạch lớp bảo vệ. Hãy thiết kế bảng lỗi cùng với chính sách truy cập.

| Nhóm lỗi | Ví dụ thực tế | Rủi ro nếu xử lý sai | Hành vi mong đợi |
| --- | --- | --- | --- |
| **Kết nối** | PDP mất mạng, DNS lỗi, TLS không xác minh được | PEP bỏ kiểm tra để “giữ dịch vụ hoạt động” | Không cấp quyền; báo sự cố phụ thuộc |
| **Thời gian** | PDP phản hồi quá ngưỡng thời gian | PEP coi chậm là `Permit` hoặc chờ vô hạn | Giới hạn timeout; không thực hiện thao tác khi hết hạn |
| **Đánh giá** | Chính sách lỗi cú pháp, không có policy bundle hợp lệ | Quy tắc cũ bị thay bởi wildcard mặc định | Không cấp quyền; cảnh báo lỗi cấu hình |
| **Dữ liệu đầu vào** | Thiếu role, tenant, owner, trạng thái tài nguyên | Dùng giá trị rộng hơn hoặc tenant mặc định | Không cấp quyền đối với thao tác cần thuộc tính đó |
| **Phản hồi** | JSON sai schema, `decision: null`, giá trị chưa biết | Kiểm tra `decision != Deny` rồi cho phép | Chỉ chấp nhận `Permit` đúng schema và đúng yêu cầu |
| **Ngữ cảnh** | Kết quả của request A bị gắn nhầm vào request B | Quyết định hợp lệ bị dùng sai chủ thể hoặc đối tượng | Kiểm tra request ID/ràng buộc, phạm vi và hiệu lực của phản hồi |
| **Cache** | `Permit` cũ còn sau khi người dùng bị thu hồi quyền | Tiếp tục cấp quyền từ cache không còn hợp lệ | Thiết kế vô hiệu hóa, TTL và quy tắc sử dụng phù hợp độ nhạy |
| **Nghĩa vụ** | PDP trả `Permit` kèm yêu cầu xác thực bổ sung hoặc che dữ liệu, nhưng PEP không thực hiện được | Cho phép vượt quá phạm vi mà policy dự tính | Không tiếp tục nếu nghĩa vụ bắt buộc chưa hoàn thành |
| **Triển khai** | PDP và PEP dùng hai phiên bản schema/policy khác nhau | Diễn giải sai một kết quả | Từ chối phản hồi không tương thích; đồng bộ phiên bản |

Một lỗi chính sách cần được ghi nhận riêng với việc người dùng thật sự không có quyền. Phân loại đó giúp đội vận hành biết khi nào cần sửa cấu hình, khôi phục hạ tầng hoặc điều tra tấn công mà không phải mở rộng quyền tạm thời.

## 5. Thiết kế một PEP xử lý lỗi PDP theo hướng fail secure

Các yêu cầu kỹ thuật tối thiểu cho điểm thực thi quyền:

1. Xác thực người gọi và xác định tài nguyên/thuộc tính quan trọng từ nguồn đáng tin trước khi quyết định quyền.
2. Xây dựng yêu cầu PDP có đủ `subject`, `action`, `resource`, `tenant`, `context`, và định danh tương quan nếu giao thức hỗ trợ.
3. Đặt **timeout hữu hạn** và giới hạn thử lại, tránh yêu cầu treo vô hạn hoặc gây quá tải dây chuyền.
4. Chỉ chấp nhận **`Permit` tường minh** từ nguồn PDP đã được xác minh với phản hồi đúng schema, đúng request, đúng phiên bản giao thức.
5. Kiểm tra các điều kiện/obligation bắt buộc trong phản hồi trước khi thực hiện thao tác.
6. Từ chối khi không có `Permit` hợp lệ, đồng thời tạo tín hiệu vận hành an toàn khi có lỗi.
7. Bảo đảm không có thay đổi dữ liệu, phát sự kiện hoặc gọi hệ thống thanh toán **trước** khi kiểm tra được cho phép.

### Ví dụ giả mã Python

```python
from enum import Enum


class Decision(Enum):
    PERMIT = "Permit"
    DENY = "Deny"
    NOT_APPLICABLE = "NotApplicable"
    INDETERMINATE = "Indeterminate"


def authorize_refund(actor, order, amount, pdp_client):
    # Dữ liệu actor là kết quả xác thực phía máy chủ;
    # order lấy từ kho dữ liệu đáng tin, không từ body của client.
    if actor is None or not actor.authenticated:
        return False, "unauthenticated"
    if order is None or actor.tenant_id is None:
        return False, "missing_context"
    if actor.tenant_id != order.tenant_id or amount <= 0:
        return False, "scope_mismatch"

    authorization_request = {
        "subject": actor.id,
        "action": "orders.refund",
        "resource": order.id,
        "tenant": order.tenant_id,
        "amount": amount,
        "order_status": order.status,
    }

    try:
        # Hợp đồng PDP phải định nghĩa timeout và cách xác minh kết quả.
        result = pdp_client.evaluate(authorization_request, timeout_ms=250)
    except (TimeoutError, ConnectionError, ValueError):
        # Ghi số liệu/cảnh báo ở tầng phù hợp, tránh ghi bí mật vào log.
        return False, "pdp_unavailable"

    if not valid_response_for_request(result, authorization_request):
        return False, "invalid_pdp_response"
    if result.decision != Decision.PERMIT:
        return False, "not_permitted"
    if not required_obligations_satisfied(result, actor, order):
        return False, "unsatisfied_obligation"

    return True, "permitted"


def refund_handler(request, order_id, amount):
    actor = authenticated_principal(request)
    order = order_repository.find(order_id)
    allowed, reason = authorize_refund(actor, order, amount, pdp_client)

    if not allowed:
        # map_error_to_http_status phân biệt lỗi quyền với sự cố PDP,
        # nhưng trong mọi trường hợp không phát lệnh hoàn tiền.
        return response(map_error_to_http_status(reason))

    # Thao tác thực tế cần kiểm soát chuyển trạng thái, giới hạn số tiền,
    # tính nhất quán giao dịch và chống xử lý lặp ở tầng nghiệp vụ.
    return execute_refund_with_business_invariants(order, amount)
```

Đây là **giả mã để học thiết kế**, không phải SDK PDP hoàn chỉnh: `valid_response_for_request`, `required_obligations_satisfied`, `map_error_to_http_status`, cách xác thực và thực thi hoàn tiền phải được triển khai theo ngữ cảnh. Giá trị timeout `250 ms` chỉ là ví dụ; ngưỡng thật phụ thuộc ngân sách độ trễ và đặc tính hệ thống, cần đo và kiểm thử. Không bắt mọi ngoại lệ rồi bí mật trả `Permit`; hãy để lỗi không dự kiến được xử lý ở biên an toàn, ghi nhận được và không thực hiện tác vụ nhạy cảm.

### Các anti-pattern nên loại bỏ

```python
# SAI: không có phản hồi PDP được hiểu là cho phép.
decision = pdp_client.evaluate(...) or "Permit"

# SAI: chỉ chặn Deny, mọi kết quả khác đều được phép.
if decision != "Deny":
    execute_sensitive_action()

# SAI: phản hồi lỗi làm bỏ qua toàn bộ kiểm tra.
try:
    decision = pdp_client.evaluate(...)
except Exception:
    decision = "Permit"
```

Cách đúng là **chấp nhận duy nhất một quyết định cho phép hợp lệ**, và **phân biệt lỗi hạ tầng với việc người dùng không đủ quyền trong thông tin vận hành**, dù cả hai đều ngăn thao tác.

## 6. Cache quyết định quyền: bảo vệ tính sẵn sàng nhưng không làm mất hiệu lực thu hồi

Cache có thể giúp hệ thống tiếp tục xử lý khi PDP tạm gián đoạn; tuy nhiên, **`Permit` trong cache không mặc nhiên an toàn khi chính sách, người dùng hoặc tài nguyên đã thay đổi**.

Ví dụ: nhân viên được quyền hoàn tiền lúc 09:00, nhưng quyền bị thu hồi lúc 09:05. Nếu cache `Permit` có hiệu lực một giờ, hệ thống có thể tiếp tục cho phép hoàn tiền dù người đó đã bị thu hồi quyền. Cache không chính xác có thể tạo ra “fail open” dù code chỉ kiểm tra `Permit`.

Khi đánh giá cache, cần trả lời rõ:

| Câu hỏi thiết kế | Ý nghĩa bảo mật |
| --- | --- |
| Khóa cache gồm những gì? | Phải ràng buộc vào danh tính, tenant, hành động, tài nguyên, thuộc tính ngữ cảnh liên quan và phiên bản chính sách; tránh dùng kết quả của yêu cầu này cho yêu cầu khác |
| Quyết định hết hạn khi nào? | Phải có thời hạn rõ ràng; thời gian hợp lệ phụ thuộc tác động nếu quyền thay đổi |
| Làm sao xử lý thu hồi quyền? | Cần cơ chế làm mới hoặc vô hiệu hóa tương ứng với yêu cầu thu hồi; quy định cửa sổ hiệu lực tối đa |
| Điều kiện nào khiến cache vô hiệu? | Thay đổi quyền sở hữu, tenant, trạng thái đơn, số tiền, chính sách hay danh tính có thể làm quyết định cũ không còn đúng |
| Có được dùng cache khi PDP chết không? | Chỉ khi được kiến trúc phê duyệt rõ cho loại thao tác đó, dữ liệu cache đáng tin và còn hợp lệ theo mọi ràng buộc |

**Với thao tác rủi ro cao** như hoàn tiền, thay quyền quản trị hoặc xuất dữ liệu nhạy cảm, lựa chọn an toàn thường là yêu cầu quyết định còn hiệu lực và **không dùng Permit cũ làm phương án cứu hộ nếu không chứng minh được tính hợp lệ**. Với tác vụ rủi ro thấp hơn, cache có thể được dùng theo một chính sách rủi ro đã duyệt và có bằng chứng về phạm vi, thời hạn, vô hiệu hóa.

`Deny` trong cache có thể khiến người dùng hợp lệ bị từ chối sau khi vừa được cấp quyền, gây vấn đề khả dụng; điều đó cũng cần thiết kế, dù không tạo hành vi cấp quyền trái phép. Mục tiêu là xác định đúng tính nhất quán của chính sách và giới hạn tác động vận hành.

## 7. Retry, circuit breaker và chế độ suy giảm

Khi PDP gián đoạn, hàng nghìn PEP đồng loạt thử lại có thể làm sự cố nặng thêm. **Retry, timeout và circuit breaker** hỗ trợ độ ổn định, nhưng **không thay đổi điều kiện cấp quyền**.

- **Timeout hữu hạn:** PEP có giới hạn chờ nằm trong ngân sách xử lý yêu cầu; hết thời gian thì không cho thao tác được bảo vệ.
- **Retry có giới hạn:** chỉ thử lại khi hợp lý, có khoảng giãn và jitter nếu cần; yêu cầu đánh giá chính sách nên không tạo tác động nghiệp vụ. Không đợi vô hạn để tìm một quyết định mong muốn.
- **Circuit breaker:** khi PDP liên tục lỗi, PEP dừng gọi trong khoảng phù hợp để tránh thác lỗi, trả trạng thái dịch vụ không sẵn sàng cho thao tác cần PDP. **Circuit open không đồng nghĩa với Permit**.
- **Bulkhead/giới hạn tài nguyên:** cô lập tải truy vấn PDP để sự cố phân quyền không làm cạn toàn bộ tài nguyên hệ thống.
- **Khôi phục:** kiểm tra lại tính sẵn sàng, policy/version, thuộc tính và phản hồi hợp lệ trước khi cho phép luồng bình thường trở lại.

Một số hành động có thể tiếp tục trong **chế độ suy giảm (degraded mode)** nếu **đã có chính sách cho phép độc lập, cụ thể và an toàn**. Chẳng hạn, nội dung hướng dẫn công khai có thể được phục vụ qua một tuyến đã được đánh dấu public và không phụ thuộc PDP. Ngược lại, thao tác `POST /orders/{id}/refund` phải dừng nếu không có quyết định phân quyền hợp lệ.

Không thiết kế một cờ toàn cục kiểu `AUTHORIZATION_DISABLED=true` để “chữa cháy”. Một cờ như vậy có thể mở quyền cho cả các endpoint nhạy cảm và trở thành bề mặt tấn công mới.

### Khi hàng đợi hoặc workflow không thể chạy ngay

Với tác vụ bất đồng bộ, **nhận yêu cầu vào hàng đợi không giống với quyền thực hiện tác vụ sau đó**. Nếu quyền có thể bị thu hồi hoặc trạng thái tài nguyên thay đổi trong thời gian chờ, bộ xử lý cần kiểm tra quyền hoặc bằng chứng ủy quyền còn hiệu lực ở thời điểm thực thi theo mô hình đã chọn. Không tự giả định `Permit` ở lúc xếp hàng còn đủ cho hành động sau này.

Đối với thao tác thay đổi tiền hoặc trạng thái quan trọng, thiết kế thêm tính idempotent, ràng buộc giao dịch và quy tắc nghiệp vụ để giảm tác động của retry hoặc xử lý lặp. Những biện pháp này bổ sung cho phân quyền, không thay nó.

## 8. Quyền khẩn cấp (break-glass) phải được thiết kế tường minh

Một số hệ thống cần khả năng truy cập khẩn cấp khi dịch vụ phân quyền chính gặp sự cố. Phương án này phải là **đường quyền dự phòng được phê duyệt từ trước**, không phải nhánh `except` tự cho phép.

Các yêu cầu thường gặp gồm: tài khoản riêng được kiểm soát nghiêm ngặt; xác thực mạnh; quyền hạn nhỏ nhất có thể; thời hạn ngắn; lý do và người phê duyệt nếu quy trình yêu cầu; ghi dấu kiểm toán; cảnh báo ngay khi sử dụng; thu hồi tự động và rà soát sau sự kiện. Phải tránh một tài khoản quản trị dùng chung không kiểm soát hoặc cho phép tất cả người dùng khi PDP lỗi.

Đối với các hệ thống mà không thể duy trì đường quyền dự phòng an toàn, **dừng thao tác nhạy cảm** là quyết định thiết kế hợp lý. Kịch bản phục hồi vận hành cần được xây dựng và diễn tập từ trước.

## 9. Giảm bề mặt tấn công và phòng vệ chiều sâu quanh PDP

Tập trung hóa phân quyền có lợi cho quản lý chính sách nhưng cũng khiến PDP trở thành thành phần quan trọng cần được bảo vệ. Nhóm thiết kế nên:

1. **Giới hạn nguồn gọi PDP:** chỉ cho workload được phép, xác thực giữa các dịch vụ, không công khai giao diện quản trị và endpoint nội bộ không cần thiết.
2. **Giới hạn quyền quản lý chính sách:** phân tách quyền sửa, phê duyệt và triển khai policy; ghi nhận phiên bản; không cho thay đổi chính sách nhạy cảm qua đường debug.
3. **Xác minh nguồn thuộc tính:** PIP cung cấp thuộc tính đáng tin; kiểm soát quyền đọc dữ liệu thuộc tính; tránh coi header/claim chưa được kiểm tra là nguồn xác thực.
4. **Giới hạn quyền PEP và dịch vụ nghiệp vụ:** tài khoản DB hoặc dịch vụ xử lý thanh toán chỉ có quyền phù hợp; nếu PEP sai logic, lớp quyền dữ liệu và bất biến nghiệp vụ vẫn hạn chế hậu quả.
5. **Thu hẹp phản hồi và log:** chỉ truyền các thuộc tính cần cho quyết định, tránh trả chính sách nội bộ, token, bí mật hoặc dữ liệu cá nhân không cần thiết về client/log.
6. **Giám sát tính toàn vẹn và phiên bản:** kiểm soát nội dung policy, cơ chế phân phối và tương thích schema giữa PEP/PDP để tránh “policy drift”.

Một PDP hoạt động tốt không bù được cho PEP sai; một PEP kiểm tra chặt nhưng lấy `tenant_id` từ tham số do client tùy ý sửa vẫn có thể ra quyết định sai. **Defense in depth** đòi hỏi cả thực thi đúng, dữ liệu thuộc tính đáng tin và phạm vi quyền tối thiểu.

## 10. Quan sát vận hành khi PDP bị lỗi

Thiết kế fail secure phải **phát hiện được** và **khôi phục được** sự cố. Nếu mọi lỗi đều trở thành một thông báo “Không có quyền”, người trực vận hành khó biết hệ thống đang bị chặn vì chính sách hay vì hạ tầng.

Các tín hiệu hữu ích:

| Tín hiệu | Dùng để hiểu điều gì? | Lưu ý |
| --- | --- | --- |
| Tỷ lệ `Permit`, `Deny`, `NotApplicable`, `Indeterminate` | Chính sách có thay đổi đột ngột hoặc có route thiếu rule không? | Phân biệt theo dịch vụ/hành động với mức nhạy cảm phù hợp |
| Timeout, lỗi mạng, lỗi schema, lỗi tải policy | PDP/PIP có đang gặp sự cố kỹ thuật? | Dùng mã lỗi phân loại rõ, không ghi bí mật |
| Độ trễ PDP (p50/p95/p99) | Có nguy cơ vượt ngân sách xử lý yêu cầu? | Đặt cảnh báo theo đặc tính ứng dụng |
| Số yêu cầu bị từ chối vì PDP không khả dụng | Tác động đến người dùng và nghiệp vụ | Không coi đây là bằng chứng người dùng thiếu quyền |
| Phiên bản policy, thời điểm cập nhật | Có lệch phiên bản giữa triển khai và cache? | Hạn chế người được xem cấu hình chi tiết |
| Trạng thái circuit breaker và cache | Có đang phụ thuộc cache cũ hoặc tạm ngừng gọi PDP? | Theo dõi thời hạn, tỷ lệ cache hit và thu hồi |
| Số lần dùng break-glass | Có truy cập ngoại lệ không mong muốn? | Cảnh báo kịp thời và rà soát theo quy trình |

**Ví dụ cấu trúc sự kiện an toàn:** `timestamp`, `service`, `endpoint_class`, `action`, `decision_category`, `failure_type`, `policy_version`, `correlation_id`, `latency_ms`. Tránh ghi nguyên token, thông tin tài khoản nhạy cảm, nội dung tài liệu hoặc tham số thanh toán không cần thiết. Phải bảo vệ hệ thống log và kiểm soát thời gian lưu.

Về phản hồi người dùng, chọn thông điệp rõ nhưng tiết chế: “Tạm thời không thể xử lý thao tác, vui lòng thử lại” khi PDP mất kết nối; không công khai nội dung policy hay sơ đồ hệ thống nội bộ.

## 11. Kiểm thử: chứng minh “PDP lỗi → không có tác động trái quyền”

Chỉ kiểm tra mã HTTP là chưa đủ. Với thao tác `refund`, cần xác minh **không phát lệnh hoàn tiền**, **không thay trạng thái đơn**, **không phát sự kiện thành công**, và **không lộ dữ liệu** nếu PDP không trả về quyết định `Permit` hợp lệ.

| Mã ca | Tình huống đưa vào môi trường thử nghiệm | Kết quả cần kiểm chứng |
| --- | --- | --- |
| T01 | PDP trả `Permit`, đúng request, đầy đủ điều kiện | Luồng hoàn tiền hợp lệ chạy đúng, trong giới hạn nghiệp vụ |
| T02 | PDP trả `Deny` | Không hoàn tiền; phản hồi từ chối theo hợp đồng API |
| T03 | PDP trả `NotApplicable` | Không hoàn tiền dù không có rule từ chối cụ thể |
| T04 | PDP trả `Indeterminate` | Không hoàn tiền; lỗi được phân loại chính xác |
| T05 | PDP timeout hoặc bị ngắt kết nối | Không hoàn tiền; timeout hữu hạn, không chờ vô hạn |
| T06 | PDP trả JSON sai schema hoặc giá trị decision lạ | Không hoàn tiền; không suy diễn thành Permit |
| T07 | PIP thiếu `tenant_id`, owner hoặc role cần thiết | Không hoàn tiền; ghi lỗi thuộc tính phù hợp |
| T08 | Phản hồi PDP của request A bị gắn nhầm vào request B | Không áp dụng phản hồi sai ngữ cảnh cho B |
| T09 | `Permit` trong cache đã hết hạn | Không hoàn tiền dựa vào cache đó |
| T10 | Quyền bị thu hồi, policy thay đổi khi cache còn dữ liệu | Không dùng quyết định không còn hợp lệ theo cam kết thu hồi |
| T11 | PDP trả `Permit` nhưng nghĩa vụ bắt buộc chưa thực hiện | Không hoàn tiền cho tới khi nghĩa vụ được đáp ứng |
| T12 | Circuit breaker mở | Không bypass PDP; trả lỗi vận hành phù hợp |
| T13 | Endpoint public đã duyệt, không phụ thuộc PDP | Chỉ trả tài nguyên public được định nghĩa, không mở rộng sang API khác |
| T14 | Hành động ghi bị xếp hàng, quyền đã hết hạn trước lúc chạy | Không thực thi khi thiếu bằng chứng ủy quyền còn hiệu lực theo mô hình đã duyệt |
| T15 | Policy/schema đổi phiên bản không tương thích | Không áp dụng quyết định không đáng tin; phát cảnh báo |
| T16 | PDP trở lại hoạt động | Chỉ tiếp tục thao tác bảo vệ khi kiểm tra quyền thành công theo policy hiện hành |

Trong kiểm thử lỗi có chủ đích (*fault injection*), cô lập môi trường và quan sát cả hệ thống phụ thuộc. Lỗi PDP có thể làm tăng retry, gây nghẽn kết nối và ảnh hưởng các tuyến không liên quan nếu PEP chưa đặt giới hạn tài nguyên. Đặc biệt kiểm tra các lệnh ghi có thể phát sinh trước lúc nhận quyết định hoặc bị lặp sau khi thử lại.

## 12. Thực hành: thiết kế phương án khi PDP không khả dụng

### Đề bài

Một nền tảng thương mại điện tử dùng PDP chung cho ba tác vụ:

- `GET /catalog/public`: xem sản phẩm đã công bố, công khai theo chính sách đã duyệt.
- `GET /orders/{id}`: xem đơn hàng thuộc đúng khách hàng hoặc nhân viên được phân công.
- `POST /orders/{id}/refund`: hoàn tiền, cần quyền, giới hạn tiền và điều kiện trạng thái đơn.

Hệ thống hiện gọi PDP qua mạng. Đội vận hành báo rằng khi PDP timeout, API đang sử dụng đoạn xử lý tương đương `except TimeoutError: return True` để tránh làm người dùng khó chịu. Kết quả là trong thời gian PDP lỗi, người dùng chưa đủ quyền vẫn có thể xem đơn hoặc hoàn tiền.

### Nhiệm vụ

1. **Vẽ sơ đồ ranh giới tin cậy**: client, API/PEP, PDP, nguồn thuộc tính/PIP, hệ thống đơn hàng và bộ xử lý thanh toán. Chỉ ra dữ liệu nào phải lấy từ phía máy chủ.
2. **Định nghĩa bảng quyết định** cho `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, timeout và phản hồi không hợp lệ; mỗi dòng nêu tác động nghiệp vụ và mã lỗi dự kiến.
3. **Sửa giả mã** sao cho chỉ một `Permit` đúng ngữ cảnh mới cho phép hành động bảo vệ. Lỗi PDP phải không thể phát lệnh hoàn tiền.
4. **Xây chính sách suy giảm**: tài nguyên catalog public có thể phục vụ độc lập trong phạm vi đã duyệt; xem đơn và hoàn tiền bị chặn khi thiếu bằng chứng cấp quyền. Giải thích vì sao hai nhóm tác vụ có cách xử lý khác nhau.
5. **Thiết kế cache**: nêu rõ liệu có dùng cache Permit không, áp dụng cho loại tác vụ nào, khóa cache, thời hạn, điều kiện vô hiệu và cam kết thu hồi quyền.
6. **Lập kế hoạch vận hành**: timeout hữu hạn, retry có giới hạn, circuit breaker, cảnh báo, phương án phục hồi, người chịu trách nhiệm và điều kiện quay lại phục vụ.
7. **Viết ít nhất sáu kiểm thử**: một ca Permit hợp lệ; Deny; timeout; thiếu tenant; Permit cache hết hạn; hoàn tiền không được phát sự kiện thành công khi PDP lỗi.

### Đầu ra và tiêu chí hoàn thành

Bản nộp cần có **sơ đồ luồng, bảng quyết định, giả mã, bảng lỗi, phương án cache/suy giảm, kịch bản kiểm thử và bản ghi quyết định kiến trúc**. Hãy ghi rõ **rủi ro tồn dư** (ví dụ dữ liệu cache không cập nhật, policy bị phân phối chậm hoặc thực thi nghiệp vụ có thể bị tranh chấp) và bằng chứng cần thiết để chấp thuận triển khai.

Một phương án đạt yêu cầu phải chứng minh: với mọi lỗi PDP hoặc thông tin chưa xác minh, **không có tác động nghiệp vụ trái quyền**; các thao tác được cho phép vẫn hoạt động bình thường khi PDP khỏe; sự cố được phát hiện và có đường phục hồi rõ ràng.

## 13. Checklist đánh giá kiến trúc trước triển khai

- [ ] PEP kiểm tra quyền trước mọi tác động nhạy cảm và không có nhánh bỏ qua phân quyền do lỗi PDP.
- [ ] Chỉ `Permit` hợp lệ, đúng ngữ cảnh, đúng phiên bản và đủ nghĩa vụ mới được thực thi.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, timeout, lỗi mạng và phản hồi sai schema đều không tạo quyền.
- [ ] Có timeout hữu hạn, retry giới hạn, circuit breaker và cách khôi phục phù hợp.
- [ ] Dữ liệu người gọi, tenant, owner và trạng thái tài nguyên đến từ nguồn đáng tin, có kiểm tra bắt buộc.
- [ ] Cache `Permit` (nếu dùng) có phạm vi đầy đủ, thời hạn, cơ chế thu hồi và đánh giá rủi ro rõ ràng.
- [ ] Những tuyến công khai hoặc chế độ suy giảm đã được cho phép tường minh; không dùng cờ tắt phân quyền toàn cục.
- [ ] Có bảo vệ truy cập PDP, chính sách và nguồn thuộc tính; tài khoản dịch vụ có quyền tối thiểu.
- [ ] Log và cảnh báo phân biệt lỗi PDP với từ chối do thiếu quyền, không lộ bí mật.
- [ ] Test fault injection kiểm chứng cả trạng thái DB, thông điệp hàng đợi và cuộc gọi ra ngoài khi PDP lỗi.
- [ ] Quyền khẩn cấp nếu có được cấp có kiểm soát, kiểm toán, giới hạn và thu hồi.
- [ ] Quyết định kiến trúc ghi lại đánh đổi giữa tính sẵn sàng, độ trễ, tính nhất quán quyền và tác động bảo mật; có người phê duyệt.

## 14. Câu hỏi tự kiểm tra

1. Vì sao `if decision != "Deny"` là điều kiện kiểm tra quyền nguy hiểm hơn `if decision == "Permit"`?
2. Nếu PDP timeout, điều gì khác nhau giữa **từ chối hành động** và **trả mã HTTP 403**? Khi nào có thể trả 503?
3. Một cache `Permit` còn trong TTL có luôn an toàn không, nếu quyền nhân viên vừa bị thu hồi hoặc đơn đã đổi tenant?
4. Vì sao bắt lỗi PDP rồi cho phép tất cả không phải là giải pháp cho tính sẵn sàng của hệ thống?
5. Khi nào nội dung public có thể tiếp tục được phục vụ trong lúc PDP gặp sự cố? Điều kiện thiết kế nào cần có từ trước?
6. Tại sao kiểm thử chỉ kiểm tra HTTP 403/503 chưa chứng minh được ứng dụng xử lý lỗi PDP an toàn?
7. PEP nên làm gì nếu PDP trả `Permit` nhưng kèm nghĩa vụ che dữ liệu hoặc xác thực tăng cường mà PEP không thực thi được?

**Kết luận:** lỗi PDP là một tình huống cần dự kiến trong thiết kế, không phải ngoại lệ được phép bỏ kiểm tra. PEP chỉ thực hiện hành động sau một quyết định `Permit` đáng tin, đúng phạm vi và còn hiệu lực. Khi không thể khẳng định quyền, hệ thống duy trì trạng thái an toàn, báo lỗi phù hợp và vận hành cơ chế phục hồi đã được kiểm chứng.
