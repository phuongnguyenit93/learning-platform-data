# Authentication khác authorization thế nào?

Trong một hệ thống có đăng nhập, **authentication (xác thực)** giúp trả lời “ai đang thực hiện yêu cầu?”, còn **authorization (cấp quyền/phân quyền)** trả lời “chủ thể đó có được thực hiện hành động này trên tài nguyên này, trong ngữ cảnh hiện tại, hay không?”. Hai quyết định liên quan nhưng độc lập: **đăng nhập thành công không đồng nghĩa với có quyền truy cập mọi dữ liệu hoặc chức năng**.

Bài học này đặt hai khái niệm vào bối cảnh dịch vụ có người dùng, vai trò, quyền trên từng đối tượng và nhiều tenant (tổ chức/khách hàng sử dụng chung nền tảng). Mục tiêu là biết đặt kiểm tra quyền ở phía server, xác định chính sách được áp dụng và phát hiện các lỗ hổng truy cập khi kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt đầu vào, kết quả và trách nhiệm của authentication (AuthN) và authorization (AuthZ).
- Diễn giải một quyết định cấp quyền qua bốn thành phần **chủ thể – hành động – tài nguyên – ngữ cảnh**.
- Hiểu vì sao quyền theo vai trò (RBAC) chưa đủ để kiểm soát dữ liệu theo chủ sở hữu hoặc tenant; nhận biết khi nào cần thêm thuộc tính (ABAC) và quan hệ với đối tượng.
- Đặt kiểm tra quyền tại server cho từng thao tác; giải thích được các phản hồi HTTP 401, 403 và trường hợp dùng 404 để tránh làm lộ sự tồn tại của tài nguyên.
- Thiết kế ca kiểm thử cho truy cập ngang quyền, vượt quyền theo chức năng và truy cập chéo tenant.

## 2. Hai câu hỏi khác nhau trên cùng một yêu cầu

Giả sử An đăng nhập vào hệ thống quản lý đơn hàng và gọi API xem đơn hàng số 812. Server cần giải quyết hai câu hỏi:

1. **AuthN – Đây có thực sự là yêu cầu của An không?** Server xác minh phiên đăng nhập hoặc thông tin xác thực đi kèm, rồi xác lập danh tính đáng tin cậy cho yêu cầu.
2. **AuthZ – An có được đọc đơn hàng 812 không?** Server xét quyền đọc, chủ sở hữu, tenant và các điều kiện liên quan đến đơn hàng 812. Nếu không được phép, server từ chối dù An đã đăng nhập đúng.

| Tiêu chí | Authentication (AuthN) | Authorization (AuthZ) |
|---|---|---|
| Câu hỏi trọng tâm | Ai đang gửi yêu cầu? Danh tính được chứng minh ra sao? | Chủ thể được làm gì với tài nguyên nào, trong điều kiện nào? |
| Dữ liệu thường dùng | Mật khẩu, passkey, MFA, phiên, token đã được xác minh | Chủ thể, quyền/vai trò, hành động, thuộc tính tài nguyên, tenant, ngữ cảnh |
| Đầu ra | Danh tính hoặc principal đã xác thực; hoặc thất bại | Quyết định cho phép/từ chối, có thể kèm lý do và phạm vi |
| Cơ chế tiêu biểu | Đăng nhập, SSO/OpenID Connect, kiểm tra phiên và token | RBAC, ABAC, kiểm tra ownership, membership, policy engine |
| Khi thất bại | Không chứng minh được danh tính cần thiết | Danh tính hợp lệ nhưng yêu cầu vượt phạm vi được cấp |
| Cần thực hiện khi nào? | Khi nhận yêu cầu cần danh tính, bằng phương thức xác thực phù hợp | Mỗi lần truy cập tài nguyên hoặc thực hiện hành động cần kiểm soát |

**Lưu ý về token:** Có một JWT hợp lệ chỉ chứng tỏ server đã kiểm tra thành công các điều kiện cần thiết của token (chẳng hạn chữ ký, bên phát hành, đối tượng nhận và thời hạn) và có thể dùng các claim đã xác minh để xác lập principal. JWT **không tự động cấp quyền** trên mọi đối tượng. Quyết định AuthZ vẫn cần căn cứ vào chính sách và trạng thái tài nguyên. OAuth 2.0 chủ yếu là khung ủy quyền; OpenID Connect bổ sung lớp xác thực danh tính. Không nên coi mọi access token hoặc ID token là bằng chứng cho cùng một mục đích.

