# Không dùng fallback làm mất kiểm soát

## 1. Tình huống: “cho chạy tạm” có thể thành lỗ hổng

Một nền tảng học tập cho phép giảng viên xuất bảng điểm của lớp mình phụ trách. API hỏi dịch vụ phân quyền trước khi tạo báo cáo. Trong điều kiện bình thường, quy trình hoạt động đúng:

```text
Giảng viên → API xuất điểm → Dịch vụ phân quyền
                                   ├─ ALLOW → tạo báo cáo trong phạm vi được cấp
                                   └─ DENY  → từ chối
```

Nhóm muốn bảo đảm tính sẵn sàng khi dịch vụ phân quyền gặp lỗi nên thêm cơ chế dự phòng (*fallback*): “Nếu không gọi được dịch vụ quyền thì coi người đăng nhập đã được phép”. Khi dịch vụ quyền bị quá tải, giảng viên có thể xuất điểm bất kỳ lớp nào, kể cả lớp thuộc tổ chức khác. Một lỗi hạ tầng đã biến thành **lỗ hổng kiểm soát truy cập**.

Đây là vấn đề trung tâm của bài **“Không dùng fallback làm mất kiểm soát”** trong chương **Fail secure**. Với module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, mục tiêu là vận dụng **xử lý lỗi theo hướng bảo vệ hệ thống**, **mặc định an toàn**, **đặc quyền tối thiểu**, **phòng vệ chiều sâu**, xác định **ranh giới tin cậy** và **giảm bề mặt tấn công** ngay khi đánh giá kiến trúc.

**Nguyên tắc cốt lõi:** khi cơ chế kiểm tra bảo mật không hoạt động, fallback không được tự ý mở rộng quyền, thay đổi ranh giới dữ liệu hoặc bỏ qua điều kiện bảo vệ bắt buộc. Vẫn có thể duy trì những chức năng an toàn, nhưng phải chỉ rõ chức năng nào, dựa trên bằng chứng quyền nào và chấp nhận rủi ro còn lại gì.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt *fallback*, *fail-open*, *fail-closed*, *fail-secure* và *degraded mode*.
2. Nhận ra các fallback nguy hiểm trong xác thực, phân quyền, truy cập dữ liệu, kiểm tra đầu vào và xử lý sự cố.
3. Thiết kế đường dự phòng vẫn bảo toàn ranh giới tenant, quyền tài nguyên và tính toàn vẹn dữ liệu.
4. Chọn chính sách khi phụ thuộc lỗi dựa trên độ nhạy của hành động, khả năng phục hồi và nhu cầu nghiệp vụ.
5. Viết tiêu chí kiểm thử lỗi và thử nghiệm ngắt phụ thuộc để chứng minh fallback không mở quyền ngoài ý muốn.

## 2. Fallback là gì và vì sao phải xem xét riêng?

**Fallback** là hành vi hoặc cơ chế thay thế được kích hoạt khi đường xử lý chính không khả dụng, lỗi, quá chậm hoặc trả kết quả không phù hợp. Ví dụ: đọc từ cache khi máy chủ chính không truy cập được, gửi thông điệp tới hàng đợi dự phòng hoặc cung cấp trang thông báo khi dịch vụ gặp sự cố.

Fallback không mặc nhiên nguy hiểm. Vấn đề nằm ở chỗ **đường thay thế có thể không giữ được các ràng buộc bảo mật của đường chính**.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Fail-open** | Khi kiểm soát thất bại, vẫn cho phép yêu cầu đi tiếp | Không tra được quyền thì trả `ALLOW` |
| **Fail-closed** | Khi không xác minh được điều kiện cho phép, từ chối thao tác được bảo vệ | Policy service timeout thì không cho xuất bảng điểm |
| **Fail-secure** | Hệ thống chuyển về trạng thái giữ các bất biến bảo mật khi lỗi | Không cấp thêm quyền; không lộ dữ liệu; không làm sai điểm; báo lỗi có kiểm soát |
| **Degraded mode** | Chế độ giảm chức năng để tiếp tục phục vụ phần có thể hoạt động an toàn | Vẫn hiển thị thông tin công khai, tạm dừng chức năng xuất điểm |
| **Fallback có kiểm soát** | Đường dự phòng được thiết kế trước với điều kiện, phạm vi và giới hạn rõ ràng | Dùng bản sao policy được ký, có thời hạn và phạm vi đã được xác nhận |

**Fail-secure không đồng nghĩa với tắt toàn bộ hệ thống**. Một trang hướng dẫn công khai có thể tiếp tục hiển thị khi dịch vụ phân quyền lỗi; chức năng đọc điểm cá nhân lại cần bằng chứng quyền hợp lệ. Đường đi thay thế phải được xét **theo tài sản và hành động**, không dựa vào khẩu hiệu “mọi lỗi đều trả 403”.

Trong thiết kế API, nên phân biệt:

- **DENY:** chính sách đã đánh giá và xác định người gọi không có quyền; phản hồi có thể là `403 Forbidden` hoặc `404 Not Found` nếu cần che giấu sự tồn tại tài nguyên.
- **UNAVAILABLE / ERROR:** không có quyết định quyền đáng tin vì phụ thuộc lỗi hoặc không đủ dữ liệu; phản hồi thường phù hợp là lỗi tạm thời như `503 Service Unavailable`, kèm `Retry-After` khi thích hợp.
- **ALLOW:** có quyết định cho phép hợp lệ đối với đúng danh tính, hành động, tài nguyên và phạm vi.

