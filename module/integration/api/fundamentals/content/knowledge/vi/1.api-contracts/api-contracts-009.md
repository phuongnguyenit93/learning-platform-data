# Chi phí của hợp đồng mơ hồ và kỳ vọng ngầm giữa các hệ thống

Trong học phần **INTEGRATION_API_FUNDAMENTALS**, API được nhìn nhận như **hợp đồng giao tiếp giữa các hệ thống**: một hệ thống gửi yêu cầu, hệ thống khác tiếp nhận, xử lý và trả kết quả theo những quy tắc có thể hiểu và kiểm chứng. Chương **API như hợp đồng giao tiếp giữa các hệ thống** bắt đầu từ một vấn đề thường bị xem nhẹ: điều gì xảy ra khi hai bên tưởng rằng họ đã thống nhất, nhưng thực ra mỗi bên đang hiểu giao diện theo một cách khác?

Chẳng hạn, tài liệu ghi “`POST /orders` tạo đơn hàng”. Nhóm tích hợp có thể hiểu rằng nếu không nhận phản hồi, họ cứ gửi lại request. Nhóm cung cấp API có thể hiểu rằng mỗi request `POST` hợp lệ đều tạo một đơn mới. Cả hai cách hiểu đều có vẻ hợp lý khi hợp đồng không nói rõ việc thử lại, nhưng kết quả có thể là **tạo đơn trùng, trừ tiền nhiều lần hoặc phải đối soát thủ công**.

Một API có endpoint hoạt động, JSON đúng cú pháp và mã HTTP hợp lệ **chưa đủ để trở thành một hợp đồng rõ ràng**. Hợp đồng phải quy định được ý nghĩa dữ liệu, trạng thái, lỗi, thời gian, quyền, thử lại và cách thay đổi giao diện mà không phá vỡ bên sử dụng.

Sau bài học, bạn có thể:

- Phân biệt **hợp đồng mơ hồ** với **kỳ vọng ngầm** và nhận diện các vị trí dễ phát sinh hiểu sai.
- Giải thích chi phí của mơ hồ qua toàn bộ vòng đời tích hợp: xây dựng, kiểm thử, vận hành, thay đổi và xử lý sự cố.
- Phân tích một chuỗi nguyên nhân từ thiếu đặc tả đến lỗi sản xuất và xác định chỗ cần làm rõ.
- Viết điều khoản hợp đồng có thể kiểm tra cho dữ liệu, HTTP, lỗi, thử lại, phiên bản và bảo mật.
- Đề xuất quy trình cộng tác giữa bên cung cấp API và bên tích hợp nhằm giảm sai lệch kỳ vọng.

## 1. Hợp đồng mơ hồ và kỳ vọng ngầm là gì?

**Hợp đồng API** là tập các cam kết mà *provider* (bên cung cấp) công bố và *consumer* (bên sử dụng) có thể dựa vào khi tích hợp. Tài liệu này thường gồm:

- Địa chỉ endpoint và phương thức HTTP.
- Cấu trúc request/response, kiểu dữ liệu, trường bắt buộc, trường tùy chọn, giá trị mặc định.
- Ngữ nghĩa nghiệp vụ của từng thao tác và từng trạng thái.
- Xác thực, phân quyền, bảo mật, giới hạn và hành vi vận hành.
- Mã lỗi, điều kiện thử lại, bảo đảm nhất quán dữ liệu.
- Quy tắc thay đổi phiên bản và khả năng tương thích.

**Mơ hồ** xuất hiện khi một mô tả cho phép nhiều cách hiểu hợp lý. Ví dụ “giá trị thời gian là ISO 8601” nhưng không chỉ rõ cần offset, có nhận giờ địa phương không, hoặc trường biểu diễn **ngày theo lịch** hay **một thời điểm tuyệt đối**.

**Kỳ vọng ngầm** là một giả định được một bên mang vào tích hợp nhưng không được xác nhận trong hợp đồng. Ví dụ:

- Consumer giả định API luôn trả thứ tự mới nhất trước; provider chưa hề cam kết thứ tự.
- Provider giả định client sẽ bỏ qua field JSON mới; client thực tế từ chối mọi field ngoài schema cũ.
- Consumer giả định `POST` có thể thử lại an toàn sau timeout; provider xử lý mỗi lần gửi như một yêu cầu mới.
- Provider giả định mã `200` đủ biểu thị thành công; consumer chỉ coi thành công khi body có `success: true`.

Kỳ vọng ngầm không nhất thiết là lỗi của một bên. Nó có thể hình thành từ framework mặc định, kinh nghiệm với API khác, tài liệu cũ, mã ví dụ hoặc trao đổi miệng. **Vấn đề là mỗi bên lập trình theo một quy tắc khác nhau mà không có cơ sở chung để kiểm chứng.**

### Ba mức độ rõ ràng

| Mức | Ví dụ mô tả | Rủi ro |
| --- | --- | --- |
| **Mơ hồ** | “API trả danh sách đơn hàng đã thanh toán.” | Không biết thế nào là “đã thanh toán”, thứ tự và phân trang ra sao |
| **Rõ nhưng chưa đủ** | “`GET /orders?status=paid` trả mảng JSON, tối đa 100 phần tử.” | Chưa nói giá trị mặc định, thứ tự, tổng số, phân trang, quyền truy cập |
| **Có thể kiểm chứng** | “`status=paid` chỉ gồm các đơn có trạng thái thanh toán `PAID`; `limit` mặc định 20, tối đa 100; sắp xếp theo `createdAt` giảm dần, sau đó theo `id`; cursor dựa trên thứ tự này.” | Có thể viết test tự động và xác định hành vi khi dữ liệu thay đổi |

