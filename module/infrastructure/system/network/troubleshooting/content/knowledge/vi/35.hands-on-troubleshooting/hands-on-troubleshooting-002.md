# Khoanh vùng lỗi DNS do cache, search domain hoặc upstream

## 1. Tình huống thực hành: cùng hostname, ba kết quả trái ngược

Một dịch vụ `order-api` trong Kubernetes báo lỗi gián đoạn khi kết nối `payments.partner.example.test`. Từ laptop của kỹ sư, lệnh `dig` trả địa chỉ đúng. Trong một Pod, `getent ahosts` lại trả một địa chỉ khác; có lúc request mất vài giây trước khi TCP connect, nhưng khi đổi sang tên miền kết thúc bằng dấu chấm thì nhanh hơn. Một số Pods khỏe, một số Pods chỉ lỗi sau khi DNS của đối tác thay đổi.

~~~text
10:15:00 UTC — application log:
java.net.UnknownHostException: payments.partner.example.test

10:15:04 UTC — diagnostic Pod, DNS query:
$ dig payments.partner.example.test. A +noall +answer
payments.partner.example.test.  180  IN A  203.0.113.40

10:15:08 UTC — failing Pod:
$ getent ahostsv4 payments.partner.example.test
10.42.5.99 STREAM payments.partner.example.test
10.42.5.99 DGRAM
10.42.5.99 RAW

10:15:15 UTC — failing Pod resolver config:
search shop.svc.cluster.local svc.cluster.local cluster.local corp.internal
options ndots:5 timeout:2 attempts:2
nameserver 169.254.20.10
~~~

Dữ liệu là **ví dụ giả lập**. `203.0.113.40` và các dải `203.0.113.0/24`, `198.51.100.0/24`, `192.0.2.0/24` là địa chỉ dành cho tài liệu; `169.254.20.10` chỉ minh họa một địa chỉ local DNS cache. Kịch bản cố ý đưa ra nhiều quan sát chưa đủ để kết luận.

Ba nhóm giả thuyết chính:

- **H1 — Cache:** một tầng resolver hoặc runtime giữ câu trả lời cũ, hoặc đang negative-cache `NXDOMAIN`/`NODATA`.
- **H2 — Search domain:** hostname được thử kèm các suffix trước khi hỏi tên tuyệt đối; có thể trùng tên nội bộ, làm chậm hoặc trả kết quả khác.
- **H3 — Upstream:** stub/cache/forwarder/recursive resolver hoặc authoritative DNS chậm, trả `SERVFAIL`/`REFUSED`/timeout, dùng sai view/split DNS hay forward sai zone.

**Quan sát ở một máy không được dùng để kết luận tình trạng của máy khác.** Cần cố định source context, resolver path, tên tuyệt đối, kiểu bản ghi, thời gian, cache state và actual IP được ứng dụng dùng. Mục tiêu không phải “dọn cache cho hết lỗi” mà tìm **ranh giới đầu tiên trả sai hoặc không trả lời**.

Bài thuộc chương **Thực hành tổng hợp** của module **NETWORK_TROUBLESHOOTING**. Phương pháp xuyên suốt là đi từ triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP/route, TCP, TLS và HTTP; dùng công cụ đo đạc, phân tích gói tin và log thay vì tự ý sửa cấu hình. Người học có thể phân tích dữ liệu giả lập nếu không có quyền quan sát môi trường thật.

### Mục tiêu hoàn thành

Sau thực hành, người học có thể:

1. Phân biệt **hostname có/không dấu chấm cuối**, quy tắc search suffix và `ndots`; giải thích tại sao `dig`, `getent`, Java/Go, browser hoặc Windows cho kết quả khác nhau.
2. Xác định các cache có thể tham gia: application/JVM, OS stub, `systemd-resolved`, `nscd`/`dnsmasq`, NodeLocal DNSCache, CoreDNS, corporate recursive resolver và browser/proxy.
3. Đọc đầy đủ DNS `RCODE`, `ANSWER/AUTHORITY`, `AA/RA/RD/AD/TC`, TTL, CNAME, A/AAAA, `NXDOMAIN`, `NODATA`, `SERVFAIL`, `REFUSED` và timeout.
4. Kiểm tra resolver path bằng lệnh read-only trên Linux/Windows/Kubernetes, có đối chứng tên ngắn/FQDN/FQDN có dấu chấm cuối và upstream resolver.
5. Bắt đúng DNS query/response tại hai điểm cần thiết, đồng bộ timestamps và không suy “không có UDP/53” là không có DNS vì cache, DoH/DoT hoặc resolver khác.
6. Chứng minh được lỗi **cache**, **search domain** hay **upstream** bằng kết quả dự đoán trước và phép đo bác bỏ giả thuyết.
7. Phân biệt DNS resolution đã hoàn tất với các lỗi tiếp theo: route, TCP connection, TLS/SNI và HTTP.
8. Viết báo cáo sự cố có owner, evidence, mức chắc chắn, phương án xử lý an toàn, canary/rollback và hậu kiểm.

> **An toàn:** Chỉ dùng endpoint/namespace/resolver được phép, hạn chế số truy vấn, packet count và lưu giữ pcap. Các thao tác flush cache, restart resolver/CoreDNS, thay `/etc/resolv.conf`/Windows DNS settings hoặc sửa policy routing đều làm thay đổi trạng thái, **không thuộc các bước quan sát read-only**. Không thử `dig +trace` hoặc truy vấn hàng loạt resolver bên ngoài nếu policy doanh nghiệp không cho phép. Không gửi hostname nội bộ hoặc tokens vào public DNS tùy tiện.

## 2. Bản đồ đường phân giải DNS từ ứng dụng đến authoritative server

### 2.1. Các tầng không được gộp thành “DNS server”

~~~mermaid
flowchart LR
    APP["Ứng dụng<br/>JVM/Go/browser cache"] --> NSS["OS name service<br/>hosts/NSS/stub"]
    NSS --> LC["Local cache<br/>resolved/dnsmasq/NodeLocal"]
    LC --> REC["Recursive/forwarder<br/>CoreDNS/corporate/cloud"]
    REC --> UP["Upstream recursive<br/>hoặc conditional forwarder"]
    UP --> AUTH["Authoritative DNS<br/>vùng tên được hỏi"]
    AUTH -. "reply / referral" .-> UP
    UP -. "cached answer / RCODE" .-> REC
    REC -. "response" .-> LC
    LC -. "result" .-> NSS
    NSS -. "address" .-> APP
~~~

Đây là sơ đồ khái niệm. Một môi trường có thể bỏ bớt tầng, dùng DNS-over-HTTPS/DNS-over-TLS, Kubernetes stub domain hoặc custom DNS SDK; recursive resolver thường tự thực hiện iterative queries tới authoritative servers chứ không nhất thiết phải forward qua một upstream recursive khác. Quan trọng là vẽ **đường thực tế** từ source workload đang lỗi.

### 2.2. Các ranh giới cần kiểm

| Ranh giới | Câu hỏi | Nguồn đo |
| --- | --- | --- |
| Application → name API | App thật sự hỏi hostname nào, type nào, có proxy/cached connection không? | Application log, DNS events, client runtime |
| Application/runtime cache | IP hoặc negative answer có bị giữ cũ không? | JVM/SDK diagnostics, TTL settings, restart history |
| OS name service | `hosts`/NSS/NRPT/search suffix có đổi tên/trả IP không? | `getent`, `nsswitch.conf`, Windows DNS Client |
| Stub/local cache | Local cache còn entry nào, upstream nào được chọn? | `resolvectl`, nscd/dnsmasq/NodeLocal metrics |
| Recursive/forwarder | Có response, RCODE, RTT, cache hit/miss, timeout/forward loop không? | `dig @resolver`, CoreDNS metrics, resolver logs |
| Upstream/authoritative | Zone có bản ghi, DNSSEC, delegation, split view/policy đúng không? | Approved resolver/authoritative query, operator logs |
| IP/route after DNS | Resolved IP có reachable trên đúng TCP/UDP port không? | `ip route get`, `ss`, packet capture |
| TLS/HTTP after connect | SNI/certificate/Host và response có phù hợp không? | TLS/client/proxy logs, `curl` có xác minh |

**Không nhảy từ “`UnknownHostException`” sang sửa firewall** khi chưa biết negative cache, NSS hay upstream. Ngược lại, nếu resolver trả A/AAAA đúng và app kết nối TCP tới IP ấy thành công, lỗi HTTP 503 không được gán cho DNS chỉ vì service name xuất hiện trong stack trace.

### 2.3. Hai khái niệm dễ bị đánh đồng

- **Resolver/stub:** thành phần client dùng để gửi câu hỏi hoặc cung cấp API resolution, có thể không thực hiện recursion.
- **Recursive resolver/cache:** tìm và lưu câu trả lời, áp policy/forwarding/DNSSEC theo cấu hình.
- **Authoritative DNS:** nguồn dữ liệu có thẩm quyền cho zone; query trực tiếp đến nó có thể khác recursive view/cache/forwarder path.

**Một `dig @authoritative` thành công không chứng minh recursive path của ứng dụng khỏe**; nó chỉ cho biết authoritative trả lời truy vấn nhất định từ nguồn đang test.

## 3. DNS transaction: phải đọc câu trả lời đầy đủ trước khi kết luận

### 3.1. Trạng thái DNS không đồng nghĩa nhau

| Kết quả | Ý nghĩa gần đúng | Giả thuyết cần điều tra |
| --- | --- | --- |
| `NOERROR` + A/AAAA | Có câu trả lời phù hợp qname/qtype | IP đúng view/thời điểm không? CNAME chain? |
| `NOERROR` nhưng không có A theo qtype | Có thể là **NODATA** | Loại bản ghi không tồn tại, nhưng tên có thể tồn tại |
| `NXDOMAIN` | Tên được hỏi không tồn tại theo kết quả resolver | Search suffix sai, negative cache, zone/delegation |
| `SERVFAIL` | Resolver không hoàn thành xử lý | Upstream timeout/DNSSEC validation/forward failure |
| `REFUSED` | Resolver từ chối thực hiện query | ACL, recursion policy, DNS view, rate/policy |
| UDP timeout/no response | Client không thấy response đúng hạn | Route/ACL/packet loss/resolver overload, wrong server, capture |
| `TC=1` | Câu trả lời bị cắt ở DNS message | Client có retry TCP/53 hoặc fallback khác không? |
| `FORMERR` | Server không hiểu định dạng query | EDNS/version/middlebox compatibility, query format |
| `NOTIMP` | Server không hỗ trợ thao tác được hỏi | Operation/query type và resolver behavior |

**NODATA** không phải một RCODE riêng: thường biểu hiện bằng `NOERROR` không có RRset cho qtype, với thông tin negative response phù hợp. `NOERROR` với ANSWER trống cũng có thể là referral hay response khác tùy AA/authority và query; cần đọc các section, không chỉ một dòng. `SERVFAIL` không có nghĩa tên “không tồn tại”, và timeout không đồng nghĩa `NXDOMAIN`.

### 3.2. Đọc một phản hồi `dig` đầy đủ

~~~bash
# Dùng hostname và resolver được phép; ví dụ truy vấn public documentation name
dig payments.partner.example.test. A +time=2 +tries=1

# Kiểm AAAA riêng; qtype khác có thể có trạng thái khác
dig payments.partner.example.test. AAAA +time=2 +tries=1
~~~

~~~text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 3210
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1
;; QUESTION SECTION:
;payments.partner.example.test. IN A

;; ANSWER SECTION:
payments.partner.example.test. 180 IN A 203.0.113.40

;; Query time: 8 msec
;; SERVER: 10.96.0.10#53(10.96.0.10)
;; WHEN: (UTC instant recorded by operator)
~~~

Giải nghĩa:

- `status: NOERROR`: resolver trả thành công cho transaction; **không chứng minh IP reachable**.
- `rd`: recursion desired trong query; `ra`: responder advertises recursion available, **không tự chứng minh nó đang là authoritative**.
- `aa` nếu có là authoritative answer theo response semantics; recursive cache thường không có.
- `ad` liên quan dữ liệu được xác thực theo DNSSEC tại validating resolver và trust model, không tự bảo đảm application TLS identity.
- `ANSWER: 1` và A record là dữ liệu đúng qtype ở response này.
- `180` là TTL response hiện có, **không mặc định là authoritative original TTL**.
- `SERVER` cho biết server mà `dig` thấy đã trả lời, không nhất thiết là toàn chuỗi upstream.
- `Query time` là thời gian transaction tại công cụ/scope đó, **không tương đương toàn bộ ứng dụng latency**.

### 3.3. Không chỉ dùng `+short`

~~~bash
dig payments.partner.example.test. A +short
~~~

`+short` tiện để xem value, nhưng ẩn `RCODE`, flags, TTL, negative response, danh sách resolver và latency. Nếu `+short` không in IP, có thể do `NXDOMAIN`, `NODATA`, `SERVFAIL`, timeout hoặc records khác; **không được kết luận ngay hostname không tồn tại**.

### 3.4. Truy vấn A và AAAA không thể hoán đổi

Nếu ứng dụng thử IPv6 trước, `dig A` thành công không giải thích `AAAA` fail hoặc IPv6 route hỏng. Nếu `AAAA` trả NODATA và app fallback IPv4 bình thường, đó có thể không là lỗi. Ghi rõ **QNAME/QTYPE/class, resolver, source IP/netns, timestamp và actual destination của connection**.

## 4. Đặt giả thuyết: cache, search domain, upstream khác nhau ở điều gì?

### 4.1. Dự đoán trước khi thử

| Nhóm | Nếu đúng, thường quan sát | Kiểm để bác bỏ |
| --- | --- | --- |
| Cache cũ ở app | App dùng old IP/negative result; direct resolver query đã có new answer | App đang resolve trực tiếp fresh và nhận cùng answer |
| Cache ở OS/local stub | `getent`/system resolver khác `dig @upstream`, local cache metrics/TTL phù hợp | Cả local và upstream cùng trả lỗi và packet egress có thật |
| Search suffix/`ndots` | Query tên ghép suffix xuất hiện trước/khác FQDN, FQDN chấm cuối thay kết quả | Query app thực đã dùng absolute name và không phát suffix queries |
| Wrong upstream/view | Cùng absolute QNAME/QTYPE nhưng hai resolvers trả khác RCODE/RRsets | Chúng nhận cùng view và có cùng answer/timing |
| Recursive upstream timeout | Stub phát query; recursive không nhận phản hồi upstream hoặc cache miss, `SERVFAIL`/timeout | Recursive trả cached answer ngay cho failed qname |
| Authoritative error/delegation | Nhiều recursive resolvers sau cache miss đều gặp cùng zone error | Authoritative đúng, một forwarder của source mới lỗi |
| Not DNS at all | DNS answer hợp lệ trước failure, app connect TCP/TLS/HTTP đã đi tiếp | Client không có usable DNS result hoặc negative cache |

