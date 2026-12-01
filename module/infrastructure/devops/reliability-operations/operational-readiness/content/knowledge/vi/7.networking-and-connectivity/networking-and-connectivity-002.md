# Xác minh phân giải DNS và hành vi khi bản ghi thay đổi

DNS (Domain Name System) chuyển tên miền hoặc tên dịch vụ thành thông tin mà máy khách dùng để kết nối, chẳng hạn địa chỉ IPv4, IPv6 hoặc một tên đích khác. Một dịch vụ production có thể có ứng dụng khỏe mạnh, đủ tài nguyên và load balancer hoạt động bình thường nhưng người dùng vẫn không truy cập được nếu DNS trả lời sai, resolver không truy cập được, cache giữ dữ liệu cũ hoặc thay đổi bản ghi chưa được kiểm tra.

Trong đánh giá mức sẵn sàng vận hành, đội ngũ cần chứng minh rằng tên dịch vụ được phân giải đúng từ những môi trường và mạng thực tế; các bản ghi có owner, TTL và mục đích rõ ràng; thay đổi được triển khai có kiểm soát; và có thể phát hiện, xử lý lỗi DNS. Đặc biệt, phải hiểu thời gian cache và hành vi của ứng dụng sau khi bản ghi đổi. Việc cập nhật một bản ghi tại DNS provider không có nghĩa mọi máy khách lập tức sử dụng địa chỉ mới.

Bài học này trình bày đường đi của một truy vấn DNS, cách kiểm tra các loại bản ghi, vai trò của authoritative name server và recursive resolver, cách TTL và cache ảnh hưởng đến thay đổi, cùng quy trình xác minh trước và sau khi cập nhật. Các nội dung này hỗ trợ Operational Readiness Review (ORR) bằng bằng chứng có thể lặp lại và truy xuất.

## 1. DNS trong luồng truy cập dịch vụ

### 1.1. Tên dịch vụ và địa chỉ đích

Người dùng thường truy cập bằng tên như `api.example.com` thay vì ghi nhớ địa chỉ IP. Ứng dụng hoặc hệ điều hành gửi truy vấn DNS để tìm câu trả lời phù hợp. Với bản ghi A, câu trả lời thường là địa chỉ IPv4; với AAAA là địa chỉ IPv6; với CNAME, tên được trỏ tới một tên chuẩn khác cần được phân giải tiếp.

DNS chỉ giải quyết bước tìm đích. Sau khi nhận địa chỉ, máy khách còn phải thiết lập kết nối mạng, hoàn tất TLS nếu dùng HTTPS, vượt qua xác thực và nhận phản hồi ứng dụng. Vì vậy, một truy vấn DNS thành công chưa chứng minh toàn bộ dịch vụ truy cập được. Ngược lại, một ứng dụng kiểm tra bằng IP có thể hoạt động trong khi tên miền dành cho người dùng đang lỗi.

### 1.2. Đường đi cơ bản của truy vấn

Một truy vấn thường đi qua các thành phần sau:

1. **Ứng dụng hoặc thư viện resolver:** yêu cầu phân giải hostname. Ứng dụng có thể có cache riêng hoặc dùng resolver của hệ điều hành.
2. **Stub resolver của hệ điều hành:** kiểm tra cache cục bộ và chuyển truy vấn tới recursive resolver được cấu hình.
3. **Recursive resolver:** tìm câu trả lời trong cache; nếu chưa có, truy vấn các máy chủ DNS theo hệ thống phân cấp.
4. **Root name server:** chỉ dẫn resolver tới name server của top-level domain như `.com` hoặc `.vn`.
5. **TLD name server:** chỉ dẫn tới authoritative name server của zone chứa tên miền.
6. **Authoritative name server:** trả lời dữ liệu có thẩm quyền cho zone, ví dụ địa chỉ hoặc CNAME của hostname được hỏi.
7. **Recursive resolver và máy khách:** trả kết quả về, thường kèm TTL để các lớp cache biết thời gian lưu câu trả lời.

Trong nhiều mạng doanh nghiệp, máy khách không truy vấn trực tiếp resolver công cộng. Nó có thể dùng DNS forwarder nội bộ, resolver của VPN, resolver trong VPC/VNet hoặc DNS do Kubernetes cung cấp. Vì vậy, cần kiểm tra từ đúng vị trí chạy dịch vụ và vị trí người dùng, không chỉ từ laptop của kỹ sư.

```mermaid
flowchart TD
    A[Ứng dụng / stub resolver] --> B[Recursive resolver]
    B -->|Cache hit| H[Trả lời đã cache]
    B -->|Cache miss| C[Root name server]
    C --> D[TLD name server]
    D --> E[Authoritative name server]
    E --> F[Record trong zone]
    F --> B
    H --> G[Ứng dụng kết nối tới đích]
    B --> G
```

Sơ đồ mô tả luồng khái quát. Resolver thực tế có thể dùng forwarder, cache trung gian, DNS over HTTPS hoặc DNS over TLS theo cấu hình. Điều cần xác minh là resolver nào đang được máy khách sử dụng và câu trả lời nào thực sự được trả về.

### 1.3. Authoritative DNS và recursive DNS

Authoritative name server lưu và phục vụ dữ liệu của một zone. Đây là nơi quản lý các record như A, AAAA, CNAME, MX, TXT, NS, SOA và CAA. Một zone có thể có nhiều authoritative server để tăng tính sẵn sàng; các server phải có dữ liệu nhất quán theo cơ chế cập nhật hoặc truyền zone của nhà cung cấp.

