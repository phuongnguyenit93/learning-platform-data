# Thay đổi enum, giá trị mặc định và quy tắc xử lý null

## 1. Vì sao ba thay đổi nhỏ có thể làm hỏng tích hợp?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**: request–response, HTTP, biểu diễn dữ liệu, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích đều có ý nghĩa. Hợp đồng không chỉ quy định tên trường và kiểu JSON mà còn bao gồm **ý nghĩa của giá trị**, **điều xảy ra khi một trường bị bỏ trống**, và **cách hệ thống phản ứng với giá trị mới**.

Giả sử Order API đang trả:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"ORD-81",
  "status":"processing",
  "reviewReason":null
}
~~~

Ba thay đổi có vẻ nhỏ:

1. Server thêm `"awaiting_review"` vào tập giá trị `status`.
2. Server đổi mặc định của `notifyCustomer` từ `true` sang `false` khi client không gửi trường này.
3. Server đổi `reviewReason:null` từ nghĩa “không có lý do kiểm tra” sang “lý do không được phép tiết lộ”.

Không thay tên endpoint, không thay HTTP method, thậm chí không thêm field JSON. Nhưng hậu quả có thể lớn:

- Ứng dụng cũ dùng `switch(status)` không có nhánh mới, hiển thị **đơn đã hoàn tất** hoặc crash.
- Client cũ không gửi `notifyCustomer`, nay **không còn gửi email** dù trước đây hành vi mặc định là có.
- Một hệ thống phân tích đọc `reviewReason:null` và kết luận sai “không có rủi ro”, trong khi giá trị đã được **ẩn vì quyền riêng tư**.

**Tính tương thích là tính tương thích về hành vi và ngữ nghĩa, không chỉ là JSON vẫn parse được.**

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt thay đổi enum trên **input request**, **output response** và **event/webhook**.
- Đánh giá khi nào thêm, đổi tên, loại bỏ hoặc gộp enum làm ảnh hưởng client/server cũ.
- Thiết kế xử lý **unknown enum value** mà không đoán sai trạng thái nghiệp vụ hoặc bỏ qua kiểm tra bảo mật.
- Phân biệt **missing, null, empty string, empty array, false, 0 và giá trị mặc định**.
- Hiểu rằng `default` trong schema không tự buộc mọi runtime **chèn giá trị** khi thiếu field.
- Thiết kế JSON Schema/OpenAPI thể hiện `required`, `enum` và `null` chính xác.
- Phân biệt semantics của `POST`, `PUT`, `PATCH`, JSON Merge Patch và JSON Patch.
- Lập kế hoạch **expand → migrate → contract**, kiểm thử tương thích hai chiều và quan sát lỗi khi rollout.

## 2. Ai là producer, ai là consumer trong mỗi chiều hợp đồng?

Trước khi hỏi thay đổi enum có tương thích không, phải xác định **ai viết giá trị và ai đọc nó**.

~~~mermaid
flowchart LR
    C["Client / Consumer"] -->|"Request: client là producer"| S["API Server"]
    S -->|"Response: server là producer"| C
    S -->|"Event / Webhook: server là producer"| W["Webhook Consumer"]
~~~

Trong một HTTP exchange:

- **Request:** client tạo JSON, server parse và validate.
- **Response:** server tạo JSON, client parse và quyết định hành động tiếp theo.
- **Webhook/event:** bên phát tạo payload, bên nhận xử lý; người nhận thường chạy độc lập và chưa chắc được nâng cấp cùng lúc.

### 2.1. Backward compatibility và forward compatibility

Các thuật ngữ có thể được dùng khác nhau giữa dự án; nên **nói rõ cặp phiên bản đang so sánh** thay vì chỉ ghi “compatible”.

Trong bài này:

- **Old client → new server:** client chưa nâng cấp vẫn gọi server vừa triển khai được.
- **New client → old server:** client mới vẫn nói chuyện được với server cũ (trong khi rollout hoặc còn region chưa cập nhật).
- **Old consumer ← new producer:** client/webhook handler cũ có hiểu dữ liệu do producer mới phát không?
- **New consumer ← old producer:** consumer mới có chấp nhận dữ liệu cũ, thiếu field mới không?

**Đổi chiều dữ liệu có thể đảo kết luận tương thích.** Server chấp nhận thêm một enum input có thể giúp client cũ tiếp tục hoạt động, nhưng client mới gửi enum mới tới server cũ lại bị từ chối.

### 2.2. Tương thích ở ba lớp

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cú pháp/schema** | Dữ liệu có parse/validate được không? | Client enum parser có nhận `awaiting_review` không? |
| **Ngữ nghĩa** | Giá trị có còn cùng ý nghĩa không? | `null` còn nghĩa “không áp dụng” hay đã thành “ẩn vì thiếu quyền”? |
| **Hành vi/vận hành** | Client còn đưa ra quyết định đúng không? | UI có vô tình cho phép “Giao hàng” khi status mới chưa xác định? |

Một thay đổi có thể qua lớp cú pháp nhưng **phá lớp ngữ nghĩa hoặc hành vi**.

### 2.3. Contract là hơn một tài liệu OpenAPI

Một field còn gắn với:

- API description và ví dụ.
- Runtime validation và authorization.
- SDK/model code được sinh.
- Database constraints và migration.
- Cache, search index, metrics.
- Workflow trạng thái, queue, event, webhook.
- Consumer đã triển khai mà producer không kiểm soát phiên bản.

Vì vậy **“OpenAPI diff không báo breaking change” chưa đủ để kết luận hệ thống không bị ảnh hưởng**.

## 3. Enum: một tập mã giá trị có ý nghĩa nghiệp vụ

Trong JSON, enum không phải kiểu dữ liệu độc lập: giá trị vẫn là string, number, boolean hoặc null. **Enum là ràng buộc và ý nghĩa** do hợp đồng định nghĩa.

Ví dụ:

~~~json
{
  "status":"processing",
  "fulfillmentMethod":"delivery",
  "priority":"standard"
}
~~~

Các tập mã có thể là:

~~~text
status:
  created | processing | completed | cancelled

fulfillmentMethod:
  pickup | delivery

priority:
  standard | express
~~~

### 3.1. Closed enum và extensible enum

| Loại | Cam kết | Khi thêm giá trị |
| --- | --- | --- |
| **Closed enum** | Consumer có thể dựa vào tập giá trị hữu hạn đã công bố | Thường là thay đổi hợp đồng cần phối hợp/migration hoặc version |
| **Extensible enum** | Producer có thể bổ sung giá trị; consumer phải xử lý unknown | Có thể tương thích hơn, nhưng vẫn cần kiểm tra hành vi nghiệp vụ |

**Không tự xem mọi enum là extensible**. Hợp đồng phải ghi rõ cách consumer xử lý unknown. Nhiều generated SDK biến enum thành một kiểu đóng và có thể ném lỗi khi parse giá trị mới.

### 3.2. Enum không phải free-form string

Nếu field `currency` chấp nhận ISO currency codes, hoặc `regionCode` được quản lý bởi bảng mã bên ngoài, tập giá trị có thể mở rộng độc lập với phiên bản API. Đôi khi nên mô tả là **string có pattern/quy tắc hoặc registry** thay vì đóng cứng một enum thường xuyên thay đổi.

Ngược lại, một state machine chỉ có ba trạng thái được định nghĩa nghiêm ngặt có thể **cần enum đóng** để bảo đảm logic.

Không chọn “enum luôn mở” hoặc “enum luôn đóng” theo thói quen. Chọn theo **tính ổn định của tập mã, độ an toàn và trách nhiệm consumer**.

### 3.3. Mã máy khác nhãn hiển thị

Nên tách:

~~~json
{
  "status":"awaiting_review",
  "statusLabel":"Đang chờ kiểm tra"
}
~~~

`status` là **mã ổn định** cho logic, `statusLabel` chỉ là bản dịch/nhãn hiển thị. Không dùng nhãn tiếng Việt làm enum máy vì thay đổi từ ngữ hoặc bản địa hóa có thể phá client.

## 4. Thêm enum trong response: không phải lúc nào cũng an toàn

### 4.1. Trước thay đổi

Server trả:

~~~json
{"id":"ORD-81","status":"processing"}
~~~

Client cũ:

~~~typescript
type OrderStatus = "created" | "processing" | "completed" | "cancelled";

function canShip(status: OrderStatus): boolean {
  switch (status) {
    case "created": return false;
    case "processing": return true;
    case "completed": return false;
    case "cancelled": return false;
  }
}
~~~

Code được viết theo giả định **tập enum đóng**. Khi server mới trả:

~~~json
{"id":"ORD-81","status":"awaiting_review"}
~~~

thì:

- Runtime JavaScript có thể rơi qua `switch` và trả `undefined` thay vì boolean.
- SDK có thể ném lỗi parse/deserialize do enum chưa biết.
- UI có thể hiển thị trạng thái trống.
- Một client khác có thể vô tình map unknown thành `completed`.

**Thêm giá trị output không phải cứ “chỉ thêm” là tương thích với mọi client cũ.**

### 4.2. Ví dụ xử lý unknown an toàn hơn

~~~typescript
type KnownOrderStatus =
  | "created"
  | "processing"
  | "completed"
  | "cancelled";

type ParsedOrderStatus =
  | { kind: "known"; value: KnownOrderStatus }
  | { kind: "unknown"; raw: string };

function parseOrderStatus(raw: string): ParsedOrderStatus {
  const known: KnownOrderStatus[] =
    ["created", "processing", "completed", "cancelled"];
  return known.includes(raw as KnownOrderStatus)
    ? { kind: "known", value: raw as KnownOrderStatus }
    : { kind: "unknown", raw };
}

function canShip(parsed: ParsedOrderStatus): boolean {
  if (parsed.kind === "unknown") return false;
  return parsed.value === "processing";
}
~~~

Đây là **mã minh họa** cho khả năng chịu giá trị chưa biết. Trong ứng dụng thật còn cần validate kiểu dữ liệu (không chỉ giả định JSON field luôn là string), log mã unknown có kiểm soát và thiết kế UI.

### 4.3. Unknown không được tự chuyển thành success

Trong hệ thống thanh toán:

~~~text
pending | succeeded | failed
~~~

Thêm `needs_manual_reconciliation`.

Nếu client cũ tự map mọi trạng thái ngoài `failed` thành `succeeded`, nó có thể **giao hàng trước khi tiền được xác nhận**. Chính sách an toàn:

- Unknown → **không thực hiện hành động không thể đảo ngược**.
- Hiển thị “đang xác minh”/“trạng thái chưa được hỗ trợ”, nếu phù hợp.
- Tra cứu lại hoặc hướng người dùng cập nhật ứng dụng.
- Ghi telemetry (không chứa dữ liệu bí mật) để biết client nào chưa hỗ trợ.

