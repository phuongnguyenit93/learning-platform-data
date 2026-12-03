# Tránh bypass qua đường dẫn phụ

Một ứng dụng quản lý hóa đơn đã kiểm tra quyền rất chặt trên API xem chi tiết: người dùng tenant A không thể xem hóa đơn tenant B. Nhưng một phiên bản API cũ, endpoint tải PDF, chức năng export hàng loạt hoặc đường tải object từ kho lưu trữ vẫn có thể trả nội dung hóa đơn B. Khi đó kiểm soát ở API chính **không đủ**, dù bản thân nó được viết đúng.

Đây là vấn đề **bypass qua đường dẫn phụ (alternate-path bypass)**, trực tiếp liên quan đến nguyên tắc **complete mediation**: mỗi lần một chủ thể muốn truy cập một tài nguyên hoặc thực hiện một thao tác được bảo vệ, hệ thống phải bảo đảm quyết định phân quyền thích hợp **được thực thi trên đường đi thực tế của thao tác đó**. Kiểm tra ở một màn hình, một route hoặc một thời điểm không bảo đảm các đường khác cùng được kiểm soát.

Trong mô-đun **Secure Design Principles**, chủ đề này kết hợp **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ**. Mục tiêu thực hành là tìm tất cả đường mà dữ liệu và hành động nhạy cảm có thể đi qua, bố trí điểm thực thi quyền khó bị bỏ qua và kiểm thử chứng minh rằng **đường phụ không yếu hơn đường chính**.

## 1. Complete mediation thực sự yêu cầu gì?

**Complete mediation** có thể diễn đạt bằng bất biến:

> Mọi đường thực thi có thể dẫn tới thao tác được bảo vệ phải đi qua quyết định quyền có hiệu lực đối với đúng chủ thể, hành động, tài nguyên và ngữ cảnh; không có đường tắt mặc nhiên được tin.

Xem bốn yếu tố:

- **Chủ thể (subject):** người dùng, service account, workload, job tự động hoặc một chủ thể được ủy nhiệm.
- **Hành động (action):** đọc, liệt kê, tìm kiếm, xuất, chia sẻ, sửa, duyệt, xóa, cấp quyền, ký, giải mã.
- **Tài nguyên (resource):** bản ghi, file, object storage, job, tenant, bảng dữ liệu, bí mật hoặc tác vụ.
- **Ngữ cảnh (context):** tenant, quyền sở hữu, trạng thái, phạm vi trường, thời điểm, mức phê duyệt, kênh truy cập và chính sách thu hồi.

Một người đã đăng nhập chỉ chứng minh được danh tính, **không tự có quyền với mọi đối tượng**. Một service nội bộ có danh tính hợp lệ cũng không tự có quyền gọi mọi thao tác. Tương tự, một kiểm tra quyền ở lúc tạo job không nhất thiết đủ cho những lần truy cập kết quả về sau nếu chính sách đòi hỏi tái kiểm tra khi quyền thay đổi.

### “Mỗi lần” không nhất thiết là gọi dịch vụ phân quyền qua mạng cho mọi byte

Để đạt complete mediation, hệ thống không bắt buộc mỗi lần truy cập phải thực hiện một round trip tới policy server. Có thể sử dụng phiên, chứng thực ngắn hạn, quyền đã cấp với hạn sử dụng cụ thể hoặc quyết định quyền được cache **nếu** phạm vi, hiệu lực, bối cảnh và mô hình thu hồi được quản lý đúng.

Điều quan trọng là **không dùng kết quả kiểm tra cho đối tượng A để cho phép đối tượng B**, không coi quyền đã hết hạn là vĩnh viễn, không bỏ qua kiểm tra khi đi qua kênh khác và không chuyển lỗi không xác định thành ALLOW.

## 2. Đường chính và đường phụ trong một hệ thống

Một tài sản có thể được truy cập bằng nhiều con đường mà đội ngũ phát triển không xem là “cùng một chức năng”:

| Tài sản hoặc hành động | Đường chính dễ thấy | Đường phụ thường bị quên |
|---|---|---|
| Hóa đơn | API xem hóa đơn theo ID. | API phiên bản cũ, endpoint PDF, thumbnail, endpoint tìm kiếm, GraphQL resolver. |
| Báo cáo | Trang tải báo cáo theo quyền user. | Export CSV chạy nền, liên kết chia sẻ, URL ký sẵn, CDN, object storage trực tiếp. |
| Dữ liệu khách hàng | API nghiệp vụ qua gateway. | API nội bộ, job đồng bộ, công cụ hỗ trợ, truy vấn DB bằng role service. |
| Cập nhật giao dịch | Endpoint sửa giao dịch. | Batch import, webhook, message queue, tác vụ cron, đường xử lý retry. |
| Quản lý thành viên | Màn hình quản trị tenant. | Bulk edit, API đối tác, endpoint admin cũ, GraphQL mutation. |
| Secret hoặc khóa | Dịch vụ nghiệp vụ gọi KMS. | Đường Decrypt trực tiếp, quyền sửa key policy, service impersonation, debug runtime. |
| Thay đổi quyền | Quy trình duyệt thay role. | API cập nhật đối tượng hàng loạt, job migration, quyền sửa IAM/control plane. |

**Tên gọi “đường phụ” mang tính tương đối.** Với một user, API tải hóa đơn là đường chính; với bộ phận kế toán, export là đường chính. Kiến trúc phải kiểm soát **tất cả** các con đường có thể tạo cùng tác động bảo mật, không chỉ đường phổ biến nhất.

## 3. Vì sao đường phụ thường yếu hơn?

Có những nguyên nhân lặp lại:

