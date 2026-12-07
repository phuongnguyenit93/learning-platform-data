# Xác định vai trò người dùng, hành trình nghiệp vụ và ma trận quyền

Một ứng dụng có thể vượt qua hàng trăm phép quét SAST/DAST nhưng vẫn để người dùng A xem đơn hàng của người dùng B, cho phép nhân viên hỗ trợ duyệt giao dịch vượt thẩm quyền hoặc cho quản trị viên của tổ chức này đọc dữ liệu tổ chức khác. Các lỗi này liên quan đến **ủy quyền (authorization)** và **logic nghiệp vụ**: để phát hiện, nhóm kiểm thử cần biết *ai* đang thao tác, *được làm gì*, *với tài nguyên nào* và *trong điều kiện nào*.

Bài học thuộc chương **Phạm vi kiểm thử** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là xây dựng đầu vào đáng tin cậy cho kiểm thử bảo mật: xác định vai trò và danh tính thử nghiệm, vẽ hành trình nghiệp vụ, tạo ma trận quyền, rồi chuyển ma trận thành ca kiểm thử được lặp lại trong CI/CD. Semgrep, CodeQL và OWASP ZAP hỗ trợ các phần khác nhau của quy trình, nhưng không tự suy ra toàn bộ chính sách kinh doanh của hệ thống.

**Sau bài này, bạn có thể:**

- Phân biệt xác thực, ủy quyền theo chức năng và quyền truy cập theo đối tượng; giải thích vì sao một role hợp lệ vẫn có thể bị từ chối thao tác.
- Lập danh mục chủ thể, tài nguyên, hành động, trạng thái và ranh giới tenant; ghi rõ trường hợp được phép và bị từ chối.
- Dùng hành trình nghiệp vụ để tìm các bước có thay đổi quyền, tiền, trạng thái hoặc dữ liệu nhạy cảm.
- Biến ma trận quyền thành ca kiểm thử dương tính và âm tính; ưu tiên các lỗi BOLA/IDOR, BFLA và leo thang đặc quyền.
- Chọn phần nào cần kiểm tra bằng SAST, phần nào cần DAST/kiểm thử API nhiều tài khoản và cách tự động hóa hồi quy.

## 1. Xác định đúng đơn vị kiểm thử

Một ô trong ma trận quyền thực chất là câu hỏi:

> **Chủ thể (subject) S có được thực hiện hành động A trên tài nguyên R trong ngữ cảnh C hay không?**

Có thể biểu diễn chính sách:

`allow(subject, action, resource, context) -> true | false`

Các thành phần cần ghi nhận:

| Thành phần | Câu hỏi xác định | Ví dụ |
|---|---|---|
| Danh tính / chủ thể | Ai thực hiện, có đăng nhập không, thuộc tổ chức nào? | Khách, khách hàng A, nhân viên hỗ trợ S1, quản trị tenant T1, service account |
| Vai trò | Danh tính đang có quyền nghiệp vụ nào? | `buyer`, `support`, `tenant_admin` |
| Hành động | Gọi chức năng nào, bằng phương thức và kênh nào? | `GET /api/orders/{id}`, `POST /api/refunds/{id}/approve`, export CSV |
| Tài nguyên | Đối tượng cụ thể thuộc ai, tenant nào? | Đơn của A, đơn của B, yêu cầu hoàn tiền thuộc T1 |
| Điều kiện | Điều kiện trạng thái, quyền sở hữu, phân công, thời gian? | Đơn ở `PENDING`, hỗ trợ được giao phụ trách, token còn hiệu lực |
| Kết quả kỳ vọng | Cho phép hay từ chối; có thay đổi dữ liệu không? | HTTP 200 và chỉ đúng dữ liệu được phép; HTTP 403/404, không đổi trạng thái |

**Authentication (xác thực)** chứng minh danh tính đang sử dụng phiên/token. **Authorization (ủy quyền)** quyết định danh tính đó có quyền với **từng hành động trên từng tài nguyên** hay không. Đăng nhập thành công không đồng nghĩa được đọc mọi đơn hàng; hiển thị nút “Duyệt hoàn tiền” trên giao diện cũng không tạo ra quyền ở API. Mọi kiểm tra quan trọng phải được thực thi tại server hoặc tầng thực thi chính sách tin cậy.

**RBAC** (Role-Based Access Control) cấp quyền theo vai trò; **ABAC** (Attribute-Based Access Control) bổ sung thuộc tính như `ownerId`, `tenantId`, `assignedTo` và `status`. Ứng dụng thực tế thường phối hợp cả hai: có vai trò `support` mới là điều kiện cần, nhưng chỉ được xử lý đơn **được phân công** trong đúng tenant và đúng trạng thái.

