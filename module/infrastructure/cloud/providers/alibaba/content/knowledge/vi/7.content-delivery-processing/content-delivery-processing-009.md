# Theo dõi cache hit ratio, origin traffic và chi phí CDN

Một website thương mại điện tử có thể phân phối hàng triệu ảnh sản phẩm, tệp JavaScript/CSS hoặc bộ cài ứng dụng mỗi ngày. Nếu từng request đều đến máy chủ gốc (**origin**) chạy trên ECS, OSS hoặc một hệ thống khác, máy chủ dễ quá tải, người dùng ở xa gặp độ trễ cao và chi phí truyền dữ liệu tăng. **Alibaba Cloud CDN (Content Delivery Network)** đặt các bản sao nội dung tại những **Point of Presence (POP)** gần người dùng để giảm số lần truy vấn origin. Tuy nhiên, việc bật CDN chỉ tạo ra cơ chế cache; hiệu quả thực tế cần được đo bằng các chỉ số **cache hit ratio**, **origin traffic**, HTTP error, latency và **hóa đơn của cả CDN lẫn origin**.

Bài học thuộc chương **Phân phối và xử lý nội dung** của module **CLOUD_PROVIDERS_ALIBABA**. Trong quá trình xây dựng, bảo mật, mở rộng và vận hành ứng dụng Alibaba Cloud — từ RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện — người học cần biết phân biệt hiệu năng phân phối nội dung với chi phí hạ tầng bên dưới. Tình huống xuyên suốt của bài là domain `static.example.com` phân phối ảnh sản phẩm từ một bucket OSS qua Alibaba Cloud CDN.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích luồng **client → L1 POP → L2 POP → origin** và sự khác nhau giữa cache hit, cache miss, cache refresh và prefetch.
2. Tính đúng **request hit ratio**, **byte hit ratio**; phân biệt hai tỷ lệ khi kích thước đối tượng khác nhau.
3. Đọc **Resource Monitoring** và **Real-time Monitoring** để theo dõi client traffic/bandwidth, back-to-origin traffic/bandwidth, QPS và mã HTTP.
4. Kiểm tra cache của một URL bằng `curl`, `X-Cache` và `Age`; phân biệt MISS tại L1 với truy cập origin thực sự.
5. Phân tích nguyên nhân origin traffic tăng: TTL ngắn, origin `Cache-Control`, cache key bị phân mảnh, query parameters, URL mới, purge/prefetch hoặc tải file theo `Range`.
6. Phân biệt **phí CDN outbound** với **phí origin egress**, đặc biệt khi OSS làm origin, đồng thời lập dự toán có tính phí HTTPS requests, logs và các tính năng bổ sung.
7. Xây dựng dashboard, ngưỡng cảnh báo, quy trình khắc phục và phép thử trước/sau tối ưu mà không làm cache dữ liệu riêng tư.

## 2. CDN thực sự truyền dữ liệu theo những chặng nào?

Alibaba Cloud CDN có hệ thống POP phân tầng:

- **L1 POP** nằm gần người dùng và phục vụ request trực tiếp.
- **L2 POP** đóng vai trò lớp cache trung gian; khi L1 không có nội dung, một số đường đi sẽ thử tìm tại L2.
- **Origin** là nguồn dữ liệu cuối cùng: bucket **OSS**, máy chủ **ECS/Nginx**, dịch vụ tại IDC hoặc một origin type khác được hỗ trợ.

~~~mermaid
flowchart LR
    U["Người dùng / Client"] -->|"1. Request HTTPS"| L1["CDN L1 POP"]
    L1 -->|"Nếu L1 MISS"| L2["CDN L2 POP"]
    L2 -->|"Nếu L2 MISS"| O["Origin OSS / ECS"]
    O -->|"Origin response / egress"| L2
    L2 -->|"Đưa nội dung về L1"| L1
    L1 -->|"2. Client delivery / CDN outbound"| U
    L1 -. "Cache HIT: trả trực tiếp" .-> U
    L1 -. "Monitoring / access logs" .-> M["CDN Console / SLS"]
    O -. "Origin metrics / bill" .-> B["OSS/ECS/IDC monitoring & billing"]
~~~

Sơ đồ là luồng logic: trong mỗi lượt truy cập cụ thể, POP có thể lấy nội dung trực tiếp từ cache, lớp POP trung gian hoặc origin theo chính sách và tính năng được bật.

### Ba trường hợp và ý nghĩa chi phí

| Trường hợp | Diễn biến | Dữ liệu tới user | Origin có gửi payload? |
|---|---|---|---|
| **L1 HIT** | L1 có object còn hiệu lực | L1 → client | Thông thường không |
| **L1 MISS, L2 HIT** | L1 thiếu object, L2 đã cache | L2 → L1 → client | Không cần lấy lại object từ origin |
| **L1 và L2 đều MISS** | POP phải gọi origin | Origin → POP → client | Có, phát sinh origin traffic |

Điểm cần nhớ: **`X-Cache: MISS` ở client thường mô tả cache L1; không đủ để chứng minh yêu cầu đã về origin**. Alibaba Cloud nêu rằng hit ratio hiển thị trên CDN Console phản ánh lớp L1, trong khi L1 MISS có thể HIT tại L2. Để khẳng định origin tải bao nhiêu, phải dùng **Back-to-origin Data Transfer/Bandwidth** hoặc telemetry của origin.

### Client traffic và origin traffic

**Client outbound traffic** (cũng gọi *CDN outbound*) là lưu lượng POP gửi về người dùng. Đây là cơ sở tính phí chính trong gói CDN kiểu **pay-by-data-transfer**.

**Back-to-origin traffic** là lượng dữ liệu **origin gửi tới CDN POP** khi POP cần lấy nội dung mới. Nó là chỉ số quan trọng của tải origin và chi phí egress từ origin. Alibaba Cloud CDN **không tính phí riêng cho lưu lượng origin-fetch**; điều đó không có nghĩa nguồn dữ liệu miễn phí. Khi origin là OSS, OSS có thể thu phí **back-to-origin traffic**; nếu origin là ECS/IDC, mạng egress hoặc nhà cung cấp đường truyền có thể tính tiền.

## 3. Cache hit ratio có hai cách đo

Chỉ nhìn một con số “Hit Rate” là chưa đủ. Alibaba Cloud CDN công bố **byte hit ratio** và **request hit ratio**.

### 3.1. Request hit ratio: tỷ lệ request được cache đáp ứng

\[
H_{\text{request}} = \frac{R_{\text{hit}}}{R_{\text{total}}}\times 100\%
\]

Trong đó:

- `R_hit` là số request được ghi nhận **HIT** ở tầng cache theo cách đo của dịch vụ.
- `R_total` là tổng request thuộc phạm vi đo trong cùng khoảng thời gian.
- Mẫu số phải khác 0; khi không có request, nên hiển thị **N/A**, không tự coi hit ratio là 0%.

Ví dụ domain nhận **1.000.000 request**, trong đó **880.000 request HIT**:

\[
H_{\text{request}}=\frac{880\,000}{1\,000\,000}\times100\%=88\%
\]

Đây là chỉ số hữu ích để đánh giá **tần suất phải xử lý cache miss**. Nó không tự cho biết miss xảy ra với các file nhỏ hay lớn, cũng không bằng tỷ lệ request thực sự đến origin nếu L2 và các cơ chế coalescing/range fetch tham gia.

### 3.2. Byte hit ratio: tỷ lệ dữ liệu tiết kiệm khỏi origin

Theo cách tính của Alibaba Cloud CDN:

\[
H_{\text{byte}} =
\frac{B_{\text{edge-to-client}}-B_{\text{origin-to-POP}}}
{B_{\text{edge-to-client}}}\times 100\%
\]

Với:

- `B_edge-to-client`: tổng **byte POP gửi tới client** trong phạm vi đo.
- `B_origin-to-POP`: tổng **byte origin gửi lại POP** để đáp ứng việc lấy nội dung.
- Cần dùng cùng đơn vị, cùng domain và khoảng thời gian khi so sánh.

Ví dụ POP phục vụ **1.200 GB** tới khách truy cập, origin chỉ gửi **300 GB** tới POP:

\[
H_{\text{byte}} =
\frac{1\,200-300}{1\,200}\times100\%=75\%
\]

Alibaba Cloud coi **byte hit ratio là chỉ số quan trọng hàng đầu** khi đánh giá hiệu quả cache vì nó gắn trực tiếp với lượng dữ liệu phải lấy từ origin.

> **Cảnh báo về diễn giải:** công thức trên là quy ước thống kê của sản phẩm; không nên mặc định mọi object/byte CDN có quan hệ 1:1 với traffic origin. Tải từng phần bằng Range, refresh/prefetch, cache nhiều tầng, lưu lượng lỗi và các loại request có thể khiến dữ liệu khác trực giác, thậm chí origin bytes cao hơn edge bytes trong một giai đoạn ngắn. Khi đo cần xác định rõ tập dữ liệu và cách dịch vụ gộp số liệu.

### 3.3. Tại sao request hit cao mà byte hit thấp?

Hãy xét ví dụ hai nhóm nội dung trong một khoảng thời gian:

| Nhóm | Tổng request | HIT request | Dữ liệu POP trả client | Dữ liệu origin trả POP |
|---|---:|---:|---:|---:|
| CSS/icon nhỏ | 900.000 | 855.000 | 90 GB | 9 GB |
| Video/file lớn | 100.000 | 25.000 | 910 GB | 491 GB |
| **Tổng** | **1.000.000** | **880.000** | **1.000 GB** | **500 GB** |

Tính được:

\[
H_{\text{request}}=88\%, \qquad H_{\text{byte}}=50\%
\]

Ứng dụng có **88% request HIT** nhưng phải tải **một nửa lượng dữ liệu** từ origin. Nguyên nhân là nhóm file lớn nhiều cache miss. Nếu chỉ tối ưu icon nhỏ, số request HIT có thể tăng nhưng chi phí origin egress cải thiện ít.

Trường hợp ngược lại cũng có thể xảy ra: một số file cực lớn được cache tốt nên **byte hit cao**, trong khi hàng loạt request nhỏ đến API động không thể cache làm **request hit thấp**. Vì vậy dashboard phải có **cả hai tỷ lệ** và phân tách theo URL/content type khi cần.

### 3.4. Back-to-origin rate không nhất thiết là `100% - request hit ratio`

Có hai loại chỉ số *back-to-origin rate*:

\[
R_{\text{origin-request}}=\frac{\text{số request POP gửi về origin}}{\text{số request client gửi tới POP}}
\]

\[
R_{\text{origin-byte}}=\frac{B_{\text{origin-to-POP}}}{B_{\text{edge-to-client}}}
\]

Ở một hệ thống cache đơn giản, request origin/miss có thể gần với phần bù của HIT. Trong CDN phân tầng, một lượt client request có thể tạo **nhiều** origin subrequests hoặc không origin-fetch nhờ L2 cache. Do đó không dùng `1-H_request` để suy ra chính xác số origin requests. Hãy đọc riêng metric **origin request**, **origin traffic** và dữ liệu từ origin.

## 4. Theo dõi gì trong Alibaba Cloud CDN Console?

Dịch vụ cung cấp **Resource Monitoring** cho xu hướng dài hơn và **Real-time Monitoring** cho biến động gần hiện tại. Ngoài ra có **Resource Usage Query / Usage Overview** dùng để đối chiếu chỉ số tính phí.

### 4.1. Bộ chỉ số cần theo dõi

| Metric trong Console | Đơn vị | Câu hỏi trả lời được |
|---|---|---|
| **Data Transfer of Requests** | GB, TB trong khoảng | POP đã gửi bao nhiêu dữ liệu tới người dùng? |
| **Bandwidth of Requests** | Mbps/Gbps theo thời gian | Peak/đột biến băng thông phục vụ user là bao nhiêu? |
| **Requests và QPS** | Request, request/s | Có tăng trưởng/đột biến request không? |
| **Byte hit ratio** | % | CDN giảm bao nhiêu dữ liệu phải tải từ origin? |
| **Request hit ratio** | % | Bao nhiêu request được cache đáp ứng? |
| **Back-to-origin Data Transfer** | GB/TB | Origin đã phải gửi dữ liệu cho CDN bao nhiêu? |
| **Back-to-origin Bandwidth** | Mbps/Gbps | Origin có bị đẩy lên gần giới hạn egress không? |
| **HTTP status code at edge** | Tỷ lệ/số 2xx, 3xx, 4xx, 5xx | Người dùng nhận lỗi ở đâu và lúc nào? |
| **Origin-fetch HTTP status codes** | 2xx, 3xx, 4xx, 5xx | Origin có trả 403/404/5xx khi POP fetch không? |

**Bandwidth** là tốc độ truyền trong một khoảng thời gian; **traffic/data transfer** là tổng dung lượng đã truyền trong khoảng. Không dùng số Mbps của một điểm thời gian thay cho GB trên hóa đơn.

### 4.2. Resource Monitoring: xu hướng và phân tích theo vùng

Quy trình thực hành:

1. Đăng nhập **Alibaba Cloud CDN Console** với RAM user/role có quyền xem domain và metric.
2. Chọn **Resource Monitoring**, chọn accelerated domain `static.example.com`.
3. Chọn khoảng thời gian **có dữ liệu**, ví dụ 24 giờ hoặc 7 ngày, và granularity phù hợp.
4. Mở lần lượt **Data Transfer/Bandwidth of Requests**, **Back-to-origin Data Transfer/Bandwidth**, **Requests**, **Hit Rate** và **HTTP Status Codes**.
5. Ghi giá trị trước/sau thời điểm thay đổi TTL, upload bản build mới, purge hoặc chiến dịch marketing.
6. Nếu có nhiều domain, so sánh domain tĩnh với domain API, tránh gộp tổng gây hiểu nhầm.

Theo tài liệu Resource Monitoring cập nhật tháng 8/2026, tại Console:

| Granularity | Khoảng truy vấn tối đa mỗi lần | Dữ liệu lịch sử trên Console | Độ trễ dự kiến |
|---|---|---|---|
| **5 phút** | 3 ngày | 90 ngày | Khoảng 15 phút |
| **1 giờ** | 31 ngày | 90 ngày | Khoảng 4 giờ |
| **1 ngày** | 90 ngày | 90 ngày | Khoảng 04:00 ngày hôm sau |

Dữ liệu API có thể có khoảng lưu lịch sử khác Console; cần đọc giới hạn của **đúng API/granularity**, không suy ra rằng mọi dashboard có dữ liệu vô hạn.

### 4.3. Real-time Monitoring: phát hiện spike gần hiện tại

Vào **Real-time Monitoring**, lọc domain và khoảng 1 giờ gần đây để xem xu hướng **bandwidth, traffic, request/QPS, back-to-origin metrics, cache hit** và mã lỗi. Tài liệu tăng cache hit ratio nêu cửa sổ **1 phút** với độ trễ khoảng **3 phút** cho metric real-time, do đó đây là dữ liệu gần hiện tại, **không phải log tức thì từng packet**.

Một thay đổi cache policy có thể mất vài phút để lan truyền tới các POP, rồi còn độ trễ tập hợp số liệu. Khi so sánh trước/sau, phải chọn thời điểm đủ xa lúc thay đổi có hiệu lực.

### 4.4. Monitoring khác Billing

Alibaba Cloud ghi nhận một khác biệt quan trọng:

- **Resource/Real-time Monitoring** thường phân vùng dựa trên **địa chỉ IP hoặc nhà mạng của client**.
- **Usage/Billing** được quy đổi theo **vị trí POP và billing region**, cách đo traffic/bandwidth tính phí.
- **CDN access log** ghi dữ liệu ở lớp ứng dụng; lượng traffic tính phí ở lớp mạng còn bao gồm header TCP/IP, retransmission và các yếu tố mạng khác.

Vì vậy **không yêu cầu traffic trên biểu đồ Resource Monitoring, traffic tính từ SLS và số GB trên hóa đơn bằng nhau tuyệt đối**. Muốn đối soát chi phí phải dùng **Usage Overview / Billing Details** theo account, domain, billing region và billable item.

## 5. Kiểm tra cache hit của một URL bằng HTTP headers

Tỷ lệ tổng hợp không cho biết **URL nào MISS**. Bắt đầu bằng một object thực tế, ví dụ:

`https://static.example.com/images/products/item-101.v3.webp`

Dùng domain và object test do lab sở hữu. Đảm bảo DNS record của accelerated domain đã trỏ tới CNAME mà CDN cấp; nếu DNS còn trỏ trực tiếp OSS/ECS origin thì toàn bộ phép đo cache sẽ sai.

### 5.1. Xem DNS và cache headers

~~~bash
# Chỉ thực hiện trên accelerated domain được phép kiểm tra
nslookup static.example.com

# Dùng GET để kiểm tra cache, bỏ nội dung body nhưng giữ response headers
curl -sS -D - -o /dev/null \
  "https://static.example.com/images/products/item-101.v3.webp"

# Lặp lại GET trên cùng URL sau thời gian phù hợp
curl -sS -D - -o /dev/null \
  "https://static.example.com/images/products/item-101.v3.webp"
~~~

Tài liệu CDN khuyên **GET** khi kiểm tra cache status: request **HEAD** từ `curl -I` có thể không đi qua logic cache body như GET trong một số trường hợp.

| Header | Cách hiểu |
|---|---|
| `X-Cache: HIT` | Request này HIT ở lớp cache được phản ánh trong header |
| `X-Cache: MISS` | Request MISS ở L1; chưa đủ kết luận origin đã trả body |
| `Age` | Tuổi của object cache theo giây, cần diễn giải cùng HIT/MISS |
| `X-Swift-CacheTime` | TTL tổng dành cho object theo header do CDN trả trong trường hợp hỗ trợ |
| `Cache-Control` | Chỉ thị cache từ origin/response; kiểm tra `public`, `private`, `no-store`, `max-age` |
| `ETag`, `Last-Modified` | Cơ chế xác thực phiên bản nếu triển khai phù hợp |
| `Content-Type`, `Content-Length` | Loại/độ lớn đối tượng, hữu ích khi phân nhóm |

Ví dụ response giả lập ở lần thứ nhất:

~~~http
HTTP/2 200
content-type: image/webp
cache-control: public, max-age=86400
x-cache: MISS
age: 0
content-length: 245760
~~~

Ví dụ ở lần sau trên một POP đã có object:

~~~http
HTTP/2 200
content-type: image/webp
x-cache: HIT
age: 42
x-swift-cachetime: 86400
content-length: 245760
~~~

Đây là **ví dụ minh họa**, không phải output đã lấy từ một tài khoản thực. CDN có nhiều POP và nhiều tầng; hai request từ những nơi khác nhau có thể được xử lý bởi hai POP khác nhau nên không bảo đảm lần thứ hai luôn HIT.

### 5.2. Xác định các trường hợp cache không đúng kỳ vọng

Nếu `X-Cache` không xuất hiện, hãy kiểm tra DNS, HTTP redirect và domain đang phục vụ request. Nếu response `Cache-Control: no-store`, content type hoặc cookie mang tính cá nhân, **không nên bật cache cưỡng bức** chỉ để nâng hit ratio. Nếu request URL chứa `?token=...`, `?timestamp=...` hoặc tracking parameters, hãy kiểm tra **cache key** và quyền truy cập trước khi loại tham số.

**Không đưa URL có token ký hoặc thông tin cá nhân vào screenshot/log chia sẻ**. Có thể kiểm thử bằng một asset công khai, phiên bản hóa.

## 6. Thu thập chi tiết request từ CDN access logs

**Offline logs** hỗ trợ tải log request để điều tra lịch sử; **real-time log delivery** có thể gửi log vào **Simple Log Service (SLS)** để truy vấn gần hiện tại. Dùng tính năng real-time khi cần xây dashboard theo URL/content type và phát hiện miss nhanh, nhưng cần dự toán **phí chuyển log và phí SLS**.

### 6.1. Thông tin log giúp tìm nguyên nhân MISS

Theo tài liệu real-time logs 2026, các trường thường gặp gồm:

| Field (real-time log) | Diễn giải |
|---|---|
| `domain` | Accelerated domain được truy cập |
| `hit_info` | `HIT` hoặc `MISS` ở L1, **không bao gồm một số request nội dung động/live** |
| `response_size` | Kích thước response từ edge |
| `request_time` | Thời gian đáp ứng tính bằng mili giây |
| `return_code` | Mã HTTP trả cho client |
| `content_type` | Loại nội dung |
| `unixtime` | Mốc Unix time của request |
| `uuid` | Trace/request ID của request CDN |
| `user_agent` | Client gửi request |

