# Giảm security by obscurity

Một nhóm phát triển xây dựng chức năng xuất dữ liệu khách hàng. Họ đặt API tại đường dẫn `/private/x9Z8K-export`, không hiển thị liên kết trong giao diện và không viết tài liệu công khai. Nhóm cho rằng người ngoài sẽ không đoán ra URL nên chưa cần kiểm tra quyền theo người dùng. Sau này, đường dẫn xuất hiện trong log, tài liệu vận hành hoặc bản ứng dụng cũ. Bất kỳ ai biết URL đều có thể gọi API.

Sai lầm ở đây không nằm ở việc chọn một đường dẫn khó đoán. Sai lầm là **lấy sự khó đoán làm lý do bỏ qua kiểm soát bảo mật thiết yếu**.

Trong chương **Open design**, bài học **Giảm security by obscurity** hướng đến một yêu cầu nền tảng của thiết kế an toàn: **hệ thống vẫn phải bảo vệ tài sản khi người tấn công hiểu cơ chế hoạt động, biết tên endpoint, thấy định dạng dữ liệu hoặc đọc được phần thiết kế không phải bí mật**. Điều được phép giữ kín là những *bí mật có chủ đích* như khóa mã hóa, access token và credential, được quản lý theo vòng đời và chính sách rõ ràng — không phải các giả định mơ hồ rằng “chắc không ai biết đường này”.

Nguyên tắc này phối hợp với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy** và **giảm bề mặt tấn công**. Khi review một kiến trúc trước triển khai, ta phải xác định rõ: cơ chế nào thực sự ngăn hành vi trái phép và cơ chế nào chỉ khiến hành vi đó khó phát hiện hơn.

## 1. Security by obscurity là gì?

**Security by obscurity** là cách trông cậy vào việc chi tiết hoạt động của một hệ thống **không được biết đến** để tránh bị tấn công. Những chi tiết đó có thể là URL, cổng mạng, tên API, cấu trúc file, quy tắc tự chế, thứ tự gọi endpoint hoặc hành vi của một thư viện.

Các ví dụ thường gặp:

- Giấu endpoint quản trị dưới một URL khác thường nhưng không kiểm tra quyền.
- Cho phép truy xuất dữ liệu nếu request có một header “bí mật” cố định nhưng header có thể bị lộ hoặc sao chép.
- Tin rằng ID tài nguyên đủ dài và khó đoán nên người dùng không thể truy cập bản ghi của người khác.
- Tự viết thuật toán mã hóa, cho rằng vì không ai biết thuật toán nên dữ liệu sẽ an toàn.
- Đổi tên cổng dịch vụ hoặc không công bố API rồi bỏ qua xác thực, TLS hoặc giới hạn mạng.
- Giấu thông báo lỗi chi tiết khỏi người dùng nhưng vẫn cho phép thực hiện thao tác nguy hiểm.

Nếu một người tìm thấy chi tiết đã bị giấu, **đâu là biện pháp bảo vệ còn lại?** Nếu câu trả lời là “không còn gì”, thiết kế đang phụ thuộc vào obscurity theo cách nguy hiểm.

### Ba khái niệm phải phân biệt

| Khái niệm | Mục đích | Ví dụ | Có thể thay phân quyền không? |
| --- | --- | --- | --- |
| **Che giấu chi tiết triển khai** | Hạn chế thông tin không cần thiết hoặc giảm nhiễu | Không trả stack trace, không công bố banner phiên bản trên trang công khai | **Không** |
| **Dùng bí mật được quản lý** | Chứng minh quyền sở hữu credential hoặc bảo vệ dữ liệu bằng mật mã | Khóa riêng, session token có entropy đủ mạnh, API key được cấp riêng | Có thể là một thành phần xác thực/ủy quyền, nhưng vẫn cần giới hạn phạm vi và chính sách thích hợp |
| **Dựa vào bí mật của thiết kế** | Giả định đối thủ không biết cách hệ thống hoạt động | “Chỉ ai biết URL này mới được xuất toàn bộ dữ liệu” | **Không** — khi chi tiết bị lộ, quyền kiểm soát mất theo |

Không nên hiểu “giảm security by obscurity” là **công khai tất cả mọi thứ**. Bí mật hợp lệ cần được bảo vệ, và không cần công bố thông tin vận hành nhạy cảm như khóa, cấu hình production, sơ đồ mạng nội bộ chi tiết hoặc hướng dẫn khôi phục đặc quyền. Mấu chốt là **độ an toàn không được phụ thuộc vào việc những thông tin không phải credential vẫn mãi không bị biết đến**.

## 2. Nguyên tắc open design và tư tưởng Kerckhoffs

Trong mật mã học, một nguyên tắc được diễn đạt phổ biến là: **hệ mật mã phải duy trì an toàn ngay cả khi phương pháp hoạt động của nó được biết, miễn là khóa bí mật vẫn được bảo vệ**. Đây thường được gọi là *nguyên tắc Kerckhoffs*.

Ở cấp kiến trúc ứng dụng, có thể chuyển thành tư duy thực hành:

> Hãy giả định người tấn công biết sơ đồ luồng, quy ước API, tên vai trò, định dạng request, logic kiểm tra quyền và cách dữ liệu được lưu; hệ thống vẫn phải từ chối hành động không được ủy quyền.

Tư duy này không đòi mọi bản thiết kế phải được xuất bản công khai. Nó đòi **điều kiện an toàn có thể được giải thích và kiểm chứng mà không cần viện đến sự thiếu hiểu biết của kẻ tấn công**.

Một thiết kế thường mạnh hơn khi:

