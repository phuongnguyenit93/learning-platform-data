# API phục vụ sản phẩm, tự động hóa và tích hợp hệ thống

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**: một bên công bố khả năng và quy tắc sử dụng, bên còn lại gọi theo các quy tắc đó mà không cần biết toàn bộ cách triển khai bên trong. Cùng một API có thể phục vụ người dùng cuối trong sản phẩm, các công việc tự động và việc đồng bộ giữa những hệ thống độc lập. Tuy vậy, **mục đích sử dụng khác nhau sẽ dẫn đến những yêu cầu khác nhau về dữ liệu, thời gian phản hồi, bảo mật, lỗi và khả năng tương thích**.

Bài học thuộc chương **API như hợp đồng giao tiếp giữa các hệ thống**. Để hình dung xuyên suốt, giả sử một doanh nghiệp bán hàng có **dịch vụ kho** quản lý lượng hàng sẵn có và các yêu cầu giữ hàng. Ứng dụng mua sắm cần hiển thị tồn kho, một job nội bộ cần tổng hợp báo cáo, còn hệ thống ERP cần cập nhật biến động kho. Ba nhu cầu khác nhau đều có thể dùng năng lực do API kho công bố.

## 1. API là một năng lực được công bố qua hợp đồng

API (*Application Programming Interface*) là giao diện để một thành phần phần mềm sử dụng chức năng hoặc dữ liệu của thành phần khác. Trong tích hợp hệ thống, ta thường nói đến **HTTP API**: client gửi request và nhận response qua mạng. Nhưng ý tưởng **hợp đồng** rộng hơn HTTP: nó bao gồm cả thao tác gọi bằng thư viện, sự kiện và cơ chế giao tiếp khác.

Một hợp đồng API đủ rõ phải giúp bên tích hợp trả lời được:

| Câu hỏi | Điều hợp đồng cần mô tả |
| --- | --- |
| Có thể làm gì? | Tài nguyên, thao tác, điều kiện gọi và ý nghĩa nghiệp vụ. |
| Gọi ở đâu và bằng cách nào? | URL/endpoint, method, headers, định dạng và môi trường. |
| Gửi thông tin gì? | Schema request, trường bắt buộc, giới hạn giá trị, đơn vị đo, quy tắc xác thực. |
| Nhận được gì? | Schema response, status code, dữ liệu, thông tin lỗi và trạng thái nghiệp vụ. |
| Nếu gọi thất bại thì sao? | Timeout, retry, idempotency, kiểm tra kết quả và giới hạn sử dụng. |
| Ai được phép gọi? | Cơ chế danh tính, quyền truy cập, phạm vi dữ liệu và cách bảo vệ bí mật. |
| Có thể thay đổi thế nào? | Phiên bản, chính sách tương thích, thông báo thay đổi và vòng đời endpoint. |

Các vai trò cơ bản:

- **API provider**: nhóm hoặc hệ thống sở hữu năng lực và cam kết hành vi của API.
- **API consumer**: ứng dụng, job hoặc hệ thống khác gọi API.
- **Tài nguyên/khả năng nghiệp vụ**: đối tượng mà API đại diện, chẳng hạn `inventory` (tồn kho), `reservations` (giữ hàng).
- **Hợp đồng**: ý nghĩa và cấu trúc trao đổi mà hai bên có thể kiểm tra, tài liệu hóa và vận hành.

```mermaid
flowchart LR
    P["Ứng dụng bán hàng<br/>trải nghiệm sản phẩm"] --> A["API kho<br/>hợp đồng dùng chung"]
    J["Job báo cáo<br/>tự động hóa"] --> A
    E["ERP<br/>tích hợp hệ thống"] --> A
    A --> S["Nghiệp vụ và dữ liệu tồn kho"]
```

Mũi tên cho thấy các bên cùng **sử dụng một năng lực**. Nó không có nghĩa mọi caller đều dùng cùng token, nhận cùng lượng dữ liệu, có cùng quyền hay gọi với cùng tần suất. Hợp đồng có thể áp dụng những chính sách khác nhau theo đối tượng gọi.

## 2. Ba mục đích sử dụng API

### 2.1. API phục vụ sản phẩm: thực hiện tính năng cho người dùng