Các field khác như URI/path, request method, source region và client IP tùy định dạng log và tính năng. **Không đo origin bytes bằng cách cộng `response_size` của các dòng MISS**: đó là byte **edge trả client**, L1 MISS có thể HIT ở L2, request Range và prefetch có thể tạo lượng origin khác.

### 6.2. Truy vấn SLS minh họa

Giả định Logstore đã bật real-time delivery, có index cho `hit_info`, `response_size`, `domain`, `return_code`. Trước tiên kiểm tra một số record trong **Raw Logs** để chắc tên field đúng; truy vấn theo time range của cửa sổ phân tích.

**Số request HIT và MISS:**

~~~sql
*
| SELECT hit_info, count(*) AS requests
  FROM log
  GROUP BY hit_info
  ORDER BY requests DESC
~~~

**Tỷ lệ HIT request trong số request có `hit_info` là HIT/MISS:**

~~~sql
*
| SELECT
    count_if(hit_info = 'HIT') AS hits,
    count_if(hit_info = 'MISS') AS misses,
    100.0 * count_if(hit_info = 'HIT')
      / nullif(count_if(hit_info IN ('HIT', 'MISS')), 0) AS hit_percent
  FROM log
~~~

Kết quả này có thể **khác request hit ratio chính thức của toàn domain** vì chỉ tính các dòng đã có `hit_info` trong phạm vi SLS, chịu ảnh hưởng sampling/delivery, cache L1 và phân loại nội dung. Khi vận hành, ưu tiên metric chính thức cho báo cáo tổng và dùng log để biết **nhóm URL nào gây MISS**.

**Lọc HTTP 5xx từ edge:**

~~~sql
*
| SELECT return_code, count(*) AS requests
  FROM log
  WHERE try_cast(return_code AS bigint) >= 500
  GROUP BY return_code
  ORDER BY requests DESC
~~~

**Tổng byte đã ghi nhận theo cache status (không phải origin byte):**

~~~sql
*
| SELECT hit_info,
         sum(try_cast(response_size AS bigint)) AS edge_response_bytes
  FROM log
  GROUP BY hit_info
~~~

Khi đưa SQL vào production, kiểm tra hỗ trợ hàm `count_if`, `try_cast`, quyền Logstore/index và phiên bản SLS Query; có thể thay bằng `sum(CASE WHEN ... THEN 1 ELSE 0 END)` nếu cần. Tên cột chính xác phụ thuộc loại log đang dùng.

### 6.3. Chọn Logs, Monitoring hay Origin access log?

- **Resource Monitoring:** lấy xu hướng thống nhất của sản phẩm CDN, tốt cho dashboard.
- **Real-time logs/SLS:** tìm URL, content type, query, response code hoặc loại client gây MISS.
- **OSS request metrics / ECS Nginx access log:** xác minh số request thực sự đến origin, mã trả về và lượng egress của origin.
- **Billing/Usage:** xác định mức tiền bị tính, các billable items và region.

Không dùng một nguồn đơn lẻ để giải quyết mọi câu hỏi. Ví dụ một log edge có `MISS`, nhưng log OSS không thấy request cùng thời điểm là khả thi nếu L2 đã cache thành công.

## 7. Origin traffic: quan sát tải thực của OSS và ECS

### 7.1. Khi origin là OSS

Với object tại OSS, có ba chặng dữ liệu:

~~~mermaid
flowchart LR
    USER["Client"] -->|"GET"| EDGE["CDN L1/L2"]
    EDGE -->|"Miss: origin fetch request"| OSS["OSS bucket origin"]
    OSS -->|"Origin bytes: có thể bị OSS tính phí"| EDGE
    EDGE -->|"CDN outbound bytes: CDN tính phí"| USER
~~~

Cần đọc số liệu **OSS back-to-origin traffic** trong thống kê và hóa đơn OSS, ngoài **CDN origin traffic** trong Console. Alibaba Cloud CDN và OSS tính phí **độc lập**.

Tài liệu OSS/CDN cập nhật tháng 10/2026 mô tả: nếu origin được khai báo đúng loại **OSS Domain**, OSS có thể nhận diện traffic về CDN và áp dụng **ưu đãi đơn giá back-to-origin** theo điều kiện vùng/gói cước. Nếu khai báo nhầm origin dưới dạng **Origin Domain Name** thông thường, OSS có thể đo theo internet outbound chuẩn và không áp dụng ưu đãi.

Hãy kiểm tra **Origin Server Type**, bucket/region, hostname, quyền truy cập bucket và pricing tương ứng trước khi tối ưu. Với bucket private, cần cấu hình **cơ chế truy cập origin được Alibaba Cloud hỗ trợ**; không public hóa bucket chỉ để CDN đọc được.

### 7.2. Khi origin là ECS, ALB hoặc IDC

Nếu origin là Nginx trên ECS, CDN MISS có thể tạo:

- **Outbound traffic từ origin** qua EIP/gateway hoặc mạng khác tùy route.
- Số request và I/O tăng trên ECS/ALB.
- Tăng CPU, disk throughput, connection pool và lỗi `5xx` khi peak.
- Phí từ hạ tầng mạng/origin được tính theo cấu hình của dịch vụ.

Origin traffic giảm không có nghĩa hóa đơn ECS cố định lập tức giảm: số instance, loại ECS, EBS hoặc ALB vẫn có chi phí duy trì. Tối ưu CDN giúp giảm tải và có thể giảm nhu cầu scale/capacity sau khi đo thực tế.

### 7.3. Tính throughput và capacity

Giả sử CDN báo **450 GB origin traffic** trong 24 giờ. Băng thông trung bình xấp xỉ:

\[
450 \times 8 \times 10^9 / 86400 \approx 41.7\,\mathrm{Mbps}
\]

Giả sử GB theo hệ thập phân. Con số này **không đại diện peak bandwidth**; lưu lượng có thể dồn vào 10 phút, vượt khả năng của ECS hoặc mạng origin. Cần xem **Back-to-origin Bandwidth** dạng time series và khả năng scaling.

Một nhóm SRE nên theo dõi cùng lúc **origin GB/ngày**, **peak Mbps**, **origin request/s**, **origin 5xx**, **latency** và cache hit ratios. Nếu byte hit giảm mà origin băng thông tăng, cần kiểm tra xem có một số tệp lớn vừa hết TTL hoặc bị purge hàng loạt không.

## 8. Đọc hóa đơn CDN: không nhầm traffic với request hay tính năng

Theo tài liệu Alibaba Cloud CDN Billing Overview (cập nhật tháng 10/2026), các thành phần chính:

| Thành phần | Đơn vị/định mức cần tra cứu | Phía tính phí |
|---|---|---|
| **CDN outbound data transfer** | GB/TB gửi từ POP tới client, theo billing region | CDN basic service theo chế độ traffic |
| **CDN peak bandwidth** | Bandwidth theo quy tắc chế độ được chọn, thay thế cách tính traffic trong basic service | CDN basic service theo chế độ bandwidth |
| **HTTPS requests for static content** | Số request HTTPS được tính theo quy tắc sản phẩm | CDN value-added service |
| **QUIC requests for static content** | Số request QUIC được tính theo quy tắc sản phẩm | CDN value-added service |
| **Real-time log delivery** | Lượng log được chuyển theo quy tắc sản phẩm | CDN/SLS tùy hạng mục |
| **Origin fetch từ OSS** | GB origin trả tới POP (cùng các phí OSS request/storage liên quan) | OSS |
| **Origin egress từ ECS/IDC** | GB/bandwidth theo kênh kết nối và hợp đồng | ECS/EIP/ISP/nhà mạng tùy kiến trúc |

