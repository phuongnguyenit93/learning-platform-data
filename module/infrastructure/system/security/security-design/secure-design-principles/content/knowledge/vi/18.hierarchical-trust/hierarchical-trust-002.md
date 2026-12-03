# Mức trust giữa các component

## 1. Hierarchical trust: component nào tin component nào, tin đến mức nào?

**Hierarchical trust (tin cậy có phân cấp)** là cách tổ chức các **mối quan hệ tin cậy có điều kiện** giữa những thành phần của hệ thống. Một thành phần có thể được tin cậy để **cung cấp một loại bằng chứng hoặc thực hiện một nhiệm vụ cụ thể**, nhưng điều đó không có nghĩa nó được phép thực hiện mọi hành động trên mọi tài nguyên.

Ví dụ: API Gateway xác minh access token và chuyển request vào Orders Service. Orders Service có thể tin Gateway đã thực hiện **một bước xác thực được thỏa thuận**, nếu đường chuyển tiếp và bằng chứng được bảo vệ. Nhưng Orders Service **không được suy diễn** rằng người dùng đã được phép hoàn tiền cho mọi đơn hàng. Quyết định hoàn tiền còn phụ thuộc đơn thuộc tenant nào, trạng thái thanh toán, hạn mức, yêu cầu phê duyệt và thẩm quyền hiện hành.

Trong kiến trúc nhiều lớp, sự nhầm lẫn thường xuất hiện ở câu nói: **“Service A đáng tin, nên cứ tin mọi thứ A gửi.”** Đây là việc biến một quan hệ tin cậy có phạm vi thành một đặc quyền toàn cục. Nếu A bị chiếm quyền hoặc có lỗi logic, hậu quả có thể lan tới B, rồi C, dù từng thành phần đều có xác thực mạng.

Bài **“Mức trust giữa các component”** thuộc chương **Hierarchical trust** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung phục vụ mục tiêu vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu** và **xử lý lỗi theo hướng bảo vệ**; xác định **ranh giới tin cậy**, giảm **bề mặt tấn công**, đánh giá các quyết định kiến trúc trước khi triển khai.

Kết thúc bài học, bạn có thể:

1. Phân biệt **mức độ bảo đảm danh tính**, **phạm vi thẩm quyền**, **độ tin cậy của dữ liệu** và **mức nhạy cảm của tài sản**.
2. Vẽ sơ đồ mối quan hệ tin cậy giữa client, gateway, service, queue, database, KMS, đối tác và control plane.
3. Xác định rõ **thành phần nào có quyền khẳng định điều gì**, dựa trên bằng chứng nào, còn hiệu lực trong phạm vi nào.
4. Ngăn việc **kế thừa niềm tin bắc cầu** không có cơ sở, giả danh workload, confused deputy và mở rộng quyền khi chuyển tiếp request.
5. Đặt PEP, kiểm soát dữ liệu, kiểm tra provenance, nghĩa vụ phê duyệt và hành vi fail secure phù hợp ở từng boundary.
6. Thiết kế kịch bản kiểm thử, chứng cứ vận hành và ADR cho kiến trúc có nhiều mức tin cậy.

### Một câu ngắn cần ghi nhớ

**Trust là một cam kết có phạm vi, không phải tấm vé miễn kiểm tra.** “A đã xác thực được B” không tự đồng nghĩa “B được hành động thay người dùng C”, “dữ liệu B gửi luôn đúng”, hoặc “mọi hệ thống phía sau đều phải tin B”.

## 2. Phân biệt bốn chiều hay bị gộp thành một chữ trust

Nếu xếp mọi component trên một thang “untrusted → trusted” duy nhất, nhóm thiết kế dễ che mất điều kiện quan trọng. Một service có thể **rất đáng tin về danh tính máy** nhưng **không có quyền đọc dữ liệu thanh toán**.

| Chiều | Câu hỏi đúng | Ví dụ | Điều không thể tự suy ra |
| --- | --- | --- | --- |
| **Identity assurance** – bảo đảm danh tính | Bằng chứng nào chứng minh bên gọi là principal X? | mTLS workload certificate, token được xác minh issuer/audience | Có quyền trên tài nguyên bất kỳ |
| **Authorization / authority** – thẩm quyền | Principal X được làm action nào trên resource nào? | Orders Service được đọc đơn thuộc job hợp lệ | Được export mọi tenant hoặc đổi policy |
| **Data integrity / provenance** – nguồn và độ tin cậy dữ liệu | Nội dung do ai tạo, có bị sửa và có hợp ngữ nghĩa không? | Event có chữ ký hợp lệ, nguồn Payment Provider | Nội dung sự kiện chắc chắn khớp trạng thái giao dịch |
| **Sensitivity / impact** – mức bảo vệ tài sản | Nếu dữ liệu hoặc hành động bị lộ/sửa thì hậu quả gì? | Thông tin thanh toán, private key, production IAM | Một control đủ cho mọi loại tài sản |

Có thể bổ sung các chiều khác như **tính mới** của dữ liệu, **khả năng thu hồi quyền**, **sự đáng tin của môi trường thực thi**, **mức độ độc lập của người phê duyệt**, hoặc **khả năng bị quá tải**. Những chiều này không nhất thiết đi cùng nhau.

Ví dụ cụ thể:

- Một dịch vụ đã xác thực bằng **mTLS** chứng minh được danh tính workload, nhưng yêu cầu của nó vẫn có thể sai tenant.
- Một event được **ký đúng** chứng minh tính toàn vẹn trong phạm vi chữ ký, nhưng có thể là event cũ hoặc không áp dụng cho trạng thái hiện tại.
- Một nhân viên **admin hợp lệ** có thể được restart service, nhưng không được tự cấp quyền giải mã toàn bộ dữ liệu khách hàng.
- Một file nằm trong **private bucket** vẫn cần kiểm tra ai được nhận presigned URL hoặc tải lại file đó.

### Trust không phải là quan hệ bắc cầu mặc định

~~~text
User U --(đăng nhập)--> Gateway G
Gateway G --(workload identity hợp lệ)--> Orders S
Orders S --(service credential)--> Payments P

Không thể suy ra:
U đăng nhập => U có quyền hoàn tiền;
G tin token của U => P phải tin mọi claim G chuyển tiếp;
S được gọi P => S được yêu cầu hoàn mọi giao dịch.
~~~

Một suy luận chỉ hợp lệ khi **chính sách, bằng chứng và phạm vi ủy quyền** cho phép. Hệ thống cần kiểm tra ở boundary tương ứng, không tự “nâng” quyền theo chiều sâu của chuỗi gọi.

## 3. Cách mô tả mức tin cậy mà không tạo thang điểm giả

Trong một bài thiết kế, ta có thể đặt ra các mức để **dễ thảo luận**. Ví dụ dưới đây chỉ là **mô hình minh họa của hệ thống**, không phải bảng cấp độ chuẩn áp dụng cho mọi sản phẩm:

| Mức minh họa | Bằng chứng/đặc điểm | Những điều có thể chấp nhận | Những điều vẫn phải kiểm tra |
| --- | --- | --- | --- |
| **T0 – Chưa xác minh** | Dữ liệu từ browser, tệp upload, webhook chưa xác thực | Được gửi yêu cầu tới điểm tiếp nhận công khai có giới hạn | Danh tính, format, quyền, tốc độ, nội dung |
| **T1 – Nguồn được xác thực** | Token/session hoặc danh tính nguồn hợp lệ | Biết ai đang gửi trong phạm vi identity đã xác minh | Action/resource/tenant, thời hạn, trạng thái nghiệp vụ |
| **T2 – Workload được xác thực và có contract** | Danh tính service, audience và API method hợp lệ | Cho gọi những giao diện đã cấp theo contract | Delegated authority, payload provenance, quyền của tài nguyên |
| **T3 – Executor có đặc quyền hẹp** | Workload có DB/KMS/payment grant theo nhiệm vụ | Thực thi tác động đã được cho phép, đúng scope | Quyết định PEP, state, obligations, idempotency |
| **T4 – Control-plane principal** | Role đổi policy, keys, deploy hoặc backup | Một số thao tác quản trị có điều kiện | Approval, SoD, JIT, phạm vi, audit, chống tự cấp quyền |

**Cảnh báo:** T4 không “đáng tin hơn” T3 về mọi mặt. Một người có quyền đổi network policy chưa chắc có quyền đọc dữ liệu khách hàng. Một principal ở T1 không “được nâng lên T3” chỉ vì request đi qua ba service. Đây là **các kiểu quan hệ/thẩm quyền**, không phải một cầu thang cho phép kế thừa mọi quyền.

### Dùng hồ sơ trust theo quan hệ

Thay vì chỉ viết “Payment Adapter: trust level = high”, hãy viết:

~~~yaml
# Định dạng tham khảo cho review, không phải chính sách runtime.
trust_relation:
  from: orders-service
  to: payment-adapter
  assertion_accepted:
    - workload_identity_verified
    - request_schema_version
  action_allowlist:
    - payments.refund.request
  resource_scope:
    - payment_reference_bound_to_authorized_order
  evidence_required:
    - authenticated_service_identity
    - verified_order_tenant_and_state
    - valid_refund_approval_if_required
  not_inherited:
    - unrestricted_customer_export
    - payment_secret_read
    - policy_administration
  failure_behavior: deny_without_payment_side_effect
  owner: payments-team
