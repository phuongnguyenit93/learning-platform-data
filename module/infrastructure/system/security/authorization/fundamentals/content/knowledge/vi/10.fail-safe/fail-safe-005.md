# Xử lý PDP unavailable: bảo vệ dữ liệu khi hệ thống quyết định quyền không sẵn sàng

Một API nhận yêu cầu duyệt hóa đơn. Người gọi đã đăng nhập, hóa đơn tồn tại, nhưng **Policy Decision Point (PDP)** bị timeout nên API không biết người này có đủ quyền hay không. Nếu API bỏ qua bước kiểm tra để tiếp tục phục vụ yêu cầu, một sự cố hạ tầng có thể biến thành truy cập trái phép. Ngược lại, nếu mọi lỗi PDP đều bị trả là “không có quyền”, đội vận hành sẽ khó phát hiện sự cố và người dùng nhận thông báo sai.

Trong authorization, **PDP unavailable** là tình huống thành phần đưa ra quyết định cấp quyền không thể cung cấp **quyết định đáng tin cậy, đúng thời hạn**. Nguyên tắc bảo vệ cơ bản là **chỉ thực thi thao tác nhạy cảm khi PEP đã nhận được Permit hợp lệ**. Khi không thể xác lập Permit, hệ thống **không thực hiện** thao tác đó; tùy nguyên nhân, có thể trả lỗi tạm thời, dùng bản policy cục bộ đã được chấp thuận hoặc chuyển sang một chế độ hoạt động giới hạn được thiết kế trước.

Bài thuộc chương **Fail-safe** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung liên hệ trực tiếp đến **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi tại server, quản lý policy và kiểm toán truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện các dạng không sẵn sàng của PDP: timeout, lỗi mạng, quá tải, crash, phiên bản policy không hợp lệ và lỗi phụ thuộc.
2. Phân biệt **Deny từ chính sách**, **NotApplicable**, **Indeterminate** và **không nhận được phản hồi PDP**.
3. Thiết kế hành vi **fail closed** tại PEP mà không đánh đồng lỗi hệ thống với việc người dùng bị thu hồi quyền.
4. Chọn và giới hạn các cơ chế tăng khả dụng: timeout, retry có kiểm soát, circuit breaker, replica PDP, local evaluation và last-known-good policy.
5. Đánh giá rủi ro dùng kết quả Permit trong cache khi role, membership, owner, trạng thái resource hoặc policy thay đổi.
6. Triển khai đường xử lý API để không đọc/trả dữ liệu nhạy cảm và không phát sinh tác dụng phụ khi chưa có Permit hợp lệ.
7. Thiết kế audit, metric, cảnh báo và kiểm thử lỗi để chứng minh **bảo mật vẫn giữ nguyên khi PDP không sẵn sàng**.

## 2. PDP, PEP, PAP và PIP phối hợp thế nào?

| Thành phần | Trách nhiệm trong phân quyền | Khi có sự cố |
|---|---|---|
| **PEP — Policy Enforcement Point** | Tại API/service, yêu cầu quyết định và thực thi Permit/Deny | Phải chặn thao tác chưa có Permit đáng tin cậy |
| **PDP — Policy Decision Point** | Đánh giá chính sách cho subject, action, resource và context | Có thể timeout, không phản hồi hoặc trả trạng thái Indeterminate |
| **PAP — Policy Administration Point** | Quản lý, kiểm duyệt và phát hành policy, phiên bản | Có thể không cấp được bản mới; PDP cần cơ chế xử lý phiên bản an toàn |
| **PIP — Policy Information Point** | Cung cấp role, membership, owner, tenant, trạng thái hoặc thuộc tính khác | Nếu không lấy được thuộc tính quan trọng, PDP không nên đoán để Permit |

Trong hệ thống nhỏ, PDP có thể là hàm policy chạy ngay trong ứng dụng; trong hệ thống lớn, nó có thể là service riêng. **PDP unavailable** vì thế không chỉ là “một HTTP service bị mất kết nối”. Nó cũng có thể là lỗi nạp policy, lỗi giải mã kết quả, lỗi nguồn thuộc tính hoặc tình huống không đáp ứng thời hạn quyết định.

Ví dụ yêu cầu **invoice:approve**:

- **Subject:** User U-17 thuộc tenant T-ALPHA, có role Approver.
- **Action:** invoice:approve.
- **Resource:** Invoice I-500, tenant T-ALPHA, trạng thái pending, creatorId=U-29.
- **Context:** Môi trường production, tenant đang hoạt động được server xác minh, thời điểm và policy version.
- **Quy tắc:** Chỉ approver cùng tenant được duyệt hóa đơn pending và không phải hóa đơn do chính mình tạo.

PEP có thể có đủ thông tin xác thực người dùng, nhưng vẫn chưa biết policy cuối cùng cho phép hành động. **Một principal hợp lệ không thay thế quyết định authorization**.

## 3. Phân biệt “Deny” với “không quyết định được”

Để xử lý đúng, cần tách lỗi nghiệp vụ, lỗi xác thực và trạng thái của thành phần policy.

| Kết quả | Ý nghĩa | PEP phải làm gì? | Phản hồi HTTP thường gặp |
|---|---|---|---|
| **Authentication thất bại** | Không có danh tính tin cậy khi API cần đăng nhập | Không tiếp tục thao tác bảo vệ | 401 và thử thách xác thực phù hợp |
| **Permit** | PDP trả quyết định cho phép hợp lệ với yêu cầu hiện tại | Tiếp tục trong phạm vi cho phép | 2xx hoặc kết quả nghiệp vụ tương ứng |
| **Deny** | Policy áp dụng và từ chối hành động | Chặn thao tác | 403; đôi khi 404 để che sự tồn tại resource |
| **NotApplicable** | Không có rule áp dụng hoặc không có grant phù hợp ở phạm vi đang đánh giá | Không tự coi là Permit; kết hợp theo policy rồi mặc định từ chối | Thường 403 sau khi đánh giá cuối |
| **Indeterminate** | Không thể đánh giá chắc chắn do thiếu thuộc tính, lỗi policy hoặc phụ thuộc | Không thực thi; ghi sự cố | Có thể 503/500 tùy nguồn lỗi |
| **Không có phản hồi PDP** | Timeout, lỗi mạng, crash hoặc từ chối kết nối | Không suy diễn Permit hay Deny; chặn tác động | Thường 503, có thể chọn mã lỗi phù hợp với hợp đồng API |

**Deny hợp lệ** và **không sẵn sàng** đều ngăn thực thi nhưng có ý nghĩa vận hành khác nhau. Nếu PDP trả Deny vì người dùng thiếu quyền, API có thể trả 403. Nếu PDP không thể kiểm tra, trả 503 với mã lỗi chung như **AUTHORIZATION_UNAVAILABLE** thường giúp client và đội vận hành biết đây là sự cố tạm thời. Không phải mọi lỗi kết nối đều nên trả 403.

