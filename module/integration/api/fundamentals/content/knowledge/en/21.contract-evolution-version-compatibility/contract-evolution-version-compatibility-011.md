# Công bố ngừng hỗ trợ, lịch chuyển đổi và kênh theo dõi sử dụng

## 1. Khi API chuẩn bị ngừng hỗ trợ: bài toán không chỉ là tắt một URL

Nền tảng đặt hàng B duy trì hai hợp đồng:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
GET /v2/orders/ord-501 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Accept: application/json
~~~

Nhóm phát triển muốn ngừng hỗ trợ `/v1` để giảm chi phí duy trì, loại bỏ cấu trúc lỗi cũ và cải thiện khả năng phân quyền. Họ thông báo rằng `/v1` sẽ tắt vào một ngày đã định. Tuy nhiên, những bên tiêu thụ khác nhau có thể gặp hậu quả rất khác:

- Ứng dụng web của công ty có thể triển khai `/v2` trong một ngày.
- Ứng dụng di động phiên bản cũ vẫn còn trên thiết bị và không thể ép toàn bộ người dùng cập nhật.
- Đối tác B2B phải kiểm thử và triển khai theo lịch bảo trì được phê duyệt.
- Job ETL chỉ chạy vào cuối tháng nên không xuất hiện trong log gần đây.
- Một webhook receiver chỉ nhận sự kiện vào mùa cao điểm và vẫn phụ thuộc payload v1.
- Một SDK sinh mã có thể dùng model và parser cũ ngay cả khi nhóm vận hành khẳng định đã đổi URL.

Nếu chỉ **tắt endpoint vào ngày đã công bố**, đội API có thể gây lỗi hàng loạt, mất dữ liệu đồng bộ, tạo retry storm hoặc bỏ lỡ thông báo nghiệp vụ. Ngược lại, nếu không bao giờ ngừng bản cũ, hợp đồng ngày càng phân mảnh, khó vá bảo mật và tăng chi phí bảo trì.

Vì vậy, **ngừng hỗ trợ là một quá trình điều phối vòng đời hợp đồng**, gồm thông báo, lịch chuyển đổi, xác minh phụ thuộc, quan sát mức sử dụng, hỗ trợ migration và quyết định ngừng thực tế có điều kiện.

Bài này thuộc chương **“Tiến hóa hợp đồng, phiên bản và khả năng tương thích”** của module **INTEGRATION_API_FUNDAMENTALS**. Module xem API như **hợp đồng giao tiếp giữa các hệ thống** từ request–response, HTTP, dữ liệu, lỗi đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Do đó, công bố ngừng hỗ trợ phải là một phần **có thể vận hành và kiểm chứng của hợp đồng**, không phải chỉ một email hoặc ghi chú cuối tài liệu.

### Sau bài học, bạn có thể

1. Phân biệt **deprecated**, **end of support**, **sunset** và **removal**.
2. Xác định phạm vi của việc ngừng hỗ trợ: phiên bản, operation, field, media type, SDK, webhook và chính sách vận hành.
3. Thiết kế **timeline có mốc rõ, owner, tiêu chí hoàn tất và đường lui**.
4. Sử dụng **Deprecation** và **Sunset** HTTP headers đúng vai trò, đồng thời thông báo qua nhiều kênh.
5. Tạo migration guide và hướng dẫn kiểm chứng bằng ví dụ request–response.
6. Xây inventory và telemetry theo **client, tenant, consumer type và operation**, bảo vệ quyền riêng tư.
7. Xử lý những consumer chạy hiếm, offline hoặc chưa thể nâng cấp.
8. Ra quyết định ngừng bản cũ dựa trên **bằng chứng sử dụng và kết quả nghiệp vụ**, không chỉ lịch đã định.

## 2. Bốn khái niệm phải tách biệt

| Khái niệm | Ý nghĩa thực tế | Không nên hiểu nhầm |
| --- | --- | --- |
| **Deprecation** | Nhà cung cấp công bố một giao diện/cách dùng không còn được khuyến nghị, hướng dẫn chuyển sang phương án mới | Chưa có nghĩa endpoint đã ngừng hoạt động |
| **End of support (EOS)** | Theo chính sách/hợp đồng, nhà cung cấp ngừng một hoặc nhiều hình thức hỗ trợ như sửa lỗi, cải tiến, tư vấn, hỗ trợ SDK | Không tự động đồng nghĩa HTTP request sẽ bị từ chối |
| **Sunset** | Công bố mốc thời gian dự kiến tài nguyên/khả năng trở nên không còn sẵn dùng theo policy | Không phải mọi tài nguyên cứ tới ngày này là tự trả 410 |
| **Removal/retirement** | Thực tế loại bỏ hoặc vô hiệu hóa giao diện/hành vi cũ sau quá trình chuyển đổi | Không thể chỉ suy ra đã hoàn tất migration vì đã deploy code mới |

**Deprecation là tín hiệu định hướng; sunset là tín hiệu thời gian; removal là hành động vận hành; end of support là cam kết hỗ trợ theo chính sách.** Bốn khái niệm liên quan nhưng không hoàn toàn đồng nghĩa.

### 2.1. Một giao diện có thể deprecated nhưng vẫn hoạt động

Ví dụ API v1 đã có v2 thay thế, vẫn được hỗ trợ xử lý lỗi nghiêm trọng trong giai đoạn chuyển đổi nhưng không nhận tính năng mới. Nhà cung cấp có thể tiếp tục cho client cũ gọi v1 theo hợp đồng cho đến sunset.

### 2.2. End of support không nhất thiết là shutdown

Một SDK 1.x có thể hết vòng đời hỗ trợ chính thức nhưng server vẫn xử lý HTTP request do SDK đó gửi. Điều ngược lại cũng có thể xảy ra: server có thể loại bỏ endpoint cũ trong khi một SDK local vẫn được tải xuống, dù các phương thức của SDK không còn hoạt động.

**Không dùng một trạng thái chung `deprecated=true` cho mọi phạm vi mà thiếu mô tả.**

### 2.3. Mốc sunset là kế hoạch, không phải bằng chứng đã tắt

Tại ngày sunset, provider vẫn phải thực hiện thay đổi thực tế, xác nhận trạng thái, cập nhật tài liệu, telemetry và hỗ trợ sau sự kiện. Có thể phải **gia hạn lịch** vì một consumer quan trọng chưa sẵn sàng; điều đó cần quy trình phê duyệt và thông báo lại.

### 2.4. Ngừng hỗ trợ vì bảo mật có ngoại lệ

Nếu interface cũ tạo lỗ hổng phân quyền đang bị khai thác, provider có thể cần hạn chế hoặc vô hiệu hóa sớm hơn lịch thông thường. **Không duy trì một lỗi bảo mật chỉ để đảm bảo tương thích**, nhưng vẫn cần phương án thay thế hợp lệ, phối hợp ứng cứu và ghi nhận tác động.

## 3. Phạm vi ngừng hỗ trợ phải xác định đến đúng cấp

Một thông báo mơ hồ như “API v1 sẽ ngừng hỗ trợ” chưa trả lời được các câu hỏi sau:

- Tất cả `/v1/*` hay chỉ `POST /v1/orders`?
- `GET` và `POST` có cùng lịch sunset không?
- API public, API nội bộ và admin interface có cùng phạm vi không?
- Có ngừng **field** hoặc **enum value** trong khi path vẫn tồn tại?
- Có ngừng **media type**, `application/merge-patch+json`, hoặc query parameter cũ?
- Các webhook v1 có bị ngừng gửi, ngừng retry hoặc chỉ ngừng subscription mới?
- Các SDK v1 có ngừng cập nhật thư viện nhưng server vẫn hỗ trợ wire protocol không?
- Hành vi cũ như phân trang offset, cache TTL hoặc lỗi định dạng cũ có tiếp tục tồn tại?
- Báo cáo, event và dữ liệu lịch sử được tạo theo contract cũ có đọc lại được không?

### 3.1. Ma trận phạm vi minh họa

| Hạng mục | Phạm vi dự kiến | Thay thế |
| --- | --- | --- |
| `GET /v1/orders/{id}` | Ngừng endpoint v1 | `GET /v2/orders/{id}` |
| `POST /v1/orders` | Ngừng endpoint v1 | `POST /v2/orders` với idempotency |
| `GET /v1/orders?offset=...` | Ngừng phân trang offset | `GET /v2/orders?cursor=...` |
| Webhook `order.paid.v1` | Ngừng event type cũ theo subscription | `order.payment-confirmed.v2` |
| Java SDK 1.x | Ngừng phát hành sửa lỗi | Java SDK 2.x |
| File báo cáo cũ | Tiếp tục tra cứu theo retention riêng | Không phải ngừng cùng ngày API |

Đây chỉ là ví dụ. **Một kế hoạch đúng phải tách các phạm vi có nhu cầu migration, rủi ro và thời hạn khác nhau.**

### 3.2. Định danh thay đổi ổn định

Một chương trình sunset nên có **change ID** để gắn cùng thông báo, dashboard, tài liệu, yêu cầu hỗ trợ và báo cáo quyết định:

~~~yaml
changeId: API-SUNSET-2027-001
api: Orders API
scope:
  apiVersion: v1
  operations:
    - GET /v1/orders/{orderId}
    - POST /v1/orders
replacement:
  apiVersion: v2
status: announced
~~~

Đây là **mẫu quản trị minh họa**, không phải schema bắt buộc của OpenAPI hoặc RFC.

## 4. Tương thích là quan hệ với từng bên tiêu thụ

Một API mới có thể đúng chuẩn hơn nhưng vẫn làm hỏng client cũ.

Ví dụ v1 trả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ord-501",
  "status": "CREATED"
}
~~~

Trong v2, việc tạo đơn có thể chuyển sang bất đồng bộ:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v2/operations/op-701

{
  "operationId": "op-701",
  "status": "QUEUED"
}
~~~

Một consumer đã chuyển URI nhưng vẫn giả định **201 là thành công cuối và `orderId` có ngay** vẫn chưa hoàn thành migration. Có thể tạo đơn trùng nếu client POST lại khi chưa nhận kết quả.

### 4.1. Những loại consumer cần xét riêng

