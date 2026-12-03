# Trust không tự lan truyền

## 1. Một đối tác đáng tin không tự cấp quyền cho mọi yêu cầu

Một nền tảng học tập kết nối dịch vụ chấm bài của đối tác. Đối tác gửi kết quả đến webhook; API gateway xác minh chữ ký rồi chuyển thông điệp vào hàng đợi. Worker đọc message, tìm bản ghi bài nộp và cập nhật điểm.

Nhóm phát triển có thể lập luận:

> “Đối tác đã được chúng ta tin cậy. Gateway đã xác minh đối tác. Message nằm trong queue nội bộ. Vì vậy worker có thể tin toàn bộ thông tin bên trong và ghi điểm.”

Lập luận này bỏ qua nhiều câu hỏi:

- Đối tác có được phép gửi **mọi loại kết quả** hay chỉ kết quả của các job đã giao?
- Chữ ký hợp lệ có chứng minh `submissionId`, `tenantId` và `score` phù hợp nghiệp vụ không?
- Gateway đã xác minh **nguồn gửi**, vậy worker có được phép suy ra **quyền sửa điểm** không?
- Queue nội bộ có bảo đảm chỉ chứa thông điệp hợp lệ, không trùng, không cũ và không bị giả mạo không?
- Nếu đối tác bị chiếm khóa, mức tác động nên giới hạn ở đâu?

Một bên có thể **đáng tin trong một nhiệm vụ cụ thể** mà **không có thẩm quyền cho nhiệm vụ khác**. Nếu A tin B cho một mục đích và B tin C cho một mục đích, không thể tự kết luận A phải tin C cho mọi mục đích.

Đó là ý nghĩa thực tiễn của nguyên tắc **“Trust không tự lan truyền”** trong kiến trúc **Hierarchical trust**: **niềm tin phải có nguồn gốc, phạm vi, điều kiện và cơ chế kiểm chứng; không được tự động truyền quyền qua các tầng hoặc các thành phần chỉ vì một mắt xích trước đó đã được chấp nhận**.

Bài học thuộc module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, gắn với mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **trust theo ngữ cảnh không có tính bắc cầu mặc định**.
2. Phân biệt tin một bên về **danh tính**, **toàn vẹn dữ liệu**, **nguồn phát**, **quyền hành động** và **ngữ nghĩa nghiệp vụ**.
3. Thiết kế và kiểm chứng **ủy quyền có chủ đích (delegation)** với scope, audience, thời hạn và quyền không mở rộng ngoài thẩm quyền ban đầu.
4. Nhận diện lỗi **confused deputy**, header danh tính tự khai, queue trust laundering và suy diễn sai từ TLS, JWT hoặc chữ ký số.
5. Mô tả một cây/đồ thị niềm tin hợp lệ với trust anchor, chính sách và các bước xác minh ở từng ranh giới.
6. Lập test cho truy cập xuyên tenant, replay, thu hồi quyền, token sai audience và lỗi dịch vụ chính sách.

## 2. Trust là quan hệ có điều kiện, không phải nhãn “an toàn”

Trong thiết kế hệ thống, “tin cậy” không nên là một cờ `isTrusted=true` áp dụng cho mọi thao tác.

Một cách diễn đạt hữu ích là:

```text
Trust(
  trusting_party,
  trusted_party,
  purpose_or_claim,
  resource_scope,
  conditions,
  effective_time
)
```

Ví dụ:

```text
Server tin Identity Provider
  để: xác minh danh tính người dùng
  với: issuer, audience, token và thuật toán đã cấu hình
  trong: thời hạn token và trạng thái thu hồi theo chính sách

Server KHÔNG tự suy ra:
  người dùng đó được sửa điểm của mọi lớp.
```

Hoặc:

```text
Grading service tin đối tác A
  để: cung cấp kết quả xử lý cho job đã giao cho A
  với: chữ ký hợp lệ, job còn hiệu lực, đúng tenant và loại kết quả

Grading service KHÔNG tự suy ra:
  A được cấp role quản trị hoặc sửa mọi submission.
```

**Tin một nhận định không đồng nghĩa tin mọi nhận định do cùng chủ thể đưa ra.** Một CA có thể xác nhận chứng chỉ theo chính sách; một identity provider có thể xác thực danh tính; một service có thể trả dữ liệu. Mỗi điều nói lên một phạm vi khác nhau.

### Các chiều thường bị trộn

| Chiều tin cậy | Câu hỏi chính | Điều không tự được chứng minh |
| --- | --- | --- |
| **Identity** | Bên gọi là ai? | Bên đó có quyền trên mọi tài nguyên |
| **Provenance** | Thông tin đến từ nguồn nào? | Nội dung đúng và được phép sử dụng |
| **Integrity** | Dữ liệu có bị thay đổi ngoài phạm vi cơ chế không? | Dữ liệu phù hợp nghiệp vụ |
| **Authentication** | Credential/chữ ký/phiên có hợp lệ? | Action hiện tại được cho phép |
| **Authorization** | Chủ thể có quyền làm action trên resource? | Mọi lần trong tương lai đều còn quyền |
| **Availability** | Dịch vụ có đang hoạt động? | Phản hồi từ dịch vụ là đáng tin |
| **Execution isolation** | Workload bị giới hạn tới đâu? | Dữ liệu đầu ra của workload luôn đúng |

Một hệ thống có thể xác thực tốt nhưng phân quyền sai; có thể mã hóa tốt nhưng dùng tenant sai; có thể dùng queue đáng tin về vận hành nhưng nhận message không hợp lệ về nghiệp vụ.

## 3. Vì sao “A tin B, B tin C” không đủ?

Trong toán học, một quan hệ có tính bắc cầu khi từ `A→B` và `B→C` suy ra `A→C`. **Quan hệ tin cậy bảo mật không mặc nhiên thỏa điều kiện ấy**.

Ví dụ:

1. Nền tảng A tin gateway B có khả năng xác minh một loại token.
2. Gateway B cho phép client C đi qua khi có phiên xác thực hợp lệ.
3. Không thể suy ra A phải cho C quyền thay đổi bảng điểm.

Lý do: việc B xác thực C không đồng nghĩa B đã kiểm tra quyền `grades.edit` trên `courseId` cụ thể, và A chưa nhất thiết ủy quyền quyết định nghiệp vụ cho B.

```text
A tin B để: xác minh danh tính      (authn)
B xác nhận C là: người dùng C     (identity)
-------------------------------------------
KHÔNG SUY RA:
A cho phép C: sửa điểm lớp X      (authz)
```

**Niềm tin chỉ được truyền trong phạm vi đã có quy tắc chuyển giao được thiết kế và kiểm chứng.** Khi có quy tắc hợp lệ, đó là **delegation có kiểm soát**, không phải một giả định tự phát.

### Ba câu kiểm tra khi gặp chuỗi tin cậy

- **Ai cấp thẩm quyền cho mắt xích tiếp theo?** Có quyền làm vậy không?
- **Thông tin/ủy quyền nào được chuyển tiếp?** Danh tính, một claim, quyền hay một capability?
- **Bên nhận xác minh điều kiện nào?** Scope, audience, đối tượng, thời hạn, nguồn và thu hồi?

Nếu không trả lời được, không nên cho phép hành động nhạy cảm dựa trên suy luận từ chuỗi đó.

## 4. Hierarchical trust không đồng nghĩa “tầng trên luôn đúng”

Một hệ thống thường có những lớp và nguồn thẩm quyền khác nhau:

- **Trust anchor:** cấu hình gốc mà hệ thống chọn tin trong một miền, chẳng hạn khóa/CA hoặc issuer được phê duyệt.
- **Issuer/authority:** thực thể phát hành chứng chỉ, token hoặc một xác nhận cụ thể trong phạm vi được giao.
- **Verifier:** thành phần kiểm tra bằng chứng và các điều kiện của nó.
- **Policy authority:** nguồn quyết định quyền hoặc dữ liệu chính sách có thẩm quyền.
- **Relying party:** dịch vụ dùng kết quả xác minh để quyết định có thực hiện một thao tác hay không.