Recursive resolver thay mặt máy khách tìm câu trả lời. Resolver có thể thuộc ISP, doanh nghiệp, nhà cung cấp cloud hoặc được triển khai trong mạng riêng. Nó lưu cache để giảm độ trễ và tải truy vấn. Cache này có thể tiếp tục trả địa chỉ cũ cho tới khi TTL hết hạn, hoặc lâu hơn nếu resolver có chính sách serve-stale hay giới hạn TTL riêng.

Khi điều tra, cần phân biệt hai câu hỏi: authoritative server hiện công bố dữ liệu gì, và resolver mà máy khách đang sử dụng hiện trả dữ liệu gì. Nếu authoritative đã có record mới nhưng recursive resolver vẫn trả record cũ, nguyên nhân có thể là cache chưa hết hạn hoặc đường truy vấn đang đi tới một zone/resolver khác.

## 2. Các loại bản ghi cần nhận diện

| Loại record | Mục đích | Điểm cần xác minh |
|---|---|---|
| A | Ánh xạ hostname sang IPv4 | Địa chỉ có đúng môi trường, vùng và endpoint dự kiến không |
| AAAA | Ánh xạ hostname sang IPv6 | IPv6 có được phục vụ và định tuyến thực sự không |
| CNAME | Bí danh trỏ tới hostname chuẩn khác | Chuỗi CNAME có hợp lệ, không tạo vòng lặp và đích còn hoạt động không |
| ALIAS/ANAME hoặc record tương đương của provider | Cho phép ánh xạ tên ở apex tới đích động theo cách riêng của provider | Hành vi phụ thuộc nhà cung cấp; cần xác minh kết quả A/AAAA mà resolver nhận được |
| NS | Chỉ định authoritative name server của zone | Delegation tại parent zone có khớp với name server đang quản lý không |
| SOA | Thông tin quản trị zone, serial và các timer | Serial được cập nhật; refresh/retry/expire và negative-cache TTL phù hợp không |
| MX | Chỉ định mail exchanger | Ưu tiên và hostname đích có đúng không |
| TXT | Lưu văn bản, thường dùng cho xác minh và chính sách email | Giá trị có đầy đủ, đúng cú pháp và không bị chia/sai khi cập nhật không |
| CAA | Giới hạn CA được phép cấp chứng thư cho domain | Chính sách có cho phép CA đang dùng cấp hoặc gia hạn chứng thư không |
| SRV | Công bố hostname, port và priority/weight của dịch vụ | Client có hỗ trợ SRV và record có khớp port/target không |
| PTR | Ánh xạ địa chỉ IP ngược về tên | Reverse zone có được quản lý bởi đúng bên sở hữu dải IP không |

Không phải ứng dụng nào cũng dùng tất cả loại record. Kiểm kê nên tập trung vào record thực sự ảnh hưởng tới luồng dịch vụ, chứng thư, email, xác minh quyền sở hữu hoặc tích hợp nền tảng.

### 2.1. Zone apex và CNAME

Zone apex là tên gốc của zone, ví dụ `example.com`. Theo quy tắc DNS truyền thống, CNAME không thể cùng tồn tại với các record khác tại cùng một owner name, vì vậy nhiều nhà cung cấp không cho đặt CNAME trực tiếp ở apex. Một số provider hỗ trợ ALIAS, ANAME hoặc CNAME flattening để cung cấp hành vi tương tự nhưng đó là tính năng riêng của nhà cung cấp.

Khi thay đổi apex, cần xác minh loại record mà control plane hiển thị và câu trả lời A/AAAA mà resolver thực tế nhận được. Không giả định record alias của provider hoạt động giống hệt CNAME tiêu chuẩn.

### 2.2. Chuỗi CNAME

Một hostname có thể trỏ qua nhiều CNAME trước khi tới A/AAAA. Mỗi mắt xích có thể có TTL và trạng thái riêng. Chuỗi dài làm tăng số lần truy vấn và tạo thêm điểm có thể lỗi. Cần kiểm tra đích cuối, tránh vòng lặp, tránh trỏ tới hostname đã ngừng hoạt động và xác định owner cho cả tên trung gian do nhà cung cấp quản lý.

### 2.3. Split-horizon DNS

Split-horizon DNS trả lời khác nhau tùy nguồn truy vấn hoặc mạng. Ví dụ, `api.internal.example` có thể trả địa chỉ private trong VPN/VPC nhưng không được công bố ra Internet; tên public có thể trả load balancer public. Đây là hành vi có chủ đích trong nhiều hệ thống, nhưng dễ gây nhầm lẫn khi kiểm thử từ mạng không đúng.

Hồ sơ dịch vụ cần mô tả view nội bộ và bên ngoài, resolver tương ứng, mạng/VPN cần thiết và kết quả mong đợi. Không xem hai câu trả lời khác nhau là lỗi nếu chúng đúng với chính sách split-horizon; đồng thời không để view nội bộ vô tình công bố địa chỉ hoặc dịch vụ nhạy cảm ra bên ngoài.

## 3. TTL, cache và thời gian hiệu lực của thay đổi

### 3.1. TTL là gì?

TTL (Time To Live) là thời gian một câu trả lời DNS có thể được cache trước khi resolver cần xác minh lại. TTL thường được biểu diễn bằng giây. Ví dụ TTL 300 cho phép resolver cache câu trả lời khoảng 5 phút.

