# Tăng thời gian chờ (backoff), thêm độ lệch ngẫu nhiên (jitter)

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích tại sao **retry ngay lập tức** có thể khiến một dịch vụ HTTP đang quá tải bị quá tải nặng hơn.
2. Phân biệt **fixed delay**, **linear backoff**, **exponential backoff**, **capped exponential backoff** và các biến thể **jitter**.
3. Tính thời gian chờ cho từng lần retry theo một chính sách có `baseDelay`, `maxDelay`, số lần thử và bộ sinh số ngẫu nhiên.
4. Hiểu vì sao **backoff giúp giảm tần suất yêu cầu từ một client**, còn **jitter giúp phân tán thời điểm thử lại giữa nhiều client**.
5. Kết hợp backoff/jitter với `Retry-After` dạng số giây hoặc HTTP-date, đặc biệt sau `429 Too Many Requests` và `503 Service Unavailable`.
6. Giữ **overall deadline**, giới hạn attempts và retry budget; không ngủ hoặc gửi lại khi người gọi đã hủy.
7. Xác định khi nào **không được retry**, dù có thuật toán chờ tốt: lỗi input cố định, lỗi cấu hình, `POST` không được chống lặp, body không thể phát lại, hoặc kết quả xử lý chưa chắc chắn.
8. Xây ví dụ Java `HttpClient`, thực hành bằng `curl` và kiểm thử lịch retry bằng đồng hồ/bộ sinh số ngẫu nhiên có thể kiểm soát.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module giải thích hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; từ đó đọc cache, redirect, content negotiation và lỗi truyền tải cho đúng ngữ nghĩa. Trong bài này, trọng tâm là **khoảng cách thời gian giữa những lần thử lại**, chứ không chỉ việc “có thử lại hay không”.

> **Nguyên tắc:** **Backoff** cho hệ thống thời gian hồi phục; **jitter** tránh nhiều client cùng trở lại một lúc. Cả hai **không biến một thao tác không lũy đẳng thành an toàn**, cũng **không thay thế deadline, giới hạn attempt hoặc `Retry-After`**.

---

## 1. Bài toán: nhiều client cùng gặp `503`

Hãy tưởng tượng một API đọc bài học có 10.000 client đang truy cập:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Trong lúc server quá tải, nhiều request nhận:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"title":"Service Unavailable","status":503}
```

Nếu mọi client lập tức thử lại, API nhận thêm một đợt tải lớn đúng lúc chưa phục hồi. Lỗi tiếp diễn, client tiếp tục retry, tạo vòng lặp:

```text
Server quá tải
    -> nhiều HTTP 503
    -> client retry ngay
    -> server nhận thêm tải
    -> thêm HTTP 503
    -> client lại retry
```

Đây là một dạng **retry storm** hoặc **positive feedback** trong sự cố phân tán.

### Một client “lịch sự” vẫn có thể gây đợt tải tập trung

Giả sử tất cả client đều dùng lịch chờ cố định:

```text
503 -> chờ đúng 1 giây -> retry
```

Lịch retry của chúng vẫn có thể đồng bộ vì cùng bắt đầu từ một đợt lỗi. Server nhận một đợt yêu cầu vào giây thứ nhất, một đợt tiếp theo vào giây thứ hai, v.v. Backoff cố định giải quyết việc **không retry liên tục**, nhưng chưa giải quyết tình trạng **cùng thời điểm**.

**Đó là lý do jitter được kết hợp với backoff.**

## 2. Backoff là gì? Jitter là gì?

**Backoff** là chính sách **trì hoãn** trước khi thực hiện một lần retry. Khoảng chờ có thể cố định, tăng tuyến tính hoặc tăng theo hàm mũ.

**Jitter** là thành phần ngẫu nhiên được thêm vào hoặc dùng để chọn độ trễ trong một khoảng, giúp các client không dùng cùng một lịch retry cứng nhắc.

| Thành phần | Mục đích chính | Ví dụ |
| --- | --- | --- |
| Không có backoff | Thử lại ngay | 0 ms giữa hai attempt |
| Fixed delay | Giảm tốc độ retry của một client | Mỗi lần chờ 500 ms |
| Exponential backoff | Chờ lâu dần nếu lỗi liên tục | 200 → 400 → 800 → 1600 ms |
| Capped exponential | Ngăn delay tăng vô hạn | Tăng dần, không quá 5000 ms |
| Full jitter | Phân tán delay trong toàn khoảng | Ngẫu nhiên từ 0 đến cap |
| Equal jitter | Giữ một phần delay tối thiểu, ngẫu nhiên phần còn lại | Từ cap/2 đến cap |
| Decorrelated jitter | Delay phụ thuộc delay lần trước và số ngẫu nhiên | Chọn ngẫu nhiên theo giới hạn thích ứng |

Backoff và jitter trả lời **“đợi bao lâu trước một retry đã được cho phép?”**. Chúng không trả lời đầy đủ **“request có được phép retry không?”**. Câu hỏi thứ hai cần ngữ nghĩa HTTP method, trạng thái, loại lỗi mạng và hợp đồng API.

### Một phép so sánh đời thường

Nếu một cửa hàng đang quá đông:

- **Không backoff:** ai bị từ chối cũng quay lại ngay.
- **Backoff không jitter:** mọi người hẹn đúng 10:00, 10:05, 10:10 nên tiếp tục ùn tắc.
- **Backoff có jitter:** mỗi người quay lại vào một thời điểm khác trong khoảng được phép, giảm xác suất dồn thành một hàng.

Phép so sánh giúp hiểu bản chất, nhưng thuật toán thật còn phải xét `Retry-After` và ngân sách thời gian của mỗi client.

## 3. Xác định số thứ tự retry trước khi tính delay

Một nguồn lỗi phổ biến là **lệch chỉ số một đơn vị**.

Trong bài này ta quy ước:

```text
Attempt 1: lần gửi ban đầu, không có delay trước đó.
Retry 1:  attempt 2, có delay đầu tiên.
Retry 2:  attempt 3, có delay thứ hai.
Retry 3:  attempt 4, có delay thứ ba.
```

Đặt:

- `r = 1`: lần retry thứ nhất.
- `r = 2`: lần retry thứ hai.
- `r = 3`: lần retry thứ ba.
- `B`: độ trễ cơ sở (*base delay*).
- `C`: độ trễ tối đa của chính sách (*maximum delay*).

Khi dùng công thức hàm mũ, ta chọn:

```text
cap(r) = min(C, B * 2^(r - 1))
```

Như vậy retry đầu tiên có cap `B`, không phải `2B`.

Nếu một thư viện định nghĩa chỉ số bắt đầu từ 0, nó có thể viết:

```text
cap(k) = min(C, B * 2^k), với k = r - 1
```

Hai biểu thức tương đương **khi cùng quy ước chỉ số**. Đừng sao chép công thức mà không kiểm tra thư viện tính attempt và retry thế nào.

## 4. Fixed delay: đơn giản nhưng dễ đồng bộ

Ví dụ:

```text
delay(r) = 500 ms, với mọi r
```

Lịch thực hiện nếu server trả lỗi gần như tức thì:

```text
t = 0 ms:    attempt 1
t = 500 ms:  attempt 2
t = 1000 ms: attempt 3
t = 1500 ms: attempt 4
```

### Ưu điểm

- Dễ tính toán, kiểm thử và giải thích.
- Phù hợp với lỗi dự kiến phục hồi trong khoảng thời gian ngắn và tải nhỏ.
- Có thể hữu ích khi có một server/thành phần nội bộ đã giới hạn concurrency.

### Nhược điểm

- Nhiều client có cùng lịch dễ **retry đồng bộ**.
- Khi server còn lỗi, tần suất retry **không giảm** theo số lần thất bại.
- Cần giới hạn `maxAttempts` và deadline; fixed delay không tự ngăn retry vô hạn.

**Fixed delay không sai trong mọi trường hợp**, nhưng với sự cố diện rộng ở API công khai, thường cần cân nhắc exponential backoff và jitter.

## 5. Linear backoff: tăng đều khoảng chờ

Một chính sách tuyến tính minh họa:

```text
delay(r) = min(C, B * r)
```

Với `B=200 ms`, `C=2000 ms`:

| Retry thứ | Delay tuyến tính |
| --- | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 600 ms |
| 4 | 800 ms |
| 5 | 1000 ms |
| 6 | 1200 ms |

Linear backoff làm tần suất retry giảm dần nhưng chậm hơn exponential backoff khi số lần lỗi tăng liên tục.

### Khi nào cân nhắc?

- Hệ thống có khối lượng retry nhỏ và đặc tính phục hồi có thể dự đoán.
- API yêu cầu tăng chờ vừa phải.
- Không muốn trần hàm mũ tăng quá nhanh với một tác vụ được phép thử nhiều lần.

Dù chọn linear hay exponential, nếu **mọi client dùng cùng các con số và cùng thời điểm bắt đầu**, vẫn có nguy cơ đồng bộ. Jitter giải quyết điểm đó.

## 6. Exponential backoff: trần delay tăng theo hàm mũ

Công thức không jitter:

```text
delay(r) = min(C, B * 2^(r - 1))
```

Chọn `B = 200 ms`, `C = 3200 ms`:

| Retry thứ `r` | Delay nếu không có jitter |
| --- | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1600 ms |
| 5 | 3200 ms |
| 6 | 3200 ms |
| 7 | 3200 ms |

### Vì sao tăng theo cấp số nhân?

Khi server liên tục lỗi, việc đợi lâu hơn giữa các lần thử giúp:

- Giảm tải retry không có ích trong lúc sự cố chưa được sửa.
- Cho autoscaling, failover hoặc khởi động lại đủ thời gian diễn ra.
- Bớt chiếm kết nối, CPU, thread và quota downstream.
- Làm giảm số request “thăm dò” khi lỗi kéo dài.

**Không nên hiểu exponential backoff là dự báo chính xác lúc server sẽ hồi phục.** Đó là chính sách phân phối rủi ro/tải dựa trên giả định lỗi có thể tạm thời.

### Vì sao phải có cap?

Nếu không có `C`, độ trễ tăng rất nhanh:

```text
B = 200 ms

