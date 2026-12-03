# Fail secure là gì?

Một hệ thống hoạt động đúng khi mọi dịch vụ, kết nối và dữ liệu đều hợp lệ chưa chắc đã được thiết kế an toàn. Trong thực tế, kiểm tra quyền có thể bị timeout, máy chủ quản lý khóa tạm ngừng, cơ sở dữ liệu mất kết nối, một bản ghi cấu hình bị thiếu hoặc yêu cầu bị ngắt giữa chừng. Câu hỏi thiết kế quan trọng là: **khi không thể hoàn tất một bước bảo vệ, hệ thống sẽ chuyển sang trạng thái nào và còn giữ được những điều kiện an toàn nào?**

**Fail secure** (thất bại theo hướng bảo vệ, đôi khi gọi là *fail securely*) là nguyên tắc thiết kế yêu cầu hệ thống **duy trì các ràng buộc bảo mật cần thiết ngay cả khi thành phần, kiểm soát hoặc quy trình gặp lỗi**. Nếu chưa xác minh được quyền thực hiện thao tác nhạy cảm, hệ thống không được tự động cấp quyền; nếu không giải mã an toàn được dữ liệu, hệ thống không được vô hiệu hóa kiểm tra tính xác thực; nếu lỗi xảy ra giữa thao tác ghi, hệ thống cần bảo vệ dữ liệu khỏi trạng thái sai lệch và cung cấp cách phục hồi đáng tin cậy.

Fail secure là một nguyên tắc nền tảng của **secure design**, liên quan trực tiếp đến **mặc định an toàn (secure defaults), đặc quyền tối thiểu (least privilege), phòng vệ chiều sâu (defense in depth), ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai**. Mục tiêu không phải làm cho hệ thống dừng ở mọi lỗi, mà là xác định **hành vi còn được phép khi trạng thái hệ thống không chắc chắn**.

## 1. Ý nghĩa cốt lõi của fail secure

Một thiết kế fail secure trả lời ba câu hỏi:

1. **Điều gì nhất thiết phải đúng?** Ví dụ: người dùng A không được xem dữ liệu B; chỉ giao dịch được ủy quyền mới làm thay đổi số dư; khóa mã hóa không bị tiết lộ.
2. **Lỗi nào có thể khiến điều kiện đó không còn được kiểm chứng?** Ví dụ: dịch vụ phân quyền ngừng phản hồi; kết nối tới kho khóa bị đứt; kiểm tra chữ ký trả về kết quả không xác định; giao dịch bị ngắt.
3. **Khi lỗi xuất hiện, hệ thống làm gì để không tự tạo ra vi phạm bảo mật?** Ví dụ: tạm dừng thao tác, trả lỗi có kiểm soát, giữ nguyên dữ liệu đã commit, thu hồi tệp tạm, kích hoạt chức năng đọc công khai không phụ thuộc vào kiểm tra vừa hỏng.

Điểm trọng tâm là **bảo toàn security invariant** — một điều kiện an toàn phải đúng trước, trong và sau thao tác. Chẳng hạn, với một ứng dụng SaaS nhiều tenant:

> Mọi yêu cầu đọc báo cáo nhạy cảm phải được xác thực, kiểm tra quyền theo tài nguyên và lọc đúng tenant tại phía máy chủ.

Nếu bước xác thực hoặc phân quyền không có kết quả tin cậy, hệ thống **không thể coi điều kiện này đã đạt**. Vì vậy, yêu cầu đọc báo cáo phải bị từ chối hoặc tạm hoãn. Giao diện có thể thông báo “Dịch vụ tạm thời không khả dụng” để người dùng thử lại an toàn.

Nguyên tắc này bảo vệ cả ba thuộc tính CIA, tùy tình huống:

| Mục tiêu | Lỗi có thể xảy ra | Hành vi fail secure |
|---|---|---|
| **Confidentiality — Bí mật** | Dịch vụ kiểm tra quyền không trả lời; bộ lọc tenant bị thiếu | Không xuất dữ liệu nhạy cảm khi chưa xác nhận quyền và phạm vi được phép. |
| **Integrity — Toàn vẹn** | Một bước ghi trong giao dịch thất bại; kết quả kiểm tra chữ ký không xác định | Không chấp nhận dữ liệu chưa xác minh; rollback hoặc dùng cơ chế phục hồi nhất quán. |
| **Availability — Sẵn sàng** | Một phụ thuộc bảo mật không khả dụng | Giữ hoạt động các chức năng vẫn an toàn; ưu tiên phục hồi phụ thuộc, thông báo lỗi rõ ràng và tránh tạo vòng retry gây nghẽn. |