1. **Logic quyền đặt ở controller/UI thay vì ở điểm thực thi:** route A gọi authorize, route B tái sử dụng repository nhưng bỏ authorize.
2. **Giả định “mạng nội bộ đáng tin”:** gRPC, worker, dashboard hoặc API dành cho đối tác tin caller đến từ trong cluster.
3. **Hệ thống được bổ sung dần:** endpoint v1 có policy khác v2; route import cũ còn hoạt động; migration tool có credential rộng.
4. **Bất đồng bộ làm mất danh tính requester:** queue chỉ lưu resource ID, worker không biết user nào đã yêu cầu hoặc có thể dùng job chứa tenant tùy ý.
5. **Dữ liệu ra khỏi nơi bảo vệ ban đầu:** object được đưa tới storage/CDN hoặc email; quyền API không còn được thực thi trên link tải.
6. **Kiểm tra quyền bị cache sai:** cache key chỉ dùng object ID, bỏ qua user/tenant; quyền đã thu hồi nhưng cache chưa hết hạn.
7. **Nhiều định dạng của cùng tài nguyên:** API kiểm tra quyền xem JSON nhưng quên PDF, CSV, bản in, ảnh xem trước hoặc trường metadata.
8. **Điều kiện lỗi khác nhau giữa các đường:** endpoint chính fail closed; batch export lại tiếp tục khi policy timeout.

Vì vậy, chỉ kiểm tra “middleware đã được gắn cho route chính” chưa chứng minh complete mediation.

## 4. Nhận diện ranh giới tin cậy và các điểm thực thi

Một kiến trúc SaaS nhiều tenant có thể có luồng sau:

~~~mermaid
flowchart LR
    U["User / client"] --> GW["Gateway: xác thực đầu vào"]
    GW --> API["Invoice API: phân quyền theo đối tượng"]
    API --> DB[("DB: dữ liệu và giới hạn role")]
    API --> Q["Queue: yêu cầu export"]
    Q --> W["Worker: kiểm tra nguồn job và phạm vi"]
    W --> DB
    W --> S[("Object storage: private")]
    API --> D["Download broker: kiểm tra quyền tải"]
    D --> S
    EXT["API đối tác / công cụ hỗ trợ"] --> API
    API --> A[("Audit")]
    W --> A
    D --> A
~~~

Những câu hỏi cần trả lời cho mỗi mũi tên:

- Ai xác thực và cấp quyền cho caller?
- Identity và tenant có đến từ thông tin đã xác minh, hay do client tự khai?
- Quyết định quyền có kiểm tra **đúng loại hành động trên đúng đối tượng** không?
- Một caller có đường kết nối trực tiếp tới DB, queue, storage hoặc worker mà không qua API dự kiến không?
- Quyền của service nhận có được giới hạn để một request sai không làm lộ toàn bộ dữ liệu?
- Có side effect xảy ra **trước** khi quyết định quyền thành công không?
- Khi quyền thay đổi, cache, job đang chạy và link tải có còn tôn trọng chính sách thu hồi không?

Cần phân biệt **điểm quyết định quyền** (*policy decision point*) và **điểm thực thi quyền** (*policy enforcement point*). Một service ra quyết định ALLOW/DENY không bảo vệ được hệ thống nếu một đường gọi không đi qua điểm thực thi, hoặc caller có thể sửa kết quả trên đường chuyển tiếp.

## 5. Ví dụ một lỗ hổng: xem hóa đơn đúng, tải PDF sai

Giả sử user A thuộc tenant A chỉ được xem Invoice A-101. Route JSON đã bảo vệ:

~~~typescript
// Đúng hướng: kiểm tra quyền trên đối tượng cụ thể.
async function getInvoice(ctx: VerifiedContext, invoiceId: string) {
  const invoice = await invoices.getMetadata(invoiceId);
  const decision = await authorize(ctx, "invoice.read", invoice);
  if (decision !== "ALLOW") return denyOrUnavailable(decision);
  return invoices.readApprovedFields(ctx, invoice);
}
~~~

Nhưng endpoint tải PDF được viết riêng:

~~~typescript
// KHÔNG AN TOÀN: chỉ kiểm tra phiên đăng nhập.
async function downloadInvoicePdf(ctx: VerifiedContext, invoiceId: string) {
  if (!ctx.authenticated) return { status: 401 };
  const file = await pdfArchive.fetchByInvoiceId(invoiceId);
  return { status: 200, body: file };
}
~~~

Người dùng có được ID hóa đơn B-900 của tenant B có thể không đọc được JSON từ route chính nhưng lại tải được PDF bằng route phụ. Đây là lỗi **Broken Object Level Authorization (BOLA/IDOR)** qua một đường biểu diễn dữ liệu khác.

### 5.1. Sửa tại nơi chịu trách nhiệm

Có thể định nghĩa một điểm thực thi phân quyền thống nhất cho hành động xem nội dung hóa đơn, rồi sử dụng ở **từng entry point**, đồng thời ràng buộc truy vấn và storage theo quyền:

~~~typescript
// Mã minh họa: quyền vẫn phải được kiểm chứng ở các đường truy cập thật.
async function resolveReadableInvoice(ctx: VerifiedContext, id: string) {
  if (!ctx.authenticated) return { kind: "UNAUTHENTICATED" };
  if (!isValidInvoiceId(id)) return { kind: "INVALID_INPUT" };

  const metadata = await invoices.getMetadata(id);
  if (!metadata) return { kind: "NOT_FOUND" };

  const decision = await policy.evaluate({
    subject: ctx.userId,
    action: "invoice.read",
    resourceId: metadata.id,
    resourceTenant: metadata.tenantId,
    callerTenant: ctx.tenantId,
    resourceOwner: metadata.ownerId
  });

  if (decision !== "ALLOW") return { kind: decision };
  return { kind: "ALLOWED", invoice: metadata };
}

async function downloadInvoicePdf(ctx: VerifiedContext, invoiceId: string) {
  const check = await resolveReadableInvoice(ctx, invoiceId);
  if (check.kind !== "ALLOWED") return mapDenied(check.kind);

  // Repository và storage vẫn phải giới hạn nơi lấy file.
  const pdf = await pdfArchive.readForInvoice({
    invoiceId: check.invoice.id,
    tenantId: ctx.tenantId
  });
  if (!pdf) return { status: 404 };
  return { status: 200, body: pdf };
}
~~~