TTL không phải lời hứa rằng mọi máy khách sẽ đổi địa chỉ chính xác sau từng ấy giây. Một số ứng dụng, runtime, proxy, service mesh hoặc hệ điều hành có cache riêng; một số resolver áp dụng giới hạn TTL tối thiểu/tối đa hoặc serve dữ liệu cũ khi upstream không truy cập được. Kết nối TCP/TLS đã thiết lập cũng có thể tiếp tục dùng địa chỉ cũ sau khi DNS đã thay đổi.

### 3.2. Các lớp cache

Khi thay đổi record, cần xét các lớp sau:

- Cache trong thư viện hoặc runtime của ứng dụng.
- Cache của hệ điều hành hoặc local DNS forwarder.
- Cache của recursive resolver nội bộ, ISP hoặc public DNS.
- Cache tại proxy, service mesh, CDN hoặc thành phần điều phối kết nối.
- Connection pool, keep-alive hoặc kết nối đã mở trước khi record thay đổi.

Do đó, kiểm tra bằng `dig` trên một máy không đủ để kết luận mọi client đã nhận record mới. Cần kiểm tra resolver thực tế của từng môi trường và hành vi kết nối của ứng dụng sau khi thay đổi.

### 3.3. TTL của record và negative caching

Resolver có thể cache cả kết quả không tồn tại như NXDOMAIN hoặc không có dữ liệu phù hợp cho loại truy vấn. Negative caching thường được điều khiển bởi thông tin trong SOA và chính sách resolver. Nếu hostname mới vừa được tạo nhưng client trước đó đã truy vấn và nhận NXDOMAIN, một số client có thể tiếp tục thấy lỗi cho tới khi negative cache hết hạn.

Điều này quan trọng khi tạo hostname mới, đổi delegation hoặc chuyển một record từ trạng thái không tồn tại sang có dữ liệu. Nên kiểm tra cả kết quả dương và âm trong kế hoạch thay đổi, đặc biệt khi tên mới đã được ứng dụng truy vấn trước khi record được tạo.

### 3.4. TTL không thay thế kế hoạch rollout

Giảm TTL trước khi chuyển endpoint có thể rút ngắn thời gian cache giữ địa chỉ cũ, nhưng phải thực hiện trước đủ lâu để các resolver đang giữ TTL cũ hết hạn. Nếu giảm TTL ngay sát thời điểm chuyển, resolver đã cache giá trị cũ vẫn có thể giữ nó tới hết TTL trước đó.

Ngoài ra, cần biết provider có áp dụng TTL tối thiểu hay không, resolver có ép TTL hay không và ứng dụng có cache lâu hơn DNS hay không. Nếu không kiểm soát được các lớp cache, phải thiết kế giai đoạn chuyển tiếp trong đó cả endpoint cũ và mới cùng hoạt động.

## 4. Kiểm tra phân giải DNS

### 4.1. Kiểm tra từ đúng môi trường

Trước tiên xác định máy khách đang dùng resolver nào. Kiểm tra từ:

- Máy hoặc container chạy dịch vụ.
- Pod hoặc workload trong Kubernetes, nếu ứng dụng chạy trong cluster.
- Mạng văn phòng, VPN hoặc VPC/VNet mà người dùng nội bộ sử dụng.
- Mạng Internet bên ngoài nếu hostname public phục vụ khách hàng.
- Vùng hoặc site dự phòng nếu có chiến lược multi-region/DR.

Kết quả có thể khác nhau giữa các vị trí do split-horizon, forwarding rule, private zone, cache hoặc policy mạng. Ghi lại resolver, thời điểm, môi trường và hostname khi thu thập bằng chứng.

### 4.2. Dùng công cụ trên Linux và macOS

`dig` cho phép chỉ định loại record, resolver và truy vấn trực tiếp authoritative server.

```bash
# Hỏi resolver mặc định về IPv4
dig api.example.com A

# Kiểm tra IPv6
dig api.example.com AAAA

# Kiểm tra alias và chuỗi phân giải
dig api.example.com CNAME
dig +trace api.example.com

# Hỏi một recursive resolver cụ thể
dig @1.1.1.1 api.example.com A

# Hỏi authoritative server cụ thể
dig @ns1.example-dns.net api.example.com A

# Chỉ hiển thị câu trả lời và TTL
dig +noall +answer api.example.com A

# Kiểm tra NS và SOA của zone
dig example.com NS
dig example.com SOA
```

`+trace` giúp quan sát quá trình phân cấp từ root tới authoritative server. Truy vấn trực tiếp authoritative server giúp xác minh dữ liệu zone, còn truy vấn recursive resolver cho biết client có thể nhận được câu trả lời nào từ resolver đó. Không phải môi trường nào cũng cho phép truy vấn trực tiếp root hoặc authoritative server; firewall có thể giới hạn DNS UDP/TCP port 53.

### 4.3. Dùng PowerShell trên Windows

`Resolve-DnsName` hỗ trợ truy vấn record và chỉ định DNS server:

```powershell
# A và AAAA theo resolver mặc định
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA

# Chỉ định DNS resolver
Resolve-DnsName api.example.com -Type A -Server 10.0.0.53

# Kiểm tra các record của zone
Resolve-DnsName example.com -Type NS
Resolve-DnsName example.com -Type SOA
Resolve-DnsName example.com -Type CAA

# Kiểm tra cache cục bộ (quyền và khả năng tùy hệ điều hành)
Get-DnsClientCache

# Xóa cache client để phục vụ kiểm tra có kiểm soát
Clear-DnsClientCache
```

Chỉ xóa cache khi có mục đích kiểm thử rõ ràng. Xóa cache cục bộ có thể làm thay đổi kết quả điều tra và không xóa cache của recursive resolver hoặc cache riêng của ứng dụng. Hãy lưu kết quả trước khi xóa nếu đang điều tra sự cố.

### 4.4. Dùng nslookup khi công cụ khác không có sẵn

```text
nslookup api.example.com
nslookup -type=A api.example.com 10.0.0.53
nslookup -type=NS example.com
nslookup -type=SOA example.com
```

`nslookup` hữu ích cho kiểm tra nhanh, nhưng khi cần phân tích TTL, flags, authority section, DNSSEC hoặc trace, `dig` thường cung cấp thông tin chi tiết hơn.

### 4.5. Đọc kết quả DNS

Khi xem kết quả, chú ý:

- **Status:** `NOERROR`, `NXDOMAIN`, `SERVFAIL`, `REFUSED` hoặc timeout. Chúng chỉ ra các tình trạng khác nhau.
- **Answer:** record trả về, hostname đích, địa chỉ và TTL.
- **Authority:** thông tin authoritative hoặc SOA có thể hữu ích khi không có câu trả lời.
- **Additional:** dữ liệu bổ sung, ví dụ địa chỉ của name server.
- **Flags:** `AA` cho biết câu trả lời có thẩm quyền; `RD` và `RA` liên quan tới recursion; `AD` có thể thể hiện dữ liệu được resolver xác thực DNSSEC.
- **Server:** resolver đã trả lời truy vấn.
- **Query time:** thời gian truy vấn, cần so sánh trong cùng điều kiện và nhiều lần.

Không suy luận rằng `NOERROR` luôn có nghĩa hostname có địa chỉ. Một truy vấn có thể thành công nhưng không có record thuộc loại được hỏi (NODATA). Cần phân biệt NODATA với NXDOMAIN: tên không tồn tại và tên tồn tại nhưng không có dữ liệu cho loại record đó là hai trường hợp khác nhau.

### 4.6. Xác minh DNSSEC khi được sử dụng

DNSSEC cho phép resolver xác minh tính xác thực và toàn vẹn của dữ liệu DNS thông qua chữ ký và chuỗi tin cậy. Khi zone dùng DNSSEC, thay đổi record hoặc key cần tuân thủ quy trình ký và rollover. Sai DS record tại parent, chữ ký hết hạn hoặc DNSKEY/RRSIG không khớp có thể khiến validating resolver trả SERVFAIL dù dữ liệu record nhìn đúng ở authoritative server.

Nếu nghi ngờ lỗi DNSSEC, so sánh kết quả từ validating và non-validating resolver theo quy trình điều tra được phê duyệt, kiểm tra DS/DNSKEY/RRSIG và trạng thái ký zone. Không tắt validation như một cách sửa mặc định; cần khôi phục chuỗi tin cậy đúng.

## 5. Xác minh hành vi ứng dụng sau phân giải

### 5.1. Kiểm tra kết nối tới địa chỉ nhận được

Sau khi phân giải, kiểm tra ứng dụng có kết nối được tới đúng endpoint và port không. Với HTTPS, cần xác minh TLS certificate, hostname/SAN, SNI, chuỗi chứng thư và phản hồi ứng dụng. Có thể dùng `curl` để quan sát luồng HTTP:

```bash
# Kiểm tra kết nối theo DNS hiện tại
curl -v https://api.example.com/health

# Ép hostname dùng một IP cụ thể nhưng vẫn giữ Host/SNI
curl --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
```

`--resolve` hữu ích để kiểm tra endpoint mới trước khi thay DNS công khai. Nó không chứng minh resolver đã cập nhật; nó chỉ ép `curl` dùng địa chỉ chỉ định cho hostname và port đó. Không dùng địa chỉ ví dụ trong production; thay bằng IP được phê duyệt.

Trên Windows, có thể dùng `Test-NetConnection api.example.com -Port 443` để kiểm tra khả năng kết nối TCP. Lệnh này không xác minh đầy đủ TLS hoặc logic nghiệp vụ, nên cần kết hợp với HTTP health check hoặc giao dịch kiểm thử.

### 5.2. Connection pooling và kết nối tồn tại

DNS thường được tra cứu khi ứng dụng tạo kết nối mới. Một HTTP keep-alive connection, connection pool hoặc TCP session hiện hữu có thể tiếp tục sử dụng địa chỉ cũ sau khi record thay đổi. Khi kiểm tra chuyển endpoint, cần quan sát cả kết nối mới lẫn kết nối đã mở, chính sách tái sử dụng connection và thời gian đóng kết nối cũ.

Đối với ứng dụng JVM, runtime có thể cache kết quả phân giải theo cấu hình bảo mật/network address cache. Các runtime khác cũng có thể có hành vi tương tự. Không giả định TTL DNS tự động điều khiển mọi cache ứng dụng; hãy kiểm tra tài liệu runtime, cấu hình resolver và hành vi trong môi trường chạy thật.

### 5.3. Kiểm tra trong Kubernetes

