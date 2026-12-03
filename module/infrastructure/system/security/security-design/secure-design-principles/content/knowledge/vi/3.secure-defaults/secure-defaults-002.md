# Từ chối khi chưa được cấp quyền

## 1. Vì sao “từ chối theo mặc định” là nền tảng của secure design?

Trong thiết kế hệ thống an toàn, **từ chối khi chưa được cấp quyền** (*deny by default*, còn gọi là *default deny*) có nghĩa là **một hành động chỉ được thực hiện khi có quy tắc cho phép rõ ràng và tất cả điều kiện của quy tắc đó đều được xác minh thành công**. Khi không tìm thấy quy tắc, thông tin phân quyền chưa đủ, danh tính chưa được xác minh hoặc việc kiểm tra gặp lỗi, hệ thống không tự suy diễn rằng người gọi được phép.

Nguyên tắc này là một phần của **secure defaults**: trạng thái ban đầu của hệ thống phải bảo vệ tài nguyên ngay cả khi người triển khai chưa hoàn thiện cấu hình. Nó kết hợp với **đặc quyền tối thiểu** (*least privilege*), **phòng vệ chiều sâu** (*defense in depth*) và **xử lý lỗi theo hướng an toàn** (*fail secure*) để giảm thiểu các đường truy cập ngoài ý muốn.

Ví dụ: dịch vụ quản lý đơn hàng có endpoint `GET /orders/{id}`. Một khách hàng đã đăng nhập gửi yêu cầu xem đơn hàng. Hệ thống chỉ nên trả dữ liệu sau khi xác minh người đó có quyền xem **đúng đơn hàng ấy**, trong **đúng phạm vi tổ chức/khách hàng**, tại **thời điểm yêu cầu**. Sự tồn tại của endpoint, việc xác thực thành công, hoặc một vai trò có tên “user” không đủ để tự cấp quyền đọc mọi đơn.

Sau bài học, bạn có thể:

- Giải thích được vì sao **không có chính sách cho phép** phải dẫn đến **từ chối**.
- Phân biệt **xác thực** (ai đang gọi) và **phân quyền** (được làm gì với tài nguyên nào).
- Xác định điểm thực thi kiểm tra quyền qua các **ranh giới tin cậy**, đặc biệt ở API, dịch vụ nội bộ và dữ liệu.
- Thiết kế quy tắc cho phép tường minh cho người dùng, vai trò, tác vụ và tài nguyên; giữ mặc định an toàn khi xuất hiện endpoint hoặc vai trò mới.
- Xử lý thiếu dữ liệu, lỗi phụ thuộc, timeout hoặc cấu hình hỏng theo hướng không vô tình **mở quyền**.
- Viết được bộ thử nghiệm chứng minh hành vi mặc định từ chối và đánh giá quyết định trước khi triển khai.

## 2. Hiểu chính xác hành vi “cho phép có điều kiện”

Giả sử hệ thống có tập chính sách `P`, người gọi `S`, hành động `A`, tài nguyên `R` và ngữ cảnh `C`. Về mặt thiết kế:

\[
\operatorname{Permit}(S,A,R,C)
=
\begin{cases}
\text{true}, & \text{khi có quy tắc cho phép áp dụng và mọi điều kiện đều đạt}\\
\text{false}, & \text{trong các trường hợp còn lại}
\end{cases}
\]

Đây là **mô hình hành vi**, không phải đoạn mã sản xuất. Khi nhiều chính sách kết hợp, cần định nghĩa rõ cách giải quyết xung đột: chẳng hạn **từ chối tường minh được ưu tiên**, các quy tắc cho phép chỉ có hiệu lực trong phạm vi được xác định, và mọi trường hợp “không áp dụng”, “không xác định” hoặc “lỗi đánh giá” đều không được xem là cho phép.

