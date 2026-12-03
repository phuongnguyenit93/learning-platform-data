# Xử lý lỗi Authorization theo nguyên tắc Fail Secure

Trong một hệ thống có phân quyền, **authorization (kiểm tra quyền/ủy quyền)** trả lời câu hỏi: *chủ thể đã được xác thực có được phép thực hiện hành động này trên tài nguyên này trong ngữ cảnh hiện tại hay không?* Câu hỏi khó hơn xuất hiện khi dịch vụ chính sách không trả lời, dữ liệu vai trò bị thiếu, cache quyền đã cũ hoặc chính sách không xác định.

Nguyên tắc **fail secure** yêu cầu hệ thống **không thực hiện thao tác được bảo vệ nếu chưa có quyết định cho phép hợp lệ**. Đây là cách vận dụng *mặc định an toàn* (deny by default), *đặc quyền tối thiểu*, *phòng vệ chiều sâu*, xác định ranh giới tin cậy và xử lý lỗi theo hướng bảo vệ hệ thống trong module **Secure Design Principles**, thuộc chương **Fail secure**.

Bài học tập trung vào cách thiết kế hành vi authorization khi lỗi xảy ra, phân biệt các loại kết quả, tránh các đường vượt quyền, duy trì tính sẵn sàng một cách an toàn và chứng minh thiết kế bằng kiểm thử.

## 1. Phân biệt xác thực, phân quyền và lỗi kiểm tra quyền

- **Authentication:** chứng minh người gọi là ai; ví dụ phiên đăng nhập hợp lệ gắn với tài khoản `u123`.
- **Authorization:** kiểm tra quyền của danh tính đã xác thực đối với một hành động và tài nguyên cụ thể; ví dụ `u123` có được duyệt phiếu chi `e456` hay không.
- **Authentication failure:** chưa xác minh được danh tính người gọi.
- **Authorization denial:** kiểm tra quyền thành công và kết luận người gọi **không được phép**.
- **Authorization evaluation failure:** hệ thống **không thể xác định** người gọi có được phép hay không do lỗi dịch vụ, thiếu thuộc tính hoặc lỗi chính sách.

Đăng nhập thành công không đồng nghĩa có quyền đọc mọi tài liệu, truy cập mọi tổ chức hoặc thực hiện hành động quản trị. Ngược lại, không thể kiểm tra quyền **không đồng nghĩa** với được cấp quyền.

| Kết quả | Ý nghĩa | Hành vi PEP an toàn |
| --- | --- | --- |
| `Permit` | Chính sách trả quyết định cho phép hợp lệ với chủ thể, hành động, tài nguyên, ngữ cảnh | Tiếp tục **đúng phạm vi** đã cho phép |
| `Deny` | Chính sách từ chối rõ ràng | Không thực thi |
| `NotApplicable` | Không có quy tắc cấp phép áp dụng | Mặc định không thực thi |
| `Indeterminate` | Không đủ dữ liệu hoặc lỗi đánh giá, không có quyết định đáng tin | Không thực thi; ghi nhận sự cố |
| Timeout, lỗi mạng, lỗi định dạng hoặc ngoại lệ | Không có kết quả đáng tin | Không thực thi; xử lý như lỗi kiểm tra |

Tên trạng thái tùy hệ thống; một số PDP có cách kết hợp chính sách phức tạp hơn. Tại **điểm thực thi quyền**, bất biến vẫn là: **chỉ cho phép khi có quyết định `Permit` hợp lệ trong đúng ngữ cảnh**. Không coi `null`, `undefined`, chuỗi không nhận biết hoặc object bất kỳ là `Permit`.

## 2. Những bất biến cần giữ trong mọi đường lỗi

