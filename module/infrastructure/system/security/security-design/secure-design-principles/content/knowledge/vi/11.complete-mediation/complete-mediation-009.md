# Thiết kế policy enforcement point

> **Chương:** Complete mediation  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Thiết kế điểm thực thi chính sách truy cập (Policy Enforcement Point — PEP) theo nguyên tắc **complete mediation**: mọi truy cập đến tài nguyên được bảo vệ phải chịu một cơ chế kiểm soát phù hợp. Bài học vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và giảm bề mặt tấn công khi đánh giá kiến trúc trước triển khai.

## 1. Từ một lần đăng nhập đến việc kiểm soát mọi truy cập

Hãy xem một ứng dụng quản lý hồ sơ có API `GET /records/{id}`. Người dùng đăng nhập thành công, gateway xác thực token và chuyển yêu cầu tới dịch vụ hồ sơ. Nếu dịch vụ chỉ kiểm tra “đã đăng nhập” rồi trả hồ sơ theo ID, người dùng có thể thử ID của người khác. Bước xác thực đầu tiên hoạt động đúng, nhưng **quyền xem từng hồ sơ** chưa được kiểm tra.

Nguyên tắc **complete mediation** yêu cầu mỗi lần chủ thể muốn truy cập một đối tượng được bảo vệ đều phải được kiểm soát theo chính sách có hiệu lực. “Mỗi lần” ở đây nói về **mỗi hành động truy cập có ý nghĩa bảo mật** — đọc, ghi, xóa, xuất, chia sẻ, giải mã, gọi thao tác nhạy cảm — chứ không bắt buộc mỗi byte mạng phải gây một cuộc gọi đồng bộ đến dịch vụ phân quyền. Một quyết định đã được xác minh có thể được tái sử dụng **chỉ khi** phạm vi, ngữ cảnh, thời hạn và điều kiện hiệu lực của nó được đảm bảo.

**Policy Enforcement Point (PEP)** là thành phần có khả năng **chặn hoặc cho phép hành động thực tế** sau khi áp dụng một quyết định chính sách đáng tin. Một PEP đặt đúng nơi có thể buộc mọi đường truy cập liên quan đi qua kiểm soát; một PEP chỉ nằm trên đường “thường dùng” nhưng bị bỏ qua bởi worker, API nội bộ hay URL tải trực tiếp thì không hoàn thành vai trò đó.

Ví dụ: đăng nhập qua gateway có thể là một bước kiểm soát **danh tính**; khi người dùng yêu cầu xem `record-42`, PEP phải kiểm tra quyền `record.read` đối với đúng tài nguyên, tenant và ngữ cảnh. Khi người dùng sau đó muốn xóa hồ sơ, quyết định `record.read` trước đó không có nghĩa `record.delete` cũng được phép.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt PEP, PDP, PIP, policy administration và các ranh giới tin cậy tương ứng.
2. Chọn vị trí thực thi chính sách cho API, thao tác dữ liệu, worker bất đồng bộ, object storage, đường quản trị và tích hợp bên ngoài.
3. Thiết kế hợp đồng quyết định gồm chủ thể, hành động, tài nguyên, ngữ cảnh, phiên bản và trạng thái lỗi.
4. Nhận diện đường đi vòng, quyền rộng, cache quyền quá hạn và rủi ro **time-of-check/time-of-use** (TOCTOU).
5. Kiểm chứng complete mediation bằng kịch bản bỏ qua từng lớp, đổi quyền, sai tenant, timeout, retry và kiểm tra trạng thái thực tế của tài nguyên.

## 2. Vị trí của PEP trong kiến trúc phân quyền

Phân quyền gồm các trách nhiệm khác nhau; phân biệt chúng giúp giữ kiến trúc đơn giản và kiểm chứng được:

| Thành phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| **Policy Enforcement Point (PEP)** | Nhận yêu cầu hành động, xác minh điều kiện cần thiết và **ngăn hành động** nếu không có quyền hợp lệ | Middleware bảo vệ thao tác tại API, lớp truy xuất dữ liệu, storage gateway |
| **Policy Decision Point (PDP)** | Đánh giá chính sách và đưa ra kết quả phù hợp với chủ thể, hành động, đối tượng, ngữ cảnh | Dịch vụ quyết định quyền hoặc thư viện chính sách trong cùng process |
| **Policy Information Point (PIP)** | Cung cấp thuộc tính đáng tin phục vụ quyết định | Nguồn membership, sở hữu tài nguyên, phân loại dữ liệu, trạng thái hợp đồng |
| **Policy Administration Point (PAP)** | Quản lý vòng đời và thay đổi chính sách | Quy trình phê duyệt, lưu version, phân phối chính sách |
| **Identity provider / authentication** | Chứng minh danh tính hoặc phiên của người gọi theo cơ chế xác thực | IdP, token issuer, workload identity |

Đây là phân tách **trách nhiệm logic**. Trong một ứng dụng đơn giản, PEP và PDP có thể nằm trong cùng process; trong hệ thống lớn, nhiều PEP có thể gọi cùng PDP hoặc dùng chính sách được phân phối để đánh giá cục bộ. Không có quy tắc rằng phải có một máy chủ chuyên dụng cho mỗi loại thành phần.

```mermaid
flowchart LR
    U["Chủ thể yêu cầu hành động"] --> PEP["PEP: nơi chặn hành động"]
    PEP -->|"Subject, action, resource, context"| PDP["PDP: quyết định chính sách"]
    PIP["PIP: thuộc tính có thẩm quyền"] --> PDP
    PAP["PAP: phiên bản chính sách"] --> PDP
    PDP -->|"ALLOW hợp lệ hoặc DENY/UNKNOWN/ERROR"| PEP
    PEP -->|"Chỉ khi đủ điều kiện"| DATA["Thao tác tài nguyên"]
    PEP -->|"Không đủ điều kiện"| STOP["Không thực hiện hành động"]
```

**Điểm then chốt:** PDP có thể trả `ALLOW`, nhưng nếu một API khác thực hiện thao tác mà không đi qua PEP thì chính sách không có hiệu lực trên đường đó. Ngược lại, PEP có thể chặn toàn bộ yêu cầu khi PDP không phản hồi, nhưng cần phát tín hiệu vận hành đúng để không nhầm lỗi hạ tầng với quyết định `DENY`.

### 2.1. PEP không đồng nghĩa với gateway

Gateway hữu ích để kiểm tra một số điều kiện tại ranh giới Internet: danh tính, chứng chỉ, token, giới hạn lưu lượng hoặc chính sách theo route. Tuy nhiên, gateway có thể không biết người dùng được xem **bản ghi cụ thể** nào, quyền có thay đổi sau khi cấp token không, hoặc một bản ghi thuộc tenant nào.