Nhưng cũng **không mặc định unknown nghĩa là failed**: một payment có thể đã thu tiền, và retry như giao dịch mới gây double charge. Cần trạng thái `unknown/needs_reconciliation` trong logic consumer.

### 4.4. Có nên dùng giá trị `unknown` ngay trong enum?

Một enum có thể gồm:

~~~text
created | processing | completed | cancelled | unknown
~~~

Tuy nhiên, có hai khái niệm:

1. `unknown` là **trạng thái nghiệp vụ thật**, ví dụ provider chưa xác định kết quả.
2. Consumer gặp một **string mới mà phiên bản code hiện tại không hiểu**, ví dụ `awaiting_review`.

Không nên trộn hai trường hợp. Kiểu wrapper `Unknown(rawValue)` giúp lưu được **giá trị chưa hiểu**; còn `status:"unknown"` có thể là một giá trị chuẩn nếu hợp đồng thật sự định nghĩa.

## 5. Thêm enum trong request: chiều tương thích ngược lại

Giả sử client gửi:

~~~http
POST /v1/refund-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"paymentId":"PAY-81","reasonCode":"duplicate_charge"}
~~~

Server ban đầu chỉ chấp nhận:

~~~text
duplicate_charge | product_not_received
~~~

Server mới hỗ trợ thêm:

~~~text
customer_courtesy
~~~

### 5.1. Old client → new server

Client cũ vẫn gửi `duplicate_charge` hoặc `product_not_received`. Nếu server mới **giữ nguyên ngữ nghĩa và không thay đổi validation liên quan**, request cũ thường tiếp tục được xử lý.

Đây là **mở rộng đầu vào được chấp nhận**, thường ít rủi ro cho client cũ hơn việc đưa giá trị mới vào response.

### 5.2. New client → old server

Client mới gửi:

~~~json
{"paymentId":"PAY-81","reasonCode":"customer_courtesy"}
~~~

Nếu request đi tới server cũ, nó có thể nhận:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-reason",
  "title":"Unsupported refund reason",
  "status":422,
  "code":"UNSUPPORTED_REASON_CODE"
}
~~~

Đây là **mã lỗi ứng dụng minh họa**; có API dùng 400 thay vì 422 theo hợp đồng validation. Điều quan trọng là **client mới không gửi enum mới cho server chưa hỗ trợ** nếu hệ thống còn triển khai hỗn hợp phiên bản.

### 5.3. Không “tolerant” với mọi giá trị input

Với response, consumer có thể ghi nhận unknown mà không thực hiện hành động nguy hiểm. Nhưng trên request, server phải **kiểm soát chặt các giá trị có tác dụng nghiệp vụ**, đặc biệt:

- Thao tác hoàn tiền.
- Chính sách quyền truy cập.
- Phương thức xác thực.
- Trạng thái giao dịch.
- Loại tài nguyên cần xóa.

Không nên tự động map mọi `reasonCode` không biết thành `duplicate_charge` để “không break client”: cách làm này có thể tạo **quyết định nghiệp vụ sai**.

### 5.4. Request enum có thể là capability, không chỉ schema

Một giá trị chỉ hợp lệ nếu caller có **quyền/capability** phù hợp. Ví dụ `fulfillmentMethod:"priority_air"` cần hệ thống vận chuyển và tenant cho phép. Server cũ từ chối có thể là hành vi đúng, không thể sửa chỉ bằng thay OpenAPI.

Khi rollout, cần **capability negotiation/version routing** hoặc chỉ bật client gửi giá trị mới sau khi toàn bộ server path hỗ trợ.

## 6. Đổi tên, xóa, gộp hoặc đổi nghĩa enum

### 6.1. Rename có thể là breaking change ở cả hai chiều

Giả sử:

~~~text
processing -> in_progress
~~~

Nếu server **ngừng phát processing** và bắt đầu phát `in_progress`, client cũ có thể không hiểu. Nếu server **ngừng nhận processing** trong request, client cũ sẽ bị từ chối.

Hướng triển khai có thể:

1. Công bố mã mới và lý do thay đổi.
2. Tạm **nhận cả hai input** nếu cùng ý nghĩa và an toàn.
3. Chuẩn hóa server về một giá trị nội bộ rõ ràng.
4. Với output, vẫn phát mã cũ cho consumer chưa nâng cấp hoặc qua version/adaptor.
5. Theo dõi consumer usage trước khi ngừng mã cũ.

Không nhất thiết phải thêm API version mới khi giữ alias; nhưng nếu response output phải đổi ngữ nghĩa cho các client không kiểm soát, **versioned contract** thường an toàn hơn.

### 6.2. Merge nhiều trạng thái thành một

Ví dụ:

~~~text
old:
  packing | shipped

new:
  in_fulfillment
~~~

Gộp status có thể làm mất thông tin mà client cũ dùng để quyết định **khi nào hiển thị tracking**. Dù string mới hợp lệ về mặt JSON, hành vi cũ có thể không tái tạo được.

Nên đánh giá:

- Client nào phân biệt các giá trị cũ?
- Có thể giữ field chi tiết `fulfillmentStage` hoặc đưa vào cấu trúc mới không?
- Mapping có bảo toàn ý nghĩa, hay chỉ là xấp xỉ?
- Có cần version hoặc một migration phase?

### 6.3. Tách một trạng thái thành nhiều trạng thái

~~~text
old:
  pending

new:
  pending_payment | pending_review
~~~

Client cũ chỉ biết `pending`. Mapping hai giá trị mới về `pending` cho **compatibility adapter** có thể hợp lý nếu client cũ không cần phân biệt. Nhưng nếu `pending_review` phải **chặn hành động mà pending_payment cho phép**, mapping chung có thể mất thông tin bảo mật/nghiệp vụ.

### 6.4. Đổi nghĩa một string cũ là nguy hiểm nhất

Ví dụ `status:"approved"` trước đây có nghĩa **đã được duyệt nội bộ**, nay được dùng với nghĩa **đã thanh toán xong**. Client vẫn parse được, SDK không báo lỗi, nhưng hệ thống có thể gửi hàng sai.

**Đừng tái sử dụng enum code cũ cho một ngữ nghĩa khác.** Hãy tạo mã rõ hơn, thêm field trạng thái riêng hoặc version contract có kế hoạch migration.

## 7. Unknown-value strategy cho consumer

### 7.1. Phải xác định hành vi khi gặp enum mới

Một policy thực dụng:

| Nhóm field | Khi gặp unknown | Tại sao? |
| --- | --- | --- |
| **Mã hiển thị không quyết định nghiệp vụ** | Hiển thị nhãn trung tính, giữ raw code, telemetry | Có thể tiếp tục trải nghiệm |
| **Trạng thái payment/refund** | Không coi là success/failure, tra cứu/đối soát | Tránh double charge hoặc giao hàng sai |
| **Trạng thái quyền/identity** | Từ chối quyết định cần quyền đến khi có kết luận đáng tin | Không fail-open |
| **Loại sự kiện không biết** | Quarantine/dead-letter hoặc lưu raw event có kiểm soát rồi nâng cấp | Không làm side effect mù |
| **Lý do lỗi mở rộng** | Dựa HTTP status/category để xử lý an toàn, không parse error prose | Không crash khi gặp mã mới |
| **Giá trị input từ caller** | Reject nếu ngoài contract/capability | Không tự diễn giải thành hành động khác |

Chính sách **tolerant reader** không có nghĩa **bỏ qua mọi unknown rồi tiếp tục như thành công**. Tolerance phải giữ được bất biến nghiệp vụ.

### 7.2. Giữ raw value để điều tra

Ví dụ:

~~~json
{
  "known":false,
  "rawStatus":"awaiting_review",
  "safeDisplayStatus":"processing",
  "actionsEnabled":[]
}
~~~

Đây là **mô hình nội bộ client**, không phải body server chuẩn. Nếu dùng `safeDisplayStatus` phải đảm bảo đó chỉ là **nhãn UI**, không làm client cho phép thao tác dành cho `processing` mà chưa xác minh.

### 7.3. Không nuốt im lặng unknown values

Nếu client chỉ:

~~~text
if unknown: return
~~~

thì producer có thể rollout enum mới nhưng không biết bao nhiêu consumer đã bỏ qua. Cần telemetry:

- Tên field và raw code (nếu không nhạy cảm).
- Tên API/event schema version.
- Client/SDK version.
- Tỷ lệ unknown per version.
- Ảnh hưởng tới user/workflow.

Không log token, PII hoặc toàn bộ payload chỉ để biết enum mới.

## 8. Tách state enum khỏi action permission

Một anti-pattern là suy quyền trực tiếp từ một enum trạng thái:

~~~text
if status != "cancelled":
    allowShipment()
~~~

Khi server thêm `awaiting_review`, client vô tình cho ship hàng dù trạng thái này phải chặn.

Hướng tốt hơn:

- Server tiếp tục **thực thi authorization/business validation** ở endpoint thay đổi trạng thái.
- Nếu cần, server trả **allowedActions** để UI hiển thị hướng dẫn, nhưng vẫn phải kiểm tra quyền khi client thực hiện.
- Client dùng allowlist rõ cho hành động nguy hiểm, không dùng logic “không phải failed tức là success”.

Ví dụ:

~~~json
{
  "id":"ORD-81",
  "status":"awaiting_review",
  "allowedActions":["view","contact_support"]
}
~~~

`allowedActions` phải được tính theo caller và policy tin cậy; không được coi mảng từ response cache cũ như một **giấy phép bất biến** cho request ghi sau đó.

## 9. Default: hành vi của runtime khác annotation trong schema

**Giá trị mặc định** trả lời câu hỏi: *nếu field không được cung cấp, hệ thống dùng giá trị nào?* Nhưng phải phân biệt ít nhất ba tầng:

1. **Schema/documentation default:** giá trị ghi trong OpenAPI/JSON Schema.
2. **Runtime/request normalization default:** giá trị server thực sự dùng khi field bị bỏ qua.
3. **Persisted/read default:** giá trị khi database có bản ghi cũ hoặc khi response được serialize.

### 9.1. JSON Schema `default` không tự thêm field

~~~json
{
  "type":"object",
  "properties":{
    "notifyCustomer":{
      "type":"boolean",
      "default":true
    }
  }
}
~~~

Trong JSON Schema, `default` là **annotation**, không phải keyword validation bắt buộc biến:

~~~json
{}
~~~

thành:

~~~json
{"notifyCustomer":true}
~~~

