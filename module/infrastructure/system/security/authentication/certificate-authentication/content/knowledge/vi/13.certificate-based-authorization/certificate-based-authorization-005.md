# Kiểm tra quyền ở mức thao tác và từng tài nguyên được yêu cầu

Sau khi xác thực một chứng chỉ số, hệ thống biết đối tác đang kết nối kiểm soát khóa riêng tương ứng với một danh tính đã được CA xác nhận theo chính sách. Tuy nhiên, danh tính hợp lệ không đồng nghĩa đối tác được phép thực hiện mọi thao tác hoặc truy cập mọi dữ liệu. Hệ thống cần đưa ra quyết định phân quyền cho **từng thao tác trên từng tài nguyên cụ thể**.

Ví dụ, chứng chỉ có thể xác nhận một dịch vụ là `reporting-service`. Danh tính đó có thể được phép đọc báo cáo trong một phạm vi, nhưng không được sửa dữ liệu thanh toán, xóa báo cáo của đơn vị khác hoặc thay đổi cấu hình quản trị. Nếu hệ thống chỉ kiểm tra chứng chỉ một lần ở đầu kết nối rồi tin mọi yêu cầu sau đó, một kết nối đã xác thực có thể trở thành kênh truy cập quá rộng.

Bài học này trình bày cách xây dựng quyết định authorization từ principal, hành động, tài nguyên và ngữ cảnh; cách kiểm tra quyền ở mức đối tượng và thao tác; cũng như cách xử lý yêu cầu nhiều tài nguyên, thay đổi trạng thái, từ chối mặc định và ghi nhận quyết định. Nội dung thuộc phạm vi bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Xác thực và phân quyền giải quyết hai câu hỏi khác nhau

Xác thực (authentication) trả lời câu hỏi “đối tác là ai và bằng chứng danh tính có hợp lệ không?”. Phân quyền (authorization) trả lời câu hỏi “đối tác đó được phép làm gì, trên tài nguyên nào, trong điều kiện nào?”.

Với xác thực bằng chứng chỉ, một quy trình khái quát gồm:

1. Xác minh đường dẫn chứng chỉ tới trust anchor được chấp nhận.
2. Kiểm tra thời hạn, trạng thái thu hồi, mục đích và các ràng buộc chứng chỉ.
3. Xác minh đối tác chứng minh được quyền kiểm soát khóa riêng tương ứng.
4. Ánh xạ định danh đã xác thực sang principal nội bộ, chẳng hạn người dùng, dịch vụ hoặc thiết bị.
5. Đánh giá quyền của principal đối với thao tác và tài nguyên đang được yêu cầu.
6. Chỉ thực hiện thao tác nếu quyết định phân quyền cho phép và các kiểm tra bắt buộc khác đều đạt.

```text
Chứng chỉ + bằng chứng sở hữu khóa
              │
              ▼
       Xác thực danh tính
              │
              ▼
        Principal đã xác thực
              │
              ▼
  Yêu cầu: principal + action + resource
              │
              ▼
       Đánh giá chính sách
              │
        ┌─────┴─────┐
        ▼           ▼
      Permit       Deny
        │           │
        ▼           ▼
  Thực hiện      Từ chối yêu cầu
  thao tác       và ghi nhận phù hợp
```

Chứng chỉ hợp lệ không tự cấp quyền đọc, ghi, xóa hay quản trị. Tương tự, một principal được ánh xạ thành công không có nghĩa principal đó được phép truy cập mọi tài nguyên. Hai quyết định phải được tách biệt để tránh biến việc sở hữu một chứng chỉ hợp lệ thành quyền truy cập rộng.

## 2. Mô hình quyết định: ai làm gì trên tài nguyên nào?

Một quyết định phân quyền nên được xây dựng từ ít nhất ba thành phần:

- **Principal (chủ thể):** danh tính đã xác thực và được ánh xạ vào miền quản trị, ví dụ `service-reporting` hoặc một tài khoản người dùng.
- **Action (hành động):** thao tác cụ thể được yêu cầu, ví dụ đọc, tạo, cập nhật, xóa, phê duyệt hoặc xuất dữ liệu.
- **Resource (tài nguyên):** đối tượng cụ thể chịu tác động, ví dụ một báo cáo, một hóa đơn, một hồ sơ hoặc một nhóm thiết bị.

Quyết định còn có thể phụ thuộc vào **context** (ngữ cảnh), chẳng hạn tenant, trạng thái tài khoản, thời gian, mức độ nhạy cảm của dữ liệu, trạng thái thiết bị, nguồn yêu cầu hoặc mức bảo đảm của phiên.

Một biểu diễn khái niệm:

```text
AuthorizationRequest = {
    principal: principal đã xác thực,
    action: thao tác được yêu cầu,
    resource: tài nguyên đích,
    context: ngữ cảnh hiện tại
}

Decision = policy.evaluate(AuthorizationRequest)
```

Ví dụ, `service-reporting` có thể được phép `read` báo cáo trong tenant `north`, nhưng bị từ chối `delete` báo cáo đó và bị từ chối `read` báo cáo thuộc tenant `south`. Chỉ kiểm tra vai trò chung `reporting-service` mà không kiểm tra action và resource sẽ bỏ sót các giới hạn quan trọng này.

## 3. Xác định principal đáng tin cậy từ chứng chỉ

Trước khi kiểm tra quyền, hệ thống phải xác định principal một cách nhất quán. Principal nên là một định danh nội bộ ổn định được tạo hoặc quản lý theo quy trình có kiểm soát.

Các nguồn thông tin có thể hỗ trợ ánh xạ gồm:

- SAN URI hoặc `otherName` theo hồ sơ định danh đã được CA xác minh.
- Issuer namespace kết hợp với định danh chứng chỉ hoặc thuộc tính được quản trị.
- Một định danh thiết bị hoặc dịch vụ được đăng ký trong hệ thống quản lý danh tính.
- Bản ghi ánh xạ giữa chứng chỉ đã xác thực và principal nội bộ.

Không nên cấp quyền trực tiếp từ một chuỗi CN, OU hoặc Subject DN tùy ý. Các trường này có thể trùng lặp, thay đổi hoặc mang ý nghĩa mô tả thay vì quyền hạn. Một CA được tin cậy cũng không có nghĩa mọi thuộc tính do CA ghi vào chứng chỉ đều có thể được dùng làm vai trò quản trị. Chỉ các thuộc tính đã được quy định, xác minh và giới hạn theo hồ sơ phát hành mới được đưa vào quyết định.

Hệ thống cần từ chối hoặc đưa yêu cầu vào quy trình xử lý riêng nếu:

- Chứng chỉ hợp lệ nhưng không ánh xạ được sang principal.
- Một định danh khớp nhiều principal và không thể phân biệt theo chính sách.
- Issuer không được phép cấp loại danh tính đó.
- Principal đã bị khóa, vô hiệu hóa hoặc không còn được phép sử dụng.
- Thuộc tính cần cho chính sách bị thiếu, sai định dạng hoặc không đáng tin cậy.

Không được tự động tạo principal có quyền chỉ vì chứng chỉ mới xuất hiện. Việc đăng ký principal và cấp quyền cần có quy trình quản trị riêng.

## 4. Kiểm tra quyền theo từng hành động

Một principal có thể được phép thực hiện một hành động nhưng không được phép thực hiện hành động khác trên cùng tài nguyên. Vì vậy, quyền cần được mô tả ở mức thao tác cụ thể thay vì một cờ chung như `authenticated` hoặc `trusted`.

Ví dụ các hành động khác nhau trên cùng một hồ sơ:

| Hành động | Ý nghĩa | Quyền có thể cấp riêng |
|---|---|---|
| `read` | Xem nội dung | Có thể cho phép với dữ liệu thuộc phạm vi được giao |
| `create` | Tạo đối tượng mới | Có thể giới hạn theo loại đối tượng và tenant |
| `update` | Sửa thuộc tính | Có thể chỉ cho phép sửa một số trường |
| `delete` | Xóa đối tượng | Thường cần quyền riêng và điều kiện chặt hơn |
| `approve` | Phê duyệt hoặc xác nhận | Có thể yêu cầu vai trò độc lập với người tạo |
| `export` | Xuất hoặc tải dữ liệu | Có thể cần điều kiện bổ sung vì dữ liệu rời khỏi miền kiểm soát |
| `administer` | Thay đổi cấu hình hoặc quyền | Chỉ cấp cho principal quản trị được phê duyệt |

Không nên suy luận rằng quyền `read` bao gồm `export`, hoặc quyền `update` bao gồm `delete`. Nếu hai hành động có tác động bảo mật khác nhau, chúng cần được biểu diễn và kiểm tra riêng.

### 4.1. Kiểm tra cả loại hành động lẫn phạm vi thay đổi

Một yêu cầu `update` có thể thay đổi trường mô tả thông thường hoặc thay đổi trường nhạy cảm như chủ sở hữu, tenant, trạng thái phê duyệt hay quyền truy cập. Nếu hệ thống chỉ kiểm tra action là `update`, principal có thể sửa những trường vượt quá nhiệm vụ.

Chính sách có thể chia nhỏ thao tác, ví dụ:

- `update-description`: sửa phần mô tả.
- `change-owner`: chuyển chủ sở hữu.
- `change-classification`: thay đổi mức phân loại dữ liệu.
- `grant-access`: cấp quyền cho principal khác.
- `approve-payment`: phê duyệt giao dịch.

Nếu không thể tách action, hệ thống cần kiểm tra riêng các trường và giá trị trước khi áp dụng thay đổi. Việc ủy quyền cho một thao tác không tự động ủy quyền mọi hậu quả phụ của thao tác đó.

## 5. Kiểm tra quyền trên từng tài nguyên cụ thể

Quyền ở mức loại tài nguyên không luôn đồng nghĩa với quyền trên mọi đối tượng thuộc loại đó. Một principal có thể đọc báo cáo của tenant mình nhưng không được đọc báo cáo của tenant khác. Một người có thể cập nhật hồ sơ do mình quản lý nhưng không được sửa hồ sơ của người khác.

Kiểm tra đối tượng (object-level authorization) cần xác minh:

- Tài nguyên có tồn tại và thuộc đúng miền quản trị không?
- Tài nguyên thuộc tenant, tổ chức, dự án hoặc chủ sở hữu nào?
- Principal có quan hệ hợp lệ với tài nguyên không?
- Mức phân loại hoặc trạng thái tài nguyên có cho phép thao tác không?
- Có điều kiện riêng cho tài nguyên đó, chẳng hạn khóa, lưu trữ, phê duyệt hoặc hạn chế pháp lý không?

Ví dụ, quyền `read-report` có thể được cấp cho dịch vụ báo cáo, nhưng chỉ với tài nguyên mà thuộc tính `tenant_id` khớp tenant được gắn cho principal. Việc thay đổi ID tài nguyên trong yêu cầu không được làm cho dịch vụ truy cập được dữ liệu ngoài phạm vi.

### 5.1. Ngăn lỗi truy cập đối tượng bằng ID đoán được

Một lỗi phổ biến là hệ thống kiểm tra principal đã xác thực nhưng không kiểm tra quyền đối với ID đối tượng được gửi trong yêu cầu. Nếu người gọi thay ID từ `report-100` thành `report-101`, hệ thống có thể trả dữ liệu của người khác dù phiên TLS và chứng chỉ hoàn toàn hợp lệ.

Đây là lỗi kiểm soát truy cập ở mức đối tượng. ID khó đoán không thay thế kiểm tra quyền. Mỗi lần đọc, sửa, xóa hoặc xuất đối tượng cần xác minh quan hệ giữa principal, action và đúng tài nguyên đích.

## 6. RBAC và ABAC trong phân quyền dựa trên chứng chỉ

Hai mô hình thường được dùng là Role-Based Access Control (RBAC) và Attribute-Based Access Control (ABAC). Chúng có thể kết hợp với nhau.

### 6.1. RBAC: cấp quyền thông qua vai trò

RBAC gán principal vào một hoặc nhiều vai trò; vai trò chứa tập hành động được phép trên một số loại tài nguyên.

Ví dụ:

| Principal | Vai trò | Quyền khái quát |
|---|---|---|
| `svc-reporting` | `report-reader` | Đọc báo cáo trong phạm vi được cấu hình |
| `svc-report-writer` | `report-editor` | Tạo và cập nhật báo cáo được giao |
| `svc-audit` | `audit-reviewer` | Đọc nhật ký và xuất báo cáo kiểm toán theo chính sách |
| `svc-admin` | `security-admin` | Quản trị chính sách trong phạm vi được phê duyệt |

Chứng chỉ có thể giúp xác thực principal; hệ thống quản lý danh tính gán principal vào vai trò. Không nên suy ra vai trò chỉ từ chuỗi CN hoặc OU trừ khi CA có hồ sơ phát hành và cơ chế quản trị thuộc tính đó rõ ràng.

### 6.2. ABAC: quyết định theo thuộc tính

ABAC đánh giá các thuộc tính của principal, resource, action và context. Ví dụ, cho phép đọc khi:

- Principal có loại `service`.
- Principal được gán `tenant_id = north`.
- Resource có `tenant_id = north`.
- Resource có phân loại không vượt quá mức được phép.
- Action là `read`.
- Chứng chỉ và phiên xác thực còn đáp ứng chính sách.

ABAC phù hợp khi quyền phụ thuộc nhiều thuộc tính và điều kiện. Tuy nhiên, thuộc tính phải có nguồn gốc đáng tin cậy. Thuộc tính từ chứng chỉ chỉ đáng tin trong phạm vi CA và hồ sơ phát hành đã được chấp nhận; thuộc tính tài nguyên phải lấy từ nguồn dữ liệu có thẩm quyền, không lấy từ giá trị do người gọi tự khai báo.