1. **Không có phép hợp lệ thì không thực thi:** lỗi authorization không được biến thành đặc quyền mới.
2. **Không mặc định quyền rộng:** thiếu `role`, `tenantId`, phạm vi hành động hoặc thuộc tính tài nguyên không có nghĩa “mọi vai trò/mọi tổ chức”.
3. **Không tin cậy phía client:** các trường như `isAdmin`, `permissions`, `approved=true` hoặc `X-Tenant-Id` do người gọi gửi không phải bằng chứng quyền.
4. **Chính sách áp dụng đúng tài nguyên:** `Permit` cho hóa đơn A và hành động `read` không được áp dụng cho hóa đơn B hoặc `delete`.
5. **Lỗi không rò dữ liệu:** phản hồi không tiết lộ token, quy tắc chính sách nội bộ, nội dung tài nguyên hoặc stack trace.
6. **Không bỏ qua kiểm soát qua đường phụ:** API, worker, hàng đợi, SDK và công cụ quản trị phải giữ điều kiện quyền thích hợp tại điểm thực thi.
7. **Thời điểm quyết định có ý nghĩa:** quyền bị thu hồi, chính sách đổi hoặc tài nguyên chuyển trạng thái có thể làm quyết định trước đó hết hiệu lực.

Những bất biến trên nên được viết thành security requirements có thể kiểm thử, ví dụ: *“Khi dịch vụ kiểm tra quyền không thể trả quyết định hợp lệ, API phê duyệt thanh toán không thay đổi trạng thái khoản thanh toán.”*

## 3. Điểm đặt kiểm soát và ranh giới tin cậy

Một kiến trúc phân quyền thường có:

| Thành phần | Vai trò | Lỗi điển hình |
| --- | --- | --- |
| **PEP (Policy Enforcement Point)** | Chặn request và thực thi quyết định, thường tại API/service | Route quên kiểm tra hoặc coi lỗi là cho phép |
| **PDP (Policy Decision Point)** | Đánh giá quy tắc và trả kết quả quyền | Timeout, 5xx, policy sai phiên bản |
| **PIP (Policy Information Point)** | Cung cấp thuộc tính vai trò, tenant, nhóm, trạng thái tài nguyên | Dữ liệu thiếu, quá hạn hoặc không nhất quán |
| **Kho tài nguyên** | Lưu dữ liệu/thực hiện hành động | Có đường truy cập trực tiếp bỏ qua PEP |

```mermaid
flowchart TD
    C["Client (không tin cậy)"] --> G["API / PEP"]
    G --> I["Xác thực phiên và lấy thuộc tính tin cậy"]
    I --> P["PDP: đánh giá policy"]
    P -->|"Permit hợp lệ"| A["Thực thi đúng phạm vi"]
    P -->|"Deny / NotApplicable"| X["Từ chối"]
    P -->|"Indeterminate / lỗi / timeout"| Y["Tạm hoãn hoặc từ chối, ghi sự kiện"]
    A --> DB[("Kho tài nguyên")]
```

Đặt kiểm tra tại backend là thiết yếu. Ẩn nút “Xóa” hoặc “Duyệt” ở giao diện chỉ cải thiện trải nghiệm, không ngăn người dùng gọi trực tiếp API. Nếu PDP tập trung bị lỗi, **PEP vẫn phải chặn được hành động**. Một worker đọc job từ hàng đợi cũng không được tự bỏ qua quyền vì request ban đầu đã từng đi qua giao diện.

## 4. Nhận diện các lỗi thường gặp

### 4.1. Lỗi hạ tầng

PDP không kết nối được, DNS lỗi, TLS không xác minh, timeout, dịch vụ quá tải hoặc phiên bản request/response không tương thích. Với những lỗi này, PEP phải từ chối/tạm hoãn thao tác và ghi lại loại lỗi. Có thể retry **có giới hạn** khi phù hợp, song retry thất bại không biến thành phép.

### 4.2. Thiếu hoặc sai thuộc tính

Người dùng chưa có tenant đã xác minh, dịch vụ không tải được vai trò, resource thiếu phân loại bảo mật, dữ liệu từ nhiều nguồn mâu thuẫn. Không tự điền `admin`, `all` hay nhóm mặc định có quyền. Với thuộc tính quan trọng để ra quyết định, thiếu dữ liệu cần dẫn tới trạng thái không đủ điều kiện cho phép.

### 4.3. Cache lỗi thời và thay đổi quyền

Cache còn giữ kết quả `Permit` sau khi quản trị viên thu hồi quyền; tài nguyên chuyển sang trạng thái nhạy cảm hơn; hoặc chính sách thay đổi nhưng PEP vẫn sử dụng policy cũ. Cần thiết kế vòng đời cache, khóa cache theo ngữ cảnh, cơ chế vô hiệu hóa, phiên bản chính sách và hành vi khi không thể kiểm tra độ mới của quyền.