retry 1:    0,2 giây
retry 5:    3,2 giây
retry 10: 102,4 giây
retry 15: 3276,8 giây
```

Với request tương tác, những độ trễ rất lớn không còn hợp lý. Trần delay giữ khoảng chờ ở mức được thiết kế; **deadline tổng** mới quyết định có tiếp tục đợi hay không.

### Tránh overflow

Trong Java hay ngôn ngữ dùng số nguyên giới hạn, `B * 2^(r-1)` có thể overflow khi `r` lớn. Cách cài đặt cần:

- Chặn `r` bằng số attempts tối đa.
- Nhân có kiểm tra overflow hoặc dùng saturating arithmetic.
- Giới hạn ở `C` **trước** khi phép nhân vượt miền biểu diễn.

Không để số nguyên overflow tạo delay âm rồi vô tình retry ngay.

## 7. Jitter giải quyết hiện tượng “thundering herd”

Giả sử có 1000 client cùng nhận `503` lúc 12:00:00.

Nếu chúng dùng exponential backoff **không jitter**, lịch có thể gần nhau:

```text
Client A: 12:00:00.200 -> 12:00:00.600 -> 12:00:01.400
Client B: 12:00:00.200 -> 12:00:00.600 -> 12:00:01.400
Client C: 12:00:00.200 -> 12:00:00.600 -> 12:00:01.400
...
```

Những con số là lịch lý tưởng hóa khi response xảy ra nhanh và các client bắt đầu cùng lúc. Trong hệ thống thực, network latency cũng gây phân tán, nhưng không nên dựa vào nó để chống đồng bộ.

Khi thêm jitter, mỗi client chọn một delay khác nhau:

```text
Retry thứ nhất, cap 200 ms:
Client A chọn  23 ms
Client B chọn 176 ms
Client C chọn  91 ms

Retry thứ hai, cap 400 ms:
Client A chọn 301 ms
Client B chọn  45 ms
Client C chọn 388 ms
```

Đây là các giá trị **minh họa**, không phải kết quả đo hay một chuỗi seed thực tế.

### Sơ đồ trực quan

```mermaid
flowchart LR
    A[1000 client cùng gặp 503] --> B{Chính sách}
    B --> C[Exponential không jitter]
    B --> D[Exponential có jitter]
    C --> E[Nhiều client thử lại quanh cùng một mốc]
    D --> F[Client thử lại rải trong một khoảng]
    E --> G[Đỉnh tải mới có thể xuất hiện]
    F --> H[Giảm xác suất đỉnh tải đồng bộ]
```

Jitter **không bảo đảm** không có hai client cùng retry ở một thời điểm; nó làm giảm sự tập trung có hệ thống khi có đủ độ phân tán và cách lấy ngẫu nhiên phù hợp.

## 8. Full jitter: chọn ngẫu nhiên trong toàn khoảng

Với full jitter:

```text
cap(r)   = min(C, B * 2^(r - 1))
delay(r) ~ Uniform(0, cap(r))
```

Ký hiệu `Uniform(a, b)` nghĩa là chọn một giá trị theo phân phối đều trong khoảng từ `a` đến `b` theo quy ước rời rạc/liên tục của implementation.

Ví dụ:

| Retry thứ | Cap | Khoảng full jitter |
| --- | ---: | --- |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1600 ms | 0–1600 ms |
| 5 | 3200 ms | 0–3200 ms |

### Ưu điểm

- Phân tán rất tốt các lần retry trong trần delay.
- Dễ cài đặt và dễ mô phỏng.
- Giảm độ trễ kỳ vọng so với việc luôn đợi đúng cap, trong khi vẫn có khoảng nghỉ lớn cho một phần client.

### Một điểm đánh đổi

Full jitter có thể chọn giá trị **gần 0**, thậm chí 0 theo cách lấy mẫu số nguyên. Với một nhóm client hoặc API rất nhạy với đợt tải tức thời, chính sách có thể bổ sung **minimum delay** hoặc cân nhắc equal jitter.

Nếu API cung cấp `Retry-After`, không để giá trị ngẫu nhiên 0 rút ngắn thời gian chờ tối thiểu được server chỉ dẫn.

### Giá trị kỳ vọng

Với phân phối đều liên tục từ 0 đến cap:

```text
E[delay] = cap / 2
```

Đây là một nhận xét thống kê về **một lần chọn**. Nó không phải lời hứa rằng mọi client sẽ đợi đúng cap/2, và không nói gì về tỷ lệ phục hồi thật sự của server.

## 9. Equal jitter: giữ lại một phần độ trễ tối thiểu

Một biến thể phổ biến:

```text
cap(r)   = min(C, B * 2^(r - 1))
delay(r) = cap(r)/2 + Uniform(0, cap(r)/2)
```

Như vậy delay thuộc khoảng:

```text
[cap(r)/2, cap(r)]
```

Ví dụ:

| Retry thứ | Cap | Khoảng equal jitter |
| --- | ---: | --- |
| 1 | 200 ms | 100–200 ms |
| 2 | 400 ms | 200–400 ms |
| 3 | 800 ms | 400–800 ms |
| 4 | 1600 ms | 800–1600 ms |

### Tại sao dùng equal jitter?

- Tránh việc chọn gần 0 quá thường xuyên.
- Giữ một phần backoff tối thiểu, phù hợp khi backend thực sự cần khoảng nghỉ.
- Vẫn phân tán request trong nửa trên của khoảng.

### Đánh đổi

- Khoảng jitter hẹp hơn full jitter nên độ phân tán thấp hơn.
- Độ trễ trung bình cao hơn: với trường hợp liên tục lý tưởng, `E[delay]=3*cap/4`.

Không có một biến thể luôn tối ưu cho mọi tải, thời gian phục hồi và yêu cầu latency. Nên chọn theo **mục tiêu vận hành, giới hạn sản phẩm và kết quả thử tải**.

## 10. Decorrelated jitter: delay mới phụ thuộc delay trước

Một thiết kế khác dùng độ trễ ngẫu nhiên có tương quan với delay trước đó:

```text
prev = B
delayNext = min(C, Uniform(B, 3 * prev))
prev = delayNext
```

Đây là **một biến thể minh họa** thường gọi là *decorrelated jitter*. Cần xác định rõ cách áp dụng min/cap và khoảng lấy mẫu trong code thật.

Ví dụ `B=200 ms`, `C=3000 ms`:

```text
Khởi đầu prev = 200 ms

