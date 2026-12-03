# Nhận diện boundary trong hệ thống

## 1. Boundary là gì và tại sao phải nhận diện trước khi thiết kế control?

**Trust boundary (ranh giới tin cậy)** là nơi dữ liệu, yêu cầu hoặc quyền thực thi đi từ **miền có giả định tin cậy này sang miền có giả định tin cậy khác**. Khi một luồng vượt boundary, những điều được giả định đúng ở phía nguồn **không tự động đúng** ở phía đích: danh tính có thể chưa được xác minh, đối tượng có thể nằm ngoài quyền, nội dung có thể bị sửa, dữ liệu có thể không được phép đi sang vùng nhận hoặc một workload có thể nắm đặc quyền mạnh hơn người yêu cầu.

Ví dụ: trình duyệt gửi yêu cầu xem đơn hàng tới backend. Trình duyệt do người dùng kiểm soát, nên backend không được tin trường tenant_id, role hoặc order_id chỉ vì chúng nằm trong request. Hệ thống phải xác minh **ai gọi**, **được làm gì**, **với đơn nào**, rồi mới trả dữ liệu. Ngay cả khi gateway xác thực được token, Orders Service vẫn cần xác định quyền trên đơn cụ thể ở boundary nghiệp vụ.

Trong thực tế, boundary không nhất thiết trùng với **tường lửa** hoặc **đường vẽ giữa hai microservice**. Một ranh giới có thể xuất hiện trong cùng process khi code ít tin cậy gọi tới hàm có quyền cao, hoặc giữa hai tenant lưu trên cùng database, giữa producer và consumer của một queue, giữa production và analytics, giữa tài khoản ứng dụng và hệ quản trị khóa.

Bài **“Nhận diện boundary trong hệ thống”** thuộc chương **Trust boundaries** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Mục tiêu module là vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Kết thúc bài học, bạn có thể:

1. Phân biệt **thành phần, luồng dữ liệu, vùng tin cậy, boundary và điểm thực thi control**.
2. Đánh dấu boundary trên sơ đồ hệ thống dựa vào **identity, quyền, nguồn dữ liệu, tenant, mức nhạy cảm, chủ sở hữu và cơ chế vận hành**, không chỉ dựa vào network.
3. Lập bảng kiểm kê cho từng luồng vượt boundary với actor, asset, hành động, giả định, control, điểm chặn và tình huống lỗi.
4. Phát hiện những boundary hay bị bỏ quên ở queue, job, cache, database, storage, admin, pipeline, bên thứ ba và đường dự phòng.
5. Từ boundary chuyển thành **bất biến bảo mật**, test âm, test lỗi và quyết định kiến trúc có bằng chứng.

## 2. Năm khái niệm cần tách biệt

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Component** | Thành phần xử lý/lưu trữ hoặc chủ thể trong kiến trúc | Browser, Gateway, Orders API, DB, Worker |
| **Data flow** | Dữ liệu hoặc mệnh lệnh truyền giữa các component, có chiều và mục đích | Browser gửi request, worker đọc event, API phát lệnh thanh toán |
| **Trust zone/domain** | Miền mà trong đó các giả định và cơ chế tin cậy được xác định | Thiết bị khách hàng, service production, vùng quản trị, tenant A |
| **Trust boundary** | Chỗ giao nhau giữa các miền có mức/quy tắc tin cậy khác nhau | Internet → Gateway; service → DB; tenant A → dữ liệu B |
| **Security control / PEP** | Cơ chế phát hiện, hạn chế hoặc chặn một hành động trái quyền; PEP là nơi áp dụng quyết định quyền | Kiểm tra token, authz theo resource, IAM, DB grants, KMS policy |

**Boundary là nơi cần xác minh giả định; control là biện pháp để thực thi quy tắc.** Một đường boundary có thể có nhiều control, nhưng cũng có thể đang **thiếu control** — đó là lý do phải nhận diện nó. Không nên đánh dấu “có Gateway” rồi tự kết luận các boundary phía sau đều an toàn.

### Ba câu hỏi nhanh để nhận ra một boundary

1. **Ai đang điều khiển dữ liệu hoặc code ở phía nguồn?** Người dùng cuối, workload nội bộ, vendor, operator hay một thành phần chưa được xác thực?
2. **Phía đích đang tin điều gì?** Danh tính, claim tenant, tính toàn vẹn, trạng thái giao dịch, độ mới của dữ liệu, quyền thực hiện action?
3. **Điều gì thay đổi khi băng qua?** Người chịu trách nhiệm, quyền thực thi, loại tài sản, mức nhạy cảm, môi trường, cơ chế xác thực hoặc khả năng tạo tác động?

Nếu một trong ba câu hỏi bộc lộ giả định không tự chứng minh được, hãy ghi boundary vào sơ đồ và phân tích.

### Boundary không đồng nghĩa một mốc địa lý

Cùng subnet nội bộ vẫn có thể chứa workload của các nhóm khác nhau hoặc hai tenant khác nhau. Hai microservice dùng chung một tài khoản DB quyền rộng có thể có **ranh giới kiến trúc trên sơ đồ**, nhưng **ranh giới kiểm soát quyền thực tế không mạnh**. Ngược lại, hai thành phần trong cùng process vẫn có boundary khi plugin không tin cậy được cung cấp một capability hẹp để gọi thao tác có quyền cao.

**Mức tin cậy là tương đối và phụ thuộc thao tác.** Một service đáng tin để gửi email chưa chắc đáng tin để đọc dữ liệu thanh toán. Một operator được phép restart service chưa chắc có quyền xem hồ sơ khách hàng. Không phân loại cả hệ thống bằng một nhãn “trusted/internal” duy nhất.

## 3. Những chiều giúp tìm ranh giới tin cậy

Mỗi luồng nên được xem qua nhiều chiều, vì boundary có thể tồn tại dù đường mạng không thay đổi.

| Chiều phân tích | Ví dụ boundary | Loại kiểm tra thường cần |
| --- | --- | --- |
| **Nguồn kiểm soát** | Browser hoặc mobile client → backend | Validation, xác thực nguồn, chống giả mạo thông số |
| **Danh tính/ủy quyền** | Gateway → service nghiệp vụ | Workload identity, delegated identity, quyền subject–action–resource |
| **Quyền thực thi** | API có quyền đọc → executor có quyền ghi/xóa | PEP trước side effect, separation of duties |
| **Tenant hoặc chủ dữ liệu** | Yêu cầu A → object của B trên cùng DB | Tenant isolation, resource authorization, DB grants |
| **Mức nhạy cảm** | Thông tin công khai → PII/secret vault | Data minimization, phân quyền field, key usage |
| **Môi trường** | Development/CI → production | Identity, phê duyệt, secrets và deployment permissions |
| **Chủ sở hữu/đối tác** | Hệ thống nội bộ → payment provider | Service authentication, kiểm tra request/response, hợp đồng dữ liệu |
| **Tính thời gian** | API enqueue → worker chạy muộn | Provenance, quyền còn hiệu lực, state/version, idempotency |
| **Kiểu lưu trữ** | DB → cache/search/index/backup | ACL riêng, scope, retention, mã hóa và không rò dữ liệu dẫn xuất |
| **Control plane** | Operator → IAM/policy/network/KMS | Đặc quyền tối thiểu, approval, audit, chống sửa control |
| **Khả năng truy cập** | Public URL → object storage/CDN | Capability có hạn, object policy, thu hồi hoặc proxy kiểm tra quyền |
| **Tính sẵn sàng** | Tenant A → worker pool dùng chung với B | Quota, fairness, cô lập tài nguyên, chống noisy neighbor |

Một **boundary inventory** tốt ghi cả *nguồn → đích* và *tài sản/hành động*. “Gateway → Orders API” chưa đủ: cần nêu **đọc đơn**, **hoàn tiền**, **xuất dữ liệu** có phạm vi, side effect và yêu cầu quyền khác nhau.

### Nơi rủi ro vượt mức hiện tại

Đặc biệt chú ý những chỗ quyền hoặc mức nhạy cảm **tăng lên**:

- Từ request user sang dịch vụ có credential DB rộng hơn quyền user.
- Từ event JSON sang worker có khả năng cập nhật trạng thái đơn hoặc phát lệnh thanh toán.
- Từ output API đã kiểm tra tới URL tải file có thể được chuyển tiếp.
- Từ dịch vụ thông thường sang secret manager, signing service hoặc policy admin.
- Từ process production có log đã che sang hệ thống debug lưu nguyên request.

Boundary ở đây giúp phát hiện **confused deputy**: thành phần có quyền cao bị người gọi ít quyền dẫn dắt thực hiện tác vụ ngoài thẩm quyền của người gọi.

## 4. Xây Data Flow Diagram (DFD) có trust boundary

**Data Flow Diagram** mô tả *external entities*, *processes*, *data stores* và *data flows*. Khi dùng để đánh giá bảo mật, bổ sung **trust zones**, **boundary IDs** và **control evidence**. Sơ đồ nên phản ánh cả đường bình thường lẫn đường thao tác phụ: admin, background, file export, webhook, direct DB và đường failover.

Ví dụ nền tảng đơn hàng nhiều tenant:

~~~mermaid
flowchart LR
    subgraph Z0["Z0 - Bên ngoài / thiết bị khách"]
        WEB[Browser / Mobile]
        PARTNER[Payment provider]
    end
    subgraph Z1["Z1 - Edge"]
        GW[API Gateway]
        WH[Webhook Receiver]
    end
    subgraph Z2["Z2 - Application workloads"]
        ORD[Orders Service / PEP]
        JOB[Reporting Worker]
        QUEUE[(Queue)]
    end
    subgraph Z3["Z3 - Protected data"]
        DB[(Orders DB)]
        OBJ[(Private report storage)]
        KEY[Secret / Key Manager]
    end
    subgraph Z4["Z4 - Operations"]
        OPS[Operator / CI-CD]
    end
    WEB -->|B1: auth request| GW
    GW -->|B2: delegated identity| ORD
    PARTNER -->|B3: signed event| WH
    WH -->|B4: enqueue| QUEUE
    ORD -->|B5: enqueue work| QUEUE
    QUEUE -->|B6: consume| JOB
    ORD -->|B7: SQL| DB
    JOB -->|B8: report reads| DB
    JOB -->|B9: write file| OBJ
    WEB -.->|B10: file download| OBJ
    ORD -->|B11: secret access| KEY
    OPS -->|B12: privileged changes| DB
    OPS -->|B13: policy and keys| KEY
~~~

**Các ký hiệu B1–B13 chỉ là nhãn của ví dụ.** Trong hệ thống thật, cần xác minh từng luồng có tồn tại, có nguồn khác hay không và liệu một node duy nhất có nhiều interface mang quyền khác nhau. Dấu nét đứt B10 dùng để nhắc rằng URL tải tệp có thể đi **trực tiếp** tới storage, không quay lại Gateway.

### Vì sao cần vẽ cả data store và kênh quản trị?

Nếu chỉ vẽ User → Gateway → API → DB, nhóm có thể bỏ qua:

- Worker đọc cùng DB mà không qua API PEP.
- Webhook mang dữ liệu từ đối tác không tin cậy về broker nội bộ.
- Report file sau khi xuất có URL riêng, có thể chia sẻ.
- CI/CD hoặc người vận hành có quyền sửa KMS/IAM mà user bình thường không có.
- Backup/search/log chứa bản sao dữ liệu khách hàng nhưng có chính sách đọc khác.

Không phải cứ có một mũi tên là phải có một lần hỏi PDP trực tuyến; **mỗi boundary phải có giải thích về cơ chế kiểm soát thích hợp** và cách chứng minh nó bảo vệ những hành động đang đi qua.

## 5. Bước đầu thực hành: liệt kê tài sản, actor và entry point

Trước khi vẽ boundary, cần xác định **cái gì đáng bảo vệ** và **ai có thể đến gần nó**.

### Kiểm kê tài sản

| Asset | Độ nhạy hoặc tác động | Hành động cần bảo vệ |
| --- | --- | --- |
| Đơn hàng đa tenant | Có PII, giao dịch, trạng thái tài chính | Read, update, cancel, export |
| Lệnh hoàn tiền | Thay đổi tiền và trạng thái bên thứ ba | Authorize, approve, execute, retry |
| Thông tin liên hệ | Dữ liệu cá nhân | Read, use-for-notification, export |
| Report files | Có thể gom dữ liệu của nhiều người | Create, list, share, download, delete |
| Access token, API key, signing key | Có thể mở quyền thay chủ thể | Issue, rotate, use, revoke |
| IAM/policy/network config | Có thể vô hiệu hóa các hàng rào khác | Edit, approve, deploy |
| DB snapshots và backup | Có thể chứa dữ liệu nhiều tenant | Create, read, restore, delete |
| Logs và analytics | Có thể chứa metadata/PII dẫn xuất | Query, export, retain, purge |

### Kiểm kê actor

Đừng chỉ ghi “user”:

- Khách A, khách B, nhân viên hỗ trợ, người xét duyệt hoàn tiền.
- Browser/mobile client chưa xác thực hoặc session đã hết hạn.
- Workload Order, Reporting, Notification, Payment Adapter.
- Producer/consumer của queue và bên gửi webhook.
- Operator, DBA, người vận hành backup, CI/CD bot.
- Đối tác thanh toán, hệ thống SaaS tích hợp.
- Kẻ tấn công giả định kiểm soát được một client, một credential hoặc một workload.

### Kiểm kê entry point

Gồm method/route public, API version cũ, websocket subscription, internal listener, queue topic, cron, DB role, object storage URL, admin API, debug endpoint, webhook receiver, feature flag, command-line tool và migration pipeline. Với mỗi entry point ghi rõ **nguồn nào tiếp cận được**, không chỉ “nội bộ”.

## 6. Đọc boundary theo luồng thay vì theo sơ đồ tĩnh

Với mỗi mũi tên trong DFD, dùng các câu hỏi sau:

1. **Nguồn có thực sự được tin cậy đến mức nào?** Browser do người dùng điều khiển; webhook có thể hợp lệ nhưng payload chưa được xác minh ngữ nghĩa; queue có thể chứa message cũ/lặp.
2. **Đích sẽ thực hiện hành động gì?** Chỉ đọc public content, ghi database, cấp quyền, xuất file hay gửi lệnh tài chính?
3. **Thuộc tính nào cần được xác minh lại?** Token, workload identity, delegated user, tenant, owner, object state, signature, quota, policy version?
4. **Nếu đầu vào bị giả hoặc sửa thì chuyện gì xảy ra?** Trả sai bản ghi, vượt tenant, gọi key sai, phát side effect hoặc làm nghẽn tenant khác?
5. **Control đang nằm ở đâu và có thể bị vòng qua không?** Gateway, service PEP, DB grants, queue ACL, storage IAM, KMS, policy engine?
6. **Trường hợp lỗi và thay đổi theo thời gian?** PDP timeout, key thiếu, quyền bị thu hồi, resource đổi owner, retry hoặc object đã xóa?
7. **Dữ liệu đi ra sẽ còn chịu chính sách cũ không?** Response bị cache, report được tải trực tiếp, raw event lưu DLQ hay snapshot được phục hồi?

### Mẫu bảng boundary

| ID | Source → Target | Dữ liệu/hành động | Điều không được tự tin | Kiểm soát cần có |
| --- | --- | --- | --- | --- |
| B1 | Browser → Gateway | Token, order ID, tenant yêu cầu | Role/tenant do client khai | Validate token, chống giả, giới hạn request |
| B2 | Gateway → Orders | Actor + hành động trên order | “Đã đăng nhập là được làm mọi thứ” | Verify workload/delegation và resource authz |
| B3 | Partner → Webhook | Payment event | Event là thật, mới, đúng giao dịch | Verify nguồn/chữ ký, replay, mapping order |
| B4 | Webhook → Queue | Event lưu để chạy sau | Producer có quyền tác động mọi tenant | Queue ACL, schema, provenance, idempotency |
| B6 | Queue → Worker | Job async | Approved lúc enqueue còn hiệu lực mãi | Execution authority, resource state, version |
| B7 | Service → DB | SQL read/write | Credential có thể đọc mọi schema | Least-privilege DB grants, tenant scope |
| B9 | Worker → Storage | Tạo report | Object path/ACL an toàn tự nhiên | Private-by-default, scope, expiry, owner |
| B10 | Client → Storage | Tải report | Có URL nghĩa là có quyền vĩnh viễn | Capability/proxy, hạn và revoke phù hợp |
| B13 | Operator → KMS | Dùng/sửa khóa | Operator service có quyền toàn bộ key | Separate admin/use key grants, approval, audit |

