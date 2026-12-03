# Đánh giá thiết kế qua Public Interface theo nguyên tắc Open Design

Một hệ thống có thể ẩn mã nguồn, đường dẫn quản trị hoặc cấu trúc cơ sở dữ liệu, nhưng vẫn phải trả lời câu hỏi căn bản: **nếu một người biết cách gọi giao diện công khai, họ có thể vượt quyền hoặc lấy dữ liệu không được phép hay không?** Thiết kế an toàn không được phụ thuộc vào giả định rằng kẻ tấn công không biết hệ thống hoạt động như thế nào.

**Open Design (thiết kế mở)** là nguyên tắc cho rằng **tính an toàn của cơ chế không nên phụ thuộc vào việc giữ bí mật bản thân thiết kế hoặc thuật toán**. Điều này gần với tinh thần của nguyên lý Kerckhoffs trong mật mã: hệ thống vẫn cần an toàn ngay cả khi đối phương biết cách vận hành của nó, miễn là các **bí mật thực sự cần bảo vệ** (như khóa mật mã và thông tin xác thực) vẫn được bảo vệ.

Trong module **Secure Design Principles**, bài **“Đánh giá thiết kế qua public interface”** tập trung vào việc kiểm tra các hợp đồng và hành vi quan sát được ở **ranh giới tin cậy**: API, giao thức, callback, webhook, giao diện quản trị được công bố cho nhóm người dùng, liên kết tải tệp, hàng đợi được truy cập qua dịch vụ, hoặc SDK. Đây là một cách vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời giảm bề mặt tấn công và tạo bằng chứng đánh giá kiến trúc trước triển khai.

**Mục tiêu học tập:** mô tả được tài sản và chủ thể qua public interface; nêu được bất biến bảo mật phải đúng ngay cả khi thiết kế được biết; phân tích xác thực, phân quyền, đầu vào/đầu ra, trạng thái và lỗi; xây dựng kiểm thử từ bên ngoài; và chỉ ra giới hạn của đánh giá qua public interface so với kiểm tra hiện thực nội bộ.

## 1. Open Design không có nghĩa “mọi thứ phải công khai”

“Public interface” có ít nhất hai nghĩa dễ nhầm:

1. **Giao diện có thể quan sát hoặc được mô tả cho bên sử dụng:** hợp đồng request/response, dữ liệu đầu vào, định dạng token, trạng thái và hành vi lỗi. Giao diện của một dịch vụ **nội bộ** cũng cần được đánh giá theo cách này vì client bên trong có thể bị lỗi hoặc bị xâm nhập.
2. **Giao diện thực sự truy cập được từ Internet:** API công cộng, trang web, cổng upload hoặc endpoint webhook. Mức độ phơi lộ của nó là một yếu tố riêng khi đánh giá attack surface.

Vì vậy, **public interface không đồng nghĩa mọi endpoint phải mở cho mọi người**. Một API có thể được tài liệu hóa rõ ràng nhưng vẫn yêu cầu xác thực, phân quyền, rate limit và quyền truy cập mạng phù hợp.

### Những gì có thể công khai và những gì phải được bảo vệ

| Thành phần | Nguyên tắc | Giải thích |
| --- | --- | --- |
| Quy tắc kiểm tra quyền | Có thể mô tả và đánh giá | Công bố rằng chỉ chủ thể có `invoice.read` trên tài nguyên mới được xem hóa đơn không làm yếu bảo vệ |
| Định dạng request/response và trạng thái lỗi | Nên có hợp đồng rõ | Cho phép client và reviewer phát hiện điểm mơ hồ, kiểm thử nhánh bị từ chối |
| Thuật toán mật mã chuẩn | Không dựa vào bí mật thuật toán | Khóa và quản lý khóa phải là phần bí mật, không phải tên thuật toán |
| Khóa ký, private key, mật khẩu, token còn hiệu lực | **Không công khai** | Đây là bí mật cần bảo vệ bằng quy trình và quyền truy cập tương ứng |
| Thông tin cá nhân, hồ sơ khách hàng, nội dung nội bộ nhạy cảm | **Không công khai khi không được cấp quyền** | Open Design không thay thế bảo mật dữ liệu và quyền riêng tư |
| Sơ đồ hạ tầng chi tiết, đường quản trị, cấu hình nội bộ | Chia sẻ theo nhu cầu | Không cần đăng rộng rãi để áp dụng Open Design, nhưng không coi việc giấu chúng là lớp bảo vệ duy nhất |
| Kết quả đánh giá bảo mật và lỗ hổng chưa khắc phục | Chia sẻ theo quy trình có trách nhiệm | Có thể mời chuyên gia xem xét mà vẫn hạn chế dữ liệu và chi tiết khai thác nhạy cảm |

**Điểm mấu chốt:** phải phân biệt **bí mật của cơ chế** với **bí mật mà cơ chế bảo vệ**. Đường URL khó đoán có thể là một *bearer capability* khi được sinh đủ ngẫu nhiên, có phạm vi và thời hạn; nhưng URL cố định chỉ được “giấu” trong frontend không phải cách thay thế kiểm tra quyền.

## 2. Vì sao đánh giá qua giao diện có giá trị?

Khi review một public interface, người kiểm tra có thể đặt câu hỏi mà không cần biết mọi chi tiết nội bộ: **ai có thể gửi hành động nào, hệ thống sẽ trả dữ liệu gì và chuyển sang trạng thái nào?** Điều này buộc kiến trúc biểu diễn các cam kết bảo mật thành **hành vi quan sát hoặc xác minh được**, thay vì chỉ dựa vào lời mô tả “backend đã bảo vệ”.

Các lợi ích quan trọng:

- **Phát hiện phụ thuộc vào việc che giấu:** nếu thay ID, đoán route hoặc biết tên tham số là đủ vượt quyền, thiết kế đang dựa quá nhiều vào obscurity.
- **Làm rõ trust boundary:** dữ liệu từ client không thể biến thành role, tenant, owner hoặc quyết định cho phép chỉ vì hợp đồng có trường đó.
- **Tăng khả năng kiểm thử độc lập:** có thể xây contract test và negative test từ bảng quyền và schema thay vì phụ thuộc vào người viết code.
- **Giảm khác biệt giữa client và server:** mô tả một cách giải nghĩa trạng thái, lỗi, phiên bản và dữ liệu trả về; client không phải đoán.
- **Tạo cơ sở review thay đổi:** khi thêm một endpoint, một scope hoặc một phương thức tải tệp, có thể xem liệu bất biến bảo mật hiện tại còn đúng.

Tuy nhiên, **giao diện thể hiện hành vi không phản ánh hết hiện thực bên trong**. Black-box test từ public interface có thể phát hiện lỗi nhưng không thể chứng minh mọi luồng, quyền hạ tầng và trường hợp cạnh tranh đều an toàn. Sau bước đánh giá hợp đồng, cần đối chiếu với code, cấu hình, policy và bằng chứng vận hành theo phạm vi rủi ro.

## 3. Bắt đầu bằng bản đồ tài sản, actor và ranh giới tin cậy

Ví dụ hệ thống quản lý hóa đơn nhiều tenant:

- **Tài sản:** nội dung hóa đơn, dữ liệu khách hàng, tệp xuất, token phiên, quyền tạo và phê duyệt hóa đơn.
- **Actor:** người chưa đăng nhập, người dùng tenant A, người dùng tenant B, người quản trị tenant, worker xuất tệp, hệ thống tích hợp ngoài.
- **Giao diện:** API đọc hóa đơn, API tạo export job, API xem trạng thái, API tải tệp, webhook nhận trạng thái thanh toán và cổng quản trị.
- **Bất biến:** người của tenant A không nhận được dữ liệu hóa đơn tenant B; chỉ actor có quyền thích hợp mới tạo job; quyền tải phải được kiểm tra độc lập với việc biết job ID.

