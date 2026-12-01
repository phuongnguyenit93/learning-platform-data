# Giới hạn dữ liệu đầu vào được dùng khi đánh giá quyền

## Mục tiêu và tình huống cần giải quyết

Phân quyền chi tiết thường cần nhiều dữ liệu hơn một role: tenant, chủ sở hữu, số tiền, trạng thái tài nguyên, nhóm tổ chức, mức xác thực hoặc ngữ cảnh mạng. Càng nhiều đầu vào, càng cần kiểm soát rõ nguồn gốc và ý nghĩa của chúng.

Một policy có thể viết đúng biểu thức nhưng vẫn cấp quyền sai nếu dựa trên dữ liệu do người gọi tự khai. Keycloak có thể đánh giá chính xác giá trị được cung cấp; điều đó không chứng minh giá trị phản ánh đúng danh tính hoặc tài nguyên thực tế.

Sau bài này, người học có thể:

- Phân biệt dữ liệu do caller lựa chọn với dữ kiện có thẩm quyền để ra quyết định.
- Giới hạn thuộc tính được đưa vào đánh giá theo tên, kiểu, số lượng, kích thước và độ mới.
- Bảo vệ các claim phục vụ phân quyền ngay từ User Profile, mapper và nguồn danh tính.
- Tránh ghi đè ngữ cảnh, trộn tenant, tái sử dụng dữ kiện sai tài nguyên hoặc mặc định mở quyền khi thiếu thông tin.
- Thiết kế kiểm chứng cho luồng API tích hợp Keycloak Authorization Services.

Nội dung áp dụng cho hệ thống bảo mật nói chung, không phụ thuộc ngôn ngữ hay framework.

## 1. Một biểu thức đúng có thể sử dụng dữ liệu sai

Giả sử người dùng muốn phê duyệt hóa đơn:

```http
POST /invoices/INV-7001/approve
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "tenant_id": "tenant-a",
  "created_by": "someone-else",
  "amount_vnd": 1000,
  "approval_limit_vnd": 200000000,
  "network_zone": "trusted"
}
```

Trong database, hóa đơn thực tế có thể thuộc tenant B, do chính caller tạo và có số tiền 300 triệu đồng. Nếu API dùng nguyên body để xây đầu vào cho policy, người gọi đã tự viết những “sự thật” quyết định quyền của mình.

Biểu thức sau không có ích nếu mọi biến đều lấy từ request chưa được kiểm chứng:

```text
permit = sameTenant
         AND callerIsNotCreator
         AND approvalLimit >= amount
         AND networkZone == trusted
```

Cần phân biệt:

- **Yêu cầu:** caller muốn thao tác trên `INV-7001`.
- **Dữ kiện:** `INV-7001` thuộc tenant nào, ai tạo, số tiền bao nhiêu.
- **Quyền:** caller được thao tác trên hóa đơn đó trong điều kiện nào.

Caller có thể gửi ID để yêu cầu tìm tài nguyên. Việc biết ID không chứng minh quyền truy cập; thông tin đi kèm ID cũng không tự thay thế dữ liệu đã lưu.

## 2. Mỗi thuộc tính cần một nguồn có thẩm quyền

Trước khi thêm điều kiện vào policy, lập bảng nguồn dữ liệu:

| Dữ kiện | Nguồn có thể có thẩm quyền theo thiết kế | Nguồn không đủ để tự cấp quyền |
|---|---|---|
| Danh tính caller | Token đã xác thực với issuer được tin cậy | `user_id` trong body hoặc header tự khai |
| Role, membership | Nguồn quản trị quyền hoặc claim được phát hành theo hợp đồng tin cậy | Chuỗi `roles` do frontend gửi |
| Tenant của hóa đơn | Kho dữ liệu sở hữu hóa đơn | Tenant do caller gắn vào request |
| Người tạo, số tiền, trạng thái | Bản ghi nghiệp vụ hiện hành | Bản sao dữ liệu trên trình duyệt |
| Hạn mức phê duyệt | Nguồn quyền/hạn mức được tổ chức quản lý | Thuộc tính hồ sơ caller được tự sửa |
| Ngữ cảnh mạng | Thành phần mạng được tin cậy theo kiến trúc | `X-Network-Zone: trusted` từ Internet |
| Thời điểm đánh giá | Đồng hồ và nguồn thời gian phía server | Thời gian thiết bị người dùng tự báo |