Trong ứng dụng web/di động, API là cầu nối từ tương tác của người dùng tới dữ liệu và hành vi của hệ thống. Ví dụ: khách hàng mở trang sản phẩm, xem còn hàng, thêm sản phẩm vào giỏ và đặt mua.

```text
Khách hàng
   |
   v
Giao diện web / mobile
   |
   v
Backend của sản phẩm / BFF (nếu có)
   |
   v
API kho: tra tồn kho, giữ hàng
   |
   v
Dữ liệu / nghiệp vụ kho
```

Các điểm đặc trưng:

- **Trigger** thường là thao tác người dùng: mở màn hình, tìm kiếm, nhấn “Đặt hàng”.
- **Độ trễ** ảnh hưởng trực tiếp đến trải nghiệm: người dùng có thể nhìn thấy loading, lỗi hoặc dữ liệu cũ.
- **Dữ liệu phản hồi** cần đủ cho tác vụ đang làm, tránh trả toàn bộ bản ghi nội bộ.
- **Quyền truy cập** gắn với người dùng hoặc ngữ cảnh phiên làm việc; backend cần kiểm tra quyền thực tế trên đối tượng, không chỉ token hợp lệ.
- **Hành vi khi lỗi** cần được thiết kế thành trải nghiệm: thông báo, cho thử lại, hoặc vô hiệu hóa thao tác cho đến khi xác định trạng thái.

Chẳng hạn, màn hình giỏ hàng có thể hiển thị “Còn 5 sản phẩm” dựa trên một lần đọc tồn kho. Nhưng số lượng đó chỉ là **ảnh chụp tại một thời điểm**. Khi bấm đặt hàng, hệ thống vẫn phải kiểm tra và giữ hàng theo một thao tác có kiểm soát đồng thời; không thể tin số lượng hiển thị từ vài giây trước.

Ở ứng dụng trình duyệt, không đặt **service credential** hoặc khóa bí mật của toàn hệ thống vào mã frontend. Nếu cần gọi API thuộc vùng tin cậy nội bộ, backend/BFF có thể đứng giữa để kiểm soát danh tính và phạm vi dữ liệu. Việc frontend được phép gọi API trực tiếp hay qua backend là quyết định kiến trúc và bảo mật của sản phẩm.

### 2.2. API phục vụ tự động hóa: máy thực hiện công việc lặp lại

Tự động hóa dùng API để chạy tác vụ ít hoặc không cần can thiệp trực tiếp của người dùng: tạo báo cáo mỗi đêm, cập nhật trạng thái hàng loạt, đối soát đơn, cảnh báo tồn kho thấp, xử lý các tác vụ theo lịch.

```text
Scheduler hoặc sự kiện nội bộ
   |
   v
Job tự động
   | 1. Gọi API theo bộ lọc/phân trang
   | 2. Xử lý / tổng hợp / thay đổi dữ liệu
   | 3. Ghi checkpoint
   v
Log, báo cáo và cảnh báo kết quả
```

Khác với sản phẩm tương tác, một job có thể xử lý hàng nghìn mục, chạy trong thời gian dài và bị khởi động lại. Vì vậy:

- **Danh tính máy**: dùng quyền của workload/service account phù hợp chính sách, quản lý vòng đời credential và phân quyền tối thiểu.
- **Phân trang hoặc xử lý lô**: tránh tải toàn bộ dữ liệu trong một request lớn; dùng cursor/số trang theo hợp đồng và giới hạn tần suất.
- **Checkpoint**: ghi mốc đã xử lý để có thể khôi phục; phân biệt mốc theo thời gian với cursor và thứ tự dữ liệu thực tế.
- **Lặp an toàn**: job có thể chạy lại sau sự cố, nên cập nhật cần được thiết kế idempotent hoặc có cơ chế chống trùng.
- **Giới hạn và quan sát**: rate limit, backoff, timeout, metric số bản ghi thành công/thất bại và cảnh báo khi job không hoàn tất.

Ví dụ, job lúc 02:00 mỗi ngày lấy tất cả SKU còn ít hàng để tạo báo cáo. Nếu chỉ lấy trang đầu nhưng vẫn báo thành công, đó là **lỗi tự động hóa âm thầm**, dù HTTP request đầu tiên đã trả `200 OK`. Hợp đồng cần quy định phân trang và job phải xác nhận đã đi hết dữ liệu liên quan.