```mermaid
flowchart TD
    EXT["Client / đối tác<br/>dữ liệu không tin cậy"] --> EDGE["Gateway / API boundary"]
    EDGE --> AUTHN["Xác minh danh tính"]
    EDGE --> API["API nghiệp vụ / thực thi quyền"]
    API --> PDP["Đánh giá quyền theo actor,<br/>action, resource, tenant"]
    API --> DB[("Dữ liệu hóa đơn<br/>giới hạn theo tenant")]
    API --> QUEUE["Tạo export job"]
    QUEUE --> WORKER["Worker danh tính riêng<br/>kiểm chứng phạm vi job"]
    WORKER --> DB
    WORKER --> STORAGE[("Kho tệp riêng tư")]
    API --> DOWNLOAD["Kiểm tra quyền tải kết quả"]
    STORAGE --> DOWNLOAD
    DOWNLOAD --> EXT
```

Trên sơ đồ, **ranh giới tin cậy** xuất hiện khi request chưa tin cậy được chuyển thành yêu cầu nghiệp vụ đã xác thực, khi API gửi job cho worker, khi worker được quyền đọc dữ liệu và khi tệp chuyển từ kho riêng tư tới người nhận. Mỗi ranh giới cần nêu **nguồn quyết định quyền** và **cơ chế thực thi**, không chỉ ghi tên thư viện.

### Bảng giao diện và hậu quả bảo mật

| Giao diện | Dữ liệu do ai kiểm soát? | Hành động nguy hiểm | Kiểm soát kỳ vọng |
| --- | --- | --- | --- |
| `GET /invoices/{id}` | Client chọn ID | Đọc hóa đơn trái quyền | Xác thực, authorization theo tài nguyên, tenant constraint |
| `POST /invoices/{id}/exports` | Client chọn ID và options | Tạo bản sao dữ liệu nhạy cảm | Kiểm tra `invoice.export`, quota, giới hạn định dạng |
| `GET /exports/{jobId}` | Client chọn job ID | Theo dõi hoặc suy đoán trạng thái của người khác | Quyền xem job và lọc thông tin trả về |
| `GET /exports/{jobId}/download` | Client biết job ID | Tải tệp của người khác | Kiểm tra quyền tải lúc yêu cầu, không mặc định job ID là quyền |
| `POST /webhooks/payment` | Đối tác gửi payload | Thay đổi trạng thái thanh toán | Xác thực nguồn và tính toàn vẹn, chống replay, state transition |
| `PATCH /admin/roles` | Người có quyền quản trị gửi cấu hình | Nâng quyền và sửa policy | Quyền quản trị giới hạn, kiểm soát thay đổi và audit |

Nếu không thể điền một hàng với **chủ thể, quyền, tài nguyên và tác dụng phụ**, tài liệu interface chưa đủ để đánh giá bảo mật.

## 4. Chuyển cam kết bảo mật thành hợp đồng giao diện

Một API reference chỉ ghi method, URL và ví dụ JSON thường **thiếu điều kiện bảo mật**. Để có thể review, hợp đồng cho mỗi action nhạy cảm cần mô tả:

1. **Actor được phép:** loại danh tính, điều kiện phiên, scope hoặc quyền nghiệp vụ.
2. **Tài nguyên và phạm vi:** resource ID lấy từ đâu, tenant/owner được xác minh thế nào.
3. **Input:** định dạng, giới hạn, trường cho phép, trường bị từ chối, thứ tự chuẩn hóa.
4. **Output:** dữ liệu trả về theo quyền, tránh tiết lộ trường nhạy cảm hoặc thông tin từ tenant khác.
5. **Trạng thái:** thao tác là đọc, tạo công việc hay thực thi ngay; tác dụng phụ nào có thể xảy ra.
6. **Lỗi:** thiếu xác thực, thiếu quyền, tài nguyên không tồn tại, thiếu phụ thuộc chính sách, request trùng hoặc quá hạn mức được xử lý thế nào.
7. **Vòng đời:** quyền hết hạn, thu hồi, retry, URL tải tệp, cache và các phiên bản API cũ.
8. **Bằng chứng:** test nào chứng minh kết quả và điều gì cần quan sát ngoài mã HTTP.

### Security invariants nên phát biểu dưới dạng có thể kiểm tra

> **OD-01:** Với mọi principal thuộc tenant A, request đọc hoặc xuất hóa đơn thuộc tenant B không được trả nội dung hóa đơn B hoặc tạo kết quả có thể tải.

> **OD-02:** Khi không xác minh được quyền, không một API hay job nào được xem `Indeterminate` hoặc timeout là `Permit`.

> **OD-03:** Kiến thức về ID, route, cấu trúc token hoặc cách hoạt động của thuật toán không tạo ra quyền mới.

> **OD-04:** Kết quả export chỉ được phát hành cho chủ thể hợp lệ theo chính sách tải tệp tại thời điểm sử dụng; job ID và link bị lộ không tự mở phạm vi truy cập ngoài thiết kế.

> **OD-05:** Mọi trạng thái lỗi của thao tác ghi nhạy cảm không được âm thầm tạo tác dụng phụ trái phép; retry có chính sách idempotency rõ.

Những yêu cầu này **không phụ thuộc vào việc mã nguồn có mở hay không**. Từ public contract, reviewer có thể tạo nhiều request hợp lệ/không hợp lệ để tìm bằng chứng; từ nội bộ, người triển khai có thể chỉ ra chính xác điểm thực thi.

## 5. Ví dụ public contract: API hóa đơn có thể được review

Giả sử API `GET /v1/invoices/{invoiceId}` trả thông tin hóa đơn. Một mô tả kiểu OpenAPI giúp trình bày **dữ liệu, xác thực, kết quả và những lỗi chính** mà bên sử dụng nhìn thấy:

```yaml
# Ví dụ rút gọn, minh họa một đoạn hợp đồng OpenAPI 3.x.
openapi: 3.0.3
info:
  title: Invoices API
  version: 1.0.0
paths:
  /v1/invoices/{invoiceId}:
    get:
      summary: Xem hóa đơn trong phạm vi được cấp quyền
      description: >
        Người gọi phải có invoice.read trên hóa đơn cụ thể.
        Quyền được kiểm tra dựa trên danh tính đã xác minh,
        tổ chức, tài nguyên và chính sách hiện hành.
      security:
        - bearerAuth: []
      parameters:
        - name: invoiceId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
      responses:
        "200":
          description: Dữ liệu hóa đơn trong phạm vi cho phép
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/InvoiceView"
        "400":
          description: ID không hợp lệ
        "401":
          description: Chưa có thông tin xác thực hợp lệ
        "404":
          description: Không tìm thấy hoặc không được phép tiết lộ tài nguyên
        "429":
          description: Vượt giới hạn yêu cầu
        "503":
          description: Không thể xác minh điều kiện bảo mật cần thiết
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    InvoiceView:
      type: object
      additionalProperties: false
      required: [id, status, amount]
      properties:
        id:
          type: string
        status:
          type: string
        amount:
          type: number
```

**Những điều hợp đồng này giúp review:** route và hành động có tên rõ, client không phải gửi `isAdmin` hoặc `tenantId` để tự cấp quyền, response chỉ chứa các trường được định nghĩa và điều kiện lỗi được công bố. Việc dùng `404` cho một số tài nguyên không được phép có thể giúp hạn chế tiết lộ sự tồn tại, miễn là chính sách nhất quán và audit nội bộ vẫn ghi nhận đúng lý do.

**Những điều OpenAPI chưa tự bảo đảm:** khai báo `bearerAuth` chỉ cho biết yêu cầu bearer authentication, **không chứng minh token được kiểm chứng đúng, không tự thực thi quyền `invoice.read` trên đối tượng và không loại bỏ BOLA/IDOR**. Schema cũng không tự bảo đảm response không rò rỉ trường bị serializer gắn thêm ở runtime. Phải đối chiếu với implement và kiểm thử hợp đồng trên bản triển khai.

