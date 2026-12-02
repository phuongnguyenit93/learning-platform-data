# Ngăn truy cập tài nguyên của người khác khi biết định danh

## 1. Biết mã tài nguyên không đồng nghĩa có quyền truy cập

Một hệ thống giao vận cho phép đối tác theo dõi kiện hàng:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Đối tác A được phép xem kiện `SHP-9027`. Đối tác B vô tình biết mã kiện qua một email được chuyển tiếp, liên kết cũ hoặc log của hệ thống tích hợp. Nếu B thay mã trong URL rồi đọc được dữ liệu kiện của A, hệ thống có lỗi **phân quyền ở mức đối tượng** (*Broken Object Level Authorization – BOLA*), thường còn được gọi trong nhiều trường hợp là **IDOR** (*Insecure Direct Object Reference*).

Vấn đề **không nằm ở việc mã `SHP-9027` dễ đoán hay khó đoán**. Ngay cả khi ID là UUID dài, nó có thể xuất hiện trong URL, thông báo, log, sự kiện, nội dung chia sẻ hoặc bị lộ ngoài ý muốn. **Mọi request truy cập một đối tượng đều phải được phân quyền dựa trên danh tính người gọi, hành động được yêu cầu, đối tượng cụ thể và ngữ cảnh.**

Trong chương **Phân quyền, cô lập dữ liệu và quyền riêng tư**, đây là một quy tắc nền tảng của thiết kế API như hợp đồng giữa các hệ thống: phía cung cấp không chỉ công bố phương thức, URI và schema mà còn phải xác định **ai được phép đọc/sửa/xóa tài nguyên nào**, kể cả khi phía gọi đã có token hợp lệ và biết đúng định danh.

> **Nguyên tắc cốt lõi:** *ID giúp tìm đúng đối tượng; quyết định phân quyền xác định người gọi có được thao tác lên đối tượng đó hay không.* Hai bước này không thay thế nhau.

### 1.1. Bốn câu hỏi phải tách biệt

| Câu hỏi | Ví dụ | Nếu chỉ kiểm tra câu hỏi này |
| --- | --- | --- |
| **Bên gọi là ai?** | Token hợp lệ của `partner-B` | Chỉ biết danh tính; chưa biết quyền trên kiện A |
| **Họ có quyền thực hiện loại hành động này?** | Có scope `shipments:read` | Scope chung chưa xác định kiện cụ thể có thuộc quyền |
| **Đối tượng nào được yêu cầu?** | `shipmentId = SHP-9027` | ID đúng cú pháp và tồn tại không chứng minh quyền |
| **Quan hệ/ngữ cảnh có cho phép không?** | Kiện thuộc tenant A, carrier được phân công | Đây là nơi cần quyết định object-level authorization |

Xác thực (*authentication*) trả lời **ai**; phân quyền (*authorization*) trả lời **được làm gì với cái gì**. Phân quyền có thể dựa vào role, scope, quan hệ, trạng thái tài nguyên, tenant, thời gian và chính sách nghiệp vụ. HTTPS bảo vệ kênh truyền, **không tự quyết định quyền đối tượng**.

## 2. Ví dụ dữ liệu và chính sách phân quyền xuyên suốt bài

Giả sử Logistics API cung cấp tài nguyên:

```text
GET    /v1/shipments/{shipmentId}
GET    /v1/shipments
PATCH  /v1/shipments/{shipmentId}
DELETE /v1/shipments/{shipmentId}
GET    /v1/shipments/{shipmentId}/documents/{documentId}
POST   /v1/orders/{orderId}/shipments
```

Trong ví dụ, hệ thống có hai **tenant** (khách hàng tổ chức), các tài khoản và các carrier (đơn vị vận chuyển). Đây là dữ liệu giả định:

| Tài nguyên | Tenant sở hữu | Carrier đang được giao | Trạng thái |
| --- | --- | --- | --- |
| `SHP-9027` | `TENANT-A` | `CAR-17` | `IN_TRANSIT` |
| `SHP-9028` | `TENANT-A` | `CAR-18` | `PENDING` |
| `SHP-8120` | `TENANT-B` | `CAR-91` | `DELIVERED` |
| `DOC-77` | Tài liệu của `SHP-9027` | Theo quyền tài liệu | Nhãn giao hàng |

Các principal minh họa:

| Principal | Danh tính đã được xác minh | Vai trò/quyền dự kiến |
| --- | --- | --- |
| `user-a` | Người dùng tenant A | Xem các kiện của A được chính sách cho phép |
| `carrier-17-app` | Ứng dụng carrier 17 | Chỉ xem/cập nhật những kiện được giao cho `CAR-17` theo quyền cụ thể |
| `user-b` | Người dùng tenant B | Không đọc/sửa kiện A |
| `support-agent` | Nhân viên hỗ trợ nội bộ | Chỉ thao tác theo nghiệp vụ hỗ trợ đã ủy quyền và có audit |

Một quy tắc ví dụ:

- Người dùng tenant A có thể đọc những kiện thuộc tenant A **nếu vai trò và chính sách nội bộ cho phép**; không mặc nhiên mọi nhân viên A đều xem mọi kiện.
- Carrier chỉ đọc các kiện **đang được phân công** và chỉ sửa các trường/trạng thái được cấp quyền; không nhận quyền xóa vì có quyền đọc.
- Người dùng tenant B không được biết thông tin của kiện tenant A.
- Quyền của nhân viên hỗ trợ cần điều kiện cụ thể, phạm vi thao tác, thời hạn và ghi nhận lý do; không được có đường tắt “nội bộ thì bỏ kiểm tra”.

Chính sách cụ thể do sản phẩm định nghĩa. **Quan hệ tenant, carrier và quyền từng tài nguyên không phải cú pháp HTTP chuẩn**, nhưng khi đã công bố thành API contract thì phải được bảo vệ nhất quán.

## 3. BOLA/IDOR xảy ra ở đâu trong vòng đời request?

### 3.1. Anti-pattern: tìm theo ID rồi tin token hợp lệ là đủ

Mã giả **có lỗi**:

```text
function getShipment(request):
    principal = authenticate(request.accessToken)
    if principal is null:
        return 401

    shipment = database.findShipmentById(request.path.shipmentId)
    if shipment is null:
        return 404

    return 200 with shipment
```

Trong code trên, token của `user-b` cũng có thể đọc `SHP-9027` vì **không có bước xác minh quyền trên chính kiện đang được đọc**. Đây là vấn đề ngay cả khi:

- `shipmentId` là UUID không thể đoán dễ dàng.
- Client gọi qua HTTPS.
- API gateway đã xác minh chữ ký JWT.
- Token có scope tổng quát `shipments:read`.
- Bên gọi chỉ có quyền `read` chứ không có quyền `write`.