**Cơ chế billing mặc định:** CDN basic service dùng **pay-by-data-transfer** (post-paid), có thể chọn **pay-by-peak-bandwidth** nếu được hỗ trợ. Resource plan trả trước có thể bù các hạng mục phù hợp, nhưng phải xem điều kiện dùng/region/expiry; **gói CDN traffic không tự bù cho phí OSS back-to-origin hoặc HTTPS request**.

**CDN và DCDN/ESA không mặc nhiên cùng bảng giá.** Nếu accelerated domain được cấu hình dưới loại DCDN hoặc dùng Edge Security Acceleration, cần đối chiếu sản phẩm và hóa đơn riêng.

### 8.1. Công thức ngân sách không bịa đơn giá

Với chế độ trả theo traffic, ước tính:

\[
\begin{aligned}
C_{\mathrm{total}} \approx&
\sum_r (D_{\mathrm{cdn},r}\times P_{\mathrm{cdn},r})\\
&+ D_{\mathrm{origin}}\times P_{\mathrm{origin}}\\
&+ N_{\mathrm{https}}\times P_{\mathrm{https}}
+ C_{\mathrm{log}} + C_{\mathrm{other}}
\end{aligned}
\]

Trong đó `r` là **billing region**, `D_cdn,r` là traffic đến client thuộc region đó, `D_origin` là traffic từ origin về POP, `N_https` là số request HTTPS được tính phí theo quy định. Các biến giá `P` cần lấy từ **bảng giá hiện hành/contract thực tế**, không lấy một đơn giá ở Singapore áp cho mọi người dùng trên thế giới.

Nếu account sử dụng **peak-bandwidth billing**, thay hạng mục basic traffic bằng công thức billing tương ứng. Không cộng đồng thời **hai chế độ basic billing** cho cùng một usage như thể bị tính phí cả traffic lẫn peak bandwidth.

### 8.2. Ví dụ dự toán kịch bản

Giả sử một tháng CDN phục vụ **12 TB** dữ liệu tới client và có **3 TB** origin fetch từ OSS. Đội kinh doanh cần đánh giá tác động nếu cache policy đưa origin fetch xuống **1,8 TB**, trong khi lượng client delivery giữ nguyên.

| Chỉ số | Trước tối ưu | Sau tối ưu (giả định) |
|---|---:|---:|
| CDN outbound đến client | 12 TB | 12 TB |
| Origin traffic OSS → CDN | 3 TB | 1,8 TB |
| Byte hit ratio theo công thức | 75% | 85% |
| Mức giảm origin traffic | — | 1,2 TB (40%) |
| Phí basic CDN do outbound cố định | Phụ thuộc đơn giá/chế độ | **Không tự giảm chỉ vì hit cao hơn** |
| Phí origin back-to-origin theo GB | Phụ thuộc OSS rate | Có khả năng giảm theo 1,2 TB không còn fetch |
| Chi phí HTTPS request/log | Phụ thuộc request count/logging | Có thể gần như không đổi |

Ví dụ này minh họa một sự thật dễ bỏ qua: **CDN outbound tới người dùng là hóa đơn riêng**, nên cache hit tốt thường giảm **chi phí và tải origin**, chứ **không tự làm giảm dung lượng nội dung đã gửi tới người dùng**. Phí CDN có thể giảm thêm nhờ nén, đổi định dạng ảnh, giảm kích thước bundle hoặc giảm request/traffic không cần thiết.

### 8.3. Vì sao Billing và Logs chênh nhau?

Alibaba Cloud nêu traffic đo theo lớp mạng có thể **lớn hơn** traffic cộng từ access logs do TCP/IP headers, retransmissions và cách đo khác nhau. Khác biệt vùng tính phí cũng làm lệch dashboard theo client IP. Đối chiếu cần:

1. Xác định **account UID**, loại sản phẩm CDN/DCDN và billing cycle.
2. Chọn **CDN Usage Overview** theo **billable item + billing region + domain + khoảng thời gian**.
3. Xem **Billing Details** ở cùng account/time window và điều kiện billing.
4. Đối chiếu **OSS bill** (Origin egress, request, storage) nếu OSS là nguồn.
5. Giải thích chênh lệch bằng quy tắc đo, làm tròn, vùng, độ trễ billing và các value-added items.

Theo tài liệu billing tháng 10/2026, hóa đơn CDN thường xuất hiện **sau 3–4 giờ** kể từ khi kỳ tính phí kết thúc. Không kết luận “không có phí” khi bảng billing chưa cập nhật.

## 9. Nguyên nhân thường gặp của hit ratio thấp và origin traffic cao

### 9.1. TTL ngắn hoặc cache rule không áp dụng

Nếu TTL quá ngắn, object vừa được cache đã hết hạn và POP liên tục phải revalidate/fetch. Kiểm tra:

- Rule của accelerated domain cho đúng **directory/file suffix** hay không.
- **Priority** giữa rule chung `/` và rule cụ thể `/images/`.
- Origin đang trả `Cache-Control: no-cache`, `no-store`, `max-age=0` hoặc `Pragma: no-cache` hay không.
- Object có bị **refresh/purge** trước TTL không.
- CDN config đã deploy thành công đến POP chưa.

**Không đặt TTL cao mù quáng.** HTML cá nhân, giỏ hàng, token và API dữ liệu người dùng có thể phải `private`/`no-store`. TTL dài chỉ phù hợp với resource công khai và có chính sách cập nhật rõ.

### 9.2. Cache key bị phân mảnh do query string

Các URL sau có thể trỏ tới **cùng một ảnh**:

~~~text
/images/a.webp?utm_source=email
/images/a.webp?utm_source=social
/images/a.webp?utm_source=ads
~~~

Nếu CDN giữ toàn bộ query parameters trong **cache key**, ba URL có thể thành ba object cache khác nhau, làm giảm hit ratio và tăng origin fetch. Có thể cấu hình **Ignore URL Parameters** hoặc **Custom Cache Key** cho các tracking parameters không ảnh hưởng nội dung.

**Rủi ro:** nếu `?size=small` và `?size=large` trả nội dung khác, loại `size` khỏi cache key sẽ trả nhầm đối tượng. Nếu `?token=...` điều khiển authorization, cấu hình ignore sai có thể khiến nội dung riêng tư bị chia sẻ giữa người dùng. Phải phân loại tham số trước khi thay rule.

### 9.3. Object thay đổi nhưng không version hóa

