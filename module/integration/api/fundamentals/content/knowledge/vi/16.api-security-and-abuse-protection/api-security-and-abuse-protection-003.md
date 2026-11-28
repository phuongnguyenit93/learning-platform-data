# Ngăn cập nhật ngoài ý muốn qua trường dữ liệu không được phép

Một API cho phép người dùng sửa **ghi chú giao hàng** của đơn hàng không có nghĩa người dùng được sửa luôn **chủ sở hữu**, **tổ chức sở hữu**, **tổng tiền** hoặc **trạng thái thanh toán**. Nếu server nhận mọi trường trong JSON rồi sao chép thẳng vào bản ghi dữ liệu, một request có cú pháp hoàn toàn hợp lệ có thể tạo ra thay đổi trái quy tắc nghiệp vụ.

Vấn đề thường được gọi là **mass assignment** hoặc **overposting**: quá trình tự động gán thuộc tính từ dữ liệu client cung cấp vào đối tượng nội bộ mà thiếu danh sách trường và quyền cập nhật phù hợp. Trong API, đây là một dạng rủi ro liên quan đến **Broken Object Property Level Authorization (BOPLA)**: người gọi được phép truy cập một tài nguyên nhưng lại có thể thao tác trên thuộc tính họ không được phép sửa.

Bài học nằm trong chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy**, thuộc module **INTEGRATION_API_FUNDAMENTALS**. Khi thiết kế API như một hợp đồng giữa các hệ thống, cần định nghĩa rõ **trường nào client được gửi**, **trường nào server sở hữu**, **quyền nào áp dụng cho từng trường** và **cách server từ chối cập nhật ngoài ý muốn**. Kiểm tra JSON đúng kiểu mới chỉ là bước đầu; kiểm soát quyền sửa dữ liệu mới bảo vệ được ngữ nghĩa và tính toàn vẹn.

## 1. Một lỗi nhỏ trong cập nhật có thể thay đổi dữ liệu quan trọng

Giả sử API hỗ trợ chỉnh sửa ghi chú và địa chỉ giao hàng khi đơn hàng còn ở trạng thái **draft**:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{
  "shipping_note": "Giao trong giờ hành chính",
  "shipping_address": {
    "city": "Hà Nội"
  }
}
~~~

Đây là yêu cầu hợp lệ **nếu** người gọi có quyền sửa đơn hàng, trạng thái cho phép thay đổi và hợp đồng chấp nhận các trường đó. Tuy nhiên, một client không đáng tin có thể tự gửi thêm trường vốn chỉ nên được server quản lý:

~~~json
{
  "shipping_note": "Giao trong giờ hành chính",
  "tenant_id": "org_other",
  "owner_id": "user_other",
  "total_amount": 0,
  "payment_status": "paid",
  "status": "delivered"
}
~~~

Server **không được coi các trường thêm vào là hợp lệ chỉ vì JSON parse thành công**. Những giá trị trên có thể làm chuyển quyền sở hữu, sai lệch đối soát hoặc bỏ qua quy trình giao hàng nếu bị ghi thẳng vào cơ sở dữ liệu.

Một triển khai nguy hiểm có thể mang ý tưởng sau:

~~~typescript
// KHÔNG NÊN: body do caller kiểm soát được sao chép vào đối tượng lưu trữ.
const input = await request.json();
Object.assign(orderRecord, input);
await orderRepository.save(orderRecord);
~~~

Đây là đoạn mã **minh họa lỗi thiết kế**, không phải cách triển khai được khuyến nghị. Kể cả khi lớp ORM có cơ chế theo dõi thay đổi, việc gán hàng loạt các thuộc tính không kiểm soát vẫn có thể ghi những trường đáng lẽ client không được quyết định.

**Điểm cốt lõi:** bảo vệ không thể phụ thuộc vào việc giao diện chỉ hiển thị hai ô nhập liệu. Người gọi API có thể tự tạo HTTP request, sửa JSON, gửi script hoặc dùng phiên bản client khác. **Ranh giới tin cậy nằm ở server**, nơi dữ liệu phải được giải mã, xác thực, phân quyền và ánh xạ một cách có chủ đích.

## 2. Phân loại thuộc tính theo ai có quyền quyết định

Trước khi thiết kế request schema, hãy phân nhóm trường dữ liệu:

| Loại trường | Ví dụ ở đơn hàng | Quy tắc cập nhật |
| --- | --- | --- |
| **Client-editable** | shipping_note, một số thuộc tính shipping_address | Chỉ được sửa qua endpoint và trạng thái phù hợp |
| **Server-owned** | tenant_id, owner_id, created_at | Server xác định từ ngữ cảnh đã xác thực hoặc sự kiện nội bộ |
| **Computed/derived** | total_amount, tax_amount, risk_score | Tính từ quy tắc nghiệp vụ; không tin vào số client tự khai báo |
| **Lifecycle-controlled** | status, payment_status, fulfilled_at | Chỉ thay đổi thông qua thao tác và điều kiện chuyển trạng thái |
| **Privileged** | approval_override, credit_limit | Cần quyền chuyên biệt và thường cần audit |
| **Read-only projection** | customer.display_name, last_modified_by | Có thể trả trong response nhưng không nhận như thuộc tính được phép sửa |
| **Quan hệ tham chiếu** | customer_id, product_id | Có thể bị giới hạn theo tenant, quyền truy cập và trạng thái tài nguyên |

