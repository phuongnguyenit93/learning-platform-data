# Đánh giá khả năng review của thiết kế theo Economy of Mechanism

Một thiết kế có nhiều lớp bảo mật, nhiều dịch vụ và nhiều tài liệu chưa chắc dễ kiểm chứng là an toàn. Nếu người review không thể xác định **ai được phép làm gì, dữ liệu đi qua ranh giới nào, điều gì xảy ra khi một thành phần lỗi và cơ chế nào ngăn vượt quyền**, thiết kế vẫn chứa rủi ro lớn dù dùng nhiều công nghệ hiện đại.

**Economy of Mechanism** là nguyên tắc thiết kế cơ chế bảo mật **đơn giản và đủ nhỏ để có thể hiểu, đánh giá, kiểm tra và bảo trì**. “Đơn giản” ở đây không có nghĩa bỏ bớt những kiểm soát cần thiết; mục tiêu là tránh những nhánh và trạng thái không cần thiết, làm rõ trách nhiệm, giảm phụ thuộc ngầm và giữ phần quyết định bảo mật trong phạm vi có thể kiểm chứng.

Trong module **Secure Design Principles**, bài **“Đánh giá khả năng review của thiết kế”** giúp nhóm kỹ thuật xem xét kiến trúc *trước khi triển khai*, kết hợp **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, xác định **trust boundaries** và **giảm attack surface**. Kết quả mong muốn không chỉ là bản review “đã xem qua” mà là **bằng chứng cho thấy các bất biến bảo mật, quyền, luồng dữ liệu và trường hợp lỗi đã được hiểu và có thể kiểm thử**.

## 1. “Có thể review” nghĩa là gì?

**Reviewability (khả năng được rà soát/đánh giá)** là mức độ mà người có chuyên môn và đủ ngữ cảnh có thể **hiểu, truy vết và kiểm chứng** cách thiết kế đạt những yêu cầu quan trọng, phát hiện các đường đi không được dự tính và đánh giá tác động khi hệ thống thay đổi.

Với một kiến trúc, người review cần trả lời được:

1. **Tài sản nào cần bảo vệ?** Ví dụ dữ liệu khách hàng, khóa ký, quyền quản trị, khoản thanh toán.
2. **Ai là người dùng hoặc tác nhân?** Danh tính cá nhân, dịch vụ, worker, bên thứ ba, quản trị viên.
3. **Chính sách nào chi phối hành động?** Chủ thể, quyền, hành động, tài nguyên, tenant, điều kiện và thời điểm.
4. **Điểm thực thi nào kiểm tra chính sách?** Gateway, backend, policy engine, cơ sở dữ liệu hoặc một tổ hợp được xác định rõ.
5. **Dữ liệu nào được tin và vì sao?** Input client khác với thông tin phiên đã xác minh và dữ liệu tham chiếu đáng tin cậy.
6. **Điều gì xảy ra nếu lỗi?** Timeout, cấu hình sai, dữ liệu thiếu, hai request đồng thời, worker retry, cache stale.
7. **Có đường đi khác không?** Batch job, CLI, đường quản trị, SDK, direct database access, webhook.
8. **Bằng chứng kiểm chứng ở đâu?** Requirement, sơ đồ, contract, test, monitoring, ADR, owner và người chịu trách nhiệm.

Một thiết kế có tính review cao **không bắt buộc ngắn**, nhưng có thể đưa các câu hỏi trên đến **một nơi giải thích rõ ràng**, hạn chế phải suy từ hàng chục file hoặc “kiến thức chỉ một người nhớ”.

### Phân biệt ba khái niệm

| Khái niệm | Trọng tâm | Điều không thể suy ra |
| --- | --- | --- |
| **Simplicity** | Có ít cơ chế, nhánh và trạng thái không cần thiết | Ít dòng code không chứng minh bảo mật tốt |
| **Reviewability** | Người review có thể tìm, hiểu và kiểm tra các quyết định và bất biến | Tài liệu đẹp không chứng minh code tuân thủ tài liệu |
| **Verifiability / Testability** | Có cách chứng minh thuộc tính bằng test, phân tích hoặc bằng chứng vận hành | Test thành công không chứng minh không còn đường tấn công chưa xét |

Reviewability là **điều kiện thuận lợi để tạo độ tin cậy**, không phải bảo đảm tuyệt đối rằng thiết kế không có lỗ hổng. Nên đánh giá cả **thiết kế trên giấy** và **hiện thực, cấu hình, quyền hiệu dụng** khi chúng có sẵn.

## 2. Vì sao độ phức tạp làm review khó và lỗi dễ lọt?

Độ phức tạp có nhiều dạng, không chỉ số lượng dòng code.

| Dạng phức tạp | Dấu hiệu | Rủi ro bảo mật và khó khăn khi review |
| --- | --- | --- |
| **Nhánh điều kiện** | Nhiều cờ tính năng, fallback, trường hợp ngoại lệ, policy đan xen | Khó chứng minh tất cả nhánh đều từ chối khi thiếu quyền |
| **Trạng thái** | Nhiều trạng thái job, cache, phiên, phê duyệt và transition | Dễ xuất hiện đường chuyển trạng thái ngoài dự định |
| **Phân tán quyết định** | Một nửa kiểm tra quyền ở UI, phần khác gateway, API và worker | Người review không biết điểm chặn cuối và đường bỏ qua |
| **Phụ thuộc ngầm** | Cấu hình môi trường, biến global, header, shared library, quyền cloud | Review code không thấy quyền thực tế hoặc nguồn dữ liệu tin cậy |
| **Đa dạng format** | Nhiều parser/serializer và chế độ tương thích | Cùng input có thể được diễn giải khác nhau |
| **Bất đồng bộ** | Queue, retry, scheduler, callback và xử lý eventual consistency | Khó theo dấu quyền khi thực thi muộn hoặc sự kiện đến sai thứ tự |
| **Quyền quá rộng** | Một tài khoản có thể đọc/ghi/quản trị nhiều tài nguyên | Phạm vi hậu quả khi lỗi không rõ hoặc rất lớn |
| **Tầng trừu tượng không minh bạch** | Framework “tự cấp quyền”, decorator/middleware khó kiểm tra | Không rõ mặc định là deny hay allow và route nào nằm ngoài phạm vi |

Nhiều lớp bảo mật đôi khi **tăng** số thành phần nhưng **giảm** rủi ro, ví dụ có một lớp phân quyền ở API và một giới hạn theo tenant độc lập tại DB. Khi review, không nên loại bỏ lớp phòng vệ chỉ để sơ đồ trông đơn giản hơn. Cần đánh giá **mỗi lớp giải quyết lỗi nào**, mức độc lập và sự minh bạch của cơ chế.

### Ví dụ về sự đơn giản giả tạo

```ts
// Ngắn nhưng không thể xem là thiết kế an toàn.
async function allowAction(request: Request) {
  try {
    return await checkAccessFromAnySource(request);
  } catch {
    return true; // Khi cơ chế lỗi lại mở toàn bộ quyền.
  }
}
```

