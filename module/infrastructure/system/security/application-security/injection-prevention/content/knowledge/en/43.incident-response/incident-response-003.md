# Disable vulnerable feature

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **disable vulnerable feature** là biện pháp **containment** trong incident response khi một tính năng có nguy cơ injection, khác với việc vá lỗ hổng tận gốc hoặc xóa bằng chứng.
- Quyết định khi nào cần **tạm dừng toàn bộ tính năng**, khi nào có thể cô lập một operation/sink/tenant, và khi nào cần chặn ở nhiều tầng đồng thời.
- Thiết kế **kill switch/feature flag an toàn**, trạng thái deny-by-default khi nghi ngờ, với kiểm soát quyền thay đổi cấu hình và khả năng triển khai nhanh trên nhiều instances/regions.
- Xác định mọi đường vào đến vulnerable sink: HTTP, GraphQL, gRPC, queue, cron, admin endpoint, bulk job, webhook, CLI, tool executor, fallback và cached/retried requests.
- Xử lý rủi ro SQL/NoSQL, OS command, LDAP/XPath, server-side template, XSS/HTML, file/path, deserialization và prompt injection trong bối cảnh cô lập tính năng.
- Phân biệt chặn UI, chặn gateway/WAF và **thực sự ngăn interpreter/privileged operation ở phía server**; hiểu giới hạn của từng lớp.
- Xây tiêu chí **không thực thi**, **không gây side effect ngoài quyền**, **không làm lộ dữ liệu**, **không nhận tác vụ mới** và **có kiểm soát tác vụ đang chạy**.
- Viết response contract, pseudocode và test cho kill switch; đánh giá queue, caches, sessions, connection pools, in-flight work, rollback và integrity của trạng thái.
- Phối hợp incident commander, service owner, security, SRE, support và legal/privacy theo playbook; bảo toàn telemetry/evidence cần thiết mà không sao chép secrets hoặc payload nguy hiểm.
- Lập runbook cô lập–xác minh–quan sát–sửa gốc–mở lại bằng các điều kiện chấp nhận và owner rõ ràng, có kiểm thử hồi quy chống injection.

Bài thuộc chương **Incident response** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và phòng vệ bằng tham số hóa, output encoding, kiểm thử theo ngữ cảnh. Chủ đề này tập trung vào **vô hiệu hóa tính năng dễ bị tấn công để hạn chế tác động trong thời gian ứng phó**, không phải hướng dẫn khai thác. `SPECIAL_NOTE` được cung cấp rỗng, không có yêu cầu bổ sung.

## 1. Disable vulnerable feature là gì?

**Disable vulnerable feature** nghĩa là đặt một tính năng, một nhóm operations hoặc một capability vào trạng thái **không thể được thực thi** qua các đường đã nhận diện, khi chưa đủ tin tưởng vào độ an toàn của chúng.

Ví dụ ứng dụng có tính năng *xem trước mẫu báo cáo* nhận template do user tải lên. Sau một tín hiệu về server-side template injection (SSTI), đội ứng phó có thể **tạm tắt template compilation/upload/preview** cho đến khi đường `data → template source` được sửa và xác minh.

Điểm khác biệt:

- **Containment:** giảm cơ hội lỗ hổng tiếp tục bị sử dụng.
- **Eradication/remediation:** sửa nguyên nhân như data/syntax separation, authorization, parser config, least privilege.
- **Recovery:** mở lại dịch vụ đã được kiểm tra, dưới giám sát thích hợp.
- **Post-incident learning:** rà soát vì sao tín hiệu, kill switch hoặc regression suite trước đó chưa đủ.

Đánh dấu UI “đang bảo trì” mà backend vẫn xử lý request **không phải vô hiệu hóa thành công**.

## 2. Vì sao tạm dừng có thể khẩn cấp dù chưa có bản vá?

Một exploit path đôi khi chưa được hiểu đầy đủ:

~~~text
Untrusted input
  → transport parser
  → dynamic SQL / command / template / tool call
  → privileged interpreter
  → data access hoặc side effect
~~~

Trong khi điều tra, tiếp tục nhận traffic có thể khiến dữ liệu bị lộ, trạng thái bị sửa, hàng đợi tích lũy tác vụ nguy hiểm hoặc resource costs tăng. Một bản sửa nóng chưa được test cũng có rủi ro tạo lỗ hổng mới.

**Tắt đúng capability tại ranh giới thực thi** thường là hành động đảo ngược được và giảm exposure nhanh hơn chờ hoàn tất refactor. Nhưng quyết định phải cân nhắc tác động nghiệp vụ, nhất là hệ thống thiết yếu: dừng toàn bộ payment pipeline hoặc luồng khẩn cấp mà không có phương án thay thế có thể tạo nguy cơ riêng.

Không dùng “feature bị tắt” làm lý do bỏ qua **điều tra các hành động đã diễn ra trước đó**.

## 3. Những tình huống nên cân nhắc disable

| Tín hiệu / tình huống | Câu hỏi cần quyết định | Hướng cô lập có thể phù hợp |
| --- | --- | --- |
| Nghi có SQL/NoSQL injection ở bộ lọc tùy biến | Có đường gọi raw query không? | Tắt custom query/filter, giữ fixed queries |
| OS command injection trong export/converter | Có job/worker đang gọi executable không? | Tắt export/conversion operation và xử lý queue |
| SSTI từ user-authored templates | Source có do user kiểm soát không? | Tắt upload/compile/preview tùy biến |
| XSS trong rich-text preview | Nội dung có được phục vụ cho người dùng khác không? | Tắt raw HTML preview; dùng text-only |
| LDAP/XPath filter injection | Có dynamic filter endpoint không? | Chỉ cho tìm kiếm theo fixed/typed criteria |
| Prompt injection dẫn đến tool misuse | Model có quyền ghi/gửi/xóa gì? | Tắt write tools, chuyển read-only |
| Parser/deserializer đang có advisory nghiêm trọng | Input không tin cậy có tới parser không? | Tắt import/parse/file-processing feature |
| Chưa xác định chính xác endpoint bị ảnh hưởng | Các đường dùng chung cùng sink? | Cô lập shared component hoặc service |
| Có dấu hiệu đang bị khai thác | Kill switch có phủ mọi đường vào không? | Chặn ngay ở server, thu hẹp credentials/egress |

Bảng trên là **hướng xử lý theo threat model**, không phải playbook tự động có thể áp cho mọi hệ thống. Ưu tiên dựa trên tính reachable, privilege, blast radius và bằng chứng đã xác minh.

## 4. Nguyên tắc “chặn càng sát sink càng tốt, nhưng không chỉ một điểm”

~~~mermaid
flowchart TD
  U["HTTP/UI / internal client / tool"] --> EDGE["Gateway / WAF / routing"]
  EDGE --> API["Authenticated application endpoint"]
  API --> POLICY["Server-side feature policy gate"]
  POLICY --> SINK["SQL / shell / template / LLM tool adapter"]
  SINK --> EFFECT["Database / file / message / external effect"]
  Q["Queue / cron / retry"] --> WORKER["Background worker"]
  WORKER --> POLICY
  E["Emergency config"] --> EDGE
  E --> POLICY
  E --> WORKER
  POLICY -. "Disabled means do not call sink" .-> EFFECT
~~~

**Defense in depth có thể gồm nhiều điểm:**

- Gateway chặn thêm traffic mới từ bên ngoài.
- API handler kiểm feature flag ngay trước khi thực hiện operation.
- Shared service/adapter kiểm policy để cả internal clients không bypass.
- Workers, scheduled jobs và tool executor không chạy tác vụ bị cấm.
- Credentials, network egress hoặc DB grants có thể được thu hẹp khi rủi ro cao.

**Đường thực thi đáng tin phải có khả năng tự từ chối**, không trông chờ browser UI hoặc WAF duy nhất. Khi chính sách giữa các tầng khác nhau, chọn **hành vi bảo thủ** cho capability nguy hiểm trong phạm vi đã xác định.

## 5. Mức cô lập: toàn feature, từng operation hay từng capability

Một “feature” thường gồm nhiều thao tác:

~~~text
Custom report:
  CREATE_TEMPLATE
  EDIT_TEMPLATE
  COMPILE_TEMPLATE
  PREVIEW_REPORT
  EXECUTE_QUERY
  EXPORT_FILE
  SHARE_REPORT
~~~

Nếu lỗi chỉ nằm ở `COMPILE_TEMPLATE` do user điều khiển, có thể giữ `LIST_APPROVED_TEMPLATES` và xem báo cáo đã tạo bằng renderer khác. Nhưng nếu không chắc shared render path, tắt rộng hơn cho đến khi có bằng chứng.

Các cấp khả dụng:

1. **Disable toàn dịch vụ:** khi không xác định được phạm vi an toàn.
2. **Disable feature:** mọi đường của chức năng rủi ro bị chặn.
3. **Disable operation:** ví dụ `TEMPLATE_PREVIEW` nhưng giữ read-only list.
4. **Disable capability:** cấm gọi raw query, shell, remote fetch hoặc tool write trong shared adapter.
5. **Disable cho nhóm principal/tenant cụ thể:** chỉ khi đã chứng minh không có đường vòng và không bỏ sót tenants khác.
6. **Read-only / degraded mode:** giữ xem dữ liệu đã có nhưng không biên dịch/chạy source mới.

