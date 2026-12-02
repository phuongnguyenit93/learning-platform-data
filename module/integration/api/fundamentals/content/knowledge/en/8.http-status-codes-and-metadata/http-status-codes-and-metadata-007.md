# Phân biệt 401, 403 và 404 trong thiết kế trải nghiệm truy cập

Trong một API tích hợp, mã trạng thái HTTP là một phần của **hợp đồng giao tiếp** giữa hệ thống cung cấp dịch vụ và hệ thống gọi. Khi một yêu cầu không truy cập được dữ liệu, ba mã `401 Unauthorized`, `403 Forbidden` và `404 Not Found` có thể dẫn đến ba hành vi hoàn toàn khác nhau ở ứng dụng khách: yêu cầu đăng nhập, thông báo thiếu quyền, hoặc hiển thị tài nguyên không khả dụng.

Bài học thuộc chương **Mã trạng thái HTTP và metadata của phản hồi**, tập trung vào cách chọn mã vừa đúng ngữ nghĩa HTTP, vừa hỗ trợ trải nghiệm nhất quán, không tiết lộ thông tin nhạy cảm. Bối cảnh ví dụ là API quản lý dự án, tài liệu và báo cáo dành cho nhiều tổ chức (multi-tenant).

## 1. Ba câu hỏi cần tách biệt

Hãy xét lời gọi `GET /v1/projects/p_204`. Khi server không trả dữ liệu, nguyên nhân có thể là:

1. Người gọi **chưa chứng minh được danh tính**: chưa gửi access token, token sai hoặc hết hạn.
2. Server **nhận diện được người gọi**, nhưng người đó không được thực hiện thao tác yêu cầu.
3. Không tìm thấy dự án với ID đó, **hoặc chính sách bảo mật yêu cầu không tiết lộ** liệu dự án có tồn tại hay không.

Ba trường hợp tương ứng với các ý nghĩa chính sau:

| Mã HTTP | Câu hỏi mà phản hồi trả lời | Trường hợp điển hình | Hướng xử lý của client |
|---|---|---|---|
| `401 Unauthorized` | Đã cung cấp thông tin xác thực hợp lệ cho tài nguyên được bảo vệ chưa? | Không có token, token không hợp lệ, token hết hạn | Xử lý đăng nhập/xác thực lại; có thể làm mới token theo chính sách |
| `403 Forbidden` | Với danh tính/ngữ cảnh hiện tại, yêu cầu này có được phép không? | Đã đăng nhập nhưng thiếu quyền xuất báo cáo, thiếu vai trò hoặc không đáp ứng chính sách | Giải thích quyền bị hạn chế; hướng dẫn xin quyền nếu phù hợp |
| `404 Not Found` | Có tài nguyên mà server sẵn sàng biểu lộ tại URI này không? | ID không tồn tại, tài nguyên đã bị xóa, hoặc tài nguyên bị ẩn để tránh lộ sự tồn tại | Hiển thị trạng thái không tìm thấy/không khả dụng; điều hướng về danh sách |

> Tên chuẩn của `401` là **Unauthorized**, nhưng về ngữ nghĩa nó thường chỉ việc **thiếu hoặc thất bại trong xác thực (authentication)**. `403` mới là tín hiệu thường dùng khi **từ chối cấp quyền (authorization)**. Không suy luận từ riêng từ “Unauthorized” rằng đó là lỗi phân quyền.

Hai khái niệm nền tảng:

- **Authentication – xác thực:** “Người gọi là ai và bằng chứng danh tính có hợp lệ không?” Ví dụ kiểm tra bearer token, phiên đăng nhập hoặc mTLS.
- **Authorization – phân quyền:** “Danh tính này được xem tài nguyên nào và thực hiện thao tác nào, trong ngữ cảnh nào?” Ví dụ vai trò, quyền sở hữu, phạm vi OAuth, tổ chức, trạng thái đối tượng.