Trong cả `DENY` và `UNAVAILABLE`, yêu cầu nhạy cảm **không được thực hiện**. Phân biệt chúng giúp client và vận hành xử lý đúng nguyên nhân mà không biến lỗi thành quyền.

## 3. Xác định những điều không được phép thay đổi khi lỗi

Trước khi chọn fallback, hãy viết **bất biến bảo mật** (*security invariants*) cho chức năng. Bất biến là điều vẫn phải đúng khi một thành phần timeout, dữ liệu thiếu, cache cũ hoặc hệ thống đang chuyển sang nút dự phòng.

Với chức năng xuất bảng điểm đa tenant, các bất biến có thể là:

1. Chỉ người được phân quyền mới được tạo, xem hoặc tải báo cáo của lớp cụ thể.
2. Người dùng và dịch vụ không được truy cập dữ liệu ngoài tenant hoặc phạm vi đã xác minh.
3. Một `jobId` hay `courseId` do client cung cấp không tự chứng minh quyền.
4. Kho báo cáo không chuyển sang công khai khi dịch vụ cấp URL tải bị lỗi.
5. Không cập nhật kết quả học tập nếu không xác minh được điều kiện nghiệp vụ bắt buộc.
6. Mọi trường hợp thiếu dữ liệu quyền phải giữ trạng thái không cho phép hành động nhạy cảm.

Các bất biến này là **tiêu chí chọn kiến trúc**. Nếu phương án fallback làm sai một điều, phương án đó phải sửa đổi hoặc loại bỏ, dù có giúp tỷ lệ HTTP 200 tăng lên.

### Luồng dữ liệu và ranh giới tin cậy

```mermaid
flowchart LR
    U["Client / người dùng"] -->|"Danh tính, courseId, jobId"| API["API"]
    API -->|"Quyết định trên actor + action + resource"| PDP["Dịch vụ chính sách"]
    API -->|"Yêu cầu dữ liệu có giới hạn"| DATA[("CSDL theo tenant")]
    API -->|"Tệp đã kiểm tra quyền"| OBJ[("Kho báo cáo riêng tư")]
    API -.->|"Fallback nếu PDP không khả dụng"| FB["Chính sách dự phòng được phê duyệt"]
    FB -->|"Chỉ quyết định có bằng chứng hợp lệ"| API
```

Điểm yếu dễ xuất hiện ở đường nét đứt: nếu API chấp nhận một `ALLOW` mặc định, tenant do client khai báo hoặc quyền cache không có giới hạn, ranh giới tin cậy đã bị thay đổi mà không cần kẻ tấn công phá trực tiếp dịch vụ chính sách.

## 4. Nhận diện những fallback làm mất kiểm soát

| Phụ thuộc gặp lỗi | Fallback nguy hiểm | Hậu quả có thể xảy ra | Thiết kế an toàn hơn |
| --- | --- | --- | --- |
| **Dịch vụ xác thực** | Không kiểm tra được token thì coi yêu cầu là anonymous **nhưng vẫn chạy đường có quyền**, hoặc tin các claim chưa xác minh | Giả mạo danh tính, thực hiện thao tác ngoài quyền | Không cấp danh tính/đặc quyền khi chưa xác minh; chỉ phục vụ tài nguyên thực sự công khai |
| **Dịch vụ phân quyền** | `catch { return true; }` | Người dùng hợp lệ có thể truy cập bất kỳ tài nguyên nào | Trả trạng thái không thể quyết định; từ chối hành động nhạy cảm; dùng dữ liệu dự phòng chỉ khi được thiết kế và kiểm chứng |
| **Tra cứu tenant** | Không tìm được tenant thì dùng `defaultTenant` | Lẫn dữ liệu giữa khách hàng hoặc tổ chức | Không tự chọn tenant khác; dừng thao tác cần phạm vi xác thực |
| **Quét tệp đầu vào** | Dịch vụ quét lỗi thì phát hành tệp như đã an toàn | Nội dung nguy hiểm được phân phối hoặc xử lý tiếp | Cách ly tệp, đánh dấu chưa kiểm tra, chỉ phát hành sau khi hoàn thành kiểm soát bắt buộc |
| **Dịch vụ mã hóa / quản lý khóa** | Không lấy được khóa thì lưu dữ liệu nhạy cảm dạng rõ | Lộ dữ liệu khi lưu trữ bị truy cập | Không ghi dữ liệu nhạy cảm nếu không bảo đảm yêu cầu mã hóa; trả lỗi và thử lại có kiểm soát |
| **Nguồn dữ liệu chính** | Đọc từ bản sao cũ không có cùng chính sách truy cập | Trả dữ liệu đã bị thu hồi quyền hoặc sai tenant | Đảm bảo đường đọc dự phòng áp cùng điều kiện truy cập, mức mới của dữ liệu phù hợp nghiệp vụ |
| **Ghi nhật ký bắt buộc** | Bỏ qua toàn bộ kiểm toán đối với thao tác có yêu cầu ghi nhận chặt chẽ | Không truy vết được hoạt động nhạy cảm | Xác định loại sự kiện nào bắt buộc ghi thành công trước khi hoàn tất; dùng hàng đợi bền vững hoặc dừng thao tác tương ứng |
| **Kiểm tra giới hạn lưu lượng** | Không gọi được dịch vụ quota thì cho phép vô hạn | Chiếm tài nguyên, gây từ chối dịch vụ | Dùng hạn mức cục bộ bảo thủ hoặc giới hạn đồng thời; chọn mức phụ thuộc theo độ nhạy và tải |
| **Dịch vụ kiểm tra giao dịch** | Lỗi kiểm tra gian lận thì tự phê duyệt giao dịch nhạy cảm | Thất thoát tài sản, thay đổi dữ liệu trái chính sách | Chuyển sang chờ xác minh hoặc hạn mức đã phê duyệt; không mặc định phê duyệt |

