# Trả response — Hoàn tất vòng đời request sau quyết định phân quyền

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một request được xử lý bằng cách xác thực **subject**, xác định **action**, tải **resource** và **context** đáng tin, đánh giá chính sách phân quyền (RBAC, ABAC, quyền theo đối tượng hoặc tenant), rồi thực thi ở server. **Trả response** là bước cuối cùng: biến quyết định và kết quả thực thi thành dữ liệu, mã trạng thái và header mà client được phép nhận.

Bước này tưởng như chỉ là gọi `reply.send(...)`, nhưng có thể phá hỏng toàn bộ hệ thống phân quyền nếu trả dư trường dữ liệu, tiết lộ ID tài nguyên không được xem, dùng sai response cache, bắt đầu stream trước khi kiểm tra ACL hoặc báo thành công khi giao dịch thực tế đã rollback.

**Mục tiêu bài học:** thiết kế và kiểm thử response sao cho **phản ánh đúng kết quả xử lý**, **chỉ tiết lộ dữ liệu mà caller được quyền biết**, **không tạo thêm quyền**, và **có thể quan sát/kiểm toán** mà không làm lộ thông tin bảo mật.

## 1. Response nằm ở đâu trong request lifecycle?

Luồng khái quát:

```mermaid
flowchart TD
    A[HTTP request] --> B[Xác thực và dựng principal]
    B -->|Không hợp lệ| C[401 / phản hồi xác thực an toàn]
    B --> D[Parse input, xác định action]
    D --> E[Tải resource và context từ nguồn server]
    E --> F[PDP đánh giá policy]
    F -->|Deny / NotApplicable| G[PEP chặn, chuẩn hóa lỗi]
    F -->|Indeterminate / dependency lỗi| H[Không thực thi, lỗi an toàn]
    F -->|Permit| I[PEP kiểm tra obligations và thực thi]
    I --> J{Kết quả nghiệp vụ}
    J -->|Commit / dữ liệu hợp lệ| K[Projection, status và headers]
    J -->|Conflict / rollback / lỗi| L[Không báo thành công giả]
    K --> M[Response cho client]
    G --> M
    H --> M
    L --> M
    C --> M
```

Ở đây:

- **PEP (Policy Enforcement Point)** là nơi thực thi quyết định trong API/service; không được để client bỏ qua kiểm tra bằng cách gọi endpoint trực tiếp.
- **PDP (Policy Decision Point)** trả quyết định dựa trên chính sách, có thể là `Permit`, `Deny`, `NotApplicable` hoặc `Indeterminate`.
- **PIP (Policy Information Point)** cung cấp role/membership, ACL, owner, phân loại, tenant và những thuộc tính ngữ cảnh từ nguồn đáng tin.
- **PAP (Policy Administration Point)** quản lý chính sách và phiên bản; thay đổi policy có thể ảnh hưởng response của cùng một request ở thời điểm khác.

**Điều kiện bất biến:** chỉ khi có quyền hợp lệ và mọi ràng buộc bắt buộc đã được đáp ứng mới được trả dữ liệu được bảo vệ hoặc cho action xảy ra. Response không phải nơi “sửa” một quyết định `Deny` thành `Permit`.

### Phân biệt ba kết quả

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quyết định phân quyền** | Chủ thể **có được phép** thực hiện action? | PDP trả `Permit` cho `document:update` |
| **Kết quả thực thi** | Thao tác **đã diễn ra** và commit chưa? | DB cập nhật thành công version 8 → 9, hoặc rollback |
| **Response** | Client **được biết điều gì** về kết quả? | `200` với DTO được phép; `409` khi version không còn phù hợp |

`Permit` không phải là bảo đảm `200 OK`. Một người được phép duyệt hóa đơn vẫn có thể gặp `409 Conflict` khi hóa đơn đã được duyệt bởi người khác. Ngược lại, trả `200` không thể được coi là bằng chứng rằng chính sách đã được đánh giá đúng.

## 2. Nguyên tắc thiết kế response có phân quyền

1. **Authorization trước data egress:** không gửi bất kỳ byte nội dung nhạy cảm hoặc metadata trái quyền nào trước khi có quyết định hợp lệ.
2. **Chỉ tiết lộ dữ liệu được phép:** kể cả với `Permit`, phải giới hạn thuộc tính, quan hệ và phạm vi danh sách ở mức mà actor được xem.
3. **Đúng ý nghĩa giao thức:** mã HTTP, body, header, thời điểm trả phản ánh đúng trạng thái nghiệp vụ.
4. **Deny by default và fail closed:** không có `Permit` đáng tin, lỗi PDP/PIP hay thông tin tenant không rõ thì không tiếp tục thao tác bảo vệ.
5. **Không có side effect trái quyền:** các thao tác ghi, phát event, tạo grant và gửi thông báo chỉ chạy sau kiểm tra thích hợp.
6. **Phản hồi tối thiểu:** không lộ chính sách nội bộ, role nhạy cảm, stack trace, token, tenant/owner hoặc ID tài nguyên mà caller không được biết.
7. **Khả năng kiểm toán:** ghi nhận decision và outcome phía server, nhưng không dùng audit log công khai thay cho response đã được lọc.