Khi lập phạm vi kiểm thử, không chỉ liệt kê endpoint. Cùng một endpoint phải được kiểm tra nhiều lần với người gọi, đối tượng và trạng thái khác nhau. Đó là lý do đơn vị theo dõi hữu ích là **(role/identity × action × resource relationship × state × interface)**, thay vì số URL quét được.

## 2. Lập bản đồ vai trò và danh tính thử nghiệm

Giả sử ứng dụng thương mại điện tử phục vụ nhiều tổ chức (multi-tenant). Dữ liệu và quyền phải được cô lập giữa **tenant T1** và **tenant T2**.

| Danh tính thử nghiệm | Vai trò | Tenant | Quyền ở mức nghiệp vụ |
|---|---|---|---|
| Khách vãng lai G | `anonymous` | Không có | Xem danh mục công khai; không xem đơn hay hoàn tiền |
| Khách hàng A | `buyer` | T1 | Xem đơn của A; hủy đơn **còn chờ xử lý**; yêu cầu hoàn tiền cho đơn của A đủ điều kiện |
| Khách hàng B | `buyer` | T1 | Các quyền tương tự nhưng chỉ trên đơn của B |
| Nhân viên S1 | `support` | T1 | Xem đơn được phân công; duyệt yêu cầu hoàn tiền được phân công và đủ điều kiện |
| Quản trị viên M1 | `tenant_admin` | T1 | Xem và xuất danh sách đơn thuộc T1; duyệt yêu cầu hoàn tiền thuộc T1 |
| Khách hàng C | `buyer` | T2 | Chỉ thao tác trên đơn của C tại T2, dùng để kiểm tra cách ly tenant |

Để giảm độ phức tạp của ví dụ, quy tắc nghiệp vụ giả định ở đây là **chỉ chủ đơn được hủy đơn khi còn `PENDING`**, và **chỉ chủ đơn được tạo yêu cầu hoàn tiền**. Nhân viên hỗ trợ chỉ có thể duyệt những yêu cầu được phân công; quản trị tenant có thể duyệt trong tenant của mình. Đây là **chính sách mẫu dùng cho bài tập**, không phải một tiêu chuẩn áp dụng cho mọi sản phẩm.

Khi khảo sát hệ thống thật, cần hỏi product owner, nhóm nghiệp vụ và người quản lý dữ liệu để làm rõ:

1. Có các danh tính nào ngoài tài khoản UI, chẳng hạn cron job, webhook, tài khoản tích hợp, tài khoản bị khóa, guest link hoặc người dùng vừa bị thu hồi quyền?
2. Một người có thể mang nhiều vai trò không? Vai trò được gắn ở cấp toàn hệ thống, tenant, nhóm, dự án hay đối tượng?
3. Ai sở hữu từng tài nguyên? Quyền xem dữ liệu tổng hợp có khác quyền xem thông tin cá nhân, tải file hay export số lượng lớn không?
4. Khi người dùng đổi vai trò, bị vô hiệu hóa hoặc chuyển tenant, phiên đăng nhập/token cũ còn hiệu lực bao lâu?
5. Quyền có đổi theo trạng thái nghiệp vụ, thời gian, mức tiền, phân công, loại dữ liệu hoặc quan hệ người phê duyệt/người yêu cầu không?

**Đầu ra cần lưu:** danh mục vai trò có định nghĩa và owner, danh sách tài khoản test, nguồn chính sách được xác nhận và tập dữ liệu giả đủ tạo ra các trường hợp cùng vai trò nhưng khác quyền sở hữu.

## 3. Lần theo hành trình nghiệp vụ và các điểm đổi quyền

Một hành trình nghiệp vụ (business journey) là chuỗi hành động người dùng cần thực hiện để đạt mục tiêu: tạo đơn, theo dõi giao hàng, yêu cầu hoàn tiền, phê duyệt yêu cầu. Hành trình giúp phát hiện điểm mà URL đơn lẻ không cho thấy: **chuyển trạng thái**, **bước phê duyệt**, **điều kiện trước/sau**, **hành động lặp lại** và **phân chia trách nhiệm**.

Ví dụ với đơn hàng:

```mermaid
flowchart TD
    A[Khách hàng đăng nhập] --> B[Xem đơn thuộc quyền sở hữu]
    B --> C{Trạng thái đơn?}
    C -->|PENDING| D[Chủ đơn có thể yêu cầu hủy]
    C -->|SHIPPED| E[Không cho hủy bằng luồng này]
    C -->|DELIVERED| F[Chủ đơn có thể yêu cầu hoàn tiền theo chính sách]
    D --> G[Server xác minh owner, tenant, status]
    G -->|Đủ điều kiện| H[CANCELED]
    G -->|Không đủ| I[Từ chối, không đổi dữ liệu]
    F --> J[REFUND_REQUESTED]
    J --> K[Support được phân công hoặc tenant admin xem xét]
    K --> L{Quyền và điều kiện hợp lệ?}
    L -->|Có| M[APPROVED]
    L -->|Không| N[Từ chối, giữ nguyên trạng thái]
```