Mục tiêu không phải viết mọi chi tiết nội bộ thành tài liệu, mà là **cam kết rõ những hành vi mà bên tích hợp cần dựa vào**.

## 2. Vì sao chi phí không dừng ở một lỗi lập trình?

Một điều khoản thiếu rõ ràng có thể tạo ra nhiều loại chi phí đồng thời.

| Giai đoạn | Chi phí dễ thấy | Chi phí khó thấy |
| --- | --- | --- |
| **Thiết kế** | Họp hỏi đáp, đổi tên field, viết lại mẫu JSON | Các nhóm quyết định theo giả định riêng, khó tái sử dụng |
| **Phát triển** | Sửa client/server, viết bộ chuyển đổi đặc thù | Logic phòng thủ, nhánh ngoại lệ và nợ kỹ thuật tích lũy |
| **Kiểm thử tích hợp** | Debug dữ liệu, chỉnh test, chạy lại môi trường | Lịch phát hành chậm, phụ thuộc nhóm khác |
| **Vận hành** | Ticket, cảnh báo sai, hỗ trợ đối tác | Mất niềm tin vào API, nhiều can thiệp thủ công |
| **Sự cố** | Đơn trùng, mất cập nhật, số tiền sai, downtime | Ảnh hưởng khách hàng, đối soát, kiểm toán và khôi phục dữ liệu |
| **Thay đổi** | Tái tích hợp, sửa SDK, rollback | Khó nâng phiên bản và giữ tương thích với nhiều consumer |

Một sai khác nhỏ có thể đi qua chuỗi:

```mermaid
flowchart TD
    A["Quy tắc không được ghi rõ"] --> B["Provider và consumer hiểu khác nhau"]
    B --> C["Kiểm thử chỉ dựa vào giả định riêng"]
    C --> D["Tình huống thực tế xảy ra ở production"]
    D --> E["Dữ liệu lệch, request lỗi hoặc trải nghiệm sai"]
    E --> F["Điều tra liên nhóm và sửa nóng"]
    F --> G["Bổ sung đặc tả, test hồi quy và thay đổi tích hợp"]
```

Chi phí tăng lên khi **số lượng consumer, số phiên bản, số môi trường hoặc số lớp trung gian** tăng. Một API có mười ứng dụng tích hợp có thể cần mười thay đổi client cho một quyết định ngữ nghĩa bị sửa muộn. Không thể lấy số lượng consumer làm hệ số nhân chính xác cho mọi lỗi, nhưng rõ ràng diện ảnh hưởng cần được tính đến ngay từ đầu.

### Chi phí trực tiếp và chi phí cơ hội

Giả sử một tình huống **minh họa, không phải số liệu thực tế**:

- Hai nhóm dành trung bình 3 giờ/người/tuần để điều tra cách diễn giải một số trạng thái API.
- Mỗi nhóm có 2 người thường tham gia.
- Vấn đề kéo dài 5 tuần trước khi hợp đồng được làm rõ.

Riêng thời gian điều tra là:

```text
2 nhóm × 2 người/nhóm × 3 giờ/người/tuần × 5 tuần = 60 giờ công
```

Con số 60 giờ **chưa bao gồm** sửa mã, viết lại kiểm thử, trì hoãn bản phát hành, hỗ trợ khách hàng và xử lý dữ liệu. Khi ước tính chi phí, cần tránh cộng hai lần cùng một khoảng thời gian vào nhiều hạng mục. Một cách thực tế là theo dõi riêng giờ xử lý sự cố, giờ sửa tích hợp, số lần triển khai lại, số bản ghi cần đối soát và thời gian chậm phát hành.

## 3. Các nguồn mơ hồ thường gặp trong API

Không phải mơ hồ nào cũng nằm ở schema JSON. Nhiều sai lệch nguy hiểm nhất đến từ **ngữ nghĩa** và **hành vi vận hành**.

| Điểm mơ hồ | Hai cách hiểu có thể xảy ra | Hệ quả |
| --- | --- | --- |
| Trường `price` không có đơn vị | 150000 VND hoặc 150000 đơn vị nhỏ nhất của loại tiền khác | Sai lệch số tiền |
| `createdAt` không có múi giờ | Thời gian UTC hoặc thời gian địa phương của server | Báo cáo, đối soát lệch ngày |
| `status=paid` | Đã ghi nhận thanh toán hoặc đã đối soát thành công | Các hệ thống thống kê không khớp |
| `null` và thiếu field | Cả hai là “không thay đổi” hoặc `null` là “xóa giá trị” | Xóa nhầm dữ liệu khi `PATCH` |
| Response danh sách | Có thứ tự mặc định hoặc thứ tự không được bảo đảm | Phân trang trùng/thiếu phần tử |
| Timeout khi `POST` | Chưa xử lý hoặc đã xử lý nhưng phản hồi bị mất | Tạo trùng đơn hàng |
| Lỗi nghiệp vụ | HTTP `200` cùng cờ lỗi trong body hoặc HTTP `4xx` | Client đánh dấu sai trạng thái xử lý |
| `404` cho tài nguyên không truy cập được | Tài nguyên không tồn tại hoặc bị ẩn vì quyền | Client hiển thị thông tin gây hiểu nhầm |
| Giá trị enum mới | Consumer có nhánh dự phòng hoặc chỉ hỗ trợ danh sách đóng | Client lỗi sau khi server mở rộng |
| Field mới trong response | Client bỏ qua field lạ hoặc dùng parser nghiêm ngặt | Thay đổi tưởng tương thích gây lỗi |
| Giới hạn yêu cầu | Không giới hạn hoặc rate limit theo tenant/token/IP | Bị chặn bất ngờ, retry dồn dập |
| “Thành công” | Request được nhận hoặc giao dịch đã hoàn tất | Consumer hành động trước khi dữ liệu sẵn sàng |

