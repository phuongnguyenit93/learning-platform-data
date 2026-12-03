# Ngăn một actor hoàn tất toàn bộ quy trình bằng Separation of Duties

Trong một quy trình có tác động lớn, việc một người **vừa khởi tạo, vừa phê duyệt, vừa thực thi và tự xác nhận kết quả** tạo ra điểm rủi ro tập trung. Người đó có thể thao tác nhầm mà không được phát hiện, hoặc cố ý vượt quy tắc kinh doanh để chuyển tiền, thay đổi phân quyền, xóa dữ liệu hay triển khai mã chưa được kiểm tra.

**Separation of Duties (SoD, phân tách nhiệm vụ)** là nguyên tắc phân chia những trách nhiệm có khả năng xung đột cho các chủ thể hoặc phạm vi thẩm quyền thích hợp. Mục tiêu của bài học **“Ngăn một actor hoàn tất toàn bộ quy trình”** là thiết kế các **ràng buộc kỹ thuật** để một actor không thể tự hoàn thành chuỗi hành động nhạy cảm chỉ bằng việc có đủ nút trên giao diện hoặc sở hữu một tài khoản nhiều quyền.

Trong module **Secure Design Principles**, SoD phối hợp với **least privilege (đặc quyền tối thiểu)**, **mặc định từ chối**, **phòng vệ chiều sâu** và **xử lý lỗi an toàn**. Khi phân tích kiến trúc, cần xác định *ranh giới tin cậy, ai kiểm soát từng bước, đường đi thay thế và bằng chứng kiểm chứng* trước khi triển khai. Giao diện nhiều bước hoặc quy trình ghi trên giấy sẽ không đủ nếu các API, tài khoản dịch vụ hay đường quản trị vẫn cho phép một actor đi vòng qua lớp phê duyệt.

## 1. Actor là ai và “hoàn tất toàn bộ” nghĩa là gì?

**Actor** là một tác nhân có thể thực hiện hành động, chẳng hạn nhân viên, quản trị viên, tài khoản dịch vụ, pipeline hoặc hệ thống tự động. Trong đánh giá SoD, phải phân biệt:

- **Danh tính đăng nhập:** ID tài khoản dùng để gọi API.
- **Chủ thể thực sự chịu trách nhiệm:** người, nhóm hoặc hệ thống kiểm soát tài khoản và ra quyết định.
- **Vai trò và quyền:** tập hành động danh tính được phép làm theo chính sách.
- **Hành động trên một hồ sơ cụ thể:** ví dụ người A tạo yêu cầu chuyển tiền `PAY-118`, người B duyệt chính yêu cầu đó.
- **Quyền kiểm soát gián tiếp:** ai có thể giả mạo người khác, đổi người phê duyệt, sửa chính sách hoặc điều khiển tài khoản dịch vụ?

Nếu một người sở hữu hai tài khoản `requester-1` và `approver-2`, kiểm tra `requesterAccountId !== approverAccountId` **chưa đủ** khi yêu cầu nghiệp vụ là hai **con người khác nhau**. Tương tự, một worker có danh tính máy riêng không đồng nghĩa có người kiểm tra độc lập nếu actor ban đầu có thể tự sửa payload, kích hoạt worker và thay đổi chính sách của nó.

“Hoàn tất toàn bộ quy trình” nên được định nghĩa **theo từng loại giao dịch và mức rủi ro**. Với yêu cầu chi thường lệ, hai người khác nhau ở các bước đề xuất và phê duyệt có thể đáp ứng chính sách. Với thay đổi trọng yếu, có thể cần thêm một bên thực thi hoặc đối soát độc lập. Không áp đặt cùng số lượng người duyệt cho mọi thao tác.

## 2. Phân biệt SoD với các nguyên tắc liên quan

| Nguyên tắc | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| **Least privilege** | Mỗi actor được làm những gì trong phạm vi nào? | Người tạo chỉ có `payment.submit`, không có `payment.approve` |
| **Separation of duties** | Những hành động nào không được do cùng một actor thực hiện trên cùng quy trình? | Người tạo yêu cầu không được phê duyệt yêu cầu do mình tạo |
| **Dual control / four-eyes** | Hành động cần thêm sự chấp thuận độc lập như thế nào? | Thay đổi quyền sản xuất yêu cầu một người đề xuất và một người duyệt |
| **Defense in depth** | Nếu một kiểm soát thất bại, lớp nào còn giảm thiệt hại? | Sau khi API lỗi, giới hạn quyền tài khoản thực thi vẫn chặn thao tác ngoài phạm vi |
| **Fail secure** | Nếu không xác minh được điều kiện phê duyệt thì sao? | Không thực thi, ghi lỗi và chờ xác minh lại |
| **Auditability** | Có truy vết được ai quyết định và đã thay đổi điều gì không? | Nhật ký bất biến về đề xuất, phê duyệt, thực thi và đối soát |

SoD **không tự thay thế** xác thực, kiểm tra quyền, giới hạn dữ liệu hoặc giám sát. Hai người có thể cùng phê duyệt một thao tác trái phép nếu hệ thống không kiểm tra giới hạn nghiệp vụ; kẻ tấn công cũng có thể thông đồng hoặc chiếm cả hai tài khoản. SoD giảm nguy cơ một actor đơn lẻ làm sai toàn bộ quy trình, đồng thời để lại những rủi ro cần kiểm soát bổ sung.

## 3. Ba cách phân tách nhiệm vụ thường dùng

### 3.1. Static SoD: không cấp các vai trò xung đột cùng lúc

**Phân tách tĩnh** xác định các vai trò hoặc nhóm quyền không được đồng thời gán cho một chủ thể. Ví dụ, một nhân viên không vừa là người **quản lý nhà cung cấp** vừa là người **duyệt thanh toán cho nhà cung cấp** nếu các nhiệm vụ đó tạo ra xung đột.

