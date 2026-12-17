# Phương thức HTTP, mã trạng thái và ngữ nghĩa của tài nguyên

> **Trọng tâm bài học:** Thiết kế hợp đồng HTTP bằng cách kết hợp đúng tài nguyên, phương thức, mã trạng thái và header để máy khách biết yêu cầu đã tạo ra kết quả gì. **Nguyên tắc cốt lõi:** Chọn phương thức theo ý định và trả phản hồi theo kết quả thực tế đã được xác nhận; không dùng JSON trong body để che một mã trạng thái sai nghĩa.

## Mục tiêu học tập

- Phân biệt tài nguyên, URI và bản biểu diễn để thiết kế endpoint cho tập hợp và từng công việc.
- Lựa chọn `GET`, `POST`, `PUT`, `PATCH`, `DELETE` theo ngữ nghĩa an toàn, lũy đẳng và khả năng thử lại.
- Xác định mã trạng thái, header và body cho tạo mới, cập nhật, xử lý nền và các nhánh lỗi.
- Áp dụng `If-None-Match` và `If-Match` để giảm truyền dữ liệu và tránh mất cập nhật.
- Kiểm chứng hợp đồng `PUT` bằng hàm Python thuần và thiết kế các kiểm thử tích hợp cần bổ sung.

## Bối cảnh và phạm vi

Một API có thể trả JSON đúng cú pháp nhưng vẫn dùng HTTP sai nghĩa. Ví dụ, một lệnh `GET /tasks/42/delete` có thể vô tình xóa dữ liệu khi trình duyệt tải trước liên kết; một phản hồi `200 OK` chứa `{"error": "not found"}` khiến thư viện phía máy khách tưởng thao tác đã thành công. Những sai lệch này làm khó việc kiểm thử, thử lại yêu cầu, sử dụng bộ nhớ đệm và vận hành ứng dụng Python sau khi phát hành.

Bài học này trình bày cách kết hợp ba thành phần của một giao diện HTTP: tài nguyên được định danh bằng URI, phương thức thể hiện ý định và mã trạng thái cho biết kết quả xử lý. Ví dụ xuyên suốt là một dịch vụ quản lý công việc, với tập hợp `/tasks` và từng công việc `/tasks/{id}`. Đây là ví dụ thiết kế, không phụ thuộc Flask, Django hay FastAPI. Dù ứng dụng chạy qua WSGI hoặc ASGI, ý nghĩa công khai của các yêu cầu này vẫn phải nhất quán.

## Tài nguyên, URI và bản biểu diễn

### Tài nguyên không đồng nhất với một hàng trong cơ sở dữ liệu

**Tài nguyên** là đối tượng mà giao diện HTTP cho phép định danh và tương tác. Nó có thể là:

- Một công việc: `/tasks/42`.
- Một tập hợp công việc: `/tasks`.
- Kết quả tìm kiếm: `/tasks?completed=false`.
- Một báo cáo được tạo từ nhiều bảng dữ liệu: `/reports/monthly/2025-04`.
- Một tác vụ xuất dữ liệu chạy nền: `/export-jobs/job-17`.

Không nhất thiết mỗi tài nguyên tương ứng với một bảng, một tệp hay một đối tượng Python. Một phản hồi có thể tổng hợp dữ liệu từ cơ sở dữ liệu và dịch vụ khác. Ngược lại, một hàng dữ liệu có thể góp mặt trong nhiều bản biểu diễn với các mức quyền khác nhau.

**Bản biểu diễn** là dữ liệu mô tả trạng thái tài nguyên tại thời điểm được chọn để trả về. Ví dụ:

```http
GET /tasks/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "task-42-v3"

{"id":"42","title":"Đóng gói ứng dụng","completed":false}
```

JSON trên là một bản biểu diễn, không phải toàn bộ cấu trúc lưu trữ nội bộ. Ứng dụng không cần và thường không nên công khai khóa nội bộ, thông tin kiểm toán hoặc dữ liệu của người dùng khác.

Một URI có thể cung cấp nhiều bản biểu diễn. `Accept` cho biết loại nội dung máy khách muốn nhận, còn `Content-Type` mô tả loại nội dung thực sự nằm trong thông điệp. Hai header này không thay thế nhau:

```http
POST /tasks HTTP/1.1
Content-Type: application/json
Accept: application/json

{"title":"Viết kiểm thử","completed":false}
```

Ở đây máy khách gửi JSON và muốn nhận JSON. Nếu không hỗ trợ định dạng dữ liệu gửi lên, máy chủ có thể trả `415 Unsupported Media Type`. Nếu không có bản biểu diễn đáp ứng yêu cầu thương lượng nội dung, máy chủ có thể trả `406 Not Acceptable`.

### Thiết kế URI theo đối tượng cần tương tác

Một quy ước dễ sử dụng là đặt danh từ cho tài nguyên và dùng phương thức cho thao tác:

| Nhu cầu | Giao diện minh họa |
|---|---|
| Liệt kê công việc | `GET /tasks` |
| Lọc các công việc chưa hoàn thành | `GET /tasks?completed=false` |
| Đọc một công việc | `GET /tasks/42` |
| Tạo công việc trong tập hợp | `POST /tasks` |
| Thay thế trạng thái có thể chỉnh sửa | `PUT /tasks/42` |
| Sửa một phần trạng thái | `PATCH /tasks/42` |
| Xóa công việc khỏi giao diện tài nguyên | `DELETE /tasks/42` |

Đây là quy ước thiết kế, không phải yêu cầu rằng mọi API đều phải có tên URI ở số nhiều hoặc không bao giờ được dùng động từ. Với hành động nghiệp vụ phức tạp, có thể tạo tài nguyên thao tác, chẳng hạn `POST /export-jobs`, thay vì ép hành động đó thành cập nhật một trường không phù hợp.

Đường dẫn và query đều có thể tham gia định danh đích yêu cầu. Phần fragment như `#details` không được trình duyệt gửi lên máy chủ trong yêu cầu HTTP. Đừng dùng fragment để truyền mã công việc mà phía máy chủ bắt buộc phải biết.

## Phương thức HTTP là một hợp đồng hành vi

Phương thức không chỉ là nhãn đặt cạnh một hàm xử lý. Máy khách, proxy và công cụ kiểm thử có thể dựa vào ngữ nghĩa của nó để quyết định thử lại, theo chuyển hướng hoặc sử dụng bộ nhớ đệm.

Sơ đồ sau mô tả một tuyến xử lý khái quát cho yêu cầu thay đổi tài nguyên. Mỗi nhánh từ chối phải kết thúc trước khi có thay đổi bền vững; thứ tự kiểm tra cụ thể cần tuân theo HTTP và chính sách không tiết lộ tài nguyên của ứng dụng.