## 3. Một quyết định AuthZ gồm bốn thành phần

Có thể mô tả yêu cầu cấp quyền như sau:

> **Can(subject, action, resource, context)?**

| Thành phần | Ý nghĩa | Ví dụ trong hệ thống đơn hàng |
|---|---|---|
| **Subject – Chủ thể** | Người dùng hoặc service account đã được hệ thống nhận diện | An, ID U-17; thành viên tenant T-A; có quyền đọc đơn của mình |
| **Action – Hành động** | Phép thao tác cụ thể | Đọc, tạo, sửa, duyệt, hủy, xóa đơn hàng |
| **Resource – Tài nguyên** | Đối tượng cụ thể bị tác động | Đơn hàng O-812; ownerId U-17; tenantId T-A |
| **Context – Ngữ cảnh** | Điều kiện ảnh hưởng đến quyết định | Tenant đang làm việc, trạng thái đơn, thời điểm, mức nhạy cảm, thuộc tính phiên |

Một policy có thể phát biểu bằng lời:

> Cho phép đọc đơn hàng khi chủ thể và đơn hàng cùng tenant, **và** chủ thể có quyền đọc toàn bộ đơn trong tenant **hoặc** có quyền đọc đơn của mình đồng thời là chủ sở hữu đơn đó.

Trong ví dụ này, hai điều kiện cần tách bạch:

- **Phạm vi tenant:** Quyền trong tenant T-A không mặc nhiên áp dụng cho T-B, kể cả khi chủ thể có vai trò “admin” của T-A.
- **Phạm vi đối tượng:** Cùng tenant chưa đủ để An đọc đơn riêng của Bình nếu chính sách chỉ cho phép đọc đơn do mình sở hữu.

Các điều kiện như “chỉ được hủy đơn ở trạng thái chờ xử lý” là một phần của quyết định quyền đối với hành động hủy đơn. Kiểm tra này có thể phụ thuộc trạng thái hiện tại của tài nguyên, chứ không chỉ vai trò gắn với người dùng.

## 4. Luồng xử lý của một API được bảo vệ

~~~mermaid
flowchart TD
    A["Client gửi yêu cầu API"] --> B{"AuthN: phiên/token hợp lệ?"}
    B -- "Không" --> C["Từ chối: thường là HTTP 401"]
    B -- "Có" --> D["Tạo principal tin cậy"]
    D --> E["Tìm tài nguyên trong phạm vi tenant"]
    E --> F{"Tài nguyên có thể được tìm thấy?"}
    F -- "Không" --> G["HTTP 404"]
    F -- "Có" --> H{"AuthZ: chính sách cho phép hành động?"}
    H -- "Không" --> I["Từ chối: thường là HTTP 403"]
    H -- "Có" --> J["Thực hiện hành động và trả kết quả"]
~~~

Luồng trên là một cách triển khai phổ biến, không phải quy tắc bắt buộc cho mọi API. Tài nguyên công khai có thể không cần danh tính đăng nhập nhưng vẫn tuân thủ chính sách truy cập công khai. Với tài nguyên riêng tư, cách trả lỗi cần nhất quán để không làm lộ dữ liệu qua thông báo lỗi, thời gian phản hồi hoặc kết quả truy vấn.

**Phân biệt mã HTTP:**

| Mã | Ý nghĩa thực tế thường gặp | Ví dụ |
|---|---|---|
| **401 Unauthorized** | Yêu cầu đến tài nguyên cần xác thực nhưng thiếu hoặc có thông tin xác thực không hợp lệ | Không có session, access token hết hạn hoặc sai chữ ký |
| **403 Forbidden** | Server hiểu yêu cầu nhưng không cho phép hành động theo chính sách | Đã đăng nhập, chỉ có quyền đọc nhưng cố xóa đơn |
| **404 Not Found** | Không tìm thấy tài nguyên; cũng có thể dùng để không tiết lộ tài nguyên bị cấm truy cập | Đơn không tồn tại hoặc nằm ngoài tenant được phép nhìn thấy |