1. Cơ chế xác thực, phân quyền và mật mã dựa trên các nguyên tắc được hiểu rõ và đã được đánh giá rộng rãi.
2. Quyết định **allow/deny** có thể mô tả bằng chủ thể, hành động, tài nguyên và ngữ cảnh.
3. Các **bí mật thực sự** được quản lý độc lập với logic chương trình: sinh đủ ngẫu nhiên, lưu an toàn, luân phiên và thu hồi.
4. Người bảo trì, reviewer và đội kiểm thử có thể hiểu các giả định bảo mật, phát hiện trường hợp ngoại lệ và xác minh những ranh giới tin cậy.

### “Open design” không đồng nghĩa với “open source”

Một sản phẩm có mã nguồn đóng vẫn có thể tuân thủ open design nếu kiến trúc không dựa vào việc mã nguồn bị giấu. Ngược lại, dự án mã nguồn mở không tự động an toàn: quyền quá rộng, cấu hình sai hoặc quản lý khóa kém vẫn dẫn đến lỗ hổng.

Việc công khai đặc tả giao thức, tài liệu dành cho người dùng hoặc mã nguồn có thể tạo cơ hội kiểm tra độc lập, nhưng **không phải bằng chứng đầy đủ** rằng hệ thống an toàn. Đánh giá đúng vẫn cần threat model, kiểm thử, phân quyền và vận hành tốt.

## 3. Tại sao obscurity không phải ranh giới tin cậy?

Giả sử service trả dữ liệu khi request có header `X-Trusted-Client: yes`. Nếu header đến từ Internet, người gửi có thể tự đặt giá trị ấy; nó không chứng minh được danh tính hay quyền.

Tương tự:

- **URL ẩn** không chứng minh caller là quản trị viên.
- **IP nội bộ** không chứng minh tiến trình có quyền đọc tất cả dữ liệu; máy chủ nội bộ có thể bị xâm nhập.
- **Tên miền phụ khó đoán** không chứng minh kết nối hợp lệ.
- **UUID khó đoán** có thể làm việc dò ID khó hơn nhưng không chứng minh người gọi có quyền xem bản ghi cụ thể.
- **Ứng dụng mobile được obfuscate** không phải nơi lưu khóa bí mật lâu dài an toàn tuyệt đối; phần client do người dùng sở hữu có thể bị phân tích.
- **Một giao thức riêng** không bảo đảm tính bí mật hoặc toàn vẹn của dữ liệu.

Những tín hiệu trên có thể được dùng như **dữ liệu bổ trợ**, nhưng không thay thế việc xác minh danh tính và quyền tại điểm thực thi tin cậy.

### Sơ đồ ranh giới

```mermaid
flowchart LR
    C[Client / người ngoài] -->|URL, header, ID không đáng tin| E[Edge / API Gateway]
    E --> S[Service nghiệp vụ]
    S --> P{Policy: actor + action + resource}
    P -->|Deny / Unknown| X[Từ chối, không side effect]
    P -->|Allow| D[(Dữ liệu được giới hạn quyền)]
    K[Identity / key service đáng tin] -->|Bằng chứng được xác minh| S
```

Điểm cần bảo vệ là **quyết định tại service và tầng dữ liệu**, không phải việc giữ kín một route trước khi request tới gateway. Edge có thể chặn request bất thường, xác minh token hoặc hạn chế kết nối; service vẫn phải kiểm tra quyền phù hợp tài nguyên, còn data layer giới hạn quyền của workload.

## 4. Ví dụ 1: endpoint quản trị có tên bí mật

### 4.1. Anti-pattern: URL “riêng” là điều kiện được phép

```ts
// Ví dụ cố tình không an toàn — không dùng trong production.
app.post("/manage/9f6b2c42/rebuild-index", async (_req, res) => {
  await searchAdmin.rebuildAllIndexes();
  res.sendStatus(204);
});
```

Nếu chức năng này có quyền sửa hoặc xóa dữ liệu, điều kiện duy nhất ngăn người ngoài gọi nó là **không biết đường dẫn**. Một khi URL bị lộ qua log, history, tài liệu, mã client hoặc ghi chép nội bộ, điều kiện bảo vệ biến mất.

Đổi URL thành một chuỗi dài hơn không giải quyết nguyên nhân; chuỗi có thể được sao chép hoặc bị lộ ở cùng những nơi.

### 4.2. Thiết kế lại: quyền được thực thi độc lập với URL

```ts
// Pseudocode minh họa: authn, authz và audit phải được triển khai thật.
app.post("/admin/search/rebuild-index", async (req, res) => {
  const actor = await requireVerifiedPrincipal(req);

  if (!actor) return res.sendStatus(401);

  const permitted = await authorization.can({
    actor,
    action: "search.index.rebuild",
    resource: { type: "search-index", scope: "tenant" },
    context: { tenantId: actor.tenantId }
  });

  if (permitted !== true) {
    return res.sendStatus(403);
  }

  // Hàm được bảo vệ phải dùng quyền workload giới hạn,
  // ghi nhận audit theo chính sách và tránh chạy trùng ngoài ý muốn.
  const operation = await searchAdmin.requestRebuild({
    tenantId: actor.tenantId,
    requestedBy: actor.id
  });

  return res.status(202).json({ operationId: operation.id });
});
```

Ở thiết kế này:

- Tên route công khai hay bị biết đến **không làm thay đổi người được phép gọi**.
- Danh tính được xác minh; `actor` không lấy từ header vai trò do client tự gửi.
- Permission `search.index.rebuild` được kiểm tra trên **đúng phạm vi**. Một quản trị viên tenant không tự có quyền xây lại index của mọi tenant.
- Hành động có thể gây tốn tài nguyên cần hạn mức, cơ chế chống chạy trùng, ghi audit và quyền workload phù hợp.
- Nếu thành phần phân quyền không thể xác định kết quả, hệ thống **không thực hiện** tác vụ.