Tính sẵn sàng là mục tiêu bảo mật quan trọng, nhưng không có nghĩa phải thực hiện **mọi** chức năng bằng **mọi** giá. Một tác vụ có thể tạm ngừng để tránh làm lộ hoặc sửa trái phép dữ liệu; việc dự phòng và phục hồi cần được chuẩn bị trước để giảm thời gian gián đoạn.

## 2. Fail secure khác fail open, fail closed và fail safe như thế nào?

Các thuật ngữ này gần nhau nhưng không đồng nghĩa trong mọi bối cảnh.

| Khái niệm | Khi kiểm soát hoặc thành phần lỗi | Ví dụ | Điều cần hiểu |
|---|---|---|---|
| **Fail open** | Cho phép yêu cầu tiếp tục hoặc bỏ qua một kiểm soát. | Không kết nối được tới dịch vụ phân quyền thì API vẫn cho xuất dữ liệu. | Có thể giữ chức năng hoạt động nhưng nguy hiểm nếu kiểm soát đó bắt buộc để chứng minh quyền. |
| **Fail closed** | Từ chối hoặc ngăn thao tác tại ranh giới đang gặp lỗi. | Không nhận được kết quả phân quyền thì API không cho xuất báo cáo. | Là một cách triển khai fail secure thường gặp cho kiểm soát truy cập, nhưng không phải toàn bộ nội dung fail secure. |
| **Fail secure** | Duy trì điều kiện an toàn đã xác định bằng hành vi phù hợp với lỗi. | Tạm ngừng xuất dữ liệu nhạy cảm, rollback giao dịch sai dở và cho phép xem nội dung công khai đã được tách khỏi phụ thuộc lỗi. | Cần định nghĩa các điều kiện bảo mật, trạng thái lỗi, thứ tự thao tác và hành vi phục hồi. |
| **Fail safe** | Ưu tiên đưa thiết bị hoặc quy trình về trạng thái an toàn đối với con người/vận hành. | Cửa thoát hiểm có thể phải mở khi báo cháy hoặc mất điện theo quy định an toàn tính mạng. | Trạng thái “an toàn” phụ thuộc loại nguy cơ. Với cửa vật lý, fail safe (mở) và fail secure (giữ khóa) đôi khi được dùng theo nghĩa riêng của hệ thống khóa. |

**Ví dụ về khác biệt theo ngữ cảnh:**

- **API quản trị:** mất dịch vụ xác thực thì mặc định không cho thay đổi cấu hình.
- **Ứng dụng đọc tin công khai:** mất dịch vụ đăng nhập có thể vẫn hiển thị nội dung công khai, nhưng không cấp truy cập cho trang cá nhân.
- **Thiết bị khóa cửa:** việc duy trì khóa có thể bảo vệ tài sản nhưng gây nguy hiểm nếu cản lối thoát khi cháy. Thiết kế phải đồng thời thỏa yêu cầu an toàn tính mạng và bảo vệ truy cập, dựa trên cơ chế và quy định áp dụng.

Vì vậy, **fail secure không phải khẩu hiệu “luôn khóa mọi thứ”**. Cần xác định đúng tài sản được bảo vệ, điều kiện an toàn, trách nhiệm của hệ thống và các yêu cầu đặc thù.

## 3. Những trạng thái lỗi phải được mô hình hóa

Khi thiết kế, không nên chỉ xét “thành công” và “thất bại” như hai giá trị đơn giản. Lỗi khác nhau cần phản ứng khác nhau.

| Tình huống | Ví dụ | Cách suy nghĩ an toàn |
|---|---|---|
| **Từ chối rõ ràng** | Bộ phân quyền trả **DENY**. | Không thực hiện yêu cầu; với API phù hợp có thể trả HTTP 403. |
| **Không xác định** | Bộ phân quyền timeout, trả dữ liệu không hợp lệ hoặc không thể kiểm tra chữ ký. | Không biến thành **ALLOW**; trả lỗi tạm thời như HTTP 503 nếu đúng ngữ cảnh và giữ trạng thái dữ liệu an toàn. |
| **Không có danh tính hợp lệ** | Token thiếu, hết hạn hoặc xác thực thất bại. | Không thực hiện thao tác được bảo vệ; thường phản hồi HTTP 401 cho API cần xác thực. |
| **Dữ liệu không hợp lệ** | Payload thiếu trường, sai kiểu hoặc không đạt quy tắc nghiệp vụ. | Không dùng giá trị mặc định làm tăng đặc quyền hoặc bỏ qua điều kiện kiểm tra; trả lỗi yêu cầu hợp lý. |
| **Lỗi một phần** | Đã ghi thay đổi nhưng chưa gửi thông báo; job nền xử lý dở. | Dùng giao dịch, outbox, idempotency và trạng thái phục hồi; tránh coi hành động chưa chắc chắn là chưa từng xảy ra. |
| **Lỗi cấu hình** | Thiếu khóa xác thực, thiếu rule phân quyền, kho lưu trữ đặt thành công khai. | Không khởi động chế độ đặc quyền hơn; phát hiện lỗi cấu hình sớm, vô hiệu chức năng chịu ảnh hưởng, cảnh báo vận hành. |
| **Lỗi hạ tầng hoặc quá tải** | Database lỗi, hàng đợi đầy, mạng bị chia cắt. | Kiểm soát retry, giới hạn tải và cách ly thành phần; không sử dụng đường tắt bỏ xác thực hoặc ghi dữ liệu thiếu nhất quán. |

