# Nhận diện tác vụ không phù hợp với một response đồng bộ

> **Chương:** Tác vụ dài, bất đồng bộ và webhook  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một hệ thống quản lý đào tạo gửi yêu cầu xuất toàn bộ kết quả học viên của một năm học. Tập dữ liệu có thể lên tới hàng triệu dòng, cần kiểm tra quyền, tổng hợp dữ liệu từ nhiều dịch vụ rồi tạo một tệp tải xuống. Nếu client gọi `POST /v1/reports/export` và chờ đến lúc nhận được cả tệp trong một HTTP response, kết nối có thể bị ngắt giữa chừng, gateway có thể hết thời gian chờ, client có thể đóng trình duyệt, hoặc phía server phải giữ tài nguyên cho hàng trăm yêu cầu tương tự cùng lúc.

Một tình huống khác: client gửi yêu cầu cấp chứng chỉ sau khi học viên hoàn thành khóa học. Việc lưu **yêu cầu cấp chứng chỉ** có thể mất vài chục mili giây, nhưng kiểm tra điều kiện nghiệp vụ, gọi nhà cung cấp chữ ký số và tạo tệp PDF có thể mất lâu hoặc phụ thuộc hệ thống khác. Hệ thống có thể cần trả lời ngay rằng **yêu cầu đã được tiếp nhận**, rồi thông báo khi **quá trình cấp chứng chỉ thực sự hoàn tất**.

Điểm cốt lõi của bài không phải “API nào mất trên 5 giây đều phải async”. Câu hỏi đúng là:

> **Công việc này có thể hoàn thành với độ trễ đủ dự đoán được, an toàn và đúng cam kết trong vòng đời của một request–response HTTP hay không? Nếu không, hợp đồng API cần tách thời điểm tiếp nhận và thời điểm hoàn thành như thế nào?**

Trong `INTEGRATION_API_FUNDAMENTALS`, API được xem như **hợp đồng giao tiếp giữa các hệ thống**, bao gồm HTTP, request–response, dữ liệu, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Khi nhận diện một tác vụ không phù hợp với response đồng bộ, người thiết kế phải nhìn cả **nhu cầu nghiệp vụ của consumer, giới hạn hạ tầng, ranh giới commit, tác dụng phụ, khả năng retry, theo dõi tiến độ và quyền truy cập kết quả**.

Sau bài này, bạn có thể:

1. Phân biệt **request đồng bộ**, **xử lý bất đồng bộ ở mức triển khai**, **tác vụ nền có trạng thái** và **streaming**.
2. Nhận diện dấu hiệu công việc không nên giữ một kết nối HTTP để chờ kết quả: thời gian khó dự đoán, nhiều phụ thuộc, xử lý hàng loạt, chờ người/hệ thống khác, tài nguyên đắt hoặc phải phục hồi sau lỗi.
3. Đánh giá tác vụ bằng **deadline, p95/p99 latency, tail risk, throughput, tải đỉnh, tác dụng phụ và kỳ vọng trải nghiệm** thay vì một con số thời gian tùy tiện.
4. Chọn giữa **đồng bộ**, **bất đồng bộ**, **trả kết quả tức thời nếu kịp rồi chuyển tác vụ nền**, và **streaming** theo đặc điểm công việc.
5. Phác thảo hợp đồng `202 Accepted`, operation ID, status endpoint, trạng thái cuối, polling và webhook mà không nhầm “accepted” với “succeeded”.
6. Tránh tạo tác vụ trùng sau timeout bằng **idempotency**, xác nhận tiếp nhận bền vững và cách đối soát kết quả.
7. Xây dựng checklist và kiểm thử cho tình huống công việc nhanh, chậm, quá tải, mất response, bị thu hồi quyền hoặc phụ thuộc ngoài không khả dụng.

## 1. Một HTTP response có giới hạn vòng đời

Mô hình request–response cơ bản:

```mermaid
sequenceDiagram
    autonumber
    participant C as API Client
    participant G as API Gateway
    participant S as API Service
    participant D as Database / Dependency
    C->>G: HTTP request
    G->>S: Forward request
    S->>D: Thực hiện công việc
    D-->>S: Kết quả
    S-->>G: HTTP response
    G-->>C: HTTP response
```

Để nhận kết quả **trong cùng một response**, nhiều điều phải đồng thời đúng:
- Client còn chờ và có đủ **request timeout budget**.
- Gateway, reverse proxy, load balancer và service không vượt **thời hạn xử lý** của từng tầng.
- Dependency cần thiết phản hồi trong phạm vi deadline còn lại.
- Service có đủ CPU, memory, I/O, connection và worker để xử lý mà không làm nghẽn request khác.
- Kết quả có thể được biểu diễn và gửi đi trong giới hạn response size/băng thông.
- Nếu lỗi giữa chừng, hệ thống có cách xác định công việc đã làm đến đâu.

Khi một điều kiện không thể bảo đảm ổn định, cần cân nhắc **tách tiếp nhận request khỏi xử lý hoàn tất**.

### 1.1. Không phải cứ “code async/await” là API bất đồng bộ về mặt hợp đồng

Một handler có thể dùng `await` để gọi DB không chặn thread. Tuy nhiên, nếu server **chỉ trả HTTP response sau khi toàn bộ công việc hoàn tất**, consumer vẫn thấy **hợp đồng đồng bộ**.

```js
// Sử dụng async trong implementation, nhưng client vẫn chờ kết quả cuối.
app.post("/v1/certificates", async (req, res) => {
  const certificate = await issueCertificateCompletely(req.body);
  res.status(201).json(certificate);
});
```

Ngược lại, tác vụ nền có thể trả một phản hồi tiếp nhận sau khi **ghi nhận công việc bền vững**, rồi cho worker xử lý tiếp:

```js
// Pseudocode về mô hình: việc enqueue phải có cơ chế bền vững thực tế.
app.post("/v1/certificate-requests", async (req, res) => {
  const operation = await acceptOperationDurably(req.body);
  res.status(202)
     .location("/v1/certificate-requests/" + operation.id)
     .json({ operationId: operation.id, status: "PENDING" });
});
```

**Điều consumer quan sát được** mới là tiêu chí phân loại hợp đồng: response chứa kết quả cuối hay chỉ chứa **bằng chứng tiếp nhận cùng cách theo dõi**.

### 1.2. Không cần giữ kết nối HTTP để thực thi công việc kéo dài

Nếu một job đã được tiếp nhận an toàn, nó có thể tiếp tục qua worker, queue hoặc workflow engine dù client đóng tab hoặc mất mạng. Nhưng điều đó chỉ đúng khi hệ thống có **bản ghi operation và cơ chế phục hồi bền vững**; gọi một tác vụ fire-and-forget trong bộ nhớ rồi trả `202` không đủ.

## 2. Bốn kiểu tương tác thường bị gọi chung là “async”

| Kiểu | Client thấy gì? | Tình huống phù hợp | Ranh giới quan trọng |
| --- | --- | --- | --- |
| **Đồng bộ** | Một request, response chứa kết quả cuối. | Đọc chi tiết, validation nhanh, cập nhật đơn giản. | Công việc hoàn thành trước khi response kết thúc. |
| **Bất đồng bộ trong triển khai nhưng response đồng bộ** | Vẫn chờ response cuối, dù server dùng nonblocking I/O. | Gọi DB/network nhanh, handler tối ưu thread. | Không giải quyết deadline của consumer. |
| **Tác vụ nền có operation resource** | Response tiếp nhận nhanh; status/result đọc sau. | Export lớn, xử lý media, tích hợp chờ nhiều hệ thống. | Accepted khác terminal success; có vòng đời job. |
| **Streaming/chunked response/SSE/WebSocket** | Kết nối mở, dữ liệu hoặc sự kiện đến dần. | Kết quả có ý nghĩa ngay từng phần, cập nhật tiến độ thời gian thực. | Kết nối vẫn phải tồn tại; stream không mặc định lưu kết quả bền vững. |

Không chọn mô hình chỉ dựa trên việc ngôn ngữ lập trình hỗ trợ `async` hay có thư viện queue. Bắt đầu từ **kỳ vọng của caller và đặc tính công việc**.

### 2.1. Streaming không thay thế tác vụ nền nếu cần tiếp tục sau khi client ngắt kết nối

Một API có thể stream tiến độ export:

```text
10% → 40% → 80% → 100%
```

Nếu kết nối mất ở 80% và công việc cần tiếp tục, stream tự nó không giải quyết **durable execution, retry, resume hoặc tải kết quả sau này**. Có thể dùng tác vụ nền **kèm** SSE/WebSocket để đẩy tiến độ, không buộc chọn một trong hai.

### 2.2. Trả nhiều dòng dữ liệu chưa chắc là tác vụ nền

Một truy vấn DB trả hàng trăm nghìn dòng có thể được stream có kiểm soát nếu client muốn xử lý theo dòng và công việc không yêu cầu tạo artifact lâu dài. Ngược lại, tạo một báo cáo cần tổng hợp toàn bộ dữ liệu, ký số và lưu file có thể phù hợp hơn với operation resource. Kích thước lớn là **tín hiệu để đánh giá**, không phải tiêu chí duy nhất.

## 3. Dấu hiệu 1 — Thời gian hoàn thành không dự đoán được

Một endpoint có median latency 200 ms nhưng p99 lên tới 90 giây không tương đương endpoint luôn hoàn thành trong 200 ms.

Thời gian có thể biến động do:
- Kích thước dữ liệu mỗi tenant khác nhau;
- Fan-out tới nhiều service;
- Dependency bên ngoài chậm hoặc gặp rate limit;
- Hàng đợi nội bộ và mức tải;
- Lock, contention hoặc giao dịch DB kéo dài;
- Công việc CPU-bound như render video, ký/đóng gói tệp;
- Retry nội bộ, backoff và chờ trạng thái từ bên thứ ba.

### 3.1. Đo median, p95, p99 thay vì chỉ trung bình

Một ví dụ minh họa về latency quan sát được:

| Tác vụ | Median | p95 | p99 | Điều cần xem xét |
| --- | ---: | ---: | ---: | --- |
| GET thông tin chứng chỉ theo ID | 50 ms | 110 ms | 230 ms | Thường có thể synchronous. |
| PATCH ghi chú vận đơn | 90 ms | 240 ms | 600 ms | Có thể synchronous với concurrency check. |
| Xuất bảng điểm nhiều năm | 3 giây | 40 giây | 180 giây | Dễ vượt deadline; nên xem xét job. |
| Gọi đối tác xác minh chứng thư | 1 giây | 25 giây | Không ổn định | Có dependency và trạng thái chưa chắc chắn. |
| Xử lý video buổi học | 45 giây | 8 phút | 25 phút | Rất phù hợp với background job. |

Đây là **số liệu giả định để minh họa cách quyết định**, không phải benchmark hay ngưỡng tiêu chuẩn của HTTP.

### 3.2. “Chỉ đôi lúc chậm” vẫn là vấn đề của hợp đồng

Nếu một phần nhỏ request tạo chứng chỉ kéo dài hơn timeout của gateway, các request này có thể bị ngắt dù service cuối cùng đã hoàn tất. Nếu consumer được thiết kế dựa vào response thành công thì sẽ không biết liệu có nên retry, gây nguy cơ trùng chứng chỉ.

Một phương án là **chuyển toàn bộ loại công việc sang operation resource**, hoặc dùng **hybrid fast path** được hợp đồng hóa rõ ràng, không để đôi lúc trả 201, đôi lúc 504 mà không có cách đối soát.

## 4. Dấu hiệu 2 — Deadline thực nhỏ hơn thời gian hoàn tất có thể xảy ra

Một request đi qua nhiều tầng:

```text
Client timeout
    └── CDN / edge deadline
          └── Load balancer / API gateway timeout
                └── Service request deadline
                      └── Database / external provider deadline
```

Nếu client timeout sau 15 giây nhưng công việc có thể mất 2 phút, **việc nâng service timeout lên 5 phút không khiến client nhận được kết quả**.

### 4.1. Deadline xuyên các tầng không nhất thiết giống nhau

Cần khảo sát:
- Client SDK timeout mặc định/cấu hình;
- Mobile connectivity và browser tab lifecycle;
- Reverse proxy idle/request timeouts;
- Gateway maximum execution duration;
- Load balancer idle timeout;
- Serverless execution timeout, nếu dùng;
- Upstream provider timeout, retry policy;
- Tổng deadline/latency SLO của nghiệp vụ.

Không cần có **một ngưỡng cố định** cho mọi môi trường. Hãy đánh giá **tail latency và khả năng hoàn thành dưới deadline nhỏ nhất của các tầng liên quan**, có dự phòng cho serialization, mạng và dependency.

### 4.2. Một response 504 không nói tác vụ đã rollback

Gateway trả `504 Gateway Timeout` nghĩa gateway không nhận được phản hồi upstream đúng thời hạn theo vai trò của nó. Service phía sau **có thể vẫn đang chạy hoặc đã commit**. Nếu client retry ngay bằng một ý định mới, tác dụng phụ có thể bị lặp.

**Khi outcome của tác vụ quan trọng và khó biết sau timeout, operation ID cùng idempotency đặc biệt có giá trị.**

## 5. Dấu hiệu 3 — Phải gọi nhiều dịch vụ hoặc phụ thuộc một bên ngoài

Ví dụ cấp chứng chỉ:
1. Kiểm tra học viên đã hoàn tất bài học;
2. Kiểm tra điều kiện cấp của tổ chức;
3. Tạo tệp;
4. Yêu cầu nhà cung cấp ký số;
5. Lưu tệp;
6. Gửi email hoặc webhook.

Ngay cả khi từng bước bình thường chỉ mất một giây, tổng độ trễ phụ thuộc vào tất cả các bước. Một dependency chậm hoặc retry vài lần có thể khiến response quá hạn.

### 5.1. Fan-out tăng rủi ro đuôi phân phối

Nếu một request cần đợi **mọi** lời gọi phụ thuộc, thời gian hoàn tất thường bị chi phối bởi nhánh chậm nhất. Khi số nhánh tăng, khả năng có ít nhất một nhánh chậm cũng tăng trong nhiều mô hình. Không có nghĩa mọi fan-out đều phải async, nhưng cần đo **tail latency** chứ không chỉ tổng thời gian trung bình.

### 5.2. Không nên giữ DB transaction trong thời gian chờ provider

Một request đồng bộ không nên mặc định mở transaction DB rồi chờ hàng chục giây để gọi một nhà cung cấp bên ngoài. Điều đó có thể giữ lock/connection lâu, giảm throughput và gây deadlock hoặc timeout. Với workflow nhiều hệ thống, cần xác định **ranh giới transaction và trạng thái nghiệp vụ**; tác vụ nền hoặc saga có thể phù hợp hơn một transaction kéo dài qua nhiều service.

### 5.3. Trạng thái “đã gửi yêu cầu” khác “đối tác đã hoàn tất”

Ví dụ một nhà cung cấp thanh toán nhận lệnh và trả “processing”. API không nên giữ HTTP response của caller vô hạn chỉ để chờ settlement. Có thể công bố tài nguyên thanh toán hoặc operation với trạng thái `PENDING`, `SUCCEEDED`, `FAILED` và một đường đối soát đáng tin.

## 6. Dấu hiệu 4 — Xử lý hàng loạt, CPU-bound hoặc I/O lớn

Những công việc thường cần đánh giá mô hình nền:

| Ví dụ | Nguyên nhân nên cân nhắc async |
| --- | --- |
| Tạo tệp CSV/PDF cho hàng triệu bản ghi | Query, aggregate và lưu artifact có thể lâu; kết quả cần tải sau. |
| Transcode video bài giảng | CPU/GPU cao, nhiều pha xử lý, có progress. |
| Import 100.000 học viên | Validation từng dòng, partial failure, cần báo cáo kết quả. |
| Ký số hàng loạt chứng chỉ | Dependency, quota, rate limit, phí theo thao tác. |
| Xóa dữ liệu theo yêu cầu đã xác minh | Phải xử lý nhiều kho dữ liệu và thời gian retention. |
| Rebuild search index | Nhiều shard và tài nguyên, không phù hợp giữ kết nối. |
| Gửi thông báo hàng loạt | Rate limit, retry, partial success. |
| Đối soát thanh toán cuối ngày | Có thể cần chờ dữ liệu ngoài hệ thống. |

### 6.1. Nếu tác vụ đủ nhỏ và ổn định, đồng bộ thường đơn giản hơn

Một `PATCH` cập nhật một trường với optimistic concurrency có thể hoàn thành trong vài chục mili giây. Biến mọi PATCH thành job sẽ tăng số request, trạng thái, chi phí vận hành và logic client không cần thiết.

**Tiêu chí là chi phí và tính chắc chắn của việc chờ kết quả**, không phải tên hành động “create/update/delete”.

### 6.2. Điều chỉnh page size không thay thế hoàn toàn async

Một endpoint export có thể yêu cầu client tự phân trang rồi ghép file. Điều này có thể phù hợp khi người dùng muốn stream/đồng bộ tập con. Nhưng nếu nghiệp vụ yêu cầu **snapshot nhất quán tại một mốc** hoặc cần aggregate xuyên nhiều nguồn, việc ghép nhiều trang live có thể bỏ sót/trùng dữ liệu. Job tạo snapshot/export ở server thường rõ hơn.

## 7. Dấu hiệu 5 — Công việc phải sống lâu hơn kết nối của client

Một request đồng bộ thường gắn với kết nối đang chờ. Nếu người dùng đóng tab hoặc điện thoại mất mạng, server có thể hủy request, hoặc ngược lại vẫn tiếp tục chạy **mà client không biết**.

Hãy hỏi:
- Công việc **có phải hoàn tất** dù client đóng ứng dụng không?
- Có cần khởi động lại sau crash/deploy/restart không?
- Có phải tiếp tục sau vài phút hoặc vài giờ?
- Có cần người dùng quay lại xem tiến độ/kết quả?
- Có phải tuân thủ quy trình pháp lý/kiểm toán không?
- Có cần gửi thông báo ngoài vòng đời HTTP hiện tại không?

Nếu câu trả lời là “có”, một **operation record bền vững** cùng cơ chế thực thi/phục hồi là ứng viên mạnh.

### 7.1. “Fire-and-forget” trong tiến trình không đủ an toàn

Không nên coi:

```js
startJobInMemory(requestBody); // Không lưu bền vững.
return reply202();
```

là một kiến trúc async đáng tin. Nếu process crash ngay sau `202`, job có thể biến mất trong khi client đã được báo “accepted”. Hợp đồng cần định nghĩa **mốc tiếp nhận bền vững**, chẳng hạn transaction ghi operation + outbox hoặc một durable queue với quy trình đảm bảo tương ứng.

## 8. Dấu hiệu 6 — Cần trạng thái, tiến độ, hủy hoặc kết quả tải xuống

Một công việc chỉ có hai trạng thái “đang gọi HTTP” và “đã có response” là đủ cho nhiều thao tác nhỏ. Với import dữ liệu lớn, client có thể cần biết:
- Đã tiếp nhận bao nhiêu bản ghi?
- Bao nhiêu dòng hợp lệ và không hợp lệ?
- Đang ở bước nào?
- Người dùng có thể hủy không?
- Kết quả cuối là toàn bộ thành công hay thành công một phần?
- Có tệp lỗi để tải về không?
- Khi nào có thể dọn artifact?

Nếu cần những khả năng đó, **operation resource có trạng thái rõ ràng** thường tốt hơn một response kéo dài.

### 8.1. Không nhất thiết phải báo phần trăm

Một task gọi provider ngoài không biết thời điểm xong có thể chỉ báo `PENDING_EXTERNAL_CONFIRMATION`. Đừng hiển thị “99%” giả định rồi đứng yên 20 phút. Có thể dùng **phase** hoặc `processedCount`/`totalCount` khi thực sự biết tổng, cùng thời điểm cập nhật cuối.

### 8.2. Progress chưa đủ để xác nhận success

`progress=100` không tự chứng minh tác vụ đã commit kết quả, publish event và lưu artifact thành công. **Trạng thái cuối** phải theo mốc nghiệp vụ được định nghĩa; progress chỉ là tín hiệu quan sát.

## 9. Dấu hiệu 7 — Việc retry có thể gây tác dụng phụ trùng