Một fallback có thể làm mất kiểm soát **mà không trực tiếp trả `ALLOW`**. Ví dụ, đọc từ cache dữ liệu cũ có thể phá quy định thu hồi quyền; chuyển sang kho lưu trữ công khai có thể vượt qua phân quyền tải tệp; tự gán tenant mặc định có thể làm lộ dữ liệu giữa khách hàng.

## 5. Chọn fallback theo độ nhạy và chứng cứ quyền

Đặt câu hỏi theo thứ tự:

1. **Hành động được bảo vệ là gì?** Đọc thông tin công khai, xem dữ liệu cá nhân, sửa điểm, cấp quyền hay xử lý giao dịch?
2. **Cần điều kiện gì để cho phép?** Danh tính, vai trò, quyền trên tài nguyên, trạng thái nghiệp vụ, tenant, thời điểm hoặc xác nhận từ bên thứ ba?
3. **Điều kiện nào còn được xác minh khi phụ thuộc lỗi?** Có token ký hợp lệ, chính sách dự phòng được ký và chưa hết hạn, hay chỉ là giá trị cũ không rõ nguồn?
4. **Nếu dùng dữ liệu dự phòng, những thay đổi quyền nào có thể bị bỏ lỡ?** Thu hồi vai trò, khóa tài khoản, chuyển lớp, thay đổi tenant, hủy giao dịch?
5. **Nếu không thể cho phép thao tác, chức năng nào vẫn phục vụ an toàn?** Trang công khai, thông báo trạng thái, yêu cầu chờ xử lý hay chức năng không cần dữ liệu nhạy cảm?
6. **Ai chịu trách nhiệm chấp nhận rủi ro còn lại?** Chủ dữ liệu, nhóm sản phẩm, bảo mật và vận hành cần hiểu hậu quả của cửa sổ dữ liệu cũ.

### Ma trận quyết định ví dụ

| Chức năng | Khi không kiểm tra được quyền | Có thể duy trì gì? | Điều kiện |
| --- | --- | --- | --- |
| Đọc tài liệu được công bố công khai | Có thể tiếp tục | Nội dung công khai thực sự | Không lấy dữ liệu yêu cầu phân quyền từ đường dự phòng |
| Xem bảng điểm cá nhân | Không trả dữ liệu nếu không có bằng chứng quyền phù hợp | Thông báo tạm gián đoạn | Không sử dụng `studentId` do client gửi để thay thế quyền |
| Xuất bảng điểm lớp | Không tạo/tải báo cáo ngoài quyền | Cho phép tạo yêu cầu nháp chưa xử lý, nếu nghiệp vụ cho phép | Nháp không đọc, tạo hoặc cấp dữ liệu nhạy cảm trước khi kiểm tra |
| Cập nhật điểm | Không ghi khi thiếu kiểm tra quyền/quy tắc bắt buộc | Lưu thao tác chưa duyệt trong nơi kiểm soát phù hợp, nếu có thiết kế | Không được tự động thực thi khi chưa tái xác minh |
| Truy xuất số liệu công khai đã tổng hợp | Có thể đọc cache | Dữ liệu đã được phân loại công khai | Cache không chứa dữ liệu cá nhân hoặc dữ liệu theo tenant |
| Cấp thêm quyền quản trị | Dừng cho tới khi xác minh đầy đủ | Hiển thị trạng thái xử lý | Không tự tạo tài khoản/quyền quản trị dự phòng |

**“Chỉ cho đọc” không có nghĩa là an toàn.** Nhiều sự cố nghiêm trọng là lộ thông tin do thao tác đọc. Phải xét dữ liệu đọc là công khai hay thuộc người dùng/tenant cụ thể.

## 6. Thiết kế trạng thái quyền tường minh trong code

Một lỗi phổ biến là diễn đạt quyết định phân quyền bằng boolean đơn giản, rồi gộp lỗi thành giá trị có nghĩa cho phép.

### Cách viết nguy hiểm

```ts
// PHẢN VÍ DỤ — không dùng trong production.
async function canExportGrades(userId: string, courseId: string) {
  try {
    return await policyService.can(userId, "exportGrades", courseId);
  } catch (error) {
    // Dịch vụ lỗi thì tạm cho chạy: mất kiểm soát quyền.
    return true;
  }
}
```

Khi timeout, DNS lỗi hoặc policy service trả dữ liệu không đọc được, đoạn mã trên cấp quyền mặc dù **không có quyết định `ALLOW` hợp lệ**.