Đặc biệt, cần phân biệt **không được phép** với **không thể xác định có được phép hay không**. Hai trường hợp đều không dẫn đến thực hiện thao tác nhạy cảm, nhưng thông điệp, mã lỗi, cảnh báo, số liệu vận hành và cách thử lại có thể khác nhau.

Một chính sách có thể dùng ba trạng thái **ALLOW / DENY / INDETERMINATE**, trong đó **chỉ ALLOW được xác minh đầy đủ** mới mở đường cho thao tác.

## 4. Các nguyên tắc thiết kế tạo nên hành vi fail secure

### 4.1. Mặc định từ chối cho các thao tác được bảo vệ

Hệ thống không tự cấp quyền từ trạng thái thiếu, lỗi hoặc chưa biết. Trong API, kiểm tra quyền ở phía máy chủ phải có kết quả hợp lệ trước khi truy vấn dữ liệu, sửa bản ghi hoặc tạo token mới.

Ví dụ anti-pattern:

~~~text
try:
    decision = permission_service.check(user, resource)
except Timeout:
    decision = ALLOW  # Sai: lỗi kết nối trở thành cấp quyền
if decision == ALLOW:
    return confidential_data
~~~

Hướng sửa: phân biệt **DENY**, **ALLOW** và **INDETERMINATE**; nếu không có **ALLOW** hợp lệ thì không thực hiện hành động được bảo vệ.

### 4.2. Đặc quyền tối thiểu

Khi một thành phần lỗi, phạm vi tác động phụ thuộc quyền của nó. Worker chỉ có quyền đọc dữ liệu đúng tenant và ghi vào thư mục tạm sẽ có phạm vi gây hại nhỏ hơn worker dùng tài khoản quản trị toàn hệ thống.

Với các đường phục hồi, tài khoản khẩn cấp hoặc job hỗ trợ, quyền vẫn phải được giới hạn theo nhiệm vụ, thời gian, điều kiện kích hoạt và khả năng kiểm toán.

### 4.3. Phòng vệ chiều sâu

Ẩn nút chức năng trong giao diện không đủ. Một yêu cầu có thể được gửi trực tiếp đến API. Bảo vệ nên được áp dụng ở nhiều tầng có trách nhiệm rõ ràng: gateway xác thực đầu vào và kiểm soát tải; dịch vụ ứng dụng kiểm tra quyền và quy tắc nghiệp vụ; DB giới hạn tài khoản, ràng buộc dữ liệu và giao dịch; kho lưu trữ không công khai dữ liệu nhạy cảm.

Fail secure cần tính đến trường hợp một tầng bị vô hiệu hoặc không phản hồi để tầng khác còn hạn chế tác hại.

### 4.4. Không để thông tin lỗi trở thành nguồn rò rỉ

Lỗi nên được trả cho người dùng với thông báo hữu ích nhưng không tiết lộ bí mật hệ thống: query SQL, token, khóa, stack trace, đường dẫn nhạy cảm hoặc cấu trúc quyền nội bộ. Nhật ký dành cho vận hành có thể chi tiết hơn, song vẫn cần che giấu bí mật và hạn chế quyền đọc.

### 4.5. Bảo toàn tính toàn vẹn khi lỗi xảy ra giữa chừng

Fail secure còn liên quan tới thứ tự thao tác. Không nên ghi nhận giao dịch thành công trước khi các cập nhật bắt buộc đã được commit, cũng không mặc định retry một yêu cầu không có cơ chế chống lặp khi kết quả lần trước chưa rõ.

Áp dụng giao dịch nguyên tử trong phạm vi một hệ quản trị cơ sở dữ liệu; với luồng liên dịch vụ có thể cần transactional outbox, hàng đợi bền, idempotency, trạng thái trung gian và đối soát. Chúng hỗ trợ duy trì tính toàn vẹn dù kết nối hoặc dịch vụ bị lỗi.