Ví dụ: user được xem **tiêu đề** tài liệu nhưng không được xem **nội dung** hoặc **danh sách người được chia sẻ**. Nếu API trả nguyên đối tượng ORM chứa `content` và `shares[]` chỉ vì đã được `document:read-metadata`, response đó vẫn vi phạm phân quyền.

## 3. Ánh xạ quyết định thành mã và hành vi HTTP

Không có một mã duy nhất cho mọi trường hợp; bảng sau là gợi ý phải được chốt thành **API contract** phù hợp với mô hình đe dọa:

| Trạng thái | Mã HTTP thường dùng | Bảo đảm tại server |
| --- | --- | --- |
| Chưa xác thực hoặc credentials không hợp lệ | **401 Unauthorized** | Không tiết lộ resource; cơ chế HTTP auth cần `WWW-Authenticate` phù hợp |
| Xác thực hợp lệ nhưng không đủ quyền cho action | **403 Forbidden** | Không thực thi; không trả chi tiết ACL/role nhạy cảm |
| Resource không tồn tại hoặc cần che giấu sự tồn tại | **404 Not Found** | Không để response phân biệt ID không tồn tại với ID không được phép biết |
| Payload không hợp lệ và có thể tiết lộ lỗi an toàn | **400 Bad Request**, đôi khi **422** theo contract | Không phản hồi thông tin đối tượng chưa được cấp quyền |
| Actor được phép nhưng trạng thái nghiệp vụ không còn phù hợp | **409 Conflict** hoặc **412 Precondition Failed** | Không báo đã commit; không lộ trạng thái nếu caller không được phép biết |
| Chính sách/thuộc tính bắt buộc không thể tải | **503 Service Unavailable** hoặc lỗi an toàn phù hợp | Không dùng một `Permit` cũ không chứng minh được hiệu lực |
| Truy cập quá tần suất | **429 Too Many Requests** | Rate limit không thay thế phân quyền |

Các giá trị `NotApplicable` và `Indeterminate` của PDP không được coi là `Permit`. Chúng có thể được ánh xạ thành lỗi khác nhau để phục vụ vận hành, nhưng đều **không cấp quyền** tại PEP.

### 401 không đồng nghĩa 403

**Authentication** trả lời “ai đang gọi?”. **Authorization** trả lời “người đó được làm gì trên đối tượng nào?”. Một JWT có chữ ký hợp lệ chỉ là căn cứ để dựng principal; nó không cấp quyền đọc mọi tài liệu. Đối với API Bearer, phản hồi `401` có thể có header:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Cache-Control: no-store
Content-Type: application/json

{"error":{"code":"UNAUTHENTICATED","message":"Cần xác thực."}}
```

Thông tin challenge phải đúng scheme và giao thức được sử dụng. Không đưa access token, secret, cấu hình chữ ký hay danh sách khóa vào body lỗi.

### 403 hay 404 khi có tài nguyên nhưng caller không có quyền?

Ví dụ:

```text
GET /documents/doc_17   → tồn tại trong tenant A, caller ở tenant B
GET /documents/doc_99   → không tồn tại
```

Nếu sự tồn tại của `doc_17` cũng là thông tin riêng tư, có thể trả **404 và cùng body trung tính** ở cả hai trường hợp. Nếu caller đã có quyền biết tài nguyên tồn tại nhưng không được thực hiện hành động, **403** thường giúp client hiểu lỗi hơn.

Chỉ đổi mã `403` thành `404` chưa đủ để chống **enumeration**: kích thước body, header, cache, `ETag`, thời gian phản hồi và log hiển thị ra client cũng có thể để lộ khác biệt. Cần giới hạn việc dò ID, đánh giá mô hình đe dọa và kiểm thử nhất quán.

## 4. Trả response thành công: chọn status dựa trên outcome

Một `Permit` chỉ cho phép hệ thống **tiến hành** nghiệp vụ; response thành công phải theo **kết quả thật**:

| Loại action | Response thường gặp | Điều kiện và giới hạn |
| --- | --- | --- |
| Đọc một resource | **200 OK** + DTO được phép | Kiểm tra quyền trên resource thật trước khi trả |
| Tạo resource đã commit | **201 Created** | Chỉ trả `Location` và thông tin resource mà caller được phép biết |
| Chấp nhận tác vụ bất đồng bộ | **202 Accepted** | Chỉ xác nhận đã nhận/ghi bền yêu cầu theo contract; chưa có nghĩa job đã hoàn tất |
| Cập nhật thành công, có body | **200 OK** | Body phản ánh trạng thái sau cập nhật đã được phép đọc |
| Cập nhật/xóa thành công, không body | **204 No Content** | Không gửi nội dung response; kiểm tra version và commit trước khi trả |
| Trả dữ liệu từng phần theo HTTP Range | **206 Partial Content** | Phân quyền toàn bộ đối tượng hoặc phạm vi được yêu cầu trước khi phát byte |
| Conditional GET với ETag phù hợp | **304 Not Modified** | Phải vẫn kiểm tra authz và quyền tiết lộ validator/metadata; không dùng 304 để bypass |

Các ví dụ là **mẫu hợp đồng**, không phải quy định mọi API đều dùng cùng mã. Đặc biệt, `202` không chứng minh quyền sẽ vẫn hợp lệ khi job thực sự chạy sau đó. Nếu cần kiểm tra quyền tại thời điểm thực thi, worker phải đánh giá lại bằng nguồn tin cậy.

### 201 và `Location` cũng có thể làm lộ thông tin

Sau `POST /documents`, một response `201 Created` có thể kèm:

```http
HTTP/1.1 201 Created
Location: /documents/doc_new_21
Cache-Control: no-store
Content-Type: application/json