| Kết quả đánh giá chính sách | Ý nghĩa | Quyết định thực thi |
| --- | --- | --- |
| **Permit** | Có bằng chứng cho phép rõ ràng, đầy đủ điều kiện | Thực hiện đúng hành động được cấp quyền |
| **Deny** | Chính sách chủ động từ chối | Từ chối |
| **Not applicable** | Không có quy tắc nào áp dụng | Từ chối |
| **Indeterminate** | Thiếu dữ liệu, cấu hình không đọc được hoặc lỗi đánh giá | Từ chối thao tác bảo vệ; ghi nhận lỗi để xử lý |

**Từ chối theo mặc định không đồng nghĩa với “cấm tất cả”.** Nếu một endpoint công khai thực sự cần cho phép người dùng chưa đăng nhập, hãy tạo **quy tắc cho phép công khai tường minh**, giới hạn hành động và dữ liệu trả về. Điểm cốt lõi là *chủ sở hữu hệ thống chủ động xác định ngoại lệ*, thay vì coi những gì chưa liệt kê là tự động mở.

### Xác thực khác với phân quyền

| Câu hỏi | Xác thực (*authentication*) | Phân quyền (*authorization*) |
| --- | --- | --- |
| Hệ thống xác định điều gì? | Danh tính hoặc nguồn của yêu cầu | Quyền thực hiện một thao tác cụ thể |
| Bằng chứng điển hình | Phiên hợp lệ, token đã xác minh, danh tính workload | Vai trò, quyền, quan hệ sở hữu, tenant, trạng thái tài nguyên, chính sách |
| Có đủ để đọc một đơn hàng? | Không | Cần kiểm tra quyền trên đơn cụ thể |
| Khi thiếu dữ liệu? | Không coi là danh tính đã xác minh | Không cấp quyền |

Điều kiện “đã đăng nhập” chỉ là một phần của quyết định, không được dùng để thay thế kiểm tra quyền theo tài nguyên.

## 3. Từ mặc định an toàn đến thiết kế chính sách

Một chính sách tốt xác định **ai** được thực hiện **hành động nào**, trên **loại tài nguyên và tài nguyên cụ thể nào**, **trong điều kiện gì**, và **ai chịu trách nhiệm phê duyệt**.

Ví dụ cho hệ thống nhiều cửa hàng (multi-tenant):

| Người gọi | Hành động | Tài nguyên | Điều kiện cho phép | Không đáp ứng điều kiện |
| --- | --- | --- | --- | --- |
| Khách hàng | Xem đơn | Đơn của khách hàng | Đã xác thực, đúng tenant, là chủ sở hữu đơn | Từ chối |
| Nhân viên hỗ trợ | Xem dữ liệu cần thiết | Đơn được giao xử lý | Có quyền hỗ trợ, đúng tenant, nhiệm vụ còn hiệu lực | Từ chối |
| Bộ xử lý thanh toán | Ghi nhận thanh toán | Đơn hàng được đối chiếu | Nguồn sự kiện được xác minh, quyền dịch vụ đúng phạm vi, chuyển trạng thái hợp lệ | Từ chối |
| Nhân viên kho | Cập nhật giao hàng | Đơn được phân công | Quyền kho còn hiệu lực, đúng kho/tenant, trạng thái cho phép | Từ chối |
| Tài khoản mới tạo | Quản trị hệ thống | Mọi tài nguyên quản trị | Không có quy tắc cho phép mặc định | Từ chối |

Lưu ý sự khác nhau giữa **quyền theo vai trò** (*RBAC*: ví dụ nhân viên hỗ trợ có chức năng xem hồ sơ) và **quyền theo thuộc tính/quan hệ** (*ABAC* hoặc kiểm tra sở hữu: ví dụ chỉ xem đơn được giao trong cùng tenant). Vai trò thường chưa đủ để xác định quyền truy cập từng bản ghi. Hệ thống có thể kết hợp nhiều điều kiện theo kiểu **tất cả cùng đúng**.