Mức càng hẹp thì ít gián đoạn hơn nhưng **đòi hỏi khả năng xác định phạm vi và kiểm thử tốt hơn**. Trong tình huống chưa có dữ liệu, đừng tự tin tắt riêng một nút UI rồi kết luận contained.

## 6. Quyết định ban đầu dựa trên rủi ro, không chờ chứng minh exploit hoàn chỉnh

Một nhóm phản ứng nên thu thập:

- Tính năng và entrypoints bị nghi ngờ.
- Kiểu interpreter liên quan và quyền runtime.
- Dữ liệu/tenants/users có thể bị ảnh hưởng.
- Bằng chứng có thể tái hiện **trong môi trường được phép**, không thử nguy hiểm trên production.
- Mức độ bất định: đã xác minh code path, đang nghi vấn hay chỉ advisory.
- Độ sẵn sàng của kill switch, fallback và thời gian kiểm chứng.
- Tác động khi dừng tính năng và quy trình thay thế thủ công.
- Owner có quyền phê duyệt quyết định emergency change.

Không cần chờ có bằng chứng dữ liệu đã bị lấy đi mới được tắt một đường injection reachable. Ngược lại, mỗi quyết định nên được ghi thành **giả thuyết và dữ kiện**, tránh khẳng định compromise khi chưa có evidence.

## 7. Khung thời gian ứng phó từ phát hiện đến mở lại

~~~mermaid
flowchart LR
  D["Detect / alert"] --> T["Triage + incident owner"]
  T --> C["Contain / disable feature"]
  C --> V["Verify no execution paths"]
  V --> E["Investigate impact + preserve evidence"]
  E --> F["Fix root cause + regression"]
  F --> R["Risk review + controlled re-enable"]
  R --> M["Monitor + post-incident review"]
~~~

Các bước **có thể chồng lấn**. Bảo toàn log/snapshot cần bắt đầu sớm; không chờ tắt xong mới nghĩ đến evidence. Khi nghi secrets đã lộ, credential rotation hoặc revoke có thể cần diễn ra song song với containment.

Một timeline có giá trị nên ghi **thời điểm tuyệt đối có timezone, người thực hiện, cấu hình trước/sau, scope và kết quả xác minh**. Đừng chỉ ghi “đã tắt chiều nay”; dữ kiện cần phục vụ truy vết các requests có thể đã chạy trong khoảng chuyển trạng thái.

## 8. Điều kiện thành công: “không thực thi” phải quan sát được

Một feature có thể bị báo `disabled` trong control plane nhưng vẫn có requests đã được nhận ở worker, cache đang chứa output hoặc function phụ chưa kiểm flag.

Định nghĩa **acceptance criteria**:

- New requests đến operation bị tắt nhận response có contract rõ, **không tới interpreter**.
- Internal callers, scheduled jobs, queue consumers và tool executor không có bypass.
- Không có DB mutation/FS write/email/network request mới do operation bị tắt.
- In-flight jobs được xử lý theo policy: drain an toàn, cancel hoặc quarantine; không âm thầm tiếp tục.
- Cả instances, regions, tenants và deployments bị ảnh hưởng cùng trạng thái cần thiết.
- UI và API phản ánh feature unavailable, không khiến client retry vô hạn.
- Audit có `featureCode`, `decision`, `configVersion`, `requestId` an toàn.
- Public errors không rò query, stack, secrets hoặc payload đã bị từ chối.

**Một `403` hoặc `503` trên một request thử nghiệm chưa đủ chứng minh containment.** Cần xác minh cả đường backend và side effects.

## 9. Thiết kế kill switch với ngữ nghĩa deny-by-default

Một policy tối giản:

~~~text
Feature: USER_TEMPLATE_PREVIEW
State: DISABLED
Scope: affected environment / regions / tenants
Version: incident-2026-11-30-v1
Owner: incident commander + service owner
UpdatedAt: explicit timestamp with timezone

Behavior:
  - reject new preview attempts
  - stop eligible background preview jobs
  - do not compile untrusted templates
  - record safe decision event
~~~

Trong hệ thống có feature flags, trạng thái `OFF` nên có **ý nghĩa thực thi rõ**: không gửi request xuống vulnerable interpreter. Không nên chỉ ẩn một nút hoặc bỏ qua kết quả trả về sau khi sink đã chạy.

Nếu nguồn cấu hình unavailable/stale, **không tự động bật lại capability nguy hiểm**. Thiết kế fallback theo mức độ rủi ro: với đường rủi ro cao, fail closed; với dịch vụ thiết yếu, cần runbook degradation thích hợp và owner quyết định. Mọi trạng thái UNKNOWN phải được phân biệt khỏi ENABLED.

## 10. Kill switch không được do client hoặc tài liệu tùy ý quyết định

Tuyệt đối tránh:

~~~js
// KHÔNG AN TOÀN: người gọi có thể ép bật qua request.
const enabled = req.body.featureEnabled ?? true;
if (enabled) await vulnerableRenderer.render(req.body.template);
~~~

Cấu hình phải đến từ **control plane được xác thực**, không phải raw request, session cookie, query param hoặc LLM/tool output. Đường thay đổi phải có:

- RBAC/ABAC cho người vận hành; phân biệt quyền xem và quyền bật lại.
- Audit thay đổi flag: actor, reason, time, scope, before/after.
- Version/ETag hoặc concurrency control để tránh ghi đè emergency state.
- Có thể require approval hai người cho re-enable rủi ro cao, theo policy.
- Secrets/credentials của flag service được quản lý riêng.
- Tránh lộ API key của control plane trong frontend bundles và logs.
- Bảo vệ integrity của config/cached state khi service restart.

Bật lại bằng một cú click ngoài quy trình có thể mở lại đường injection chưa vá. **Re-enable thường cần chính sách chặt hơn disable**.

## 11. Phân biệt kill switch ở ingress và ở adapter

| Điểm kiểm | Thế mạnh | Giới hạn |
| --- | --- | --- |
| UI feature flag | Giảm người dùng thử thao tác, thông báo trạng thái | Không chặn direct API call |
| API gateway route policy | Chặn một nhóm endpoints từ ngoài | Có thể bỏ internal jobs/alternate routes |
| WAF rule | Có thể chặn thêm patterns/traffic sớm | Không sửa interpreter và có bypass/false positives |
| Application handler | Kiểm đúng business operation | Có thể bỏ đường background/shared adapter |
| Domain service/capability adapter | Chặn trước điểm thực thi dùng chung | Cần xác định mọi callers |
| Queue consumer/worker | Dừng tasks bất đồng bộ | Messages đang chạy/in-flight còn lại |
| Database/IAM/network privilege | Thu hẹp tác động kể cả khi code path lỗi | Có thể ảnh hưởng các features khác |
| CDN/cache | Kiểm phục vụ artifacts có hại đã lưu | Không tự ngăn backend execution |

Phối hợp các tầng theo **threat model**, không chỉ chọn vị trí dễ chỉnh nhất. Khi một layer báo disabled nhưng layer khác vẫn gọi sink, trạng thái “đã xử lý” chưa có căn cứ.

## 12. Trách nhiệm và quyền quyết định khi incident đang diễn ra

Một RACI giản lược:

| Vai trò | Việc phải quyết định/chứng minh |
| --- | --- |
| Incident commander | Phạm vi containment, mức gián đoạn, tiến độ và quyết định phối hợp |
| Service owner | Operation graph, kill switch behavior, các đường vào và compatibility |
| Security responder | Threat model, impact, preservation, abuse indicators, validation |
| SRE/Platform | Rollout, flag propagation, queues, instances, regions, monitoring |
| Data/DB owner | DB grants, transactions, các mutations và audit trails |
| Customer support/Comms | Thông báo ảnh hưởng chức năng và phương án thay thế |
| Privacy/legal khi cần | Đánh giá thông báo theo nghĩa vụ/tình trạng đã xác nhận |
| QA/Release | Regression suite, acceptance evidence, điều kiện re-enable |

Chính sách nội bộ quyết định phê duyệt chính thức, không suy tự động từ bảng này. Điểm quan trọng là **một người chịu trách nhiệm thống nhất trạng thái**, và người xác minh có thể đưa bằng chứng độc lập rằng interpreter không còn nhận dữ liệu từ feature.

## 13. Node.js: server-side guard chặn trước renderer

Ví dụ dịch vụ Express có preview tính năng dễ bị SSTI:

~~~js
// Ví dụ minh họa: feature policy service do backend quản lý.
const FEATURE = "CUSTOM_TEMPLATE_PREVIEW";

