# Giới hạn lateral movement

Một hệ thống thương mại điện tử có ba dịch vụ: giao diện web, xử lý đơn hàng và thanh toán. Một lỗi trong dịch vụ giao diện cho phép kẻ tấn công điều khiển tiến trình chạy ứng dụng. Nếu tất cả dịch vụ nằm trong cùng mạng phẳng, dùng chung tài khoản hạ tầng và có thể đọc secret của nhau, quyền kiểm soát một tiến trình có thể trở thành quyền truy cập cơ sở dữ liệu đơn hàng, dịch vụ thanh toán và hệ thống backup.

**Lateral movement (di chuyển ngang)** là quá trình đối tượng tấn công, sau khi có được một điểm đứng trong môi trường, mở rộng phạm vi truy cập sang **danh tính, máy, workload, dịch vụ, mạng hoặc tài nguyên khác**. Di chuyển ngang có thể kết hợp với **leo thang đặc quyền**, chiếm credential, lạm dụng quan hệ tin cậy hoặc sử dụng các giao thức quản trị hợp lệ sai mục đích.

Trong chương **Compartmentalization (phân khoang/cô lập vùng)**, **giới hạn lateral movement** nghĩa là chia hệ thống thành các vùng với **ranh giới tin cậy và quyền truy cập tối thiểu**, để khi một vùng bị xâm nhập, đối tượng tấn công không tự động đi tiếp sang các vùng khác. Đây là một quyết định kiến trúc quan trọng của *Secure Design Principles*, phối hợp với **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống**.

Mục tiêu không phải tin rằng “bên trong mạng là an toàn”, cũng không phải tạo nhiều subnet vì sơ đồ trông chuyên nghiệp. Mục tiêu là có thể trả lời và kiểm chứng:

> Nếu **workload A bị chiếm quyền hoàn toàn trong phạm vi của nó**, đối tượng tấn công có thể tiếp cận những tài sản nào, bằng đường mạng nào, dưới danh tính nào và với quyền gì?

## 1. Lateral movement khác gì initial access và privilege escalation?

Có ba khái niệm thường đi cùng nhau nhưng không đồng nhất:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Initial access** (xâm nhập ban đầu) | Đối tượng tấn công vào môi trường bằng cách nào? | Lợi dụng lỗ hổng ứng dụng web hoặc credential bị lộ |
| **Lateral movement** (di chuyển ngang) | Từ vị trí đã có, họ tiếp cận hệ thống hoặc danh tính khác như thế nào? | Từ web container gọi API nội bộ, kết nối một host khác hoặc dùng service credential bị lộ |
| **Privilege escalation** (leo thang đặc quyền) | Làm sao có quyền lớn hơn quyền ban đầu? | Từ tài khoản dịch vụ chỉ đọc sang vai trò quản trị hoặc quyền điều khiển cluster |

Một đường tấn công có thể chứa cả ba:

```text
Lỗi upload tại web app
    ↓
Chiếm quyền tiến trình web
    ↓
Lấy được secret dùng chung
    ↓
Gọi API nội bộ của dịch vụ thanh toán
    ↓
Lạm dụng quyền của service account để thay đổi giao dịch
```

Không phải bước di chuyển ngang nào cũng cần khai thác lỗ hổng mới. Nếu một dịch vụ nội bộ tin mọi request đến từ subnet chung, kẻ tấn công chỉ cần **khả năng kết nối** đã kế thừa từ điểm xâm nhập. Nếu các workload dùng chung credential, đối tượng tấn công còn có thể đi tiếp bằng danh tính hợp lệ.

### Blast radius: bán kính tác động sau xâm nhập

**Blast radius** là phạm vi tài nguyên và tác động có thể bị ảnh hưởng khi một thành phần mất an toàn.

- **Blast radius rộng:** một secret hoặc role cho phép đọc mọi tenant, truy cập mọi database và sửa toàn bộ cấu hình triển khai.
- **Blast radius hẹp hơn:** một workload chỉ có quyền đọc những hàng cần thiết trong database riêng, không thể kết nối dịch vụ khác ngoài API cho phép và không thể lấy secret của workload khác.

Không có thiết kế nào bảo đảm một workload bị xâm nhập sẽ không gây thiệt hại. Mục tiêu là **giới hạn quyền tiếp cận, giảm khả năng lan truyền và duy trì các lớp bảo vệ độc lập**.

## 2. Compartmentalization là gì?

**Compartmentalization** phân chia hệ thống thành những vùng có trách nhiệm, dữ liệu, danh tính và quyền truy cập được xác định. Mỗi vùng có **hợp đồng giao tiếp** rõ với vùng khác, không kế thừa mặc nhiên toàn bộ quyền của vùng bên cạnh.

Một “compartment” có thể là:

- Môi trường production tách khỏi staging/development.
- Tenant, đơn vị kinh doanh hoặc nhóm dữ liệu với chính sách truy cập riêng.
- Dịch vụ thanh toán tách khỏi frontend và hệ thống báo cáo.
- Namespace/cluster/network segment cho workload có mức tin cậy khác nhau.
- Tài khoản cloud, dự án cloud hoặc subscription với policy IAM riêng.
- Host, container, process hoặc sandbox dành cho mã không đáng tin.
- Vault/key space, bucket, queue hoặc database với quyền truy cập chuyên biệt.
- Control plane vận hành tách khỏi data plane ứng dụng.

**Vùng không được định nghĩa chỉ bằng vị trí vật lý hoặc subnet.** Hai service ở hai mạng khác nhau nhưng dùng cùng khóa quản trị toàn quyền vẫn có một đường vượt ranh giới. Ngược lại, hai workload cùng cluster có thể được phân tách hợp lý khi danh tính, network policy, quyền dữ liệu và quyền control plane được giới hạn đúng.

### Các chiều của một ranh giới hiệu quả

| Chiều | Cần kiểm soát gì? | Vì sao một lớp đơn lẻ chưa đủ? |
| --- | --- | --- |
| **Network** | Ai kết nối được tới host/port/service nào? | Kết nối hợp lệ không chứng minh quyền nghiệp vụ |
| **Identity** | Workload/người dùng nào đang gọi? | Danh tính xác thực chưa cấp quyền với mọi tài nguyên |
| **Authorization** | Được làm hành động nào trên object nào? | Policy ở API có thể bị bỏ qua qua job hoặc DB trực tiếp |
| **Credentials** | Secret/token nào được phép sử dụng? | Secret dùng chung có thể mở nhiều vùng cùng lúc |
| **Compute isolation** | Process/container có thể làm gì với host và workload khác? | Mạng tách biệt không ngăn lạm dụng runtime đặc quyền |
| **Data isolation** | Đọc/ghi/xóa bản ghi, bucket, backup và khóa nào? | Service bị chiếm có thể dùng credential DB rộng |
| **Control plane** | Ai sửa policy, deployment và cấp danh tính? | Quyền điều khiển cluster có thể vô hiệu hóa nhiều lớp khác |
| **Observability** | Có phát hiện được hành vi vượt vùng không? | Thiếu tín hiệu khiến lỗi policy tồn tại lâu mà không thấy |

