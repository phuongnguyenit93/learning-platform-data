# Giới hạn quyền theo nhiệm vụ

Một nhân viên hỗ trợ khách hàng cần xem trạng thái đơn hàng và gửi yêu cầu hoàn tiền. Nếu tài khoản của họ được cấp quyền `admin` để “tiện xử lý”, họ có thể đọc thông tin của khách hàng không liên quan, sửa giá sản phẩm hoặc thực hiện hoàn tiền vượt thẩm quyền. Một tiến trình xuất báo cáo chỉ cần đọc dữ liệu tổng hợp cũng gặp vấn đề tương tự nếu chạy bằng tài khoản có quyền sửa hoặc xóa toàn bộ cơ sở dữ liệu.

**Giới hạn quyền theo nhiệm vụ (task-scoped least privilege)** nghĩa là mỗi người dùng, dịch vụ và tiến trình chỉ được sử dụng **những quyền thực sự cần cho công việc được giao**, trên **đúng tài nguyên**, trong **đúng ngữ cảnh** và **đúng khoảng thời gian**. Quyền không cần thiết không được cấp sẵn để đề phòng một nhu cầu chưa xác định.

Đây là một ứng dụng trực tiếp của nguyên tắc *least privilege* trong thiết kế an toàn. Khi áp dụng cùng **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **ranh giới tin cậy rõ ràng** và **giảm bề mặt tấn công**, giới hạn quyền theo nhiệm vụ giúp giảm cả khả năng lạm dụng hợp pháp lẫn mức độ thiệt hại khi tài khoản hoặc dịch vụ bị xâm nhập.

## 1. Từ tên vai trò đến nhu cầu công việc thực tế

Những câu như “nhân viên hỗ trợ cần quyền truy cập hệ thống” hoặc “service cần quyền database” quá rộng để biến thành chính sách an toàn. Một yêu cầu quyền có thể phân tích thành năm phần:

| Thành phần | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Chủ thể (principal)** | Ai thực hiện nhiệm vụ? | Nhân viên hỗ trợ A, service xử lý hoàn tiền |
| **Hành động (action)** | Cần làm gì chính xác? | `order.read_summary`, `refund.request` |
| **Tài nguyên (resource)** | Trên dữ liệu/đối tượng nào? | Đơn hàng của khách đang được hỗ trợ trong tenant A |
| **Điều kiện/ngữ cảnh (conditions)** | Khi nào, vì lý do gì, với giới hạn nào? | Ticket đang mở; đơn hàng có thể hoàn tiền; số tiền trong giới hạn |
| **Thời hạn (duration)** | Quyền có hiệu lực đến bao giờ? | Trong ca trực, trong phiên xử lý ticket hoặc trong thời gian cấp tạm |

Đối với quyền được cấp, cần xem thêm **nguồn phê duyệt**, **đường thực thi** và **cách thu hồi**. Việc có vai trò `support_agent` chỉ là một thông tin đầu vào; để quyết định “được xem đơn hàng này hay không”, còn cần kiểm tra quan hệ với khách hàng, tổ chức, tác vụ cụ thể và trạng thái hiện tại.

Một cách diễn đạt chính sách rõ ràng:

> Nhân viên hỗ trợ thuộc tenant A được đọc những trường thông tin cần thiết của đơn hàng thuộc tenant A khi thực hiện ticket hỗ trợ hợp lệ; nhân viên chỉ được tạo yêu cầu hoàn tiền, không được tự phê duyệt hay thực hiện chuyển tiền.

Phần **không được làm** giúp xác định ranh giới của nhiệm vụ, tránh tình trạng cấp quyền vượt mức cần thiết.

### Quyền theo nhiệm vụ khác gì phân quyền đơn thuần?

Phân quyền trả lời **ai được làm gì**; giới hạn quyền theo nhiệm vụ giúp trả lời sâu hơn **vì sao phải cấp quyền đó, giới hạn ở đâu và khi nào phải thu hồi**. Một hệ thống có RBAC nhưng chỉ có hai vai trò `user` và `admin` vẫn có thể áp dụng least privilege rất kém.

Tương tự, quyền đọc và quyền ghi cần tách biệt. Người phụ trách kiểm toán cần xem số liệu nhưng không cần sửa giao dịch; service gửi email cần đọc địa chỉ người nhận phù hợp mà không cần truy cập token thanh toán hoặc bảng mật khẩu.

## 2. Nguyên tắc thiết kế cốt lõi

### 2.1. Mặc định từ chối, cấp quyền có mục đích

Khi tạo tài khoản, token hoặc service mới, không tự động kế thừa toàn bộ quyền của hệ thống. Xác định tập quyền ban đầu nhỏ nhất đủ cho thao tác khởi tạo hợp lệ. Mọi quyền tăng thêm phải có lý do nghiệp vụ, chủ thể phê duyệt thích hợp và phạm vi xác định.

Ở lớp thực thi, khi không tìm được chính sách phù hợp, quyền không có trong danh sách cho phép hoặc nguồn phân quyền gặp lỗi, thao tác cần bảo vệ phải **bị từ chối**. Không suy diễn “không có cấu hình nghĩa là được phép”.

### 2.2. Quyền tối thiểu gồm cả hành động và phạm vi

Quyền `invoice.read` trên toàn bộ hóa đơn là quá rộng nếu nhiệm vụ chỉ cần đọc một hóa đơn cụ thể. Các giới hạn thường kết hợp:

- **Tác vụ:** chỉ xem, tạo yêu cầu, phê duyệt, thực thi hoặc thu hồi.
- **Đối tượng:** đơn hàng, dự án, thư mục, bucket, repository hay tài nguyên cụ thể.
- **Tổ chức:** tenant, phòng ban, dự án hoặc nhóm người dùng mà chủ thể được ủy quyền.
- **Dữ liệu:** chỉ trường cần thiết, tránh xuất thừa thông tin cá nhân, bí mật hoặc dữ liệu thanh toán.
- **Môi trường:** staging khác production; quyền quản trị production phải là quyết định riêng.
- **Thời gian:** hiệu lực khi nhiệm vụ diễn ra, có thời hạn và phải có cơ chế thu hồi.

Không nên áp dụng cứng nhắc “mỗi thao tác cấp một role” nếu hệ thống tạo quá nhiều role khó quản lý. Mục tiêu là **khả năng cần thiết**, đủ nhỏ để quản trị và đủ rõ để kiểm thử.

### 2.3. Quyền phải thuộc đúng danh tính, không dùng chung

Người dùng, ứng dụng, máy chủ, worker và pipeline triển khai nên có danh tính riêng khi điều đó giúp kiểm soát và truy vết. Dùng một tài khoản `root` hoặc một API key chung cho nhiều dịch vụ làm tăng phạm vi tác động khi credential bị lộ và khiến audit không xác định được nguồn hành động.

Đối với hệ thống hỗ trợ danh tính workload, ưu tiên credential ngắn hạn, tự động cấp phát, gắn đúng workload/audience so với secret tĩnh dùng nhiều nơi. Những cơ chế này vẫn cần quản lý vòng đời và chính sách cấp quyền phù hợp.

### 2.4. Giảm quyền sau khi nhiệm vụ kết thúc

Một quyền phục vụ đợt xử lý sự cố không nên trở thành đặc quyền vĩnh viễn. Những việc cần có: thời hạn, hết phiên, thu hồi quyền khi ticket đóng, kiểm tra lại khi người dùng chuyển bộ phận hoặc tài khoản nghỉ việc.

## 3. Ví dụ xuyên suốt: quy trình hoàn tiền thương mại điện tử

Xét một hệ thống có các chức năng: hỗ trợ khách hàng, xử lý đơn hàng, phê duyệt hoàn tiền và gọi nhà cung cấp thanh toán. Nếu toàn bộ nhóm cùng dùng vai trò `order_admin`, bất kỳ tài khoản nào bị chiếm quyền đều có thể tạo và thực hiện hoàn tiền.

Ta phân tách nhiệm vụ để **mỗi bước dùng đúng quyền**:

| Chủ thể | Nhiệm vụ hợp lệ | Quyền cần thiết | Quyền không cần cấp |
| --- | --- | --- | --- |
| Nhân viên hỗ trợ | Tra cứu đơn theo ticket, tạo yêu cầu hoàn | `order.read_limited`, `refund.request` trên đơn thuộc phạm vi được giao | `refund.approve`, `refund.execute`, xem toàn bộ dữ liệu thanh toán |
| Người phê duyệt | Xem bằng chứng và quyết định hoàn | `refund.review`, `refund.approve` trong hạn mức và phạm vi được giao | Quyền thay đổi dữ liệu thanh toán gốc hoặc sửa lịch sử phê duyệt |
| Dịch vụ hoàn tiền | Thực hiện yêu cầu đã được phê duyệt | `refund.execute_approved` trên giao dịch đủ điều kiện | Đọc toàn bộ danh bạ khách hàng, sửa vai trò người dùng |
| Dịch vụ báo cáo | Tổng hợp tình trạng hoàn tiền | Chỉ đọc những dữ liệu tổng hợp cần cho báo cáo | Tạo, phê duyệt, thực hiện hoặc xóa yêu cầu hoàn tiền |
| Quản trị hạ tầng | Vận hành thành phần kỹ thuật | Quyền hạ tầng cụ thể theo ca nhiệm vụ | Quyền nghiệp vụ tự hoàn tiền hoặc sửa đơn |

**Tách nhiệm vụ (separation of duties)** là biện pháp bổ sung cho least privilege: người tạo yêu cầu không được tự phê duyệt yêu cầu đó khi chính sách yêu cầu hai người độc lập. Tuy nhiên, việc tách quyền phải đi cùng xác minh danh tính và ràng buộc đối tượng; hai vai trò khác nhau nhưng cùng do một người tự cấp cho mình vẫn có thể phá vỡ mục tiêu kiểm soát.

### Luồng xử lý và các điểm ra quyết định

```mermaid
flowchart TD
    A[Nhân viên hỗ trợ nhận ticket] --> B{Có quyền đọc đơn và ticket hợp lệ?}
    B -->|Không| X[Từ chối và ghi nhận]
    B -->|Có| C[Tạo yêu cầu hoàn tiền có phạm vi]
    C --> D{Người duyệt đủ quyền và độc lập?}
    D -->|Không| X
    D -->|Có| E[Phê duyệt yêu cầu với hạn mức]
    E --> F{Service xác minh yêu cầu hợp lệ và chưa xử lý?}
    F -->|Không| X
    F -->|Có| G[Gọi nhà cung cấp thanh toán bằng quyền giới hạn]
    G --> H[Đối soát trạng thái và ghi audit]
```

Các ranh giới cần chú ý:

- Trình duyệt gửi `orderId`, `refundAmount` hoặc `role` đều là **dữ liệu chưa đáng tin**; server phải truy vấn tài nguyên và xác minh quyền dựa trên danh tính và chính sách.
- Người phê duyệt cần xem bằng chứng vừa đủ; không vì có quyền phê duyệt mà mặc định được đọc toàn bộ dữ liệu khách hàng.
- Worker xử lý hàng đợi không đi qua màn hình xác nhận; phải kiểm tra nguồn, trạng thái phê duyệt, số tiền, đối tượng, hạn mức và tính duy nhất của yêu cầu trước khi gọi nhà cung cấp thanh toán.
- Credential tới nhà cung cấp chỉ cần quyền hoàn tiền theo phạm vi được nhà cung cấp hỗ trợ; nên tách credential môi trường thử nghiệm và production.
- Lệnh hoàn tiền phải được bảo vệ khỏi xử lý trùng (ví dụ idempotency key và trạng thái giao dịch bền vững), vì retry do lỗi mạng có thể gây tác dụng phụ tài chính.

Mỗi điểm kiểm soát vừa bảo vệ **quyền theo nhiệm vụ** vừa giới hạn ảnh hưởng nếu một thành phần bị lỗi.

## 4. Chọn mô hình chính sách phù hợp: RBAC, ABAC và quan hệ

Các mô hình phân quyền hỗ trợ nhau; cần chọn theo thông tin mà nhiệm vụ thực sự cần.

| Mô hình | Ý tưởng chính | Dùng tốt khi | Giới hạn nếu dùng riêng |
| --- | --- | --- | --- |
| **RBAC** (theo vai trò) | Vai trò ánh xạ sang các hành động được phép | Phân chia nhóm nhiệm vụ tương đối ổn định: support, approver, auditor | `approver` không đủ để quyết định người đó được duyệt giao dịch *nào* |
| **ABAC** (theo thuộc tính) | Quyết định dựa trên thuộc tính chủ thể, tài nguyên, hành động và ngữ cảnh | Hạn mức, tenant, địa bàn, trạng thái đơn, môi trường, thời gian | Phức tạp nếu thuộc tính không đáng tin hoặc cập nhật chậm |
| **ReBAC** (theo quan hệ) | Quyền dựa trên quan hệ giữa chủ thể với tài nguyên | Chủ sở hữu dự án, thành viên nhóm, người được phân công ticket | Cần quản lý vòng đời và cập nhật quan hệ; không tự giải quyết hạn mức |

Ví dụ: “Nhân viên hỗ trợ được tạo yêu cầu hoàn tiền cho đơn hàng thuộc tenant của họ và có ticket đang được giao” có thể kết hợp **RBAC** (`support_agent`), **ABAC** (tenant, trạng thái đơn), và **ReBAC** (được giao ticket). Không nhất thiết cần một hệ thống chính sách phức tạp cho ứng dụng nhỏ; nhưng quy tắc phải rõ, tập trung ở những điểm cần thiết và có thể kiểm thử.

### Từ yêu cầu thành bất biến

Một bất biến có thể kiểm thử:

> Không chủ thể nào được thực hiện `refund.execute` nếu yêu cầu hoàn tiền chưa được phê duyệt hợp lệ theo chính sách, vượt hạn mức, thuộc sai tenant hoặc đã được thực hiện trước đó.

Bất biến này nên được dùng nhất quán trong API, job nền và đường gọi service-to-service. Chỉ ẩn nút `Execute` trên giao diện không tạo ra ràng buộc bảo mật thực sự.

## 5. Minh họa mã nguồn: xác minh quyền trên đúng nhiệm vụ

Ví dụ TypeScript sau mang tính **pseudocode về thiết kế**, không phải mã production hoàn chỉnh. Các thành phần xác thực, kiểm tra chính sách, giao dịch và audit cần được hiện thực, kiểm thử và kết nối với hạ tầng thật.

```ts
async function submitRefundRequest(req, res) {
  const actor = requireAuthenticatedPrincipal(req);

  const orderId = parseOrderId(req.params.orderId);
  const amount = parseMoney(req.body?.amount); // Giới hạn kiểu, đơn vị tiền, phạm vi
  if (!orderId || !amount) return res.sendStatus(400);

  // tenant từ danh tính/chính sách ở server, không tin client tự gửi.
  const order = await orders.findAuthorizedTenantOrder(
    actor.tenantId,
    orderId
  );
  if (!order) return res.sendStatus(404);

  const access = await policy.evaluate({
    principal: actor,
    action: "refund.request",
    resource: order,
    context: { amount, ticketId: req.body?.ticketId }
  });

  // Giá trị không xác định hoặc lỗi chính sách không phải "allow".
  if (access !== "ALLOW") return res.sendStatus(403);

  // Service tiếp tục xác minh ticket, trạng thái đơn, số tiền,
  // hạn mức và tạo yêu cầu trong một transaction phù hợp.
  const refund = await refundRequests.createValidated({
    actorId: actor.id,
    orderId: order.id,
    amount,
    ticketId: req.body.ticketId
  });

  return res.status(201).json({ refundRequestId: refund.id });
}
```

Những chi tiết thiết kế quan trọng hơn cú pháp của đoạn mã:

1. **Không lấy quyền từ request.** Không cho client truyền `isAdmin: true`, `allowedScopes` hoặc `tenantId` rồi coi chúng là quyết định đáng tin.
2. **Kiểm tra quyền trên đúng tài nguyên.** `refund.request` cho đơn hàng này khác với cùng hành động cho đơn hàng thuộc tenant khác.
3. **Tách tạo yêu cầu và thực hiện hoàn tiền.** API trên không trực tiếp gọi nhà cung cấp thanh toán; quy trình phê duyệt và thực thi là những nhiệm vụ riêng.
4. **Hạn mức phải được tính ở nguồn đáng tin.** Giá trị người dùng gửi chỉ là dữ liệu đầu vào; chính sách cần đối chiếu với số tiền có thể hoàn và hạn mức của người thực hiện, tránh lỗi đơn vị tiền hoặc số âm.
5. **Chặn lỗi cả tại thời điểm sử dụng.** Nếu quyền bị thu hồi trong lúc một request ở hàng đợi chờ xử lý, service thực thi phải kiểm tra trạng thái và ủy quyền theo quy tắc của hành động, không chỉ tin một flag “approved” tự khai.
6. **Ngăn tình huống race/TOCTOU.** Khi việc duyệt hoặc thực hiện có thể diễn ra đồng thời, cần transaction, khóa/điều kiện trạng thái hoặc cơ chế tương đương để không hoàn tiền nhiều lần hay vượt hạn mức.

Cách tổ chức này khiến quyền **phù hợp nhiệm vụ** hiện diện trong hợp đồng API, thay vì dựa vào giả định “người này đã đăng nhập”.

## 6. Giới hạn quyền ở từng lớp kiến trúc

Least privilege chỉ thực sự có hiệu lực khi được thực thi trên **nhiều ranh giới tin cậy**.

### 6.1. Edge và API gateway

Gateway có thể hạn chế endpoint quản trị chỉ dành cho nhóm danh tính hoặc mạng được phép; xác minh token/audience ở ranh giới phù hợp; giới hạn rate và ngăn truy cập trực tiếp tới dịch vụ không cần công khai.

Tuy nhiên, gateway thường thiếu ngữ cảnh “người dùng này được duyệt yêu cầu hoàn tiền nào”. **Xác thực ở gateway không thay thế phân quyền nghiệp vụ ở service.** Header chứa role, tenant hoặc user ID phải được bảo vệ nguồn phát và kiểm tra trước khi tin cậy; proxy cần xử lý header giả mạo từ client.

### 6.2. Service và tác vụ nền

Service dùng danh tính riêng và kiểm tra quyền cho mỗi hành động nhạy cảm. Tác vụ nền cần có **danh tính của workload**, lý do thực thi và phạm vi công việc rõ ràng. Một worker “xử lý hoàn tiền” không cần quyền sửa sản phẩm, phân quyền tài khoản hoặc tải toàn bộ kho dữ liệu khách hàng.

Các quyền cần xét cả hai chiều:

- **Inbound:** service nào hoặc actor nào được gọi API?
- **Outbound:** service được gọi những API, host, queue hoặc dữ liệu nào?

Đối với thông điệp hàng đợi, `approvedBy` trong payload không tự chứng minh rằng người đó đã duyệt. Worker cần truy xuất hoặc xác minh trạng thái phê duyệt từ nguồn đáng tin và kiểm tra lại điều kiện khi thực thi.

### 6.3. Database và object storage

Tài khoản dùng bởi API chỉ nên được cấp quyền bảng, thao tác và đối tượng cần thiết. Ví dụ tài khoản chuyên tạo báo cáo không cần quyền `UPDATE`/`DELETE` trên bảng giao dịch.

```sql
-- Ví dụ định hướng cho PostgreSQL: thiết kế role/schema thực tế có thể khác.
CREATE ROLE report_reader LOGIN;

GRANT CONNECT ON DATABASE shop TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON TABLE reporting.refund_summary TO report_reader;

-- Không cấp INSERT, UPDATE, DELETE hoặc quyền trên bảng nhạy cảm khác.
-- Trong production, password/credential phải được quản lý bằng cơ chế tin cậy.
```

`GRANT SELECT` ở đây vẫn cho phép đọc **mọi hàng và mọi cột** của bảng `reporting.refund_summary`. Vì vậy bảng/view nên chỉ chứa dữ liệu được phép; khi cần giới hạn theo tenant có thể dùng các view có kiểm soát, chính sách Row-Level Security (RLS) hoặc mô hình truy xuất khác được kiểm thử đúng ngữ cảnh và vai trò DB. Không coi quyền `SELECT` một mình là bảo đảm cô lập tenant.

Với object storage, một worker chỉ tạo hóa đơn PDF không cần quyền liệt kê hoặc xóa tất cả bucket. Nên giới hạn hành động, prefix/object, tài khoản gọi, bucket và môi trường theo mô hình IAM thực tế. Cần xem cả bản sao, backup, cache và tệp xuất: dữ liệu chuyển sang kho khác không được tự mở rộng quyền.

### 6.4. Hệ điều hành, container và hạ tầng

Một ứng dụng web thông thường không cần chạy bằng `root`, mount credential của toàn tổ chức hoặc có đặc quyền host. Dùng tài khoản hệ điều hành và quyền filesystem giới hạn; khi vận hành container hoặc orchestrator, cấu hình service account, quyền API, volume, network egress và khả năng thực thi phù hợp nhiệm vụ.

