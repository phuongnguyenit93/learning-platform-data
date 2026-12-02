# API là gì và ranh giới giữa giao diện, hợp đồng và phần triển khai

## 1. Vì sao các hệ thống cần API?

Một ứng dụng bán hàng cần biết sản phẩm còn trong kho hay không. Ứng dụng này có thể do một đội phát triển, trong khi dữ liệu tồn kho nằm trong hệ thống của đội khác. Hai bên không nên phải biết bảng dữ liệu, ngôn ngữ lập trình hay cách triển khai nội bộ của nhau. Thay vào đó, hệ thống kho cung cấp một **API** để ứng dụng bán hàng yêu cầu thông tin và nhận kết quả theo những quy tắc đã thống nhất.

**API (Application Programming Interface)** là giao diện mà một thành phần phần mềm công bố để thành phần khác sử dụng các khả năng hoặc dữ liệu của nó. API có thể xuất hiện dưới dạng hàm trong thư viện, phương thức của đối tượng, giao thức trao đổi thông điệp hoặc các điểm truy cập qua mạng. Trong tích hợp giữa các hệ thống, loại thường gặp là **Web API**, nơi bên gọi gửi yêu cầu qua HTTP và bên cung cấp trả về phản hồi, thường mang dữ liệu JSON.

API giúp hai phía phát triển tương đối độc lập, nhưng sự độc lập đó chỉ tồn tại khi hai bên cùng hiểu **điều gì được phép gửi, kết quả có ý nghĩa gì và hệ thống sẽ hành xử ra sao**. Vì vậy, khi thiết kế API cho tích hợp, cần phân biệt ba lớp: **giao diện (interface)**, **hợp đồng (contract)** và **phần triển khai (implementation)**.

## 2. Ba khái niệm có liên quan nhưng không đồng nhất

| Khía cạnh | Giao diện API | Hợp đồng API | Phần triển khai |
| --- | --- | --- | --- |
| Câu hỏi chính | Bên ngoài **gọi bằng cách nào**? | Hai bên **cam kết điều gì khi giao tiếp**? | Bên trong **thực hiện bằng cách nào**? |
| Thành phần điển hình | Đường dẫn, phương thức HTTP, tham số, header, định dạng thông điệp | Cấu trúc và ý nghĩa dữ liệu, điều kiện hợp lệ, mã lỗi, quyền truy cập, hành vi, giới hạn và quy tắc tương thích | Mã nguồn, thuật toán, cơ sở dữ liệu, bộ nhớ đệm, hàng đợi, dịch vụ nội bộ, hạ tầng |
| Ai cần biết? | Bên gọi và bên cung cấp | Bên gọi, bên cung cấp và người kiểm thử/tích hợp | Chủ yếu là đội vận hành, phát triển dịch vụ |
| Có thể thay đổi độc lập? | Thay đổi giao diện công khai thường ảnh hưởng bên gọi | Đổi cam kết quan sát được có thể làm hỏng tích hợp | Có thể thay đổi nếu vẫn giữ đúng hợp đồng |

### 2.1. Giao diện: bề mặt mà bên gọi nhìn thấy

Giả sử dịch vụ kho công bố:

```http
GET /v1/inventory/{sku}?warehouseId={warehouseId}
```

Đây là một phần của **giao diện**: phương thức `GET`, đường dẫn `/v1/inventory/{sku}` và tham số truy vấn `warehouseId`. Bên gọi còn cần biết các header như `Accept` và `Authorization`, cùng định dạng dữ liệu trả về.

Trong Web API, một **endpoint** là một điểm truy cập cụ thể, thường được nhận diện bằng đường dẫn kết hợp với phương thức HTTP. Một API có thể có nhiều endpoint. Chẳng hạn, `GET /v1/inventory/{sku}` và `POST /v1/reservations` là hai thao tác khác nhau, dù có thể thuộc cùng dịch vụ kho.

Giao diện trả lời câu hỏi *cách tương tác được công bố là gì*, nhưng chỉ thấy endpoint và các trường JSON vẫn chưa đủ để tích hợp đúng.

