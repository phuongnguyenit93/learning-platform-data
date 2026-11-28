# Phân biệt độ trễ, thông lượng, băng thông và chi phí mỗi lời gọi

> **Chương:** Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một nền tảng học tập cung cấp API để xem kết quả bài thi, tạo yêu cầu cấp chứng chỉ và xuất bảng điểm. Đội sản phẩm muốn API “nhanh hơn”, trong khi nhóm vận hành thấy hệ thống “quá tải” và bộ phận tài chính nhận thấy “mỗi lần gọi API đang đắt”. Ba phát biểu này **không nhất thiết mô tả cùng một vấn đề**.

Hãy xét bốn câu hỏi:

- Người dùng phải **đợi bao lâu** để nhận phản hồi? Đó là **độ trễ — latency**.
- Hệ thống xử lý được **bao nhiêu yêu cầu trong một đơn vị thời gian**? Đó là **thông lượng — throughput**.
- Đường truyền phải vận chuyển **bao nhiêu dữ liệu và có khả năng truyền bao nhiêu dữ liệu mỗi giây**? Đó là **băng thông — bandwidth** và lưu lượng dữ liệu thực tế.
- Để phục vụ một lần gọi, hệ thống phải tiêu tốn **bao nhiêu tài nguyên hoặc tiền**, trực tiếp và gián tiếp? Đó là **chi phí mỗi lời gọi — cost per call**.

Một API có thể có độ trễ thấp nhưng thông lượng nhỏ; thông lượng lớn nhưng phản hồi của một số người dùng rất chậm; đường truyền rộng nhưng database nghẽn; hoặc chi phí mỗi lần gọi thấp nhưng tổng chi phí cao do client retry vô hạn.

Bài học thuộc `INTEGRATION_API_FUNDAMENTALS`, nơi API được xem là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu và HTTP đến lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Hiểu bốn đại lượng này giúp chọn cách thiết kế endpoint, cache, giới hạn tải và cam kết chất lượng dịch vụ mà không đánh đổi tính đúng đắn.

Sau bài này, bạn có thể:

1. Định nghĩa và **dùng đúng đơn vị** cho latency, throughput, bandwidth và cost per call.
2. Phân biệt **request rate**, **successful throughput**, **business-operation throughput** và **network data rate**.
3. Đọc p50, p95, p99 latency; biết vì sao chỉ dựa vào trung bình có thể bỏ qua trải nghiệm tệ nhất.
4. Dùng công thức liên hệ giữa lưu lượng, thời gian và số request đang xử lý trong điều kiện ổn định.
5. Ước lượng mức ảnh hưởng của payload size, nén, pagination, caching, fan-out, retry và queueing.
6. Tính một ví dụ chi phí mỗi lần gọi từ compute, database, mạng và dịch vụ ngoài, phân biệt **một attempt** với **một nghiệp vụ thành công**.
7. Thiết kế bộ chỉ số, phép đo tải và hợp đồng HTTP phù hợp cho API tích hợp, kể cả khi quá tải và khi dữ liệu được cache.
8. Chọn tối ưu hóa dựa trên **bottleneck thực sự**, quyền riêng tư, độ mới dữ liệu và nhu cầu của consumer.

## 1. Bốn đại lượng trả lời bốn câu hỏi khác nhau

| Đại lượng | Câu hỏi | Đơn vị thường gặp | Ví dụ |
| --- | --- | --- | --- |
| **Latency** | Một request mất bao lâu tới khi client quan sát được phản hồi theo mốc đo? | ms, s; p50/p95/p99 | p95 = 420 ms cho GET chi tiết. |
| **Throughput** | Hệ thống thực hiện được bao nhiêu đơn vị công việc trong một khoảng thời gian? | requests/s, operations/s, jobs/min | 800 GET/s hoàn tất thành công. |
| **Bandwidth** | Kênh mạng có thể mang dữ liệu nhanh đến mức nào? | bit/s: Mbps, Gbps | Đường truyền danh nghĩa 100 Mbps. |
| **Cost per call** | Mỗi request/operation tiêu tốn bao nhiêu chi phí theo mô hình đo? | tiền/request, CPU-ms/request, DB reads/request, bytes/request | 0,000045 USD mỗi GET thành công trong ví dụ giả định. |

**Không có thứ hạng tốt/xấu tuyệt đối** giữa bốn chỉ số. Một endpoint trả tệp 5 GB có thể có TTFB thấp nhưng mất hàng phút để tải; một endpoint tạo báo cáo có thể tiếp nhận request trong 50 ms nhưng thực thi tác vụ nền trong 10 phút; một API được cache có thể rất nhanh cho 95% request nhưng gặp độ trễ cao ở cache miss.

### 1.1. Cùng một request có thể được mô tả bằng nhiều chỉ số

Ví dụ `GET /v1/certificates/cert_123`:
- Response time từ phía client: **180 ms**.
- Server xử lý: **55 ms**.
- Response payload: **12 KiB**.
- Hệ thống đang hoàn tất **300 request/s**.
- Chi phí trực tiếp ước lượng: **0,00002 USD/request**.

Không được so sánh 180 ms với 300 requests/s như hai cách đo “tốc độ” của cùng một thứ. Một đại lượng là **thời gian của một request**, một đại lượng là **số request trên đơn vị thời gian**.

## 2. Xác định đơn vị đo trước khi so sánh

Một số nhầm lẫn về đơn vị đủ để làm sai thiết kế năng lực:

| Cách ghi | Ý nghĩa | Nhầm lẫn phổ biến |
| --- | --- | --- |
| `ms` | Millisecond, một phần nghìn giây | 1.000 ms = 1 s. |
| `req/s` hoặc `RPS` | Số HTTP requests mỗi giây | Không đồng nghĩa số nghiệp vụ thành công. |
| `QPS` | Queries per second; nghĩa cụ thể tùy hệ thống | QPS DB không luôn bằng RPS API. |
| `Mbps` | Megabit trên giây, thường tính triệu bit/s | Không phải MB/s. |
| `MB/s` | Megabyte trên giây, 1 MB = 10^6 byte theo hệ thập phân | 100 Mbps chỉ khoảng 12,5 MB/s lý tưởng. |
| `MiB` | Mebibyte, 1 MiB = 2^20 byte | Khác MB; phải ghi rõ khi tính giá. |
| `USD/request` | Chi phí trung bình một HTTP attempt | Không nhất thiết là chi phí một giao dịch nghiệp vụ thành công. |
| `USD/GB` | Giá mỗi GB truyền/lưu theo nhà cung cấp | Cần kiểm cách provider tính GB, hướng truyền và bậc giá. |

Khi dùng số trong ví dụ, bài này ghi rõ **giả định**; các mức giá và thời gian không phải báo giá hay SLO thực tế của một nhà cung cấp.

### 2.1. Byte và bit

Một byte có 8 bit. Theo đơn vị thập phân:

\[
100\ \mathrm{Mbps} \div 8 = 12{,}5\ \mathrm{MB/s}
\]

Đó là **trần truyền lý tưởng trước overhead**. Tốc độ ứng dụng thực còn bị ảnh hưởng bởi giao thức, TLS, congestion, retransmission, shared links, giới hạn gửi/nhận và tốc độ backend tạo dữ liệu.

## 3. Độ trễ: bắt đầu và kết thúc ở mốc nào?

Độ trễ của một request là thời gian từ **mốc bắt đầu** đến **mốc kết thúc** đã định nghĩa. Nếu không ghi hai mốc, các nhóm có thể báo những “latency” không thể so sánh.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant N as DNS / Network / TLS
    participant G as Gateway
    participant A as API Service
    participant D as Database
    C->>N: Resolve/connect (nếu chưa có kết nối)
    N-->>C: Kết nối sẵn sàng
    C->>G: Gửi HTTP request
    G->>A: Route + auth checks
    A->>D: Query
    D-->>A: Query result
    A-->>G: Serialize response
    G-->>C: First response byte
    Note over C: TTFB được quan sát
    G-->>C: Remaining response body
    Note over C: Total response transfer hoàn tất