**Kết luận phải ghi đúng ranh giới**: “cached negative answer trong JVM” khác “CoreDNS trả `NXDOMAIN`” và khác “authoritative zone không có bản ghi”. Nếu bằng chứng còn thiếu, ghi `LIKELY/UNKNOWN`.

### 4.2. Flowchart điều tra tổng quan

~~~mermaid
flowchart TD
    A["Application báo name resolution hoặc request lỗi"] --> B["Xác định nguồn, tên thực, qtype, thời điểm"]
    B --> C{"Đã có usable IP trước lỗi?"}
    C -->|Có| D["Kiểm route, TCP/UDP, TLS/SNI, HTTP; đừng quy DNS vội"]
    C -->|Không hoặc không chắc| E["So API/name service với dig truy vấn tuyệt đối"]
    E --> F{"Search name/ndots làm đổi QNAME?"}
    F -->|Có| G["Kiểm suffix order, query logs, collision, negative responses"]
    F -->|Không| H{"Local/app cache khác direct upstream?"}
    H -->|Có| I["Phân biệt cache layer, TTL/negative TTL, stale connections"]
    H -->|Không hoặc upstream cũng lỗi| J["So approved resolvers, UDP/TCP, forwarding/authority"]
    G --> K["Đặt H1/H2 và lấy bằng chứng bác bỏ"]
    I --> K
    J --> K
    D --> K
    K --> L["Phạm vi remediation hẹp, canary và retest"]
~~~

## 5. Phân biệt “tên miền” với đường kết nối sau DNS

### 5.1. DNS thành công không đồng nghĩa API thành công

~~~text
DNS: A=203.0.113.40, NOERROR, 5ms
TCP: SYN retries for 3s, no SYN-ACK
TLS: not started
HTTP: no request reached application
~~~

Đây là **TCP/path failure sau DNS**, không phải “DNS lookup mất 3 giây” nếu công cụ application đo riêng DNS 5 ms. Kiểm source/return route, ACL, NAT, listener và SYN captures.

### 5.2. DNS có thể đúng nhưng sai về môi trường sử dụng

Một corporate DNS trả `10.20.0.15` (private VPN IP) trong khi Pod ngoài VPN không có route; DNS answer đó là đúng với corporate view nhưng **không phù hợp source mạng**. Phải đối chiếu **resolver view + source subnet/namespace + route** trước khi xác nhận “DNS sai”. Nếu public CDN có nhiều A/AAAA, một IP có thể unhealthy còn tên không sai.

### 5.3. TLS/HTTP phụ thuộc hostname dù đã biết IP

Không thay bằng `curl https://203.0.113.40` rồi so trực tiếp vì SNI, Host/`:authority`, certificate validation và proxy routing có thể khác. Nếu cần kiểm IP cụ thể, trên endpoint có quyền:

~~~bash
# Dùng đúng hostname làm URL để giữ Host/SNI; IP là ví dụ tài liệu
curl --noproxy '*' --resolve payments.partner.example.test:443:203.0.113.40 \
  --connect-timeout 3 --max-time 8 -v \
  https://payments.partner.example.test/health
~~~

`--resolve` pin IP, không kiểm đường DNS bình thường; `--noproxy '*'` bỏ HTTP proxy, **chỉ sử dụng khi explicit policy cho phép direct path**. Nếu ứng dụng thực dùng proxy, kiểm proxy path riêng; không coi direct successful là chứng minh app healthy. Không dùng `-k` để bỏ xác minh TLS.


## 6. Search domain và ndots: cùng tên nhập có thể sinh nhiều QNAME

### 6.1. Tên ngắn, tên có nhiều dấu chấm và tên absolute

Trong DNS, một tên tuyệt đối thường được viết với **dấu chấm cuối**: `payments.partner.example.test.`. Một tên `payments` hoặc `payments.partner.example.test` không có dấu chấm cuối có thể được resolver ghép với search suffixes tùy cấu hình, API và hệ điều hành.

~~~text
Input: payments.partner.example.test
search shop.svc.cluster.local svc.cluster.local cluster.local corp.internal
options ndots:5

Possible QNAMEs:
payments.partner.example.test.shop.svc.cluster.local.
payments.partner.example.test.svc.cluster.local.
payments.partner.example.test.cluster.local.
payments.partner.example.test.corp.internal.
payments.partner.example.test.
~~~

Đây là **các QNAME có thể được thử**, không có nghĩa mọi runtime phát tất cả queries: resolver có thể dừng sớm khi nhận A/AAAA, lookup cache, thực hiện A/AAAA song song hoặc thay chính sách khi `NXDOMAIN`/`SERVFAIL`. Tên có dấu chấm cuối thường buộc dùng absolute name và bỏ search suffixes nếu API hỗ trợ đúng semantics.

### 6.2. Ý nghĩa `ndots:5`

Theo cách hoạt động phổ biến của resolver trên Linux/glibc:

- Tên có số dấu chấm **ít hơn `ndots`** thường được thử với các search suffixes trước, rồi thử tên absolute khi cần.
- Tên có số dấu chấm **ít nhất bằng `ndots`** thường được thử absolute trước, rồi có thể thử search suffixes nếu thất bại theo policy.
- Dấu chấm cuối chỉ rõ tên absolute, tránh expansion.

`api.example.com` có hai dấu chấm, nên dưới `ndots:5` có thể hỏi `api.example.com.shop.svc.cluster.local.` trước khi hỏi `api.example.com.`. **Không mặc định Java/Go/c-ares, browser hoặc mọi phiên bản libc đều thử chính xác cùng thứ tự**; cần packet/log evidence từ runtime thật.

### 6.3. Collision search suffix trả sai địa chỉ

~~~text
Desired external name: api.partner.example.test.

Query first:
  api.partner.example.test.shop.svc.cluster.local. A
Response:
  NOERROR, A=10.42.5.99 (an internal name happens to exist)

Application connects:
  10.42.5.99:443 -> TLS certificate mismatch / wrong upstream

Absolute query:
  api.partner.example.test. A
Response:
  NOERROR, A=203.0.113.40
  (may never be attempted if first result accepted)
~~~

Đây là **QNAME bị thay do search rule**, chưa phải authoritative external DNS sai. Nếu suffix queries lần lượt `NXDOMAIN` hoặc timeout, ứng dụng vẫn có thể nhận A đúng nhưng chậm. Đọc actual QNAME trong DNS packet hoặc resolver query log, không chỉ dòng hostname ở application log.

### 6.4. Thực hành ba đường từ cùng source

~~~bash
# Trong đúng Pod/host có lỗi, chỉ đọc
cat /etc/resolv.conf
getent ahostsv4 api.partner.example.test
dig api.partner.example.test. A +time=2 +tries=1
dig +search api.partner.example.test A +time=2 +tries=1
~~~

Ghi RCODE, QUESTION section, answers, TTL và SERVER ở từng phép thử. `dig +search` **không nhất thiết mô phỏng chính xác** `getaddrinfo`/NSS/JVM. Một số bản `dig` không hiện đủ chuỗi search trong output mặc định; xem DNS packet capture/query logging để xác định sequence. Không sửa `/etc/resolv.conf` trên Pod production chỉ vì absolute lookup nhanh hơn.

### 6.5. Search list dài và timeout

Bốn suffixes cùng A/AAAA requests có thể tạo nhiều queries. Nếu một zone `corp.internal` trỏ tới forwarder timeout, lookup tên external có thể bị trễ dù final absolute name trả nhanh. Tuy nhiên total latency phụ thuộc cache hits, retries, số nameservers, parallelism, `timeout` và `attempts`; **không tính máy móc “5 queries × 2 seconds”** mà không đo.

### 6.6. Rò rỉ hostname qua forwarding sai

Search suffix và conditional forwarding sai có thể khiến qname nội bộ xuất hiện tại resolver không được phép. Không gửi private hostname tới public DNS chỉ để “đối chiếu”: chọn approved resolvers và giữ response/metadata theo chính sách bảo mật.

## 7. Kubernetes: Service FQDN, dnsPolicy và NodeLocal DNSCache

### 7.1. Tên Service và namespace

Giả sử cluster domain là `cluster.local`, namespace `shop` và Service `payments`:

~~~text
payments
payments.shop
payments.shop.svc
payments.shop.svc.cluster.local.
~~~

Với một Pod `dnsPolicy: ClusterFirst` thuộc namespace `shop` và search suffixes tương ứng, tên `payments` có thể resolve thành Service đó. Ở namespace khác, `payments` có thể trả service cùng tên khác hoặc NXDOMAIN. Dùng `payments.shop.svc.cluster.local.` nếu cần định danh tuyệt đối, nhưng **cluster domain không luôn là `cluster.local`**.

### 7.2. DNS policy tùy Pod

Một Pod có `dnsPolicy: Default`, `None`, `ClusterFirstWithHostNet` hoặc dùng `hostNetwork` có resolver config khác Pod `ClusterFirst`. Cần xem Pod spec và file effective tại runtime; không suy chỉ từ namespace.

~~~bash
# Read-only, thay Pod/namespace và RBAC thực
kubectl config current-context
kubectl get pod -n shop order-api-7d9f -o wide
kubectl get pod -n shop order-api-7d9f \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.dnsPolicy}{"\n"}{.spec.dnsConfig}{"\n"}'
kubectl get svc -n shop payments -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o wide
kubectl exec -n shop order-api-7d9f -- cat /etc/resolv.conf
~~~

Không phải image có `cat`, và `kubectl exec` cần quyền; nếu không có, lấy DNS effective config qua deployment/observability có sẵn. EndpointSlice hiện tại chưa chắc là endpoint **tại thời điểm sự cố** vì Pod rollout/IP reuse.

### 7.3. Headless Service khác ClusterIP

Một Service thường resolve tới ClusterIP; headless Service có thể trả trực tiếp các endpoint addresses theo cấu hình/readiness. Vì vậy “`dig` trả nhiều A records” không tự là DNS lỗi. Kiểm Service `clusterIP`, EndpointSlices/ready conditions và connection target thực. Việc resolve đúng Pod IP không bảo đảm endpoint nhận TCP hay TLS.

### 7.4. NodeLocal DNSCache có thể khiến lỗi chỉ một node

Một số cluster có cache DNS theo node, Pod gửi truy vấn tới địa chỉ local/link-local như `169.254.20.10`, sau đó cache forward đến CoreDNS hoặc upstream. Địa chỉ này là ví dụ, không mặc định mọi cluster dùng nó.

~~~mermaid
flowchart LR
  P["Pod resolver"] --> N["NodeLocal DNSCache"]
  N --> C["CoreDNS / cluster DNS"]
  C --> F["Conditional forwarder / recursive"]
  F --> A["Authoritative DNS"]
~~~

Thử các cohort:
- Failing Pod và healthy Pod **cùng node**, cùng qname/qtype/search context;
- Pod cùng namespace **khác node**;
- Nếu có quyền và policy cho phép, hỏi trực tiếp CoreDNS bằng absolute QNAME;
- So NodeLocal/cache metrics và forwarder errors đúng node/time.

Nếu chỉ Node B lỗi, nghi NodeLocal trên B, CNI/route/node DNS hoặc source-specific policy; **không mặc định cache là nguyên nhân**. Nếu các Pods khác nhau có client caches, proxy hoặc suffix khác, mẫu đối chứng chưa hoàn toàn tương đương.

### 7.5. CoreDNS và search domain thường bị nhầm

CoreDNS có thể trả đúng theo các QNAME mà client gửi. Nếu client hỏi `api.partner.example.test.shop.svc.cluster.local.`, nhận NXDOMAIN và mất thời gian trước khi hỏi absolute, thì lỗi **bắt đầu ở client search expansion**, không nhất thiết CoreDNS hỏng. Kiểm query logs/rcode/latency per qname và `/etc/resolv.conf` ở Pod trước khi restart CoreDNS.

### 7.6. Bước kiểm trước khi sửa CoreDNS

Thu status/health/readiness, request/response metrics, cache hit/miss/eviction, forward timeouts/SERVFAIL, query rate, replica CPU/memory/restarts và thực tế forward zones. Tên metric CoreDNS/NodeLocal phụ thuộc plugin/version; đừng tự bịa rằng một counter bất kỳ luôn tồn tại. Restart CoreDNS làm mất cache và có thể gây query surge; chỉ làm theo quy trình thay đổi đã duyệt.


## 8. Cache dương: TTL, cache layers và connection reuse

### 8.1. DNS TTL không phải đồng hồ duy nhất của ứng dụng

~~~text
t=00s   Authoritative A old=203.0.113.10, TTL=300
t=10s   Recursive resolver caches old answer
t=40s   Authoritative changes to new=203.0.113.40
t=50s   Recursive can still serve old until its TTL expires
t=80s   JVM may still hold old answer in an application cache
t=100s  Existing HTTP/2 TCP connection may still target old IP
~~~

Các thời điểm là ví dụ. Resolver cache có thể áp min/max TTL, serve stale theo policy hoặc chọn upstream khác. Connection pool reuse **không phải DNS cache** nhưng làm application tiếp tục dùng IP cũ dù DNS lookup mới đã đúng.

### 8.2. Cache có thể nằm ở đâu?

| Tầng | Cái được giữ | Quan sát an toàn |
| --- | --- | --- |
| Browser | DNS cache, DoH state, preconnect và socket reuse | Browser network events, thực tế peer |
| JVM | `InetAddress` positive/negative cache, HTTP/JDBC pools | JVM/client instrumentation, selected IP |
| OS libc/NSS | Hosts file/name service, có thể dùng daemon cache | `getent`, `/etc/hosts`, `nsswitch.conf` |
| `systemd-resolved` | Local stub/positive-negative cache và split DNS routing | `resolvectl status/query/statistics` |
| `dnsmasq`/`nscd` | Local caching/hosts database | Service status/logs theo quyền |
| NodeLocal DNSCache | Cache theo node, upstream forward | NodeLocal metrics và packet path |
| CoreDNS | `cache` plugin, Kubernetes records và forwarding | DNS response/metrics/zone configs |
| Corporate/cloud recursive | Cache theo resolver/view, DNSSEC, forwarding | Direct queries đến approved resolvers |
| Authoritative | Zone RRsets, TTL/NS/SOA | Operator record/audit, authoritative answers |

Một hệ có thể không có từng tầng trên; không tưởng tượng nscd hay systemd-resolved đang chạy khi chưa kiểm.

### 8.3. Đọc TTL theo cùng resolver và source

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
dig @10.96.0.10 payments.partner.example.test. A +time=2 +tries=1
dig @10.96.0.10 payments.partner.example.test. A +time=2 +tries=1

# CNAME / AAAA là các RRsets riêng
dig @10.96.0.10 payments.partner.example.test. CNAME +time=2 +tries=1
dig @10.96.0.10 payments.partner.example.test. AAAA +time=2 +tries=1
~~~