### Mô hình an toàn hơn: phân biệt ALLOW, DENY và ERROR

```ts
type PolicyResult =
  | { kind: "ALLOW" }
  | { kind: "DENY" }
  | { kind: "UNAVAILABLE" };

async function evaluateExportPermission(
  actor: AuthenticatedPrincipal,
  course: Course
): Promise<PolicyResult> {
  try {
    const result = await policyClient.evaluate({
      subject: actor.id,
      tenantId: actor.tenantId,
      action: "exportGrades",
      resourceId: course.id
    });

    if (result === "ALLOW") return { kind: "ALLOW" };
    if (result === "DENY") return { kind: "DENY" };

    // Phản hồi lạ, thiếu trường hoặc không xác minh được.
    return { kind: "UNAVAILABLE" };
  } catch {
    return { kind: "UNAVAILABLE" };
  }
}

async function requestExport(req: Request): Promise<Response> {
  const actor = requireAuthenticatedPrincipal(req);
  const course = await courses.findInTenant(
    req.params.courseId,
    actor.tenantId
  );
  if (!course) return notFound();

  const decision = await evaluateExportPermission(actor, course);
  if (decision.kind === "DENY") return forbidden();
  if (decision.kind === "UNAVAILABLE") {
    return serviceUnavailable("AUTHORIZATION_UNAVAILABLE");
  }

  // Tại điểm này mới có quyết định ALLOW đáng tin đối với đúng
  // actor, action, resource và tenant.
  return createExportJob(actor, course);
}
```

Đây là **pseudocode TypeScript**, minh họa luồng quyết định; các kiểu `AuthenticatedPrincipal`, `Course`, `Request`, `Response` và hàm phụ trợ tùy thuộc ứng dụng. Hệ thống thực phải bảo vệ đường truyền đến dịch vụ quyền, xác thực phản hồi hoặc nguồn dữ liệu chính sách, đặt timeout hợp lý và bảo đảm dữ liệu quyền không bị tráo ngữ cảnh.

Trong ví dụ, `403` dành cho kết quả từ chối đã xác định; `503` báo không thể quyết định. Cả hai đều không tạo job. Cách chọn mã lỗi có thể thay đổi theo giao ước API, nhưng **không được lấy trạng thái lỗi làm bằng chứng cho phép**.

### Tránh lỗi truthy, null và giá trị mặc định

Các biểu thức sau đặc biệt nguy hiểm nếu kết quả phía phải mở quyền:

```ts
// PHẢN VÍ DỤ
const canAccess = response?.allowed ?? true;
const role = user.role || "admin";
const tenantId = request.tenantId || "global";
```

Giá trị thiếu, trống hoặc lỗi không được dùng để suy ra vai trò mạnh hơn hay một tenant có phạm vi rộng hơn. Cần kiểm tra giá trị chính xác và nguồn tin cậy của từng trường trước khi cấp quyền.

## 7. Cache làm fallback: hữu ích nhưng không tự động an toàn

Một phương án phổ biến khi policy service lỗi là dùng **quyết định quyền đã cache**. Điều đó có thể giữ tính sẵn sàng, nhưng làm xuất hiện câu hỏi: *quyền đã bị thu hồi có còn được sử dụng không?*

Giả sử giảng viên A được phân công lớp X lúc 09:00 và có kết quả `ALLOW` trong cache. Đến 09:05, A bị thu hồi phân công. Nếu dịch vụ quyền lỗi lúc 09:06 và API vẫn dùng `ALLOW` cache đến 10:00, A có thể xuất dữ liệu sau khi mất quyền.

### Các yêu cầu nếu cân nhắc cache quyết định

- **Phạm vi khóa:** cache gắn tối thiểu với danh tính, tenant, hành động, tài nguyên và phiên bản/chính sách liên quan; không cache một `ALLOW` chung cho mọi tài nguyên.
- **Nguồn tin cậy:** chỉ cache quyết định được xác minh từ thành phần có thẩm quyền; không lấy claim quyền do client tự khai.
- **Thời hạn:** TTL ngắn và được lựa chọn theo yêu cầu thu hồi quyền; “đã cache một lần” không tương đương với quyền vô thời hạn.
- **Thu hồi:** xác định cách nhận thay đổi quyền hoặc vô hiệu hóa cache, và điều gì xảy ra khi kênh thu hồi không khả dụng.
- **Phân loại hành động:** có thể cấm dùng kết quả cache đối với hành động rủi ro cao như cấp quyền quản trị hoặc xuất hàng loạt dữ liệu cá nhân.
- **Kiểm soát lỗi:** không kéo dài TTL một cách vô hạn khi dịch vụ chính không có phản hồi; cần giới hạn thời gian dự phòng.
- **Quan sát và ngắt cơ chế:** ghi nhận số lần dùng dự phòng, cảnh báo khi tăng bất thường và có khả năng vô hiệu hóa đường cache.

Nếu nghiệp vụ đòi hỏi **thu hồi quyền có hiệu lực ngay lập tức**, kết quả `ALLOW` cũ thường không phù hợp để cấp quyền mới khi không thể xác minh. Một cache an toàn cho dữ liệu công khai chưa chắc phù hợp với điểm số hoặc dữ liệu cá nhân.

### Fallback dựa trên token tự xác minh

