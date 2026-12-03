# Separation of duties là gì?

Hãy tưởng tượng một hệ thống thanh toán nội bộ cho phép cùng một nhân viên **tạo yêu cầu chuyển tiền, phê duyệt yêu cầu đó và thực hiện lệnh chuyển tiền**. Ngay cả khi nhân viên này có tài khoản hợp lệ, đã đăng nhập bằng xác thực đa yếu tố và ứng dụng không có lỗi lập trình rõ ràng, hệ thống vẫn có rủi ro: một người có thể tự tạo rồi tự hợp thức hóa giao dịch gian lận, hoặc một tài khoản bị chiếm quyền có thể điều khiển toàn bộ quy trình.

**Separation of duties (SoD, phân tách nhiệm vụ)** là nguyên tắc thiết kế **chia các bước có khả năng xung đột hoặc quyền lực lớn trong cùng một quy trình cho những chủ thể hoặc vai trò độc lập phù hợp**, để không một chủ thể đơn lẻ có thể tự ý hoàn tất toàn bộ hành vi nhạy cảm. SoD giúp ngăn hành vi sai trái, giảm khả năng gian lận, hạn chế thiệt hại khi danh tính bị xâm nhập và tăng cơ hội phát hiện sai sót.

Trong học phần *Secure Design Principles*, SoD kết hợp với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**. Để thiết kế SoD hiệu quả, cần nhận diện **ranh giới tin cậy** giữa người đề xuất, người kiểm tra, dịch vụ thực thi và dữ liệu; giảm những đường có thể bỏ qua phê duyệt; đồng thời đánh giá rủi ro từ giai đoạn kiến trúc.

## 1. Tại sao cần phân tách nhiệm vụ?

Một quy trình nhạy cảm thường có nhiều bước khác nhau. Ví dụ quy trình hoàn tiền:

1. Nhân viên hỗ trợ **đề xuất** hoàn tiền cho đơn hàng.
2. Người có thẩm quyền **kiểm tra và phê duyệt** số tiền, lý do và bằng chứng.
3. Dịch vụ thanh toán **thực thi** hoàn tiền đúng theo nội dung đã phê duyệt.
4. Bộ phận có nhiệm vụ độc lập **đối soát hoặc kiểm toán** giao dịch.

Nếu một chủ thể có thể vừa tạo, vừa duyệt, vừa thực hiện và xóa dấu vết giao dịch, các lớp xác thực kỹ thuật không đủ để bảo vệ quy trình.

SoD mang lại những tác dụng khác nhau:

| Mục tiêu | SoD hỗ trợ bằng cách nào? | Ví dụ |
| --- | --- | --- |
| Ngăn gian lận | Không để người hưởng lợi hoặc người đề xuất tự xác nhận tính hợp lệ của yêu cầu | Người tạo lệnh chi không được tự duyệt lệnh đó |
| Giảm lỗi vô ý | Người thứ hai kiểm tra một quyết định có tác động lớn | Kỹ sư khác review thay đổi cấu hình firewall |
| Giới hạn tác động khi một tài khoản bị chiếm | Một tài khoản bị lộ không đủ quyền hoàn thành toàn bộ chuỗi hành động | Mất tài khoản yêu cầu vẫn chưa đủ để triển khai production |
| Tăng truy vết | Mỗi bước gắn với danh tính và bằng chứng riêng | Audit ai tạo, ai duyệt và ai thực thi thay đổi |
| Phân định trách nhiệm | Có người chịu trách nhiệm riêng cho việc đề xuất, chấp thuận, vận hành và kiểm toán | Chủ sở hữu sản phẩm duyệt phạm vi; đội vận hành thực thi |

**Giới hạn quan trọng:** SoD không bảo đảm tuyệt đối rằng hành vi gian lận không thể xảy ra. Hai người có thể thông đồng, một người có thể chiếm nhiều tài khoản, hoặc tài khoản quản trị quá rộng có thể bỏ qua kiểm soát. Vì vậy cần kết hợp SoD với xác minh danh tính, quyền tối thiểu, quản lý vòng đời quyền, kiểm soát kỹ thuật và audit.

## 2. SoD khác gì least privilege và dual control?

Ba khái niệm có liên quan nhưng không đồng nghĩa.

- **Least privilege (đặc quyền tối thiểu):** mỗi chủ thể chỉ có quyền cần thiết để hoàn thành nhiệm vụ. Ví dụ nhân viên hỗ trợ có quyền `refund.request` mà không có `refund.execute`.
- **Separation of duties:** các bước **xung đột lợi ích hoặc rủi ro** không được do cùng chủ thể tự hoàn tất trong quy trình cần kiểm soát. Ví dụ người tạo yêu cầu không được duyệt chính yêu cầu ấy.
- **Dual control / two-person rule (kiểm soát hai người):** một thao tác nhạy cảm cần sự tham gia hoặc phê duyệt của hai người độc lập theo quy tắc được định nghĩa. Đây là một cách hiện thực SoD ở những điểm cần đồng thuận.

Hai danh tính khác nhau trong log chưa đủ để chứng minh hai người độc lập nếu cùng một người có thể dùng cả hai tài khoản. Ngược lại, một tổ chức nhỏ có thể cho phép một người đảm nhiệm cả vai trò *người tạo* và *người duyệt* đối với **các giao dịch khác nhau**, nhưng cấm người đó tự duyệt giao dịch mình tạo. Việc này dẫn tới hai mô hình SoD quan trọng.

### 2.1. Static separation of duties (SSD)

**SSD** ngăn một chủ thể được gán đồng thời các vai trò hoặc nhóm quyền được xác định là xung đột, dù chưa có giao dịch cụ thể nào.