Một người đăng nhập hợp lệ vẫn có thể gặp `403`; một tài nguyên có thật vẫn có thể được trình bày là `404`.

## 2. Khi nào trả 401: cần xác thực hợp lệ

Trả `401` khi endpoint yêu cầu xác thực nhưng yêu cầu hiện tại chưa có thông tin xác thực hợp lệ. Các tình huống phổ biến gồm:

- Không gửi `Authorization` đến endpoint được bảo vệ.
- Gửi bearer token không đúng định dạng, bị thu hồi hoặc không xác minh được.
- Access token đã hết hạn và chưa được làm mới thành công.
- Phiên đăng nhập không còn hợp lệ.

Ví dụ một client gọi thông tin cá nhân mà không gửi token:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server phản hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="integration-api"
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "AUTHENTICATION_REQUIRED",
    "message": "Cần xác thực để truy cập tài nguyên này.",
    "requestId": "req_a17"
  }
}
```

**Điểm hợp đồng quan trọng:** Theo ngữ nghĩa HTTP, phản hồi `401` phải có ít nhất một **challenge** trong header `WWW-Authenticate`, chỉ ra cách xác thực phù hợp với tài nguyên. Với API dùng bearer token, challenge có thể là `Bearer realm="integration-api"`. `WWW-Authenticate` mô tả cơ chế xác thực; nó không đồng nghĩa server bắt buộc hiển thị một màn hình đăng nhập.

Khi bearer token đã gửi nhưng bị từ chối, phản hồi có thể thêm thông tin theo chuẩn Bearer:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="integration-api", error="invalid_token"
Cache-Control: no-store
```

Thông tin lỗi nên đủ cho client chọn hành động, nhưng tránh phản hồi các chi tiết như chữ ký token sai ở bước nào, cấu hình xác minh nội bộ, hoặc nội dung token. Với yêu cầu hoàn toàn chưa có token, challenge đơn giản thường phù hợp hơn việc lộ chi tiết lỗi.

**Trải nghiệm truy cập:** Một ứng dụng có cơ chế refresh token có thể thử làm mới **một lần** khi nhận `401` do token không hợp lệ/hết hạn, rồi gửi lại yêu cầu khi refresh thành công. Nếu refresh thất bại, ứng dụng yêu cầu đăng nhập lại và có thể lưu đường dẫn người dùng đang truy cập nếu an toàn. Không nên lặp vô hạn chuỗi “401 → refresh → gọi lại → 401”.

## 3. Khi nào trả 403: đã hiểu yêu cầu nhưng không cho phép

`403 Forbidden` cho biết server hiểu yêu cầu nhưng từ chối thực hiện. Trong API có đăng nhập, mã này thường xuất hiện khi danh tính đã hợp lệ nhưng **thiếu quyền thực hiện hành động**.

Ví dụ người dùng có vai trò `viewer` xem được báo cáo nhưng không có quyền xuất dữ liệu:

```http
POST /v1/reports/r_52/exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-hop-le>
Content-Type: application/json

{"format": "csv"}
```

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "INSUFFICIENT_PERMISSION",
    "message": "Bạn không có quyền xuất báo cáo.",
    "requestId": "req_b28"
  }
}
```

Ở đây đăng nhập lại bằng **cùng danh tính và cùng quyền** sẽ không giải quyết vấn đề. UI nên thông báo hành động bị giới hạn, có thể hiển thị nút “Yêu cầu cấp quyền” nếu quy trình quản trị cho phép. Với client tích hợp tự động, nên ghi nhận lỗi phân quyền để người quản trị điều chỉnh quyền/scopes.

`403` không nhất thiết đòi hỏi người dùng đã đăng nhập: một endpoint có thể từ chối yêu cầu theo chính sách mạng, khu vực, tenant hoặc điều kiện khác mà việc gửi thêm credentials không khắc phục được. Vì vậy, diễn đạt chính xác hơn là **server từ chối thực hiện trong ngữ cảnh hiện tại**, còn “đã xác thực nhưng thiếu quyền” là trường hợp thường gặp.

Nếu API dùng OAuth 2.0 Bearer và thiếu scope, có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="integration-api", error="insufficient_scope"
```