Một kiến trúc tốt chọn **mức cô lập tương xứng rủi ro**, không mặc định rằng mỗi microservice phải có máy chủ hoặc tài khoản cloud riêng.

## 3. Ví dụ: một mạng phẳng làm phạm vi tấn công lan rộng

Xét hệ thống đặt hàng:

- `web-frontend` phục vụ người dùng và chỉ cần gọi `orders-api`.
- `orders-api` đọc/ghi đơn hàng và gửi yêu cầu thanh toán.
- `payments-service` xử lý giao dịch với đối tác thanh toán.
- `reporting-worker` chạy định kỳ và chỉ cần dữ liệu báo cáo giới hạn.
- Database, object storage và secret manager là những tài sản riêng.

### Trước khi phân khoang

```mermaid
flowchart TD
    Internet --> W[Web frontend]
    W --> O[Orders API]
    W -. Có thể kết nối trực tiếp .-> P[Payments service]
    W -. Có thể kết nối .-> D[(Shared database)]
    W -. Credential dùng chung .-> S[Secret store]
    O --> P
    P --> D
    R[Reporting worker] --> D
    S --> P
    S --> R
```

Những đường nét đứt biểu diễn **khả năng không cần cho nhiệm vụ**. Một lỗi ở web có thể mở đường tới service thanh toán, database hoặc secret vì mạng và danh tính quá rộng.

### Sau khi phân khoang theo trách nhiệm

```mermaid
flowchart LR
    U[Người dùng] --> E[Edge]
    E --> W[Web frontend]
    W -->|API được phép| O[Orders API]
    O -->|Lệnh thanh toán đã kiểm tra| P[Payments service]
    O -->|Role đơn hàng| OD[(Orders DB)]
    P -->|Role thanh toán| PD[(Payments DB)]
    P -->|Credential phạm vi thanh toán| X[Đối tác]
    R[Reporting worker] -->|View/báo cáo được phép| RD[(Reporting data)]
    O -. X .-> PD
    W -. X .-> PD
    W -. X .-> X
```

Sơ đồ thứ hai là **mục tiêu logic**: frontend không được kết nối trực tiếp tới database thanh toán hoặc đối tác thanh toán. Orders API chỉ được gửi yêu cầu nghiệp vụ tới payments service; payments service **vẫn phải xác thực caller và kiểm tra nội dung giao dịch**. Những ký hiệu X biểu diễn đường không mong muốn bị chặn bởi các biện pháp thực thi thật, không phải chỉ bằng hình vẽ.

Để bảo đảm điều đó, cần phối hợp policy mạng, IAM, quyền database, xác thực service-to-service, policy nghiệp vụ và kiểm soát cấu hình.

## 4. Bắt đầu từ mô hình đe dọa, không phải từ số subnet

Một bài toán phân khoang nên bắt đầu từ **tài sản và hệ quả**, rồi mới chọn ranh giới kỹ thuật.

### Bước 1 — Định danh tài sản nhạy cảm

Liệt kê những tài sản nếu mất quyền kiểm soát sẽ tạo hậu quả lớn:

- Tiền và khả năng phát lệnh chuyển/hoàn tiền.
- Hồ sơ khách hàng và dữ liệu cá nhân.
- Secret, API key, private key, KMS key và token.
- Quyền quản trị IAM, container orchestration, CI/CD.
- Database chính, backup, log kiểm toán và dữ liệu xuất.
- Hệ thống xác thực, cấp quyền hoặc quản lý danh tính.

### Bước 2 — Xác định điểm xâm nhập giả định

Không chỉ xem Internet. Điểm đứng ban đầu có thể là:

- Web/API public bị lỗi.
- Laptop nhân viên hoặc tài khoản phát triển bị chiếm.
- Workload chạy plugin hoặc xử lý file từ bên ngoài.
- Pipeline build, dependency hoặc artefact triển khai bị can thiệp.
- Credential của nhà cung cấp/đối tác bị lộ.
- Worker đọc message từ nguồn không đủ tin cậy.

### Bước 3 — Vẽ đường đi từ điểm đứng đến tài sản

Mỗi cạnh trong sơ đồ tấn công nên ghi:

```text
Nguồn -> Đích:
  - Có thể kết nối qua mạng không?
  - Danh tính/credential được dùng là gì?
  - Hành động và tài nguyên nào được phép?
  - Có thể lấy hoặc tự cấp credential mạnh hơn không?
  - Có đường quản trị, queue, storage hoặc secret nào đi vòng không?
```

### Bước 4 — Chọn ranh giới cần kiểm soát

Thay vì câu chung chung “chặn east-west traffic”, hãy viết chính sách theo nhiệm vụ:

> `web-frontend` chỉ được gọi `orders-api` trên cổng ứng dụng cần thiết; nó không có quyền kết nối database thanh toán, không có credential đọc secret thanh toán và không được tạo job hoàn tiền.

### Bước 5 — Xác định bằng chứng trước triển khai

Một quyết định tốt có **đường hợp lệ phải hoạt động** và **đường không hợp lệ phải bị chặn**. Ví dụ:

- Frontend gọi orders API thành công.
- Frontend thử gọi database hoặc payments API trực tiếp bị từ chối.
- Nếu orders service bị chiếm, chỉ có thể yêu cầu payments service qua một API có object-level authorization, hạn mức và kiểm soát trạng thái.
- Reporting worker không thể đọc/sửa các bảng thanh toán không cần thiết.
- Tài khoản triển khai frontend không thể thay đổi quyền IAM của payments service.

## 5. Microsegmentation và kiểm soát lưu lượng east-west

**East-west traffic** là lưu lượng giữa các workload hoặc thành phần trong hệ thống, trái với lưu lượng từ ngoài đi vào qua edge. Nếu mọi workload có thể liên lạc với nhau, một điểm bị chiếm có thể khảo sát hoặc gọi dịch vụ nội bộ ngoài nhiệm vụ.

**Microsegmentation** giới hạn kết nối theo nguồn, đích, cổng, giao thức, identity hoặc thuộc tính workload. Nó có thể được triển khai bằng firewall, security group, cloud network policy, service mesh và chính sách mạng của nền tảng container.

### Một ma trận cho phép tối thiểu

| Nguồn | Đích | Kết nối cần thiết | Mặc định với đường khác |
| --- | --- | --- | --- |
| Public edge | Frontend | HTTPS | DENY |
| Frontend | Orders API | Cổng API đã định nghĩa | DENY |
| Orders API | Orders DB | Cổng DB và identity đúng | DENY |
| Orders API | Payments API | Endpoint nghiệp vụ cần thiết | DENY |
| Payments API | Payments DB | Cổng DB và identity riêng | DENY |
| Payments API | Đối tác thanh toán | Đích/port được kiểm soát | DENY |
| Reporting worker | Reporting data | Chỉ nguồn báo cáo cần thiết | DENY |
| Mọi workload thường | Control plane/secret của workload khác | Không cần | DENY |

Đây là ví dụ, không phải danh sách port có thể áp dụng nguyên xi. Cần tính đến DNS, monitoring, cấp token, thời gian, service discovery và những dependency thực tế; nhưng **mỗi ngoại lệ phải có lý do, chủ sở hữu và scope**.

