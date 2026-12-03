# Service identity riêng biệt

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **service identity** (danh tính của dịch vụ/workload) và phân biệt nó với **danh tính người dùng**, **credential**, **role/quyền** và **ủy quyền thay mặt người dùng**.
- Nêu lý do mỗi workload có mức tin cậy hoặc nhiệm vụ khác nhau nên có **danh tính riêng có thể xác minh**, thay vì dùng chung một service account hoặc API key toàn quyền.
- Xác định ranh giới tin cậy giữa API, worker, queue, database, object storage, policy service, môi trường triển khai và các tenant.
- Thiết kế định danh theo **least privilege**, đúng audience/action/resource, có thời hạn và cơ chế rotation/revocation phù hợp.
- Phân tích việc xác thực service-to-service qua workload identity, token và mTLS mà **không đánh đồng xác thực service với phân quyền dữ liệu**.
- Ngăn các lỗi phổ biến như **confused deputy**, **lateral movement**, dùng nhầm credential giữa môi trường, giả mạo caller và chuyển tiếp token không đúng audience.
- Xây ma trận IAM, threat model, bài kiểm thử dương/âm và lộ trình thay shared identity bằng identity được cấp có phạm vi.
- Đánh giá những quyết định thiết kế trước khi triển khai, kể cả hệ thống bất đồng bộ, multi-tenant và xử lý lỗi theo hướng an toàn.

## 1. Service identity là gì?

**Service identity** là danh tính mà hệ thống sử dụng để nhận diện **một dịch vụ, ứng dụng hoặc workload đang chạy** khi nó tương tác với thành phần khác. Ví dụ: `billing-api`, `invoice-export-worker`, `notification-sender`, `policy-evaluator` hoặc một job xử lý tài liệu.

Danh tính service giúp trả lời:

> “Thành phần nào đang gọi tôi, và tôi có bằng chứng đáng tin rằng lời khai danh tính đó là đúng không?”

Danh tính có thể được thể hiện qua workload certificate, token do issuer đáng tin phát hành, service account của nền tảng hoặc một cơ chế định danh workload tương đương. Cơ chế cụ thể phụ thuộc môi trường.

**Service identity riêng biệt** nghĩa là các thành phần **khác chức năng, mức đặc quyền hoặc ranh giới tin cậy** được cấp danh tính có thể phân biệt và quản lý riêng. Chúng không tự động phải có một danh tính cho *mỗi process* hay *mỗi request*: cần chọn độ chi tiết phù hợp. Một nhóm replica của cùng workload có thể dùng chung một *logical service identity* khi có chính sách rõ; nhưng worker xử lý file không đáng tin thường không nên dùng danh tính đặc quyền của policy administrator.

### Tình huống đơn giản

Một SaaS có ba thành phần:

- `billing-api` đọc metadata hóa đơn để phục vụ người dùng.
- `invoice-export-worker` đọc những object cần thiết và ghi file ZIP cho job đã duyệt.
- `notification-service` gửi email thông báo và không cần đọc nội dung hóa đơn.

**Thiết kế yếu:** cả ba dùng credential `platform-service-admin` với quyền đọc/ghi mọi bucket, sửa mọi bảng và gửi email. Nếu notification service bị khai thác, attacker có thể lấy quyền xử lý hóa đơn dù nhiệm vụ gửi thông báo không cần.

**Thiết kế tốt hơn:** ba danh tính riêng được giới hạn theo nhiệm vụ. Một lỗi của notification service không tự biến nó thành export worker hoặc DB administrator; các dịch vụ còn phải xác minh danh tính và kiểm tra quyền trước khi thực hiện hành động nhạy cảm.

> **Thông điệp:** Định danh riêng giúp hệ thống **biết ai đang gọi, giới hạn quyền của bên gọi và truy vết chính xác**. Nhưng không có nghĩa “service đã xác thực thì mọi yêu cầu đều được phép”.

## 2. Phân biệt identity, credential, quyền và người dùng

Những khái niệm sau thường bị gộp thành một từ “service account”, gây sai lệch khi review.

| Khái niệm | Ý nghĩa | Ví dụ | Điều không được suy ra |
| --- | --- | --- | --- |
| **Service identity** | Danh tính logic của workload được xác minh | `invoice-export-worker/prod` | Tự động có quyền đọc mọi hóa đơn |
| **Credential** | Bằng chứng để chứng minh danh tính hoặc truy cập tài nguyên | Chứng chỉ mTLS, access token, khóa | Credential tồn tại mãi hoặc luôn đúng audience |
| **Role/policy** | Quy định hành động trên tài nguyên được phép | Read prefix export-input, publish report output | Mọi người dùng do service chuyển tiếp đều có quyền tương tự |
| **Human identity** | Danh tính người dùng/operator thực hiện nghiệp vụ | `user-A`, `support-operator` | Tương đương danh tính process xử lý request |
| **Delegated authority** | Quyền bị giới hạn để service làm thay một chủ thể | Export job J cho hóa đơn A1 đến hạn T | Quyền máy của worker bao trùm mọi yêu cầu người dùng |
| **Trust anchor/issuer** | Nguồn chứng nhận danh tính được chấp nhận | CA hoặc issuer được cấu hình | Mọi claim/tài nguyên thuộc issuer đều được chấp thuận |
| **Workload instance** | Một bản chạy cụ thể của service | Pod/job/container instance 47 | Mọi replica luôn có cùng trạng thái và quyền cần thiết |

Một workload có thể cần **hai lớp danh tính**:

1. **Workload identity:** chứng minh `invoice-export-worker` đang gọi storage/policy service.
2. **End-user/job context:** biểu thị *ai đã yêu cầu export, tài nguyên nào, action nào và quyền có còn hiệu lực không*.

Không được thay lớp (2) bằng lớp (1). Worker có credential thật vẫn có thể bị lợi dụng làm **confused deputy** nếu nó xử lý một message yêu cầu đọc tài liệu ngoài quyền của người dùng.

### Service identity không phải một chuỗi tên tùy ý

Không nên tin các header `X-Service-Name: billing-api` hoặc trường JSON `service: "billing-api"` là danh tính đã xác thực. Đó chỉ là input cho đến khi được **ràng buộc với một chứng cứ xác thực** từ kênh và issuer đáng tin, đúng đối tượng và thời hạn.

## 3. Vì sao dùng chung service identity nguy hiểm?

Khi nhiều workload cùng một danh tính, hệ thống khó phân biệt tác vụ và thường phải cấp **hợp của mọi quyền** cần cho các workload. Đây là dạng **privilege aggregation**: quyền lớn dần theo số consumer, tạo blast radius không cần thiết.

### Những vấn đề thực tế

1. **Một điểm lộ credential, nhiều hệ quả:** service ít tin cậy bị chiếm có thể truy cập dữ liệu của service nhạy cảm khác.
2. **Không có ranh giới quyền theo chức năng:** `notification-service` được cấp quyền đọc hóa đơn chỉ vì dùng credential chung.
3. **Khó thu hồi có chọn lọc:** xoay một secret có thể làm dừng tất cả consumer; đội vận hành ngại thu hồi nên credential sống lâu.
4. **Audit mơ hồ:** storage chỉ thấy `platform-worker`, không biết service thực nào đã đọc object.
5. **Cross-environment access:** cùng token/role dùng ở development và production làm môi trường yếu trở thành bàn đạp.
6. **Lateral movement:** attacker dùng quyền API thấp để gọi admin service hoặc lấy credential dùng chung.
7. **Policy drift:** mỗi nhóm yêu cầu thêm một quyền vào role chung; rất ít ai chủ động gỡ quyền cũ.
8. **Khó cô lập lỗi:** không thể khóa chỉ worker bị lộ mà giữ những thành phần khác hoạt động bình thường.
9. **Tenant boundary yếu:** một account đọc mọi tenant trở thành cơ chế chia sẻ dữ liệu rộng, dù ứng dụng có folder riêng.
10. **Chuyển tiếp quyền không chủ đích:** service được “tin” nên các backend bỏ kiểm tra actor/resource mà request đại diện.

### Phạm vi ảnh hưởng khác nhau thế nào?