Tên HTTP “401 Unauthorized” dễ gây hiểu nhầm: trong thực hành API, 401 gắn với **yêu cầu xác thực**. Một phản hồi 401 đúng chuẩn HTTP còn phải cung cấp thử thách xác thực phù hợp qua header WWW-Authenticate. Với 403, đăng nhập lại không nhất thiết thay đổi quyền. Dùng 404 để che sự tồn tại của tài nguyên là lựa chọn thiết kế có chủ đích, cần được áp dụng đồng nhất.

## 5. Ví dụ: đăng nhập đúng nhưng vẫn bị từ chối

Giả sử nền tảng phục vụ hai tenant là **T-A** và **T-B**:

- **An (U-17)** thuộc T-A, có quyền đọc đơn của mình: **orders:read:own**.
- **Bình (U-23)** cũng thuộc T-A và là chủ sở hữu đơn **O-913**.
- **Chi (U-31)** thuộc T-B và sở hữu đơn **O-725**.
- **Quản trị viên T-A** có quyền **orders:read:tenant** trong T-A, không có quyền toàn hệ thống.

Khi An đã xác thực thành công, các quyết định có thể là:

| Yêu cầu của An | AuthN | AuthZ | Kết quả kỳ vọng |
|---|---|---|---|
| Đọc đơn O-812 của An trong T-A | Hợp lệ | Có quyền đọc đơn của mình | 200 |
| Đọc đơn O-913 của Bình trong T-A | Hợp lệ | Không có quyền đọc đơn người khác | 403 |
| Đọc đơn O-725 thuộc T-B | Hợp lệ | Vi phạm ranh giới tenant | 404 theo chính sách che sự tồn tại |
| Xóa đơn O-812 | Hợp lệ | Không có quyền xóa | 403 |
| Đọc đơn O-812 khi phiên hết hạn | Không hợp lệ | Chưa có principal hợp lệ để quyết định | 401 |

Nếu quản trị viên T-A đọc đơn O-913, quyền **orders:read:tenant** có thể cho phép. Nhưng cùng vai trò ấy không đủ để đọc đơn O-725 của T-B. Như vậy, **vai trò** chỉ là một đầu vào cho AuthZ; kết luận phải xét **đúng đối tượng và đúng phạm vi**.

### Ví dụ triển khai ở server (TypeScript, minh họa)

Đoạn mã sau giả định middleware **requireAuthentication** đã kiểm tra phiên/token và gắn một principal đáng tin cậy vào request. Quyền của principal do server xác lập từ nguồn tin cậy; giá trị tenantId trong principal đã được server xác minh.

~~~ts
type Principal = {
  userId: string;
  tenantId: string;
  permissions: ReadonlySet<string>;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "pending" | "shipped" | "cancelled";
};

function canReadOrder(subject: Principal, order: Order): boolean {
  // Ranh giới tenant là điều kiện bắt buộc.
  if (subject.tenantId !== order.tenantId) {
    return false;
  }

  const canReadTenant = subject.permissions.has("orders:read:tenant");
  const canReadOwn =
    subject.permissions.has("orders:read:own") &&
    subject.userId === order.ownerId;

  return canReadTenant || canReadOwn;
}

app.get("/api/orders/:id", requireAuthentication, async (req, res) => {
  // Được tạo bởi middleware xác thực, không lấy từ request body.
  const subject = req.authPrincipal as Principal;

  // Giới hạn truy vấn ngay ở phạm vi tenant đã được xác minh.
  const order = await orderRepository.findOne({
    id: req.params.id,
    tenantId: subject.tenantId,
  });

  if (!order) {
    return res.sendStatus(404);
  }

  // Kiểm tra theo đối tượng ngay trước khi xuất dữ liệu.
  if (!canReadOrder(subject, order)) {
    return res.sendStatus(403);
  }

  return res.json(order);
});
~~~

Các điểm cần hiểu trong ví dụ:

1. **requireAuthentication** chịu trách nhiệm xác thực. Nó không có nhiệm vụ quyết định An được xem đơn nào.
2. **canReadOrder** chịu trách nhiệm cấp quyền theo **subject – action (đọc) – resource – context (tenant)**. Mọi nhánh không thỏa điều kiện đều bị từ chối.
3. Repository giới hạn truy vấn theo tenant được xác minh để giảm nguy cơ đọc nhầm dữ liệu chéo tenant. Kiểm tra trong hàm policy còn bảo vệ nếu dữ liệu được lấy bằng luồng khác.
4. Việc ẩn đơn thuộc tenant khác bằng 404 là chủ đích. Chính sách phản hồi có thể khác, nhưng không được để lộ dữ liệu hoặc sự tồn tại của đơn một cách không mong muốn.
5. Ví dụ tập trung vào quyền đọc; API sửa/xóa/hủy phải có policy tương ứng cho từng hành động. Đừng dùng quyền đọc làm bằng chứng cho quyền ghi.