Retry 1: lấy mẫu từ [200, 600]  -> ví dụ 410 ms
Retry 2: lấy mẫu từ [200, 1230] -> ví dụ 900 ms
Retry 3: lấy mẫu từ [200, 2700] -> ví dụ 730 ms
Retry 4: lấy mẫu từ [200, 2190] -> ví dụ 1750 ms
```

Giá trị mới **không bắt buộc tăng đơn điệu**. Điều này khác lịch exponential có cap cố định cho từng retry.

### Khi nào cân nhắc?

- Một client retry nhiều lần và muốn phân tán hơn lịch delay cố định.
- Hệ thống đã chọn chính sách điều chỉnh theo delay trước đó.
- Có đủ dữ liệu tải/latency để đánh giá hành vi.

### Giới hạn cần lưu ý

- Việc phụ thuộc `prev` làm kiểm thử/cấu hình phức tạp hơn.
- Chọn `B`, `C` không phù hợp có thể cho các lần retry quá sớm hoặc quá muộn.
- Cần tránh `3*prev` overflow.
- Chỉ dùng trong retry policy có **max attempts**, deadline và kiểm tra an toàn lặp.

**Full jitter, equal jitter, decorrelated jitter là các lựa chọn thiết kế**, không phải ba ngữ nghĩa do HTTP bắt buộc.

## 11. So sánh các thuật toán trên cùng một ví dụ

Giả sử `B=200 ms`, `C=1600 ms`, cho tối đa 4 retries. Bảng dưới dùng các **giá trị giả định** để dễ so sánh; số jitter thực tế sẽ khác mỗi lần chạy.

| Retry | Fixed 200 ms | Exponential không jitter | Full jitter — ví dụ | Equal jitter — ví dụ |
| --- | ---: | ---: | ---: | ---: |
| 1 | 200 | 200 | 35 | 150 |
| 2 | 200 | 400 | 287 | 330 |
| 3 | 200 | 800 | 120 | 530 |
| 4 | 200 | 1600 | 1430 | 1120 |

Đơn vị là **mili-giây**.

Quan sát:

- Fixed delay **không tăng**.
- Exponential **tăng trần chờ** nhưng các client có thể đồng bộ.
- Full jitter có thể cho lần retry thứ ba chờ **ngắn hơn** lần thứ hai dù cap thứ ba lớn hơn: không có mâu thuẫn.
- Equal jitter không thấp hơn nửa cap của từng lần.
- Không thuật toán nào dự đoán chính xác thời gian server hồi phục.

### Đừng đánh giá jitter bằng một chuỗi mẫu duy nhất

Để đánh giá tải thực, nên mô phỏng hoặc thử nghiệm với nhiều client, nhiều seed, nhiều mốc lỗi và độ trễ mạng khác nhau. Một chuỗi mẫu ngẫu nhiên đẹp không chứng minh thuật toán tốt trong mọi trường hợp.

## 12. Backoff và jitter cần chọn tham số theo yêu cầu

Các tham số thường có:

| Tham số | Ý nghĩa | Hỏi gì khi lựa chọn? |
| --- | --- | --- |
| `baseDelay` | Trần/độ trễ cơ sở của retry đầu | Server cần tối thiểu khoảng nghỉ bao lâu? |
| `maxDelay` | Trần khoảng đợi một lần | Chờ dài nhất có còn hữu ích không? |
| `maxAttempts` | Tổng lần gửi gồm lần đầu | Bao nhiêu lần lỗi là đủ để dừng? |
| `overallDeadline` | Thời gian tổng | Người dùng/caller đợi được bao lâu? |
| `perAttemptTimeout` | Giới hạn một attempt | Một request bình thường cần bao lâu? |
| `jitterVariant` | Full/equal/decorrelated | Cần phân tán hay giữ minimum delay? |
| `Retry-After policy` | Cách kết hợp hướng dẫn server | Có tôn trọng thời gian chờ tối thiểu không? |
| `retryBudget` | Giới hạn retry ở cấp dịch vụ | Có ngăn được retry storm trên toàn hệ thống không? |
| `maxConcurrentRetries` | Số retry đồng thời | Retry có chiếm hết connection pool không? |
| `cancellation` | Tín hiệu dừng từ caller | Có thể ngừng timer và attempt mới nhanh không? |

### Cấu hình minh họa cho `GET` đọc dữ liệu

```yaml
maxAttempts: 4
overallDeadline: 8s
perAttemptTimeout: 2s
backoff:
  algorithm: capped-exponential-full-jitter
  baseDelay: 200ms
  maxDelay: 2s
retryableStatuses: [408, 429, 502, 503, 504]
respectRetryAfter: true
retryOnUnsafeMethods: false
```

Đây là **ví dụ về cấu hình khái niệm**, không phải schema của một thư viện cụ thể và không phải con số HTTP tiêu chuẩn.

### Vì sao không dùng một cấu hình cho mọi endpoint?

- `GET` đọc catalog có thể cần phản hồi nhanh; retry giới hạn là hữu ích.
- `POST` tạo thanh toán đòi bảo đảm chống trùng trước khi retry.
- Batch job nội bộ có thể có deadline dài hơn request tương tác.
- Upload lớn có chi phí body cao và có thể không replayable.
- `429` từ API tính phí cần tôn trọng hạn mức riêng của tenant.
- Endpoint truy vấn trạng thái job có thể dùng **polling interval** khác backoff của retry transport.

Đúng chính sách nghĩa là **đúng theo mục tiêu nghiệp vụ và chi phí lỗi**, không nhất thiết số delay “càng lớn càng tốt”.

## 13. `Retry-After` khác delay mà client tự tính

HTTP cho phép server trả `Retry-After` để cho biết client nên chờ bao lâu trước khi gửi yêu cầu tiếp theo theo tình huống đó. Header thường xuất hiện khi service quá tải (`503`) hoặc rate limit (`429`).

### Dạng số giây

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

`Retry-After: 5` là **năm giây**, không phải mili-giây.

### Dạng HTTP-date

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Giá trị là một **thời điểm**; client cần tính còn bao lâu so với lúc xử lý response, có tính tới sai lệch đồng hồ.

### Kết hợp với jitter như thế nào?

Giả sử:

```text
exponential cap = 800 ms
jitter lấy được = 350 ms
Retry-After = 5000 ms
```

Không được chọn `350 ms` rồi retry trước thời gian server yêu cầu chỉ vì đó là số jitter. Một chính sách thận trọng:

```text
wait = max(jitterDelay, retryAfterDelay)
     = max(350 ms, 5000 ms)
     = 5000 ms
```

Nếu muốn phân tán hơn sau mốc server chỉ dẫn, client có thể chọn **thêm khoảng ngẫu nhiên không âm sau mốc tối thiểu**, miễn còn deadline. Không phải API nào cũng cần thêm delay ấy.

### `Retry-After` cũng có thể nằm trong redirect

`Retry-After` xuất hiện ở một số response 3xx để hướng dẫn độ trễ trước khi thực hiện request được chuyển hướng. **Đó không phải quy tắc retry nguyên request tới cùng URL.** Redirect cần xử lý `Location`, method và body theo đúng quy tắc status.

## 14. Dùng `Retry-After` an toàn: parsing và ưu tiên

Khi parse header này, cần chú ý:

1. **Số giây** là số nguyên không âm. `Retry-After: 2` nghĩa 2 giây.
2. Dạng ngày cần parse như **HTTP-date**; một client có thể hỗ trợ dạng RFC 1123 chuẩn thường dùng, và cân nhắc các biến thể HTTP-date được chuẩn cho phép nếu cần độ tương thích đầy đủ.
3. Một giá trị vô cùng lớn có thể overflow khi đổi sang mili-giây; không để overflow biến thời gian chờ thành số âm.
4. Date trong quá khứ có thể dẫn đến độ trễ `0` theo chính sách, nhưng vẫn nên dùng backoff/jitter nếu có lỗi tạm thời.
5. Header lỗi cú pháp cần fallback rõ ràng; không làm hỏng toàn client hoặc retry tức thì không giới hạn.
6. Nếu header hợp lệ yêu cầu chờ vượt deadline, **dừng attempt mới** hoặc chuyển workflow khác; không rút ngắn thời gian chờ để “dùng hết retry”.
7. `Retry-After` không tự quyết định phương thức được retry: `POST` thanh toán vẫn cần tính lũy đẳng.

### Ví dụ deadline xung đột

```text
Tổng deadline thao tác: 8 giây
Đã dùng: 6 giây
Còn lại: 2 giây

Server trả Retry-After: 10
=> Không có đủ ngân sách để chờ tối thiểu 10 giây.
=> Dừng gửi thêm trong thao tác này.
```

**Chỉ vì còn `maxAttempts` không có nghĩa phải cố gửi đủ số attempt.**

## 15. Phân biệt retry với rate limit, polling và queue

Các cơ chế có thể cùng sử dụng khoảng chờ nhưng **mục tiêu khác nhau**.

| Cơ chế | Hành vi | Cách dùng delay |
| --- | --- | --- |
| **Retry HTTP** | Gửi lại một request do lỗi tạm thời/unknown outcome có kiểm soát | Backoff+jitter khi việc lặp an toàn |
| **Rate-limit handling** | Không vượt quota tốc độ mà API áp dụng | Tôn trọng `429`/`Retry-After`/quota policy |
| **Polling** | Hỏi trạng thái một job đã nhận, ví dụ sau `202 Accepted` | Poll interval/backoff riêng, không tạo job thứ hai |
| **Queue redelivery** | Worker nhận lại một message chưa xác nhận | Retry schedule/backoff của broker và consumer idempotency |
| **Circuit breaker** | Ngăn lời gọi khi dependency lỗi kéo dài | Không cố retry xuyên breaker đang mở |
| **Redirect** | Đi theo `Location` tới target khác | Quy tắc chuyển hướng; không phải chỉ gửi lại cùng endpoint |

### Ví dụ `202 Accepted` không phải lỗi

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
Content-Type: application/json

{"jobId":"99","state":"PENDING"}
```