Một API có thể **đúng theo code hiện tại** nhưng vẫn là một hợp đồng yếu: hành vi chỉ nằm trong mã nguồn, provider không cam kết duy trì, consumer không có cách biết rằng giả định của mình đúng.

## 4. Tình huống 1: timeout và đơn hàng bị tạo trùng

Một ứng dụng bán hàng gọi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 1 }
  ]
}
```

Máy chủ đã ghi đơn `o_701` vào cơ sở dữ liệu và chuẩn bị trả `201 Created`, nhưng kết nối bị ngắt trước khi ứng dụng nhận phản hồi. Ứng dụng thấy **timeout**, tự gửi lại cùng body. Nếu mỗi lần `POST` tạo một đơn mới, máy chủ tiếp tục tạo `o_702`.

```mermaid
sequenceDiagram
    participant C as Ứng dụng bán hàng
    participant S as API đơn hàng
    participant DB as CSDL
    C->>S: POST /orders (lần 1)
    S->>DB: Tạo o_701
    DB-->>S: Thành công
    Note over S,C: Phản hồi bị mất trên đường truyền
    C->>S: POST /orders (gửi lại)
    S->>DB: Tạo o_702
    S-->>C: 201 Created / o_702
    Note over C,DB: Hai đơn cho cùng một ý định mua hàng
```

**Nguyên nhân gốc** không chỉ là mạng chập chờn. Hợp đồng thiếu câu trả lời cho các câu hỏi:

1. Khi client không nhận phản hồi, có được thử lại không?
2. Làm thế nào server biết hai request cùng đại diện cho một **ý định nghiệp vụ**?
3. Nếu cùng một yêu cầu được nhận lần thứ hai, server trả kết quả nào?
4. Giới hạn thời gian lưu dấu yêu cầu và phạm vi khóa chống trùng là gì?

Một thiết kế có thể dùng **Idempotency-Key** khi API đã hỗ trợ cơ chế đó:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: 6e9a2c0b-5e90-4c9b-9712-f7e15e1f65c3

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 1 }
  ]
}
```

Hợp đồng phải nói rõ:

- Một khóa được gắn với một ý định tạo đơn trong phạm vi nào: tenant, account hay toàn hệ thống.
- Cùng khóa và **cùng nội dung có ý nghĩa** sẽ trả lại kết quả đã lưu hay phản hồi trạng thái của lần xử lý trước.
- Cùng khóa nhưng payload khác sẽ bị từ chối theo quy tắc nào, ví dụ lỗi xung đột.
- Khóa được lưu bao lâu, cơ chế làm sạch và hành vi sau khi hết thời hạn.
- Request đồng thời cùng khóa được giải quyết an toàn ra sao.
- Consumer chỉ thử lại những lỗi nào, với backoff/jitter và giới hạn số lần như thế nào.

**Chỉ thêm header `Idempotency-Key` không bảo đảm xử lý idempotent.** Server phải triển khai lưu và đối chiếu khóa với kết quả một cách nhất quán. Nếu nghiệp vụ có thao tác trừ tiền, gửi email hoặc phát sự kiện, cần làm rõ các hiệu ứng đi kèm khi request được phát lại.

Ở đây, điều khoản rõ ràng giúp giảm chi phí **xử lý đơn trùng, hoàn tiền, đối soát và điều tra nhiều hệ thống**. Nó cũng giúp consumer xử lý timeout như một trạng thái chưa biết kết quả, thay vì suy đoán thất bại.

## 5. Tình huống 2: thiếu, rỗng và null khi cập nhật

Giả sử API hồ sơ khách hàng hỗ trợ:

```http
PATCH /v1/customers/c_100 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json

{
  "displayName": "Lan",
  "phoneNumber": null
}
```

Nếu hợp đồng không mô tả cách xử lý `null`, consumer có thể kỳ vọng “không cập nhật số điện thoại”, trong khi server theo **JSON Merge Patch** hiểu `null` là **xóa thuộc tính**. Một hệ thống khác dùng JSON object tùy chỉnh có thể hiểu `null` là gán giá trị rỗng. Kết quả là khách hàng mất số điện thoại hoặc dữ liệu không nhất quán giữa các hệ thống.

Cần phân biệt:

| Đầu vào | JSON Merge Patch | Với một hợp đồng cập nhật tùy chỉnh |
| --- | --- | --- |
| Không gửi `phoneNumber` | Giữ nguyên | Phải mô tả rõ |
| `"phoneNumber": null` | Xóa thuộc tính theo semantics của Merge Patch | Có thể xóa, gán null hoặc từ chối theo schema |
| `"phoneNumber": ""` | Đặt giá trị chuỗi rỗng nếu hợp lệ với dữ liệu đích | Có thể chấp nhận hoặc từ chối |
| `"phoneNumber": "0901234567"` | Thay giá trị mới | Thay giá trị sau khi kiểm tra |

Nếu muốn dùng JSON Patch (`application/json-patch+json`), body lại có dạng danh sách thao tác `add`, `remove`, `replace`, v.v. Không thể chỉ viết “hỗ trợ PATCH với JSON” rồi cho rằng các bên sẽ tự hiểu đúng.

Ngoài semantics của body, hợp đồng cập nhật cần xác định **các trường cho phép ghi**, điều kiện quyền, tính nguyên tử và xung đột đồng thời. Một consumer gửi yêu cầu đúng cú pháp nhưng sửa trường chỉ đọc như `createdAt` vẫn phải bị từ chối theo quy tắc đã công bố.

## 6. Tình huống 3: “trả danh sách” nhưng không có quy tắc sắp xếp

Consumer đọc:

```http
GET /v1/orders?limit=20&offset=0 HTTP/1.1
Accept: application/json
```