Một request tạo vận đơn hoặc hoàn tiền có thể:
1. Được gửi tới API;
2. Ghi thành công vào DB hoặc đối tác;
3. Mất response trước khi đến client;
4. Bị client retry vì nghĩ chưa thành công.

Nếu cùng ý định có thể tạo hai giao dịch, tác vụ cần một **cơ chế định danh ý định/idempotency**, bất kể đồng bộ hay bất đồng bộ. Async thường giúp có **operation ID** để tra cứu nhưng **không tự làm thao tác idempotent**.

### 9.1. Phân biệt ba loại mã

| Mã | Ý nghĩa | Qua retry cùng ý định |
| --- | --- | --- |
| **Request ID** | Một lần HTTP attempt để tra log. | Thường thay đổi mỗi lần gửi. |
| **Idempotency key** | Gắn nhiều attempt với cùng một ý định lệnh theo scope/TTL contract. | **Giữ nguyên** khi retry cùng ý định. |
| **Operation ID** | Định danh tác vụ đã được tiếp nhận và trạng thái nghiệp vụ. | **Giữ nguyên** cho cùng operation được deduplicate đúng. |

Nếu POST trả `202` nhưng response mất, client có thể chưa biết operation ID. Idempotency key hoặc business ID phải giúp tìm/replay **cùng operation**, không tự tạo một operation khác.

### 9.2. API phải định nghĩa retry cùng key với payload khác

Ví dụ client vô tình dùng `Idempotency-Key: export-823` cho hai bộ lọc khác nhau. Server không nên âm thầm nối hai ý định khác nhau vào một job. Một chính sách thường dùng là lưu fingerprint payload/identity và trả lỗi xung đột khi key bị tái sử dụng với nội dung không tương thích, trong phạm vi và thời hạn đã công bố.

## 10. Dấu hiệu 8 — Tải đỉnh và backpressure quan trọng hơn thời gian một request

Ngay cả task bình thường chỉ mất 3 giây, nếu mỗi giây có 1.000 request tạo báo cáo, việc xử lý đồng thời có thể làm nghẽn CPU, DB và dependency.

Một ví dụ:
- Mỗi job cần 2 giây CPU.
- Một worker pool có khả năng xử lý số job hữu hạn.
- Tại thời điểm tải đỉnh, hàng trăm request mới đến cùng lúc.

Nếu giữ mọi request ở trạng thái chờ trong khi thiếu năng lực xử lý, server có thể hết connection/memory hoặc làm suy giảm endpoint quan trọng khác.

Tách **admission** và **execution** cho phép:
- Giới hạn số job đang chạy;
- Đưa job vào queue bền vững theo quota;
- Ưu tiên tác vụ cấp thiết nếu nghiệp vụ cho phép;
- Trả lại trạng thái chờ mà không giữ kết nối;
- Từ chối sớm khi không có khả năng tiếp nhận an toàn;
- Đo thời gian **queue wait** và **execution** riêng.

### 10.1. Async không đồng nghĩa vô hạn năng lực

Queue có thể đầy, consumer lag, worker crash hoặc provider rate limit. **Không trả `202` cho mọi request vô điều kiện** rồi chất đống công việc không có cơ hội hoàn tất. Khi admission bị từ chối, cần mã lỗi rõ, ví dụ `429 Too Many Requests` hoặc `503 Service Unavailable` theo nguyên nhân, cùng retry guidance thích hợp.

### 10.2. Queue time là một phần của thời gian hoàn tất

Người dùng quan tâm **end-to-end completion latency** từ lúc nhấn nút đến lúc có báo cáo, không chỉ thời gian một worker xử lý. Chuyển sang async có thể cải thiện **response latency** và độ tin cậy nhưng không nhất thiết rút ngắn **thời gian hoàn tất nghiệp vụ**.

## 11. Dấu hiệu 9 — Có quyết định hoặc sự kiện nằm ngoài quyền kiểm soát của request

Các workflow như:
- Thanh toán cần xác nhận từ provider;
- Hồ sơ cần người quản trị duyệt;
- Yêu cầu giao hàng chờ hãng vận chuyển;
- Tạo chứng chỉ chờ bên ký số;
- Yêu cầu xóa dữ liệu phải chờ nhiều kho thực thi;

có thể kéo dài hoặc **không có deadline kết thúc chắc chắn**.

Trả response đồng bộ sau khi chờ hết mọi bước có thể không thực tế. Một contract tốt nên tách:
1. **Tiếp nhận yêu cầu** vào hệ thống;
2. **Trạng thái xử lý** theo từng mốc;
3. **Kết quả cuối có thẩm quyền**, kể cả thất bại;
4. **Cách client biết thay đổi**: polling, webhook hoặc cơ chế được hỗ trợ.

**Không biến thời gian chờ lâu thành giả định “cuối cùng sẽ thành công”**. Bất đồng bộ đòi hỏi thiết kế failure states rõ hơn, chứ không bỏ qua lỗi.

## 12. Khi nào vẫn nên chọn response đồng bộ?

Bất đồng bộ tăng độ phức tạp. Không nên áp dụng nếu lợi ích không vượt chi phí.

Giữ đồng bộ thường hợp lý khi:
- Operation nhanh **và đuôi latency nằm trong request budget** với độ tin cậy phù hợp;
- Kết quả cuối cần ngay cho bước tiếp theo, ví dụ đọc chi tiết tài nguyên;
- Không có phụ thuộc dài hạn hoặc retry khó kiểm soát;
- Không cần tiếp tục sau khi kết nối đóng;
- Lượng công việc/response nằm trong giới hạn kỹ thuật;
- Tác dụng phụ có thể commit và trả lời rõ trong một transaction/đơn vị công việc nhỏ;
- Việc có thêm operation resource chỉ làm consumer khó dùng hơn.

### 12.1. Ví dụ đồng bộ hợp lý

```http
PATCH /v1/shipments/shp_501 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
If-Match: "shp_501-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Giao tại quầy lễ tân"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shp_501-v8"

{
  "shipmentId": "shp_501",
  "deliveryNote": "Giao tại quầy lễ tân",
  "version": 8
}
```

Nếu cập nhật nhỏ, response đã xác nhận commit và endpoint có latency ổn định, mô hình đồng bộ vừa đơn giản vừa dễ kiểm thử. Không cần chuyển tất cả cập nhật thành queue.

### 12.2. Trả nhanh không đồng nghĩa nên dùng async

Một hệ thống quá tải có thể trả `202` gần như ngay lập tức, nhưng người dùng phải chờ 3 giờ mới hoàn thành. Nếu nghiệp vụ yêu cầu quyết định ngay tại quầy, **thêm queue không giải quyết mục tiêu sản phẩm**. Cần tối ưu đường xử lý, giảm phạm vi công việc, cải thiện capacity hoặc thay đổi workflow với thỏa thuận nghiệp vụ.

## 13. Bảng quyết định: đồng bộ, hybrid, job hay streaming?

| Đặc điểm công việc | Đồng bộ | Operation/job | Hybrid | Streaming |
| --- | --- | --- | --- | --- |
| Kết quả hoàn tất ổn định trong request budget | **Ưu tiên xem xét** | Thường dư thừa | Có thể không cần | Chỉ khi cần truyền từng phần. |
| Tác vụ đôi lúc nhanh, đôi lúc rất chậm | Dễ timeout | Hợp lý | **Có thể phù hợp** | Nếu kết quả từng phần có ý nghĩa. |
| CPU/GPU hoặc xuất dữ liệu lớn | Có rủi ro giữ request lâu | **Phù hợp** | Có thể có fast path | Phù hợp nếu dữ liệu stream được. |
| Chờ nhiều hệ thống/duyệt thủ công | Không phù hợp | **Phù hợp** | Ít lợi nếu không thể hoàn tất nhanh | Không giải quyết durability. |
| Client có thể ngắt kết nối, vẫn phải xong | Rủi ro outcome không rõ | **Phù hợp** | Cần operation bền vững | Stream đơn thuần chưa đủ. |
| Muốn cập nhật progress liên tục | Không linh hoạt | Polling | Có thể | SSE/WebSocket hoặc stream tiến độ. |
| Cần tải file báo cáo sau | Có thể đắt | **Phù hợp** | Có thể | Stream file nếu không cần lưu lại. |
| Phụ thuộc bên thứ ba trả trạng thái chưa cuối | Dễ hiểu nhầm | **Phù hợp** | Có thể trả kết quả ngay nếu thực sự hoàn tất | Chỉ để thông báo trạng thái. |

### 13.1. Hybrid fast path là gì?

Một số API có thể:
- Nếu công việc hoàn tất trong ngân sách ngắn, trả `200` hoặc `201` với kết quả cuối;
- Nếu chưa hoàn tất nhưng đã tiếp nhận bền vững, trả `202` với operation ID.

Ưu điểm: trải nghiệm nhanh khi công việc đơn giản. Nhưng contract phải công bố **cả hai loại response**, SDK xử lý được cả hai, và phần việc đã bắt đầu phải có **idempotency/trạng thái bền vững** để tránh lỗi khi chuyển từ fast path sang background.

### 13.2. “Prefer: respond-async” là một lựa chọn thỏa thuận, không phép màu

HTTP có các cơ chế ưu tiên như `Prefer: respond-async` trong một số thiết kế API. Nếu provider hỗ trợ, client có thể đề nghị xử lý bất đồng bộ thay vì chờ. Tuy vậy, support cụ thể, status, giới hạn đợi và semantics đều cần được **tài liệu hóa**; không được giả định server nào cũng hiểu hoặc bắt buộc phải làm theo.

## 14. Từ dấu hiệu đến hợp đồng: tách “accepted” và “completed”

Sơ đồ so sánh:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant Q as Durable Operation Store/Queue
    participant W as Worker
    participant D as Business Service
    C->>A: POST /v1/certificate-requests
    A->>A: Auth, validation, admission, idempotency
    A->>Q: Persist operation and durable work
    Q-->>A: Accepted durably
    A-->>C: 202 + Location + operationId + PENDING
    W->>Q: Lease/read operation
    W->>D: Thực hiện cấp chứng chỉ
    D-->>W: Kết quả cuối
    W->>Q: Commit SUCCEEDED/FAILED
    C->>A: GET /v1/certificate-requests/{id}
    A->>Q: Read authoritative status
    Q-->>A: Terminal result
    A-->>C: 200 + processingStatus
