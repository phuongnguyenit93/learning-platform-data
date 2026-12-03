# Optimistic concurrency và integrity: bảo vệ bất biến dữ liệu trước cập nhật đồng thời

## 1. Tình huống mở đầu: hai yêu cầu hợp lệ nhưng kết quả không hợp lệ

Một hệ thống SaaS quản lý số lượng hàng trong kho. Lúc 09:00, sản phẩm `SKU-17` có 10 đơn vị. Nhân viên A mở màn hình, thấy 10 và chuẩn bị sửa thành 7. Nhân viên B đồng thời mở màn hình, thấy 10 và sửa thành 8. Nếu cả hai ứng dụng thực hiện `UPDATE inventory SET quantity = :new_quantity WHERE id = :id`, kết quả có thể là 7 hoặc 8 tùy thứ tự ghi, dù người cuối cùng không hề nhìn thấy thay đổi của người trước.

~~~text
Thời điểm      Nhân viên A                   Nhân viên B              Database
T0                                                                    quantity=10
T1             GET quantity=10
T2                                          GET quantity=10
T3             Tính giá trị mới = 7
T4                                          Tính giá trị mới = 8
T5             UPDATE quantity=7                                      quantity=7
T6                                          UPDATE quantity=8         quantity=8
T7             A tin đã cập nhật đúng; B không biết mình đã ghi đè A
~~~

Đây là **lost update**: một thay đổi đã được chấp nhận bị ghi đè mà bên cập nhật sau không biết. Hệ thống có thể vẫn trả hai phản hồi `200 OK`, ghi audit đủ hai lần và dùng HTTPS, nhưng **tính toàn vẹn nghiệp vụ đã bị phá**.

Một trường hợp nặng hơn: có **một vé cuối cùng** cho sự kiện. Hai yêu cầu mua vé đều đọc `available=1` và đều xác nhận bán, dẫn tới cấp **hai quyền nhận vé** trong khi chỉ có một chỗ. Nếu dùng optimistic concurrency control đúng ở điểm ghi, chỉ một yêu cầu được commit điều kiện `available=1`; yêu cầu còn lại phải xử lý conflict hoặc thực hiện một giao dịch bảo đảm bất biến tương đương.

**Optimistic concurrency control (OCC)** là một nhóm kỹ thuật kiểm soát ghi đồng thời bằng cách **cho phép công việc tiến hành dựa trên một trạng thái đã đọc, nhưng chỉ commit khi trạng thái nền vẫn thỏa điều kiện**. Nếu trạng thái đã đổi, hệ thống phát hiện xung đột thay vì âm thầm ghi đè.

