# Consistent deny response: Phản hồi từ chối truy cập nhất quán

## 1. Vấn đề: từ chối đúng nhưng trả lời sai vẫn có thể làm lộ dữ liệu

Trong hệ thống có phân quyền, quyết định `DENY` là kết quả hợp lệ khi người gọi không được phép thực hiện một hành động trên tài nguyên cụ thể. Tuy nhiên, **cách API diễn đạt quyết định từ chối** cũng là một phần của kiểm soát truy cập. Hai yêu cầu bị từ chối vì cùng một chính sách nhưng có thông điệp, cấu trúc JSON, header hoặc mã HTTP khác nhau có thể vô tình tiết lộ sự tồn tại của tài nguyên, tenant, tài khoản và những quan hệ truy cập bí mật.

Ví dụ, ứng dụng lưu hợp đồng của hai tenant `Acme` và `Beta`. Người dùng thuộc `Acme` thử truy cập:

- `GET /api/contracts/7001`: hợp đồng 7001 thực sự không tồn tại.
- `GET /api/contracts/7002`: hợp đồng 7002 tồn tại nhưng thuộc `Beta`.
- `GET /api/contracts/7003`: hợp đồng 7003 thuộc `Acme` nhưng là hồ sơ riêng không chia sẻ cho người gọi.

Nếu API trả lần lượt **404 “not found”**, **403 “belongs to Beta”**, và **403 “owned by another employee”**, người gọi có thể dò mã hợp đồng và suy ra thông tin mà họ không có quyền biết. Việc endpoint đã ngăn tải nội dung chưa đồng nghĩa là phản hồi an toàn.

Bài học thuộc module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, chương **Error handling**, tập trung vào **consistent deny response**: xây dựng phản hồi từ chối nhất quán, đủ thông tin cho client hợp lệ nhưng không tiết lộ chi tiết kiểm tra quyền cho người không có thẩm quyền. Người học sẽ vận dụng mô hình **chủ thể – hành động – tài nguyên – ngữ cảnh**, RBAC, ABAC, quyền cấp đối tượng và tenant, xử lý ở server, chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Sau bài học, bạn có thể:

1. Phân biệt phản hồi cho thiếu xác thực, thiếu quyền, tài nguyên cần che giấu và lỗi dịch vụ phân quyền.
2. Thiết kế hợp đồng lỗi thống nhất cho API, ứng dụng và các luồng truy cập dữ liệu.
3. Chọn giữa HTTP 401, 403, 404 và 5xx theo chính sách tiết lộ thông tin cụ thể.
4. Chặn rò rỉ qua thông điệp, status, body, header, thời gian phản hồi và dữ liệu dẫn xuất.
5. Ghi log đủ để điều tra mà không trả thông tin nhạy cảm cho client.
6. Viết kiểm thử xác nhận mọi đường truy cập đều từ chối an toàn.

## 2. Vì sao “DENY” khác “ERROR”?

Một hệ thống phân quyền thường có ba kết quả logic:

| Kết quả | Ý nghĩa | Xử lý ở server |
| --- | --- | --- |
| `ALLOW` | Chính sách cho phép hành động với tài nguyên và ngữ cảnh hiện tại | Tiếp tục, chỉ tiết lộ trường dữ liệu được phép |
| `DENY` | Chính sách đã đánh giá thành công và không cho phép | Dừng hành động, trả phản hồi từ chối theo hợp đồng |
| `INDETERMINATE` / `ERROR` | Không thể đưa ra quyết định đáng tin cậy vì thiếu dữ kiện, timeout hoặc lỗi hệ thống | **Không thực hiện hành động**; trả lỗi dịch vụ phù hợp, giám sát và xử lý sự cố |

Quy tắc **deny by default** nghĩa là hệ thống chỉ cho phép khi có quyết định `ALLOW` rõ ràng. Nó không yêu cầu biến mọi lỗi hạ tầng thành HTTP 403. Nếu dịch vụ chính sách (PDP) mất kết nối, hành động vẫn phải bị chặn (**fail closed**), nhưng phía vận hành cần biết đó là sự cố hệ thống. API có thể trả HTTP 503 với nội dung chung, không tiết lộ chi tiết nội bộ.

Tương tự, **authentication** và **authorization** không phải một:

- Xác thực trả lời *“Ai đang gửi yêu cầu?”*.
- Phân quyền trả lời *“Chủ thể này có được thực hiện hành động đó trên tài nguyên đó trong ngữ cảnh hiện tại không?”*.
- Xử lý lỗi xác định *“Nên tiết lộ gì về kết quả kiểm tra trên kênh phản hồi này?”*.

Bấm nút “Đăng nhập” thành công, có token hợp lệ hoặc được phép nhìn thấy trang UI không làm phát sinh quyền đọc, sửa, xóa hay phê duyệt tài nguyên.

## 3. Nguyên tắc của phản hồi từ chối nhất quán