Một thuộc tính **có thể xuất hiện trong response** hoàn toàn không đồng nghĩa **có thể xuất hiện trong request cập nhật**. Đây là lý do nên tách hợp đồng dữ liệu theo thao tác thay vì dùng một object schema cho mọi request và response.

### 2.1. Quyền sửa phụ thuộc nhiều hơn tên trường

Không phải mọi thuộc tính chỉ có nhãn cố định “được sửa” hoặc “không được sửa”. Ví dụ:

| Trường | Người mua khi draft | Người mua khi confirmed | Nhân viên vận hành |
| --- | --- | --- | --- |
| shipping_note | Có thể sửa | Tùy chính sách | Có thể sửa nếu được ủy quyền |
| shipping_address | Có thể sửa | Thường cần quy trình thay đổi riêng | Theo quy trình vận hành |
| status | Không sửa trực tiếp | Không sửa trực tiếp | Thực hiện hành động nghiệp vụ được cấp quyền |
| total_amount | Không | Không | Không sửa trực tiếp; dùng quy trình tính/điều chỉnh |
| tenant_id | Không | Không | Không tùy ý chuyển quyền sở hữu |
| approved_by | Không | Không | Server ghi từ danh tính thực sự phê duyệt |

Như vậy, **field-level authorization** là quyết định theo **chủ thể + hành động + tài nguyên + trạng thái + trường dữ liệu**. Một danh sách trường cho phép ở mức parser ngăn việc nhận trường ngoài hợp đồng, nhưng server vẫn phải thực hiện kiểm tra quyền/nghiệp vụ trước khi ghi.

## 3. Phân biệt kiểm tra schema và kiểm tra quyền

Có ít nhất bốn câu hỏi độc lập:

1. **JSON có đúng cú pháp không?** Body có parse được hay không?
2. **Trường có nằm trong hợp đồng cập nhật không?** API có cho phép gửi shipping_note nhưng cấm tenant_id?
3. **Giá trị có hợp lệ không?** Ghi chú có quá dài, địa chỉ có đúng kiểu, tiền tệ có phù hợp không?
4. **Caller có quyền sửa trường đó trong hoàn cảnh hiện tại không?** Người mua có được sửa địa chỉ sau khi giao cho đơn vị vận chuyển không?

Nếu chỉ dùng schema cho phép mọi trường có kiểu đúng, request **"payment_status": "paid"** có thể qua bước validation dù người mua không có quyền xác nhận đã thanh toán.

Ngược lại, dù một người quản trị có quyền cập nhật một trường theo quy trình riêng, **endpoint sửa ghi chú giao hàng** vẫn nên từ chối trường đó. Đặc quyền của người gọi không tự thay đổi ngữ nghĩa của endpoint.

### 3.1. Đầu vào không đáng tin dù đến từ hệ thống nội bộ

Trong tích hợp service-to-service, hệ thống phía gọi cũng có thể mắc lỗi serialization, truyền nhầm toàn bộ object hoặc bị xâm nhập. Một service có token hợp lệ không có nghĩa nội dung body của nó được phép ghi vào mọi cột. Server vẫn cần:

- Xác minh danh tính client và quyền thao tác.
- Áp dụng schema request đúng endpoint, phiên bản và loại tài nguyên.
- Chỉ nhận những trường nằm trong danh sách được phép.
- Kiểm tra các bất biến, quan hệ và trạng thái hiện hành.
- Ghi audit cho các hành động nhạy cảm theo chính sách.

Tư tưởng **“client đáng tin nên có thể ghi mọi thuộc tính”** làm ranh giới bảo mật khó kiểm soát khi tích hợp tăng số lượng.

## 4. Dùng request DTO hoặc input model tách khỏi database entity

Một biện pháp hiệu quả là có **request model riêng** cho từng thao tác và chỉ chuyển sang các trường dữ liệu được công bố. Ví dụ, API đơn hàng hỗ trợ một bản cập nhật có chủ đích:

~~~json
{
  "shipping_note": "Để hàng tại quầy lễ tân",
  "shipping_address": {
    "city": "Đà Nẵng",
    "postal_code": "550000"
  }
}
~~~

Request này không chứa **tenant_id**, **owner_id**, **status**, **total_amount** hoặc **version**. Những trường đó có thể tồn tại ở entity nội bộ, nhưng không thuộc hợp đồng patch này.

### 4.1. JSON Schema giới hạn trường đầu vào

Ví dụ schema cho một payload cập nhật có chọn lọc, dùng JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderEditableFields",
  "type": "object",
  "minProperties": 1,
  "additionalProperties": false,
  "properties": {
    "shipping_note": {
      "type": ["string", "null"],
      "maxLength": 500,
      "description": "null xóa ghi chú theo quy ước Merge Patch"
    },
    "shipping_address": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 120
        },
        "postal_code": {
          "type": "string",
          "maxLength": 20
        }
      }
    }
  }
}
~~~

Thuộc tính **additionalProperties: false** tại cấp cao nhất từ chối các khóa ngoài **shipping_note** và **shipping_address**; ở object lồng nhau, nó từ chối các trường khác ngoài **city** và **postal_code**. Cần kiểm tra **từng cấp lồng nhau**: đặt additionalProperties ở object gốc không tự giới hạn mọi object con.