```mermaid
flowchart TD
    A["Nhận URI, phương thức, header và body"] --> B["Định tuyến, xác thực và phân quyền"]
    B --> C{"Yêu cầu được phép và hợp lệ?"}
    C -->|Không| D["Trả lỗi phù hợp, không thay đổi tài nguyên"]
    C -->|Có| E["Kiểm tra quy tắc nghiệp vụ và điều kiện HTTP"]
    E --> F{"Có thể áp dụng thay đổi?"}
    F -->|Không| D
    F -->|Có| G["Ghi nguyên tử và xác nhận commit"]
    G --> H{"Lưu thành công?"}
    H -->|Không| I["Hoàn tác và trả lỗi phía dịch vụ"]
    H -->|Có| J["Trả mã trạng thái, header và body đúng hợp đồng"]
```

| Phương thức | Ý nghĩa chủ đạo | Ví dụ phù hợp | Điểm cần nhớ |
|---|---|---|---|
| `GET` | Lấy bản biểu diễn của tài nguyên đích | Đọc `/tasks/42` | Không yêu cầu thay đổi trạng thái nghiệp vụ |
| `HEAD` | Lấy metadata như `GET`, nhưng không có nội dung phản hồi | Kiểm tra metadata của tệp | Phản hồi không chứa body |
| `POST` | Đề nghị tài nguyên đích xử lý nội dung gửi lên theo hợp đồng riêng | Tạo công việc, tạo tác vụ xuất dữ liệu | Không mặc định có tính lũy đẳng |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên đích bằng bản biểu diễn gửi lên | Ghi cấu hình tại URI đã biết | Có tính lũy đẳng |
| `PATCH` | Áp dụng một tập thay đổi cho tài nguyên | Sửa một vài trường của công việc | Ý nghĩa body phụ thuộc định dạng bản vá |
| `DELETE` | Yêu cầu loại bỏ liên kết giữa URI đích và chức năng hiện tại của tài nguyên | Xóa công việc | Không bắt buộc xóa vật lý mọi dữ liệu lưu trữ |
| `OPTIONS` | Hỏi các lựa chọn giao tiếp với đích yêu cầu | Kiểm tra phương thức hỗ trợ | Cũng được dùng trong CORS preflight |

### GET và HEAD

`GET` nên được dùng cho truy xuất. Không dùng nó để tạo đơn hàng, đánh dấu đã thanh toán hay xóa dữ liệu. Việc chuyển tác vụ thay đổi dữ liệu sang query như `/tasks/42?action=delete` không làm tác vụ đó trở nên phù hợp với `GET`.

Nội dung trong yêu cầu `GET` không có ngữ nghĩa chung được định nghĩa cho việc truy xuất. Nhiều công cụ và thành phần trung gian không xử lý nó theo cách ứng dụng mong đợi. Đưa bộ lọc thông thường vào query; nếu cần truy vấn phức tạp bằng body, thiết kế một giao diện xử lý rõ ràng, có thể dùng `POST`.

`HEAD` hữu ích khi chỉ cần header. Nếu có `Content-Length` trong phản hồi `HEAD`, giá trị đó mô tả kích thước nội dung mà phản hồi `GET` tương ứng sẽ gửi, không phải khẳng định rằng `HEAD` có body. Máy chủ có thể bỏ qua một số header chỉ tính được khi thực sự tạo nội dung. Kiểm thử `HEAD` cần xác nhận body rỗng, không chỉ xác nhận mã `200`.

### POST không chỉ có nghĩa là tạo

`POST /tasks` thường tạo một thành viên mới khi máy chủ quyết định ID. Tuy nhiên, `POST` còn có thể gửi biểu mẫu, chạy một phép xử lý hoặc tạo công việc nền. Ý nghĩa cụ thể do tài nguyên đích công bố.

Vì vậy, không thể kết luận mọi `POST` đều trả `201`. Một phép tính đồng bộ có thể trả `200`; một yêu cầu đã nhận nhưng chưa xử lý xong có thể trả `202`.

### PUT và PATCH khác nhau ở ý định

Giả sử hợp đồng của công việc cho phép khách hàng sửa hai trường `title` và `completed`.

```http
PUT /tasks/42 HTTP/1.1
Content-Type: application/json

{"title":"Phát hành bản 1.0","completed":false}
```

Body mô tả đầy đủ trạng thái có thể ghi theo hợp đồng `PUT`. Những trường chỉ đọc như `id` hoặc thời điểm tạo vẫn do máy chủ quản lý. “Thay thế” không có nghĩa là máy khách phải gửi toàn bộ cột trong cơ sở dữ liệu.

Nếu `completed` là trường bắt buộc, yêu cầu `PUT` chỉ chứa `title` phải bị từ chối. Một hợp đồng khác có thể quy định trường vắng mặt trở về mặc định. Điều cần tránh là âm thầm diễn giải trường vắng mặt thành “giữ nguyên” như một bản vá mà không giải thích rõ.

Với `PATCH`, body mô tả thay đổi. Ví dụ sau dùng định dạng JSON Merge Patch:

```http
PATCH /tasks/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"completed":true}
```

Trong định dạng này, trường vắng mặt thường được giữ nguyên; giá trị `null` có ý nghĩa xóa thành viên khỏi đối tượng JSON, không đơn giản là gán một giá trị null nghiệp vụ. Không nên chọn định dạng này nếu hợp đồng cần phân biệt những ý nghĩa đó mà không có quy ước bổ sung phù hợp.

Một API cũng có thể chọn định dạng bản vá khác. Không được giả định rằng mọi JSON gửi bằng `PATCH` đều có cùng ngữ nghĩa. Máy chủ phải kiểm tra định dạng, dữ liệu và áp dụng toàn bộ bản vá một cách nguyên tử: nếu không thể áp dụng thành công toàn bộ, không để lại tài nguyên đã bị sửa dở.

### DELETE không quyết định chính sách lưu trữ nội bộ

`DELETE /tasks/42` có thể dẫn đến xóa hàng dữ liệu, đánh dấu xóa mềm hoặc lưu dấu vết kiểm toán. Hợp đồng HTTP mô tả việc tương tác qua URI, không tự quyết định nghĩa vụ lưu giữ dữ liệu của ứng dụng.

Nếu yêu cầu xóa đã hoàn tất và không cần nội dung trả về, dùng `204`. Nếu cần trả một bản biểu diễn kết quả, có thể dùng `200`. Nếu mới tiếp nhận để xử lý sau, có thể dùng `202`.

## An toàn, lũy đẳng và bộ nhớ đệm là ba đặc tính khác nhau

### An toàn: máy khách không yêu cầu thay đổi trạng thái

Một phương thức **an toàn** có ngữ nghĩa chủ yếu là đọc. `GET`, `HEAD` và `OPTIONS` thuộc nhóm này. Ghi log truy cập, thu thập số liệu hoặc cập nhật cache nội bộ không làm `GET` tự động mất tính an toàn. Điều quan trọng là máy khách không yêu cầu và không phải chịu trách nhiệm cho một thay đổi nghiệp vụ như mua hàng hoặc xóa công việc.

An toàn không có nghĩa là “được phép cho mọi người đọc”. `GET` vẫn phải kiểm tra xác thực và phân quyền.

### Lũy đẳng: lặp lại không nhân thêm tác động đã yêu cầu

