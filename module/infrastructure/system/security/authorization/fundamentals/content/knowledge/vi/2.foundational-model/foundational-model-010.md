# Obligation trong mô hình phân quyền

Khi xây dựng hệ thống **authorization (phân quyền)**, câu trả lời “được phép” hoặc “bị từ chối” đôi khi chưa đủ. Hệ thống có thể cho phép một nhân viên đọc hồ sơ khách hàng, **với điều kiện khi cấp dữ liệu phải che số định danh** và **phải ghi nhận sự kiện truy cập vào nhật ký kiểm toán**. Hai việc đi kèm quyết định ấy được gọi là **obligation**: *nghĩa vụ bắt buộc mà thành phần thực thi quyền phải hoàn thành để quyết định phân quyền có hiệu lực đúng cách*.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, chúng ta dùng mô hình **subject – action – resource – context** để quyết định ai được làm gì trên tài nguyên nào trong ngữ cảnh nào, đồng thời phân biệt **authentication** (xác thực danh tính) và **authorization** (quyết định cấp quyền). Obligation bổ sung một câu hỏi quan trọng vào vòng đời request: **“Nếu chính sách đưa ra quyết định này, hệ thống còn bắt buộc phải làm gì khi thực thi?”**

Bài học thuộc chương **Mô hình nền tảng**, tập trung vào khái niệm, ranh giới trách nhiệm và cách triển khai obligation trong API, dịch vụ và hệ thống đa tenant. Các ví dụ dùng ứng dụng quản lý tài liệu, nhưng nguyên tắc áp dụng tương tự cho hồ sơ tài chính, dữ liệu nhân sự, hệ thống quản trị và dịch vụ nội bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích obligation và phân biệt nó với **quyết định Permit/Deny**, điều kiện chính sách, advice và tác vụ nghiệp vụ thông thường.
- Mô tả vai trò của **Policy Decision Point (PDP)** và **Policy Enforcement Point (PEP)** khi obligation được trả về cùng quyết định.
- Xác định **thời điểm**, **chủ thể thực thi**, **dữ liệu đầu vào**, **kết quả mong đợi** và **cách xử lý thất bại** cho từng obligation.
- Thiết kế các nghĩa vụ thường gặp như ghi audit, ẩn trường dữ liệu, gắn watermark, giới hạn thời hạn truy cập và xác nhận điều kiện bảo mật bổ sung.
- Triển khai obligation ở server theo hướng **fail closed**, kiểm soát tenant, bảo đảm tính nhất quán, khả năng kiểm toán và kiểm thử các trường hợp lỗi.

## 2. Obligation là gì?

Một quyết định authorization thường dựa trên bốn yếu tố:

| Yếu tố | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai yêu cầu? | Người dùng `u-17`, thuộc tenant `t-A` |
| **Action** | Muốn làm gì? | `document:read` |
| **Resource** | Tác động lên đối tượng nào? | Hồ sơ `doc-42` |
| **Context** | Những thông tin nào ảnh hưởng đến quyền? | Vai trò `auditor`, nhãn `confidential`, chính sách tổ chức |