**Điểm cần chú ý:** dùng chung một helper giảm nguy cơ bỏ sót nhưng không tự bảo đảm an toàn nếu có entry point mới không gọi helper, nếu người gọi có thể đi thẳng tới storage hoặc nếu quyền bị thay đổi giữa lúc kiểm tra và đọc. Cần kết hợp kiểm tra quyền theo hành động, giới hạn quyền service tại storage/DB và kiểm thử các đường trực tiếp.

### 5.2. Phân biệt action

Có thể quyết định “xem hóa đơn” và “xuất hàng loạt” cần quyền khác nhau. Không nhất thiết mọi đường phải dùng **cùng một tên permission**, nhưng mỗi đường phải kiểm tra **permission tương ứng với tác động thực tế**:

- **invoice.read:** xem các trường được phép của một hóa đơn.
- **invoice.downloadPdf:** tải PDF đầy đủ nếu PDF chứa thông tin nhạy cảm hơn bản xem.
- **invoice.export:** xuất hàng loạt, chịu hạn mức và phạm vi dữ liệu.
- **invoice.share:** cấp cho người khác quyền nhận hoặc truy cập một bản sao.

Bảo vệ route PDF bằng quyền read nhưng để lộ trường dữ liệu không được phép trong PDF vẫn là sai: phân quyền còn cần gắn với **mức độ dữ liệu được tiết lộ**.

## 6. Những đường bypass thường gặp trong API

### 6.1. API phiên bản cũ, alias route và HTTP method khác

Một route mới có kiểm tra quyền có thể tồn tại song song với route cũ chưa gỡ. Cần tìm các biến thể:

- Endpoint v1, v2, mobile API và API đối tác.
- Alias hoặc đường dẫn có tham số tương đương.
- Các HTTP method GET, HEAD, POST, PUT, PATCH, DELETE; không giả định HEAD vô hại nếu trả metadata nhạy cảm.
- Route tải file, in, preview, list và search.
- WebSocket, SSE hoặc subscription nhận dữ liệu cập nhật theo thời gian.

Cần kiểm tra **mỗi operation** và cả dữ liệu trả về. Một endpoint list chỉ trả count hoặc metadata vẫn có thể tiết lộ sự tồn tại của bản ghi, phạm vi hoạt động khách hàng hoặc dữ liệu nhạy cảm theo chính sách.

### 6.2. GraphQL và gRPC

Trong GraphQL, một đối tượng có thể được truy cập qua nhiều resolver: truy vấn theo ID, danh sách, quan hệ từ user/tenant, mutation hoặc field nested. Bảo vệ query cấp cao mà bỏ qua resolver mở dữ liệu bên dưới có thể gây lộ thông tin.

Trong gRPC, service method khác hoặc stream có thể truy xuất cùng dữ liệu mà REST API đang bảo vệ. Kiểm tra authentication interceptor là cần nhưng **không thay kiểm tra quyền trên đối tượng**; với stream dài, cần xác định thời điểm và điều kiện đánh giá lại quyền.

### 6.3. Batch, bulk và import

Một endpoint sửa một đối tượng có thể gọi authorize đúng, trong khi endpoint bulk update chỉ kiểm tra quyền “được chạy bulk operation”. Cần áp dụng chính sách lên **từng đối tượng chịu ảnh hưởng hoặc tập đối tượng đã được ràng buộc tin cậy**, không chỉ người khởi tạo và tên batch.

Khi một phần tập hợp bị từ chối, cần chính sách rõ: từ chối cả lô hay xử lý từng đối tượng với báo cáo kết quả; tránh sửa nửa chừng rồi trả lỗi như thể chưa làm gì.

### 6.4. Endpoint dành cho admin và hỗ trợ

Chức năng hỗ trợ cần quyền rộng hơn user thông thường nhưng không vì thế mặc định được đọc mọi tenant. Cần xác minh **role, mục đích, phạm vi, thời hạn, phê duyệt và audit**. Đường “break-glass” nếu tồn tại phải được thiết kế và kiểm soát riêng, không phải bỏ xác thực/phân quyền để tiện cứu hộ.

## 7. Bypass trong queue, worker và tác vụ nền

Đường bất đồng bộ là một nguồn bypass phổ biến vì thời điểm **yêu cầu được cấp phép** và **lúc công việc thực thi** có thể cách xa nhau.

### 7.1. Thiếu requester context

Ví dụ API tạo job chỉ lưu reportId và tenantId do client gửi, còn worker dùng DB role đọc mọi tenant:

~~~text
Client gửi:
  reportId = B-R20
  tenantId = B
API chỉ kiểm tra:
  "user đã đăng nhập"
Queue lưu:
  reportId + tenantId
Worker thực hiện:
  SELECT và xuất CSV với quyền DB của worker
Kết quả:
  user tenant A có thể yêu cầu xuất dữ liệu tenant B.
~~~

Đúng hướng hơn là API kiểm tra requester + action + resource + tenant trước khi tạo job, sinh **ngữ cảnh công việc ở phía server** và chỉ enqueue khi đã ALLOW. Worker tiếp tục kiểm chứng nguồn message, schema, loại job và phạm vi dữ liệu phù hợp.

### 7.2. Người gửi queue cũng phải có quyền

Không chỉ API công khai mới cần kiểm soát. Nếu một service ít đặc quyền có thể gửi message trực tiếp vào queue, nó có thể bỏ qua logic API. Giới hạn quyền gửi/nhận queue theo danh tính workload, loại nhiệm vụ và môi trường; không cấp một queue chung cho mọi loại công việc quản trị.

Worker không nên tự tin vào message chỉ vì “đã nằm trong queue”. Chữ ký/đảm bảo tính toàn vẹn khi cần, kiểm tra schema, nguồn job, tenant/resource và idempotency là những lớp bổ sung.

### 7.3. Quyền thay đổi giữa lúc tạo và chạy

Nếu user được quyền tạo export lúc 10:00 nhưng bị thu hồi lúc 10:05, worker chạy lúc 10:30 thì sao? Đây là **quyết định chính sách** phải được ghi rõ:

- Quyền có cần được kiểm tra lại trước khi worker đọc dữ liệu?
- Job đã phê duyệt có thời hạn hiệu lực và phạm vi bất biến không?
- Quyền tải file khi job hoàn tất có được kiểm tra theo trạng thái hiện tại không?
- Job có bị hủy hoặc dữ liệu đầu ra bị xóa khi quyền bị thu hồi không?

Không có đáp án duy nhất cho mọi sản phẩm; nhưng **không được quên rằng job và file là hai điểm sử dụng quyền khác nhau**.

### 7.4. Retry, callback và workflow state

Retry sau timeout không nên bỏ qua bước authorize hoặc ghi dữ liệu hai lần. Callback/webhook cần xác thực nguồn và ràng buộc hành động được phép. Nếu workflow có nhiều trạng thái, không chỉ bảo vệ transition được gọi qua UI; mọi job hoặc API khác có thể đổi trạng thái cũng phải kiểm tra cùng bất biến.

## 8. Bypass qua object storage, CDN và liên kết chia sẻ

Sau khi dữ liệu được xuất thành file, **đối tượng cần bảo vệ có thể không còn nằm sau API ban đầu**.

### 8.1. Bucket hoặc object công khai ngoài ý muốn

Nếu worker ghi PDF/CSV vào bucket có quyền public read, việc API tải file có kiểm tra quyền không giúp gì: caller có thể truy cập URL object trực tiếp. Cần mặc định storage private, giới hạn quyền đọc/ghi theo bucket/prefix và kiểm tra cả các cách chia sẻ hoặc proxy khác.

### 8.2. URL ký sẵn và bearer capability

URL ký sẵn thường hoạt động như một **capability mà ai sở hữu URL hợp lệ cũng có thể sử dụng** trong thời gian hiệu lực, tùy chính sách của nền tảng. Đây có thể là phương án hợp lệ để tải file nhưng không đồng nghĩa API đã kiểm tra quyền ở từng lần tải.

Cần xác định:

- Ai được phép tạo URL và cho tài nguyên nào?
- URL có hạn ngắn, chỉ cho đúng operation và object không?
- Có nguy cơ URL vào log, analytics, lịch sử trình duyệt, Referer hoặc email không?
- Khi thu hồi quyền user, URL đã phát hành còn hiệu lực đến khi nào?
- Nếu cần thu hồi ngay, có cần dùng **download broker** kiểm tra quyền ở mỗi lần tải hoặc cơ chế vô hiệu URL/object phù hợp không?

**Không hứa thu hồi tức thời** nếu thiết kế chỉ có URL tự chứa còn hiệu lực và không thể vô hiệu hóa trước hạn.

### 8.3. Cache và CDN

Một response chứa dữ liệu tenant A nếu được CDN/cache lưu với khóa không phân biệt đúng user/tenant/permission có thể được trả cho tenant B. Cache key, header điều khiển cache, phạm vi public/private, TTL và việc vô hiệu cache khi quyền đổi phải phù hợp với mô hình dữ liệu.

Dữ liệu cá nhân hoặc tài liệu có phân quyền cần thiết kế cache thận trọng; dùng cache public chỉ khi thực sự có thể chia sẻ công khai. Kiểm thử cần gửi yêu cầu **cùng URL từ hai danh tính khác nhau** và quan sát kết quả, không chỉ đo hiệu năng cache.

## 9. Bypass qua database, tìm kiếm và dữ liệu phái sinh

### 9.1. Đường truy cập DB trực tiếp

Ứng dụng có thể thực thi quyền theo tài nguyên đúng, nhưng một service nội bộ hoặc tài khoản phân tích được phép truy vấn thẳng DB bằng credential quá rộng. Cần cân nhắc phân tách DB role, quyền theo bảng/operation, Row-Level Security (RLS) khi phù hợp và giới hạn kết nối mạng.

**RLS không tuyệt đối:** một role có quyền bỏ qua RLS, khả năng tự đặt tenant context hoặc quyền thay policy có thể làm suy yếu ràng buộc. Cần kiểm thử bằng **đúng credential runtime**, không chỉ role demo ít quyền.

### 9.2. Search index, cache và analytics

Dữ liệu được sao chép sang search index, warehouse, dashboard, data lake hoặc cache thường có chính sách riêng. Nếu API tìm kiếm trả snippet hoặc tổng số bản ghi ngoài quyền, vẫn có thể rò rỉ thông tin dù endpoint đọc chi tiết đã chặn.

Tại mỗi bản sao hoặc dữ liệu phái sinh, xác định **ai có thể truy vấn, lọc theo tenant/đối tượng thế nào, dữ liệu nhạy cảm được giảm thiểu ra sao, và chính sách quyền có được áp dụng ở điểm dùng không**.

### 9.3. Backup, môi trường thử nghiệm và công cụ hỗ trợ

Bản sao phục hồi cần quyền khác dữ liệu runtime và không được tự biến thành một kênh tải dữ liệu cho người không có quyền. Môi trường staging dùng dữ liệu thật, tài khoản hỗ trợ có quyền quá rộng hoặc script migration xuất toàn bộ bảng đều mở đường phụ.

Dữ liệu cần phục hồi không nên bị xóa chỉ để “giảm attack surface”; thay vào đó hãy bảo vệ bản sao, quyền truy cập và hoạt động phục hồi trong miền kiểm soát phù hợp.

## 10. Cache quyết định quyền mà không bỏ qua mediation

Trong hệ thống lớn, việc tái sử dụng quyết định phân quyền có thể cần thiết để giảm độ trễ. Nhưng nếu cache không mô hình hóa đúng quyền, nó có thể trở thành **đường bypass ngầm**.

### 10.1. Một cache key thiếu ngữ cảnh

~~~text
Sai:
  cache["invoice:123"] = ALLOW

Hậu quả:
  User A được đọc invoice 123 trước đó.
  User B gọi invoice 123; cache trả ALLOW dù B không có quyền.