### 2.3. API phục vụ tích hợp hệ thống: phối hợp giữa các hệ thống độc lập

Tích hợp hệ thống xuất hiện khi hai hay nhiều ứng dụng cùng tham gia một quy trình kinh doanh: bán hàng ↔ kho ↔ thanh toán ↔ giao vận ↔ ERP/CRM. Các hệ thống này thường do **những nhóm khác nhau sở hữu**, có mô hình dữ liệu, lịch triển khai và thời gian sẵn sàng khác nhau.

```mermaid
flowchart LR
    O["Hệ thống bán hàng"] -->|"Yêu cầu giữ hàng"| W["API hệ thống kho"]
    W -->|"Sự kiện tồn kho thay đổi<br/>qua webhook / event"| E["Hệ thống ERP"]
    R["Job đối soát"] -->|"Tra cứu các thay đổi"| W
    R -->|"Đối chiếu sai lệch"| E
```

Những vấn đề thường quan trọng hơn bản thân cú pháp HTTP:

- **Ánh xạ dữ liệu**: mã đơn của bên bán và mã đơn nội bộ của kho không nhất thiết giống nhau; cần quy định quan hệ định danh và kiểu dữ liệu.
- **Quyền sở hữu dữ liệu**: hệ thống nào là nguồn sự thật cho tồn kho, trạng thái thanh toán, địa chỉ giao hàng?
- **Nhất quán theo thời gian**: dữ liệu hai hệ thống có thể lệch tạm thời, phải quyết định chấp nhận độ trễ bao nhiêu và đối soát ra sao.
- **Độc lập vận hành**: một bên deploy, đổi phiên bản hoặc tạm ngừng dịch vụ không thể yêu cầu mọi bên còn lại thay đổi đồng thời.
- **Truy vết và trách nhiệm xử lý lỗi**: khi một bản ghi không đồng bộ, phải xác định nơi lỗi xảy ra, chủ sở hữu và cách khôi phục.

Một tích hợp tốt cần **quy tắc dữ liệu và hành vi liên hệ thống rõ ràng**, ngoài URL và JSON. Chẳng hạn, trường `quantity` là số lượng *có thể bán*, *thực tế trong kho* hay *đã trừ giữ hàng*? Nếu hai bên hiểu khác nhau, cả request và response có thể “đúng schema” nhưng tạo sai lệch kinh doanh.

### 2.4. So sánh ba bối cảnh

| Tiêu chí | Sản phẩm | Tự động hóa | Tích hợp hệ thống |
| --- | --- | --- | --- |
| Tác nhân thường gặp | Người dùng qua web/mobile/backend | Scheduler, worker, quy trình nội bộ | ERP, CRM, hệ thống đối tác, dịch vụ khác |
| Điều kích hoạt | Hành động người dùng | Lịch, sự kiện, hàng đợi công việc | Sự kiện nghiệp vụ, lời gọi trực tiếp, đồng bộ theo lịch |
| Tác động khi chậm | Trải nghiệm kém, người dùng chờ | Trễ báo cáo hoặc tiến độ job | Dữ liệu giữa hệ thống lệch, nghiệp vụ liên hệ thống bị trì hoãn |
| Đặc tính tải | Nhiều request nhỏ, có giờ cao điểm | Có thể đọc/ghi theo lô, tải định kỳ | Theo sự kiện hoặc lưu lượng liên tục giữa các hệ thống |
| Yêu cầu về lỗi | Thông báo và xử lý trạng thái người dùng | Retry có giới hạn, checkpoint, cảnh báo | Retry/đối soát, chống trùng, theo dõi hai phía |
| Ràng buộc bảo mật | Danh tính và quyền người dùng | Danh tính workload, phạm vi job | Danh tính hệ thống/đối tác, phân quyền và ranh giới dữ liệu |
| Rủi ro thay đổi | Gãy giao diện hoặc tính năng | Job âm thầm sai hoặc ngừng chạy | Mất tương thích giữa các bên phát hành độc lập |

Các cột **không loại trừ nhau**. Ví dụ, một job đối soát tích hợp là cả tự động hóa lẫn tích hợp hệ thống; một API phục vụ sản phẩm có thể đồng thời là API cho đối tác.