```

### 3.1. Bốn mốc thường gặp

- **Connection setup latency:** DNS, TCP hoặc handshake TLS theo trạng thái kết nối; có thể gần như không xuất hiện với kết nối được tái sử dụng.
- **Time to first byte (TTFB):** từ mốc client bắt đầu request/đo đến khi byte phản hồi đầu tiên đến theo định nghĩa công cụ; có thể bao gồm network và server wait.
- **Server-side request duration:** từ lúc gateway/service nhận request đến lúc xử lý/ghi response theo mốc telemetry; không bao gồm toàn bộ thời gian mạng ở phía client.
- **End-to-end response time:** từ lúc client bắt đầu tới khi **đọc xong body**; đặc biệt khác TTFB khi response lớn hoặc streaming.

Tất cả đều có ích nhưng dùng cho những câu hỏi khác nhau. Tối ưu server 10 ms có thể gần như không cải thiện tổng thời gian khi client cần tải hàng trăm MB trên kết nối chậm.

### 3.2. Một phép phân rã gần đúng

Có thể nghĩ theo mô hình đơn giản:

\[
T_{\mathrm{end-to-end}}
\approx T_{\mathrm{setup}} + T_{\mathrm{network}} + T_{\mathrm{gateway}} + T_{\mathrm{queue}} + T_{\mathrm{service}} + T_{\mathrm{transfer}}
\]

Công thức này **chỉ là sơ đồ tư duy**, không phải phép cộng chính xác cho mọi request: các giai đoạn có thể chồng lên nhau; HTTP/2, HTTP/3, streaming, connection reuse, pipelining và truyền song song làm chúng tương tác. Đặc biệt, một vài span tracing có thể chồng lấn, nên **không được cộng bừa tổng thời gian của các span** rồi coi là response time.

### 3.3. Độ trễ thấp không có nghĩa kết quả nghiệp vụ cuối đã xong

Nếu `POST /v1/exports` trả `202 Accepted` sau 70 ms, **admission latency** là 70 ms. Nếu báo cáo hoàn thành sau 8 phút, **business completion latency** vẫn là 8 phút.

API phải công bố hai thời gian khác nhau, thay vì quảng bá “export hoàn thành trong 70 ms” chỉ vì response 202 nhanh.

## 4. Độ trễ trung bình, p50, p95 và p99

Các percentile mô tả phân phối thời gian phản hồi:
- **p50:** khoảng 50% số request được đo có latency không lớn hơn giá trị này.
- **p95:** khoảng 95% số request được đo không lớn hơn giá trị này.
- **p99:** khoảng 99% số request được đo không lớn hơn giá trị này.

Cách tính chính xác phụ thuộc thuật toán histogram/quantile và bộ mẫu. Khi so sánh các dashboard, phải biết cùng **cửa sổ thời gian, tập request, tags và thuật toán** hay không.

### 4.1. Vì sao trung bình dễ che tail latency?

Giả sử 100 request:
- 95 request mất **100 ms**;
- 5 request mất **5.000 ms**.

Trung bình:

\[
\bar{T}=\frac{95\times 100+5\times 5.000}{100}=345\ \mathrm{ms}
\]

Dù trung bình là 345 ms, **5% request phải chờ 5 giây**. Một ứng dụng có 20 API call liên tiếp có thể gây trải nghiệm rất tệ khi bất kỳ call nào rơi vào đuôi chậm.

Đừng dùng một số trung bình để kết luận “API nhanh” khi consumer có deadline 2 giây và tail thường xuyên vượt quá.

### 4.2. p99 không phải thời gian tối đa

Nếu p99 = 1.500 ms, vẫn có một số request lâu hơn rất nhiều. Một số request timeout bị loại khỏi bộ đo “thành công” có thể làm percentile trông đẹp hơn thực tế. Cần theo dõi **timeout, error rate và canceled requests** riêng.

### 4.3. Nên phân nhóm latency như thế nào?

Cân nhắc phân nhóm theo:
- Route template, ví dụ `GET /v1/certificates/{id}`, không dùng từng ID cụ thể;
- Method và loại thao tác;
- Status class (2xx, 4xx, 5xx);
- Cache hit/miss;
- Payload size bucket;
- Vùng mạng hoặc khu vực triển khai;
- Client type/plan hoặc tenant tier khi được phép và có cơ sở;
- Async admission và terminal completion riêng.

Không đưa access token, user ID, request ID hay certificate ID vào nhãn metric gây cardinality lớn và rủi ro quyền riêng tư.

## 5. Thông lượng: số lượng công việc hoàn tất mỗi đơn vị thời gian

**Throughput** mô tả tốc độ hệ thống **hoàn tất** một loại công việc theo cửa sổ đo. Ví dụ:

\[
\mathrm{Throughput}=
\frac{\text{số request hoàn tất trong khoảng đo}}
{\text{thời gian đo}}
\]

Nếu 12.000 GET hoàn tất trong 60 giây, throughput là **200 GET/s**.

Nhưng cần phân biệt bốn loại số:

| Số đo | Câu hỏi | Vì sao quan trọng? |
| --- | --- | --- |
| **Offered request rate** | Client đang gửi bao nhiêu request/s? | Tải đến có thể lớn hơn sức phục vụ. |
| **Completed request rate** | Server trả kết quả cho bao nhiêu request/s? | Có thể gồm 401, 429, 500. |
| **Successful throughput / goodput** | Có bao nhiêu request hữu ích thành công/s? | Gần với giá trị thực cho consumer. |
| **Business-operation throughput** | Có bao nhiêu giao dịch nghiệp vụ hoàn tất/s? | Một nghiệp vụ có thể cần nhiều HTTP attempt. |

### 5.1. HTTP throughput không bằng nghiệp vụ hoàn thành

Một API `POST /v1/certificate-requests` có thể nhận **400 requests/s** và trả 202, nhưng worker chỉ cấp xong **50 chứng chỉ/s**. Hai chỉ số này phản ánh **admission throughput** và **completion throughput**. Nếu admission luôn lớn hơn completion trong thời gian dài, backlog tăng và thời gian chờ kéo dài.

### 5.2. Không cộng lẫn route nhẹ và nặng

1.000 GET cached/s có thể tốn ít CPU/DB hơn 50 POST export/s. Tổng RPS là chỉ số hữu ích nhưng có thể che bottleneck. Cần workload mix, weighted resource usage hoặc metric riêng theo route.

### 5.3. Số request kết thúc bằng 429 không phải công suất nghiệp vụ

Khi 1.000 request/s tới server và 800 nhận `429 Too Many Requests`, dashboard “server phản hồi 1.000 RPS” không đồng nghĩa server xử lý thành công 1.000 tác vụ/s. Theo dõi **goodput** và rejection rate.

## 6. Thông lượng có một ngưỡng năng lực, không tăng vô hạn

Một server có thể tăng throughput khi thêm worker hoặc concurrency, nhưng tới bottleneck thì throughput chậm tăng, trong khi hàng đợi và latency tăng mạnh.

```mermaid
flowchart LR
    C[Clients: offered load] --> Q[Admission / queue]
    Q --> W[API workers]
    W --> D[(Database connections)]
    W --> E[External provider quota]
    D --> O[Successful outcomes]
    E --> O
