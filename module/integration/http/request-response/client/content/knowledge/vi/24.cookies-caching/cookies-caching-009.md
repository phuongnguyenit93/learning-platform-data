# If-Match, 412 và kiểm soát cập nhật đồng thời

Hai nhân viên cùng mở một đơn hàng `ORD-682`. Cả hai nhìn thấy trạng thái `PENDING`. Nhân viên A đổi thành `APPROVED` và lưu thành công. Vài giây sau, nhân viên B lưu bản cũ đã chỉnh thành `CANCELLED`. Nếu server chỉ thực hiện một lệnh `PUT` cuối cùng thắng, cập nhật của A bị ghi đè mà B không hề biết. Đây là **lost update** — một lỗi kinh điển khi nhiều HTTP clients cùng cập nhật một resource.

HTTP cung cấp cơ chế *conditional request* để client nói rõ **chỉ cập nhật nếu resource vẫn ở phiên bản tôi đã đọc**. Server phát một `ETag` khi trả representation; client gửi lại validator đó trong header `If-Match`. Nếu phiên bản hiện tại không còn khớp, server trả **`412 Precondition Failed`** và không thực hiện thay đổi. Bài này giải thích cách dùng `If-Match`, `ETag` và status 412 để kiểm soát cập nhật đồng thời trong HTTP client tin cậy.

Bài thuộc chương **Cookie và cache** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu rộng của module là thiết kế HTTP client từ URI, header, method, response đến authentication, timeout, retry, connection pooling, observability và kiểm thử lỗi mạng. Trong chủ đề này, trọng tâm là **optimistic concurrency control** ở ranh giới HTTP; cookie/session và cache freshness là những cơ chế liên quan nhưng có semantics khác.

> **Nguyên tắc:** Đọc resource và lấy `ETag`; khi cập nhật, gửi lại **strong ETag** trong `If-Match`. Server phải so sánh precondition và ghi dữ liệu trong **một thao tác nguyên tử**. Nếu resource đã thay đổi, trả `412`; client phải đọc lại và giải quyết xung đột, không retry nguyên request cũ vô hạn.

Ví dụ dùng Orders API, Java JDK `HttpClient`, Spring `RestClient`/`WebClient` và SQL optimistic locking. Hostname, IDs và dữ liệu nghiệp vụ đều minh họa.

## 1. Lost update: hai clients ghi đè lẫn nhau

Giả sử server lưu đơn hàng:

~~~json
{
  "id": "ORD-682",
  "status": "PENDING",
  "note": "Chờ xác nhận",
  "version": 7
}
~~~

Hai clients đọc cùng phiên bản `v7`:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant S as Orders API
    participant B as Client B
    A->>S: GET /orders/ORD-682
    S-->>A: 200 status=PENDING, ETag "v7"
    B->>S: GET /orders/ORD-682
    S-->>B: 200 status=PENDING, ETag "v7"
    A->>S: PUT status=APPROVED
    S->>S: Ghi version 8
    S-->>A: 200/204, ETag "v8"
    B->>S: PUT status=CANCELLED (bản v7)
    S->>S: Ghi đè version 8 thành version 9
    S-->>B: 200/204
    Note over A,B: Client B đã ghi đè thay đổi của A
~~~

Request của B hợp lệ về cú pháp, được xác thực và có thể được server xử lý thành công. Tuy nhiên nó dựa trên **một snapshot đã cũ**. Nếu nghiệp vụ cần phát hiện việc thay đổi ở giữa hai lần đọc/ghi, server phải có một điều kiện phiên bản.

### 1.1. Dùng `If-Match` để tránh lost update

Khi GET, server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v7"

{"id":"ORD-682","status":"PENDING","version":7}
~~~

Client A cập nhật:

~~~http
PUT /orders/ORD-682 HTTP/1.1
If-Match: "v7"
Content-Type: application/json

{"status":"APPROVED"}
~~~

Server so sánh tag `"v7"` với validator hiện tại. Nếu trùng, cập nhật nguyên tử và phát tag mới:

~~~http
HTTP/1.1 200 OK
ETag: "v8"
Content-Type: application/json

{"id":"ORD-682","status":"APPROVED","version":8}
~~~

Client B vẫn giữ `"v7"`. Khi B gửi:

~~~http
PUT /orders/ORD-682 HTTP/1.1
If-Match: "v7"
Content-Type: application/json

{"status":"CANCELLED"}
~~~

server thấy current ETag là `"v8"`, không còn khớp, nên trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example/problems/precondition-failed",
  "title": "The order has changed",
  "status": 412,
  "detail": "Reload the order and resolve the update conflict."
}
~~~

`412` có nghĩa **precondition của request không còn đúng**. Client B biết bản cập nhật của mình chưa được chấp nhận theo phiên bản `v7`; ứng dụng có thể tải bản mới, hiển thị khác biệt và yêu cầu người dùng quyết định.

### 1.2. Invariant cần bảo vệ

~~~text
GET -> client nhận representation R(v) và ETag(v)

UPDATE with If-Match: ETag(v)
    if current_version == v:
        atomically apply mutation
        current_version = v + 1
        return success + ETag(v + 1)
    else:
        do not mutate
        return 412 Precondition Failed
~~~

Hai clients cùng giữ `ETag(v)` có thể cùng gửi update, nhưng **chỉ một update được phép thắng** nếu chúng cạnh tranh trên cùng một version và server triển khai compare-and-swap nguyên tử.

## 2. ETag là gì và được dùng ra sao?

`ETag` (*entity tag*) là một validator do origin server tạo để định danh một phiên bản của selected representation. Header response:

~~~http
ETag: "order-v7"
~~~

Tag là một **opaque quoted value**. Client lưu và gửi lại; client không nên giả định nội dung bên trong là số, timestamp, hash hoặc có thể tự tăng.

### 2.1. Strong ETag và weak ETag

| Dạng | Ví dụ | So sánh |
| --- | --- | --- |
| Strong entity-tag | `"order-v7"` | Strong comparison |
| Weak entity-tag | `W/"order-v7"` | Weak comparison |

Strong ETag không có prefix `W/`. Weak ETag cho biết validator phù hợp cho các phép so sánh *weak* như cache revalidation, dù representation data không nhất thiết byte-for-byte giống nhau. **`If-Match` sử dụng strong comparison**; một weak ETag không khớp cho điều kiện If-Match, kể cả nội dung opaque có vẻ giống.

Ví dụ:

~~~http
ETag: W/"v7"
~~~

Nếu client gửi:

~~~http
If-Match: W/"v7"
~~~

thì điều kiện không thỏa bằng strong comparison. API cần optimistic concurrency bằng `If-Match` nên phát **strong ETag** có semantics phù hợp; client không tự bỏ `W/` để ép server chấp nhận.

### 2.2. ETag có thể được tạo từ đâu?

Server có thể dùng:

- Version number của database/resource, được serialize thành opaque tag.
- Hash của representation bytes.
- Revision ID/commit ID từ hệ thống lưu trữ.
- Một validator được tính từ nhiều yếu tố representation (ví dụ version + content-negotiation variant).

Yêu cầu quan trọng là **tag phải thay đổi khi representation data thay đổi theo semantics strong validator**, và server phải ánh xạ được tag về revision cần bảo vệ khi cập nhật. Nếu tag chỉ dựa vào timestamp độ phân giải thấp, hai updates nhanh có thể dùng cùng validator và không phát hiện lost update.

### 2.3. ETag không phải authorization token

Không được coi việc client biết `ETag: "v7"` là quyền sửa đơn hàng. Mỗi request vẫn phải:

1. Xác thực caller.
2. Kiểm tra quyền truy cập đúng tenant/resource.
3. Kiểm tra nghiệp vụ và trạng thái có được phép đổi không.
4. Đánh giá `If-Match`.
5. Ghi thay đổi nguyên tử nếu điều kiện đúng.

ETag có thể đoán được hoặc hiển thị trong logs; **không dùng nó làm secret, session cookie hay access token**. Kẻ tấn công không được quyền sửa resource vẫn phải nhận 401/403 theo chính sách, dù đoán đúng tag hiện tại.

## 3. Ngữ nghĩa chính xác của `If-Match`