`10.96.0.10` chỉ là ví dụ; không hỏi resolver lạ nếu chưa được cấp quyền. TTL giảm thường **phù hợp với cached answer**, nhưng resolver shard/load balance, forwarding và TTL rewrite làm kết luận cần thận trọng. TTL đứng yên không chứng minh luôn gửi truy vấn tới authoritative.

### 8.4. CNAME chain có TTL riêng

~~~text
payments.partner.example.test. CNAME svc-v2.vendor.example.test.
svc-v2.vendor.example.test.  A     203.0.113.40
~~~

CNAME RRset và terminal A/AAAA RRsets có TTL độc lập. Một cache cũ có thể giữ CNAME target trước khi A đã cập nhật, hoặc giữ A cũ ở target mới. Kiểm toàn chain và **IP app thực mở socket**, không chỉ DNS display value.

### 8.5. Hạ TTL ngay lúc cutover không xóa cache hiện tại

Nếu một recursive đã giữ bản ghi TTL 3600 giây trước khi operator giảm authoritative TTL, nó có thể tiếp tục phục vụ bản cũ tới lúc entry hết hạn theo policy. Kế hoạch chuyển IP nên hạ TTL **trước cutover đủ lâu**, xét JVM/proxy/browser/connection reuse; đây là thay đổi quản trị cần phê duyệt, không phải thao tác thử để chẩn đoán production.

## 9. Cache âm: NXDOMAIN, NODATA và câu trả lời “không có” còn lưu

### 9.1. Phân biệt NXDOMAIN với NODATA

~~~text
Query: new-api.shop.svc.cluster.local. A
Response: NXDOMAIN
Interpretation: resolver says the queried name does not exist.

Query: existing-api.shop.svc.cluster.local. AAAA
Response: NOERROR, but no AAAA RRset
Interpretation: name may exist, AAAA data absent (NODATA).
~~~

`NODATA` không phải RCODE riêng: thường là `NOERROR` không có RRset phù hợp. Một `NOERROR` + empty ANSWER cũng có thể có referral/section khác tùy authority; đọc đầy đủ. `SERVFAIL` khác negative answer, là sự cố giải quyết/validation/policy, không chứng minh hostname không tồn tại.

### 9.2. Negative cache gây lỗi sau khi record mới đã tồn tại

~~~text
10:00:00 resolver queries new-api, receives NXDOMAIN
10:00:05 operator creates correct A record
10:00:08 authority answers NOERROR + A
10:00:10 original recursive cache still returns NXDOMAIN
10:00:20 JVM may still return an independently cached resolution error
~~~

Theo RFC 2308, TTL negative caching thường liên quan `SOA` trong `AUTHORITY`, giới hạn bởi **SOA RR TTL và SOA.MINIMUM** trong response authoritative; một số caches/forwarders còn cap hoặc transform theo cấu hình. Không mặc định mọi NXDOMAIN sống đúng 30 hay 60 giây. TTL âm và cache policy của từng tầng phải được kiểm riêng.

### 9.3. Xem negative response và SOA

~~~bash
# Read-only, đúng resolver đã được phê duyệt
dig @10.96.0.10 new-api.shop.svc.cluster.local. A +time=2 +tries=1

# Không thêm +short: cần RCODE, AUTHORITY/SOA/TTL, server, query time
~~~

Nếu authority trực tiếp trả A mới mà recursive/local vẫn NXDOMAIN, nghi stale negative cache ở tầng cụ thể. Nếu authoritative trả NXDOMAIN vì record chưa tạo đúng zone, không nên đổ cho local cache. Khi query A `NOERROR/NODATA` còn AAAA `NOERROR` có bản ghi, ứng dụng IPv4-only có thể fail dù name exists.

### 9.4. Failure caching không đồng nghĩa negative caching

Một số resolver tạm lưu `SERVFAIL`/failure state để bảo vệ upstream hoặc giảm retry storms. Semantics/TTL có thể khác NXDOMAIN/NODATA. Đừng tăng `attempts` vô hạn hoặc tạo ồ ạt random hostnames khi upstream đang quá tải; vừa làm dữ liệu nhiễu, vừa có thể gây tình trạng tệ hơn.

## 10. Cache ứng dụng: vì sao `dig` đúng nhưng Java/HTTP client vẫn dùng IP cũ?

### 10.1. Java `InetAddress` và security properties

Java có positive/negative name resolution caches. Một số JDK dùng security properties `networkaddress.cache.ttl` và `networkaddress.cache.negative.ttl`, nhưng **defaults và cách đặt/đọc** phụ thuộc JDK, security policy, client library. Không giả định thêm `-Dnetworkaddress.cache.ttl=0` vào JVM options luôn thay đổi mọi cache, vì security property không luôn đồng nhất với Java system property.

Ngoài cache tên, HTTP/2/gRPC channel và JDBC/HTTP pools giữ reusable TCP/TLS sockets tới IP đã chọn trước đây. Một request mới có thể **không gọi DNS lookup nào** khi socket reused.

### 10.2. Phân biệt app cache và pool reuse bằng events

~~~text
Failed application request:
  Requested FQDN = payments.partner.example.test
  Selected address (at last connection creation) = 203.0.113.10
  Connection reused = yes
  Socket peer = 203.0.113.10:443, TLS session old

Same-source fresh resolver query:
  payments.partner.example.test. A -> 203.0.113.40

New controlled connection:
  Resolved to 203.0.113.40, TCP/TLS/HTTP succeeds
~~~

Kết quả này phù hợp **stale connection reuse**, chưa chứng minh application DNS cache cũ nếu request lỗi không hề lookup. Muốn xác định app cache, phải quan sát **fresh lookup trong runtime** và selected IP; chỉ so `dig` vs socket cũ chưa đủ.

### 10.3. Browser, Go, Node, mobile SDK và proxy có resolver khác

Browser có thể dùng DoH/OS resolver riêng, mobile có per-network DNS state, Java/Go có custom resolver, HTTP CONNECT proxy có thể giải hostname ở **máy proxy** thay client. Vì vậy `nslookup` từ laptop không phải bằng chứng DNS của Pod/proxy. Ghi runtime, resolver implementation, proxy config, source IP/namespace và actual remote address.

### 10.4. Phép thử fresh vs reused có điều kiện

Nếu yêu cầu tái hiện trong lab/canary có phê duyệt, đo cùng hostname/target:

1. Request trên pooled connection hiện tại;
2. Request trên new connection của **cùng client/runtime**, nếu API hỗ trợ có kiểm soát;
3. Name lookup explicit trong application runtime;
4. Direct query tới local/recursive resolver từ cùng netns;
5. App log selected A/AAAA/actual socket peer và timing.

Nếu một test mới thành công, **chưa vội quy nguyên nhân là cache**: test có thể đồng thời đổi source ephemeral port, DNS cache, proxy, retry route, TLS resumption và load. Phải cố định biến thay đổi.

### 10.5. Không flush mọi cache để “xem hết lỗi không”

Flush OS cache không nhất thiết làm mới JVM/DoH/client caches; restart JVM có thể reset sockets, pools, process/network namespaces. Bước an toàn là **chụp current cache metrics/answers, xác định TTL và owner**, rồi canary hẹp nếu thật cần. Một kết quả sau restart không chứng minh cache root cause nếu các điều kiện khác cũng đổi.


## 11. Linux lab: tách NSS/hosts, stub, cache và upstream bằng lệnh chỉ đọc

### 11.1. Thu context trước khi đo

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
hostname
ip -br address
ip route
cat /etc/resolv.conf
cat /etc/nsswitch.conf
cat /etc/hosts
~~~

Không gửi nội dung `/etc/hosts` nguyên vẹn ra công khai: có thể chứa internal hostnames/IPs. Đọc hosts trước vì một bản ghi static sẽ được một số NSS chains ưu tiên hơn DNS. Thứ tự `hosts: files ... dns` trong `nsswitch.conf` có thể khác theo distro; nếu có `mdns`, `resolve`, `myhostname`, LDAP hay custom NSS modules, `getent` không tương đương `dig`.

Cần ghi **network namespace**: file `/etc/resolv.conf` trên host không nhất thiết giống file bind-mounted trong container/Pod; route `ip route` của host không phản ánh Pod CNI/mesh. Có thể sử dụng `nsenter`/debug theo approved policy, nhưng không tự vào host namespace hoặc privileged container không có quyền.

### 11.2. Bộ 5 phép đo có sức phân biệt

~~~bash
# 1. OS name service: includes NSS and hosts on many Linux systems
getent ahostsv4 payments.partner.example.test

# 2. Direct DNS to whatever resolver dig uses from this environment
dig payments.partner.example.test. A +time=2 +tries=1

# 3. Search expansion on dig (not guaranteed identical to app API)
dig +search payments.partner.example.test A +time=2 +tries=1

# 4. Direct approved resolver, bypassing local default choice
dig @10.96.0.10 payments.partner.example.test. A +time=2 +tries=1

# 5. Resolver reachability and route, not application success
ip route get 10.96.0.10
~~~

Giải thích:
- **1 khác 2:** nghi hosts/NSS, search/cache của application path hoặc resolver khác; không mặc định cache.
- **2 khác 4:** local default resolver hay forwarder path khác; kiểm `SERVER` và config.
- **2 và 4 cùng lỗi:** có thể cùng upstream, wrong QNAME/QTYPE hoặc zone issue; chưa chứng minh authoritative hỏng.
- **1 và 2 giống nhau nhưng app khác:** nghi app-specific cache, proxy, custom resolver, connection reuse hoặc thời điểm.
- **Trên laptop 2 OK nhưng Pod 2 fail:** scope khác; so Pod/zone/network policies và resolver path.

Đọc nguyên output, không chỉ IP cuối. Các phép đo không tự tái hiện event cũ nếu TTL/cache/route đã thay.

### 11.3. `systemd-resolved`: DNS per-link và split domain

Trên Linux có `systemd-resolved`, resolver stub thường có thể listen tại `127.0.0.53` trên **host namespace**; trong container, `127.0.0.53` là loopback của container, không chắc tới host daemon. Một symlink `/etc/resolv.conf` có thể trỏ đến stub file hoặc file danh sách upstream.

~~~bash
# Chỉ dùng nếu systemd-resolved/resolvectl có mặt
resolvectl status
resolvectl statistics
resolvectl query payments.partner.example.test
resolvectl query payments.partner.example.test.
~~~

`resolvectl status` có thể hiển thị DNS per-link, search domains, routing-only domains ví dụ `~corp.internal`, default-route preferences và DNSSEC mode. `resolvectl query` là phép đo qua systemd-resolved, không mô phỏng chính xác Java/browser custom resolver. Nếu `resolvectl` không được cài, ghi `NOT_AVAILABLE` và chọn method khác; **không cài/khởi động service** chỉ vì thiếu lệnh.

### 11.4. Kiểm từ OS resolver tới local stub

Nếu `/etc/resolv.conf` trỏ đến local stub:

~~~bash
# Chỉ ở đúng namespace nơi 127.0.0.53 là resolver thực
dig @127.0.0.53 payments.partner.example.test. A +time=2 +tries=1
~~~

Nếu query local stub chậm/`SERVFAIL` nhưng direct approved recursive nhanh, giả thuyết là local stub/cache/split DNS routing. Nếu local stub trả old answer nhưng upstream fresh, kiểm cache TTL; nếu stub và upstream cùng old, kiểm recursive/authoritative. Một query trực tiếp tới local stub có thể bypass NSS `hosts` nên không thay `getent`.

### 11.5. Phân biệt packet no-response với negative response

~~~text
Case 1:
dig -> status: NXDOMAIN, Query time: 4 msec
This is a DNS response, not UDP packet loss.

Case 2:
dig -> status: SERVFAIL, Query time: 250 msec
Resolver returned failure, not “name does not exist”.

Case 3:
dig -> connection timed out; no servers could be reached
No successful DNS response to this dig transaction.
Cause could be routing, ACL, resolver outage, dropped packets, or wrong server.
~~~

Một application `UnknownHostException` có thể xuất hiện sau cả ba dưới wrapper/driver policy, nên cần DNS query evidence và nested causes. Nếu UDP query timeout, thử approved resolver/TCP/53 **có mục đích** và capture thay vì flush caches.

### 11.6. Chụp kết quả thành bảng lab

| Thời gian UTC | Tên đầu vào/QNAME | Nguồn/API | Resolver IP | RCODE | Answers/TTL | Elapsed | Kết luận giới hạn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10:20:01 | `api.partner.example.test` | `getent` | NSS path | address old | 10.42.5.99 | 3 ms | OS path returns old |
| 10:20:02 | `api.partner.example.test.` | `dig` | local stub | NOERROR | 203.0.113.40/120 | 8 ms | Stub absolute fresh |
| 10:20:03 | `api.partner.example.test.` | `dig @recursive` | 10.96.0.10 | NOERROR | 203.0.113.40/180 | 12 ms | Recursive absolute fresh |
| 10:20:04 | `api.partner.example.test` | `dig +search` | local stub | NOERROR | 10.42.5.99/30 | 6 ms | Search collision plausible |

Các giá trị ví dụ không phải capture thực; muốn kết luận search collision phải xác minh **QNAME gửi đi** và NSS/app semantics.

## 12. Windows lab: cache của DNS Client, suffix list và NRPT

### 12.1. Thu DNS server và suffix configuration

~~~powershell
# Read-only trong PowerShell, trên đúng máy chạy ứng dụng
Get-Date
Get-DnsClientServerAddress
Get-DnsClientGlobalSetting
Get-DnsClient | Select-Object InterfaceAlias, ConnectionSpecificSuffix
Get-DnsClientNrptPolicy
ipconfig /all
~~~

`Get-DnsClientNrptPolicy` có thể không có trong một số Windows editions/configuration; không coi lỗi “cmdlet not found” là DNS outage. `NRPT` (Name Resolution Policy Table) có thể route private/corporate names tới resolver khác, đặc biệt trong VPN/split DNS. Interface-specific suffix và suffix search list có thể ảnh hưởng tên ngắn; network order/VPN adapters và connection-specific DNS servers cần đối chiếu.

### 12.2. Xem cache hiện tại, không flush

~~~powershell
Get-DnsClientCache
ipconfig /displaydns

# Kiểm một hostname đang lỗi; không phải mọi kết quả cache đều được in giống nhau
Get-DnsClientCache | Where-Object { $_.Entry -like "*payments*" }
~~~

Windows DNS Client cache có positive và negative state tùy bản hệ điều hành. `ipconfig /displaydns` chỉ hiển thị cache của Windows DNS Client ở context đó; trình duyệt DoH hoặc app/proxy có cache riêng. **Không chạy `ipconfig /flushdns` hay `Clear-DnsClientCache` trong bước read-only**, vì thay đổi trạng thái và làm mất cơ hội quan sát.

### 12.3. `Resolve-DnsName` so với `nslookup`