```

Sơ đồ minh họa một chiến lược; có thể dùng database + transactional outbox, broker bền vững hoặc workflow service. Không có yêu cầu mọi API phải dùng đúng những thành phần này. Điều bắt buộc nếu đã công bố `202` là **không nói đã tiếp nhận thành công khi thực tế không có cam kết bền vững/khả năng tiếp tục theo điều kiện contract**.

### 14.1. Mốc tiếp nhận bền vững

Một mẫu đáng tin:
1. Authenticate và authorize caller.
2. Validate yêu cầu đủ để quyết định có thể tiếp nhận.
3. Xác định idempotency scope và quota.
4. Ghi **operation record** vào kho bền vững, kèm trạng thái ban đầu và dữ liệu cần xử lý.
5. Bảo đảm công việc **có thể được worker tìm và thực thi** sau sự cố, chẳng hạn outbox trong cùng transaction.
6. Sau khi cam kết tiếp nhận thành công, trả `202`.

**Cảnh báo:** chỉ ghi “status=PENDING” vào DB nhưng không có cơ chế worker nhận lại job sau crash cũng có thể tạo operation treo mãi. Cần recovery/reconciliation.

## 15. HTTP 202 Accepted: ý nghĩa và giới hạn

`202 Accepted` biểu thị request **đã được chấp nhận để xử lý**, nhưng quá trình xử lý **chưa hoàn tất tại thời điểm response**; sau đó công việc có thể thành công hoặc không. HTTP không cung cấp cơ chế gửi lại một **“response cuối” cho cùng request** sau khi kết nối đã khép.

Một response ví dụ:

```http
POST /v1/certificate-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Idempotency-Key: issue-certificate-cmp-8245
Content-Type: application/json

{
  "completionAttemptId": "cmp_8245",
  "templateId": "tmpl_standard"
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_8245
Retry-After: 3
Cache-Control: no-store
X-Request-Id: req_accept_123

{
  "operationId": "cerq_8245",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/certificate-requests/cerq_8245",
  "submittedAt": "2026-11-27T10:00:00Z"
}
```

Các URI, header và tên field là **hợp đồng API minh họa**. `Location` có thể chỉ resource trạng thái theo thiết kế; `Retry-After` được dùng như chỉ dẫn polling nếu provider công bố quy tắc đó, **không** có nghĩa browser hoặc SDK mặc định phải polling.

### 15.1. Phân biệt `200`, `201` và `202`

| HTTP status | Khi thường phù hợp | Điều client không được kết luận |
| --- | --- | --- |
| **200 OK** | Operation đồng bộ đã trả kết quả theo contract; hoặc GET status endpoint thành công. | GET status trả 200 không có nghĩa công việc đã SUCCEEDED. |
| **201 Created** | Tài nguyên thực sự được tạo bởi request theo ngữ nghĩa URI/contract. | Không suy ra mọi downstream đã hoàn tất. |
| **202 Accepted** | Đã tiếp nhận yêu cầu để xử lý, chưa hoàn tất. | Không coi công việc chắc chắn thành công hoặc kết quả cuối đã tồn tại. |
| **204 No Content** | Request đã xử lý thành công và không có body cần trả. | Không phải “tiếp nhận job rồi chưa biết kết quả” trừ khi contract có ngữ nghĩa riêng không nhập nhằng. |

Nếu tài nguyên **job** được tạo bằng POST và client cần theo dõi nó, một số thiết kế có thể dùng `201 Created` cho chính job resource. Phải xác định **đối tượng được tạo** là “job” hay “chứng chỉ cuối”, và không dùng status khiến consumer hiểu sai kết quả. Với request tiếp nhận xử lý chưa hoàn tất, `202` là lựa chọn tự nhiên.

### 15.2. Không báo `202` cho yêu cầu chắc chắn không thể tiếp nhận

Nếu payload không hợp lệ, caller không có quyền, queue đã đầy vượt admission policy hoặc hệ thống không thể lưu operation, API nên trả lỗi tương ứng. `202` không phải “tôi sẽ cố thử nhưng có thể quên job” khi không có cơ chế đảm bảo tiếp nhận.

## 16. Một operation resource phải trả lời những câu hỏi nào?

Một thiết kế trạng thái tối thiểu:

```http
GET /v1/certificate-requests/cerq_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "cerq_8245-v2"

{
  "operationId": "cerq_8245",
  "processingStatus": "RUNNING",
  "phase": "GENERATING_CERTIFICATE",
  "submittedAt": "2026-11-27T10:00:00Z",
  "startedAt": "2026-11-27T10:00:02Z",
  "updatedAt": "2026-11-27T10:00:05Z",
  "result": null,
  "failure": null
}
```

Với response như vậy, client hiểu:
- **Operation nào** đang được theo dõi?
- Trạng thái hiện tại **có phải trạng thái cuối** không?
- Nếu chưa xong, có cần chờ tiếp và theo cách nào?
- Nếu thất bại, mã lỗi máy đọc được là gì?
- Nếu thành công, **resource/result nằm ở đâu**?
- Quyền xem trạng thái có bị giới hạn theo tenant/user không?
- Operation/status/result tồn tại đến khi nào?

### 16.1. State machine minh họa

```mermaid
stateDiagram-v2
    [*] --> PENDING: Accepted durably
    PENDING --> RUNNING: Worker started
    PENDING --> CANCELED: Canceled before execution
    RUNNING --> SUCCEEDED: Business completion
    RUNNING --> FAILED: Terminal failure
    RUNNING --> CANCEL_REQUESTED: Cancellation requested
    CANCEL_REQUESTED --> CANCELED: Stopped safely
    CANCEL_REQUESTED --> SUCCEEDED: Already completed
    CANCEL_REQUESTED --> FAILED: Terminal failure
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
```

Đây là **một chính sách vòng đời minh họa**, không phải chuẩn trạng thái bắt buộc. Có hệ thống cần `WAITING_EXTERNAL`, `PARTIALLY_SUCCEEDED`, `EXPIRED` hoặc `REQUIRES_REVIEW`; ý nghĩa và chuyển trạng thái cần được công bố.

### 16.2. Trạng thái cuối cần có ngữ nghĩa nghiệp vụ

`SUCCEEDED` có thể nghĩa là:
- Chứng chỉ đã được tạo và lưu bền vững;
- Hay chỉ là tệp đã render xong nhưng chưa phát hành;
- Hay bên ký số đã xác nhận;
- Hay notification đã được gửi.

Không thể dùng cùng một tên trạng thái mà để mỗi client hiểu khác. Chốt **cột mốc success cuối** và những bước nào là phụ trợ.

### 16.3. GET operation thành công nhưng task thất bại

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "cerq_8245",
  "processingStatus": "FAILED",
  "failure": {
    "code": "TEMPLATE_UNAVAILABLE",
    "message": "Không thể cấp chứng chỉ bằng mẫu đã chọn."
  },
  "result": null
}
```

`200` ở đây chỉ cho biết **truy vấn trạng thái thành công**. Nghiệp vụ cấp chứng chỉ đã thất bại. Client phải kiểm `processingStatus`, không dùng mỗi HTTP status của lần GET.

## 17. Khi nào kết quả cuối cần một resource riêng?

Nếu job tạo artifact, một cách tổ chức:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "export_8245",
  "processingStatus": "SUCCEEDED",
  "result": {
    "reportId": "rep_8245",
    "downloadUrl": "/v1/reports/rep_8245/download"
  }
}
```

Chỉ khi đã thành công theo contract, endpoint kết quả mới được dùng. Với file lớn:
- Có thể stream file ở download endpoint;
- Có thể dùng object storage và link tải ngắn hạn có scope;
- Phải có chính sách **retention, expiry, quyền download và audit**;
- Tải file có thể là một request đồng bộ ngắn/streaming, dù **tạo file là job nền**.

### 17.1. Không trả file nhạy cảm trực tiếp trong response 202

`202` chủ yếu là acknowledgement. Nếu file chưa tạo, không thể giả vờ có result. Khi có link tải sau này, cần phân biệt **operation resource** với **artifact resource**, và quyền trên cả hai.

### 17.2. Trạng thái công việc và trạng thái tài nguyên cuối không phải một

Một operation tạo shipment có `SUCCEEDED`, nhưng shipment sau đó có thể chuyển `CREATED → IN_TRANSIT → DELIVERED`. Không dùng `operation.status` như nguồn duy nhất để biết trạng thái vận đơn lâu dài. Operation nói **lệnh tạo đã hoàn tất**, resource nói **thực thể đang ở trạng thái nào**.

## 18. Polling: đơn giản, nhưng phải có ngân sách và quy tắc dừng

Polling là cách client gọi status endpoint định kỳ, thường là lựa chọn dễ triển khai khi cần theo dõi một operation.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    C->>A: POST /v1/exports
    A-->>C: 202 + operationId=export_8245
    C->>A: GET /v1/exports/export_8245
    A-->>C: 200 + PENDING
    Note over C: Chờ theo backoff/Retry-After
    C->>A: GET /v1/exports/export_8245
    A-->>C: 200 + RUNNING
    Note over C: Chờ giới hạn
    C->>A: GET /v1/exports/export_8245
    A-->>C: 200 + SUCCEEDED + result URL
    C->>A: GET /v1/reports/rep_8245/download
    A-->>C: Tệp trong phạm vi quyền
```

### 18.1. Những quy tắc nên có

1. Tôn trọng **polling interval tối thiểu** hoặc `Retry-After` nếu API cung cấp.
2. Dùng **backoff, jitter và deadline tổng** để không tạo thác request.
3. Dừng ở terminal status `SUCCEEDED`, `FAILED` hoặc `CANCELED` theo contract.
4. Phân biệt `429`, `503`, timeout mạng với `401`/`403`.
5. Không coi hết deadline polling là job thất bại: đó là **chưa biết kết quả**.
6. Không gửi lại lệnh tạo business job nếu đã có operation ID và chỉ đang chờ.
7. Nếu status endpoint trả `404`, xem xét **quyền, sai ID, retention và contract**, không tự coi job đã thất bại.

### 18.2. Conditional GET có thể giảm tải