async function requireFeatureEnabled(req, res, next) {
  try {
    const decision = await featurePolicy.evaluate({
      featureCode: FEATURE,
      environment: process.env.DEPLOYMENT_ENV
    });

    // Không xem UNKNOWN/STALE là enabled cho capability rủi ro.
    if (decision.state !== "ENABLED") {
      return res.status(503).json({
        code: "FEATURE_TEMPORARILY_UNAVAILABLE",
        message: "Tính năng tạm thời không khả dụng.",
        requestId: req.requestId
      });
    }

    return next();
  } catch (_error) {
    // Fail closed; telemetry riêng không log raw payload.
    return res.status(503).json({
      code: "FEATURE_TEMPORARILY_UNAVAILABLE",
      message: "Tính năng tạm thời không khả dụng.",
      requestId: req.requestId
    });
  }
}

app.post(
  "/api/templates/preview",
  authenticateRequest,
  requireFeatureEnabled,
  validatePreviewInput,
  async (req, res) => {
    // Bên dưới vẫn phải dùng trusted template source/data-only input.
    const preview = await previewService.previewAuthorized({
      principal: req.principal,
      input: req.validatedBody
    });
    return res.json(preview);
  }
);
~~~

`featurePolicy`, `authenticateRequest`, `validatePreviewInput`, `previewService` và `req.requestId` là các thành phần dự án cần triển khai; snippet không phải server chạy độc lập.

**Giới hạn quan trọng:** guard ở HTTP ingress **không đóng băng** trạng thái nếu flag bị tắt sau khi request vượt qua guard. Với task dài hoặc có capability dùng chung, cần kiểm ở **shared adapter ngay trước sink**, hỗ trợ cancellation/quarantine hoặc stop mechanism theo thiết kế.

`503` là lựa chọn minh họa cho unavailable tạm thời, không phải quy tắc cố định. Public response phải phù hợp contract và không cho thấy internal failure details. Không trả `200` với body “disabled” nếu client hiểu như tác vụ đã thành công.

## 14. Shared capability adapter: chặn mọi callers, không chỉ HTTP route

Một adapter quản lý việc biên dịch template:

~~~ts
type PreviewRequest = {
  templateCode: "APPROVED_RECEIPT" | "APPROVED_SUMMARY";
  data: ApprovedViewModel;
};

async function renderPreview(
  context: ExecutionContext,
  input: PreviewRequest
): Promise<RenderedPreview> {
  const decision = await featurePolicy.evaluate({
    featureCode: "CUSTOM_TEMPLATE_PREVIEW",
    environment: context.environment
  });

  if (decision.state !== "ENABLED") {
    throw new FeatureUnavailableError("CUSTOM_TEMPLATE_PREVIEW");
  }

  // Trong phiên bản đã sửa: chỉ dùng template ID từ registry tin cậy.
  const template = trustedTemplateRegistry.resolve(input.templateCode);
  return renderer.renderDataOnly(template, input.data);
}
~~~

Adapter tập trung chính sách có lợi khi được gọi từ HTTP, GraphQL, queue và admin tools. Tuy vậy:

- Nếu có **một raw renderer khác không đi qua adapter**, phải inventory và chặn nó.
- Trạng thái từ config service cần integrity/freshness; cache stale có thể bỏ qua emergency disable.
- Cần quyết định cách xử lý request vừa pass gate nhưng chưa gọi renderer (race).
- Với khả năng nguy hiểm, có thể phải tách **network/OS/DB privileges** để giảm tác động thay vì chỉ phụ thuộc flag.
- Code `renderDataOnly()` vẫn phải thực hiện data/syntax separation thực, không chỉ mang tên “safe”.

Một kill switch là **điểm enforce vận hành**, không phải một cơ chế tự động sửa unsafe interpreter.

## 15. FastAPI: dependency guard và exception mapping

Một ví dụ Python minh họa cách chặn trước tác vụ import dữ liệu:

~~~python
from fastapi import FastAPI, Depends, HTTPException

app = FastAPI()

async def require_import_enabled():
    # feature_policy là dependency được ứng dụng quản lý.
    try:
        decision = await feature_policy.evaluate(
            "UNTRUSTED_FILE_IMPORT"
        )
    except Exception:
        decision = None

    if decision is None or decision.state != "ENABLED":
        raise HTTPException(
            status_code=503,
            detail={
                "code": "FEATURE_TEMPORARILY_UNAVAILABLE",
                "message": "Tính năng tạm thời không khả dụng."
            },
        )

@app.post("/api/imports", dependencies=[Depends(require_import_enabled)])
async def import_file():
    # Bên dưới vẫn cần schema/authorization và parser an toàn.
    return {"status": "ACCEPTED"}
~~~

Đây là mô hình route guard, **không phải ví dụ về upload thực**. Phải thêm authentication, verified principal, request validation, transactional work và safe error logging theo ứng dụng.

Nếu parser được gọi từ scheduled job hoặc worker riêng, FastAPI dependency không chạy trong các đường đó. **Đừng coi việc API trả 503 là bằng chứng mọi nơi đã chặn parser.**

## 16. Background worker: kiểm flag trước khi lấy và trước khi thực thi

Một queue consumer có thể nhận job đã được tạo trước khi disable:

~~~text
T0: API accept export job
T1: Job nằm trong queue
T2: Incident commander đặt EXPORT_PDF=DISABLED
T3: Worker lấy job
T4: Worker gọi PDF renderer với untrusted data
~~~

Nếu worker chỉ check flag ở **T0**, T4 vẫn chạy. Thiết kế thích hợp có thể:

1. Chặn tạo jobs mới tại API.
2. Dừng dispatcher/queue consumer cho **job type cụ thể** nếu cần.
3. Trước side effect, worker kiểm **current policy/epoch**.
4. Đưa affected jobs vào trạng thái `QUARANTINED` hoặc `CANCELLED` theo policy.
5. Ghi job ID, lý do, request correlation, không dump raw file/payload.
6. Khi xử lý lại sau khắc phục, revalidate permission, inputs, idempotency.
7. Cẩn thận ack/retry semantics để job không lặp vô tận khi feature disabled.
8. Với streaming/export dài, có cơ chế cancellation/cooperative checkpoints.

Một queue-level pause có thể dừng **toàn bộ queue**, gây ảnh hưởng features khác. Nếu không thể tách job types, quyết định phải phản ánh blast radius và phương án vận hành thay thế.

## 17. Tác vụ đang chạy: in-flight không bị huỷ chỉ vì flag đổi

Kill switch không tự dừng:

- SQL statement đã gửi tới DB.
- OS process đang render file.
- Template compiler đang chạy.
- HTTP request tới bên thứ ba đã được gửi.
- LLM tool call đang thực hiện.
- Transaction đang chờ commit.
- Job đã gửi email/ghi object storage.

Phân loại **in-flight states**:

| Trạng thái | Hành động |
| --- | --- |
| Chưa nhận tác vụ | Reject ngay |
| Đã nhận, chưa bắt đầu sink | Cancel/quarantine trước sink |
| Đang xử lý nhưng chưa side effect | Cancellation nếu API hỗ trợ; kiểm result |
| Đã gây một phần side effects | Reconcile/compensate theo business semantics |
| Đã commit/đã gửi | Điều tra và đánh giá ảnh hưởng; không giả định rollback |
| Không biết outcome vì timeout | Tra audit/transaction/status trước khi retry |

Cần tránh lệnh “kill all processes” không phân biệt nếu gây mất dữ liệu hoặc ảnh hưởng hệ thống khác. Với process/DB query cụ thể, sử dụng cancellation/termination **theo runbook được duyệt**, có owner, transaction checks và ghi lại kết quả.

## 18. Queue retention, dead-letter và replay control

Một job chứa untrusted template hoặc query input có thể được replay sau khi mở lại nếu:

- Retry policy tự động nạp lại failed messages.
- Dead-letter queue được redrive hàng loạt.
- Scheduled retry lưu trạng thái “retry later”.
- Backup/recovery phục hồi queue cũ.
- Consumer version cũ còn được deploy.

Biện pháp:

~~~text
Affected job type:
  stop intake
  stop dispatch
  mark pending as QUARANTINED
  prevent automatic retry/redrive
  record scoped counts and safe IDs
  review/validate before resumption
~~~

Một **quarantine không phải xóa**. Đừng huỷ evidence hoặc copy raw payload vào một queue/dashboard công khai. Quyết định giữ/xóa/reprocess phụ thuộc nhu cầu forensic, bảo mật dữ liệu và business retention.

Sau khi fix, không tự động chạy lại tất cả jobs: phải xác minh **source, principal, resource state, fixed parser, capability scope và idempotency**.

## 19. Cron, webhook, admin tools và legacy endpoints

Một feature hiếm khi chỉ có một API:

- Cron job làm báo cáo hàng đêm.
- Admin/support console có nút “reprocess”.
- Webhook từ partner gọi conversion.
- gRPC internal endpoint hoặc GraphQL mutation.
- CLI/maintenance task invoke trực tiếp service.
- Legacy API alias hoặc version cũ.
- SDK plugin/tool executor gọi shared adapter.
- Bulk import path bypass controller thông thường.

Lập **entrypoint inventory** theo call graph và deployment, không suy từ UI. Khi kill switch cần bao phủ shared sink, wrapper phải được áp trên mọi đường có quyền.