`If-Match` là một request header dùng cho conditional requests theo [RFC 9110 `13.1.1`](https://www.rfc-editor.org/rfc/rfc9110#section-13.1.1).

### 3.1. Một tag

~~~http
If-Match: "order-v7"
~~~

Điều kiện đúng nếu một current selected representation của target resource có **strong entity-tag** bằng `"order-v7"`. Nếu không có current representation phù hợp hoặc không tag nào match, điều kiện thất bại.

### 3.2. Nhiều tags: chỉ cần một tag match

~~~http
If-Match: "order-v6", "order-v7", "order-v8"
~~~

List có nghĩa **một trong các tags** strong-match với current representation thì điều kiện đạt. Đây không phải AND và cũng không phải “đã đọc nhiều phiên bản thì tất cả phải còn tồn tại”.

Trong optimistic locking, thường gửi **một tag mới nhất** nhận được từ GET. Chỉ gửi nhiều tags nếu API contract thực sự muốn chấp nhận một tập versions.

### 3.3. `If-Match: *`

~~~http
If-Match: *
~~~

Wildcard có nghĩa điều kiện đúng nếu target resource hiện **có một current representation**. Nó hữu ích khi client muốn cập nhật/xóa chỉ khi resource tồn tại, nhưng **không bảo vệ khỏi lost update giữa các versions**. Nếu client muốn “chỉ ghi khi chưa ai sửa từ lúc tôi đọc”, phải gửi strong ETag cụ thể, không dùng `*`.

Wildcard là một alternative của grammar `If-Match`, không phải một tag trong list. Không kết hợp `*` với entity-tags trong cùng field value; ví dụ `If-Match: *, "v7"` không phải một cách diễn đạt “wildcard hoặc version v7” hợp lệ.

### 3.4. Weak tags không được strong-match

~~~http
If-Match: W/"order-v7"
~~~

Không thỏa strong comparison theo RFC 9110. Client không được strip `W/`; server không được coi weak tag bằng strong tag chỉ vì chuỗi opaque giống.

### 3.5. Header không có hoặc sai cú pháp

- Nếu API **không bắt buộc** precondition, request thiếu `If-Match` có thể được xử lý theo semantics bình thường (nhưng dễ gây lost update).
- Nếu API yêu cầu client luôn gửi precondition, server có thể trả `428 Precondition Required` khi thiếu header.
- Header malformed có thể bị HTTP parser/API validator từ chối bằng `400 Bad Request`.
- Header hợp lệ nhưng không match trả `412 Precondition Failed`.

Không gộp các trường hợp này thành một lỗi “version conflict” chung mà mất thông tin để client xử lý.

## 4. `412 Precondition Failed` và các status dễ nhầm

| Status | Ý nghĩa | Client nên hiểu |
| --- | --- | --- |
| `200 OK` | Request thành công và có representation | Cập nhật thành công; đọc ETag mới nếu có |
| `204 No Content` | Request thành công, không có body | Cập nhật thành công; kiểm tra ETag response nếu server trả |
| `304 Not Modified` | GET/HEAD conditional cache validator cho biết representation chưa đổi | Dùng cached body; không phải update conflict |
| `400 Bad Request` | Request/header malformed | Sửa request construction |
| `401 Unauthorized` | Authentication thiếu/sai | Xử lý credentials |
| `403 Forbidden` | Caller không có quyền | Không retry để vượt quyền |
| `404 Not Found` | Resource không tồn tại hoặc không lộ ra theo policy | Xử lý missing resource |
| `409 Conflict` | Xung đột theo quy tắc nghiệp vụ/resource state | Giải quyết domain conflict |
| `412 Precondition Failed` | Một precondition như If-Match không thỏa | Đọc lại/rebase; request không được thực hiện theo điều kiện đó |
| `428 Precondition Required` | Server yêu cầu conditional request nhưng client chưa gửi | Đọc ETag và gửi precondition |
| `429 Too Many Requests` | Rate limit | Backoff theo policy, không sửa ETag |
| `5xx` | Lỗi server/gateway | Có thể retry theo method/idempotency và deadline |

### 4.1. `412` khác `409`

`412` có ý nghĩa ở **HTTP precondition layer**: server đã đánh giá `If-Match` và điều kiện không đúng. `409` là **conflict ở cấp ứng dụng/nghiệp vụ**, ví dụ đơn hàng không thể chuyển từ `SHIPPED` về `PENDING` dù client đã có ETag mới nhất.

Một thao tác có thể gặp cả hai loại:

- ETag cũ ⇒ `412`, trước khi business update.
- ETag đúng nhưng state machine cấm thao tác ⇒ `409`.

Server phải áp dụng đúng thứ tự đánh giá: các kiểm tra request thông thường (authentication, authorization, resource visibility và lỗi mà request vốn sẽ gặp) được thực hiện theo RFC; sau đó preconditions được đánh giá theo thứ tự `If-Match`/các conditional headers. Đừng dùng `412` để tiết lộ resource tồn tại cho caller chưa được phép xem.

### 4.2. `428 Precondition Required`

[RFC 6585 `3`](https://www.rfc-editor.org/rfc/rfc6585#section-3) định nghĩa `428` khi server yêu cầu request phải conditional. Ví dụ API muốn mọi `PUT`/`PATCH`/`DELETE` có ETag hiện hành:

~~~http
PUT /orders/ORD-682 HTTP/1.1
Content-Type: application/json

{"status":"APPROVED"}
~~~

Response:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Precondition required","status":428}
~~~

Client phải GET resource, nhận ETag và thử lại thao tác theo flow có xác nhận. `428` không tự cung cấp ETag mới; server có thể kèm thông tin hướng dẫn nhưng không nên yêu cầu client đoán version.

### 4.3. `304` là chuyện cache, không phải concurrency update

~~~http
GET /orders/ORD-682 HTTP/1.1
If-None-Match: "order-v7"
~~~

Nếu representation vẫn phù hợp validator, server có thể trả `304 Not Modified` để client dùng cached body. `If-None-Match` dùng weak comparison trong semantics của nó; `If-Match` dùng strong comparison để bảo vệ write. Đừng xử lý `304` như `412` hoặc coi `If-None-Match` là cách thay thế `If-Match` cho PUT.

## 5. `If-Match` trong vòng đời GET → UPDATE

Một client cần giữ cặp dữ liệu:

~~~text
Resource URI:  https://orders.example/api/orders/ORD-682
Representation: {"id":"ORD-682","status":"PENDING"}
Validator:     ETag: "order-v7"
~~~

Khi người dùng xác nhận đổi trạng thái, client gửi đúng target resource cùng validator:

~~~http
PUT /api/orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/json

{"status":"APPROVED"}
~~~

### 5.1. Không dùng ETag từ resource khác

Không lấy `ETag` của `GET /orders/ORD-682` rồi gửi cho `PUT /orders/ORD-683`; tag thuộc target resource/selected representation cụ thể. API có thể thiết kế aggregate/version tokens riêng, nhưng contract phải nói rõ. Client không tự giả định hai resources dùng cùng version namespace.

### 5.2. Không bỏ tag khi redirect

Redirect có thể đổi target origin/path. Không tự follow write requests; nếu API cần redirect, phải xác định semantics và credential/precondition scope cho target mới. Một `If-Match` hợp lệ với Orders không tự có ý nghĩa cho URL storage hoặc service khác.

### 5.3. ETag mới phải được lưu sau thành công

Nếu server trả `ETag: "order-v8"` sau PUT/204, client nên cập nhật local state với tag mới. Nếu client tiếp tục dùng `"order-v7"` cho lần cập nhật sau, request có thể bị `412` ngay cả khi lần cập nhật trước của chính client đã thành công.

Khi response bị mất sau khi server commit, client có thể không biết tag mới. Đây là một **ambiguous outcome**; cần GET lại resource hoặc dùng idempotency/request ID theo API contract, không tự suy ra cập nhật đã thất bại.

## 6. Conditional headers liên quan và khi nào dùng

| Header | Mục đích | Comparison/behavior |
| --- | --- | --- |
| `ETag` | Server trả validator | Strong hoặc weak |
| `If-Match` | Thực hiện method khi current representation khớp tag | Strong comparison; mismatch ⇒ 412 |
| `If-None-Match` | Chỉ thực hiện khi không có tag khớp; thường cache revalidation hoặc create-if-absent | Weak comparison; GET/HEAD match ⇒ 304, method khác ⇒ 412 |
| `Last-Modified` | Timestamp validator | HTTP-date, độ phân giải thường chỉ giây |
| `If-Unmodified-Since` | Thực hiện khi representation chưa thay đổi từ thời điểm chỉ định | Date precondition, có thể kém chính xác |
| `If-Modified-Since` | Cache revalidation theo thời gian | GET/HEAD match ⇒ 304 |
| `If-Range` | Chỉ trả range nếu validator còn phù hợp | Không match thường trả full representation |

### 6.1. `If-Unmodified-Since` không tốt bằng strong ETag cho concurrency chính xác

~~~http
If-Unmodified-Since: Fri, 11 Dec 2026 10:00:00 GMT
~~~

Ngày HTTP thường có độ phân giải một giây; hai updates trong cùng giây có thể không được phân biệt. Clock skew/time normalization cũng là yếu tố. Với APIs cần bảo vệ lost update, ưu tiên **strong ETag + If-Match**. `If-Unmodified-Since` có thể là fallback khi không có entity tag theo RFC semantics, nhưng không nên trộn nhiều validators mà không hiểu thứ tự đánh giá.

### 6.2. `If-None-Match: *` cho create-if-absent

~~~http
PUT /documents/INV-682 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"title":"Invoice"}
~~~

Đây là mẫu **chỉ tạo khi resource chưa tồn tại**, tránh ghi đè resource hiện có trong một số API. Nếu resource đã tồn tại, method không được thực hiện và response thường là `412`. Đây khác với `If-Match: *` (chỉ khi resource đang tồn tại). Hai wildcard phục vụ điều kiện ngược nhau.

## 7. Representation và ETag: các điểm cần cẩn thận

ETag là validator của **selected representation**, không phải một field version tự động có trong mọi database. Các yếu tố như `Accept`, `Accept-Language`, content coding và projection có thể tạo representations khác nhau.

### 7.1. Content negotiation và `Vary`

Server có thể trả:

~~~http
GET /orders/ORD-682
Accept: application/json
Accept-Language: vi
~~~

và một client khác yêu cầu tiếng Anh:

~~~http
GET /orders/ORD-682
Accept: application/json
Accept-Language: en
~~~

Nếu bytes representation khác nhau, strong ETag nên phân biệt các representations theo semantics. `Vary: Accept-Language` hoặc các dimensions phù hợp giúp caches biết request headers nào ảnh hưởng representation. Với update concurrency, server cần ánh xạ ETag được phát cho representation cụ thể về **revision của resource** một cách nhất quán; không để việc đổi language/format làm mất khả năng kiểm soát version.

### 7.2. ETag dạng hash và ETag dạng revision

**Hash representation**:

~~~text
ETag = '"' + SHA-256(representation bytes) + '"'
~~~

Ưu điểm: strong validator tự nhiên nếu tính trên chính bytes representation. Nhược điểm: cần đọc/hash toàn representation, mỗi variant có tag khác nhau, và không trực tiếp là DB version nếu representation không chứa mọi fields ảnh hưởng write.

**Revision/version token**:

~~~text
ETag = '"' + opaque-resource-revision + '"'
~~~

Ưu điểm: dễ ánh xạ sang compare-and-swap trong database. Điều kiện: revision phải thay đổi theo mọi mutation làm thay đổi representation và tag phải được tạo nhất quán với variant semantics. Nếu representation bytes khác nhau do locale/projection, server cần định nghĩa strong validator phù hợp hoặc tách update version token theo API contract.

### 7.3. Đừng parse ETag thành integer ở client

Client không nên tự bóc chuỗi:

~~~java
long version = Long.parseLong(etag.replace("\"", ""));
String next = "\"" + (version + 1) + "\"";
~~~

Client không sở hữu version sequence; server có thể đổi sang hash, UUID, composite revision hoặc opaque format khác. **Lưu nguyên header value và gửi lại**, không strip quotes/weak prefix, không tự tăng.

## 8. Client flow: giữ representation cùng validator

Client cần quản lý một snapshot như một đơn vị:

~~~java
record VersionedOrder(
        OrderDto value,
        String etag) {}
~~~

Không lưu body và ETag ở hai cache entries độc lập có thể bị cập nhật lệch nhau. Nếu body là `v7` nhưng tag đã bị thay bằng `v8` của một request khác, client có thể ghi bản cũ với precondition mới — vô tình hợp thức hóa lost update.

### 8.1. Lấy snapshot và kiểm ETag

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;

record OrderDto(String id, String status, String note) {}

VersionedOrder loadOrder(
        HttpClient http, URI orderUri)
        throws Exception {

    HttpRequest request = HttpRequest.newBuilder(orderUri)
            .header("Accept", "application/json")
            .GET()
            .build();

    HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "GET order failed: " + response.statusCode());
    }

    List<String> tags = response.headers().allValues("ETag");
    if (tags.size() != 1) {
        throw new IllegalStateException(
                "Expected exactly one ETag");
    }
    String etag = tags.get(0);
    if (etag.startsWith("W/")) {
        throw new IllegalStateException(
                "Strong ETag required for If-Match updates");
    }

    OrderDto order = parseOrder(response.body());
    return new VersionedOrder(order, etag);
}
~~~