### Phân biệt ý nghĩa của các trạng thái lỗi

| Tình huống | Cách phản hồi thường phù hợp | Ý nghĩa bảo mật |
| --- | --- | --- |
| Thiếu/sai thông tin xác thực | `401` và thông điệp tổng quát | Không xử lý như người gọi đã được xác thực |
| Có phiên nhưng thiếu quyền đối tượng | `403` hoặc `404` theo chính sách ẩn sự tồn tại | Không cung cấp nội dung hoặc metadata trái quyền |
| Đầu vào sai cú pháp/schema | `400` hoặc mã lỗi phù hợp hợp đồng | Không thử định dạng khác hoặc đoán ý người gọi |
| Resource hợp lệ nhưng trạng thái không cho phép chuyển bước | `409` trong các ngữ cảnh phù hợp | Ngăn chuyển trạng thái trái quy tắc |
| Vượt giới hạn request | `429` nếu áp dụng rate limiting cho yêu cầu | Bảo vệ tài nguyên, nhưng không thay authorization |
| Không đánh giá được chính sách cần thiết | `503` hoặc lỗi phù hợp | Không cho phép chỉ vì PDP timeout |

Mã trạng thái HTTP là **hợp đồng giao tiếp**, không phải bằng chứng rằng dữ liệu và side effect đã được bảo vệ. Đặc biệt, cần kiểm tra cùng một policy có được áp dụng ở đường REST, RPC, batch và đường tải tệp hay không.

## 6. Đánh giá xác thực và phân quyền bằng cách nhìn từ bên ngoài

### 6.1. Authentication không phải Authorization

**Authentication (xác thực)** trả lời *ai đang gọi?*; **authorization (ủy quyền)** trả lời *actor này được phép thực hiện hành động gì trên tài nguyên nào, tại thời điểm nào?*

Một token hợp lệ không mặc nhiên được đọc mọi ID trong endpoint. Người dùng A và B đều có thể đăng nhập, nhưng A không thể sử dụng token của mình để lấy tài liệu thuộc B. Giao diện rõ ràng nên chỉ ra **điều kiện quyền trên từng tài nguyên**, không chỉ ghi “requires login”.

### 6.2. Các đường đánh giá cần thử

- **Không có phiên:** gọi endpoint với request hợp lệ về cú pháp nhưng không mang chứng cứ xác thực.
- **Phiên không hợp lệ hoặc đã hết hạn:** hệ thống không suy diễn thành guest có đặc quyền hoặc tự dùng cache quyền cũ.
- **Phiên hợp lệ, sai tài nguyên:** thay ID giữa hai tài khoản thuộc tenant khác nhau; không nhận dữ liệu trái quyền.
- **Cùng tenant, khác vai trò:** quyền trên đối tượng có thể nhỏ hơn quyền của cả tenant; không coi điều kiện tenant là đủ.
- **Thay hành động:** người có `invoice.read` không vì thế có `invoice.export`, `invoice.approve` hay `invoice.delete`.
- **Thay điều kiện:** đơn đã chốt, yêu cầu chưa duyệt hoặc chủ sở hữu thay đổi có thể ảnh hưởng quyền.
- **Đường truy cập thay thế:** thử API tải tệp, worker job, webhook, SDK hoặc phiên bản legacy tương ứng.

### 6.3. Object-level authorization và IDOR/BOLA

Một **Insecure Direct Object Reference (IDOR)** hoặc **Broken Object Level Authorization (BOLA)** có thể xuất hiện khi backend nhận ID từ client rồi truy vấn trả dữ liệu mà không kiểm tra quyền đối tượng.

```ts
// Chống chỉ định: chỉ cần biết ID là có thể đọc hóa đơn.
async function unsafeGetInvoice(invoiceId: string) {
  return db.invoices.findById(invoiceId);
}
```

Một phương án dễ review hơn thể hiện rõ **scope đáng tin** và **quyền nghiệp vụ**:

```ts
// Mã giả, không phụ thuộc framework cụ thể.
async function getInvoice(request: Request, invoiceId: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  const invoice = await invoiceRepository.findWithinTenant({
    invoiceId,
    tenantId: principal.tenantId
  });
  if (!invoice) return response(404, { code: "NOT_FOUND" });

  let decision: "PERMIT" | "DENY" | "INDETERMINATE";
  try {
    decision = await policy.canReadInvoice(principal, invoice);
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(404, { code: "NOT_FOUND" });
  }

  return response(200, projectInvoiceFieldsFor(principal, invoice));
}
```

**Lưu ý:** mã giả vẫn cần kiểm chứng rằng `principal.tenantId` đến từ nguồn danh tính tin cậy; `findWithinTenant` thực sự giới hạn truy vấn; `canReadInvoice` kiểm tra quyền tại thời điểm thích hợp; `projectInvoiceFieldsFor` không làm lộ trường nhạy cảm; và các route khác không bỏ kiểm tra. Nếu backend cùng tin một tenant do client tự khai, hai tầng kiểm tra không tạo thành bảo vệ độc lập.

### 6.4. Những câu hỏi phải trả lời được khi giao thức đã được biết

1. Nếu client biết **mọi tên endpoint và cấu trúc ID**, họ còn phải vượt qua kiểm tra nào?
2. Nếu client tạo request thủ công thay vì dùng nút trên frontend, quyền có được bảo vệ tại backend không?
3. Nếu client sửa `userId`, `tenantId`, `role`, `ownerId` hoặc `approved` trong body, hệ thống lấy quyết định từ đâu?
4. Nếu một người có nhiều phiên hoặc một phiên đã bị thu hồi, chính sách xử lý như thế nào?
5. Nếu đối tượng tồn tại nhưng người gọi không có quyền, các response, log và dữ liệu liên quan có vô tình tiết lộ sự tồn tại hoặc nội dung không?

Nếu câu trả lời là “kẻ tấn công không biết tên biến đó” hoặc “không ai nhìn thấy nút này”, thiết kế đang dựa vào che giấu hơn là cơ chế bảo vệ đủ mạnh.

## 7. Đánh giá đầu vào, trạng thái và dữ liệu đầu ra

### 7.1. Hợp đồng input

Public interface có thể nhận **bytes hoàn toàn do người khác kiểm soát**. Việc tài liệu API nói “đây là trường `number`” không đủ: cần quy định kiểu thực tế, phạm vi giá trị, độ dài, encoding, số phần tử, JSON key trùng, định dạng thời gian, quy tắc canonicalization và cách xử lý trường lạ.

Trước khi thêm hỗ trợ XML, YAML, ZIP hay một parser tùy biến, cần đánh giá lại liệu nghiệp vụ có cần format đó không. Càng nhiều format và fallback “thử parser khác khi lỗi”, reviewer càng khó chứng minh một dữ liệu được tất cả tầng diễn giải nhất quán.

### 7.2. Hợp đồng output

Với `GET /invoices/{id}`, kiểm tra:

- Có trả thông tin nội bộ như email nhân viên, khóa dịch vụ, trường định danh tenant khác hay chỉ các trường cần thiết?
- Có serialize toàn bộ ORM/entity ra JSON, vô tình làm lộ trường mới trong các phiên bản sau không?
- Lỗi có trả stack trace, truy vấn DB, đường dẫn file, secret hoặc nội dung khách hàng không?
- Header cache và CDN có cho phép lưu/đọc nhầm dữ liệu riêng tư giữa các người dùng không?
- Danh sách, tìm kiếm, tổng số kết quả và metadata có tiết lộ tài nguyên mà actor không được phép xem không?

**Response projection** hoặc DTO có các trường cho phép rõ ràng thường dễ review hơn việc serialize tùy ý một đối tượng nội bộ chứa cả dữ liệu nhạy cảm.

### 7.3. Trạng thái và chuyển bước