Schema này minh họa một tập trường **được phép về cấu trúc**, chứ chưa chứng minh:

- Người gọi có quyền cập nhật đơn hàng.
- Đơn hàng vẫn ở trạng thái cho phép sửa.
- City và postal_code thực sự khớp nhau theo quy tắc địa chỉ.
- Giá trị cuối cùng sau khi merge đáp ứng những ràng buộc đầy đủ của tài nguyên.
- Quan hệ với tenant hay dữ liệu khác không bị vi phạm.

Những điều kiện đó phải được kiểm tra trong nghiệp vụ và ranh giới dữ liệu thích hợp. JSON Schema là công cụ mô tả/kiểm tra cấu trúc, **không thay thế authorization**.

### 4.2. readOnly trong schema không phải chốt bảo mật

Trong OpenAPI, thuộc tính **readOnly** thường dùng để mô tả trường chỉ xuất hiện ở phản hồi hoặc không được client gửi để ghi. Nhưng mô tả tài liệu **không tự khiến mọi server/framework từ chối ghi**. Việc một thuộc tính có readOnly trong OpenAPI hoặc chú thích trong JSON Schema không phải lý do để server bỏ qua kiểm tra đầu vào và quyền.

Nên sử dụng **schema request chuyên biệt** thay vì tái dùng nguyên schema response:

| Hợp đồng | Trường điển hình |
| --- | --- |
| CreateOrderRequest | customer_id, items, shipping_address |
| UpdateOrderRequest | shipping_note, một số trường shipping_address |
| ConfirmOrderRequest | expected_version hoặc tham số nghiệp vụ cần thiết |
| OrderResponse | id, tenant_id, status, total_amount, created_at, version cùng dữ liệu được phép hiển thị |

Tên trên là ví dụ. Điểm quan trọng là **mỗi thao tác có tập dữ liệu đầu vào độc lập với cấu trúc entity và phản hồi**, tránh vô tình mở quyền khi entity được thêm cột.

## 5. PATCH, PUT và ý nghĩa trường vắng mặt

Chọn phương thức HTTP không tự quyết định được các trường có thể sửa. Server cần công bố rõ phạm vi cập nhật theo từng phương thức và media type.

### 5.1. PATCH chỉ cập nhật phần được phép

Ví dụ API hỗ trợ **JSON Merge Patch**:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{
  "shipping_note": "Giao sau 17 giờ"
}
~~~

Trong mô hình JSON Merge Patch (RFC 7396), trường **vắng mặt** nghĩa là **không yêu cầu thay đổi** trường đó; với trường object, **null** có nghĩa là **xóa member** theo phép merge. API phải làm rõ điều đó áp dụng ra sao vào mô hình nghiệp vụ. Ví dụ:

~~~json
{
  "shipping_note": null
}
~~~

Payload trên yêu cầu loại bỏ member shipping_note ở JSON đích theo Merge Patch; server có thể ánh xạ thành “xóa ghi chú” nếu hợp đồng cho phép. Nó **không có nghĩa** người gọi được gán mọi trường tùy ý thành NULL. Nếu muốn xóa địa chỉ khi chính sách cấm, server phải từ chối.

Với:

~~~json
{
  "shipping_address": {
    "city": "Đà Nẵng"
  }
}
~~~

JSON Merge Patch áp dụng đệ quy lên object, nên các member khác của shipping_address được giữ nếu chúng không bị nhắc đến. **Tuy nhiên việc merge không đồng nghĩa cứ ghép JSON vào entity là hợp lệ.** Server phải validate payload, kiểm tra quyền với trường con, áp dụng phép merge có kiểm soát, rồi kiểm tra trạng thái tài nguyên sau cập nhật.

**Lưu ý quan trọng:** JSON Merge Patch có giới hạn khi cần biểu diễn giá trị null thực sự khác với xóa member. Nếu nghiệp vụ cần phân biệt hai ý nghĩa đó, cân nhắc media type khác hoặc endpoint riêng, và nêu rõ trong hợp đồng.

### 5.2. PUT không phải giấy phép ghi toàn bộ database entity

**PUT** có ngữ nghĩa thay thế hoặc tạo trạng thái biểu diễn của tài nguyên đích theo hợp đồng. Nhưng biểu diễn tài nguyên mà client được phép gửi có thể không chứa các trường do server quản lý. Server phải phân biệt **biểu diễn ghi hợp lệ** với toàn bộ cấu trúc lưu trữ.

Ví dụ, PUT một tài nguyên hồ sơ người dùng không có nghĩa client được sửa **is_admin** hoặc **tenant_id**. Nếu endpoint hỗ trợ thay thế đầy đủ các trường client sở hữu, hợp đồng phải xác định trường nào bị đặt về mặc định khi vắng mặt, trường nào thuộc server và không thể ghi, cũng như phản hồi khi client gửi trường cấm.

### 5.3. JSON Patch phải kiểm tra từng đường dẫn thay đổi

Một API khác có thể dùng **application/json-patch+json** (RFC 6902):

~~~json
[
  {
    "op": "replace",
    "path": "/shipping_note",
    "value": "Giao trước 18 giờ"
  }
]
~~~

