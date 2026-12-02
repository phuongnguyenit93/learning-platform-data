# Tránh khuếch đại tải khi nhiều tầng cùng tự động thử lại

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích **retry amplification** (khuếch đại lưu lượng do thử lại) khi client, SDK, API gateway, reverse proxy và các service nội bộ cùng tự động gửi lại một thao tác.
2. Phân biệt **logical operation**, **attempt**, **retry**, **downstream call**, **fan-out** và **tác dụng nghiệp vụ**; tính được số request có thể xuất hiện ở từng tầng.
3. Chứng minh bằng ví dụ vì sao `3 × 3 × 3 = 27` lần gọi ở tầng sâu nhất có thể phát sinh từ **một** yêu cầu của người dùng khi ba tầng đều cho tối đa ba attempts.
4. Thiết kế chính sách **một tầng chịu trách nhiệm retry chính**, có ngoại lệ được xác định rõ theo loại lỗi, HTTP method và phạm vi từng dependency.
5. Phối hợp **max attempts**, **overall deadline**, per-attempt timeout, backoff, jitter, `Retry-After`, retry budget, giới hạn concurrency, circuit breaker và load shedding.
6. Phân biệt **retry của request HTTP** với **đối soát một tác dụng nghiệp vụ**, tránh lặp `POST` có kết quả chưa biết chỉ vì proxy hoặc SDK nhận timeout.
7. Đọc được log/trace để phát hiện khuếch đại request tại nhiều hop và xác định tầng đang tự thử lại không mong muốn.
8. Thử nghiệm bằng Java `HttpClient`, `curl`, sơ đồ, bảng quyết định và các tình huống fault injection có kiểm soát.

Bài thuộc chương **Thử lại và lũy đẳng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module giúp hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức, kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa.

> **Thông điệp cốt lõi:** Retry có thể cứu một request gặp lỗi thoáng qua, nhưng **nhiều tầng retry độc lập có thể nhân tải lên nhau**. Chỉ gửi lại khi thao tác an toàn, có một chính sách điều phối rõ ràng, còn đủ deadline/budget và việc retry **không làm dịch vụ lỗi bị quá tải hơn**.

---

## 1. Một yêu cầu của người dùng có thể trở thành hàng chục request

Giả sử người dùng bấm “Xem danh sách bài học” một lần:

```http
GET /lessons HTTP/1.1
Host: api.example.test
Accept: application/json
```

Đường đi thực tế:

```text
Browser / Mobile app
        |
        v
HTTP SDK của client
        |
        v
API Gateway
        |
        v
Lessons Service
        |
        v
Search Service / Database
```

Một sự cố ở Search Service khiến những lời gọi đến đó timeout. Ba thành phần được cấu hình riêng:

- Client SDK: gửi tối đa **3 attempts** đến gateway.
- Gateway: gửi tối đa **3 attempts** đến Lessons Service cho mỗi request nó nhận.
- Lessons Service: gửi tối đa **3 attempts** đến Search Service cho mỗi lời gọi nó thực hiện.

Nếu cả ba tầng đều dùng hết attempts:

```text
1 logical operation của người dùng
  -> 3 lần client gọi gateway
  -> 3 × 3 = 9 lần gateway gọi Lessons Service
  -> 3 × 3 × 3 = 27 lần Lessons Service gọi Search Service
```

**Một cú nhấp chuột có thể trở thành 27 calls tới Search Service** ở kịch bản cực đại này. Chưa kể mỗi request có thể gây log, auth, serialization, connection, metrics, cache lookup hoặc database load.

### Vì sao điều này nguy hiểm đúng lúc backend đang lỗi?

Khi Search Service quá tải, nó cần **ít tải hơn** để phục hồi. Nhưng retry từ các tầng ở phía trên lại đưa **nhiều yêu cầu hơn** đến nó, tạo vòng phản hồi:

```mermaid
flowchart TD
    A[Dependency chậm hoặc lỗi] --> B[Client / gateway / service timeout]
    B --> C[Nhiều tầng tự động retry]
    C --> D[Lưu lượng xuống dependency tăng mạnh]
    D --> E[Queue dài hơn, thêm timeout và 503]
    E --> B
```

Đây không phải lúc nào cũng là nguyên nhân ban đầu của sự cố, nhưng có thể trở thành **yếu tố duy trì hoặc khuếch đại** sự cố.

## 2. Các thuật ngữ phải đếm đúng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Logical operation** | Một mục tiêu của người dùng/hệ thống | Xem danh sách bài học một lần |
| **Attempt** | Một lần gửi request ở một tầng | Client gửi GET tới gateway lần thứ hai |
| **Retry** | Attempt bổ sung sau một attempt chưa đạt kết quả | Attempt thứ hai hoặc thứ ba |
| **Hop** | Một chặng giữa hai thành phần | Gateway → Lessons Service |
| **Downstream call** | Lời gọi từ service này tới dependency khác | Lessons → Search |
| **Fan-out** | Một request gọi nhiều nhánh/dependency | Một trang gọi 4 dịch vụ tìm kiếm/đề xuất |
| **Retry budget** | Giới hạn lượng retry trên một nhóm request/thời gian | Không quá 10 retry cho 100 request ban đầu |
| **Business effect** | Tác dụng nghiệp vụ | Tạo order, trừ tiền, gửi email |
| **Amplification factor** | Tỷ số số calls thực tế trên calls lý tưởng | 27 thay vì 1 |

### `maxAttempts` không phải `maxRetries`

```text
maxAttempts = 3
    = 1 attempt ban đầu + tối đa 2 retries

maxRetries = 3
    thường = 1 attempt ban đầu + tối đa 3 retries
```

Cách đặt tên và đếm của SDK có thể khác nhau. Với nhiều tầng, sai lệch giữa “3 attempts” và “3 retries” đủ làm kết quả tính tải khác đáng kể.

### Đếm theo đúng tầng

Một client có thể log:

```text
GET /lessons: attempt=1, attempt=2, attempt=3
```

nhưng Search Service có thể nhận 27 request. **Số attempts trên SDK không phải số upstream calls ở tầng sâu nhất.**

## 3. Công thức khuếch đại khi các tầng retry lồng nhau

Nếu có `n` tầng retry nối tiếp, mỗi tầng `i` cho tối đa `A_i` attempts tính cả lần đầu, thì trong mô hình mọi tầng phải dùng hết số lần:

```text
MaxCallsAtDeepestHop
    = A_1 × A_2 × ... × A_n
```

Ví dụ:

```text
A_client  = 3
A_gateway = 3
A_service = 3

MaxCallsAtDependency = 3 × 3 × 3 = 27
```

Đây là **trần của kịch bản lồng nhau đơn giản**, không phải cam kết rằng mọi request luôn tạo đúng 27 calls. Nếu có thành công sớm, lỗi terminal hoặc deadline hết, số thực thấp hơn.

### Đếm số calls ở từng hop

| Hop | Số attempts tối đa từ 1 logical operation |
| --- | ---: |
| Client → Gateway | 3 |
| Gateway → Lessons | 9 |
| Lessons → Search | 27 |
| **Tổng lời gọi qua 3 chặng** | **39** |

Con số 39 là **tổng request trên các hop** trong mô hình, còn 27 là **số request tới dependency cuối**. Không dùng lẫn hai chỉ số.

### Ví dụ với 4 tầng

```text
Client = 2 attempts
Gateway = 3 attempts
Backend = 2 attempts
Database adapter = 2 attempts

MaxCallsAtFinalDependency = 2 × 3 × 2 × 2 = 24
```

Ngay cả khi mỗi tầng “chỉ retry một hoặc hai lần”, phép nhân vẫn có thể lớn.

### Hệ số amplification

```text
AmplificationFactor(dependency)
    = ActualCallsAtDependency / BaselineCallsAtDependency
```

Nếu một operation đáng lẽ gọi Search đúng một lần, nhưng trace cho thấy 9 calls, hệ số khuếch đại của dependency đó là **9×**.

Khi baseline hợp lệ có fan-out hoặc batch, phải tính baseline tương ứng; không luôn mặc định baseline bằng 1.

## 4. Fan-out làm vấn đề thêm phức tạp

Giả sử mỗi request tới Lessons Service gọi **bốn dependency**:

```text
Lessons Service
   +--> Search
   +--> Recommendations
   +--> Progress
   +--> Enrollment
```

Nếu một operation của user tạo 9 request đến Lessons Service và service gửi 3 attempts cho **mỗi** dependency:

```text
9 service requests × 4 downstream branches × 3 attempts
    = 108 calls cộng trên cả bốn nhánh
```

Mỗi nhánh có thể nhận tối đa **27 calls**, nếu đều dùng hết attempts. Con số 108 không có nghĩa một dependency nhận 108 calls; nó là **tổng trên bốn dependency**.

### Fan-out và retry có thể cộng, nhân hoặc chồng lấp

Không phải mọi hệ thống đều có cấu trúc lồng đơn giản:

- Một service có thể gọi nhiều dependency **song song**.
- Một request cache hit có thể **không** gọi downstream.
- Một nhánh nhanh có thể thành công trước khi nhánh khác retry.
- Một service có thể chỉ retry một phần workflow.
- Gateway có thể retry toàn request và khiến các nhánh đã thành công **được gọi lại**.

Vì vậy cần xem **call graph thực tế** trước khi tính trần. Phép nhân `A_1 × ... × A_n` là công cụ nhận diện rủi ro, không thay thế tracing.

## 5. Lịch request: khi các tầng thử lại không biết nhau

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as API Gateway
    participant L as Lessons Service
    participant S as Search Service
    C->>G: GET /lessons (client attempt 1)
    G->>L: Gateway attempt 1
    L->>S: Search attempt 1
    S--xL: timeout
    L->>S: Search attempt 2
    S--xL: timeout
    L->>S: Search attempt 3
    S--xL: timeout
    L-->>G: 503
    G->>L: Gateway attempt 2
    Note over G,L: Toàn bộ workflow nội bộ có thể lặp
    L-->>G: 503
    G->>L: Gateway attempt 3
    L-->>G: 503
    G-->>C: 503
    Note over C: SDK lại retry request đến gateway
    C->>G: GET /lessons (client attempt 2)