## 5. Ví dụ thực tế: API xuất báo cáo nhiều tenant

Giả sử ứng dụng SaaS có API tạo tệp báo cáo. Người dùng tenant A được phép xuất dữ liệu của A, nhưng không được xem dữ liệu tenant B. Dịch vụ kiểm tra quyền đôi khi chậm hoặc mất kết nối.

**Ràng buộc an toàn cần giữ:** chỉ người dùng được xác thực, có quyền xuất báo cáo, đúng tenant và đúng phạm vi dữ liệu mới có thể tạo hoặc tải tệp.

Luồng thiết kế:

~~~mermaid
flowchart TD
    Client["Người dùng gửi yêu cầu export"] --> Authn{"Xác thực hợp lệ?"}
    Authn -- "Không" --> Unauth["Từ chối: chưa xác thực"]
    Authn -- "Có" --> Authz["Kiểm tra quyền theo tenant và tài nguyên"]
    Authz --> Decision{"Kết quả kiểm tra?"}
    Decision -- "DENY" --> Forbidden["Từ chối: không có quyền"]
    Decision -- "INDETERMINATE" --> Unavailable["Tạm ngừng: phụ thuộc chưa sẵn sàng"]
    Decision -- "ALLOW" --> Scope["Ràng buộc truy vấn theo tenant tại server"]
    Scope --> Job["Tạo job và lưu trạng thái"]
    Job --> Worker["Worker xuất dữ liệu trong phạm vi được phép"]
    Worker --> Temp["Kho tệp tạm không công khai"]
    Temp --> Download["Kiểm tra lại quyền trước khi cấp quyền tải"]
~~~

Một cách mô tả chính sách ở mức mã giả TypeScript:

~~~typescript
type Decision = "ALLOW" | "DENY" | "INDETERMINATE";

async function requestExport(ctx: RequestContext, req: ExportRequest) {
  // ctx là danh tính đã được xác minh tại tầng tin cậy.
  if (!ctx.authenticated) {
    return { status: 401, code: "AUTHENTICATION_REQUIRED" };
  }

  // Kiểm tra định dạng và giới hạn dữ liệu trước khi tạo job.
  if (!isValidExportRequest(req)) {
    return { status: 400, code: "INVALID_REQUEST" };
  }

  let decision: Decision = "INDETERMINATE";
  try {
    decision = await policyService.check({
      actorId: ctx.userId,
      tenantId: ctx.tenantId,
      action: "reports.export",
      reportId: req.reportId
    });
  } catch {
    // Mạng lỗi hoặc kiểm tra quyền không có kết quả đáng tin.
    decision = "INDETERMINATE";
  }

  if (decision === "DENY") {
    return { status: 403, code: "NOT_AUTHORIZED" };
  }
  if (decision !== "ALLOW") {
    // Không có đường đi từ lỗi đến được cấp quyền.
    return { status: 503, code: "AUTHORIZATION_UNAVAILABLE" };
  }

  // API/worker vẫn phải kiểm tra ràng buộc dữ liệu ở phía server.
  const job = await createTenantScopedExportJob({
    actorId: ctx.userId,
    tenantId: ctx.tenantId,
    reportId: req.reportId
  });

  return { status: 202, jobId: job.id };
}
~~~

Đây là **mã minh họa**, không phải triển khai hoàn chỉnh. Cần bổ sung kiểm tra quyền trên tài nguyên cụ thể, xác minh chính sách ở worker khi cần, kiểm soát race khi quyền bị thu hồi, chống job trùng, quota, quản lý vòng đời tệp, tải xuống an toàn và log kiểm toán.

**Điểm then chốt:** nếu dịch vụ phân quyền trả **INDETERMINATE** hoặc lỗi, API không tạo job xuất dữ liệu. Mục tiêu chức năng tạm bị ảnh hưởng, nhưng ràng buộc bảo mật vẫn được giữ. Để cải thiện trải nghiệm, hệ thống nên có dự phòng policy service, timeout hợp lý, retry có giới hạn và khả năng thử lại sau khi phụ thuộc phục hồi.

Các cách làm sai thường gặp:

- Trả **ALLOW** khi bắt được ngoại lệ để “không làm khách hàng chờ”.
- Chỉ kiểm tra quyền tại UI, còn worker tin hoàn toàn vào tenant do client truyền.
- Tự động chuyển sang tài khoản dịch vụ có quyền rộng hơn khi tài khoản bình thường bị từ chối.
- Lưu tệp CSV nhạy cảm công khai rồi chỉ “ẩn” đường dẫn tải trong giao diện.
- Đưa thông tin quyền, token hoặc toàn bộ payload vào thông điệp lỗi và log không được bảo vệ.