### 2.2. Hợp đồng: những cam kết có thể kiểm chứng

**Hợp đồng API** là tập hợp quy tắc mà bên cung cấp và bên sử dụng dựa vào để giao tiếp ổn định. Hợp đồng bao gồm giao diện công khai **và** ngữ nghĩa, điều kiện, hành vi quan sát được của nó.

Với API tồn kho, hợp đồng cần làm rõ ít nhất:

- `sku` và `warehouseId` có bắt buộc không, giá trị hợp lệ là gì?
- `availableQuantity` là số đơn vị sẵn có để xuất, số lượng vật lý trong kho hay số lượng đã trừ phần giữ chỗ?
- SKU tồn tại nhưng hết hàng thì trả `200` cùng số lượng `0`, hay trả lỗi?
- SKU không tồn tại, người gọi thiếu quyền và dịch vụ tạm thời không sẵn sàng được phân biệt thế nào?
- Bên gọi phải xác thực ra sao, có giới hạn tần suất hay độ trễ cam kết không?
- Dữ liệu có thể cũ đến mức nào, thay đổi phiên bản có ảnh hưởng tới ứng dụng cũ không?

Hợp đồng có thể được thể hiện bằng tài liệu, ví dụ request/response, đặc tả OpenAPI, chính sách vận hành và các bài kiểm thử hợp đồng. **OpenAPI mô tả tốt hình dạng giao diện và dữ liệu, nhưng một tệp schema chưa tự động diễn đạt hết quy tắc nghiệp vụ**. Ví dụ, kiểu `integer` không cho biết trường số lượng đã trừ hàng đang được giữ cho đơn khác hay chưa; ý nghĩa đó phải được ghi rõ.

Hai bên đều có trách nhiệm: **bên cung cấp** duy trì hành vi đã công bố; **bên gọi** gửi dữ liệu hợp lệ, có quyền thích hợp và xử lý các trường hợp thành công/lỗi theo hợp đồng.

### 2.3. Phần triển khai: cách dịch vụ đáp ứng cam kết

Để trả số lượng còn bán được, dịch vụ kho có thể truy vấn PostgreSQL, đọc Redis, gọi hệ thống quản lý kho hoặc kết hợp nhiều nguồn. Nó cũng có thể được viết bằng Java rồi chuyển sang Go, hoặc đổi từ một dịch vụ sang nhiều dịch vụ. Những lựa chọn này thuộc **phần triển khai**.

Bên gọi không cần phụ thuộc vào các chi tiết đó. Tuy nhiên, thay đổi nội bộ **chỉ thực sự an toàn** nếu đầu ra và hành vi quan sát được vẫn phù hợp hợp đồng. Ví dụ, thay truy vấn trực tiếp bằng cache nhưng trả số lượng quá cũ so với độ tươi dữ liệu đã cam kết là một thay đổi ảnh hưởng hợp đồng, dù đường dẫn và JSON không đổi.

```mermaid
flowchart LR
    Client["Ứng dụng bán hàng<br/>(bên gọi)"] -->|"Yêu cầu HTTP"| Interface["Giao diện API<br/>GET /v1/inventory/..."]
    Interface --> Implementation["Phần triển khai<br/>dịch vụ kho"]
    Implementation --> Storage[("CSDL / cache / dịch vụ nội bộ")]
    Implementation -->|"Phản hồi HTTP"| Client
    Contract["Hợp đồng API<br/>dữ liệu, ngữ nghĩa, lỗi, bảo mật, giới hạn"] -. "quy định kỳ vọng" .-> Client
    Contract -. "ràng buộc hành vi" .-> Interface
    Contract -. "ràng buộc hành vi" .-> Implementation
```

Sơ đồ minh họa một nguyên tắc: **hợp đồng là các quy tắc chi phối tương tác**, không phải một thành phần phần mềm phải chạy ở giữa yêu cầu và dịch vụ.

## 3. Ví dụ xuyên suốt: truy vấn tồn kho qua HTTP

Giả sử bên cung cấp công bố thao tác tra cứu tồn kho theo SKU và mã kho. Các giá trị dưới đây chỉ là **hợp đồng minh họa** để thấy mỗi lớp đóng vai trò gì.