~~~

Một record như vậy giúp nhóm nhìn rõ **điều nào được tin**, **điều nào không được tin**. Phần dữ liệu minh họa không tự thực thi: phải có cấu hình policy, PEP, IAM và kiểm thử tương ứng.

## 4. Kiến trúc tham chiếu: chuỗi component nhiều miền tin cậy

Xét một nền tảng đặt hàng đa tenant. Trình duyệt của khách hàng, Orders API, Payment Adapter, queue, worker, DB, KMS và admin/CI không có cùng quyền hoặc cùng nguồn dữ liệu.

~~~mermaid
flowchart LR
    subgraph Z0["Z0 - Client và đối tác ngoài"]
        USER[Customer browser]
        PSP[Payment Provider]
    end
    subgraph Z1["Z1 - Entry và xác minh nguồn"]
        GW[API Gateway]
        WH[Webhook Receiver]
    end
    subgraph Z2["Z2 - Business workloads"]
        ORD[Orders Service / PEP]
        PAY[Payment Adapter / PEP]
        Q[(Event Queue)]
        WORK[Refund or Report Worker / PEP]
    end
    subgraph Z3["Z3 - Protected resources"]
        DB[(Orders DB)]
        KEYS[Secret and Key Store]
        FILE[(Private Report Storage)]
    end
    subgraph Z4["Z4 - Control plane"]
        OPS[Operator and CI/CD]
        IAM[Policy and IAM]
    end
    USER -->|B1| GW
    GW -->|B2| ORD
    ORD -->|B3| DB
    ORD -->|B4| PAY
    PAY -->|B5| KEYS
    PAY -->|B6: authorized request| PSP
    PSP -->|B7: event| WH
    WH -->|B8: verify then enqueue| Q
    ORD -->|B9: scoped job| Q
    Q -->|B10| WORK
    WORK -->|B11| DB
    WORK -->|B12| FILE
    OPS -->|B13| IAM
    IAM -.->|Grants and policy| ORD
    IAM -.->|Grants and policy| PAY
    IAM -.->|Grants and policy| WORK
~~~

B1–B13 là nhãn tham khảo. Các đường tin cậy cần được phân tích theo **tài sản và hành động**, không chỉ theo việc có mũi tên:

| Boundary | Bằng chứng có thể tin có điều kiện | Không được tự suy ra | Control cần có |
| --- | --- | --- | --- |
| B1 Browser → Gateway | Token sau khi xác minh đầy đủ | Tenant/role/order ID tự khai là đúng | Authn, validation, abuse limits |
| B2 Gateway → Orders | Danh tính Gateway và chứng cứ delegated user | User có quyền trên mọi đơn | Service authn, resource PEP |
| B3 Orders → DB | Danh tính workload Orders, quyền DB được cấp | Dữ liệu trả về luôn đúng tenant | Scoped queries, DB grants/RLS phù hợp |
| B4 Orders → Payment | Service Orders được gọi một số chức năng | Mọi lệnh refund đều được duyệt | Contract, order/amount/state/approval |
| B5 Payment → KMS | Payment Adapter có workload identity | Được decrypt mọi secret | Key-specific grants, audit |
| B6 Payment → Provider | Kênh dịch vụ và request đã ký | Provider sẽ xử lý đúng một lần | Idempotency, status reconciliation |
| B7 Provider → Webhook | Chữ ký/nguồn phù hợp sau xác minh | Event luôn mới/đúng giao dịch | Signature, replay, semantic checks |
| B8 Receiver → Queue | Producer có danh tính và event đúng schema | Worker được làm mọi side effect | Topic ACL, provenance, idempotency |
| B9/B10 API → Queue → Worker | Job có ID và dữ liệu đã lưu | Quyền từ enqueue kéo dài mãi | Execution-time authority, version/expiry |
| B11 Worker → DB | Worker có grant một số đối tượng | Được đọc mọi tenant vì đang chạy nội bộ | DB scope và resource policy |
| B12 Worker → Storage | Worker có quyền tạo một số report | Mọi file/URL đều được tải công khai | Object ACL, scope, TTL |
| B13 Operator → IAM | Operator đã xác thực | Được tự cấp mọi quyền và sửa dấu vết | JIT, SoD, approval, immutable audit |

**Một mũi tên trust không phải đường “Permit tự động”.** Nó chỉ thể hiện mối liên hệ mà đích cần kiểm tra theo contract. Bằng chứng hợp lệ ở một lớp có thể **được chuyển tiếp an toàn** nhưng phải rõ nguồn, phạm vi và mục đích; không dùng cờ tin cậy nội bộ để bỏ authorization nghiệp vụ.

## 5. Authority propagation: quyền có được giữ đúng khi truyền qua nhiều lớp?

Khi request đi từ browser đến Orders API rồi Payment Adapter, có ít nhất ba loại danh tính:

1. **End-user principal:** người khởi tạo yêu cầu, đã được xác minh qua cơ chế danh tính.
2. **Caller workload:** service trực tiếp gọi thành phần đích, được chứng minh bằng danh tính workload.
3. **Executor identity:** DB role, KMS principal hoặc credential dùng để tạo tác động cuối.

Một thiết kế có kiểm soát phải ràng buộc ba danh tính này với **action, resource, tenant, ngữ cảnh và hiệu lực thời gian**. Chẳng hạn, người dùng U yêu cầu hoàn tiền đơn 101 không có nghĩa Orders Service có thể dùng service credential toàn quyền để hoàn tiền bất kỳ đơn 102.

### Trust attenuation – truyền tiếp bằng chứng mà không phình quyền

Khi A gọi B thay U, B có thể nhận một **ủy quyền bị thu hẹp** (*attenuated delegation*): chỉ được đọc đơn 101, trong tenant A, với hành động read, hết hạn ngắn, đúng service audience. Bằng chứng mới không nên được phép **mở rộng** thành export_all hoặc read tenant B.

~~~text
Authority ban đầu: U có quyền xem một số đơn của tenant A.
Yêu cầu: đọc order 101.

Sau khi PEP kiểm tra:
  Delegation cho Inventory Adapter:
  subject=U, caller=Orders, action=inventory.read,
  resource=SKU thuộc order 101, tenant=A,
  audience=Inventory, expires_at=...,
  proof được cấp/xác minh bởi thành phần có thẩm quyền.

Không cho:
  action=inventory.write_all, tenant=any, audience=any_service,
  expires_at=unbounded.
~~~

Các claim ở ví dụ là **thuộc tính cần được xác minh**, không phải JSON do caller tùy ý tự khai. Có thể dùng token exchange, scoped capability, policy lookup hoặc một giao thức ủy quyền khác phù hợp hệ thống. Điều cốt lõi là **giới hạn và kiểm chứng việc chuyển quyền**, không yêu cầu sản phẩm phải sử dụng một chuẩn token duy nhất.

### Không nhầm “acting as service” với “acting on behalf of user”

| Tình huống | Principal đang chịu trách nhiệm | Loại chính sách cần có |
| --- | --- | --- |
| Orders gọi Inventory để lấy stock | Orders workload; có thể gắn order/tenant | Service-to-service authorization và scope |
| Orders hoàn tiền theo yêu cầu user U | Workload Orders + user U/approval | Workload authn, delegated user/business authz |
| Worker hoàn tất nghĩa vụ sau khi user nghỉ việc | Workload và authority giao dịch/tổ chức có thời hạn | Quyền thực thi của tổ chức, policy tại executor |
| Cron xóa dữ liệu hết hạn | Workload retention, không có user trực tiếp | Data-owner policy, job scope, audit |
| Admin đổi policy production | Admin/operator + workflow phê duyệt | JIT/SoD, quyền control plane, audit |

Hệ thống cần phân biệt khi nào **user authority** được yêu cầu và khi nào **service authority được cấp độc lập**. Bắt mọi job dựa vào session người dùng là sai với các tác vụ hệ thống hợp lệ; cho mọi job chạy bằng admin credential không cần policy cũng sai.

## 6. Nguồn của niềm tin: xác minh, bảo vệ và thu hồi

Một mối quan hệ tin cậy không được xây trên tên host, tên subnet hoặc biến môi trường tự khai mà không có bằng chứng thích hợp.

| Bằng chứng | Cần xác minh | Lỗi điển hình |
| --- | --- | --- |
| Access token cho người dùng | Issuer, chữ ký, audience, expiry, scope và các điều kiện cần thiết | Token từ hệ khác cũng được chấp nhận |
| Workload token / certificate | Chuỗi tin cậy, workload identity, audience, expiry, trạng thái chứng thư | Tin mọi service cùng cluster là admin |
| mTLS | Peer identity/chứng thư phù hợp chính sách | Xác thực kênh rồi bỏ kiểm tra quyền nghiệp vụ |
| Message chữ ký số | Key đáng tin, payload/metadata được ký, thời hạn, chống replay | Event ký hợp lệ nhưng đã được xử lý |
| Job record | Người tạo, scope, trạng thái, owner, version và authority | Worker tin trường approved do producer tự đặt |
| Database identity | DB role/permission thực, session context và target | Runtime dùng chung superuser |
| Key grant | Principal, key resource, phép sử dụng, điều kiện ngữ cảnh | Một key grant cho mọi tenant |
| Approval | Người đề xuất/duyệt, đối tượng, nội dung, hạn và quorum | Đổi payload sau khi được duyệt |
| Artifact/CI provenance | Nguồn build, chữ ký/attestation nếu dùng, quyền deploy | Deploy code/ảnh container không đúng nguồn |