Một số lựa chọn mặc định nên thể hiện rõ ngay trong kiến trúc:

1. **Người dùng mới:** không có quyền nhạy cảm; chỉ gán vai trò tối thiểu bằng quy trình có kiểm soát.
2. **Vai trò hoặc quyền chưa biết:** không coi là “vai trò tiêu chuẩn” hay quyền kế thừa.
3. **Endpoint mới:** không tự được công khai chỉ vì lập trình viên chưa thêm tên endpoint vào bảng quyền.
4. **Tài nguyên mới:** gán phạm vi sở hữu và chính sách truy cập ban đầu; không để rỗng rồi chấp nhận mọi người gọi.
5. **Tài khoản dịch vụ:** chỉ có quyền API, dữ liệu và mạng cần thiết cho nhiệm vụ, không được tự mang quyền quản trị toàn hệ thống.
6. **Môi trường thử nghiệm:** cấu hình demo hoặc debug không tự chuyển nguyên vẹn sang production.

Quy tắc cấp quyền phải được quản lý như một phần của **hợp đồng bảo mật** giữa thiết kế, phát triển, kiểm thử và vận hành.

## 4. Đặt kiểm tra quyền tại các ranh giới tin cậy

Quyết định phân quyền có ý nghĩa khi được **thực thi ở nơi có thể ngăn hành động thực sự xảy ra**. Không dựa vào việc ẩn nút trên giao diện, tên endpoint “nội bộ”, địa chỉ IP riêng hoặc một reverse proxy làm bằng chứng duy nhất.

```mermaid
flowchart LR
    U[Người dùng hoặc dịch vụ gọi] --> G[Cổng API]
    G --> A[Ứng dụng]
    A --> P{Kiểm tra quyền cho hành động và tài nguyên}
    P -->|Permit, đủ điều kiện| D[(Dữ liệu / nghiệp vụ)]
    P -->|Deny, không có rule, lỗi| X[Từ chối + ghi nhận an toàn]
    D --> O[Chỉ trả dữ liệu được phép]
```

Các **ranh giới tin cậy** đáng chú ý:

- **Client → API:** token có thể giả mạo, hết hạn hoặc không có quyền trên đối tượng; máy chủ phải xác minh và phân quyền.
- **API → dịch vụ khác:** danh tính người dùng không tự chuyển thành quyền của một dịch vụ. Dịch vụ đích cần xác minh nguồn gọi và phạm vi hành động nó chấp nhận; nếu dùng mô hình ủy quyền, phải chỉ rõ ai ủy quyền cho ai, quyền gì và thời hạn.
- **Ứng dụng → cơ sở dữ liệu:** tài khoản truy vấn cần quyền tối thiểu. Có thể dùng thêm cơ chế ràng buộc dữ liệu hoặc row-level security phù hợp làm một lớp bổ sung; không mặc nhiên xem DB đã thay toàn bộ kiểm tra nghiệp vụ.
- **Hệ thống bên ngoài → webhook:** kiểm tra chữ ký hoặc phương thức xác thực thích hợp, ngữ cảnh và quyền của nguồn trước khi thay đổi trạng thái. Sự kiện hợp lệ về mặt chữ ký vẫn có thể không hợp lệ về mặt nghiệp vụ.

**Phòng vệ chiều sâu** giúp giảm hậu quả khi một kiểm soát cấu hình sai; chính sách cấp quyền chính ở nơi thực thi nghiệp vụ vẫn phải được xác định. Ví dụ, dù gateway nhầm lẫn và cho qua một request, API vẫn từ chối đơn hàng thuộc tenant khác.

## 5. Cách triển khai: “không xác định” cũng phải từ chối

Giả mã dưới đây minh họa một **điểm kiểm tra quyền tập trung**. Nguồn danh tính phải đến từ tầng xác thực đã xác minh; thuộc tính của đơn hàng phải được nạp ở phía máy chủ, không tin các giá trị `owner_id` hay `tenant_id` do client tự gửi.