~~~powershell
Resolve-DnsName -Name "payments.partner.example.test" -Type A
Resolve-DnsName -Name "payments.partner.example.test." -Type A

# Direct query to an APPROVED DNS resolver:
Resolve-DnsName -Name "payments.partner.example.test." -Type A -Server "10.20.0.53"

# Classic DNS diagnostic utility:
nslookup payments.partner.example.test. 10.20.0.53
~~~

`nslookup` thường thực hiện DNS query trực tiếp, **không mô phỏng toàn bộ Windows name-resolution path** gồm hosts/cache/NRPT/mDNS/LLMNR policy. `Resolve-DnsName` cũng có options `-DnsOnly`, `-NoHostsFile` (ở versions hỗ trợ), nhưng thêm options làm thay đổi phạm vi test; ghi lại command đầy đủ. Một hostname ở VPN có thể đúng qua corporate resolver nhưng trả NXDOMAIN từ public resolver: đó có thể là **split DNS đúng thiết kế**, không nhất thiết misconfiguration.

### 12.4. Ví dụ collision vì suffix search

~~~text
Short name: files
Windows suffix list:
  branch.corp.internal
  corp.internal

Possible resolution attempts:
  files.branch.corp.internal.
  files.corp.internal.

Expected service:
  files.corp.internal. -> 10.20.0.30
Unexpected existing record:
  files.branch.corp.internal. -> 10.30.2.55
~~~

Nếu tên đầu tiên tồn tại và ứng dụng chọn địa chỉ 10.30.2.55, “wrong IP” là do **suffix order** so với expectation, chưa chắc recursive server sai. Kiểm actual QNAME bằng Windows DNS logs/tracing được phép hoặc server query logs; đừng chỉ dựa kết quả `ping files`.

### 12.5. Phân biệt Windows DNS và lỗi TCP

~~~powershell
Resolve-DnsName -Name "payments.partner.example.test." -Type A
Test-NetConnection "payments.partner.example.test" -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State SynSent
Get-NetTCPConnection -State Established
~~~

`Test-NetConnection` đo kết nối TCP theo Windows host context, có thể tự resolve tên rồi dùng selected address khác lệnh trước nếu record round robin/cache. Nó **không xác minh TLS SNI/Host/HTTP endpoint**. Nếu DNS answer đúng nhưng SYN không được trả, chuyển sang route/firewall/peer; nếu TLS certificate không khớp, xử lý identity/view/hostname riêng.

## 13. So sánh các resolver dọc theo tuyến: biết ai trả lỗi đầu tiên

### 13.1. Vẽ đường đã xác minh, không điền tuyến tưởng tượng

~~~mermaid
flowchart LR
    A["Pod/client"] --> L["Local stub / NodeLocal"]
    L --> C["CoreDNS / branch DNS"]
    C --> F["Conditional forwarder"]
    F --> R["Corporate recursive"]
    R --> U["Public/partner authority"]
~~~

Một số môi trường recursive hỏi authoritative trực tiếp; corporate views có thể chặn việc hỏi authority từ client. Trước khi chạy `dig @resolver` phải có **approved resolver IP**, quyền và kiến thức zone forwarding. Không hỏi tên nội bộ lên public resolvers ngoài chính sách.

### 13.2. Bảng thực hành “đúng một QNAME/QTYPE”

~~~bash
# Cùng Pod/host và cùng absolute QNAME/QTYPE
dig @169.254.20.10 payments.partner.example.test. A +time=2 +tries=1
dig @10.96.0.10    payments.partner.example.test. A +time=2 +tries=1
dig @10.20.0.53    payments.partner.example.test. A +time=2 +tries=1
~~~

Ba IP là ví dụ cho local cache, cluster recursive và corporate recursive, không nhất thiết reachable hay thuộc mạng thực. Kết quả khác nhau có thể do **cache state, split-view/conditional DNS, policy ACL, DNSSEC validation, source subnet**. “Resolver A trả 10.x, resolver B trả 203.x” đôi khi đúng vì chúng phục vụ **hai views khác nhau**. Phải hỏi view nào được thiết kế cho source app và FQDN đó.

### 13.3. Ma trận trước–sau từng hop

| Local | CoreDNS | Corporate | Cách suy luận ban đầu |
| --- | --- | --- | --- |
| Stale A | Fresh A | Fresh A | Local cache/hosts/NSS/app path có khả năng |
| SERVFAIL | SERVFAIL | Fresh A | CoreDNS forwarding/config/path hoặc source-specific policy |
| NXDOMAIN | NXDOMAIN | NXDOMAIN | QNAME/zone/delegation/negative cache chung; cần hỏi authority |
| Timeout | Fresh A | Fresh A | Local stub/node route/ACL/cache health |
| Fresh A | Fresh A | SERVFAIL | View/cache có thể che upstream failure; cần quan sát cache misses |
| Different A | Different A | Different A | Có thể split DNS views hoặc rolling/round-robin; kiểm expected answer |

**Đây là cách ưu tiên giả thuyết, không là kết luận tự động.** Lần query direct đến corporate có thể đi một route khác so query forward từ CoreDNS, và corporate resolver có thể trả theo **source address**. Ghi source IP của các phép thử và resolver logs.

### 13.4. Upstream recursive vs authoritative

~~~bash
# Chỉ khi authoritative name server và quyền query đã được xác minh
dig @192.0.2.53 payments.partner.example.test. A +norecurse \
  +time=2 +tries=1
~~~

`+norecurse` chỉ tắt RD bit trong truy vấn; nếu IP không thật sự là authoritative đúng zone, có thể nhận REFUSED/referral/không có answer. **Đừng suy authoritative lỗi** từ query vào một recursive được cấu hình không hỗ trợ non-recursive requests. Phải xác minh `NS`/delegation và authority response đúng view/zone.

### 13.5. Conditional forwarding bị sai là failure upstream phổ biến

Ví dụ CoreDNS có conditional forward zone `corp.internal` tới resolver tại site A. VPN route tới site A đang down, nên queries `*.corp.internal` timeout, trong khi public names khỏe. Nếu tên external `api.partner.example.test` bị search-expansion thành `api.partner.example.test.corp.internal`, sự cố forward zone có thể **làm chậm external lookup**, tạo hai nguyên nhân phối hợp. Kiểm qnames/forward hit metrics, VPN route và absolute lookup; không restart toàn CoreDNS khi chỉ một forwarded zone fail.

### 13.6. Cache hit che lỗi upstream

Nếu resolver có cache hit cho hostname phổ biến, `dig` thành công không chứng minh upstream path khỏe. Chọn **known pre-existing lab name chưa bị cached** nếu được owner chuẩn bị, hoặc kiểm cache miss/forward metrics và logs. Không tạo hàng nghìn random names để ép cache miss trên production authoritative/recursive; có thể gây DNS amplification/load và rò thông tin.


## 14. Upstream timeout, UDP/TCP 53 và EDNS: phân biệt DNS data với transport

### 14.1. Cùng QNAME nhưng UDP và TCP có thể khác kết quả

DNS chủ yếu dùng UDP/53 cho queries thông thường, nhưng **TCP/53 cũng là một phần quan trọng của DNS**. Nếu UDP answer vượt kích thước cho phép, responder có thể đặt `TC=1`, và client/resolver có thể retry qua TCP. DNSSEC, CNAME chains hoặc nhiều RRsets làm response lớn; middlebox có thể chặn UDP fragments/EDNS hoặc chặn TCP/53.

~~~bash
# Chỉ dùng approved resolver; cùng QNAME, QTYPE, source context
dig @10.20.0.53 payments.partner.example.test. A +time=2 +tries=1
dig @10.20.0.53 payments.partner.example.test. A +tcp +time=2 +tries=1

# Diagnostic only: thay EDNS advertised receive buffer size, không là fix
dig @10.20.0.53 payments.partner.example.test. A \
  +bufsize=1232 +time=2 +tries=1
~~~

**`+tcp` thành công còn UDP thất bại** gợi ý vấn đề UDP/53/path/EDNS/fragmentation hoặc resolver UDP behavior, không tự chứng minh firewall. Xem packet source/destination, UDP response, `TC` flag, ICMP PTB, retransmission và server logs. `+bufsize=1232` là một phép thử EDNS buffer size, không phải giới hạn application message tuyệt đối; kết quả còn phụ thuộc server/EDNS support và actual response size.

### 14.2. Các mẫu phân biệt

| UDP query | TCP query | Ý nghĩa có điều kiện |
| --- | --- | --- |
| NOERROR nhanh | NOERROR nhanh | DNS transport cho test OK, không chứng minh app cache/search |
| UDP response `TC=1` | Full NOERROR answer | Normal truncation + TCP fallback nếu client thực làm |
| UDP timeout | TCP success | UDP path/drop/EDNS/fragment hoặc server UDP processing đáng kiểm |
| UDP success | TCP timeout/refused | TCP/53 có thể bị chặn, gây lỗi với large responses/zone transfers |
| Cả hai SERVFAIL | Cả hai SERVFAIL | Resolver upstream/DNSSEC/forwarding/policy nghi hơn transport |
| Cả hai timeout | Cả hai timeout | Resolver route/ACL/service/upstream; cần capture/query logs |

**Không ép TCP/53 thành “khắc phục” mặc định** nếu client ứng dụng không dùng cùng resolver path hay có security policy. Cũng không giả định mọi application resolver tự chuyển sang TCP khi TC bit đặt; kiểm implementation/behavior thực.

### 14.3. Truncation và fragmentation không giống nhau

- **`TC=1`:** DNS application-layer message bị cắt, cho client biết cần phương thức khác hoặc retry.
- **IPv4 fragmentation:** IP datagram được chia thành fragments; mất một fragment có thể khiến cả DNS UDP response không đến ứng dụng.
- **IPv6 PMTUD:** IPv6 routers không fragment packet transit, có thể phát ICMPv6 Packet Too Big để sender điều chỉnh.
- **DNS over TCP:** không dựa vào IP fragmentation của một UDP message lớn, nhưng TCP handshake/port 53 phải hoạt động.

Nếu firewall cho UDP/53 nhưng chặn TCP/53, nhiều small answers bình thường trong khi DNSSEC/large response lỗi gián đoạn. Nếu firewall chặn ICMP PTB hoặc UDP fragments, lỗi có thể phụ thuộc response size/route, không phải cache. Thu packet đúng tại resolver source/remote và xem `TC`, EDNS advertised size, actual packet length, IPv4 MF/offset và ICMP.

### 14.4. DNS over TLS, DNS over HTTPS và custom resolver

Browser/agent có thể dùng DoT TCP/853, DoH HTTPS/TCP443 hoặc HTTP3/QUIC UDP443. Một số SDK có DNS query proxy hoặc service discovery không dùng port 53 trên source. Khi `tcpdump 'port 53'` không thấy gì:
- Cache answer có thể được dùng;
- Application có thể reused TCP connection cũ;
- Resolver chạy trong proxy/sidecar khác network namespace;
- DoH/DoT/custom SDK dùng transport khác;
- Filter bắt sai interface/instance/time;
- Query chưa diễn ra vì caller bị chặn ở pool/queue trước name resolution.

Không chụp TLS private keys hoặc giải mã DoH chỉ để nhìn QNAME nếu không có cơ chế được phê duyệt; ưu tiên browser/app resolver events và proxy logs.

## 15. DNSSEC, REFUSED và split-horizon: upstream trả lỗi “đúng theo policy”

### 15.1. SERVFAIL có thể là DNSSEC validation

Validating recursive resolver có thể trả `SERVFAIL` nếu DNSSEC chain/records bị sai, hết hạn hoặc không kiểm được. Nonvalidating resolver có thể trả answer, nhưng điều đó không tự chứng minh nội dung an toàn. Trên môi trường kiểm thử/approved resolver, có thể so:

~~~bash
# Chỉ thực hiện khi được phép, đọc đầy đủ flags và RCODE
dig @10.20.0.53 secure.partner.example.test. A +dnssec \
  +time=2 +tries=1

# CD bit requests checking disabled at validating recursive, if supported
dig @10.20.0.53 secure.partner.example.test. A +cdflag \
  +time=2 +tries=1
~~~

Nếu query có `CD` nhận answer trong khi query thông thường `SERVFAIL`, đó là **dấu hiệu cần kiểm DNSSEC validation**, không phải chứng cứ duy nhất. Recursive resolver có thể bỏ qua CD bit, cache/bailiwick khác, hoặc upstream khác. Không dùng disable DNSSEC validation làm remediation production mặc định; kiểm zone signing, DS/DNSKEY/RRSIG, time sync và resolver error logs với DNS owner.

### 15.2. REFUSED không tự là packet loss

`REFUSED` là response có RCODE, thường do recursion ACL, source subnet restrictions, query policy hoặc authoritative/server role. Nếu `dig @corporate` từ Pod A trả REFUSED nhưng từ Pod B trả NOERROR, so **source IP/identity, network view, allowed clients và actual forwarder path**. Không đổi firewall cho port 53 nếu resolver đã nhận query và chủ động trả policy refusal; xử lý recursion ACL/split DNS policy theo owner.

### 15.3. Conditional forwarding và split views

~~~text
Query: api.corp.internal. A

Corporate resolver via VPN:
  NOERROR, A=10.20.0.15

Public recursive resolver:
  NXDOMAIN or different answer

Cloud VPC resolver for approved app subnet:
  NOERROR, A=10.30.4.20
~~~

Ba answers khác nhau có thể **đúng theo network view**. Sai nằm ở việc **source app được gửi tới resolver/view nào**, hoặc có route tới address ấy không. Đừng “chọn resolver trả IP public” để chữa private API khi ứng dụng cần VPN route. Điều tra NRPT/split DNS, Kubernetes forwarding zones, conditional forwarders, interface-specific DNS và resolver policy.

### 15.4. Forwarder loops, dead upstream và SERVFAIL

Một chain có thể bị forward loop:

~~~text
NodeLocal -> CoreDNS -> corporate resolver
corporate resolver -> cloud DNS for the same zone
cloud DNS -> corporate resolver again
Result: timeouts/SERVFAIL, high query rate, no authoritative answer
~~~

Đây là ví dụ failure mode, không mặc định là topology hiện tại. Nếu nhiều resolvers đồng loạt `SERVFAIL` cho **chỉ một private zone** nhưng public names khỏe, kiểm conditional forwarding, recursion policy, zone delegation, upstream health/RTT và loops. Logs có thể cho biết upstream timeout; query capture hai phía giúp xác nhận có trả lời hay không.

### 15.5. Rate limiting và retry storms

Một resolver có thể rate limit clients, authoritative servers có Response Rate Limiting hoặc upstream service tạm quá tải. Nếu client retries quá nhiều tên sau `ndots:5`, query rate tăng gấp nhiều lần logical application requests; upstream timeouts và SERVFAIL có thể vừa là **nguyên nhân** vừa là **hậu quả load**. Đo query requests/s, qtypes, RCODE, search-expanded qnames, cache hit ratio và actual source rather than add retries blindly.