Tài liệu chỉ nói “trả tối đa 20 đơn hàng”. Consumer mặc định server sắp xếp theo `createdAt` giảm dần. Server lại truy vấn cơ sở dữ liệu mà **không có `ORDER BY`**. Khi dữ liệu tăng hoặc kế hoạch truy vấn thay đổi, thứ tự có thể khác; trang thứ hai có thể trùng hoặc bỏ sót bản ghi so với trang đầu.

Ngay cả khi server đã sắp xếp theo `createdAt`, nhiều bản ghi cùng timestamp vẫn cần **tie-breaker** ổn định, như `id`. Với offset pagination, tập dữ liệu thay đổi trong lúc lật trang vẫn có thể gây dịch vị trí; cursor pagination theo thứ tự ổn định có thể phù hợp hơn trong nhiều trường hợp.

Một điều khoản rõ có thể nói:

> `GET /v1/orders` trả danh sách sắp theo `createdAt DESC, id DESC`. Mặc định `limit=20`, tối đa 100. Khi dùng `nextCursor`, client phải giữ nguyên các bộ lọc và thứ tự. Cursor chỉ có hiệu lực trong thời hạn đã công bố.

Thứ tự, ràng buộc cursor và ngữ nghĩa dữ liệu trong lúc phân trang là **hành vi hợp đồng**, không thể suy ra từ cấu trúc JSON response.

## 7. Mơ hồ dữ liệu: đúng cú pháp nhưng sai ý nghĩa

Schema có thể ghi `price` là số, `createdAt` là chuỗi và `status` là enum, nhưng vẫn chưa giải quyết những câu hỏi cần thiết.

### 7.1. Đơn vị, độ chính xác và cách làm tròn

```json
{
  "amount": 150000,
  "currency": "VND"
}
```

`amount` là VND nguyên, phần trăm, số tiền đã thuế hay chưa thuế? Nếu có chiết khấu, trường biểu diễn giá trước hay sau chiết khấu? Một số tích hợp tài chính dùng **đơn vị nhỏ nhất** của đồng tiền, nhưng đơn vị nhỏ nhất khác nhau theo loại tiền. Đừng dựa vào tên trường `amount` để suy luận.

Hợp đồng nên xác định đơn vị, precision, dấu âm, cách làm tròn, quy tắc tính thuế/phí và kiểu dữ liệu để tránh sai số số thực. Với dữ liệu cần chính xác, số nguyên theo đơn vị đã quy định hoặc decimal phù hợp có thể tốt hơn tính toán trực tiếp bằng floating point.

### 7.2. Ngày theo lịch và thời điểm tuyệt đối

```json
{
  "deliveryDate": "2026-12-05",
  "createdAt": "2026-12-05T08:30:00Z"
}
```

`deliveryDate` biểu diễn **ngày theo lịch**, không nên tự chuyển nó thành một timestamp UTC rồi cộng trừ múi giờ khiến ngày đổi. `createdAt` biểu diễn **thời điểm**, nên cần quy tắc offset/timezone (ví dụ RFC 3339) và cách xử lý trường hợp thiếu offset.

Nếu một hệ thống gom báo cáo theo UTC và hệ thống khác gom theo múi giờ kinh doanh, tổng số đơn theo ngày có thể khác nhau mà không hệ thống nào gặp lỗi cú pháp. Hợp đồng phải nêu cách xác định ngày thống kê.

### 7.3. Giá trị trạng thái và vòng đời

Ví dụ `status: "paid"` chưa cho biết:

- Tiền đã được ủy quyền thanh toán, thu thành công hay đã đối soát?
- Hoàn tiền một phần có giữ trạng thái `paid` hay chuyển `partially_refunded`?
- Có được chuyển ngược trạng thái không?
- Giá trị mới có thể được thêm trong tương lai không?

Định nghĩa enum cần có **ý nghĩa nghiệp vụ**, quy tắc chuyển trạng thái và chiến lược xử lý giá trị tương lai. Với consumer nghiêm ngặt, thêm enum mới vào response có thể là thay đổi phá vỡ; cần đánh giá thực tế thay vì mặc định “chỉ thêm thì luôn an toàn”.

## 8. Mơ hồ về HTTP: thành công, lỗi và thử lại

HTTP status là một phần của hợp đồng. Nếu mọi kết quả đều trả `200 OK`, client buộc phải đoán ý nghĩa từ body, có thể khiến thư viện HTTP, gateway hoặc hệ thống giám sát đánh dấu sai trạng thái.

Bảng ví dụ cho một API tạo đơn hàng:

| Tình huống | Phản hồi có thể quy ước | Consumer nên hiểu |
| --- | --- | --- |
| Tạo thành công tài nguyên mới | `201 Created`, có `Location` nếu có URI tài nguyên | Tài nguyên đã được tạo và có thể truy xuất theo hợp đồng |
| Đã nhận yêu cầu xử lý bất đồng bộ | `202 Accepted` kèm cách theo dõi trạng thái | Chưa đồng nghĩa tác vụ đã hoàn thành |
| Body sai kiểu hoặc vi phạm ràng buộc | `400` hoặc `422` theo chính sách công bố | Sửa dữ liệu, không thử lại y nguyên |
| Chưa được xác thực | `401 Unauthorized` | Xử lý lại xác thực theo cơ chế cho phép |
| Không có quyền | `403 Forbidden` | Không cố thử lại vô hạn |
| Xung đột trạng thái | `409 Conflict` | Xem lại trạng thái, có thể cần quyết định của nghiệp vụ |
| Không thỏa `If-Match` | `412 Precondition Failed` | Đọc lại phiên bản tài nguyên trước khi cập nhật |
| Quá giới hạn | `429 Too Many Requests` | Tôn trọng `Retry-After` nếu có, giới hạn tốc độ và backoff |
| Hệ thống phụ trợ lỗi tạm thời | `5xx` thích hợp | Chỉ thử lại khi thao tác có semantics an toàn cho retry |

