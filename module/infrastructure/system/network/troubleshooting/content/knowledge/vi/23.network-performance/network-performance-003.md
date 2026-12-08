# Đánh giá phân bố độ trễ và các trường hợp chậm ở phần đuôi

Một hệ thống API có thời gian phản hồi trung bình chỉ 120 ms, nhưng người dùng vẫn phàn nàn rằng đôi khi một thao tác mất 3–5 giây. Dashboard chỉ hiển thị đường trung bình gần như phẳng, nên nhóm vận hành kết luận “mạng ổn”. Khi kiểm tra chi tiết, 99% request hoàn tất nhanh còn một nhóm nhỏ gặp retransmission, proxy queue hoặc backend chờ database. **Độ trễ trung bình không thể đại diện cho toàn bộ trải nghiệm**, đặc biệt khi những trường hợp chậm ở phần đuôi (*tail latency*) quyết định timeout, retry và chất lượng dịch vụ.

Bài thuộc chương **Hiệu năng mạng** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là đánh giá **phân bố độ trễ**, xác định request chậm ở các percentile cao, phân biệt network latency, DNS, TCP, TLS, HTTP/gRPC và thời gian xử lý ứng dụng, rồi thiết kế phép đo có thể lặp lại. Thay vì tăng timeout, thay routing hoặc nâng băng thông theo phỏng đoán, người học phải dùng metric, histogram, trace, log, packet capture và kết quả đối chứng để khoanh vùng.

Tất cả dữ liệu, IP thuộc dải tài liệu **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, hostname **api.example.test**, timestamp, request rate và ngưỡng SLO trong bài đều là **ví dụ minh họa**. Chỉ thực hiện phép thử trên hệ thống được cấp quyền; không tạo tải lớn lên production.

## 1. Độ trễ là đại lượng của một thao tác được định nghĩa rõ

Một con số “latency = 200 ms” là thiếu bối cảnh nếu không biết **đo từ khi nào đến khi nào**. Trong thực tế có thể gặp:

| Phép đo | Điểm bắt đầu | Điểm kết thúc | Có bao gồm gì? |
| --- | --- | --- | --- |
| **ICMP RTT** | Echo Request được phát/ghi ở nguồn | Echo Reply được nhận tại nguồn | Hai chiều và thời gian xử lý ICMP |
| **TCP connect time** | Client bắt đầu thao tác connect | TCP handshake thành công | Routing, SYN/SYN-ACK, retransmission và xử lý network stack |
| **TLS handshake time** | Bắt đầu bắt tay TLS | Kết thúc handshake theo công cụ | TCP nếu công cụ tính lũy kế; certificate/mTLS, RTT và TLS processing |
| **TTFB** (*time to first byte*) | Bắt đầu request theo quy ước client | Nhận byte phản hồi đầu tiên | DNS/connect/TLS nếu đo end-to-end; server/proxy wait |
| **Total response time** | Bắt đầu request | Nhận xong response hoặc kết thúc theo chính sách | Tất cả giai đoạn và transfer body |
| **Server processing time** | Server bắt đầu xử lý request | Server kết thúc xử lý theo instrumentation | App/backend, thường không bao gồm toàn bộ mạng |
| **RPC latency** | Bắt đầu lời gọi ở client | Hoàn tất/error/deadline | Có thể gồm retry, queue, streaming và transport |
| **One-way network delay** | Packet rời điểm A | Cùng packet tới điểm B | Cần hai clock/timestamp đáng tin cậy |

**Không lấy RTT/2 làm one-way delay thực** khi đường đi và đường về khác nhau. Cũng không so trực tiếp p99 HTTP total với p99 ICMP RTT rồi nói phần chênh lệch là “ứng dụng”: mỗi metric có mẫu, điểm đo, giao thức, xử lý và traffic class khác nhau.

### Định nghĩa một latency metric hoàn chỉnh

Ví dụ:

~~~text
Tên: checkout.client_end_to_end_latency
Bắt đầu: client gửi yêu cầu checkout (trước DNS/connect nếu connection mới)
Kết thúc: nhận đủ response hoặc một kết quả cuối cùng
Đơn vị: milliseconds
Đối tượng: các yêu cầu thật từ client web được gắn request ID
Bao gồm: cả request thất bại theo outcome được ghi riêng
Cửa sổ thống kê: 5 phút
Phân nhóm: region, endpoint, protocol, status/outcome
~~~

Nếu metric chỉ đo **successful requests**, phải ghi rõ. Những request timeout 10 giây có thể không nằm trong phân bố nếu instrument chỉ ghi khi thành công; dashboard sẽ trông nhanh nhất đúng lúc người dùng gặp lỗi nhiều nhất.

## 2. Vì sao mean, median và percentile kể câu chuyện khác nhau?

**Mean (trung bình cộng)** tổng thời gian chia số quan sát. Nó nhạy với outliers nhưng thường che tỷ lệ nhỏ request chậm. **Median/p50** là mốc giữa phân bố, giúp hình dung request thường gặp. **p95/p99/p99.9** tập trung vào phần đuôi.

Với định nghĩa percentile *nearest-rank* cho N quan sát đã sắp xếp tăng dần:

\[
P_p = x_{\lceil (p/100)\times N\rceil}
\]

Trong đó \(x_k\) là giá trị ở vị trí k (đếm từ 1). Các thư viện có thể dùng **nội suy** hoặc định nghĩa percentile khác, nên số p99 của hai công cụ trên dữ liệu nhỏ có thể không giống hệt nhau. Phải ghi thuật toán/phương pháp tổng hợp khi yêu cầu độ chính xác cao.

### Bộ dữ liệu minh họa 10.000 request

| Số request | Độ trễ từng request | Tỷ lệ |
| ---: | ---: | ---: |
| 9.800 | 100 ms | 98% |
| 150 | 250 ms | 1,5% |
| 50 | 3.000 ms | 0,5% |
| **10.000** | Tổng | **100%** |

Tính theo nearest-rank:

\[
\begin{aligned}
\text{Mean} &= (9800\times100 + 150\times250 + 50\times3000)/10000\\
&=116{,}75\ \text{ms}
\end{aligned}
\]

| Thống kê | Giá trị | Điều có thể thấy |
| --- | ---: | --- |
| Mean | 116,75 ms | Trông nhanh dù 50 request mất 3 giây |
| p50 | 100 ms | Một nửa số lần đo không vượt khoảng 100 ms |
| p95 | 100 ms | Phần lớn rất nhanh |
| p99 | 250 ms | Bắt đầu lộ nhóm chậm hơn |
| p99.5 | 250 ms | Nhóm 3 giây còn nằm ngoài vị trí này |
| p99.9 | 3.000 ms | Lộ phần đuôi chậm nghiêm trọng |
| Maximum | 3.000 ms | Chỉ cho biết cực đại trong mẫu |

Đây là **phân bố rời rạc tổng hợp**, không phải đặc tính của mạng thật. Từ p99 = 250 ms không suy ra mọi request đều hoàn tất trong 250 ms: vẫn còn 0,5% request ở 3 giây. Với một triệu request, 0,5% tương đương **5.000 request** có thể bị ảnh hưởng; tỷ lệ nhỏ vẫn là số lượng đáng kể.

## 3. Chọn percentile phải dựa trên mục tiêu người dùng và số mẫu

| Chỉ số | Công dụng điển hình | Giới hạn |
| --- | --- | --- |
| p50 | Trải nghiệm giữa phân bố, xu hướng bình thường | Che nhiều trường hợp hiếm nhưng nghiêm trọng |
| p90 | Kiểm tra nhóm chậm 10% | Có thể bỏ sót tail 1% |
| p95 | Sự suy giảm ở nhóm 5% | Chưa mô tả đầy đủ timeout hiếm |
| p99 | Trải nghiệm nhóm chậm 1% và SLO phổ biến | Cần đủ mẫu mỗi nhóm/cửa sổ |
| p99.9 | Trường hợp hiếm 0,1% | Rất nhiễu khi volume thấp |
| Maximum | Tìm cực trị/outlier | Cực nhạy với mẫu lỗi, instrumentation, môi trường |
| Histogram/tail count | Xem hình dạng và số lượng vượt ngưỡng | Độ chính xác phụ thuộc buckets và thu mẫu |

**Percentile là thống kê của một tập quan sát**, không là cam kết xác suất có điều kiện cho từng người dùng. p99 ở khu vực A không nói p99 ở khu vực B. p99 5 phút đầu giờ không đảm bảo p99 của từng giây trong 5 phút ấy.

### Số mẫu và độ ổn định

Một tập **100 request** chỉ có khoảng một quan sát ở 1% tail; p99 theo nearest-rank gần giá trị cao nhất, rất dao động khi thêm một request. Một tập **10.000 request** có khoảng 100 quan sát trong 1% tail, nhưng p99.9 chỉ còn khoảng 10 quan sát ở 0,1% tail. Càng cao percentile và càng phân chia theo region/endpoint, càng cần suy xét **sample count, khoảng tin cậy và dữ liệu bị thiếu**.

Khi có ít mẫu, báo cả N, error count, phân bố và các giá trị từng request chậm. Không so “p99=3 giây hôm nay” với “p99=800 ms hôm qua” nếu hôm nay chỉ 25 request mà hôm qua 100.000 request và load khác nhau.