Ví dụ:

- Người được cấp vai trò `payment_admin` không được đồng thời giữ vai trò `payment_auditor` có quyền phê chuẩn tính hợp lệ của chính thay đổi quản trị ấy.
- Danh tính vận hành production không đồng thời có quyền thay đổi chính sách kiểm toán và xóa audit log.
- Người có quyền cấu hình quy tắc phê duyệt không được một mình tự cấp quyền duyệt ngoài hạn mức.

SSD thường được thực thi trong **quy trình cấp role, IAM và quản lý danh tính**. Ưu điểm là không tạo tổ hợp quyền xung đột ngay từ đầu; nhược điểm là có thể kém linh hoạt nếu nhiều người cần luân phiên làm các nhiệm vụ hợp lệ.

### 2.2. Dynamic separation of duties (DSD)

**DSD** cho phép một người có thể mang nhiều vai trò, nhưng cấm **dùng các quyền xung đột trong cùng một giao dịch, phiên hoặc phạm vi nghiệp vụ cụ thể**.

Ví dụ:

- Chị Lan có thể tạo yêu cầu hoàn tiền cho đơn hàng A và phê duyệt yêu cầu do đồng nghiệp tạo cho đơn hàng B.
- Chị Lan **không thể phê duyệt chính yêu cầu mà chị đã tạo**, dù tài khoản của chị có đủ cả hai permission `refund.request` và `refund.approve`.

DSD cần kiểm tra dữ liệu trạng thái như `createdBy`, `approvedBy`, tài nguyên, tenant, nội dung được duyệt và ngữ cảnh hiện tại. Đơn thuần kiểm tra “tài khoản có role approver không?” sẽ bỏ sót nguyên tắc này.

| Tiêu chí | Static SoD | Dynamic SoD |
| --- | --- | --- |
| Điểm áp dụng | Khi cấp vai trò/quyền | Khi thực thi bước nghiệp vụ cụ thể |
| Câu hỏi | “Một người có được giữ đồng thời hai quyền này không?” | “Người này có được thực hiện bước này trên giao dịch này không?” |
| Ví dụ | Không cấp đồng thời quyền quản trị và quyền kiểm toán xung đột | Không tự duyệt yêu cầu đã tạo |
| Ưu điểm | Giảm tổ hợp quyền nguy hiểm từ nguồn | Linh hoạt khi người dùng đảm nhiệm nhiều nhiệm vụ |
| Rủi ro còn lại | Lỗi workflow; nhiều danh tính của một người | Thiếu dữ liệu người tạo, bypass ở endpoint phụ, thay đổi giao dịch sau duyệt |

SSD và DSD có thể dùng cùng nhau: cấm một số quyền đặc biệt xung đột ở cấp IAM và tiếp tục cấm tự phê duyệt ở cấp giao dịch.

## 3. “Độc lập” phải được xác định theo đúng rủi ro

Một thiết kế SoD dễ thất bại khi hai bước có tên khác nhau nhưng **vẫn do cùng quyền kiểm soát**.

Ví dụ sai:

```text
Người tạo yêu cầu: account-A
Người phê duyệt:  account-B
Cả hai account do cùng một nhân viên kiểm soát
=> Có hai tài khoản, nhưng chưa có sự độc lập cần thiết
```

Những chiều độc lập phải xem xét:

1. **Danh tính con người:** người tạo và người duyệt có phải là hai cá nhân đủ điều kiện khác nhau không? Có tài khoản dùng chung hoặc cơ chế impersonation làm mất khả năng phân biệt không?
2. **Quyền và vai trò:** người duyệt có quyền duyệt trên đúng loại giao dịch, tenant, số tiền và môi trường không? Người tạo có thể tự nâng quyền duyệt không?
3. **Nguồn xác thực:** thông tin `approvedBy` có được ghi từ principal đáng tin phía máy chủ không, hay client/queue có thể tự gửi chuỗi bất kỳ?
4. **Kiểm soát hạ tầng:** người tạo có thể thay đổi mã thực thi, workflow, policy IAM hoặc dữ liệu phê duyệt để bypass bước duyệt không?
5. **Kiểm soát bằng chứng:** người duyệt có thể xem dữ liệu gốc bất biến đủ để đánh giá, hay chỉ thấy nội dung do người tạo có thể sửa sau khi duyệt?
6. **Khả năng kiểm toán:** có thể sửa hoặc xóa log phê duyệt mà không để lại dấu vết không?

Không phải quy trình nào cũng cần hai phòng ban khác nhau. Mức độc lập cần được xác định bởi **mối đe dọa và hậu quả**, thay vì chỉ đếm số chữ ký. Khi có thể gian lận thông qua nhiều tài khoản của cùng một người, hệ thống cần quản trị danh tính và chính sách đối chiếu người thực, đồng thời tránh tự suy diễn từ địa chỉ email hoặc tên hiển thị.

## 4. Ví dụ xuyên suốt: maker–checker trong hệ thống thanh toán

Mô hình **maker–checker** gồm *maker* tạo hoặc đề xuất yêu cầu và *checker* độc lập xem xét để chấp thuận. Sau đó một thành phần thực thi theo đúng quyết định đã được phê duyệt.

Một yêu cầu thanh toán có thể gồm:

```json
{
  "requestId": "pay_8412",
  "tenantId": "org_A",
  "beneficiaryId": "vendor_17",
  "amountMinor": 1250000,
  "currency": "VND",
  "purpose": "Thanh toán hóa đơn tháng 11",
  "status": "PENDING_APPROVAL",
  "createdBy": "user_101",
  "version": 1
}
```