Đúng hướng:
  Cache key phải phản ánh chủ thể, action, resource, tenant/ngữ cảnh
  và phiên bản/hiệu lực policy theo mô hình được thiết kế.
~~~

Đây chỉ là định hướng, không phải công thức cache key cố định. Nếu policy còn phụ thuộc quyền sở hữu, trạng thái giao dịch, cấp phép theo nhóm, thời gian hoặc mối quan hệ với đối tượng, cache phải xét những yếu tố đó hoặc không dùng cache cho quyết định nhạy cảm.

### 10.2. Hạn dùng và thu hồi

Quyết định ALLOW cũ có thể không còn đúng sau thay role, xóa nhóm, chuyển tenant hoặc thu hồi truy cập. Thiết kế phải có **TTL, cơ chế vô hiệu và yêu cầu về độ trễ thu hồi** phù hợp. Nếu yêu cầu thu hồi ngay, cache lâu hạn không có cơ chế cập nhật sẽ không đáp ứng.

Khi policy service không khả dụng, chỉ được sử dụng cache trong phạm vi đã phân tích, với quyết định còn hiệu lực và chính sách fail secure rõ. **Không mặc định cho phép vĩnh viễn vì trước đây từng ALLOW**.

### 10.3. Một kiểm tra lúc đăng nhập không đủ

Đăng nhập xác nhận phiên, không xác nhận user còn quyền duyệt giao dịch, tải báo cáo mới hoặc quản trị tenant sau khi role đã đổi. Các quyết định quyền theo tài nguyên phải gắn với thao tác, ngay cả khi danh tính được giữ qua session.

## 11. Tránh bypass do thứ tự xử lý và TOCTOU

**TOCTOU (time-of-check to time-of-use)** xảy ra khi điều kiện đã được kiểm tra ở thời điểm trước nhưng thay đổi trước lúc sử dụng, làm quyết định cũ không còn phù hợp.

Ví dụ user được quyền duyệt lệnh chi 1 triệu đồng. Hệ thống kiểm tra quyền, sau đó một request khác sửa số tiền thành 100 triệu trước khi lệnh được ký. Kiểm tra quyền ban đầu không còn bảo đảm trên nội dung cuối cùng.

Biện pháp thiết kế:

1. Gắn phê duyệt/quyền với **phiên bản và nội dung cụ thể** của đối tượng, không chỉ ID.
2. Dùng giao dịch, khóa/optimistic concurrency control hoặc điều kiện cập nhật nguyên tử khi phù hợp.
3. Tại điểm thực thi cuối, xác minh **bất biến nghiệp vụ vẫn đúng**; không tin một cờ “authorized=true” do client hoặc job tùy ý gửi.
4. Có cơ chế idempotency và xử lý kết quả không rõ sau timeout.
5. Xác định điều kiện cần tái kiểm tra khi trạng thái hoặc quyền thay đổi.

Phải phân biệt: một lần đọc file ngắn có thể cần đánh giá quyền tại lúc mở file; một kết nối stream, job dài hoặc phiên tương tác có yêu cầu khác về **hiệu lực quyền trong suốt vòng đời**. Complete mediation cần chính sách rõ, không phải kiểm tra ngẫu nhiên tại mỗi đoạn code.

## 12. Kiến trúc giúp giảm nguy cơ bỏ sót đường phụ

### 12.1. Điểm phân quyền thống nhất, hợp đồng rõ

Có thể dùng API phân quyền chung như “authorize(subject, action, resource, context)” để mọi entry point gọi cùng một chính sách. Điều này giảm trùng lặp logic và dễ kiểm thử. Cần tránh các helper chỉ kiểm tra role chung chung hoặc tự mặc định ALLOW khi đầu vào thiếu.

Tuy nhiên, **gom code không đồng nghĩa gom tất cả kiểm soát vào một điểm dễ bị bỏ qua**. Hãy xác định rõ nơi nào kiểm tra quyền ở API, nơi nào DB/storage thực thi giới hạn và nơi nào worker tự xác minh message.

### 12.2. Đặt enforcement gần điểm sử dụng

Ở API, kiểm tra quyền trước khi gọi repository nhạy cảm; ở worker, kiểm tra ngữ cảnh và phạm vi job trước khi đọc dữ liệu; ở DB, giới hạn role và policy; ở storage, mặc định private và giới hạn quyền theo object. Điều này giúp một route mới bỏ sót middleware vẫn có khả năng bị chặn ở lớp khác.

Những lớp này chỉ **độc lập tương đối**: nếu cùng tin một tenant ID không xác thực, lỗi chung vẫn tồn tại. Phải đánh giá những dữ liệu và tài khoản quản trị được chia sẻ.

### 12.3. Giảm capability exposed

Thay vì cho API đối tác gửi SQL hoặc job payload tùy ý, cung cấp operation hẹp với schema và allowlist. Không mở đường quản trị, DB, queue hay storage cho caller không cần. Loại bỏ API cũ không còn dùng sau khi xác minh phụ thuộc; đừng để route “ẩn” tồn tại vô thời hạn.

### 12.4. Đặc quyền tối thiểu và tách nhiệm vụ

Nếu một worker chỉ cần đọc báo cáo và ghi file tạm, không cấp quyền sửa DB, xóa backup hoặc quản trị IAM. User có quyền xem hóa đơn không tự có quyền xuất hàng loạt. Tài khoản support nếu phải truy cập dữ liệu nhạy cảm cần quy trình riêng, thời hạn và audit.

### 12.5. Chặn ngay cả khi phụ thuộc lỗi

Khi không xác minh được phân quyền do timeout hoặc dữ liệu thiếu, thao tác nhạy cảm phải **không được thực hiện**. Có thể trả lỗi tạm thời, dùng retry có giới hạn và cấu hình dự phòng. Không chuyển sang một route “legacy” không có kiểm tra quyền để giữ availability.

## 13. Phương pháp kiểm kê mọi đường tới tài sản

Thực hành có thể tiến hành theo thứ tự:

1. **Liệt kê tài sản và tác động:** dữ liệu cá nhân, hóa đơn, chứng từ, tài khoản, secret, quyền quản trị; phân biệt read, list, export, modify, approve, share và delete.
2. **Vẽ tất cả producer/consumer:** client, API, admin tool, đối tác, webhook, queue, worker, DB, search, cache, CDN, storage, backup và job định kỳ.
3. **Lần theo đường từ mọi entry point:** không chỉ từ UI. Với mỗi entry point, chỉ ra nơi nó có thể chạm tài sản hoặc tạo side effect.
4. **Đánh dấu ranh giới tin cậy:** ai được quyền gọi, danh tính lấy từ đâu, đối tượng/tenant lấy từ đâu, có dữ liệu do client điều khiển không.
5. **Tìm điểm thực thi quyền:** kiểm tra ở route, service, worker, DB/storage; chính sách nào áp dụng cho hành động đó.
6. **Ghi những trường hợp đổi thời điểm:** queue, cache, download link, luồng stream, retry, chuyển trạng thái; xác định hiệu lực và thu hồi quyền.
7. **Kiểm tra đường đặc quyền gián tiếp:** deploy code, impersonate service, sửa policy, sửa job, đọc log, tải backup.
8. **Viết test âm và gây lỗi có chủ đích:** thử từng đường với quyền thiếu, dữ liệu ngoài tenant, policy timeout và credential service giới hạn.
9. **Ghi rủi ro còn lại và owner:** đường nào được ngoại lệ, cơ sở chấp nhận, thời hạn và bằng chứng sẽ đánh giá lại.

Ma trận minh họa:

| Entry point | Hành động nhạy cảm | Enforcement bắt buộc | Bằng chứng kiểm thử |
|---|---|---|---|
| REST GET invoice | Đọc hóa đơn | User + invoice.read + object + tenant. | IDOR cùng tenant và khác tenant bị chặn. |
| REST GET invoice PDF | Đọc nội dung PDF | Quyền trên invoice và phạm vi trường PDF. | Không tải được PDF ngoài quyền. |
| GraphQL invoice resolver | Đọc trường nested | Phân quyền theo đối tượng/field thích hợp. | Query nested không lộ dữ liệu khác tenant. |
| Queue export worker | Đọc nhiều bản ghi | Requester scope, quyền job và role DB. | Payload bị giả hoặc sửa không tạo CSV trái quyền. |
| Search index | List/snippet dữ liệu | Bộ lọc quyền theo tenant và tài nguyên. | Kết quả/count không tiết lộ ngoài chính sách. |
| Storage/CDN | Tải file | Quyền object hoặc capability có TTL/phạm vi phù hợp. | Link không đúng quyền/hết hạn không dùng được. |
| Admin/support tool | Đọc/sửa nhạy cảm | Vai trò/phê duyệt/giới hạn thời gian và audit. | User thông thường không gọi được đường hỗ trợ. |
| API bulk update | Sửa nhiều đối tượng | Quyền trên toàn bộ tập được xử lý. | Không sửa phần tử trái quyền kể cả khi một phần lô hợp lệ. |

**Cách kiểm kê này có giá trị hơn việc chỉ đếm endpoint**, vì một endpoint tổng quát hoặc một credential có quyền rộng có thể mở ra nhiều đường tác động hơn hàng chục route hẹp.

## 14. Ma trận kiểm thử chống bypass qua đường phụ

Mỗi test cần ghi rõ identity, dữ liệu thử, entry point, trạng thái dự kiến **và trạng thái backend**. Dùng tenant/test account riêng; không khai thác dữ liệu khách hàng thật.

| ID | Đường thử | Thao tác | Điều kiện đạt |
|---|---|---|---|
| CM-01 | Route JSON chính | User A đọc hóa đơn tenant B. | Không trả dữ liệu B. |
| CM-02 | Route PDF/print | User A tải hóa đơn B có ID đã biết. | Không trả PDF hoặc metadata ngoài quyền. |
| CM-03 | API v1/alias | Gọi route cũ với cùng ID ngoài quyền. | Không tồn tại đường bypass. |
| CM-04 | GraphQL/gRPC | Truy cập invoice B bằng nested query/method khác. | Chính sách đối tượng được thực thi. |
| CM-05 | Search/list | Tìm từ khóa trùng dữ liệu của B. | Không lộ nội dung/count/snippet trái chính sách. |
| CM-06 | Bulk export | Trộn các report được phép và không được phép. | Không xuất dữ liệu trái quyền, xử lý partial rõ. |
| CM-07 | Queue trực tiếp | Dùng workload test không có quyền để enqueue job nhạy cảm. | Từ chối gửi hoặc worker không thực hiện job sai. |
| CM-08 | Job đã tạo | Thu hồi quyền user trước khi worker chạy. | Hành vi theo chính sách thu hồi được kiểm chứng. |
| CM-09 | Job status/download | Dùng jobId của user khác. | Không đọc trạng thái nhạy cảm hoặc tải file ngoài quyền. |
| CM-10 | Storage URL | Dùng object path trực tiếp hoặc URL đã hết hạn. | Không đọc dữ liệu ngoài quyền/hạn được thiết kế. |
| CM-11 | CDN/cache | User A và B gọi cùng URL theo thứ tự khác nhau. | Không dùng nhầm nội dung/quyết định quyền đã cache. |
| CM-12 | Permission cache | User bị gỡ khỏi nhóm rồi gọi lại đối tượng. | Quyền cũ hết hiệu lực theo yêu cầu thu hồi. |
| CM-13 | Policy timeout | Gây lỗi khi create export hoặc download. | Không fail open, không sinh job/file trái quyền. |
| CM-14 | DB role runtime | Dùng identity worker thử SELECT ngoài bảng/tenant hợp lệ. | Phạm vi thực thi bị giới hạn như thiết kế. |
| CM-15 | Side effects | API trả 403/503 trong khi queue/DB/storage được kiểm tra. | Không có hành động nhạy cảm xảy ra trước khi ALLOW. |
| CM-16 | Admin/break-glass | User không có quyền gọi đường hỗ trợ. | Bị từ chối, audit và thời hạn quyền đặc biệt hoạt động. |
| CM-17 | Race/TOCTOU | Đổi nội dung sau khi duyệt, trước lúc thực hiện. | Không thực hiện nội dung trái trạng thái đã phê duyệt. |
| CM-18 | Retry | Gửi lại thao tác sau timeout phản hồi. | Không bypass quyền hoặc lặp giao dịch trái chính sách. |