## 4. Histogram cho biết hình dạng mà mean không thể hiện

Histogram chia thời gian vào các khoảng/buckets. Với cùng bộ dữ liệu minh họa:

~~~text
Latency range          Request count
<=100 ms               9,800
>100 ms <=250 ms          150
>250 ms <=1000 ms           0
>1000 ms                 50
Total                  10,000
~~~

Để thống kê tail, nên có **các ngưỡng liên quan đến hành vi ứng dụng**: ví dụ 100 ms, 250 ms, 500 ms, 1 s, 3 s, 10 s. Không có một bộ buckets tối ưu cho mọi dịch vụ; chọn theo SLO và range quan sát. Nếu bucket trên cùng chỉ là “trên 1 giây”, bạn **không thể suy chính xác** nhóm 1,2 giây và 12 giây khác nhau.

### Cumulative histogram khác histogram theo khoảng

Một **cumulative bucket** ở ngưỡng 0,5 s đếm mọi quan sát **≤0,5 s**; bucket 1 s đếm mọi quan sát **≤1 s**, nên các bucket có tổng chồng lấp. Với bộ dữ liệu minh họa:

| Cumulative upper bound | Số request ≤ ngưỡng |
| --- | ---: |
| 0,1 s | 9.800 |
| 0,25 s | 9.950 |
| 0,5 s | 9.950 |
| 1 s | 9.950 |
| 3 s | 10.000 |
| +Inf | 10.000 |

Không cộng 9.800 + 9.950 + ... để ra tổng request. Để có số request trong khoảng **(0,25 s, 3 s]**, lấy count ở bucket 3 s **trừ** count ở bucket 0,25 s, tức 10.000 − 9.950 = 50.

**Histogram được bucket hóa chỉ có thể ước lượng percentile trong một khoảng**, thường qua nội suy giả định. Nó không biết phân bố chi tiết bên trong mỗi bucket, nhất là bucket rộng.

## 5. “Tail latency” là nhóm request nào và vì sao cần điều tra?

*Tail latency* thường nói đến các quan sát chậm ở phần phía phải của phân bố, chẳng hạn vượt p95/p99 hoặc vượt ngưỡng SLO. Tail có thể:

- **Đơn lẻ**: chỉ một request 30 giây do timeout/retry.
- **Có chu kỳ**: cứ mỗi phút xuất hiện một nhóm khi batch/GC chạy.
- **Theo cohort**: chỉ vùng mạng, ASN/ISP, thiết bị hoặc endpoint nhất định.
- **Có tương quan tải**: chỉ lúc queue, CPU, link utilization tăng.
- **Có tương quan đường đi**: chỉ lưu lượng đi qua gateway/ECMP hash/IPv6.
- **Đến từ nhiều tầng**: một nhóm chậm vì TCP handshake, nhóm khác vì backend query.

Không đủ khi vẽ p99 toàn hệ thống. Cần **truy ngược đến request hoặc flow cụ thể trong tail**: request ID/trace ID, source/destination, thời điểm, network path, stage timing, error/timeout và các log đi kèm.

### Chậm tuyệt đối và chậm tương đối

Một request 400 ms có thể là vấn đề nếu SLO 250 ms, nhưng bình thường nếu đó là endpoint xử lý báo cáo nặng có SLO 3 s. “Tail” phải gắn với **loại thao tác và mục tiêu**, không dùng một ngưỡng ms cho mọi endpoint.

## 6. Các nguồn độ trễ trong một HTTP request

~~~mermaid
flowchart LR
    A["DNS"] --> B["Route / TCP connect"]
    B --> C["TLS handshake"]
    C --> D["Request upload"]
    D --> E["Proxy / app / database"]
    E --> F["Response first byte"]
    F --> G["Response body transfer"]
~~~

Với một request mới có DNS và kết nối mới:

\[
T_{\text{total}} \approx T_{\text{DNS}}
+T_{\text{connect}}
+T_{\text{TLS}}
+T_{\text{upload}}
+T_{\text{server/proxy wait}}
+T_{\text{download}}
\]

Đây là sơ đồ ý niệm; các pha có thể **chồng lấp**, bị cache/reuse hoặc được instrument bằng các mốc lũy kế, không tự cộng mọi trường công cụ một lần nữa. Với HTTP/2/gRPC multiplexed trên một TLS connection đã mở, DNS/connect/TLS có thể không thực hiện riêng cho từng RPC.

### Dấu hiệu gợi ý từng nguồn

| Giai đoạn chậm | Dữ liệu nên có | Những khả năng cần phân biệt |
| --- | --- | --- |
| DNS | Resolver, query type, cache hit, retrans/timeout, RCODE | DNS latency, failover, NXDOMAIN, DoH/DoT |
| TCP connect | SYN/SYN-ACK, RTT, retrans, route/NAT | WAN RTT, firewall DROP, SYN backlog, return path |
| TLS handshake | ClientHello/ServerHello, SNI, mTLS, cert, TLS logs | RTT, cert trust, CPU crypto, TLS alert |
| Request upload | TCP SEQ/ACK, body bytes, receive window | Link upload, PMTU, zero window, server read |
| Server wait | Request/trace spans, queue, DB, upstream timings | App saturation, locks, external dependency |
| First byte | TTFB, proxy buffering, backend start | Server compute, network response direction |
| Body download | TCP throughput, retrans, rwnd/cwnd, client disk | Congestion, loss, slow consumer, streaming |

**Nếu client nhìn thấy TTFB cao**, chưa có bằng chứng WAN RTT cao. TTFB có thể gồm backend queue, app execution và proxy buffering. Muốn gán chặng, cần so dấu thời gian tại client/edge/backend và packet/trace tương ứng.

## 7. Dùng curl đo các mốc DNS, TCP, TLS, TTFB và total

Trên Linux hoặc Windows có chương trình curl:

~~~bash
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 20 \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

**Đơn vị các trường time_* phổ biến của curl là giây**, và nhiều trường là **thời điểm lũy kế từ lúc bắt đầu transfer**:

| Trường curl | Diễn giải thường dùng |
| --- | --- |
| time_namelookup | Từ start tới khi name resolution hoàn thành |
| time_connect | Từ start tới khi kết nối TCP (hoặc transport connect) hoàn thành |
| time_appconnect | Từ start tới khi bắt tay ứng dụng/TLS/SSL hoàn thành nếu có |
| time_pretransfer | Từ start tới khi sẵn sàng truyền dữ liệu |
| time_starttransfer | Từ start tới khi nhận byte đầu response |
| time_total | Từ start tới khi transfer kết thúc |
| remote_ip | IP peer kết nối thực theo transport quan sát được |
| http_code | Mã HTTP cuối mà curl thấy nếu request có response |

Ví dụ đầu ra minh họa:

~~~text
http=200 remote=203.0.113.80 dns=0.008 tcp=0.055 tls=0.110 ttfb=0.450 total=0.520
~~~

Có thể ước lượng theo cách trừ mốc: DNS ≈8 ms, từ DNS xong tới TCP ≈47 ms, TLS sau TCP ≈55 ms, từ TLS xong tới first byte ≈340 ms, từ first byte tới total ≈70 ms. Nhưng **không gọi 340 ms thuần là “server processing”**: nó còn request upload, RTT, proxy wait, scheduling và các nguồn khác.

**Cẩn trọng:** khi connection reused, keep-alive, HTTP/2 multiplexing, DNS cache, redirect, proxy CONNECT hoặc nhiều lần thử, các trường có thể phản ánh cách curl đo mốc chứ không phải đầy đủ mỗi pha mới. Ghi curl version, HTTP version, proxy setting, redirect policy và IP thực. Để đối chứng IPv4/IPv6 khi được phép:

~~~bash
curl -4 -v --connect-timeout 5 --max-time 15 'https://api.example.test/health'
curl -6 -v --connect-timeout 5 --max-time 15 'https://api.example.test/health'
~~~

**Một request curl không đủ lập phân bố p99.** Cần tập mẫu có chiến lược, không tự tạo hàng nghìn request trên production nếu chưa được phê duyệt.

## 8. Phân biệt latency của từng request với latency trung bình theo phút

Giả sử trong phút thứ nhất có 1.000 request, p99=200 ms; phút thứ hai có 10 request, p99=5 s. Nếu lấy trung bình số học hai p99 phút, nhận 2,6 s, **đó không phải p99 của 1.010 request hợp lại**.

Ngược lại, nếu phút lỗi chỉ có 10 request, p99 của toàn giờ có thể che tình trạng người dùng đó chịu lỗi. Cần:

- Tính percentile **từ phân bố gốc hoặc histogram cộng dồn đúng cách**, không lấy trung bình p99.
- Chọn time window theo **thời điểm sự cố và số mẫu**, ví dụ 1 phút để phát hiện spike và 15–60 phút để kiểm tra xu hướng.
- Báo **N (count) cùng với p99** để không đánh giá percentile của tập 8 request giống tập 800.000.
- Phân tích **từng cohort** và toàn bộ cùng lúc; một nhóm ít volume nhưng rất chậm có thể bị át bởi nhóm lớn nhanh.
- Giữ thông tin **thất bại, timeout, cancel và retry** ngoài thành công.