Các mã này là ví dụ về cách thiết kế theo HTTP; lựa chọn cuối cùng phải phù hợp ngữ nghĩa endpoint và được công bố. `429` có thể kèm `Retry-After`; sự có mặt của header này cần được diễn giải đúng theo HTTP.

Một số câu hỏi bắt buộc để loại bỏ kỳ vọng ngầm:

1. Timeout là “request chắc chắn không chạy” hay “chưa biết kết quả”? Về phía consumer, thường phải xem là **chưa biết**.
2. `202` là “đã nhận xử lý” hay “đã hoàn tất”? Theo HTTP, `202 Accepted` **không cam kết xử lý đã hoàn thành**.
3. `GET` có an toàn (*safe*) không? Có thể bị dùng để thay đổi trạng thái nghiệp vụ không? Hợp đồng cần tôn trọng ngữ nghĩa HTTP.
4. `POST` có hỗ trợ chống lặp không? Nếu có, cơ chế nào và điều kiện ra sao?
5. Server có cam kết độ trễ, giới hạn kích thước request, rate limit và chính sách thử lại không?

**Không đồng nhất lỗi mạng với lỗi nghiệp vụ.** Một kết nối thất bại có thể xảy ra sau khi server hoàn tất thao tác. Vì vậy, client cần thiết kế truy vấn trạng thái hoặc cơ chế idempotency phù hợp thay vì tự suy ra request thất bại.

## 9. Hợp đồng rõ ràng cần ghi nhận những gì?

Một hợp đồng dễ tích hợp nên được mô tả theo **những điều client cần biết để hành động đúng**:

| Nhóm cam kết | Câu hỏi cần trả lời |
| --- | --- |
| **Tài nguyên và thao tác** | Method, path, resource identity và hiệu ứng nghiệp vụ là gì? |
| **Request** | Trường nào ở path/query/header/body; kiểu, bắt buộc, default, ví dụ? |
| **Dữ liệu** | Đơn vị, độ chính xác, timezone, missing/null, enum, field chỉ đọc? |
| **Response** | Mã HTTP, header, shape, thứ tự danh sách, phân trang, trạng thái? |
| **Lỗi** | Điều kiện phát sinh, mã lỗi ổn định, vị trí field lỗi, hành động của consumer? |
| **Bảo mật** | Cơ chế xác thực, scope, quyền theo tài nguyên, dữ liệu nhạy cảm? |
| **Độ tin cậy** | Timeout, retry, idempotency, nhất quán, cập nhật đồng thời? |
| **Hiệu năng** | Giới hạn request, rate limit, kích thước trang, SLO nếu có cam kết? |
| **Tiến hóa** | Quy tắc thêm/bỏ field, enum, versioning, deprecated và thời hạn chuyển đổi? |

**Điểm mấu chốt:** không nhất thiết phải mô tả cấu trúc cơ sở dữ liệu, thuật toán nội bộ hoặc mọi chi tiết triển khai. Cần mô tả **hành vi quan sát được và bảo đảm mà hệ thống khác sẽ dựa vào**.

### Ví dụ: từ mô tả mơ hồ sang điều khoản kiểm chứng được

Mô tả mơ hồ:

> “Gửi đơn hàng qua `POST /v1/orders`. Hệ thống sẽ trả đơn hàng đã tạo. Khi lỗi, thử lại.”

Mô tả tốt hơn, dùng các lựa chọn **minh họa**:

| Khía cạnh | Cam kết được viết rõ |
| --- | --- |
| Method, endpoint | `POST /v1/orders`, `Content-Type: application/json` |
| Đầu vào | `customerId` là chuỗi; `items` là mảng không rỗng; mỗi `quantity` là số nguyên từ 1 đến 100 |
| Trường server quản lý | `id`, `createdAt` và `totalAmount` chỉ đọc, không nhận ghi từ client |
| Thành công | `201 Created`, body có `id`; `Location: /v1/orders/{id}` |
| Xác thực | Bearer token hợp lệ, có quyền tạo đơn cho `customerId` |
| Trùng yêu cầu | Hỗ trợ `Idempotency-Key`; cùng khóa/cùng nội dung trong phạm vi và thời gian công bố không tạo đơn thứ hai |
| Khóa khác nội dung | Trả lỗi xung đột theo mã đã công bố |
| Trạng thái lỗi | Lỗi cú pháp, schema, quyền, xung đột và lỗi tạm thời có status/response riêng |
| Retry | Consumer thử lại timeout theo chính sách backoff, giữ cùng khóa khi ý định nghiệp vụ không đổi |

Để test được, từng câu phải chuyển thành một ca kiểm tra. Ví dụ: gửi hai `POST` với cùng khóa và cùng body; xác nhận chỉ một đơn được tạo. Gửi cùng khóa với body khác; xác nhận hành vi xung đột. Gửi `quantity: "2"`; xác nhận bị từ chối theo schema nếu hợp đồng yêu cầu số nguyên JSON.

## 10. Biến hợp đồng thành tiêu chí kiểm tra có thể thực thi

Một tài liệu dài vẫn có thể mơ hồ nếu không thể quyết định “đúng hay sai” cho một request cụ thể. Hãy chuyển các cam kết thành **ví dụ, schema và kiểm thử**.

### 10.1. Dùng OpenAPI để chốt phần hình thức