**Điểm phân tích quan trọng:** một luồng có thể vượt **nhiều boundary đồng thời**. Ví dụ export: user→API (identity), API→worker (thời gian/ủy quyền), worker→DB (tenant/credential), worker→object storage (đường phát tán), client→storage (thẩm quyền tải). Gộp thành “đã xác thực khi nhấn Export” sẽ che mất các boundary sau.

## 7. Phân tích mối đe dọa ngay tại nơi vượt boundary

Sau khi xác định boundary, hỏi **điều gì có thể sai khi dữ liệu/authority đi qua**. Có thể dùng mô hình **STRIDE** làm khung gợi ý, không phải danh sách chứng minh đầy đủ:

| Nhóm STRIDE | Câu hỏi tại boundary | Ví dụ trong hệ thống đơn hàng |
| --- | --- | --- |
| **Spoofing** – giả danh | Ai có thể tự nhận là người dùng/workload khác? | Caller tự gửi header role=admin, token sai audience |
| **Tampering** – thay đổi dữ liệu | Payload, queue event hoặc trạng thái có thể bị sửa không? | Event hoàn tiền đổi amount/order_id |
| **Repudiation** – phủ nhận hành động | Có thể xác định ai đã yêu cầu, duyệt và thực thi? | Job xuất dữ liệu không lưu actor và approval |
| **Information disclosure** – lộ dữ liệu | Dữ liệu có đi ra nơi không đủ quyền không? | Cache B nhận kết quả A, report URL public |
| **Denial of service** – từ chối dịch vụ | Một bên có thể làm nghẽn tài nguyên chung không? | Tenant A gửi lượng job cực lớn, B bị timeout |
| **Elevation of privilege** – nâng quyền | Đích có quyền cao hơn nguồn và có thể bị điều khiển không? | Export worker dùng DB superuser theo tenant tự khai |

Đừng mặc định mọi boundary đều cần kiểm thử đủ sáu nhóm với cùng mức ưu tiên. Phân tích theo **threat model**, độ nhạy tài sản và hành động. Tuy nhiên, nếu một boundary chưa được xem xét trong bất kỳ nhóm đe dọa nào, cần giải thích vì sao nó không quan trọng trong phạm vi đang review.

### Một boundary có thể có nhiều giả định khác nhau

**Gateway → Orders Service** có thể đồng thời đòi hỏi:

- Xác minh đây đúng là Gateway hoặc một workload được phép, không phải bất kỳ host trong subnet.
- Xác minh người dùng cuối được đại diện là ai, token/claim không bị giả và còn hiệu lực.
- Kiểm tra role **và** quyền trên đơn cụ thể, cùng tenant/assignment.
- Giới hạn tốc độ, kích thước request và lỗi parse.
- Không tin trường internal=true do client hoặc service khác gửi.
- Không để Gateway/Service tự động cấp quyền khi PDP timeout.

**Trust boundary không phải ranh giới tuyệt đối “tin/không tin”.** Thay vì gắn toàn bộ miền Z2 là “trusted”, hãy ghi **các thuộc tính nào được tin với điều kiện gì**. Một service có thể được tin làm nguồn thông tin trạng thái đơn, nhưng không được tin có quyền thay đổi policy IAM.

## 8. Nhận diện boundary qua danh tính, quyền và chuỗi ủy quyền

Hệ thống nhiều tầng thường có **hai hoặc nhiều danh tính** trong một request:

1. **Caller identity:** workload hoặc client trực tiếp đang mở kết nối với thành phần đích.
2. **Delegated subject:** người dùng hoặc quy trình nghiệp vụ mà request đại diện.
3. **Executor identity:** role của dịch vụ thực hiện side effect thật, chẳng hạn DB/KMS/payment credential.

Ví dụ Orders API gọi Payment Adapter. Payment Adapter phải biết **Orders Service được phép gọi endpoint này**; đồng thời phải xác minh **hoàn tiền cho order nào, thuộc tenant nào, ai/phê duyệt gì cho phép**, thay vì dùng credential của chính nó để làm mọi yêu cầu.

### Bảng đối chiếu các danh tính

| Danh tính | Ai kiểm soát hoặc cấp? | Thường kiểm tra ở đâu? | Không được suy diễn |
| --- | --- | --- | --- |
| End user | IdP/session hoặc cơ chế danh tính người dùng | Gateway và service nghiệp vụ theo thiết kế | Đã login thì có quyền mọi resource |
| Service caller | Workload identity, mTLS, service token | Khi vào service/broker/KMS | “Nội bộ” thì có quyền mọi action |
| Delegated authority | Token/capability hoặc state ủy quyền đáng tin | PEP trước tác động | Caller tự khai principal hoặc scope là đúng |
| Database principal | DB credential/role từ secret management | Database trên mỗi câu lệnh | Service được phép connect thì được đọc mọi schema |
| Admin/operator | IAM, thiết bị/quy trình quản trị | Control plane và executor | Có thể vừa sửa policy vừa tự phê duyệt mọi thay đổi |
| Job executor | Danh tính worker và job/capability | Khi consumer thực thi | Job trong queue đã được duyệt mãi mãi |

**Ranh giới tăng quyền (privilege transition)** xuất hiện khi một caller ít quyền yêu cầu một component có quyền mạnh làm việc thay mình. Đây là vị trí đặc biệt nhạy cảm với **confused deputy**. Giới hạn API theo intent cụ thể, dùng token/capability có scope, ràng buộc tenant và kiểm tra authorization tại executor.

### Một ví dụ sai: tin tenant từ request header

~~~python
# SAI: identity và tenant đến từ nguồn chưa tin.
def get_order(request, order_id):
    tenant_id = request.headers["X-Tenant-Id"]
    return repository.get_order(tenant_id, order_id)
~~~

Ngay cả khi người gửi có access token hợp lệ, họ có thể thay header tenant. Hướng tiếp cận tốt hơn:

~~~python
# Giả mã: xác minh danh tính và quyền, không phải thư viện đầy đủ.
def get_order(request, order_id):
    actor = verify_request_identity(request)
    if actor is None:
        return deny_without_exposure()

    # Tenant đã được phép lấy từ identity và registry phía server,
    # không dùng trực tiếp X-Tenant-Id như nguồn sự thật.
    scope = trusted_authorization.allowed_scope(
        actor=actor,
        action="orders.read",
    )
    if scope is None:
        return deny_without_exposure()

    order = repository.find_within_scope(
        order_id=order_id,
        allowed_tenants=scope.tenant_ids,
    )
    if order is None:
        return not_found_without_cross_tenant_details()
    if not trusted_authorization.can(
        actor=actor,
        action="orders.read",
        resource=order,
    ):
        return deny_without_exposure()
    return project_authorized_fields(actor, order)
~~~

Trong hệ thống thật, mọi lời gọi policy, registry hoặc DB có thể lỗi. Phải định nghĩa **fail secure**: thiếu thẩm quyền hợp lệ thì không trả dữ liệu nhạy cảm, không fallback sang tất cả tenant. Mã giả cũng không thay thế DB grants hoặc RLS nếu threat model yêu cầu phòng vệ chiều sâu.

## 9. Boundary trong cùng process, cùng DB và cùng tenant

Một sai lầm thường gặp là chỉ đánh dấu boundary khi có hai IP/host. Những trường hợp sau có thể vẫn đổi mức tin cậy **mà không đổi network hop**.

### Plugin hoặc thư viện ít tin cậy gọi code có quyền cao

Một plugin nhận dữ liệu do tenant tải lên và gọi một module có quyền đọc secret hoặc tạo tệp. Đây là boundary giữa **code/data do tenant kiểm soát** và **quyền của host process**. Nếu plugin được cấp toàn bộ object chứa DB connection, policy admin client hoặc filesystem handle, nó có thể lạm dụng thẩm quyền ngoài nhiệm vụ.