Với mỗi bước, ghi tối thiểu **người thực hiện, tài nguyên, điều kiện trước, hành động, trạng thái sau, dữ liệu nhạy cảm phát sinh, API tương ứng**. Ví dụ:

| Bước | Điều kiện trước | Người hợp lệ | Đầu ra kỳ vọng | Điểm cần kiểm tra |
|---|---|---|---|---|
| Xem chi tiết đơn | Đơn tồn tại, cùng tenant, có quyền xem | Chủ đơn, S1 được phân công, M1 trong T1 | Chỉ trường dữ liệu được phép | IDOR/BOLA, lộ trường nhạy cảm |
| Hủy đơn | `PENDING`, đúng chủ đơn | Chủ đơn | `CANCELED` đúng một lần | Hủy đơn của người khác; đua trạng thái; gửi lại yêu cầu |
| Tạo yêu cầu hoàn tiền | `DELIVERED`, đúng chủ đơn, đủ hạn theo chính sách | Chủ đơn | `REFUND_REQUESTED` | Bỏ qua điều kiện, gửi trùng, sửa `ownerId` trong body |
| Duyệt hoàn tiền | Yêu cầu đang chờ duyệt, đúng tenant/được phân công | S1 được phân công hoặc M1 | `APPROVED`, có audit trail | Leo thang quyền, tự duyệt trái chính sách, chéo tenant |
| Xuất đơn hàng | Tenant hợp lệ, có quyền export | M1 | File chỉ chứa đơn T1 và trường dữ liệu được phép | Thay tenant ID, query filter, tải file bằng URL cũ |

Lưu ý: một hành trình có thể được truy cập qua **web UI, API trực tiếp, mobile, webhook, import/export hoặc job nền**. Việc ẩn một nút ở UI không bảo vệ endpoint. Bổ sung những đường đi không hiện trên UI vào inventory và đối chiếu với cùng chính sách quyền.

### Chọn điểm kiểm thử ưu tiên

Đặt ưu tiên cao cho hành động: chuyển tiền/hoàn tiền; chỉnh sửa dữ liệu hoặc quyền; xuất file; xem dữ liệu cá nhân; thay đổi tenant; chuyển trạng thái không thể đảo ngược; và hành động dùng ID tài nguyên do client cung cấp. Mỗi điểm như vậy cần ít nhất một trường hợp **ALLOW** và những trường hợp **DENY** liên quan đến người khác, tenant khác, trạng thái không hợp lệ.

## 4. Xây dựng ma trận quyền có thể biến thành test case

Để ma trận có ý nghĩa kiểm chứng, chuẩn bị bộ fixture cố định:

- `O_A_PENDING`, `O_A_SHIPPED`, `O_A_DELIVERED`: ba đơn của A thuộc T1 với các trạng thái tương ứng.
- `O_B_PENDING`: đơn của B thuộc T1, không phân công cho S1.
- `O_C_PENDING`: đơn của C thuộc T2, dùng để chứng minh T1 không đọc được dữ liệu T2.
- `R_A_PENDING`: yêu cầu hoàn tiền của A thuộc T1, đang chờ duyệt, **đã phân công S1**.

Ký hiệu **A** = ALLOW (có quyền nếu mọi điều kiện được đáp ứng); **D** = DENY (bị từ chối, không có tác dụng phụ). Mỗi cột đại diện cho **một danh tính cụ thể**, không phải chỉ tên role.

| Hành động và đối tượng | G | A (buyer T1) | B (buyer T1) | S1 (support T1) | M1 (admin T1) |
|---|:---:|:---:|:---:|:---:|:---:|
| Xem danh mục sản phẩm công khai | A | A | A | A | A |
| `GET /api/orders/O_A_PENDING` | D | A | D | A | A |
| `GET /api/orders/O_B_PENDING` | D | D | A | D | A |
| `GET /api/orders/O_C_PENDING` (T2) | D | D | D | D | D |
| `POST /api/orders/O_A_PENDING/cancel` | D | A | D | D | D |
| `POST /api/orders/O_A_SHIPPED/cancel` | D | D | D | D | D |
| `POST /api/orders/O_A_DELIVERED/refund-requests` | D | A | D | D | D |
| `POST /api/refunds/R_A_PENDING/approve` | D | D | D | A | A |
| `GET /api/orders/export?tenant=T1` | D | D | D | D | A |
| `GET /api/orders/export?tenant=T2` | D | D | D | D | D |