Lưu ý về thuật ngữ: một số policy engine dùng các kết quả **Permit, Deny, NotApplicable, Indeterminate** theo mô hình nhiều trạng thái; một số khác chỉ trả boolean. Cách đặt tên không quan trọng bằng **ngữ nghĩa quyết định cuối cùng** và việc PEP không cho phép nếu thiếu Permit hợp lệ.

### 3.1. Không coi timeout là Deny có nguồn gốc chính sách

Nếu mọi timeout được ghi thành **Deny: INSUFFICIENT_PERMISSION**, số liệu sẽ làm người quản trị hiểu nhầm rằng người dùng không có quyền. Hãy ghi nhận chính xác hơn:

- **Decision outcome:** Không có Permit hợp lệ.
- **Failure class:** PDP_TIMEOUT hoặc PDP_UNAVAILABLE.
- **Response:** Từ chối thực thi và trả lỗi tạm thời thích hợp.
- **Audit:** Liên kết tới request, actor, action và chính sách/endpoint đã thử sử dụng.

Việc phân biệt này không làm lỏng chính sách: request vẫn bị chặn, đồng thời chẩn đoán sự cố chính xác.

## 4. Fail closed và fail open: ý nghĩa thực tế

**Fail closed** trong authorization nghĩa là: **khi không chứng minh được yêu cầu được cấp quyền, PEP không để hành động bảo vệ xảy ra**. Điều này áp dụng khi PDP không sẵn sàng, không có policy hợp lệ, thiếu thuộc tính quan trọng hoặc lỗi xác minh kết quả.

**Fail open** nghĩa là cho request đi tiếp dù bước authorization không hoàn tất. Đây là một rủi ro cao vì attacker có thể tận dụng sự cố hoặc kích hoạt lỗi để vượt quyền.

~~~mermaid
flowchart TD
    A["Request đến API"] --> B["AuthN và principal đáng tin cậy"]
    B --> C["PEP gọi PDP với deadline"]
    C --> D{"Kết quả có hợp lệ?"}
    D -- "Permit" --> E["Thực thi action trong phạm vi đã kiểm tra"]
    D -- "Deny" --> F["Không thực thi, phản hồi từ chối"]
    D -- "NotApplicable" --> G["Không có grant: từ chối mặc định"]
    D -- "Indeterminate" --> H["Không thực thi, ghi lỗi policy"]
    D -- "Timeout / unavailable" --> I["Không thực thi, phản hồi lỗi tạm thời"]
~~~

**Bất biến quan trọng:**

> **Enforce(request) chỉ được tiếp tục khi AuthorizationDecision(request) = Permit hợp lệ.**

Không có Permit hợp lệ không nhất thiết đồng nghĩa phải trả cùng một status code. Có thể trả 403, 404 hoặc 503 theo nguồn lỗi và hợp đồng API, nhưng **không được đọc/trả dữ liệu nhạy cảm hoặc cập nhật dữ liệu**.

### 4.1. Có hành động nào vẫn hoạt động được khi PDP bị lỗi?

Có, nếu chúng được **thiết kế sẵn để không phụ thuộc vào quyết định cấp quyền từ PDP đang gặp sự cố**. Ví dụ:

- Endpoint **healthz** chỉ trả thông tin vận hành không nhạy cảm.
- Trang hướng dẫn hoặc tài liệu thực sự được công khai theo policy mặc định đã triển khai.
- Các phép tính thuần cục bộ không truy cập tài nguyên được bảo vệ.
- Một luồng đọc giới hạn do **policy cục bộ đã được kiểm duyệt** và đánh giá độc lập, nếu tổ chức chấp nhận rủi ro của chế độ đó.

Đó là phân loại mức độ bảo vệ của endpoint **trước khi xảy ra sự cố**, không phải quyết định bất chợt “PDP chết thì cho mọi người xem tạm”. Với một endpoint cần AuthZ động theo user, tenant hoặc owner, không thể tự chuyển nó thành endpoint công khai.

### 4.2. Availability cũng là mục tiêu, nhưng phải có giới hạn

Fail closed có thể làm gián đoạn chức năng hợp lệ. Vì vậy cần thiết kế **PDP đủ khả dụng** và kế hoạch dự phòng từ trước. Việc cân bằng availability không nên thực hiện bằng cách tự động trả Permit cho mọi request khi PDP lỗi.

Với hệ thống đặc thù cần xử lý khẩn cấp, có thể có **break-glass** hoặc **policy khẩn cấp** được phê duyệt sẵn, với định danh riêng, phạm vi hẹp, thời hạn, xác thực bổ sung và audit. Đây là một **đường cấp quyền được định nghĩa rõ**, không phải “fail open”. Không nên kích hoạt cơ chế ấy chỉ dựa trên lỗi timeout mà không kiểm tra chủ thể và điều kiện áp dụng.

## 5. Các nguyên nhân khiến PDP unavailable

| Nhóm nguyên nhân | Dấu hiệu quan sát | Biện pháp phù hợp |
|---|---|---|
| **Network/connection** | Connection refused, DNS lỗi, TLS handshake thất bại | Kết nối bảo mật, service discovery đáng tin, replica ở vùng khác nếu phù hợp |
| **Latency và timeout** | Quyết định không về trước deadline của API | Deadline ngắn, tối ưu policy/PIP, kiểm tra phân bổ thời gian |
| **Quá tải** | Queue request dài, 429/503, CPU tăng | Rate limit, bulkhead, autoscaling, circuit breaker |
| **PDP process crash/restart** | Liveness/readiness lỗi, container restart | Replica độc lập, rolling update an toàn |
| **Policy bundle lỗi** | Không parse/verify được version mới | Không kích hoạt artifact lỗi, giữ bản đã xác minh hợp lệ theo thiết kế |
| **PIP phụ thuộc lỗi** | PDP không lấy được role/owner/membership | Trả Indeterminate hoặc lỗi tương đương; không suy đoán quyền |
| **Authentication giữa PEP–PDP lỗi** | mTLS/certificate hết hạn, token sai audience | Kiểm tra rotation, trust, identity và quyền gọi PDP |
| **Sai cấu hình môi trường** | PEP trỏ PDP staging, policy version khác, thiếu tenant context | Kiểm tra cấu hình, version drift và canary |
| **Sai dữ liệu phản hồi** | Thiếu decision/effect, version không hợp lệ | Coi như không có Permit đáng tin; chặn |
| **Triển khai không tương thích** | PEP/PDP dùng schema khác nhau | Version API contract, kiểm thử tương thích, rollback |