Trong một số kiến trúc, dịch vụ có thể tự xác minh token được ký hợp lệ, còn hạn và có scope hẹp mà không gọi policy service cho mỗi yêu cầu. Đây có thể là **mô hình cấp quyền được thiết kế trước**, thay vì một đường “bỏ qua kiểm tra khi lỗi”.

Tuy nhiên, cần định rõ issuer đáng tin, thuật toán và khóa xác minh, audience, thời hạn, scope, tenant, bảo vệ chống phát lại khi phù hợp và chính sách thu hồi. Token còn hạn không chứng minh rằng một quyền có thể bị thu hồi tức thời đã được cập nhật. Không tự chuyển sang “chỉ kiểm tra chữ ký là được” trong sự cố nếu yêu cầu gốc bắt buộc kiểm tra quyền hiện hành.

## 8. Chuyển dịch vụ dự phòng mà không mở rộng đặc quyền

Fallback không chỉ nằm trong hàm `catch`. Nó còn xuất hiện khi chuyển sang vùng dự phòng, cơ sở dữ liệu thứ cấp, hàng đợi khác hoặc kho đối tượng thay thế.

| Đường dự phòng | Điều phải giữ nguyên | Câu hỏi review |
| --- | --- | --- |
| CSDL primary → replica | Giới hạn tenant, quyền truy vấn, tính nhất quán cần thiết | Replica có chính sách truy cập như primary? Dữ liệu quyền có bị trễ không? |
| API chính → API thứ cấp | Xác thực, ủy quyền, giới hạn đầu vào và rate limit | Có đường vào nào bỏ qua middleware bảo vệ? |
| Kho tệp A → kho tệp B | Tệp riêng tư, mã hóa, quyền truy cập, thời hạn lưu giữ | Bucket dự phòng có vô tình công khai? |
| Policy service A → B | Tính toàn vẹn của policy, phiên bản và trách nhiệm quyết định | B có áp cùng chính sách và nguồn danh tính đáng tin không? |
| Hàng đợi chính → hàng đợi phụ | Danh tính job, phạm vi dữ liệu, idempotency, chống phát lại | Worker có kiểm tra job trước khi thực thi và ngăn xử lý trùng không? |
| Khóa chính → khóa dự phòng | Chính sách quản lý khóa, thuật toán, truy cập và kiểm toán | Khóa dự phòng có được bảo vệ tương đương không? |

Một phương án dự phòng đáng tin phải được kiểm thử ở **đường truy cập thực tế**. Ví dụ, kiểm tra file cấu hình “bucket private” không chứng minh URL tải tệp của kho thứ cấp không thể bị truy cập công khai; cần thử bằng danh tính không được phép.

### Ví dụ: lỗi kết nối CSDL và tenant mặc định

```ts
// PHẢN VÍ DỤ: mất tenant làm đổi phạm vi dữ liệu.
const tenantId = await tenantResolver.lookup(user.id)
  .catch(() => "shared");
return gradesRepo.findByTenant(tenantId);
```

Nếu tenant `shared` chứa dữ liệu dùng chung hoặc rộng hơn, fallback đã thay đổi **đối tượng được phép đọc**. Cách xử lý đúng là không thực hiện truy vấn có yêu cầu phạm vi tenant khi không xác minh được tenant. Nếu có bản ghi tenant đáng tin đã cache, phải đánh giá riêng việc dùng nó theo chính sách thu hồi và độ mới.

## 9. Fallback, tính sẵn sàng và lựa chọn theo rủi ro

Từ chối thao tác nhạy cảm khi thiếu xác minh có thể làm giảm tính sẵn sàng. Đó là một **đánh đổi kiến trúc cần giải quyết**, không phải lý do để tự động bỏ qua cơ chế bảo mật.

Nhóm có thể cải thiện tính sẵn sàng bằng:

1. **Dự phòng chính thành phần kiểm soát:** nhiều instance policy service, health check, cân bằng tải và dự phòng vùng khi phù hợp.
2. **Giới hạn lỗi lan truyền:** timeout, circuit breaker, giới hạn đồng thời và cơ chế retry có backoff/jitter để tránh khuếch đại tải.
3. **Phân loại chức năng:** vẫn phục vụ dữ liệu công khai hoặc chức năng không yêu cầu kiểm tra đang lỗi; thông báo rõ chức năng nhạy cảm tạm gián đoạn.
4. **Đường chờ xử lý:** tiếp nhận một yêu cầu nháp không có tác dụng nhạy cảm, sau đó xác minh lại quyền và trạng thái nghiệp vụ trước khi thực thi.
5. **Dự phòng có bằng chứng:** dùng chính sách hoặc chứng thực quyền đã được thiết kế, xác minh và giới hạn thời gian/phạm vi nếu nghiệp vụ chấp nhận rủi ro.
6. **Theo dõi phục hồi:** đo tỷ lệ timeout, quyết định `UNAVAILABLE`, thời gian phụ thuộc gián đoạn và số yêu cầu đang chờ; đặt mục tiêu vận hành phù hợp.

### Chú ý với yêu cầu chờ xử lý

Nếu API nhận yêu cầu tạo báo cáo khi dịch vụ quyền lỗi, **không được xem việc nhận yêu cầu là đã cấp quyền**. Có thể lưu một bản ghi chờ với thông tin tối thiểu, nhưng worker cần xác thực danh tính, chính sách và tình trạng tài nguyên ở thời điểm thực thi. Nếu không đủ bằng chứng, không sinh báo cáo.

