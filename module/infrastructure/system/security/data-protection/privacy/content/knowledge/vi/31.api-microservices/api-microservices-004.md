# Field-level authorization trong API

## 1. Vì sao quyền xem bản ghi chưa đủ?

Trong ứng dụng hỗ trợ khách hàng, nhân viên có thể được quyền mở hồ sơ của khách hàng để xử lý yêu cầu. Tuy nhiên, hồ sơ thường chứa nhiều trường với mức độ nhạy cảm khác nhau: tên hiển thị, trạng thái đơn hàng, email, số điện thoại, địa chỉ, thông tin định danh và ghi chú nội bộ. Việc nhân viên **được xem hồ sơ** không đồng nghĩa họ cần **được xem hoặc sửa mọi trường** trong hồ sơ đó.

Giả sử API trả về:

~~~json
{
  "id": "customer-42",
  "displayName": "Nguyễn A",
  "orderStatus": "processing",
  "email": "a@example.test",
  "phone": "+84-900-123-456",
  "identityNumber": "012345678901",
  "internalRiskNote": "Manual review needed"
}
~~~

Màn hình chỉ hiển thị tên và trạng thái đơn hàng, nhưng nếu API gửi cả email, số điện thoại, mã định danh và ghi chú nhạy cảm, người dùng có thể xem chúng trong **Network tab**, bộ nhớ ứng dụng, extension hoặc bản ghi lỗi. Dùng CSS ẩn trường hoặc xóa khỏi giao diện sau khi API trả dữ liệu không khắc phục được việc **API đã tiết lộ thông tin vượt phạm vi quyền**.

**Field-level authorization** là cơ chế quyết định **ai được thực hiện thao tác nào đối với trường dữ liệu nào, trên bản ghi nào và trong ngữ cảnh nào**. Quyết định được thực thi tại phía máy chủ/API, trước khi đọc dữ liệu để trả ra hoặc trước khi chấp nhận thay đổi dữ liệu do client gửi.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, kiểm soát quyền theo trường là cách triển khai cụ thể các nguyên tắc bảo vệ dữ liệu cá nhân: **giới hạn mục đích, thu thập và cung cấp tối thiểu, Privacy by Design, quản lý chia sẻ, minh bạch, lưu giữ và xóa dữ liệu, hỗ trợ quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư**.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt phân quyền theo endpoint, bản ghi và trường; tách quyền đọc với quyền ghi.
- Mô hình hóa chính sách dựa trên vai trò, quan hệ sở hữu, mục đích và thuộc tính ngữ cảnh.
- Áp dụng **default deny** và danh sách trường cho phép đối với API đọc, ghi, xuất và tìm kiếm.
- Ngăn lỗi trả thừa trường, mass assignment, broken object property level authorization và rò rỉ qua dữ liệu dẫn xuất.
- Thiết kế kiểm thử API chống vượt quyền cho REST, GraphQL, batch và microservices.
- Ghi nhận quyết định kiểm toán mà không vô tình sao chép dữ liệu cá nhân vào log.

## 2. Ba tầng quyền cần kiểm tra

| Tầng kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Endpoint/action** | Người gọi có được phép thực hiện thao tác này không? | Có được gọi API cập nhật hồ sơ hay không? |
| **Object/record-level** | Người gọi có được phép thao tác trên **bản ghi cụ thể** không? | Nhân viên thuộc nhóm được giao phiếu hỗ trợ cho khách hàng 42 không? |
| **Field/property-level** | Người gọi được đọc hoặc sửa **trường cụ thể** nào trên bản ghi đó? | Được đọc số điện thoại đã che, nhưng không được đọc mã định danh; được sửa ghi chú hỗ trợ, không được sửa trạng thái xác minh |

Mỗi tầng giải quyết một vấn đề. Chỉ có quyền gọi GET /customers/:id chưa đủ để cho phép đọc mọi bản ghi, và chỉ có quyền đọc bản ghi chưa đủ để trả về mọi trường.

Đặc biệt, cần tách bốn loại quyền:

1. **Read:** được nhận giá trị nào, ở mức đầy đủ, đã che hay chỉ biết trạng thái?
2. **Write:** được sửa trường nào, với điều kiện và quy trình nghiệp vụ nào?
3. **Filter/sort/search:** được đặt điều kiện tìm kiếm hoặc sắp xếp theo trường nào?
4. **Export/share/aggregate:** được nhận dữ liệu đó qua bản xuất, báo cáo hoặc kết quả tổng hợp không?

Một người không được đọc trường lương vẫn có thể suy ra mức lương nếu API cho phép **lọc theo mức lương** và trả về số kết quả. Vì vậy, chỉ làm sạch JSON response là chưa đủ cho mọi trường hợp.

## 3. Khái niệm cần phân biệt

### 3.1. Authentication và authorization

**Authentication** xác định danh tính người gọi: người dùng, dịch vụ, tài khoản máy hoặc tác vụ nền. **Authorization** quyết định danh tính đó được phép thực hiện hành động gì trong ngữ cảnh cụ thể. Token hợp lệ chỉ chứng minh cơ chế xác thực đã chấp nhận danh tính/phạm vi token; nó không tự động cho phép xem bất kỳ trường nhạy cảm nào.