Một phương thức **lũy đẳng** khi hiệu ứng dự kiến lên trạng thái máy chủ của nhiều yêu cầu giống nhau tương đương với một yêu cầu, trong điều kiện phù hợp để so sánh. `PUT`, `DELETE` và các phương thức an toàn có thuộc tính này.

| Chuỗi yêu cầu | Tác động dự kiến |
|---|---|
| Gửi nhiều lần `PUT /tasks/42` với cùng bản biểu diễn | Công việc có trạng thái mà body mô tả, không sinh thêm nhiều công việc |
| Gửi nhiều lần `DELETE /tasks/42` | Tài nguyên không còn được cung cấp như trước, không xóa thêm các công việc khác |
| Gửi nhiều lần `POST /tasks` với cùng body | Có thể tạo nhiều công việc mới |
| Gửi nhiều lần một bản vá đặt `completed=true` | Có thể được thiết kế lũy đẳng |
| Gửi nhiều lần một bản vá tăng bộ đếm thêm 1 | Có thể tăng nhiều lần, không lũy đẳng |

Lũy đẳng không yêu cầu các phản hồi phải giống nhau. Lần `DELETE` đầu có thể trả `204`, lần sau trả `404`; kết quả trạng thái vẫn là tài nguyên đã bị loại bỏ. Tương tự, `PUT` tạo mới có thể trả `201`, còn lần kế tiếp trả `200` hoặc `204`.

Tính lũy đẳng cũng không có nghĩa là mọi thời điểm đều có thể thử lại mù quáng. Máy khách cần cân nhắc lỗi, điều kiện tiền đề và thay đổi đồng thời. Nếu máy khách gửi `POST`, bị timeout rồi gửi lại, yêu cầu đầu có thể đã tạo dữ liệu dù phản hồi bị mất. Với thao tác dễ trùng lặp, ứng dụng có thể thiết kế khóa chống trùng ở tầng nghiệp vụ, lưu khóa và kết quả một cách bền vững, đồng thời quy định thời hạn và cách xử lý khi cùng khóa đi với body khác. Chỉ thêm một header rồi bỏ qua nó ở máy chủ không tạo ra bảo đảm chống trùng.

### Khả năng lưu đệm không suy ra từ tính lũy đẳng

`GET` và `HEAD` là các trường hợp phổ biến để sử dụng cache. Nhưng một phản hồi `GET` có chứa thông tin riêng tư không vì thế mà được phép chia sẻ giữa nhiều người dùng. Cần chính sách như `Cache-Control: private` hoặc `no-store` tùy yêu cầu bảo vệ và lưu trữ.

`PUT` lũy đẳng nhưng phản hồi của nó không phải phản hồi có thể lưu đệm như `GET`. Ngược lại, một số phản hồi `POST` có thể được lưu đệm khi thỏa các điều kiện HTTP thích hợp, dù không nên mặc định dựa vào hỗ trợ đó của mọi thành phần trung gian. Luôn xem riêng: phương thức có an toàn không, có lũy đẳng không và phản hồi có được phép lưu đệm không.

## Chọn mã trạng thái theo kết quả ở tầng HTTP

Mã trạng thái cho biết kết quả xử lý yêu cầu, không thay thế mọi trạng thái nghiệp vụ trong JSON. Một tài nguyên tác vụ nền có thể trả `200 OK` với `"state": "failed"`: yêu cầu đọc tác vụ đã thành công, nhưng chính công việc nền trước đó thất bại.

### Các nhóm mã

| Nhóm | Ý nghĩa tổng quát | Cách đọc |
|---|---|---|
| `1xx` | Thông tin tạm thời | Chưa phải kết quả cuối cùng của yêu cầu |
| `2xx` | Yêu cầu được xử lý thành công theo mã cụ thể | Xem body và header để hiểu kết quả |
| `3xx` | Chuyển hướng hoặc xử lý có điều kiện | Không phải mọi mã trong nhóm đều trỏ đến URL mới |
| `4xx` | Yêu cầu hiện tại không thể được phục vụ vì vấn đề gắn với phía yêu cầu | Thường cần đổi dữ liệu, danh tính, quyền hoặc thời điểm gửi |
| `5xx` | Máy chủ hoặc thành phần phục vụ gặp lỗi | Cần điều tra phía dịch vụ; không mặc định thử lại mọi thao tác |

Không nên xem mọi `4xx` là lỗi lập trình của người dùng hoặc mọi `5xx` là chắc chắn có thể khắc phục bằng thử lại. Ví dụ, `429` có thể cần chờ, còn thử lại một `POST` sau `502` vẫn có nguy cơ tạo trùng nếu lần xử lý trước đã thành công ở hệ thống phía sau.

### Thành công: phân biệt “đã có kết quả”, “đã tạo” và “đã tiếp nhận”

| Mã | Khi dùng | Nội dung hoặc header đáng chú ý |
|---|---|---|
| `200 OK` | Trả kết quả đọc, xử lý hoặc cập nhật thành công | Thường có bản biểu diễn kết quả |
| `201 Created` | Yêu cầu đã được thực hiện và tạo tài nguyên mới | Dùng `Location` để chỉ tài nguyên mới khi phù hợp, đặc biệt với `POST` vào tập hợp |
| `202 Accepted` | Đã tiếp nhận nhưng chưa xử lý xong | Trả thông tin theo dõi; không tuyên bố công việc cuối cùng đã thành công |
| `204 No Content` | Đã hoàn tất và không gửi nội dung phản hồi | Không gửi JSON, kể cả `{}` hay `null` |
| `206 Partial Content` | Phục vụ một phần bản biểu diễn theo yêu cầu phạm vi hợp lệ | Không dùng để chỉ danh sách đã phân trang theo quy ước của ứng dụng |

Danh sách không có phần tử thường trả `200` với `[]` hoặc một đối tượng có `items: []`. URI tập hợp vẫn tồn tại. `404` thích hợp hơn khi chính tài nguyên đích không tồn tại hoặc máy chủ không muốn tiết lộ sự tồn tại của nó.

### Chuyển hướng và phản hồi có điều kiện

- `301 Moved Permanently` và `308 Permanent Redirect`: chỉ vị trí mới lâu dài. `308` giữ nguyên phương thức và nội dung yêu cầu khi chuyển hướng.
- `302 Found` và `307 Temporary Redirect`: chuyển hướng tạm thời. `307` giữ nguyên phương thức và nội dung yêu cầu.
- `303 See Other`: hướng máy khách sang URI khác để truy xuất kết quả, thường bằng `GET`. Đây là lựa chọn hữu ích sau khi gửi biểu mẫu hoặc tạo một yêu cầu xử lý.
- `304 Not Modified`: trả lời yêu cầu truy xuất có điều kiện khi bản biểu diễn không cần gửi lại. Phản hồi không có body, không phải thông báo “cập nhật thất bại vì dữ liệu giống cũ”.