Pod thường dùng DNS resolver được cấu hình qua `/etc/resolv.conf` và CoreDNS hoặc thành phần tương đương trong cluster. Service nội bộ có thể được phân giải qua tên như `orders.default.svc.cluster.local`. Kiểm tra từ pod đại diện để xác minh search domain, nameserver, ndots, network policy và khả năng truy cập DNS.

Ví dụ lệnh kiểm tra trong một container có công cụ DNS:

```bash
cat /etc/resolv.conf
nslookup orders.default.svc.cluster.local
dig kubernetes.default.svc.cluster.local A
dig api.example.com A
```

Khi DNS trong cluster lỗi, kiểm tra CoreDNS pods, service IP, endpoints, logs, CPU/memory, upstream resolver và network policy. Kiểm tra cả tên nội bộ lẫn hostname bên ngoài vì chúng có thể đi qua các đường xử lý khác nhau.

### 5.4. Xác minh từ nhiều resolver và địa điểm

Với hostname public, kiểm tra ít nhất authoritative name server và một số recursive resolver độc lập phù hợp với người dùng mục tiêu. Với private DNS, kiểm tra resolver trong từng VPC/VNet, VPN hoặc site quan trọng. Ghi rõ resolver nào được dùng để tránh so sánh hai view khác nhau.

Nếu kết quả khác nhau, xác định khác biệt do TTL/cache, split-horizon, delegation, forwarding rule, geo/weighted routing hay lỗi đồng bộ zone. Không kết luận “DNS chưa propagate” nếu chưa biết chính xác lớp nào đang giữ câu trả lời cũ.

## 6. Quy trình thay đổi DNS an toàn

### 6.1. Chuẩn bị thay đổi

Một yêu cầu thay đổi DNS cần nêu:

- Zone, hostname, loại record và giá trị hiện tại.
- Giá trị mới, TTL dự kiến và mục tiêu thay đổi.
- Môi trường, nhóm người dùng, vùng hoặc dịch vụ bị ảnh hưởng.
- Quan hệ CNAME, alias, A/AAAA, load balancer, CDN và chứng thư liên quan.
- Owner của zone và người phê duyệt.
- Kế hoạch kiểm thử trước, trong và sau thay đổi.
- Điều kiện thành công, ngưỡng dừng và phương án quay lui.

Lưu snapshot hoặc xuất cấu hình zone trước thay đổi theo quy trình quản trị. Với thay đổi có ảnh hưởng lớn, kiểm tra zone file, record liên quan, delegation và DNSSEC. Tránh cập nhật đồng thời nhiều record không liên quan vì sẽ khó xác định nguyên nhân nếu có lỗi.

### 6.2. Giảm TTL trước khi chuyển đích

Nếu cần chuyển từ IP cũ sang IP mới và muốn rút ngắn thời gian cache, có thể giảm TTL trước thời điểm cutover. Quy trình tham khảo:

1. Xác nhận TTL hiện tại và chính sách TTL tối thiểu của provider/resolver.
2. Giảm TTL xuống giá trị đã thống nhất, chẳng hạn 300 giây.
3. Chờ ít nhất khoảng TTL cũ kể từ khi thay đổi TTL được authoritative server công bố; kiểm tra resolver mục tiêu đã thấy TTL mới.
4. Chuẩn bị endpoint mới, chứng thư, health check, capacity, firewall và logging.
5. Thực hiện chuyển record theo kế hoạch, giữ endpoint cũ hoạt động trong giai đoạn chuyển tiếp.
6. Kiểm tra authoritative và recursive resolver, sau đó kiểm tra kết nối và giao dịch ứng dụng.
7. Khi đã ổn định và hết giai đoạn chuyển tiếp, cân nhắc tăng TTL về mức vận hành bình thường.

Ví dụ TTL cũ là 3600 giây. Nếu giảm xuống 300 giây, resolver đã cache TTL 3600 trước khi thay đổi vẫn có thể giữ câu trả lời cũ gần một giờ. Chỉ sau khi TTL cũ hết hạn, resolver mới lấy giá trị mới với TTL ngắn hơn. Thời gian thực tế còn phụ thuộc cache và chính sách resolver.

### 6.3. Chuyển record và duy trì tương thích

Khi chuyển endpoint, nếu có thể, duy trì cả endpoint cũ và mới hoạt động đồng thời trong khoảng thời gian đủ dài. Endpoint mới cần được kiểm tra độc lập trước khi công bố. Với chuyển đổi A/AAAA, kiểm tra cả IPv4 và IPv6; một số client ưu tiên IPv6 và có thể gặp lỗi nếu AAAA trỏ tới địa chỉ không phục vụ đúng.

Với CNAME, kiểm tra đích cuối và mọi mắt xích trong chuỗi. Với weighted hoặc geo-routing, kiểm tra tỷ lệ trả lời từ nhiều resolver và khu vực. Với failover DNS dựa trên health check, xác minh health check phản ánh đúng sức khỏe nghiệp vụ và thời gian chuyển đổi thực tế.

### 6.4. Theo dõi trong giai đoạn chuyển tiếp

Theo dõi:

- Tỷ lệ truy vấn thành công, NXDOMAIN, SERVFAIL và timeout.
- Phân bố địa chỉ được trả về từ các resolver/vùng quan trọng.
- Kết nối TCP, TLS handshake, HTTP status, latency và lỗi ứng dụng.
- Lưu lượng tới endpoint cũ và mới.
- Health check, error rate và capacity của cả hai endpoint.
- Phản ánh từ người dùng hoặc synthetic check theo khu vực.