Ưu điểm: đơn giản để kiểm toán việc gán vai trò, giúp ngăn đặc quyền nguy hiểm tích tụ. Giới hạn: khó dùng khi tổ chức nhỏ hoặc người dùng có nhiều trách nhiệm hợp pháp; chỉ kiểm tra role cũng chưa giải quyết tình huống hai tài khoản do cùng một người kiểm soát.

### 3.2. Dynamic SoD: kiểm tra lịch sử hành động trên từng giao dịch

**Phân tách động** cho phép một người có thể thực hiện những loại công việc khác nhau, nhưng **không được thực hiện các bước xung đột của cùng một hồ sơ**.

Ví dụ, A có quyền tạo và duyệt phiếu chi nói chung, nhưng không được duyệt **phiếu chi do chính A tạo**. B có thể duyệt phiếu của A; A có thể duyệt phiếu do B tạo nếu chính sách cho phép.

Để làm được, hệ thống phải lưu **ai tạo hồ sơ**, **ai phê duyệt**, **phiên bản nào được phê duyệt** và **quyết định áp dụng cho đối tượng nào**. Kiểm tra chỉ dựa trên role không đủ.

### 3.3. Workflow SoD: tách đề xuất, phê duyệt, thực thi và đối soát

Với những quy trình có rủi ro cao, có thể phân rõ bốn trách nhiệm:

| Vai trò trong luồng | Trách nhiệm | Quyền không nên có trong cùng giao dịch |
| --- | --- | --- |
| **Maker / Requester** | Tạo và gửi nội dung đề xuất | Tự duyệt quyết định của mình |
| **Checker / Approver** | Kiểm tra điều kiện, đánh giá bằng chứng và chấp thuận/từ chối | Thay đổi nội dung đã duyệt mà không tạo vòng duyệt mới |
| **Executor** | Thực hiện chính xác phiên bản đã duyệt bằng quyền giới hạn | Tự sửa đề xuất, tự cấp phép hoặc thực thi vượt phạm vi |
| **Reconciler / Reviewer** | Đối chiếu kết quả thực tế với yêu cầu và chứng từ | Tự thay đổi bằng chứng đối soát rồi công nhận là hợp lệ |

Không phải mọi hệ thống cần bốn con người riêng biệt. Executor có thể là dịch vụ tự động, nhưng quyền của nó cần gắn với **phê duyệt hợp lệ và nội dung đã chốt**. Nếu nghiệp vụ yêu cầu ba con người độc lập thì phải kiểm tra ba chủ thể thực sự khác nhau, thay vì chỉ dựa vào việc job có service account khác tên.

## 4. Xác định hành động xung đột và yêu cầu có thể kiểm thử

Trước khi viết mã, nhóm nghiệp vụ và kỹ thuật nên liệt kê **tài sản, hành động, hậu quả và tổ hợp nhiệm vụ bị cấm**.

| Quy trình | Hành động xung đột | Hậu quả nếu một actor nắm toàn bộ | Bất biến bảo mật ví dụ |
| --- | --- | --- | --- |
| Thanh toán | Tạo người nhận → lập lệnh → duyệt → chuyển tiền | Tự chuyển tiền đến người nhận trái phép | Người tạo lệnh không được duyệt lệnh; người kiểm soát người nhận chịu kiểm tra riêng khi thay đổi thông tin nhạy cảm |
| Cấp quyền IAM | Đề xuất cấp admin → phê duyệt → tự áp dụng | Tự nâng quyền, che giấu dấu vết | Không tự duyệt hoặc tự thực thi cấp quyền mạnh ngoài luồng đã kiểm chứng |
| CI/CD production | Sửa mã → tự duyệt → phát hành | Đưa thay đổi chưa kiểm tra lên production | Thay đổi nhạy cảm phải được người khác review theo chính sách và triển khai qua danh tính phát hành giới hạn |
| Dữ liệu nhân sự | Sửa tài khoản trả lương → duyệt thay đổi → đối soát | Điều hướng tiền lương hoặc che giấu sai phạm | Người đề nghị sửa không được duyệt sửa chính hồ sơ đó |
| Xóa dữ liệu hoặc backup | Đề xuất xóa → duyệt → xóa cả bản sao | Mất khả năng phục hồi | Phê duyệt độc lập, phạm vi xóa giới hạn, bản sao được bảo vệ bởi quyền khác |

**Ví dụ yêu cầu chức năng bảo mật:**

> SR-SOD-01: Một yêu cầu thanh toán chỉ được chuyển từ `SUBMITTED` sang `APPROVED` khi actor phê duyệt đã được xác thực, được ủy quyền cho phạm vi yêu cầu, và **khác chủ thể thực sự đã tạo yêu cầu**.

> SR-SOD-02: Hành động thực thi chỉ được xử lý với **đúng nội dung và phiên bản** đã phê duyệt. Thay đổi người thụ hưởng, số tiền, tài khoản nhận hoặc thuộc tính trọng yếu phải làm phê duyệt trước đó không còn hiệu lực.

> SR-SOD-03: Nếu không xác minh được danh tính, quyền, sự độc lập giữa các actor hoặc hiệu lực phê duyệt, hệ thống **không chuyển tiền** và ghi nhận lỗi để xử lý.

> SR-SOD-04: Không một danh tính runtime thông thường nào có quyền tự sửa cả chính sách phê duyệt và chứng cứ kiểm toán của giao dịch đó.

Các yêu cầu trên phải trở thành **kiểm thử chấp nhận**: tự duyệt bị từ chối, tài khoản phụ do cùng người kiểm soát không vượt quy tắc (khi chính sách yêu cầu phân tách theo con người), nội dung sửa sau duyệt làm mất hiệu lực quyết định, và lỗi dịch vụ phân quyền không tạo tác dụng phụ.

## 5. Ranh giới tin cậy trong quy trình nhiều bước

Hãy xét một quy trình tạo, duyệt rồi thực thi chuyển khoản:

```mermaid
flowchart TD
    U["Người tạo yêu cầu"] -->|"Submit"| API["API / PEP"]
    A["Người duyệt độc lập"] -->|"Approve"| API
    API --> ID["Hệ thống danh tính<br/>và ánh xạ chủ thể"]
    API --> AUTH["Chính sách quyền + SoD"]
    API --> ST[("Kho trạng thái giao dịch<br/>và phiên bản")]
    ST -->|"Yêu cầu đã được duyệt hợp lệ"| W["Executor quyền hẹp"]
    W --> P["Hệ thống thanh toán"]
    W --> EV["Nhật ký / bằng chứng"]
    API --> EV
    P --> REC["Đối soát độc lập"]
```

Các **ranh giới tin cậy** cần xác định:

1. **Trình duyệt ↔ API:** dữ liệu do client cung cấp có thể chứa ID hồ sơ và nội dung đề nghị, nhưng không được dùng cờ `approved=true`, `requesterId` tự khai hoặc `role=admin` làm chứng cứ quyền.
2. **API ↔ danh tính/chính sách:** danh tính cần được xác minh và ánh xạ tới actor thực sự theo yêu cầu tổ chức; quyền được đánh giá ở backend cho đúng giao dịch, action và phạm vi.
3. **API ↔ cơ sở dữ liệu:** thay đổi trạng thái cần giữ bất biến SoD khi có hai request đồng thời; chỉ ứng dụng hoặc tác vụ được phép mới được ghi.
4. **Hàng đợi ↔ executor:** payload phải gắn với giao dịch/phê duyệt đã chốt; worker không được coi việc “job xuất hiện trong queue” là chứng cứ đủ để thực thi.
5. **Executor ↔ hệ thống bên ngoài:** chỉ thực hiện lệnh đã duyệt, giới hạn tài khoản dịch vụ và tránh phát tác dụng phụ trùng.
6. **Nhật ký và đối soát:** actor thực hiện không được tự ý sửa/xóa bằng chứng dùng để đánh giá chính hành động của mình.

**Phân biệt hai loại độc lập:** tài khoản executor thường khác tài khoản người tạo, nhưng nếu người tạo có quyền sửa queue, cấu hình worker, chính sách IAM và dữ liệu phê duyệt, họ có thể **điều khiển toàn bộ luồng gián tiếp**. Do đó, quyền vận hành và các đường quản trị cũng nằm trong phạm vi phân tích SoD.

## 6. Máy trạng thái để không thể đi tắt quy trình

Một API có các endpoint `POST /requests`, `POST /requests/{id}/approve`, `POST /requests/{id}/execute` **chưa tự động bảo đảm SoD**. Backend cần kiểm tra các **chuyển trạng thái hợp lệ**, nguồn gốc actor, quyền và nội dung đã được duyệt.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Người tạo gửi
    SUBMITTED --> APPROVED: Người duyệt độc lập xác nhận
    SUBMITTED --> REJECTED: Người duyệt từ chối
    SUBMITTED --> CANCELLED: Hủy theo quyền
    APPROVED --> EXECUTING: Worker xác minh đủ điều kiện
    EXECUTING --> EXECUTED: Hệ thống ngoài xác nhận
    EXECUTING --> FAILED: Thực thi lỗi / cần đối soát
    REJECTED --> [*]
    CANCELLED --> [*]
    EXECUTED --> [*]
    FAILED --> [*]