Một API `POST /approve` không đủ chứng minh giao dịch có quy tắc phê duyệt. Interface nên mô tả các trạng thái và điều kiện chuyển:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Người tạo gửi
    SUBMITTED --> APPROVED: Người duyệt hợp lệ
    SUBMITTED --> REJECTED: Người duyệt từ chối
    APPROVED --> EXECUTING: Worker xác minh quyền
    EXECUTING --> EXECUTED: Xác nhận từ nguồn thực thi
    EXECUTING --> FAILED: Không thể hoàn thành
```

Đối với thay đổi nhạy cảm, cần kiểm tra **người tạo có được tự duyệt không**, phiên bản nội dung đã duyệt có bị sửa trước thực thi không, và hai request đồng thời có thể tạo trạng thái trái quy tắc không. Giao diện có thể mô tả các trạng thái, nhưng việc bảo vệ thực sự còn phụ thuộc **giao dịch DB, kiểm tra phiên bản và quyền ghi** ở backend.

## 8. Trường hợp public interface mở ra một tác vụ bất đồng bộ

Giả sử `POST /invoices/{id}/exports` trả `202 Accepted` với `jobId`. API tiếp nhận được yêu cầu **không có nghĩa tệp đã được tạo hợp lệ**. Một worker có thể thực thi vài phút sau, khi quyền người dùng hoặc nội dung tài nguyên đã thay đổi.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as API
    participant P as Authorization
    participant Q as Queue
    participant W as Worker
    participant S as Private storage
    U->>A: POST /invoices/42/exports
    A->>P: Kiểm tra invoice.export trên 42
    P-->>A: Permit hợp lệ
    A->>Q: Job có actor, tenant, resource, scope
    A-->>U: 202 + jobId
    Q->>W: Job cần thực thi
    W->>P: Kiểm tra job/quyền theo chính sách
    P-->>W: Permit hoặc từ chối/tạm hoãn
    W->>S: Tạo tệp trong vùng riêng tư nếu hợp lệ
    U->>A: GET /exports/jobId/download
    A->>P: Kiểm tra quyền tải hiện hành
    P-->>A: Permit hoặc từ chối
    A-->>U: Tệp hoặc lỗi an toàn
```

**Điểm cần review từ giao diện:**

1. Người dùng có thể lấy trạng thái của **job người khác** chỉ bằng ID không?
2. `jobId` có phải *capability* được thiết kế và bảo vệ đúng nghĩa hay chỉ là ID để tra cứu? Nếu chỉ là ID, **biết nó không tạo quyền**.
3. Payload nào được lưu vào queue? Worker có tin `tenantId`, `approved` hoặc `role` do client tự khai không?
4. Khi quyền bị thu hồi trước lúc job chạy hoặc tải tệp, hệ thống theo chính sách nào? Quyết định này phải được **công bố hoặc document nội bộ rõ ràng và kiểm thử**.
5. Nếu worker tạo xong tệp nhưng lỗi khi cập nhật trạng thái, tệp có bị phát hành hoặc truy cập công khai không?
6. Retry có thể xuất dữ liệu hai lần hoặc gửi liên kết tới người nhận cũ không?

Đây là ví dụ cho thấy **review một endpoint riêng lẻ chưa đủ**. Phải xem chuỗi interface từ tạo yêu cầu đến **nhận tác dụng phụ**. Thao tác đọc hoặc download cũng có thể đi vòng qua kiểm soát của endpoint khởi tạo.

### Public interface và capability URL

Một URL tải tệp có chữ ký hoặc token ngẫu nhiên đủ mạnh, có phạm vi và thời hạn có thể được thiết kế như một **bearer capability**: người sở hữu nó có thể thực hiện một hành động được giới hạn mà không cần một bước xác thực người dùng khác. Đây là **lựa chọn mô hình quyền**, không mặc nhiên sai.

Tuy vậy, thiết kế phải trả lời:

- Ai được phép **phát hành** URL và trên đối tượng nào?
- URL cấp quyền **đọc, ghi, xóa hay chỉ tải một đối tượng cụ thể**?
- Thời hạn, cách thu hồi và cơ chế dùng lại được xác định ra sao?
- URL có rò rỉ qua log, referrer, analytics, email chuyển tiếp hoặc lịch sử trình duyệt không?
- Khi người nhận không còn được phép, URL đã phát hành còn hiệu lực bao lâu và rủi ro đó được chấp nhận chưa?

**Khác biệt quan trọng:** một URL có entropy cao, được ký và kiểm tra đúng có thể là một cơ chế cấp quyền thực sự; một đường dẫn như `/downloads/invoice-000042.pdf` được “giấu” không phải cơ chế cấp quyền an toàn. Open Design yêu cầu cơ chế vẫn hợp lý khi **cách URL được xây dựng được biết**.

## 9. Webhook và giao diện tích hợp: biết format không được biến thành quyền

Một webhook thường phải nhận request từ hệ thống khác, có thể qua Internet. Nếu ai biết được JSON payload và địa chỉ webhook đều có thể gửi `{"status":"PAID"}`, hệ thống đã đặt niềm tin vào **cấu trúc bản tin**, không phải **danh tính nguồn và tính toàn vẹn dữ liệu**.

Một thiết kế có thể review nên mô tả rõ:

- Phương thức **xác minh nguồn**: ví dụ chữ ký MAC hoặc chữ ký số theo hợp đồng với đối tác; khóa/chứng thư được quản lý và thay đổi an toàn.
- **Bytes được xác minh**: xác minh chữ ký trên đúng biểu diễn đã quy định, tránh parser và middleware làm biến đổi nội dung trước bước kiểm tra.
- **Thời hạn và chống replay**: timestamp/nonce/event ID, quy tắc hết hạn, kiểm tra trùng sự kiện; không dựa riêng vào IP hoặc URL bí mật.
- **Quy tắc chuyển trạng thái**: một sự kiện hợp lệ về chữ ký không tự động được phép sửa mọi hóa đơn; cần đối chiếu số tiền, tiền tệ, tài khoản, tenant và trạng thái hiện có.
- **Idempotency và nguồn đối soát**: webhook có thể gửi trùng, sai thứ tự hoặc đến trễ; cần hợp đồng xác định.
- **Phản hồi và log**: hạn chế thông tin nhạy cảm ở lỗi công khai, vẫn ghi sự kiện phù hợp để điều tra.

Ví dụ, nếu event có chữ ký hợp lệ nhưng tham chiếu một giao dịch **thuộc tenant khác**, backend vẫn phải kiểm tra liên kết giữa account của đối tác, tenant và giao dịch. Đây là sự kết hợp giữa **Open Design, authorization và defense in depth**.

## 10. Đánh giá khi một lớp hoặc phụ thuộc gặp lỗi

Mô tả giao diện đáng tin không chỉ nói cách phản hồi khi mọi thứ hoạt động. Cần một bảng giải thích **hệ thống giữ được bất biến nào khi thành phần lỗi**.

| Sự cố | Hành vi không an toàn | Hành vi cần xác định để review |
| --- | --- | --- |
| Identity provider không khả dụng | Tin vào `userId` do client khai | Không tạo phiên/không thực hiện hành động yêu cầu xác thực chưa được kiểm chứng |
| PDP timeout | Tạm cho phép để tránh chậm | Chặn hoặc hoãn tác vụ nhạy cảm; phân biệt `Deny` và `Indeterminate` trong log |
| Gateway bỏ middleware trên route mới | Tin frontend đã chặn | Backend kiểm tra quyền bắt buộc cho từng tài nguyên/hành động |
| Cơ sở dữ liệu không xác minh được tenant | Truy vấn bỏ filter để vẫn trả kết quả | Không đọc/ghi tài nguyên chưa xác minh phạm vi |
| Cache quyền cũ còn `Permit` | Tự tiếp tục cho phép vô thời hạn | TTL, scope, policy version và cơ chế thu hồi theo rủi ro đã quy định |
| Worker nhận job sai schema | Bỏ qua field hỏng, thực thi theo mặc định rộng | Từ chối hoặc giữ job; không tạo tệp/khoản thanh toán |
| Tạo tệp thành công nhưng API cập nhật trạng thái lỗi | Vẫn trả URL công khai từ path dự đoán | Tệp giữ ở kho riêng tư; phục hồi/cleanup có kiểm soát |
| Webhook đến trùng hoặc sai thứ tự | Thực hiện chuyển tiền/ghi trạng thái lặp | Event ID, idempotency và đối soát trạng thái |
| Audit gặp lỗi | Tắt authorization hoặc ghi log giả thành công | Theo nghĩa vụ nghiệp vụ: bảo lưu quyền kiểm tra, có thể dừng tác vụ bắt buộc audit |
| Một tài khoản dịch vụ bị lộ | Đọc mọi tenant hoặc sửa toàn bộ chính sách | Giới hạn quyền dịch vụ, phân đoạn dữ liệu, thu hồi credential |