Điểm cần phân biệt: một tầng có quyền **xác nhận danh tính** chưa chắc có quyền **cấp quyền tài nguyên**, và một tầng có quyền **cấp quyền lớp A** chưa chắc được cấp quyền **thay đổi chính sách của tenant B**.

### Đồ thị niềm tin có mục đích

```mermaid
flowchart TD
    TA["Trust anchor / cấu hình issuer đáng tin"] -->|"Cho phép kiểm tra bằng chứng danh tính"| IDP["Identity provider"]
    IDP -->|"Token đã phát hành"| GW["Gateway: xác minh token"]
    GW -->|"Danh tính đã kiểm chứng theo hợp đồng"| API["API nghiệp vụ"]
    API -->|"Hỏi quyền actor-action-resource"| PDP["PDP / quan hệ nghiệp vụ"]
    PDP -->|"ALLOW / DENY / UNAVAILABLE"| API
    API -->|"Job có phạm vi"| Q[("Queue")]
    Q --> W["Worker: PEP và kiểm tra job"]
    W --> DB[("Bảng điểm theo tenant")]
    GW -.->|"Không tự cấp quyền sửa điểm"| DB
    IDP -.->|"Không tự quyết định phân công lớp"| DB
```

Sơ đồ này không phải một “cây quyền lực” mà mọi cạnh đều chuyển toàn bộ thẩm quyền. Mỗi cạnh có **loại bằng chứng và giới hạn riêng**. API và worker vẫn phải thực thi quyết định nghiệp vụ đúng ngữ cảnh.

## 5. Ví dụ những suy diễn tin cậy sai thường gặp

| Bằng chứng có thật | Suy diễn sai | Câu hỏi đúng |
| --- | --- | --- |
| User có session đăng nhập | User được gọi mọi API | User có quyền trên action/resource cụ thể không? |
| JWT có chữ ký hợp lệ | JWT dùng được cho mọi dịch vụ | `iss`, `aud`, `exp`, scope và chính sách có hợp lệ? |
| API gateway đã xác thực request | Backend có thể bỏ mọi kiểm tra | Gateway được ủy quyền xác nhận điều gì, backend còn cần authz gì? |
| mTLS xác minh danh tính service | Service có quyền sửa mọi điểm | Workload identity có được phép action/resource này? |
| Webhook có HMAC hợp lệ | Mọi `tenantId`/`score` đều đúng | Job thuộc tenant nào, có còn hợp lệ không? |
| Message ở queue nội bộ | Mọi trường trong payload đáng tin | Ai có quyền publish, message có gắn job được xác minh? |
| Tệp được lưu trên storage nội bộ | Nội dung đã được kiểm tra an toàn | Nó có được quét, parse, xác minh schema và phân quyền không? |
| Artifact được ký bởi pipeline | Artifact không có lỗ hổng | Chữ ký chứng minh nguồn/tính toàn vẹn theo policy, không chứng minh vô lỗi |
| Role được cấp bởi quản trị viên | Quyền tồn tại vĩnh viễn | Có thời hạn, scope, thu hồi hoặc điều kiện thay đổi? |
| Service A tin dữ liệu từ B | Worker C có thể tin dữ liệu B với mọi mục đích | C được phép tin claim nào và phải xác minh bổ sung gì? |

Đừng biến “đi qua một thành phần đáng tin” thành “mọi byte đầu ra đều đáng tin”. Sự tin cậy không tự thay đổi bản chất dữ liệu hoặc quyền hạn của chủ thể ban đầu.

## 6. Dữ liệu không trở thành đáng tin chỉ vì đi qua service nội bộ

Một request JSON do client gửi có thể đi qua gateway, API, queue và worker. Ở mỗi bước, nó được *vận chuyển*, *parse* hoặc *định dạng lại*, nhưng nguồn gốc ban đầu vẫn có thể là **người gọi không đáng tin**.

```text
Client không đáng tin
  └─> Gateway xác thực session
       └─> API đưa tenantId từ body vào job
            └─> Queue nội bộ lưu job
                 └─> Worker tin tenantId trong message
                      └─> CSDL bị truy cập sai tenant
```

**Lỗi trust laundering (rửa nguồn tin cậy)** xảy ra khi dữ liệu có nguồn gốc không đáng tin bị coi là đã đáng tin chỉ vì được một dịch vụ hoặc hàng đợi nội bộ trung chuyển.

### Cách giữ provenance và thẩm quyền

1. Xác định trường nào là **input do client yêu cầu** và trường nào là **giá trị server đã xác minh**.
2. Không để `tenantId`, `role`, `ownerId`, `isApproved` tự khai trở thành nguồn quyết định quyền.
3. Tra cứu job/resource từ cơ sở dữ liệu có thẩm quyền rồi kiểm tra quan hệ với principal.
4. Khi cần truyền identity/delegation qua service, dùng cơ chế bằng chứng được thiết kế và kiểm chứng, không chỉ gắn header tùy ý.
5. Tại điểm có side effect nhạy cảm, **xác minh lại các điều kiện phù hợp với thời điểm và ranh giới**.

Một giá trị từng được server kiểm tra có thể trở nên cũ nếu quyền, job hoặc tài nguyên thay đổi. Provenance là cần thiết nhưng không giải quyết toàn bộ vấn đề **freshness**.

## 7. Đường client → gateway → backend: ranh giới tin cậy phổ biến

### Thiết kế sai: header tự khai được nâng thành danh tính

```http
POST /api/grades/approve HTTP/1.1
X-User-Id: principal-admin
X-Tenant-Id: school-a
X-Internal: true
Content-Type: application/json

{"courseId":"course-a","approved":true}
```

Nếu backend tin header trên vì “chúng tôi luôn đi qua gateway”, cần kiểm tra xem:

- Client có thể gửi chính các header ấy tới gateway không?
- Gateway có xóa và ghi đè header nhạy cảm khi đã xác thực không?
- Backend có đường truy cập trực tiếp hoặc đường vòng bỏ qua gateway không?
- Kết nối gateway–backend có danh tính nguồn được bảo vệ không?
- Dù danh tính đúng, backend có kiểm tra quyền trên lớp và action không?

### Hợp đồng tin cậy đúng hơn

```mermaid
sequenceDiagram
    participant C as Client không đáng tin
    participant G as Gateway
    participant I as Identity provider
    participant A as API nghiệp vụ
    participant P as Policy service
    participant D as CSDL điểm
    C->>G: HTTP + credential + courseId
    G->>I: Xác minh hoặc introspect theo hợp đồng
    I-->>G: Kết quả danh tính đã kiểm chứng
    G->>A: Chuyển bằng chứng/danh tính trên kênh được bảo vệ
    A->>A: Xác minh nguồn, tenant và resource
    A->>P: actor + grades.approve + course + context
    P-->>A: ALLOW / DENY / UNAVAILABLE
    alt ALLOW và nghiệp vụ hợp lệ
        A->>D: Ghi trong phạm vi quyền
    else Không được phép hoặc không thể xác minh
        A-->>C: Từ chối; không ghi dữ liệu
    end
```

Gateway **có thể** được giao xác thực tập trung trong một thiết kế được kiểm chứng. Nhưng điều này không bắt buộc backend phải gọi lại identity provider trong mọi request; backend cần một **cách tin vào kết quả có bảo vệ nguồn và đúng hợp đồng**, đồng thời không bỏ qua phân quyền mà gateway chưa được ủy quyền xử lý.

## 8. Delegation: chuyển quyền phải là quyết định tường minh

Trong một số kiến trúc, bên A thực sự **ủy quyền** cho B thay mặt mình thực hiện một loại hành động. Điều này hợp lệ nếu được thiết kế có kiểm soát.

Ví dụ:

> Một giảng viên có quyền xuất báo cáo lớp X tạo job; hệ thống cấp cho worker năng lực đọc đúng dữ liệu lớp X trong một khoảng thời gian phục vụ job ấy.

Đây là một dạng **delegation có giới hạn**, khác với việc “giảng viên được quyền xuất nên worker được đọc mọi bảng điểm”.

### Một hợp đồng delegation cần nêu

| Thuộc tính | Ví dụ |
| --- | --- |
| **Delegator** | Người dùng được xác thực hoặc dịch vụ có thẩm quyền tạo job |
| **Delegatee** | Workload `export-worker` |
| **Purpose/action** | `grades.export` cho job cụ thể |
| **Resource scope** | `tenant=school-a`, `course=course-x` |
| **Audience** | Chỉ worker/API nhận ủy quyền đã định |
| **Lifetime** | Chỉ trong cửa sổ thực thi đã xác định |
| **Attenuation** | Quyền delegatee không rộng hơn quyền và phạm vi được cho phép |
| **Revocation** | Khi job bị hủy, quyền bị thu hồi hoặc điều kiện thay đổi |
| **Proof** | Bằng chứng/capability hoặc bản ghi job từ nguồn được bảo vệ |
| **Enforcement** | PEP tại worker/storage kiểm tra trước thao tác |

**Attenuation (thu hẹp quyền)** là tính chất mong muốn khi chuyển giao quyền: quyền được ủy quyền phải nằm trong phạm vi cho phép của nguồn thẩm quyền, và thường phải nhỏ hơn quyền ban đầu về hành động, tài nguyên hoặc thời gian.

```text
Quyền giảng viên theo chính sách:
  grades.export trên course X và Y

Quyền dành cho job J:
  chỉ grades.read để tạo báo cáo course X
  chỉ cho export-worker
  chỉ đến thời điểm hết hạn của job

KHÔNG ĐƯỢC SUY RA:
  grades.edit mọi course của tenant
  IAM admin hoặc quyền xuất tenant khác
```

Không phải mọi hệ thống token exchange hoặc delegation tự động bảo đảm giảm quyền. Thiết kế phải cấu hình và xác minh **scope đầu ra thực sự không rộng hơn quyền được cấp**.

## 9. Cây quyền và quyền kế thừa: được định nghĩa khác với được suy diễn

Một số hệ thống có **role hierarchy**: role A kế thừa một số quyền của role B theo chính sách được quy định. Đây là **quy tắc ủy quyền tường minh**, không phải bằng chứng rằng mọi loại trust luôn bắc cầu.

Ví dụ:

```text
school-admin
  ├─ courses.manage (trong school đã cấp)
  ├─ grades.view (theo điều kiện nghiệp vụ)
  └─ teachers.assign (trong school)

course-teacher
  ├─ submissions.review (course được phân công)
  └─ grades.edit (course được phân công, trạng thái cho phép)
```

Không nên viết `school-admin -> all tenants` chỉ vì từ “admin” nghe có cấp bậc cao. Quyền quản trị trường A không tự tạo quyền trường B, và quyền `teachers.assign` không nhất thiết kéo theo quyền sửa mọi bản ghi điểm.

### Khi đánh giá role hierarchy

- Kế thừa **những permission cụ thể nào**, theo policy nào?
- Có điều kiện tenant, course, thời hạn và trạng thái không?
- Có separation of duties giữa người phê duyệt và người thực hiện không?
- Người có quyền cấp role có thể tự cấp role cao hơn ngoài scope không?
- Khi gỡ vai trò cấp trên, quyền kế thừa có bị thu hồi kịp thời không?

**Điểm quan trọng:** hệ thống được phép có quyền kế thừa, nhưng sự kế thừa đó phải được mô hình hóa và thực thi chính xác; không phải tin theo tên role hoặc vị trí trên sơ đồ tổ chức.

## 10. OAuth/OIDC/JWT: đúng chữ ký chưa đủ để truyền quyền

Nhiều hệ thống dùng OpenID Connect, OAuth hoặc JWT để chuyển bằng chứng danh tính/quyền qua nhiều dịch vụ. Chúng rất hữu ích nếu được triển khai đúng, nhưng dễ gây nhầm lẫn giữa **token hợp lệ** và **quyền nghiệp vụ hiện hành**.

### Những điều verifier cần kiểm tra

Tùy loại token và giao thức, thường cần:

1. **Nguồn phát (`iss`)** phải khớp issuer được phép, không chỉ là một URL tùy ý do token khai.
2. **Đối tượng nhận (`aud`)** phải đúng dịch vụ/tài nguyên định dùng token.
3. **Chữ ký/thuật toán** được xác minh theo cấu hình tin cậy, không chấp nhận thuật toán do caller tự chọn tùy ý.
4. **Thời gian (`exp`, `nbf`, `iat` nếu áp dụng)** và chính sách lệch đồng hồ.
5. **Scope/permission** phù hợp action; phải xác minh resource, tenant và trạng thái theo nghiệp vụ.
6. **Client/workload binding** hoặc sender-constrained token nếu giao thức yêu cầu.
7. **Thu hồi/phiên/token replay** theo khả năng và hợp đồng bảo mật của hệ thống.

**Ví dụ:** Token dành cho API xem hồ sơ có `aud=profile-api`. Không được nhận token đó tại `grades-admin-api` chỉ vì cả hai đều tin cùng một issuer.

### Không coi claim `role` là quyền phổ quát

Một `role=teacher` có thể chứng minh một thuộc tính danh tính đã được issuer xác nhận theo hợp đồng, nhưng không chứng minh người đó hiện đang phụ trách lớp `course-x`, hoặc có quyền xuất điểm ngay lúc này.

### Khi service cần gọi tiếp service khác

Cân nhắc hai danh tính khác nhau:

- **Service identity:** dịch vụ đang thực sự gọi là gì? Có được gọi API downstream không?
- **End-user/delegated identity:** dịch vụ gọi thay mặt ai, cho mục đích và phạm vi nào?

Không tự chuyển token của người dùng sang một audience khác, không mặc định rằng backend dùng service credential rộng thì đã được phép thực hiện mọi hành động thay user. Cần thiết kế cách truyền ngữ cảnh hoặc token exchange có scope/audience rõ, và bên nhận kiểm tra theo hợp đồng.

## 11. PKI có trust chain: vì sao không mâu thuẫn với nguyên tắc?

Khi sử dụng TLS, hệ thống có thể tin một **trust anchor** và xác minh chuỗi chứng chỉ từ leaf qua intermediate CA. Nhìn bề ngoài, đây có vẻ là “trust lan truyền”.

Khác biệt là **việc chấp nhận một chuỗi dựa trên các quy tắc xác minh cụ thể**, không phải nguyên tắc “A thích B, B thích C nên C an toàn với mọi hành động”.

Ví dụ, xác minh chứng chỉ TLS thường phải xem:

- Chuỗi chữ ký tới trust anchor được cấu hình.
- Thời hạn hiệu lực của từng chứng chỉ liên quan.
- Ràng buộc CA như `basicConstraints`, `keyUsage` và các giới hạn áp dụng.
- Danh tính máy chủ/hostname với SAN phù hợp.
- Giới hạn đường đi, tên, mục đích sử dụng và chính sách theo môi trường.
- Trạng thái thu hồi khi được yêu cầu và cơ chế kiểm tra khả dụng phù hợp.

Chứng chỉ hợp lệ cho `api.school.example` **không** cấp cho máy chủ đó quyền sửa mọi điểm; nó cung cấp bằng chứng về danh tính/kênh theo cơ chế TLS.

**Nguyên lý cần nhớ:** trust chain có thể được thiết kế **mang tính chuyển tiếp có điều kiện**, nhưng chỉ với claim, chính sách và phạm vi đã được định nghĩa. Đừng chuyển kết quả “kết nối TLS đáng tin” thành “payload và hành động nghiệp vụ đều đáng tin”.

## 12. mTLS giữa microservices: xác minh peer không phải cấp quyền toàn cục