Hướng thiết kế là capability hẹp, sandbox hoặc process isolation nếu cần theo threat model, schema validation, giới hạn CPU/IO và điểm chặn trên mọi thao tác đặc quyền. **Dùng chung process không có nghĩa cùng mức tin cậy.**

### Nhiều tenant trong một database

Tenant A và B cùng bảng hoặc cùng database vẫn có boundary dữ liệu: quyền truy cập của A không bao gồm B. Chỉ có tenant_id trong bản ghi không đủ bảo vệ nếu runtime role có thể đọc mọi hàng mà PEP không giới hạn phạm vi. Kiểm tra query-scoping, row-level policy nếu phù hợp, grant DB, cache và đường analytics.

### Người dùng cùng tenant nhưng khác trách nhiệm

Nhân viên kinh doanh và người phê duyệt hoàn tiền cùng tenant vẫn có quyền khác nhau. Boundary ở đây là **hành động có đặc quyền**: yêu cầu refund được chuẩn bị khác với quyền approve/execute refund. Không gộp vào một role “member” chỉ vì hai người cùng mạng và cùng tổ chức.

### Dữ liệu đã được phân loại nhưng bị sao chép ra vùng ít kiểm soát

Dữ liệu contact được lưu trong vault bảo vệ, nhưng một service ghi nguyên body vào trace hoặc message DLQ dùng chung. **Boundary mới hình thành khi dữ liệu rời vault**, và vùng đích phải có bảo vệ tương xứng. Phân tích kiến trúc chỉ nhìn đường đọc vault sẽ không phát hiện được bản sao.

## 10. Những boundary bất đồng bộ và xuyên thời gian

Một worker tiêu thụ message không chỉ vượt boundary giữa hai process. Nó còn vượt **thời điểm kiểm tra thẩm quyền**: request được duyệt lúc enqueue, tác động thực xảy ra sau đó.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as API / PEP
    participant Q as Queue
    participant W as Worker / PEP
    participant D as Protected DB
    participant S as Storage
    U->>A: Submit export(tenant A)
    A->>A: Verify identity, scope, policy
    A->>Q: Scoped job ID + verified metadata
    Note over Q,W: Thời gian trôi qua; quyền, trạng thái có thể thay đổi
    Q->>W: Consume job
    W->>W: Verify provenance, execution authority, expiry
    alt Không hợp lệ hoặc không có Permit
        W-->>Q: Reject / safe retry state
    else Hợp lệ
        W->>D: Read permitted scope
        D-->>W: Authorized data
        W->>S: Save private scoped export
    end
~~~

### Cần phân biệt quyền lúc submit và quyền lúc execute

Một job có thể chạy bằng quyền:

- **Quyền người yêu cầu được đánh giá lại** lúc worker chạy.
- **Capability giao dịch** đã cấp, có scope/hạn và cơ chế revoke rõ.
- **Quyền của tổ chức** để hoàn tất nghĩa vụ đã cam kết, được duyệt bằng workflow riêng.

Không có một lựa chọn đúng cho mọi job. Nhưng không nên dùng cờ **approved=true** tự khai trong message như bằng chứng duy nhất, hoặc để worker sử dụng một DB admin credential rồi tin rằng dữ liệu trong queue luôn đúng tenant.

### Những điều có thể đổi trong thời gian chờ

| Thuộc tính | Ví dụ thay đổi | Rủi ro |
| --- | --- | --- |
| Quyền người yêu cầu | Vai trò bị thu hồi hoặc session hết hiệu lực | Export ngoài thẩm quyền hiện tại |
| Ownership/tenant | Đối tượng chuyển người xử lý/tenant | Truy cập sai phạm vi |
| Trạng thái đơn | Đơn đã hoàn tiền hoặc bị hủy | Tác động lặp/sai điều kiện nghiệp vụ |
| Policy version | Rule mới cấm export PII | Job dùng policy cũ |
| Destination | URL/bucket bị thay đổi | Dữ liệu gửi tới nơi ngoài phạm vi |
| Executor workload | Worker được cấp credential khác | Đặc quyền tăng âm thầm |
| Job payload | Bị sửa/sent again qua DLQ | Retry không đúng scope hoặc nhiều lần |

Vì vậy, cần kiểm tra **provenance, integrity, scope, idempotency, trạng thái và authority tại điểm thực thi phù hợp**. TOCTOU cũng xảy ra khi DB thay đổi giữa lúc PEP quyết định và lúc ghi; nên phối hợp transaction/version, idempotency và kiểm tra điều kiện tại executor.

## 11. Boundary trên đường ra: response, file, cache và hệ thống bên thứ ba

Đừng chỉ đánh dấu **dữ liệu đi vào** hệ thống. Dữ liệu có thể rời miền bảo vệ qua:

1. **HTTP response:** một endpoint được phép nhưng có thể trả thêm trường nhạy cảm; cần field-level projection và kiểm tra resource.
2. **Cache/CDN:** response của người A bị dùng cho B nếu key và chính sách cache không chứa đúng scope; cache không tự kiểm tra quyền nghiệp vụ.
3. **Object storage:** export file được tạo hợp lệ nhưng bucket public hoặc signed URL quá dài, tạo đường download ngoài API.
4. **Search/analytics:** dữ liệu nhiều tenant được index hoặc tổng hợp, người truy vấn có quyền khác với ứng dụng nguồn.
5. **Logs/traces/DLQ:** payload, token hoặc secret được sao chép sang hệ giám sát có nhiều người đọc.
6. **SaaS/payment provider:** dữ liệu sang bên thứ ba với quyền/retention/hành vi lỗi và nghĩa vụ riêng.
7. **Backup/restore:** snapshot gộp nhiều tenant được tải hoặc khôi phục vào môi trường khác.

### Data classification phải đi cùng luồng

Một field PII có thể hợp lệ trong Orders DB, nhưng **không hợp lệ trong analytics dashboard public**. Khi dữ liệu qua boundary, ghi rõ:

- **Nguồn dữ liệu:** field/object nào, phân loại và owner.
- **Phép biến đổi:** lọc, mask, aggregate, tokenize, encrypt hay giữ nguyên.
- **Đích nhận:** principal/workload, network, storage policy và tenant.
- **Mục đích:** chức năng được duyệt, thời hạn và nhu cầu retention.
- **Hiệu lực của quyền:** ai được đọc/giải mã/phát lại/forward hoặc tạo bản sao.

Nếu output là ciphertext, vẫn cần biết **ai có quyền decrypt** và liệu dữ liệu đã tồn tại dạng plaintext trong log/cache trước khi mã hóa không. TLS mã hóa đường truyền, nhưng không quyết định người nhận có quyền nghiệp vụ.

## 12. Boundary của control plane, maintenance và break-glass

Một kiến trúc có thể chống truy cập trái phép rất tốt ở data plane nhưng bị vô hiệu từ đường **quản trị**. Người có thể sửa IAM role, gateway route, secret, policy engine hoặc KMS grants có thể làm thay đổi ranh giới hiệu lực của toàn hệ thống.

| Đường quản trị | Boundary | Kiểm soát cần xem xét |
| --- | --- | --- |
| Developer → CI/CD → production | Quyền sửa code khác quyền deploy | Review, artifact integrity, identity CI, separation of duties |
| Operator → database | Vượt PEP ứng dụng để truy cập dữ liệu | DB account/role theo việc, JIT, audit, approval |
| Operator → IAM/KMS | Từ quyền vận hành sang quyền cấp/decrypt | Phân quyền grant vs use vs approve, audit |
| Support tool → user data | Công cụ hỗ trợ có scope khác user | Impersonation có kiểm soát, ticket, expiry |
| Debug/maintenance → service | Route phụ có thể bỏ qua gateway | Đóng hoặc bảo vệ tương đương, giới hạn network |
| Break-glass → production | Thẩm quyền khẩn cấp khác quy trình bình thường | Phạm vi/thời hạn hẹp, MFA, thông báo và hậu kiểm |
| Failover/restore → vùng dữ liệu | Dữ liệu/snapshot chuyển môi trường | Snapshot identity, target validation, key/grants |

**Break-glass vẫn là một đường có control**, không phải công tắc tắt mọi bảo mật. Nếu cần thao tác khẩn cấp, ghi ai được kích hoạt, điều kiện, giới hạn quyền, thời gian, giám sát, phê duyệt/hậu kiểm. Không để một endpoint production kiểu disable_all_auth tự tồn tại vô thời hạn.