`amountMinor` dùng đơn vị nhỏ nhất hoặc đơn vị tiền được quy định thống nhất trong hệ thống; với VND có thể lưu số tiền nguyên theo quy tắc nghiệp vụ. Dữ liệu cần được xác minh tại server trước khi ghi. Những trường như `tenantId`, `status` và `createdBy` phải được lấy hoặc xác nhận từ nguồn đáng tin, không chấp nhận trực tiếp giá trị client tự gán.

### 4.1. Luồng được kiểm soát

```mermaid
flowchart TD
    U[Maker tạo yêu cầu] --> V{Dữ liệu và quyền tạo hợp lệ?}
    V -->|Không| X[Từ chối]
    V -->|Có| P[Đóng băng nội dung chờ duyệt]
    P --> C[Checker xem nội dung và bằng chứng]
    C --> A{Đủ quyền và khác người tạo?}
    A -->|Không| X
    A -->|Có| B{Nội dung còn nguyên và trong hạn mức?}
    B -->|Không| X
    B -->|Có| D[Ghi quyết định phê duyệt]
    D --> E[Worker xác minh quyết định còn hiệu lực]
    E -->|Hợp lệ| F[Thực thi bằng quyền giới hạn]
    E -->|Không hợp lệ| X
    F --> G[Đối soát và audit]
```

Điểm quan trọng là **độc lập trên cùng một đối tượng giao dịch**, không chỉ “có hai thao tác trên giao diện”.

### 4.2. Quy tắc nghiệp vụ cần thiết kế trước

- **Quyền tạo:** maker chỉ được tạo yêu cầu cho tenant và nguồn tiền thuộc quyền, với các trường hợp hợp lệ.
- **Quyền duyệt:** checker có permission `payment.approve` trong phạm vi tenant, loại giao dịch và hạn mức thích hợp.
- **Không tự duyệt:** principal của checker phải đại diện cho người độc lập với người tạo; chính sách có thể cần đối chiếu danh tính gốc khi có ủy quyền hoặc impersonation.
- **Nội dung được duyệt là nội dung sẽ thực thi:** người nhận, số tiền, loại tiền, nguồn tiền và điều kiện phải được khóa hoặc gắn với phiên bản/digest bất biến.
- **Trạng thái chặt chẽ:** chỉ trạng thái `PENDING_APPROVAL` được duyệt; một yêu cầu không thể được duyệt hoặc thực hiện nhiều lần ngoài quy tắc đã định.
- **Quyền thực thi:** worker chỉ nhận và thực hiện những yêu cầu đã được phê duyệt hợp lệ; không được nhận một payload tự khai `approved: true` để bỏ qua bước kiểm tra.
- **Theo dõi và thu hồi:** ghi audit theo người tạo, người duyệt, thời gian, phiên bản và kết quả; có cơ chế hủy hoặc thu hồi khi chưa thực thi, tùy chính sách.

### 4.3. Trạng thái bảo vệ bất biến SoD

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Maker gửi yêu cầu hợp lệ
    Pending --> Rejected: Checker từ chối
    Pending --> Approved: Checker độc lập duyệt
    Pending --> Cancelled: Hủy theo quyền
    Approved --> Executing: Worker nhận việc hợp lệ
    Executing --> Completed: Đối tác xác nhận
    Executing --> NeedsReconciliation: Kết quả chưa xác định
    NeedsReconciliation --> Completed: Đối soát xác nhận đã hoàn tất
    NeedsReconciliation --> Failed: Đối soát xác nhận thất bại
    Approved --> Cancelled: Hủy trước khi thực thi theo chính sách