**Xác thực nguồn không chứng minh nội dung luôn đúng.** Payment webhook có chữ ký hợp lệ vẫn cần đối chiếu giao dịch, trạng thái và chống lặp. Workload token hợp lệ vẫn phải bị từ chối nếu yêu cầu một action nằm ngoài thẩm quyền.

### Niềm tin luôn có vòng đời

Đặc tính cần được mô tả:

- **Thiết lập:** ai cấp identity/policy/grant, với điều kiện nào?
- **Sử dụng:** thành phần nào xác minh, tại boundary nào?
- **Giới hạn:** phạm vi principal, resource, action, purpose, audience, thời hạn.
- **Thay đổi:** role bị rút, order đổi owner, tenant offboard, policy version thay.
- **Thu hồi/khôi phục:** quyết định cache hoặc capability có còn hiệu lực không? Key rotation diễn ra thế nào?
- **Theo dõi:** dấu vết nào chứng minh điều kiện đã được đáp ứng?

Nếu một team nói “service A được tin vĩnh viễn”, hãy yêu cầu giải thích **tính hợp lệ của chứng cứ, tác động khi credential bị lộ và điều kiện thu hồi**. Không có thứ gọi là bảo đảm quyền vô hạn chỉ vì service đã triển khai trong private network.

## 7. Hierarchical trust và quyền không bắc cầu: những sai lầm kiến trúc phổ biến

| Sai lầm | Tại sao sai | Sửa theo mô hình trust có điều kiện |
| --- | --- | --- |
| “Gateway đã xác thực nên Orders khỏi kiểm tra quyền” | Authn không đồng nghĩa resource authz; có thể có đường nội bộ | Orders PEP theo action/tenant/resource |
| “mTLS giữa service nghĩa là request hợp lệ” | mTLS xác thực peer, không xác thực nội dung nghiệp vụ | Service contract và policy đối tượng |
| “Service nội bộ có quyền gọi DB nên truy vấn nào cũng được” | Credential có thể rộng hơn nhiệm vụ | DB grants/row policy, query scope, phân quyền trước side effect |
| “Người dùng gửi is_admin=true để tiết kiệm tra cứu” | Claim do caller tự đặt không phải bằng chứng quyền | Nguồn identity/policy đáng tin, không tin raw header |
| “Event đã được ký nên không cần đối chiếu trạng thái” | Chữ ký không bảo đảm tính mới hoặc ngữ nghĩa | Anti-replay, state/version, idempotency |
| “Role owner cho runtime để tiện migration” | Credential ứng dụng mang quyền DDL/quản trị | Tách runtime, migration, admin roles |
| “Worker được tạo bởi API đáng tin nên không cần guard” | Job có thể bị sửa, stale hoặc do producer khác phát | Provenance + execution-time authz |
| “Admin cao nhất được đọc mọi PII” | Quyền vận hành không đồng nghĩa quyền dữ liệu | SoD, JIT, purpose, approval và audit |
| “Có một mức trust: high/low cho mỗi service là đủ” | Một service đáng tin ở mục đích này có thể bị cấm ở mục đích khác | Trust matrix theo relation/action/resource |
| “Service A tin B, B tin C, vậy A phải tin C” | Trust không mặc nhiên bắc cầu qua ngữ cảnh | Kiểm chứng chain-of-authority từng bước và audience |

**Ghi nhớ tạm thời:** hierarchy giúp tổ chức **trách nhiệm, nguồn bằng chứng và giới hạn quyền**, chứ không phải ban phát một thang xếp hạng rồi tự cho phép mọi thành phần “ở lớp cao” vượt lớp thấp.

## 8. Đặt điểm kiểm soát đúng với loại trust mà thành phần cần

Trong một chuỗi nhiều service, **trust boundary** là nơi các giả định của caller không được tự mang sang đích. Bên nhận phải xác định thông tin nào có thể **được chấp nhận sau khi xác minh** và thông tin nào phải đánh giá lại. Điều này cần kết hợp:

- **Authentication:** xác minh principal người dùng, workload hoặc bên gửi message.
- **Authorization / PEP:** chặn hành động theo principal, action, resource, tenant, context; chấp nhận Permit hợp lệ.
- **Input and semantic validation:** kiểm tra schema, giới hạn, trạng thái và tính đúng của dữ liệu nghiệp vụ.
- **Data-plane isolation:** DB IAM, RLS khi phù hợp, network policy, storage/KMS grants.
- **Control-plane protection:** quyền quản lý policy, route, key, role, deployment và audit.
- **Failure semantics:** khi không xác minh được thì không thực hiện tác động nhạy cảm.

### PEP và PDP phân tán không đồng nghĩa với tin mù

**Policy Enforcement Point (PEP)** là vị trí có thể **chặn** side effect; **Policy Decision Point (PDP)** cung cấp quyết định. Có thể dùng một PDP chung cho nhiều service để thống nhất policy, nhưng PEP phải tồn tại ở **mọi đường thực thi bắt buộc**.

Ví dụ, Gateway xác thực danh tính và hạn chế rate. Orders Service kiểm tra quyền hoàn tiền theo order. Payment Adapter có thể kiểm tra thêm **lệnh từ Orders đã được ủy quyền, order reference/số tiền đúng, idempotency, trạng thái và quyền workload** trước khi gọi provider. DB/KMS có privilege riêng nhằm giảm phạm vi nếu một lớp sai.

| Vị trí | Có thể tin điều gì khi chứng cứ đúng? | Không tin điều gì chỉ từ chứng cứ đó? | Nghĩa vụ chặn |
| --- | --- | --- | --- |
| Gateway | Chữ ký/token, audience, expiry của user | Được refund mọi đơn, mọi tenant | Chặn request không có identity, áp limits |
| Orders PEP | Danh tính được ủy quyền và policy resource hiện hành | Worker hoặc DB sẽ tự chặn mọi lỗi logic | Deny trước khi phát side effect |
| Payment Adapter | Orders service caller có danh tính hợp lệ | Bất kỳ amount/order nào Orders gửi đều đúng | Verify transaction binding, trạng thái và idempotency |
| DB | DB role có grants cụ thể | End user nào cũng được quyền trên object | Thực thi object/tenant policy theo thiết kế |
| KMS | Workload principal được sử dụng một key theo grant | Được giải mã mọi dữ liệu/secret | Deny wrong key/action/grant |
| Worker | Job store, producer identity và contract đã được kiểm chứng | Approved từ lúc enqueue còn hiệu lực mãi | Execution guard, expiry, replay |
| Admin executor | Operator có role/approval hợp lệ | Có thể đổi payload hoặc tự duyệt mọi thay đổi | Kiểm tra approval-bound execution |

**Một thành phần có thể được phép tham gia luồng nhưng vẫn phải bị chặn cho từng hành động trái quyền.** Sự đáng tin của đường kết nối không thay cho nội dung chính sách.

## 9. Case study: hoàn tiền qua ba lớp và nguy cơ confused deputy

Hệ thống nhiều tenant cho phép nhân viên hỗ trợ yêu cầu hoàn tiền khi đơn đủ điều kiện, một nhân viên khác phê duyệt nếu vượt hạn mức và Payment Adapter thực hiện sau đó. Dịch vụ thanh toán nắm credential quyền cao hơn bất kỳ người dùng cuối nào.

### Luồng thiếu kiểm soát

~~~text
Support user -> API Gateway [JWT verified]
             -> Orders Service [role == support]
             -> Payment Adapter [trusts Orders Service via mTLS]
             -> Payment Provider [powerful merchant credential]

Lỗi:
- Role support không giới hạn tenant hoặc order assignment.
- Amount lấy từ request mà không gắn với order/status/approval.
- Payment Adapter cho phép mọi lệnh từ Orders vì mTLS hợp lệ.
- Một lỗi ở Orders có thể khiến Adapter hoàn tiền sai đối tượng.
~~~

Điều này là **confused deputy** ở Payment Adapter: nó có quyền giao tiếp provider, và có thể dùng quyền đó theo lệnh không được ủy quyền đúng nghĩa từ một caller đã xác thực.

### Chuỗi kiểm tra có giới hạn

~~~mermaid
sequenceDiagram
    participant U as Support User
    participant G as Gateway
    participant O as Orders / PEP
    participant A as Payment Adapter / PEP
    participant D as Orders DB
    participant P as Payment Provider
    U->>G: Refund(order 101, amount)
    G->>G: Verify user identity
    G->>O: Delegated user proof + request
    O->>D: Read trusted order/tenant/state
    D-->>O: Order + version
    O->>O: Authorize user/action/order/approval
    alt No valid Permit
        O-->>U: Reject without payment side effect
    else Valid Permit
        O->>A: Scoped transaction request + workload identity
        A->>A: Verify caller, scope, amount, idempotency
        alt Wrong scope/state/proof
            A-->>O: Denied, no provider request
        else Valid execution request
            A->>P: Execute bounded refund
            P-->>A: Provider result
            A-->>O: Verified result/reference
        end
    end
~~~