OpenAPI có thể mô tả method, endpoint, parameter, schema request/response và mã trạng thái. Một ví dụ rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              additionalProperties: false
              properties:
                customerId:
                  type: string
                  minLength: 1
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [productId, quantity]
                    additionalProperties: false
                    properties:
                      productId:
                        type: string
                        minLength: 1
                      quantity:
                        type: integer
                        minimum: 1
                        maximum: 100
      responses:
        "201":
          description: Order created
          content:
            application/json:
              schema:
                type: object
                required: [id]
                properties:
                  id:
                    type: string
        "400":
          description: Bad request
        "401":
          description: Authentication required
        "403":
          description: Access denied
        "409":
          description: Business conflict
        "422":
          description: Input rejected by validation
```

Đoạn này cố ý chỉ mô tả **một phần hợp đồng**: nó chưa đặc tả `Authorization`, `Idempotency-Key`, quy tắc truy cập, ngữ nghĩa tổng tiền, timeout hoặc chính sách retry. Đây là minh họa rằng **schema hợp lệ không tự động trả lời mọi câu hỏi nghiệp vụ và vận hành**; những cam kết còn lại cần mô tả và kiểm thử bổ sung.

### 10.2. Dùng ví dụ phản hồi lỗi nhất quán

Có thể dùng **Problem Details for HTTP APIs**, với kiểu nội dung `application/problem+json`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order validation failed",
  "status": 422,
  "detail": "One or more order fields are invalid.",
  "errors": [
    {
      "in": "body",
      "field": "items[0].quantity",
      "code": "out_of_range",
      "message": "Quantity must be from 1 to 100."
    }
  ]
}
```

Ở ví dụ này, `errors` là **trường mở rộng do API định nghĩa**, không phải trường bắt buộc của chuẩn Problem Details. Consumer cần dựa vào **mã lỗi ổn định** thay vì phân tích văn bản thông báo `message` có thể đổi hoặc được bản địa hóa.

### 10.3. Phân loại test theo loại cam kết

| Loại test | Điều xác nhận | Ví dụ |
| --- | --- | --- |
| **Schema/contract test** | Kiểu, trường bắt buộc, mã HTTP, ví dụ response | `quantity` là số nguyên; không nhận chuỗi `"2"` |
| **Consumer-driven contract test** | Provider vẫn đáp ứng những kỳ vọng có căn cứ của consumer đã được đồng thuận | Response có `id` và `createdAt` theo định dạng được công bố |
| **Integration test** | Kết quả qua HTTP, gateway, xác thực và lưu trữ thực tế | Tạo đơn thành công và truy vấn lại |
| **Business test** | Bất biến và chuyển trạng thái nghiệp vụ | Không cập nhật đơn đã giao |
| **Failure/retry test** | Hành vi khi timeout, lặp request, xung đột | Gửi cùng Idempotency-Key không tạo bản ghi thứ hai |
| **Compatibility test** | Consumer cũ xử lý thay đổi mới theo cam kết | Thêm field tùy chọn không làm client hợp lệ bị lỗi |

**Contract test không thay thế toàn bộ integration test.** Một mock cho response đúng schema có thể không phát hiện race condition, dữ liệu phân trang thiếu ổn định, quyền truy cập sai hoặc sự cố khi thử lại qua mạng. Phải kiểm tra đúng loại bảo đảm mà hợp đồng tuyên bố.

## 11. Kỳ vọng ngầm trong phiên bản và khả năng tương thích

Khi một API phát triển, nhà cung cấp thường cho rằng “thay đổi nhỏ” không ảnh hưởng đến consumer. Nhưng mức độ tương thích phụ thuộc **cách client thực tế đọc và sử dụng dữ liệu**.

| Thay đổi | Rủi ro điển hình | Cần cân nhắc |
| --- | --- | --- |
| Thêm field tùy chọn vào response | Client dùng parser nghiêm ngặt từ chối field lạ | Hợp đồng về field mở rộng và kiểm thử client |
| Thêm enum response | Client không có nhánh xử lý giá trị mới | Dự phòng enum chưa biết, chính sách tiến hóa |
| Bỏ field hoặc đổi tên | Client mất dữ liệu cần dùng | Migration, versioning và giai đoạn hỗ trợ |
| Đổi `number` thành `string` | Hỏng deserialize và tính toán | Thường là thay đổi phá vỡ hợp đồng |
| Đổi default `limit` | Tải hệ thống và số lượng dữ liệu phản hồi thay đổi | Cân nhắc rủi ro hiệu năng, tính tương thích |
| Đổi `null` thành thiếu field | Client xử lý cập nhật hoặc hiển thị khác | Quy tắc missing/null công khai |
| Đổi ý nghĩa `status=paid` | Cùng kiểu/schema nhưng báo cáo nghiệp vụ sai | Đánh giá như thay đổi ngữ nghĩa nghiêm trọng |
| Thay đổi timeout hoặc rate limit | Client retry sai hoặc bị chặn | Công bố giới hạn, hướng dẫn chuyển đổi |

**Tương thích cú pháp không bảo đảm tương thích ngữ nghĩa.** Một trường vẫn là `string` nhưng đổi từ “thanh toán thành công” sang “đã tiếp nhận thanh toán” có thể nguy hiểm hơn cả việc đổi tên field, vì hệ thống tiếp tục chạy và tạo báo cáo sai.

Quản lý thay đổi nên bao gồm:

1. **Danh mục consumer đang dùng** và những phần hợp đồng họ dựa vào.
2. **Thông báo thay đổi**: thay đổi gì, từ ngày nào, ảnh hưởng đến hành vi nào.
3. **Thử tương thích** với dữ liệu và trường hợp biên, không chỉ happy path.
4. **Chiến lược chuyển đổi**: thêm endpoint/version mới, hỗ trợ song song, cảnh báo deprecated, mốc ngừng hỗ trợ.
5. **Khả năng quan sát sau triển khai** để phát hiện consumer chưa cập nhật.