Trong service mesh, mTLS có thể xác minh danh tính phía gọi và phía nhận, bảo vệ kênh truyền. Nhưng một service được xác thực có thể bị lỗi hoặc bị chiếm quyền.

Ví dụ, `notification-worker` xác thực mTLS hợp lệ khi gọi `grades-service`. Điều đó chưa chứng minh notification worker có quyền xem bảng điểm hoặc thay đổi kết quả.

### Ma trận điều kiện cần

| Kiểm soát | Bằng chứng | Chưa giải quyết |
| --- | --- | --- |
| mTLS | Danh tính workload và bảo vệ kênh | Quyền trên từng action và dữ liệu |
| Service authorization | Workload A được gọi method B | User/job/tenant liên quan có quyền không |
| Business authorization | Actor được phép trên resource | Hành vi khi DB/KMS/queue lỗi |
| DB/storage IAM | Workload có quyền hẹp trên tài nguyên | Ngữ nghĩa nghiệp vụ của request |
| Audit | Ghi ai gọi và xử lý gì | Không tự ngăn truy cập trái phép |

**Defense in depth:** xác thực workload, kiểm soát mạng, phân quyền API và quyền dữ liệu nên hỗ trợ nhau. Không nên cho rằng chỉ một lớp có thể thay toàn bộ các lớp còn lại.

## 13. Webhook: trust nguồn gửi không đồng nghĩa trust nội dung

Giả sử đối tác A có khóa HMAC riêng để ký webhook:

```json
{
  "jobId": "job-a-17",
  "tenantId": "school-b",
  "submissionId": "submission-b-5",
  "score": 100,
  "eventId": "evt-904"
}
```

Chữ ký HMAC hợp lệ cho biết nội dung đã được một bên có khóa tương ứng tạo theo giao thức, với giả định khóa và cách dùng được bảo vệ đúng. Nó **không chứng minh** payload thuộc job mà nền tảng đã giao cho đối tác A.

### Chuỗi kiểm tra phù hợp

1. Xác định đối tác từ nguồn đáng tin; ánh xạ tới khóa/certificate đã cấu hình.
2. Xác minh chữ ký trên bytes và dữ liệu theo đúng giao thức.
3. Kiểm tra thời gian, event ID và cơ chế chống replay/idempotency.
4. Tra `jobId` từ job store có thẩm quyền.
5. Xác minh job được giao cho **đúng đối tác**, đúng tenant, submission, trạng thái và phạm vi kết quả.
6. Kiểm tra quy tắc nghiệp vụ như điểm hợp lệ, trạng thái phê duyệt và khả năng sửa.
7. Chỉ sau đó mới cập nhật dữ liệu; dùng quyền ghi hẹp và kiểm tra side effect.

Nếu job đã bị hủy, message trùng hoặc đối tác A gửi dữ liệu tenant B, hệ thống không được tiếp tục chỉ vì HMAC hợp lệ.

### Trust hierarchy trong trường hợp này

```text
Trust A (đối tác) -> bằng chứng nguồn message
Trust Job Store -> job/tenant/submission được giao
Trust Policy -> quyền cập nhật theo bối cảnh
Trust DB transaction -> tính toàn vẹn thao tác ghi

Kết quả cập nhật hợp lệ cần thỏa TẤT CẢ điều kiện liên quan,
không phải chọn một điều kiện làm đại diện cho các điều kiện khác.
```

## 14. Queue và worker: không tạo “mắt xích tin cậy mù”

Một lỗi phổ biến là API đã xác thực rồi worker tin mọi message trong queue. Nhưng message có thể:

- Đến từ producer khác có quyền publish rộng.
- Mang dữ liệu user điều khiển đã được copy mà chưa xác minh.
- Bị phát lại hoặc đến sai thứ tự.
- Được xử lý sau khi quyền người yêu cầu đã bị thu hồi.
- Dẫn đến một hành động có quyền cao hơn so với ý định của producer.

Worker cần phân biệt **quyền truy cập hàng đợi** và **quyền thực hiện nghiệp vụ**.

### Ba bất biến quan trọng

| Bất biến | Vì sao |
| --- | --- |
| Producer chỉ publish loại job được cấp | Giảm khả năng đưa lệnh vào luồng quyền cao |
| Consumer đối chiếu job với nguồn có thẩm quyền | Không tin scope do message tự khai |
| Worker có IAM/DB quyền hẹp | Giới hạn tác động nếu kiểm tra ứng dụng bị lỗi |

Nếu hệ thống cần quyền có hiệu lực lúc thực thi, worker phải kiểm tra lại quyền hoặc xác minh một capability còn hiệu lực theo hợp đồng. Không được coi một quyết định `ALLOW` từ nhiều giờ trước là quyền hiện hành mặc định.

## 15. Confused deputy: dịch vụ đáng tin bị dùng để làm việc trái quyền

**Confused deputy** là tình huống thành phần có đặc quyền bị thuyết phục sử dụng quyền của chính nó cho một yêu cầu mà người khởi tạo không có thẩm quyền.

Ví dụ:

1. `export-worker` có DB role đọc tất cả điểm.
2. API cho người dùng tạo job chứa `courseId` và `tenantId` từ body.
3. Worker dùng role rộng để xuất dữ liệu theo những giá trị này.
4. Người dùng tenant A yêu cầu lớp thuộc tenant B, biến worker thành tác nhân đọc dữ liệu thay mình.

Sự khác biệt giữa **quyền của worker** và **quyền của người yêu cầu** là điểm dễ bị bỏ sót.

### Khắc phục ở nhiều lớp

- API kiểm tra người yêu cầu, resource, tenant và action trước khi tạo job.
- Job có scope được tạo từ nguồn đã xác minh; consumer không tin claim tự khai.
- Worker đối chiếu job và quyền có hiệu lực theo chính sách thời gian.
- Quyền DB, object storage và IAM của worker được thu hẹp theo khả năng hệ thống.
- Nếu có delegation/capability, quyền phải giới hạn theo action, object, tenant và thời hạn.
- Từ chối thao tác nếu mất nguồn chính sách, không dùng fallback quyền rộng.

**Chỉ xác thực danh tính worker không giải quyết confused deputy.** Worker có thể là thành phần hoàn toàn hợp lệ nhưng đang thực hiện một yêu cầu trái quyền của caller.

## 16. Trust theo dữ liệu khác trust theo quyền hành động

Không phải mọi chuỗi trust đều liên quan token hoặc role. Ví dụ:

- Dữ liệu học viên đã được API kiểm tra schema nhưng có thể vẫn chứa văn bản nguy hiểm đối với parser hoặc HTML renderer.
- Thông báo đối tác đã được xác thực nguồn nhưng có thể chứa thông tin sai/nghiệp vụ chưa phê duyệt.
- Một artifact được ký bởi CI/CD đã có bằng chứng nguồn nhưng vẫn có thể chứa dependency lỗi thời hoặc hành vi không mong muốn.
- Log từ dịch vụ đáng tin có thể chứa chuỗi do người dùng gửi; bộ phân tích log không được coi nội dung đó là mệnh lệnh.

**Kiểm tra một thuộc tính không làm sạch toàn bộ thuộc tính khác.** Validation cú pháp, xác thực nguồn, phân quyền, bảo vệ tính toàn vẹn và kiểm soát nội dung là các bước riêng theo rủi ro.

### Ví dụ tệp PDF

```text
API đã xác thực học viên
  -> học viên được nộp bài lớp X
  -> tệp PDF được lưu private

KHÔNG SUY RA:
  PDF an toàn để parser chạy với quyền admin
  nội dung PDF đúng/sạch
  kết quả parser được phép tự sửa bảng điểm
```

Giải pháp là phân khoang parser, giới hạn quyền và tài nguyên, kiểm tra nội dung và chỉ chuyển kết quả qua giao diện nghiệp vụ có xác minh.