Sau khi đánh giá, hệ thống chính sách có thể trả về một quyết định như:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {
      "id": "mask_fields",
      "phase": "before_response",
      "fields": ["nationalId", "personalPhone"]
    },
    {
      "id": "write_audit",
      "phase": "before_response",
      "eventType": "sensitive_document_read"
    }
  ]
}
```

Ý nghĩa của phản hồi này:

1. Theo chính sách, chủ thể **có thể được phép** đọc tài liệu.
2. Trước khi dữ liệu tới client, **PEP phải thực hiện các obligation áp dụng**: che trường và ghi audit theo bảo đảm đã cam kết.
3. Nếu một nghĩa vụ bắt buộc không thể được thực hiện an toàn, **PEP không được trả dữ liệu nhạy cảm như thể mọi điều kiện đã hoàn tất**.

Một số ngôn ngữ chính sách, chẳng hạn mô hình obligation trong XACML, biểu diễn obligation đi kèm một kết quả hiệu lực nhất định, thường là `Permit` hoặc `Deny`. Cú pháp cụ thể có thể khác giữa sản phẩm; bài này diễn giải nguyên lý chung, không giả định mọi policy engine đều hỗ trợ cùng kiểu kết quả.

**Điểm cốt lõi:** `PERMIT` kèm obligation không có nghĩa là client được quyền nhận ngay mọi dữ liệu gốc. Quyết định là đầu vào để server thực thi có kiểm soát; kết quả quan sát được phải tuân thủ **cả quyền truy cập lẫn nghĩa vụ bắt buộc**.

### Obligation không phải “tự động chạy” trong PDP

Trong một kiến trúc tách bạch trách nhiệm:

- **PDP (Policy Decision Point)** đánh giá chính sách và trả `PERMIT`, `DENY`, có thể kèm obligations và thông tin bổ sung.
- **PEP (Policy Enforcement Point)** nằm tại API, service, gateway hoặc một lớp thực thi thích hợp; chặn hoặc cho phép thao tác và **thực thi các nghĩa vụ có liên quan**.
- **PIP (Policy Information Point)** có thể cung cấp thuộc tính để đánh giá: membership, role trong tenant, nhãn phân loại, owner, thời điểm... tùy kiến trúc.
- **Policy Administration Point** hoặc quy trình quản lý chính sách chịu trách nhiệm định nghĩa, xét duyệt, phiên bản hóa và triển khai chính sách.

Nếu PDP trả yêu cầu `mask_fields` nhưng PEP chỉ kiểm tra `effect === "PERMIT"` rồi trả nguyên bản ghi, hệ thống đã thực thi **sai quyết định trên thực tế**, dù quyết định ban đầu được tính đúng.

## 3. Phân biệt obligation, điều kiện chính sách và advice

Ba khái niệm này cùng liên quan đến chính sách, nhưng đóng vai trò khác nhau:

| Khái niệm | Vai trò | Ví dụ | Nếu không đáp ứng |
| --- | --- | --- | --- |
| **Policy condition** (điều kiện) | Được đánh giá **để ra quyết định** | User phải là thành viên đang hoạt động của tenant và có quyền `document:read` | Không cho phép nếu điều kiện bắt buộc sai/không xác minh được |
| **Obligation** (nghĩa vụ) | Công việc **bắt buộc đi kèm khi thực thi quyết định** | Trước khi trả hồ sơ phải che `nationalId` và ghi audit | Không hoàn tất thao tác theo cách vi phạm chính sách |
| **Advice** (khuyến nghị) | Thông tin hướng dẫn không có tính bắt buộc theo hợp đồng chính sách | Gợi ý hiển thị banner “Dữ liệu mật” | Việc bỏ qua advice không tự làm quyết định mất hiệu lực |
| **Business workflow** (luồng nghiệp vụ) | Công việc thuộc bản thân hành động được yêu cầu | Gửi email thông báo sau khi người dùng tạo yêu cầu chia sẻ | Tuân theo quy tắc nghiệp vụ; chỉ trở thành obligation nếu được chính sách chỉ định |

Ví dụ: chính sách `“Chỉ auditor được đọc hồ sơ confidential”` là một **điều kiện** để cho phép. Chính sách `“Khi cho auditor đọc hồ sơ confidential thì phải che dữ liệu định danh trước khi trả”` chứa **obligation**. Gợi ý `“Hiển thị lời nhắc tuân thủ trên UI”` có thể là **advice**, nếu việc hiển thị là tùy chọn.

Không nên đánh đồng obligation với một lời nhắc trong giao diện. Nếu nghĩa vụ có tính bảo mật hoặc tuân thủ, **server phải sở hữu khả năng thực thi hoặc có cơ chế xác nhận thực thi đáng tin cậy**. Client do người dùng kiểm soát không phải nơi phù hợp để bảo đảm việc che dữ liệu nhạy cảm đã gửi nguyên vẹn qua mạng.

### Nghĩa vụ gắn với quyết định nào?

Obligation cần quy định rõ nó áp dụng khi quyết định là `PERMIT`, `DENY` hay một kết quả khác:

- Khi `PERMIT`: che trường dữ liệu, ghi sự kiện cho phép, thêm watermark vào bản xuất, đặt thời hạn token đã cấp.
- Khi `DENY`: ghi sự kiện truy cập bị từ chối, tạo dấu vết điều tra hoặc tăng chỉ số giám sát; việc này **không chuyển Deny thành Permit**.
- Khi PDP không thể ra quyết định đáng tin cậy, ví dụ thiếu thuộc tính hoặc lỗi đánh giá: xử lý theo thiết kế **fail closed** và quy định về log lỗi, không tự suy rằng chưa nhận được obligation thì được phép bỏ qua phân quyền.

Trong một số hệ thống, logging trên đường từ chối được thiết kế như cơ chế kiểm toán độc lập thay vì obligation tường minh. Hai cách đều có thể hợp lệ nếu hợp đồng thực thi rõ ràng và không bỏ sót sự kiện quan trọng.

## 4. Obligation đi qua vòng đời request như thế nào?

```mermaid
flowchart TD
    A["Client gửi request"] --> B["Authentication: xác thực subject"]
    B --> C["Tạo context tin cậy: action, tenant, resource"]
    C --> D["PEP yêu cầu PDP đánh giá policy"]
    D --> E{"Kết quả quyết định?"}
    E -- "DENY" --> F["Chặn thao tác, thực thi audit bắt buộc nếu áp dụng"]
    F --> G["Trả lỗi phù hợp, không lộ dữ liệu"]
    E -- "PERMIT" --> H{"Hiểu và thực thi được mọi obligation bắt buộc?"}
    H -- "Không" --> X["Fail closed, không trả dữ liệu nhạy cảm"]
    H -- "Có" --> I["Thực hiện obligation trước thao tác nếu có"]
    I --> J["Truy xuất/thao tác trong phạm vi được phép"]
    J --> K["Thực hiện obligation trước response: mask, audit..."]
    K --> L{"Đã đáp ứng nghĩa vụ bắt buộc?"}
    L -- "Không" --> X
    L -- "Có" --> M["Trả response đã bảo vệ"]
