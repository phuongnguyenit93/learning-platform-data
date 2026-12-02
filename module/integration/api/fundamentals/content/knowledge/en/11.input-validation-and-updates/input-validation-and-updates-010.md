# Kiểm tra và công bố các chuyển trạng thái không được phép

Một API nhận yêu cầu cập nhật hợp lệ về mặt JSON chưa chắc được phép thực hiện cập nhật đó. Chẳng hạn, yêu cầu chuyển đơn hàng từ **draft** (bản nháp) sang **confirmed** (đã xác nhận) có thể hợp lệ, nhưng chuyển trực tiếp từ **draft** sang **delivered** (đã giao) lại bỏ qua nhiều bước nghiệp vụ. Tương tự, thao tác hủy đơn hàng đã giao có thể cần một quy trình trả hàng riêng thay vì sửa trường **status**.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là hợp đồng giao tiếp giữa các hệ thống. Vì vậy, hợp đồng cần chỉ rõ **trạng thái**, **chuyển trạng thái được phép**, **điều kiện thực hiện**, **thông báo lỗi khi bị từ chối** và **cách xử lý yêu cầu đồng thời**. Việc kiểm tra chỉ ở giao diện client là không đủ: mọi hệ thống tích hợp phải được server kiểm tra theo cùng một quy tắc.

## 1. Trạng thái và chuyển trạng thái là một phần của hợp đồng

**Trạng thái** mô tả giai đoạn hiện tại của một tài nguyên; **chuyển trạng thái** là một thao tác thay đổi giai đoạn đó theo quy tắc nghiệp vụ. Một thuộc tính có tên **status** chỉ là cách biểu diễn trạng thái. Ý nghĩa thực nằm ở quy tắc chuyển đổi mà API cam kết.

Giả sử hệ thống quản lý đơn hàng có năm trạng thái:

| Trạng thái | Ý nghĩa nghiệp vụ | Ví dụ thao tác tiếp theo |
| --- | --- | --- |
| **draft** | Đơn hàng còn đang được chỉnh sửa | Xác nhận hoặc hủy |
| **confirmed** | Đơn hàng đã được chấp nhận xử lý | Bắt đầu giao hàng hoặc hủy nếu còn đủ điều kiện |
| **shipping** | Đơn đã được bàn giao cho đơn vị vận chuyển | Xác nhận đã giao |
| **delivered** | Đơn đã hoàn tất giao hàng | Không có chuyển trạng thái thông thường trong mô hình này |
| **cancelled** | Đơn đã bị hủy | Không có chuyển trạng thái thông thường trong mô hình này |

Đây là **mô hình minh họa**, không phải vòng đời bắt buộc của mọi đơn hàng. Các hệ thống thật có thể có trạng thái thanh toán, hoàn tiền, trả hàng, giao thất bại hoặc tạm giữ; cần tách chúng thành trạng thái hoặc quy trình phù hợp thay vì nhồi mọi ý nghĩa vào một trường.

Sơ đồ trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm
    draft --> cancelled: cancel
    confirmed --> shipping: start_shipping
    confirmed --> cancelled: cancel
    shipping --> delivered: mark_delivered
    delivered --> [*]
    cancelled --> [*]
~~~

Mỗi mũi tên đại diện cho **một thao tác được phép về mặt mô hình**. Mũi tên chưa thể hiện mọi điều kiện nghiệp vụ: **confirmed → shipping** vẫn có thể bị từ chối nếu chưa đủ điều kiện xuất kho.

### 1.1. Bảng chuyển trạng thái

Một bảng chuyển trạng thái giúp đội thiết kế, phát triển, kiểm thử và bên tích hợp hiểu giống nhau:

| Trạng thái hiện tại | Thao tác | Trạng thái đích | Điều kiện bổ sung |
| --- | --- | --- | --- |
| **draft** | **confirm** | **confirmed** | Có ít nhất một dòng hàng, giá hợp lệ, địa chỉ giao hàng đầy đủ |
| **draft** | **cancel** | **cancelled** | Người gọi có quyền hủy đơn |
| **confirmed** | **start_shipping** | **shipping** | Đã hoàn tất các điều kiện thanh toán/kho vận theo chính sách |
| **confirmed** | **cancel** | **cancelled** | Chưa bàn giao vận chuyển và có quyền hủy |
| **shipping** | **mark_delivered** | **delivered** | Có xác nhận giao hàng hợp lệ |
| **delivered**, **cancelled** | Các thao tác trên | Không chuyển | Trạng thái kết thúc trong mô hình ví dụ |

Các cặp không xuất hiện trong bảng phải được xử lý theo quy tắc đã công bố. Ví dụ **draft → shipping**, **shipping → draft**, **delivered → cancelled** là chuyển trạng thái không được phép trong mô hình này. Nếu cần xử lý ngoại lệ như trả hàng hoặc hoàn tiền, API nên cung cấp **nghiệp vụ riêng**, với điều kiện và lịch sử riêng.