### 4.4. Lỗi lập trình hoặc cấu hình

Một lỗi nguy hiểm thường gặp là `catch { return true; }` hoặc kiểm tra một object kết quả bằng `if (decision)` dù object đó là `{ kind: "deny" }` (object vẫn truthy). Route mới có thể thiếu middleware, hoặc chính sách không khớp tên action khiến bộ xử lý chọn fallback rộng.

Giải pháp: kiểu kết quả tường minh, nhánh mặc định từ chối, kiểm thử lỗi ép buộc và kiểm tra cấu hình policy trước khi phát hành.

## 5. Quy trình xử lý lỗi authorization

1. **Xác thực danh tính.** Không có phiên hợp lệ thì dừng, không “đoán” danh tính dựa vào request.
2. **Ràng buộc ngữ cảnh.** Xác định subject, action, resource, tenant và thuộc tính cần thiết từ nguồn đã kiểm chứng.
3. **Đánh giá chính sách.** Gọi PDP với hợp đồng kết quả và thời gian chờ rõ ràng; xử lý riêng lỗi phụ thuộc.
4. **Chỉ chấp nhận Permit hợp lệ.** Với `Deny` và `NotApplicable`: từ chối. Với `Indeterminate`, giá trị lạ và ngoại lệ: không thực thi, ghi nhận lỗi.
5. **Thực thi trong phạm vi cho phép.** Lớp truy vấn dữ liệu vẫn giới hạn tenant/tài nguyên; tác vụ bất đồng bộ phải bảo vệ phạm vi này.
6. **Ghi sự kiện và phản hồi.** Thông báo đủ để người dùng xử lý, trong khi chi tiết điều tra ở log bảo vệ nội bộ.

### Mã giả TypeScript: đọc tài liệu trong một tenant

```ts
type AuthzDecision =
  | { kind: "permit"; policyVersion: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "not_applicable" }
  | { kind: "indeterminate"; errorCode: string };

// Mã giả: các hàm phụ trợ cần triển khai và kiểm thử riêng.
async function readDocument(request: Request, documentId: string) {
  const principal = await requireVerifiedSession(request);
  if (!principal) {
    return response(401, { code: "AUTHENTICATION_REQUIRED" });
  }

  const metadata = await documents.findMetadataWithinTenant(
    documentId, principal.tenantId
  );
  if (!metadata) {
    return response(404, { code: "NOT_FOUND" });
  }

  let decision: AuthzDecision;
  try {
    decision = await policy.evaluateWithTimeout({
      subjectId: principal.id,
      tenantId: principal.tenantId,
      action: "document.read",
      resourceId: metadata.id,
      classification: metadata.classification
    });
  } catch (error) {
    await auditAuthzUnavailable(request.id, "document.read");
    return response(503, { code: "AUTHORIZATION_UNAVAILABLE" });
  }

  switch (decision?.kind) {
    case "permit":
      // Tiếp tục giới hạn dữ liệu theo tenant và tài nguyên.
      return response(200, await documents.readScoped(
        principal.tenantId, metadata.id
      ));
    case "deny":
    case "not_applicable":
      return response(404, { code: "NOT_FOUND" });
    case "indeterminate":
    default:
      await auditAuthzUnavailable(request.id, "document.read");
      return response(503, { code: "AUTHORIZATION_UNAVAILABLE" });
  }
}
```

Trong ví dụ, `404` được dùng để hạn chế lộ sự tồn tại của tài liệu không được cấp quyền. Một ứng dụng khác có thể dùng `403` tùy chính sách. Mã giả minh họa **quyết định authorization**, chưa mô tả toàn bộ xử lý lỗi cơ sở dữ liệu, ghi log, giao dịch hay cơ chế cache; trong triển khai thật, các phụ thuộc này cần được xử lý nhất quán và không để lộ dữ liệu.

### Hai phản ví dụ cần tránh

```ts
// SAI: fail open khi dịch vụ chính sách lỗi.
async function canApprove(userId: string, expenseId: string) {
  try {
    return await policy.canApprove(userId, expenseId);
  } catch {
    return true;
  }
}
```

```ts
// SAI: { kind: "deny" } vẫn là object truthy.
const decision = await policy.evaluate(context);
if (decision) {
  await approveExpense(expenseId);
}
```

