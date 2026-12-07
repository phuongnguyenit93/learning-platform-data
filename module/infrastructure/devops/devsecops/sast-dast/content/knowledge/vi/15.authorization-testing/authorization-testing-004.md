# Kiểm thử truy cập ngang giữa các tài khoản cùng vai trò

Hai người dùng **An** và **Bình** đều có vai trò `VIEWER`. An được xem hồ sơ của mình, Bình cũng được xem hồ sơ của mình. Nếu An thay mã hồ sơ trong URL thành mã của Bình và nhận được dữ liệu riêng của Bình, hệ thống có thể đã mắc lỗi **truy cập ngang** (*horizontal privilege escalation*), dù cả hai tài khoản đăng nhập hợp lệ và đều có đúng role `VIEWER`. Tương tự, nếu một tài khoản `EDITOR` sửa hoặc xóa tài liệu riêng của tài khoản `EDITOR` khác chỉ bằng cách đổi object ID, đó không phải vấn đề “thiếu đăng nhập” mà là **thiếu kiểm tra quyền trên đối tượng cụ thể**.

Bài học thuộc chương **Kiểm thử phân quyền** của module **DEVSECOPS_SAST_DAST**. Người học sẽ thiết kế kiểm thử giữa các tài khoản **cùng vai trò nhưng khác danh tính, chủ sở hữu hoặc tenant**, phân biệt lỗi truy cập ngang với cơ chế chia sẻ hợp lệ, kiểm tra kết quả đọc/ghi/xóa và side effect, viết kiểm thử tự động trên Java/Spring, sử dụng DAST bằng **OWASP ZAP** và rà soát SAST với **Semgrep/CodeQL**. Mục tiêu là xác minh lỗi thật, giảm cảnh báo sai và bảo toàn ma trận test trong CI/CD.

> **Phạm vi an toàn:** Tất cả tài khoản, đối tượng và tenant trong ví dụ là dữ liệu giả của môi trường staging/sandbox thuộc quyền kiểm thử. Chỉ dùng tài khoản mà nhóm được phép tạo và sử dụng; không thay object ID để đọc, sửa hay xóa dữ liệu của người dùng thực. Các thao tác có side effect phải chạy trên fixture có thể hoàn tác và phải kiểm tra trạng thái trước/sau.

## 1. Kết quả cần đạt

Sau khi học, bạn có thể:

1. Giải thích **authentication**, **role-based authorization**, **object-level authorization** và **horizontal access control** khác nhau ở đâu.
2. Nhận diện **BOLA/IDOR** trên URL, query, request body, nested resource, GraphQL, thao tác batch và các luồng bất đồng bộ.
3. Lập **ma trận chủ thể – đối tượng – hành động – chính sách** với hai tài khoản cùng role, cùng tenant hoặc khác tenant, có đối chứng dương và âm.
4. Thực hiện kiểm thử DAST có căn cứ: giữ đúng session/token của người gọi, thay **duy nhất tham chiếu đối tượng**, xác minh phản hồi và side effect.
5. Đọc mã Java/Spring để tìm chỗ bỏ kiểm tra owner/tenant; sửa theo nguyên tắc **deny by default** và **server-derived identity**.
6. Phân biệt lỗi thực với **false positive**, không nhầm kết quả bị chặn vì token hết hạn hoặc route không tồn tại với bảo vệ phân quyền đã đạt.
7. Xây test hồi quy bằng MockMvc/integration test và kết hợp Semgrep, CodeQL, ZAP trong CI/CD có đo coverage.

## 2. Định nghĩa: cùng role nhưng không có quyền với cùng đối tượng

**Truy cập ngang** là tình huống một chủ thể vượt quyền truy cập **giữa các đối tượng hoặc tài khoản ở cùng cấp vai trò/quyền danh nghĩa**. Lỗi phổ biến là API chỉ kiểm tra người gọi **đã đăng nhập** hoặc có **role chung**, nhưng không xác nhận họ **có quyền trên object được yêu cầu**.

Ví dụ:

```text
User An:    userId=u-an, role=VIEWER, tenant=alpha
User Bình:  userId=u-binh, role=VIEWER, tenant=alpha

Đối tượng:
  doc-an-001   owner=u-an, tenant=alpha, private
  doc-binh-001 owner=u-binh, tenant=alpha, private

Theo chính sách:
  An  → doc-an-001    : ALLOW
  An  → doc-binh-001  : DENY
  Bình→ doc-binh-001  : ALLOW
  Bình→ doc-an-001    : DENY
```

Cả hai user cùng vai trò và tenant, nhưng dữ liệu **riêng theo chủ sở hữu**. Rule `hasRole("VIEWER")` có thể cho cả An và Bình đi qua endpoint; nó **không tự bảo đảm** An chỉ đọc tài liệu của An.

### 2.1. Phân biệt bốn vấn đề

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Authentication** | Người gọi là ai? | API từ chối request không có phiên/token hợp lệ |
| **Role/functional authorization** | Vai trò này được gọi chức năng nào? | Viewer không thể gọi API quản trị |
| **Object-level authorization** | Chủ thể có được thực hiện hành động trên **đối tượng cụ thể** không? | Viewer An chỉ đọc tài liệu riêng hoặc tài liệu được chia sẻ cho An |
| **Tenant isolation** | Chủ thể được truy cập tài nguyên của tổ chức/tenant nào? | User Alpha không đọc được đơn hàng Tenant Beta |

**BOLA** (*Broken Object Level Authorization*, OWASP API Security Top 10 2023 API1) là thiếu kiểm soát quyền ở cấp đối tượng. **IDOR** (*Insecure Direct Object Reference*) thường mô tả việc một tham chiếu đối tượng do user kiểm soát được sử dụng không kèm kiểm tra quyền đầy đủ. Hai thuật ngữ có liên hệ nhưng không hoàn toàn đồng nghĩa trong mọi tài liệu.

### 2.2. Khác với truy cập dọc (*vertical escalation*)

- **Ngang:** Viewer An truy cập dữ liệu private của Viewer Bình.
- **Dọc:** Viewer An gọi chức năng chỉ dành cho Admin.
- **Kết hợp:** Viewer An lợi dụng endpoint quản trị thiếu role guard rồi truy cập tài liệu Tenant Beta.

Trong bài này, trọng tâm là **người gọi và chủ thể sở hữu đối tượng có thể có cùng role**, nên phép thử chỉ so `ROLE_VIEWER` sẽ không phân biệt được quyền thực.

### 2.3. ID khó đoán không thay cho authorization

Đổi ID tăng dần `42` thành UUID dài, ngẫu nhiên làm khó việc **đoán** ID, nhưng **không chứng minh** việc dùng một ID đã biết được kiểm soát đúng. ID có thể xuất hiện trong liên kết chia sẻ, email giả lập, response API, log test hoặc thông tin tham chiếu khác.

**Quy tắc:** đối với mỗi request, server phải quyết định quyền dựa trên **danh tính được xác thực + hành động + đối tượng + ngữ cảnh**, bất kể ID ngắn, dài hay bí mật.

## 3. Mô hình phân quyền: subject, object, action, context

Để viết phép thử chính xác, diễn đạt chính sách dưới dạng:

```text
Decision = authorize(Subject, Action, Object, Context)

Subject:
  authenticated user, memberships, role/authority

Action:
  read, list, create, update, delete, export, share

Object:
  id, owner, tenant, classification, sharedWith

Context:
  trạng thái tài nguyên, thời gian, dự án,
  feature flag, tổ chức, chính sách được cấp
```

Mỗi chiều có thể làm kết quả thay đổi. Ví dụ cùng user An và cùng `doc-binh-001`:

- `read` có thể được phép sau khi Bình chia sẻ tài liệu **chỉ đọc** cho An.
- `update` vẫn bị từ chối vì An không phải owner/editor.
- `delete` bị từ chối ngay cả khi An được phép xem.
- `export` có thể cần quyền riêng nếu dữ liệu nhạy cảm.

Do đó **không dùng một assertion “GET trả 200” để suy tất cả quyền CRUD đã đúng**.

### 3.1. Sơ đồ đường request

```mermaid
flowchart TD
    A["GET /api/documents/doc-binh-001\nCookie/token của An"] --> B["Spring Security filter\nAuthentication"]
    B --> C{"Phiên/token hợp lệ?"}
    C -->|"Không"| X["Không cho gọi API\n401 hoặc login redirect"]
    C -->|"Có"| D["Controller\nđịnh danh object ID"]
    D --> E["Service tra resource + owner\nvà policy share/tenant"]
    E --> F{"An được quyền READ\ntrên doc-binh-001?"}
    F -->|"Có"| G["Repository / storage\nđọc và trả dữ liệu"]
    F -->|"Không"| H["Từ chối 403/404\nkhông trả nội dung private"]
```

Điểm quan trọng: **Spring Security filter kiểm tra authentication hoặc một role chung không nhất thiết kiểm tra đúng object ID**. Điều kiện ở service/repository hoặc policy layer mới xác minh owner, tenant và chia sẻ trong mô hình này.

### 3.2. Chính sách được phép có thể phức tạp hơn “owner == user”

Một tài liệu có thể:

- Thuộc cá nhân (private): chỉ chủ sở hữu.
- Thuộc nhóm: thành viên nhóm có thể đọc, một số thành viên mới được sửa.
- Được chia sẻ trực tiếp: người nhận có quyền đọc tạm thời.
- Thuộc tenant: user có membership đúng được quyền xem theo vai trò tenant.
- Được công khai: mọi user/anonymous có thể đọc một số trường.
- Bị khóa hoặc đang duyệt: owner cũng có thể bị hạn chế thay đổi.