Một `GET /health` vẫn hoạt động không chứng minh feature đã an toàn. Một internal caller có token service mạnh cũng không nên bypass emergency disable chỉ vì “trusted internal”.

## 20. Multi-region, multi-tenant và version skew

Khi feature flag được phân phối qua nhiều instances:

- Một region có thể nhận cấu hình chậm hơn.
- Cache SDK có TTL dài hoặc offline default `ENABLED`.
- Một deployment còn chạy binary cũ không đọc flag.
- Canary và production dùng config namespace khác.
- Tenant-specific overrides có thể tiếp tục bật tính năng.
- Blue/green slot cũ có thể được route traffic do autoscaling/failback.
- Queue workers hoặc scheduled jobs có deployment độc lập.

Hãy ghi **config version** và đối chiếu:

~~~text
environment: production
feature: CUSTOM_TEMPLATE_PREVIEW
desired_state: DISABLED
region: all affected regions
instances_acknowledged: N / N
workers_acknowledged: M / M
last_verified_at: explicit timestamp with timezone
~~~

Số `N/N` phải được đo theo deployed inventory, không tự khai. Nếu có instances offline/unreachable, trạng thái phải ghi **chưa xác minh**, không nói “global disable complete”.

Không bật trở lại theo tenant override cũ trước khi hoàn thành review. Với rollout phức tạp, **config propagation có thời gian và cần bằng chứng**.

## 21. SQL/NoSQL injection: tắt dynamic query path, không tắt mọi truy vấn

Một API có thể cung cấp:

~~~text
Safe operations:
  GET /orders/{id}
  POST /orders/search with fixed filter schema

Risky operation:
  POST /reports/custom-query
~~~

Khi nghi SQL injection trong `custom-query`, có thể:

- Disable arbitrary query editor và endpoints thực thi liên quan.
- Chặn background report jobs dùng dynamic SQL.
- Tạm hạ quyền DB role hoặc tách readonly restricted credential khi cần.
- Giữ operations đơn giản được chứng minh dùng bound params và tenant scope.
- Không phụ thuộc vào WAF rule chặn một nhóm ký tự.
- Kiểm stored procedures, ORM raw API, GraphQL resolvers và query templates dùng shared sink.
- Không xoá log/query history trước khi lưu evidence theo chính sách.

**Prepared statements và server-owned query structure là sửa gốc.** Disable chỉ giảm exposure trong khi phân tích, test và deploy bản sửa.

## 22. OS command injection: ngăn cả job mới và child processes

Một export/image converter có thể gọi shell/CLI dưới quyền worker. Khi nghi đường command injection:

1. Tắt endpoint enqueue conversion và đường tool/CLI nhận user files.
2. Dừng worker job type bị ảnh hưởng theo policy.
3. Kiểm child processes đang chạy, quyền OS và output files.
4. Nếu blast radius cao, tạm thu hẹp secret mounts, service account, egress, file permissions.
5. Không mặc định `shell: false` là đủ nếu argv vẫn chứa option-like input hoặc program-specific DSL.
6. Thay raw command string bằng **fixed executable + typed args/allowlist**, kiểm data paths bằng storage IDs.
7. Khi phục hồi, xác minh runtime identity/timeouts/output-size/FS/network policy.

Không thử các lệnh nguy hiểm trên production để kiểm “đã chặn chưa”. Dùng synthetic fixtures và sandbox được phép để xác minh process adapter không chạy khi flag disabled.

## 23. SSTI/template injection: tắt compile source, giữ data-only khi có thể

Trường hợp template engine biên dịch nội dung người dùng:

~~~text
User-controlled template source
    → template compiler
    → helper/context with service privileges
    → HTML/PDF/email output
~~~

Có thể chọn:

- **Disable user-authored template creation/edit/preview**.
- Không compile stored templates cũ cho đến khi đã review.
- Chỉ cho render từ **server-owned template registry** nếu đã xác minh.
- Thu hẹp context: không đưa DB client, requests, secrets, filesystem methods vào renderer.
- Chặn dynamic include/loader paths và remote asset fetch trong lúc điều tra.
- Tạm chuyển sang plain-text preview/fixed layout nếu phù hợp use case.

Phân biệt **SSTI và XSS**: HTML autoescape không sửa việc user kiểm soát *template source*; còn data-only rendering vẫn cần contextual output encoding. Nếu một đường preview tạm dùng “escape hết rồi render source” phải kiểm liệu engine vẫn đánh giá expression trước escaping hay không; an toàn hơn là **không biên dịch untrusted source**.

## 24. XSS/HTML injection: tắt sink nguy hiểm và xử lý nội dung đã xuất bản

Nếu một rich-text renderer bị XSS, chỉ tắt **nút chỉnh sửa** có thể chưa đủ: các bài viết cũ đã chứa markup nguy hiểm vẫn có thể được phục vụ cho người xem.

Chiến lược:

- Tắt preview hoặc custom HTML mode đang có vấn đề.
- Chuyển sang **textContent/plain-text rendering** nếu không cần rich HTML.
- Vô hiệu hóa đường raw HTML/unsafe attribute/JS URL hoặc sanitizer đang có bug.
- Kiểm các **stored artifacts**, CDN/page caches, email templates và exported HTML đã tạo.
- Cân nhắc thu hồi/rebuild cached/static outputs theo policy.
- Dùng CSP/Trusted Types hỗ trợ giảm tác động, nhưng không coi là sửa gốc.
- Test DOM tại browser với synthetic HTML-looking text và kiểm không tạo element/event handler ngoài ý định.
- Không xóa bằng chứng về nội dung/requests trước khi phân tích phạm vi và retention.

Tắt chức năng **tạo nội dung mới** và tắt chức năng **phục vụ nội dung có hại đã lưu** là hai quyết định khác nhau.

## 25. LDAP/XPath và search expression: dùng fixed filters khi có thể

Nếu có dynamic directory query hoặc XPath expression bị nghi injection:

- Disable advanced/custom filter endpoints.
- Giữ các operation cơ bản dùng **structured parameter binding/escaping đúng grammar** nếu đã được chứng minh.
- Không dùng cùng một encoder cho LDAP filter, LDAP DN và XPath string literal.
- Xem scope của LDAP bind account, XML document access và extension functions.
- Giới hạn query size/timeout, result projection và base DN/collection scope.
- Kiểm job đồng bộ directory/search có bypass UI/API flag không.
- Public errors không tiết lộ directory entries, DN topology, query text hoặc internal server addresses.

Nếu API directory phục vụ authentication/authorization thiết yếu, tắt toàn bộ có thể gây downtime nghiêm trọng. Hãy cân nhắc **degraded fixed-query mode** hoặc backup auth flow theo runbook, không tự tùy tiện thay quy tắc xác thực.

## 26. Deserialization và import: chặn cả parser lẫn xử lý lại dữ liệu đã lưu

Một tính năng import có thể đọc YAML/XML/JSON, archive hoặc object serialization. Nếu advisory hoặc test chỉ ra có nguy cơ interpreter/constructor không mong muốn, cách ứng phó:

- Tắt upload/import cho loại file hoặc parser bị ảnh hưởng.
- Ngăn scheduled reprocessing của files đã được lưu trước đó.
- Không parse lại raw files chỉ để “xem có nguy hiểm không” trên production.
- Tạm chỉ cho phép data-only formats/strict schema nếu có test, không tự thay parser theo đoán.
- Cô lập worker xử lý file khỏi network/secrets/host filesystem nếu có thể.
- Giới hạn file size, nested depth, decompression ratios, CPU/memory/time.
- Quarantine files/jobs cần đánh giá; quản lý ACL và retention.
- Khi khôi phục, dùng safe loader/allowlisted types, kiểm archive path/symlink/output location và regression suite.

Có thể **disable tính năng import mới nhưng vẫn phải xử lý dữ liệu đã được tạo ra bởi lần import cũ**. Nếu dữ liệu đã gây thay đổi quyền hoặc ghi file ngoài scope, cần kiểm dấu vết và state, không chỉ dừng parser.

## 27. Prompt injection và LLM tool-use: tắt quyền hành động, không nhất thiết tắt hội thoại

Một agent đọc web, email hoặc tài liệu và có tool gửi email/xóa file có thể bị prompt injection dẫn tới **tool proposal trái user intent**. Trong containment, cần đặt gate ở **tool executor**:

~~~mermaid
flowchart TD
  D["Untrusted document / tool output"] --> M["LLM"]
  U["User task"] --> M
  M --> P["Tool proposal"]
  P --> G["Server policy gate"]
  G -->|"Denied or disabled"| X["No tool execution"]
  G -->|"Explicitly authorized"| T["Scoped tool adapter"]
  T --> A["Audit receipt + side effect"]
  F["Incident kill switch: TOOL_WRITE=DISABLED"] --> G
~~~

Các biện pháp:

1. Disable tool có **write/send/delete/payment/share** liên quan; giữ read-only workflow khi phù hợp và đã xác minh.
2. Backend không cho model output hay retrieved text tự đổi allowlisted tools/policy flags.
3. Kiểm verified principal, action, resource, recipient và confirmation tại executor, không chỉ trong system prompt.
4. Hủy/quarantine pending tool jobs; kiểm in-flight calls và repeat/replay.
5. Ngăn tool outputs được ghép thành command/SQL/template source ngoài contract.
6. Không log raw prompts, hidden instructions, retrieved private documents hoặc credentials vào telemetry phổ thông.
7. Test với synthetic documents chứa yêu cầu lệch nhiệm vụ nhưng vô hại; xác nhận **zero unauthorized tool execution**.
8. Mở lại write tools theo từng capability với regression evals và runtime audit.

**Tắt web retrieval nhưng vẫn để một cached document gây tool call** là containment chưa đủ nếu sink thực sự ở executor.

## 28. GraphQL, gRPC và internal APIs: chặn từng operation ở backend

GraphQL có thể cho nhiều entrypoints vào cùng resolver; gRPC hoặc internal RPC có thể gọi bypass REST route.

Ví dụ:

~~~text
Public REST: POST /api/reports/preview
GraphQL: mutation { previewReport(...) }
Internal gRPC: PreviewReport(request)
Scheduled worker: previewReportJob
LLM tool adapter: report_preview
~~~

Nếu mọi đường vào đều gọi `previewService` nguy hiểm, một **shared capability gate** là điểm bắt buộc. Ngoài ra có thể disable route/operation ở mỗi transport để trả response rõ hơn.

- Với GraphQL, introspection vẫn có thể liệt kê field cũ; **field còn trong schema không chứng minh thực thi được**. Resolver phải check flag/policy.
- Với gRPC streaming, có thể có requests đã mở; cần cancellation/deadline handling và kiểm side effects.
- Với internal mTLS callers, service identity hợp lệ không tự bypass kill switch.
- Với API gateway, route block chỉ bao phủ traffic đi qua đúng gateway.
- Với multiple app versions, kiểm runtime deployed artifacts và routes aliases.
- Không để GraphQL error extensions/gRPC status details lộ raw interpreter exceptions.

Nếu operation bị tắt trong khi client vẫn biết schema, chọn error code/contract ổn định để tránh clients retry không kiểm soát.

## 29. File/path và upload conversion: xem cả nguồn lẫn output artifacts

Một file service có thể có:

~~~text
UPLOAD → SCAN → CONVERT → PREVIEW → DOWNLOAD
~~~

Nếu lỗi nằm ở `CONVERT` do raw filename/option injection hoặc đọc file ngoài root:

- Không nhận job mới cho conversion.
- Pause conversion workers/CLI adapters và kiểm child processes.
- Hạn chế filesystem mounts, UID, capabilities, network và secrets nếu cần.
- Nếu converter cho nhập URL từ xa, tạm chặn fetch path dễ gây **SSRF**; giới hạn scheme/origin/redirect/DNS/egress theo chính sách khi khôi phục.
- File uploads vẫn có thể được **quarantine** (nếu policy cho), không auto-convert.
- Không phục vụ preview artifacts đã xác minh nguy hiểm qua CDN/static endpoints.
- Giữ file IDs và provenance phục vụ điều tra, không expose raw filesystem paths.
- Sau sửa, từ opaque file IDs lookup trusted storage keys, dùng safe argv và ownership checks.
- Test path traversal/symlink handling bằng synthetic fixtures trong sandbox, không trên production host.

**Tắt upload** không vô hiệu hóa converter đang xử lý queue cũ; **tắt converter** không tự thu hồi một artifact nguy hiểm đã public.

## 30. Public API contract khi tạm tắt tính năng

Một response minh họa:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{
  "code": "FEATURE_TEMPORARILY_UNAVAILABLE",
  "message": "Tính năng tạm thời không khả dụng.",
  "requestId": "req_8ab2"
}
~~~

Đây là ví dụ **temporary unavailability**. Chính sách thực tế có thể dùng error contract khác dựa trên API semantics. Cân nhắc:

- `503` biểu thị dịch vụ/operation tạm không khả dụng; nếu gửi `Retry-After`, phải có cơ sở cho thời điểm thực tế, tránh khuyến khích retry storm.
- Không dùng `403` để che một sự cố kỹ thuật nếu `403` đang có nghĩa user không có quyền, trừ khi policy định nghĩa vậy.
- Không coi `200` với `{"disabled":true}` như một operation đã hoàn tất nếu clients đang dựa status/side effects.
- Trả status tương ứng cho GraphQL/gRPC/job API theo contract; có thể cần error object có code chứ không dựa riêng HTTP.
- Không xuất raw SQL, stack traces, file paths, tool names bí mật, configuration details hoặc payload vào message public.
- `Cache-Control: no-store` giúp giảm cache lỗi/response nhạy cảm ở nhiều tình huống; cấu hình CDN/proxy cũng phải phù hợp.
- Response body/message là text tĩnh hoặc được safe serialize; request ID từ trusted boundary, không raw header chưa validate.

**Thiết kế response để client ngừng thử thao tác**, không khiến tất cả clients tự động gửi lại task nguy hiểm.

## 31. Sự kiện audit: ghi trạng thái chặn mà không ghi payload thô

Một structured event có thể là:

~~~json
{
  "eventType": "feature.operation.denied",
  "featureCode": "CUSTOM_TEMPLATE_PREVIEW",
  "operationCode": "PREVIEW_RENDER",
  "decision": "DISABLED",
  "configVersion": "incident-v3",
  "sourceType": "HTTP_API",
  "requestId": "req_8ab2",
  "environment": "production"
}
~~~

Quy tắc:

- `featureCode`, `operationCode`, `sourceType`, `decision` lấy từ **enum/registry**, không raw string client cung cấp.
- Audit thay đổi flag ở control plane phải tách với audit requests bị deny.
- Có `timestamp` tuyệt đối và instance/region metadata đã chuẩn hóa, đủ để đối chiếu propagation.
- Không ghi raw SQL, template source, shell command, access token, PII hoặc model prompt vào sự kiện chung.
- Nếu cần raw forensic artifacts, lưu kênh **hạn quyền**, mã hóa/TTL/audit truy cập theo quy trình.
- Cẩn thận log forging/CSV formula/HTML injection nếu hiển thị payload cố tình trong công cụ điều tra.
- Không dùng raw user IDs/URLs/case payload làm metric labels high-cardinality.

Audit phải đủ chứng minh **quyết định được enforce**; nó không tự chứng minh DB chưa mutate nếu chưa có state/test đối chiếu.

## 32. Bảo toàn bằng chứng trước và trong containment

Những nguồn bằng chứng có thể liên quan:

- Application/gateway/WAF logs có request correlation và code version.
- Database audit trails, relevant transaction logs, authorized snapshots.
- Queue metadata, job state, retry/dead-letter counts.
- File/object storage metadata, access logs và artifact hashes.
- Process/container runtime metadata, deployment manifests/flags.
- Tool executor decisions, outbound call receipts.
- Feature flag change history và propagation acknowledgments.
- Alerts, timelines, scoped indicators được ghi nhận bởi SOC.

Cách làm an toàn:

1. Giới hạn truy cập cho người được phân quyền điều tra.
2. Ghi nguồn, người thu, thời điểm, phạm vi, hash/integrity khi phù hợp.
3. Tránh viết đè, xóa log hoặc “test trực tiếp” gây thay đổi evidence.
4. Không xuất toàn bộ production database/PII chỉ vì một finding chưa xác định.
5. Dùng bản sao forensic trên môi trường cô lập, test bằng dữ liệu giả nếu có thể.
6. Giữ retention theo quy định nội bộ và nghĩa vụ pháp lý.
7. Phân biệt dữ kiện quan sát được với giả thuyết về exploit/impact.

**Tắt feature có thể đổi log/audit behavior**; cần ghi chính xác các thay đổi để không nhầm khoảng không có traffic với khoảng không có tấn công.

## 33. Forensic integrity và chain of custody

Khi cần đánh giá truy cập trái phép hoặc thay đổi dữ liệu, phải bảo toàn **tính toàn vẹn**:

~~~text
Evidence reference:
  artifactId
  sourceSystem / environment
  collectionTime (UTC + timezone as recorded)
  collectedBy (authorized responder)
  scope and reason
  immutable storage location
  integrity hash (when suitable)
  access audit
  retention policy
~~~

Không lưu secret keys/credentials trong finding ticket để chứng minh access; có thể dùng test canary/token đã vô hiệu hoặc metadata đã redaction nếu đủ. Kênh công khai nội bộ (chat, general issue) cũng có phạm vi người xem lớn hơn forensic store.

Nếu nghi đã có data exfiltration, không kết luận chỉ từ một status code. Cần đối chiếu logs, network records, queries, authorized resources và hạn chế của telemetry. Đối với luồng không có đầy đủ audit, hãy nêu rõ **khoảng không chắc chắn**.

## 34. Đối chiếu trạng thái dữ liệu và side effects đã xảy ra

Sau khi disable, nhóm ứng phó phải xác định:

- Có unauthorized DB reads/updates/deletes nào có thể đã xảy ra?
- Stored rows, permissions, configurations hoặc exported files có bị đổi?
- Object storage có artifacts mới ngoài scope?
- Email/webhook/API calls đã được gửi cho destinations nào?
- Background job nào đang pending, cancelled, completed hoặc unknown?
- Có token/credential nào có khả năng đã lộ và cần revoke/rotate?
- Có cached HTML/CSV/PDF chứa output bị ảnh hưởng không?
- Có cross-tenant cache/response leak ở downstream không?

Việc **phục hồi dữ liệu** hoặc thực hiện compensating action phải theo playbook, có backup/snapshot, owner và kiểm lại đối tượng. Không tự rollback database bằng thao tác rộng khi chưa hiểu transactions, data dependencies hoặc legal retention.

Nếu một API trả `403` sau khi mutation đã commit, sự kiện cần ghi như **unauthorized side effect**, không phải containment thành công.

## 35. Monitoring để biết kill switch có hiệu lực

Một bộ metrics an toàn:

~~~text
feature_disabled_requests_total
feature_policy_unknown_total
feature_policy_stale_total
feature_sink_invocations_total
feature_jobs_quarantined_total
feature_jobs_inflight_gauge
feature_background_retries_total
feature_denied_tool_proposals_total
feature_config_version_by_region
~~~

Metric labels nên chỉ gồm **feature/operation/region/version đã allowlist**, tránh gắn raw payload, email/username hoặc URL.

Tín hiệu quan trọng:

- Sau khi disabled có còn **sink invocation** không?
- Có instance chưa nhận config hoặc thấy policy `UNKNOWN`?
- Có job cũ được retry/redrive?
- Có response success nào có side effect khi policy disabled?
- Có spike lỗi nền gây tác động ngoài phạm vi tính năng?
- Có clients retry vô hạn hoặc tạo request load bất thường?
- Có shadow/canary environment đã bật lại ngoài ý muốn?

Một dashboard “số request HTTP bị từ chối tăng” là tín hiệu tốt nhưng **không đủ** nếu background sink vẫn chạy.

## 36. Unit test: disabled nghĩa là không gọi sink

Một test bằng `node:test`, không cần renderer thật:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function guardedRender(policy, renderer, input) {
  const state = await policy.current("CUSTOM_TEMPLATE_PREVIEW");

  if (state !== "ENABLED") {
    return {ok: false, code: "FEATURE_TEMPORARILY_UNAVAILABLE"};
  }

  return {
    ok: true,
    data: await renderer.render(input)
  };
}

test("DISABLED không chạy renderer", async () => {
  let calls = 0;
  const policy = {current: async () => "DISABLED"};
  const renderer = {
    render: async () => {calls++; return "irrelevant";}
  };

  const result = await guardedRender(
    policy, renderer, {marker: "synthetic-user-input"}
  );

  assert.equal(result.ok, false);
  assert.equal(calls, 0);
});

test("UNKNOWN cũng fail closed", async () => {
  let calls = 0;
  const policy = {current: async () => "UNKNOWN"};
  const renderer = {
    render: async () => {calls++; return "irrelevant";}
  };

  await guardedRender(policy, renderer, {});
  assert.equal(calls, 0);
});
~~~

Test trên chứng minh một **guard function** không gọi renderer khi trạng thái không phải `ENABLED`. Nó không chứng minh mọi entrypoints đều dùng guard; cần integration/E2E tests cho HTTP, worker, GraphQL, tool executor và process adapter.

## 37. Test khi đọc config lỗi: fail closed, không rơi vào trạng thái bật

Trong ứng dụng thực, đọc feature flag có thể timeout/unavailable. Một helper robust:

~~~js
async function safeFeatureState(featureClient, featureCode) {
  try {
    const decision = await featureClient.evaluate(featureCode);
    if (decision?.state === "ENABLED" &&
        decision?.isFresh === true) {
      return "ENABLED";
    }
    return "DISABLED";
  } catch {
    return "DISABLED";
  }
}
~~~

**Ví dụ này giả định `isFresh` được xác định từ cấu hình signed/versioned theo thiết kế**, không lấy từ raw request. Một hệ thống cần **monotonic emergency-disable epoch** hoặc cơ chế consistency cụ thể nếu phiên bản cấu hình cũ có thể đến sau bản mới.

Test các trạng thái:

- `DISABLED` → không gọi sink.
- `UNKNOWN`/missing flag → không gọi sink.
- Config fetch timeout/throws → không gọi sink.
- Stale cached `ENABLED` → không gọi sink nếu policy yêu cầu fresh state.
- Client-supplied `featureEnabled=true` → bị bỏ qua.
- Tenant override còn `ENABLED` trong emergency scope → bị áp global deny ưu tiên.

Tránh ghi một client library mới ngay lúc khẩn cấp mà chưa có tests; nếu feature flag infrastructure không hỗ trợ fail-closed reliably, có thể cần **deployment-level deny gate hoặc giảm quyền runtime** song song.

## 38. Integration test: response denied và DB state không đổi

Một test mô tả:

~~~text
Given:
  incident flag USER_TEMPLATE_PREVIEW = DISABLED
  tenant_A có template t_A
  tenant_B có template t_B
  renderer/DB fixtures có spy counters

When:
  user_A gọi public API preview t_A
  user_A gọi preview t_B
  internal worker nhận pending preview job
  GraphQL resolver nhận preview operation

Then:
  tất cả đường bị deny theo policy
  renderer invocation count == 0
  DB mutation count == 0
  no outbound network/tool calls
  safe error code, không raw template/SQL/stack
  request and job IDs được correlation đúng
~~~

Nếu operation là read-only preview, **DB reads cho authentication/policy** vẫn có thể diễn ra, nên assertion chính xác phải là **không gọi vulnerable sink/không phát side effect ngoài policy**, không yêu cầu tổng số DB queries của toàn request bằng 0.

Test với IDs có thật của tenants khác nhau để tránh một test “không tìm thấy resource” pass trước khi đi tới guard. Để kiểm policy gate, có thể dùng fixture **principal được phép** và disabled flag, bảo đảm denial do flag chứ không phải auth failure. Các tests phân quyền chạy riêng.

## 39. Worker test: không enqueue mới, không replay job cũ

Một test có thể mock queue/worker để kiểm hai điều kiện khác nhau:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function submitExport(policy, queue, job) {
  if ((await policy.state("CUSTOM_EXPORT")) !== "ENABLED") {
    return {accepted: false, code: "FEATURE_DISABLED"};
  }
  await queue.enqueue(job);
  return {accepted: true};
}

async function executeExportJob(policy, exporter, job) {
  if ((await policy.state("CUSTOM_EXPORT")) !== "ENABLED") {
    return {completed: false, quarantine: true};
  }
  await exporter.run(job);
  return {completed: true};
}

test("tắt export ở cả producer và consumer", async () => {
  const policy = {state: async () => "DISABLED"};
  const observed = {enqueues: 0, exports: 0};

  const queue = {
    enqueue: async () => {observed.enqueues++;}
  };
  const exporter = {
    run: async () => {observed.exports++;}
  };

  const job = {id: "synthetic-job-1"};

  assert.equal(
    (await submitExport(policy, queue, job)).accepted,
    false
  );
  assert.equal(
    (await executeExportJob(policy, exporter, job)).quarantine,
    true
  );
  assert.deepEqual(observed, {enqueues: 0, exports: 0});
});
~~~

Trong hệ thống thật, **quarantine state phải được commit an toàn** theo queue semantics; không nên chỉ trả `{quarantine: true}` rồi để broker tự retry vô hạn. Test tích hợp còn cần kiểm consumer không ack sai, dead-letter và redrive không làm job bị mất hoặc được chạy lại ngoài policy.

## 40. Kiểm race conditions và emergency config epoch

Một race:

~~~text
T0: worker đọc flag ENABLED phiên bản 10
T1: control plane phát lệnh DISABLED phiên bản 11
T2: worker vẫn giữ cache phiên bản 10
T3: worker thực thi sink theo state cũ
~~~

Để tăng độ tin cậy:

- Phân phối **monotonic config version/epoch** khi hạ capability.
- Không ghi đè state mới bằng event/cached value có version cũ.
- Thực hiện policy check tại **shared sink/capability boundary** ngay trước hiệu ứng.
- Với long-running jobs, dùng checkpoint/cancellation.
- Chặn intake ở gateway trước, nhưng không lấy nó làm bằng chứng worker đã dừng.
- Có acknowledgement/version/lastSeen cho từng worker/region.
- Nếu có traffic tại instance stale, drain instance hoặc block route/network theo runbook.
- Với hệ thống không có strong consistency, nêu rõ **bounded propagation window** và áp lớp cô lập độc lập khi cần.

Một check ngay trước sink **không thể thu hồi thao tác đã bắt đầu**. Với hậu quả cực lớn, có thể cần maintenance isolation ở tầng downstream credentials, DB grants hoặc network để đảm bảo không còn capability thực thi trong khoảng propagation.

## 41. Validation bằng synthetic canary thay vì thử khai thác production