**Nhất quán** nghĩa là các trường hợp có cùng mức độ thông tin được phép tiết lộ phải có hợp đồng phản hồi giống nhau. Điều đó **không** có nghĩa mọi lỗi đều dùng một status duy nhất.

Một chính sách phản hồi tốt có các bất biến:

- **Chặn tại server:** middleware và handler phải thực hiện kiểm tra quyền. Việc ẩn nút hoặc sửa thông báo ở client chỉ cải thiện trải nghiệm, không phải biện pháp bảo mật.
- **Không lộ dữ liệu bị cấm:** response, header, link, preview, số đếm, thông tin lỗi và dữ liệu dẫn xuất không được chứa thông tin về tài nguyên mà người gọi chưa có quyền biết.
- **Phản hồi có cấu trúc thống nhất:** dùng mã lỗi ổn định, định dạng JSON dự đoán được, `requestId` để hỗ trợ điều tra; không trả stack trace hay biểu thức policy.
- **Ranh giới tiết lộ rõ ràng:** 403 dành cho trường hợp có thể nói người gọi thiếu quyền; 404 phù hợp khi chính sách yêu cầu che giấu sự tồn tại của đối tượng.
- **Không cấp quyền vì sự cố:** thiếu dữ kiện phân quyền, timeout PDP hoặc cache sai không được chuyển thành `ALLOW`.
- **Ghi nhận quyết định bên trong:** lý do từ chối chi tiết được lưu trong log/audit có phân quyền, thay vì gửi cho người dùng cuối.
- **Không thay đổi trạng thái khi bị từ chối:** một `DENY` trên hành động nhạy cảm không được ghi dữ liệu, phát sự kiện nghiệp vụ hay gọi dịch vụ ngoài để thực hiện hành động đó.

Một quyết định và một phản hồi có thể là hai đối tượng riêng:

~~~text
decision = authorize(subject, action, resource, context)

if decision == ALLOW:
    serve_authorized_result()
else:
    response = denialPresenter.map(decision, disclosurePolicy, requestContext)
    send(response)
~~~

`denialPresenter` phải nhận đủ thông tin để chọn phản hồi an toàn, nhưng không tự đưa ra quyết định quyền trái với policy.

## 4. Chọn mã HTTP: 401, 403, 404 và lỗi vận hành

| Tình huống | HTTP thường dùng | Nội dung có thể tiết lộ | Lưu ý |
| --- | --- | --- | --- |
| Chưa xác thực hoặc thông tin xác thực không hợp lệ | **401 Unauthorized** | Cần xác thực để truy cập API | Với HTTP authentication, phản hồi 401 nên kèm challenge `WWW-Authenticate` phù hợp |
| Đã xác thực, thiếu quyền cho hành động mà việc từ chối có thể công khai | **403 Forbidden** | Hành động không được phép | Không mô tả role/ACL bí mật nếu người gọi không có quyền biết |
| Tài nguyên không tồn tại hoặc phải che giấu sự tồn tại | **404 Not Found** | Không tìm thấy tài nguyên có thể truy cập | Đối tượng tồn tại nhưng người gọi không có quyền biết có thể được trả như “không tồn tại” |
| Request sai cú pháp hoặc ID sai định dạng | **400 Bad Request** | Tham số không hợp lệ | Chỉ trả lỗi cú pháp độc lập với sự tồn tại và quyền của đối tượng |
| Trạng thái nghiệp vụ không cho phép thao tác đã được cấp quyền | **409 Conflict** hoặc mã phù hợp | Trạng thái không phù hợp, nếu được phép biết trạng thái | Chỉ đánh giá/tiết lộ sau khi có quyền đối với tài nguyên |
| Dịch vụ ra quyết định quyền không sẵn sàng | **503 Service Unavailable** hoặc lỗi 5xx phù hợp | Dịch vụ tạm thời không xử lý được | Thực thi fail closed, không diễn giải là đã cấp quyền |
| Vượt hạn mức gọi API | **429 Too Many Requests** | Đã bị giới hạn tốc độ | Không dùng để thay thế `403` nếu thực chất là thiếu quyền |

**401 và 403 khác nhau về bản chất.** Một người có token hợp lệ nhưng không có quyền `document.delete` thường phải nhận 403, không phải 401. Việc trả 401 cho mọi lần bị từ chối có thể tạo vòng lặp đăng nhập và làm client xử lý sai.

**404 dùng để che giấu khi thích hợp.** Khi người dùng hỏi tài nguyên ID cụ thể nhưng không có quyền biết nó tồn tại, cùng một phản hồi 404 nên được dùng cho cả *ID không tồn tại* và *ID tồn tại nhưng không thể nhìn thấy*. Việc dùng 404 thay 403 cần là quyết định của policy tiết lộ, nhất quán trong toàn bộ API, không phải quy tắc tùy tiện của từng lập trình viên.

