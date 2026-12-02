# Xác định lỗi có thể thử lại theo method và ý nghĩa nghiệp vụ

Một API tích hợp không thể giả định rằng mọi request sẽ nhận được response. Kết nối có thể đứt, gateway trả `502 Bad Gateway`, server tạm quá tải hoặc client hết thời gian chờ trong lúc server vẫn đang xử lý. Khi đó, câu hỏi quan trọng không chỉ là **“lỗi có tạm thời không?”**, mà còn là **“nếu gửi lại cùng yêu cầu, hệ thống có thể tạo thêm tác dụng phụ không?”**.

Với `GET /v1/products`, gọi lại thường chỉ nhằm đọc lại dữ liệu. Với `POST /v1/payments`, cùng một lần gọi lại có thể thu tiền hai lần nếu backend và đối tác thanh toán không có cơ chế chống trùng. Ngay cả `PUT` và `DELETE`, vốn được HTTP mô tả có ngữ nghĩa lũy đẳng, cũng cần được triển khai đúng để việc retry không làm thay đổi kết quả nghiệp vụ ngoài ý muốn.

Bài thuộc chương **Độ tin cậy và hành vi khi có sự cố** của module **INTEGRATION_API_FUNDAMENTALS**. Trong mục tiêu thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, chính sách retry phải nối kết ngữ nghĩa method, HTTP status, request-response, lỗi, độ tin cậy và khả năng tương thích. Bảo mật và hiệu năng cũng liên quan trực tiếp: retry sai có thể gây trùng giao dịch, quá tải dây chuyền hoặc lộ thông tin qua log.

Sau bài học, người học có thể xác định khi nào có thể retry tự động, khi nào cần kiểm tra trạng thái trước, phân biệt lỗi tạm thời với lỗi vĩnh viễn, thiết kế backoff/jitter và retry budget, áp dụng idempotency key hoặc precondition, và xây dựng kiểm thử cho các tình huống response bị thất lạc.

## 1. Retry là quyết định về tác dụng phụ, không chỉ về mã lỗi

**Retry** là gửi lại request hoặc tiếp tục một thao tác sau khi lần thử trước không đạt được kết quả mong muốn. Một retry đúng phải đáp ứng hai điều kiện khác nhau:

1. **Có lý do để tin việc thử lại có thể thành công**: chẳng hạn sự cố mạng thoáng qua, quá tải tạm thời hoặc trạng thái trung gian sẽ thay đổi.
2. **Có cơ sở để tin việc thử lại không tạo tác dụng phụ không mong muốn**: dựa trên ngữ nghĩa method, hợp đồng nghiệp vụ, idempotency key, request precondition hoặc cơ chế đối soát.

| Lỗi quan sát được | Nguyên nhân có thể | Có nên retry? |
|---|---|---|
| Không kết nối được TCP trước khi gửi request | Mạng hoặc server tạm không sẵn sàng | Có thể, nếu còn deadline và retry policy cho phép |
| Client timeout trong lúc chờ response | Server có thể chưa chạy, đang chạy hoặc **đã commit** | Chỉ an toàn nếu ngữ nghĩa/thiết kế chống trùng cho phép |
| `503 Service Unavailable` | Quá tải hoặc bảo trì tạm thời | Có thể retry có backoff; vẫn phải xét method và tác dụng phụ |
| `429 Too Many Requests` | Vượt rate limit/quota | Thường cần chờ; không đổi khóa của cùng ý định |
| `400/422` do dữ liệu sai | Request vi phạm hợp đồng | Sửa request, không lặp nguyên payload |
| `403 Forbidden` | Caller không có quyền | Không retry nguyên request để “may mắn” được quyền |
| `409 Conflict` | Có thể là xung đột phiên bản hoặc tác vụ đang chạy | Phụ thuộc **mã lỗi nghiệp vụ và trạng thái**, không retry mù |
| `500 Internal Server Error` | Lỗi nội bộ; side effect có thể đã xảy ra | Không mặc định an toàn, nhất là với thao tác ghi |

Một hệ thống tốt không có quy tắc “gặp 5xx thì retry tất cả”. Phải đánh giá **method + ý nghĩa nghiệp vụ + thời điểm thất bại + khả năng xác nhận kết quả + hạn mức retry**.

## 2. Hai câu hỏi đầu tiên: phương thức HTTP và tính lũy đẳng

HTTP định nghĩa **safe method** khi ngữ nghĩa được yêu cầu về cơ bản là chỉ đọc, và **idempotent method** khi nhiều yêu cầu giống nhau có tác dụng dự kiến trên trạng thái server tương đương một lần yêu cầu.

| Method | Safe theo HTTP? | Idempotent theo HTTP? | Hướng retry thông thường |
|---|---|---|---|
| `GET` | Có | Có | Có thể retry lỗi tạm thời khi còn deadline |
| `HEAD` | Có | Có | Tương tự GET, thường chỉ đọc metadata |
| `OPTIONS` | Có | Có | Thường retry được khi có lý do |
| `TRACE` | Có theo ngữ nghĩa HTTP | Có | Ít được mở trong API công khai; cân nhắc bảo mật |
| `PUT` | Không | Có | Có thể retry cùng biểu diễn/đích nếu triển khai giữ đúng ngữ nghĩa |
| `DELETE` | Không | Có | Có thể retry tác dụng xóa; status có thể đổi giữa các lần |
| `POST` | Không | Không mặc định | Chỉ retry tự động khi có cơ chế nghiệp vụ chống trùng |
| `PATCH` | Không | Không mặc định | Phải xem semantics của patch; có thể thiết kế lũy đẳng hoặc không |

**Safe không có nghĩa server không phát sinh bất kỳ tác dụng phụ kỹ thuật nào.** Ví dụ GET vẫn có thể được log hoặc tính metric. Điều quan trọng là client không yêu cầu thay đổi trạng thái nghiệp vụ như tạo giao dịch hoặc trừ tiền khi dùng method safe.

**Idempotent không có nghĩa tất cả response đều giống hệt.** Hai lần `DELETE /v1/items/123` có thể trả `204` ở lần đầu, `404` ở lần sau tùy hợp đồng; tác dụng mong muốn vẫn là tài nguyên không còn tồn tại.

**Method không cứu được một API vi phạm chính ngữ nghĩa của nó.** Nếu endpoint `GET /v1/payments/charge?amount=...` thực sự thu tiền, nó không an toàn chỉ vì method là GET. Cần sửa hợp đồng và thiết kế thao tác, không để SDK dựa vào tên method để retry bừa.

### 2.1. PUT và DELETE có phải luôn “không vấn đề gì”?