Tương tự, pipeline chỉ triển khai một ứng dụng không nên có quyền chỉnh sửa mọi repository, mọi secret và mọi môi trường. **Quyền thực thi deployment** nên tách khỏi **quyền thay đổi chính sách phân quyền** nếu rủi ro và mô hình tổ chức yêu cầu.

## 7. Quyền tạm thời: just-in-time và quyền đặc biệt

Một số nhiệm vụ hiếm khi xảy ra nhưng cần quyền cao, chẳng hạn khôi phục dữ liệu, điều tra sự cố hay chạy migration. Cấp quyền cao thường trực làm tăng nguy cơ bị lợi dụng. Cách phù hợp hơn có thể là **just-in-time (JIT) access**: cấp quyền chỉ khi cần, trong một khoảng thời gian giới hạn và có thể thu hồi.

Quy trình tham khảo:

```mermaid
flowchart LR
    A[Yêu cầu công việc đặc biệt] --> B{Chủ thể đủ điều kiện?}
    B -->|Không| X[Từ chối]
    B -->|Có| C[Phê duyệt theo chính sách]
    C --> D[Cấp quyền đúng thao tác và phạm vi]
    D --> E[Thực hiện nhiệm vụ và audit]
    E --> F[Hết hạn hoặc thu hồi quyền]
    F --> G[Kiểm tra còn quyền tồn dư không]
```

Các thông tin cần lưu khi cấp tạm: **người yêu cầu, người phê duyệt nếu cần, lý do, ticket, tài nguyên, hành động, thời hạn và sự kiện sử dụng**. Không phải tác vụ nào cũng cần phê duyệt hai người; mức bảo đảm phải tương xứng với hậu quả.

Cũng cần phân biệt:

- **Quyền tạm của người dùng:** chỉ dùng trong ca xử lý sự cố hoặc khoảng thời gian đã phê duyệt.
- **Credential ngắn hạn của workload:** dùng theo nhiệm vụ/job, audience và scope phù hợp.
- **Break-glass access:** quyền khẩn cấp có kiểm soát để phục hồi hệ thống. Đây là trường hợp đặc biệt, nên được bảo vệ bằng điều kiện và giám sát riêng, không phải ngoại lệ vô thời hạn cho mọi quản trị viên.

Hết hạn ghi trên phiếu cấp quyền chưa đủ: hệ thống thực thi phải **thật sự từ chối** khi quyền hết hiệu lực. Với token đã phát hành, phải hiểu đặc tính thời hạn, khả năng thu hồi và độ trễ cập nhật chính sách; các tác vụ cực kỳ nhạy cảm có thể cần kiểm tra quyền trực tiếp tại thời điểm sử dụng.

## 8. Gắn quyền với vòng đời nhiệm vụ và danh tính

Quyền tối thiểu không phải cấu hình một lần. Theo thời gian, quyền dễ bị tích lũy do chuyển vai trò, dự án kết thúc, thêm tích hợp hoặc khắc phục sự cố.

| Sự kiện | Quyết định cần thực hiện | Nguy cơ nếu bỏ qua |
| --- | --- | --- |
| Tạo tài khoản mới | Cấp quyền mặc định nhỏ nhất cho chức năng được giao | Quyền rộng có sẵn ngay khi tài khoản tồn tại |
| Giao ticket hoặc dự án | Cấp/phân giải đúng phạm vi tài nguyên | Người không được phân công vẫn thấy dữ liệu |
| Chuyển phòng ban | Rà soát, thu hồi quyền cũ trước/khi cấp quyền mới | *Privilege creep*: tích lũy quyền qua nhiều nhiệm vụ |
| Đóng ticket hoặc kết thúc ca vận hành | Thu hồi quyền tạm và quan hệ truy cập liên quan | Quyền tồn dư sau khi nhu cầu đã hết |
| Triển khai service mới | Tạo danh tính/credential riêng và chính sách cụ thể | Tái sử dụng key admin hoặc vai trò dùng chung |
| Thay đổi API, tenant hoặc dữ liệu | Đánh giá tác động lên policy, cache, export và job | Quyền cũ mở rộng phạm vi ngoài ý định |
| Nghỉ việc hoặc ngừng tích hợp | Vô hiệu hóa quyền, phiên, token và secret tương ứng | Danh tính cũ tiếp tục có khả năng truy cập |

**Review quyền định kỳ** nên dựa trên nhu cầu nhiệm vụ, người chịu trách nhiệm và bằng chứng sử dụng phù hợp. Dữ liệu “không thấy sử dụng trong 90 ngày” là tín hiệu rà soát, không tự động chứng minh quyền vô dụng trong mọi trường hợp; cần tính đến nhiệm vụ khẩn cấp và chu kỳ nghiệp vụ.

## 9. Khi các quyền cộng dồn tạo ra đường vượt kiểm soát

Một chủ thể có nhiều quyền riêng lẻ tưởng như vô hại có thể kết hợp chúng để tạo quyền cao hơn. Ví dụ:

- Có quyền sửa định nghĩa job *và* quyền cho job chạy bằng service account đặc quyền.
- Có quyền tạo token cho ứng dụng *và* quyền chỉnh scope mặc định của ứng dụng.
- Có quyền đổi owner tài nguyên *và* quyền phê duyệt yêu cầu trên tài nguyên do mình mới nhận.
- Có quyền cập nhật policy IAM *và* gán policy ấy cho chính mình.

