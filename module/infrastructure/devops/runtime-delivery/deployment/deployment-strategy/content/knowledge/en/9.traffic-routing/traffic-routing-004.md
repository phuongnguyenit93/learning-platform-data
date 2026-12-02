# Hiểu ảnh hưởng của DNS TTL, bộ nhớ đệm và bộ phân giải tới thời gian chuyển

> **Chương:** Điều phối lưu lượng  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi chuyển traffic bằng cách đổi DNS, bản ghi authoritative có thể được cập nhật rất nhanh nhưng người dùng không nhất thiết nhận địa chỉ mới ngay lập tức. Recursive resolver, cache của hệ điều hành, trình duyệt, runtime và ứng dụng có thể vẫn giữ câu trả lời cũ cho đến khi cache hết hạn. Những kết nối TCP, HTTP/2 hoặc WebSocket đã mở còn có thể tiếp tục đi đến endpoint cũ ngay cả sau khi DNS trả về địa chỉ mới.

Vì vậy, **DNS TTL không phải đồng hồ đếm ngược bảo đảm mọi client chuyển sang backend mới**. TTL là một đầu vào quan trọng để ước lượng thời gian cache, nhưng thời gian cutover thực tế còn phụ thuộc vào nhiều lớp cache, hành vi client, loại record, connection reuse và cấu hình của nhà cung cấp DNS.

Sau bài học, người học có thể:

- Giải thích TTL và cách recursive resolver lưu câu trả lời DNS.
- Nhận diện các lớp cache từ authoritative DNS đến ứng dụng và kết nối đang mở.
- Ước lượng cửa sổ chuyển đổi và rollback khi thay đổi bản ghi.
- Hạ TTL đúng thời điểm trước release và xác minh TTL thực tế ở nhiều resolver.
- Phân biệt cache dương, cache âm, CNAME chain và cache delegation.
- Thiết kế cutover DNS cho Blue-Green hoặc chuyển endpoint cloud có kiểm soát.
- Diễn tập lỗi cache, client giữ IP cũ và thời gian phục hồi sau rollback.

## 1. DNS TTL là gì?

TTL (Time To Live) là khoảng thời gian một DNS resource record được phép lưu trong cache trước khi resolver cần kiểm tra lại với hệ thống DNS có thẩm quyền. TTL thường được biểu diễn bằng giây và được công bố cùng câu trả lời DNS.

Ví dụ, authoritative DNS trả về:

```text
api.example.com.  300  IN  A  203.0.113.20
```

Giá trị `300` nghĩa là resolver có thể cache câu trả lời A này trong tối đa 300 giây kể từ khi lấy được câu trả lời. Nếu một recursive resolver truy vấn sau 120 giây, TTL còn lại mà nó trả cho client thường xấp xỉ 180 giây. TTL hiển thị trong kết quả `dig` từ recursive resolver thường là thời gian còn lại của bản ghi đang cache, không nhất thiết là TTL gốc trên authoritative server.

### 1.1. TTL áp dụng cho từng loại dữ liệu DNS

Các loại record thường gặp trong điều phối traffic:

| Record | Vai trò | Điểm cần chú ý khi cutover |
|---|---|---|
| A | Ánh xạ hostname sang IPv4 | Resolver có thể giữ IPv4 cũ đến khi TTL hết hạn |
| AAAA | Ánh xạ hostname sang IPv6 | Phải kiểm tra riêng; client có thể ưu tiên IPv6 và tiếp tục đi endpoint cũ |
| CNAME | Trỏ hostname sang hostname khác | CNAME và record đích có TTL riêng; cần xem toàn bộ chuỗi phân giải |
| ALIAS/ANAME hoặc record flattening | Cơ chế mở rộng của một số DNS provider để trỏ tới dịch vụ khác | TTL và cách cập nhật phụ thuộc nhà cung cấp; không mặc định giống CNAME chuẩn |
| NS | Chỉ định authoritative name server cho zone | Cache delegation có thể ảnh hưởng khi đổi nhà cung cấp hoặc nameserver |
| SOA | Thông tin quản trị zone, gồm tham số liên quan negative caching | Resolver dùng dữ liệu SOA để xác định thời gian cache câu trả lời âm theo chuẩn và cấu hình |

TTL được gắn với resource record set (RRset). Khi vận hành, hãy kiểm tra cả A và AAAA, CNAME chain, record alias của provider và delegation nếu có thay đổi vùng DNS hoặc nameserver.