| Nhóm | Đặc điểm chu kỳ nâng cấp | Rủi ro nếu sunset quá sớm |
| --- | --- | --- |
| Web frontend | Có thể deploy nhanh, vẫn tồn tại tab/cache cũ | Parser/status/route mới không khớp |
| Mobile | Phiên bản cũ sống lâu, có offline sync | Không gửi được giao dịch tồn đọng |
| SDK generated | Compile/runtime model cũ | Không parse enum/null/error mới |
| B2B server-to-server | Cần phối hợp kỹ thuật, nghiệm thu, release window | Ngừng đặt hàng/đối soát |
| Batch/ETL | Có chu kỳ tháng/quý/năm | Âm thầm thiếu dữ liệu, lỗi cuối kỳ |
| Webhook receiver | Nhận event chủ động, có retry và replay | Mất notification hoặc nhân side effects |
| Gateway/cache/low-code | Cấu hình route, auth, proxy, parser | Lỗi khó thấy ở tầng trung gian |

Một tổ chức có thể sở hữu **nhiều consumer** với lịch và chủ sở hữu khác nhau. Không đánh dấu cả đối tác là “migrated” chỉ vì một service đã chuyển lên v2.

### 4.2. Đánh giá không chỉ dựa vào HTTP 200

Client có thể nhận 200 nhưng đọc sai đơn vị tiền, mất bản ghi khi đổi pagination hoặc bỏ qua trạng thái mới. Cần kiểm tra **business outcomes**: số đơn được tạo đúng, kết quả thanh toán được đối soát, batch không bỏ sót và webhook không xử lý trùng.

## 5. Một vòng đời ngừng hỗ trợ có kiểm soát

Các trạng thái quản trị có thể là:

~~~mermaid
flowchart LR
    A["Đề xuất thay đổi"] --> B["Phân tích consumer và rủi ro"]
    B --> C["Công bố deprecation"]
    C --> D["Mở migration + hỗ trợ"]
    D --> E["Xác minh sử dụng/consumer readiness"]
    E --> F{"Đủ điều kiện sunset?"}
    F -->|"Chưa"| G["Gia hạn / ngoại lệ / xử lý blocker"]
    G --> E
    F -->|"Đủ"| H["Sunset theo kế hoạch"]
    H --> I["Giám sát, rollback/đối soát nếu cần"]
    I --> J["Hoàn tất retirement và archive"]
~~~

Không phải mọi API đều cần đúng tên trạng thái này. Nhưng **thiết kế một cửa quyết định trước khi tắt** giúp tránh nhầm giữa “đã gửi thông báo” và “đã đủ điều kiện ngừng”.

### 5.1. Những vai trò thường cần tham gia

- **API owner:** chịu trách nhiệm hợp đồng và mốc ngừng.
- **Product/business owner:** đánh giá tác động với người dùng và quan hệ đối tác.
- **Security/compliance:** xác nhận chính sách bảo mật và dữ liệu.
- **Developer relations/support:** cung cấp migration guide và trả lời đối tác.
- **SRE/operations:** dashboard, canary, rollback và hỗ trợ sự cố.
- **Consumer owner:** xác nhận lộ trình, test và triển khai.
- **Data/ETL owner:** xác nhận lịch batch và tính đầy đủ dữ liệu.
- **Webhook owner:** xác minh subscription, retry/replay và trạng thái nhận.

Quy mô nhỏ có thể gộp vai trò, nhưng **trách nhiệm quyết định và theo dõi không được biến mất**.

## 6. Lập lịch chuyển đổi: có mốc, deliverable và điều kiện vượt cổng

Giả sử công bố vào **01/01/2027**, dự kiến ngừng v1 **01/01/2028**. Đây là **lịch ví dụ**, không phải cam kết áp dụng cho hệ thống cụ thể.

| Mốc | Sự kiện | Bằng chứng cần có |
| --- | --- | --- |
| 01/01/2027 | Công bố deprecation v1 | Changelog, email, portal, headers, bản đồ migration |
| 01/03/2027 | Sandbox/SDK v2 và contract tests sẵn sàng | Test fixtures, versioned docs, error mapping |
| 01/06/2027 | Các consumer trọng yếu bắt đầu canary v2 | Bảng owner, client IDs, success/error metrics |
| 01/09/2027 | Rà soát các consumer còn v1, hỗ trợ ngoại lệ | Usage dashboard và kế hoạch cho nhóm chưa nâng cấp |
| 01/11/2027 | Đánh giá sẵn sàng trước sunset | Gate criteria + quyết định go/no-go |
| 01/01/2028 | Sunset v1 nếu được phê duyệt | Deployment record, cảnh báo, on-call, đường lui |
| Sau sunset | Theo dõi lỗi và xử lý legacy traffic | Incident/exception report, xác nhận đóng chương trình |

### 6.1. Công bố timeline rõ theo từng nghĩa

Mốc **deprecation date** khác **date ngừng hỗ trợ SDK**, **ngừng nhận request mới**, **ngừng cung cấp API** và **xóa dữ liệu lưu trữ**. Nếu tách thành nhiều ngày, thông báo phải ghi từng ngày riêng.

### 6.2. Dự phòng thời gian chứ không “chờ tới ngày cuối”

Một đối tác có thể cần ký lại hợp đồng, cập nhật firewall và chạy nghiệm thu. Nếu bắt đầu hỗ trợ quá sát sunset, API owner sẽ phải chọn giữa gián đoạn khách hàng và gia hạn gấp. Cần **thời gian thử và xử lý lỗi** trước mốc loại bỏ.

### 6.3. Không có con số deprecation window chung cho mọi API

Một endpoint chỉ dùng nội bộ có thể chuyển nhanh; một API thanh toán công khai có thể cần giai đoạn dài hơn theo nghĩa vụ hợp đồng và vòng đời phần mềm. **Cửa sổ chuyển đổi nên dựa trên rủi ro, lượng consumer, khả năng nâng cấp và cam kết**, không dựa “mọi API phải báo trước đúng 90 ngày”.

### 6.4. Mốc ở múi giờ và định dạng rõ ràng

Thông báo “sunset ngày 01/01” không rõ thời điểm tại các khu vực. Nên công bố **ISO 8601 có timezone** hoặc HTTP-date:

~~~text
Sunset target: 2028-01-01T00:00:00Z
Support end:   2027-12-31T23:59:59Z (minh họa nếu chính sách quy định)
~~~

Tránh dùng ngày giờ local không có offset khi thông báo cho nhiều đối tác ở các múi giờ khác nhau.

## 7. Deprecation HTTP Response Header: báo hiệu đã có khuyến nghị thay thế

RFC 9745 định nghĩa **Deprecation HTTP Response Header Field**. Một response có thể có:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"
Cache-Control: private, no-store

{
  "id": "ord-501",
  "status": "PAID"
}
~~~

Trong ví dụ, `@1798761600` biểu diễn **2027-01-01T00:00:00Z** bằng dạng **Structured Field Date**. Đó là ngày deprecation được công bố, **không phải hạn ngừng phục vụ**.

### 7.1. Ý nghĩa và giới hạn

- Header **Deprecation** cho biết tài nguyên/cách sử dụng có trạng thái deprecation và thời điểm áp dụng theo RFC.
- Header **Link** với quan hệ `deprecation` có thể đưa client tới tài liệu hướng dẫn.
- Response **vẫn có thể là 200/201** và endpoint tiếp tục hoạt động trong giai đoạn chuyển đổi.
- Header không tự tạo yêu cầu buộc client phải nâng cấp.
- Không phải mọi SDK tự động đọc hoặc hiển thị header.

### 7.2. Đúng scope quan trọng hơn thêm header khắp nơi

Nếu chỉ một operation bị deprecated, không nên đánh dấu toàn bộ mọi response của API như thể tất cả đều sắp ngừng. Cần chọn resource/route và phần tài liệu mô tả chính xác **phạm vi deprecation**.

### 7.3. Không nhầm giá trị thời gian với String hoặc Unix milliseconds

~~~text
# Ví dụ đúng dạng Structured Field Date
Deprecation: @1798761600

# Không thay thế bằng cú pháp ISO tự do trong field này
Deprecation: 2027-01-01T00:00:00Z
~~~

HTTP `Deprecation` theo RFC 9745 không phải một trường chuỗi ngày do ứng dụng tùy ý định nghĩa. Khi tạo header nên dùng thư viện hoặc hàm chuẩn để tránh nhầm đơn vị giây/milliseconds.

### 7.4. Các client không đọc header vẫn cần được thông báo

Changelog, developer portal, email, SDK warnings và partner dashboard phải đồng bộ cùng thay đổi. Header giúp **máy đọc trên đường request** nhận biết deprecation, **không thay thế kế hoạch truyền thông**.

## 8. Sunset HTTP Header: công bố mốc không còn sẵn dùng

RFC 8594 định nghĩa **Sunset HTTP Header Field**. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"

{
  "id": "ord-501",
  "status": "PAID"
}
~~~

`Sunset` mang **HTTP-date**, không dùng dấu `@` như Structured Field Date của `Deprecation`.

### 8.1. Deprecation date và Sunset date có vai trò khác

~~~text
2027-01-01T00:00:00Z: Deprecation
         |
         | Giai đoạn vẫn hỗ trợ/hướng migration theo hợp đồng
         v
2028-01-01T00:00:00Z: Sunset dự kiến
~~~

Mốc sunset báo **kỳ vọng về việc tài nguyên sẽ không còn sẵn dùng**, chứ không tự động đưa server vào một trạng thái mới chỉ vì header đã được phát.

### 8.2. Sunset không tự quy định HTTP status sau ngày ngừng

Sau thời điểm removal, có API trả **404 Not Found**, có API dùng **410 Gone** khi muốn biểu thị tài nguyên được biết là không còn và tình trạng dự kiến có tính thường trực, hoặc trả response khác phù hợp với policy. **Không có quy tắc RFC 8594 rằng phải trả 410 từ đúng giây sunset**.

### 8.3. Tránh mốc mâu thuẫn

Nếu email ghi ngày 01/01/2028 nhưng `Sunset` header vẫn là 01/07/2027, consumer có thể hiểu sai và lên lịch không đủ. Cần quản lý lịch từ một **nguồn cấu hình/biên bản thay đổi đáng tin** để các kênh nhất quán.

### 8.4. Cache và trung gian có thể làm chậm hiển thị