## 3. Cùng một API, ba cách sử dụng khác nhau

Giả sử dịch vụ kho công bố các khả năng sau (đây là thiết kế minh họa):

| Khả năng | Endpoint/giao diện | Dùng để làm gì? |
| --- | --- | --- |
| Đọc lượng có thể bán | `GET /v1/inventory/{sku}?warehouseId={id}` | Sản phẩm hiển thị khả dụng; job/ERP kiểm tra dữ liệu. |
| Đọc danh sách tồn kho | `GET /v1/inventory?cursor={cursor}&limit={n}` | Job thu thập dữ liệu phân trang. |
| Yêu cầu giữ hàng | `POST /v1/reservations` | Backend bán hàng tạo yêu cầu giữ hàng sau khi khách đặt mua. |
| Tra kết quả giữ hàng | `GET /v1/reservations/{id}` | Bên gọi theo dõi trạng thái và đối soát khi response bị mất. |
| Thông báo biến động | Webhook sự kiện `inventory.changed` | ERP nhận thông tin thay đổi sau khi được phát hành. |

### 3.1. Sản phẩm tra tồn kho

```http
GET /v1/inventory/SKU-101?warehouseId=WH-HCM HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Accept: application/json
```

Response ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=5

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 5,
  "updatedAt": "2026-11-27T08:30:00Z"
}
```

Ở đây `availableQuantity` là **số lượng có thể bán tại thời điểm hệ thống trả dữ liệu**, còn `updatedAt` là mốc thời gian của dữ liệu theo cách API định nghĩa. `Cache-Control: private, max-age=5` chỉ là một chính sách cache **minh họa**, cần cân nhắc theo tính nhạy cảm và mức độ chấp nhận dữ liệu cũ. Con số 5 không phải lời hứa rằng sản phẩm chắc chắn vẫn còn khi khách nhấn mua.

### 3.2. Sản phẩm giữ hàng bằng thao tác riêng

Ứng dụng gửi request từ backend sau khi xác định danh tính và điều kiện đặt hàng:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-0042

{
  "externalOrderId": "checkout-0042",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Response thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472

{
  "id": "res_8472",
  "externalOrderId": "checkout-0042",
  "status": "reserved"
}
```

Hợp đồng phải nói rõ `201` nghĩa là **bản ghi giữ hàng đã tạo** và `"reserved"` nghĩa là **hàng đã được giữ theo quy tắc nghiệp vụ**, nếu đó là cam kết thực sự của server. Nếu xử lý bất đồng bộ, một thiết kế khác có thể trả `202 Accepted` cùng mã thao tác để tra cứu tiến độ; hai cách thiết kế **không có ý nghĩa giống nhau**. Khi hàng không đủ, hệ thống có thể trả `409 Conflict` hoặc mã khác được quy định nhất quán, với body lỗi cho biết loại xung đột.

`Idempotency-Key` chỉ có tác dụng nếu **server triển khai và công bố** cơ chế chống xử lý lặp. Khi client timeout sau khi gửi `POST`, không thể kết luận thao tác thất bại; cần dùng khóa an toàn lặp hoặc tra cứu theo mã đơn nghiệp vụ.

### 3.3. Job tự động đọc tồn kho nhiều trang

Job đối soát không nên đoán rằng `GET /v1/inventory` trả toàn bộ SKU. API có thể quy định:

```http
GET /v1/inventory?limit=100 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <service-token>
Accept: application/json
```

```json
{
  "items": [
    {
      "sku": "SKU-101",
      "warehouseId": "WH-HCM",
      "availableQuantity": 3
    }
  ],
  "nextCursor": "cursor-next-page"
}
```

Job tiếp tục gửi `GET /v1/inventory?cursor=cursor-next-page&limit=100` cho tới khi `nextCursor` là `null` (theo ví dụ hợp đồng này). Điều kiện kết thúc, cách sử dụng và thời hạn cursor cần được tài liệu hóa. **Phân trang một tập dữ liệu đang thay đổi** có thể tạo trùng hoặc bỏ sót nếu API không hỗ trợ snapshot/định nghĩa thứ tự phù hợp; không nên coi phân trang là bảo đảm nhất quán tức thời.

