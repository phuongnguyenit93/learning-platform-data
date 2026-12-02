# Phân biệt tài nguyên đơn, tập hợp và tài nguyên quan hệ

Khi thiết kế một API tích hợp, yêu cầu nghiệp vụ thường xuất hiện dưới dạng: “Xem một dự án”, “Liệt kê các dự án đang mở” hoặc “Gán một nhân viên vào dự án với vai trò người duyệt”. Ba yêu cầu này liên quan đến cùng miền dữ liệu nhưng không nhất thiết có cùng kiểu tài nguyên:

- **Tài nguyên đơn (individual resource):** một đối tượng cụ thể, có danh tính và trạng thái riêng.
- **Tài nguyên tập hợp (collection resource):** một tập các đối tượng cùng loại hoặc cùng tiêu chí, có thể duyệt, lọc, phân trang và đôi khi thêm phần tử.
- **Tài nguyên quan hệ (relationship/association resource):** một mối liên kết giữa các đối tượng được xem như **đối tượng nghiệp vụ có thể nhận diện và quản lý**, thường có thuộc tính, vòng đời hoặc quy tắc riêng.

Phân biệt đúng giúp thiết kế URI rõ nghĩa, chọn phương thức HTTP phù hợp, tránh tạo dữ liệu trùng khi tích hợp và kiểm soát quyền truy cập theo từng đối tượng. Tài nguyên ở đây là **khái niệm trong hợp đồng API**, không đồng nghĩa máy móc với một bảng hoặc bản ghi của cơ sở dữ liệu.

## 1. Ba kiểu tài nguyên nhìn từ hợp đồng API

| Câu hỏi | Tài nguyên đơn | Tài nguyên tập hợp | Tài nguyên quan hệ |
| --- | --- | --- | --- |
| Đại diện cho gì? | Một đối tượng xác định | Danh sách/tập các đối tượng | Một lần liên kết giữa ít nhất hai đối tượng |
| Ví dụ | Dự án `prj_204` | Các dự án được phép xem | Việc người dùng `usr_17` tham gia dự án `prj_204` |
| URI thường gặp | `/v1/projects/prj_204` | `/v1/projects` | `/v1/project-memberships/pm_83` |
| Danh tính | ID dự án | Đường dẫn tập hợp và tham số truy vấn | ID của liên kết, hoặc khóa ghép ổn định |
| Dữ liệu trọng tâm | Tên, trạng thái, ngày hạn của dự án | Phần tử, phân trang, bộ lọc | Dự án, người dùng, vai trò, thời điểm tham gia, trạng thái |
| Thao tác điển hình | Đọc, cập nhật, xóa hoặc vô hiệu hóa | Liệt kê, lọc, tạo mới | Tạo/gỡ liên kết, đổi vai trò, tra cứu lịch sử |

**Lưu ý về từ “đơn”:** Một phần tử được lấy từ tập hợp, chẳng hạn `GET /projects/prj_204`, là tài nguyên đơn. Một số API còn có **singleton**: một tài nguyên duy nhất trong một ngữ cảnh, chẳng hạn `GET /users/usr_17/preferences`. Singleton không cần ID bổ sung trong path vì cặp “người dùng + preferences” đã xác định duy nhất đối tượng. Không nên nhầm “tài nguyên đơn” với quy ước dùng danh từ số ít trong URL: `/projects/prj_204` vẫn là tài nguyên đơn dù `projects` được viết ở dạng số nhiều.

### Một ví dụ thống nhất

Giả sử một nền tảng quản lý dự án cần tích hợp với hệ thống nhân sự và công cụ theo dõi công việc:

~~~mermaid
flowchart LR
    U["Người dùng<br/>usr_17"] --> M["Quan hệ tham gia<br/>pm_83"]
    M --> P["Dự án<br/>prj_204"]
    M --- A["Vai trò: reviewer<br/>Ngày tham gia<br/>Trạng thái: active"]
    PS["Tập hợp dự án<br/>/projects"] --> P
    MS["Tập hợp quan hệ<br/>/project-memberships"] --> M
~~~

Dự án tồn tại dù chưa có thành viên. Người dùng tồn tại dù không thuộc dự án nào. **Quan hệ tham gia** chỉ tồn tại khi người dùng được gán vào dự án; quan hệ này có thể đổi vai trò, tạm ngừng hoặc kết thúc mà không làm thay đổi danh tính của người dùng hay dự án.