### Network policy không thay thế phân quyền

Một service bị chiếm có thể gọi mọi API mà mạng cho phép. Vì vậy **xác thực danh tính workload và authorization theo action/resource** vẫn cần tại service đích. mTLS giúp xác thực peer và bảo vệ kênh; nó không tự trả lời liệu một service có quyền hoàn tiền cho đơn hàng cụ thể hay không.

Network segmentation giảm **khả năng tiếp cận**, còn service authorization giảm **khả năng thực hiện hành động** khi đường kết nối hợp lệ.

## 6. Ví dụ Kubernetes: mặc định từ chối ingress và egress

Kubernetes `NetworkPolicy` giúp giới hạn kết nối L3/L4 giữa Pod và các đích mạng. Cơ chế này chỉ thực thi nếu **network plugin/CNI hỗ trợ**; tạo object NetworkPolicy trong cluster không có enforcement tương ứng có thể không tạo tác dụng.

Ví dụ sau giả định các Pod được đặt trong namespace `checkout`.

### 6.1. Default deny theo namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: checkout
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Chính sách này chọn tất cả Pod trong namespace và đưa chúng vào trạng thái cô lập ingress/egress theo mô hình Kubernetes NetworkPolicy. **Các policy cho phép khác có thể cộng dồn**; mặc định từ chối này không ghi đè một rule allow đang hiệu lực.

Lưu ý: nếu áp dụng ngay trên production mà chưa xác định những đường cần thiết, ứng dụng có thể mất DNS, gọi API, kết nối telemetry hoặc database. Nên lập ma trận giao tiếp, chạy trong môi trường thử nghiệm và triển khai có kiểm soát.

### 6.2. Chỉ cho frontend gọi orders API

Cho phép traffic vào `orders-api` từ Pod có label `app: checkout-frontend` trong cùng namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-frontend
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: checkout-frontend
      ports:
        - protocol: TCP
          port: 8080
```

Vì namespace cũng áp dụng default-deny egress, frontend cần một rule egress tương ứng:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-allow-orders-egress
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: checkout-frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

**Những điểm dễ sai:**

1. `podSelector` trong rule trên chọn Pod **cùng namespace**. Khi kết nối qua namespace khác, phải thiết kế `namespaceSelector` và `podSelector` phù hợp với nhãn đáng tin, tránh chọn quá rộng.
2. Policy là **additive**: nhiều policy có thể hợp nhất các quyền kết nối. Cần đọc **policy hiệu lực**, không chỉ file vừa thêm.
3. Một kết nối giữa hai Pod bị cô lập có thể cần cả **egress ở nguồn** và **ingress ở đích** được cho phép.
4. DNS, health check, telemetry, time sync, kết nối tới API/metadata theo kiến trúc cần chính sách rõ; không mở toàn bộ egress chỉ để khắc phục lỗi DNS.
5. NetworkPolicy cơ bản không kiểm tra HTTP path, danh tính ứng dụng, query SQL hoặc quyền tenant. Host networking, traffic tới node và đặc điểm mạng của nền tảng cần được đánh giá theo CNI/hạ tầng thực tế.
6. Label là dữ liệu phục vụ chọn workload; phải kiểm soát **ai được tạo/sửa Pod và label**. Nếu actor có thể tự đổi label hoặc deploy Pod mang identity của service khác, ranh giới logic có thể mất hiệu lực.

Các manifest là ví dụ minh họa, **không phải cấu hình đầy đủ để triển khai ngay**. Trước production cần xác minh tính tương thích của CNI, cổng thực tế, policy namespace khác, đường ingress qua service mesh, DNS và các ngoại lệ được phê duyệt.

## 7. Danh tính workload: chặn di chuyển ngang bằng credential

Giới hạn mạng mà vẫn dùng một secret chung cho nhiều service sẽ tạo đường vượt ranh giới qua danh tính. Kẻ tấn công chiếm frontend có thể lấy token rồi gọi dịch vụ khác từ một host được phép, hoặc dùng credential để truy cập API điều khiển cloud.

### Thiết kế danh tính theo nhiệm vụ

- Mỗi service quan trọng có **workload identity** riêng thay vì chia sẻ một tài khoản `backend-admin`.
- Token có `audience`, scope và thời hạn phù hợp; service đích xác minh token đúng nguồn và ngữ cảnh.
- Credential cấp cho worker chỉ đủ quyền gọi dependency cần thiết.
- Quyền service-to-service được định nghĩa theo **caller + action + resource**, không dựa vào vị trí mạng.
- Secret được cấp cho **đúng workload**, tránh mount mọi secret chung vào mọi Pod.
- Quyền được thu hồi khi service ngừng dùng, chuyển môi trường hoặc thay nhiệm vụ.

Ví dụ bảng danh tính:

| Workload | Quyền nên có | Không cần có |
| --- | --- | --- |
| `web-frontend` | Gọi API đơn hàng phục vụ giao diện | Đọc secret thanh toán, sửa IAM, truy cập DB trực tiếp |
| `orders-api` | Đọc/ghi đơn hàng đúng phạm vi, tạo yêu cầu thanh toán hợp lệ | Tự sửa role admin, đọc toàn bộ tài khoản đối tác |
| `payments-service` | Truy cập giao dịch cần thiết, gọi API thanh toán đã định | Đọc dữ liệu marketing hoặc xóa backup toàn tổ chức |
| `reporting-worker` | Đọc dữ liệu báo cáo được phép, ghi đúng bucket/prefix | Sửa giao dịch, thay đổi policy, tạo token admin |
| `deploy-checkout` | Cập nhật tài nguyên triển khai checkout | Sửa IAM của payments, truy cập secret production của hệ khác |

**Mất một credential không nên đồng nghĩa mất quyền trên mọi kho dữ liệu.** Cần đánh giá khả năng AssumeRole, ủy quyền chéo tài khoản, quyền tạo token và quyền chỉnh policy vì đó là các đường nâng quyền gián tiếp.

### Workload identity và mTLS không tự đủ

mTLS có thể xác minh certificate/danh tính của peer và mã hóa kênh; quyền gọi API vẫn phải giới hạn theo nghiệp vụ. Ví dụ `orders-api` được phép gọi `payments-service` không có nghĩa được gọi `refund.execute` cho bất kỳ đơn hàng nào. Service thanh toán cần kiểm tra tenant, trạng thái, hạn mức, approval và idempotency.

## 8. Service authorization: ngăn “internal = trusted”

Một anti-pattern:

```ts
// SAI: header do người gọi gửi hoặc môi trường mạng
// không chứng minh quyền truy cập nghiệp vụ.
app.post("/internal/refunds/execute", async (req, res) => {
  if (req.headers["x-internal"] === "true") {
    await executeRefund(req.body.paymentId);
    return res.sendStatus(204);
  }
  return res.sendStatus(403);
});
```

Khi request có thể đến từ một workload đã bị chiếm, cờ `x-internal` không phải bằng chứng đủ. Cần xác minh danh tính service và quyền trên giao dịch.

```ts
// Pseudocode: mTLS/JWT/policy/transaction phải được triển khai thật.
async function executeApprovedRefund(req, res) {
  const caller = await requireVerifiedWorkload(req);
  if (!caller) return res.sendStatus(401);

  const refundId = parseRefundId(req.params.refundId);
  if (!refundId) return res.sendStatus(400);

  const refund = await refunds.readTrusted(refundId);
  if (!refund) return res.sendStatus(404);

  const decision = await policy.evaluate({
    principal: caller,
    action: "refund.execute_approved",
    resource: refund,
    context: {
      tenantId: refund.tenantId,
      status: refund.status,
      approvedVersion: refund.approvedVersion
    }
  });
  if (decision !== "ALLOW") return res.sendStatus(403);

  // Service nghiệp vụ kiểm tra trạng thái/approval một lần nữa
  // trong cơ chế cập nhật/claim nguyên tử phù hợp.
  const result = await refundService.executeOnce(refund, caller);
  return res.status(200).json({ operationId: result.operationId });
}
```

Để thật sự giới hạn lateral movement, các điều kiện cần được bảo vệ ở **đúng điểm ra quyết định** và phù hợp với các đường gọi trực tiếp, queue, batch và admin tool. Nếu một worker có thể ghi trạng thái `APPROVED` thẳng vào DB bằng quyền rộng, service API kiểm tra đúng vẫn có thể bị bỏ qua.

## 9. Phân khoang dữ liệu và giới hạn “đường đi đến dữ liệu”

Một lỗ hổng ở service sẽ ít gây tác động hơn khi service không thể dùng credential DB để truy cập những bảng, tenant hoặc object ngoài nhiệm vụ.

### Mô hình dữ liệu và quyền

| Mức phân tách | Ý nghĩa | Phạm vi bảo vệ |
| --- | --- | --- |
| Role DB theo service | Mỗi workload chỉ có `SELECT`/`INSERT`/`UPDATE` cần thiết | Giảm tác hại khi một service bị chiếm |
| Schema/table/view | Tách nhóm dữ liệu và bề mặt truy vấn | Không tự cô lập tenant nếu query/role quá rộng |
| Row-Level Security (RLS) | Hạn chế hàng theo tenant/thuộc tính khi được cấu hình đúng | Bảo vệ bổ sung, phụ thuộc role/context và các đường bypass |
| Database riêng | Tách kết nối, role, backup/replication theo phạm vi | Cần quản lý quyền quản trị và tích hợp giữa DB |
| Cloud account/project riêng | Phân chia IAM/resource boundary | Cần bảo vệ quyền chéo account, control plane và logging |
| Key space/KMS key riêng | Giới hạn tài sản có thể giải mã khi một quyền bị lộ | Phụ thuộc policy dùng khóa và vòng đời secret |

### Ví dụ quyền database cho service báo cáo

```sql
-- Ví dụ PostgreSQL định hướng: tùy schema và quyền thực tế.
CREATE ROLE reporting_reader LOGIN;
GRANT CONNECT ON DATABASE shop TO reporting_reader;
GRANT USAGE ON SCHEMA reporting TO reporting_reader;
GRANT SELECT ON TABLE reporting.daily_summary TO reporting_reader;