`parseOrder` là JSON decoder của ứng dụng (ví dụ Jackson); không nên tự viết parser. Đoạn kiểm tra `W/` chỉ xác định dạng weak prefix sau khi HTTP stack đã parse header; ETag vẫn được giữ **nguyên văn** và không bóc quotes. Production cần giới hạn response size và timeouts theo API contract.

### 8.2. Cập nhật với ETag đã đọc

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

record UpdateOrder(String status, String note) {}

HttpResponse<String> updateOrder(
        HttpClient http,
        URI orderUri,
        VersionedOrder snapshot,
        UpdateOrder change) throws Exception {

    String json = serialize(change);
    HttpRequest request = HttpRequest.newBuilder(orderUri)
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("If-Match", snapshot.etag())
            .PUT(HttpRequest.BodyPublishers.ofString(
                    json, StandardCharsets.UTF_8))
            .build();

    return http.send(
            request, HttpResponse.BodyHandlers.ofString());
}
~~~

Caller phân nhánh rõ:

~~~java
HttpResponse<String> response =
        updateOrder(http, orderUri, snapshot, change);

if (response.statusCode() == 412) {
    // Snapshot đã cũ. GET lại và xử lý conflict.
} else if (response.statusCode() == 200
        || response.statusCode() == 204) {
    // Thành công. Lưu ETag mới nếu response cung cấp.
} else {
    // Authentication, validation, business conflict,
    // rate limit hoặc lỗi server: xử lý theo status/contract.
}
~~~

JDK `HttpClient.send` không tự ném exception chỉ vì status là `412`; nó trả một `HttpResponse`. Client phải **đọc status code** thay vì coi mọi HTTP response là thành công. Cũng không coi một network exception đồng nghĩa server chưa commit.

### 8.3. Lưu ETag mới theo response thành công

Sau `200` hoặc `204`, response có thể chứa:

~~~http
ETag: "order-v8"
~~~

Nếu server trả ETag mới, client nên cập nhật local state với tag đó. Nếu server không gửi ETag mới, client có thể GET lại trước khi thực hiện update tiếp theo; không tự tăng token cũ. Với `204` không có representation body, response ETag vẫn có thể cung cấp validator mới theo API contract.

## 9. Spring RestClient: GET ETag và PUT If-Match

`RestClient` có thể trả `ResponseEntity<T>` để client nhận cả body và headers:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

record OrderDto(String id, String status, String note) {}
record UpdateOrder(String status, String note) {}
record VersionedOrder(OrderDto value, String etag) {}

public final class OrdersGateway {
    private final RestClient client;

    public OrdersGateway(RestClient client) {
        this.client = client;
    }

    public VersionedOrder get(String id) {
        ResponseEntity<OrderDto> response = client.get()
                .uri("/api/orders/{id}", id)
                .retrieve()
                .toEntity(OrderDto.class);

        if (response.getStatusCode().value() != 200) {
            throw new IllegalStateException("Unexpected GET status");
        }
        String etag = response.getHeaders().getETag();
        if (etag == null || etag.startsWith("W/")) {
            throw new IllegalStateException(
                    "Strong ETag required");
        }
        return new VersionedOrder(response.getBody(), etag);
    }

    public ResponseEntity<Void> update(
            String id, VersionedOrder snapshot,
            UpdateOrder change) {
        return client.put()
                .uri("/api/orders/{id}", id)
                .header("If-Match", snapshot.etag())
                .body(change)
                .retrieve()
                .toBodilessEntity();
    }
}
~~~

Mẫu này giả định Spring có JSON message converter phù hợp. `retrieve()` mặc định chuyển các status 4xx/5xx thành exception; do đó `412` thường xuất hiện dưới dạng `HttpClientErrorException.PreconditionFailed` (hoặc lớp status exception tương ứng), và caller cần bắt đúng loại để xử lý conflict.

### 9.1. Bắt riêng 412, không coi là lỗi transport

~~~java
import org.springframework.web.client.HttpClientErrorException;

try {
    gateway.update(id, snapshot, change);
} catch (HttpClientErrorException.PreconditionFailed conflict) {
    // Không retry cùng snapshot.
    // GET bản mới, tạo diff hoặc yêu cầu người dùng giải quyết.
}
~~~

Nếu cần đọc response body/problem details, dùng exception response body hoặc một flow `exchange` có kiểm soát. Không log toàn bộ body nếu nó có dữ liệu nhạy cảm.

### 9.2. Dùng `exchange()` khi muốn kiểm status tường minh

~~~java
return client.put()
        .uri("/api/orders/{id}", id)
        .header("If-Match", snapshot.etag())
        .body(change)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            if (status == 412) {
                return UpdateOutcome.preconditionFailed();
            }
            if (status == 200 || status == 204) {
                return UpdateOutcome.updated(
                        response.getHeaders().getETag());
            }
            throw new IllegalStateException(
                    "Unexpected update status " + status);
        });
~~~

`UpdateOutcome` là kiểu kết quả do ứng dụng định nghĩa. Với `exchange()`, Spring không tự áp dụng default status handlers; callback phải xử lý status/body và **không trả response stream ra ngoài callback** nếu vòng đời response đã kết thúc. Đảm bảo response được consume/close theo API.

## 10. Spring WebClient: conditional update theo reactive flow

Với `WebClient`, lấy body và ETag từ cùng response:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import org.springframework.http.ResponseEntity;

record VersionedOrder(OrderDto value, String etag) {}

Mono<VersionedOrder> getOrder(
        WebClient client, String id) {
    return client.get()
            .uri("/api/orders/{id}", id)
            .retrieve()
            .toEntity(OrderDto.class)
            .map(entity -> {
                String etag = entity.getHeaders().getETag();
                if (etag == null || etag.startsWith("W/")) {
                    throw new IllegalStateException(
                            "Strong ETag required");
                }
                return new VersionedOrder(
                        entity.getBody(), etag);
            });
}
~~~

Gửi update:

~~~java
Mono<ResponseEntity<Void>> updateOrder(
        WebClient client,
        String id,
        VersionedOrder snapshot,
        UpdateOrder change) {

    return client.put()
            .uri("/api/orders/{id}", id)
            .header("If-Match", snapshot.etag())
            .bodyValue(change)
            .retrieve()
            .toBodilessEntity();
}
~~~

Trả về `ResponseEntity<Void>` để caller có thể đọc `ETag` mới từ response headers sau khi PUT thành công. Nếu chỉ trả `Mono<Void>`, client làm mất validator cần cho lần cập nhật tiếp theo.

Nếu `If-Match` mismatch, `retrieve()` phát lỗi reactive tương ứng `WebClientResponseException.PreconditionFailed`. Caller dùng `onErrorResume` hoặc xử lý ở service layer để đưa ra **conflict outcome**; không map `412` thành empty success.

### 10.1. Xử lý 412 mà vẫn giữ lỗi rõ nghĩa

~~~java
return updateOrder(client, id, snapshot, change)
        .thenReturn(UpdateResult.updated())
        .onErrorResume(
                WebClientResponseException.PreconditionFailed.class,
                error -> Mono.just(
                        UpdateResult.conflict()));
~~~

`UpdateResult` là kiểu nghiệp vụ do ứng dụng định nghĩa. Nếu cần chi tiết lỗi, có thể parse `application/problem+json` từ exception body, nhưng đừng tự động áp dụng thay đổi người dùng lên phiên bản mới mà chưa có merge policy.

### 10.2. Tránh mutable ETag trong singleton

Không lưu ETag hiện tại vào một field mutable:

~~~java
// ANTI-PATTERN: nhiều requests/tenants có thể ghi đè token của nhau.
private String currentOrderEtag;
~~~

Giữ validator trong `VersionedOrder` gắn với resource ID, tenant/principal và snapshot cụ thể. Khi cache snapshot, key phải gồm đúng tenant/resource/representation dimensions; không dùng một biến ETag toàn cục cho mọi orders.

## 11. Server side: kiểm tra và ghi phải nguyên tử

`If-Match` chỉ có tác dụng nếu **server thực sự enforce precondition**. Một implementation sai:

~~~java
Order order = repository.findById(id).orElseThrow();
if (requestEtag.equals(etagOf(order))) {
    // Khoảng trống TOCTOU: một transaction khác có thể cập nhật ở đây.
    order.setStatus(newStatus);
    repository.save(order);
}
~~~

Hai requests có thể cùng đọc version 7, cùng so khớp `"v7"` rồi cả hai cùng ghi. Kiểm tra ở application layer nhưng update database không có version condition vẫn còn race.

### 11.1. SQL compare-and-swap

Giả sử `ETag` mạnh ánh xạ tới version number của Orders row. Một update nguyên tử:

~~~sql
UPDATE orders
SET status = :new_status,
    note = :new_note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

Kết quả:

| Rows updated | Ý nghĩa | HTTP response |
| ---: | --- | --- |
| 1 | Đúng resource, đúng tenant và version còn hiện hành | Success; phát ETag của version mới |
| 0 | Có thể không tồn tại/không được nhìn thấy, hoặc version đã đổi | Phân biệt theo authorization/resource visibility; stale precondition ⇒ 412 |

Điểm quan trọng là **điều kiện version nằm trong chính câu UPDATE**. Database thực hiện so sánh và mutation theo một thao tác nguyên tử. Không SELECT version rồi UPDATE không điều kiện.

### 11.2. Phân biệt 404 và 412 mà không rò rỉ resource

Khi câu UPDATE ảnh hưởng zero rows, server không nên luôn trả `412` vì điều đó có thể tiết lộ một resource của tenant khác tồn tại. Trong transaction/authorization model:

1. Xác thực principal và xác định tenant/scope.
2. Kiểm tra target có visible/accessible theo policy hay không.
3. Nếu không visible, trả response như `404`/`403` theo API contract.
4. Nếu resource được phép xem nhưng version khác, trả `412`.
5. Nếu update thành công, trả success và ETag mới.

Một hệ thống có thể dùng stored procedure/locking/transaction để thực hiện đầy đủ trong cùng ranh giới. **Không bỏ tenant condition khỏi SQL** chỉ để đơn giản hóa phân biệt trạng thái.

### 11.3. Tạo ETag từ revision

Ví dụ server có thể map revision:

~~~java
String etagFor(long version) {
    return "\"order-v" + version + "\"";
}
~~~

Đây là một cách minh họa đơn giản; production nên coi giá trị opaque và bảo đảm mọi mutation ảnh hưởng selected representation đều tăng version. Nếu dùng multi-tenant/variant/resource identifiers, tag có thể cần thêm opaque components hoặc được ký để tránh nhầm revision giữa các resources. **Không dùng ETag để cấp quyền** dù nó có chứa HMAC.

### 11.4. Trả ETag mới sau commit

Luồng server đúng:

~~~text
Parse request + validate body
    ↓
Authenticate + authorize resource
    ↓
Resolve If-Match validator
    ↓
Atomic UPDATE ... WHERE version = expected
    ↓
Commit transaction
    ↓
Generate ETag for committed representation
    ↓
Return 200/204 + ETag
~~~

Không phát `ETag: "v8"` trước khi transaction commit thành công. Nếu transaction rollback, client không được nhận một validator cho state chưa tồn tại.

## 12. Spring/JPA optimistic locking và mapping sang HTTP

JPA có thể dùng `@Version` để bảo vệ update:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
class OrderEntity {
    @Id
    private String id;

    private String tenantId;
    private String status;
    private String note;

    @Version
    private long version;
}
~~~

Khi hai transactions cùng load version 7, cả hai cùng cố update; ORM tạo câu lệnh có version predicate. Một transaction thắng và version tăng; transaction còn lại gặp optimistic locking failure khi flush/commit.

### 12.1. Kết nối If-Match với JPA version

Service transaction có thể:

1. Load order trong tenant scope đã authorize.
2. Tạo current strong ETag từ entity version/selected representation.
3. So `If-Match` theo semantics strong comparison.
4. Nếu không match, trả `412` và không mutate.
5. Nếu match, apply domain change và flush để JPA dùng `@Version`.
6. Nếu một transaction khác thắng trong lúc xử lý, bắt optimistic locking exception, rollback và map conflict theo API contract.
7. Sau commit thành công, tạo ETag mới.

**Không chỉ so ETag trong Java rồi bỏ qua `@Version`/DB predicate**. So sánh ở đầu transaction không ngăn một transaction khác cập nhật sau đó. ORM/database optimistic locking là lớp nguyên tử cuối.

### 12.2. Mapping exception đúng nghĩa

- Request có `If-Match` và version không còn khớp ⇒ `412 Precondition Failed`.
- Không có `If-Match` trong API bắt buộc precondition ⇒ `428 Precondition Required`.
- Xung đột nghiệp vụ dù version còn mới ⇒ `409 Conflict`.
- Không được quyền truy cập ⇒ `403` hoặc `404` theo anti-enumeration policy.
- Unique constraint/business invariant conflict không phải lúc nào cũng là stale ETag; không map mọi `DataIntegrityViolationException` thành 412.

ORM exception có thể xuất hiện tại flush hoặc commit. Exception handler phải nằm ngoài transaction đã rollback; không bắt exception rồi tiếp tục dùng persistence context ở trạng thái không nhất quán.

## 13. Thứ tự đánh giá preconditions theo HTTP

RFC 9110 `13.2.2` định nghĩa thứ tự đánh giá khi request có nhiều conditional headers. Một số quy tắc quan trọng:

1. `If-Match` được xét trước.
2. `If-Unmodified-Since` chỉ được xét nếu không có `If-Match`.
3. `If-None-Match` được xét sau các điều kiện trước đó.
4. `If-Modified-Since` chỉ có ý nghĩa cho GET/HEAD khi không có `If-None-Match`.
5. `If-Range` áp dụng cho conditional range requests.

Với API optimistic update, nên giữ contract **đơn giản: một strong ETag trong If-Match**. Tránh tự tạo một thuật toán so sánh ngày/tag riêng ở từng controller.

### 13.1. `If-Match` thắng `If-Unmodified-Since`

Một request có thể mang cả hai:

~~~http
PUT /orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
If-Unmodified-Since: Fri, 11 Dec 2026 10:00:00 GMT
~~~

Khi `If-Match` hiện diện, `If-Unmodified-Since` không được dùng để thay thế hoặc phủ định kết quả của nó. Đừng viết server code tự kiểm cả hai bằng phép AND nếu semantics không phù hợp RFC.

### 13.2. Kiểm tra thông thường trước preconditions

Preconditions không phải cách bỏ qua validation/authentication. Server trước hết xác định request có hợp lệ và caller có quyền thực hiện trên target hay không. Nếu request vốn sẽ bị từ chối vì lỗi khác ngoài thành công/412, server xử lý lỗi đó theo semantics bình thường; precondition không được dùng để thay thế status phù hợp hoặc tiết lộ thông tin resource.

Ví dụ:

- Body JSON malformed ⇒ `400` theo contract, dù If-Match stale.
- Caller không có quyền ⇒ `403`/`404` theo policy, không trả 412 để tiết lộ ETag.
- Request hợp lệ, resource visible, If-Match không match ⇒ `412`.

### 13.3. `If-Match` với PUT, PATCH và DELETE

~~~http
PATCH /orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"note":"Khách xác nhận"}
~~~

~~~http
DELETE /orders/ORD-682 HTTP/1.1
If-Match: "order-v7"
~~~

Điều kiện version giúp ngăn PATCH một snapshot cũ hoặc DELETE resource đã được cập nhật bởi client khác. Server phải áp dụng precondition cho **đúng target resource** và transaction delete/update nguyên tử.

### 13.4. If-Match và các side effects ngoài database

Nếu update Order còn gửi message tới broker hoặc gọi Payment:

- Thực hiện compare-and-swap và commit resource state trước khi công bố event.
- Dùng transactional outbox hoặc cơ chế phát sự kiện sau commit để tránh event được gửi dù transaction rollback.
- Nếu side effect bên ngoài không nằm trong cùng transaction, cần idempotency/deduplication và saga/compensation khi thích hợp.
- Không gọi Payment trước khi biết update If-Match đã thắng; nếu DB trả 412 sau đó, payment side effect có thể đã xảy ra.

Conditional request ngăn lost update trên resource được bảo vệ; nó **không tự tạo transaction phân tán** cho toàn bộ hệ thống.

## 14. Client nhận 412: đọc lại, merge hoặc yêu cầu người dùng

Một response `412` không phải lỗi mạng tạm thời. Nó báo rằng **snapshot của client không còn là cơ sở cập nhật hiện hành**. Client cần quyết định theo nghiệp vụ.

### 14.1. Conflict resolution flow

~~~mermaid
flowchart TD
    A["PUT/PATCH/DELETE + If-Match ETag(v)"] --> B{"HTTP response"}
    B -->|2xx| C["Lưu kết quả + ETag mới"]
    B -->|412| D["GET latest representation + ETag"]
    B -->|428| E["Thiếu precondition: GET + tạo If-Match"]
    B -->|409| F["Domain conflict: xử lý nghiệp vụ"]
    D --> G{"Có merge policy an toàn?"}
    G -->|Có| H["Rebase intent lên latest snapshot"]
    H --> I["Gửi update với ETag mới\nbounded retry"]
    G -->|Không| J["Hiển thị diff / yêu cầu user chọn"]
    E --> I
~~~

### 14.2. Đừng gửi lại cùng request với cùng ETag

Ví dụ:

~~~http
PUT /orders/ORD-682
If-Match: "order-v7"
~~~

Server đã ở `v8`. Gửi lại cùng request sẽ tiếp tục nhận `412`. Một retry loop không đổi snapshot không thể làm điều kiện cũ trở thành đúng. Nó chỉ tăng tải và có thể tạo vòng lặp lỗi.

### 14.3. Rebase intent, không replay nguyên body cũ

Giả sử Client A sửa `note`, Client B đổi `status`. Nếu domain xác nhận hai fields độc lập và B không làm thay đổi invariant liên quan, server/client có thể merge:

~~~text
Snapshot v7:
  status = PENDING
  note   = "Chờ xác nhận"

Client A intent:
  note = "Khách đã gọi"

Latest v8 sau Client B:
  status = APPROVED
  note   = "Chờ xác nhận"

Rebased result:
  status = APPROVED  (giữ thay đổi mới nhất)
  note   = "Khách đã gọi" (áp dụng intent A)
~~~

Client A GET `v8`, merge theo quy tắc domain rồi gửi body mới với `If-Match: "v8"`. Không phải mọi fields đều có thể merge: hai thay đổi cùng `status`, tài khoản/số dư, inventory quantity hoặc approval state có thể cần người dùng/quy trình nghiệp vụ quyết định.

### 14.4. Retry có giới hạn sau khi rebase

Nếu domain có merge tự động:

- Tối đa một số attempts nhỏ theo API/SLA.
- Mỗi attempt phải dùng **ETag mới nhất** vừa đọc.
- Có total deadline và backoff/jitter nếu contention cao.
- Nếu tiếp tục `412`, dừng và trả conflict cho caller.
- Không dùng rebase để bỏ qua validation hoặc state machine.

Đừng tự động “GET latest rồi apply body cũ” với mọi loại resource; hành vi đó có thể ghi đè lại thay đổi mà `If-Match` vừa phát hiện.

## 15. `If-Match` không thay thế idempotency

Optimistic concurrency và idempotency giải quyết hai câu hỏi khác nhau:

| Cơ chế | Câu hỏi |
| --- | --- |
| `If-Match` | Resource còn đúng phiên bản tôi đã đọc không? |
| Idempotency key (API-specific) | Đây có phải cùng một logical operation đã được xử lý trước đó không? |
| HTTP method idempotency | Lặp cùng request semantics có tạo thêm tác dụng phụ theo HTTP contract không? |

### 15.1. Ambiguous outcome sau timeout

Client gửi:

~~~http
PUT /orders/ORD-682
If-Match: "v7"
~~~

Server commit thành `v8`, nhưng response bị mất trên mạng. Client timeout và không biết:

- Server chưa nhận request.
- Server nhận nhưng chưa commit.
- Server đã commit rồi nhưng response không tới.

Nếu client gửi lại cùng `If-Match: "v7"`, server có thể trả `412` vì update trước của chính client đã làm version đổi. **412 ở lần retry không nhất thiết có nghĩa request ban đầu chưa thành công**.

### 15.2. Giải quyết kết quả không rõ

1. GET resource mới từ origin/revalidate cache.
2. So sánh state hiện tại với intended change và operation metadata.
3. Nếu state đúng như mong muốn, kết luận logical operation đã đạt mục tiêu theo business contract.
4. Nếu state khác, xử lý conflict/compensation hoặc hỏi caller.
5. Nếu API hỗ trợ idempotency key, gửi cùng key cho **cùng một logical operation** theo contract; server lưu kết quả và chống xử lý lặp.

Idempotency key phải có scope, retention, request fingerprint và behavior khi key được tái sử dụng với body khác. Đây là contract API riêng; không giả định header tự động được mọi server hỗ trợ.

### 15.3. PUT idempotent nhưng conditional retry vẫn có thể trả 412

HTTP định nghĩa `PUT` là idempotent về intended effect. Tuy nhiên response của lần gửi thứ hai có thể khác lần đầu vì precondition đã đổi sau lần đầu thành công. **Idempotent không đồng nghĩa cùng status code cho mọi lần lặp**, cũng không thay thế cơ chế xác định kết quả logical operation.

## 16. Cache revalidation và optimistic concurrency: hai mục tiêu khác nhau

`ETag` được dùng trong cả cache validation và update concurrency, nhưng **conditional header quyết định semantics**:

| Use case | Request header | Kết quả khi validator match |
| --- | --- | --- |
| Cache GET body | `If-None-Match` | `304 Not Modified`; dùng body đã cache |
| Conditional update | `If-Match` | Method được thực hiện nếu strong match |
| Create-if-absent | `If-None-Match: *` | Chỉ tạo khi resource chưa tồn tại |
| Conditional range | `If-Range` | Trả range nếu validator còn phù hợp, nếu không thường trả full body |

### 16.1. `Cache-Control: no-cache` khi đọc lại sau 412

Nếu client có cache hoặc đi qua intermediary, GET sau `412` cần đảm bảo nó không dùng một representation stale mà không revalidate. Có thể gửi:

~~~http
GET /orders/ORD-682 HTTP/1.1
Cache-Control: no-cache
Accept: application/json
~~~

`no-cache` yêu cầu cache phải revalidate trước khi reuse response đã lưu; nó **không** có nghĩa “không được lưu cache”. `no-store` có semantics khác, ngăn lưu request/response theo cache directives. API dữ liệu nhạy cảm có thể đặt `Cache-Control: private, no-store`; API cho phép cache private có thể dùng validators phù hợp. Chọn theo data sensitivity và architecture.

### 16.2. Cache stale không được trở thành ETag cho write

Nếu cache trả representation `v7` mà origin đã ở `v8`, một `If-Match: "v7"` sẽ bị origin từ chối 412 — đó là hành vi an toàn. Client không được bỏ `If-Match` để “cập nhật cho xong”. Hãy revalidate/GET mới và xử lý merge.

### 16.3. `Vary`, private data và ETag

Representation theo user/tenant có thể khác nhau. Nếu cache không phân tách đúng theo request dimensions, một user có thể nhận body/ETag của user khác. Với response phụ thuộc authorization/cookies:

- Chọn `Cache-Control: private` hoặc `no-store` theo threat model.
- Thiết kế `Vary` đúng khi request headers ảnh hưởng representation; không dùng `Vary: Cookie` bừa bãi nếu tạo cardinality/behavior khó quản lý.
- Không coi ETag là permission boundary; server vẫn authorize mọi GET/PUT.
- Không để shared cache phục vụ private representation của tenant này cho tenant khác.

## 17. Cookie, CSRF và CORS: đừng nhầm với If-Match

Cookie là thông tin trạng thái/credential mà browser có thể tự gửi theo domain/path/SameSite rules. ETag là representation validator. Hai thứ có thể xuất hiện trong cùng request nhưng **không thay thế nhau**.

### 17.1. Cookie không phải version token

~~~http
Cookie: SESSION=...
If-Match: "order-v7"
~~~

Cookie giúp server nhận diện session theo authentication model; `If-Match` bảo vệ resource khỏi update dựa trên snapshot cũ. Không lưu ETag vào session cookie rồi nghĩ server đã tự enforce optimistic concurrency. Ngược lại, biết ETag không chứng minh caller sở hữu session.

### 17.2. If-Match không phải CSRF protection

Nếu browser tự gửi session cookie cho một state-changing request, CSRF threat model vẫn cần được xử lý bằng:

- SameSite cookie policy phù hợp.
- CSRF token/Origin validation theo architecture.
- CORS configuration chính xác.
- Authentication/authorization và kiểm tra content type/request shape.

`If-Match` có thể là một precondition bổ sung, nhưng attacker có thể GET ETag trong một số tình huống hoặc lợi dụng một endpoint không kiểm tra token. **Không dùng ETag thay CSRF token**.

### 17.3. Browser JavaScript cần đọc ETag và gửi If-Match

Nếu browser app gọi API khác origin:

~~~http
Access-Control-Expose-Headers: ETag
Access-Control-Allow-Headers: If-Match, Content-Type
~~~

Server cần expose `ETag` để JavaScript đọc response header và allow request header `If-Match` trong CORS preflight. Các headers trên là cấu hình minh họa; origin allowlist, credentials mode, methods và preflight response phải khớp security policy. Không dùng `Access-Control-Allow-Origin: *` cùng credentials.

## 18. Observability: theo dõi conflict mà không biến thành retry storm

Một hệ thống có `412` tăng có thể đang có nhiều users cùng sửa, UI giữ snapshot quá lâu, client quên cập nhật ETag sau success hoặc server phát ETag không ổn định.

### 18.1. Metrics cần có

| Metric | Labels gợi ý | Dùng để |
| --- | --- | --- |
| `http.client.precondition_failed` | dependency, operation, route template | Đo tỷ lệ stale updates |
| `http.client.precondition_required` | dependency, operation | Phát hiện client thiếu If-Match |
| `http.client.update.success` | dependency, operation | Tính tỷ lệ thành công |
| `http.client.update.conflict_resolution` | outcome=merged/manual/abandoned | Theo dõi UX và contention |
| `http.client.etag.missing` | dependency, operation | Phát hiện response không có validator |
| `http.client.etag.weak` | dependency, operation | Phát hiện API phát weak tag cho write |
| `http.client.update.ambiguous` | dependency, operation | Timeout/reset sau gửi request |
| `http.client.update.retry` | reason, attempt bucket | Phát hiện retry amplification |
| `http.client.update.latency` | dependency, operation | Quan sát độ trễ |

Không đưa raw ETag, resource ID, tenant ID hoặc user ID vào metric labels; cardinality cao và có thể lộ metadata. Dùng route template và dependency alias.

### 18.2. Structured log an toàn

~~~json
{
  "event": "conditional_update_rejected",
  "dependency": "orders",
  "operation": "updateOrder",
  "route": "/api/orders/{id}",
  "reason": "PRECONDITION_FAILED",
  "expectedValidatorPresent": true,
  "responseStatus": 412,
  "policyVersion": "orders-api-v3",
  "traceId": "trace-example-682"
}
~~~

Không log toàn bộ request body chứa PII hoặc raw cookies/auth tokens. Raw ETag thường không phải secret, nhưng không cần đưa vào log/metric nếu chỉ cần biết validator có tồn tại và có phải weak hay không.

### 18.3. Alert và điều tra