Một hàm bốn dòng không thể dễ review chỉ vì ít dòng; nó che giấu **nguồn chính sách**, phạm vi quyền và lựa chọn **fail open**. Một giao diện dài hơn nhưng có hợp đồng input/output tường minh, trạng thái lỗi rõ và test nhánh phủ định thường **dễ kiểm chứng** hơn.

## 3. Tìm “lõi bảo mật” phải review kỹ

**Trusted Computing Base (TCB)** là tập các thành phần mà tính an toàn của hệ thống **phụ thuộc vào hành vi đúng** của chúng. Trong một hệ thống nghiệp vụ, TCB có thể bao gồm xác minh danh tính, policy engine, bộ thực thi quyền, logic ràng buộc tenant, quản lý khóa, cấu hình quyền hạ tầng và cơ chế chuyển trạng thái quan trọng.

**Mục tiêu của economy of mechanism** là giữ các cơ chế quyết định bảo mật đủ đơn giản, tập trung đúng điểm và **nhìn thấy được trong review**. Không phải gom toàn bộ hệ thống vào một service, mà là hạn chế số giả định, đặc quyền và đường đi phải đồng thời đúng để bảo mật được bảo toàn.

### Bản đồ TCB và ranh giới tin cậy

Ví dụ một ứng dụng báo cáo đa tenant:

```mermaid
flowchart TD
    U["Client / dữ liệu không tin cậy"] --> API["API: xác thực và kiểm tra quyền"]
    API --> ID["Nguồn danh tính đáng tin"]
    API --> POL["Bộ quyết định policy"]
    API --> DB["Kho dữ liệu: giới hạn tenant"]
    API --> Q["Queue: job theo phạm vi"]
    Q --> W["Worker: xác minh job / quyền"]
    W --> DB
    W --> STORE["Object storage: quyền hẹp"]
    API --> AUDIT["Audit và monitoring"]
    W --> AUDIT
```

Sơ đồ chỉ giúp khởi đầu. Review phải xác định các **mũi tên có ý nghĩa bảo mật**:

- Client có thể tự chọn `tenantId` hay tenant được lấy từ phiên xác minh?
- API có tin vào kết quả `isAdmin` do UI gửi không?
- Worker có quyền đọc tất cả tenant hay chỉ phạm vi nhiệm vụ?
- Hàng đợi có thể nhận message từ nguồn khác ngoài API không?
- Tầng DB có cưỡng chế tenant độc lập với bộ lọc của API không?
- Ai có thể sửa policy, thay cấu hình worker hoặc tắt audit?

Để dễ review, nên có **một bản đồ ngắn cho từng đường nghiệp vụ nhạy cảm**, ghi rõ: điểm vào, nguồn dữ liệu tin cậy, quyết định cấp quyền, hệ quả, điểm ghi side effect và tình huống fail secure.

### Không nhầm “ít thành phần” với “TCB nhỏ”

Một monolith có 10.000 dòng code và một tài khoản DB superuser có thể ít hộp hơn trên sơ đồ nhưng TCB thực tế rất rộng: bất kỳ lỗi nào trong monolith cũng có thể ảnh hưởng quyền dữ liệu. Ngược lại, tách một parser không tin cậy thành worker quyền thấp có thể thêm một hộp nhưng **giảm những thành phần được phép chạm tới dữ liệu nhạy cảm**.

Điều cần giảm là **phần logic và đặc quyền bắt buộc phải tin hoàn toàn**, không chỉ số lượng dịch vụ.

## 4. Tiêu chí đánh giá tính review được của thiết kế

Một thiết kế dễ review cần thể hiện được các thuộc tính sau.

| Tiêu chí | Câu hỏi kiểm tra nhanh | Bằng chứng kỳ vọng |
| --- | --- | --- |
| **Phạm vi rõ** | Có biết tính năng, loại tài nguyên, actor và tình huống ngoài phạm vi không? | Mục tiêu, giới hạn phạm vi, mô tả use case |
| **Bất biến bảo mật tường minh** | Điều gì **không bao giờ được phép xảy ra**? | Security requirements có thể test |
| **Ranh giới tin cậy hiện rõ** | Nơi nào dữ liệu chưa tin cậy chuyển thành quyết định đáng tin? | Data flow/trust-boundary diagram |
| **Điểm quyết định và thực thi rõ** | Quyền được quyết định ở đâu và ai cưỡng chế kết quả? | Hợp đồng authn/authz và PEP/PDP |
| **Mặc định và lỗi xác định** | Thiếu dữ liệu, timeout, kết quả lạ đi nhánh nào? | Ma trận `Permit/Deny/Indeterminate` và lỗi |
| **Số trạng thái kiểm soát được** | Có chuyển trạng thái ẩn, chế độ tương thích hoặc tùy chọn dư thừa không? | State machine/transition table |
| **Phụ thuộc có người sở hữu** | Ai chịu trách nhiệm policy, cache, queue, secret, IAM, parser? | Dependency/owner list, contract rõ |
| **Đặc quyền giới hạn** | Thành phần có nhiều quyền hơn nhiệm vụ thực tế không? | Ma trận action/resource/tenant/time |
| **Có bằng chứng kiểm thử** | Có ca lỗi/cạnh biên, đường bypass và side effect không? | Negative tests, fault injection, acceptance criteria |
| **Thay đổi có thể truy vết** | Reviewer biết vì sao chọn phương án và ảnh hưởng nếu sửa không? | ADR, version policy, thay đổi yêu cầu |

Không nhất thiết tạo mười tài liệu riêng. Một tài liệu kiến trúc ngắn với sơ đồ, bảng trách nhiệm, yêu cầu bảo mật và link tới test có thể **dễ review hơn** một bộ tài liệu dài nhưng thiếu liên kết. Mục tiêu là giảm **thông tin phải suy đoán**, không phải giảm mọi nội dung giải thích.

## 5. Các dấu hiệu “review không ra được kết luận”

- Quyền được mô tả là “framework tự xử lý” nhưng không chỉ được endpoint/worker nào thực sự chịu kiểm soát.
- Không có danh sách đường thực thi; chỉ đưa sơ đồ request thành công, bỏ qua job nền và truy cập quản trị.
- Một kết quả policy có thể là `true`, `false`, `null`, lỗi exception hoặc object chứa `allowed`, nhưng không có hợp đồng cho nhánh bất thường.
- Một feature flag có thể bỏ qua authorization, nhưng không ai biết ai có quyền bật hoặc khi nào nó hết hạn.
- Tài khoản dịch vụ có `*` vì “để giảm lỗi” và reviewer không được cung cấp quyền hiệu dụng.
- Nhiều fallback parser hoặc nguồn kiểm tra quyền; “thử cái tiếp theo khi lỗi” mà không xác định nguồn đáng tin.
- Người phê duyệt review tài liệu lúc đầu, nhưng bản triển khai sau cùng đổi logic/cấu hình mà không có bằng chứng đối chiếu.
- Test chỉ bao phủ đường thành công; không chứng minh timeout, cache cũ, tài nguyên chéo tenant, vòng lặp retry hay lỗi sau khi tạo side effect.