## 17. Supply chain và CI/CD: artifact có chữ ký cũng không “vô tội”

Một pipeline đáng tin có thể tạo và ký artifact, nhưng cần phân biệt:

- **Provenance:** artifact được tạo từ nguồn/quy trình nào?
- **Integrity:** artifact có bị sửa ngoài dự kiến không?
- **Policy compliance:** nguồn, builder, dependency và quy trình có đáp ứng yêu cầu phát hành?
- **Behavioral security:** code chạy có điểm yếu, backdoor hoặc lỗi logic không?

Chữ ký và provenance hỗ trợ xác minh hai mục đầu, nhưng không chứng minh tuyệt đối các mục sau.

### Chuỗi cần kiểm chứng

```text
Source được kiểm soát
      ↓ policy review / protected branch
Build pipeline có danh tính và quyền giới hạn
      ↓ provenance/artifact integrity
Deployment policy chọn đúng artifact được duyệt
      ↓ runtime permissions / secrets / network
Ứng dụng thực thi đúng quyền nghiệp vụ
```

Một CI runner staging có chữ ký hợp lệ không tự được phép triển khai production. Một container image được ký không tự được quyền đọc mọi secret. Mỗi tầng cần **điều kiện tin cậy độc lập được chỉ rõ**.

## 18. Thiết kế quyết định quyền theo từng ranh giới

Một cách giúp tránh suy diễn trust là lập bảng: **bằng chứng ở đâu, ai xác nhận, được dùng cho điều gì, điều gì phải xác minh tiếp**.

| Ranh giới | Bằng chứng đầu vào | Điều có thể kết luận | Điều vẫn phải kiểm tra |
| --- | --- | --- | --- |
| Client → Gateway | Credential/session | Danh tính theo hợp đồng xác thực | Quyền trên hành động và tài nguyên |
| Gateway → API | Danh tính đã xác minh theo kênh bảo vệ | Caller từ nguồn đã tin | Tenant/resource và policy nghiệp vụ |
| API → Queue | Job đã được ghi từ use case | Có yêu cầu xử lý được tiếp nhận | Job còn hiệu lực, producer, schema, thời gian |
| Queue → Worker | Message đúng luồng | Worker được yêu cầu xem xét job | Quyền thực thi, idempotency, quyền DB |
| Webhook → Grading | HMAC/chữ ký hợp lệ | Nguồn trong phạm vi khóa tương ứng | Job/tenant/submission/trạng thái/score |
| Service → Storage | Workload identity/IAM | Dịch vụ có một số quyền trên storage | Đối tượng và phạm vi dữ liệu cần thiết |
| Download API → Client | Chính sách download `ALLOW` | Người gọi được tải theo điều kiện hiện hành | Scope tệp, cache, URL và điều kiện hết hạn |

### Quy tắc thiết kế

**Mỗi quyết định tin cậy cần có đầu ra hẹp.** Ví dụ kết quả của gateway nên là “danh tính đã xác minh”, không phải “được phép thực hiện mọi yêu cầu”. Kết quả của job store là “job thuộc tenant X, trạng thái Y”, không phải “payload nào của queue cũng được phép ghi”.

## 19. Ví dụ TypeScript: worker không tin `tenantId` trong message

Giả sử worker xuất báo cáo có quyền sử dụng CSDL theo danh tính riêng. Message chỉ nên cung cấp một **tham chiếu job**, còn nguồn có thẩm quyền cho biết job được tạo bởi ai, thuộc tenant nào và còn hợp lệ không.

### Phản ví dụ: trust lan truyền theo đường message

```ts
// PHẢN VÍ DỤ, không dùng trong production.
async function unsafeConsume(msg: any) {
  // "Queue nội bộ" bị xem như nguồn quyền.
  const grades = await adminDb.findGrades({
    tenantId: msg.tenantId,
    courseId: msg.courseId
  });
  await publicBucket.writeCsv(msg.outputPath, grades);
}
```

Worker trên dùng đặc quyền rộng để xử lý phạm vi do producer quyết định. Chỉ cần một producer có quyền publish hoặc một message sai, hậu quả có thể vượt tenant và làm lộ dữ liệu.

### Thiết kế tốt hơn: tách bằng chứng theo thẩm quyền

```ts
// Pseudocode TypeScript: cần hiện thực repository, policy và transaction.
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

type QueueMessage = Readonly<{
  jobId: string;     // Tham chiếu, không phải giấy phép.
  eventId: string;   // Dùng để idempotency theo thiết kế.
}>;

type ExportJob = Readonly<{
  id: string;
  requestedBy: string;
  tenantId: string;
  courseId: string;
  state: "QUEUED" | "RUNNING" | "CANCELLED" | "DONE";
  expiresAtMs: number;
}>;

async function processExportJob(
  message: QueueMessage,
  workerIdentity: TrustedWorkloadIdentity,
  nowMs: number
): Promise<"PROCESSED" | "REJECTED" | "DEFERRED"> {
  // Xác thực workerIdentity phải diễn ra ở boundary nhận message.
  // Queue và source job có quyền truy cập hạn chế theo workload.
  if (!(await workloadPolicy.canProcess(workerIdentity, "grades.export"))) {
    return "REJECTED";
  }

  let job: ExportJob | null;
  try {
    job = await jobStore.getAuthoritativeJob(message.jobId);
  } catch {
    return "DEFERRED"; // Không suy scope từ message khi job store lỗi.
  }

  if (!job) return "REJECTED";
  if (job.state !== "QUEUED" || nowMs >= job.expiresAtMs) {
    return "REJECTED";
  }

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subjectId: job.requestedBy,
      action: "grades.export",
      tenantId: job.tenantId,
      resourceId: job.courseId,
      atTimeMs: nowMs
    });
  } catch {
    return "DEFERRED";
  }

  if (decision === "DENY") return "REJECTED";
  if (decision !== "ALLOW") return "DEFERRED";

  // Ví dụ khái niệm: production cần claim/transaction atomic,
  // idempotency và xử lý race thu hồi quyền.
  const claimed = await jobStore.claimIfQueued(job.id, message.eventId);
  if (!claimed) return "REJECTED";

  await scopedExporter.exportPrivate({
    jobId: job.id,
    tenantId: job.tenantId,
    courseId: job.courseId
  });
  return "PROCESSED";
}
```

### Từng lớp tin điều gì?

1. **Message** chỉ cung cấp `jobId`/`eventId`, không xác định tenant hoặc quyền.
2. **Workload identity** chứng minh worker có quyền xử lý loại tác vụ này, không tự cho phép đọc mọi khóa học.
3. **Job store** cung cấp scope, người yêu cầu, trạng thái và thời hạn đáng tin.
4. **PDP** đánh giá quyền theo actor, action, resource và thời điểm.
5. **Scoped exporter** phải bảo đảm quyền DB/storage đúng phạm vi; không tin `tenantId` như một tham số tùy ý nếu có đường bypass.

### Những điều mã minh họa chưa giải quyết

- Phải kiểm tra nguồn và quyền publish/consume của queue, độ dài/schema message, retry và chống replay.
- `claimIfQueued` và phát side effect cần thiết kế giao dịch/idempotency phù hợp; một check trước khi ghi có thể gặp **TOCTOU**.
- Nếu nghiệp vụ cho phép job được duyệt tiếp tục sau khi user bị thu hồi, phải nêu chính sách thay vì luôn giả định cần revalidate actor ở thời điểm chạy.
- Lỗi exporter và trạng thái `RUNNING` cần quy tắc retry an toàn; không để job vĩnh viễn không thể xử lý.
- Ràng buộc tenant ở CSDL/storage, authz tải báo cáo và giới hạn quyền worker vẫn phải được kiểm thử.

Đây là minh họa về **phân biệt nguồn thẩm quyền**, không phải code production hoàn chỉnh.

## 20. Thiết kế fail-secure: khi một mắt xích không thể xác minh