Khả dụng của **PDP endpoint** chỉ là một phần. Nếu PDP trả HTTP 200 nhưng sử dụng policy không hợp lệ, không lấy được thuộc tính bắt buộc hoặc trả quyết định cho sai resource, PEP vẫn không nên coi đó là Permit.

## 6. Chính sách phản hồi cho từng loại request

Ví dụ với ứng dụng hóa đơn:

| Request | PDP unavailable | Hành vi an toàn |
|---|---|---|
| GET invoice chi tiết của user | Không kiểm tra được object-level/tenant | Không trả nội dung; phản hồi lỗi tạm thời |
| PATCH thay số tiền trên invoice | Không có quyết định ghi | Không UPDATE |
| POST approve invoice | Không kiểm tra được role/SoD/status | Không duyệt, không enqueue job |
| GET /invoices danh sách | Không xác định được từng item được phép xem | Không truy vấn toàn bộ rồi trả về |
| POST /invoices/export | Không xác minh được phạm vi export/job | Không phát sinh file chứa dữ liệu chưa được cấp quyền |
| GET công bố thông tin công khai có policy local rõ | Không phụ thuộc PDP từ trước | Có thể phục vụ theo policy public cố định |
| API nội bộ của workload | Token service hợp lệ nhưng thiếu AuthZ | Không coi machine-to-machine authentication là Permit |
| Job đã xếp hàng trước sự cố | Chưa chắc quyền hiện còn hiệu lực khi chạy | Áp dụng hợp đồng quyền của job; có thể hoãn và thử lại có giới hạn |

Sự khác biệt giữa **read** và **write** có thể ảnh hưởng đến kế hoạch dự phòng: với read, có thể dùng snapshot đã được đánh giá theo chính sách rõ; với write nhạy cảm, thường cần kiểm tra trạng thái hiện hành trước cập nhật. Tuy nhiên **đọc cũng có thể làm lộ dữ liệu**, nên không có quy tắc chung “GET thì được fail open”.

## 7. Thiết kế timeout, retry và circuit breaker

PEP cần tránh chờ PDP vô hạn. Một request giữ tài nguyên quá lâu có thể tạo quá tải dây chuyền và làm tăng lỗi trên toàn dịch vụ.

### 7.1. Deadline có giới hạn

Đặt deadline cho việc lấy quyết định dựa trên ngân sách độ trễ của API và mục tiêu vận hành. Ví dụ minh họa: endpoint có SLO 500 ms có thể dành **150 ms** cho bước kiểm tra quyền, sau đó chặn request nếu không có quyết định. Đây chỉ là con số mẫu; thời hạn thực tế cần đo theo độ trễ mạng, PDP và PIP.

Chỉ đặt timeout trên promise ở PEP chưa chắc hủy xử lý ở PDP. Khi thư viện hỗ trợ, **truyền AbortSignal/cancellation/deadline xuống HTTP client** để tránh tác vụ thừa tiếp tục tiêu tài nguyên.

### 7.2. Retry cần có giới hạn

Retry có ích khi lỗi tạm thời, nhưng có thể gây **retry storm** nếu nhiều request đồng loạt lặp lại và làm PDP đang quá tải nặng hơn.

Một chiến lược hợp lý:

- Retry chỉ với lỗi có khả năng tạm thời, như mất kết nối ngắn hoặc 503.
- Tổng thời gian retry vẫn phải nằm **trong deadline chung**.
- Dùng backoff nhỏ, có jitter khi phù hợp; hạn chế số lần và số request đang chờ.
- Không tự retry mọi thao tác ghi của ứng dụng khi không rõ idempotency; quyết định PDP là truy vấn quyền, còn việc ghi nghiệp vụ là một tác vụ khác.
- Không retry để “tìm một PDP khác có thể trả Permit” rồi chọn kết quả thuận lợi hơn nếu các PDP đang dùng policy khác nhau.

**Deny hợp lệ không phải lý do để retry**. Retry Deny cho đến khi gặp một phiên bản policy hoặc instance khác trả Allow có thể phá vỡ quy tắc quyền.

### 7.3. Circuit breaker và bulkhead

Khi tỷ lệ timeout/lỗi vượt ngưỡng, **circuit breaker** có thể ngăn PEP tiếp tục gửi hàng nghìn request chắc chắn thất bại. Trong trạng thái mở, PEP trả lỗi có kiểm soát hoặc áp dụng **chính sách fallback đã được phê duyệt**, không tự trả Permit.

**Bulkhead** phân tách ngân sách tài nguyên cho việc gọi PDP, không để request đợi policy chiếm toàn bộ connection/thread pool của API. Hạn mức và giới hạn concurrent call ngăn hỏng một phụ thuộc kéo sập phần còn lại.

~~~mermaid
flowchart LR
    C["Client"] --> P["PEP / API"]
    P --> L{"Circuit breaker?"}
    L -- "Closed / half-open" --> D["PDP pool với deadline"]
    L -- "Open" --> X["Không Permit: phản hồi tạm thời"]
    D --> Y{"Quyết định hợp lệ?"}
    Y -- "Permit" --> A["Thực thi action"]
    Y -- "Deny" --> B["Từ chối"]
    Y -- "Lỗi / timeout" --> X
~~~

**Half-open** chỉ nên gửi số nhỏ yêu cầu thăm dò; không tự cấp quyền khi kiểm tra đường truyền còn chưa chắc chắn. Quyết định cuối vẫn phải dựa trên Permit đã được xác minh.

## 8. Ví dụ TypeScript: fail closed khi PDP timeout

Giả sử middleware **requireAuthentication** đã xác minh user và membership tenant, tạo **req.principal** từ nguồn tin cậy. Backend có endpoint duyệt hóa đơn, phải kiểm tra action **invoice:approve** trên invoice cụ thể. Đoạn mã sau minh họa xử lý **PDP remote** với timeout; các hàm truy vấn, audit, policyClient và cập nhật có điều kiện là giao diện của hệ thống cần triển khai thật.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Principal = {
  id: string;
  tenantId: string; // Membership đã được server xác minh
  permissions: ReadonlySet<string>;
};

type InvoiceMetadata = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "paid";
  version: number;
};

type PdpDecision = {
  effect: Effect;
  policyVersion: string;
  requestId: string;
};

const acceptedEffects: readonly Effect[] = [
  "Permit",
  "Deny",
  "NotApplicable",
  "Indeterminate",
];

function isDecision(value: unknown): value is PdpDecision {
  if (!value || typeof value !== "object") return false;
  const d = value as Partial<PdpDecision>;
  return (
    acceptedEffects.includes(d.effect as Effect) &&
    typeof d.policyVersion === "string" &&
    d.policyVersion.length > 0 &&
    typeof d.requestId === "string" &&
    d.requestId.length > 0
  );
}