Với dạng này, danh sách cho phép không chỉ xét tên field cấp cao nhất: phải kiểm tra **path**, thao tác **op**, đối tượng đích và quyền đối với cả trường con. Ví dụ việc thao tác trên **/status**, **/tenant_id**, **/items/0/unit_price** hoặc chỉnh sửa cấu trúc để vô tình thay dữ liệu tính toán cần được xử lý đúng theo policy.

Các thao tác như **move** và **copy** còn có **from**, nên phải kiểm tra cả nguồn lẫn đích và những tác động phụ. Không nên chỉ kiểm tra ký tự đầu của chuỗi path; phải giải mã JSON Pointer theo quy tắc chuẩn trước khi đối chiếu đường dẫn cho phép. Một thư viện JSON Patch có thể áp dụng phép sửa đúng cú pháp nhưng **không biết quy tắc quyền của hệ thống**.

## 6. Danh sách cho phép phải được thực thi khi ánh xạ và khi ghi

Chiến lược vững chắc là **allowlist**: định nghĩa rõ trường được nhận ở endpoint và chỉ ánh xạ những trường đó vào đối tượng cập nhật. Tránh mô hình **denylist** chỉ chặn vài trường nhạy cảm hiện tại; khi entity thêm thuộc tính mới, denylist dễ bỏ sót.

Ví dụ TypeScript minh họa quá trình kiểm tra payload và tạo đối tượng thay đổi có chủ đích:

~~~typescript
type UpdateOrderInput = {
  shipping_note?: string | null;
  shipping_address?: {
    city?: string;
    postal_code?: string;
  };
};