Nếu ảnh `/logo.png` đổi nội dung tại origin nhưng cache TTL còn dài, POP có thể tiếp tục trả bản cũ. Giải pháp ưu tiên cho static assets là **version hóa tên object hoặc đường dẫn**, ví dụ `/assets/app.9f31b2.js`. Khi deploy bản mới, URL mới chủ động lấy nội dung mới; bản cũ vẫn cache được và ít cần purge toàn bộ.

**Purge/refresh** nên dùng cho object cần cập nhật khẩn, nhưng có thể gây spike origin-fetch sau khi cache bị xóa. **Prefetch/preheat** trước chiến dịch hoặc release giúp làm nóng cache, nhưng bản thân prefetch cũng tạo lưu lượng từ origin; cần giới hạn để tránh làm nghẽn origin.

### 9.4. File lớn và Range origin fetch

Video, bản cài hoặc tệp có kích thước hàng trăm MB có thể được tải theo `Range`. Nếu client chỉ yêu cầu 5 MB đầu của tệp 2 GB nhưng POP tải toàn bộ 2 GB từ origin, lượng origin bytes có thể cao hơn nhiều so với lượng edge phục vụ.

**Range origin fetch** giúp POP lấy chỉ byte ranges cần thiết theo khả năng hỗ trợ của origin/CDN. Trước khi bật, phải kiểm tra:

- Origin hỗ trợ HTTP `Range` và trả `206 Partial Content` hợp lệ.
- Cache rule, ETag/If-Range, nội dung nén và logic ứng dụng có tương thích.
- Tỷ lệ request video seek/small-range và hiệu quả sau thay đổi.
- Không tự giả định Range luôn giảm số request: có thể tăng lượng **origin subrequests** trong khi giảm bytes.

### 9.5. Tài nguyên động hoặc cá nhân hóa

API `/cart`, `/checkout` hoặc `/account` thường trả dữ liệu riêng từng người dùng. Cố tăng hit ratio bằng cách cache chung các response này có thể gây **lộ dữ liệu giữa tài khoản**, ảnh hưởng nghiêm trọng tới bảo mật.

Với nội dung động, CDN có thể hỗ trợ tăng tốc kết nối theo tính năng khác; không mặc định bật caching. Cần có chiến lược phân chia domain/path, ví dụ:

| Đường dẫn | Đặc tính | Gợi ý cache |
|---|---|---|
| `/assets/*.js` với filename hash | Immutable sau build | TTL dài, versioned URL |
| `/images/products/*.webp` | Ảnh public, thay theo phiên bản | TTL theo thời gian cập nhật |
| `/catalog/public.json` | Dữ liệu công khai có lịch cập nhật | TTL ngắn-vừa, invalidation có kiểm soát |
| `/api/cart` | Dữ liệu riêng user | Không cache shared |
| `/auth/token` | Credentials/token | Không cache shared; log phải lọc secrets |
| `/video/episode-01.mp4` | File lớn, có Range | TTL phù hợp, xem xét Range fetch |

## 10. Quy trình điều tra: hit ratio giảm sau một release

**Tình huống:** domain `static.example.com` có byte hit ratio bình thường 88%, origin traffic 150 GB/ngày. Sau release frontend, byte hit giảm còn khoảng 68,5%, origin traffic tăng lên 410 GB/ngày, trong khi số người dùng chỉ tăng 10%.

### Bước 1 — Chốt phạm vi số liệu

Ghi **thời điểm release theo UTC**, domain, account, billing/monitoring region và khoảng granularity. So sánh ít nhất một khoảng **trước release** với khoảng sau release tương đương theo thời gian, tránh đối chiếu giờ thấp điểm với cao điểm.

### Bước 2 — Chia nhỏ theo client traffic và origin

| Chỉ số | Trước | Sau | Câu hỏi |
|---|---:|---:|---|
| Byte hit ratio | 88% | 68,5% | Tệp lớn nào mới MISS? |
| Client traffic | 1.250 GB/ngày | 1.300 GB/ngày | Có tăng thực đáng kể không? |
| Origin traffic | 150 GB/ngày | 410 GB/ngày | TTL/cache key hoặc purge có đổi không? |
| Origin HTTP 5xx | 0,2% | 1,5% | Origin có quá tải do MISS không? |
| Request QPS | 500 avg | 550 avg | Tăng nhẹ hay spike theo giờ? |

Các số chỉ là dữ liệu giả định. Byte ratio 88% của dòng trước khớp `(1250-150)/1250`; sau là xấp xỉ 68,5% nếu client 1.300 GB và origin 410 GB. **Nếu một dashboard khác hiển thị 63%** trong cùng tình huống, phải kiểm tra các phạm vi, sampling, cửa sổ thời gian, unit và cách đo thay vì ép số liệu khớp. Không coi ví dụ bảng số là hóa đơn hoặc số liệu đo thật.

### Bước 3 — Xác minh tên miền và cache headers

Dùng `nslookup`, GET `curl` vào một asset cũ và mới. Kiểm tra `X-Cache`, `Age`, `Cache-Control` và `Content-Length`. Nếu asset mới có tên hash khác, tỷ lệ MISS tăng ngắn hạn là bình thường vì nhiều object vừa được tạo.

### Bước 4 — Phân nhóm MISS

Mở CDN access logs/SLS, tìm:

- Các path/suffix trả MISS nhiều nhất.
- Object lớn và truy cập phổ biến.
- Query string có `cache_bust` hoặc timestamp mới ở mỗi request.
- Origin trả `Cache-Control: no-store` ngoài ý muốn.
- Record `404`/`5xx` được origin trả nhiều.
- Có lệnh refresh/purge tự động ngay sau deploy hay không.

### Bước 5 — Tạo giả thuyết và thay đổi tối thiểu

| Dấu hiệu | Giả thuyết | Cách thử an toàn |
|---|---|---|
| JS/CSS hash mới MISS ồ ạt 1–2 giờ | Cache lạnh sau release | Prefetch đối tượng phổ biến và chờ ổn định |
| Cùng ảnh có hàng nghìn `utm_*` khác nhau | Cache key bị phân mảnh | Loại đúng tracking params, giữ params ảnh hưởng nội dung |
| Static ảnh trả `no-store` | Origin cấu hình cache header sai | Sửa origin cache header cho **public assets**, thử trên canary |
| Video có origin GB cao bất thường | POP fetch file quá lớn cho Range nhỏ | Kiểm tra `206` và range-based origin fetch |
| MISS cao và origin 5xx tăng | Origin quá tải | Đo capacity, request pattern, cân nhắc prefetch/cấu hình cache hợp lệ |
| `HIT` cao nhưng user vẫn chậm | Không còn chủ yếu là cache | Kiểm tra network, TLS, asset size, DNS, browser waterfall |

### Bước 6 — Đo lại và đánh giá tác động chi phí

Sau khi thay đổi rule, đợi hệ thống triển khai tới POP và số liệu đủ thời gian cập nhật. So sánh **byte hit, request hit, origin GB, peak origin Mbps, edge 5xx, latency, CDN usage và OSS egress**. Chọn cùng domain/time window; tránh tuyên bố thành công chỉ dựa vào một URL đã HIT.