Do đó, kiểm tra least privilege không thể chỉ cộng số quyền hoặc xét từng permission độc lập. Cần xem **đường leo thang đặc quyền (privilege escalation path)**, quyền ủy quyền, quyền thay đổi danh tính, quyền sửa chính sách và khả năng làm cho tiến trình đặc quyền thực thi thay mình.

**Ví dụ phân tách trách nhiệm:** người tạo pipeline có thể đề xuất workflow, nhưng việc thay đổi policy triển khai production phải được bảo vệ bởi quyền, kiểm tra mã hoặc phê duyệt tương ứng. Tài khoản pipeline không được phép dùng các quyền ngoài phạm vi dự án bằng cách tự thay đổi môi trường hoặc secret.

Một quyết định cấp quyền nên xem xét **hiệu ứng tổng hợp với các quyền hiện hữu**, không chỉ đánh giá quyền mới một cách riêng lẻ.

## 10. Fail securely: thiếu quyền hoặc lỗi xác minh không thành cho phép

Một số hệ thống chọn tiếp tục xử lý khi policy service lỗi để tăng tính sẵn sàng. Với thao tác cần kiểm tra quyền, cách này phá hủy ý nghĩa giới hạn quyền theo nhiệm vụ.

**Ví dụ sai:**

```ts
// SAI: lỗi kiểm tra quyền biến thành cho phép.
async function canApproveRefund(actor, refund) {
  try {
    return await policy.can(actor, "refund.approve", refund);
  } catch {
    return true;
  }
}
```

**Thiết kế đúng hơn về mặt nguyên tắc:**

```ts
async function canApproveRefund(actor, refund) {
  try {
    return (await policy.can(actor, "refund.approve", refund)) === true;
  } catch (error) {
    reportPolicyFailure(error); // Không ghi thông tin nhạy cảm
    return false;
  }
}
```

Ở production, caller cần phân biệt **từ chối do thiếu quyền** với **không thể đánh giá do lỗi hệ thống** để phản hồi/giám sát đúng (ví dụ `403` so với `503`). Nhưng cả hai trường hợp đều **không được thực thi hành động đã được bảo vệ**.

Các tình huống cần thiết kế:

- Policy không có rule phù hợp: từ chối, không tự cấp quyền mặc định.
- Không xác định được tenant hoặc owner: không bỏ điều kiện lọc tài nguyên.
- Token hết hạn, sai audience, thiếu scope: từ chối theo chính sách xác thực.
- Service account thiếu quyền DB: lỗi và cảnh báo; không tự đổi sang credential toàn quyền.
- Quyền đã bị thu hồi nhưng job còn trong queue: xác minh điều kiện thực thi còn hiệu lực, hoặc bảo vệ bởi cơ chế ủy quyền giới hạn đã được thiết kế rõ.
- Audit là điều kiện bắt buộc cho tác vụ đặc biệt: nếu audit không bảo đảm được, không tiếp tục như thể chưa có vấn đề.

Fail securely cần kết hợp với kế hoạch sẵn sàng, quy trình khôi phục và giám sát. Việc từ chối đúng khi policy lỗi có thể gây gián đoạn chức năng, nhưng đó là ràng buộc phải được xử lý ở thiết kế hạ tầng thay vì lặng lẽ bỏ xác minh quyền.

## 11. Đánh giá một quyết định kiến trúc trước triển khai

Giả sử nhóm muốn tạo service `bulk-export` để xuất toàn bộ hóa đơn phục vụ báo cáo tài chính.

**Đề xuất ban đầu:** service dùng credential DB có quyền đọc toàn bộ dữ liệu mọi tenant, ghi file vào bucket dùng chung và chia sẻ key tải trong log để đội vận hành tiện xử lý.

Thiết kế này đơn giản nhưng tạo phạm vi tác động lớn nếu service bị lỗi hoặc credential bị lộ.

### Phân tích các lựa chọn

| Hạng mục | Cấp quyền rộng | Giới hạn theo nhiệm vụ |
| --- | --- | --- |
| Danh tính | Dùng tài khoản DB admin chung | Workload identity riêng cho bulk-export |
| Dữ liệu | Đọc mọi bảng và mọi tenant | Chỉ dữ liệu báo cáo cần thiết, theo tenant/nhiệm vụ được phê duyệt |
| Hành động | Đọc, sửa, xóa tùy ý | Chỉ đọc nguồn; chỉ tạo object tại prefix cần thiết |
| Đầu vào | Client tự gửi `tenantId` và đường dẫn file | Server xác minh phạm vi tenant; định danh object phát sinh từ service |
| Thời hạn | Credential tĩnh lâu dài | Credential ngắn hạn và quyền gắn với lần xuất khi khả thi |
| Đường xuất | Bucket/link có phạm vi rộng | Bucket riêng tư, object gắn tenant, link tải giới hạn thời hạn và quyền |
| Quan sát | Log toàn bộ dữ liệu, URL | Audit actor, mục đích, loại dữ liệu, object ID; bảo vệ secret |

Mọi phương án có đánh đổi vận hành. Ví dụ, tạo identity/role riêng tốn công quản lý, còn kiểm tra quyền theo từng tenant làm tăng số bước. Tuy nhiên, **hạn chế quyền ở nguồn** thường giảm đáng kể tác động khi dịch vụ xuất bị khai thác.

### Một ADR ngắn nên ghi