### 1.2. Phân biệt “không có mũi tên” với “chưa đủ điều kiện”

Hai tình huống đều khiến cập nhật bị từ chối nhưng khác nhau về ý nghĩa:

- **Chuyển không được định nghĩa:** Đơn hàng đang **draft**, client yêu cầu **mark_delivered**. Không có chuyển đổi trực tiếp như vậy trong vòng đời.
- **Chuyển được định nghĩa nhưng guard không đạt:** Đơn hàng **confirmed**, client yêu cầu **start_shipping**, nhưng hệ thống chưa giữ hàng trong kho. Chuyển đổi được hỗ trợ song điều kiện hiện tại chưa đáp ứng.

**Guard** là điều kiện phải đúng trước khi chuyển trạng thái xảy ra. Guard có thể phụ thuộc trường của tài nguyên, quyền người gọi, tài nguyên liên quan, thời gian hoặc kết quả hệ thống khác. Mã lỗi và hướng khắc phục nên giúp client phân biệt hai trường hợp.

## 2. Những gì server phải kiểm tra trước khi chuyển

Kiểm tra chuyển trạng thái là một bước trong chuỗi xác thực yêu cầu. Chỉ kiểm tra trường **status** có thuộc tập giá trị hợp lệ là chưa đủ.

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cú pháp và schema** | JSON có đọc được, trường có đúng kiểu và đúng định dạng? | **status** phải là string; payload không chứa trường lạ nếu hợp đồng cấm |
| **Giá trị miền** | Tên trạng thái hoặc tên thao tác có được hỗ trợ? | Không chấp nhận **status: "teleported"** |
| **Xác thực và phân quyền** | Ai đang gọi, người này được thao tác trên tài nguyên này không? | Người mua không được đánh dấu đơn hàng đã giao |
| **Trạng thái nguồn** | Thao tác có được phép từ trạng thái hiện tại? | Không **confirm** khi đơn đã **cancelled** |
| **Điều kiện nghiệp vụ (guard)** | Tài nguyên và hệ thống liên quan đã sẵn sàng? | Không giao khi địa chỉ hoặc tồn kho chưa hợp lệ |
| **Phiên bản và đồng thời** | Tài nguyên có thay đổi từ lần client đọc gần nhất? | Yêu cầu có **If-Match** nhưng ETag đã cũ |
| **Tính toàn vẹn và tác dụng phụ** | Việc chuyển có thể được ghi nhận nhất quán và phát sinh sự kiện đúng lúc? | Không phát sự kiện giao hàng khi cập nhật trạng thái thất bại |

Thứ tự kiểm tra cụ thể có thể thay đổi theo chính sách bảo mật. Ví dụ API có thể che giấu sự tồn tại của tài nguyên ngoài quyền truy cập bằng **404 Not Found**. Tuy nhiên, **mọi đường cập nhật đều phải thực thi đầy đủ các bất biến liên quan**; không được chỉ dựa vào khả năng ẩn nút trên giao diện.

**Bất biến (invariant)** là điều kiện hệ thống phải duy trì. Chẳng hạn, “đơn hàng ở trạng thái **shipping** phải có ít nhất một bản ghi bàn giao vận chuyển hợp lệ”. Guard kiểm tra khả năng bắt đầu thao tác; invariant cần tiếp tục đúng sau khi giao dịch hoàn tất.

### 2.1. Không tin vào trạng thái do client khai báo

Client có thể gửi:

~~~json
{
  "expected_status": "draft",
  "target_status": "confirmed"
}
~~~

Trường **expected_status** chỉ là thông tin client kỳ vọng, không chứng minh đơn hàng thật sự đang ở **draft**. Server phải đọc trạng thái hiện hành từ nguồn có thẩm quyền và thực hiện kiểm tra vào lúc ghi. Nếu hai người đồng thời xác nhận/hủy một đơn, kiểm tra ở đầu request rồi cập nhật vô điều kiện có thể tạo ra kết quả sai.

### 2.2. Quyền thao tác không đồng nghĩa với quyền sửa trực tiếp trường status

Một tài khoản được phép sửa địa chỉ giao hàng khi đơn còn **draft** không có nghĩa tài khoản đó được phép gửi **status: "delivered"**. Hợp đồng cập nhật nên chỉ định rõ trường nào có thể sửa trực tiếp và hành động nghiệp vụ nào yêu cầu endpoint riêng.

## 3. Công bố thao tác chuyển trạng thái trong thiết kế API

Có hai phong cách thường gặp; cần chọn nhất quán theo nghiệp vụ:

### 3.1. Endpoint thao tác nghiệp vụ

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"expected_version": 7}
~~~

Endpoint **confirm** diễn đạt rõ hành động, cho phép server kiểm tra guard, ghi lịch sử và kích hoạt quy trình sau xác nhận. Trường **expected_version** là tiền điều kiện **do hợp đồng ứng dụng định nghĩa**: server chỉ cho phép thực hiện khi phiên bản đơn hàng còn là 7. Nếu API chọn cơ chế khác, body có thể thay đổi hoặc được bỏ hẳn. Cách đặt URI là lựa chọn thiết kế, không phải một yêu cầu bắt buộc của HTTP.

Ví dụ phản hồi khi xác nhận thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": {
    "id": "ord_901",
    "status": "confirmed",
    "version": 8,
    "confirmed_at": "2026-11-27T08:00:00Z"
  }
}
~~~

Nếu hành động tạo ra một tài nguyên con mới, chẳng hạn một yêu cầu vận chuyển, API cũng có thể biểu diễn kết quả bằng tài nguyên đó và trả trạng thái HTTP phù hợp. Nếu công việc được nhận nhưng chưa hoàn tất, nên dùng một hợp đồng bất đồng bộ như **202 Accepted** kèm tài nguyên theo dõi, thay vì báo **delivered** khi giao hàng chưa xảy ra.

### 3.2. Cập nhật trạng thái qua PATCH

Một số API dùng:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{"status": "confirmed"}
~~~

Cách này có thể phù hợp nếu API định nghĩa **status** là trường được phép cập nhật bằng PATCH và mọi guard vẫn được thực thi. Content-Type **application/merge-patch+json** có ngữ nghĩa riêng theo JSON Merge Patch; không nên dùng nó cho body tùy ý mà không tuân theo hợp đồng đó. Vì URI đích của PATCH là **/v1/orders/ord_901**, **If-Match** có thể được kiểm tra trực tiếp với ETag của biểu diễn đơn hàng được trả từ GET cùng URI.

**Lưu ý về HTTP precondition:** **If-Match** được đánh giá theo biểu diễn của **tài nguyên đích trong request**. Nếu gửi **POST /v1/orders/ord_901/confirm**, URI đích là đường dẫn **/confirm**; không thể mặc định dùng ETag của **GET /v1/orders/ord_901** để áp dụng điều kiện HTTP chuẩn cho URI khác. Vì vậy ví dụ endpoint hành động ở trên dùng **expected_version** và phải công bố ý nghĩa riêng của nó. Với endpoint PATCH trên tài nguyên đơn hàng, có thể dùng trực tiếp **If-Match** theo HTTP.

| Tiêu chí | **POST /orders/{id}/confirm** | **PATCH /orders/{id}** |
| --- | --- | --- |
| Ý nghĩa nổi bật | Hành động nghiệp vụ cụ thể | Thay đổi trạng thái hoặc trường của tài nguyên |
| Tham số riêng theo hành động | Dễ biểu diễn, ví dụ lý do hủy | Cần quy định rõ schema và ngữ nghĩa khi cập nhật |
| Kiểm soát trạng thái | Kiểm tra theo hành động | Vẫn phải kiểm tra cùng quy tắc |
| Rủi ro khi dùng sai | Nhiều endpoint nếu quá nhiều hành động nhỏ | Dễ trở thành cơ chế sửa **status** tùy ý nếu thiếu ràng buộc |

**Không nên cho phép client tự ghi bất kỳ giá trị status nào chỉ vì schema khai báo status là enum.** Enum kiểm tra tập giá trị, không kiểm tra mũi tên hợp lệ hoặc điều kiện tại thời điểm cập nhật.

## 4. Trả lỗi có cấu trúc khi không được phép chuyển

Thông báo như **"Cannot update"** quá mơ hồ để client quyết định nên tải lại, sửa dữ liệu hay liên hệ quản trị viên. Một hợp đồng lỗi tốt phân biệt **chuyển không hợp lệ**, **guard chưa đạt**, **thiếu quyền** và **xung đột phiên bản**.

### 4.1. HTTP status phù hợp theo bản chất lỗi