Có thể tiếp tục giới hạn endpoint bằng mạng quản trị hoặc VPN, yêu cầu xác thực mạnh hơn, rate limiting và công cụ vận hành được phê duyệt. Đó là **phòng vệ chiều sâu**, không phải cách thay thế phân quyền.

### 4.3. Bài học từ phép so sánh

| Tiêu chí | Chỉ dựa vào URL bí mật | Thiết kế theo open design |
| --- | --- | --- |
| Khi URL bị lộ | Người biết URL có thể kích hoạt chức năng | URL không phải bằng chứng được phép |
| Phân quyền theo người và tài nguyên | Không có | Có principal, action, resource và policy |
| Thu hồi quyền của một người | Phải đổi URL hoặc khóa chức năng cho tất cả | Thu hồi credential/role của người đó |
| Audit | Khó biết ai thực hiện | Gắn request với danh tính đã xác minh |
| Khi policy gặp lỗi | Không có điều kiện để bảo vệ | Từ chối an toàn |
| Rủi ro còn lại | Lộ URL là sự cố nghiêm trọng | Vẫn cần bảo vệ credential, logic phân quyền và các đường bypass |

## 5. Ví dụ 2: ID khó đoán không thay thế phân quyền tài nguyên

Một API đọc hồ sơ có endpoint `GET /documents/:id`. Mỗi tài liệu có ID ngẫu nhiên dài. Nhóm cho rằng người dùng không thể đoán được ID của tài liệu khác, nên bỏ kiểm tra owner và tenant.

Đây là tình huống có thể dẫn đến **Broken Object Level Authorization (BOLA/IDOR)**: khi một ID hợp lệ bị chia sẻ, xuất hiện trong log, referrer, lịch sử hoặc bị lộ qua nguồn khác, người gọi có thể xem tài liệu ngoài quyền.

**Sai:**

```ts
// Sai: ID ngẫu nhiên không phải giấy phép truy cập.
async function getDocument(req, res) {
  const doc = await documents.findById(req.params.id);
  if (!doc) return res.sendStatus(404);
  return res.json(doc);
}
```

**Thiết kế tốt hơn:**

```ts
async function getDocument(req, res) {
  const actor = await requireVerifiedPrincipal(req);
  if (!actor) return res.sendStatus(401);

  // Truy vấn với tenant được xác minh từ server-side identity.
  const doc = await documents.findInTenant(
    req.params.id, actor.tenantId
  );
  if (!doc) return res.sendStatus(404);

  const permitted = await authorization.can({
    actor, action: "document.read", resource: doc
  });
  if (permitted !== true) return res.sendStatus(404);

  return res.json(documentPresenter.allowedFields(doc, actor));
}
```

**Chú ý:** `404` ở đường từ chối có thể được chọn để tránh tiết lộ sự tồn tại của bản ghi; cần chính sách nhất quán. Phải kiểm tra phân quyền cả ở **đường export, preview, tải đính kèm, job nền, cache và object storage**, không chỉ trong handler minh họa.

### Khi nào ID khó đoán vẫn có giá trị?

ID không tuần tự và khó đoán có thể hạn chế khả năng **liệt kê hàng loạt tài nguyên bằng cách tăng ID**. Đây là lớp bổ sung hữu ích, đặc biệt nếu hệ thống từng để lộ số lượng đối tượng qua ID tuần tự. Nhưng nó không loại bỏ yêu cầu kiểm tra quyền.

Mặt khác, **capability URL** hoặc link chia sẻ có token ngẫu nhiên mạnh là một mô hình ủy quyền có chủ đích: sở hữu token có thể là bằng chứng cho **quyền đã được cấp qua token đó**. Khi dùng mô hình này, token phải được coi là **credential** và quản lý tương ứng: scope nhỏ, thời hạn hợp lý, khả năng thu hồi khi cần, entropy đủ cao, tránh lộ vào log hoặc referrer, và không dùng cho dữ liệu mà chính sách cấm chia sẻ dạng bearer. Điều này khác căn bản với giả định “chắc không ai biết ID”.

## 6. Ví dụ 3: mật mã cần bí mật khóa, không cần bí mật thuật toán

Một hệ thống tạo định dạng mã hóa tự chế bằng cách đổi thứ tự byte, thay ký tự và thêm một chuỗi chỉ đội phát triển biết. Nhóm cho rằng kẻ tấn công không thể giải mã vì chưa biết cách xáo trộn.

Đây là **thất bại ở cấp thiết kế**. Một thuật toán không được đánh giá rộng rãi có thể gặp lỗi nghiêm trọng về tính bí mật, tính toàn vẹn, quản lý nonce, xử lý khóa hoặc chống giả mạo. Việc giấu cách hoạt động không thay thế các thuộc tính mật mã này.

Cách tiếp cận tốt hơn:

1. Chọn cơ chế mật mã đã được chuẩn hóa và thư viện uy tín, phù hợp với mô hình đe dọa và yêu cầu sản phẩm.
2. Dùng **authenticated encryption (AEAD)** hoặc cơ chế có bảo vệ tính toàn vẹn khi cần bảo vệ dữ liệu mã hóa khỏi bị sửa.
3. Sinh và quản lý khóa theo yêu cầu bảo mật; tách khóa khỏi mã nguồn, cấu hình công khai và image ứng dụng.
4. Xác định rõ quyền dùng khóa, vòng đời, thay khóa, backup và phương án phục hồi; tránh một credential dùng cho mọi tenant và mọi môi trường nếu không cần.
5. Kiểm tra hành vi khi xác thực dữ liệu mã hóa thất bại: không giải mã hoặc xử lý tiếp như dữ liệu hợp lệ.