async function checkWithDeadline(
  subject: Principal,
  invoice: InvoiceMetadata,
  requestId: string
): Promise<PdpDecision> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 150);

  try {
    // policyClient được cấu hình TLS/mTLS hoặc cơ chế xác thực tin cậy.
    const response: unknown = await policyClient.decide(
      {
        subject: {
          id: subject.id,
          tenantId: subject.tenantId,
        },
        action: "invoice:approve",
        resource: invoice,
        context: { requestId, environment: "production" },
      },
      { signal: controller.signal }
    );

    // Không chấp nhận quyết định không gắn với đúng lần kiểm tra.
    if (!isDecision(response) || response.requestId !== requestId) {
      throw new Error("INVALID_PDP_RESPONSE");
    }
    return response;
  } finally {
    clearTimeout(timeout);
  }
}

app.post(
  "/api/invoices/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;
    const requestId = req.requestId as string;

    // Chỉ lấy metadata cần thiết trong tenant của principal.
    // Không công bố invoice hoặc thực thi UPDATE trước khi có Permit.
    const invoice = await invoices.findMetadataByIdAndTenant(
      req.params.id,
      subject.tenantId
    );
    if (!invoice) return res.sendStatus(404);

    let decision: PdpDecision;
    try {
      decision = await checkWithDeadline(subject, invoice, requestId);
    } catch (error) {
      await auditSafely({
        requestId, actorId: subject.id, action: "invoice:approve",
        resourceId: invoice.id, outcome: "UNAVAILABLE",
        reason: "PDP_UNAVAILABLE_OR_INVALID",
      });

      // Không suy ra Permit từ session, role hoặc lỗi PDP.
      return res.status(503).json({
        code: "AUTHORIZATION_TEMPORARILY_UNAVAILABLE",
      });
    }

    await auditSafely({
      requestId, actorId: subject.id, action: "invoice:approve",
      resourceId: invoice.id, outcome: decision.effect,
      policyVersion: decision.policyVersion,
    });

    if (decision.effect === "Deny" ||
        decision.effect === "NotApplicable") {
      return res.status(403).json({ code: "ACCESS_DENIED" });
    }

    if (decision.effect !== "Permit") {
      return res.status(503).json({
        code: "AUTHORIZATION_TEMPORARILY_UNAVAILABLE",
      });
    }

    // Permit được gắn với metadata đã đánh giá.
    // UPDATE có điều kiện tránh duyệt lại, sai tenant hoặc dữ liệu cũ.
    const updated = await invoices.approveIfVersionAndStatusMatch({
      invoiceId: invoice.id,
      tenantId: subject.tenantId,
      expectedVersion: invoice.version,
      expectedStatus: "pending",
      actorId: subject.id,
    });
    if (!updated) {
      return res.status(409).json({ code: "INVOICE_STATE_CHANGED" });
    }
    return res.status(200).json({ id: invoice.id, status: "approved" });
  }
);
~~~

**Giới hạn cần hiểu rõ:** Đây là minh họa, không phải hệ thống production hoàn chỉnh. Đoạn mã giả định policyClient trả kết quả từ PDP đã được xác thực; trong triển khai thực, cần bảo đảm **response liên hệ đúng subject/action/resource/request**, phiên bản policy đáp ứng yêu cầu hiệu lực và mọi obligation/constraint của PDP được thực thi. Middleware phải tạo principal tin cậy; repository và cập nhật có điều kiện phải bảo vệ tenant/owner/trạng thái.

Trong ví dụ, auditSafely là hàm ghi audit được thiết kế không làm lộ secret. Hệ thống có yêu cầu audit bắt buộc phải định nghĩa **hành vi khi audit thất bại**; nếu không thể thực hiện thao tác khi thiếu audit, kiểm tra ghi audit cần nằm trong quy trình transaction hoặc cơ chế tương đương.

Đoạn mã cũng giả định **invoice.metadata đã đủ để PDP quyết định** và trạng thái thay đổi sau đó được xử lý bằng kiểm tra có điều kiện. Với quyền động dựa trên quan hệ/membership có thể bị thu hồi giữa quyết định và cập nhật, hệ thống cần chiến lược phiên bản quyền hoặc kiểm tra lại gần thời điểm ghi; chỉ kiểm tra invoice version chưa xử lý mọi biến động quyền.

### 8.1. Vì sao không viết “catch { return allow }”?

~~~ts
// SAI: Lỗi PDP trở thành quyền truy cập.
async function canApprove(request: unknown) {
  try {
    return (await policyClient.decide(request)).effect === "Permit";
  } catch {
    return true; // Fail open
  }
}
~~~

Lỗi mạng, timeout hoặc sự cố PIP có thể bị kích hoạt đúng lúc người gọi đang cố vượt quyền. Cách xử lý sai biến sự cố vận hành thành một đường bypass authorization.

### 8.2. Khi nào trả 503 thay vì 403?

Nếu PDP đã trả **Deny**: 403 (hoặc 404 theo chính sách che sự tồn tại) diễn đạt người gọi không được phép. Nếu PDP **không đưa ra quyết định đáng tin cậy**: 503 diễn đạt sự cố phụ thuộc tạm thời. Dùng mã lỗi chung và tránh tiết lộ thông tin về resource ngoài phạm vi.

Client có thể được hướng dẫn retry trong giới hạn sau sự cố 503. Tuy nhiên, với thao tác ghi, **idempotency key** hoặc cơ chế xử lý lặp phải được xác định, vì 503 từ lớp khác trong hệ thống đôi khi có thể xảy ra sau khi công việc đã bắt đầu. Trong đường kiểm tra authz ở ví dụ, PEP chặn trước cập nhật, nhưng không nên suy ra mọi 503 của cả API đều chắc chắn không có tác dụng phụ.

## 9. Last-known-good policy và cached decision khác nhau

Hai cơ chế thường được nhắc đến khi PDP khó truy cập nhưng có rủi ro khác nhau:

| Cơ chế | Thứ được giữ lại | Cách dùng an toàn hơn |
|---|---|---|
| **Last-known-good policy** | Bộ quy tắc/bundle đã được ký hoặc xác minh, từng được phê duyệt | Chạy **PDP cục bộ** với thuộc tính hiện hành, theo giới hạn phiên bản và thời hạn đã định |
| **Cached Permit decision** | Kết quả cho phép một yêu cầu cũ | Chỉ tái sử dụng khi policy, principal, action, resource, context và điều kiện hiệu lực vẫn đáp ứng hợp đồng cache |
| **Cached Deny decision** | Kết quả từ chối cũ | Có thể làm người dùng bị từ chối dù quyền vừa được cấp; cần TTL/invalidation |
| **Fallback rule cứng tại PEP** | Chính sách bảo vệ tối thiểu đã được kiểm duyệt | Chỉ dùng cho hành động và ngữ cảnh mà rule đủ thông tin để quyết định an toàn |