Xét `PUT /v1/profiles/me` với cùng body hai lần. Nếu PUT có ngữ nghĩa thay thế trạng thái mục tiêu, lần thứ hai không nên tạo thêm một người dùng hoặc ghi tăng số dư. Tuy nhiên server có thể ghi audit/metric cho mỗi lần xử lý theo quy định nội bộ. Nếu người dùng muốn tránh mất cập nhật đồng thời, vẫn cần `If-Match` hoặc version check; idempotency không giải quyết thay đổi từ caller khác.

Với DELETE, nếu endpoint vừa xóa bản ghi vừa **gửi email hoàn tiền** mỗi lần nhận request, hai request giống nhau có thể tạo hai email hoặc hoàn tiền trùng: đây là dấu hiệu triển khai nghiệp vụ không đáp ứng kỳ vọng lũy đẳng về tác dụng được yêu cầu. Nên dùng trạng thái chuyển tiếp, ràng buộc nghiệp vụ hoặc khóa chống trùng cho tác dụng ngoài.

### 2.2. PATCH có thể lũy đẳng theo cách thiết kế

Hai PATCH sau có thể khác nhau về ngữ nghĩa:

```json
{"status": "disabled"}
```

```json
{"incrementLoginCountBy": 1}
```

Nếu API định nghĩa PATCH theo kiểu “đặt giá trị status thành disabled”, lặp thao tác có thể giữ nguyên trạng thái đích. Nếu API định nghĩa “tăng bộ đếm lên 1”, retry có thể tăng thành 2. Ngoài ra, với `application/json-patch+json`, các operation như `replace` có thể idempotent trong một số điều kiện nhưng `add` tại vị trí mảng hoặc một tập operation có `test`/`remove` không tự bảo đảm điều đó. Không phán đoán chỉ từ chữ PATCH.

## 3. Ranh giới không chắc chắn: timeout không chứng minh rollback

Tình huống đặc biệt nguy hiểm:

```text
Client                 API server                    Database
  | POST /orders          |                             |
  |---------------------->|                             |
  |                       | INSERT order                |
  |                       |---------------------------->|
  |                       |                COMMIT        |
  |                       |<----------------------------|
  |       X mạng đứt      |                             |
  |  không nhận response  |                             |
  |                       |                             |
  |  Retry request ???    |                             |
```

Từ phía client, kết quả là **timeout**. Nhưng server có thể đã tạo đơn thành công và commit. Nếu client gửi lại POST bằng một ý định mới, backend có thể tạo hai đơn.

Phải phân biệt các trường hợp:

| Thời điểm lỗi | Điều client biết | Hành động hợp lý |
|---|---|---|
| Thất bại trước khi gửi bất kỳ byte request nào, được xác nhận chắc chắn | Server chưa nhận request đó | Có thể retry theo hạn mức và policy |
| Kết nối đứt trong khi gửi body | Không chắc server đã nhận đủ hoặc đã xử lý phần nào | Thận trọng như kết quả không rõ nếu thao tác có side effect |
| Client đã gửi request, chờ response rồi timeout | Server có thể vẫn chạy hoặc đã commit | Retry cùng ý định chỉ khi có idempotency/đối soát |
| Nhận `201`/`200` xác nhận thành công theo hợp đồng | Đã có kết quả thành công | Không tạo lại thao tác chỉ vì client muốn response khác |
| Nhận `202 Accepted` | Đã được tiếp nhận, chưa chắc xử lý xong | Theo dõi job/status, không coi như lỗi phải POST lại |

Kể cả khi client đóng socket hoặc hủy request, backend và dịch vụ phía sau **không nhất thiết hủy các tác vụ đã bắt đầu**. Một tầng proxy có thể timeout trước backend; `504 Gateway Timeout` cũng không chứng minh giao dịch ở backend thất bại.

**Nguyên tắc:** Với thao tác có thể tạo side effect không lũy đẳng, “không nhận được response” phải được coi là **unknown outcome** cho tới khi có cơ sở xác định kết quả.

## 4. Ma trận quyết định retry theo HTTP status

Bảng sau là **chính sách gợi ý để suy luận**, không phải quy định bắt buộc cho mọi API. Mọi ô “có thể” đều ngầm yêu cầu còn deadline, không vượt retry budget, và việc lặp thao tác an toàn theo hợp đồng.

| HTTP status / hiện tượng | Retry tự động? | Điều kiện và giải thích |
|---|---|---|
| `408 Request Timeout` | Có thể | Server thông báo chưa nhận đủ request trong thời gian cho phép; với thao tác ghi vẫn nên giữ cơ chế chống trùng |
| `409 Conflict` | **Phụ thuộc mã lỗi** | “Đang xử lý cùng idempotency key” có thể retry cùng key; xung đột nghiệp vụ cần hành động khác |
| `412 Precondition Failed` | Không lặp mù | `If-Match`/điều kiện không còn đúng; GET lại, so sánh và quyết định cập nhật mới |
| `425 Too Early` | Có thể theo giao thức | Liên quan request được gửi quá sớm (như TLS early data); retry sau khi có kết nối bảo vệ phù hợp, không coi là lý do bỏ cơ chế idempotency |
| `429 Too Many Requests` | Thường chờ trước khi thử lại | Đọc `Retry-After` nếu có; giới hạn retry; thao tác ghi vẫn cần bảo đảm an toàn |
| `500 Internal Server Error` | Tùy | Có thể là lỗi tạm thời hoặc xảy ra sau commit; với POST cần kiểm tra trạng thái/chống trùng |
| `502 Bad Gateway` | Có thể | Gateway không nhận được phản hồi hợp lệ; backend có thể đã xử lý, không mặc định POST an toàn |
| `503 Service Unavailable` | Có thể | Quá tải/bảo trì, thường có lợi khi backoff; kiểm tra chỉ dẫn `Retry-After` |
| `504 Gateway Timeout` | Có thể nhưng **kết quả không chắc** | Hệ thống phía sau có thể đã commit; phải bảo vệ tác dụng phụ |
| `400 Bad Request` | Không, trừ khi sửa request | Payload/định dạng sai theo hợp đồng |
| `401 Unauthorized` | Không retry y nguyên | Có thể thực hiện luồng lấy lại credentials rồi gửi lại khi chính sách và method cho phép |
| `403 Forbidden` | Không | Thiếu quyền; không tăng số lần thử |
| `404 Not Found` | Thường không | Ngoại lệ chỉ khi API công bố tính nhất quán cuối cùng/status polling có cửa sổ chờ |
| `410 Gone` | Không | Tài nguyên không còn được cung cấp theo thông tin server |
| `415 Unsupported Media Type` | Không | Cần sửa loại dữ liệu gửi |
| `422 Unprocessable Content` | Thường không | Giá trị hoặc quy tắc nghiệp vụ không đạt; sửa dữ liệu/ý định |
| `501 Not Implemented` | Không | Server không hỗ trợ chức năng/phương thức được yêu cầu |