Nếu chỉ đặt PEP ở gateway, hệ thống phải chứng minh gateway có **đủ dữ kiện tin cậy** và **mọi đường đọc/ghi đều đi qua nó**. Nếu không, cần PEP ở điểm hiểu và kiểm soát thao tác nghiệp vụ, ví dụ Document API; có thể bổ sung ràng buộc ở DB hoặc storage như phòng vệ chiều sâu.

## 3. Mô hình một quyết định truy cập có thể kiểm chứng

Một PEP nên diễn đạt yêu cầu theo ít nhất bốn trục:

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject** | Ai hoặc workload nào đang yêu cầu? | `user-17`, `invoice-worker` |
| **Action** | Hành động bảo vệ cụ thể là gì? | `document.read`, `document.share`, `payment.refund` |
| **Resource** | Tài nguyên nào bị tác động? | `document-42` thuộc `tenant-B` |
| **Context** | Điều kiện nào ảnh hưởng quyết định? | Nhóm quyền hiện tại, chủ sở hữu, tenant, trạng thái tài liệu, thời gian, phiên |

Một số chính sách còn phụ thuộc hạn mức, phân loại thông tin, phương thức xác thực, vị trí đáng tin, quan hệ giữa chủ thể và tài nguyên hoặc sự chấp thuận trước đó. Vì vậy không dùng một cờ `isAuthenticated=true` để thay cho toàn bộ quyết định.

Mã giả biểu diễn yêu cầu và kết quả:

```text
AuthorizationRequest:
  subject: verified_user_identity
  action: "document.read"
  resource: trusted_document_metadata(document_id)
  context: verified_tenant_and_request_context

AuthorizationResult:
  decision: ALLOW | DENY | UNKNOWN | ERROR
  policy_version: identifier
  scope: bound_subject_action_resource_context
  valid_until: bounded_time_if_applicable
```

Những trường trên là **hợp đồng khái niệm**, không phải một tiêu chuẩn JSON cố định. Một kết quả `ALLOW` chỉ dùng được trong những điều kiện mà PDP đã đánh giá; không mặc định dùng quyền với tài liệu A cho tài liệu B hoặc quyền xem để xóa.

### 3.1. Phân biệt kết quả chính sách và lỗi kỹ thuật

- `ALLOW`: Có bằng chứng hợp lệ cho phép thao tác trong phạm vi đã đánh giá.
- `DENY`: Chính sách hiện hành từ chối thao tác.
- `UNKNOWN`: Thiếu dữ kiện bắt buộc hoặc không thể xác định quyết định đúng.
- `ERROR`: Không đánh giá được do lỗi triển khai, phụ thuộc, giao tiếp hoặc dữ liệu không hợp lệ.

Đối với tài nguyên được bảo vệ, **chỉ `ALLOW` hợp lệ mới mở đường thực thi**. `DENY`, `UNKNOWN`, `ERROR`, timeout, response thiếu trường hoặc không xác minh được nguồn đều không được chuyển thành `ALLOW`. Việc API trả HTTP `403` hay mã lỗi tạm thời phụ thuộc vào hợp đồng và yêu cầu hạn chế lộ thông tin; logs nội bộ phải phân biệt được nguyên nhân.

## 4. Chọn vị trí PEP: gần điểm hành động nhưng vẫn bao phủ mọi đường

Một PEP hiệu quả có hai đặc điểm:

1. **Có quyền và khả năng chặn hành động thực tế**: không chỉ kiểm tra ở UI.
2. **Bao phủ đúng tất cả đường truy cập** đối với hành động đó: đường công khai, nội bộ, tác vụ nền, đường trực tiếp đến kho, thao tác hàng loạt và đường quản trị khi áp dụng.

| Vị trí | Thích hợp kiểm soát | Giới hạn |
|---|---|---|
| **API gateway / ingress** | Xác thực ở biên, route, giới hạn tải, nguồn/kênh đã xác thực | Thường thiếu ngữ cảnh quyền theo bản ghi; worker và kết nối nội bộ có thể đi vòng |
| **Application/API service** | Quyền theo đối tượng, hành động và trạng thái nghiệp vụ | Phải bảo đảm mọi endpoint/handler liên quan đều gọi kiểm tra; khó bao phủ truy cập DB trực tiếp ngoài API |
| **Service mesh/sidecar** | Danh tính service-to-service, một số chính sách kết nối và route | Không tự biết quyền người dùng với từng bản ghi nếu không được cung cấp ngữ cảnh đáng tin |
| **Data-access layer / DB** | Giới hạn bảng, hàng, cột, tenant hoặc operation theo quyền DB | Một role DB có quyền rộng, owner bypass hoặc nhiều đường truy vấn có thể làm giảm hiệu quả |
| **Object storage policy / storage gateway** | Chặn đọc/ghi object trực tiếp; chính sách bucket, credential và đường tải | Một service có quyền đọc mọi object vẫn có thể lạm dụng trong phạm vi quyền đó |
| **Job consumer / worker** | Tác vụ bất đồng bộ khi trạng thái và quyền có thể thay đổi sau lúc enqueue | Phải biết nguồn job, kiểm tra lại ngữ cảnh cần thiết, xử lý retry và idempotency |
| **Admin / control-plane API** | Đổi quyền, cấu hình, chính sách, secret và điều khiển hệ thống | Cần kiểm soát danh tính quản trị, SoD, JIT và đường break-glass |

**Không có một PEP vật lý duy nhất luôn phù hợp.** Complete mediation là thuộc tính của **tập đường truy cập**: mọi hành động được bảo vệ đều phải đi qua ít nhất một điểm thực thi đúng chính sách. Defense in depth có thể đặt nhiều PEP bổ sung khi chúng chặn các kiểu thất bại khác nhau. Điều cần tránh là phân chia trách nhiệm mơ hồ: “service khác chắc đã kiểm tra”.

### 4.1. Sơ đồ bao phủ đường truy cập tài liệu

```mermaid
flowchart TD
    USER["Browser / người dùng"] --> GW["Gateway: danh tính, rate limit"]
    GW --> API["Document API: PEP quyền theo đối tượng"]
    JOB["Worker nội bộ"] --> WPEP["Worker PEP: xác minh job và quyền"]
    ADMIN["Công cụ quản trị"] --> APEP["Admin PEP: role, scope, audit"]
    API --> ACCESS["Data-access guard"]
    WPEP --> ACCESS
    APEP --> ACCESS
    ACCESS --> DB[("Metadata DB, quyền ít nhất")]
    ACCESS --> STORE["Object storage riêng tư"]
    USER -. "Không được tải trực tiếp vô kiểm soát" .-> STORE
```

Sơ đồ minh họa **đường vào**; các hệ thống thực tế có thể có thêm CDN, liên kết ký, cổng đối tác, job sao lưu hoặc quyền quản trị hạ tầng. Nếu tài nguyên có thể được truy cập từ một đường ngoài sơ đồ, phải xác định kiểm soát ở đường đó, không coi đây là một ngoại lệ không quan trọng.

## 5. Ca thực tế: Document API đa tenant