Một hợp đồng API ở mức khái niệm:

```text
encrypt(data, keyReference, authenticatedContext) -> ciphertext
decrypt(ciphertext, keyReference, authenticatedContext) -> plaintext | error

Tính an toàn đến từ:
  cơ chế mật mã được đánh giá + khóa bí mật được quản lý
  + nonce/IV đúng yêu cầu + kiểm tra xác thực + quyền dùng khóa

KHÔNG đến từ:
  "người ngoài không biết format hoặc cách chúng tôi xáo trộn dữ liệu"
```

Không nên tự triển khai thuật toán mã hóa hay tự tạo “mã hóa tăng cường” bằng các phép biến đổi bí mật. Cũng không nên nghĩ rằng dùng thuật toán phổ biến là đủ: **khóa nằm trong repository hoặc quyền KMS quá rộng vẫn làm mất an toàn**.

## 7. Phân biệt thông tin nên công khai được với bí mật phải bảo vệ

Một câu hỏi thường gặp: “Nếu không dựa vào obscurity thì có cần công khai hệ thống không?” Câu trả lời là không. Cần **phân loại thông tin** đúng vai trò.

| Thông tin | Nguyên tắc xử lý | Lý do |
| --- | --- | --- |
| Thuật toán mật mã, giao thức và quy tắc phân quyền ở mức thiết kế | Có thể kiểm tra độc lập; không được cần giữ bí mật để an toàn | Cho phép phản biện và đánh giá độ đúng |
| Tài liệu API dành cho người dùng được cấp quyền | Mô tả rõ hợp đồng, lỗi, giới hạn và cơ chế auth | Giúp client triển khai đúng, giảm đường sử dụng sai |
| Danh sách endpoint công khai | Không coi tên/đường dẫn là credential | Biết URL không được suy ra quyền |
| Access token, session secret, private key, API key | Bảo vệ như credential; hạn chế truy cập, luân phiên, thu hồi | Khi bị lộ có thể trao khả năng truy cập |
| Sơ đồ mạng nội bộ production chi tiết, vị trí credential | Chia sẻ theo nhu cầu công việc, không phát tán vô điều kiện | Có thể hỗ trợ tấn công hoặc tiết lộ dữ liệu vận hành |
| Thông tin lỗi/stack trace | Nội dung công khai tối thiểu; log nội bộ có kiểm soát | Tránh tiết lộ secret hoặc dữ liệu nhạy cảm |
| Cấu hình chính sách thực thi | Có thể review bởi người có thẩm quyền, bảo vệ tính toàn vẹn và kiểm soát thay đổi | Không phụ thuộc việc người ngoài không biết policy |
| Báo cáo lỗ hổng chưa được khắc phục | Quy trình tiếp nhận, phân loại và công bố có phối hợp | Tránh tiết lộ rủi ro đang tồn tại một cách không cần thiết |

**Open design nhắm đến tính đúng của cơ chế**, không phải yêu cầu tiết lộ bí mật vận hành. Việc không công khai log nhạy cảm, secret, địa chỉ nội bộ hay thông tin có thể gây hại là một thực hành bảo mật phù hợp, miễn là hệ thống **không lấy sự giấu kín ấy làm kiểm soát duy nhất**.

## 8. Đánh giá ranh giới tin cậy khi loại bỏ obscurity

Thay vì hỏi “người ngoài có biết đường gọi không?”, hãy xác định **chủ thể thực sự có thể chạm đến gì** và **mỗi bước lấy quyết định quyền từ đâu**.

### Bước 1 — Xác định tài sản và hành động quan trọng

Ví dụ:

- Tài sản: hóa đơn, tài khoản người dùng, báo cáo tài chính, token, khóa bí mật.
- Hành động: đọc, xuất, xóa, cấp vai trò, thực thi job, thay đổi cấu hình.
- Chủ thể: người dùng, quản trị viên tenant, service, worker, đối tác tích hợp.

### Bước 2 — Vẽ luồng dữ liệu và biên tin cậy

```mermaid
flowchart TD
    U[Client chưa đáng tin] --> E[Edge: TLS / quota / routing]
    E --> A[Service xác thực principal]
    A --> Z{Authorization: actor + action + resource}
    Z -->|Deny / Unknown| N[Từ chối]
    Z -->|Allow| B[Business service]
    B --> D[(DB với quyền tối thiểu)]
    B --> O[Object storage có scope]
    B --> K[Key service giới hạn quyền]
    W[Worker / queue] -->|Đường riêng cần xác thực| B
```

Tại mỗi biên, xem dữ liệu nào chưa đáng tin:

- Request có thể chứa URL, tenant ID, role, header và body giả.
- Token có thể hết hạn, sai issuer/audience hoặc bị thu hồi tùy mô hình.
- Job nền có thể được kích hoạt từ message không đáng tin hoặc producer không được ủy quyền.
- Database và object storage có thể tồn tại đường đọc trực tiếp không qua API.
- Key service và secret manager chứa credential hợp lệ, nhưng quyền gọi phải gắn đúng workload.

### Bước 3 — Dùng câu hỏi “giả định đã bị lộ”

Cho mỗi kiểm soát, đặt giả thuyết:

> Người tấn công đã biết route, tên resource, định dạng request, quy tắc nghiệp vụ được mô tả trong tài liệu và cấu trúc các thành phần. Họ **chưa có** credential hợp lệ hoặc quyền cần thiết. Điều gì ngăn thao tác trái phép?

Nếu một bước chỉ trả lời “không ai biết tên này”, đó là điểm phụ thuộc vào obscurity cần sửa. Nếu câu trả lời là “hệ thống xác minh token, kiểm tra scope và chính sách theo đối tượng, rồi data layer giới hạn quyền”, đó là các kiểm soát rõ ràng và có thể kiểm chứng.