- Spike 412 sau deploy client ⇒ kiểm tra client có lưu ETag theo đúng body không.
- Spike 428 ⇒ có client path bỏ qua precondition hoặc API policy vừa thay đổi.
- 412 tăng ở một tenant/resource nóng ⇒ có thể contention thật; xem batching/locking/UX.
- Weak ETag tăng ⇒ kiểm tra representation negotiation/ETag generator.
- Update timeout tăng và sau đó 412 ⇒ có thể request trước đã commit nhưng response bị mất; phân tích ambiguous outcome.
- Nhiều 412 kèm retries tăng ⇒ chặn retry loop và sửa conflict resolution.

Không tự động nâng retry count để “giảm 412”; điều đó thường làm contention nặng hơn.

## 19. Parse entity-tags đúng cú pháp HTTP

Entity-tag không phải một chuỗi tự do có thể xử lý bằng `split(",")` hoặc `replace("\"", "")`. Cú pháp HTTP cho phép một số ký tự trong opaque tag mà parser đơn giản dễ hiểu sai; header list có thể chứa nhiều tags và wildcard.

### 19.1. Các dạng hợp lệ cần phân biệt

~~~http
If-Match: "v7"
If-Match: "v6", "v7", "v8"
If-Match: *
If-Match: W/"v7"
~~~

| Dạng | Cách hiểu |
| --- | --- |
| `"v7"` | Một strong entity-tag |
| `"v6", "v7"` | List; chỉ cần một tag strong-match |
| `*` | Resource có current representation |
| `W/"v7"` | Weak tag; không strong-match cho If-Match |
| Empty/malformed list | Reject theo HTTP parser/API validation |

### 19.2. Vì sao tự split comma có thể sai?

Opaque tag cho phép dấu phẩy trong quoted value theo grammar entity-tag. Vì vậy:

~~~http
ETag: "revision,blue"
~~~

không nên bị parser tự viết chia thành hai tags. HTTP framework/servlet container đã parse headers ở mức field values, nhưng application vẫn cần dùng API/parser hiểu entity-tag grammar để đánh giá condition; không lấy một string rồi dùng regex đơn giản.

### 19.3. Giữ nguyên quoted value

Client:

- Lưu ETag đúng như response header.
- Không tự thêm/bỏ dấu quotes.
- Không strip `W/`.
- Không decode percent-encoding hoặc parse opaque value thành version nếu contract không yêu cầu.
- Gửi cùng validator cho đúng target resource.

Server:

- So strong entity-tags theo RFC 9110.
- Weak tag không bao giờ strong-match.
- List semantics là OR.
- Wildcard semantics là existence.
- Malformed syntax không được diễn giải thành điều kiện yếu hơn.

## 20. Server algorithm tham chiếu cho PUT có If-Match

Một API cập nhật đơn hàng có thể dùng state machine:

~~~text
1. Parse request line, headers, content type and body
2. Authenticate principal
3. Resolve target resource within caller's tenant scope
4. Authorize operation on that resource
5. Validate domain command/body
6. Read and parse If-Match according to HTTP entity-tag grammar
7. If API requires it and header is absent -> 428
8. Evaluate strong comparison / wildcard existence
9. If precondition is false -> 412, no mutation
10. Apply mutation with atomic database version predicate
11. Commit
12. Build selected representation and strong ETag for new state
13. Return 200/204 with ETag
~~~

Các bước 8–10 phải được nối với một **atomic compare-and-swap**. Nếu server so ETag thành công ở bước 8 nhưng update ở bước 10 không kiểm version, một transaction khác vẫn có thể thay đổi resource giữa hai bước.

### 20.1. Ví dụ response khi cập nhật thành công

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v8"
Cache-Control: private, no-cache

{"id":"ORD-682","status":"APPROVED","version":8}
~~~

### 20.2. Ví dụ response khi stale precondition

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/stale-version",
  "title": "The resource has changed",
  "status": 412,
  "detail": "Fetch the current representation before updating."
}
~~~

Server có thể cung cấp current ETag/representation trong error response nếu policy cho phép và caller đã được authorize. Client vẫn nên xác nhận bằng GET khi cần dữ liệu đầy đủ; không mặc định mọi 412 đều có current ETag.

### 20.3. Header If-Match thiếu: 428 theo API contract

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/precondition-required",
  "title": "An If-Match header is required",
  "status": 428
}
~~~

`428` không có nghĩa client nên tự đặt `If-Match: *` để vượt qua. Client phải đọc representation và gửi validator cụ thể nếu mục tiêu là tránh lost update.

### 20.4. If-Match wildcard có ý nghĩa khác

~~~http
DELETE /orders/ORD-682 HTTP/1.1
If-Match: *
~~~

Điều kiện chỉ bảo đảm target resource có current representation tại thời điểm đánh giá. Nếu một client khác vừa thay đổi nội dung resource nhưng nó vẫn tồn tại, wildcard vẫn có thể match. Nếu nghiệp vụ cần chỉ xóa đúng revision đã đọc, phải dùng strong ETag cụ thể.

## 21. Kiểm thử concurrency: hai clients, một ETag

Unit test chỉ kiểm string header không chứng minh database update nguyên tử. Cần integration test dùng **server + database thực trong môi trường test** hoặc database container phù hợp, để hai requests thật cạnh tranh cùng một version.

### 21.1. Kịch bản hai clients cùng đọc

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Orders API + DB
    A->>S: GET /orders/ORD-682
    S-->>A: ETag "v7"
    B->>S: GET /orders/ORD-682
    S-->>B: ETag "v7"
    par Concurrent updates
        A->>S: PUT If-Match "v7" status=APPROVED
        B->>S: PUT If-Match "v7" status=CANCELLED
    end
    S-->>A: 200/204 + ETag "v8"
    S-->>B: 412 Precondition Failed
    Note over S: Chỉ một mutation commit
~~~

Thứ tự response A/B có thể đảo ngược. Điều cần assert:

- Cả hai GET ban đầu nhận cùng một strong ETag.
- Hai update cùng gửi đúng ETag đó.
- **Chính xác một** update thành công.
- **Chính xác một** update nhận `412`.
- Database version tăng đúng một lần.
- Final state là toàn bộ mutation của winner; không trộn fields từ loser.
- Không có side effect (event/payment) từ loser.

### 21.2. JUnit test logic precondition

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderPreconditionTest {
    @Test
    void sameVersionAllowsOneCompareAndSwap() {
        VersionedStore store = new VersionedStore(
                "ORD-682", "PENDING", 7);

        boolean first = store.compareAndSet(
                7, "APPROVED");
        boolean second = store.compareAndSet(
                7, "CANCELLED");

        assertTrue(first);
        assertFalse(second);
        assertEquals("APPROVED", store.status());
        assertEquals(8, store.version());
    }
}
~~~

`VersionedStore` là fake/in-memory model minh họa compare-and-swap; unit test này **không thay integration test** trên database/transaction thực. Nó giúp kiểm logic expected-version, không chứng minh SQL/JPA isolation hoặc mapping status code.

### 21.3. Integration test đồng thời bằng barrier

Pseudocode JUnit:

~~~java
var a = gateway.get("ORD-682");
var b = gateway.get("ORD-682");
assertEquals(a.etag(), b.etag());

var start = new CountDownLatch(1);
var pool = Executors.newFixedThreadPool(2);

var futureA = pool.submit(() -> {
    start.await();
    return gateway.update("ORD-682", a,
            new UpdateOrder("APPROVED", "A"));
});
var futureB = pool.submit(() -> {
    start.await();
    return gateway.update("ORD-682", b,
            new UpdateOrder("CANCELLED", "B"));
});

start.countDown();
var resultA = futureA.get();
var resultB = futureB.get();

assertEquals(1, countSuccess(resultA, resultB));
assertEquals(1, countPreconditionFailed(resultA, resultB));
assertEquals(8, repository.findVersion("ORD-682"));
~~~

Đây là **pseudocode**: `gateway.update` cần trả outcome giữ được cả 2xx và 412 thay vì throw mọi status; executor phải được `shutdown` trong `finally`/try-with-resources theo Java version; repository query đọc version sau khi cả futures hoàn thành. Test phải dùng barrier để hai clients bắt đầu gần đồng thời, không tuần tự gọi rồi giả định đã tạo contention.

### 21.4. Ma trận negative và boundary cases

| # | Tình huống | Expected |
| --- | --- | --- |
| 1 | GET trả strong ETag | Client giữ đúng raw tag |
| 2 | GET trả weak ETag, update yêu cầu If-Match | Client không gửi weak token như strong |
| 3 | If-Match đúng một strong tag | Update thành công |
| 4 | If-Match stale tag | 412, DB không đổi |
| 5 | If-Match list có một tag match | Condition đúng theo OR |
| 6 | If-Match list không tag nào match | 412 |
| 7 | If-Match weak tag | Không strong-match, 412 |
| 8 | If-Match wildcard, resource tồn tại | Điều kiện existence đạt |
| 9 | If-Match wildcard, resource không tồn tại | Điều kiện false; normal resource visibility semantics vẫn áp dụng |
| 10 | Thiếu If-Match khi API bắt buộc | 428 |
| 11 | If-Match malformed | 400 theo parser/API contract |
| 12 | If-Match đúng nhưng domain transition cấm | 409 |
| 13 | Caller không có quyền, tag đoán đúng | 403/404 theo policy, không leak ETag |
| 14 | Có If-Match + If-Unmodified-Since mâu thuẫn | If-Match được ưu tiên |
| 15 | PUT thành công, response có ETag mới | Client thay snapshot/tag cùng nhau |
| 16 | PUT commit nhưng response mất | Client GET/resolve ambiguous outcome |
| 17 | Retry cùng ETag sau commit | Có thể 412; không kết luận operation ban đầu fail |
| 18 | Hai clients update cùng tag đồng thời | Một success, một 412 |
| 19 | DELETE stale ETag | 412, resource vẫn tồn tại |
| 20 | PATCH stale ETag | 412, không mutation |
| 21 | GET If-None-Match đúng | 304, không phải 412 |
| 22 | Cache trả stale body/tag | Origin từ chối write, client revalidates |
| 23 | ETag thay đổi giữa language variants | Cache/representation semantics đúng |
| 24 | Client quên update ETag sau success | Test phát hiện update kế tiếp stale |
| 25 | Một update phát event rồi DB rollback | Không có external side effect sai |