Consumer có thể nhận response được cache không có header mới, hoặc proxy bỏ qua metadata. Không dùng việc “đã thấy mọi request có Sunset header” làm bằng chứng **mọi consumer đã biết và sẵn sàng**.

## 9. Cảnh báo trong OpenAPI và tài liệu phát triển

OpenAPI hỗ trợ thuộc tính `deprecated: true` cho một số đối tượng như operation/parameter/schema property theo vị trí được specification cho phép.

Ví dụ một operation:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      deprecated: true
      summary: Đọc đơn qua phiên bản cũ
      description: >
        API v1 được công bố deprecation từ 2027-01-01T00:00:00Z.
        Dự kiến sunset 2028-01-01T00:00:00Z nếu đủ điều kiện.
        Xem hướng dẫn chuyển sang GET /v2/orders/{orderId}.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Đơn hàng theo contract v1
        "401":
          description: Chưa xác thực
        "404":
          description: Không tìm thấy/không tiết lộ
~~~

**`deprecated: true` không chứa một lịch sunset chuẩn chung** và không tự đổi hành vi runtime. Khi cần lịch, tài liệu mô tả và vendor extensions có định nghĩa rõ hoặc một portal/changelog là nơi phù hợp; không tự bịa thuộc tính chuẩn OpenAPI.

### 9.1. SDK deprecation warnings

Một SDK có thể gắn annotation cảnh báo compile-time cho phương thức cũ hoặc log **một cảnh báo có kiểm soát** khi gọi endpoint deprecated. Nhưng cần tránh:

- Log spam mỗi request làm đầy hệ thống.
- In access token, URL kèm secret, payload hoặc PII.
- Thay hành vi âm thầm trong SDK cũ mà không có migration path.
- Gây crash chỉ vì một warning vốn mang tính thông tin.

### 9.2. Docs phải có cả đường cũ và mới trong giai đoạn chuyển

Nếu chỉ xóa trang tài liệu v1 vào ngày công bố deprecation, consumer cũ có thể không biết **cách xác định mình đang dùng gì** và chuyển sang đâu. Duy trì **tài liệu v1 có nhãn deprecated** và liên kết sang v2 cho đến khi kết thúc hỗ trợ phù hợp.

### 9.3. Changelog dành cho người và máy

Changelog nên có ID, mốc, phạm vi, link migration, mức độ breaking và liên hệ hỗ trợ. Nếu có feed/API changelog, cần định nghĩa schema, version và retention để consumer có thể đưa cảnh báo vào pipeline.

## 10. Các kênh công bố: không có một kênh nào đủ bao phủ

Một chương trình sunset tốt sử dụng **nhiều kênh phù hợp từng loại consumer**.

| Kênh | Người nhận chính | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Developer portal/changelog** | Developer và người tích hợp mới | Nguồn tra cứu chính thức | Người đã tích hợp có thể không quay lại đọc |
| **HTTP Deprecation/Sunset headers** | SDK, gateway, máy giám sát | Gắn trực tiếp response đang sử dụng | Không tự gửi thông báo đến owner |
| **Email đến technical contact** | Đối tác B2B | Có người chịu trách nhiệm, có phản hồi | Contact có thể cũ, email thất lạc |
| **Partner dashboard** | Owner và admin tenant | Theo dõi mức dùng và trạng thái migration | Cần đăng nhập, không phải ai cũng xem |
| **SDK/package notices** | Nhóm phát triển client | Cảnh báo khi build/nâng cấp | Không tới binary cũ chạy offline |
| **Product/admin UI** | Chủ doanh nghiệp, vận hành | Chạm tới người quyết định | Không thay hướng dẫn kỹ thuật |
| **Release notes/status feed** | Đội SRE/on-call | Có thể tích hợp quy trình giám sát | Không đảm bảo owner chú ý |
| **Support/account manager** | Đối tác quan trọng | Điều phối migration phức tạp | Chi phí vận hành cao |
| **Webhook/event quản trị** | Hệ thống subscriber có opt-in | Tự động hóa thông báo | Cần bảo mật và chống duplicate như webhook khác |

### 10.1. Không chỉ thông báo người đã tạo API key

Người tạo API key có thể nghỉ việc hoặc không quản lý batch/job đang dùng key đó. Cần registry **technical contact, business owner, escalation contact** và quy trình cập nhật liên hệ.

### 10.2. Thông báo phải có khả năng thực hiện hành động

Một email nói “v1 sắp ngừng” kém hữu ích hơn:

> “Các client ID `partner-a-batch` và `partner-a-orders` đã gọi `GET /v1/orders` trong khoảng đo. Hãy chuyển sang `GET /v2/orders` trước mốc công bố; tài liệu và sandbox ở link ...”

Không gửi thông tin về **client ID hoặc lưu lượng của tenant khác**; thông báo phải nằm trong phạm vi quyền của người nhận.

### 10.3. Lặp lại thông báo theo mốc

Có thể gửi tại các mốc công bố ban đầu, mở sandbox, trước hạn đánh giá, trước sunset và sau khi policy thay đổi. Không cần spam hàng ngày; nên có lịch, tần suất và cách người nhận xác nhận/cập nhật tiến độ.

## 11. Nội dung tối thiểu của một thông báo deprecation

Một thông báo có thể lập trình/kiểm tra nên chứa:

1. **Change ID** và tên API.
2. **Phạm vi cụ thể**: operations, versions, fields, event types, SDKs.
3. **Tình trạng hiện tại**: deprecated, limited support, sunset scheduled...
4. **Lý do**: bảo mật, hiệu năng, đơn giản hóa, hợp đồng mới.
5. **Thay thế**: URI/method/format/SDK hoặc workflow mới.
6. **Mốc thời gian có timezone** và trạng thái xác nhận/phụ thuộc.
7. **Điều gì sẽ xảy ra sau sunset** theo policy: status, quyền, redirect hay không.
8. **Các thay đổi breaking**: request, response, lỗi, auth, pagination, async, webhook.
9. **Migration guide** và sandbox/fixtures.
10. **Cách kiểm tra consumer đã chuyển**: logs, dashboard, test endpoint.
11. **Kênh hỗ trợ, ngoại lệ, đường escalations** và yêu cầu xác nhận.
12. **Nguồn sự thật của lịch** và ngày cập nhật thông báo.

### 11.1. Mẫu thông báo B2B

~~~text
Change ID: API-SUNSET-2027-001
Tiêu đề: Chuyển Orders API v1 sang v2
Trạng thái: Deprecated, vẫn phục vụ trong giai đoạn chuyển đổi
Bắt đầu deprecation: 2027-01-01T00:00:00Z
Dự kiến sunset: 2028-01-01T00:00:00Z

Phạm vi:
- GET /v1/orders/{orderId}
- POST /v1/orders
- GET /v1/orders?offset=...

Thay thế:
- GET /v2/orders/{orderId}
- POST /v2/orders
- Cursor pagination cho collections

Hành động:
1. Xác định các client/job/webhook đang dùng v1.
2. Chạy fixtures và contract tests của v2.
3. Chuyển ít nhất một môi trường canary.
4. Xác nhận usage v1 giảm và business outcome bình thường.

Tài liệu: https://docs.example.net/migrations/orders-v2
Hỗ trợ: kênh developer support đã công bố trong portal.
~~~

Tất cả dữ liệu/mốc là ví dụ. Trong hệ thống thật, **người nhận phải có quyền xem thông tin về client/tenant của mình**.

## 12. Migration guide: đừng chỉ nói “hãy dùng v2”

Một guide tốt nên trình bày **before/after** cho các tình huống thực tế, không chỉ tên endpoint.

### 12.1. Ví dụ chuyển từ offset sang cursor

Trước:

~~~http
GET /v1/orders?limit=100&offset=100 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Sau:

~~~http
GET /v2/orders?limit=100&cursor=<opaque-cursor-from-previous-page> HTTP/1.1
Authorization: Bearer <access-token>
~~~

Cần giải thích:

- Cursor lấy từ response nào, có dùng được qua filter/sort khác không.
- Có giới hạn thời gian và đảm bảo snapshot không.
- Server có thể trả empty page nhưng vẫn có next cursor không.
- Client nên lưu checkpoint và resume thế nào.
- Cách tránh duplicate/missing items khi dữ liệu thay đổi.
- Khi cursor hết hạn, phải làm lại theo policy hay có cơ chế phục hồi.
- Có giới hạn page size, quota, tốc độ và các mã lỗi mới không.

### 12.2. Ví dụ chuyển thao tác tạo đơn sang async

V1:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{ "orderId": "ord-501", "status": "CREATED" }
~~~

V2:

~~~http
HTTP/1.1 202 Accepted
Location: /v2/operations/op-701
Content-Type: application/json

{ "operationId": "op-701", "status": "QUEUED" }
~~~

Guide phải mô tả **GET operation status**, hành vi khi FAILED, `Idempotency-Key` khi retry và cách đối soát nếu response bị mất. Nếu không, consumer có thể đánh dấu giao dịch hoàn tất quá sớm.

### 12.3. Error contract khác nhau cũng phải map

| V1 | V2 minh họa | Hành động consumer |
| --- | --- | --- |
| `400 {"error":"OUT_OF_STOCK"}` | `409` + Problem Details `code=OUT_OF_STOCK` | Cập nhật parser và branch nghiệp vụ |
| `429` không có metadata | `429` kèm `Retry-After` | Backoff, deadline, tránh retry storm |
| `PUT` không có precondition | `PUT If-Match: <ETag>` | GET ETag, xử lý 412/428 |
| `200` toàn bộ danh sách | `200` phân trang cursor | Duyệt trang/checkpoint |

### 12.4. Có checklist kiểm tra sau migration

Một consumer chưa “migrated” chỉ vì code đã đổi URI. Cần kiểm chứng đúng **request format, status handling, side effects, quyền, dữ liệu và giới hạn vận hành**.

## 13. Theo dõi sử dụng: câu hỏi cần trả lời trước khi tắt

Một dashboard sunset nên giúp trả lời:

- **Ai** còn dùng v1 (trong phạm vi quyền)?
- **Gọi operation nào** và bao lâu một lần?
- **Dùng phiên bản SDK/client nào**, nếu có bằng chứng?
- **Từ khi nào** dùng v1, lần gần nhất?
- Có **traffic theo mùa/tháng/quý** không?
- Bao nhiêu call v1 là **đáng tin có tác dụng nghiệp vụ**, khác các probe/health checks?
- Các consumer đã chạy thử v2 chưa?
- Tỷ lệ **4xx, 5xx, timeout, retry, latency và quota** ở v1/v2 ra sao?
- Có còn **webhook subscriptions** hoặc DLQ/replay dựa trên schema cũ không?
- Kết quả nghiệp vụ có đúng sau migration không?
- Có consumer nào **chưa có owner** hoặc chưa thể liên lạc không?

**Đếm request tổng chỉ là bước đầu.** Có thể 99,9% request đã là v2 nhưng 0,1% còn lại thuộc job thanh toán cuối tháng cực kỳ quan trọng.

### 13.1. Phân tách HTTP attempts và business operations

Retry của một client có thể tạo nhiều HTTP requests cho một ý định. Nếu chỉ nhìn request count, team có thể tưởng có nhiều khách dùng v1. Ngược lại, một request export duy nhất có thể rất quan trọng. Cần xét **attempt, client, endpoint, business action và tầm quan trọng** tùy khả năng quan sát.

### 13.2. Không suy từ version URI rằng client đã hiểu toàn bộ v2

Một client có thể gọi `/v2` nhưng vẫn đọc response như v1, bỏ qua operationId hoặc không xử lý 429. Dashboard nên kết hợp **integration tests và outcome monitoring**, không coi “0 request v1” là bằng chứng duy nhất.

## 14. Thu thập telemetry ở gateway/API: tối thiểu nhưng đúng mục đích

Một record quan sát đã loại thông tin nhạy cảm có thể gồm:

~~~json
{
  "timestamp": "2027-06-01T10:30:00Z",
  "apiProduct": "Orders API",
  "routeTemplate": "/v1/orders/{orderId}",
  "method": "GET",
  "apiVersion": "v1",
  "clientId": "partner-a-orders",
  "tenantRef": "tenant-a",
  "sdkVersion": "java-sdk-1.8",
  "httpStatus": 200,
  "durationMs": 182,
  "requestId": "req-901"
}
~~~

Đây là schema nội bộ minh họa. Một `sdkVersion` thường đến từ header tự khai, có thể thiếu hoặc sai; **không nên coi là chứng cứ tuyệt đối**. `routeTemplate` tốt hơn URL đầy đủ vì tránh log ID cá nhân, query chứa secret và cardinality quá cao.

### 14.1. Nguồn dữ liệu bổ sung

| Nguồn | Quan sát tốt | Điểm mù |
| --- | --- | --- |
| API gateway logs | Traffic/route/status/identity đã xác thực | Không biết logic client dùng kết quả thế nào |
| Authorization service | Credential/client/tenant/scopes | Một key có thể dùng chung nhiều chương trình |
| SDK telemetry tự nguyện/hợp lệ | Phiên bản client/feature sử dụng | Không phủ các app offline/không bật telemetry |
| Developer portal | Owner, contact, trạng thái migration | Tự khai có thể chưa cập nhật |
| Webhook subscription store | Event types, callback, last delivery | Không biết mọi downstream xử lý ra sao |
| Batch scheduler/catalog | Lịch và owner job | Script chạy ngoài hệ thống có thể chưa khai báo |
| Business metrics | Số đơn, đối soát, báo cáo hoàn tất | Cần liên hệ operation với version/client phù hợp |

### 14.2. Không lưu access token để gắn consumer

Có thể xác định client/tenant từ **claim đã được xác minh** hoặc API key ID đã băm/ánh xạ, nhưng **không log raw Authorization, Cookie, API key, PII hoặc payload** chỉ để theo dõi sunset.

### 14.3. Sampling và cardinality

Một hệ thống log sampled có thể bỏ sót client hiếm. Nếu cần đếm chính xác consumer activity cho mốc loại bỏ, cân nhắc **aggregate counters theo route/version/client với chính sách giữ dữ liệu thích hợp** thay vì dựa hoàn toàn trên trace sampling.

Đừng đặt toàn bộ user ID, email, order ID, raw URL làm metric labels. Chúng có thể tăng cardinality, chi phí và rủi ro quyền riêng tư.

## 15. Attribution: xác định đúng ứng dụng, đối tác và chủ sở hữu

Một API key không luôn tương ứng một ứng dụng. Có đối tác dùng cùng credential cho cả service thời gian thực lẫn job cuối tháng.

### 15.1. Mức nhận diện nên có

~~~text
Organization / Tenant
    -> Application / Integration
        -> Credential / Client ID
            -> Runtime deployment / SDK version (nếu quan sát được)
                -> Operation usage / outcome
~~~

Nên có **application registry** và chủ sở hữu theo luồng tích hợp, không chỉ theo key. Nếu hai công việc dùng chung key, phải phân tách qua app-specific credentials/cấu hình hợp lệ nếu cần, nhưng không phá quyền truy cập hoặc ép thay credential không có kế hoạch.

### 15.2. Đừng lấy IP làm định danh ứng dụng

Nhiều client có thể chung NAT/VPN, IP đổi khi deploy cloud hoặc qua proxy. IP có thể hữu ích cho bảo vệ lưu lượng nhưng không đủ để xác định **owner của consumer**.

### 15.3. Client ID tồn tại không nghĩa còn hoạt động

Một key được cấp và vẫn còn hiệu lực có thể đã ngừng dùng. Ngược lại, một script tự động có thể gọi bằng key của ứng dụng khác. Cần **đối chiếu inventory + usage + xác nhận owner**, tránh suy đoán chỉ từ metadata đăng ký.

## 16. Consumer chạy hiếm, offline, batch cuối tháng và webhook lịch sử

Consumer ít traffic là điểm mù lớn của quyết định sunset.

### 16.1. Batch chạy cuối tháng

Một job ETL có thể chạy ngày cuối tháng, đọc toàn bộ đơn hàng. Nếu chỉ xem bảy ngày log đầu tháng, sẽ thấy **0 request** và có thể kết luận sai.

Phải thiết kế cửa sổ quan sát **ít nhất bao phủ chu kỳ nghiệp vụ liên quan**, hoặc xác nhận lịch chạy từ owner khi không thể quan sát đủ lâu.

### 16.2. Mobile offline

Một app cũ có thể không gửi request suốt nhiều tuần, rồi khi có mạng lại đồng bộ. Không thể lấy “30 ngày không thấy app v1” để chứng minh không còn thiết bị dùng v1. Cần kết hợp **phân bố phiên bản đang hoạt động, chính sách minimum version, vòng đời thiết bị và đường nâng cấp**.

### 16.3. Webhook chưa phát sinh loại sự kiện hiếm

Một receiver đăng ký `refund.completed.v1` có thể đã không nhận event trong 60 ngày chỉ vì **không có hoàn tiền**. Subscription vẫn có ý nghĩa và receiver có thể hỏng khi schema bị ngừng. Phải xem cả **subscription registry, hợp đồng và lịch replay**, không chỉ delivery events.

### 16.4. Tài liệu và dữ liệu lịch sử

Một event cũ có thể nằm trong DLQ chờ manual replay, hoặc một export v1 được lưu theo retention. Loại bỏ parser hay schema v1 quá sớm có thể khiến **replay dữ liệu lịch sử thất bại** dù traffic live đã giảm.

### 16.5. “Không thấy dùng” là một giả thuyết cần kiểm chứng

Một consumer chưa xuất hiện trong log có thể do:
- Chưa đến kỳ chạy.
- Log hết retention, sampling hoặc route không được gắn nhãn đúng.
- Consumer ở môi trường/vùng khác.
- Một số request được phục vụ qua cache trước gateway.
- Credential đang hoạt động nhưng chưa gửi traffic theo mùa.
- Request đi qua proxy có định danh chung.

Nên đánh dấu `UNKNOWN_USAGE` hoặc `UNCONFIRMED_OWNER` thay vì tự ghi `RETIRED`.

## 17. Dashboard theo dõi migration: từ traffic đến quyết định

Một dashboard chỉ có biểu đồ `v1 requests per day` là chưa đủ. Nó nên giúp owner hiểu **consumer nào còn phụ thuộc**, độ quan trọng, xu hướng chuyển đổi và ai phải hành động.

### 17.1. Các chỉ số chính

| Chỉ số | Câu hỏi cần trả lời | Rủi ro diễn giải |
| --- | --- | --- |
| **Active v1 client IDs** | Còn bao nhiêu định danh gọi v1 trong cửa sổ đo? | Một ID có thể dùng nhiều chương trình |
| **Requests by version/operation** | Các endpoint nào còn được dùng? | Retry/probes làm số liệu tăng |
| **Last seen v1** | Client cuối cùng gọi v1 khi nào? | Batch theo kỳ chưa đến lượt chạy |
| **Critical consumers remaining** | Còn ứng dụng quan trọng nào chưa chuyển? | “Chỉ một consumer” vẫn có thể là thanh toán |
| **Migration confirmation status** | Owner đã kiểm thử/xác nhận hay chưa? | Self-report chưa chắc phản ánh production |
| **v2 business success rate** | Chuyển sang v2 có hoàn tất giao dịch đúng không? | 2xx không bảo đảm side effect đúng |
| **v1/v2 4xx, 5xx, latency** | Cutover có tăng lỗi hoặc độ trễ? | Phải tách request mix và tải |
| **Deprecated SDK/version usage** | Phiên bản thư viện cũ còn hoạt động? | User-Agent có thể tự khai, không đáng tin tuyệt đối |
| **Webhook subscriptions/delivery** | Event contract cũ còn người nhận? | Ít event không đồng nghĩa không còn subscription |
| **Exceptions and blockers** | Những đối tác nào có gia hạn, vì sao? | Ngoại lệ không có ngày hết có thể tồn tại mãi |

### 17.2. Trạng thái migration nên mô hình hóa rõ

~~~text
NOT_CONTACTED
  -> CONTACTED
  -> ACKNOWLEDGED
  -> IN_TEST
  -> CANARY
  -> MIGRATED_VERIFIED

Nhánh khác:
  -> BLOCKED
  -> EXCEPTION_APPROVED
  -> INACTIVE_CONFIRMED