```

Bottleneck có thể là:
- CPU hoặc bộ nhớ;
- Pool kết nối database;
- Lock/transaction contention;
- Disk I/O;
- QPS limit của provider ngoài;
- Network egress;
- Runtime garbage collection;
- Queue/worker capacity;
- Chính sách rate limit hoặc quota theo tenant.

Một benchmark thấy throughput plateau cần xác định **tài nguyên nào bão hòa**, thay vì tự động tăng timeout hoặc cache.

### 6.1. Dấu hiệu bão hòa

Các dấu hiệu thường gặp:
- Queue length/queue wait tăng;
- p95/p99 tăng nhanh hơn p50;
- CPU, DB connections hoặc I/O gần giới hạn;
- 429, 503, timeout hoặc retry tăng;
- Throughput thành công không còn tăng dù client gửi thêm;
- GC pauses/lock waits kéo dài.

Tốc độ cao khi tải nhẹ không đảm bảo hệ thống chịu được **burst** vào giờ cao điểm.

## 7. Latency và throughput liên hệ nhưng không thay thế nhau

**Latency** đo thời gian một request; **throughput** đo số request hoàn tất mỗi giây. Chúng tương tác qua concurrency và tài nguyên.

Một hệ thống có thể:
- Phục vụ **nhiều request đồng thời** nhờ I/O bất đồng bộ, tăng throughput mà latency mỗi request ít thay đổi.
- Xử lý rất nhanh từng request nhưng chỉ cho một request chạy tại một thời điểm, nên throughput thấp.
- Tăng request rate vượt năng lực, khiến latency tăng do **queue** mà không làm completed throughput tăng.
- Tăng worker quá mức, gây contention/overload và **làm cả throughput lẫn latency xấu hơn**.

### 7.1. Little's Law: một liên hệ quan trọng

Với hệ thống **ổn định** trong khoảng đo phù hợp, Little's Law nói:

\[
L = \lambda W
\]

Trong đó:
- \(L\): số đơn vị công việc trung bình **đang ở trong hệ thống**;
- \(\lambda\): thông lượng ổn định của cùng loại công việc, tính theo request/s;
- \(W\): thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ API hoàn tất trung bình **400 requests/s**, mỗi request ở trong hệ thống **0,25 giây**:

\[
L = 400 \times 0{,}25 = 100\ \text{request}
\]

Tức là trung bình có khoảng **100 request đang chờ/được xử lý** trong phạm vi hệ thống đã chọn.

**Điều kiện cực kỳ quan trọng:** đây là quan hệ trung bình trong hệ thống ổn định, với cùng ranh giới đo và cùng tập công việc, không phải công thức cam kết latency khi queue đang tăng không giới hạn. \(\lambda\) ở đây không nên thay bằng offered rate nếu offered rate đã vượt throughput được xử lý.

### 7.2. Latency tăng vì queue không có nghĩa service code chậm hơn

Một request có:
- Thời gian chạy handler: 60 ms;
- Thời gian đợi connection pool: 800 ms;
- Thời gian gửi response: 20 ms.

Tổng gần 880 ms, nhưng chỉ tối ưu dòng code handler từ 60 xuống 50 ms sẽ cải thiện không đáng kể. Cần đo **queue wait và pool saturation**.

## 8. Băng thông: năng lực kênh mạng, không phải RPS

**Bandwidth** thường chỉ khả năng truyền dữ liệu của một kênh (ví dụ 100 Mbps). **Data transfer rate** hoặc **network throughput** chỉ lượng dữ liệu thực đã truyền mỗi giây.

Nếu API trả 1 MB body mỗi request và hoàn tất 100 GET/s, riêng response body tạo tải:

\[
100\ \mathrm{req/s}\times 1\ \mathrm{MB/req}
=100\ \mathrm{MB/s}\approx800\ \mathrm{Mbps}
\]

Chưa tính HTTP headers, TLS, retransmissions, dữ liệu request, các đường nội bộ và phí overhead. Một đường 100 Mbps **không thể chở toàn bộ lưu lượng đó** trong điều kiện bình thường. Ngược lại, nếu mỗi response chỉ 1 KiB, 100 GET/s gần như không tiêu tốn nhiều băng thông.

### 8.1. Băng thông danh nghĩa không phải tốc độ ứng dụng

Tốc độ thực tế bị giới hạn bởi:
- Phần yếu nhất của đường truyền end-to-end;
- Shared bandwidth và congestion;
- RTT, loss và cơ chế congestion control;
- TCP/TLS/HTTP overhead;
- Giới hạn send/receive buffers;
- Tốc độ server tạo dữ liệu;
- Vị trí địa lý, gateway/CDN và số kết nối song song.

Không lấy tốc độ mạng của datacenter làm cam kết tải xuống của thiết bị di động.

### 8.2. Trần thời gian truyền lý tưởng

Với dữ liệu \(B\) byte và băng thông hữu dụng \(R\) bit/s, thời gian truyền lý tưởng tối thiểu gần đúng:

\[
T_{\mathrm{transfer}} \gtrsim \frac{8B}{R}
\]

Nếu response body là **1 MB thập phân** và kênh khả dụng là **100 Mbps**:

\[
T_{\mathrm{transfer}}\gtrsim
\frac{8\times 1.000.000}{100.000.000}
=0{,}08\ \mathrm{s}=80\ \mathrm{ms}
\]

**80 ms chỉ là phần truyền lý tưởng**, chưa tính RTT, server processing, TLS/headers và chia sẻ kênh. Nếu kết nối hữu dụng chỉ 10 Mbps, cùng payload cần tối thiểu **800 ms** để chuyển.

### 8.3. Bandwidth cao không chữa database chậm

Một query mất 2 giây trước khi có dữ liệu sẽ vẫn mất phần lớn thời gian đó dù nâng đường truyền từ 100 Mbps lên 1 Gbps, nhất là response nhỏ. Đo TTFB và payload transfer sẽ giúp phân biệt bottleneck.

## 9. Payload size là cầu nối giữa latency, bandwidth và chi phí

Kích thước request/response ảnh hưởng tới:
- Thời gian truyền;
- Dung lượng mạng/egress tính phí;
- CPU serialize/deserialize;
- Memory cấp phát và garbage collection;
- Cache capacity và hit ratio;
- Băng thông của client di động;
- Khả năng chống abuse (large payload amplification).

### 9.1. Không trả dữ liệu thừa

Ví dụ client chỉ cần tên và trạng thái vận đơn nhưng API gửi cả audit trail:

```json
{
  "shipmentId": "shp_8245",
  "status": "IN_TRANSIT",
  "carrier": "CARRIER_A",
  "internalAuditEvents": [
    {"event": "CREATED", "internalMetadata": "unnecessary-for-client"}
  ]
}
```

Nếu audit events lớn và có thông tin nhạy cảm, response vừa tốn bandwidth vừa tăng rủi ro quyền riêng tư. Thiết kế **projection/field selection** có ràng buộc phân quyền, hoặc endpoint chuyên biệt cho chi tiết sâu, có thể giúp giảm chi phí.

### 9.2. Nén có lợi nhưng không miễn phí

`Content-Encoding: gzip` hoặc các định dạng nén được đàm phán theo HTTP có thể giảm body bytes cho JSON/text, nhưng:
- Nén/giải nén tốn CPU;
- Tệp đã nén như JPEG/MP4 có thể không giảm đáng kể;
- Nén nội dung bí mật và dữ liệu do kẻ tấn công điều khiển trong cùng ngữ cảnh có thể cần đánh giá side-channel;
- Không dùng mức nén cao nhất cho mọi response mà không benchmark;
- Client phải xử lý content coding được server trả đúng.

Kết quả cần đo cả **CPU-ms**, **bytes transferred**, **p95 latency** và **cost** chứ không chỉ tỷ lệ nén.

### 9.3. Pagination giảm kích thước một response, không tự giảm tổng công việc

Trả 100 bản ghi mỗi trang thay vì 10.000 bản ghi trong một response giúp giảm peak memory và TTFB/tổng truyền của **một lần gọi**, nhưng nếu consumer cần tải đủ 10.000 bản ghi, họ có thể cần 100 request. Chi phí tổng có thể tăng do thêm round trip/DB query.

Cần lựa chọn page size theo workload, query cost, giới hạn bảo mật, retry behavior và trải nghiệm. Không đặt `limit=unbounded` để tiết kiệm 100 request mà gây out-of-memory.

## 10. Chi phí mỗi lời gọi: tính cái gì và cho ai?

**Cost per call** là chi phí được phân bổ cho một lần tương tác theo mô hình đo. Nó không nhất thiết là **giá bán API** và không nhất thiết tương đương **chi phí biên** của hệ thống khi thêm một request.

Một mô hình tổng quát:

\[
C_{\mathrm{call}}
=
C_{\mathrm{compute}}
+
C_{\mathrm{database}}
+
C_{\mathrm{network}}
+
C_{\mathrm{storage}}
+
C_{\mathrm{external}}
+
C_{\mathrm{other}}
\]

Các thành phần có thể là:
- CPU time, memory-reserved time, serverless invocation, runtime;
- DB read/write, query compute, connection/IOPS, transaction/lock;
- Egress bytes, cross-region data transfer, CDN/bandwidth;
- Object storage, log/traces, retention;
- Phí gọi nhà cung cấp ký số, SMS, thanh toán, nhận diện;
- Queue, cache, monitoring và chi phí vận hành/hạ tầng chia sẻ.

**Không phải mọi provider tính phí theo từng request.** Một VM trả tiền theo giờ có chi phí capacity dù số request thấp; database managed có phí cố định/bậc giá. Khi báo `USD/request` phải nói rõ **phân bổ chi phí cố định như thế nào**.

### 10.1. Ba cách nhìn chi phí cần tách

| Chỉ số | Cách hiểu | Khi dùng |
| --- | --- | --- |
| **Average cost per request** | Tổng chi phí quy cho một nhóm request / số request cùng nhóm. | Ước tính budget hoặc giá thành theo workload. |
| **Marginal cost** | Chi phí tăng thêm khi thêm một request trong điều kiện hiện tại. | Quyết định tối ưu cục bộ, nhưng có thể nhảy bậc khi cần thêm capacity. |
| **Cost per successful business operation** | Tổng chi phí của mọi attempt và công việc để hoàn thành một nghiệp vụ / số nghiệp vụ thành công. | Đánh giá hiệu quả kinh tế thực, nhất là khi retry/async. |

Khi người dùng hỏi “gọi API bao nhiêu tiền?”, còn phải phân biệt **chi phí nội bộ của provider** và **đơn giá được nhà cung cấp bán cho consumer**; hai số này không nhất thiết bằng nhau.

## 11. Ví dụ tính chi phí một API GET

Giả sử một endpoint trả dữ liệu nhỏ có chi phí **giả định**:

| Khoản mục | Giả định | Chi phí cho một GET |
| --- | --- | ---: |
| Compute | 0,2 compute-second × 0,00002 USD/compute-second | 0,000004 USD |
| Database | 2 read units × 0,0000005 USD/read unit | 0,000001 USD |
| Egress | 0,5 MB × 0,08 USD/GB, dùng 1 GB = 1.000 MB | 0,000040 USD |
| **Tổng biến phí mô hình** | Chưa tính chi phí cố định, log, storage và thuế | **0,000045 USD** |

Với **1.000.000 GET** có cùng đặc tính:

\[
1.000.000 \times 0{,}000045 = 45\ \mathrm{USD}
\]

Đây là **bài toán số học minh họa**, không phải báo giá cho bất kỳ cloud provider hay dịch vụ cụ thể nào. Đơn giá compute-second/read unit là biến giả định; hệ thống thực cần thay bằng dữ liệu billing đo được.

### 11.1. Nếu giảm body từ 0,5 MB xuống 0,1 MB

Chi phí egress mới:

\[
0{,}1/1.000\times 0{,}08=0{,}000008\ \mathrm{USD/call}
\]

Nếu compute và DB giữ nguyên, tổng biến phí mới:

\[
0{,}000004+0{,}000001+0{,}000008
=0{,}000013\ \mathrm{USD/call}
\]

Tức khoảng **13 USD/1.000.000 GET**, giảm 32 USD trong mô hình đơn giản này.

Nhưng cần kiểm:
- Việc cắt field có gây thêm **request đọc chi tiết** không?
- CPU/DB dùng để lọc/projection có tăng không?
- Client có cần tải cả 0,5 MB bằng năm lần gọi khác không?
- Pricing/volume discount/cross-region có khác giả định không?

**Giảm bytes mỗi call không luôn giảm tổng chi phí của cả workflow** nếu thay đổi khiến consumer gọi nhiều API hơn.

### 11.2. Phân bổ fixed cost

Nếu API luôn cần một cụm máy chủ trị giá 1.000 USD/tháng ngay cả khi ít truy cập, việc lấy **1.000 USD chia 1.000 request** cho ra 1 USD/request là **average allocated cost**, không có nghĩa request thứ 1.001 khiến chi phí tăng thêm đúng 1 USD. Khi traffic vượt ngưỡng capacity và buộc thêm node, marginal cost có thể nhảy bậc.

## 12. Một HTTP call có thể kéo theo nhiều cuộc gọi khác

Ví dụ một endpoint `GET /v1/dashboard` cần:
1. Gọi User Service;
2. Gọi Course Service;
3. Gọi Certificate Service;
4. Gọi Payment Service;
5. Tổng hợp dữ liệu.

Một request ngoài có thể tạo **5 internal requests** và nhiều query DB. Nếu mỗi service lại fan-out, tổng resource consumption có thể lớn hơn số RPS từ gateway rất nhiều.

```mermaid
flowchart TD
    C[1 client request: dashboard] --> A[API Aggregator]
    A --> U[User API]
    A --> K[Course API]
    A --> X[Certificate API]
    A --> P[Payment API]
    U --> DB1[(DB reads)]
    K --> DB2[(DB reads)]
    X --> DB3[(DB reads)]
    P --> DB4[(DB reads)]