Chỉ đóng thay đổi khi các tiêu chí đã thống nhất đạt và không còn client quan trọng phụ thuộc endpoint cũ. Nếu không thể quan sát lưu lượng cũ, cần có khoảng chờ và xác minh từ log hoặc metric của hệ thống đích.

### 6.5. Quay lui

Quay lui DNS thường là khôi phục record cũ, nhưng cache khiến việc quay lui không có hiệu lực tức thì. Resolver đã cache địa chỉ mới có thể tiếp tục dùng nó cho tới khi TTL hết hạn. Vì vậy, endpoint mới cần có khả năng hoạt động trong thời gian chuyển tiếp hoặc phải có biện pháp chuyển tiếp khác đã kiểm thử.

Kế hoạch rollback cần nêu record và giá trị cần khôi phục, ai có quyền thực hiện, cách xác minh authoritative/recursive, thời gian chờ, cách kiểm tra client và điều kiện kết thúc. Không được xem thao tác sửa record trong control plane là bằng chứng rollback đã hoàn tất.

## 7. Các tình huống lỗi DNS cần diễn tập

| Tình huống | Triệu chứng thường gặp | Hướng kiểm tra ban đầu |
|---|---|---|
| NXDOMAIN | Resolver cho biết tên không tồn tại | Kiểm tra hostname, zone, record, delegation và negative cache |
| NODATA | Tên tồn tại nhưng không có loại record được hỏi | Kiểm tra loại record, A/AAAA/CNAME và cấu hình ứng dụng |
| SERVFAIL | Resolver không thể hoàn tất truy vấn | Kiểm tra authoritative reachability, DNSSEC, delegation và lỗi upstream |
| Timeout | Không nhận được phản hồi DNS | Kiểm tra resolver, UDP/TCP 53, firewall, route và tải resolver |
| Record cũ | Client vẫn nhận IP trước thay đổi | Kiểm tra TTL còn lại, resolver cache, app cache và connection pool |
| Split-horizon sai | Nội bộ hoặc bên ngoài nhận địa chỉ không mong đợi | Kiểm tra resolver, view, forwarding rule và private zone association |
| CNAME lỗi | Chuỗi trỏ sai, vòng lặp hoặc đích không phân giải được | Lần theo từng mắt xích và kiểm tra đích cuối |
| DNSSEC validation lỗi | Một số resolver trả SERVFAIL, resolver khác có thể trả dữ liệu | Kiểm tra DS, DNSKEY, RRSIG và trạng thái ký zone |
| Delegation sai | Một số authoritative server trả lời khác nhau hoặc không có dữ liệu | Kiểm tra NS tại parent, SOA serial và đồng bộ zone |
| IPv6 lỗi | Client ưu tiên AAAA nhưng kết nối IPv6 thất bại | Kiểm tra AAAA, route, firewall, listener và TLS trên IPv6 |

Khi sự cố xảy ra, cần thu thập hostname, loại truy vấn, resolver, thời điểm, vị trí mạng, câu trả lời đầy đủ và kết quả kết nối ứng dụng. Một ảnh chụp kết quả `nslookup` không có resolver hoặc timestamp thường không đủ để so sánh giữa các nhóm.

## 8. DNS trong các kiến trúc thường gặp

### 8.1. DNS nội bộ và private zone

Private zone chỉ được phân giải trong các mạng được liên kết hoặc thông qua resolver được phép. Kiểm tra association với VPC/VNet, conditional forwarding, DNS peering và quyền truy vấn. Khi một workload chuyển sang subnet hoặc account khác, private zone có thể không còn được nhìn thấy dù record vẫn tồn tại.

Không công bố record nội bộ ra public zone nếu không có lý do được phê duyệt. Kiểm tra split-horizon để bảo đảm câu trả lời nội bộ và bên ngoài đúng với mục đích.

### 8.2. DNS trong Kubernetes

CoreDNS hoặc DNS service tương đương thường phân giải service name nội bộ và forward truy vấn ngoài cluster. Cần quản lý replicas, resource limits, autoscaling, disruption budget, upstream, cache, plugin và cấu hình stub domain. Theo dõi lỗi truy vấn, latency, cache hit, forward failure và tình trạng pod.

Thay đổi service hoặc endpoint trong Kubernetes có thể cập nhật record nội bộ nhanh hơn TTL public, nhưng client vẫn có thể cache hoặc giữ connection cũ. Không giả định xóa pod sẽ làm mọi client lập tức kết nối tới endpoint mới.

### 8.3. Load balancer, CDN và geo/weighted routing

DNS có thể trả một hoặc nhiều địa chỉ load balancer/CDN, hoặc lựa chọn câu trả lời theo khu vực, trọng số hay health check. Cần kiểm tra record thực tế từ nhiều vị trí, health check, TTL và cách provider xử lý failover. Địa chỉ trả về có thể thay đổi theo resolver hoặc vị trí truy vấn.

Nếu dùng weighted routing để canary, tỷ lệ record trả về không nhất thiết bằng chính xác tỷ lệ request tới từng backend vì cache, resolver và connection reuse ảnh hưởng phân phối. Đo lưu lượng thực tế tại backend để xác minh.

### 8.4. DNS của nhà cung cấp bên ngoài