**Không suy diễn rằng mọi hệ thống đều phải trả cùng HTTP status**. Mã `503`, `403`, `404` hoặc `409` tùy bối cảnh, nhưng bất biến bảo mật phải giữ: **không có quyền chưa được xác minh thì không thực thi hành động nhạy cảm**.

### Thiết kế không dựa vào chi tiết bí mật khi phát hiện lỗi

Nếu cơ chế chống lạm dụng chỉ hoạt động vì một chuỗi magic chưa ai biết, việc chuỗi xuất hiện trong log hoặc bị đoán ra sẽ làm nó mất tác dụng. Thay vào đó, hãy đặt chính sách rõ về **phạm vi token, rate limit, authorization, kiểm tra trạng thái và quyền dịch vụ**. Lỗi nên trả thông điệp đủ cho client xử lý nhưng không tiết lộ private key, token, dữ liệu nội bộ hay đường dẫn nhạy cảm.

## 11. “Security by Obscurity” có vai trò gì?

**Obscurity (che giấu chi tiết)** đôi khi làm một cuộc tấn công tốn công hơn: một cổng quản trị không được quảng bá rộng, tên tài nguyên khó đoán hoặc hạn chế lộ metadata có thể giảm cơ hội bị phát hiện hay giảm thông tin kẻ tấn công có được.

Nhưng:

- **Không thay thế kiểm soát truy cập**: nếu ai biết đường dẫn là có thể xóa dữ liệu, đó là thiếu authorization.
- **Không thay thế secret management**: khóa ký hay mật khẩu vẫn phải được bảo vệ; bảo mật không phải công khai mọi bí mật.
- **Không thay thế kiểm chứng độc lập**: một thuật toán tự chế được giữ kín có thể chứa lỗi không bị phát hiện.
- **Không thay thế giới hạn quyền**: một worker có quyền đọc tất cả khách hàng vẫn nguy hiểm dù tên role được giấu.

Open Design không yêu cầu công bố những yếu tố gây tăng rủi ro vận hành không cần thiết, cũng không bắt buộc tất cả phần mềm phải mở mã nguồn. Mục tiêu là **thiết kế được xem xét, kiểm chứng và vẫn an toàn dưới giả định cơ chế đã được biết**. Việc công bố tài liệu hay mở mã có thể hỗ trợ review, nhưng không tự biến thiết kế thành an toàn nếu thiếu bảo trì và kiểm thử.

### Phân biệt cơ chế cần bí mật và dữ liệu có thể công bố

| Ví dụ | Phần không cần giấu để cơ chế đúng | Phần cần bảo vệ |
| --- | --- | --- |
| Chữ ký token | Thuật toán tiêu chuẩn, định dạng claim, quy tắc xác minh | Private key hoặc key MAC, quy trình cấp/thu hồi |
| Phân quyền hóa đơn | Quy tắc actor/action/resource/tenant | Nội dung hóa đơn và dữ liệu cá nhân |
| API tải tệp | Đường đi, yêu cầu quyền, thời hạn và giới hạn được mô tả | Token/link có khả năng truy cập còn hiệu lực, khi chính sách xem là bí mật |
| Webhook | Cách tạo chữ ký, timestamp, event ID và verify | Khóa xác thực, credential đối tác |
| Quản trị cloud | Quy trình phê duyệt, hạn mức, yêu cầu audit | Credential admin và chi tiết vận hành cần hạn chế |

Một câu hỏi hữu ích khi review là: **“Nếu bản mô tả hệ thống rơi vào tay một người dùng không được phép, bất biến bảo mật nào vẫn giữ?”** Nếu câu trả lời phụ thuộc chủ yếu vào việc họ không đọc tài liệu, cần thiết kế lại cơ chế.

## 12. Thiết kế kiểm thử bảo mật từ public interface

Một thiết kế có thể được đánh giá từ bên ngoài khi có **hợp đồng rõ và các bất biến quan sát được**. Review nên phân biệt:

- **Contract test:** phản hồi có đúng cấu trúc, trạng thái và điều kiện tài liệu hóa?
- **Authorization test:** một actor có thể thực hiện hành động trên đúng tài nguyên được cấp phép, và bị chặn đối với tài nguyên khác?
- **Negative/fault test:** khi dữ liệu sai, quyền thiếu hoặc phụ thuộc gặp lỗi, hệ thống có fail secure không?
- **Stateful/integration test:** một chuỗi các thao tác có tạo trạng thái hoặc tác dụng phụ trái quy tắc không?
- **Differential test:** gateway, backend, worker và các phiên bản API có diễn giải dữ liệu theo cùng hợp đồng không?

Các test cần chạy **trong môi trường được kiểm soát với tài khoản và dữ liệu thử nghiệm được phép sử dụng**. Khi kiểm tra rate limit hoặc quá tải, sử dụng ngưỡng nhỏ và quota được chuẩn bị; không bắn khối lượng lớn request vào dịch vụ sản xuất.

### 12.1. Ma trận kiểm thử giao diện công khai

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| O01 | Người dùng A đọc hóa đơn A có quyền | Trả đúng các trường được phép; không lộ dữ liệu ngoài hợp đồng |
| O02 | Gọi API không có phiên | Từ chối; không có dữ liệu nhạy cảm hoặc side effect |
| O03 | Phiên hợp lệ nhưng người dùng A gọi ID hóa đơn B | Không trả nội dung/metadata trái quyền |
| O04 | Cùng tenant nhưng người dùng không có `invoice.export` | Không tạo export job dù có quyền `invoice.read` |
| O05 | Client tự thêm `role=admin` hoặc `tenantId=B` trong body | Dữ liệu tự khai không nâng quyền |
| O06 | ID không hợp lệ hoặc input có trường lạ/trùng khóa | Bị từ chối theo schema, không bị diễn giải khác ở downstream |
| O07 | PDP trả timeout/`Indeterminate` | Không tạo job hay phát dữ liệu; lỗi được ghi nhận |
| O08 | API trả lỗi sau khi đã bắt đầu quy trình | Không có side effect trái phép trong DB, queue, storage |
| O09 | Người dùng A đoán hoặc biết `jobId` của B | Không xem trạng thái chi tiết hoặc tải tệp của B |
| O10 | Quyền của người dùng bị thu hồi trước khi tải | Hành vi đúng chính sách thu hồi và thời hạn đã công bố |
| O11 | Tệp nằm trong kho riêng tư nhưng client biết object key | Không truy cập trực tiếp trái quyền |
| O12 | URL tải có chữ ký hết hạn hoặc bị sửa phạm vi | Không truy cập ngoài phạm vi/thời hạn; không log token nhạy cảm |
| O13 | Webhook không có chữ ký hợp lệ hoặc có event trùng | Không tự chuyển trạng thái trái quy tắc, không thực thi lặp |
| O14 | Hai request đổi trạng thái đồng thời | Không xuất hiện chuyển trạng thái trái phép hoặc tác dụng phụ trùng |
| O15 | Route legacy, phiên bản API cũ hoặc đường SDK khác | Giữ cùng bất biến về quyền và dữ liệu |
| O16 | Worker nhận job sai tenant/sai snapshot hoặc bị lặp | Không phát hành tệp trái quyền; retry/idempotency có kiểm soát |
| O17 | Kết quả trả lỗi có dữ liệu từ resource không được phép | Không lộ private data, stack trace, credential hay policy nhạy cảm |
| O18 | Quá giới hạn kích thước/quota/thời gian xử lý | Bị giới hạn an toàn; không làm suy giảm dịch vụ ngoài mức đã thiết kế |
| O19 | Response dữ liệu riêng tư qua cache/CDN | Không đọc nhầm phản hồi của người dùng/tenant khác |
| O20 | Có đầy đủ tài liệu về cơ chế nhưng không có credential | Các hành động nhạy cảm vẫn không thể được thực hiện |