### 6.3. Kết hợp RBAC và ABAC

Một thiết kế có thể dùng RBAC để xác định nhóm hành động cơ bản, sau đó dùng ABAC để giới hạn tenant, chủ sở hữu, phân loại dữ liệu và ngữ cảnh. Ví dụ, vai trò `report-reader` cho phép đọc báo cáo nói chung, nhưng ABAC chỉ cho phép đọc báo cáo thuộc tenant đã gắn với principal.

Không nên để vai trò rộng vô hiệu hóa ràng buộc tài nguyên. Nếu một principal có vai trò quản trị, chính sách vẫn cần xác định phạm vi quản trị, hành động nhạy cảm và yêu cầu phê duyệt.

## 7. Xây dựng chính sách theo principal, action, resource và context

Một quy tắc có thể được mô tả theo dạng:

```text
PERMIT khi:
  principal.status == "active"
  AND principal.role == "report-reader"
  AND action == "read"
  AND resource.type == "report"
  AND principal.tenant_id == resource.tenant_id
  AND resource.classification <= principal.clearance
  AND session.authentication_level >= required_level
```

Quy tắc này chỉ minh họa cấu trúc quyết định. Hệ thống thực tế cần định nghĩa rõ nguồn, kiểu dữ liệu, giá trị mặc định và cách xử lý khi thuộc tính thiếu hoặc không thể kiểm tra.

Một chính sách tốt cần trả lời:

1. Principal nào có thể thực hiện hành động?
2. Hành động nào được phép?
3. Trên loại tài nguyên và từng đối tượng nào?
4. Thuộc tính nào của principal và resource cần khớp?
5. Điều kiện ngữ cảnh nào phải thỏa mãn?
6. Khi có nhiều quy tắc cho phép và từ chối, quy tắc kết hợp nào được áp dụng?
7. Khi không có quy tắc phù hợp hoặc dữ liệu không đầy đủ, hệ thống sẽ làm gì?

Các quy tắc cần được viết đủ cụ thể để có thể kiểm thử. Một điều kiện như “dịch vụ đáng tin cậy được truy cập dữ liệu” quá mơ hồ nếu không xác định dịch vụ nào, dữ liệu nào, thao tác nào và phạm vi nào.

## 8. Nguyên tắc từ chối mặc định và xử lý xung đột

Một hệ thống phân quyền an toàn nên **từ chối mặc định** (default deny): nếu không có quy tắc rõ ràng cho phép yêu cầu, yêu cầu bị từ chối. Điều này bao gồm các trường hợp:

- Không tìm thấy principal.
- Principal không còn active.
- Không xác định được action hoặc resource.
- Thuộc tính bắt buộc bị thiếu, không hợp lệ hoặc không truy xuất được.
- Không có quy tắc cho phép phù hợp.
- Các quy tắc xung đột và chính sách kết hợp không cho phép quyết định an toàn.

Một mô hình kết hợp phổ biến là “deny overrides”: nếu có quy tắc từ chối áp dụng, yêu cầu bị từ chối dù một quy tắc khác cho phép. Một số hệ thống dùng thứ tự ưu tiên hoặc chính sách kết hợp khác, nhưng phải định nghĩa rõ và kiểm thử. Không nên để thứ tự tải cấu hình hoặc thứ tự bản ghi ngẫu nhiên quyết định quyền.

Lỗi dịch vụ chính sách, lỗi đọc thuộc tính hoặc timeout cũng cần có hành vi được quy định. Với thao tác nhạy cảm, không thể kiểm tra quyền thì thường phải từ chối thay vì tiếp tục theo quyền cũ hoặc mặc định cho phép.

## 9. Không tin thuộc tính do người gọi tự khai báo

Trong một yêu cầu, máy khách có thể gửi các trường như `user_id`, `tenant_id`, `role`, `owner` hoặc `scope`. Những trường này là dữ liệu đầu vào, không phải bằng chứng đáng tin rằng máy khách có quyền đại diện cho giá trị đó.

Hệ thống cần lấy thuộc tính từ nguồn có thẩm quyền:

| Thuộc tính | Nguồn nên dùng |
|---|---|
| Principal ID | Kết quả ánh xạ từ chứng chỉ đã xác thực và hệ thống quản lý danh tính |
| Issuer hoặc miền CA | Kết quả xác minh chuỗi chứng chỉ và trust policy |
| Tenant của principal | Bản ghi quản lý principal hoặc thuộc tính được CA xác minh theo hồ sơ được phê duyệt |
| Tenant/chủ sở hữu của resource | Cơ sở dữ liệu hoặc dịch vụ quản lý tài nguyên có thẩm quyền |
| Vai trò | Hệ thống quản lý quyền, không phải chuỗi CN tùy ý |
| Trạng thái tài khoản | Nguồn quản lý tài khoản hiện hành |
| Trạng thái chứng chỉ | Quy trình xác minh chứng chỉ và thông tin thu hồi theo chính sách |
| Mức độ nhạy cảm của dữ liệu | Metadata do chủ sở hữu dữ liệu hoặc hệ thống phân loại quản lý |