Thông tin về scope cần thiết có thể giúp ứng dụng tích hợp sửa cấu hình, **chỉ khi việc tiết lộ scope không vi phạm chính sách bảo mật**. Không nên trả danh sách vai trò, quy tắc kiểm tra quyền hoặc cấu trúc tài nguyên nội bộ chỉ để giải thích `403`.

## 4. Khi nào trả 404: không tìm thấy hoặc cố ý không tiết lộ

`404 Not Found` không chỉ áp dụng khi ID không tồn tại. HTTP cho phép server dùng `404` để **không xác nhận sự tồn tại của tài nguyên đang bị cấm truy cập**.

Ví dụ một tổ chức A có dự án `p_204`. Người dùng của tổ chức B tự đoán ID và gọi:

```http
GET /v1/projects/p_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-cua-to-chuc-B>
```

Nếu trả `403` cho ID có thật, nhưng `404` cho ID không có thật, kẻ gọi có thể thử hàng loạt ID và biết dự án nào tồn tại. Với tài nguyên cần bảo vệ danh tính hoặc sự tồn tại, server có thể trả **cùng kiểu `404`** cho cả hai trường hợp:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Không tìm thấy tài nguyên.",
    "requestId": "req_c39"
  }
}
```

Ứng dụng khách không thể và **không nên cố suy đoán** liệu đó là tài nguyên thật bị ẩn hay ID không tồn tại. Nếu thiết kế chọn ẩn sự tồn tại, thông báo UI phải giữ trung tính, chẳng hạn “Không tìm thấy hoặc không thể truy cập tài nguyên này”, và điều hướng trở về danh sách mà người dùng được phép xem.

Lựa chọn `403` hay `404` cho một tài nguyên có thật nhưng bị hạn chế tùy thuộc chính sách **khả năng nhìn thấy (visibility)**:

- Nếu người dùng **được phép biết tài nguyên tồn tại** nhưng không được làm hành động cụ thể, `403` thường hữu ích hơn (ví dụ xem tên tài liệu nhưng không được tải bản gốc).
- Nếu người dùng **không được phép biết tài nguyên tồn tại**, trả `404` giúp che giấu thông tin (ví dụ dự án nội bộ của tenant khác).
- Nếu URI thực sự không định danh tài nguyên hiện có, trả `404` theo nghĩa thông thường.

Dùng `404` để che giấu tài nguyên là **một lựa chọn bảo mật có chủ đích**, không phải quy tắc “cứ thiếu quyền thì trả 404”. Việc thay `403` thành `404` cần được mô tả trong hợp đồng API và áp dụng nhất quán.

## 5. Quy trình ra quyết định theo xác thực, hiển thị và hành động

Để phân biệt ổn định trong cả backend và client, nên xác định rõ ba lớp chính sách:

1. **Yêu cầu xác thực của endpoint:** có cần credentials hợp lệ không?
2. **Khả năng nhìn thấy tài nguyên:** có thể cho danh tính hiện tại biết đối tượng tồn tại không?
3. **Quyền thực hiện thao tác:** với đối tượng người dùng được biết, thao tác cụ thể có được phép không?

```mermaid
flowchart TD
    A["Nhận yêu cầu API"] --> B{"Endpoint yêu cầu xác thực?"}
    B -->|Có| C{"Thông tin xác thực hợp lệ?"}
    C -->|Không| X["401 + WWW-Authenticate"]
    C -->|Có| D{"Tài nguyên tồn tại và được phép nhìn thấy?"}
    B -->|Không| D
    D -->|Không| Y["404 với thông báo trung tính"]
    D -->|Có| E{"Được phép thực hiện thao tác?"}
    E -->|Không| Z["403 hoặc 404 nếu phải ẩn sự tồn tại"]
    E -->|Có| F["Thực thi và trả kết quả tương ứng"]