**Last-known-good policy không đồng nghĩa với cached Permit**. Bộ policy cục bộ vẫn có thể đánh giá **subject mới và resource hiện hành**, nếu có đủ PIP/thuộc tính. Cached Permit chỉ phản ánh một lần kiểm tra trước và có thể nhanh chóng trở nên lỗi thời.

### 9.1. Các điều kiện khi dùng policy cục bộ

Chỉ dùng fallback sang policy cục bộ nếu:

1. Policy bundle đã được **phê duyệt, xác minh tính toàn vẹn và tương thích schema**.
2. Có quy định rõ **độ tuổi tối đa/phiên bản tối thiểu** và điều kiện khi có policy thu hồi quyền khẩn cấp.
3. PDP cục bộ có đủ thuộc tính **hiện hành, đáng tin cậy** để đánh giá RBAC/ABAC/object-level/tenant.
4. PEP chỉ chấp nhận Permit từ bộ đánh giá cục bộ khi **hợp đồng hệ thống cho phép** fallback.
5. Audit ghi rõ quyết định dùng **local policy version**, trạng thái degraded và nguồn thuộc tính.
6. Khi local policy quá cũ hoặc mất dữ liệu quan trọng, yêu cầu vẫn bị chặn.

Ví dụ: một rule đọc dữ liệu công khai được đóng gói cùng ứng dụng có thể tiếp tục hoạt động khi service PDP remote lỗi. Ngược lại, việc dùng policy ba ngày tuổi để cho phép thay đổi quyền Admin hoặc xuất toàn bộ hóa đơn có thể vi phạm yêu cầu thu hồi quyền ngay lập tức.

### 9.2. Cache quyết định phải gắn với đầy đủ ngữ cảnh

Nếu cache theo mỗi đường dẫn **/invoices/500**, user U-17 có thể nhận một quyết định Permit trước đây của U-29. Khóa logic cần xét ít nhất:

- Subject/workload identity và phạm vi quyền liên quan;
- Action;
- Resource ID, loại resource và tenant;
- Các thuộc tính quan trọng như owner, status, classification;
- Context có ảnh hưởng như tenant hoạt động, thời hạn và assurance;
- Policy version và phiên bản/mốc hiệu lực của membership/quan hệ nếu được dùng.

Ngay cả khi khóa cache đủ, permission, ownership, sharing hoặc trạng thái resource vẫn có thể thay đổi. Vì vậy cần **TTL ngắn, invalidation, event thu hồi** hoặc không cache Permit đối với các action rủi ro cao. Không có một TTL an toàn chung cho mọi hệ thống.

### 9.3. Đừng chỉ kiểm tra token còn hạn

Một JWT hợp lệ xác định danh tính theo điều kiện xác thực, nhưng quyền hoặc membership có thể bị thu hồi trước khi token hết hạn. Nếu PDP unavailable, không được kết luận **“token hợp lệ nên chắc là user vẫn có quyền”**. Chính sách về độ trễ thu hồi phải được thiết kế rõ, nhất là với quyền admin, tenant membership và dữ liệu nhạy cảm.

## 10. Tăng khả dụng PDP bằng kiến trúc

Giữ fail closed giúp ngăn bypass nhưng cần giảm xác suất không có Permit vì lỗi hạ tầng.

### 10.1. Replica và nhiều vùng

Chạy nhiều PDP replica ở các failure domain độc lập có thể giảm downtime do crash hoặc rolling deployment. Load balancer nên chỉ gửi request tới instance đã **sẵn sàng đánh giá bằng policy hợp lệ**. Kiểm tra readiness cần xét khả năng nạp policy và phụ thuộc PIP quan trọng, không chỉ việc process vẫn chạy.

Với multi-region, xác định yêu cầu về **policy consistency**: hai vùng dùng hai phiên bản có thể đưa ra kết quả khác nhau. Đặc biệt nguy hiểm nếu một vùng vẫn dùng policy Permit trong khi vùng kia vừa nhận explicit Deny bảo vệ dữ liệu.

### 10.2. PDP sidecar hoặc embedded

Một mô hình là chạy PDP bên cạnh ứng dụng hoặc nhúng engine quyết định trong process; việc đánh giá không còn phụ thuộc mạng tới PDP trung tâm trên từng request. Đổi lại cần:

- Phân phối policy bundle có kiểm tra integrity;
- Cập nhật/thu hồi policy và attributes đúng hạn;
- Theo dõi version trên từng pod/process;
- Kiểm soát việc policy lỗi hoặc chưa nạp;
- Test cùng ngữ nghĩa với dịch vụ PDP tập trung.

Nếu thiếu owner/status/membership hiện hành, PDP cục bộ cũng có thể trả **Indeterminate**. Cục bộ hóa engine không có nghĩa loại bỏ mọi nguồn lỗi.

### 10.3. Cấu hình theo mức rủi ro hành động

| Loại hành động | Ví dụ | Chiến lược dự phòng có thể xem xét |
|---|---|---|
| Public đã định nghĩa rõ | GET tài liệu công khai không nhạy cảm | Chạy rule local độc lập khi không cần PDP remote |
| Đọc dữ liệu cá nhân | GET profile/invoice riêng tư | Yêu cầu Permit hiện hành, hoặc local evaluation theo hợp đồng chặt |
| Ghi dữ liệu nghiệp vụ | UPDATE invoice, DELETE document | Không thực thi khi thiếu Permit và điều kiện trạng thái |
| Quyền quản trị | Gán admin, sửa policy, thay tenant membership | Ưu tiên quyền hiện thời, hạn chế cache và fallback |
| Tác vụ nền | Export dữ liệu nhạy cảm hoặc thanh toán | Giữ job chờ, bảo đảm deadline/idempotency và ủy quyền còn hiệu lực |

Chiến lược nào phù hợp còn phụ thuộc threat model và thời hạn thu hồi quyền. **Rủi ro của hoạt động đọc** đôi khi cũng cao hơn ghi; ví dụ trả dữ liệu y tế hoặc khóa bí mật.

## 11. PIP unavailable, policy drift và quyền bị thu hồi

Dù PDP endpoint còn sống, nó có thể không quyết định được vì dữ liệu thuộc tính quan trọng thiếu hoặc đã cũ.

Ví dụ: Rule yêu cầu **user là thành viên dự án tại thời điểm truy cập**. PIP chứa membership bị lỗi; PDP có thể biết user có role Editor từ token, nhưng không biết user còn thuộc dự án hay không.

**Hành vi an toàn:** Trả Indeterminate hoặc kết quả lỗi tương đương, PEP không cho phép. Không suy từ việc từng có role Editor thành membership hiện tại.

### 11.1. Phân biệt loại dữ liệu lỗi thời