## 16. Packet capture DNS: xác nhận QNAME, RCODE và đoạn mất phản hồi

### 16.1. Chọn điểm capture theo giả thuyết

~~~mermaid
flowchart LR
    A["P1 Application Pod / host"] --> B["P2 NodeLocal / OS stub"]
    B --> C["P3 CoreDNS / forwarder ingress"]
    C --> D["P4 Recursive upstream egress"]
    D --> E["P5 Authority or approved peer"]
~~~

Không luôn có quyền P2–P5; với managed DNS, dùng resolver logs/flow metrics phù hợp thay packet capture. Cần xác minh path thực, không mặc định mọi query đi P1→P5 khi cache hit. Mỗi điểm có source/destination IP và interface khác nhau.

### 16.2. BPF filter tại điểm client

~~~bash
# Dùng đúng interface/netns, chỉ trên hệ thống được cấp quyền
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 180 \
  '(udp port 53 or tcp port 53)'

# Nếu biết local resolver IP từ /etc/resolv.conf và muốn hẹp hơn
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 120 \
  'host 10.96.0.10 and (udp port 53 or tcp port 53)'
~~~

`-s 256` có thể truncate lớn DNS responses, nên nếu cần đọc DNS RRsets/EDNS full phải điều chỉnh snaplen/size theo approval và kiểm privacy; không tự bật full payload capture trên toàn cluster. `-c` giới hạn packets, không giới hạn thời gian nếu traffic quá thấp; dùng stop condition/timeout wrapper được phép trong môi trường thực.

### 16.3. Bảng đọc gói mẫu

~~~text
10:20:01.010 client:51234 -> localDNS:53
  DNS id 0x1234, query A api.partner.example.test.shop.svc.cluster.local.

10:20:01.018 localDNS:53 -> client:51234
  DNS id 0x1234, NXDOMAIN

10:20:01.020 client:51235 -> localDNS:53
  DNS id 0x1235, query A api.partner.example.test.svc.cluster.local.

10:20:01.026 localDNS:53 -> client:51235
  DNS id 0x1235, NXDOMAIN

10:20:01.030 client:51236 -> localDNS:53
  DNS id 0x1236, query A api.partner.example.test.

10:20:01.040 localDNS:53 -> client:51236
  DNS id 0x1236, NOERROR, A=203.0.113.40, TTL=180
~~~

Bằng chứng **search expansion xảy ra thật**; nhưng tổng 30 ms không giải thích một HTTP timeout 5 giây nếu Java app thực đã cache result và connection reuse. Cần map request timeline và actual hostname/connection events.

### 16.4. Ghép request/response không chỉ theo transaction ID

DNS transaction ID chỉ 16 bits, có thể được tái sử dụng. UDP response cần so **source/destination IP:port, ID, QNAME, QTYPE, time**; với NAT/proxy, tuple có thể thay. Một recursive có thể phát query upstream với ID/port mới, nên không ghép bằng ID qua nhiều hops nếu không có forwarder logs/flow mapping. TCP DNS có framing/streams và nhiều queries trên một connection theo implementation; không gộp ngây thơ một TCP packet thành một DNS transaction.

### 16.5. Bằng chứng mất packet giữa hai capture points

~~~text
P1 client sees QUERY to NodeLocal DNS.
P2 NodeLocal ingress sees matching QUERY.
P2 NodeLocal egress sends upstream QUERY.
P3 CoreDNS ingress does NOT see it with verified capture coverage.

Possible boundary: between P2 egress and P3 ingress.
Next: CNI/NetworkPolicy/route, NAT and capture point validity.
~~~

**Không thấy packet ở P3 chưa chắc P2→P3 drop**, nếu P3 filter không match translated tuple, query đi CoreDNS instance khác, clocks lệch, packet drops trong capture hoặc query served from cache. Phải chứng minh **P2 egress thật có packet**, **P3 đúng instance/path**, filter/sampling đủ trước khi kết luận.

### 16.6. Local cache hit sẽ không có upstream packet

Nếu P1 không phát query nhưng application trả IP, có thể app cache; nếu P1 phát tới NodeLocal nhưng NodeLocal không forward upstream và vẫn trả NOERROR, có thể NodeLocal cache hit. Không có upstream query là **bình thường khi cache hit**, không phải resolver lặng lẽ drop packet. So cache metrics và response TTL.

### 16.7. Đo query time không cộng tùy tiện

`dig Query time=8 msec` là elapsed từ công cụ cho một DNS transaction; ứng dụng có thể phải qua several search candidates, A+AAAA, client/JVM cache, proxy resolver và retry logic. Tổng name resolution latency **không nhất thiết bằng tổng những Query time của các lệnh `dig` độc lập**. Ghi stage events hoặc reconstruct actual DNS packet sequence từ request process.

### 16.8. Lưu pcap có bảo mật

DNS capture có thể chứa internal hostnames, user-specific subdomains và service discovery metadata. Giới hạn thời gian, source/port/QNAME filters khi hỗ trợ, sẵn sàng che tên trước chia sẻ. Không thu full production DNS for all tenants hoặc DoH key material khi không có quyền. Ghi dropped packets và thời điểm UTC/time sync.

## 17. Tương quan logs/metrics/trace để tránh false root cause

### 17.1. Metrics cho thấy quy mô, traces cho thấy request, packets xác nhận network

| Tín hiệu | Giúp trả lời | Không đủ một mình |
| --- | --- | --- |
| App `UnknownHostException`, gRPC status | User request nào và lỗi API | Upstream resolver nào trả NXDOMAIN |
| App DNS timing events | Runtime có lookup không, delay ở đâu | CNI/firewall hop drop |
| CoreDNS/NodeLocal RCODE and latency | Query/forward/cache behavior theo instance | Request HTTP nào bị lỗi nếu không map ID |
| Recursive/authority logs | Zone/view, DS/forwarder upstream state | Ứng dụng có dùng old pooled socket không |
| Flow/CNI logs | ACCEPT/DENY/source/dest:53 | DNS response data đúng hay không |
| Packet capture | Exact QNAME/QTYPE/RCODE/TC/transport/timing | Business request thành công không |
| HTTP/TCP client trace | DNS vs connect/TLS/HTTP stages | Truy vấn khác cùng source có bị cache không |
| Backend logs | Request đã đến, TLS/HTTP status | DNS event trước request có diễn ra không |

### 17.2. Phân biệt time của sự kiện và time collector ingest

Một NodeLocal failure lúc 10:05 có thể được exporter ghi log về hệ thống lúc 10:07; application timeout lúc 10:06. Không kết luận “NodeLocal log đến sau nên không gây lỗi” nếu đó là **ingest time**, không phải **event time**. Ghi UTC, NTP/clock offset, log time zone và aggregation windows.

### 17.3. Chọn đối chứng tương đương

- Failing Pod và healthy Pod **cùng namespace/zone/version** nhưng khác node để kiểm NodeLocal;
- Cùng Pod, absolute QNAME vs search-expanded input để kiểm suffix;
- Cùng Pod, local default resolver vs approved direct recursive để kiểm local cache/forwarder;
- Cùng qname/qtype từ Pod và corporate host **cùng VPN DNS view** để kiểm upstream;
- Fresh vs reused connection trên same client để kiểm transport reuse;
- A vs AAAA cùng name khi nghi IPv6-only/path issue.

**Một Pod mới để test có thể có cache lạnh, policy/identity khác**; không phải negative control tốt khi source context thay nhiều biến.

### 17.4. Đánh giá latency và tỷ lệ lỗi có mẫu số

Nếu 100 application DNS lookups, 10 fail, **DNS lookup failure rate=10%** tại runtime; nếu tổng 10.000 HTTP requests chỉ có 100 DNS lookups do reuse/cache, không lấy 10/10.000 để biểu thị failure rate của DNS resolver. Tách:
- Logical app requests;
- Actual name-resolution API calls;
- Outbound DNS queries per QNAME/QTYPE;
- Recursive cache hits/misses;
- Upstream queries;
- New TCP connection attempts;
- HTTP requests trên pooled connections.

Search expansion/parallel A+AAAA làm **nhiều DNS packets cho một lookup**, nên so query rate và request rate cần hiểu cơ chế.

### 17.5. Một metric correlation không là causal proof

CoreDNS `SERVFAIL` tăng cùng HTTP 504 không tự chứng minh DNS gây lỗi của **những HTTP requests đã có socket reused**. Có thể cùng chịu source node load hoặc backend outage. Ghép request/connection identity, DNS answer tại thời điểm, actual peer và first-failure boundary; đặt ít nhất H1 DNS và H2 TCP/backend, nêu phép đo bác bỏ.


## 18. Runbook thực hành: mười hai bước khoanh vùng không thay cấu hình

~~~mermaid
flowchart TD
    A["1. Chốt error, source, time, hostname"] --> B["2. DNS stage hay TCP/TLS/HTTP?"]
    B --> C["3. Read resolv.conf/NSS/Windows suffix"]
    C --> D["4. Same-source getent/Resolve-DnsName"]
    D --> E["5. Absolute dig A and AAAA + full RCODE/TTL"]
    E --> F{"Search changes QNAME or answer?"}
    F -->|Có| G["6. Map ndots/suffix sequence and collision"]
    F -->|Không| H{"Local result differs from approved recursive?"}
    H -->|Có| I["7. Local/OS/JVM cache, hosts, split DNS"]
    H -->|Không| J["8. Compare recursive, conditional upstream, authority"]
    G --> K["9. Trace DNS packet/response along actual path"]
    I --> K
    J --> K
    K --> L["10. Prove first failing hop and reject alternatives"]
    L --> M["11. Approved scoped remediation/canary"]
    M --> N["12. Same-context retest and RCA"]
~~~

### Bước 1 — Ghi lỗi nguyên văn và source context

Ghi:
- Hostname **exact string** mà application gọi, có trailing dot không, qtype nếu biết;
- Process/client version, Pod UID/node/namespace, Windows interface/VPN, IP family;
- Error đầy đủ: `UnknownHostException`, `NXDOMAIN`, `SERVFAIL`, lookup timeout, TCP connect, TLS alert hay HTTP 502/504;
- UTC event time, requester/request ID/trace ID, resolver name/IP và actual app-selected IP khi có;
- Phạm vi: một Pod, một node, một zone, chỉ máy qua VPN hay toàn hệ thống;
- Mẫu số: bao nhiêu DNS lookups/new connects thất bại, không chỉ đếm HTTP errors.

**Điều kiện dừng:** nếu logs đã cho thấy HTTP status 413 và không có DNS errors, chuyển đến HTTP application policy, không đổ cho DNS do hostname xuất hiện trong URL.

### Bước 2 — Hỏi “đã có IP chưa?”

Nếu app có socket `ESTABLISHED` tới IP đúng và backend nhận request, DNS có thể không là immediate failure của request ấy. Nếu error xuất hiện trước DNS answer usable, tiếp tục resolver stages. Một application exception `UnknownHostException` từ Java có thể bị bọc bởi HTTP client/pool; đọc nested cause và event timing.

### Bước 3 — Đọc cấu hình được sử dụng thực tế

Linux/Pod: `/etc/resolv.conf`, `nsswitch.conf`, `hosts`, Pod `dnsPolicy/dnsConfig`. Windows: DNS servers, suffix list, interface-specific suffix/NRPT/cache. Ghi `ndots`, nameserver, timeouts/attempts nhưng **không thay giá trị**.

### Bước 4 — So name-service API và raw DNS từ cùng máy

`getent ahosts`/Windows name APIs đi qua hệ tên; `dig`/`nslookup` thường gửi DNS riêng. Nếu chúng khác nhau, phân biệt hosts/NSS/cache/search. Nếu chỉ máy khác trả tốt, chưa chứng minh source thật khỏe.

### Bước 5 — Cố định QNAME/QTYPE và dấu chấm cuối

Thử absolute FQDN (trailing dot), A và AAAA riêng, đọc full `RCODE`/`ANSWER`/`AUTHORITY`/TTL/`SERVER`/`Query time`. Khi test tên không trailing dot, bật search rõ ràng nếu cần và **lấy query sequence thực** từ local DNS logs/capture.

### Bước 6 — Xác định search collision hoặc search latency

Nếu một suffix-expanded name trả IP bất ngờ, xác minh nó tồn tại/đúng qname rồi map actual selected socket peer. Nếu suffix queries time out rồi absolute trả đúng, ghi per-query latency/forwarder path; đừng sửa authoritative zone ngoài không liên quan.

### Bước 7 — Xác định cache tầng nào

Nếu local/app khác approved direct resolver, đối chiếu positive/negative TTL, JVM/OS/NodeLocal cache metrics và new-vs-reused TCP sockets. Quan sát **cache hit/negative entry** khi có; không flush trước khi lưu evidence.

### Bước 8 — So approved upstreams cùng absolute query

So local/cluster/corporate recursive và authoritative khi owner cho phép; ghi source/view. Nếu `SERVFAIL` chỉ tại conditional forwarder trong zone `corp.internal`, kiểm forwarding/route/health/DNSSEC thay vì “DNS toàn Internet hỏng”.

### Bước 9 — Capture query/response đúng điểm

Bắt hạn chế packet tại client, local cache hoặc CoreDNS upstream, kiểm actual qname/qtype/source/dest/port, DNS ID, RCODE và TTL. Nếu query đến local nhưng không đến upstream và local trả cached answer, đó có thể là **cache hit bình thường**.

### Bước 10 — Xác định last good / first bad boundary

Ví dụ “P1 Pod gửi query, P2 NodeLocal nhận, P2 forward ra, P3 CoreDNS không nhận trong capture có coverage” cho phạm vi nghi vấn P2→P3; kiểm CNI/ACL/route. Nếu P3 nhận và trả SERVFAIL do conditional forward timeout, nghi P3→forwarder. Nếu all recursive trả NXDOMAIN nhưng authoritative vừa thêm A, kiểm negative cache/propagation thời gian.

### Bước 11 — Đề xuất một remediation được phê duyệt

Theo evidence, chọn một thay đổi hẹp: sửa suffix/domain collision, resolver view/conditional forwarding, stale app cache lifecycle, NodeLocal/recursive cache policy, TCP/53 policy, DNSSEC zone signing hoặc route tới forwarder. Có owner/approval/canary/rollback, không restart tất cả DNS servers.

### Bước 12 — Đo cùng source và điều kiện

Lặp cùng application runtime, hostname/QTYPE, resolver, source Pod/zone/VPN, request class và tải. Đo error rate, full RCODE latency, selected IP, TCP/TLS/HTTP success; kiểm negative cache và connection reuse sau thay đổi. Nếu có new replicas làm đổi cache state, ghi đó là biến gây nhiễu.

## 19. Mười ca sự cố: đối chiếu dữ liệu để chọn đúng nhóm nguyên nhân