Nếu phải rollback rule, lưu lại cấu hình cũ và ghi rõ ảnh hưởng tới cache freshness. Kiểm tra các nhóm nội dung nhạy cảm không vô tình trở thành `public` hoặc bị trộn cache key.

## 11. Thiết kế dashboard, SLO và cảnh báo

Mỗi loại ứng dụng có kỳ vọng cache khác nhau. Một website nhiều ảnh static có thể đặt mục tiêu byte hit cao; một API động bắt buộc `no-store` thì hit ratio thấp lại là hành vi đúng. Vì vậy **không dùng cùng một ngưỡng 90% cho mọi accelerated domain**.

### 11.1. Dashboard đề xuất

| Hàng dashboard | Metric | Chiều phân tách |
|---|---|---|
| **Cache** | Byte hit ratio, request hit ratio | Domain, thời gian, content type |
| **Traffic** | CDN outbound GB, edge Mbps/QPS | Domain, client region/carrier |
| **Origin** | Origin GB, peak Mbps, origin fetch status codes | Origin type/domain, thời gian |
| **Chất lượng** | Edge 4xx/5xx, origin 4xx/5xx, latency | Domain, URL nhóm |
| **Cost** | CDN basic usage, HTTPS request, real-time log usage, OSS origin egress | Account, billing region, sản phẩm |
| **Data quality** | Metric freshness, SLS delivery delay, missing logs | Pipeline nguồn |

### 11.2. Alert theo thay đổi và baseline

Các alert hữu ích có thể là:

- **Byte hit ratio giảm hơn một mức đáng kể so với baseline trong 15–30 phút**, với điều kiện đủ traffic để số đo có ý nghĩa.
- **Origin bandwidth vượt 70–80% capacity** đã xác nhận, lặp nhiều cửa sổ.
- **Origin-fetch 5xx tăng** cùng với QPS/origin bytes; cảnh báo sớm trước khi edge 5xx tăng.
- **CDN outbound GB hoặc request HTTPS tăng đột biến**, để kiểm tra chiến dịch, bot traffic hoặc bug client.
- **Chi phí CDN/OSS đạt ngưỡng ngân sách** hoặc resource plan còn ít quota.
- **Dữ liệu giám sát trễ hoặc trống** dù usage thực tế vẫn có, để biết pipeline metric/log gặp vấn đề.

Ngưỡng phần trăm ở đây là ví dụ thiết kế, **không phải default chính thức**. Cần tính đến mùa vụ, traffic theo vùng, độ trễ metric và cửa sổ so sánh. Một phút tỷ lệ HIT giảm khi chỉ có vài request không đủ điều kiện báo động mức critical.

### 11.3. Usage cap và tác động đến người dùng

CDN có thể hỗ trợ **traffic cap, bandwidth cap và HTTPS request cap** để hạn chế chi phí vượt ngân sách. Theo hướng dẫn Alibaba Cloud, khi chạm ngưỡng, accelerated domain có thể bị **đưa offline** đến thời điểm mở lại theo cấu hình. Vì vậy đây là **cơ chế bảo vệ chi phí có tác động trực tiếp đến khả dụng**, không nên bật mà thiếu kế hoạch xử lý, người chịu trách nhiệm và đánh giá doanh thu khi domain ngừng phục vụ.

## 12. Vận hành an toàn: cache và dữ liệu riêng tư

Tối ưu cache là bài toán hiệu năng **đồng thời** là bài toán dữ liệu. Một rule sai có thể làm lộ response của người dùng A cho người dùng B.

**Checklist kiểm soát:**

1. Phân loại URL thành public static, public dynamic, private dynamic và authenticated content.
2. Không override `Cache-Control: private` / `no-store` trên dữ liệu user-specific mà chưa có mô hình cache key và authorization đúng.
3. Kiểm tra cookie, `Authorization` header, query tokens và signed URL; tránh cache response được xác thực theo một key dùng chung.
4. Dùng RAM/STS theo least privilege cho operator quản lý CDN và origin OSS; bảo vệ bucket private, chỉ cho CDN origin fetch theo cơ chế được hỗ trợ.
5. Hạn chế xuất log có client IP, token/query, user-agent và dữ liệu nhạy cảm; đặt retention/access control cho SLS.
6. Ghi lại thay đổi cache rule, TTL, refresh/prefetch, origin settings và người phê duyệt qua ActionTrail hoặc hệ thống change management.
7. Cân nhắc chống hotlink, URL signing, DDoS/WAF hoặc các dịch vụ edge bảo mật phù hợp theo kiến trúc và yêu cầu sử dụng.

**Đừng bật “Ignore no-cache headers from origin” trên toàn domain** để ép hit ratio tăng. Tùy chọn này có thể hữu ích cho static assets public bị cấu hình header sai, nhưng rất nguy hiểm nếu domain chứa response riêng tư.

## 13. Thực hành tổng hợp: đo trước và sau khi chỉnh cache TTL

**Bối cảnh lab:** hệ thống ảnh sản phẩm đang lưu trong một OSS bucket và được phân phối bằng Alibaba Cloud CDN qua `static.example.com`. Đội vận hành muốn giảm origin traffic mà vẫn đảm bảo ảnh mới được cập nhật đúng thời điểm.

**Điều kiện:** accelerated domain đã tồn tại, có quyền xem CDN monitoring và OSS usage. Quyền sửa CDN cache rule chỉ cần khi phần thực hành thay đổi cấu hình đã được phép; việc tạo domain/CDN/OSS/SLS mới có thể phát sinh chi phí, nên có thể làm phần phân tích trên dữ liệu giả lập.

### Phần A — Thu thập baseline

Trên **Resource Monitoring**, ghi các metric của cùng domain và cùng cửa sổ 24 giờ:

| Metric | Trước | Sau tối ưu |
|---|---|---|
| Total CDN requests | … | … |
| Request hit ratio | … | … |
| Byte hit ratio | … | … |
| Client data transfer (GB) | … | … |
| Origin data transfer (GB) | … | … |
| Peak origin bandwidth (Mbps) | … | … |
| Edge HTTP 5xx (%) | … | … |
| Origin HTTP 5xx (%) | … | … |
| CDN usage/billable region | … | … |
| OSS origin egress (GB) | … | … |

Xem thêm **Real-time Monitoring** quanh giờ thử nghiệm và kiểm tra điều kiện lưu số liệu. Nếu chỉ có dữ liệu giả lập, tính các ratio theo công thức ở mục 3.

### Phần B — Kiểm tra URL đại diện

Chọn **hai đối tượng public**: một ảnh phổ biến và một ảnh ít được truy cập. Dùng GET qua CDN để ghi `X-Cache`, `Age`, cache header và response size. Kiểm tra DNS CNAME đã tới CDN và xác định rule TTL nào đang áp dụng.

### Phần C — Đề xuất hoặc triển khai tối ưu

Giả định ảnh hiện đặt TTL **60 giây** nhưng trên thực tế được version hóa và chỉ đổi khi deploy. Đề xuất TTL **24 giờ** hoặc dài hơn theo chính sách cập nhật của doanh nghiệp; chỉ áp dụng cho một prefix ảnh test, giữ cache rule của API động.