```python
def can_read_order(principal, order, policy_service):
    # Chưa có thông tin xác thực đầy đủ: không cấp quyền.
    if principal is None or not principal.authenticated:
        return False
    if order is None or principal.tenant_id is None:
        return False

    # Bắt buộc đúng phạm vi tenant.
    if principal.tenant_id != order.tenant_id:
        return False

    # Policy service trả về một quyết định được xác định rõ;
    # chỉ giá trị Permit tường minh mới được phép tiếp tục.
    try:
        decision = policy_service.evaluate(
            subject=principal,
            action="orders.read",
            resource=order,
        )
    except Exception:
        # Phải ghi nhận lỗi vào hệ thống quan sát vận hành
        # có giới hạn thông tin nhạy cảm ở lớp thích hợp.
        return False

    return decision == "Permit"


def get_order(request, order_id):
    principal = authenticate_request(request)
    if principal is None:
        return response(401)

    order = order_repository.find_by_id(order_id)
    if order is None:
        return response(404)

    if not can_read_order(principal, order, policy_service):
        # Có thể trả 404 để giảm lộ sự tồn tại tài nguyên
        # nếu chính sách API đã thống nhất cách xử lý đó.
        return response(403)

    return response(200, data=serialize_permitted_fields(order))
```

Đây là **mã minh họa hành vi**, không phải thư viện hoàn chỉnh. Trong triển khai thực tế cần chuẩn hóa loại lỗi, thông tin quan sát, giới hạn truy cập dữ liệu, xử lý cạnh tranh khi ghi và cache quyết định quyền. Khi cập nhật tài nguyên, đừng kiểm tra quyền trên trạng thái cũ rồi thực hiện ghi trên trạng thái mới mà không bảo vệ tính nhất quán; sử dụng giao dịch, ràng buộc hoặc cơ chế kiểm soát cạnh tranh phù hợp.

### Tránh cho phép do lỗi kiểu dữ liệu hoặc giá trị mặc định

Một anti-pattern thường gặp:

```python
# SAI: Không thấy trạng thái "blocked" thì mở quyền.
if user.status != "blocked":
    allow_access()

# SAI: Khi policy service trả về None, mặc định "cho qua".
decision = policy_service.evaluate(...) or "Permit"
```

Nếu `user.status` là `None`, `pending`, bị thiếu, hoặc là giá trị mới mà đoạn code chưa nhận biết, cách viết trên có thể cấp quyền sai. Thiết kế chặt hơn là:

```python
# ĐÚNG VỀ NGUYÊN TẮC: cho phép chỉ khi tất cả trạng thái hợp lệ.
if (
    user.status == "active"
    and session_is_valid(user)
    and has_explicit_permission(user, "orders.read", order)
):
    allow_access()
else:
    deny_access()
```

Những kiểm tra bổ sung như xác minh tenant, trạng thái resource và giới hạn dữ liệu cần nằm trong `has_explicit_permission` hoặc các thành phần kiểm soát tương đương. **Không dùng câu điều kiện mang ý nghĩa “không bị cấm” thay cho “được cho phép rõ ràng”.**

### Cho phép công khai cũng phải tường minh

Ví dụ một API có `GET /catalog/public` dành cho khách chưa đăng nhập. Không nên quy định “mọi GET đều public”; thay vào đó, liệt kê route/method được phép công khai và giới hạn dữ liệu:

```yaml
# Minh họa ý tưởng chính sách; cú pháp thực tế tùy framework.
default_decision: deny
public_routes:
  - method: GET
    path: /catalog/public
    response_scope: published_items_only
protected_routes:
  - method: GET
    path: /orders/{id}
    permission: orders.read
    resource_scope: same_tenant_and_owner_or_assignment
```