Một scope nói “client có thể dùng chức năng đọc shipment” **không có nghĩa** “client được đọc mọi shipment”.

### 3.2. Quy trình đúng về mặt khái niệm

```mermaid
flowchart TD
    A["Request: GET /shipments/{id}"] --> B{"Xác thực người gọi?"}
    B -->|Không| E1["401 hoặc kết quả xác thực phù hợp"]
    B -->|Có| C["Principal đáng tin: id, tenant, role/scope"]
    C --> D["Tra cứu đối tượng trong phạm vi được phép"]
    D --> E{"Chính sách cho phép read trên đối tượng?"}
    E -->|Không| E2["403 hoặc 404 theo chính sách che giấu"]
    E -->|Có| F["Chọn những trường được phép công bố"]
    F --> G["200 + biểu diễn và metadata phù hợp"]
```

Điểm quan trọng là **policy được thực thi phía server**, không dựa vào nút giao diện đã ẩn hoặc route guard ở frontend. Thực tế, tra cứu và kiểm tra quyền có thể được kết hợp trong truy vấn giới hạn theo principal để tránh nạp dữ liệu không được phép hoặc mắc lỗi quên kiểm tra.

### 3.3. Một quyết định phân quyền có nhiều chiều

Có thể diễn đạt logic:

\[
\mathrm{Allow}(p,a,r,c)
= \mathrm{Authenticated}(p)
\land \mathrm{PermittedAction}(p,a)
\land \mathrm{AllowedRelationship}(p,r,c)
\land \mathrm{ApplicablePolicy}(r,c)
\]

Trong đó `p` là principal đã xác thực, `a` là hành động như read/update/delete, `r` là tài nguyên cụ thể, `c` là ngữ cảnh như tenant, trạng thái, carrier hoặc nhiệm vụ hỗ trợ. Công thức là **mô hình tư duy**, không phải một thuật toán phải dùng nguyên văn.

**Default deny:** khi không đủ thông tin để chứng minh quyền được cấp, không nên mặc định cho qua. Một lỗi truy vấn policy, dữ liệu quan hệ thiếu hoặc cơ chế phân quyền tạm không khả dụng không được bị chuyển thành “allow”.

## 4. Định danh không phải bí mật hay vé vào cửa

### 4.1. Không dùng độ khó đoán của ID thay cho authorization

So sánh:

```text
/v1/shipments/9027
/v1/shipments/SHP-9027
/v1/shipments/8f2dd4bd-c707-4028-a5f2-120cc778b173
```

ID dài/ngẫu nhiên có thể giảm khả năng một người tự đoán ID tiếp theo, nhưng **không chứng minh quyền** khi ID đã bị chia sẻ. Cả ba URI đều phải được kiểm tra cùng chính sách khi đại diện cho tài nguyên được bảo vệ.

Đối với ID opaque, client **không nên phân tích tiền tố hoặc chuỗi con để suy tenant, shard hoặc quyền**. Nếu API cần cung cấp trạng thái hoặc loại tài nguyên, hãy công bố trường dữ liệu có ngữ nghĩa riêng theo phạm vi quyền thích hợp.

### 4.2. Biết ID có thể là hành vi bình thường

ID xuất hiện trong response, link, webhook, thông báo đơn hàng, log có kiểm soát hoặc bản xuất dữ liệu. Một đối tác có thể có ID cũ sau khi hợp đồng vận chuyển kết thúc. **Hệ thống vẫn phải từ chối truy cập nếu quyền hiện tại không còn**, không xem việc “được biết ID từ trước” là giấy phép vĩnh viễn.

Đây cũng là lý do không nên coi “giấu ID trong giao diện” hoặc “chỉ trả ID khó đoán” là giải pháp cho BOLA/IDOR.

### 4.3. Signed URL và capability URL là trường hợp riêng

Một URL tải tài liệu có **chữ ký hoặc token năng lực** có thể được thiết kế sao cho **quyền truy cập nằm trong chính URL**. Khi đó, **URL đầy đủ trở thành một bearer credential có thời hạn**, khác với URI định danh thông thường.

Ví dụ:

```text
GET https://files.example.test/download/OBJ-77?signature=<opaque-signed-value>&expires=...
```

Nếu dịch vụ chủ ý dùng signed URL, cần giới hạn phạm vi đối tượng, quyền hành động, thời hạn hiệu lực, bảo vệ chữ ký và kế hoạch thu hồi nếu cần. Không log/chia sẻ URL như đường dẫn công khai vô hại. **Không suy ra rằng mọi `/documents/{id}` đều là signed URL**, và không dùng signed URL dài hạn để né toàn bộ quản trị quyền của API nghiệp vụ.

## 5. Cô lập tenant: lọc phạm vi tin cậy ở mỗi lần truy cập

### 5.1. Sai lầm: tin `tenantId` do client tự truyền

Ví dụ có rủi ro:

```http
GET /v1/shipments/SHP-9027?tenantId=TENANT-A HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <token-cua-user-b>
```

Nếu backend lấy `tenantId` trong query làm bằng chứng quyền, `user-b` có thể chọn một tenant khác. **Query, path và body do caller kiểm soát không phải nguồn tin cậy để xác nhận tenant được phép truy cập.**

Chính sách phù hợp:

1. Xác thực token/phiên hoặc workload identity và trích xuất principal đáng tin.
2. Xác minh tenant đang hoạt động và quan hệ membership/ủy quyền của principal theo server-side policy.
3. Nếu API cho phép chọn `tenantId` trong request, kiểm tra **tenant được chọn thuộc tập tenant mà principal được phép hành động**.
4. Thực thi lọc theo tenant **và các quan hệ đối tượng** ở mọi lần truy vấn.
5. Không lộ đối tượng thuộc tenant khác trong body, count, link, search result hoặc metadata.

### 5.2. Scoping ở tầng truy vấn

Một truy vấn **thiếu điều kiện quyền** có rủi ro:

```sql
-- Chỉ lọc bằng ID, không có điều kiện tenant/quyền.
SELECT id, tenant_id, status, recipient_name
FROM shipments
WHERE id = :shipment_id;
```

Ở API mà mọi shipment đều thuộc tenant và caller chỉ được xem phạm vi tenant hiện tại, có thể **bổ sung điều kiện tin cậy**:

```sql
-- Mã minh họa, không phải chính sách chung cho mọi role.
SELECT id, tenant_id, status, recipient_name
FROM shipments
WHERE id = :shipment_id
  AND tenant_id = :authorized_tenant_id;
```

Trong đó `authorized_tenant_id` **phải đến từ identity/policy đã xác minh**, không lấy trực tiếp từ tham số người dùng rồi gắn vào biến này.