```

Sơ đồ chỉ mở rộng một phần vì nếu vẽ đủ 27 calls sẽ khó đọc. Điều cần thấy: **một retry ở tầng trên có thể kích hoạt lại toàn bộ retry ở những tầng dưới**.

### Một lượt retry có thể lặp lại những nhánh đã thành công

Ví dụ lần đầu Lessons Service đã:

- Đọc xong thông tin Progress.
- Tính xong Recommendations.
- Timeout ở Search.

Nếu gateway retry toàn bộ `GET /lessons`, service có thể **gọi lại Progress và Recommendations** dù chúng không lỗi.

Đây là sự khác nhau giữa:

- **Retry đúng dependency bị lỗi**.
- **Retry toàn bộ request ở tầng cao hơn**.

Trong hệ thống nhiều dependency, retry “gần nơi biết lỗi và hiểu an toàn nghiệp vụ” có thể giảm công việc lặp, nhưng vẫn phải tránh việc nhiều tầng cùng retry không điều phối.

## 6. Khuếch đại tải không chỉ là thêm số HTTP requests

| Chi phí bị khuếch đại | Ví dụ |
| --- | --- |
| **Kết nối/socket** | Thiết lập thêm TCP/TLS, chiếm connection pool |
| **CPU** | Parse JSON, xác thực token, serialize response |
| **Bộ nhớ** | Buffer body, giữ futures, queue, log |
| **Database** | Đọc cùng dữ liệu, tranh chấp lock |
| **Lưu lượng mạng** | Gửi lại request body, nhận lỗi, truyền metadata |
| **Rate-limit quota** | Attempt bổ sung có thể tiêu hao quota |
| **Đĩa/log** | Ghi thêm trace/error event |
| **Dependency capacity** | Chiếm worker slot của service đang quá tải |
| **Latency** | Nhiều attempts + backoff cộng vào trải nghiệm |
| **Business effects** | `POST` có thể tạo trùng order/payment nếu thiếu dedup |

**Thử lại không chỉ tốn băng thông.** Một request thất bại ở tầng sâu vẫn có thể đã tiêu hao nhiều nguồn lực của các tầng ở trước.

### Tách hai loại khuếch đại

- **Traffic amplification:** một ý định gây nhiều attempts/calls hơn cần thiết.
- **Effect amplification:** nhiều attempts dẫn tới **tác dụng nghiệp vụ bị lặp**, ví dụ trừ tiền hai lần.

Một hệ thống có thể chống được **effect amplification** bằng `Idempotency-Key` nhưng vẫn chịu **traffic amplification** nghiêm trọng. Cả hai cần được đo và kiểm soát.

## 7. Vì sao sự cố tương quan làm trần xấu trở nên thực tế hơn?

Trong điều kiện bình thường, nhiều request thành công ngay, nên ít retry. Khi một dependency gặp sự cố diện rộng:

- Nhiều client cùng timeout tại một thời điểm.
- Mỗi lần retry có xác suất lỗi cao giống nhau.
- Retry ở các tầng có thể **đồng bộ** theo timeout và delay.
- Request mới phải xếp hàng sau request retry cũ.
- Latency tăng khiến những tầng phía trên lại timeout, tạo thêm retries.

### Công thức kỳ vọng chỉ là mô hình đơn giản

Nếu một tầng có tối đa `A` attempts, và **giả định** từng attempt thất bại độc lập với cùng xác suất `p`, luôn được phép retry, thì:

```text
E[attempts] = 1 + p + p^2 + ... + p^(A-1)
```

Ví dụ `A=3`, `p=0,5`:

```text
E = 1 + 0,5 + 0,25 = 1,75 attempts
```

Trong một sự cố thật, các lỗi thường **không độc lập**. Một backend đang down có thể làm gần như mọi attempt thất bại; deadline, circuit breaker, quota và những tầng khác còn thay đổi kết quả. Không dùng phép tính kỳ vọng này như dự báo vận hành chắc chắn.

### Điều đáng đo

Cần quan sát **số calls đến dependency trên mỗi logical operation** ở những khoảng thời gian service lỗi, không chỉ trung bình toàn ngày. Trung bình đẹp có thể che những đỉnh 10×–30× khi incident.

## 8. HTTP status không phải giấy phép tự retry ở mọi tầng

Một bảng phân loại phổ biến:

| Tín hiệu | Có thể có nguyên nhân tạm thời? | Có tự động retry ở mọi tầng không? |
| --- | --- | --- |
| `200`, `201`, `204` | Đã có kết quả thành công theo hợp đồng | **Không**; dừng |
| `202 Accepted` | Job đã được chấp nhận, chưa xong | **Không** retry submit; theo dõi job |
| `304 Not Modified` | Cache validation | **Không**; dùng cache đúng ngữ nghĩa |
| `400`, `415`, `422` | Input không hợp lệ | Thường **không** |
| `401`/`403` | Xác thực hoặc quyền | Không retry mù; refresh token có giới hạn nếu contract cho phép |
| `404` | URI/resource không tồn tại | Không retry mặc định; polling eventual consistency là trường hợp riêng |
| `409`/`412` | Xung đột/precondition | Hòa giải, không lặp y nguyên vô hạn |
| `408 Request Timeout` | Không nhận request hoàn chỉnh kịp thời | Có điều kiện, xét method và outcome |
| `429 Too Many Requests` | Rate limit/quota | Giảm tốc, `Retry-After` nếu có; không retry ồ ạt |
| `500 Internal Server Error` | Có thể transient hoặc bug cố định | Chỉ retry khi được chính sách endpoint cho phép |
| `502 Bad Gateway` | Upstream phản hồi không hợp lệ | Có điều kiện; upstream có thể đã xử lý |
| `503 Service Unavailable` | Quá tải/bảo trì | Có điều kiện; backoff và giới hạn |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn | Có điều kiện; kết quả nghiệp vụ có thể chưa rõ |
| Connect timeout | Lỗi mạng tạm thời có thể xảy ra | Kiểm tra attempt trước và replayability |
| Read timeout sau `POST` | Response không đến kịp | **Không** suy chưa commit |

**“Có khả năng hồi phục sau khi đợi” khác với “lặp lại request là an toàn”.**

### Tầng gateway đặc biệt cần thận trọng

Một gateway nhìn thấy `504` có thể không biết origin đã commit hay chưa. Nếu gateway tự động gửi lại `POST` tạo payment, nó có thể gây duplicate effect trước khi client có cơ hội đối soát.

## 9. Method và hợp đồng ứng dụng quyết định an toàn khi lặp

| Method | Safe? | Idempotent theo HTTP? | Chính sách retry thường phù hợp |
| --- | --- | --- | --- |
| `GET`/`HEAD` | Có | Có | Có thể retry lỗi transient, giới hạn attempts/deadline |
| `OPTIONS`/`TRACE` | Có theo ngữ nghĩa | Có | Theo mục đích; `TRACE` thường bị tắt vì bảo mật |
| `PUT` | Không | Có | Cùng resource, cùng representation/precondition; có thể cần đối soát |
| `DELETE` | Không | Có | Tác dụng dự định không tăng khi lặp; status có thể đổi |
| `POST` | Không | **Không mặc định** | Cần bảo đảm idempotency theo endpoint hoặc bằng chứng chưa áp dụng |
| `PATCH` | Không | **Không mặc định** | Cần hiểu patch semantics và bảo đảm riêng |

### Idempotent không có nghĩa status luôn giống nhau

```text
DELETE /documents/42
Attempt 1 -> 204, response thất lạc
Attempt 2 -> 404
```

Tài nguyên có thể đã bị xóa; khác status không tự phủ định tính idempotent. Tuy nhiên `404` cũng không chứng minh chính attempt đầu xóa thành công. Cần đọc contract và resource state.

### Với `POST` cần phân biệt “cùng ý định” với “cùng payload”

Hai request có JSON giống nhau:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

có thể là **hai đơn hàng độc lập**. Không thể dùng `hash(body)` thay cho operation identity.

## 10. `Idempotency-Key` chặn lặp tác dụng nhưng không chặn retry storm

Một API có hợp đồng `Idempotency-Key` có thể nhận:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

Server lưu:

```text
scope = tenant-A + POST /orders
key = order-op-9ac71b
fingerprint = hash theo hợp đồng
state = COMPLETED
businessRef = order-101
```

Khi duplicate hợp lệ đến:

- Server tìm key trong scope.
- So fingerprint.
- Trả kết quả đã lưu hoặc resource reference theo contract.
- **Không tạo order thứ hai**.

Điều này giảm **effect amplification**, nhưng duplicate vẫn phải đi qua một phần mạng, gateway, auth, database lookup, contention và serialization.

### Một key không phải “vé retry không giới hạn”

Client/SDK vẫn phải:

1. Giới hạn số attempts.
2. Dùng overall deadline.
3. Tôn trọng `Retry-After`.
4. Dùng backoff + jitter.
5. Không chiếm hết connection pool.
6. Dừng khi server đang xử lý/đòi đối soát theo contract.
7. Giữ cùng key/payload/scope qua retry.
8. Không giả định key còn hiệu lực sau TTL.

Server cũng cần rate limit cả các request trùng, nhưng không nên làm mất đường **tra cứu kết quả** cần thiết cho giao dịch đã có.

## 11. Chọn “retry owner”: quyết định quan trọng nhất

Một cách giảm amplification là **chọn một tầng chịu trách nhiệm chính** cho retry của **một loại lỗi trên một đường gọi**, các tầng khác ưu tiên **trả lỗi hoặc phục vụ đúng vai trò**.

### Phương án A — Retry ở client

```text
Client SDK: 3 attempts với backoff/jitter
Gateway:   1 attempt đến origin
Service:   1 attempt đến dependency liên quan
```

Đặc điểm:

- Client có thể biết user còn chờ không, còn deadline và ý định là gì.
- Phù hợp cho `GET` đơn giản, nếu lỗi tạm và client đủ khả năng điều phối.
- Mỗi retry từ client có thể chạy lại **toàn bộ đường xử lý**, kể cả những dependency không lỗi.
- Client phân tán có thể gây retry storm nếu không có chỉ dẫn server/budget.

### Phương án B — Retry gần dependency lỗi

```text
Client SDK: 1 attempt
Gateway:   1 attempt
Service:   3 attempts riêng cho Search dependency
```

Đặc điểm:

- Service biết dependency nào lỗi, không cần lặp toàn bộ request.
- Có thể chọn timeout ngắn và budget phù hợp với Search.
- Nếu client/gateway timeout trước khi service hoàn tất, cần deadline xuyên suốt.
- Không được retry một thao tác downstream **không an toàn** như thanh toán.

### Phương án C — Gateway retry có giới hạn

```text
Client:  1 attempt
Gateway: 2 attempts khi upstream lỗi được phép
Service: 1 attempt
```

Có thể hữu ích với request idempotent qua load balancer/gateway, nhưng gateway thường **thiếu ngữ cảnh nghiệp vụ**. Đặc biệt tránh retry mọi method và mọi `5xx` theo một rule quá rộng.

### Không có một tầng đúng cho mọi tình huống

Một hệ thống có thể chọn:

- Client retry GET sau connection failure.
- Gateway chỉ retry **lỗi kết nối được chứng minh chưa gửi request upstream**, nếu giao thức và cấu hình thực sự bảo đảm.
- Service retry một dependency read-only lỗi tạm.
- Payment workflow **không retry blind HTTP** mà dùng transaction reference và reconciliation.

Vấn đề là các trường hợp trên phải **phân tách theo lỗi/endpoint**, không vô tình chồng ba vòng retry cho cùng một failure mode.

## 12. Bảng phân công trách nhiệm giữa các tầng

Một ví dụ hợp đồng nội bộ:

| Tầng | Có thể retry | Không nên tự retry | Phải chuyển tiếp/ghi lại |
| --- | --- | --- | --- |
| **UI/Client app** | GET transient có backoff theo deadline | POST ghi không có dedup; lỗi validation | Operation ID, user cancellation |
| **HTTP SDK** | Một tập lỗi network được phép | Mọi `IOException`, mọi `5xx`, mọi method | Attempt number, timeout, stop reason |
| **Gateway** | Kết nối upstream hỏng trước khi request được áp dụng, hoặc GET theo policy | POST/PATCH có side effect chưa rõ | Trace context, `Retry-After`, deadline |
| **Service** | Dependency read-only transient trong budget | Lặp payment/create chưa có downstream key | Operation reference, retry budget, state |
| **Queue worker** | Message theo retry schedule của broker | Lặp side effect không idempotent | Message ID, dedup/transaction state |
| **Database client** | Một số giao dịch có thể retry **toàn transaction** theo contract | Retry nửa transaction sau commit không rõ | Transaction ID, outcome/recovery |

Đây là **định hướng thiết kế**, không phải một cấu hình áp dụng tự động cho mọi tổ chức. Tầng sở hữu retry phải phù hợp với ranh giới biết rõ **điều kiện an toàn khi lặp**.

### Ghi “ai không retry” quan trọng không kém

Nếu chỉ tài liệu hóa “SDK retry 3 lần” mà không nói gateway cũng retry 3 lần, hệ thống vẫn có thể âm thầm khuếch đại. Cần ghi **retry disabled/limited** ở từng tầng trong hợp đồng vận hành.

## 13. Deadline tổng: một thao tác không được sống lại sau mỗi hop

Giả sử user chỉ chờ tối đa **8 giây**:

```text
t=0s     Client bắt đầu GET
t=2s     Gateway gọi service
t=5s     Service đang retry Search
t=8s     User deadline hết
```

Nếu mỗi tầng tự tạo một timeout mới 8 giây:

```text
Client: 8s
Gateway: lại 8s tính từ lúc nhận
Service: lại 8s tính từ lúc nhận
Downstream: lại 8s tính từ lúc gọi
```

request ở tầng sâu có thể còn tiếp tục **sau khi user đã bỏ cuộc**, và retry tiếp dù kết quả không còn hữu ích.

### Điều đúng: truyền ngân sách thời gian còn lại

```text
Client deadline = t=8s