Nếu yêu cầu chứa `tenant_id` do người gọi gửi, hệ thống có thể dùng nó để xác định tài nguyên cần tìm, nhưng phải đối chiếu với tenant thực tế của principal và tài nguyên từ nguồn tin cậy. Không được dùng giá trị đó làm cơ sở duy nhất để cho phép truy cập.

## 10. Kiểm tra quyền ở từng điểm thực hiện thao tác

Kiểm tra quyền ở lớp giao diện hoặc API gateway là hữu ích nhưng không đủ nếu các đường truy cập khác có thể gọi trực tiếp dịch vụ nghiệp vụ hoặc kho dữ liệu. Quyết định cần được thực thi tại ranh giới có thẩm quyền đối với thao tác và tài nguyên.

Các nguyên tắc:

- Kiểm tra ở phía máy chủ hoặc thành phần có quyền quyết định, không dựa vào việc máy khách ẩn nút hoặc trường giao diện.
- Mọi đường dẫn tới cùng thao tác phải áp dụng chính sách tương đương.
- Kiểm tra cả khi truy cập qua API, tác vụ nền, hàng đợi, giao diện quản trị hoặc quy trình hàng loạt.
- Không tin rằng một lần kiểm tra ở đầu kết nối TLS có thể thay thế kiểm tra quyền ở mỗi yêu cầu nghiệp vụ.
- Với thao tác thay đổi trạng thái, kiểm tra quyền ngay trước khi commit thay đổi hoặc bảo đảm điều kiện vẫn đúng trong giao dịch.
- Không để một thành phần trung gian tự tạo principal hoặc role mạnh hơn danh tính đã xác thực.

Nếu một gateway xác thực chứng chỉ rồi truyền yêu cầu đến dịch vụ phía sau, thông tin principal phải được truyền qua kênh tin cậy và được bảo vệ khỏi giả mạo. Dịch vụ phía sau cần xác minh nguồn của assertion danh tính và vẫn áp dụng quyền đối với resource mà nó quản lý.

## 11. Kiểm tra quyền trên nhiều tài nguyên và thao tác hàng loạt

Một yêu cầu có thể tác động đến nhiều đối tượng, ví dụ xuất một tập báo cáo, cập nhật nhiều hồ sơ hoặc xóa một nhóm tài nguyên. Không nên kiểm tra quyền trên đối tượng đầu tiên rồi giả định mọi đối tượng còn lại đều thuộc cùng phạm vi.

Có hai cách xử lý thường gặp:

- **Kiểm tra từng đối tượng:** đánh giá quyền cho từng cặp action/resource. Cách này rõ ràng nhưng có thể tốn chi phí khi tập lớn.
- **Kiểm tra theo tập có ràng buộc:** xác định một tập tài nguyên bằng truy vấn đã giới hạn theo quyền của principal, sau đó áp dụng thao tác chỉ trên tập kết quả được phép.

Nếu yêu cầu hàng loạt có cả tài nguyên được phép và không được phép, chính sách phải xác định rõ hành vi:

- Từ chối toàn bộ để bảo đảm tính nguyên tử.
- Chỉ xử lý các đối tượng được phép và trả kết quả từng phần, nếu nghiệp vụ cho phép.
- Tách yêu cầu thành các nhóm theo quyền và thực hiện theo quy trình được kiểm soát.

Không được âm thầm bỏ qua đối tượng bị từ chối nếu điều đó khiến người gọi hiểu nhầm toàn bộ yêu cầu đã được thực hiện. Kết quả từng phần phải chỉ rõ trạng thái mà không tiết lộ dữ liệu của đối tượng mà người gọi không được phép truy cập.

## 12. Kiểm tra quyền khi tài nguyên hoặc trạng thái thay đổi

Một quyết định phân quyền được tính trước có thể trở nên lỗi thời nếu chủ sở hữu, tenant, trạng thái tài nguyên hoặc quyền của principal thay đổi trước khi thao tác hoàn tất. Đây là một dạng vấn đề thời điểm kiểm tra và thời điểm sử dụng (time-of-check to time-of-use, TOCTOU).