Ở kiến trúc microservices, API gateway có thể xác thực token nhưng dịch vụ sở hữu dữ liệu vẫn cần quyết định phân quyền ở mức bản ghi và trường. Gateway thường không có đầy đủ ngữ cảnh về quyền sở hữu, trạng thái hồ sơ, phân công công việc hoặc mục đích sử dụng.

### 3.2. Data masking, redaction và field authorization

| Kỹ thuật | Mục tiêu | Mối quan hệ |
| --- | --- | --- |
| **Field authorization** | Quyết định có được truy cập/sửa một trường không | Quyết định chính sách phải được áp tại server |
| **Masking** | Giảm độ chi tiết giá trị được hiển thị | Có thể là một kết quả của chính sách: chỉ được xem số cuối |
| **Redaction/omission** | Bỏ trường khỏi dữ liệu trả về hoặc bản xuất | Cách thực thi khi không có quyền xem; cần tránh làm lộ từ trường khác |
| **Encryption** | Bảo vệ dữ liệu khi lưu/truyền | Không thay thế quyền; dữ liệu sau giải mã vẫn cần kiểm tra người được xem |
| **Validation** | Kiểm tra kiểu dữ liệu, định dạng, giới hạn đầu vào | Không thay thế quyền ghi: chuỗi hợp lệ vẫn có thể là trường người gọi không được sửa |

**Điểm cốt lõi:** không được dựa vào việc giao diện che dữ liệu để thực thi phân quyền. Nếu quyền chỉ cho phép số điện thoại đã che, API nên trả **maskedPhone** và không trả trường **phone** đầy đủ ở cùng phản hồi.

### 3.3. Ngữ cảnh và quyền theo mục đích

RBAC (quyền theo vai trò) thường là điểm bắt đầu, nhưng vai trò đơn lẻ có thể quá rộng. Đối với dữ liệu cá nhân, quyết định theo trường có thể cần thêm:

- **Subject:** danh tính và nhóm quyền của người gọi.
- **Action:** read, update, reveal, export, filter...
- **Resource:** bản ghi và tổ chức/tenant sở hữu.
- **Field:** trường hoặc nhóm trường muốn truy cập.
- **Relationship:** người dùng có là chủ hồ sơ, người phụ trách phiếu, thành viên nhóm liên quan không?
- **Purpose/context:** người gọi xử lý công việc gì, trạng thái phiếu, điều kiện xác minh, mức rủi ro, thời hạn cấp quyền.

ABAC (thuộc tính) và ReBAC (quan hệ) có thể hỗ trợ các điều kiện này. Mục đích chỉ do client tự khai báo, ví dụ gửi purpose=SUPPORT, **không đủ để cấp quyền**; server phải kiểm tra hành động có gắn với công việc hợp lệ và chính sách được phê duyệt.

## 4. Xây dựng ma trận quyền cho từng trường

Giả sử hệ thống có ba nhóm: khách hàng tự quản lý tài khoản, nhân viên hỗ trợ được giao yêu cầu, nhân viên quản lý rủi ro. Một chính sách **minh họa**:

| Trường của customer | Chính chủ | Nhân viên hỗ trợ có phiếu hợp lệ | Nhân viên quản lý rủi ro |
| --- | --- | --- | --- |
| displayName | Đọc, sửa có xác minh khi cần | Đọc | Đọc |
| orderStatus | Đọc | Đọc | Đọc khi liên quan |
| maskedPhone | Đọc | Đọc | Đọc khi liên quan |
| phone đầy đủ | Đọc, sửa qua quy trình xác minh | Xem theo yêu cầu riêng có kiểm tra mục đích | Chỉ xem nếu thực sự cần cho nhiệm vụ |
| identityNumber | Không trả qua API hồ sơ chung; thao tác riêng theo quy trình | Không được đọc | Xem có kiểm soát trong nghiệp vụ được duyệt |
| internalRiskNote | Không được đọc | Không được đọc | Đọc/ghi theo trách nhiệm chuyên môn |
| verificationStatus | Đọc | Đọc trạng thái khái quát | Đọc; chỉ tác vụ được ủy quyền mới được sửa |
| role, tenantId, accountOwnerId | Không được sửa qua cập nhật hồ sơ chung | Không được sửa | Không được sửa qua API chung |

Ma trận này chỉ là ví dụ về cách lập chính sách, không khẳng định mọi doanh nghiệp đều phải cấp đúng các quyền đó. Phải điều chỉnh theo mục đích xử lý, nghĩa vụ áp dụng và đánh giá rủi ro.

Các quy tắc thiết kế:

1. **Mặc định từ chối (deny by default).** Nếu không có chính sách cho trường, không trả ra và không cho ghi.
2. **Tách read/write/reveal/export.** Quyền đọc một trường không có nghĩa có quyền sửa hoặc xuất hàng loạt.
3. **Gắn quyền với đối tượng.** Nhân viên hỗ trợ không được xem khách hàng không liên quan chỉ vì có vai trò support.
4. **Phạm vi theo tenant.** Không tin tenantId do người gọi gửi khi quyết định phạm vi; lấy ngữ cảnh tổ chức đã xác thực.
5. **Chỉ trả điều cần thiết.** Có quyền xem không đồng nghĩa endpoint nào cũng cần trả mọi dữ liệu mà người đó có quyền.
6. **Không cho client chọn chính sách.** Quyền và field projection cuối cùng phải được tính phía server.

## 5. Thiết kế API đọc: chọn trường an toàn tại nguồn

### 5.1. Quy tắc response allowlist

Một API danh sách hồ sơ cho hỗ trợ có thể trả:

~~~json
{
  "id": "customer-42",
  "displayName": "Nguyễn A",
  "orderStatus": "processing",
  "maskedPhone": "•••• 3456"
}
~~~

Không đưa email, số điện thoại gốc, số định danh hoặc ghi chú nội bộ vào JSON rồi trông chờ giao diện ẩn các thuộc tính đó.

Khi hỗ trợ có nhiệm vụ xác minh số điện thoại, họ có thể thực hiện hành động riêng:

~~~http
POST /api/customers/customer-42/phone-reveal
Content-Type: application/json

{"caseId":"case-811","purposeCode":"CUSTOMER_CALLBACK"}
~~~

Endpoint này phải **kiểm tra lại** quyền, quan hệ giữa người gọi, phiếu và khách hàng, trạng thái phiếu, mục đích được phép; trả số đầy đủ chỉ khi đáp ứng điều kiện. Có thể áp dụng giới hạn tần suất, hiển thị tạm thời, kiểm toán có giới hạn và yêu cầu xác thực tăng cường tùy rủi ro. Không dùng query string chứa số điện thoại, token hoặc dữ liệu nhạy cảm.

### 5.2. Tách kiểu dữ liệu nội bộ và kiểu response

Ví dụ TypeScript (các hàm repository/policy là interface minh họa):

~~~ts
type CustomerRow = {
  id: string;
  tenantId: string;
  displayName: string;
  orderStatus: "processing" | "delivered";
  phone: string;
  email: string;
  identityNumber: string | null;
  internalRiskNote: string | null;
};

type Actor = {
  id: string;
  tenantId: string;
  role: "customer" | "support" | "risk";
};

type CustomerSummary = {
  id: string;
  displayName: string;
  orderStatus: string;
  maskedPhone?: string;
};

function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, "");
  return digits.length > 4 ? "•••• " + digits.slice(-4) : "••••";
}

async function readCustomerSummary(
  actor: Actor,
  customerId: string
): Promise<CustomerSummary> {
  // Kho dữ liệu phải áp ràng buộc tenant tại truy vấn.
  const customer: CustomerRow | null =
    await customerRepo.findByTenantAndId(actor.tenantId, customerId);

  if (!customer || !(await policy.canReadCustomer(actor, customer))) {
    // Có thể trả 404 cho cả trường hợp không tồn tại/không được đọc
    // để giảm khả năng dò sự tồn tại của bản ghi.
    throw new NotFoundError();
  }

  const result: CustomerSummary = {
    id: customer.id,
    displayName: customer.displayName,
    orderStatus: customer.orderStatus
  };

  if (await policy.canReadField(actor, customer, "maskedPhone")) {
    result.maskedPhone = maskPhone(customer.phone);
  }
  return result; // Không spread customer hoặc serialize toàn bộ row.
}
~~~

Tách kiểu response tránh vô tình chuyển đối tượng ORM chứa tất cả thuộc tính thành JSON. Đặc biệt, **không dùng** các cách như trả nguyên customer, Object.assign(result, customer), hoặc sao chép toàn bộ object rồi xóa vài khóa nhạy cảm. Mỗi trường mới được thêm vào schema cơ sở dữ liệu có thể bị lộ nếu cách trả về mặc định là “tất cả trừ blacklist”.

Trong triển khai thực, có thể thêm **projection ngay tại truy vấn** để không tải các trường không cần khỏi database. Đối với maskedPhone, cần cách đọc có kiểm soát trường gốc để tạo giá trị che, hoặc lưu giá trị đã che riêng nếu phù hợp thiết kế. Cần bảo vệ cả memory, logs, tracing và đường đi dữ liệu nội bộ.

### 5.3. Field selection do client yêu cầu không phải quyền

API có thể hỗ trợ tham số fields:

~~~http
GET /api/customers/customer-42?fields=id,displayName,phone
~~~

Trường phone được đưa vào yêu cầu không biến nó thành trường được phép. Server phải giao giữa tập trường **client yêu cầu**, tập trường **endpoint hỗ trợ** và tập trường **chính sách cho phép**. Đối với trường bị cấm, có thể từ chối toàn yêu cầu hoặc loại bỏ trường theo hợp đồng API; điều quan trọng là không bao giờ trả giá trị trái phép.