1. Nhiệm vụ cụ thể và loại dữ liệu thật sự phải xử lý.
2. Danh tính nào yêu cầu/duyệt/xử lý, và ranh giới tin cậy nào được vượt qua.
3. Quyền tối thiểu theo **action + resource + condition + duration**.
4. Cơ chế thực thi: policy ở service, quyền IAM/DB, kiểm soát mạng, bucket và cache.
5. Đường ngoại lệ/bypass (quản trị, job nền, migration, truy cập trực tiếp).
6. Trường hợp lỗi, cách thu hồi, audit và chi phí vận hành.
7. Tiêu chí kiểm thử chứng minh quyền vừa đủ cho tác vụ hợp lệ và từ chối yêu cầu vượt phạm vi.

## 12. Xác minh least privilege bằng kiểm thử

Một policy tốt phải hỗ trợ nhiệm vụ hợp lệ nhưng từ chối các quyền ngoài nhiệm vụ. Chỉ kiểm tra “API thành công với admin” không chứng minh thiết kế đã an toàn.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Nhân viên support tạo yêu cầu hoàn tiền cho đơn mình được giao | Được phép nếu đúng trạng thái và hạn mức |
| Support cố phê duyệt hoặc thực hiện hoàn tiền | Bị từ chối; không phát sinh giao dịch |
| Approver phê duyệt yêu cầu do chính mình tạo khi chính sách tách nhiệm vụ | Bị từ chối |
| Approver phê duyệt vượt hạn mức | Bị từ chối hoặc chuyển đúng quy trình phê duyệt cao hơn |
| Người dùng A cố đọc đơn hàng tenant B bằng ID biết trước | Không trả dữ liệu tenant B |
| Quyền cấp theo ticket đã hết hạn | Không tiếp tục cấp quyền trên ticket đó |
| Worker nhận message tự khai `approved: true` nhưng trạng thái nguồn chưa duyệt | Không thực hiện hoàn tiền |
| Worker thử truy cập bảng DB ngoài nhiệm vụ | DB/IAM từ chối |
| Policy service lỗi hoặc không xác định được quyền | Hành động không được thực hiện |
| Quyền bị thu hồi trong khi job đang chờ | Job không được vượt qua chính sách hiệu lực khi xử lý |
| Tài khoản xuất báo cáo thử `DELETE` bảng giao dịch | Quyền DB từ chối |
| Service nhận token đúng chữ ký nhưng sai `audience` hoặc `scope` | Bị từ chối trước khi xử lý chức năng cần quyền |

### Tiêu chí chấp nhận mẫu

```gherkin
Scenario: Nhân viên hỗ trợ chỉ tạo yêu cầu, không tự thực hiện hoàn tiền
  Given nhân viên S thuộc tenant A và được giao ticket T cho đơn hàng O
  When S yêu cầu hoàn tiền hợp lệ đối với O
  Then hệ thống chỉ tạo yêu cầu ở trạng thái chờ phê duyệt
  And chưa gọi thực hiện chuyển tiền

Scenario: Phê duyệt không được vượt quyền
  Given nhân viên S có quyền refund.request nhưng không có refund.approve
  When S gửi request phê duyệt yêu cầu do S tạo
  Then hệ thống từ chối
  And trạng thái yêu cầu hoàn tiền không đổi

Scenario: Thu hồi quyền tạm
  Given người dùng M được cấp refund.approve đến thời điểm T
  When M cố phê duyệt sau thời điểm T
  Then hệ thống từ chối
  And không ghi nhận phê duyệt hợp lệ

Scenario: Thiếu dịch vụ phân quyền
  Given policy service không thể đưa ra quyết định
  When một tác vụ cần refund.execute được thực thi
  Then không có giao dịch hoàn tiền mới
  And lỗi được ghi nhận theo chính sách vận hành
```

Khi kiểm thử, xác minh **không có tác dụng phụ**: không cập nhật trạng thái, không phát sinh lệnh gửi bên ngoài, không ghi dữ liệu khác tenant. Đồng thời kiểm tra các đường đi không qua UI như batch, API nội bộ và worker hàng đợi.

## 13. Những ngộ nhận cần tránh

**“Một tài khoản không phải admin là đã tối thiểu quyền.”** Tên vai trò không chứng minh phạm vi thực tế. Một role `viewer` có thể vẫn đọc toàn bộ dữ liệu khách hàng hoặc bí mật nội bộ.

**“Có quyền đọc thì đọc được mọi dữ liệu.”** Quyền đọc cũng cần giới hạn theo tài nguyên, tenant, cột dữ liệu, thời gian và mục đích nghiệp vụ.

**“Đã dùng RBAC thì không cần kiểm tra quan hệ với tài nguyên.”** Role cho biết năng lực chung; quy tắc sở hữu, tenant, hạn mức và trạng thái có thể đòi đánh giá thêm.

**“Có mTLS nên service được gọi mọi API nội bộ.”** mTLS giúp xác thực peer và bảo vệ kênh. Quyền với endpoint hoặc tài nguyên vẫn phải được giới hạn theo nhiệm vụ.

**“Tài khoản service dùng một lần có thể cấp quyền rộng.”** Một job tạm thời vẫn có thể lỗi, bị chiếm quyền hoặc rò credential. Quyền cần tối thiểu và có hiệu lực đúng khoảng thời gian cần thiết.

**“Thêm nhiều bước phê duyệt là đủ.”** Nếu người phê duyệt đồng thời có thể tự nâng quyền, giả mạo bằng chứng hoặc tự thực thi ngoài quy trình, nhiều checkbox không tạo ra tách nhiệm vụ thực chất.