Một số framework có chế độ tự áp default khi parse request, một số không. **Chỉ ghi `default` trong schema không bảo đảm behavior của server.** OpenAPI mô tả contract; việc áp giá trị mặc định phải được triển khai và kiểm thử trong runtime.

### 9.2. Default trên request và response có thể khác

Ví dụ:

~~~text
Request omits "notifyCustomer"
Server interprets omitted value as true
Database stores notifyCustomer=true
Response serializes notifyCustomer=true
~~~

Một server khác có thể **không lưu field**, nhưng khi đọc response mới tính default. Hai cách có thể trả cùng response lúc đầu nhưng khác nhau khi default thay đổi trong tương lai.

### 9.3. Default không phải mẹo để lấp dữ liệu sai

Nếu trường thiếu vì một producer lỗi, tự chèn default có thể **che lỗi tích hợp**. Với field quan trọng như currency, tenant, authorization level, payment instruction, nên cân nhắc yêu cầu **explicit value** thay vì cho default ngầm dễ gây sai giao dịch.

## 10. Đổi default có thể phá client dù schema không đổi

Giả sử API tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"productId":"BOOK-42","quantity":2}
~~~

Contract cũ:

~~~text
notifyCustomer omitted -> true
~~~

Contract mới:

~~~text
notifyCustomer omitted -> false
~~~

Client cũ vẫn gửi **đúng JSON cũ**. Server mới chấp nhận request nhưng **không gửi thông báo nữa**, trái kỳ vọng dựa trên hành vi đã công bố.

### 10.1. Tại sao khó phát hiện bằng schema diff?

Trước và sau đều có thể:

~~~json
{"notifyCustomer":{"type":"boolean"}}
~~~

Field vẫn optional, không đổi type, không đổi path. Nhưng **semantics khi omitted** thay đổi.

Nếu chỉ diff cấu trúc JSON và không kiểm tra **default behavior**, hệ thống sẽ bỏ sót breaking change.

### 10.2. Ba cách thay đổi an toàn hơn

**Cách A — giữ default cũ và cho client opt-in:**

~~~json
{"productId":"BOOK-42","quantity":2,"notifyCustomer":false}
~~~

Client mới chủ động gửi false; client cũ vẫn hưởng default true.

**Cách B — tạo field/operation rõ nghĩa:**

~~~json
{"notificationPreference":"do_not_notify"}
~~~

Thiết kế mới cần chính sách tương thích khi field cũ còn tồn tại và không nên chấp nhận đồng thời hai field mâu thuẫn mà không có quy tắc.

**Cách C — version mới hoặc capability rollout:** nếu thay đổi default là bắt buộc cho nghiệp vụ, phát contract mới và chuyển consumer có kiểm soát.

### 10.3. Không đổi default theo rollout ngầm cho cùng contract

Nếu 20% server áp mặc định true còn 80% áp false, cùng request có thể tạo kết quả khác nhau theo replica. Cần:

- Chốt version/capability/policy theo tenant hoặc client.
- Đảm bảo request routing không khiến một ý định retry nhận nghĩa khác.
- Theo dõi khách hàng nào phụ thuộc default cũ.
- Chỉ cutover khi điều kiện tương thích đạt.

## 11. Default theo ngữ cảnh: môi trường, phiên bản và dữ liệu cũ

### 11.1. Application default khác database default

Một ứng dụng có thể có:

~~~text
API default = true
DB column default = false
~~~

Nếu code ghi record mà không cung cấp column, DB có thể lưu false dù API contract hứa true. Hoặc ORM chèn null khiến database default không được áp dụng.

**Cần kiểm thử end-to-end từ request qua model, ORM, DB tới response**, không chỉ unit test của controller.

### 11.2. Default trên bản ghi lịch sử

Giả sử năm trước bản ghi lưu:

~~~json
{"id":"CUS-81"}
~~~

Vì lúc ấy field `marketingOptIn` chưa tồn tại. Nếu hiện tại đọc bản ghi bằng logic:

~~~text
missing marketingOptIn => true
~~~

thì một lần triển khai có thể **tự động suy diễn khách hàng đã đồng ý marketing**, điều này đặc biệt nguy hiểm cho quyền riêng tư và tính hợp lệ của consent.

Không gán default ngầm một cách dễ dãi cho:

- Consent hoặc quyền dữ liệu cá nhân.
- Phân quyền.
- Xác thực/mức tin cậy.
- Currency/đơn vị giao dịch.
- Quyết định tài chính hoặc trạng thái đã hoàn tất.

Khi dữ liệu cũ thiếu giá trị, cần mô hình **unknown/not_collected** hay migration có bằng chứng, không coi thiếu dữ liệu là đã đồng ý.

### 11.3. Default theo tenant/feature flag

Một số API có default khác nhau theo tenant hoặc chương trình rollout. Khi ấy default **không còn là hằng số đơn giản**. Contract cần giải thích:

- Giá trị được xác định theo policy nào.
- Có thể kiểm tra capability hiện tại ở đâu.
- Retry cùng operation có được giữ cùng policy version không.
- Có sự khác biệt giữa `omitted` và explicit `false` không.

Nếu behavior thay đổi âm thầm theo flag, client rất khó chẩn đoán. Với thao tác quan trọng, **bắt client gửi explicit intent** thường rõ hơn.

## 12. Missing, null, empty, false và zero là các trạng thái khác nhau

Trong JSON:

~~~json
{}
~~~

khác:

~~~json
{"comment":null}
~~~

khác:

~~~json
{"comment":""}
~~~

và các giá trị khác:

~~~json
{"tags":[],"notifyCustomer":false,"retryCount":0}
~~~

### 12.1. Bảng ý nghĩa có thể có

| Cách biểu diễn | Có field? | Kiểu | Ngữ nghĩa tiềm năng, phải do contract định nghĩa |
| --- | --- | --- | --- |
| **Omitted/missing** | Không | — | Không cung cấp, dùng default, giữ nguyên hoặc không áp dụng |
| **`null`** | Có | null | Chưa biết, chủ động xóa/clear, không áp dụng, hoặc không được phép tiết lộ |
| **`""`** | Có | string | Chuỗi rỗng có chủ đích |
| **`[]`** | Có | array | Danh sách trống; khác “không biết danh sách” |
| **`{}`** | Có | object | Object không có property; khác omitted |
| **`false`** | Có | boolean | Chủ động tắt |
| **`0`** | Có | number | Giá trị số không, không đồng nghĩa thiếu |

**Không tồn tại một ý nghĩa phổ quát của `null` hoặc omitted cho mọi endpoint.** Contract phải định nghĩa theo field và operation.

### 12.2. Vì sao `value || default` nguy hiểm?

Trong JavaScript:

~~~typescript
const notify = input.notifyCustomer || true;
~~~

Nếu input gửi `false`, biểu thức trên vẫn trả **true**. Cùng kiểu lỗi:

~~~typescript
const retryCount = input.retryCount || 3;
~~~

Nếu caller gửi `0` hợp lệ, server lại biến thành 3.

Để mặc định **chỉ khi nullish** trong JavaScript:

~~~typescript
const retryCount = input.retryCount ?? 3;
~~~

Tuy nhiên `??` coi **null và undefined** giống nhau. Nếu contract phân biệt **missing** và **explicit null**, cần kiểm tra presence:

~~~typescript
const hasField =
  Object.prototype.hasOwnProperty.call(input, "notifyCustomer");

if (!hasField) {
  // xử lý theo semantics của omitted
} else if (input.notifyCustomer === null) {
  // xử lý theo semantics của explicit null
} else {
  // xử lý boolean đã validate
}
~~~

**Không dùng truthiness như một hình thức validation ngầm.**

### 12.3. Null có thể có nhiều nghĩa, nhưng không được đổi nghĩa vô cớ

Ví dụ `deliveryDate:null` có thể được định nghĩa là:

- “Chưa xác định ngày giao hàng”.
- “Không có ngày giao vì đơn được nhận tại cửa hàng”.
- “Đã xóa lịch giao hàng”.
- “Ngày giao có tồn tại nhưng bị ẩn vì quyền hạn”.

Các nghĩa này **không thể dùng thay nhau**. Nếu một field phải truyền nhiều trạng thái, cân nhắc mô hình rõ hơn:

~~~json
{
  "deliverySchedule":{
    "state":"not_scheduled",
    "date":null
  }
}
~~~

Không biến `null` từ “unknown” thành “cancelled” trong cùng contract mà không có kế hoạch migration.

## 13. Response null và request null có thể có nghĩa khác nhau

### 13.1. Response: null là một trạng thái dữ liệu

~~~json
{
  "id":"ORD-81",
  "trackingNumber":null
}
~~~

Nếu contract quy định `trackingNumber:null` = “chưa có tracking number”, client có thể hiển thị “Chưa phát hành mã vận đơn”.

Nếu server mới đổi nghĩa thành “không được phép thấy tracking number”, UI cũ có thể **báo sai cho người dùng**. Đó là thay đổi ngữ nghĩa dù schema vẫn cho phép null.

### 13.2. Request POST: null có thể bị cấm

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"customerId":"CUS-81","deliveryAddress":null}
~~~

Server có thể:

- Từ chối vì `deliveryAddress` không được null.
- Chấp nhận null nếu là đơn nhận tại cửa hàng và có `fulfillmentMethod:"pickup"`.
- Bỏ qua trong một workflow riêng, **nếu contract nói rõ**.

**Không nên tự áp null thành “lấy địa chỉ mặc định” khi người gọi có thể đang cố xóa hoặc cố tình không cung cấp địa chỉ.**

### 13.3. Response omission có thể liên quan phân quyền

Nếu server chỉ trả:

~~~json
{"id":"CUS-81"}
~~~

do caller không có quyền đọc email, client không nên suy `email:null` hoặc `email:""`. Tốt hơn có thể:

- Quy định **field projection** theo scope.
- Không đưa field nếu không được phép.
- Gắn metadata/representation profile nếu consumer cần phân biệt.

Nhưng cơ chế này phải tránh làm lộ thông tin về field bị ẩn hoặc tạo các representation khó cache an toàn. **Thiếu field không luôn tương đương null**.

## 14. PUT, PATCH và POST có semantics omission khác nhau

### 14.1. PUT thường biểu diễn trạng thái mong muốn của resource

Ví dụ:

~~~http
PUT /v1/customer-preferences/CUS-81 HTTP/1.1
Content-Type: application/json

{
  "emailEnabled":false,
  "smsEnabled":true
}
~~~

Trong mô hình **full replacement**, bỏ `smsEnabled` ở một PUT mới có thể đồng nghĩa resource **không còn thuộc tính đó** hoặc bị đặt về giá trị theo contract. Không được mặc định PUT omitted = giữ nguyên như PATCH.