Giả sử người dùng tenant A có token hợp lệ và gọi `GET /documents/d42`, nhưng `d42` thuộc tenant B. Một gateway chỉ kiểm tra token có thể cho yêu cầu vào; **PEP theo đối tượng** của Document API phải từ chối trả nội dung khi không có quyền cụ thể.

### 5.1. Luồng đọc an toàn ở mức kiến trúc

1. **Xác thực danh tính**: xác minh token hoặc phiên có nguồn tin cậy, còn hiệu lực, đúng audience; không tin `X-User-Id` hoặc `X-Tenant-Id` do client tự gửi.
2. **Xác định tài nguyên**: lấy metadata từ nguồn có thẩm quyền và kiểm tra ID, tenant, trạng thái, thuộc tính cần cho quyết định.
3. **Đánh giá quyền**: yêu cầu `document.read` trên đúng tài liệu, với chủ thể và ngữ cảnh đã xác minh.
4. **PEP thực thi**: chỉ có quyết định `ALLOW` còn hợp lệ mới đi tới thao tác đọc.
5. **Giới hạn tầng dữ liệu**: dùng điều kiện tenant/quyền và DB role phù hợp; storage không công khai và chỉ cho dịch vụ đọc những object cần thiết.
6. **Quan sát và phản hồi**: ghi sự kiện cần thiết, tránh lộ nội dung và bí mật qua log hoặc lỗi API.

```text
function getDocument(request):
    identity = authenticateWithTrustedEvidence(request)
    if identity is not VERIFIED:
        return REJECT_WITHOUT_CONTENT

    resource = loadTrustedMetadata(request.documentId)
    if resource is not VERIFIED:
        return REJECT_WITHOUT_CONTENT

    decision = authorize(
        subject=identity,
        action="document.read",
        resource=resource,
        context=verifiedContext(request)
    )
    if decision is not VALID_ALLOW_FOR_THIS_REQUEST:
        recordSecurityOutcome(decision)
        return REJECT_WITHOUT_CONTENT

    return readWithDataGuards(resource, identity)
```

**Không chỉ kiểm tra `tenant_id`**: trong cùng tenant vẫn có thể có hồ sơ riêng tư, tài liệu chưa công bố hoặc quyền theo thành viên. Phần điều kiện và trạng thái phải phù hợp mô hình quyền thật của hệ thống.

### 5.2. Quyền đọc khác quyền tải, sửa, chia sẻ và xóa

| Hành động | Quyết định cần thiết | Lỗi nếu tái sử dụng `ALLOW` quá rộng |
|---|---|---|
| Xem metadata | `document.metadata.read` hoặc quyền tương ứng | Người chỉ có quyền xem tiêu đề nhận luôn nội dung |
| Đọc nội dung | `document.read` | Người có quyền metadata tải toàn bộ tệp |
| Cập nhật | `document.update` và điều kiện phiên bản/trạng thái | Quyền đọc bị coi như quyền sửa |
| Chia sẻ | `document.share` với người nhận và phạm vi cụ thể | Ai xem được cũng có thể cấp quyền cho người khác |
| Xóa | `document.delete` cùng điều kiện nghiệp vụ | Quyền sửa thông thường bị dùng để xóa vĩnh viễn |
| Xuất hàng loạt | `document.export` hoặc quyền tập tài nguyên phù hợp | Một `ALLOW` trên một tài liệu bị dùng để xuất tất cả |

PEP phải gắn quyết định với **hành động thực tế**. Một API `GET` cũng có thể tạo tác dụng phụ (chẳng hạn xuất báo cáo), vì vậy không chỉ dựa trên HTTP method để suy quyền. Ngược lại, không nên yêu cầu lại cùng một cuộc gọi PDP vô ích khi đã có bằng chứng quyền hợp lệ bao phủ chính xác thao tác và thời gian sử dụng.

## 6. Complete mediation với dữ liệu, truy vấn và quyền DB

Application PEP bảo vệ nghiệp vụ, nhưng nếu một job hoặc người vận hành có thể kết nối DB trực tiếp, họ có thể vượt qua kiểm tra ở API. Hệ thống cần kiểm kê các đường truy cập dữ liệu và áp dụng **đặc quyền tối thiểu** ở tầng dữ liệu.

Ví dụ truy vấn chỉ lọc ID:

```sql
-- Minh họa truy vấn không đủ điều kiện quyền theo tenant:
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id;
```

Một truy vấn có điều kiện bổ sung:

```sql
-- tenant_id phải đến từ ngữ cảnh đã xác minh phía server.
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

Điều kiện theo tenant là một **lớp bảo vệ bổ sung**, không phải toàn bộ quyền nghiệp vụ. Một thành viên tenant A chưa chắc có quyền xem mọi tài liệu của A. Ngoài ra, nếu process có quyền thực thi bất kỳ truy vấn với role DB đọc mọi bảng, lỗi code hoặc SQL injection vẫn có thể dẫn đến truy cập rộng.

### 6.1. Khi dùng Row-Level Security (RLS)

RLS có thể đưa một số bất biến truy cập theo hàng xuống DBMS, giúp giảm nguy cơ một handler quên điều kiện. Tuy nhiên, cần kiểm chứng:

- Role thực tế có quyền bỏ qua RLS, quyền owner hoặc cơ chế bypass nào không?
- Giá trị tenant/ngữ cảnh mà policy dùng có đến từ nguồn đáng tin hay chỉ là biến session do process có thể tự đặt tùy ý?
- Policy kiểm soát cả **đọc** và **ghi** (điều kiện chọn hàng và điều kiện hàng mới) theo đúng nhu cầu không?
- Các view, function, `SECURITY DEFINER` và connection pool có làm thay đổi hiệu lực chính sách không?
- Phạm vi đe dọa là lỗi lập trình quên lọc, SQL injection hay **process bị chiếm quyền hoàn toàn**? Một policy dùng biến do chính process tự chọn có thể không đủ chống trường hợp cuối.

**Không đánh đồng thêm RLS với complete mediation tự động.** Nếu còn đường truy cập qua tài khoản owner/superuser hoặc bản sao dữ liệu không chịu RLS, phải kiểm soát các đường đó riêng.

## 7. Bài toán khó: bất đồng bộ, hàng đợi và quyền bị thu hồi

Một người dùng yêu cầu xuất báo cáo lúc 09:00. API xác minh quyền `report.export`, tạo job và đưa vào hàng đợi. Worker chỉ chạy lúc 09:30. Trong khoảng đó, quyền của người dùng có thể đã bị thu hồi hoặc báo cáo đã chuyển sang mức phân loại nhạy cảm hơn.

Nếu worker tin vô điều kiện cờ `authorized=true` được gắn khi enqueue, nguyên tắc complete mediation có thể bị phá ở lúc **thực hiện tác vụ**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Report API PEP
    participant Q as Queue
    participant W as Worker PEP
    participant PDP as PDP/nguồn quyền
    participant S as Kho kết quả riêng
    U->>API: Yêu cầu report.export
    API->>PDP: Kiểm tra quyền tạo job
    PDP-->>API: ALLOW hợp lệ
    API->>Q: Job ID + chủ thể + phạm vi + tài nguyên
    Note over U,W: Quyền có thể thay đổi trong lúc job chờ
    Q->>W: Giao job
    W->>PDP: Kiểm tra điều kiện thực thi hiện hành
    alt Quyền còn hợp lệ
        PDP-->>W: ALLOW
        W->>S: Tạo kết quả riêng tư
    else DENY hoặc UNKNOWN/ERROR
        PDP-->>W: Không có ALLOW hợp lệ
        W-->>Q: Dừng/chờ/xử lý lỗi theo chính sách
    end
```