Gateway ở t=1s: còn khoảng 7s
Service ở t=3s: còn khoảng 5s
Search call ở t=4s: còn khoảng 4s

Không tầng nào tự cấp thêm 8s chỉ vì bắt đầu một hop mới.
```

Một cơ chế khái niệm:

```text
remaining = max(0, parentDeadline - now)
attemptTimeout = min(localMaxTimeout, remaining - safetyMargin)
```

Trong một process, dùng **monotonic clock** cho elapsed time. Giữa nhiều máy, không truyền trực tiếp giá trị `System.nanoTime()` — đó là đồng hồ cục bộ. Có thể truyền **remaining duration** hoặc absolute deadline với xử lý clock skew và transport overhead theo protocol nội bộ.

### Cancellation không chứng minh server rollback

Client hết deadline có thể đóng connection nhưng server vẫn đã commit order. Vì vậy **dừng retry mới** và **đối soát kết quả ghi chưa chắc chắn** là hai nhiệm vụ tách biệt.

## 14. Timeout ở mỗi tầng phải tương thích với nhau

Một cấu hình nguy hiểm:

```text
Client timeout:         2s
Gateway upstream timeout: 4s
Service downstream timeout: 5s
Service retry total:    không giới hạn
```

Client thường timeout trước khi service có cơ hội trả kết quả. Nó gửi attempt mới trong khi attempt cũ có thể vẫn hoạt động.

### Cấu hình cần suy từ deadline và call graph

Không phải lúc nào timeout ngoài cũng phải lớn hơn mọi timeout trong, vì service có thể gọi nhiều nhánh song song hoặc chia budget riêng. Nhưng cần bảo đảm:

- Tổng latency kỳ vọng của các bước nằm trong deadline user.
- Mọi retry nội bộ có **budget nhận từ parent**.
- Các tầng không vô tình bắt đầu request mới sau khi caller đã hủy.
- Một attempt timeout ở gateway không kích hoạt **lặp thao tác ghi** khi downstream outcome chưa rõ.
- Queue/streaming có semantics timeout riêng; không dùng công thức đơn giản cho mọi workload.

### Ví dụ phân bổ thời gian

Một request tổng 5 giây có thể phân bổ:

```text
Auth + routing:       0,3s
Service processing:  0,5s
Search attempts:     tối đa 3,0s kể cả chờ
Response overhead:   0,2s
Safety margin:       1,0s
Total:               5,0s
```

Đây là **minh họa**, không phải chuẩn. Mục đích là không để từng dependency tự chiếm trọn 5 giây cộng thêm mỗi lần retry.

## 15. Max attempts vẫn cần nhưng không đủ

Một policy có thể quy định:

```yaml
retry:
  maxAttempts: 3
  perAttemptTimeout: 1500ms
  overallDeadline: 5s
  baseDelay: 100ms
  maxDelay: 1s
  jitter: full
```

Đây là **schema minh họa**, không thuộc một thư viện cố định.

Nếu dùng nó ở **cả ba tầng** mà không điều phối, kịch bản xấu vẫn có thể sinh 27 downstream calls.

### Cần thêm ít nhất bốn ràng buộc

1. **Retry ownership:** tầng nào được phép retry failure mode đó?
2. **Deadline propagation:** retries nội bộ có nằm trong deadline caller không?
3. **Retry budget:** tổng retry trên cả service có bị giới hạn không?
4. **Safety contract:** method/business operation có an toàn khi lặp không?

Ngoài ra còn body replayability, rate limiting, backpressure, circuit breaker và cancellation.

### Tính thời gian tổng

```text
Tổng thời gian
  = attempt 1
  + delay 1
  + attempt 2
  + delay 2
  + attempt 3
  + overhead
```

Không dùng `maxAttempts × perAttemptTimeout` như một hard deadline vì còn backoff và overhead.

## 16. Backoff và jitter: giảm đợt tải đồng bộ

Khi một backend gặp `503`, retry ngay lập tức có thể làm lỗi nặng hơn.

Một capped exponential backoff:

```text
cap(r) = min(maxDelay, baseDelay * 2^(r-1))
```

Với `r=1` là retry đầu tiên. Full jitter:

```text
wait(r) = random(0, cap(r))
```

Ví dụ `baseDelay=200ms` và `maxDelay=2s`:

| Retry thứ | Cap | Khoảng full jitter |
| --- | ---: | --- |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1600 ms | 0–1600 ms |
| 5+ | 2000 ms | 0–2000 ms |

### Vì sao jitter quan trọng?

Nếu hàng nghìn client cùng nhận lỗi ở một thời điểm rồi đều chờ chính xác 200ms, 400ms, 800ms, chúng có thể **cùng đánh thức** và tạo các đỉnh tải mới.

Jitter phân tán thời điểm gửi lại; nhưng nó **không chứng minh hệ thống an toàn**:

- Tổng số retries vẫn có thể quá nhiều.
- Request vẫn có thể không idempotent.
- Deadline có thể đã hết.
- Server có thể yêu cầu chờ dài hơn theo `Retry-After`.

### Full jitter có thể chọn 0

Vì khoảng là `[0, cap]`, một lần lấy mẫu có thể rất nhỏ. Nếu dịch vụ cần thời gian chờ tối thiểu, có thể chọn equal jitter hoặc minimum delay theo policy. **Không dùng khoảng ngẫu nhiên nhỏ để cố tình retry trước `Retry-After` của server.**

## 17. `429`, `503` và `Retry-After` phải được hiểu xuyên nhiều tầng

Hai status quan trọng:

- **`429 Too Many Requests`:** client/user vượt giới hạn request theo chính sách rate limit.
- **`503 Service Unavailable`:** server tạm không thể phục vụ, thường do quá tải/bảo trì.

Cả hai **có thể** kèm `Retry-After`; không phải lúc nào cũng bắt buộc có.

### Dạng số giây

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

`Retry-After: 10` nghĩa là **10 giây**, không phải 10 mili-giây.

### Dạng HTTP-date

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Jan 2030 00:00:00 GMT
```

Client phải parse HTTP-date và tính khoảng còn lại. Đồng hồ wall clock có thể lệch; một client robust có thể xét `Date`/thời gian response theo policy, đồng thời dùng monotonic clock cho deadline của chính mình.

### Phối hợp với jitter

```text
localBackoffWithJitter = 300ms
serverRetryAfter = 10s

actualWait = max(300ms, 10s) = 10s
```

Có thể thêm jitter **sau** mốc tối thiểu server đề nghị, nếu phù hợp và deadline cho phép.

### Nếu `Retry-After` vượt deadline?

**Không retry sớm hơn mốc server yêu cầu chỉ để dùng hết attempts.** Dừng request tương tác, trả trạng thái phù hợp hoặc chuyển sang một workflow nền **đã được thiết kế và cho phép**, không tự tạo lời hứa chạy ngầm.

## 18. Retry budget: chặn khuếch đại ở cấp dịch vụ