Khi thêm `POST /catalog/public` hoặc `GET /orders/export`, route mới **không kế thừa quyền public** từ các route gần tên. Cách cấu hình hợp lệ còn phụ thuộc vào cơ chế match đường dẫn, ưu tiên rule và khả năng kiểm soát phương thức HTTP của từng framework.

## 6. Mặc định an toàn khi thành phần gặp lỗi

**Fail secure** là hành vi giữ nguyên các điều kiện bảo mật khi có lỗi. Quyết định từ chối do lỗi có thể cần thông điệp khác với từ chối do thiếu quyền: phía vận hành phải biết đang gặp sự cố, còn phía người dùng không cần nhận chi tiết nội bộ.

| Tình huống | Hành vi nguy hiểm | Hành vi theo hướng an toàn |
| --- | --- | --- |
| Chính sách chưa nạp sau triển khai | Tạm cho mọi request đi qua | Không thực thi thao tác bảo vệ; báo lỗi cấu hình |
| Dịch vụ phân quyền timeout | Coi timeout là Permit | Không cấp quyền; xử lý lỗi và phát cảnh báo |
| Token thiếu claim tenant | Giả định tenant mặc định toàn hệ thống | Từ chối yêu cầu cần tenant |
| Quy tắc mới không khớp route | Áp dụng rule public gần nhất | Từ chối vì không có rule phù hợp |
| Cache quyền không đọc được | Sử dụng quyền rộng hơn để tiếp tục | Từ chối hoặc chỉ dùng bằng chứng quyền còn hợp lệ theo chính sách đã duyệt |
| Tài khoản bị thu hồi nhưng cache còn Permit | Tiếp tục cấp quyền vô hạn | Thiết kế thời hạn, làm mới, vô hiệu hóa cache và giới hạn cửa sổ thu hồi |
| Sự kiện webhook không xác minh được | Tiếp nhận để tránh “mất giao dịch” | Không thay trạng thái; lưu trạng thái chờ xác minh hoặc từ chối theo quy trình |
| Không xác định được chủ sở hữu bản ghi | Ai đăng nhập cũng xem được | Từ chối và đưa vào quy trình sửa dữ liệu |

Nếu hệ thống gặp sự cố, API có thể trả **503 Service Unavailable** thay cho **403 Forbidden** để phản ánh phụ thuộc phân quyền đang ngừng hoạt động; quyết định nghiệp vụ vẫn là **không cho thực hiện thao tác**. Nếu chưa xác thực, **401 Unauthorized** thường thích hợp. Nếu đã xác thực nhưng không đủ quyền, **403 Forbidden** thường thích hợp; **404 Not Found** có thể được dùng theo chính sách nhằm giảm rò rỉ về sự tồn tại của tài nguyên. Chọn mã lỗi thống nhất, không làm lộ dữ liệu nhạy cảm.

Một số thao tác công khai đã được phê duyệt có thể tiếp tục phục vụ khi bộ máy phân quyền riêng bị lỗi, **nếu chính sách công khai độc lập đã được xác định và có thể kiểm chứng**. Việc này khác với cho phép tự động tất cả thao tác khi hệ thống phân quyền mất kết nối.

## 7. Trường hợp đặc biệt: ngoại lệ, quyền tạm thời và “break-glass”

Trong vận hành, đôi khi cần cơ chế truy cập khẩn cấp (*break-glass*), chẳng hạn để khắc phục sự cố khiến quản trị viên thông thường bị khóa khỏi hệ thống. Đây là **ngoại lệ được thiết kế trước**, không phải một nhánh bỏ qua phân quyền khi lỗi.

Một phương án có kiểm soát thường bao gồm: đối tượng được phép kích hoạt xác định trước, xác thực mạnh, phạm vi và thời gian tối thiểu, lý do được ghi nhận, thao tác nhạy cảm được giám sát, và quy trình rà soát sau sử dụng. Không biến quyền khẩn cấp thành tài khoản dùng chung vĩnh viễn hoặc mở quyền cho mọi request khi gặp lỗi.