Version trong đường dẫn như `/v1` hoặc trong media type có thể hữu ích, nhưng **chỉ gắn version không tự giải quyết mơ hồ**. Cùng một version vẫn cần tài liệu về ngữ nghĩa và chính sách thay đổi.

## 12. Bảo mật và quyền truy cập cũng là hợp đồng

Sự không rõ ràng về quyền có thể gây hậu quả vượt quá lỗi dữ liệu:

- Endpoint cho phép lấy `/v1/customers/{id}`, nhưng tài liệu không nói người gọi chỉ được xem khách hàng thuộc tenant nào.
- Provider coi `X-User-Id` do client gửi là danh tính đáng tin cậy, trong khi consumer giả định đã có kiểm tra token ở gateway.
- API trả đủ thông tin nhạy cảm trong lỗi validation và consumer vô tình ghi lỗi đó vào log bên thứ ba.
- Access token được gửi qua query vì mẫu code cũ, làm URL có thể xuất hiện trong log và lịch sử.

Hợp đồng phải nêu **cơ chế xác thực**, phạm vi ủy quyền, nguyên tắc kiểm tra quyền trên tài nguyên, chính sách dữ liệu nhạy cảm, cách ghi log và mã lỗi phù hợp. Hợp đồng không cần lộ cơ chế bảo vệ nội bộ; cần rõ bên sử dụng phải cung cấp gì và **được phép dựa vào điều gì**.

Không có quyền truy cập là trường hợp khác với ID không hợp lệ. Tuy nhiên, trong một số chính sách bảo mật, provider có thể cố ý trả `404` để tránh lộ sự tồn tại của tài nguyên. Điều này phải là quyết định có chủ đích, nhất quán và được mô tả đủ để consumer xử lý.

## 13. Hợp tác để loại bỏ giả định trước khi thành sự cố

Một quy trình thực tế giữa provider và consumer có thể thực hiện theo các bước sau:

1. **Liệt kê hành vi consumer phụ thuộc**: đâu là field quan trọng, thao tác có tiền/đơn hàng, chỗ có retry và phân trang, trường hợp thiếu dữ liệu.
2. **Ghi rõ câu hỏi còn mở**: ví dụ “`status=paid` có bao gồm hoàn tiền một phần không?” thay vì ghi “xác nhận status”.
3. **Phân biệt cam kết và chi tiết triển khai**: provider chỉ cam kết hành vi có thể duy trì; consumer không dựa vào thứ tự tình cờ trong cơ sở dữ liệu.
4. **Chốt quyết định bằng artifact chung**: OpenAPI/schema, bảng lỗi, quy tắc trạng thái và ví dụ request/response có phiên bản.
5. **Dịch quyết định thành test**: trường hợp đúng, không hợp lệ, trùng request, timeout, không đủ quyền, cập nhật đồng thời.
6. **Đánh giá thay đổi trước khi triển khai**: kiểm tra compatibility với consumer và có hướng dẫn chuyển đổi nếu thay đổi phá vỡ.
7. **Quan sát thực tế và sửa hợp đồng**: log đã lọc dữ liệu nhạy cảm, metric theo mã lỗi, phản hồi từ consumer và hồ sơ sự cố.

Một phiên thảo luận hợp đồng nên kết thúc bằng **quyết định cụ thể có thể kiểm tra**. Ví dụ: “với mọi request tạo đơn có cùng khóa và cùng payload trong phạm vi tenant và trong cửa sổ lưu khóa, server trả lại kết quả đã lưu và không tạo đơn thứ hai”. Câu này cho cả hai nhóm một tiêu chí viết mã và kiểm thử.

### Câu hỏi nên hỏi sớm

- Nếu field không có, `null` hoặc rỗng thì API làm gì?
- Đơn vị, timezone, precision, enum và chuyển trạng thái có rõ chưa?
- Client có thể gửi lại sau timeout không? Làm sao chống lặp?
- Có thứ tự, giới hạn và quy tắc phân trang được cam kết không?
- Lỗi nào cần sửa request, lỗi nào cần cấp lại quyền, lỗi nào có thể thử lại?
- Hành vi nào được phép thay đổi mà không tăng version?
- Có ví dụ hay test nào đủ để chứng minh hai bên hiểu giống nhau không?

## 14. Ưu tiên hóa rủi ro và đo hiệu quả của việc làm rõ hợp đồng

Không phải điều khoản nào cũng cần cùng mức độ đầu tư. Hãy ưu tiên nơi **hậu quả lớn, tần suất cao hoặc dễ hiểu khác nhau**.

| Mức ưu tiên | Ví dụ | Lý do |
| --- | --- | --- |
| **Rất cao** | Thanh toán, tạo đơn, cập nhật tồn kho, xóa dữ liệu, phân quyền | Sai lệch có thể tạo mất tiền, mất dữ liệu hoặc lộ thông tin |
| **Cao** | Retry, timeout, cập nhật đồng thời, trạng thái bất đồng bộ | Có thể gây lỗi khó tái hiện và khó khôi phục |
| **Trung bình** | Phân trang, định dạng ngày, đơn vị, default | Dữ liệu sai âm thầm và lỗi khi tăng quy mô |
| **Theo bối cảnh** | Thứ tự field JSON, format khoảng trắng của thông báo lỗi | Thường ít ý nghĩa nếu client tuân theo hợp đồng, nhưng có thể quan trọng với một consumer cụ thể |

Để đo cải thiện, có thể theo dõi:

- Thời gian từ lần gọi tích hợp đầu tiên tới khi consumer chạy ổn định.
- Số câu hỏi chưa có quyết định trong quá trình review hợp đồng.
- Số lỗi tích hợp xuất phát từ khác biệt diễn giải.
- Số incident cần điều tra liên nhóm, giờ công và thời gian khôi phục.
- Tỷ lệ test hợp đồng chạy trước khi phát hành và số lỗi compatibility phát hiện sớm.
- Số thao tác đối soát hoặc sửa dữ liệu thủ công sau những lần thử lại.

Các chỉ số này cần đặt trong bối cảnh quy mô và lưu lượng. Không nên kết luận “hợp đồng tốt hơn” chỉ vì số ticket thấp hơn khi lưu lượng hoặc số lượng consumer cũng giảm.

**Chi phí của việc làm rõ hợp đồng** cũng tồn tại: phải thảo luận, viết schema, test và duy trì tài liệu. Nhưng với các hành vi quan trọng, chi phí này thường dễ dự đoán và dễ kiểm soát hơn nhiều so với việc để từng consumer suy đoán rồi xử lý sai lệch khi hệ thống đã vận hành.

## 15. Bài tập tình huống

### Tình huống A: hai hệ thống đếm đơn không giống nhau

API công bố:

```http
GET /v1/orders?status=paid HTTP/1.1
Accept: application/json
```

Đội báo cáo đếm đơn đã thanh toán, đội tài chính chỉ đếm đơn đã đối soát. Hai đội đều dùng chữ “paid”. Cuối tháng, hai báo cáo có kết quả khác nhau.

**Câu hỏi:** Vấn đề là ở kiểu dữ liệu, ở cú pháp HTTP hay ở ý nghĩa nghiệp vụ? Hợp đồng cần bổ sung điều gì?

**Gợi ý:** Đây chủ yếu là **mơ hồ ngữ nghĩa**. Cần định nghĩa chính xác `paid`, phân biệt trạng thái thu tiền/đối soát/hoàn tiền, quy tắc chuyển trạng thái và thời điểm chốt dữ liệu. Khi cần, tách trạng thái thanh toán và trạng thái đối soát thành các field riêng, có test cho từng trường hợp.

### Tình huống B: cập nhật làm mất dữ liệu

Client gửi:

```http
PATCH /v1/customers/c_100 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "phoneNumber": null
}
```

Client muốn “không thay đổi số điện thoại”, nhưng server xóa trường này.

**Câu hỏi:** Hai phía đang dựa vào những kỳ vọng nào? Cần sửa gì?

**Gợi ý:** Với Merge Patch, `null` có ý nghĩa xóa; client đang diễn giải theo một hợp đồng khác. Nêu rõ media type, quy tắc missing/null, giới hạn field được phép cập nhật và bổ sung test tương thích. Client muốn giữ nguyên nên **bỏ field khỏi patch** thay vì gửi `null`.

### Tình huống C: thử lại sau mất kết nối

Một lần tạo đơn thành công trên server nhưng client timeout, rồi tự gửi lại `POST`. Hai đơn xuất hiện.

**Câu hỏi:** Sửa mỗi client để “không retry” có đủ không?

**Gợi ý:** Không nhất thiết. Bỏ retry có thể khiến client không xác nhận được kết quả khi mạng lỗi. Cần thống nhất trạng thái chưa biết, cơ chế idempotency hoặc định danh ý định nghiệp vụ, cách truy vấn trạng thái, giới hạn và điều kiện thử lại; đồng thời bảo đảm server xử lý đồng thời an toàn.

### Tình huống D: thêm enum tưởng như vô hại

Provider bổ sung `"partially_refunded"` vào field `paymentStatus`. Consumer cũ có xử lý kiểu “chỉ chấp nhận paid/unpaid”, và bắt đầu lỗi khi gặp giá trị mới.

**Câu hỏi:** Vì sao chỉ thêm một giá trị vẫn có thể phá vỡ tích hợp?

**Gợi ý:** Vì consumer có thể xem enum như tập đóng. Cần công bố chính sách tiến hóa, cách consumer xử lý giá trị chưa biết, kế hoạch phát hành và bài test compatibility.

## 16. Ghi nhớ

**Chi phí lớn nhất của hợp đồng API mơ hồ nằm ở việc mỗi hệ thống tự lấp chỗ trống bằng giả định của mình.** Những giả định đó có thể tồn tại lâu vì happy path vẫn chạy được; lỗi chỉ lộ diện khi mất kết nối, dữ liệu ở biên, phát sinh enum mới, tăng tải hoặc có cập nhật đồng thời.

Một hợp đồng tốt cần trả lời được **gửi gì, nghĩa là gì, khi nào thành công, khi nào thất bại, nên làm gì tiếp theo và điều gì được phép thay đổi**. Đưa các câu trả lời này vào đặc tả, ví dụ và test giúp chuyển việc “đoán ý nhau” thành khả năng kiểm chứng, giảm chi phí tích hợp và bảo vệ độ tin cậy, bảo mật, hiệu năng lẫn khả năng tương thích của các hệ thống.

### Chuẩn và tài liệu tham khảo

- **RFC 9110 — HTTP Semantics:** ngữ nghĩa phương thức, header, mã trạng thái, tiền điều kiện và hành vi HTTP.
- **RFC 9111 — HTTP Caching:** lưu cache và những trường hợp cần cân nhắc sự khác biệt giữa response.
- **RFC 9457 — Problem Details for HTTP APIs:** cấu trúc phản hồi lỗi có thể được client xử lý.
- **RFC 7396 — JSON Merge Patch:** ngữ nghĩa cập nhật một phần và xử lý `null`.
- **RFC 6902 — JSON Patch:** thao tác thay đổi theo danh sách patch.
- **OpenAPI Specification 3.1:** mô tả giao diện HTTP API, tham số và schema ở định dạng có cấu trúc.