“Có thẩm quyền” là quyền quyết định giá trị nghiệp vụ đó, không chỉ là có kết nối TLS. Một API nội bộ đã xác thực vẫn có thể chuyển tiếp nguyên dữ liệu giả mạo của người dùng.

OWASP nhấn mạnh rằng xác thực điểm thực thi không làm các thuộc tính được sao chép từ request trở thành dữ liệu có thẩm quyền. Cần xác định ai được sửa từng policy và thuộc tính, nguồn quản lý và độ trễ thay đổi quyền chấp nhận được. Xem [Authorization Policy and Data Distribution](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Policy_And_Data_Distribution_Cheat_Sheet.html).

Với hệ thống đa tenant, nguồn dữ liệu cũng phải được ràng buộc theo tenant. Không lấy hạn mức ở tenant A rồi dùng để phê duyệt hóa đơn tenant B chỉ vì cùng một subject.

## 3. Token có chữ ký vẫn cần hợp đồng claim và quyền sửa thuộc tính

Token đã được xác thực bảo vệ tính toàn vẹn và nguồn phát hành. Tuy nhiên, điều đó chưa bảo đảm mọi claim trong token đều thích hợp để cấp quyền.

Ví dụ, ứng dụng đưa `approval_limit_vnd` từ User Profile vào access token. Nếu người dùng được tự sửa thuộc tính này qua luồng self-service, người dùng có thể thay hạn mức rồi nhận token mới mang giá trị đã tăng. Chữ ký của Keycloak vẫn đúng; vấn đề nằm ở quyền quản trị dữ liệu nguồn.

### 3.1. Kiểm tra quyền chỉnh sửa tại nguồn

Với claim dùng cho phân quyền, cần xác định:

- Ai được tạo và sửa thuộc tính nguồn?
- Thuộc tính được đồng bộ từ hệ thống nào?
- Có thể bị ghi đè qua đăng ký, cập nhật hồ sơ hoặc liên kết nhà cung cấp danh tính không?
- Mapper nào đưa giá trị vào token, cho client và audience nào?
- Có validator, giới hạn giá trị và quy trình thu hồi hay sửa sai không?

Keycloak User Profile hỗ trợ schema, validation và quyền xem/sửa thuộc tính theo ngữ cảnh người dùng hoặc quản trị. Hãy kiểm tra `Who can edit` cho dữ liệu ảnh hưởng quyền; không cho tự sửa chỉ vì thuộc tính đang nằm trên màn hình hồ sơ. Xem [User Profile trong hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_user-profile).

Các thuộc tính như tên hiển thị có thể phù hợp cho self-service. Tenant được cấp quyền, mức đặc quyền, giới hạn tiền hoặc phân loại nhân sự thường cần nguồn quản trị phù hợp với trách nhiệm của tổ chức.

### 3.2. Xác thực token trước khi dùng claim

Trước khi dùng dữ liệu danh tính, API cần kiểm tra issuer, chữ ký bằng khóa và thuật toán được cấu hình, audience, thời hạn và các điều kiện token theo hợp đồng ứng dụng. Không dùng ID token như access token của API chỉ vì cả hai có dạng JWT.