`maxAttempts=3` chỉ giới hạn **một logical operation** ở một tầng. Khi 10.000 operations cùng lỗi, vẫn có thể tạo tối đa 20.000 retries tại tầng đó.

**Retry budget** giới hạn **số retries tổng** của một nhóm operation trong một cửa sổ thời gian.

Ví dụ định lượng:

```text
Trong một cửa sổ đo:
  1000 requests ban đầu
  budget cho retries = 100

Mỗi request riêng vẫn có maxAttempts=3.
Nhưng tổng retry ở service không được vượt 100.
```

Con số 10% là **ví dụ**, không phải mức chuẩn.

### Vì sao budget hữu ích trong incident?

Khi backend lỗi hàng loạt:

- Tỷ lệ request đầu thất bại tăng.
- Nếu mỗi client tự retry tối đa 3 lần, lượng tải có thể tăng đột biến.
- Retry budget cạn sớm, buộc nhiều requests dừng thay vì gây thêm tải.
- Backend có cơ hội phục vụ request đầu tiên hoặc phục hồi.

### Một thiết kế token bucket cho retry

```text
RetryTokens = token bucket chia theo service/dependency

Khi có cơ hội retry:
    nếu không có token:
        STOP_RETRY_BUDGET
    nếu có token:
        tiêu một token và thực hiện retry

Token được bổ sung theo tốc độ/điều kiện policy quy định.
```

Budget có thể dùng token bucket, tỷ lệ retries/successful requests hoặc một cách khác. Cần quy định rõ **scope**:

- Theo dependency nào?
- Theo tenant/account nào?
- Theo instance riêng hay nhiều instance dùng quota chung?
- Theo route hoặc mức ưu tiên?
- Retry cho health probe có dùng chung budget không?

Nếu mỗi instance giữ budget riêng, tổng budget thực của fleet tăng theo số instance. Điều đó có thể đúng nếu thiết kế có tính đến, hoặc gây lệch quota nếu không có điều phối.

## 19. Budget không được để request retry ăn hết năng lực cho request mới

Một mục tiêu vận hành thường là **ưu tiên request gốc** hơn việc lặp hàng loạt request lỗi.

Ví dụ:

```text
Capacity Search Service: 1000 req/s
Incoming original requests: 900 req/s

Nếu retries bổ sung 900 req/s:
    tổng 1800 req/s -> vượt capacity

Nếu budget giới hạn 50 req/s retries:
    tổng khoảng 950 req/s -> còn trong ngưỡng minh họa
```

Đây là phép tính lý tưởng hóa bỏ qua thời gian xử lý và các loại workload khác. Nó cho thấy retry có thể làm tăng tải ngay cả khi **lưu lượng người dùng không tăng**.

### Retry budget và rate limit không giống nhau

- **Rate limit:** giới hạn lưu lượng được phép gọi một API/tenant nói chung.
- **Retry budget:** giới hạn **lưu lượng bổ sung do retry**.
- **Concurrency limit:** giới hạn số request đồng thời đang chạy.
- **Circuit breaker:** ngăn nhiều lời gọi tới dependency được xem là đang lỗi.

Kết hợp chúng giúp hệ thống xử lý cả **tần suất, số lượng, độ đồng thời và trạng thái sức khỏe**.

## 20. Giới hạn concurrency và bulkhead

Ngay cả khi tổng retries mỗi giây không quá cao, những request timeout kéo dài có thể khiến số request **đang chạy cùng lúc** tăng.

Một mô hình gần đúng:

```text
In-flight requests ≈ arrival rate × average latency
```

Nếu arrival rate giữ nguyên nhưng latency tăng từ 100ms lên 2s, số request in-flight có thể tăng khoảng 20× trong điều kiện đơn giản hóa.

### Bulkhead

**Bulkhead** tách nguồn lực cho các loại công việc/dependency để một nhánh lỗi không chiếm hết tài nguyên của các nhánh khác.

Ví dụ:

```text
Connection pool cho Search:       tối đa 20
Connection pool cho Payments:     tối đa 10
Retry concurrency cho Search:    tối đa 5
Request mới tới Search:          có quota/ưu tiên riêng
```

Lợi ích:

- Tránh Search retry chiếm toàn bộ thread/connection pool.
- Giữ một phần năng lực cho hoạt động quan trọng khác.
- Giảm queue time và timeout dây chuyền.

### Không giữ thread ngủ hàng giây trong event loop

Backoff chờ bằng `Thread.sleep` trong một demo đồng bộ có thể chấp nhận, nhưng trong server reactive/asynchronous, nên dùng timer/scheduler có khả năng cancel. Hàng nghìn thread đang ngủ vẫn tiêu hao tài nguyên và có thể khiến service không còn thread xử lý request mới.

## 21. Circuit breaker: khi nên ngừng gọi hẳn dependency

Một circuit breaker thường có các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi vượt ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian mở
    HALF_OPEN --> CLOSED: Probe thành công đủ điều kiện
    HALF_OPEN --> OPEN: Probe lỗi
```

- **CLOSED:** cho request đi qua.
- **OPEN:** tạm chặn lời gọi mới đến dependency đang được đánh giá lỗi.
- **HALF_OPEN:** cho một lượng nhỏ probe/thăm dò để đánh giá phục hồi.

### Phối hợp với retry

- Khi breaker **OPEN**, các retry không được “đi đường vòng” qua breaker.
- Khi **HALF_OPEN**, không để tất cả retry đồng loạt thử lại; chỉ những lời gọi được cấp phép mới đi qua.
- Khi **CLOSED**, vẫn cần budget, deadline và idempotency.
- Breaker chỉ biết trạng thái lỗi theo tín hiệu; không tự bảo đảm một `POST` đã rollback.

### Đừng nhân số probe qua nhiều tầng

Nếu client, gateway và service đều có breaker riêng, các thời điểm HALF_OPEN có thể tạo đợt probe không điều phối. Cần đặt giới hạn ở tầng hợp lý và quan sát tổng số calls tới dependency.

## 22. Load shedding và fail fast: đôi khi không retry là tốt nhất

Khi quá tải, một server có thể **từ chối sớm** thay vì xếp mọi request vào queue dài rồi timeout muộn.

Ví dụ response:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Temporarily overloaded","status":503}
```

Nếu server đã biết không còn capacity:

- Fail fast giúp giảm lượng công việc vô ích.
- Client có thể lùi lịch theo `Retry-After` nếu retry an toàn.
- Gateway không nên tự động nhân request trong lúc overload.
- Service có thể dùng một queue ngắn/bounded để bảo vệ worker.

### Queue dài không tự tạo thêm throughput

Giả sử backend xử lý được 100 req/s nhưng nhận 500 req/s trong một phút. Một queue vô hạn chỉ làm backlog và latency tăng; đến lúc client timeout, công việc cũ có thể vẫn được xử lý vô ích.

Cần:

- Queue có giới hạn và cơ chế từ chối.
- Admission control theo năng lực.
- Deadline/cancellation propagation.
- Ưu tiên công việc theo SLA/độ quan trọng.
- Retry budget để giảm tải bổ sung.

**Không coi việc trả `503` là đủ** nếu mọi client được cấu hình retry ngay với không giới hạn.

## 23. Thao tác ghi: retry storm còn có thể gây lặp nghiệp vụ

Một request thanh toán:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100000,"currency":"VND","recipient":"merchant-42"}
```

Giả sử payment provider đã thu tiền, nhưng response bị mất. Gateway nhận timeout, SDK lại nhận `504`. Nếu gateway tự retry `POST` và client cũng retry:

```text
Một ý định thanh toán
  -> nhiều POST /payments
  -> có nguy cơ nhiều charge
```

### Timeout là “không biết outcome”, không phải “chưa xử lý”

| Quan sát | Có thể kết luận gì? |
| --- | --- |
| Connect timeout trước khi gửi một attempt | Có thể chưa gửi request trên kết nối đó; xét attempt khác |
| Write timeout khi gửi body | Có thể server/gateway đã nhận một phần hoặc đủ |
| Read timeout sau gửi | Server có thể đang xử lý hoặc đã commit |
| `502`/`504` từ gateway | Upstream có thể đã xử lý trước lỗi |
| `503` | Tùy tầng và thời điểm; không tự chứng minh rollback |
| Client cancel | Không tự hủy side effect đã commit |

### Cơ chế an toàn hơn

- Client tạo operation ID/transaction reference bền vững.
- Với API hỗ trợ, dùng `Idempotency-Key` **ổn định** qua attempts.
- Server scope key theo account/operation và kiểm fingerprint.
- Server lưu trạng thái `IN_PROGRESS`/`COMPLETED`/`UNKNOWN` và kết quả hoặc business reference.
- Downstream provider cũng cần key/reference khi có thể.
- Khi outcome không rõ, **query/reconcile** thay vì tạo payment mới.

**Chọn một retry owner không thay thế idempotency.** Một tầng duy nhất vẫn có thể tạo duplicate nếu retry request không an toàn.

## 24. Key chống trùng phải giữ xuyên các hop

Với `POST` có hợp đồng idempotency:

```text
Client:
    operationId = OP-101
    Idempotency-Key = K-101
    payload = P

Gateway:
    chuyển K-101 và payload P nếu hợp đồng yêu cầu
    không tự đổi key thành K-102

Service:
    scope (tenant, operation, K-101)
    fingerprint(P)
    lưu kết quả/reference

Downstream:
    dùng cùng business reference hoặc key riêng được suy ra ổn định
    từ cùng operation, theo contract của downstream