| Sự kiện | Shared identity toàn hệ thống | Identity riêng theo nhiệm vụ |
| --- | --- | --- |
| Notification service bị chiếm | Có thể dùng chung quyền đọc storage nếu role rộng | Chủ yếu giới hạn trong API gửi thông báo được cấp |
| Worker cần thêm quyền ghi báo cáo | Mọi consumer role chung có thêm quyền | Chỉ role của worker được thay đổi |
| Credential bị lộ | Phải rotate đồng loạt, khó quy nguồn | Thu hồi đúng identity/credential và điều tra scope liên quan |
| Audit một object bị đọc trái phép | Cùng actor machine cho nhiều service | Có thêm service identity và correlation để truy vết |
| Development bị chiếm | Nếu credential dùng chung, có thể lan sang production | Danh tính/audience/quyền phân tách theo môi trường |

**Cảnh báo:** tách thành hai account nhưng cả hai đều có policy `*:*` không đạt mục tiêu. Cần kiểm tra **quyền hiệu lực**, khả năng giả mạo/assume role, đường mạng và secret mà mỗi workload còn tiếp cận được.

## 4. Chọn độ chi tiết của service identity

Không có quy tắc “mỗi container phải có một account” cho mọi kiến trúc. Thiết kế theo **ranh giới đặc quyền và nhu cầu thu hồi**.

### Các phương án

| Mức danh tính | Ví dụ | Khi nào phù hợp | Lưu ý |
| --- | --- | --- | --- |
| Theo toàn hệ thống | `platform-service` | Thường chỉ nên cân nhắc cho chức năng rất hạn chế | Dễ gom quyền quá rộng, audit mờ |
| Theo ứng dụng/workload | `billing-api`, `export-worker` | Mặc định hợp lý cho nhiều hệ thống | Các replica cùng role phải có nhiệm vụ tương đồng |
| Theo môi trường | `billing-api/dev` và `billing-api/prod` | Gần như luôn cần khi có môi trường tách biệt | Không cho non-prod assume prod role |
| Theo chức năng nhạy cảm | `signer`, `policy-admin`, `backup-reader` | Chức năng có đặc quyền/tác động khác biệt | Cần giới hạn interface và network path |
| Theo tenant/nhóm dữ liệu | `export-worker/tenant-A` | Khi yêu cầu cô lập tenant mạnh và hạ tầng hỗ trợ | Chi phí identity lifecycle/policy có thể tăng đáng kể |
| Theo job/phiên | Credential ngắn hạn chỉ cho job J | Khi cần scope cực hẹp hoặc xử lý input không đáng tin | Cần cấp phát, ràng buộc và thu hồi có khả năng vận hành |
| Theo tác vụ quản trị tạm thời | `incident-operator/session-T` | Break-glass hoặc thay chính sách nhạy cảm | Cần phê duyệt, giới hạn thời gian và audit |

Một quyết định nên dựa trên:

- **Mức độ khác biệt về quyền:** workload A cần đọc file, B chỉ cần gửi email?
- **Mức tin cậy của input:** parser xử lý dữ liệu không đáng tin có thể bị khai thác dễ hơn signer.
- **Blast radius chấp nhận được:** một process bị chiếm có thể tiếp cận bao nhiêu tenant, key và workload?
- **Khả năng thu hồi độc lập:** có thể vô hiệu hóa một service mà không ngắt toàn bộ hệ thống?
- **Giám sát/audit:** cần định danh đến ứng dụng, tenant, process instance hay job?
- **Ràng buộc hiệu năng/vận hành:** cấp nhiều credential ngắn hạn, key rotation và policy thay đổi tốn chi phí bao nhiêu?

**Ví dụ đánh đổi:** nhiều replica cùng code và quyền có thể dùng chung logical identity trong một trust boundary, với token/certificate được cấp riêng cho instance theo cơ chế nền tảng. Không nên nhân 10.000 long-lived secrets chỉ để tạo “một identity mỗi pod”; như vậy còn tăng bề mặt quản lý bí mật.

## 5. Ranh giới tin cậy và sơ đồ định danh

Xét một hệ thống hóa đơn đa tenant:

```mermaid
flowchart TD
    U["Người dùng A/B"] --> API["Billing API identity"]
    API --> AUTH["Token verifier / user context"]
    API --> POL["Policy service identity"]
    API --> DB[("Invoice metadata DB")]
    API --> J[("Job store + queue")]
    J --> W["Export worker identity"]
    W --> POL
    W --> O[("Private object storage")]
    W --> OUT[("Export artifact storage")]
    N["Notification identity"] --> MAIL["Email provider"]
    SIGN["Scoped signing identity"] --> KMS[("KMS / key policy")]
    W -. "Chỉ gọi qua contract được cấp" .-> SIGN
    OPS["Admin identity có kiểm soát"] --> POL
```

Mỗi mũi tên cần được đánh giá **hai điều riêng**:

1. **Caller authentication:** backend biết đúng service/workload nào đang gọi không?
2. **Action authorization:** service ấy được phép thực hiện action trên tài nguyên **nào, với scope và context gì**?

Một kết nối mTLS có thể chứng minh danh tính của `export-worker`. Nó không tự chứng minh người dùng A được export hóa đơn của B; worker vẫn phải có job scope có thẩm quyền và cơ chế kiểm soát quyền theo thiết kế.

### Các ranh giới phải kiểm kê

- **Client → API:** user token, session, credential và dữ liệu request không được trộn với service identity.
- **API → database:** DB role chỉ có thao tác cần thiết; query dùng metadata có thẩm quyền và policy tenant.
- **API → queue:** message có thể bị replay/sửa/đến trễ; không tin cờ `approved=true` là đủ.
- **Queue → worker:** worker phải lấy job context từ nguồn có thẩm quyền, không dùng machine identity để bỏ user/object authorization.
- **Worker → storage:** storage/IAM giới hạn nơi đọc và ghi. Không cấp quyền đọc mọi bucket nếu chỉ cần input của report job.
- **Service → policy/signer:** policy/signer xác thực workload caller **và** điều kiện hành động; key ký không được lộ.
- **Operator → control plane:** operator dùng human identity, phê duyệt và audit; không mượn credential của worker làm đường quản trị.

## 6. Nguyên tắc thiết kế service identity riêng biệt

### 6.1. Tên và định danh không thay thế bằng chứng

Tên `report-worker` chỉ là label. Backend cần kiểm tra token/certificate qua issuer/CA đáng tin, audience, thời hạn, subject và các ràng buộc chính sách phù hợp.

### 6.2. Định danh nhất quán với môi trường

`billing-api/staging` không nên được xem như `billing-api/prod` vì có cùng code. Các nguồn cấp token, role, key và trust policy phải ràng buộc môi trường/namespace/project khi cần.

### 6.3. Chỉ cấp khả năng đúng nhiệm vụ

`notification-service` có thể được phép gọi `notifications:send`, nhưng không cần `invoice:read` hoặc `policy:admin`. Workload signer chỉ ký những payload có mục đích được kiểm soát; không cho mọi service gọi `sign(arbitrary_bytes)` chỉ vì đã có mTLS.

### 6.4. Ưu tiên credential ngắn hạn và cơ chế cấp phát có thẩm quyền

Khi nền tảng hỗ trợ, sử dụng workload identity/federation hoặc token/certificate có thời hạn và rotation được tự động hóa thay cho API key tĩnh được sao chép vào image, source code hoặc nhiều Pod.

### 6.5. Không dựa vào vị trí mạng là bằng chứng danh tính

Một request đến từ private subnet, trong cluster hoặc qua sidecar không tự chứng minh đúng workload. Network segmentation là **phòng vệ bổ sung**, không thay xác thực và phân quyền caller.

### 6.6. Phân biệt người dùng và workload ngay trên hợp đồng

Một backend có thể cần đồng thời:

```text
caller_service = verified workload identity
on_behalf_of  = verified user/job context, when applicable
action        = specific operation
resource      = authoritative ID + tenant
context       = state, time, policy version, constraints
```

Không lấy `on_behalf_of` từ một header do bất kỳ caller nào tự thêm. Nếu hỗ trợ ủy quyền, phải xác thực nguồn, scope, audience, chuỗi ủy thác và tuổi thọ của bằng chứng đó.

### 6.7. Đặt điểm kiểm tra tại nơi sử dụng đặc quyền

Một worker có thể nhận job đã qua API guard, nhưng nếu worker có đường đọc storage trực tiếp từ message chưa xác minh, hệ thống vẫn bị bypass. Phải bảo vệ cả job và đường storage, phù hợp **complete mediation** và **non-bypassability**.

## 7. Phân biệt authentication của workload và authorization của thao tác

Xét bốn yêu cầu đến một dịch vụ báo cáo:

| Caller | Danh tính service hợp lệ? | Yêu cầu | Quyết định mong muốn |
| --- | --- | --- | --- |
| `export-worker` | Có | Đọc object A1 nằm trong job J1 được cấp | Có thể cho phép nếu tất cả ràng buộc hợp lệ |
| `export-worker` | Có | Đọc object B1 ngoài phạm vi J1 | **Từ chối** dù đúng service identity |
| `notification-service` | Có | Truy cập API ký report URL | Từ chối nếu nhiệm vụ không cần |
| Workload không xác minh được | Không | Gửi request có `X-Service: export-worker` | **Từ chối** dù header khai tên hợp lệ |

**Nhận diện thành công** chỉ cho hệ thống biết *ai*. Câu hỏi *được làm gì* cần policy và tài nguyên cụ thể. Nếu API dùng `if service == "export-worker": allow_all`, sự riêng biệt về danh tính có thể trở thành **cửa sau đặc quyền**, chứ không bảo vệ hệ thống.

### Các nguồn quyền có thể phối hợp

- **IAM/resource policy:** workload có quyền đọc prefix/bucket/DB table hay gọi API nào?
- **Application policy:** job/actor có quyền trên object/tenant/action cụ thể không?
- **Domain state:** tài liệu đã sẵn sàng, chưa bị cách ly/thu hồi?
- **Capability:** token/grant có scope, issuer, audience, expiry và chống replay phù hợp?
- **Network control:** caller có thể kết nối đến endpoint cần thiết không?
- **Audit:** ai thực hiện hành động và bằng chứng nào được sử dụng?

Một lớp không tự thay tất cả lớp khác. IAM cho phép worker đọc một prefix không chứng minh nó được trả nội dung tenant B cho người dùng A.

## 8. Cấp và xác minh credential cho service

Có nhiều cơ chế hợp lệ: certificate mTLS, token của nền tảng, OIDC workload federation hoặc một hình thức service account được quản trị. Quy tắc chung là **nguồn phát đáng tin, ràng buộc đúng đối tượng và vòng đời giới hạn**.

### Các bước logic

```mermaid
sequenceDiagram
    participant W as Workload A
    participant I as Trusted workload issuer
    participant B as Service B
    participant P as Policy
    W->>I: Chứng minh workload identity theo cơ chế nền tảng
    I-->>W: Credential ngắn hạn cho A, audience B
    W->>B: Request + credential
    B->>B: Xác minh issuer, signature/chain, subject, audience, expiry
    alt Bằng chứng danh tính không hợp lệ
        B-->>W: Không thực hiện
    else Workload A đã được xác minh
        B->>P: Authorize A + action + resource + context
        P-->>B: ALLOW / DENY / INDETERMINATE
        alt Chỉ ALLOW hợp lệ
            B-->>W: Kết quả trong phạm vi được cấp
        else DENY hoặc ERROR
            B-->>W: Không cấp quyền hoặc dữ liệu
        end
    end
```

Các bước phát credential phụ thuộc nền tảng. Không tự xây issuer, JWT validator hoặc thuật toán mật mã nếu đã có thư viện/giải pháp được thẩm định.

### Các thuộc tính cần xác minh

- **Issuer/trust anchor:** đây có phải issuer/CA đã được cấu hình cho môi trường này?
- **Subject/workload:** caller nào được khẳng định; có ràng buộc namespace, project, deployment hay cluster không?
- **Audience:** credential này được phát cho **đúng bên nhận** hay được chuyển từ service khác sang?
- **Validity:** `not before`, expiry, rotation/revocation theo chính sách.
- **Integrity:** chữ ký/chứng chỉ và kênh xác thực được kiểm chứng.
- **Context:** caller identity có được dùng đúng với action và resource cần thiết?
- **Error:** thiếu khóa, response lạ, timeout hoặc verifier lỗi có bị biến thành `ALLOW` không?

**Không copy bearer token** từ dịch vụ A sang B/C nếu token chỉ dành cho audience A; chuyển tiếp tùy ý vừa sai ngữ cảnh vừa tăng số nơi credential có thể bị lộ.

### mTLS bảo vệ điều gì?

mTLS có thể xác thực **cả client và server** qua chứng chỉ và thiết lập kênh được bảo vệ. Nhưng certificate client xác thực workload chỉ là **điều kiện nhận dạng**. Relying service vẫn phải kiểm tra tên/identity hợp lệ, chính sách caller → API, resource/action và bất kỳ delegated user context nào.

**Lưu ý:** mTLS không tự bảo vệ queue message sau khi nó được lưu, cũng không bảo đảm controller/worker không có lỗi object-level authorization.

## 9. Thực hành nguyên tắc tại Kubernetes

Kubernetes có **ServiceAccount** để cấp danh tính ở phạm vi namespace cho workload/pod tương tác với các API hoặc cơ chế liên kết danh tính được hỗ trợ. Một Pod không nhất thiết phải nhận tất cả quyền của namespace; quyền Kubernetes API phụ thuộc **RBAC** và cấu hình liên quan.

### Phản ví dụ cấu hình

```yaml
# Không phải khuyến nghị.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: platform-admin-shared
  namespace: app
---
# Nhiều Pod thuộc nhiều chức năng cùng dùng:
# serviceAccountName: platform-admin-shared
# RoleBinding có quyền rộng ở cluster.
```

Nếu cùng service account này được bind quyền đọc secrets hoặc sửa resource trên diện rộng, việc chiếm một Pod ít tin cậy có thể tác động tới hệ thống khác.

### Hai service account logic cho hai nhiệm vụ

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: billing-api
  namespace: billing-prod
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-export-worker
  namespace: billing-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: billing-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      serviceAccountName: billing-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: example.invalid/billing-api:reviewed-version
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
          ports:
            - containerPort: 8080
```

Đây chỉ là **manifest minh họa một phần**. Các tên image/namespace không phải cấu hình production; cần thêm NetworkPolicy, resource limits, liveness/readiness, secret handling, RBAC, policy admission và storage config theo môi trường.

**Chú ý:** `automountServiceAccountToken: false` ngăn tự mount token API vào Pod theo cách mặc định. Nếu một workload **cần** token để gọi Kubernetes API hoặc workload identity provider, hãy dùng **cơ chế projection/issuer được hỗ trợ**, cấu hình audience, thời hạn và quyền phù hợp, không bật mount rộng cho mọi Pod vì tiện.

### Projected service-account token có audience

Ví dụ khi workload cần một token dành riêng cho một relying service hiểu và xác minh token loại này:

```yaml
# Chỉ là phần Pod spec minh họa. Relying service phải xác minh token.
spec:
  serviceAccountName: invoice-export-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: example.invalid/export-worker:reviewed-version
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: internal-policy-api
              expirationSeconds: 1800
```

**Diễn giải đúng:**

- Token được yêu cầu cho `internal-policy-api`, **không** nên đưa nguyên sang storage hoặc dịch vụ có audience khác.
- Relying service phải dùng cơ chế xác minh issuer/claim/binding được hỗ trợ; **không** tin token chỉ vì nó nằm trong đường mount.
- Token có thời hạn và có thể được kubelet làm mới theo cơ chế triển khai; consumer cần đọc token hiện hành phù hợp thay vì giữ vô hạn bản copy cũ.
- Nếu workload cần truy cập cloud object storage, phải thiết kế **workload federation/cloud role** và policy riêng; không suy ra Kubernetes ServiceAccount token mặc nhiên có quyền đọc bucket.
- RBAC Kubernetes kiểm soát **Kubernetes API**, không thay quyền ứng dụng hoặc cloud IAM. Một ServiceAccount được đặt tên riêng mà vẫn bind cluster-admin không phải least privilege.

### Bảng quyền tối thiểu cần review

| Workload identity | Kubernetes API | App/API | Data/Cloud IAM |
| --- | --- | --- | --- |
| `billing-api` | Không có quyền nếu không cần | Xác minh user, gọi policy theo action | Đọc metadata trong scope ứng dụng |
| `invoice-export-worker` | Không có quyền nếu không cần | Đọc job được phân công, gọi policy | Chỉ đọc input/cấp output trong scope job |
| `notification-service` | Không có quyền nếu không cần | Gửi notification qua API được bảo vệ | Không đọc invoice storage |
| `policy-service` | Theo nhiệm vụ quản lý policy | Cung cấp decision endpoint | Đọc dữ liệu policy cần thiết |
| `signer` | Không có quyền nếu không cần | Ký grant đúng loại, kiểm caller | Chỉ dùng key cụ thể theo KMS policy |
| `cleanup-worker` | Chỉ khi phải quản lý Pod/Job | Dọn staging resource đã đủ điều kiện | Quyền xóa riêng staging; không xóa published |

**Để review đúng:** quyền thực tế gồm RBAC, IAM cloud, volume mount, network reachability, role assumption, resource policy và credential phụ. Tên service account không thể hiện hết các đường này.

## 10. Ví dụ đối chiếu: dùng chung API key và workload identity

### Phản ví dụ: khóa dùng chung cho nhiều chức năng

```python
# PHẢN VÍ DỤ — không dùng trong production.
SHARED_PLATFORM_TOKEN = "static-credential-copied-to-every-service"