### Boundary xuất hiện cả khi thay đổi kiến trúc

Một thay đổi như thêm API nội bộ, mở IPv6 ingress, chuyển workload sang cluster khác, thay service account, tạo report bucket mới hoặc sử dụng một queue topic dùng chung **có thể tạo boundary mới**. Vì vậy, DFD phải là tài liệu được cập nhật theo hệ thống, không phải bản vẽ hoàn thành một lần rồi lưu trữ vĩnh viễn.

## 13. Từ nhận diện boundary đến xác định control có thể kiểm chứng

Sau khi đánh dấu một ranh giới, đừng dừng ở câu “cần authentication”. Phải trả lời **control nào**, **ở đâu**, **chống threat nào**, **dựa trên bằng chứng gì** và **lỗi thì sao**.

### Một phiếu boundary tối thiểu

~~~yaml
# Bản ghi mẫu, không phải cấu hình thực thi của sản phẩm.
boundary_id: B2
name: Gateway-to-Orders-Service
source_zone: edge
target_zone: application
actor:
  workload: api-gateway
  delegated_subject: verified-end-user
asset: orders
actions:
  - orders.read
  - orders.refund
trust_assumptions:
  - service identity is verified independently
  - user claims are validated or re-verified
  - order tenant and state come from a trusted repository
security_controls:
  - service identity authentication
  - resource-level authorization PEP
  - least-privilege access to data
failure_behavior: no_protected_side_effect_without_valid_permit
evidence:
  - cross_tenant_negative_test
  - direct_service_access_test
  - policy_timeout_test
owner: orders-team
status: needs_verification
~~~

Các trường **source_zone/target_zone** phải được nối với một sơ đồ có thể kiểm chứng; **owner** chịu trách nhiệm rà soát khi interface hoặc quyền thay đổi. **status: needs_verification** nghĩa là chưa được phép tự tuyên bố an toàn chỉ vì đã điền form.

### Kiểm tra phân biệt các lớp control

| Loại kiểm soát | Vai trò | Giới hạn |
| --- | --- | --- |
| Authentication | Xác minh user/workload hoặc nguồn gọi | Không cấp quyền trên mọi đối tượng |
| Authorization/PEP | Chặn thao tác trái quyền theo subject, action, resource, context | Một PEP không bảo vệ đường bỏ qua nó |
| Input validation | Kiểm tra định dạng, giới hạn, cấu trúc | ID/tenant đúng format chưa chắc được phép |
| Network isolation | Giới hạn đường nào tiếp cận được service/DB | Không tự kiểm tra business authorization |
| Data minimization | Giảm dữ liệu nhạy cảm được truyền/lưu | Không tự ngăn caller đủ kết nối nhưng sai quyền |
| Encryption/key control | Bảo vệ bí mật/integrity dưới điều kiện nhất định | Client có quyền decrypt có thể đọc dữ liệu |
| Audit/monitoring | Truy vết, phát hiện lạm dụng và hỗ trợ điều tra | Ghi log không tự chặn side effect |
| Quota/rate limit | Hạn chế lạm dụng và ảnh hưởng tài nguyên chung | Không thay quyền trên object |

Một boundary thường cần **nhiều lớp có mục tiêu khác nhau**. Chẳng hạn Internet→Gateway cần authn/validation/rate limits; Gateway→Orders Service cần authorization theo resource; Orders Service→DB cần role/grant phù hợp và giao dịch nhất quán; DB→Backup cần IAM/retention/restore controls.

### Non-bypassability và complete mediation trong việc đánh dấu boundary

**Non-bypassability:** có đường nào đến tài sản mà không đi qua control thích hợp? Ví dụ worker truy cập thẳng DB, bypass service PEP.

**Complete mediation:** mọi lần truy cập đối tượng bảo vệ có bị đánh giá đúng phạm vi và hiệu lực không? Ví dụ một API kiểm tra role khi tạo phiên nhưng không kiểm tra quyền trên từng order.

**Trust boundary identification** là hoạt động đi trước: tìm ra **nơi cần hai câu hỏi trên**, rồi kiểm chứng control theo luồng. Sơ đồ tô màu đẹp không thay cho bằng chứng kiểm thử truy cập thực.

## 14. Ưu tiên boundary theo tác động và độ bất định

Không phải mọi boundary đều có mức rủi ro như nhau. Dành nguồn lực nhiều nhất cho nơi **tác động lớn**, **quyền tăng**, **nguồn ít tin cậy**, **dữ liệu nhạy cảm**, **đường phụ khó quan sát**, hoặc **tình trạng control chưa được xác minh**.

Một phương pháp định tính dễ áp dụng:

| Yếu tố | Thấp hơn | Cao hơn |
| --- | --- | --- |
| Nguồn yêu cầu | Service đã định danh, phạm vi rõ | Internet anonymous, bên thứ ba, payload không có provenance |
| Đích/tài sản | Nội dung public, không side effect | PII, payment, secret, policy, production admin |
| Tăng quyền | Giữ nguyên quyền hẹp | Caller điều khiển một service/credential mạnh hơn |
| Khả năng đi vòng | Một route được chứng minh có PEP | Nhiều route, legacy, direct DB, worker/admin |
| Biến động theo thời gian | Hành động đồng bộ không lưu trạng thái | Job lâu, token/cache cũ, approval nhiều bước |
| Độ tin cậy của chứng cứ | Đã test bằng runtime identity thật | Chỉ có sơ đồ hoặc assumption chưa kiểm chứng |
| Phạm vi sự cố | Một resource/caller | Nhiều tenant hoặc cùng control plane |

Không nên biến bảng này thành một “risk score chính xác” tự động. Nếu dùng điểm số nội bộ, phải nêu cách tính, nguồn dữ liệu và rủi ro chưa đo. Một đường quản trị hiếm dùng vẫn có thể cần ưu tiên rất cao vì tác động toàn hệ thống.

### Ba câu hỏi để quyết định cần review sâu

1. Nếu giả định tin cậy **sai**, dữ liệu hoặc quyền tối đa có thể bị ảnh hưởng là gì?
2. Nếu một control **lỗi hoặc bị tắt**, có control độc lập nào chặn tác động trái quyền không?
3. Nếu một thành phần **bị chiếm quyền**, attacker có thể vượt thêm boundary nào bằng credential hoặc dữ liệu nó có?

Đây là cách liên kết boundary với **blast radius**, phòng vệ chiều sâu và cách ly. Không chỉ đếm bao nhiêu mũi tên đang đi qua firewall.

## 15. Quy trình nhận diện boundary lặp lại được

Một quy trình review kiến trúc theo vòng:

1. **Chốt scope và tài sản:** chức năng, môi trường, dữ liệu nhạy cảm, tác động và rủi ro cần xét. Nêu những phần ngoài scope.
2. **Lập danh mục actor và trust domain:** end user, internal workload, partner, operator, CI, vendor và từng tenant khi cần.
3. **Thu thập các entry point:** public API, internal routes, queue topics, scheduled jobs, file links, DB credentials, admin tools, webhook, failover.
4. **Vẽ DFD có chiều:** mọi đường đưa dữ liệu/lệnh vào, giữa các component, ra data store, ra vendor và trở lại client; vẽ cả luồng lỗi và bản sao.
5. **Gắn nhãn nguồn điều khiển và giả định:** thuộc tính nào đáng tin, lấy từ đâu; nơi nào nguồn có thể sửa claim, payload, ID, thời điểm.
6. **Phát hiện vùng có thay đổi quyền/mức nhạy cảm/mục đích:** đánh dấu boundary ID, không mặc định hai service trong private network là cùng mức tin.
7. **Phân tích threat tại từng boundary:** STRIDE khi hữu ích, thêm abuse case riêng cho tenant, tiền, secrets, workflow và availability.
8. **Ánh xạ control và PEP:** authn, authorization, DB grants, queue provenance, storage policy, encryption, quorum/approval, quota; chỉ rõ đường side effect.
9. **Viết bất biến và test cases:** Permit hợp lệ, Deny, thiếu dữ liệu, stale authority, fallback lỗi, bypass qua đường trực tiếp, concurrency và kiểm tra dữ liệu phát ra.
10. **Xác minh với hệ thống thật:** kiểm tra routes, IAM, role effective, runtime policy, storage/queue ACL và thử truy cập trong môi trường được phép.
11. **Ra quyết định và lưu evidence:** đặt owner, trạng thái Verified/Unresolved, rủi ro còn lại, điều kiện release và ADR.
12. **Cập nhật theo thay đổi:** thêm route, key, vendor, event, data store, CI step hoặc tenant model đều có thể thay boundary. Đưa review này vào thiết kế và quy trình thay đổi.