### 3.1. Yêu cầu từ ứng dụng bán hàng

```http
GET /v1/inventory/SKU-1024?warehouseId=HCM-01 HTTP/1.1
Host: inventory.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Phương thức `GET` thể hiện thao tác đọc thông tin; theo ngữ nghĩa HTTP, nó phải là thao tác **an toàn** (không yêu cầu thay đổi trạng thái nghiệp vụ) và **idempotent** (gửi lặp lại cùng yêu cầu không làm tăng tác động chủ đích lên tài nguyên). Kết quả số lượng vẫn có thể khác nhau giữa hai lần gọi vì tồn kho thực tế thay đổi; idempotent không có nghĩa phản hồi luôn giống nhau.

### 3.2. Phản hồi thành công

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=15

{
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "availableQuantity": 18,
  "asOf": "2026-11-27T09:30:00Z"
}
```

Trong ví dụ này:

- `availableQuantity` là **số đơn vị sẵn sàng xuất**, đã loại phần hàng được giữ chỗ cho các đơn khác; giá trị là số nguyên không âm.
- `asOf` là thời điểm số liệu được ghi nhận, dùng định dạng ngày giờ ISO 8601 theo UTC. Thông tin này cho phép bên gọi đánh giá độ mới của dữ liệu.
- `Cache-Control: private, max-age=15` cho phép bộ nhớ đệm dành riêng cho một người dùng lưu phản hồi tối đa 15 giây theo chỉ dẫn HTTP. Nếu cần dữ liệu luôn mới tại thời điểm xác nhận đơn, nghiệp vụ đó nên có một thao tác đặt giữ/xác nhận tồn kho riêng với hợp đồng phù hợp.
- SKU hợp lệ nhưng hết hàng vẫn trả `200 OK` với `availableQuantity: 0`; **hết hàng** và **không tìm thấy SKU** là hai trạng thái nghiệp vụ khác nhau.

Các ý trên là **ngữ nghĩa hợp đồng**, không thể suy ra đầy đủ chỉ từ tên trường JSON.

### 3.3. Phản hồi lỗi có cấu trúc