Nhưng ngay cả truy vấn trên **chưa đủ** nếu trong cùng tenant có phân quyền theo người dùng hoặc nhóm. Ví dụ một carrier chỉ được xem các kiện đã được giao cho mình:

```sql
-- Điều kiện ví dụ: carrier đã xác minh và được cấp quyền đọc.
SELECT s.id, s.tenant_id, s.status, s.recipient_name
FROM shipments AS s
WHERE s.id = :shipment_id
  AND s.tenant_id = :authorized_tenant_id
  AND EXISTS (
    SELECT 1
    FROM shipment_assignments AS a
    WHERE a.shipment_id = s.id
      AND a.carrier_id = :verified_carrier_id
      AND a.active = TRUE
  );
```

**Không lấy `carrier_id` từ request rồi coi như danh tính đã xác minh.** Nếu principal là carrier, policy có thể ánh xạ nó đến `verified_carrier_id`. Nếu principal là người dùng tenant, cần nhánh quyền/membership riêng; không áp đặt cùng một SQL cho mọi vai trò.

### 5.3. Scoping tại API và tầng dữ liệu

Một số cách triển khai có thể bổ trợ nhau:

| Lớp | Kiểm soát | Giới hạn |
| --- | --- | --- |
| API/controller | Bắt buộc identity và action policy | Có thể bị bỏ qua nếu route mới không dùng middleware |
| Service/domain | Kiểm tra quan hệ principal–resource, trạng thái | Phải thống nhất trên nhiều đường dẫn/operation |
| Repository/ORM | Mặc định scope query theo tenant và quyền | Dễ bị bypass nếu có raw query hoặc admin path |
| Database Row-Level Security (nếu có) | Hạn chế các hàng có thể truy cập theo context DB | Cần cấu hình trusted context, role và kiểm thử đường truy cập |
| API gateway | Xác thực và policy ở mức route/client | Thường không có đủ trạng thái/quan hệ để quyết định quyền từng đối tượng |

**Defense in depth** giúp giảm một lỗi đơn lẻ thành rò rỉ hàng loạt, nhưng **không thay thế định nghĩa policy rõ ràng**. Nếu API và DB áp dụng hai chính sách mâu thuẫn hoặc bỏ qua ngữ cảnh tenant ở một chỗ, vẫn có thể có lỗi.

## 6. Không chỉ GET: quyền phải được kiểm tra theo hành động

Một principal được đọc kiện **không mặc nhiên** có quyền sửa, hủy, gán carrier, tải tài liệu hoặc thay chủ sở hữu. Phân quyền theo đối tượng phải bao trùm **mọi phương thức và hành động** mà API hỗ trợ.

| Yêu cầu | Quyết định phải xét |
| --- | --- |
| `GET /shipments/SHP-9027` | Caller có quyền đọc dữ liệu kiện này không? |
| `HEAD /shipments/SHP-9027` | Có được nhận metadata/tín hiệu tồn tại của kiện không? |
| `PATCH /shipments/SHP-9027` | Có quyền cập nhật kiện, trường và trạng thái được yêu cầu không? |
| `DELETE /shipments/SHP-9027` | Có quyền xóa/hủy theo nghiệp vụ tại thời điểm này không? |
| `GET /shipments/SHP-9027/documents/DOC-77` | Có quyền đọc **cả tài liệu và quan hệ tài liệu–kiện** không? |
| `POST /orders/ORD-5831/shipments` | Có quyền tạo kiện cho **đơn đó**, thuộc tenant/đối tác đó không? |
| `POST /shipments/SHP-9027:assign` | Có quyền phân công carrier và chọn carrier đích không? |
| `GET /shipments?status=IN_TRANSIT` | Mọi phần tử trong collection đều thuộc phạm vi có thể đọc không? |

### 6.1. Đọc được không có nghĩa sửa được

`carrier-17-app` có thể được phép xem `recipientName` và trạng thái của kiện `SHP-9027` để giao hàng, nhưng chỉ được cập nhật các trạng thái `PICKED_UP` hoặc `DELIVERED` theo chu trình nghiệp vụ. Nó không được thay `tenantId`, `declaredValue` hay người nhận bằng một `PATCH` tùy ý.

**Object-level authorization** quyết định quyền trên đối tượng. **Property-level authorization** quyết định caller được đọc/sửa những trường nào trong đối tượng đó. Cả hai cần thiết: cho phép đọc kiện nhưng lộ thông tin thanh toán không cần thiết vẫn là vi phạm quyền riêng tư.

### 6.2. Quyền trong body và quan hệ tham chiếu

Ví dụ:

```http
POST /v1/orders/ORD-5831/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "carrierId": "CAR-17",
  "pickupAddressId": "ADDR-81",
  "packages": [{"weightGrams": 800}]
}
```

Server phải kiểm tra caller có quyền tạo giao cho **`ORD-5831`**, có quyền sử dụng carrier `CAR-17` và địa chỉ `ADDR-81`, đồng thời các quan hệ hợp lệ. Chỉ kiểm tra `orderId` trong path mà bỏ qua những ID trong body là chưa đủ.

Một lỗi phổ biến là **mass assignment/over-posting**: server bind mọi field từ JSON trực tiếp vào đối tượng dữ liệu, khiến client có thể tự gửi `ownerId`, `tenantId` hoặc `isAdmin` để thay đổi quyền/sở hữu. Cần dùng **allowlist trường được phép ghi**, kiểm tra quyền cấp trường và không cho client quyết định các thuộc tính sở hữu do server quản lý.

### 6.3. Một endpoint hành động có thể nhắm tới hai đối tượng

Ví dụ `POST /shipments/{id}:transfer` với `targetCarrierId` trong body không chỉ liên quan đến kiện nguồn. Policy cần xét người ra lệnh, kiện hiện tại, carrier đang giữ và carrier sẽ nhận. Nếu chỉ xác minh “caller có quyền sửa kiện” mà không kiểm tra **đích chuyển**, có thể cho chuyển dữ liệu sang tổ chức không được phép.

## 7. Nested URI không thay thế kiểm tra quan hệ cha–con

Một endpoint lồng:

```http
GET /v1/orders/ORD-5831/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
```

đưa ra **hai định danh**. Server cần bảo đảm:

1. Caller có quyền xem đơn `ORD-5831` theo chính sách áp dụng cho endpoint.
2. `SHP-9027` thực sự thuộc hoặc liên kết với đúng đơn `ORD-5831`.
3. Caller có quyền đọc **kiện cụ thể** và những trường được trả.

Một implementation sai có thể chỉ lấy `shipmentId`:

```text
shipment = findById(shipmentId) // bỏ qua orderId trong URL
return shipment
```

Khi ấy, một người dùng có thể thay `shipmentId` trong URL cha mà mình được phép đọc để yêu cầu một kiện không thuộc đơn đó. **Đường dẫn nhìn có vẻ đã scope theo cha, nhưng backend chưa thực thi quan hệ.**