**Trường hợp người dùng thuộc nhiều tenant:** Client có thể chọn tenant đang làm việc, nhưng server phải kiểm tra người dùng thực sự là thành viên và được phép hoạt động trong tenant đó trước khi tạo principal. Không tin ngay một tenantId do client gửi bằng header, query hoặc request body.

### Sai lầm thường thấy

~~~ts
// SAI: Chỉ xác thực rồi trả đơn bất kỳ theo ID.
// User đã đăng nhập có thể đổi ID để xem dữ liệu người khác.
app.get("/api/orders/:id", requireAuthentication, async (req, res) => {
  const order = await orderRepository.findById(req.params.id);
  return res.json(order);
});
~~~

Đây là kiểu lỗ hổng **IDOR (Insecure Direct Object Reference)**, thường được phân loại trong API là **BOLA (Broken Object Level Authorization)**. Ví dụ, người dùng đổi đường dẫn từ đơn của mình sang ID đơn của người khác mà server chỉ kiểm tra “đã đăng nhập chưa”. Sử dụng ID ngẫu nhiên khó đoán có thể làm việc dò ID khó hơn nhưng **không thay thế việc kiểm tra quyền**.

## 6. RBAC, ABAC và quyền cấp đối tượng nằm ở đâu?

**AuthN** tạo nền tảng danh tính; các mô hình dưới đây giúp **AuthZ** đưa ra quyết định.

| Cách kiểm soát | Câu hỏi chính | Ví dụ | Giới hạn cần chú ý |
|---|---|---|---|
| **RBAC** – theo vai trò | Vai trò này được phép thực hiện nhóm hành động nào? | Vai trò Editor được sửa bài viết | Editor không mặc nhiên được sửa mọi bài trong mọi tenant |
| **ABAC** – theo thuộc tính | Thuộc tính của chủ thể, tài nguyên, hành động và môi trường có thỏa policy? | Chỉ sửa tài liệu khi cùng bộ phận và trạng thái là draft | Phải xác minh các thuộc tính và quy tắc kết hợp |
| **Kiểm tra cấp đối tượng/quan hệ** | Chủ thể có quan hệ được phép với chính đối tượng này? | Chỉ chủ đơn hoặc người được chia sẻ mới được xem đơn | Cần kiểm tra trên từng đối tượng, kể cả khi đã qua RBAC |

Một hệ thống thường kết hợp nhiều cách. Ví dụ, RBAC xác nhận chủ thể có chức năng “sửa đơn”; kiểm tra tenant ngăn truy cập chéo khách hàng; điều kiện owner hoặc quan hệ thành viên quyết định đơn cụ thể nào được sửa; ABAC có thể thêm điều kiện “đơn ở trạng thái pending”.

Quyền phải được đánh giá **ở phía server** bởi thành phần có thể tin cậy, ví dụ middleware, service hoặc lớp thực thi chính sách. Giao diện có thể ẩn nút “Xóa” để trải nghiệm rõ ràng hơn, nhưng người dùng vẫn có thể gửi HTTP request trực tiếp. **Ẩn nút trên UI không phải là kiểm soát quyền.**

Với hệ thống lớn, có thể phân tách:

- **PEP (Policy Enforcement Point):** nơi chặn hành động nếu không được phép (ví dụ API route/service).
- **PDP (Policy Decision Point):** thành phần tính toán quyết định dựa trên policy và dữ liệu cần thiết.
- **Nguồn policy/thuộc tính:** nơi quản lý vai trò, quyền, quan hệ, membership tenant và các điều kiện chính sách.

Không nhất thiết cần một policy engine riêng ngay từ đầu. Dù triển khai bằng hàm hay dịch vụ tập trung, chính sách phải nhất quán giữa các đường truy cập cùng một dữ liệu, bao gồm API, GraphQL resolver, tác vụ nền và thao tác quản trị.

## 7. Những ngộ nhận dẫn đến lỗ hổng

### “Đã đăng nhập thì xem được mọi dữ liệu”