**403 vẫn hữu ích.** Nếu người dùng được phép nhìn thấy hợp đồng nhưng không được sửa, `PATCH /contracts/{id}` có thể trả 403 “Bạn không có quyền thực hiện thao tác này”, vì sự tồn tại của hợp đồng đã nằm trong phạm vi người dùng được biết. Không nên bắt client hiểu mọi từ chối là 404.

**Lỗi PDP không phải “không tìm thấy”.** Nếu policy service timeout, trả 404 có thể che giấu sự cố và khiến client lưu nhận định sai về đối tượng. Giữ phân biệt nội bộ giữa `DENY` và `ERROR`, đồng thời đảm bảo response 5xx không lộ tên dịch vụ, địa chỉ mạng hay cấu trúc policy.

## 5. Thiết kế hợp đồng lỗi thống nhất

Một lựa chọn phổ biến là JSON theo định dạng **Problem Details for HTTP APIs (RFC 9457)** với `Content-Type: application/problem+json`. Có thể dùng `type`, `title`, `status`, `detail`, `instance` và extension fields, nhưng các trường do ứng dụng thêm phải không chứa bí mật. Nếu API đã có hợp đồng lỗi khác, áp dụng cùng nguyên tắc mà không cần đổi toàn hệ thống chỉ để đổi định dạng.

Ví dụ response cho một thao tác đã xác thực nhưng không được phép:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 01JEXAMPLE6KMGW91HNX

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "Bạn không có quyền thực hiện thao tác này.",
  "code": "ACCESS_DENIED",
  "requestId": "01JEXAMPLE6KMGW91HNX"
}
~~~

`type` trong ví dụ là URL minh họa cho danh mục lỗi công khai của ứng dụng, không phải trang policy nội bộ. `requestId` phải là mã tương quan có kiểm soát, không chứa token hoặc thông tin cá nhân.

Với endpoint đọc đối tượng riêng tư, dùng **cùng một response 404** cho tài nguyên không tồn tại và tài nguyên tồn tại nhưng không được phép biết:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 01JEXAMPLE8MQQA110V0

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "Không tìm thấy tài nguyên có thể truy cập.",
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "01JEXAMPLE8MQQA110V0"
}
~~~

Các trường `status`, `title`, `detail`, `code` phải phản ánh cùng một trạng thái. Không trả status 404 với `code: "ACL_DENIED"` hoặc `detail: "Document 7002 belongs to tenant Beta"`. Không nhúng `resourceId` bí mật, ID tenant bị cấm, tên chủ sở hữu, số tiền hợp đồng, ACL hoặc rule ID vào response.

Có thể xây bảng mã công khai ổn định:

| `code` | Ý nghĩa cho client | HTTP |
| --- | --- | --- |
| `AUTHENTICATION_REQUIRED` | Cần phiên đăng nhập/xác thực hợp lệ | 401 |
| `ACCESS_DENIED` | Không được phép thực hiện hành động đã yêu cầu | 403 |
| `RESOURCE_NOT_FOUND` | Không tìm thấy tài nguyên có thể truy cập | 404 |
| `AUTHORIZATION_UNAVAILABLE` | Tạm thời không xử lý được yêu cầu | 503 |

Giữa các bản phát hành, client nên dựa vào status và `code` thay vì so khớp từng câu `detail` được dịch ra tiếng Việt. Tránh cho chi tiết stack trace, tên bảng, SQL, đường dẫn nội bộ hoặc policy expression lọt vào response khi có lỗi bất ngờ.

## 6. Chính sách ẩn sự tồn tại: áp dụng RBAC, ABAC, ACL và tenant

Phản hồi an toàn phải dựa trên một **quyết định phân quyền có đủ ngữ cảnh**:

~~~text
subject  = user.id, active_tenant, roles, groups, employment_status
action   = document.read | document.update | document.delete
resource = document.id, tenant_id, owner_id, classification, ACL
context  = verified_session, membership, policy_version, request_time
~~~

Ví dụ hệ thống có các tài liệu:

| Tài liệu | Thuộc tính | Quyền của An (thuộc Acme) |
| --- | --- | --- |
| `D1` | Tenant Acme, chia sẻ cho An | Được đọc |
| `D2` | Tenant Acme, sở hữu bởi Bình, tài liệu riêng | Không được đọc |
| `D3` | Tenant Beta, tài liệu nội bộ Beta | Không được đọc |
| `D4` | Tenant Acme, An được đọc nhưng role không cho sửa | Được đọc, không được sửa |

RBAC xác định `document.read` và `document.update` theo role; ABAC xét trạng thái membership, phân loại tài liệu hoặc thời gian; ACL xét quyền riêng trên `D1/D2`; tenant chặn vượt tổ chức. Không một điều kiện nào trong số này được tin từ claim do client tự ghi vào request.

Áp dụng chính sách phản hồi:

- `GET /documents/D2`: 404, cùng thông điệp như ID chưa từng tồn tại, vì An không được biết `D2`.
- `GET /documents/D3`: 404, tránh tiết lộ tài liệu của tenant Beta.
- `PATCH /documents/D4`: 403, nếu An đã có quyền đọc `D4` nhưng không có quyền sửa.
- `GET /documents/D1`: 200 với các trường An có quyền đọc.

