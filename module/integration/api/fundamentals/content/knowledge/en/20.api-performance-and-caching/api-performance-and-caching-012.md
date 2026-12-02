# Đo hiệu năng theo phân vị và kiểm tra API với tải đại diện

> **Chương:** Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một API cung cấp kết quả học tập có độ trễ trung bình chỉ **180 ms**, nhưng vào giờ cao điểm một số học viên phải chờ hơn **5 giây** và đôi khi gặp timeout. Nhóm phát triển cho biết benchmark đạt “1.000 requests/giây”, song phần lớn request thử nghiệm là GET từ cache, trong khi người dùng thực thường tìm kiếm với bộ lọc nhiều điều kiện, cập nhật hồ sơ, kiểm tra quyền theo tenant và tải chứng chỉ.

Cả hai kết luận “API nhanh” và “API chịu được 1.000 RPS” đều có thể **không đại diện cho trải nghiệm tích hợp thật** nếu cách đo, tập request hoặc dữ liệu thử nghiệm không đúng.

Bài học này trả lời hai câu hỏi gắn chặt với nhau:

1. **Đo như thế nào?** Cần xem phân phối độ trễ, nhất là p50, p95, p99, song song với tỷ lệ thành công, lỗi và timeout.
2. **Đo trong điều kiện nào?** Cần tái hiện hợp lý tỷ lệ endpoint, người dùng, tenant, dữ liệu, cache, authentication, biến động tải, các phụ thuộc và hành vi retry.

Theo phạm vi `INTEGRATION_API_FUNDAMENTALS`, API là **hợp đồng giao tiếp giữa các hệ thống** gồm request–response, dữ liệu, HTTP, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Đo hiệu năng chỉ có giá trị khi **đúng hành vi hợp đồng**: không tính một phản hồi `429` hay `500` như một nghiệp vụ thành công, không bỏ qua phân quyền để tăng RPS, và không coi `202 Accepted` là tác vụ đã hoàn tất.

Sau bài này, bạn có thể:

1. Giải thích **latency percentile**, đọc và diễn giải p50/p95/p99 mà không nhầm với trung bình hoặc giá trị cực đại.
2. Chọn **mốc đo**: client end-to-end, gateway, service, time-to-first-byte và thời gian hoàn thành tác vụ bất đồng bộ.
3. Nhận diện sai lệch từ **mẫu nhỏ, percentile aggregation, timeout, coordinated omission** và việc chỉ đo request thành công.
4. Thiết kế **workload đại diện** theo route mix, dữ liệu, tenant, cache, credential, phân phối tham số, nhịp tải và tỷ lệ lỗi.
5. Phân biệt **offered load, completed throughput, goodput, concurrency** và thời gian xếp hàng.
6. Chọn đúng bài kiểm tra: baseline, load, stress, spike, soak và kiểm thử suy giảm khi dependency lỗi.
7. Đọc số liệu để tìm bottleneck về CPU, database, cache, network, queue, quota hoặc downstream.
8. Viết một **test plan có thể tái lập**, tiêu chí đạt/không đạt và báo cáo minh bạch cho consumer/đội vận hành.

## 1. Đo hiệu năng là kiểm tra một lời hứa, không phải săn điểm benchmark

Một số phát biểu thường gặp:

> “GET chứng chỉ luôn dưới 100 ms.”

> “99% yêu cầu hợp lệ đọc danh sách hoàn tất trong 500 ms.”

> “Trong giờ cao điểm, hệ thống xử lý 300 thao tác hữu ích/s với tỷ lệ lỗi dưới 0,5%.”

Phát biểu đầu mang tính **tuyệt đối** và rất khó bảo đảm trong hệ thống phân tán. Hai phát biểu sau có thể kiểm thử được nếu công bố **cửa sổ đo, cách định nghĩa yêu cầu hợp lệ, điểm đo và workload**.

Một phép thử tốt phải trả lời:

| Câu hỏi | Điều cần ghi rõ |
| --- | --- |
| **Đo cái gì?** | HTTP endpoint, user journey hay tác vụ nghiệp vụ cuối cùng? |
| **Từ đâu đến đâu?** | Request gửi từ client tới lúc nhận headers, đọc xong body hay commit? |
| **Trong bao lâu?** | 5 phút ổn định, 1 giờ cao điểm, một ngày soak? |
| **Ai gọi?** | Mobile, web, backend integration, bot nội bộ, tenant lớn/nhỏ? |
| **Gửi yêu cầu nào?** | Tỷ lệ GET/POST/PATCH, payload, filter và response size thực tế? |
| **Tải đến là bao nhiêu?** | RPS mục tiêu, burst, arrival pattern, concurrency? |
| **Kết quả đúng là gì?** | Thành công HTTP, thành công nghiệp vụ, dữ liệu đúng quyền? |
| **Đạt hay trượt?** | Ngưỡng latency/goodput/error/availability và ràng buộc an toàn. |

Một benchmark đẹp nhưng không trả lời được những câu hỏi này **không đủ để chứng minh API đáp ứng nhu cầu tích hợp**.

## 2. Định nghĩa thời gian phản hồi trước khi đo phân vị

### 2.1. Các mốc không giống nhau

```mermaid
sequenceDiagram
    autonumber
    participant C as API Client
    participant G as Gateway
    participant A as API Service
    participant D as Data Store
    C->>G: Gửi request
    G->>A: Route, kiểm credential
    A->>D: Chờ connection / query
    D-->>A: Dữ liệu
    A-->>G: Headers và body đầu tiên
    G-->>C: First byte / headers
    Note over C: Mốc TTFB
    G-->>C: Phần body còn lại
    Note over C: Mốc đọc xong response
```

Những chỉ số có thể được gọi chung là “API latency” nhưng có ý nghĩa khác nhau:

- **Client end-to-end response time:** từ lúc client bắt đầu request theo công cụ đến lúc đọc xong phản hồi, bao gồm mạng và truyền body.
- **TTFB — Time To First Byte:** đến khi client nhận byte đầu tiên của response theo mốc đo; đặc biệt hữu ích khi body lớn/streaming.
- **Gateway request duration:** thời gian gateway xử lý và trao đổi với upstream theo điểm đo của gateway.
- **Service request duration:** thời gian tại ứng dụng; có thể chưa bao gồm queue ở gateway hoặc mạng client.
- **Dependency latency:** database query, cache lookup, HTTP call sang service khác.
- **Queue wait:** thời gian chờ slot/worker/connection trước khi thật sự xử lý.
- **Async completion latency:** từ lúc job được tiếp nhận đến khi kết thúc nghiệp vụ; khác response time của `202`.

**Không cộng bừa tất cả span tracing**: nhiều span chồng lấn. Khi phân tích request chậm cần tìm **critical path**, và nói rõ mốc nào được thu thập.

### 2.2. Không tráo “phản hồi nhanh” với “nghiệp vụ xong nhanh”

```http
POST /v1/certificate-requests HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json

{"completionAttemptId":"cmp_8245"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/certificate-requests/cerq_8245
Content-Type: application/json

{
  "operationId": "cerq_8245",
  "processingStatus": "PENDING"
}
```

Nếu POST trả trong 90 ms, con số này là **admission latency**. Nếu worker phát hành chứng chỉ sau 45 giây, **completion latency** khoảng 45 giây. Một báo cáo chỉ ghi p95 POST = 90 ms không nói được người dùng chờ bao lâu để có chứng chỉ.

## 3. Phân vị p50, p95, p99 được tính như thế nào?

Một **phân vị** của latency là ngưỡng mà một tỷ lệ đã định các quan sát nằm ở hoặc dưới ngưỡng đó, theo **quy ước ước lượng** cụ thể.

Với \(n\) quan sát đã sắp xếp tăng dần:

\[
t_{(1)} \le t_{(2)} \le \dots \le t_{(n)}
\]

Một định nghĩa kinh nghiệm đơn giản là **nearest-rank**:

\[
P_p = t_{(\lceil p n\rceil)}
\]

trong đó \(p=0{,}50\), \(0{,}95\) hoặc \(0{,}99\), và \(n>0\). Một số thư viện sử dụng nội suy hoặc histogram/t-digest nên kết quả ở mẫu nhỏ có thể hơi khác. **Phải ghi rõ cách tính** khi đối chiếu những bộ công cụ khác nhau.

### 3.1. Ví dụ 20 request

Giả sử độ trễ (ms) đã sắp xếp:

```text
  1:  80     6:  95    11: 110    16: 150
  2:  82     7: 100    12: 115    17: 170
  3:  85     8: 100    13: 120    18: 190
  4:  90     9: 105    14: 125    19: 400
  5:  92    10: 108    15: 130    20: 900
```

Theo nearest-rank:
- p50: vị trí \(\lceil0{,}50\times20\rceil=10\) → **108 ms**.
- p95: vị trí \(\lceil0{,}95\times20\rceil=19\) → **400 ms**.
- p99: vị trí \(\lceil0{,}99\times20\rceil=20\) → **900 ms**.

**Giới hạn:** với chỉ 20 request, p99 thực chất phụ thuộc giá trị **lớn nhất của mẫu**. Không nên dùng 20 mẫu để cam kết p99 production. Kết quả phù hợp cho bài tập toán, không đủ độ tin cậy cho một SLO nghiêm túc.