**Không lấy mỗi status làm đầu vào duy nhất.** Nhiều API cung cấp `type`/`code` trong Problem Details để phân biệt “đang xử lý”, “đã khóa”, “đã dùng idempotency key với payload khác” hoặc “không đủ tồn kho”. Đó là phần quan trọng của retry contract.

### 4.1. 409 có nhiều ý nghĩa khác nhau

Hai response cùng mã `409` nhưng client nên hành động khác:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Yêu cầu đang được xử lý",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

Ở đây request mới có **cùng key và cùng fingerprint** với ý định đang chạy; client có thể chờ rồi retry **cùng key**, hoặc tra cứu job/status nếu endpoint hỗ trợ.

Khác với:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-already-cancelled",
  "title": "Đơn đã bị hủy",
  "status": 409,
  "code": "ORDER_ALREADY_CANCELLED"
}
```

Lặp cùng request “xác nhận” không tự làm đơn đã hủy trở thành hợp lệ. Client cần cập nhật trạng thái hiển thị hoặc khởi tạo một quy trình nghiệp vụ mới theo quyền cho phép, **không retry vô hạn**.

### 4.2. 412 là tín hiệu cần đọc lại, không phải tín hiệu “thử ngay”

Giả sử client đọc hồ sơ phiên bản `"v7"` rồi PATCH với `If-Match: "v7"`. Một hệ thống khác đã cập nhật thành `"v8"`, server trả `412 Precondition Failed`. Nếu client tự bỏ `If-Match` rồi retry, có thể ghi đè thay đổi của người khác.

Quy trình đúng hơn:

1. Đọc lại representation và version hiện tại.
2. So sánh thay đổi của người dùng với dữ liệu mới.
3. Giải quyết xung đột theo quy tắc nghiệp vụ.
4. Chỉ gửi ý định cập nhật mới với precondition mới khi có căn cứ.

**Lưu ý đặc biệt:** Nếu lần PATCH đầu đã thành công nhưng response bị thất lạc và API có idempotency key, server nên nhận diện/replay kết quả đã hoàn tất trước khi coi cùng ý định là một PATCH mới đụng `If-Match` cũ. Cần công bố thứ tự xử lý này trong hợp đồng.

## 5. Retry-After là chỉ dẫn thời gian, không phải giấy phép lặp thao tác

Header `Retry-After` thường được dùng với phản hồi như `429` hoặc `503` để gợi ý khi nào client nên thử lại. Nó có hai hình thức:

```http
Retry-After: 30
```

```http
Retry-After: Fri, 27 Nov 2026 10:30:00 GMT
```

Hình thức thứ nhất là **delay-seconds** (số giây không âm). Hình thức thứ hai là **HTTP-date**. Với HTTP-date, client cần chú ý đồng hồ, múi giờ và có thể dùng thông tin từ `Date` khi thích hợp; giá trị không hợp lệ cần được xử lý an toàn.

Ví dụ server giới hạn tần suất:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Đã vượt giới hạn tần suất",
  "status": 429,
  "detail": "Hãy thử lại sau thời gian được chỉ định."
}
```

Client cần phân biệt:

- **Có thể thử lại không?** Quyết định theo method/nghiệp vụ và trạng thái.
- **Khi nào thử lại?** Dùng `Retry-After`, backoff, quota và deadline.
- **Thử lại gì?** Cùng ý định/cùng idempotency key hoặc một thao tác mới sau khi đã giải quyết xung đột.

Không nên coi `Retry-After: 30` là yêu cầu “30 giây sau cứ gửi lại `POST /payments` bằng khóa mới”. Nếu response trước đó không xác nhận chắc chắn rằng không có side effect, retry vẫn phải giữ định danh ý định và có khả năng chống trùng.

## 6. Phân loại lỗi theo nguồn và mức chắc chắn

Không phải lỗi mạng nào cũng có cùng ngữ nghĩa:

| Loại lỗi | Ví dụ | Mức chắc chắn | Điều cần làm |
|---|---|---|---|
| DNS resolution thất bại trước khi kết nối | Không tìm được IP | Thường chưa gửi HTTP request đến origin | Có thể retry có giới hạn nếu lỗi tạm thời; tránh thử host khác không tin cậy |
| TLS handshake thất bại | Không thiết lập được kênh bảo vệ | Thông thường chưa gửi request application data | Không tắt certificate verification; sửa lỗi cấu hình nếu là lỗi xác thực chứng chỉ |
| Không mở được kết nối | Connection refused | Chưa gửi body qua kết nối đó | Retry/backoff khi hợp lý |
| Reset khi đang gửi | Gửi body dở dang rồi mất kết nối | Không chắc server đã xử lý đến đâu | Với request ghi, cần chống trùng/đối soát |
| Read timeout | Đã gửi request, không nhận response đủ nhanh | Có thể đã commit | Unknown outcome; không retry POST bừa |
| HTTP `502/504` từ proxy | Proxy gặp lỗi upstream | Không chắc backend đã xử lý | Xét method và idempotency |
| Response `5xx` từ backend | Code báo lỗi | Một phần tác dụng có thể đã xảy ra | Xem chính sách commit/replay, log và tham chiếu nghiệp vụ |
| HTTP `4xx` do validation/quyền | Request bị từ chối theo hợp đồng | Thường là lỗi cần sửa hoặc thay quyền | Không retry nguyên request vô hạn |

Phần “chưa gửi request” chỉ đúng khi client/library **biết chắc** chưa có HTTP application data được gửi tới nơi thực thi. Trong kiến trúc nhiều proxy, một lần gọi thất bại không luôn chứng minh tất cả tầng phía sau chưa thấy dữ liệu. Với TLS 0-RTT/early data, cần chú ý thêm rủi ro replay, không tự suy luận chắc chắn như kết nối TLS thông thường.

**Certificate error không phải transient lỗi để SDK tự bỏ qua kiểm tra TLS.** Tự bật chế độ insecure chỉ để giảm tỷ lệ lỗi sẽ khiến credentials và dữ liệu dễ lộ hơn.

## 7. Ý nghĩa nghiệp vụ quan trọng hơn tên method

Một số tình huống đối chiếu:

| Endpoint | Method | Ý nghĩa | Hướng retry |
|---|---|---|---|
| `GET /v1/products?limit=50` | GET | Đọc danh mục | Thường retry được khi lỗi tạm thời |
| `GET /v1/import-jobs/job_1` | GET | Tra trạng thái job | Polling với khoảng chờ, dừng ở trạng thái cuối |
| `PUT /v1/preferences/me` | PUT | Đặt toàn bộ preferences thành biểu diễn đã chỉ định | Retry cùng biểu diễn nếu đúng ngữ nghĩa lũy đẳng; dùng version khi cần |
| `DELETE /v1/carts/cart_1` | DELETE | Xóa giỏ hàng | Có thể retry; xem status cuối và điều kiện quyền |
| `PATCH /v1/accounts/a1` | PATCH | Gán `displayName` | Có thể lũy đẳng theo hợp đồng, nhưng vẫn cần quản lý concurrency |
| `PATCH /v1/counters/c1` | PATCH | Tăng bộ đếm | Không retry tự động nếu không có khóa chống trùng |
| `POST /v1/orders` | POST | Tạo đơn | Dùng idempotency key và business reference |
| `POST /v1/payments` | POST | Thu tiền | Idempotency ở API và downstream; đối soát nếu outcome unknown |
| `POST /v1/notifications/send` | POST | Gửi email/SMS | Có thể nhân đôi; dùng message ID/outbox/deduplication |
| `POST /v1/imports` | POST | Khởi tạo job import | Dùng key cho hành động tạo job; poll trạng thái thay vì tạo job mới |
| `POST /v1/batches` | POST | Xử lý nhiều mục | Phải rõ atomic hay partial success và retry từng mục |
| `GET /v1/reports/export` | GET | Đọc hoặc tải báo cáo đã có | Có thể retry download; nếu GET lại tạo và thu phí mỗi lần thì phải đánh giá lại API |

**Không nên thiết kế GET có tác dụng nghiệp vụ không an toàn rồi mong client đoán ra để tắt retry.** Với tác vụ tạo/cập nhật, chọn HTTP method và endpoint phản ánh đúng hợp đồng.

## 8. POST/thu tiền: idempotency key và trạng thái không chắc chắn

Đây là ví dụ trọng tâm cho nghiệp vụ có nguy cơ nhân đôi tác dụng:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "pay-order-482-attempt-1"

{
  "orderId": "ord_482",
  "amountMinor": 450000,
  "currency": "VND"
}
```

Giả sử request đầu timeout. Client **không** tạo một key mới chỉ để gửi lại ngay. Nếu API đã công bố cơ chế idempotency, client giữ **cùng key, cùng tham số nghiệp vụ**:

```text
Lần 1: POST key=K, order=ord_482, amount=450000 -> timeout
Lần 2: POST key=K, order=ord_482, amount=450000 -> 409 processing
Lần 3: POST key=K, order=ord_482, amount=450000 -> replay kết quả
```

Server phải đảm bảo:

- Khóa được scope theo danh tính/tenant/operation tin cậy.
- Có cơ chế **atomic claim** để hai request K đến đồng thời không tạo hai tác dụng.
- Cùng key nhưng body khác (ví dụ đổi amount) bị từ chối rõ ràng.
- Kết quả hoàn tất được lưu và replay theo hợp đồng, với quyền truy cập hiện tại được kiểm tra.
- Với dịch vụ thanh toán bên ngoài, truyền reference/key ổn định nếu provider hỗ trợ, dùng outbox/trạng thái và đối soát khi provider timeout.
- TTL, phạm vi key, khả năng xử lý `409 in-progress` và cách retry được tài liệu hóa.

**Idempotency key không tự biến cả chuỗi dịch vụ thành exactly-once.** Nếu API đã gọi provider thu tiền nhưng crash trước khi lưu kết quả, cần khóa/reference ở provider hoặc phương án đối soát để biết giao dịch đã xảy ra hay chưa. Unique key chỉ trong DB nội bộ không đủ khi side effect nằm bên ngoài.

### 8.1. Phân biệt kết quả của request và trạng thái hiện tại

Nếu `POST /payments` được nhận và trả `202 Accepted` kèm `jobId`, client nên theo dõi:

```http
GET /v1/payment-jobs/job_91 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_91",
  "status": "processing"
}
```

Server có thể chuyển dần sang `succeeded` hoặc `failed`. Retry GET để **đọc trạng thái** khác hẳn retry POST để **khởi tạo giao dịch mới**. Một công việc chạy lâu không nên bị tạo lại chỉ vì trạng thái vẫn là processing.

### 8.2. Cùng khóa nhưng payload khác phải dừng

Giả sử client gửi lần đầu `amountMinor=450000`, sau đó sửa thành `500000` nhưng giữ K. Đó không phải cùng ý định. Server cần lỗi mismatch theo hợp đồng và không thực hiện lại. Nếu người dùng thật sự muốn một giao dịch mới, client cần tiến hành một workflow mới có danh tính nghiệp vụ và key mới, không đơn thuần biến retry thành thao tác khác.

## 9. 409, 404 và tính nhất quán cuối cùng

Một hệ thống có thể tạo tài nguyên ở service A nhưng service B chưa nhìn thấy ngay vì replication hoặc xử lý bất đồng bộ. Khi GET tài nguyên ngay sau khi tạo, đôi lúc nhận `404` tạm thời.

Không được mặc định mọi `404` là transient. Chỉ retry có điều kiện nếu **API mô tả trạng thái này có thể xuất hiện trong cửa sổ nhất quán cuối cùng**. Ví dụ:

- `POST /v1/imports` trả `202` và `statusUrl`.
- GET `statusUrl` có thể trả một trạng thái `pending` trước khi job sẵn sàng.
- Nếu hệ thống định nghĩa có thể trả `404` trong vài giây đầu vì trạng thái chưa được xuất bản, tài liệu phải mô tả thời gian/cách retry.
- Với một ID không tồn tại hoặc caller không có quyền nhìn thấy, `404` thường là phản hồi cuối; không nên retry tự động.

Tương tự, `409` có thể là một xung đột tạm thời chờ lock hoặc idempotency processing, nhưng cũng có thể là “đơn đã đóng không thể sửa”. **Mã lỗi ứng dụng và state machine** là phần cần thiết để client phân biệt.

## 10. Dùng If-Match và precondition khi retry cập nhật

Giả sử người dùng đọc bản ghi với ETag `"profile-v7"`:

```http
PATCH /v1/me/profile HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "profile-v7"