Với đối tượng có cấu trúc lồng nhau, các đường như addresses.home.line1, paymentMethods.cards hoặc familyMembers[].birthDate cũng cần được đánh giá. Quyền ở object cha không có nghĩa được thấy mọi trường con.

## 6. Thiết kế API ghi: chống mass assignment

Đọc vượt quyền và **ghi vượt quyền** là hai lớp lỗi khác nhau. Ví dụ endpoint PATCH /users/me nhận một object và gán nguyên vào entity:

~~~ts
// Ví dụ KHÔNG AN TOÀN
await userRepo.update(actor.id, request.body);
~~~

Kẻ gọi có thể gửi:

~~~json
{
  "displayName": "Bình",
  "role": "admin",
  "tenantId": "other-tenant",
  "verificationStatus": "verified"
}
~~~

Ngay cả khi giao diện chỉ có ô sửa displayName, client không đáng tin cậy có thể tự thay đổi request. **Validation kiểu dữ liệu không đủ**: role="admin" là chuỗi hợp lệ nhưng không phải trường được sửa trong hành động này.

### 6.1. Ghi bằng allowlist theo thao tác

Ví dụ endpoint chuyên cập nhật tên hiển thị:

~~~ts
type UpdateProfileInput = { displayName: string };

function parseUpdateProfile(body: unknown): UpdateProfileInput {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new BadRequestError("Invalid JSON object");
  }
  const obj = body as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    // Reject field lạ, không âm thầm bỏ qua các thay đổi không có quyền.
    throw new BadRequestError("Unsupported field");
  }
  if (
    typeof obj.displayName !== "string" ||
    obj.displayName.trim().length < 1 ||
    obj.displayName.length > 100
  ) {
    throw new BadRequestError("Invalid displayName");
  }
  return { displayName: obj.displayName.trim() };
}

async function updateOwnDisplayName(
  actor: Actor,
  customerId: string,
  body: unknown
) {
  const input = parseUpdateProfile(body);
  const customer = await customerRepo.findByTenantAndId(
    actor.tenantId,
    customerId
  );

  if (!customer || !(await policy.canUpdateCustomer(actor, customer))) {
    throw new NotFoundError();
  }
  if (!(await policy.canWriteField(actor, customer, "displayName"))) {
    throw new ForbiddenError();
  }

  // Chỉ truyền trường được cho phép. Server không nhận role/tenantId từ body.
  await customerRepo.updateDisplayName({
    tenantId: customer.tenantId,
    customerId: customer.id,
    displayName: input.displayName
  });
  return { success: true };
}
~~~

Trong hệ thống thực, quyền sửa nên được gắn với bản ghi được cập nhật và kiểm tra lại ngay tại ranh giới ghi hoặc transaction để hạn chế race condition, thay đổi tenant/phân công trong khoảng giữa kiểm tra và commit. Cũng cần xử lý concurrency/version để không ghi đè thay đổi mới của người khác.

### 6.2. Những đường ghi dễ bị bỏ sót

- **PUT/PATCH** có trường lồng nhau, JSON Patch paths, merge patch và thuộc tính null.
- **GraphQL mutations** nhận input object chứa nhiều trường hơn biểu mẫu.
- **Bulk update** qua CSV/import hoặc API đồng bộ, không chỉ endpoint cập nhật từng bản ghi.
- **ORM binding** và serializer tự động nhận field mới sau migration.
- **Nested relationship updates** cho phép sửa id của object con hoặc chuyển chủ sở hữu.
- **Admin override** và công cụ hỗ trợ nội bộ chưa kiểm tra quyền theo ngữ cảnh.

Với JSON Patch, không chỉ kiểm tra tên field trong JSON body; phải kiểm soát từng operation (add, remove, replace, move, copy, test), từng path và cả đường nguồn trong thao tác copy/move. Đường dẫn có thể đi qua mảng hoặc các object lồng nhau. Nếu ứng dụng không cần JSON Patch linh hoạt, endpoint chuyên biệt với schema nhỏ thường dễ kiểm soát hơn.

## 7. REST, GraphQL và gRPC: cùng nguyên tắc, khác điểm chặn

| Kiểu API | Nguy cơ điển hình | Nơi áp chính sách |
| --- | --- | --- |
| REST | Trả toàn bộ object, hỗ trợ fields không kiểm soát, mass assignment | Handler/service và response mapper, truy vấn object theo tenant |
| GraphQL | Client chọn field sâu, alias, fragment, nested resolver; mutation input quá rộng | Resolver/field-level policy, DataLoader và tầng dịch vụ; tránh lấy lại bằng đường query khác |
| gRPC | Message có trường nhạy cảm, service nội bộ gọi trực tiếp bypass gateway | Interceptor kết hợp service method policy, mapping protobuf response an toàn |
| Event bus / webhook | Payload tự động phát tán sang nhiều consumer | Schema sự kiện tối thiểu, policy trước publish, kiểm soát consumer và mục đích |
| Batch / export | Một quyền nhỏ bị sử dụng để tải hàng nghìn bản ghi và trường | Kiểm tra quyền theo tập bản ghi/trường, phạm vi, hạn mức và phê duyệt riêng |