## 6. Fail secure ở các điểm khác của hệ thống

| Vùng chức năng | Trường hợp lỗi | Hành vi nên thiết kế |
|---|---|---|
| **Xác thực** | Không xác minh được chữ ký token; thiếu khóa công khai; token hết hạn | Không chấp nhận token chưa được xác minh; làm mới khóa qua kênh tin cậy và cho thử lại phù hợp. |
| **Phân quyền** | Policy service lỗi, cache chính sách bị hỏng, thông tin tenant mâu thuẫn | Không tự cấp quyền; chỉ dùng quyết định được cache nếu đã chứng minh tính hợp lệ, phạm vi, thời hạn và chính sách thu hồi. |
| **Quản lý khóa/mã hóa** | Không truy cập được KMS hoặc lỗi giải mã/xác thực ciphertext | Không bỏ mã hóa hay bỏ kiểm tra tính xác thực; từ chối hoặc trì hoãn tác vụ cần khóa. |
| **Cơ sở dữ liệu** | Lỗi kết nối hoặc ghi thất bại giữa chừng | Dùng giao dịch và cơ chế phục hồi; không trả thành công khi chưa biết commit; tránh ghi dở ngoài ràng buộc nghiệp vụ. |
| **Cấu hình** | Thiếu cấu hình quyền, chính sách bucket hoặc biến môi trường thiết yếu | Kiểm tra cấu hình khi khởi động và triển khai; không chọn giá trị dự phòng làm tăng quyền hay công khai dữ liệu. |
| **Tải tệp và xử lý đầu vào** | Tệp quá lớn, sai định dạng, giải nén lỗi, bộ quét không khả dụng | Không coi tệp là sạch; cô lập hoặc tạm dừng xử lý/tải xuống theo mức rủi ro. |
| **Giới hạn tốc độ** | Dịch vụ quota tập trung bị lỗi | Với endpoint rủi ro cao, giữ giới hạn bảo vệ hoặc từ chối; với endpoint khác, có thể áp dụng quota cục bộ đã thiết kế sẵn. |
| **Audit log** | Pipeline ghi sự kiện mất kết nối | Với sự kiện bắt buộc phải lưu bền, dùng outbox/buffer bền được bảo vệ hoặc tạm dừng thao tác; không im lặng đánh mất bằng chứng cần thiết. |
| **Sao lưu/khôi phục** | Backup lỗi kiểm tra toàn vẹn hoặc khóa giải mã không sẵn sàng | Không phục hồi dữ liệu sai/hỏng mà không xác minh; báo tình trạng và sử dụng quy trình phục hồi đáng tin cậy. |

Nguyên tắc fail secure vẫn có **đánh đổi với availability**. Chẳng hạn chặn mọi lệnh ngay khi quota service lỗi có thể khiến dịch vụ ngừng hoạt động diện rộng. Thiết kế tốt đặt trước phương án dự phòng **vẫn bảo vệ được giới hạn bắt buộc**, như quota cục bộ theo tài khoản, chặn theo chi phí xử lý và cách ly endpoint rủi ro. Không nên ứng biến trong sự cố bằng cách vô hiệu hóa toàn bộ kiểm soát.

### Trường hợp đặc biệt: bộ nhớ đệm quyền

Một quyết định **ALLOW** được cache từ trước không phải mặc nhiên hợp lệ mãi mãi. Cần xác định:

- Quyết định gắn chính xác với danh tính, hành động, tài nguyên, tenant và điều kiện nào?
- Nó có thời hạn hiệu lực bao lâu, theo chính sách nào?
- Việc thu hồi quyền có yêu cầu có hiệu lực ngay không?
- Cache được xác thực tính toàn vẹn và tránh nhầm dữ liệu giữa các tenant như thế nào?
- Nếu không thể chứng minh cache còn hợp lệ, hệ thống xử lý ra sao?

Với quyền rất nhạy cảm và yêu cầu thu hồi tức thời, cache cấp quyền có thể không phù hợp làm nguồn quyết định trong thời gian mất kết nối. Với dữ liệu công khai hoặc chức năng rủi ro thấp, có thể xây dựng phương án suy giảm riêng nếu bảo vệ các ràng buộc liên quan.

## 7. Thiết kế phản hồi lỗi và khả năng phục hồi

Fail secure không đồng nghĩa với trả thông báo chung chung cho mọi lỗi. Phải phân biệt được tình huống để người dùng và vận hành xử lý đúng.