{"displayName": "An"}
```

Nếu người khác đã cập nhật tài nguyên, precondition có thể thất bại và server trả `412`. Để xử lý:

1. Client GET representation/ETag mới.
2. Phân tích xung đột với ý định ban đầu.
3. Chỉ tạo yêu cầu cập nhật mới khi có căn cứ.
4. Khi hành động có side effect không lũy đẳng, kết hợp idempotency key nếu endpoint hỗ trợ.

`If-Match` giúp tránh **lost update** giữa **hai ý định khác nhau**; idempotency key giúp tránh **nhân đôi một ý định** do retry. Chúng giải quyết những nguy cơ khác nhau và có thể cần dùng đồng thời.

## 11. Backoff, jitter và retry budget

Ngay cả khi retry là an toàn, retry liên tục có thể gây **retry storm**: một hệ thống đã quá tải lại phải xử lý nhiều yêu cầu hơn. Cần kiểm soát cả **khoảng chờ** và **tổng ngân sách**.

### 11.1. Exponential backoff

Một chính sách minh họa:

\[
d_n=\min(d_{\max},d_{\mathrm{base}}\times 2^n)
\]

Trong đó:

- `n` là số lần retry tính từ 0.
- `d_base` là độ trễ gốc, ví dụ 0,5 giây.
- `d_max` là ngưỡng chờ tối đa, ví dụ 8 giây.

Với các giá trị minh họa:

| Lần retry | Backoff trần trước jitter |
|---|---:|
| 1 (n=0) | 0,5 giây |
| 2 (n=1) | 1 giây |
| 3 (n=2) | 2 giây |
| 4 (n=3) | 4 giây |
| 5 (n=4) | 8 giây |

Các khoảng chờ chính xác không phải tiêu chuẩn HTTP. Cần chọn theo SLO, độ trễ dịch vụ phụ thuộc và loại thao tác.

### 11.2. Jitter tránh dồn tải đồng loạt

Nếu 10.000 client nhận `503` rồi đều thử lại sau đúng 1 giây, hệ thống có thể tiếp tục quá tải. **Jitter** tạo phân tán ngẫu nhiên trong thời gian chờ. Một biến thể *full jitter* chọn thời gian ngẫu nhiên đều trong khoảng từ 0 đến trần backoff của lần retry.

Khi server trả `Retry-After`, client nên tôn trọng mốc chờ đó trong chính sách thích hợp rồi có thể thêm jitter để phân tán; không áp full jitter theo cách khiến phần lớn client retry **trước** thời gian tối thiểu mà server yêu cầu.

### 11.3. Retry budget và deadline

Đặt cả:

- Số lần thử tối đa, gồm lần đầu.
- Tổng thời gian thao tác, ví dụ 10 giây cho request tương tác; **chỉ là ví dụ**, không phải chuẩn.
- Số retry tối đa theo cửa sổ thời gian hoặc tỷ lệ so với lưu lượng gốc.
- Giới hạn concurrency và timeout cho từng attempt.
- Thời gian dành cho xử lý/đối soát sau khi outcome unknown.

Một retry không nên bắt đầu nếu thời gian chờ và thời gian chạy dự kiến đã vượt **deadline**. Với tác vụ nền, có thể có deadline dài hơn, nhưng phải phân biệt deadline của một HTTP call với vòng đời của job.

### 11.4. Retry nhiều lớp gây khuếch đại

Ví dụ:

```text
Client retry tối đa 3 attempts
  └─ API gateway retry tối đa 3 attempts
       └─ Service A retry tới DB/service B tối đa 3 attempts
            → tối đa 3 × 3 × 3 = 27 attempts ở tầng sâu
```

Đây là giới hạn nhân lý thuyết khi mỗi lớp thực sự phát lại tất cả lần thử. Trong hệ thống thật số lần có thể thấp hơn, nhưng vấn đề vẫn tồn tại. Nên xác định **lớp nào sở hữu retry**, truyền deadline và hạn mức, hạn chế retry ở mỗi hop, và áp circuit breaker/backpressure phù hợp.

Không retry thêm khi hệ thống phụ thuộc đã báo rõ **không còn khả năng phục vụ** và mọi attempts chỉ làm tình hình xấu đi. Circuit breaker có thể tạm ngăn request vào một dependency lỗi nặng; khi phục hồi, cần mở lại theo chính sách kiểm thử có giới hạn.

## 12. Mô hình quyết định trước mỗi lần retry

Một quyết định an toàn có thể đi theo sơ đồ:

```mermaid
flowchart TD
  A["Nhận lỗi hoặc không nhận được response"] --> B{"Còn deadline / retry budget?"}
  B -->|Không| X["Dừng, trả trạng thái/lỗi phù hợp"]
  B -->|Có| C{"Lỗi có thể khắc phục bằng thử lại?"}
  C -->|Không| Y["Dừng; yêu cầu sửa dữ liệu/quyền hoặc xử lý nghiệp vụ"]
  C -->|Có| D{"Thao tác lặp lại có an toàn?"}
  D -->|Safe/idempotent và triển khai đúng| E["Áp Retry-After, backoff, jitter"]
  D -->|Có idempotency key + bảo đảm downstream| E
  D -->|Không rõ tác dụng đã xảy ra| F["Tra trạng thái/đối soát trước"]
  F -->|Đã hoàn tất| G["Dùng kết quả đã chốt; không tạo mới"]
  F -->|Chưa xử lý, xác minh được| E
  F -->|Vẫn không rõ| H["Dừng tự động; đánh dấu unknown/reconcile"]
  E --> I["Retry cùng ý định trong giới hạn"]