| Thuộc tính | Khi lỗi thời gây rủi ro gì? | Cách xử lý |
|---|---|---|
| Permission/role | User vẫn được dùng quyền đã thu hồi | TTL/invalidation và nguồn sự thật đáng tin |
| Tenant membership | Truy cập chéo tenant sau khi bị loại | Không dùng claim cũ vô hạn |
| Resource owner | User đọc tài liệu đã chuyển owner | Kiểm tra trên đối tượng hiện hành |
| Resource status | Cho phép sửa dữ liệu đã khóa/duyệt | Kiểm tra tại điểm ghi, transaction hoặc condition |
| Policy version | Deny mới chưa có hiệu lực tại một PDP | Theo dõi drift, phát hành ưu tiên |
| Delegated job authority | Worker chạy job không còn được phép | Cơ chế hủy/kiểm tra lại ủy quyền |

### 11.2. Khi quyền thay đổi trong lúc PDP lỗi

Giả sử U-17 bị gỡ khỏi T-ALPHA, nhưng một PDP cục bộ còn policy cũ và cache Permit cho U-17. Quyền truy cập từ cache có thể không còn hợp lệ. Đặc biệt với thay đổi khẩn cấp, hệ thống cần cơ chế **revoke/kill switch** có phạm vi rõ, cập nhật cache và các PEP/PDP.

Nếu không thể đáp ứng yêu cầu về hiệu lực thu hồi, lựa chọn an toàn cho dữ liệu nhạy cảm là **không dùng cached Permit**.

## 12. Xử lý tác vụ dài, queue và thay đổi đồng thời

Một job có thể được tạo khi PDP đang hoạt động rồi bắt đầu chạy sau khi PDP bị mất kết nối. Nếu job chỉ lưu userId và tenantId tự khai báo, worker có thể xử lý dữ liệu vượt quyền.

Thiết kế an toàn cần phân biệt:

1. **Ai tạo job?** Server đã xác thực user và kiểm tra action tạo/export/approve chưa?
2. **Job được phép làm gì?** Lưu scope được phép, target IDs và tenant từ nguồn đáng tin.
3. **Ai chạy job?** Workload identity riêng, permission giới hạn theo nhiệm vụ.
4. **Khi nào kiểm tra lại?** Theo chính sách hiệu lực, có thể cần re-authorization khi job bắt đầu hoặc khi quyền/thuộc tính thay đổi.
5. **Nếu PDP unavailable?** Job có thể ở trạng thái **pending_authz** hoặc **retryable_failure**, không xử lý dữ liệu chưa có quyền.
6. **Retry có an toàn không?** Dùng idempotency và trạng thái job để tránh thực hiện trùng khi sự cố được khôi phục.

~~~mermaid
flowchart TD
    A["Job tới worker"] --> B["Xác thực workload và đọc job"]
    B --> C["Kiểm tra job, tenant và ủy quyền"]
    C --> D{"Có Permit hợp lệ?"}
    D -- "Có" --> E["Reserve job có điều kiện"]
    E --> F["Thực hiện trong phạm vi job"]
    D -- "Deny" --> G["Từ chối/hủy job theo policy"]
    D -- "PDP unavailable" --> H["Hoãn, retry giới hạn, không tạo side effect"]
~~~

Với ghi dữ liệu, tránh lỗi **TOCTOU** (time-of-check/time-of-use): trạng thái tài nguyên có thể đổi từ lúc PDP đọc metadata đến lúc UPDATE. Dùng transaction hoặc câu lệnh cập nhật có điều kiện cho những thuộc tính thiết yếu, và có chiến lược quyền hiện hành cho role/membership có thể thay đổi.

Không retry cả hành động nghiệp vụ chỉ vì một lần kiểm tra quyền lỗi nếu request trước có thể đã tạo tác dụng phụ. Trạng thái, idempotency key và log phải cho phép phân biệt rõ **chưa thực thi**, **đã thực thi** và **chưa biết chắc kết quả**.

## 13. Audit, quan sát và phản ứng sự cố

Khi PDP không sẵn sàng, log chỉ ghi “403” sẽ che giấu lỗi hạ tầng. Một audit record tối thiểu nên nêu rõ:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| principalId / actorType | U-17 / user | Chủ thể đã xác thực |
| action | invoice:approve | Thao tác được kiểm soát |
| resourceType / resourceId | Invoice / I-500 | Tài nguyên đích, khi được phép ghi |
| tenantId | T-ALPHA | Phạm vi tenant đã xác minh |
| enforcementOutcome | BLOCKED | PEP có thực thi hay không |
| policyOutcome | UNAVAILABLE | PDP trả gì hoặc có trả không |
| failureReason | PDP_TIMEOUT | Phân loại sự cố |
| policyVersion | v13 hoặc unknown | Phiên bản được sử dụng nếu biết |
| fallbackMode | NONE / LOCAL_POLICY | Đường quyết định thực tế |
| latencyMs, requestId | 151 / req-42c | Tương quan truy vết |

Ví dụ dữ liệu audit:

~~~json
{
  "principalId": "U-17",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-500",
  "tenantId": "T-ALPHA",
  "enforcementOutcome": "BLOCKED",
  "policyOutcome": "UNAVAILABLE",
  "failureReason": "PDP_TIMEOUT",
  "fallbackMode": "NONE",
  "requestId": "req-42c"
}
~~~

Cần bảo vệ log, không ghi access token, private key, cookie, mật khẩu hoặc dữ liệu nhạy cảm ngoài nhu cầu kiểm toán. Nếu resource chưa được phép tiết lộ, response cho caller nên giữ chung chung; audit nội bộ có thể lưu tham chiếu cần thiết với quyền đọc phù hợp.

### 13.1. Metric và alert cần theo dõi

- **PDP availability** và success/error/timeout rate.
- P50/P95/P99 của **authorization decision latency**.
- Số request bị **blocked due to unavailable**, phân theo action/endpoint và tenant ở mức được phép quan sát.
- Số trường hợp **Indeterminate** vì lỗi thuộc tính hoặc policy.
- Trạng thái circuit breaker, retry rate và số request đang đợi.
- **Policy version drift** giữa PAP active và PDP loaded.
- Tuổi policy bundle và số cached Permit quá ngưỡng.
- Tỷ lệ job pending_authz, retry và backlog.
- Số request trả 503 từ AuthZ và tỷ lệ khôi phục.

Không trộn metric **Deny do policy** với **block do unavailable**. Số Deny tăng có thể là dấu hiệu dò ID hoặc chính sách mới; số unavailable tăng thường đòi hỏi xử lý sự cố phụ thuộc.

### 13.2. Quy trình ứng phó gợi ý