Một truy vấn theo policy minh họa:

```sql
SELECT s.id, s.order_id, s.status
FROM shipments AS s
JOIN orders AS o ON o.id = s.order_id
WHERE s.id = :shipment_id
  AND o.id = :order_id
  AND o.tenant_id = :authorized_tenant_id
  -- Cần thêm policy người dùng/carrier/đối tượng tương ứng.
;
```

Đây là ý tưởng kiểm tra **quan hệ và tenant**, không phải một lời hứa truy vấn này đủ cho mọi API. Với quan hệ nhiều–nhiều, cần kiểm tra bảng liên kết/membership thực tế thay vì giả định một khóa ngoại đơn.

## 8. Collection, tìm kiếm và phân trang cũng có thể làm lộ dữ liệu

Chỉ bảo vệ `GET /shipments/{id}` là chưa đủ. Dữ liệu của tenant khác có thể xuất hiện qua:

- `GET /shipments` hoặc các collection theo khách, carrier, đơn hàng.
- `GET /shipments?trackingCode=...`, tìm kiếm toàn văn hoặc lọc theo trạng thái.
- `totalCount`, facet, thống kê, autocomplete, danh sách ID và link gợi ý.
- Cursor phân trang, bản xuất CSV, batch API và các endpoint báo cáo.
- Cơ chế subscribe webhook hoặc event stream.

### 8.1. Thứ tự hợp lý về ngữ nghĩa

Với một request liệt kê:

```http
GET /v1/shipments?status=IN_TRANSIT&limit=20 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <token-cua-carrier-17>
```

Ngữ nghĩa công khai phải tương đương:

```text
AllowedShipments = những kiện carrier-17 được phép đọc
Filtered         = AllowedShipments ∩ (status = IN_TRANSIT)
Ordered          = sort(Filtered, quy tắc đã công bố)
Page             = paginate(Ordered, limit, cursor)
```

Không được chọn 20 kiện từ **tất cả tenant trước**, rồi chỉ loại các kiện không có quyền và trả `hasMore`/`totalCount` tính theo toàn hệ thống. Cách đó có thể tiết lộ quy mô dữ liệu và làm sai ngữ nghĩa phân trang. Implementation có thể tối ưu thứ tự thực thi, nhưng **kết quả quan sát được** phải chỉ phản ánh tập dữ liệu được phép.

### 8.2. Cursor phải gắn với phạm vi quyền

Cursor là dữ liệu client gửi lại để lấy trang tiếp theo. Nếu cursor chứa offset/khóa nội bộ hoặc mã trạng thái, **client không được tự sửa nó để chuyển phạm vi**. Server cần kiểm tra token cursor, các điều kiện query, sort, tenant và principal/permission context phù hợp.

Khi quyền bị thu hồi giữa hai trang, không được cho trang tiếp tiếp tục trả dữ liệu từng được phép chỉ vì cursor được tạo trước đó. Hợp đồng cần mô tả thời hạn cursor, cách phát hiện cursor hết hạn/không hợp lệ và mức nhất quán snapshot. **Một snapshot cũ không phải giấy phép vượt quyền hiện tại.**

### 8.3. Không tiết lộ qua số đếm, facet và lỗi

Nếu `user-b` không có quyền xem `SHP-9027`, thì:

```text
GET /v1/shipments?trackingCode=SHP-9027
```

không được trả dữ liệu của kiện A. Tùy hợp đồng, kết quả có thể là collection rỗng `200 {"data": []}`; endpoint lấy chi tiết có thể trả `404` để tránh xác nhận sự tồn tại. **Count, suggest, facet và metadata phải tuân cùng phạm vi quyền**, kể cả khi body chính đã lọc đúng.

## 9. Phản hồi 401, 403 hay 404 khi caller biết ID của người khác?

HTTP status có thể làm lộ thông tin nếu dùng thiếu nhất quán. Cần phân biệt:

| Tình huống | Phản hồi có thể phù hợp | Diễn giải |
| --- | --- | --- |
| Không gửi credential hoặc credential không hợp lệ | `401 Unauthorized` với challenge phù hợp | Chưa được xác thực hợp lệ |
| Đã xác thực nhưng không có quyền với đối tượng | `403 Forbidden` | Từ chối thao tác cho principal này |
| Muốn không tiết lộ đối tượng có tồn tại với principal này | `404 Not Found` | API có thể **che giấu** sự tồn tại của tài nguyên bị cấm |
| ID đúng cú pháp nhưng tài nguyên không tồn tại | `404 Not Found` | Không có representation phù hợp ở URI |
| Tài nguyên từng tồn tại nhưng đã bị loại bỏ lâu dài, và được phép tiết lộ | `410 Gone` trong điều kiện thích hợp | Không tự dùng để tiết lộ lịch sử của đối tượng không có quyền |
| Có quyền đọc nhưng không có quyền xóa | `403` hoặc `404` theo chính sách che giấu | Phải kiểm tra **hành động**, không chỉ quyền đọc |

**`404` không chứng minh “ID chưa từng tồn tại”**. API có thể chủ ý trả cùng một kết quả cho tài nguyên không tồn tại và tài nguyên không được phép xem, nhằm hạn chế khả năng dò sự tồn tại.

### 9.1. Ví dụ response che giấu

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <token-cua-user-b>
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "code": "SHIPMENT_NOT_FOUND"
}
```

Response trên là **quy ước minh họa** cho một tài nguyên không được phép tiết lộ. Không nên trả:

```json
{
  "code": "ACCESS_DENIED",
  "detail": "Shipment SHP-9027 thuộc TENANT-A, còn bạn là TENANT-B"
}
```

vì nó trực tiếp tiết lộ mối quan hệ tenant/đối tượng mà hệ thống muốn bảo vệ. Kết hợp status, body, header và hành vi cache phải nhất quán, tránh một code path khác xác nhận tài nguyên tồn tại dù route chính đã trả `404`.

### 9.2. Không kỳ vọng che giấu tuyệt đối chỉ bằng status

Hai endpoint trả cùng `404` nhưng **độ trễ, kích thước response, metadata hoặc hành vi redirect** quá khác có thể vẫn tạo tín hiệu về sự tồn tại tài nguyên. Cần kiểm thử side channel theo rủi ro và tránh thông tin nhạy cảm trong response/log; tuy nhiên, không nên hứa “chỉ cần đổi 403 thành 404 là hoàn toàn không thể suy ra gì”.

Ngoài ra, 404 có thể được cache trong một số ngữ cảnh theo ngữ nghĩa HTTP. Với tài nguyên nhạy cảm và phản hồi phụ thuộc quyền, có thể chọn `Cache-Control: no-store` như ví dụ để tránh lưu/tái sử dụng ngoài dự kiến.

### 9.3. Xác thực không đúng không phải 404 tùy tiện

Nếu thiếu token hoặc token không hợp lệ trên một API yêu cầu xác thực, `401` cùng `WWW-Authenticate` thích hợp thường là tín hiệu đúng. Việc che giấu đối tượng khi caller **đã xác thực** nhưng không có quyền là một quyết định khác. Đừng làm mọi loại thất bại thành `404` nếu điều đó phá hợp đồng xác thực và khiến consumer không biết phải xin token mới.

## 10. Tránh rò rỉ ở response, trường dữ liệu và liên kết

### 10.1. Chỉ trả trường cần thiết cho chủ thể được phép

Ngay cả khi `carrier-17-app` được đọc `SHP-9027`, không có nghĩa ứng dụng này cần thấy **địa chỉ thanh toán, thông tin thẻ, ghi chú hỗ trợ nội bộ hoặc lịch sử của người nhận**. Hợp đồng nên có biểu diễn phù hợp từng vai trò/ngữ cảnh và loại trừ các trường nhạy cảm.

Ví dụ một response tối giản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "carrierId": "CAR-17",
  "deliveryCity": "Ho Chi Minh City"
}
```