def send_notification(mail_client):
    mail_client.send_email(token=SHARED_PLATFORM_TOKEN)


def export_invoice(storage_client, invoice_path):
    # Cùng một token có quyền đọc toàn storage.
    return storage_client.read_any(
        token=SHARED_PLATFORM_TOKEN,
        path=invoice_path,
    )
```

Không chỉ có nguy cơ lộ secret trong source code, mà **khả năng sử dụng token** cũng vượt quá nhiệm vụ của từng consumer. Dù chuyển token sang biến môi trường, rủi ro chia sẻ quyền vẫn tồn tại nếu các process tiếp tục dùng cùng một credential.

### Thiết kế hợp đồng riêng

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


@dataclass(frozen=True)
class VerifiedWorkload:
    service_id: str
    environment: str
    issuer: str


@dataclass(frozen=True)
class VerifiedUser:
    subject_id: str
    tenant_id: str


@dataclass(frozen=True)
class ExportJob:
    id: str
    actor_id: str
    tenant_id: str
    resource_ids: tuple[str, ...]
    state: str
    version: int


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


class JobRepository(Protocol):
    def get_authoritative(self, job_id: str) -> ExportJob | None: ...


class ExportAuthorizer(Protocol):
    def evaluate(self, workload: VerifiedWorkload, job: ExportJob) -> Decision:
        ...


class ScopedStorage(Protocol):
    def read_for_job(self, job_id: str, resource_id: str) -> bytes: ...


def execute_export_job(
    workload: VerifiedWorkload,
    job_id: str,
    jobs: JobRepository,
    authorizer: ExportAuthorizer,
    storage: ScopedStorage,
):
    # Chỉ workload export đúng môi trường được chạy use case.
    if workload.service_id != "invoice-export-worker":
        raise Forbidden()
    if workload.environment != "prod":
        raise Forbidden()

    job = jobs.get_authoritative(job_id)
    if job is None or job.state != "READY":
        raise JobUnavailable()

    try:
        decision = authorizer.evaluate(workload, job)
    except AuthorizationUnavailable:
        raise SecurityDependencyUnavailable()

    if decision is not Decision.ALLOW:
        raise ForbiddenOrUnavailable()

    # Repo/policy phải đảm bảo từng resource trong job được phép.
    # Storage/IAM phải hạn chế scope và kiểm tra job association.
    return [
        storage.read_for_job(job.id, resource_id)
        for resource_id in job.resource_ids
    ]
```

**Các giới hạn quan trọng của mã giả:**

- `VerifiedWorkload` là dataclass, **không tự chứng minh** dữ liệu đã qua xác thực; chỉ lớp identity verifier có thẩm quyền được tạo nó tại ranh giới đáng tin.
- So sánh chuỗi `service_id` trong use case chỉ là **defense-in-depth cấp ứng dụng**, không thay xác minh cryptographic ở network boundary hoặc IAM.
- `jobs.get_authoritative` phải trả record từ nguồn server, không lấy job scope do client gửi.
- `authorizer.evaluate` phải kiểm tra quyền actor/job, action và resource theo hợp đồng; **đúng workload chưa đủ**.
- Nếu policy từ chối vì một resource trong job, không được chuyển sang đọc toàn bộ danh sách.
- Token, IAM và storage adapter thực sự phải hạn chế workload đọc/ghi theo scope; tên `ScopedStorage` không tạo bảo vệ tự động.
- Mã chưa xử lý TOCTOU, retry, thu hồi quyền, streaming, artifact state và exception không mong đợi; chúng phải được xử lý riêng trong production.

### Hợp đồng quyết định khi lỗi

```text
workload credential invalid/expired/wrong audience
  -> do not establish VerifiedWorkload

workload identity valid but not authorized for service endpoint
  -> DENY

workload authorized but user/job/resource out of scope
  -> DENY

policy timeout, missing data, unknown result
  -> INDETERMINATE / error -> no privileged action

only explicit ALLOW for correct workload + job + resource
  -> perform narrowly scoped operation
```

Chuyển tất cả lỗi thành `ALLOW` để “giữ hệ thống chạy” là **fail-open**. Việc trả `403` hay `503` phụ thuộc hợp đồng lỗi, nhưng **không** được thực hiện thao tác trái quyền.

## 11. Mối quan hệ với user identity và ủy quyền thay mặt

Trong thực tế, `billing-api` cần thực hiện thao tác cho người dùng A. Khi service gọi downstream, hệ thống có thể cần truyền:

- **Caller service identity:** bằng chứng `billing-api` là workload được phép gọi endpoint.
- **End-user context:** principal A được xác minh và action/resource mà A muốn.
- **Delegated authority:** bằng chứng API được phép làm thay A **trong phạm vi xác định**.

### Anti-pattern: machine identity “che” mọi yêu cầu người dùng

```text
User A -> Billing API -> Export Worker -> Storage

Worker:
  "Tôi là export-worker, có storage admin key,
   nên bất kỳ documentId nào trong job cũng được đọc."
```

Đây là confused deputy. A chỉ cần gửi ID của tài liệu tenant B là có thể dụ worker dùng đặc quyền của nó.

### Mô hình an toàn hơn

```mermaid
sequenceDiagram
    actor U as Người dùng A
    participant API as Billing API identity
    participant P as Policy
    participant J as Job store
    participant W as Export worker identity
    participant S as Scoped storage
    U->>API: Request export invoice A1
    API->>API: Verify human identity A
    API->>P: Authorize A + export + A1
    P-->>API: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        API->>J: Create authoritative job actor=A, scope=A1, expiry/version
        API-->>U: Job reference
        J-->>W: Dispatch job ID, not arbitrary path
        W->>W: Authenticate own workload identity
        W->>J: Load authoritative job + scope
        W->>P: Validate effective job authorization
        P-->>W: ALLOW / DENY / ERROR
        alt ALLOW
            W->>S: Read only A1 within scoped job
            W->>J: Commit private artifact state
        else DENY / ERROR
            W->>J: Stop without unauthorized output
        end
    else DENY / ERROR
        API-->>U: No authorized export
    end
```

Có nhiều cách bảo vệ job:

1. **Job record có thẩm quyền:** queue chỉ chuyển `job_id`, worker lấy actor/scope/state từ database và kiểm tra hiệu lực.
2. **Capability được ràng buộc:** được cấp bởi issuer đáng tin, chỉ áp dụng cho action/resource/job, audience/expiry thích hợp; worker xác minh trước khi dùng.
3. **Kết hợp:** job record kiểm tra lại khi thực thi; token ngắn hạn giới hạn caller và truy cập storage.

Không cần áp dụng cùng một mẫu cho mọi job. Nhưng **không được nâng trường `approved=true` trong payload thành quyền máy không giới hạn**.

### Thu hồi quyền khi job đang chờ

Thiết kế phải nêu:

- Khi A mất quyền sau lúc tạo job, worker có **kiểm tra lại** trước khi sử dụng dữ liệu không?
- Nếu dùng grant có hạn, grant bị thu hồi/hết hạn khi nào; worker xử lý thế nào?
- Artifact đã tạo nhưng chưa tải có cần kiểm tra quyền ở download API?
- Retry, replay và xử lý đồng thời có giữ đúng actor/scope/version không?

Định danh riêng giúp biết workload đang làm gì, nhưng **không tự giải quyết quyền đã thay đổi theo thời gian**.

## 12. Danh tính riêng trong multi-tenant

Một SaaS có thể chạy chung worker cho nhiều tenant. Có hai lớp phân tách khác nhau:

- **Workload identity:** ví dụ `export-worker/prod` có nhiệm vụ xử lý export theo job.
- **Tenant/resource authorization:** job J chỉ chứa dữ liệu tenant A được phép; storage và policy giới hạn quyền ở phạm vi cần thiết.

### Chọn mô hình phù hợp