Trong ứng dụng khác, chính sách có thể chọn 403 cho một tài nguyên tồn tại mà người dùng đã biết. Quan trọng là xây **ma trận công khai thông tin** theo từng loại tài nguyên và action, dùng nhất quán giữa endpoint, không quyết định chỉ theo dấu hiệu “tài liệu có tồn tại trong database không”.

Một cách biểu diễn policy:

~~~text
canSeeExistence(subject, resource, context)
canPerform(subject, action, resource, context)

if NOT canSeeExistence(...) then
    response = RESOURCE_NOT_FOUND (404)
else if NOT canPerform(...) then
    response = ACCESS_DENIED (403)
else
    response = ALLOW
~~~

Trong thực tế, có thể lọc truy vấn ngay theo tenant và visibility trước khi materialize đối tượng để tránh lộ dữ liệu. Cũng cần xét trường hợp người dùng không có quyền truy vấn cả bộ sưu tập: khi đó API có thể trả 403 ở mức collection mà không cần kiểm tra từng ID.

## 7. Đặt kiểm tra quyền trước khi xử lý và trả dữ liệu

Mọi đường gọi có thể tác động hoặc tiết lộ tài nguyên cần thực hiện kiểm tra quyền phía server. **PEP (Policy Enforcement Point)** là điểm chặn; **PDP (Policy Decision Point)** trả quyết định; **PIP (Policy Information Point)** cung cấp membership, ACL và thuộc tính đáng tin cậy.

~~~mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[Xác thực và lấy chủ thể]
    B --> C{Hợp lệ?}
    C -- Không --> R401[401: Cần xác thực]
    C -- Có --> D[Xác minh tenant và action]
    D --> E[Tra cứu tài nguyên trong phạm vi tenant]
    E --> F{Tài nguyên có thể thấy?}
    F -- Không --> R404[404: Không tìm thấy]
    F -- Có --> G[PDP kiểm tra quyền action]
    G --> H{Quyết định?}
    H -- ALLOW --> I[Xử lý nghiệp vụ và trả dữ liệu được phép]
    H -- DENY --> R403[403: Không được phép]
    H -- ERROR --> R503[503: Tạm thời không xử lý được]
~~~

Sơ đồ minh họa trường hợp quyền nhìn thấy sự tồn tại được kiểm tra riêng với quyền thực hiện action. Khi kiểm tra quyền nhìn thấy cũng phụ thuộc PDP, trường hợp PDP lỗi **phải đi đến nhánh lỗi an toàn**, không tự chuyển thành 404 vì thiếu dữ kiện.

Ví dụ pseudocode gần với cách triển khai trong HTTP API:

~~~ts
async function updateDocument(request: Request) {
  const subject = await requireAuthenticatedSubject(request);
  // Trả 401 nếu không có danh tính hợp lệ.

  const tenant = await requireActiveTenantMembership(
    subject, request.activeTenantId
  );
  // Tenant được đối chiếu ở server, không tin role/tenant tự khai từ body.

  const documentId = parseDocumentId(request.params.id);
  // ID sai cú pháp có thể trả 400; không truy vấn tồn tại trước khi kiểm tra tenant.

  const document = await documentRepo.findByIdAndTenant(documentId, tenant.id);
  if (!document) throw publicError("RESOURCE_NOT_FOUND");

  const readDecision = await policy.authorize({
    subject, action: "document.read", resource: document, tenant
  });
  if (readDecision.kind === "ERROR") {
    throw publicError("AUTHORIZATION_UNAVAILABLE");
  }
  if (readDecision.kind !== "ALLOW") {
    throw publicError("RESOURCE_NOT_FOUND"); // che sự tồn tại
  }

  const updateDecision = await policy.authorize({
    subject, action: "document.update", resource: document, tenant
  });
  if (updateDecision.kind === "ERROR") {
    throw publicError("AUTHORIZATION_UNAVAILABLE");
  }
  if (updateDecision.kind !== "ALLOW") {
    throw publicError("ACCESS_DENIED"); // đã được phép thấy tài liệu
  }

  // Chỉ sau các kiểm tra trên mới áp dụng thay đổi được phép.
  const result = await documentService.applyAuthorizedUpdate({
    subject, tenant, documentId, input: request.validatedBody
  });
  return pickReadableFields(result, subject);
}
~~~

Đây là mã mô tả hợp đồng; một triển khai thực tế phải thống nhất kiểu lỗi, transaction, chính sách theo từng trường và kiểm tra lại điều kiện tại thời điểm ghi nếu có thay đổi đồng thời. `requireActiveTenantMembership` không nên tiết lộ tenant bí mật qua thông điệp. Đường `documentService.applyAuthorizedUpdate` cũng phải bảo vệ các điểm gọi nội bộ khác, tránh trường hợp bypass handler để sửa trực tiếp.