```

### 12.1. Latency của fan-out

Nếu bốn request backend chạy **tuần tự**, tổng thời gian có thể gần tổng bốn latency cộng overhead. Nếu chạy **song song**, latency hoàn tất thường bị chi phối bởi nhánh chậm nhất cộng phối hợp/serialization; nhưng chi phí tài nguyên và quota **không biến mất**.

### 12.2. Cache fan-out ở đâu?

Caching dashboard aggregate có thể giảm nhiều downstream calls, nhưng phải giải quyết:
- Cache key theo user/tenant/role và query params;
- Độ mới theo từng nguồn;
- Invalidation khi quyền bị thu hồi;
- Vấn đề dữ liệu cá nhân;
- Cache stampede khi nhiều request miss cùng key.

Không cache aggregate dùng dữ liệu tenant A rồi trả cho tenant B vì cache key chỉ gồm path `/v1/dashboard`.

## 13. Đánh đổi: tối ưu một đại lượng có thể làm xấu đại lượng khác

| Thay đổi | Lợi ích tiềm năng | Chi phí/rủi ro cần đo |
| --- | --- | --- |
| Tăng worker/concurrency | Tăng throughput khi còn tài nguyên rảnh. | DB contention, queue, memory, p99 latency. |
| Bật response compression | Giảm bytes, network transfer, egress cost. | CPU nén, latency ở tải cao, side-channel nếu có dữ liệu nhạy cảm. |
| Thêm cache | Giảm latency và DB cost cho cache hit. | Staleness, invalidation, memory cost, cache stampede và cô lập tenant. |
| Tăng page size | Ít HTTP round trip hơn để tải đủ tập. | Payload/memory/network tail lớn, query đắt. |
| Giảm page size | Response từng trang nhỏ hơn, tránh timeouts. | Tăng số call và tổng chi phí/round trip. |
| Retry nhanh nhiều lần | Có thể che một số lỗi tạm. | Retry storm, cost tăng, throughput hữu ích giảm. |
| Batch request | Giảm overhead mỗi item. | Partial failure, latency của batch, giới hạn kích thước và idempotency. |
| Dùng async job | Admission latency thấp và giảm giữ kết nối. | Queue wait, completion latency, operation/status storage, polling cost. |
| Chuyển traffic sang CDN | Giảm origin load và latency ở cache hit. | Egress/CDN charge, cache key, quyền và invalidation. |
| Thêm một DB index | Cải thiện query latency. | Storage và write amplification, maintenance cost. |

**Không có tối ưu hóa miễn phí.** Trước khi triển khai, hãy nêu đại lượng mục tiêu, giới hạn correctness/bảo mật và chi phí mới có thể phát sinh.

## 14. Queueing: vì sao p99 tăng mạnh khi gần bão hòa?

Khi request đến gần hoặc vượt năng lực phục vụ, thời gian **xếp hàng** thường tăng mạnh. Trực giác:
- Hệ thống có một lượng worker/connection hữu hạn.
- Khi worker đều bận, request mới phải đợi.
- Các request dài bất thường giữ tài nguyên lâu hơn.
- Retry từ client làm tải đến tăng thêm.
- Queue càng dài, latency end-to-end càng lớn.

Không nên dựa vào một công thức M/M/1 đơn giản để dự đoán mọi hệ thống; phân phối request, nhiều server, priority, batching, timeout, backpressure và retry đều ảnh hưởng. Tuy vậy, sự khác biệt giữa **service time** và **queue wait** là nền tảng.

### 14.1. Một ví dụ hai hệ thống

Giả sử A và B đều tốn 80 ms CPU/query cho một request không có queue.

- A nhận 50 req/s, capacity thực 300 req/s: queue thường nhỏ.
- B nhận 290 req/s với cùng capacity: rất gần saturation, một burst có thể kéo dài hàng đợi.
- Cả hai có **service time** tương tự, nhưng p95/p99 end-to-end của B có thể cao hơn nhiều.

Tăng client timeout có thể khiến người dùng đợi lâu hơn và chiếm slot lâu hơn, nhưng không tự tăng service capacity.

### 14.2. Đo queue wait tách khỏi business processing

Có thể đặt spans/metrics:

```text
gateway_wait
request_admission
thread_pool_wait
db_connection_wait
db_query
remote_call
serialization
response_write
```

Lưu ý span có thể chồng lấn; dùng tracing để xác định **critical path** thay vì cộng mọi duration. Nếu 70% request time nằm trong `db_connection_wait`, ưu tiên điều tra pool/DB workload thay vì tối ưu JSON serializer.

## 15. Caching ảnh hưởng đồng thời latency, throughput, bandwidth và cost

Một cache hit có thể:
- Trả response nhanh hơn vì tránh DB/compute;
- Cho origin phục vụ nhiều GET/s hơn;
- Giảm database query/cost;
- Nhưng không nhất thiết giảm **bandwidth từ cache tới client** nếu payload giữ nguyên;
- Có thể tăng tổng số request nếu client poll thường xuyên vì nhận response nhanh.

### 15.1. Cache hit ratio

Một metric cơ bản:

\[
\text{Hit ratio}=
\frac{\text{cache hits}}
{\text{cache lookups}}
\]

Nếu 8.000/10.000 lookup là hit, hit ratio = **80%**. Nhưng hit ratio theo **request** có thể che dữ liệu:
- 80% hit là object rất nhỏ;
- 20% miss là truy vấn rất đắt;
- Key hot giúp hit cao nhưng vài query phức tạp vẫn chiếm DB cost.

Bên cạnh hit ratio nên đo **origin offload, saved DB queries, cache bytes, miss latency và staleness incidents**.

### 15.2. Chi phí kỳ vọng theo hit/miss

Một mô hình đơn giản:

\[
E[C]=hC_{\mathrm{hit}}+(1-h)C_{\mathrm{miss}}+C_{\mathrm{overhead}}
\]

Trong đó \(h\) là hit ratio. Nếu \(h=0{,}8\), hit cost = 1 đơn vị, miss cost = 10 đơn vị và overhead = 0,2 đơn vị/call:

\[
E[C]=0{,}8\times1+0{,}2\times10+0{,}2=3
\]

so với 10 đơn vị khi luôn đọc nguồn theo mô hình đơn giản. Nhưng công thức phụ thuộc **phạm vi tính cost và workload**; invalidation, cache storage, network và write amplification có thể làm chi phí thật khác.

### 15.3. Cache hit nhanh nhưng sai dữ liệu là thất bại

Không được tăng hit ratio bằng cách bỏ:
- Tenant/authorization scope;
- Kiểm tra trạng thái token/phiên có hiệu lực;
- Độ mới cần thiết cho read-your-writes;
- Version/ETag, invalidation, TTL;
- Phân biệt `Vary`, locale và representation;
- Cache-control cho dữ liệu riêng tư.

**Correctness và cô lập dữ liệu là ràng buộc cứng**, không phải mục tiêu phụ có thể hy sinh để đạt p99 tốt hơn.

## 16. HTTP caching: những cơ chế cần hiểu ở mức hợp đồng

Ví dụ một GET dữ liệu công khai chấp nhận cache:

```http
GET /v1/public/courses/course_123 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response giả định:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "course_123-v8"

{
  "courseId": "course_123",
  "title": "API Fundamentals"
}
```

Nếu resource chưa thay đổi, client/cache có thể revalidate bằng:

```http
GET /v1/public/courses/course_123 HTTP/1.1
If-None-Match: "course_123-v8"
Accept: application/json
```

```http
HTTP/1.1 304 Not Modified
ETag: "course_123-v8"
Cache-Control: public, max-age=60
```

### 16.1. Cache hit và revalidation khác nhau

- **Fresh cache hit:** có thể trả từ cache mà không gọi origin.
- **Revalidation:** gửi conditional GET và nhận `304` nếu không thay đổi; tiết kiệm response body nhưng **vẫn có một HTTP exchange**.
- **Cache miss:** cần truy nguồn dữ liệu và có thể trả response body đầy đủ.
- **Stale response:** cache có representation quá tuổi freshness; việc sử dụng có hợp lệ hay không phụ thuộc directive và hợp đồng.

Một `304` không đồng nghĩa latency bằng 0 hay origin throughput bằng 0; server vẫn có thể xử lý request và metadata.

### 16.2. Dữ liệu cá nhân cần chính sách khác

Ví dụ GET chứng chỉ cá nhân:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "certificateId": "cert_8245",
  "status": "ISSUED"
}
```

`private` hạn chế lưu bởi shared cache, `no-store` yêu cầu cache không lưu representation theo ngữ nghĩa HTTP. Chọn directive dựa vào dữ liệu, mức nhạy cảm và trải nghiệm, không sao chép máy móc mọi endpoint. **Không dùng ETag như bằng chứng caller có quyền xem resource.**

### 16.3. Cache stampede

Khi một key nóng hết hạn, hàng nghìn request cùng cache miss và đánh vào DB, làm latency và chi phí tăng đột ngột. Các kỹ thuật như **request coalescing/single-flight**, soft TTL và refresh nền có thể giảm stampede, nhưng phải bảo vệ độ mới, quyền riêng tư và đảm bảo không dùng stale dữ liệu quyền nhạy cảm ngoài policy.

## 17. Giảm dữ liệu với filtering, projection, pagination và streaming

Một API collection:

```http
GET /v1/certificates?status=ISSUED&limit=50&fields=certificateId,status,issuedAt HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

Có thể hỗ trợ:
- **Filter:** bỏ bản ghi không cần;
- **Projection:** chỉ trả field consumer được phép dùng;
- **Pagination:** chia tập lớn thành nhiều response có giới hạn;
- **Compression:** giảm bytes trên mạng;
- **Streaming:** gửi dữ liệu dần nếu kết quả có thể xử lý theo dòng;
- **Async export:** tạo artifact ngoài request nếu cần snapshot hoặc xử lý lâu.

### 17.1. Tối ưu query phải diễn ra đủ sớm

Không nên lấy 100.000 bản ghi toàn tenant vào RAM rồi mới lọc ra 50 bản ghi để trả. Khi có thể, đẩy predicate/filter/projection xuống nguồn dữ liệu, với **tenant scope và authorization** đã xác minh.

```sql
-- SQL giả định: tenantId được xác minh ở backend.
SELECT certificate_id, status, issued_at
FROM certificates
WHERE tenant_id = :authorized_tenant
  AND status = 'ISSUED'