```

Sơ đồ là luồng khái niệm. Trên thực tế, một số ràng buộc quyền cần được áp dụng **ngay trong câu truy vấn** trước khi tải tài nguyên, và một số obligation có thể phải thực hiện trong cùng transaction với thao tác ghi. Việc chọn vị trí PEP phải phù hợp với tính chất tài nguyên: API response, lệnh ghi database, file xuất, message phát đi hoặc quyết định của dịch vụ nền.

### Bốn câu hỏi phải xác định cho mỗi obligation

**1. Làm gì?** Mỗi obligation cần tên định danh và tham số cụ thể: `mask_fields(fields=["nationalId"])`, `write_audit(eventType="document_read")`. Không sử dụng một chuỗi mơ hồ như `"secure_response"` mà mỗi service diễn giải khác nhau.

**2. Khi nào?** Trước đọc dữ liệu, trước cập nhật, trước khi gửi response, trong lúc tạo file, trong transaction hay sau khi có bằng chứng lưu bền vững? Thời điểm quyết định tính đúng đắn. Nghĩa vụ che trường chỉ có ý nghĩa nếu chạy **trước khi dữ liệu rời server**.

**3. Ai thực hiện và ai xác nhận?** PEP có tự che dữ liệu hay giao cho một thành phần đã được kiểm soát? Làm sao phát hiện lỗi? Có thể coi là thành công chỉ khi bên nhận đã **xác nhận hoàn tất** điều được yêu cầu theo hợp đồng.

**4. Thất bại thì sao?** Có được retry không? Có cần rollback, trả lỗi, huỷ message, ghi cảnh báo hoặc ngăn cấp phát token? Với nghĩa vụ bắt buộc, chính sách phải quy định ứng xử khi không thể hoàn thành; không silently ignore.

## 5. Các kiểu obligation thường gặp

| Obligation | Điểm thực thi | Yêu cầu an toàn |
| --- | --- | --- |
| **Ghi audit bắt buộc** | Khi xử lý quyết định hoặc trước khi hoàn tất thao tác | Ghi actor, action, tenant, resource, outcome, thời điểm; tránh token/bí mật |
| **Mask/redact trường** | Trước khi serialize và trả response | Loại hoặc biến đổi trường nhạy cảm **ở server**, kể cả list, export và file |
| **Watermark tài liệu** | Trong pipeline tạo PDF/ảnh/file tải xuống | Áp dụng vào chính bản xuất phát hành; kiểm tra nội dung đã gắn dấu |
| **Giới hạn phạm vi/TTL của quyền cấp** | Trước phát token, URL tải xuống hoặc session hạn chế | Cấp đúng scope và thời hạn tối đa; không tin tham số client tự chọn |
| **Ràng buộc cách xử lý dữ liệu** | Trong bước xử lý hoặc phát dữ liệu | Ví dụ chỉ phát các trường công khai, không đẩy vào hàng đợi ngoài phạm vi |
| **Đảm bảo xác thực bổ sung trước thao tác nhạy cảm** | Trước khi hoàn tất hành động | Có bằng chứng MFA/step-up hợp lệ; nếu thiếu phải yêu cầu thêm và chưa cho thực thi |
| **Ghi lý do từ chối** | Đường `DENY` và kiểm toán bảo mật | Lưu lý do nội bộ có kiểm soát, không làm lộ chi tiết nhạy cảm cho client |

**Lưu ý về MFA/step-up:** hệ thống có thể biểu diễn yêu cầu bảo đảm phiên đăng nhập mạnh hơn như điều kiện chính sách, kết quả “challenge” riêng hoặc obligation cần kiểm chứng trước khi cấp phép. Dù chọn cách nào, một `PERMIT` không được khiến hành động nhạy cảm thực hiện **trước** khi bằng chứng xác thực bổ sung trở nên hợp lệ.

### Không dùng obligation để sửa chữa một quyết định sai

Obligation không thay thế các kiểm tra cốt lõi:

- Kiểm tra user thuộc tenant `t-A` là điều kiện phân quyền; không thể cho phép toàn bộ rồi yêu cầu frontend “nhớ lọc tenant”.
- Quyền cập nhật đúng tài liệu là điều kiện authorization cấp đối tượng; không thể cấp quyền sửa mọi tài liệu rồi chỉ ghi audit.
- Một obligation `mask_fields` **không tự động làm an toàn** API trả cả danh sách tài nguyên vốn user không được phép biết tồn tại. Trước tiên phải giới hạn **tài nguyên và bản ghi được phép truy cập**.

Phải tách hai trách nhiệm: **quyết định đối tượng nào được phép truy cập**, sau đó **thực hiện nghĩa vụ bắt buộc khi phân phối hoặc xử lý đối tượng được phép**.

## 6. Thiết kế hợp đồng obligation

Mỗi obligation nên có một hợp đồng kỹ thuật được version hóa, tối thiểu gồm:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `id` | Định danh nhất quán, đăng ký tại PEP | `mask_fields` |
| `version` | Cho phép thay đổi định dạng có kiểm soát | `1` |
| `applicableEffect` | Hiệu lực mà nghĩa vụ đi kèm | `PERMIT` |
| `phase` | Thời điểm phải hoàn tất | `before_response` |
| `parameters` | Đầu vào có cấu trúc, được validate | `fields: ["nationalId"]` |
| `executor` | Thành phần chịu trách nhiệm | API service / renderer / audit adapter |
| `failurePolicy` | Cách xử lý thất bại | `fail_closed` |
| `evidence` | Bằng chứng hoàn tất phù hợp | Audit receipt, tài liệu đã redacted |

Không nhất thiết API thực tế phải dùng đủ các trường trên; chúng mô tả một **hợp đồng có thể kiểm thử**. Với policy engine nhận cấu hình từ ngoài tiến trình, PEP phải kiểm tra schema, version, danh sách obligation được hỗ trợ, loại/giá trị tham số và ranh giới tenant. Tên trường cần che không được được diễn giải như câu SQL, mã JavaScript hoặc đường dẫn file tùy ý.

Nếu PDP trả `PERMIT` cùng obligation PEP không hiểu hoặc không thể thực hiện, **không được bỏ qua nghĩa vụ rồi trả dữ liệu**. Tùy hợp đồng, hệ thống có thể chuyển thành lỗi phân quyền nội bộ, báo lỗi dịch vụ hoặc không thực hiện tác vụ. Quyết định lỗi HTTP bên ngoài phải tránh tiết lộ chi tiết chính sách.

### Thứ tự thực thi

Có thể chia obligation thành các pha:

1. **Before operation:** kiểm chứng môi trường được phép, điều kiện bảo đảm, phương án lưu audit hoặc ràng buộc trước giao dịch.
2. **During operation:** bảo vệ quá trình truy vấn, xuất bản, phát hành tài nguyên, tạo file; những nghĩa vụ liên quan tính toàn vẹn có thể cần cùng transaction.
3. **Before response / release:** che dữ liệu, gắn watermark, ghi nhận audit bắt buộc hoặc bảo đảm bản ghi audit đã được lưu bền vững trước khi công khai.
4. **After operation:** theo dõi, truyền thông báo, đồng bộ; chỉ dùng cho obligation bắt buộc nếu có cơ chế **đảm bảo hoàn tất** phù hợp, ví dụ outbox bền vững và xử lý lại an toàn.

Không phải obligation nào cũng có thể đặt vào bước bất đồng bộ. Nếu chính sách yêu cầu “ghi audit thành công trước khi phát hành dữ liệu”, việc chỉ gửi một lời gọi fire-and-forget sau response **không thỏa hợp đồng**. Ngược lại, nếu hợp đồng yêu cầu “sự kiện phải được lưu bền vững để giao cho bộ xử lý audit”, ghi vào transactional outbox trước commit có thể đáp ứng nghĩa vụ giao nhận, ngay cả khi worker xử lý sự kiện sau đó.

## 7. Ví dụ: Đọc hồ sơ có nghĩa vụ che trường và ghi audit

Giả sử hệ thống quản lý hồ sơ đa tenant có quy tắc:

> User có vai trò `auditor` đang hoạt động trong tenant chỉ được đọc tài liệu `confidential` thuộc tenant đó nếu server ẩn số định danh, ẩn số điện thoại và ghi audit trước khi trả response.

Điều kiện **thành viên tenant**, **role**, **quyền đọc** và **resource.tenantId** là phần ra quyết định. `mask_fields` và `write_audit` là các **obligations** của đường `PERMIT`.

### Mã minh họa TypeScript

Mã dưới đây tập trung vào hợp đồng PEP/PDP và nghĩa vụ trước response. `requireAuthenticated`, `repository` và `auditStore` là các thành phần giả định; trong hệ thống thật cần tích hợp với middleware, database và xử lý lỗi hiện có.

```ts
type Subject = {
  id: string;
  memberships: { tenantId: string; role: string; active: boolean }[];
};