Với `301` và `302`, một số hành vi chuyển hướng cho phép đổi `POST` thành `GET`. Nếu điều quan trọng là giữ nguyên phương thức, chọn rõ `307` hoặc `308`. Khi chuyển hướng yêu cầu có dữ liệu nhạy cảm, còn phải xét đích chuyển hướng và chính sách bảo mật của máy khách.

### Lỗi yêu cầu: trả đúng tín hiệu để máy khách sửa đúng chỗ

| Mã | Tình huống minh họa |
|---|---|
| `400 Bad Request` | JSON sai cú pháp hoặc cấu trúc yêu cầu không thể xử lý đúng |
| `401 Unauthorized` | Thiếu hoặc không có thông tin xác thực hợp lệ; phản hồi phải có thử thách xác thực phù hợp qua `WWW-Authenticate` |
| `403 Forbidden` | Máy chủ hiểu yêu cầu nhưng từ chối cho phép; có thể do chính sách hoặc quyền truy cập |
| `404 Not Found` | Không có tài nguyên đích được công khai cho yêu cầu này |
| `405 Method Not Allowed` | Phương thức được nhận biết nhưng không được hỗ trợ cho tài nguyên đích; trả `Allow` |
| `406 Not Acceptable` | Không cung cấp được bản biểu diễn đáp ứng yêu cầu thương lượng nội dung |
| `409 Conflict` | Yêu cầu xung đột với trạng thái hiện tại, ví dụ công việc đã lưu trữ không được sửa |
| `410 Gone` | Biết rằng tài nguyên đã bị gỡ và tình trạng này có khả năng là lâu dài |
| `412 Precondition Failed` | Điều kiện như `If-Match` không thỏa mãn |
| `415 Unsupported Media Type` | Định dạng nội dung yêu cầu không được hỗ trợ |
| `422 Unprocessable Content` | Định dạng và cú pháp được hiểu, nhưng không xử lý được chỉ dẫn trong nội dung, ví dụ dữ liệu không đạt quy tắc đã công bố |
| `429 Too Many Requests` | Máy khách gửi quá nhiều yêu cầu theo chính sách giới hạn |

Một API có thể chọn `400` cho lỗi kiểm tra dữ liệu, hoặc phân biệt lỗi cú pháp bằng `400` và lỗi nội dung bằng `422`. Cần công bố và áp dụng nhất quán, thay vì để các route tùy ý trả mã khác nhau cho cùng một loại vấn đề.

Tên `401 Unauthorized` dễ gây nhầm: nó chủ yếu nói về xác thực. `403` không bắt buộc có nghĩa là người gọi chắc chắn đã đăng nhập; nó diễn đạt việc từ chối thực hiện. Trong một số trường hợp nhạy cảm, trả `404` thay cho `403` giúp không tiết lộ tài nguyên tồn tại. Dù chọn chính sách nào, vẫn phải kiểm tra quyền trên từng tài nguyên ở máy chủ.

`405` cần phân biệt với `404`: tài nguyên `/tasks/42` có thể tồn tại, nhưng không chấp nhận `POST`.

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT, PATCH, DELETE, OPTIONS
Content-Type: application/json

{"code":"method_not_allowed","message":"Phương thức không được hỗ trợ tại tài nguyên này."}
```

`Allow` mô tả các phương thức được hỗ trợ cho đích. Nó không tự thay thế các header CORS như `Access-Control-Allow-Methods`; chính sách cho trình duyệt truy cập từ nguồn khác là một lớp quyết định riêng.

### Lỗi máy chủ và hệ thống phía sau

| Mã | Cách hiểu thực tế |
|---|---|
| `500 Internal Server Error` | Lỗi bất ngờ trong ứng dụng hoặc quá trình phục vụ |
| `501 Not Implemented` | Máy chủ không hỗ trợ chức năng cần để thực hiện yêu cầu; không dùng thay `405` cho một route thông thường |
| `502 Bad Gateway` | Thành phần đóng vai trò gateway hoặc proxy nhận phản hồi không hợp lệ từ máy chủ phía sau |
| `503 Service Unavailable` | Dịch vụ tạm thời không thể phục vụ, ví dụ quá tải hoặc bảo trì |
| `504 Gateway Timeout` | Gateway hoặc proxy không nhận được phản hồi kịp thời từ máy chủ phía sau |

Trong ứng dụng Python, `500` có thể đến từ lỗi chưa xử lý trong mã ứng dụng; `502` hoặc `504` cũng có thể do reverse proxy trả trước khi ứng dụng kịp phản hồi. Không quy mọi mã lỗi về cùng một nguyên nhân “server hỏng”. Khi hợp lý, `429` và `503` có thể kèm `Retry-After` để gợi ý thời điểm thử lại. Header đó không tự làm một thao tác không lũy đẳng trở nên an toàn để gửi lại.

## Một vòng đời tài nguyên nhất quán

### Tạo mới

Máy khách gửi yêu cầu vào tài nguyên tập hợp; máy chủ cấp ID:

```http
POST /tasks HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"title":"Đóng gói ứng dụng","completed":false}
```

```http
HTTP/1.1 201 Created
Location: /tasks/42
Content-Type: application/json
ETag: "task-42-v1"

{"id":"42","title":"Đóng gói ứng dụng","completed":false}
```

`Location` giúp máy khách biết URI của tài nguyên mới mà không phải tự ghép đường dẫn từ quy ước nội bộ. Chỉ trả `201` sau khi việc tạo mới đã đạt mức hoàn tất mà hợp đồng cam kết, chẳng hạn giao dịch lưu dữ liệu đã commit. Không trả thành công rồi mới phát hiện bước lưu bắt buộc bị thất bại.

### Đọc và sửa một phần

```http
GET /tasks/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Phản hồi `200` chứa bản biểu diễn hiện tại cùng `ETag`. Sau đó máy khách có thể gửi:

```http
PATCH /tasks/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "task-42-v1"

{"completed":true}
```

Nếu điều kiện còn đúng và cập nhật thành công, máy chủ có thể trả `200` cùng bản biểu diễn mới và `ETag` mới. Nếu không cần gửi bản biểu diễn, có thể trả `204` với các header phù hợp và không có body. Việc chọn một trong hai nên thống nhất trong hợp đồng API.

### Xóa

```http
DELETE /tasks/42 HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 204 No Content
```

Máy khách không được gọi bộ phân tích JSON vô điều kiện cho mọi phản hồi thành công. Với phản hồi `204`, không có dữ liệu JSON để phân tích. Sau khi xóa, `GET /tasks/42` có thể trả `404`, hoặc `410` nếu ứng dụng biết và muốn công khai rằng tài nguyên đã bị gỡ lâu dài.

### Công việc chạy nền

Xuất báo cáo lớn không nhất thiết hoàn tất trong một yêu cầu:

```http
POST /export-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /export-jobs/job-17
Content-Type: application/json

{"id":"job-17","state":"queued","status_url":"/export-jobs/job-17"}
```