| Tình huống | Mã HTTP thường dùng | Ý nghĩa xử lý |
| --- | --- | --- |
| JSON hỏng hoặc body sai cú pháp | **400 Bad Request** | Sửa cấu trúc request |
| Thiếu hoặc không hợp lệ thông tin xác thực | **401 Unauthorized** | Xác thực lại |
| Đã xác thực nhưng không có quyền thực hiện hành động | **403 Forbidden** | Không tự động thử bằng một hành động tương đương |
| Không tìm thấy tài nguyên trong phạm vi được phép công bố | **404 Not Found** | Kiểm tra ID/phạm vi truy cập |
| Trạng thái hiện tại không cho phép chuyển đổi được yêu cầu | **409 Conflict** | Đọc trạng thái mới nhất và đánh giá lại hành động |
| Nội dung hợp lệ về cú pháp nhưng vi phạm ràng buộc nghiệp vụ thuộc request | **422 Unprocessable Content** | Sửa dữ liệu hoặc điều kiện được báo; ranh giới với 409 phải được công bố nhất quán |
| **If-Match** không khớp ETag của tài nguyên đích | **412 Precondition Failed** | Đọc lại biểu diễn và quyết định có gửi yêu cầu mới hay không |
| API yêu cầu tiền điều kiện nhưng client không gửi | **428 Precondition Required** | Gửi tiền điều kiện theo hợp đồng |

Mã **409 Conflict** thường đặc biệt hữu ích cho **chuyển không hợp lệ theo trạng thái hiện tại**. **422** có thể phù hợp khi payload có ý nghĩa hợp lệ về cú pháp nhưng thiếu hoặc sai thông tin nghiệp vụ có thể sửa, chẳng hạn yêu cầu xác nhận chứa ngày giao mong muốn không được chấp nhận. Một số API chọn **409** cho cả guard không đạt vì tài nguyên hiện chưa sẵn sàng. Điều quan trọng là quy ước rõ ràng và ổn định, không phân loại tùy tiện theo từng endpoint.

### 4.2. Ví dụ lỗi chuyển trạng thái

Client gửi lệnh xác nhận nhưng đơn hàng đã bị hủy:

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"expected_version": 8}
~~~

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-state-transition",
  "title": "Invalid state transition",
  "status": 409,
  "detail": "Đơn hàng đã bị hủy nên không thể xác nhận.",
  "instance": "/v1/problems/req_73",
  "code": "ORDER_TRANSITION_NOT_ALLOWED",
  "current_state": "cancelled",
  "requested_action": "confirm",
  "allowed_actions": [],
  "request_id": "req_73"
}
~~~

Cấu trúc trên sử dụng **Problem Details** theo RFC 9457 với media type **application/problem+json**. Các thành viên chuẩn **type**, **title**, **status**, **detail**, **instance** có vai trò khác với các trường mở rộng do API định nghĩa như **code**, **current_state**, **requested_action**, **allowed_actions**, **request_id**.

Trong ví dụ:

- **code** là mã máy đọc ổn định để client phân nhánh xử lý; nội dung **detail** phục vụ con người và có thể được bản địa hóa.
- **current_state** phản ánh trạng thái mà server xác định khi kiểm tra, giúp giải thích xung đột.
- **allowed_actions** chỉ nên chứa những hành động có thể công bố cho người gọi ở ngữ cảnh đó. Nếu tiết lộ quyền hoặc trạng thái là nhạy cảm, có thể bỏ trường này.
- **request_id** giúp đối chiếu log vận hành; client không nên dựa vào nó để quyết định logic nghiệp vụ.

**type** là URI định danh loại lỗi theo quy ước công bố của API. Trong sản phẩm thật, nên dùng một URI ổn định và tài liệu hóa loại lỗi; địa chỉ miền **example.test** ở đây chỉ dùng để minh họa.

Nếu dùng định dạng lỗi riêng thay vì Problem Details, cần công bố schema, media type và quy tắc ổn định tương đương. Không nên để cùng một lỗi thay đổi tùy tiện giữa chuỗi text, JSON tự do và HTML.

### 4.3. Ví dụ lỗi do thiếu điều kiện nghiệp vụ

Đơn hàng đang **confirmed**, nhưng kho chưa xác nhận đã giữ hàng. Server có thể trả:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/business-prerequisite",
  "title": "Business prerequisite not satisfied",
  "status": 409,
  "detail": "Chưa thể bắt đầu giao hàng vì hàng chưa được giữ trong kho.",
  "code": "INVENTORY_RESERVATION_REQUIRED",
  "current_state": "confirmed",
  "requested_action": "start_shipping"
}
~~~

Thông báo này cho biết **hành động có thể hợp lệ ở trạng thái confirmed**, nhưng chưa đạt guard. Không nên cố gắng giải quyết bằng cách đổi thẳng **status** sang **shipping**; cần hoàn tất bước nghiệp vụ kho hoặc dùng quy trình hỗ trợ tương ứng.

## 5. Chống xung đột khi nhiều hệ thống cập nhật cùng lúc

Hai yêu cầu có thể đều đọc được **status = draft** rồi lần lượt gửi **confirm** và **cancel**. Nếu server chỉ kiểm tra ở đầu request rồi ghi trạng thái mới, cả hai có thể tưởng mình đã thành công. Kết quả cuối cùng có nguy cơ không khớp sự kiện đã phát hoặc các thay đổi phụ thuộc.