```

Từ `Approved` đến `Executing` phải có kiểm soát trạng thái và chống xử lý trùng. Nếu đối tác thanh toán timeout, **không tự suy ra giao dịch chưa thực hiện để gửi lặp vô hạn**. Cần idempotency key, đối soát và cơ chế nhất quán thích hợp.

Nếu maker sửa số tiền sau khi checker đã duyệt, bản phê duyệt phải mất hiệu lực hoặc gắn với phiên bản cũ, không tự áp dụng cho số tiền mới. Đây là điều kiện cốt lõi để tránh “phê duyệt một thứ, thực hiện một thứ khác”.

## 5. Hiện thực SoD ở backend, không chỉ qua giao diện

Một lỗi phổ biến là UI không hiển thị nút “Duyệt” cho maker, nhưng API vẫn cho maker gọi trực tiếp `POST /payments/:id/approve`. Một lỗi khác là chỉ so sánh `req.body.approvedBy !== req.body.createdBy`: cả hai giá trị có thể do client điều khiển.

Ví dụ TypeScript dưới đây là **pseudocode minh họa hợp đồng bảo mật**; các thành phần xác thực, policy, transaction và audit cần được triển khai, kiểm thử theo nền tảng thực tế:

```ts
async function approvePayment(req, res) {
  const reviewer = requireAuthenticatedPrincipal(req);
  const paymentId = parsePaymentId(req.params.id);
  if (!paymentId) return res.sendStatus(400);

  const result = await paymentService.approveAtomically({
    paymentId,
    reviewer,
    evaluate: async (payment, tx) => {
      // payment phải được đọc từ kho dữ liệu đáng tin,
      // trong cùng transaction/cơ chế concurrency phù hợp.
      if (payment.status !== "PENDING_APPROVAL") {
        return { allow: false, reason: "INVALID_STATE" };
      }

      // So sánh danh tính gốc của người thật theo chính sách;
      // không so sánh tên hiển thị hoặc ID do client gửi.
      if (sameHumanPrincipal(reviewer, payment.createdBy)) {
        return { allow: false, reason: "SELF_APPROVAL" };
      }

      const decision = await policy.can({
        principal: reviewer,
        action: "payment.approve",
        resource: payment,
        context: {
          tenantId: payment.tenantId,
          amountMinor: payment.amountMinor,
          currency: payment.currency
        }
      });

      if (decision !== true) {
        return { allow: false, reason: "NOT_AUTHORIZED" };
      }

      // Ghi APPROVED gắn với version hoặc digest bất biến
      // và audit theo cơ chế atomic/durable được thiết kế.
      return { allow: true };
    }
  });

  if (!result.approved) return res.sendStatus(result.httpStatus);
  return res.status(200).json({ status: "APPROVED" });
}
```

Trong ví dụ này:

1. `requireAuthenticatedPrincipal` lấy danh tính đã xác minh phía server, không tin header vai trò từ Internet.
2. `sameHumanPrincipal` cần dữ liệu danh tính đáng tin. Nếu hệ thống hỗ trợ tài khoản ủy quyền/impersonation, nó phải xét người thực có quyền điều khiển; chỉ so sánh chuỗi ID account không đủ.
3. `paymentService.approveAtomically` là hợp đồng trừu tượng: implementation cần khóa/kiểm tra version, đánh giá điều kiện nhất quán và ghi quyết định một cách bền vững, tránh hai request đồng thời duyệt sai.
4. Chính sách duyệt phải xét **tenant, hạn mức, quan hệ với giao dịch, loại thanh toán và những điều kiện khác** theo đặc tả. Khác người tạo chưa đồng nghĩa được phép.
5. Khi policy service timeout hoặc trả trạng thái không xác định, kết quả phải **không duyệt**. Phản hồi lỗi vận hành có thể khác với từ chối thiếu quyền, nhưng không được chuyển sang cho phép.
6. Audit cần lưu actor thật, request ID, version nội dung và quyết định. Không để API nghiệp vụ tự ghi `approvedBy` bằng đầu vào từ client.

Ví dụ nêu kiến trúc, chưa phải mã có thể chạy độc lập; trong triển khai thật cần định nghĩa transaction boundary, kiểm soát race condition, phân quyền các API khác và chính sách xử lý lỗi.

## 6. SoD phải kéo dài tới bước thực thi và lưu trữ

Nếu API duyệt được bảo vệ nhưng worker nhận message có trường `approved: true` rồi tự chuyển tiền, nhà phát triển đã tạo **đường bypass**. Nếu database cho phép service tạo yêu cầu tự sửa `status` sang `APPROVED` mà không kiểm soát, bước duyệt cũng có thể bị bỏ qua.

Có thể phân lớp trách nhiệm như sau:

| Lớp | Bảo vệ cần thiết | Nếu thiếu, rủi ro gì? |
| --- | --- | --- |
| **Edge** | Xác thực tuyến vào theo kiến trúc, rate limit, ngăn endpoint quản trị bị mở tùy tiện | Người lạ hoặc request giả có thể tiếp cận chức năng nhạy cảm |
| **Service tạo yêu cầu** | Xác minh người tạo, quyền tạo và phạm vi tenant; lưu trạng thái chờ duyệt | Yêu cầu trái phép được tạo hoặc người tạo tự định trạng thái |
| **Service phê duyệt** | Kiểm tra checker, điều kiện độc lập, hạn mức, phiên bản nội dung | Tự duyệt, duyệt vượt hạn mức, thay nội dung sau duyệt |
| **Service thực thi** | Chỉ xử lý bản ghi đã được phê duyệt hợp lệ, xác minh dữ liệu bất biến và idempotency | Message giả hoặc xử lý trùng dẫn đến giao dịch trái phép |
| **Database / storage** | Role riêng theo thao tác, ràng buộc trạng thái/transaction thích hợp, bảo vệ bản ghi audit | Một credential rộng sửa thẳng trạng thái, lịch sử hoặc dữ liệu nguồn |
| **Vận hành / CI-CD** | Quyền sửa policy, sửa code workflow và quyền chạy production được quản lý tương ứng | Người tạo tự bypass SoD bằng thay đổi hệ thống |

SoD dựa vào **nguồn quyết định đáng tin**. Nếu tất cả dịch vụ dùng cùng tài khoản database siêu quyền có thể chỉnh cả phê duyệt lẫn audit, kiểm soát nghiệp vụ sẽ yếu khi service bị chiếm quyền. Tách vai trò kỹ thuật và dùng quyền IAM/DB tối thiểu giúp giảm hậu quả; tuy nhiên các giới hạn DB phải được kiểm thử theo truy cập thật của từng service.

### Sơ đồ ranh giới tin cậy

```mermaid
sequenceDiagram
    participant M as Maker
    participant A as API
    participant DB as Kho dữ liệu
    participant C as Checker
    participant W as Worker
    participant P as Đối tác thanh toán
    M->>A: Tạo yêu cầu với danh tính xác thực
    A->>DB: Lưu Pending và createdBy phía server
    C->>A: Yêu cầu duyệt
    A->>DB: Đọc bản ghi + version + createdBy
    A->>A: Kiểm tra người duyệt khác người tạo, đúng quyền
    A->>DB: Ghi phê duyệt nguyên tử theo version
    DB-->>W: Công việc đã được phê duyệt
    W->>DB: Xác minh bản ghi được duyệt còn hợp lệ
    W->>P: Gửi lệnh bằng credential giới hạn + idempotency
    P-->>W: Kết quả
    W->>DB: Đối soát trạng thái, lưu audit