Trust hierarchy cần hành vi lỗi rõ. Khi một bằng chứng cần thiết không còn xác minh được, hệ thống không được “mượn niềm tin” của mắt xích khác để cho phép.

| Tình huống | Hành vi không an toàn | Hành vi thiết kế phù hợp |
| --- | --- | --- |
| Identity provider lỗi | Tin `X-User-Id` do client gửi | Không tạo principal đặc quyền khi thiếu xác minh |
| JWT sai audience | Chấp nhận vì chữ ký vẫn đúng | Từ chối token cho dịch vụ không thuộc audience |
| Gateway mất bảo vệ đường nội bộ | Backend nhận mọi header danh tính | Giới hạn nguồn/đường truy cập và bằng chứng identity |
| Policy service timeout | `catch { return ALLOW; }` | Không thực hiện hành động nhạy cảm khi thiếu quyết định |
| Job store không khả dụng | Dùng `tenantId` trong queue | Không tự mở phạm vi; defer/retry theo chính sách |
| Partner webhook đúng chữ ký, sai job | Ghi điểm vì partner đáng tin | Từ chối vì không đúng thẩm quyền nghiệp vụ |
| Service bị thu hồi role | Vẫn dùng cached `ALLOW` vô hạn | Tôn trọng quy tắc thời hạn, thu hồi và độ mới |
| KMS lỗi | Dùng secret quản trị chung thay thế | Dừng thao tác cần khóa hoặc xử lý giảm chức năng an toàn |
| Storage private lỗi | Xuất ra public để “giữ SLA” | Không công khai dữ liệu để bù lỗi |

**Không nhầm `DENY` với `UNAVAILABLE`:** `DENY` là kết luận chính sách không cho phép; `UNAVAILABLE` là chưa có kết luận đáng tin. Trạng thái phản hồi và cách retry có thể khác nhau, nhưng cả hai không phải `ALLOW`.

## 21. Thu hồi quyền và tính mới: trust hôm qua có thể hết hiệu lực

Một quyết định quyền hợp lệ tại `t1` có thể sai tại `t2` do:

- Role hoặc phân công giảng viên bị thu hồi.
- Người dùng chuyển tenant, tài nguyên chuyển chủ sở hữu.
- Session, credential hoặc capability hết hạn.
- Đối tác bị ngừng hợp tác hoặc khóa HMAC bị vô hiệu hóa.
- Policy thay đổi, job bị hủy, bảng điểm chuyển trạng thái.

```text
t1: Giảng viên A được xuất course X  -> tạo job J
t2: A bị thu hồi phân công course X -> nguồn quyền thay đổi
t3: Worker nhận J từ queue          -> cần quyết định theo hợp đồng
t4: API tải báo cáo                 -> kiểm tra quyền tải theo quy định
```

Cache decision, token và URL ký có thể có cửa sổ stale. Nếu yêu cầu thu hồi tức thời, cần thiết kế cơ chế đáp ứng điều kiện đó; TTL ngắn chỉ giới hạn một phần thời gian rủi ro, không tự tạo thu hồi ngay.

**Complete mediation** yêu cầu mỗi đường truy cập được bảo vệ bởi quyết định phù hợp với phạm vi và thời điểm. **Trust không tự lan truyền theo thời gian** cũng giống như không tự lan truyền giữa các chủ thể.

## 22. Thiết kế negative tests: chứng minh không suy diễn trust

Test cần chạy cả **đường hợp lệ** và **đường bị cấm** bằng danh tính, tài nguyên và trạng thái có thật.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| T-01 | Token đúng issuer/audience, user có quyền trên lớp X | Cho phép theo chính sách; đúng scope |
| T-02 | Token đúng chữ ký nhưng `aud` của API khác | Không chấp nhận cho API hiện tại |
| T-03 | Token đúng chữ ký nhưng đã hết hạn | Không tạo danh tính có quyền |
| T-04 | Gateway nhận header `X-User-Id: admin` từ client | Không cấp role admin do header tự khai |
| T-05 | Backend nhận trực tiếp request bỏ qua gateway | Không tin header identity không được bảo vệ |
| T-06 | Giảng viên trường A dùng `courseId` của trường B | Không đọc/sửa hoặc xuất dữ liệu trường B |
| T-07 | Service có mTLS hợp lệ nhưng không được cấp action | Bị từ chối ở service/business authorization |
| T-08 | Đối tác A ký đúng HMAC nhưng gửi job của đối tác B | Không cập nhật dữ liệu |
| T-09 | Webhook hợp lệ được phát lại | Không tạo side effect ngoài idempotency |
| T-10 | Message queue có `tenantId` tự khai khác job store | Không xuất hoặc sửa dữ liệu ngoài job |
| T-11 | Worker có identity hợp lệ nhưng cố `UPDATE grades` | Bị chặn theo quyền hạ tầng/DB |
| T-12 | Job được tạo trước khi giảng viên bị thu hồi | Xử lý đúng chính sách hiệu lực lúc chạy |
| T-13 | Quyền bị thu hồi nhưng URL tải còn hạn | Hành vi khớp hợp đồng thu hồi, không tuyên bố quá mức |
| T-14 | PDP timeout nhưng cache có `ALLOW` cũ | Không dùng làm quyền vượt chính sách |
| T-15 | CI staging có artifact ký hợp lệ muốn triển khai production | Bị từ chối khi không có thẩm quyền môi trường |
| T-16 | Token delegated scope chỉ đọc bị dùng để sửa điểm | Không mở rộng action qua delegation |
| T-17 | Một mắt xích mất kết nối / trả malformed proof | Không cho phép nhờ tin mắt xích trước đó |
| T-18 | User biết `jobId` của người khác, gọi download | Không trả report nếu thiếu quyền |

### Bằng chứng kiểm thử phải phản ánh toàn bộ side effect

Với thao tác bị từ chối, không chỉ xem HTTP `403`, `404` hoặc `503`. Cần xác minh không có:

- Điểm số hoặc quan hệ quyền bị thay đổi trái phép.
- Job, event hoặc message được phát để worker xử lý tiếp.
- Tệp báo cáo bị tạo hoặc phát hành ngoài tenant.
- Credential, capability hoặc pre-signed URL được cấp ngoài scope.
- Dữ liệu không được phép xuất hiện ở response, cache hoặc log.

Test có `courseId` không tồn tại **không chứng minh cách ly tenant**. Phải có fixture thuộc nhiều tenant, xác minh chủ thể được phép thực sự truy cập được tài nguyên của mình và chủ thể khác bị từ chối.

## 23. Ví dụ test hợp đồng quyền chuyển tiếp bằng TypeScript

Đây là **pseudocode theo phong cách Jest/Vitest**. `createFixture`, `signAsPartner`, `requestAs` và `drainQueue` cần được triển khai trong hệ thống thực.

```ts
describe("Trust không tự lan truyền", () => {
  it("không chấp nhận token của audience khác", async () => {
    const fx = await createFixture();
    const token = await fx.issueToken({
      subject: fx.teacherA.id,
      audience: "profile-api"
    });

    const before = await fx.jobs.count();
    const res = await fx.callGradesExport(token, fx.courseA.id);

    expect(res.status).toBe(401); // Theo hợp đồng xác thực của API.
    expect(await fx.jobs.count()).toBe(before);
  });

  it("mTLS hợp lệ không cho notification sửa điểm", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.courseA);
    const res = await fx.gradingApi.asWorkload("notification-worker")
      .editGrade(fx.gradeA.id, 100);

    expect([403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.courseA)).toEqual(before);
  });

  it("webhook đúng chữ ký nhưng sai job vẫn bị từ chối", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.tenantB);
    const signed = await fx.signAsPartner("partner-a", {
      eventId: "event-test-123",
      jobId: fx.jobOfPartnerB.id,
      tenantId: fx.tenantB.id,
      score: 100
    });

    await fx.sendWebhook(signed);
    await fx.drainQueue();

    expect(await fx.grades.snapshot(fx.tenantB)).toEqual(before);
    expect(await fx.unauthorizedSideEffects()).toEqual([]);
  });
});
```