| Thiết kế | Lợi ích | Giới hạn/rủi ro |
| --- | --- | --- |
| Shared worker identity + object-level authz | Đơn giản và tiết kiệm tài nguyên | Worker bị chiếm có thể có quyền hạ tầng rộng nếu không có scope tầng dưới |
| Worker riêng theo nhóm rủi ro | Tách dữ liệu nhạy cảm khỏi parser ít tin cậy | Tốn vận hành và nhiều cấu hình IAM |
| Workload identity riêng theo tenant | Thu hẹp blast radius ở tầng IAM | Số role/token lớn, lifecycle và tránh tenant mix-up phức tạp |
| Per-job scoped credentials/capabilities | Scope/TTL nhỏ, hỗ trợ job ngắn | Phụ thuộc broker/issuer đáng tin; chống replay và thu hồi cần thiết kế |
| Per-tenant storage partition + IAM | Giới hạn tài sản nếu service bị chiếm | Backup/ops/indexer/DB vẫn cần phân quyền |

**Không có bảo đảm tuyệt đối** rằng một job-specific token tự cô lập data trong RAM của process worker đang chạy nhiều tenant. Nếu attacker kiểm soát toàn process, nó có thể đọc những dữ liệu process đã tải vào memory. Với mức rủi ro cao, cần thêm **process/container/runtime isolation**, khả năng giới hạn đồng thời và network/storage scope.

### Hậu quả của việc chia sẻ thông tin định danh tenant

Nếu context `currentTenant` là biến toàn cục có thể bị ghi đè giữa hai job, worker với service identity riêng vẫn có thể đọc nhầm tenant. Dùng **immutable verified job context** và phân vùng state/namespace đúng request/job, kiểm thử đồng thời.

## 13. Vòng đời service identity và credential

Một service identity **không chỉ được tạo rồi quên**. Nó cần có người sở hữu, chính sách, quyền hạn và cách thu hồi.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: approved + provisioned identity/policy
    ACTIVE --> ROTATING: credential gần hết hạn hoặc thay đổi
    ROTATING --> ACTIVE: credential mới được xác minh
    ACTIVE --> SUSPENDED: nghi ngờ lộ / khắc phục sự cố
    ACTIVE --> RETIRED: workload ngừng dùng
    SUSPENDED --> ACTIVE: phục hồi có kiểm soát
    SUSPENDED --> RETIRED: thu hồi
    RETIRED --> [*]