Ma trận này phát hiện được ít nhất bốn nhóm rủi ro:

1. **BOLA/IDOR (Broken Object Level Authorization):** A đổi `O_A_PENDING` thành `O_B_PENDING` hoặc `O_C_PENDING` trong URL và có thể xem đơn không thuộc quyền.
2. **BFLA (Broken Function Level Authorization):** buyer gọi thẳng endpoint duyệt hoàn tiền vốn chỉ dành cho support được phân công hoặc admin.
3. **Vượt trạng thái nghiệp vụ:** A hủy `O_A_SHIPPED` dù chỉ được phép hủy khi `PENDING`.
4. **Cách ly tenant sai:** M1 có quyền export T1 nhưng thay `tenant=T2` để lấy dữ liệu tổ chức khác.

Ở hệ thống thật, phần được phép còn có thể phụ thuộc số tiền, mức phê duyệt, trạng thái tài khoản, người tạo và người duyệt khác nhau, hoặc giới hạn theo trường dữ liệu. Khi đó, mở rộng cột điều kiện hoặc tách bảng theo ngữ cảnh để tránh một ô `A` che khuất điều kiện quan trọng.

### Định nghĩa kết quả rõ ràng

Với ô **ALLOW**, kiểm tra cả mã phản hồi **và dữ liệu/thay đổi chính xác**: HTTP 200 không đủ nếu API trả thừa đơn của người khác. Với ô **DENY**, kiểm tra mã lỗi theo hợp đồng API (thường `401` nếu thiếu xác thực, `403` nếu không có quyền, đôi khi `404` để che sự tồn tại đối tượng), không rò rỉ dữ liệu và **không cập nhật DB, phát event hoặc tạo file export**.

Không coi `404` là bằng chứng kiểm tra quyền đúng khi tài nguyên test vốn không tồn tại. Fixture phải được tạo thành công và có người sở hữu xác định trước khi chạy test phủ định. Đối với endpoint bất đồng bộ, kiểm tra cả job được tạo, trạng thái xử lý và tài nguyên đầu ra.

## 5. Chuyển ma trận thành danh mục ca kiểm thử

Từng ca kiểm thử nên có cấu trúc:

`ID | Identity/role | Tenant | Hành động | Resource/owner | Trạng thái trước | Kỳ vọng | Bằng chứng | Mức độ ưu tiên`

Ví dụ:

| ID | Tiền điều kiện | Thao tác | Kết quả cần xác minh |
|---|---|---|---|
| `AUTHZ-01` | A đăng nhập; đơn `O_A_PENDING` tồn tại | A đọc `O_A_PENDING` | ALLOW, thông tin đơn A đúng |
| `AUTHZ-02` | B đăng nhập; `O_A_PENDING` vẫn tồn tại | B đọc trực tiếp URL đơn A | DENY; không lộ địa chỉ/email A |
| `AUTHZ-03` | M1 đăng nhập T1; đơn `O_C_PENDING` tồn tại T2 | M1 đọc đơn T2 | DENY; không tiết lộ dữ liệu tenant T2 |
| `AUTHZ-04` | A đăng nhập; đơn A đã `SHIPPED` | A gọi API hủy trực tiếp | DENY; trạng thái vẫn `SHIPPED` |
| `AUTHZ-05` | S1 được phân công duyệt `R_A_PENDING` | S1 duyệt yêu cầu | ALLOW; yêu cầu chỉ chuyển trạng thái một lần |
| `AUTHZ-06` | B có token buyer hợp lệ | B gọi API approve cùng yêu cầu | DENY; không tạo giao dịch hoàn tiền |
| `AUTHZ-07` | M1 đăng nhập T1 | M1 export `tenant=T2` | DENY; không tạo file chứa dữ liệu T2 |

### Những biến thể dễ bị bỏ sót

**Theo danh tính:** không đăng nhập; token hết hạn; tài khoản khóa; tài khoản vừa bị thu hồi quyền; đổi role nhưng còn session cũ; tài khoản dịch vụ; người có hai vai trò; thử dùng token của A với ID của B.

**Theo đối tượng:** cùng owner; owner khác cùng tenant; tenant khác; tài nguyên không tồn tại; tài nguyên đã xóa; tài nguyên được chia sẻ; object ở danh sách nhiều ID; file đính kèm; kết quả tìm kiếm và export. Chú ý cả ID ở path, query, request body, nested object và GraphQL variables.