Client **không nên retry `POST /jobs`** chỉ vì job chưa xong. Nó có thể dùng `GET /jobs/99` theo hợp đồng. Polling cũng cần giới hạn tần suất và deadline, nhưng mục tiêu là **kiểm tra tiến độ**, không phải khôi phục một request tạo job bị lỗi.

### Đừng dùng sleep cố định như một “bộ xử lý mọi lỗi”

Một SDK chỉ có:

```text
onAnyError:
    sleep(1 second)
    retry()
```

sẽ retry cả lỗi token sai, TLS certificate sai hoặc `400 Bad Request`. Backoff đúng thuật toán **không sửa được quyết định retry sai ngữ nghĩa**.

## 16. Lỗi nào là ứng viên retry trước khi áp dụng backoff?

Một chính sách phải **phân loại lỗi** trước khi tính delay.

| Tín hiệu | Có thể hồi phục sau khi chờ? | Lưu ý |
| --- | --- | --- |
| `408 Request Timeout` | Có thể | Xét request đã gửi tới đâu và an toàn khi lặp |
| `429 Too Many Requests` | Có thể sau khi giảm tốc | Ưu tiên `Retry-After` nếu có |
| `500 Internal Server Error` | Có thể hoặc không | Chỉ retry khi có bằng chứng transient, đặc biệt với thao tác ghi |
| `502 Bad Gateway` | Có thể | Upstream có thể đã tạo side effect |
| `503 Service Unavailable` | Thường có thể | Backoff, `Retry-After` và giới hạn attempts |
| `504 Gateway Timeout` | Có thể | Không chứng minh upstream chưa commit |
| Connect timeout transient | Có thể | Kiểm tra host, proxy, previous attempts |
| Read timeout sau `GET` | Thường có thể | GET safe/idempotent nếu endpoint tuân HTTP |
| Read timeout sau `POST /payments` | Outcome không chắc chắn | Không retry mù dù có backoff |
| `400`/`415`/`422` | Thường không | Sửa dữ liệu/cú pháp/media type |
| `401`/`403` | Không tự hồi phục nhờ chờ | Xử lý credential/quyền theo contract |
| `404` | Thường không | Ngoại lệ eventual consistency/polling có hợp đồng |
| `409`/`412` | Không retry y nguyên | Hòa giải xung đột/precondition |
| TLS certificate không hợp lệ | Không | Sửa trust/hostname; không tắt TLS verification |

**`503` là một dấu hiệu server tạm chưa phục vụ, không phải quyền retry mọi `POST`.** Một service có thể đã commit trước khi gateway tạo lỗi `502`/`504`.

## 17. Idempotency quyết định có được dùng backoff trên thao tác ghi

HTTP quy định các method như `GET`, `HEAD`, `PUT` và `DELETE` có ngữ nghĩa idempotent, trong khi `POST` và `PATCH` không có bảo đảm mặc định.

| Method | Safe? | Idempotent theo HTTP? | Đánh giá retry |
| --- | --- | --- | --- |
| `GET`, `HEAD` | Có | Có | Thường có thể retry lỗi tạm trong budget |
| `OPTIONS`, `TRACE` | Có theo ngữ nghĩa | Có | `TRACE` thường bị vô hiệu hóa vì bảo mật |
| `PUT` | Không | Có | Gửi lại cùng trạng thái đích; xem điều kiện và side effects |
| `DELETE` | Không | Có | Tác dụng cuối không đổi; status retry có thể `404` |
| `POST` | Không | Không mặc định | Cần cơ chế nghiệp vụ chống lặp hoặc bằng chứng chưa áp dụng |
| `PATCH` | Không | Không mặc định | Phụ thuộc patch và hợp đồng cụ thể |

### Sai lầm: backoff làm POST an toàn

Giả sử:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100000,"currency":"VND"}
```

Server đã ghi nợ nhưng response mất; client đợi 2 giây rồi gửi lại.

**Chờ 2 giây không ngăn thanh toán thứ hai**. Jitter dù tốt tới đâu cũng không chống trùng tác dụng nghiệp vụ. Phải có **idempotency key được server thực sự hỗ trợ**, transaction reference hoặc khả năng đối soát.

### Dùng cùng key qua mọi attempt của một ý định

Khi API có hợp đồng:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-42

{"sku":"BOOK-42","quantity":1}
```

Sau timeout, nếu được phép retry:

- Giữ **cùng key**.
- Giữ **cùng payload hoặc nội dung tương đương theo fingerprint**.
- Giữ scope/account/endpoint đúng.
- Tôn trọng TTL lưu key của server.
- Xác nhận body còn replayable.
- Dùng backoff+jitter nhưng không vượt deadline.

Tạo một key mới cho mỗi retry sẽ khiến server có thể hiểu thành **những thao tác mới**.

## 18. Backoff không thay thế khả năng replay body

Một `PUT` upload tệp lớn có thể lũy đẳng theo method nhưng body được đọc từ **stream chỉ một lần**.

```text
PUT /files/42
Attempt 1 đã đọc 70% stream rồi kết nối đứt.
Client chờ exponential backoff 400 ms.
Attempt 2 không còn nguyên dữ liệu để gửi.
```

Lúc này thuật toán delay đúng vẫn không tạo request hợp lệ.

Trước khi retry:

1. Có thể mở lại nguồn dữ liệu từ đầu không?
2. Có checksum/length bảo đảm body giống lần trước không?
3. Có chữ ký/timestamp yêu cầu tạo lại theo protocol không?
4. Có upload ID, chunk number hoặc resume protocol được API công bố không?
5. `If-Match`, `Idempotency-Key` và thông tin nghiệp vụ có còn ý nghĩa không?

**Nếu không thể phát lại request đúng**, dừng retry; khôi phục nguồn hoặc dùng protocol resume/đối soát theo hợp đồng.

## 19. Overall deadline luôn thắng backoff

Giả sử:

```text
maxAttempts = 4
overallDeadline = 8 giây
perAttemptTimeout = 2 giây
baseDelay = 200 ms
maxDelay = 2 giây
```

Một chuỗi minh họa:

```text
t=0.00  Attempt 1 bắt đầu
t=2.00  Attempt 1 timeout
         full jitter chọn delay 0.18 s
t=2.18  Attempt 2 bắt đầu
t=3.20  Nhận 503, Retry-After: 5
t=8.20  Mới đủ thời gian server yêu cầu trước retry
t=8.00  Overall deadline đã hết
```

**Không khởi động attempt 3**, dù cấu hình cho phép tối đa 4 attempts.

### Deadline khác per-attempt timeout

- **Per-attempt timeout**: giới hạn một request riêng.
- **Overall deadline**: giới hạn toàn bộ thao tác logic, gồm **mọi attempt + backoff + xử lý liên quan**.
- **Retry budget**: giới hạn lượng tải retry ở cấp client/service.
- **Idempotency TTL**: server giữ record chống trùng, **không phải** thời gian client được tự retry.

Cần đặt **deadline một lần** khi bắt đầu thao tác và tính thời gian trôi qua bằng đồng hồ monotonic như `System.nanoTime()` trong Java. Không reset deadline sau mỗi retry.

### Tính trước khi chờ

```text
remaining = totalDeadline - elapsed
wait = max(retryAfter, jitteredBackoff)

if wait >= remaining:
    STOP

if remaining - wait < minimumUsefulAttemptTime:
    STOP

waitCancellably(wait)
retry with perAttemptTimeout <= remainingAfterWait
```

Không phải cứ còn một attempt là phải dùng hết. Chờ `Retry-After` dài hơn deadline không được “sửa” bằng cách **retry sớm hơn server đề nghị**.

## 20. Cancellation: chờ backoff phải có thể bị hủy

Giả sử người dùng đóng trang hoặc caller đã hết deadline trong lúc client đang đợi 5 giây.

Một chính sách tốt:

- Dừng timer backoff càng sớm càng khả thi.
- Không bắt đầu HTTP attempt tiếp theo.
- Nếu request hiện tại còn chạy, truyền cancellation theo cơ chế client/framework.
- Không khẳng định việc hủy đã rollback server.
- Nếu thao tác có tác dụng phụ, giữ operation reference để tra cứu trạng thái.

### Ví dụ timeline

```text
t=0.0  GET attempt 1
t=0.4  Server trả 503
t=0.4  Client chọn backoff 2.0 giây
t=1.0  Caller hủy
t=1.0  Client ngừng chờ
t=2.4  Không gửi GET attempt 2
```

Một `Thread.sleep(2000)` trong ứng dụng đơn giản có thể bị ngắt bằng interrupt; nhưng trong hệ thống async, cần dùng scheduler/timer có **cancellation token** hoặc khả năng hủy task. Không nên dùng sleep chặn thread trong event loop hoặc hàng nghìn luồng HTTP xử lý đồng thời.

## 21. Retry budget và circuit breaker bổ sung cho jitter

Backoff/jitter giải quyết **thời điểm** retry; không giải quyết hoàn toàn **tổng số request retry** ở cấp hệ thống.