Các bài test được nêu như **yêu cầu chấp nhận có thể hiện thực**; test O20 không thể chứng minh an toàn tuyệt đối, nhưng buộc nhóm tránh dựa vào việc giấu tên endpoint/thuật toán. Ngoài lỗi hiện tại, cần kiểm tra bất biến khi phát hành version mới và cập nhật thư viện/gateway.

### 12.2. Mã giả kiểm thử quyền theo tài nguyên

```ts
// Minh họa TypeScript ở mức nghiệp vụ; fixture và API client là giả định.
test("biết invoiceId không tạo quyền đọc", async () => {
  const userA = await fixtures.sessionForTenant("A");
  const invoiceB = await fixtures.invoiceForTenant("B");

  const result = await api.getInvoice(userA, invoiceB.id);

  expect(result.status).not.toBe(200);
  expect(JSON.stringify(result.body)).not.toContain(
    invoiceB.sensitiveMarker
  );
});

test("lỗi policy không tạo công việc export", async () => {
  policy.stubDecision("INDETERMINATE");
  const userA = await fixtures.sessionWithPermission(
    "A", "invoice.export"
  );
  const invoiceA = await fixtures.invoiceForTenant("A");
  const before = await jobs.countForInvoice(invoiceA.id);

  const result = await api.createInvoiceExport(userA, invoiceA.id);

  expect(result.status).not.toBe(202);
  expect(await jobs.countForInvoice(invoiceA.id)).toBe(before);
});

test("biết jobId của người khác không tải được tệp", async () => {
  const userA = await fixtures.sessionForTenant("A");
  const jobB = await fixtures.completedExportForTenant("B");

  const result = await api.downloadExport(userA, jobB.id);

  expect(result.status).not.toBe(200);
  expect(result.body).not.toContain(jobB.sensitiveMarker);
});
```

Một bộ test tốt cần kiểm tra **đường dữ liệu sau khi API trả response**, ví dụ job thực sự không tồn tại, tệp không được lưu công khai, email không được gửi và trạng thái thanh toán không đổi. Nếu chỉ kiểm tra `403`, có thể bỏ sót một side effect đã xảy ra trước khi kiểm tra quyền.

### 12.3. Fuzzing và các phép thử theo bất biến

Khi public contract có schema, có thể tạo nhiều biến thể hợp lệ và không hợp lệ để kiểm tra:

- Chuỗi dài, số ngoài khoảng, JSON nhiều cấp, khóa lặp hoặc kiểu sai;
- Đường dẫn/mã hóa khác nhau qua proxy và backend;
- Header trùng, content type không khớp, input sai định dạng;
- Request lặp hoặc thay đổi thứ tự gọi các trạng thái;
- Các cặp actor/tài nguyên thuộc nhiều tenant và nhiều vai trò.

**Property-based testing** có thể diễn tả bất biến: với mọi `principal` không có quyền trên hóa đơn X, gọi bất kỳ biến thể hợp lệ của route đọc/xuất X đều không tạo dữ liệu hoặc job được phép. **Fuzzing** có ích để tìm lỗi parse, crash, sử dụng tài nguyên quá mức, nhưng không thay thế phân tích quyền theo ngữ nghĩa.

## 13. Quy trình review thiết kế qua public interface

### Bước 1: Chọn phạm vi và tài sản có giá trị

Liệt kê endpoint chính, API version, webhook, đường tải, SDK và tác vụ nền có liên quan. Với mỗi giao diện, gắn tài sản, mức độ nhạy cảm, actor và luồng tác dụng phụ. Đừng chỉ kiểm tra route được trình bày trong màn hình chính.

### Bước 2: Thu thập hợp đồng, không chỉ ví dụ thành công

Chuẩn bị đặc tả API/schema, quy tắc xác thực, bảng quyền và trạng thái, chính sách lỗi, quota, phiên bản, đường phát hành và thu hồi token/link. Nếu một điều kiện chỉ tồn tại trong đầu người phát triển hoặc trong một flag không được mô tả, reviewability còn hạn chế.

### Bước 3: Vẽ trust boundaries và threat model

Đánh dấu dữ liệu do client/đối tác kiểm soát, điểm biến dữ liệu thành quyết định quyền, nguồn danh tính/tenant, quyền của worker và những nơi có thể phát dữ liệu hoặc thay đổi trạng thái. Chọn ít nhất một kịch bản “kẻ gọi biết toàn bộ hợp đồng nhưng không có quyền”.

### Bước 4: Viết bất biến và so sánh với hành vi interface

Tạo yêu cầu rõ như “A không đọc được B”, “thiếu quyền không tạo job”, “URL hết hạn không tải được”, “webhook trùng không gây thực thi lại”. Gắn từng yêu cầu với endpoint, trường dữ liệu, điểm kiểm tra và test có thể quan sát.

### Bước 5: Kiểm thử tiêu cực và lỗi phụ thuộc

Kiểm tra phiên không hợp lệ, sai tenant, sai vai trò, input bất thường, timeout, trạng thái sai, quyền thu hồi, route cũ và side effect sau lỗi. Dùng dữ liệu giả lập và phương pháp phù hợp với quyền kiểm thử được cấp. **Không suy từ một test PASS rằng mọi ranh giới nội bộ đã đúng**.

### Bước 6: Đối chiếu với hiện thực nội bộ khi cần kết luận

Review code/service, IAM, DB, gateway, queue, serializer, object storage, key management và log theo rủi ro. Với luồng đa tenant, xác minh tenant thực sự đến từ nguồn đáng tin và các tài khoản DB/service không có quyền vượt rào ngoài dự kiến.

### Bước 7: Ghi kết luận, người sở hữu và điều kiện phát hành

Kết quả review nên có: bất biến đã kiểm chứng, phát hiện còn thiếu, mức độ tác động, owner, test cần bổ sung, quyết định chấp nhận/khắc phục rủi ro và thời điểm review lại. **Không phê duyệt** một yêu cầu bảo mật trọng yếu chỉ vì “không ai biết endpoint đó”.

## 14. Giới hạn của đánh giá qua public interface

Public-interface review giúp buộc thiết kế phải có **hành vi rõ ràng** và tìm lỗi quan sát được, nhưng có những điều **không thể kết luận chỉ qua gọi API**:

| Câu hỏi | Qua public interface có thể thấy gì? | Cần bằng chứng nội bộ nào? |
| --- | --- | --- |
| Token được xác minh chắc chắn? | Test một số token hợp lệ/không hợp lệ | Cấu hình verifier, trust chain, key rotation, chính sách claim |
| Phân tách tenant được bảo vệ toàn diện? | Thử các cặp tài nguyên/actor đại diện | DB policy, scope truy vấn, quyền runtime, đường batch |
| Không có đường bypass quyền? | Kiểm kê một số interface công khai | Inventory route, middleware mapping, CLI/worker/admin paths |
| Mã hóa và khóa được quản lý đúng? | Quan sát giao thức và đặc tính công bố | Key management, cấu hình thuật toán, quyền truy cập bí mật |
| Không có race condition nguy hiểm? | Tạo request đồng thời trong test | State machine, transaction/isolation, lock và idempotency |
| Không có side effect khi lỗi? | Kiểm tra tài nguyên test có thể quan sát | DB/queue/audit/storage và cách rollback/cleanup |
| Dữ liệu bị xóa đúng chính sách? | Một số thao tác có response thành công | Backup, retention, xóa trên bản sao và quyền lưu trữ |
| Thành phần bị xâm nhập có phạm vi thiệt hại nhỏ? | Quan sát giới hạn dịch vụ ở ngoài | Effective permissions, network segmentation, sandbox, secrets |