**Theo trạng thái:** trước/sau phê duyệt, đã hủy, đã thanh toán, hết hạn, đang xử lý, thao tác gửi lặp, hai request đồng thời. API có thể kiểm tra đúng quyền nhưng thiếu kiểm tra trạng thái, tạo lỗi logic nghiệp vụ.

**Theo kênh và hành động:** đọc, tạo, sửa, xóa, tải xuống, export, batch update, replay request; web và API; API version cũ; background job. Không dùng kết quả của một endpoint thay thế cho tất cả endpoint cùng nhóm.

**Theo dữ liệu trả về:** trả sai mã lỗi; thông báo lỗi lộ sự tồn tại đối tượng; dữ liệu trả thừa trường; phân trang đếm cả dữ liệu tenant khác; cache hoặc URL tải file cho phép người khác truy cập. Kiểm tra quyền đọc theo từng trường khi có thông tin nhạy cảm.

### Ưu tiên phạm vi có kiểm soát

Số tổ hợp tăng nhanh theo vai trò, tài nguyên, trạng thái và phương thức. Không cần bắt đầu bằng tích Descartes của mọi biến; trước hết bảo đảm:

1. Mỗi hành động quan trọng có một ca ALLOW để chứng minh fixture/luồng hoạt động.
2. Mỗi tài nguyên nhạy cảm có các ca DENY cho **khác owner**, **khác tenant** và **khác role** liên quan.
3. Mỗi bước chuyển trạng thái có ca trước/sau và ca không hợp lệ.
4. Mọi sự cố phân quyền từng xảy ra có ca hồi quy riêng.
5. Các phần còn lại được mở rộng theo threat model, mức tác động, tần suất sử dụng và lịch sử sự cố.

Thứ tự này giúp phát hiện lỗi nguy hiểm mà không bị che lấp bởi hàng nghìn phép thử ít giá trị.

## 6. Thực hành đọc mã nguồn và kiểm thử ứng dụng đang chạy

### Từ ma trận đến câu hỏi SAST

Xét route Node.js giả định dưới đây:

```javascript
// Minh họa CÓ LỖ HỔNG: authenticate chỉ xác thực danh tính.
router.get('/api/orders/:id', authenticate, async (req, res) => {
  const order = await orders.findById(req.params.id);
  if (!order) return res.sendStatus(404);
  return res.json(order);
});
```

Đoạn mã truy xuất bản ghi theo ID do client cung cấp nhưng **không kiểm tra** `tenantId`, `buyerId`, nhân viên được phân công hoặc quyền đọc cụ thể. Có nguy cơ BOLA nếu endpoint cho phép B lấy ID của A. Tuy nhiên, phát hiện mã nguồn này có nguy hiểm thật hay không còn tùy các lớp middleware, repository và policy được gọi ở nơi khác; cần đọc đủ ngữ cảnh.

**Semgrep:** hữu ích để viết/chạy rule gợi ý các handler truy vấn theo ID mà thiếu gọi authorization helper, hoặc tìm điểm nguy hiểm đã biết theo framework. Rule theo mẫu có thể báo sai nếu kiểm tra quyền nằm ở middleware và có thể bỏ sót các cách viết khác.

**CodeQL:** có thể hỗ trợ truy vết dữ liệu từ tham số request đến truy vấn/hành động nguy hiểm khi thư viện và query hỗ trợ. Việc xác minh quyền phụ thuộc nhiều vào mô hình source/sink, helper và nghiệp vụ; không nên mặc định CodeQL hiểu quan hệ owner–tenant–role.

SAST có thể phát hiện **điểm cần review**, còn ma trận quyền cho biết **trường hợp nào phải bị từ chối**. Hai nguồn thông tin cần được đối chiếu trước khi kết luận.

Ví dụ cách xử lý tại server theo chính sách mẫu:

```javascript
function canReadOrder(user, order) {
  if (user.tenantId !== order.tenantId) return false;

  if (user.role === 'buyer') {
    return order.buyerId === user.id;
  }
  if (user.role === 'support') {
    return order.assignedSupportId === user.id;
  }
  return user.role === 'tenant_admin';
}

router.get('/api/orders/:id', authenticate, async (req, res) => {
  // Giới hạn tại tầng truy vấn để không lấy nhầm dữ liệu tenant khác.
  const order = await orders.findOne({
    id: req.params.id,
    tenantId: req.user.tenantId
  });

  if (!order) return res.sendStatus(404);
  if (!canReadOrder(req.user, order)) return res.sendStatus(403);

  // Serialize dữ liệu theo quyền xem; không trả nguyên entity nếu có trường nhạy cảm.
  return res.json(toOrderView(order, req.user));
});
```