Một hệ thống thật có thể dùng luồng async và các bước transaction/outbox thay sơ đồ đồng bộ; điều đó không làm mất nghĩa vụ **kiểm tra tại executor**. Không nhất thiết Payment Adapter phải tin mọi claim user do Orders truyền; nó có thể nhận **transaction authorization record đã cấp từ nguồn đáng tin**, có ID, scope, version, deadline và approval, rồi xác minh lại.

### Bất biến cho refund

| Mã | Bất biến | Tầng kiểm soát chính |
| --- | --- | --- |
| R01 | Không có người dùng thiếu quyền được hoàn tiền bất kỳ order nào | Orders PEP |
| R02 | Đơn của tenant A không được hoàn bằng thẩm quyền tenant B | Orders PEP và dữ liệu DB |
| R03 | Amount và payment reference phải khớp giao dịch được xác minh | Orders và Payment Adapter |
| R04 | Approval không được dùng cho payload khác sau khi phê duyệt | Approval store / executor |
| R05 | Một refund business ID không gây hoàn hai lần khi retry | Transaction/idempotency/provider |
| R06 | Không có Permit hợp lệ hoặc phụ thuộc bị lỗi thì không gửi lệnh | PEP và fail secure |
| R07 | Credential của adapter không được dùng để export dữ liệu khác | IAM/service contract |
| R08 | Có dấu vết ai đề xuất, duyệt, thực thi và đối soát | Audit tách quyền |

**Không chỉ kiểm tra HTTP 403.** Sau Deny phải xác minh Payment Provider không nhận lệnh và trạng thái refund chưa thay trái quy tắc.

## 10. Mẫu mã: xác minh caller và delegated authority ở service đích

Mẫu sai:

~~~python
# SAI: service tin bất kỳ yêu cầu nội bộ nào và claim do caller tự khai.
def refund(request):
    if request.headers["X-Internal"] == "true":
        return merchant.refund(
            request.json["payment_ref"],
            request.json["amount"],
        )
    return forbidden()
~~~

Ở đây **X-Internal** không chứng minh nguồn, không có scope theo tenant/order, và service sử dụng quyền merchant mạnh theo dữ liệu caller nhập. Đổi tên header hoặc đặt service trong private subnet không giải quyết vấn đề.

Hướng tiếp cận minh họa:

~~~python
# Pseudocode: các hàm xác thực và giao dịch cần được cài đặt thật.
def refund(request, transport_identity):
    # Caller workload được xác minh từ kênh/tokens đáng tin.
    caller = workload_authn.verify(transport_identity)
    if caller is None:
        return refuse_without_side_effect()

    # Không tin user_id/role/tenant do caller đưa dưới dạng text thuần.
    authority = delegated_auth.verify(request.authority_proof)
    if authority is None:
        return refuse_without_side_effect()

    command = validate_refund_request_schema(request.payload)
    if command is None:
        return refuse_without_side_effect()

    # Đơn hàng và trạng thái lấy từ nguồn tin cậy tại executor.
    order = order_repository.find_in_verified_scope(
        resource_id=command.order_id,
        delegated_authority=authority,
    )
    if order is None:
        return refuse_without_side_effect()

    try:
        decision = policy.evaluate(
            caller_workload=caller,
            delegated_subject=authority.subject,
            action="orders.refund.execute",
            resource=order,
            context={
                "tenant": order.tenant_id,
                "amount": command.amount,
                "approval_ref": command.approval_ref,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()

    if not valid_permit_bound_to_command(decision, order, command):
        return refuse_without_side_effect()

    # Ràng buộc trạng thái và idempotency trong transaction/outbox
    # trước khi phát lệnh provider; đối soát nếu trạng thái không rõ.
    return execute_refund_with_atomic_guards(command, order, authority)
~~~

**Giới hạn của giả mã:** việc truyền kết quả authorization qua service cần tránh thay thế hoặc sửa scope; có thể dùng proof có chữ ký/capability hoặc tra cứu state ở nguồn đáng tin. Nếu Adapter không có cách tin cậy để xác minh delegated authority, kiến trúc có thể dùng **lệnh giao dịch được Orders PEP tạo và lưu bất biến** rồi kiểm tra phiên bản ở executor. Không yêu cầu nhồi thông tin người dùng vào mọi system job, nhưng **quyền thực thi cuối phải được xác định rõ**.

### Chỉ Permit hợp lệ mới tạo quyền

~~~text
valid_execution_authority =
    verified_workload_identity
    AND verified_delegation_or_service_authority
    AND action_and_resource_binding
    AND trusted_tenant_scope
    AND current_required_policy_conditions
    AND mandatory_obligations_satisfied
    AND business_state_invariants

Nếu bất kỳ điều kiện bắt buộc nào không xác minh được:
    Không thực thi protected action.
~~~

Không chấp nhận logic **decision != Deny**, vì NotApplicable, Indeterminate, None hoặc timeout không phải Permit. Mã phản hồi có thể 401/403/404/503 tùy loại lỗi và chính sách che thông tin, nhưng **hành động nhạy cảm không được xảy ra**.

## 11. Trust hierarchy trong dữ liệu: dữ liệu đã được ký chưa chắc là dữ liệu đúng

Một dịch vụ có thể được tin về **nguồn phát** nhưng dữ liệu nó gửi có thể sai ngữ nghĩa hoặc không còn phù hợp thời điểm.

### Webhook từ đối tác thanh toán

Payment Provider gửi một event có chữ ký hợp lệ và nội dung “payment_succeeded”. Webhook Receiver xác minh chữ ký, nhưng bước kiểm tra còn lại có thể gồm:

1. Event thuộc đúng merchant/account, đúng loại và phiên bản schema.
2. Event ID chưa được xử lý hoặc replay đã được xử lý idempotent.
3. Payment reference liên kết đúng order/tenant và số tiền, currency.
4. Sự kiện hợp lệ theo trạng thái hiện tại, không đảo ngược một trạng thái đã final sai quy tắc.
5. Nguồn dữ liệu tin cậy nếu cần đối chiếu lại với provider.
6. Tác động vào DB/queue sử dụng quyền và scope của workflow, không dùng user_id tự khai trong event.

Chữ ký chỉ giúp chứng minh message được tạo bởi holder của key và không bị sửa trong phạm vi dữ liệu được ký; nó **không tự bảo đảm nội dung không lỗi, không trùng hoặc có thể áp dụng cho mọi tenant**.

### Thứ bậc nguồn sự thật

Thay vì nói “Partner đáng tin hơn DB”, hãy định nghĩa **source of truth cho từng thuộc tính**:

| Thuộc tính | Nguồn thẩm quyền ưu tiên theo thiết kế minh họa | Không lấy làm bằng chứng duy nhất |
| --- | --- | --- |
| Danh tính end user | IdP/session đã xác minh | Header user_id do browser gửi |
| Quyền đọc đơn | Authorization policy + order owner/assignment hiện hành | Role chung hoặc claim cũ |
| Tenant của order | Orders DB/trusted registry | tenant_id do webhook cung cấp |
| Trạng thái giao dịch tại provider | Provider API/event đã xác minh theo workflow | Một callback không kiểm tra nguồn |
| Approval hoàn tiền | Approval service/store được bảo vệ | approved=true trong queue message |
| Workload identity | Identity provider/cert chain tương thích policy | IP nội bộ, service name tự khai |
| Quyền dùng KMS key | KMS grants/policy ở thời điểm sử dụng | Danh tính service gửi trong payload |
| Phiên bản policy | Policy store/release được quản lý | Cache không có giới hạn hoặc client chọn version |

Một thuộc tính có thể cần **nhiều nguồn** để đối chiếu; đừng tự đặt thứ bậc bất biến ngoài context. Mục tiêu là biết **ai được quyền khẳng định từng fact** và khi nào phải re-evaluate.

## 12. Async boundary: niềm tin được cấp lúc enqueue có đủ lúc chạy?

Khi Orders API đưa job export vào queue, thời điểm **submit** và **execute** có thể cách nhau hàng giờ. Trust ở hai thời điểm không giống nhau nếu:

- Người yêu cầu bị thu hồi quyền hoặc rời tổ chức.
- Order đổi tenant/owner, dữ liệu hoặc policy thay đổi.
- Job bị sửa payload, xếp lại lịch, replay hoặc chuyển qua dead-letter queue.
- Worker có credential mới, DB pool route khác hoặc key đã rotate.
- Một producer khác có thể gửi message nhưng không có quyền export.

### Record cho phép kiểm tra thẩm quyền tại executor

~~~yaml
# Metadata job minh họa. Tự chứa trong queue không phải bằng chứng ký số.
job:
  id: export-407
  action: orders.export
  requested_by_ref: user-17
  accepted_from_service: orders-api
  tenant_ref: tenant-a
  resource_scope_ref: approved-order-set-34
  projection: order-summary
  authority:
    kind: scoped-delegation
    version: auth-221
    expires_at: 2026-12-03T13:00:00Z
  policy_version_at_submission: policy-41
  request_version: 3
  idempotency_key: orders-api:export-407
  state: Pending
~~~

Worker phải đọc job từ **kho đáng tin hoặc message có provenance/tính toàn vẹn được xác minh**, đánh giá **quyền thực thi còn hiệu lực** theo quy tắc của nghiệp vụ, kiểm tra state/version/idempotency rồi mới tạo export. Không có yêu cầu tất cả các job phải dùng session người dùng: một job nghiệp vụ đã được ủy quyền cho tổ chức có thể có **transaction authority** riêng, nhưng vẫn cần scope, thời hạn, nguồn cấp và điều kiện hủy.

### Phân biệt các kiểu trust theo thời điểm

| Tình huống | Có thể sử dụng bằng chứng nào? | Rủi ro phải nêu |
| --- | --- | --- |
| Request đồng bộ ngắn | Access token + policy check sát thực thi | TOCTOU ở DB/đối tác |
| Job xuất dữ liệu cá nhân | Quyền user được đánh giá lại hoặc capability hẹp | Quyền đã thu hồi, data scope đổi |
| Job khôi phục theo nghĩa vụ tổ chức | Phê duyệt/quyền giao dịch độc lập | Payload bị sửa, approval hết hạn, thao tác quá phạm vi |
| Event thanh toán | Provenance + semantic/state checks | Replay, out-of-order, callback giả |
| Tác vụ maintenance | Workload identity + runbook/approval | Credential rộng, cron sai môi trường |

**Một lần xác minh thành công không phải niềm tin tồn tại vĩnh viễn.** Điều kiện có thể được dùng lại phải có phạm vi và thời hạn rõ ràng, nhất là với hoạt động xuất dữ liệu hoặc thay đổi quyền.

## 13. Mức trust trong control plane, chuỗi cung ứng và đường quản trị

Data plane gồm những thao tác đọc/ghi/tính toán nghiệp vụ. **Control plane** là nơi quản lý identity, policy, network routing, key, deployment, schema và quyền. Một operator có thể thay IAM/KMS grants hoặc policy PEP có ảnh hưởng rộng hơn nhiều so với một user đọc đơn.

### Quyền khác nhau cho các trách nhiệm khác nhau

| Vai trò | Quyền phù hợp minh họa | Điều không mặc nhiên được phép |
| --- | --- | --- |
| Developer | Commit code, mở PR, xem test environment | Tự deploy production hoặc đọc secret production |
| CI build service | Build artifact từ nguồn được duyệt | Sửa IAM policy hoặc đọc mọi dữ liệu khách hàng |
| Deployment executor | Deploy artifact đã được kiểm chứng theo workflow | Tự chọn image bất kỳ, tự bỏ approval |
| Runtime service | Gọi API/DB theo chức năng cụ thể | Tạo IAM admin role hoặc thay KMS key policy |
| Security admin | Quản trị một số policy theo nhiệm vụ | Tự cấp quyền đọc PII không cần approval |
| Data/backup admin | Sao lưu và khôi phục theo quy trình | Đưa bản sao dữ liệu thật tới bucket/công cụ cá nhân |
| Break-glass operator | Quyền tạm thời cho một sự cố xác định | Quyền vô thời hạn, không dấu vết, không hậu kiểm |

### Trust bootstrap và provenance

Trước khi một workload được “tin”, cần biết nó đã được tạo và chứng thực như thế nào:

1. **Nguồn code/artifact:** repo, build pipeline, dependency và artifact được phê duyệt theo chính sách.
2. **Danh tính lúc chạy:** workload identity được cấp cho đúng deployment/pod/service account, không dựa vào tên do caller tự đặt.
3. **Configuration/secrets:** nguồn policy, key và route được bảo vệ, version rõ, không lấy từ bản ghi không tin cậy.
4. **Quyền deploy:** ai có thể thay image, environment, service account, network hoặc IAM binding?
5. **Rotation/revocation:** khi một artifact, chứng thư, key hoặc workload bị xâm nhập, có thể cô lập và thu hồi thế nào?

Không cần mọi hệ thống áp dụng cùng công nghệ attestation, nhưng **không được coi container đã chạy trong cluster là đủ bằng chứng nó đang có quyền mọi API**. Thay image hoặc service account có thể làm đổi quan hệ trust và phải kích hoạt review.

### Break-glass: trust đặc biệt không phải bỏ qua toàn bộ control

Một đường khẩn cấp có thể cần quyền rộng hơn role thường ngày nhưng phải có **owner, mục đích, điều kiện kích hoạt, xác thực mạnh, TTL, giới hạn vùng, thông báo và hậu kiểm**. Nếu một cờ disable_auth không có thời hạn hoặc một superuser credential được nhúng vào service để “phục hồi dễ”, hierarchy sẽ bị san phẳng thành một điểm có thể chiếm quyền toàn hệ thống.

**Separation of duties** đặc biệt quan trọng khi một người có thể **đề xuất, tự duyệt, triển khai và xóa audit**: họ có thể vượt tất cả lớp mà hệ thống đã dựng. Phân tích người thực sự có quyền thay control, không chỉ người dùng ứng dụng.

## 14. Đo quan hệ trust theo phạm vi và phạm vi ảnh hưởng khi một component bị chiếm

Một thiết kế dùng mô hình phân cấp trust nên trả lời được: **nếu chỉ một component hoặc identity bị chiếm, attacker đi được đến đâu?** Mỗi cạnh trust có thể cho phép thực hiện một số hành động, nhưng không nên biến thành quyền vô hạn lên mọi đích.

### Phân tích blast radius theo từng thành phần

| Component hoặc principal bị chiếm | Tác động tối đa nếu phân quyền quá rộng | Mục tiêu khi thiết kế tốt |
| --- | --- | --- |
| Browser user tenant A | Đọc mọi đơn bằng cách đổi ID hoặc tenant | Chỉ thao tác trong quyền user A và tài nguyên được phép |
| Gateway | Chuyển claim giả và gọi mọi API nội bộ | Service xác minh nguồn, delegated proof và kiểm tra resource |
| Orders Service | Dùng DB/KMS/payment credential toàn hệ thống | Grants hẹp, Payment PEP và giới hạn tenant/transaction |
| Notification Worker | Đọc PII, payment token và signing keys | Chỉ nhận contact fields và key liên quan chức năng |
| Queue producer | Tạo event giả để worker ghi DB bất kỳ tenant | Consumer xác minh provenance, authority, state/idempotency |
| Payment Adapter | Gọi provider hoàn tiền tùy ý hoặc xuất secret | Chỉ giao dịch hợp lệ, credential có giới hạn, đối soát và audit |
| Read-only reporting role | Đọc raw data nhiều tenant và export public | Projection/dataset được cấp, storage và user download authz |
| Operator/CI account | Thay policy, IAM, secrets và xóa log | SoD, role/time-bound, approval-bound execution, audit độc lập |
| KMS key grant | Giải mã toàn bộ vùng dữ liệu không liên quan | Key policy theo workload và mục đích, rotation/revoke |

Đây là **phạm vi giả định để đánh giá**, không phải lời hứa một hệ thống cụ thể đã đạt giới hạn đó. Cần kiểm tra effective privileges, đường mạng, policy, secrets và các đường gián tiếp bằng thực tế runtime.

### Đo sự tin cậy có điều kiện

Một bản trust inventory nên có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| Source principal | Ai đưa ra khẳng định, actor hay service nào có thể bị chiếm |
| Target principal/resource | Thành phần/tài sản nhận dữ liệu hoặc lệnh |
| Assertion accepted | Loại claim/bằng chứng đích thực sự được phép tin |
| Evidence and verifier | Ai cấp bằng chứng, ai kiểm tra, ở điểm nào |
| Granted action/scope | Hành động, resource, tenant, purpose, expiry |
| Required obligations | MFA/approval, audit, data masking, idempotency... |
| Non-inherited authority | Những quyền tuyệt đối không được mang sang |
| Revocation behavior | Khi identity/policy/tài nguyên thay đổi, quyền cũ được xử lý ra sao |
| Failure behavior | Khi không thể xác minh, điều gì bị chặn |
| Owner and evidence | Ai chịu trách nhiệm; test và config nào chứng minh |

Nếu một cạnh chỉ được ghi “A trusts B”, nó thiếu thông tin quan trọng nhất: **tin ở việc gì và không tin ở việc gì**.

### Các chỉ số nội bộ có thể theo dõi

~~~text
Known_trust_edges_with_verified_contract =
    số quan hệ trust đã chứng minh scope, control, failure behavior /
    tổng số quan hệ trust đã kiểm kê

Overprivileged_service_principals =
    số service identities có quyền ngoài nhiệm vụ được phê duyệt

Cross_domain_access_denied_as_expected =
    số ca thử vượt tenant/action/resource bị chặn đúng /
    tổng ca thử âm trong phạm vi đã thực hiện

Unresolved_authority_propagation_paths =
    số đường ủy quyền qua nhiều component chưa có chứng cứ đầy đủ
~~~

Các chỉ số này **không phải chứng minh toàn bộ hệ thống**: mẫu số có thể bỏ sót shadow route, job, legacy token hoặc admin identity. Cần ghi phạm vi, thời điểm đo và giới hạn, đồng thời đối chiếu với runtime inventory để tránh “100% coverage” giả.

## 15. Cách lập trust matrix và review trước khi triển khai

Quy trình có thể triển khai trong phiên design review của một thay đổi kiến trúc.

1. **Chốt tài sản và hành động:** đơn hàng, PII, refund, secret, policy, audit, backup, export; phân loại mức tác động.
2. **Liệt kê component và các principal thật:** user, gateway, business service, adapter, worker, provider, DB role, KMS principal, admin, CI.
3. **Vẽ mọi đường chuyển dữ liệu/quyền:** public API, internal API, queue, callback, object URL, DB direct, build/deploy, failover.
4. **Đánh dấu boundary:** nơi ownership, quyền, nguồn chứng cứ, tenant, mức nhạy cảm hoặc thời điểm thay đổi.
5. **Ghi trust relation cho từng cạnh:** chính xác assertion được tin, nguồn evidence, verifier, thẩm quyền bị giới hạn và điều không được kế thừa.
6. **Tìm quyền tăng dần qua chuỗi gọi:** dịch vụ có credential mạnh hơn caller là điểm cần chống confused deputy và kiểm soát side effect.
7. **Kiểm tra đường bypass:** endpoint cũ, worker trực tiếp vào DB, URL public, debug, admin CLI, route nội bộ và đường failover.
8. **Xét hiệu lực theo thời gian:** token TTL, rotation, cache, policy version, job expiry, approval thay đổi, resource đổi owner/tenant.
9. **Phân tích lỗi và abuse cases:** timeout PDP/KMS, chữ ký sai, schema thiếu, header giả, replay, stale state, race, quota.
10. **Kiểm tra control và data plane:** policy được định nghĩa ở đâu, ai có thể sửa, điểm nào thực sự chặn, DB/IAM/KMS grants ra sao.
11. **Thiết kế bằng chứng test:** positive/negative, direct/async, kiểm tra side effect DB/payment/storage, quan sát các thay đổi quyền.
12. **Ghi ADR:** lựa chọn kiến trúc, tradeoff, owner, điều kiện release, các quan hệ trust chưa được chứng minh và rủi ro tồn dư.

### Bảng trust relation mẫu

| Nguồn → Đích | Assertion được phép sử dụng sau xác minh | Action/scope | Không được kế thừa |
| --- | --- | --- | --- |
| User → Gateway | Danh tính user còn hạn | Được gửi request tới API được cho phép | Role admin tự khai và mọi quyền data |
| Gateway → Orders | Verified user proof và caller workload identity | Read/refund theo policy resource | Permit trên mọi order |
| Orders → Payment Adapter | Caller service + approved transaction ref | Refund đúng order/amount/tenant | Merchant credential và export bất kỳ |
| Provider → Webhook | Event signature/provenance đã xác minh | Áp dụng event đúng giao dịch | Quyền sửa mọi trạng thái không đối chiếu |
| API → Worker | Job identity, scope đã lưu và điều kiện còn hiệu lực | Export đúng projection/tenant | Authority vô hạn hoặc user role đã thu hồi |
| Worker → DB | DB role grant và query đã scope | Read các bảng cho report | SELECT mọi tenant/schema |
| Worker → Storage | Identity được phép ghi file theo scope | Tạo private object với TTL | Công khai file hoặc chọn bucket tùy ý |
| Operator → KMS/IAM | Operator identity + approval | Đổi đúng grant theo việc/TTL | Tự cấp decrypt và xóa audit |

**Bài toán không yêu cầu chuyển mọi cạnh thành một cuộc gọi PDP trực tuyến.** Cần có **cơ chế kiểm tra hiệu lực thực tế** phù hợp: signed scope, IAM grants, policy lookup, giao dịch, capability hoặc guard ở executor. Cơ chế nào cũng phải có đường thu hồi/giới hạn tương xứng với rủi ro.

### Cách phát hiện vòng lặp tin cậy nguy hiểm

Một vòng lặp có thể hình thành khi **Service A tin dữ liệu B xác nhận**, trong khi B lại chỉ xác nhận dựa trên một claim mà A tự gửi. Ví dụ:

~~~text
A gửi "user_is_admin=true" cho B.
B gắn chữ ký nội bộ lên dữ liệu đó và trả về A.
A nói "đã có chữ ký B, nên đây là admin".

Vấn đề: không có nguồn thẩm quyền độc lập đã kiểm tra
quyền admin, dù dữ liệu đi qua hai service đáng tin về danh tính.
~~~

Trong review, lần theo **nguồn ban đầu của từng claim quan trọng**: role, tenant, approval, amount, payment state, key ID. Nếu claim quay vòng mà không qua verifier có thẩm quyền, cần sửa trust chain; đừng coi nhiều chữ ký chuyển tiếp làm tăng bảo đảm nội dung.

## 16. Ma trận kiểm thử hierarchical trust

Kiểm thử trên tài nguyên giả lập và môi trường được phép. Với mỗi ca, ngoài phản hồi API cần xác minh dữ liệu, hàng đợi, giao dịch tài chính, file, quyền KMS và audit **không có tác động ngoài scope**.

| Mã | Tình huống | Bằng chứng mong đợi |
| --- | --- | --- |
| H01 | Browser chưa xác thực gửi request tới Gateway | Không dùng request để truy cập tài sản bảo vệ |
| H02 | Token người dùng sai issuer, audience, chữ ký hoặc hết hạn | Không xác lập user principal không đáng tin |
| H03 | User A tự khai role=admin hoặc tenant=B trong header | Không tăng quyền theo claim tự khai |
| H04 | User A đọc order được phép thuộc A | Trả đúng object/field, không khóa nhầm luồng hợp lệ |
| H05 | User A đổi resource ID sang đơn B | Không lộ đơn hoặc metadata nhạy cảm B |
| H06 | Gateway hợp lệ gọi Orders nhưng delegated user thiếu quyền | Orders PEP vẫn Deny theo action/resource |
| H07 | Một workload gọi thẳng Orders Service không qua Gateway | Phải có identity/authorization ở service hoặc control tương đương |
| H08 | Service dùng mTLS hợp lệ nhưng gửi refund vượt hạn | Payment Adapter không tự suy diễn quyền từ mTLS |
| H09 | Workload lạ tự khai mình là Orders Service | Peer identity/certificate/token không khớp bị từ chối |
| H10 | Service token dành cho Payment được dùng gọi KMS khác audience | Không chấp nhận token sai audience/scope |
| H11 | Delegated capability của tenant A dùng cho tenant B | Bound scope không bị mở rộng |
| H12 | Token chỉ được Read bị dùng cho Export/Delete | Action-specific policy chặn |
| H13 | Token/chứng thư bị thu hồi theo cơ chế đã duyệt | Hành vi đáp ứng giới hạn thu hồi thực tế |
| H14 | Identity Provider/PDP timeout | Không tạo Permit giả hoặc dùng token không kiểm chứng |
| H15 | PDP trả Deny, NotApplicable hoặc Indeterminate | Chỉ Permit đúng scope mới tạo side effect |
| H16 | KMS có quyền encrypt nhưng không có decrypt key B | Không giải mã/đọc secret ngoài grant |
| H17 | Orders Service bị lộ runtime credential giả lập | Không có quyền DB/KMS/payment ngoài phạm vi nhiệm vụ |
| H18 | DB role ứng dụng thử đọc schema tenant khác | DB IAM/RLS (nếu áp dụng) từ chối |
| H19 | Gateway chuyển X-User-Role do client gửi như claim tin cậy | Service không sử dụng header giả để tăng quyền |
| H20 | Payment event sai chữ ký hoặc nguồn | Không cập nhật trạng thái giao dịch |
| H21 | Payment event chữ ký hợp lệ nhưng replay/đến sai thứ tự | Không tạo tác động lặp hoặc đảo trạng thái sai |
| H22 | Payment event có payment_ref/amount không khớp order | Không thực thi sai giao dịch |
| H23 | Refund vượt hạn mức thiếu approval hợp lệ | Không gửi lệnh provider |
| H24 | Approval có chữ ký nhưng payload bị sửa sau phê duyệt | Executor phát hiện mismatch/version và chặn |
| H25 | Hai yêu cầu refund đồng thời | Idempotency và trạng thái nghiệp vụ được giữ |
| H26 | Job export nhận từ producer lạ trong queue | Provenance, ACL và execution guard chặn |
| H27 | Job cũ chạy sau khi quyền user bị thu hồi | Đúng mô hình execution authority và giới hạn thu hồi đã phê duyệt |
| H28 | Worker nhận job bị sửa tenant/projection | Không xuất dữ liệu ngoài bản job đã duyệt |
| H29 | Worker có credential DB đọc nhiều tenant ngoài scope | Kiểm tra quyền hiệu lực hoặc đánh dấu không đạt thiết kế |
| H30 | File export có URL bị dùng bởi user/tenant khác | Storage/proxy/capability chặn theo scope, TTL/receiver policy |
| H31 | Logs hoặc DLQ chứa raw credential/PII trong luồng lỗi | Không lộ bí mật cho người có quyền giám sát thông thường |
| H32 | Operator tự cấp quyền KMS decrypt không qua workflow | Role/approval/SoD/audit ngăn hoặc kiểm soát đúng |
| H33 | CI job dùng artifact chưa được duyệt để deploy production | Điều kiện nguồn build và release policy chặn |
| H34 | Break-glass credential được dùng ngoài sự cố/thời hạn | Không có đặc quyền vô hạn hoặc đường bypass âm thầm |
| H35 | Một service mới cùng cluster được thêm vào nhóm “trusted” | Không mặc nhiên có quyền trên mọi API/data |
| H36 | Route legacy hoặc failover chuyển tiếp identity không còn hợp lệ | Không có đường bypass điều kiện trust ở route chính |
| H37 | Cache Permit cho A được sử dụng cho B hoặc action khác | Cache decision gắn scope và hiệu lực đúng |
| H38 | Tác vụ chờ khi tenant đã offboard | Job không tạo dữ liệu/side effect trái lifecycle |
| H39 | Một tenant gây quá tải worker hoặc policy service chung | Quota và giới hạn ảnh hưởng đáp ứng mục tiêu |
| H40 | Test Permit đúng quyền trên nhiều component | Không làm hỏng chức năng hợp lệ; có trace end-to-end đúng scope |

### Cách kiểm chứng “Deny” đúng nghĩa

API trả 403 nhưng **Payment Adapter đã gửi lệnh hoàn tiền** là thất bại. Job bị từ chối nhưng **đã tạo file export public** cũng thất bại. Một DB role bị giới hạn nhưng **view có owner quyền rộng trả dữ liệu tenant khác** vẫn là lỗi. Kiểm tra cả **tác động ở đích**, không chỉ chuỗi gọi hàm authorize.

### Positive tests quan trọng tương đương negative tests

Một cấu hình khóa tất cả sẽ qua nhiều bài test âm nhưng không phục vụ hệ thống. Hãy xác minh **user hợp lệ đọc đúng dữ liệu, Orders thực hiện refund được duyệt, worker hoàn thành job đã cấp quyền và operator có thể xử lý sự cố với quyền tạm thời**. Khi thay đổi trust chain, phải bảo vệ chức năng hợp lệ đồng thời giảm phạm vi quyền.

## 17. Tình huống triển khai: thiết kế trust hierarchy trong hệ thống hỗ trợ hoàn tiền

### Bối cảnh

Một nền tảng SaaS có các thành phần sau:

- **Customer Portal:** người mua gửi yêu cầu hủy/hoàn.
- **Support API:** nhân viên support đăng nhập qua SSO và kiểm tra đơn.
- **Gateway:** xác thực token và gắn thông tin principal.
- **Orders Service:** lưu trạng thái đơn và quyết định nghiệp vụ.
- **Refund Service / Payment Adapter:** dùng một merchant credential để hoàn tiền.
- **Approval Service:** lưu phê duyệt cho các khoản vượt hạn mức.
- **Queue/Worker:** xử lý refund không đồng bộ.
- **Orders DB và KMS:** dữ liệu đa tenant và signing/payment keys.
- **Admin/CI:** thay policy, deploy, thay role hoặc cấp khóa.

Nhóm kỹ thuật phát hiện:

1. Gateway dùng một header **X-User-Role**; service tin header mà không kiểm tra nguồn, kể cả qua route nội bộ.
2. Refund Service có mTLS với Orders nên không xác minh order/tenant/approval trước khi gọi provider.
3. Queue consumer coi mọi message có trường approved=true là hợp lệ.
4. Worker dùng cùng DB user có quyền đọc tất cả tenant.
5. Payment credential và KMS key dùng chung không có giới hạn theo workload.
6. Một người vận hành có thể tự chỉnh approval policy và xóa audit.
7. Khi PDP mất kết nối, một nhánh tạm cho phép refund.
8. Một phương án sửa chỉ tăng mTLS cho mọi service và gắn nhãn “trusted=true” để phân nhóm.

### Phần A — Chỉ rõ trust theo từng quan hệ

Không gộp toàn bộ Z2 thành “trusted”. Lập bảng cho:

- User → Gateway: chứng cứ identity và claim nào được tin?
- Gateway → Support/Orders: service nào chấp nhận delegated user proof và tự kiểm tra gì?
- Orders → Refund: nghiệp vụ, resource, amount, approval và thời hạn được ràng buộc thế nào?
- Refund → KMS/Provider: credential nào được phép và với transaction nào?
- Producer → Queue → Worker: authority khi submit khác gì khi execute?
- Operator → IAM/Approval: ai có thể cấp quyền, ai duyệt, ai thực thi và ai đọc audit?

Với mỗi quan hệ, ghi **bằng chứng**, **verifier**, **scope**, **điều không được kế thừa**, **fail secure** và **owner**.

### Phần B — Threat model theo một component bị chiếm

Giả định một thời điểm chỉ một trong các đối tượng bị xâm nhập: browser của khách A, service Orders, queue producer, runtime DB credential, CI runner hoặc admin session. Mô tả attacker có thể đi qua những cạnh trust nào và **đường nào phải chặn trước khi chạm tài sản**.

Ví dụ, nếu Orders Service bị lỗi và tạo lệnh refund sai tenant, Payment Adapter có thể phát hiện bằng **transaction authorization record**, merchant reference, scope, idempotency và policy executor được bảo vệ. Nếu Adapter chỉ tin mTLS mà không kiểm tra ngữ nghĩa, blast radius mở rộng lên toàn bộ provider credential.

### Phần C — Thiết kế authorization chain và nguồn sự thật

Xây bảng cho user identity, workload identity, tenant/order owner, refund amount/state, approval, provider status, job state và key grant. Nêu **nguồn thẩm quyền** cho từng thuộc tính. Đừng sử dụng hai lần copy của cùng claim tự khai để tưởng như đã đối chiếu từ hai nguồn độc lập.

### Phần D — Phân tích thời gian và lỗi

Đặt ba tình huống:

1. Support đề xuất refund lúc 09:00, bị thu hồi role lúc 09:05, worker chạy lúc 09:10.
2. Approval được duyệt cho amount nhỏ nhưng message trước khi chạy bị sửa thành amount lớn.
3. Provider đã nhận lệnh nhưng worker timeout và retry.

Chọn mô hình **đánh giá lại user authority** hoặc **transaction authority** phù hợp và giải thích cách kiểm soát expiry, version, idempotency, trạng thái và đối soát. Khi không có bằng chứng đủ, **không tạo tác động nhạy cảm**, thay vì fallback sang credential toàn quyền.

### Phần E — Đưa ra kiến trúc và kiểm thử

Vẽ sơ đồ mới với **PEP tại Orders/Refund/Worker**, DB/KMS grants, service identities, authority của job và audit ở control plane. Chọn ít nhất **15 ca trong H01–H40**, bắt buộc có direct service, giả danh identity, delegated authority sai tenant, webhook replay, refund approval bị sửa, policy timeout, KMS grant sai, worker stale job, admin tự cấp quyền và một ca hợp lệ thành công.

**Tiêu chí đạt:** người học mô tả được điều kiện trust ở từng cạnh; không cho phép request được “nâng quyền” theo chuỗi service; phân biệt sự tin cậy của nguồn danh tính, dữ liệu nghiệp vụ và credential của executor; chứng minh các hành động trái quyền **không xuất hiện trong DB/payment/storage**, không chỉ bị API trả lỗi.

## 18. Mẫu Architecture Decision Record: phân cấp trust giữa component

~~~text
ADR-SEC-HIERARCHICAL-TRUST-002 — Trust theo quan hệ và thẩm quyền hẹp

Bối cảnh:
  Nền tảng Orders/Refund gồm Gateway, Orders Service,
  Payment Adapter, Queue/Worker, DB, KMS, Approval và CI/Admin.
  Các component nội bộ từng tin mù vào identity/header/role
  hoặc dùng chung credential và quyền rộng hơn nhu cầu.

Tài sản:
  Đơn hàng nhiều tenant, số tiền hoàn, quyền phê duyệt,
  merchant credential, KMS keys, policy, report và audit.

Threat model:
  User giả claim, một workload bị chiếm, SQL/queue lỗi,
  event bị replay, token cũ, job chậm, operator tự cấp quyền,
  lỗi PDP/KMS và đường direct hoặc failover thiếu PEP.

Trust relation:
  Client->Gateway: chỉ tin verified identity.
  Gateway->Orders: verifier của delegated identity, Orders PEP
    chịu trách nhiệm action/resource authorization.
  Orders->Payment: đúng caller workload + scoped transaction proof;
    Payment không coi mTLS là business Permit.
  Provider->Webhook: verify provenance, event ID, state, amount.
  Queue->Worker: verify job origin/version/execution authority.
  Workload->DB/KMS: grants/roles theo tài sản và hành động.
  Operator->Control Plane: MFA/JIT/approval/SoD và audit.

Bất biến:
  Không có trust bắc cầu mặc định hoặc quyền tăng khi chuyển tiếp.
  Không có truy cập chéo tenant, lệnh hoàn tiền vượt approval,
  decrypt ngoài key grant hoặc tác động khi thiếu Permit.
  Job và approval bị ràng buộc tài nguyên, payload, version, TTL.

Các lựa chọn:
  A. Một nhãn trusted/untrusted và authn ở Gateway.
  B. Identity đã xác minh ở từng boundary và PEP theo
     principal/action/resource/context; grants dữ liệu độc lập.
  C. Như B, đồng thời tách runtime/credential và key theo miền
     nhạy cảm có blast radius lớn.

Quyết định minh họa:
  Chọn B cho luồng chung; dùng C khi risk assessment yêu cầu.
  Gateway không phát Permit nghiệp vụ toàn cục.
  Orders kiểm tra quyền user, tenant và trạng thái.
  Payment/Worker xác minh lệnh giao dịch đã ràng buộc và còn hiệu lực.
  DB, KMS và storage chỉ cấp đặc quyền theo nhiệm vụ.
  Admin/CI không tự cấp quyền rồi tự duyệt/xóa audit.
  Khi PDP hoặc chứng cứ không có: deny protected action.

Tradeoff:
  Thêm IAM/service identity, policy lookups, transaction proof,
  revocation, audit, test xuyên dịch vụ và vận hành key/pool.
  Có thể tăng latency; cần tối ưu bằng cache có scope/hạn an toàn.

Rủi ro tồn dư:
  Lỗi ở identity provider hoặc policy chung;
  quyền admin/control plane tập trung;
  stale capability/cache trong cửa sổ thu hồi đã chấp thuận;
  dữ liệu đã tải ra ngoài và các đường runtime chưa tìm thấy.

Chứng cứ:
  DFD, trust relation matrix, effective IAM/DB/KMS grants,
  tests H01-H40, callback replay, worker state/expiry,
  provider reconciliation, admin audit và route inventory.

Điều kiện phát hành:
  Không có đường trái quyền tới tài sản nhạy cảm trong phạm vi test;
  các luồng được phép vẫn hoạt động;
  mọi trust edge chưa xác minh có owner và kế hoạch khắc phục.

Owner:
  Orders/Payments teams, IAM/Security, platform, DBA, data owner.
~~~

**Lưu ý:** ADR chỉ là ví dụ về cách ghi quyết định. Khi áp dụng, điền công nghệ thực, issuer/audience, workload identity, phiên bản policy, quyền DB/KMS hiệu lực, cách thu hồi, latency, rủi ro pháp lý/hợp đồng và kết quả test cụ thể. Một dòng “đã bật mTLS” không đủ để kết luận quan hệ trust đã an toàn.

### Khi nào nên tách thành nhiều miền tin cậy độc lập?

Nếu một Payment Adapter đang dùng một credential cho mọi tenant, một bug có thể gây tổn thất diện rộng. Tách credential, account, network, key hoặc runtime theo một số nhóm rủi ro có thể giảm blast radius, nhưng cũng tăng chi phí quản lý. Quyết định cần xét:

- **Tài sản và hậu quả:** số tiền, PII, quyền quản trị hoặc secret.
- **Mức cô lập cần thiết:** logic, policy, role, database, key, process hoặc account.
- **Nguồn tin cậy chia sẻ:** IdP, policy engine, KMS admin, CI/CD; một dependency chung có thể vẫn là điểm gây lỗi diện rộng.
- **Khả năng thu hồi:** có thể chặn một tenant/workload mà không làm gián đoạn toàn bộ không?
- **Khả năng vận hành:** đội có đủ năng lực rotation, rollout, monitoring, restore và kiểm thử các miền riêng?

**Phân cấp trust là một quyết định cấu trúc quyền và bằng chứng**, không phải lý do mặc định tăng số microservice hoặc đưa tất cả thành phần vào một chuỗi gọi sâu hơn.

## 19. Checklist review mức trust giữa các component

- [ ] Đã kiểm kê mọi actor và component có thể yêu cầu hoặc thực thi hành động nhạy cảm.
- [ ] Trust được mô tả theo **quan hệ và mục đích**, không chỉ một nhãn high/medium/low.
- [ ] Có phân biệt identity assurance, authority, provenance và sensitivity.
- [ ] Các mối quan hệ có nguồn bằng chứng, verifier, scope, thời hạn và điều kiện thu hồi.
- [ ] Không mặc định trust có tính bắc cầu khi dữ liệu hoặc lời gọi qua nhiều component.
- [ ] Có mô hình phân biệt end-user principal, caller workload và executor credential.
- [ ] Cơ chế delegation không tự mở rộng action/resource/tenant/audience/expiry.
- [ ] Gateway xác thực đầu vào nhưng service PEP vẫn kiểm soát quyền trên tài nguyên.
- [ ] Internal/direct/legacy/debug/worker routes không bỏ qua kiểm soát bắt buộc.
- [ ] mTLS hoặc token workload không bị nhầm là bằng chứng đủ cho business action.
- [ ] Claim quan trọng (role, tenant, amount, approval, status) có nguồn sự thật độc lập được quản lý.
- [ ] DB roles, schema privileges, storage IAM và KMS key grants phản ánh đặc quyền tối thiểu.
- [ ] Service không dùng merchant credential hoặc quyền admin để thực hiện lệnh tùy ý do caller tạo.
- [ ] Webhook và queue có provenance, integrity, schema, chống replay và idempotency.
- [ ] Async executor xác minh authority phù hợp khi chạy; job/payload/approval không bị sửa ngoài quy trình.
- [ ] Quyết định cache/token/capability có scope và hiệu lực; thu hồi được mô tả đúng giới hạn kỹ thuật.
- [ ] Không có xử lý lỗi PDP/KMS/identity bằng cách cấp quyền rộng hơn hoặc bỏ qua guard.
- [ ] Điều kiện nghiệp vụ TOCTOU được kiểm tra gần điểm side effect, bằng transaction/version khi cần.
- [ ] Không có xuất dữ liệu, refund, download hay thay policy trước khi đáp ứng các kiểm soát bắt buộc.
- [ ] CI/CD, operator, migration, backup và break-glass có role, approval và audit riêng.
- [ ] Quyền sửa security controls không tập trung vô hạn vào cùng một principal mà không có biện pháp bổ sung.
- [ ] Cache, logs, exports, snapshots và analytics không làm mất ranh giới dữ liệu.
- [ ] Đã thử các ca Permit, Deny, giả identity, sai scope, lỗi policy, stale authority, direct path và replay.
- [ ] Với Deny, kiểm tra **side effect thật** tại DB, provider, KMS, queue, storage; không chỉ HTTP status.
- [ ] Mọi thay đổi identity provider, token audience, service account, route hoặc KMS grant được review lại trust matrix.
- [ ] Có owner cho các trust relation chưa xác minh; ADR ghi tradeoff, blast radius, rủi ro tồn dư và release gates.

## 20. Câu hỏi tự đánh giá và kết luận

1. Hierarchical trust có nghĩa service ở “tầng cao” được toàn quyền đối với service ở “tầng thấp” không? Vì sao?
2. Vì sao nên tách mức bảo đảm danh tính, thẩm quyền, độ tin cậy của dữ liệu và mức nhạy cảm tài sản?
3. Gateway đã kiểm tra token hợp lệ. Orders Service vẫn cần xác minh điều gì khi xử lý refund?
4. mTLS xác nhận điều gì giữa Orders và Payment Adapter? Điều gì nó không xác nhận?
5. Ví dụ nào minh họa rõ trust **không bắc cầu mặc định** qua nhiều service?
6. Delegated authority khác với service credential trong những tình huống nào?
7. Nếu Service A có quyền đọc dữ liệu của một tenant, tại sao Service B không thể tự nhận quyền ấy khi A gọi B?
8. Confused deputy xuất hiện khi nào trong luồng refund và cách kiểm tra ở Payment Adapter giúp gì?
9. Một chữ ký webhook hợp lệ đã đủ cập nhật trạng thái giao dịch chưa? Còn cần các kiểm tra nào?
10. Vì sao việc tin cùng một claim đã được hai service chuyển tiếp không tương đương hai nguồn sự thật độc lập?
11. Một worker chạy job cũ sau khi user mất quyền có thể hợp lệ trong những trường hợp nào? Authority nào phải có?
12. Cách một request hoặc job có thể **tăng quyền trái phép** khi dùng credential của executor là gì?
13. Điều gì nguy hiểm khi dùng role admin cho runtime chỉ để khắc phục thiếu grant?
14. Tại sao quyền đổi IAM/KMS policy là boundary khác với quyền dùng API nghiệp vụ?
15. Bạn sẽ thiết kế TTL, audience, scope và revoke như thế nào cho capability truyền qua nhiều service?
16. Khi PDP timeout hoặc trả Indeterminate, có thể xem kết quả là Permit không? Vì sao?
17. Nếu một API trả 403 nhưng refund đã được gửi tới provider, bài test có đạt không?
18. Một service mới chạy trong cùng cluster với Orders có tự được tin ở mọi API không?
19. Những thay đổi nào phải khiến nhóm cập nhật trust matrix: token issuer, service account, queue producer, DB role hay route failover?
20. Làm sao đánh giá phạm vi tối đa bị ảnh hưởng khi **chỉ một** workload credential bị lộ?
21. Những trường hợp nào đáng tách credential hoặc runtime theo tenant thay vì dùng chung một service?
22. Vì sao “100% các cạnh trust đã liệt kê có control” vẫn có thể bỏ sót shadow route hoặc đường admin?

**Ghi nhớ:** **mức trust giữa các component không phải một thang quyền tự động**, mà là mạng các **quan hệ có điều kiện**: bên nào được phép khẳng định điều gì, bằng chứng nào chứng minh, bên nhận kiểm tra ở đâu, trong phạm vi và thời gian nào. Hãy ngăn **tin cậy bắc cầu**, **kế thừa đặc quyền không có căn cứ** và **confused deputy**; đồng thời kết hợp phân quyền theo tài nguyên, IAM/DB/KMS grants hẹp, kiểm tra dữ liệu ở boundary, xử lý lỗi theo hướng từ chối và xác minh side effect. Đó là nền tảng của thiết kế an toàn theo đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công.