~~~

- `ACKNOWLEDGED`: người nhận đã xác nhận biết về kế hoạch, **không nghĩa đã nâng cấp**.
- `CANARY`: một phần traffic đã đi v2, **không nghĩa toàn bộ batch/webhook đã chuyển**.
- `MIGRATED_VERIFIED`: test và telemetry xác nhận theo tiêu chí đã đặt.
- `INACTIVE_CONFIRMED`: owner xác nhận không còn use case và có bằng chứng phù hợp.
- `EXCEPTION_APPROVED`: ngoại lệ có owner, phạm vi và ngày hết hạn.

### 17.3. Phân nhóm theo mức quan trọng

Một quyết định sunset có thể ưu tiên:

~~~text
Critical:
  Thanh toán, tạo đơn, vận chuyển, hoàn tiền, đối soát

High:
  Đồng bộ dữ liệu vận hành, webhook cập nhật trạng thái

Medium:
  Dashboard, báo cáo định kỳ có thể chạy lại

Low:
  Công cụ thử nghiệm, sandbox hoặc demo
~~~

Đây chỉ là ví dụ. **Mức độ quan trọng phải được chủ sở hữu nghiệp vụ xác nhận**, không suy ra bằng số lượng request.

## 18. Bằng chứng consumer đã chuyển đổi: không chỉ “đã deploy”

Một nhóm có thể đã nâng SDK và deploy production nhưng vẫn còn:

- Cron job chạy bằng binary cũ.
- Chức năng hiếm vẫn gọi endpoint v1.
- Webhook subscription v1 chưa được chuyển.
- Retry job hoặc queue chứa request v1 từ trước.
- Mobile app cũ được mở sau nhiều tuần offline.
- Logic error handling vẫn theo `400 {"error": "..."}` dù API v2 trả Problem Details.

Do đó, xác nhận migration nên gồm **nhiều loại bằng chứng**.

### 18.1. Mức xác nhận gợi ý

| Mức | Bằng chứng | Giới hạn |
| --- | --- | --- |
| **Code ready** | Merge PR, build SDK, tests local | Chưa có production traffic |
| **Integration tested** | Sandbox/contract test v2 đạt | Chưa biết toàn bộ behavior production |
| **Canary active** | Một phần production traffic v2 | Chưa phủ đường hiếm |
| **Production migrated** | Các operation liên quan đã chạy v2 | Có thể thiếu offline/batch |
| **Verified retired** | Owner xác nhận + v1 usage không còn trong cửa sổ đủ và dữ liệu đối soát đạt | Vẫn cần kế hoạch hậu sunset cho người dùng hiếm |

### 18.2. Tiêu chí cuối phải đo đúng tác dụng nghiệp vụ

Với tạo đơn hàng:

~~~text
Migration evidence:
  - Không có request POST /v1/orders từ client production chính
  - POST /v2/orders trả đúng kết quả hoặc operationId
  - Thực hiện idempotency khi mất response
  - Số đơn nguồn và số đơn đích khớp theo đối soát
  - Không tăng duplicate orders/refund incidents
  - Job cuối tháng đã chạy v2 thành công ít nhất một kỳ
~~~

Một vài tiêu chí cần nhiều tuần mới chứng minh được, vì vậy phải tính vào lịch.

### 18.3. Không áp dụng “zero usage” cứng nhắc

Một consumer được chủ sở hữu xác nhận đã ngừng hoạt động và credential đã thu hồi có thể đạt tiêu chí bằng chứng khác. Ngược lại, dù chỉ còn **một request v1 quan trọng**, vẫn chưa nên quyết định tắt nếu không có phương án chặn rủi ro.

## 19. Theo dõi HTTP và nghiệp vụ bằng truy vấn tổng hợp

Một dashboard vận hành có thể dùng dữ liệu gateway đã **ẩn danh hoặc giới hạn quyền**. Ví dụ câu lệnh SQL minh họa:

~~~sql
SELECT
    client_id,
    route_template,
    COUNT(*) AS request_count,
    MAX(observed_at) AS last_seen_at,
    SUM(CASE WHEN http_status >= 400 THEN 1 ELSE 0 END) AS error_count
FROM api_usage_aggregates
WHERE api_version = 'v1'
  AND observed_at >= :windowStart
  AND observed_at < :windowEnd
GROUP BY client_id, route_template
ORDER BY last_seen_at DESC;
~~~

Bảng `api_usage_aggregates` và tên cột là ví dụ. **Không truy vấn trực tiếp mọi request raw chứa bí mật** nếu một bảng thống kê đủ cho mục đích sunset.

### 19.1. Query thứ hai: theo dõi consumer biến mất

~~~sql
SELECT
    registry.client_id,
    registry.owner_id,
    MAX(usage.observed_at) AS last_seen_at
FROM registered_consumers AS registry
LEFT JOIN api_usage_aggregates AS usage
  ON usage.client_id = registry.client_id
 AND usage.api_version = 'v1'
GROUP BY registry.client_id, registry.owner_id;
~~~

Kết quả `last_seen_at=NULL` **không chứng minh consumer đã ngừng dùng v1**: có thể do không có traffic trong retention, chưa đến kỳ, không được log hoặc định danh không khớp.

### 19.2. Theo dõi usage trends

Có thể tạo biểu đồ:

~~~text
Tuần        v1 calls    v2 calls    active critical v1 consumers
W1          120,000     10,000      7
W5           78,000     65,000      5
W9           15,000    128,000      2
W13             200    148,000      1
~~~

Đây là dữ liệu minh họa. Dù v1 chỉ còn 200 calls, **1 consumer quan trọng vẫn có thể là blocker**. Tương tự, v2 tăng traffic không tự chứng minh toàn bộ v1 workflow đã được thay thế.

### 19.3. Tránh “động lực số đẹp”

Nếu đặt KPI chỉ là “% traffic v2”, nhóm có thể vô tình tập trung vào endpoint GET tần suất cao, bỏ qua POST tạo đơn ít hơn nhưng rủi ro lớn. Nên dùng **bộ đo cân bằng**: traffic, số consumer, criticality, business outcome, migration evidence và incident rate.

## 20. Quyền riêng tư và bảo mật trong chương trình theo dõi sử dụng

Thu thập usage để ngừng hỗ trợ là mục đích vận hành có giá trị, nhưng không phải lý do để ghi mọi dữ liệu.

### 20.1. Dữ liệu nên hạn chế

- Route template thay vì URL chứa path ID/query nguyên bản.
- Client/application ID đã xác thực, có phân quyền xem.
- Tenant reference theo chính sách, không phơi bày ID nhạy cảm rộng rãi.
- Phiên bản API/SDK nếu quan sát được, ghi rõ mức tin cậy.
- Thời gian, nhóm status, latency, kích thước payload ở mức cần thiết.
- Correlation ID để tra sự cố, tránh lưu raw token.
- Aggregate counters thay cho hồ sơ người dùng chi tiết khi đủ.

### 20.2. Dữ liệu không nên dùng cho dashboard chung

Nguyên tắc **privacy by design** ở đây là thu thập đủ bằng chứng để ra quyết định sunset nhưng không biến chương trình theo dõi thành hệ thống giám sát người dùng ngoài mục đích. Khi có thể, ưu tiên số liệu tổng hợp; các truy vấn tới dữ liệu chi tiết phải có phân quyền, giới hạn retention và dấu vết truy cập theo chính sách.

- Bearer token, Cookie, session ID, API secret.
- Email, số điện thoại, địa chỉ giao hàng, body thanh toán.
- Raw URL chứa query `access_token`, `api_key` hoặc dữ liệu cá nhân.
- Nội dung webhook cá nhân hoặc link signed download.
- Danh sách client/traffic của tenant khác.

### 20.3. Quyền truy cập theo vai trò

- Consumer owner thấy **chỉ thông tin ứng dụng của mình**.
- API owner có thể xem thống kê tổng theo scope công việc.
- Support thấy mức tối thiểu để hỗ trợ, không tự động xem mọi payload.
- Security có quyền truy cập riêng cho điều tra theo policy.

### 20.4. Retention có chủ đích

Giữ raw logs càng lâu càng tăng chi phí và rủi ro. Có thể giữ **aggregate usage theo version/client** lâu hơn raw request logs theo chính sách. Phải cân bằng nhu cầu nhận diện client chạy theo mùa với giới hạn lưu trữ/quyền riêng tư.

### 20.5. Ngăn metric labels có cardinality cao

Đừng đặt raw `orderId`, email hay mỗi URL đầy đủ làm label Prometheus/metrics. Dashboard sunset thường cần nhóm theo **route template, API version, client/application và status class** là đủ.

## 21. Kênh phản hồi hai chiều: consumer phải có cách báo tiến độ và blocker

Công bố một chiều không giải quyết được khó khăn nâng cấp. Cần một luồng phản hồi có trách nhiệm:

~~~mermaid
flowchart TD
    A["Provider công bố lịch"] --> B["Consumer xác nhận nhận thông tin"]
    B --> C["Consumer đánh giá tác động"]
    C --> D{"Đã sẵn sàng?"}
    D -->|"Có"| E["Chạy test, canary, triển khai v2"]
    E --> F["Provider xác minh usage và outcomes"]
    D -->|"Chưa"| G["Ghi blocker, nhu cầu hỗ trợ/ngoại lệ"]
    G --> H["Provider xử lý/ra quyết định"]
    H --> C
    F --> I["Xác nhận migrated verified"]
~~~

### 21.1. Consumer nên có thể khai báo

- App/client ID và người phụ trách.
- Các endpoint/SDK/event types đang dùng.
- Ngày dự kiến hoàn tất migration.
- Những khác biệt breaking đã phát hiện.
- Kết quả test sandbox/contract.
- Vướng mắc: SDK, compliance, dữ liệu, quyền, deadline, tính tương thích.
- Nhu cầu exception nếu không thể đúng hạn.
- Xác nhận production đã chuyển đổi và bản cũ đã ngừng.

### 21.2. Phản hồi không phải lời cam kết hoàn thành

Một đối tác bấm “Đã đọc thông báo” chưa nghĩa đã nâng cấp. Dashboard nên phân biệt **notification acknowledged** với **migration verified**, tương tự cách API phân biệt 202 Accepted và operation SUCCEEDED.