-- Không cấp quyền sửa giao dịch hoặc đọc bảng secret thanh toán.
-- Quản lý credential/role bằng hệ thống đáng tin trong production.
```

Grant `SELECT` trên bảng báo cáo vẫn cho phép đọc **toàn bộ những hàng/cột của bảng đó** nếu không có giới hạn khác. Nếu một báo cáo chứa dữ liệu nhiều tenant, cần dùng view, query scope, RLS, role per-tenant hoặc mô hình phân vùng đáp ứng chính sách. Không tuyên bố “DB đã có role riêng” là đủ nếu role vẫn có khả năng đọc mọi tenant.

### Object storage và bản sao dữ liệu

Phân khoang không dừng tại DB chính:

- Bucket/prefix chứa file xuất phải giới hạn owner/tenant và action.
- Worker không có lý do cần `DeleteObject` trên toàn bộ bucket nếu chỉ ghi file mới.
- Link tải, CDN, cache và bản sao không được biến dữ liệu riêng thành public.
- Backup, snapshot và log có thể chứa dữ liệu nhạy cảm; quyền truy cập vào chúng phải được tách và quản lý.
- Secret dùng để mã hóa hoặc truy cập bản sao cần được giới hạn theo vùng và vòng đời.

Một hệ thống có DB được phân tách tốt nhưng một bucket chứa toàn bộ CSV của khách hàng được mở rộng quyền vẫn có **đường di chuyển ngang đến dữ liệu**.

## 10. Cô lập compute và secret của workload

NetworkPolicy không ngăn một tiến trình đã có quyền trên host đọc file secret hoặc can thiệp container khác. Cần kết hợp phân khoang ở hệ điều hành và runtime.

Những ràng buộc cần cân nhắc:

- Chạy tiến trình bằng danh tính không có đặc quyền root khi phù hợp.
- Không mount host filesystem, socket điều khiển container hoặc các thiết bị đặc quyền nếu ứng dụng không cần.
- Không cấp quyền `privileged`, capability hoặc quyền truy cập host network tùy tiện.
- Dùng policy runtime/sandbox và filesystem chỉ đọc khi ứng dụng hỗ trợ.
- Tách process xử lý dữ liệu không đáng tin (upload/parser/plugin) khỏi service có secret và quyền cao.
- Dùng secret manager để cấp đúng credential cần thiết, tránh đưa toàn bộ secret vào image hoặc biến môi trường được chia sẻ rộng.
- Giới hạn việc truy cập API metadata/credential của cloud theo khả năng nền tảng.

**Ví dụ:** dịch vụ xử lý ảnh nhận file từ Internet có nguy cơ lỗi parser. Nó chỉ cần đọc file upload và ghi thumbnail vào vùng lưu trữ đã định; không cần secret thanh toán hay quyền sửa policy. Chạy parser ở một compartment với network egress bị giới hạn giúp giảm khả năng chuyển từ lỗi xử lý file sang truy cập những tài sản khác.

### Đừng để quyền điều khiển workload phá vỡ phân khoang

Nếu tài khoản đã chiếm có thể tạo Pod mới, chọn service account mạnh hơn, mount secret khác hoặc sửa NetworkPolicy, sự phân tách ở cấp Pod không còn chắc chắn. Vì vậy cần bảo vệ:

- Quyền RBAC tạo/sửa deployment, Pod, secret và service account.
- Quyền thay label, namespace hoặc chính sách mạng.
- Quyền xem token/credential và quyền thực thi lệnh trong Pod khác.
- Quyền thay image, admission policy hoặc cấu hình node.
- Tài khoản triển khai và pipeline có thể tác động tới production.

Các quyền này thuộc **control plane** và có thể quan trọng hơn nhiều so với một rule TCP thông thường.

## 11. Control plane là một đường lateral movement đặc biệt

Control plane có khả năng thay đổi những biện pháp dùng để bảo vệ data plane. Ví dụ tài khoản CI có thể sửa role của payments service hoặc tạo workload chạy bằng identity có quyền thanh toán. Dù CI không thể kết nối trực tiếp tới DB thanh toán, nó vẫn có **đường gián tiếp** đến tài sản.

### Một số đường gián tiếp cần mô hình hóa

| Quyền đầu vào | Đường vượt ranh giới có thể hình thành | Biện pháp cần xem xét |
| --- | --- | --- |
| Sửa deployment production | Gắn secret, đổi image hoặc thay service account | RBAC/IAM giới hạn, bảo vệ cấu hình workload |
| Sửa policy IAM | Tự cấp quyền đọc dữ liệu/secret | Phân tách trách nhiệm, phê duyệt độc lập, audit |
| Tạo token/credential | Đóng giả service hoặc principal khác | Giới hạn quyền cấp token, scope/audience, thu hồi |
| Sửa pipeline build | Chèn mã vào service đặc quyền | Review thay đổi, bảo vệ pipeline và credential |
| Sửa network policy | Mở đường east-west bị chặn | Quyền thay policy riêng, kiểm tra thay đổi |
| Đọc secret của service khác | Dùng credential để truy cập vùng khác | Secret scoping, IAM, cấp đúng workload |
| Sửa nội dung queue hoặc job | Kích hoạt worker đặc quyền sai nhiệm vụ | Broker ACL, job store đáng tin, authorization tại worker |
| Quản trị backup/snapshot | Trích xuất dữ liệu bỏ qua API | Quyền backup riêng, mã hóa và kiểm toán |

**Không có điều kiện “không thể kết nối” nào đủ để chứng minh cô lập nếu actor vẫn có thể tự sửa chính sách kết nối hoặc cấp danh tính mới.** Review kiến trúc phải xét cả quyền thay đổi hệ thống bảo vệ.

## 12. Biên môi trường: production không phải phần mở rộng của development

Một lỗi thiết kế thường gặp là dùng cùng tài khoản cloud, cùng secret hoặc quan hệ tin cậy rộng cho development, staging và production.

Giả sử một pipeline chạy test có quyền đọc production secrets vì developer muốn tái sử dụng cấu hình. Nếu dependency thử nghiệm bị xâm nhập, đối tượng tấn công có thể đi từ **môi trường ít được bảo vệ hơn** sang production.

Hướng thiết kế:

1. Tách danh tính, secret và quyền IAM theo môi trường.
2. Không cho credential development mặc định truy cập production.
3. Dữ liệu test nên được ẩn danh hoặc tổng hợp khi có thể; không sao chép dữ liệu nhạy cảm production vào nơi ít bảo vệ.
4. Pipeline build và deployment dùng identity với scope rõ; build artefact không cần quyền trực tiếp đọc DB production.
5. Quyền deploy/sửa policy production có thể cần phê duyệt hoặc thời hạn.
6. Kiểm thử đường cross-environment để chứng minh một token staging không được nhận bởi API production nếu không có ủy quyền rõ.

Tách môi trường không chỉ là đặt tên namespace khác nhau. Cần đối chiếu **quyền cloud account, network peering, secret, CI runner, registry và chính sách truy cập dữ liệu**.

## 13. Không bỏ qua queue, cron, webhook và đường quản trị

Một hệ thống có API chính bảo vệ tốt vẫn có thể bị di chuyển ngang qua đường bất đồng bộ:

```text
Workload ít đặc quyền
  → publish message vào queue chung
  → worker có quyền đọc mọi tenant
  → worker tạo bản export hoặc cập nhật dữ liệu