Ví dụ, hệ thống kiểm tra principal có quyền cập nhật một hồ sơ. Trước khi ghi dữ liệu, hồ sơ được chuyển sang tenant khác hoặc quyền của principal bị thu hồi. Nếu hệ thống dùng kết quả cũ mà không bảo đảm tính nhất quán, thao tác có thể vượt phạm vi mới.

Các biện pháp:

- Thực hiện kiểm tra quyền gần với thời điểm thao tác nhất có thể.
- Dùng giao dịch hoặc khóa phù hợp để bảo đảm thuộc tính resource không thay đổi giữa kiểm tra và cập nhật.
- Với tác vụ dài, kiểm tra lại quyền hoặc trạng thái trước các bước có tác động lớn.
- Khi quyền bị thu hồi, có cơ chế vô hiệu hóa cache quyết định hoặc giới hạn thời gian sống của cache.
- Không dùng kết quả authorization được cache vô thời hạn chỉ vì chứng chỉ còn hiệu lực.

Đối với thao tác đọc dữ liệu nhạy cảm, cần xem xét thời điểm dữ liệu được truy xuất và trả về. Với thao tác ghi, cần bảo đảm điều kiện được phép vẫn đúng khi commit.

## 13. Chứng chỉ, phiên TLS và độ mới của quyền

Chứng chỉ thường xác thực danh tính tại thời điểm bắt tay TLS. Kết nối có thể tồn tại lâu hoặc được khôi phục bằng session ticket/PSK. Tuy nhiên, quyền của principal có thể thay đổi nhanh hơn thời hạn chứng chỉ hoặc phiên TLS.

Ví dụ, một dịch vụ có chứng chỉ còn hiệu lực nhưng đã bị loại khỏi vai trò `report-reader`. Nếu hệ thống chỉ kiểm tra chứng chỉ lúc kết nối và cache quyền đến khi kết nối đóng, dịch vụ có thể tiếp tục đọc dữ liệu sau khi quyền đã bị thu hồi.

Do đó:

- Kiểm tra trạng thái principal và quyền theo chính sách tại thời điểm yêu cầu hoặc theo cơ chế cache có giới hạn rõ ràng.
- Phân biệt thu hồi chứng chỉ với thu hồi quyền. Một chứng chỉ có thể vẫn hợp lệ về mật mã nhưng principal đã bị khóa hoặc mất vai trò.
- Khi chứng chỉ bị thu hồi hoặc khóa bị lộ, xử lý cả kết nối đang mở và phiên có thể khôi phục theo chính sách.
- Khi quyền thay đổi, vô hiệu hóa cache quyết định và phiên ứng dụng liên quan nếu cần.
- Không suy ra quyền hiện tại chỉ từ việc một phiên TLS được thiết lập thành công trước đó.

## 14. Delegation và quyền đại diện

Một dịch vụ có thể gọi dịch vụ khác thay mặt người dùng hoặc một principal khác. Khi đó cần phân biệt danh tính trực tiếp của kết nối với danh tính mà yêu cầu đang đại diện.

Ví dụ, `gateway-service` kết nối mTLS tới `document-service`, nhưng yêu cầu được thực hiện thay mặt người dùng `user-42`. Chứng chỉ mTLS xác thực `gateway-service`; nó không tự chứng minh người dùng `user-42` đã được xác thực hoặc đã cho phép hành động đó.

Một cơ chế delegation an toàn cần:

- Xác minh principal trực tiếp của kết nối.
- Xác minh assertion hoặc token đại diện được phát hành bởi nguồn tin cậy.
- Ràng buộc assertion với đối tượng được đại diện, audience, thời hạn và phạm vi hành động.
- Giới hạn quyền của dịch vụ trung gian, tránh việc nó tự nâng quyền người dùng.
- Ghi nhận cả principal gọi trực tiếp lẫn principal được đại diện trong audit.
- Áp dụng chính sách kết hợp: dịch vụ gọi có quyền thực hiện delegation và người được đại diện có quyền thực hiện hành động tương ứng.

Không nên chỉ chuyển một trường `user_id` trong yêu cầu nội bộ rồi coi đó là delegation đáng tin cậy. Thông tin đại diện phải có nguồn gốc và tính toàn vẹn được xác minh.

## 15. Ghi nhận quyết định và kiểm toán

Một quyết định authorization cần có đủ thông tin để giải thích vì sao yêu cầu được cho phép hoặc từ chối. Nhật ký có thể ghi:

- Principal ID đã được ánh xạ.
- Issuer namespace hoặc tham chiếu chứng chỉ cần thiết cho điều tra.
- Action và loại resource được yêu cầu.
- Định danh resource ở mức phù hợp, không tiết lộ dữ liệu nhạy cảm không cần thiết.
- Các thuộc tính và chính sách liên quan tới quyết định.
- Kết quả `permit` hoặc `deny` và mã lý do.
- Thời điểm, nguồn yêu cầu và correlation ID.
- Principal trực tiếp và principal được đại diện, nếu có delegation.