### 21.3. Ticket phải gắn với change ID và consumer ID

Nếu chỉ trao đổi qua email rời rạc, API owner khó xác định còn blocker nào. Nên liên kết support ticket với **change ID, client/tenant, operation ảnh hưởng, mức rủi ro và owner** để có thể ra quyết định.

## 22. Ngoại lệ có thời hạn và gia hạn lịch

Thực tế có thể xuất hiện một consumer trọng yếu chưa nâng cấp được đúng hạn: app di động của hệ thống y tế đang chờ kiểm định, đối tác tài chính ở kỳ khóa sổ, hoặc batch có thay đổi lớn cần kiểm thử thêm.

### 22.1. Một ngoại lệ cần tối thiểu

~~~yaml
changeId: API-SUNSET-2027-001
consumerId: partner-a-monthly-etl
scope:
  - GET /v1/orders
reason: Monthly reconciliation migration not validated
risk: HIGH
owner: partner-a-data-team
approvedBy: api-owner-and-risk-owner
extensionUntil: "2028-02-01T00:00:00Z"
mitigations:
  - strict quota
  - monitoring
  - tenant-scoped access
requiredProof:
  - full-month reconciliation on v2
status: APPROVED_WITH_EXPIRY
~~~

Đây là **dữ liệu quản trị minh họa**. Nếu chính sách không cho ngoại lệ vì bảo mật, phải từ chối/gợi ý đường thay thế thay vì mở endpoint mất an toàn.

### 22.2. Ngoại lệ không tự động mở rộng cho mọi consumer

Một consumer được gia hạn không có nghĩa toàn bộ API v1 phải tiếp tục public tới tất cả. Có thể cần cơ chế controlled access/allowlist cho client cụ thể **nếu bảo mật và vận hành cho phép**. Phân biệt rõ **hỗ trợ giới hạn** với việc kéo dài sunset chung.

### 22.3. Ngoại lệ phải có ngày kết thúc và tiêu chí đóng

Tránh ngoại lệ `untilFurtherNotice` vô thời hạn. Mỗi exception có **owner, expiry, mitigation, metrics, lịch kiểm tra lại và điều kiện kết thúc**. Khi expiry đến mà chưa giải quyết, phải có quyết định mới, không tự kéo dài âm thầm.

### 22.4. Ngoại lệ có chi phí

Giữ v1 làm tăng chi phí maintain, patch security, monitor, đào tạo và nguy cơ lệch dữ liệu. Nên có **chi phí/rủi ro chấp nhận được** và trách nhiệm rõ, không chỉ “thêm hai tháng” mà không đánh giá.

## 23. Go/no-go: cổng quyết định trước sunset

Trước khi ngừng hỗ trợ thực tế, nên có biên bản **go/no-go** dựa trên tiêu chí đo được.

### 23.1. Ví dụ điều kiện GO

- Migration guide và replacement API/SDK đã sẵn sàng, có phiên bản hỗ trợ.
- Các consumer trọng yếu đã **MIGRATED_VERIFIED** hoặc có exception hợp lệ.
- Không còn blocker severity cao chưa có quyết định.
- Cửa sổ quan sát đủ bao phủ những batch/chu kỳ quan trọng.
- v2 đạt yêu cầu lỗi, latency, business outcome và đối soát.
- Webhook subscriptions, event replay/retention và schema lịch sử đã được xử lý.
- Thông báo đã gửi theo các kênh bắt buộc và owner xác nhận phù hợp.
- Có runbook, on-call, alerts và rollback/forward-fix plan.
- Việc ngừng v1 không tạo khoảng trống bảo mật hoặc làm lộ dữ liệu.
- Các bên chịu trách nhiệm đã ký quyết định theo quy trình.

### 23.2. Ví dụ điều kiện NO-GO

- Consumer thanh toán duy nhất còn dùng v1 mà không có đường thay thế.
- Job đối soát tháng chưa có lần chạy v2 thành công.
- Dữ liệu v2 thiếu bản ghi so với nguồn trong canary.
- Lỗi 429/timeout tăng rõ và ảnh hưởng nghiệp vụ.
- Chưa xác minh receiver webhook v2 xử lý duplicate/ordering đúng.
- Không có khả năng rollback hoặc xử lý dữ liệu đã ghi theo semantics mới.
- Chưa có bằng chứng quyền truy cập/secret rotation an toàn.

### 23.3. Decision record

~~~text
Change: API-SUNSET-2027-001
Decision time: 2027-11-15T10:00:00Z
Decision: NO-GO

Evidence:
  - 98.9% v1 traffic migrated
  - Critical ETL consumer not verified
  - v2 reconciliation discrepancy remains open

Next actions:
  - Resolve ETL schema mapping
  - Run full-month end-to-end comparison
  - Reassess sunset timeline and communicate new date
~~~

Dữ liệu là ví dụ. **Số 98,9% không đủ để ghi GO** khi phần còn lại là luồng quan trọng chưa được xác minh.

## 24. Chuẩn bị cutover: runbook và cách xử lý request cũ

Sunset không nên là một thay đổi cấu hình được bật tùy hứng. Cần runbook theo các bước cụ thể:

1. Chốt danh sách routes/versions bị ảnh hưởng và baseline metrics.
2. Xác nhận client IDs đang dùng và ngoại lệ còn hiệu lực.
3. Xác nhận docs, email, SDK metadata, headers cùng một lịch.
4. Thử trên staging bằng SDK/fixture cũ và mới.
5. Đặt cảnh báo, on-call, hỗ trợ đối tác trong khoảng thực hiện.
6. Kiểm tra backup/khôi phục cấu hình nếu rollback cần thiết.
7. Thực hiện canary hoặc rollout theo scope đã phê duyệt.
8. Theo dõi 4xx, 5xx, retries, latency, business outcomes và incident alerts.
9. Quyết định tiếp tục, tạm dừng hoặc rollback theo ngưỡng đã chốt.
10. Sau sự kiện, cập nhật trạng thái retirement và tài liệu tương ứng.

### 24.1. Có nên redirect v1 sang v2?

**Không tự động dùng HTTP redirect để thay API migration**. Đổi URL không đủ bảo đảm body, auth, status và semantics tương đương. Đặc biệt, một số redirect có thể tác động đến method/body và client support. `307 Temporary Redirect` và `308 Permanent Redirect` có quy tắc bảo toàn method theo HTTP, nhưng **điều đó không biến v1 thành v2 về nghiệp vụ**.

Chỉ dùng redirect khi **hợp đồng mới tương thích thực sự và consumer/intermediaries được thử**.

### 24.2. Khi nào dùng 410 Gone?

Nếu một tài nguyên từng tồn tại và provider biết nó không còn, dự kiến tình trạng lâu dài, `410 Gone` có thể truyền đạt rõ hơn `404 Not Found`. Tuy vậy:

- Không có quy tắc mọi API version bị sunset phải trả 410.
- Có thể dùng 404 theo chính sách bảo mật khi không muốn tiết lộ resource.
- Không được trả 410 cho một endpoint vẫn còn phục vụ một số exception client nếu semantics khác.
- Cần Error contract/Problem Details và migration link **không lộ dữ liệu ngoài quyền**.

Ví dụ minh họa sau removal:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"

{
  "type": "https://api.example.net/problems/api-retired",
  "title": "Phiên bản API đã ngừng phục vụ",
  "status": 410,
  "code": "API_VERSION_RETIRED",
  "detail": "Hãy sử dụng Orders API v2 theo hướng dẫn chuyển đổi."
}
~~~

`code` là extension do API quy định, không phải member bắt buộc của RFC 9457. Dùng `410` phải phù hợp với **scope, cache policy và yêu cầu tiết lộ** của hệ thống.

### 24.3. Không dùng 426 Upgrade Required cho mọi việc đổi API version

`426 Upgrade Required` liên quan việc nâng cấp giao thức truyền thông theo semantics HTTP, không phải mã tổng quát bắt client chuyển từ business API v1 sang v2. Với sunset v1, chọn response theo ngữ nghĩa HTTP và error contract cụ thể.

## 25. Rollback, gia hạn và xử lý dữ liệu đã chuyển đổi

Một nút rollback route không tự phục hồi toàn bộ tích hợp.

### 25.1. Khi cần rollback

- 4xx/5xx tăng vượt guardrail ở consumer quan trọng.
- Nhiều job chưa thể tạo/đối soát.
- Webhook event bị mất hoặc nhân side effects.
- Phát hiện thiếu dữ liệu do pagination/format mới.
- Dịch vụ v2 không đạt SLO cần thiết.
- Auth scopes hoặc tenant isolation hoạt động sai.

Cần phân biệt **rollback routing/feature** với **rollback dữ liệu**. Nếu v2 đã tạo đơn có status mới, code v1 có thể không đọc được data đó.

### 25.2. Mọi rollback phải có cơ chế bảo vệ business state

Ví dụ v2 tạo trạng thái `RETURNING`, nhưng code v1 chỉ hiểu `PAID,SHIPPED,CANCELLED`. Rollback server về binary v1 có thể gây parse lỗi hoặc cho phép chuyển trạng thái sai. Do đó cần đánh giá:

- Backward reader cho state đã được tạo bởi v2.
- Tính an toàn của schema migration.
- Khả năng dual-read hoặc feature flag.
- Dữ liệu đã commit ở downstream không thể hoàn tác tùy ý.
- Idempotency/operation ID khi client retry qua thời điểm đổi routing.

### 25.3. Gia hạn mốc khác với che lỗi

Nếu cần lùi sunset, phải **cập nhật nguồn lịch chính thức, headers, docs, email, portal và dashboard**. Không để header còn báo ngày cũ trong khi support đã nói miệng lịch mới.

### 25.4. Tạm dừng rollout không nên tạo trạng thái “hai phiên bản một sự thật” mơ hồ

Khi chỉ một số tenant đã chuyển, cần biết endpoint/feature nào đang áp dụng với từng client để triage. Điều này không cấp quyền bỏ qua authz hay làm rò dữ liệu giữa tenant.

## 26. Case study: Sunset Orders API v1 với một job cuối tháng bị bỏ sót

Nền tảng B dự kiến sunset `/v1/orders`. Ba nhóm consumer đã chuyển sang `/v2`, nhưng một script ETL cuối tháng của đối tác A vẫn dùng `offset`.