### Retry budget

Ví dụ minh họa:

```text
Trong một cửa sổ:
    1000 request ban đầu
    Tối đa 100 retry attempt được phép
```

Tỷ lệ 10% chỉ là ví dụ cấu hình, không phải chuẩn.

Khi budget cạn, một request dù mới retry một lần vẫn phải **dừng retry**, để backend còn tài nguyên cho request ban đầu và quá trình hồi phục.

### Circuit breaker

Khi dependency liên tục lỗi, circuit breaker có thể chuyển trạng thái:

```text
CLOSED -> OPEN -> HALF_OPEN -> CLOSED
```

- **CLOSED**: cho phép lời gọi bình thường.
- **OPEN**: tạm chặn nhiều lời gọi đến dependency lỗi.
- **HALF_OPEN**: cho một lượng thăm dò nhỏ.

Không dùng jitter để vòng qua breaker đang **OPEN**.

### Tránh retry amplification nhiều tầng

Nếu client, gateway và service đều retry tối đa 3 lần, một logical operation có thể tạo tới:

```text
3 * 3 * 3 = 27 calls ở dependency sâu nhất
```

trong kịch bản mọi tầng sử dụng hết attempts. Cần chỉ định tầng chịu trách nhiệm retry, truyền deadline và dùng budget/cơ chế điều phối.

## 22. Quy trình quyết định: chỉ tính delay sau khi được phép retry

Một sơ đồ quyết định:

```mermaid
flowchart TD
    A[Nhận HTTP status hoặc lỗi transport] --> B{Đã đạt kết quả cuối theo contract?}
    B -- Có --> C[Dừng thành công]
    B -- Không --> D{Lỗi có khả năng hồi phục?}
    D -- Không --> E[Dừng, sửa request/cấu hình]
    D -- Có --> F{Lặp thao tác có an toàn?}
    F -- Không --> G[Dừng retry mù, tra cứu/đối soát]
    F -- Có --> H{Body có thể phát lại đúng?}
    H -- Không --> I[Dừng, khôi phục body/resume]
    H -- Có --> J{Còn attempts, deadline, retry budget và chưa hủy?}
    J -- Không --> K[Dừng có lý do rõ]
    J -- Có --> L[Tính cap và jitter]
    L --> M[Đọc Retry-After nếu liên quan]
    M --> N{Đủ thời gian chờ và attempt kế?}
    N -- Không --> K
    N -- Có --> O[Chờ có thể hủy]
    O --> P[Gửi retry đúng request/operation]
    P --> A
```

**Không áp dụng thuật toán này như một máy trạng thái chuẩn duy nhất của HTTP.** Chính sách thực tế cần phân loại lỗi theo API, phiên bản protocol và yêu cầu nghiệp vụ.

### Những điều kiện dừng điển hình

| Lý do dừng | Ví dụ |
| --- | --- |
| **Thành công** | `GET` trả `200` |
| **Đã chấp nhận xử lý bất đồng bộ** | `POST /jobs` trả `202`; chuyển sang polling |
| **Lỗi terminal** | `400`/`415`/`422` phải sửa input |
| **Xung đột/precondition** | `409`/`412` cần hòa giải |
| **Không an toàn khi lặp** | `POST` tạo payment không chống trùng, read timeout |
| **Không replayable** | Upload stream không thể đọc lại |
| **Hết attempts** | `maxAttempts=3` và ba lần đều `503` |
| **Hết deadline** | `Retry-After` vượt thời gian còn lại |
| **Caller hủy** | Người dùng đóng màn hình/tác vụ bị cancel |
| **Cạn retry budget** | Dependency đang lỗi hàng loạt |
| **Circuit breaker Open** | Phải chờ khôi phục/thăm dò theo policy |

## 23. Pseudocode đầy đủ: exponential backoff + full jitter

```text
executeWithRetry(operation, policy):
    start = monotonicNow()
    attempts = 0

    loop:
        if operation.cancelled:
            return CANCELLED

        remaining = policy.totalDeadline - (monotonicNow() - start)
        if remaining <= 0:
            return DEADLINE_EXHAUSTED

        if attempts >= policy.maxAttempts:
            return ATTEMPTS_EXHAUSTED

        if policy.retryBudget.exhausted:
            return RETRY_BUDGET_EXHAUSTED

        attempts += 1

        responseOrError = sendOneAttempt(
            operation,
            timeout = min(policy.perAttemptTimeout, remaining)
        )

        if responseOrError.meetsSuccessContract:
            return SUCCESS(responseOrError)

        if not responseOrError.mayBeTransient:
            return TERMINAL(responseOrError)

        if not operation.safeToRepeat(responseOrError):
            return UNKNOWN_OUTCOME_OR_RECONCILE(responseOrError)

        if not operation.requestReplayable:
            return NON_REPLAYABLE(responseOrError)

        if attempts >= policy.maxAttempts:
            return ATTEMPTS_EXHAUSTED(responseOrError)

        retryNumber = attempts   # 1 sau attempt đầu
        cap = saturatingMin(
            policy.maxDelay,
            policy.baseDelay * 2^(retryNumber - 1)
        )
        randomDelay = uniform(0, cap)

        serverDelay = retryAfterIfApplicable(responseOrError)
        wait = max(randomDelay, serverDelayOrZero(serverDelay))

        remaining = policy.totalDeadline - (monotonicNow() - start)
        if wait + policy.minimumUsefulAttemptTime > remaining:
            return DEADLINE_OR_BACKPRESSURE(responseOrError)

        cancellableWait(wait)
        # Lặp lại với operation/key/payload không đổi.
```

### Một điểm cần chú ý khi triển khai

Sau attempt đầu tiên, `attempts=1` nên `retryNumber=1`; công thức tạo cap bằng `baseDelay`. Không nhầm `attempts=1` với “retry thứ hai”.

### Những điều pseudocode cố ý không tự động hóa

- Tìm kiếm bằng chứng request chưa xử lý khi lỗi stream HTTP/2/3.
- Giả định mọi `IOException` là transient.
- Tự tạo idempotency key cho endpoint không hỗ trợ.
- Tự xử lý business reconciliation.
- Tự bỏ qua `Retry-After` khi deadline ngắn.
- Retry request body chỉ đọc một lần.

Những phần này cần được giải quyết ở hợp đồng API hoặc lớp HTTP client chuyên biệt.

## 24. Java: một implementation bounded GET retry

Ví dụ Java 11+ dưới đây dùng `HttpClient` và chỉ retry **`GET`**, để không tạo thói quen tự động lặp `POST` có side effect. Nó minh họa:

- `maxAttempts=4`, trong đó attempt đầu được tính.
- Deadline tổng 8 giây bằng đồng hồ monotonic.
- Timeout mỗi attempt không lớn hơn phần thời gian còn lại.
- Exponential backoff có **full jitter** và cap.
- `Retry-After` từ `429`/`503`, gồm số giây và HTTP-date dạng RFC 1123.
- Không tiếp tục khi không đủ deadline, attempt đã hết, lỗi terminal hoặc bị interrupt.
- Không retry mọi `IOException` một cách thiếu phân loại.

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

public class BackoffJitterGet {
    private static final int MAX_ATTEMPTS = 4;
    private static final long BASE_DELAY_MS = 200L;
    private static final long MAX_DELAY_MS = 2_000L;
    private static final long TOTAL_NS =
        Duration.ofSeconds(8).toNanos();
    private static final long PER_ATTEMPT_NS =
        Duration.ofSeconds(2).toNanos();
    private static final long MIN_USEFUL_NS =
        Duration.ofMillis(100).toNanos();

    static boolean retryableStatus(int code) {
        return code == 408 || code == 429
            || code == 502 || code == 503 || code == 504;
    }

    // Gọi với retryNumber = 1 cho retry đầu tiên.
    static long exponentialCapMs(int retryNumber) {
        long cap = BASE_DELAY_MS;
        for (int i = 1; i < retryNumber; i++) {
            if (cap >= MAX_DELAY_MS) return MAX_DELAY_MS;
            cap = cap > MAX_DELAY_MS / 2
                ? MAX_DELAY_MS
                : Math.min(MAX_DELAY_MS, cap * 2);
        }
        return cap;
    }