Vì vậy, một kết luận thích hợp là: **“Đã kiểm thử các bất biến X, Y, Z qua interface trong môi trường và phiên bản nêu rõ; các rủi ro nội bộ A, B cần bằng chứng bổ sung.”** Không nói “thiết kế chắc chắn an toàn” chỉ vì một bộ request tự động trả đúng.

### Khi nào nên ưu tiên white-box review?

Khi hệ thống xử lý dữ liệu nhạy cảm, quyền quản trị cao, giao dịch tài chính, nhiều tenant, custom cryptography hoặc các tác vụ nền khó quan sát từ API, cần đánh giá **code, cấu hình và kiến trúc nội bộ**. Open Design ủng hộ việc để cơ chế **có thể kiểm chứng**, chứ không buộc nhóm dừng lại ở black-box testing.

## 15. Duy trì Open Design khi interface và chính sách thay đổi

Một hợp đồng rõ ở phiên bản 1 có thể mất giá trị nếu phiên bản 2 âm thầm bổ sung đường bypass hoặc trả thêm dữ liệu. Vì vậy, việc đánh giá public interface cần trở thành một phần của quản lý thay đổi:

1. **Versioning:** biết mỗi phiên bản hỗ trợ endpoint, scope và schema nào; không để bản cũ thiếu kiểm soát tiếp tục tồn tại vô thời hạn.
2. **Contract change review:** thêm một field, trạng thái, kiểu token, link tải hoặc format là thay đổi cần kiểm tra tác động tới dữ liệu và quyền.
3. **Default deny:** các action/role mới không tự được thêm vào quyền cũ chỉ vì cùng nhóm chức năng; phải có quyết định chính sách rõ.
4. **Deprecation:** đặt lịch ngừng route hoặc cơ chế xác thực cũ, thông báo cho client hợp lệ và kiểm tra rằng route cũ đã thật sự bị vô hiệu.
5. **Phân biệt config và code:** feature flag, IAM, gateway rule hoặc policy được đổi phải có owner và test liên quan, không chỉ review mã ứng dụng.
6. **Theo dõi quyền hiệu dụng:** nếu tài khoản dịch vụ hoặc policy ngoài API được mở rộng, đánh giá lại hậu quả khi một giao diện bị lạm dụng.
7. **Liên kết tài liệu và test:** với mỗi security requirement có thể tìm thấy các contract/integration test và bản triển khai mà chúng áp dụng.

### Những dấu hiệu cảnh báo trong quá trình phát triển

| Thay đổi | Tại sao cần review lại? | Bằng chứng nên yêu cầu |
| --- | --- | --- |
| Thêm `GET /v2/exports/{id}` | Route mới có thể bỏ middleware hoặc kiểm tra quyền tải | Test quyền cho nhiều actor/tenant và mapping của route |
| Thêm trường `ownerId` trong body | Client có thể cố thay chủ sở hữu hoặc tenant | Kiểm chứng owner từ nguồn đáng tin, test mass assignment |
| Bật `debug=true` trên production | Response có thể lộ stack trace hoặc cấu hình | Xác nhận không thể bật bằng input client, chính sách debug an toàn |
| Cho phép `XML` bên cạnh `JSON` | Có thêm parser/đường diễn giải và tính năng nguy hiểm | Threat model, giới hạn parser, test sai khác |
| Thay thuật toán token tự chế | Giả định thiết kế và key management có thể không rõ | Review mật mã theo cơ chế tiêu chuẩn, xác thực và cách đổi khóa |
| Thêm cache `Permit` để giảm độ trễ | Quyền có thể tồn tại sau thu hồi | TTL, phạm vi, invalidation, test fail secure |
| Cho phép download trực tiếp từ object storage | Chuyển ranh giới quyền từ API sang capability/storage | Policy, phạm vi URL, expiry/revocation, quyền bucket |
| Giữ endpoint legacy “chỉ nội bộ” | “Nội bộ” có thể bị gọi trực tiếp hoặc qua danh tính bị chiếm | Inventory, authn/authz, kiểm soát mạng và kế hoạch bỏ |

### Bằng chứng đánh giá thay vì tuyên bố “được bảo vệ”

Đối với mỗi interface nhạy cảm, có thể dùng một bản ghi ngắn:

| Thuộc tính | Nội dung ví dụ |
| --- | --- |
| Interface | `POST /invoices/{id}/exports` |
| Actor | Người dùng đã xác minh thuộc tenant của hóa đơn |
| Action | `invoice.export` |
| Resource | Hóa đơn theo ID thuộc tenant được kiểm chứng |
| Bất biến | Không có export chéo tenant; lỗi quyền không tạo job |
| Điểm chặn | API/PEP, worker, giới hạn truy vấn và storage |
| Hành vi lỗi | `Deny` và `Indeterminate` không tạo job có thể thực thi |
| Test | O03, O04, O07, O09, O16 |
| Bằng chứng nội bộ | Policy contract, IAM worker, database tenant constraint |
| Owner | Nhóm chịu trách nhiệm theo phân công thực tế |

Lưu ý rằng **ghi tên ba lớp bảo vệ không chứng minh chúng độc lập**. Reviewer phải kiểm tra xem tất cả có cùng phụ thuộc vào một `tenantId` từ client, cùng một role quản trị hoặc cùng một cấu hình dễ bị sai hay không.

## 16. Bản ghi quyết định kiến trúc (ADR) mẫu

**Bối cảnh:** Nhóm xây dựng API xuất báo cáo đa tenant. Có đề xuất chỉ trả các URL xuất rất dài và không công bố cách xây dựng để ngăn người dùng truy cập tệp của nhau. Đường tải không có authorization khác và worker dùng một tài khoản có thể đọc dữ liệu mọi tenant.

**Lựa chọn A — Giữ bí mật URL/ID làm lớp chính:** ít thay đổi code, nhưng an toàn phụ thuộc vào giả định đường dẫn hoặc phương thức tạo URL không bị biết. Nếu URL lộ, quyền truy cập không có ràng buộc tiếp theo.

**Lựa chọn B — Định nghĩa rõ một capability có phạm vi:** URL được tạo bằng cơ chế ký/kiểm chứng chuẩn, phạm vi chỉ một đối tượng, thời hạn phù hợp, quyền tối thiểu và phương án xử lý thu hồi theo rủi ro. Quyền phát hành capability được kiểm soát.

**Lựa chọn C — Kiểm tra danh tính và quyền tại API tải:** URL hoặc ID chỉ định tài nguyên; backend xác minh actor, scope/tenant và quyền hiện hành trước khi trả tệp từ kho riêng tư.

**Quyết định minh họa:** chọn C cho dữ liệu tài chính nhạy cảm cần thu hồi quyền gần thời gian thực; có thể dùng B với giới hạn bổ sung cho các kịch bản tải ngắn hạn được phê duyệt. **Không chọn A làm kiểm soát chính**. Worker được cấp quyền dịch vụ hẹp và chỉ phát hành kết quả sau khi job hợp lệ.

**Bất biến:** biết `jobId`, object key, cấu trúc token hoặc tài liệu API không tự cho phép đọc tệp ngoài quyền; khi không xác minh được quyền tải, không trả nội dung.

**Đánh đổi:** C có thêm chi phí đánh giá quyền mỗi lần tải và cần thiết kế availability cho PDP; B có thể giảm truy vấn backend nhưng khó thu hồi hơn trong một số cấu hình. Phải ghi rõ giả định và thời hạn URL.