### 21.5. Kiểm chứng tính nguyên tử trong database

Đừng chỉ assert HTTP statuses. Sau hai requests cạnh tranh, đọc trực tiếp trong transaction mới:

- Version tăng từ `7` lên `8`, không phải `9`.
- Chỉ một event/outbox row được ghi.
- Fields không bị ghi đè bởi loser.
- Audit log ghi rõ request nào commit và request nào bị precondition failure.
- Với tenant isolation, row của tenant khác không thể bị cập nhật nhờ đoán ID/ETag.

Nếu dùng JPA `@Version`, test phải chạy transaction commit thực; một test chỉ gọi method trong cùng persistence context có thể không kích hoạt optimistic lock cho tới flush/commit.

## 22. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| PUT/PATCH/DELETE không có version precondition | Lost update âm thầm | Strong ETag + If-Match hoặc cơ chế version tương đương |
| Gửi `If-Match` bằng weak ETag | Strong comparison không match | API phát strong validator cho update |
| Strip `W/` hoặc quotes trước khi gửi | Thay đổi semantics/opaque tag | Giữ raw ETag |
| Client tự parse ETag thành integer rồi tăng | Client giả định format/version sequence | Server tạo tag mới sau commit |
| Dùng `If-Match: *` thay version cụ thể | Chỉ kiểm tra resource tồn tại | Gửi tag cụ thể nhận từ GET |
| Tự `split(",")` entity-tag list | Parse sai quoted opaque values | HTTP parser/grammar-aware implementation |
| Gửi ETag của resource A cho resource B | Precondition sai target | Gắn snapshot/tag với resource URI và tenant |
| Lấy body từ cache v7 nhưng tag từ response v8 | Hợp thức hóa snapshot cũ | Lưu body và validator cùng một snapshot |
| Bỏ If-Match khi nhận 412 | Ghi đè mất cập nhật | GET latest, rebase hoặc yêu cầu user |
| Retry cùng request và cùng ETag vô hạn | Luôn 412, retry storm | Dừng; re-read và merge có giới hạn |
| Map mọi 409/412 thành cùng lỗi | Mất nghĩa HTTP vs business conflict | Tách precondition failure và domain conflict |
| Map mọi optimistic-lock exception thành 412 | Nhầm DB/business conflicts | Chỉ map đúng stale If-Match case |
| Check ETag trong Java rồi UPDATE không version predicate | TOCTOU race | SQL compare-and-swap/JPA @Version |
| Commit DB rồi phát event trước khi chắc transaction | Side effect từ update rollback | Transactional outbox/after-commit |
| Trả ETag mới trước khi commit | Client nhận validator cho state chưa tồn tại | Phát sau commit thành công |
| Trả 412 cho caller không được xem resource | Resource enumeration/ETag leak | Auth/visibility checks trước precondition |
| Trả 428 rồi client tự gửi `If-Match: *` | Không bảo vệ version | GET current representation và lấy strong ETag |
| Coi 304 là 412 | Sai cache handling | 304 dùng cached body; 412 là write precondition fail |
| Coi ETag là cookie/session/authorization | Bypass access control | Authentication/authorization độc lập |
| Coi If-Match là CSRF defense | Browser session vẫn có thể bị CSRF | CSRF token/Origin/SameSite/CORS policy |
| Cache shared body theo tenant nhưng không phân biệt variant | Lộ representation và validator giữa tenants | private/no-store/Vary/cache key đúng |
| Gửi If-Match qua redirect khác origin | Validator/credential áp dụng nhầm resource | Redirect policy tường minh, không tự follow write |
| Không cập nhật ETag sau 200/204 | Request tiếp theo dùng version cũ | Lưu ETag mới hoặc GET lại |
| Coi timeout là server chắc chắn chưa commit | Duplicate/retry sai hoặc conflict khó hiểu | Xử lý ambiguous outcome, idempotency/read-after-write |
| Dùng Last-Modified độ phân giải giây cho concurrency cao | Bỏ sót updates trong cùng giây | Strong ETag/revision |
| Dùng ETag hash representation nhưng không tính variant | Validator không đúng selected representation | ETag + Vary/variant policy nhất quán |
| Log raw cookies/tokens/body để debug 412 | Rò rỉ thông tin | Log route, status, reason, correlation metadata |
| Test tuần tự rồi gọi là concurrency test | Không tạo race thực | Barrier + concurrent requests + DB assertions |
| Test chỉ assert HTTP 412 | DB có thể đã mutate trước khi trả lỗi | Assert final version/row/events unchanged |

### 22.1. Checklist code review cho client

- [ ] GET lấy body và ETag từ **cùng response/snapshot**?
- [ ] API phát strong ETag cho operation cần If-Match?
- [ ] Client lưu nguyên tag, không strip quotes/weak prefix hay tự tăng?
- [ ] ETag được gắn đúng resource URI, tenant và representation?
- [ ] PUT/PATCH/DELETE gửi If-Match theo contract?
- [ ] 412 được phân biệt với 409, 428, 304, 401/403 và network exceptions?
- [ ] Sau success, client cập nhật ETag mới hoặc GET lại?
- [ ] Sau 412, client không retry nguyên request với tag cũ?
- [ ] Conflict resolution có merge policy rõ hoặc yêu cầu user?
- [ ] Timeout sau gửi request được xử lý như ambiguous outcome?
- [ ] Retry có bounded attempts/deadline và không bỏ conditional header?
- [ ] Cache revalidation bảo đảm snapshot mới trước khi rebase?
- [ ] Cookies/authentication được xử lý độc lập với ETag/If-Match?
- [ ] Redirect của write requests được kiểm soát?
- [ ] Logs không chứa raw cookies, credentials hoặc payload nhạy cảm?

### 22.2. Checklist code review cho server

- [ ] ETag là validator đúng của selected representation và thay đổi khi state liên quan đổi?
- [ ] Strong/weak semantics được giữ đúng; If-Match dùng strong comparison?
- [ ] If-Match list dùng OR; wildcard chỉ kiểm tra existence?
- [ ] Header parsing tuân entity-tag grammar, không split chuỗi tùy tiện?
- [ ] Preconditions được đánh giá theo RFC order?
- [ ] Authentication, authorization và resource visibility không bị bypass/tiết lộ?
- [ ] API yêu cầu precondition có trả 428 khi thiếu?
- [ ] Stale precondition trả 412 và **không mutation**?
- [ ] Compare-and-swap nằm trong atomic database update hoặc JPA @Version?
- [ ] ETag mới chỉ được phát sau commit?
- [ ] Side effects ngoài DB có outbox/idempotency/compensation phù hợp?
- [ ] 409 domain conflict khác 412 precondition failure?
- [ ] 304 cache revalidation không bị nhầm với write conflict?
- [ ] CORS exposes ETag và allows If-Match đúng origin?
- [ ] Concurrency integration test chứng minh đúng một update thắng?

## 23. Bài thực hành: bảo vệ cập nhật Order khỏi lost update

**Đề bài:** xây một client cho Orders API và một server test có optimistic locking. Hai người dùng có thể cùng đọc/sửa một đơn hàng; hệ thống phải phát hiện snapshot cũ và không cho một update ghi đè âm thầm lên update còn lại.

### 23.1. Contract HTTP

~~~text
GET /api/orders/{id}
  200 application/json
  ETag: strong entity-tag

PUT /api/orders/{id}
  If-Match: strong ETag from the GET response
  200 or 204 + new ETag on success
  412 if the validator is stale
  428 if If-Match is required but absent
  409 if domain state transition is invalid

DELETE /api/orders/{id}
  If-Match: strong ETag from the current representation
  204 on success
  412 if resource has changed
~~~

Đây là contract của bài lab, không phải mọi REST API đều bắt buộc phải dùng đúng response body hoặc mọi method đều phải bắt buộc If-Match. Server cần công bố rõ operation nào yêu cầu precondition.

### 23.2. Schema và ETag policy

~~~sql
CREATE TABLE orders (
    id          VARCHAR(64) PRIMARY KEY,
    tenant_id   VARCHAR(64) NOT NULL,
    status      VARCHAR(32) NOT NULL,
    note        VARCHAR(500),
    version     BIGINT NOT NULL,
    updated_at  TIMESTAMP NOT NULL
);
~~~

Policy minh họa:

- GET tạo strong ETag dạng opaque từ revision của row, ví dụ `"order-v7"`.
- Mọi mutation làm thay đổi selected representation đều tăng `version`.
- PUT dùng `If-Match` và câu UPDATE có `WHERE version = expected`.
- Một row update thành công thì phát ETag mới.
- Zero rows: phân biệt missing/unauthorized với stale version theo tenant scope.

Nếu representation còn phụ thuộc locale/projection/Accept, phải bổ sung variant semantics hoặc chọn một representation cố định cho API update.

### 23.3. Chặng A — Client lấy snapshot

1. Dùng JDK `HttpClient`, `RestClient` hoặc `WebClient` gọi GET.
2. Parse DTO.
3. Lấy ETag từ chính response đó.
4. Từ chối nếu ETag thiếu hoặc weak trong API yêu cầu strong validator.
5. Lưu `VersionedOrder(dto, etag)` theo resource/tenant.

**Kiểm chứng:** body `version=7` đi cùng ETag `"order-v7"`; không ghép body từ request A với tag từ request B.

### 23.4. Chặng B — Conditional update

1. Người dùng đổi `status`/`note` trên snapshot.
2. Gửi PUT/PATCH cùng `If-Match` đã đọc.
3. Khi thành công, cập nhật snapshot/tag mới.
4. Khi 412, hiển thị conflict hoặc GET latest và merge theo domain policy.
5. Khi 428, kiểm tra client path có bỏ qua GET/ETag hay không.
6. Khi 409, hiển thị lỗi domain state; không nhầm với stale validator.