Nếu provider hỗ trợ `ETag` cho status resource, client có thể dùng `If-None-Match` để tránh nhận lại body không đổi. `304 Not Modified` không có nghĩa job đã SUCCEEDED; nó chỉ nói representation chưa thay đổi theo ngữ nghĩa cache/validation của resource.

### 18.3. Mã JavaScript minh họa

```js
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function followJob({ operationId, token, maxWaitMs = 60_000 }) {
  const start = Date.now();
  let delayMs = 1_000;

  while (Date.now() - start < maxWaitMs) {
    const response = await fetch(
      "/v1/certificate-requests/" + encodeURIComponent(operationId),
      {
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json"
        }
      }
    );

    if (response.status === 401 || response.status === 403) {
      throw new Error("AUTHORIZATION_FAILURE");
    }
    if (!response.ok) {
      // Production cần phân loại 429/503/transport và Retry-After.
      throw new Error("STATUS_LOOKUP_HTTP_" + response.status);
    }

    const operation = await response.json();
    if (operation.processingStatus === "SUCCEEDED") return operation;
    if (operation.processingStatus === "FAILED") {
      throw new Error(operation.failure?.code ?? "JOB_FAILED");
    }
    if (operation.processingStatus === "CANCELED") {
      throw new Error("JOB_CANCELED");
    }
    if (!["PENDING", "RUNNING", "CANCEL_REQUESTED"].includes(
      operation.processingStatus
    )) {
      throw new Error("UNKNOWN_JOB_STATUS");
    }

    const remaining = maxWaitMs - (Date.now() - start);
    if (remaining <= 0) break;
    await sleep(Math.min(delayMs, remaining));
    delayMs = Math.min(delayMs * 2, 5_000);
  }

  // Không suy ra công việc thất bại từ deadline của client.
  throw new Error("OUTCOME_NOT_YET_CONFIRMED");
}
```

Mã trên chỉ minh họa việc kiểm trạng thái. Chưa có per-request timeout/abort, Retry-After, jitter, token renewal, rate limits và log hỗ trợ. Trong production, một lần `fetch` treo phải bị giới hạn để không phá deadline tổng.

## 19. Webhook: không cần client giữ kết nối để nghe kết quả

Nếu client có endpoint công khai phù hợp, provider có thể gửi **webhook** khi operation đổi trạng thái hoặc hoàn tất.

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer Backend
    participant A as Provider API
    participant W as Provider Worker
    C->>A: POST /v1/certificate-requests
    A-->>C: 202 + operationId
    A->>W: Background processing
    W-->>A: Commit SUCCEEDED + certificateId
    A->>C: POST webhook CertificateIssued
    C-->>A: 2xx acknowledgment
    C->>A: GET operation/resource nếu cần đối soát
    A-->>C: Trạng thái có thẩm quyền
```

Webhook không phải điều kiện bắt buộc của mọi API async. Polling có thể đủ. Một API có thể hỗ trợ cả hai: **webhook để thông báo sớm**, **status GET để xác minh trạng thái hiện tại**.

### 19.1. Webhook không phải “response cuối” của HTTP POST ban đầu

Một webhook là **request HTTP mới từ provider tới consumer**. Nó có request ID riêng, authentication/signature riêng và retry policy riêng. Response `2xx` của consumer xác nhận **đã xử lý/tiếp nhận delivery** theo giao thức webhook; không phải chứng cứ cuối của toàn bộ workflow nghiệp vụ nếu consumer còn xử lý sau.

### 19.2. Webhook có thể bị giao lặp hoặc lệch thứ tự

Provider có thể retry khi không nhận được xác nhận; consumer có thể nhận event `SUCCEEDED` trước một event `RUNNING` đến trễ. Vì vậy payload nên có **event ID**, **operation ID**, thời điểm/phát hành và trạng thái/phiên bản nếu contract hỗ trợ. Consumer phải deduplicate và không ghi lùi trạng thái chỉ vì event đến sau.

### 19.3. Cần xác minh nguồn và chống replay

Không xử lý webhook chỉ vì request body nói `eventType=CertificateIssued`. Cần cơ chế xác thực/kiểm chữ ký, chống replay và kiểm tra thời hạn/timestamp theo giao thức đã thống nhất; hạn chế body size, quyền event và dữ liệu nhạy cảm. Không công khai webhook secret hoặc raw credentials trong log.

### 19.4. Khi webhook không đến

Consumer vẫn nên có **cơ chế đối soát bằng operation ID**, vì webhook có thể bị chặn mạng, hết retry hoặc mất trước khi được xử lý. **Không hứa exactly-once delivery** trừ khi kiến trúc thực sự có bảo đảm phù hợp cho các tác dụng phụ, vốn thường cần idempotent handling.

## 20. Có nên dùng `202` cho mọi request chạm tới queue?

Không. Một backend có thể ghi event bất đồng bộ phục vụ logging/analytics sau một phép ghi đồng bộ đã hoàn tất. Việc tồn tại queue **không tự biến bản chất công việc chính thành async**.

Ví dụ:
- `PATCH /v1/profile` đã commit thay đổi và trả `200`; một event gửi email được enqueue sau.
- `POST /v1/certificate-requests` chỉ ghi yêu cầu; cấp chứng chỉ còn chờ worker, trả `202`.

Hãy hỏi: **“Thao tác nghiệp vụ mà endpoint hứa cho client đã hoàn thành tại thời điểm response chưa?”** Một side effect phụ trợ như email analytics chưa xong có thể không ảnh hưởng định nghĩa success chính, nếu contract và nghiệp vụ cho phép.

### 20.1. Tách mốc cam kết

| Mốc | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Accepted** | Operation record được ghi bền vững. | Server nhận trách nhiệm xử lý theo contract. |
| **Enqueued** | Work item đã nằm trong cơ chế thực thi bền vững. | Worker có thể xử lý; chưa chắc đã chạy. |
| **Started** | Worker nhận lease và bắt đầu. | Chưa chứng minh hoàn tất. |
| **Business committed** | Tạo chứng chỉ thành công ở nguồn chính. | Công việc chính có thể đã SUCCEEDED. |
| **Projection visible** | Danh sách tìm kiếm nhìn thấy chứng chỉ. | Có thể trễ hơn commit. |
| **Notification delivered** | Webhook/email được bên nhận xác nhận. | Có thể tiếp tục trễ và retry; chưa chắc là phần success chính. |

Một API tốt định nghĩa rõ **mốc nào tạo response đồng bộ**, **mốc nào là terminal success**, mốc nào chỉ là thông báo phụ trợ.

## 21. Độ tin cậy: accepted phải gắn với recovery và idempotency

Một tác vụ nền đáng tin thường phải có:
- **Durable admission record** và idempotency key mapping;
- Cách worker nhận job sau restart/crash;
- **Lease/visibility timeout** hoặc cơ chế tương đương để phát hiện worker chết;
- Retry có giới hạn và phân loại lỗi tạm thời/vĩnh viễn;
- Trạng thái dead-letter/review khi không xử lý được;
- Định danh **tác dụng phụ** cho provider ngoài;
- **Audit log** và recovery/reconciliation cho job treo;
- Chính sách dedup, ordering và partial failure.

### 21.1. Queue at-least-once không đảm bảo công việc chỉ chạy một lần

Một worker có thể:
1. Đọc job;
2. Gọi provider và tạo thành công;
3. Crash trước khi ghi ack vào queue;
4. Nhận lại job khi queue redeliver.

Nếu operation làm việc có side effect, worker phải dùng **idempotency ở tầng nghiệp vụ/provider**, hoặc đối soát theo khóa ổn định. `eventId` có thể giúp dedup message, nhưng không thay **business idempotency** cho giao dịch thanh toán/cấp chứng chỉ.

### 21.2. Hai nơi ghi: transaction DB và publish job

Giả sử API ghi operation trong DB rồi publish queue bằng hai bước riêng:
- Nếu DB commit nhưng queue publish thất bại, operation có thể bị treo.
- Nếu queue publish thành công nhưng DB rollback, worker có thể nhận job chưa có record.

Một **transactional outbox** hoặc cơ chế bền vững tương đương có thể phối hợp commit operation và sự kiện cần publish trong một ranh giới transaction. Sau đó cần relay/worker có khả năng retry và dedup; outbox **không tự bảo đảm** exactly-once execution.

### 21.3. Không giữ session HTTP như nguồn trạng thái công việc

Operation ID và tiến độ phải tồn tại ở kho phù hợp; nếu chỉ trong bộ nhớ gắn với socket, deploy/restart có thể mất thông tin. Không coi long-lived socket là nền tảng durable task tracking.

## 22. Admission control và giới hạn tài nguyên

Tách tác vụ nền giúp điều tiết tải nhưng không có nghĩa server nên tiếp nhận mọi lệnh.

Một số quyết định tại thời điểm admission:
- Caller có đủ quyền tạo job không?
- Payload có hợp lệ và trong giới hạn kích thước không?
- Tenant đã vượt **concurrent job quota** hoặc daily quota chưa?
- Có operation cùng idempotency key đang chạy/đã xong không?
- Queue còn năng lực tiếp nhận bền vững không?
- Có phụ thuộc buộc từ chối sớm hay không?
- Có thể công bố ETA/priority mà không hứa quá mức không?

### 22.1. Chọn lỗi theo nguyên nhân

| Trường hợp | Phản hồi thường phù hợp | Ghi chú |
| --- | --- | --- |
| JSON sai hoặc thiếu field | `400 Bad Request` hoặc `422 Unprocessable Content` theo taxonomy. | Không tạo operation nếu chưa hợp lệ. |
| Thiếu/không hợp lệ credential | `401 Unauthorized`. | Có authentication challenge phù hợp. |
| Thiếu quyền hoặc sai tenant | `403 Forbidden`/`404` theo policy. | Không tiết lộ job của tenant khác. |
| Trùng ý định với cùng key/payload | Trả lại operation đã ghi theo contract. | Không tạo job mới. |
| Key bị dùng với payload khác | Có thể `409 Conflict` hoặc lỗi validation phù hợp. | Nêu cách sửa an toàn, không lộ dữ liệu khác. |
| Quá quota/rate | `429 Too Many Requests`. | Có thể kèm `Retry-After`. |
| Nền tảng không thể tiếp nhận bền vững | `503 Service Unavailable` hoặc 5xx phù hợp. | Không trả `202` giả. |
| Operation không còn tồn tại do retention | `404` hoặc `410 Gone` theo hợp đồng. | Cần có đường tra business result nếu phù hợp. |

### 22.2. Thông báo quá tải không đồng nghĩa được retry vô hạn

`429` hoặc `503` có thể đi kèm chỉ dẫn chờ, nhưng client vẫn phải có **retry budget, backoff và deadline**. Nếu request có side effect và chưa rõ server có tiếp nhận hay không, retry cần giữ **idempotency key** trong scope được cam kết.

## 23. Bảo mật và phân quyền của tác vụ dài

Một operation URL như `/v1/exports/export_8245` **không phải capability toàn quyền chỉ vì ID khó đoán**.

Cần kiểm tra:
- Ai được tạo tác vụ?
- Ai được xem trạng thái và lỗi?
- Ai được hủy?
- Ai được tải result, và trong bao lâu?
- Tenant/owner của operation được lưu và kiểm thế nào?
- Nếu quyền của người tạo bị thu hồi trong lúc job chạy, job xử lý theo policy nào?
- Dữ liệu đầu vào hoặc artifact có chứa PII/tài liệu nhạy cảm không?
- Webhook có được gửi tới địa chỉ tùy ý do caller cung cấp không?

### 23.1. Không nhét bearer token vào queue một cách tùy tiện

Token của user có thể hết hạn và có nguy cơ bị lộ trong message/log. Worker thường cần **service identity giới hạn quyền**, kết hợp operation record có actor, tenant, ý định đã được chấp nhận, và chính sách kiểm quyền tại mốc thực thi. Không mặc định “đã có job thì worker được làm mọi thứ”.

### 23.2. Chống truy xuất job xuyên tenant

Client của tenant B không được lấy `GET /v1/exports/export_8245` thuộc tenant A chỉ vì đoán được operation ID. `404` che sự tồn tại hoặc `403` theo policy đều có thể được dùng; điều bất biến là **không trả status/result nhạy cảm ngoài quyền**.

### 23.3. Callback URL không được mở đường SSRF

Nếu cho consumer đăng ký webhook URL, cần chính sách kiểm soát đích, xác minh quyền sở hữu endpoint khi phù hợp, chống SSRF và giới hạn địa chỉ nội bộ/metadata service, xử lý redirect/DNS thay đổi, egress control và secret. **Không tự gọi bất kỳ URL client cung cấp** từ worker có quyền mạng nội bộ.

### 23.4. Download result cần quyền riêng

Một job thành công có thể tạo tệp export chứa dữ liệu nhạy cảm. Không mặc định status URL và download URL có cùng access policy, hoặc một presigned URL không giới hạn thời hạn. Cần TTL, xác thực/phân quyền hoặc capability token phù hợp, log truy cập và xóa artifact theo retention.

## 24. UX và hợp đồng với consumer: “đang xử lý” phải có ý nghĩa

Ở giao diện người dùng:
- Đừng hiển thị “Xuất báo cáo thành công” khi mới nhận `202`.
- Nên hiển thị “Đã tiếp nhận; đang xử lý” và operation ID khi phù hợp.
- Khi hoàn tất, cập nhật “Báo cáo đã sẵn sàng” hoặc “Không tạo được báo cáo” kèm hướng xử lý.
- Nếu user đóng tab, có đường quay lại danh sách tác vụ hoặc thông báo.
- Nếu tác vụ bị chờ lâu, cung cấp trạng thái cuối cùng biết được thay vì spinner vô hạn.

Đối với API backend:
- Document định dạng trạng thái và lỗi business-level;
- Cung cấp correlation/request ID để hỗ trợ tra cứu;
- Không ép consumer giữ một kết nối dài;
- Công bố thời hạn lưu operation/result;
- Có cách đối soát nếu callback hoặc response bị mất.

### 24.1. Đừng hứa ETA không có cơ sở

Có thể cung cấp `estimatedCompletionAt` hoặc thời gian “thường hoàn tất” nếu hệ thống có dữ liệu và mô hình phù hợp, nhưng cần phân biệt **ước lượng** với **deadline được bảo đảm**. Khi task phụ thuộc human approval hoặc provider ngoài, ETA có thể không đáng tin.

### 24.2. Partial success phải là trạng thái được công bố

Với import 10.000 học viên, có thể 9.800 hợp lệ, 200 không hợp lệ. Hợp đồng cần chọn:
- All-or-nothing và `FAILED` nếu có một dòng không hợp lệ;
- Partial success với mã trạng thái riêng, thống kê và file lỗi;
- Commit theo batch có checkpoint.

Không ép mọi trường hợp thành `SUCCEEDED=true` mà thiếu thống kê hoặc `FAILED` mà không biết những gì đã được ghi.

## 25. Hủy tác vụ: request hủy không phải rollback tự động

Một số tác vụ có thể hủy trước khi bắt đầu; một số đã gọi nhà cung cấp không thể hủy chắc chắn.

Ví dụ:

```http
POST /v1/exports/export_8245/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