**Không gửi toàn bộ object từ database rồi dựa vào UI để ẩn field**. Server phải giới hạn dữ liệu trước khi serialize, kể cả nested objects, relationship expansion, debug fields và dữ liệu được cung cấp qua những endpoint phụ.

### 10.2. ETag và 304 vẫn phải kiểm tra quyền

Client có thể gửi:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <token-cua-carrier-17>
If-None-Match: "shipment-rev-4"
```

Nếu carrier đã bị hủy phân công sau khi có ETag này, server **không được trả `304 Not Modified` như thể quyền vẫn còn** để client dùng bản cache có dữ liệu nhạy cảm. Conditional request và cache validator áp dụng **sau khi xử lý quyền truy cập hiện tại**, và ETag cần tương ứng với biểu diễn người gọi được phép nhận.

Một tài nguyên có thể có biểu diễn khác nhau theo quyền; chỉ dùng một ETag toàn cục mà không xét representation và cache context có thể gây rò rỉ hoặc lỗi cập nhật.

### 10.3. Tài liệu, ảnh và URL tải xuống

Một endpoint `GET /shipments/SHP-9027/documents/DOC-77` phải xác minh:

- Tài liệu `DOC-77` thực sự được gắn với `SHP-9027`.
- Caller có quyền đọc kiện và **loại tài liệu** tương ứng.
- Dữ liệu hoặc signed URL không bị đưa vào public cache hoặc log ngoài chính sách.
- Nếu quyền bị thu hồi, cơ chế cấp signed URL mới không tiếp tục cho truy cập; với URL đã cấp còn hiệu lực, cần đánh giá rủi ro TTL và khả năng vô hiệu hóa.

**Tài liệu là một tài nguyên cần phân quyền**, không phải một đường dẫn tệp có thể tải tự do vì biết tên file.

## 11. Cập nhật, xóa và thay đổi quyền phải an toàn dưới xử lý đồng thời

### 11.1. Kiểm tra quyền rồi ghi sau có thể xuất hiện race

Giả sử:

1. `carrier-17-app` được phép cập nhật `SHP-9027` vì đang được phân công.
2. API kiểm tra quyền và thấy `CAR-17` đang phụ trách.
3. Một giao dịch khác chuyển kiện sang `CAR-18`.
4. Request cũ tiếp tục ghi trạng thái giao hàng.

Nếu không bảo vệ điều kiện ở thời điểm ghi, service có thể cho carrier cũ sửa kiện sau khi quyền đã bị thu hồi.

Đối với bất biến có thể thay đổi, cần dùng transaction, kiểm tra điều kiện tại điểm ghi hoặc mô hình nhất quán phù hợp. Ví dụ SQL khái niệm:

```sql
-- Ví dụ chỉ dành cho caller là carrier đã xác thực;
-- cần kiểm tra thêm action policy, trạng thái chuyển đổi hợp lệ.
UPDATE shipments
SET status = :new_status
WHERE id = :shipment_id
  AND tenant_id = :authorized_tenant_id
  AND assigned_carrier_id = :verified_carrier_id
  AND status = :expected_status;
```

Ứng dụng cần xác nhận **số hàng thực sự được cập nhật**, phân biệt không tồn tại/không đủ quyền/xung đột theo chính sách, và bảo đảm thay đổi quan hệ/phân công không thể vượt kiểm soát đồng thời. Query trên **không phải** giải pháp đầy đủ nếu quyền còn phụ thuộc membership, các bảng quan hệ khác hoặc trạng thái phân công trong service riêng.

### 11.2. `If-Match` bảo vệ phiên bản, không tự tạo quyền

Một client đọc được ETag và gửi:

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
If-Match: "shipment-rev-4"
Content-Type: application/merge-patch+json

{"status": "DELIVERED"}
```

`If-Match` giúp tránh ghi đè phiên bản dữ liệu không còn khớp, thường trả `412 Precondition Failed` khi điều kiện không thỏa. Nhưng **có ETag không chứng minh được quyền hiện tại**, và caller biết ETag của một shipment khác vẫn không được sửa nó. Phải kiểm tra cả action, resource và phiên bản.

### 11.3. Không dùng retry hay idempotency key để bỏ qua quyền mới

Một yêu cầu `POST` trước đó được phép nhưng response mất. Khi client retry với cùng `Idempotency-Key`, server cần đối chiếu ý định/kết quả theo hợp đồng, **không xem key là credential thay thế quyền**. Key có thể được scope theo principal, tenant và operation để tránh người khác dùng trùng key lấy kết quả đã ghi.

Nếu quyền đã bị thu hồi, việc có trả lại kết quả của request cũ hay từ chối chi tiết nhạy cảm phải được định nghĩa cẩn thận: không để kho dữ liệu idempotency trở thành đường truy cập vòng qua authorization.

## 12. Ủy quyền giữa service và rủi ro “confused deputy”

Một kiến trúc thường gồm:

```mermaid
flowchart LR
    U["Client / đối tác"] --> G["API Gateway"]
    G --> S["Shipments Service"]
    S --> D["Documents Service"]
    S --> O["Orders Service"]
    G -. "Principal đã xác thực" .-> S
    S -. "Ngữ cảnh quyền đã kiểm tra" .-> D
```

Gateway có thể xác thực token, nhưng downstream vẫn cần biết **yêu cầu đang phục vụ ai và được phép làm gì**. Nếu `Shipments Service` dùng credential quản trị của chính mình để tải **bất kỳ** `DOC-77` từ `Documents Service` theo ID do client đưa, nó có thể bị biến thành một *confused deputy*: một dịch vụ có quyền rộng vô tình hành động thay caller không có quyền.