### Lỗi phổ biến khi review boundary

| Anti-pattern | Vì sao sai | Hướng cải thiện |
| --- | --- | --- |
| “Chỉ Internet là untrusted” | Workload nội bộ, admin và dữ liệu queue vẫn có thể sai/độc hại | Ghi các giả định và principal theo từng luồng |
| “Có TLS là an toàn” | TLS không quyết định người gọi được sửa order nào | Xác minh cả identity và resource authorization |
| “Đã có Gateway thì xong” | Service/DB/worker có thể có đường direct | Kiểm kê các lối vào và PEP theo boundary |
| “Cùng tenant không có boundary” | Các role và action có độ nhạy khác nhau | Tách quyền approve, execute, export, read |
| “Dữ liệu mã hóa không còn nhạy cảm” | Có thể giải mã ở đích hoặc lộ plaintext ở bản sao | Xem xét quyền decrypt và data flow toàn vòng đời |
| “Job có approved=true là đủ” | Producer có thể bị giả, quyền hết hạn, payload bị sửa | Verify provenance, state và authority tại executor |
| “Không thấy trong code là không có” | Ingress/IAM/cloud config và vận hành tạo đường mới | Kiểm tra evidence runtime và config được duyệt |
| “Một request là một hành động” | API có thể vừa ghi DB, đẩy queue, tạo file | Đánh dấu boundary tại từng side effect |
| “Log là control ngăn chặn” | Log chỉ quan sát sau tác động | PEP thực thi chặn trước side effect |
| “Đã test 403 nên an toàn” | File/event/payment có thể đã phát trước từ chối | Kiểm tra dữ liệu và side effect thực tế |

## 16. Ma trận kiểm thử boundary và hành vi sau khi vượt boundary

Các ca dưới đây dùng môi trường có ủy quyền, tenant giả A/B, dữ liệu thử khác nhau và workload có quyền rõ. Đánh giá cả kết quả API và **tác động tại tài sản đích**.

| Mã | Boundary và tình huống | Bằng chứng mong đợi |
| --- | --- | --- |
| B01 | Browser chưa xác thực gọi Orders API | Không nhận dữ liệu bảo vệ |
| B02 | Token giả chữ ký, sai issuer/audience hoặc hết hạn | Không được coi là identity hợp lệ |
| B03 | User A thay tenant ID sang B | Không truy cập được object của B |
| B04 | User A đổi order ID sang đơn của B | Không trả order hoặc metadata nhạy cảm của B |
| B05 | Role support gọi refund vượt phạm vi | Không tạo lệnh hoàn tiền |
| B06 | Gateway xác thực nhưng service thiếu quyền resource | Service PEP chặn đúng object/action |
| B07 | Workload thử nghiệm gọi thẳng service, bỏ qua Gateway | Không bypass PEP/identity service |
| B08 | Một route API version cũ hoặc alias | Có kiểm soát tương đương hoặc đã đóng |
| B09 | Gửi header role, principal hoặc internal=true tự khai | Không dùng claim chưa xác minh để cấp quyền |
| B10 | Webhook sai chữ ký, nguồn hoặc giao dịch | Không cập nhật trạng thái thanh toán |
| B11 | Webhook hợp lệ nhưng event bị replay | Không tạo tác động lặp ngoài quy tắc |
| B12 | Producer chưa được phép đăng message vào queue | ACL/provenance ngăn tạo job nhạy cảm |
| B13 | Worker nhận job có tenant_ref khác quyền | Không đọc/ghi sai tenant |
| B14 | Quyền requester bị thu hồi khi job đang chờ | Executor dùng đúng quy tắc authority/expiry |
| B15 | Queue event bị sửa scope hoặc ID sau phê duyệt | Phát hiện/sử dụng state đáng tin, không mở quyền |
| B16 | DB runtime role A truy vấn bảng/schema B | DB/IAM từ chối theo policy |
| B17 | Service thiếu tenant mapping/registry lỗi | Không fallback sang global schema hoặc admin role |
| B18 | PDP timeout/Indeterminate/NotApplicable | Không tạo Permit hoặc side effect |
| B19 | Cache response tenant A được request B lấy | Không tiết lộ dữ liệu sai scope |
| B20 | URL report bị đổi object ID hoặc quá hạn | Storage/proxy không trả file ngoài quyền |
| B21 | Bucket/CDN có đường download trực tiếp | Không lộ data ngoài cơ chế được duyệt |
| B22 | GraphQL field/selection trả PII | Field-level policy vẫn áp dụng |
| B23 | WebSocket subscribe channel khác tenant | Subscription/message bị giới hạn theo scope |
| B24 | Service thông báo muốn đọc payment secret | Key/secret IAM chặn |
| B25 | Operator có quyền app nhưng thử sửa IAM policy | Control plane có permission/approval riêng |
| B26 | Debug/admin endpoint qua internal network | Không có bypass quyền hoặc dữ liệu public ngoài dự kiến |
| B27 | Staging thử dùng secret hoặc snapshot production | Ranh giới môi trường chặn/giới hạn như đã quy định |
| B28 | Job cùng lúc làm thay đổi resource giữa check và use | Không vượt bất biến do TOCTOU/race |
| B29 | Tenant A gửi job vượt quota làm nghẽn B | Fairness/limits đạt mục tiêu đã đặt |
| B30 | Batch gồm order đúng scope và order B | Không tạo tác động trên object trái quyền |
| B31 | API trả 403 sau khi phát event hoặc tạo file | Test phát hiện side effect không hợp lệ; không nghiệm thu |
| B32 | Backup operator restore snapshot A sang B | Target validation, quyền và approval chặn dữ liệu nhầm |
| B33 | Export chứa PII rồi ghi raw data vào log/DLQ | Dữ liệu thứ cấp vẫn được bảo vệ và tối thiểu hóa |
| B34 | Feature flag thiếu hoặc policy chưa nạp lúc deploy | Không đưa route nhạy cảm vào trạng thái allow |
| B35 | Thêm ingress mới, cổng IPv6 hoặc đường failover | Có boundary/control và test riêng, không bypass |
| B36 | Workload đã bị chiếm credential giả lập truy cập secret khác | Blast radius bị giới hạn bằng role/grant hẹp |

### Thế nào là một ca kiểm thử đạt?

**Chỉ HTTP 403 chưa đủ.** Với thao tác hoàn tiền, cần xác minh Payment Provider không nhận lệnh trái quyền; với export, không có file, URL hoặc queue job nhạy cảm đã được tạo; với read, không có dữ liệu/field/count ngoài scope; với KMS, không có decrypt ngoài vùng; với deploy, không có thay đổi IAM/policy trái quyền.

Đồng thời cần có test **Permit**: những thao tác hợp lệ thực sự chạy, tránh nghiệm thu một thiết kế khóa mọi thứ nhưng không đáp ứng nghiệp vụ. Test load/concurrency và đường phụ giúp kiểm chứng giả định mà unit test hàm authorize không bao phủ.

**Giới hạn của testing:** tập test hữu hạn không chứng minh tất cả đường truy cập đã được liệt kê. Kết hợp xem sơ đồ với network/service inventory, IAM thực tế, DB grants, queue policy, storage config, CI/CD và telemetry. Với đường chưa thử được, ghi **Unresolved** kèm lý do/owner, không tự tô Verified.

## 17. Bài thực hành: tìm mọi boundary trong nền tảng đặt hàng nhiều tenant

### Bối cảnh giả định

Một SaaS quản lý đơn hàng cho tenant **A**, **B** và **C** có kiến trúc sau:

- Khách dùng browser/mobile → Public API Gateway → Orders Service.
- Gateway kiểm tra JWT và role; Orders Service có endpoint đọc đơn và hoàn tiền.
- Hỗ trợ khách hàng có một **Support Portal** gọi thẳng Orders Service bằng internal hostname.
- Orders Service cùng Reporting Worker dùng một **DB credential có quyền đọc nhiều schema**.
- Reporting Worker nhận yêu cầu từ Queue; một producer nội bộ có thể đưa message vào queue mà không đi qua Public Gateway.
- Một **Webhook Receiver** nhận thanh toán từ đối tác, chuyển thông điệp sang queue để worker cập nhật đơn.
- Report được lưu trong object storage; link tải đã ký có thời hạn dài và không ràng buộc người nhận.
- Một Redis cache phục vụ nhiều tenant; key của báo cáo chỉ chứa report ID.
- Logs và dead-letter queue ghi nguyên payload báo cáo khi lỗi.
- Operator có công cụ đổi policy, KMS grants và tạo snapshot DB; quyền phê duyệt chưa tách khỏi quyền thực thi.
- Trong lúc PDP lỗi, một nhánh cũ của Orders Service dùng **allow để tiếp tục kinh doanh**.
- Team sắp mở một đường **failover** cho Reporting Worker trong cluster khác.

Nhóm sản phẩm cho rằng hệ thống đã an toàn vì **Gateway xác thực người dùng**, **các server đều nằm trong private network**, còn database dùng TLS.

### Nhiệm vụ A — Xác định tài sản và actor

Lập ít nhất hai bảng:

1. Tài sản: đơn hàng, dữ liệu khách, trạng thái thanh toán, quyền hoàn tiền, report file, credential DB, KMS key, policy production, audit và snapshot.
2. Actor: customer A/B/C, support operator, Orders API, Reporting Worker, Webhook Receiver, Payment Provider, một producer queue khác, operator/CI và nguồn giả định bị chiếm.

Với mỗi actor, ghi rõ **action, phạm vi tenant và quyền có thể sử dụng thực tế**. Không dùng một role “internal” để đại diện tất cả workload.

### Nhiệm vụ B — Vẽ DFD có nhãn boundary

Thể hiện mọi đường bình thường và đường phụ. Ít nhất phải có:

~~~text
Client -> Gateway -> Orders Service -> DB
Support Portal -------------> Orders Service
Payment Provider -> Webhook Receiver -> Queue -> Worker -> DB
Orders Service -> Queue -> Reporting Worker -> DB -> Storage
Client ----------------------------> Storage download
Orders/Reporting -> Redis Cache
Reporting/Worker -> Logs/DLQ
Operator/CI -> IAM/KMS/Policy/DB backup
Failover Worker -> Data stores / Queue / Storage
~~~

Đánh dấu ít nhất **mười boundary**. Với mỗi boundary, giải thích **điều nào trước đó chưa đáng tin**, tại sao ở đích có mức quyền/tác động khác và những control nào cần kiểm tra.

### Nhiệm vụ C — Tạo bảng luồng với giả định và kiểm soát

Điền theo mẫu:

| Boundary | Giả định sai có thể xảy ra | Bất biến bắt buộc | Bằng chứng kiểm thử |
| --- | --- | --- | --- |
| Browser → Gateway | Tenant ID và role từ client là đúng | Chỉ dùng danh tính/thuộc tính được xác minh | Token giả, role giả, tenant A→B |
| Gateway/Support → Orders | Mọi caller nội bộ có quyền mọi đơn | PEP kiểm tra action/resource/tenant | Direct service, support vượt scope |
| Webhook → Queue | Event đến từ đối tác luôn đúng | Nguồn/chữ ký/replay và giao dịch được xác minh | Event sai, duplicate, amount khác |
| Queue → Worker | approved=true và payload job luôn đáng tin | Verify job provenance/authority khi thực thi | Job giả, stale, replay, sai tenant |
| Orders/Worker → DB | Credential đọc mọi schema nghĩa là được phép | Quyền DB tối thiểu và scope chính xác | Runtime role thử đọc schema khác |
| Worker → Storage | Tạo file xong thì ai có URL cũng tải được | Private object và quyền tải phù hợp | URL khác tenant/hết hạn |
| Service → Redis | Cache report ID là duy nhất nên không cần tenant | Không trả dữ liệu chéo scope/actor | Cache A bị request B lấy |
| Service → Logs/DLQ | Debugging là lý do đủ để ghi raw PII | Log tối thiểu, che dữ liệu, ACL | Xem nội dung và quyền đọc log |
| Operator → Policy/KMS | Operator vận hành được tự cấp quyền | SoD/JIT, quyền và audit riêng | Thử grant/approve trái scope |
| Failover → Production data | Route backup tự an toàn vì cùng mạng | Identity, quyền và PEP như đường chính | Truy cập direct từ cluster failover |

Hãy bổ sung **owner**, **failure behavior**, **chứng cứ đã thu được** và **rủi ro chưa kiểm chứng**. Nếu một boundary có nhiều hành động khác nhau, tách hàng hoặc nêu phạm vi cụ thể.

### Nhiệm vụ D — Tìm đường đi vượt control

Đặt mục tiêu “người dùng A muốn nhận report B mà không có quyền” rồi thử **đi theo các đường kiến trúc**:

- Qua Public API Export.
- Qua Support Portal/direct Orders API.
- Qua queue do producer không có quyền đưa message.
- Qua cache key chung.
- Qua URL tải object storage.
- Qua DB role dùng chung hoặc tài khoản báo cáo.
- Qua backup/restore hoặc công cụ operator.

Với mỗi đường, tìm **điểm chặn thực tế** và bằng chứng thất bại của yêu cầu trái quyền. Nếu đường nào không có điểm chặn, ghi một **bypass candidate** và kiến nghị kiến trúc; không chỉ thêm cảnh báo ở Gateway.

### Nhiệm vụ E — Đề xuất phương án bảo vệ

Nêu giải pháp tương ứng:

1. **Identity:** xác thực cả workload và delegated subject; tenant từ nguồn đáng tin.
2. **Authorization:** service PEP theo action–resource–tenant, không chỉ role ở Gateway.
3. **Queue:** xác minh provenance, schema, authority/expiry và idempotency tại worker.
4. **DB:** workload role hẹp và policy tenant nếu threat model yêu cầu.
5. **Storage/cache:** scope, ACL, key, TTL/expiry, retention, cache invalidation.
6. **Logs:** loại thông tin không cần, giới hạn người đọc và retention.
7. **Admin/failover:** quyền riêng, review, kiểm tra các route mới và cảnh báo drift.
8. **Fail secure:** không có Permit hoặc policy lỗi thì không thực thi thao tác bảo vệ.

Giải thích **tại sao đặt control ở vị trí đó** và đường nào có thể bỏ qua. Nếu lựa chọn tách service/tenant hoặc khóa riêng, đánh giá độ phức tạp và vận hành, không coi số lượng thành phần nhiều hơn là bảo mật cao hơn.

### Nhiệm vụ F — Test, đánh giá trước/sau và lập ADR

Chọn ít nhất **12 ca từ B01–B36**, trong đó phải có: cross-tenant, direct service, webhook sai nguồn, queue stale/replay, cache, signed URL, DB role, PDP timeout, admin quyền rộng và failover. Mỗi ca phải nói rõ **không có dữ liệu/side effect trái quyền** ở tài sản đích.

So sánh trước/sau theo **số đường có PEP được xác minh**, **số tài khoản quyền vượt nhiệm vụ**, **số đường chưa kiểm chứng**, **phạm vi tác động tối đa của một workload bị chiếm**, **độ trễ hoặc availability hợp lệ**. Nêu giới hạn của phép đo thay vì tuyên bố đã chứng minh mọi đường đều an toàn.

**Tiêu chí đạt:** người học nhận diện được boundary không chỉ ở Internet, ánh xạ được control và bằng chứng thực thi cho tất cả luồng quan trọng, phân biệt đường chưa có evidence với đường an toàn, giữ hành vi fail secure và đưa ra tradeoff kiến trúc có căn cứ.

## 18. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-TRUST-BOUNDARIES-002 — Phân định boundary cho Orders Platform

Bối cảnh:
  Gateway xác thực, nhưng còn API nội bộ, worker, webhook,
  cache, storage và admin path dùng chung dữ liệu hoặc quyền.

Mục tiêu:
  Không có đường trái quyền tới order, payment, report, KMS,
  backup hoặc policy; phạm vi sự cố bị giới hạn theo actor/tenant.