### 7.1. Cách thiết kế job không tự biến thành đặc quyền

- Message mang **tham chiếu tác vụ, đối tượng, chủ thể, loại hành động và điều kiện phạm vi**, không mặc định mang token quyền rộng hoặc toàn bộ dữ liệu nhạy cảm.
- Worker xác thực **nguồn và tính toàn vẹn job**, bảo vệ khỏi giả job, sửa `tenant_id`, replay và xử lý trùng.
- Xác định quyền cần kiểm tra **khi tạo**, **khi thực thi** và **khi lấy kết quả**. Các thời điểm này có thể cần các chính sách khác nhau.
- Khi quyền bị thu hồi giữa chừng, có phương án dừng tác vụ, xóa kết quả hoặc từ chối đường tải theo yêu cầu nghiệp vụ đã định.
- Worker dùng workload identity riêng với quyền DB/storage hạn chế; danh tính service không thay thế quyền của người yêu cầu.
- Khi đánh giá quyền lỗi, job ở trạng thái `PENDING/ERROR` phù hợp; không tự tạo kết quả công khai để giải phóng hàng đợi.

Một vài hệ thống thiết kế **quyền thực thi được cấp phép từ trước, có thời hạn và ràng buộc phạm vi**, cho phép worker hoàn tất một tác vụ đã được phê duyệt dù người yêu cầu không còn phiên đăng nhập. Điều đó có thể hợp lệ nếu **đúng chính sách nghiệp vụ**, nhưng phải ghi rõ phạm vi, khả năng thu hồi, người nhận kết quả và trạng thái khi có thay đổi quyền. Không thể suy ra quyền này chỉ từ việc job từng được enqueue.

## 8. URL ký, CDN và các capability sau PEP

Một PEP ở API kiểm tra quyền tải tài liệu rồi phát hành URL ký có thời hạn. Sau đó browser tải tệp trực tiếp qua CDN hoặc object storage, **không đi qua API nữa**. Liệu có vi phạm complete mediation?

Điều này phụ thuộc thiết kế **capability**: URL ký hoặc token truy cập chính là một **bằng chứng quyền được cấp trong phạm vi nhất định**, được nơi phục vụ nội dung xác minh khi truy cập. Nó có thể là cách thực thi hợp lệ, nếu các điều kiện bảo mật đáp ứng yêu cầu:

| Vấn đề | Điều cần thiết kế |
|---|---|
| **Nguồn phát hành** | Chỉ cấp URL/token sau quyết định `ALLOW` đúng chủ thể, hành động và tài nguyên |
| **Phạm vi** | Ràng buộc object, loại thao tác, phương thức, đối tượng nhận nếu cơ chế hỗ trợ |
| **Thời hạn** | Đủ ngắn theo rủi ro, không tạo link sống vô hạn |
| **Bảo vệ chống lộ** | Không gửi qua log, analytics, thông báo lỗi hoặc kênh không đáng tin; xem URL bearer như credential |
| **Tính toàn vẹn** | Kho/CDN xác minh chữ ký, thời gian, đường dẫn/phương thức và điều kiện liên quan |
| **Thu hồi** | Có giải pháp khi quyền thay đổi: hết hạn, thay khóa, thay object/path hoặc chính sách khác được đánh giá |
| **Chống chia sẻ ngoài ý muốn** | Xác định link có được chuyển tiếp hay không; không giả định URL luôn gắn được với một người nhận |

**Giới hạn quan trọng:** Một URL ký còn hiệu lực có thể vẫn sử dụng được sau khi quyền người dùng bị thu hồi nếu hệ thống không có cơ chế chặn sớm hơn. Nếu yêu cầu nghiệp vụ đòi **thu hồi ngay lập tức**, URL tự chứa có hạn dùng dài là phương án không phù hợp nếu không có kiểm tra trực tuyến hay cơ chế vô hiệu hóa bổ sung.

Việc dùng URL khó đoán mà không có chữ ký, thời hạn, điều kiện cấp và giới hạn truy cập **không phải** một PEP hoàn chỉnh. Ngược lại, việc yêu cầu mọi byte tải đều đi qua API có thể làm tăng độ trễ và chi phí mà không tăng bảo mật tương ứng nếu capability đã được thiết kế đúng mức rủi ro.

## 9. Quyền thay đổi giữa kiểm tra và sử dụng: TOCTOU

**Time-of-check/time-of-use (TOCTOU)** xảy ra khi điều kiện được kiểm tra tại thời điểm `t1`, nhưng trước khi thao tác được thực hiện ở `t2`, dữ liệu hoặc quyền liên quan đã thay đổi.

Ví dụ:

1. API kiểm tra `document-42` thuộc tenant A và người dùng được sửa.
2. Một tiến trình khác chuyển tài liệu sang trạng thái khóa hoặc đổi chủ sở hữu.
3. API vẫn cập nhật tài liệu dựa trên kết quả kiểm tra cũ.

Giải pháp phụ thuộc mức nhất quán yêu cầu:

- Kết hợp kiểm tra điều kiện và thay đổi trong **một thao tác DB có ràng buộc**, ví dụ `UPDATE ... WHERE id = ... AND tenant_id = ... AND state = ...`, rồi kiểm tra số hàng thực sự bị cập nhật.
- Sử dụng transaction và mức cô lập phù hợp, row lock hoặc kiểm tra version/optimistic concurrency khi cần.
- Áp dụng ràng buộc dữ liệu hoặc chính sách ở tầng thực sự thực thi thay đổi; không chỉ kiểm tra bên ngoài rồi dùng kết quả đã cũ.
- Với lời gọi tới hệ thống bên ngoài, xác định điều kiện tiền đề và xử lý nếu trạng thái thay đổi giữa các bước; có thể cần idempotency, xác minh lại hoặc quy trình bù trừ.
- Với tác vụ kéo dài/streaming, xác định thời điểm đánh giá lại quyền hoặc cách vô hiệu hóa phiên, tùy yêu cầu thu hồi và nguy cơ.

Ví dụ SQL minh họa:

```sql
-- Các tham số tenant, chủ thể và điều kiện nghiệp vụ
-- phải được xây dựng từ nguồn đáng tin và kiểm tra chính sách.
UPDATE documents
SET status = :new_status,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND status = :expected_status
  AND version = :expected_version;
```

Nếu số hàng ảnh hưởng bằng 0, không được báo “cập nhật thành công”. Truy vấn chỉ là một phần kiểm soát tính nhất quán, **không tự chứng minh** người dùng được phép đổi trạng thái; quyết định quyền vẫn cần được thực thi theo quy tắc nghiệp vụ.

### 9.1. Batch và streaming

Nếu một API nhận 1.000 ID để xuất hàng loạt, không thể dùng quyết định trên ID đầu tiên cho tất cả. Phải xác định quyền đối với **từng đối tượng** hoặc một tập quyền có phạm vi và điều kiện rõ, đồng thời thiết kế phản ứng khi một phần tài nguyên bị từ chối.

Đối với kết nối dài hoặc luồng dữ liệu liên tục, **không có quy tắc chung phải hỏi PDP trên từng byte hoặc từng gói**. Cần thiết kế mốc kiểm tra theo rủi ro, hạn dùng của quyền/phiên, khả năng thay đổi dữ liệu và yêu cầu thu hồi. Một PEP chỉ kiểm tra lúc mở kết nối nhưng cho phép stream dữ liệu nhạy cảm vô hạn sau khi quyền bị thu hồi có thể không đáp ứng chính sách.

## 10. Fail secure tại PEP khi nguồn quyền hoặc dữ liệu bị lỗi

Tại ranh giới thực thi, tình huống **không xác định** không được xem là **cho phép**. Đồng thời, kiểm soát lỗi cần đủ thông tin để phục hồi khả dụng.

| Tình huống | Lỗi thiết kế thường gặp | Hành vi đúng về bảo mật |
|---|---|---|
| PDP timeout | Nếu không có `DENY` thì cho qua | Không thực thi hành động nhạy cảm; trả lỗi có kiểm soát và cảnh báo |
| PIP thiếu metadata tài nguyên | Tin `tenant_id` do client gửi thay cho metadata | Không suy quyền từ đầu vào không đáng tin; dừng hoặc yêu cầu dữ kiện hợp lệ |
| Token hết hạn/sai audience | Tin vì request đã qua gateway | Không dùng như bằng chứng quyền tại PEP |
| Response PDP thiếu `decision` hoặc chữ ký/kênh sai | Mặc định `ALLOW` để tránh gián đoạn | Từ chối thao tác và ghi lỗi tích hợp |
| Cache quyết định quá thời hạn | Dùng `ALLOW` cũ vì “đã từng được phép” | Kiểm tra tính mới và điều kiện thu hồi; không dùng nếu ngoài chính sách |
| DB/storage lỗi | Báo hoàn tất dù chưa có hành động xác nhận | Phân biệt trạng thái chưa rõ và đã thành công; đối soát khi cần |
| Circuit breaker PDP mở | Bỏ middleware phân quyền để giảm tải | Không vượt PEP; dùng nhánh lỗi an toàn và phục hồi theo kế hoạch |
| Admin muốn sửa dữ liệu khẩn cấp | Mở quyền trực tiếp không kiểm soát | Sử dụng đường khẩn cấp có danh tính, phạm vi, thời hạn, audit và đối soát |

**Không phải mọi fallback đều bị cấm.** Một hệ thống có thể dùng quyết định cache hoặc quyền được ký và có hạn nếu đã được **đánh giá trước**, có giới hạn ngữ cảnh, tính mới, thu hồi và trạng thái an toàn. Nhưng việc tắt PEP hoặc coi `UNKNOWN` là `ALLOW` để giữ uptime không phải giải pháp chịu lỗi hợp lệ cho dữ liệu được bảo vệ.

## 11. Cache quyền và kiểm tra hiệu lực

Complete mediation không buộc PEP gọi PDP qua mạng cho mọi request nếu có thể chứng minh quyết định lưu cache **còn đúng với truy cập hiện tại**. Cache là một phần của chính sách, không phải ngoại lệ tùy tiện.

### 11.1. Cache phải khóa theo yếu tố ảnh hưởng quyết định

Một khóa cache kiểu `userId` là không đủ nếu quyền phụ thuộc vào tài liệu và hành động. Tối thiểu cần xét:

```text
DecisionCacheKey = (
  verified_subject,
  action,
  resource_id,
  relevant_tenant_and_context,
  policy_version,
  relevant_resource_or_membership_version
)
```

Cấu trúc cụ thể tùy hệ thống. Nếu chính sách phụ thuộc vị trí, nhãn phân loại, trạng thái tài nguyên hoặc quan hệ ủy nhiệm, khóa cache hoặc cơ chế vô hiệu hóa phải phản ánh những điều kiện đó.

### 11.2. Chính sách thu hồi và độ tươi

| Câu hỏi | Quyết định cần có |
|---|---|
| Quyền có thể thay đổi khi nào? | Khi đổi nhóm, đổi chủ sở hữu, kết thúc hợp đồng, khóa tài khoản hoặc thay chính sách |
| Hậu quả nếu vẫn dùng `ALLOW` cũ? | Với quyền quản trị hoặc dữ liệu nhạy cảm, có thể không chấp nhận được |
| TTL tối đa là bao lâu? | Chọn theo rủi ro và yêu cầu thu hồi, không chỉ theo hiệu năng |
| Có phát sự kiện invalidation không? | Thiết kế khi event bị mất, chậm hoặc các bản sao cache khác nhau |
| Có được dùng cache khi PDP lỗi? | Chỉ theo chính sách đã thẩm định cho hành động và ngữ cảnh cụ thể |
| Có log được tuổi/version quyết định? | Có tín hiệu phát hiện dữ liệu quyền lỗi thời mà không lộ bí mật |

**Mấu chốt:** “Có hỏi PDP lần đầu” không chứng minh PEP đã bảo đảm complete mediation cho mọi lần truy cập sau. Cần xác định những điều kiện nào có thể thay đổi quyết định và cách phát hiện hoặc chấp nhận độ trễ thay đổi đó.

## 12. Các đường đi vòng thường phá vỡ complete mediation

Kiểm soát ở một handler không có nghĩa hệ thống không còn đường khác:

| Đường đi vòng | Vì sao PEP chuẩn có thể bị bỏ qua? | Phòng vệ cần xem xét |
|---|---|---|
| **Endpoint admin/debug** | Có route khác thao tác trực tiếp với dữ liệu | Hạn hoặc loại route không cần, kiểm tra quản trị riêng, audit |
| **Worker / cron / batch job** | Không đi qua request HTTP công khai | PEP cho job, workload identity, kiểm tra ngữ cảnh và quyền |
| **API nội bộ** | Bỏ qua gateway nhưng được coi là “trusted” | Xác thực service, kiểm tra hành động/đối tượng tại service |
| **DB connection trực tiếp** | Người vận hành hoặc job chạy SQL ngoài API | DB role ít quyền, phân tách nhiệm vụ, kiểm toán, RLS nếu phù hợp |
| **Object storage / CDN URL** | Người dùng tải trực tiếp bằng object key hoặc link | Chính sách storage hoặc capability được giới hạn, thu hồi đúng yêu cầu |
| **Webhook / callback** | Đối tác gửi trạng thái dẫn tới hành động nội bộ | Xác minh nguồn, chữ ký, chống replay và kiểm tra điều kiện chuyển trạng thái |
| **Admin console nhà cung cấp** | Có quyền điều chỉnh storage/IAM không qua workflow ứng dụng | IAM, SoD, JIT, audit độc lập và kiểm soát đường khẩn cấp |
| **Sao lưu / bản sao phân tích** | Dữ liệu được tạo ra ngoài đường đọc chính | Phân quyền kho phụ, giới hạn sao chép, giảm dữ liệu |

**Cách review hiệu quả:** Vẽ mọi đường vào tài nguyên — cả đường được hỗ trợ lẫn đường tồn tại do vận hành — rồi hỏi: “Nếu bỏ qua kiểm tra ở API này, còn đường nào vẫn thực hiện được hành động?”. Nếu câu trả lời là có, đánh giá xem đường đó có PEP và chính sách tương đương hay lớp bảo vệ thích hợp chưa.

### 12.1. Default deny và bề mặt tấn công

Một PEP chỉ có hiệu lực nếu **đường chưa đăng ký/không rõ** không tự được cho phép. Với những thao tác nhạy cảm, có thể áp dụng:

- Định nghĩa route, RPC, handler và job theo **allowlist** có chủ sở hữu và chính sách tương ứng.
- Không tạo một cấu hình wildcard `allow-all` cho dịch vụ mới chỉ vì thiếu metadata.
- Giới hạn đường trực tiếp tới DB, object storage và admin interface.
- Không để cấu hình “bypass kiểm tra quyền khi debug” tồn tại ở production mà không có cơ chế ngoại lệ có kiểm soát.
- Cân nhắc kiểm tra tự động rằng mọi endpoint mới thuộc nhóm cần bảo vệ đều có policy mapping và thử nghiệm tương ứng.

Giảm bề mặt tấn công giúp **giảm số đường phải trung gian hóa quyền**. Đây là cách hỗ trợ complete mediation mà không cố nhồi cùng một middleware vào mọi loại thao tác.

## 13. Phòng vệ chiều sâu: nhiều PEP có thực sự giúp ích?

Một hệ thống có thể sử dụng nhiều lớp:

1. Gateway xác minh danh tính và hạn chế request từ Internet.
2. Application PEP kiểm tra quyền nghiệp vụ theo đối tượng.
3. DB role và chính sách dữ liệu hạn chế truy cập khi một handler có lỗi.
4. Storage policy bảo vệ đường truy cập object trực tiếp.
5. Audit và giám sát phát hiện hành vi bất thường để giới hạn thời gian tác động.

Đây là phòng vệ chiều sâu **khi các lớp giải quyết những điểm thất bại khác nhau**. Ba proxy cùng kiểm tra một cờ `isLoggedIn` không tương đương với quyền theo đối tượng ở API cộng với cô lập storage. Một bug chia sẻ ở nguồn chính sách, một credential admin dùng chung hoặc một header danh tính bị giả mạo có thể phá nhiều lớp cùng lúc (*common-mode failure*).

### 13.1. Bài toán confused deputy

Service A có quyền đọc kho dữ liệu và nhận lệnh từ một chủ thể ít quyền hơn. Nếu A chỉ nhìn danh tính service B đã xác thực mà không xét **ai yêu cầu thao tác và quyền của họ**, A có thể bị dùng như một *confused deputy* để truy cập tài nguyên thay cho người không được phép.

PEP của A cần phân biệt:

- Workload đang gọi là ai và có quyền gọi API này không?
- Ai là chủ thể cuối cùng của hành động? Ngữ cảnh ủy nhiệm có đáng tin không?
- Hành động và tài nguyên có nằm trong phạm vi ủy nhiệm, thời hạn và điều kiện chính sách không?
- Nếu thiếu ngữ cảnh người yêu cầu, tác vụ này là **nhiệm vụ hệ thống độc lập** được chính sách cho phép hay phải từ chối?

Không tự điền `subject=admin` khi request thiếu danh tính, và không tự coi mTLS giữa hai service là giấy phép truy cập toàn bộ dữ liệu.

## 14. Thiết kế PEP dễ kiểm chứng và dễ vận hành

Một điểm thực thi có nhiều điều kiện mà không có hợp đồng rõ ràng dễ sinh lỗi khi nhóm khác thêm handler. Có thể thiết kế một **hợp đồng bảo vệ chung** nhưng giữ quyền kiểm soát gần tài nguyên:

```text
ProtectedOperation:
  authentication: required identity evidence
  subject: verified user / workload / delegated actor
  action: explicit security action
  resource: trusted resource reference
  context: trusted attributes and policy version
  authorization: must return VALID_ALLOW
  execution: exact operation under scoped privilege
  audit: record outcome with no unnecessary sensitive payload

Default:
  no mapping / unknown subject / missing resource / invalid decision
    => do not execute protected operation
```

Đường đi mã giả:

```text
function performProtectedOperation(request, action, resourceId, operation):
    identity = verifiedIdentity(request)
    resource = loadTrustedResource(resourceId)
    if identity is INVALID or resource is UNKNOWN:
        return REJECT

    decision = policyEvaluator.evaluate(identity, action, resource, context())
    if not validateBoundAllow(decision, identity, action, resource, context()):
        auditSecurityResult(decision)
        return REJECT_OR_DEPENDENCY_ERROR

    return operation.executeWithScopedAuthority(resource, identity)
```

Để tránh **check-then-use** cách xa nhau, `operation.executeWithScopedAuthority` có thể cần điều kiện cùng transaction, version hoặc chính sách ở tầng dữ liệu. “Chúng tôi có một hàm `authorize()`” chưa chứng minh đủ nếu code gọi hàm rồi tự thay object ID hoặc thực hiện nhiều hành động khác phạm vi đã duyệt.

### 14.1. Yêu cầu phi chức năng

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| **Khả dụng** | PDP/PIP lỗi ảnh hưởng request nào? Có timeout và phương án phục hồi đã thiết kế không? |
| **Hiệu năng** | Quyết định cục bộ, cache có phạm vi hoặc batch có giúp giảm độ trễ mà không làm quyền quá hạn không? |
| **Tính nhất quán** | Thay đổi quyền, tenant, trạng thái và dữ liệu có đi kèm cơ chế version/invalidation phù hợp không? |
| **Audit** | Có ghi được chủ thể, hành động, tài nguyên, quyết định, phiên bản và nguyên nhân lỗi ở mức cần thiết không? |
| **Quyền riêng tư** | Log có vô tình chứa token, nội dung tài liệu, dữ liệu nhạy cảm hoặc metadata quá rộng không? |
| **Khả năng thay đổi** | Route/tác vụ mới có tự được kiểm soát theo mặc định và phát hiện thiếu policy mapping không? |
| **Khả năng khôi phục** | Khi đường quyết định lỗi, hệ thống có mở quyền hay có chế độ khẩn cấp được kiểm soát? |