Với hostname do SaaS hoặc đối tác quản lý, cần biết ai có quyền cập nhật, TTL và SLA hỗ trợ. Một số dịch vụ yêu cầu CNAME, TXT hoặc CAA cụ thể để xác minh domain, định tuyến hoặc cấp chứng thư. Lưu hướng dẫn và mã tham chiếu hỗ trợ, nhưng không lưu token bí mật trong tài liệu vận hành.

## 9. Bằng chứng và tiêu chí ORR cho DNS

### 9.1. Bằng chứng cần chuẩn bị

| Hạng mục | Bằng chứng | Cách xác minh |
|---|---|---|
| Zone ownership | Owner, registrar/provider, quyền quản trị và escalation path | Xác nhận người trực có thể liên hệ đúng owner và biết quy trình thay đổi |
| Record inventory | Danh sách hostname, loại record, giá trị, TTL và mục đích | Đối chiếu với endpoint, service profile và môi trường |
| Delegation | NS tại parent, SOA, serial và authoritative server | Truy vấn từng authoritative server và so sánh câu trả lời |
| Resolver path | Resolver theo từng môi trường, forwarding và private zone | Kiểm tra từ workload, VPN/VPC và mạng người dùng |
| Cache behavior | TTL, negative cache, app/runtime cache và connection reuse | Thực hiện thay đổi thử nghiệm và quan sát client theo thời gian |
| Change procedure | Kế hoạch giảm TTL, cutover, monitoring và rollback | Diễn tập hoặc xem lại thay đổi có kiểm soát |
| Application behavior | Health check, TLS, HTTP và giao dịch đại diện | Kiểm tra endpoint mới bằng hostname/SNI và synthetic transaction |
| Monitoring | DNS error rate, resolver health, latency và alert route | Tạo truy vấn lỗi trong môi trường thử hoặc kiểm tra cảnh báo đã cấu hình |

Bằng chứng cần gắn với hostname, zone, môi trường, resolver, thời điểm và phiên bản cấu hình. Nếu dùng ảnh chụp, kèm lệnh truy vấn và thông tin máy thực hiện. Ưu tiên lưu output hoặc báo cáo có thể truy xuất lại.

### 9.2. Tiêu chí sẵn sàng

DNS có thể được xem là sẵn sàng cho dịch vụ khi:

- Hostname và record quan trọng được kiểm kê, có owner và mục đích.
- Authoritative zone, delegation và các name server trả lời nhất quán.
- Resolver path trong các môi trường cần thiết đã được xác minh.
- A/AAAA/CNAME và các record liên quan trỏ tới endpoint đúng.
- TTL, negative caching và cache ứng dụng được hiểu trong kế hoạch thay đổi.
- Ứng dụng kết nối và hoàn thành health check/giao dịch qua tên miền, không chỉ bằng IP.
- Có quy trình thay đổi, theo dõi, rollback và người có quyền thực hiện.
- Cảnh báo và runbook giúp phát hiện, chẩn đoán và chuyển cấp lỗi DNS.

Nếu còn hostname quan trọng không có owner, resolver production chưa được kiểm tra hoặc rollback không có phương án cho client giữ cache cũ, cần ghi nhận phát hiện và đánh giá tác động trước khi quyết định Go.

## 10. Ví dụ: chuyển API sang load balancer mới

Giả sử `api.shop.example` hiện trỏ tới load balancer cũ `203.0.113.20`, TTL là 3600 giây. Nhóm cần chuyển sang load balancer mới `198.51.100.40` để nâng cấp hạ tầng.

**Chuẩn bị:** nhóm xác nhận load balancer mới đã có listener HTTPS, chứng thư hợp lệ cho `api.shop.example`, backend khỏe mạnh, firewall cho phép lưu lượng và dashboard theo dõi. Endpoint cũ vẫn được giữ hoạt động. Owner DNS chuẩn bị thay đổi record và lưu cấu hình hiện tại.

**Giảm TTL:** nhóm hạ TTL xuống 300 giây và chờ ít nhất thời gian TTL cũ kể từ khi authoritative server công bố giá trị mới. Truy vấn authoritative và các recursive resolver mục tiêu để xác nhận TTL mới được quan sát. Nếu resolver vẫn trả TTL cũ, chưa tiến hành cutover.

**Kiểm tra đích mới:** dùng `curl --resolve` để gửi yêu cầu tới IP mới nhưng giữ hostname và TLS SNI. Kiểm tra health endpoint, giao dịch thử, logs và metric. Thực hiện từ các mạng quan trọng và xác nhận cả IPv4/IPv6 nếu được công bố.

**Cutover:** cập nhật A record tới địa chỉ mới. Truy vấn authoritative, sau đó truy vấn resolver nội bộ và một số resolver public phù hợp. Theo dõi request đến cả load balancer cũ và mới, lỗi DNS, TLS, HTTP và latency. Giữ endpoint cũ phục vụ trong giai đoạn chuyển tiếp.

**Hoàn tất:** khi resolver và client quan trọng đã dùng endpoint mới, không còn lưu lượng đáng kể tới endpoint cũ và các chỉ số ổn định, nhóm kết thúc thay đổi và có thể tăng TTL theo chính sách. Nếu lỗi tăng, khôi phục record cũ nhưng tiếp tục giữ cả hai endpoint hoạt động vì một số client có thể đã cache địa chỉ mới.