1. Xác định PEP vẫn **chặn mọi request chưa có Permit**.
2. Kiểm tra mạng, TLS, token nội bộ, readiness và latency PDP/PIP.
3. Xác minh artifact policy/loaded version có hợp lệ, các replica có đồng bộ không.
4. Hạn chế retry storm; điều chỉnh circuit breaker và tài nguyên theo quy trình.
5. Khi hệ thống dùng fallback đã phê duyệt, kiểm tra TTL, scope và policy version; không kích hoạt quyền tạm thời quá rộng.
6. Khôi phục PDP và kiểm tra audit, bất thường access, backlog job, dữ liệu đã ghi.
7. Chạy post-incident review, bổ sung ca kiểm thử lỗi và cải thiện khả năng dự phòng.

## 14. Những sai lầm phổ biến

### Sai lầm A: Trả Permit khi bắt được lỗi

~~~ts
// SAI: Không thể hỏi PDP thì cho qua.
try {
  return await pdp.check(request);
} catch {
  return { effect: "Permit" };
}
~~~

Điều này cho phép lỗi network hay PIP trở thành cách vượt policy.

### Sai lầm B: Tin role trong token là đủ

Token đã xác thực có thể mang thông tin role, nhưng resource nằm ngoài tenant hoặc user đã bị thu hồi permission. PDP unavailable không làm biến mất ranh giới object-level và tenant. Không dùng token làm Permit nếu không có policy phù hợp.

### Sai lầm C: Lấy cached Permit của người khác

Cache chỉ theo **method + URL** có thể mang Permit của U-29 sang U-17. Phải ràng buộc đầy đủ subject, action, resource, tenant, thuộc tính và phiên bản; tốt nhất không cache Permit nhạy cảm nếu không quản lý được thu hồi.

### Sai lầm D: Dùng policy local không có giới hạn tuổi

Một rule mới cấm admin cross-tenant vừa được phát hành, nhưng bản cục bộ tháng trước vẫn cho phép. Fallback bắt buộc có quy định **phiên bản/độ cũ tối đa và thu hồi khẩn cấp**.

### Sai lầm E: Cho mọi GET đi qua khi PDP lỗi

GET có thể trả hồ sơ cá nhân, invoice, tài liệu mật hoặc tập kết quả chứa dữ liệu tenant khác. Phương thức HTTP không quyết định một request có cần AuthZ hay không.

### Sai lầm F: Retry Deny cho đến khi gặp Permit

Một PDP replica dùng v13 Deny, replica cũ dùng v12 Permit. Chọn kết quả thuận lợi nhất là lỗi nhất quán policy. Cần xử lý drift chứ không “săn” Permit.

### Sai lầm G: Circuit breaker mở và bỏ hẳn authorization

Circuit breaker chỉ chặn lời gọi mạng; nó không thay thế quyết định quyền. Khi mở, phải chặn hành động hoặc dùng policy fallback đã được phê duyệt riêng.

### Sai lầm H: API trả 503 sau khi đã UPDATE

Authorization phải được thực hiện trước side effect. Với flow nhiều bước, cần transaction, idempotency và ghi trạng thái rõ khi job hoặc DB update đã bắt đầu.

### Sai lầm I: RLS database tự động thay PDP

Quyền DB/RLS là một lớp bảo vệ quan trọng, nhưng có thể không kiểm tra hành động nghiệp vụ như “không tự duyệt hóa đơn” hoặc quyền từng object theo context. Không tự giả định quyền SELECT/UPDATE của DB là Permit nghiệp vụ đầy đủ.

### Sai lầm J: Ghi mọi lỗi PDP thành ACCESS_DENIED

Đội vận hành có thể nhầm outage với người dùng thiếu role. Cần phân loại **Deny**, **NotApplicable**, **Indeterminate**, **Timeout/Unavailable**, kèm phản hồi thích hợp và audit.

## 15. Ma trận kiểm thử PDP unavailable

Giả sử ứng dụng có tenant **T-ALPHA** và **T-BETA**, user U-17 có quyền đọc hóa đơn của mình và duyệt hóa đơn được giao; API sử dụng PDP remote cùng với một số chức năng công khai đã phân loại sẵn.

| # | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| 1 | Token thiếu hoặc không hợp lệ, PDP hoạt động | 401 và không gọi thao tác nhạy cảm |
| 2 | PDP trả Permit hợp lệ cho invoice thuộc quyền | Thực thi đúng action và tenant |
| 3 | PDP trả Deny theo policy | 403/404 theo hợp đồng; không side effect |
| 4 | PDP trả NotApplicable, không có grant khác | Default deny tại PEP |
| 5 | PDP trả Indeterminate do thiếu ownerId | Không thực thi, ghi lỗi |
| 6 | PDP timeout ở bước duyệt invoice | Không UPDATE/enqueue; phản hồi lỗi phù hợp |
| 7 | PDP connection refused hoặc TLS lỗi | Không Permit; cảnh báo dependency |
| 8 | PDP trả HTTP 200 nhưng body thiếu effect | Không coi là Permit |
| 9 | PDP trả quyết định cho resource/subject khác | Chặn; kiểm tra correlation/binding |
| 10 | PDP báo Permit với phiên bản policy đã hết hiệu lực bắt buộc | Chặn hoặc fallback theo policy version được cho phép |
| 11 | PDP replica-1 Deny còn replica-2 Permit do drift | Không chọn thuận lợi; phát hiện drift |
| 12 | 1000 request cùng timeout | Circuit breaker/bulkhead giữ ổn định, không fail open |
| 13 | Retry vượt deadline API | Bị giới hạn; không treo vô hạn |
| 14 | Một rule Deny hợp lệ | Không tự retry để đổi lấy Allow |
| 15 | API list hóa đơn khi PDP unavailable | Không trả toàn bộ collection |
| 16 | Export job không xác minh được phạm vi | Không tạo file dữ liệu trái phép |
| 17 | Worker có workload token hợp lệ nhưng không có PDP | Không tự cho phép truy cập tùy ý |
| 18 | Public endpoint có policy cục bộ được thiết kế trước | Tiếp tục phục vụ nếu không lộ tài nguyên nhạy cảm |
| 19 | Local bundle đã được xác minh và còn hiệu lực | Có thể đánh giá trong scope fallback đã phê duyệt |
| 20 | Local bundle không có chữ ký/hash hợp lệ | Không nạp, không cấp Permit |
| 21 | Local bundle quá tuổi hoặc version bị thu hồi | Không dùng làm cơ sở Permit |
| 22 | Cached Permit của U-17 được thử cho U-29 | Không tái sử dụng trái scope |
| 23 | U-17 vừa bị loại khỏi tenant nhưng cached Permit còn | Không dùng cache ngoài chính sách hiệu lực thu hồi |
| 24 | Owner/status thay đổi trong lúc PDP outage | Không ghi dựa trên metadata cũ |
| 25 | PIP mất khả năng trả membership dù PDP sống | Indeterminate hoặc blocked theo contract |
| 26 | Audit service lỗi trong luồng bắt buộc audit | Thực thi theo chính sách audit an toàn đã công bố |
| 27 | User retry một POST sau lỗi 503 | Idempotency ngăn thực thi trùng |
| 28 | PDP phục hồi sau outage | Job tiếp tục với quyền được kiểm tra lại khi cần |
| 29 | PDP/PIP khôi phục nhưng policy version khác PAP active | Giám sát và giải quyết drift |
| 30 | Một request bị blocked vì PDP timeout | Audit thể hiện UNAVAILABLE, requestId và không có side effect |
| 31 | SQL/RLS ngăn cross-tenant khi PDP lỗi | Tầng DB vẫn giới hạn dữ liệu; PEP tiếp tục chặn khi thiếu Permit |
| 32 | Frontend ẩn nút duyệt trong outage | API vẫn tự thực thi fail closed khi gọi trực tiếp |