### Tại sao một tập con có thể làm p99 xấu hơn mà tổng không đổi nhiều?

Ví dụ region A xử lý 99% request với p99=150 ms, region B xử lý 1% với p99=3 s. p99 toàn dịch vụ có thể vẫn thấp hơn p99 của region B do số request A áp đảo. Vậy dashboard tổng không thay thế panel region, endpoint, tenant/network hoặc source ISP. Tuy nhiên không chia theo **mọi user ID** thành nhãn metric có cardinality khổng lồ; dùng cohort hợp lý và request-level traces có sampling.

## 9. Khi phân tích SLO, phải đếm “chậm hơn ngưỡng” chứ không chỉ nhìn p99

Giả sử SLO minh họa: **ít nhất 99% request checkout hoàn thành thành công trong 500 ms** trên cửa sổ 30 ngày. Điều này gắn **độ trễ + outcome** với ngưỡng rõ:

~~~text
Request tốt: thành công và latency <= 500 ms
Request vi phạm: thất bại, timeout, hoặc thành công nhưng latency > 500 ms
~~~

Trong bộ 10.000 request ví dụ, nếu tất cả đều thành công và chỉ 50 request ở 3.000 ms:

\[
\text{Tỷ lệ tốt} = (10000 - 50)/10000 = 99{,}5\%
\]

Nó đạt ngưỡng 99% cho **mẫu cụ thể**. Nhưng đây chưa phải kết luận đạt SLO cả tháng. Nếu có 200 request timeout không ghi latency và bị bỏ khỏi denominator, tỷ lệ sẽ bị thổi phồng. **Định nghĩa thành công, timeout và sample completeness phải nhất quán trước khi đo SLO.**

**p99 ≤ 500 ms** có thể hữu ích, nhưng nhìn riêng p99 thường thiếu độ rõ khi bucket rộng, nhiều lỗi, nhiều cohort hoặc dữ liệu tổng hợp. Đếm trực tiếp số request vượt threshold và error budget còn lại giúp xem mức ảnh hưởng cụ thể.

## 10. “Coordinated omission”: hệ thống chậm làm phép đo ít đi

Một lỗi đo phổ biến là công cụ tải dùng **closed-loop**: gửi request, chờ nó xong mới gửi request tiếp. Khi server kẹt 3 giây, công cụ cũng ngừng phát yêu cầu mới, nên **số request được lấy mẫu trong đúng giai đoạn tắc nghẽn giảm**. Percentile thu được có thể đẹp hơn trải nghiệm của hệ thống có arrivals độc lập theo thời gian.

Phân biệt:

| Kiểu thử | Cách sinh request | Rủi ro diễn giải |
| --- | --- | --- |
| Closed-loop | Hoàn tất request trước rồi gửi request kế | Throughput tự giảm lúc hệ thống chậm, che queueing dưới arrivals đều |
| Open-loop / arrival-rate control | Sinh request theo lịch/rate độc lập với hoàn tất trước đó | Phải giới hạn tải/concurrency an toàn và xử lý overload |
| Synthetic probe định kỳ | Một số phép đo theo nhịp cố định | Không phản ánh đầy đủ tải request thật |
| Real user monitoring | Các request người dùng thực quan sát được | Có sampling bias, ad blocker, client-side instrumentation errors |

**Không chạy open-loop không giới hạn để “đo đúng p99”**. Trên production cần approved load, max in-flight, rate limit và stop condition. Một phép thử closed-loop vẫn hữu ích, nhưng phải nói rõ giới hạn của nó. Khi cần latency distribution theo arrivals, chọn phương pháp đo có ghi scheduled start, actual start, completion, queue time và outcome.

## 11. Retry, timeout và lỗi thành công giả của metric

Ví dụ một yêu cầu logic có ba attempts:

~~~text
Request ID R-120:
  Attempt 1: TCP connect timeout 2.0 s
  Backoff: 0.5 s
  Attempt 2: HTTP 503 sau 0.8 s
  Backoff: 0.5 s
  Attempt 3: HTTP 200 sau 0.1 s
User-visible total: khoảng 3.9 s
~~~

Nếu metric server chỉ đo **attempt 3 thành công 100 ms**, người dùng vẫn đợi gần 4 giây. Vì thế phải phân biệt:

- **Latency per-attempt**: độ trễ từng TCP/RPC/HTTP attempt.
- **End-to-end logical operation latency**: gồm retry/backoff/queue và kết quả cuối.
- **Client timeout/deadline**: request kết thúc bằng lỗi, cần ghi vào denominator.
- **Retry amplification**: một sự cố mạng nhỏ có thể làm nhiều attempts đồng thời, tăng tải và làm tail xấu hơn.
- **Cancel/hedged requests**: một request logic có thể khởi nhiều attempts; không nên cộng tất cả attempts vào số người dùng thực.

Ghi cả **logical request ID** và **attempt ID** trong logs/traces; nếu không, một hệ thống có retry có thể “xử lý rất nhanh” trong server metrics trong khi người dùng vẫn chờ dài.

## 12. Fan-out biến xác suất chậm nhỏ thành tail lớn ở request cha

Một request API có thể fan-out đến 30 dịch vụ con song song rồi đợi tất cả. Nếu **mỗi dịch vụ con có xác suất độc lập 1% bị chậm**, xác suất có **ít nhất một** dịch vụ con bị chậm là:

\[
1-(0{,}99)^{30}\approx 26\%.
\]

Đây là **mô hình giả định độc lập**, không phải con số luôn đúng: request con thường tương quan vì cùng mạng, CPU, AZ hoặc storage. Tuy nhiên nó cho thấy **p99 của một backend tốt không có nghĩa request cha có p99 tốt** khi fan-out, queue và retries cộng hưởng.

Trong distributed tracing, cần xem **critical path** của request cha: các spans chạy song song không cộng tuần tự tất cả durations, nhưng một span chậm nhất có thể quyết định thời điểm hoàn tất. Với fan-in có queue/lock, cả những spans sau đó mới chạy cũng góp phần tail.

## 13. Network latency khác application latency thế nào?

**Tín hiệu mạng** nên có độ bám sát thực tế của flow:

| Network evidence | Ý nghĩa | Không đủ để nói |
| --- | --- | --- |
| ICMP RTT tăng | Đường ICMP hay thiết bị trả lời chậm | HTTP request cùng path cũng tăng đúng bằng |
| TCP SYN→SYN-ACK tăng | TCP connect quan sát chậm | Do mỗi WAN hop chậm, không có server load |
| TCP retransmission + SACK gaps | Thiếu/đến lệch byte ranges trong trace | Packet mất ở hop nào |
| Interface drops/queue depth tăng | Có áp lực hoặc drop ở điểm đo | Chắc là flow người dùng lỗi nếu counter tổng hợp |
| RTT ổn nhưng TTFB tăng | Có thể app/proxy/backend wait | Chắc chắn server DB lỗi |
| HTTP response body chậm, zero window | Có receiver flow control | Có network congestion |
| Tail chỉ qua một WAN/ISP | Gợi ý đường mạng/cohort | Route cụ thể gây lỗi nếu không có path evidence |

Hãy đặt **các giai đoạn timing cạnh nhau** trên cùng cửa sổ, cùng cohort:

~~~text
Client end-to-end p99 tăng từ 0.4 s lên 2.8 s
TCP connect p99 gần như giữ 0.05 s
TLS p99 gần như giữ 0.10 s
TTFB p99 tăng lên 2.6 s
Proxy upstream queue p99 tăng cùng lúc
Backend processing p99 cũng tăng
~~~

Bộ chứng cứ này **ưu tiên proxy/backend** hơn là kết luận tăng WAN RTT, dù cần xác minh queue/trace cụ thể. **Không lấy p99(total) − p99(connect) làm p99(app)**: percentile không phân rã tuyến tính. Muốn phân bổ thời gian cho request chậm, phải so **cùng request ID** và stage timings của chính nó.

## 14. RTT, jitter và đuôi độ trễ: không dùng một số trung bình

**Jitter** có nhiều định nghĩa: biến thiên delay giữa packet, sự khác nhau liên tiếp của RTT, RFC3550 RTP interarrival jitter hoặc thống kê packet delay variation. Hãy ghi công thức/dụng cụ; đừng dùng chữ “jitter=12 ms” mà không nêu đang đo gì.

Một phép ping có giới hạn:

~~~bash
ping -n -c 20 -i 1 -W 2 203.0.113.80
~~~

Trên Linux iputils, output cuối thường có min/avg/max/mdev, nhưng **mdev không đồng nghĩa p99**. Ping tập trung ICMP Echo, router có thể rate-limit control plane và return path khác ứng dụng. Để đo tail TCP/HTTP, dùng phép thử TCP/HTTP thật và request metrics, còn ping dùng bổ trợ cho điều tra RTT/reachability.

**Không chạy ping -f, scan hay phép thử tải lớn không được phép.** Phép đo lý tưởng có khung giờ, source, destination và protocol tương ứng sự cố, không làm tăng thêm congestion.

## 15. Queueing: vì sao p99 tăng mạnh trước khi link chạm 100%?