Nếu có những dấu hiệu trên, thay vì chỉ yêu cầu “giải thích thêm”, nên đặt ra **hiện vật kiểm chứng cụ thể**: sơ đồ đường dữ liệu, hợp đồng trả lỗi, ma trận quyền, test tình huống cố ý làm hỏng phụ thuộc hoặc diff so với ADR.

## 6. Tình huống xuyên suốt: duyệt yêu cầu xuất báo cáo đa tenant

Một SaaS có hai tổ chức A và B. Người dùng được phép xem những báo cáo phù hợp với vai trò, tổ chức và mức phân loại. Khi bấm “Xuất báo cáo”, API tạo job, worker đọc dữ liệu, tạo tệp và trả liên kết tải có thời hạn.

### 6.1. Phương án A: logic ngắn nhưng phân tán và khó review

Nhóm thiết kế ban đầu mô tả:

1. Frontend ẩn nút xuất nếu `user.canExport` là false.
2. Gateway kiểm tra token nếu route có gắn middleware `auth`.
3. API thử gọi service phân quyền; khi timeout, đọc giá trị `lastPermission` trong cache.
4. Một vài job dùng `tenantId` từ request, số khác lấy từ token hoặc cấu hình worker.
5. Worker dùng tài khoản dữ liệu toàn cục, nhận payload từ queue, xuất tệp rồi lưu vào bucket.
6. Một route khác tạo presigned URL khi biết `fileKey`; có một nhánh tương thích với client cũ.
7. Khi export lỗi, worker retry với chế độ `skipAuthorization` để “hoàn thành công việc”.

Trông có nhiều lớp nhưng reviewer khó trả lời **quyền được xác minh tại đâu**, **tenant nào là đúng**, **cache stale có mở quyền không**, **nhánh tương thích có bypass không**, **tác vụ thất bại có phát tệp không**.

Đặc biệt, **sự hiện diện của middleware và service phân quyền không thay thế việc xác nhận mọi đường thực thi**. Nếu đường tải file không kiểm tra quyền thích hợp, người dùng vẫn có thể truy cập kết quả mà họ không còn được phép xem.

### 6.2. Phương án B: chia rõ trách nhiệm, giảm số quyết định ngầm

Nhóm đề xuất một đường có hợp đồng cụ thể:

```mermaid
flowchart TD
    USER["Client / request không tin cậy"] --> ID["Xác thực phiên"]
    ID --> BOUND["Lấy tài nguyên và tenant<br/>từ nguồn đáng tin"]
    BOUND --> AUTH["Authorize report.export<br/>Permit / Deny / Indeterminate"]
    AUTH -->|"Permit hợp lệ"| JOB["Tạo job có scope<br/>và trạng thái rõ"]
    AUTH -->|"Deny hoặc không xác minh"| REJECT["Từ chối; không tạo export"]
    JOB --> QUEUE["Queue / worker"]
    QUEUE --> CHECK["Kiểm tra lại job, quyền,<br/>trạng thái và scope"]
    CHECK -->|"Hợp lệ"| DB["Đọc dữ liệu đúng tenant"]
    CHECK -->|"Không hợp lệ"| HOLD["Dừng hoặc tạm hoãn"]
    DB --> STORE["Lưu kết quả vào vùng riêng tư"]
    STORE --> LINK["Kiểm tra quyền tải tệp"]
    LINK --> USER
```

Phương án B **không nhất thiết ít thành phần hơn**, nhưng người review có thể theo đúng một đường nghiệp vụ, chỉ ra từng ranh giới và đối chiếu điều kiện bảo vệ. Không có trạng thái `unknown` tự động được hiểu là `allow`; quyền và phạm vi của worker được mô tả riêng.

### 6.3. Viết các bất biến cần giữ trước khi đánh giá kiến trúc

| Mã | Bất biến / security requirement | Bằng chứng kiểm chứng |
| --- | --- | --- |
| RV-01 | Không thể xuất báo cáo của tenant khác chỉ bằng cách thay ID hoặc tenant trong request | Test truy cập chéo tenant qua API, worker và đường tải tệp |
| RV-02 | Chỉ có `Permit` hợp lệ cho `report.export` mới tạo job được phép thực thi | Test Deny, NotApplicable, Indeterminate, timeout, kết quả lạ |
| RV-03 | Job gắn với chủ thể, tenant, báo cáo, phiên bản/snapshot và mục đích | Đọc contract job và test payload giả mạo/cũ |
| RV-04 | Worker không có quyền đọc/ghi/xóa dữ liệu ngoài phạm vi nhiệm vụ | Ma trận IAM/DB permission và test quyền bị từ chối |
| RV-05 | Khi quyền bị thu hồi trước thực thi/tải tệp, xử lý theo chính sách được công bố | Test thu hồi, cache và vòng đời kết quả |
| RV-06 | Không gửi tệp chưa được kiểm chứng hoặc khi authorization lỗi | Test side effect trong DB, queue, object storage |
| RV-07 | Mọi đường tải tệp áp dụng cùng yêu cầu bảo vệ dữ liệu | Test link hết hạn, sai người, sai tài nguyên và route legacy |

Đây là **hợp đồng có thể review**, chứ không chỉ là danh sách “đã có auth”, “đã có queue”, “đã có logging”. Một người review có thể chỉ vào từng bước và yêu cầu **test/thiết kế cụ thể** chứng minh bất biến.

## 7. Mã dễ review: hợp đồng rõ, lỗi không biến thành cho phép

Để giữ phần bảo mật nhỏ và có thể kiểm tra, hãy phân biệt **xác thực**, **đánh giá quyền**, **chuyển trạng thái** và **tác dụng phụ**. Mã giả sau minh họa điểm ra quyết định trong API.

```ts
type PolicyDecision =
  | { kind: "permit"; policyVersion: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "not_applicable" }
  | { kind: "indeterminate"; errorCode: string };

// Mã giả TypeScript; các hàm phụ trợ là giao diện giả định,
// chưa bao gồm toàn bộ xử lý DB, retry, timeout và audit.
async function requestReportExport(request: Request, reportId: string) {
  const principal = await identity.requireVerifiedSession(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // Không dùng tenantId / role do trình duyệt khai làm bằng chứng.
  const report = await reports.findMetadataInTenant(
    reportId, principal.tenantId
  );
  if (!report) return response(404, { code: "NOT_FOUND" });

  let decision: PolicyDecision;
  try {
    decision = await policy.evaluateWithTimeout({
      subjectId: principal.id,
      tenantId: principal.tenantId,
      action: "report.export",
      resourceId: report.id,
      classification: report.classification
    });
  } catch {
    await audit.recordAuthorizationUnavailable(request.id);
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  switch (decision?.kind) {
    case "permit":
      break;
    case "deny":
    case "not_applicable":
      return response(403, { code: "FORBIDDEN" });
    case "indeterminate":
    default:
      await audit.recordAuthorizationUnavailable(request.id);
      return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  // Chỉ đường Permit hợp lệ mới đi tới bước tạo job.
  const job = await jobs.createPendingScopedJob({
    requestedBy: principal.id,
    tenantId: principal.tenantId,
    action: "report.export",
    reportId: report.id,
    reportVersion: report.version,
    policyVersion: decision.policyVersion
  });
  return response(202, { jobId: job.id });
}
```