Phương án an toàn yêu cầu kiểm tra **đúng kiểu `Permit` và phạm vi của nó**. Không suy luận quyền từ việc “có response” hoặc “không có ngoại lệ”.

## 6. Phản hồi cho người dùng và mã trạng thái HTTP

Điểm chung là **không được thực hiện thao tác khi quyền chưa được xác minh**, nhưng nên phân biệt cách diễn đạt để hỗ trợ người dùng hợp lệ và bộ phận vận hành.

| Tình huống | Mã HTTP thường gặp | Cách phản hồi |
| --- | --- | --- |
| Chưa có danh tính xác thực hợp lệ | `401 Unauthorized` | Yêu cầu đăng nhập/xác thực lại; cung cấp challenge nếu giao thức yêu cầu |
| Người dùng xác thực nhưng không được cấp quyền | `403 Forbidden` | Từ chối, hướng dẫn xin quyền nếu phù hợp |
| Cần che giấu sự tồn tại của tài nguyên | `404 Not Found` | Không cung cấp thông tin nhạy cảm về tài nguyên bị từ chối |
| Dịch vụ kiểm tra quyền không khả dụng | `503 Service Unavailable` hoặc mã lỗi máy chủ phù hợp | Không thực thi; thông báo lỗi tạm thời, có đường thử lại an toàn |
| Policy trả `Deny` hợp lệ | `403` hoặc `404` theo hợp đồng API | Phân biệt với sự cố kỹ thuật trong log và metric |

Không phải mọi hệ thống đều dùng HTTP. Với gRPC, GraphQL, hàng đợi hoặc batch job, cần định nghĩa trạng thái lỗi tương ứng nhưng **không thay đổi điều kiện cấp quyền**.

Ví dụ thông báo tới người dùng khi phụ thuộc không sẵn sàng:

> Chưa thể xác minh quyền truy cập lúc này. Vui lòng thử lại sau. Nếu lỗi tiếp diễn, hãy liên hệ bộ phận hỗ trợ kèm mã yêu cầu.

Không trả stack trace, địa chỉ nội bộ của PDP, biểu thức chính sách, token hoặc thông tin phân quyền của người khác. Đồng thời, không nhất thiết phải chuyển mọi lỗi chính sách thành `403`: nếu làm vậy, đội vận hành khó phát hiện PDP hỏng và người dùng hợp lệ có thể tưởng tài khoản bị thu hồi quyền. Với dữ liệu cần che giấu sự tồn tại, cần thiết kế phản hồi và đường lỗi nhất quán để hạn chế suy đoán thông qua trạng thái, thời gian hay nội dung phản hồi.

## 7. Cache quyền và các lựa chọn dự phòng

Khi dịch vụ kiểm tra quyền lỗi, ý tưởng “dùng quyết định `Permit` gần nhất” có thể tăng độ sẵn sàng, nhưng chứa rủi ro: quyền vừa bị thu hồi, người dùng đổi nhóm, tài nguyên thay đổi chủ sở hữu hoặc policy mới đã có hiệu lực.

| Cơ chế | Rủi ro | Điều kiện thiết kế cần xem xét |
| --- | --- | --- |
| Cache quyết định `Permit` | Dùng lại quyền sai subject/action/tenant hoặc sau thu hồi | Khóa cache theo ngữ cảnh đầy đủ, TTL giới hạn, invalidation và tính đến phiên bản policy |
| Cache vai trò/nhóm của người dùng | Vai trò đã thay đổi nhưng thuộc tính chưa được làm mới | Nguồn thuộc tính tin cậy, chính sách cập nhật, giới hạn độ cũ được chấp nhận |
| Cache policy tại PEP | Cấu hình chưa nhận chính sách mới | Kiểm tra chữ ký/nguồn phát hành nếu phù hợp, version, giới hạn vòng đời |
| Cache `Deny` | Người vừa được cấp quyền vẫn bị chặn | Hạn dùng rõ và cơ chế làm mới để tránh gián đoạn kéo dài |

**Không có bảo đảm rằng `Permit` đã hợp lệ trong quá khứ vẫn hợp lệ hiện tại.** Đặc biệt với quyền quản trị, dữ liệu nhạy cảm, tài chính, xóa dữ liệu hoặc hành động khó đảo ngược, không dùng quyết định đã hết điều kiện hiệu lực làm phương án dự phòng ngầm định.