```

Hàng đợi, scheduler và job vận hành không nằm mặc nhiên trong cùng ranh giới tin cậy với browser hay API. Worker phải xác minh nguồn công việc và trạng thái từ dữ liệu đáng tin; không coi payload queue là bằng chứng đủ để cấp quyền.

## 7. Những nơi SoD xuất hiện trong kỹ thuật phần mềm

SoD không chỉ dành cho kế toán hoặc giao dịch tiền. Nhiều quy trình kỹ thuật có những quyền xung đột cần phân chia.

### 7.1. Review mã nguồn và triển khai production

Một người có thể tạo thay đổi mã; người có quyền review xác nhận ảnh hưởng; hệ thống CI kiểm tra build, test và policy; tiến trình triển khai thực thi bằng credential giới hạn.

Ví dụ kiểm soát:

- Quy tắc branch protection yêu cầu reviewer đủ điều kiện **khác người tạo thay đổi**, khi rủi ro thay đổi đòi kiểm tra độc lập.
- Người có quyền sửa workflow CI hoặc thiết lập branch protection không được tự âm thầm vô hiệu hóa mọi gate rồi deploy.
- Credential triển khai chỉ có quyền đúng ứng dụng/môi trường; pipeline build không mặc định có quyền chỉnh chính sách IAM toàn tổ chức.
- Các thay đổi nhạy cảm như IAM, secrets hoặc bảo mật mạng có cơ chế kiểm tra đúng chuyên môn và audit.

**Cần lưu ý:** một PR được hai người nhấn Approve chưa đủ nếu người tạo vẫn có thể push thêm commit chưa được review trước khi merge. Phê duyệt phải gắn với **đúng phiên bản nội dung**, và hệ thống cần bảo đảm quy tắc không bị bỏ qua.

### 7.2. Quản lý quyền và danh tính

Người đề xuất cấp quyền quản trị có thể khác người phê duyệt; công cụ IAM thực thi theo yêu cầu đã phê duyệt. Người quản trị danh tính không nên một mình sửa chính sách, tự cấp vai trò cao nhất, dùng quyền đó và xóa audit.

Tùy tổ chức, có thể áp dụng:

- Quy trình yêu cầu và phê duyệt nâng quyền.
- Thời hạn cho quyền đặc biệt (just-in-time access).
- Phê duyệt độc lập cho quyền có thể sửa chính sách hoặc tạo credential.
- Theo dõi ai yêu cầu, ai duyệt, ai cấp, ai đã sử dụng và khi nào thu hồi.

### 7.3. Thay đổi dữ liệu và cấu hình

Tác vụ sửa hàng loạt trạng thái đơn hàng, xóa dữ liệu, thay đổi cấu hình bảo mật hoặc chuyển khóa mã hóa có thể cần người lập kế hoạch và người kiểm tra riêng. Những yếu tố cần review không chỉ là code, mà còn là **phạm vi dữ liệu, điều kiện lựa chọn, kế hoạch khôi phục và tác động lên người dùng**.

### 7.4. Kiểm toán và đối soát

Người thực thi giao dịch hoặc thay đổi không nên là người duy nhất có thể xác nhận dữ liệu đối soát và xóa dấu vết. Audit cần quyền đọc phù hợp, khả năng kiểm tra chứng cứ độc lập và kiểm soát sửa/xóa log. Tách trách nhiệm quản trị log với trách nhiệm tạo hoạt động nhạy cảm giúp tăng khả năng phát hiện sai sót.

## 8. SoD trong hệ thống nhỏ và các ngoại lệ khẩn cấp

Một tổ chức nhỏ đôi khi không đủ người để phân vai tuyệt đối. Điều đó không có nghĩa mặc nhiên bỏ kiểm soát. Có thể thiết kế **biện pháp bù trừ (compensating controls)** phù hợp rủi ro:

- Chỉ yêu cầu hai người đối với giao dịch vượt ngưỡng, thay đổi production hoặc quyền đặc biệt; hành động thường ngày vẫn dùng phân quyền tối thiểu.
- Với một số thao tác có hậu quả thấp, cho phép một người thực hiện nhưng bắt buộc audit, cảnh báo và hậu kiểm độc lập.
- Dùng quyền tạm có thời hạn cho người trực xử lý sự cố, kèm lưu lý do, ticket, ghi nhận phiên và rà soát sau đó.
- Hạn chế kỹ thuật khả năng thay đổi quy tắc duyệt hoặc xóa audit của người trực tiếp thao tác.

**Break-glass** là quy trình truy cập khẩn cấp có kiểm soát khi hệ thống phê duyệt bình thường không khả dụng. Nó cần giới hạn chủ thể, tài nguyên, thời gian, lý do, giám sát và hậu kiểm. Không nên thiết kế tài khoản “khẩn cấp” có quyền vô hạn sử dụng thường xuyên hoặc không truy vết.

Sự chấp nhận ngoại lệ phải có **người chịu trách nhiệm và phạm vi rõ ràng**. Một nút “Bỏ qua phê duyệt” cho mọi người dùng là một đường bypass, không phải quy trình khẩn cấp đúng nghĩa.

## 9. Các cách triển khai sai thường gặp

| Sai lầm | Vì sao không đạt SoD? | Cách sửa ở cấp thiết kế |
| --- | --- | --- |
| Maker không thấy nút Duyệt trên UI | API vẫn có thể được gọi trực tiếp | Kiểm tra độc lập, quyền và trạng thái tại backend |
| Chỉ kiểm tra hai role khác nhau | Một người có thể sở hữu cả hai role hoặc hai tài khoản | Kiểm tra chủ thể thực, quan hệ với giao dịch, quy tắc cấp quyền |
| Dùng `approvedBy` từ request | Client có thể giả mạo danh tính người duyệt | Ghi actor từ principal đã được server xác minh |
| Duyệt rồi cho maker sửa số tiền | Nội dung thực thi không còn là nội dung được duyệt | Khóa bản ghi hoặc phê duyệt gắn version/digest; sửa phải duyệt lại |
| Worker tin `approved: true` trong queue | Payload có thể giả hoặc bị tái sử dụng | Worker đối chiếu bản ghi/trạng thái đáng tin và quyền thực thi |
| Người tạo đồng thời quản lý policy duyệt | Có thể tự mở rộng quyền và bỏ qua quy trình | Tách quyền thay đổi policy, audit và workflow theo rủi ro |
| Approval và update không nguyên tử | Race condition tạo ra trạng thái bất hợp lệ hoặc duyệt lặp | Transaction, kiểm soát version, idempotency và bất biến trạng thái |
| Người duyệt không thấy đủ ngữ cảnh | Phê duyệt mang tính hình thức | Cung cấp dữ liệu, tác động và bằng chứng cần thiết nhưng đúng quyền |
| Bắt hai người duyệt mọi thao tác | Dễ tạo tắc nghẽn và xác nhận máy móc | Phân loại rủi ro, chỉ đặt gate khi giá trị kiểm soát hợp lý |
| Có quy trình khẩn cấp không kiểm toán | Quyền cao tồn tại ngoài giám sát | Break-glass có thời hạn, log bền vững và hậu kiểm độc lập |

**Quy tắc thiết kế:** không nhầm *tách các màn hình* với *tách quyền thực thi*. Một chủ thể có thể vượt qua nhiều màn hình nếu server và hạ tầng không giữ bất biến.

## 10. Đánh giá rủi ro khi chọn điểm phải tách nhiệm vụ

Không phải mọi hành động đều cần checker. Chẳng hạn, người dùng tự sửa mô tả hồ sơ cá nhân có tác động nhỏ hơn nhiều so với thay đổi hạn mức chuyển tiền hoặc xóa toàn bộ backup production.

Để xác định bước cần SoD, đội thiết kế nên đánh giá:

1. **Hậu quả:** thao tác có thể chuyển tiền, xuất dữ liệu nhạy cảm, xóa dữ liệu không thể phục hồi, thay đổi chính sách bảo mật hoặc ngừng dịch vụ không?
2. **Khả năng đảo ngược:** có thể hủy giao dịch hoặc khôi phục trạng thái nếu xảy ra lỗi không? Mất bao lâu và cần quyền gì?
3. **Khả năng gian lận:** chủ thể thực thi có thể hưởng lợi hoặc che giấu hành vi nhờ kiểm soát một bước khác không?
4. **Phạm vi:** một thao tác ảnh hưởng một tài nguyên, một tenant hay toàn hệ thống?
5. **Độ tin cậy của kiểm tra tự động:** schema validation, unit/integration test, policy as code hay ràng buộc dữ liệu đã giúp giảm bao nhiêu rủi ro?
6. **Chi phí kiểm soát:** số người có thẩm quyền, thời gian duyệt, nhu cầu vận hành 24/7, các tình huống khẩn cấp và nguy cơ trở thành phê duyệt hình thức.

Ví dụ ma trận lựa chọn:

| Tình huống | Mức kiểm soát có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Sửa mô tả hồ sơ cá nhân | Người sở hữu tự thực hiện trong phạm vi được phép | Audit/phân quyền vẫn cần khi có dữ liệu nhạy cảm |
| Hoàn tiền nhỏ trong hạn mức đã được phê duyệt | Quy tắc tự động với quyền tối thiểu, hoặc checker theo chính sách | Hạn mức phải được kiểm tra đúng giao dịch và actor |
| Chuyển khoản lớn | Maker–checker, giới hạn hạn mức, có thể yêu cầu nhiều cấp duyệt | Người duyệt độc lập và xem đúng nội dung chuyển tiền |
| Cấp quyền quản trị production | Phê duyệt độc lập, quyền JIT, audit và thu hồi | Bảo vệ cả quyền chỉnh policy và quyền cấp role |
| Xóa backup quan trọng | Phân tách quyền thao tác, phê duyệt và bảo vệ backup | Không để cùng một danh tính xóa dữ liệu gốc và mọi bản sao |

Mức độ kiểm soát phải tương xứng **mô hình đe dọa và mục tiêu hệ thống**. Điều cốt lõi là giữ quyền con người và quyền máy ở đúng nhiệm vụ, hạn chế khả năng một lỗi hoặc một danh tính vượt qua tất cả.

## 11. Kiểm thử những điều SoD phải luôn giữ đúng

Một mô hình SoD chỉ có giá trị khi hệ thống **từ chối đúng tình huống bị cấm**, kể cả khi người dùng có nhiều role hoặc gọi đường API không đi qua giao diện.

| Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- |
| Maker đã có role approver cố duyệt yêu cầu do mình tạo | Từ chối dù permission tên gọi có vẻ hợp lệ |
| Checker đủ quyền duyệt yêu cầu của người khác, đúng tenant, dưới hạn mức | Duyệt thành công và ghi actor, version, thời gian |
| Checker duyệt giao dịch tenant khác hoặc vượt hạn mức | Từ chối; không thay đổi trạng thái |
| Maker sửa người nhận/số tiền sau khi được duyệt | Yêu cầu duyệt trước mất hiệu lực hoặc thao tác sửa bị chặn |
| Client gửi `approvedBy` là ID của người khác | Server bỏ qua giá trị tự khai; xác minh actor thật |
| Checker và maker là hai account do cùng một người điều khiển | Chính sách nhận diện cùng chủ thể và từ chối khi yêu cầu hai người độc lập |
| Cả hai request duyệt đến đồng thời | Transaction hoặc version bảo đảm trạng thái nhất quán, không duyệt ngoài quy tắc |
| Hàng đợi chứa message giả `approved: true` | Worker từ chối nếu không có quyết định thật trong nguồn đáng tin |
| Dịch vụ phân quyền không trả kết quả | Không tự cho phép giao dịch được bảo vệ |
| Quyền approver hết hạn hoặc bị thu hồi | Từ chối yêu cầu duyệt mới; xử lý trạng thái cũ theo chính sách đã xác định |
| Người vận hành thử sửa trực tiếp trạng thái từ DB credential của service không có quyền | DB/IAM từ chối |
| Audit bắt buộc lỗi trong khi phê duyệt | Quyết định không được công nhận nếu không thể bảo đảm audit theo chính sách |
| Thử dùng break-glass ngoài phạm vi hoặc sau thời hạn | Từ chối, ghi nhận và cảnh báo theo chính sách |

### Tiêu chí chấp nhận mẫu

```gherkin
Scenario: Không thể tự duyệt yêu cầu
  Given nhân viên A đã tạo yêu cầu chuyển tiền P
  And A cũng sở hữu role cho phép duyệt chuyển tiền
  When A gọi API duyệt P
  Then API từ chối
  And P vẫn ở trạng thái chờ duyệt
  And không có lệnh chuyển tiền nào được phát đi