Các cách bảo vệ:

- **Truyền ngữ cảnh danh tính đã xác minh** qua kênh tin cậy; không chấp nhận client tự gán header như `X-User-Id`/`X-Tenant-Id`.
- **Kiểm tra quyền ở service thực sự sở hữu tài nguyên**, hoặc có một policy decision/authorization service nhất quán và được thực thi ở mọi đường truy cập.
- Giới hạn service credential ở phạm vi tối thiểu; không dùng token nội bộ có quyền rộng làm lý do bỏ qua quyền người dùng cuối.
- Khi có ủy quyền giữa service, dùng cơ chế delegation/token exchange hoặc signed assertions phù hợp với kiến trúc, có kiểm tra audience/scope và thời hạn.
- Ghi lại **caller gốc và service trung gian** để audit, tránh ghi nhận mọi thao tác như do một service account chung thực hiện.

**Header chỉ đáng tin vì ranh giới kiểm soát và xác minh nguồn**, không vì tên header bắt đầu bằng `X-Verified-`. Nếu backend có thể bị gọi trực tiếp từ Internet, những header đó có thể bị giả mạo.

## 13. Trường hợp hợp lệ: chia sẻ, chuyển giao và hỗ trợ liên tenant

Cô lập dữ liệu **không có nghĩa cấm mọi tương tác giữa tenant**. Hệ thống vận chuyển có thể cần chia sẻ một kiện với carrier, khách nhận, đối tác bảo hiểm hoặc nhóm hỗ trợ. Khi ấy, phải mô hình hóa **quan hệ được cấp quyền rõ ràng**.

| Trường hợp | Ví dụ chính sách hợp lệ | Điều kiện cần bảo vệ |
| --- | --- | --- |
| Carrier được giao kiện | `CAR-17` đọc trạng thái/địa chỉ giao cần thiết | Phân công còn hiệu lực, giới hạn trường và hành động |
| Khách nhận xem tracking | Link/token được cấp riêng với quyền đọc hạn chế | Không lộ tài liệu nội bộ, TTL/thu hồi khi cần |
| Chuyển carrier | Người có quyền điều phối chuyển từ `CAR-17` sang `CAR-18` | Thu hồi quyền cũ, cấp quyền mới, xử lý race |
| Nhân viên hỗ trợ | Truy cập có lý do, scope, thời hạn | Audit, phê duyệt và giám sát theo rủi ro |
| Tổng hợp báo cáo nhiều tenant | Dịch vụ báo cáo được ủy quyền với dữ liệu đủ điều kiện | Không lộ dữ liệu hàng-level hoặc thông tin tái nhận diện ngoài mục đích |

Đặc biệt, một API có thể cho một principal tham gia **nhiều tenant**; lúc đó chỉ dựa vào một claim `tenantId` cố định trong token có thể không đủ. Phải xác định **tenant đang được chọn và quyền trên từng tenant** từ nguồn tin cậy. Ngược lại, token dành cho tenant A không tự có quyền với tenant B chỉ vì client gửi `tenantId=B`.

**Quyền có vòng đời.** Membership bị xóa, đơn thay người phụ trách, hợp đồng đối tác hết hạn hoặc người dùng bị khóa đều phải ảnh hưởng đến quyết định truy cập theo mô hình nhất quán đã công bố.

## 14. Kiểm thử chống BOLA/IDOR theo ma trận principal–resource–action

### 14.1. Không chỉ test một người dùng hợp lệ

Một bài test `GET /shipments/SHP-9027 -> 200` khi dùng token của tenant A chỉ chứng minh **happy path**. Cần test **negative authorization** với người dùng/đối tác khác và từng loại thao tác.

| Mã test | Principal | Tài nguyên/hành động | Kỳ vọng |
| --- | --- | --- | --- |
| A01 | `user-a` được phép | Đọc `SHP-9027` | `200` và chỉ những trường được phép |
| A02 | `user-b` tenant B | Đọc `SHP-9027` | `403`/`404` theo chính sách; không lộ dữ liệu |
| A03 | `carrier-17-app` | Đọc kiện đang được giao `SHP-9027` | Thành công trong phạm vi quyền đọc |
| A04 | `carrier-17-app` | Đọc `SHP-9028` giao cho carrier khác | Từ chối, dù cùng tenant |
| A05 | `carrier-17-app` | `PATCH` trường không được phép sửa | Từ chối; dữ liệu giữ nguyên |
| A06 | `user-a` chỉ có quyền đọc | `DELETE /shipments/SHP-9027` | Từ chối; không thay trạng thái |
| A07 | Không có token | Đọc shipment yêu cầu xác thực | `401`/challenge phù hợp |
| A08 | Token hợp lệ nhưng scope thiếu | Đọc/cập nhật theo action bị cấm | Từ chối theo chính sách |
| A09 | `user-b` | `GET /shipments?trackingCode=SHP-9027` | Không có dữ liệu ngoài quyền; count/facet không lộ |
| A10 | `user-b` | `HEAD /shipments/SHP-9027` | Không lộ metadata tồn tại ngoài quyền |
| A11 | `user-b` | `GET /orders/ORD-5831/shipments/SHP-9027` | Không vượt quyền dù biết cả hai ID |
| A12 | Caller có quyền đơn khác | Gửi `orderId` hoặc `pickupAddressId` của A trong body | Từ chối tham chiếu không có quyền |
| A13 | Caller hợp lệ | Gửi `tenantId` khác trong query/body | Không chuyển quyền dựa vào input |
| A14 | Caller hợp lệ | Gửi `ownerId`/`isAdmin` trong PATCH | Không cho sửa trường quyền sở hữu bị cấm |
| A15 | Carrier cũ đã bị thu hồi phân công | Đọc/update kiện qua ID đã lưu | Từ chối theo quyền hiện tại |
| A16 | Carrier mới được phân công | Đọc/update đúng phạm vi được cấp | Thành công theo chính sách mới |
| A17 | Caller nhận ETag trước khi bị thu hồi quyền | GET có `If-None-Match` | Không trả `304` để bỏ qua kiểm tra quyền |
| A18 | Caller nhận cursor trước khi bị thu hồi quyền | Trang kế tiếp | Không trả dữ liệu ngoài quyền hiện tại |
| A19 | `user-b` | Dùng lại idempotency key của `user-a` | Không nhận kết quả/secret của A |
| A20 | Caller không có quyền tài liệu | Tải `DOC-77` qua route/download | Từ chối hoặc không cấp URL truy cập |
| A21 | Caller có quyền read nhưng không có quyền subscribe | Đăng ký webhook cho shipment của người khác | Từ chối; không gửi sự kiện nhạy cảm |
| A22 | Support agent không có nhiệm vụ hợp lệ | Truy cập cross-tenant | Từ chối; không có “đường tắt nội bộ” |
| A23 | Dịch vụ trung gian với token service rộng | Đọc tài liệu theo ID caller không có quyền | Không dùng service credential để bypass quyền caller |
| A24 | Caller đang ghi khi quyền bị thu hồi | PATCH cạnh tranh với transfer | Không ghi vượt quyền sau khi chính sách không còn thỏa |