Tuy nhiên, các field **server-managed hoặc không được phép ghi** có thể có semantics riêng. API phải công bố rõ loại representation của PUT, các field bắt buộc và cách xử lý omitted.

### 14.2. PATCH thường mô tả thay đổi một phần, nhưng phải theo patch format

Một endpoint có thể định nghĩa:

~~~http
PATCH /v1/customer-preferences/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

Theo **JSON Merge Patch**, omitted property không được sửa; property có `null` mang nghĩa **xóa member** của target JSON object (đối với object member), không phải đặt literal null.

Một custom PATCH dùng `application/json` có thể có semantics khác. **Không suy từ HTTP method PATCH rằng null luôn là clear hoặc omitted luôn giữ nguyên** nếu chưa biết patch document format và contract.

### 14.3. POST command có thể định nghĩa default riêng

~~~http
POST /v1/notification-requests HTTP/1.1
Content-Type: application/json

{"orderId":"ORD-81"}
~~~

Với command POST này, omitted `channel` có thể mang nghĩa “server chọn kênh theo chính sách”. Nhưng nếu client gửi `channel:null`, server có thể từ chối để tránh hiểu sai “không gửi thông báo”.

**Cùng tên field trong POST/PUT/PATCH không nhất thiết có cùng omission/null semantics**, và tài liệu phải giải thích theo từng operation.

## 15. JSON Merge Patch và JSON Patch: null không giống nhau

### 15.1. JSON Merge Patch (`application/merge-patch+json`)

Target:

~~~json
{
  "displayName":"Lan",
  "nickname":"Moon",
  "notifications":{"email":true,"sms":true}
}
~~~

Patch:

~~~http
PATCH /v1/profiles/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "nickname":null,
  "notifications":{"sms":false}
}
~~~

Kết quả ở cấp JSON document:

~~~json
{
  "displayName":"Lan",
  "notifications":{"email":true,"sms":false}
}
~~~

Ở đây `nickname:null` yêu cầu **loại bỏ key nickname**, không phải lưu `"nickname":null`. Điều này làm JSON Merge Patch không phù hợp khi cần **phân biệt “đặt literal null” với “xóa member”** trong cùng field.

### 15.2. JSON Patch (`application/json-patch+json`)

Nếu thực sự cần đặt nickname thành literal null:

~~~http
PATCH /v1/profiles/CUS-81 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/nickname","value":null}
]
~~~

Với JSON Patch, `replace` có thể đặt giá trị null (nếu path tồn tại và schema nghiệp vụ cho phép). Nếu muốn xóa member:

~~~json
[
  {"op":"remove","path":"/nickname"}
]
~~~

Hai patch **khác ngữ nghĩa**. JSON Patch còn có `test` để kiểm tra điều kiện trước thay đổi; nên kết hợp ETag/`If-Match` hoặc concurrency control khi cần tránh lost update.

### 15.3. JSON Merge Patch và array

JSON Merge Patch không chỉnh riêng phần tử array theo path như JSON Patch: khi patch field array, nó thường **thay toàn bộ giá trị array**. Ví dụ:

~~~json
{"tags":[]}
~~~

có thể có nghĩa **thay tags bằng mảng rỗng**, không phải “bỏ qua field vì không có item”. Đừng gộp `[]` với `null` hoặc omitted.

### 15.4. Thay đổi format PATCH là thay đổi hợp đồng lớn

Nếu API v1 dùng custom PATCH:

~~~json
{"nickname":null}
~~~

với nghĩa “đặt nickname = null”, chuyển cùng endpoint sang JSON Merge Patch mà không đổi media type/contract sẽ làm request ấy trở thành “xóa property”. Dù request JSON giống hệt, **ngữ nghĩa update đã đổi**.

Khi cần thay, nên công bố media type, version/operation mới, migration guides và contract tests.

## 16. JSON Schema và OpenAPI: required, nullable, default là ba trục riêng

Một model API cần phân biệt:

1. **Có bắt buộc xuất hiện field không?** → `required`.
2. **Giá trị null có hợp lệ không?** → kiểu bao gồm `null` hay không.
3. **Nếu field bị bỏ qua, runtime làm gì?** → semantics mặc định do API mô tả và thực thi.

### 16.1. JSON Schema Draft 2020-12

~~~json
{
  "$schema":"https://json-schema.org/draft/2020-12/schema",
  "type":"object",
  "required":["id","status"],
  "properties":{
    "id":{"type":"string","minLength":1},
    "status":{
      "type":"string",
      "enum":["created","processing","completed","cancelled"]
    },
    "reviewReason":{
      "type":["string","null"],
      "minLength":1
    },
    "notifyCustomer":{
      "type":"boolean",
      "default":true
    }
  },
  "additionalProperties":false
}
~~~

Điều này nói:

- `id` và `status` là required.
- `reviewReason` có thể **vắng mặt**, là string không rỗng hoặc là null.
- `notifyCustomer` có thể vắng mặt hoặc là boolean; `default:true` chỉ là **annotation**, không bắt validator phải tự chèn.
- `additionalProperties:false` từ chối field không được liệt kê **nếu validator áp đúng schema**.

Nếu muốn `reviewReason` **luôn xuất hiện** nhưng chấp nhận null, thêm vào `required`:

~~~json
"required":["id","status","reviewReason"]
~~~

**Required ≠ non-null.** Đây là một nguồn lỗi khi sinh SDK và kiểm thử model.

### 16.2. So sánh bốn trường hợp

Giả sử field tên `reason`:

| Schema | Missing có hợp lệ? | `null` có hợp lệ? |
| --- | --- | --- |
| Không ở `required`, `type:"string"` | Có | Không |
| Không ở `required`, `type:["string","null"]` | Có | Có |
| Có trong `required`, `type:"string"` | Không | Không |
| Có trong `required`, `type:["string","null"]` | Không | Có |

**Một thay đổi từ optional non-null thành required nullable không phải “nới lỏng đơn giản”**: nó bắt các producer cũ vốn bỏ field phải bổ sung field.

### 16.3. OpenAPI 3.1

OpenAPI 3.1 dùng mô hình JSON Schema hiện đại, có thể biểu diễn null trực tiếp trong union type:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order representation
          content:
            application/json:
              schema:
                type: object
                required: [id, status, reviewReason]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [created, processing, completed, cancelled]
                  reviewReason:
                    type: [string, "null"]
                  notifyCustomer:
                    type: boolean
                    default: true
~~~

Trong ví dụ `reviewReason` **required nhưng nullable**. Trường `notifyCustomer` **optional và có default annotation**. Việc server thực sự trả field này hay áp giá trị mặc định ra sao phải được quy định thêm.

### 16.4. OpenAPI 3.0 khác về biểu diễn nullable

Trong OpenAPI 3.0, có cách biểu diễn:

~~~yaml
reviewReason:
  type: string
  nullable: true
~~~

OpenAPI 3.1 dùng ngôn ngữ JSON Schema với kiểu union cho null. **Không copy `nullable:true` từ tài liệu 3.0 sang 3.1 và mặc định mọi validator/code generator sẽ hiểu giống nhau**; cần xác minh công cụ và dialect.

### 16.5. Enum có null

Trong JSON Schema 2020-12:

~~~json
{
  "type":["string","null"],
  "enum":["created","processing",null]
}
~~~

Nếu thêm `null` vào `type` nhưng không thêm vào tập `enum`, ràng buộc `enum` vẫn giới hạn những giá trị hợp lệ. Đừng chỉ sửa nullable flag rồi nghĩ null đã được enum chấp nhận trong mọi schema.

## 17. Bảng đánh giá tương thích theo từng loại thay đổi

Không thể dùng một nhãn “breaking/non-breaking” cho mọi bối cảnh; bảng dưới nói về **rủi ro điển hình** khi chưa có cơ chế mở rộng đặc biệt.

| Thay đổi | Client cũ → server mới | Consumer cũ đọc response mới | Client mới → server cũ | Nhận xét |
| --- | --- | --- | --- | --- |
| **Server nhận thêm enum input** | Thường ổn | Không áp dụng trực tiếp | **Có thể lỗi** khi gửi giá trị mới | Cần rollout server trước |
| **Server trả thêm enum output** | Request vẫn có thể ổn | **Có rủi ro** với enum đóng | Không áp dụng trực tiếp | Cần consumer unknown handling |
| **Server ngừng nhận enum input cũ** | **Breaking** nếu client còn gửi | Không áp dụng | — | Không loại bỏ sớm |
| **Server ngừng phát output value cũ** | — | Có thể ảnh hưởng logic lịch sử/trạng thái | — | Đánh giá semantics |
| **Rename enum output** | — | **Breaking** với parser/switch cũ | — | Alias/version |
| **Đổi nghĩa enum giữ nguyên string** | Cú pháp có thể qua | **Breaking ngữ nghĩa** | Cú pháp có thể qua | Đặc biệt nguy hiểm |
| **Đổi request default khi omitted** | **Có rủi ro lớn** | — | Có thể khác theo version | Client cũ vẫn gửi thiếu field |
| **Thêm optional request field + default giữ behavior cũ** | Thường ổn | — | Client mới gửi field tới server cũ có thể lỗi | Tránh default đổi nghĩa |
| **Biến request field optional thành required** | **Breaking** với client bỏ field | — | — | Cần migration |
| **Cho request field nhận thêm null** | Thường không làm hỏng client cũ | — | Client mới gửi null bị từ chối ở server cũ | Phải định nghĩa nghĩa của null |
| **Không còn nhận null trên request** | **Breaking** nếu client dùng null | — | — | Cần quan sát usage |
| **Response trước không null nay có thể null** | — | **Có rủi ro** NPE/logic | — | Không xem là mở rộng vô hại |
| **Response trước luôn có field nay có thể omitted** | — | **Có rủi ro** | — | Phá required presence |
| **Response optional nay luôn present** | — | Thường ít rủi ro hơn, nhưng cần xét semantics | — | Có thể thay cách default của client |
| **Đổi nghĩa null** | Tùy operation | **Breaking ngữ nghĩa** | Tùy operation | Schema diff khó phát hiện |

### 17.1. Cần đánh giá cặp phiên bản cụ thể

Ví dụ “thêm optional request field” có thể trông an toàn cho client cũ, nhưng:

- Nếu server mới **bắt đầu ghi dữ liệu cá nhân** theo default mới, hành vi vẫn có thể phá contract.
- Nếu client mới gửi field ấy đến **server cũ có `additionalProperties:false`**, request có thể bị từ chối.
- Nếu server cũ **im lặng bỏ qua** field mới, client mới có thể tưởng thao tác đã được áp dụng, trong khi thật ra không có tác dụng.