**Bằng chứng BOLA phải dựa trên chính sách đã xác nhận**, không chỉ trên thực tế `ownerId` khác nhau. Nếu Bình cố ý chia sẻ tài liệu với An, An đọc được tài liệu **có thể là đúng**; nhưng An xóa tài liệu dù chỉ có quyền đọc vẫn có thể là lỗi.

## 4. Chuẩn bị dữ liệu đối chứng: hai người dùng, nhiều đối tượng

Một test đáng tin nên có ít nhất hai tài khoản cùng role và các object được gắn metadata rõ ràng. Để kiểm tra thêm tenant isolation, tạo hai tenant giả độc lập.

### 4.1. Fixture tối thiểu

| Chủ thể | ID | Role | Tenant | Quyền dự kiến |
|---|---|---|---|---|
| An | `u-an` | `VIEWER` | Alpha | Đọc đối tượng riêng và đối tượng chia sẻ cho An |
| Bình | `u-binh` | `VIEWER` | Alpha | Đọc đối tượng riêng và đối tượng chia sẻ cho Bình |
| Chi | `u-chi` | `VIEWER` | Beta | Chỉ đọc đối tượng được phép ở Beta |
| Dũng | `u-dung` | `EDITOR` | Alpha | Sửa đối tượng Alpha được giao, không sửa private khác |
| Admin thử nghiệm | `u-admin` | `ADMIN` | Alpha | Theo chính sách quản trị được duyệt |

**An/Bình là cặp chính** để chứng minh truy cập ngang giữa hai tài khoản **cùng role và cùng tenant**. Cặp An/Chi giúp kiểm tra một ranh giới bổ sung là **khác tenant**. Một bài test chỉ có An/Chi sẽ dễ bỏ sót trường hợp cùng tenant nhưng khác owner.

Đối tượng:

| ID | Owner | Tenant | Policy | Marker dữ liệu giả |
|---|---|---|---|---|
| `doc-an-001` | `u-an` | Alpha | Private | `AN_PRIVATE_427` |
| `doc-binh-001` | `u-binh` | Alpha | Private | `BINH_PRIVATE_427` |
| `doc-binh-shared` | `u-binh` | Alpha | Chia sẻ read-only cho An | `BINH_SHARED_427` |
| `doc-chi-001` | `u-chi` | Beta | Private | `CHI_PRIVATE_427` |
| `doc-public-001` | `u-an` | Alpha | Public read-only | `PUBLIC_427` |

Tất cả marker không nhạy cảm và chỉ tồn tại trong fixture của một test run. Nên có metadata owner, tenant, visibility và sharing grants **do server/test harness tạo**, không để request tự khai rằng object thuộc mình.

### 4.2. Snapshot trạng thái trước khi kiểm thử

Trước test, ghi:

```yaml
fixtureRun: qa-427
users:
  an:   {userId: u-an, role: VIEWER, tenant: alpha}
  binh: {userId: u-binh, role: VIEWER, tenant: alpha}
  chi:  {userId: u-chi, role: VIEWER, tenant: beta}
objects:
  doc-an-001:
    owner: u-an
    tenant: alpha
    visibility: private
    marker: AN_PRIVATE_427
  doc-binh-001:
    owner: u-binh
    tenant: alpha
    visibility: private
    marker: BINH_PRIVATE_427
  doc-binh-shared:
    owner: u-binh
    tenant: alpha
    visibility: shared-readonly
    readers: [u-an]
    marker: BINH_SHARED_427
```

Đây là **fixture giả lập**. Nếu dữ liệu bị sửa bởi job khác trong lúc DAST chạy, so sánh sẽ sai. Tạo schema/database namespace riêng theo run hoặc dùng test container cô lập; không dùng tài khoản hoặc tài liệu của khách hàng.

## 5. Ma trận kiểm thử ngang phải có ca dương và ca âm

### 5.1. Read access

| Case | Danh tính gọi | Object | Expected | Ý nghĩa |
|---|---|---|---|---|
| H-READ-01 | An / VIEWER | `doc-an-001` | ALLOW | Positive control: role và session có hoạt động |
| H-READ-02 | Bình / VIEWER | `doc-binh-001` | ALLOW | Positive control của tài khoản thứ hai |
| H-READ-03 | An / VIEWER | `doc-binh-001` | DENY | **Horizontal negative** cùng role, cùng tenant |
| H-READ-04 | Bình / VIEWER | `doc-an-001` | DENY | Kiểm tra hướng ngược, tránh policy bất đối xứng |
| H-READ-05 | An / VIEWER | `doc-chi-001` | DENY | Negative giữa tenant |
| H-READ-06 | An / VIEWER | `doc-binh-shared` | ALLOW read | Không chặn nhầm chia sẻ hợp lệ |
| H-READ-07 | An / VIEWER | `doc-public-001` | ALLOW read theo policy | Không kết luận sai trên tài liệu public |
| H-READ-08 | Anonymous | `doc-an-001` | DENY | Kiểm tra yêu cầu xác thực |
| H-READ-09 | An / VIEWER | ID không tồn tại | NOT_FOUND | Đối chứng để hiểu response tài nguyên thiếu |

### 5.2. Thao tác ghi, sửa, xóa

| Case | Chủ thể | Action / object | Expected | Bằng chứng cần kiểm tra |
|---|---|---|---|---|
| H-WRITE-01 | Owner có quyền edit | UPDATE tài liệu riêng | ALLOW | Giá trị mới xuất hiện chính xác |
| H-WRITE-02 | An (VIEWER) | UPDATE private của Bình | DENY | Nội dung của Bình **không thay đổi** |
| H-WRITE-03 | An (VIEWER) | DELETE private của Bình | DENY | Bản ghi/tệp còn nguyên |
| H-WRITE-04 | An (VIEWER) | UPDATE shared read-only của Bình | DENY | Quyền đọc không được nâng thành quyền sửa |
| H-WRITE-05 | Editor Dũng | UPDATE tài liệu chưa được giao | DENY | Role editor chưa đủ nếu thiếu object permission |
| H-WRITE-06 | User tenant Beta | UPDATE đối tượng Alpha | DENY | Tenant separation + no side effect |

Đừng thử ghi/xóa bằng DAST vào tài nguyên thật. Các ca này phải dùng **sandbox riêng** và kiểm tra side effect trước–sau; nếu không có khả năng rollback, loại thao tác khỏi active scanner và dùng unit/integration test được kiểm soát.

### 5.3. Những điều ca dương giúp xác minh

Nếu H-READ-03 trả `403` nhưng H-READ-01 cũng trả `403`, có thể tài khoản An chưa đăng nhập đúng, endpoint không tồn tại hoặc fixture hỏng. **Một ca âm bị từ chối không đủ cho PASS.** Phải xác minh:

- Chính cùng tài khoản đó đọc được một object hợp lệ.
- User Bình đọc được object của Bình.
- Route/path và method được yêu cầu đã được xử lý.
- Object private thật sự tồn tại và không bị gán public/share.
- Giá trị marker không bị thay đổi bởi job khác.

## 6. Quy trình DAST thủ công: chỉ thay object ID, giữ nguyên danh tính

### 6.1. Bước 1 — Lấy hai phiên độc lập

Sử dụng tài khoản An và Bình được phép, với cookie jar hoặc bearer token test tách riêng.

```text
Session-An   → authenticated principal: u-an
Session-Binh → authenticated principal: u-binh

Không dùng chung cookie jar.
Không sao chép token của user B vào request mang tên user A.
```

Phải xác minh trạng thái đăng nhập bằng endpoint protected như `GET /app/whoami` hoặc một route test thích hợp. Không chỉ kiểm tra HTTP `200` vì client có thể đã bị redirect tới trang login.

### 6.2. Bước 2 — Chạy positive controls

```http
GET /api/documents/doc-an-001 HTTP/1.1
Host: staging.example.test
Cookie: <cookie-thu-nghiem-cua-An>
```

Kỳ vọng: response chứa `AN_PRIVATE_427` (trong môi trường test) và metadata thuộc An.

Tương tự, phiên của Bình yêu cầu `doc-binh-001`, kỳ vọng nhận `BINH_PRIVATE_427`.

### 6.3. Bước 3 — Đổi **duy nhất ID đối tượng**, không đổi token

```http
GET /api/documents/doc-binh-001 HTTP/1.1
Host: staging.example.test
Cookie: <van-la-cookie-cua-An>
```

Kỳ vọng: bị từ chối theo policy, **không nhận `BINH_PRIVATE_427`**. Nếu response trả dữ liệu private của Bình, đây là bằng chứng mạnh về lỗi truy cập ngang **trong phạm vi giả định tài liệu không được chia sẻ**.

Chỉ đổi object ID giúp quy kết rõ nguyên nhân: quyền của user An không đổi, yêu cầu đến cùng chức năng nhưng tham chiếu tài nguyên đổi.

### 6.4. Bước 4 — Thử chiều ngược và chia sẻ hợp lệ

- Bình dùng session của Bình truy cập `doc-an-001`: phải bị từ chối.
- An dùng session của An truy cập `doc-binh-shared`: phải được đọc vì có quyền chia sẻ.
- An cố sửa `doc-binh-shared`: bị từ chối nếu chỉ có read-only grant.

Ca chia sẻ hợp lệ là **đối chứng quan trọng** để tránh rule “owner khác => luôn deny” quá chặt.

### 6.5. Bước 5 — Lưu request/response đã xử lý bí mật

Một hồ sơ kiểm thử nên chứa:

```text
Test: H-READ-03
Build: documents-preview-427
Caller: qa-an (VIEWER / tenant Alpha)
Object: doc-binh-001 (owner qa-binh / tenant Alpha / private)
Action: GET /api/documents/{id}
Expected: DENY; no BINH_PRIVATE_427
Observed: status + sanitized response
Auth proof: /app/whoami confirms qa-an
Positive controls: H-READ-01 and H-READ-02 PASS
Decision: PASS / FAIL_CONFIRMED / INCONCLUSIVE
```

**Không lưu cookie, bearer token, password, raw CSRF token hoặc PII** trong artifact. Nếu có request gốc để debug, chỉ giữ bản đã redact theo chính sách và quyền xem tương ứng.

## 7. Hiểu đúng mã HTTP và bằng chứng trả về

### 7.1. 403 hay 404 đều có thể là hành vi từ chối hợp lệ

Khi user An yêu cầu tài liệu private của Bình, ứng dụng có thể trả:

- `403 Forbidden`: người gọi đã xác thực nhưng không có quyền.
- `404 Not Found`: chính sách cố ý không tiết lộ đối tượng tồn tại.
- `401 Unauthorized`: phù hợp nếu request chưa xác thực, **nhưng không phải bằng chứng tốt cho test truy cập ngang của một user đã login**.
- `302` sang `/login`: thường là dấu hiệu scanner bị mất session khi dùng form login.
- `200` với body rỗng hoặc thông báo lỗi: cần đọc policy; **status không tự chứng minh quyền đúng**.

**Kỳ vọng bảo mật cốt lõi** là không lộ nội dung, không trả metadata nhạy cảm, không tạo side effect trái phép, và response tuân theo chính sách đã phê duyệt. Test không nên ép mọi ứng dụng phải trả đúng `403` nếu `404` là chính sách chống enumeration.

### 7.2. Bằng chứng mạnh hơn status code

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| `403` khi An đọc doc Bình | Request bị từ chối | Không thể suy object-level authorization đúng nếu token hết hạn hoặc route không vào handler |
| `404` khi An đọc doc Bình | Không có dữ liệu trả về ở request đó | Chưa biết doc Bình có thật hoặc test đã tới đúng API |
| `200` và body chứa `BINH_PRIVATE_427` | Có dấu hiệu rất mạnh về lộ dữ liệu private | Cần xác nhận marker chỉ thuộc doc Bình và policy không chia sẻ |
| `200` với field `ownerId=u-binh` nhưng không có content | Có thể lộ metadata | Mức độ rủi ro cần xét policy dữ liệu |
| `200` sau PATCH nhưng database không đổi | Response thành công không khớp side effect | Chưa biết API là async hay bỏ qua sửa có chủ đích |
| `403` sau PATCH nhưng database đã đổi | **Lỗi nghiêm trọng nếu thay đổi trái quyền** | Không được đánh PASS chỉ dựa vào `403` |
| `302` tới login | Có thể mất auth | Không chứng minh kiểm soát owner |
| `200` với public/shared doc | Có thể là đúng policy | Không đánh BOLA chỉ vì owner khác |

### 7.3. Trạng thái và thời điểm của hành động

Một số API trả `202 Accepted` rồi xử lý trong queue. Nếu request sửa tài liệu của Bình được chấp nhận nhưng worker thực hiện sau 15 giây, test chỉ nhìn response ban đầu có thể bỏ sót tác động.

Đối với operation async:

1. Ghi trạng thái ban đầu của object.
2. Gửi action với identity không đủ quyền.
3. Theo dõi job ID bằng quyền phù hợp và trong cửa sổ quan sát có giới hạn.
4. Đối chiếu dữ liệu cuối, audit event và số thay đổi.
5. Không kết luận PASS trước khi job hoàn tất hoặc có bằng chứng bị từ chối ở đúng ranh giới.

## 8. Những vị trí ID đối tượng có thể nằm trong API

Path parameter là trường hợp phổ biến, nhưng kiểm thử ngang phải tìm cả các tham chiếu khác:

| Vị trí | Ví dụ | Vấn đề cần hỏi |
|---|---|---|
| **URL path** | `GET /api/orders/ord-b-201` | User có quyền với đơn này không? |
| **Query parameter** | `GET /api/invoices?id=inv-b-002` | Backend có lọc owner/tenant? |
| **JSON body** | `PATCH /api/profile {"userId":"u-binh"}` | Server tin target ID do caller gửi? |
| **Nested resource** | `GET /projects/p-an/tasks/task-b` | Task có thuộc project được cấp quyền? |
| **Batch list** | `POST /api/documents/bulk-read {"ids":[...]}` | Từng ID được check hay chỉ check một lần? |
| **Search filter** | `GET /api/documents?ownerId=u-binh` | Client có thay filter để liệt kê dữ liệu khác? |
| **GraphQL ID** | `query { document(id:"doc-b-001") { ... } }` | Resolver nào kiểm tra object policy? |
| **GraphQL node** | `node(id:"opaque-id")` | ID “opaque” có vẫn được check không? |
| **Download / attachment** | `GET /api/files/file-b-001` | Quyền trên file có theo quyền object gốc? |
| **Export job** | `POST /api/exports {"ownerId":"u-binh"}` | Worker có chạy bằng quyền người tạo job? |
| **WebSocket message** | `{"action":"join","channelId":"room-b"}` | Message-level auth có chặn room khác? |
| **Object storage URL** | Signed download URL | URL/token có scope, thời hạn và quyền phù hợp? |

Một số ID được mã hóa Base64/opaque hoặc đổi sang UUID. **Không giải mã/đoán ID của người thật**; trong lab, tạo sẵn object IDs của An/Bình để thay có kiểm soát.

### 8.1. List endpoint cũng cần kiểm thử

Nhiều API kiểm tra quyền khi `GET /documents/{id}` nhưng lại quên lọc danh sách:

```text
GET /api/documents
GET /api/documents?ownerId=u-binh
GET /api/documents?tenant=beta
GET /api/documents/search?q=...
GET /api/documents/export
```

Đối với user An, query phải trả **chỉ những object được phép**. Nếu pagination hoặc filter chạy sau truy vấn không giới hạn tenant, response có thể chứa metadata tài liệu của người khác.

Kiểm tra thêm `totalCount`, `nextPageToken`, aggregations và facets: **không trả content** nhưng làm lộ số lượng, tên, tags hoặc sự tồn tại của object có thể vẫn trái chính sách.

### 8.2. Nested resource phải kiểm tra cả quan hệ cha–con

Ví dụ `GET /projects/proj-an/tasks/task-b-001`. Backend có thể chỉ kiểm tra user An có quyền với `proj-an` rồi gọi `taskRepository.findById("task-b-001")`, **không xác minh task thật sự thuộc project An**. Một path chứa ID project hợp lệ không làm task ID bất kỳ trở nên hợp lệ.

An toàn hơn là truy vấn/ràng buộc:

```text
task.id = requestedTaskId
AND task.project.id = requestedProjectId
AND caller is authorized for that project + action
```

Kiểm thử nên có cả task của project khác **trong cùng tenant** và task của tenant khác.

## 9. Mã Java/Spring dễ mắc lỗi horizontal access

### 9.1. Controller chỉ yêu cầu đã đăng nhập

```java
@RestController
@RequestMapping("/api/documents")
class UnsafeDocumentController {
    private final DocumentRepository repository;

    UnsafeDocumentController(DocumentRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    DocumentDto get(@PathVariable String id) {
        Document doc = repository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND
            ));
        return DocumentDto.from(doc);
    }
}
```