Một job đáng tin cậy phải ghi lại tiến độ, giới hạn mức đồng thời, xử lý `429`/`503` theo chính sách, phát hiện lỗi một phần và cảnh báo nếu số liệu không đủ. Nếu chỉ một trang lỗi, job không nên tuyên bố báo cáo toàn bộ là hoàn tất.

### 3.4. ERP nhận thông báo tồn kho thay đổi

Thay vì liên tục hỏi dữ liệu, ERP có thể nhận **webhook** nếu API kho hỗ trợ. Đây là một HTTP request **do kho chủ động gửi đến endpoint ERP đã đăng ký**, không phải response của request tra cứu trước đó.

```http
POST /integrations/warehouse/events HTTP/1.1
Host: erp.example
Content-Type: application/json
X-Event-Id: evt-4091
X-Webhook-Signature: <signature>

{
  "eventId": "evt-4091",
  "type": "inventory.changed",
  "occurredAt": "2026-11-27T08:31:10Z",
  "data": {
    "sku": "SKU-101",
    "warehouseId": "WH-HCM",
    "availableQuantity": 3
  }
}
```

Tên header và schema trên là **quy ước minh họa**, cần ghi cụ thể trong hợp đồng webhook. Bên nhận nên kiểm tra chữ ký và thời hạn thông điệp theo cơ chế hai bên thống nhất, từ chối dữ liệu không hợp lệ, **chống xử lý trùng bằng `eventId`** và chuẩn bị cho khả năng sự kiện đến muộn hoặc không đúng thứ tự. Chữ ký không tự giải quyết phát lại nếu thiếu cơ chế kiểm tra thời gian/nonce và chống trùng.

ERP có thể trả `2xx` để xác nhận **đã tiếp nhận** theo thỏa thuận; nếu nó cần xử lý dài, nên ghi sự kiện vào nơi lưu bền vững hoặc hàng đợi nội bộ trước khi xác nhận. Hợp đồng phải nói rõ khi nào provider gửi lại, gửi lại bao nhiêu lần, cách tra cứu sự kiện thiếu và cách xử lý quá hạn. Việc dùng webhook **không tự tạo bảo đảm exactly once**.

## 4. Chọn cách giao tiếp phù hợp với nhu cầu

Không phải mọi bước nghiệp vụ đều thích hợp với một request HTTP đồng bộ. Quyết định phụ thuộc vào mức độ cần phản hồi ngay, khối lượng dữ liệu, khả năng chịu gián đoạn và mức nhất quán mong muốn.

| Mô hình | Thích hợp khi | Cần tính đến |
| --- | --- | --- |
| **Request–response đồng bộ** | Giao diện cần trả kết quả ngay; đọc tài nguyên; tạo thao tác ngắn. | Latency, timeout, lỗi mạng không rõ kết quả, tải đỉnh. |
| **Polling** | Cần biết tiến độ, sự kiện thay đổi không quá thường xuyên, bên kia không phát thông báo. | Tần suất hỏi, rate limit, độ trễ phát hiện, chi phí. |
| **Webhook** | Provider muốn thông báo thay đổi gần thời gian thực cho consumer. | Xác thực bên gửi, chống trùng, retry, đến sai thứ tự, endpoint nhận phải sẵn sàng. |
| **Queue / event broker** | Hệ thống cần đệm tải, tách thời điểm sản xuất và xử lý, nhiều consumer. | Delivery semantics, replay, theo dõi backlog, thứ tự, lưu trữ và xử lý lỗi. |
| **Batch/file theo lịch** | Đồng bộ tập dữ liệu lớn hoặc hệ thống legacy hỗ trợ tốt dạng lô. | Tính mới dữ liệu, đối soát, định dạng file, quy tắc chạy lại. |

Một API có thể phối hợp các mô hình: client gửi `POST` tạo tác vụ, server trả `202 Accepted` và ID; client `GET` trạng thái hoặc nhận webhook khi hoàn tất. Nếu server đưa công việc vào queue, response chỉ nên hứa điều mà server đã thực sự bảo đảm, chẳng hạn “đã ghi nhận để xử lý” thay vì khẳng định thành công nghiệp vụ.