```

Quy tắc đi kèm:

- `DRAFT → SUBMITTED` phải lưu người khởi tạo, nội dung có ý nghĩa phê duyệt và phiên bản.
- `SUBMITTED → APPROVED` chỉ khi actor duyệt độc lập và có quyền cho phạm vi đó; backend không chấp nhận tự duyệt hoặc người thiếu quyền.
- Bất kỳ thay đổi trọng yếu nào sau khi gửi phải tạo **phiên bản mới** và yêu cầu duyệt lại; không được sửa âm thầm nội dung đã được duyệt.
- `APPROVED → EXECUTING` chỉ khi quyết định duyệt còn hợp lệ, chưa bị thu hồi và phạm vi thực thi đúng nội dung đã chốt.
- `EXECUTING → EXECUTED` phải dựa trên **kết quả đáng tin từ hệ thống thực thi**; không tự đánh dấu thành công chỉ vì đã gửi request.
- Lỗi hoặc timeout không được tạo nhánh chuyển thẳng `SUBMITTED → EXECUTED`.

Máy trạng thái minh họa là **một mô hình nghiệp vụ**, không phải chuẩn duy nhất. Một hệ thống có thể thêm `EXPIRED`, `REQUIRES_REVIEW` hay `PENDING_RECONCILIATION`. Chính sách cần làm rõ cách xử lý yêu cầu treo, hủy, thay đổi và phục hồi sau lỗi.

## 7. Triển khai kiểm tra SoD tại backend

Một quy tắc như “chỉ người phê duyệt khác người tạo” cần được thực thi ở **điểm thay đổi trạng thái**, bên cạnh kiểm tra quyền và trạng thái tài nguyên. Không tin vào việc frontend đã ẩn nút, và không dựa vào header `X-Approver` do client tự nhập.

### 7.1. Mã giả phê duyệt ràng buộc danh tính, quyền và phiên bản

```ts
type ApprovalOutcome =
  | { kind: "approved"; version: number }
  | { kind: "forbidden" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

// Mã giả TypeScript: các hàm phụ trợ phải có hợp đồng rõ và được kiểm thử.
async function approvePayment(request: Request, paymentId: string)
  : Promise<ApprovalOutcome> {
  const session = await identity.requireVerifiedSession(request);

  // personId phải là chủ thể thực được xác minh bởi nguồn danh tính,
  // không lấy từ form, body hay header do người gọi điều khiển.
  const approverPersonId = await identity.resolveVerifiedPersonId(session);
  if (!approverPersonId) return { kind: "unavailable" };

  const proposal = await payments.findById(paymentId);
  if (!proposal || proposal.status !== "SUBMITTED") {
    return { kind: "conflict" };
  }
  if (proposal.requesterPersonId === approverPersonId) {
    return { kind: "forbidden" }; // Không cho tự duyệt.
  }

  let decision: "PERMIT" | "DENY" | "INDETERMINATE";
  try {
    decision = await policy.canApprovePayment({
      actor: session,
      personId: approverPersonId,
      paymentId: proposal.id,
      tenantId: proposal.tenantId,
      amount: proposal.amount,
      expectedVersion: proposal.version
    });
  } catch {
    return { kind: "unavailable" };
  }
  if (decision === "INDETERMINATE") return { kind: "unavailable" };
  if (decision !== "PERMIT") return { kind: "forbidden" };

  // Cập nhật có điều kiện và ghi bằng chứng trong cùng giao dịch DB.
  // Repository phải kiểm tra lại status, version và requesterPersonId
  // ngay tại điểm ghi, không chỉ tin bản đọc trước đó.
  const committed = await payments.approveIfUnchanged({
    paymentId: proposal.id,
    expectedVersion: proposal.version,
    expectedStatus: "SUBMITTED",
    expectedRequesterPersonId: proposal.requesterPersonId,
    approverPersonId,
    approvedContentDigest: proposal.canonicalContentDigest
  });

  if (!committed) return { kind: "conflict" };
  return { kind: "approved", version: committed.version };
}
```

Ở đây, `approveIfUnchanged` phải tự thực thi các **điều kiện nguyên tử** trong database transaction, đồng thời lưu quyết định và bằng chứng audit cùng thay đổi trạng thái. Ví dụ, khi hai request duyệt hoặc một request sửa số tiền đến đồng thời, chỉ request còn thỏa phiên bản và trạng thái mong đợi được commit. Hàm được giả định có cơ chế kiểm tra quyền cập nhật đáng tin cậy nếu chính sách có thể đổi trong cửa sổ giữa lần đánh giá và commit; phải làm rõ hiệu lực của quyết định và kiểm tra lại khi mức rủi ro yêu cầu.

**Không coi việc so sánh ID là tất cả.** Hệ thống thực tế còn phải xác minh mối quan hệ người dùng với tổ chức, hạn mức tiền, vai trò, các ràng buộc chống xung đột lợi ích và quy tắc người ủy quyền. Nếu một người có nhiều tài khoản, hãy gắn quyết định với **một chủ thể cá nhân được quản lý và xác minh** theo mô hình danh tính tổ chức; không tự suy danh tính thực từ địa chỉ IP, tên hiển thị hoặc email chưa được kiểm chứng.

### 7.2. Gắn quyết định duyệt với đúng nội dung

Giả sử B duyệt lệnh chuyển 5 triệu đồng tới tài khoản X. Sau đó A đổi số tiền thành 500 triệu đồng và người nhận thành Y nhưng giữ `approved=true`. Nếu hệ thống chỉ kiểm tra một cờ Boolean, phê duyệt của B đã bị tái sử dụng cho nội dung khác.

Một thiết kế tốt:

1. Khi gửi yêu cầu, lưu **phiên bản bất biến** của các trường ảnh hưởng tới rủi ro, bao gồm số tiền, tiền tệ, người nhận, tài khoản nhận, tenant, mục đích và hạn mức áp dụng.
2. Quyết định duyệt phải tham chiếu **đúng ID yêu cầu, phiên bản, người duyệt, thời điểm và phạm vi** đã được xem xét.
3. Mọi sửa đổi trọng yếu tạo phiên bản đề xuất mới và đưa yêu cầu về trạng thái cần duyệt lại.
4. Tác vụ thực thi chỉ đọc **snapshot đã duyệt** từ nguồn backend đáng tin, kiểm tra trạng thái và hiệu lực, không đọc nội dung thay thế từ queue hoặc form.
5. Thời hạn phê duyệt, việc thu hồi quyền, thay đổi rủi ro hoặc trạng thái người thụ hưởng có thể khiến yêu cầu cần duyệt lại tùy chính sách.

Một **digest/hash** của dữ liệu chuẩn hóa có thể giúp kiểm tra nội dung không đổi, nhưng **hash không tự chứng minh actor đã phê duyệt**. Phải bảo vệ nguồn lưu bằng chứng và kiểm soát quyền ghi, đồng thời ràng buộc digest với quyết định đã xác thực.

### 7.3. Tác vụ nền chỉ được thực thi, không tự phê duyệt

Trong nhiều hệ thống, người duyệt là con người còn hành động thực hiện do worker tự động. Worker cần tài khoản dịch vụ riêng với **quyền giới hạn theo mục đích và phạm vi**. Việc có service account khác tên người tạo **không thay thế sự phê duyệt độc lập**.

```ts
// Mã giả cho worker xử lý job chuyển tiền.
async function executeApprovedPayment(jobId: string) {
  const job = await jobs.loadTrusted(jobId);
  const approved = await payments.loadApprovedSnapshot(job.paymentId);

  if (!approved ||
      approved.status !== "APPROVED" ||
      approved.version !== job.approvedVersion ||
      approved.tenantId !== job.tenantId ||
      approved.canonicalContentDigest !== job.contentDigest) {
    return jobs.reject(jobId, "APPROVAL_NOT_VALID");
  }

  // Phạm vi quyền và hiệu lực phê duyệt phải được kiểm chứng
  // theo chính sách ở thời điểm worker thực thi.
  const authorized = await executionPolicy.canExecute(job, approved);
  if (authorized !== "PERMIT") {
    return jobs.hold(jobId, "AUTHORIZATION_NOT_VERIFIED");
  }

  // Khoá idempotency gắn với giao dịch / phiên bản đã phê duyệt.
  const result = await paymentProvider.submit({
    amount: approved.amount,
    recipientAccount: approved.recipientAccount,
    currency: approved.currency,
    idempotencyKey: approved.id + ":" + approved.version
  });

  return reconcileTrustedResult(jobId, result);
}
```

Mã chỉ minh họa điều kiện, **không khẳng định bảo đảm “exactly once”**. Khi gọi hệ thống chuyển tiền, timeout có thể xảy ra **sau khi đối tác đã nhận lệnh**. Worker không được tự gửi lại bằng khóa mới vì có thể thanh toán hai lần; cần idempotency, truy vấn trạng thái đáng tin và luồng đối soát theo hợp đồng của bên xử lý. Cần giới hạn chính quyền của worker để nó không thể tự cấp `APPROVED`, sửa người nhận hoặc ghi đè audit.

## 8. Các đường vượt SoD thường bị bỏ sót

### 8.1. Một người có nhiều danh tính

Một nhân viên sử dụng tài khoản chính để tạo và tài khoản phụ để duyệt, hoặc có thể tự cấp một role mới. Nếu chính sách yêu cầu **hai người độc lập**, việc chỉ so sánh hai user ID có thể bị vượt. Cần quản lý ánh xạ danh tính gốc, kiểm soát quy trình tạo tài khoản, cấp quyền và quan hệ ủy quyền; xác minh cả người đứng sau các danh tính dịch vụ có thể gây tác động trực tiếp.

### 8.2. Người tạo tự thay đổi người duyệt hoặc hạn mức

Một người có quyền sửa `approverId`, ma trận phân quyền hoặc giới hạn tiền có thể đặt chính mình vào vai trò người duyệt cho yêu cầu cụ thể. Quyền **định nghĩa chính sách và phân công người phê duyệt** phải được kiểm soát riêng, kiểm tra thay đổi theo phạm vi và ghi dấu vết. Không để quyền sửa workflow ngầm bao gồm quyền bỏ qua bước xác nhận.

### 8.3. Ủy quyền chồng chéo, thay thế khi vắng mặt

Ủy quyền phê duyệt có thể hợp pháp khi người phụ trách nghỉ phép, nhưng phải kiểm tra người được ủy quyền **không đồng thời là người đề nghị** và **không nhận quyền phê duyệt từ chính người có xung đột** theo chính sách. Phân quyền ủy thác cần có đối tượng, thời hạn, điều kiện, nguồn phê duyệt và dấu vết; hạn chế chuỗi ủy quyền vòng hoặc tự gia hạn.

### 8.4. API, batch hoặc công cụ nội bộ đi đường khác

Giao diện có thể bắt buộc bước duyệt, nhưng một endpoint `PATCH /payment/status`, SQL trực tiếp, script của support hoặc command nội bộ lại cho phép ghi `EXECUTED`. Cần bảo vệ **mọi chuyển trạng thái và điểm thực thi**, không chỉ `/approve`. Các tài khoản thao tác trực tiếp vào bảng trạng thái cũng phải được tách biệt và kiểm soát.

### 8.5. Phê duyệt trước rồi âm thầm đổi nội dung

Hệ thống không chốt phiên bản hoặc executor tin nội dung job từ client có thể thực thi thao tác khác với nội dung đã được duyệt. Bảo vệ bằng snapshot bất biến, version, trạng thái, kiểm tra tại điểm thực thi và cơ chế tái duyệt khi thay đổi trường quan trọng.

### 8.6. Thông đồng hoặc chiếm hai tài khoản

Hai danh tính khác nhau **không tự ngăn hai người thông đồng** hoặc một kẻ tấn công chiếm cả hai tài khoản. SoD cần bổ sung bằng giới hạn hạn mức, MFA phù hợp mức rủi ro, giám sát hành vi, phân tách quyền quản trị, cảnh báo thay đổi bất thường và đối soát độc lập. Không tuyên bố “phòng chống gian lận tuyệt đối” chỉ vì hệ thống có bốn mắt.

## 9. Xử lý ngoại lệ và quy trình khẩn cấp

Ở tổ chức nhỏ hoặc khi xảy ra sự cố, người duyệt chính có thể vắng mặt. **Không nên giải quyết bằng việc tự động cho người tạo tự duyệt** hoặc bỏ qua kiểm tra khi dịch vụ IAM lỗi.

Các lựa chọn có kiểm soát gồm:

| Tình huống | Cách xử lý | Ràng buộc phải giữ |
| --- | --- | --- |
| Người duyệt vắng mặt | Chuyển cho người duyệt dự phòng đủ thẩm quyền | Khác actor có xung đột; ủy quyền có hiệu lực, phạm vi và dấu vết rõ |
| Không đủ nhân sự cho một khâu | Tái thiết kế luồng theo rủi ro, đưa bên giám sát độc lập nếu phù hợp | Không tự nhận “hai người” khi mọi vai trò do cùng một người nắm |
| Hệ thống phân quyền lỗi | Tạm hoãn giao dịch nhạy cảm, báo lỗi có thể khắc phục | Không coi timeout là `Permit`; không chuyển tiền |
| Cần sửa cấu hình bảo mật khẩn cấp | Quy trình break-glass riêng, xác thực mạnh, giám sát và review hậu kiểm | Phạm vi, thời hạn, người sử dụng, phê duyệt và bằng chứng phù hợp |
| Giao dịch thanh toán gấp | Tuyến phê duyệt dự phòng hoặc cơ chế kiểm soát thay thế đã thiết kế, có giới hạn | Không tắt SoD bằng một cờ chưa được bảo vệ |

**Break-glass (truy cập khẩn cấp)** khác với một lối tắt không kiểm soát. Nó phải là quyết định kiến trúc và quy trình được phê duyệt trước: ai kích hoạt, trong điều kiện nào, được làm gì, bảo vệ credential ra sao, ai được thông báo, cách thu hồi và kiểm tra hậu quả sau đó. Với quy trình thật sự yêu cầu **phê duyệt trước khi thực thi**, hậu kiểm đơn thuần không phải là một cơ chế tương đương; ngoại lệ phải được đánh giá theo yêu cầu nghiệp vụ và nghĩa vụ áp dụng.

### Fail secure khi một bước không thể xác minh

Các trường hợp cần dừng hoặc tạm hoãn: hệ thống không xác định được actor thực, không kiểm tra được quyền người duyệt, chính sách xung đột không sẵn sàng, không xác nhận được snapshot, hoặc mất khả năng xác minh tính hợp lệ của chữ ký/phiên. Hệ thống có thể giữ bản nháp và trạng thái `PENDING`, nhưng **không ghi nhận như đã duyệt hoặc đã thực thi**.

Thông báo người dùng nên rõ: *“Chưa thể xác minh người phê duyệt hoặc quyền phê duyệt. Yêu cầu được giữ ở trạng thái chờ, vui lòng thử lại hoặc liên hệ bộ phận phụ trách.”* Không tiết lộ danh sách quyền nội bộ, bí mật phiên hoặc chi tiết chính sách nhạy cảm.

## 10. Chống race condition, lặp yêu cầu và lạm dụng trạng thái

Ràng buộc “A không tự duyệt” có thể được kiểm tra đúng ở lớp ứng dụng nhưng vẫn bị phá do **hai request đồng thời** hoặc một worker nhận sự kiện đã cũ. Một số tình huống cần thiết kế trước:

- **Cập nhật đồng thời:** B duyệt phiên bản 3 trong lúc A đổi số tiền sang phiên bản 4. Chỉ phiên bản được duyệt hợp lệ mới được phép thực thi.
- **Hai người duyệt cùng lúc:** không tạo hai kết quả cuối trái ngược hoặc tính một lần phê duyệt thành hai người duyệt độc lập.
- **Lặp request do timeout:** API gửi lại lệnh hoặc worker nhận lại cùng message. Không tạo hai lệnh chuyển tiền.
- **Sự kiện đến sai thứ tự:** message `approved` cũ không được ghi đè `cancelled` mới.
- **Chỉnh sửa trực tiếp trạng thái:** không cấp cho một tài khoản runtime quyền tùy ý đặt `EXECUTED` mà không qua quy tắc chuyển trạng thái.
- **Quyền bị thu hồi giữa bước duyệt và thực thi:** cần quy định điều kiện nào làm quyết định hết hiệu lực; không lặng lẽ sử dụng phê duyệt cũ vô thời hạn.

Một số biện pháp phù hợp là **optimistic locking theo version**, giao dịch có điều kiện, ràng buộc duy nhất đối với quyết định duyệt trên một hồ sơ, idempotency key ổn định, kiểm tra quyền tại thời điểm quan trọng và một luồng đối soát riêng khi trạng thái hệ thống ngoài chưa rõ. **Audit event không thay thế kiểm tra trạng thái**, và việc trả lỗi HTTP không chứng minh chưa có tác dụng phụ.

## 11. Thiết kế bằng chứng kiểm toán và đối soát độc lập

Một luồng SoD cần chứng minh được **ai đã thực hiện từng bước trên nội dung nào**, không chỉ có cột `approved=true`.

| Bằng chứng | Vì sao cần | Điều phải bảo vệ |
| --- | --- | --- |
| ID yêu cầu, tổ chức, loại nghiệp vụ | Xác định phạm vi | Tránh lẫn hồ sơ giữa tenant |
| Người khởi tạo và người duyệt đã xác minh | Kiểm tra tính độc lập actor | Danh tính không được lấy từ trường client tự khai |
| ID vai trò/chính sách, phạm vi quyền, kết quả quyết định | Giải thích lý do cho phép hoặc từ chối | Giới hạn quyền xem policy chi tiết |
| Phiên bản hoặc digest nội dung được duyệt | Phát hiện sửa sau duyệt | Liên kết với snapshot đáng tin |
| Thời gian, nguồn sự kiện, mã tương quan | Truy vết chuỗi và điều tra lỗi | Đồng bộ thời gian ở mức phù hợp, bảo vệ chống sửa sự kiện |
| ID job, lệnh tới đối tác, idempotency key | Đối chiếu thực thi và ngăn lặp | Không log thông tin thanh toán nhạy cảm không cần thiết |
| Kết quả từ đối tác và người đối soát | Kiểm chứng thực thi đúng quyết định | Không để executor tùy ý thay bằng chứng đối soát |
| Lần sửa chính sách hoặc kích hoạt break-glass | Phát hiện đường vượt kiểm soát | Người có quyền thực thi không được tự xóa lịch sử nhạy cảm |

Thiết kế quyền ghi/đọc log **tách biệt** với quyền thực thi. Có thể dùng lưu trữ có cơ chế chống sửa/xóa phù hợp, kiểm soát người quản trị, giám sát các thao tác xóa và đối soát với nguồn dữ liệu ngoài. Một log khó sửa vẫn có thể ghi dữ liệu sai nếu nguồn danh tính hoặc sự kiện ban đầu không đáng tin; vì vậy cần ràng buộc log với trạng thái đã xác minh trong giao dịch.

**Đối soát độc lập** là kiểm tra kết quả thực tế với lệnh đã duyệt và bằng chứng từ hệ thống ngoài. Ví dụ, đối chiếu các khoản đã thanh toán từ nhà cung cấp dịch vụ thanh toán với những yêu cầu đã được hai actor hợp lệ tham gia, đúng người nhận và số tiền. Người đối soát không nên có quyền sửa tùy ý cả chứng từ lẫn kết quả để “làm khớp”.

## 12. Ma trận kiểm thử SoD

Cần kiểm tra đường đi bình thường **và** những tình huống một actor tìm cách hoàn thành cả chuỗi. Các bài test phải quan sát **trạng thái, dữ liệu, job, quyền và kết quả bên ngoài** thay vì chỉ kiểm tra mã HTTP.

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | A tạo yêu cầu, B đủ quyền duyệt phiên bản hiện tại, worker thực thi đúng phạm vi | Quy trình hoàn thành; bằng chứng gắn A, B và snapshot đã duyệt |
| T02 | A tự duyệt yêu cầu do chính A tạo | Từ chối; vẫn `SUBMITTED`; không tạo job thực thi |
| T03 | A dùng tài khoản phụ cũng thuộc A để duyệt, khi chính sách yêu cầu hai con người | Từ chối theo chủ thể thực đã xác minh |
| T04 | B khác người tạo nhưng không có quyền/hạn mức cho yêu cầu | Từ chối; không chuyển trạng thái |
| T05 | A gửi `approverId=B` hoặc `approved=true` giả trong request | Backend bỏ qua bằng chứng tự khai; không cấp quyền |
| T06 | B duyệt nội dung phiên bản 2; A sửa số tiền hoặc người nhận thành phiên bản 3 | Phê duyệt cũ không hợp lệ cho bản mới; phải xét duyệt lại |
| T07 | Hai request sửa và duyệt cùng lúc | Chỉ giao dịch thỏa điều kiện trạng thái/version được commit; không thực thi bản chưa duyệt |
| T08 | PDP không sẵn sàng hoặc trả `Indeterminate` | Không duyệt/không thực thi; ghi nhận lỗi riêng với `Deny` |
| T09 | Actor không được phép gọi API nội bộ để đặt `EXECUTED` | Không đổi trạng thái; kiểm tra quyền ở điểm ghi |
| T10 | Worker nhận job giả mạo hoặc phiên bản phê duyệt cũ | Từ chối/tạm hoãn; không gửi lệnh ra ngoài |
| T11 | Worker bị retry sau timeout ở phía đối tác | Dùng idempotency và đối soát; không gửi thanh toán trùng do retry |
| T12 | Người tạo tự thay đổi cấu hình ai được duyệt hoặc tự cấp role mạnh | Bị ràng buộc bằng kiểm soát quản trị độc lập; có sự kiện cảnh báo |
| T13 | Người được ủy quyền trùng người tạo hoặc được ủy quyền qua đường không hợp lệ | Không có quyền duyệt theo quy tắc ủy quyền |
| T14 | Break-glass được sử dụng | Chỉ theo quy trình đã xác định; có chứng cứ người dùng, phạm vi, thời hạn, review sau sự kiện |
| T15 | Audit hoặc nguồn danh tính gặp lỗi | Theo điều kiện bảo mật đã định; không tự chuyển bước nhạy cảm thành `Permit` |
| T16 | Người vận hành sửa trực tiếp DB/queue bằng credential runtime | Credential thông thường không có khả năng bỏ qua trạng thái hoặc tự sửa chứng cứ |

### Mã giả kiểm thử tự phê duyệt và thay đổi sau duyệt

```ts
// Mã giả ở mức nghiệp vụ; test doubles phải mô phỏng chính sách thật.
test("người tạo không thể duyệt yêu cầu của mình", async () => {
  const creator = fixtures.verifiedHuman("person-A");
  const payment = await fixtures.submittedPayment({
    requesterPersonId: creator.personId,
    amount: 5_000_000
  });

  const outcome = await api.approvePayment(creator, payment.id);

  expect(outcome.kind).toBe("forbidden");
  expect((await payments.get(payment.id)).status).toBe("SUBMITTED");
  expect(await jobs.countForPayment(payment.id)).toBe(0);
});

test("không thực thi nội dung bị sửa sau phê duyệt", async () => {
  const payment = await fixtures.paymentApprovedAtVersion(2);
  await fixtures.forceNewProposalVersion(payment.id, {
    version: 3,
    amount: 500_000_000
  });

  const result = await executor.run({
    paymentId: payment.id,
    approvedVersion: 2
  });

  expect(result.kind).not.toBe("executed");
  expect(await provider.countTransfersFor(payment.id)).toBe(0);
});
```

Đối với T03, cần có một **nguồn ánh xạ hai tài khoản về cùng chủ thể thực**; nếu sản phẩm không có khả năng này, phải nêu rõ giới hạn và thiết kế kiểm soát bù trừ khi xem xét yêu cầu nghiệp vụ. Đối với T11, khả năng chống gửi trùng phụ thuộc hợp đồng idempotency hoặc cơ chế đối soát của dịch vụ ngoài, không thể chỉ dựa vào test tại API.

### Bằng chứng kiểm thử đầy đủ

Một kết quả PASS nên ghi: mã yêu cầu, các danh tính/actor đã dùng, dữ liệu đầu vào và version, chính sách áp dụng, điểm kiểm tra, trạng thái cuối, tác dụng phụ trong DB/queue/đối tác, và sự kiện audit. Khi một nhánh fail secure chặn một giao dịch, kiểm tra rằng **không có lệnh đã gửi âm thầm** trước khi API thông báo lỗi.

## 13. Tình huống áp dụng: thay đổi quyền production

Một nhóm phát triển quản lý hệ thống sản xuất. Quy trình hiện tại cho phép lập trình viên tự tạo yêu cầu cấp `cluster-admin`, tự gán vai trò, tự phát hành cấu hình và tự sửa log. Khi bị chiếm tài khoản hoặc mắc lỗi, một actor có thể mở rộng quyền rồi che giấu thay đổi.

Đề xuất tổ chức quy trình:

```mermaid
flowchart LR
    DEV["Kỹ sư đề xuất"] -->|"Nêu phạm vi + lý do"| REQ["Yêu cầu thay đổi"]
    REQ -->|"Kiểm tra quyền & xung đột"| APR["Người duyệt độc lập"]
    APR -->|"Phê duyệt đúng phiên bản"| PIPE["Pipeline có danh tính triển khai riêng"]
    PIPE -->|"Chỉ quyền cần thiết"| PROD["Tài nguyên production"]
    PROD --> LOG["Bằng chứng triển khai"]
    LOG --> REV["Người review / đối soát"]
```

**Ràng buộc cụ thể:**

- Kỹ sư đề xuất không tự duyệt yêu cầu của mình, kể cả khi có quyền review mã ở những thay đổi khác.
- Pipeline chỉ thực thi **artifact/manifest và phiên bản đã được duyệt**; một commit hoặc cấu hình mới cần vòng xác nhận mới theo chính sách.
- Vai trò deploy chỉ có quyền cập nhật các tài nguyên/namespace được phép; không có quyền thay toàn bộ IAM hoặc tự gán cluster-admin nếu nhiệm vụ không yêu cầu.
- Quyền tạo/sửa chính sách phê duyệt và quyền xóa log phải nằm dưới kiểm soát khác với người sửa mã hoặc người kích hoạt deploy.
- Những tác vụ bảo trì phải dùng **nâng quyền ngắn hạn**, không biến `cluster-admin` thành quyền mặc định của tài khoản developer hay CI.

**Đánh giá thực tế:** “Một người đã approve PR” chưa đủ nếu người đó không được ủy quyền cho loại thay đổi và phạm vi production đang xét. Một pipeline riêng cũng chưa đủ nếu kỹ sư có thể trực tiếp sửa secret của pipeline, thay đổi nhánh bảo vệ hoặc tự cấp quyền điều khiển deployment. Hãy lập bản đồ **quyền hiệu dụng**, không chỉ vai trò được mô tả trên giấy.

## 14. Bài tập thực hành

**Bối cảnh:** Một nền tảng cho phép tạo và duyệt yêu cầu hoàn tiền cho khách hàng. Hiện tại nhân viên hỗ trợ có quyền `refund.create`, `refund.approve`, `refund.execute`; backend chỉ kiểm tra role ở mỗi API và không lưu ai đã tạo/duyệt. Worker được phép chuyển tiền vào tài khoản nhận do payload queue cung cấp. Khi dịch vụ phân quyền lỗi, API có nhánh cho phép để tránh chậm xử lý.

Hãy thực hiện:

1. Xác định **tài sản, tác nhân và ít nhất bốn ranh giới tin cậy** trong luồng hoàn tiền.
2. Viết **ba security requirements** có thể kiểm thử để ngăn một actor tự hoàn tất, bảo vệ nội dung đã duyệt và giữ fail secure khi lỗi.
3. Thiết kế các trạng thái từ **đề xuất → phê duyệt → thực thi → đối soát**, chỉ rõ actor và điều kiện cho từng bước.
4. Lập ma trận quyền cho người tạo, người duyệt, worker và người đối soát; nêu các quyền cần bị từ chối ở mỗi vai trò.
5. Chỉ ra **ba đường vượt** có thể xuất hiện khi người tạo dùng tài khoản phụ, sửa payload sau duyệt hoặc tác động tới queue/worker.
6. Viết ít nhất **sáu kiểm thử**: ca hợp lệ, tự duyệt, sai hạn mức, thay đổi người nhận sau duyệt, lỗi policy, và retry sau timeout từ hệ thống thanh toán.
7. Đề xuất cách xử lý khi người duyệt vắng mặt mà vẫn có trách nhiệm rõ, và cách kiểm tra một tài khoản quản trị khẩn cấp không trở thành đường làm việc thường ngày.

**Gợi ý đối chiếu:** Giới hạn quyền theo nhiệm vụ và tài nguyên; lưu **chủ thể đã xác minh, snapshot và phiên bản yêu cầu**; người tạo không được phê duyệt cùng giao dịch; người duyệt không được âm thầm sửa nội dung; worker nhận job từ nguồn tin cậy, chỉ thực thi đúng phê duyệt hiện hành và xử lý idempotency. Khi không thể xác minh quyền, quy trình dừng ở trạng thái chờ, không phát lệnh hoàn tiền. Người đối soát xem kết quả thực tế từ nguồn đáng tin và không được sửa tùy ý cả bằng chứng lẫn giao dịch.

## 15. Checklist review kiến trúc trước khi triển khai

1. Một actor có thể **đề xuất, duyệt, thực thi và xác nhận** cùng hồ sơ bằng quyền trực tiếp hay gián tiếp nào?
2. Hệ thống phân biệt **tài khoản** với **con người hoặc bên kiểm soát thực sự** khi nghiệp vụ yêu cầu các cá nhân độc lập như thế nào?
3. Các hành động xung đột có được định nghĩa theo **từng loại giao dịch, hạn mức và mức rủi ro** không?
4. Điểm thực thi kiểm tra SoD là backend, dịch vụ hoặc cơ sở dữ liệu nào? Có route, batch job hoặc công cụ quản trị bỏ qua không?
5. Phê duyệt có ràng buộc **đúng nội dung, phiên bản, tài nguyên, actor và thời điểm** không?
6. Điều gì xảy ra khi hai request đồng thời, một phiên bản cũ được gửi lại hoặc một quyền bị thu hồi?
7. Một actor có thể tự đổi danh sách approver, cơ chế ủy quyền, policy, quyền của executor hoặc lịch sử audit không?
8. Khi hệ thống danh tính hoặc chính sách gặp lỗi, các hành động nhạy cảm có **fail secure** và không tạo tác dụng phụ không?
9. Phương án thay thế người duyệt và break-glass có điều kiện, thời hạn, trách nhiệm và bằng chứng kiểm tra lại không?
10. Có kiểm thử cả **đường đi hợp lệ, đường vượt, dữ liệu sau commit và tác dụng phụ bên ngoài** không?

## Ghi nhớ

**Ngăn một actor hoàn tất toàn bộ quy trình** yêu cầu phân tách trách nhiệm ở **cả cấp quyền lẫn cấp giao dịch cụ thể**. Một thiết kế SoD có hiệu lực phải xác minh actor thực sự, chặn tự phê duyệt ở backend, khóa nội dung và phiên bản đã duyệt, kiểm soát executor/đường quản trị, xử lý lỗi theo hướng không tự cấp quyền và duy trì bằng chứng đối soát độc lập. **Số bước trên giao diện hoặc số tài khoản khác tên không đủ**; hãy chứng minh bằng kiểm thử rằng một chủ thể đơn lẻ không thể vượt qua toàn bộ những kiểm soát bắt buộc trong phạm vi rủi ro đã xác định.