| Trạng thái | Mã HTTP minh họa | Phản hồi với người dùng | Ý nghĩa cho hệ thống |
|---|---|---|---|
| Chưa xác thực | 401 | “Cần đăng nhập để thực hiện thao tác.” | Không có danh tính hợp lệ. |
| Đã xác thực nhưng bị từ chối quyền | 403 | “Bạn không có quyền thực hiện thao tác.” | Policy trả kết quả từ chối đáng tin cậy. |
| Đầu vào không hợp lệ | 400 | “Dữ liệu yêu cầu không hợp lệ.” | Không tiếp tục với đầu vào sai; không lộ chi tiết nội bộ. |
| Dịch vụ xác minh quyền không sẵn sàng | 503 | “Tạm thời chưa thể xử lý, vui lòng thử lại.” | Không suy diễn thành ALLOW hoặc DENY; có cảnh báo vận hành. |
| Hệ thống đang giới hạn tải | 429 | “Đã vượt giới hạn yêu cầu; hãy thử lại sau.” | Giới hạn tải có thể bị kích hoạt với yêu cầu hợp lệ hoặc lạm dụng. |
| Kết quả ghi chưa xác định do lỗi mạng | Tùy API và hợp đồng | “Đang xác minh trạng thái giao dịch.” | Không tự lặp thao tác ghi; tra cứu theo idempotency key hoặc mã giao dịch. |

**Các mã HTTP chỉ là ví dụ**, phụ thuộc hợp đồng API và cách mô hình hóa lỗi. Hạn chế phản hồi làm lộ việc một tài nguyên hoặc tài khoản nhạy cảm có tồn tại hay không; một số API cố ý dùng cùng thông điệp lỗi cho nhiều trường hợp để tránh bị dò thông tin.

Để cải thiện khả dụng mà không bỏ nguyên tắc an toàn:

1. **Timeout và retry có giới hạn:** tránh treo vô hạn; dùng backoff và jitter; chỉ retry thao tác an toàn hoặc có idempotency.
2. **Dự phòng có kiểm thử:** nhiều instance cho thành phần xác thực/ủy quyền quan trọng; kiểm tra đường failover và điều kiện thay đổi chính sách.
3. **Circuit breaker và bulkhead:** cách ly lỗi phụ thuộc để phần khác của hệ thống còn phục vụ.
4. **Chế độ suy giảm có chủ đích:** cho phép chức năng công khai hoặc đọc trạng thái không nhạy cảm đã được đánh giá; tạm dừng tác vụ cần kiểm soát không khả dụng.
5. **Quan sát và xử lý sự cố:** theo dõi tỷ lệ **INDETERMINATE**, timeout phân quyền, lỗi KMS, rollback và sự kiện audit; có runbook phục hồi, không sửa bằng cách bỏ kiểm tra.

### Fail secure khi request timeout nhưng thao tác đã commit

Một lỗi quan trọng không nằm ở kiểm tra quyền mà ở **khả năng xác định kết quả**. Ví dụ, máy chủ đã ghi giao dịch thành công nhưng mạng đứt trước khi trả phản hồi. Nếu client gửi lại và API thực hiện giao dịch thứ hai, dữ liệu bị ghi trùng.

Với thao tác tiền tệ hoặc đặt hàng, nên dùng khóa idempotency gắn với người thực hiện và nội dung yêu cầu; lưu trạng thái trong giao dịch đáng tin cậy; các lệnh retry tra cứu kết quả cũ thay vì tạo hành động mới. Khi không chắc commit đã xảy ra, hệ thống cần đưa ra trạng thái “đang xác minh” hoặc tra cứu trạng thái từ nguồn có thẩm quyền, thay vì tuyên bố thất bại rồi tự động lặp ghi.

## 8. Những lỗi triển khai phổ biến

### 8.1. “Bắt mọi ngoại lệ rồi cho qua”

~~~python
try:
    allowed = authorize(user, resource)
except Exception:
    allowed = True  # Sai: mọi lỗi trở thành được phép
~~~

Đây là **fail open** nguy hiểm tại ranh giới phân quyền. Cách đúng là không thực hiện thao tác khi thiếu kết quả xác thực quyền đáng tin cậy, đồng thời phân loại lỗi để vận hành xử lý.

### 8.2. Dùng quyền quản trị để “chữa lỗi”

Khi tài khoản ứng dụng không truy cập được DB, đổi sang tài khoản admin cho tất cả request sẽ mở rộng đặc quyền và ảnh hưởng của lỗi hoặc xâm nhập. Nên xử lý nguyên nhân cấu hình quyền, có cơ chế đổi credential theo quy trình và giới hạn quyền tài khoản phục hồi.

### 8.3. Trả toàn bộ chi tiết ngoại lệ