**Chấp nhận JSON không đồng nghĩa đã thực thi đúng yêu cầu của client.**

## 18. Tương thích qua generated SDK, client validation và lưu trữ

### 18.1. Generated enum thường là closed type

Một SDK có thể sinh:

~~~java
enum OrderStatus {
    CREATED,
    PROCESSING,
    COMPLETED,
    CANCELLED
}
~~~

Khi server trả `"awaiting_review"`, kết quả phụ thuộc serializer/generator:

- Ném exception và không parse toàn response.
- Đặt enum field thành null.
- Map vào một constant `UNKNOWN` nếu được cấu hình.
- Giữ raw string khi SDK hỗ trợ extensible enums.

**Không giả định tất cả SDK đều chịu unknown.** Test phải dùng **chính phiên bản SDK đã phát hành**.

### 18.2. Map unknown thành null có thể làm mất thông tin

Nếu SDK gặp `"awaiting_review"` rồi trả:

~~~json
{"status":null}
~~~

consumer không còn biết:

- Producer thật sự gửi null.
- Field bị omitted.
- Producer gửi một string mới mà SDK không hiểu.

Đây là ba tình huống khác nhau. Với dữ liệu quan trọng, cân nhắc kiểu:

~~~text
ParsedStatus =
  Known(value)
  | Unknown(raw)
  | ExplicitNull
  | Missing
~~~

Không phải mọi field cần bốn nhánh; lựa chọn dựa trên contract. Nhưng đừng làm **mất presence và unknown information** nếu quyết định nghiệp vụ cần chúng.

### 18.3. Database constraints có thể chặn enum mới

Một ứng dụng đã hỗ trợ `awaiting_review` nhưng database còn check constraint:

~~~sql
CHECK (status IN ('created', 'processing', 'completed', 'cancelled'))
~~~

Request mới có thể qua API validation nhưng thất bại khi ghi. Cần migration DB trước khi writer bắt đầu dùng mã mới.

Tương tự, search index mapping, data warehouse enum dimension hoặc event consumer validation cũng cần mở rộng kịp thời.

### 18.4. Lịch sử dữ liệu không tự đổi theo schema mới

Sau khi field `notifyCustomer` có default mới, các bản ghi cũ có thể:

- Đã lưu explicit true.
- Không có field (legacy record).
- Lưu null.
- Có dữ liệu được backfill theo default cũ.

Một thay đổi logic đọc có thể làm các record cũ **đổi nghĩa mà không có migration**. Cần xác định data lineage và trạng thái presence trong storage.

## 19. Enum trong webhook, event và hàng đợi bất đồng bộ

Hệ thống event-driven có độ trễ và phiên bản phân tán lớn hơn request–response.

~~~mermaid
sequenceDiagram
    participant S as Order Service v2
    participant Q as Event Bus
    participant A as Warehouse Consumer v1
    participant B as Notification Consumer v1
    S->>Q: OrderStatusChanged(awaiting_review)
    Q->>A: Event mới
    Q->>B: Event mới
    Note over A,B: Hai consumer chưa chắc đã nâng cấp
~~~

### 19.1. Event enum mới có thể gây dead-letter hoặc xử lý sai

- Consumer có enum parser đóng có thể reject event và đưa vào DLQ.
- Consumer có default branch nguy hiểm có thể **gửi thông báo “đã hoàn tất”** khi thật ra đang review.
- Event đã publish có thể tồn tại trong log để replay **sau nhiều tháng**.

Do đó cần compatibility review với **consumer versions còn được hỗ trợ**, không chỉ server/web client hiện tại.

### 19.2. Default không nên thay nghĩa event lịch sử

Nếu event `OrderCreated` cũ thiếu `requiresReview` vì field chưa tồn tại, consumer mới không nên suy:

~~~text
missing requiresReview => false
~~~

nếu sự kiện cũ không cung cấp bằng chứng rằng review đã/không được thực hiện. Có thể cần `unknown` hoặc migration theo rule lịch sử.

### 19.3. Không nuốt unknown event type

Một consumer có thể:

- Quarantine/ghi DLQ với event ID.
- Bảo toàn payload đã sanitized theo quyền và retention.
- Cảnh báo schema version chưa hỗ trợ.
- Chỉ ACK khi có chính sách rõ cho unknown noncritical events.

Không mặc định **“không parse được thì ACK bỏ qua”** với sự kiện tài chính, bảo mật hoặc trạng thái cần tính đúng.

### 19.4. Schema registry không bảo đảm semantic compatibility

Registry có thể kiểm tra thêm field optional, loại type mismatch hoặc enum schema diff. Nhưng nó không tự biết:

- `reviewReason:null` đã đổi nghĩa.
- `completed` nay được định nghĩa là “đã yêu cầu provider” thay vì “provider xác nhận”.
- Consumer giao hàng khi gặp unknown.

**Semantic contract tests và workflow-level tests vẫn cần thiết.**

## 20. Khi nào phải dùng version mới, capability hoặc feature flag?

### 20.1. Không phải mọi thêm enum đều cần major API version

Nếu output enum ngay từ đầu được công bố là **extensible** và các consumer đã thực hiện unknown-safe handling, producer có thể thêm mã mới trong cùng API version theo quy trình rollout.

Nhưng nếu trước đây hợp đồng là enum đóng, hoặc giá trị mới làm thay đổi bất biến nghiệp vụ, cần **phối hợp client** và đôi khi phải tạo version mới.

### 20.2. Capability negotiation

Một client có thể gửi capability được công bố:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com
Accept: application/json
X-Client-Capabilities: order-status-awaiting-review
~~~

`X-Client-Capabilities` là **header giả định của bài học**, không phải HTTP standard. Server có thể:

- Chỉ phát enum mới khi client xác nhận hỗ trợ.
- Phát giá trị tương đương cũ qua compatibility adapter khi an toàn.
- Yêu cầu client nâng cấp nếu không thể biểu diễn đúng nghĩa.

**Không tin capability header để cấp quyền.** Đây chỉ là thông tin hỗ trợ biểu diễn/ngữ nghĩa; authorization phải được kiểm tra độc lập.

### 20.3. Version URI hoặc media type

Ví dụ:

~~~http
GET /v2/orders/ORD-81 HTTP/1.1
Accept: application/json
~~~

Phiên bản mới có thể quy định enum, default và null semantics rõ ràng. Một số API dùng version trong header/media type thay vì URI; cần chọn nhất quán theo hệ sinh thái.

Nhưng **tăng `/v2` không tự sửa consumer**. Cần migration guide, hỗ trợ song song, routing, monitoring và chính sách deprecation/sunset.

### 20.4. Field mới thay vì sửa nghĩa field cũ

Giả sử `reviewReason:null` trước nghĩa “không có review”; nay cần biểu thị “có nhưng không được phép xem”.

Thay vì đổi nghĩa null, cân nhắc:

~~~json
{
  "review":{
    "state":"restricted",
    "reasonAvailable":false
  }
}
~~~

hoặc một representation profile/version riêng.

**Field mới rõ nghĩa thường an toàn hơn âm thầm tái định nghĩa field cũ**, nhưng cũng phải xét response size, security và khả năng parser cũ bỏ qua unknown fields.

## 21. Expand → migrate → contract: quy trình thay enum an toàn

Một rollout tương thích có thể theo ba pha:

~~~mermaid
flowchart LR
    A["Expand<br/>Reader/DB/SDK nhận giá trị mới"] --> B["Migrate<br/>Writer bắt đầu phát dần"]
    B --> C["Contract<br/>Giảm hỗ trợ alias cũ khi an toàn"]
~~~

### 21.1. Pha A — Expand

Trước khi producer phát giá trị mới:

1. Cập nhật tài liệu và schema mô tả mã mới.
2. Nâng cấp **consumers**, đặc biệt parser đóng và logic action dựa trạng thái.
3. Bổ sung unknown-safe behavior cho các SDK phiên bản được hỗ trợ.
4. Mở rộng DB constraints, search index, stream schema/registry nếu cần.
5. Bổ sung telemetry theo enum và client version.
6. Test cùng **old/new combinations**.

Không phát `awaiting_review` cho toàn bộ traffic nếu chưa xác định client cũ có thể làm gì với nó.

### 21.2. Pha B — Migrate

Khi reader đủ khả năng:

1. Bật writer phát giá trị mới theo feature flag/canary.
2. Chọn một tập tenant/clients có khả năng hỗ trợ.
3. Quan sát unknown parse errors, 4xx validation, DLQ, business failures.
4. Nếu có fallback về mã cũ, xác minh mapping không phá bất biến.
5. Mở rộng từng phần và **có kill switch** nếu lỗi tăng.

**Đừng lấy việc log “client parse thành công” làm bằng chứng client ra quyết định đúng.** Cần theo dõi logic nghiệp vụ bị ảnh hưởng.

### 21.3. Pha C — Contract

Sau khi các consumer cũ đã hết phạm vi hỗ trợ:

- Ngừng nhận alias cũ theo chính sách deprecation.
- Loại code migration và constraint cũ nếu không cần.
- Giữ khả năng đọc **dữ liệu lịch sử** hoặc migrate dữ liệu bền vững.
- Cập nhật SDK, docs, tests và cảnh báo.

Nếu hệ thống có client offline hoặc event replay dài hạn, giai đoạn contract có thể **không thể đóng hoàn toàn trong thời gian ngắn**. Phải xét vòng đời dữ liệu, không chỉ thời điểm deploy.

### 21.4. Khi không thể map trạng thái mới về cũ

Ví dụ `fraud_hold` không được biểu diễn thành `processing` nếu client cũ sẽ tự động giao hàng trong trạng thái processing.

Lựa chọn:

- Không gửi response mới tới client không hỗ trợ, và cung cấp lỗi cập nhật rõ.
- Dùng một **safe compatibility representation** đã có trong contract nếu thực sự bảo toàn policy (ví dụ `action_required` khi có nghĩa phù hợp).
- Version endpoint và yêu cầu client update.

**Không hy sinh an toàn nghiệp vụ để giữ giao diện “không lỗi”.**

## 22. Thay default: rollout theo yêu cầu và giữ ý định

Đổi mặc định thường khó rollout hơn thêm field, vì **client cũ không gửi gì**.

### 22.1. Bước 1 — Đo phụ thuộc vào omitted field

Server có thể ghi telemetry an toàn:

~~~text
createOrder.notifyCustomer:
  explicit_true
  explicit_false
  omitted
  explicit_null
~~~

Không log full request chứa thông tin riêng tư. Theo dõi theo SDK/version/tenant category để biết bao nhiêu client đang dựa vào default cũ.

### 22.2. Bước 2 — Khuyến khích explicit intent