```

### Không copy nguyên key cho mọi service nếu scope không phù hợp

Một payment provider có thể yêu cầu định dạng/key scope khác. Khi đó service có thể **dẫn xuất hoặc lưu một downstream idempotency key ổn định** cho cùng operation, thay vì sinh UUID mới mỗi retry. Phải tuân theo hợp đồng từng dịch vụ.

### Propagation còn cần bảo vệ

- Không tin một header tự khai `X-Tenant` để quyết định scope.
- Authenticate/authorize ở ranh giới thích hợp.
- Không log raw key nếu nó chứa thông tin nhạy cảm.
- Không dùng key như token truy cập kết quả.
- Không vượt TTL của server bằng retry muộn mà không đối soát.

Traffic amplification dù side effect được dedup vẫn có thể chặn ở gateway/rate limiter để tránh tiêu hao tài nguyên.

## 25. Không phải request body nào cũng gửi lại được

Khi một SDK hoặc gateway tự retry, request body có thể là nguồn **one-shot**:

- `InputStream` chỉ đọc một lần.
- Tệp đã bị xóa/thay đổi.
- Stream từ socket.
- Multipart có part nguồn không thể mở lại.
- Publisher không replay lịch sử.

Nếu body đã bị tiêu thụ ở attempt đầu, attempt sau có thể gửi **body thiếu hoặc khác**.

### Kiểm tra kỹ thuật trước khi cho retry

| Điều kiện | Câu hỏi |
| --- | --- |
| Replayability | Có thể mở lại dữ liệu từ đầu không? |
| Stability | Byte/body semantic có giống attempt đầu không? |
| Memory/Storage | Có snapshot an toàn mà không gây OOM không? |
| Content-Type/Encoding | Có giữ cách diễn giải payload không? |
| Preconditions | `If-Match` hoặc `If-None-Match` còn phù hợp không? |
| Idempotency | Server có nhận ra cùng operation không? |
| Deadline | Còn thời gian để gửi lại body lớn không? |

**HTTP method idempotent không làm nguồn byte tự tái tạo.** `PUT` tệp 2 GiB có thể an toàn về trạng thái đích nhưng không retry được nếu input stream đã đóng và không có snapshot.

## 26. Gateway và proxy: hiểu cấu hình tự động retry

Nhiều HTTP proxy, API gateway, load balancer hoặc SDK có thể có một số cơ chế retry. Tuy nhiên, **không có cấu hình mặc định chung cho mọi sản phẩm**.

Khi rà soát một gateway, cần tìm:

1. Retry có được bật mặc định hay theo route?
2. Method nào được phép?
3. Status nào là retryable?
4. Có retry connect error, reset, timeout, `502`, `503`, `504` không?
5. Có yêu cầu request body được buffer/replayable không?
6. Có giới hạn attempts và overall timeout không?
7. Có backoff/jitter không?
8. Có tôn trọng `Retry-After` không?
9. Có forward idempotency key/trace context không?
10. Có phân biệt lỗi **trước khi gửi** với lỗi **sau khi request đã được upstream nhận** không?
11. Retry có áp dụng sau redirect/auth challenge không?
12. Có ghi attempts upstream để đo amplification không?

### Cấu hình minh họa bằng giả mã

```yaml
# KHÔNG phải cấu hình của một vendor cụ thể.
route: /lessons/*
gatewayRetry:
  enabled: false
  reason: "Service owner handles bounded Search read retries"
requestTimeout:
  respectCallerDeadline: true
preserveHeaders:
  - traceparent
  - Idempotency-Key
```

Cần xác nhận thật sự cấu hình được trong sản phẩm đang dùng. Không paste mẫu này vào Envoy, NGINX, HAProxy hay một gateway cụ thể rồi cho rằng đã hoạt động.

### Một chính sách khác cũng có thể đúng

Với route `GET /catalog` chỉ đọc, gateway có thể cho tối đa hai attempts khi **kết nối tới một instance upstream thất bại** và backend không retry. Điều kiện: body replayable, time budget đủ, load thấp, và tránh retry trên lỗi chứng tỏ quá tải kéo dài.

## 27. HTTP/2 và HTTP/3 không loại bỏ nguy cơ retry trùng

HTTP/2 và HTTP/3 có stream multiplexing/framing khác HTTP/1.1 nhưng **không đổi ngữ nghĩa HTTP method**.

Một số tín hiệu giao thức giúp xác định request **chưa được xử lý** ở một chặng:

- HTTP/2 `REFUSED_STREAM` có ý nghĩa từ chối stream trước khi áp dụng xử lý, phù hợp cho việc thử lại khi điều kiện protocol được bảo đảm.
- HTTP/2 `GOAWAY` có **last-stream-ID**, giúp phân biệt stream có thể đã được xử lý trên kết nối đó.
- HTTP/3 có cơ chế báo từ chối request như `H3_REQUEST_REJECTED` trong các điều kiện được giao thức quy định.

### Nhưng không được suy rộng

- **Mọi stream reset đều chưa xử lý** — sai.
- **Mọi timeout HTTP/2 đều safe để retry POST** — sai.
- **Gateway bị từ chối stream nghĩa origin phía sau gateway chưa commit ở mọi trường hợp** — không tự khẳng định.
- **Một thư viện HTTP có thể lặp stream mà ứng dụng hoàn toàn biết** — không phải luôn đúng; cần xem behavior SDK.

Ngay cả khi có một retry **được protocol cho phép** vì stream thực sự chưa xử lý, vẫn phải tính nó trong **attempt budget**, deadline và telemetry để tránh khuếch đại qua nhiều tầng.

## 28. Hedged requests khác retry nhưng vẫn tăng tải

Một chiến lược giảm tail latency là **hedging**: nếu một request đọc quá chậm, gửi thêm bản sao **trước khi attempt đầu kết thúc**, rồi dùng kết quả phù hợp.

```text
GET /catalog attempt A đang chậm
    |
    +-- sau một ngưỡng, client gửi attempt B song song
    |
    +-- client dùng response hoàn tất hợp lệ trước
```

Hedging không giống retry tuần tự sau một lỗi; nó **chủ động nhân số request đang chạy**.

### Vì sao cần kiểm soát chặt?

- Có thể làm tăng tải đúng lúc dependency chậm vì quá tải.
- Attempt đầu thường **không dừng xử lý ngay** khi client dùng kết quả attempt B.
- Cần giới hạn hedges, budget, concurrency và điều kiện kích hoạt.
- Không dùng bừa cho `POST` tạo tác dụng phụ.
- Tracing phải phân biệt `retry` và `hedge`.

Hedging là một công cụ chuyên biệt; không coi nó là cách mặc định “chữa timeout” cho mọi endpoint.

## 29. Queue và xử lý bất đồng bộ: khi nên chuyển khỏi retry đồng bộ

Một request tạo tác vụ lâu có thể trả:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-1001
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-1001","state":"QUEUED"}
```

Nếu server **đã nhận công việc một cách bền vững** và công bố endpoint trạng thái, client nên:

- Giữ `operationId`.
- Dùng `GET /operations/op-1001` để hỏi trạng thái theo policy.
- Không retry `POST` tạo job mới chỉ vì job chưa hoàn tất.
- Giới hạn polling cadence/deadline.
- Dùng webhook/callback nếu API hỗ trợ và bảo vệ trùng sự kiện.

### `202` chỉ hữu ích khi thật sự có workflow

Nếu server trả `202` nhưng không có công việc được ghi nhận bền vững hoặc không có cơ chế tra cứu/điều phối, client vẫn có thể mất dấu tác vụ. **Status không thay thế transaction/job state.**

### Queue không phải kho vô hạn

Queue nên có giới hạn capacity, TTL/retention, worker concurrency, dead-letter/retry policy và dedup consumer. Redelivery của broker cũng là một dạng retry ở tầng khác — cần được tính vào rủi ro effect amplification.

## 30. Quy trình ra quyết định phối hợp retry toàn đường đi

```mermaid
flowchart TD
    A[Một logical operation bắt đầu] --> B[Thiết lập operation ID và deadline]
    B --> C[Chọn retry owner theo route/dependency]
    C --> D[Gửi attempt]
    D --> E{Đã đạt kết quả cuối?}
    E -- Có --> F[Dừng thành công]
    E -- Không --> G{Lỗi transient và retry owner đúng?}
    G -- Không --> H[Trả lỗi terminal/đối soát]
    G -- Có --> I{Method và business effect lặp an toàn?}
    I -- Không --> J[Unknown outcome: query/reconcile]
    I -- Có --> K{Body replayable?}
    K -- Không --> H
    K -- Có --> L{Còn attempts + budget + deadline?}
    L -- Không --> H
    L -- Có --> M{Breaker và concurrency limiter cho phép?}
    M -- Không --> H
    M -- Có --> N[Tính backoff/jitter/Retry-After]
    N --> O{Đủ thời gian chờ và chưa bị hủy?}
    O -- Không --> H
    O -- Có --> P[Tiêu retry token và chờ có thể hủy]
    P --> D
```

**Đây là sơ đồ thiết kế**, không phải state machine bắt buộc của HTTP. Trên production có thể có ngoại lệ theo route, protocol, criticality và hợp đồng.

### Một nguyên tắc hữu ích

**Quyết định có retry trước; tính thời gian chờ sau.** Không dùng một vòng lặp kiểu:

```text
on any HTTP 5xx:
    sleep(100ms)
    retry()
```

Cách ấy có thể retry lỗi bug cố định, lặp một payment hoặc tạo vòng phản hồi overload.

## 31. Ví dụ Java: bounded GET retry ở một tầng

Đoạn mã Java 11+ sau minh họa **một tầng duy nhất sở hữu retry** cho `GET`. Nó không tự tạo policy retry cho gateway hoặc service bên dưới.

Các giới hạn:

- Tối đa **3 attempts** gồm lần gửi đầu.
- Deadline tổng mục tiêu **5 giây**.
- Timeout mỗi attempt tối đa **1,5 giây**, không vượt phần thời gian còn lại.
- Retry chỉ `429`, `502`, `503`, `504` và `HttpTimeoutException` của GET.
- Exponential backoff với full jitter.
- `Retry-After` dạng số giây hoặc HTTP-date thông dụng.
- Budget demo **2 retry tokens dùng chung trong process**; không refill (chỉ để minh họa).
- Không retry các `IOException` khác một cách thiếu phân loại.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicInteger;

public class SingleOwnerBoundedGet {
    private static final int MAX_ATTEMPTS = 3;
    private static final long TOTAL_NS =
        Duration.ofSeconds(5).toNanos();
    private static final long PER_ATTEMPT_NS =
        Duration.ofMillis(1500).toNanos();
    private static final long MIN_USEFUL_NS =
        Duration.ofMillis(100).toNanos();

    // Demo: hai retry tokens dùng chung trong một JVM.
    // Production cần cơ chế refill/scope/coordination.
    private static final AtomicInteger RETRY_TOKENS =
        new AtomicInteger(2);

    static boolean retryableStatus(int code) {
        return code == 429 || code == 502
            || code == 503 || code == 504;
    }

    static long remainingNs(long startedNs) {
        return TOTAL_NS - (System.nanoTime() - startedNs);
    }

    static long jitterMs(int retryNumber) {
        // retryNumber=1 -> cap 200ms, 2 -> cap 400ms.
        long cap = Math.min(1000L, 200L << (retryNumber - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    static long retryAfterMs(HttpResponse<?> response) {
        String raw = response.headers()
            .firstValue("Retry-After").orElse("").trim();

        if (raw.isEmpty()) return -1L;

        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1000L);
            } catch (NumberFormatException | ArithmeticException ex) {
                return Long.MAX_VALUE;
            }
        }

        try {
            Instant target = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();
            return Math.max(0L,
                Duration.between(Instant.now(), target).toMillis());
        } catch (DateTimeParseException ex) {
            return -1L;
        } catch (ArithmeticException ex) {
            return Long.MAX_VALUE;
        }
    }

    static boolean consumeRetryToken() {
        // Atomic: không cho token count xuống âm.
        return RETRY_TOKENS.getAndUpdate(
            old -> old > 0 ? old - 1 : 0) > 0;
    }

    public static HttpResponse<String> get(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long startedNs = System.nanoTime();
        HttpResponse<String> lastResponse = null;
        HttpTimeoutException lastTimeout = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Caller cancelled");
            }

            long remaining = remainingNs(startedNs);
            if (remaining <= MIN_USEFUL_NS) break;

            // Mọi attempt sau lần đầu phải tiêu retry token.
            if (attempt > 1 && !consumeRetryToken()) break;

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(PER_ATTEMPT_NS, remaining)))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                lastResponse = response;
                lastTimeout = null;
                if (!retryableStatus(response.statusCode())) {
                    return response; // Success hoặc terminal.
                }
            } catch (HttpTimeoutException ex) {
                lastResponse = null;
                lastTimeout = ex;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (attempt == MAX_ATTEMPTS) break;

            long waitMs = jitterMs(attempt);
            if (lastResponse != null
                    && (lastResponse.statusCode() == 429
                     || lastResponse.statusCode() == 503)) {
                long suggested = retryAfterMs(lastResponse);
                if (suggested >= 0L) {
                    waitMs = Math.max(waitMs, suggested);
                }
            }

            long timeLeftNs = remainingNs(startedNs);
            if (timeLeftNs <= MIN_USEFUL_NS) break;

            // Dùng phép chia trước để tránh waitMs*1e6 overflow.
            long availableWaitMs =
                (timeLeftNs - MIN_USEFUL_NS) / 1_000_000L;
            if (waitMs > availableWaitMs) break;

            Thread.sleep(waitMs);
        }

        if (lastResponse != null) return lastResponse;
        if (lastTimeout != null) throw lastTimeout;
        throw new IOException("Stopped by retry budget or deadline");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

        HttpResponse<String> response = get(
            client, URI.create(
                "http://127.0.0.1:8080/lessons"));

        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

### Đọc ví dụ đúng cách

1. `MAX_ATTEMPTS=3` tính cả attempt đầu.
2. Chỉ **GET** được retry; ví dụ không áp cùng code cho `POST /payments`.
3. `RETRY_TOKENS` là minh họa cho một **shared retry budget** trong JVM, chứ không phải budget thực sự toàn cụm.
4. `Thread.sleep` có thể bị interrupt; mã truyền việc hủy lên caller.
5. `Retry-After` không bị bỏ qua nếu nó lớn hơn local jitter.
6. Nếu cần đợi quá deadline, vòng lặp **dừng**, không cố dùng hết attempts.
7. `lastResponse` là response lỗi cuối **được nhận**; với timeout kế tiếp, ví dụ xóa response này để không làm lẫn observation.
8. Những status khác, gồm `400`/`401`/`409`, không được retry tự động.

### Giới hạn production cần biết

- Budget 2 token **không refill**, không chia sẻ giữa các JVM và không có ưu tiên; cần cơ chế thực tế hơn.
- Mỗi JVM có thể sở hữu số token riêng; khi scale lên nhiều instances, tổng budget tăng.
- Code chỉ bắt `HttpTimeoutException`, không phân loại hết các lỗi IO tạm khác; với lỗi TLS/config nên dừng.
- Parser HTTP-date dùng dạng RFC 1123, chưa bao phủ mọi dạng ngày cũ.
- Java `HttpClient` có behavior nội bộ liên quan kết nối/protocol; phải kiểm tra cấu hình/thực tế để không có retry ẩn.
- `HttpRequest.timeout` và `System.nanoTime()` không tạo hard real-time guarantee tuyệt đối cho mọi hoạt động bên ngoài HTTP client.
- Không có circuit breaker, concurrency limiter, tracing, adaptive backpressure hay cancellation token ngoài thread interrupt.
- Nếu backend trả `503` liên tục nhưng request mới vẫn tới không giới hạn, local budget của ví dụ không đủ để bảo vệ hệ thống.
- Với các endpoint có contract đặc biệt, không chỉ phân loại bằng status.
- **Không nên copy nguyên logic GET này sang thao tác ghi không lũy đẳng.**

## 32. Service-side pseudocode: retry một dependency, không retry cả workflow

Giả sử Lessons Service cần gọi Search Service và Progress Service.

### Thiết kế dễ khuếch đại

```text
handleGetLessons():
    for attempt from 1 to 3:
        try:
            progress = callProgress()
            search = callSearchWithOwn3Retries()
            return merge(progress, search)
        catch:
            retry entire handler
```

Với một request vào Lessons Service, Search có thể nhận tới **9 calls**, trong khi Progress cũng bị gọi lại dù đã thành công.

### Thiết kế tập trung vào dependency bị lỗi

```text
handleGetLessons(request):
    deadline = request.remainingDeadline

    progress = callProgressOnce(deadline)

    search = callSearchWithBoundedRetry(
        deadline = deadline,
        retryBudget = searchRetryBudget,
        maxAttempts = 2,
        backoff = jitteredBackoff,
        allowedErrors = transientReadErrors
    )

    return merge(progress, search)
```

Mẫu này chỉ đúng nếu:

- `callSearch` là thao tác **đọc/idempotent** theo contract.
- `progress` và `search` không bị buộc phải nằm trong một giao dịch atomic.
- Gọi Progress một lần không làm mất khả năng phục vụ khi Search lỗi.
- Tầng gateway/client **không cùng retry toàn workflow** cho lỗi Search ấy.
- Deadline/budget áp dụng cho call graph thật.

### Đừng hiểu “retry gần lỗi” là “luôn retry ở tầng sâu nhất”

Nếu dependency bị quá tải, đôi khi **không retry** mới đúng. Nếu service nội bộ thiếu đủ thông tin phân loại lỗi, có thể để owner khác quyết định. Lựa chọn phụ thuộc vào kiến trúc và ngữ nghĩa, không phải chỉ khoảng cách network.

## 33. Thực hành với `curl` và một gateway test

Ví dụ chỉ dành cho endpoint **GET giả lập** ở `http://127.0.0.1:8080`.

### 33.1. Một request, không bật retry tại client

```bash
curl -i \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:8080/lessons
```

Ghi nhận số lần gateway nhận request và số lần origin nhận request. Nếu backend tự retry, origin vẫn có thể nhìn thấy nhiều calls dù client chỉ gửi một lần.

### 33.2. Bật một chính sách retry ở client cho GET

```bash
curl -v \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:8080/lessons
```

`--retry 2` thường nghĩa tối đa hai lần retry ngoài lần đầu với lỗi curl cho phép theo phiên bản/tùy chọn. `--retry-delay 1` đặt delay cố định minh họa, **không triển khai full jitter**.

### 33.3. Giới hạn retry window

```bash
curl -v \
  --retry 2 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:8080/lessons
```

`--retry-max-time` giúp giới hạn cửa sổ retry theo semantics curl; nó **không nhất thiết cắt ngang một transfer đang chạy ngay khi quá mốc**. `--max-time` giới hạn từng transfer, không nên mặc định là overall hard deadline cho toàn workflow.

### 33.4. So sánh khi gateway cũng bật retry

Dùng cấu hình kiểm thử của gateway để cho:

```text
Scenario A:
    curl retries=2
    gateway retries=0

Scenario B:
    curl retries=2
    gateway retries=2
```

Nếu ở đây `retries=2` nghĩa **hai retries thêm**, thì:

```text
Scenario A worst-case: 3 origin calls
Scenario B worst-case: 3 × 3 = 9 origin calls
```

Quan sát thực tế bằng access log/trace ở mỗi hop, không chỉ số dòng in ở terminal.

### 33.5. Không dùng retry rộng cho POST

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
```

Không thêm `--retry-all-errors` để thử nghiệm trên API đặt hàng/thanh toán thật. Nếu endpoint chưa có dedup, timeout hoặc proxy retry có thể tạo tác dụng trùng.

**Chỉ thực hành trên hệ thống giả lập không chứa giao dịch thật.**

## 34. Dấu hiệu hệ thống đang bị retry amplification

| Triệu chứng | Nguyên nhân khả dĩ cần kiểm tra |
| --- | --- |
| Request tới dependency tăng dù user traffic không tăng | Retry tại SDK/gateway/service |
| Origin `503` tăng sau khi một service chậm | Retry storm và queueing |
| p99 latency tăng mạnh | Nhiều attempts + backoff + queue |
| Số upstream calls/operation lớn hơn thiết kế | Retry lồng nhau hoặc fan-out lặp |
| Connection pool bị dùng hết | Concurrent attempts và retries |
| Gateway log 3 attempts, backend log 9 | Retry ở backend sau retry gateway |
| Token quota/rate limit cạn nhanh | Attempts bổ sung tiêu quota |
| Người dùng thấy timeout nhưng request vẫn chạy | Deadline/cancellation không lan truyền |
| Một payment reference có nhiều charge | Thiếu downstream idempotency |
| Cache hit thấp trong incident | Retry tái tạo query và ảnh hưởng cache |
| Lỗi tăng khi autoscaling/instance count tăng | Budget mỗi instance không điều phối |

Không suy chẩn đoán chỉ từ một triệu chứng; cần trace và đối chiếu với topology. Một spike traffic cũng có thể do khách hàng thật tăng hoặc background job, nên cần phân loại **first attempts vs retries**.

## 35. Observability: liên kết attempts xuyên toàn bộ request path

Để chẩn đoán, nên ghi nhận:

| Trường | Dùng để làm gì? |
| --- | --- |
| **Logical operation ID** | Gom các attempts thuộc một ý định |
| **Trace ID và span ID** | Liên kết hop trong distributed trace |
| **Client attempt number** | Biết SDK gửi lần thứ mấy |
| **Gateway upstream attempt number** | Biết gateway tự retry bao nhiêu |
| **Service dependency attempt number** | Biết service gọi downstream lặp |
| **Method/route** | Đánh giá ngữ nghĩa lũy đẳng |
| **HTTP status / transport error** | Biết loại lỗi kích hoạt retry |
| **Retry owner/policy ID** | Xác định tầng chịu trách nhiệm |
| **Stop reason** | `SUCCESS`, `TERMINAL`, `DEADLINE`, `BUDGET`, `UNSAFE_RETRY`... |
| **Deadline remaining** | Kiểm tra có retry sau khi caller hết thời gian không |
| **Backoff/Retry-After** | Kiểm tra delay thực tế |
| **Token budget/concurrency** | Phát hiện cạn tài nguyên |
| **Business reference** | Đếm side effect, không chỉ network call |
| **Instance/region** | Phát hiện retry vượt vùng hoặc budget phân tán |

### Attempt ID khác operation ID

```text
Logical operation: OP-101

Client attempt 1: C1
  Gateway attempts: G1, G2
    Service Search attempts: S1, S2

Client attempt 2: C2
  Gateway attempts: G3, G4
    Service Search attempts: S3, S4
```

Attempt ID có thể thay đổi ở mỗi lần gửi; operation ID/idempotency key thường **giữ ổn định cho cùng ý định**.

### Không có một retry-attempt header chuẩn bắt buộc cho mọi hệ thống

Có thể dùng header tracing hoặc metadata nội bộ như `X-Retry-Attempt` nếu hai bên đã thống nhất, nhưng không mặc định mọi server/proxy hiểu nó. Nếu client tự gửi con số từ bên ngoài, không dùng nó làm nguồn quyết định bảo mật hoặc chống trùng mà không kiểm chứng.

### Metrics nên tính

```text
attempts_per_operation
upstream_calls_per_inbound_request
retry_attempts_per_dependency
retry_budget_exhausted_count
overall_deadline_exceeded_count
inflight_requests
first_attempt_success_rate
final_operation_success_rate
business_side_effects_per_operation
```

**First-attempt success** và **final success sau retries** cần phân biệt. Final success cao có thể che một dependency đang yếu và bị cứu bằng lượng retry rất đắt.

## 36. Fault injection: tái hiện khuếch đại mà không gây hại production

Một bài test hữu ích nên tạo được **lỗi đúng vị trí** và đếm attempts tại từng tầng.

### Kịch bản 1 — Dependency luôn trả `503`

Thiết lập giả định:

```text
Client maxAttempts = 3
Gateway maxAttempts = 3
Service Search maxAttempts = 3
Search luôn trả 503
```

Xác minh:

- Client tối đa 3 attempts.
- Gateway tối đa 9 upstream attempts.
- Search tối đa 27 calls.
- Sau khi tắt retry ở hai tầng, Search nhận tối đa 3 calls.
- Không có request mới sau deadline/cancellation.

### Kịch bản 2 — Dependency trả `429 Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

Kiểm tra:

- Không tầng nào tự retry trước 10 giây khi header áp dụng.
- Nếu deadline còn 4 giây, request dừng thay vì cố retry sớm.
- Khi retry budget cạn, không gửi thêm dù còn attempts.
- Gateway không tiêu thụ header rồi tự retry nhiều lần mà client không biết.

### Kịch bản 3 — Timeout sau commit payment

- Provider xác nhận giao dịch.
- Response từ upstream bị mất.
- Gateway nhận timeout.
- Client hoặc gateway thử gửi lại theo chính sách bị kiểm tra.

Kỳ vọng: **không phát sinh charge thứ hai**, client có trạng thái `UNKNOWN/RECONCILING` nếu chưa nhận kết quả, và có thể tìm theo business reference.

### Kịch bản 4 — Fan-out

- Lessons Service gọi 4 dependencies.
- Chỉ Search bị timeout.
- Kiểm tra các nhánh đã thành công **không bị lặp vô ích** khi policy chọn retry riêng Search.
- Đo tổng calls qua cả nhánh, không chỉ một dependency.

### Kịch bản 5 — Cancellation

- Caller hủy trong lúc service chuẩn bị retry.
- Kiểm tra timer dừng, không tạo attempt mới.
- Nếu downstream đã commit tác dụng, trạng thái vẫn được lưu để đối soát.

**Không gây các lỗi cố ý trên hệ thống payment/order production.** Dùng môi trường thử nghiệm và dữ liệu giả.

## 37. Ma trận kiểm thử 36 tình huống

| Ca | Thiết lập/tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | Một tầng có `maxAttempts=3` | Tối đa 3 request ở hop đó |
| T2 | Client 3, gateway 3 | Tối đa 9 calls upstream |
| T3 | Client 3, gateway 3, service 3 | Tối đa 27 calls dependency cuối |
| T4 | Một request đã thành công ngay | Không dùng các retries còn lại |
| T5 | Gateway không retry, service retry 3 | Không bị nhân bởi gateway |
| T6 | Service fan-out 4 nhánh, mỗi nhánh 3 attempts | Đếm đúng 12 calls cho một request service |
| T7 | Gateway retry toàn workflow | Phát hiện cả nhánh đã thành công bị gọi lại |
| T8 | Chỉ retry Search dependency | Các nhánh khác không bị lặp vô ích |
| T9 | `429 Retry-After: 10` | Không retry trước 10 giây |
| T10 | `503 Retry-After` vượt deadline | Dừng attempt mới |
| T11 | `503` không có Retry-After | Backoff+jitter có giới hạn nếu an toàn |
| T12 | `400` từ backend | Không retry |
| T13 | `401` do token sai | Không retry vô hạn; auth flow đúng contract |
| T14 | `409`/`412` | Hòa giải trạng thái, không retry mù |
| T15 | GET read timeout | Có thể retry theo owner/budget |
| T16 | POST payment read timeout | Không tạo charge mới mù |
| T17 | POST có idempotency key | Giữ key/payload/scope |
| T18 | POST key cũ, payload khác | Từ chối mismatch |
| T19 | Idempotency record hoàn tất | Không nhân business effect |
| T20 | Client hủy giữa backoff | Không gửi attempt mới |
| T21 | Deadline hết tại gateway | Không tiếp tục retry downstream không cần thiết |
| T22 | Retry budget service cạn | Dừng dù maxAttempts còn |
| T23 | Circuit breaker OPEN | Không vượt breaker |
| T24 | HALF_OPEN | Chỉ số probe cho phép đi qua |
| T25 | Concurrency limiter đầy | Không tạo thêm in-flight retries |
| T26 | Body stream chỉ đọc một lần | Không replay body sai/thiếu |
| T27 | `307` redirect giữ body | Không tự replay body non-replayable |
| T28 | HTTP/2 stream reset không rõ | Không coi mọi reset là chưa xử lý |
| T29 | `REFUSED_STREAM` đáng tin | Áp quy tắc protocol và budget |
| T30 | SDK có retry ngầm ngoài app | Truy vết tổng attempts thực |
| T31 | Queue redelivery sau side effect | Consumer dedup theo message/business reference |
| T32 | Hedged GET | Đếm extra concurrent calls vào budget |
| T33 | Instance count tăng gấp đôi | Kiểm tra tổng retry budget fleet |
| T34 | Nhiều client cùng nhận 503 | Jitter tránh đỉnh tải đồng bộ |
| T35 | Response thất lạc sau commit | Outcome được đối soát, không báo thất bại chắc chắn |
| T36 | Hệ thống hồi phục | First-attempt success/latency trở lại mức bình thường |

### Không chỉ assert HTTP status

Một test tốt có thể có các assert mô tả:

```text
callsToSearchFor(operationId) <= designedMaximum
totalAttemptsAcrossHops(operationId) <= derivedBound
retryTokensConsumed() <= budget
noAttemptAfterDeadline(operationId)
noRetryAfterCancellation(operationId)
sideEffectsForPayment(transactionRef) <= 1
allRetriesPreserveLogicalOperationIdentity()
serviceDoesNotRetryEntireWorkflowIfOnlySearchFailed()
```

Các dòng là **giả mã kiểm thử**, không phải API sẵn có.

## 38. Checklist rà soát trước khi bật retry ở một tầng mới

- [ ] Đã vẽ call graph gồm client, SDK, proxy, gateway, service, queue và downstream?
- [ ] Đã biết tất cả tầng nào đang retry mặc định?
- [ ] Đã phân biệt `maxAttempts` và `maxRetries` của từng thư viện?
- [ ] Đã chọn retry owner cho từng route/failure mode?
- [ ] Đã tính trần multiplicative amplification ở từng dependency?
- [ ] Đã tính fan-out, cache hit/miss và duplicate work khi retry toàn workflow?
- [ ] Đã định nghĩa max attempts, overall deadline, per-attempt timeout?
- [ ] Đã thiết kế backoff+jitter và `Retry-After` handling?
- [ ] Đã có retry budget, concurrency limits và circuit breaker?
- [ ] Đã phân loại terminal error khác transient error?
- [ ] Đã kiểm tra HTTP method và idempotency contract?
- [ ] Với POST/PATCH, có stable key/reference, fingerprint, TTL và reconciliation?
- [ ] Với body stream, có khả năng phát lại byte/semantic đúng?
- [ ] Đã có cancellation propagation và cơ chế dừng attempt mới?
- [ ] Đã xác định telemetry attempts ở mỗi hop?
- [ ] Đã có fault-injection test trên môi trường an toàn?
- [ ] Đã xác nhận load giảm khi dependency lỗi, thay vì tăng?
- [ ] Đã có quy trình rollback cấu hình retry nếu amplification tăng?

Checklist này hữu ích trong code review hoặc vận hành gateway. Nó **không thay thế tài liệu API hoặc load test** của sản phẩm cụ thể.

## 39. Các hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Mỗi tầng retry tối đa 3 nên tổng tối đa 3.” | Khi lồng nhau có thể thành 27 ở tầng sâu |
| “Retry ở ba tầng độc lập sẽ tăng độ tin cậy.” | Có thể khuếch đại tải, làm backend càng lỗi |
| “GET idempotent nên retry không tốn gì.” | Mỗi attempt vẫn tốn CPU, network, DB, quota |
| “`503` cho phép retry mọi POST.” | Thao tác ghi có thể đã commit; phải kiểm tra an toàn |
| “Gateway biết mọi tác dụng nghiệp vụ của origin.” | Thường không; có thể thiếu ngữ cảnh |
| “Idempotency-Key loại bỏ toàn bộ amplification.” | Nó giúp chống lặp tác dụng, không loại bỏ requests trùng |
| “Cùng JSON là cùng logical operation.” | Hai ý định độc lập có thể cùng payload |
| “Retry budget là maxAttempts.” | Budget giới hạn lượng retry của cả service/nhóm request |
| “Backoff không jitter là đủ.” | Client có thể retry đồng bộ |
| “Jitter cho phép bỏ qua Retry-After.” | Không retry sớm hơn chỉ dẫn server nếu áp dụng |
| “Deadline từng hop bằng deadline tổng là an toàn.” | Có thể làm công việc tiếp tục sau khi caller hết thời gian |
| “Client cancel nghĩa server rollback.” | Không tự bảo đảm rollback |
| “Circuit breaker OPEN vẫn có thể retry để kiểm tra.” | Chỉ probe được policy cho phép |
| “Queue vô hạn hấp thụ mọi overload.” | Chỉ tăng backlog/latency và tiêu tài nguyên |
| “Hedging không phải retry nên không thêm tải.” | Hedging cũng nhân số in-flight calls |
| “HTTP/2 reset luôn nghĩa chưa xử lý.” | Chỉ một số tín hiệu cụ thể có ngữ nghĩa đó |
| “`202` nghĩa POST submit phải retry đến khi job xong.” | Thường poll trạng thái job |
| “Chỉ log status cuối là đủ.” | Cần attempt count ở từng hop và business effects |
| “Chỉ cần đo average latency.” | p95/p99, concurrency và retry storm có thể bị che |
| “Một tầng gần dependency luôn nên retry.” | Khi dependency đang overload, có khi nên fail fast |
| “Thêm timeout cho mỗi retry tự tạo overall deadline.” | Cần một deadline chung xuyên toàn operation |
| “Gateway có thể retry POST bằng body stream nào cũng được.” | Body có thể non-replayable |
| “Cắt Retry-After xuống deadline sẽ an toàn.” | Dừng thay vì retry trước server instruction |
| “Không thấy duplicate order nghĩa không có sự cố retry.” | Traffic vẫn có thể bị nhân rất lớn |
| “Lỗi 429 nên retry nhanh để lấy quota.” | Cần giảm tốc, tôn trọng quota scope |

## 40. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Client, gateway và service mỗi tầng cho tối đa 3 attempts. Trong mô hình retry lồng nhau, số calls tối đa tới dependency cuối là bao nhiêu?

**Câu 2.** Từ câu 1, tổng số requests qua ba hop tối đa là bao nhiêu? Vì sao số đó khác số calls tới dependency cuối?

**Câu 3.** Nếu service fan-out tới 4 dependency, mỗi nhánh tối đa 3 attempts và không có retry phía trên, tổng số calls downstream tối đa là bao nhiêu?

**Câu 4.** Tại sao một request thành công sớm có thể có số attempts thấp hơn phép nhân cực đại?

**Câu 5.** Vì sao retry ở gateway có thể gây lặp lời gọi tới dependency **không lỗi**?

**Câu 6.** Phân biệt traffic amplification và effect amplification.

**Câu 7.** `Idempotency-Key` có loại bỏ hoàn toàn tải retry trên gateway/database không?

**Câu 8.** Vì sao `504 Gateway Timeout` không tự chứng minh upstream chưa commit?

**Câu 9.** Một `GET` lỗi `503`; service có retry riêng, gateway cũng retry. Chọn hai cách giảm amplification.

**Câu 10.** Tại sao cần truyền deadline từ caller xuống các service nội bộ thay vì mỗi tầng tự dùng 8 giây?

**Câu 11.** Một backend bị overload, vì sao retry ngay có thể làm lỗi nặng hơn?

**Câu 12.** `Retry-After: 10` nghĩa chờ bao nhiêu? Nếu deadline còn 3 giây phải làm gì?

**Câu 13.** Backoff+jitter và retry budget giải quyết hai phần khác nhau của vấn đề như thế nào?

**Câu 14.** Circuit breaker ở trạng thái OPEN có nên cho mọi retry đi qua không?

**Câu 15.** Một POST payment timeout rồi app gửi lại cùng body nhưng key mới. Nguy cơ gì?

**Câu 16.** Có thể dùng cùng một idempotency key nguyên văn cho mọi downstream service không? Vì sao cần xem scope/contract?

**Câu 17.** Một upload dùng stream chỉ đọc một lần. Gateway retry có thể gây lỗi kỹ thuật nào?

**Câu 18.** Hedged GET khác retry sau lỗi ra sao và vì sao cần budget?

**Câu 19.** Tại sao queue vô hạn không giải quyết được overload?

**Câu 20.** Nếu 1000 requests ban đầu đều retry 2 lần, có bao nhiêu retries được tạo thêm ở tầng đó trước khi tính gateway/service?

**Câu 21.** Ba số liệu nào giúp chứng minh lỗi đang bị che bởi retry thay vì hệ thống thật sự khỏe?

**Câu 22.** Vì sao một service có thể cần giảm concurrency **ngay cả khi** đã giới hạn retry attempts?

**Câu 23.** Kể năm stop reasons nên ghi trong telemetry.

**Câu 24.** Nêu bốn bước fault injection để kiểm tra không nhân payment effect trong một sự cố timeout sau commit.

### Gợi ý trả lời

1. **27 calls** trong worst-case lồng nhau `3×3×3`.
2. **39 calls** qua ba hop: `3+9+27`; 27 chỉ là tầng sâu nhất.
3. **12 calls**: `4 nhánh × 3 attempts` cho một service request.
4. Vì server có thể thành công ở attempt đầu, lỗi terminal, hết deadline hoặc bị breaker/budget chặn.
5. Retry toàn handler sẽ gọi lại cả những nhánh đã hoàn tất; có thể retry đúng dependency hoặc tắt retry gateway cho failure mode đó.
6. Traffic là requests/calls tăng; effect là tác dụng nghiệp vụ tăng, ví dụ charge hai lần.
7. Không. Duplicate vẫn tiêu mạng, auth, lookup, lock, CPU, quota.
8. Gateway chỉ biết upstream chưa phản hồi đúng hạn; upstream có thể đã xử lý và mất response.
9. Chọn một retry owner; giới hạn một tầng về 1 attempt, kết hợp deadline/budget và retry riêng dependency nếu an toàn.
10. Để những request ở tầng dưới không tiếp tục sinh retries sau khi caller hết thời gian và tránh cộng dồn thời gian.
11. Attempts bổ sung chiếm worker/connection/DB capacity, làm queue dài hơn và thêm timeouts.
12. **10 giây**; không retry sớm để kịp deadline 3 giây, dừng/đối soát theo contract.
13. Backoff+jitter phân tán thời điểm; budget hạn chế tổng lượng retry bổ sung.
14. Không. Chỉ những probe được policy cho phép trong trạng thái thích hợp.
15. Key mới có thể bị hiểu là payment độc lập và tạo charge thứ hai.
16. Không mặc định. Downstream có scope/format/TTL riêng; cần key/reference ổn định theo hợp đồng.
17. Body attempt sau có thể EOF/thiếu hoặc khác; không được tự động coi là retry hợp lệ.
18. Hedging gửi request song song trước khi attempt đầu kết thúc; cũng tăng tải và in-flight calls.
19. Arrival rate vẫn vượt service rate; backlog và timeout chỉ tăng, cần bounded queue/admission control.
20. **2000 retries thêm** ở tầng đó, tổng 3000 attempts nếu tất cả đều dùng hết.
21. Ví dụ first-attempt success thấp, retries/operation cao, final success cao nhưng latency p99 và origin load tăng.
22. Một attempt chậm giữ connection/thread lâu; nhiều in-flight requests có thể làm cạn tài nguyên dù số retry mỗi operation ít.
23. Ví dụ `SUCCESS`, `TERMINAL`, `DEADLINE`, `RETRY_BUDGET_EXHAUSTED`, `CANCELLED`, `UNSAFE_RETRY`, `NON_REPLAYABLE`.
24. Tạo payment mock commit; làm mất response sau commit; kích hoạt paths retry từ gateway/client; đếm charge theo transaction reference và xác minh không lặp, đồng thời kiểm tra trạng thái đối soát.

## Ghi nhớ

- **Retry amplification xảy ra khi nhiều tầng cùng retry lồng nhau.** Với ba tầng, mỗi tầng ba attempts, một ý định có thể gây **27 calls** tới dependency cuối.
- **Tính số calls ở từng hop và fan-out**; không nhầm số attempts client nhìn thấy với tải thực tại origin/downstream.
- **Chọn retry owner rõ theo endpoint/failure mode**, tránh cả client, gateway và service cùng retry toàn workflow một cách không điều phối.
- **Max attempts là cần nhưng chưa đủ.** Overall deadline, retry budget, concurrency limiting, backoff+jitter, `Retry-After` và circuit breaker cùng bảo vệ hệ thống.
- **Timeout/`502`/`503`/`504` không tự chứng minh một POST chưa được xử lý.** Tính lũy đẳng và outcome reconciliation quyết định có được gửi lại hay không.
- **`Idempotency-Key` bảo vệ tác dụng nghiệp vụ**, nhưng duplicate request vẫn gây chi phí. Server và gateway cần điều tiết traffic riêng.
- **Retry đúng dependency có thể giảm công việc lặp**, nhưng trong overload có khi **fail fast** và giảm concurrency mới là lựa chọn an toàn.
- **Deadline/cancellation cần lan truyền**, tránh công việc và retries tiếp tục sau khi caller không còn chờ; không coi client cancel là rollback nghiệp vụ.
- **Quan sát ở từng tầng** bằng operation ID, attempt ID, trace spans, stop reasons và business references để phát hiện amplification thật.
- **Kiểm thử lỗi đúng nơi:** `503` kéo dài, `429 Retry-After`, timeout sau commit, fan-out, budget cạn và hai tầng retry đồng thời.

Trước khi bật retry cho bất kỳ HTTP client, proxy hay service nào, hãy hỏi: **“Tầng nào đang retry lỗi này rồi? Một lần thử ở đây sẽ kích hoạt bao nhiêu calls xuống dưới? Ai giữ deadline và budget? Và request ấy có thật sự an toàn để lặp không?”**. Trả lời được bốn câu hỏi này giúp hệ thống phục hồi từ lỗi truyền tải **mà không tự tạo thêm sự cố do retry**.