{"data":{"id":"doc_new_21","title":"Kế hoạch nhóm"}}
```

Chỉ phát `Location` khi tài nguyên thật đã được tạo và caller được phép nhận định danh đó. Không dùng URL chứa token bí mật hoặc ID của resource thuộc tenant khác. Nếu hành động được phép **tạo nhưng không được đọc** tài nguyên vừa tạo, không mặc định trả nội dung chi tiết trong body.

### 204, 304 và việc trả body

`204 No Content` không có response body. `304 Not Modified` cũng không mang representation body; nhưng khi phân quyền đã thay đổi thì API **không được** trả 304 chỉ vì ETag cũ khớp. Kiểm tra điều kiện truy cập, rồi mới đánh giá conditional request trong phạm vi tài nguyên mà caller được phép biết.

Khi `If-Match` hoặc optimistic locking không thỏa ở thao tác ghi, một `412 Precondition Failed` có thể chính xác hơn `409` tùy điều kiện giao thức. Không báo `204` trước khi transaction commit; rollback cần phản hồi lỗi/chuyển trạng thái phù hợp.

## 5. Được xem resource không có nghĩa được xem mọi field

Phân quyền cấp đối tượng và phân quyền cấp trường/thuộc tính là hai lớp có thể cùng tồn tại:

```json
{
  "id": "doc_17",
  "tenantId": "org_a",
  "title": "Báo cáo nội bộ",
  "body": "Nội dung riêng tư",
  "ownerEmail": "owner@example.com",
  "securityLabels": ["restricted"],
  "shares": ["usr_a", "usr_b"],
  "internalReviewNotes": "Không công bố"
}
```

Một actor có quyền `document:read-summary` có thể chỉ được nhận `id` và `title`; actor có `document:read-content` mới được xem `body`. Quyền xem `shares` hay `securityLabels` cần được quy định riêng khi nhạy cảm.

### Quy tắc xuất dữ liệu (response projection)

1. **Dùng DTO/serializer allowlist** cho từng loại response, không gửi thẳng ORM entity hoặc object từ database.
2. **Đánh giá field-level policy** khi các trường có phạm vi bảo vệ khác nhau; đừng chỉ ẩn trường bằng UI.
3. **Giảm dữ liệu từ nguồn truy vấn** khi có thể: chọn cột/cạnh cần thiết thay vì tải rồi vô tình serialize tất cả.
4. **Không làm lộ quan hệ** qua trường như `ownerEmail`, `shares`, `groupMembers` hoặc `tenantConfig` chỉ vì đã cho đọc tiêu đề.
5. **Bảo vệ metadata phản hồi**: tổng số bản ghi, phân trang, thứ tự, thống kê, facet, lỗi validation và header đều có thể tiết lộ tập dữ liệu.

Ví dụ TypeScript:

```ts
type Document = {
  id: string;
  title: string;
  body: string;
  ownerEmail: string;
  tenantId: string;
  shares: string[];
};

type SummaryDto = Readonly<{ id: string; title: string }>;
type ContentDto = Readonly<{ id: string; title: string; body: string }>;

function toSummaryDto(doc: Document): SummaryDto {
  return { id: doc.id, title: doc.title };
}

function toContentDto(doc: Document): ContentDto {
  return { id: doc.id, title: doc.title, body: doc.body };
}