```mermaid
sequenceDiagram
    participant U as Ứng dụng bán hàng
    participant A as API kho
    participant Q as Queue / xử lý nền
    participant R as ERP
    participant J as Job đối soát
    U->>A: POST /v1/reservations
    A-->>U: 201 Created (giữ hàng thành công)
    A->>Q: Công bố biến động sau khi ghi bền vững
    Q->>R: inventory.changed (webhook / event)
    R-->>Q: Xác nhận nhận thông điệp
    J->>A: Đọc dữ liệu định kỳ để đối soát
    A-->>J: Trang dữ liệu / kết quả
```

Sơ đồ diễn đạt hành vi mong muốn; bảo đảm **ghi trạng thái nghiệp vụ và phát sự kiện không bị lệch** đòi hỏi cơ chế triển khai phù hợp (ví dụ transactional outbox khi thích hợp). Không có cam kết giao dịch nguyên tử xuyên Internet chỉ vì hai bên dùng chung một API.

## 5. Thiết kế hợp đồng cho nhiều loại consumer

### 5.1. Rõ ngữ nghĩa trước khi chọn endpoint

Trước khi quyết định path/method, cần trả lời bằng ngôn ngữ nghiệp vụ:

- “Tồn kho” là số lượng thực tế, khả dụng để bán, đang giữ hay đang về?
- Một yêu cầu giữ hàng có hạn sử dụng không? Khi hết hạn sẽ hoàn lại hàng ra sao?
- Ai sở hữu mã `externalOrderId`? Có duy nhất toàn hệ thống hay theo cửa hàng?
- Khi số lượng thay đổi, cập nhật giữa hai hệ thống được xem là tức thời hay có độ trễ cho phép?

Hai API có thể cùng trả JSON với trường `quantity` nhưng ý nghĩa khác nhau. Đối với tích hợp, **đúng ý nghĩa** quan trọng ngang với **đúng định dạng**.

### 5.2. Thiết kế tài nguyên và dữ liệu ổn định

Đặt tên nhất quán (`/v1/inventory`, `/v1/reservations`), dùng HTTP method đúng ý định, định nghĩa kiểu dữ liệu và các ràng buộc. Với timestamp, xác định chuẩn thời gian (ví dụ UTC RFC 3339), độ chính xác và ý nghĩa mốc. Với số tiền, tránh mập mờ đơn vị tiền tệ và phép làm tròn; với số lượng, cần rõ đơn vị và hỗ trợ số thập phân hay chỉ số nguyên.

Trả dữ liệu vừa đủ theo nhu cầu; các endpoint danh sách cần giới hạn trang, bộ lọc và quy tắc sắp xếp. Nếu nhiều consumer có cách dùng khác biệt rõ rệt, có thể tạo endpoint chuyên biệt hoặc tầng **Backend for Frontend (BFF)** để tối ưu cho sản phẩm, đồng thời giữ một hợp đồng lõi nhất quán.

### 5.3. Định nghĩa lỗi theo hành động consumer cần thực hiện

| Tình huống | Một mã HTTP có thể dùng | Hành động cần rõ trong hợp đồng |
| --- | --- | --- |
| Thiếu/không hợp lệ thông tin xác thực | `401 Unauthorized` | Lấy lại credential hoặc yêu cầu đăng nhập. |
| Không được phép truy cập kho | `403 Forbidden` | Không retry vô hạn; yêu cầu quyền phù hợp. |
| Request sai schema | `400 Bad Request` hoặc `422 Unprocessable Content` | Sửa payload theo chi tiết validation. |
| Giữ hàng khi không còn đủ số lượng | `409 Conflict` (ví dụ thiết kế) | Tải lại khả dụng, hỏi khách thay đổi số lượng. |
| Gọi quá nhanh | `429 Too Many Requests` | Hạn chế tốc độ, cân nhắc `Retry-After` nếu có. |
| Dịch vụ tạm không khả dụng | `503 Service Unavailable` | Retry có giới hạn nếu an toàn, hoặc hoãn tác vụ. |
| Kết nối mất sau khi gửi thao tác tạo mới | Không có HTTP response | Tra cứu kết quả hoặc retry có chống trùng; không tự suy ra server đã rollback. |