**Chỉ tiêu kiểm thử không dừng ở status:** còn phải xác nhận không có dữ liệu nhạy cảm trong body, header, error details, log được chia sẻ, count, cache và webhook; không có tác dụng phụ cập nhật/xóa trái quyền.

### 14.2. Ví dụ kịch bản tự động

```gherkin
Feature: Cô lập truy cập kiện hàng theo tenant và carrier

  Scenario: Người dùng tenant B biết ID kiện của tenant A
    Given shipment SHP-9027 thuộc TENANT-A
    And user-b đã được xác thực thuộc TENANT-B
    When user-b gọi GET /v1/shipments/SHP-9027
    Then API trả 404 theo chính sách che giấu của ví dụ
    And response không chứa tên tenant A hay dữ liệu shipment

  Scenario: Carrier biết ID nhưng không được phân công
    Given shipment SHP-9028 được giao cho CAR-18
    And carrier-17-app đã xác thực thành công
    When carrier-17-app gọi PATCH /v1/shipments/SHP-9028
    Then API từ chối cập nhật
    And dữ liệu và trạng thái shipment SHP-9028 không thay đổi

  Scenario: Phân quyền của carrier bị thu hồi
    Given CAR-17 đã được phép đọc SHP-9027
    And API chuyển phân công SHP-9027 sang CAR-18
    When carrier-17-app gọi lại GET /v1/shipments/SHP-9027
    Then API từ chối theo quyền hiện tại
    And không trả 304 chỉ vì client còn ETag cũ
```

**Dữ liệu nền phải được kiểm soát:** token nào thuộc tenant nào, kiện nào gắn carrier nào, ai có quyền đọc/sửa, trạng thái chuyển giao và mức quyền trên tài liệu. Nếu không cố định điều kiện kiểm thử, test có thể pass sai hoặc chập chờn vì assignment thay đổi.

### 14.3. Test mỗi đường truy cập, không chỉ endpoint chính

Đối với cùng một shipment, hãy kiểm tra:

```text
GET /v1/shipments/{id}
HEAD /v1/shipments/{id}
GET /v1/shipments?trackingCode={id}
GET /v1/orders/{orderId}/shipments
GET /v1/shipments/{id}/documents
POST /v1/shipments/{id}:assign
PATCH /v1/shipments/{id}
DELETE /v1/shipments/{id}
```

Ngoài ra, kiểm tra search, export/report, batch, webhook, file storage và các đường nội bộ có thể được gọi trực tiếp. Một route được bảo vệ tốt **không chứng minh các route khác cũng đúng**.

## 15. Lỗi thiết kế phổ biến và cách sửa

| Thiết kế có vấn đề | Vì sao sai | Cách bảo vệ |
| --- | --- | --- |
| Chỉ dùng UUID khó đoán | ID có thể bị biết từ nơi khác | Kiểm tra quyền trên từng đối tượng |
| Chỉ xác thực JWT, không kiểm tra tài nguyên | Token hợp lệ không cấp quyền mọi ID | Scope + tenant + quan hệ + action policy |
| Tin `tenantId`/`ownerId` gửi trong body | Caller tự chọn phạm vi quyền | Lấy identity từ nguồn tin cậy; xác minh quan hệ |
| Controller gọi `findById(id)` rồi trả thẳng | Thiếu scoping hoặc policy | Query/policy giới hạn theo principal |
| Phân quyền ở frontend | API có thể bị gọi trực tiếp | Bắt buộc thực thi phía server |
| Kiểm tra quyền ở GET nhưng bỏ PATCH/DELETE | Biết ID có thể gây thay đổi trái phép | Kiểm tra theo action trên từng request |
| Nested route chỉ dùng ID con | Bỏ qua quan hệ cha–con | Kiểm tra cả hai ID và quan hệ thực |
| Trao quyền chỉ vì đối tượng cùng tenant | Trong tenant có thể còn role/assignment | Kiểm tra thêm membership và quyền cụ thể |
| Lọc kết quả sau khi phân trang | Count, số trang, hasMore có thể lộ dữ liệu | Tập kết quả theo quyền trước khi phân trang theo ngữ nghĩa |
| Gửi mọi field rồi ẩn ở UI | Dữ liệu đã đi tới caller | Projection/field-level authorization trên server |
| Trả 404 nhưng khác body cho tài nguyên tồn tại bị cấm | Có thể tiết lộ sự tồn tại | Thiết kế lỗi che giấu nhất quán |
| Dùng ETag/cursor/idempotency key như vé vào cửa | Metadata không phải authorization | Kiểm tra quyền hiện tại trước khi dùng |
| Ký URL tải file rất lâu, không quản lý thu hồi | Link có thể bị chuyển tiếp | Scope, TTL, bảo vệ URL và quy tắc thu hồi |
| Chỉ kiểm tra quyền một lần trước khi ghi | Quyền có thể đổi trong lúc xử lý | Bảo vệ bất biến tại điểm ghi |
| Tin header danh tính do client gửi | Có thể bị giả mạo | Xác minh/ghi đè ở trust boundary |

## 16. Tương thích và vận hành khi siết phân quyền

Phân quyền đúng là yêu cầu bảo mật, nhưng thay đổi chính sách vẫn tác động tới API consumer:

- Một client từng dựa vào việc đọc mọi kiện của tenant nhưng nay chỉ được xem kiện được giao có thể nhận thêm `403`/`404`.
- Token mới cần scope cụ thể hơn; những ứng dụng cũ phải xin quyền phù hợp thay vì dùng key quá rộng.
- Endpoint export hoặc report có thể giảm tổng số bản ghi vì đã scope đúng.
- Cursor/cache cũ có thể không còn hợp lệ khi thay đổi tenant hoặc quyền.
- Quy tắc staff/support cross-tenant có thể yêu cầu luồng phê duyệt và audit mới.

**Không trì hoãn vá lỗ hổng nghiêm trọng chỉ để giữ hành vi cho phép trái quyền**, nhưng cần quản lý thay đổi như một thay đổi hợp đồng: thông báo consumer bị ảnh hưởng theo cách không tiết lộ dữ liệu, cung cấp mã lỗi và đường nâng cấp quyền hợp lệ, kiểm thử hồi quy và theo dõi kết quả sau khi triển khai.