### Bước 4 — Xem trường hợp credential bị lộ

Open design không có nghĩa chỉ giả định đối phương không thể lấy được bất kỳ secret nào. Cần thêm tình huống **một credential bị lộ** để đánh giá phòng vệ chiều sâu:

- Token có đúng **audience, scope, thời hạn** và khả năng thu hồi không?
- Một API key của service A có thể gọi API quản trị của service B không?
- Khi tài khoản tenant A bị chiếm, có thể đọc dữ liệu tenant B không?
- Service bị chiếm có thể lấy toàn bộ khóa mã hóa hoặc xuất dữ liệu của mọi tenant không?

Đây là nơi **least privilege, cô lập dữ liệu, quản lý secret và audit** giảm thiệt hại, kể cả khi một biện pháp đã mất.

## 9. Khi nào che giấu thông tin vẫn hữu ích?

Không nên cực đoan kết luận mọi hình thức giảm lộ thông tin là vô ích. Một số cách có giá trị **bổ trợ**, miễn là không thay các kiểm soát bắt buộc.

### 9.1. Giảm tiết lộ lỗi và fingerprint

Phản hồi lỗi cho người dùng có thể chỉ trả thông báo cần thiết và mã tương quan, còn stack trace được gửi đến nơi log an toàn. Hạn chế tiết lộ phiên bản, đường dẫn filesystem hoặc cấu trúc nội bộ giúp giảm dữ liệu có sẵn cho người tấn công. Tuy nhiên, hành động trái phép vẫn phải bị chặn khi họ biết được những chi tiết ấy.

### 9.2. Đổi tên hoặc giới hạn đường quản trị

Đặt admin endpoint ở miền/mạng riêng, sau xác thực mạnh và network policy phù hợp có thể giảm bề mặt bị tiếp cận. **Giá trị nằm ở giới hạn truy cập và quyền**, không nằm ở tên miền khó đoán. Đổi tên đường dẫn có thể giảm một số request quét tự động, nhưng không nên coi đó là chứng cứ phân quyền.

### 9.3. ID khó đoán và liên kết tạm thời

ID ngẫu nhiên có thể làm khó việc liệt kê. Link chia sẻ có token ngẫu nhiên có thể là capability hợp lệ nếu được thiết kế như credential. Trong cả hai trường hợp, cần đánh giá phạm vi, vòng đời, nơi token bị lộ và quyền được chuyển giao.

### 9.4. Giảm bề mặt tấn công thực sự

Không triển khai tính năng debug ở production, không mở cổng quản trị từ Internet và không đóng gói tool không cần thiết sẽ **loại bỏ khả năng bị khai thác**, chứ không chỉ giấu nó. Điều này hiệu quả hơn việc để tính năng nguy hiểm hoạt động rồi hy vọng người ngoài không tìm được.

**Quy tắc thực hành:** che giấu một chi tiết có thể giảm độ thuận tiện cho đối thủ, nhưng không được là lý do bỏ xác thực, phân quyền, bảo vệ dữ liệu hoặc giới hạn mạng.

## 10. Các phản ví dụ cần đánh giá kỹ

| Phát biểu trong review | Rủi ro ẩn sau | Câu hỏi thay thế |
| --- | --- | --- |
| “Endpoint này không public trong tài liệu nên an toàn.” | URL có thể lộ hoặc bị gọi trực tiếp | Nếu đã biết endpoint, ai được thực hiện hành động? |
| “Chỉ mạng nội bộ gọi được nên không cần auth.” | Một host nội bộ hoặc đường proxy có thể bị lạm dụng | Danh tính workload và quyền theo API được kiểm tra ở đâu? |
| “ID là UUID nên không thể đoán.” | ID có thể lộ; chưa chứng minh quyền | Dù biết ID, actor có được đọc đúng đối tượng này không? |
| “Token là header bí mật chung cho mọi đối tác.” | Một đối tác bị lộ secret ảnh hưởng tất cả | Credential có riêng theo đối tác, scope, thời hạn và thu hồi không? |
| “Mã hóa do chúng tôi tự phát triển nên an toàn.” | Cơ chế có thể có lỗi dù chưa bị công bố | Có dùng mật mã chuẩn, thư viện được kiểm chứng và quản lý khóa đúng không? |
| “App mobile đã obfuscate, không ai lấy được secret.” | Client có thể bị phân tích hoặc trích xuất | Secret dài hạn có bắt buộc đặt trên client không? |
| “WAF đã chặn kiểu request bất thường.” | WAF không bảo vệ toàn bộ logic nghiệp vụ | Service có ngăn hành động trái phép khi WAF bỏ sót không? |
| “Nếu auth lỗi, vẫn cho phép user có URL đặc biệt.” | Fail-open qua đường dự phòng | Có giữ deny-by-default khi không xác minh được quyền không? |
| “Chỉ admin mới biết cách vận hành endpoint.” | Kiến thức vận hành bị nhầm thành phân quyền | Có principal đã xác minh và hành động được audit không? |

Một API key hay capability token mạnh **có thể** là cơ chế xác thực/ủy quyền phù hợp nếu thiết kế và quản lý đúng. Vấn đề nằm ở việc dùng **chuỗi cố định, không scope, không vòng đời và dựa vào giả định không ai biết** thay cho kiểm soát thực sự.

## 11. Quy trình cải tiến hệ thống đang phụ thuộc vào obscurity

### Bước 1 — Kiểm kê các giả định “người ngoài không biết”

Rà soát tài liệu thiết kế, code review, biểu đồ route, config, client mobile, cron, network và service nội bộ. Tìm những câu như:

- “Endpoint này chỉ dùng nội bộ nên không cần kiểm tra quyền.”
- “Tên API rất khó đoán.”
- “Header được hardcode trong ứng dụng nên chỉ client thật mới gửi được.”
- “Dữ liệu mã hóa có format riêng, nên không cần quản lý khóa phức tạp.”
- “User không thể đoán ID của người khác.”
- “Chúng ta chỉ có một đối tác biết cách gọi.”

Mỗi giả định cần được ghi lại cùng tài sản được bảo vệ, nguy cơ khi bị lộ, chủ sở hữu và những lớp bảo vệ đang tồn tại.

### Bước 2 — Định nghĩa bất biến độc lập với sự giấu kín

Ví dụ:

> Một người dùng thuộc tenant A không thể xuất dữ liệu riêng của tenant B, ngay cả khi biết tất cả endpoint, ID và định dạng request.

Hoặc:

> API quản trị chỉ thực thi tác vụ khi principal được xác minh có permission tương ứng trên đúng tài nguyên; mọi trạng thái quyền không xác định đều từ chối.

Đây là các tiêu chí **có thể kiểm thử** và không cần biết kẻ tấn công có tìm ra endpoint hay không.

### Bước 3 — Thay giả định bằng kiểm soát có trách nhiệm rõ

| Phụ thuộc cũ | Kiểm soát nên thiết kế |
| --- | --- |
| URL ẩn để bảo vệ tác vụ | Xác thực, phân quyền theo action/resource, giới hạn mạng và audit |
| ID không đoán được để hạn chế đọc | Query theo tenant được xác minh, object-level authorization |
| Chuỗi shared secret cài trong client | Định danh và credential phù hợp mô hình client; hạn chế scope, thời hạn, quyền; không nhúng secret tin cậy dài hạn vào client công khai |
| Giao thức mã hóa tự chế | Thư viện và cơ chế mật mã được đánh giá, quản lý khóa |
| Chỉ kiểm tra IP hoặc header | Xác thực nguồn và quyền workload; policy mạng là lớp hỗ trợ |
| Tài liệu API không công khai | Contract auth/authz, kiểm thử âm tính, rate limiting và monitoring |
| Chế độ debug ít người biết | Không triển khai ở production nếu không cần; nếu cần thì bảo vệ bằng danh tính, quyền và đường vận hành riêng |

### Bước 4 — Triển khai kiểm soát trước khi bỏ cách cũ

Nếu dịch vụ đang hoạt động, cần lưu ý **tương thích và thay đổi hành vi**. Chẳng hạn, khi API cũ chỉ dùng secret chung, việc chuyển sang credential riêng mỗi đối tác có thể cần quy trình cấp khóa, thời hạn chuyển đổi, theo dõi caller và thu hồi chuỗi cũ.

Không nên vô tình tạo ra một giai đoạn mà cả cơ chế cũ lẫn cơ chế mới đều cấp quyền vô điều kiện. Giữ đường legacy phải có thời hạn, chủ sở hữu và ràng buộc giảm rủi ro tương ứng. Với rủi ro nghiêm trọng, cân nhắc đóng đường cũ sớm và thông báo theo quy trình.

### Bước 5 — Giảm bề mặt tấn công và quản lý bí mật

Bỏ route/debug feature không cần, giới hạn network egress/ingress, thu hồi credential dùng chung, loại secret khỏi log và client, giảm quyền DB/service và tách môi trường. Một hệ thống không còn khả năng thực thi tác vụ nguy hiểm dễ bảo vệ hơn một hệ thống có tác vụ ấy nhưng chỉ giấu endpoint.

### Bước 6 — Kiểm thử trong giả định “thiết kế đã bị biết”

Chuẩn bị tình huống giả lập đối phương biết:

- Toàn bộ URL và method.
- Định dạng request và tên trường.
- Cấu trúc ID và luồng trạng thái.
- Các vai trò và điều kiện nghiệp vụ được tài liệu hóa.
- Những API nội bộ hoặc worker có thể được truy cập từ một vị trí thử nghiệm được phép.

Sau đó xác minh **không có credential/không đủ quyền** thì không thể thực hiện hành động được bảo vệ, kể cả qua đường phụ.

## 12. Ma trận kiểm thử và tiêu chí chấp nhận

| Trường hợp thử | Kết quả mong đợi |
| --- | --- |
| Người ngoài biết chính xác URL admin nhưng không có token | Không thực thi chức năng admin |
| Người dùng có token hợp lệ nhưng thiếu permission admin | Bị từ chối, không side effect |
| User A biết ID tài liệu của tenant B | Không đọc/xuất được dữ liệu tenant B |
| Client tự gửi header `X-Role: admin` | Header không được xem là danh tính đã xác thực |
| Service nội bộ gọi API quản trị nhưng thiếu scope | Từ chối dù kết nối đến từ mạng nội bộ |
| Token đã hết hạn hoặc sai audience | Từ chối theo chính sách xác thực |
| Token chia sẻ đã thu hồi hoặc hết hạn | Không tiếp tục truy cập qua capability ấy |
| WAF không chặn request thử nghiệm | Service và data layer vẫn ngăn thao tác trái phép |
| Policy service timeout hoặc không có rule | Không tự cấp quyền |
| Nội dung mã hóa bị sửa hoặc không được xác thực | Không xử lý plaintext như hợp lệ |
| API cũ không còn dùng được sau chuyển đổi | Không có đường bypass quyền cũ |
| Log và response lỗi | Không làm lộ token, private key, dữ liệu nhạy cảm hoặc thông tin vận hành quá mức |

### Tiêu chí Given–When–Then