```

**Danh tính logic** có thể còn trong hệ thống khi credential của nó được thay. **Credential** có vòng đời riêng: phát hành → sử dụng → hết hạn/rotation → thu hồi/hủy. Không cần xóa toàn bộ service account mỗi lần rotate token.

### Những câu hỏi vận hành

- Ai được tạo/sửa identity, trust policy hoặc role binding?
- Workload chứng minh mình hợp lệ để nhận credential bằng cách nào?
- Credential sống bao lâu, được mount/truyền vào process theo cơ chế nào?
- Một credential bị lộ có thể bị thu hồi mà không ảnh hưởng unrelated workload không?
- Làm sao phát hiện secret bị dùng ở nơi hoặc môi trường không dự kiến?
- Key/cert rotation xảy ra thế nào khi nhiều instance hoạt động?
- Khi workload bị xóa, ai gỡ role, trust relationship, policy và các grant cũ?
- Có kịch bản emergency revoke và **break-glass có phê duyệt** không?

### Tránh credential tĩnh sống quá lâu

Nếu dùng long-lived API key không thể thay thế ngay, hãy:

1. Xác định rõ ứng dụng nào dùng và người sở hữu.
2. Hạn chế role, action, resource, nguồn kết nối và môi trường khi có thể.
3. Lưu qua secret manager với quyền đọc hẹp, không đưa vào source/image/log.
4. Cấp key mới, chuyển consumer theo thứ tự có kiểm soát, xác nhận rồi vô hiệu hóa key cũ.
5. Theo dõi lần sử dụng cuối và lên kế hoạch chuyển sang workload identity/federation.

Đừng “rotate” một key bằng cách phát key mới nhưng giữ key cũ hợp lệ vô thời hạn. Cũng không nên vội vô hiệu hóa credential đang dùng nếu chưa có kế hoạch chuyển tiếp và rollback an toàn; **giới hạn khoảng chồng lấp có lý do**.

## 14. Khi identity provider hoặc policy service lỗi

Một thiết kế có nhiều identity riêng thường phụ thuộc issuer, token broker, CA hoặc policy service. Hành vi khi các thành phần này lỗi là một phần của kiến trúc bảo mật.

| Lỗi | Hành vi nguy hiểm | Hành vi an toàn |
| --- | --- | --- |
| Không lấy được credential mới | Dùng hard-coded shared admin key | Dừng thao tác đặc quyền; retry với backoff theo chính sách |
| Token hết hạn | Bỏ xác minh expiry để tiếp tục | Yêu cầu credential còn hiệu lực; refresh theo cơ chế được hỗ trợ |
| mTLS handshake thất bại | Chuyển sang kết nối không xác minh | Không gửi dữ liệu nhạy cảm qua đường không được xác thực |
| Sai audience | Chấp nhận token vì cùng issuer | Từ chối token sai đối tượng |
| Policy service timeout | Cho phép mặc định để không gián đoạn | Không thực hiện hành động nhạy cảm; lỗi phù hợp |
| Cache quyền stale | Dùng `lastAllow` của request trước | Đánh giá lại hoặc từ chối theo chính sách |
| Credential bị thu hồi | Tiếp tục dùng cho đến khi phát hiện sự cố khác | Thực thi revocation/expiry theo cam kết |
| Role/policy thiếu | Tự cấp `admin` vì “chưa cấu hình” | Mặc định không cấp quyền, phát hiện misconfiguration |
| Backup identity bị lộ | Chuyển toàn bộ service sang admin credential chung | Dùng cơ chế phục hồi có quyền hẹp, audit |

**Fail secure** không bắt buộc mọi lỗi đều trả HTTP `403`: khi identity/policy dependency unavailable, `503` có thể chính xác hơn. Cốt lõi là **không cấp quyền mới ngoài ý muốn**.

### Độ khả dụng và giảm quyền

Khi central identity service lỗi, có thể cần cache chứng cứ hoặc certificate đã phát có hạn, nhưng phải định nghĩa **thời gian sống, điều kiện thu hồi và mức độ dữ liệu được phép tiếp tục phục vụ**. Không biến nhu cầu availability thành chính sách “nếu xác minh không được thì tin mọi request”.

## 15. Audit và quan sát theo đúng danh tính

Audit muốn trả lời đồng thời:

- **Workload nào** đã thực hiện một call?
- **Người dùng/job nào** là nguồn yêu cầu, nếu có?
- **Action, resource, tenant và kết quả** là gì?
- **Credential/trust policy version** hoặc thông tin xác minh nào có liên quan?
- **Điểm enforcement nào** đã quyết định quyền?
- **Correlation ID/job ID** nào nối các bước?

### Event mẫu

```yaml
# Minh họa event audit, không chứa raw credential.
event_type: sensitive-resource-access
timestamp: "2026-12-03T03:00:00Z"
caller_service_id: invoice-export-worker
environment: production
workload_instance_ref: worker-instance-opaque
initiating_actor_ref: user-A
job_ref: job-J1
action: invoice:export
resource_ref: invoice-A1
tenant_ref: tenant-A
decision: ALLOW
policy_revision: p-42
credential_subject_ref: workload-subject
correlation_id: trace-opaque
raw_token_logged: false
```

**Không** log raw bearer token, private key, Authorization header, signed URL hoặc dữ liệu hóa đơn. Credential subject/issuer có thể hữu ích cho điều tra nhưng cần cân đối riêng tư và quyền truy cập hệ thống log.

### Audit được gì khi identity riêng?

Nếu storage thấy tất cả thao tác đều từ `platform-admin-shared`, điều tra khó phân biệt lỗi của API và worker. Khi identity tách theo nhiệm vụ, audit có thêm bằng chứng về **caller workload**, hỗ trợ phát hiện lệch luồng: ví dụ `notification-service` cố đọc bucket tài liệu là sự kiện bất thường.

Tuy nhiên, audit vẫn cần **actor/job context**; thấy `export-worker` đọc A1 chưa chứng minh người dùng A đã được phép yêu cầu export.

## 16. Threat modeling: nếu một service bị chiếm thì sao?

Một buổi threat modeling không nên dừng ở “đã có service account riêng”. Cần hỏi identity bị chiếm có thể dùng để **truy cập, ký, cấp quyền, leo thang hoặc di chuyển ngang** đến những đâu.

| Kịch bản | Điểm yếu | Hậu quả tiềm tàng | Kiểm soát chính |
| --- | --- | --- | --- |
| Notification workload bị khai thác | Dùng chung admin token với worker | Đọc/sửa hóa đơn | Identity và IAM tách chức năng |
| Dev job truy cập prod DB | Credential/role dùng chung môi trường | Lộ dữ liệu production | Tách issuer/role/trust policy/env |
| Worker tin `approved=true` trong message | Không kiểm tra actor/job scope | Confused deputy đọc tenant khác | Job store có thẩm quyền + object authz |
| Kẻ tấn công giả `X-Service-Name` | Tin header do client tự khai | Mạo danh service | Xác minh workload credential/kênh |
| Token cho A được dùng ở service B | Không kiểm tra audience | Token replay/cross-service confusion | Audience binding và expiry |
| Một service được phép assume role admin | Trust policy không ràng buộc caller | Leo thang quyền | Hạn chế role assumption, audit |
| Pod đọc secret của Pod khác | Kubernetes RBAC/mount rộng | Lộ nhiều credential | SA riêng, RBAC và secret access hẹp |
| Parser process bị chiếm | Chạy cùng identity với signer | Ký grant sai mục đích | Tách identity/runtime, purpose-bound API |
| Credential lộ ở log | Observability chép token | Dùng lại quyền máy | Redaction, rotation và giám sát |
| Policy timeout | Fallback allow-all | Đọc object ngoài quyền | Fail secure và fault injection |
| Token cũ vẫn được dùng sau revoke | Lifecycle/cache không khớp | Truy cập tiếp khi không còn quyền | TTL/revocation/validation |
| Cùng UID/mount dù account khác tên | OS isolation không tồn tại | Đọc dữ liệu/credential workload khác | Filesystem namespace/UID/mount hạn chế |
| Một workload gọi admin endpoint nội bộ | Network và policy quá mở | Lateral movement | Network segmentation + caller authz |
| Shared queue gửi job của B cho worker A | Namespace/job scope không kiểm tra | Cross-tenant data access | Scoped job validation và storage IAM |
| Cron/backup đọc toàn DB | Đường quản trị rộng ngoài luồng | Blast radius lớn | Danh tính backup riêng, chỉ read cần thiết, audit |

### Ranh giới đặc quyền không chỉ có service identity

Một process có service identity riêng nhưng vẫn mount Docker socket hoặc có quyền root/hostPath rộng có thể vượt khỏi sandbox mong muốn. Tương tự, hai workload có IAM khác nhau nhưng đều được phép gọi một **signer API nhận payload tùy ý** có thể đạt cùng khả năng ký trái phép.

Review phải xem **tổng hợp quyền**: IAM, RBAC, secret mount, network reachability, database role, host privileges, service APIs và **đường ủy quyền gián tiếp**.

## 17. Kiểm thử dương và âm cho service identity

### 17.1. Định nghĩa dữ liệu thử

Tạo môi trường thử chứa:

- `billing-api/prod` — có quyền gọi policy theo action.
- `invoice-export-worker/prod` — có quyền xử lý job J1 và resource A1.
- `notification-service/prod` — chỉ gửi notification.
- `billing-api/dev` — không truy cập tài sản production.
- `unregistered-workload` — không có identity được công nhận.
- `user-A` / tenant A và `user-B` / tenant B.
- Job J1 gồm A1; job J2 gồm B1; object storage phân tách theo scope.
- Kịch bản token đúng, sai issuer, sai audience, hết hạn và bị thu hồi.

### 17.2. Ma trận test

| ID | Điều kiện | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| ID01 | Export worker với credential hợp lệ gọi đúng API | Được xác thực là export worker | Identity trace |
| ID02 | Notification dùng identity của nó gọi mail API | Thành công trong scope | API + policy |
| ID03 | Notification gọi invoice storage | Từ chối | IAM + storage access log |
| ID04 | Dev identity gọi production policy/DB | Từ chối | Trust policy và integration test |
| ID05 | Caller gửi `X-Service-Name=export-worker` không có credential | Không được xác thực | Service response |
| ID06 | Token có chữ ký hợp lệ nhưng sai audience | Từ chối | Verifier + backend |
| ID07 | Token hết hạn/chưa hợp lệ | Không có privileged access | Verifier |
| ID08 | Issuer hoặc CA ngoài trust configuration | Từ chối | TLS/token validation |
| ID09 | Export worker có identity đúng nhưng job ngoài scope | Không đọc resource | Worker + job DB + storage |
| ID10 | Job J1 chứa A1 nhưng message thay thành B1 | Không đọc B1 | Job store + artifact |
| ID11 | User A không có quyền trên B1 dù API có service credential | Không xuất B1 | Policy + E2E |
| ID12 | Policy service timeout | Không tạo ALLOW hoặc artifact trái quyền | Fault injection |
| ID13 | Workload credential rotation | Credential mới dùng được; cũ hết hiệu lực theo policy | Lifecycle test |
| ID14 | Một service bị khóa/thu hồi | Các workload không liên quan vẫn hoạt động | IAM + regression |
| ID15 | Worker credential lộ trong log giả lập | Token không xuất ra telemetry | Redaction test |
| ID16 | Role của export worker bị tăng vượt nhu cầu | Policy review/test phát hiện quyền mới | IAM policy regression |
| ID17 | Direct storage path không qua API | IAM từ chối ngoài scope | Storage policy |
| ID18 | Queue event phát lại hoặc sửa actor | Không nâng scope, idempotency đúng | Queue/job integration |
| ID19 | Hai job A/B chạy xen kẽ | Không lẫn tenant/security context | Concurrency test |
| ID20 | Mất kết nối identity issuer | Không fallback sang shared admin credential | Recovery/fault test |
| ID21 | Workload dùng key của dịch vụ khác | Bên nhận từ chối identity sai | Authn + role policy |
| ID22 | Signer nhận payload ngoài loại grant hợp lệ | Không ký trái policy | Purpose-bound signing test |

**Không chỉ kiểm tra HTTP status.** Với trường hợp DENY, cần xác minh DB, queue, signed URL, storage, artifact, secret access và audit khi liên quan: một API trả `403` nhưng đã đọc/cấp nội dung B1 vẫn vi phạm invariant.

### 17.3. Given–When–Then

```text
Given: notification-service có identity hợp lệ và không có quyền đọc hóa đơn.
When: notification-service cố đọc invoice A1 qua object storage/API.
Then: hành động bị từ chối.
And: không có bytes/URL hoặc side effect nhạy cảm được tạo.

Given: export-worker có credential hợp lệ nhưng job J1 chỉ chứa A1.
When: event yêu cầu export thêm B1 do user không có quyền.
Then: worker không đọc B1 và không sinh ZIP chứa B1.

Given: token được cấp cho policy-api nhưng dùng ở storage-api.
When: storage-api kiểm tra token.
Then: sai audience, từ chối.

Given: identity issuer không thể cấp token mới.
When: một workload chưa có credential hợp lệ yêu cầu thao tác nhạy cảm.
Then: không fallback sang credential admin dùng chung.
```

## 18. Ví dụ kiểm thử Python với spy và fake

Đoạn minh họa test đường từ identity đến job/storage. Nó không tạo credential thật, nên cần **contract/integration tests** với verifier/IAM thật ở môi trường đại diện.

```python
# Pseudocode pytest: các exception/fixture phải do dự án cung cấp.
import pytest


class StorageSpy:
    def __init__(self):
        self.reads = []

    def read_for_job(self, job_id, resource_id):
        self.reads.append((job_id, resource_id))
        return b"fake-invoice"


class DecisionStub:
    def __init__(self, decision):
        self.decision = decision

    def evaluate(self, workload, job):
        return self.decision


def test_wrong_service_cannot_execute_export(job_j1, jobs):
    storage = StorageSpy()
    wrong_workload = VerifiedWorkload(
        "notification-service", "prod", "trusted-issuer"
    )

    with pytest.raises(Forbidden):
        execute_export_job(
            wrong_workload, job_j1.id, jobs,
            DecisionStub(Decision.ALLOW), storage
        )

    assert storage.reads == []