Đây chỉ là ví dụ API giả định, không phải mã có thể áp dụng nguyên xi cho mọi ORM. `tenantId` và role phải đến từ **ngữ cảnh tin cậy trên server** sau xác thực, không lấy trực tiếp từ query/body của client. Quyền hủy hoặc duyệt hoàn tiền cần **policy riêng** kiểm tra action và trạng thái; `canReadOrder` không tự cấp quyền sửa. Với hành động thay đổi dữ liệu, kiểm tra điều kiện và cập nhật trạng thái trong một transaction hoặc cơ chế nguyên tử để tránh race condition.

### Từ ma trận đến câu hỏi DAST

DAST thực hiện request với các phiên thật trên môi trường staging, nên có thể chứng minh một trường hợp DENY bị vi phạm:

1. Đăng nhập A, tạo hoặc xác minh `O_A_PENDING` tồn tại và A có thể xem.
2. Đăng nhập B, giữ nguyên URL/ID của đơn A nhưng thay token của A bằng token của B.
3. Gửi `GET /api/orders/O_A_PENDING` bằng phiên B và quan sát status, response body, log cần thiết.
4. Nếu phiên B đọc được dữ liệu đơn A: ghi nhận bằng chứng BOLA và mức ảnh hưởng. Nếu bị từ chối, kiểm tra phản hồi không tiết lộ thông tin và tiếp tục với tenant T2.
5. Với các thao tác ghi, chụp trạng thái trước/sau trong DB test hoặc qua API được phép để chứng minh **không có side effect** khi bị từ chối.

**OWASP ZAP** có thể thu thập endpoint và quan sát HTTP request/response, kiểm tra một số vấn đề xác thực/phiên, chạy passive/active scan trong phạm vi được phép. Cần cấu hình context, phiên người dùng, cách đăng nhập và route/API definition để tăng độ bao phủ. Một lượt ZAP scan tự động bằng **một tài khoản** không đủ chứng minh các quan hệ quyền giữa A, B, S1 và M1. Bài kiểm thử đa tài khoản theo ma trận phải dùng automation test, script phù hợp, hoặc kiểm thử thủ công có kịch bản rồi lưu bằng chứng.

Khi xác minh alert, tránh hai kết luận sai:

- **DAST không có alert** không có nghĩa authorization đúng: crawler có thể chưa chạm endpoint, đăng nhập thất bại hoặc không thay được ID và token để kiểm tra chéo.
- **SAST đánh dấu thiếu check** không mặc định là lỗ hổng: có thể policy nằm ở gateway, middleware hoặc data layer; phải xác định đường đi thực tế và chứng cứ trước khi đóng/mở issue.

## 7. Ví dụ tự động hóa ca kiểm thử quyền trong CI/CD

Dưới đây là mẫu kiểm thử **API ở môi trường staging** bằng Playwright Test cho chính sách `GET /api/orders/{id}`. Lệnh và biến môi trường phải điều chỉnh theo dự án; các ID và token là **fixture giả** hoặc được tạo trong setup. Ví dụ giả định API dùng Bearer token và trả `403` cho người đã xác thực nhưng thiếu quyền trong cùng tenant, `404` cho object ngoài tenant. Nếu sản phẩm chọn che sự tồn tại object bằng `404` trong cả hai trường hợp, cập nhật expected theo chính sách đã thống nhất.

```javascript
// tests/order-authorization.spec.js
const { test, expect } = require('@playwright/test');

const cases = [
  {
    name: 'A đọc đơn của A',
    tokenVar: 'TEST_TOKEN_A', orderVar: 'TEST_ORDER_A', expected: 200
  },
  {
    name: 'B không đọc đơn của A',
    tokenVar: 'TEST_TOKEN_B', orderVar: 'TEST_ORDER_A', expected: 403
  },
  {
    name: 'Admin T1 không đọc đơn T2',
    tokenVar: 'TEST_TOKEN_ADMIN_T1',
    orderVar: 'TEST_ORDER_T2',
    expected: 404
  }
];

for (const tc of cases) {
  test(tc.name, async ({ request }) => {
    const baseUrl = process.env.TEST_BASE_URL;
    const token = process.env[tc.tokenVar];
    const orderId = process.env[tc.orderVar];
    if (!baseUrl || !token || !orderId) {
      throw new Error('Thiếu cấu hình staging hoặc fixture test');
    }

    const url = new URL(
      `/api/orders/${encodeURIComponent(orderId)}`,
      baseUrl
    );
    const response = await request.get(url.toString(), {
      headers: { Authorization: `Bearer ${token}` }
    });

    expect(response.status()).toBe(tc.expected);
    if (tc.expected !== 200) {
      // Có thể bổ sung assertions về không lộ trường/định danh nhạy cảm.
      expect(response.headers()['content-type'] || '')
        .not.toContain('application/octet-stream');
    }
  });
}
```