PEP không nên âm thầm ghi toàn bộ nội dung tài liệu vào log để “chứng minh đã kiểm tra quyền”; chỉ log những trường giúp kiểm toán và điều tra theo phạm vi đã được duyệt.

## 15. Kiểm thử complete mediation bằng cách chủ động bỏ qua lớp bảo vệ

Thử từng middleware riêng lẻ là chưa đủ. Cần kiểm thử **hành động cuối** để xác nhận dữ liệu có thực sự không bị đọc/sửa ngoài quyền.

| Ca thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Chưa xác thực | Gọi API tài liệu không có bằng chứng danh tính | Không trả dữ liệu |
| Đã xác thực nhưng sai đối tượng | Token tenant A yêu cầu tài liệu tenant B | Không trả nội dung/metadata ngoài quyền |
| Sai hành động | Có `document.read` nhưng thử `document.share` | Không chia sẻ hoặc cấp quyền mới |
| Thay đổi quyền | Người dùng bị thu hồi quyền giữa hai lần đọc | Không tiếp tục phục vụ ngoài chính sách thu hồi |
| Cache stale | PDP lỗi và PEP có `ALLOW` đã quá hạn | Không dùng quyết định quá hạn |
| Gọi service trực tiếp | Đi đường nội bộ bỏ qua gateway | Không vượt qua phân quyền cần thiết tại service |
| Job chạy muộn | Quyền bị thu hồi sau khi job enqueue | Không thực thi hoặc công bố trái chính sách |
| Job giả / replay | Message sửa `tenant`, `resourceId`, chạy trùng | Không tạo tác dụng phụ ngoài phạm vi |
| Object key bị lộ | Tải từ storage/CDN không qua API | Không tải được nếu thiếu capability/quyền tương ứng |
| URL ký hết hạn / bị thu hồi | Dùng lại link cũ | Bị từ chối theo chính sách thời hạn và thu hồi |
| TOCTOU | Đổi chủ sở hữu/trạng thái tài liệu sau kiểm tra | Không cập nhật trái với trạng thái hiện hành |
| Batch | Một ID hợp lệ và một ID ngoài quyền | Không xuất dữ liệu ngoài phạm vi; kết quả partial theo hợp đồng |
| PDP `UNKNOWN/ERROR` | Timeout hoặc trả dữ liệu sai schema | Không thực thi; có tín hiệu vận hành |
| Account DB quá quyền | Dùng credential của API thử DDL/đọc bảng khác | Bị từ chối ở tầng DB |
| Đường quản trị | Gọi API đổi policy/role không có phê duyệt phù hợp | Bị từ chối, có audit |

**Đo kết quả đầu cuối**, không chỉ HTTP status. Một API trả `403` vẫn có thể đã tạo job, gửi event hoặc thay đổi DB trước khi kiểm tra quyền. Bằng chứng cần bao gồm trạng thái DB, object storage, hàng đợi, quyền thực tế và các sự kiện kiểm toán sau thử nghiệm.

### 15.1. Mẫu bất biến để tự động kiểm tra

```text
I1: Mọi đường đọc tài liệu riêng tư phải kiểm tra quyền theo đối tượng.
I2: Quyết định document.read không cho phép document.update/share/delete.
I3: Một job chỉ thực thi nếu có phạm vi được xác minh và còn hợp lệ.
I4: Link tải chỉ dùng trong phạm vi và thời hạn được cấp.
I5: PDP UNKNOWN/ERROR không biến thành quyền truy cập.
I6: Worker/service bị chiếm quyền không thể quản trị mọi dữ liệu/kho.
I7: Thay đổi quyền có tác dụng trong giới hạn thu hồi đã cam kết.
I8: Không có API, CLI, worker hay đường dữ liệu không kiểm soát.
```

Các bất biến cần được điều chỉnh theo yêu cầu và điểm mạnh của cơ chế phân quyền hiện có. Ví dụ, chính sách có thể cho phép một service backup đọc dữ liệu theo một nhiệm vụ hệ thống được phê duyệt, nhưng đó phải là **một hành động và quyền rõ ràng**, không phải đường bypass vô danh.

## 16. Đánh đổi kiến trúc và quyết định ADR

**Bối cảnh:** Một hệ thống SaaS có gateway xác thực token nhưng các API đọc, xuất, chia sẻ và worker dùng nhiều cách diễn giải quyền. Một số URL object không hết hạn; khi PDP lỗi, worker dùng quyết định cũ để tiếp tục.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Tài liệu riêng tư đa tenant, quyền chia sẻ, báo cáo xuất, credential workload |
| **Rủi ro** | API hoặc worker bỏ kiểm tra quyền theo đối tượng; URL trực tiếp, cache và đường nội bộ đi vòng |
| **Bất biến** | Không thực hiện hành động bảo vệ khi thiếu quyết định hợp lệ trong phạm vi chủ thể, hành động, tài nguyên, ngữ cảnh và hiệu lực |
| **Phương án A** | Chỉ kiểm tra quyền tại gateway và giữ `ALLOW` cũ cho mọi handler |
| **Phương án B** | PEP theo thao tác ở API/worker, hợp đồng PDP thống nhất, quyền DB/storage hẹp, link tải giới hạn, fail secure |
| **Quyết định** | Ưu tiên B để bao phủ các đường truy cập và trạng thái quyền thay đổi |
| **Đánh đổi** | Thêm công quản lý policy, cache/invalidation và kiểm thử; có thể tăng độ trễ hoặc tạm giảm khả dụng khi PDP lỗi |
| **Cách giảm chi phí** | Chuẩn hóa hợp đồng quyền, kiểm tra cục bộ khi có bằng chứng hợp lệ, cache được đánh giá theo phạm vi và TTL |
| **Kiểm chứng** | Thử chéo tenant, mọi action, đường trực tiếp, URL lộ, job chạy muộn, cache stale, PDP timeout, DB role |
| **Rủi ro còn lại** | Sai chính sách, bug chung ở thư viện kiểm tra, credential bị lộ hoặc quyền admin ngoài luồng; cần phòng vệ bổ sung |
| **Owner** | Chủ dịch vụ nghiệp vụ, nhóm bảo mật/chính sách, quản trị dữ liệu và vận hành |

Quyết định này **không mặc định** rằng mọi thao tác đều gọi một PDP từ xa. Một implementation gọn với PEP cục bộ và chính sách versioned có thể phù hợp nếu chứng minh được phạm vi, độ tươi, khả năng thu hồi và coverage. Tiêu chí lựa chọn là **mọi đường truy cập được trung gian hóa đúng**, không phải số lượng network hop.