Đối với **ủy quyền tạm thời**, hãy quy định thời hạn, phạm vi dữ liệu, hành động cụ thể, cách thu hồi và cách xử lý khi thiếu thông tin về thời điểm hết hạn. Quyền hết hạn hoặc không xác định trạng thái hiệu lực phải được từ chối.

## 8. Kiểm thử chứng minh hệ thống từ chối theo mặc định

Một bộ kiểm thử chỉ thử người dùng được phép truy cập là chưa đủ. Phải thử **trường hợp không có quyền**, **thiếu dữ liệu**, **đường truy cập mới** và **sự cố kiểm tra chính sách**. Dưới đây là các ca phù hợp cho một API quản lý đơn hàng:

| Ca kiểm thử | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1. Không có phiên | Gọi endpoint bảo vệ mà không có danh tính hợp lệ | Không đọc/ghi dữ liệu; 401 hoặc đáp ứng theo hợp đồng API |
| 2. Chủ sở hữu hợp lệ | Khách A đọc đơn của A cùng tenant và được cho phép | Permit; chỉ trả trường đã cho phép |
| 3. Đổi ID đơn | Khách A thử đọc đơn của B | Deny, không lộ chi tiết đơn |
| 4. Cross-tenant | Nhân viên đúng vai trò nhưng đơn thuộc tenant khác | Deny |
| 5. Vai trò mới/chưa biết | Người gọi có role chưa khai báo | Deny |
| 6. Permission thiếu | Policy không có quy tắc cho `orders.export` | Deny |
| 7. Endpoint/method mới | Thêm `DELETE /orders/{id}` nhưng chưa định nghĩa quyền | Deny |
| 8. Trạng thái tài nguyên không xác định | Đơn thiếu `owner_id` hoặc `tenant_id` cần để xét quyền | Deny |
| 9. Policy timeout | Dịch vụ phân quyền không phản hồi | Không thực hiện thao tác; phát hiện sự cố |
| 10. Quyết định không xác định | Policy trả `NotApplicable`/`Indeterminate` | Deny |
| 11. Thu hồi quyền | Nhân viên bị rút quyền đang dùng phiên còn hiệu lực | Deny sau khi quy trình thu hồi có hiệu lực theo cam kết hệ thống |
| 12. Đường public hợp lệ | Khách chưa đăng nhập đọc `GET /catalog/public` đã định nghĩa | Chỉ trả dữ liệu public |
| 13. Lạm dụng public route | Khách chưa đăng nhập thử `POST /catalog/public` | Deny nếu không có rule cho hành động đó |
| 14. Truy cập trực tiếp | Gọi API bằng script, bỏ qua giao diện | Kiểm tra quyền vẫn thực thi như thường |

Một bài kiểm thử có giá trị cần xác nhận **tác động nghiệp vụ** chứ không chỉ mã HTTP: dữ liệu có bị trả về không, bản ghi có bị thay đổi không, sự kiện có được tạo ra không và có vô tình lộ nội dung trong thông báo lỗi/nhật ký hay không.

### Kiểm soát hồi quy khi phát triển tính năng mới

Khi thay đổi endpoint, vai trò hoặc policy, hãy thực hiện cùng một quy trình:

1. Định nghĩa tài sản, hành động và người có quyền trên tài nguyên.
2. Viết quy tắc cho phép tường minh, bao gồm các điều kiện tenant, sở hữu và trạng thái nghiệp vụ.
3. Viết ca **cho phép đúng** và ca **từ chối sai quyền**, bao gồm quyền thiếu/không xác định.
4. Kiểm tra cách kết hợp rule, quyền kế thừa, cấu hình từng môi trường và thay đổi quyền đang có.
5. Rà soát chính sách trong code/config cùng với thay đổi API, không để mặc định cấp quyền mới ngoài quy trình.
6. Xác minh hệ thống quan sát được các trường hợp bị từ chối nhiều bất thường và lỗi đánh giá chính sách.