### 26.1. Trước phát hành

B kiểm tra dashboard bảy ngày thấy:

~~~text
v1 GET /orders:
  0 requests

v2 GET /orders:
  150,000 requests
~~~

Nhóm API tưởng “v1 đã hết người dùng”. Nhưng registry vẫn có `partner-a-monthly-etl`, job chỉ chạy ngày cuối cùng mỗi tháng. Nếu tắt hôm nay, đối tác có thể **không nhập đủ số liệu tài chính kỳ sau**.

### 26.2. Tìm bằng chứng bổ sung

B kết hợp:

- Lịch job từ owner A.
- Nhật ký dài đủ bao phủ kỳ tháng trước.
- Danh sách API key/client ID dùng cho ETL.
- Contract test cho cursor pagination v2.
- Báo cáo đối chiếu số bản ghi và tổng tiền v1/v2.
- Cách xử lý dữ liệu bị thay đổi giữa các trang.

Kết quả: ETL đã gọi v1 ở tháng trước và chưa test logic resume cursor sau timeout.

### 26.3. Thông báo có mục tiêu

B liên hệ technical owner của `partner-a-monthly-etl`, gửi:

~~~text
Chủ đề: Action required — Orders API v1 sunset cho monthly ETL

Chúng tôi xác định integration partner-a-monthly-etl còn
phụ thuộc GET /v1/orders?offset=... trong kỳ đối soát tháng.

Thay thế:
  GET /v2/orders?cursor=...

Trước khi chuyển:
- Dùng cursor do server trả, không tự tạo/parse.
- Lưu checkpoint theo contract.
- Kiểm tra đủ bản ghi và tổng tiền.
- Xử lý 429/Retry-After và timeout có giới hạn.

Hãy xác nhận owner, lịch canary và kết quả test.
Xem hướng dẫn: https://docs.example.net/migrations/orders-v2
~~~

Đây là mẫu thông báo, không có địa chỉ email hoặc liên kết bí mật. **Không gửi thông tin sử dụng của consumer khác cho A**.

### 26.4. Kế hoạch migration riêng cho ETL

1. A tạo client v2 trong sandbox với quyền phù hợp.
2. Chạy một kỳ dữ liệu synthetic/đối chiếu có đủ insert/delete.
3. Chuyển canary một tập nhỏ và kiểm tra checkpoints.
4. Chạy **full-month reconciliation** ở v2.
5. Xác nhận dataset hoàn chỉnh; retire script v1 và credential dư thừa.
6. B quan sát thêm một chu kỳ phù hợp trước khi đóng exception.

### 26.5. Quyết định sunset

Nếu ETL vẫn chưa đạt kết quả, có thể **NO-GO** hoặc chấp nhận **exception theo tenant có thời hạn** nếu chính sách và bảo mật cho phép. Không vì phần trăm v2 traffic lớn mà bỏ qua dữ liệu tài chính của một đối tác.

### 26.6. Bài học tình huống

**Theo dõi sử dụng phải có bối cảnh về owner và chu kỳ nghiệp vụ.** Thông báo chỉ hữu ích khi gắn **đúng người, đúng endpoint, hướng nâng cấp cụ thể và tiêu chí xác minh**.

## 27. Các kịch bản đặc biệt cần kế hoạch riêng

### 27.1. Ngừng hỗ trợ webhook schema v1

Khi provider muốn bỏ event v1, phải kiểm tra:

- Subscription nào còn đăng ký event cũ.
- Các event v1 còn nằm trong queue, retry schedule hoặc DLQ không.
- Receiver có chấp nhận event mới, chữ ký mới và trạng thái unknown không.
- Có dùng dual-delivery giai đoạn chuyển đổi không; nếu có, tránh double business effects.
- Manual replay sau sunset sẽ dùng schema v1 hay schema mới.

**Ngừng phát event live không đồng nghĩa có thể xóa decoder cho event lịch sử.**

### 27.2. Ngừng SDK nhưng không ngừng server version

Khi một SDK 1.x hết hỗ trợ, cần phân biệt thông báo tới package consumers với thay đổi endpoint. Không nên ghi `Sunset` cho API resource nếu API server vẫn tiếp tục hoạt động và không có kế hoạch ngừng.

### 27.3. Ngừng một auth flow hoặc TLS version

Có thể không thay path JSON nhưng khiến runtime cũ không kết nối được. Phải cung cấp hướng dẫn cấp credential mới, refresh token, key rotation, certificate/TLS compatibility và các test trong môi trường đại diện.

Với **OAuth 2.0**, kiểm tra riêng `issuer`, `audience`, `scope`, token lifetime và cách refresh/cấp lại credential theo loại client. Một SDK vẫn gọi đúng URI nhưng mang token không còn scope phù hợp sẽ bị từ chối; kết luận migration phải dựa trên request có quyền thật, không chỉ kiểm tra kết nối TLS.

### 27.4. Tenant khác nhau có lịch sunset khác nhau

Có thể phê duyệt ngoại lệ cho đối tác quan trọng theo tenant/client ID. Cần đánh dấu trạng thái rõ, kiểm soát policy từ nguồn đáng tin và tránh một consumer lợi dụng cờ exception để bỏ qua giới hạn bảo mật.

### 27.5. Sunset gắn với luật hoặc security incident

Nếu deadline do nghĩa vụ pháp lý hoặc lỗ hổng nghiêm trọng, chương trình có thể cần thời hạn ngắn. **Công bố rõ lý do, phạm vi, hỗ trợ thay thế và hạn chế rủi ro**, nhưng không hứa các ngoại lệ trái yêu cầu tuân thủ.

## 28. Ma trận kiểm thử trước, trong và sau sunset

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| V1 còn hoạt động trong giai đoạn deprecation | Response đúng contract, có thông báo phù hợp |
| `Deprecation` header | Đúng Structured Field Date và phạm vi |
| `Sunset` header | Đúng HTTP-date, nhất quán portal/email |
| Link tài liệu migration | URL hoạt động, tài liệu cập nhật |
| OpenAPI `deprecated: true` | Xuất hiện ở đúng operation |
| SDK cũ gọi v1 | Vẫn hoạt động trong thời hạn hoặc nhận behavior đã công bố |
| SDK mới gọi v2 | Correct status, schema và business outcome |
| Client cũ gặp 202 của v2 | Có test đảm bảo biết operation status hoặc được giữ behavior cũ |
| Script dùng offset | Guide/test chuyển sang cursor và checkpoint |
| Client nhận 429/503 | Backoff, deadline, idempotency |
| V1 traffic chỉ còn probe | Dashboard phân biệt probe và business operation |
| Client dùng credential chung | Có cách nhận diện đúng app/owner |
| Batch cuối tháng | Window đo/contract test bao phủ ít nhất kỳ cần thiết |
| Mobile offline lâu | Có chiến lược minimum version/upgrade và đồng bộ |
| Webhook event hiếm | Subscription inventory và replay policy được kiểm tra |
| Event cũ còn trong DLQ | Decoder/replay vẫn hoạt động theo chính sách |
| Dashboard usage bị sampling | Không kết luận 0 usage sai |
| Client không có owner | Vẫn là blocker/unknown thay vì mặc định inactive |
| Tenant xem portal | Chỉ thấy thông tin tenant/client được phép |
| Logs có query chứa secret | Redaction hoặc không ghi raw |
| Consumer xác nhận đọc email | Không tự chuyển trạng thái thành migrated |
| Consumer đã canary | Có kiểm tra workflow hiếm chưa chuyển |
| V2 gây thiếu dữ liệu ETL | NO-GO/rollback theo business outcomes |
| Có ngoại lệ hết hạn | Bị rà soát/phê duyệt lại hoặc chấm dứt rõ |
| Sunset canary theo client | Thấy được errors/retries và dừng nếu vượt guardrail |
| Sau removal, v1 trả 410 theo contract | Có Problem Details/link, không lộ dữ liệu trái quyền |
| Proxy tự redirect v1 sang v2 | Không đổi method/body/semantics ngoài contract |
| Lùi sunset date | Header, docs, thông báo và dashboard cùng cập nhật |
| Rollback sau khi tạo dữ liệu v2 | Code có thể đọc state mới hoặc có kế hoạch khôi phục |
| Client dùng v2 nhưng sai error semantics | Test business retry/failed jobs phát hiện |
| Sau sunset vẫn có v1 requests | Có cảnh báo, owner/triage và hỗ trợ hợp đồng |
| Retire SDK riêng không retire API | Header/tài liệu không gây hiểu nhầm phạm vi |

**Kiểm thử phải có dữ liệu tổng hợp và tình huống bất thường**, không chỉ gọi một GET thành công. Trọng tâm là **không làm mất dữ liệu và không tạo tác dụng phụ sai khi chuyển đổi**.