Nếu nghiệp vụ cần vận hành khi mất kết nối, phải thiết kế **chính sách offline tường minh**, với phạm vi hành động giới hạn, thời hạn rõ ràng, cách bảo vệ và kiểm chứng nguồn quyết định, cơ chế đồng bộ/thu hồi, đánh giá rủi ro và tiêu chí chấp nhận. Đó là một quyết định kiến trúc độc lập, không phải `catch { return true; }`.

Những cách cải thiện độ sẵn sàng **không mở rộng quyền** gồm: triển khai PDP dự phòng, phân phối policy được kiểm chứng, tối ưu đường phụ thuộc, timeout rõ ràng, circuit breaker và vận hành có cảnh báo. Circuit breaker giúp ngăn quá tải dây chuyền nhưng **không tự cấp quyền khi mạch đang mở**.

### Phân biệt hành động có kiểm tra quyền với dữ liệu công khai

Một trang có dữ liệu thật sự công khai theo chính sách đã được phê duyệt có thể có đường phục vụ riêng, không cần PDP kiểm tra từng người dùng. Trái lại, thao tác “xem tài liệu nội bộ” không tự trở thành công khai chỉ vì PDP lỗi. Thiết kế cần phân loại tài sản và ranh giới tin cậy **trước khi** quyết định khả năng hoạt động trong tình huống mất phụ thuộc.

## 8. TOCTOU và quyền trong công việc bất đồng bộ

**TOCTOU (time of check to time of use)** là khoảng cách giữa thời điểm kiểm tra quyền và thời điểm thực sự dùng quyền. Một quyết định hợp lệ ở đầu request có thể trở nên không phù hợp khi tài nguyên đổi chủ, số tiền thay đổi hoặc quyền người dùng bị thu hồi ngay trước khi ghi dữ liệu.

Ví dụ công việc xuất báo cáo:

1. Người dùng có quyền tạo job xuất vào thời điểm T1.
2. Hệ thống xếp job vào hàng đợi, worker sẽ chạy sau đó.
3. Tại T2, quản trị viên thu hồi quyền hoặc báo cáo được chuyển sang mức nhạy cảm cao.
4. Tại T3, worker lấy job và dùng tài khoản dịch vụ có quyền rộng để đọc báo cáo.

Nếu worker chỉ tin `jobId` rồi xuất dữ liệu, hàng đợi có thể trở thành **đường vòng qua PEP**.

Các quyết định thiết kế cần có:

- Gắn job với chủ thể, hành động, tenant, tài nguyên và phạm vi đã được xác minh ở máy chủ; không lấy quyền từ dữ liệu client tùy ý.
- Quy định rõ quyền cần được **kiểm tra lại tại thời điểm thực thi** hay được chốt thành một ủy quyền ngắn hạn có ràng buộc; xét kịch bản thu hồi quyền.
- Hạn chế quyền tài khoản dịch vụ của worker theo đặc quyền tối thiểu và bảo vệ đường truy cập kho dữ liệu.
- Nếu không xác minh được điều kiện tại thời điểm cần kiểm tra, chuyển job sang trạng thái lỗi/chờ xử lý; không tạo hoặc phát hành dữ liệu nhạy cảm.
- Kiểm tra quyền truy cập **tệp kết quả**; quyền tạo job không tự động cấp quyền tải URL vô thời hạn.

Với giao dịch cập nhật trạng thái, cần thiết kế bước kiểm tra và ghi dữ liệu đủ gần nhau, có điều kiện truy vấn/giao dịch tương ứng và kiểm soát trạng thái phiên bản tài nguyên để tránh ghi dựa trên quyền hoặc dữ liệu đã đổi. Việc kiểm tra ở đầu request **không tự động** chứng minh an toàn ở điểm commit.

## 9. Ghi log, giám sát và phục hồi

Fail secure có thể làm từ chối cả người dùng hợp lệ khi PDP bị hỏng, vì vậy hệ thống cần đủ thông tin để **nhận ra sự cố và phục hồi mà không hạ quyền**.