Sai. AuthN không kiểm tra ownership, vai trò, tenant hay trạng thái tài nguyên. Nếu backend chỉ yêu cầu phiên hợp lệ cho endpoint nhận ID tùy ý, người dùng có thể vượt quyền ngang cấp (horizontal privilege escalation) bằng cách truy cập đối tượng của người khác.

### “Có role admin thì bỏ qua mọi policy”

Sai. “Admin” thường có phạm vi cụ thể: quản trị dự án, phòng ban hoặc tenant. Chỉ một chính sách được thiết kế rõ ràng mới cho phép truy cập liên tenant/toàn hệ thống. Những đặc quyền này cần tối thiểu hóa và kiểm toán chặt chẽ.

### “Đã kiểm tra quyền ở trang danh sách thì không cần kiểm tra ở API chi tiết”

Sai. Mỗi đường đọc/ghi tài nguyên phải tự áp dụng kiểm soát phù hợp. Danh sách cần lọc từng bản ghi có thể xem; API chi tiết cần kiểm tra trên đúng ID; chức năng sửa/xóa/duyệt cần quyền hành động riêng. Nếu chỉ chặn một số endpoint chức năng, có thể xảy ra **BFLA (Broken Function Level Authorization)** hay vượt quyền dọc (vertical privilege escalation).

### “Quyền ghi trong token luôn đúng cho đến khi token hết hạn”

Không luôn đúng. Quyền, membership tenant và trạng thái tài nguyên có thể thay đổi sau khi token được cấp. Cần có chiến lược phù hợp với mức rủi ro: token ngắn hạn, tra cứu quyền hiện thời, cơ chế thu hồi, hoặc phiên bản policy/quyền. Đặc biệt tránh phụ thuộc vào role/tenantId do phía client tự khai báo.

### “Kiểm tra quyền một lần là đủ cho cả quy trình dài”

Không luôn đúng. Với thao tác ghi có nhiều bước, cần đánh giá lại điều kiện quan trọng trên trạng thái dữ liệu hiện tại và xử lý thay đổi đồng thời. Ví dụ, trạng thái đơn có thể chuyển từ pending sang shipped trước khi hành động hủy được ghi. Kiểm tra và cập nhật trong một giao dịch hoặc câu lệnh có điều kiện giúp giảm lỗi thời điểm kiểm tra và thời điểm sử dụng (TOCTOU).

## 8. Chính sách, thực thi và kiểm toán

Để quyết định AuthZ nhất quán và có thể giải thích, nên thực hiện các nguyên tắc sau:

- **Deny by default:** Khi không tìm được quyền phù hợp hoặc thiếu dữ liệu quan trọng, từ chối. Không tự cấp quyền dựa trên giả định.
- **Least privilege:** Chỉ cấp quyền tối thiểu cho nhiệm vụ, tách quyền đọc/ghi/duyệt/xóa và phân định rõ phạm vi tenant.
- **Server-side enforcement:** Kiểm tra trên server ở mọi điểm truy cập nhạy cảm; không tin quyền, ownerId, tenantId tự khai báo từ client.
- **Policy có chủ sở hữu và phiên bản:** Ghi rõ ai quản lý quy tắc, quy trình thay đổi, kiểm thử hồi quy và thời điểm chính sách có hiệu lực.
- **Audit hữu ích:** Ghi nhận chủ thể, hành động, tài nguyên, tenant, quyết định allow/deny, thời điểm và lý do hoặc phiên bản policy khi phù hợp. Bảo vệ log, không đưa mật khẩu, token hay dữ liệu nhạy cảm không cần thiết vào log.
- **Không tiết lộ qua lỗi:** Thông báo và mã lỗi nên đủ để client xử lý, đồng thời không vô tình xác nhận ID của dữ liệu ngoài phạm vi truy cập.

Ví dụ một bản ghi kiểm toán ở mức khái niệm: “U-17 yêu cầu READ O-913 trong T-A; DENY; reason=NOT_OWNER_AND_NO_TENANT_READ; policyVersion=12”. Bản ghi này giúp điều tra vì sao một quyết định được đưa ra, nhưng không nên thay thế việc thực thi policy.

## 9. Ma trận kiểm thử: chứng minh cả AuthN lẫn AuthZ