Khi SKU không tồn tại, dịch vụ trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "SKU_NOT_FOUND",
    "message": "Không tìm thấy sản phẩm theo mã SKU",
    "requestId": "req_7cf9"
  }
}
```

Mã trạng thái HTTP giúp phân nhóm kết quả; `error.code` cung cấp định danh ổn định để chương trình xử lý; `message` giúp con người hiểu lỗi; `requestId` hỗ trợ đối chiếu log khi cần hỗ trợ vận hành. Bên gọi nên dựa vào mã lỗi được công bố thay vì phân tích chuỗi `message`, vì thông báo có thể thay đổi ngôn ngữ hoặc cách diễn đạt.

### 3.4. Bản hợp đồng tối thiểu cho endpoint

| Nội dung cam kết | Quy tắc trong ví dụ |
| --- | --- |
| Thao tác | `GET /v1/inventory/{sku}`; bắt buộc có tham số `warehouseId` |
| Đầu vào | `sku` và `warehouseId` là chuỗi khác rỗng; tên tham số phân biệt chính xác chữ hoa/chữ thường |
| Xác thực, phân quyền | Gửi Bearer token hợp lệ; người gọi phải được phép đọc tồn kho của kho chỉ định |
| Thành công | `200` với `sku`, `warehouseId`, `availableQuantity`, `asOf`; số lượng là số nguyên `>= 0` |
| Ý nghĩa của số lượng | Đơn vị hàng có thể xuất sau khi trừ phần đã giữ chỗ; `0` nghĩa là hết hàng tại thời điểm ghi nhận |
| Lỗi đầu vào/quyền | `400` cho tham số không hợp lệ; `401` khi chưa xác thực hoặc thông tin xác thực không hợp lệ; `403` khi thiếu quyền |
| Không tìm thấy | `404` với `error.code = SKU_NOT_FOUND` khi SKU không tồn tại |
| Giới hạn và sự cố | `429` khi vượt giới hạn yêu cầu; `503` khi dịch vụ tạm thời không khả dụng; bên cung cấp có thể trả `Retry-After` để hướng dẫn thời điểm thử lại |
| Độ tươi dữ liệu | Phản hồi mang `asOf`; chỉ dẫn cache trong ví dụ là `private, max-age=15` |

Bảng cho thấy hợp đồng không dừng ở đường dẫn và schema. Trong hệ thống thực tế, cần làm rõ thêm giới hạn độ trễ, chính sách giữ dữ liệu, điều kiện hiển thị SKU/kho và ý nghĩa từng mã lỗi. Không nên tự coi mục tiêu vận hành như “phản hồi nhanh” là một SLA có thể kiểm chứng nếu chưa thống nhất ngưỡng đo, phạm vi và điều kiện đo.

### 3.5. Dùng OpenAPI để ghi lại phần có cấu trúc

Một phần hợp đồng trên có thể chuyển thành đặc tả OpenAPI. Đoạn sau minh họa hình dạng endpoint, xác thực và phản hồi thành công; đây **chưa phải** đặc tả đầy đủ cho API sản xuất vì còn thiếu schema lỗi, giới hạn yêu cầu và các chính sách vận hành.

```yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
paths:
  /v1/inventory/{sku}:
    get:
      description: >
        Trả số đơn vị sẵn sàng xuất. SKU tồn tại nhưng hết hàng
        trả 200 với availableQuantity bằng 0.
      security:
        - bearerAuth: []
      parameters:
        - name: sku
          in: path
          required: true
          schema: { type: string, minLength: 1 }
        - name: warehouseId
          in: query
          required: true
          schema: { type: string, minLength: 1 }
      responses:
        '200':
          description: Tìm thấy SKU
          content:
            application/json:
              schema:
                type: object
                required: [sku, warehouseId, availableQuantity, asOf]
                properties:
                  sku: { type: string }
                  warehouseId: { type: string }
                  availableQuantity: { type: integer, minimum: 0 }
                  asOf: { type: string, format: date-time }
        '404':
          description: SKU không tồn tại
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Đặc tả hỗ trợ sinh tài liệu, kiểm tra dữ liệu, tạo client và đối chiếu cách triển khai. Tuy nhiên, công cụ kiểm tra `integer, minimum: 0` sẽ không phát hiện được trường hợp dịch vụ trả **số lượng trước khi trừ hàng giữ chỗ**, vì đó là lỗi ngữ nghĩa nghiệp vụ. Cần thêm ví dụ và kiểm thử hành vi để bảo vệ cam kết này.

## 4. Cách nhận biết một thay đổi có vượt qua ranh giới hợp đồng hay không

Tiêu chí thực tế là: **bên gọi đang tuân thủ hợp đồng cũ có tiếp tục hoạt động đúng mà không phải chỉnh sửa hay không?** Không thể chỉ nhìn vào việc endpoint có đổi URL hay không.

| Thay đổi đề xuất | Đánh giá | Vì sao? |
| --- | --- | --- |
| Đổi PostgreSQL sang cơ sở dữ liệu khác nhưng giữ nguyên ngữ nghĩa, lỗi và đặc tính đã cam kết | Thường chỉ là thay đổi triển khai | Bên gọi không quan sát thấy khác biệt trái hợp đồng |
| Tối ưu truy vấn hoặc thêm cache vẫn đáp ứng quy định về độ tươi dữ liệu | Thường chỉ là thay đổi triển khai | Giao diện và cam kết được duy trì |
| Thêm trường tùy chọn `stockStatus` vào JSON | Có thể tương thích | Thường an toàn nếu bên gọi chấp nhận trường không biết; client kiểm tra JSON quá chặt có thể bị lỗi |
| Đổi tên `availableQuantity` thành `quantity` hoặc xóa trường bắt buộc | Phá vỡ hợp đồng | Bên gọi phụ thuộc tên trường cũ sẽ không đọc được dữ liệu |
| Đổi đơn vị từ **sản phẩm** sang **thùng** dù vẫn giữ kiểu `integer` | Phá vỡ hợp đồng | Cấu trúc vẫn hợp lệ nhưng ý nghĩa dữ liệu đã thay đổi |
| Trả `404` khi số lượng bằng `0`, thay vì `200` như đã công bố | Phá vỡ hợp đồng | Bên gọi không thể phân biệt hết hàng với SKU không tồn tại theo quy tắc cũ |
| Bắt buộc thêm một tham số mới hoặc siết quyền/giới hạn khiến client hợp lệ cũ bị từ chối | Có nguy cơ phá vỡ hợp đồng | Thay đổi điều kiện để gọi thành công |