```

Cần thiết kế mỗi đường theo ranh giới riêng:

- **Queue:** chỉ producer và consumer được phê duyệt có quyền; worker kiểm tra loại job, nguồn, scope và trạng thái từ nơi đáng tin.
- **Cron/scheduler:** job do hệ thống sở hữu có identity riêng; người sửa lịch hoặc scope không mặc định có quyền chạy mọi tác vụ.
- **Webhook:** chứng thực nguồn theo hợp đồng; ràng buộc event với đối tượng/trạng thái nghiệp vụ; chống replay và xử lý trùng.
- **Admin script:** quyền hạn có phạm vi, có audit và không tự bỏ qua bất biến dữ liệu.
- **DLQ replay:** chạy lại message phải tuân thủ authorization và phiên bản/tình trạng job; không có nút “force run bằng admin” vô thời hạn.
- **Export/cache/search:** dữ liệu thứ cấp vẫn cần quyền đọc/xóa, retention và giới hạn tenant.

Các cơ chế này liên hệ tới **non-bypassability**: mọi đường có thể thực hiện cùng hành động nhạy cảm đều phải giữ những kiểm soát bắt buộc. Phân khoang giúp giảm khả năng một workload yếu biến queue hoặc worker có đặc quyền thành con đường truy cập tài sản khác.

## 14. Quyền tạm thời và hỗ trợ xử lý sự cố

Một số nhiệm vụ cần quyền vượt mức thường ngày, ví dụ khôi phục dịch vụ, điều tra hoặc sửa cấu hình production. Không nên bỏ phân khoang bằng cách cấp toàn bộ quyền cao nhất thường trực.

Có thể dùng **just-in-time (JIT) access** hoặc cơ chế break-glass được quản lý:

- Ai được yêu cầu và ai phê duyệt khi cần?
- Hành động nào, trên tài nguyên/môi trường nào?
- Trong bao lâu và dựa trên ticket/sự kiện nào?
- Có cần MFA, thiết bị quản lý, phiên được theo dõi hoặc hai người độc lập?
- Quyền hết hạn và bị thu hồi bằng cơ chế nào?
- Có log/audit và hậu kiểm sau sử dụng không?

Một đường khẩn cấp **không nên là một secret admin dùng chung hoặc một rule mạng “allow any” tồn tại mãi**. Cần bảo đảm khả năng khôi phục, nhưng quyền khẩn cấp vẫn là một phần của mô hình đe dọa.

## 15. Phân khoang không chỉ để ngăn xâm nhập mà còn để phát hiện

Ngay cả với ranh giới mạnh, vẫn có khả năng cấu hình sai, lỗ hổng mới hoặc credential bị lộ. **Phòng vệ chiều sâu** cần tín hiệu để phát hiện khi có ai cố vượt ranh giới.

### Những sự kiện nên quan sát

| Tín hiệu | Điều có thể gợi ý | Hành động điều tra |
| --- | --- | --- |
| Frontend cố kết nối DB thanh toán | Đường lateral movement ngoài nhiệm vụ | Xác minh nguồn Pod/identity và thay đổi gần đây |
| Service A liên tục bị 403 ở API B | Lỗi cấu hình hoặc dò quyền | Đối chiếu principal, endpoint, resource và lịch triển khai |
| Workload thử đọc secret khác namespace | IAM/RBAC hoặc hành vi bất thường | Kiểm tra quyền và hành vi control plane |
| Token một service dùng ở audience lạ | Credential bị dùng sai phạm vi | Rà soát issuance, token exchange và nơi lưu token |
| Số kết nối east-west tăng bất thường | Dịch vụ mở rộng luồng hoặc bị lạm dụng | So sánh baseline và danh sách đích |
| Role/NetworkPolicy thay đổi đột ngột | Kiểm soát bị sửa hoặc deployment mới | Review người thực hiện, phê duyệt và diff cấu hình |
| Job export nhiều tenant không theo quy trình | Có thể bị lạm dụng worker/queue | Kiểm tra producer, scope và bản ghi job |
| Backup/snapshot bị truy cập ngoài lịch | Khả năng truy xuất dữ liệu ngoài API | Xác định danh tính, ticket và quyền tại thời điểm đó |

Cần tránh đưa token, raw secret hoặc nội dung dữ liệu nhạy cảm vào log. Nên ghi **actor/service identity, source, destination, action, resource scope, decision, correlation ID và thời gian** trong phạm vi cho phép.

### Đừng nhầm một kết nối bị chặn với một cuộc tấn công chắc chắn

Policy từ chối có thể xuất hiện vì deployment mới chưa cập nhật dependency hoặc service discovery thay đổi. Tín hiệu an ninh cần gắn với ngữ cảnh; nhưng những từ chối bất thường vẫn hữu ích để phát hiện **việc một workload cố đi ra ngoài nhiệm vụ đã biết**.

## 16. Chiến lược chuyển từ mạng phẳng sang phân khoang

Áp dụng quy tắc chặn mọi thứ ngay lập tức thường gây gián đoạn. Tách vùng an toàn là một quá trình **điều tra phụ thuộc, thay đổi có kiểm soát và xác minh**.

### Bước 1 — Kiểm kê và xác định chủ sở hữu

Ghi nhận service, workload, namespace, subnet, secret, IAM role, database, queue, storage và môi trường. Xác định owner và nhiệm vụ hợp lệ của từng thành phần.

Đối chiếu **mã nguồn, manifest triển khai, traffic thực tế, kết nối DB, IAM và lịch job**. Không dùng duy nhất metric traffic ngắn hạn vì có thể bỏ sót tác vụ theo tháng, khôi phục hoặc webhook hiếm.

### Bước 2 — Vẽ dependency và phân loại rủi ro

Lập bảng nguồn–đích–action–resource–lý do. Tách đường phục vụ nghiệp vụ khỏi đường quản trị, giám sát và khôi phục. Xác định tài sản nhạy cảm và các đường từ workload public đến tài sản ấy.

### Bước 3 — Thiết kế trạng thái mục tiêu

Định nghĩa:

- Vùng nào tách biệt?
- Workload identity nào thuộc vùng đó?
- Ingress/egress nào thực sự cần?
- API nào được phép gọi, với permission nào?
- DB, object storage và secret giới hạn ra sao?
- Ai được thay đổi policy để không tự vượt phân khoang?
- Khi thiếu danh tính/quyền hoặc policy lỗi, hệ thống từ chối thế nào?

### Bước 4 — Triển khai theo lớp có kiểm soát

Có thể bắt đầu bằng chế độ quan sát cho mạng hoặc audit hiện hữu, sau đó áp dụng deny-by-default cho nhóm workload ít rủi ro vận hành, cấp rõ các đường cần thiết, xác minh rồi mở rộng. Không phải nền tảng nào cũng có “audit only” hoặc shadow mode; cần hiểu cơ chế thật và tránh tưởng rằng policy đã enforcement khi mới đang quan sát.

### Bước 5 — Kiểm thử đường hợp lệ lẫn đường bị cấm

Không chỉ ping từ Pod này sang Pod khác. Hãy kiểm tra:

- Kết nối đúng nguồn–đích–port có hoạt động?
- Kết nối trái ma trận có bị chặn?
- Nếu kết nối hợp lệ, API vẫn từ chối action/resource trái quyền?
- Workload bị chiếm giả lập có thể đọc secret/DB khác phạm vi?
- CI/CD hoặc admin tool có quyền sửa chính sách bảo vệ vùng khác?
- Queue, DNS, telemetry, webhook và backup có còn hoạt động đúng?

### Bước 6 — Giám sát và loại ngoại lệ tạm

Theo dõi lỗi kết nối, tăng latency, policy deny và hành vi bên ngoài dự kiến. Ngoại lệ được cấp để tránh gián đoạn cần có **chủ sở hữu, ticket, scope, thời hạn và tiêu chí thu hồi**. Nếu sau vài tháng vẫn có rule “allow all” vì chưa biết dependency, mục tiêu phân khoang chưa đạt.

## 17. Một quyết định kiến trúc mẫu (ADR)

**Bối cảnh:** ứng dụng checkout hoạt động trên một cluster Kubernetes. Frontend nhận request từ Internet, orders API xử lý đơn hàng, payments API gọi đối tác thanh toán. Hiện mọi Pod có thể gọi mọi Pod; cả hai service dùng chung credential DB.

**Mối đe dọa:** chiếm một Pod frontend có thể dẫn tới truy cập trực tiếp database thanh toán hoặc chiếm secret dùng chung; tài khoản pipeline có thể đổi quyền của payments service.

**Quyết định đề xuất:**

1. Mỗi workload có service account và identity riêng.
2. Default-deny ingress/egress ở namespace liên quan, sau đó cho phép đường mạng theo ma trận.
3. Chỉ orders API được gọi payments API trên đường giao tiếp đã định; payments API xác thực caller và kiểm tra quyền nghiệp vụ.
4. Database và object storage của thanh toán dùng credential/role riêng; frontend không có secret hoặc kết nối trực tiếp.
5. IAM/RBAC của pipeline checkout không được sửa secret, role hoặc NetworkPolicy của payments.
6. Bật audit cho thay đổi policy, quyền IAM, truy cập secret và thao tác thanh toán.
7. Có kiểm thử chức năng, test quyền trái phạm vi, test dependency và kế hoạch rollback không làm mở quyền vô thời hạn.

### Đánh đổi

| Lợi ích | Chi phí/rủi ro vận hành |
| --- | --- |
| Giảm khả năng lan từ frontend sang thanh toán | Cần kiểm kê chính xác đường gọi nội bộ |
| Secret bị lộ của service này không tự cấp quyền service khác | Phải quản lý nhiều identity và credential hơn |
| Dễ xác định nguồn kết nối trái mục đích | Có thể tăng log, alert và công việc điều tra |
| Quyền dữ liệu hạn chế phạm vi thiệt hại | Cần điều chỉnh query, DB role, RLS/tenant model nếu áp dụng |
| Tách control plane giảm đường vượt policy | Pipeline triển khai và quy trình xử lý sự cố cần thiết kế kỹ |

**Điều kiện chấp nhận:** thanh toán hợp lệ vẫn hoạt động; frontend không thể truy cập database thanh toán hoặc secret của payments; danh tính orders không thể tự thực hiện giao dịch ngoài quyền; pipeline checkout không thể tự mở quyền payments; không có side effect trái phép khi policy không xác minh được.

## 18. Ma trận kiểm thử giới hạn lateral movement

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Frontend gọi orders API được phép | Thành công khi actor và request hợp lệ |
| Frontend kết nối trực tiếp payments DB | Network/IAM từ chối, không đọc dữ liệu |
| Frontend thử lấy secret của payments | Secret/RBAC/IAM từ chối |
| Frontend giả header `X-Internal: true` để gọi admin API | Service không coi header là quyền, từ chối |
| Orders API gọi payments API với token đúng identity nhưng sai action | Authorization nghiệp vụ từ chối |
| Token của staging dùng trên production | Bị từ chối khi sai issuer/audience/scope theo thiết kế |
| Reporting worker thử `UPDATE` bảng thanh toán | DB role từ chối |
| Workload bị chiếm cố publish job thanh toán vào queue không thuộc quyền | Broker ACL từ chối; worker không thực thi job giả |
| Pod thử đổi label để thuộc nhóm được mở kết nối | Actor thiếu quyền tạo/sửa workload/label bị chặn |
| Pipeline frontend cố gắn service account payments vào Pod của mình | RBAC/admission/IAM từ chối theo chính sách |
| Cloud role của service A thử AssumeRole sang quyền quản trị B | Trust/permission policy từ chối |
| Quyền quản trị tạm hết hạn | Không thể tiếp tục gọi hành động đặc biệt |
| Policy service không phản hồi | Hành động cần quyền không được tự cho phép |
| Container xử lý tệp cố kết nối host/port không nằm trong nhiệm vụ | Egress/network policy từ chối |
| Backup hoặc snapshot bị truy cập bởi workload thường | IAM/storage policy từ chối |
| NetworkPolicy thay đổi ngoài quy trình | Phát sinh audit/alert phù hợp |
| DNS, monitoring và health check hợp lệ sau khi bật default-deny | Tiếp tục hoạt động theo ma trận đã duyệt |
| Tenant A biết ID tài nguyên tenant B | Bị từ chối ở service/data dù đường mạng hợp lệ |

### Kiểm thử giả lập có kiểm soát

Một bài kiểm thử an toàn có thể tạo một workload thử nghiệm trong **môi trường được phép**, gán cho nó đúng identity và namespace của frontend rồi thử **kết nối tới các đích được phép và bị cấm**. Không cần thực hiện payload khai thác; chỉ kiểm tra khả năng kết nối, xác thực và authorization.

```text
Kiểm thử 1: test-frontend -> orders-api:8080
  Mong đợi: Kết nối mạng được phép, API vẫn yêu cầu quyền nghiệp vụ.