const ROOT_KEYS = new Set(["shipping_note", "shipping_address"]);
const ADDRESS_KEYS = new Set(["city", "postal_code"]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function parseUpdateOrderInput(raw: unknown): UpdateOrderInput {
  if (!isRecord(raw) || Object.keys(raw).length === 0) {
    throw new Error("INVALID_REQUEST_BODY");
  }
  for (const key of Object.keys(raw)) {
    if (!ROOT_KEYS.has(key)) throw new Error("FIELD_NOT_WRITABLE");
  }

  const update: UpdateOrderInput = {};
  if (Object.hasOwn(raw, "shipping_note")) {
    const note = raw.shipping_note;
    if (note !== null && (typeof note !== "string" || note.length > 500)) {
      throw new Error("INVALID_SHIPPING_NOTE");
    }
    update.shipping_note = note;
  }

  if (Object.hasOwn(raw, "shipping_address")) {
    const address = raw.shipping_address;
    if (!isRecord(address)) throw new Error("INVALID_SHIPPING_ADDRESS");
    for (const key of Object.keys(address)) {
      if (!ADDRESS_KEYS.has(key)) throw new Error("FIELD_NOT_WRITABLE");
    }
    const cleanAddress: UpdateOrderInput["shipping_address"] = {};
    for (const key of ["city", "postal_code"] as const) {
      if (Object.hasOwn(address, key)) {
        const value = address[key];
        if (typeof value !== "string") throw new Error("INVALID_ADDRESS_FIELD");
        cleanAddress[key] = value;
      }
    }
    update.shipping_address = cleanAddress;
  }
  return update;
}
~~~

Đoạn mã cho thấy **trường không nằm trong allowlist gây lỗi** và chỉ những giá trị được kiểm tra mới được đưa vào cấu trúc cập nhật. Đây là minh họa thu gọn, chưa đầy đủ các ràng buộc chiều dài cho địa chỉ, quy tắc địa chỉ, normalization, quyền trường và cú pháp JSON Merge Patch tổng quát; trong hệ thống thật nên dùng một cơ chế validation/schema được kiểm thử kỹ lưỡng. **TypeScript type không bảo vệ dữ liệu runtime**: raw được parse từ request vẫn là dữ liệu không tin cậy.

Phần ánh xạ ở tầng nghiệp vụ cũng cần tường minh:

~~~typescript
// Minh họa ý tưởng, phụ thuộc repository và transaction thực tế.
async function updateOrder(raw: unknown, actor: AuthenticatedActor, orderId: string) {
  const input = parseUpdateOrderInput(raw);
  const tenantId = await requireAuthorizedTenant(actor, "orders:write");
  const order = await repository.findByTenantAndId(tenantId, orderId);
  if (!order) throw new Error("ORDER_NOT_FOUND");
  if (order.status !== "draft") throw new Error("ORDER_UPDATE_CONFLICT");
  await authorizeFields(actor, order, Object.keys(input));

  const changes: Record<string, unknown> = {};
  if (Object.hasOwn(input, "shipping_note")) {
    changes.shipping_note = input.shipping_note;
  }
  if (Object.hasOwn(input, "shipping_address")) {
    changes.shipping_address = mergeAndValidateAddress(
      order.shipping_address,
      input.shipping_address
    );
  }
  return repository.updateAuthorizedOrder({
    tenantId,
    orderId,
    expectedVersion: order.version,
    changes
  });
}
~~~

**AuthenticatedActor**, **requireAuthorizedTenant**, **authorizeFields**, **mergeAndValidateAddress** và **repository** đại diện cho các thành phần của hệ thống giả định, không phải hàm có sẵn. Phần cập nhật phải kiểm tra điều kiện **tenant, version và trạng thái** ở ranh giới ghi nhất quán phù hợp, không chỉ dựa vào object đã đọc trước đó. Khi cập nhật thành công, các trường như **updated_at**, **updated_by** và **version** nên được server ghi nhận theo quy tắc của hệ thống.

### 6.1. Cập nhật bằng SQL phải chỉ đặt những cột được phép

Ví dụ một lệnh cập nhật có điều kiện:

~~~sql
UPDATE orders
SET shipping_note = :validated_shipping_note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

Server phải kiểm tra số dòng được cập nhật, phân biệt dữ liệu không còn tồn tại với xung đột trạng thái/phiên bản theo hợp đồng. Với trường tùy chọn không có trong PATCH, không được dùng lệnh trên để đặt lại giá trị: cần xây dựng tập cột cập nhật **từ những trường đã được phép và thực sự hiện diện**. Không nối trực tiếp tên cột không đáng tin từ JSON vào SQL.

**Không bao giờ lấy tenant_id của body làm điều kiện ủy quyền.** Dùng tenant được xác định từ ngữ cảnh đã được xác thực và kiểm tra quyền. Một payload chứa **tenant_id** phải bị xử lý theo chính sách từ chối/không hỗ trợ trường đó, không được thay đổi phạm vi thao tác.

## 7. Trường lồng nhau, mảng và quan hệ là những điểm dễ bỏ sót

Một allowlist ở object gốc chưa đủ để bảo vệ nested object:

~~~json
{
  "shipping_address": {
    "city": "Đà Nẵng",
    "verified_by": "admin",
    "is_verified": true
  }
}
~~~

Nếu endpoint chỉ cho sửa city và postal_code thì **verified_by**, **is_verified** phải bị từ chối hoặc xử lý theo quy tắc rõ ràng. Không được để phương thức merge sâu tự động thêm hai trường này vào database.

Các rủi ro tương tự xuất hiện ở:

- **Đối tượng lồng nhau:** thông tin tài khoản, địa chỉ, cấu hình thanh toán hoặc điều kiện phê duyệt.
- **Mảng:** cập nhật một dòng hàng có thể vô tình cho sửa unit_price hoặc discount vốn phải do server tính.
- **Quan hệ tham chiếu:** thay customer_id hoặc product_id có thể trỏ đến đối tượng của tenant khác; cần kiểm tra quyền và sự tồn tại trong phạm vi hợp lệ.
- **Bộ dữ liệu động:** map key/value, thuộc tính tùy biến hoặc metadata do client định nghĩa phải có namespace và chính sách hạn chế, không được trộn với trường hệ thống.
- **Bulk update:** mỗi đối tượng và mỗi phần tử trong lô đều phải qua authorization/validation; không chỉ xác thực item đầu tiên.

### 7.1. Kiểm tra trước và sau khi cập nhật

Ví dụ một đơn hàng có thể hợp lệ khi nhận riêng từng trường **quantity** và **unit_price**, nhưng tổng tiền sau khi cập nhật lại không khớp. Nếu client chỉ được đổi quantity, server cần tính lại tổng tiền theo nguồn giá có thẩm quyền và kiểm tra bất biến.

Tương tự, một địa chỉ có thể qua validation từng trường nhưng vẫn không đủ điều kiện giao hàng theo vùng hỗ trợ. Vì vậy, luồng cập nhật nên:

1. Xác thực và phân quyền request.
2. Parse và giới hạn field/path được phép.
3. Kiểm tra kiểu và quy tắc của giá trị đầu vào.
4. Áp dụng thay đổi có chủ đích lên trạng thái hiện hành.
5. Kiểm tra bất biến và điều kiện quyền/nghiệp vụ theo **trạng thái kết quả**.
6. Ghi nguyên tử, kiểm tra xung đột và chỉ sau đó phát sự kiện đúng theo kiến trúc.

Không nên lưu một phần rồi mới nhận ra trường khác không hợp lệ, khiến request lỗi nhưng database đã bị thay đổi một phần ngoài hợp đồng. Với thao tác đa tài nguyên, cần công bố rõ ranh giới atomicity và hành vi thành công một phần nếu có.

### 7.2. Trùng tên khóa, khác kiểu chữ và biến đổi tên trường

Một số hệ thống biến đổi tên trường từ snake_case sang camelCase, chuẩn hóa Unicode, bỏ trường unknown hoặc cho phép alias. Nếu các lớp xử lý không thống nhất, một field có thể vượt qua validator dưới một tên nhưng được ORM ánh xạ thành thuộc tính khác sau đó.

Không nên giả định:

- Validator và serializer hiểu tên field giống hệt nhau.
- JSON có khóa trùng lặp sẽ luôn bị từ chối: các parser có thể xử lý khác nhau.
- Cơ chế alias/normalization không thể khiến hai tên ánh xạ tới cùng một thuộc tính.
- Một object map an toàn cho phép gán trực tiếp mọi khóa do người dùng gửi.

Giải pháp là **có một điểm chuẩn hóa/parse đáng tin cậy**, kiểm tra schema sau chuẩn hóa, có quy tắc rõ cho khóa trùng và kiểm soát ánh xạ tới persistence. Với JavaScript, không nên dùng giá trị khóa chưa kiểm tra để thao tác tùy ý trên đối tượng nội bộ; đây còn là nguyên nhân của các lỗ hổng như prototype pollution trong một số kiểu xử lý object.

## 8. Phải từ chối hay bỏ qua trường không được phép?

Có hai lựa chọn thiết kế thường được thảo luận:

| Cách xử lý | Lợi ích | Rủi ro và lưu ý |
| --- | --- | --- |
| **Từ chối toàn bộ request khi có trường ngoài hợp đồng** | Bộc lộ lỗi client sớm; bảo vệ khỏi ghi ngoài ý muốn, dễ kiểm thử | Client cũ gửi trường dư có thể bị lỗi khi thay đổi hợp đồng không tương thích |
| **Bỏ qua trường không được hỗ trợ** | Có thể chịu được payload dư trong một số hợp đồng tương thích tiến hóa | Client có thể tưởng trường đã được cập nhật; che giấu lỗi serialization và làm khó chẩn đoán |

Với endpoint **ghi dữ liệu nhạy cảm hoặc có hiệu ứng nghiệp vụ**, **từ chối trường không được phép** thường là lựa chọn dễ kiểm soát. Nếu chọn bỏ qua, cần phân biệt:

- **Trường không nhận diện được (unknown)** do client tương lai gửi.
- **Trường đã biết nhưng caller không được quyền ghi (forbidden)**.
- **Trường server-owned/read-only**.

Không nên âm thầm chấp nhận một trường đã biết là bị cấm rồi trả thành công như thể đã thực hiện thay đổi. Bất kể chính sách trả lỗi, **không ghi trường bị cấm vào persistence**. Trong một số API, để tránh làm lộ chi tiết phân quyền, response có thể dùng lỗi chung; logic kiểm soát thực tế vẫn phải chính xác.

### 8.1. Trả lỗi có cấu trúc

Khi client gửi trường server-owned trong PATCH, một quy ước API có thể trả:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/field-not-writable",
  "title": "Request contains non-writable fields",
  "status": 422,
  "code": "FIELD_NOT_WRITABLE",
  "invalid_params": [
    {
      "name": "payment_status",
      "reason": "Trường không được phép cập nhật qua endpoint này."
    }
  ]
}
~~~