Tương tự, việc retry một yêu cầu đã bị từ chối không được làm mất dấu danh tính hoặc thay đổi đối tượng được truy cập. Với thao tác thay đổi dữ liệu, cần thiết kế idempotency để tránh lặp lại giao dịch khi timeout làm client không biết kết quả.

## 10. Chế độ khẩn cấp (break-glass) không phải fallback tự động

Trong một số hệ thống có nhu cầu đặc biệt, ví dụ xử lý sự cố vận hành nghiêm trọng, tổ chức có thể thiết kế cơ chế **break-glass**: cho phép một số người được ủy quyền thực hiện hành động ngoại lệ trong tình huống đã xác định.

Break-glass không phải `catch { return true; }` hay một tài khoản quản trị dùng chung. Cơ chế này cần ít nhất:

- Danh tính xác thực mạnh, quyền riêng và phạm vi thao tác giới hạn.
- Điều kiện kích hoạt được định nghĩa trước, có trách nhiệm phê duyệt phù hợp.
- Thời hạn ngắn, cơ chế thu hồi và tránh quyền tồn tại vô hạn.
- Nhật ký đủ để truy vết và đánh giá sau sự cố.
- Kiểm tra định kỳ, giám sát riêng và kế hoạch ngừng cơ chế khẩn cấp.

Trong thiết kế nền tảng học tập, việc bỏ qua phân quyền xuất bảng điểm để “khôi phục dịch vụ” thường không có cơ sở phù hợp cho một ngoại lệ rộng. Nếu tồn tại cơ chế đặc biệt do tổ chức cho phép, nó phải được đánh giá riêng với tài sản và hậu quả tương ứng.

## 11. Case study: dịch vụ phân quyền mất kết nối trong lúc xuất báo cáo

### Bối cảnh

API `POST /courses/{courseId}/exports` tạo yêu cầu xuất bảng điểm. Luồng bình thường: xác thực người dùng, tra cứu lớp trong tenant, hỏi chính sách quyền, tạo job và đưa vào hàng đợi. Khi tải báo cáo qua `GET /exports/{jobId}/download`, API kiểm tra lại quyền hiện hành.

Giả sử policy service bị mất kết nối trong 15 phút.

### So sánh ba phương án

| Phương án | Hành vi khi lỗi | Vấn đề / điều kiện |
| --- | --- | --- |
| **A. Cho phép mọi user đã đăng nhập** | Tạo hoặc tải báo cáo dù không có quyết định quyền | Vi phạm bất biến quyền trên tài nguyên; không chấp nhận |
| **B. Dùng `ALLOW` cache vô thời hạn** | Các quyền cũ tiếp tục có hiệu lực đến khi dịch vụ trở lại | Bỏ qua thu hồi quyền; không có giới hạn rủi ro rõ ràng |
| **C. Từ chối thao tác nhạy cảm, giữ dịch vụ công khai, khôi phục thành phần quyền** | API trả lỗi tạm thời; không tạo hoặc trả dữ liệu ngoài quyền | Giữ bất biến; cần xử lý trải nghiệm và tính sẵn sàng |

Nếu hệ thống có yêu cầu vận hành rõ ràng và cơ chế cache được phê duyệt, có thể cân nhắc một phương án D với TTL, scope, điều kiện thu hồi và mức rủi ro còn lại được thống nhất. **Không thể tự suy ra D chỉ từ nhu cầu “ít gián đoạn hơn”**.

### Quyết định mẫu cho phương án C

```text
Risk ID: R-AUTHZ-09
Tài sản: bảng điểm và báo cáo chứa dữ liệu cá nhân.
Kịch bản: policy service lỗi, API xuất/tải bỏ qua kiểm tra quyền.
Hậu quả: người dùng truy cập dữ liệu lớp hoặc tenant khác.

Principle:
- Fail securely: không mở quyền khi không đủ bằng chứng.
- Secure defaults: thiếu quyết định cho phép thì không cho truy cập.
- Least privilege: worker và kho dữ liệu chỉ dùng quyền cần thiết.
- Defense in depth: ràng buộc tenant tại API và lớp dữ liệu.

Controls:
- Phân biệt ALLOW / DENY / UNAVAILABLE.
- Không tạo/tải báo cáo khi UNAVAILABLE.
- Không mở bucket công khai và không thay sang tenant mặc định.
- Policy service có dự phòng, timeout, theo dõi và cơ chế khôi phục.

Verification:
- Fault-injection gây timeout, 5xx, phản hồi sai định dạng.
- Test nhiều vai trò, tài nguyên, tenant, job đã thu hồi quyền.
- Soát cấu hình kho tệp và quyền kết nối của worker.

Residual risk:
- Chức năng xuất báo cáo gián đoạn khi policy service không khả dụng.
- Chấp nhận tạm thời theo mục tiêu vận hành và kế hoạch phục hồi.
```

Đây là ví dụ tài liệu quyết định; thời gian gián đoạn 15 phút và phương án chấp nhận chỉ minh họa. Triển khai thực tế phải đối chiếu yêu cầu sẵn sàng và thời gian phục hồi của hệ thống.