### 5.1. ETag và If-Match

Khi client đọc đơn hàng:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-901-v7"

{"data": {"id": "ord_901", "status": "draft", "version": 7}}
~~~

Client gửi yêu cầu cập nhật trực tiếp lên **chính URI đơn hàng**, kèm phiên bản biểu diễn đã đọc:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{"status": "confirmed"}
~~~

Nếu có yêu cầu khác cập nhật đơn hàng lên phiên bản 8 trước khi lệnh được áp dụng, **If-Match** không còn khớp. Server trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-representation",
  "title": "Precondition failed",
  "status": 412,
  "code": "ORDER_VERSION_MISMATCH",
  "detail": "Đơn hàng đã thay đổi kể từ lần đọc trước."
}
~~~

**If-Match** sử dụng điều kiện so khớp ETag theo HTTP, thường dùng để ngăn ghi đè thay đổi của người khác. Server phải kiểm tra điều kiện **ngay trong quá trình quyết định cập nhật**, không chỉ so sánh một lần rồi ghi vô điều kiện. ETag là validator của biểu diễn được trả; nếu phát sinh từ phiên bản nội bộ, server vẫn phải bảo đảm quy tắc validator của HTTP phù hợp với tài nguyên/biểu diễn đó.

Với endpoint hành động **POST /orders/{id}/confirm**, hợp đồng có thể dùng **expected_version** để kiểm tra cùng một kiểu xung đột theo quy tắc ứng dụng. Không được giả định **version** chỉ mang tính hiển thị mà đồng thời tự chống xung đột; server phải kiểm tra nó nguyên tử khi ghi. Một lỗi không khớp **expected_version** có thể được công bố bằng **409 Conflict** và mã ứng dụng riêng, trong khi lỗi **If-Match** HTTP không khớp được phản hồi bằng **412**.

### 5.2. Phân biệt 412 và 409 trong cùng một luồng

- **412 Precondition Failed:** điều kiện HTTP **If-Match** trên tài nguyên đích thất bại.
- **409 Conflict:** hành động không phù hợp với trạng thái hoặc guard của tài nguyên; với điều kiện phiên bản ở tầng ứng dụng, API cũng có thể công bố một mã **409** riêng khi phiên bản kỳ vọng không khớp.

Chẳng hạn đơn hàng đang **cancelled** ở phiên bản 8, client cố gửi **POST /confirm** kèm **expected_version: 8**: đây là xung đột trạng thái **409**, không phải lỗi phiên bản. Với PATCH cùng URI đơn hàng và **If-Match** hiện hành, hành động chuyển trái quy tắc cũng gây xung đột trạng thái **409**.

### 5.3. Kiểm tra và cập nhật nguyên tử

Một mô hình triển khai là cập nhật có điều kiện trong transaction:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1,
    confirmed_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

Nếu **số dòng bị cập nhật = 0**, server phải kiểm tra nguyên nhân theo chính sách (không có tài nguyên, trạng thái không phù hợp, phiên bản cũ, hoặc quyền), rồi trả lỗi tương ứng. Câu SQL chỉ minh họa **kiểm tra trạng thái và version trong cùng một thao tác ghi**; các guard như dòng hàng, quyền truy cập, tồn kho và log sự kiện cần được thực thi trong ranh giới nhất quán thích hợp.

Với hoạt động có tác dụng phụ, chẳng hạn phát sự kiện **OrderConfirmed** sang hệ thống kho, không nên phát sự kiện thành công trước khi cập nhật đơn hàng được ghi nhận. Một lựa chọn là ghi sự kiện vào **transactional outbox** cùng transaction rồi chuyển tiếp sau khi commit. Nếu thao tác trải qua nhiều service, cần thiết kế điều phối và xử lý lỗi/đền bù phù hợp; một transaction SQL riêng lẻ không bảo đảm tính nguyên tử trên toàn hệ thống phân tán.

## 6. Xử lý yêu cầu lặp và tính idempotent

Khi kết nối timeout, client không biết lệnh xác nhận đơn hàng đã được áp dụng hay chưa. Nếu gửi lại, server có thể thấy trạng thái đã chuyển sang **confirmed**. Có ba trường hợp cần phân biệt:

1. **Gửi lại cùng một yêu cầu đã thực hiện thành công:** client muốn biết kết quả trước đó.
2. **Gửi một yêu cầu mới khi trạng thái đã đổi:** hành động mới có thể không hợp lệ và phải bị từ chối.
3. **Gửi yêu cầu trùng trong lúc lệnh đầu đang xử lý:** server cần tránh tạo nhiều lần tác dụng phụ.

Một API dùng **Idempotency-Key** có thể cho phép client gửi khóa duy nhất cho một thao tác:

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Idempotency-Key: "confirm-ord_901-client_17"
Content-Type: application/json