// KHÔNG nên dùng: return reply.send(doc);
// Phải kiểm tra quyền đọc "summary" hoặc "content" trước khi gọi DTO phù hợp.
```

Đoạn này **chỉ minh họa cách tạo response**, không chứng minh đã có quyền đọc field. PEP/PDP cần phân biệt action `document:read-summary` và `document:read-content` (hoặc nghĩa vụ `redact` tương đương) trước khi áp dụng projection.

### Danh sách, tìm kiếm và phân trang

Với `GET /documents`, hệ thống phải lọc **tập resource actor được phép biết** trước khi tính `total`, facet, số trang, gợi ý tìm kiếm hoặc xuất dữ liệu. Nếu query trả 1.000 bản ghi mọi tenant rồi chỉ loại các item khỏi `items[]` nhưng vẫn gửi `total: 1000`, caller có thể suy ra thông tin ngoài phạm vi.

Kiểm tra cấp tập và cấp từng item cần tương thích: quyền `document:list` không tự đồng nghĩa được đọc nội dung của mọi tài liệu. Khi truy vấn hỗ trợ pagination, sorting hoặc aggregation, phải xác định các toán tử này chạy trên tập đã được giới hạn truy cập hoặc có cơ chế bảo vệ tương đương.

## 6. Header và cache là một phần của boundary phân quyền

Response body đã đúng chưa đủ. HTTP header và proxy/CDN cũng là bề mặt xuất dữ liệu:

| Thành phần | Rủi ro | Cách tiếp cận |
| --- | --- | --- |
| `Cache-Control` | Proxy lưu representation riêng tư và đưa cho user khác | Với dữ liệu nhạy cảm, `no-store`; nếu cache cá nhân, thiết kế `private` và key đủ phạm vi |
| `ETag` / `Last-Modified` | Dò resource/version hoặc dùng `304` để bỏ qua authz | Chỉ phát và đánh giá validator sau khi xác minh quyền tương ứng |
| `Location` | Lộ ID hoặc đường dẫn resource/tenant không được phép biết | Chỉ dùng cho resource được tạo/biết theo policy |
| `Content-Disposition` | Tên file tải xuống có thể chứa metadata nhạy cảm hoặc ký tự điều khiển | Sanitize tên file; cân nhắc mức độ tiết lộ và encoding chuẩn |
| `Vary` | Cache key không phân biệt response theo principal/context | Cấu hình cache đúng với danh tính, tenant, authorization context; `Vary` đơn lẻ không thay thế phân quyền |
| `Access-Control-Allow-Origin` | Trình duyệt cho origin khác đọc response theo CORS | Chỉ cho origin phù hợp; CORS **không** phải cơ chế authorization ở server |
| `Set-Cookie` | Session bị lộ hoặc sử dụng không an toàn | Dùng `Secure`, `HttpOnly`, `SameSite` phù hợp và giới hạn phạm vi |
| Security headers | HTML/file có thể bị nhúng hoặc diễn giải không mong muốn | Áp dụng `Content-Type`, `X-Content-Type-Options: nosniff`, CSP khi phù hợp |

Một response cho tài liệu nội bộ có thể đặt:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff

{"data":{"id":"doc_17","title":"Tài liệu nhóm"}}
```

Đây là cấu hình minh họa. `no-store` không xóa được bản sao dữ liệu đã tải, không bảo vệ được screenshot và không loại bỏ nhu cầu kiểm soát mọi tầng cache ứng dụng. Nếu dùng CDN hoặc response cache dùng chung, phải đặc biệt cẩn thận với URL có ID resource, bearer links và sự khác nhau giữa quyền của các tenant.

### CORS, CSRF và client-side routing

**CORS** quản lý trình duyệt có thể đọc response xuyên origin trong những tình huống nhất định; nó **không xác minh** rằng user có `document:read`. Một request từ script hoặc công cụ HTTP vẫn có thể được gửi tới API. Với xác thực dựa trên cookie, các action ghi cần cơ chế chống **CSRF** phù hợp; một response CORS đúng không làm cho endpoint sửa dữ liệu an toàn nếu bỏ qua CSRF hoặc phân quyền.

## 7. Streaming, file download, HTTP Range và presigned URL

Streaming là nơi lỗi thứ tự xử lý dễ dẫn tới rò rỉ: server có thể gửi header và byte đầu tiên trước khi nhận kết quả PDP.

### Trình tự an toàn cho tải file

```text
1. Xác thực actor; kiểm tra ID, tenant và trạng thái tài nguyên thật
2. Xác minh quyền document:download / file:read trên đối tượng
3. Kiểm tra nghĩa vụ (redaction, watermark, giới hạn tải...) nếu policy yêu cầu
4. Xác nhận metadata, range, content type và loại phản hồi được phép
5. Chỉ sau đó thiết lập stream và gửi byte dữ liệu
6. Theo dõi outcome/cancellation theo chính sách audit
```

Đối với `Range` và `206 Partial Content`, kiểm tra quyền **không thể bị bỏ qua** khi client yêu cầu một đoạn nhỏ. Nếu API cho xem bản preview nhưng không cho tải toàn bộ, chính sách phải ràng buộc riêng action/phạm vi preview và endpoint tải file. `HEAD` hoặc `If-None-Match` cũng có thể tiết lộ kích thước hoặc sự tồn tại tài nguyên; hãy áp dụng quy tắc quyền tương ứng.

**Presigned URL** tới object storage là một dạng capability có hiệu lực trong phạm vi URL, TTL và các điều kiện do hệ thống phát hành. Chỉ tạo URL sau khi kiểm tra `download`; hạn ngắn, phạm vi tài nguyên đúng và chính sách thu hồi phù hợp. Một URL đã phát hành có thể vẫn sử dụng được cho tới khi hết hạn nếu cơ chế lưu trữ không hỗ trợ vô hiệu hóa tức thời.

### Quyền thay đổi trong lúc đang stream

Không có một cách xử lý duy nhất cho việc quyền bị thu hồi giữa một download dài. Hệ thống phải định nghĩa yêu cầu: kiểm tra tại lúc bắt đầu, kiểm tra từng đoạn hoặc phát hành capability ngắn hạn; lựa chọn phải phù hợp độ nhạy cảm và mức thu hồi được cam kết. **Không thể lấy lại các byte đã gửi**, nên tài nguyên đặc biệt nhạy cảm cần thiết kế riêng về streaming và xuất dữ liệu.