```

Câu hỏi “lỗi có thể khắc phục” phải xét **HTTP status, mã lỗi nghiệp vụ và hệ thống phụ thuộc**, chứ không chỉ tra cứu danh sách status 5xx.

### 12.1. Quy tắc ngắn gọn cho SDK

Có thể chia request thành ba nhóm:

| Nhóm | Điều kiện | Chiến lược |
|---|---|---|
| **A — Có thể lặp an toàn** | GET/HEAD đúng safe semantics; PUT/DELETE đúng idempotent semantics hoặc thao tác đã có cơ chế tương đương | Retry lỗi transient có giới hạn |
| **B — Có thể lặp khi giữ cùng ý định** | POST/ PATCH không lũy đẳng nhưng có idempotency contract và khả năng xử lý trùng xuyên downstream | Retry cùng key/fingerprint; nếu unknown thì poll/đối soát |
| **C — Không tự động lặp** | POST/PATCH tăng bộ đếm, gửi tiền, gửi thông báo mà không có cơ chế chống trùng; hoặc trạng thái không chắc | Dừng, kiểm tra kết quả hoặc yêu cầu can thiệp |

Không được cho client **tự nâng thao tác từ nhóm C sang nhóm B** chỉ bằng cách thêm header `Idempotency-Key` nếu server không thực thi nó.

## 13. Mã giả SDK retry có kiểm soát

Đoạn mã sau minh họa **khung quyết định**, không phải thư viện HTTP sản xuất. Hàm `sendOnce`, `classifyBusinessError` và `confirmOutcome` là các thành phần cần hiện thực theo API cụ thể.

```javascript
async function executeWithRetry(request, policy) {
  const startedAt = monotonicNowMs();
  let attempt = 0;

  while (attempt < policy.maxAttempts) {
    attempt += 1;

    if (monotonicNowMs() - startedAt >= policy.deadlineMs) {
      return { kind: "deadline_exceeded" };
    }

    let outcome;
    try {
      outcome = await sendOnce(request, {
        timeoutMs: policy.perAttemptTimeoutMs
      });
    } catch (error) {
      outcome = classifyTransportError(error);
    }

    if (outcome.kind === "success") {
      return outcome;
    }

    if (!isPotentiallyTransient(outcome, policy)) {
      return outcome;
    }

    // Method + business semantics, không chỉ dựa vào status.
    if (!policy.safeToRepeatSameIntent) {
      return await confirmOutcomeOrReturnUnknown(request, outcome);
    }

    if (attempt >= policy.maxAttempts) {
      return outcome;
    }

    const retryAfterMs = parseSupportedRetryAfter(outcome.headers);
    const exponentialCap =
      Math.min(policy.maxDelayMs, policy.baseDelayMs * Math.pow(2, attempt - 1));
    const jitterMs = Math.random() * exponentialCap;

    // Nếu Retry-After là mốc cần chờ, đừng retry trước mốc.
    const delayMs = Math.max(retryAfterMs ?? 0, jitterMs);

    if (monotonicNowMs() + delayMs - startedAt >= policy.deadlineMs) {
      return { kind: "deadline_exceeded", lastOutcome: outcome };
    }

    await sleep(delayMs);
  }

  return { kind: "retry_budget_exhausted" };
}
```

Đoạn mã thể hiện các bất biến nhưng **chưa hoàn chỉnh cho production**:

- `safeToRepeatSameIntent` phải đến từ cấu hình contract đáng tin, không lấy từ một cờ client tùy ý.
- `request` phải có body có thể phát lại đúng byte/ngữ nghĩa và giữ nguyên idempotency key khi dùng.
- `monotonicNowMs` là đồng hồ đơn điệu của runtime, tránh phụ thuộc thay đổi đồng hồ hệ thống.
- `parseSupportedRetryAfter` phải hỗ trợ delay-seconds/HTTP-date hợp lệ và giới hạn giá trị.
- Per-attempt timeout phải được cắt theo deadline còn lại; mã giả mới minh họa giới hạn tổng thời gian ở một mức đơn giản.
- `confirmOutcomeOrReturnUnknown` phải dùng status/reference/đối soát được API hỗ trợ, không tự gửi lại thao tác không an toàn.
- Cần xử lý cancellation, lỗi parser, metrics, tracing và bảo mật log theo công nghệ thực tế.

Không thiết kế SDK nhận một response `422` rồi tiếp tục retry bằng các payload khác trong cùng một ý định; việc sửa tham số nghiệp vụ là **một thao tác ra quyết định mới**, cần được client/người dùng kiểm soát.

## 14. Sai lầm: retry bằng cách đổi dữ liệu hoặc đổi key

Một tình huống phổ biến:

```text
POST /payments, key=K1, amount=450000 -> timeout
POST /payments, key=K2, amount=450000 -> timeout
POST /payments, key=K3, amount=450000 -> 201
```

Nếu cả ba request được server xử lý, client có thể vừa tạo ba giao dịch. Thay key ở mỗi attempt biến các lần thử thành **ba ý định độc lập** từ góc nhìn idempotency store.

Quy tắc đúng:

- Sinh key **một lần cho một ý định nghiệp vụ**.
- Giữ nguyên thông tin có ý nghĩa nghiệp vụ qua retry.
- Với phản hồi `409 in-progress`, chờ/poll/retry **cùng key**.
- Với key/payload mismatch, dừng và xử lý sai khác; không tự che lỗi bằng cách sinh key mới.
- Với TTL hết và outcome chưa rõ, đối soát bằng business reference thay vì giả định “quá lâu rồi chắc chưa chạy”.
- Dùng unique business reference khi cần chống trùng dài hạn hơn TTL của key.

Idempotency key không thay thế quy tắc nghiệp vụ như “mỗi đơn chỉ được thu số tiền này một lần”, unique constraint hoặc đối soát với hệ thống thanh toán.

## 15. Batch, partial success và retry từng mục

Một batch gồm 50 bản ghi có thể chỉ thành công 45 bản ghi, 5 bản ghi còn lại lỗi. Nếu client retry cả batch mà backend không hỗ trợ idempotency theo từng mục, có thể ghi lại 45 bản ghi đã thành công.

Cần phân biệt:

| Chính sách batch | Ý nghĩa | Retry |
|---|---|---|
| **Atomic** | Mọi mục cùng commit hoặc cùng rollback trong phạm vi giao dịch được bảo đảm | Có thể retry toàn batch khi lỗi transient và có idempotency phù hợp |
| **Partial success** | Mỗi mục có kết quả riêng | Retry đúng các mục chưa thành công, với item ID/key được bảo toàn |
| **Asynchronous job** | Batch được tiếp nhận, xử lý theo thời gian | Poll job; không tự tạo job mới khi request ban đầu timeout |
| **Best effort qua nhiều service** | Có thể có kết quả chưa rõ hoặc cần bù trừ | Cần reconcile, trạng thái từng mục và reference ổn định |

Ví dụ response từng mục:

```json
{
  "batchId": "batch_81",
  "items": [
    {"clientItemId": "a", "status": "succeeded", "resourceId": "res_a"},
    {"clientItemId": "b", "status": "retryable_failure"},
    {"clientItemId": "c", "status": "permanent_failure"}
  ]
}
```

Phản hồi này chỉ là mẫu nghiệp vụ minh họa; mỗi API phải quy định HTTP status, tính atomic và cách tạo kết quả. `retryable_failure` không có nghĩa client luôn được retry mục b nếu không có cách chống trùng hoặc xác nhận mục đó chưa gây side effect.

## 16. Thiết kế server để client có thể retry đúng

Để retry trở thành một phần của hợp đồng, backend cần cung cấp dữ liệu phù hợp:

1. **Method/operation đúng ngữ nghĩa**: GET không dùng để tạo giao dịch; POST/PATCH ghi được định nghĩa tác dụng rõ ràng.
2. **Lỗi có mã ổn định**: phân biệt lỗi dữ liệu, quyền, xung đột nghiệp vụ, in-progress, quá tải, và kết quả chưa rõ.
3. **Idempotency khi cần**: khóa, scope, fingerprint, TTL, replay/in-progress/mismatch và đối soát.
4. **Status endpoint/reference**: cho phép tra cứu kết quả sau timeout với thao tác dài hoặc bất đồng bộ.
5. **Hạn mức và Retry-After**: định nghĩa rate limit, backlog và thời gian chờ.
6. **Transaction/outbox**: tránh tình huống đã commit side effect nhưng không lưu được định danh/response.
7. **Preconditions**: hỗ trợ ETag/If-Match hoặc version khi cần bảo vệ cập nhật đồng thời.
8. **Quan sát**: request ID, business ID, idempotency key hash/metadata cần thiết, số retry và kết quả cuối — không log raw secrets.

### 16.1. Lưu kết quả sau commit

Một lỗi backend nghiêm trọng:

```text
charge_payment()
return 500 because logging/response serialization failed
```

Nếu client thấy `500` rồi gửi lại một POST không có chống trùng, có thể thu tiền lần nữa. Backend cần chốt và ghi lại trạng thái tác dụng theo cách bền vững, xác định kết quả nghiệp vụ riêng với việc truyền response HTTP, và cung cấp tra cứu/đối soát.

Với việc gọi dịch vụ ngoài, transaction cục bộ **không bảo đảm** giao dịch ngoài đã rollback; cần idempotency/reference của provider, outbox, retry worker an toàn và quy trình điều tra trạng thái unknown.

### 16.2. Kết quả cuối của một ý định khác với trạng thái hiện tại

Giả sử POST tạo đơn đã thành công và lưu response `status="pending_payment"`. Một webhook cập nhật đơn thành `paid` sau đó. Khi client retry cùng key, API có thể **replay kết quả tạo đơn ban đầu** và hướng dẫn gọi GET để biết trạng thái mới nhất. Không nên hiểu replay body cũ là giao dịch đã bị thực hiện lại hoặc thông tin mới nhất không tồn tại.

## 17. Bảo mật và độ tin cậy của chính sách retry

Retry làm tăng lưu lượng, nên là một bề mặt có thể bị lạm dụng:

- **Rate limit/quota** theo danh tính/tenant đáng tin cậy; chống client tạo vô hạn key mới.
- **Concurrency limit** cho downstream và tránh retry storm.
- **Quyền truy cập khi replay**: key không phải mật khẩu; không trả dữ liệu của caller/tenant khác chỉ vì biết key.
- **Không gửi bí mật sang origin khác** qua redirect hoặc failover. Retry không được hạ cấp TLS hoặc bỏ kiểm tra chứng chỉ.
- **Body có thể phát lại**: với stream/upload, nếu đã đọc một phần thì cần cơ chế tạo lại dữ liệu đúng và giới hạn byte; không retry bằng body thiếu.
- **Deadline propagation**: mỗi tầng không tự kéo dài thời gian xử lý vượt khả năng của caller.
- **Audit an toàn**: ghi request ID, attempt, mã lỗi và phân loại; không log Authorization, payment token hoặc toàn body.

Một client cố ý tạo hàng trăm idempotency key khác nhau không còn là “retry cùng ý định”; đó là các ý định mới theo store. Server vẫn cần ràng buộc nghiệp vụ, quota và phát hiện lạm dụng.

## 18. Bộ kiểm thử cho chính sách retry

Kiểm thử không chỉ xem SDK có gọi thêm lần thứ hai hay không; phải kiểm tra **tác dụng thực tế** trong DB và hệ thống bên ngoài.

| Ca kiểm thử | Thiết lập | Kỳ vọng |
|---|---|---|
| GET và 503 tạm thời | Lần đầu 503, lần hai 200 | Retry có backoff, đúng hạn mức |
| GET và 404 cuối | Tài nguyên thật không tồn tại | Không retry vô hạn |
| GET polling job | Job ở trạng thái processing | Poll theo policy tới trạng thái cuối hoặc deadline |
| PUT và timeout | Cùng URI/body, server commit trước khi mất response | Không tạo tác dụng nghiệp vụ trùng |
| DELETE lặp | Lần đầu thành công, lần hai 404 | Postcondition phù hợp; SDK xử lý status theo hợp đồng |
| PATCH gán giá trị | Lặp cùng thay đổi với trạng thái hợp lệ | Không cập nhật ngoài ý định |
| PATCH tăng bộ đếm | Lần đầu commit, client timeout | Không tăng hai lần nếu không có idempotency; nếu không bảo vệ thì dừng/đối soát |
| POST tạo đơn có key | Hai request cùng K/P, một response bị thất lạc | Chỉ một đơn, replay đúng ID |
| POST trùng khác payload | Cùng K nhưng P khác Q | Trả mismatch, không tạo thao tác mới |
| Thanh toán provider timeout | Provider đã commit, API không nhận response | Không charge lần hai; đối soát |
| 409 in-progress | Request đầu vẫn chạy | Retry/poll cùng key, không cấp key mới |
| 409 business conflict | Đơn đã đóng | Không retry y nguyên |
| 412 If-Match | Resource version thay đổi | GET lại và xử lý xung đột, không bỏ header bừa |
| 429 Retry-After | Header delay-seconds | Không retry trước thời gian chờ được hỗ trợ |
| 503 Retry-After dạng HTTP-date | Thời gian tương lai | Parse đúng UTC/clock và deadline |
| 502/504 sau commit | Gateway timeout trong lúc backend hoàn tất | Không tạo side effect thứ hai |
| 401/403 | Token sai hoặc thiếu quyền | Không retry nguyên request hàng loạt |
| 400/422 | Sai schema hoặc nghiệp vụ | Không retry không sửa |
| Circuit breaker | Dependency lỗi kéo dài | Dừng retry theo chính sách, không gây bão tải |
| Deadline | Chờ retry vượt ngân sách tổng | Dừng mà không phát attempt mới |
| Nhiều tầng | Client, gateway, service cùng có retry | Không khuếch đại quá ngân sách toàn tuyến |
| Batch partial | Một số mục thành công, một số thất bại | Không xử lý lại mục đã thành công |
| Body streaming | Body upload đã bị tiêu thụ | Chỉ retry khi có dữ liệu có thể phát lại an toàn |
| Quyền bị thu hồi | Client retry sau khi mất quyền | Không replay dữ liệu ngoài phạm vi |
| TLS error | Hostname/certificate sai | Không vô hiệu hóa TLS để retry |
| Chaos test | Ngắt mạng trước/sau commit trong môi trường thử nghiệm | Không tạo trùng, trạng thái unknown được theo dõi |

### 18.1. Quan sát những chỉ số nào?

Theo dõi theo operation, nhóm client và hệ thống phụ thuộc:

- Retry attempts trên mỗi original request; retry amplification ratio.
- Tỷ lệ lỗi 429/502/503/504, timeout và circuit breaker mở.
- Phân vị độ trễ, thời gian chờ backoff và số request vượt deadline.
- Số request trùng idempotency key, key mismatch, in-progress và replay.
- Số trạng thái unknown cần reconcile, thời gian xác minh kết quả.
- Số side effect thực tế: order, charge, notification, inventory transaction.
- Lỗi trùng business reference, deadlock/serialization conflict, và backlog outbox/job.

Metrics giúp kiểm tra **retry đang cứu lỗi tạm thời hay đang làm sự cố nặng hơn**. Không nên tăng số attempts chỉ vì retry success rate tốt nếu chi phí downstream hoặc độ trễ tổng đã vượt SLO.

## 19. Những lỗi thiết kế thường gặp

**“Hễ 5xx thì retry POST.”** `500` hoặc `504` có thể xuất hiện sau khi server đã commit. Cần idempotency và khả năng xác nhận kết quả.

**“GET luôn retry vô hạn vì safe.”** GET vẫn cần deadline, quota và backoff để không tạo bão tải.

**“408/429/503 có Retry-After nên POST chắc chắn an toàn.”** Header thời gian không chứng minh thao tác chưa xảy ra.

**“Kết nối timeout tức là server rollback.”** Client timeout và server commit là hai sự kiện độc lập.

**“Mỗi retry phải dùng key mới.”** Với cùng một ý định, đổi key phá cơ chế chống trùng.

**“Đổi POST thành PUT là tự giải quyết được hết.”** Ngữ nghĩa thực tế của endpoint và các tác dụng ngoài vẫn phải lũy đẳng; PUT không tự cung cấp transaction cho provider.

**“PATCH luôn có thể thử lại vì chỉ cập nhật một phần.”** Một PATCH tăng bộ đếm có thể nhân đôi thay đổi.

**“412 thì bỏ If-Match rồi gửi lại.”** Cách này có thể ghi đè dữ liệu người khác.

**“404 lúc nào cũng là lỗi tạm thời.”** Ngoại lệ phải được API công bố; không retry các tài nguyên thật sự không tồn tại hoặc không được phép thấy.

**“Thêm retry ở mọi tầng cho chắc.”** Retry lồng nhau nhân lưu lượng và có thể khuếch đại quá tải.

**“Chỉ kiểm tra HTTP status.”** Cần business error code, trạng thái job, phạm vi key, side effect và điều kiện quyền.

**“Retry thành công nghĩa là không có giao dịch trùng.”** Cần đối soát số side effect thực tế chứ không chỉ số response 2xx.

## 20. Tình huống thực hành: đơn hàng, tồn kho và email

Một hệ thống đặt hàng tích hợp ba chức năng:

- `GET /v1/catalog/items` để tải danh mục.
- `POST /v1/orders` để tạo đơn và giữ tồn kho.
- `POST /v1/notifications/send` để gửi email xác nhận.

Giả sử gateway đôi khi trả `504` và service gửi email có thể timeout sau khi đã nhận yêu cầu.

**Câu hỏi:**

1. GET catalog trả `503`, nên xử lý thế nào?
2. POST tạo đơn timeout sau khi DB có thể đã commit, có nên tạo key mới?
3. POST email timeout, có thể gửi lại nguyên request không?
4. Nếu server trả `409 ORDER_ALREADY_CONFIRMED`, có nên thử lại?
5. Nếu GET status job trả `processing` trong 30 giây, có nên POST tạo thêm job?

**Đáp án gợi ý:**

1. Có thể retry GET với backoff/jitter, `Retry-After` nếu có, và deadline; vẫn áp cache/quota khi phù hợp.
2. Không. Giữ key của cùng ý định; tra cứu/replay/đối soát theo hợp đồng.
3. Chỉ khi có message ID/idempotency và khả năng xác định thông báo đã được gửi chưa; nếu không, outcome unknown cần kiểm tra.
4. Không retry y nguyên khi đây là xung đột nghiệp vụ cuối; cập nhật trạng thái UI hoặc đi theo workflow khác.
5. Không. Poll status theo chính sách và dừng khi hoàn tất hoặc hết deadline.

Tình huống cho thấy **cùng lỗi timeout nhưng quyết định khác nhau tùy tác dụng nghiệp vụ**.

## 21. Checklist trước khi phát hành retry policy

- [ ] Đã phân loại endpoint theo safe/idempotent/unsafe **và kiểm tra ý nghĩa nghiệp vụ thật**.
- [ ] Không tạo side effect qua GET/HEAD trái kỳ vọng HTTP.
- [ ] Có bảng lỗi transient/permanent/unknown, phân biệt theo mã nghiệp vụ.
- [ ] Client xử lý timeout sau commit như outcome chưa rõ, không tự suy luận rollback.
- [ ] POST/PATCH có side effect không lũy đẳng chỉ retry khi có hợp đồng chống trùng hoặc đối soát.
- [ ] Idempotency key dùng lại cho cùng ý định, giữ nguyên payload/fingerprint; mismatch bị từ chối.
- [ ] Server có atomic claim, replay và bảo vệ side effect xuyên downstream khi cần.
- [ ] `409 in-progress`, `409 business conflict` và `412 precondition` có hành vi client rõ ràng.
- [ ] `429`, `503` và `Retry-After` được diễn giải phù hợp, không coi là bảo đảm retry an toàn.
- [ ] Có exponential backoff, jitter, max attempts, deadline và retry budget.
- [ ] Một tầng sở hữu retry hoặc có ngân sách toàn tuyến để tránh nhân lưu lượng.
- [ ] Có circuit breaker/backpressure và giới hạn concurrency theo dịch vụ phụ thuộc.
- [ ] Client không phát lại body stream thiếu dữ liệu; không gửi credentials sang origin khác.
- [ ] Batch và job có trạng thái, idempotency/đối soát theo từng item hoặc lô.
- [ ] Có status endpoint/reference cho thao tác dài và trạng thái chưa rõ.
- [ ] Authorization và tenant scope được kiểm tra cả với kết quả replay.
- [ ] Không ghi token, mật khẩu, payment data nhạy cảm vào log retry.
- [ ] Có kiểm thử mất response trước/sau commit, timeout của provider và race đồng thời.
- [ ] Metric phân biệt retry giúp phục hồi với retry gây quá tải hoặc tạo trùng.
- [ ] Hành vi retry được công bố trong OpenAPI/tài liệu SDK cùng thời hạn và chính sách lỗi.

**Kết luận:** Một lỗi chỉ nên được retry khi **có khả năng khôi phục** và **việc lặp lại an toàn đối với ý nghĩa nghiệp vụ**. Method HTTP cung cấp điểm xuất phát; mã lỗi và thông tin trạng thái cho biết nguyên nhân; idempotency key, precondition, transaction và đối soát cung cấp cơ chế tránh tác dụng phụ trùng. Retry budget, backoff và quan sát đảm bảo giải pháp tăng độ tin cậy thay vì tạo thêm sự cố.

### Tài liệu chuẩn để đối chiếu

- **RFC 9110 — HTTP Semantics**, safe/idempotent methods, `408`, `409`, `412`, `502`, `503`, `504` và `Retry-After`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6585 — Additional HTTP Status Codes**, `429 Too Many Requests`: https://www.rfc-editor.org/rfc/rfc6585
- **RFC 8470 — Using Early Data in HTTP**, `425 Too Early` và rủi ro replay: https://www.rfc-editor.org/rfc/rfc8470
- **RFC 9457 — Problem Details for HTTP APIs**, mã lỗi và extension: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching**, phân biệt cache response và retry/replay ứng dụng: https://www.rfc-editor.org/rfc/rfc9111
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**, rủi ro retry amplification và giới hạn tài nguyên: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