Đừng chỉ kiểm thử “user đăng nhập đúng xem được dữ liệu”. Hãy chủ động thay đổi **chủ thể, hành động, đối tượng và tenant**. Với ví dụ ở trên, một bộ ca quan trọng là:

| Ca | Thiết lập/yêu cầu | Kết quả kỳ vọng |
|---|---|---|
| 1 | Không có thông tin xác thực, đọc đơn riêng tư | 401 |
| 2 | Token hết hạn, sai chữ ký hoặc không hợp lệ | 401 |
| 3 | An có quyền đọc đơn mình, đọc O-812 thuộc T-A | 200 |
| 4 | An chỉ có quyền đọc đơn mình, đọc O-913 của Bình cùng T-A | 403 |
| 5 | User có quyền orders:read:tenant trong T-A, đọc O-913 | 200 |
| 6 | User có quyền orders:read:tenant ở T-A, đọc O-725 thuộc T-B | Không được thấy dữ liệu; ví dụ 404 |
| 7 | An chỉ có quyền đọc, thử PATCH/DELETE lên O-812 | 403 |
| 8 | Client tự sửa role hoặc tenantId trong body/header để nhận quyền admin | Server không chấp nhận quyền/tenant chưa xác minh |
| 9 | API list với nhiều đơn của các owner/tenant khác nhau | Chỉ trả về các bản ghi được phép xem |
| 10 | Server thu hồi quyền hoặc xóa membership của An | Yêu cầu tiếp theo bị từ chối theo chiến lược cập nhật quyền |
| 11 | Đơn đang pending chuyển thành shipped trong lúc yêu cầu hủy đang xử lý | Hủy bị từ chối theo trạng thái hiện hành |
| 12 | Cùng hành động được gọi từ API khác, resolver hoặc tác vụ nền | Quyết định nhất quán với policy và danh tính của tác nhân |

Để kiểm thử chắc chắn, tạo ít nhất **hai user cùng tenant, một user khác tenant, hai mức quyền và nhiều đối tượng có owner khác nhau**. Các bài test nên quan sát cả **HTTP status, dữ liệu thực tế trả về và tác dụng phụ lên cơ sở dữ liệu**. Trả về 403 nhưng đã sửa dữ liệu trước khi kiểm tra quyền vẫn là lỗi nghiêm trọng.

Với kiểm thử tự động, có thể xây dựng test dạng bảng quyết định: mỗi hàng gồm subject, action, resource, context và expected allow/deny. Chạy lại các hàng đó khi thay đổi role, policy, cấu trúc API hoặc logic xử lý tenant.

## 10. Tự kiểm tra kiến thức

**Tình huống A.** Một user đăng nhập thành công và gọi API lấy hóa đơn của user khác bằng cách thay ID trên URL. Endpoint chỉ kiểm tra session.

- AuthN đã thành công nhưng AuthZ bị thiếu.
- Lỗ hổng thuộc nhóm truy cập cấp đối tượng (IDOR/BOLA).
- Cách sửa là đánh giá quyền đọc với chính hóa đơn được yêu cầu, bao gồm tenant và quan hệ sở hữu hoặc chia sẻ.

**Tình huống B.** Một user có vai trò quản trị của tenant T-A, nhưng cố đọc dữ liệu tenant T-B.

- Việc đăng nhập và vai trò admin của T-A không cấp quyền vượt ranh giới tenant.
- Server phải xác minh tenant, quyền cụ thể và tài nguyên trước khi trả dữ liệu.
- Tùy chính sách công bố thông tin, có thể trả 403 hoặc 404; điều bắt buộc là không làm lộ dữ liệu trái phép.

**Tình huống C.** UI ẩn nút xóa với user chỉ có quyền đọc, nhưng user tự gửi request DELETE và xóa được đơn.

- Kiểm soát quyền mới diễn ra ở giao diện, thiếu thực thi phía server.
- Phải kiểm tra quyền DELETE riêng trên server, xét đúng đối tượng, tenant và ngữ cảnh trước khi cập nhật dữ liệu.

## Ghi nhớ

**Authentication xác định danh tính; authorization quyết định quyền thực hiện hành động trên tài nguyên cụ thể theo chính sách hiện hành.** Một thiết kế an toàn cần cả hai, đồng thời kiểm tra ở phía server với ranh giới tenant, quyền trên từng đối tượng, chính sách có thể kiểm toán và các ca kiểm thử cố tình truy cập sai phạm vi.