### 3.2. Cách đọc một phát biểu p95

“p95 latency = 420 ms” gần với ý rằng **95% quan sát thuộc tập đo** không quá 420 ms theo quy tắc tính. Nó **không** nói:
- Mọi request đều dưới 420 ms.
- 5% còn lại chỉ chậm hơn một chút.
- Hệ thống đạt 95% thành công nếu lỗi/timeout bị loại khỏi mẫu.
- Mọi endpoint/tenant có p95 tương tự.
- Giá trị 420 ms đúng cho mọi cửa sổ tương lai.

**Phân vị là mô tả phân phối quan sát**, không phải lời hứa tuyệt đối.

## 4. Vì sao trung bình có thể tạo cảm giác giả về tốc độ?

Giả sử 100 request:
- 95 request mất **100 ms**;
- 4 request mất **800 ms**;
- 1 request mất **5.000 ms**.

Độ trễ trung bình:

\[
\bar{t}=\frac{95\times100+4\times800+1\times5.000}{100}
=177\ \text{ms}
\]

Theo nearest-rank:

| Chỉ số | Giá trị | Điều diễn đạt |
| --- | ---: | --- |
| Mean | **177 ms** | Trung bình tất cả thời gian của 100 mẫu. |
| p50 | **100 ms** | Ít nhất nửa mẫu không vượt 100 ms. |
| p95 | **100 ms** | 95 mẫu đầu đều 100 ms. |
| p99 | **800 ms** | Mẫu thứ 99 là 800 ms. |
| Max | **5.000 ms** | Trường hợp chậm nhất thực tế trong mẫu. |

Đội phát triển chỉ công bố mean = 177 ms sẽ không cho consumer biết **một request mất 5 giây**. Nhưng chỉ công bố p99 = 800 ms cũng bỏ qua outlier 5 giây.

Đối với luồng nhiều API call, một số trường hợp đuôi chậm có thể quyết định trải nghiệm của cả workflow. Hãy quan sát **p50 + p95 + p99 + timeout/error rate + max khi cần** thay vì chọn một số làm đẹp báo cáo.

## 5. p99 khác “thời gian tệ nhất” và khác “99% mọi tương lai”

p99 là phân vị của **mẫu đã thu thập**; giá trị cực đại có thể cao hơn nhiều. Khi phân phối thay đổi do tải, cache, deployment hoặc một provider bên ngoài, p99 tương lai cũng có thể thay đổi.

### 5.1. Đuôi phân phối và ngoại lệ

Một spike p99 có thể do:
- Pool kết nối DB cạn;
- Lock wait;
- Cache miss cho key rất nóng;
- Garbage collection;
- DNS/TLS connect lại;
- Downstream timeout;
- Retry lồng nhau;
- Rate limit;
- Replica lag hoặc yêu cầu read-after-write phải chờ.

Không kết luận “code của endpoint chậm” chỉ từ p99; cần trace/metrics cùng thời điểm.

### 5.2. Xem percentile theo cửa sổ thời gian

Nếu p95 mỗi phút là 200 ms trong 59 phút nhưng một phút còn lại p95 = 5 giây, p95 toàn giờ có thể che sự cố ngắn này. Dashboard nên có:
- Cửa sổ ngắn để phát hiện spike;
- Cửa sổ dài để đánh giá SLO;
- Số request từng bucket;
- Error/timeout cùng thời điểm;
- Route, vùng, tenant tier và cache hit/miss.

Tránh báo “p95 của tháng” mà không biết những giờ cao điểm nguy hiểm đã bị trung bình hóa ra sao.

## 6. Không lấy trung bình các p95/p99 để tính phân vị chung

**Sai phổ biến:** lấy p95 từng node rồi tính trung bình số học để báo p95 toàn hệ thống.

Vì **phân vị không có tính chất cộng tuyến tính**, công thức:

\[
\frac{P_{95,\mathrm{nodeA}}+P_{95,\mathrm{nodeB}}}{2}
\]

**không** nói lên p95 của tất cả request.

### 6.1. Ví dụ phản chứng bằng số lượng mẫu khác nhau

- Node A xử lý **9.900 request**, tất cả 100 ms.
- Node B xử lý **100 request**, tất cả 5.000 ms.

p95 riêng:
- A: 100 ms.
- B: 5.000 ms.

Trung bình p95 hai node = **2.550 ms**.

Nhưng toàn hệ thống có **10.000 request**, trong đó **99%** là 100 ms. p95 tổng theo nearest-rank là **100 ms**, không phải 2.550 ms.

Cũng không thể sửa sai chỉ bằng cách “lấy p95 trọng số theo RPS”: các phân vị của từng tập **không chứa đủ thông tin** để khôi phục phân vị của tập hợp.

### 6.2. Cách tổng hợp đúng

Nếu cần p95 toàn cụm:
- Thu thập **các quan sát gốc** trong phạm vi hợp lý; hoặc
- **Gộp histogram với bucket tương thích**; hoặc
- Dùng cấu trúc tóm tắt phân phối hỗ trợ merge, với sai số/điều kiện được biết rõ.

Histogram độ phân giải thấp có thể làm ước lượng p99 không chính xác. Cần công bố bucket boundaries, số lượng mẫu và cách tính nếu dùng cho cam kết SLO.

### 6.3. Không làm mất phân phối khi xuất báo cáo

Một CSV chỉ có `nodeId, p95, count` không đủ để tính p95 toàn cluster. Nếu cần aggregation, lưu raw observations, bucket counts hoặc mergeable sketch theo chuẩn nội bộ, đồng thời kiểm soát cardinality/cost.

## 7. Cỡ mẫu, độ bất định và độ tin cậy của phân vị

Một chỉ số p99 trên 100 request phụ thuộc vài mẫu đuôi; trên 10.000 request thường có cơ sở hơn nhưng vẫn bị ảnh hưởng bởi **mức độ đại diện và phụ thuộc giữa các request**.

### 7.1. Không có “số mẫu tối thiểu” cố định cho mọi tình huống

Độ tin cậy phụ thuộc:
- Mức phân vị muốn đo: p99 khó hơn p50;
- Phân phối latency và độ biến động;
- Tỷ lệ lỗi/timeout;
- Số mẫu **có hiệu lực**;
- Traffic theo giờ/ngày;
- Tương quan giữa request cùng client/tenant;
- Độ chính xác yêu cầu cho quyết định;
- Thuật toán histogram/sketch.

Không thể khẳng định “cứ 1.000 request là đủ cho p99” trong mọi sản phẩm. Có thể dùng nhiều lần chạy, khoảng tin cậy/bootstrap thích hợp hoặc phân tích độ nhạy khi cần suy luận thống kê, nhưng không xem việc lấy thêm mẫu là thay thế cho workload đại diện.

### 7.2. Nhìn cả số mẫu dưới từng nhánh

Nếu endpoint A chiếm 95% traffic và endpoint B chiếm 5%, p99 gộp dễ phản ánh chủ yếu A. p99 của B cần số mẫu **riêng cho B**. Tương tự khi phân nhóm cache miss, tenant lớn hoặc phiên dùng mobile network.

### 7.3. Không chọn percentile sau khi nhìn kết quả chỉ để “đạt”

Trước bài test, hãy chốt:
- Metric và percentile;
- Ngưỡng/SLI;
- Khoảng thời gian;
- Điều kiện tải;
- Số mẫu/độ tin cậy cần thiết;
- Cách xử lý lỗi và timeout.

Nếu sau chạy mới đổi từ p99 sang p90 vì p99 xấu, kết luận không còn trung thực.

## 8. Lỗi, timeout và các quan sát bị thiếu

Một bài test có **9.000 response thành công dưới 200 ms** và **1.000 timeout sau 10 giây**. Nếu thống kê latency chỉ trên 9.000 request thành công, p99 có thể rất đẹp, trong khi **10% request không hoàn tất thành công**.

### 8.1. Phải tách ba kết quả

| Kết quả | Ví dụ | Cần ghi nhận |
| --- | --- | --- |
| **Response thành công** | 200/201/202 với ngữ nghĩa đúng. | Latency theo mốc đã chọn, body, business status khi phù hợp. |
| **Response lỗi HTTP** | 429, 500, 503, 504, 403. | Latency của lỗi, mã/nhóm lỗi, tỷ lệ và nguyên nhân. |
| **Không có response hợp lệ** | Network timeout, TLS failure, connection reset. | Deadline, thời gian quan sát đến timeout, loại lỗi và attempt count. |

Không đưa toàn bộ HTTP 4xx vào “availability error” mà không có taxonomy: `400` do client gửi dữ liệu sai có thể được loại khỏi SLI provider theo contract. Nhưng **không loại 429/503 chỉ vì chúng làm số xấu**; định nghĩa error budget phải rõ và nhất quán.

### 8.2. Quan sát bị cắt (*censoring*)

Một request có timeout tại 5 giây cho biết nó **chưa thành công trước 5 giây**, không cho biết thời gian thực nó cần nếu được chờ vô hạn. Việc gán timeout = 5.000 ms, loại bỏ hoàn toàn hoặc coi là “success 5.000 ms” đều có ý nghĩa khác nhau.