### Tránh bẫy khi kiểm tra và xử lý ngoại lệ

Cách làm dễ sai:

~~~ts
try {
  const doc = await repo.get(id);
  await policy.requireRead(user, doc); // có thể DENY hoặc timeout
  return doc;
} catch (_error) {
  throw notFound(); // biến mọi lỗi thành 404
}
~~~

Khối `catch` trên biến lỗi database, lỗi PDP và bug lập trình thành “không tìm thấy”, khiến khó giám sát và có thể tạo hành vi không nhất quán. Chỉ ánh xạ **kết quả từ chối quyền đã xác định** sang lỗi công khai phù hợp. Lỗi bất ngờ cần đi qua bộ xử lý lỗi tập trung, ghi lại dấu vết nội bộ đã lọc dữ liệu nhạy cảm và trả phản hồi 5xx chung.

## 8. Centralized error handling và hợp đồng phản hồi

Đừng để mỗi controller tự tạo JSON lỗi khác nhau. Một **bộ xử lý lỗi tập trung** có thể chuẩn hóa HTTP status, `code`, `title`, `detail`, `requestId` và header an toàn.

~~~text
AuthenticationError         -> 401 AUTHENTICATION_REQUIRED
ExplicitAuthorizationDeny   -> 403 ACCESS_DENIED
ConcealedResourceDeny        -> 404 RESOURCE_NOT_FOUND
MissingVisibleResource      -> 404 RESOURCE_NOT_FOUND
AuthorizationDependencyError -> 503 AUTHORIZATION_UNAVAILABLE
UnexpectedException         -> 500 INTERNAL_ERROR
~~~

Bộ xử lý lỗi cần:

1. Chấp nhận loại lỗi nội bộ rõ ràng, không dựa vào chuỗi `error.message` để suy ra status.
2. Dùng bảng mã public và một schema duy nhất, không thêm trường “chỉ dành cho debug” vào response sản xuất.
3. Sinh `requestId` riêng, đủ để đối chiếu log; không đưa số định danh tài nguyên bị cấm vào ID.
4. Áp dụng `Cache-Control: no-store` cho phản hồi chứa thông tin phụ thuộc user hoặc tenant nếu không có mô hình cache an toàn hơn đã được thiết kế và kiểm chứng.
5. Định nghĩa riêng mapping lỗi xác thực cho cách client nhận token/cookie; với HTTP Bearer, trả challenge `WWW-Authenticate` theo hợp đồng đang dùng.
6. Đảm bảo middleware, route handler, upload, download, export và service cùng tuân thủ mapping.

Một lỗi sai thường thấy là API trả HTTP 200 nhưng body chứa `success: false` và `error: "forbidden"`. Khi đó proxy, cache và client có thể xem yêu cầu là thành công; việc thống kê lỗi cũng bị lệch. Nếu API đã chọn HTTP semantics, hãy trả đúng status HTTP.

Khi sử dụng GraphQL, gRPC hoặc WebSocket, phải có cơ chế tương đương: một lỗi quyền ổn định và không lộ object bí mật. Với GraphQL, đừng để `errors[].path` hoặc `extensions` tiết lộ tên/ID trường riêng tư, và không để dữ liệu bị cấm xuất hiện trong `data`. Với gRPC, phân biệt `UNAUTHENTICATED`, `PERMISSION_DENIED` và `NOT_FOUND` theo policy. Với WebSocket, kiểm tra quyền khi subscribe và tại các thời điểm quyền có thể thay đổi, không chỉ ở handshake.

## 9. Những kênh rò rỉ dù body lỗi đã giống nhau

Chuẩn hóa `message` là cần thiết nhưng chưa đủ. Một kẻ tấn công có thể so sánh các phản hồi theo nhiều chiều:

| Kênh | Ví dụ vấn đề | Biện pháp |
| --- | --- | --- |
| HTTP status | 404 cho ID không tồn tại, 403 cho ID thuộc tenant khác | Dùng chung 404 khi chính sách yêu cầu che giấu sự tồn tại |
| Body JSON | Trường `ownerName` hoặc `resourceType` xuất hiện chỉ khi tài nguyên tồn tại | Dùng cùng schema và mức chi tiết cho các tình huống tương đương |
| Header | `ETag`, `Last-Modified`, `Content-Disposition` tiết lộ metadata của tệp cấm | Chỉ trả header phụ thuộc tài nguyên sau khi được cấp quyền |
| Redirect và đường dẫn | Chuyển sang `/tenant/beta/login` hoặc URL có ID nội bộ | Dùng đường lỗi chung phù hợp, không tiết lộ tenant hoặc đối tượng |
| Response time | “Không tồn tại” trả ngay; “không được phép” tra ACL phức tạp | Tránh luồng có khác biệt lớn dễ khai thác; đo và đánh giá theo rủi ro |
| Tổng số, facet, gợi ý | Tìm kiếm trả `total: 1` dù kết quả cấm đọc | Tính tất cả dữ liệu dẫn xuất trong phạm vi quyền |
| Cache | Response từ admin được trả cho viewer theo cùng URL | Phân tách theo danh tính, tenant, quyền hoặc vô hiệu cache thích hợp |
| URL tải tệp | Dù API trả 403, URL CDN tĩnh vẫn truy cập được | Thực thi quyền tại đường tải hoặc dùng cơ chế cấp URL có phạm vi/thời hạn |
| Thông báo UI | Hiển thị “Hồ sơ của trưởng phòng chưa chia sẻ” | Dùng thông báo thân thiện nhưng không tiết lộ chi tiết ACL |