Hợp đồng này dùng `Location` để chỉ tài nguyên theo dõi; không có quy tắc rằng mọi phản hồi `202` bắt buộc dùng header đó. Máy khách đọc `status_url` để theo dõi `queued`, `running`, `succeeded` hoặc `failed`. `GET` vào tài nguyên theo dõi có thể trả `200` ở cả bốn trạng thái vì thao tác đọc đã thành công. Không để mã `202` bị hiểu thành bảo đảm rằng báo cáo cuối cùng chắc chắn sẽ tạo được.

## Dùng điều kiện HTTP để tránh tải thừa và ghi đè dữ liệu

### Đọc có điều kiện với If-None-Match

Sau khi nhận `ETag: "task-42-v3"`, máy khách có thể hỏi bản biểu diễn đã thay đổi chưa:

```http
GET /tasks/42 HTTP/1.1
Host: api.example.test
If-None-Match: "task-42-v3"
```

Nếu bản biểu diễn vẫn khớp, máy chủ trả `304 Not Modified` cùng các header cần thiết, không gửi lại body. Máy khách sử dụng bản đã lưu và cập nhật metadata theo phản hồi. Nếu không còn khớp, máy chủ trả `200` với nội dung và validator mới.

`ETag` là giá trị mờ đối với máy khách. Ví dụ dùng số phiên bản để dễ đọc; khách hàng không nên tự tăng số hoặc suy ra cấu trúc của nó. Máy chủ phải bảo đảm validator phản ánh đúng bản biểu diễn được phục vụ.

### Ghi có điều kiện với If-Match

Hai người cùng đọc phiên bản 3 rồi chỉnh sửa có thể gây mất cập nhật:

1. Người A đọc công việc với `ETag: "task-42-v3"`.
2. Người B cũng đọc phiên bản 3, đổi tiêu đề; máy chủ lưu phiên bản 4.
3. Người A gửi bản chỉnh sửa dựa trên phiên bản 3, kèm `If-Match: "task-42-v3"`.
4. Máy chủ thấy điều kiện không còn đúng, trả `412 Precondition Failed` và không áp dụng sửa đổi của A.
5. A tải lại dữ liệu, xem khác biệt và quyết định cập nhật lại.

Với `If-Match`, dùng validator mạnh; một weak ETag có tiền tố `W/` không thỏa phép so sánh mạnh này. Quan trọng hơn, việc kiểm tra phiên bản và ghi dữ liệu phải là một thao tác nguyên tử, chẳng hạn câu lệnh cập nhật có điều kiện theo phiên bản trong giao dịch cơ sở dữ liệu. Đọc phiên bản, kiểm tra trong Python rồi ghi sau bằng một truy vấn độc lập vẫn có thể có khoảng trống tranh chấp.

Không nên tự động bỏ `If-Match` rồi gửi lại khi nhận `412`, vì như vậy cơ chế tránh ghi đè bị vô hiệu hóa. Cũng không dùng `409` để che việc một điều kiện HTTP cụ thể đã thất bại; `409` phù hợp hơn với xung đột nghiệp vụ, còn `412` mô tả lỗi điều kiện tiền đề.

## Sản phẩm mẫu: hợp đồng PUT bằng Python có thể kiểm thử

### Bối cảnh, đầu vào và sản phẩm đầu ra

Nhóm phát triển cần kiểm chứng hợp đồng ghi công việc tại URI do máy khách chọn trước khi gắn nó vào framework. Với ID `42` hợp lệ và người gọi đã được cấp quyền, chuỗi đầu vào gồm tạo công việc từ trạng thái chưa tồn tại, gửi lại cùng trạng thái, gửi thiếu trường và cố sửa công việc đã lưu trữ. Dữ liệu minh họa nằm trong bộ nhớ; không sử dụng dữ liệu thật của người dùng.

Ví dụ dưới đây chỉ hiện thực quyết định của `PUT`, không phải một máy chủ web hoàn chỉnh. Route của framework chịu trách nhiệm đọc và giải mã JSON, kiểm tra quyền, nạp dữ liệu rồi chuyển vào hàm. Kết quả gồm trạng thái tài nguyên kế tiếp và một phản hồi HTTP cần gửi **sau khi lưu thành công**. Sản phẩm đầu ra là một mô-đun Python thuần kèm các assertion cho cả nhánh thành công và ngoại lệ; lưu hai khối Python của mục này nối tiếp trong cùng một file sẽ có ví dụ chạy được với Python 3.10 trở lên.

Hợp đồng của ví dụ:

- Khách hàng chọn URI chứa `task_id`.
- `PUT` phải gửi đủ `title` và `completed`, không gửi trường khác.
- Công việc đã lưu trữ không được sửa.
- Tạo mới trả `201` cùng `Location`; thay thế trả `200`.
- Ví dụ tập trung vào phương thức và mã trạng thái, chưa hiện thực `If-Match`, giao dịch hay lưu trữ thật.

```python
from dataclasses import dataclass
import json


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    completed: bool
    archived: bool = False


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def json_response(status: int, data: dict, **headers: str) -> Response:
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    return Response(
        status=status,
        headers={"Content-Type": "application/json", **headers},
        body=body,
    )


def decide_put(task_id: str, current: Task | None, payload: object):
    valid = (
        isinstance(payload, dict)
        and set(payload) == {"title", "completed"}
        and isinstance(payload["title"], str)
        and bool(payload["title"].strip())
        and type(payload["completed"]) is bool
    )
    if not valid:
        return current, json_response(
            422,
            {"code": "invalid_task", "message": "Cần title và completed hợp lệ."},
        )

    if current is not None and current.archived:
        return current, json_response(
            409,
            {"code": "task_archived", "message": "Không thể sửa công việc đã lưu trữ."},
        )

    updated = Task(
        id=task_id,
        title=payload["title"],
        completed=payload["completed"],
    )
    created = current is None
    headers = {"Location": f"/tasks/{task_id}"} if created else {}
    response = json_response(
        201 if created else 200,
        {"id": updated.id, "title": updated.title, "completed": updated.completed},
        **headers,
    )
    return updated, response
```

Mã minh họa dùng cú pháp Python 3.10 trở lên. `task_id` được giả định đã qua kiểm tra định dạng và thuộc phạm vi mà người gọi được phép truy cập. Nếu ID có thể chứa ký tự đặc biệt, lớp định tuyến cần xử lý và mã hóa URI phù hợp trước khi tạo `Location`.

Một vài kiểm tra nhỏ cho hợp đồng:

```python
payload = {"title": "Viết kiểm thử", "completed": False}

first, first_response = decide_put("42", None, payload)
assert first_response.status == 201
assert first_response.headers["Location"] == "/tasks/42"

second, second_response = decide_put("42", first, payload)
assert second_response.status == 200
assert second == first  # Trạng thái dự kiến không đổi khi lặp cùng PUT.

unchanged, invalid_response = decide_put("42", first, {"title": "Thiếu trường"})
assert invalid_response.status == 422
assert unchanged == first

archived = Task("42", "Đã lưu trữ", False, archived=True)
unchanged, conflict_response = decide_put("42", archived, payload)
assert conflict_response.status == 409
assert unchanged == archived
```

Các đầu ra mà các assertion trong ví dụ kiểm tra có ý nghĩa như sau:

| Đầu vào/trạng thái trước | Trạng thái sau | Phản hồi dự kiến |
|---|---|---|
| Chưa có `42`; body đầy đủ | Tạo `Task` có ID `42` | `201`, `Location: /tasks/42`, JSON của công việc |
| Đã có `42`; gửi lại cùng body | Không đổi trạng thái dự kiến | `200`, JSON của cùng công việc |
| Đã có `42`; thiếu `completed` | Giữ nguyên công việc cũ | `422`, body có `code: invalid_task` |
| `42` đã lưu trữ; body hợp lệ | Giữ nguyên cả cờ `archived` | `409`, body có `code: task_archived` |

### Phân tích lựa chọn thiết kế và nhánh biên

1. **Tách quyết định khỏi lưu trữ:** hàm trả về ứng viên trạng thái mới và phản hồi dự kiến, nên kiểm thử được mà không cần máy chủ hay cơ sở dữ liệu. Lớp gọi phải lưu thành công trước khi gửi phản hồi thành công; nếu commit thất bại, không được dùng phản hồi dự kiến đó.
2. **Kiểm tra đúng tập trường:** so sánh `set(payload)` với hai trường được phép giúp tránh biến `PUT` thành `PATCH` và từ chối cả trường ngoài hợp đồng. Kiểm tra `type(payload["completed"]) is bool` không chấp nhận số `0` hoặc `1` thay cho boolean.
3. **Phân biệt tạo và thay thế:** URI do khách chọn nên `PUT` có thể tạo tài nguyên chưa tồn tại. Lần tạo trả `201` có `Location`; lần lặp trả `200` dù hiệu ứng trạng thái vẫn lũy đẳng.
4. **Không gây thay đổi ở nhánh từ chối:** dữ liệu không hợp lệ hoặc công việc đã lưu trữ đều trả lại `current`. Kiểm tra dữ liệu đứng trước kiểm tra lưu trữ là thứ tự đã chọn trong hàm này; khi tích hợp, không dùng thông báo lỗi để làm lộ tài nguyên ngoài quyền truy cập.

Nhánh biên quan trọng là `{"title": "   ", "completed": false}`: chuỗi chỉ có khoảng trắng bị từ chối bằng `422`, không tạo tài nguyên rỗng. Hàm dùng `strip()` để kiểm tra, nhưng giữ nguyên tiêu đề hợp lệ thay vì âm thầm chuẩn hóa; nếu muốn cắt khoảng trắng khi lưu, phải đưa quy tắc đó vào hợp đồng và kiểm thử. Hàm chưa giải quyết cập nhật đồng thời: lớp lưu trữ thực tế phải kết hợp điều kiện phiên bản với thao tác ghi, không suy ra rằng ví dụ trong bộ nhớ đã bảo đảm `If-Match`.

Trong ứng dụng thật, tách tiếp các trách nhiệm:

1. Lớp HTTP phân biệt JSON sai cú pháp (`400`) với dữ liệu đã giải mã nhưng không hợp lệ theo hợp đồng (`422` trong ví dụ).
2. Lớp xác thực và phân quyền kiểm tra người gọi trước khi cho đọc hoặc sửa tài nguyên.
3. Lớp nghiệp vụ quyết định thay đổi có được phép không.
4. Lớp lưu trữ commit thay đổi và các bản ghi chống trùng cần thiết trong ranh giới giao dịch phù hợp.
5. Lớp HTTP tạo phản hồi tương ứng với kết quả đã được xác nhận.

Các kiểm tra hàm trên chưa thay thế kiểm thử tích hợp. Cần gửi yêu cầu thật qua ứng dụng để xác nhận phương thức, mã trạng thái, header, body và hành vi lưu dữ liệu. Đặc biệt kiểm tra `HEAD`, `204`, `304` không có body; `405` có `Allow`; và lỗi phân quyền không làm lộ dữ liệu.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Trả `200` cho mọi kết quả, kể cả không tìm thấy | Máy khách và công cụ giám sát hiểu nhầm thành công | Dùng mã HTTP phù hợp, giữ mã lỗi nghiệp vụ trong body để bổ sung |
| Dùng `GET` cho hành động thay đổi dữ liệu | Tải trước, bot hoặc cache có thể kích hoạt ngoài ý muốn | Dùng phương thức thay đổi trạng thái và kiểm tra quyền thích hợp |
| Gửi `{}` cùng `204` | Vi phạm ý nghĩa không có nội dung | Bỏ body hoặc chọn `200` khi cần JSON |
| Dùng `206` cho mọi trang kết quả | Nhầm phân trang ứng dụng với yêu cầu phạm vi HTTP | Trả `200` với metadata phân trang phù hợp |
| Coi `PUT` là cập nhật trường bất kỳ | Máy khách không biết trường vắng mặt được xử lý ra sao | Công bố trạng thái thay thế; dùng `PATCH` cho bản vá |
| Thử lại mọi `POST` sau timeout | Có thể tạo trùng tài nguyên hoặc thao tác | Thiết kế chống trùng hoặc tra cứu kết quả trước khi gửi lại |
| Trả `201` ngay khi đưa việc vào hàng đợi, dù tài nguyên cam kết chưa được tạo | Báo hoàn tất sớm hơn thực tế | Xác định tài nguyên nào đã tạo; dùng `202` khi thao tác đích mới được tiếp nhận |
| Chỉ kiểm tra `If-Match` trong bộ nhớ rồi ghi không điều kiện | Vẫn có thể ghi đè thay đổi đồng thời | Gắn kiểm tra phiên bản với thao tác ghi nguyên tử |
| Đưa stack trace hoặc lỗi SQL vào phản hồi | Rò rỉ cấu trúc và thông tin nội bộ | Trả thông báo công khai ổn định, lưu chi tiết trong log được bảo vệ |

Mã lỗi trong body như `task_archived` nên ổn định để máy khách xử lý bằng chương trình. Thông điệp có thể được dịch cho con người. Không buộc khách hàng phân tích chuỗi “Không thể sửa công việc đã lưu trữ.” để biết nguyên nhân lỗi.

## Bài thực hành

### Bài 1. Tài nguyên, phương thức và phản hồi đọc

Dịch vụ có tài nguyên `/tasks/42`, chỉ có bản biểu diễn JSON; công việc có `title` và `completed`. Danh sách `/tasks` hiện rỗng đối với một người dùng khác. Cho ba nhu cầu độc lập: đọc công việc `42`, chỉ lấy metadata của nó, và đọc danh sách rỗng. Lập bảng đầu ra gồm phương thức, URI, mã thành công, `Content-Type` khi có nội dung và quy tắc body. Giải thích tại sao không dùng `404` cho danh sách rỗng.

### Bài 2. Kiểm tra biên cho hàm PUT

Cho `current = Task("42", "Bản cũ", False)` và bốn payload độc lập: `{"title": "   ", "completed": False}`, `{"title": "Mới", "completed": 1}`, `{"title": "Mới"}`, `{"title": "Mới", "completed": True, "id": "99"}`. Với mỗi payload, dự đoán status và trạng thái trả về từ `decide_put`. Viết một đoạn kiểm thử bằng vòng lặp và assertion cho cả bốn trường hợp; không thay đổi quy tắc kiểm tra của sản phẩm mẫu để làm test qua.