### 23.5. Chặng C — Tạo contention thực

1. Tạo một Order ở version 7.
2. Client A và B cùng GET trước khi update; xác nhận cả hai nhận `"order-v7"`.
3. Dùng barrier để phát hai PUT cùng lúc, cùng If-Match.
4. A gửi `status=APPROVED`, B gửi `status=CANCELLED`.
5. Xác nhận một request thành công, một request 412.
6. Đọc DB sau khi hai transactions hoàn tất: version 8, final state là winner.
7. Kiểm tra outbox/events chỉ có một event từ winner.

Không cố định A luôn thắng; scheduler/database có thể chọn B. Test chỉ nên yêu cầu **một success + một 412**.

### 23.6. Chặng D — Conflict resolution

Thử hai trường hợp:

- **Disjoint fields:** A đổi note, B đổi status. Nếu domain cho phép, A GET latest, merge intent note và gửi với ETag mới.
- **Same field:** A và B cùng đổi status sang hai giá trị khác nhau. Không auto-merge; trả conflict để người dùng hoặc workflow quyết định.

Thử contention lặp lại nhiều lần; giới hạn số rebase attempts và total deadline. Nếu vẫn 412, dừng.

### 23.7. Chặng E — Cache, cookie và ambiguous outcome

- Gửi GET có `If-None-Match` để kiểm 304 và xác nhận client dùng cached body đúng.
- Sau 412, gửi GET với `Cache-Control: no-cache` để revalidate.
- Nếu browser dùng session cookie, giữ CSRF protection; không xem If-Match là CSRF token.
- Mô phỏng server commit thành công nhưng response bị reset; client GET lại để xác định state, không kết luận timeout là rollback.
- Nếu API có idempotency key, thử lặp cùng key và body; thử lại cùng key với body khác để xác minh server từ chối theo contract.

### 23.8. Báo cáo nghiệm thu

| Hạng mục | Kết quả |
| --- | --- |
| GET trả strong ETag | PASS/FAIL |
| Client giữ body + ETag cùng snapshot | PASS/FAIL |
| PUT đúng If-Match | PASS/FAIL |
| PUT stale trả 412, không mutation | PASS/FAIL |
| Thiếu If-Match trả 428 nếu policy yêu cầu | PASS/FAIL |
| Weak ETag không được chấp nhận cho update | PASS/FAIL |
| Wildcard/list semantics | PASS/FAIL |
| SQL/JPA atomic version check | PASS/FAIL |
| Hai clients cùng tag: một success, một 412 | PASS/FAIL |
| DB version chỉ tăng một lần | PASS/FAIL |
| Side effect chỉ phát từ winner | PASS/FAIL |
| 412 re-read/rebase hoặc manual conflict | PASS/FAIL |
| Timeout ambiguous outcome được xử lý | PASS/FAIL |
| 304 cache revalidation khác 412 update | PASS/FAIL |
| Cookie/CSRF/CORS policy giữ đúng | PASS/FAIL |
| Logs/metrics không lộ secrets | PASS/FAIL |

**Tiêu chí đạt:** test concurrency trên database thật chứng minh không có lost update; client gửi strong ETag đúng snapshot, xử lý 412 đúng nghĩa và không tự động bỏ precondition để “cho qua”.

## 24. Câu hỏi tự kiểm tra

1. Lost update là gì và tại sao một API PUT trả 200 vẫn có thể làm mất thay đổi của client khác?
2. Conditional request giúp client diễn đạt điều kiện gì trước khi server thực hiện method?
3. ETag là gì và tại sao client nên coi opaque tag là giá trị không cần hiểu nội dung?
4. Phân biệt strong ETag và weak ETag qua cú pháp `W/`.
5. Vì sao `If-Match` dùng strong comparison?
6. Một weak ETag có thể strong-match với strong ETag có cùng opaque value không?
7. Vì sao client không nên tự strip `W/` hoặc quotes?
8. `If-Match` với một tag có ý nghĩa gì?
9. `If-Match` với nhiều tags dùng semantics AND hay OR?
10. `If-Match: *` bảo vệ điều gì và không bảo vệ điều gì?
11. Vì sao wildcard không thay thế strong ETag cụ thể trong optimistic locking?
12. Nếu `If-Match` không match, status code chuẩn là gì?
13. `412` khác `409` ở tầng semantics nào?
14. `428` được dùng khi nào và được định nghĩa trong RFC nào?
15. `304 Not Modified` khác `412 Precondition Failed` ra sao?
16. `If-None-Match` dùng weak hay strong comparison?
17. Vì sao `If-None-Match: *` hữu ích cho create-if-absent?
18. `If-Match` và `If-Unmodified-Since` có thứ tự ưu tiên ra sao?
19. Vì sao Last-Modified/If-Unmodified-Since có thể bỏ sót hai updates trong cùng một giây?
20. ETag của resource A có thể dùng để update resource B không?
21. Vì sao body và ETag phải được lưu trong cùng một snapshot/versioned object?
22. Sau PUT thành công, client nên xử lý ETag mới như thế nào?
23. Nếu response thành công bị mất sau khi server commit, vì sao client không thể kết luận update đã thất bại?
24. Tại sao retry cùng request và cùng ETag cũ có thể nhận 412 sau khi lần đầu đã commit?
25. PUT idempotent có nghĩa mọi lần gửi lại đều nhận cùng status code không?
26. Idempotency key và If-Match giải quyết hai vấn đề khác nhau nào?
27. Sau 412, khi nào có thể auto-merge fields và khi nào phải yêu cầu người dùng?
28. Vì sao không nên tự động GET latest rồi replay nguyên body cũ?
29. Một client có thể dùng Cache-Control nào để yêu cầu cache revalidate response khi đọc lại sau 412?
30. `no-cache` khác `no-store` như thế nào?
31. ETag có thể dùng cho cache validation và update concurrency không? Header quyết định semantics ra sao?
32. `Vary` liên quan gì tới ETag khi representations khác nhau theo Accept-Language?
33. Vì sao shared cache cần tránh phục vụ body/ETag của tenant này cho tenant khác?
34. Cookie và ETag khác nhau về mục đích như thế nào?
35. Vì sao ETag không phải session cookie hoặc authorization token?
36. Vì sao If-Match không thay thế CSRF token?
37. Browser JavaScript cần CORS response header nào để đọc ETag?
38. CORS preflight cần cho phép request header nào để client gửi conditional update?
39. Vì sao không nên dùng `Access-Control-Allow-Origin: *` cùng credentials?
40. Tại sao chỉ kiểm ETag trong Java trước khi update DB chưa ngăn được TOCTOU race?
41. Câu SQL `UPDATE ... WHERE version = :expected_version` bảo vệ concurrency ra sao?
42. Khi SQL update ảnh hưởng zero rows, vì sao server phải phân biệt stale version với resource không tồn tại/không được phép xem?
43. JPA `@Version` hỗ trợ optimistic locking như thế nào và conflict có thể xuất hiện lúc flush/commit ra sao?
44. Khi nào map optimistic lock failure thành 412, khi nào là 409 theo API contract?
45. Vì sao ETag mới chỉ nên phát sau khi transaction commit?
46. Nếu update Order còn phát event/gọi Payment, vì sao cần transactional outbox hoặc cơ chế after-commit?
47. Vì sao server phải parse entity-tag list theo grammar thay vì `split(",")`?
48. Hai clients cùng đọc `"v7"` và cập nhật đồng thời thì integration test cần assert những gì?
49. Vì sao một unit test fake compare-and-swap không chứng minh SQL/JPA transaction thật đã nguyên tử?
50. Những trường hợp nào nên trả 428, 412, 409, 304 hoặc 401/403 thay vì gộp thành một lỗi chung?

## 25. Tài liệu tham khảo chính thức

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics HTTP methods, ETag (`8.8.3`), conditional requests (`13`), If-Match (`13.1.1`), precondition evaluation (`13.2`), 412 và các status liên quan.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, validators, conditional revalidation và shared/private cache behavior.
- [RFC 6585 `3` — 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585#section-3): status 428 để yêu cầu conditional requests và chống lost updates.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie semantics; phân biệt cookies với ETag/conditional request validators.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): cấu trúc error response như 412/428 cho API.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): tạo client, send/sendAsync, redirects và response lifecycle.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status code, response headers, body handlers.
- [JDK 21 — HttpHeaders](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpHeaders.html): đọc ETag/If-Match-related header values.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, ResponseEntity, retrieve/exchange và status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client, retrieve/exchangeToMono và response handling.
- [Spring Framework — HttpHeaders Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpHeaders.html): `getETag`, header constants và entity metadata.
- [Spring Framework — HttpClientErrorException Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/HttpClientErrorException.html): typed client exceptions cho 4xx responses.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `@Version` và optimistic locking semantics trong persistence context/transaction.
- [Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): browser preflight, allowed request headers và exposed response headers.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, authorization, caching và bảo vệ API state-changing operations.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, SameSite và Origin-based defenses.

**Kết luận:** `If-Match` là precondition HTTP để server chỉ thực hiện update/delete khi selected representation vẫn khớp **strong ETag** mà client đã đọc. Nếu điều kiện sai, `412 Precondition Failed` báo client phải đọc lại và giải quyết conflict; nếu API bắt buộc precondition nhưng client không gửi, `428 Precondition Required` có thể được dùng. Bảo đảm này chỉ đáng tin khi server thực hiện **atomic compare-and-swap** trong database và không phát side effects trước commit. Client phải giữ body cùng ETag như một snapshot, cập nhật tag sau success, xử lý timeout như ambiguous outcome và không retry mù với version cũ. ETag/cache validators, cookie/session và CSRF có thể cùng xuất hiện nhưng mỗi cơ chế có mục tiêu riêng; **If-Match không thay authorization, idempotency hay CSRF protection**.