**422** là một lựa chọn hợp đồng khi body hợp lệ về cú pháp nhưng vi phạm quy tắc dữ liệu đầu vào; API khác có thể dùng **400 Bad Request** cho trường không hỗ trợ. **403 Forbidden** có thể phù hợp khi nguyên nhân là caller thiếu quyền thực hiện hành động. **409 Conflict** phù hợp khi trạng thái hiện tại cấm cập nhật, còn **412 Precondition Failed** dành cho điều kiện HTTP như If-Match không khớp ETag tài nguyên đích.

Không có một mã HTTP duy nhất phù hợp cho mọi lỗi trường dữ liệu; quan trọng là **phân biệt nguyên nhân và công bố nhất quán**. Ví dụ body trên dùng **Problem Details** theo RFC 9457; **code** và **invalid_params** là các phần mở rộng do API tự định nghĩa. Không nên trả về giá trị hiện tại của trường nhạy cảm hoặc thông tin tenant khác chỉ để giải thích lỗi.

### 8.2. Lỗi không được tạo tác dụng phụ

Nếu request chứa **shipping_note** hợp lệ và **payment_status** bị cấm, API nên coi đây là một **yêu cầu bị từ chối toàn bộ** theo chính sách ví dụ. Không được lưu ghi chú rồi trả lỗi cho phần payment_status mà không có cơ chế thành công một phần được công bố.

Client cần biết request không tạo thay đổi nào, hay chỉ một phần được ghi. Với phần lớn PATCH đơn tài nguyên, người dùng kỳ vọng update nguyên tử. Server cần test cả database state, sự kiện và audit sau lỗi.

## 9. Quyền ở cấp trường thay đổi theo trạng thái và theo vai trò

Một danh sách field hợp lệ về cấu trúc vẫn chưa đủ khi quyền khác nhau theo actor và trạng thái:

| Tình huống | Field | Quyết định |
| --- | --- | --- |
| Chủ đơn hàng sửa khi **draft** | shipping_note | Có thể cho phép |
| Chủ đơn hàng sửa khi **shipping** | shipping_note | Có thể từ chối 409 hoặc yêu cầu quy trình đặc biệt |
| Người không có membership tenant | shipping_note | Từ chối theo chính sách authorization |
| Service thanh toán đã được xác thực | payment_status | Chỉ cập nhật bằng luồng/webhook đã được xác minh và có bất biến riêng |
| Người mua tự gửi payment_status | payment_status | Không cho phép qua PATCH của đơn hàng |
| Nhân viên có quyền phê duyệt | approved_by | Server tự ghi từ danh tính phê duyệt, không tin giá trị do client tự khai báo |

**Không nhầm phân quyền trường với khả năng nhìn thấy trường.** Một người có thể đọc **payment_status** để theo dõi đơn hàng, nhưng không có quyền sửa. Một người khác có thể gửi dữ liệu nhạy cảm để xác minh nhưng không có quyền đọc lại giá trị gốc. Chính sách đầu vào và đầu ra phải được đánh giá riêng.

### 9.1. Không nâng quyền bằng cách thay tenant hoặc chủ sở hữu