### 7.1. GraphQL: resolver phải kiểm tra quyền thực sự

Ví dụ query:

~~~graphql
query {
  customer(id: "customer-42") {
    id
    displayName
    identityNumber
    orders {
      paymentMethod {
        cardholderName
      }
    }
  }
}
~~~

Nếu resolver customer chỉ kiểm tra quyền xem bản ghi và serializer cho truy cập mọi thuộc tính, GraphQL cho phép client yêu cầu trường không có trên trang web. Quyền phải được thực thi tại resolver hoặc lớp policy trung tâm cho **identityNumber** và dữ liệu lồng nhau. Không phụ thuộc vào việc giao diện không tạo query đó.

Một chính sách rõ ràng có thể làm:

~~~ts
const resolvers = {
  Customer: {
    identityNumber: async (
      customer: CustomerRow,
      _args: unknown,
      context: { actor: Actor }
    ) => {
      if (!(await policy.canReadField(
        context.actor,
        customer,
        "identityNumber"
      ))) {
        // Chọn null/GraphQL error theo schema và hợp đồng công khai;
        // không bao giờ trả dữ liệu gốc khi bị từ chối.
        return null;
      }
      return customer.identityNumber;
    }
  }
};
~~~

Một field trả null có thể làm client không phân biệt được “không có dữ liệu” với “không có quyền”. Có thể dùng lỗi/field trạng thái theo hợp đồng an toàn, nhưng không nên tiết lộ chi tiết quyền nội bộ hoặc sự tồn tại của object cho người không được phép.

### 7.2. gRPC và lời gọi giữa các dịch vụ

Lời gọi nội bộ không tự động đáng tin chỉ vì nằm trong mạng riêng hoặc dùng mTLS. Cần xác minh **service identity**, quy tắc người dùng được đại diện (on-behalf-of), hành động và mức dữ liệu tối thiểu mà downstream service thực sự cần.

Ví dụ, dịch vụ gửi thông báo chỉ cần số điện thoại để gửi tin nhắn có thể nhận một tác vụ gửi đã được cho phép và tham chiếu bí mật một lần, thay vì nhận toàn bộ hồ sơ khách hàng. Dịch vụ báo cáo chỉ cần giá trị tổng hợp nên không cần nhận cột định danh chi tiết.

Không mù quáng tin header như X-User-Role hoặc X-Tenant-Id do client gửi. Ngữ cảnh ủy quyền phải đến từ cơ chế tin cậy, có kiểm tra chữ ký/nguồn phát, phạm vi và thời hạn; service tiêu thụ phải kiểm tra phù hợp với dữ liệu nó sở hữu.

## 8. Central policy và các điểm thực thi

Trong microservices, mỗi dịch vụ có thể chứa nhiều endpoint và model khác nhau. Nếu từng controller tự viết if role === "admin" rời rạc, rất dễ sinh khác biệt quyền. Một kiến trúc tốt tách:

- **Policy Decision Point (PDP):** trả lời cho chủ thể, hành động, bản ghi, trường và ngữ cảnh có được phép hay không.
- **Policy Enforcement Point (PEP):** chặn thực tế tại API handler, resolver, service, query hoặc event publisher.
- **Policy Information Point (PIP):** cung cấp thuộc tính tin cậy như vai trò, tenant, quan hệ phân công, trạng thái phiếu, trạng thái tài khoản.
- **Policy Administration:** quản lý, phê duyệt, kiểm thử và phiên bản hóa quy tắc.

~~~mermaid
flowchart TD
    U[User/client hoặc service] --> G[Gateway xác thực]
    G --> E[API / PEP]
    E --> P[PDP: subject + action + object + field + context]
    P --> I[PIP: role, tenant, assignment, purpose]
    P -->|Deny| D[Không đọc/ghi dữ liệu trái phép]
    P -->|Permit| S[Service: query/projection/update giới hạn]
    S --> M[Mapping response theo allowlist]
    M --> R[Trả dữ liệu được phép]
    E --> A[Audit quyết định, không log giá trị nhạy cảm]
~~~

**Gateway là một tuyến kiểm soát, không phải nơi duy nhất chịu trách nhiệm.** Dịch vụ nhận dữ liệu phải chống việc bỏ qua gateway, caller nội bộ sai quyền, batch job bị cấp rộng và dịch vụ gọi lại endpoint theo vai trò quá cao.

Đặc biệt, khi policy thay đổi hoặc quyền nhân viên bị thu hồi, cơ chế cache quyết định phải có TTL/chính sách vô hiệu hóa phù hợp. Đối với trường nhạy cảm, không tái sử dụng quyết định cho actor khác, bản ghi khác, tenant khác, hành động khác hoặc mục đích khác. Lỗi gọi PDP hoặc không thể xác định ngữ cảnh cần có hành vi an toàn: **fail closed** cho quyết định truy cập nhạy cảm, cùng thông báo và khả năng giám sát phù hợp.

## 9. Bẫy rò rỉ dù response đã bị lọc