## 2. Tài nguyên đơn: một đối tượng có danh tính

Một tài nguyên đơn trả lời câu hỏi: **“Đây là đối tượng nào?”** Địa chỉ của nó nên tiếp tục xác định cùng đối tượng khi các thuộc tính thay đổi.

~~~http
GET /v1/projects/prj_204 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "project-7"

{
  "id": "prj_204",
  "name": "Tích hợp kho miền Nam",
  "status": "active",
  "ownerUserId": "usr_17",
  "links": {
    "self": "/v1/projects/prj_204",
    "memberships": "/v1/project-memberships?projectId=prj_204"
  }
}
~~~

Trong phản hồi này:

- `prj_204` định danh dự án; `name`, `status` và `ownerUserId` mô tả nó.
- `links.self` cho biết URI chuẩn của dự án, hữu ích khi nhiều hệ thống cần lưu tham chiếu.
- `ETag` là thông tin phiên bản biểu diễn có thể hỗ trợ cập nhật có điều kiện, không phải ID dự án.
- Quan hệ đến người sở hữu được biểu diễn bằng `ownerUserId`. Điều đó **không tự động** buộc API phải tạo một tài nguyên quan hệ riêng cho việc sở hữu.

Các thao tác điển hình của tài nguyên đơn là `GET` để lấy biểu diễn, `PUT` để thay thế biểu diễn theo hợp đồng, `PATCH` để cập nhật một phần, và `DELETE` khi API cho phép xóa hoặc gỡ đối tượng. Không phải tài nguyên đơn nào cũng hỗ trợ tất cả các phương thức: một tài nguyên chỉ đọc hoặc có vòng đời được quản lý chặt có thể từ chối một số thao tác.

Khi không tìm thấy hoặc không có quyền xem đối tượng, API trả mã lỗi theo chính sách đã công bố (ví dụ `404 Not Found` hoặc `403 Forbidden` tùy tình huống). Biết ID của dự án không có nghĩa được xem dự án đó.

### Trường hợp singleton

Ví dụ `/v1/users/usr_17/preferences` biểu diễn bộ tùy chọn duy nhất của người dùng `usr_17`:

~~~http
GET /v1/users/usr_17/preferences HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

Đây là **một** tài nguyên chứ không phải “danh sách preferences”; path cha đã xác định ngữ cảnh duy nhất. Chỉ nên thiết kế singleton khi quy tắc “mỗi cha đúng một đối tượng loại này” thực sự ổn định.

## 3. Tài nguyên tập hợp: danh sách có quy tắc truy vấn

Tập hợp trả lời câu hỏi: **“Có những đối tượng nào phù hợp điều kiện?”** Ví dụ `GET /v1/projects` trả các dự án hiện có mà người gọi được phép truy cập; `GET /v1/projects?status=active` là cách nhìn được lọc của cùng tập đối tượng.

~~~http
GET /v1/projects?status=active&limit=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "prj_204",
      "name": "Tích hợp kho miền Nam",
      "status": "active",
      "links": { "self": "/v1/projects/prj_204" }
    },
    {
      "id": "prj_205",
      "name": "Đồng bộ vận đơn",
      "status": "active",
      "links": { "self": "/v1/projects/prj_205" }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-cursor-example"
  }
}
~~~

Tài nguyên tập hợp cần hợp đồng rõ ràng về:

1. **Phạm vi:** dữ liệu của toàn tổ chức, tenant, người dùng hiện tại hay một dự án cụ thể?
2. **Bộ lọc và thứ tự:** giá trị nào hợp lệ với `status`, cách sắp xếp mặc định có ổn định không, có lọc theo thời gian không?
3. **Phân trang:** `limit`, `cursor` hoặc `offset`; cách trả trang kế tiếp; giới hạn kích thước trang.
4. **Quyền và hiệu năng:** mỗi phần tử trong danh sách phải thỏa quyền của người gọi; cần giới hạn truy vấn và tránh trả tập dữ liệu vô hạn.
5. **Tính nhất quán khi dữ liệu đổi:** trong thời gian đi qua nhiều trang, một số phần tử có thể được tạo hoặc cập nhật; API cần quy định cách phân trang phù hợp, có thể dùng con trỏ hoặc cơ chế snapshot khi cần.