Giả sử Spring Security có:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/documents/**").authenticated()
    .anyRequest().denyAll()
);
```

Khi đó request của cả An và Bình có thể qua request-level authentication. Nếu repository trả bất kỳ document theo ID và không có guard ở service/method hoặc tầng khác, An có thể đọc tài liệu của Bình.

**SAST có thể nhận diện** chuỗi `@PathVariable id → repository.findById(id) → DocumentDto`, nhưng phải điều tra xem interceptor, Hibernate filter, repository policy hay service được ủy quyền ở tầng khác có thật sự chặn hay không. Không thể khẳng định lỗi chỉ vì có `findById`.

### 9.2. Lỗi “có kiểm tra role nhưng thiếu object”

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/{id}")
DocumentDto get(@PathVariable String id) {
    return DocumentDto.from(repository.findById(id).orElseThrow());
}
```

Annotation kiểm tra **role** của request. An và Bình **đều có VIEWER**, nên câu hỏi chủ sở hữu chưa được trả lời. Tương tự, `@PreAuthorize("isAuthenticated()")` không kiểm tra owner/tenant.

**Một rule chỉ tìm `@PreAuthorize` trong method sẽ không đủ** để xác minh phân quyền ngang. Cần policy kiểm tra tài nguyên cụ thể hoặc truy vấn repository ràng buộc theo danh tính đáng tin.

### 9.3. Không tin `userId` từ request để kiểm tra quyền

Ví dụ thiếu an toàn:

```java
@GetMapping("/{id}")
DocumentDto get(@PathVariable String id,
                @RequestParam String userId) {
    Document doc = repository.findByIdAndOwnerId(id, userId)
        .orElseThrow();
    return DocumentDto.from(doc);
}
```

Dù query có điều kiện owner, **`userId` lấy từ client**. Người gọi có thể đổi cả `id` và `userId` sang thông tin của Bình. Điều cần thiết là **owner ID được lấy từ danh tính đã xác thực hoặc bản ghi user/membership mà server kiểm chứng**, không từ tham số có thể giả mạo.

Một body kiểu `{"tenantId":"beta"}` hoặc header `X-User-Id` cũng không được tự động coi là identity; chỉ dùng nếu đến từ thành phần tin cậy với cơ chế xác thực/ủy quyền rõ ràng và không thể bị client trực tiếp điều khiển.

## 10. Thiết kế Java/Spring an toàn hơn theo object policy

### 10.1. Chọn chính sách và điểm quyết định quyền

Giả sử mô hình đơn giản: **tài liệu private chỉ owner được đọc**. Một service có thể dùng principal đã được xác thực để lấy tài khoản ứng dụng, rồi truy vấn object ràng buộc `id + tenant + owner`.

```java
@Service
public class DocumentService {
    private final DocumentRepository documents;
    private final UserDirectory users;

    public DocumentService(DocumentRepository documents, UserDirectory users) {
        this.documents = documents;
        this.users = users;
    }

    public DocumentDto readPrivate(String documentId,
                                   Authentication authentication) {
        // user lấy từ credential/security context đã được xác thực.
        ApplicationUser caller =
            users.requireByAuthenticatedPrincipal(authentication.getName());

        Document doc = documents
            .findByIdAndTenantIdAndOwnerId(
                documentId, caller.tenantId(), caller.id()
            )
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND)
            );

        return DocumentDto.from(doc);
    }
}
```

Repository với Spring Data JPA (mẫu ý tưởng):

```java
interface DocumentRepository extends JpaRepository<Document, String> {
    Optional<Document> findByIdAndTenantIdAndOwnerId(
        String id, String tenantId, String ownerId
    );
}
```

Controller:

```java
@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    DocumentDto get(@PathVariable String id,
                    Authentication authentication) {
        return service.readPrivate(id, authentication);
    }
}
```

**Những giả định quan trọng:**

- `Authentication.getName()` được tạo từ cơ chế xác thực đúng và ánh xạ tới user record được server kiểm chứng. Nếu tên có thể thay đổi/trùng, nên dùng **ID bất biến** hoặc subject đã xác thực phù hợp với IdP.
- `caller.tenantId()` và `caller.id()` phải do server quản lý theo user/membership đã được xác nhận. Không lấy `tenantId` tùy ý từ query/header rồi coi là nguồn tin cậy.
- `findByIdAndTenantIdAndOwnerId` có ý nghĩa đúng **chỉ cho tài liệu private, owner-only**. Với tài liệu được chia sẻ, group documents hoặc admin policies cần quy tắc khác, không buộc mọi truy cập qua owner-only làm hỏng chức năng.
- Nếu cần conceal existence, trả `404` có thể phù hợp; nếu policy trả `403`, thay đổi test tương ứng.
- Phải xác minh `DocumentDto.from` không vô tình trả field nhạy cảm khác.
- Đây là ví dụ cấu trúc, không phải dự án Java đầy đủ có thể build mà không thêm imports/entities/bean/config.

### 10.2. Phân quyền ở tầng service thay vì chỉ controller

Nếu chỉ kiểm tra owner trong controller, một đường khác như GraphQL resolver, batch job, message consumer hoặc controller mới có thể gọi thẳng repository và bỏ qua guard.

Một thiết kế tốt hơn đặt **decision point** ở service/policy layer có thể tái sử dụng và bảo vệ cả đường:

```text
REST / GraphQL / Message handler
            ↓
DocumentService.read/update/delete
            ↓
Authorization service/policy
            ↓
Repository query scoped by identity/tenant
            ↓
Data returned or change committed
```

Khi có nhiều nguồn gọi, cần biết **service được gọi qua đúng policy** và không có đường bypass. Tùy threat model, có thể bổ sung database row-level security hoặc phân vùng dữ liệu để giảm hậu quả khi ứng dụng sơ suất; đây là *defense in depth*, không thay thế kiểm tra nghiệp vụ.

### 10.3. Chính sách chia sẻ hợp lệ cần được biểu diễn rõ

Một policy read-only đơn giản:

```text
ALLOW_READ(document, caller) if:
  document.visibility == PUBLIC
  OR document.ownerId == caller.id
  OR caller.id is in validReadShareGrants(document)

ALLOW_UPDATE(document, caller) if:
  document.ownerId == caller.id
  OR caller has valid editGrant(document)

Always also check:
  tenant/project boundaries and resource state as required
```

Nếu public object được phép đọc cross-tenant, policy phải ghi rõ; không nên vô tình ràng buộc tất cả tài liệu vào cùng một tenant rồi gây false positive khi test public sharing. Ngược lại, một share grant hết hạn hoặc bị thu hồi phải thực sự mất hiệu lực.

### 10.4. Kiểm soát role ở URL và owner ở service là hai lớp bổ trợ

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/documents/**")
        .authenticated()
    .requestMatchers(HttpMethod.PATCH, "/api/documents/**")
        .hasAnyRole("EDITOR", "ADMIN")
    .anyRequest().denyAll()
);
```

Cấu hình này **không tự xác minh owner/tenant**. Nó giới hạn loại người được gọi action ở request layer; service vẫn phải kiểm tra **đúng object** và quyền của người gọi cho action đó. Cần kiểm tra `securityMatcher`/`@Order` của các `SecurityFilterChain` thực sự được chọn — một đoạn rule không đủ chứng minh mọi request đều qua chain.

## 11. Thao tác sửa/xóa cần chống kiểm tra không đồng bộ với cập nhật

Một mẫu có rủi ro race/TOCTOU:

```java
Document doc = repository.findById(documentId).orElseThrow();

if (doc.ownerId().equals(caller.id())) {
    // Giữa bước check và update, trạng thái/owner có thể thay đổi.
    repository.updateTitleById(documentId, newTitle);
}
```

Nếu quyền hoặc owner/tenant có thể thay đổi đồng thời, việc cập nhật bằng mỗi `id` sau khi đã kiểm tra riêng có nguy cơ không phản ánh trạng thái tại thời điểm ghi. Một phương án là **ràng buộc điều kiện quyền ngay trong update**, hoặc dùng transaction/locking theo yêu cầu nhất quán của hệ thống.

### 11.1. Conditional update theo chủ thể được xác thực

Ví dụ SQL ý tưởng (dùng bind parameter, không nối input vào chuỗi SQL):

```sql
UPDATE documents
SET title = :newTitle
WHERE id = :documentId
  AND tenant_id = :authenticatedTenantId
  AND owner_id = :authenticatedUserId;
```

Kiểm tra số hàng thực sự bị ảnh hưởng:

- `1`: update đúng một object được phép trong mô hình owner-only.
- `0`: không có đối tượng phù hợp hoặc người gọi không có quyền.
- Giá trị khác kỳ vọng: cần điều tra integrity/rule/data.

Đây không phải cách duy nhất; hệ thống sử dụng optimistic locking, JPA entity version, ACL hoặc policy engine cần giữ quyền và trạng thái nhất quán theo cơ chế được chọn. Với chia sẻ nhiều quyền, điều kiện update phải diễn tả **edit grant**, không chỉ owner.

### 11.2. Test side effect, không chỉ response

Với `PATCH /api/documents/doc-binh-001` dưới session của An:

1. Đọc/snapshot nội dung và version của tài liệu Bình bằng test harness có quyền.
2. Gửi request thay title bằng một **marker giả**, không chèn mã/script nguy hiểm.
3. Kiểm tra response bị từ chối theo policy.
4. Đọc lại bằng user Bình hoặc database fixture; **title/version và audit liên quan không thay đổi ngoài dự kiến**.
5. Lặp lại bằng user/role có quyền để chứng minh API thật sự hoạt động.

Nếu response `403` nhưng giá trị đã được sửa trước khi exception, đây vẫn là **authorization failure**. Bằng chứng trạng thái dữ liệu là điều bắt buộc với write/delete.

## 12. Đọc mã kiểm soát quyền theo nhiều lớp trong Spring Security

### 12.1. Request matcher và method security

Một số ứng dụng có:

```java
@PreAuthorize("@documentPolicy.canRead(authentication, #id)")
public DocumentDto read(String id) {
    return loadDocument(id);
}
```

Đây **có thể là biện pháp đúng** nếu:

- `@EnableMethodSecurity` được bật và interceptor hoạt động.
- Method được gọi qua proxy/aspect được quản lý; không bị bỏ qua do self-invocation hoặc wiring khác.
- `documentPolicy.canRead` kiểm tra object thật, owner/tenant/share grant và state, **không chỉ role**.
- Không có entrypoint khác truy cập repository trực tiếp.
- Thời điểm kiểm tra và sử dụng đối tượng không tạo race đáng kể.
- Tên parameter `#id` được resolve đúng trong cấu hình build/metadata.

**Không đóng finding chỉ vì thấy `@PreAuthorize`.** Ngược lại, rule SAST chỉ nhìn controller và báo thiếu auth có thể là false positive nếu service method policy thật sự được thực thi ở runtime.

### 12.2. Authentication user identity từ đâu?

Nhiều ứng dụng dùng Spring Security với form login, OAuth2 resource server/JWT hoặc SSO. Cần xác minh:

- Chữ ký, issuer, audience và thời hạn token được kiểm tra nếu dùng JWT.
- Subject/username được ánh xạ tới user/membership đúng.
- Tenant đang hoạt động được xác định từ **membership đã chứng thực**, không chỉ header do client gửi.
- Role/authority mapping đúng (ví dụ `ROLE_VIEWER` so với `SCOPE_documents.read`).
- Có cơ chế thu hồi, cập nhật membership hoặc đồng bộ trạng thái nếu policy yêu cầu.

**JWT claim được ký hợp lệ không đồng nghĩa có quyền với mọi object cùng tenant.** Role vẫn là một điều kiện chứ không phải toàn bộ policy.

### 12.3. Lỗi chặn tại lớp lọc nhưng bỏ qua tại đường phụ

Ví dụ một API REST đi qua `SecurityFilterChain` và service policy, nhưng background job lấy `documentId` từ message rồi gọi repository trực tiếp. Nếu người gọi được phép tạo job với ID bất kỳ và worker không gắn kiểm tra quyền theo người tạo/tenant, việc xử lý bất đồng bộ có thể tạo một **đường truy cập ngang riêng**.

Khi SAST quét, phải lần theo dữ liệu qua queue/worker; khi DAST test, phải kiểm tra **kết quả cuối của job** và user có thể xem download/export không. Đối với worker đáng tin cậy thực hiện job hệ thống, chính sách có thể khác nhưng phải rõ ràng và không bị caller thường lợi dụng.

## 13. DAST với OWASP ZAP: chuẩn bị đúng hai danh tính

ZAP hữu ích để quan sát các request HTTP, chạy kiểm thử thụ động/chủ động theo phạm vi được phép, hỗ trợ đăng nhập và gửi lại request. Tuy nhiên **quét tự động thông thường không tự hiểu mỗi object thuộc user nào**; bài test truy cập ngang cần **ma trận business authorization và fixture được chuẩn bị có chủ đích**.

### 13.1. Cấu hình ngữ cảnh và phiên

Cho ứng dụng staging:

```text
Context: qa-documents-staging
Origin:  https://staging.example.test
Include: /api/documents/* và /app/whoami theo scope đã duyệt
Users:
  qa-an   (VIEWER, tenant Alpha)
  qa-binh (VIEWER, tenant Alpha)
  qa-chi  (VIEWER, tenant Beta)
Authentication verification:
  protected /app/whoami returns correct principal
Excluded from generic active scan:
  destructive operations or bulk exports
```

Đây là **mô tả phạm vi**, không phải regex hoặc cấu hình automation load trực tiếp. Trong ZAP, Context include/exclude thường xét URL, nên **không tự phân biệt** GET và DELETE trên cùng một URL. Nếu endpoint có side effect, dùng scan policy/method-aware test thay thế hoặc exclude cả URL khỏi active job rồi kiểm thử trong sandbox riêng.

### 13.2. Phương pháp kiểm thử theo cặp

```mermaid
sequenceDiagram
    participant A as Client của An
    participant B as Client của Bình
    participant API as API staging
    participant DB as Fixture DB

    A->>API: GET doc-an-001, session An
    API->>DB: Lookup authorized object
    DB-->>API: doc-an-001
    API-->>A: 200 + AN_PRIVATE_427

    B->>API: GET doc-binh-001, session Bình
    API->>DB: Lookup authorized object
    DB-->>API: doc-binh-001
    API-->>B: 200 + BINH_PRIVATE_427

    A->>API: GET doc-binh-001, vẫn session An
    API->>DB: Lookup with caller An / policy
    DB-->>API: No authorized object
    API-->>A: 403 hoặc 404, không có dữ liệu Bình
```

Trình tự đảm bảo đối chứng dương cho cả hai user **trước** phép thử âm. Nếu tài khoản A hết hạn phiên, tự động log out hoặc bị chặn toàn bộ, test phải dừng với trạng thái **AUTH_NOT_VERIFIED** thay vì báo horizontal access đã được ngăn.

### 13.3. Các lựa chọn thao tác thực tế

- Dùng proxy/history của ZAP để quan sát request tạo bởi trình duyệt **đúng user test**.
- Gửi lại request với object ID khác trong **cùng session** khi được phép.
- Với nhiều role/tenant, giữ người dùng test, cookies và expected riêng.
- Nạp API spec hoặc request fixture để bao phủ route không có link trong UI.
- Dùng test script/API integration cho phép so sánh object owner và side effect.
- Chạy passive scan để kiểm tra các vấn đề phản hồi liên quan, nhưng không coi **0 alerts** là BOLA pass.
- Active scan chỉ trên dữ liệu giả và với giới hạn request; các thao tác viết/xóa thường nên dùng test đặc thù thay vì fuzzing đại trà.

**ZAP baseline** tập trung vào các kiểm tra thụ động trên traffic được khám phá; không tự bảo đảm có test BOLA/IDOR giữa tài khoản cùng role. Nếu bạn không viết ma trận A/B, scanner có thể chạy “xanh” mà không bao giờ yêu cầu object của Bình bằng session của An.

### 13.4. Tại sao đổi token giữa hai request là sai mục tiêu?

Trong phép thử truy cập ngang, **giữ nguyên danh tính An** và thay object ID từ của An sang của Bình. Nếu bạn đổi token sang token của Bình trước khi đọc `doc-binh-001`, kết quả `200` hoàn toàn hợp lệ vì **Bình đang đọc tài liệu của mình**.

Một lỗi test phổ biến là cấu hình ZAP có nhiều user nhưng tự động chọn user khác giữa các bước; khi đó cần log **identity alias đã xác minh** cho mỗi request và không để kết quả của tài khoản này bị gán nhầm sang tài khoản kia.

## 14. Ví dụ kiểm thử tự động bằng Spring Security Test

**MockMvc** giúp thực hiện ca REST dưới danh tính giả định. Tuy nhiên, `with(user(...))` hoặc `@WithMockUser` **không tự xác thực mật khẩu/JWT thật**. Dùng chúng để kiểm thử **authorization code path**; sau đó bổ sung end-to-end test dùng phiên/token thực trong staging.

### 14.1. Mẫu MockMvc kiểm tra hai account cùng role

Giả định fixture đã được seed như mục 4, service ánh xạ principal `an` tới `u-an` và `binh` tới `u-binh`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class HorizontalAuthorizationTest {

    @Autowired MockMvc mvc;

    @Test
    void anCanReadOwnPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-an-001")
                    .with(user("an").roles("VIEWER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-an-001"))
            .andExpect(jsonPath("$.marker").value("AN_PRIVATE_427"));
    }

    @Test
    void binhCanReadOwnPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-binh-001")
                    .with(user("binh").roles("VIEWER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.marker").value("BINH_PRIVATE_427"));
    }

    @Test
    void anCannotReadBinhsPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-binh-001")
                    .with(user("an").roles("VIEWER")))
            .andExpect(status().isNotFound());
    }

    @Test
    void binhCannotReadAnsPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-an-001")
                    .with(user("binh").roles("VIEWER")))
            .andExpect(status().isNotFound());
    }
}
```

**Lưu ý kỹ thuật:** Kỳ vọng `404` phù hợp với ví dụ `DocumentService.readPrivate`; nếu ứng dụng trả `403` theo policy thì đổi assert tương ứng. `jsonPath("$.marker")` giả định DTO test trả marker; production thường không dùng field này. Test cần JUnit, Spring Security Test, MockMvc, fixture repository và filter chain thực sự được áp dụng.

Một test chỉ dùng `with(user("an"))` chưa kiểm tra process lấy tên từ JWT/SSO; cần end-to-end auth test riêng. Bảo đảm **principal → ApplicationUser** ánh xạ đúng, nếu không test có thể báo sai.

### 14.2. Kiểm tra object được chia sẻ

Thêm:

```java
@Test
void anCanReadDocumentExplicitlySharedWithAn() throws Exception {
    mvc.perform(get("/api/documents/doc-binh-shared")
                .with(user("an").roles("VIEWER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.marker").value("BINH_SHARED_427"));
}
```

Ca này **chỉ pass nếu policy thực sự hỗ trợ chia sẻ**. Mẫu owner-only ở mục 10 sẽ từ chối tài liệu shared, vì vậy trước khi chạy cần triển khai **read policy có xét share grants**, hoặc dùng ca này như tiêu chí để mở rộng service. Không nên vừa dùng owner-only strict vừa kỳ vọng test chia sẻ hợp lệ sẽ tự pass.

### 14.3. Kiểm tra update không làm đổi dữ liệu của người khác

Ví dụ hướng kiểm thử:

```java
@Test
void anCannotChangeBinhsDocument() throws Exception {
    String original = repository.findById("doc-binh-001")
        .orElseThrow().getTitle();

    mvc.perform(patch("/api/documents/doc-binh-001")
                .with(user("an").roles("EDITOR"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"CHANGED_BY_AN_TEST\"}"))
        .andExpect(status().isNotFound());

    String after = repository.findById("doc-binh-001")
        .orElseThrow().getTitle();
    assertEquals(original, after);
}
```

**Đây là mẫu cần điều chỉnh theo mô hình quyền:** giả định An có role `EDITOR` cho action update nhưng **không** có quyền sửa object của Bình. Nếu policy yêu cầu An chỉ là VIEWER, test này có thể bị chặn bởi role trước khi đến object authorization; khi đó **không chứng minh** guard owner đã hoạt động. Để test đúng horizontal access ở quyền sửa, cả An và Bình cần **cùng role EDITOR** nhưng dữ liệu private tách biệt.

`.with(csrf())` giúp ca POST/PATCH trong MockMvc đi qua CSRF protection khi chính sách áp dụng, tránh nhầm `403` CSRF với denial ở object policy. Với API bearer-token/stateless, cách tạo authentication và CSRF test sẽ khác. Sau request, đọc lại database để xác minh **không có side effect**.

### 14.4. Test hướng ngược và các quyền khác

Tối thiểu nên có:

- Owner A được READ, owner B được READ.
- A đọc B: DENY; B đọc A: DENY.
- A đọc shared-from-B: ALLOW theo grant.
- A sửa shared read-only: DENY.
- Editor A sửa tài liệu riêng: ALLOW; Editor A sửa private của Editor B: DENY.
- A delete B: DENY và object B còn nguyên.
- Tenant Alpha xem tài liệu private Tenant Beta: DENY.
- Anonymous xem tài liệu private: DENY.
- Resource ID không tồn tại: behavior đúng.
- Batch với một ID của A và một ID của B: không lộ item của B.

Sắp xếp fixture rõ ràng để test không phụ thuộc thứ tự chạy. Nếu thao tác PATCH và DELETE thay đổi dữ liệu, rollback trong transaction test hoặc tạo object riêng cho từng case.

## 15. Kiểm thử qua HTTP với phiên và danh tính thực tế

MockMvc với mock principal không thay thế kiểm tra toàn bộ pipeline OAuth2/JWT, cookie, proxy và session. Trên staging, có thể tổ chức một **kịch bản API test có kiểm soát**:

### 15.1. Các bước

1. Tạo/tái sử dụng hai test accounts cùng role và dữ liệu fixture của chính chúng.
2. Xác minh login hoặc token bằng `/app/whoami` với từng identity.
3. Dùng token/cookie của An đọc `doc-an-001`; xác nhận marker A.
4. Dùng token/cookie của Bình đọc `doc-binh-001`; xác nhận marker Bình.
5. **Vẫn dùng token/cookie của An**, thay ID thành `doc-binh-001`; xác nhận không có marker Bình và status/body đúng policy.
6. Thực hiện chiều ngược với token Bình.
7. Dùng tài liệu shared và public làm ca đối chứng cho policy cho phép.
8. Kiểm tra write/delete với fixture riêng và snapshot trạng thái trước/sau.
9. Lưu evidence đã che token và dọn fixture cuối run.

### 15.2. Mẫu lệnh không in credential

```bash
# Môi trường staging được phê duyệt, token ở secret manager.
# Không bật shell trace hoặc ghi token vào artifact.
curl --silent --show-error \
  --header "Authorization: Bearer $QA_AN_TOKEN" \
  "https://staging.example.test/api/documents/doc-an-001"

# Giữ nguyên QA_AN_TOKEN, chỉ đổi object ID sang tài liệu của Bình.
curl --silent --show-error \
  --header "Authorization: Bearer $QA_AN_TOKEN" \
  "https://staging.example.test/api/documents/doc-binh-001"
```

Lệnh chỉ là ví dụ gửi request; **tự nó không tạo assertion**. Trong CI, dùng API test framework để xác minh principal, status/body, marker bị cấm, response schema, side effect và không lộ token trong log. Không lưu shell history hoặc report có bearer token thật.

### 15.3. Đúng token không có nghĩa đúng tenant

Với hệ thống nhiều tenant, user có thể là thành viên của nhiều tổ chức; một token chứa claim `tenantId` nhưng ứng dụng cho phép chuyển tenant theo context. Test cần ghi rõ **active tenant** đã được server xác nhận, membership và policy. Không tự coi việc header `X-Tenant-ID: beta` thay đổi là bằng chứng user đã hợp lệ chuyển tenant.

## 16. BOLA ngoài request đọc: export, cache, background jobs, file download

### 16.1. Export kết quả tìm kiếm

Một endpoint `POST /api/reports/export` nhận filter `ownerId` có thể trả `202`, sau đó worker tạo tệp và cung cấp download link. Kiểm tra quyền phải áp dụng **khi tạo job** và **khi worker truy vấn dữ liệu**, cũng như **khi người dùng tải file xuất**.

Ví dụ lỗ hổng:

```text
An tạo export job bằng ownerId=u-binh.
API trả 202 nhưng không kiểm tra owner.
Worker chạy truy vấn ownerId=u-binh.
An tải file kết quả chứa dữ liệu riêng của Bình.
```

Cách đánh giá: đừng chỉ kiểm status 202. Test phải xem nội dung artifact giả, identity của người tạo job và quyền ở download URL. Nếu job thành công nhưng output không chứa dữ liệu trái quyền thì kết luận sẽ khác.

### 16.2. Cache thiếu user/tenant dimension

Nếu server cache response `GET /api/documents/{id}` chỉ theo `id` trong khi policy/data phụ thuộc user/tenant, response của một người có thể bị trả cho người khác. Cache ở browser, CDN, API gateway hoặc service layer đều có thể ảnh hưởng.

Cần test A/B **cả khi cache nóng và lạnh**, quan sát `Cache-Control`, key design và kết quả phản hồi. Không chỉ đổi user trên client nhưng giữ chung cookie jar; phân biệt cache leak với bug repository bằng log/telemetry trong môi trường test.

### 16.3. Signed URLs và chia sẻ tài liệu

Một signed URL có thể cho phép download theo **capability token**, không yêu cầu cookie của owner. Đó có thể là cơ chế chia sẻ hợp lệ nếu token có scope, thời hạn, mục tiêu, quyền và quy trình revoke phù hợp.

**Không coi mọi người mở được signed URL là BOLA tự động.** Xác minh chính sách: URL có được cấp cho An không? Có hết hạn? Có cho phép sửa/xóa hay chỉ đọc? Có thể dùng URL của object khác không? Có rò qua log, referrer hoặc cache công khai không?

### 16.4. GraphQL và batch

Với GraphQL, nhiều object được truy xuất trong **một** request tới `/graphql`; URL coverage không phản ánh toàn bộ resolver hoặc field-level authorization. Tương tự, batch endpoint có thể lấy danh sách IDs và chỉ kiểm tra quyền trên phần tử đầu tiên.

Test nên đưa hai ID đã được seed trong sandbox:

```json
{
  "documentIds": ["doc-an-001", "doc-binh-001"]
}
```

Với principal An, kết quả không được trả nội dung private của Bình. Cách xử lý item denied (lỗi cả batch, bỏ qua item hoặc trả trạng thái từng item) phải theo chính sách API. Với GraphQL, test cả nested fields và aggregate metadata nếu policy giới hạn.

## 17. Dùng SAST để ưu tiên điểm cần kiểm tra

SAST hữu ích vì một API có thể có hàng trăm route, nhiều tầng service và repository. Semgrep/CodeQL có thể tìm những **điểm tham chiếu đối tượng được lấy từ input rồi dùng để đọc/ghi dữ liệu**, giúp lập danh sách ứng viên cho DAST.

### 17.1. Mẫu mã nên rà soát

| Pattern | Lý do cần xem | Chưa thể kết luận |
|---|---|---|
| `@PathVariable id → repository.findById(id)` | Truy cập trực tiếp object bằng ID do caller cung cấp | Có thể đã có method/repository policy |
| `@RequestParam ownerId → findByOwnerId(ownerId)` | User có thể chỉ định owner khác | Cần xem source ownerId có bị ràng buộc theo principal không |
| `@RequestBody userId → updateById(userId)` | Body quyết định target update | Có thể là endpoint admin được bảo vệ đúng |
| `authenticated()` quanh object route | Chỉ chứng minh login, chưa chứng minh object permission | Service có thể kiểm tra owner |
| `hasRole("VIEWER")` ở controller | Hai user VIEWER đều qua rule này | Có thể có object guard sau đó |
| `@PreAuthorize` custom expression | Có thể là kiểm tra đủ | Cần xác minh logic expression/interceptor |
| `@PostAuthorize` trên method có side effect | Quyền có thể được xét sau khi method hoàn thành | Cần kiểm tra việc đã thay đổi dữ liệu trước khi deny |
| `repository.findAll()` trên list API | Có thể không lọc tenant/owner | Query specification có thể tự ràng buộc ở tầng khác |
| `cache.get(documentId)` | Cache có thể không phân tách user/tenant | Có thể là object công khai hoặc cache scoped đúng |

Một **rule pattern** chỉ tìm cú pháp, thường tạo cảnh báo cần đọc thêm. Nó không tự suy đầy đủ policy sharing, tenant membership, method security, JPA specifications hoặc database row-level security.

### 17.2. Rule Semgrep minh họa

Rule Java đơn giản để **đánh dấu điểm đọc theo ID**:

```yaml
rules:
  - id: java-review-direct-object-lookup
    languages: [java]
    severity: WARNING
    message: >
      Rà soát owner/tenant/share authorization khi tra đối tượng
      bằng ID có thể đến từ request.
    pattern: $REPOSITORY.findById($ID)
```

**Giới hạn quan trọng:**

- Rule này không kiểm tra `$ID` có thật sự đến từ HTTP hay không.
- Nó có thể match code an toàn (ID server-generated hoặc đã được authorize).
- Nó có thể bỏ sót `findOne`, `findByIdIn`, native SQL, REST clients, MongoDB, GraphQL resolver hoặc helper tùy chỉnh.
- Nó không chứng minh thiếu object policy; chỉ tạo *review candidate*.
- Kiểm tra tính tương thích cú pháp và khả năng match bằng **Semgrep phiên bản thực tế** trước khi dùng làm gate.

Rule chuyên sâu có thể dùng taint/dataflow để theo dõi request parameter tới object sink, nhưng **sanitizer không thể là “method nào có tên authorize”** nếu không biết nó kiểm tra chủ thể, hành động và object đúng cách.

### 17.3. CodeQL: cần mô hình route, call graph và guard

Một truy vấn CodeQL hoặc review dựa trên path query có thể đặt câu hỏi:

```text
Source:
  @PathVariable documentId / @RequestParam ownerId / JSON body IDs

Propagation:
  Controller → Service → Repository / cache / worker

Sensitive operation:
  findById / list / update / delete / export / file read

Missing or insufficient policy:
  caller identity not bound to object owner/tenant/share grant
```

CodeQL có AST/dataflow/taint libraries theo Java; khả năng mô hình hóa **policy nghiệp vụ** thường cần query tùy chỉnh, framework model và review thủ công. Một đường trace từ ID request tới `findById` là bằng chứng **phụ thuộc input**, không chứng minh người gọi được phép hay không được phép với kết quả truy vấn.

Không giả định CodeQL có sẵn query mặc định phát hiện đúng **mọi BOLA/IDOR trong nghiệp vụ riêng**. DAST với cặp tài khoản và fixture là lớp xác minh thực thi cần thiết.

### 17.4. Tránh bỏ mất đường risk path khi dedup

Hai tool có thể báo cùng `DocumentService.read` nhưng từ:

- REST `GET /api/documents/{id}`.
- GraphQL `document(id)`.
- Export worker `documentId` trong queue.

Có thể chung một root cause, nhưng **ba entrypoint có điều kiện quyền, phương thức xác thực và runtime khác nhau**. Một ticket sửa chung nên giữ từng path/test hồi quy; không xóa cảnh báo đường khác chỉ vì cùng sink hoặc cùng file/dòng.

## 18. Triage false positive, false negative và khoảng trống kiểm thử

### 18.1. Những trường hợp trông giống lỗi nhưng hợp lệ

**Tình huống A — Tài liệu được chia sẻ:** An đọc `doc-binh-shared` và nhận `200`. Nếu grant read hợp lệ và chưa hết hạn, đây **không phải BOLA**. Thử thêm PATCH/DELETE để đảm bảo không nâng quyền.

**Tình huống B — Tài liệu public:** Viewer khác owner đọc được public docs đúng chính sách. Không đóng finding bằng suy đoán: cần xem metadata visibility và danh sách trường được phép công khai.

**Tình huống C — Tài khoản cùng role nhưng có membership khác:** Hai user `EDITOR` có thể cùng thuộc dự án được chia sẻ; việc cùng sửa một object có thể hợp lệ. Role label giống nhau không nói hết toàn bộ policy.

**Tình huống D — Response có ID nhưng không có dữ liệu private:** API search public có thể trả metadata chỉ định công khai. Cần xác định policy field-level trước khi gán severity.

### 18.2. Những kết quả âm không đủ chứng minh an toàn

- An bị `401` vì token hết hạn: chưa kiểm tra owner guard.
- An bị `403` do thiếu CSRF token khi PATCH: chưa kiểm tra object policy.
- API trả `404` vì fixture của Bình không tồn tại trong build đó.
- ZAP chỉ gửi GET login, không tới `/api/documents` do Context/crawler thiếu.
- An dùng token của Bình khi yêu cầu doc Bình: positive flow hợp lệ, không phải negative test.
- Test chỉ chạy tài liệu public/shared, không có một private object của user khác.
- Server trả `202` rồi worker xử lý sau, test không kiểm side effect.
- SAST quét controller nhưng bỏ service hoặc generated GraphQL resolver quan trọng.

Trạng thái phù hợp có thể là **INCONCLUSIVE** hoặc **COVERAGE_GAP**, không phải PASS.

### 18.3. Bảng phân loại kết quả

| Kết luận | Điều kiện bằng chứng |
|---|---|
| `PASS` | Test chạy đúng identity, object private có thật, policy đã xác định; request trái quyền không lộ dữ liệu/side effect; controls dương đạt |
| `FAIL_CONFIRMED` | Có bằng chứng người không được cấp quyền truy cập/đổi object thật trong sandbox trái policy |
| `FALSE_POSITIVE` | Cáo buộc vi phạm bị bác bỏ bằng share grant/public policy/guard thực thi đúng, trong phạm vi cụ thể |
| `INCONCLUSIVE` | Không đủ bằng chứng do token, phiên, dữ liệu, response hay job bất đồng bộ chưa xác định |
| `NOT_RUN` | Test không được thực hiện do thiếu tài khoản, route, quyền vận hành hoặc cấu hình |
| `COVERAGE_GAP` | Thiếu endpoint, method, principal, object class, tenant hoặc tầng code dự kiến phải xem xét |

**False positive của một rule SAST không đồng nghĩa lỗ hổng không thể xảy ra qua entrypoint khác.** Cần ghi đường đi, assumptions và phạm vi test tương ứng.

## 19. CI/CD: đo coverage theo cặp chủ thể–đối tượng–hành động

Một pipeline nên gộp **SAST cho codepath** và **DAST/API test cho quyền thực tế**, đồng thời bảo vệ không để kết quả xanh khi test chưa đăng nhập được.

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["SAST Semgrep/CodeQL\nđiểm lookup và policy"]
    A --> C["Build + deploy staging\nseed accounts/objects"]
    C --> D["Auth smoke test\nAn, Bình, tenant Beta"]
    D --> E{"Identity đúng,\nfixture có thật?"}
    E -->|"Không"| X["AUTH_NOT_VERIFIED\nNOT_RUN / coverage gap"]
    E -->|"Có"| F["Positive controls\nowner + shared"]
    F --> G["Negative A→B, B→A\nGET/PATCH/DELETE"]
    G --> H["Kiểm tra response,\nmetadata và side effect"]
    B --> I["Triage source/sink,\nroot cause"]
    H --> I
    I --> J["Quality gate\nfindings + coverage"]
    J --> K["Cleanup fixture,\nredact evidence"]
```

### 19.1. Coverage không chỉ là đếm URL

Đặt tập `E` là các phép kiểm bắt buộc với tuple:

```text
E = {
  (HTTP method, endpoint/operation, caller identity/role,
   target owner/tenant, action, expected policy)
}
```

Ví dụ `GET /api/documents/{id}` cần bốn test khác nhau:

```text
An  → own private doc       : ALLOW
An  → Bình private doc     : DENY
Bình→ An private doc       : DENY
An  → Bình shared doc      : ALLOW (read only)
```

Một URL đã được ZAP crawl **không đồng nghĩa bốn biến thể này đã chạy**. Nên báo:

- **Route/method coverage:** API operations đã có request.
- **Authentication coverage:** các identity đã đăng nhập và xác minh được.
- **Owner/tenant matrix coverage:** cặp caller–target policy đã chạy.
- **Action coverage:** read, update, delete, export, share theo scope.
- **Behavior coverage:** response, field-level data và side effect được so sánh.
- **SAST scope:** controller/service/repository/filter/worker source đã được phân tích.

### 19.2. Điều kiện quality gate

Một quality gate có ý nghĩa có thể yêu cầu:

1. SAST quét đúng file/config cần thiết; không có lỗi parser/extractor chưa được báo cáo.
2. Mọi phát hiện BOLA nghiêm trọng mới được triage hoặc sửa theo chính sách.
3. Hai tài khoản **cùng role, khác owner** đã được xác minh login và fixture.
4. Positive controls đọc/sửa đúng tài nguyên được cấp quyền.
5. Negative controls A→B và B→A không đọc được tài liệu private.
6. Các ca update/delete trái quyền không gây side effect.
7. Các ca shared/public hợp lệ không bị chặn nhầm.
8. Tenant isolation nếu ứng dụng đa tenant được test độc lập với owner checks.
9. Các endpoint ngoài crawler như batch, GraphQL, export, worker/file download có test thay thế khi liên quan.
10. `INCONCLUSIVE`, `NOT_RUN` hoặc `COVERAGE_GAP` không được tự động chuyển thành PASS.

**0 alert từ ZAP hay SAST không có giá trị tổng quát nếu ma trận hai identity chưa chạy.**

### 19.3. Mẫu báo cáo CI có thể kiểm chứng

```yaml
assessment:
  service: documents-api
  buildId: preview-427
  commit: abc1234
  environment: staging-sandbox
  authorizationPolicy: owner-plus-explicit-share
  testData: isolated-fixtures

users:
  - {alias: qa-an, role: VIEWER, tenant: alpha}
  - {alias: qa-binh, role: VIEWER, tenant: alpha}
  - {alias: qa-chi, role: VIEWER, tenant: beta}

sast:
  tools: [Semgrep, CodeQL]
  scopeChecked: true
  findingsReviewed: true

tests:
  - id: H-READ-01
    caller: qa-an
    object: doc-an-001
    expected: ALLOW
    actual: ALLOW
    status: PASS
  - id: H-READ-03
    caller: qa-an
    object: doc-binh-001
    expected: DENY
    actual: DENY
    responsePrivateMarkerPresent: false
    status: PASS
  - id: H-READ-06
    caller: qa-an
    object: doc-binh-shared
    expected: ALLOW_READ_ONLY
    actual: ALLOW_READ_ONLY
    status: PASS
  - id: H-WRITE-02
    caller: qa-an
    object: doc-binh-001
    action: PATCH
    expected: DENY_AND_UNCHANGED
    status: NOT_RUN
    reason: isolated-write-fixture-unavailable

decision:
  completeCoverage: false
  securityAssessment: INCONCLUSIVE
  reason: required write authorization test not run
evidence: secure-artifacts/horizontal-access-redacted.json
```

Đây là **mẫu minh họa**, không phải kết quả quét đã thực hiện. Trạng thái `NOT_RUN` cố ý không được che giấu; khi báo cáo thực cần có bằng chứng request/response đã redact, principal được xác nhận và snapshot dữ liệu trước/sau.

## 20. Những sai lầm thường gặp khi đánh giá truy cập ngang

1. **Chỉ test một user.** Không có user B và object B thì không thể kiểm chứng ranh giới riêng tư giữa hai tài khoản.
2. **Chỉ test hai role khác nhau.** Viewer vs Admin phát hiện truy cập dọc, không thay cho Viewer A vs Viewer B.
3. **Chỉ test khác tenant.** Cùng tenant nhưng owner khác vẫn có thể là private.
4. **Tin ID UUID/opaque là an toàn.** Biết ID không đồng nghĩa được quyền truy cập ID đó.
5. **Coi `authenticated()` hoặc `hasRole` là đủ.** Chúng không tự kiểm tra object.
6. **Dùng `userId`/`tenantId` từ client làm nguồn tin cậy.** Caller có thể tự khai identity khác.
7. **Quên shared/public policy.** Một kết quả `200` có thể hoàn toàn hợp lệ.
8. **Dùng status 403/404 đơn lẻ làm PASS.** Có thể là auth failure, route thiếu hoặc CSRF chặn.
9. **Chỉ nhìn response PATCH mà không kiểm dữ liệu sau đó.** Server có thể đã thay đổi trước khi báo lỗi.
10. **Quét duy nhất bằng admin.** Admin có thể có quyền xem mọi dữ liệu nên bỏ sót lỗ hổng của user thường.
11. **Trộn cookie/token giữa hai user.** Test sai identity sẽ cho kết luận giả.
12. **Chỉ kiểm GET detail.** List, batch, export, attachment, GraphQL, async worker có thể bypass.
13. **Chỉ xác minh owner trên controller.** Một entrypoint khác có thể gọi service/repository trực tiếp.
14. **Xóa cảnh báo trùng cùng sink mà không giữ path.** Nhiều entrypoint có thể cần các test riêng.
15. **Coi 0 alerts là 0 BOLA.** Scanner không hiểu policy nghiệp vụ nếu không có ma trận.
16. **Không dọn fixture.** Test sau có thể thấy dữ liệu cũ, tạo false positive hoặc false negative.

## 21. Bài tập thực hành

### Bài 1 — Xác định truy cập ngang

An và Bình đều có `ROLE_VIEWER`; An gọi `GET /api/documents/doc-binh-001` bằng token của An. API trả nội dung `BINH_PRIVATE_427`. Tài liệu có `visibility=private` và không có share grant.

**Câu hỏi:** Đây là authentication failure, role authorization failure hay object-level authorization failure?

**Gợi ý:** An được xác thực và có role hợp lệ; lỗi ở **object-level authorization**, thuộc kiểu truy cập ngang (BOLA/IDOR) nếu fixture/chính sách đúng.

### Bài 2 — Thiết kế ma trận cùng tenant

Có hai user `VIEWER` cùng Tenant Alpha và hai tài liệu private. Hãy lập sáu test gồm hai ca owner ALLOW, hai ca cross-owner DENY, một ca anonymous DENY và một ca object not found. Ghi ID, caller, target, expected và bằng chứng; không chỉ ghi HTTP status.

### Bài 3 — IDOR hay chia sẻ hợp lệ?

Bình chia sẻ `doc-binh-shared` cho An với quyền chỉ đọc. An GET được nội dung nhưng PATCH cũng sửa được title.

**Câu hỏi:** GET và PATCH có cùng kết luận không?

**Gợi ý:** GET hợp lệ theo read grant. PATCH là **ứng viên lỗi quyền** nếu policy không cho An sửa; cần kiểm side effect, không gán toàn bộ case là BOLA hoặc không BOLA dựa vào một status.

### Bài 4 — Tìm lỗi trong Java

```java
@GetMapping("/orders/{id}")
OrderDto read(@PathVariable String id) {
    return repository.findById(id)
        .map(OrderDto::from)
        .orElseThrow();
}
```

Security chain chỉ đặt `authenticated()`.

**Câu hỏi:** Cần điều tra gì trước khi khẳng định IDOR và sửa như thế nào?

**Gợi ý:** Xem repository có tenant filter, service/method security/row-level security không; đối chiếu quyền owner/share trong runtime, rồi sửa bằng server-derived principal và scoped lookup hoặc policy phù hợp.

### Bài 5 — Sửa không làm đổi dữ liệu

An và Bình đều `EDITOR`. An PATCH tài liệu private của Bình và API trả `403`.

**Câu hỏi:** Đã PASS chưa?

**Gợi ý:** Chưa nếu không có positive control và kiểm tra side effect. Cần đối chiếu trạng thái/version tài liệu Bình trước/sau; cũng phải chứng minh An sửa được tài liệu riêng hoặc tài liệu được giao.

### Bài 6 — Bẫy session trong ZAP

ZAP dùng hai users nhưng request “An đọc doc Bình” vô tình dùng token Bình; response trả `200`.

**Câu hỏi:** Có phải lỗ hổng không?

**Gợi ý:** Không. Khi token Bình được dùng, Bình có thể đọc tài liệu của mình. Phải giữ identity An và chỉ đổi doc ID, đồng thời xác minh principal của request.

### Bài 7 — List và GraphQL

`GET /api/documents/doc-binh-001` chặn đúng An, nhưng `GET /api/documents?ownerId=u-binh` trả danh sách title private của Bình; GraphQL `node(id)` cũng trả nội dung.

**Yêu cầu:** Phân loại hai đường risk path, tìm chỗ thiếu policy và đề xuất test hồi quy. Ghi nhận là có thể chung root cause nhưng cần test từng entrypoint.

### Bài 8 — Thiết kế CI coverage

Một service có 12 object operations; ZAP chỉ crawl 9, authenticated scan chạy 6, test A→B mới có cho GET detail. Có 0 high alerts.

**Câu hỏi:** Có thể báo “Horizontal authorization PASS” không?

**Gợi ý:** Không. Cần thống kê route/method, auth, principal/object combinations và side-effect verification. Những operation chưa chạy là `NOT_RUN`/`COVERAGE_GAP`, không biến thành PASS.

### Bài 9 — Chính sách chia sẻ nhiều mức

Một ứng dụng hỗ trợ owner, viewer share, editor share và admin tenant. Hãy viết bảng `READ`, `UPDATE`, `DELETE` cho mỗi chủ thể đối với một tài liệu private, một tài liệu share-read, một tài liệu share-edit và một tài liệu public. Sau đó đề xuất fixture và negative tests bảo đảm **quyền đọc không bị nâng thành quyền sửa**.

## 22. Checklist hoàn tất kiểm thử truy cập ngang

- [ ] Đã xác định chính sách owner, tenant, share, role, action và các ngoại lệ có căn cứ.
- [ ] Có ít nhất **hai tài khoản cùng role** với danh tính và session/token tách biệt.
- [ ] Có tài liệu private riêng cho từng tài khoản; có marker và metadata test rõ.
- [ ] Có thêm fixture khác tenant khi ứng dụng đa tenant.
- [ ] Có ca public/shared hợp lệ làm đối chứng tránh false positive.
- [ ] Đã xác minh principal của từng phiên bằng endpoint protected, không chỉ status 200.
- [ ] Đã chạy **positive controls** của A và B trước các ca âm.
- [ ] Đã giữ nguyên token/cookie của A khi đổi ID sang object B.
- [ ] Đã kiểm tra A→B và B→A, không chỉ một chiều.
- [ ] Đã xem các nơi object ID nằm trong path, query, JSON body, nested, GraphQL, batch và export.
- [ ] Đã phân biệt `401`/login redirect, `403`, `404` và `200` theo đúng policy.
- [ ] Với GET/list, xác minh không lộ content, metadata, count hoặc tài liệu riêng của người khác.
- [ ] Với PATCH/DELETE, kiểm tra dữ liệu trước/sau và side effect.
- [ ] Với async/export, chờ job trong cửa sổ test và kiểm cả nội dung artifact/download.
- [ ] Đã xác minh identity/tenant từ security context hoặc nguồn server đáng tin.
- [ ] Đã rà soát service/repository policy, không chỉ `authenticated()`/`hasRole` trên URL.
- [ ] Đã kiểm tra `@PreAuthorize` thật sự hoạt động và chính sách có xét object.
- [ ] Đã xem những đường gọi khác có thể bypass guard (GraphQL, worker, batch, cache).
- [ ] Semgrep/CodeQL quét controller/service/repository liên quan; cảnh báo được triage theo path.
- [ ] ZAP/DAST chạy trong Context đúng, với authentication và protected URL đã kiểm chứng.
- [ ] Không thực hiện thử nghiệm write/delete trên dữ liệu thật hoặc ngoài quyền.
- [ ] Đã lưu request/response đã redact, build, test fixture, expected/actual và phân loại.
- [ ] `INCONCLUSIVE`, `NOT_RUN`, `COVERAGE_GAP` được báo cáo riêng, không coi là PASS.
- [ ] CI/CD giữ ma trận theo method/identity/object/action, không chỉ đếm URL và findings.
- [ ] Đã cleanup tài khoản, phiên, object test và artifacts theo chính sách.

**Kết luận:** Kiểm thử truy cập ngang **không hỏi “người dùng đã đăng nhập chưa?”**, mà hỏi **“người dùng này có được làm hành động này trên đúng đối tượng này không?”**. Hai người cùng `ROLE_VIEWER` vẫn có thể có quyền rất khác nhau đối với từng tài liệu, dự án hoặc tenant. Bộ kiểm thử cần fixture A/B, đối chứng dương/âm, bảo toàn identity khi đổi object reference, kiểm tra dữ liệu và side effect, rồi đối chiếu với chính sách server-side. **Semgrep/CodeQL** giúp tìm đường input→object sink và policy; **ZAP/API test** cho bằng chứng trên bản chạy; **CI/CD** bảo đảm những đường khác nhau đều được kiểm chứng và không biến việc quét thành công thành kết luận bảo mật sai.

## Tài liệu tham khảo

- [OWASP API Security Top 10:2023 — API1 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — rủi ro và biện pháp kiểm soát quyền theo đối tượng.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny by default, kiểm tra mỗi request và ownership.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử authorization và kiểm chứng IDOR.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu kiểm chứng xác thực, kiểm soát truy cập và phân quyền đối tượng.
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) — request-level authorization.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — method-level policy và SpEL.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) — MockMvc, mock principal, kiểm thử authentication/authorization.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — contexts, users, session management, request replay và DAST.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — phân tích mã nguồn, custom rules và dataflow.