Kiểm thử 2: test-frontend -> payments-db
  Mong đợi: Không thiết lập được kết nối trái chính sách.

Kiểm thử 3: test-frontend -> payments-api:admin-action
  Mong đợi: Nếu mạng có đường hợp lệ cho mục đích khác,
             service vẫn từ chối action không có quyền.

Kiểm thử 4: test-frontend -> secret manager (secret payments)
  Mong đợi: Credential của frontend không có quyền lấy secret đó.

Kiểm thử 5: test-ci-checkout -> thay role/deployment payments
  Mong đợi: Control plane từ chối thao tác vượt phạm vi.
```

Kiểm tra cả **log/decision ở nơi thực thi** để phân biệt bị chặn ở mạng, IAM hay ứng dụng. Một lỗi timeout không chứng minh policy hoạt động: có thể do service đích bị lỗi. Cần thu bằng chứng từ policy engine, kết quả identity/authz và ma trận kết nối.

## 19. Chỉ số để đánh giá tiến độ

Không nên đánh giá duy nhất bằng số lượng subnet hoặc NetworkPolicy. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Tỷ lệ đường east-west được mô tả và có owner | Mức hiểu biết về phụ thuộc | Không chứng minh mọi quyền đều tối thiểu |
| Số workload có egress rộng không cần thiết | Đường kết nối tiềm năng còn mở | Đích có thể chặn bằng IAM/application policy |
| Số credential/role dùng chung giữa vùng | Nguy cơ lan qua danh tính | Có thể còn trust chain gián tiếp |
| Số role có quyền sửa policy hoặc cấp identity khác | Bề mặt control-plane escalation | Cần đánh giá quyền kết hợp và cơ chế phê duyệt |
| Kết quả test đường trái phạm vi | Bằng chứng ranh giới được thực thi | Test chỉ đúng phạm vi/môi trường đã kiểm tra |
| Số lần thử truy cập trái ma trận | Tín hiệu cấu hình sai hoặc bất thường | Có thể là hoạt động hợp lệ chưa được kiểm kê |
| Thời gian thu hồi quyền khi service bị sự cố | Khả năng giới hạn và phục hồi | Cần diễn tập quy trình, không chỉ có tài liệu |
| Mức độ cách ly dữ liệu/backup giữa tenant | Giới hạn tác động lên dữ liệu | Phụ thuộc DB, key, policy và đường export |

Một kết luận có thể kiểm chứng là: **“Trong môi trường production, frontend không có quyền egress tới payments DB, không có quyền đọc secret payments; payments API chỉ nhận identity đã cho phép và tiếp tục kiểm tra authorization từng giao dịch.”** Đây là bằng chứng mạnh hơn câu “đã chia hệ thống thành năm subnet”.

## 20. Những sai lầm cần tránh

**“Cùng VPC/cluster là tin cậy.”** Network location không phải bằng chứng quyền. Phải xác thực workload và kiểm tra quyền ở service đích.

**“Có NetworkPolicy thì không cần authorization.”** Policy mạng thường chỉ kiểm soát kết nối ở L3/L4. Một request trên đường được phép vẫn có thể là hành động trái quyền.

**“Tách namespace là đã tách hoàn toàn.”** RBAC, service account, secret, egress và quyền control plane có thể vẫn cho phép truy cập chéo vùng.

**“mTLS là đã chống lateral movement.”** mTLS xác thực peer và bảo vệ truyền tải; không tự bảo vệ object-level authorization, tenant, số tiền hoặc quyền cấp role.

**“Mọi service dùng chung một secret sẽ đơn giản hơn.”** Secret chung tạo đường lan truyền khi một workload bị chiếm. Cần giới hạn danh tính và quyền theo nhiệm vụ.

**“Đóng port là đủ.”** Kẻ tấn công có thể lợi dụng queue, storage, control plane, CI/CD hoặc credential để tác động sang vùng khác mà không kết nối trực tiếp tới port đã chặn.

**“Một role chỉ đọc thì vô hại.”** Quyền đọc secret, dữ liệu nhạy cảm hoặc backup vẫn có thể gây tổn thất lớn. Phải giới hạn phạm vi đọc.

**“Dùng nhiều subnet càng an toàn.”** Nếu có rule `allow all`, peering rộng hoặc IAM toàn quyền, số lượng subnet không phản ánh ranh giới hiệu lực.

**“Để một service admin chung xử lý ngoại lệ là tiện.”** Đường quản trị toàn quyền có thể vô hiệu hóa nhiều vùng. Quyền khẩn cấp cần có scope, thời hạn, audit và hậu kiểm.

**“Chặn hoàn toàn east-west traffic rồi xử lý lỗi sau.”** Cách này có thể làm hỏng DNS, backup, thanh toán và giám sát. Cần dựa trên dependency map, kiểm thử và thay đổi từng phần.

**“Hệ thống không có log deny nên không có đường tấn công.”** Có thể telemetry thiếu, policy không được thực thi hoặc chưa có thử nghiệm. Bằng chứng cần đến từ cả runtime, cấu hình và test âm tính.

## 21. Bài tập tình huống

### Tình huống A — Web frontend bị chiếm

Frontend chỉ cần gọi orders API nhưng có NetworkPolicy egress mở toàn cluster và một secret dùng chung cho mọi dịch vụ.

*Yêu cầu:* liệt kê ít nhất ba đường lateral movement và đề xuất thay đổi tại mạng, identity, service authorization và secret manager.

*Gợi ý:* không dừng ở việc chặn cổng; đánh giá credential có thể dùng trên host khác hay không.

### Tình huống B — Worker đọc dữ liệu liên tenant

Một reporting worker có quyền `SELECT` trên bảng hóa đơn toàn hệ thống. Job nhận `tenantId` từ queue mà không xác minh nguồn.

*Yêu cầu:* thiết kế nguồn tenant đáng tin, quyền DB phù hợp, xác thực producer, kiểm tra job và phân quyền dữ liệu.

*Gợi ý:* đọc được queue không chứng minh job có quyền; nếu RLS dùng context do app tự đặt, cũng phải bảo vệ nguồn context.

### Tình huống C — CI/CD vượt ranh giới

Một pipeline chỉ triển khai frontend nhưng có quyền thay mọi service account và Pod trong cluster production.

*Yêu cầu:* mô tả vì sao một lỗi pipeline có thể gián tiếp xâm nhập payments service dù không có network route trực tiếp.

*Gợi ý:* xem quyền deploy workload, mount secret, đổi identity và sửa NetworkPolicy là những đường control-plane escalation.

### Tình huống D — Mạng bị cô lập nhưng API mở quyền

Orders API được phép gọi payments service. Payments service tin mọi request từ orders và cho phép `refund.execute` không cần phê duyệt.

*Yêu cầu:* bổ sung bất biến nghiệp vụ, xác thực caller và giới hạn quyền theo action/resource.

*Gợi ý:* phân khoang không thay separation of duties, object-level authorization hay trạng thái giao dịch.

### Tình huống E — Phân tách môi trường

Development và production ở hai namespace khác nhau nhưng dùng chung IAM role có quyền đọc tất cả secret.

*Yêu cầu:* xác định ranh giới nào chỉ có hình thức và cách tách workload identity, quyền IAM, secret, pipeline và môi trường.

### Tình huống F — Thay đổi NetworkPolicy gây lỗi DNS

Sau khi bật default-deny egress, ứng dụng không phân giải được tên service và đội vận hành định thêm `allow all egress`.

*Yêu cầu:* giải thích tại sao đây là giải pháp làm mất mục tiêu; đề xuất cách xác định đúng DNS resolver, port/protocol và policy cho phép tối thiểu, có test xác nhận.

### Tình huống G — Backup có quyền quá rộng

Một tài khoản backup có thể đọc và xóa toàn bộ database snapshot; mọi đội vận hành đều có thể lấy credential đó.

*Yêu cầu:* phân tách vai trò sao lưu, phục hồi, xóa và truy cập dữ liệu; cân nhắc immutable backup, hạn dùng và audit theo mô hình đe dọa.

## 22. Checklist review kiến trúc trước triển khai

1. Đã xác định điểm xâm nhập giả định và tài sản cần bảo vệ bằng threat model chưa?
2. Có bản đồ **workload, tenant, dữ liệu, secret và control plane** với chủ sở hữu rõ ràng không?
3. Đã phân tích đường đi từ workload public hoặc ít tin cậy đến tài sản nhạy cảm chưa?
4. Mỗi service có identity và quyền riêng theo nhiệm vụ hay còn secret/admin account dùng chung?
5. Ma trận ingress/egress có mô tả **nguồn–đích–cổng–lý do** và mặc định từ chối các đường khác không?
6. Các NetworkPolicy/firewall/security group có enforcement hiệu lực và không bị một rule allow khác mở rộng ngoài ý định không?
7. Các đường hợp lệ vẫn dùng **service authentication và authorization trên action/resource** hay chỉ tin vị trí mạng?
8. Một service bị chiếm có thể đọc/sửa secret, bucket, queue, DB hoặc dữ liệu tenant khác không?
9. Control plane có cho cùng actor tự sửa identity, deployment, policy và audit để vượt ranh giới không?
10. CI/CD, developer, staging và production có đường cấp quyền chéo không cần thiết không?
11. Các đường bất đồng bộ, webhook, cron, admin tool và DLQ có giữ kiểm soát như API chính không?
12. Quyền DB, RLS, key/secret và backup có được thiết kế như các ranh giới bổ sung không?
13. Workload xử lý dữ liệu không đáng tin có bị giới hạn đặc quyền runtime, filesystem, network và secret không?
14. Tác vụ khẩn cấp có cơ chế JIT/break-glass giới hạn, hết hạn, audit và hậu kiểm không?
15. Khi policy không xác minh được hoặc danh tính hết hạn, hệ thống có **không tự mở quyền** không?
16. Có test đường hợp lệ và **đường kết nối, quyền dữ liệu, credential, control-plane action trái phạm vi** chưa?
17. Có kiểm tra hành vi sau khi một credential/workload bị chiếm, thay vì chỉ kiểm tra từ Internet không?
18. Có telemetry cho luồng east-west, quyết định từ chối, truy cập secret và thay đổi policy không?
19. Việc triển khai theo từng phần có dependency map, rollback an toàn và kế hoạch xóa ngoại lệ tạm không?
20. Mỗi quyết định phân khoang đã được ghi ADR với **rủi ro giảm được, chi phí vận hành và bằng chứng chấp nhận** chưa?

## Ghi nhớ

- **Lateral movement** là việc lan từ một điểm đã xâm nhập sang danh tính, workload hoặc tài nguyên khác; giới hạn nó giúp thu hẹp **blast radius**.
- **Compartmentalization** là tạo ranh giới có hiệu lực qua **mạng, danh tính, quyền API, dữ liệu, secret, runtime và control plane**, không chỉ chia subnet.
- **Network segmentation** chặn đường kết nối thừa; **service authorization và least privilege** chặn hành động ngoài nhiệm vụ ngay trên đường kết nối hợp lệ.
- **Quyền quản trị và CI/CD** có thể tạo đường đi gián tiếp qua khả năng sửa identity, policy hoặc deployment; phải đánh giá cùng các ranh giới runtime.
- **Queue, webhook, backup, export, CDN và secret store** cũng là những đường đến tài sản; không được bỏ qua trong mô hình cô lập.
- Hãy chứng minh bằng **negative tests**, quan sát policy hiệu lực và tình huống giả định một workload đã bị chiếm, đồng thời bảo đảm những luồng hợp lệ vẫn hoạt động.

Khi đánh giá một kiến trúc, hãy đặt câu hỏi: **“Nếu frontend bị chiếm ngay hôm nay, những ranh giới độc lập nào ngăn đối tượng tấn công tiếp cận dữ liệu thanh toán, secret của service khác hoặc quyền điều khiển hạ tầng?”** Những ranh giới đó cần được thực thi và kiểm thử được — không chỉ tồn tại trên sơ đồ.