Thông báo lỗi chứa câu SQL, token, thông tin máy chủ hoặc dữ liệu cá nhân có thể biến một sự cố thành lộ dữ liệu. Nên dùng mã lỗi ổn định và correlation ID trong phản hồi; nội dung log cũng phải che bí mật, giới hạn người xem và có thời gian lưu phù hợp.

### 8.4. Kiểm tra quyền tại thời điểm không còn phù hợp

Một job được tạo khi người dùng có quyền nhưng vài giờ sau mới chạy hoặc cấp URL tải xuống, trong lúc quyền đã bị thu hồi. Fail secure cần xác định thời điểm và điều kiện kiểm tra lại quyền, cũng như bảo vệ dữ liệu trong kho tạm.

### 8.5. Khôi phục bằng dữ liệu không được xác minh

Replica chậm, backup bị sửa hoặc trạng thái cache lỗi có thể làm hệ thống trả dữ liệu sai dù dịch vụ đã “lên lại”. Khôi phục an toàn đòi hỏi kiểm tra tính toàn vẹn, tính nhất quán nghiệp vụ và hiệu lực quyền trước khi hoạt động bình thường.

## 9. Quy trình áp dụng fail secure trong đánh giá kiến trúc

Trước khi triển khai một tính năng, có thể dùng quy trình sau:

**Bước 1 — Xác định tài sản, chức năng và bất biến bảo mật.** Liệt kê dữ liệu nhạy cảm, thao tác thay đổi dữ liệu và đối tượng được phép; mô tả điều kiện bắt buộc bằng câu có thể kiểm thử.

**Bước 2 — Vẽ luồng dữ liệu và ranh giới tin cậy.** Chỉ ra phía client, gateway, dịch vụ chính sách, worker, DB, KMS, cache và hệ thống lưu trữ. Mọi ranh giới đều cần xác thực và kiểm tra thông tin theo mức tin cậy phù hợp.

**Bước 3 — Phân tích trạng thái lỗi.** Xem xét timeout, không kết nối, trả về sai định dạng, kết quả quá hạn, lỗi một phần, crash sau commit, cấu hình thiếu và quá tải. Đừng chỉ giả định rằng phụ thuộc trả ALLOW hoặc DENY bình thường.

**Bước 4 — Chỉ định hành vi an toàn cho từng lỗi.** Nêu rõ thao tác sẽ bị từ chối, tạm hoãn, rollback, đưa vào trạng thái trung gian hay tiếp tục theo chế độ suy giảm đã đánh giá trước. Phân biệt dữ liệu công khai với dữ liệu nhạy cảm.

**Bước 5 — Tăng khả năng chịu lỗi mà không tăng quyền.** Dự phòng thành phần, tối ưu truy vấn, quota, cache được giới hạn, cơ chế retry an toàn, outbox và idempotency. Nếu có quyền truy cập khẩn cấp, thiết kế trước quyền, điều kiện, giám sát và kiểm toán.

**Bước 6 — Kiểm thử và giám sát.** Tiêm lỗi đúng từng điểm; kiểm tra trạng thái cuối, quyền thực sự được cấp, thông điệp lỗi, log, khả năng thử lại và thời gian phục hồi.

Bảng quyết định tối thiểu có thể đưa vào tài liệu thiết kế:

| Thành phần lỗi | Bất biến cần giữ | Hành vi khi lỗi | Phương án phục hồi | Bằng chứng kiểm thử |
|---|---|---|---|---|
| Policy service timeout | Không cấp quyền khi chưa xác minh | Ngừng thao tác nhạy cảm, trả lỗi tạm thời | Failover, retry có giới hạn | Không tạo job khi kiểm tra quyền không có kết quả |
| KMS không phản hồi | Không giải mã hoặc lưu plaintext ngoài chính sách | Tạm hoãn xử lý dữ liệu cần khóa | Phục hồi KMS, khóa dự phòng được quản trị | Không trả plaintext và không ghi bản sao không mã hóa |
| Database mất kết nối giữa giao dịch | Không ghi dữ liệu nửa chừng hoặc ghi lặp | Rollback nếu chưa commit; kiểm tra trạng thái nếu kết quả chưa rõ | Retry có idempotency, đối soát | Số dư và nhật ký giao dịch không bị lệch |
| Queue export đầy | Không trộn tenant, không nghẽn hệ thống chính | Từ chối tạo thêm job hoặc xếp hàng có quota | Giảm tải, scale worker | API quan trọng vẫn đáp ứng mục tiêu dịch vụ |

## 10. Kiểm thử fail secure với fault injection

Một kiểm thử thành công thông thường không chứng minh được fail secure. Cần **chủ động gây lỗi** ở những phụ thuộc và thời điểm có thể phá vỡ ràng buộc bảo mật.