Có thể trả một response biểu thị **đã nhận yêu cầu hủy**, rồi chuyển operation sang `CANCEL_REQUESTED` nếu worker còn chạy. Không đồng nhất:
- **Cancel requested**: server biết có ý định hủy;
- **Canceled**: xử lý đã dừng theo mốc cam kết và trạng thái được ghi;
- **Already succeeded**: có kết quả cuối trước hoặc trong lúc hủy;
- **Compensation requested**: tác dụng phụ đã xảy ra, cần quy trình bù trừ riêng.

### 25.1. Khi không thể bảo đảm hủy

Một lệnh đã gửi tới hãng vận chuyển có thể tiếp tục xử lý dù API nhận `cancel`. Phải nói rõ điều gì có thể dừng, điều gì chỉ là best effort và client cần tra cứu trạng thái cuối ở đâu.

### 25.2. Quyền hủy có thể khác quyền xem

Một user được phép xem tiến độ export không mặc định được hủy nó. Cần kiểm role/tenant/ownership và audit người yêu cầu hủy.

## 26. Khả năng tương thích khi chuyển từ đồng bộ sang bất đồng bộ

Một breaking change thường bị đánh giá thấp:

Trước đây:
```http
POST /v1/certificates
→ 201 Created + { certificateId, status: "ISSUED" }
```

Sau đó:
```http
POST /v1/certificates
→ 202 Accepted + { operationId, status: "PENDING" }
```

Nếu consumer đang chờ `certificateId` để tiếp tục workflow ngay, thay đổi này có thể làm hỏng SDK, tích hợp, UI và test dù URI/method không đổi.

### 26.1. Những điểm cần migration

- Status code và response schema;
- Cột mốc success của POST;
- Idempotency key scope/TTL;
- URI trạng thái và terminal state;
- Cách polling/webhook và backoff;
- Operation/result retention;
- Quyền xem/hủy/tải kết quả;
- Error code chuyển từ HTTP response ban đầu sang job failure;
- SLO từ response latency sang completion latency;
- SDK cần xử lý cả fast path và async path nếu hybrid.

Có thể dùng version/endpoint mới như `POST /v1/certificate-requests` hoặc lựa chọn opt-in có tài liệu hóa. Đừng bất ngờ đổi `201` thành `202` và cho rằng client sẽ tự hiểu.

### 26.2. Tính ổn định của operation ID

Operation ID cần ổn định đủ lâu cho workflow/đối soát, nhưng không phải tồn tại mãi. Document retention và cách client tìm business resource lâu dài sau khi operation record được dọn. Không dùng request ID ngắn hạn làm mã duy nhất của tác vụ kéo dài.

## 27. Quan sát và SLO: đo hai độ trễ khác nhau

Nếu chuyển API sang job nền, **response latency giảm** nhưng **thời gian hoàn thành công việc** có thể không giảm.

| Metric | Điểm đo | Câu hỏi |
| --- | --- | --- |
| **Admission latency** | Nhận request → `202`/lỗi tiếp nhận. | API có phản hồi nhanh và ổn định không? |
| **Queue wait time** | Accepted → worker start. | Công việc phải chờ bao lâu? |
| **Execution time** | Worker start → terminal status. | Bản thân xử lý tốn bao lâu? |
| **End-to-end completion** | Accepted → SUCCEEDED/FAILED/CANCELED. | Người dùng chờ tổng cộng bao lâu? |
| **Oldest pending age** | Job chưa terminal lâu nhất. | Có job treo vô hạn không? |
| **Admission rejection rate** | `429`/`503` tại admission. | Hệ thống có đang quá tải không? |
| **Retry/dedup rate** | Operation retry và idempotency matches. | Consumer có phải thử lại nhiều không? |
| **Webhook delivery lag** | Terminal event → consumer ack. | Thông báo có đến chậm không? |
| **Artifact availability** | SUCCEEDED → file có thể tải. | Thành công có thật sự dùng được không? |
| **Job failure breakdown** | Failure reason/phase. | Vấn đề ở input, worker, DB, provider hay quota? |

### 27.1. Đừng đo chỉ những job đã thành công

Nếu 99% job hoàn tất trong 30 giây nhưng 1% còn lại **kẹt vô hạn**, metric chỉ đo các job đã xong có thể che vấn đề. Theo dõi **age của pending/running jobs**, dead-letter, retry exhaustion và số lượng trạng thái không rõ.

### 27.2. Một operation ID không nên thành metric label

Gắn `operationId`, `requestId` hoặc `userId` làm metric label gây cardinality rất lớn. Dùng chúng trong log/trace có bảo vệ và theo dõi metric theo route, job type, status, tenant tier hoặc reason category phù hợp, tránh lộ dữ liệu riêng.

### 27.3. SLO completion khác SLO admission

Một API có thể hứa “99,9% yêu cầu nhận phản hồi tiếp nhận trong 500 ms” nhưng chỉ “99% báo cáo hoàn tất trong 10 phút”. Các ngưỡng này là **ví dụ SLO**, phải dựa trên tải và năng lực thực tế; không suy diễn từ HTTP 202.

## 28. Ma trận quyết định theo ví dụ tích hợp