### 1.2. TTL không đồng nghĩa thời gian cập nhật authoritative

Khi nhóm thay A record từ IP blue sang IP green, authoritative server có thể trả giá trị mới ngay sau khi thay đổi được publish. Các resolver đã cache giá trị cũ vẫn có thể trả IP blue cho đến khi cache hết hạn.

Hai hoạt động khác nhau cần được phân biệt:

- **Cập nhật zone authoritative:** thay đổi dữ liệu tại các DNS server có thẩm quyền và bảo đảm các server đó phục vụ cùng dữ liệu.
- **Hết hạn cache:** các recursive resolver và client ngừng dùng câu trả lời cũ sau khi TTL tương ứng hết hạn hoặc cache bị làm mới.

Nếu các authoritative nameserver chưa đồng bộ hoặc provider chưa hoàn tất publish, resolver có thể nhận dữ liệu khác nhau tùy server được hỏi. Đây là vấn đề triển khai zone/provider, khác với việc resolver giữ câu trả lời cũ theo TTL.

## 2. Những lớp cache ảnh hưởng tới thời gian chuyển

Một truy vấn từ ứng dụng đến hostname có thể đi qua nhiều lớp. Tùy hệ điều hành, runtime, trình duyệt, mạng doanh nghiệp và nhà cung cấp cloud, một số lớp có thể được bỏ qua hoặc thêm vào.