Không ghi khóa riêng, mật khẩu, token bí mật hoặc toàn bộ dữ liệu nhạy cảm của resource vào log. Nhật ký cần được bảo vệ khỏi sửa đổi, giới hạn quyền đọc và lưu giữ theo chính sách. Việc ghi nhận nên đủ để phát hiện truy cập bất thường, chẳng hạn một principal đọc quá nhiều tài nguyên hoặc liên tục thử các ID ngoài phạm vi.

## 16. Ví dụ chính sách cho một dịch vụ báo cáo

Giả sử hệ thống có các principal dịch vụ được xác thực bằng chứng chỉ. Mỗi principal được ánh xạ vào một tenant và một vai trò. Một chính sách đơn giản có thể là:

| Principal/Role | Action | Resource | Điều kiện | Kết quả |
|---|---|---|---|---|
| `report-reader` | `read` | Báo cáo | Cùng tenant, principal active | Permit |
| `report-reader` | `export` | Báo cáo | Chỉ khi có quyền export riêng và dữ liệu được phép xuất | Permit hoặc Deny theo điều kiện |
| `report-reader` | `delete` | Báo cáo | Không có quy tắc cho phép | Deny |
| `report-editor` | `update` | Báo cáo | Cùng tenant; không thay owner hoặc classification | Permit |
| `report-editor` | `change-owner` | Báo cáo | Cần quyền riêng và phê duyệt | Deny nếu thiếu điều kiện |
| `security-admin` | `grant-access` | Quyền của principal khác | Có phê duyệt và nằm trong phạm vi quản trị | Permit theo điều kiện |

Một yêu cầu đọc báo cáo cần được đánh giá bằng dữ liệu thực tế của principal và resource:

```text
principal = authenticatedPrincipal()
resource = loadResourceFromAuthoritativeStore(request.resourceId)

decision = evaluate(
    principal = principal,
    action = "read",
    resource = resource,
    context = currentRequestContext
)

if decision == PERMIT:
    return resource.data
else:
    denyRequest()
```

Đoạn mã là pseudocode minh họa, không gắn với API hay ngôn ngữ cụ thể. Điểm quan trọng là tài nguyên được nạp từ nguồn có thẩm quyền, sau đó chính sách kiểm tra tenant và quyền trên đúng đối tượng. Không dùng `tenant_id` do máy khách tự gửi làm thuộc tính duy nhất để quyết định.

## 17. Những lỗi thường gặp

- **Coi chứng chỉ hợp lệ là đủ quyền:** xác thực chỉ xác nhận danh tính và quyền kiểm soát khóa; authorization vẫn cần đánh giá riêng.
- **Chỉ kiểm tra vai trò mà không kiểm tra resource:** principal có thể truy cập đối tượng thuộc tenant hoặc chủ sở hữu khác.
- **Dùng CN/OU trực tiếp làm role:** các trường mô tả không mặc nhiên là thuộc tính quyền được xác minh.
- **Kiểm tra quyền chỉ ở giao diện hoặc gateway:** đường truy cập khác có thể bỏ qua lớp kiểm tra đó.
- **Chỉ kiểm tra action chung:** quyền `update` có thể vô tình cho phép sửa trường nhạy cảm hoặc thay đổi quyền.
- **Tin ID tài nguyên do người gọi gửi:** ID chỉ xác định đối tượng cần tìm, không chứng minh người gọi có quyền truy cập.
- **Cho phép mặc định khi không tìm thấy chính sách:** lỗi hoặc thiếu dữ liệu có thể biến thành truy cập trái phép.
- **Dùng cache quyền quá lâu:** quyền bị thu hồi nhưng quyết định cũ vẫn được dùng.
- **Không kiểm tra từng đối tượng trong yêu cầu hàng loạt:** một đối tượng được phép có thể mở đường truy cập các đối tượng khác.
- **Nhầm principal của kết nối với người được đại diện:** mTLS xác thực dịch vụ trung gian, không tự xác thực người dùng phía sau nó.
- **Không ghi nhận lý do từ chối:** khó điều tra và phát hiện hành vi dò tìm tài nguyên.

## 18. Ma trận kiểm thử authorization