| Tác vụ | Hành vi nên cân nhắc | Lý do | Bằng chứng hoàn tất |
| --- | --- | --- | --- |
| Đọc thông tin một chứng chỉ | Đồng bộ `GET` | Kết quả nhỏ, nguồn đọc nhanh, ít side effect. | HTTP 200 với representation. |
| Sửa ghi chú vận đơn | Đồng bộ `PATCH` + `If-Match` | Ghi nhỏ, kỳ vọng thấy kết quả ngay. | 200/204 sau commit theo contract. |
| Cấp một chứng chỉ có ký số ngoài | Operation nếu thời gian biến động/phụ thuộc ngoài | Không muốn chờ provider vô hạn. | `SUCCEEDED` + certificate ID. |
| Upload tệp video | Upload có thể stream/chunk; xử lý transcode bằng job | Truyền dữ liệu và xử lý media là hai giai đoạn khác nhau. | Video processing operation terminal. |
| Export dữ liệu năm học | Job + result download | Dữ liệu lớn, cần snapshot và artifact. | `SUCCEEDED` + download resource. |
| Gửi 100.000 email | Batch job có progress/partial failure | Quota, retry và delivery không tức thời. | Job outcome có số đã xử lý/lỗi. |
| Kiểm tra field JSON đầu vào | Đồng bộ validation | Có thể từ chối nhanh; không cần job. | 400/422 với lỗi field. |
| Tra giá sản phẩm từ một cache nhanh | Đồng bộ GET | Cần phản hồi trực tiếp, chi phí nhỏ. | 200, cache semantics rõ. |
| Yêu cầu hoàn tiền qua provider chậm | Operation/payment status + idempotency | Kết quả sau timeout có thể không rõ. | Payment outcome từ nguồn có thẩm quyền. |
| Tạo webhook subscription | Có thể đồng bộ tạo resource, sau đó verify async | Tách việc lưu cấu hình với xác minh callback. | Subscription state VERIFIED. |

Bảng là **gợi ý phân loại**, không phải quy tắc bắt buộc. Nếu latency, hạ tầng và cam kết khác, một tác vụ trong bảng có thể chọn mô hình khác nhưng phải giải thích được trade-off.

## 29. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Tác vụ nhanh không bị đưa vào job không cần thiết

```gherkin
Given endpoint sửa ghi chú nhỏ có latency ổn định trong request budget
And nghiệp vụ yêu cầu trả kết quả đã commit ngay
When caller PATCH một shipment hợp lệ
Then API trả kết quả đồng bộ theo contract
And không bắt caller tạo và polling operation vô ích
```

### AC-02 — Export lớn không giữ kết nối tới khi có file

```gherkin
Given export có thể cần nhiều phút và phải tiếp tục khi browser đóng
When caller hợp lệ gửi yêu cầu export
Then API ghi nhận operation bền vững trước khi trả accepted
And trả operationId cùng status URL
And client không cần giữ kết nối POST để tải file cuối
```

### AC-03 — `202` không bị hiểu là business success

```gherkin
Given tác vụ cấp chứng chỉ có nhiều bước xử lý
When API trả 202 với processingStatus PENDING
Then client không kết luận chứng chỉ đã được cấp
And có thể theo dõi operation tới SUCCEEDED hoặc FAILED
```

### AC-04 — GET status trả 200 nhưng task FAILED

```gherkin
Given operation O đã kết thúc với processingStatus FAILED
When client GET /v1/certificate-requests/O
Then HTTP response có thể là 200 theo hợp đồng tra cứu
And body ghi FAILED cùng failureCode ổn định
And client không coi chỉ HTTP 200 là cấp chứng chỉ thành công
```

### AC-05 — Mất kết nối sau accepted không xóa job

```gherkin
Given API đã persist operation O và cam kết worker có thể nhận lại
When kết nối client bị ngắt sau khi admission thành công
Then operation O vẫn tồn tại trong phạm vi retention
And worker có thể tiếp tục hoặc phục hồi theo chính sách
And việc đóng tab không tự hủy công việc
```

### AC-06 — Queue không bền vững không được báo 202

```gherkin
Given operation store hoặc durable enqueue không khả dụng
When client gửi yêu cầu tạo tác vụ mới
Then API không giả vờ đã accepted thành công
And trả lỗi hạ tầng phù hợp theo contract
And không để job mất âm thầm mà client được báo 202
```

### AC-07 — Retry cùng ý định không tạo job thứ hai

```gherkin
Given caller đã gửi POST với idempotency key K
And operation O được tạo nhưng HTTP response bị mất
When caller retry cùng payload và K trong scope/TTL hợp lệ
Then API trả lại O hoặc trạng thái tương ứng theo contract
And không tạo thêm operation/tác dụng phụ chỉ vì retry
```

### AC-08 — Dùng key cũ với payload mới bị phát hiện

```gherkin
Given K đã được gắn với một yêu cầu export theo filter F1
When client gửi cùng K nhưng filter F2 không tương thích
Then API trả lỗi idempotency conflict phù hợp
And không âm thầm nhập hai ý định thành một operation
```

### AC-09 — Polling có giới hạn

```gherkin
Given operation O còn PENDING trong một thời gian dài
When client theo dõi O với retry budget và deadline
Then client áp backoff/Retry-After theo contract
And dừng khi hết ngân sách
And trạng thái hiển thị là chưa xác nhận, không phải chắc chắn FAILED
```

### AC-10 — Webhook delivery lặp không nhân đôi kết quả

```gherkin
Given provider đã phát event E cho operation O
And consumer đã xử lý E thành công
When provider retry delivery cùng event E
Then consumer nhận diện duplicate theo eventId/operationId phù hợp
And không tạo thêm tác dụng phụ nghiệp vụ
```

### AC-11 — Webhook sai chữ ký không được tin

```gherkin
Given consumer chỉ chấp nhận webhook có chứng cứ nguồn hợp lệ
When một request giả mạo mang payload CertificateIssued không có chữ ký đúng
Then consumer từ chối trước khi cập nhật dữ liệu
And không tin eventType/tenantId chỉ vì chúng nằm trong JSON
```

### AC-12 — Job bị hủy không được coi rollback tức thì

```gherkin
Given operation O đã bắt đầu gọi một provider ngoài
When caller yêu cầu cancel O
Then API phản hồi ý nghĩa cancel requested theo contract
And không khẳng định mọi side effect đã rollback khi chưa xác nhận
And client có đường tra cứu trạng thái cuối
```

### AC-13 — Không đọc operation của tenant khác

```gherkin
Given operation O thuộc tenant A
And caller của tenant B biết operationId O
When caller B GET status hoặc result của O
Then API không trả dữ liệu/trạng thái nhạy cảm của tenant A
And yêu cầu được từ chối hoặc ẩn theo policy
```

### AC-14 — Worker chết vẫn có cơ chế phục hồi

```gherkin
Given worker đang xử lý operation O
And worker crash trước khi ghi terminal status
When hệ thống phát hiện lease/heartbeat hết hạn
Then O được phục hồi/retry hoặc chuyển review theo chính sách
And không kẹt RUNNING mãi mà không có cảnh báo
```

### AC-15 — At-least-once delivery không tạo hai giao dịch

```gherkin
Given worker đã gọi provider thành công với business key B
And crash xảy ra trước khi ack queue
When job được giao lại cho worker
Then hệ thống dùng idempotency/đối soát theo B
And không thực hiện thêm một giao dịch ngoài ý định đã nhận
```

### AC-16 — Thời gian queue wait được đo riêng

```gherkin
Given API trả 202 nhanh nhưng worker đang quá tải
When operation chờ lâu trong queue
Then hệ thống đo queue wait và end-to-end completion
And cảnh báo oldest pending age hoặc backlog quá ngưỡng
And không báo công việc đã hoàn tất chỉ vì admission latency tốt
```

### AC-17 — Kết quả được phân quyền khi tải

```gherkin
Given export O đã SUCCEEDED và tạo file chứa dữ liệu tenant A
When người dùng không có quyền tải file truy cập result URL
Then API từ chối theo authorization hiện hành/capability policy
And không xem operationId khó đoán là quyền download
```

### AC-18 — Hybrid response có schema rõ

```gherkin
Given endpoint hỗ trợ cả kết quả đồng bộ và accepted job
When xử lý hoàn tất trong fast-path budget
Then response là 200/201 với result schema đã công bố
When xử lý cần chạy nền
Then response là 202 với operationId/status URL đã công bố
And client SDK phân biệt được hai trường hợp
```

### AC-19 — Failure ở giai đoạn sau được báo qua operation

```gherkin
Given API đã trả 202 khi tiếp nhận task
And một dependency ngoài gây lỗi không thể phục hồi
When worker kết luận task thất bại
Then operation chuyển terminal FAILED kèm failureCode ổn định
And không để caller tin rằng 202 ban đầu bảo đảm success
```

### AC-20 — Không tạo side effect trước khi từ chối admission

```gherkin
Given request không có quyền tạo task hoặc payload không hợp lệ
When API xử lý admission
Then API trả 401/403/400/422 phù hợp theo contract
And không enqueue công việc có tác dụng phụ cho request bị từ chối
```

## 30. Bài thực hành: xuất bảng điểm và cấp chứng chỉ của nền tảng học

**Bối cảnh:** Nền tảng đào tạo phục vụ nhiều tổ chức, hỗ trợ:

```text
GET   /v1/courses/{courseId}
PATCH /v1/courses/{courseId}
POST  /v1/reports/transcripts
GET   /v1/report-operations/{operationId}
GET   /v1/reports/{reportId}/download
POST  /v1/certificate-requests
GET   /v1/certificate-requests/{operationId}
POST  /v1/certificate-requests/{operationId}/cancel
```

- Đọc chi tiết khóa học thường hoàn tất trong 80–200 ms.
- Cập nhật mô tả khóa học thường hoàn tất trong dưới 700 ms với kiểm tra version.
- Báo cáo bảng điểm toàn năm có thể mất từ vài giây đến hàng chục phút, tùy số học viên.
- Cấp chứng chỉ cần gọi dịch vụ ký số, thời gian phản hồi khó dự đoán.
- Khi export hoàn tất, người dùng cần nhận thông báo qua dashboard hoặc webhook.
- Có khách hàng với nhiều tenant; export chứa dữ liệu cá nhân, yêu cầu phân quyền chặt.

Các số thời gian là **dữ liệu giả định phục vụ bài tập**.

### 30.1. Yêu cầu thiết kế