type Document = {
  id: string;
  tenantId: string;
  classification: "public" | "confidential";
  title: string;
  body: string;
  nationalId: string | null;
  personalPhone: string | null;
};

type Obligation =
  | { id: "mask_fields"; fields: ("nationalId" | "personalPhone")[] }
  | { id: "write_audit"; eventType: "confidential_document_read" };

type Decision =
  | { effect: "DENY" }
  | { effect: "PERMIT"; obligations: Obligation[] };

function authorizeRead(
  subject: Subject,
  tenantId: string,
  doc: Document
): Decision {
  const member = subject.memberships.find(
    m => m.tenantId === tenantId && m.active
  );

  // Điều kiện cấp quyền: giới hạn tenant và role.
  if (!member || doc.tenantId !== tenantId) return { effect: "DENY" };
  if (doc.classification === "confidential" && member.role !== "auditor") {
    return { effect: "DENY" };
  }

  if (doc.classification === "confidential") {
    return {
      effect: "PERMIT",
      obligations: [
        { id: "mask_fields", fields: ["nationalId", "personalPhone"] },
        { id: "write_audit", eventType: "confidential_document_read" }
      ]
    };
  }

  return { effect: "PERMIT", obligations: [] };
}

async function handleReadDocument(req: Request, res: Response) {
  const subject = requireAuthenticated(req);  // 401 nếu chưa xác thực
  const tenantId = req.params.tenantId;
  const documentId = req.params.documentId;

  // Query bắt buộc ràng buộc tenant, trước khi đánh giá object policy.
  const doc: Document | null = await repository.findOne({
    id: documentId,
    tenantId
  });
  if (!doc) throw new NotFoundError();

  const decision = authorizeRead(subject, tenantId, doc);
  if (decision.effect === "DENY") throw new ForbiddenError();

  // Chỉ chọn những trường thuộc response contract.
  const response: Record<string, unknown> = {
    id: doc.id,
    title: doc.title,
    body: doc.body,
    nationalId: doc.nationalId,
    personalPhone: doc.personalPhone
  };

  for (const obligation of decision.obligations) {
    switch (obligation.id) {
      case "mask_fields":
        for (const field of obligation.fields) delete response[field];
        break;

      case "write_audit":
        // appendDurably chỉ resolve khi sự kiện được lưu bền vững.
        await auditStore.appendDurably({
          eventType: obligation.eventType,
          actorId: subject.id,
          tenantId,
          resourceId: doc.id,
          decision: "PERMIT"
        });
        break;

      default:
        // Cả nhánh dự phòng cho obligation ngoài schema khi tích hợp PDP.
        throw new UnsupportedObligationError();
    }
  }

  // Chỉ gửi khi tất cả nghĩa vụ bắt buộc đã hoàn tất.
  return res.json(response);
}
```

**Các giả định và giới hạn của ví dụ:**

- Ví dụ coi `auditor` là vai trò được phép đọc `confidential`. Trong hệ thống thật, quyền xem tài liệu `public` vẫn cần được định nghĩa bằng policy phù hợp, không mặc định cho mọi membership nếu nghiệp vụ không cho phép.
- Kiểu `Obligation` giúp giới hạn biến thể ở **compile time**; khi đọc quyết định JSON từ một PDP độc lập, **phải validate ở runtime** trước khi đưa vào vòng lặp. Không cast mù quáng một payload chưa kiểm chứng sang `Decision`.
- Audit chỉ coi hoàn tất khi `appendDurably` xác nhận. Nếu việc ghi audit thất bại, handler ném lỗi và không trả dữ liệu. Adapter phải có chính sách retry, timeout và tránh ghi trùng khi retry.
- Việc `delete response[field]` thích hợp để minh họa field-level redaction. Trong thực tế nên dùng schema/serializer theo quyền, kiểm thử cấu trúc lồng nhau và phân biệt các trạng thái “không trả trường”, “trả giá trị đã che”.
- Response chỉ phát sau khi kiểm tra xong obligation. Nếu dữ liệu được gửi theo **stream**, phải thiết kế PEP chặn trước khi phát byte đầu tiên hoặc có cơ chế biến đổi đáng tin cậy trên stream; không thể thu hồi dữ liệu đã phát.

### Ba đường đi cần phân biệt

| Request | Quyết định | Nghĩa vụ | Kết quả mong đợi |
| --- | --- | --- | --- |
| `auditor` tenant A đọc `confidential` tenant A | `PERMIT` | Mask + audit | Response không có `nationalId` và `personalPhone`; audit đã được lưu |
| `auditor` tenant A đọc document tenant B | Không truy xuất được trong phạm vi tenant A hoặc `DENY` | Không phát dữ liệu; audit từ chối nếu chính sách yêu cầu | Không trả nội dung hoặc xác nhận thông tin riêng của tenant B |
| `auditor` tenant A đọc `confidential` tenant A nhưng audit store lỗi | `PERMIT` về mặt chính sách, obligation không hoàn tất | Fail closed | Không trả response chứa nội dung hồ sơ |

## 8. Thực thi an toàn: fail closed, nhất quán và idempotency

### Fail closed khi thiếu khả năng thực thi

Một nghĩa vụ có thể thất bại vì tham số sai, service audit quá tải, trình tạo watermark lỗi, thao tác che dữ liệu gặp định dạng chưa hỗ trợ hoặc handler không nhận ra `id`. Với nghĩa vụ bảo mật bắt buộc, cách xử lý an toàn là **không cấp phát tài nguyên hoặc trả dữ liệu theo quyết định chưa được thực thi đầy đủ**.

Phân biệt rõ ba trạng thái nội bộ:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Policy DENY** | Chính sách xác định chủ thể không được phép | Từ chối (`403` hoặc `404` phù hợp), audit nếu bắt buộc |
| **Policy PERMIT + obligation hoàn tất** | Đủ quyền và nghĩa vụ đã đáp ứng | Thực hiện/phát kết quả được phép |
| **Policy PERMIT + obligation không thể hoàn tất** | Không thể bảo đảm cách thực thi mà policy yêu cầu | Không phát dữ liệu; xử lý như lỗi thực thi, có thể `5xx`, ghi thông tin chẩn đoán nội bộ |

Lỗi của obligation **không nhất thiết có nghĩa user không có quyền**. Do đó không nên gộp tất cả lỗi hệ thống thành `403`; cần phân biệt nguyên nhân trong log, metrics và thông báo bên ngoài mà vẫn không tiết lộ chính sách.

### Atomicity với thao tác ghi

Ví dụ yêu cầu “chỉ chuyển trạng thái hồ sơ sang `APPROVED` nếu tạo được audit sự kiện phê duyệt”. Nếu thao tác cập nhật DB thành công nhưng nghĩa vụ audit thất bại, hệ thống rơi vào trạng thái **đã thực thi nhưng không đủ bằng chứng bắt buộc**.

Cách xử lý tùy ranh giới dữ liệu:

- Nếu audit và thay đổi nghiệp vụ nằm trong **cùng database/transaction**, có thể ghi cả hai trước commit; một lỗi khiến toàn transaction rollback.
- Nếu gửi audit sang hệ thống khác, cân nhắc **transactional outbox** ghi trong transaction nghiệp vụ, rồi worker chuyển đi với retry và giám sát. Cần xác định nghĩa vụ là “ghi bền vững sự kiện cần gửi” hay “được hệ thống audit đích xác nhận” vì hai cam kết này **khác nhau**.
- Nếu cần phối hợp nhiều hệ thống không có transaction chung, phải có thiết kế trạng thái trung gian, điều phối, retry hoặc biện pháp bù trừ. Không thể giả định chỉ bọc một lời gọi mạng trong khối `try/catch` là đạt tính nguyên tử.

### Idempotency và retry

Trong hệ thống phân tán, một event có thể được xử lý lại hoặc một request được gửi nhiều lần. Nghĩa vụ như gửi email, tạo file, đóng dấu hoặc ghi audit cần cơ chế phân biệt **“thực hiện lại an toàn”** và **“tạo tác dụng phụ trùng”**. Dùng `requestId`/`eventId` hoặc idempotency key có phạm vi tenant và action phù hợp, khóa duy nhất trong kho lưu hoặc kiểm soát duplicate ở consumer.

Không nên gộp toàn bộ dữ liệu nhạy cảm của subject, resource và context vào log để tiện debug. Audit thường chỉ cần actor, action, tenant, resource identifier, kết quả, correlation ID, phiên bản chính sách và mã lý do nội bộ có kiểm soát.

### Giới hạn quyền khi thực thi nghĩa vụ

Obligation handler cũng là code có quyền. Bộ ghi audit chỉ cần quyền ghi kho audit; bộ tạo watermark chỉ cần quyền đọc đúng tệp đầu vào và ghi bản xuất; bộ che dữ liệu không được mở rộng scope truy cập. Với đa tenant, key của cache, tên event, idempotency key và tham số phát tệp cần gắn ngữ cảnh tenant để tránh trộn dữ liệu chéo tổ chức.

## 9. Chính sách obligation cần được quản trị thế nào?

Tổ chức nên thống nhất **registry obligation**: danh sách `id`, version, schema tham số, tác dụng, hiệu lực áp dụng, executor, phase, failure behavior và kiểm thử tương thích. Khi PDP và PEP được triển khai độc lập, thay đổi chính sách có thể đưa ra nghĩa vụ PEP phiên bản cũ chưa hiểu. Vì thế cần kiểm tra khả năng hỗ trợ trước khi triển khai policy, hoặc có cơ chế thương lượng capability và rollout theo phiên bản.

Ví dụ một hợp đồng rút gọn:

```yaml
id: mask_fields
version: 1
appliesTo: PERMIT
phase: before_response
parameters:
  fields:
    allowedValues: [nationalId, personalPhone]