**Thời gian phản hồi** là một tín hiệu thống kê, không thể bảo đảm hai code path có cùng thời gian tuyệt đối. Hãy ưu tiên kiểm tra quyền trước khi tải nội dung lớn, giảm chênh lệch lớn giữa “missing” và “concealed”, hạn chế rate và theo dõi các phép thử enumeration. Việc thêm `sleep` ngẫu nhiên không thay thế thiết kế nhất quán.

Các API có danh sách, search, count, facet hoặc autocomplete cần áp dụng **security trimming** trước khi tính số lượng, xếp hạng và phân trang. Khi user không có quyền biết một tài liệu, sự xuất hiện của nó không được làm thay đổi metadata hiển thị theo cách tiết lộ sự tồn tại.

## 10. Phản hồi lỗi và giới hạn tenant trong hệ thống nhiều tổ chức

Tenant là ranh giới bảo mật cốt lõi. Một endpoint nhận `tenantId` từ client không được mặc nhiên tin rằng người gọi có quyền trên tenant đó.

Luồng tham khảo:

~~~text
1. Xác thực user.
2. Xác minh membership hiện hành trong tenant đã chọn.
3. Xác minh action có được phép trên collection hoặc tài nguyên.
4. Truy vấn tài nguyên trong phạm vi tenant đã xác minh.
5. Áp chính sách quyền theo tài nguyên, nhóm, chủ sở hữu, classification.
6. Ánh xạ DENY theo chính sách che giấu sang 403 hoặc 404.
7. Chỉ trả dữ liệu được phép; log lý do chi tiết ở phía server.
~~~

Ví dụ, khi An ở tenant Acme gửi ID hợp đồng thuộc Beta, server không nên trả `"tenant Beta exists but you are not a member"`. Với hợp đồng phải che giấu, hãy trả 404 chung như ID không tồn tại. Nếu người dùng chưa được xác thực, có thể trả 401 trước khi tiết lộ bất kỳ thông tin về hợp đồng nào.

Đừng dùng response từ chối để xác nhận ai là thành viên tenant, tên tenant, nhóm dự án hay hồ sơ phân loại dữ liệu. Việc có cần che giấu **sự tồn tại của tenant** hay không cũng phải được quy định theo loại endpoint: trang quản lý tenant dành cho quản trị viên có thể được phép hiển thị một số thông tin mà API tài liệu thông thường không được phép.

## 11. Deny response cho thao tác nguy cơ cao

Một lần từ chối ở API đọc thường chỉ cần ngăn tiết lộ. Một lần từ chối khi **chuyển tiền, cấp quyền admin, export dữ liệu hoặc xóa tài nguyên** còn phải ngăn mọi side effect.

Ví dụ request `POST /payments/approve` bị từ chối vì người tạo đang tự phê duyệt. Server phải bảo đảm không có approval record hợp lệ, không phát sự kiện `PaymentApproved` và không gửi lệnh thanh toán. Log có thể ghi nhận sự kiện bị từ chối, nhưng đó không phải side effect nghiệp vụ.

Các điểm cần lưu ý:

- Kiểm tra `payment.approve` hoặc `role.grant` trên đúng resource và tenant, không chỉ kiểm tra user đã đăng nhập.
- Kiểm tra các ràng buộc ABAC như hạn mức, trạng thái tài khoản, phân tách nhiệm vụ và thời điểm phê duyệt.
- Nếu workflow yêu cầu step-up authentication, phản hồi về nhu cầu xác thực tăng cường chỉ được đưa ra khi thông tin này được phép tiết lộ cho người gọi. Hoàn tất step-up không tự động đổi `DENY` thành `ALLOW`.
- Với hành động nguy cơ cao, kiểm tra lại quyền ở thời điểm thực thi/commit để tránh dùng quyết định đã hết hiệu lực.
- Khi gặp `INDETERMINATE`, dừng thao tác và trả lỗi phù hợp; không bỏ qua ràng buộc vì “dịch vụ policy đang chậm”.
- Gắn audit event với request/transaction ID, code quyết định nội bộ, policy version và kết quả thực thi.

Một người dùng có thể nhận thông báo công khai “Không thể thực hiện thao tác này” trong khi log nội bộ có `reason_code: "MAKER_CHECKER_VIOLATION"`. Cách tách hai kênh này bảo vệ chi tiết chính sách và vẫn hỗ trợ điều tra.