Khi lượng request đến gần khả năng xử lý của một server/link/worker pool, **thời gian xếp hàng có thể tăng không tuyến tính**. Một interface trung bình 50% utilization vẫn có thể có **microbursts** làm queue đầy trong vài mili giây. Tương tự, backend có CPU trung bình vừa phải nhưng một shard/lock cụ thể bị hot có thể gây tail cho một nhóm requests.

Quan hệ Little trong trạng thái ổn định:

\[
L = \lambda \times W
\]

Ở đây \(L\) là **số công việc trung bình đang trong hệ thống**, \(\lambda\) là thông lượng hoàn thành trung bình (đơn vị/giây) và \(W\) là **thời gian trung bình** trong hệ thống (giây). Ví dụ ổn định 200 requests/giây, mean latency 0,12 giây tương ứng khoảng **24 requests in-flight trung bình**. Không lấy p99 vào công thức này để suy chính xác concurrency.

Các tín hiệu queueing gồm:

- Queue depth hoặc pending requests tăng trước tail.
- Thời gian chờ connection pool/thread pool/worker tăng.
- Interface queue drops, policer hoặc bufferbloat khi tải bùng đột ngột.
- RTT tăng theo tải, không chỉ theo distance cố định.
- CPU run queue, GC pauses hoặc disk latency tăng.
- Sự chậm tập trung theo shard/backend/region hoặc đường ECMP.

**Không tăng buffer vô hạn** để làm mất drop counter: buffer quá lớn có thể giảm loss nhưng tăng queueing delay và làm p99 xấu hơn (*bufferbloat*). Cần đo trade-off latency/throughput/loss.

## 16. Mô hình đường đo end-to-end với nhiều điểm quan sát

~~~text
User / Synthetic Client
  [C1] DNS + TCP/TLS + Request Start/End
             |
         Internet / ISP
             |
  [C2] CDN / LB / API Gateway
       edge receive, upstream wait, response send
             |
  [C3] App / Service
       enqueue, handler, DB/cache/outbound RPC
             |
  [C4] Backend dependency
       pool wait, work, response
~~~

Với một request ID:

1. Ở **C1**, ghi **user-visible end-to-end latency**, các giai đoạn DNS/TCP/TLS/TTFB và IP kết nối.
2. Ở **C2**, ghi edge receive, routing selection, queue/upstream request, status và bytes.
3. Ở **C3**, ghi lúc handler nhận, queue/compute/wait, upstream spans và status.
4. Ở **C4**, ghi thời gian nhận request đến khi hoàn tất công việc.
5. Nếu cần one-way network delay giữa hai điểm, phải hiệu chỉnh clock offset/uncertainty; nếu không, dùng **duration trong cùng process**, request ID và PCAP sequence/ACK để tránh tạo latency âm giả.

**Client total, edge duration, backend duration không phải các số luôn cộng/trừ giản đơn**: buffering, streaming, retry, fan-out và clocks khác nhau có thể làm interval chồng lấp. Phải dùng trace timeline và thời điểm start/end có quy ước.

## 17. Prometheus histogram: đọc p99 mà không cộng percentile sai

Trong một hệ thống có instrumentation kiểu **Prometheus classic histogram**, giả sử metric của ứng dụng là:

~~~text
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="0.1"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="0.25"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="0.5"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="1"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="+Inf"}
http_request_duration_seconds_count{service="api",endpoint="/checkout"}
http_request_duration_seconds_sum{service="api",endpoint="/checkout"}
~~~

Các dòng trên là **tên metric minh họa**, không phải dữ liệu thực hay convention bắt buộc. Với classic histogram, count trong bucket là **cumulative counter**, tăng theo số observation ≤ upper bound. Trong PromQL, ước lượng p99 trên 5 phút theo endpoint:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, endpoint) (
    rate(http_request_duration_seconds_bucket{service="api"}[5m])
  )
)
~~~

**Vì sao phải giữ nhãn le?** Vì thuật toán cần biết các upper bounds của buckets. Với classic histogram, cộng bucket counters theo các instance qua **rate** rồi mới dùng histogram_quantile; **không lấy p99 từng instance rồi tính trung bình p99**. Nếu metric dùng **Prometheus native histogram**, biểu thức và ngữ nghĩa dữ liệu đầu vào có thể khác; cần tuân hướng dẫn của kiểu metric/phiên bản đang dùng.

### So volume và p99 cạnh nhau

~~~promql
sum by (endpoint) (
  rate(http_request_duration_seconds_count{service="api"}[5m])
)
~~~

Đây là **requests/second** xấp xỉ, không phải số request tuyệt đối trong 5 phút. Để kiểm tra tỷ lệ request **không vượt 0,5 giây** trong một cửa sổ với histogram theo cấu hình đã ghi:

~~~promql
sum by (endpoint) (
  rate(http_request_duration_seconds_bucket{service="api",le="0.5"}[5m])
)
/
sum by (endpoint) (
  rate(http_request_duration_seconds_count{service="api"}[5m])
)
~~~

Lưu ý: phép đo này **chỉ nói về observations mà metric ghi**, không tự tính request thất bại bị bỏ qua, và ngưỡng đúng khi bucket le="0.5" thực sự tồn tại. Nếu count gần 0, phải xử lý denominator bằng cách hiển thị “không đủ mẫu” thay vì vẽ tỷ lệ vô nghĩa. Thêm nhãn cohort ở cả tử/mẫu khi cần, nhưng tránh high-cardinality labels như raw user ID.

### Histogram và summary khác nhau

- **Classic histogram:** bucket counters có thể được tổng hợp qua instance sau khi áp rate/increase; quantile được ước lượng từ buckets, phụ thuộc bucket boundaries.
- **Client summary/quantile:** một số thư viện tính p99 tại instance; quantile summaries **không thể tổng hợp chính xác** bằng cách lấy trung bình p99 các instance. Count/sum của summary có thể có cách dùng riêng, nhưng quantile không merge như histogram.
- **Native histogram/other sketches:** có quy tắc aggregation và error bounds riêng; không mặc định cú pháp dành cho classic histogram áp được cho mọi backend.

Kiểm tra **đơn vị**: tên kết thúc bằng seconds thường đo giây, dashboard hiển thị milliseconds cần nhân 1.000 ở phần trình bày hoặc phép biến đổi rõ ràng. Nhầm giây và mili giây có thể khiến một p99 0,8 s bị báo là 0,8 ms.

## 18. Phân nhóm tail để tránh trộn nhiều loại request

Một p99 toàn hệ thống đôi khi chỉ là hỗn hợp của nhiều cơ chế. Nên phân tích theo các **cohort ít nhưng có ý nghĩa**:

| Nhóm phân tích | Vì sao có ích | Dễ gây nhầm nếu làm sai |
| --- | --- | --- |
| Endpoint/method | /health khác /checkout hoặc /report | Trộn request nhẹ và nặng |
| Region/AZ/ISP | Tách đường WAN, route, cloud zone | Một vùng ít sample làm p99 nhiễu |
| IPv4 vs IPv6 | Route/DNS/PMTU/firewall khác | Cùng hostname nhưng IP/edge khác |
| Protocol | HTTP/1.1, HTTP/2, HTTP/3, gRPC | TCP metrics không áp dụng trực tiếp QUIC |
| Success/error/timeout | Tránh bỏ request thất bại khỏi tail | Chỉ tính success sẽ làm KPI quá đẹp |
| New vs reused connection | DNS/TCP/TLS chỉ xảy ra ở connection mới | TTFB khác do connection pooling |
| Response size | Transfer body lớn có tổng thời gian dài hơn | Gán byte throughput thành server processing |
| Client/device type | Mobile/Wi-Fi khác datacenter | Sampling và timezone khác |
| Deployment version | Biến động sau release/route change | Cùng lúc traffic mix đổi |
| Backend/shard/route | Lộ hot shard, ECMP hay node xấu | Label quá chi tiết làm metric cardinality nổ |

**Đừng phân nhóm theo độ trễ rồi kết luận nguyên nhân là nhóm đó chậm**. Ví dụ nhãn “slow=true” chỉ đánh dấu kết quả, không phải yếu tố gây chậm. Cần các thuộc tính **có trước request**: source region, interface, backend selected, protocol, endpoint và route.

### Tránh Simpson's paradox và thay đổi traffic mix

Giả sử sau triển khai, tỷ trọng traffic chuyển từ /health nhanh sang /report nặng. p95 tổng tăng nhưng **p95 của từng endpoint vẫn không thay đổi**. Vậy chưa chứng minh bản phát hành làm chậm ứng dụng. Ngược lại, một endpoint chậm nghiêm trọng có thể bị trộn vào volume của endpoint khác và biến mất trên biểu đồ tổng.

Luôn xem **request volume + phân bố + tỷ trọng traffic** cạnh nhau trước khi quy thay đổi latency cho bản build, ISP hoặc firewall.

## 19. Tìm request thật nằm trong tail bằng log và trace

Một cách điều tra hiệu quả là bắt đầu từ **request vượt ngưỡng** thay vì chọn một request ngẫu nhiên:

~~~text
request_id: req-04325
client_region: ap-southeast-1
source_ip: 192.0.2.25
resolved_ip: 203.0.113.80
protocol: HTTP/2 over TLS/TCP
http_method: POST
endpoint: /checkout
status: 200
total_ms: 3150
dns_ms: 8
tcp_connect_ms: 45
tls_ms: 55
ttfb_ms: 3040
response_body_ms: 110
edge_request_id: edge-032
backend_request_id: svc-044
~~~

**Đây là dữ liệu giả định** và từng duration cần định nghĩa rõ: một trace có thể dùng các pha chồng lấp hoặc đo start-to-end, không tự cộng dns+tcp+tls+ttfb+body để bằng total khi **ttfb là mốc lũy kế**.

Hướng phân tích:

1. Tìm các request IDs có total latency vượt SLO threshold hoặc top outliers trong cùng cohort.
2. So các request nhanh và chậm **cùng endpoint, source region, protocol, status, response size**.
3. Đọc client DNS/connect/TLS/TTFB/transfer timing.
4. Nối edge access logs và backend tracing spans bằng request/trace ID.
5. Xác định **critical path**, queue wait, lock, DB, outbound RPC và retries.
6. Nếu nghi network, đối chiếu TCP RTT/retrans, route/NAT, interface counters và PCAP ở hai đầu gần cửa sổ đó.
7. Ghi **nguyên nhân trực tiếp** và những bằng chứng còn thiếu trước khi nêu root cause.

**Trace sampling có thể thiên lệch.** Head-based sampling có thể bỏ sót các request hiếm chậm; tail-based sampling thường giữ được slow/error traces hơn nhưng phải thiết kế buffer, memory và chi phí thu thập. Một dashboard toàn bộ metrics và một tập trace chỉ gồm request chậm **không dùng cùng denominator**; không tính p99 chung từ trace đã chọn riêng tail.

## 20. Đối chiếu packet capture với nhóm request chậm

Khi trace gợi ý network, chọn một **flow cụ thể được cấp quyền**. Ví dụ trong lab:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 128 -c 300 \
  -w /secure/incident/tail-latency-client.pcap \
  'tcp and host 203.0.113.80 and port 443'
~~~

Trên server, nếu không có NAT và đã được cấp quyền:

~~~bash
sudo tcpdump -i ens192 -nn -tttt -s 128 -c 300 \
  -w /secure/incident/tail-latency-server.pcap \
  'tcp and host 192.0.2.25 and port 443'
~~~

Đường dẫn và interface chỉ minh họa, cần chuẩn bị storage/permission trước; **-s 128** có thể cắt payload và một số headers/tùy chọn. Nếu có SNAT hoặc L7 proxy, filter phải theo **tuple sau NAT** hoặc từng session đã terminate. Không tự bắt mọi packet của hàng nghìn người dùng để nghiên cứu một request.

### TCP fields hỗ trợ phân loại chậm

~~~text
tcp.flags.syn
tcp.flags.reset
tcp.seq
tcp.ack
tcp.len
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.options.mss_val
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

**Các tcp.analysis flags là suy luận của Wireshark**, không phải cờ TCP trên dây. Đối chiếu **SEQ/ACK/SACK ở cả hai phía** để phân biệt data loss, ACK loss, packet reordering và capture miss. Nếu TCP đã established, request được server nhận đủ rồi backend chờ 2 giây, đừng quy p99 cho WAN chỉ vì client tổng chờ 2 giây.

### Timestamp hai đầu không tự đồng bộ

Nếu muốn đo one-way latency, phải biết clock offset, uncertainty và timestamp source của hai PCAP. Khi thiếu điều kiện, vẫn có thể so packet **có/không có**, raw sequence/ACK và relative timing trong cùng host. Một chênh 2 ms giữa hai file có clock lệch ±10 ms không có ý nghĩa one-way chính xác.

## 21. Các lệnh đọc mạng trên Linux và Windows để loại trừ nút cổ chai

Linux trên host phù hợp:

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
ip -s link show
ss -s
ss -tin '( dst 203.0.113.80 and dport = :443 )'
nstat -az
tc -s qdisc show dev eth0
~~~

**ss** có thể hiển thị RTT, RTO, cwnd, retrans, MSS và pacing tùy kernel/socket. **nstat** là counter host tổng hợp; **tc -s qdisc** cho queue/drop theo interface có qdisc phù hợp, nhưng không chứng minh packet của request cụ thể bị drop. Lấy hai snapshot theo thời điểm, ghi interface và phép đo đối chứng. Tên eth0 là placeholder.

Windows PowerShell:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Established |
  Where-Object { $_.RemotePort -eq 443 }
Get-NetAdapterStatistics
netstat -s -p tcp
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
~~~

Lệnh Get-NetTCPConnection có thể xuất nhiều dữ liệu trên máy tải cao; thêm filter theo remote address/process và quyền thích hợp. **Test-NetConnection chỉ xác minh TCP connect tại thời điểm thử**, không đo phân bố HTTP total, TLS trust hay xử lý backend.

### Công cụ chủ động và giới hạn

- **ping**: RTT ICMP, loss rate của ICMP samples, không đại diện mọi packet ứng dụng.
- **traceroute/mtr/pathping**: hỗ trợ suy đường đi nhưng hop có thể rate-limit ICMP; dấu sao không tự là drop của forwarding plane.
- **iperf3**: đo throughput trong điều kiện thử, không phải tự động đo p99 của HTTP; tạo tải đáng kể, chỉ dùng giữa endpoints được phép và có giới hạn rate/duration.
- **curl**: kiểm tra đúng request tầng HTTP/TLS; một vài samples không đủ tính high percentile.
- **PCAP Wireshark/tshark**: flow-level evidence, cần hiểu filter/offload/capture drops.
- **App tracing/APM**: request-level critical path, cần định nghĩa instrumentation và sampling.

Không dùng một công cụ thay toàn bộ các lớp, và không chạy stress test trong lúc incident nếu điều đó có thể làm tail latency xấu hơn.

## 22. Phân biệt throughput, bandwidth và latency distribution

**Bandwidth/capacity** là khả năng truyền theo lý thuyết hoặc cấu hình; **throughput** là dữ liệu thực đã chuyển qua trong khoảng đo; **latency** là thời gian một thao tác; **jitter/tail** mô tả biến thiên hoặc các trường hợp chậm. Mạng có throughput cao **vẫn có p99 rất xấu** do queueing, retransmissions hoặc flow control. Mạng có throughput thấp **không đồng nghĩa** WAN nghẽn nếu ứng dụng không phát đủ data hoặc receiver Window=0.

| Quan sát | Chưa đủ để suy | Nên kiểm tra |
| --- | --- | --- |
| Link utilization trung bình 30% | Không có microburst | Interface queues/policers, time granularity |
| TCP throughput thấp | Link yếu | rwnd/cwnd, app-limited, SACK, RTT |
| ICMP RTT thấp | HTTP p99 thấp | DNS/TLS/TTFB/HTTP transfer |
| TCP connect p99 ổn | Mọi phần mạng tốt | Loss sau handshake, PMTU, return path |
| TTFB p99 tăng | WAN tăng RTT | Proxy/backend queue/processing spans |
| HTTP 200 nhanh cho request mẫu | Không có timeout | Error/timeout count, tail requests |

**Percentile latency và throughput phải đo dưới tải tương đương**. Nếu tăng băng thông đồng thời số người dùng gấp đôi, biểu đồ trước/sau không phải đối chứng thuần của thay đổi bandwidth.

## 23. Đọc tail theo thời gian: spike, plateau và phân bố hai đỉnh

Một histogram hoặc time-series percentile có thể gợi ý loại hiện tượng:

| Hình dạng | Ví dụ cơ chế có thể | Cần bằng chứng gì? |
| --- | --- | --- |
| Một spike 10 giây rồi hồi | GC pause, HA failover, network flap | Change/event logs và request timestamps |
| p99 cao theo giờ cao điểm | Queue saturation, congestion, hot shard | Load vs queue depth vs drops/RTT |
| p99 cao đều, p50 bình thường | Nhóm nhỏ backend/ISP/route xấu | Cohort breakdown, route/trace |
| Hai đỉnh 100 ms và 3 s | Retry timeout hoặc nhóm backend khác | Attempts/log, DNS/edge/backend mapping |
| Mọi percentile tăng cùng lúc | Thay đổi global path hoặc app baseline | DNS/TCP/TLS vs compute và release |
| p99 tăng nhưng N giảm mạnh | Lượng mẫu nhỏ, lỗi/timeout bị lọc | Count, error denominator, sampling |
| Chậm ngay sau scale-out | Cold connections, cache warm-up, TLS handshakes | Connection reuse, deployment logs |

**Đây là giả thuyết**, không phải bản đồ “nhìn chart là biết nguyên nhân”. Hai cơ chế có thể tạo biểu đồ tương tự; phải tìm flow/trace trong tail và so với nhóm nhanh.

## 24. Tình huống A — Trung bình ổn nhưng p99.9 cho thấy 3 giây

**Bối cảnh giả định:** trong 10.000 request, 9.800 request mất 100 ms, 150 request mất 250 ms và 50 request mất 3.000 ms. Dashboard chỉ hiển thị mean khoảng 116,75 ms.