{"expected_version": 7}
~~~

Đây là **cơ chế chỉ có ý nghĩa nếu API thực sự hỗ trợ và công bố quy tắc**: phạm vi duy nhất của khóa, thời hạn lưu, cách so sánh payload, phản hồi khi cùng khóa nhưng khác nội dung, và hành vi với yêu cầu đang chạy. Với cùng khóa và cùng payload, server có thể trả lại kết quả đã lưu theo hợp đồng, tránh xác nhận trùng hoặc gửi sự kiện trùng.

Không có cơ chế này, đừng mặc định lặp lại POST là an toàn. Một số endpoint có thể chủ động thiết kế **confirm** là thao tác idempotent về mặt trạng thái, nhưng vẫn phải kiểm soát việc gửi sự kiện và các tác dụng phụ để không lặp.

**Một retry sau 409 hoặc 412 không nên được thực hiện mù quáng.** Client cần đọc lại trạng thái mới nhất, kiểm tra lại ý định người dùng và chỉ gửi thao tác mới nếu vẫn phù hợp.

## 7. Công bố các chuyển trạng thái cho client

Không chỉ công bố danh sách giá trị enum. Một tài liệu API hoàn chỉnh nên cung cấp:

| Nội dung hợp đồng | Câu hỏi client cần trả lời |
| --- | --- |
| **Danh sách trạng thái** và ý nghĩa | **confirmed** khác **shipping** ở điểm nào? |
| **Bảng chuyển trạng thái** hoặc sơ đồ | Từ **draft** có thể chuyển đi đâu? |
| **Hành động tương ứng** với HTTP method và URI | Muốn xác nhận phải gửi request nào? |
| **Quyền và guard** | Người gọi nào được hủy? Điều kiện nào phải hoàn tất? |
| **Trường đầu vào và schema** | Khi hủy có cần lý do hoặc mã nghiệp vụ? |
| **Các phản hồi thành công/lỗi** | Khi bị từ chối client nhận mã nào và xử lý ra sao? |
| **Điều kiện đồng thời** | Có bắt buộc **If-Match** hay version không? |
| **Hành vi yêu cầu lặp** | Có hỗ trợ **Idempotency-Key** và trong bao lâu? |
| **Trạng thái kết thúc/ngoại lệ** | Đơn đã giao muốn trả hàng phải dùng quy trình nào? |
| **Tác vụ bất đồng bộ** | Khi nào hành động được coi là hoàn tất? |

Ví dụ một trích đoạn OpenAPI 3.1 cho thao tác xác nhận:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders/{orderId}/confirm:
    post:
      summary: Xác nhận đơn hàng từ trạng thái draft
      description: >
        Đơn hàng phải đủ điều kiện xác nhận và expected_version phải
        khớp phiên bản hiện hành. Nếu trạng thái, guard hoặc phiên bản
        không cho phép chuyển, trả 409 với mã lỗi tương ứng.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version]
              properties:
                expected_version:
                  type: integer
                  minimum: 0
      responses:
        '200':
          description: Đơn hàng đã được xác nhận
        '403':
          description: Không có quyền xác nhận
        '404':
          description: Không tìm thấy đơn hàng được phép truy cập
        '409':
          description: Trạng thái, guard hoặc expected_version không cho phép xác nhận
          content:
            application/problem+json:
              schema:
                type: object
                required: [type, title, status, code]
                properties:
                  type:
                    type: string
                  title:
                    type: string
                  status:
                    type: integer
                  code:
                    type: string
~~~

Đoạn OpenAPI chỉ minh họa cách công bố thao tác và lỗi; khi triển khai thật cần thêm schema của phản hồi thành công, xác thực, ví dụ và các quy tắc nghiệp vụ trong tài liệu. Không nên xem một tập giá trị **enum** là đủ để mô tả vòng đời.

### 7.1. Allowed actions trong response

Một số API trả về các thao tác mà client có thể đề xuất tại thời điểm đọc:

~~~json
{
  "data": {
    "id": "ord_901",
    "status": "confirmed",
    "allowed_actions": ["cancel", "start_shipping"]
  }
}
~~~

Trường **allowed_actions** có thể giúp giao diện quyết định hiển thị nút phù hợp, nhưng chỉ là **gợi ý tại thời điểm trả response**. Sau đó quyền, trạng thái hoặc guard có thể thay đổi; server vẫn phải kiểm tra lại mỗi request. Nếu guard phụ thuộc hệ thống ngoài chưa sẵn sàng, API cần nói rõ trường này thể hiện **hành động tiềm năng** hay **hành động có thể thực hiện ngay**.

Tránh để **allowed_actions** tiết lộ hành động quản trị hoặc thông tin trạng thái mà người gọi không có quyền biết.