Với hệ thống đa tenant, **tenant_id**, **organization_id**, **owner_id** cần được xác định hoặc kiểm tra bằng ngữ cảnh đáng tin. Nếu client gửi một tenant ID bất kỳ khi tạo tài nguyên, server không được tin đó là quyền sở hữu hợp lệ.

~~~sql
-- Minh họa truy vấn đọc tài nguyên trong phạm vi đã ủy quyền.
SELECT id, tenant_id, owner_id, status, version
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
~~~

Với cập nhật, điều kiện tenant nên tiếp tục nằm trong thao tác ghi, kết hợp version/state theo nhu cầu đồng thời. Trường owner_id hoặc tenant_id không được sao chép từ update body; nếu nghiệp vụ có chức năng chuyển chủ sở hữu, nên thiết kế **hành động riêng có phân quyền, kiểm tra và audit rõ ràng**.

### 9.2. Tránh thay trạng thái bằng field không được phép

Trường **status** thường biểu diễn một state machine. Việc đặt trực tiếp **status: "delivered"** có thể bỏ qua kiểm tra giao hàng, phát sự kiện hoặc ghi lịch sử. Thay vào đó, API có thể công bố thao tác:

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Content-Type: application/json

{"expected_version": 7}
~~~

Đây là hành động nghiệp vụ minh họa; **expected_version** là tiền điều kiện của tầng ứng dụng nếu hợp đồng định nghĩa nó. Server phải kiểm tra quyền, trạng thái nguồn, guard và version, rồi mới chuyển trạng thái. **Không nên dùng If-Match với ETag lấy từ URI đơn hàng để giả định áp dụng trực tiếp cho URI /confirm khác**; HTTP precondition gắn với tài nguyên đích của request. Nếu dùng PATCH trên chính URI đơn hàng, có thể dùng If-Match theo ngữ nghĩa HTTP thông thường.

## 10. Giữ tương thích khi hợp đồng API thay đổi

Giả sử version mới của database bổ sung trường **fraud_review_status**. Nếu API tự động nhận mọi field entity, trường mới có thể trở thành **thuộc tính client có thể ghi** mà không ai chủ động duyệt quyền. Allowlist/request DTO tách biệt ngăn sự mở rộng vô tình này.

Ngược lại, nếu server thêm một trường mới được phép sửa, client cũ có thể bỏ qua nó; việc thêm trường tùy chọn thường dễ tiến hóa hơn. Nhưng cũng cần xét:

- Client cũ có đang gửi **nguyên object response** ngược lại qua PUT/PATCH thay vì tạo payload riêng không?
- Parser có từ chối unknown fields hay bỏ qua; hành vi này có được công bố từ đầu không?
- Có giới hạn **additionalProperties** và schema con đúng các mức nested không?
- Có field alias hoặc tên trùng gây thay đổi cách ánh xạ sau khi nâng cấp thư viện không?
- Thay đổi quyền của một field có làm hỏng workflow của client hiện tại, và có lộ trình di chuyển không?

**Một thay đổi schema response không nên tự động mở rộng schema ghi.** Hãy duy trì các loại request/response độc lập và kiểm thử tương thích theo từng thao tác.

### 10.1. Các lớp bảo vệ cần phối hợp

~~~mermaid
flowchart TD
    A[HTTP request không đáng tin] --> B[Xác thực token và ngữ cảnh tenant]
    B --> C[Parse nghiêm ngặt và giới hạn kích thước]
    C --> D[Validate request schema và allowlist]
    D --> E[Kiểm tra quyền field và trạng thái tài nguyên]
    E --> F[Ánh xạ đúng các field đã được phép]
    F --> G[Kiểm tra bất biến sau cập nhật]
    G --> H[Ghi có điều kiện theo tenant và version]
    H --> I[Response và sự kiện đúng hợp đồng]
~~~

Mỗi lớp có trách nhiệm riêng. **API gateway** có thể giới hạn body size và xác thực request ban đầu, nhưng không thể thay server nghiệp vụ kiểm tra quyền sửa tổng tiền. **ORM** có thể chống SQL injection khi dùng parameterized queries, nhưng không tự ngăn mass assignment. **Schema** giúp từ chối field lạ nhưng không tự biết ai được phép đổi trạng thái đơn hàng.

## 11. Kiểm thử các tình huống thường bị bỏ sót

Bộ test cần chứng minh **giá trị bị cấm không bị ghi** chứ không chỉ kiểm tra mã HTTP:

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| PATCH chỉ có shipping_note hợp lệ | Ghi đúng trường được phép; không thay trường khác |
| PATCH chứa tenant_id | Từ chối theo hợp đồng; tenant owner không đổi |
| PATCH chứa owner_id | Không chuyển chủ sở hữu; không phát sự kiện sai |
| PATCH chứa payment_status hoặc total_amount | Không cập nhật trường server-owned/computed |
| PATCH chứa status không thuộc flow | Không vượt state machine; áp dụng hành động riêng |
| PATCH có shipping_address.is_verified | Từ chối trường con ngoài allowlist |
| PATCH với object nested rỗng hoặc null | Xử lý đúng Merge Patch và schema được công bố |
| JSON Patch với path cấm | Không được thực thi op cấm dù JSON Patch hợp lệ |
| PUT chứa thuộc tính chỉ đọc | Không cho ghi trường server-owned theo policy |
| User không có quyền sửa nhưng field hợp lệ | Từ chối authorization; dữ liệu không đổi |
| Caller từ tenant khác gửi cùng order ID | Không cập nhật chéo tenant |
| Hai request cạnh tranh cùng ETag | Không ghi đè thay đổi mới; phản hồi 412 phù hợp |
| Payload có khóa lặp/alias bất thường | Parser áp dụng quy tắc xác định; không vượt allowlist |
| Request bulk có một phần tử chứa trường cấm | Hành vi nguyên tử hoặc thành công một phần đúng hợp đồng |
| Server thêm field mới vào entity | Field mới không tự trở thành input được phép |
| Request bị từ chối | Database, event/outbox và các tác dụng phụ giữ trạng thái theo cam kết |