ORDER BY issued_at DESC, certificate_id DESC
LIMIT :page_limit_plus_one;
```

Không coi câu SQL này tự giải quyết mọi quyền object-level: với role/quan hệ phức tạp phải có kiểm soát tương ứng. Nếu truy vấn full-scan hoặc offset sâu, throughput và DB cost có thể vẫn kém.

### 17.2. Page size và cost per useful item

Ví dụ:
- 100 request, mỗi request trả 10 item;
- 10 request, mỗi request trả 100 item.

Cả hai trả tổng 1.000 item nếu dữ liệu ổn định, nhưng có chi phí fixed HTTP/auth/database round trip khác nhau. Ngược lại, trang 100 item tăng response size và bộ nhớ. Một metric hữu ích là **cost per useful item delivered**, không chỉ cost per HTTP call.

## 18. Batching và fan-out: throughput có thể tăng nhưng latency tăng

Khi consumer cần tra nhiều đối tượng, có thể gọi:
- 100 lần `GET /items/{id}`;
- Một `POST /items:batchGet` với 100 ID, nếu contract hỗ trợ.

Batch có thể giảm TLS/HTTP overhead, gateway auth và round trip, nhưng:
- Backend vẫn cần đọc 100 đối tượng;
- Có thể tăng latency của **một batch** khi chờ item chậm nhất;
- Cần giới hạn batch size và payload;
- Phải định nghĩa partial success và quyền **từng item**;
- Nếu batch chứa nhiều tenant, phải bảo đảm không leak dữ liệu;
- Retry toàn batch sau lỗi từng phần có thể lặp công việc.

**Tối ưu đúng mục tiêu:** cost per item, total completion latency và error semantics. Đừng chỉ so một batch request với một GET rồi kết luận batch “rẻ hơn”.

### 18.1. Parallelism có giới hạn

Consumer có thể tăng concurrency để giảm wall-clock khi tải nhiều item, nhưng nếu gửi 1.000 request song song mà server chỉ phục vụ tốt 100 request đồng thời, kết quả có thể là queue, 429 và retry storm. SDK nên giới hạn concurrency phù hợp và tôn trọng backpressure.

## 19. Retry làm tăng tải, chi phí và có thể làm quá tải thêm

Một request thất bại vì timeout có thể bị retry ở:
- Client SDK;
- API gateway;
- Service;
- HTTP client gọi downstream;
- Queue worker.

Nếu mỗi tầng retry 3 lần cho cùng một lỗi, số attempt downstream có thể tăng rất lớn. Ví dụ với ba tầng retry tối đa 3 attempt/tầng, một nhánh có thể gây tới **27 attempt ở tầng sâu nhất** trong tình huống xấu nếu các lần thử lồng nhau và không có budget chung.

### 19.1. Cost per attempt khác cost per successful outcome

Giả sử một nghiệp vụ thành công cần trung bình **1,4 HTTP attempt** vì retry. Nếu mỗi attempt tốn 0,00005 USD và chưa tính các cost khác:

\[
C_{\mathrm{attempts\ per\ success}}
=1{,}4\times0{,}00005
=0{,}00007\ \mathrm{USD}
\]

Cost per business success cao hơn cost của một attempt. Nếu retry còn lặp thao tác ghi, chi phí và hậu quả có thể nghiêm trọng hơn số USD.

### 19.2. Retry an toàn cần những điều kiện nào?

- Chỉ retry lỗi tạm thời theo contract;
- Phân biệt `401`, `403`, validation errors với `429`/`503` và mất kết nối;
- Có **retry budget**, exponential backoff và jitter;
- Tôn trọng `Retry-After` khi hợp lệ;
- Với thao tác ghi, dùng idempotency key hoặc cách đối soát kết quả;
- Hủy/thời hạn tổng phải được truyền qua các tầng;
- Không retry hàng loạt khi dependency đang quá tải.

**Không tăng throughput hữu ích bằng cách gửi nhiều lệnh giống nhau khi kết quả chưa rõ.** Có thể chỉ tăng offered load và hóa đơn.

## 20. Rate limiting và overload protection

Khi API chạm capacity, **bảo vệ hệ thống** đôi khi tốt hơn cố xử lý mọi request.

Các khái niệm:
- **Rate limit:** số request/operation được phép theo cửa sổ/quy tắc token bucket hoặc cơ chế khác.
- **Concurrency limit:** số request đang chạy đồng thời; khác req/s.
- **Quota:** tổng số request/tác vụ trong một thời hạn, có thể gắn plan/tenant.
- **Load shedding:** từ chối một phần tải để giữ phần còn lại ổn định.
- **Backpressure:** tín hiệu/giới hạn khiến upstream giảm tốc độ gửi hoặc khối lượng công việc.

### 20.1. Khi nào 429, khi nào 503?

Ví dụ:
- `429 Too Many Requests`: caller/tenant vượt hạn mức đã công bố.
- `503 Service Unavailable`: dịch vụ tạm không có khả năng phục vụ, ví dụ bị quá tải tổng thể hoặc mất dependency.

Lựa chọn tùy ngữ nghĩa thực tế và hợp đồng; không phải mọi trường hợp cao tải đều là lỗi của client. Có thể dùng `Retry-After` khi có chỉ dẫn chờ hợp lý. Không gửi `202 Accepted` nếu backend không thể nhận công việc bền vững.

### 20.2. Giới hạn throughput không được phá công bằng tenant

Một tenant có batch lớn không nên chiếm hết DB connection khiến tenant khác không đọc được dữ liệu cơ bản. Cân nhắc rate/concurrency limit theo nhóm workload, ưu tiên hợp lý và giới hạn tác vụ nặng. Không dựa vào client tự điều tiết hoàn toàn.

### 20.3. Xây queue không làm biến mất chi phí

Queue chuyển thời điểm xử lý và làm response admission nhanh, nhưng **worker vẫn phải làm công việc**. Nếu admission throughput vượt completion throughput liên tục, backlog và end-to-end latency sẽ tăng. Cần đo queue wait và time-to-terminal-status riêng.

## 21. Cách đo hiệu năng mà không tự đánh lừa mình

Một kết quả benchmark có ý nghĩa phải mô tả **workload, môi trường và cách đo**.

### 21.1. Xác định trước biến kiểm soát

Ghi rõ:
- Route, method, payload và phân phối kích thước;
- Số tenant/client/user và tính ngẫu nhiên của ID;
- Có login/auth/token validation hay mock không;
- Cache state: cold, warm, hit ratio;
- DB size và index state;
- Số worker, container/VM size và resource limits;
- Connection reuse, TLS và vị trí client tạo tải;
- Target offered rate, concurrency, ramp-up, duration;
- Thời gian warm-up và giai đoạn ổn định;
- Timeout, error-rate, retries và cách phân loại status;
- Chi phí hoặc resource consumption trong cùng kỳ.

Nếu đổi 5 biến một lúc, khó biết tối ưu nào thật sự cải thiện kết quả.

### 21.2. Closed-loop và open-loop load generation

- **Closed-loop:** một client gửi request kế tiếp sau khi nhận response của request trước hoặc sau một delay. Khi server chậm, tốc độ gửi tự giảm, có thể làm bớt áp lực và che saturation.
- **Open-loop:** công cụ tạo request theo một lịch/arrival rate độc lập hơn với thời gian hoàn tất. Dễ thể hiện tác động của offered load, nhưng phải xử lý công việc tồn đọng và không làm công cụ tạo tải quá sức.

Không có một kiểu đúng cho mọi kịch bản; cần chọn theo hành vi traffic thật. Nếu test bị **coordinated omission** (bỏ qua khoảng chờ vì công cụ ngừng tạo request lúc hệ thống chậm), histogram có thể đánh giá thấp tail latency.

### 21.3. Tách client-side và server-side telemetry

Một phép đo client thấy 400 ms, server report 100 ms. Chênh lệch có thể đến từ network, connection setup, queue tại gateway, response transfer hoặc cách đặt mốc. Không chỉ nhìn một dashboard server-side rồi phủ nhận trải nghiệm client.

### 21.4. Dừng benchmark khi lỗi đã làm kết quả không còn ý nghĩa

Nếu 70% request nhận 429/503, việc quảng cáo “hệ thống đáp ứng 2.000 RPS” là vô nghĩa nếu mục tiêu là 2.000 thao tác thành công mỗi giây. Luôn ghép throughput với **success rate**, **latency percentile**, **resource saturation** và **error breakdown**.

## 22. Ví dụ phân tích một buổi kiểm thử tải

Giả sử kiểm thử 60 giây, hệ thống nhận:

- **18.000 request** được gửi vào;
- **15.000 response 2xx**;
- **2.000 response 429**;
- **1.000 response 5xx**;
- Client nhận đủ các response này trong cửa sổ quan sát đã chốt;
- p50 latency của nhóm 2xx = **120 ms**;
- p95 latency của nhóm 2xx = **600 ms**;
- p99 latency của nhóm 2xx = **1.800 ms**;
- Response body trung bình nhóm 2xx = **50 KB**.

Các phép tính:

\[
\text{Offered rate}=18.000/60=300\ \mathrm{req/s}
\]

\[
\text{Successful throughput}=15.000/60=250\ \mathrm{success/s}
\]

\[
\text{Success rate}=15.000/18.000\approx83{,}33\%
\]

\[
\text{Average response-body data rate}
=250\times50\ \mathrm{KB/s}
=12{,}5\ \mathrm{MB/s}
\approx100\ \mathrm{Mbps}
\]

Đây là **response body 2xx** theo số liệu giả định, chưa tính error bodies, HTTP/TLS overhead, requests upstream hoặc traffic nội bộ. Nếu NIC là 100 Mbps, hệ thống đã tiệm cận trần lý tưởng chỉ riêng phần body 2xx, nhưng cần đo thực tế để biết bottleneck nằm ở network, DB, CPU hay rate limiting.

### 22.1. Kết luận nào là hợp lý?

- Hệ thống đang **không** đạt 300 successful requests/s, vì chỉ có 250 success/s.
- Một phần request bị từ chối do rate limiting, một phần gặp lỗi server; cần điều tra riêng.
- Tail latency 1.800 ms có thể vượt deadline của một số consumer dù p50 chỉ 120 ms.
- Chỉ số network gợi ý nên xem payload/compression/egress, nhưng **chưa chứng minh network là bottleneck**.
- Nếu 2xx gồm nhiều endpoint khác nhau, cần chia nhóm để tránh aggregate che route nặng.

### 22.2. Đừng suy số request in-flight chỉ từ p95

Little's Law dùng **latency trung bình cùng phạm vi**, không dùng trực tiếp p95. Không nhân 300 RPS với p95 600 ms rồi kết luận luôn có 180 request in-flight. Cần số đo trung bình và điều kiện ổn định, hoặc đo concurrency trực tiếp.

## 23. Đặt SLI và SLO theo từng mục tiêu

**SLI** (*Service Level Indicator*) là chỉ số đo chất lượng. **SLO** (*Service Level Objective*) là mục tiêu định lượng dựa trên SLI.

Ví dụ một hợp đồng nội bộ **giả định** cho `GET /v1/certificates/{id}`:
- Trong cửa sổ 28 ngày, **99% request hợp lệ** hoàn tất thành công trong **500 ms end-to-end** theo phạm vi đo xác định.
- **Availability** của operation theo nhóm status đã quy định đạt mục tiêu riêng.
- Không trả dữ liệu ngoài tenant và không bỏ authorization vì tối ưu cache.
- Với export job, admission `202` trong **500 ms** có SLO riêng, terminal completion trong **15 phút** có SLO khác.

### 23.1. SLO không phải cam kết “mọi request”

Mục tiêu p99 hoặc 99% trong threshold không có nghĩa 100% request đáp ứng. Khi trình bày với consumer cần làm rõ:
- Time window;
- Request eligibility/exclusions;
- Phân loại user/client errors;
- Vị trí/mốc đo;
- Sự cố upstream tính như thế nào;
- Cách báo cáo/điều tra vi phạm.

### 23.2. Performance budget là công cụ thiết kế

Có thể chia ngân sách latency mục tiêu 500 ms thành các phần giả định:

| Thành phần | Ngân sách mục tiêu |
| --- | ---: |
| Client/gateway/network | 120 ms |
| Authentication/authorization | 40 ms |
| Application/business code | 80 ms |
| Database/cache/dependency | 180 ms |
| Serialize/transfer/safety margin | 80 ms |
| **Tổng** | **500 ms** |

Đây là **ngân sách hoạch định**, không có nghĩa các giai đoạn luôn tuần tự hoặc một phép cộng bảo đảm p99. Mục đích là buộc các nhóm thống nhất đường đi và chủ động đo bottleneck.

## 24. API contract nên công bố thông tin gì về hiệu năng?

Một hợp đồng tích hợp rõ ràng thường cần:
- Kích thước request và response tối đa;
- `limit` mặc định, tối đa và cursor/pagination behavior;
- Timeout/retry guidance và idempotency cho thao tác ghi;
- Giới hạn rate, concurrency/quota nếu có;
- Response 429/503 và `Retry-After` khi phù hợp;
- Cacheability, `Cache-Control`, `ETag` và độ mới dữ liệu;
- Request/operation ID để hỗ trợ điều tra;
- Mô hình async 202 nếu công việc không thể hoàn tất ổn định trong request;
- Ý nghĩa “success” của thao tác và consistency sau khi ghi;
- SLO/độ trễ kỳ vọng **có cơ sở** khi được công bố;
- Những trường dữ liệu có thể chọn/projection và cơ chế compression được hỗ trợ.

### 24.1. Không biến chỉ số quan sát thành lời hứa không kiểm soát

“GET thường mất 100 ms” là thông tin quan sát; “GET luôn trả trong 100 ms” là cam kết mạnh hơn rất nhiều. Nếu hạ tầng có dependency, network, contention và burst traffic, cần mô tả percentile/cửa sổ/điều kiện thay vì một con số tuyệt đối thiếu cơ sở.

### 24.2. OpenAPI có thể mô tả giới hạn và lỗi

Ví dụ OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Certificate API
  version: 1.0.0
paths:
  /v1/certificates:
    get:
      summary: Liệt kê chứng chỉ được phép đọc
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Danh sách chứng chỉ theo trang
          headers:
            ETag:
              schema:
                type: string
        "401":
          description: Không có credential hợp lệ
        "403":
          description: Không đủ quyền
        "429":
          description: Vượt giới hạn lưu lượng
          headers:
            Retry-After:
              schema:
                type: string
        "503":
          description: Tạm thời không phục vụ được
```