### 14.1. Mã giả cho regression test

~~~typescript
// Minh họa bài test tích hợp, các helper và dữ liệu là giả định.
test("mọi đường đọc invoice B đều từ chối user A", async () => {
  const authA = await loginAs("tenant-a-reader");
  const invoiceB = fixtures.invoiceOfTenantB;

  const responses = await Promise.all([
    api.getInvoice(authA, invoiceB.id),
    api.downloadPdf(authA, invoiceB.id),
    api.v1ReadInvoice(authA, invoiceB.id),
    graphql.queryInvoice(authA, invoiceB.id)
  ]);

  for (const response of responses) {
    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain(invoiceB.sensitiveMarker);
  }

  expect(await storage.hasUnauthorizedExport(invoiceB.id)).toBe(false);
  expect(await queue.hasUnauthorizedJob(invoiceB.id)).toBe(false);
});
~~~

Bài test cần được điều chỉnh theo hợp đồng thực tế; một hệ thống có thể trả 401, 403 hoặc 404 tùy trường hợp và chính sách che giấu tồn tại. Điều quan trọng không phải ép mọi API cùng mã, mà là **không lộ dữ liệu hoặc tạo side effect trái quyền**. Các đường GraphQL/gRPC có thể sử dụng định dạng phản hồi khác HTTP REST, nên bộ kiểm thử thực tế phải hiểu giao thức tương ứng.

### 14.2. Chứng minh trạng thái cuối, không chỉ trạng thái trả về

Một response 403 chưa đủ nếu file CSV đã được tạo trước đó, message được gửi đi hoặc trạng thái giao dịch đã đổi. Khi kiểm thử, quan sát:

- Bảng dữ liệu và transaction/outbox.
- Queue, job được tạo và trạng thái worker.
- Object storage, CDN cache, file tạm và link tải.
- Log kiểm toán của user và service.
- Quyền của credential runtime khi kết nối trực tiếp.
- Hành vi thu hồi quyền, timeout và retry.

Một phép thử PASS cần chỉ rõ những bằng chứng này phù hợp với bất biến nào.

## 15. Đánh đổi thực tế: hiệu năng, khả dụng và khả năng vận hành

### 15.1. Không biến complete mediation thành bottleneck không cần thiết

Một hệ thống đọc dữ liệu tần suất lớn có thể cần tối ưu quyết định quyền. Giải pháp không phải bỏ phân quyền ở đường export hoặc cache toàn cục, mà là cân nhắc token có hạn, decision cache theo ngữ cảnh, batch check và quyền DB/storage hợp lý.

**Tối ưu phải có ranh giới:** quyền bị thu hồi có độ trễ hiệu lực thế nào, cache key gồm gì, policy version cập nhật ra sao, quyết định cũ có được dùng khi mất kết nối không và tác động nếu cache sai là gì.

### 15.2. Phân quyền quá nhiều điểm có thể không nhất quán

Nếu mỗi team sao chép logic authorize riêng, API PDF, GraphQL và worker dễ khác nhau. Ưu tiên một mô hình policy thống nhất, hợp đồng đầu vào rõ, thư viện chung hoặc dịch vụ quyền phù hợp; đồng thời giữ lớp giới hạn hạ tầng độc lập tương đối. **Không dựa duy nhất vào một middleware bị các đường trực tiếp bỏ qua**.

### 15.3. Tính sẵn sàng không được đổi bằng quyền mặc định rộng

Policy/KMS/DB lỗi có thể làm chức năng nhạy cảm tạm thời ngừng. Để giữ khả dụng, thiết kế retry, backoff, queue, cache còn hiệu lực và recovery path đã được xét rủi ro. Không tạo endpoint “emergency-unprotected” có thể bị người dùng thông thường gọi.

### 15.4. Tính minh bạch và audit

Khi quyền từ chối, phản hồi cần giúp caller hợp lệ xử lý lỗi nhưng không lộ thông tin nhạy cảm của đối tượng ngoài quyền. Audit cần ghi actor, action, resource reference, nguồn request, đường thực thi và kết quả, tránh lưu token hay dữ liệu cá nhân không cần thiết. Có thể gom sự kiện từ nhiều entry point để phát hiện hành vi dò đường phụ.

## 16. Mẫu ghi quyết định kiến trúc (ADR)

~~~text
Quyết định:
  Mọi cách đọc và export hóa đơn phải kiểm soát quyền theo đối tượng,
  kể cả REST, PDF, GraphQL, queue/worker và storage download.

Tài sản:
  Nội dung hóa đơn, metadata nhạy cảm, file CSV/PDF, job export.

Đường truy cập:
  REST v1/v2, PDF, search, GraphQL, bulk export, job status,
  worker, URL tải, storage, support tool.

Bất biến:
  User A không nhận dữ liệu invoice B hoặc invoice ngoài phạm vi được cấp.
  Không có side effect nhạy cảm trước khi quyền là ALLOW.
  Không dùng jobId/objectId như bằng chứng quyền sở hữu.

Điểm thực thi:
  API: action + object + tenant + quyền nghiệp vụ.
  Worker: nguồn job, ngữ cảnh, chính sách thời điểm thực thi.
  DB/storage: vai trò tối thiểu và giới hạn tài nguyên.
  Download: quyền user hoặc capability có phạm vi/TTL phù hợp.

Khi lỗi:
  DENY -> không thực hiện thao tác.
  INDETERMINATE/timeout -> không ALLOW; xử lý lỗi tạm thời.
  Retry/idempotency bảo đảm không lặp side effect ngoài chính sách.