executor: document-api
onFailure: fail_closed
```

Đây là **mẫu mô tả hợp đồng**, không phải cú pháp cố định của một policy engine. Việc thực thi cần bổ sung kiểm soát trường lồng nhau, định dạng response, quyền trên từng field và chấp nhận version.

Mỗi thay đổi policy nên được review với câu hỏi: obligation có chạy **trên mọi đường truy cập** không? Nếu `document:read` được gọi qua REST, GraphQL, batch export hoặc worker, obligation che dữ liệu phải áp dụng tại điểm thực thi chung hoặc tại từng đường phát dữ liệu đã kiểm chứng. Không được dựa vào việc một controller đã có middleware rồi mặc định mọi API cùng an toàn.

Việc quan sát nên theo dõi tỷ lệ obligation thành công/thất bại, loại lỗi, độ trễ, số lần retry, trùng sự kiện và số quyết định bị fail closed. Những chỉ số này giúp phát hiện policy mới gây gián đoạn hoặc một executor ngừng hoạt động.

## 10. Kiểm thử nghĩa vụ cùng quyết định phân quyền

Kiểm thử ở server với nhiều subject, action, resource và tenant; quan sát cả response lẫn các tác dụng phụ. Một ma trận tối thiểu:

| Ca kiểm thử | Đầu vào/giả lập | Kỳ vọng |
| --- | --- | --- |
| `PERMIT` không obligation | User có quyền đọc tài liệu thường | Response hợp lệ, không tự tạo tác dụng phụ ngoài policy |
| `PERMIT` + mask | Auditor đọc hồ sơ mật | Không có giá trị nhạy cảm trong body, file hay stream |
| `PERMIT` + audit | Kho audit hoạt động | Sự kiện có actor/action/tenant/resource và được lưu theo hợp đồng |
| Audit bắt buộc thất bại | Giả lập timeout hoặc lỗi ghi bền vững | Không phát dữ liệu cần bảo vệ; có lỗi/telemetry phù hợp |
| Obligation không hỗ trợ | PDP trả `id` hoặc version lạ | Fail closed, không âm thầm bỏ qua |
| Tham số obligation sai | `fields` chứa giá trị ngoài schema | Reject, không lấy tham số làm mã lệnh hay đường dẫn |
| `DENY` cùng nghĩa vụ audit | User không có quyền, policy yêu cầu ghi từ chối | Thao tác bị chặn và audit được xử lý theo hợp đồng |
| Đổi tenant | User tenant A truy vấn document tenant B | Không trả dữ liệu tenant B; nghĩa vụ không “hợp thức hóa” truy cập |
| Nhiều obligation | Cùng request phải mask, watermark và audit | Đủ tất cả điều kiện cần trước khi phát hành kết quả |
| Ghi và audit trong transaction | Lỗi một phần của transaction | Không commit trạng thái trái với yêu cầu audit |
| Retry | Gửi lại request/event cùng idempotency key | Không tạo tác dụng phụ ngoài phạm vi đã cho phép |
| Nhiều đường vào | REST, export, batch, worker | Obligation bắt buộc được thực thi nhất quán |

Ngoài các ca “happy path”, hãy thử **thiếu handler**, **handler trả success giả**, **sự cố sau khi bắt đầu stream**, **cache chứa bản chưa che**, **response nhiều đối tượng có trường lồng nhau**, và **policy đổi giữa hai request**. Đối với thao tác ghi, xác minh cả trạng thái database sau lỗi; chỉ kiểm tra HTTP status sẽ bỏ sót tác dụng phụ đã xảy ra.

## 11. Những lỗi thiết kế hay gặp

**1. Chỉ nhìn `effect`, bỏ qua `obligations`.** Đây là lỗi cơ bản nhất khi PEP tích hợp PDP: một quyết định `PERMIT` bị thực thi như cho phép vô điều kiện.

**2. Giao obligation bảo mật cho frontend.** Server gửi nguyên dữ liệu rồi mong UI che khi hiển thị; dữ liệu đã lộ qua network, cache hoặc developer tools.

**3. Không nói rõ nghĩa vụ đã được thực hiện khi nào.** “Đã gửi sự kiện audit” không tương đương “đã lưu sự kiện audit bền vững”; “đã xếp job watermark” không tương đương “file phát cho user đã được watermark”.

**4. Bỏ qua lỗi executor.** Một khối `catch` log warning rồi trả response có thể biến nghĩa vụ bắt buộc thành advice trên thực tế.

**5. Gộp sai chính sách truy cập với nghĩa vụ.** Một người không có quyền xem tài liệu tenant B không được phép xem tài liệu đó ngay cả khi đáp ứng obligation ghi audit.

**6. Không kiểm soát version, schema và nguồn tin cậy.** PEP có thể nhận tham số không mong đợi, chạy handler sai kiểu hoặc bỏ qua một nghĩa vụ mà PDP vừa thêm.

**7. Không kiểm thử đường xử lý khác.** API xem tài liệu có mask, nhưng chức năng tải file hoặc export lại trả bản gốc. Nghĩa vụ phải được gắn đúng vào mọi nơi mà tài nguyên được phát hành.

## 12. Checklist cho một obligation mới

- Obligation này bắt buộc vì lý do bảo mật, tuân thủ hay nghiệp vụ nào? Nó gắn với `PERMIT`, `DENY` hay cả hai?
- Tên, version và các tham số đã có schema rõ ràng chưa? Chỉ chấp nhận giá trị được phép?
- PEP nào chịu trách nhiệm thực thi trên **mọi** đường vào có liên quan?
- Phải hoàn tất **trước khi nào**: truy vấn, commit, phát file, gửi response hay phát token?
- Bằng chứng nào xác nhận nghĩa vụ đã thành công? Nếu chỉ enqueue, cam kết giao nhận là gì?
- Khi handler hoặc dịch vụ phụ thuộc lỗi, request sẽ **fail closed** như thế nào? Tác dụng phụ trước đó được rollback hoặc xử lý ra sao?
- Retry có idempotent không? Có chặn trùng và trộn ngữ cảnh giữa các tenant không?
- Có kiểm thử `DENY`, thiếu schema, version chưa hỗ trợ, lỗi audit, truy cập chéo tenant và response nhiều đối tượng không?
- Có logging, metrics, owner, review và kế hoạch triển khai/rollback chính sách không?

## Tổng kết

**Obligation** là phần việc bắt buộc đi kèm **quyết định authorization** và được PEP hoặc thành phần được ủy nhiệm thực thi theo một hợp đồng rõ ràng. Nó không thay thế kiểm tra **subject – action – resource – context**, RBAC, ABAC, quyền ở cấp đối tượng hay tenant. Một thiết kế đúng phải ra quyết định cấp quyền chính xác, thực thi mọi obligation áp dụng **trước thời điểm có thể rò rỉ dữ liệu hoặc gây tác dụng phụ trái chính sách**, xử lý lỗi theo hướng an toàn và tạo bằng chứng kiểm toán phù hợp. Khi làm được như vậy, “được phép truy cập” thực sự có nghĩa là **được truy cập theo đúng các ràng buộc mà chính sách yêu cầu**.