## 8. Response của thao tác ghi phải phản ánh commit

Một lỗi phổ biến:

```ts
// SAI: client nhận thành công trước khi DB hoàn tất.
database.updateInvoice(id, changes); // Promise chưa await
return reply.status(200).send({ status: "APPROVED" });
```

Kể cả khi đã có `Permit`, transaction vẫn có thể thất bại vì version, trạng thái, giới hạn tenant hoặc thay đổi quyền đồng thời (**TOCTOU** — time of check to time of use).

Thứ tự an toàn:

```text
Authenticate
  -> Load resource + policy context
  -> Authorization check
  -> Recheck/guard in transaction if state can change
  -> Commit business change and required outbox/audit evidence
  -> Build response using committed result
  -> Send success
```

Nếu commit thất bại, trả response theo nguyên nhân thích hợp, thường `409`/`412` hoặc lỗi hạ tầng đã được che chi tiết, **không** tự báo `200`. Nếu ghi event theo transactional outbox, phân biệt trạng thái **outbox commit** với việc event đã được gửi tới consumer sau đó.

### Idempotency và retry

Khi client retry `POST` sau timeout, có thể xảy ra nghiệp vụ đã commit nhưng response không tới client. Với action có hậu quả như thanh toán hoặc tạo grant, cần cơ chế **idempotency key** và quy tắc kiểm tra lại trạng thái. **Không** tái sử dụng một response thành công cũ cho principal khác hoặc cho request đã đổi quyền chỉ vì cùng idempotency key; key phải được gắn với actor, action, scope, payload và thời hạn phù hợp, đồng thời xác thực/ủy quyền khi truy xuất kết quả.

## 9. Trả 202 cho tác vụ nền: chấp nhận không đồng nghĩa thực thi

Một API `POST /reports/exports` có thể phải chạy lâu, nên trả `202 Accepted`:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{"data":{"jobId":"job_729","status":"queued"}}
```

Để an toàn:

1. **Trước khi enqueue:** xác thực actor, kiểm tra quyền tạo yêu cầu export và phạm vi dữ liệu, validate input từ client.
2. **Trong job:** áp dụng policy tương ứng với **thời điểm thực thi**, hoặc sử dụng ủy quyền/capability có phạm vi và thời hạn đã được thiết kế rõ. Không coi `202` trước đó là quyền vô thời hạn.
3. **Khi truy vấn trạng thái:** `GET /jobs/job_729` phải kiểm tra caller có được xem job, phạm vi tenant và metadata liên quan.
4. **Khi tải kết quả:** `GET /jobs/job_729/download` cần kiểm tra quyền đọc output, không dựa duy nhất vào sự tồn tại của job ID.
5. **Khi quyền bị thu hồi:** phải có chiến lược hủy job, kiểm tra lại hoặc giới hạn kết quả phù hợp với yêu cầu bảo mật.

Nếu tác vụ thất bại, không cập nhật job thành `completed` chỉ vì queue đã nhận tin nhắn. Quyền xem status, quyền tạo export và quyền tải file là **ba action có thể khác nhau**.

## 10. Ví dụ TypeScript: response handler chỉ trả dữ liệu đã được phép

Ví dụ API `GET /documents/:documentId` với chính sách giả định:

- Actor phải xác thực bằng session/token hợp lệ; `tenantId` của document do server tải.
- PDP kiểm tra quyền `document:read-summary` theo role, ACL, owner hoặc membership đang hiệu lực, cùng policy version/context.
- Khi `Permit`, handler chỉ trả `id` và `title`, không trả full record.
- Khi `Deny`/`NotApplicable`, endpoint riêng tư trả cùng phản hồi `404` như ID không tồn tại.
- Khi `Indeterminate` hoặc PIP/PDP lỗi, trả phản hồi an toàn, không dùng cache `Permit` không xác minh được.

### Kiểu dữ liệu và hàm phản hồi

```ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reasonCode: string; policyVersion: string }
  | { effect: "NotApplicable"; policyVersion: string }
  | { effect: "Indeterminate"; reasonCode: string; policyVersion?: string };

type DocumentRecord = {
  id: string;
  tenantId: string;
  title: string;
  body: string; // không thuộc quyền read-summary
  ownerEmail: string; // không thuộc quyền read-summary
  authzVersion: number;
};

type HttpReply = {
  header(name: string, value: string): void;
  status(code: number): { send(body?: unknown): unknown };
};

type ErrorCode =
  | "UNAUTHENTICATED"
  | "NOT_FOUND"
  | "AUTHORIZATION_UNAVAILABLE";

function errorReply(
  reply: HttpReply,
  status: number,
  code: ErrorCode,
  requestId: string
) {
  reply.header("Cache-Control", "no-store");
  reply.header("X-Content-Type-Options", "nosniff");
  return reply.status(status).send({
    error: { code, requestId },
  });
}