### Ca A — `/etc/hosts` ghi đè DNS, không phải upstream cache

**Triệu chứng:** Linux app dùng `payments.partner.example.test` nhưng truy cập IP 10.42.5.99; `dig` trả 203.0.113.40.

**Dữ liệu:** `getent ahostsv4` trả 10.42.5.99; `/etc/nsswitch.conf` ưu tiên `files`; file `/etc/hosts` có mapping cũ. `dig` hỏi recursive trả 203.0.113.40/180 NOERROR, không có search expansion. Ứng dụng đã mở TCP tới 10.42.5.99.

**Kết luận:** **static hosts/NSS override**, không phải authoritative/upstream lỗi hoặc DNS TTL. Đề xuất sửa mapping ở đúng image/host management theo owner, canary; kiểm ai quản lý file và lý do mapping tồn tại. **Bác bỏ:** nếu `getent` trả new IP nhưng socket cũ vẫn tới old IP, chuyển sang connection reuse.

### Ca B — NodeLocal negative cache giữ NXDOMAIN sau khi Service mới tạo

**Triệu chứng:** Service `new-payments.shop.svc.cluster.local.` vừa được tạo, Pods trên node-b vẫn `UnknownHostException` trong một khoảng ngắn; node-a bình thường.

**Dữ liệu:** NodeLocal ở node-b từng nhận NXDOMAIN khi Service chưa có, negative entry còn TTL theo cache policy. Query absolute cùng qtype từ Pod node-b qua NodeLocal trả NXDOMAIN, direct approved CoreDNS trả A/NOERROR; NodeLocal stats tăng negative-cache hits. Sau TTL expiration, node-b nhận A mà không thay deployment. Query logs cho thấy đúng QNAME, không có search collision.

**Kết luận:** **NodeLocal negative cache** là giả thuyết có chứng cứ mạnh, không phải “CoreDNS down”. Dùng rollout/readiness/TTL planning, không flush toàn cluster để chữa một transient đã hết. **Bác bỏ:** NodeLocal đã trả A đúng trong lúc JVM vẫn fail thì phải kiểm JVM negative cache hoặc app timing.

### Ca C — Kubernetes `ndots:5` gây trùng tên nội bộ

**Triệu chứng:** `https://api.partner.example.test` trong Pod trả certificate mismatch, nhưng laptop truy cập được đúng API.

**Dữ liệu:** Pod `search shop.svc.cluster.local ...` và `ndots:5`; DNS capture thấy query `api.partner.example.test.shop.svc.cluster.local.` trả A nội bộ 10.42.5.99; runtime chọn IP ấy. Query absolute `api.partner.example.test.` trả 203.0.113.40, TLS certificate hợp lệ tại external endpoint.

**Kết luận:** **search domain collision**; upstream external resolver trả đúng. Sửa name usage/namespace collision policy trong app/dnsConfig theo kiểm soát, cân nhắc absolute FQDN nếu API chấp nhận; kiểm SNI/Host/trailing-dot normalization khi cấu hình URL, vì một số HTTP/TLS libraries xử lý trailing dot khác nhau. **Bác bỏ:** app đã gửi absolute qname trước và chọn public IP.

### Ca D — Tên external chậm vì conditional forward zone nội bộ timeout

**Triệu chứng:** DNS p95 tăng 3–6 giây trên Pod, nhưng final A đúng; đặc biệt khi tên có 2–3 dấu chấm. `dig FQDN.` trả 8 ms.

**Dữ liệu:** `ndots:5` làm queries qua suffix `corp.internal`; corporate conditional forwarder qua VPN đang timeout. DNS packet sequence có các suffix NXDOMAIN/timeouts rồi absolute NOERROR/8 ms. Other Pod with `ndots:1` controlled comparison không qua các slow candidates, cùng backend/route.

**Kết luận:** **search expansion phối hợp với upstream timeout của conditional zone** gây DNS latency; không phải public authoritative lỗi. Có hai remediation targets (suffix/ndots và forwarding VPN) cần phân biệt scope, approval và data leakage; không tăng global resolver timeout.

### Ca E — Windows VPN split DNS/NRPT chọn sai DNS view

**Triệu chứng:** máy Windows qua corporate VPN resolve `db.corp.internal` thành private IP, nhưng một nhóm laptop khi chuyển Wi-Fi vẫn nhận NXDOMAIN từ public DNS, ứng dụng thất bại.

**Dữ liệu:** affected laptops có NRPT/suffix/interface-specific DNS khác sau profile update, `Resolve-DnsName` theo default path trả NXDOMAIN; explicit query approved corporate DNS trả 10.20.0.15. Logs cho thấy traffic private zone bị gửi tới external resolver, route/VPN interface đúng nhưng DNS policy không áp.

**Kết luận:** **resolver selection/split DNS policy**, không hẳn cache hay corporate authoritative. Cần sửa VPN NRPT/interface rules theo endpoint-management owner, không dặn người dùng đổi toàn máy sang public DNS. **Bác bỏ:** default path đã dùng corporate resolver và corporate resolver cũng NXDOMAIN cho source.

### Ca F — CoreDNS forwarder unreachable sau thay VPN route

**Triệu chứng:** Kubernetes names nội bộ resolve tốt nhưng `*.corp.internal` trả SERVFAIL; HTTP requests dùng private DB chậm. Team định scale CoreDNS.

**Dữ liệu:** CoreDNS health/readiness OK, cache hits cho cluster names; only conditional forward zone corp.internal có forward errors/timeouts. CoreDNS node egress SYN/UDP queries tới approved corporate DNS IP không nhận replies sau route change. Query từ corporate host cùng DNS zone trả NOERROR; site-to-site VPN route tới corporate DNS từ cluster source bị sai.

**Kết luận:** **upstream reachability/forwarding path** cho private zone, không phải thiếu CoreDNS replicas. Kiểm exact route, NAT/ACL và UDP/TCP53 two-sided evidence; sửa theo network owner, không restart/rescale blind. **Bác bỏ:** forwarder nhận query và chủ động trả REFUSED do ACL, khi đó là resolver policy.

### Ca G — DNSSEC validation trả SERVFAIL sau zone signing change

**Triệu chứng:** một validating corporate recursive trả SERVFAIL cho `secure.partner.example.test.`, nonvalidating lab resolver trả A; endpoint của đối tác vẫn TCP reachable bằng pinned IP.

**Dữ liệu:** Resolver validation logs báo bogus DNSSEC chain/expired RRSIG hoặc DS mismatch; `dig +dnssec` và `+cdflag` trong approved environment cho kết quả khác, authoritative zone signing audit trùng thời gian change.

**Kết luận:** **DNSSEC validation failure** có cơ chế rõ, không phải thiếu A record. Sửa DNSSEC chain/key/clock theo DNS/security owner, không tắt validation toàn mạng. **Bác bỏ:** validating resolver không có lỗi DNSSEC và packet upstream thực bị drop, khi đó cần xét transport.

### Ca H — UDP DNS response lớn bị mất, TCP/53 vẫn khỏe

**Triệu chứng:** tên có nhiều TXT/RRSIG hoặc response lớn hay timeout, tên nhỏ vẫn trả nhanh.

**Dữ liệu:** UDP query đi ra, large UDP response bị fragmentation/drop trên middlebox; client không thấy full response. `dig +tcp` cùng qname/qtype trả NOERROR, `TC`/EDNS behavior khác theo size; firewall/reassembly counters cùng window tăng. Một phần resolver clients không fallback TCP đúng khi TC=1.

**Kết luận:** **DNS transport/fragment/EDNS issue**, không phải stale cache; cần xem middlebox UDP fragments, TCP fallback, appropriate EDNS size/PMTU theo owner. **Bác bỏ:** UDP response đầy đủ đã đến app nhưng app vẫn trả old IP, khi đó kiểm cache/runtime.

### Ca I — DNS đã đổi đúng, nhưng HTTP/2 connection cũ vẫn trỏ IP bị bỏ

**Triệu chứng:** vendor chuyển backend từ 203.0.113.10 sang 203.0.113.40. `dig` và JVM fresh lookup trả new A, nhưng một số HTTP/2 streams trên sockets lâu sống tiếp tục timeout.

**Dữ liệu:** instrumentation cho biết failed requests `connectionReused=true`, actual socket peer 203.0.113.10, socket mở từ trước cutover; không có DNS query cho các failed streams. New connections sử dụng 203.0.113.40 và thành công. Old server đã ngừng xử lý một số streams.

**Kết luận:** **stale transport reuse/connection lifecycle**, không phải recursive cache cũ. Cần pool maxLifetime/connection draining/recovery policy theo owner và test retries an toàn, không flush CoreDNS toàn cluster. **Bác bỏ:** fresh connection cũng chọn old IP do JVM cached answer, khi đó thêm application DNS cache.

### Ca J — AAAA answer hợp lệ nhưng IPv6 route không hoạt động

**Triệu chứng:** ứng dụng đôi khi chậm/fail khi gọi hostname dual-stack; `dig A` và `dig AAAA` đều NOERROR. Engineer đổ lỗi DNS round robin.

**Dữ liệu:** failed attempts chọn AAAA `2001:db8::40`; source has no viable IPv6 route/ACL to endpoint, TCP SYN packets fail (or local connect error); IPv4 A `203.0.113.40` healthy. Một số clients có Happy Eyeballs/fallback, một số ứng dụng timeout trước fallback. Không có NXDOMAIN/SERVFAIL của DNS.

**Kết luận:** **IPv6 connectivity/selection fallback** sau DNS, không phải “DNS server hỏng”. Sửa IPv6 path/ACL hoặc application address selection policy có kiểm soát; không xóa AAAA hoặc tắt IPv6 toàn hệ thống chỉ để thử. **Bác bỏ:** IPv6 TCP/TLS hoàn tất và lỗi là HTTP backend riêng.

### 19.1. Tại sao một sự cố có thể có hai nguyên nhân?

Ca D là **search expansion + private forward timeout**; Ca I có thể đồng thời có old positive cache ở một JVM. Ca H có thể có UDP fragmentation và application resolver không retry TCP. RCA nên tách **trigger, mechanism, immediate failing boundary và user outcome**, nêu requests subsets, thay vì chọn một từ chung “DNS cache” để đóng ticket.


## 20. Mười bài tập thực hành có lời giải và điều kiện bác bỏ

### Bài 1 — Đọc RCODE: không coi output trống là NXDOMAIN

**Đề:** Cùng resolver, `dig +short` không in IP ở ba lần. Full headers lần lượt:

~~~text
A: status: NXDOMAIN, ANSWER: 0, AUTHORITY contains SOA
B: status: NOERROR,  ANSWER: 0, AUTHORITY contains SOA
C: status: SERVFAIL, ANSWER: 0
~~~

Hãy phân biệt nguyên nhân sơ bộ.

**Lời giải:**
- A: `NXDOMAIN` cho QNAME được hỏi, có thể do search-expanded wrong name hoặc negative cache; kiểm SOA/TTL và actual QNAME.
- B: `NOERROR`/không có RRset qtype, có thể `NODATA` (ví dụ hỏi AAAA cho name chỉ có A); xem authority/response semantics.
- C: Resolver không hoàn thành query; kiểm upstream forwarding, validation, ACL/route hoặc overload; **không kết luận name không tồn tại**.
- `+short` mất RCODE nên không dùng một mình cho RCA. Nếu có `REFUSED`, đó là resolver policy/refusal response, cũng khác UDP timeout.

### Bài 2 — Dự đoán QNAME do `ndots:5`

**Đề:** Pod thuộc namespace `shop` có:

~~~text
search shop.svc.cluster.local svc.cluster.local cluster.local corp.internal
options ndots:5
Input from app: api.partner.example.test
~~~

Viết các QNAME **có thể được thử** và tên nào có thể đi trước khi dùng resolver tuân theo ndots semantics.

**Lời giải:** Tên nhập có **3 dấu chấm** (giữa `api`/`partner`/`example`/`test`), ít hơn 5. Với resolver theo semantics glibc thường gặp, các tên ghép:
`api.partner.example.test.shop.svc.cluster.local.`, `api.partner.example.test.svc.cluster.local.`, `api.partner.example.test.cluster.local.`, `api.partner.example.test.corp.internal.` có thể được thử trước `api.partner.example.test.`. Nếu nhập `api.partner.example.test.` với dấu chấm cuối, thường chỉ hỏi absolute name. Không khẳng định mọi client phát đủ toàn bộ queries; kiểm actual DNS logs/pcap. Nếu suffix đầu trả A đúng cú pháp nhưng sai service, client có thể dừng và đi nhầm IP.

### Bài 3 — TTL và authoritative cutover

**Đề:** Authoritative A record cũ TTL 300 s, recursive cache lưu lúc 10:00:10; operator thay A record lúc 10:01:00. Theo mô hình TTL chuẩn không serve-stale/min-max/cache eviction, recursive này có thể giữ old RRset đến khi nào?

**Lời giải:** Tối đa đến khoảng **10:05:10 UTC** cho RRset đã được cache lúc 10:00:10 với TTL 300 s, trừ refresh/eviction/policy. Thay authoritative lúc 10:01 không buộc recursive lập tức refresh. Tầng JVM/NodeLocal/proxy có thể có TTL khác; **không tuyên bố toàn bộ ứng dụng sẽ đổi IP đúng 10:05:10**. Muốn chứng minh app cache, đo fresh name-resolution event và actual selected IP.

### Bài 4 — Negative caching sau khi tạo Service

**Đề:** Một resolver nhận NXDOMAIN cho `new-api.shop.svc.cluster.local.` rồi operator tạo Service. Query trực tiếp CoreDNS sau đó trả A nhưng Pod ở Node B vẫn nhận NXDOMAIN. Phải đo gì trước khi restart CoreDNS?

**Lời giải:** So `QNAME/QTYPE` absolute ở Pod, NodeLocal và CoreDNS trong cùng time window; đọc `RCODE`, `AUTHORITY SOA`, TTL còn lại, NodeLocal negative-cache metrics; kiểm Pod UID/node và client/JVM negative cache. Nếu NodeLocal trả NXDOMAIN nhưng CoreDNS trả A, **local negative cache** hợp lý; nếu NodeLocal trả A nhưng JVM vẫn fail, nghi application negative cache hoặc runtime. Đừng restart CoreDNS vì nó đã trả A đúng.

### Bài 5 — `getent` khác `dig`: đâu là DNS server sai?

~~~text
getent ahostsv4 payments.partner.example.test
 -> 10.42.5.99

dig payments.partner.example.test. A
 -> NOERROR, 203.0.113.40

/etc/nsswitch.conf:
 hosts: files dns

/etc/hosts:
 10.42.5.99 payments.partner.example.test
~~~