```mermaid
flowchart TD
    A[Ứng dụng / trình duyệt] --> B[Cache trong runtime hoặc thư viện DNS]
    B --> C[Stub resolver của hệ điều hành]
    C --> D[DNS forwarder hoặc cache của mạng nội bộ]
    D --> E[Recursive resolver của ISP / public DNS]
    E --> F[Authoritative DNS]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

### 2.1. Authoritative DNS

Authoritative server trả lời dữ liệu có thẩm quyền cho zone, chẳng hạn A/AAAA/CNAME. TTL được công bố ở đây. Khi thay record, cần xác minh tất cả authoritative nameserver đang trả cùng dữ liệu mới.

Lệnh xem danh sách NS và hỏi trực tiếp một authoritative server:

```bash
dig NS example.com
dig @ns1.example-dns.net api.example.com A +noall +answer
dig @ns1.example-dns.net api.example.com AAAA +noall +answer
```

Tên `ns1.example-dns.net` là ví dụ; thay bằng nameserver thực tế được trả về từ truy vấn NS.

### 2.2. Recursive resolver

Recursive resolver thay mặt client truy vấn DNS và cache câu trả lời. Đây có thể là resolver của ISP, DNS doanh nghiệp, public resolver hoặc resolver do cloud/VPC cung cấp.

Hai client ở hai mạng khác nhau có thể thấy IP khác nhau trong cùng thời điểm vì chúng hỏi các resolver có trạng thái cache khác nhau. Một số resolver có chính sách giới hạn TTL tối thiểu/tối đa hoặc phục vụ dữ liệu hết hạn trong thời gian sự cố theo cơ chế serve-stale. Vì vậy, TTL do authoritative công bố không luôn tạo ra một thời điểm chuyển đồng nhất trên toàn Internet.

### 2.3. Stub resolver và cache hệ điều hành

Ứng dụng thường gọi API phân giải tên của hệ điều hành. Stub resolver có thể sử dụng cache cục bộ, dịch vụ DNS nền hoặc forwarder do tổ chức cấu hình.

Ví dụ trên Windows:

```powershell
Resolve-DnsName api.example.com -Type A
Get-DnsClientCache
ipconfig /displaydns
```

`ipconfig /flushdns` có thể xóa cache DNS cục bộ để kiểm thử trên một máy do nhóm quản lý. Lệnh này không xóa cache của ISP, public resolver, proxy, CDN hoặc máy người dùng khác; không dùng việc flush cache trên máy vận hành để kết luận toàn bộ client đã chuyển.

### 2.4. Cache trong trình duyệt, runtime và ứng dụng

Trình duyệt, JVM, Node.js, .NET, thư viện HTTP hoặc ứng dụng có thể có hành vi cache riêng. Một số runtime dùng thời hạn cấu hình nội bộ; một số ứng dụng phân giải hostname một lần khi khởi động rồi giữ IP trong connection pool; một số HTTP client có DNS cache gắn với handler hoặc connection lifetime.

Khi điều tra client vẫn vào endpoint cũ, kiểm tra:

- Ứng dụng có lưu IP hoặc kết quả phân giải trong memory không?
- Runtime có TTL cache riêng hoặc chính sách refresh riêng không?
- HTTP client có giữ connection pool lâu hơn TTL DNS không?
- Proxy sidecar, service mesh hoặc outbound proxy có cache DNS không?
- Ứng dụng có cấu hình endpoint bằng IP cố định hoặc file hosts không?

Không giả định thay TTL trên DNS provider sẽ buộc mọi runtime lập tức phân giải lại hostname.

### 2.5. Connection pool và kết nối đang mở

DNS chỉ được dùng khi client cần phân giải hostname để thiết lập kết nối. Khi một TCP connection, HTTP keep-alive, HTTP/2, gRPC hoặc WebSocket đã mở, việc đổi DNS không tự chuyển kết nối đó sang IP mới.

Do đó, thời gian chuyển hoàn toàn còn phụ thuộc:

- Thời gian sống của connection pool và keep-alive.
- Cơ chế connection draining của load balancer.
- Thời hạn request, stream hoặc WebSocket.
- Khả năng reconnect/resume của client.
- Chính sách retry và DNS refresh của runtime.

Nếu connection tồn tại hàng giờ, hạ TTL xuống 30 giây không làm connection đó tự đóng sau 30 giây. Ứng dụng và load balancer phải có chính sách drain riêng.

## 3. TTL, cache dương và cache âm

### 3.1. Cache dương

Cache dương lưu câu trả lời có record, ví dụ hostname có A record. TTL của record quyết định thời gian resolver có thể dùng dữ liệu đó mà không truy vấn lại authoritative server.

Khi thay IP blue bằng IP green, resolver còn cache blue có thể tiếp tục trả IP blue trong phần TTL còn lại. Sau khi hết hạn, resolver truy vấn lại và nhận IP green nếu authoritative đã publish đồng nhất.

### 3.2. Cache âm (negative caching)

Cache âm lưu kết quả như `NXDOMAIN` (tên không tồn tại) hoặc `NODATA` (tên tồn tại nhưng không có loại record được hỏi). Negative caching giúp giảm truy vấn lặp lại khi tên hoặc record không tồn tại.

Thời gian cache âm được xác định từ thông tin SOA và quy tắc resolver, có thể chịu giới hạn riêng của resolver. Nếu nhóm tạo hostname green sau khi client đã truy vấn lúc record chưa tồn tại, một số resolver có thể tiếp tục trả `NXDOMAIN` cho đến khi negative cache hết hạn.

Vì vậy, khi tạo hostname mới cho release:

1. Tạo record và xác minh authoritative trả lời đúng trước khi công bố hostname cho client.
2. Kiểm tra resolver không còn trả kết quả âm từ lần truy vấn trước.
3. Không tạo record đúng thời điểm cutover rồi giả định tất cả client biết tên mới ngay.

### 3.3. CNAME chain và nhiều TTL

Ví dụ:

```text
api.example.com.       60   IN CNAME api-green.provider.net.
api-green.provider.net. 300 IN A     203.0.113.80
```

Resolver có thể cache CNAME và A record đích theo TTL riêng. Nếu chỉ giảm TTL CNAME nhưng record A đích vẫn còn cache lâu, thay đổi IP đích có thể chưa xuất hiện ngay như mong muốn. Cần kiểm tra từng mắt xích của chuỗi phân giải và các record A/AAAA thực tế.

### 3.4. Cache delegation và thay nameserver

Nếu thay đổi NS delegation hoặc chuyển DNS provider, resolver có thể giữ thông tin nameserver cũ theo TTL của NS/glue ở parent zone. Đây là một quy trình migration DNS riêng, có thể kéo dài hơn việc đổi A record của một hostname. Hãy chuẩn bị song song zone trên cả hệ thống cũ và mới, kiểm tra tính nhất quán trước khi đổi delegation, rồi duy trì hệ thống cũ trong thời gian cache delegation còn hiệu lực.

## 4. Ước lượng thời gian cutover từ TTL

### 4.1. Mô hình thời gian cơ bản

Giả sử trước cutover, resolver đã cache IP blue với TTL ban đầu \(T_{old}\). Sau khi authoritative đổi sang green, resolver đó có thể tiếp tục trả blue cho đến khi TTL cũ còn lại hết hạn.

Một ước lượng bảo thủ cho thời gian chờ cache cũ:

\[
T_{cache} \leq T_{old}
\]

Thời gian chuyển thực tế cần tính thêm các thành phần:

\[
T_{switch} \approx T_{publish} + T_{cache} + T_{client} + T_{connection}
\]

Trong đó:

- \(T_{publish}\): thời gian cập nhật và đồng bộ dữ liệu authoritative/provider.
- \(T_{cache}\): thời gian recursive resolver và các DNS cache trung gian còn dùng kết quả cũ.
- \(T_{client}\): thời gian cache riêng của runtime/ứng dụng hoặc lịch refresh hostname.
- \(T_{connection}\): thời gian kết nối hiện tại tiếp tục được sử dụng hoặc drain.

Đây là mô hình lập kế hoạch, không phải giới hạn trên tuyệt đối. Serve-stale, resolver áp dụng TTL floor, ứng dụng cache không tuân TTL hoặc connection sống vô hạn có thể khiến thời gian thực tế dài hơn.

### 4.2. Ví dụ với TTL 3600 giây

Giả sử `api.example.com` có TTL 3600 giây (1 giờ). Nhóm đổi A record từ IP blue sang IP green lúc 10:00.

- Resolver vừa cache blue lúc 09:59 có thể giữ blue gần 59 phút nữa.
- Resolver cache blue lúc 09:00 có thể đã hết TTL và sẽ nhận green ở lần truy vấn tiếp theo.
- Client đang giữ connection tới blue có thể tiếp tục gửi request trên connection đó sau khi DNS đã trả green.

Vì vậy, sau 10:00 có thể đồng thời tồn tại client vào blue và client vào green. Không nên tắt blue ngay sau khi authoritative record đã đổi.

### 4.3. Hạ TTL trước thời điểm release

Giả sử TTL hiện tại là 3600 giây và nhóm muốn dùng TTL 60 giây khi cutover:

1. Ít nhất một chu kỳ TTL cũ trước thời điểm cutover, đổi TTL từ 3600 xuống 60 giây.
2. Chờ tối thiểu hết TTL cũ để các resolver đang giữ record với TTL 3600 hết hạn.
3. Truy vấn nhiều recursive resolver và authoritative server để xác minh TTL còn lại đã ở mức mục tiêu.
4. Sau đó mới thay giá trị A/AAAA hoặc route tương ứng.
5. Giữ backend cũ trong thời gian quan sát đủ dài để các cache và kết nối cũ được xử lý.

Nếu đổi TTL từ 3600 xuống 60 giây và đồng thời đổi IP ngay, resolver đã cache record cũ vẫn có thể giữ nó theo TTL 3600 đã nhận trước đó. Việc giảm TTL không rút ngắn ngược thời hạn của cache đã tồn tại.

### 4.4. Phục hồi TTL sau release

Khi traffic đã ổn định trên endpoint mới và rollback window cho phép, nhóm có thể tăng TTL về mức thông thường để giảm truy vấn DNS. Tăng TTL không ảnh hưởng đến câu trả lời đã cache với TTL thấp trước đó; các resolver sẽ nhận TTL mới khi truy vấn lại.

Không tăng TTL quá sớm nếu còn khả năng phải đổi route hoặc rollback. TTL dài làm cho lần chuyển tiếp theo chậm hơn vì resolver mới sẽ cache record lâu hơn.

## 5. Thiết kế cutover và rollback bằng DNS

### 5.1. Chuẩn bị trước cutover

Trước release, cần:

- Xác định hostname, loại record, authoritative provider, recursive resolver phổ biến và TTL của từng record liên quan.
- Kiểm tra cả A và AAAA, CNAME chain, alias record, NS delegation và negative cache nếu hostname mới được tạo.
- Hạ TTL trước đủ lâu theo TTL cũ; xác minh TTL thực tế qua nhiều resolver.
- Khởi chạy endpoint green và kiểm tra health, capacity, TLS certificate, routing và dependency.
- Giữ blue hoạt động, có thể phục vụ request trong thời gian cache cũ còn tồn tại.
- Thiết lập metric tách theo hostname, IP, backend, version và release.
- Xác định ngưỡng cutover, điều kiện rollback và người có quyền quyết định.

### 5.2. Trình tự cutover

1. **Preflight:** xác nhận green Ready/healthy, có đủ capacity, dữ liệu tương thích và TLS đúng hostname.
2. **Giảm TTL trước:** hạ TTL theo kế hoạch và chờ TTL cũ hết hạn.
3. **Đổi authoritative record:** cập nhật A/AAAA/CNAME hoặc cấu hình DNS routing sang green.
4. **Xác minh authoritative:** hỏi từng authoritative nameserver và xác nhận câu trả lời nhất quán.
5. **Theo dõi recursive resolver:** truy vấn một số resolver public, ISP hoặc doanh nghiệp đại diện; quan sát TTL còn lại và IP trả về.
6. **Theo dõi traffic thực:** dùng log/load balancer metric để xem request còn đến blue hay không và lỗi trên green.
7. **Drain blue:** chỉ bắt đầu giảm capacity khi traffic mới đã chuyển, connection cũ đã drain và các chỉ số đạt điều kiện.
8. **Giữ rollback window:** duy trì blue hoặc khả năng tái tạo blue trong thời hạn đã xác định.

### 5.3. Rollback DNS

Nếu green gặp lỗi, có thể đổi authoritative record trở lại blue. Tuy nhiên, resolver đã cache IP green có thể tiếp tục trả green cho đến khi TTL của câu trả lời green hết hạn. Nếu TTL green là 60 giây, phần lớn resolver tuân TTL có thể làm mới trong khoảng đó; nhưng cache riêng, serve-stale và connection đang mở vẫn có thể kéo dài thời gian.

Quy trình rollback:

1. Đưa authoritative record về IP/hostname blue.
2. Xác minh các authoritative server trả blue.
3. Theo dõi resolver và log để xác định client vẫn nhận green.
4. Giữ green phục vụ hoặc trả lỗi có kiểm soát trong khi cache cũ còn tồn tại nếu có thể.
5. Xác nhận blue đủ capacity nhận lại traffic và dependency không quá tải.
6. Đối soát dữ liệu, request và side effect đã phát sinh trên green.
7. Chỉ dừng green khi không còn traffic hợp lệ và các kết nối đã được xử lý.

**Điểm quan trọng:** đổi TTL sau khi rollback không xóa cache green đã tồn tại. Resolver đã cache green với TTL 300 giây có thể giữ nó đến khi 300 giây đó hết, dù authoritative đã được đổi về blue và TTL mới được hạ xuống 30 giây.

### 5.4. Không dùng DNS làm công cụ chuyển traffic chính xác theo phần trăm

Một số DNS provider hỗ trợ weighted record hoặc geo/latency routing. Tuy nhiên, weight thường quyết định câu trả lời cho truy vấn DNS, không phải tỷ lệ request HTTP trên toàn bộ người dùng.

Ví dụ cấu hình 90/10 không đảm bảo chính xác 90% request vào blue và 10% request vào green vì:

- Một recursive resolver có thể cache một câu trả lời và dùng cho nhiều client phía sau.
- Resolver có lượng người dùng khác nhau; số client sau mỗi resolver không đồng đều.
- Client có thể cache riêng hoặc giữ connection lâu.
- Truy vấn A và AAAA, vị trí địa lý, ECS và thuật toán provider có thể ảnh hưởng kết quả.

Nếu cần Canary theo phần trăm request hoặc cohort người dùng, dùng gateway, load balancer, ingress hoặc service mesh có weighted routing theo request. DNS phù hợp hơn cho chuyển hostname/endpoint ở mức phân giải tên và cần chấp nhận thời gian hội tụ.

## 6. Ví dụ lệnh kiểm tra DNS

### 6.1. Hỏi nhiều recursive resolver

```bash
dig @1.1.1.1 api.example.com A +noall +answer
dig @8.8.8.8 api.example.com A +noall +answer
dig @9.9.9.9 api.example.com A +noall +answer
dig @1.1.1.1 api.example.com AAAA +noall +answer
```

Các địa chỉ resolver trên là ví dụ public DNS. Trong môi trường thực tế, cần kiểm tra cả resolver nội bộ, VPN, VPC/VNet và DNS forwarder doanh nghiệp mà ứng dụng thật đang dùng.

### 6.2. Kiểm tra authoritative và chuỗi CNAME

```bash
dig NS example.com
dig +trace api.example.com A
dig api.example.com A +noall +answer
dig api.example.com AAAA +noall +answer
dig api.example.com CNAME +noall +answer
```

`+trace` giúp xem đường phân giải từ root/delegation đến authoritative. Nó không thay thế việc hỏi trực tiếp từng authoritative nameserver hoặc kiểm tra cache của recursive resolver.

### 6.3. Kiểm tra trên Windows

```powershell
Resolve-DnsName api.example.com -Type A -Server 1.1.1.1
Resolve-DnsName api.example.com -Type A -Server 8.8.8.8
Resolve-DnsName api.example.com -Type AAAA
Get-DnsClientCache
```

Nếu cần thử kết nối tới một IP cụ thể mà không phụ thuộc cache DNS, `curl` hỗ trợ ánh xạ hostname sang địa chỉ chỉ cho request kiểm thử:

```bash
curl --resolve api.example.com:443:203.0.113.80 https://api.example.com/health
```

Lệnh này vẫn gửi hostname đúng trong URL để kiểm tra Host header và TLS SNI; nó không thay đổi DNS toàn hệ thống. Thay địa chỉ ví dụ bằng IP có thể truy cập trong lab của bạn.

### 6.4. Quan sát thời gian chuyển từ log

DNS query không cho biết toàn bộ client đang dùng IP nào. Cần đối chiếu với log/load balancer:

- Thêm trường `backend_ip`, `target_group`, `version` hoặc `pod` vào access log.
- Theo dõi request theo IP backend và hostname.
- So sánh lượng request blue/green theo phút.
- Ghi nhận lỗi TLS, timeout, connection reset và retry.
- Theo dõi số connection còn mở trên backend cũ.

Khi traffic blue giảm về 0, xác minh không còn client hợp lệ hoặc tác vụ nền cần endpoint cũ trước khi dừng nó. Một số health check, monitor hoặc client cố định IP có thể tiếp tục truy cập blue; cần phân biệt traffic vận hành với traffic người dùng.

## 7. Ảnh hưởng của DNS trong Kubernetes và cloud

### 7.1. DNS trong Kubernetes

Trong cluster, Pod thường dùng DNS service của cluster (ví dụ CoreDNS) để phân giải Service name và hostname bên ngoài. CoreDNS có thể cache câu trả lời nếu cấu hình plugin cache; thời hạn cache thực tế phụ thuộc TTL upstream, cấu hình `cache`, giới hạn min/max và negative caching.

Một số điểm cần kiểm tra:

- Service name nội bộ như `api.prod.svc.cluster.local` thường trỏ đến ClusterIP ổn định; thay Pod backend phía sau Service không cần thay DNS record của client.
- Headless Service trả về địa chỉ Pod; client có thể cache IP Pod và cần xử lý Pod replacement/TTL phù hợp.
- `ExternalName` trả CNAME; client và resolver cần tiếp tục phân giải hostname đích.
- CoreDNS cache có thể giữ câu trả lời dương/âm theo cấu hình; kiểm tra Corefile và metric cache nếu nghi ngờ stale answer.
- JVM hoặc ứng dụng có DNS cache riêng có thể giữ địa chỉ lâu hơn CoreDNS.

Nếu chuyển traffic giữa hai Deployment trong cùng cluster, Service selector hoặc service mesh thường phù hợp hơn đổi DNS cho mỗi phiên bản. DNS chủ yếu định vị Service; traffic shifting chi tiết nên thực hiện ở lớp routing có khả năng điều khiển request.

### 7.2. DNS trong cloud

Cloud DNS có thể kết hợp record alias, health check, failover, geo routing hoặc latency routing. Hành vi TTL có thể khác theo loại record và provider. Một số alias record trỏ tới load balancer dùng TTL do provider quản lý; một số hệ thống trả IP thay đổi theo health hoặc vị trí resolver.

Khi lập kế hoạch, kiểm tra:

- TTL cấu hình và TTL thực tế được trả.
- Health check có tác động tới câu trả lời DNS hay chỉ trạng thái backend.
- Resolver của VPC/VNet có cache riêng hoặc forward đến resolver doanh nghiệp không.
- Weighted routing áp dụng theo truy vấn hay có cơ chế request-level riêng.
- DNS failover có serve-stale, fail-open hoặc fail-closed behavior nào.
- Thời gian propagation, quota API và lịch sử thay đổi record.

### 7.3. CDN, proxy và service mesh

CDN có thể cache nội dung HTTP độc lập với DNS TTL. Reverse proxy hoặc service mesh có thể giữ DNS upstream theo TTL riêng hoặc dùng refresh interval cấu hình. Vì vậy, thay DNS record không đảm bảo cache HTTP bị purge hoặc proxy đổi upstream ngay.

Phân biệt rõ:

- DNS cache: ánh xạ tên sang địa chỉ.
- HTTP cache/CDN cache: lưu response theo cache key và HTTP cache headers.
- Upstream discovery cache: proxy lưu danh sách endpoint của dịch vụ.
- Connection pool: tái sử dụng kết nối đến endpoint đã chọn.

Nếu lỗi do response cũ, kiểm tra `Cache-Control`, `Age`, CDN invalidation và cache key. Nếu lỗi do proxy gọi backend cũ, kiểm tra resolver/upstream refresh của proxy. Không dùng thay đổi DNS TTL để xử lý mọi dạng cache.

## 8. Lập kế hoạch cutover và rollback có số đo

### 8.1. Bảng kế hoạch mẫu

| Mốc | Hành động | Bằng chứng cần có |
|---|---|---|
| T-24 giờ (ví dụ) | Hạ TTL từ 3600 xuống 60 giây | Authoritative và recursive resolver phản ánh TTL mục tiêu; đã qua TTL cũ |
| T-30 phút | Xác minh green, TLS, health, capacity và metric | Smoke test đạt; không còn drift hoặc lỗi nghiêm trọng |
| T0 | Đổi A/AAAA hoặc routing record sang green | Tất cả authoritative nameserver trả dữ liệu mới |
| T+1 đến T+5 phút | Theo dõi resolver và traffic thực | Tỷ lệ request green tăng; blue còn phục vụ cache cũ |
| Trong rollback window | Giữ blue sẵn sàng | Capacity, dữ liệu và kết nối cho phép quay lại |
| Khi có lỗi | Đổi record về blue, xác minh và đối soát | Resolver dần nhận blue; blue nhận lại traffic an toàn |
| Kết thúc | Tăng TTL và gỡ blue theo phê duyệt | Traffic cũ đã hết, connection drain xong, release được chấp nhận |

Mốc thời gian chỉ là ví dụ. Nếu TTL cũ là 24 giờ, hạ TTL trước 24 giờ; nếu provider có TTL floor 300 giây, cấu hình 60 giây không nhất thiết tạo hiệu lực 60 giây ở mọi resolver. Dùng số đo thực tế để quyết định.

### 8.2. Tính cửa sổ giữ backend cũ

Thời gian giữ blue nên bao phủ:

1. TTL còn lại lớn nhất mà client/resolver có thể đang giữ.
2. Thời gian cache riêng của runtime hoặc proxy đã được xác nhận.
3. Thời gian connection dài nhất được phép tồn tại hoặc thời gian drain.
4. Thời gian retry/reconnect của client.
5. Khoảng dự phòng cho resolver không tuân thủ TTL, serve-stale hoặc client cố định IP.

Không phải lúc nào cũng có thể biết chính xác giá trị lớn nhất của tất cả client. Với dịch vụ quan trọng, giữ blue theo một cửa sổ bảo thủ đã thỏa thuận, đồng thời quan sát traffic và chuẩn bị khả năng tái tạo backend nếu không thể giữ lâu.

### 8.3. Chọn TTL theo mục tiêu vận hành

TTL ngắn giúp thay đổi DNS được nhận biết nhanh hơn trong điều kiện resolver tuân TTL, nhưng làm tăng số truy vấn tới DNS provider và có thể tăng độ nhạy với sự cố authoritative. TTL dài giảm truy vấn và tận dụng cache tốt hơn, nhưng làm chậm cutover/rollback.

| Bối cảnh | Cách chọn TTL |
|---|---|
| Hostname ít thay đổi, endpoint ổn định | TTL dài hơn để tận dụng cache và giảm query |
| Release có lịch cutover biết trước | Hạ TTL trước đủ lâu, giữ thấp qua cutover và rollback window |
| Failover cần phản ứng nhanh | TTL thấp có thể hỗ trợ nhưng phải kết hợp health check, load balancer và connection handling |
| Resolver/client khó kiểm soát | Không dựa riêng vào TTL; giữ endpoint cũ và dùng lớp routing có khả năng chuyển nhanh hơn |
| DNS provider áp dụng TTL tối thiểu | Chọn theo TTL hiệu lực thực tế và đo resolver, không chỉ theo giá trị cấu hình |

## 9. Bài thực hành: đo DNS cache và thời gian chuyển

Thực hiện trong lab hoặc staging với hostname thử nghiệm. Không thay DNS production khi chưa có release window và phê duyệt.

1. **Dựng hai endpoint.** Tạo backend blue và green có nội dung response nhận diện được; bật access log theo backend/version.
2. **Tạo hostname thử nghiệm.** Cấu hình A/AAAA hoặc CNAME với TTL 300 giây; kiểm tra authoritative và recursive resolver.
3. **Lấy baseline cache.** Truy vấn từ nhiều resolver, ghi IP và TTL còn lại; lặp lại sau các khoảng thời gian khác nhau.
4. **Hạ TTL.** Đổi TTL từ 300 xuống 30 giây trước cutover; chờ ít nhất TTL cũ và xác minh resolver đã nhận TTL thấp.
5. **Chuyển record.** Đổi authoritative record từ blue sang green; ghi thời điểm publish và kết quả từ từng resolver.
6. **Quan sát client.** Tạo client dùng DNS hệ điều hành, client có runtime cache và client giữ connection lâu; so sánh thời điểm mỗi client nhận green.
7. **Đo traffic.** Theo dõi access log blue/green, connection còn mở, lỗi và retry. Phân biệt resolver trả IP mới với request thực tế đã vào green.
8. **Diễn tập rollback.** Đổi record về blue; ghi thời gian resolver và client quay lại blue, giữ green phục vụ trong lúc cache cũ còn hiệu lực.
9. **Kiểm tra cache âm.** Truy vấn hostname chưa tồn tại, sau đó tạo record; quan sát thời gian resolver hết `NXDOMAIN` theo negative TTL.
10. **Báo cáo.** Tính thời gian publish, cache hội tụ, client refresh, connection drain và tổng thời gian chuyển/rollback.

Bảng kết quả:

| Chỉ số | Kết quả |
|---|---|
| TTL ban đầu / TTL sau khi hạ | … |
| Thời điểm hạ TTL / thời điểm cutover | … |
| TTL còn lại lớn nhất quan sát trước cutover | … |
| Thời gian authoritative đồng bộ | … |
| Thời gian resolver đầu tiên nhận IP mới | … |
| Thời gian resolver cuối cùng quan sát nhận IP mới | … |
| Thời gian runtime/app cache refresh | … |
| Thời gian connection cũ kết thúc | … |
| Tỷ lệ request blue/green theo phút | … |
| Số lỗi, timeout và retry trong cutover | … |
| Thời gian rollback authoritative / resolver / client | … |
| Negative cache TTL quan sát | … |
| Thời điểm an toàn để gỡ backend cũ | … |

**Tiêu chí hoàn thành:** người học giải thích được TTL và các lớp cache; chứng minh được việc hạ TTL phải diễn ra trước cutover ít nhất một chu kỳ TTL cũ; phân biệt resolver đã nhận IP mới với client đã chuyển kết nối; đo được thời gian cutover và rollback; và xác định được cửa sổ giữ backend cũ bằng bằng chứng quan sát.

## 10. Checklist trước khi chuyển traffic bằng DNS

- [ ] Đã liệt kê hostname và toàn bộ record A, AAAA, CNAME, alias liên quan.
- [ ] Đã kiểm tra TTL của record đích trong CNAME chain và delegation nếu có.
- [ ] Đã xác minh authoritative nameserver trả dữ liệu nhất quán.
- [ ] Đã xác định recursive resolver, forwarder và cache client quan trọng.
- [ ] Đã hạ TTL trước cutover đủ một chu kỳ TTL cũ và xác minh TTL thực tế.
- [ ] Đã kiểm tra negative caching nếu hostname/record mới được tạo.
- [ ] Green Ready, có đủ capacity, TLS certificate và dependency.
- [ ] Blue vẫn phục vụ được trong thời gian cache cũ còn tồn tại.
- [ ] Có metric/log nhận diện backend và version; quan sát được traffic thực.
- [ ] Đã tính connection pool, HTTP/2, WebSocket và thời gian drain.
- [ ] Rollback record, người thao tác và điều kiện kích hoạt đã được xác định.
- [ ] Có kế hoạch đối soát dữ liệu và side effect sau khi đổi tuyến.
- [ ] Chỉ gỡ blue khi cache, connection và traffic cũ đã được xử lý theo rollback window.
- [ ] TTL sẽ được tăng lại sau khi release ổn định và hết nhu cầu chuyển nhanh.

**Nguyên tắc vận hành:** TTL giúp ước lượng thời gian cache DNS, còn thời gian chuyển traffic thực tế do cả resolver, client, runtime, proxy và connection quyết định. Hãy hạ TTL trước release, đo phản hồi ở nhiều lớp, giữ endpoint cũ đủ lâu và chỉ kết thúc cutover khi log cùng metric xác nhận traffic đã chuyển an toàn.