## 12. Logging và audit: chi tiết nội bộ, phản hồi tối thiểu

Phản hồi công khai ít chi tiết không có nghĩa thiếu khả năng điều tra. Hệ thống cần hai kênh:

**Kênh client:** status, mã lỗi public, thông điệp tổng quát, request ID.

**Kênh server:** định danh chủ thể, tenant, action, loại resource, ID được bảo vệ, kết quả PDP, lý do deny nội bộ, policy version, timestamp, correlation ID và nguồn lỗi. Chỉ hệ thống/nhân sự được phân quyền mới truy cập dữ liệu này.

Ví dụ log nội bộ cho thao tác sửa tài liệu:

~~~json
{
  "event": "authorization_decision",
  "requestId": "01JEXAMPLE6KMGW91HNX",
  "subjectId": "user-17",
  "tenantId": "tenant-acme",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "document-7004",
  "decision": "DENY",
  "reasonCode": "ROLE_MISSING_PERMISSION",
  "policyVersion": "2026-11-v2"
}
~~~

Response client từ cùng sự kiện có thể chỉ là `403 ACCESS_DENIED`. Không đưa `reasonCode` nội bộ vào public JSON nếu nó có thể giúp người tấn công xác định cách vượt chính sách.

Audit cần bảo đảm:

- Không ghi plaintext token, mật khẩu, OTP, session cookie, dữ liệu thẻ, payload nhạy cảm hoặc stack trace vào log truy cập rộng rãi.
- Kiểm soát quyền đọc/sửa log và quy định thời gian lưu.
- Dùng mã reason ổn định cho vận hành; `403` có thể do nhiều rule khác nhau.
- Đếm tỷ lệ từ chối, lỗi PDP và nhiều lần thử ID tuần tự để phát hiện dò tài nguyên, nhưng tránh kết luận mọi 403 là tấn công.
- Không đưa ID tài nguyên của tenant khác vào telemetry/phản hồi mà người dùng cuối hoặc người không được phân quyền có thể xem.

## 13. Cache, phiên đăng nhập và thay đổi quyền

Một response nhất quán có thể trở nên sai nếu cache phục vụ dữ liệu được tạo cho chủ thể khác. Ví dụ, admin xem hợp đồng trước; CDN cache `200` theo URL; viewer truy cập cùng URL và nhận tài liệu dù policy viewer phải `404`. Đây là **lỗi phân quyền ở tầng cache**, không giải quyết bằng cách chỉ thống nhất thông điệp.

Với API phụ thuộc quyền, phải cân nhắc `Cache-Control: no-store` hoặc một chiến lược cache bảo đảm tách biệt theo chủ thể, tenant, role, ACL và phiên bản policy. Header `Vary: Authorization` có thể bổ trợ trong một số tình huống nhưng không phải lời giải duy nhất cho cookie, tenant context hoặc invalidation.

Khi membership, role hay ACL thay đổi:

- Quyền đã cache có thể hết hiệu lực; định nghĩa thời hạn và cơ chế invalidation rõ ràng.
- Hệ thống phải quyết định cách xử lý request đang chạy khi quyền bị thu hồi.
- Với các hành động có side effect, kiểm tra quyền lại tại thời điểm commit theo yêu cầu nhất quán.
- Không trả `200` vì không gọi được PDP rồi tính “sẽ kiểm tra sau”.
- Không biến lỗi do cache mất dữ liệu thành thông báo tiết lộ “document exists but permissions expired”.

Khi session hết hạn, xử lý như vấn đề xác thực (thường 401), không tự động tiết lộ những tài nguyên mà session trước từng có quyền.

## 14. Kiểm thử hợp đồng và tấn công enumeration

Tạo fixture gồm hai tenant Acme/Beta, hai người cùng Acme (An/Bình), một tài liệu An được xem nhưng không sửa, một tài liệu riêng của Bình, một tài liệu thuộc Beta và một ID chưa từng tồn tại.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Không có phiên xác thực gọi API bảo vệ | 401 với schema và challenge phù hợp; không trả metadata tài nguyên |
| Token hết hạn hoặc không hợp lệ | Xử lý thống nhất với lỗi xác thực; không tiết lộ trạng thái tài nguyên |
| An gọi GET với ID không tồn tại | 404 chung |
| An gọi GET với ID thuộc Beta | 404 có status, mã lỗi và thông điệp công khai tương đương ID không tồn tại |
| An gọi GET tài liệu riêng của Bình | 404 theo policy che giấu đối tượng |
| An có `document.read` nhưng thiếu `document.update` | PATCH trả 403, không thay đổi dữ liệu |
| An thay `tenant_id`, `user_id` hoặc role trong JSON body | Không vượt ranh giới tenant; dữ kiện từ client không cấp quyền |
| Tài khoản bị vô hiệu hóa hoặc grant bị thu hồi | Quyết định mới từ chối; không phục vụ response 200 cũ từ cache |
| PDP timeout | Không thực thi hành động; trả 5xx chung phù hợp, ghi log sự cố |
| GET/HEAD trên tài nguyên bị che giấu | Không lộ ETag, tên file, content length tài liệu hoặc metadata |
| Search, count, facet, autocomplete | Chỉ phản ánh tập tài nguyên được phép |
| API export/download hoặc URL tệp | Chặn truy cập nếu thiếu quyền; không để đường phụ lộ dữ liệu |
| Hai request đồng thời, quyền bị thu hồi | Kiểm soát tính nhất quán theo chính sách, không vượt quyền lúc ghi |
| Gửi ID tuần tự hàng loạt | Không phân biệt dễ dàng object tồn tại/cấm qua response; giám sát hành vi dò |