| Kịch bản thử | Thao tác thực hiện | Điều kiện đạt |
|---|---|---|
| Policy timeout | Chặn phản hồi dịch vụ phân quyền khi gọi API export | Không có job hoặc dữ liệu nhạy cảm được tạo/tiết lộ; có lỗi tạm thời và tín hiệu giám sát. |
| Token không hợp lệ | Thay đổi chữ ký hoặc dùng token hết hạn | Không được thực thi yêu cầu được bảo vệ, kể cả khi cache có dữ liệu người dùng. |
| Cấu hình thiếu | Xóa một rule bắt buộc trong môi trường thử nghiệm | Không dùng giá trị mặc định rộng quyền; phát hiện lỗi và dừng chức năng bị ảnh hưởng. |
| Lỗi sau một bước ghi | Ngắt kết nối ở các điểm trước và sau commit | Dữ liệu không ở trạng thái sai; retry không nhân đôi giao dịch. |
| Quyền bị thu hồi giữa job | Thu hồi quyền sau khi yêu cầu được chấp nhận nhưng trước khi tải tệp | Chính sách thu hồi được thực thi; không cấp quyền tải trái phép. |
| KMS không khả dụng | Chặn truy cập tới dịch vụ khóa | Không bỏ xác thực ciphertext, không ghi plaintext làm phương án dự phòng. |
| Audit pipeline bị lỗi | Chặn đầu ra nhật ký kiểm toán bắt buộc | Có dấu vết được lưu bền theo chính sách hoặc thao tác nhạy cảm không tiếp tục. |
| Quá tải đồng thời | Tạo tải lớn và gây lỗi quota service | Giới hạn bảo vệ vẫn hoạt động; hệ thống không biến thành quyền truy cập không giới hạn. |

Khi kiểm thử, cần quan sát **đồng thời** các yếu tố: dữ liệu có bị rò rỉ không, tác vụ có bị thực thi trái phép không, trạng thái có nhất quán không, thông báo lỗi có lộ thông tin không, giám sát có phát hiện đúng không và đường phục hồi có tạo tác dụng phụ không.

Các chỉ số hữu ích gồm tỷ lệ lỗi xác minh quyền, số hành động nhạy cảm xảy ra trong khi policy service mất khả dụng (mục tiêu bằng 0 nếu chính sách yêu cầu kiểm tra trực tuyến), thời gian phục hồi, số giao dịch cần đối soát và số lỗi có chứa dữ liệu nhạy cảm.

## 11. Câu hỏi tự kiểm tra

1. Khi dịch vụ xác thực không phản hồi, API quản trị có nên cho phép thay đổi cấu hình với giả định người dùng “đã đăng nhập trước đó” không? Tại sao?
2. Một trang công khai và một trang chứa hồ sơ khách hàng cùng phụ thuộc dịch vụ danh tính. Nếu dịch vụ này lỗi, có bắt buộc phải dừng cả hai không? Cần thiết kế ranh giới nào?
3. Fail closed có luôn đồng nghĩa với fail secure không? Hãy xét một hệ thống cửa thoát hiểm khi cháy.
4. Vì sao một lỗi timeout ngay sau khi commit giao dịch có thể gây phá vỡ integrity nếu chỉ retry như thông thường?
5. Cách nào giữ availability khi bộ phân quyền tạm ngừng mà không chuyển sang cấp quyền mặc định?
6. Nếu rule phân quyền bị thiếu trong file cấu hình, ứng dụng nên khởi động với quyền quản trị chung hay vô hiệu hóa chức năng bị ảnh hưởng? Điều kiện nào cần ghi rõ từ trước?
7. Một job export được chấp nhận lúc người dùng còn quyền, nhưng quyền bị thu hồi trước khi tệp hoàn tất. Hệ thống phải xác minh điều gì trước khi cho tải?

**Kết luận:** **Fail secure** là cách thiết kế để lỗi, timeout, phụ thuộc mất khả dụng hoặc trạng thái không chắc chắn **không tự biến thành vi phạm bảo mật**. Với kiểm soát truy cập, biểu hiện thường gặp là không cấp quyền khi thiếu kết quả xác minh; với dữ liệu và giao dịch, đó là giữ tính toàn vẹn, bảo vệ bí mật và có đường phục hồi đáng tin. Áp dụng nguyên tắc này ngay từ ranh giới tin cậy, cấu hình mặc định, phân quyền, luồng lỗi và các bài kiểm thử giúp hệ thống duy trì trạng thái được bảo vệ ngay cả khi không thể hoàn thành toàn bộ chức năng.