### Bài 3. Tránh mất cập nhật

A và B cùng đọc `/tasks/42` với ETag mạnh `"task-42-v3"`. A đổi tiêu đề thành `"Đóng gói"` và ghi thành công phiên bản 4. B định đổi `completed` thành `true`, vẫn dựa vào phiên bản 3. API sử dụng JSON Merge Patch và yêu cầu kiểm tra phiên bản khi ghi. Viết yêu cầu của B với các header cần thiết, phản hồi khi phiên bản không còn khớp, rồi mô tả các bước để B tiếp tục mà không ghi đè thay đổi của A. Đầu ra cần nêu rõ dữ liệu có bị thay đổi bởi yêu cầu thất bại hay không và điểm cần bảo đảm nguyên tử.

### Bài 4. Thiết kế hợp đồng cho vòng đời và tác vụ nền

Bạn đang thiết kế dịch vụ quản lý công việc có các quy tắc sau:

- Máy chủ cấp ID khi tạo công việc qua `/tasks`.
- Mỗi công việc có `title` và `completed` là các trường có thể sửa.
- Công việc đã lưu trữ vẫn đọc được nhưng không được chỉnh sửa.
- Mọi JSON sai cú pháp bị từ chối; JSON đúng cú pháp nhưng vi phạm quy tắc trường dùng một mã lỗi riêng theo hợp đồng đã chọn.
- Xuất CSV được xử lý nền. Máy khách cần một URI để theo dõi tiến độ.
- Các cập nhật có điều kiện phải tránh ghi đè phiên bản mà người khác vừa sửa.

Với mỗi tình huống, chọn phương thức, URI, mã trạng thái và các header hoặc nội dung quan trọng:

1. Tạo công việc mới và nhận lại bản biểu diễn.
2. Lấy danh sách khi người dùng chưa có công việc nào.
3. Thay thế đầy đủ trạng thái có thể sửa của công việc hiện có.
4. Chỉ đổi `completed` sang `true` bằng JSON Merge Patch.
5. Gửi `POST` đến URI của một công việc chỉ hỗ trợ đọc, thay thế, vá và xóa.
6. Sửa công việc đã lưu trữ khi không có điều kiện HTTP thất bại nào khác.
7. Gửi cập nhật với `If-Match` không khớp phiên bản hiện tại.
8. Xóa thành công và không cần nhận thêm dữ liệu.
9. Yêu cầu xuất CSV chưa thể hoàn tất ngay.
10. Đọc tài nguyên với `If-None-Match` khớp bản biểu diễn hiện tại.

Đầu ra là bảng 10 dòng đủ các cột phương thức, URI, status và header/body quan trọng. Chọn nhất quán `400` cho JSON sai cú pháp và `422` cho JSON hợp lệ nhưng vi phạm quy tắc trường; bổ sung hai dòng lỗi này vào cuối bảng để hoàn thiện hợp đồng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một bảng phù hợp là:

| Nhu cầu | Phương thức và URI | Status | Header và body |
|---|---|---|---|
| Đọc công việc | `GET /tasks/42` | `200` | `Content-Type: application/json`, JSON công việc |
| Chỉ lấy metadata | `HEAD /tasks/42` | `200` | Metadata như GET theo quy tắc HEAD, không có body |
| Danh sách rỗng | `GET /tasks` | `200` | `Content-Type: application/json`, `[]` theo hợp đồng |

Danh sách rỗng vẫn là bản biểu diễn hợp lệ của tài nguyên tập hợp đang tồn tại; `404` sẽ diễn đạt khác về tài nguyên đích. Nếu `HEAD` có `Content-Length`, đó là độ dài body của GET tương ứng, không phải một body được gửi cùng HEAD.

**Bài 2.** Cả bốn trường hợp đều trả `422` và giữ nguyên `current`: lần lượt sai tiêu đề, sai kiểu boolean, thiếu trường và thừa trường. Có thể thêm đoạn sau vào cuối file minh họa để tự chạy kiểm chứng:

```python
current = Task("42", "Bản cũ", False)
invalid_payloads = [
    {"title": "   ", "completed": False},
    {"title": "Mới", "completed": 1},
    {"title": "Mới"},
    {"title": "Mới", "completed": True, "id": "99"},
]
for invalid in invalid_payloads:
    after, response = decide_put("42", current, invalid)
    assert response.status == 422
    assert after == current
    assert json.loads(response.body)["code"] == "invalid_task"
```

Các assertion về trạng thái quan trọng như assertion về status: một phản hồi lỗi đúng mã nhưng đã sửa dữ liệu vẫn là lỗi triển khai.

**Bài 3.** Yêu cầu ban đầu của B:

```http
PATCH /tasks/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "task-42-v3"

{"completed":true}
```

Máy chủ trả `412 Precondition Failed` vì ETag hiện tại là phiên bản 4, không áp dụng bản vá và giữ tiêu đề do A đã lưu. B đọc lại tài nguyên, xem hoặc xác nhận khác biệt rồi gửi bản vá dựa trên ETag mới nếu vẫn muốn cập nhật. Không bỏ `If-Match` để thử lại mù quáng; thao tác so sánh phiên bản và ghi phải nguyên tử để không có một cập nhật khác chen vào giữa. Nếu điều kiện còn đúng và commit thành công, API có thể chọn `200` kèm JSON và ETag mới hoặc `204` không có body theo hợp đồng.

**Bài 4.** Bảng hợp đồng gợi ý:

| Tình huống | Phương thức | URI | Status | Header/body và giải thích |
|---|---|---|---|---|
| 1 | `POST` | `/tasks` | `201` | `Location` đến công việc vừa tạo, body JSON vì cần trả bản biểu diễn |
| 2 | `GET` | `/tasks` | `200` | Danh sách rỗng theo cấu trúc đã công bố vì tập hợp vẫn tồn tại |
| 3 | `PUT` | `/tasks/{id}` | `200` | Bản biểu diễn sau thay thế; cũng có thể chọn `204` nếu không cần body |
| 4 | `PATCH` | `/tasks/{id}` | `200` | Gửi `Content-Type: application/merge-patch+json`, nhận bản biểu diễn sau vá; có thể chọn `204` không body |
| 5 | `POST` | `/tasks/{id}` | `405` | `Allow: GET, HEAD, PUT, PATCH, DELETE` nếu đây là đầy đủ tập phương thức hỗ trợ; thêm `OPTIONS` nếu máy chủ hỗ trợ nó tại đích này |
| 6 | `PUT` hoặc `PATCH` | `/tasks/{id}` | `409` | Mã lỗi `task_archived` giải thích xung đột trạng thái; không sửa công việc |
| 7 | `PUT` hoặc `PATCH` | `/tasks/{id}` | `412` | Gửi `If-Match` cũ; không áp dụng cập nhật vì điều kiện phiên bản không thỏa |
| 8 | `DELETE` | `/tasks/{id}` | `204` | Không có body vì đã hoàn tất và không cần trả dữ liệu |
| 9 | `POST` | `/export-jobs` | `202` | Nội dung hoặc liên kết chỉ cách theo dõi vì xuất CSV chưa hoàn tất |
| 10 | `GET` | `/tasks/{id}` | `304` | Gửi `If-None-Match` khớp; không body, máy khách tái sử dụng bản đã lưu |
| JSON sai cú pháp | `POST` | `/tasks` | `400` | Không tạo công việc vì chưa giải mã được nội dung |
| JSON vi phạm quy tắc trường | `PUT` | `/tasks/{id}` | `422` | Mã lỗi ổn định; không thay đổi trạng thái vì dữ liệu không thỏa hợp đồng |