Đối chiếu response **theo tập trường được phép so sánh**. `requestId` và timestamp có thể khác nhau vì mỗi request là riêng biệt; chúng không phải dấu hiệu tiết lộ đối tượng nếu được sinh độc lập. Trong phép thử 404 che giấu, có thể khẳng định:

~~~text
missing = GET /documents/non-existing-id by user-An
hidden  = GET /documents/other-tenant-id by user-An

assert missing.status == 404
assert hidden.status == 404
assert missing.body.code == hidden.body.code
assert missing.body.title == hidden.body.title
assert missing.body.detail == hidden.body.detail
assert samePublicSchema(missing.body, hidden.body)
assert noForbiddenResourceMetadata(hidden)
assert noForbiddenResourceHeaders(hidden)
~~~

Ngoài unit test cho mapper, hãy dùng **integration test** gọi API thật bằng nhiều user và tenant. Test đơn vị đơn thuần không phát hiện middleware đặt sai thứ tự, route bỏ qua kiểm tra quyền, CDN cache sai hay một endpoint download dùng handler khác.

Đánh giá thêm hành vi khi tải đồng thời, tốc độ phản hồi cho “missing” và “hidden”, số đếm trong kết quả tìm kiếm và chính sách log. Không cần chứng minh response có thời gian chính xác như nhau; cần phát hiện chênh lệch mang tính hệ thống có thể khai thác để phân biệt tài nguyên bí mật.

## 15. Bài tập thực hành: xây hợp đồng từ chối cho API tài liệu

Cho API `GET /documents/{id}` và `PATCH /documents/{id}` với các điều kiện:

- Mỗi tài liệu thuộc một tenant, có owner, ACL đọc/sửa và mức phân loại.
- Người dùng có một hoặc nhiều role (RBAC), tenant membership và clearance (ABAC).
- Người dùng có thể có grant đọc/sửa cấp đối tượng (ACL).
- API phải che giấu sự tồn tại của tài liệu mà người dùng không có quyền đọc.
- Người dùng được đọc nhưng không được sửa sẽ nhận 403 khi gọi PATCH.

**Yêu cầu thực hành:**

1. Viết hàm `authorize(subject, action, resource, context)` quyết định đọc và sửa dựa trên role, clearance, ACL và tenant.
2. Viết hàm `toPublicError(decision, visibilityPolicy)` ánh xạ từ chối sang 403/404 mà không lộ reason nội bộ.
3. Thiết kế một schema lỗi JSON thống nhất, có `code` và `requestId`.
4. Bảo đảm API không sửa dữ liệu nếu quyền bị từ chối; định nghĩa cách xử lý lỗi PDP.
5. Viết kiểm thử cho ID không tồn tại, ID thuộc tenant khác, tài liệu riêng, có quyền đọc nhưng không có quyền sửa, grant bị thu hồi và cache cũ.
6. Thêm log/audit nội bộ đủ để đối chiếu mỗi response từ chối với policy version và reason code, không ghi bí mật.

**Checklist trước khi phát hành:**

- API có phân biệt xác thực, phân quyền, che giấu sự tồn tại và sự cố PDP không?
- Quy tắc 403/404 có được ghi thành policy theo tài nguyên/action không?
- Các đường gọi API, download, export, GraphQL/gRPC và search có dùng cùng chính sách không?
- Các response tương đương có cùng status, code, body, header an toàn và quy tắc cache không?
- Có trường nào trong response, redirect, metadata hay log công khai làm lộ tài nguyên bị cấm không?
- Hành động nhạy cảm bị từ chối có chắc chắn không phát sinh side effect nghiệp vụ không?
- Có kiểm thử nhiều chủ thể, tenant, role, ACL, quyền bị thu hồi và lỗi hạ tầng không?

**Ghi nhớ:** `DENY` phải chặn truy cập thật sự, còn **consistent deny response** quyết định thông tin nào được phép xuất hiện trong câu trả lời. Chính sách thống nhất giữa server, API và các kênh dữ liệu sẽ giúp client xử lý lỗi rõ ràng, hỗ trợ kiểm toán và ngăn kẻ tấn công suy ra tài nguyên bí mật qua chính hành vi từ chối truy cập.