## 29. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Deprecated nghĩa endpoint đã ngừng hoạt động.” | Deprecation là tín hiệu không còn khuyến nghị, chưa phải removal |
| “Sunset và end-of-support luôn cùng ngày.” | Có thể khác và phải được công bố rõ |
| “Đặt header Sunset là server tự tắt đúng giờ.” | Header chỉ truyền thông tin thời điểm, triển khai phải chủ động |
| “Sunset xong mọi API phải trả 410.” | Status sau ngừng tùy semantics/policy; 410 không bắt buộc |
| “Deprecation header có thể ghi ISO timestamp bất kỳ.” | RFC 9745 dùng Structured Field Date |
| “Sunset header cũng dùng số Unix với @.” | RFC 8594 dùng HTTP-date |
| “Email một lần là đã thông báo đầy đủ.” | Cần nhiều kênh và xác nhận owner |
| “Chủ API key chính là người sở hữu mọi ứng dụng dùng key.” | Có thể có nhiều consumer và owner khác nhau |
| “Không có request tuần này là hết phụ thuộc.” | Batch, offline, cache và webhook hiếm là điểm mù |
| “99% request chuyển sang v2 là có thể tắt.” | 1% còn lại có thể là nghiệp vụ quan trọng |
| “Đã deploy v2 là đã migration thành công.” | Phải kiểm chứng dữ liệu, lỗi, side effect và workflow hiếm |
| “B2B owner đã đọc email nghĩa đã nâng cấp.” | Acknowledgement khác migration verified |
| “Chỉ cần OpenAPI diff là đủ.” | Behavior, latency, auth, retry và dữ liệu cần test |
| “V2 trả 200 nghĩa giao dịch hoàn tất.” | Kết quả nghiệp vụ và HTTP success có thể khác |
| “Một exception được duyệt thì mở v1 cho mọi tenant.” | Phải giới hạn theo scope/owner/expiry và bảo mật |
| “Exception có thể không đặt ngày hết.” | Cần expiry và điều kiện đóng |
| “Header Deprecation thay thế migration guide.” | Header chỉ là một kênh; cần tài liệu và test |
| “Sau sunset có thể xóa parser webhook v1 ngay.” | DLQ/replay và dữ liệu lịch sử còn cần decoder |
| “Chỉ cần rollback binary server là hoàn tác được.” | State đã ghi theo v2 có thể không được v1 đọc đúng |
| “Dùng redirect là đủ để biến v1 thành v2.” | Method/body/auth/semantics khác không được giải quyết bằng đổi URL |
| “426 là mã chuẩn cho mọi nâng cấp API version.” | 426 dành cho yêu cầu nâng cấp giao thức HTTP |
| “Log nhiều dữ liệu khách hàng giúp đo migration tốt hơn.” | Data minimization và quyền riêng tư vẫn bắt buộc |
| “Giữ interface mất an toàn là nghĩa vụ tương thích.” | Security fix có thể cần cắt hành vi nguy hiểm sớm |
| “Nếu lịch thay đổi, chỉ cần nhắn cho một đối tác.” | Phải đồng bộ tất cả kênh chính thức và owner liên quan |

## 30. Câu hỏi tự kiểm tra

**Câu 1.** API v1 đã được đánh dấu deprecation nhưng vẫn trả 200. Có mâu thuẫn không?

**Trả lời:** Không. Deprecation báo giao diện không còn được khuyến nghị; API vẫn có thể hoạt động trong giai đoạn chuyển đổi.

**Câu 2.** `Deprecation: @1798761600` và `Sunset: Sat, 01 Jan 2028 00:00:00 GMT` khác nhau ở đâu?

**Trả lời:** Deprecation là Structured Field Date cho thời điểm deprecation theo RFC 9745; Sunset là HTTP-date cho thời điểm dự kiến ngừng sẵn dùng theo RFC 8594. Hai header không đồng nghĩa.

**Câu 3.** Chỉ còn 0,1% request v1. Đã đủ điều kiện tắt chưa?

**Trả lời:** Chưa chắc. Cần biết consumer nào phát sinh 0,1%, mức độ quan trọng, chu kỳ sử dụng, business outcome và trạng thái migration.

**Câu 4.** ETL cuối tháng không xuất hiện trong log bảy ngày gần đây. Có thể coi inactive không?

**Trả lời:** Không. Phải quan sát đủ chu kỳ hoặc xác nhận lịch và owner; thiếu traffic trong cửa sổ ngắn không chứng minh không còn phụ thuộc.

**Câu 5.** Consumer đã xác nhận nhận email. Dashboard nên ghi `MIGRATED_VERIFIED` không?

**Trả lời:** Không. Chỉ mới `ACKNOWLEDGED`; cần test và evidence production.

**Câu 6.** Provider chuyển POST tạo đơn từ 201 sang 202. Migration guide cần thêm gì?

**Trả lời:** Operation ID/status endpoint, job failure semantics, idempotency, timeout/unknown outcome và cách đối soát, không chỉ đổi URL.

**Câu 7.** Vì sao provider không nên tự redirect mọi POST v1 sang v2?

**Trả lời:** V2 có thể khác payload/auth/semantics; redirect chỉ chuyển đường đi, không đảm bảo xử lý nghiệp vụ tương thích.

**Câu 8.** Có phải sau ngày sunset server phải trả 410?

**Trả lời:** Không. 410 có thể phù hợp khi tài nguyên được biết là không còn, nhưng phải theo ngữ nghĩa HTTP và policy; không có quy định chung buộc mọi API sunset dùng 410.

**Câu 9.** Một webhook type v1 không phát sinh 60 ngày. Có thể xóa decoder v1 không?

**Trả lời:** Không mặc định. Subscription vẫn hoạt động, event hiếm có thể chưa phát, và DLQ/replay còn chứa event lịch sử.

**Câu 10.** Khi phải sửa lỗ hổng phân quyền khẩn cấp, có cần giữ hành vi cũ đến hết lịch sunset không?

**Trả lời:** Không. Bảo mật có thể đòi sửa sớm; cần phương án chuyển đổi an toàn, truyền thông và hỗ trợ trong phạm vi cho phép.

**Câu 11.** Đo usage bằng `User-Agent` có đủ xác định SDK nào đang dùng không?

**Trả lời:** Không. Header có thể thiếu hoặc tự khai; đối chiếu với credential/app registry, contract tests và owner.

**Câu 12.** Tại sao khi rollback v2 về v1 có thể xảy ra lỗi dù v1 từng chạy tốt?

**Trả lời:** V2 có thể đã ghi dữ liệu với trạng thái/schema mới mà code v1 không đọc được hoặc không hiểu; cần backward reader/migration.

## 31. Checklist công bố ngừng hỗ trợ và theo dõi migration

- [ ] Có **change ID**, API owner và phạm vi chính xác của deprecation.
- [ ] Phân biệt **deprecated, end of support, sunset, removal** trong chính sách.
- [ ] Xác định rõ path/method/field/SDK/webhook/media type nào bị ảnh hưởng.
- [ ] Có replacement API/SDK/tài liệu và sandbox đủ để chuyển đổi.
- [ ] Mốc thời gian có **timezone, ngày công bố và điều kiện thay đổi**.
- [ ] Không áp thời gian sunset như một chuẩn chung; thời hạn dựa trên rủi ro và nghĩa vụ hỗ trợ.
- [ ] Có Deprecation header theo RFC 9745 khi phù hợp, đúng Structured Field Date.
- [ ] Có Sunset header theo RFC 8594 khi phù hợp, đúng HTTP-date.
- [ ] Link migration guide/changelog hoạt động, nhất quán với OpenAPI `deprecated`.
- [ ] Có thông báo qua portal, email/contact, dashboard, SDK hoặc kênh phù hợp.
- [ ] Có technical/business owner cho từng consumer quan trọng.
- [ ] Thông báo mô tả rõ before/after request, response, error, auth, pagination và async.
- [ ] Đã kiểm kê **client IDs, owner, SDK versions, batch, mobile và webhook subscriptions**.
- [ ] Usage telemetry không ghi raw tokens, secrets, query PII hoặc payload nhạy cảm.
- [ ] Dashboard phân biệt request attempts, business operations và consumer importance.
- [ ] Quan sát đủ chu kỳ batch/thời vụ; không coi 0 traffic ngắn hạn là hết phụ thuộc.
- [ ] Có trạng thái `ACKNOWLEDGED`, `CANARY`, `MIGRATED_VERIFIED` và blocker riêng.
- [ ] Migration verification bao gồm **business outcomes** và số liệu đối soát.
- [ ] Có contract/integration/E2E tests cho các SDK/consumer cũ và mới.
- [ ] Có canary/feature flags theo client/tenant nếu cần và được phép.
- [ ] Có kênh phản hồi blocker, ticket gắn change ID và lịch hỗ trợ.
- [ ] Ngoại lệ có owner, phạm vi, expiry, mitigation và phê duyệt.
- [ ] Có go/no-go criteria, decision record và thẩm quyền chốt.
- [ ] Cutover runbook ghi rõ guardrails, cảnh báo, on-call và hỗ trợ.
- [ ] Response sau removal được thiết kế theo HTTP semantics, không mặc định 410/426.
- [ ] Không dùng redirect để che khác biệt payload/auth/business behavior.
- [ ] Rollback được kiểm tra với **dữ liệu mới đã commit và event lịch sử**.
- [ ] Nếu đổi lịch, headers, docs, email, portal và dashboard đồng bộ cập nhật.
- [ ] Có kế hoạch xử lý v1 traffic sau sunset và xác nhận đóng chương trình.
- [ ] Không giữ lỗ hổng phân quyền hoặc yêu cầu không an toàn chỉ vì backward compatibility.

## 32. Tổng kết và tài liệu tham khảo

**Công bố ngừng hỗ trợ API là một phần của hợp đồng tích hợp**, không phải một dòng thông báo trong release notes. Một kế hoạch có trách nhiệm phải giải thích **điều gì sắp deprecated, khi nào dự kiến sunset, bên tiêu thụ phải làm gì, nơi họ theo dõi tiến độ, và điều kiện nào cho phép ngừng thật sự**.

Các header **Deprecation** và **Sunset** giúp truyền thông tin tới client tại thời điểm gọi API, nhưng không thay thế email, portal, migration guide, SDK notices, consumer inventory hay kênh hỗ trợ. Dashboard theo dõi không nên chỉ đếm request: cần xác định **ai còn dùng bản cũ, ứng dụng quan trọng nào chưa chuyển, tác vụ batch/webhook hiếm nào bị bỏ sót, và kết quả nghiệp vụ v2 đã được xác minh chưa**.

Chiến lược hiệu quả là **công bố rõ → hỗ trợ thử nghiệm và chuyển đổi → đo sử dụng và kiểm chứng → quyết định go/no-go → sunset có kiểm soát → giám sát và xử lý phần còn lại**. Các ngoại lệ phải có thời hạn, quyết định có bằng chứng, và việc khẩn cấp vá bảo mật được ưu tiên theo mức rủi ro thực tế.

**Nguồn tham khảo định hướng:** RFC 9745 (*The Deprecation HTTP Response Header Field*); RFC 8594 (*The Sunset HTTP Header Field*); RFC 9110 (*HTTP Semantics*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1 (các thuộc tính `deprecated` theo vị trí hợp lệ); RFC 9111 (*HTTP Caching*); các thực hành quản trị API, consumer-driven contract testing, migration và telemetry tối thiểu. Tất cả URI, mốc thời gian, tên trạng thái, ngưỡng, mẫu chính sách và ví dụ trong bài đều là dữ liệu học tập; phải xác minh theo hợp đồng, bảo mật và quy trình vận hành thực tế trước khi áp dụng.