Không theo URL khóa tùy ý từ header token chưa tin cậy. Việc nhận `jku`, `x5u` hoặc `kid` không được biến thành quyền truy vấn tùy ý tới mạng hoặc kho dữ liệu. Các yêu cầu này phù hợp với [RFC 8725 về thực hành an toàn cho JWT](https://www.rfc-editor.org/rfc/rfc8725.html).

Chỉ ánh xạ những claim cần thiết vào mô hình quyết định. Token có thêm claim hợp lệ cho ứng dụng khác không có nghĩa policy của API hiện tại phải sử dụng chúng.

## 4. Xây ngữ cảnh theo danh sách cho phép, không gộp nguyên request

Một mẫu sai thường gặp:

```text
facts = merge(verifiedTokenClaims, databaseRecord, request.body)
decision = evaluate(facts)
```

Nếu phần merge sau cùng ghi đè phần trước, caller có thể thay subject, tenant, role hoặc giá trị tài nguyên. Đảo thứ tự merge vẫn không giải quyết đầy đủ việc nhận quá nhiều trường không được định nghĩa.

Mẫu thiết kế rõ ràng hơn:

```text
identity = verifyAccessToken(request.authorization)
invoiceId = validateInvoiceIdentifier(request.route.invoiceId)
invoice = loadInvoiceFromAuthoritativeStore(invoiceId)
limits = loadApprovalLimits(identity.issuer, identity.subject, invoice.tenantId)

facts = {
    subject: {
        issuer: identity.issuer,
        id: identity.subject,
        roles: selectExpectedRoles(identity),
        approvalLimitVnd: limits.approveInvoice
    },
    action: "invoice:approve",
    resource: {
        id: invoice.id,
        tenantId: invoice.tenantId,
        createdBy: invoice.createdBy,
        amountVnd: invoice.amountVnd,
        status: invoice.status,
        version: invoice.version
    },
    environment: {
        evaluatedAt: serverClock.now()
    }
}

validateFactsAgainstContract(facts)
decision = evaluateOnlyTheseFacts(facts)
enforceDecisionForExactOperation(decision, invoice)
```

Đây là pseudocode ứng dụng, không phải định dạng request hoặc thư viện của Keycloak. Nó minh họa nguyên tắc dựng dữ kiện từ các nguồn rõ ràng trước khi ánh xạ sang cơ chế authorization được triển khai.

Các namespace `subject`, `resource`, `environment` do ứng dụng minh họa tự định nghĩa. Caller không được thêm field vào những namespace này để thay đổi dữ kiện có thẩm quyền.

```mermaid
flowchart LR
    R[Request: ID và dữ liệu thao tác được phép] --> V[Kiểm tra schema và phạm vi request]
    T[Access token] --> A[Xác thực và chọn claim cần dùng]
    DB[(Kho dữ liệu nghiệp vụ)] --> B[Tải tài nguyên và tenant hiện hành]
    P[(Nguồn quyền được quản trị)] --> C[Tải hạn mức và membership]
    V --> F[Bộ facts tối thiểu có nguồn gốc rõ ràng]
    A --> F
    B --> F
    C --> F
    F --> E[Đánh giá bằng policy]
    E --> API[API thực thi đúng thao tác và tài nguyên]
```

Một trường như `comment` có thể là dữ liệu nghiệp vụ hợp lệ cho thao tác phê duyệt nhưng không cần tham gia quyết định quyền. Dữ liệu được chấp nhận trong request không đồng nghĩa dữ liệu đó phải được gửi sang hệ thống đánh giá policy.

## 5. Lập hợp đồng đầu vào cho từng quyết định

Một hợp đồng nên ghi tên trường, nguồn, kiểu, điều kiện bắt buộc, giới hạn và cách xử lý khi sai. Ví dụ cho nghiệp vụ hóa đơn:

| Trường khái niệm | Kiểu | Nguồn | Quy tắc minh họa |
|---|---|---|---|
| `subject.id` | Chuỗi định danh | Token đã xác thực | Bắt buộc; gắn với issuer |
| `subject.approvalLimitVnd` | Số nguyên không âm | Nguồn hạn mức | Bắt buộc cho approve; kiểm tra miền giá trị |
| `action` | Giá trị cố định | API | Chỉ `invoice:approve` ở thao tác này |
| `resource.id` | Chuỗi định danh | Route đã kiểm tra và bản ghi tìm được | Phải trùng tài nguyên sẽ cập nhật |
| `resource.tenantId` | Chuỗi định danh | Kho hóa đơn | Bắt buộc; dùng khi tra quyền theo tenant |
| `resource.amountVnd` | Số nguyên không âm | Kho hóa đơn | Không dùng giá trị body để thay thế |
| `resource.status` | Enum | Kho hóa đơn | Chỉ các trạng thái đã được định nghĩa |
| `resource.version` | Số phiên bản | Kho hóa đơn | Dùng phát hiện dữ liệu thay đổi |

Đây là hợp đồng logic của ứng dụng. Nếu giao thức tích hợp biểu diễn giá trị dưới dạng chuỗi hoặc mảng, lớp ánh xạ phải chuyển đổi và kiểm tra có chủ đích; không để policy tự đoán kiểu từ dữ liệu tùy ý.

### 5.1. Kiểm tra cả cú pháp và ý nghĩa

Những giá trị trông gần giống nhau có thể gây quyết định khác:

```text
1000000            số nguyên
"1000000"          chuỗi số
"1,000,000"        chuỗi phụ thuộc định dạng
true               boolean
"true"             chuỗi
["finance"]        tập giá trị
"finance-admin"    một chuỗi khác
```

Không ép kiểu tùy tiện, chẳng hạn coi mọi chuỗi không rỗng là true. Với membership và scope, dùng phép kiểm tra phần tử theo hợp đồng; tìm chuỗi con `admin` có thể khớp những tên không có ý nghĩa đặc quyền đó.

Giới hạn mã hóa và chuẩn hóa phải được định nghĩa riêng theo loại định danh. Không tự chuyển mọi subject hoặc issuer sang chữ thường vì điều đó có thể thay đổi cách nhận dạng. Mục tiêu là có một biểu diễn được thống nhất, không phải biến các định danh khác nhau thành một.

### 5.2. Xác định hành vi khi có field lạ, trùng khóa hoặc nhiều giá trị

Với object facts do ứng dụng tự dựng, chỉ chuyển những field được định nghĩa. Với request đầu vào, có thể từ chối field ảnh hưởng phân quyền không được phép xuất hiện, thay vì âm thầm gộp vào ngữ cảnh.

Cần có quy tắc cho khóa JSON trùng, nhiều header cùng tên và query parameter lặp. Nếu gateway dùng giá trị đầu nhưng API dùng giá trị cuối, người gọi có thể làm các tầng hiểu khác nhau.

Không tự cắt bớt danh sách group hoặc role khi vượt giới hạn. Việc bỏ một group “bị hạn chế” khỏi đầu vào có thể làm policy phủ định nhóm đó cho phép ngoài dự kiến. Hãy báo lỗi đầu vào theo hợp đồng hoặc đổi thiết kế sang tra cứu có kiểm soát.

OWASP khuyến nghị kiểm tra trường được phép, kiểu, miền giá trị, độ dài, số phần tử và giới hạn parser trước khi xử lý quá nhiều dữ liệu. Xem [Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

## 6. Kiểm soát dữ liệu bổ sung đi vào Keycloak Authorization Services

Authorization Services có thể sử dụng thông tin danh tính, resource và ngữ cảnh. Việc tích hợp cung cấp thêm claims là khả năng kỹ thuật; mức độ tin cậy của từng claim vẫn thuộc hợp đồng bảo mật của hệ thống.

Tài liệu hiện hành có cơ chế đưa claims bổ sung qua `claim_token`. Phần pushing claims mô tả payload gồm các claim có giá trị dạng mảng chuỗi, đồng thời dành riêng tiền tố `kc.` cho ngữ cảnh do server kiểm soát và lọc tiền tố này khỏi claims do người dùng cung cấp. Xem [Pushing claims trong Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/#_service_pushing_claims).

Cần đối chiếu khả năng và hành vi đúng phiên bản đang triển khai. Không dựa vào một biện pháp lọc ở phiên bản khác để bảo vệ deployment hiện tại; cũng không dùng tiền tố `kc.` cho namespace ứng dụng tùy chỉnh.

Các nguyên tắc tích hợp:

- Không cho caller tự khai claim như `is_admin`, `tenant_membership` hoặc `approved_limit` rồi dùng chúng làm bằng chứng cấp quyền.
- Không coi BASE64 hay một cấu trúc JSON có hình thức token là cơ chế xác thực nguồn dữ liệu.
- Nếu có xác thực thông điệp hoặc token bổ sung, vẫn phải kiểm tra issuer, audience, thời hạn và quyền phát biểu về thuộc tính đó.
- Chọn tên claim ứng dụng rõ nghĩa, tránh xung đột với claim danh tính, resource hoặc ngữ cảnh nội bộ.
- Chỉ gửi dữ liệu mà policy đang sử dụng, với schema và giá trị đã kiểm chứng.

Nếu lớp thực thi thu thập dữ liệu từ header, query hoặc body để gửi tiếp, dữ liệu vẫn giữ mức độ tin cậy của nguồn ban đầu. Mạng nội bộ và kết nối đã xác thực giữa các dịch vụ không tự sửa được việc caller đã tự khai dữ kiện sai.

Tương tự, nếu Role policy dùng `Fetch Roles` hoặc Group policy lấy membership theo một nguồn khác, phải tính nguồn đó vào hợp đồng đánh giá. Không giả định toàn bộ đầu vào đều nằm trong token đang xem trên trình duyệt.

## 7. Giới hạn tài nguyên xử lý và dữ liệu được chia sẻ

Đầu vào quá lớn còn có thể làm đánh giá quyền chậm, tăng bộ nhớ và làm hệ thống xác thực/phân quyền mất ổn định. Các giới hạn cần đặt ở những tầng có khả năng thực thi: ingress, API, parser, bộ dựng facts và client gọi hệ thống policy.

Ví dụ một ngân sách thiết kế thử nghiệm có thể là:

```text
Tối đa 16 thuộc tính ngữ cảnh tùy chỉnh cho một loại quyết định.
Tối đa 32 giá trị cho một thuộc tính dạng tập.
Tối đa 128 ký tự cho từng mã định danh ngắn.
Tối đa 8 KiB cho phần ngữ cảnh bổ sung sau khi tuần tự hóa.
```

Các số trên chỉ minh họa cách ghi một hợp đồng, không phải mặc định hoặc khuyến nghị chung của Keycloak. Phải chọn theo dữ liệu thực tế, yêu cầu nghiệp vụ, khả năng giao thức và kiểm thử tải. Giới hạn ký tự và giới hạn byte cũng là hai đại lượng khác nhau khi có Unicode.

Không áp một giới hạn nhóm tùy ý rồi loại bỏ membership hợp lệ. Nếu người dùng thực tế thuộc rất nhiều nhóm, có thể cần đưa ít thông tin hơn vào token và sử dụng một nguồn tra cứu quyền phù hợp.

Nguyên tắc tối thiểu hóa dữ liệu cũng giúp bảo vệ riêng tư:

- Không gửi toàn bộ hồ sơ người dùng chỉ để kiểm tra một mã bộ phận.
- Không gửi toàn bộ hóa đơn nếu policy chỉ cần tenant, trạng thái và số tiền.
- Không truyền client secret, bearer token nguyên vẹn hoặc nội dung tài liệu vào claim không cần thiết.
- Không dùng dữ liệu cá nhân làm tên tài nguyên hoặc khóa ngữ cảnh khi một định danh nội bộ đã đủ.

Nếu cần gọi nguồn dữ liệu ngoài để bổ sung thuộc tính, URL, phương thức và phạm vi truy vấn phải được cấu hình hoặc kiểm soát phía server. Không cho request tự chỉ định một URL bất kỳ để hệ thống quyền truy cập thay caller. Đặt timeout, giới hạn kích thước phản hồi và kiểm tra schema của dữ liệu trả về.

## 8. Dữ liệu đúng phải còn phù hợp với thao tác hiện tại

Dữ kiện có nguồn gốc đúng vẫn có thể cũ hoặc được dùng nhầm nơi.

Ví dụ:

- Hạn mức của Minh ở tenant A được cache rồi dùng cho tenant B.
- Quyền xuất một báo cáo được dùng để tải báo cáo khác.
- Hóa đơn được tăng số tiền sau khi policy đánh giá.
- Một token quyền được cấp trước khi người dùng bị gỡ khỏi nhóm nhưng tiếp tục được dùng trong khoảng thời gian dài.

Vì vậy, hợp đồng cần ràng buộc dữ liệu và quyết định theo subject, tenant, resource, action và thời điểm. Cache theo mỗi user ID không đủ nếu cùng người dùng có quyền khác nhau giữa các tenant.

Với thay đổi tài nguyên, có thể kiểm tra version hoặc dùng giao dịch để bảo đảm trạng thái lúc thực thi phù hợp với trạng thái đã đánh giá. Nếu dữ liệu quan trọng thay đổi, cần đánh giá lại thay vì tiếp tục sử dụng kết luận cũ.

Với thay đổi quyền, tổ chức cần định nghĩa độ trễ thu hồi chấp nhận được, từ đó chọn thời hạn token, cache và cơ chế kiểm tra nguồn. Không có một thời hạn chung phù hợp mọi thao tác từ đọc dữ liệu công khai đến phê duyệt khoản tiền lớn.

## 9. Thiếu hoặc sai dữ liệu không được biến thành điều kiện cho phép

Một lỗi tinh vi là khi đọc membership thất bại, hệ thống thay bằng mảng rỗng rồi chạy policy “người không thuộc nhóm bị hạn chế được phép”. Mảng rỗng khiến điều kiện phủ định đạt, dù thực tế hệ thống chưa biết membership.

Cần phân biệt ba trạng thái:

```text
Có dữ liệu hợp lệ và điều kiện đạt.
Có dữ liệu hợp lệ và điều kiện không đạt.
Không có đủ dữ liệu hợp lệ để quyết định.
```

Trạng thái thứ ba không được tự đồng nhất với giá trị nghiệp vụ có lợi cho caller. Không có số tiền không có nghĩa số tiền bằng 0; không đọc được tenant không có nghĩa tài nguyên dùng chung; không lấy được risk score không có nghĩa rủi ro thấp.

Một mẫu xử lý:

```text
if requiredFactsAreInvalidOrUnavailable:
    stopProtectedOperation()
    recordInternalReasonWithoutSecrets()
else:
    evaluatePolicyUsingValidatedFacts()
```

Đây là kiểm soát tại ranh giới đầu vào và điểm thực thi. Không mặc định rằng chỉ cần một policy trả DENY thì mọi permission khác luôn bị chặn; phải kiểm tra cách kết hợp quyết định của mô hình thực tế.

Khi nguồn thuộc tính timeout, có thể trả lỗi tạm thời hoặc từ chối theo hợp đồng API. Điều quan trọng là không thực hiện thao tác được bảo vệ và không fallback sang một role rộng để “giữ hệ thống hoạt động”.

## 10. Các tình huống cần kiểm chứng

Bảng dưới là tiêu chí kiểm chứng cho hệ thống khi triển khai, chưa phải kết quả chạy kiểm thử thực tế trong bài học.

| Tình huống | Hành vi mong đợi |
|---|---|
| Caller gửi tenant khác trong body | Không ghi đè tenant của resource từ nguồn có thẩm quyền |
| Caller tăng hạn mức trong request | Không dùng giá trị đó để cấp quyền |
| Người dùng thử tự sửa thuộc tính hạn mức trong hồ sơ | Bị chặn theo quyền chỉnh sửa nguồn đã thiết kế |
| Token đúng chữ ký nhưng sai audience | Bị từ chối trước khi dùng claim cho API |
| Header nội bộ bị caller tự thêm | Không trở thành bằng chứng danh tính hay đặc quyền |
| Field sai kiểu, null hoặc thiếu bắt buộc | Không được chuyển thành giá trị mở quyền |
| Thuộc tính ngữ cảnh vượt số lượng hoặc kích thước | Bị xử lý theo giới hạn, không cắt bớt âm thầm làm đổi nghĩa quyền |
| Query, header hoặc JSON có giá trị mâu thuẫn | Các tầng không dùng cách diễn giải khác nhau để quyết định |
| Cùng subject, khác tenant | Không tái sử dụng dữ kiện hoặc cache sai phạm vi |
| Resource đổi version sau đánh giá | Không thực thi bằng dữ kiện cũ ngoài chính sách nhất quán |
| Nguồn membership lỗi khi có policy phủ định | Không biến lỗi thành kết luận người dùng không thuộc nhóm |
| Caller cố ghi đè ngữ cảnh server hoặc gửi URL tra cứu tùy ý | Không điều khiển được nguồn thời gian, danh tính client hay địa chỉ truy cập của server |

Có thể dùng Evaluate để quan sát cách policy phản ứng với dữ liệu thiếu hoặc thay đổi, nhưng phải kiểm chứng thêm luồng API thật: caller có đưa được dữ liệu giả qua ranh giới tin cậy hay không, parser có xử lý nhất quán không và điểm thực thi có chặn thao tác khi đầu vào không hợp lệ không.

Một bộ đầu vào tốt không phải bộ có nhiều thuộc tính nhất. Đó là bộ dữ kiện nhỏ, đúng mục đích, có nguồn quản trị rõ ràng, được kiểm tra cấu trúc và còn phù hợp với thao tác đang thực hiện. Keycloak Authorization Services khi đó mới có cơ sở đáng tin cậy để đánh giá policy, và API có thể thực thi quyền đúng trên tài nguyên thực tế.