**Tương thích ngược** (backward compatibility) có nghĩa bên sử dụng hợp đồng trước vẫn giao tiếp đúng với phiên bản mới trong phạm vi hành vi đã công bố. Việc thêm trường không phải lúc nào cũng bảo đảm an toàn: cần xem quy ước client có được phép bỏ qua trường lạ hay không. Tương tự, đổi cách tính dữ liệu có thể phá vỡ nghiệp vụ dù schema và mã HTTP không đổi.

Khi buộc phải thay đổi không tương thích, đội cung cấp có thể đưa ra `/v2`, chạy song song với `/v1` trong thời gian chuyển đổi, thông báo thời hạn ngừng hỗ trợ và cung cấp hướng dẫn di trú. **Phiên bản là công cụ tổ chức thay đổi**, không tự nó bảo đảm tương thích: hai bản có thể dùng URL khác nhau nhưng vẫn thiếu tài liệu hoặc có hành vi không nhất quán.

## 5. Hợp đồng API còn liên quan đến bảo mật, độ tin cậy và hiệu năng

Ranh giới API là nơi các hệ thống có mức tin cậy và tốc độ xử lý khác nhau gặp nhau. Do đó, bên thiết kế phải biến các yêu cầu quan trọng thành cam kết rõ ràng.

**Bảo mật.** Hợp đồng cần nêu cơ chế xác thực, yêu cầu phân quyền cho tài nguyên, những dữ liệu nhạy cảm không được trả ra và phản hồi khi thiếu quyền. `401` thông thường cho biết yêu cầu chưa được xác thực hợp lệ; `403` cho biết đã nhận diện được yêu cầu nhưng không cho phép thao tác. Phần triển khai phải thực sự kiểm tra quyền truy cập ở phía máy chủ, thay vì chỉ ẩn nút bấm trên giao diện người dùng. Không đưa token hay bí mật vào ví dụ log có thể truy cập công khai.

**Độ tin cậy.** Hợp đồng nên chỉ rõ lỗi nào là tạm thời, có thể thử lại và có thể gây thao tác lặp. `GET` dùng để đọc có đặc tính an toàn/idempotent theo thiết kế HTTP nên thường phù hợp để thử lại khi gặp lỗi truyền thông có kiểm soát. Ngược lại, với thao tác tạo đơn hay giữ hàng bằng `POST`, thử lại một cách mù quáng có thể tạo hai đơn; khi nghiệp vụ cần retry, có thể thiết kế **idempotency key** với phạm vi và thời hạn hiệu lực được công bố. Bên gọi vẫn cần timeout, giới hạn số lần thử và khoảng chờ tăng dần để tránh làm dịch vụ quá tải.

**Hiệu năng.** Giới hạn kích thước payload, phân trang, quy tắc cache, rate limit và thời gian đáp ứng kỳ vọng đều ảnh hưởng cách client sử dụng API. Một yêu cầu trả hàng triệu dòng mà không có phân trang có thể tạo tải lớn cho cả hai phía. Cần phân biệt **cam kết có ngưỡng đo** (ví dụ SLA đã ký và cách đo cụ thể) với **mục tiêu tối ưu nội bộ**. Không tự coi mọi mục tiêu kỹ thuật là nghĩa vụ công khai.

**Quan sát và hỗ trợ sự cố.** Mã lỗi có cấu trúc, `requestId` và quy định về logging giúp truy vết tương tác xuyên hệ thống. ID yêu cầu hữu ích cho hỗ trợ, nhưng không nên vô tình tiết lộ khóa nội bộ, thông tin xác thực hoặc dữ liệu nhạy cảm qua thông báo lỗi.