function summaryDto(d: DocumentRecord) {
  return { id: d.id, title: d.title } as const;
}
```

### Endpoint kết hợp authorization và response

```ts
// Giả mã server; các hàm tích hợp và kiểu Request do ứng dụng định nghĩa.
async function getDocumentSummary(request: Request, reply: HttpReply) {
  const requestId = createServerRequestId();
  const principal = await authenticateAndVerifySession(request);

  if (!principal) {
    // Với Bearer auth, triển khai WWW-Authenticate đúng scheme.
    return errorReply(reply, 401, "UNAUTHENTICATED", requestId);
  }

  const documentId = parseDocumentId(request.params.documentId);
  if (!documentId) {
    return errorReply(reply, 404, "NOT_FOUND", requestId);
  }

  let document: DocumentRecord | null;
  try {
    document = await documents.loadFromTrustedStore(documentId);
  } catch {
    await auditInternalFailure(requestId, "RESOURCE_LOAD");
    return errorReply(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }

  if (!document) {
    return errorReply(reply, 404, "NOT_FOUND", requestId);
  }

  let decision: Decision;
  try {
    decision = await pdp.evaluate({
      subjectId: principal.id,
      action: "document:read-summary",
      resourceId: document.id,
      resourceTenantId: document.tenantId,
      resourceAuthzVersion: document.authzVersion,
      context: getServerVerifiedContext(request),
    });
  } catch {
    decision = { effect: "Indeterminate", reasonCode: "PDP_UNAVAILABLE" };
  }

  await auditAuthorization({
    requestId,
    actorId: principal.id,
    action: "document:read-summary",
    resourceId: document.id,
    effect: decision.effect,
  });

  if (decision.effect === "Indeterminate") {
    return errorReply(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }
  if (decision.effect !== "Permit") {
    // Không cho biết resource có tồn tại khi actor không có quyền xem.
    return errorReply(reply, 404, "NOT_FOUND", requestId);
  }

  reply.header("Cache-Control", "no-store");
  reply.header("X-Content-Type-Options", "nosniff");
  return reply.status(200).send({
    data: summaryDto(document),
    requestId,
  });
}
```

Đây là **giả mã kiến trúc**, không phải endpoint chạy độc lập: `Request`, kho dữ liệu, `pdp`, audit, kiểm tra session, ngữ cảnh, middleware và framework HTTP chưa được định nghĩa. Trong triển khai thật, việc ghi audit có thể dùng hàng đợi/outbox và cần xử lý lỗi theo yêu cầu độ bền; code trên không tự bảo đảm quyết định và dữ liệu được đọc từ cùng snapshot nhất quán.

### Những đặc tính an toàn của ví dụ

- Không dùng `tenantId`, `isAdmin`, `role` từ request body làm nguồn quyền.
- Tách **xác thực** khỏi **đánh giá phân quyền** trên document thật.
- Chỉ `Permit` mới đến nhánh `200`; mọi kết quả khác không trả dữ liệu riêng tư.
- Dùng DTO allowlist nên không lộ `body` hoặc `ownerEmail` vô tình.
- Dùng cùng response `404` cho ID không tồn tại và `Deny` trong chính sách che giấu này.
- Không bật cache response chia sẻ cho tài liệu nội bộ.

**Giới hạn:** `503` khi PDP lỗi và `404` khi resource không tồn tại vẫn có thể tạo một số khác biệt quan sát được trong tình huống lỗi; nếu mô hình đe dọa yêu cầu che giấu mạnh hơn, phải thiết kế thứ tự truy vấn và lỗi thống nhất hơn. Audit log không được để người gọi không có quyền xem. Khi policy có **obligations** như watermark, masking hoặc điều kiện đồng ý, PEP phải thực thi chúng **trước** khi gửi response, không chỉ thấy `Permit` rồi trả dữ liệu thô.

## 11. GraphQL, gRPC, WebSocket và các protocol khác

Không thể chỉ nhìn mã HTTP ở tầng truyền tải mà bỏ qua ngữ nghĩa ứng dụng:

| Giao thức | Cách biểu diễn kết quả | Ràng buộc phân quyền |
| --- | --- | --- |
| REST/HTTP | `200/201/202/204/401/403/404/503` theo hợp đồng | Kiểm tra action và projection, không side effect ngoài quyền |
| **GraphQL** | Có thể trả HTTP `200` với `data` và `errors` | Resolver/field lồng nhau không được lộ dữ liệu không có quyền; mutation phải kiểm tra trước side effect |
| **gRPC** | `OK`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `UNAVAILABLE` | Không đưa chi tiết chính sách/PII vào status details hoặc metadata |
| **WebSocket / SSE** | Handshake, subscription, message liên tục | Kiểm tra quyền khi subscribe và theo chiến lược tái kiểm tra/thu hồi trong phiên |
| **Async worker** | Job status, event hoặc kết quả tác vụ | Quyền tại thời điểm enqueue và/hoặc execute theo policy; quyền đọc output độc lập |

Với GraphQL, `data` có thể chứa phần được phép và `errors` cho những field bị chặn nếu schema/policy hỗ trợ partial result an toàn. Không dùng lỗi resolver để làm lộ tên resource hoặc permission nội bộ. Với WebSocket, việc handshake thành công không tự cấp quyền nhận mọi channel; subscription là một action cần phân quyền theo tenant/resource, và quyền có thể đổi trong khi kết nối còn sống.

## 12. Log, audit và quan sát response

Response phải đủ rõ để client xử lý, nhưng **lý do nhạy cảm** nên thuộc audit phía server:

| Nơi lưu/hiển thị | Nên có | Không nên có |
| --- | --- | --- |
| **Public response** | Mã lỗi ổn định, thông điệp trung tính, `requestId` | Danh sách role thiếu, ACL, owner, tenant bí mật, raw exception |
| **Audit event** | Actor, action, resource/tenant có thể ghi an toàn, effect, outcome, policy version | Access token, cookie, secret, nội dung tài liệu đầy đủ |
| **Metrics** | Tỷ lệ 2xx/4xx/5xx theo route/action, latency, denied/indeterminate | Định danh cá nhân hoặc resource ID làm nhãn metric ở quy mô lớn |
| **Trace nội bộ** | Correlation ID, bước xử lý, nguồn lỗi, commit/outbox state | Payload nhạy cảm hoặc session credential |

Không đồng nhất `PDP Permit` với `PEP executed` hoặc `DB committed`. Một log phân quyền đủ tốt phải phân biệt **decision** và **outcome** khi cần, giúp điều tra tình huống API trả thành công nhưng giao dịch không thay đổi, hoặc response không tới client sau khi DB commit.

`requestId` phải được tạo/xác minh bởi hạ tầng server. Không sử dụng chuỗi tùy ý từ client để chèn vào log hay suy ra tenant, policy. Với response từ chối, client không được dùng `requestId` để đọc trực tiếp thông tin audit của người khác.

## 13. Những lỗi phổ biến khi trả response

| Lỗi | Kịch bản | Hậu quả |
| --- | --- | --- |
| **Trả nguyên ORM entity** | API đọc tóm tắt gửi cả `body`, `shares` và `ownerEmail` | Broken Object Property Level Authorization / lộ field |
| **Bỏ lọc danh sách trước thống kê** | `items[]` đúng quyền nhưng `total` đếm tất cả tenant | Lộ thông tin qua metadata |
| **Phân quyền sau khi stream** | Gửi byte đầu tiên rồi PDP trả `Deny` | Dữ liệu đã lộ, không thể thu hồi |
| **Conditional GET bypass** | Trả `304` từ ETag mà không kiểm tra ACL | Lộ sự tồn tại/version; có thể phục vụ dữ liệu cache sai quyền |
| **CDN cache theo URL chung** | Actor A xem tài liệu, actor B nhận bản copy | Rò rỉ cross-user/cross-tenant |
| **201 trước commit** | `Location` trỏ tới tài nguyên chưa tồn tại | Client nhận kết quả sai, có thể lộ ID |
| **202 không bảo vệ job** | Export có quyền khi tạo, nhưng tải output không auth | Lộ file xuất hoặc tác vụ |
| **200 trên nghiệp vụ thất bại** | Transaction rollback nhưng reply vẫn `APPROVED` | Trạng thái sai và audit sai |
| **Lỗi PDP thành success** | `catch(() => true)` hoặc fallback `Permit` cũ | Fail-open và leo thang quyền |
| **Lộ nguyên nhân lỗi** | Response ghi chính xác role, tenant hay danh sách ACL | Enumeration và lộ cấu trúc bảo mật |
| **CORS được dùng như authorization** | Bỏ kiểm tra quyền vì chỉ cho một origin | Caller có thể gửi request ngoài browser |
| **Response không nhất quán qua endpoint** | `GET` bảo vệ nhưng `download`/`export` bỏ qua | BOLA/IDOR hoặc bypass theo action |

## 14. Ma trận kiểm thử response trong request lifecycle

Kiểm thử phải xem cả **status, body, header, side effect, cache, kết quả giao dịch và audit**:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Không có session/token hợp lệ | Không gửi dữ liệu riêng tư; `401`/challenge phù hợp |
| Actor `viewer` đọc summary được phép | `200`, chỉ DTO summary, không có `body`/ACL/ownerEmail |
| Actor có `read-summary` nhưng yêu cầu `read-content` | Không gửi nội dung; action phải được kiểm tra độc lập |
| Actor tenant A truy cập tài liệu tenant B | Không trả dữ liệu/metadata trái tenant |
| ID không tồn tại so với ID không được phép biết | Response che giấu theo cùng chính sách mã/body/header |
| PDP trả `Deny` hoặc `NotApplicable` | Không tạo side effect hay representation trái quyền |
| PIP/PDP timeout hoặc `Indeterminate` | Không cấp quyền; phản hồi lỗi an toàn, không stack trace |
| API tạo resource commit thành công | `201` và `Location` chỉ khi được phép, body không dư field |
| API cập nhật rollback/version conflict | Không báo `200`/`204` thành công giả |
| `DELETE` thành công trả `204` | Không có body và không lộ metadata ngoài quyền |
| `If-None-Match` khớp ETag nhưng ACL đã thu hồi | Không trả `304` như cách bỏ qua authorization |
| `HEAD` / `Range` / `206` | Không tiết lộ kích thước, validator hoặc byte trái quyền |
| Batch chỉ có một số resource được phép | Không lộ item hoặc aggregate của resource bị chặn |
| Response proxy/CDN/cache | Không dùng representation của principal/tenant khác |
| `202` enqueue export, rồi role actor bị thu hồi | Job, status và download tuân theo policy thu hồi đã định |
| File download có presigned URL | URL chỉ tạo khi có quyền; TTL và scope được kiểm thử |
| WebSocket kết nối cũ nhưng quyền subscribe bị thu hồi | Message không tiếp tục đến trái policy đã cam kết |
| GraphQL resolver lồng nhau bị `Deny` | Không trả dữ liệu field đó, kể cả partial result |
| Client truyền `role=admin` hay `tenantId` giả | Không dùng giá trị đó để quyết định hoặc xuất dữ liệu |
| Audit endpoint hoặc `requestId` dò chéo tenant | Không để public response lộ dấu vết nội bộ |

### Bài tập tình huống

**Tình huống A.** API `GET /documents` chỉ đưa tài liệu được phép vào `items[]` nhưng trả `total=7000` tính trước khi lọc tenant. Có an toàn không?

**Đáp án:** Không, nếu số lượng bản ghi ngoài quyền là thông tin nhạy cảm. Aggregate, pagination và facet phải phản ánh tập resource caller được phép biết hoặc theo một chính sách công bố tường minh.

**Tình huống B.** Alice được phép đọc tài liệu và gửi `If-None-Match`. Sau đó quyền của Alice bị thu hồi, nhưng API vẫn trả `304 Not Modified` từ cache. Lỗi ở đâu?

**Đáp án:** Conditional response đã bỏ qua hoặc dùng sai trạng thái authorization. Phải đánh giá quyền hiệu lực trước khi phát validator hoặc `304`.

**Tình huống C.** API phê duyệt hóa đơn đã có `Permit` nhưng DB rollback; handler trả `200 APPROVED` vì “quyền hợp lệ”. Vì sao sai?

**Đáp án:** `Permit` chỉ cho phép thực hiện, không bảo đảm thành công. Response phải dựa trên outcome đã commit, và audit phải phân biệt quyết định với kết quả.

**Tình huống D.** API trả `202` cho export, người dùng sau đó bị thu hồi quyền. Worker vẫn xuất toàn bộ dữ liệu và URL download công khai không có hạn. Vấn đề gì?

**Đáp án:** Quyền tạo job không được định nghĩa như quyền vĩnh viễn. Cần policy cho thời điểm thực thi và quyền đọc kết quả, URL phạm vi hẹp/hạn phù hợp, cùng xử lý thu hồi quyền.

**Tình huống E.** HTTP `403` với body liệt kê tên owner, ACL và role còn thiếu có được coi là response an toàn không?

**Đáp án:** Không. Mã trạng thái đúng nhưng dữ liệu lỗi vẫn tiết lộ thông tin bảo mật. Trả lỗi công khai tối giản và giữ nguyên nhân nội bộ trong audit được kiểm soát.

## 15. Checklist triển khai và kết luận

- [ ] Response chỉ được xây sau xác thực và đánh giá quyền trên **resource thật**?
- [ ] Mã HTTP và body phản ánh **quyết định** và **outcome nghiệp vụ** đúng?
- [ ] Mọi DTO/serializer chỉ chứa field caller có quyền xem, kể cả nested object?
- [ ] Search/list/pagination/aggregate chỉ tiết lộ tập dữ liệu đã được phép?
- [ ] Header, ETag, `Location`, `Content-Disposition` và cache không tạo kênh rò rỉ?
- [ ] `HEAD`, `304`, `Range`, `206` và streaming đều được kiểm tra quyền trước khi trả dữ liệu/metadata?
- [ ] Action ghi chỉ trả thành công sau commit/guard hợp lệ; rollback không bị báo thành công?
- [ ] Job `202`, background worker và download kết quả có policy riêng, bao gồm thu hồi?
- [ ] Không dùng CORS, UI, client role hoặc cache cũ thay thế PEP tại server?
- [ ] Log/audit đủ điều tra nhưng không trả bí mật, role, tenant hoặc stack trace ra client?
- [ ] Negative test bao phủ BOLA/IDOR, privilege escalation, cross-tenant, cache và lỗi phụ thuộc?

**Trả response là điểm xuất dữ liệu cuối cùng của request lifecycle.** Một hệ thống an toàn chỉ gửi những gì caller có quyền biết, ở thời điểm và trạng thái được phép, bằng hợp đồng giao thức chính xác. Quyết định `Permit`, kết quả thực thi và representation gửi cho client là **ba lớp cần được kiểm soát riêng**.

Khi kết hợp enforcement phía server, RBAC/ABAC, phân quyền theo đối tượng và tenant, projection theo field, xử lý transaction, cache/stream an toàn cùng kiểm toán, bước trả response sẽ giữ vững ranh giới bảo mật từ lúc request đi vào hệ thống cho tới khi byte cuối cùng được gửi ra ngoài.