def test_export_worker_deny_never_reads_storage(job_j1, jobs):
    storage = StorageSpy()
    worker = VerifiedWorkload(
        "invoice-export-worker", "prod", "trusted-issuer"
    )

    with pytest.raises(ForbiddenOrUnavailable):
        execute_export_job(
            worker, job_j1.id, jobs,
            DecisionStub(Decision.DENY), storage
        )

    assert storage.reads == []


def test_export_worker_unknown_never_reads_storage(job_j1, jobs):
    storage = StorageSpy()
    worker = VerifiedWorkload(
        "invoice-export-worker", "prod", "trusted-issuer"
    )

    with pytest.raises(ForbiddenOrUnavailable):
        execute_export_job(
            worker, job_j1.id, jobs,
            DecisionStub(Decision.INDETERMINATE), storage
        )

    assert storage.reads == []
```

**Giới hạn:** unit tests có thể chứng minh luồng hàm, nhưng không chứng minh attacker không thể tạo `VerifiedWorkload` giả, Kubernetes token thật được xác minh đúng hay IAM storage có quyền nhỏ nhất. Tất cả những điều đó cần kiểm thử tích hợp, cấu hình và đường thực tế.

### Contract test cho identity validator

Một contract cần bao phủ:

- Token/chứng chỉ chỉ được chấp nhận nếu xuất phát từ issuer/CA được cấu hình.
- Identity được ánh xạ đúng service, environment, namespace/project khi có ràng buộc.
- Sai audience, expiry, signature, issuer hoặc policy → **không cấp danh tính**.
- Unknown/malformed response và timeout không thành `ALLOW`.
- Token của workload A không thể dùng như workload B chỉ vì cùng tổ chức.
- Rotation/revocation và clock skew nằm trong chính sách đã định.
- Relying service không dùng header `X-Forwarded-User` hoặc `X-Service-Name` chưa xác thực làm nguồn quyền.

## 19. Migration: từ service account dùng chung sang identity riêng

Thay shared credential đột ngột có thể gây gián đoạn. Nhưng **giữ nguyên quyền admin khi tách danh tính** không mang lại bảo mật thật. Có thể triển khai theo giai đoạn:

### Bước 1 — Kiểm kê

Lập danh sách workload, người sở hữu, credential, cloud role, RBAC, database account, secret mount, resource policy, network, queue và endpoint đang dùng. Xác định **quyền hiệu lực** qua nhiều policy liên quan, không chỉ policy gắn trực tiếp.

### Bước 2 — Quan sát quyền được sử dụng

Từ audit, tracing và mô tả nghiệp vụ, ghi lại các action/resource thực sự cần. Cẩn thận: **không thấy hoạt động trong vài ngày không chứng minh quyền đó không cần** cho tác vụ hiếm; phải trao đổi với owner và thử trên kịch bản có căn cứ.

### Bước 3 — Phân nhóm theo trust boundary

Tách các chức năng có nguy cơ khác biệt: API, worker xử lý file không đáng tin, signer, policy admin, cleanup/backup, notification. Đảm bảo non-prod và prod có danh tính/quyền tách biệt.

### Bước 4 — Định nghĩa policy tối thiểu

Cho mỗi workload, ghi:

```text
service identity:
  exact workload name and environment
allowed actions:
  API endpoints / storage methods / DB operations
resource scope:
  tenant/job/bucket prefix/table/object as applicable
allowed delegation:
  what user/job context may be carried
credential lifecycle:
  issuer, audience, TTL, rotation, revocation
evidence:
  tests, logs, owner, review date
```

Một policy chỉ được viết dưới dạng “đọc storage” là chưa đủ; cần biết **object nào, method nào và có khả năng assume role khác không**.

### Bước 5 — Cấp identity mới và kiểm thử song song

Cấu hình workload federation hoặc cơ chế phát credential riêng, gắn policy mới, test dương và âm trên staging đại diện. Khi có thể, dùng chế độ quan sát/dry-run phù hợp để xác định quyền thiếu **trước khi cắt credential cũ**.

### Bước 6 — Chuyển workload có kiểm soát

Chuyển từng nhóm consumer sang identity mới. Xác minh rằng credential mới thực sự được sử dụng, không có fallback ngầm sang shared token. Theo dõi 401/403, policy deny, job failure và latency.

### Bước 7 — Thu hồi credential chung

Sau khi mọi consumer hợp lệ đã chuyển, **vô hiệu hóa và loại bỏ** shared token/role binding/secret mount cũ. Xác minh không còn đường assume role hoặc credential được sử dụng từ bản image/config cũ.

### Bước 8 — Kiểm tra quyền và rollback an toàn

Một lần chuyển quyền có thể làm hỏng job do policy thiếu thao tác chính đáng. Khi cần sửa, thêm **quyền tối thiểu có bằng chứng** cho đúng identity, không mở lại `admin-all` cho mọi service. Có kế hoạch xử lý incident và kiểm tra lại đường truy cập bất thường.

### Bước 9 — Duy trì cơ chế review

Khi thêm service, endpoint, storage provider, queue hoặc action, phải review lại matrix identity–permission. Đồng bộ hóa cấu hình trong quản lý thay đổi, kiểm thử policy và phát hiện drift.

## 20. Mẫu quyết định kiến trúc và ma trận quyền

### Ma trận thiết kế

| Identity | Chủ sở hữu | Được phép | Không được phép | Điều kiện test |
| --- | --- | --- | --- | --- |
| `billing-api/prod` | Billing team | Verify user, đọc metadata cần thiết, tạo job có guard | Đọc raw signing key, sửa IAM toàn hệ thống | Token đúng audience; policy deny object khác |
| `invoice-export-worker/prod` | Billing team | Đọc input job hợp lệ, ghi private artifact | Đọc mọi tenant tùy ý, quản lý secrets | Job scope/JWT/IAM negative tests |
| `notification-service/prod` | Messaging team | Gọi mail API trong quota | Đọc invoice storage hoặc ký URL | Storage denied |
| `policy-evaluator/prod` | Security platform | Đánh giá policy từ nguồn được duyệt | Sửa role người dùng tùy ý nếu không có quyền admin | Decision contract tests |
| `policy-admin/prod` | Security operations | Thay đổi policy theo phê duyệt | Tự đọc dữ liệu khách hàng nếu không có quyền tương ứng | SoD/admin audit |
| `key-signer/prod` | Security platform | Ký token/grant có scope | Trả raw private key hoặc ký payload tùy ý | KMS permission + signer contract |
| `cleanup-worker/prod` | Platform team | Xóa resource staging đủ điều kiện | Xóa published artifact ngoài scope | Delete scope/generation tests |
| `billing-api/dev` | Developer team | Gọi tài nguyên dev | Truy cập prod DB/storage | Cross-environment deny |

### ADR minh họa

```yaml
# Tài liệu quyết định, không phải cấu hình trực tiếp cho IAM.
decision_id: ADR-IDENTITY-003
title: distinct-workload-identities-by-privilege-boundary
status: proposed
drivers:
  - reduce-shared-credential-blast-radius
  - distinguish-api-export-worker-and-notification
  - prevent-nonprod-access-to-production
decisions:
  - allocate-distinct-service-identities-by-workload-and-environment
  - use-short-lived-workload-credentials-where-supported
  - limit-iam-actions-and-resources
  - require-end-user-or-job-object-authorization
  - no-allow-on-identity-or-policy-failure
  - separate-signing-and-policy-administration
constraints:
  - no-shared-admin-credential-fallback
  - no-client-controlled-service-identity
  - no-cross-environment-role-assumption
verification:
  - credential-issuer-and-audience-tests
  - storage-and-db-iam-negative-tests
  - queue-worker-scope-tests
  - credential-rotation-and-revocation-tests
  - audit-caller-attribution
residual_risks:
  - process-compromise-may-expose-in-memory-data
  - policy-misconfiguration
  - job-authorization-consistency
  - privileged-operator-access