Các probes kiểm feature disabled nên **không gây tác động**:

- Một request với principal được phép gọi feature nhưng flag `DISABLED`.
- Một synthetic template data value chứa marker vô hại để kiểm renderer không được gọi.
- Một file ID thử nghiệm, không phải đường dẫn hệ thống thật.
- Một queue job chỉ chứa synthetic fixture và idempotency key.
- Một GraphQL operation hoặc gRPC request dùng fake resource được sở hữu hợp lệ.
- Một tool proposal của LLM có action write giả, dùng fake adapter hoặc environment cô lập.
- Một truy vấn với chữ có apostrophe/Unicode hợp lệ để kiểm data không thành SQL source sau bản sửa.

Các tests nên **assert không có sink call, DB mutation hoặc external request**, chứ không cố chứng minh bằng payload phá hoại. Với hệ thống production, probes phải nằm trong hoạt động được phép và được tổ chức chấp thuận; thường dùng staging/sandbox và **telemetry quan sát thực** để xác minh production state.

## 42. Hậu quả khi tắt nhầm: cần phương án degraded service

Một tính năng không an toàn có thể phục vụ quy trình quan trọng:

- Import chứng từ kế toán.
- Tạo hóa đơn hoặc xử lý yêu cầu khách hàng.
- Tìm kiếm người dùng trong directory.
- Xuất báo cáo tuân thủ.
- Đọc/ghi tài liệu theo quyền.
- Tạo nội dung và kết quả tự động từ LLM.

Nếu tắt toàn bộ:

- Người dùng có mất dữ liệu đang nhập không?
- Có retry storm làm quá tải service không?
- Có backlog/queue tồn đọng dẫn tới trễ deadline không?
- Có nghiệp vụ thiết yếu cần quy trình thủ công hoặc bản data-only an toàn không?
- Có lỗi đáp ứng hợp đồng với khách hàng hoặc nghĩa vụ thông báo không?
- Có gián đoạn trên hệ thống khác do shared dependency bị revoke không?
- Có thể giữ **read-only** hoặc fixed operations mà không gọi vulnerable sink không?

Đường thay thế phải **được kiểm tra bảo mật**, không được chuyển sang endpoint legacy ít kiểm soát chỉ để “làm cho hoạt động trở lại”. Thay đổi phương án vận hành cần có owner và thông báo thời gian dự kiến dựa trên thông tin đã được phê duyệt.

## 43. Giao tiếp trong incident: trung thực về trạng thái và phạm vi

Các dạng thông báo khác nhau:

**Nội bộ incident channel** cần quyết định, version/scope của kill switch, entrypoint coverage, owners, evidence refs, trạng thái kiểm thử và các khoảng chưa chắc chắn.

**Đội hỗ trợ/khách hàng** cần biết tính năng đang tạm gián đoạn, thao tác nào không khả dụng, dữ liệu có cần gửi lại hay không và đường liên hệ hỗ trợ. Không công bố phương pháp khai thác hoặc kết luận dữ liệu bị lộ trước khi có bằng chứng.

**Privacy/legal/compliance** tham gia khi có căn cứ về dữ liệu/điều khoản liên quan; nghĩa vụ và thời hạn thông báo phụ thuộc pháp luật/hợp đồng, không nên suy từ một mẫu bài học.

Ví dụ thông báo nội bộ ngắn:

~~~text
Tính năng CUSTOM_TEMPLATE_PREVIEW đã được đặt DISABLED
tại các môi trường/region trong scope sự cố.

New preview requests nhận FEATURE_TEMPORARILY_UNAVAILABLE.
Workers và pending jobs được kiểm theo danh sách theo dõi.
Chưa kết luận về phạm vi dữ liệu bị ảnh hưởng;
nhóm đang đối chiếu log và side effects.

Không bật lại cho tới khi có owner approval, regression PASS
và xác nhận triển khai bản sửa trên các components liên quan.
~~~

Đây chỉ là **mẫu cách diễn đạt**, không khẳng định một sự cố cụ thể đã được xử lý.

## 44. Phân tích nguyên nhân gốc song song với containment

Sau khi chặn, xác định **data/syntax crossing** thật:

~~~text
Source:
  HTTP JSON / stored DB field / file / tool result

Transformation:
  decode / normalize / string interpolation / spread object

Interpreter:
  SQL / NoSQL / shell / template / browser / LDAP / XPath / LLM tool

Authority:
  DB role / OS UID / browser session / tool account

Effect:
  read / write / exfiltrate / remote call / compute cost
~~~

Nội dung cần sửa không chỉ là câu lệnh tấn công:

- SQL: parameter binding, code-owned identifiers/operators và tenant resource scope.
- NoSQL: typed filter builder, không truyền raw operator object.
- Shell: executable/argv cố định, option policy, không shell interpolation.
- Template: trusted source, data-only context, restricted helpers/loader.
- XSS: contextual output encoding, DOM text APIs, rich HTML sanitization.
- LDAP/XPath: variable binding/escaping đúng grammar và limited directory privileges.
- Prompt injection: provenance của data, tool policy gate, per-action authorization.
- File/import: safe loaders, path/ownership checks, isolation.
- Mọi loại: safe errors, least privilege, resource budgets, regression tests.

**Cập nhật thư viện có thể cần thiết nhưng không sửa ứng dụng đang dùng unsafe API.** Root cause review cần xem call sites và config/runtime thật.

## 45. Từ containment đến bản sửa đã được kiểm chứng

Một kế hoạch remediation có các bằng chứng:

1. **Reproduce safely:** synthetic failing test trong môi trường cô lập và được phép.
2. **Fix code/API:** loại data-to-source interpolation hoặc thay unsafe generic interpreter bằng typed adapter.
3. **Narrow privileges:** runtime identity, DB grants, filesystem/network/tool scope, chỉ cần quyền tối thiểu.
4. **Functional regression:** dữ liệu hợp lệ (Unicode, apostrophe, markers) vẫn hoạt động.
5. **Security regression:** unknown operators/flags/template source không đi tới sink.
6. **Authorization regression:** user A không đọc/ghi tài nguyên của user B.
7. **Side-effect assertion:** denial không gây DB/file/email/tool effects.
8. **Error/output validation:** không leak SQL, stack, credentials, private paths.
9. **Deployment validation:** đúng artifact/config được deploy vào đúng regions/workers.
10. **Owner review:** chốt residual risk và điều kiện mở lại.

Một patch pass unit tests nhưng thiếu integration/deployment evidence không tự đủ để gỡ emergency disable trong môi trường rủi ro cao.

## 46. Re-enable phải là quy trình có điều kiện

Một quyết định bật lại nên có **go/no-go checklist**:

| Điều kiện | Bằng chứng mong đợi |
| --- | --- |
| Root cause identified | Data flow + sink/authority đã review |
| Fix deployed | Artifact/version/config đúng môi trường |
| Regression tests PASS | Unit/integration/negative paths |
| No bypass path | HTTP/GraphQL/gRPC/worker/cron/tool covered |
| Pending jobs controlled | Quarantine/reprocess policy rõ |
| Least privilege checked | DB/IAM/OS/network/tool scope |
| Error/data exposure checked | Public API + telemetry safe |
| Incident impact reviewed | Known affected assets, open unknowns |
| Observability ready | Alert rules/dashboards/owners |
| Re-enable authorization | Incident commander + service owner theo policy |

Cách mở lại:

1. Ưu tiên **sandbox/staging**, test synthetic fixtures.
2. Mở cho một nhóm kiểm soát/tenant/test role nếu policy cho phép.
3. Quan sát sink invocations và side effects.
4. Mở dần scope, regions và throughput, không áp dụng “global enable” ngay khi chưa chắc.
5. Kiểm backlog, scheduled jobs và dead-letter trước khi redrive.
6. Duy trì rollback/kill switch sẵn sàng và định nghĩa ngưỡng tắt lại.

Không xem “không có cảnh báo trong vài phút” là bằng chứng không còn injection; phải có **regression test với oracle rõ**.

## 47. Rollback khác disable; tránh rollback về bản có lỗi

Rollback phiên bản ứng dụng có thể hữu ích khi một release mới giới thiệu lỗ hổng. Nhưng:

- Bản cũ có thể cũng tồn tại cùng vulnerable sink.
- Database migrations hoặc queue schemas có thể không tương thích.
- Cache và stored artifacts tạo ở bản mới vẫn còn.
- Container runtime/sidecars/credentials có thể không rollback theo binary.
- Traffic có thể đến canary/stale pool đang chạy version khác.
- Re-enqueue jobs từ version cũ có thể thực thi raw data bị quarantine.

Do đó cần đánh giá rõ **rollback tới artifact nào, đã kiểm phiên bản đó chưa, kill switch còn enforce được không**. Đôi khi **giữ disable và phát hành forward fix** an toàn hơn rollback. Quyết định phải dựa trên compatibility, impact và bằng chứng.

## 48. Runbook tối giản cho “Disable vulnerable feature”

~~~text
INCIDENT RUNBOOK — FEATURE CONTAINMENT