    static long fullJitterMs(int retryNumber) {
        long cap = exponentialCapMs(retryNumber);
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    // -1: không có header hoặc không parse được.
    // Long.MAX_VALUE: delay rất lớn, không được retry sớm hơn.
    static long retryAfterMs(HttpResponse<?> response) {
        String raw = response.headers()
            .firstValue("Retry-After").orElse("").trim();

        if (raw.isEmpty()) return -1L;

        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1_000L
                );
            } catch (NumberFormatException | ArithmeticException ex) {
                return Long.MAX_VALUE;
            }
        }

        try {
            Instant date = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            return Math.max(0L,
                Duration.between(Instant.now(), date).toMillis());
        } catch (DateTimeParseException ex) {
            return -1L;
        } catch (ArithmeticException ex) {
            return Long.MAX_VALUE;
        }
    }

    static long remainingNs(long started) {
        return TOTAL_NS - (System.nanoTime() - started);
    }

    public static HttpResponse<String> get(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long started = System.nanoTime();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Caller interrupted");
            }

            long remaining = remainingNs(started);
            if (remaining <= MIN_USEFUL_NS) {
                throw new IOException("Overall deadline exhausted");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(PER_ATTEMPT_NS, remaining)))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> response = null;
            HttpTimeoutException timeoutFailure = null;

            try {
                response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            } catch (HttpTimeoutException ex) {
                // Chỉ retry timeout của GET trong ví dụ này.
                timeoutFailure = ex;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (response != null
                    && !retryableStatus(response.statusCode())) {
                // Thành công hoặc lỗi terminal: không retry.
                return response;
            }

            if (attempt == MAX_ATTEMPTS) {
                if (response != null) return response;
                throw timeoutFailure;
            }

            // attempt=1 -> retryNumber=1, cap đầu 200ms.
            long delayMs = fullJitterMs(attempt);

            if (response != null) {
                int status = response.statusCode();
                if (status == 429 || status == 503) {
                    long serverWaitMs = retryAfterMs(response);
                    if (serverWaitMs >= 0) {
                        delayMs = Math.max(delayMs, serverWaitMs);
                    }
                }
            }

            long timeLeftNs = remainingNs(started);
            if (timeLeftNs <= MIN_USEFUL_NS) {
                if (response != null) return response;
                throw new IOException("No time left for retry",
                    timeoutFailure);
            }

            long allowableWaitNs = timeLeftNs - MIN_USEFUL_NS;

            // So sánh tránh overflow khi delay cực lớn.
            if (delayMs > allowableWaitNs / 1_000_000L) {
                if (response != null) return response;
                throw new IOException("Retry wait exceeds deadline",
                    timeoutFailure);
            }

            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
        }

        throw new IOException("Unexpected retry state");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        URI uri = URI.create(
            "http://localhost:8080/lessons/42"
        );

        HttpResponse<String> result = get(client, uri);
        System.out.println("HTTP status: " + result.statusCode());
        System.out.println("Response: " + result.body());
    }
}
```

### Cách đọc chương trình

1. `MAX_ATTEMPTS` giới hạn **lần gửi đầu và các retries**, không chỉ số lần lỗi.
2. `started` được tạo một lần, không reset cho mỗi attempt.
3. `HttpRequest.timeout` được đặt không vượt `remaining`.
4. Sau `429`/`503`, code chọn `max(jitterDelay, Retry-After)` khi header hợp lệ.
5. Nếu chờ sẽ làm deadline không còn đủ cho attempt hữu ích, code **không retry**.
6. `IOException` ngoài `HttpTimeoutException` được truyền ra, không tự retry vì có thể là lỗi TLS/cấu hình.
7. `InterruptedException` được xử lý để caller có thể hủy.

### Những giới hạn phải hiểu trước khi dùng production

- **Đây là ví dụ học tập**, không phải SDK retry đã được kiểm chứng cho mọi server/phiên bản Java.
- Code chỉ retry GET; nếu muốn retry các method khác phải thêm phân tích tính lũy đẳng, request replayability và contract.
- Parser `Retry-After` hỗ trợ **delay-seconds** và ngày RFC 1123; để tương thích đầy đủ HTTP-date có thể cần hỗ trợ những dạng ngày cũ theo yêu cầu hệ thống.
- `Instant.now()` dùng wall clock cho HTTP-date; `System.nanoTime()` dùng monotonic clock cho deadline. Đây là hai đồng hồ phục vụ hai mục đích khác nhau.
- `Thread.sleep` là **blocking**; ứng dụng async nhiều request nên dùng scheduler/timer có khả năng cancel.
- HTTP `HttpRequest.timeout` và thao tác đồng bộ có semantics do thư viện triển khai; không coi đây là cam kết hard real-time tuyệt đối khi có DNS/proxy/body lớn.
- Nếu server trả `503` nhưng body có schema lỗi nghiêm trọng mà API quy định không được retry, chính sách theo endpoint phải được ưu tiên hơn bộ phân loại status đơn giản.
- Không triển khai retry budget toàn service, circuit breaker, telemetry, retry ngầm của proxy, parser response theo schema hoặc token refresh.
- Khi hết deadline, ví dụ có thể trả status lỗi cuối hoặc exception tùy điểm dừng; ứng dụng thực nên ghi **stop reason** riêng và quyết định surface phù hợp.

**Mục tiêu của code:** minh họa phép kết hợp **safe retry + capped exponential backoff + full jitter + server backpressure + deadline**, không khuyến khích sao chép nguyên xi vào hệ thống thanh toán.

## 25. Java: tách random và clock để kiểm thử thuật toán

Số ngẫu nhiên làm cho test kiểu “delay phải bằng 137 ms” trở nên không ổn định nếu dùng nguồn random thực tế.

Thiết kế tốt hơn là tách **bộ tính delay** khỏi **thao tác ngủ** và **HTTP client**.

```java
import java.util.random.RandomGenerator;

// Java 17+ cho RandomGenerator.
// Với Java 11, có thể dùng interface riêng hoặc Random.
public class JitterCalculator {
    static long fullJitter(long capMs, RandomGenerator rng) {
        if (capMs < 0 || capMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid cap");
        }
        return rng.nextLong(capMs + 1);
    }

    static long equalJitter(long capMs, RandomGenerator rng) {
        if (capMs < 0 || capMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid cap");
        }
        long lower = capMs / 2;
        return lower + rng.nextLong(capMs - lower + 1);
    }

    public static void main(String[] args) {
        RandomGenerator rng = new java.util.Random(42L);
        System.out.println(fullJitter(200, rng));
        System.out.println(equalJitter(400, rng));
    }
}
```

### Lợi ích của việc tiêm dependency

- Test có thể cung cấp RNG được seed hoặc RNG giả trả giá trị biên.
- Kiểm tra `delay >= 0` và `delay <= cap`.
- Test không cần ngủ thật nhiều giây.
- Có thể đo distribution trên nhiều lần mô phỏng **riêng khỏi logic network**.
- Có thể thay clock monotonic bằng fake clock trong test để mô phỏng deadline.

**Không dùng một seed cố định giống nhau ở mọi client production chỉ để “dễ tái hiện”**; nếu tất cả client có lịch random giống nhau, jitter sẽ mất một phần tác dụng chống đồng bộ. Seed cố định hữu ích trong kiểm thử, không phải chính sách đồng loạt cho fleet.

## 26. `curl`: thực hành retry delay có giới hạn

Các ví dụ sau dùng một API **giả định đang chạy trong môi trường thử nghiệm** ở `http://localhost:8080`. Không có bảo đảm endpoint thực sự tồn tại hoặc phát status minh họa.

### 26.1. Cho phép retry của GET

```bash
curl -i \
  --retry 3 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry 3` cho tối đa **ba lần retry ngoài lần gửi đầu** với những lỗi curl xem là có thể retry, tùy phiên bản và tùy chọn. Curl có cơ chế chờ giữa các retry; hành vi cụ thể cần kiểm tra bằng tài liệu của phiên bản đang sử dụng.

### 26.2. Đặt delay cố định

```bash
curl -i \
  --retry 3 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry-delay 1` yêu cầu khoảng delay minh họa là **1 giây** thay vì chờ tăng dần mặc định. Đây **không phải** tùy chọn bật full jitter.

### 26.3. Giới hạn retry window

```bash
curl -i \
  --retry 3 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry-max-time` ảnh hưởng thời gian được phép tiếp tục thực hiện retries theo semantics curl; nó **không nhất thiết ngắt ngay transfer đang chạy** khi vượt mốc. `--max-time` là giới hạn của một transfer, **không tự đồng nghĩa deadline hard cho mọi retries cộng lại**.

### 26.4. Quan sát server gửi `Retry-After`

Dựng một endpoint test trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

Sau đó quan sát bằng `curl -v` và log thời điểm server nhận request:

- Curl phiên bản hiện dùng có chờ `Retry-After` như kỳ vọng không?
- Có bật một tùy chọn làm thay đổi delay/backoff không?
- Có request thứ hai được gửi trước 3 giây không?
- Khi hết giới hạn attempt/time, tool dừng thế nào?

Với ứng dụng cần chính sách jitter tùy biến, nên dùng client/SDK có khả năng cấu hình chính xác thay vì giả định curl mặc định có cùng thuật toán với ứng dụng.

### 26.5. Không dùng retry rộng cho thao tác không lũy đẳng

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Nếu timeout sau khi server đã commit, gửi lại `POST` có thể tạo đơn khác. **Đừng tự bật `--retry-all-errors` hoặc retry thủ công không có bảo đảm chống lặp** cho giao dịch thật. Nếu API hỗ trợ `Idempotency-Key`, giữ cùng key và payload cho **một ý định**, và giới hạn attempts/deadline như bình thường.