```gherkin
Scenario: Biết đường dẫn quản trị không đủ để thực thi
  Given endpoint quản trị đã được biết đầy đủ
  And client không có danh tính hoặc permission hợp lệ
  When client gọi endpoint với request đúng định dạng
  Then server từ chối hành động
  And không có thay đổi quản trị nào xảy ra

Scenario: ID ngẫu nhiên không thay cho quyền sở hữu
  Given người dùng A thuộc tenant A
  And A biết ID hợp lệ của tài liệu thuộc tenant B
  When A gọi API đọc hoặc export tài liệu ấy
  Then hệ thống không trả nội dung thuộc tenant B

Scenario: Request nội bộ vẫn cần quyền
  Given workload X có kết nối mạng tới service Y
  And X không có scope để gọi thao tác Y.admin
  When X gọi API quản trị của Y
  Then Y từ chối mà không thực thi tác vụ

Scenario: Fail securely khi không xác minh được quyền
  Given thành phần xác minh policy không phản hồi
  When một request có URL và cấu trúc hợp lệ gọi thao tác nhạy cảm
  Then hệ thống không cho phép thao tác
  And lỗi được ghi nhận theo chính sách quan sát bảo mật
```

Ngoài mã HTTP `401`/`403`/`404` theo hợp đồng, cần kiểm tra **không có tác dụng phụ**: dữ liệu không bị xuất, trạng thái không bị đổi, job không được tạo, token không được phát hành và không có bản sao dữ liệu bị lộ. Một API trả lỗi sau khi thao tác nguy hiểm đã chạy vẫn không đạt tiêu chí.

## 13. Đánh giá một thiết kế bằng ADR

Một **Architecture Decision Record (ADR)** ngắn về việc loại bỏ security by obscurity có thể chứa:

1. **Bối cảnh:** tài sản và nhu cầu nghiệp vụ, ví dụ endpoint export dữ liệu cho đối tác.
2. **Giả định cũ:** đối tác biết URL riêng; không có kiểm tra theo đối tác hoặc loại dữ liệu.
3. **Đe dọa:** URL bị lộ, đối tác bị xâm nhập, client giả mạo hoặc một API nội bộ được gọi trực tiếp.
4. **Bất biến:** không đối tác nào được xuất dữ liệu ngoài scope và tenant đã phê duyệt.
5. **Phương án:** credential riêng theo đối tác, xác thực nguồn, chính sách trên tài nguyên, quota và audit; quyền DB giới hạn.
6. **Bí mật được quản lý:** vị trí cấp phát token, scope, vòng đời, cách thu hồi; tuyệt đối không nhúng khóa quản trị vào app công khai.
7. **Ranh giới và đường bypass:** gateway, service, export worker, object storage, CDN và kho dữ liệu.
8. **Xử lý lỗi:** token không xác minh được hoặc policy lỗi thì không xuất dữ liệu; báo lỗi phù hợp.
9. **Kiểm chứng:** test endpoint đã biết, sai quyền, sai tenant, credential hết hạn, lỗi policy, xuất qua đường phụ.
10. **Đánh đổi:** chi phí cấp credential, độ trễ policy, khả năng vận hành, quy trình chuyển đối tác khỏi API cũ.

Cách ghi này buộc nhóm chứng minh **bảo vệ còn hiệu lực khi thông tin thiết kế bị biết**, thay vì chỉ tuyên bố “hệ thống nội bộ đủ kín”.

## 14. Những ngộ nhận thường gặp

**“Open design bắt buộc public source code.”** Không. Nguyên tắc yêu cầu cơ chế không phụ thuộc vào việc thiết kế bị giấu, không quy định mô hình cấp phép hoặc công bố mã nguồn.

**“Mọi bí mật đều là security by obscurity.”** Không. Khóa mật mã, token và credential được thiết kế để bí mật, với các yêu cầu entropy, quyền và vòng đời rõ ràng. Lỗi nằm ở việc coi một tên route hoặc format nội bộ là điều kiện bảo mật đủ mạnh.

**“Đổi tên endpoint không có tác dụng gì.”** Nó có thể giảm một số lần quét tự động hoặc lộ thông tin không cần thiết, nhưng tác dụng đó bổ trợ và không thay thế kiểm soát quyền.

**“Có mã hóa là an toàn dù khóa nằm trong mã client.”** Thuật toán mạnh không giúp khi khóa bị lộ hoặc mọi người dùng có thể lấy cùng một khóa. Phải thiết kế quyền dùng khóa và cách giữ bí mật thực tế.

**“Không có API docs thì không thể bị khai thác.”** Client, traffic, log, SDK hoặc binary có thể giúp khám phá giao thức. Bảo vệ đúng phải chịu được giả định request hợp lệ được gửi bởi người không có quyền.

**“UUID là secret.”** UUID dùng làm định danh thông thường không phải credential. Nếu một giá trị ngẫu nhiên được cố ý dùng làm bearer capability, phải thiết kế và bảo vệ nó như credential — hai trường hợp không được nhầm.

**“Mạng riêng đã xác thực mọi workload.”** Vị trí mạng không chứng minh quyền nghiệp vụ. Cần xác thực giữa dịch vụ và hạn chế IAM/network theo nhiệm vụ.

**“Chỉ cần công khai thuật toán để có bảo mật tốt.”** Công khai giúp khả năng đánh giá, nhưng bảo mật vẫn phụ thuộc vào implementation, khóa, cấu hình, phân quyền và khả năng cập nhật.

## 15. Tình huống tự luyện

### Tình huống A — Đường dẫn reset mật khẩu

Một ứng dụng tạo đường dẫn reset ngẫu nhiên và dài, gửi tới email người dùng. Có người kết luận đây là “security by obscurity”, nên muốn bỏ token và chỉ xác nhận địa chỉ email.