Nếu tần suất từ chối tăng đột biến sau triển khai, đó có thể là tín hiệu tấn công **hoặc** lỗi cấu hình. Cần điều tra nguyên nhân, nhưng không mở toàn bộ quyền để “chữa nhanh” tình trạng lỗi.

## 9. Những sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Người dùng đã đăng nhập thì xem được” | Thiếu kiểm tra quyền theo tài nguyên | Xác thực **và** kiểm tra quyền trên từng hành động, đối tượng |
| Dùng blacklist các vai trò bị cấm | Vai trò mới được phép ngoài ý muốn | Dùng danh sách quyền được cấp tường minh |
| Kiểm tra ở frontend | API vẫn gọi trực tiếp được | Thực thi phân quyền ở backend và dịch vụ lưu dữ liệu phù hợp |
| Cho phép nếu policy service gặp lỗi | Lỗi hạ tầng biến thành lỗ hổng | Giữ trạng thái từ chối, cảnh báo và khôi phục |
| Tin `tenant_id`/chủ sở hữu do client gửi | Người gọi có thể sửa tham số | Ràng buộc với định danh đã xác minh và dữ liệu máy chủ |
| Dùng tài khoản DB toàn quyền cho mọi dịch vụ | Một lỗi ở dịch vụ ảnh hưởng toàn bộ dữ liệu | Mỗi workload có quyền tối thiểu |
| Một rule có wildcard quá rộng | Route/tài nguyên mới tự thừa hưởng quyền | Dùng phạm vi hẹp, kiểm tra kế thừa quyền và rà soát định kỳ |
| Rule bị thiếu nhưng test chỉ có happy path | Không phát hiện default allow | Thử ca missing rule, unknown role, timeout và truy cập trái quyền |
| Trả 403 nhưng đã ghi dữ liệu trước đó | “Từ chối” chỉ xảy ra sau tác động | Kiểm tra quyền trước hành động và bảo đảm tính nhất quán khi ghi |

Điểm cần đặc biệt chú ý là **bề mặt tấn công tăng khi có route, tích hợp, vai trò hoặc luồng dữ liệu mới**. Mỗi đường vào mới cần quyết định quyền rõ ràng; nếu chưa được phê duyệt, hành vi mặc định phải là từ chối.

## 10. Bài thực hành: thiết kế chính sách cho API chia sẻ tài liệu

Giả sử một ứng dụng lưu tài liệu của các tổ chức. Tài khoản có thể là `member`, `editor`, hoặc `org_admin`. Một tài liệu có các thuộc tính `organization_id`, `owner_id`, `classification` và `status`. Các hành động gồm `documents.read`, `documents.edit`, `documents.share` và `documents.delete`.

**Yêu cầu nghiệp vụ:**

- `member` đọc tài liệu được chia sẻ với họ trong cùng tổ chức.
- `editor` sửa tài liệu được phân công, miễn còn ở trạng thái cho phép sửa.
- `org_admin` quản lý phân quyền của tổ chức mình trong phạm vi chính sách đã duyệt.
- Tài liệu nhạy cảm không được chia sẻ ra ngoài tổ chức nếu chưa có luồng chấp thuận riêng.
- Một vai trò `auditor` sắp được giới thiệu, nhưng chưa có chính sách hoạt động.

**Nhiệm vụ:**

1. Lập ma trận ai có thể làm gì, với tài nguyên nào và điều kiện nào. Để mọi ô chưa được định nghĩa ở trạng thái **Deny**.
2. Chỉ ra ít nhất ba ranh giới tin cậy, bao gồm client → API và API → kho tài liệu.
3. Viết giả mã cho `can_access_document(principal, action, document)`, bảo đảm tài liệu thiếu `organization_id`, vai trò không biết, hành động chưa khai báo và lỗi policy đều không được cho phép.
4. Lập sáu ca kiểm thử: một ca được phép; truy cập tài liệu khác tổ chức; đổi `document_id`; người chưa đăng nhập; role `auditor` chưa khai báo; policy timeout.
5. Đề xuất ít nhất hai lớp phòng vệ bổ sung và một cách thu nhỏ bề mặt tấn công liên quan tới tính năng chia sẻ.
6. Viết bản ghi quyết định kiến trúc ngắn, nêu đánh đổi (ví dụ độ phức tạp policy, chi phí kiểm tra quyền), rủi ro tồn dư và cách kiểm chứng trước khi phát hành.