Scenario: Duyệt chỉ áp dụng cho nội dung đã kiểm tra
  Given người có thẩm quyền B đã duyệt phiên bản 1 của yêu cầu P
  When số tiền hoặc người nhận của P thay đổi sang phiên bản 2
  Then phê duyệt phiên bản 1 không cho phép thực thi phiên bản 2

Scenario: Worker không tin dữ liệu tự khai từ hàng đợi
  Given một message chứa paymentId và cờ approved = true
  And kho dữ liệu chưa có quyết định phê duyệt hợp lệ cho paymentId
  When worker xử lý message
  Then worker không gọi đối tác thanh toán
  And ghi lại sự kiện từ chối phù hợp

Scenario: Không tự cho phép khi policy lỗi
  Given dịch vụ kiểm tra quyền đang không phản hồi
  When checker gửi yêu cầu phê duyệt
  Then yêu cầu không được duyệt
  And không phát sinh thay đổi được bảo vệ
```

**Kiểm thử tác dụng phụ**, không chỉ mã HTTP. Một API trả `403` sau khi đã ghi trạng thái `APPROVED` hoặc gọi đối tác thanh toán vẫn vi phạm bất biến. Cần kiểm tra transaction, queue, hệ thống ngoài, audit và trạng thái dữ liệu sau mỗi trường hợp bị từ chối.

## 12. Quy trình đưa SoD vào quyết định kiến trúc

Có thể dùng một quy trình ngắn trước khi xây hệ thống xử lý tiền, cấp quyền, thay đổi production hoặc xuất/xóa dữ liệu nhạy cảm.

### Bước 1 — Vẽ hành động và tài sản cần bảo vệ

Xác định ai tạo yêu cầu, ai phê duyệt, ai thực thi, ai rà soát, và những dữ liệu/quyền nào mỗi bước sử dụng. Đánh dấu nơi nội dung có thể bị sửa và nơi quyết định trở nên khó đảo ngược.

### Bước 2 — Xác định quyền xung đột

Tìm cặp hoặc chuỗi quyền mà nếu cùng một chủ thể nắm giữ sẽ cho phép hành vi trái chính sách: tạo–duyệt, duyệt–thực thi, thay đổi–kiểm toán, cấp quyền–tự cấp quyền, sửa workflow–bỏ qua gate.

Quyền xung đột có thể tồn tại **trực tiếp hoặc gián tiếp**. Người không có permission `approve` nhưng có thể sửa dữ liệu trạng thái và code kiểm tra duyệt có thể đạt kết quả tương đương.

### Bước 3 — Chọn static SoD, dynamic SoD hoặc phối hợp

Cấm giữ đồng thời quyền xung đột ở cấp IAM nếu cần độc lập thường trực. Chọn kiểm tra theo transaction khi cùng người có thể đảm nhiệm các vai trò trên những giao dịch khác nhau. Với hành động có rủi ro cao, bổ sung phê duyệt hai người hoặc hạn mức theo chính sách.

### Bước 4 — Thiết kế điểm thực thi tin cậy

Gắn điều kiện độc lập, giới hạn quyền và trạng thái vào service/phần lưu trữ được kiểm soát. Đảm bảo mọi đường API, internal job, queue, migration và công cụ vận hành đều tôn trọng bất biến. Khóa hoặc kiểm chứng phiên bản nội dung đã được duyệt.

### Bước 5 — Xác định xử lý lỗi và ngoại lệ

Thiếu checker, policy lỗi, audit không thể ghi hoặc approval hết hạn phải có kết quả rõ ràng. Với trường hợp không thể xác minh điều kiện cho phép, từ chối an toàn. Quy trình khẩn cấp cần phạm vi, thời hạn và hậu kiểm độc lập.

### Bước 6 — Kiểm thử và lưu quyết định

Tạo test cho tự duyệt, quyền vượt hạn mức, đổi nội dung sau duyệt, đồng thời, queue giả và đường bypass. Ghi lại lý do chọn SoD, rủi ro còn lại, chi phí vận hành và người chịu trách nhiệm trong một ADR (*Architecture Decision Record*) hoặc tài liệu thiết kế.

## 13. Bài tập tình huống

**Tình huống A — Triển khai production.** Một developer vừa tạo PR vừa có thể tự approve, sửa cấu hình branch protection và triển khai bằng credential production.

*Hướng phân tích:* SoD trên PR không có hiệu lực nếu cùng chủ thể có thể tắt gate. Xem xét bảo vệ policy, tách quyền sửa workflow và triển khai, reviewer độc lập, giới hạn credential và audit thay đổi.

**Tình huống B — Phê duyệt hóa đơn.** Một nhân viên có cả vai trò kế toán và quản lý vì thay phiên trực. Hệ thống cấm nhân viên này tự duyệt hóa đơn mình tạo nhưng cho phép họ duyệt hóa đơn do người khác tạo trong hạn mức.

*Hướng phân tích:* đây là ví dụ **dynamic SoD**. Cần kiểm tra `createdBy` từ server, danh tính người duyệt, tenant, hạn mức và nội dung chưa bị sửa; quyền theo từng giao dịch có thể khác nhau.

**Tình huống C — Xử lý queue.** API tạo thanh toán đã triển khai checker, nhưng background worker nhận message chứa `approvedBy` rồi chuyển tiền mà không truy vấn trạng thái phê duyệt thật.

*Hướng phân tích:* queue là ranh giới tin cậy khác. Worker phải xác minh chứng cứ phê duyệt ở nguồn đáng tin, phiên bản nội dung và điều kiện thực thi; cần cơ chế chống xử lý trùng.

**Tình huống D — Sự cố khẩn cấp.** Hệ thống quản lý danh tính không khả dụng, đội vận hành cần khôi phục một dịch vụ quan trọng. Một kỹ sư đề xuất dùng tài khoản admin chung không có audit.

*Hướng phân tích:* thiết kế break-glass có danh tính truy vết, quyền giới hạn, thời hạn, lý do, giám sát và hậu kiểm; đánh giá tính sẵn sàng của cơ chế kiểm soát ngay từ trước sự cố.

**Tình huống E — Công ty ít nhân sự.** Hai kỹ sư vận hành mọi dịch vụ. Một số thay đổi cấu hình thường ngày bị chậm vì quy tắc bắt phê duyệt hai người.

*Hướng phân tích:* phân loại rủi ro, đưa thay đổi thấp rủi ro vào kiểm soát tự động và hậu kiểm; dành gate độc lập cho thay đổi quyền, dữ liệu nhạy cảm hoặc sản xuất có hậu quả cao. Giữ quyền tối thiểu và audit.

## 14. Checklist rà soát SoD

1. Đã xác định **các bước xung đột** và tài sản/hậu quả nếu cùng một người nắm quyền chưa?
2. Bất biến là “hai role khác nhau”, “hai account khác nhau” hay thực sự cần **hai chủ thể độc lập**?
3. Đang dùng static SoD, dynamic SoD hay cả hai; lý do lựa chọn có rõ ràng không?
4. Hệ thống có phân biệt đúng **người tạo, người duyệt, người thực thi** trên mỗi đối tượng và tenant không?
5. Quyền duyệt có kiểm tra hạn mức, điều kiện trạng thái và đúng phiên bản nội dung không?
6. Khi người đề xuất đổi dữ liệu sau duyệt, có bắt buộc duyệt lại hoặc từ chối thực thi không?
7. Có endpoint, worker, queue, script hoặc quyền database nào bỏ qua kiểm tra SoD không?
8. Người tham gia có thể tự thay policy, tự cấp role hoặc xóa audit để vượt kiểm soát không?
9. Các thao tác phê duyệt và chuyển trạng thái đã được bảo vệ khỏi race condition và replay chưa?
10. Lỗi phân quyền, audit hoặc thành phần bắt buộc có dẫn đến **không thực thi thao tác nhạy cảm** không?
11. Quy trình cấp quyền tạm và break-glass có thời hạn, giám sát, hậu kiểm phù hợp không?
12. Có test chứng minh giao dịch hợp lệ vẫn hoạt động và tình huống tự duyệt, sai tenant, sửa dữ liệu, queue giả bị từ chối **không có tác dụng phụ** không?

## Ghi nhớ

- **Separation of duties** tách các bước hoặc quyền có xung đột nhằm ngăn **một chủ thể đơn lẻ tự hoàn thành và hợp thức hóa hành vi nhạy cảm**.
- **Static SoD** cấm sở hữu tổ hợp quyền xung đột; **dynamic SoD** cấm sử dụng các quyền xung đột trên cùng giao dịch hoặc ngữ cảnh.
- Một nút Approve hoặc một role approver **không đủ**: cần xác minh **danh tính độc lập, đúng quyền, đúng tài nguyên và nội dung được duyệt** ở backend.
- SoD đi cùng **least privilege**, phòng vệ chiều sâu, bất biến trạng thái, audit, fail securely và giới hạn đường bypass ở service, dữ liệu và vận hành.
- Chỉ yêu cầu thêm người phê duyệt khi nó giải quyết **rủi ro cụ thể**; quy trình khẩn cấp và kiểm soát bù trừ phải được thiết kế, không ứng biến tùy tiện.

Khi review một kiến trúc, hãy hỏi: **“Nếu một người hoặc một tài khoản bị kiểm soát hoàn toàn, họ có thể tạo, duyệt, thực hiện và che giấu cùng một thay đổi nhạy cảm hay không?”** Nếu câu trả lời là có, đó là tín hiệu rõ ràng cần phân tách trách nhiệm hoặc bổ sung một rào cản độc lập có thể kiểm chứng.