*Gợi ý:* token reset có thể là **credential tạm thời hợp lệ** nếu đủ ngẫu nhiên, một lần sử dụng, hết hạn, gắn đúng account/action, truyền và lưu phù hợp. Chỉ biết email không phải bằng chứng quyền reset. Cần phân biệt capability token với URL admin ẩn không có quyền.

### Tình huống B — Admin API không công bố

Endpoint xuất toàn bộ hóa đơn dùng path khó đoán, chỉ được gọi từ một script nội bộ. Service không xác thực script hay giới hạn dữ liệu.

*Gợi ý:* người biết URL hoặc truy cập được mạng nội bộ có thể gọi. Cần danh tính workload, permission export, scope tenant, hạn mức, audit và quyền dữ liệu giới hạn; nếu không cần tính năng, loại bỏ đường này.

### Tình huống C — Mã hóa định dạng tự viết

Một nhóm dùng phép XOR với một chuỗi cố định rồi base64 và gọi đó là “mã hóa nội bộ”. Không ai ngoài nhóm biết công thức.

*Gợi ý:* đây không phải biện pháp mã hóa đáng tin cậy. Cần thay bằng cơ chế mật mã chuẩn với thư viện phù hợp, bảo vệ tính toàn vẹn khi cần và quản lý khóa; không dựa vào giấu thuật toán.

### Tình huống D — Client biết toàn bộ API

Người kiểm thử có source code ứng dụng mobile và biết các endpoint. Họ sử dụng tài khoản user bình thường để gửi request thay đổi role admin.

*Gợi ý:* tài khoản đã đăng nhập không tự có quyền thay đổi role. Server phải kiểm tra permission, nguồn actor, phạm vi tenant, điều kiện phê duyệt và quyền IAM; việc giấu request trong app là vô nghĩa về phân quyền.

### Tình huống E — Object ID và khả năng chia sẻ

Một hệ thống lưu hồ sơ riêng tư dùng ID ngẫu nhiên nhưng cũng cho tạo link xem có token một lần. Chủ sở hữu hỏi vì sao ID không được coi là secret nhưng link token lại có thể cấp quyền.

*Gợi ý:* ID thông thường chỉ dùng định vị tài nguyên và không biểu diễn ủy quyền; bearer capability được tạo qua quyết định chia sẻ có chủ ý, có scope, entropy, hạn dùng và cơ chế thu hồi. Không dùng token chia sẻ cho dữ liệu mà chính sách bắt buộc phải xác thực người nhận.

## 16. Checklist đánh giá trước khi triển khai

1. Có chức năng nào được bảo vệ chỉ vì **URL, tên file, cổng, header hoặc quy tắc xử lý chưa được công bố** không?
2. Nếu người ngoài biết đầy đủ cấu trúc API và luồng nghiệp vụ, hệ thống có vẫn xác thực và phân quyền đúng không?
3. Mọi thao tác nhạy cảm có kiểm tra **principal, action, resource, tenant và trạng thái nghiệp vụ** cần thiết không?
4. Identity và quyền từ client/queue/header có được xác minh tại ranh giới tin cậy không?
5. Các bí mật thực sự có đủ entropy, scope tối thiểu, thời hạn, lưu trữ an toàn và khả năng thu hồi không?
6. Có credential, khóa hoặc API key đặc quyền nào bị nhúng trong ứng dụng client hoặc repository không?
7. Mật mã có dùng cơ chế và thư viện được đánh giá, với kiểm tra tính toàn vẹn và quản lý khóa phù hợp không?
8. API nội bộ, worker, object storage, cache, CDN và kết nối DB trực tiếp có kiểm soát không phụ thuộc “ít người biết” không?
9. Khi policy hoặc xác thực lỗi, hệ thống có **giữ mặc định từ chối** cho những thao tác cần quyền không?
10. Những chức năng nguy hiểm không cần thiết có thể được **loại bỏ khỏi runtime** thay vì chỉ giấu đi không?
11. Đã kiểm thử với giả định endpoint/format/ID đã bị biết và thử các đường bypass chưa?
12. Có ghi ADR, threat model, các giả định cần đúng và bằng chứng về hành vi không có tác dụng phụ trái phép chưa?
13. Các thông tin vận hành nhạy cảm và secret có được bảo vệ mà không trở thành “cơ chế bảo mật duy nhất” không?
14. Có cách tiếp nhận và xử lý báo cáo lỗ hổng để cải thiện thiết kế theo thời gian không?

## Ghi nhớ

- **Open design** khuyến khích cơ chế an toàn **ngay cả khi người tấn công hiểu cách nó hoạt động**; không yêu cầu công bố mọi bí mật hoặc mã nguồn.
- **Security by obscurity** trở nên nguy hiểm khi chi tiết chưa được biết đến là **điều kiện bảo vệ duy nhất**.
- **Khóa, credential và capability token** là các bí mật có chủ đích; phải được sinh, giới hạn, lưu, luân phiên và thu hồi thích hợp.
- Một **URL khó đoán, UUID, header đặc biệt, cổng lạ hoặc giao thức riêng** không thay thế xác thực, phân quyền và kiểm soát ranh giới tin cậy.
- Thiết kế cần **mặc định an toàn, đặc quyền tối thiểu và phòng vệ chiều sâu**, cùng kiểm thử trường hợp đối phương đã biết toàn bộ đường xử lý.

Khi review một kiến trúc, hãy đặt câu hỏi: **“Nếu ngày mai sơ đồ, tên endpoint và định dạng request của hệ thống bị công bố, cơ chế nào vẫn ngăn người không có quyền truy cập hoặc thay đổi tài sản?”** Câu trả lời phải là những kiểm soát có thể giải thích, kiểm thử và vận hành — không phải “chắc không ai tìm ra”.