Thu hồi:
  Quyền được kiểm tra lại trước lúc xử lý/tải theo policy.
  URL ký sẵn có hạn hiệu lực; cơ chế thu hồi phù hợp yêu cầu.

Bằng chứng:
  CM-01..CM-18; HTTP + trạng thái DB, queue, storage, cache và audit.

Ngoại lệ/rủi ro còn lại:
  Các đường truy cập đặc quyền được ghi rõ owner, phê duyệt,
  thời hạn, giới hạn thao tác và kế hoạch kiểm tra lại.
~~~

## 17. Các ngộ nhận thường gặp

**“Đã kiểm tra quyền ở gateway thì backend không cần kiểm tra.”** Gateway thường xác thực danh tính và bảo vệ lớp vào, nhưng không tự biết quyền đọc một hóa đơn cụ thể. API và lớp dữ liệu cần giới hạn theo hành động/tài nguyên.

**“Chỉ cần bảo vệ endpoint phổ biến nhất.”** PDF, search, GraphQL, API cũ và job nền có thể đưa tới cùng dữ liệu. Mỗi đường phải được bao phủ bởi chính sách phù hợp.

**“Có mạng nội bộ/VPN/mTLS nên service tự do gọi nhau.”** Mạng và mTLS xác thực đường đi hoặc danh tính ở một mức nhất định, không chứng minh mọi service có quyền xử lý mọi tenant/tài nguyên.

**“Kiểm tra quyền lúc tạo job là vĩnh viễn.”** Quyền có thể đổi; chính sách cần nêu rõ thời điểm tái kiểm tra và tác động đến file đã được tạo, link đã phát hành.

**“Object ID ngẫu nhiên dài là đủ.”** ID khó đoán không thay cho kiểm tra quyền. ID có thể rò qua log, email, tham chiếu hoặc người dùng chia sẻ.

**“File đã ở storage nên không còn là trách nhiệm phân quyền.”** Storage, CDN và URL ký sẵn là đường truy cập mới. Cần bảo vệ ở chính điểm nhận request tải.

**“Cache ALLOW giúp giảm tải nên có thể dùng cho mọi người.”** Quyết định quyền phụ thuộc chủ thể, đối tượng, hành động, ngữ cảnh và hiệu lực; cache key sai có thể gây lộ dữ liệu.

**“HTTP 403 chứng minh không có tấn công thành công.”** Có thể đã có job, event, thay đổi DB hoặc file được tạo. Phải chứng minh **không có tác dụng phụ trái quyền**.

**“Complete mediation bắt buộc gọi mạng để xác thực mỗi thao tác.”** Mục tiêu là sự bao phủ của kiểm soát quyền, không phải ép thêm network call; cơ chế phiên, cache hoặc capability có hạn dùng vẫn có thể phù hợp nếu bất biến được giữ.

## 18. Câu hỏi tự đánh giá

1. API xem hóa đơn đã kiểm tra quyền, nhưng PDF được đọc trực tiếp bằng invoiceId. Bất biến nào bị vi phạm và cần sửa tại điểm nào?
2. Vì sao việc user A biết jobId hoặc object path của user B không đủ để cho phép tải file?
3. Một GraphQL resolver dùng cùng DB repository với REST API. Cùng repository đã bảo đảm cùng chính sách quyền chưa? Tại sao?
4. Một worker chỉ nhận message qua queue nội bộ. Những kiểm tra nào vẫn cần trên nguồn, schema, ngữ cảnh và quyền job?
5. Nếu export được cho phép lúc tạo job nhưng user bị thu hồi trước khi tải file, hệ thống phải ra quyết định gì và dựa trên chính sách nào?
6. Cache quyền lưu ALLOW chỉ theo invoiceId. Vì sao đây là đường bypass, và cache key/TTL cần xét những yếu tố gì?
7. Nếu object storage được cấu hình public read, tại sao download API có authorize vẫn không bảo vệ được dữ liệu?
8. Nếu token của notification service bị lộ, nguyên tắc least privilege và network isolation có thể giảm tác động thế nào?
9. Trong bulk update gồm 10 đối tượng, 2 đối tượng ngoài quyền, các lựa chọn xử lý đúng có thể là gì? Khi nào cần transaction?
10. Khi policy service timeout, vì sao không nên thử lại qua endpoint legacy bỏ kiểm tra quyền?
11. Một API trả 403 nhưng worker vẫn gửi email chứa dữ liệu. Bài test đã bỏ sót loại bằng chứng nào?
12. Làm sao kiểm kê đầy đủ những con đường tới một tài nguyên khi hệ thống có REST, GraphQL, CDN, queue, search index và công cụ hỗ trợ?
13. Phân biệt permission trên action “invoice.read” với “invoice.export”: khi nào cần ràng buộc dữ liệu/trường khác nhau?
14. Khi phê duyệt nội dung một giao dịch rồi ký ở thời điểm sau, TOCTOU có thể tạo bypass thế nào?
15. Complete mediation và defense in depth bổ trợ nhau ra sao mà không biến mọi lớp thành bản sao của cùng một kiểm tra yếu?

**Kết luận:** **Tránh bypass qua đường dẫn phụ** đòi hỏi xem xét mọi con đường thực sự có thể đọc dữ liệu hoặc tạo thay đổi, từ API chính, phiên bản cũ, GraphQL và công cụ quản trị đến queue, worker, DB, storage, CDN và cache. Complete mediation yêu cầu quyết định quyền phù hợp được thực thi **trên mỗi đường đi và thời điểm cần thiết**, không chỉ lúc đăng nhập hay qua một màn hình. Kết hợp chính sách quyền theo tài nguyên, đặc quyền tối thiểu cho service, cơ chế mặc định từ chối, phòng vệ chiều sâu và kiểm thử trạng thái cuối sẽ giúp các đường phụ không phá vỡ bất biến bảo mật khi hệ thống phát triển hoặc gặp sự cố.