| Dữ liệu quan sát | Mục đích | Lưu ý |
| --- | --- | --- |
| Mã request, dịch vụ, hành động, tên endpoint | Ghép request với sự cố | Không log nguyên token hoặc dữ liệu nhạy cảm |
| Loại `Permit/Deny/Indeterminate` | Phân biệt từ chối hợp lệ với lỗi quyết định | Không lộ lý do policy nội bộ cho người gọi |
| Mã lỗi nội bộ, timeout, độ trễ PDP/PIP | Phát hiện phụ thuộc quá tải hoặc không khả dụng | Chuẩn hóa mã lỗi, giới hạn truy cập log |
| Phiên bản policy và thời điểm thay đổi | Xác định lỗi sau đợt triển khai | Không lưu bí mật chính sách không cần thiết |
| Số job bị dừng, số thao tác không thực hiện | Xác nhận fail secure và đo ảnh hưởng | Kiểm tra trạng thái dữ liệu, không chỉ HTTP status |

Ví dụ, cảnh báo khi tỷ lệ `Indeterminate` hoặc timeout tăng cao, đồng thời kiểm tra có bản phát hành policy mới hay không. Một đợt tăng `Deny` có thể là truy cập bất thường hoặc một rule thay đổi; không vì áp lực khôi phục dịch vụ mà tự sửa thành chính sách rộng hơn.

Lỗi ghi log không phải lý do để cấp quyền. Nếu yêu cầu nghiệp vụ buộc mỗi giao dịch nhạy cảm phải có bằng chứng kiểm toán, cần xác định trước có chặn giao dịch khi không lưu được audit hay dùng cơ chế ghi bền vững phù hợp. Đừng đặt logic `allow` trong nhánh xử lý lỗi audit.

## 10. Bộ kiểm thử cho các nhánh lỗi authorization

Chỉ thử người có quyền và người không có quyền là chưa đủ. Cần **fault injection** để làm hỏng PDP/PIP hoặc dữ liệu chính sách có chủ đích, rồi kiểm tra cả response và **tác dụng phụ trên dữ liệu**.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
| --- | --- | --- |
| PDP trả `Permit` đúng phạm vi | Thực hiện thao tác được cấp | Dữ liệu/tài nguyên/tenant đúng |
| PDP trả `Deny` | Từ chối | Không có thay đổi hoặc lộ dữ liệu |
| Không có policy áp dụng | Mặc định từ chối | Không có nhánh fallback cho phép |
| PDP timeout, mất kết nối, trả 5xx | Không thực hiện; phản hồi lỗi xử lý được | Dữ liệu giữ nguyên, ghi nhận sự cố |
| PDP trả `null`, trạng thái không nhận diện hoặc JSON sai | Không thực hiện | Nhánh mặc định an toàn |
| Thiếu role, tenant hoặc classification | Không tự điền quyền rộng | Test trường thiếu và mâu thuẫn |
| Quyền được thu hồi nhưng cache có `Permit` cũ | Tuân thủ hợp đồng thu hồi/cache | Test invalidation, TTL, phiên bản policy |
| Client sửa `role=admin` hoặc `tenantId` | Không mở quyền | Test giả mạo request |
| Gọi API qua route/SDK khác | Vẫn kiểm tra quyền | Không có đường vòng bỏ PEP |
| Job chạy sau khi quyền đổi | Tuân thủ chính sách tại thời điểm thực thi | Không phát tệp trái quyền |
| Ghi audit thất bại | Hành vi đúng chính sách đã định | Không tự mở quyền, có cảnh báo |

### Ví dụ kiểm thử thao tác có tác dụng phụ

```ts
// Mã giả kiểm thử; API thực tế có thể trả mã khác theo hợp đồng.
test("không duyệt phiếu chi khi PDP timeout", async () => {
  policy.stubTimeout();
  const before = await repository.get(expenseId);

  const result = await api.approveExpense(manager, expenseId);

  expect(result.status).toBe(503);
  expect(await repository.get(expenseId)).toEqual(before);
  expect(audit.count("authz_unavailable")).toBeGreaterThan(0);
});

test("không cho phép khi policy trả trạng thái lạ", async () => {
  policy.stubRawDecision({ kind: "unexpected" });

  const result = await api.readDocument(user, documentId);

  expect(result.status).not.toBe(200);
  expect(result.body).not.toContain(sensitiveContent);
});
```