Đây là đặc tả **rút gọn để minh họa**; chưa chứa schema đầy đủ, authorization scheme và phần tài liệu SLO bên ngoài. OpenAPI không tự bảo đảm p95 hoặc chi phí mỗi call; phải đo và thực thi giới hạn ở implementation.

### 24.3. Response lỗi rate limit

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store
X-Request-Id: req_rate_8245

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_rate_8245"
}
```

`code` và `requestId` là extension của hợp đồng ứng dụng. Client nên áp retry budget/backoff; không mặc định `Retry-After: 5` có nghĩa sau 5 giây chắc chắn được chấp nhận nếu tải/quota tiếp tục cao.

## 25. Bảo mật và quyền riêng tư khi tối ưu hiệu năng

Các tối ưu có thể vô tình tạo lỗ hổng nghiêm trọng:
- Cache response của user A được trả cho user B.
- Tăng page size làm lộ dữ liệu không có quyền, vì query chỉ kiểm scope ở đầu rồi bỏ tenant filter.
- Projection bỏ trường audit/authorization cần thiết.
- Query cache không gồm tenant/role/locale trong key.
- Bypass validation/authorization cho “fast path”.
- Retry thao tác thanh toán không có idempotency.
- Compression dùng trên dữ liệu nhạy cảm trong bối cảnh có thể gây side-channel.
- Benchmark hoặc log ghi raw access token/PII.
- Không giới hạn payload/query complexity tạo khả năng denial-of-service.

### 25.1. Một cache key sai có thể làm “rất nhanh và rất nguy hiểm”

Không an toàn:

```text
cacheKey = "GET:/v1/certificates?limit=20"
```

Nếu endpoint trả chứng chỉ theo người gọi, cache key này không phân biệt principal/tenant/quyền. Khi user B dùng cùng URL, B có thể thấy dữ liệu đã cache của user A.

Một thiết kế đúng cần chọn giữa:
- Không dùng shared cache cho dữ liệu riêng tư;
- Caching phía server với key/partition theo quyền được xác minh và invalidation;
- Response `Cache-Control: private`/`no-store` theo tính chất dữ liệu;
- Kiểm tra authorization khi lấy cache hit.

**Không bao giờ đánh đổi isolation lấy cache hit ratio.**

### 25.2. Độ mới của dữ liệu là một phần correctness

Một dashboard công khai có thể chấp nhận dữ liệu chậm vài giây, nhưng tình trạng thu hồi quyền hoặc số dư thanh toán có thể cần đọc nguồn đủ mới. Hiệu năng tốt mà hiển thị quyết định cũ trái hợp đồng **không phải tối ưu thành công**.

## 26. Mô hình ra quyết định: tối ưu theo mục tiêu chứ không theo cảm giác

Khi gặp lời phàn nàn “API chậm”, một quy trình thực dụng:

1. **Xác định user journey.** Ví dụ “mở trang danh sách chứng chỉ” khác “tạo 20.000 chứng chỉ”.
2. **Đặt mốc đo.** Client end-to-end, server latency, queue wait, time-to-first-byte hay completion time?
3. **Đo workload thực.** Route mix, payload size, cache hit, traffic burst, retries.
4. **Đọc phân phối.** p50/p95/p99, 4xx/5xx, timeouts và goodput.
5. **Xác định bottleneck.** Network transfer, DB, CPU, downstream quota hay concurrency.
6. **Ước lượng chi phí.** Cost per attempt, per useful item và per successful operation.
7. **Thử một giả thuyết có thể đo.** Ví dụ giảm body từ 500 KB xuống 100 KB.
8. **Kiểm correctness.** Tenant isolation, cache freshness, idempotency, pagination và compatibility.
9. **So sánh sau thay đổi** dưới cùng workload/môi trường.
10. **Ghi nhận trade-off** và theo dõi regression qua SLI/SLO.

Không triển khai một cache phức tạp chỉ vì nghe rằng “cache luôn làm nhanh”; có thể bottleneck nằm ở đường client mạng, hoặc dữ liệu không cache được vì quyền và độ mới.

## 27. Bảng chọn chiến thuật theo bottleneck

| Triệu chứng đo được | Giả thuyết cần kiểm | Hướng xử lý | Điều phải giữ |
| --- | --- | --- | --- |
| TTFB cao, DB query latency cao | Query/index/lock tốn thời gian | Query plan, index, filter/projection, pooling | Consistency, tenant scope. |
| TTFB thấp, download body chậm | Payload/connection bandwidth | Giảm field, nén, pagination, CDN phù hợp | Schema contract, bảo mật. |
| p99 tăng khi RPS tăng | Queue/saturation/lock | Load shedding, concurrency control, scale bottleneck | Không trả success giả. |
| RPS hoàn tất cao nhưng success rate thấp | 429/5xx/retry storm | Điều chỉnh quota, backoff, sửa dependency | Goodput và idempotency. |
| CPU cao khi bật nén | Compression cost | Chọn thuật toán/level, điều kiện nén | Giảm bytes mà không tăng tail quá mức. |
| DB reads cao cho cùng resource ít đổi | Cache misses | Cache với TTL/invalidation và key đúng | Authorization, freshness. |
| Phí egress tăng nhanh | Large responses / cross-region | Projection, cache gần client, nén, giảm round trip | Độ đầy đủ dữ liệu cần thiết. |
| Nhiều request cho một thao tác | N+1 calls / polling | Batch, aggregate, conditional GET, webhook | Partial failures, permissions. |
| Async 202 nhanh nhưng job chậm | Worker backlog/provider quota | Nâng năng lực xử lý, admission limit, queue prioritization | Outcome rõ và durable state. |
| Cost/request thấp nhưng tổng tiền lớn | Quá nhiều call hoặc retry | Ước lượng cost per useful business outcome | Không phá chức năng cần thiết. |

### 27.1. Tối ưu từ đường đi tới người dùng

Đôi khi một GET chỉ mất 40 ms, nhưng màn hình cần 30 GET chạy nối tiếp. Tổng độ trễ người dùng có thể vượt 1 giây. Tối ưu thành phần đã nhanh thêm 5 ms không bằng giảm số lượt mạng hoặc tổ chức gọi song song có giới hạn. Cần đo **end-to-end user journey**, không tối ưu route riêng trong chân không.

## 28. Bài thực hành: thiết kế hiệu năng cho API chứng chỉ

**Bối cảnh:** Nền tảng học tập có:
- `GET /v1/certificates/{id}`: dữ liệu chi tiết cá nhân, cần xác thực;
- `GET /v1/certificates?limit=...`: danh sách chứng chỉ trong tenant;
- `GET /v1/public/courses/{id}`: thông tin khóa học công khai, thay đổi ít;
- `POST /v1/certificate-requests`: nhận yêu cầu cấp chứng chỉ, xử lý nền;
- `GET /v1/certificate-requests/{id}`: trạng thái công việc;
- `GET /v1/reports/{id}/download`: tải báo cáo lớn trong phạm vi quyền.

Số liệu đo **giả định**:

| Endpoint | p50 | p95 | p99 | Response trung bình | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| GET chi tiết chứng chỉ | 75 ms | 210 ms | 700 ms | 15 KB | Có truy vấn DB. |
| GET danh sách | 180 ms | 900 ms | 2.400 ms | 250 KB | Nhiều filter và sort. |
| GET khóa học công khai | 45 ms | 90 ms | 150 ms | 35 KB | 90% cache hit. |
| POST certificate request | 90 ms | 180 ms | 300 ms | 1 KB | Trả 202 sau durable acceptance. |
| GET operation status | 60 ms | 140 ms | 350 ms | 2 KB | Poll nhiều lần. |
| GET report download | TTFB 150 ms | Tổng phụ thuộc file/network | Không áp số chung | 50 MB | Streaming/download. |

### 28.1. Yêu cầu phân tích

1. Chỉ ra trường hợp **latency** cao và trường hợp **bandwidth** đáng quan tâm; giải thích vì sao không thể so trực tiếp p99 GET với thời gian tải file.
2. Nếu 1.000 request/s vào GET danh sách với body trung bình 250 KB, ước tính lưu lượng **body response** trước nén và overhead theo Mbps.
3. Nếu GET khóa học công khai có 90% hit và miss gấp 20 lần chi phí hit, tính chi phí kỳ vọng theo mô hình hit/miss.
4. Cho 500 GET/s có thời gian trung bình ở trong hệ thống 0,2 s trong trạng thái ổn định, tính concurrency trung bình theo Little's Law.
5. Nếu response danh sách từ 250 KB giảm còn 80 KB bằng projection/nén, dự đoán điều gì có thể cải thiện và điều gì **chưa chắc cải thiện**.
6. Phác họa test để xác định DB, network, cache hoặc gateway queue đang là bottleneck của GET danh sách.
7. Phân biệt **RPS 202 Accepted** với số chứng chỉ worker **cấp thành công/s**.
8. Viết bảng cost per call có compute, DB, egress, cache và external-signing cost giả định; chỉ rõ chi phí nào gắn với HTTP admission, chi phí nào gắn với terminal business outcome.
9. Với 5% request bị client retry, làm rõ cost per successful operation và idempotency.
10. Thiết kế tenant-aware caching hoặc chọn `no-store` cho chứng chỉ cá nhân; nêu chính sách khi quyền bị thu hồi.
11. Đề xuất SLO riêng cho GET danh sách và completion của certificate job; chỉ rõ cách tính request thành công.
12. Viết ba tiêu chí kiểm thử về giảm payload, 429/backpressure và cache không rò dữ liệu tenant.

### 28.2. Một vài kết quả mẫu để tự đối chiếu

**Bài 2:** nếu 1.000 requests/s mỗi response 250 KB thập phân:

\[
1.000\times250.000\times8=2.000.000.000\ \mathrm{bit/s}
=2.000\ \mathrm{Mbps}
\]

Đó là **2 Gbps body response** lý tưởng trước overhead. Nếu thực tế có compression/response mix/caching khác, phải đo lại dữ liệu trên mạng.

**Bài 3:** chi phí hit = 1 đơn vị, miss = 20 đơn vị, hit ratio = 0,9:

\[
0{,}9\times1+0{,}1\times20=2{,}9\ \text{đơn vị/lookup}
\]

Đây chưa tính overhead cố định của cache và invalidation.

**Bài 4:**

\[
L=\lambda W=500\times0{,}2=100
\]

Có khoảng **100 request trung bình in-flight** trong ranh giới hệ thống đã đo ở trạng thái ổn định.

**Bài 5:** giảm body từ 250 KB xuống 80 KB có thể giúp **network transfer time, egress bytes và serialization**, nhưng không tự chữa DB scan, query lock hoặc upstream quota. Nếu projection phát sinh query khác, CPU/DB cost thậm chí có thể tăng.

### 28.3. Lời giải định hướng

Một phương án có cơ sở là:
- Đặt page size tối đa, keyset pagination và query index đúng tenant cho danh sách;
- Dùng cache cho khóa học công khai nếu cho phép freshness; `ETag`/`Cache-Control` rõ;
- Dữ liệu chứng chỉ cá nhân có authn/authz, cache policy thận trọng và không dùng shared cache sai key;
- Nén các representation phù hợp sau khi đánh giá CPU và side-channel;
- Giữ `202` admission nhanh nhưng theo dõi completion latency và job backlog riêng;
- Hạn chế polling, dùng backoff/conditional GET hoặc webhook nếu phù hợp;
- Đo network bytes, goodput và error rate trước khi tăng capacity;
- Có bảng chi phí theo **operation** ngoài bảng chi phí theo HTTP call.

## 29. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Latency đo đúng mốc

```gherkin
Given API ghi nhận server-side duration và client end-to-end duration
When GET trả response có payload lớn
Then hệ thống phân biệt server processing, TTFB và total response time
And không công bố server duration như thời gian tải xong body của client
```

### AC-02 — p99 không bị thay bằng trung bình

```gherkin
Given tập request có một tỷ lệ nhỏ phản hồi rất chậm
When dashboard đánh giá chất lượng GET
Then dashboard có p50/p95/p99 hoặc SLI phân phối phù hợp
And không kết luận API đạt deadline chỉ vì latency trung bình thấp
```

### AC-03 — Completed throughput tách offered load

```gherkin
Given client gửi 500 requests/s và server chỉ hoàn tất 350 requests/s
When hệ thống báo cáo thông lượng
Then offered rate và completed rate được hiển thị riêng
And không xem request còn tồn đọng là công việc đã hoàn tất
```

### AC-04 — Goodput không tính lỗi như thành công

```gherkin
Given API trả 2xx, 429 và 503 trong bài kiểm thử tải
When tính successful throughput
Then chỉ các kết quả thành công đúng định nghĩa contract được tính
And 429/503 được báo trong rejection/error breakdown
```

### AC-05 — Băng thông được đo theo byte và bit nhất quán

```gherkin
Given API trả response body 1 MB qua kênh 100 Mbps
When báo cáo ước lượng thời gian truyền lý tưởng
Then dùng đổi 8 bit trên mỗi byte đúng đơn vị
And không khẳng định 100 Mbps tương đương 100 MB/s
```

### AC-06 — Payload được giảm mà không mất field bắt buộc

```gherkin
Given consumer yêu cầu projection chỉ gồm certificateId và status
When API trả representation rút gọn
Then response không chứa field ngoài phạm vi quyền hoặc không cần thiết
And giữ nguyên các field hợp đồng bắt buộc đối với projection đã chọn
And đo bytes transferred trước/sau thay đổi
```

### AC-07 — Cache được phân quyền theo tenant

```gherkin
Given cache có response chứng chỉ của tenant A
And caller thuộc tenant B gửi cùng path/query
When API xử lý cache lookup
Then API không trả dữ liệu tenant A cho caller B
And authorization và cache key/partition được thực thi đúng phạm vi
```

### AC-08 — Cache hit không phá cam kết đọc mới

```gherkin
Given một certificate vừa được cập nhật và endpoint hứa read-your-writes
And cache đang chứa representation cũ
When client GET ngay sau update đã được xác nhận
Then API áp version/invalidation hoặc đường đọc đủ mới theo contract
And không trả dữ liệu cũ trái bảo đảm chỉ để tăng hit ratio
```

### AC-09 — Cache stampede được kiểm soát

```gherkin
Given một key nóng trong cache hết hạn trong giờ cao điểm
When hàng trăm request cùng lookup key đó
Then hệ thống có cơ chế giới hạn/consolidate origin load theo thiết kế
And không bỏ authorization hoặc phục vụ stale trái policy
```

### AC-10 — Queueing được đo riêng

```gherkin
Given p99 tăng khi số request đồng thời tăng
When phân tích trace và metric
Then queue wait, DB connection wait và service execution được phân biệt
And nhóm vận hành không giả định toàn bộ latency do business code
```

### AC-11 — Little's Law áp dụng cùng phạm vi đo

```gherkin
Given hệ thống ổn định với throughput 400 request/s
And thời gian trung bình trong cùng ranh giới là 0.25 giây
When ước lượng request trung bình trong hệ thống
Then kết quả xấp xỉ 100 request
And không thay latency trung bình bằng p95 hoặc offered rate vượt capacity
```

### AC-12 — Retry không nhân tải không giới hạn

```gherkin
Given dependency trả 503 trong một khoảng ngắn
When client muốn retry
Then client áp retry budget, backoff và jitter theo contract
And không phát retry vô hạn gây vượt quota hoặc queue overload
```

### AC-13 — Cost per attempt và per operation khác nhau

```gherkin
Given một certificate issuance cần 2 HTTP attempts và 1 provider signing call
When tính cost của nghiệp vụ đã hoàn tất
Then tính đầy đủ attempts và provider call theo cùng phạm vi đo
And không dùng chi phí của một HTTP attempt làm toàn bộ cost per certificate
```

### AC-14 — Admission latency không thay completion latency

```gherkin
Given POST certificate request trả 202 sau 100 ms
And worker hoàn thành cấp chứng chỉ sau 45 giây
When hệ thống báo cáo performance
Then admission response latency và business completion latency tách riêng
And không công bố 100 ms là thời gian cấp xong chứng chỉ
```

### AC-15 — Quá quota trả 429 phù hợp

```gherkin
Given tenant đã vượt rate limit theo hợp đồng
When tenant gửi request mới
Then API có thể trả 429 với hướng retry phù hợp
And không giả vờ xử lý thành công hoặc tự enqueue công việc vượt quota
```

### AC-16 — SLO dựa vào success và latency cùng điều kiện

```gherkin
Given GET có SLO response time cho các request hợp lệ
When kiểm thử tải tăng dần
Then kết quả báo cùng latency percentile, success rate và offered throughput
And không chỉ báo throughput cao khi phần lớn request thất bại
```

### AC-17 — Data rate và số call được tính riêng

```gherkin
Given hai workload có cùng 200 requests/s nhưng body size khác nhau
When tính network load và egress cost
Then hệ thống sử dụng bytes transferred thực của từng workload
And không suy ra chúng tiêu thụ cùng bandwidth chỉ vì RPS bằng nhau
```

### AC-18 — Batch không bỏ quyền của phần tử

```gherkin
Given batch request chứa certificates của nhiều tenant
And caller chỉ có quyền tenant A
When API tối ưu truy vấn bằng batch
Then mỗi resource vẫn được lọc/kiểm quyền thích hợp
And không trả thông tin tenant B chỉ để giảm số HTTP round trip
```

### AC-19 — Load test có điều kiện tái lập

```gherkin
Given team chạy benchmark so sánh hai phiên bản API
When công bố kết quả cải thiện latency hoặc throughput
Then công bố workload mix, tải đến, cache state, resource limits và môi trường
And không so những phép đo có điều kiện khác nhau như thể tương đương
```

### AC-20 — Cải thiện chi phí không phá chức năng nghiệp vụ

```gherkin
Given một tối ưu giảm cost per GET bằng cách giảm dữ liệu trả về
When triển khai tối ưu cho consumer hiện có
Then hợp đồng field/default và compatibility được kiểm thử
And các nghiệp vụ cần dữ liệu bổ sung có đường lấy hợp lệ và được đo tổng chi phí
```

## 30. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Latency và throughput đều là tốc độ, có thể thay nhau.” | SLO/benchmark sai mục tiêu. | Một bên là thời gian/request, một bên là công việc/giây. |
| “Bandwidth 100 Mbps nghĩa tải được 100 MB/s.” | Ước lượng capacity sai 8 lần. | Mbps là megabit/s; trần 12,5 MB/s lý tưởng. |
| “Server trả byte đầu nhanh nghĩa response tải xong nhanh.” | Body lớn khiến UX chậm. | TTFB và total response time khác nhau. |
| “p50 thấp nghĩa người dùng đều thấy nhanh.” | Bỏ qua đuôi p99 và timeout. | Theo dõi percentile và lỗi cùng lúc. |
| “p99 = thời gian tối đa.” | Bỏ sót request tệ nhất. | Percentile không phải maximum. |
| “RPS cao nghĩa xử lý nhiều nghiệp vụ thành công.” | 429/500 bị tính vào “throughput”. | Tách offered rate, completed throughput và goodput. |
| “Cache hit ratio cao chắc chắn cost thấp.” | Miss nặng, invalidation tốn. | Đo saved backend work và cost theo workload. |
| “Cache hit thì không dùng bandwidth.” | Cache vẫn gửi response tới client. | Cache thường giảm origin load, không tự xóa client egress. |
| “Giảm payload 5 lần thì latency giảm 5 lần.” | TTFB/DB time vẫn chiếm phần lớn. | Chỉ phần transfer/serialization liên quan bytes thay đổi. |
| “Tăng worker vô hạn sẽ tăng throughput vô hạn.” | Contention và queue bùng nổ. | Tìm bottleneck và saturation thực. |
| “Nếu request trung bình nhanh thì API chịu mọi burst.” | Tail latency và queue vượt deadline. | Đo tải đỉnh, p99 và backpressure. |
| “Little's Law dùng p95 nhân RPS.” | Ước lượng concurrency sai. | Dùng throughput ổn định và thời gian trung bình cùng ranh giới. |
| “Đổi mọi POST sang async sẽ làm nghiệp vụ hoàn tất nhanh hơn.” | Chỉ admission nhanh, queue dài. | Đo completion latency và worker capacity. |
| “Retry luôn làm tăng reliability.” | Retry storm và duplicate side effects. | Có budget, idempotency và phân loại lỗi. |
| “Cost/request bằng đơn giá bán API.” | Nhầm accounting, billing và unit economics. | Tách cost provider, price và business outcome cost. |
| “Một request gateway = một DB query.” | Bỏ qua fan-out và N+1. | Trace downstream calls và tài nguyên mỗi operation. |
| “CDN cache dữ liệu riêng tư theo URL là đủ.” | Rò dữ liệu giữa tenant/user. | Authorization-aware cache hoặc không shared cache. |
| “Pagination luôn giảm tổng chi phí.” | Thêm request/round trip. | Đánh giá cost per useful item và toàn bộ workflow. |
| “HTTP 304 là server không làm gì.” | Quên revalidation/metadata cost. | Có request/validation, chỉ giảm response body. |
| “Một benchmark 30 giây đủ chứng minh production SLO.” | Che warm-up, cache, burst và tail. | Test đại diện, cửa sổ đủ, có điều kiện tái lập. |
| “SLO p99 nghĩa 100% request dưới threshold.” | Hứa quá khả năng. | Percentile/SLO gắn cửa sổ và tập eligible. |
| “Fast path có thể bỏ phân quyền để giảm latency.” | Lộ dữ liệu hoặc vượt quyền. | Correctness và security là constraint không được bỏ. |

## 31. Checklist trước khi công bố hoặc tối ưu API

- [ ] Đã xác định mục tiêu cụ thể: latency, successful throughput, bandwidth, cost per call hay business completion.
- [ ] Đã thống nhất mốc đo client end-to-end, TTFB, server duration và async completion.
- [ ] Đã phân biệt offered rate, completed throughput, goodput và business operations/s.
- [ ] Đơn vị ms/s, req/s, Mbps, MB/s, MiB và USD/request được ghi rõ.
- [ ] Đã đo p50/p95/p99 và timeout/error rate cùng workload.
- [ ] Không dùng percentile thay latency trung bình trong Little's Law.
- [ ] Đã đánh giá queue wait, connection pool, DB, CPU, I/O, network và external quota.
- [ ] Có baseline traffic thực, payload size, route mix, cache hit và tenant distribution.
- [ ] Đã xác định network bytes thực, compression overhead và egress billing scope.
- [ ] Payload/schema/projection không trả dữ liệu thừa hoặc ngoài quyền.
- [ ] Pagination có giới hạn hợp lý; tính tổng request/cost để tải tập dữ liệu.
- [ ] Cache policy phân biệt dữ liệu công khai, riêng tư và cần đọc mới.
- [ ] Cache key có scope identity/tenant/authorization phù hợp; không leak cross-tenant.
- [ ] Có chính sách TTL/invalidation, ETag/conditional GET và chống stampede khi cần.
- [ ] Đã tính cả compute, DB, network, storage, external calls và chi phí chia sẻ trong mô hình cost.
- [ ] Phân biệt average cost, marginal cost và cost per successful business outcome.
- [ ] Đã tính tác động của retry, fan-out, batching và các request con.
- [ ] Có retry budget, backoff, jitter, idempotency cho thao tác ghi.
- [ ] Rate limit/concurrency limit/admission giúp bảo vệ hệ thống khi quá tải.
- [ ] `429`/`503` và `Retry-After` được dùng theo ngữ nghĩa, không báo thành công giả.
- [ ] Async admission 202 và terminal completion có metric/SLO riêng nếu có job nền.
- [ ] Benchmark đo cả success rate, tail latency, resource saturation và cost proxy.
- [ ] Test load ghi rõ môi trường, concurrency, arrival model, warm-up và cache state.
- [ ] Đã kiểm tra coordinated omission và sự khác biệt client/server telemetry khi cần.
- [ ] Metric labels không chứa user ID, request ID hoặc token gây cardinality/PII rủi ro.
- [ ] Security và tenant isolation vẫn được thực thi trong cache/batch/fast path.
- [ ] Thay đổi giới hạn, cache headers, fields, retry semantics hoặc response shape được xem xét về compatibility.
- [ ] Có acceptance tests về p99, throughput, bytes, caching, rate limiting, retry và quyền.
- [ ] Có runbook điều tra regression: route mix → tail latency → queue → dependency → network → cost.
- [ ] Kết quả tối ưu được kiểm lại bằng **user journey** và tổng chi phí nghiệp vụ, không chỉ metric của một route.

**Ghi nhớ:** **độ trễ** là thời gian một request cần để tạo phản hồi theo mốc đo; **thông lượng** là số công việc hoàn tất mỗi giây; **băng thông** là năng lực truyền dữ liệu của kênh mạng; **chi phí mỗi lời gọi** là lượng tài nguyên/tiền quy cho một lần gọi theo mô hình xác định. Chúng liên hệ nhưng **không thay thế nhau**. Cải thiện API cần đo phân phối latency, goodput, payload, queue, caching, retry và chi phí trong cùng workload; sau đó tối ưu đúng bottleneck mà vẫn giữ hợp đồng HTTP, tính đúng đắn, quyền riêng tư, độ tin cậy và khả năng tương thích.