| Đường rò rỉ | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Filter/search** | Người không được đọc lương thử salaryMin thay đổi dần để suy ra khoảng lương | Phân quyền trường lọc, giới hạn truy vấn, giảm độ chi tiết kết quả, kiểm soát thống kê |
| **Sort/order** | Sắp xếp danh sách theo field nội bộ, suy ra thứ tự giá trị | Chỉ cho sort theo danh sách trường được phép |
| **Aggregate/count** | Đếm số bản ghi có trạng thái bệnh lý hiếm | Chặn hoặc gộp nhóm; đánh giá k-anonymity/nguy cơ suy luận theo ngữ cảnh |
| **Derived fields** | riskScore, segment hoặc nhãn gợi ý gián tiếp tiết lộ dữ liệu nhạy cảm | Xem dữ liệu dẫn xuất là một trường cần phân quyền và đánh giá |
| **Errors** | Lỗi validation trích lại identityNumber hoặc cho biết field tồn tại | Lỗi tối thiểu, không echo dữ liệu bí mật |
| **Logs/traces** | Middleware ghi request body, JSON response và SQL params | Lọc trường, masking phù hợp, không log token/PII thô |
| **Caching/CDN** | Response chứa phone đầy đủ bị cache và trả cho tài khoản khác | Key cache đúng scope hoặc không cache; cân nhắc Cache-Control: private/no-store |
| **Bulk/export/report** | UI bị che nhưng CSV, PDF, email lại xuất full record | Chung policy hoặc policy riêng nghiêm hơn cho export |
| **Metadata/schema** | GraphQL introspection hoặc lỗi tiết lộ tên trường nội bộ | Không coi che schema là ranh giới bảo mật; phân quyền thực tế cho resolver |
| **Nested relations** | Được xem order nhưng nhận thêm paymentMethod.billingAddress | Kiểm tra mỗi quan hệ/field nhạy cảm theo ngữ cảnh |
| **Event/CDC** | Chỉ lọc API nhưng change-data-capture phát full row lên message bus | Thiết kế payload tối thiểu và quyền subscription/consumer |

Ẩn tên field trong tài liệu hoặc GraphQL schema không thay thế phân quyền. Có những metadata vô hại đối với người này nhưng nhạy cảm đối với người khác; mô hình đe dọa cần xem cả truy vấn kết hợp, tần suất và khả năng suy luận.

## 10. Quyền đọc/ghi theo mục đích và vòng đời dữ liệu

Field-level authorization không chỉ phục vụ chống tấn công. Nó là biện pháp cho **privacy-by-default** trong toàn bộ vòng đời:

1. **Xác định mục đích:** nêu rõ nghiệp vụ nào cần mỗi trường. Nếu chỉ cần kiểm tra khách hàng đã xác minh, trả verificationStatus thay vì identityNumber.
2. **Thu thập và lưu tối thiểu:** không thu thập trường mà dịch vụ không cần; không nhân bản full customer profile sang mọi microservice.
3. **Chia sẻ có kiểm soát:** định nghĩa schema và policy cho từng bên nhận, nhà cung cấp và consumer; cấm dữ liệu không thuộc mục đích chia sẻ.
4. **Minh bạch:** thông báo nhóm dữ liệu, mục đích sử dụng, quyền truy cập và việc chia sẻ ở mức phù hợp; không đánh tráo việc “không hiển thị” thành “không xử lý”.
5. **Retention:** quyền xem theo trường không thay thế lịch xóa; dữ liệu nhạy cảm có thể vẫn nằm ở DB, backup, search index, logs và archive.
6. **Quyền của chủ thể dữ liệu:** đối với yêu cầu truy cập, sửa hoặc xóa hợp lệ, thiết kế quy trình chuyên dụng có kiểm soát, tránh đưa quyền sửa/xóa nhạy cảm vào endpoint hồ sơ chung.
7. **Đánh giá tác động quyền riêng tư:** xem xét quy mô dữ liệu, mức độ nhạy cảm, khả năng suy luận từ dữ liệu dẫn xuất, quyền truy cập nội bộ và tác động nếu chính sách field-level bị lỗi.

Đối với quy trình quản trị đặc biệt hoặc điều tra có thẩm quyền, có thể thiết kế luồng **break-glass** được phê duyệt trước, xác thực tăng cường, phạm vi hẹp, thời hạn ngắn và kiểm toán độc lập. Không biến break-glass thành vai trò “superadmin” truy cập tùy ý mọi trường trong các API thường ngày.

## 11. Ghi audit log cho quyết định theo trường

Audit log có thể ghi lại lần mở trường nhạy cảm, quyết định từ chối, thay đổi quyền và thao tác xuất dữ liệu. Nhưng chính log cũng có thể làm lộ dữ liệu cá nhân nếu ghi nguyên body hoặc giá trị field.

Ví dụ sự kiện:

~~~json
{
  "eventType": "customer.field.reveal",
  "actorRef": "staff-182",
  "resourceRef": "customer-42",
  "fieldClass": "CONTACT_PHONE",
  "action": "reveal",
  "purposeCode": "SUPPORT_CASE",
  "outcome": "allowed",
  "caseRef": "case-811",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

**Không ghi số điện thoại đầy đủ, access token hoặc mã định danh gốc** vào audit log để “lưu bằng chứng”. Các mã tham chiếu trong ví dụ vẫn có thể liên kết với cá nhân, cần bảo vệ bằng phân quyền, thời hạn lưu giữ, kiểm soát chia sẻ và cơ chế xử lý quyền riêng tư.

Nên cân nhắc ghi lý do từ chối ở mức mã chính sách phù hợp cho điều tra nội bộ, tránh tiết lộ cấu trúc quyền hoặc sự tồn tại của đối tượng trong thông báo trả client. Với tác vụ tải hàng loạt, cần ghi nhận phạm vi, số lượng và người phê duyệt mà không sao chép dữ liệu nguồn.

## 12. Kiểm thử phân quyền: ma trận actor × action × field

Không chỉ kiểm tra giao diện. Hãy dùng client HTTP độc lập, GraphQL query hoặc gRPC test client để thử các đường mà giao diện không hỗ trợ trực tiếp.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Nhân viên hỗ trợ có phiếu hợp lệ gọi GET customer | Chỉ trả các trường được phép ở phạm vi mục đích |
| Nhân viên hỗ trợ gọi GET customer không được giao | Từ chối phù hợp; không tiết lộ dữ liệu/bản ghi |
| Thay customerId thành hồ sơ tenant khác | Không truy cập được, kể cả đoán được ID |
| Thêm fields=identityNumber hoặc GraphQL chọn trường nhạy cảm | Không trả trường không được quyền |
| Dùng query filter/sort theo field nhạy cảm | Bị từ chối hoặc bị ràng buộc bởi policy |
| PUT/PATCH gửi role, tenantId, verificationStatus | Từ chối; không thay đổi các trường đó |
| JSON Patch copy/move từ đường nhạy cảm | Không đọc hoặc ghi qua path trái phép |
| Dùng trường lồng nhau và mảng object | Mọi nested property tuân thủ chính sách |
| Truy cập từ service nội bộ bypass gateway | Downstream vẫn kiểm tra identity và field policy |
| Gọi API xuất CSV/PDF hoặc webhook | Không xuất trường vượt phạm vi dù GET thông thường đã lọc |
| Chuyển quyền trong lúc request hoặc xóa assignment | Yêu cầu mới bị từ chối, thay đổi nhạy cảm có kiểm soát nhất quán |
| PDP timeout/cache stale | Fail closed cho trường nhạy cảm; có cảnh báo phù hợp |
| Gọi API bằng danh tính khác nhưng cùng cache key | Không nhận dữ liệu của người gọi trước |
| Lỗi validation, request log, tracing | Không phản chiếu giá trị nhạy cảm hoặc token |

### 12.1. Kiểm thử hai chiều

Đối với mỗi trường, phải kiểm tra cả:

- **Negative test:** actor không đủ quyền cố đọc, ghi, lọc, sắp xếp, xuất hoặc chọn nested field thì bị chặn.
- **Positive test:** actor có quyền thực sự thực hiện được thao tác cần thiết và chỉ nhận đúng dữ liệu mong đợi. Điều này phát hiện chính sách quá chặt gây cản trở nghiệp vụ.

Ví dụ một bộ dữ liệu kiểm thử gồm ba tenant, hai nhân viên hỗ trợ (một người có phiếu và một người không), một khách hàng chính chủ, một người quản lý rủi ro. Thử với cùng endpoint và cùng field để bảo đảm quyết định khác nhau vì quan hệ/quyền đã được cấu hình, không vì danh sách hard-code trên UI.

### 12.2. Kiểm thử field mới được thêm vào schema

Đây là tình huống rất thường xảy ra: nhóm phát triển thêm trường passportScanUrl hoặc riskFlag vào entity, nhưng quên thêm quy tắc bảo vệ. Nếu API serialize toàn bộ entity, trường mới có thể lập tức bị lộ.

Vì vậy, nên có kiểm thử hợp đồng response theo **allowlist** và quy tắc kiểm tra schema/policy: trường mới không xuất hiện trong API cũ cho đến khi được đánh giá và đưa vào chính sách. Với serialization tự động hoặc code generation, cần xác minh cách loại trừ trường mới thực sự hoạt động.

## 13. Tình huống thực hành: microservices quản lý khách hàng

**Bối cảnh:** hệ thống có ba dịch vụ:

- Customer Service lưu hồ sơ, liên hệ, thông tin định danh, trạng thái xác minh.
- Support Service quản lý yêu cầu hỗ trợ và phân công nhân viên.
- Notification Service gửi tin nhắn khi phiếu có cập nhật.

Nhân viên Support được quyền xem phiếu và mở hồ sơ khách hàng. Ban đầu, Support Service gọi Customer Service để lấy một đối tượng **CustomerFullProfile** gồm mọi thuộc tính; giao diện che số định danh, nhưng phản hồi nội bộ và log vẫn ghi toàn bộ dữ liệu.

**Vấn đề:**

1. Service Support có quyền truy cập rộng hơn mục đích nghiệp vụ.
2. Nhân viên không được giao phiếu có thể đổi customerId để xem hồ sơ khác.
3. Endpoint PATCH dùng object spread nên có thể thay đổi verificationStatus.
4. CSV export từ Support trả full profile.
5. Notification Service nhận cả hồ sơ trong message queue dù chỉ cần gửi thông báo.

**Thiết kế cải tiến:**

1. Customer Service cung cấp contract chuyên biệt **SupportCustomerSummary**, chỉ gồm id, displayName, orderStatus và maskedPhone.
2. Mỗi request mang danh tính caller tin cậy và ngữ cảnh phân công; Customer Service kiểm tra tenant, quyền trên bản ghi, vai trò và nhu cầu field-level. Khi kiểm tra phân công từ Support Service, giao thức cần tránh tin trực tiếp client-supplied caseId.
3. Dữ liệu liên hệ đầy đủ chỉ được truy cập qua hành động reveal riêng, có chính sách và kiểm toán; client không nhận full profile khi chỉ cần bảng danh sách.
4. API cập nhật sử dụng DTO nhỏ và allowlist theo action, từ chối trường bất ngờ; thao tác thay verificationStatus đi qua quy trình chuyên biệt có quyền riêng.
5. Export áp dụng policy độc lập nghiêm hơn, có giới hạn phạm vi và kiểm soát hàng loạt.
6. Notification Service nhận job gửi thông báo có trường tối thiểu/ủy quyền phù hợp, không nhận bản sao đầy đủ của Customer.
7. Tổ chức giới hạn retention cho log, bản xuất và các bản sao; người dùng được thông báo minh bạch và có cơ chế thực hiện quyền của chủ thể dữ liệu theo quy định áp dụng.

**Câu hỏi tự đánh giá:**

- Nếu nhân viên được xem số điện thoại đã che, API có được trả số thật rồi cho frontend che không? Vì sao?
- Một quyền read ở cấp customer có tự động bao hàm quyền read identityNumber không?
- Field được bỏ khỏi JSON response nhưng vẫn cho phép filter bằng số định danh: rủi ro còn không?
- Gateway xác thực người gọi thành công có đủ để một dịch vụ nội bộ trả mọi trường không?
- Có trường mới chứa dữ liệu sức khỏe được thêm vào entity. Thiết kế nào bảo đảm API cũ mặc định không để lộ nó?

## 14. Checklist trước khi phát hành

| Nội dung | Điều kiện đạt |
| --- | --- |
| Mô hình quyền | Có ma trận actor/action/resource/field/purpose, được phê duyệt theo nghiệp vụ |
| Default deny | Field không có chính sách không thể đọc, ghi, lọc, xuất hoặc truy xuất qua đường khác |
| Object và tenant | Server xác minh quyền với bản ghi cụ thể và tenant; không tin ID/quyền client tự khai |
| Response | DTO và projection allowlist, không trả nguyên ORM object; tránh dữ liệu nhạy cảm trong nested relation |
| Input | Validate schema và allowlist quyền ghi; xử lý JSON Patch, nested input và mass assignment |
| Cross-service | Kiểm tra caller/service identity, on-behalf-of context và quyền tại nơi sở hữu dữ liệu |
| Cache | Không dùng chung response/policy decision giữa actor, tenant, purpose khác nhau |
| Tìm kiếm | Filter/sort/aggregate/derived fields không trở thành đường suy luận thông tin trái phép |
| Audit | Ghi hành động và kết quả, tránh log giá trị nhạy cảm; có retention và quyền đọc log |
| Ngoại lệ | Quyền truy cập khẩn cấp có giới hạn, phê duyệt, thời hạn và kiểm toán |
| Kiểm thử | Có cả positive và negative tests cho REST, GraphQL/gRPC, bulk/export và service-to-service |
| Privacy lifecycle | Giới hạn mục đích, chia sẻ, thông báo, lưu giữ/xóa và quyền của chủ thể dữ liệu được xem xét |

## 15. Ghi nhớ

- **Quyền truy cập endpoint, bản ghi và trường là ba tầng khác nhau.** Phải kiểm tra đúng tầng, đúng hành động và đúng ngữ cảnh.
- **Đọc và ghi là hai quyền độc lập.** Không cho phép client sửa bất kỳ thuộc tính nào chỉ vì có thể gọi API cập nhật.
- **Mặc định từ chối, trả về allowlist.** Field mới trong database không được tự động xuất hiện trong response hoặc trở thành field có thể cập nhật.
- **Mỗi bề mặt dữ liệu đều cần chính sách.** REST, GraphQL, gRPC, batch, export, search, cache, sự kiện và truy cập nội bộ đều có thể làm lộ trường nhạy cảm.
- **Privacy by Design bắt đầu tại nguồn:** giảm dữ liệu được xử lý/chia sẻ, thực thi quyền tại server, kiểm toán có giới hạn, lưu giữ/xóa đúng mục đích và hỗ trợ quyền của chủ thể dữ liệu.