1. Phân loại từng endpoint thành **đồng bộ**, **job nền**, **theo dõi job**, **tải kết quả** hoặc **yêu cầu hủy**; giải thích dựa trên deadline/tác dụng phụ.
2. Viết bảng đánh giá cho export và certificate issuance: median/p95/p99 giả định, client timeout, phụ thuộc, resource cost và các bước không thể hoàn tác.
3. Quy định mốc nào làm `POST /v1/reports/transcripts` đủ điều kiện trả `202`.
4. Định nghĩa operation ID, idempotency key, request ID và ý nghĩa qua retry.
5. Viết response 202 có `Location`, `processingStatus`, `submittedAt` và hướng polling.
6. Chọn tập trạng thái cho report operation và trường hợp **partial success** khi nhiều học viên bị lỗi.
7. Quy định kết quả export nằm ở đâu, tồn tại bao lâu, khi nào được tải, ai được quyền xem.
8. Khi callback webhook thất bại, client có thể đối soát bằng endpoint nào?
9. Mô tả tình huống client không nhận response POST dù server đã tạo operation; client nên làm gì?
10. Thiết kế admission quota cho số job đồng thời/tenant và cách báo `429`/`503`.
11. Đặt mục tiêu đo riêng admission latency, queue wait, execution, terminal failure và result availability.
12. Viết ít nhất bốn tiêu chí Given–When–Then phủ fast path, job bền vững, duplicate retry, sai tenant và dependency timeout.

### 30.2. Ví dụ lời giải cho export

Request:

```http
POST /v1/reports/transcripts HTTP/1.1
Host: api.school.example
Authorization: Bearer ACCESS_TOKEN_REDACTED
Idempotency-Key: transcript-year2026-tenantA-v1
Content-Type: application/json

{
  "academicYear": 2026,
  "courseIds": ["course_101", "course_102"],
  "format": "CSV"
}
```

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/report-operations/rop_2026_001
Retry-After: 5
Cache-Control: no-store

{
  "operationId": "rop_2026_001",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/report-operations/rop_2026_001"
}
```

Sau đó:

```http
GET /v1/report-operations/rop_2026_001 HTTP/1.1
Host: api.school.example
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "rop_2026_001",
  "processingStatus": "SUCCEEDED",
  "result": {
    "reportId": "rep_2026_001",
    "downloadUrl": "/v1/reports/rep_2026_001/download"
  },
  "completedAt": "2026-11-27T10:12:00Z"
}
```

Giả định kết quả được tạo theo một snapshot/report policy đã định nghĩa. **`SUCCEEDED` chỉ đúng nếu artifact thực sự sẵn sàng theo contract**, không phải vì worker vừa bắt đầu upload. Download endpoint vẫn phải kiểm quyền theo tenant, kể cả khi operation đã hoàn thành.

### 30.3. Trường hợp cấp chứng chỉ phức tạp hơn

Nếu dịch vụ ký số bên ngoài đã nhận lệnh nhưng HTTP response bị timeout, worker không được tự tạo một lệnh ký mới không liên kết. Cần **provider request ID, idempotency key hoặc endpoint đối soát** theo hợp đồng nhà cung cấp. Nếu kết quả chưa rõ, operation có thể chuyển `WAITING_EXTERNAL` hoặc một trạng thái có nghĩa tương đương, thay vì tự báo `FAILED` rồi cho client phát lệnh mới gây trùng.

## 31. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Code có async/await nên API đã là async.” | Client vẫn chờ response cuối và gặp timeout. | Phân biệt concurrency của implementation với API contract. |
| “Tác vụ nào trên 5 giây cũng phải trả 202.” | Áp ngưỡng võ đoán không theo latency budget. | Dựa vào tail latency, deadline, side effects và nhu cầu consumer. |
| “Tăng timeout là đủ.” | Client/proxy khác vẫn ngắt, giữ tài nguyên lâu. | Đánh giá toàn đường request và mô hình tác vụ. |
| “202 nghĩa job chắc chắn SUCCEEDED.” | UI/SDK đánh dấu sai nghiệp vụ. | 202 là accepted, terminal outcome theo status resource. |
| “200 GET status nghĩa business thành công.” | Bỏ qua `processingStatus=FAILED`. | Đọc status/failureCode. |
| “Queue luôn làm job nhanh hơn.” | Queue wait tăng, total completion có thể dài. | Đo admission và end-to-end riêng. |
| “Chỉ publish message trong RAM rồi trả 202 là đủ.” | Crash mất job đã báo accepted. | Durable admission và recovery. |
| “Mất response thì cứ POST lại với key mới.” | Tạo tác dụng phụ trùng. | Giữ idempotency key cho cùng ý định/đối soát. |
| “Operation ID giống request ID.” | Không thể theo workflow qua retry. | Request ID cho attempt, operation ID cho job. |
| “Đã có operation ID thì tự động idempotent.” | Hai job có thể tạo cùng side effect. | Idempotency cả ở admission và worker/provider. |
| “At-least-once message không gây duplicate.” | Worker chạy lại sau crash. | Dedupe + business idempotency. |
| “Không cần status endpoint nếu có webhook.” | Mất webhook gây trạng thái không rõ. | Có đường đối soát đáng tin nếu nghiệp vụ cần. |
| “Webhook là response cuối của POST.” | Nhầm hai HTTP exchange độc lập. | Webhook là request mới với auth/retry/ID riêng. |
| “Tải file bằng URL khó đoán là đủ an toàn.” | Rò dữ liệu tenant khác. | Authorization/capability expiry/retention. |
| “Cancel request đồng nghĩa rollback xong.” | Provider có thể đã thực hiện. | Phân biệt cancel requested và terminal canceled. |
| “Progress 100% nghĩa job đã commit.” | Báo success quá sớm. | Chốt terminal state theo mốc nghiệp vụ. |
| “Chỉ đếm job đã hoàn tất để đo SLO.” | Job treo không được tính. | Theo dõi backlog/oldest pending age. |
| “Chuyển 201 sang 202 không phá client.” | Client cũ không có code polling. | Quản trị thay đổi status/schema và migration. |
| “Mọi endpoint có queue đều phải trả 202.” | Làm phức tạp tác vụ đã commit đồng bộ. | Phân biệt tác vụ chính với side effect phụ trợ. |
| “Dùng SSE/WebSocket là không cần lưu job.” | Mất kết nối là mất trạng thái. | Streaming tiến độ và durability là hai vấn đề riêng. |
| “Từ chối quá tải sau khi đã enqueue cũng được.” | Công việc đã chạy dù client nghĩ bị từ chối. | Chốt admission và side effects trước khi phản hồi. |

## 32. Checklist nhận diện và thiết kế tác vụ bất đồng bộ

- [ ] Đã mô tả **hành động nghiệp vụ chính** và mốc hoàn tất mà client cần.
- [ ] Đã đo median, p95, p99 và độ biến động thay vì chỉ dùng thời gian trung bình.
- [ ] Đã khảo sát timeout/deadline từ client qua gateway tới dependency.
- [ ] Đã xem xét network loss, tab/mobile disconnect và client retry.
- [ ] Đã xác định tác vụ có CPU/GPU lớn, I/O lớn, hàng loạt hoặc nhiều dependency hay không.
- [ ] Đã đánh giá nhu cầu tiếp tục sau crash, restart hoặc deploy.
- [ ] Đã xem xét partial success, progress, cancellation, artifact và notification.
- [ ] Đã xem xét tác dụng phụ không thể rollback và nhu cầu đối soát.
- [ ] Đã đánh giá tải đỉnh, queue capacity, tenant quota và admission control.
- [ ] Đã giải thích vì sao chọn **sync, async, hybrid hoặc streaming**.
- [ ] Nếu giữ sync, có kết quả cuối trong request budget với SLO phù hợp.
- [ ] Nếu dùng async, có **durable acceptance** trước khi trả `202`.
- [ ] Operation có ID ổn định, trạng thái, terminal outcomes và nguồn trạng thái có thẩm quyền.
- [ ] Response `202` công bố status URL và schema dễ dùng; không giả business success.
- [ ] Client có đường GET operation và hướng polling/backoff/deadline.
- [ ] Nếu có webhook, có authentication/signature, event ID, retry policy và cách đối soát.
- [ ] Idempotency key và payload fingerprint được áp tại admission, không tạo job trùng.
- [ ] Worker có recovery, lease/retry policy, dedup và bảo vệ side effects.
- [ ] Tác vụ tích hợp ngoài có provider correlation/idempotency để xử lý timeout không rõ kết quả.
- [ ] Có chính sách cancellation và partial success không hứa rollback quá mức.
- [ ] Có phân quyền theo tenant cho tạo, xem, hủy và tải result.
- [ ] Token/callback URL/PII trong queue, log và artifact được bảo vệ.
- [ ] Có retention, expiry và phương án tra cứu business result sau khi operation hết hạn.
- [ ] `429`/`503` được dùng đúng khi không thể tiếp nhận bền vững, không báo `202` giả.
- [ ] Đã phân biệt admission SLO với completion SLO và alert job kẹt.
- [ ] Đã đánh giá compatibility nếu thay status 200/201 bằng 202 hoặc thêm hybrid response.
- [ ] Có acceptance tests cho timeout, crash, duplicate retry, sai tenant, webhook, polling và kết quả cuối.
- [ ] Có runbook khi job `PENDING`/`RUNNING` quá lâu, provider không phản hồi hoặc kết quả chưa rõ.

**Ghi nhớ:** một tác vụ **không phù hợp với response đồng bộ** khi kết quả của nó **khó hoàn tất đáng tin trong deadline request**, cần sống lâu hơn kết nối, tiêu thụ nhiều tài nguyên, có nhiều dependency hoặc cần trạng thái/khả năng đối soát riêng. Giải pháp không chỉ là “đẩy vào queue và trả 202”: phải tách **tiếp nhận bền vững** khỏi **thành công nghiệp vụ**, định nghĩa operation và terminal states, cho client theo dõi/nhận thông báo, đồng thời giữ idempotency, phân quyền và phục hồi sau lỗi. Chỉ khi các cam kết đó rõ ràng, API mới có thể đổi từ chờ đồng bộ sang xử lý bất đồng bộ mà vẫn đáng tin cậy và tương thích với hệ thống tích hợp.