**Lời giải:** **NSS files/hosts override** là nguyên nhân đầu tiên theo OS path, không phải recursive DNS sai. Tìm app actual socket peer và cách nó resolve, xác minh `hosts` có thuộc container runtime. Chỉnh bản ghi phải qua owner/release, không flush recursive cache. Nếu app vẫn dùng 203.0.113.40 dù `getent` trả 10.42.5.99, nó có thể dùng custom resolver hoặc cache riêng; dữ liệu trên chưa chứng minh app bị ảnh hưởng.

### Bài 6 — Windows split DNS và suffix search

**Đề:** Máy có VPN, `Resolve-DnsName api.corp.internal. -Server 10.20.0.53` trả private A; `nslookup api.corp.internal` theo default DNS trả NXDOMAIN; nhiều máy khác qua VPN hoạt động. Một kỹ sư định thêm `10.20.0.53` làm public DNS duy nhất toàn laptop.

**Lời giải:** Chưa nên đổi toàn máy. Kiểm `Get-DnsClientServerAddress`, `Get-DnsClientGlobalSetting`, NRPT/interface-specific DNS, suffix list, VPN split routes và Windows DNS cache. Explicit query corporate thành công chứng minh **resolver ấy trả record từ source đó**, chưa chứng minh application dùng nó. Nguyên nhân có thể **wrong resolver selection/split view**; sửa scoped NRPT/VPN policy nếu được xác minh. Không dùng public DNS cho private names.

### Bài 7 — Phân biệt UDP DNS fragmentation với cache

~~~text
dig @resolver.example.test large-record.example.test. TXT
 -> UDP timeout

dig @resolver.example.test large-record.example.test. TXT +tcp
 -> NOERROR, full TXT answer

Client capture:
 -> UDP query sent, large UDP response fragments incomplete
No TCP retry by this client implementation
~~~

**Lời giải:** Bằng chứng phù hợp với **DNS UDP response fragmentation/drop/fallback failure**, không phải cache old A. Kiểm EDNS size, TC flag, firewall/NAT fragment policy, UDP/TCP53 two-sided capture và resolver support. `+tcp` thành công không chứng minh nguyên nhân drop cụ thể nếu chưa biết flow; không tăng global `timeout` hoặc vô hiệu firewall.

### Bài 8 — Nhiều resolvers trả khác nhau, resolver nào sai?

| Nguồn | Resolver | `api.corp.internal.` A |
| --- | --- | --- |
| Corporate VPN host | Corporate DNS | 10.20.0.15 |
| Cloud Pod | VPC DNS | 10.30.4.20 |
| External laptop | Public recursive | NXDOMAIN |

**Lời giải:** Chưa có đủ dữ liệu nói ai sai: đây có thể là **split-horizon DNS theo network view** đúng thiết kế. Xác định app Pod mong đợi đi route tới IP nào, conditional forwarding/view policy, source subnet, hostname và authentication. Nếu Pod cần corporate service `10.20.0.15` nhưng nhận VPC `10.30.4.20` unreachable, kiểm resolver selection/forwarding của Pod. Không đổi tất cả resolvers cùng trả IP public.

### Bài 9 — Chọn điểm capture và kết luận có điều kiện

~~~text
P1 Pod: QUERY api.corp.internal. A -> NodeLocal
P2 NodeLocal: received query, cache miss
P2 NodeLocal: forwarded query to CoreDNS
P3 CoreDNS: no matching query in short tcpdump
P4 Corporate recursive: no query found in logs
~~~

**Lời giải:** Ranh giới nghi là **NodeLocal egress→CoreDNS ingress**, nhưng chưa VERIFIED nếu `P3` có nhiều replicas, NodeLocal chọn khác, filter/capture netns/clock khác, DNAT/UDP source port đổi hoặc P3 packet drops do overload. Xác minh exact 5-tuple/rcode, CoreDNS chosen endpoint, P2 actual packet egress và P3 capture coverage; nếu CNI logs có DROP đúng flow/time thì kết luận mạnh hơn. Chỉ sau đó kiểm policy/route và scoped remediation.

### Bài 10 — Lập kế hoạch khoanh vùng tích hợp

**Đề:** Sau deploy, 15% Java Pods báo `UnknownHostException` cho `payments.partner.example.test`; một số `dig +short` trả đúng IP. Kubernetes dùng `ndots:5`, NodeLocal DNSCache và corporate conditional forwarding qua VPN. Không được xóa cache, restart DNS hay sửa route trước RCA. Hãy lập kế hoạch.

**Đáp án mẫu:**

1. Ghi incident UTC, affected Pod UID/node/zone/version, exact input hostname, exception cause, eligible DNS lookup count/error rate.
2. Chọn failing Pod và healthy control cùng app version/namespace/route, ưu tiên thêm control cùng node và khác node.
3. Đọc `/etc/resolv.conf`, Pod `dnsPolicy/dnsConfig`, NSS/hosts và actual configured nameserver; không đổi.
4. Ghi application resolver behavior (Java positive/negative cache, custom resolver, connection reused/new) và actual IP nếu có.
5. So `getent ahostsv4` với `dig` full output cho absolute A/AAAA, từ **chính failing Pod**.
6. Thử tên có và không có trailing dot; quan sát actual search-expanded QNAME bằng scoped DNS capture/log.
7. So exact QNAME/QTYPE từ Pod tới NodeLocal, approved CoreDNS và corporate recursive, giữ source/view/time.
8. Đọc RCODE, AA/RD/RA/TC, TTL, SOA negative answer, CNAME chain, query elapsed.
9. So NodeLocal/cache hit/miss và CoreDNS forward errors/timeout; kiểm corporate VPN route/DNS port 53 only if upstream hypothesis.
10. Nếu DNS UDP timeout/response lớn, đối chiếu TCP/53 và EDNS có phê duyệt; không gán ngay fragmentation.
11. Ghép application request IDs/trace spans với DNS queries/timing và new TCP connection IP; tách DNS lookup khỏi TLS/HTTP errors.
12. Đặt H1 stale negative cache, H2 search suffix collision/latency, H3 upstream forward timeout; ghi **dấu hiệu bác bỏ** cho từng H.
13. Chốt last-good/first-bad boundary, coverage thiếu và confidence; chưa có chứng cứ thì nêu UNKNOWN.
14. Đề xuất một thay đổi hẹp có owner/approval/canary/rollback; không xóa toàn DNS caches.
15. Đo lại cùng qname/source/client/path/load và cả application TCP/TLS/HTTP success; gửi RCA và monitoring follow-up.

**Không đạt** nếu chỉ ghi “`dig` OK nghĩa DNS OK” hoặc “flush cache/restart CoreDNS sẽ giải quyết”; cả hai bỏ qua runtime/search/upstream path.

### 20.1. Cách đánh giá lời giải

Bài đạt khi **QNAME/QTYPE/RCODE đúng, source/resolver path rõ, phân biệt cache vs suffix vs upstream vs TCP**, có first-failure boundary, bằng chứng bác bỏ, mức tin cậy và biện pháp không phá hệ thống. Một câu trả lời “lỗi DNS có thể do nhiều nguyên nhân” mà không đề xuất phép thử cụ thể chưa đạt mục tiêu thực hành.


## 21. Bài lab tổng hợp: ba Pod, một hostname và hai failure modes

### 21.1. Điều kiện lab

Giả định người hướng dẫn đã chuẩn bị **môi trường lab được phép**; không thay DNS production để mô phỏng:

~~~text
Source A — Old JVM, node-b, namespace shop
  resolver: ndots:5, NodeLocal=169.254.20.10
  application: reusable HTTP/2 client

Source B — New JVM, node-b, namespace shop
  same NodeLocal/DNS settings

Source C — New JVM, node-a, namespace shop
  NodeLocal cache on another node

Intended hostname: gateway.partner.example.test.
New A: 203.0.113.40
Old A: 203.0.113.10
~~~

Các hostname, IP và Pod labels là **giả lập**. Người học có thể dùng transcript được cung cấp thay vì chạy lệnh; không cần tạo outage để làm bài.

### 21.2. Kết quả đo đã cung cấp

| Test lúc 10:30 UTC | Source A | Source B | Source C |
| --- | --- | --- | --- |
| `dig FQDN.` tới NodeLocal | A mới 203.0.113.40 | A mới 203.0.113.40 | A mới 203.0.113.40 |
| `getent ahostsv4` tên không dấu cuối | 10.42.7.99 | 10.42.7.99 | 203.0.113.40 |
| `dig +search` qname đầu | Có suffix `shop.svc.cluster.local` | Cùng suffix | Cùng suffix |
| Response qname đầu | A=10.42.7.99 | A=10.42.7.99 | NXDOMAIN |
| Actual application socket peer | 203.0.113.10 | 10.42.7.99 | 203.0.113.40 |
| TCP/TLS | Old peer resets streams | TLS name mismatch | Healthy |
| New DNS query for failing app call | Không (reused socket) | Có fresh lookup | Có fresh lookup |

### 21.3. Câu hỏi 1: vì sao `dig FQDN.` đúng cả ba mà app vẫn fail?

**Lời giải:** `dig` hỏi **absolute QNAME** và không quan sát existing HTTP client socket. Source B chọn 10.42.7.99 do search collision; Source A dùng reused socket cũ 203.0.113.10. Đây là **hai nguyên nhân khác nhau** dù logical hostname giống nhau. Không được kết luận “NodeLocal cache bị hỏng” cho cả ba chỉ từ output của `getent`.

### 21.4. Câu hỏi 2: Node B có lỗi cache không?

Source A/B cùng node-b và `getent` trả 10.42.7.99; có thể NodeLocal giữ positive cache của **suffix-expanded name** hoặc record nội bộ thật sự tồn tại. Để phân biệt, kiểm QNAME gốc trên wire, NodeLocal cache TTL và CoreDNS authoritative cluster data. Nếu suffix record hợp lệ, NodeLocal trả đúng tên đã được hỏi, còn lỗi chính là **search policy/hostname collision**. Cache cũ chỉ được xác nhận nếu answer ở NodeLocal không còn khớp authoritative expected record trong cùng view/TTL.

### 21.5. Câu hỏi 3: Source C cho thấy điều gì?

Source C NodeLocal trả NXDOMAIN cho suffix; resolver sau đó hỏi absolute và nhận public A. Có thể do **cache/view/record timing khác nhau**, không chứng minh “Node A DNS tốt hơn” nếu chưa so cùng time, QNAME, resolver view và source policy. Xác minh NodeLocal cache entries và CoreDNS data tại đúng cửa sổ.

### 21.6. Câu hỏi 4: remediation theo từng nguồn

- **Source B:** canary chỉ định đúng absolute name/điều chỉnh search behavior theo client library, giữ Host/SNI hợp lệ; verify new connection chọn 203.0.113.40.
- **Source A:** phải kiểm lifecycle của old HTTP/2 connection/pool; sửa search suffix không tự đóng socket cũ.
- **Node B:** so suffix answer với CoreDNS và TTL; nếu stale cache, canary cache policy scoped theo owner.
- **Cả ba:** đo cùng request route, new/reused sockets và HTTP success; không flush mọi DNS caches.

### 21.7. Phiếu chấm

| Tiêu chí | Điểm tối đa |
| --- | ---: |
| Phân biệt absolute QNAME và suffix | 2 |
| Phân biệt `getent` vs `dig` | 2 |
| Source A được xác định socket reuse | 2 |
| Source B được xác định search collision | 2 |
| Source C còn cache/view hypothesis phải kiểm | 2 |
| Có canary/rollback và actual peer validation | 2 |
| **Tổng** | **12** |

## 22. Ma trận remediation: không chữa mọi DNS issue bằng flush

### 22.1. Hành động theo ranh giới đã xác minh

| Ranh giới và bằng chứng | Giải pháp ưu tiên cân nhắc | Rủi ro/điều kiện |
| --- | --- | --- |
| Static hosts/NSS override | Sửa mapping ở đúng image/host configuration | App/legacy dependencies |
| JVM positive cache stale | Sửa cache lifecycle đúng JDK/runtime | Security properties, HTTP pools |
| JVM negative cached exception | Kiểm negative TTL và retry/backoff | Query storms sau giảm TTL |
| NodeLocal stale NXDOMAIN | TTL/SOA/cache behavior hoặc rollout order | Không flush cả cluster |
| Search suffix collision | Sửa input name, suffix/`ndots` scoped | Internal short-name dependencies |
| Search suffix timeout | Kiểm private conditional forwarder, query sequence | Private namespace leak |
| CoreDNS forward unreachable | Sửa route/ACL/forward endpoint theo source | UDP/TCP53, VPN routes |
| DNSSEC SERVFAIL verified | Sửa signing/DS/time/trust chain | Không tắt DNSSEC validation |
| REFUSED source ACL | Sửa recursion ACL/view đúng clients | Không mở public recursion |
| UDP fragmented DNS response loss | Kiểm EDNS/PMTU/fragment policy, TCP fallback | Large DNSSEC answers |
| Old IP still in pooled HTTP2 socket | Connection draining/recovery lifecycle | In-flight requests, SNI/Host |
| Wrong split DNS resolver | Sửa NRPT/VPN/conditional forwarding | Không gửi private names public |
| DNS succeeded, TCP SYN failed | Route/ACL/NAT/endpoint listener | Two-sided capture |
| DNS succeeded, TLS certificate mismatch | SNI/Host/cert identity | Không bỏ certificate validation |
| DNS succeeded, HTTP 504 backend | Backend/proxy/DB queue | Không sửa resolver |

### 22.2. Quy trình thay đổi hẹp

1. **Owner/approval:** DNS platform, app, Kubernetes/network/security phù hợp.
2. **Scope:** một application/namespace/source node, một conditional forward zone hoặc một resolver view.
3. **Baseline:** QNAME/QTYPE/RCODE/TTL, cache hit/miss, DNS p95, actual IP, user error rate.
4. **Mediator dự đoán:** search queries giảm, stale answers biến mất sau TTL, upstream timeouts giảm hoặc wrong IP không được chọn.
5. **Control cohort:** cùng request class/source path/traffic, không đổi toàn fleet.
6. **Guardrails:** NXDOMAIN/SERVFAIL, resolver CPU, TCP reconnect storm, HTTP 5xx/p99.
7. **Rollback:** có thể không thấy hiệu quả ngay vì cache TTL và established sockets còn tồn tại.
8. **Retest:** nhiều requests, cùng QNAME/QTYPE/protocol/Host/SNI/source với đủ samples.

Tăng TTL có thể giảm query load nhưng giữ IP cũ lâu; giảm TTL có thể tăng query rate và không hủy cached answer cũ lập tức. Chọn theo hành vi thực và năng lực resolver.

### 22.3. Không thực hiện như phép thử đầu tiên