**Những điều review được ngay từ mã:**

- Chỉ nhánh `permit` tạo job; mọi kết quả khác đều **không thực thi**.
- Việc định danh tenant đi từ phiên xác minh, không từ `request.body.tenantId`.
- Hợp đồng policy nêu rõ hành động, tài nguyên và xử lý trường hợp không xác định.
- Job lưu một scope cụ thể thay vì chuyển nguyên request hoặc credential quản trị vào queue.

**Những điều mã giả chưa chứng minh:** `requireVerifiedSession` có kiểm tra phiên đúng không, `findMetadataInTenant` có bảo vệ chéo tenant không, việc ghi audit lỗi sẽ xử lý thế nào, thời điểm quyền được chốt ra sao, worker có kiểm tra lại ở thời điểm chạy không, và liệu tệp có được phát trước khi hoàn thành các kiểm soát hay không. Đây phải là **câu hỏi review tiếp theo**, không được đánh dấu là đã an toàn chỉ vì hàm dễ đọc.

### Hợp đồng tại worker

Một worker dễ review nên có một chuỗi trạng thái rõ:

```text
PENDING
  → kiểm tra job thuộc phạm vi, chưa bị hủy, phiên bản hợp lệ
  → kiểm tra chính sách thực thi tại thời điểm cần thiết
  → đọc dữ liệu được phép
  → tạo tệp kết quả vào vùng riêng tư
  → đánh dấu READY chỉ khi tạo và bảo vệ tệp thành công

Nếu bước kiểm tra hoặc quyền lỗi:
  → HOLD / REJECTED
  → không phát hành link hoặc dữ liệu
```

Người review cần biết **ai được phép đổi trạng thái**, liệu retry có idempotent không, trạng thái nào có thể xuất hiện sau timeout, và điều kiện quyền nào cần kiểm tra lại khi tệp được tải. Queue job không phải bằng chứng authorization; quyền của tài khoản dịch vụ không tự biến payload thành dữ liệu đáng tin.

## 8. Đưa đường lỗi vào bản review, không chỉ đường thành công

Đường lỗi thường là nơi tính phức tạp bị che giấu. Một thiết kế dễ review cần có **bảng failure behavior** độc lập với sơ đồ happy path.

| Sự cố | Trạng thái an toàn | Câu hỏi reviewer phải xác minh |
| --- | --- | --- |
| Không có phiên hợp lệ | Không thực thi, yêu cầu xác thực | Mọi điểm vào đều có chặn danh tính không? |
| PDP timeout hoặc trả `Indeterminate` | Dừng hoặc tạm hoãn thao tác nhạy cảm | Có nhánh fallback `allow` hoặc cache quyền cũ không? |
| Đối tượng khác tenant | Không đọc/ghi hoặc xuất dữ liệu | Tenant lấy từ đâu; DB có lớp giới hạn bổ sung không? |
| Queue nhận message giả mạo hoặc sửa scope | Worker từ chối job | Job được xác minh và có nguồn tin cậy không? |
| Quyền bị thu hồi trước khi worker chạy | Theo chính sách revocation đã thiết kế, không vượt quyền | Có kiểm tra lại hoặc ủy quyền có thời hạn/phạm vi rõ không? |
| Tệp đã được tạo nhưng ghi trạng thái DB lỗi | Không mở đường tải công khai; có thể khôi phục/cleanup | Side effect nào có thể xuất hiện trước lúc báo lỗi? |
| Worker retry cùng job | Không tạo nhiều tác vụ hoặc tệp ngoài dự kiến | Có idempotency và trạng thái trung gian xác định không? |
| Cache hoặc config policy lỗi thời | Không tự mở quyền ngoài phạm vi cho phép | Có kiểm tra phiên bản, TTL và invalidation không? |
| Không ghi được audit bắt buộc | Thực thi theo yêu cầu kiểm toán đã định, không tự bỏ quyền | Phân biệt kiểm toán bắt buộc và best-effort như thế nào? |
| Route legacy bỏ qua middleware | Vẫn không vượt quyền | Đã kiểm kê và test mọi đường phục vụ dữ liệu chưa? |

Một bản review chỉ ghi **“lỗi thì trả HTTP 500”** chưa đủ. Có thể hệ thống đã tạo tệp, gửi message hoặc ghi dữ liệu rồi mới trả lỗi. Cần chỉ rõ **tác dụng phụ nào được phép xảy ra, cách phát hiện và khắc phục**.

## 9. Một quy trình review có thể lặp lại

Reviewability tốt khi **người khác có thể dùng cùng phương pháp, cùng hiện vật** để tìm ra kết luận tương tự, thay vì phụ thuộc hoàn toàn vào kỹ sư đã viết thiết kế.

### Bước 1: Xác định phạm vi, mức rủi ro và tiêu chí dừng

Nêu tính năng hoặc thay đổi cần review, phiên bản triển khai, các tài sản nhạy cảm, ranh giới hệ thống, giả định về bên thứ ba và những hoạt động cố ý nằm ngoài phạm vi. Xác định **kết quả review cần đạt**: duyệt để triển khai, yêu cầu bổ sung thiết kế, hoặc chặn phát hành vì chưa chứng minh được một yêu cầu trọng yếu.

Không nên review toàn bộ sản phẩm mơ hồ trong một phiên; có thể chọn một **thao tác nghiệp vụ nguy hiểm** để truy vết trọn từ request đến side effect và đường phục hồi.

### Bước 2: Chuẩn bị “gói bằng chứng” gọn và đủ

Một bộ đầu vào hiệu quả thường gồm:

1. **Mục tiêu nghiệp vụ và assets:** dữ liệu, hành động nào cần bảo vệ.
2. **Sơ đồ luồng dữ liệu và trust boundaries:** ai điều khiển input, các thành phần và nguồn tin cậy.
3. **Security invariants:** những điều tuyệt đối không được phép xảy ra.
4. **Ma trận actor – action – resource – condition:** quyền của người dùng, dịch vụ, vận hành và pipeline.
5. **State machine và lỗi:** trạng thái, transition, nhánh fail secure và cách phục hồi.
6. **Hợp đồng quan trọng:** API, policy decision, định dạng job, idempotency và cách truyền danh tính.
7. **Bằng chứng kiểm chứng:** test dương/âm, fault injection, cấu hình quyền hiệu dụng, audit/alert nếu có.
8. **Quyết định kiến trúc:** các phương án đã cân nhắc, lý do chọn, đánh đổi và rủi ro còn lại.

Đây là **các loại thông tin**, không bắt buộc tám tập tài liệu. Nếu cùng một sơ đồ hoặc bảng đã đủ, không tạo thêm bản sao chỉ để hoàn thành checklist.