**Bằng chứng ORR:** lưu yêu cầu thay đổi, TTL trước/sau, output truy vấn authoritative và recursive, kết quả `curl --resolve`, dashboard, thời điểm cutover, thời gian endpoint cũ còn nhận request và kết quả rollback drill. Bằng chứng này cho thấy nhóm hiểu cả DNS lẫn hành vi thực tế của client.

## 11. Checklist xác minh DNS trước production

### Zone và record

- [ ] Có danh sách hostname quan trọng, loại record, giá trị, TTL và mục đích.
- [ ] Zone có owner, nhà cung cấp, quyền quản trị và đường chuyển cấp.
- [ ] NS delegation, SOA và authoritative server được kiểm tra.
- [ ] A, AAAA, CNAME hoặc alias trả về đúng endpoint theo từng môi trường.
- [ ] Chuỗi CNAME không có vòng lặp hoặc đích không còn tồn tại.
- [ ] Split-horizon và private zone được mô tả, kiểm tra đúng mạng.
- [ ] DNSSEC và CAA được kiểm tra khi dịch vụ sử dụng.

### Resolver và cache

- [ ] Biết resolver mà workload, pod, VPN và người dùng mục tiêu đang sử dụng.
- [ ] Đã kiểm tra câu trả lời từ authoritative và recursive resolver.
- [ ] TTL dương, negative caching và chính sách serve-stale được hiểu.
- [ ] Cache trong runtime, hệ điều hành, proxy và connection pool được xem xét.
- [ ] Đã kiểm tra IPv4 và IPv6 nếu hostname công bố cả A và AAAA.

### Thay đổi và ứng phó

- [ ] Có quy trình giảm TTL, cutover, theo dõi và tăng TTL sau ổn định.
- [ ] Endpoint mới được kiểm tra về network, TLS, health và nghiệp vụ.
- [ ] Endpoint cũ có kế hoạch duy trì trong giai đoạn cache chuyển tiếp.
- [ ] Rollback có tính tới resolver/client vẫn giữ địa chỉ mới.
- [ ] Có cảnh báo và runbook cho NXDOMAIN, SERVFAIL, timeout và sai record.
- [ ] Bằng chứng thay đổi gắn với hostname, resolver, thời điểm và môi trường.

## 12. Những lỗi thường gặp

**Chỉ kiểm tra một resolver.** Một resolver có thể đã hết cache trong khi resolver khác còn giữ record cũ. Kiểm tra các resolver thực tế của người dùng và workload.

**Nhầm cập nhật authoritative với propagation hoàn tất.** Authoritative server có thể đã trả dữ liệu mới nhưng recursive resolver vẫn cache dữ liệu cũ. Xác định TTL còn lại và cache layer cụ thể.

**Giảm TTL ngay trước cutover.** Resolver đã cache TTL cũ không bị ảnh hưởng hồi tố. Giảm TTL trước và chờ TTL cũ hết hạn.

**Không giữ endpoint cũ trong giai đoạn chuyển tiếp.** Client có thể vẫn dùng địa chỉ cũ do cache hoặc connection reuse. Duy trì endpoint cũ đủ lâu theo rủi ro và bằng chứng quan sát.

**Chỉ kiểm tra DNS mà không kiểm tra ứng dụng.** Record có thể đúng nhưng TLS, firewall, listener hoặc backend không hoạt động. Kiểm tra kết nối và giao dịch qua hostname.

**Bỏ qua AAAA.** Một số client ưu tiên IPv6 và kết nối thất bại dù A record đúng. Xác minh route, firewall và listener IPv6.

**Bỏ qua negative cache.** Tên vừa tạo có thể vẫn bị resolver trả NXDOMAIN từ cache cũ. Tính tới negative TTL khi lập kế hoạch tạo hostname.

**Không kiểm tra DNSSEC.** DS hoặc chữ ký sai có thể khiến validating resolver trả SERVFAIL. Kiểm tra chuỗi tin cậy thay vì tắt validation tùy tiện.

**Coi rollback record là rollback hoàn tất.** Cache có thể tiếp tục trả địa chỉ mới sau khi record đã khôi phục. Giữ endpoint tương thích và xác minh từ các resolver/client.

## 13. Duy trì DNS như một năng lực vận hành

DNS cần được quản lý như một phụ thuộc production có owner, inventory, giám sát và quy trình thay đổi. Service profile nên liên kết tới zone, record quan trọng, resolver path, dashboard, cảnh báo và runbook. Mỗi hostname cần có mục đích, môi trường, owner và endpoint đích; record không còn sử dụng phải được xác minh trước khi xóa.

Sau thay đổi kiến trúc, chuyển vùng, đổi load balancer, thêm private network hoặc thay nhà cung cấp, cần rà soát lại record và resolver. Định kỳ kiểm tra delegation, chứng thư, CAA, DNSSEC nếu có, TTL, record mồ côi và khả năng truy cập resolver. Diễn tập một thay đổi có rollback giúp đội ngũ kiểm chứng cả quy trình lẫn thời gian cache.

Trong ORR, bằng chứng DNS cần nối được từ hostname tới resolver, từ resolver tới endpoint và từ endpoint tới hành vi ứng dụng. Khi đội vận hành hiểu record nào được phục vụ, ai sở hữu, client cache ra sao và cách xử lý khi thay đổi, dịch vụ có cơ sở tốt hơn để duy trì kết nối ổn định và bàn giao an toàn.