Cùng một mã HTTP không tự xác định cách xử lý mọi lỗi nghiệp vụ. **Body lỗi** nên có mã lỗi ổn định và thông điệp đủ hiểu; nếu dùng Problem Details (RFC 9457) phải công bố schema/loại lỗi. Tránh tiết lộ stack trace, credential, dữ liệu nhạy cảm trong body lỗi.

### 5.4. Bảo mật theo danh tính và nhiệm vụ

Một API đa mục đích thường phải phục vụ **nhiều đối tượng quyền**:

- App bán hàng chỉ được tra cứu kho/vùng thuộc phạm vi của mình và yêu cầu giữ hàng theo quyền nghiệp vụ.
- Job báo cáo có thể được quyền **đọc nhiều dữ liệu** nhưng không được sửa.
- ERP đối tác có thể chỉ được nhận sự kiện, tra trạng thái hoặc gọi những endpoint được cấp phép.

TLS bảo vệ đường truyền phù hợp cấu hình; OAuth 2.0/JWT, mTLS, API key hay cơ chế khác là lựa chọn xác thực tùy hệ thống. **Có danh tính hợp lệ không đồng nghĩa được phép xem mọi tài nguyên**. Mỗi request cần được kiểm tra quyền trên đối tượng cụ thể. Đặt bí mật trong secret manager hoặc cơ chế bảo vệ tương đương; không đưa token vào URL, log hoặc frontend công khai.

### 5.5. Giữ ổn định khi nhiều bên triển khai độc lập

Một thay đổi “nhỏ” bên provider có thể gây lỗi ở nhiều consumer:

| Thay đổi | Tác động có thể xảy ra |
| --- | --- |
| Đổi `availableQuantity` thành `quantity` | Consumer cũ không đọc được trường quen thuộc. |
| Đổi kiểu từ số sang chuỗi | Parser hoặc tính toán phía client có thể lỗi. |
| Biến trường tùy chọn thành bắt buộc | Request của job/đối tác cũ bị từ chối. |
| Đổi ý nghĩa `"reserved"` | Consumer vẫn parse được nhưng ra quyết định nghiệp vụ sai. |
| Thêm field response | Thường thuận lợi cho client bỏ qua trường lạ, nhưng client strict-schema có thể lỗi. |
| Thay thuật toán phân trang hoặc ý nghĩa cursor | Tác vụ tự động có thể bỏ sót hoặc lặp dữ liệu. |

Versioning (`/v1` hoặc cơ chế khác) giúp quản lý hợp đồng, nhưng **đánh số phiên bản không tự bảo đảm tương thích**. Cần chính sách phát hành và ngừng hỗ trợ, thử nghiệm hợp đồng, ví dụ request/response, tài liệu thay đổi và phối hợp với consumer quan trọng. Dùng OpenAPI để mô tả HTTP API có thể giúp tạo tài liệu và kiểm thử schema; những quy tắc như tính duy nhất, retry, trạng thái nghiệp vụ và quyền vẫn phải được mô tả rõ ngoài các kiểu dữ liệu.

### 5.6. Hiệu năng và vận hành là một phần của hợp đồng

Nên công bố giới hạn thực tế: kích thước request/response, `limit` tối đa, rate limit/quota, timeout khuyến nghị, chính sách cache, retry và cách liên hệ khi có sự cố. Đồng thời theo dõi **độ trễ, tỷ lệ lỗi, lưu lượng, số lượng retry và kết quả nghiệp vụ**, vì một job có thể nhận toàn `2xx` nhưng thiếu dữ liệu do đọc chưa hết trang.

Để xử lý sự cố xuyên hệ thống, có thể truyền **request ID/correlation ID**, trace context (`traceparent` theo W3C Trace Context khi áp dụng) và lưu log có kiểm soát. Những giá trị này cần được chuẩn hóa và không được dùng làm căn cứ xác thực người gọi.

## 6. Quy trình chọn thiết kế API theo mục tiêu

Một chuỗi câu hỏi giúp tránh xây endpoint chỉ vì “cần API”:

1. **Nêu kết quả nghiệp vụ**: ai cần làm gì, dữ liệu nào được xem là đúng, hệ thống nào sở hữu nó?
2. **Nhận diện consumer và tần suất**: có người dùng đang chờ, job theo lịch hay đối tác đồng bộ liên tục?
3. **Chọn mức đồng bộ**: cần xác nhận hoàn tất ngay, tiếp nhận xử lý nền, polling trạng thái hay phát sự kiện?
4. **Định nghĩa hợp đồng**: tài nguyên, method, request/response, schema, lỗi, quyền, phân trang và version.
5. **Xác định tình huống thất bại**: network timeout, nhận trùng, gửi trùng, sự kiện đến muộn, dữ liệu xung đột, job lỗi một phần.
6. **Thống nhất giới hạn vận hành**: timeout, rate limit, backoff, cache, độ trễ cập nhật, cách theo dõi và đối soát.
7. **Kiểm chứng qua các consumer thực tế**: mô phỏng luồng người dùng, chạy thử job khôi phục sau lỗi, kiểm thử tương thích với hệ thống tích hợp.

Đặc biệt, trước khi cho phép một consumer retry `POST`, phải biết **hậu quả của việc gửi trùng**. Trước khi cho phép một consumer tin dữ liệu nhận qua webhook, phải quy định **tính xác thực, khả năng lặp/sai thứ tự và đối soát**. Trước khi thay schema, phải biết consumer nào đang phụ thuộc vào các trường hiện có.

## 7. Bài tập áp dụng: chọn API cho ba tình huống

**Tình huống 1: Người mua mở trang sản phẩm và cần biết còn hàng không.**

Gợi ý: dùng endpoint đọc dữ liệu tồn kho nhanh, trả đủ trường để hiển thị. Cân nhắc cache ngắn và chú thích đó là snapshot. Khi đặt mua, dùng endpoint giữ hàng có kiểm soát đồng thời, không căn cứ duy nhất vào snapshot trước đó.

**Tình huống 2: Job tổng hợp tồn kho mỗi sáng phải xử lý hơn 100.000 SKU.**

Gợi ý: dùng phân trang/batch có giới hạn, quyền đọc dành cho workload, checkpoint, metric và cảnh báo. Thiết kế cách đọc nhất quán khi dữ liệu thay đổi trong lúc quét; tôn trọng rate limit và khôi phục sau lỗi.

**Tình huống 3: ERP cần nhận thông tin ngay khi kho thay đổi và chịu được gián đoạn 15 phút.**

Gợi ý: cân nhắc webhook/sự kiện để nhận gần thời gian thực, kèm cơ chế retry, xác minh chữ ký, chống trùng, lưu bền vững trước khi xác nhận và một luồng đối soát để bù sự kiện bị thiếu. “Chịu gián đoạn 15 phút” cần được chuyển thành yêu cầu về thời hạn lưu/số lần retry và độ trễ đồng bộ cho phép.

**Câu hỏi kiểm tra hiểu biết:** một API trả `200 OK` khi job đọc trang đầu, nhưng dữ liệu báo cáo thiếu 40% SKU. Vấn đề này thuộc HTTP hay thuộc cách dùng hợp đồng? **Trả lời:** HTTP request đầu đã thành công, nhưng job có thể chưa xử lý hết `nextCursor`, hoặc dữ liệu thay đổi trong lúc phân trang. Cần xem hợp đồng phân trang, logic job và quy tắc nhất quán, không chỉ nhìn status `200`.

## Ghi nhớ

API đóng vai trò **hợp đồng trao đổi ổn định** giữa provider và consumer. Với **sản phẩm**, nó giúp tạo tính năng và trải nghiệm người dùng. Với **tự động hóa**, nó giúp máy thực hiện công việc lặp lại một cách có kiểm soát. Với **tích hợp hệ thống**, nó giúp các ứng dụng độc lập phối hợp dữ liệu và quy trình dù khác chủ sở hữu và lịch vận hành.

Điểm thiết kế chung là **công bố chính xác ý nghĩa nghiệp vụ và hành vi khi có lỗi**; sau đó điều chỉnh cơ chế giao tiếp, quyền truy cập, phân trang, hiệu năng, retry, quan sát và phiên bản theo nhu cầu từng consumer. Khi các phần này rõ ràng, một API có thể trở thành năng lực dùng lại lâu dài mà không buộc mọi hệ thống phải biết chi tiết triển khai của nhau.