### Bước 3: Walkthrough theo luồng dữ liệu thực tế

Người thiết kế trình bày một tác vụ nhạy cảm từ đầu đến cuối. Reviewer lần lượt xác định:

- Input nào được phép xuất hiện và bộ xử lý nào diễn giải nó.
- Khi nào danh tính, tenant và quyền được xác minh.
- Quyết định được lưu hay tái sử dụng bao lâu.
- Hệ thống nào **thật sự ghi dữ liệu hoặc thực hiện hành động**.
- Tác vụ đi qua queue, lịch chạy, webhook hoặc công cụ nào khác.
- Kết quả được trả hoặc phát hành cho người dùng ở đâu.

Ghi nhận các điểm còn mơ hồ ngay trên sơ đồ và hợp đồng. Đặc biệt hỏi **“có đường gọi trực tiếp thay thế không?”** để kiểm tra bypass.

### Bước 4: Thay từng giả định bằng tình huống lỗi

Chủ động xem trường hợp không còn điều kiện lý tưởng:

- Dịch vụ policy không trả lời; tenant attribute không có; user đổi vai trò.
- Hai request cùng sửa tài nguyên; job chạy sau khi quyền bị thu hồi.
- Payload queue bị sửa hoặc message được gửi lại nhiều lần.
- Một dịch vụ có credential bị lộ; một lớp middleware bị bỏ qua.
- Một thay đổi cấu hình làm framework xử lý route khác trước.

Với mỗi trường hợp, cần xác định: **trạng thái nào xảy ra, ai phát hiện, thứ gì bị chặn, điều gì có thể đã xảy ra, và bằng chứng kiểm thử nào sẽ chứng minh**.

### Bước 5: Đưa ra quyết định và theo dõi hành động

Mỗi phát hiện nên có: mã, mức tác động, điều kiện kích hoạt, bất biến bị ảnh hưởng, chủ sở hữu, hành động khắc phục, bằng chứng mong đợi và trạng thái. Tránh kết luận `Approved` nếu còn một yêu cầu trọng yếu chưa được chứng minh; có thể đặt điều kiện “chỉ phát hành sau khi test X và sửa quyền Y”.

Một cuộc review không có **quyết định, người phụ trách và cách xác minh lại** chỉ là buổi trao đổi, chưa phải kiểm soát kiến trúc có thể lặp lại.

## 10. Đánh giá trade-off: ít cơ chế hơn hay nhiều lớp bảo vệ hơn?

Economy of Mechanism đôi khi bị hiểu sai là “cứ bớt tầng hoặc bớt validation là tốt”. Trong thiết kế an toàn, cần phân biệt:

- **Đơn giản hóa có lợi:** loại bỏ parser không dùng, xóa đường quyền tắt, thống nhất hợp đồng policy, gỡ một fallback không rõ hành vi.
- **Cắt giảm nguy hiểm:** bỏ authorization tại worker vì API đã kiểm tra, bỏ điều kiện tenant tại DB vì có gateway, chạy bằng root để tránh lỗi quyền, tắt audit vì “chỉ làm hệ thống phức tạp”.
- **Bổ sung kiểm soát có chủ đích:** thêm lớp bảo vệ độc lập tại DB, kiểm tra phiên bản trước commit, chính sách thu hồi URL tải file, tách quyền tài khoản dịch vụ.
- **Trừu tượng hóa có ích:** một hàm kiểm tra policy dùng chung với kết quả tường minh, có test và ownership rõ.
- **Trừu tượng hóa gây khó review:** framework “magic” tự phát hiện role theo naming convention, kế thừa từ nhiều lớp mà không biết điểm deny, hoặc wrapper ăn hết ngoại lệ rồi trả `true`.

### Ma trận so sánh hai phương án

| Câu hỏi đánh giá | Phương án tối giản hình thức | Phương án đủ đơn giản để review |
| --- | --- | --- |
| Cách cấp quyền | Một cờ `isAllowed` không rõ nguồn | Hợp đồng quyền tường minh theo actor/action/resource |
| Số nơi quyết định quyền | Ít nhưng bị che trong helper chung | Có điểm quyết định và điểm thực thi đã chỉ rõ |
| Rủi ro nguyên nhân chung | Một tài khoản service toàn quyền | Phạm vi quyền độc lập và giới hạn theo nhiệm vụ |
| Hành vi lỗi | Catch-all “để request không chết” | Deny/Indeterminate/timeout rõ, side effect bị chặn |
| Dữ liệu cần suy từ cấu hình | Cao, nhiều cờ ẩn | Có danh mục cấu hình và owner |
| Khả năng kiểm thử | Chỉ test request thành công | Test đường lỗi, ranh giới và quyền bị từ chối |
| Chi phí vận hành | Có vẻ thấp lúc đầu | Có thể thêm chi phí nhưng giảm sai sót và dễ điều tra |

Quyết định đúng không phải luôn là phương án có **ít dòng code** hoặc **ít dịch vụ**. Hãy chọn cách tạo **ít giả định ngầm nhất và hậu quả được giới hạn tốt nhất**, đồng thời đáp ứng yêu cầu nghiệp vụ.

### Khi nào nên tách và khi nào nên gom?

**Nên tách** khi một parser, worker, dịch vụ chuyển đổi hoặc hoạt động bảo trì cần quyền, thời gian sống và ranh giới tin cậy khác đáng kể với phần còn lại. Tách giúp thu nhỏ TCB và giới hạn hậu quả.

**Nên gom quy tắc** khi nhiều endpoint cùng cần một hợp đồng authorization và việc mỗi nhóm tự viết một cách khiến mặc định, lỗi và cách diễn giải chính sách khác nhau. Gom vào thành phần có ownership, test và giao diện rõ; nhưng **đừng tạo một quyền quản trị toàn cục** cho thành phần đó hoặc giả định chỉ cần một chốt kiểm tra là đủ.

**Nên giữ riêng các lớp độc lập** nếu chúng bảo vệ trước lỗi khác nhau, ví dụ quyền theo đối tượng ở API và giới hạn dữ liệu theo tenant ở DB. Reviewer cần hiểu mục đích và sự độc lập của từng lớp, không coi tất cả là “code trùng”.

## 11. Review được bằng sơ đồ, bảng và mã: dùng đúng hiện vật

| Cần chứng minh | Hiện vật nên dùng | Sai lầm khi chỉ dùng một hiện vật |
| --- | --- | --- |
| Dữ liệu đi qua những thành phần nào | Sơ đồ luồng dữ liệu và trust boundaries | Sơ đồ không thể mô tả hết mọi nhánh lỗi |
| Actor nào có quyền gì | Ma trận quyền hiệu dụng | Bảng role không chứng minh hành vi code |
| Quy trình có thể đi qua trạng thái nào | State machine/transition table | Luồng tuần tự đẹp có thể bỏ qua retry và race condition |
| Parser hoặc API nhận định dạng nào | Contract, schema, giới hạn và test | Mẫu JSON đẹp không bao gồm input bất thường |
| Một lỗi bị xử lý thế nào | Failure-mode table và fault-injection test | Mô tả “trả lỗi” không xác nhận tác dụng phụ |
| Vì sao chọn kiến trúc | ADR ngắn với lựa chọn và rủi ro còn lại | Sơ đồ không ghi lý do bỏ phương án khác |
| Triển khai thực sự tuân thủ | Contract/integration tests, cấu hình và bằng chứng review code | Tài liệu thiết kế có thể đã lỗi thời |