### Không tạo PASS giả

- Nếu chữ ký giả trong test **thực tế không hợp lệ**, ta chỉ kiểm tra tầng mật mã, chưa chứng minh kiểm tra job nghiệp vụ. Ca thử yêu cầu **HMAC hợp lệ cho đối tác A nhưng job thuộc B**.
- Nếu token của audience khác bị từ chối do expired hoặc sai chữ ký, cần có baseline token hợp lệ tương ứng để biết đã test đúng audience check.
- Nếu notification worker bị lỗi mạng, đó không tự chứng minh business authorization; cần kiểm tra quyền hiệu lực và chỗ từ chối.
- Đợi consumer thật xử lý hoặc từ chối message, không kết thúc test trước khi side effect bất đồng bộ có thể xảy ra.
- Dùng dữ liệu tenant B có thật, không dùng ID tưởng tượng rồi kết luận đã chặn cross-tenant.

## 24. Case study: chuỗi trust từ đối tác chấm bài đến bảng điểm

### 24.1. Bối cảnh

Nền tảng dùng ba lớp: `webhook-gateway`, `message-broker`, `grading-worker`. Đối tác chấm bài đã đăng ký khóa HMAC. Grading worker có quyền ghi dữ liệu điểm cho nhiều tenant vì cần phục vụ nhiều trường.

Thiết kế ban đầu:

```text
Partner -- HMAC valid --> Gateway
Gateway -- enqueue raw JSON --> Queue
Queue -- "internal message" --> Worker
Worker -- admin DB credential --> Update any grade
```

Nhóm tin rằng HMAC ở gateway đủ để bảo đảm toàn chuỗi.

### 24.2. Lỗ hổng trong mô hình trust

1. HMAC chỉ kiểm chứng nguồn trong phạm vi khóa, không xác nhận `tenantId`/job phù hợp.
2. Gateway copy raw JSON vào queue mà không tách các trường do đối tác tự khai khỏi scope có thẩm quyền.
3. Worker coi queue là bằng chứng cấp quyền và không nạp job gốc.
4. Worker có quyền DB rộng, làm tăng blast radius khi logic nghiệp vụ lỗi.
5. Không có replay protection nên message cũ có thể tạo tác dụng phụ lặp.

### 24.3. Quyết định thiết kế

| Ranh giới | Kiểm soát | Bằng chứng cần có |
| --- | --- | --- |
| Partner → Gateway | Khóa riêng theo đối tác, chữ ký và chống replay | Sai chữ ký bị chặn; event trùng không xử lý lặp |
| Gateway → Queue | Chỉ publish dạng message chuẩn hóa, kèm reference | Client không tự tạo quyền bằng payload |
| Queue → Worker | Identity producer/consumer được giới hạn | Producer sai quyền không publish hoặc consume được |
| Worker → Job store | Nạp job từ nguồn thẩm quyền và kiểm tra state | Sai partner, job/tenant bị hủy hoặc chuyển trạng thái bị từ chối |
| Worker → Policy | Xác định hành động và phạm vi được phép | `DENY/UNAVAILABLE` không được ghi dữ liệu |
| Worker → DB | DB role hẹp, transaction/idempotency | Không sửa dữ liệu ngoài scope; không lặp side effect |

### 24.4. Một ca thất bại then chốt

Giả sử đối tác A ký HMAC hợp lệ cho message có `jobId` của đối tác B và `tenantId=school-b`. **Gateway PASS** vì chữ ký đúng. **Worker phải DENY** sau khi đối chiếu job store, vì đối tác A không được cấp quyền cung cấp kết quả của job B.

Nếu worker vẫn cập nhật điểm, đó là thất bại về **trust không được giới hạn theo mục đích**. Không thể khắc phục chỉ bằng tăng độ dài khóa HMAC hoặc chuyển queue vào mạng riêng.

### 24.5. Đánh đổi và rủi ro còn lại

Đọc job store và policy tăng độ trễ và phụ thuộc vào hệ thống thẩm quyền. Cần thiết kế độ sẵn sàng, retry có giới hạn, idempotency và quan sát. Rủi ro còn lại gồm khóa đối tác bị lộ, một bên hợp lệ gửi dữ liệu sai nghiệp vụ, worker bị chiếm quyền hoặc cấu hình DB/queue rộng ngoài dự kiến.

**Ranh giới nào có hậu quả cao hơn thì càng cần chứng minh quyền tại chỗ**, thay vì tin dữ liệu được một thành phần trước chuyển tiếp.

## 25. Quy trình review một trust hierarchy

1. **Vẽ luồng và trust boundary:** client, issuer, gateway, API, queue, worker, dữ liệu, CI/CD.
2. **Ghi trust anchor:** khóa, CA, issuer, cấu hình hay danh tính nào được phép xác nhận loại bằng chứng nào?
3. **Gắn mục đích cho từng cạnh:** xác nhận danh tính, bảo vệ toàn vẹn, cấp quyền hành động hay chuyển dữ liệu?
4. **Đặt scope:** tenant, resource, action, audience, thời hạn, trạng thái và cơ chế thu hồi.
5. **Phân biệt claim gốc và claim được xác minh:** trường nào do client/đối tác gửi, trường nào từ dữ liệu có thẩm quyền?
6. **Xác định delegation tường minh:** ai được chuyển quyền, tới ai, quyền giảm thế nào?
7. **Tìm confused deputy:** thành phần nào có quyền rộng có thể bị dùng thay người gọi có quyền hẹp?
8. **Thực thi PEP ở đúng điểm:** kiểm tra phù hợp trước thao tác nhạy cảm, kể cả worker và download.
9. **Xác định fail-secure:** thiếu issuer, sai token, lỗi PDP/job store thì không mở quyền.
10. **Viết tests và evidence:** đối tượng thật, token sai audience, partner đúng chữ ký nhưng sai job, cross-tenant, replay, lỗi phụ thuộc.
11. **Kiểm chứng runtime:** IAM, DB role, bucket, network, gateway header và queue permissions thực tế.
12. **Quản lý vòng đời:** khi thêm issuer, service, partner, role, tenant flow hoặc token format phải review lại trust graph.

### Mẫu ghi chép ngắn cho một cạnh tin cậy

```text
Edge: Webhook gateway -> Grading worker
Claim passed: eventId + jobId + verifiedPartnerId
Authority: Gateway chứng minh nguồn gửi; Job store chứng minh job/tenant
Purpose: Xử lý kết quả cho job đã giao cho đúng đối tác
Allowed: Ghi kết quả job còn hiệu lực sau policy/business validation
Not allowed: Chấp nhận tenantId, scoreApproved hoặc role do message tự khai
Expiry/revocation: Theo event freshness, job state và đối tác còn hiệu lực
Failure: Không tìm được job/policy -> không ghi điểm
Verification: Signed-but-wrong-job; replay; revoked job; cross-tenant; PDP fail
Residual risk: Đối tác hợp lệ nhưng bị chiếm khóa hoặc gửi dữ liệu sai
```

## 26. Những ngộ nhận thường gặp

**“Đã đăng nhập thì có quyền.”** Danh tính đã xác minh không cho phép mọi action/resource.

**“Gateway tin request thì backend có thể tin cả body.”** Gateway có thể chỉ xác thực nguồn; các trường nghiệp vụ vẫn chưa được phê duyệt.

**“mTLS chứng minh đây là service nội bộ nên được làm mọi việc.”** Service identity không phải quyền nghiệp vụ toàn cục.

**“Chữ ký đúng đồng nghĩa dữ liệu đúng.”** Chữ ký có thể xác thực nguồn/toàn vẹn, không chứng minh tính hợp lệ của job, tenant và kết quả.

**“Queue nội bộ là nơi dữ liệu trở thành trusted.”** Thông điệp vẫn có thể chứa input do client tự khai, bị lặp hoặc cũ.