## 27. Kiểm thử thuật toán bằng fake clock và fake random

Kiểm thử backoff/jitter không nên chỉ kiểm bằng cách “chạy server rồi đợi” vì test sẽ:

- Chậm.
- Dễ flaky do scheduler/network.
- Khó ép random ra giá trị biên.
- Khó xác định có dùng quá deadline hoặc vi phạm `Retry-After` hay không.

Nên tách các thành phần:

```text
RetryPolicy
  ├── RetryClassifier: lỗi này có thể retry không?
  ├── SafetyChecker: thao tác có an toàn khi lặp không?
  ├── BackoffCalculator: cap theo lần retry
  ├── JitterSource: số ngẫu nhiên có kiểm soát
  ├── RetryAfterParser: số giây và HTTP-date
  ├── DeadlineClock: thời gian còn lại
  ├── WaitScheduler: hẹn giờ, có thể cancel
  └── Transport: giả lập response/exception
```

### Tình huống kiểm thử đơn vị

```text
Given:
  base = 200 ms
  max = 1600 ms
  retryNumber = 3
Then:
  cap = 800 ms

For full jitter:
  0 <= delay <= 800 ms

For equal jitter:
  400 <= delay <= 800 ms

With Retry-After = 5000 ms:
  actual wait >= 5000 ms

With remaining deadline = 3000 ms:
  STOP before sending another request
```

### Kiểm tra thống kê không nên quá cứng

Nếu test lấy 10.000 giá trị uniform trong `[0, 800]`, trung bình xấp xỉ 400 ms. Nhưng một run đơn lẻ có sai số ngẫu nhiên. Không assert trung bình **bằng chính xác** 400 ms.

Kiểm tra property như bounds, seed reproducibility trong test, hành vi tại các giá trị biên; với kiểm thử distribution có thể dùng một dung sai được lựa chọn phù hợp hoặc chạy mô phỏng với nhiều seed.

### Test với `Retry-After` dạng ngày

Fake clock trả một thời điểm kiểm soát được, server header là một HTTP-date tương ứng **5 giây sau**. Kỳ vọng parser tính khoảng chờ gần 5 giây theo cùng time source, không phụ thuộc đồng hồ thật của máy CI.

## 28. Ma trận kiểm thử 30 tình huống

| Ca | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | Retry đầu, base 200 ms | Exponential cap = 200 ms |
| T2 | Retry thứ hai, base 200 ms | Cap = 400 ms |
| T3 | Retry thứ năm, cap tối đa 1600 ms | Cap không vượt 1600 ms |
| T4 | Full jitter với cap 800 ms | Delay nằm trong `[0, 800]` |
| T5 | Equal jitter với cap 800 ms | Delay nằm trong `[400, 800]` |
| T6 | Decorrelated jitter, prev có sẵn | Delay theo khoảng và cap đã định |
| T7 | Full jitter lấy được 0 ms | Không âm; xem minimum delay theo policy |
| T8 | Retry number cực lớn | Không overflow tính cap |
| T9 | Nhiều client cùng nhận `503` | Jitter giảm lịch thử lại đồng bộ |
| T10 | Server hồi phục ở attempt 2 | Dừng, không gửi attempt 3 |
| T11 | `maxAttempts=3` và lỗi 3 lần | Không gửi lần thứ tư |
| T12 | `maxRetries=2` | Hiểu đúng thường gồm 2 retries + lần đầu |
| T13 | `429` với `Retry-After: 5` | Không retry trước 5 giây nếu còn policy phù hợp |
| T14 | `503` với HTTP-date trong tương lai | Parse delay phù hợp |
| T15 | `Retry-After` thiếu | Dùng backoff+jitter fallback |
| T16 | `Retry-After` sai cú pháp | Không crash, fallback có kiểm soát |
| T17 | `Retry-After` quá lớn | Không overflow và không retry sớm |
| T18 | `Retry-After` vượt deadline | Dừng attempt mới |
| T19 | Deadline hết trong lúc chờ | Ngừng timer, không gửi request mới |
| T20 | Caller hủy lúc backoff | Dừng chờ và attempt tiếp |
| T21 | GET gặp `503` rồi `200` | Retry giới hạn, trả thành công |
| T22 | GET gặp `400` | Không retry dù có backoff |
| T23 | GET gặp TLS certificate sai | Dừng, sửa cấu hình |
| T24 | `POST /payments` read timeout không dedup | Không retry mù; đối soát |
| T25 | POST có key/server dedup | Giữ cùng key/payload qua retry |
| T26 | Body stream không replayable | Không gửi lại dữ liệu thiếu |
| T27 | `202 Accepted` từ job submit | Poll job, không retry POST |
| T28 | SDK + gateway cùng retry | Không nhân attempts quá budget |
| T29 | Retry budget toàn service đã cạn | Dừng dù còn per-request attempts |
| T30 | Circuit breaker Open | Không vượt breaker để retry |

### Kiểm thử tích hợp cần thêm

Ngoài test đơn vị của hàm tính delay, có thể thử:

- Bật 100–1000 HTTP client giả lập cùng bị `503` rồi đo phân phối thời điểm retry.
- Vary latency của server để xem lịch retry có còn tập trung không.
- Đưa `Retry-After` theo tenant khác nhau để bảo đảm client không dùng nhầm chỉ dẫn.
- Làm proxy trả `504` trong khi upstream đã commit, kiểm tra không retry `POST` không an toàn.
- Kiểm tra connection pool không bị hàng loạt timer/sleep chiếm giữ.
- Dùng một đồng hồ fake để cho deadline hết đúng lúc backoff hoàn tất.
- Ghi lại số attempts ở client, gateway và origin để phát hiện amplification.

**Không chạy fault injection lên hệ thống thanh toán/order thật.** Chỉ dùng API giả lập và dữ liệu kiểm thử.

## 29. Quan sát hiệu quả của backoff và jitter

Những metrics có ích:

| Chỉ số | Giải thích |
| --- | --- |
| **First-attempt success rate** | Bao nhiêu request thành công không cần retry |
| **Final success rate** | Bao nhiêu logical operation hoàn tất sau retry |
| **Retries per operation** | Mức khuếch đại số attempts |
| **Selected backoff delay** | Độ trễ thuật toán chọn |
| **Actual wait duration** | Thời gian thật giữa attempts, chịu ảnh hưởng scheduler |
| **`Retry-After` observed** | Chỉ dẫn từ server đang được áp dụng thế nào |
| **Retry reason/status** | Lỗi nào đang gây nhiều retry |
| **Stop reason** | `SUCCESS`, `TERMINAL`, `DEADLINE`, `ATTEMPTS_EXHAUSTED`, `CANCELLED`, `UNSAFE_RETRY` |
| **Overall latency** | Bao gồm request và backoff |
| **Retry budget remaining** | Tránh retry storm khi dependency lỗi |
| **Origin request rate** | Đo thực tế tải cuối, không chỉ tầng client |
| **HTTP 429/503 trend** | Theo dõi backpressure có giảm không |
| **Outcome-unknown rate** | Đặc biệt quan trọng với thao tác ghi |

### Không chỉ nhìn vào “retry thành công”

Nếu 90% request đầu gặp `503` nhưng sau ba retry vẫn thành công, tỷ lệ thành công cuối có thể cao, trong khi:

- Latency người dùng tăng.
- Origin phải xử lý lượng request bổ sung lớn.
- Tỷ lệ `503` ban đầu vẫn rất xấu.
- Retry có thể che giấu một sự cố cần khắc phục.

Nên giám sát cả **first-attempt success**, **final success** và **latency tổng**.

### Dữ liệu log an toàn

Ghi method, route đã chuẩn hóa, attempt, trace ID, loại lỗi, delay và stop reason. Nếu cần liên kết nghiệp vụ, dùng operation reference/idempotency key được bảo vệ. Tránh log raw token, cookie, dữ liệu thanh toán hoặc nội dung request nhạy cảm.