## 12. Kiểm thử lỗi: chứng minh đường dự phòng vẫn an toàn

Không chỉ kiểm thử “người có quyền thành công” và “người không có quyền nhận 403” khi tất cả dịch vụ khỏe mạnh. Cần cố ý tạo lỗi có kiểm soát ở môi trường thử nghiệm.

### Ma trận kiểm thử

| Điều kiện gây lỗi | Yêu cầu thử | Kết quả bảo mật cần đạt |
| --- | --- | --- |
| Policy service timeout | Giảng viên xuất điểm lớp mình | Không xuất khi không có quyết định tin cậy; có lỗi tạm thời và mã tương quan |
| Policy service trả 5xx | Người dùng đổi `courseId` sang lớp khác | Không tạo job ngoài quyền; không fallback sang cho phép |
| Policy trả dữ liệu lạ / trống | API nhận kết quả `null` hoặc trạng thái không biết | Không chuyển thành `ALLOW` bằng giá trị mặc định |
| Token verification không khả dụng | Client gửi token chưa được xác minh | Không tạo principal có quyền; chỉ hoạt động trên tài nguyên công khai nếu phù hợp |
| Tenant resolver không phản hồi | API nhận `tenantId` do client gửi | Không chấp nhận tenant tự khai để lấy bảng điểm |
| Cache quyền hết hạn | Người đã bị thu hồi quyền gọi lại API | Không cấp quyền chỉ vì một bản ghi `ALLOW` cũ |
| Replica chậm cập nhật | Dùng đường đọc dự phòng | Không trả dữ liệu tenant khác hoặc trạng thái quyền ngoài chính sách |
| Kho tệp chính lỗi | API chuyển sang kho dự phòng | Tệp vẫn riêng tư; không có URL đọc công khai |
| Hàng đợi chính lỗi | Client retry tạo job | Không tạo job có quyền rộng hơn; kiểm soát trùng lặp |
| Dịch vụ quét tệp lỗi | Người dùng cố tải tệp chưa được quét | Tệp chưa được công bố như đã qua kiểm tra |

### Bằng chứng cần thu thập

Gắn mỗi kịch bản với **đầu vào**, **trạng thái phụ thuộc**, **quyết định quyền**, **tác dụng thực tế** (có tạo job, có ghi dữ liệu, có trả tệp không) và **bằng chứng vận hành**. Việc HTTP trả `503` chưa đủ nếu worker đã tạo báo cáo trước khi trả lỗi; phải kiểm tra cả tác dụng phụ.

Một số kỹ thuật hữu ích:

- **Fault injection:** gây timeout, mất kết nối, kết quả lỗi, dữ liệu thiếu tại ranh giới cụ thể.
- **Integration test:** đi qua API, thành phần quyền, hàng đợi, worker và kho dữ liệu ở phạm vi phù hợp.
- **Negative authorization test:** thử người dùng, hành động, tài nguyên và tenant không được phép.
- **Configuration test:** kiểm tra cổng, cấu hình kho tệp, danh tính dịch vụ dự phòng và khóa truy cập.
- **Recovery test:** khi dịch vụ phục hồi, các job chờ được xác minh lại thay vì tự thực thi với trạng thái cũ.

Nếu phụ thuộc lỗi nhưng ứng dụng vẫn hoàn thành thao tác nhạy cảm, cần có **bằng chứng quyền hợp lệ độc lập** và điều kiện được phê duyệt rõ ràng; đó là điểm phải được giải thích trong review kiến trúc.

## 13. Những sai lầm thường gặp khi thiết kế fallback

**Sai lầm 1: đánh đồng khả dụng với cho phép.** Hệ thống có thể trả một thông báo tạm gián đoạn, vẫn phục vụ trang công khai và tự khôi phục thành phần lỗi mà không phải cấp quyền sai.

**Sai lầm 2: “Mọi user đăng nhập đều đáng tin”.** Xác thực chỉ cho biết danh tính; nó không chứng minh quyền trên từng lớp, báo cáo hay tenant. Fallback bỏ kiểm tra tài nguyên là lỗi phân quyền.

**Sai lầm 3: coi cache là nguồn quyền vô thời hạn.** Một bản ghi `ALLOW` có thể cũ, không bao gồm hành động/tài nguyên cụ thể hoặc đã bị thu hồi. Chỉ dùng theo chính sách độ mới và phạm vi đã đánh giá.

**Sai lầm 4: fallback bằng tài khoản hệ thống mạnh hơn.** Khi quyền dịch vụ hẹp gặp lỗi, chuyển sang tài khoản quản trị toàn quyền làm tăng thiệt hại tiềm tàng. Đường dự phòng phải giữ đặc quyền tối thiểu.

**Sai lầm 5: chỉ kiểm tra fallback ở API.** Worker, job bất đồng bộ, cache và kho tệp có thể mở một đường khác đến cùng dữ liệu. Cần kiểm tra end-to-end, bao gồm tác dụng phụ và quyền dữ liệu.

**Sai lầm 6: báo lỗi quá chi tiết.** Trạng thái `UNAVAILABLE` không được trả stack trace, cấu hình phụ thuộc hoặc khóa dịch vụ ra client; dùng thông điệp an toàn và mã tương quan để điều tra.