1. Identify
   Feature code, entrypoints, sink, environments, owners.
   Severity/likelihood/impact và mức chưa chắc chắn.

2. Contain
   Set emergency feature state = DISABLED.
   Block new intake at relevant gateways.
   Stop/quarantine job types; assess in-flight actions.
   Narrow runtime credentials/egress when appropriate.

3. Verify
   Confirm config version/ack across all instances/regions.
   Test external/internal/API/worker/tool paths with safe fixtures.
   Assert no vulnerable sink calls or unauthorized side effects.

4. Preserve
   Capture safe timelines, control-plane changes, logs,
   DB/job/file/tool audit metadata under restricted access.

5. Investigate
   Determine actual reachability, affected tenants,
   prior mutations/exports and secrets at risk.

6. Remediate
   Remove data-to-syntax path; restrict privileges;
   patch dependencies/config; add regression tests.

7. Recover
   Owner approval + staged re-enable + monitoring;
   control queue redrive and cached artifacts.

8. Learn
   Improve detection, kill switch design, runbooks,
   incident drills, tests and architecture review.
~~~

Mỗi tổ chức nên gắn **runbook owner, escalation path, emergency change authority, contact channels, evidence location, config identifier và tiêu chí rollback** theo hạ tầng thật. Runbook trên là khung học tập, không đại diện cho chính sách của một công ty cụ thể.

## 49. Diễn tập tabletop: năm tình huống injection

**A — SQL injection nghi trong báo cáo tùy chỉnh.** Một API có `customFilter` truyền thành raw SQL expression, DB role đọc nhiều tenants.

*Bài tập:* Chọn phạm vi tắt query builder, kiểm alternate routes và jobs, hạ quyền read DB nếu cần. Chứng minh prepared values và tenant scope trước khi mở lại.

**B — SSTI trong template preview.** Ngăn tạo template mới nhưng scheduled email job vẫn render stored templates.

*Bài tập:* Tắt cả preview và cron/worker render source liên quan, quarantine jobs, kiểm helpers/loader/secret exposure. Dùng safe data-only template khi đã xác minh.

**C — XSS trong stored Markdown.** Rich-text editor không còn nhận upload nhưng CDN vẫn phân phối HTML cũ.

*Bài tập:* Tắt serving path/sanitize/rebuild artifacts, kiểm caches và browser DOM; đừng chỉ nhìn endpoint save.

**D — Prompt injection qua tài liệu RAG.** Agent được phép đọc file nhưng có tool chia sẻ email.

*Bài tập:* Tắt write/share tool tại executor, kiểm ACL/recipient, queue/pending tool calls, không dựa vào một system prompt “ignore instructions”.

**E — Command injection trong PDF converter.** Endpoint trả 503 nhưng worker cũ vẫn có thể gọi shell.

*Bài tập:* Pause/guard worker, kiểm in-flight child processes, reduce OS creds/egress, test no shell/option injection và quyền file trước khi re-enable.

## 50. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ ẩn nút UI | Direct API/internal job vẫn chạy | Backend capability guard |
| Chỉ dùng WAF rule | Bypass, false positive, backend không được kiểm | Multi-layer containment và fix sink |
| Flag `OFF` nhưng fallback thành `ON` khi config lỗi | Stale/unavailable làm mở lại đường lỗi | Fail-closed policy cho capability nguy hiểm |
| Chặn HTTP nhưng quên worker | Pending jobs vẫn thực thi | Producer + consumer + shared gate |
| Pause queue nhưng quên in-flight | Process/transactions đang chạy | Cancellation/reconcile theo state |
| Chỉ tắt create mà vẫn serve cached artifact | Stored XSS/data leak vẫn xảy ra | Evaluate cached/exported outputs |
| Tin tenant override cũ | Một số tenants còn chạy | Emergency global deny precedence |
| Chỉ kiểm response status | Sink có thể đã chạy trước khi reject | Spy/state/side-effect assertions |
| Xóa logs để “ngăn rò” | Mất bằng chứng | Restricted preservation + redaction |
| Log raw injection payload vào dashboard | Secondary injection/PII leak | Structured safe telemetry |
| Không test cross-region/legacy routes | Một số instances vẫn bật | Inventory + config ack + probes |
| Gộp `ERROR`/timeout thành containment success | Che trạng thái không chắc chắn | Phân loại unknown và điều tra |
| Mở lại khi thấy service hết báo lỗi | Không có root-cause evidence | Regression + owner approval |
| Rollback về release dễ lỗi | Mở lại cùng lỗ hổng | Verify rollback artifact |
| Reprocess mọi jobs cũ ngay | Replay dữ liệu nguy hiểm và duplicate effects | Quarantine + revalidate/idempotency |
| Cấm dấu câu hợp lệ để “chống SQLi” | Hỏng business data, không sửa gốc | Parameter binding và schema đúng |

## 51. Checklist thực hành trước khi xác nhận contained

- [ ] Đã có incident owner, feature code, sink, exposure và phạm vi ảnh hưởng.
- [ ] Đã phân biệt **đã xác minh** và **đang nghi vấn** về injection/impact.
- [ ] Decision to disable được phê duyệt theo emergency change policy.
- [ ] Control-plane config chỉ cho authorized operators thay đổi.
- [ ] Trạng thái `DISABLED` có version/epoch, audit và thời gian hiệu lực.
- [ ] UI thông báo phù hợp nhưng backend không dựa vào UI.
- [ ] Gateway/route/API đã từ chối new intake trong phạm vi liên quan.
- [ ] Shared adapter chặn trước vulnerable sink; không có legacy bypass.
- [ ] GraphQL/gRPC/internal services áp cùng policy.
- [ ] Tool executor/LLM write capabilities liên quan đã bị chặn.
- [ ] Queue producers/consumers/cron/retry/dead-letter được xử lý.
- [ ] In-flight requests/jobs/processes được thống kê, cancel/reconcile theo policy.
- [ ] Multi-region, multi-instance và tenant overrides đã kiểm config acknowledgment.
- [ ] Unavailable/stale config không tự bật lại capability.
- [ ] Runtime credentials/DB grants/egress được thu hẹp nếu cần.
- [ ] Existing stored artifacts/cache/CDN/exports được đánh giá riêng.
- [ ] Public error contract rõ, không rò query/stack/secret/payload.
- [ ] Audit ghi reason/config version/safe IDs, không raw user input.
- [ ] Bằng chứng được bảo toàn có owner, access control và integrity khi cần.
- [ ] Kiểm DB/file/email/network side effects trước và sau containment.
- [ ] Synthetic probe với **user được phép** xác nhận deny do flag.
- [ ] Negative tests chứng minh không có sink/tool execution sau disable.
- [ ] Đã kiểm alternate routes, background paths, stale instances và cached content.
- [ ] Support/comms biết tác động chức năng và phương án degraded mode.
- [ ] Root-cause fix có data/syntax separation, authorization và least privilege.
- [ ] Regression suite gồm normal inputs, hostile-looking synthetic text và multi-tenant.
- [ ] Re-enable có owner approval, staged rollout và kill switch sẵn sàng.
- [ ] Có monitoring/alert để phát hiện sink invocation hoặc flag divergence khi disabled.
- [ ] Post-incident review bổ sung runbook, diễn tập và test vào CI.

## 52. Ghi nhớ

- **Disable vulnerable feature là biện pháp containment, không phải vá lỗi.** Mục tiêu trước mắt là dừng đường từ dữ liệu không tin cậy đến interpreter/capability bị nghi ngờ.
- **Server-side enforcement quyết định hiệu quả.** Ẩn UI, trả response lỗi hoặc đặt WAF rule không đủ nếu backend, workers, cron, tool executor hoặc cached artifacts vẫn có đường chạy.
- **Fail closed khi capability rủi ro có trạng thái không chắc chắn**, đồng thời quản lý config freshness, version, propagation và quyền bật lại.
- **Tính năng gồm nhiều operations và trạng thái:** new requests, pending jobs, in-flight work, completed side effects và stored outputs cần chính sách khác nhau.
- **Đừng suy containment chỉ từ HTTP status.** Test phải chứng minh sink không chạy, data/resource state không đổi ngoài policy và mọi đường vào đã được bao phủ.
- **Bảo toàn evidence song song với hành động giảm thiểu:** audit, forensic chain, logs, job metadata, file/DB/tool receipts trong kênh hạn quyền.
- **Giảm quyền runtime khi cần:** DB grants, OS UID, secrets, egress, tool capabilities và quotas giúp thu hẹp blast radius, nhưng không thay sửa unsafe interpreter.
- **Khôi phục là quyết định có điều kiện:** sửa root cause, regression PASS, xác minh deployed versions, rà soát jobs/artifacts, owner approval và staged re-enable.
- **Tính đúng nghiệp vụ vẫn quan trọng:** giữ read-only/fixed operations an toàn khi có thể; có degraded flow, tránh retry storm và không loại dữ liệu hợp lệ vô cớ.
- Hệ thống sẵn sàng ứng phó cần **kill switch thiết kế trước + call-path inventory + fail-closed enforcement + safe validation + controlled recovery + post-incident learning**.