**Quan sát:** p50/p95=100 ms, p99=250 ms, p99.9=3 s. Nếu SLO của người dùng yêu cầu tất cả thao tác interactive dưới 1 s, nhóm 50 request thực sự có ảnh hưởng. **Nhưng** không được kết luận ngay do network packet loss.

**Cách điều tra:** lấy 50 request IDs, so cohort/source/endpoint/deployment/size, đọc DNS/connect/TLS/TTFB/total, trace backend, retries và PCAP nếu nghi mạng. Đối chứng với request 100 ms cùng endpoint để tìm yếu tố khác.

## 25. Tình huống B — Một ISP có TCP connect tail cao

**Bối cảnh giả định:** đa số người dùng có TCP connect p99=60 ms. Nhóm khách hàng đi qua một ISP có connect p99=1.800 ms, nhiều SYN retransmission, trong khi DNS và server processing bình thường.

~~~text
Client cohort ISP-X:
  DNS p99 ~12 ms
  TCP connect p99 ~1800 ms
  TLS sau connect ~65 ms
  Proxy/backend processing ổn định
  SYN retries tăng ở phiên chậm
Server capture:
  Một phần SYN đến muộn hoặc không thấy tại điểm C2
~~~

**Giả thuyết:** network path, policy, route/return path hoặc capture fidelity ảnh hưởng kết nối của ISP-X. Cần xác minh route/asymmetry, NAT, firewall logs, TCP SYN/SYN-ACK ở hai đầu và counters, rồi mới quy hop. Không dùng mean RTT toàn mạng để bác bỏ vấn đề tại ISP cụ thể.

## 26. Tình huống C — TTFB tail do backend queue, không phải WAN

**Bối cảnh giả định:** client total p99 tăng từ 450 ms lên 3 s; DNS/TCP/TLS distributions giữ ổn định, nhưng TTFB tăng. Proxy trace cho thấy upstream queue 2,3 s; backend thread pool gần đầy.

**Bằng chứng trực tiếp:** request IDs chậm đều có queue wait cao trước khi backend xử lý; TCP không có retransmission/timeout phù hợp. **Ưu tiên queue/backpressure ở ứng dụng**, không nâng băng thông WAN dựa trên p99 HTTP tăng.

**Root cause vẫn cần kiểm tra:** release giảm worker concurrency, pool size sai, DB chậm hoặc request mix thay đổi. Quan sát queue wait không tự xác nhận nguyên nhân gốc của queue.

## 27. Tình huống D — Hai đỉnh 100 ms và 3 s do retry

**Bối cảnh giả định:** 95% logical operations thành công 100 ms; 5% mất 3 s và sau đó thành công rất nhanh. Server histogram chỉ ghi các attempts thành công 100 ms.

**Phép đo:** client trace cho thấy attempt đầu chạm 2 s timeout, backoff và attempt sau thành công; tần suất timeout tăng sau thay đổi firewall/NAT.

**Kết luận:** user-visible tail bị chi phối bởi **retries/deadline**, không phải server handler mất 3 s. Cần tìm vì sao first attempt timeout (DNS/TCP/TLS/response) bằng logs, socket error, packet capture và network counters. Tăng timeout toàn cục chỉ có thể làm user wait dài hơn nếu không sửa lỗi đầu.

## 28. Tình huống E — p99 tổng che một AZ hoặc backend xấu

**Bối cảnh giả định:** region có tám backend; một node có p99=4 s, bảy node còn lại p99=180 ms. Node chậm chỉ nhận 3% traffic.

**Đánh giá:** p99 toàn dịch vụ có thể không phản ánh rõ ảnh hưởng node ấy, tùy mixture; cần group theo **backend instance/shard** cùng request volume và health status, rồi dùng trace để biết queue/CPU/disk/GC hoặc path đến node.

**Không kết luận** “node chậm vì mạng” chỉ từ một IP backend. Nếu TCP connect và transfer ổn nhưng handler p99=4 s, điều tra app. Nếu connect tới node đó chậm và retransmission cao, kiểm tra đường mạng và host network stack. Tránh nhãn per-request ID trong Prometheus để không làm nổ cardinality.

## 29. Tình huống F — Link trung bình rảnh nhưng microburst làm p99 tăng

**Bối cảnh giả định:** giao diện WAN có throughput trung bình 40% capacity mỗi phút. Khi batch gửi dữ liệu, p99 TCP transfer tăng mạnh, RTT tăng và queue-drop counters xuất hiện trong các đợt ngắn.

**Giải thích:** đường có thể nghẽn trong **microbursts** mà metric trung bình theo phút che khuất. Một số packet bị drop, TCP sender retransmit và giảm cwnd; request rơi đúng đợt burst bị chậm hơn nhiều. Nâng buffer có thể giảm drop nhưng gây **bufferbloat** làm đuôi latency tệ hơn.

**Cần đo:** time resolution của counters, qdisc drops/backlog, TCP RTT/SACK/retrans trong đúng flow, traffic batch và shaping/policer. Nếu không có sensor đủ mịn, báo “nghi microburst” thay vì khẳng định đã thấy packet mất ở queue cụ thể.

## 30. Tình huống G — Download lớn bị Zero Window tại client

**Bối cảnh giả định:** HTTP download có TCP connect và TTFB nhỏ; tổng thời gian phản hồi p99 tăng từ 0,5 s lên 8 s, chỉ với response body lớn.

~~~text
Server phát data cho client theo TCP
Client quảng bá Window giảm dần rồi Window=0
Server gửi Zero Window Probes, chờ Window Update
Client process ghi file chậm, Recv-Q tăng
Sau Window Update, server gửi tiếp
~~~

**Cơ chế trực tiếp:** TCP receive-side flow control ở client. Không quy network congestion chỉ vì throughput bằng 0 vài giây. **Nguyên nhân gốc** có thể là client disk, CPU, app chưa đọc socket hoặc proxy đang buffer; cần process/host metrics trước khi chỉnh receive buffer. Nếu có retransmissions, đánh giá thứ tự so với Zero Window.

## 31. Tình huống H — Path MTU black hole làm request lớn treo

**Bối cảnh giả định:** TCP handshake thành công, request nhỏ hoàn tất 100 ms; response lớn thỉnh thoảng timeout 10 s qua VPN. Router có egress MTU thấp hơn packet IPv4 DF server cố phát.

**Đối chiếu:**

~~~text
Server: TCP data byte range X được phát và retransmit
Router: oversize DF packet drop, ICMP Type 3 Code 4 được tạo
Firewall: ICMP Fragmentation Needed bị lọc trên đường về sender
Client: không nhận byte range X
HTTP: request timeout hoặc download kéo dài
~~~

**Kết luận khi có đủ capture/counters:** cơ chế PMTUD black hole; p99 chịu ảnh hưởng bởi response sizes và đường VPN. HTTP body lớn **không biến thành một IP packet lớn nguyên khối**: TCP segmentation và tunnel overhead quyết định vấn đề. Không tắt DF hay giảm MTU mọi interface khi chưa có thiết kế/rollback. Với IPv6 theo dõi **ICMPv6 Packet Too Big Type 2**.

## 32. Tình huống I — Percentile đẹp vì timeout bị loại khỏi mẫu

**Bối cảnh giả định:** sau sự cố DNS, 2% yêu cầu client timeout. Server chỉ ghi histogram khi request **đã đến và trả HTTP 200**; p99 server giảm từ 200 ms xuống 120 ms. Báo cáo sai: “dịch vụ nhanh hơn sau sự cố”.

**Tại sao sai:** request không tới server vì DNS/TCP error nằm ngoài server-side histogram. Denominator bị thu hẹp và thiên lệch về request thành công. Cần client/edge metrics ghi **attempts, outcomes, deadlines, errors và logical operation latency**; báo p99 success cùng error/timeout rate, tính SLO từ các request đủ điều kiện.

**Không tự gán latency 10 giây cho mọi request chưa có kết quả** nếu deadline khác nhau. Ghi timeout threshold thực và cách xử lý dữ liệu censored, không ẩn lỗi hoặc bịa latency chưa quan sát.

## 33. Tình huống J — HTTP/2 fan-out có một span rất chậm

**Bối cảnh giả định:** một RPC gọi 20 downstream services rồi đợi tất cả; dùng HTTP/2 multiplexing. Một downstream có pool wait 1,8 s, toàn bộ request cha mất 2,2 s dù 19 services khác chỉ 50–100 ms.

**Hướng điều tra:** trace cho thấy span nằm trên **critical path**, không phải tổng các durations song song. Kiểm tra downstream queue/stream limits, HTTP/2 flow control, gRPC status/deadline, TLS connection reuse và retries. Nếu TCP rwnd dương và RTT bình thường, chưa có căn cứ quy network congestion.

**Phân biệt:** gRPC DEADLINE_EXCEEDED là kết quả deadline ở tầng RPC; phải biết RPC chờ network, queue, backend hay retry. **HTTP/2 WINDOW_UPDATE** không đồng nhất TCP Window Update.

## 34. Sai lầm thường gặp khi đọc p99 và độ trễ mạng