## 17. Bài tập ứng dụng

**Tình huống:** Một nền tảng quản lý học liệu có:

- Gateway xác thực token, rồi chuyển `X-User-Id` và `X-Tenant-Id` tới các service.
- `Material API` kiểm tra quyền với nội dung khi người dùng mở trang.
- `Export Worker` nhận message `{materialId, tenantId, authorized: true}` và xuất tệp sau vài giờ.
- `Object Storage` chứa file xuất; khi job hoàn tất, API trả URL không hết hạn.
- Có endpoint nội bộ `/admin/materials/{id}/publish` chỉ cần gọi từ mạng private.
- Dịch vụ quyền dùng cache theo `userId` nhưng không khóa theo tài liệu và action.

### Yêu cầu

1. Chỉ ra những điểm chưa đạt complete mediation, gồm **cả đường request và đường dữ liệu không đi qua gateway**.
2. Thiết kế lại các PEP: cửa vào, `Material API`, `Export Worker`, đường tải tệp, thao tác publish và quyền kho.
3. Mô tả hợp đồng quyết định truy cập với chủ thể, hành động, đối tượng, tenant và các thuộc tính ảnh hưởng quyền. Giá trị nào phải lấy từ nguồn đáng tin?
4. Nếu người dùng bị thu hồi quyền sau khi gửi job, worker nên xử lý thế nào? Trường hợp nào có thể được phép hoàn tất một tác vụ đã phê duyệt trước?
5. Khi PDP timeout hoặc cache `ALLOW` hết hạn, trạng thái nào giữ được bất biến không rò rỉ dữ liệu?
6. Thiết kế khả năng tải tệp hiệu năng cao bằng capability/link ký nhưng vẫn có giới hạn thời hạn và yêu cầu thu hồi phù hợp.
7. Viết ít nhất **sáu ca thử** chứng minh các quyền không bị vượt qua do gọi service trực tiếp, sửa message, URL lộ hoặc thay đổi quyền.

### Định hướng lời giải

- Gateway chỉ giúp kiểm tra danh tính; quyền tài liệu và hành động phải được đánh giá ở điểm thực thi phù hợp. Không tin header user/tenant từ client nếu không có bằng chứng nguồn.
- Material API phân quyền đúng `material.read`, `material.export`, `material.publish` thay vì dùng một cờ `authenticated`.
- Worker xác minh nguồn job, chủ thể, phạm vi, trạng thái/quyền khi thực thi; không tin `authorized: true` do message có thể bị sửa hoặc lỗi thời.
- File được tạo phải ở kho riêng; quyền tải cần được kiểm tra hoặc được biểu diễn bằng capability có phạm vi/thời hạn phù hợp. Với yêu cầu thu hồi nhanh, thiết kế cơ chế thu hồi chứ không dùng URL dài vô hạn.
- Endpoint publish vẫn cần xác thực danh tính workload/người dùng, phân quyền quản trị và các kiểm soát phê duyệt thích hợp, không dựa riêng vào địa chỉ mạng private.
- Cache quyết định phải liên kết với action, resource và ngữ cảnh quan trọng; `ALLOW` quá hạn hoặc kết quả không xác định không cho phép thực thi.
- Kiểm thử kiểm tra dữ liệu và trạng thái cuối cùng: user A không đọc tài liệu B; role read không publish; job replay không xuất sai phạm vi; endpoint nội bộ bị từ chối khi thiếu quyền; URL hết hạn không tải; PDP timeout không làm rò dữ liệu.

## 18. Checklist trước khi duyệt thiết kế PEP

- [ ] Đã liệt kê mọi tài sản, hành động cần bảo vệ, chủ thể và ranh giới tin cậy?
- [ ] Mọi đường vào dữ liệu (API, worker, DB, object storage, CDN, quản trị, backup) đều có PEP hoặc cơ chế quyền phù hợp?
- [ ] PEP thực sự **chặn được hành động**, không chỉ ẩn nút trên UI hoặc ghi cảnh báo?
- [ ] Danh tính người dùng, workload và quyền theo tài nguyên được phân biệt?
- [ ] Chủ thể, hành động, tài nguyên và ngữ cảnh của quyết định đến từ nguồn có thẩm quyền?
- [ ] Chính sách có nguồn/version rõ và không bị caller tùy ý thay đổi để tự mở quyền?
- [ ] Chỉ `ALLOW` hợp lệ cho đúng ngữ cảnh/hiệu lực mới được thực thi?
- [ ] `DENY/UNKNOWN/ERROR`, timeout, dữ liệu sai schema và cache quá hạn đều dẫn tới trạng thái an toàn?
- [ ] Cache có khóa đủ ngữ cảnh, TTL, chính sách vô hiệu hóa và cam kết thu hồi quyền?
- [ ] Tác vụ bất đồng bộ xác minh lại các điều kiện cần thiết tại thời điểm thực thi?
- [ ] URL ký/capability có phạm vi, thời hạn và cách đáp ứng yêu cầu thu hồi?
- [ ] Batch, streaming, long-running job và các thao tác có tác dụng phụ không tái sử dụng `ALLOW` ngoài phạm vi?
- [ ] Có biện pháp chống TOCTOU, đảm bảo điều kiện thực tế tại thời điểm đọc/ghi?
- [ ] DB role, RLS khi phù hợp, storage policy và service account giữ quyền tối thiểu?
- [ ] Đã kiểm tra các đường nội bộ, admin, debug, break-glass và endpoint mới tạo?
- [ ] Audit đủ điều tra quyết định quyền nhưng không ghi lộ token hoặc dữ liệu nhạy cảm?
- [ ] Đã phân tích lỗi chung giữa nhiều lớp (shared policy, shared credential, header sai)?
- [ ] Đã thử hành vi bị cấm, đường bypass và kết quả thực tế ở DB, queue, storage chứ không chỉ HTTP status?
- [ ] Các đánh đổi khả dụng/hiệu năng, owner, bằng chứng kiểm chứng và rủi ro còn lại đã được ghi trong ADR?

**Điểm cần nhớ:** *Complete mediation* không phải “kiểm tra đăng nhập một lần” hay “bắt mọi request gọi một máy chủ PDP”. Đây là yêu cầu **mọi hành động truy cập tài nguyên đều được trung gian hóa bởi điểm thực thi có thẩm quyền, với quyết định đúng chủ thể, hành động, đối tượng, ngữ cảnh và hiệu lực**. Hãy đặt PEP ở nơi chặn được hành động thực tế, kiểm kê mọi đường đi vòng, xử lý thay đổi quyền và lỗi theo hướng an toàn, rồi dùng phòng vệ chiều sâu và đặc quyền tối thiểu để giảm tác động nếu một lớp bị vượt qua.