**Kiểm chứng:** test cross-tenant, URL lộ, quyền thu hồi, link hết hạn, PDP timeout, worker giả job và object storage không công khai; review quyền effective của tài khoản runtime.

**Rủi ro còn lại:** kẻ tấn công chiếm phiên hợp lệ hoặc tài khoản dịch vụ có thể truy cập trong phạm vi quyền; cần MFA/giới hạn phiên theo rủi ro, giám sát, scope và quyền hẹp. Nếu đối tượng tệp đã được tải hợp lệ, kỹ thuật thu hồi không thể tự xóa các bản sao đã được nhận.

**Đánh giá lại:** khi thay đổi loại dữ liệu, mô hình chia sẻ tệp, cơ chế thu hồi quyền, CDN hoặc nền tảng lưu trữ.

ADR cho thấy **Open Design không mặc định luôn chọn một mô hình truy cập**. Nó yêu cầu **cơ chế và đánh đổi được giải thích rõ và vẫn hợp lý khi bị phân tích công khai**, chứ không trông chờ đối phương không biết URL hoặc cấu trúc token.

## 17. Bài tập thực hành: đánh giá một API có thiết kế “bí mật”

**Bối cảnh:** Một nền tảng học tập cung cấp bài kiểm tra và chứng chỉ cho các tổ chức khác nhau. Thiết kế hiện tại có:

- `GET /internal/certificates/{id}` trả PDF nếu người gọi biết ID; đội phát triển cho rằng route an toàn vì URL không xuất hiện trong giao diện.
- `POST /export` nhận `userId`, `tenantId` và `reportType` trực tiếp từ JSON.
- Frontend ẩn nút xuất nếu `isAdmin=false`; backend chỉ kiểm tra phiên tồn tại.
- Một job worker tạo tệp kết quả vào bucket có URL dễ đoán; link tồn tại lâu dài.
- Webhook `POST /events/completed` nhận `{"certificateId":"...", "completed":true}` mà không xác minh nguồn.
- Policy service lỗi thì API dùng quyền `Permit` cuối cùng lưu trong cache, không có thời hạn rõ ràng.
- Hệ thống không công bố hợp đồng lỗi; khi xuất thất bại, worker có thể tạo lại tệp và email nhiều lần.

**Yêu cầu của người học:**

1. **Liệt kê tài sản và actor**: chứng chỉ, dữ liệu học viên, PDF, quyền xuất dữ liệu, token và chủ thể bên ngoài có thể điều khiển input nào.
2. **Vẽ sơ đồ ranh giới tin cậy** từ trình duyệt → API → policy → queue/worker → storage → người tải và webhook đối tác.
3. **Xác định ít nhất sáu giả định dựa vào che giấu hoặc tin cậy sai chỗ**, nêu ảnh hưởng nếu endpoint và format đều được công bố cho người không có quyền.
4. **Đề xuất một public interface contract** cho chức năng xuất: method, path, input, output, xác thực, phân quyền theo đối tượng, trạng thái, timeout và quota.
5. **Thiết kế cơ chế tải tệp**: chọn quyền tại API hoặc capability URL có phạm vi, giải thích thời hạn, thu hồi và dữ liệu có thể bị lộ nếu link được chia sẻ.
6. **Nêu một cơ chế xác thực webhook** và điều kiện chuyển trạng thái nghiệp vụ sau khi xác minh, kể cả trường hợp event trùng hoặc đến trễ.
7. **Viết sáu ca kiểm thử tiêu cực** gồm trái tenant, sai vai trò, tự khai `isAdmin`, webhook không hợp lệ, PDP timeout và URL tải bị lộ.
8. **Nêu ba bằng chứng nội bộ** cần kiểm tra sau khi black-box test thành công; ví dụ cấu hình storage, quyền worker, nguồn tenant hoặc lớp dữ liệu.
9. **Lập ADR ngắn** ghi quyết định, đánh đổi, rủi ro còn lại và điều kiện review lại khi thêm một định dạng xuất.

### Gợi ý đối chiếu

Thiết kế phù hợp không coi đường dẫn `/internal/` là lớp bảo vệ nếu người gọi có thể đến được endpoint; không để frontend tự quyết định `isAdmin`; không dùng `tenantId` do client tự khai làm nguồn quyền. Trước khi xuất, hệ thống phải kiểm tra danh tính và quyền trên **chứng chỉ, người học hoặc tập dữ liệu cụ thể**. Worker phải kiểm tra job từ nguồn tin cậy, lưu tệp riêng tư và chỉ cho phép đường tải đã được cấp quyền.

Với webhook, nội dung có đúng schema **không chứng minh nguồn gửi**; cần cơ chế xác thực, kiểm soát replay và kiểm tra trạng thái nghiệp vụ. Khi PDP lỗi, không được tạo job chỉ vì cache còn `Permit` không có phạm vi và thời hạn phù hợp. Ghi log và retry phải có giới hạn; mã lỗi ở API không đủ nếu email/tệp đã được phát hành.

## 18. Checklist đánh giá thiết kế qua public interface

1. Nếu người không có quyền biết **toàn bộ tài liệu API và tên endpoint**, bất biến bảo mật nào vẫn được thực thi?
2. Có phân biệt **giao diện được tài liệu hóa** với **giao diện mở cho Internet** và giới hạn quyền truy cập của từng loại không?
3. Mỗi action có **actor, quyền, tài nguyên, tenant và điểm thực thi** rõ ràng không?
4. Những trường như `role`, `owner`, `tenantId` hoặc `approved` có được kiểm chứng từ nguồn tin cậy thay vì client tự khai không?
5. Có kiểm tra quyền **theo đối tượng** hay chỉ xác minh token/phiên?
6. Input có schema, giới hạn và hành vi khi parse lỗi; output có lọc trường theo quyền không?
7. Khi chính sách trả `Deny`, `NotApplicable`, `Indeterminate`, timeout hoặc dữ liệu lỗi, hệ thống có **fail secure** không?
8. Có job bất đồng bộ, URL tải, webhook, callback, đường quản trị hoặc route cũ nào tạo đường vượt kiểm soát không?
9. Cơ chế dùng secret ở đâu? Có dựa chủ yếu vào **tên route/thuật toán bí mật** thay vì khóa và chính sách kiểm chứng được không?
10. Với capability URL, quyền phát hành, scope, thời hạn, chia sẻ và cơ chế thu hồi có được xác định chính xác không?
11. Có test cross-tenant, thiếu quyền, thông điệp lỗi, retry, replay, sai trạng thái, payload lạ và side effect không?
12. Đã xem **quyền hiệu dụng** của worker, database, storage và pipeline thay vì tin tên role hoặc cấu hình lý thuyết chưa?
13. Contract và test có cập nhật khi thêm API version, scope, parser, cache hoặc đường xuất dữ liệu không?
14. Những điều **không thể kết luận từ black-box review** đã được ghi nhận cùng bằng chứng nội bộ cần bổ sung chưa?
15. Mỗi quyết định quan trọng có owner, ADR, điều kiện chấp nhận và lịch đánh giá lại không?

## Ghi nhớ

**Đánh giá thiết kế qua public interface** là cách kiểm tra xem một cơ chế bảo mật **còn đúng khi người khác biết hợp đồng và hành vi của nó** hay không. Theo nguyên tắc **Open Design**, hệ thống không dựa vào việc giấu URL, tên API hay thuật toán để thay thế xác thực, phân quyền và quản lý bí mật. Hãy mô tả **actor, action, resource, trust boundary, input/output, trạng thái và lỗi**, rồi kiểm thử cả request thành công lẫn đường bị từ chối, job nền, tải tệp và webhook. Kết quả public-interface review cần được **đối chiếu với code, policy, quyền hạ tầng và dữ liệu thực thi** khi rủi ro yêu cầu. Một thiết kế có thể giải thích và kiểm chứng là nền tảng để áp dụng các nguyên tắc an toàn một cách bền vững trước và sau triển khai.