Tài sản:
  Orders, customer records, refunds, report files,
  credentials, policy configuration, backups.

Trust domains:
  Client/untrusted; Edge; Application workloads;
  Queue/async; Protected data; Operations; External vendor.

Boundary:
  B1-B13 trong DFD và các luồng direct/internal/failover
  được xác minh từ runtime inventory.

Threats:
  Spoofing identity/tenant; replay/tampering event;
  cross-tenant disclosure; confused deputy; stale authority;
  overprivileged credentials; Noisy Neighbor; admin bypass.

Bất biến:
  Mọi hành động nhạy cảm phải có authority phù hợp;
  không đọc/sửa ngoài tenant/scope; không có side effect
  khi thiếu Permit; bản sao giữ quyền; không tự mở đường fallback.

Phương án:
  A. Giữ auth ở Gateway, không thêm policy ở service.
  B. PEP theo resource tại service + DB/Storage/IAM grants,
     queue provenance và execution guard, admin controls.
  C. Tách runtime/storage/key cho miền nhạy cảm cao,
     vẫn giữ các guard nghiệp vụ của B.

Quyết định minh họa:
  Chọn B cho luồng cơ bản, đánh giá bổ sung C với vùng dữ liệu
  hoặc tenant có rủi ro cao. Không xem network internal là đủ.
  Mỗi boundary có owner, control, failure behavior và test.
  Thay đổi route/queue/vendor/key phải cập nhật DFD và test.

Tradeoff:
  Tăng policy checks, IAM, test xuyên boundary, quota quản trị,
  latency và chi phí vận hành; cần quản lý cache/thu hồi quyền.

Rủi ro tồn dư:
  Admin/control plane còn đặc quyền tập trung;
  stale cache/capability, dữ liệu đã tải, lỗi policy dùng chung,
  các đường chưa phát hiện hoặc chưa thử.

Evidence:
  DFD, boundary inventory, effective IAM/DB grants,
  kết quả B01-B36 theo scope, quan sát DB/payment/storage/logs,
  cấu hình ingress và route failover.

Release gate:
  Không có bypass được biết tới tài sản nhạy cảm trong phạm vi test.
  Luồng hợp lệ hoạt động, mọi unresolved path có owner và hạn.

Owners:
  Ứng dụng, platform, data owner, IAM/Security, operations.
~~~

ADR này là **mẫu học tập**, không chứng minh một hệ thống production thực tế đạt các điều kiện. Điền lại **tên vùng, sơ đồ runtime, danh tính/role, config, số liệu test, giới hạn scope, người chịu trách nhiệm** khi áp dụng. Nếu còn boundary quan trọng chưa được xác minh, phải nêu rõ rủi ro và quyết định chấp nhận/khắc phục phù hợp.

## 19. Checklist nhận diện boundary trước triển khai

- [ ] Đã xác định mục tiêu nghiệp vụ, tài sản, mức nhạy cảm và hành động có side effect.
- [ ] Đã phân biệt **trust boundary** với một **network hop** hoặc đường chia trang trí.
- [ ] Có danh mục actor gồm user, workload, partner, queue producer, operator và CI/CD.
- [ ] Sơ đồ DFD có chiều, nguồn/đích, data stores, trust domains và boundary IDs.
- [ ] Đã liệt kê cả đường public, internal, legacy, debug, admin, async, failover và đường truy cập trực tiếp.
- [ ] Mỗi boundary ghi rõ **dữ liệu/hành động**, **nguồn kiểm soát**, **giả định** và **owner**.
- [ ] Không dùng role/tenant/client input tự khai làm nguồn thẩm quyền nếu chưa xác minh.
- [ ] Có phân biệt workload identity, delegated user authority và executor/DB identity.
- [ ] Những điểm tăng quyền hoặc dữ liệu nhạy cảm đi sang vùng mới được ưu tiên review.
- [ ] PEP và các control đi kèm được đặt ở nơi có thể chặn side effect thật.
- [ ] Mọi đường bypass Gateway/PEP đã được kiểm kê, đóng hoặc áp control tương đương.
- [ ] Quyền service account, DB roles, storage IAM và key grants được kiểm tra theo phạm vi tối thiểu.
- [ ] Webhook, queue, worker, cron và DLQ có quy tắc provenance, scope, expiry và retry.
- [ ] Cache, search, log, backup, export, URL và analytics được đánh dấu là vùng dữ liệu nhận mới.
- [ ] Admin/CI/break-glass có quyền, approval, thời hạn và audit tương ứng; không có cờ bypass toàn cục.
- [ ] Policy lỗi, thiếu key/tenant/context hoặc timeout không được biến thành Permit.
- [ ] Test có cả user hợp lệ, sai quyền, lỗi phụ thuộc, stale job, direct path và concurrency.
- [ ] Kết quả test kiểm tra side effect thực tế ở DB, queue, payment và storage.
- [ ] Các boundary chưa được xác minh có trạng thái Unresolved, owner và kế hoạch giải quyết.
- [ ] ADR ghi rõ threat model, tradeoff, rủi ro tồn dư và điều kiện release.
- [ ] Quy trình thay đổi route, workload, vendor hoặc data store có bước cập nhật lại sơ đồ boundary.

## 20. Câu hỏi tự đánh giá và tổng kết

1. Trust boundary là gì? Tại sao cùng một subnet nội bộ vẫn có thể tồn tại nhiều boundary?
2. Boundary khác với security control/PEP ở điểm nào?
3. Ba câu hỏi nào giúp tìm ra một boundary mới khi đọc luồng dữ liệu?
4. Một thành phần có kết nối TLS hợp lệ đã đủ chứng minh quyền sửa dữ liệu khách hàng chưa? Vì sao?
5. Vì sao Gateway xác thực token không thay thế resource-level authorization ở Orders Service?
6. Trong hệ thống đa tenant, boundary giữa A và B có thể nằm ở đâu nếu hai tenant dùng chung database?
7. Những danh tính nào cần phân biệt khi một service gọi Payment Adapter thay người dùng?
8. Confused deputy có thể xảy ra thế nào nếu một worker có DB credential quyền rộng?
9. Một event webhook đã được xác minh chữ ký có cần kiểm tra thêm giao dịch và trạng thái không?
10. Queue tạo thêm boundary về **thời gian** ra sao? Một job được enqueue khi có quyền có thể tự động chạy sau khi quyền bị thu hồi không?
11. Tại sao signed URL hoặc CDN tạo thêm đường cần xem xét khi dữ liệu đã được API xuất hợp lệ?
12. Vì sao logs, backup, search index và DLQ cũng cần xuất hiện trên DFD?
13. Khi một operator có thể sửa IAM/KMS policy, đó là boundary kiểu gì và ảnh hưởng tới các vùng khác thế nào?
14. Non-bypassability và complete mediation bổ trợ hoạt động nhận diện boundary như thế nào?
15. Một API trả 403 nhưng đã ghi sự kiện hoàn tiền vào queue. Bất biến nào bị vi phạm?
16. Tại sao test một hàm authorize không đủ chứng minh mọi đường thực thi đã có PEP?
17. Khi chính sách quyền không khả dụng, fail secure cần được thể hiện ở điểm nào?
18. Boundary nào cần đánh giá lại khi mở một route failover hoặc chuyển service sang cluster mới?
19. Vì sao thống kê “100% known boundaries have controls” chưa chứng minh hệ thống không còn đường truy cập chưa phát hiện?
20. Bạn sẽ ưu tiên review boundary nào: một public page chỉ trả tài liệu, hay một Admin API nội bộ có thể cấp KMS decrypt? Hãy giải thích bằng threat model và tác động.

**Ghi nhớ:** **nhận diện trust boundary là xác định nơi một giả định tin cậy không còn được mang sang phía bên kia một cách mặc định**. Hãy lần theo **actor → data flow → action → asset**, đánh dấu cả đường vào, đường ra, luồng bất đồng bộ và control plane. Với mỗi boundary, mô tả điều cần được xác minh, control thực thi ở đâu, lỗi phải từ chối thế nào và bằng chứng gì cho thấy không có đường truy cập trái quyền. Đó là nền tảng để áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và đưa ra quyết định kiến trúc có thể kiểm chứng.