SDK mới nên gửi:

~~~json
{
  "productId":"BOOK-42",
  "quantity":2,
  "notifyCustomer":true
}
~~~

Nếu người dùng/tích hợp có ý định không gửi thông báo, gửi explicit false. **Không dùng default ngầm cho hành vi có hậu quả nghiệp vụ hoặc riêng tư nghiêm trọng**.

### 22.3. Bước 3 — Điều chỉnh có điều kiện

Có thể giữ default cũ cho clients phiên bản cũ hoặc trên `/v1`, và áp default mới trên contract/version mới.

Một request retry có `Idempotency-Key` nên gắn với **semantic fingerprint/operation policy** ở lần đầu. Nếu default thay đổi giữa hai attempts, không được biến retry thành **ý định nghiệp vụ khác**.

### 22.4. Bước 4 — Migration dữ liệu

Nếu field đã được lưu với missing/null/false:

- Phân loại nguồn tạo record.
- Quy định cách xác định giá trị cho bản cũ.
- Không backfill consent hoặc authorization bằng suy đoán nguy hiểm.
- Thử đọc lại dữ liệu lịch sử qua các phiên bản API.

### 22.5. Bước 5 — Contract/deprecation

Khi không còn client phụ thuộc default cũ trong phạm vi hỗ trợ, công bố hành vi mới kèm migration guide. Nếu không thể bảo đảm không có consumer cũ, **version contract** thường rõ ràng hơn thay đổi ngầm.

## 23. Đổi null semantics: migration cần bảo toàn presence

### 23.1. Phân biệt “không biết”, “không áp dụng”, “bị xóa” và “bị ẩn”

Một field `deliveryDate` có thể cần mô hình trạng thái tường minh:

~~~json
{
  "delivery":{
    "scheduleState":"not_applicable",
    "scheduledAt":null
  }
}
~~~

So với:

~~~json
{
  "delivery":{
    "scheduleState":"pending",
    "scheduledAt":null
  }
}
~~~

Cả hai cùng `scheduledAt:null` nhưng **ngữ nghĩa khác**; nếu client chỉ kiểm tra `null` sẽ mất thông tin.

### 23.2. Migrate từ field nullable sang tagged object

Giả sử v1:

~~~json
{"reviewReason":null}
~~~

v2:

~~~json
{
  "review":{
    "state":"not_required",
    "reason":null
  }
}
~~~

Lộ trình:

1. Thêm object mới **song song** với field v1 nếu có thể.
2. Populate theo nghĩa cũ được xác minh, không suy đoán dữ liệu mơ hồ.
3. Nâng cấp consumer đọc object mới.
4. Khi contract mới được dùng ổn định, giảm phụ thuộc field cũ.
5. Chỉ loại field cũ theo version/deprecation policy.

Nếu dữ liệu lịch sử không đủ để phân biệt “không yêu cầu” và “chưa thu thập”, cần biểu diễn `unknown` thay vì tự gán `not_required`.

### 23.3. Null và field-level authorization

Không nên dùng cùng `null` vừa có nghĩa “thực sự rỗng” vừa “caller không được phép xem” nếu consumer cần biết khác nhau. Mặt khác, việc trả thêm `reasonRedacted:true` có thể tiết lộ **sự tồn tại của thông tin nhạy cảm**; cần cân bằng theo privacy policy.

Có thể chọn response profile riêng với schema được công bố, **không lộ metadata nhạy cảm** cho caller không có quyền.

### 23.4. Truy vấn và dữ liệu lịch sử

Database có thể phân biệt:

~~~text
column NULL
missing JSON property
empty string
zero
false
~~~

ORM, serializer và database JSON operators có thể làm mất ranh giới nếu ép tất cả về một `null` của ngôn ngữ lập trình. Cần test từ DB đến JSON API response và ngược lại, kể cả **migration/backfill**.

## 24. Bảo mật: default hoặc unknown sai có thể mở quyền trái phép

### 24.1. Tránh default cho các trường quyền quan trọng

Đặc biệt nguy hiểm:

~~~json
{"accessLevel":null}
~~~

nếu server đổi nghĩa null từ `"deny"` thành `"inherit_admin_permissions"`.

Với các trường quyền, cần:

- Quy tắc rõ ràng, **fail closed** khi không xác định.
- Authorization nằm ở server, không dựa vào client enum.
- Validation nghiêm với input lạ.
- Audit policy decision và version.
- Test client cũ gửi missing/null và client mới gửi giá trị mới.

### 24.2. Default bảo vệ quyền riêng tư

Một field mới `shareProfile` được thêm vào request:

~~~json
{"shareProfile":true}
~~~

Nếu request cũ omitted, **không nên mặc định chia sẻ công khai** chỉ để tăng tính tiện lợi. Default mới có thể ảnh hưởng riêng tư của người dùng.

Nên dùng explicit consent/intent nơi thích hợp, và **không suy chấp thuận** từ bản ghi cũ thiếu field.

### 24.3. Enum mới cho phép hành động mới phải có authorization mới

Ví dụ server thêm:

~~~json
{"approvalMode":"override"}
~~~

Nếu client có quyền gửi `approvalMode:"standard"`, không có nghĩa tự động được quyền `override`. Server phải kiểm tra **scope, role và chính sách nghiệp vụ** cho enum mới.

### 24.4. Không dùng unknown fallback để vượt chính sách

Sai:

~~~text
if unknownApprovalMode:
    treatAsStandardAndProceed()
~~~

Nếu unknown vốn là mode đặc quyền, fallback này có thể cho phép hành động trái quy tắc hoặc bỏ qua kiểm soát. Hướng an toàn là **reject input không hiểu**.

### 24.5. Logs và telemetry phải giảm thiểu dữ liệu

Theo dõi unknown enum/default usage nên ghi:

- Operation type.
- Field name.
- Giá trị enum nếu không nhạy cảm.
- SDK version/capability.
- Validation/compatibility outcome.

Không log raw access token, toàn bộ payment body, customer PII hoặc nội dung tự do chỉ để điều tra schema evolution.

## 25. Cache, retry và idempotency khi semantics thay đổi

### 25.1. Cache có thể giữ representation enum cũ

Giả sử CDN đang cache:

~~~json
{"status":"processing"}
~~~

Server mới phát:

~~~json
{"status":"awaiting_review"}
~~~

Trong giai đoạn chuyển đổi, client có thể nhận **hai representation khác nhau** tùy tầng cache, TTL và region. Nếu thay đổi ảnh hưởng business logic, không chỉ kiểm tra deploy server: cần hiểu **cache key, TTL, purge và revalidation**.

Không nên phát mã mới cho client chưa hỗ trợ chỉ vì origin đã được nâng cấp.

### 25.2. Retry cùng ý định sau khi default thay đổi

Ví dụ request:

~~~http
POST /v1/notification-requests HTTP/1.1
Idempotency-Key: notification-ORD-81
Content-Type: application/json

{"orderId":"ORD-81"}
~~~

Lần đầu server v1 hiểu omitted `notifyCustomer` = true. Response mất. Client retry đến server v2 hiểu omitted = false.

Nếu server v2 **tạo thêm operation mới** với nghĩa khác, idempotency bị phá về **ý định nghiệp vụ**.

Cần:

- Store operation ID và kết quả normalized intent của lần đầu.
- Sử dụng cùng idempotency scope trên mọi phiên bản server.
- Không thay fingerprint/default semantics giữa những attempts của cùng operation đã claim.
- Nếu operation đang unknown, đối soát thay vì biến retry thành ý định mới.

### 25.3. Event replay sau khi đổi default

Consumer mới đọc một event cũ thiếu field `notifyCustomer`. Nếu dùng default **mới nhất** để diễn giải lịch sử, nó có thể làm sai audit/notification. Có thể cần:

- Event schema version.
- Producer version hoặc effective policy version.
- Explicit normalized value tại lúc event được tạo.

**Một bản ghi lịch sử phải được diễn giải theo semantics tại thời điểm nó được tạo, trừ khi có migration được định nghĩa rõ.**

### 25.4. ETag và cập nhật đồng thời

Khi client sửa resource và server đã đổi null semantics, một request PATCH retry có thể không còn biểu diễn cùng ý định như lúc đầu. Nên:

- Dùng media type/contract version rõ.
- Dùng `If-Match` khi update yêu cầu optimistic concurrency.
- Dùng idempotency/operation ID cho side effect khó đảo ngược.
- Không “thử lại bằng default mới” sau timeout khi kết quả trước chưa rõ.

ETag giúp kiểm soát version resource, nhưng **không tự giải quyết thay đổi nghĩa của null**.

## 26. Một case study đầy đủ: Order API tiến hóa qua ba lần thay đổi

### 26.1. Hợp đồng ban đầu v1

Order API có:

~~~json
{
  "id":"ORD-81",
  "status":"processing",
  "deliveryNote":null,
  "notificationsEnabled":true
}
~~~

Quy tắc:

| Field | Contract v1 |
| --- | --- |
| `status` | Enum đóng: `created/processing/completed/cancelled` |
| `deliveryNote` | Required nullable; `null` nghĩa “chưa có ghi chú” |
| `notificationsEnabled` | Có thể omitted trong create request; mặc định **true** |

Các consumer:

- Mobile App v1 parse status bằng enum đóng.
- Warehouse v1 giao hàng khi status = processing.
- Reporting v1 đọc event lịch sử, suy missing notification flag là true.
- Admin Web v1 dùng JSON Merge Patch để xóa deliveryNote bằng null.

### 26.2. Yêu cầu nghiệp vụ mới

Nhóm sản phẩm muốn:

1. Thêm `awaiting_review` trước khi đơn được giao.
2. Mặc định **không gửi thông báo** cho một chương trình thử nghiệm mới.
3. Phân biệt ghi chú **chưa có** và ghi chú **bị ẩn** vì quyền riêng tư.

Thay đổi vội vàng:

~~~json
{
  "id":"ORD-81",
  "status":"awaiting_review",
  "deliveryNote":null,
  "notificationsEnabled":false
}
~~~

Có ba rủi ro:

- Mobile v1 gặp unknown enum và có thể crash.
- Create request cũ bỏ `notificationsEnabled` bây giờ ra quyết định khác.
- `deliveryNote:null` vừa có thể nghĩa “chưa có”, vừa “bị ẩn”, khiến consumer suy sai.

### 26.3. Thiết kế migration

**Bước A — Mở khả năng đọc:**

- Mobile/warehouse cập nhật parser, unknown → không cho giao hàng.
- Backend authorization luôn kiểm tra state hợp lệ trước hành động ship.
- Reporting hỗ trợ event versions.
- Schema/data store chấp nhận trạng thái mới, nhưng writer chưa phát đại trà.