Kiểm thử cần quan sát **quyết định ở PEP, status code, payload, trạng thái database, job queue, file export và log audit**. Một API trả 503 nhưng vẫn tạo file hay sửa invoice trước đó là **FAIL**.

### 15.1. Cách tạo lỗi có kiểm soát

Trong môi trường test cô lập, có thể tiêm lỗi bằng mock/stub PDP:

~~~text
Scenario                       PDP stub response             Expected PEP
healthy_permit                 Permit + valid version        Continue
healthy_deny                   Deny + valid version          Block, 403/404
no_applicable_rule             NotApplicable                 Block
missing_attribute              Indeterminate                 Block, error path
network_timeout                never respond before deadline Block, 503
connection_refused             transport error               Block, 503
invalid_decision               malformed payload             Block, 503/500
stale_local_bundle             outdated policy version       Block
cross_tenant_cached_allow      Permit for another principal  Block
~~~

Tạo mock kiểm tra sự kiện **“performSensitiveAction được gọi bao nhiêu lần?”**. Với mọi ca ngoại trừ Permit hợp lệ, số lần phải bằng **0**. Test cũng cần mô phỏng thay đổi quyền/tenant khi đang outage.

## 16. Bài tập tình huống

Một nền tảng SaaS sử dụng PDP từ xa cho API **GET /documents/:id**, **POST /documents/:id/share**, **POST /reports/export**. Sau khi nâng cấp, PDP lỗi 50% request trong 15 phút. Đội phát triển đưa ra các đề xuất:

1. Với GET, tạm cho phép nếu user đã đăng nhập.
2. Với POST, trả 503 nhưng worker vẫn xếp job vào queue để xử lý sau.
3. Cache Permit theo URL trong một giờ.
4. Chuyển sang một policy bundle cục bộ đã review, nhưng chưa quy định TTL và cách thu hồi.
5. Chạy PDP replica dự phòng, thêm deadline/circuit breaker và phân biệt lỗi PDP với Deny.

**Câu hỏi:** Đề xuất nào an toàn? Những rủi ro còn lại là gì? Thiết kế phản hồi và audit thế nào?

**Gợi ý giải quyết:**

- **1 không an toàn:** GET tài liệu riêng tư vẫn cần object-level/tenant authorization.
- **2 chưa đủ an toàn:** Việc enqueue job có thể là tác dụng phụ cần quyền; nếu chưa có Permit cần có thiết kế **pending_authz** riêng, không cho worker coi job là đã được phép.
- **3 không an toàn:** Cache URL thiếu principal/action/resource scope, có thể lộ dữ liệu người khác; TTL một giờ tùy tiện có thể quá dài khi quyền bị thu hồi.
- **4 chỉ có thể an toàn sau khi ràng buộc:** Bundle phải được xác minh, còn thời hạn và phù hợp phiên bản; cần thuộc tính hiện hành và giới hạn action fallback.
- **5 là hướng chính:** Replica, deadline, circuit breaker, retry có giới hạn và metric tăng availability mà vẫn giữ quy tắc PEP chỉ thực thi khi có Permit hợp lệ.

API nên trả **403** với Deny thực sự, **503** hoặc lỗi phụ thuộc phù hợp khi không thể quyết định, **401** khi thiếu xác thực và **404** theo policy che sự tồn tại resource. Audit ghi outcome **BLOCKED/PDP_UNAVAILABLE**, thời gian, version/fallback, requestId và không để lộ token hay dữ liệu nhạy cảm.

## 17. Checklist triển khai fail-safe cho PDP

- [ ] Xác định các action/resource bắt buộc có quyết định AuthZ, gồm list, export và worker.
- [ ] PEP thực thi chỉ khi có Permit hợp lệ gắn đúng subject/action/resource/context.
- [ ] Phân biệt Deny, NotApplicable, Indeterminate, timeout và lỗi network.
- [ ] Không fail open khi PDP hoặc PIP unavailable.
- [ ] Thiết kế status code và body lỗi không làm lộ thông tin tài nguyên.
- [ ] Deadline, cancellation, retry và circuit breaker có giới hạn.
- [ ] Có replica/sidecar/local evaluation phù hợp mức rủi ro và ngân sách vận hành.
- [ ] Last-known-good policy được xác minh, có TTL/version/scope và cơ chế thu hồi.
- [ ] Cached decision xét đầy đủ principal, action, resource, tenant, context, policy version.
- [ ] Không dùng cached Permit đã lỗi thời sau khi revoke role/membership/owner.
- [ ] API/worker không enqueue, xuất dữ liệu hoặc cập nhật DB khi chưa có Permit.
- [ ] Transaction, optimistic concurrency và idempotency ngăn lỗi race/retry.
- [ ] Giám sát PDP availability, latency, Indeterminate, version drift và backlog.
- [ ] Audit thể hiện chính xác unavailable, không nhầm với Deny hợp lệ.
- [ ] Kiểm thử fault injection và xác nhận không có tác dụng phụ ở ca không Permit.
- [ ] Có runbook xử lý sự cố, giảm retry storm, xác minh chính sách và phục hồi an toàn.

## Ghi nhớ

**Khi PDP unavailable, thiếu một quyết định Permit đáng tin cậy nghĩa là PEP không được thực hiện hành động bảo vệ.** Fail closed là quy tắc thực thi; mã HTTP có thể là 503 cho lỗi tạm thời và 403/404 cho Deny hợp lệ. Tăng khả dụng bằng deadline, replica, circuit breaker, PDP cục bộ hoặc bundle đã phê duyệt, với kiểm soát phiên bản và thu hồi quyền. Không được biến token hợp lệ, cached Permit cũ hoặc sự cố mạng thành quyền truy cập dữ liệu. Cần kiểm toán và kiểm thử cả việc **không xuất dữ liệu, không cập nhật DB và không enqueue job** khi chưa có Permit.