Những nội dung này không có nghĩa mọi API đều cần một tài liệu vận hành đồ sộ. Mức chi tiết phải tương xứng độ quan trọng của tích hợp, rủi ro dữ liệu, số lượng bên sử dụng và chi phí khi có lỗi.

## 6. Thiết kế theo hợp đồng và kiểm tra tính đúng đắn

Một quy trình thực tế là:

1. **Xác định bên sử dụng và mục đích nghiệp vụ.** Chẳng hạn, màn hình xem tồn kho khác với thao tác xác nhận đơn hàng: bên thứ nhất chấp nhận dữ liệu gần đúng trong thời gian ngắn, bên thứ hai có thể cần đảm bảo giữ hàng để tránh bán vượt tồn.
2. **Định nghĩa giao diện và ngữ nghĩa.** Chọn phương thức, đường dẫn, tham số, schema, đơn vị đo, quy tắc xử lý `null`/thiếu trường, trạng thái thành công và lỗi. Viết ví dụ cho cả tình huống bình thường lẫn trường hợp biên.
3. **Thống nhất các điều kiện giao tiếp.** Ghi rõ xác thực, phân quyền, retry, giới hạn, độ mới dữ liệu, chính sách phiên bản và kỳ vọng vận hành cần thiết cho bên tích hợp.
4. **Ghi thành tài liệu có thể đối chiếu.** Kết hợp OpenAPI/schema với diễn giải nghiệp vụ và ví dụ; mời bên sử dụng đánh giá trước khi xây dựng để phát hiện khác biệt trong cách hiểu.
5. **Triển khai và kiểm thử theo hợp đồng.** Kiểm tra schema request/response, mã lỗi, điều kiện biên, phân quyền và hành vi nghiệp vụ. Khi đổi mã nguồn hoặc hạ tầng, chạy lại các kiểm thử này; nếu cần thay hợp đồng thì áp dụng kế hoạch phiên bản và di trú.

Ví dụ, kiểm thử schema xác nhận `availableQuantity` không âm; kiểm thử hợp đồng nghiệp vụ xác nhận SKU còn `0` vẫn trả `200`; kiểm thử quyền xác nhận một khách hàng không đọc được tồn kho của kho không được phép. Ba kiểm thử bảo vệ ba kỳ vọng khác nhau, không nên thay thế lẫn nhau.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
| --- | --- |
| “Có URL và JSON là đã có hợp đồng đầy đủ.” | Cần thêm ý nghĩa dữ liệu, điều kiện hợp lệ, lỗi, bảo mật và hành vi quan trọng. |
| “API chính là REST/HTTP.” | REST/HTTP là một cách thiết kế Web API; API còn tồn tại trong thư viện, RPC, sự kiện và các hình thức khác. |
| “Sửa nội bộ thì chắc chắn không ảnh hưởng client.” | Chỉ an toàn khi vẫn giữ đúng hành vi quan sát được và cam kết vận hành. |
| “Schema không đổi thì tương thích ngược.” | Ngữ nghĩa dữ liệu, quyền và cách xử lý lỗi cũng là thành phần của hợp đồng. |
| “OpenAPI tự động đảm bảo API hoạt động đúng.” | Đặc tả có ích cho công cụ và kiểm thử cấu trúc; cần kiểm thử thực tế, đặc biệt về nghiệp vụ và quyền. |
| “Mọi lỗi đều thử lại được.” | Chỉ thử lại khi an toàn và phù hợp ngữ nghĩa thao tác; cần kiểm soát timeout, số lần thử và tình huống lặp. |

Khi thiết kế một tích hợp mới, hãy bắt đầu bằng câu hỏi: **bên gọi cần có khả năng dựa vào những điều gì, kể cả khi cách triển khai phía cung cấp thay đổi?** Câu trả lời tạo nên hợp đồng. Giao diện là nơi những cam kết đó được sử dụng; phần triển khai là nơi bên cung cấp thực hiện chúng.