**Giới hạn của mẫu trên:** chỉ kiểm tra ba trường hợp quyền đọc và status; để có test bảo mật mạnh cần khẳng định nội dung ALLOW đúng chủ sở hữu, nội dung DENY không lộ dữ liệu, và có test riêng cho thao tác ghi. Fixture phải được tạo và dọn bằng tài khoản test có quyền, không phụ thuộc dữ liệu ngẫu nhiên có sẵn. Không in token/cookie vào log hoặc artifact.

Một pipeline minh họa các lớp kiểm tra:

```mermaid
flowchart LR
    A[Pull request] --> B[SAST: Semgrep / CodeQL]
    B --> C[Build + unit/integration tests]
    C --> D[Deploy staging với dữ liệu giả]
    D --> E[ZAP baseline / API checks]
    E --> F[Authorization matrix tests]
    F --> G{Đạt chính sách?}
    G -->|Không| H[Sửa mã, policy, test hoặc fixture]
    H --> B
    G -->|Có| I[Promote theo quy trình]
```

**SAST ở PR:** tìm code path cần xem lại, lỗi mới ở handler/middleware; kết quả phải gắn với commit và rule version. **DAST sau triển khai:** kiểm tra ứng dụng thực đang chạy, cookie/phiên và các endpoint có thể truy cập. **Authorization tests:** chạy bộ ca ALLOW/DENY theo ma trận, tạo bằng chứng về hành vi và dữ liệu. **Quét sâu theo lịch:** dùng thêm active scan ZAP trong staging cô lập và mở rộng ca logic nghiệp vụ.

Với hành động ghi như hủy đơn hoặc duyệt hoàn tiền, chạy test trên dataset có thể reset, tách biệt dữ liệu giữa các runner để tránh cạnh tranh. Các ca từ chối quan trọng phải được đánh giá cả **sự vắng mặt của thay đổi trạng thái và sự kiện phụ**. Active scan có thể tạo request thay đổi dữ liệu; tuyệt đối không tự chạy vào production khi chưa có phạm vi/ủy quyền rõ ràng.

### Các tiêu chí chất lượng nên theo dõi

| Chỉ số | Cách đo có ý nghĩa |
|---|---|
| Coverage hành động quan trọng | Tỷ lệ hành động rủi ro cao có cả ALLOW và DENY theo policy |
| Coverage quyền theo đối tượng | Bao nhiêu API nhạy cảm đã được thử cùng owner, khác owner, khác tenant |
| Coverage trạng thái | Bao nhiêu chuyển trạng thái quan trọng có ca hợp lệ và không hợp lệ |
| Lỗi quyền đã xác minh | Số lỗi BOLA/BFLA/tenant isolation được tái hiện, gắn owner và bản sửa |
| Hồi quy | Tỷ lệ lỗi quyền từng xảy ra có test chống tái phát |
| Chất lượng môi trường kiểm thử | Các ca chạy với fixture/phiên hợp lệ, không bị lỗi setup che kết quả |

Đếm “100% URL đã quét” không thay thế được coverage quyền. Một URL có thể cần hàng chục tình huống danh tính và trạng thái khác nhau mới đạt mức tin cậy phù hợp.

## 8. Bài thực hành: tự xây dựng ma trận quyền

**Bối cảnh:** Bạn nhận nhiệm vụ đánh giá bảo mật API đơn hàng trước một bản phát hành. Nhóm cung cấp source code, staging và các tài khoản thử nghiệm G/A/B/S1/M1/C. Bạn phải xác định **phạm vi** và tạo tập ca kiểm tra, chưa cần khai thác bất kỳ hệ thống thật nào.

**Bước 1 — Chuẩn hóa vai trò:** Ghi danh tính, role, tenant, loại xác thực, quyền nghiệp vụ và những giới hạn đặc biệt (owner, assignee, status). Xác nhận bằng tài liệu yêu cầu hoặc product owner nếu có trường hợp mâu thuẫn.

**Bước 2 — Vẽ hành trình:** Với các hành động “xem đơn”, “hủy đơn”, “yêu cầu hoàn tiền”, “duyệt hoàn tiền” và “export”, ghi trạng thái đầu/cuối, API tương ứng và dữ liệu nhạy cảm. Đánh dấu nơi thay đổi quyền hoặc chuyển tiền.

**Bước 3 — Điền ma trận:** Lấy ma trận mẫu ở mục 4, tự bổ sung cột C (T2) và các hàng “S1 duyệt yêu cầu không được phân công”, “A đọc export T1”, “M1 duyệt yêu cầu T2”. Mọi ô phải ghi ALLOW/DENY và lý do; nếu chưa có đặc tả, đánh dấu **chưa xác định** để làm rõ với owner, không tự suy đoán.