Nếu được phép chỉnh rule trong lab, thay TTL cho path `/images/products/`, kiểm tra **config status Success**, không purge cả domain. Với ảnh version hóa, tạo URL mới theo version để cập nhật thay vì phá cache đại trà.

### Phần D — Đo lại

Đợi cache nóng lên và dữ liệu Monitoring cập nhật; so sánh ít nhất một khung thời gian cùng đặc tính traffic. Giải thích:

- Nếu **byte hit tăng, origin GB giảm, client GB gần như giữ nguyên**: khả năng tiết kiệm egress origin.
- Nếu **request hit tăng mà byte hit không tăng**: cần điều tra tệp lớn.
- Nếu **origin 5xx giảm nhưng edge 5xx vẫn tăng**: có thể có lỗi POP/routing/WAF/app khác.
- Nếu **hóa đơn chưa đổi**: có thể do độ trễ billing, kỳ tính phí, loại billing, resource plan, CDN outbound không đổi hoặc phí origin chưa cập nhật.

### Phần E — Lập kết luận có căn cứ

Mẫu báo cáo:

~~~text
Domain: static.example.com
Window baseline / comparison: [UTC start, UTC end]
Content scope: /images/products/ (public, versioned)
Change: cache TTL 60s -> 24h
Byte hit ratio: ...% -> ...%
Request hit ratio: ...% -> ...%
Origin data transfer: ...GB -> ...GB
Client data transfer: ...GB -> ...GB
Origin error rate: ...% -> ...%
Validation: X-Cache, Age, OSS usage, CDN Usage Overview
Cost impact: estimated origin egress reduction using current OSS price
Risks: stale objects, personalization, cache-key changes
Rollback: restore old rule and verify after propagation
Owner and change ticket: ...
~~~

**Tiêu chí hoàn thành:** người học tính được cả hai hit ratio, nêu rõ **origin traffic khác CDN outbound**, chứng minh cache behavior bằng GET và log phù hợp, không cache thông tin riêng tư, dự toán được phí hai phía và giải thích khoảng chênh giữa Monitoring/Logs/Billing.

## 14. Câu hỏi tự đánh giá

1. Vì sao `X-Cache: MISS` không bảo đảm object vừa được tải từ OSS?
2. Một domain có 90% request HIT nhưng chỉ 40% byte hit. Cần ưu tiên điều tra nhóm object nào?
3. Vì sao origin traffic giảm 50% có thể **không** làm phí CDN outbound giảm tương ứng?
4. Khi Resource Monitoring hiển thị GB khác Billing Details, cần kiểm tra các phạm vi và tầng đo nào?
5. Nếu ảnh public bị cache theo `?utm_source`, nên điều chỉnh cache key thế nào mà không gây lẫn với query parameters có ý nghĩa?
6. CDN đang cache `/api/cart` chứa thông tin từng tài khoản. Cần dừng/điều chỉnh gì trước khi tiếp tục tối ưu HIT?
7. Vì sao tăng TTL có thể cải thiện byte hit nhưng tạo rủi ro nội dung cũ? Versioned asset URL giải quyết thế nào?
8. Khi chỉ tải 5 MB từ file video 2 GB, tại sao Range origin fetch có thể giảm lượng dữ liệu về origin?
9. Origin HTTP 503 tăng cùng origin bandwidth, trong khi L1 HIT giảm. Phân biệt vấn đề cache policy và origin capacity như thế nào?
10. Khi dùng OSS làm origin, vì sao phải xem đúng `Origin Server Type = OSS Domain` và hóa đơn OSS?
11. Nếu bạn bật real-time logs để phân tích một tuần, các loại phí mới nào có thể xuất hiện?
12. Nếu cấu hình traffic cap làm domain offline, rủi ro kinh doanh nào cần được đánh giá?

## 15. Tài liệu tham khảo chính thức

Các tài liệu dưới đây phản ánh hướng dẫn của Alibaba Cloud CDN công bố hoặc cập nhật trong năm 2026. Tên menu, quota, retention, vùng tính phí và đơn giá có thể thay đổi; khi triển khai thực tế cần đối chiếu đúng account, sản phẩm, region và hợp đồng.

- [CDN – Increase the cache hit ratio](https://www.alibabacloud.com/help/en/cdn/use-cases/increase-the-cache-hit-ratios-of-alibaba-cloud-cdn): định nghĩa request/byte ratio, theo dõi real-time, nguyên nhân MISS, cache TTL, query params, Range và prefetch.
- [CDN – Resource Monitoring](https://www.alibabacloud.com/help/en/cdn/user-guide/resource-monitoring): traffic, bandwidth, requests, cache hit, origin fetch, response code, granularity và độ trễ.
- [CDN – Real-time Monitoring](https://www.alibabacloud.com/help/en/cdn/user-guide/real-time-monitoring): biểu đồ gần hiện tại, QPS và origin traffic.
- [CDN – Cache overview](https://www.alibabacloud.com/help/en/cdn/user-guide/what-is-caching): cơ chế L1/L2/Origin, TTL và cache key.
- [CDN – Cache troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/cache-troubleshooting): xác minh CNAME, GET `curl`, `X-Cache`, `Age`, dấu hiệu cache không hoạt động.
- [CDN – Real-time log fields](https://www.alibabacloud.com/help/en/cdn/user-guide/fields-in-real-time-logs): `hit_info`, `response_size`, `return_code` và các field SLS.
- [CDN – Offline logs](https://www.alibabacloud.com/help/en/cdn/user-guide/offline-logs-quick-start): tải log và giải thích HIT/MISS ở L1.
- [CDN – Billing overview](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-overview): billable items, billing methods, CDN outbound vs origin traffic, billing regions.
- [CDN – Billing of basic services](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-rules-of-basic-services): pay-by-data-transfer, pay-by-peak-bandwidth và các chênh lệch usage/log.
- [CDN – Billing of OSS content acceleration](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-of-oss-content-acceleration): ba chặng traffic, OSS back-to-origin charge và resource plans.
- [CDN – Accelerate OSS resources](https://www.alibabacloud.com/help/en/cdn/use-cases/accelerate-the-retrieval-of-resources-from-an-oss-bucket-in-the-alibaba-cloud-cdn-console): cấu hình origin, cache, cap, cảnh báo và chi phí.
- [OSS – Traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees): phân loại phí OSS traffic, mã `CdnOut` và lưu lượng Internet.
- [CDN – Real-time log delivery to SLS](https://www.alibabacloud.com/help/en/cdn/user-guide/overview-1): thu thập request logs và phí giao nhận.

**Nguyên tắc vận hành:** đo **request hit và byte hit**, phân tích **origin bytes và origin errors**, xác minh **cache key/TTL/headers** của từng nhóm nội dung, sau đó đối chiếu **CDN Usage/Billing và phí origin**. Mọi tối ưu phải duy trì tính đúng đắn của nội dung, quyền riêng tư, khả năng quan sát và giới hạn ngân sách.