~~~text
Do not run without evidence and approved change:
- Flush DNS caches on every OS/JVM instance
- Restart CoreDNS/NodeLocal DNSCache across a cluster
- Set ndots:1 or clear search suffixes globally
- Force networkaddress.cache.ttl=0 on all Java services
- Replace private corporate DNS with public resolver
- Disable DNSSEC, mTLS or TLS hostname verification
- Block all UDP/53 or force TCP/53 fleet-wide
- Retry random DNS names at high volume to force cache misses
- Flush conntrack or change VPN routes while investigating DNS
- Store unredacted DNS/HTTP payload logs in public dashboards
~~~

Những hành động này thay nhiều trạng thái và có thể gây gián đoạn, mất bằng chứng, rò tên miền nội bộ hoặc làm upstream quá tải.


## 23. Mẫu biên bản điều tra và RCA cho DNS cache/search/upstream

### 23.1. Phiếu thu thập

~~~text
INCIDENT ID / severity / owner / UTC window:
User impact and exact application exception/cause:
Source application/runtime/JDK version, Pod UID/host/node/zone:
Input hostname string, trailing dot yes/no, QTYPE A/AAAA/etc:
Resolver client library and proxy/DoH/DoT context:
Source network namespace/interface/IP family, VPN/split DNS:
Resolver config nameserver/search/ndots/timeout/attempts:
NSS hosts order / hosts override / Windows NRPT/suffix:
Real local stub/NodeLocal/CoreDNS/recursive/authority path:
Actual QNAMEs sent (including suffix-expanded names):
For each DNS query: source/dest IP:port, ID, QTYPE, RCODE:
Answers: CNAME/A/AAAA and TTLs, SOA negative information:
Query time, retries, UDP/TCP53, TC flag, EDNS options:
Application positive/negative cache and selected IP:
Connection reused/new, TCP peer, local route:
DNS split view, conditional forwarding and expected address:
NodeLocal/CoreDNS cache hit/miss, forward errors/timeouts:
Recursive/authority zone, DNSSEC and resolver policy if applicable:
Capture points, time sync, filters, packet drops/offloads:
Failure scope and comparable healthy control:
Last confirmed good boundary:
First confirmed bad or UNKNOWN boundary:
H1 cache: prediction and falsifying evidence:
H2 search suffix: prediction and falsifying evidence:
H3 upstream: prediction and falsifying evidence:
Other possible causes: TCP/TLS/HTTP, backend, proxy:
Confidence VERIFIED / LIKELY / UNKNOWN and data gaps:
Safe remediation target and exact change scope:
Owner/approval, canary, stop conditions, rollback:
Before/after same-source/name/QTYPE/traffic results:
Application TCP/TLS/HTTP outcome, regressions and remaining gaps:
Data classification/redaction/storage/retention:
Follow-up monitoring and responsible owner:
~~~

### 23.2. RCA mẫu: collision do search đã được kiểm chứng

> “Nhóm Pod `order-api` thuộc namespace `shop` gọi `api.partner.example.test` không có dấu chấm cuối, trong môi trường `ndots:5`. DNS capture tại Pod cho thấy truy vấn đầu tiên là `api.partner.example.test.shop.svc.cluster.local.`, trả A=10.42.5.99; application mở TCP tới IP đó và TLS xác thực hostname thất bại. Truy vấn absolute `api.partner.example.test.` từ cùng source trả A=203.0.113.40 và kết nối TLS/HTTP trên **new socket** hoàn tất. Kết luận **search expansion chọn sai tên/IP cho nhóm requests này** đã được xác minh; external authoritative DNS không có bằng chứng sai. Đề xuất chuẩn hóa cách chọn absolute name theo đúng client API, kiểm SNI/Host khi đổi tên và canary một nhóm Pods, theo dõi lookup/selected IP/HTTPS outcome.”

### 23.3. RCA mẫu: upstream nghi vấn nhưng thiếu bằng chứng

> “NodeLocal DNS ở node-b trả `SERVFAIL` cho `db.corp.internal.`, trong khi `payments.shop.svc.cluster.local.` vẫn trả A. CoreDNS forward-error metrics cho conditional zone tăng, tuyến VPN tới corporate DNS có thay đổi. Chưa có capture phía corporate resolver hoặc log confirm query có tới server. Đánh giá **LIKELY vấn đề forwarding/reachability của private zone**, chưa VERIFIED liệu route drop hay resolver ACL trả policy error. Bước tiếp: so source IP và UDP/TCP53 packets/counters ở forwarder và corporate DNS trong cửa sổ có quyền; chưa thay cache TTL hay restart toàn CoreDNS.”

### 23.4. RCA mẫu: DNS đã đúng nhưng HTTP đọc chậm

> “Trong cửa sổ sự cố, `getent`, direct resolver và application connection event cùng chọn expected IP; client reused TCP/TLS connection đã established. Backend nhận request ID, query DB chờ lock 8 giây và proxy chạm HTTP 504 ở deadline 5 giây. DNS không phải immediate failure của nhóm requests đã ghép. Chuyển xử lý sang backend transaction/DB wait, không sửa DNS cache/Search Domain để chữa HTTP 504.”

### 23.5. Khi không có dữ liệu của một hop

Một managed DNS service có thể không cho raw packet capture hoặc query logs per-client. Có thể ghi **VERIFIED tại client** rằng timeout xảy ra trong name lookup, **LIKELY tại upstream forwarding** khi lỗi trùng per-zone forward-error metrics, và **UNKNOWN** về hop đầu tiên thật sự drop nếu không có provider evidence. Không dựng packet trace giả, không khẳng định “đã tới authority” chỉ từ local flow log ACCEPT.

### 23.6. Bàn giao đúng nhóm sở hữu

| Ranh giới có evidence | Nhóm phối hợp | Dữ liệu bàn giao |
| --- | --- | --- |
| Application cache/connection reuse | App/runtime owner | JVM/client events, selected IP, positive/negative TTL, old socket |
| Linux NSS/hosts | Endpoint/OS owner | `nsswitch` hosts order, getent vs dig, changed image |
| Windows NRPT/split DNS | Endpoint/VPN owner | Interface policy, suffix list, default vs corporate resolver |
| Kubernetes search/`ndots` | Kubernetes/app team | Pod UID/dnsPolicy/resolv.conf, actual suffix QNAMEs |
| NodeLocal cache | Platform/DNS | Node ID, negative entry TTL, cache hit/miss, upstream responses |
| CoreDNS forwarding | Platform/DNS/network | Forward zone, target resolver, query/timeout metrics |
| Resolver ACL/DNSSEC | DNS/security | REFUSED/SERVFAIL, source IP/view, DS/RRSIG validation logs |
| DNS UDP/TCP transport | Network/firewall | UDP/53/TCP/53, EDNS/TC/fragment/ICMP, two-sided pcap |
| TCP/TLS/HTTP after DNS | Network/app/proxy | Actual IP/port, SYN/TLS alert, request/response timeline |

Không chuyển một HTTP 504 sang DNS team chỉ vì hostname xuất hiện trong URL. Chọn team theo **first verified failed boundary**, và ghi dữ liệu còn thiếu nếu chưa rõ.

## 24. Những ngộ nhận thường làm hỏng bài thực hành

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`dig +short` không có IP nghĩa NXDOMAIN.” | Đọc full RCODE/sections: NODATA, SERVFAIL, REFUSED và timeout khác nhau |
| “`dig` đúng ở laptop thì DNS Pod chắc khỏe.” | Source resolver/namespace/view/cache khác |
| “`getent` và `dig` bắt buộc cùng kết quả.” | NSS/hosts/search/cache và direct DNS scope khác |
| “Tên có nhiều dấu chấm là tuyệt đối.” | Không có dấu chấm cuối vẫn có thể search expansion theo `ndots` |
| “`ndots:5` bắt resolver luôn phát năm queries.” | Thử tên/suffix tùy số dấu chấm, cache, RCODE và client implementation |
| “Search suffix chỉ ảnh hưởng tên một từ.” | FQDN-looking names không trailing dot vẫn có thể bị ghép |
| “Một suffix query trả NXDOMAIN nghĩa hostname gốc không tồn tại.” | QNAME suffix khác absolute desired QNAME |
| “CoreDNS trả NXDOMAIN chắc authoritative external sai.” | Có thể client hỏi sai QNAME nội bộ hoặc cache negative |
| “NOERROR luôn có A.” | NODATA hoặc qtype khác có thể không có A |
| “NXDOMAIN và SERVFAIL là một loại.” | Name absent vs resolver failure/validation |
| “REFUSED là firewall drop DNS packet.” | Là DNS response từ chối/policy; packet đã đến responder |
| “TTL 60 nghĩa mọi app đổi IP sau 60 giây.” | Cache nhiều tầng và connection reuse |
| “Hạ TTL lúc cutover xóa ngay cache cũ.” | Existing cached RRsets chưa tự refresh |
| “Không thấy UDP/53 là app không hỏi DNS.” | Cache, DoH/DoT, proxy hoặc sai capture point |
| “NodeLocal không forward packet nghĩa drop.” | Cache hit có thể trả trực tiếp |
| “Nhiều A records là DNS hỏng.” | Round-robin, load balancing hoặc headless Service |
| “A đúng là IPv6 connection cũng khỏe.” | AAAA và IPv6 route/TLS phải đo riêng |
| “SERVFAIL chỉ do upstream down.” | DNSSEC, forwarding loop, validation, overload, ACL cũng có thể |
| “TCP/53 không cần nếu UDP/53 mở.” | TC fallback và large responses phụ thuộc TCP |
| “`dig +tcp` thành công chứng minh firewall UDP block.” | Cần UDP packet/fragment/EDNS evidence |
| “DNSSEC validation có lỗi nên tắt DNSSEC cho nhanh.” | Sửa chain/trust/zone/time, giữ bảo mật |
| “Corporate và public resolver phải trả cùng IP.” | Split DNS views có thể cố ý khác |
| “Public resolver giúp sửa mọi private hostname.” | Private zones có thể rò thông tin và không tồn tại ở public DNS |
| “`/etc/resolv.conf` ở host giống Pod.” | Pod dnsPolicy/netns/NodeLocal khác |
| “Pod mới khỏe chứng minh cache của Pod cũ lỗi.” | App version/source/route/pool/cold cache cũng khác |
| “JVM UnknownHostException luôn là DNS network timeout.” | Negative cache/NSS/search/driver/root cause khác |
| “DNS lookup thành công nghĩa TCP/TLS/HTTP cũng thành công.” | IP path, SNI/cert và backend còn lỗi |
| “Restart CoreDNS làm hết lỗi nghĩa CoreDNS bug.” | Caches, connection states, routing, load thay đồng thời |
| “Flush OS cache làm sạch mọi app caches.” | JVM/browser/proxy/HTTP2 sockets độc lập |
| “Một HTTP 200 sau fix chứng minh hết lỗi intermittent.” | Cần same-source path/load và đủ samples |
| “Không có raw pcap thì phải đoán.” | Có thể báo LIKELY/UNKNOWN dựa logs/metrics và xin evidence cụ thể |

### 24.1. Bốn lỗi tư duy cần tự kiểm

1. **Sai đối tượng:** query `payments.shop.svc.cluster.local.` nhưng so `payments.partner.example.test.`.
2. **Sai nguồn:** `dig` ở laptop đại diện DNS của Java Pod/VPN client.
3. **Sai tầng:** `Read timed out` sau HTTP request được gửi bị gọi là cache DNS lỗi.
4. **Sai thời điểm:** DNS answer hiện tại dùng để phủ định negative cache trong sự cố 30 phút trước.

Một kết luận có thể sai dù từng lệnh đều chạy thành công nếu một trong bốn trục bị lệch.

## 25. Tổng kết: chọn một QNAME, một source và tìm ranh giới trả sai đầu tiên

- **Cache, search domain và upstream là ba tầng nguyên nhân khác nhau.** Cache có thể trả stale positive/negative answer; search/`ndots` có thể thay QNAME; upstream có thể trả SERVFAIL/REFUSED/timeout hoặc khác DNS view.
- **Đầu tiên cố định hostname, QTYPE, source, resolver, UTC window và actual client API.** Không xem `dig` ở laptop là bằng chứng của JVM/Kubernetes/Windows qua VPN.
- **Đọc full DNS response:** `RCODE`, ANSWER, AUTHORITY/SOA, TTL, TC, QNAME, QTYPE và SERVER; `+short` không đủ chẩn đoán lỗi âm/upstream.
- **Thử absolute FQDN với dấu chấm cuối và test search behavior riêng** để xác minh suffix-expanded QNAME; `ndots:5` ở Kubernetes có thể gây queries internal trước external.
- **Tách name service API với direct DNS:** Linux `getent`/`resolvectl`, Windows DNS Client/NRPT/`Resolve-DnsName` và raw `dig`/`nslookup` có phạm vi khác.
- **Đi từ Pod/application tới local stub/NodeLocal, CoreDNS, forwarder/recursive, authoritative.** So cùng QNAME/QTYPE, resolver source view và timestamp; không giả định mỗi cache miss đi tất cả các tầng.
- **Cache TTL không đồng nghĩa vòng đời connection.** JVM/browser/NodeLocal/recursive positive/negative caches và HTTP/2 pooled sockets có clocks/lifetimes riêng.
- **DNS upstream không chỉ UDP/53:** TCP fallback, EDNS, DNSSEC và conditional forwarding/split DNS có thể là ranh giới lỗi; DoH/DoT có thể bypass packet capture port 53.
- **DNS thành công không có nghĩa network/HTTP thành công.** Sau A/AAAA đúng vẫn phải kiểm actual IP/route, TCP SYN/SYN-ACK, TLS SNI/certificate và HTTP request/response nếu triệu chứng tiếp diễn.
- **Capture đúng điểm, hẹp và an toàn:** QNAME/QTYPE, UDP/TCP53, pre/post proxy/NAT, timestamps, packet drops và timeout; nếu cache hit thì không có upstream query là bình thường.
- **Đặt ít nhất hai giả thuyết có phép bác bỏ và chọn remediation đúng ranh giới.** Không flush caches/restart toàn DNS/change `ndots` global chỉ để thử, vì sẽ phá chứng cứ và có thể gây lỗi mới.
- **Hậu kiểm cần cùng source, resolver, QNAME/QTYPE, protocol, tải và đủ số mẫu**, kiểm cả DNS metrics lẫn TCP/TLS/HTTP user outcome. Báo VERIFIED, LIKELY hoặc UNKNOWN theo chất lượng bằng chứng.

**Nguyên tắc cuối:** khi gặp lỗi “không resolve được hostname”, hãy hỏi **“ứng dụng thực sự hỏi QNAME/QTYPE nào, đã áp search suffix/ndots ra sao, tầng cache nào trả kết quả hoặc giữ lỗi, resolver upstream nào nhận query và trả RCODE gì, cuối cùng ứng dụng chọn IP/socket nào?”**. Tìm được **ranh giới đầu tiên sai hoặc không trả lời** rồi mới thay một cấu hình có kiểm soát; nếu chưa có bằng chứng, tiếp tục đo chứ không xóa cache theo phỏng đoán.