**Bước B — Giữ default cũ trên v1:**

- `POST /v1/orders` omitted notifications vẫn có default true.
- Client tham gia thử nghiệm gửi explicit false hoặc dùng v2/capability contract.
- Operation record lưu normalized intent để retry không đổi nghĩa.

**Bước C — Biểu diễn note rõ nghĩa:**

~~~json
{
  "deliveryNoteInfo":{
    "availability":"redacted"
  }
}
~~~

hoặc một tagged model phù hợp với quyền được phép biết, thay vì tái định nghĩa `deliveryNote:null`.

**Bước D — Canary producer:**

- Phát `awaiting_review` cho client/tenant đã nâng cấp.
- Theo dõi parse errors, actions blocked, queue/DLQ và compatibility metrics.
- Không map trạng thái này thành `processing` nếu sẽ làm warehouse tự động giao hàng.

**Bước E — Version và contract:**

- Công bố v2 schema/default/null semantics rõ ràng.
- Giữ v1 theo chính sách support, deprecate có thời hạn.
- Đối soát dữ liệu lịch sử trước khi bỏ field cũ.

### 26.4. Ví dụ response v2

~~~http
GET /v2/orders/ORD-81 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"ORD-81",
  "status":"awaiting_review",
  "deliveryNoteInfo":{
    "availability":"redacted"
  },
  "notificationsEnabled":false,
  "allowedActions":["view","contact_support"]
}
~~~

Đây là **mẫu minh họa**; field `availability:"redacted"` chỉ phù hợp nếu chính sách privacy cho phép tiết lộ rằng nội dung đã bị ẩn. Nếu sự tồn tại của ghi chú cũng nhạy cảm, representation phải được thiết kế khác.

### 26.5. Kiểm thử kết quả nghiệp vụ

Những assertion quan trọng:

~~~text
old client + old request -> new server v1:
  effective notificationsEnabled stays true

new status awaiting_review -> warehouse old/compat mode:
  does NOT ship without authorization and known state

same idempotency key retried after rollout:
  returns same operation / same normalized intent

deliveryNote omitted vs explicit null vs redacted:
  follows documented version semantics

historical event without notificationsEnabled:
  interpreted with historical policy/version, not arbitrary current default
~~~

Đây là **pseudocode tiêu chí**, không phải mã test cụ thể. Mục tiêu là kiểm chứng **hành vi và bất biến**, không chỉ phản hồi `200 OK`.

## 27. Ma trận contract testing cho enum, default và null

Kiểm thử tương thích phải chạy **nhiều cặp phiên bản**, nhiều loại caller và cả đường xử lý bất đồng bộ. Chỉ chạy unit test cho server mới không đủ.

### 27.1. Kết hợp phiên bản

| Client/consumer | Server/producer | Điều phải kiểm tra |
| --- | --- | --- |
| **v1** | **v1** | Baseline giữ nguyên |
| **v1** | **v2** | Request cũ còn đúng nghĩa; response mới không phá client cũ |
| **v2** | **v1** | Client mới không vô tình gửi enum/field mà server cũ không hiểu |
| **v2** | **v2** | Chức năng mới hoạt động đúng |
| **SDK v1** | **Response v2** | Deserialization và unknown-value behavior |
| **Webhook consumer v1** | **Event v2** | Không bỏ/gây tác dụng phụ sai với enum mới |
| **Consumer v2** | **Stored event v1** | Dữ liệu cũ thiếu field không bị áp default sai |

Nên dùng **consumer-driven contract tests** khi có nhiều consumer độc lập, kết hợp các kiểm thử ở producer và end-to-end.

### 27.2. Test cases cho enum

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Server thêm `awaiting_review` ở output | Client cũ không crash hoặc không thực hiện hành động sai |
| Generated SDK gặp enum mới | Cách deserialize phù hợp contract, nếu không thì đánh dấu breaking |
| Enum input cũ trên server mới | Vẫn được chấp nhận và giữ nghĩa |
| Enum input mới trên server cũ | Được phát hiện/định tuyến theo capability, không lén bỏ qua |
| Cùng enum code nhưng nghĩa bị đổi | Semantic test phát hiện vi phạm, dù schema diff không báo |
| Server từ chối enum input unknown | Có 400/422 và error code ổn định theo contract |
| Consumer nhận unknown payment state | Không tự coi succeeded/failed; có đối soát |
| Consumer nhận unknown auth mode | Không fail-open |
| Rename output enum | Kiểm tra alias/version và migration |
| Mở rộng enum trong DB constraint | Storage thực sự nhận giá trị mới |
| Webhook replay event có enum cũ | Consumer mới xử lý historical schema đúng |
| Unknown enum telemetry | Có client/version, không rò token/PII |

### 27.3. Test cases cho default

| Input | Default v1 | Desired behavior v2 | Phải kiểm thử |
| --- | --- | --- | --- |
| Omitted `notifyCustomer` | true | Muốn đổi false | Client v1 vẫn nhận hành vi cũ nếu contract v1 còn hỗ trợ |
| Explicit `true` | true | true | Không bị thay bởi default |
| Explicit `false` | false | false | Không bị truthiness biến thành true |
| Explicit `null` | Tùy contract | Tùy contract | Không tự coi là omitted nếu semantics phân biệt |
| Bản ghi lịch sử missing field | Policy lịch sử | Không suy ngẫu nhiên theo default mới | Migration/reader version đúng |
| Retry cùng operation sau rollout | Normalized intent cũ | Cùng operation | Không đổi ý định do default mới |

Đối với mỗi case, kiểm thử cả **HTTP request, normalized model, persisted state, response và event**. Nếu chỉ test controller áp default, có thể bỏ sót ORM hoặc serializer chèn lại giá trị khác.

### 27.4. Test cases cho null và presence

| Trường hợp | Kết quả cần kiểm tra |
| --- | --- |
| Missing optional field | Theo omission semantics đã công bố |
| Explicit null cho non-nullable field | Validation error, không silently coerce |
| Explicit null cho nullable field | Được chấp nhận đúng nghĩa |
| Empty string/array/object | Không bị nhầm với null/missing |
| `false` và `0` | Không bị đổi bởi falsy-default bug |
| Required nullable field omitted | Schema/runtime từ chối theo contract |
| Optional non-null field gửi null | Bị từ chối nếu type không cho null |
| Merge Patch null | Remove member theo JSON Merge Patch semantics |
| JSON Patch replace null | Set literal null khi schema cho phép |
| JSON Patch remove | Xóa member theo path được chỉ định |
| PUT omission | Full-replacement semantics được giữ đúng |
| GET response null ↔ omitted | Consumer không suy đồng nghĩa nếu contract phân biệt |
| Unauthorized field bị ẩn | Không để default thay thế thành dữ liệu giả hoặc lộ thông tin |

### 27.5. Kiểm thử có chủ đích gây lỗi trong rollout

Một kịch bản:

~~~text
Given server instances v1 and v2 share a deployment
and an old client omits notifyCustomer

When the old client retries the same operation using the same key
and traffic reaches different server versions

Then:
    server keeps the original normalized business intent
    no second notification operation is created
    no silent change from true to false occurs
    result is discoverable by operation ID
~~~

Kịch bản khác:

~~~text
Given Order status v2 adds awaiting_review
and a warehouse consumer supports only v1 values

When a message with awaiting_review arrives

Then:
    warehouse does not ship automatically
    message follows documented compatibility/quarantine policy
    telemetry identifies consumer version and unknown code
~~~

Những assertion này kiểm tra **đúng hành vi nghiệp vụ**, không chỉ parser có trả lỗi hay không.

## 28. Sai lầm thường gặp khi tiến hóa hợp đồng

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| “Thêm output enum luôn backward compatible” | Client enum đóng crash hoặc xử lý sai | Kiểm thử old consumer với new producer |
| “Enum là string nên thêm giá trị chắc chắn an toàn” | Parser có schema validation/generator đóng | Xác định extensible hay closed contract |
| Unknown status tự map thành completed | Giao hàng/thanh toán sai | Fail safe, tra cứu và reconciliation |
| Unknown input được silently map sang giá trị gần nhất | Tác dụng nghiệp vụ bị đổi | Reject input không hỗ trợ |
| Đổi nghĩa enum nhưng giữ nguyên string | Schema pass, semantics hỏng | Mã/field/version mới |
| Rename enum mà không hỗ trợ alias hoặc v2 | Client cũ không parse được | Expand–migrate–contract |
| Chỉ cập nhật OpenAPI, quên DB constraint | Server runtime ghi thất bại | Migration storage/SDK/index |
| Default đổi từ true sang false mà không đổi contract | Client cũ có hành vi khác dù không đổi request | Opt-in explicit hoặc version |
| Tưởng JSON Schema default tự ghi vào object | Schema và runtime khác nhau | Triển khai/test normalization rõ |
| Đồng nhất default của DB, ORM và API | Dữ liệu lưu khác dữ liệu trả | Test qua toàn bộ stack |
| Dùng `value || default` cho boolean/number | False/0 bị thay thế | Presence hoặc nullish semantics đúng |
| Đồng nhất missing và null | Không phân biệt giữ nguyên/clear/unknown | Schema và operation semantics rõ |
| Chuyển JSON Merge Patch sang “null = literal null” | Thay đổi ngầm patch contract | Media type/version, JSON Patch nếu cần |
| Thêm `nullable:true` của OAS 3.0 vào OAS 3.1 mà không kiểm tra | Toolchain hiểu khác | Dùng kiểu/schema theo phiên bản |
| Tin `required` nghĩa non-null | Type/presence validate sai | Kiểm tra required riêng nullable |
| Response non-null chuyển thành null | Client NPE hoặc logic sai | Compatibility test |
| Omitted consent được default thành true | Vi phạm privacy/ý định người dùng | Explicit consent/unknown |
| Coi cache/queue không có bản enum cũ | Consumer vẫn thấy mixed versions | Xử lý retention, replay, caches |
| Feature flag bật trên writer trước reader | Client cũ gặp dữ liệu không hiểu | Expand reader trước |
| Chỉ test client mới với server mới | Bỏ sót deploy hỗn hợp | Ma trận v1/v2 hai chiều |
| Parse thành công là đủ | Quyết định nghiệp vụ vẫn sai | Behavioral invariants và canary |
| Dùng enum mới làm quyền admin mà không đổi authz | Leo thang quyền | Kiểm tra action/scope riêng |

## 29. Bài tập tình huống có gợi ý lời giải

### Bài 1 — Thêm trạng thái chờ kiểm tra

Server đang phát `pending/succeeded/failed`, nay thêm `manual_review`. Client cũ dùng `status !== "failed"` để cho phép giao hàng. Có tương thích không?