```

Sơ đồ là **mẫu quyết định** cho endpoint truy cập tài nguyên; không thay thế quy tắc của từng hệ thống. Ví dụ, nếu việc tiết lộ tài nguyên không an toàn thì tầng kiểm tra “được phép nhìn thấy” phải bao gồm chính sách tenant, quyền sở hữu hoặc ACL trước khi quyết định trả `403`.

Bảng tình huống cho API quản lý dự án:

| Tình huống | Mã đề xuất | Lý do |
|---|---|---|
| Không có token khi gọi `GET /v1/me` | `401` | Chưa xác thực để biết người gọi là ai |
| Token hết hạn trên endpoint riêng tư | `401` | Credentials hiện tại không còn hợp lệ |
| User đã đăng nhập, xem được báo cáo nhưng không có quyền export | `403` | Tài nguyên được nhìn thấy, hành động bị cấm |
| User thuộc tenant B đoán ID dự án riêng của tenant A | `404` | Không được tiết lộ dự án tenant A có tồn tại |
| User có quyền truy cập dự án nhưng nhập ID không tồn tại | `404` | Không tìm thấy tài nguyên |
| User hợp lệ và có đủ quyền cho thao tác | `2xx` phù hợp | Yêu cầu được xử lý thành công |
| Yêu cầu bị chặn theo chính sách độc lập với việc đăng nhập | Thường `403` | Xác thực bổ sung không thay đổi quyết định từ chối |

**Quy tắc thực tế:** Trả cùng mã, header và cấu trúc lỗi cho các trường hợp mà chính sách bảo mật yêu cầu người gọi **không được phân biệt**. Việc khác biệt ở thời gian phản hồi, nội dung `message`, tiêu đề lỗi hoặc hành vi cache cũng có thể làm lộ thông tin nếu kẻ tấn công đo lặp nhiều lần.

## 6. Thiết kế hợp đồng phản hồi và trải nghiệm phía client

Mã HTTP cho client biết **nhóm hành động** cần thực hiện; mã lỗi ứng dụng ổn định giúp phân biệt chi tiết có ích khi không làm lộ thông tin. Một hợp đồng có thể dùng cấu trúc chung:

```json
{
  "error": {
    "code": "INSUFFICIENT_PERMISSION",
    "message": "Bạn không có quyền thực hiện thao tác này.",
    "requestId": "req_b28"
  }
}
```

Trong đó:

- HTTP status là tín hiệu chuẩn cho proxy, SDK, ứng dụng web/mobile và hệ thống giám sát.
- `error.code` là mã máy đọc được, nên ổn định và được tài liệu hóa; không phụ thuộc vào ngôn ngữ hiển thị.
- `error.message` ngắn gọn, an toàn để hiển thị; client có thể dịch/biên soạn lại theo ngữ cảnh.
- `requestId` hỗ trợ đối chiếu log, giúp nhóm vận hành tìm nguyên nhân nội bộ mà không cần tiết lộ chi tiết ra bên ngoài.

Không trả `200 OK` với một payload `{"success": false, "reason": "forbidden"}` cho trường hợp truy cập thất bại: client, cache, middleware và giám sát có thể hiểu nhầm là thành công.

### Bảng ánh xạ trạng thái sang hành vi người dùng

| HTTP | Trải nghiệm dành cho người dùng | Xử lý của SDK/client tự động | Cần tránh |
|---|---|---|---|
| `401` | Yêu cầu đăng nhập lại hoặc báo phiên hết hạn; giữ thao tác đang làm khi an toàn | Có thể refresh token một lần; nếu thất bại thì báo lỗi xác thực | Lặp refresh vô hạn; mặc định hiển thị “Bạn không có quyền” |
| `403` | “Bạn không có quyền thực hiện thao tác này”; gợi ý xin quyền nếu hợp lệ | Dừng thử lại cùng credentials; báo quyền/scope thiếu khi được phép | Chuyển người dùng về màn hình đăng nhập không cần thiết |
| `404` | “Không tìm thấy hoặc không thể truy cập tài nguyên”; gợi ý về danh sách | Coi tài nguyên không khả dụng đối với người gọi; kiểm tra URI hoặc luồng đồng bộ | Xác nhận “tài nguyên tồn tại nhưng bị ẩn” |

Trong giao diện web, phân biệt lỗi của **toàn trang** (truy cập đường dẫn sâu) với lỗi của **một hành động** (nhấn “Xuất báo cáo” trên trang đang xem). Với lỗi hành động `403`, nên giữ lại dữ liệu/trạng thái trang đang hợp lệ và hiển thị thông báo cạnh thao tác. Với `401`, giữ nội dung chưa gửi hoặc thông tin điều hướng nếu không gây lộ dữ liệu sau đăng xuất.

Đối với API dùng token, luồng xử lý đơn giản có thể mô tả như sau:

```text
Gửi yêu cầu với access token
  ├─ 2xx       → dùng dữ liệu
  ├─ 401       → nếu có cơ chế refresh và chưa thử: refresh rồi thử lại một lần
  │              nếu không thành công: yêu cầu đăng nhập/xác thực lại
  ├─ 403       → thông báo thiếu quyền, không tự lặp yêu cầu cùng credentials
  └─ 404       → hiển thị tài nguyên không khả dụng theo chính sách visibility