**“Cấp quyền rộng để tránh lỗi vận hành.”** Cách này có thể che giấu thiết kế thiếu quyền và tạo khả năng leo thang nghiêm trọng. Khi chức năng hợp lệ bị từ chối, cần bổ sung chính xác quyền còn thiếu, kiểm thử và quản lý theo chính sách.

## 14. Bài tập tình huống

### Tình huống A — Dịch vụ tạo thumbnail

Một worker chỉ đọc ảnh từ bucket upload và ghi ảnh kích thước nhỏ sang bucket thumbnail. Nhóm đề xuất cấp quyền quản trị toàn bộ object storage để tránh lỗi permission.

*Gợi ý:* xác định thao tác đọc và ghi cần thiết trên đúng bucket/prefix, sử dụng workload identity riêng; giới hạn quyền list/delete, không cần truy cập bucket khác và kiểm tra đường egress.

### Tình huống B — Nhân viên chuyển bộ phận

Một nhân viên từ nhóm hỗ trợ sang tài chính. Hệ thống cấp role mới nhưng giữ nguyên mọi role hỗ trợ trước đó.

*Gợi ý:* thực hiện review và thu hồi các quyền không còn phục vụ nhiệm vụ; kiểm tra quyền theo ticket, token còn hiệu lực và các vai trò cộng dồn có thể tạo ra đường leo thang đặc quyền.

### Tình huống C — API duyệt hoàn tiền

Người dùng có `refund.approve` gửi yêu cầu duyệt hoàn tiền của tenant khác, với số tiền gấp mười lần hạn mức.

*Gợi ý:* chỉ có permission name chưa đủ. Kiểm tra tenant, quan hệ với yêu cầu, hạn mức, trạng thái và tách nhiệm vụ; xử lý từ chối an toàn, không tạo tác dụng phụ.

### Tình huống D — Truy cập khẩn cấp production

Đội vận hành cần sửa cấu hình production trong một sự cố ngắn, nhưng tài khoản hiện tại không có quyền.

*Gợi ý:* thiết kế quyền JIT/break-glass có chủ sở hữu, scope, thời hạn, audit và thu hồi; không cấp vĩnh viễn vai trò quản trị cao nhất cho mọi người.

### Tình huống E — Pipeline có thể nâng quyền

Một CI job không được sửa policy IAM nhưng lại có quyền chỉnh cấu hình service chạy bằng role quản trị và trigger triển khai role đó.

*Gợi ý:* đánh giá hiệu ứng kết hợp các quyền, xem khả năng tạo đường thực thi gián tiếp với đặc quyền cao. Bảo vệ quyền chỉnh workload identity, định nghĩa job và deployment; cần giới hạn ở quyền thực sự phục vụ pipeline.

## 15. Checklist thiết kế trước khi triển khai

1. Nhiệm vụ nghiệp vụ được mô tả cụ thể hay chỉ dùng một vai trò chung như `operator`/`admin`?
2. Đã liệt kê **principal, action, resource, condition, duration** cho mỗi quyền quan trọng chưa?
3. Quyền có được tách theo tenant, tài nguyên, thao tác, môi trường và loại dữ liệu cần thiết không?
4. Có ai được cấp quyền phê duyệt và thực hiện cùng một giao dịch trái chính sách tách nhiệm vụ không?
5. Danh tính người dùng, dịch vụ, job và pipeline có được phân biệt và quản lý credential phù hợp không?
6. Những đường như API nội bộ, queue, database, cache, object storage và migration có kiểm soát tương ứng không?
7. Khi thiếu rule, thiếu context, timeout hoặc token hết hạn, thao tác cần quyền có bị từ chối không?
8. Quyền tạm thời, quyền ngoại lệ và quyền sau khi chuyển vị trí có được thu hồi đúng lúc không?
9. Quyền mới kết hợp với quyền cũ có thể gây leo thang gián tiếp không?
10. Có test thực sự chứng minh **nhiệm vụ được phép hoạt động** và **nhiệm vụ ngoài phạm vi bị từ chối mà không có tác dụng phụ** không?

## Ghi nhớ

- **Least privilege theo nhiệm vụ** là cấp đúng khả năng cần thiết cho công việc: **ai**, **làm gì**, **trên tài nguyên nào**, **trong điều kiện gì**, **bao lâu**.
- RBAC là một công cụ; khi nhiệm vụ phụ thuộc vào tenant, owner, hạn mức hoặc trạng thái, cần kết hợp kiểm soát theo thuộc tính và quan hệ thích hợp.
- Quyền của **service, worker, pipeline và tài khoản database** cũng phải tối thiểu; phân quyền ở giao diện không bảo vệ được các đường truy cập trực tiếp.
- Quyền chỉ nên tồn tại khi còn nhu cầu; cần quản lý **cấp quyền, sử dụng, rà soát, hết hạn và thu hồi**.
- Khi không thể xác minh quyền, **không cho phép hành động nhạy cảm**. Phòng vệ chiều sâu ở service, data và hạ tầng giúp hạn chế tác động nếu một kiểm tra bị bỏ sót.

Trước khi chấp thuận một quyền mới, hãy hỏi: **“Nếu danh tính này bị chiếm quyền ngay hôm nay, kẻ tấn công có thể làm gì ngoài nhiệm vụ mà chúng ta vừa giao?”** Những khả năng dư thừa trong câu trả lời là điểm xuất phát để thu hẹp quyền ở ngay giai đoạn thiết kế.