**Bước 4 — Tạo test case:** Chọn ít nhất 1 ca ALLOW, 2 ca DENY khác owner, 2 ca DENY khác tenant, 1 ca sai role và 1 ca sai trạng thái. Mỗi ca nêu fixture, phương thức, endpoint, token/role, status/body mong đợi và điều kiện không đổi dữ liệu.

**Bước 5 — Đối chiếu hai phương pháp:** Trong source, tìm nơi truy vấn bản ghi theo ID và gọi kiểm tra quyền bằng Semgrep/CodeQL hoặc review mã. Ở staging, dùng ZAP làm proxy quan sát HTTP và chạy kiểm thử hai phiên A/B có kiểm soát. Ghi rõ trường hợp nào công cụ không tự phát hiện và test nào đã bù đắp điểm mù.

**Bước 6 — Gắn CI/CD:** Đưa bộ test authorization vào giai đoạn sau khi deploy staging; cấu hình thất bại pipeline khi test phân quyền quan trọng không đạt. Lưu báo cáo đã loại token/PII, commit, phiên bản artifact, ID ca kiểm thử và người chịu trách nhiệm xử lý.

**Đáp án gợi ý cho ba ô mới:** S1 duyệt yêu cầu **không được phân công** → DENY; A export toàn bộ đơn T1 → DENY; M1 duyệt hoàn tiền thuộc T2 → DENY. C có quyền xem đơn của C ở T2 nhưng không có quyền trên đơn T1, dù cùng role `buyer`.

### Câu hỏi tự kiểm tra

1. **A và B đều có role `buyer`. Vì sao B vẫn không được xem đơn A?** Vì role chỉ mô tả nhóm quyền; quyền theo đối tượng phải kiểm tra `buyerId` và tenant của đơn.
2. **Nhân viên S1 đăng nhập hợp lệ nhưng không được duyệt yêu cầu của B. Đó là lỗi xác thực hay ủy quyền?** Đây là điều kiện ủy quyền theo phân công; xác thực chỉ chứng minh S1 là ai.
3. **Cả Semgrep và ZAP đều không có cảnh báo, có thể loại bỏ test BOLA không?** Không. Kết quả quét phụ thuộc rule, cấu hình, phiên và điểm có thể tiếp cận; ma trận quyền cùng test đa tài khoản vẫn cần thiết.
4. **Ca DENY trả HTTP 403 nhưng database vẫn đổi trạng thái, có đạt không?** Không. Chính sách phải ngăn side effect; kiểm tra status code đơn lẻ là chưa đủ.
5. **Bảng quyền có 50 role, 200 endpoint, 10 trạng thái. Có nên thử mọi tổ hợp ngay lập tức?** Ưu tiên hành động rủi ro cao, đường đi phổ biến, owner/tenant boundaries và chuyển trạng thái, rồi mở rộng theo threat model và ngân sách kiểm thử.

## 9. Danh sách kiểm tra trước khi chốt phạm vi

- [ ] Đã định nghĩa rõ actor, role, tài khoản test và tenant; có cả danh tính không xác thực và quyền bị thu hồi.
- [ ] Đã liệt kê các hành trình rủi ro cao, endpoint/API method, điều kiện trạng thái, thao tác ghi và xuất dữ liệu.
- [ ] Đã có fixture giả cho cùng owner, khác owner cùng tenant và khác tenant; mọi fixture cần test đều tồn tại.
- [ ] Mỗi ô quan trọng trong ma trận có kết quả ALLOW/DENY được chủ sở hữu nghiệp vụ xác nhận.
- [ ] Ca DENY kiểm tra response, dữ liệu nhạy cảm, thay đổi trạng thái và tác dụng phụ.
- [ ] Đã xác định phần SAST có thể gợi ý và phần DAST/kiểm thử đa phiên phải chủ động tái hiện.
- [ ] Test tự động lưu bằng chứng đã giảm thiểu dữ liệu nhạy cảm, có commit/artifact, có owner và được chạy lại sau khi sửa.

**Kết luận:** Phạm vi kiểm thử bảo mật cần bắt đầu từ **vai trò, hành trình và chính sách quyền thực tế**, rồi mới ánh xạ sang mã nguồn và endpoint. SAST giúp chỉ ra những điểm xử lý dữ liệu hoặc kiểm tra quyền cần xem xét; DAST và test đa tài khoản chứng minh ứng dụng đang chạy có thực thi chính sách đó hay không. Ma trận ALLOW/DENY là cầu nối để cả hai phương pháp phát hiện và ngăn tái phát các lỗi phân quyền mà danh sách URL đơn thuần thường bỏ sót.