**Gợi ý:** Không an toàn. Giá trị mới sẽ vượt qua điều kiện và có thể giao hàng sai. Client cần allowlist status được phép giao và server phải kiểm tra quyền/trạng thái khi thực hiện.

### Bài 2 — Đầu vào và đầu ra

Server mới nhận thêm `refundReason:"courtesy"` nhưng chưa phát giá trị ấy trong bất kỳ response nào. Client cũ có bị phá chỉ vì server chấp nhận thêm input không?

**Gợi ý:** Thường không nếu input cũ vẫn giữ nguyên semantics. Nhưng client mới gửi `courtesy` vào server cũ có thể bị reject; cần capability/rollout.

### Bài 3 — Rename mã enum

API đổi `processing` thành `in_progress` ngay lập tức ở tất cả response. SDK v1 chỉ có `PROCESSING`. Điều gì xảy ra?

**Gợi ý:** SDK có thể ném lỗi hoặc map null; đây là output breaking change nếu contract cũ đóng. Cần version/adaptor hoặc nâng reader trước.

### Bài 4 — Unknown value và trạng thái payment

Client nhận `paymentStatus:"needs_reconciliation"` nhưng chỉ hiểu `succeeded/failed/pending`. Có nên coi đó là failed và retry thanh toán bằng key mới?

**Gợi ý:** Không. Có thể tiền đã được thu; phải giữ cùng operation, tra cứu/đối soát theo contract, không tự tạo charge thứ hai.

### Bài 5 — Default thay đổi mà request không đổi

Client gửi `{"orderId":"ORD-81"}`. Trước server tự gửi email; sau update server không gửi nữa. Có breaking change không?

**Gợi ý:** Có thể là breaking về hành vi nếu client dựa vào default cũ, dù body/schema không đổi.

### Bài 6 — JSON Schema default

Schema khai báo `"default":true` nhưng client gửi `{}`. Validator chuẩn có bắt buộc bổ sung `"notifyCustomer":true` không?

**Gợi ý:** Không. `default` là annotation, runtime muốn áp default phải triển khai/config và test rõ.

### Bài 7 — Giá trị false bị đổi thành true

Code `const enabled = input.enabled || true` nhận `{"enabled":false}`. Giá trị thực tế là gì, cần sửa ra sao?

**Gợi ý:** Trả true do false là falsy. Dùng presence check hoặc `??` nếu contract coi nullish là omitted.

### Bài 8 — Missing và null

PATCH theo JSON Merge Patch có body `{"nickname":null}`. Nó có nghĩa lưu literal null trong target không?

**Gợi ý:** Không; với object member, null trong JSON Merge Patch có nghĩa xóa member. Muốn set literal null có thể dùng JSON Patch replace theo schema.

### Bài 9 — Required nullable

Schema có `required:["reviewReason"]` và `reviewReason.type:["string","null"]`. Body `{}` có hợp lệ không? Body `{"reviewReason":null}` thì sao?

**Gợi ý:** Body rỗng không hợp lệ vì thiếu field; body với explicit null hợp lệ theo hai ràng buộc đó.

### Bài 10 — Response bỏ field

Server trước luôn trả `"trackingNumber":null` khi chưa có mã, nay bỏ hẳn `trackingNumber`. Client v1 luôn truy cập field này. Đây có thể là breaking change không?

**Gợi ý:** Có, nếu client/contract yêu cầu presence. Omitted không mặc định tương đương null.

### Bài 11 — Consent lịch sử

Database chứa bản ghi khách hàng cũ không có field `marketingConsent`. Server mới mặc định true. Vấn đề ở đâu?

**Gợi ý:** Không có bằng chứng người dùng đồng ý; có nguy cơ vi phạm privacy. Dùng trạng thái not_collected/unknown và quy trình consent riêng.

### Bài 12 — Event cũ gặp consumer mới

Consumer v2 đọc lại sự kiện v1 thiếu `notifyCustomer`. Có nên dùng mặc định v2 vừa thay đổi để mô phỏng quyết định ở thời điểm cũ không?

**Gợi ý:** Không. Cần event schema/policy version hoặc normalized value lịch sử để tránh diễn giải lại sai.

### Bài 13 — Đổi null nghĩa mới

Trong response v1, `riskReason:null` nghĩa “không có rủi ro”; v2 nó còn nghĩa “rủi ro bị ẩn”. Có thể giữ cùng field mà không thay contract không?

**Gợi ý:** Không nên. Mơ hồ ngữ nghĩa; dùng tagged representation/field khác hoặc version, bảo đảm không tiết lộ dữ liệu nhạy cảm.

### Bài 14 — Thêm enum vào database

Application v2 hỗ trợ `awaiting_review` nhưng DB constraint vẫn cho bốn status cũ. Unit test API pass nhưng production lỗi. Vì sao?

**Gợi ý:** DB schema cũng là một phần của hệ thống contract. Cần expand constraint/migrate storage trước khi writer bắt đầu phát giá trị mới.

### Bài 15 — Request mới tới server cũ

Server v2 đã hỗ trợ field `notificationPreference`, nhưng một số node v1 chưa deploy. Client v2 gửi field mới đồng loạt. Có thể có vấn đề gì?

**Gợi ý:** Server v1 có thể reject unknown property hoặc lặng lẽ bỏ qua, dẫn tới hành vi không đúng yêu cầu. Rollout server reader trước, dùng capability hoặc routing có kiểm soát.

### Bài 16 — Kiểm thử chỉ so sánh JSON

QA xác nhận `GET` trả đúng schema ở cả v1/v2 nhưng không test workflow giao hàng. Có đủ để tuyên bố enum mới tương thích không?

**Gợi ý:** Không. Cần behavioral contract test: client cũ không ship khi gặp unknown, business invariants và consumer-specific logic.

### Bài 17 — PATCH array rỗng

Client gửi Merge Patch `{"tags":[]}`. Có nên coi giống omitted `tags` không?

**Gợi ý:** Không. Array rỗng là giá trị tường minh và thường thay toàn bộ tags thành mảng rỗng; omitted không thay member.

### Bài 18 — Rollout bằng alias

Server hỗ trợ cả `processing` và `in_progress` input, nhưng trong output v1 luôn phát `processing`. Đây có thể là chiến lược tương thích hợp lý không?

**Gợi ý:** Có, nếu hai mã thật sự cùng ngữ nghĩa, server chuẩn hóa nội bộ và có kế hoạch deprecation rõ. Không dùng alias nếu ngữ nghĩa mới khác.

## 30. Checklist trước khi đổi enum, default hoặc null semantics

- [ ] Đã xác định **producer/consumer** cho request, response, webhook và event.
- [ ] Có ma trận **old client → new server** và **new client → old server**; không chỉ test v2/v2.
- [ ] Biết enum là **closed** hay **extensible** theo contract đã công bố.
- [ ] Đã kiểm tra generated SDK/parser của các phiên bản consumer còn hỗ trợ.
- [ ] Khi producer thêm enum output, consumer có **unknown-safe behavior** và telemetry phù hợp.
- [ ] Unknown value không tự biến thành **success, failed hoặc quyền được phép** nếu chưa có bằng chứng.
- [ ] Server **không silently accept** enum input lạ làm một hành động khác.
- [ ] Không đổi nghĩa mã enum đã phát hành mà thiếu migration/version.
- [ ] Rename/remove/merge/split enum có mapping an toàn và xử lý dữ liệu lịch sử.
- [ ] Có xem xét DB constraints, search indexes, analytics, webhook receivers và DLQ.
- [ ] Default được định nghĩa **theo operation** và được thực thi/kiểm thử trong runtime, không chỉ ghi `default` vào schema.
- [ ] Thay đổi default của optional request field được xem là **thay đổi hành vi tiềm ẩn**, kể cả schema không đổi.
- [ ] Client cũ omitted field vẫn nhận semantics phù hợp trong contract còn hỗ trợ.
- [ ] Consent, quyền, payment, currency và dữ liệu bảo mật không có default ngầm nguy hiểm.
- [ ] Phân biệt **missing, null, empty string, empty array, false, 0**.
- [ ] Không sử dụng truthiness fallback làm biến mất explicit false/0.
- [ ] JSON Schema `required` và nullable được kiểm tra riêng; `default` không được coi là auto-fill bắt buộc.
- [ ] OpenAPI 3.0/3.1 nullable syntax phù hợp với toolchain.
- [ ] Đã công bố null semantics cho từng field trên **POST, PUT, PATCH và response**.
- [ ] Với `application/merge-patch+json`, hiểu null = xóa member; với JSON Patch, phân biệt replace null và remove.
- [ ] Response trước non-null nay nullable, hoặc required nay omitted, đã được đánh giá rủi ro client.
- [ ] Có chiến lược **expand → migrate → contract**: reader/storage được chuẩn bị trước writer.
- [ ] Client mới không gửi feature chưa được server cũ hỗ trợ trong giai đoạn deploy hỗn hợp.
- [ ] Có version/capability/feature flag khi thay đổi không thể tương thích trong một contract.
- [ ] Capability không được dùng để thay thế **authentication/authorization**.
- [ ] Cache, operation retry, idempotency và event replay dùng đúng semantics/version.
- [ ] Có đo parse errors, unknown enum frequency, 4xx, DLQ, business errors trong canary.
- [ ] Đã có migration guide, deprecation policy và dữ liệu thử với **legacy records**.
- [ ] Đã chạy schema validation, consumer-driven contract tests và **behavioral end-to-end tests**.
- [ ] Không tuyên bố tương thích chỉ vì một JSON vẫn parse được hoặc OpenAPI diff không đổi.

---

**Ghi nhớ:** Trong hợp đồng API, **enum, giá trị mặc định và `null` đều mang ngữ nghĩa**, không chỉ là chi tiết cú pháp JSON. Thêm enum ở **response** có thể phá client cũ có parser hoặc logic đóng; thêm enum ở **request** có thể an toàn cho client cũ nhưng khiến client mới lỗi khi gặp server cũ. Đổi **default** có thể thay hành vi của cùng một request bị omitted, dù không có thay đổi schema. **Missing, null, empty, false và zero** phải được định nghĩa riêng; JSON Merge Patch dùng null để **xóa member**, còn JSON Patch có thể **đặt literal null**. Hãy tiến hóa hợp đồng theo **expand → migrate → contract**, test cả hai chiều phiên bản, bảo vệ quyền và bất biến nghiệp vụ, và chỉ coi thay đổi là tương thích khi **consumer cũ vẫn hiểu đúng hoặc từ chối an toàn** — không phải chỉ khi HTTP response còn hợp lệ về mặt cú pháp.