```

Client không nên tự chuyển `404` thành `403` bằng cách gọi thêm một endpoint “kiểm tra tài nguyên tồn tại không”; cách đó có thể phá vỡ chính sách che giấu dữ liệu.

## 7. Ví dụ triển khai backend: tách visibility khỏi permission

Giả sử endpoint `GET /v1/documents/:id/download` yêu cầu đăng nhập. Người dùng có thể được phép **nhìn thấy thông tin tài liệu** nhưng thiếu quyền tải file. Ngược lại, nếu tài liệu thuộc tenant khác thì ngay cả việc biết nó tồn tại cũng bị cấm.

Đây là mã giả minh họa thứ tự kiểm tra, không phụ thuộc framework:

```javascript
async function downloadDocument(request) {
  const principal = await authenticateBearer(request);

  if (!principal) {
    return response(401, {
      headers: {
        "WWW-Authenticate": 'Bearer realm="integration-api"',
        "Cache-Control": "no-store"
      },
      body: errorBody("AUTHENTICATION_REQUIRED")
    });
  }

  // Phương thức truy vấn đã ràng buộc tenant và visibility của principal.
  const document = await documentStore.findVisibleTo({
    documentId: request.params.id,
    tenantId: principal.tenantId,
    userId: principal.userId
  });

  if (!document) {
    // Không phân biệt ID sai với tài liệu thuộc tenant khác.
    return response(404, {
      headers: { "Cache-Control": "no-store" },
      body: errorBody("RESOURCE_NOT_FOUND")
    });
  }

  if (!can(principal, "download", document)) {
    return response(403, {
      headers: { "Cache-Control": "no-store" },
      body: errorBody("INSUFFICIENT_PERMISSION")
    });
  }

  return streamDownload(document);
}
```

`findVisibleTo` phải kiểm tra theo **danh tính từ thông tin xác thực đáng tin cậy**, không dựa vào `tenantId` hay `userId` do client tự khai trong query/body. Endpoint cần phòng chống **IDOR/BOLA** (truy cập trái phép đối tượng qua ID): không thể chỉ kiểm tra “người dùng đã đăng nhập” rồi đọc bản ghi theo ID.

Nếu hành động bị cấm đồng thời phải ẩn cả sự tồn tại tài nguyên, backend cần trả `404` tại nhánh chính sách tương ứng. Chính sách này nên được áp dụng nhất quán ở danh sách, truy cập trực tiếp, tìm kiếm, liên kết chia sẻ và endpoint metadata để tránh lộ sự tồn tại qua đường khác.

## 8. Metadata HTTP và các rủi ro khi tích hợp

Mã trạng thái là phần nổi; **header và cache policy** quyết định nhiều hành vi thực tế:

**`WWW-Authenticate`.** Với phản hồi `401`, cung cấp challenge phù hợp. Nếu hệ thống có nhiều cơ chế xác thực, tài liệu cần chỉ rõ cơ chế nào chấp nhận ở mỗi endpoint. Nếu dùng OAuth Bearer, có thể dùng `invalid_token` khi token không hợp lệ và `insufficient_scope` với `403` khi an toàn để công khai.

**`Cache-Control`.** `404` có thể được cache theo cơ chế HTTP nếu không bị giới hạn, nên một `404` phụ thuộc quyền của người gọi có nguy cơ trở thành kết quả sai cho người dùng khác hoặc tồn tại quá lâu sau khi quyền thay đổi. Với thông tin truy cập nhạy cảm, đặt chính sách rõ ràng như `Cache-Control: no-store`; chỉ dùng caching có phân tách người dùng/tenant khi đã đánh giá đúng cache key và shared cache.

**Thông tin phục vụ vận hành.** Ghi log nội bộ có cấu trúc gồm `requestId`, endpoint, quyết định xác thực/phân quyền, kết quả kiểm tra visibility và mã HTTP. Không ghi nguyên token, session secret hoặc dữ liệu nhạy cảm. Có thể quan sát số lượng `401` tăng sau khi token hết hạn hàng loạt, `403` tăng sau thay đổi vai trò, hoặc `404` tăng do URL sai; nhưng không suy luận rằng mọi `404` đều là dữ liệu không tồn tại.

**Độ tin cậy và an toàn.** Không tự retry hàng loạt lỗi `403`/`404` như lỗi mạng tạm thời. Giới hạn truy cập, phát hiện dò ID và bảo đảm chính sách che giấu nhất quán trên API gateway, backend và các dịch vụ phía sau. Không để API gateway trả `403` còn backend trả `404` cho cùng một tài nguyên cần che giấu mà không có chủ đích thiết kế.

**Phiên bản hợp đồng.** SDK có thể rẽ nhánh theo mã `401`/`403`/`404`, nên thay đổi từ `403` sang `404` có thể ảnh hưởng giao diện, luồng hỗ trợ và tự động hóa. Khi đổi visibility policy, cập nhật tài liệu endpoint, kiểm thử tích hợp và đánh giá tương thích với client hiện có.

## 9. Kiểm thử các trường hợp biên

Đừng chỉ kiểm tra payload của ca thành công. Một bộ kiểm thử hợp đồng cho endpoint riêng tư nên bao gồm:

| Ca kiểm thử | Điều kiện đầu vào | Kết quả cần xác minh |
|---|---|---|
| A. Thiếu xác thực | Endpoint cần token, request không có `Authorization` | `401`, có `WWW-Authenticate` phù hợp |
| B. Token hết hạn | Access token hết hiệu lực | `401`; client có chính sách refresh đúng và không lặp vô hạn |
| C. Thiếu quyền thao tác | Danh tính hợp lệ, thấy được tài liệu nhưng không được tải | `403` với mã lỗi an toàn; không chuyển sang màn hình đăng nhập |
| D. Không tồn tại | ID không có bản ghi | `404` và body trung tính |
| E. Không được thấy | ID có thật nhưng thuộc tenant khác hoặc nằm ngoài visibility | `404` có bề mặt phản hồi tương đương ca D |
| F. Đủ quyền | Danh tính hợp lệ, tài nguyên nhìn thấy được, thao tác được phép | `2xx` phù hợp và dữ liệu đúng tenant |
| G. Truy cập từ cache | Người dùng A và B truy cập cùng URI có quyền khác nhau | Không tái sử dụng trái phép phản hồi có thông tin nhạy cảm |
| H. Quyền vừa đổi | Quyền vừa được cấp hoặc thu hồi | Trạng thái phản ánh chính sách mới theo thời hạn hiệu lực đã định |

Trong ca D và E, kiểm tra sự tương đương ở **mã trạng thái, cấu trúc JSON, header công khai, liên kết và hành vi UI**. Nếu rủi ro dò tìm cao, cần xem cả sai khác thời gian phản hồi và cơ chế chống dò quét. Log nội bộ vẫn được phép phân biệt nguyên nhân để xử lý sự cố.

## 10. Những nhầm lẫn dễ tạo lỗi thiết kế

- **Dùng `401` cho mọi lỗi thiếu quyền:** làm client cố đăng nhập lại dù token hoàn toàn hợp lệ. Hãy dành `401` cho yêu cầu cần xác thực hợp lệ.
- **Dùng `403` cho ID tài nguyên riêng tư của người khác:** có thể xác nhận sự tồn tại của đối tượng. Đánh giá chính sách visibility và cân nhắc `404`.
- **Dùng `404` cho mọi lỗi phân quyền:** khiến người dùng không biết có thể xin quyền thao tác trên đối tượng mà họ được phép nhìn thấy. Khi được phép tiết lộ, `403` cho trải nghiệm rõ ràng hơn.
- **Cho body lỗi kể chuyện nội bộ:** ví dụ “Dự án p_204 tồn tại nhưng bạn thuộc tenant B” làm mất tác dụng che giấu của `404`.
- **Quên `WWW-Authenticate` khi trả `401`:** client và công cụ tích hợp thiếu challenge để hiểu cơ chế xác thực.
- **Cho cache lưu `404` phụ thuộc người dùng:** có thể gây lỗi sau thay đổi quyền hoặc chia sẻ sai kết quả qua các principal.
- **Đánh đồng lỗi HTTP với lỗi giao diện:** `401` không tự động buộc mọi ứng dụng mở trang login; `404` cũng không nhất thiết có nghĩa dữ liệu đã bị xóa. UI diễn giải theo hợp đồng API và mức thông tin được phép công bố.

## 11. Nguyên tắc áp dụng vào thiết kế API

Một hợp đồng API tốt cần nói rõ, theo từng endpoint hoặc nhóm tài nguyên: điều kiện xác thực; khi nào trả `401` và challenge đi kèm; điều kiện cấp quyền dẫn đến `403`; và quy tắc **ẩn sự tồn tại** dẫn đến `404`. Các mã lỗi máy đọc được, hướng xử lý của client và chính sách cache cần nhất quán trên các phiên bản API.

Khi thiết kế một luồng truy cập, đặt ba câu hỏi theo thứ tự: **(1) đã xác thực hợp lệ chưa, (2) có được biết tài nguyên tồn tại không, (3) có được thực hiện thao tác không?**. Cách tách này giúp client đưa người dùng đến đúng hành động, backend giới hạn tiết lộ dữ liệu, đồng thời giữ hợp đồng HTTP rõ ràng cho các hệ thống tích hợp.

### Tài liệu chuẩn để đối chiếu

- **RFC 9110 – HTTP Semantics**, các mục 15.5.2 (401), 15.5.4 (403), 15.5.5 (404) và 11.6 (HTTP Authentication): https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6750 – OAuth 2.0 Bearer Token Usage**, mục 3 (`WWW-Authenticate` và các lỗi `invalid_token`, `insufficient_scope`): https://www.rfc-editor.org/rfc/rfc6750
- **RFC 9111 – HTTP Caching** (quy tắc cache và shared cache): https://www.rfc-editor.org/rfc/rfc9111