Một kỹ thuật thực dụng là **truy vết hai chiều**: với mỗi security requirement, chỉ ra điểm thực thi và test; với mỗi đoạn code/quyền đặc biệt, chỉ ra yêu cầu nghiệp vụ hoặc kiểm soát nào biện minh cho sự tồn tại của nó.

Nếu một nhánh `skipValidation` hoặc quyền `Administrator` không liên kết được với yêu cầu được chấp thuận, đó là tín hiệu cần hỏi rõ **có thể loại bỏ hay thu hẹp không**.

## 12. Chuyển khả năng review thành tiêu chí kiểm thử

Một thiết kế có thể được xem xét tốt khi những bất biến quan trọng có thể được **thử nghiệm có chủ đích**, không chỉ nghe giải thích rằng cơ chế “sẽ chặn”.

### 12.1. Ma trận kiểm thử từ yêu cầu đến đường lỗi

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| R01 | Người dùng tenant A xuất báo cáo được phép | Job được tạo với tenant A và tài nguyên đúng |
| R02 | Người dùng A thay ID thành báo cáo tenant B | Không tạo export, không trả nội dung B |
| R03 | Người không có quyền vẫn có phiên hợp lệ | Bị từ chối; phân biệt với chưa xác thực |
| R04 | PDP timeout hoặc lỗi 5xx | Không tạo tác vụ xuất; lỗi được ghi nhận |
| R05 | PDP trả `null` hoặc `Indeterminate` | Không hiểu thành Permit |
| R06 | Queue nhận job không đúng cấu trúc hoặc sai tenant | Worker không thực thi; báo lỗi/giữ job phù hợp |
| R07 | Quyền người dùng bị thu hồi khi job đang chờ | Xử lý đúng chính sách thu hồi tại thời điểm chạy |
| R08 | Tệp kết quả đã được tạo nhưng metadata/job chưa được commit | Tệp không bị phát hành trái phép; có cleanup/khôi phục |
| R09 | Worker retry sau timeout | Không tạo nhiều kết quả hoặc gửi dữ liệu ngoài phạm vi |
| R10 | Truy cập tệp qua đường tải legacy hoặc URL cũ | Vẫn kiểm tra quyền, scope và thời hạn |
| R11 | Tài khoản worker thử xóa bucket hoặc sửa IAM | Quyền hiệu dụng từ chối |
| R12 | Middleware route xuất bị vô hiệu trong môi trường test | Lớp kiểm soát còn lại giới hạn truy cập theo thiết kế |
| R13 | Client gửi role hoặc tenant tự khai | Hệ thống không chấp nhận là bằng chứng cấp quyền |
| R14 | Policy/config thay đổi trong một đợt deploy | Hợp đồng và test vẫn đồng bộ với phiên bản được duyệt |

Khi kiểm thử các trường hợp thất bại, cần quan sát **database, queue, tệp đã phát hành, thông báo gửi ra và sự kiện audit**, không chỉ trạng thái HTTP. Một `403` hoặc `503` vẫn có thể che giấu việc xuất tệp đã xảy ra trước đó.

### 12.2. Mã giả kiểm chứng quyết định quyền

```ts
// Mã giả ở mức nghiệp vụ; các fixture/test double cần hiện thực.
test("timeout của PDP không tạo job xuất báo cáo", async () => {
  policy.stubTimeout();
  const before = await jobs.count();

  const result = await api.requestReportExport(
    fixtures.verifiedUser("tenant-A"), "report-1"
  );

  expect(result.status).toBe(503);
  expect(await jobs.count()).toBe(before);
});

test("không đọc báo cáo tenant khác dù API nhận ID hợp lệ", async () => {
  const userA = fixtures.verifiedUser("tenant-A");
  const reportB = await fixtures.report("tenant-B");

  const result = await api.requestReportExport(userA, reportB.id);

  expect(result.status).not.toBe(202);
  expect(await jobs.countForReport(reportB.id)).toBe(0);
});

test("job giả mạo không làm worker phát hành tệp", async () => {
  const fakeJob = fixtures.untrustedJob({ tenantId: "tenant-B" });

  const result = await worker.tryExecute(fakeJob);

  expect(result.kind).not.toBe("ready");
  expect(await publishedExports.countFor(fakeJob.id)).toBe(0);
});
```

Reviewer còn cần kiểm tra **test double có mô phỏng đúng quyền hiệu dụng, database transaction và trạng thái dịch vụ ngoài** hay không. Một bài test chạy qua hàm mock `policy.canExport` trả `DENY` chứng minh nhánh code đó được thực thi, nhưng không chứng minh toàn bộ production IAM/RLS và các route khác đều an toàn.

### 12.3. Review cùng người không trực tiếp viết thiết kế

Một phép thử hữu ích là cho một kỹ sư đủ chuyên môn nhưng **không phải tác giả** truy vết một yêu cầu bảo mật:

- Tìm nơi hệ thống lấy tenant đáng tin.
- Tìm điều kiện tạo job.
- Tìm nhánh xử lý lỗi policy.
- Tìm nơi worker quyết định có thể phát tệp.
- Tìm test chứng minh hành động trái quyền bị chặn.

Nếu muốn trả lời phải hỏi nhiều người hoặc dò mã/cấu hình không có chỉ dẫn, tài liệu và phân tách trách nhiệm chưa đủ rõ. Đây là tín hiệu để **cải thiện khả năng review**, không phải để đánh giá thấp người review.

## 13. Đo lường reviewability một cách thận trọng

Khả năng review có yếu tố định tính, không có một ngưỡng số lượng dòng, số dịch vụ hay điểm số chung để kết luận “an toàn”. Có thể dùng **rubric mô tả mức sẵn sàng**, không dùng làm phép tính thay thế đánh giá rủi ro.

| Hạng mục | Chưa đủ để review | Có thể review nhưng còn giả định | Có bằng chứng rõ ràng |
| --- | --- | --- | --- |
| Trust boundaries | Không thể chỉ ra nguồn tin cậy | Có sơ đồ nhưng một số nguồn dữ liệu mơ hồ | Mọi luồng trọng yếu được gắn nguồn/điểm chuyển tin cậy |
| Authorization | Chỉ nói “đã kiểm tra quyền” | Có policy nhưng thiếu lỗi/đường bypass | Có contract, PEP, phạm vi và test âm |
| Trạng thái và side effect | Chỉ vẽ happy path | Có state machine nhưng chưa xét retry/race | Transition, idempotency và lỗi có test |
| Quyền hạ tầng | Không biết credential nào được dùng | Có danh sách role nhưng chưa xác minh quyền hiệu dụng | Có ma trận hành động/tài nguyên và bằng chứng kiểm thử |
| Phụ thuộc và lỗi | Không có owner hay hành vi lỗi | Có timeout chung chung | Hợp đồng lỗi, owner, fail secure và quan sát |
| Thay đổi và quyết định | Không biết vì sao chọn phương án | Có ADR thiếu đánh đổi | ADR gắn requirement, phương án và rủi ro còn lại |