| Nhận định vội | Cách kiểm tra đúng |
| --- | --- |
| “Mean ổn nên người dùng không bị chậm.” | Xem histogram, p99/p99.9, slow-count và lỗi |
| “p99=500 ms nghĩa là tất cả request ≤500 ms.” | Còn khoảng 1% phía trên theo định nghĩa dữ liệu |
| “p99 cao chắc do WAN.” | Tách DNS/TCP/TLS/TTFB/body, trace và route |
| “Lấy trung bình p99 từng node là p99 toàn hệ thống.” | Merge histogram/raw observations đúng cách |
| “p99(total) − p99(TCP) = p99(app).” | So cùng request, percentile không cộng/trừ tuyến tính |
| “Một p99 trên 30 request đủ để kết luận regression.” | Báo N, confidence, cohort và chu kỳ |
| “Timeout bị bỏ khỏi metric không sao.” | Đưa error/deadline vào denominator theo SLI |
| “p99 server thành công đại diện trải nghiệm người dùng.” | Thêm failed attempts và logical operations |
| “ICMP RTT tốt chứng minh HTTP p99 tốt.” | Đo protocol/path/endpoint ứng dụng thực |
| “Link utilization 40% nghĩa là không nghẽn.” | Xem microbursts, queue/drop/policer và độ phân giải counters |
| “Một TCP retransmission là packet mất tại router A.” | So captures hai đầu, SACK/ACK và capture fidelity |
| “p99 tổng thấp nên mọi region tốt.” | Tách region, IPv4/IPv6, ISP, backend và volume |
| “Một curl thành công chứng minh p99.” | Cần nhiều samples, tải/cửa sổ và outcome đầy đủ |
| “Bucket 1 s cho p99 chính xác đến 1 ms.” | Quantile chỉ ước lượng trong buckets |
| “Hai PCAP dùng NTP nên so timestamp chính xác.” | Kiểm tra clock offset/uncertainty và timestamp source |
| “Tăng bandwidth hoặc buffer luôn giảm p99.” | Kiểm tra queueing, rwnd, congestion và SLO |
| “Dùng slow traces rồi tính tỷ lệ request chậm.” | Tail-based sampling không giữ nguyên denominator |

## 35. Quy trình chẩn đoán tail latency có thể lặp lại

~~~mermaid
flowchart TD
    A["Người dùng báo thỉnh thoảng chậm"] --> B["Định nghĩa latency SLI và error/deadline"]
    B --> C["Đo N, histogram, p50/p95/p99/p99.9"]
    C --> D{"Tail tập trung ở cohort nào?"}
    D -->|"Endpoint/ISP/backend"| E["So traffic mix và cohort đối chứng"]
    D -->|"Chưa rõ"| F["Xem slow requests và missing samples"]
    E --> G["Gắn request IDs với DNS/TCP/TLS/TTFB/body"]
    F --> G
    G --> H{"Giai đoạn chậm chủ yếu ở đâu?"}
    H -->|"DNS/connect/transfer"| I["Capture, route, TCP/ICMP, queue/drops"]
    H -->|"TTFB/server wait"| J["Proxy queue, app spans, DB, retries"]
    H -->|"Nhiều pha"| K["Tách fan-out, retry và deadline"]
    I --> L["Đối chiếu cùng request/flow qua nhiều điểm"]
    J --> L
    K --> L
    L --> M["Kết luận đúng cơ chế và mức bằng chứng"]
    M --> N["Mitigation được duyệt, rollback, đo SLO/tail"]
~~~

Checklist theo thứ tự:

1. **Định nghĩa trải nghiệm:** client, thao tác, stage start/end, lỗi/timeout/retry, đơn vị và time window.
2. **Ghi phân bố:** histogram hoặc raw samples, p50/p95/p99/p99.9, N, slow threshold và outlier count.
3. **Khoanh nhóm:** endpoint, region/ISP, IPv4/IPv6, thiết bị, response size, protocol, backend, outcome.
4. **Tìm request chậm:** request ID/trace ID, source/destination, time, retry count, bytes, connection reuse.
5. **Tách stage timing:** DNS, TCP, TLS, upload, TTFB, proxy/backend queue/compute, download; không cộng sai mốc lũy kế.
6. **Đọc network evidence:** RTT, retrans/SACK, zero window, PMTU ICMP, queue/policer/interface drops, NAT/firewall và route.
7. **Đọc app evidence:** proxy upstream wait, CPU/GC/disk, pools, DB lock, cache, RPC fan-out và deadline.
8. **Đối chiếu hai đầu khi nghi loss:** PCAP đúng 5-tuple/NAT, capture drops, clock uncertainty, TCP SEQ/ACK.
9. **Phân biệt tương quan và nguyên nhân:** spike cùng giờ chưa xác nhận một metric là nguyên nhân; tìm phép thử bác bỏ.
10. **Mitigation đúng điểm:** thay đổi tối thiểu có owner, impact assessment, phê duyệt và rollback.
11. **Nghiệm thu:** đúng cohort, protocol và tải tương đương; so distribution, bad-request count, errors và SLO.

### Bảng chọn phép đo tiếp

| Phát hiện | Giả thuyết ưu tiên | Bằng chứng tiếp |
| --- | --- | --- |
| DNS p99 cao; connect sau resolve ổn | Resolver/cache/DNS path | Query logs, retrans, resolver latency, A/AAAA |
| TCP connect p99 cao; SYN retries | Route/firewall/NAT/return path | SYN/SYN-ACK captures, session logs |
| TLS p99 cao; TCP stable | Handshake RTT/crypto/cert/mTLS | TLS logs, SNI, cert, packet/CPU |
| TTFB p99 cao; network phases ổn | Proxy/backend queue, DB, upstream retries | Trace spans, pending/worker pool |
| Download tail; client Window=0 | Receiver backpressure | Socket Recv-Q, process/disk, TCP window updates |
| Body transfer tail; SACK gaps + drops | Loss/congestion | Two-end captures, qdisc/interface counters |
| Chỉ response lớn treo qua VPN | PMTU/ICMP filtering | PTB counters, tunnel overhead, TCP seq/ACK |
| Tail tăng khi request count giảm | Sampling/outcome bias | Client errors, server counts, deadlines |

## 36. Biện pháp can thiệp và tiêu chí nghiệm thu

| Cơ chế được xác minh | Biện pháp có thể phù hợp | Cần đo lại/giới hạn |
| --- | --- | --- |
| Proxy queue tăng | Pool, concurrency, backpressure/rate limit | p99 queue, throughput, errors/retries |
| Backend hot shard/lock | Phân tán workload, tối ưu query/worker | Critical path, p99 theo shard |
| WAN congestion/queue drops | Route/QoS/capacity hoặc traffic smoothing | RTT, drops, loss và microbursts |
| PMTU black hole | Tunnel MTU, ICMP PTB, MSS clamp TCP khi thích hợp | TCP/UDP, IPv4/IPv6, hai chiều |
| Receiver Zero Window | App reader/disk/proxy backpressure; buffer tuning sau profiling | rwnd/Recv-Q, app SLO và RAM |
| DNS resolver chậm | Resolver capacity/cache/failover | DNS p99 theo resolver, timeout |
| Retry storm | Backoff/jitter, retry budget, deadlines | Logical operation latency và attempts |
| Connection churn | Keep-alive/HTTP2 pooling đúng thiết kế | Connect/TLS p99, SNAT capacity |
| Metric bỏ timeout | Sửa instrumentation và denominator | Bad-request rate/SLO đúng, không đẹp giả |

**Không chạy iperf3, stress tests, chỉnh qdisc, thay MTU/route/sysctl, tăng timeout toàn cục hoặc restart proxy chỉ để kiểm tra phỏng đoán.** Những thao tác này có thể làm mất bằng chứng hoặc tăng tác động tới người dùng. Trong incident production, ưu tiên lệnh chỉ đọc và probe có giới hạn.

Nghiệm thu phải xác nhận **trải nghiệm người dùng được cải thiện** trên đúng source/cohort, không chỉ p99 của metric nội bộ. Nếu tăng cache làm server p99 tốt nhưng client vẫn timeout do DNS, công việc chưa hoàn thành. So cùng tải/route, request size, outcome, deadline và SLO; ghi rollback.

## 37. Mẫu biên bản điều tra tail latency

~~~text
Incident ID, thời điểm, timezone và cửa sổ so sánh:
Người dùng/thao tác/endpoint, error/timeout/deadline:
Latency SLI start/end, đơn vị, nguồn metric và outcome:
Histogram buckets/quantile method, p50/p95/p99/p99.9:
Request N, RPS, request vượt SLO, error count:
Client region/ISP/device/IPv4-vs-IPv6/protocol/cohort:
DNS A/AAAA, source/destination thực, proxy/NAT/route:
Response/request size, connection reuse, HTTP version:
Client DNS/connect/TLS/TTFB/total timing:
Request ID/trace ID, logical operation ID, attempt IDs:
Retry/backoff/deadline, success/failure/cancel status:
Edge queue, app/DB/remote spans, critical path:
Sender/receiver TCP RTT, SACK/retrans, rwnd/cwnd:
Interface/qdisc drops, microbursts, PMTU ICMP, ACL/NAT logs:
PCAP hai đầu: filter, timestamps, clock offset, loss counters:
Traffic mix, buckets, sample counts, instrumentation gaps:
Phân bố theo endpoint, region, backend và thời gian:
Đối chứng request nhanh với request chậm cùng điều kiện:
Giả thuyết và phép thử bác bỏ:
Nguyên nhân trực tiếp; root cause nếu đã xác minh:
Mitigation được duyệt, rollback, owner:
Kết quả sau sửa: p99/tail count/SLO/errors cùng cohort:
Rủi ro còn lại và giám sát phòng ngừa:
~~~