Thiết kế tốt:
- Báo **timeout count/rate** riêng;
- Công bố latency distribution áp cho tập nào;
- Với SLI “thành công trong ≤500 ms”, request timeout **không đạt**;
- Không dùng latency của successful-only để tuyên bố “99% mọi request thành công nhanh”.

### 8.3. SLI theo request hợp lệ có thể mạnh hơn p95 có điều kiện

Ví dụ:

\[
\text{Fast-success ratio} =
\frac{\#\{\text{eligible request thành công trong }\le 500\mathrm{ms}\}}
{\#\{\text{mọi eligible request}\}}
\]

Nếu 98% request thành công trong 500 ms, 1% lỗi và 1% timeout, thì tỷ lệ **fast success = 98%**, không được báo 99% chỉ vì p99 trong nhóm thành công rất thấp.

## 9. Mốc đo client, gateway và service phải được đối chiếu

Một request có:
- Client end-to-end: **800 ms**;
- Gateway upstream duration: **650 ms**;
- Application handler duration: **120 ms**;
- DB query: **70 ms**.

Khoảng chênh lệch có thể nằm ở gateway queue, network, proxying, TLS, connection acquisition hoặc truyền body. **Không thể xác định bằng cách trừ số một cách máy móc** nếu đồng hồ/mốc đo khác nhau và spans chồng lấn.

### 9.1. Tracing để tìm critical path

Một trace hữu ích có:
- Request/correlation ID;
- Route template, status, tenant tier hoặc workload class;
- Thời gian gateway, authentication, authorization;
- DB pool wait và query duration;
- Downstream attempts và timeout;
- Cache hit/miss;
- Serialization và response write;
- Retry attempts.

Không đưa raw access token, email, tên người học hoặc dữ liệu nhạy cảm vào trace để “dễ debug”.

### 9.2. Đặt điểm phát tải đủ gần hoặc đủ giống người dùng

Một benchmark chạy ngay trong datacenter thường giảm RTT và packet loss; không nhất thiết đại diện người dùng di động vùng xa. Có thể cần hai phép đo:
- **Server capacity test** từ vị trí ổn định để xác định bottleneck backend;
- **End-user synthetic/real-user measurement** với điều kiện mạng đại diện để đánh giá trải nghiệm.

Không trộn hai loại rồi công bố một p95 không có định nghĩa.

## 10. Workload đại diện là gì?

Một workload đại diện là tập request, thứ tự/hành vi, dữ liệu và nhịp tải **phản ánh đủ sát nhu cầu cần kiểm chứng**. Không phải bản sao hoàn hảo production; nhưng phải minh bạch về các sai khác làm thay đổi kết luận.

Một API chứng chỉ có thể nhận:
- 55% GET chi tiết;
- 20% GET danh sách có filter và pagination;
- 10% PATCH ghi chú;
- 10% POST tiếp nhận cấp chứng chỉ;
- 5% GET trạng thái operation.

Đây là **tỷ lệ minh họa**, không phải thống kê thật. Nếu test 100% GET chi tiết cached rồi tuyên bố đạt tải cho toàn API, kết quả có thể không liên quan đến workload vận hành.

### 10.1. Sáu chiều phải mô tả

1. **Operation mix:** route, method, trạng thái HTTP/kinh doanh.
2. **Payload/data shape:** kích thước body, số item, độ phức tạp filter/sort.
3. **Caller population:** user, tenant, role, client type, tỷ lệ phiên có quyền.
4. **State:** dữ liệu đã tồn tại, mới tạo, vừa sửa, đã xóa, cache nóng/lạnh.
5. **Arrival pattern:** phân phối thời điểm, tải cao/thấp, burst, concurrency.
6. **Environment/dependencies:** DB size/index, mạng, config, provider quota, failures.

Nếu chỉ khớp RPS nhưng lệch năm chiều còn lại, workload vẫn có thể **không đại diện**.

## 11. Xây operation mix theo hành trình người dùng

Một người dùng mở trang chứng chỉ có thể:
1. Gọi GET hồ sơ;
2. Gọi GET danh sách 20 chứng chỉ;
3. Xem chi tiết một chứng chỉ;
4. Có thể tải PDF;
5. Có thể yêu cầu cấp chứng chỉ mới.

Thay vì phát các request độc lập hoàn toàn, hãy mô hình hóa **hành trình và điều kiện phụ thuộc**:
- Chỉ một số người dùng mới thực hiện POST;
- POST tạo resource mới và có thể kéo theo GET đọc sau ghi;
- Client sau 202 có thể polling operation;
- User chỉ tải PDF khi có chứng chỉ được quyền tải;
- Request lỗi 401 không phải trường hợp thành công của journey.

### 11.1. Ví dụ workload matrix

| Operation | Tỷ trọng request | Dữ liệu điển hình | Đường nóng có nguy cơ |
| --- | ---: | --- | --- |
| GET certificate by ID | 55% | 2–20 KiB, đa số có sẵn | Cache + DB read + authorization. |
| GET certificate collection | 20% | Page 20–100 item, filter/sort | DB index + count + pagination. |
| PATCH certificate note | 10% | JSON nhỏ, `If-Match` | Transaction, lock, audit event. |
| POST issuance request | 10% | JSON nhỏ, `Idempotency-Key` | Admission + durable enqueue. |
| GET operation status | 5% | JSON 1–4 KiB | Read state + polling/TTL. |

Đây là **một cấu hình thử nghiệm**; cần cập nhật theo telemetry thật, giữ thông tin tổng hợp không lộ PII. Nếu đang chuẩn bị ra mắt sản phẩm chưa có traffic, dùng ước lượng business journey có lý do và đánh dấu rõ giả định.

### 11.2. Một RPS giống nhau có thể gây chi phí rất khác

GET cached 1 KiB có thể rẻ hơn một POST tạo báo cáo và gọi ba provider. Thông lượng “300 RPS” không tự mô tả CPU, DB writes hay external quotas. Khi kiểm thử tải đại diện phải cân nhắc **cost-weighted operation mix** và tổng nghiệp vụ hoàn tất.

## 12. Dữ liệu kiểm thử phải có quy mô và phân phối đúng

Một database staging có **1.000 record** khác xa production có **50 triệu record**. Query plan, cardinality, index selectivity, cache residency, sort và pagination có thể thay đổi theo kích thước.

### 12.1. Những đặc điểm dữ liệu cần mô phỏng

- Tổng số resource và số resource mỗi tenant;
- Tỷ lệ active/archived/deleted;
- Độ dài các trường text, kích thước JSON/file;
- Giá trị null, số trường tùy chọn;
- Số quan hệ course–learner–certificate;
- Selectivity của filter như `status`, `issuedAt`, `courseId`;
- Phân phối page depth: trang đầu, trang sâu, cursor tiếp;
- Độ nhiều của khóa hot/học viên đông hoạt động;
- Số tenant lớn so với tenant nhỏ;
- Việc cập nhật làm invalidation cache/index.

**Không chỉ tạo một triệu bản ghi giống nhau.** Dữ liệu có phân phối sai khiến query plan và cache hit không phản ánh production.

### 12.2. An toàn dữ liệu thử nghiệm

Ưu tiên dữ liệu tổng hợp/anonymized đủ an toàn và được phép sử dụng. Không sao chép token, mật khẩu, email, ngày sinh hay kết quả học tập thật vào test environment thiếu kiểm soát. Nếu cần đặc tính thống kê của dữ liệu thật, có thể rút ra **phân phối tổng hợp không nhận diện cá nhân** theo quy trình dữ liệu được phép.

## 13. Tenant, role và permission ảnh hưởng latency thật

Trong API tích hợp đa tenant, kiểm soát truy cập có thể gồm:
- Xác minh access token;
- Đọc tenant membership;
- Kiểm scope/action;
- Kiểm ownership hoặc course assignment;
- Áp row-level/object-level authorization;
- Field projection theo quyền.

Nếu benchmark bypass authn/authz hoặc dùng một user admin có toàn quyền, kết quả **không đại diện** cho một học viên/giảng viên bình thường.

### 13.1. Phân phối tenant lệch thường quan trọng hơn tenant trung bình

Một số tenant có hàng triệu certificates, phần lớn tenant chỉ có vài trăm. Test chỉ một tenant nhỏ có thể che query scan ở tenant lớn; test chỉ tenant lớn có thể không phản ánh cache locality của tập tenant rộng. Có thể phân tầng:
- Tenant nhỏ;
- Tenant trung bình;
- Tenant lớn;
- Tenant “hot” có burst;
- Tenant có role/relationship phức tạp.

Đừng gắn tenant ID nhạy cảm vào báo cáo công khai; dùng nhóm kích thước/tiers hoặc mã giả đã bảo vệ.

### 13.2. Không hy sinh quyền để đạt p99 đẹp

Một “fast path” lấy certificate theo ID mà bỏ tenant filter có thể nhanh nhưng sai. Test phải xác minh **không rò dữ liệu ngoài quyền**, kể cả trong cache, batch và pagination. Không coi mọi 403 là lỗi hiệu năng: cần phân loại request dự kiến bị từ chối và request hợp lệ.

## 14. Cache nóng, cache lạnh và cache miss phải được đo riêng

Nếu mọi request gửi cùng một `certificateId`, kết quả dễ đạt hit ratio 99,9% trên một key. Production với hàng triệu ID có thể có hit ratio thấp hơn.

### 14.1. Ba pha hữu ích

1. **Cold cache:** bắt đầu chưa có key trong cache, xem ảnh hưởng khởi động.
2. **Warm-up:** cho cache/connection pool/JIT ổn định theo quy trình test.
3. **Steady state:** đo trong cửa sổ tương đối ổn định, giữ tỷ lệ hit/miss có cơ sở.

Không dùng warm-up như dữ liệu SLO chính nếu mục tiêu là steady-state; nhưng cũng **không giấu cold-start** nếu deploy thường xuyên hoặc cold cache là trải nghiệm quan trọng.

### 14.2. Đo hit và miss riêng

Ví dụ:
- p95 cache hit: 30 ms;
- p95 cache miss: 450 ms;
- Hệ thống có 90% hit.

Không được tính p95 chung bằng \(0{,}9\times30+0{,}1\times450\). Cần gộp **toàn bộ phân phối quan sát**, không trung bình phân vị.

### 14.3. Độ mới và quyền là điều kiện bắt buộc

Khi test cache:
- Cache key theo tenant/subject/authorization context đúng mức;
- `Cache-Control`, `ETag`, `Vary` và TTL được áp đúng;
- Ghi xong đọc lại không trả stale trái read-your-writes contract;
- Thu hồi quyền không tiếp tục được phép đọc do cache Permit cũ;
- Cache stampede không tạo DB overload.

Cache nhanh nhưng sai quyền hoặc sai độ mới **không đạt bài kiểm thử**.

## 15. Tải đại diện cần mô hình thời gian, không chỉ tổng số request

Hai workload đều có 60.000 request/10 phút nhưng khác nhau:
- A gửi đều 100 req/s;
- B gửi phần lớn request trong vài đợt 1.000 req/s rồi yên lặng.

Tổng request bằng nhau nhưng B có thể gây cạn connection pool, 429, queue và p99 rất cao.

### 15.1. Các đặc trưng nhịp tải cần xét

- Tải nền trong giờ thấp;
- Giờ cao điểm;
- Burst khi bắt đầu buổi học/đăng ký;
- Thao tác đồng loạt sau thông báo;
- Scheduled jobs (đồng bộ cuối ngày);
- Retry traffic sau sự cố;
- Sự kiện marketing/ra mắt;
- Traffic từ partner có schedule riêng.

Nếu biết lịch tải thật, xây kịch bản theo **đỉnh và nhịp thực tế**, không chỉ average RPS ngày.

### 15.2. Sự khác biệt giữa arrival rate và concurrency

Arrival rate là số request bắt đầu trên đơn vị thời gian; concurrency là số request cùng đang trong hệ thống tại một thời điểm. Cùng arrival rate nhưng khi latency tăng, **concurrency cần để duy trì tải cũng tăng** nếu hệ thống còn nhận request.

Không gán “100 virtual users = 100 RPS” một cách mặc định; mỗi virtual user có think time, duration và workflow khác nhau.

## 16. Open-loop và closed-loop: hai kiểu sinh tải

### 16.1. Closed-loop

Một virtual user:
1. Gửi request;
2. Đợi response;
3. Có thể “think time”;
4. Gửi request tiếp.

Khi server chậm, người dùng ảo tự giảm tốc độ gửi. Mô hình này phù hợp cho một số tương tác người dùng thật, nhưng có thể **che tải đến** nếu dùng để chứng minh hệ thống chịu được một offered rate độc lập.

### 16.2. Open-loop

Bộ tạo tải lên lịch request theo arrival rate đặt trước, ít phụ thuộc vào thời gian hoàn tất từng request. Nó giúp quan sát điều gì xảy ra khi offered rate **vượt capacity**: queue dài, lỗi tăng, goodput plateau.

Tuy nhiên, công cụ phải có đủ CPU/kết nối/virtual users để thực sự phát được tải theo lịch. Khi **load generator tự bão hòa**, số request thực phát thấp hơn mục tiêu và kết quả không còn chứng minh capacity của API.

### 16.3. Coordinated omission

**Coordinated omission** xảy ra khi công cụ đo/sinh tải vô tình **ngừng gửi hoặc không ghi nhận những request đáng lẽ đến trong thời gian hệ thống chậm**, làm histogram latency trông tốt hơn so với tác động của một arrival stream đã dự kiến.

Ví dụ, generator định gửi 100 req/s nhưng trong một lần request chờ 5 giây, vòng lặp chặn không tạo những request tiếp theo. Chỉ request 5 giây được ghi nhận; các lần đến dự kiến bị bỏ qua không được thể hiện.

Cách xử lý:
- Chọn mô hình phát tải khớp traffic thật;
- Dùng công cụ/schedule có thể phát theo arrival rate nếu kiểm tra capacity theo offered load;
- Theo dõi `scheduled vs started vs completed vs dropped iterations`;
- Cân nhắc cách ghi nhận latency đối với **scheduled arrivals** và hàng đợi;
- Không gọi mọi closed-loop test là sai: nó có thể đúng với hành vi người dùng có think time, nhưng không trả lời mọi câu hỏi capacity.

## 17. Little's Law liên hệ throughput, latency và concurrency

Với một hệ thống ổn định và ranh giới đo thống nhất:

\[
L = \lambda W
\]

Trong đó:
- \(L\): số request trung bình **đang có trong hệ thống**;
- \(\lambda\): throughput ổn định (request/s);
- \(W\): thời gian trung bình request ở trong hệ thống (giây).

Ví dụ throughput **400 req/s**, thời gian trung bình **0,25 giây**:

\[
L=400\times0{,}25=100
\]

Trong điều kiện giả định, có khoảng **100 request trung bình in-flight** trong ranh giới đã đo.

### 17.1. Ba lỗi thường gặp

1. Dùng **p95** thay \(W\), trong khi công thức dùng **trung bình**.
2. Dùng **offered rate 800 req/s** khi service chỉ hoàn tất 400 req/s và backlog đang tăng; trạng thái không ổn định.
3. Trộn thời gian end-to-end của client với concurrency chỉ đếm request trong service mà không tính queue/network cùng phạm vi.

Little's Law giúp kiểm tra tính hợp lý của số liệu, **không phải** công thức đo p99 hoặc đảm bảo latency dưới tải quá khả năng.

## 18. Chọn loại kiểm thử phù hợp mục tiêu

| Loại test | Mục tiêu | Kịch bản mẫu | Dấu hiệu cần theo dõi |
| --- | --- | --- | --- |
| **Baseline/smoke** | Xác minh test script, auth, correctness, nguồn đo. | Tải nhẹ, ít request, đầy đủ route. | Số request, status, data đúng. |
| **Load test** | Đánh giá chất lượng tại mức tải dự kiến. | Tải ổn định mức giờ cao điểm. | p95/p99, goodput, error, resources. |
| **Stress test** | Tìm điểm bão hòa và chế độ suy giảm. | Tăng RPS qua ngưỡng dự kiến. | Throughput plateau, 429/503, queue. |
| **Spike test** | Kiểm tra burst nhanh và recovery. | Từ 100 lên 800 RPS rồi giảm. | Queue growth, recovery, autoscaling delay. |
| **Soak/endurance** | Phát hiện vấn đề khi chạy lâu. | Tải ổn định nhiều giờ theo điều kiện cho phép. | Memory leak, pool exhaustion, disk/log growth. |
| **Resilience/fault-injection** | Kiểm tra hành vi khi phụ thuộc chậm/lỗi. | DB replica lag, downstream timeout, cache failure. | Fail-safe, retries, deadline, time to recover. |
| **Capacity planning** | Ước lượng giới hạn phục vụ có margin. | Nhiều mức load, đủ dữ liệu thực. | Goodput tối đa trong error/latency budget. |

**Không chạy stress/spike gây ảnh hưởng production nếu chưa được phê duyệt và có biện pháp an toàn.** Công cụ tải phải dùng môi trường, tenant, quota và dữ liệu được phép. Ngay cả staging cũng có thể dùng chung DB hoặc provider với production.

### 18.1. Mức tải phải có cơ sở

Ví dụ một sản phẩm dự đoán giờ cao điểm 300 RPS. Có thể kiểm:
- Baseline: 30 RPS;
- Expected: 300 RPS;
- Headroom: 390 RPS;
- Spike: 600 RPS trong khoảng thời gian được phê duyệt.

Đây chỉ là **minh họa**, không phải bộ ngưỡng tiêu chuẩn. Mức thử phải căn cứ telemetry, tăng trưởng và điều kiện hạ tầng.

## 19. Quy trình chạy một phép thử có thể tái lập

### 19.1. Trước khi chạy

- Chốt mục tiêu và tiêu chí đạt/không đạt.
- Chốt môi trường, version, cấu hình feature flags.
- Xác nhận dữ liệu, tenancy, role, token/credential test.
- Kiểm sức khỏe DB, cache, queue, downstream và quota.
- Đảm bảo load generator đủ năng lực.
- Có kế hoạch dừng an toàn, người phụ trách và thời gian thử.
- Thiết lập dashboard, trace sampling, metrics và logs.
- Kiểm thử correctness của từng route bằng lượng tải nhỏ.

### 19.2. Trong khi chạy

- Warm-up và ramp-up theo lịch.
- Ghi offered/started/completed requests; không chỉ RPS trả về.
- Theo dõi p50/p95/p99 cùng rate lỗi/timeout.
- Quan sát CPU, memory, DB connections, lock waits, cache hit, network, queue, provider throttle.
- Theo dõi job/operation terminal completion nếu có 202.
- Ghi thời điểm deploy, failover, GC hoặc cache invalidation.
- Dừng khi vượt safety guardrails đã thỏa thuận.

### 19.3. Sau khi chạy

- Chờ job nền kết thúc hoặc ghi rõ phần chưa hoàn tất.
- Tổng hợp phân phối latency theo đúng phạm vi.
- Tính goodput và success rate.
- Đối soát số resource được tạo để phát hiện duplicate/mất dữ liệu.
- Kiểm bất biến tenant/quyền, concurrency và idempotency.
- Phân tích bottleneck, đề xuất một thay đổi có thể đo.
- Lưu test config, dataset/version, dashboard và hạn chế trong kết luận.

## 20. Một kế hoạch tải minh họa bằng JSON

Đây là **đặc tả minh họa**, không phải format chuẩn của một công cụ:

```json
{
  "testName": "certificate-api-representative-load",
  "environment": "isolated-staging",
  "targetOfferedRateRps": 300,
  "steadyDurationSeconds": 600,
  "warmupSeconds": 120,
  "arrivalModel": "scheduled-arrivals",
  "operationMix": [
    {"name": "GET certificate", "weight": 0.55},
    {"name": "GET list", "weight": 0.20},
    {"name": "PATCH note", "weight": 0.10},
    {"name": "POST issue request", "weight": 0.10},
    {"name": "GET operation", "weight": 0.05}
  ],
  "cacheState": "warm-realistic-key-distribution",
  "tenantDistribution": "small-medium-large-hot",
  "dataset": "synthetic-production-shape",
  "authentication": "real-validation-test-identities",
  "clientTimeoutMs": 5000,
  "limits": {
    "maxPayloadKiB": 256,
    "maxGeneratedJobs": 3000
  },
  "safety": {
    "stopIfGlobalErrorRateAbove": 0.15,
    "stopIfSharedDependencyUnhealthy": true
  }
}
```

**Quan trọng:** dùng response của ứng dụng để xác minh nghiệp vụ và kiểm tra stop conditions bằng monitor được tích hợp với công cụ. Đặc tả không tự giới hạn tải nếu không có implementation thực thi. Nếu đang đo capacity với offered load độc lập, phải kiểm **actual started rate** khớp gần lịch mục tiêu và ghi dropped iterations.

## 21. Script tải tham khảo: lịch arrival rate và route mix

Ví dụ dưới dùng cú pháp **k6 JavaScript** cho mục đích giảng dạy, chạy ở môi trường thử nghiệm được phép. Phải thay base URL, token, ID, dữ liệu và các điều kiện an toàn bằng tài nguyên test đã cấp.

```js
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    representative_load: {
      executor: "ramping-arrival-rate",
      startRate: 10,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 400,
      stages: [
        { duration: "2m", target: 30 },
        { duration: "5m", target: 100 },
        { duration: "2m", target: 100 },
        { duration: "1m", target: 10 }
      ]
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    "http_req_duration{scenario:representative_load}": [
      "p(95)<500",
      "p(99)<1500"
    ]
  }
};

const baseUrl = __ENV.BASE_URL || "https://api.example.test";

export default function () {
  if (!__ENV.ACCESS_TOKEN) {
    throw new Error("Missing test access token");
  }

  const headers = {
    Authorization: "Bearer " + __ENV.ACCESS_TOKEN,
    Accept: "application/json"
  };

  // Random mix chỉ minh họa tỷ lệ gần đúng khi đủ mẫu.
  const x = Math.random();
  let response;

  if (x < 0.55) {
    response = http.get(
      baseUrl + "/v1/certificates/cert_synthetic_1",
      {
        headers,
        tags: { name: "GET /v1/certificates/{id}" }
      }
    );
  } else if (x < 0.75) {
    response = http.get(
      baseUrl + "/v1/certificates?limit=20&status=ISSUED",
      {
        headers,
        tags: { name: "GET /v1/certificates" }
      }
    );
  } else if (x < 0.85) {
    response = http.patch(
      baseUrl + "/v1/certificates/cert_synthetic_2",
      JSON.stringify({ note: "Synthetic test note" }),
      {
        headers: {
          ...headers,
          "Content-Type": "application/json",
          "If-Match": "\"synthetic-version\""
        },
        tags: { name: "PATCH /v1/certificates/{id}" }
      }
    );
  } else if (x < 0.95) {
    response = http.post(
      baseUrl + "/v1/certificate-requests",
      JSON.stringify({ completionAttemptId: "synthetic_attempt" }),
      {
        headers: {
          ...headers,
          "Content-Type": "application/json",
          "Idempotency-Key": "synthetic-illustration-only"
        },
        tags: { name: "POST /v1/certificate-requests" }
      }
    );
  } else {
    response = http.get(
      baseUrl + "/v1/certificate-requests/op_synthetic_1",
      {
        headers,
        tags: { name: "GET /v1/certificate-requests/{id}" }
      }
    );
  }

  check(response, {
    "expected HTTP response": (r) =>
      [200, 201, 202, 204].includes(r.status)
  });
}
```

### 21.1. Điều phải sửa trước khi chạy thật

Đoạn code **không phải load-test production sẵn dùng**:

- `BASE_URL` đang là domain ví dụ.
- `ACCESS_TOKEN` phải là credential test có quyền tối thiểu; không hardcode secret.
- Những ID và ETag cố định có thể dẫn đến 404/412, làm sai workload.
- `Idempotency-Key` cố định khiến nhiều POST trùng một operation, không phản ánh số nghiệp vụ tạo mới.
- Nếu nhiều VU sửa **cùng** tài nguyên, contention sai với workload dự kiến.
- Dùng `Math.random()` cho route mix cần đủ mẫu và kiểm tỷ trọng thực tế.
- Không mô hình hóa hành trình người dùng, timeout từng request, retry budget, pagination cursor, distribution dữ liệu và job completion.
- Threshold toàn kịch bản dễ che p99 route nặng; cần threshold theo route và kiểm sự thành công nghiệp vụ.
- Tải thực tế của generator có thể thấp hơn lịch nếu VU/cpu bị giới hạn; phải theo dõi `dropped_iterations` và request started rate.
- Công cụ có thể mặc định xem một số status là failed; cần khai báo **expected response** cho 202/4xx nghiệp vụ có chủ đích thay vì cho tất cả request bị từ chối như success.

**Không dùng đoạn script này để phát tải vào môi trường thật chưa được phê duyệt.** Mục tiêu của nó là minh họa cấu trúc một bài test có lịch tải, route tags và phân vị.

### 21.2. Một generator tốt phải tạo state hợp lệ

Với PATCH và POST, nên:
1. Chuẩn bị tập resource/tenant được phép.
2. Mỗi VU chọn resource thuộc scope của mình.
3. Lấy ETag hiện tại rồi cập nhật có điều kiện nếu workflow yêu cầu.
4. Tạo idempotency key mới cho mỗi **ý định nghiệp vụ mới**, giữ key khi **retry cùng ý định**.
5. Lưu operation ID hợp lệ sau 202 để polling.
6. Xác minh terminal status và tác dụng phụ cuối.
7. Dọn dữ liệu test theo quy trình cho phép.

Không “sửa test cho xanh” bằng cách bỏ If-Match, phân quyền hoặc validation.

## 22. Định nghĩa SLI và SLO có thể kiểm tra được

Một SLI cần chỉ rõ **tập eligible request** và điều kiện đạt. Ví dụ:

> Trong 28 ngày, ít nhất 99% các yêu cầu đọc chứng chỉ hợp lệ nhận phản hồi đúng trong ≤500 ms end-to-end theo phép đo synthetic đã công bố.

Một dạng toán học:

\[
\mathrm{FastSuccessRate}=
\frac{\mathrm{GoodRequests}_{\le 500ms}}
{\mathrm{EligibleRequests}}
\]

Lưu ý:
- **Good** phải đúng HTTP/business contract và đủ dữ liệu/quyền.
- **Eligible** phải có quy tắc rõ; không tùy tiện loại nhóm chậm.
- Lỗi và timeout có thể là bad event tùy SLI; cần quyết định trước.
- Không đánh đồng end-to-end synthetic với RUM trên toàn thế giới.
- Đo trong cùng scope, cửa sổ, tải và client profile.

### 22.1. p95 latency và fast-success ratio không hoàn toàn tương đương

“p95 của response thành công dưới 500 ms” có thể đạt dù 20% request bị lỗi. “95% yêu cầu hợp lệ thành công trong 500 ms” không thể đạt trong trường hợp đó. Với API quan trọng, dùng **tỷ lệ đáp ứng nhanh và đúng** có thể giảm nguy cơ bỏ qua lỗi.

### 22.2. Cần có thông lượng mục tiêu

Một service đạt p95 100 ms khi chỉ nhận 10 req/s không có nghĩa đáp ứng 1.000 req/s. Một bài test với SLO latency phải **gắn với offered load và throughput đạt được**. Nếu generator không phát đủ request mục tiêu, kết quả không chứng minh capacity.

### 22.3. SLO của job async

Ví dụ:
- 99% POST tiếp nhận job phản hồi trong 500 ms;
- 99% job đủ điều kiện hoàn tất trong 10 phút;
- Tỷ lệ job terminal failure dưới mục tiêu đã định nghĩa;
- Có backlog/oldest pending age để không bỏ qua job kẹt.

Không báo p95 admission 100 ms như p95 thời gian cấp chứng chỉ.

## 23. Bảng kết quả tải giả định và cách đọc

Giả sử sau warm-up, cùng workload mix và data shape, chạy ba mức tải riêng biệt:

| Offered RPS | Completed goodput | Lỗi/timeout | p50 success | p95 success | p99 success | Queue wait p95 | CPU |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **100** | 99/s | 0,3% | 80 ms | 210 ms | 450 ms | 12 ms | 38% |
| **250** | 246/s | 1,0% | 110 ms | 470 ms | 1.200 ms | 100 ms | 72% |
| **400** | 260/s | 31% | 190 ms | 2.100 ms | 6.000 ms | 1.700 ms | 96% |

**Dữ liệu hoàn toàn giả định.** “Lỗi/timeout” và goodput không nhất thiết tạo thành 100% request trong mọi cửa sổ vì có request đang in-flight; ở ví dụ coi các cửa sổ đã đủ ổn định và có đối soát.

### 23.1. Diễn giải

- Tại 100 RPS, goodput gần offered rate, p99 còn thấp.
- Tại 250 RPS, goodput gần offered rate nhưng p99 tăng mạnh, có thể vượt SLO.
- Tại 400 RPS, offered load tăng nhưng **goodput chỉ 260/s**: có dấu hiệu **capacity saturation**, queue wait và error tăng.
- CPU 96% là một tín hiệu nhưng **chưa chứng minh** CPU là bottleneck duy nhất; cần kiểm DB/connection pool, GC, downstream và latency breakdown.
- Nếu mục tiêu là p95 ≤500 ms và error <1% tại 300 RPS, không thể kết luận đạt từ hai mức 250 và 400; cần test đúng 300 và tính uncertainty.

### 23.2. Vì sao không gọi 400 RPS là “capacity” của API?

400 là **tải gửi vào**, không phải số nghiệp vụ tốt hoàn tất. “Capacity” phải đi kèm điều kiện: ví dụ goodput tối đa khi p95 ≤500 ms, tỷ lệ lỗi dưới ngưỡng, không vi phạm an toàn/quyền và hệ thống không có backlog tăng vô hạn.

## 24. Khi p99 xấu, điều tra từ phân phối đến nguyên nhân

Một thứ tự điều tra thực dụng:

1. **Xác nhận mẫu:** cùng route, thời gian, traffic mix, status, cache hit/miss chưa?
2. **Xác nhận client:** có timeout, generator saturation hoặc network issue?
3. **Kiểm offered vs completed:** queue có đang tăng không?
4. **Tách server/TTFB/transfer:** chậm vì backend hay payload/network?
5. **Tìm critical path trong tracing:** DB wait, lock, pool, remote call, serialization?
6. **Kiểm cache:** hot-key expiry, stampede, miss ratio, invalidation?
7. **Kiểm downstream:** quota, retry, timeout, circuit breaker?
8. **Kiểm concurrency:** pool, worker, GC, CPU throttling?
9. **Đối chiếu deployment/config:** phiên bản mới, feature flags, index hoặc data shape thay đổi?
10. **Thử một thay đổi có kiểm soát** và chạy lại cùng workload.

### 24.1. Không chỉ tối ưu route nặng nhất theo trung bình

Một endpoint ít request nhưng p99 = 30 giây có thể chặn business journey quan trọng; một endpoint rất nóng với p95 = 400 ms có thể tiêu thụ phần lớn CPU. Ưu tiên theo **tác động người dùng, tính nghiêm trọng nghiệp vụ, tần suất và chi phí khắc phục**, không chỉ theo một bảng xếp hạng p99.

## 25. Kiểm tra hồi quy hiệu năng sau thay đổi API

Một thay đổi như:
- Bổ sung kiểm authorization theo object;
- Thay query pagination;
- Bật compression;
- Thêm cache;
- Chuyển DB hoặc search index;
- Đổi serializer;
- Thêm kiểm chữ ký webhook;
- Đổi giới hạn page size;

có thể làm p95/p99 hoặc goodput thay đổi. Không được bỏ kiểm quyền để bảo toàn p99: cần **tối ưu implementation của điều kiện bắt buộc**.

### 25.1. So sánh A/B có kiểm soát

Chạy cùng:
- Workload matrix;
- Data set và index;
- Cache cold/warm policy;
- Offered load và ramp schedule;
- Cấu hình/size máy;
- Mốc đo;
- Phiên bản dependency và chính sách retry.

Lặp nhiều lần nếu cần để tránh kết luận từ một run bất thường. Ghi rõ sự khác biệt không kiểm soát được, ví dụ noisy neighbors hoặc provider quota.

### 25.2. Regression không chỉ là “p95 tăng”

Một thay đổi có thể:
- p95 giảm 10%;
- Error rate tăng từ 0,1% lên 3%;
- Cost per operation tăng 50%;
- Dữ liệu cache stale;
- Quyền tenant bị vi phạm.

Không được gọi đây là cải thiện thành công chỉ vì biểu đồ latency đẹp hơn.

## 26. Một báo cáo kiểm thử tải tốt cần những trường gì?

Báo cáo nên cho phép người khác **tái lập và kiểm tra kết luận**, không chỉ xem ảnh dashboard.

### 26.1. Mẫu cấu trúc báo cáo

```yaml
test_id: certificate-api-load-2026-11-27
service: INTEGRATION_API_FUNDAMENTALS
environment: isolated-staging
build_version: example-build-1
data_version: synthetic-dataset-v3
workload:
  scenario: representative-user-journey
  offered_rps_target: 250
  arrival_model: scheduled-arrivals
  duration_minutes: 10
  warmup_minutes: 2
  operation_mix:
    get_certificate: 0.55
    get_collection: 0.20
    patch_note: 0.10
    post_certificate_request: 0.10
    get_operation: 0.05
measurement:
  point: client-response-body-complete
  percentile_method: mergeable-histogram
  success_definition: expected-business-result
  timeouts_counted_as_bad: true
observed:
  started_requests: 150000
  completed_requests: 149700
  successful_requests: 148200
  p50_ms_successful: 110
  p95_ms_successful: 470
  p99_ms_successful: 1200
  incomplete_requests: 300
constraints:
  tenant_isolation_verified: true
  duplicate_side_effects_detected: 0
  secrets_in_logs: false
notes:
  - Các số liệu chỉ minh họa cấu trúc báo cáo.
  - Cần nêu dữ liệu nguồn và kiểm tra tổng số khi dùng thật.
```

Ví dụ này không phải số liệu đo thật. Các field `constraints` phải **được kiểm thử/xác minh** mới có thể ghi true trong báo cáo production, không mặc định suy ra từ không thấy lỗi.

### 26.2. Tối thiểu phải có

- Hệ thống/version/environment;
- Dữ liệu và phân phối test;
- Workload mix, arrival rate, concurrency và ramp schedule;
- Mốc đo, phương pháp percentile, mẫu và thời gian;
- Offered, started, completed, success, error, timeout, dropped load;
- p50/p95/p99 theo route và tổng hợp đúng;
- Resource/DB/cache/network/queue metrics;
- Kết quả correctness/authorization/idempotency;
- Điều kiện đạt/trượt và bất định;
- Bottleneck, đề xuất, hạn chế, cách tái lập.

## 27. Case study: benchmark cache “đạt” nhưng triển khai thật chậm

### 27.1. Bối cảnh

Một nhóm chạy 10 phút thử `GET /v1/courses/course_123` từ cùng một client trong datacenter:
- 95% request hit cache;
- Response 2 KiB;
- Không có bước authentication hay tenant permission;
- Không có bất kỳ thao tác cập nhật nào;
- Một ID được gọi lặp lại;
- Công cụ phát tải theo closed-loop.

Họ báo p99 = 40 ms và 2.000 RPS. Sau deploy, người dùng thật truy cập:
- Nhiều khóa học khác nhau;
- Có course/tenant permission;
- Response 20–100 KiB;
- Client mobile mạng xa;
- Cập nhật khóa học làm cache invalidation;
- GET list có pagination/filter.

p99 thật có thể cao hơn nhiều mà **không mâu thuẫn** với kết quả test ban đầu: **hai workload khác nhau**.

### 27.2. Thiết kế lại phép thử

| Sai lệch | Sửa kịch bản |
| --- | --- |
| Một key nóng | Phân phối ID/hot keys phù hợp. |
| Chỉ GET cached | Thêm list, detail, update và cache invalidation. |
| Bỏ authn/authz | Dùng test identity/role/tenant thật và kiểm quyền. |
| Payload 2 KiB | Mô phỏng kích thước response thực. |
| Một vùng mạng | Tách capacity test và client synthetic vùng đại diện. |
| Closed-loop không giữ offered rate | Bổ sung scheduled-arrival load để tìm capacity/saturation. |
| Chỉ p99 của 2xx | Thêm 4xx/5xx, timeout, goodput và dropped iterations. |
| Không có data correctness check | Xác minh kết quả đúng và không leak tenant. |

Kết luận không phải “cache vô dụng” mà là **điều kiện kiểm thử phải khớp lời hứa muốn kiểm**.

## 28. Bài thực hành: kiểm thử Certificate API giờ cao điểm

**Bối cảnh:** Nền tảng học tập nhiều tenant vừa mở kỳ cấp chứng chỉ. Dự báo:
- Tải bình thường **80 RPS**;
- Giờ cao điểm **250 RPS**;
- Burst 1 phút có thể đạt **500 RPS**;
- 70% người dùng dùng web, 20% mobile, 10% backend integration;
- Tenant lớn có hàng trăm nghìn certificates, tenant nhỏ chỉ vài trăm;
- 10% POST tạo yêu cầu cấp chứng chỉ, worker xử lý nền;
- Client timeout 5 giây cho GET, operation status có deadline riêng;
- Dữ liệu chứng chỉ có field nhạy cảm, không được cache public.

Tất cả số liệu là **giả định bài tập**, không phải lưu lượng thật.

### 28.1. Nhiệm vụ

1. Định nghĩa **latency SLI** của GET theo ID và GET collection: từ request start tới body hoàn tất, hay tới first byte? Giải thích chọn lựa.
2. Đề xuất route mix theo **người dùng web, mobile, backend**; nếu không có telemetry, ghi rõ giả định và cách cập nhật sau.
3. Chọn **cỡ mẫu, thời gian test và số lần chạy** đủ hữu ích để xem p99. Nêu vì sao không thể chọn một con số tuyệt đối chung.
4. Lập bảng test data theo tenant nhỏ/lớn/hot, phân phối filter, sort, page size và cache state.
5. Thiết kế tải steady 80 và 250 RPS, spike 500 RPS, kèm **safety gates**.
6. So sánh closed-loop journey test với open-loop capacity test; nêu mục tiêu riêng.
7. Viết plan để p95/p99 không bị mất do timeout hoặc dropped iterations.
8. Mô tả cách tính goodput, tỷ lệ lỗi, business completion/s cho `POST 202`.
9. Nếu p95 success = 300 ms nhưng 8% timeout, kết luận SLO “99% request hợp lệ hoàn tất trong 500 ms” có đạt không? Giải thích.
10. Tính Little's Law cho throughput 200 req/s và mean in-system 0,3 s trong trạng thái ổn định.
11. Đề xuất cách merge histogram từ nhiều node; giải thích vì sao không lấy trung bình p99 từng node.
12. Phân tích sự khác nhau giữa p99 cache hit và cache miss, và kịch bản kiểm thử cache stampede.
13. Lập kiểm tra tính đúng của authn/authz, đọc ngay sau ghi, ETag/If-Match và idempotency key.
14. Thiết kế cách kiểm thao tác POST bị retry không tạo trùng chứng chỉ.
15. Viết báo cáo gồm observed offered/completed/goodput, latency distribution, error/timeout và bottleneck.
16. Đề xuất một thay đổi hiệu năng, viết kế hoạch kiểm chứng lại dưới workload không đổi.

### 28.2. Một số đáp án định hướng

**Nhiệm vụ 9:** không đạt. Nếu 8% request timeout và được tính vào tập eligible, tối đa chỉ 92% request có thể thành công; không thể đạt 99% thành công trong 500 ms dù p95 của nhóm thành công rất thấp.

**Nhiệm vụ 10:**

\[
L=\lambda W=200\times0{,}3=60
\]

Trong điều kiện ổn định và cùng ranh giới, trung bình khoảng **60 request ở trong hệ thống**.

**Nhiệm vụ 11:** phải gộp raw samples, compatible histogram buckets hoặc mergeable distribution sketches, **không trung bình p99 của node**.

**Nhiệm vụ 14:** mỗi ý định mới có key riêng, retry cùng ý định dùng lại key; provider/worker cũng có cơ chế business idempotency hoặc đối soát nếu task có side effect.

## 29. Tiêu chí chấp nhận Given–When–Then

### AC-01 — p95/p99 được tính trên đúng tập quan sát

```gherkin
Given hệ thống thu thập latency và status theo route template
When báo cáo p95 hoặc p99 cho một endpoint
Then báo cáo chỉ rõ mốc đo, cửa sổ và tập request
And không trộn tùy tiện client total time với server handler duration
```

### AC-02 — Trung bình thấp không che request rất chậm

```gherkin
Given 95 request có latency 100 ms, 4 request 800 ms và 1 request 5000 ms
When báo cáo phân phối theo nearest-rank
Then mean được tính là 177 ms
And p95 là 100 ms, p99 là 800 ms, max là 5000 ms
And dashboard không kết luận không có request chậm chỉ từ mean
```

### AC-03 — Không lấy trung bình p95 các node

```gherkin
Given node A có nhiều request nhanh và node B có ít request chậm
When tính p95 toàn cluster
Then hệ thống gộp các quan sát hoặc histogram tương thích
And không dùng trung bình p95 của A và B làm p95 chung
```

### AC-04 — Mẫu nhỏ không bị dùng để hứa p99

```gherkin
Given một bài test chỉ có 20 request
When báo cáo p99
Then báo cáo ghi giới hạn cỡ mẫu và phương pháp tính
And không coi giá trị này đủ cơ sở để cam kết p99 production
```

### AC-05 — Timeout không bị loại để làm đẹp SLI

```gherkin
Given 90 request thành công nhanh và 10 request timeout
When tính SLI fast-success trên 100 eligible requests
Then 10 request timeout không được tính là fast success
And báo cáo có timeout rate riêng
```

### AC-06 — Đo đúng latency end-to-end

```gherkin
Given server xử lý trong 50 ms nhưng response body rất lớn
When client nhận first byte rồi tải body còn lại
Then client total response time bao gồm giai đoạn tải body theo định nghĩa
And TTFB không được công bố là thời gian tải toàn bộ response
```

### AC-07 — Operation mix phản ánh hệ thống tích hợp

```gherkin
Given traffic thực tế gồm GET detail, GET list, PATCH, POST async và status polling
When chạy representative load test
Then workload có tỷ lệ operation đã thống nhất và có cơ sở
And không thay thế toàn bộ tải bằng một GET cached duy nhất
```

### AC-08 — Test data thể hiện tenant lớn và nhỏ

```gherkin
Given hệ thống production có tenant nhỏ, tenant lớn và tenant hot
When tạo synthetic test dataset
Then dataset phản ánh các nhóm cardinality và phân phối filter chính
And kết quả đo được phân tích theo nhóm tenant/workload
```

### AC-09 — Authorization vẫn được thực thi dưới tải

```gherkin
Given endpoint certificate yêu cầu quyền trên tenant và đối tượng
When load test thực hiện các request GET và PATCH
Then hệ thống vẫn kiểm tra authentication và authorization
And không trả dữ liệu tenant khác để đạt RPS mục tiêu
```

### AC-10 — Cache warm và cold không bị gộp sai

```gherkin
Given API có đường cache hit và miss rất khác nhau
When đo hiệu năng trước và sau warm-up
Then kết quả xác định cache state và hit/miss ratio
And không công bố chỉ hot-cache p99 như đại diện cho mọi request
```

### AC-11 — Load generator không được ngầm giảm offered load

```gherkin
Given bài test lên lịch 300 request mỗi giây
When server tăng latency và số VU khả dụng giảm
Then hệ thống theo dõi scheduled, started, completed và dropped iterations
And không công bố đạt 300 RPS nếu generator chỉ bắt đầu được 150 RPS
```

### AC-12 — Coordinated omission được xem xét

```gherkin
Given workload mục tiêu có arrival rate độc lập với response latency
When tool closed-loop giảm nhịp gửi do server chậm
Then báo cáo nêu giới hạn mô hình và nguy cơ coordinated omission
And có phép đo bổ sung phù hợp để đánh giá offered load dự kiến
```

### AC-13 — Throughput thành công tách với HTTP attempts

```gherkin
Given API trả cả 2xx, 429, 503 và timeout
When tính completed throughput và goodput
Then báo cáo có offered request rate và successful business throughput riêng
And không coi mọi HTTP response là nghiệp vụ thành công
```

### AC-14 — SLI được đánh giá tại offered load đích

```gherkin
Given mục tiêu hiệu năng được đặt cho 250 RPS
When chỉ có bài test chạy 50 RPS đạt p95 yêu cầu
Then hệ thống không kết luận API đạt mục tiêu tại 250 RPS
And bài test cần xác minh latency và error rate ở mức tải đã cam kết
```

### AC-15 — Spike không làm hỏng hành vi bảo vệ tải

```gherkin
Given load test có burst ngắn vượt năng lực bình thường
When hệ thống bị bão hòa
Then API áp 429/503/backpressure theo hợp đồng khi cần
And không trả 200/202 giả cho công việc chưa thực hiện hoặc chưa tiếp nhận
And có số liệu recovery sau khi burst giảm
```

### AC-16 — Soak phát hiện job treo và resource leak

```gherkin
Given hệ thống chạy ở mức tải ổn định trong thời gian dài
When thực hiện endurance test
Then đo memory, connection pools, queue depth và oldest pending jobs
And không chỉ đánh giá những operation đã thành công
```

### AC-17 — SLO của 202 và completion được tách riêng

```gherkin
Given POST certificate request trả 202 trước khi worker cấp chứng chỉ
When đánh giá hiệu năng
Then admission latency được đo theo POST response
And business completion latency được đo đến terminal operation status
And không gọi 202 là chứng chỉ đã cấp xong
```

### AC-18 — Retry không tạo trùng nghiệp vụ

```gherkin
Given một POST đã tạo operation nhưng response bị mất
When client retry cùng ý định với idempotency key hợp lệ
Then server liên kết tới operation ban đầu theo contract
And load test xác minh không có business side effect trùng
```

### AC-19 — Kết luận bottleneck có bằng chứng

```gherkin
Given p99 tăng và goodput dừng tăng khi offered load tăng
When nhóm phân tích kết quả test
Then nhóm đối chiếu queue wait, CPU, DB, network, cache và downstream metrics
And không kết luận bottleneck từ một chỉ số tổng hợp duy nhất
```

### AC-20 — Performance change không phá compatibility

```gherkin
Given một tối ưu thay đổi cache headers, page size hoặc response projection
When benchmark trước và sau cùng workload
Then nhóm xác minh latency, goodput, error, correctness và quyền riêng tư
And consumer contract và khả năng tương thích vẫn được kiểm thử
```

### AC-21 — Kiểm thử có thể tái lập

```gherkin
Given một bản báo cáo hiệu năng được dùng để ra quyết định release
When reviewer đọc báo cáo
Then có environment, build, test data version, workload, load schedule và phương pháp đo
And kết quả cho phép người khác lặp lại trong điều kiện tương đương
```

### AC-22 — Không khẳng định thành công khi công cụ tải quá tải

```gherkin
Given CPU hoặc kết nối của load generator đạt giới hạn
When scheduled request rate không còn được phát đúng
Then kết quả được đánh dấu generator-limited
And không suy ra đó là capacity tối đa của API
```

## 30. Những sai lầm dễ gặp khi đo p95/p99

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Chỉ xem latency trung bình.” | Bỏ qua tail và timeout. | p50/p95/p99 cùng error rate. |
| “p99 là request chậm nhất.” | Bỏ qua outlier vượt p99. | Theo dõi max/outliers khi cần. |
| “p95 = 300 ms nghĩa mọi request dưới 300 ms.” | Hiểu sai xác suất/phân vị. | Chỉ mô tả khoảng 95% tập đo. |
| “Lấy trung bình p95 của node.” | P95 tổng không chính xác. | Merge raw observations/histograms. |
| “Dùng 20 request để chứng minh p99.” | Độ bất định rất cao. | Tăng mẫu, ghi uncertainty và workload đại diện. |
| “Chỉ đo request thành công.” | Timeout và lỗi biến mất. | Theo dõi eligible denominator và bad outcomes. |
| “Server span = trải nghiệm người dùng.” | Thiếu mạng, queue và body transfer. | Đo client/Gateway/server với mốc rõ. |
| “100 VU = 100 RPS.” | Sai arrival model. | Đo actual started rate và think time. |
| “Open-loop luôn đúng cho mọi người dùng.” | Không giống hành vi phụ thuộc phản hồi. | Chọn mô hình theo câu hỏi cần kiểm. |
| “Closed-loop luôn đo được capacity.” | Có thể che overload/coordinated omission. | Scheduled-arrival hoặc phương án phù hợp. |
| “Load generator không có bottleneck.” | Không phát đủ tải. | Đo generator CPU, dropped iterations, network. |
| “Một GET hot key đủ đại diện API.” | Cache quá tốt, bỏ qua write/list. | Mix route và phân phối key. |
| “Database nhỏ test được production lớn.” | Query plan/cardinality khác. | Data shape/scale đại diện. |
| “Không cần kiểm quyền khi test hiệu năng.” | Số đo sai và tạo lỗ hổng. | Authn/authz là một phần workload. |
| “Warm cache luôn đại diện.” | Bỏ qua cold starts, invalidation. | Đo cold/warm/miss và state transition. |
| “202 nhanh là job nhanh.” | Bỏ completion SLO. | Đo admission và terminal riêng. |
| “Có 1.000 HTTP response/s là 1.000 nghiệp vụ/s.” | 429/503 và accepted jobs bị tính sai. | Đo goodput theo contract. |
| “Chỉ test tải trung bình.” | Burst làm nghẽn hệ thống. | Baseline, peak, spike, stress, soak. |
| “CPU cao chắc chắn là bottleneck duy nhất.” | Bỏ lock, DB, queue, network. | Tracing và tài nguyên có liên quan. |
| “p99 đẹp cho phép cache rò tenant.” | Sai correctness/privacy nghiêm trọng. | Áp an toàn như ràng buộc cứng. |
| “Sau tối ưu chỉ so p95.” | Error/cost/correctness có thể xấu. | So đa mục tiêu với workload không đổi. |
| “Không cần nêu workload trong báo cáo.” | Không thể tái lập hoặc kiểm chứng. | Ghi rõ cấu hình, số mẫu, cửa sổ và sai lệch. |

## 31. Checklist trước khi công bố kết quả kiểm thử tải

- [ ] Có mục tiêu đo rõ: latency, goodput, workload capacity, cost hay async completion.
- [ ] Cấu hình `SERVICE_NAME` và endpoint trong phạm vi đúng học phần/tích hợp.
- [ ] Mốc đo client end-to-end, TTFB, gateway và server được phân biệt.
- [ ] p50/p95/p99 được báo kèm phương pháp tính, sample count và time window.
- [ ] Không trung bình percentile riêng node để suy percentile toàn cluster.
- [ ] Mẫu đủ đại diện cho percentile mục tiêu; giới hạn uncertainty được ghi rõ.
- [ ] Theo dõi max/outliers, errors, timeouts và network failures.
- [ ] SLI dùng eligible denominator có quy tắc, không bỏ timeout làm đẹp.
- [ ] Phân biệt offered, started, completed và successful business throughput.
- [ ] Ghi dropped iterations hoặc trường hợp generator không phát đủ tải.
- [ ] Workload mix gồm route/method/payload/response size đúng mục tiêu.
- [ ] Dữ liệu synthetic phản ánh scale, cardinality, filter, sort và key hot.
- [ ] Có phân phối tenant nhỏ/lớn/hot, role và quyền thật trong environment test.
- [ ] Không dùng secret/PII thật trái phép trong test hoặc log.
- [ ] Cache cold/warm/hit/miss và invalidation được kiểm theo kế hoạch.
- [ ] Đã xác định open-loop/closed-loop và giới hạn coordinated omission.
- [ ] Tải gồm normal, peak và burst; stress/soak/fault test được chọn khi cần.
- [ ] Tất cả test có approval/safety gates và không gây hại hệ thống dùng chung.
- [ ] Generator CPU/network và workload arrival được quan sát.
- [ ] Có metrics resource: CPU, memory, DB wait, cache, queue, network và downstream.
- [ ] Latency của GET/POST/async status được nhóm theo route, không chỉ gộp toàn API.
- [ ] Có business-completion SLO riêng cho 202 + background work.
- [ ] Pagination, caching, retry, authn/authz và idempotency được giữ đúng hợp đồng.
- [ ] Đã kiểm correctness, dữ liệu tenant và không tạo duplicate side effects.
- [ ] Có benchmark baseline và version/feature flags/data version để tái lập.
- [ ] Có SLI/SLO và ngưỡng pass/fail xác định **trước khi chạy**.
- [ ] Báo cáo nêu những request bị từ chối, lỗi, timeout, chưa hoàn tất và bị loại theo chính sách.
- [ ] Kết luận capacity gắn với goodput/latency/error budget, không chỉ offered RPS.
- [ ] So sánh trước–sau cùng môi trường, cùng workload; nêu thay đổi không kiểm soát.
- [ ] Tối ưu không làm mất quyền riêng tư, độ mới dữ liệu hoặc tính tương thích.
- [ ] Đã ghi bottleneck dựa trên trace/metrics, không chỉ phỏng đoán.
- [ ] Có runbook nếu p99 tăng, generator saturated, cache stampede hoặc job backlog.
- [ ] Kết quả được công bố với ngày giờ, cửa sổ, phạm vi và giới hạn áp dụng.

**Ghi nhớ:** đo hiệu năng theo **p50/p95/p99** giúp nhìn cả trải nghiệm thông thường lẫn đuôi chậm, nhưng phân vị chỉ có ý nghĩa khi **mốc đo, tập mẫu, lỗi/timeout và phương pháp tính rõ ràng**. Một **tải kiểm thử đại diện** phải phản ánh đúng route mix, dữ liệu, tenant/quyền, cache, arrival pattern, client và phụ thuộc; không thể thay bằng một GET nóng từ cache hoặc một con số RPS. Quyết định thiết kế API đáng tin cần kết hợp **latency distribution + goodput + error/timeout + resource saturation + business correctness**, sau đó tối ưu bottleneck thực, không đánh đổi quyền riêng tư, tính nhất quán, độ tin cậy hoặc khả năng tương thích.