**Tiêu chí đánh giá:** các trường hợp không có quyền hoặc không xác định phải bị từ chối; quyền đã cấp phải có phạm vi tài nguyên cụ thể; không có tác động trái quyền; quyết định có bằng chứng kiểm thử và mô tả trạng thái khi lỗi. Đồng thời, trường hợp hợp lệ vẫn hoạt động đúng.

## 11. Checklist trước khi triển khai

Sử dụng checklist này khi thiết kế hoặc review một tính năng mới:

- [ ] Mỗi endpoint, hành động và loại tài nguyên được nhận diện; hành động chưa khai báo mặc định Deny.
- [ ] Đường public được liệt kê và giới hạn tường minh, không kế thừa sang phương thức hoặc route mới.
- [ ] Tất cả quyết định quyền dựa trên danh tính đã xác minh và thuộc tính tài nguyên từ nguồn đáng tin.
- [ ] API kiểm tra tenant, ownership/assignment và trạng thái nghiệp vụ nếu cần.
- [ ] Người dùng mới, vai trò mới và tài khoản dịch vụ có quyền ban đầu tối thiểu.
- [ ] Các kết quả `Deny`, `NotApplicable`, `Indeterminate` và lỗi chính sách không được đổi thành Permit.
- [ ] Lỗi phụ thuộc không tạo tác động trái quyền; thông báo lỗi không lộ dữ liệu nhạy cảm.
- [ ] Những lớp bổ sung như quyền DB, bảo vệ mạng, logging và alert được rà soát.
- [ ] Có kiểm thử cho phép hợp lệ, truy cập trái quyền, thiếu policy và tình huống lỗi.
- [ ] Ngoại lệ khẩn cấp, nếu có, được phê duyệt, giới hạn, ghi nhận và thu hồi.
- [ ] Quyết định kiến trúc có người chịu trách nhiệm, đánh đổi, rủi ro tồn dư và điều kiện nghiệm thu.

## 12. Câu hỏi tự kiểm tra

1. Vì sao hai người dùng cùng mang vai trò `customer` vẫn không nhất thiết có quyền xem cùng một đơn hàng?
2. Khi hệ thống phân quyền không trả kết quả, khác biệt giữa **Deny** và **trả thông báo lỗi vận hành** là gì? Có thể thực hiện đồng thời hai việc không?
3. Quy tắc “mọi yêu cầu GET đều public” làm tăng bề mặt tấn công như thế nào khi thêm endpoint mới?
4. Vì sao bỏ nút “Xóa” trên giao diện không đủ để bảo vệ `DELETE /documents/{id}`?
5. Trong trường hợp nào một endpoint cho phép truy cập không cần đăng nhập vẫn phù hợp với nguyên tắc từ chối mặc định?
6. Một nhà phát triển thêm role chưa biết hoặc chính sách trả `NotApplicable`. Quyết định bảo mật phải là gì?

**Ghi nhớ:** chính sách an toàn bắt đầu từ **không có quyền**, rồi cấp quyền theo yêu cầu nghiệp vụ đã được xác nhận. Hãy kiểm tra quyền ở nơi hành động được thực thi, với tài nguyên cụ thể, và duy trì trạng thái từ chối khi thiếu bằng chứng cho phép. Đây là điểm nối giữa **secure defaults**, **least privilege**, **defense in depth** và **fail secure** trong mọi quyết định kiến trúc.