owner: security-and-platform-teams
```

Một ADR không tự thay quyền thực tế. Cần review role binding, trust policy, principal claim mapping, deployment và đường truy cập sản xuất trước khi xem quyết định đã được triển khai.

## 21. Bài thực hành: tách service identity cho SaaS hóa đơn

**Bối cảnh:** Một SaaS đa tenant có `billing-api`, `export-worker`, `notification-service` và `signing-service`. Tất cả chạy trong một Kubernetes cluster, cùng sử dụng ServiceAccount `platform-shared`. Các Pod đọc được secret chứa static cloud key có quyền đọc/ghi mọi object storage và thay queue policy. Một số request đến backend sử dụng header `X-Service-Name` để tự nhận diện. Export worker xử lý message có `actorId`, `tenantId`, `invoicePath` và `approved=true`, không đọc job store. Nhóm phát triển muốn tách identity nhưng lo ảnh hưởng latency và job đang chạy.

### Nhiệm vụ

1. **Vẽ sơ đồ hiện trạng** và đánh dấu service account, secret mount, RBAC, cloud IAM, service-to-service API, queue và storage.
2. **Nêu ít nhất tám mối đe dọa**, gồm credential sharing, giả mạo header, confused deputy, lateral movement, environment mix-up, policy timeout, audit mờ và quyền signer.
3. **Đề xuất identity riêng** cho bốn workload, thêm một identity cho cleanup hoặc policy administrator nếu có nhu cầu thật.
4. **Viết ma trận quyền** với action, resource, environment, expected audience và forbidden capability của từng workload.
5. **Thiết kế luồng export** mà worker nhận `jobId`, lấy metadata có thẩm quyền, kiểm tra actor/action/resource và dùng quyền storage hẹp.
6. **Giải thích tại sao mTLS hoặc JWT đúng chữ ký chưa đủ**, và cách ngăn service A chuyển token có audience A sang B.
7. **Lập kế hoạch migration**: kiểm kê, cấp credential mới, test, chuyển từng service, vô hiệu hóa token chung và rollout có kiểm soát.
8. **Viết ít nhất 10 tests**: notification đọc storage, dev → prod, token sai audience, header giả, policy timeout, job giả, job sai tenant, identity bị thu hồi, role drift và signed grant sai scope.
9. **Phân tích hai rủi ro còn lại** dù identity đã tách: process bị chiếm khi đang giữ dữ liệu trong RAM và policy/application authorization sai.
10. **Viết ADR ngắn** ghi owner, trust anchor, role boundaries, lịch rotation và điều kiện rollback an toàn.

### Gợi ý lời giải

- Tạo service identity theo workload/môi trường; tách signer và chức năng quản trị khỏi API và worker.
- Dùng workload issuer/federation hoặc credential ngắn hạn khi hỗ trợ, tránh static cloud key chung cho mọi Pod.
- Không tin `X-Service-Name` hoặc `approved=true` do nguồn không đáng tin gửi; xác minh credential và job context.
- Workload authentication xác nhận **đúng service**; authorization vẫn xác định **đúng action/resource/actor**.
- Worker chỉ xử lý record có nguồn và scope hợp lệ; storage IAM không cho đọc tùy ý tài sản tenant khác.
- Kiểm thử IAM trên hạ tầng đại diện và xem **bytes, URL, job artifact, queue, DB** cùng kết quả từ chối.
- Nếu rollout phát hiện quyền thiếu, bổ sung **quyền nhỏ nhất đã được duyệt**, không khôi phục shared credential admin như giải pháp lâu dài.

## 22. Những hiểu lầm thường gặp

**“Mỗi microservice có một cái tên riêng là đã có service identity riêng.”** Không đủ. Cần cơ chế xác thực danh tính, issuer/trust policy, credential vòng đời và quyền thật được phân tách.

**“Service ở private network nên không cần xác thực.”** Sai. Vị trí mạng không tự xác minh workload hoặc ngăn lateral movement.

**“mTLS thành công nghĩa là caller được phép mọi action.”** Sai. mTLS có thể xác thực service, còn authorization phải kiểm tra endpoint, resource, tenant và ngữ cảnh.

**“Kubernetes ServiceAccount đồng nghĩa cloud IAM role.”** Không mặc nhiên. Việc liên kết federation/role là cấu hình riêng tùy nền tảng.

**“Một key chung nhưng đã nằm trong secret manager là đủ.”** Secret manager bảo vệ một phần vòng đời lưu/chuyển; không loại bỏ việc quá nhiều workload có **cùng quyền**.

**“Identity tách riêng sẽ tự sửa lỗ hổng đọc chéo tenant.”** Không đủ. Vẫn phải có object-level authorization, storage scope và testing.

**“Token càng ngắn hạn thì có thể bỏ revocation/incident response.”** Không. TTL ngắn giảm cửa sổ rủi ro nhưng không xóa hậu quả của credential đang còn hiệu lực hoặc dữ liệu đã bị lấy.

**“Một identity mỗi pod luôn bảo mật nhất.”** Không nhất thiết. Nếu tất cả Pod cùng nhiệm vụ, mỗi Pod có thêm long-lived key sẽ tăng độ phức tạp mà không giảm quyền; cân nhắc logical identity và token ngắn hạn theo instance.

**“Đổi tên shared role thành nhiều role giống nhau là xong.”** Sai nếu tất cả đều được phép assume admin và đọc cùng tài nguyên.

**“Không thấy IAM deny trong test có nghĩa policy đã đúng.”** Chưa đủ. Có thể test dùng object không tồn tại hoặc không đi đường thực. Cần kiểm tra quyền trên resource có thật trong môi trường thử và so sánh side effects.

## 23. Checklist service identity riêng biệt trước triển khai

- [ ] Đã liệt kê mọi workload, batch job, worker, API, signer, policy administrator, backup và cleanup service.
- [ ] Phân biệt service/workload identity với human identity, credential, role và delegated user/job authority.
- [ ] Có danh tính riêng cho các workload khác **nhiệm vụ, đặc quyền hoặc trust boundary**; không dùng chung admin token vì tiện.
- [ ] Tách identity, credential và quyền giữa production, development và môi trường thử thích hợp.
- [ ] Mỗi identity có owner, purpose, issuer/trust anchor, audience, thời hạn và quy trình rotation/revocation.
- [ ] Credential được phát qua nguồn đáng tin; không nhận service identity từ header/body tự khai.
- [ ] Xác minh issuer, subject, signature/chain, audience, expiry và binding theo cơ chế của nền tảng.
- [ ] Không chuyển tiếp bearer token sang dịch vụ có audience khác hoặc lưu token trong log, URL, image.
- [ ] IAM/RBAC/resource policy/DB role/network và secret mount được kiểm tra theo **quyền hiệu lực**.
- [ ] Không có đường privilege escalation qua role assumption, admin API hoặc signer nhận payload tùy ý.
- [ ] Nhận diện service không thay object-level authorization của user/job/action/resource/tenant.
- [ ] Queue/worker dựa vào job/capability có thẩm quyền; không tin `approved=true`, arbitrary path hoặc scope do client khai.
- [ ] Workload có quyền đọc/ghi storage đúng nguồn/đích cần thiết; không vì có service account mà được đọc toàn bucket.
- [ ] Service bị lộ có thể bị thu hồi độc lập mà không bắt buộc tắt mọi workload khác.
- [ ] Khi token/issuer/policy lỗi, không có shared admin fallback, bypass signature verification hoặc allow-all mặc định.
- [ ] Credential rotation/revocation, job chạy trễ, cache, retry và failover có semantics và kiểm thử.
- [ ] Audit phân biệt caller workload, actor/job khởi tạo, action, resource, policy version và kết quả, không log raw secret.
- [ ] Có test âm cho cross-service, cross-environment, sai issuer/audience, giả mạo, cross-tenant và policy timeout.
- [ ] Có unit, contract, integration và E2E tests cho quyền máy thực, DB, queue, storage và signed URL khi liên quan.
- [ ] Đã phân tích shared UID, volume, process memory, host privilege và network path; biết giới hạn của identity riêng.
- [ ] Migration shared credential có kế hoạch theo workload, kiểm chứng quyền thật và thu hồi credential cũ.
- [ ] Mỗi thay đổi service, policy, cluster, identity provider, storage hoặc delegated workflow có trigger review lại.

## Kết luận

**Service identity riêng biệt** là một nguyên tắc trọng tâm của **identity design** trong kiến trúc an toàn: mỗi workload có danh tính có thể xác minh, giới hạn quyền theo nhiệm vụ, môi trường và tài nguyên, và có thể bị thu hồi độc lập khi cần. Nhờ vậy, một lỗi hoặc credential bị lộ ở thành phần ít nhạy cảm không mặc nhiên cấp quyền của signer, policy administrator hoặc worker xử lý dữ liệu khách hàng. Tuy nhiên, **xác thực service không thay thế phân quyền đối tượng hay danh tính người dùng**; các luồng API, queue, worker và storage vẫn phải kiểm tra actor, action, resource và context. Kết hợp định danh riêng với **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, minimized sharing và defense in depth** giúp giảm bề mặt tấn công, giới hạn blast radius và tạo bằng chứng rõ cho review kiến trúc trước triển khai.