Các mã phản ánh kết quả cụ thể: `201` cho tài nguyên vừa tạo, `202` cho xử lý còn tiếp diễn, `409` cho xung đột nghiệp vụ, `412` cho điều kiện HTTP thất bại và `304` cho việc có thể tái sử dụng bản đã lưu. Không coi `202` là bảo đảm công việc nền sẽ thành công. Nếu cả quy tắc nghiệp vụ lẫn điều kiện phiên bản có vấn đề, phải áp dụng thứ tự đánh giá phù hợp, không chọn mã theo phép ưu tiên tùy ý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `DELETE` có thể trả `204` ở lần đầu và `404` ở lần sau mà vẫn lũy đẳng?
2. Vì sao không nên tự động gửi lại `POST /tasks` sau một lần timeout?
3. `GET` an toàn có đồng nghĩa mọi người đều được đọc và cache chia sẻ được lưu phản hồi không?
4. Khi nào dùng `200`, `201` và `202` cho một yêu cầu `POST`? Điều gì xảy ra nếu luôn trả `201`?
5. `Accept` khác `Content-Type` ở đâu, và hai lỗi `406`, `415` giúp máy khách sửa gì?
6. `If-None-Match` khác `If-Match` ở mục đích và kết quả thất bại điều kiện như thế nào trong các ví dụ đọc/ghi của bài?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lũy đẳng xét hiệu ứng dự kiến lên trạng thái, không đòi các phản hồi giống nhau. Sau một hoặc nhiều lần xóa cùng tài nguyên, nó không còn được cung cấp như trước; lần sau báo không tìm thấy không làm tính chất đó mất đi.
2. Timeout chỉ cho biết máy khách chưa nhận kết quả đúng hạn; máy chủ có thể đã tạo công việc. Gửi lại có thể tạo trùng, nên cần cơ chế chống trùng bền vững hoặc cách tra cứu kết quả theo hợp đồng trước khi quyết định thử lại.
3. Không. An toàn mô tả ý định không thay đổi nghiệp vụ, không cấp quyền đọc. Phân quyền và chính sách cache như `private` hoặc `no-store` là các quyết định riêng, đặc biệt với dữ liệu của từng người dùng.
4. `200` có thể trả kết quả xử lý đã hoàn tất, `201` dùng khi đã tạo tài nguyên, còn `202` khi mới tiếp nhận và chưa hoàn tất. Luôn trả `201` khiến máy khách tin tài nguyên cam kết đã sẵn sàng dù việc xử lý có thể còn thất bại về sau.
5. `Accept` nêu định dạng phản hồi mong muốn; `Content-Type` mô tả nội dung đang gửi. `406` cho biết không cung cấp được bản biểu diễn phù hợp yêu cầu thương lượng, còn `415` yêu cầu sửa định dạng nội dung gửi lên hoặc chọn định dạng được máy chủ hỗ trợ.
6. Trong GET của bài, `If-None-Match` khớp bản hiện tại dẫn đến `304` không body để dùng bản đã lưu. Với cập nhật, `If-Match` không khớp dẫn đến `412` và không ghi thay đổi, nhằm tránh đè lên phiên bản mới; phép so sánh này cần validator mạnh và ghi nguyên tử.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi endpoint định danh rõ tài nguyên tập hợp hay tài nguyên đơn, không cần fragment để định tuyến phía máy chủ.
- [ ] `GET` và `HEAD` không thực hiện thay đổi nghiệp vụ; phân quyền đọc được kiểm tra trên từng tài nguyên.
- [ ] Hợp đồng `PUT` nêu đủ trường bắt buộc, trường chỉ đọc và cách xử lý trường thiếu; định dạng `PATCH` được công bố rõ.
- [ ] Tạo mới đã commit trước phản hồi thành công; `201` có URI tài nguyên mới qua `Location` khi cần cho máy khách.
- [ ] Tác vụ nền dùng `202` khi chưa xong và cung cấp cách theo dõi cả thành công lẫn thất bại cuối cùng.
- [ ] Kiểm thử xác nhận `HEAD`, `204` và `304` không có body; máy khách không phân tích JSON vô điều kiện.
- [ ] `405` có `Allow`, `401` có `WWW-Authenticate` phù hợp và không nhầm `Allow` với chính sách CORS.
- [ ] Nhánh lỗi JSON, dữ liệu, xung đột và điều kiện phiên bản trả mã nhất quán, không làm thay đổi dữ liệu hoặc lộ lỗi nội bộ.
- [ ] Kiểm thử đồng thời xác nhận `If-Match` được gắn với ghi nguyên tử; nhận `412` không tự động bỏ điều kiện để ghi lại.
- [ ] Chính sách thử lại và cache được xác định riêng: xử lý nguy cơ trùng `POST`, dữ liệu riêng tư và validator đúng bản biểu diễn.

## Ghi nhớ khi thiết kế một endpoint

Bắt đầu từ tài nguyên và thay đổi mà khách hàng thực sự muốn yêu cầu. Chọn phương thức theo ý định đó, rồi chọn mã trạng thái theo kết quả đã xảy ra. Sau cùng, xác định bản biểu diễn và header mà máy khách cần để tiếp tục làm việc: `Location` để tìm tài nguyên mới, `Allow` để sửa phương thức sai, validator để đọc có điều kiện hoặc tránh ghi đè.

Một endpoint tốt phải trả lời rõ bốn câu hỏi: yêu cầu tác động lên cái gì, có được thử lại không, kết quả đã hoàn tất hay mới được tiếp nhận và máy khách nên làm gì tiếp theo. Hợp đồng này cần nhất quán từ mã Python, giao dịch cơ sở dữ liệu đến kiểm thử và cấu hình máy chủ phục vụ ứng dụng.

## Tài liệu tham khảo

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu ngữ nghĩa tài nguyên, phương thức, mã trạng thái, header và thứ tự đánh giá điều kiện HTTP.
- [IETF RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): Tra cứu hợp đồng PATCH, yêu cầu áp dụng bản vá nguyên tử và các lỗi liên quan.
- [IETF RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): Tra cứu cách áp dụng bản vá JSON, ý nghĩa của trường vắng mặt, giá trị `null` và thay thế giá trị không phải đối tượng.