### 7.2. Mã lỗi ổn định và có tài liệu

Các mã máy đọc nên mô tả nguyên nhân đủ cụ thể, chẳng hạn:

- **ORDER_TRANSITION_NOT_ALLOWED**: chuyển trạng thái không nằm trong đồ thị cho phép.
- **INVENTORY_RESERVATION_REQUIRED**: thiếu điều kiện giữ hàng.
- **ORDER_VERSION_MISMATCH**: tiền điều kiện hoặc phiên bản không khớp.
- **ORDER_ACTION_FORBIDDEN**: người gọi không được thực hiện hành động.

Mỗi mã cần có ý nghĩa, HTTP status và hướng xử lý được công bố. Khi đổi câu chữ trong **detail** hoặc dịch sang ngôn ngữ khác, client vẫn có thể phân nhánh theo **code**.

## 8. Các trường hợp biên cần xử lý có chủ đích

| Tình huống | Nguyên tắc xử lý | Rủi ro nếu làm sai |
| --- | --- | --- |
| Lệnh **confirm** đến hai lần | Xác định rõ chính sách replay hoặc idempotency | Phát sự kiện/xuất hóa đơn trùng |
| **cancel** và **start_shipping** đến đồng thời | Chỉ một chuyển đổi phù hợp được commit; yêu cầu còn lại nhận trạng thái/lỗi đúng | Đơn vừa giao vừa bị hủy |
| Yêu cầu chuyển đến chính trạng thái hiện tại | Quy định là no-op, replay hợp lệ hay lỗi; không mặc định một lựa chọn cho mọi hành động | Client không biết thao tác đã xảy ra hay chưa |
| Đơn đã **delivered** nhưng cần hoàn hàng | Dùng quy trình trả hàng/điều chỉnh riêng | Phá hủy ý nghĩa lịch sử của **delivered** |
| Nhập trạng thái không tồn tại | Từ chối theo schema/giá trị miền, chẳng hạn 400 hoặc 422 theo hợp đồng | Tạo dữ liệu ngoài mô hình |
| Trạng thái được hỗ trợ nhưng người gọi không có quyền | Kiểm tra authorization và trả lỗi theo chính sách công bố | Leo thang quyền bằng sửa **status** |
| Guard phụ thuộc tồn kho ở service khác | Kiểm tra ở ranh giới nhất quán phù hợp, xử lý thay đổi/timeout | Giao hàng khi chưa đủ tồn kho |
| Sự kiện đến sai thứ tự qua hàng đợi | Dùng version, thứ tự sự kiện hoặc quy tắc giảm sai lệch | Trạng thái cũ ghi đè trạng thái mới |
| Thao tác chạy lâu | Phân biệt đã nhận xử lý với đã hoàn tất | Client hiểu **202** là giao dịch đã xong |
| Quy tắc đổi theo thời gian | Phiên bản hóa/công bố quy tắc và cân nhắc đơn đang xử lý | Tính hợp lệ khác nhau mà bên tích hợp không biết |

### 8.1. Sự kiện đến muộn không phải lệnh cập nhật hợp lệ

Trong tích hợp bất đồng bộ, service vận chuyển có thể gửi **ShippingStarted** sau khi một event khác đã xác nhận đơn **delivered**. Không nên mù quáng gán **status = shipping** theo thứ tự nhận được. Consumer cần sử dụng thứ tự/phiên bản nguồn hoặc logic chuyển trạng thái phù hợp và xử lý event cũ, trùng hoặc không hợp lệ theo hợp đồng event.

### 8.2. Quyền quản trị và chuyển trạng thái đặc biệt

Người quản trị đôi khi cần sửa dữ liệu đã bị kẹt. Nếu có chức năng override, nên công bố nó thành **hành động có quyền riêng**, yêu cầu lý do và lưu audit, thay vì âm thầm bỏ qua các guard của endpoint thông thường.

### 8.3. Tách các trục trạng thái độc lập

Trạng thái đơn hàng, thanh toán và vận chuyển có thể thay đổi độc lập ở mức nhất định. Ví dụ:

~~~json
{
  "order_status": "confirmed",
  "payment_status": "authorized",
  "shipping_status": "not_started"
}
~~~

Điều này có thể rõ ràng hơn một enum khổng lồ kiểu **confirmed_paid_unshipped**. Tuy nhiên, các bất biến xuyên trạng thái vẫn cần được kiểm tra: **shipping_status = shipped** có thể yêu cầu **payment_status** phù hợp. Trạng thái tách riêng không đồng nghĩa các luồng nghiệp vụ hoàn toàn độc lập.

## 9. Kiểm thử hợp đồng và logic chuyển trạng thái