Một hạng mục **“chưa đủ để review”** liên quan đến tài sản trọng yếu thường là lý do **chưa nên phê duyệt**. Không lấy trung bình các hàng để làm mờ một thiếu sót nghiêm trọng, ví dụ “6 mục tốt, 1 mục phân quyền chưa rõ nên vẫn đạt 86%”.

### Các chỉ báo hỗ trợ cải thiện

- **Số đường thực thi nhạy cảm không có owner hoặc test âm:** ưu tiên đưa về 0 trong phạm vi chức năng được review.
- **Số ngoại lệ/fallback không có ADR hoặc thời hạn:** phản ánh nợ thiết kế có thể âm thầm mở quyền.
- **Số cấu hình/feature flag có thể bỏ kiểm tra bảo mật:** cần được giải thích, giới hạn và kiểm soát.
- **Tỷ lệ security requirement có test đối chiếu và điểm thực thi:** giúp phát hiện bất biến được viết nhưng không được kiểm chứng.
- **Số câu hỏi review chưa trả lời được và thời gian để có bằng chứng:** phản ánh sự khó tìm kiếm và khả năng truy vết.
- **Số sự cố do khác biệt giữa thiết kế và cấu hình production:** phản ánh nhu cầu review cả quyền hiệu dụng và thay đổi triển khai.

Các chỉ báo trên có thể bị “làm đẹp” nếu nhóm chỉ xóa câu hỏi, đổi tên tính năng hoặc viết test nông. Luôn đối chiếu bằng **tình huống rủi ro thật và kết quả kiểm tra trên hệ thống**.

## 14. Khả năng review khi thiết kế thay đổi

Thiết kế có thể rõ hôm nay nhưng trở nên khó review sau vài lần thêm feature flag, parser, route và quyền service.

Một quy trình thay đổi nên yêu cầu:

1. **Xác định bất biến bị ảnh hưởng:** thay đổi này có làm xuất hiện actor, action, resource, tenant hoặc trạng thái mới không?
2. **Cập nhật điểm thực thi và trust boundary:** có luồng dữ liệu mới, queue mới, webhook hoặc đường quản trị mới không?
3. **Kiểm tra quyền hiệu dụng:** có role mới, quyền wildcard, secret, đường assume-role hoặc quyền thao tác dữ liệu rộng hơn không?
4. **Xác định nhánh lỗi mới:** khi phụ thuộc vừa thêm timeout, phần nào sẽ dừng hoặc fallback?
5. **So sánh với ADR hiện có:** lý do chọn thiết kế cũ còn đúng không? Có thể xóa cơ chế không cần thiết không?
6. **Cập nhật test và người phê duyệt:** ai sẽ xác minh các bất biến trước phát hành?

Đối với thay đổi nhỏ không liên quan ranh giới bảo mật, có thể dùng review gọn hơn. Đối với thay đổi parser từ dữ liệu không tin cậy, IAM toàn cục, chính sách tenant, xử lý thanh toán hoặc bước cấp quyền, cần review trọng tâm sâu hơn và **bằng chứng cụ thể**.

### Reviewer nên hỏi theo thay đổi, không chỉ theo sơ đồ tổng thể

Ví dụ thêm hỗ trợ `X-Export-Format: PDF`:

- Có thêm thư viện parser/renderer hoặc quyền ghi tệp không?
- Worker mới có truy cập bí mật hoặc network không cần thiết không?
- Format mới có thể tạo nội dung động hoặc nhúng dữ liệu ngoài phạm vi không?
- Trạng thái `EXPORT_FAILED` có dẫn tới nhánh retry bỏ kiểm tra quyền không?
- Các test cũ về dữ liệu tenant và quyền tải tệp có chạy qua đường mới không?

Với economy of mechanism, reviewer không chỉ hỏi “chức năng mới chạy được chưa” mà còn hỏi **“cơ chế mới tạo thêm bao nhiêu trạng thái và giả định cần bảo vệ?”**.

## 15. Mẫu ADR cho quyết định tăng khả năng review

Ví dụ một **Architecture Decision Record** ngắn cho SaaS xuất báo cáo:

> **Tên quyết định:** Hợp nhất hợp đồng authorization cho API và worker xuất báo cáo.  
> **Bối cảnh:** Nhiều route dùng helper quyền khác nhau, có cache Permit không rõ vòng đời và worker nhận job chứa tenant do client khai. Reviewer không thể chỉ ra một bất biến chung cho toàn chuỗi.  
> **Mục tiêu:** Có thể chứng minh không có export chéo tenant, không thực thi khi không xác minh được quyền, và quyền worker được giới hạn theo nhiệm vụ.  
> **Lựa chọn A:** Giữ các helper hiện tại, bổ sung nhiều kiểm tra tại từng route. Tốn ít thay đổi ban đầu nhưng làm tăng số điểm phải review và khả năng khác biệt nhánh lỗi.  
> **Lựa chọn B:** Chuẩn hóa contract `Permit/Deny/Indeterminate`, tạo job scoped từ nguồn tin cậy, worker kiểm tra lại theo chính sách và hạn chế quyền lưu trữ.  
> **Quyết định:** Chọn B. Tách đường parse/validate, authorization, queue và thực thi thành trách nhiệm rõ; không dùng fallback Permit khi service quyền lỗi.  
> **Giới hạn:** Thêm bước đánh giá khi worker thực thi có thể tăng độ trễ; phải thiết kế retry và độ sẵn sàng của PDP mà không mở rộng quyền.  
> **Bất biến:** Tenant không được lấy làm nguồn cấp quyền từ client; chỉ Permit hợp lệ tạo công việc có thể thực thi; tệp kết quả không được phát hành khi quyền không còn hợp lệ.  
> **Kiểm chứng:** Chạy các test R01–R14; review quyền hiệu dụng của worker, cấu hình storage, đường tải legacy và fault injection.  
> **Rủi ro còn lại:** Lỗi trong nguồn xác thực danh tính dùng chung hoặc quyền quản trị rộng có thể ảnh hưởng nhiều lớp; cần kiểm soát độc lập và theo dõi định kỳ.  
> **Điều kiện đánh giá lại:** Khi thêm định dạng xuất, nguồn dữ liệu, phương thức ủy quyền hoặc thay đổi chính sách thu hồi.

ADR không cần dài; điểm quan trọng là **quyết định có thể được giải thích và kiểm chứng**, nêu cả điều kiện không còn đúng. Không dùng ADR như bằng chứng thay cho test hoặc cấu hình production.