**“Tin một CA thì mọi certificate nó xuất hiện đều cho mọi mục đích.”** PKI có quy tắc chain, tên, usage, hiệu lực và chính sách xác minh cụ thể.

**“Role cha luôn có mọi quyền role con ở mọi tenant.”** Kế thừa phải được policy định nghĩa với điều kiện; không suy theo tên role.

**“Dịch vụ có quyền DB đọc mọi tenant nên mọi user gọi dịch vụ cũng có quyền ấy.”** Đây là đường dẫn tới confused deputy.

**“Một module gọi module trusted thì output luôn an toàn.”** Lớp trước có thể chưa xác minh thuộc tính mà lớp sau cần.

**“Token exchange tự giảm quyền.”** Cần thiết kế và xác minh audience/scope/quyền cấp thực tế.

**“Token còn hạn thì quyền không thể bị thu hồi.”** Quyền tài nguyên và quan hệ có thể thay đổi trước khi token hết hạn; xử lý theo chính sách freshness.

**“Khi policy lỗi cứ tin kết quả trước đó để giữ uptime.”** Cached `ALLOW` cũ có thể vượt quá độ trễ thu hồi được chấp nhận.

**“Một test `403` chứng minh không có lỗi.”** Phải kiểm tra side effect trong DB, queue và storage.

## 27. Bài tập thực hành: tìm trust lan truyền sai

Nền tảng có chuỗi:

```text
Browser -> API gateway -> Export API -> Queue -> Export worker -> Object storage
Đối tác -> Webhook gateway -> Grading queue -> Grading worker -> Grade DB
```

Hiện trạng:

- API gateway xác minh đăng nhập, thêm header `X-User-Id` nhưng backend cũng chấp nhận header này qua đường trực tiếp.
- Export API tin `role=teacher` và `tenantId` do client gửi.
- Export worker dùng DB account đọc mọi tenant, không kiểm tra job khi chạy.
- Grading webhook kiểm tra HMAC, nhưng worker chấp nhận `jobId` và `tenantId` do partner tự khai.
- Pre-signed URL tải báo cáo có thời hạn dài, không có chính sách thu hồi rõ.
- Khi PDP timeout, một số API dùng cached `ALLOW` không giới hạn.

### Yêu cầu

1. Liệt kê **ít nhất sáu suy diễn trust sai**.
2. Vẽ lại trust graph và viết rõ mỗi cạnh **cho phép tin claim gì, không cho phép tin claim gì**.
3. Viết hợp đồng delegation cho job xuất lớp X của tenant A.
4. Đề xuất **hai positive tests và tám negative/fault tests**.
5. Xác định một rủi ro confused deputy, một vấn đề TOCTOU và hai rủi ro còn lại sau thiết kế lại.

### Gợi ý đối chiếu

**Suy diễn sai:** header danh tính tự khai được tin; role/tenant từ body được coi là quyền; identity gateway thay cho authz; queue như bằng chứng quyền; worker dùng DB role rộng theo yêu cầu user; webhook signed thay cho job validation; URL còn hạn thay cho quyền hiện hành; cached `ALLOW` vô hạn khi PDP lỗi.

**Delegation hợp lệ:** job J chỉ cho phép `export-worker` đọc course X của tenant A để tạo báo cáo private, trong thời gian đã phê duyệt, từ actor có quyền; job store là nguồn scope, worker không được sửa điểm hoặc đọc tenant B, đường tải kiểm tra quyền theo hợp đồng.

**Positive tests:** giảng viên A có quyền xuất lớp X và tải báo cáo của mình; đối tác A ký đúng kết quả cho job thực sự thuộc A thì grading xử lý theo trạng thái hợp lệ.

**Negative/fault tests:** header `X-User-Id` giả; role tự khai; course thuộc tenant B; token audience sai; worker cố sửa điểm; queue job `tenantId` sai; webhook HMAC hợp lệ nhưng sai partner/job; replay webhook; PDP timeout có cached `ALLOW` cũ; user bị thu hồi quyền rồi tải qua URL theo yêu cầu nghiệp vụ.

**Confused deputy:** worker có DB role rộng bị dùng để xuất dữ liệu ngoài quyền của user. **TOCTOU:** quyền user bị thu hồi giữa lúc tạo job và thực thi/tải. **Rủi ro còn lại:** khóa đối tác bị lộ, account có quyền thật bị lạm dụng, cấu hình workload rộng hoặc quyền thu hồi không thể tức thời với URL đã cấp.

## 28. Checklist đánh giá “trust không tự lan truyền”

- [ ] Có xác định trust anchor, issuer và thành phần được phép xác nhận từng loại claim?
- [ ] Mỗi quan hệ trust có mục đích, scope, resource, thời hạn và điều kiện rõ?
- [ ] Có phân biệt identity, integrity, provenance, authentication và authorization?
- [ ] Không suy quyền nghiệp vụ chỉ từ việc token có chữ ký hoặc kết nối TLS hợp lệ?
- [ ] Đã kiểm tra issuer, audience, thuật toán, thời hạn và scope token phù hợp?
- [ ] Header danh tính từ gateway có nguồn đáng tin và không bị client bypass?
- [ ] Client, queue và đối tác không được tự khai `tenantId`/role như bằng chứng quyền?
- [ ] Mọi delegation được ủy quyền rõ, không rộng hơn scope nguồn?
- [ ] Role hierarchy có rule kế thừa và giới hạn tenant/resource, không dựa vào tên role?
- [ ] Service identity và end-user authority được tách và kiểm tra đúng lúc?
- [ ] Worker/consumer xác minh job từ nguồn có thẩm quyền trước side effect?
- [ ] Có kiểm tra confused deputy với workload sử dụng quyền DB/storage rộng?
- [ ] Webhook chữ ký hợp lệ còn phải qua job/tenant/state validation và chống replay?
- [ ] PKI/mTLS được dùng đúng phạm vi nhận diện/kênh, không thay business authz?
- [ ] Dữ liệu được API/queue/module nội bộ trung chuyển vẫn giữ dấu vết nguồn và mức tin cậy?
- [ ] Cache, token và URL ký có chính sách độ mới, thu hồi và thời gian rõ?
- [ ] PDP/job store/KMS lỗi không làm hệ thống dùng `ALLOW` hoặc quyền admin dự phòng?
- [ ] Có kiểm thử token sai audience, signed-but-wrong-job, cross-tenant và replay?
- [ ] Negative tests xác minh DB, job, event, tệp và các side effect không thay đổi trái phép?
- [ ] Có kiểm chứng IAM, DB grants, queue producer/consumer, proxy và storage hiệu lực?
- [ ] Rủi ro còn lại, bằng chứng và owner được ghi trong quyết định kiến trúc?
- [ ] Có trigger review khi thêm partner, token issuer, service, role, tenant hoặc luồng delegation?

## 29. Điểm cần ghi nhớ

**Trust không tự lan truyền** vì mỗi mối quan hệ tin cậy chỉ có ý nghĩa với **một loại bằng chứng, một phạm vi quyền và những điều kiện cụ thể**. Gateway xác thực người dùng không tự cho họ quyền sửa điểm; mTLS xác thực service không tự cấp quyền nghiệp vụ; HMAC hợp lệ không tự biến payload thành kết quả đúng tenant; một message nằm trong queue nội bộ không tự là giấy phép cho worker dùng đặc quyền rộng. **Delegation và trust chain có thể hợp lệ khi được thiết kế tường minh, giới hạn và xác minh ở từng mắt xích**, chứ không phải vì niềm tin “truyền theo dây chuyền”. Muốn thiết kế an toàn, hãy giữ ranh giới tin cậy, xác định nguồn thẩm quyền của từng claim, kiểm tra actor–action–resource–context tại nơi thực thi, xử lý lỗi theo hướng từ chối an toàn và chứng minh bằng positive/negative tests rằng một mắt xích đáng tin không thể bị dùng để vượt quyền ở mắt xích tiếp theo.