### 16.1. Quan sát để phát hiện sai lệch mà không lộ dữ liệu

Có thể đo:

| Tín hiệu | Mục đích |
| --- | --- |
| Số request bị từ chối theo endpoint và action | Phát hiện đường truy cập bị lạm dụng hoặc cấu hình quyền sai |
| Mã lỗi `403`/`404` theo principal class | Phân biệt sự cố tích hợp và thử truy cập sai phạm vi |
| Số lần thay đổi membership/assignment | Đối chiếu thời điểm cấp/thu hồi quyền |
| Số dữ liệu xuất ra theo tenant trong phạm vi được phép | Phát hiện export vượt phạm vi dự kiến |
| Tác vụ hỗ trợ truy cập cross-tenant | Kiểm tra lý do, phê duyệt, thời hạn và audit |
| Cache hit, cursor fail, stale permission | Phát hiện đường vòng qua state/caching |

Log cần lưu request/correlation ID, principal đã xác minh, hành động, quyết định allow/deny và mã chính sách theo mức an toàn. **Không lưu token nguyên văn, không ghi dữ liệu nhạy cảm không cần thiết hoặc tạo dashboard tiết lộ đối tượng của tenant khác.** Thông tin quan sát cũng phải có phân quyền và thời hạn lưu.

## 17. Bài tập tình huống: một ID xuất hiện ở nhiều nơi

Một ứng dụng quản lý đơn của hai công ty sử dụng:

```text
TENANT-A:
  Order ORD-5831
  Shipment SHP-9027
  Document DOC-77

TENANT-B:
  User user-b với token hợp lệ
```

API công bố:

```text
GET   /v1/orders/{orderId}
GET   /v1/orders/{orderId}/shipments/{shipmentId}
GET   /v1/shipments/{shipmentId}/documents/{documentId}
PATCH /v1/shipments/{shipmentId}
GET   /v1/shipments?orderId={orderId}
```

`user-b` biết cả ba ID do nhận nhầm email từ một nhân viên của A.

**Câu hỏi:**

1. Vì sao token `shipments:read` của B chưa đủ để đọc `SHP-9027`?
2. Nếu `user-b` gửi `?tenantId=TENANT-A` hoặc `ownerId=TENANT-A`, server phải xử lý ra sao?
3. Khi dùng nested URI `/orders/ORD-5831/shipments/SHP-9027`, server phải kiểm tra những quan hệ nào?
4. `GET /shipments?orderId=ORD-5831` có được trả `totalCount=1` dù không trả body chi tiết không?
5. Nếu B biết `ETag` hoặc cursor của A, có được tải nội dung cũ hoặc trang tiếp theo không?
6. Nếu A chia sẻ một signed URL có thời hạn của tài liệu, URL đó khác gì với chỉ biết `documentId`? Cần quản lý nguy cơ nào?
7. Nếu carrier A đang được giao bị thu hồi quyền trong lúc thực hiện `PATCH`, cách nào giúp ngăn cập nhật trái quyền?
8. Nếu một nhân viên hỗ trợ thật sự cần xem kiện A, cần mô tả quyền hợp lệ như thế nào mà không tạo một lối tắt vô điều kiện?

**Gợi ý phân tích:** ID là locator, không phải quyền; scope là quyền ở loại hành động nhưng không thay thế object authorization; tenant và các quan hệ phải đến từ danh tính/policy đã xác minh; filter/cursor/count/ETag và file đều phải tuân cùng ranh giới; nếu dùng signed URL như credential riêng cần TTL/scope/thu hồi; cập nhật cần bảo vệ trạng thái phân công tại điểm ghi; quyền hỗ trợ phải rõ phạm vi, thời hạn và audit.

## 18. Checklist trước khi công bố API có định danh tài nguyên

1. **Đã định nghĩa principal rõ ràng:** người dùng, ứng dụng, carrier, service account và cách ánh xạ từ credential tới danh tính đáng tin.
2. **Đã định nghĩa action:** read, list, create, update, delete, transfer, download, subscribe, export không mặc định cùng quyền.
3. **Đã định nghĩa quan hệ đối tượng:** tenant, owner, membership, assignment, trạng thái và những chính sách chia sẻ hợp lệ.
4. **Mọi ID đều được kiểm tra:** trong path, query, body, link, nested route, batch, webhook và file access.
5. **Không tin phạm vi do caller khai:** tenant/owner/role từ client không tự tạo quyền; có kiểm tra với identity/policy của server.
6. **Các truy vấn được scope nhất quán:** single lookup, collection, search, count, facets, cursor và báo cáo.
7. **Đúng phân quyền cấp trường:** không đọc/ghi thuộc tính ngoài nhu cầu; không mass assign các trường sở hữu.
8. **Đúng ranh giới cache/metadata:** ETag, `304`, shared cache, signed URL, cursor, idempotency key không được bypass quyền.
9. **Đúng phân quyền liên service:** gateway chỉ chuyển ngữ cảnh đã xác minh; downstream không tin header giả và không dùng quyền service để hành động trái quyền caller.
10. **Có xử lý quyền thay đổi:** thu hồi, chuyển giao, hết hạn membership và race condition tại điểm ghi.
11. **Phản hồi từ chối có chủ đích:** `401`/`403`/`404` rõ, nhất quán, không tiết lộ đối tượng không được phép xem.
12. **Có negative contract tests:** nhiều principal, tenant, action, ID và trạng thái; xác minh không có dữ liệu hoặc tác dụng phụ trái quyền.
13. **Có quan sát, audit và kế hoạch tương thích:** không log secret, kiểm soát dữ liệu của hệ thống giám sát và đánh giá ảnh hưởng khi siết policy.

## 19. Tổng kết

**Ngăn truy cập tài nguyên của người khác khi biết định danh** là bài toán **phân quyền ở mức đối tượng**, không phải bài toán làm ID khó đoán. Một token hợp lệ, một scope chung, một URL lồng đẹp hoặc một kênh HTTPS an toàn đều **không đủ** để cấp quyền trên một đơn hàng, kiện giao hoặc tài liệu cụ thể.

API cần thực thi **deny-by-default**, xác minh principal và action, ràng buộc tài nguyên với tenant/quan hệ thực sự, lọc dữ liệu và trường được phép trả, rồi bảo vệ mọi đường truy cập phụ như collection, cursor, cache, file, webhook và service downstream. Quyền cần được đánh giá lại khi trạng thái thay đổi, nhất là tại thời điểm ghi. Khi những cam kết này được thể hiện trong hợp đồng lỗi và kiểm thử âm tính, các hệ thống có thể tích hợp qua ID và URI ổn định mà vẫn cô lập dữ liệu và bảo vệ quyền riêng tư đúng cách.