### Ví dụ kết luận chưa đủ chứng cứ

> “Trong cửa sổ 10:00–10:05, p99 HTTP total của /checkout tăng từ 400 ms lên 2.500 ms, N=18.000, tỷ lệ timeout 0,6%. Chưa biết request chậm tập trung ở DNS, TCP, proxy hay backend; cần stage timings, request IDs và nhóm mạng/phiên bản. Chưa đủ bằng chứng quy độ trễ cho WAN.”

### Ví dụ kết luận khoanh vùng nhưng chưa xác nhận hop

> “Nhóm khách hàng ISP-X có TCP connect p99 tăng tới 1.800 ms từ 10:00–10:10, DNS p99 và backend processing ổn định. Request IDs chậm khớp SYN retransmissions tại client; server capture thiếu một số SYN, firewall có tổng drop counters tăng. Nghi gián đoạn đường TCP trước server, song cần kiểm tra filter/capture fidelity và matching rule theo flow trước khi định vị hop và kết luận root cause.”

## 38. Bài tự luyện và gợi ý đáp án

### Bài 1 — Mean che tail

Trong 10.000 request có 9.800 lần 100 ms, 150 lần 250 ms và 50 lần 3.000 ms. Mean và p99.9 nearest-rank bằng bao nhiêu?

**Gợi ý:** mean=(980.000+37.500+150.000)/10.000=**116,75 ms**; p99.9 ở vị trí 9.990 thuộc nhóm **3.000 ms**.

### Bài 2 — p99 không có nghĩa 100% tốt

p99=250 ms có bảo đảm mọi request dưới 250 ms không?

**Gợi ý:** không. Trong bộ dữ liệu trên còn 0,5% request ở 3.000 ms. p99 đánh dấu vị trí 99% theo quy ước đã dùng.

### Bài 3 — p99 từ ít sample

Một endpoint chỉ có 35 requests trong 5 phút, dashboard hiển thị p99=9 giây. Bạn báo điều gì?

**Gợi ý:** báo N=35, timeout/error count, raw tail samples, cửa sổ dài hơn và độ nhiễu; không so với p99 50.000 requests như thể độ tin cậy bằng nhau.

### Bài 4 — Histogram cumulative

Bucket ≤0,25 s chứa 9.950 requests và bucket ≤3 s chứa 10.000. Có bao nhiêu requests trong (0,25;3] s?

**Gợi ý:** **50**, vì cumulative buckets phải lấy hiệu, không cộng.

### Bài 5 — Trung bình p99 giữa hai máy

Instance A p99=100 ms với 10.000 requests; instance B p99=3 s với 100 requests. Có được lấy (100+3.000)/2 để ra p99 toàn hệ thống?

**Gợi ý:** không. Cần raw observations hoặc histogram merge theo bucket/weights đúng cách. Trung bình p99 không phải percentile của tổng phân bố.

### Bài 6 — Phân rã percentile

Dashboard báo p99(total)=2.000 ms, p99(TCP connect)=100 ms. Có thể nói p99(application)=1.900 ms không?

**Gợi ý:** không. Percentile không trừ tuyến tính; phải ghép các stage timings **của cùng request chậm**.

### Bài 7 — Curl time fields

curl báo dns=0.008, tcp=0.055, tls=0.110, ttfb=0.450, total=0.520 giây. Từ TLS xong đến first byte xấp xỉ bao lâu?

**Gợi ý:** 0,450−0,110=**0,340 giây** (340 ms), không phải chính xác 340 ms server processing vì còn upload, network và proxy.

### Bài 8 — Timeout bị bỏ qua

Client timeout 2% yêu cầu nhưng server chỉ histogram HTTP 200, p99 server tốt hơn trước. Hệ thống có thực sự nhanh hơn?

**Gợi ý:** chưa kết luận được. Server chỉ đo requests tới được và thành công; cần client end-to-end/error metrics và denominator đầy đủ.

### Bài 9 — Retry che trong attempts

Request logic retry sau 2 giây timeout, chờ 0,5 giây, rồi attempt cuối thành công 100 ms. Nếu server chỉ thấy 100 ms, người dùng đợi khoảng bao lâu?

**Gợi ý:** ít nhất khoảng **2,6 giây** theo giả định, chưa tính các pha khác. Ghi logical operation và attempts riêng.

### Bài 10 — Coordinated omission

Một load generator chỉ gửi request mới sau khi request cũ hoàn thành. Khi backend treo 5 giây, có rủi ro gì cho phép đo p99?

**Gợi ý:** số arrivals trong thời gian kẹt giảm; đo closed-loop có thể che trải nghiệm của arrivals độc lập. Ghi workload model, scheduling và dùng thử nghiệm open-loop có giới hạn nếu được phép.

### Bài 11 — ISP-specific tail

TCP connect p99 chỉ cao ở một ISP; backend handler time ổn định, SYN retries tăng. Bạn đo đâu trước?

**Gợi ý:** client↔edge/server SYN/SYN-ACK, DNS/route, NAT/firewall, return path và capture fidelity theo cohort ISP; chưa quy một router cụ thể.

### Bài 12 — Link utilization thấp

Link trung bình 40% nhưng p99 RTT/transfer tăng trong vài đợt batch, qdisc drops tăng. Có thể loại trừ nghẽn không?

**Gợi ý:** không. Microbursts/policer/queueing có thể làm tail dù trung bình thấp; cần counter theo độ phân giải phù hợp và flow evidence.

### Bài 13 — Zero Window

Download lâu, client quảng bá TCP Window=0, server ZeroWindowProbes; client disk writer chậm. Có phải WAN packet loss đã chứng minh?

**Gợi ý:** không. Cơ chế trực tiếp là receiver-side TCP flow control; kiểm tra app/disk/Recv-Q và xem có loss trước đó không.

### Bài 14 — Fan-out

Một request đợi 30 downstream calls độc lập, mỗi call có xác suất chậm 1%. Xác suất có ít nhất một call chậm xấp xỉ bao nhiêu?

**Gợi ý:** 1−0,99^30 ≈ **26%**. Trong hệ thống thật các calls có thể tương quan; đây là mô hình minh họa.

### Bài 15 — p99 TTFB tăng

p99 TTFB tăng 2 giây nhưng p99 DNS/connect/TLS không đổi. Có thể kết luận DB chậm không?

**Gợi ý:** chưa. Ưu tiên xem proxy queue, backend spans, app processing, upload và first-byte return. Chỉ quy DB khi có trace/log chứng minh.

### Bài 16 — Prometheus histogram

Vì sao classic histogram_quantile theo endpoint phải giữ nhãn le và chạy sau aggregation bucket rates?

**Gợi ý:** le định danh upper bound các cumulative buckets, cho phép ước lượng quantile từ phân bố hợp nhất; trung bình p99 từng instance không tái tạo phân bố.

### Bài 17 — SLO với lỗi

SLO yêu cầu 99% request thành công trong ≤500 ms. Có 10.000 requests, 50 request thành công nhưng mất 3 s và 100 request timeout. Tỷ lệ request tốt?

**Gợi ý:** nếu còn 9.850 request thành công ≤500 ms, tỷ lệ tốt=**98,5%**, không đạt 99%. Không bỏ 100 timeouts khỏi mẫu.

### Bài 18 — Critical path

Một request cha chạy ba spans song song 100, 120 và 2.000 ms. Có phải tổng thời gian chờ tối thiểu do ba spans là 2.220 ms?

**Gợi ý:** không. Nếu bắt đầu đồng thời và đợi tất cả, thời gian chủ yếu bị span chậm nhất 2.000 ms quyết định, cộng overhead/queue khác; phải xem trace timeline.

## Ghi nhớ

**Đánh giá hiệu năng mạng bằng một giá trị trung bình là không đủ:** phải định nghĩa rõ phép đo, xem **phân bố, p50/p95/p99/p99.9, số mẫu, lỗi, timeout và request vượt ngưỡng SLO**. Percentile không cộng/trừ tuyến tính, không lấy trung bình p99 giữa instance, và histogram chỉ cho ước lượng theo buckets. Để giải thích **tail latency**, hãy truy tới **request/flow cụ thể**, phân nhóm endpoint/region/protocol/ISP/backend, đối chiếu DNS–TCP–TLS–TTFB–total với proxy/backend trace, packet capture, TCP SEQ/ACK, RTT/retrans, queue/drop counters và retries. Phân biệt **network loss/congestion, PMTU, receiver zero window, queueing, backend processing và measurement bias** trước khi thay đổi cấu hình. Chỉ triển khai khắc phục có phê duyệt, rollback, rồi nghiệm thu bằng **phân bố độ trễ end-to-end và trải nghiệm người dùng thực** trên đúng nhóm từng bị ảnh hưởng.