Chủ đề thuộc chương **Integrity design** của module **Secure Design Principles**, mã dịch vụ `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Module hướng tới vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và đánh giá quyết định kiến trúc trước triển khai**. OCC là công cụ quan trọng, nhưng không thay authorization, các bất biến nghiệp vụ, transaction hay isolation phù hợp.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **lost update, write skew, stale state, TOCTOU, ABA và duplicate side effect**.
2. Giải thích cơ chế **read–compute–compare–commit** và sự khác biệt giữa kiểm tra version ở ứng dụng với **conditional write nguyên tử** tại storage.
3. Thiết kế **version column, compare-and-swap (CAS), strong ETag/If-Match** và phản hồi conflict hợp lý.
4. Phối hợp OCC với **authorization theo tenant/resource, domain invariants, SQL constraints, transaction isolation và idempotency**.
5. Áp dụng OCC cho API, worker, queue, cache, thao tác nhiều bản ghi và các hệ thống phân tán.
6. Kiểm thử cạnh tranh, retry, failover, stale approval và lỗi dependency để có bằng chứng **integrity thực tế**, không chỉ happy path.

## 2. Integrity là gì và OCC bảo vệ phần nào?

**Data integrity** bao gồm tính chính xác, đầy đủ, nhất quán và việc thay đổi dữ liệu chỉ theo hành động hợp lệ. Đối với hệ thống bảo mật, integrity thường yêu cầu **không ai thay đổi dữ liệu ngoài quyền**, **không làm hỏng invariant** và **không đánh mất thay đổi do cạnh tranh**.

| Yêu cầu | Câu hỏi | Cơ chế thường cần |
|---|---|---|
| **Authorization integrity** | Ai được sửa object/field này? | Authentication, action/resource policy, tenant scope |
| **State integrity** | Trạng thái chuyển tiếp có hợp lệ không? | Domain state machine, precondition, constraint |
| **Concurrency integrity** | Có ai sửa state kể từ lần đọc không? | Version, CAS/OCC, transaction/isolation |
| **Referential integrity** | Tham chiếu có hợp lệ và đúng tenant không? | Foreign key, scoped lookup, authorization |
| **Uniqueness integrity** | Có bị tạo hai record phải là duy nhất? | Unique constraint/index, atomic insert |
| **Event integrity** | Message có bị lặp, đảo thứ tự hoặc giả mạo? | Producer identity, idempotency, version, broker controls |
| **Audit integrity** | Có thể chứng minh actor/action/result? | Audit, outbox, tamper protection theo threat model |
| **Confidentiality** | Có lộ dữ liệu ngoài quyền không? | Authorization, encryption, data minimization — **không phải OCC** |

**OCC không chứng minh một request có quyền**. Hai request cùng hợp lệ về version vẫn có thể chứa field `is_admin=true` do caller không được phép sửa. Tương tự, OCC không tự ngăn SQL injection hay tạo duplicate record nếu không có constraint thích hợp.

### 2.1. “Optimistic” có nghĩa gì?

OCC dựa trên giả định thực tiễn rằng **xung đột không quá thường xuyên** đối với workload được chọn, nên không phải giữ khóa loại trừ dài hạn từ lúc read cho tới khi user bấm Save.

~~~mermaid
flowchart TD
    R["Read entity + version v"] --> C["Tính thay đổi dựa trên v"]
    C --> A["Authenticate + authorize + validate"]
    A --> W["Atomic conditional write WHERE version=v"]
    W --> D{"Có commit đúng điều kiện?"}
    D -- "Có" --> S["Persist version v+1, audit kết quả"]
    D -- "Không" --> X["Conflict: không ghi đè"]
    X --> F["Refetch/merge/review hoặc báo người dùng"]
~~~

Điểm **bắt buộc** là điều kiện version được kiểm tra **cùng lúc với ghi có tính nguyên tử ở tầng storage**, hoặc có một cơ chế tương đương có thể chứng minh. Một lần `SELECT` rồi `if version == old` ở memory **không đủ**, vì state có thể đổi trước câu `UPDATE`.

### 2.2. Vùng có thể áp dụng OCC

OCC thường phù hợp với:

- Sửa profile, tài liệu, cài đặt, bản nháp và configuration.
- Cập nhật trạng thái workflow khi xác suất tranh chấp thấp.
- Job worker cập nhật record theo expected revision.
- Thao tác API sử dụng ETag/If-Match.
- Một số counter/đặt chỗ khi có conditional update/transaction thích hợp.

OCC có thể **kém hiệu quả** với hotspot có rất nhiều writer, thao tác dài, xung đột thường xuyên hoặc invariant liên quan nhiều tài nguyên mà storage không kiểm soát đủ.

## 3. Threat model: lỗi đồng thời trở thành lỗ hổng bảo mật thế nào?

Một race condition không phải lúc nào cũng có đối thủ cố ý, nhưng nếu kẻ tấn công có thể chủ động gửi nhiều request hoặc điều chỉnh thời điểm, nó có thể trở thành **integrity vulnerability**.

### 3.1. Tác nhân và năng lực

- Hai người dùng hợp lệ chỉnh cùng một resource vào cùng thời điểm.
- Một attacker gửi nhiều request song song để dùng ưu đãi nhiều lần, vượt quota hoặc double-spend.
- Worker nhận message bị replay từ queue sau khi resource đã đổi owner/tenant.
- Một client giữ bản nháp offline rồi gửi lại revision cũ.
- Một service nội bộ dùng dữ liệu cache stale để ra quyết định chuyển trạng thái.
- Một operator restore backup cũ làm mất hoặc hồi sinh state đã bị thu hồi.

### 3.2. Tài sản và bất biến có nguy cơ

| Tài sản / invariant | Rủi ro cạnh tranh |
|---|---|
| Số dư ví và giao dịch | Hai lệnh chi tiêu đều dựa trên cùng số dư ban đầu |
| Kho hàng hoặc số vé | Bán vượt số lượng hiện có |
| Role/membership | Quyền đã thu hồi bị workflow cũ cấp lại |
| Quy trình phê duyệt | Một quyết định approve áp lên nội dung đã bị thay đổi |
| Ownership tenant | Job cũ sửa resource sau khi chuyển quyền sở hữu |
| Quota/rate limit | Nhiều request vượt giới hạn do check rồi increment không nguyên tử |
| Coupon/credit | Một mã dùng nhiều lần |
| File config | Một lần cập nhật bảo mật bị ghi đè bởi cấu hình stale |
| Xóa/hồi phục dữ liệu | Job tạo lại record bị xóa hoặc ghi đè tombstone |
| Event/outbox | Email, webhook, thanh toán gửi hai lần sau retry |

### 3.3. Phạm vi bảo vệ phải ghi rõ

OCC trên một row không tự bảo vệ **mọi invariant liên bảng**. Một unique index có thể bảo vệ tính duy nhất nhưng không chắc bảo vệ tổng số nhân viên trực ca. Một transaction isolation yếu có thể cho phép **write skew** ngay cả khi mỗi row có version riêng.

Do đó trước khi chọn kỹ thuật, hãy viết các invariant dưới dạng:

~~~text
INV-1: stock_available >= 0 đối với mỗi SKU.
INV-2: một seat_id được bán thành công tối đa một lần.
INV-3: admin quorum của tenant luôn >= số tối thiểu.
INV-4: invoice chỉ APPROVED nếu phiên bản nội dung được phê duyệt
       vẫn chính là phiên bản được commit.
INV-5: tenant A không được sửa resource thuộc tenant B.
INV-6: mỗi payment intent chỉ tạo tối đa một khoản thu cho cùng intent.
~~~

**Mỗi invariant cần biết phạm vi, điểm enforcement và bằng chứng test**. Nếu yêu cầu nằm ở nhiều bản ghi, lựa chọn OCC phải bao trùm phạm vi đó hoặc có transaction/constraint bổ sung.

## 4. Những anomaly cần phân biệt

### 4.1. Lost update

Hai writer đọc cùng giá trị, sau đó cả hai ghi giá trị mới. Writer đến sau làm mất tác động của writer trước.

~~~text
version=5, balance=100
A đọc balance=100, version=5 và định cập nhật thành 90.
B đọc balance=100, version=5 và định cập nhật thành 80.
A ghi thành 90; B ghi thành 80 dù không thấy kết quả A.
~~~

Nếu mỗi writer gửi `expected_version=5` và storage chỉ nhận một mutation rồi tăng version thành 6, writer còn lại nhận conflict.

### 4.2. Check-then-act / TOCTOU

Một điều kiện được kiểm tra tại T0 nhưng hành động tại T1, sau khi điều kiện đã đổi:

~~~python
# KHÔNG AN TOÀN về cạnh tranh:
if inventory.available >= quantity:
    inventory.available -= quantity
    save(inventory)
~~~

Nếu hai request chạy song song, cả hai có thể thấy đủ hàng. **Kiểm tra và giảm số lượng** phải diễn ra nguyên tử hoặc trong transaction có bảo đảm phù hợp.

### 4.3. Write skew

Hai transaction đọc chung một điều kiện toàn cục nhưng ghi **hai row khác nhau**, do đó các version trên từng row đều có thể hợp lệ.

Ví dụ: phải có **ít nhất một quản trị viên đang hoạt động**. Hai admin A và B đều đọc rằng có hai admin, rồi mỗi người deactivate **chính mình**. Các row khác nhau không xung đột trong một số cơ chế snapshot isolation, nhưng sau commit, không còn admin nào.

~~~text
Ban đầu: A.active = true, B.active = true
Tx-A đọc A và B -> sẽ deactivate A
Tx-B đọc A và B -> sẽ deactivate B
Tx-A update row A -> thành công
Tx-B update row B -> thành công
Kết quả: không còn admin hoạt động (bất biến bị phá)
~~~

**OCC trên từng row không nhất thiết bắt được write skew** nếu phạm vi bất biến không được đưa vào điều kiện xung đột. Cần constraint/coordination/transaction isolation thích hợp, ví dụ row aggregate version, serialization, locking hoặc cơ chế bảo toàn quorum đã được thiết kế.

### 4.4. Phantom và predicate anomaly

Một transaction kiểm tra “chưa có reservation nào trùng khoảng thời gian”, rồi transaction khác chèn một reservation phù hợp predicate đó. Nếu chỉ kiểm version của những row đã đọc, **row mới xuất hiện** có thể lọt khỏi điều kiện.

Với bất biến uniqueness/range, có thể cần **unique constraint, exclusion constraint, serializable transaction** hoặc cơ chế đồng bộ tương ứng. Một lần `SELECT COUNT(*)` rồi `INSERT` không bảo đảm tính duy nhất.

### 4.5. ABA problem

Một giá trị đổi `A → B → A`. Nếu chỉ so **giá trị cuối cùng**, caller có thể tưởng trạng thái không đổi, trong khi có những thay đổi trung gian có ý nghĩa.

~~~text
T0  state=ACTIVE, version=10
T1  state=DISABLED, version=11
T2  state=ACTIVE, version=12
T3  Worker cũ so state==ACTIVE -> tưởng chưa đổi
~~~

**Monotonic version** hoặc generation token được thay ở mỗi mutation có ý nghĩa giúp phát hiện chuỗi này. Không dùng timestamp có độ phân giải thấp hoặc hash nội dung đơn thuần thay cho version trong trường hợp cần nhận biết thay đổi đã xảy ra.

### 4.6. Duplicate, replay và out-of-order

Một message có thể được nhận hai lần, hoặc message `v10` đến sau `v11`. OCC có thể chặn một số ghi stale nếu có `expected_version`, nhưng **không tự chứng minh side effect như gửi tiền/email chỉ diễn ra một lần**.

Đối với side effect ngoài transaction, cần **idempotency, trạng thái job, outbox/inbox hoặc reconciliation** theo hợp đồng.

### 4.7. Dirty write, nonrepeatable read và serialization

Không phải mọi anomaly đều được xử lý chỉ bằng OCC ở application. Storage/DB có transaction isolation khác nhau; một số ngăn dirty write, một số chỉ bảo đảm snapshot, và **serializable** nhằm cho kết quả tương đương một thứ tự giao dịch tuần tự (theo semantics engine).

Tính đúng phải được xác minh theo **DB engine, isolation level, cấu trúc query và transaction thực**, không dựa vào tên mức isolation như một lời hứa bao quát mọi trường hợp.

## 5. Versioning và compare-and-swap (CAS) cơ bản

Giả sử một bảng `documents` lưu `id`, `tenant_id`, `content`, `version`. Mỗi mutation tạo một revision mới.

### 5.1. SQL: conditional write nguyên tử

~~~sql
-- Pseudocode SQL áp dụng với hệ DB hỗ trợ cú pháp tương ứng.
UPDATE documents
SET content = :new_content,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version
  AND status = 'DRAFT';
~~~

**Sau lệnh UPDATE, phải kiểm tra affected rows**:

- **1 row:** điều kiện hiện hành khớp; thay đổi được DB chấp nhận. Nếu transaction chưa commit, chưa nên báo thành công cuối cùng.
- **0 row:** có thể do version cũ, trạng thái thay đổi, resource không tồn tại hoặc scope tenant sai. Phân loại lỗi **theo quyền và contract**, không tiết lộ tài nguyên tenant khác.
- **Nhiều hơn 1 row:** nếu ID đáng lẽ duy nhất, schema/điều kiện có vấn đề; không báo “thành công” mà phải xử lý như invariant violation.

**Tác dụng OCC chỉ có khi điều kiện version và mutation là một thao tác nguyên tử trong storage**. Đừng làm một `SELECT` độc lập rồi update thiếu điều kiện version.

### 5.2. Tăng version cho mọi thay đổi có ý nghĩa

Nếu một API cập nhật `owner_id`, `status` hoặc `role` mà không tăng version, caller cũ có thể vượt kiểm tra CAS sau đó. Hãy quyết định **version bao phủ tập trạng thái nào** và bảo đảm mọi đường mutation liên quan (API, batch, import, worker, admin script) tuân thủ.

Những trường được loại ra khỏi version (ví dụ timestamp chỉ dùng cho quan sát) cần có lý do rõ và test. **Version không nên đổi ngẫu nhiên theo read** nếu không có mutation nghiệp vụ, nếu không sẽ gây conflict không cần thiết.

### 5.3. Ai tạo expected version?

Client đọc resource ở version 5 rồi gửi ý định sửa với `expected_version=5`. Đây là **precondition của client**, không phải một thẩm quyền. Server kiểm tra:

1. Caller có quyền trên resource nào?
2. Trường/action sửa có được phép không?
3. Resource hiện hành còn ở version mà ý định dựa vào không?
4. Domain invariants và ranh giới tenant còn đúng ở điểm ghi không?

Kẻ tấn công có thể tự gửi version mới nhất; điều đó **không thay authorization**. OCC không phải cơ chế chống đọc/sửa trái phép độc lập.

### 5.4. CAS có thể dùng ngoài SQL

Một số storage cung cấp compare-and-swap, conditional put hoặc precondition theo ETag/generation. Ví dụ:

~~~text
Read  object generation = 417
Write object IF generation still equals 417
  -> success: new generation
  -> precondition failed: do not overwrite
~~~

Phải đọc contract của backend thật về **atomicity, consistency, version scope và lỗi**. Không suy rằng mọi cache hoặc object store đều hỗ trợ CAS như một database transaction.

## 6. Thiết kế REST API với ETag và If-Match

**Entity Tag (ETag)** là validator của representation HTTP. Một cách phổ biến để hỗ trợ optimistic concurrency là trả **strong ETag** khi GET, rồi yêu cầu client gửi `If-Match` khi cập nhật.

### 6.1. Ví dụ luồng HTTP

~~~http
GET /api/tenants/A/documents/doc-31 HTTP/1.1
Authorization: Bearer TEST_TOKEN

HTTP/1.1 200 OK
ETag: "doc-31-v7"
Content-Type: application/json

{"id":"doc-31","title":"Draft proposal","status":"DRAFT"}
~~~

Client yêu cầu cập nhật:

~~~http
PATCH /api/tenants/A/documents/doc-31 HTTP/1.1
Authorization: Bearer TEST_TOKEN
If-Match: "doc-31-v7"
Content-Type: application/json

{"title":"Revised proposal"}
~~~

Nếu resource vẫn ở revision tương ứng, server có thể cập nhật và trả ETag mới. Nếu phiên bản đã đổi, server từ chối mutation theo precondition:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"https://example.test/problems/stale-version",
 "title":"Resource changed; fetch current representation"}
~~~

### 6.2. Mã trạng thái nên dùng có chủ đích

| Trường hợp | Mã HTTP thường phù hợp | Lưu ý |
|---|---|---|
| Client không gửi precondition bắt buộc | `428 Precondition Required` | Server công bố yêu cầu `If-Match`/precondition |
| `If-Match` không khớp resource hiện hành | `412 Precondition Failed` | Mã phù hợp cho HTTP conditional request |
| Domain state không cho thao tác dù ETag đúng | `409 Conflict` (hoặc mã phù hợp khác) | Ví dụ APPROVED không thể sửa nội dung |
| Request thiếu authentication | `401 Unauthorized` theo giao thức authn | Không lộ state |
| Principal không có quyền | `403 Forbidden` hoặc `404` theo disclosure policy | Không dùng ETag để suy quyền |
| Update đã commit thành công | `200`/`204` | Trả ETag mới khi có ích |
| Request không hợp lệ về schema | `400`/`422` tùy contract | Phân biệt validation và concurrency |

Với HTTP, **If-Match dùng strong comparison**; weak ETag (`W/"..."`) không phù hợp làm successful strong match cho điều kiện `If-Match`. Tránh tự tạo ETag từ một timestamp dễ trùng hoặc từ nội dung không bao quát các thay đổi có ý nghĩa.

### 6.3. ETag và representation có phạm vi riêng

ETag xác minh **representation hoặc selected representation** theo semantics của HTTP. Một ứng dụng có các projection khác nhau cho cùng object (reader/admin/locale/encoding) phải thiết kế validator tương ứng. Nếu dùng một **domain revision** làm cơ sở cho ETag, cần công bố những thay đổi domain nào khiến validator đổi và tránh logic cho phép client bypass bằng representation không cùng phạm vi.

Không biến `If-Match: *` thành “luôn cho phép ghi” nếu policy yêu cầu **exact prior version**. Trong HTTP, dấu `*` có nghĩa kiểm tra resource tồn tại theo semantics của method; nó không chứng minh caller đang dựa trên revision nào. Với API cần chặn lost update, hãy có chính sách về việc chấp nhận/từ chối wildcard.

### 6.4. Các đường không dùng HTTP vẫn phải kiểm version

Nếu REST PATCH đòi ETag nhưng batch import, gRPC update hoặc queue consumer cập nhật row mà không có expected version, attacker hoặc lỗi worker vẫn có thể làm mất dữ liệu. **Enforcement phải ở đường mutation chung hoặc ở storage**, không chỉ trong một controller HTTP.

## 7. Optimistic locking trong ORM: tiện nhưng không tự đủ

Nhiều ORM hỗ trợ optimistic locking bằng trường version hoặc metadata tương đương, ví dụ annotation `@Version` của một số hệ Java persistence. Điều quan trọng là **một session ORM không tự bảo đảm mọi bulk query và native SQL đều dùng version**.

### 7.1. Mô hình ORM minh họa

~~~java
// Pseudocode minh họa cú pháp JPA-like; không phải project thực thi.
@Entity
class Project {
    @Id
    String id;

    String tenantId;
    String name;

    @Version
    long version;
}
~~~

Khi ORM thực hiện optimistic update, có thể sinh điều kiện tương đương:

~~~sql
UPDATE projects
SET name = :name,
    version = :new_version
WHERE id = :id
  AND version = :old_version;
~~~

Tuy nhiên:

- Nếu tenant isolation chỉ nằm trong code gọi trước đó, truy vấn vẫn có thể cần **tenant/resource scoped enforcement**.
- Một lệnh **bulk update/native SQL** có thể bypass cơ chế version của ORM.
- Callback/trigger, migration, import và job khác có thể thay row ngoài đường entity flush.
- Lỗi `OptimisticLockException` thường xuất hiện khi flush/commit, không nhất thiết ngay khi setter chạy.
- Annotation `@Version` không xác minh action/field-level permissions.

### 7.2. Mapping từ DTO đến domain command

Không bind nguyên JSON body vào entity có `version` và `role` rồi `save`. DTO cần chỉ có field được cho phép; version là **precondition do client công bố**, không phải một trường để overwrite.

~~~text
UpdateProjectNameRequest {
  new_name: string
  expected_version: integer
}

Domain command:
  update_project_name(actor, tenant, project, new_name, expected_version)

Protected fields:
  tenant_id, owner_id, status, role, version-managed-by-storage
~~~

### 7.3. Tác động ngoại vi phải chờ commit

Nếu code gửi webhook “project updated” trước khi transaction flush và xảy ra optimistic conflict, bên nhận đã nhận event cho một thay đổi **chưa từng commit**. Dùng outbox hoặc cơ chế đồng bộ event với committed state theo contract (xem mục sau).

## 8. Conditional mutation an toàn trong dịch vụ đa tenant

### 8.1. Anti-pattern: kiểm quyền rồi update theo ID

~~~python
# KHÔNG AN TOÀN: có cửa sổ TOCTOU và thiếu điều kiện scope khi ghi.
def update_project_bad(actor, project_id, new_name):
    project = repository.get(project_id)
    if policy.can(actor, "project:update", project):
        project.name = new_name
        repository.save(project)  # Có thể ghi theo id, thiếu version/tenant.
~~~

Lỗ hổng có thể có:

- Một job chuyển owner/tenant sau khi policy check nhưng trước write.
- User khác vừa sửa cùng project, thay đổi bị ghi đè.
- `repository.save` cập nhật nhiều field ngoài ý định.
- Khi storage conflict, code thử lại bằng update không version.
- Role/tenant từ client hoặc cache stale được dùng làm authority.

### 8.2. Mã giả dịch vụ có conditional write

~~~python
def rename_project(request, project_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    dto = parse_rename_project_dto(request.body)
    if not dto.expected_version_is_present:
        return response(428)

    try:
        with database.transaction() as tx:
            project = tx.get_scoped_project(
                project_id=project_id,
                tenant_id=actor.authorized_tenant,
            )
            if project is None:
                return response(404)

            # Object/action authorization dựa trên state có thẩm quyền.
            if not policy.can(actor, "project:rename", project):
                return response(403)
            require_valid_name(dto.new_name)
            require_domain_state(project.status, allowed={"DRAFT", "ACTIVE"})

            # Atomic conditional write. Không tự đánh dấu thành công trước COMMIT.
            affected = tx.rename_if_unchanged(
                project_id=project.id,
                tenant_id=project.tenant_id,
                expected_version=dto.expected_version,
                expected_state=project.status,
                new_name=dto.new_name,
            )
            if affected != 1:
                raise StaleOrUnauthorizedState()

            tx.append_outbox_event(
                event_type="project.renamed.v1",
                project_id=project.id,
                tenant_id=project.tenant_id,
            )
        return response(200)
    except StaleOrUnauthorizedState:
        return response(409)  # Mapping theo hợp đồng API cụ thể.
    except PolicyUnavailable:
        return response(503)
~~~

**Đây là mã giả giáo dục**: database API, transaction semantics, xử lý lỗi và cách lấy authorized tenant là giả định đã triển khai đúng. Nếu precondition đến từ HTTP `If-Match`, lỗi không khớp nên được ánh xạ theo semantics `412`. Với tài nguyên không tồn tại hoặc thuộc tenant khác, không phản hồi thông tin phân biệt nếu disclosure policy không cho phép.

### 8.3. Ràng buộc tenant ở điểm ghi

Truy vấn nên có cả `tenant_id` và `version` trong điều kiện, nhưng:

- Điều kiện tenant phải đến từ **membership/ownership/grant đã được xác minh**, không chỉ từ body.
- Nếu resource có thể chuyển tenant trong transaction khác, có thể cần transaction isolation/lock hoặc invariant chuyển quyền tương ứng.
- RLS/DB IAM có thể là lớp phòng vệ bổ sung.
- Với grant cross-tenant hợp lệ, policy phải diễn đạt rõ scope, không đơn giản loại bỏ tất cả truy vấn liên tenant.

Một version chính xác **không phải vé thông hành**: caller có thể biết version 5 của B, nhưng vẫn không được ghi B.

## 9. Bất biến nghiệp vụ: OCC trên một row khác với tính đúng toàn hệ thống

### 9.1. Hàng tồn kho: giảm số lượng nguyên tử

Khi đặt `q` đơn vị, một lệnh SQL điều kiện có thể giữ bất biến `available >= 0`:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku_id = :sku_id
  AND tenant_id = :authorized_tenant
  AND available >= :quantity
  AND version = :expected_version;
~~~

Nếu row count = 0, không được tự tạo đơn thành công. Cần phân biệt đã hết hàng, stale version và không có quyền theo contract. **Quan trọng:** nếu hệ thống có nhiều đường reservation/fulfillment, tất cả đều phải giữ invariant tương ứng.

Một cách khác là dùng **atomic conditional decrement** theo số lượng mà không yêu cầu client đọc version trước; tùy bài toán, cách đó có thể giảm conflict giả. OCC là công cụ, còn **điều kiện kinh doanh** mới là mục tiêu.

### 9.2. Tính duy nhất: dùng constraint thật

Để bảo đảm mỗi `seat_id` chỉ được bán một lần, một schema có thể áp **unique constraint** trên tổ hợp business key (chẳng hạn event + seat với điều kiện trạng thái cần thiết).

~~~sql
-- Ví dụ mô hình đơn giản: seat bán tối đa một lần cho mỗi event.
CREATE UNIQUE INDEX unique_sold_seat
ON seat_sales (event_id, seat_id);
~~~

Hành động `SELECT xem seat chưa bán` rồi `INSERT` sẽ có race. Unique constraint chặn cả khi hai transaction cùng thấy “chưa bán”, với cách xử lý lỗi duplicate rõ. Nếu có trạng thái cancelled/reissued, key/index và invariant phải được thiết kế theo vòng đời thật; không sao chép lệnh trên khi business rules khác.

### 9.3. Chuyển tiền: bất biến hai tài khoản

Một transfer gồm ít nhất:

1. Xác minh actor được phép chuyển từ tài khoản nguồn.
2. Kiểm tra nguồn đủ tiền theo đơn vị nhỏ nhất và hạn mức.
3. Ghi trừ nguồn, cộng đích và ledger **nhất quán**.
4. Không cho request lặp tạo hai chuyển khoản.

OCC ở row nguồn có thể ngăn hai request cùng dùng version cũ, nhưng **không tự bảo đảm ghi nguồn và đích cùng commit**, hoặc payment provider chỉ thực thi một lần. Cần **database transaction, constraint, idempotency và giao thức với external system** thích hợp.

### 9.4. Invariant thuộc nhiều row

Ví dụ “luôn có ít nhất một approver còn hoạt động”, “tổng quota dùng của tenant không vượt hạn mức” hoặc “không có hai lịch đặt phòng trùng nhau” có thể không được bảo vệ bằng CAS từng row riêng.

Phương án cân nhắc:

- Dùng một **aggregate row/version** đại diện invariant để tạo xung đột khi cần.
- Sử dụng **constraint/index** ở DB (unique, check, exclusion hoặc mô hình tương đương).
- Dùng transaction ở **serializable isolation** và retry khi serialization failure.
- Sử dụng khóa/serialization theo resource nếu workload và môi trường phù hợp.
- Thiết kế state machine/ledger để thao tác không thể phá invariant ngay cả khi chạy đồng thời.

**Lựa chọn phải dựa vào mô hình dữ liệu và DB engine thật.** Tăng version của một record không giúp nếu hai transaction thay đổi hai record không có điểm xung đột.

## 10. Transaction isolation: OCC không phải “serializable miễn phí”

### 10.1. Các mức isolation giải quyết những vấn đề khác nhau

| Cơ chế/mức khái niệm | Điều thường hướng tới | Cảnh báo |
|---|---|---|
| **Read committed** | Mỗi statement chỉ thấy dữ liệu đã commit theo DB semantics | Multi-statement read có thể thay đổi, cần conditional write |
| **Repeatable read** | Đọc lại một số dữ liệu ổn định hơn trong transaction | Behavior với phantom/write skew phụ thuộc DB engine |
| **Snapshot isolation** | Transaction đọc từ một snapshot nhất quán | Có thể xảy ra write skew trên những row khác nhau |
| **Serializable** | Kết quả tương đương một thứ tự giao dịch tuần tự | Có thể cần retry serialization failure; throughput/lock tradeoff |
| **Row-level optimistic CAS** | Chỉ ghi nếu row revision/condition khớp | Không tự bảo vệ predicate/multi-row invariants |
| **Pessimistic locking** | Ngăn/tuần tự hóa một số truy cập cạnh tranh trong transaction | Deadlock, lock contention và timeouts |

Không nên dựa vào bảng như một danh sách bảo đảm tuyệt đối cho mọi SQL engine. PostgreSQL, MySQL/InnoDB và các hệ thống phân tán có semantics và triển khai khác nhau. Cần **kiểm chứng bằng concurrency tests trên storage thực tế**.

### 10.2. Snapshot isolation và write skew

Hai transaction đều đọc điều kiện `count(active_admins) >= 2` rồi cập nhật hai row khác nhau. Nếu snapshot isolation chỉ kiểm conflict ghi trên cùng row, cả hai có thể commit và phá quorum. Một **serializable transaction**, **quorum guard row**, hoặc **cơ chế khóa đại diện invariant** có thể bảo vệ tùy engine/thiết kế.

### 10.3. Serialization failure không phải lỗi ngẫu nhiên để bỏ qua

Khi DB từ chối transaction vì serialization conflict, ứng dụng có thể **retry toàn bộ transaction từ dữ liệu mới**, trong giới hạn và với side effect đã được thiết kế idempotent.

Không được:

~~~python
# KHÔNG AN TOÀN:
try:
    commit_with_serializable()
except SerializationFailure:
    commit_without_checks()  # Mở đường ghi không còn invariant.
~~~

Retry chỉ hợp lệ nếu:

- Re-read và re-evaluate domain/policy trong transaction mới.
- Không tái sử dụng một approval hoặc giá trị stale ngoài scope.
- Không lặp external side effect đã thực hiện trước rollback.
- Giới hạn retry, backoff và xử lý khi xung đột kéo dài.

### 10.4. Đừng giữ transaction suốt thời gian người dùng chỉnh sửa

Một user có thể mở màn hình trong vài giờ; giữ DB lock/transaction cho tới khi bấm Save làm giảm availability nghiêm trọng. OCC với version/ETag phù hợp hơn cho khoảng thời gian dài này. Các giao dịch ngắn để commit tại điểm cuối vẫn có thể cần lock/isolation mạnh.

## 11. Idempotency khác optimistic concurrency

**OCC** hỏi: “State có còn đúng phiên bản mà action này dựa vào không?”.

**Idempotency** hỏi: “Cùng một intent/request được giao lại có tạo thêm tác động ngoài ý định không?”.

Hai câu hỏi khác nhau:

| Tình huống | OCC xử lý? | Idempotency xử lý? |
|---|---|---|
| Hai user chỉnh tài liệu từ version 5 | Có thể chặn lost update | Một idempotency key riêng mỗi user không ngăn conflict |
| Retry cùng payment sau timeout | Version có thể đổi, nhưng chưa đủ kết luận giao dịch nào đã chạy | Key theo intent giúp trả kết quả cũ và tránh charge lặp |
| Queue gửi lại event `order.shipped` | Version có thể chặn state cũ trong DB | Consumer còn cần dedupe side effect email/webhook |
| Hai request giảm stock cạnh tranh | Conditional update bảo vệ available | Key ngăn lặp cùng đơn hàng/ý định |
| Actor gửi lại approve từ revision cũ | Revision binding có thể chặn | Key không làm approval stale trở thành hợp lệ |

### 11.1. Request key phải ràng buộc đúng intent

Ví dụ:

~~~http
POST /api/payments HTTP/1.1
Idempotency-Key: intent-047
Content-Type: application/json

{"invoice_id":"inv-17","amount_minor":120000}
~~~

Server không chỉ check “đã thấy key chưa?” mà nên có **atomic durable idempotency record** ràng buộc key với actor/tenant, action, payload/intent fingerprint, trạng thái và thời hạn theo policy. Cùng key với nội dung khác cần lỗi rõ; không xử lý như request mới một cách âm thầm.

### 11.2. Tạo effect và ghi kết quả phải nhất quán

Nếu hệ thống charge provider thành công rồi crash trước khi lưu kết quả, một lần retry có thể tạo charge thứ hai trừ khi provider/idempotency design có cơ chế chống lặp. OCC ở bảng nội bộ **không tự biến external charge thành exactly-once**.

Mẫu phù hợp có thể gồm:

- Durable intent và idempotency key.
- Transaction nội bộ để tạo outbox event.
- Provider idempotency hoặc đối soát theo transaction reference.
- State machine có `PENDING/PROCESSING/CONFIRMED/FAILED`.
- Worker retry/reconcile, không đoán kết quả khi timeout.

### 11.3. Retry after conflict cần phân biệt nguyên nhân

Với chỉnh sửa văn bản, tự retry trên version mới bằng cách ghi nguyên dữ liệu cũ có thể **xóa thay đổi của người khác** — tức làm mất mục đích bảo vệ OCC. Với một phép tăng counter có tính kết hợp, retry bằng **re-read và cộng delta** có thể phù hợp nếu business invariant cho phép.

**Không có chính sách retry chung cho mọi mutation**. Dựa trên ý nghĩa nghiệp vụ, dữ liệu client định sửa và loại side effect.

## 12. OCC trong queue, worker và xử lý bất đồng bộ

Một yêu cầu không phải lúc nào cũng cập nhật DB ngay khi nhận HTTP request. Nhiều hệ thống tạo job, đưa vào queue và để worker xử lý sau vài giây, vài giờ, thậm chí sau khi cấu hình/ownership đã đổi. Nếu payload chỉ chứa `resource_id` và giá trị cần ghi, worker dễ áp dụng **một ý định đã lỗi thời** lên trạng thái mới.

### 12.1. Event chứa dữ liệu không đồng nghĩa là quyền ghi

Ví dụ message:

~~~json
{
  "job_id": "job-581",
  "tenant_id": "tenant-A",
  "document_id": "doc-84",
  "new_status": "APPROVED",
  "expected_version": 12
}
~~~

Message được parse đúng schema không chứng minh:

- Producer có quyền phát lệnh approve.
- `tenant_id` và `document_id` đang thuộc cùng phạm vi được cấp.
- Approval còn hiệu lực cho **version 12**.
- Worker chưa xử lý `job_id` ở lần giao trước.
- Resource hiện tại chưa chuyển owner, bị thu hồi hoặc đổi trạng thái.

Worker có thể có DB credential quyền cao vì nhiệm vụ kỹ thuật, nhưng không được dùng **quyền kỹ thuật** để thay thế **quyền nghiệp vụ** của action. Đây là cách một consumer biến thành *confused deputy*.

### 12.2. Payload nên tham chiếu job authoritative

Một thiết kế có thể lưu ý định và trạng thái kiểm soát trong job store, chỉ đưa `job_id` qua queue:

~~~text
ApprovalJob {
  job_id
  tenant_id
  resource_id
  expected_resource_version
  approval_reference
  requested_action
  requested_by
  authorization_scope / policy context reference
  status: PENDING | CLAIMED | SUCCEEDED | FAILED | CANCELLED
  created_at
  expires_at
}

Queue envelope:
  job_id
  message_id
  schema_version
~~~

**Job store không tự là nguồn quyền tuyệt đối.** Quyền của producer tạo job, tính toàn vẹn record, status transition, hạn dùng và điều kiện reauthorization tại execution phải được định nghĩa. Một số workflow cho phép quyền được đóng băng theo **capability có hạn**, trong khi workflow khác bắt buộc kiểm tra lại quyền hiện hành khi worker chạy.

### 12.3. Claim job bằng conditional update

~~~sql
-- Mã giả SQL: chỉ một worker được claim cùng job ở state PENDING.
UPDATE jobs
SET status = 'CLAIMED',
    claim_generation = claim_generation + 1,
    claimed_by = :worker_id
WHERE job_id = :job_id
  AND status = 'PENDING'
  AND claim_generation = :expected_generation
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Nếu affected rows = 0, worker không được tự xử lý job như thể đã claim thành công. Với hệ thống có **lease**, cần xét deadline và cách worker cũ hành động sau khi lease hết hạn.

### 12.4. Fencing token để chống worker cũ

Giả sử worker A nhận lease generation 41, bị dừng lâu; lease hết hạn và worker B nhận generation 42. Nếu A tỉnh lại rồi ghi kết quả mà không có điều kiện, nó có thể ghi đè dữ liệu đã được B xử lý.

~~~text
T0  Worker A claim lease generation=41
T1  A ngưng hoạt động lâu
T2  Lease A hết hạn, B claim generation=42
T3  B ghi kết quả với generation=42
T4  A tiếp tục ghi bằng generation=41  <- phải bị từ chối
~~~

**Fencing token** là generation tăng đơn điệu được bên nhận write kiểm tra. Để có tác dụng, chính **storage hoặc hệ thống nhận side effect** phải từ chối generation cũ; đặt token trong message rồi không kiểm tra nó khi ghi là vô ích.

Một distributed lock hoặc lease không tự bảo đảm **exclusivity vĩnh viễn** khi có pause, network partition hay timeout. Cần quan sát consistency contract của lock service và backend đích.

### 12.5. At-least-once delivery và replay

Nhiều broker có thể giao message nhiều lần. Thiết kế nên xác định:

1. Consumer xử lý lại cùng `message_id` như thế nào?
2. Duplicate có thể làm tăng counters, gửi email hoặc thanh toán lặp không?
3. Khi event version cũ đến sau version mới, có bị ghi đè không?
4. Quyền của producer, tenant, object còn hợp lệ không?
5. Khi xử lý một bước thành công nhưng ack queue lỗi, lần retry sẽ làm gì?

Một inbox/deduplication record có unique key, cùng với conditional update domain state, có thể giúp xử lý an toàn. **Dedupe theo ID không thay kiểm tra version**: hai message ID khác nhau vẫn có thể sửa cùng resource từ trạng thái stale.

### 12.6. Ví dụ worker phê duyệt có kiểm soát

~~~python
# Mã giả giáo dục; transaction, policy và job store là các abstraction.
def execute_approval_job(message, worker_identity):
    require_authorized_workload(worker_identity, "approval-worker")
    job = job_store.get_authoritative_job(message["job_id"])
    if job is None or job.is_expired() or job.status != "PENDING":
        raise JobRejected()

    with repository.transaction() as tx:
        # Claim và kiểm tra state/version phải là một giao dịch phù hợp.
        claimed = tx.claim_job_if_pending(
            job_id=job.id,
            expected_generation=job.claim_generation,
        )
        if not claimed:
            raise JobConflict()

        document = tx.get_document_scoped(job.tenant_id, job.resource_id)
        if document is None:
            raise JobRejected()
        require_valid_approval_authority(job, document)
        if document.version != job.expected_resource_version:
            raise StaleApproval()

        updated = tx.approve_document_if_version(
            tenant_id=job.tenant_id,
            document_id=job.resource_id,
            expected_version=job.expected_resource_version,
            approval_reference=job.approval_reference,
        )
        if updated != 1:
            raise StaleApproval()
        tx.mark_job_succeeded(job.id)
        tx.insert_outbox_event_once(job.id, "document.approved.v1")
~~~

Tùy kiến trúc, claim job có thể cần lease và transaction riêng, còn việc gọi policy service không thể nằm trong DB transaction. Mẫu trên diễn đạt **những điều kiện phải liên kết**, không phải cam kết mọi hệ thống phân tán đều có một transaction bao trùm. Nếu không có atomic cross-service operation, cần state machine và cơ chế compensation/reconciliation thích hợp.

## 13. Cache, replica và consistency: version đọc ở đâu?

OCC thường cần **expected version** từ lần đọc trước; tuy nhiên dữ liệu có thể đến từ cache, replica hoặc CDN, không phải primary database. Điều này ảnh hưởng trải nghiệm và đôi khi tác động đến tính đúng nếu mutation implementation dựa trên stale state.

### 13.1. Stale read không nhất thiết phá integrity nếu write đúng

Nếu client đọc revision 17 từ replica trong khi primary đã ở revision 18, một update `If-Match: "v17"` tới primary với atomic CAS sẽ bị từ chối. **Hệ thống vẫn bảo vệ lost update**, nhưng phát sinh conflict có thể tránh được nếu đọc mới hơn.

Ngược lại, nếu server đọc cache version 17 rồi dùng lệnh `UPDATE ... WHERE id = ?` **không có điều kiện version**, cache stale có thể dẫn đến lost update.

| Kiến trúc đọc/ghi | Điều kiện bảo vệ |
|---|---|
| Read primary, write CAS primary | Phù hợp nếu version/transaction đúng |
| Read replica stale, write CAS primary | Thường an toàn về lost update, nhưng tăng conflict |
| Read cache stale, write không CAS | Không an toàn |
| Read cache và CAS chỉ trong cache, DB write sau | Không bảo đảm DB integrity nếu không có liên kết nguyên tử |
| Write primary CAS, invalidate cache | Giữ integrity ở primary; cần thiết kế cache coherence |
| Multi-primary hoặc eventual storage | Phải hiểu conditional write/consistency scope ở từng region |

### 13.2. Cache key và tenant isolation

Một cache record `project:42` có thể được dùng bởi nhiều tenant nếu key không chứa scope hoặc ID không bảo đảm duy nhất toàn cục. OCC không giúp khi service đã trả **dữ liệu tenant khác**. Cần:

- Tenant/resource-scoped cache key khi phù hợp.
- Kiểm tra quyền đọc ngay cả trên cache hit.
- Không dùng role cached đã thu hồi như authority vô thời hạn.
- Version/TTL/invalidation phù hợp với consistency contract.
- Không ghi kết quả stale từ cache đè primary.

### 13.3. Read-your-writes và UX

Sau khi update thành công, client có thể đọc từ replica và nhận revision cũ. Người dùng có thể tưởng Save thất bại hoặc gửi lại update. Một hệ thống có thể dùng primary read sau write, session consistency, version-aware cache hoặc trả representation mới từ commit.

**Read-your-writes** là yêu cầu trải nghiệm/consistency riêng; OCC giúp nhận biết conflict nhưng không tự bảo đảm replica đã bắt kịp.

### 13.4. Revision và timestamp

Dùng `updated_at` làm version có thể gặp:

- Độ phân giải thời gian không đủ cho nhiều update liên tiếp.
- Clock skew giữa nodes.
- Một số đường mutation không đổi timestamp.
- Timezone/serialization làm mất độ chính xác.

Một **integer revision tăng đơn điệu trong transaction** hoặc storage-provided generation token thường dễ mô hình hóa hơn. UUID/timestamp có thể được dùng theo thiết kế khác, nhưng phải chứng minh **unique/change detection** đúng nhu cầu.

## 14. Stale approval và thay đổi quyền trong workflow

Concurrency không chỉ liên quan dữ liệu thường mà còn liên quan **quyết định bảo mật**.

### 14.1. Phê duyệt phải gắn với đúng phiên bản

Một quản lý phê duyệt yêu cầu chuyển 1.000.000 đồng ở version 8. Sau khi được duyệt, người tạo sửa số tiền thành 10.000.000 đồng ở version 9. Nếu worker chỉ nhìn `approved=true` rồi thanh toán amount mới nhất, approval đã bị **tách khỏi nội dung đã duyệt**.

~~~text
T0  Payment request v8: amount=1.000.000
T1  Approver A approves hash/scope của v8
T2  Request thay đổi thành v9: amount=10.000.000
T3  Execute dùng approval của v8 cho v9   <- phải bị từ chối
~~~

Giải pháp:

- Approval record tham chiếu **resource ID, tenant, revision hoặc canonical digest** và phạm vi action.
- Khi đổi field có ý nghĩa, approval cũ trở nên stale hoặc cần phê duyệt lại.
- Execution kiểm tra **đúng phiên bản đã duyệt** ở điểm commit.
- Quyền phê duyệt và quyền thực thi không mặc định là một quyền.
- Audit ghi phiên bản được duyệt và phiên bản thật sự được thực thi.

### 14.2. Approval digest không thay thế quyền

Một hash đúng của payload chỉ chứng minh liên hệ tới nội dung nếu encoding/canonicalization và nguồn hash được bảo vệ. Nó không chứng minh người ký/caller có quyền hay approval chưa bị thu hồi.

Tương tự, `approved=true` trong JSON là một **giá trị dữ liệu**, không phải quyết định từ policy engine.

### 14.3. Role bị thu hồi giữa hai bước

User A từng là approver lúc tạo job. Đến khi worker chạy, vai trò đã bị thu hồi. Chính sách cần xác định rõ:

- Quyền phải **còn hiệu lực tại execute** hay approval được lưu như một delegated capability có hạn?
- Capability có bị ràng buộc với amount, tenant, target, expiry, approval ID và version không?
- Sự kiện revoke có hủy các approval/job đang chờ không?
- Worker lấy trạng thái policy từ nguồn có tính mới phù hợp hay cache stale?

Không có một cách duy nhất đúng cho mọi nghiệp vụ, nhưng phải **xác định policy trước khi viết job**, không để behavior mặc định của queue quyết định.

### 14.4. Separation of duties và concurrency

Nếu chính sách yêu cầu người tạo không được tự phê duyệt, check này phải diễn ra trong workflow có state đáng tin. Việc creator ID thay đổi sau approval hoặc một account tự cấp role giữa hai bước phải được kiểm soát bằng invariant và version/authorization phù hợp.

Nếu hai approver cùng phê duyệt, hệ thống cần xác định việc ghi hai audit event, đếm quorum, chặn duplicate và xử lý kết quả cuối bằng **atomic state transition**.

## 15. Multi-resource integrity và quyết định chọn cơ chế

Nhiều bài toán không có một row nào biểu diễn đầy đủ invariant. Trường hợp điển hình là chuyển tiền, quản trị quorum, đặt lịch và inventory nhiều kho.

### 15.1. Thiết kế theo aggregate/invariant boundary

Nếu invariant là “tổng quota dùng của tenant không vượt 100”, đừng chỉ thêm version vào từng `usage_event` rồi mong chúng tự xung đột. Cần một điểm quyết định chung:

~~~text
TenantQuota {
  tenant_id
  used_units
  limit_units
  version
}

ConsumeQuota(tenant_id, delta, expected_version):
  atomic update IF used_units + delta <= limit_units
  increment version
  append usage event trong transaction phù hợp
~~~

Khi nhiều actor đồng thời consume quota, điều kiện trên một aggregate row có thể đảm bảo invariant tốt hơn check tổng qua nhiều rows rồi insert. Đổi lại, quota row có thể trở thành **hotspot**.

### 15.2. Chọn một kỹ thuật theo dạng invariant

| Loại yêu cầu | Cơ chế chính cân nhắc | Lý do |
|---|---|---|
| Không ghi đè chỉnh sửa cùng object | Version CAS / strong ETag | Chặn stale writer |
| Chỉ một record theo business key | Unique/exclusion constraint | Chặn phantom/duplicate insert |
| Counter không âm | Atomic conditional increment/decrement | Điều kiện và mutation trên cùng nguồn |
| Quorum nhiều record | Serializability, aggregate guard, lock hoặc state machine | Row versions riêng không bắt write skew |
| Chuyển số dư giữa hai tài khoản trong cùng DB | Transaction + invariants + idempotency | Nhiều mutation phải commit nhất quán |
| Giao dịch qua nhiều service | Durable intent, saga/outbox, compensation/reconciliation | Không có ACID transaction chung dễ dàng |
| Job retry/lease | Idempotency + CAS job state + fencing | Chống duplicate/stale worker |
| Chuyển tenant/owner | Ownership revision + reauthorization + scoped write | Ngăn stale quyền và data isolation error |
| Tạo tài nguyên có approval | Approval-bound revision/digest + state transition | Ngăn approve một nội dung rồi execute nội dung khác |

Đừng áp một giải pháp “thêm `version` cho mọi bảng” mà không định nghĩa **phạm vi xung đột và tính đúng**.

### 15.3. Distributed transaction và external side effects

Trong microservice, một database commit không thể tự rollback email đã gửi, charge tại payment provider hoặc thao tác trong storage bên ngoài. Phải chọn rõ:

- **At-most-once effect** khi mất request có thể chấp nhận được?
- **At-least-once delivery** cùng idempotency tại consumer?
- **Exactly-once business outcome** cần loại bằng chứng/đối soát nào, dù delivery có thể lặp?
- Có compensating action thật sự đảo ngược được không, hay chỉ tạo nghiệp vụ bù trừ?

Ví dụ refund không làm một charge đã xảy ra “chưa từng xảy ra”; nó là **một giao dịch mới** với dấu vết riêng. Từ “atomic” phải được nêu **theo phạm vi tài nguyên/transaction cụ thể**.

### 15.4. Outbox và inbox: liên kết state với thông báo

Một mẫu thông dụng:

~~~mermaid
flowchart TD
    REQ["Authorized command"] --> TX["DB transaction"]
    TX --> STATE["CAS update domain state"]
    TX --> OUT[("Insert outbox event")]
    STATE --> COMMIT{"Commit thành công?"}
    OUT --> COMMIT
    COMMIT -- "Không" --> FAIL["No committed state / no durable outbox"]
    COMMIT -- "Có" --> RELAY["Outbox relay"]
    RELAY --> BROKER["Broker at-least-once delivery"]
    BROKER --> INBOX["Consumer dedupe / inbox"]
    INBOX --> EFFECT["Idempotent side effect hoặc reconciliation"]
~~~

Mục tiêu là **transaction lưu domain state và outbox record cùng commit** khi cùng DB hỗ trợ. Relay có thể publish trùng nếu crash sau publish nhưng trước khi đánh dấu, vì vậy consumer vẫn phải chống lặp.

**Không gọi external provider trực tiếp bên trong DB transaction và kỳ vọng rollback DB cũng rollback provider.** Nếu cần làm vậy vì lý do cụ thể, phải phân tích failure mode và thời gian giữ khóa; thường một outbox/intent được thiết kế cẩn thận sẽ dễ quản lý hơn.

### 15.5. Fencing cho nhiều hệ thống

Nếu một worker đã mất lease vẫn có khả năng gửi lệnh đến provider bên ngoài **không hiểu fencing token**, CAS ở job store có thể chặn cập nhật job state nhưng không chặn provider thực thi lệnh cũ. Cần dùng **provider-side idempotency**, capability có hạn, workflow trạng thái hoặc reconciliation theo khả năng của hệ thống nhận.

## 16. Xử lý conflict và retry an toàn cho người dùng

### 16.1. Conflict không phải lúc nào cũng là lỗi kỹ thuật

Một client gửi `expected_version=7` và gặp version 8 có thể cần:

- Thông báo “Tài liệu đã được người khác chỉnh sửa”.
- Trả phiên bản hiện hành nếu người gọi có quyền xem.
- Cho người dùng so sánh/merge các thay đổi.
- Hủy thao tác nếu state mới không còn cho phép.
- Yêu cầu approval mới nếu nội dung bảo mật đã đổi.

**Không tự retry bằng cách bỏ precondition** để “giữ trải nghiệm mượt”. Điều này chuyển conflict có thể xử lý thành lost update khó phát hiện.

### 16.2. Khi nào auto-retry hợp lý?

| Mutation | Có thể auto-retry? | Điều kiện |
|---|---|---|
| Tăng bộ đếm truy cập không nhạy cảm | Thường có thể | Delta có tính đúng khi recompute, bounded retry |
| Thêm phần tử vào set | Có thể | Semantics idempotent và uniqueness rõ |
| Thay toàn bộ nội dung tài liệu | Không nên tự ghi đè | Cần merge hoặc người dùng quyết định |
| Approve payment revision | Không tự chuyển sang revision mới | Phê duyệt phải gắn đúng nội dung |
| Giảm tồn kho để bán hàng | Chỉ theo policy bán hàng | Recheck available và intent, không oversell |
| Cấp quyền admin | Thường cần kiểm lại toàn bộ điều kiện | Không bỏ separation of duties hoặc role bounds |
| Retry charge provider | Cần idempotency/reconciliation | Không tự tạo intent mới sau timeout |

### 16.3. Backoff, giới hạn và hotspot

Nếu 1.000 request đều đọc version 1 rồi đồng thời CAS, phần lớn sẽ conflict. Tự retry ngay có thể tạo **retry storm**.

Biện pháp:

- Bounded retries với backoff và jitter khi thích hợp.
- Sửa abstraction để dùng atomic delta thay vì read-modify-write nếu hợp lệ.
- Partition hotspot, dùng queue/serialization theo key hoặc đổi mô hình aggregate.
- Metrics về conflict rate, retry count và latency.
- Circuit breaker/overload protection không làm fail-open.
- Xác định max number of attempts trước khi trả conflict cho client.

### 16.4. Hiển thị lỗi không làm lộ dữ liệu

Nếu user tenant A gửi resource ID thuộc B, không nên trả “version hiện hành của B là 12” chỉ để giúp xử lý OCC. Response theo disclosure policy có thể là `404` hoặc `403` mà **không cung cấp body/ETag của đối tượng ngoài quyền**.

Đừng dùng conflict response để liệt kê owner, role hoặc trạng thái nghiệp vụ nhạy cảm của resource mà caller không được xem.

### 16.5. Retry khi không biết commit thành công chưa

Nếu kết nối đứt sau khi DB commit nhưng trước khi response đến client, client có thể không biết request thành công hay không. OCC có thể thấy version đã tăng và trả conflict ở lần lặp, dù **chính request đó** đã được xử lý.

Giải pháp tùy contract:

- Idempotency key ghi kết quả durable cùng intent.
- Query trạng thái operation bằng operation ID.
- Một response rõ rằng request đã được ghi nhận trước đó.
- Không đoán từ version mismatch rằng request cũ chắc chắn thất bại.

Đây là ví dụ vì sao **concurrency control và idempotency phải phối hợp**.

## 17. Cẩn trọng với “optimistic lock” giả

### 17.1. Anti-pattern: kiểm version ngoài transaction

~~~python
# KHÔNG AN TOÀN: hai worker có thể cùng qua if-check.
current = db.get(document_id)
if current.version == expected_version:
    db.update_content_by_id(document_id, new_content)
~~~

Muốn giữ integrity, **điều kiện phải ràng buộc với write** hoặc transaction/isolation phải chứng minh không có gap TOCTOU.

### 17.2. Anti-pattern: version nằm hoàn toàn trong client

~~~python
# KHÔNG AN TOÀN: caller điều khiển cả version sau update.
db.save({
    "id": request["id"],
    "content": request["content"],
    "version": request["version"] + 1,
})
~~~

Client được phép **nêu expected version**, không được tự quyết định version authoritative của DB hoặc bỏ qua constraint.

### 17.3. Anti-pattern: chỉ một đường cập nhật tăng version

REST controller dùng CAS, còn cron worker chạy:

~~~sql
UPDATE documents SET status = 'ARCHIVED' WHERE id = :id;
~~~

Nếu câu SQL này không tăng hoặc kiểm version phù hợp, client vẫn đang có version cũ có thể update và phá state. Phải kiểm kê **mọi đường mutation**: API, admin, batch, import, migration, queue, RPC, SDK và maintenance.

### 17.4. Anti-pattern: kiểm optimistic conflict sau side effect

~~~python
# KHÔNG AN TOÀN: email đã gửi dù DB commit bị conflict.
send_email("Document approved")
document.status = "APPROVED"
orm.save(document)  # Có thể OptimisticLockException.
~~~

Ưu tiên ghi **outbox trong cùng transaction** với conditional domain mutation, hoặc dùng trạng thái/compensation rõ nếu không thể.

### 17.5. Anti-pattern: bắt mọi conflict rồi ghi đè

~~~python
# KHÔNG AN TOÀN:
try:
    save_with_expected_version(record)
except OptimisticConflict:
    save_without_version(record)
~~~

Lỗi conflict là **tín hiệu bảo vệ dữ liệu**. Bỏ điều kiện trong nhánh lỗi là phá control.

### 17.6. Anti-pattern: dùng khóa bên ngoài mà không chứng minh tính đúng

Một distributed mutex, cache lock hoặc per-process lock có thể không bao phủ:

- Nhiều instance/region chạy song song.
- Worker bị pause rồi tiếp tục sau lease expiry.
- Endpoint legacy không dùng cùng khóa.
- Các lệnh sửa DB ngoài lock protocol.

Nếu dùng lock, phải xác định quyền sở hữu, lease/fencing, failure handling và backend enforcement. **OCC/constraints ở nguồn dữ liệu vẫn có thể cần** làm lớp cuối.

### 17.7. Anti-pattern: so hash JSON không ổn định

Một số hệ thống dùng hash của serialization làm revision. Nếu thứ tự key/format thay đổi mà dữ liệu tương đương, có thể tạo conflict giả; nếu hash bỏ qua một field có ý nghĩa, có thể **không phát hiện sửa đổi**. Nếu chọn digest làm precondition, canonicalization, collision assumptions và scope phải được review.

### 17.8. Anti-pattern: mâu thuẫn giữa policy check và state dùng để ghi

Nếu policy cho phép dựa trên snapshot `status=DRAFT` nhưng tại lúc conditional write status đã thành `PUBLISHED`, lệnh update chỉ theo version (được tăng ở những đường không nhất quán) có thể bỏ qua domain condition. Cần đưa **state liên quan đến policy** vào vùng được bảo vệ: transaction, compare predicate và mọi đường mutation phải cùng tuân thủ.

### 17.9. Anti-pattern: mọi version conflict đều là tấn công

Nhiều conflict là cạnh tranh bình thường, đặc biệt trong collaboration. Metrics cần phân biệt nguồn, tần suất và tác động; không tự khóa tài khoản người dùng chỉ vì có conflict vài lần. Nhưng sự gia tăng bất thường của conflict/conditional-write failures trong thao tác nhạy cảm có thể cần theo dõi an ninh.

## 18. Case study xuyên suốt: duyệt hóa đơn trong SaaS đa tenant

### 18.1. Bối cảnh và bất biến

Nền tảng **Aurora Billing** có tenant **Aster** và **Boreal**. Nhân viên Aster tạo hóa đơn, người duyệt khác phê duyệt nội dung, và payment worker gửi yêu cầu thu tiền tới nhà cung cấp.

~~~text
Invoice {
  invoice_id
  tenant_id
  creator_id
  amount_minor
  currency
  status: DRAFT | SUBMITTED | APPROVED | PAID | CANCELLED
  approved_version
  approved_by
  version
}

PaymentIntent {
  intent_id
  invoice_id
  tenant_id
  approved_invoice_version
  idempotency_key
  status
}
~~~

**Các bất biến cần giữ:**

1. Chỉ actor được cấp quyền mới có thể sửa hoặc duyệt hóa đơn thuộc tenant tương ứng.
2. Khi hóa đơn được APPROVED, nội dung dùng tính tiền là nội dung **đã được phê duyệt**.
3. Một invoice không được tạo hai khoản thu thực cho cùng payment intent.
4. Hóa đơn PAID không được quay lại DRAFT bằng một request/worker stale.
5. Một yêu cầu đối với Aster không được thay đổi hoặc nhận thông tin riêng của Boreal.
6. Retry, crash, failover và việc provider trả timeout không được biến thành thu phí lặp vô kiểm soát.

### 18.2. Thiết kế sai ban đầu

~~~python
# KHÔNG AN TOÀN: ví dụ cố ý chứa concurrency và authorization bugs.
def approve_invoice_bad(request, invoice_id):
    invoice = database.get_invoice(invoice_id)
    if request.user.is_logged_in and invoice.status == "SUBMITTED":
        invoice.status = "APPROVED"
        database.save(invoice)
        queue.publish({"type": "charge", "invoice_id": invoice_id})
    return response(200)
~~~

Những vấn đề:

- Authentication không chứng minh **quyền duyệt đúng tenant/object**.
- `database.get_invoice` và `save` thiếu tenant scope và version CAS.
- Không kiểm tra separation of duties hoặc workflow approver.
- Nội dung invoice có thể đổi sau khi approve nhưng trước khi charge.
- Queue publish không nhất quán với DB commit.
- Worker charge có thể nhận duplicate message hoặc chạy lại sau timeout.
- Trả `200` ngay cả khi không có mutation hoặc không xác định kết quả thật.

**Chỉ thêm một field `version` vào entity sẽ không sửa toàn bộ những lỗi đó.**

### 18.3. Thiết kế mục tiêu: state machine có revision

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit(v)
    SUBMITTED --> DRAFT: withdraw(v)
    SUBMITTED --> APPROVED: approve(exact v)
    APPROVED --> PAID: provider outcome + reconcile
    DRAFT --> CANCELLED: cancel(v)
    SUBMITTED --> CANCELLED: cancel(v)
    APPROVED --> CANCELLED: cancel if business rules allow
~~~

Mỗi transition phải:

- Được authorize theo **actor–action–resource–tenant**.
- Xác minh **expected version và expected state** ở điểm ghi nguyên tử.
- Không tự nới quy tắc khi gặp conflict.
- Có event/intent gắn với transaction đã commit.
- Xác định tác động đối với approval, payment và audit.

Một transition từ APPROVED sang CANCELLED **không phải lúc nào cũng hợp lệ**: nếu charge đã diễn ra, workflow có thể phải dùng refund/reversal và không được tùy tiện viết lại lịch sử.

### 18.4. Transaction phê duyệt

~~~sql
-- SQL minh họa: tên cột và cú pháp có thể khác DB thật.
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :approver_id,
    approved_version = :expected_version,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND creator_id <> :approver_id;
~~~

**Điều kiện `creator_id <> approver_id` chỉ thể hiện một phần separation of duties.** Phải kiểm tra role/quyền approver, không để caller tự khai `approver_id`, và xét các bất biến khác như hạn mức, currency, customer state và data classification.

Khi affected rows = 1 và transaction chuẩn bị commit, có thể tạo outbox event **trong cùng transaction** với thông tin như:

~~~json
{
  "event_type": "invoice.approved.v1",
  "tenant_ref": "Aster",
  "invoice_ref": "inv-A31",
  "approved_invoice_version": 18,
  "approval_reference": "approval-581"
}
~~~

Đây chỉ là schema ví dụ. Không đưa raw customer/payment credentials vào event nếu consumer không cần, và không coi `approved_invoice_version` do event tự khai là thẩm quyền độc lập với DB/job authoritative.

### 18.5. Một request đồng thời sửa invoice

~~~text
T0  Invoice SUBMITTED v18, amount=500.000
T1  Approver đọc v18
T2  Creator sửa amount -> transaction cập nhật v19
T3  Approver gửi approve expected v18
T4  UPDATE ... WHERE version=18 -> 0 rows
T5  Không có approval commit và không tạo outbox charge
~~~

Nếu transaction approve commit trước, creator update theo v18 phải conflict hoặc bị chặn vì state không còn cho phép sửa. **Cả hai thứ tự hợp lệ đều giữ invariant**, thay vì dựa vào việc request nào “nhanh hơn”.

### 18.6. Worker thực hiện payment

Một payment worker nên dựa trên **durable payment intent** liên kết:

- Invoice ID, tenant và approved revision.
- Amount/currency được chốt theo business rule.
- Provider/account đúng tenant.
- Idempotency key theo intent và trạng thái đã xử lý.
- Kết quả provider có reconciliation reference.

Nếu worker bị crash sau khi provider báo charge thành công nhưng trước khi DB lưu `PAID`, lần xử lý lại phải **hỏi lại bằng intent/reference** hoặc dựa trên provider idempotency. Không tự tạo payment intent mới chỉ vì invoice version vừa tăng.

### 18.7. Cần kiểm tra cả dữ liệu đã dùng để ra quyết định

Invoice amount có thể không đổi nhưng **tỷ giá, tax rule, discount eligibility hoặc customer status** thay đổi sau approval. Nếu business invariant phụ thuộc các dữ liệu đó, phải xác định chúng được:

- Snapshot và gắn vào approved calculation.
- Version-bound tới đúng policy/config lúc approve.
- Re-evaluate tại execute với điều kiện/phê duyệt lại nếu cần.

**OCC ở riêng invoice row không bảo vệ một quyết định phụ thuộc dữ liệu ngoài row** nếu những dependency không nằm trong miền kiểm soát.

### 18.8. Bảng kiểm một thiết kế đạt yêu cầu

| Vấn đề | Chứng cứ cần thu |
|---|---|
| Approve đúng tenant | Negative test Aster approver với invoice Boreal |
| Không approve stale version | Race test update v18 vs approve v18 |
| Separation of duties | Creator tự approve bị chặn |
| External charge không lặp | Timeout/retry/provider idempotency test |
| Payment amount đúng | Reconcile approved snapshot với request tới provider |
| Không có orphan event | DB commit failure không publish event không có state |
| Worker không replay state cũ | Job version/intent/revocation tests |
| Không rò tenant khác qua conflict | Response không lộ ETag, owner hoặc amount của Boreal |
| Phục hồi sau crash | Durable intent, replay và reconciliation runbook |

## 19. Security invariants cho optimistic concurrency

Các bất biến dưới đây là **tiêu chí thiết kế và kiểm thử**, không phải khẳng định một hệ thống đã đạt khi chưa có kết quả thực nghiệm.

| ID | Bất biến phải giữ | Bằng chứng |
|---|---|---|
| OC-01 | Mọi mutation thuộc phạm vi OCC có precondition state/version được kiểm soát | Mutation inventory và conditional write tests |
| OC-02 | Compare và write diễn ra nguyên tử hoặc bằng giao thức tương đương có chứng minh | Storage transaction/CAS integration test |
| OC-03 | Mọi đường sửa resource liên quan đều cập nhật revision có ý nghĩa | API, batch, worker, admin, trigger review |
| OC-04 | Version/ETag không thay authentication và object authorization | Cross-tenant/forbidden action tests |
| OC-05 | Sai precondition không được commit hoặc phát side effect trái phép | Before/after DB, outbox và provider capture |
| OC-06 | CAS affected rows được kiểm tra; 0 row không được coi thành công | SQL/ORM conflict tests |
| OC-07 | Stale request không ghi đè state đã được thay đổi | Two-writer lost-update tests |
| OC-08 | Domain state chuyển theo state machine/invariant hợp lệ | State-transition và negative tests |
| OC-09 | Invariant trên nhiều row được kiểm soát vượt phạm vi row version đơn lẻ | Write-skew/phantom tests |
| OC-10 | Uniqueness được cưỡng chế tại nguồn dữ liệu phù hợp | Concurrent insert/unique constraint tests |
| OC-11 | Client thiếu precondition bắt buộc bị từ chối | HTTP 428/contract tests |
| OC-12 | HTTP If-Match/ETag dùng semantics strong validator phù hợp | 412, weak/wildcard ETag tests |
| OC-13 | Conflict không làm lộ dữ liệu/ETag của resource ngoài quyền | Tenant/BOLA disclosure tests |
| OC-14 | Retry OCC không bỏ version, authorization hoặc invariant | Fault/retry tests |
| OC-15 | Idempotency key ràng buộc với đúng intent/actor/tenant/payload | Duplicate/mismatch key tests |
| OC-16 | Side effect ngoài DB không xảy ra dựa trên transaction thất bại | Outbox/commit-failure tests |
| OC-17 | Queue/job không tin version, tenant hoặc approval do producer tự khai | Producer/workload authority tests |
| OC-18 | Message trùng, replay và out-of-order không đảo state trái phép | Inbox/deduplication/version tests |
| OC-19 | Worker stale/lease expired không ghi đè worker mới | Fencing/claim-generation tests |
| OC-20 | Cache/replica stale không trở thành authority cho mutation | Cache/primary CAS tests |
| OC-21 | Approval gắn đúng revision/nội dung đã được chấp thuận | Change-after-approval tests |
| OC-22 | Role/owner/tenant thay đổi được xét khi execute | Revocation/ownership race tests |
| OC-23 | Transaction isolation được lựa chọn theo invariant thực tế | Serializable/write-skew tests |
| OC-24 | Timeout hoặc unknown commit outcome có cơ chế tra cứu/đối soát | Retry-after-timeout tests |
| OC-25 | Thay đổi schema hoặc API version không mở đường bypass OCC | Legacy/rollback/compatibility tests |
| OC-26 | Conflict, retry và reconciliation có observability/audit đủ nhưng không rò secret | Telemetry/redaction review |

### 19.1. Phân biệt bằng chứng “có version” và “giữ invariant”

Một bảng có cột `version` và ORM có `@Version` chưa đủ. Bằng chứng mạnh hơn phải cho thấy:

1. Những thao tác đồng thời thực sự bị phát hiện đúng.
2. Không tồn tại đường mutation bypass version.
3. Những bất biến nhiều row được bảo vệ ở transaction/constraint phù hợp.
4. Sau lỗi và retry, event/payment/outbox và trạng thái cuối nhất quán.
5. Tenant và quyền được kiểm tra trước khi lộ/ghi dữ liệu.

### 19.2. Các rủi ro còn lại

Ngay cả khi OCC hoạt động đúng, hệ thống vẫn có thể gặp:

- Một chủ thể được cấp quyền quá rộng cố ý ghi giá trị sai.
- Điều kiện nghiệp vụ bị định nghĩa sai hoặc thiếu constraint.
- SQL injection trên query khác.
- Message giả mạo từ producer có quyền vượt mức.
- Dữ liệu nhạy cảm bị lộ qua cache/log/error.
- External provider xử lý lặp nếu không có idempotency tại ranh giới nhận.

OCC là **một lớp trong defense in depth**, không phải một chứng nhận an toàn tổng thể.

## 20. Ma trận kiểm thử concurrency và integrity

Nên triển khai test với transaction/database/backend **thật hoặc môi trường tương đương đủ chính xác**. Mock tuần tự thường không tái tạo được interleaving, lock contention, serialization errors hay snapshot semantics.

### 20.1. Lost update, version và HTTP precondition

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | Hai client đọc v5 rồi sửa cùng record | Tối đa một CAS v5 thành công; client còn lại nhận conflict |
| T02 | Một client sửa với expected v4 khi DB v5 | Không commit, không phát event |
| T03 | Client thiếu `If-Match` khi API bắt buộc | Trả `428` hoặc hợp đồng tương ứng, không mutation |
| T04 | Strong ETag chính xác | Update được xét tiếp theo quyền/domain rules |
| T05 | Weak ETag `W/"v5"` trong If-Match | Không được coi là strong match thành công |
| T06 | Client gửi `If-Match: *` khi policy yêu cầu exact revision | Không dùng wildcard để bypass revision requirement |
| T07 | Client gửi version hiện hành nhưng thiếu permission | Bị từ chối, không ghi |
| T08 | Client A biết ID/version resource B | Không update/lộ ETag ngoài tenant |
| T09 | PATCH làm đổi một field nhưng ORM ghi mọi field stale | Không làm mất thay đổi field của actor khác |
| T10 | Bulk SQL không dùng ORM version | CI/integration test phát hiện và không bỏ qua OCC |
| T11 | Client cố tự đặt version=999 trong DTO | Server không cho overwrite revision authoritative |
| T12 | Hai update hợp lệ cùng kết quả cuối nhưng khác intent | Kết quả conflict/idempotency đúng contract |

### 20.2. Invariants, TOCTOU và transaction

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T13 | Hai request cùng mua vé cuối | Không có hai sale thành công cho cùng seat |
| T14 | Hai request cùng giảm tồn kho từ 1 | Không có stock âm và không xác nhận quá số lượng |
| T15 | Hai admin đồng thời tự deactivate | Không phá bất biến tối thiểu một admin |
| T16 | Hai reservation đồng thời cho cùng time slot | Unique/exclusion/serializable constraint bảo vệ |
| T17 | Hai transaction cùng tiêu quota gần giới hạn | Không vượt limit sau commit |
| T18 | Transfer gồm debit và credit, transaction bị lỗi giữa chừng | Không mất cân bằng ledger theo contract |
| T19 | Policy check khi owner=A, trước write owner đổi B | Không ghi khi scope thay đổi ngoài quyền |
| T20 | Resource v8 đổi `ACTIVE→DISABLED→ACTIVE` | Version/generation nhận biết ABA |
| T21 | Trigger/admin job thay state giữa hai requests | Revision/invariant cũng được bảo vệ |
| T22 | Transaction ở snapshot isolation gây write skew | Test thấy rủi ro hoặc chứng minh control bổ sung ngăn |
| T23 | Serializable transaction gặp serialization failure | Retry toàn transaction an toàn, có giới hạn |
| T24 | Hai request thêm cùng business key | Unique constraint chặn duplicate |

### 20.3. Approval, quyền và workflow

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T25 | Approve invoice v8, creator sửa thành v9 trước execute | Approval v8 không được dùng cho v9 |
| T26 | Creator thử tự approve trong workflow SoD | Bị từ chối dù version mới nhất |
| T27 | User mất role trước khi pending job chạy | Reauthorization/delegation contract được thực thi |
| T28 | Resource chuyển từ tenant A sang B khi job đang queue | Worker không update sai tenant |
| T29 | Approval record bị sửa digest/scope sau khi duyệt | Bị từ chối hoặc yêu cầu approval mới |
| T30 | Worker có credential admin nhưng message tự khai `approved=true` | Không thực thi nếu thiếu authorization authoritative |
| T31 | Two approvers đồng thời đạt quorum | Quorum và audit chính xác, không double count |
| T32 | State `PAID` gặp request stale đưa về `DRAFT` | Transition bị chặn |
| T33 | Invoice amount không đổi nhưng tax policy thay | Quy tắc snapshot/re-evaluation được kiểm chứng |
| T34 | API trả conflict của resource ngoài quyền | Không lộ owner, revision, nội dung hoặc trạng thái |

### 20.4. Queue, retry, cache và external effects

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T35 | Broker giao cùng message hai lần | Không nhân đôi side effect ngoài contract |
| T36 | Message v10 đến sau v11 | Không hồi sinh state cũ |
| T37 | Worker A lease=41 hết hạn, worker B lease=42 ghi xong | A không ghi được bằng generation cũ |
| T38 | Ack queue thất bại sau khi DB commit | Retry không tạo event/charge duplicate |
| T39 | DB commit thất bại sau khi chuẩn bị outbox | Không publish event như thể state đã commit |
| T40 | Relay publish outbox rồi crash trước khi mark done | Consumer idempotent với delivery lặp |
| T41 | Provider charge thành công nhưng response timeout | Retry/reconciliation không charge lại cùng intent |
| T42 | Cùng idempotency key nhưng payload khác | Conflict/error theo contract, không xử lý như intent mới |
| T43 | Cache trả version cũ, primary đã mới | CAS ở primary từ chối update stale |
| T44 | Read replica chậm sau successful write | UX/read-after-write theo consistency contract |
| T45 | Hai worker dùng cùng job nhưng khác message ID | CAS job state bảo vệ, không dựa chỉ vào message ID |
| T46 | Retry storm trên hotspot | Bounded backoff/rate limit, không fail-open |

### 20.5. Fault injection, compatibility và recovery

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T47 | DB connection mất sau commit, client không nhận response | Operation lookup/idempotency xác định kết quả an toàn |
| T48 | Policy engine timeout trước conditional write | Không bỏ authorization để tiếp tục |
| T49 | Deadlock/serialization error | Retry có giới hạn, re-read và không side effect thừa |
| T50 | App rollback về version cũ không kiểm version | Deployment/compatibility gate chặn bypass |
| T51 | Migration đổi version column/trigger | Mọi mutation bảo toàn revision contract |
| T52 | Data restore đưa record về state cũ | Recovery workflow xử lý event replay/quyền/stale revisions |
| T53 | Tenant deletion chạy cùng job import cũ | Không hồi sinh dữ liệu đã xóa trái policy |
| T54 | Provider không hỗ trợ idempotency nhưng nhận retry | Có reconciliation/compensation và rủi ro được công bố |
| T55 | DB unique constraint lỗi khi insert cạnh tranh | Không retry thành bản ghi khác ngoài business intent |
| T56 | Outbox/DLQ chứa PII hoặc secret | Logging/data minimization kiểm soát quyền và retention |

**Các kịch bản trên là kế hoạch kiểm thử**, chưa phải kết quả đã chạy. Nên dùng dữ liệu giả lập trong môi trường được phép; không tạo giao dịch thanh toán thật hoặc thử lock/race gây gián đoạn trên production chỉ để chứng minh một kiểm thử.

### 20.6. Mã giả test hai writer cùng revision

~~~python
# Pseudocode, dùng barrier để tăng khả năng tái hiện interleaving.
project = fixture.create_project(tenant="A", version=7, name="Original")
barrier = TestBarrier(parties=2)

def contender(new_name):
    snapshot = repository.read(project.id, tenant="A")
    assert snapshot.version == 7
    barrier.wait()
    return service.rename_if_version(
        actor=fixture.authorized_editor("A"),
        project_id=project.id,
        expected_version=7,
        new_name=new_name,
    )

results = run_concurrently(
    lambda: contender("Name-A"),
    lambda: contender("Name-B"),
)
assert sum(result.committed for result in results) == 1

stored = repository.read(project.id, tenant="A")
assert stored.version == 8
assert stored.name in {"Name-A", "Name-B"}
assert exactly_one_committed_rename_audit_event(project.id)
~~~

**Hạn chế:** barrier trong test giúp tạo tình huống cạnh tranh nhưng không bảo đảm mọi interleaving. Cần lặp test, inject delay ở điểm có ý nghĩa, và dùng storage thật để xác minh CAS/transaction. Không phụ thuộc duy nhất vào việc chạy hai thread một lần rồi kết luận không có race.

### 20.7. Mã giả test write skew

~~~python
# Mã giả mô tả bất biến, không phải test đã chạy.
fixture.set_active_admins(tenant="A", users=["admin-1", "admin-2"])
fixture.force_two_transactions_to_read_same_admin_snapshot()

results = run_concurrently(
    lambda: deactivate_self_as("admin-1"),
    lambda: deactivate_self_as("admin-2"),
)

active = repository.count_active_admins(tenant="A")
assert active >= 1
assert not both_deactivations_committed_if_that_breaks_invariant(results)
~~~

Nếu test bị fail, **không sửa bằng cách thêm version cho riêng row A và B** mà không tạo điểm xung đột chung. Cần thay mô hình invariant hoặc isolation, rồi chạy lại test có interleaving tương đương.

### 20.8. Tiêu chí kết quả ngoài HTTP status

Một test concurrency nên đối chiếu:

- Trạng thái **DB đã commit** và revision cuối.
- Row count và uniqueness/constraints.
- Audit actor/action/resource/version/result.
- Outbox, inbox, job status và số lần publish.
- Provider-side effect thực tế trong test sandbox.
- Cache/replica, stale event, retry và DLQ.
- Phân quyền tenant và các field nhạy cảm trong response lỗi.

`409` hoặc `412` là tín hiệu hữu ích, nhưng nếu DB đã ghi sai trước khi trả conflict thì **security invariant vẫn thất bại**.

## 21. Bài tập thực hành: quản lý quota và quyền của tenant

Một nền tảng quản lý tài liệu có hai tenant **Orchid** và **Maple**. Mỗi tenant được phép tạo tối đa 100 tài liệu hoạt động. User có role `editor` có thể tạo, sửa hoặc xóa bản nháp; role `approver` được phê duyệt tài liệu; hệ thống phải luôn có ít nhất một tenant administrator.

### 21.1. Thiết kế ban đầu

~~~text
POST /documents
  SELECT count(*) WHERE tenant_id = input.tenant_id
  if count < 100: INSERT document

PATCH /documents/{id}
  SELECT document
  if user.canEdit(document): UPDATE document WHERE id=?

POST /documents/{id}/approve
  if request.body.approved: UPDATE status='APPROVED'

POST /users/{id}/deactivate
  if count(active_admins) > 1: UPDATE user.active=false

Worker:
  Queue message {document_id, tenant_id, action, payload}
  Worker có quyền ghi mọi tenant; không kiểm version.

Cache:
  document_cache[document_id] lưu full entity và version.
~~~

### 21.2. Yêu cầu

1. Xác định **ít nhất tám race conditions hoặc lỗi integrity/authorization** trong thiết kế.
2. Viết invariant chính xác cho quota, approve, role quorum và cross-tenant ownership.
3. Đề xuất nơi nên dùng **CAS, unique/conditional insert, serializable transaction hoặc guard row**, giải thích lựa chọn.
4. Thiết kế HTTP contract cho PATCH với strong `ETag` và `If-Match`.
5. Thiết kế worker job gắn revision, nguồn quyền, expiry, idempotency và fencing.
6. Phân biệt retry `create document`, `rename document` và `approve document` khi conflict.
7. Viết **sáu negative tests, ba test concurrency và hai fault-injection tests**.
8. Mô tả bằng chứng cần kiểm tra trong DB, cache, outbox, audit và các hệ thống bên ngoài.

### 21.3. Gợi ý phân tích

**Những lỗi cần phát hiện:**

- Count-then-insert quota không nguyên tử → tạo vượt 100.
- `input.tenant_id` không phải nguồn thẩm quyền của tenant.
- PATCH theo ID thiếu tenant/version → BOLA, lost update và TOCTOU.
- Approval dựa vào `approved=true` tự khai, không gắn revision/actor quyền.
- Đếm admin rồi update hai row riêng → write skew, có thể mất admin cuối.
- Worker tin payload queue và có DB role quá rộng → confused deputy.
- Worker thiếu version/CAS → message cũ ghi đè state mới.
- Cache keyed bằng document ID không có tenant scope → rò dữ liệu/sai authority.
- Retry hoặc duplicate message có thể nhân side effect.
- Không có precondition và atomic outbox → event cho state chưa commit.

### 21.4. Đề xuất bảo vệ quota

Thay count-then-insert riêng lẻ bằng **tenant quota aggregate** có conditional update nguyên tử trong transaction liên kết với việc insert:

~~~sql
-- Mã giả trong transaction:
UPDATE tenant_quotas
SET used = used + 1,
    version = version + 1
WHERE tenant_id = :authorized_tenant
  AND used < quota_limit;

-- Chỉ insert document nếu đúng một quota row được cập nhật,
-- trong cùng transaction để không tăng quota khi insert thất bại.
INSERT INTO documents (id, tenant_id, status, version)
VALUES (:new_id, :authorized_tenant, 'DRAFT', 1);
~~~

Đồng thời, cần xử lý việc xóa/restore document, reconcile quota, chống duplicate request và khả năng lock contention. Một giải pháp khác có thể dùng transaction serializable khi DB/data model phù hợp. **Không tự coi row quota là đủ** nếu các đường import/restore bỏ cập nhật quota.

### 21.5. Đề xuất bảo vệ admin quorum

Có thể đặt một guard resource/aggregate đại diện cho trạng thái quản trị tenant, rồi update atomically khi deactivate, hoặc dùng serializable transaction với kiểm tra quorum được chứng minh bằng test. Cần xác định trường hợp tạo thêm admin, revoke role, user bị khóa, tài khoản service và hành động bulk.

Chỉ thêm `@Version` vào từng user entity **không chặn được** hai transaction thay đổi hai user khác nhau.

### 21.6. Gợi ý bộ test thực hành

| Bài test | Điều kiện chấp nhận |
|---|---|
| Hai editor tạo document khi quota còn 1 | Chỉ một create hợp lệ; quota không vượt limit |
| Hai admin cùng deactivate bản thân | Không kết thúc với zero active admin |
| Hai editor rename doc từ cùng v5 | Chỉ một CAS thắng; người còn lại conflict |
| Editor Orchid gửi ID của Maple | Không sửa hoặc lộ dữ liệu Maple |
| Approve trên bản v6 sau khi content lên v7 | Approval v6 bị từ chối hoặc yêu cầu lại |
| Queue message trùng | Không tạo duplicate outbox/webhook |
| Worker có role rộng nhưng job từ producer sai quyền | Không thực thi |
| Cache trả v4 khi primary v5 | Không overwrite bằng v4 |
| Policy timeout trước execute | Không fail-open |
| DB commit lỗi sau outbox insert dự định | Không có committed event không có state |
| Worker A lease hết hạn sau khi B claim | A bị fencing tại điểm ghi |

### 21.7. Đánh giá lời giải

Một lời giải tốt **không chỉ có nhiều cột version**. Nó phải chứng minh từng invariant tại **nguồn có thẩm quyền** và qua **tất cả đường mutation**, kể cả khi interleaving không theo thứ tự lý tưởng, hệ thống trả timeout hoặc một worker có quyền kỹ thuật cao hơn actor ban đầu.

## 22. Review kiến trúc, CI/CD và vận hành

### 22.1. Review trước khi code

1. **Inventory resources và mutation paths**: REST, RPC, worker, import, batch, admin, migration.
2. Viết **domain/security invariants** ở dạng có thể kiểm thử.
3. Xác định **phạm vi nhất quán**: một row, một aggregate, nhiều row, nhiều database hay external provider.
4. Chọn **CAS/version, transaction isolation, constraint, state machine, lock/fencing** theo phạm vi.
5. Xác định **actor, tenant, resource và quyền ở điểm ghi**, không chỉ ở điểm đọc.
6. Thiết kế contract **If-Match/version, conflict handling, retry và idempotency**.
7. Thiết kế event/side effect qua **outbox/inbox hoặc cơ chế tương đương**, không giả định external transaction.
8. Chọn expected state, revision binding cho approval/tenant transfer.
9. Thiết kế lỗi, timeout, unknown commit outcome và recovery/reconciliation.
10. Xác định cách test interleavings và hiệu năng dưới contention.

### 22.2. Checklist review pull request

| Câu hỏi | Nếu trả lời “Có”, cần làm gì? |
|---|---|
| Một code path mới cập nhật row có version? | Chứng minh version được kiểm tra/tăng đúng |
| Có bulk/native SQL bỏ qua ORM? | Test conditional predicates và trigger/constraint |
| Có lệnh “SELECT rồi UPDATE/INSERT”? | Xem TOCTOU/phantom, dùng atomic operation/transaction |
| Invariant liên nhiều row? | Review write skew và isolation/guard mechanism |
| Có callback/email/payment trước commit? | Review outbox, idempotency và failure path |
| Có retry sau conflict/timeout? | Re-read, reauthorize và không replay destructive action |
| Có job kéo dài hoặc distributed lease? | Review fencing/revocation/claim generation |
| Đọc từ cache hoặc replica? | CAS primary và consistency/read-after-write contract |
| Có thay owner/tenant/role? | Review stale policy, approvals, grants và resource scope |
| Có ETag hoặc expected_version từ client? | Không dùng như authentication/permission |
| Có endpoint legacy/import/admin script? | Chứng minh không bypass OCC/constraints |
| Có provider side effect không rollback được? | Reconciliation và durable intent |

### 22.3. Kiểm thử tích hợp trên database thật

Mock có thể xác nhận code gọi `rename_if_version`, nhưng không chứng minh transaction isolation của DB hoặc affected-row semantics. Trong CI nên có:

- Test với **engine/isolation level tương ứng production**.
- Controlled interleavings bằng barrier, transaction hooks hoặc fault injection.
- Stress test lặp để tăng xác suất phát hiện anomaly.
- Unique/constraint violation tests.
- HTTP precondition/ETag tests.
- Worker replay/fencing/idempotency tests.
- Outbox/commit/retry/timeout scenarios.
- Cross-tenant authorization và disclosure tests.

Đối với hệ thống phân tán, có thể bổ sung test network partition, restart và multi-region failover **trong môi trường được phép**, cùng kiểm tra behavior của storage backend thật.

### 22.4. Metrics và cảnh báo

Các tín hiệu hữu ích:

- `optimistic_conflict_total` theo operation và tenant scope đã giảm nhạy cảm.
- Retry attempts, retries exhausted và transaction serialization failures.
- Contention/hotspot trên aggregate/resource ID được mã hóa/ẩn khi cần.
- Số job stale/expired/duplicate và fencing reject.
- Outbox lag, inbox duplicate, DLQ volume, reconciliation backlog.
- Payment/notification results không khớp committed state.
- Số lần role/owner/approval đổi trong khi job đang chờ.

**Không log toàn bộ document, payment body, token hoặc PII chỉ để quan sát conflict.** Có thể log version trước/sau, loại action, correlation ID an toàn, policy decision và error category trong phạm vi phân quyền của telemetry.

### 22.5. Runbook xử lý xung đột tăng đột biến

1. Kiểm tra release, schema migration hoặc worker mới có bỏ qua version không.
2. Xác định hotspot và phân biệt xung đột thật với stale cache/replica.
3. Kiểm tra retry storm, queue replay và outbox duplicate.
4. Đối chiếu số lượng side effect/provider calls với số committed intents.
5. Không tắt OCC hoặc bỏ conditional predicate để giảm tỷ lệ lỗi tạm thời.
6. Giảm tải/serialize theo resource nếu thích hợp, tăng quan sát và sửa logic.
7. Nếu invariant đã bị phá, kích hoạt quy trình reconciliation/incident response với bằng chứng và audit.

### 22.6. Đánh giá quyết định kiến trúc (ADR)

Một ADR tốt cần ghi:

~~~text
Decision:
  Dùng version CAS cho PATCH document và transaction serializable
  hoặc quota guard cho create khi gần hạn mức.

Invariant:
  Không lost update; quota không vượt limit; không cross-tenant mutation.

Assumptions:
  DB engine, isolation, số writer/giây, khả năng retry, replica lag.

Failure behavior:
  Conflict -> không commit, trả code theo contract.
  Policy outage -> deny/defer.
  Provider timeout -> intent lookup/reconcile, không charge lại tùy tiện.

Trade-offs:
  Conflict/latency dưới hotspot, metadata version, complexity của outbox.

Evidence:
  Concurrency tests, constraint tests, fault injection,
  tenant negative tests và runtime metrics.
~~~

Những giả định có thể thay khi workload tăng hoặc DB chuyển vùng; ADR cần được cập nhật nếu cơ chế bảo vệ không còn phù hợp.

## 23. Checklist cuối: optimistic concurrency và integrity

- [ ] Đã liệt kê tài sản, domain invariants và các security invariants cần bảo vệ.
- [ ] Đã xác định phạm vi invariant: row, aggregate, multi-row hay cross-service.
- [ ] Mọi mutation trong scope có expected version/state hoặc cơ chế tương đương đúng.
- [ ] So sánh version và ghi dữ liệu là một thao tác nguyên tử tại storage.
- [ ] Affected rows/ORM optimistic conflict được xử lý; không coi 0 rows là thành công.
- [ ] Mọi đường API, batch, worker, admin, import, migration và legacy cùng giữ version/invariant.
- [ ] Version tăng cho mọi thay đổi có ý nghĩa, kể cả role/owner/status nếu contract yêu cầu.
- [ ] Không sử dụng timestamp/hash không đủ bảo đảm như một version đáng tin.
- [ ] Client chỉ đề xuất expected version; không tự overwrite version authoritative.
- [ ] HTTP PATCH/PUT có precondition phù hợp, strong ETag/If-Match và status code rõ.
- [ ] Không dùng `If-Match: *` như đường bỏ kiểm exact revision khi chính sách yêu cầu.
- [ ] Authorization theo actor–action–resource–tenant chạy độc lập với OCC.
- [ ] Conflict response không lộ version hoặc metadata resource ngoài quyền.
- [ ] Domain state machine và expected state được kiểm ở điểm commit.
- [ ] Invariant nhiều row được bảo vệ bằng constraint/aggregate/serializable/locking thích hợp.
- [ ] Uniqueness, nonnegative counters và quota có enforcement tại nguồn dữ liệu.
- [ ] Đã test lost update, write skew, phantom, ABA và TOCTOU phù hợp threat model.
- [ ] Đã phân biệt OCC, idempotency, locking, fencing và transaction isolation.
- [ ] Auto-retry chỉ thực hiện khi semantics cho phép, có re-read và bounded backoff.
- [ ] Retry không bỏ precondition, quyền hoặc approval; không overwrite nội dung stale.
- [ ] Unknown commit outcome có operation lookup/idempotency/reconciliation.
- [ ] External side effect gắn với committed intent qua outbox/workflow phù hợp.
- [ ] Inbox/dedupe ngăn message trùng gây side effect sai.
- [ ] Job state/lease/fencing token chặn worker cũ ghi đè worker mới.
- [ ] Producer/queue không tự cấp quyền qua field `approved` hoặc tenant ID tự khai.
- [ ] Approval gắn đúng resource version/digest và quyền tại thời điểm cần thiết.
- [ ] Revoke role, transfer tenant, delete và restore không bị job stale vượt ranh giới.
- [ ] Cache/replica chỉ hỗ trợ đọc; primary write giữ CAS và data scope phù hợp.
- [ ] Có test contention, restart, retry, timeout, transaction rollback và provider duplicate.
- [ ] Test thực tế kiểm DB state, event, cache, audit, job và side effect, không chỉ HTTP status.
- [ ] CI/CD chặn đường legacy hoặc rollback version bỏ enforcement.
- [ ] Có metrics conflict/retry/fencing/reconciliation và runbook xử lý hotspot.
- [ ] Đã ghi nhận owner, giả định DB, cơ chế isolation, hiệu năng và rủi ro tồn dư.

**Kết luận:** **Optimistic concurrency** là cách khiến mỗi quyết định ghi phải được kiểm tra lại **trên đúng trạng thái mà quyết định ấy dựa vào**, trước khi hệ thống cam kết kết quả. Một `version` hoặc `ETag` chỉ có giá trị khi đi cùng **atomic conditional write, authorization đúng resource/tenant, domain invariants và transaction phù hợp**. Với nhiều bản ghi, queue, cache, payment hoặc approval, phải thêm **constraint, isolation, idempotency, outbox, fencing và reauthorization** theo đúng ranh giới. Khi mọi đường mutation đều giữ các điều kiện này và được kiểm thử dưới cạnh tranh, lỗi và retry, hệ thống mới bảo vệ được **integrity** và tránh biến một request hợp lệ nhưng lỗi thời thành thay đổi trái phép.