Kiểm thử cần bao phủ principal, action, resource và context, không chỉ kiểm tra chứng chỉ có hợp lệ hay không.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Principal active có quyền `read` trên resource cùng tenant | Permit |
| Cùng principal yêu cầu `delete` khi chỉ có quyền `read` | Deny |
| Principal có role đúng nhưng resource thuộc tenant khác | Deny |
| Người gọi thay resource ID sang đối tượng ngoài phạm vi | Deny |
| Principal không ánh xạ được từ chứng chỉ | Deny hoặc quy trình đăng ký riêng; không tự tạo quyền |
| Chứng chỉ hợp lệ nhưng principal bị khóa | Deny |
| Thuộc tính tenant của resource không truy xuất được | Deny với thao tác cần thuộc tính đó |
| Yêu cầu `update` chỉ thay trường được phép | Permit nếu mọi điều kiện khác đạt |
| Yêu cầu `update` thay owner hoặc quyền truy cập nhưng thiếu quyền riêng | Deny |
| Yêu cầu hàng loạt gồm đối tượng được và không được phép | Áp dụng chính sách atomic hoặc partial result đã công bố; không bỏ qua âm thầm |
| Quyền bị thu hồi trong lúc tác vụ dài đang chạy | Kiểm tra lại trước bước có tác động hoặc commit theo chính sách |
| Dịch vụ gọi thay mặt người dùng nhưng assertion không hợp lệ | Deny delegation |
| Dịch vụ gọi có quyền nhưng người được đại diện không có quyền | Deny theo chính sách kết hợp |
| Policy service không khả dụng | Deny đối với thao tác cần quyết định mới, trừ khi có chính sách dự phòng an toàn được xác định rõ |

Nên kiểm thử cả đường đi thành công, lỗi quyền, dữ liệu biên, tài nguyên không tồn tại, thuộc tính thiếu và các tình huống thay đổi quyền trong khi phiên còn mở. Kiểm thử phải xác minh rằng không có đường truy cập thay thế bỏ qua kiểm tra ở mức đối tượng.

## 19. Danh sách rà soát trước khi cho phép thao tác

Với mỗi yêu cầu dựa trên chứng chỉ, hãy xác nhận:

- Chứng chỉ đã được xác minh theo trust anchor và chính sách phù hợp.
- Bằng chứng sở hữu khóa riêng đã được kiểm tra.
- Định danh chứng chỉ đã được ánh xạ sang principal ổn định, không dựa trực tiếp vào CN tùy ý.
- Principal còn active và có quyền trong thời điểm hiện tại.
- Action được xác định cụ thể, bao gồm các thay đổi phụ có tác động bảo mật.
- Resource được nạp từ nguồn có thẩm quyền và được kiểm tra ở mức từng đối tượng.
- Tenant, owner, classification và quan hệ với principal được xác minh.
- Context cần thiết có nguồn đáng tin cậy và không do người gọi tự khai báo.
- Chính sách áp dụng default deny và quy tắc xử lý xung đột rõ ràng.
- Mọi đường thực hiện thao tác đều kiểm tra quyền ở phía có thẩm quyền.
- Yêu cầu hàng loạt có hành vi partial/atomic rõ ràng.
- Quyền được kiểm tra lại khi trạng thái có thể thay đổi trước khi thao tác hoàn tất.
- Delegation được xác minh và giới hạn theo audience, thời hạn, scope.
- Quyết định được ghi nhận đủ để kiểm toán mà không làm lộ bí mật.
- Thay đổi quyền, thu hồi chứng chỉ và trạng thái phiên được áp dụng theo chính sách.

## 20. Nguyên tắc cần ghi nhớ

Chứng chỉ số giúp xác minh danh tính và quyền kiểm soát khóa riêng; nó không tự cấp quyền truy cập. Một quyết định authorization cần xét principal đã xác thực, hành động cụ thể, tài nguyên cụ thể và ngữ cảnh đáng tin cậy. Quyền đọc không tự bao gồm quyền sửa, xóa hoặc xuất; quyền trên một loại tài nguyên không tự bao gồm mọi đối tượng thuộc loại đó.

Thiết kế an toàn cần ánh xạ chứng chỉ sang principal ổn định, lấy thuộc tính từ nguồn có thẩm quyền, kiểm tra quyền tại ranh giới thực hiện thao tác, từ chối mặc định khi thiếu điều kiện và xử lý đúng yêu cầu nhiều tài nguyên. Quyền cũng cần được đánh giá với độ mới phù hợp vì chứng chỉ, phiên TLS, trạng thái tài khoản và chính sách có vòng đời khác nhau. Chỉ thực hiện thao tác sau khi quyết định cho phép áp dụng cho đúng principal, action và resource.

## Tài liệu chuẩn tham khảo

- NIST SP 800-162 — Guide to Attribute Based Access Control (ABAC) Definition and Considerations.
- NIST SP 800-207 — Zero Trust Architecture.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