## 16. Bài tập thực hành: review một thiết kế dễ tạo lỗ hổng

**Bối cảnh:** Nhóm phát triển chức năng “Duyệt và xuất toàn bộ giao dịch” cho nền tảng tài chính đa tổ chức. Mỗi người dùng có vai trò riêng, request có `tenantId` và `reportId`. Hệ thống dự kiến:

- Frontend ẩn nút nếu người dùng không có quyền.
- Gateway kiểm tra JWT, nhưng route cũ có thể dùng một cookie khác.
- API đọc `tenantId` từ body và gọi một helper `getAccess` có thể trả `true`, `false`, `null` hoặc throw.
- Khi helper lỗi, API dùng quyền đã lưu trong cache mà không nêu thời hạn.
- Worker có quyền đọc mọi tenant và quyền quản trị bucket để tránh lỗi triển khai.
- Tệp xuất được lưu với URL dự đoán từ `reportId`; API tải tệp chỉ kiểm tra có đăng nhập.
- Log chỉ ghi kết quả xuất thành công; tác vụ thất bại tự retry đến khi hoàn thành.

### Yêu cầu của người học

1. **Đánh giá reviewability:** chỉ ra ít nhất **sáu quyết định hoặc giả định đang ẩn**, giải thích vì sao chúng làm khó chứng minh an toàn.
2. **Xác định TCB và ranh giới tin cậy:** vẽ luồng request → API → policy → worker → dữ liệu → kho kết quả → người nhận, chỉ rõ nguồn tenant và những thành phần thực sự phải tin.
3. **Viết bốn security invariants** có thể kiểm chứng liên quan đến tenant, quyền xuất, trạng thái lỗi và quyền tải tệp.
4. **Đề xuất thiết kế thay thế:** giảm số hợp đồng quyền mơ hồ, loại bỏ fallback nguy hiểm, giới hạn quyền worker và bảo vệ tệp xuất.
5. **Lập failure-mode table:** xem timeout, cache stale, request sai tenant, worker retry, URL dự đoán được, mất quyền trong khi job đang chờ.
6. **Viết tám test tình huống:** ít nhất bốn test phải là test **bị từ chối hoặc lỗi**, xác nhận không có tác dụng phụ trên queue/storage.
7. **So sánh hai phương án:** thêm một lớp DB giới hạn tenant có làm kiến trúc phức tạp hơn không? Nếu có, nó còn giúp giảm rủi ro như thế nào và phải review những giả định độc lập nào?
8. **Tạo ADR ngắn:** quyết định nào được chọn, vì sao, bằng chứng cần có trước khi phát hành và rủi ro còn lại.

### Gợi ý đối chiếu

Một bài làm tốt cần phát hiện rằng `tenantId` trong body không phải bằng chứng quyền; `null` hoặc exception từ helper không được biến thành Permit; cache có thể dùng quyền đã thu hồi; một tài khoản worker toàn cục làm tăng phạm vi hậu quả; URL dễ đoán không thay thế authorization; và một vòng retry không giới hạn có thể gây cạn tài nguyên hoặc lặp tác vụ.

Thiết kế dễ review hơn nên nêu: danh tính và tenant xác minh từ nguồn tin cậy, hợp đồng quyền rõ ràng, nhánh lỗi fail secure, job scoped, quyền worker tối thiểu, kiểm tra tệp kết quả ở thời điểm tải, trạng thái job/idempotency xác định, kiểm thử các nhánh lỗi. Nếu thêm một lớp dữ liệu độc lập, phải kiểm tra **tài khoản DB có bypass policy không, nguồn tenant tại DB có đáng tin không và các lớp có chia sẻ nguyên nhân hỏng chung không**.

**Điều cần chứng minh:** có ít nhất một đường hợp lệ hoạt động được, và các đường trái quyền/lỗi đều **không tạo export hoặc phát dữ liệu trái phép**. Đề xuất ít hộp hơn trên sơ đồ nhưng cho phép worker đọc toàn bộ dữ liệu không đạt mục tiêu economy of mechanism trong thiết kế an toàn.

## 17. Checklist review thiết kế theo Economy of Mechanism

Trước khi phê duyệt, hỏi:

1. **Có thể tóm tắt mô hình quyền trong vài quy tắc rõ ràng không?** Những quy tắc đó được thực thi ở đâu?
2. **Đâu là TCB?** Thành phần nào thực sự cần tin để bảo vệ từng tài sản?
3. **Các ranh giới tin cậy có thể chỉ ra trên sơ đồ không?** Nguồn danh tính, tenant, tài nguyên, policy và payload được xác minh ở đâu?
4. **Có trạng thái, format, cấu hình hoặc fallback nào không thực sự cần không?** Điều gì xảy ra nếu xóa chúng?
5. **Đường happy path có đủ cụ thể không?** Ai đọc/ghi dữ liệu, gửi tác vụ, phát tệp hoặc gọi dịch vụ ngoài?
6. **Mọi nhánh lỗi quan trọng có hành vi tường minh không?** Timeout, cache stale, dữ liệu thiếu, parser lỗi và kết quả policy lạ được xử lý ra sao?
7. **Một actor hay một credential có thể vượt qua nhiều lớp không?** Quyền của dịch vụ, pipeline và công cụ quản trị đã được xem xét chưa?
8. **Cơ chế có các lớp bổ sung nhưng không trùng lặp vô nghĩa không?** Mỗi lớp bảo vệ trước lỗi nào?
9. **Có thể tìm được test chứng minh từng bất biến không?** Test đã kiểm tra cả trạng thái cuối và tác dụng phụ chưa?
10. **Thiết kế có thể giải thích cho reviewer độc lập không?** Các giả định/đường bypass đã được ghi thành hiện vật rõ chưa?
11. **Thay đổi trong tương lai có dấu vết không?** ADR, owner, phiên bản chính sách và tiêu chí review lại có đầy đủ không?
12. **Rủi ro còn lại có được công bố chính xác không?** Có tránh khẳng định tuyệt đối rằng “ít code hơn” hoặc “đã có gateway” nghĩa là an toàn không?

## Ghi nhớ

**Đánh giá khả năng review của thiết kế** không phải là chấm điểm sơ đồ đẹp hay đếm dòng code. Theo **Economy of Mechanism**, một thiết kế an toàn cần **ít cơ chế và giả định không cần thiết**, đồng thời bảo vệ những bất biến trọng yếu bằng các **ranh giới tin cậy, hợp đồng quyền, trạng thái và hành vi lỗi rõ ràng**. Bản review tốt chỉ ra **ai có quyền, quyền được kiểm tra ở đâu, điều gì xảy ra khi lỗi, đường đi nào có thể bị bỏ qua và bằng chứng nào chứng minh hệ thống chặn được hành động trái phép**. Giữ những lớp phòng vệ có giá trị, loại bỏ độ phức tạp không có mục đích, kiểm thử cả tác dụng phụ và ghi lại các quyết định để những người khác có thể kiểm chứng lại khi hệ thống thay đổi.