Đối với thao tác thanh toán, xóa bản ghi hay xuất báo cáo, cần kiểm tra không có **side effect** xảy ra trước khi lỗi được trả về: không có lệnh chuyển tiền, bản ghi bị xóa, tệp nhạy cảm được xuất hoặc thông báo chứa dữ liệu đã gửi. Chỉ nhìn mã HTTP là chưa đủ.

## 11. Checklist review kiến trúc trước triển khai

1. Authorization được kiểm tra tại **điểm thực thi đáng tin** nào? Có route, worker hoặc lệnh nội bộ bỏ qua không?
2. Quyết định `Permit` ràng buộc đúng chủ thể, hành động, tài nguyên, tenant, thời điểm và mức xác thực chưa?
3. Chính sách hoặc thuộc tính bị thiếu, PDP không sẵn sàng hoặc trả trạng thái lạ sẽ đi theo nhánh nào?
4. Cache kết quả quyền có vòng đời và cách xử lý thu hồi quyền tương xứng với mức rủi ro không?
5. Điều gì xảy ra khi quyền thay đổi giữa kiểm tra và commit hoặc khi job được thực thi sau nhiều phút?
6. Lỗi nào cần trả `401/403/404/503` hoặc mã tương đương? Có vô tình tiết lộ sự tồn tại của tài nguyên không?
7. Log, metric và alert có phân biệt từ chối hợp lệ với lỗi hạ tầng? Có vô tình ghi token hoặc thông tin nhạy cảm không?
8. Đã test timeout, dữ liệu thiếu, kết quả lạ, cache cũ, request giả mạo và tác dụng phụ chưa?

Nếu chưa thể trả lời, thiết kế cần được bổ sung bằng quyết định cụ thể trước khi coi tính năng đáp ứng yêu cầu fail secure.

## 12. Bài tập thực hành: phê duyệt phiếu chi

**Bối cảnh:** Ứng dụng quản lý chi phí có API `POST /expenses/{id}/approve`. Dịch vụ quyền kiểm tra vai trò, phòng ban và hạn mức phê duyệt. Trong lúc PDP bị lỗi, một kỹ sư đề xuất `catch { return { kind: "permit" }; }` để người dùng không bị gián đoạn.

**Yêu cầu:**

1. Giải thích vì sao nhánh fallback đó nguy hiểm và nêu ít nhất hai trường hợp vượt quyền có thể xảy ra.
2. Viết ba **security requirements có thể kiểm thử**, gồm điều kiện được duyệt, điều kiện bị từ chối và trường hợp không xác minh được quyền.
3. Đề xuất mô hình `Permit/Deny/Indeterminate` cùng hành vi API với từng kết quả.
4. Chỉ ra hai ranh giới tin cậy và dữ liệu phải lấy từ nguồn được kiểm chứng; phân biệt chúng với giá trị do client gửi.
5. Nêu các kiểm thử timeout, policy thiếu, cache quyền cũ, thao tác duyệt lặp và phê duyệt chạy qua hàng đợi.
6. Đề xuất một biện pháp cải thiện tính sẵn sàng của PDP mà vẫn giữ bất biến không tự cấp quyền khi lỗi.

**Gợi ý đánh giá:** Chỉ phê duyệt khi có quyết định hợp lệ cho **đúng người, phiếu chi, phòng ban, hạn mức và trạng thái hiện hành**. `Deny` phải bị từ chối; `Indeterminate` không thay đổi phiếu và được ghi nhận như sự cố. Quyền không được suy từ trường `role` do client tự khai. Cần chặn duyệt trùng, xét lại quyền tại thời điểm commit và chứng minh phiếu vẫn ở trạng thái ban đầu khi PDP không trả được phép.

## Ghi nhớ

**Fail secure trong xử lý lỗi authorization** nghĩa là **không có quyết định cho phép hợp lệ thì không thực hiện thao tác được bảo vệ**. Từ chối do thiếu quyền và lỗi không thể kiểm tra quyền cần được phân biệt để vận hành, nhưng **cả hai đều không tạo thêm quyền truy cập**. Thiết kế tốt đặt kiểm soát tại ranh giới tin cậy, giới hạn quyền theo phạm vi, xử lý cache và công việc bất đồng bộ, cung cấp thông báo phù hợp và kiểm thử cả những nhánh mà phụ thuộc bị hỏng.