Kiểm thử nên bao phủ nhiều role, trạng thái, tenant và media type. Ví dụ kiểm tra một field ở luồng **PATCH** không đủ nếu **PUT**, **POST /batch**, admin endpoint hoặc job đồng bộ có thể cập nhật cùng tài nguyên bằng cách khác.

### 11.1. Quan sát và cảnh báo

Nên ghi nhận loại lỗi như **FIELD_NOT_WRITABLE**, HTTP status, operation, request ID và client identity đáng tin theo chính sách. Không log toàn bộ payload nhạy cảm hoặc bearer token chỉ để điều tra lỗi.

Một tần suất cao các request chứa trường bị cấm có thể là dấu hiệu client cấu hình sai hoặc hành vi bất thường, nhưng không được mặc định mọi trường hợp đều là tấn công. Dùng telemetry có giới hạn, rate limit và quy trình điều tra phù hợp; không tạo metric label từ chuỗi khóa dữ liệu tùy ý khiến cardinality tăng không kiểm soát.

## 12. Quy trình thiết kế một endpoint cập nhật an toàn

Khi chuẩn bị endpoint cập nhật một tài nguyên, có thể thực hiện tuần tự:

1. **Liệt kê trường của tài nguyên** và phân loại client-editable, server-owned, computed, lifecycle-controlled và privileged.
2. **Xác định hành động**: create, update một phần, replace, approve hoặc chuyển trạng thái; không dùng chung một DTO cho mọi thao tác.
3. **Viết request schema và allowlist** bao gồm trường nested, array và đường dẫn JSON Patch nếu hỗ trợ.
4. **Định nghĩa quyền từng trường** theo actor, tenant, tài nguyên và trạng thái; tránh chỉ dựa vào scope chung.
5. **Xác định ngữ nghĩa vắng mặt/null** theo media type; làm rõ nguyên tử và điều kiện đồng thời.
6. **Ánh xạ tường minh** từ input đã kiểm tra tới các cột/thuộc tính được phép và từ chối trường dư theo hợp đồng.
7. **Kiểm tra bất biến sau cập nhật**, ranh giới tenant và version trong quá trình ghi.
8. **Công bố lỗi và cách phục hồi** cho field unknown, field forbidden, validation, conflict và precondition.
9. **Viết kiểm thử tiêu cực** cho trường cấm cấp cao nhất, trường nested, quan hệ, bulk và đường cập nhật khác.
10. **Theo dõi vận hành và tiến hóa**: không tự mở quyền ghi khi entity hoặc response được mở rộng.

### Tình huống vận dụng

API cho phép đối tác tích hợp sửa **shipping_note** và **shipping_address.city** của đơn hàng khi còn **draft**. Đơn hàng có thêm các trường **tenant_id**, **owner_id**, **payment_status**, **total_amount** và **risk_score**; một worker nội bộ cập nhật trạng thái thanh toán khi nhận sự kiện đã được xác minh.

Một request của đối tác chứa:

~~~json
{
  "shipping_note": "Gọi trước khi giao",
  "shipping_address": {
    "city": "Huế",
    "verified_by": "ops"
  },
  "payment_status": "paid",
  "total_amount": 0
}
~~~

Hãy trả lời: trường nào được phép, trường nào phải từ chối? Nếu request bị từ chối, các trường hợp lệ có được lưu trước không? Thiết kế schema request và quyết định quyền theo trạng thái ra sao? Vì sao không thể chỉ đặt **readOnly** ở OpenAPI hoặc ẩn ô nhập trong giao diện? Nếu đối tác có quyền **orders:write**, quyền đó có cho phép cập nhật **payment_status** không?

**Gợi ý:** Chỉ **shipping_note** và **shipping_address.city** thuộc tập trường hỗ trợ; **verified_by**, **payment_status**, **total_amount** không thuộc quyền cập nhật này. Nên từ chối request đầy đủ theo chính sách ví dụ và không ghi phần hợp lệ trước khi trả lỗi. Server kiểm tra actor, tenant, quyền sửa và trạng thái draft, sau đó validate schema nghiêm ngặt, tạo changeset theo allowlist, ghi có điều kiện và không để client quyết định các giá trị thanh toán.

**Điểm cần ghi nhớ:** **Dữ liệu đầu vào hợp lệ về cú pháp không đồng nghĩa hợp lệ để cập nhật.** Ngăn mass assignment đòi hỏi schema theo thao tác, allowlist cụ thể, phân quyền từng trường, kiểm tra trạng thái/tài nguyên và ánh xạ tường minh tại server. Trường mới trong database hay response **không được tự động trở thành quyền ghi mới của client**.