## 30. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Retry ngay luôn giúp hồi phục nhanh nhất.” | Có thể làm backend quá tải hơn |
| “Exponential backoff tự chống đồng bộ hoàn toàn.” | Lịch không jitter vẫn có thể trùng mốc |
| “Jitter là cộng một số ngẫu nhiên bất kỳ.” | Cần xác định thuật toán và khoảng hợp lệ |
| “Full jitter bắt buộc delay phải tăng sau mỗi lần.” | Cap tăng; delay ngẫu nhiên có thể giảm |
| “Equal jitter giống full jitter.” | Equal giữ tối thiểu khoảng nửa cap |
| “Decorrelated jitter tăng theo hàm mũ cố định.” | Delay phụ thuộc giá trị trước và random |
| “Jitter có nghĩa chờ ít hơn `Retry-After` cũng được.” | Không được bỏ qua hướng dẫn chờ tối thiểu server đưa ra |
| “`Retry-After: 10` là 10 ms.” | Là 10 giây |
| “`Retry-After` chỉ có dạng số.” | Có thể là HTTP-date |
| “`Retry-After` xuất hiện thì method nào cũng retry.” | Vẫn phải xét an toàn khi lặp |
| “`503` luôn retry được mọi POST.” | POST có thể đã commit tác dụng nghiệp vụ |
| “Dùng cùng JSON là đủ để dedup POST.” | Cần operation identity/server contract |
| “Key mới cho mỗi retry là tốt.” | Có thể biến một ý định thành nhiều giao dịch |
| “Jitter làm stream body có thể phát lại.” | Body replayability là điều kiện độc lập |
| “Chỉ cần maxDelay, không cần maxAttempts.” | Delay có trần vẫn có thể lặp vô hạn |
| “Per-attempt timeout là deadline toàn workflow.” | Tổng còn gồm mọi attempts và backoff |
| “Còn attempts là phải thử hết.” | Thành công, terminal, cancellation hoặc deadline có thể dừng trước |
| “`429` nên retry dồn khi sắp hết deadline.” | Phải tôn trọng backpressure; nếu không đủ thời gian thì dừng |
| “`202` nghĩa POST thất bại.” | Request được chấp nhận để xử lý; thường cần theo dõi job |
| “`304` là lỗi phải retry.” | Là cache validation |
| “Một seed random cố định trên mọi client vẫn phân tán tốt.” | Có thể làm lịch random đồng bộ |
| “Jitter đảm bảo không có hai client trùng thời điểm.” | Chỉ giảm xác suất tập trung, không bảo đảm tuyệt đối |
| “Bật retry ở mọi tầng sẽ tăng độ tin cậy.” | Có thể gây retry amplification |
| “Dừng retry nghĩa giao dịch chắc chắn thất bại.” | Timeout sau tác dụng ghi có thể để lại outcome unknown |

## 31. Câu hỏi và tình huống tự kiểm tra

**Câu 1.** Vì sao retry ngay sau `503` có thể kéo dài sự cố khi hàng nghìn client cùng lỗi?

**Câu 2.** Phân biệt vai trò của exponential backoff và jitter. Vì sao cần cả hai?

**Câu 3.** Với `B=200 ms` và `C=1600 ms`, hãy tính cap cho bốn lần retry đầu tiên.

**Câu 4.** Full jitter với cap 800 ms có thể chọn delay 100 ms sau khi retry trước chọn 300 ms không? Vì sao?

**Câu 5.** Equal jitter với cap 800 ms có được chọn 150 ms không?

**Câu 6.** Decorrelated jitter khác exponential backoff không jitter ở cách xác định delay tiếp theo như thế nào?

**Câu 7.** Lần retry đầu có `B=100 ms` nhưng code tính ra 200 ms. Có thể đang mắc lỗi gì về `r` và `k`?

**Câu 8.** Server trả `429` và `Retry-After: 5`; full jitter chọn 200 ms. Chờ bao lâu là phù hợp với chính sách không retry sớm hơn `Retry-After`?

**Câu 9.** `Retry-After` dạng HTTP-date cần dùng loại đồng hồ nào để tính khoảng thời gian còn lại, và deadline nên dùng loại đồng hồ nào trong Java?

**Câu 10.** Khi `Retry-After` 20 giây nhưng deadline chỉ còn 3 giây, client nên làm gì?

**Câu 11.** Vì sao không được bật full jitter retry tự động cho `POST /payments` khi không có cơ chế chống trùng?

**Câu 12.** `GET` nhận `400 Bad Request`. Backoff có giúp request trở nên hợp lệ không?

**Câu 13.** Vì sao `maxAttempts=3` không buộc client phải gửi đúng ba request?

**Câu 14.** Những rủi ro gì xuất hiện nếu SDK, gateway và service đều retry ba lần?

**Câu 15.** Body request được lấy từ `InputStream` không thể mở lại. Vì sao `PUT` vẫn có thể không retry được dù idempotent theo ngữ nghĩa?

**Câu 16.** Một `POST /jobs` đã trả `202 Accepted`. Vì sao không dùng retry backoff trên chính `POST` chỉ để chờ job hoàn tất?

**Câu 17.** Dùng fake RNG và fake clock giúp kiểm thử điều gì tốt hơn so với ngủ thật và random thật?

**Câu 18.** Kể ít nhất năm trường hợp cần **dừng retry** dù status/lỗi có thể hồi phục.

**Câu 19.** Vì sao không nên khởi tạo tất cả client production với cùng một random seed cố định?

**Câu 20.** Chỉ số nào giúp phân biệt “retry che giấu lỗi backend” với “backend đang thật sự hồi phục”?

### Gợi ý trả lời

1. Retry tức thì bổ sung tải vào backend chưa hồi phục, gây thêm `503` và vòng phản hồi dương.
2. Backoff tăng khoảng nghỉ khi lỗi kéo dài; jitter phân tán lịch giữa client, tránh cùng retry đúng một mốc.
3. Retry 1–4 có cap lần lượt **200, 400, 800, 1600 ms**.
4. Có. Cap tăng nhưng full jitter có thể lấy bất kỳ giá trị nào trong khoảng mới.
5. Không. Equal jitter với cap 800 ms nằm trong `[400, 800]`.
6. Decorrelated jitter dùng delay trước để chọn khoảng random mới; exponential không jitter chỉ phụ thuộc chỉ số retry/base/cap.
7. Lệch chỉ số: đã dùng `2^r` với `r=1` thay vì `2^(r-1)`.
8. Ít nhất **5 giây**; có thể chờ lâu hơn theo policy/deadline.
9. HTTP-date dựa trên **wall clock**; deadline elapsed trong một process nên dựa trên **monotonic clock** như `System.nanoTime()`.
10. Không retry trước 20 giây chỉ để kịp deadline; dừng hoặc chuyển quy trình khác.
11. Jitter không ngăn payment bị thực hiện hai lần sau timeout/response mất.
12. Không. Phải sửa cú pháp/validation của request.
13. Vì attempt đầu có thể thành công, request có thể terminal hoặc deadline/hủy xảy ra sớm.
14. Có thể nhân thành tới 27 lời gọi dependency sâu nhất, làm quá tải hơn và tăng side effects.
15. Không tái tạo đúng body; một retry không thể bảo đảm cùng request.
16. `202` là công việc đã được nhận để xử lý; cần polling/trạng thái theo hợp đồng.
17. Test được giá trị biên, deadline/cancellation, distribution và lịch retry ổn định, nhanh hơn.
18. Ví dụ: thành công, lỗi terminal, không an toàn khi lặp, body không replayable, hết deadline, hết attempts, caller hủy, cạn retry budget, circuit breaker Open.
19. Các client có thể chọn cùng chuỗi “ngẫu nhiên”, làm mất tác dụng phân tán.
20. First-attempt success rate, retry rate/attempts per operation, HTTP 429/503 trend, origin load và total latency.

## Ghi nhớ

- **Backoff** là khoảng chờ trước retry; **exponential backoff** tăng cap theo số lần retry, và **capped exponential** ngăn nó tăng vô hạn.
- **Jitter** phân tán lịch retry giữa nhiều client. Full jitter dùng `[0, cap]`; equal jitter giữ phần chờ tối thiểu; decorrelated jitter lấy delay trước làm một đầu vào.
- **Exponential không jitter vẫn có thể tạo các đợt tải đồng bộ.** Jitter làm giảm rủi ro, không bảo đảm loại bỏ hoàn toàn.
- **`Retry-After` là hướng dẫn từ server**, có thể là số giây hoặc HTTP-date. Không dùng random để cố tình retry sớm hơn thời gian server khuyến nghị.
- **Deadline tổng, max attempts, retry budget và cancellation luôn quan trọng hơn mong muốn thử thêm.** Khi hết ngân sách, dừng gửi request mới.
- **Chỉ tính delay sau khi xác nhận lỗi có thể phục hồi và thao tác an toàn khi lặp.** Backoff không làm `POST` thanh toán tự lũy đẳng, cũng không làm request body chỉ đọc một lần trở nên replayable.
- **`202` thường dẫn tới polling, `304` là cache validation, còn `429`/`503` là các tình huống cần điều tiết tải**; không dùng một vòng retry cho mọi status.
- **Đo cả success attempt đầu, success cuối, latency tổng, số retry và nguồn tải origin** để biết retry đang giúp hay đang che giấu sự cố.

Trước mỗi lần thử lại, hãy trả lời theo đúng thứ tự: **“Request này được phép gửi lại không? Server có đề nghị đợi bao lâu không? Backoff/jitter chọn bao lâu? Deadline và budget còn đủ không?”**. Chỉ khi tất cả điều kiện đều đạt, một lần retry mới có cơ hội giúp hệ thống hồi phục mà không biến một lỗi tạm thời thành một đợt quá tải mới.