Ở ví dụ trên, `nextCursor` chỉ là một token minh họa: client dùng giá trị được máy chủ cấp khi gọi trang tiếp theo, không tự suy diễn cấu trúc token. **URI tập hợp không thay thế URI của phần tử.** Mỗi phần tử cần ID hoặc `links.self` để bên gọi mở trực tiếp, cập nhật hoặc lưu tham chiếu lâu dài.

### Tạo một phần tử qua tập hợp

Thông thường, `POST` gửi tới URI tập hợp để yêu cầu máy chủ tạo một phần tử mới:

~~~http
POST /v1/projects HTTP/1.1
Content-Type: application/json

{
  "name": "Chuẩn hóa dữ liệu đối tác"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/projects/prj_206
Content-Type: application/json

{
  "id": "prj_206",
  "name": "Chuẩn hóa dữ liệu đối tác",
  "status": "draft"
}
~~~

`201 Created` và `Location` cho bên gọi biết đối tượng mới nằm ở đâu. Tuy nhiên **không phải mọi tập hợp đều cho phép tạo**: `/reports` có thể chỉ đọc, hoặc một tập hợp được tính toán từ dữ liệu khác. Hành vi cho phép phải được ghi trong hợp đồng API.

Khi tích hợp có retry, cần xác định rõ cách xử lý tạo trùng (ví dụ idempotency key hoặc mã yêu cầu duy nhất từ phía nguồn). Danh tính của **yêu cầu tạo** và danh tính của **phần tử sau khi tạo** là hai khái niệm khác nhau.

## 4. Tài nguyên quan hệ: khi một mối liên kết trở thành đối tượng

Quan hệ trong mô hình dữ liệu có thể chỉ là một thuộc tính tham chiếu, một danh sách ID, hoặc một đối tượng có vòng đời độc lập. Chỉ trường hợp cuối mới rõ ràng cần **tài nguyên quan hệ**.

Với nghiệp vụ “người dùng tham gia dự án”, ban đầu có thể lưu `projectId` và `userId`. Nhưng nếu mỗi lần tham gia còn có `role`, `joinedAt`, `status`, thời gian hiệu lực và người phê duyệt, thì quan hệ đó mang ý nghĩa nghiệp vụ riêng.

~~~json
{
  "id": "pm_83",
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "reviewer",
  "status": "active",
  "joinedAt": "2026-11-25T09:00:00Z",
  "links": {
    "self": "/v1/project-memberships/pm_83",
    "project": "/v1/projects/prj_204",
    "user": "/v1/users/usr_17"
  }
}
~~~

Ở đây **membership có danh tính riêng** là `pm_83`. Đổi vai trò từ `reviewer` sang `editor` không tạo người dùng hoặc dự án mới. Kết thúc membership cũng không xóa hai đối tượng ở hai đầu quan hệ.

### Thêm và quản lý quan hệ qua HTTP

~~~http
POST /v1/project-memberships HTTP/1.1
Content-Type: application/json

{
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "reviewer"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/project-memberships/pm_83
Content-Type: application/json

{
  "id": "pm_83",
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "reviewer",
  "status": "active"
}
~~~

Cách này giúp các hệ thống tích hợp lấy lại và cập nhật trực tiếp membership bằng URI chuẩn:

~~~http
PATCH /v1/project-memberships/pm_83 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "membership-3"

{ "role": "editor" }
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "membership-4"

{
  "id": "pm_83",
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "editor",
  "status": "active"
}
~~~

`If-Match` ở đây là cơ chế cập nhật có điều kiện khi máy chủ hỗ trợ ETag, giúp tránh ghi đè thay đổi của hệ thống khác. Nếu phiên bản đã cũ, máy chủ có thể trả `412 Precondition Failed`. Mẫu phản hồi này minh họa một hợp đồng cụ thể; không phải API nào cũng dùng ETag hoặc JSON Merge Patch.

Khi thiết kế, phải quyết định quy tắc **duy nhất của quan hệ**:

- Nếu một người chỉ có tối đa **một membership đang hoạt động** trong một dự án, máy chủ cần kiểm tra cặp (`projectId`, `userId`) theo phạm vi và trạng thái thích hợp.
- Nếu một người có thể tham gia nhiều đợt khác nhau, cặp ID này **không đủ phân biệt tất cả lịch sử**. Có thể dùng `membershipId` riêng cho từng đợt, hoặc quy tắc định danh có thời gian hiệu lực.
- Khi phía tích hợp gửi lại yêu cầu tạo membership đã tồn tại, hợp đồng cần nêu rõ phản hồi. Có thể trả `409 Conflict` khi trùng quan hệ bị cấm hoặc hỗ trợ cơ chế idempotency được quy định; không mặc định `POST` là idempotent.

Khi gỡ quyền tham gia, `DELETE /v1/project-memberships/pm_83` có thể trả `204 No Content` nếu API cho phép xóa liên kết trực tiếp. Nếu cần lưu lịch sử phục vụ kiểm toán, mô hình chuyển `status` sang `inactive` cùng thời gian kết thúc có thể phù hợp hơn; quy tắc xóa mềm/cứng cần công bố để các hệ thống hiểu đúng.

## 5. Quan hệ có nhất thiết cần tài nguyên riêng?

Không. Hãy phân biệt ba cách biểu diễn thường gặp:

| Tình huống | Cách biểu diễn | Khi nào phù hợp |
| --- | --- | --- |
| Dự án có một người sở hữu | `ownerUserId` trong project và/hoặc liên kết đến `/users/{id}` | Chỉ cần tham chiếu đơn giản, không có vòng đời quản lý việc sở hữu riêng |
| Muốn xem các người dùng trong dự án | `GET /projects/{id}/members` | Đây là **tập hợp được chọn theo quan hệ**, không tự động là tài nguyên quan hệ |
| Một lần tham gia có vai trò, lịch sử, trạng thái | `/project-memberships/{membershipId}` | Mỗi lần liên kết cần được quản lý như một đối tượng nghiệp vụ |
| Đơn hàng chứa dòng hàng chỉ có nghĩa trong đơn | `/orders/{orderId}/items/{itemId}` | Tài nguyên con phụ thuộc ngữ cảnh cha; không nhất thiết là liên kết giữa hai thực thể độc lập |

Sự khác nhau giữa `GET /projects/prj_204/members` và `GET /project-memberships?projectId=prj_204` rất quan trọng:

- **`/members`** có thể trả về danh sách **người dùng** là thành viên của dự án, trong đó mỗi phần tử có URI chuẩn `/users/{userId}`.
- **`/project-memberships`** trả về các **lần tham gia** kèm `role`, `joinedAt` và `status`; mỗi phần tử có URI chuẩn `/project-memberships/{membershipId}`.

Hai tập hợp có thể dựa trên dữ liệu liên quan nhau nhưng phần tử của chúng là **hai loại đối tượng khác nhau**. Nếu API trả danh sách người dùng qua `/members`, tài liệu cần nói rõ vai trò và thuộc tính membership (nếu có) được lấy ở đâu, tránh việc phía sử dụng tự hiểu dữ liệu người dùng là dữ liệu quan hệ.

### Quan hệ một-một, một-nhiều và nhiều-nhiều

~~~mermaid
flowchart TD
    A["Một-một<br/>User → Preferences"] --> A1["Singleton dưới user<br/>/users/{id}/preferences"]
    B["Một-nhiều<br/>Order → Order item"] --> B1["Tập con dưới order<br/>/orders/{id}/items"]
    C["Nhiều-nhiều<br/>User ↔ Project"] --> C1["Quan hệ có vai trò/vòng đời<br/>/project-memberships/{id}"]
~~~

Sơ đồ là **gợi ý**, không phải công thức chuyển tất cả khóa ngoại sang URI. Một-nhiều cũng có thể dùng tài nguyên cấp cao nhất nếu đối tượng con có danh tính và vòng đời độc lập. Một quan hệ nhiều-nhiều đơn giản chỉ để “đánh dấu thích” có thể được biểu diễn bằng một endpoint xác lập/xóa quan hệ, nếu hợp đồng không cần lưu đối tượng quan hệ riêng.

## 6. Chọn đường dẫn chuẩn, đường dẫn thuận tiện và khóa quan hệ

Một tài nguyên đôi khi xuất hiện qua nhiều tuyến duyệt. Ví dụ, một membership thuộc dự án `prj_204` và người dùng `usr_17`:

~~~text
/v1/project-memberships/pm_83
/v1/projects/prj_204/memberships
/v1/users/usr_17/memberships
~~~

Ba URI trên không cùng chức năng: URI đầu định danh **một membership cụ thể**; hai URI sau có thể là **tập hợp membership được lọc theo một đầu quan hệ**. Nếu hệ thống hỗ trợ cả ba, mỗi membership được trả về trong danh sách nên công bố cùng một `links.self` chuẩn để client không phải tự quyết định danh tính.

Có hai cách định danh quan hệ cần cân nhắc:

**A. ID độc lập do máy chủ cấp**

~~~text
GET /v1/project-memberships/pm_83
~~~

Thích hợp khi quan hệ có lịch sử, thay đổi đầu liên kết theo quy tắc nghiệp vụ, hoặc cần phân biệt nhiều đợt tham gia có cùng cặp project-user. Client chỉ cần lưu `membershipId`.

**B. Khóa ghép từ hai đầu quan hệ**

~~~text
PUT /v1/projects/prj_204/members/usr_17
~~~

Trong một hợp đồng khác, URI trên có thể đại diện cho trạng thái “người dùng `usr_17` hiện là thành viên của dự án `prj_204`”. Đây là lựa chọn thuận tiện nếu cặp (`projectId`, `userId`) **luôn duy nhất**, liên kết không có nhiều phiên bản đồng thời và API quy định rõ ý nghĩa của `PUT`, `DELETE`. Không thể dùng nó để nhận diện riêng hai đợt tham gia lịch sử của cùng một người.

Nếu áp dụng cả cách A và B, phải định nghĩa rõ chúng trỏ đến cùng thực thể hay phục vụ hai mô hình khác nhau. Việc có hai URI cho cùng một đối tượng mà không công bố URI chuẩn có thể gây trùng đồng bộ, cache khó kiểm soát và tham chiếu không nhất quán.

Một quy tắc thực hành: **độ sâu URI nên phản ánh phạm vi danh tính và vòng đời**, không sao chép toàn bộ quan hệ trong cơ sở dữ liệu. Đường dẫn quá sâu như `/organizations/{orgId}/departments/{deptId}/users/{userId}/projects/{projectId}/memberships/{membershipId}` dễ lỗi thời khi người dùng chuyển phòng ban; URI `/project-memberships/{membershipId}` cùng các trường liên kết sẽ bền hơn nếu membership có ID toàn cục.

## 7. Lỗi hợp đồng và các tình huống tích hợp cần xử lý

Thiết kế cả ba loại tài nguyên không dừng ở URI; client cần biết cách API xử lý thiếu dữ liệu, mất đồng bộ, phân quyền và thay đổi trạng thái.

| Tình huống | Cách xử lý hợp đồng thường gặp |
| --- | --- |
| `GET` một tài nguyên không tồn tại | `404 Not Found`; có thể có mã lỗi JSON ổn định cho máy đọc |
| `GET` một tập hợp không có phần tử | `200 OK` với `data: []` và metadata phân trang phù hợp; không mặc định `404` |
| Tạo membership cho dự án/người dùng không hợp lệ | `404` hoặc mã lỗi xác thực tham chiếu theo chính sách công bố |
| Tạo membership trùng quy tắc duy nhất | `409 Conflict` hoặc hành vi idempotent được định nghĩa rõ |
| Vai trò không hợp lệ | `400 Bad Request` hoặc `422 Unprocessable Content` tùy quy ước hợp đồng |
| Cập nhật khi ETag đã thay đổi | `412 Precondition Failed` nếu API hỗ trợ và yêu cầu `If-Match` |
| Người gọi biết ID nhưng không có quyền | `403 Forbidden` hoặc `404 Not Found` theo chính sách chống lộ thông tin |
| Xóa dự án vẫn có membership | Quy tắc rõ ràng về chặn xóa, gỡ liên kết, lưu lịch sử hoặc xử lý bất đồng bộ |

Đặc biệt, trong hệ thống đa tenant, máy chủ phải kiểm tra quyền trên **cả hai đầu quan hệ và trên chính quan hệ**. Không thể cho phép người dùng tạo `project-membership` chỉ vì họ biết `projectId` và `userId`; phải xác minh dự án thuộc phạm vi được phép, người dùng hợp lệ và người gọi có quyền gán vai trò đó. Các mã ID khó đoán không thay thế phân quyền.

Với tích hợp nhiều hệ thống, cần thêm các quy tắc về **quyền sở hữu dữ liệu** và **tính nhất quán**. Nếu HR là nguồn quản lý tình trạng nhân viên còn hệ thống dự án sở hữu vai trò dự án, API cần phân biệt ai được sửa từng thuộc tính. Khi một người rời công ty, hợp đồng phải xác định membership sẽ tự ngừng, chuyển trạng thái hay chờ đồng bộ sự kiện; không nên để phía sử dụng tự suy ra từ việc `GET /users/{id}` trả về `inactive`.

Khi mở rộng API, việc thêm trường tùy chọn vào membership hoặc thêm bộ lọc cho tập hợp thường dễ giữ tương thích hơn việc đổi ID, chuyển các URI đơn sang URI mới hay thay ý nghĩa của một danh sách từ “người dùng” thành “membership”. Các thay đổi phá vỡ hợp đồng cần chiến lược phiên bản, di chuyển client và giai đoạn hỗ trợ URI cũ.

## 8. Quy trình quyết định nhanh khi thiết kế API

Khi gặp một yêu cầu mới, có thể đi theo trình tự:

1. **Đặt câu hỏi truy cập:** client muốn lấy **một đối tượng**, **một danh sách** hay **thao tác trên liên kết giữa các đối tượng**?
2. **Kiểm tra danh tính:** đối tượng có ID riêng không; tập hợp gồm những loại phần tử nào; liên kết có cần ID hoặc khóa ghép không?
3. **Kiểm tra vòng đời:** thay đổi vai trò, thời gian hiệu lực hoặc trạng thái quan hệ có độc lập với hai đối tượng đầu cuối không?
4. **Chọn URI:** định nghĩa URI chuẩn cho từng đối tượng; chỉ tạo đường dẫn lồng khi ngữ cảnh cha thực sự cần thiết.
5. **Chọn phương thức HTTP:** `GET` cho đọc; `POST` trên tập hợp cho tạo khi phù hợp; `PUT`/`PATCH`/`DELETE` theo hợp đồng thao tác có điều kiện.
6. **Định nghĩa phản hồi và lỗi:** phần tử, danh sách rỗng, phân trang, trùng quan hệ, xung đột và quyền truy cập.
7. **Kiểm tra với bên tích hợp:** liệu ERP, HR hoặc ứng dụng khác có thể lưu ID và truy xuất lại đúng đối tượng sau khi tên, trạng thái hoặc phòng ban đổi?

### Ba tình huống tự luyện

**Tình huống A:** “Lấy danh sách dự án đang hoạt động của phòng ban K.” Nên trả tài nguyên nào?

Gợi ý: một **tập hợp được lọc**, ví dụ `GET /v1/projects?departmentId=dep_k&status=active`. Mỗi kết quả vẫn có ID/URI đơn của dự án. Phòng ban không nhất thiết phải được lồng vào URI chuẩn của từng dự án.

**Tình huống B:** “Một nhân viên được gán làm người kiểm thử trong dự án, tuần sau đổi thành người duyệt; cần biết ai gán và gán khi nào.” Nên biểu diễn như thế nào?

Gợi ý: dùng **tài nguyên quan hệ** `project-membership` hoặc `project-assignment` với ID, vai trò, mốc thời gian và thông tin người thực hiện nếu đây là dữ liệu nghiệp vụ cần tra cứu. Không tạo dự án hoặc nhân viên mới khi đổi vai trò.

**Tình huống C:** “Một đơn hàng có ba dòng sản phẩm; dòng thứ hai chỉ được sửa trong ngữ cảnh đơn.” Có cần tạo `/order-item-links/{id}` không?

Gợi ý: thường **không**. Đây là tài nguyên con hoặc phần tử nhúng của đơn hàng, ví dụ `/orders/{orderId}/items/{itemId}`. Chỉ mô hình hóa một quan hệ độc lập nếu chính liên kết đó có danh tính và vòng đời mà hệ thống khác cần quản lý.

## Ghi nhớ

Tài nguyên đơn trả lời **“đối tượng cụ thể là gì?”**; tài nguyên tập hợp trả lời **“những đối tượng nào thuộc phạm vi truy vấn?”**; tài nguyên quan hệ trả lời **“mối liên kết nào giữa các đối tượng cần được quản lý như một đối tượng nghiệp vụ?”**. Khi phân biệt ba câu hỏi đó ngay từ phân tích nghiệp vụ, URI, biểu diễn dữ liệu, phương thức HTTP, mã lỗi và cơ chế bảo mật sẽ nhất quán hơn, giúp API thực hiện đúng vai trò hợp đồng giao tiếp ổn định giữa các hệ thống.