Kiểm thử chỉ một đường thành công sẽ bỏ sót phần quan trọng nhất của bài toán. Với sơ đồ năm trạng thái ở trên, nên có kiểm thử theo **ma trận nguồn × thao tác**, kết hợp các trường hợp guard, quyền và đồng thời.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| **draft + confirm**, đủ dữ liệu và quyền | Chuyển thành **confirmed** một lần, version tăng, ghi sự kiện đúng |
| **draft + start_shipping** | Bị từ chối, trạng thái và version không đổi |
| **cancelled + confirm** | Trả lỗi chuyển không được phép, không phát sự kiện xác nhận |
| **confirmed + start_shipping**, thiếu giữ hàng | Trả lỗi guard, không tạo giao hàng |
| Người gọi thiếu quyền + cancel | Từ chối theo chính sách authorization |
| **If-Match** cũ | **412**, không ghi đè dữ liệu mới |
| Hai request cạnh tranh cùng phiên bản | Tối đa một chuyển đổi thắng; request còn lại nhận kết quả phù hợp |
| Gửi lặp cùng **Idempotency-Key** (nếu hỗ trợ) | Không lặp tác dụng phụ; phản hồi theo hợp đồng replay |
| Gửi cùng key nhưng payload khác | Từ chối hoặc báo lỗi theo chính sách idempotency đã công bố |
| Event cũ/trùng từ hệ thống khác | Không đảo ngược trạng thái hoặc ghi tác dụng phụ không phù hợp |

Kiểm thử nên quan sát cả **trạng thái cuối**, **version**, **audit**, **event/outbox** và **mã lỗi**. Một test chỉ khẳng định HTTP status đúng chưa chứng minh rằng giao dịch không tạo ra tác dụng phụ sai.

## 10. Quy trình thiết kế cho một trạng thái mới

Khi muốn bổ sung trạng thái **on_hold** (tạm giữ) vào đơn hàng, trước hết hãy viết rõ ý nghĩa nghiệp vụ. Sau đó:

1. Xác định **on_hold** được đi vào từ trạng thái nào và có thể thoát sang trạng thái nào; phân biệt tạm giữ tự động với tạm giữ bởi nhân viên.
2. Liệt kê **guard**, quyền và tác dụng phụ của từng chuyển đổi, chẳng hạn yêu cầu lý do hoặc thời điểm hết hạn.
3. Chọn endpoint hành động hoặc PATCH phù hợp, schema request và response; công bố lỗi **409**, **403** và **412** khi dùng tiền điều kiện HTTP, cùng các mã lỗi máy đọc.
4. Bảo đảm các thao tác cập nhật bảo vệ được **đồng thời**, sự kiện phát ra và tính toàn vẹn giữa các hệ thống.
5. Quyết định **client cũ** sẽ xử lý giá trị trạng thái mới như thế nào. Thêm enum mới có thể phá vỡ client dùng danh sách đóng hoặc switch không có nhánh dự phòng.
6. Cập nhật sơ đồ trạng thái, tài liệu hợp đồng, ví dụ, kiểm thử tích hợp và hướng dẫn vận hành trước khi cho phép bên tích hợp sử dụng.

### Bài tập vận dụng

Một đơn hàng đang **confirmed**. Người mua gửi **cancel** gần như đồng thời với việc service kho gửi **start_shipping**. Cả hai request đều dựa trên phiên bản 12 của đơn hàng (hoặc dùng **If-Match: "order-901-v12"** nếu thiết kế PATCH cùng URI tài nguyên). Trong khi đó, một request **cancel** trùng lặp từ thiết bị di động cũng đến do timeout.

Hãy thiết kế cách server bảo đảm không có hai chuyển đổi xung đột cùng thành công. Giải thích:

- Request nào có thể thắng, request còn lại phải nhận mã lỗi gì, và tại sao?
- Server cần kiểm tra **trạng thái**, **version**, **quyền** và **guard** tại thời điểm nào?
- Nếu hỗ trợ **Idempotency-Key**, request **cancel** gửi lại cần hành xử ra sao?
- Client nên làm gì khi nhận **409 Conflict** hoặc **412 Precondition Failed**?
- Cần kiểm tra bản ghi và sự kiện nào sau thử nghiệm để chứng minh không phát sinh giao hàng và hủy đơn đồng thời?

**Điểm cần ghi nhớ:** Một trường trạng thái có kiểu dữ liệu hợp lệ chưa đủ để chuyển trạng thái hợp lệ. API phải kiểm tra **mũi tên của vòng đời**, **điều kiện nghiệp vụ**, **quyền thao tác** và **phiên bản tài nguyên** trước khi ghi; đồng thời công bố rõ lỗi và cách client phục hồi. Quy tắc chỉ thực sự đáng tin cậy khi được thực thi nguyên tử và kiểm thử với cả yêu cầu lặp, đồng thời và đến sai thứ tự.