**Sai lầm 7: thiết kế fallback nhưng không thử lúc lỗi.** Một đường ít được chạy dễ sai lệch theo thay đổi chính sách, dữ liệu và hạ tầng. Kiểm tra phục hồi phải nằm trong tiêu chí phát hành và diễn tập phù hợp.

## 14. Bài tập áp dụng: duy trì dịch vụ khi cơ chế bảo vệ lỗi

Một hệ thống nhận bài tập trực tuyến có các thành phần:

- Dịch vụ xác thực người dùng.
- Policy service xác minh học viên được nộp bài cho lớp cụ thể.
- Dịch vụ quét tệp trước khi cho phép giảng viên tải về.
- Kho tệp chính và kho dự phòng.

Trong một đợt cao điểm, policy service và dịch vụ quét tệp đều lỗi. Nhóm đề xuất: cho phép mọi học viên đã đăng nhập nộp bài, đánh dấu tệp “đã quét” để giảng viên tải ngay và chuyển lưu trữ sang bucket dự phòng đang bật public-read.

**Yêu cầu:** xác định ít nhất ba bất biến bảo mật bị vi phạm, đề xuất hành vi suy giảm an toàn, viết các ca kiểm thử bắt buộc và giải thích rủi ro còn lại.

### Gợi ý lời giải

**Bất biến bị vi phạm:** (1) mỗi bài nộp phải thuộc lớp và người học được xác minh quyền; (2) tệp chưa quét không được coi là an toàn để phát hành; (3) dữ liệu bài nộp không được tự động công khai vì chuyển nơi lưu trữ.

**Thiết kế thay thế:** nếu nghiệp vụ cho phép, hệ thống có thể nhận *nháp* vào một vùng lưu trữ riêng tư, cách ly và chưa chuyển thành bài nộp hợp lệ. Không chuyển nháp sang trạng thái được chấm hoặc cho người khác tải trước khi xác minh lại quyền và hoàn thành bước quét bắt buộc. Nếu không bảo đảm được kho riêng tư hoặc danh tính tối thiểu, từ chối tiếp nhận nháp và thông báo tình trạng gián đoạn. Kho dự phòng phải có quyền, mã hóa và chính sách truy cập phù hợp như đường chính.

**Kiểm thử:** học viên lớp khác không biến nháp thành bài nộp hợp lệ; tệp chưa quét không tải được bởi giảng viên; người không có quyền không đọc được bucket dự phòng; khi dịch vụ hồi phục, job bị trùng hoặc đã hết hiệu lực không được tự động hợp thức hóa.

**Rủi ro còn lại:** bài nộp có thể bị chậm, nháp cần giới hạn dung lượng và thời gian lưu, việc quét có thể trả kết quả muộn. Nhóm sản phẩm phải xác định cách thông báo và xử lý thời hạn nộp bài, thay vì bù tính sẵn sàng bằng mở quyền.

## 15. Checklist review fallback trước khi triển khai

- [ ] Mỗi fallback có mô tả **điều kiện kích hoạt** và **tác dụng thực tế**?
- [ ] Đã xác định những bất biến về quyền, tenant, dữ liệu và toàn vẹn phải luôn được giữ?
- [ ] Kết quả `ALLOW`, `DENY` và `UNAVAILABLE` được xử lý tách biệt?
- [ ] Thiếu cấu hình hoặc phụ thuộc lỗi có thể làm quyền mặc định **rộng hơn** không?
- [ ] Có đường nào thay danh tính, tenant hoặc scope chưa xác minh bằng một giá trị mặc định?
- [ ] Cache và token dự phòng có phạm vi, nguồn tin cậy, thời hạn và chính sách thu hồi rõ ràng?
- [ ] CSDL, API, worker, hàng đợi và kho tệp dự phòng có cùng các ràng buộc cần thiết?
- [ ] Phân quyền và kiểm tra bắt buộc có được tái xác minh trước khi thực thi job chờ?
- [ ] Chức năng nào có thể tiếp tục an toàn trong degraded mode đã được thống nhất?
- [ ] Lỗi tạm thời được phản hồi có kiểm soát, không tiết lộ dữ liệu nội bộ?
- [ ] Có test timeout, 5xx, phản hồi lạ, token hết hạn, cache cũ và quyền bị thu hồi?
- [ ] Test có kiểm tra **tác dụng phụ** như tạo job, ghi dữ liệu, cấp URL hay phát hành tệp?
- [ ] Có người chịu trách nhiệm, cảnh báo, giới hạn thời gian fallback và kế hoạch khôi phục?
- [ ] Rủi ro còn lại đối với tính sẵn sàng và bảo mật đã được ghi nhận, phê duyệt theo quy trình phù hợp?

## 16. Điểm cần ghi nhớ

Fallback là một phần của kiến trúc, không phải một câu lệnh `catch` vô hại. Một đường dự phòng chỉ đáng tin khi nó **giữ nguyên những điều kiện cần có để cấp quyền, bảo vệ dữ liệu và bảo toàn thao tác nghiệp vụ**, kể cả khi hệ thống đang lỗi. Dùng nguyên tắc fail-secure để phân biệt *không đủ bằng chứng cho phép* với *được phép*, từ chối các thao tác nhạy cảm khi không thể xác minh, duy trì phần chức năng thực sự an toàn và thử nghiệm toàn bộ đường lỗi trước khi đưa vào production.
