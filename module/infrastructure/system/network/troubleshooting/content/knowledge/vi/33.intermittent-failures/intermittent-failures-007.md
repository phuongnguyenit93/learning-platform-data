# Đối chiếu luân chuyển chứng thư, triển khai và thay đổi tuyến

Một hệ thống thanh toán gặp lỗi HTTPS ngắt quãng sau 10:00: cứ khoảng 20 yêu cầu thì 2–3 yêu cầu thất bại, một số trả `502`, số khác báo `SSLHandshakeException`. Trong cùng khoảng, đội PKI vừa gia hạn chứng thư tại Ingress, đội ứng dụng triển khai phiên bản mới, đội mạng thay quảng bá tuyến VPN/BGP để chuyển lưu lượng sang trung tâm dữ liệu dự phòng. Từng đội đều thấy “thay đổi của mình hoàn tất” trên dashboard, nhưng không đội nào chứng minh được **một request thất bại cụ thể** đã đi qua certificate, Pod và next hop nào.

Một kỹ sư lấy mốc `10:00:04` là thời điểm certificate được cập nhật, nhìn thấy lỗi đầu tiên lúc `10:00:05` và kết luận “gia hạn chứng thư gây sự cố”. Tuy nhiên, client đã giữ TLS connection từ trước nên **không handshake mới**, hoặc DNS đã chuyển sang một IP khác với certificate cũ; đôi khi backend HTTP `503` do Pod chưa ready cũng xảy ra cùng phút. Ngược lại, nếu các TCP connections mới đến đúng Ingress B xuất hiện `certificate_unknown`, kiểm tra chứng thư B có SAN thiếu hostname, trong khi Ingress A vẫn có certificate hợp lệ, thì sự kiện luân chuyển chứng thư **có thể là nguyên nhân thật** — nhưng cần ghép điểm đến và chứng thư được trình bày trong **chính lượt handshake lỗi**.

Bài thuộc chương **Lỗi gián đoạn** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu của module là luyện chẩn đoán có hệ thống từ xác định triệu chứng/phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS, HTTP và dùng đo đạc, packet/log evidence thay vì sửa cấu hình theo phỏng đoán. Trong bài này, chúng ta học cách **đối chiếu luân chuyển chứng thư, triển khai ứng dụng và thay đổi tuyến với lỗi kết nối xảy ra từng lúc**, tìm chuỗi nhân quả của từng cohort, chứ không kết luận từ một đồ thị thời gian giống nhau.

> **Phạm vi và an toàn:** Các hostname, request ID, địa chỉ public trong các dải tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và private CIDRs trong bài là giả định. Chỉ điều tra các hệ thống được cấp quyền. Log TLS, proxy, cloud, Kubernetes và certificate metadata có thể làm lộ danh tính nội bộ, service topology hoặc thông tin khách hàng. **Không** chia sẻ private key, token, Authorization headers, session tickets, TLS key logs, full packet bodies hoặc secret YAML. Mặc định dùng lệnh chỉ đọc và phép thử giới hạn, không rollback, restart, ép route failover, xoá Secret/Pod, tắt kiểm tra certificate, nới firewall, thay BGP hoặc chuyển traffic khi chưa có owner, phê duyệt, kế hoạch quay lui và đánh giá tác động.

---

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **ba thay đổi trùng thời gian** — certificate rotation, rolling deployment, route/DNS change — chưa chứng minh thay đổi nào gây intermittent failure.
2. Xây dựng bảng sự kiện thống nhất theo UTC, phân biệt event time với log ingestion time, đo sai số đồng hồ và thời gian propagation.
3. Ghép một yêu cầu tới **TLS endpoint/certificate fingerprint, server IP, backend Pod/version, proxy hop, đường định tuyến và TCP connection** đã dùng.
4. Phân biệt lỗi **TCP connect**, **TLS handshake/certificate validation**, **mTLS**, **HTTP/proxy 502/503/504** và lỗi ứng dụng.
5. Phân biệt leaf certificate, intermediate CA, root trust, SAN, SNI, EKU, NotBefore/NotAfter, OCSP/revocation và cơ chế hot-reload.
6. Giải thích vì sao luân chuyển chứng thư có thể chỉ ảnh hưởng **kết nối TLS mới**, còn pooled/keepalive connections đang tồn tại vẫn tốt.
7. Kiểm tra trạng thái rollout, Ready/available replicas, EndpointSlice, LB target health, termination/drain và khác biệt phiên bản.
8. Đọc route selection theo **source/destination IP thực**, BGP route convergence, NAT/ECMP, primary/backup tunnels và asymmetric return path.
9. Phân biệt DNS resolution, TTL/cache, weighted answers với route change ở cấp IP; nhận diện hostname có nhiều A/AAAA/edge addresses.
10. Dùng các lệnh read-only `openssl s_client`, `curl --resolve`, `dig`, `ss`, `ip route get`, `kubectl rollout history/status` và logs/captures có giới hạn.
11. Thiết kế ma trận đối chứng trước/sau, endpoint A/B, Pod cũ/mới, v4/v6, new/reused connection, mTLS client cũ/mới mà không bypass security.
12. Xác định false correlation, concurrent causes, thứ tự nguyên nhân–hậu quả, ảnh hưởng cache/connection reuse và sampling bias.
13. Viết giả thuyết có **predicted observation** và phép thử phản chứng, xác định ranh giới thiếu bằng chứng.
14. Tạo báo cáo incident, tiêu chí khắc phục, rollback và hậu kiểm nhiều chu kỳ/khu vực mà không khẳng định quá mức.

## 2. Ba nhóm thay đổi, ba cơ chế lỗi riêng

| Nhóm | Control-plane/config event | Data-plane/app impact có thể xảy ra | Dấu hiệu then chốt |
|---|---|---|---|
| **Certificate rotation** | Secret/cert store/certificate reference đổi | TLS handshake mới thấy chứng thư cũ/sai, thiếu intermediate CA, mTLS trust không đồng bộ | Peer cert chain, SNI, fingerprint, handshake alert |
| **Deployment** | Deployment revision/ReplicaSet/Pod/image/config đổi | Chuyển upstream sang Pod lỗi, port sai, readiness sớm, connection drain sai | Pod UID/version/EndpointSlice, LB target, HTTP status |
| **Route/path change** | BGP advertisement, route table, DNS target, LB algorithm, VPN preference đổi | TCP timeout, asymmetric return, đổi edge/proxy/TLS endpoint, loss trong convergence | Selected route, actual source/dest, nexthop, packet/flow evidence |

Ba nhóm **không tách biệt hoàn toàn**. Một route change có thể đưa client tới một LB có certificate sai. Rollout Ingress mới vừa đổi certificate lẫn backend selection. Certificate reload lỗi có thể làm proxy reset listener, dẫn đến `502` giống deploy. Vì thế bài điều tra phải xác định **mối liên kết cụ thể trên request**, không chỉ gắn nhãn “TLS error” hoặc “network error”.

### 2.1. Mọi thay đổi có hai thời điểm

- **Configuration accepted:** API/platform đã nhận desired state.
- **Effective on data plane:** listener/router/Pod/proxy thật sự áp giá trị mới cho traffic.

Ví dụ `kubectl apply` thành công lúc 10:00:00 không chứng minh mọi Ingress proxy đã reload certificate đúng lúc đó. BGP policy commit tại controller chưa chứng minh remote peers đã học và chọn route mới. Deployment revision đã tăng chưa chắc Pods mới Ready hoặc nhận traffic. Cần đo cả **control plane** và **request outcome**.

## 3. Chuỗi ranh giới cần dựng cho một request

```text
Client A / request ID / clock A
    |
    +-- Resolver: A / AAAA / DNS cache / service discovery
    |
    +-- TCP destination? Direct origin, explicit proxy or egress gateway
    |                  TLS SNI/hostname, client truststore, certificate state
    v
Public LB / CDN / Cloud edge / clock B
    |  certificate chosen by SNI, TLS negotiation and session reuse
    v
Ingress / reverse proxy / service mesh / clock C
    |  upstream selection, retries, ready target pool, mTLS client identity
    v
Kubernetes Service -> EndpointSlice -> Pod UID / revision / node
    |  app port, pod readiness, handler, downstream HTTP status
    v
Backend / DB / network CNI / clock D

Possible path overlay:
  ISP -> BGP/transit/VPN/NAT/ECMP -> chosen edge or region
  Return route may differ from forward route
```

Khi request fail phải ghi **nó tới đâu**. Nếu TCP SYN không tới LB, bắt đầu ở IP/routing/firewall. Nếu TCP kết nối thành công và nhận TLS alert, kiểm tra đúng TLS peer/certificate. Nếu TLS đã xác minh và HTTP `503` do không có healthy upstream, kiểm tra backend/service. Một exception có thể bị SDK/proxy gói lại, vì thế cần đọc nested cause, request ID, connection 5-tuple và source của HTTP status.

## 4. Vì sao lỗi “lúc được lúc không” khó hơn lỗi liên tục?

Intermittent failure thường phụ thuộc một biến ẩn:

- Client dùng DNS cache khác nhau hoặc DNS weighted answers dẫn tới edge A/B.
- TLS connection pool hoặc session resume: connection cũ hoạt động, handshake mới fail.
- Một trong nhiều Ingress replicas vẫn dùng certificate cũ.
- Một số Pod ở revision mới lỗi; load balancer phân phối theo tỷ lệ.
- Traffic của một AZ/ISP đi route mới, AZ khác vẫn tuyến cũ.
- IPv4 và IPv6 định tuyến tới edge/certificate khác nhau.
- Gateway proxy giữ upstream keepalive cũ sau deploy/drain.
- Certificate client mTLS chỉ hết hạn trên một nhóm job/sidecar, không phải mọi requests.
- BGP convergence/route flap vài giây: chỉ những requests trùng khoảng mới mất.
- Retry mask lỗi: logical request HTTP 200 nhưng một attempt gặp TCP reset.
- Metrics sampling hoặc log ingestion khiến tỷ lệ lỗi được nhìn méo lệch.

**Câu hỏi đầu tiên không phải “ai vừa thay đổi?” mà là “tập hợp request nào fail, cùng đi qua điều kiện gì khác nhóm PASS?”**

### 4.1. Chia cohort có ý nghĩa

| Cohort | Có thể giải thích khác biệt nào? |
|---|---|
| New TLS connection vs reused connection | Rotation/reload/trust ảnh hưởng handshake |
| Edge A vs Edge B / từng LB IP | Certificate/route/LB target lệch |
| Revision old vs new | Code/config/deploy regression |
| Client version/truststore/cert serial | CA/certificate compatibility |
| IPv4 vs IPv6 | DNS/route/policy dual stack |
| Primary vs backup VPN/region | BGP/route failover |
| Namespace/AZ/node | CNI/SG/EndpointSlice/route scope |
| HTTP/2 vs HTTP/3 | TCP/TLS versus QUIC, LB/UDP path |
| Cold connection vs pooled | DNS, TCP, TLS, LB connection distribution |
| Failed attempt vs succeeded retry | SDK retries che lỗi tầng dưới |

Cohort phải dựa trên **thông tin đã quan sát được**, không tự dựng cột “edge=bad” khi chưa xác định đúng endpoint.

## 5. Tương quan thời gian chưa chứng minh nhân quả

Một chuỗi giả định:

```text
10:00:00.000  Certificate Secret updated
10:00:00.500  Deployment new revision rollout starts
10:00:01.000  Network controller accepts new BGP route policy
10:00:01.300  Proxy A reloads new certificate
10:00:02.200  Proxy B has not reloaded
10:00:03.000  BGP route selected via backup region
10:00:03.100  First failing TLS handshake to proxy B
10:00:04.000  Some requests receive HTTP 503 from new Pods
10:00:07.000  Route stabilizes but mixed cert/Pod states remain
```

Tại đây **có thể tồn tại hai lỗi độc lập**: cert stale ở proxy B và backend 503 ở new Pods. Route change có thể chỉ thay tỷ lệ traffic tới B, làm biểu hiện rõ hơn; hoặc route là nguyên nhân khiến B được chọn. Không kết luận “chỉ một root cause” nếu dữ liệu cho thấy đa cơ chế.

### 5.1. Bốn mốc nên ghi cho mỗi change

1. Người/hệ thống nào tạo thay đổi, change ID và phạm vi.
2. Desired-state update được chấp nhận lúc nào (control plane).
3. Khi nào **instance cụ thể** áp dụng effective state.
4. Khi nào observed traffic/cohort bắt đầu thay đổi, và lúc nào rollback/complete thực sự có hiệu lực.

Thêm startup/drain/reload delay, DNS TTL, routing convergence và LB health intervals. Không đồng nhất `updated_at` của API với thời điểm packet đi qua đường mới.

## 6. Bảng bằng chứng chuẩn và mốc đồng hồ

Dựng bảng:

| UTC event time | Nguồn đồng hồ | Thành phần | ID / phiên bản | Sự kiện | Độ chắc chắn |
|---|---|---|---|---|---|
| 03:00:00.000 | API audit | Secret TLS | secret generation 8 | Updated | API accepted |
| 03:00:01.200 | Proxy A | certificate fingerprint F2 | proxy-a | Reloaded | Instance observed |
| 03:00:02.000 | Proxy B | certificate fingerprint F1 | proxy-b | Still old | Instance observed |
| 03:00:03.100 | Client A | trace req-17 | edge B | TLS alert | Request observed |
| 03:00:04.000 | Kubernetes | Pod new-7 | revision 12 | Ready | Readiness flag |
| 03:00:04.120 | Backend log | req-18 | Pod new-7 | HTTP 503 | Request observed |
| 03:00:05.000 | Network | route X | nexthop changed | Route selected | Plane evidence |

**Múi giờ:** nếu client log `10:00:03+07:00` tương đương `03:00:03Z`; dùng UTC thống nhất. **Log ingestion:** timestamp collector nhìn thấy sau 20 giây không phải thời điểm sự kiện. **NTP/PTP offset:** ghi đồng hồ nguồn, độ chính xác, offset và drift; chênh 2 ms giữa hai host không đủ khẳng định thứ tự nếu uncertainty ±10 ms.

### 6.1. Dấu thời gian đúng nhưng độ phân giải thấp

Một Cloud Audit log chỉ ghi phút 10:00 và application error lúc 10:00:07 không đủ xác định change xảy ra trước error. Một proxy ghi giây nhưng client timestamp millisecond có thể làm order giả. Khi thiếu thời gian chính xác, hãy viết **“cùng khoảng quan sát”**, không viết “change xảy ra 7 ms trước lỗi”.

## 7. Luân chuyển chứng thư gồm những gì?

Luân chuyển chứng thư không chỉ thay một PEM file. Các hoạt động thường liên quan:

| Thành phần | Trạng thái trước/sau | Điều cần kiểm tra |
|---|---|---|
| **Leaf certificate** | Serial/fingerprint, validity, SAN, issuer | Hostname chính xác và thời gian hiệu lực |
| **Intermediate CA** | Issuer chain, AIA, bundle | Server có gửi đầy đủ intermediates theo thiết kế? |
| **Root CA/trust anchor** | Client truststore version | Client có tin CA mới đúng chính sách? |
| **Private key** | Tương ứng public key leaf | Listener load được key? Không xuất/lưu key |
| **SNI mapping** | Hostname→certificate | Edge/revision nào trình chứng thư nào? |
| **TLS terminator** | LB/Ingress/Envoy/Apache/etc. | Reload successful ở **từng instance**? |
| **mTLS client cert** | Client identity/trust chain | Server verify client cert/extended usage/CA? |
| **Revocation/OCSP** | Status, stapling, client validation behavior | Có lỗi phụ thuộc client/network/time? |
| **Session tickets/cache** | TLS resumption state | Conn mới khác conn cũ thế nào? |
| **Certificates at multiple hops** | External LB, mesh upstream, backend | Đúng hop nào thực sự đổi cert? |

Không suy “certificate rotated successfully” từ việc Secret object có dữ liệu mới. Reload/apply vào listener, truststore và sự tương thích của **cặp client/server** phải được xác minh tại ranh giới TLS.

## 8. Leaf, SAN, issuer, chain, validity và key usage

Các lỗi điển hình:

- **Hostname/SAN mismatch:** client gọi `api.shop.example` nhưng cert chỉ có `api-alt.shop.example`. Common Name không được xem là thay thế SAN ở các client hiện đại; dùng hostname verification theo thư viện.
- **NotBefore/NotAfter:** chứng thư vừa phát hành chưa có hiệu lực theo clock của client, hoặc chứng thư cũ đã hết hạn.
- **Intermediate missing/wrong:** server gửi leaf mà không cung cấp chain cần thiết; một số client có cached intermediate nên PASS, client khác FAIL.
- **Truststore stale:** CA chain mới chưa được client trust; Java truststore riêng có thể khác OS CA mà curl sử dụng.
- **EKU/KeyUsage:** certificate không phù hợp mục đích server authentication hoặc client authentication trong mTLS.
- **Key–cert mismatch:** proxy không tải được key/cert pair, có thể giữ listener cũ hoặc không start theo implementation.
- **Issuer/cross-sign differences:** clients cũ và mới xây đường tin cậy khác nhau, đặc biệt khi CA rotate.
- **Revocation/OCSP stapling:** policy có thể yêu cầu/kiểm tra thông tin revocation; tác động thay đổi theo client và tuyến đi tới responder, không suy chung từ một lỗi TLS.

**Không dùng `--insecure`/`-k` hay trust-all SSLContext như “đã chữa xong TLS”**. Bỏ xác thực che đúng triệu chứng cần điều tra, đồng thời làm yếu security.

### 8.1. Fingerprint là định danh công khai, không phải private key

Dùng SHA-256 fingerprint của **leaf public certificate** để phân biệt phiên bản được trình bày. Không sử dụng fingerprint MD5/SHA-1 làm cơ sở xác thực an toàn. Fingerprint SHA-256 giúp **so instance**, chưa thay thế kiểm tra SAN, validity, trust chain hoặc revocation theo policy.

## 9. Mô hình hot reload và tác động của connection reuse

Một số Ingress/LB/proxy hot-reload certificate mà không đóng mọi TCP connections; một số thay listener hoặc process. Các kết quả cần phân biệt:

```text
10:00:00  proxy-a presents leaf fingerprint OLD
10:00:01  Secret updated to NEW
10:00:02  proxy-a hot-reloads NEW successfully
10:00:03  Existing TLS connection established at 09:59 continues
10:00:03  New TCP+TLS handshake to proxy-a presents NEW
10:00:04  proxy-b still presents OLD due to failed/stale reload
```

**Existing TLS connection** thường không thực hiện lại full server certificate validation cho mỗi HTTP request, đặc biệt HTTP/2 multiplexing. Session resumption có thể giảm/không gửi cùng handshake certificate material tùy TLS/version/mode. Vì thế test certificate cần **full handshake mới khi có thể, đúng SNI và endpoint**, không suy từ một request trên pooled connection.

### 9.1. Rotation hoàn tất không chứng minh từng instance đồng bộ

Một Kubernetes Secret được cập nhật có thể được volume-projected theo cơ chế eventual propagation, còn file trong container có thể chưa được ứng dụng reload. Với Secret dùng env var, giá trị env của process đang chạy thường **không tự thay** khi Secret cập nhật. TLS terminator khác nhau có cơ chế reload khác; cần đọc runtime/config và instance logs, không sửa ứng dụng theo phỏng đoán.

## 10. Certificate fingerprint tại đúng TLS endpoint

Một lệnh kiểm tra đã được cấp quyền, đặt SNI và xác minh tên:

```bash
# Mở một TCP/TLS handshake mới với đúng hostname.
# IP 192.0.2.20 là ví dụ endpoint; không dùng để scan tùy ý.
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername api.shop.example \
  -verify_hostname api.shop.example \
  -verify_return_error \
  -showcerts </dev/null
```

**Cách đọc:**

1. `-connect` chọn **remote socket address**; nếu dùng tên thì DNS/route có thể chọn IP khác.
2. `-servername` gửi **SNI**, giúp LB chọn certificate/vhost đúng.
3. `-verify_hostname` yêu cầu kiểm tra hostname (trên phiên bản OpenSSL hỗ trợ).
4. `-verify_return_error` làm dừng khi gặp verification error theo trust configuration của tool.
5. `-showcerts` hiển thị certificates peer gửi; không chứng minh chain/trust đúng chỉ vì có nhiều PEM blocks.
6. `Verify return code: 0` chỉ phản ánh verification theo **trust store và options của OpenSSL trên máy test**, không khẳng định Java/JVM/client khác sẽ tin.
7. Output có thể chứa hostname/chain nội bộ; thu fields đã lọc và hạn chế chia sẻ.
8. Một full handshake mới không kiểm tra mọi VIP/edge/Pod nếu LB còn nhiều destination IP/instances; phải lập ma trận probes.

**Không** cho rằng một successful handshake đồng nghĩa HTTP backend khỏe. TLS kết thúc ở LB vẫn có thể trả `502/503` do upstream deployment.

### 10.1. Đọc public certificate cục bộ

Nếu có file *public certificate* được phép xem, không phải private key:

```bash
openssl x509 -in server-public-cert.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

# SAN extension (cú pháp OpenSSL hiện đại)
openssl x509 -in server-public-cert.pem -noout -ext subjectAltName
```

Đọc `notBefore`, `notAfter` cùng timezone và client clock; dùng SAN thay vì chỉ CN. Nếu certificate chain được lấy từ server, phân biệt leaf với intermediate, không so fingerprint của CA và leaf như thể cùng certificate.

## 11. Giữ SNI/Host khi ép kết nối tới một IP cụ thể

Cần đối chứng edge A/B **mà vẫn dùng cùng hostname và TLS trust policy**. Với curl:

```bash
# Dùng endpoint được phép; chỉ định IP nhưng giữ URL hostname:
curl --resolve 'api.shop.example:443:192.0.2.20' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.shop.example/health'

curl --resolve 'api.shop.example:443:192.0.2.21' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.shop.example/health'
```

Trong điều kiện kết nối trực tiếp, `--resolve` đưa mapping host:port→IP cho curl, còn URL hostname giữ Host/SNI để kiểm chứng đúng cert. **Nếu curl dùng HTTP forward proxy**, resolver/CONNECT leg có thể do proxy quyết định; cần biết proxy path và actual remote socket, không mặc nhiên `--resolve` ép origin IP đằng sau proxy. Không tự bỏ proxy bắt buộc để ép direct test, và không dùng `curl -k` tạo PASS giả.

### 11.1. So sánh kết quả hợp lệ

| Probe | Kết quả | Suy luận tối đa |
|---|---|---|
| Edge A new TLS connection, cert fingerprint NEW, HTTPS 200 | TLS+HTTP tới A hoạt động cho test client |
| Edge B new TLS connection, cert fingerprint OLD, TLS hostname fail | B đang trình cert khác; cần xem SAN/validity/trust |
| Existing HTTP/2 connection A tiếp tục HTTP 200 | Không chứng minh new TLS handshake của A |
| Curl qua proxy CONNECT 200 | Proxy đồng ý tunnel; origin TLS/HTTP còn cần xác minh |
| Edge B TCP timeout | Chưa tới bước certificate check; ưu tiên route/firewall/listener |
| Edge B TLS verified, HTTP 503 | TLS khỏe; nghi upstream readiness/routing/app |

Một server có thể có cert wildcard khớp nhiều hostname; fingerprint khác nhau **không tự là lỗi** nếu cả hai valid/approved cho FQDN và trust. Ngược lại, cùng fingerprint không chứng minh mọi proxy config/version bằng nhau.

## 12. mTLS rotation: lỗi có thể nằm ở chứng thư client

Với mutual TLS, gateway/server xác minh chứng thư **client**, ngoài việc client xác minh chứng thư **server**. Khi client certificates được rotate:

- Một nhóm Pod/VM tiếp tục gửi client cert cũ đã expired.
- Server trust bundle vừa thay CA, không chứa CA cũ trong giai đoạn giao thời.
- SAN/subject identity hoặc SPIFFE ID không đúng authorization policy.
- EKU thiếu clientAuth hoặc certificate không phù hợp.
- Một sidecar đã reload cert mới, sidecar khác chưa reload.
- Session reuse che lỗi mTLS cho đến khi tạo connection mới.
- Proxy terminates TLS/mTLS, backend chỉ nhìn identity do proxy chuyển tiếp; failure thuộc proxy trust, không phải TCP backend.

### 12.1. Đừng nhầm HTTP 401/403 với mTLS handshake failure

mTLS handshake fail thường xảy ra **trước HTTP request** tới application handler; access log backend có thể không có request. HTTP `401/403` sau TLS handshake có thể do app authorization/policy dù mTLS thành công. Proxy có thể chuyển lỗi client cert thành một HTTP error page, nên cần xem **ai tạo response** và TLS event logs.

**Không xuất client private key để kiểm thử thủ công.** Chỉ sử dụng máy/agent được chủ PKI cấp quyền, công cụ test được duyệt và bảo vệ secret. Trong tài liệu không có lệnh gửi private key hoặc chuyển nó qua terminal/ticket.

## 13. Các TLS lỗi xuất hiện theo thời gian

| Triệu chứng/Log | Tầng/điểm ưu tiên | Phép phản chứng |
|---|---|---|
| `certificate has expired` | NotAfter và client clock | Certificate peer thực còn hạn, clock chuẩn |
| `certificate is not yet valid` | NotBefore, clock skew | Peer cert valid và client clock đúng |
| Hostname mismatch | SAN/SNI/vhost selection | New handshake đúng SNI có cert khớp |
| `unable to get local issuer certificate` | Intermediate/truststore | Chain/trust được client thật verify |
| `unknown_ca` / `certificate_unknown` alert | Trust/mTLS/cert config | Peer cert và trust config hợp lệ theo log |
| `bad_certificate` | mTLS client cert/validation | Client identity và CA chain đúng |
| `handshake_failure` | Nhiều nguyên nhân: protocol/cipher/SNI/clientAuth | Không kết luận riêng rotation nếu thiếu details |
| TCP reset trong handshake | Proxy reload, firewall, listener, peer issue | Capture cho thấy peer xác nhận cert alert |
| TLS verified, HTTP 502/503 | Upstream/service health | App/backend success/path data |
| Chỉ new connections fail | Rotation/trust/load selection | New handshakes tới mọi replicas đều PASS |

Alert text và exception mapping phụ thuộc TLS version/library; một `SSLHandshakeException` có thể bọc timeout hoặc refusal ở tầng khác. Phải đọc nested causes, peer identity, actual remote IP và packet/TLS logs cùng window.

## 14. Rolling deployment có những trạng thái khác nhau

Trong Kubernetes, Deployment mô tả desired replica count, template/image/config; ReplicaSet/Pods thể hiện thực tế. Rolling update có thể tạo new Pods từng phần, để old và new đồng thời phục vụ trong lúc rollout.

```text
Desired revision R12 accepted
    |
    +--> new Pod n1 created -> started -> readiness false -> true
    +--> new Pod n2 created -> startup error, readiness false
    +--> old Pod o1 still serving, keepalive connections exist
    +--> old Pod o2 terminating, drain timeout varies
    |
    +--> EndpointSlice/Service endpoint pool updates asynchronously
    +--> LB/Ingress routes new requests to eligible targets
```

Không gọi `Deployment Progressing=True` hay `kubectl apply succeeded` là “100% requests đã chuyển sang revision mới”. Khác biệt replica count, readiness, termination và connection routing có thể tạo lỗi theo tỷ lệ hoặc theo thời điểm.

### 14.1. Mốc rollout cần thu

- Deployment change ID, commit/image digest, manifest/revision.
- Metadata.generation và status.observedGeneration, updated/ready/available replicas.
- Pod UID, image ID, node/AZ, creation/start time, readiness transition.
- EndpointSlice ready/serving/terminating condition theo Kubernetes version.
- LB target register/deregister, health-check và lúc ngừng nhận **new requests**.
- App startup, listener, TLS/mTLS cert reload và upstream dependency logs.
- Connection draining, HTTP/2/gRPC streams và retry behavior.
- 5xx/timeout/tls failure gắn request ID/Pod/edge.

Một Pod Ready không bảo đảm business path như `POST /checkout` thành công; probe có thể chỉ hỏi `/health` hoặc management port.

## 15. Kubernetes read-only: revision và endpoint pool

Dùng trên cluster/namespace được cấp quyền:

```bash
kubectl config current-context
kubectl get deployment checkout -n shop -o wide
kubectl rollout history deployment/checkout -n shop
kubectl rollout status deployment/checkout -n shop --timeout=5s

kubectl get pods -n shop -o wide --show-labels
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl get service checkout -n shop -o yaml
kubectl get ingress -n shop
```

Các lệnh chỉ đọc có thể hiện nội bộ IP/labels/annotations; chỉ trích xuất fields cần thiết. `rollout status` có thể chờ tối đa timeout, không tái dựng mọi traffic request trước đó. Events có retention ngắn; không có event không chứng minh Pod chưa từng fail. Trong multi-cluster, bắt buộc xác định context đúng.

### 15.1. Revision nào đã phục vụ request?

Bằng chứng mạnh là app log request ID kèm Pod UID/revision/image build ID, hoặc LB log upstream IP:port/target ID và timestamp. Nếu chưa có, so proxy target, EndpointSlice theo lịch sử và Pod UID/audit; không suy từ tên Pod được tái tạo. Không dán Secret hay Pod manifest có credentials vào báo cáo.

## 16. Readiness, liveness, startup và LB health khác nhau

| Probe/state | Chức năng | Ngộ nhận |
|---|---|---|
| Startup | Chờ ứng dụng khởi động theo thiết kế | PASS nghĩa mọi downstream API đều khỏe |
| Readiness | Có thể đưa Pod vào service endpoint pool | Một đường health đại diện toàn bộ handlers |
| Liveness | Xác định nên restart container | Fail chỉ là mạng, không liên quan app |
| LB target health | Chọn upstream targets | Health path/port luôn trùng request thực |
| Pod Ready | Trạng thái Pod theo Kubernetes | Tự đảm bảo TLS/DB/HTTP business path |
| SLO/error rate | Kết quả của traffic thật | Một metric không có sampling/retry |

Pod Ready lúc 10:00:10 nhưng LB chỉ gửi traffic tới nó từ 10:00:12 là hai mốc khác nhau. Sidecar readiness và app readiness có thể lệch; health check từ localhost có thể PASS khi external Service path fail.

### 16.1. Drain/termination tạo lỗi ngắt quãng

Khi Pod cũ nhận deletion timestamp, controller cập nhật endpoint/target pools, app chạy preStop/graceful shutdown và proxy xử lý connections còn mở. Thứ tự/cadence phụ thuộc CNI, controller, Ingress, service mesh và app. Stale upstream keepalive có thể gây `502 upstream reset`; HTTP/2/gRPC long-lived streams có thể có GOAWAY/RST. Không khẳng định mọi TCP bị cắt đúng thời điểm Pod được đánh dấu terminating.

Phép thử: matched request ID, target Pod UID, endpoint terminating timestamps, TCP FIN/RST, proxy retries/drain logs; không `kubectl delete pod` để tái hiện trong production.

## 17. Ingress rollout vừa thay cert vừa thay backend

Một Ingress có **downstream TLS** (client→proxy) và **upstream connection** (proxy→backend) riêng. Khi thay version, một replica có thể chưa load leaf cert mới, cấu hình route sai Service, không update trusted CA tới upstream mTLS hoặc giữ stale pooled backend connection.

- Client handshake fail **trước HTTP**: xem downstream SNI/cert/CA/handshake.
- Client TLS verified, proxy báo `upstream reset before response`: xem upstream Pod/drain/network/mTLS.
- Proxy trả HTTP `503 no healthy upstream`: xem EndpointSlice/readiness/LB health.
- Backend app log có HTTP `503`: xem application/dependency.
- Client TCP SYN timeout: chưa tới TLS verification, xem routing/listener/firewall.

Một 502 có thể do reverse proxy sinh ra, không phải backend. Ghi proxy instance ID, config version, request ID và upstream target.

## 18. Canary/weighted routing và lỗi theo tỷ lệ

Giả sử rollout R12 chiếm 10%, R11 chiếm 90%, sau deploy ~10% logical requests fail. Tỷ lệ chỉ **gợi ý**. Sticky sessions, consistent hash, retry sang R11, HTTP/2 connection reuse hoặc zone affinity có thể làm error rate khác. Cần xác định xác suất có điều kiện `P(error | revision=R12)` và `P(error | revision=R11)` trong cùng cohort source/path/cert, không dùng tỷ lệ gần bằng traffic weight làm bằng chứng một mình.

**Phản chứng:** R12 requests cùng path/cert đều PASS, trong khi tất cả FAIL chỉ tới edge B với certificate cũ, dù edge B cũng phục vụ R11. Khi đó release regression là giả thuyết yếu hơn. Nếu mọi R12 nằm zone west và mọi R11 zone east thì revision và route đang **confounded**, cần nhóm đối chứng khác.

## 19. DNS change không đồng nhất route change

| Sự kiện | Cơ chế | Cần quan sát |
|---|---|---|
| DNS A/AAAA đổi | Hostname đưa tới VIP/IP khác | Per-client resolver, TTL/cache, actual socket IP |
| DNS weighted answers | Một số clients nhận A, số khác B | DNS view/geo/resolver differences |
| Connection reuse | Vẫn dùng socket tới IP cũ sau DNS đổi | Pool lifetime, remote IP |
| BGP route update | Cùng VIP nhưng different nexthop/edge | FIB/route selection, transit logs |
| Policy routing/VRF | Source/netns dùng table khác | IP rules, source-bound route lookup |
| NAT/egress failover | Source outer IP/port đổi | NAT maps và stateful firewall |
| LB backend update | VIP giữ nguyên, upstream Pod đổi | Proxy target logs, EndpointSlice |

DNS TTL không bắt mọi HTTP clients mở socket mới đúng giây TTL hết; pooled connection có thể dùng IP cũ. Ngược lại, cùng IP anycast có thể chọn edge khác do BGP mà DNS hoàn toàn không đổi. **Ghi actual remote IP và selected path**, không suy từ một DNS answer hiện tại.

## 20. Forward và return path của một request

```text
Client 10.10.4.20:51872 ------> 203.0.113.25:443
        forward route: subnet -> gateway -> VPN/ISP -> LB
        return route:  LB -> NAT/firewall -> ISP/VPN -> client
```

Một route change có thể làm forward sang VPN-B, return vẫn qua firewall-A khiến stateful session drop. Những câu hỏi: đúng source IP/namespace/VRF nào, remote IP v4/v6 nào, longest-prefix/policy rule nào, FIB đã chọn next hop mới chưa, BGP withdrawal/convergence có trùng packet loss, NAT mapping có đổi, return SYN-ACK có tới client không?

Route control-plane updated chưa bảo đảm traffic được forwarding ngay. Cần effective route/route lookup cho flow và packet/flow logs tại các hop; route update còn có thể chỉ chuyển đến một edge **có cert lỗi**, tạo liên hệ gián tiếp.

## 21. Linux read-only: route, socket, DNS, interface

```bash
# Local interfaces, rules and routes.
ip -br addr
ip -4 rule show
ip -4 route show
ip -6 route show

# Route lookup cho destination, cùng source nếu source thuộc host này.
ip -4 route get 203.0.113.25 from 10.10.4.20
ip -6 route get 2001:db8:abcd::25

# Live TCP sockets/listeners; có thể cần quyền để hiển thị process.
ss -tnpi
ss -ltnp

# Shell DNS; không thay được cache/resolver của ứng dụng.
dig +short A api.shop.example
dig +short AAAA api.shop.example

# NIC counters; lấy delta hai snapshot, không đổi config.
ip -s link show
```

Nếu source IP không thuộc namespace đang đo, `ip route get ... from ...` có thể lỗi hoặc cho kết quả không liên quan ứng dụng; chọn đúng Pod/netns/source. `ss` snapshot có thể bỏ lỡ short-lived connections; dùng request-correlated logs/telemetry và capture giới hạn khi cần. Nếu không có `dig` trong image, không tự cài package bằng quyền production khi chưa được phép.

### 21.1. Traceroute chỉ là phép đo hỗ trợ

`traceroute`/`tracepath`/`mtr` tạo packets kiểu ICMP/UDP/TCP, có thể đi ECMP path khác HTTPS, router có thể rate-limit ICMP TTL exceeded, và VPN/cloud có thể ẩn hops. Chỉ dùng trên endpoint được phép; dấu `* * *` không tự chứng minh router làm rơi traffic thực. Một traceroute sau incident cũng không tái dựng được route lịch sử.

## 22. BGP, VPN và route convergence

Trong hybrid/cloud, thay đổi BGP peer state, advertised/accepted prefixes, route preference hoặc VPN tunnel health có thể làm một flow sang nexthop khác.

```text
10:00:00  Operator commits desired route policy
10:00:01  BGP update sent to peer
10:00:03  Peer selects best path B
10:00:04  FIB forwarding actually uses B (observed)
10:00:04  Existing connections may be disrupted by stateful path switch
10:00:06  TCP retransmits stop; HTTPS resumes
```

Các mốc minh họa, **không phải cam kết convergence**. BGP neighbor `Established` chưa bảo đảm service prefix được nhận/chọn; static route với prefix cụ thể hơn có thể thắng, và return path có thể khác.

Từ chủ network cần thu peer/tunnel IDs, prefix/old-new next hop, route-map/policy, accepted/selected route, FIB state, interface counters, NAT/stateful firewall logs, packet evidence trước/sau. Không force BGP reset hay VPN failover chỉ để làm lại tình huống đang ảnh hưởng production.

### 22.1. Đường mới có thể dẫn tới certificate khác

```text
VIP api.shop.example = 203.0.113.25 (DNS unchanged)

Before route change:   region east, edge A, cert fingerprint F2 valid
After BGP selection:   region west, edge B, cert fingerprint F1 expired
New TCP+TLS to same VIP after failover: TLS cert validation fails
```

Kết luận đúng gồm hai mắt xích: **route change kích hoạt việc chọn edge B**, và **edge B có certificate/trust state sai**. Sự cố không thể sửa chắc chắn chỉ bằng đổi DNS hoặc chỉ bằng rollback app.

## 23. ECMP, anycast, CDN và affinity

Thay đổi tuyến có thể chỉ ảnh hưởng một ISP/ASN, source subnet, AZ, IPv6 path, anycast PoP hoặc một ECMP member. CDN/Ingress edge có thể có cert revision và backend target khác, còn LB session affinity giữ client ở target cũ. Vì vậy một global check `curl api.shop.example` PASS không đủ.

Ghi **actual remote IP, source IP, selected edge/PoP nếu có telemetry, TLS leaf fingerprint, request ID, source zone, protocol và connection creation time**. Tên vùng do một header không được xác minh cung cấp chỉ là gợi ý; cần log controller/edge có quyền hoặc packet evidence.

### 23.1. Cùng IP chưa bảo đảm cùng máy

Anycast đưa cùng VIP tới edges khác dựa trên path, vì thế khi forced IP test vẫn phải ghi route/ISP/region context. Nếu muốn so edge thật, cần provider-supported diagnostic endpoint/headers/logs và quyền; đừng tự đổi BGP hoặc ghi đè route production để ép traffic sang edge.

## 24. IPv4/IPv6 và proxy làm thay đổi nhóm lỗi

Hostname có A+AAAA; một Java client ưu tiên IPv6 nhưng network edge v6 chưa cập nhật cert, trong khi `curl -4` qua IPv4 PASS. Hoặc client dùng forward proxy v4 và proxy gọi origin v6: `curl -4` chỉ chứng minh client→proxy IPv4.

Các phép đối chứng:
- Xác định actual destination socket và IP family cho **chính process**.
- So A/AAAA từ cùng resolver, TTL/cache, client fallback/Happy Eyeballs.
- Xem route/ACL/NetworkPolicy v4/v6 riêng.
- So SNI/cert/vhost và HTTP outcome tại từng endpoint.
- Nếu proxy, chia client→proxy và proxy→origin thành hai legs với logs riêng.

Không tắt IPv6 cho cả fleet hoặc xóa AAAA chỉ vì một lần thử trong CLI fail.

## 25. Retry, pooled TLS và stale routes

```text
09:59   Client pool established TLS conn to edge A (cert OLD valid)
10:00   Cert NEW hot-loaded on A, B still OLD/expired
10:01   Existing HTTP/2 stream on A -> HTTP 200, no new TLS handshake
10:01   Fresh TCP+TLS to edge B -> certificate error
10:02   SDK retry to edge A -> HTTP 200; logical request appears successful
10:03   Backend deployment adds independent 503 cohort on new Pods
```

Một logical HTTP request có nhiều **attempts**; retry có thể đổi DNS address/connection/backend. Nếu chỉ đo final status, lỗi thật bị che. Một TLS session resumption có thể không kiểm tra toàn bộ chain giống fresh handshake; khi đối chiếu certificate, cần biết handshake mode và connection age.

Log một cách an toàn: logical request ID, attempt ID, connection ID, remote IP, TLS version/session resumed flag (nếu library hỗ trợ), fingerprint public leaf, backend target và outcome. **Không** ghi session tickets, key logs, private keys hoặc raw Authorization.

## 26. Cấu hình chứng thư có thể cập nhật không đồng đều

Nguyên nhân thường gặp:

- Certificate Secret được cập nhật, nhưng ingress-controller worker B chưa reload.
- Volume-mounted Secret cập nhật với độ trễ; app chỉ đọc PEM một lần khi startup.
- TLS cert được inject qua environment variable, process cũ không tự nhận env mới.
- Certificate ở external LB mới nhưng mTLS trust bundle trong sidecar cũ.
- Region thứ hai dùng certificate object riêng chưa được rotate.
- Intermediate bundle khác nhau giữa two proxy instances.
- Một ingress rule SNI trỏ default certificate vì route/host mapping thiếu.
- mTLS client certificate refresh chỉ hoạt động trong một nhóm Pods.

**Không xóa/recreate Secret hoặc restart all controllers trong lúc thu evidence**. Đọc metadata resourceVersion/observed config, proxy reload messages và certificate **thật sự được trình bày** qua từng endpoint. Nếu cert mới và cũ đều valid cho cùng hostname, trạng thái khác fingerprint không tự gây lỗi; phải chứng minh incompatibility.

## 27. Ma trận đối chứng

| Biến cần tách | Nhóm PASS | Nhóm FAIL | Phép thử bác bỏ |
|---|---|---|---|
| Cert endpoint | Edge A/F2 | Edge B/F1 | Cả hai chain đều valid hay F1 sai? |
| TLS connection | Reused old | Fresh handshake | Lỗi chỉ khi handshake mới? |
| Deploy revision | Pod R11 | Pod R12 | Cùng cert/route, R12 còn fail? |
| Route | Primary tunnel | Backup tunnel | SYN/return loss hay TLS edge khác? |
| DNS | VIP A | VIP B | Client request thực dùng IP nào? |
| IPv4/IPv6 | IPv4 edge | IPv6 edge | Client có qua proxy không? |
| mTLS client identity | Client cert old CA | Client cert new CA | Server CA bundle/peer policy nào active? |
| Proxy | Ingress A | Ingress B | HTTP 502 do upstream hay client TLS? |
| Request attempt | Attempt 1 fail | Retry 2 PASS | Retry có đổi connection/target? |
| AZ/node | Zone east | Zone west | CNI/SG/route hay revision placement? |

Giữ các biến khác giống nhau nếu có thể. Nếu toàn bộ R12 ở west còn R11 ở east, không được coi mọi fail ở R12 là bug code: **deployment và route/AZ đang confounded**.

## 28. Phân loại lỗi theo lớp bằng exception và packet

| Quan sát | Ranh giới ưu tiên | Không được kết luận ngay |
|---|---|---|
| `UnknownHostException`/NXDOMAIN | DNS view/resolver/cache | Certificate đã hết hạn |
| TCP SYN retries, no SYN-ACK | Route/firewall/VPN/LB listener | TLS validation sai |
| TCP RST before ClientHello | Listener/reload/firewall/proxy | Chắc là cert SAN mismatch |
| TLS alert/mTLS failure | Peer cert/SNI/chain/clientAuth | Ứng dụng đã xử lý request |
| TLS verified + HTTP 401/403 | App/authorization/WAF/proxy | Nên tắt certificate check |
| TLS verified + HTTP 502 | Reverse proxy/upstream connection | Origin nhất định trả 502 |
| TLS verified + HTTP 503 | Unhealthy targets/app overload | BGP chắc bị mất |
| TCP connect OK, large body stall | MTU/MSS/proxy buffering/flow control | Chỉ rekey certificate lỗi |
| Existing conn PASS, new conn FAIL | TLS rotation/edge selection/listener | Mọi old requests chắc an toàn |
| Fail only on revision R12 | Release/config/placement | Cert/route không liên quan |

Lệnh hoặc framework có thể bọc exception, ví dụ Java `SSLHandshakeException` có nested causes; xác nhận TLS handshake đã đến bước nào trước khi gắn nhãn.

## 29. Các công cụ không tương đương dù cùng URL

```text
A. curl URL via HTTPS_PROXY       -> TCP to corporate proxy
B. Java HTTP client DIRECT       -> TCP to origin
C. curl --resolve specific IP     -> direct endpoint if no forward proxy
D. openssl s_client -connect IP   -> one new TLS connection, no HTTP
E. curl -4/-6                     -> family of curl socket (may be proxy)
F. existing HTTP/2 pool request  -> no new TLS handshake
G. Kubernetes readiness probe    -> may use different path/port
H. traceroute or ICMP ping       -> not necessarily HTTPS path
```

Khi dựng ma trận, ghi tool, runtime, namespace, proxy decision, DNS, remote socket, certificate truststore, TCP/TLS/HTTP result. Nếu khác một trong các yếu tố này, phép thử A PASS không bác bỏ B FAIL.

## 30. Flow logs và packet capture chỉ cung cấp lát cắt

Cloud flow logs thường aggregate theo time window và ghi verdict ở một hook; `ACCEPT` không chứng minh handler nhận đúng request. Captures trên host khác có clock offset/offload và có thể không cùng packet occurrence. Với L7 proxy, TCP connection bị terminate và request được tạo lại nên seq numbers trên hai legs khác.

Để ghép:
1. Request/trace ID và app attempt timestamp.
2. Source actual 5-tuple và route/selected target.
3. NAT mapping, proxy downstream/upstream connection IDs.
4. TCP SYN/SYN-ACK/RST/FIN/retransmits ở từng leg.
5. TLS peer fingerprint/SNI trên đúng handshake.
6. HTTP request ID/status/source proxy hoặc backend Pod/revision.
7. Clock event time/ingest time, capture drops và sampling.

Không khẳng định “firewall đã cho request 503 đi qua” chỉ từ một flow record `ACCEPT` tổng hợp 60 giây.

## 31. Safe packet capture: phân biệt TCP lỗi với TLS lỗi

Trong namespace/host được cho phép:

```bash
# Ví dụ capture TCP 443 cho một public test IP (giới hạn 100 packets).
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 203.0.113.25 and tcp port 443'

# IPv6 path nếu đích IPv6 thực:
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'ip6 and host 2001:db8:abcd::25 and tcp port 443'
```

BPF filter phải theo **đúng remote IP thực** hoặc peer after NAT/proxy, không dựa riêng DNS answer. `-c` giới hạn packet count nhưng có thể chờ nếu không có traffic; có thể dùng timeout ngoài theo runbook. `-s 128` vẫn có thể thu metadata nhạy cảm, phải tuân privacy/RBAC/retention. Đừng cố thu/decrypt TLS plaintext hoặc private keys. Không thấy packet có thể do sai interface/netns, NAT, QUIC/UDP, IPv6, capture loss hoặc traffic đã đi trước window.

### 31.1. TCP handshake result có trước certificate

Nếu TCP SYN không nhận SYN-ACK, TLS chưa có phiên để trình chứng thư. Không dùng expired cert ở một instance khác làm lời giải duy nhất. Nếu TCP connected và TLS alert xuất hiện, ưu tiên kiểm tra certificate/auth theo SNI, ALPN, TLS version và peer endpoint.

## 32. Một timeline cho phép hai nguyên nhân song song

```text
UTC       Change/event                     Request effect
03:00:00  Secret NEW accepted              Not yet a peer handshake fact
03:00:01  R12 rollout starts               New pods joining
03:00:02  Route selected backup region     Some clients reach edge B
03:00:03  Edge B still has expired OLD cert New TLS handshake errors on edge B
03:00:04  R12 Ready and in endpoint pool   Backend HTTP 503 for R12 cohort
03:00:05  Existing HTTP/2 on edge A PASS   Reuse hides handshake problem
03:00:06  SDK retries R12->R11 PASS        Logical success masks attempt failure
```

Có thể phát biểu hai nguyên nhân có bằng chứng: **edge B cert state** giải thích TLS handshake failures; **R12 backend behavior** giải thích HTTP 503 sau TLS. Route change có thể là trigger phân phối traffic sang B. Không gom tất cả thành “DNS/cert/BGP lúc 03:00”.

## 33. Quy tắc phân biệt change–symptom theo nhân quả

Một giả thuyết chỉ mạnh khi có:

1. **Temporal precedence:** effective change có trước failure sau hiệu chỉnh clock skew.
2. **Mechanism:** change có thể tạo đúng kiểu packet/TLS/HTTP lỗi.
3. **Flow mapping:** request fail thật đã qua instance/route/revision thay đổi.
4. **Controls:** cohort không chịu change ít/không có lỗi; các yếu tố khác được so.
5. **Falsifier:** nêu kết quả nào sẽ khiến giả thuyết sai.
6. **Regression after approved fix:** trạng thái được điều chỉnh và chính cohort từng lỗi cải thiện, không mở security boundary.

Ví dụ “BGP change trước TLS error 2 giây” có thứ tự nhưng chưa có mechanism nếu BGP vẫn đưa tới cùng LB có cert valid. Cần actual edge selection/cert evidence.

## 34. Quy trình điều tra theo 18 bước

1. Chốt request ID, endpoint/hostname, time window, source Pod/IP, cohort và lỗi thực.
2. Quy đổi UTC, ghi NTP offset/log ingestion/resolution và sampling limitations.
3. Lập change inventory: certificate, application, route, DNS, proxy, firewall, feature flags.
4. Tách desired-state accepted time khỏi effective-on-instance time.
5. Xác nhận actual remote socket IP:port, IPv4/IPv6, proxy choice.
6. Nếu TCP fail, kiểm tra SYN/SYN-ACK/RST, route/return firewall trước TLS.
7. Nếu TLS fail, thu SNI, leaf fingerprint, SAN/validity/issuer, truststore và TLS alert.
8. Tách mTLS client CA/identity khỏi server cert validation.
9. Xem fresh handshake hay reused/resumed connection.
10. Đối chiếu từng edge/Ingress replica cert/config/reload state.
11. Xem Deployment revision, Pod UID, Ready/available replicas và EndpointSlice.
12. Ghép request/proxy upstream target với backend Pod version.
13. Kiểm tra LB backend drain/health, HTTP 502/503/504 và retries.
14. Đọc DNS A/AAAA TTL/cache, route selection/BGP/VPN/NAT/ECMP trước-sau.
15. Kiểm tra forward và return path, source after NAT và tunneling.
16. Dựng ma trận đối chứng (edge/revision/path/family/new vs pooled).
17. Viết quan sát, competing hypotheses, falsifiers và thiếu evidence.
18. Chủ hệ thống phê duyệt remediation/rollback; hậu kiểm đúng cohort, end-to-end TLS/HTTP và security controls.

Không bắt đầu bằng **rollback cả ba thay đổi cùng lúc**: điều đó có thể che root cause, gây outage rộng và làm mất cơ hội biết mắt xích nào thật sự lỗi.

## 35. Những chỉ số cần xem đúng denominator

```text
Total logical HTTPS requests:    10,000
Retries/attempts:                10,650
TLS handshake failure attempts:  120
HTTP 503 attempts:               310
Final logical request failures:  210
```

Không tính `120/10,000` là “TLS failure rate trên handshakes” nếu total handshakes không biết; cũng không cộng 120 + 310 rồi gọi total user failures vì retry/overlap. Phân tách **attempt error rate, unique logical request failure rate, handshake failure rate, backend revision-specific 5xx** và sampling/traffic mix. Bảng p95 latency từ nhiều clusters không giúp xác định certificate fingerprint cho một request.

### 35.1. Phân bố theo cohort

```text
                       Requests      Fails      Rate
Edge A, fresh TLS          1000          0      0.0%
Edge B, fresh TLS           200         50     25.0%
Edge B, reused TLS          400          0      0.0%
Revision R11, TLS OK       2000          4      0.2%
Revision R12, TLS OK        500         40      8.0%
```

Các hàng minh họa **có thể chồng lấn** (edge/revision cùng xuất hiện), không được cộng totals. Kết quả gợi ý **hai cơ chế khác nhau**: handshake mới tới B và HTTP backend R12. Để xác minh cần log request IDs/attempts, đủ số mẫu và kiểm soát confounders.

## 36. Quy tắc an toàn khi thay đổi sau điều tra

Những hành động thường được đề xuất nhưng **không** được làm bừa:

| Tình huống | Thao tác bị cấm khi chỉ quan sát | Điều kiện trước remediation |
|---|---|---|
| Cert hết hạn ở một edge | `curl -k`, trust-all, xóa CA validation | Chủ PKI kiểm chứng chain/SAN, phê duyệt rotation/reload |
| Trust bundle mTLS lệch | Chấp nhận mọi client certificate | Overlap CA/trust plan, identity policy, rollback |
| Rollout R12 503 | Xóa hàng loạt Pod hoặc rollback bất chấp rủi ro | Chủ deploy đánh giá cohort, data/schema compatibility |
| Route BGP có blackhole | Force withdrawal, reset BGP peer | Chủ network chứng minh prefix/nexthop/return path |
| Firewall chặn gói | Mở `0.0.0.0/0` hoặc tắt network policy | Matched drop rule, least-privilege change |
| TLS proxy báo upstream reset | Restart mọi Ingress replicas đồng thời | Prove failing target/drain/config, rolling plan |
| DNS vẫn trả IP cũ | Tắt cache hay flush resolver toàn fleet | Actual socket/caches/TTL evidence |
| Packet capture không thấy TLS | Bật TLS keylog/full payload capture | Security/privacy approval, bounded metadata alternatives |

Khi có nhiều thay đổi song song, phải có một **coordinator** ghi change windows, owners, rollback dependencies và success criteria. Rollback certificate có thể tái sử dụng cert đã hết hạn; rollback app có thể không tương thích DB schema; rollback route có thể chuyển traffic về firewall đã mất state. Không nói “chỉ cần revert” khi chưa kiểm chứng các phụ thuộc đó.

## 37. Phân tầng giả thuyết và dữ kiện phản chứng

| Giả thuyết | Dự đoán có thể kiểm chứng | Dữ kiện làm giả thuyết yếu |
|---|---|---|
| Cert sai trên edge B | New TLS handshake B fail, A PASS với same trust/SNI | Fresh handshake B với client thật PASS |
| Client truststore chưa rotate | Clients cũ fail chain mới, clients mới PASS | Cùng truststore/cert nhưng lỗi chỉ backend HTTP |
| mTLS client cert expired | TLS clientAuth failure trước HTTP | TLS verified, request tới handler và 503 |
| Rollout R12 regression | Fail theo Pod UID/revision trong cùng path/cert | R12 PASS ở mọi path, chỉ edge B fail TLS |
| Endpoint drain sai | Upstream resets trùng target terminating | Không có target terminating/retries trong window |
| Route switch mất TCP | SYN/reply drop theo path switch | TCP/TLS ở đúng path connected, only HTTP app 500 |
| Route switch dẫn tới cert cũ | Same VIP, selected edge đổi và leaf fingerprint khác | Edge unchanged, cert valid mọi nơi |
| DNS cache dẫn tới VIP cũ | Actual socket dùng old IP khi resolver có new A | Client socket đã dùng new IP |
| IPv6 path fail | Chỉ v6 connections fail, v4 stable | Family không khác và lỗi xuất hiện v4 |
| Proxy tạo 502 | Proxy upstream connection/log lỗi | Backend app thực tạo 502 với request ID |
| Change chỉ trùng thời điểm | Failure ngoài cohort ảnh hưởng/path | Causal packet/cert/version linkage xác nhận |

Lựa chọn một hypothesis không phải “đánh bại” đội khác. Một incident có thể có **nhiều causal mechanisms** được kích hoạt bởi cùng deploy/route change.

## 38. Mẫu ghi một request/attempt để ghép tất cả nguồn

```text
incident_id: INC-example
event_time_utc: 2026-12-08T03:00:03.120Z
request_id: req-001 (redacted)
attempt_id: req-001/a1
source:
  client_version=3.4, PodUID=pod-abc, zone=east
  inner_ip:port=10.10.4.20:51872
  protocol=HTTPS/TCP, IP family=IPv4
destination:
  FQDN=api.shop.example, DNS answer=203.0.113.25
  actual_remote_socket=203.0.113.25:443, via_proxy=no
  selected_edge=edge-B, selected_nexthop=VPN backup
tls:
  connection=fresh, resumed=no, SNI=api.shop.example
  peer_leaf_fingerprint_SHA256=F1 (example, not a real digest)
  validation_result=SAN mismatch
application:
  HTTP_response=not_received (handshake failed)
  backend_revision=not_applicable
change_context:
  cert Secret generation accepted at 03:00:00
  effective cert edge B still F1 at 03:00:03
  route selected backup at 03:00:02
evidence:
  client TLS error + edge-B certificate observation
  matching route/flow logs; known clock uncertainty
unverified:
  edge-B cert reload error root cause not yet observed
```

Báo cáo cần giữ rõ **HTTP không được thực hiện** khi TLS handshake fail: không gán một backend revision cho request chưa vượt qua Ingress TLS. Với HTTP 503 riêng, tạo record khác có proxy request ID và actual Pod UID. Dùng giá trị `unknown` khi thiếu evidence, không tự gán endpoint/revision do suy luận từ topology.

## 39. Ca thực hành A — Một Ingress replica vẫn trình chứng thư cũ

**Bối cảnh:** Ba Ingress replicas nằm sau cùng LB. Secret mới được áp lúc 03:00:00Z; client nhận TLS hostname mismatch khoảng 1/3 fresh connections.

**Bằng chứng:** Proxy A/C trình SHA-256 leaf fingerprint F2 (SAN đúng); proxy B vẫn trình F1 (SAN thiếu hostname). Proxy B reload log cho thấy lỗi đọc path chứng thư, trong khi request ID/TLS handshake failures khớp B.

**Giả thuyết:** Certificate propagation/reload chỉ lỗi trên B. **Phản chứng:** nếu fresh handshakes tới B theo đúng SNI và client trust đều PASS, cần xem nguồn khác. Không xóa Secret hoặc tắt TLS check; PKI/Ingress owner phải sửa reload, quan sát B trình F2 rồi hậu kiểm SNI/TLS và HTTP.

## 40. Ca thực hành B — Thiếu intermediate CA sau rotation

**Triệu chứng:** Browser có thể PASS nhờ cached intermediate; Java service dùng truststore riêng nhận `PKIX path building failed` ngay sau rotation.

**Dữ liệu:** Leaf có SAN/NotAfter hợp lệ, issuer mới; listener thiếu một intermediate cần thiết. `openssl s_client -showcerts` cho thấy peer-sent chain chưa đủ theo đường trust của test client.

**Phân tích:** Không gọi mọi lỗi PKIX là “root CA mới không đáng tin”: phải phân biệt peer chain thiếu với trust anchor ở client và certificate policy. Đối chứng bằng approved CA bundle/JVM truststore trong lab, không import CA ngẫu nhiên lên production hoặc bật trust-all.

## 41. Ca thực hành C — mTLS client cert cũ trên một nhóm Pods

**Bối cảnh:** Server sidecar rotate trusted client CA; 20% worker Pods tiếp tục dùng client cert cũ do credential reload lỗi. Các worker này báo TLS alert, không có request log tại backend.

**Bằng chứng:** Peer identity/serial public metadata cho client cert cũ, server reject tại handshake; cùng endpoint và route, Pods đã reload client cert mới PASS.

**Phép thử phản chứng:** Nếu TLS handshake với cert cũ vẫn verify thành công nhưng app trả 403, cần điều tra authorization thay vì CA rotation. Chủ PKI/mesh lên kế hoạch overlap trust phù hợp, không chấp nhận mọi client identities.

## 42. Ca thực hành D — Chứng thư mới chưa đến NotBefore theo client clock

**Bối cảnh:** Cert được cấp hiệu lực từ 03:10Z nhưng đưa vào use lúc 03:05Z; một số clients có clock khác nhau, lúc báo “not yet valid”, lúc PASS sau 03:10Z.

**Phân tích:** Đây là validity window và clock correctness; không nhất thiết lỗi routing. Thu leaf NotBefore/NotAfter, client/server UTC offset và TLS error tại từng request. Việc chỉ kéo đồng hồ hệ thống để PASS test là sai và gây rủi ro. PKI owner sửa thời điểm effective cert deployment và quy trình rotation.

## 43. Ca thực hành E — Connection reuse che lỗi certificate mới

**Bối cảnh:** HTTP/2 connections tạo lúc 09:59 vẫn HTTP 200 qua edge B. Fresh TLS handshakes sau 10:00 fail do B trình cert expired.

**Phân tích:** Existing TLS sessions không full-verify leaf mỗi request, nên hai cohort khác nhau. Không dùng một HTTP GET trên keepalive connection làm chứng nhận B có new cert. **Phép thử:** fresh handshake có SNI/certificate verification tới đúng endpoint, ghi connection age/resumption, so proxy log F1/F2 theo instance. Không close toàn bộ app pools production để “thử”.

## 44. Ca thực hành F — New Pod Ready trước khi business dependency khỏe

**Dữ liệu:** R12 Pods Ready lúc 03:00:04Z nhờ `/health`; request `POST /checkout` được route tới R12 từ 03:00:05Z và trả 503 vì DB pool initialization còn chạy. R11 vẫn xử lý bình thường.

**Giả thuyết:** Readiness thiếu dependency điều kiện thực. **Phản chứng:** nếu R12 trên đúng path/DB đã hoàn tất init nhưng vẫn 503, xem bug/feature flag/downstream. Đọc Pod UID/revision/request ID và readiness timing; app owner cải thiện startup/readiness hoặc rollout gating qua change plan, không rollback một cách thiếu đánh giá schema compatibility.

## 45. Ca thực hành G — Terminating Pod gây 502 do stale upstream connection

**Bối cảnh:** Rollout R12 thay R11; proxy giữ keepalive TCP tới old Pod o2 đã bắt đầu termination, một số requests gặp `502 upstream reset`.

**Bằng chứng:** Proxy upstream target o2, TCP RST/FIN gần deletion timestamp và no handler log cho request; retry sau đó tới new healthy Pod PASS.

**Phân tích:** Drain/endpoint propagation có thể không đồng bộ. **Phản chứng:** nếu 502 là backend response có request ID từ new Pod, không đổ cho drain. Kiểm tra preStop, termination grace, proxy upstream connection pool/drain policy, route và listener; không kill Pods để tái hiện.

## 46. Ca thực hành H — Release regression chỉ xảy ra sau TLS verified

**Dữ liệu:** TLS handshake và certificate verify PASS trên cả edges. R11 trả HTTP 200, R12 trả HTTP 500 tại một endpoint/feature flag; proxy logs có request ID/Pod UID.

**Phân tích:** Lỗi application configuration/code/dependency của R12 phù hợp hơn giả thuyết CA mismatch. Xác nhận cùng source/path/cert/DB cohort; nếu R12 chỉ nằm một AZ với route khác, còn confounding. Không gọi “TLS failed” vì client báo 500 sau handshake thành công.

## 47. Ca thực hành I — Route backup đưa cùng VIP đến edge có cert expired

**Bối cảnh:** DNS `api.shop.example` không đổi, VIP `203.0.113.25`. BGP chọn backup region từ 03:00:02Z. Một cohort new TLS handshakes bắt đầu fail do edge B trình cert F1 hết hạn; primary edge A vẫn trình cert F2 hợp lệ.

**Chuỗi:** Route change **thay endpoint thực** → endpoint B thiếu rotation → TLS validation fail. Đọc selected route/edge, client actual remote socket, per-edge fingerprint, packet/TLS logs. **Phản chứng:** route đổi nhưng mọi flows vẫn tới A hoặc B cert valid thì chuỗi này sai. Owner sửa B cert trước khi ép thêm traffic, rồi đảm bảo route failover an toàn.

## 48. Ca thực hành J — BGP flap làm SYN timeout, không phải cert

**Bối cảnh:** Client gặp `ConnectTimeoutException`, capture thấy SYN retransmits, không có ServerHello. Peer BGP rút route /24 khoảng 4 giây; cùng lúc certificate Secret được cập nhật.

**Phân tích:** Không có TCP kết nối thì cert chưa được trình, nên thiếu cơ sở quy lỗi cho SAN/CA. Xem route/FIB trước-sau, SYN tại client/transit/server, return path, BGP event time. **Phản chứng:** nếu TCP established và TLS alert hiện trước packet loss, ưu tiên TLS thay vì route.

## 49. Ca thực hành K — Return path bất đối xứng sau route change

**Dữ liệu:** Client SYN tới backend B qua VPN-B; B phát SYN-ACK về VPN-A, qua stateful firewall khác không có NAT/conntrack session nên drop. TLS listener và certificate đều hợp lệ.

**Phân tích:** Forward path hoạt động nhưng **return path** không. Cần captures hai chiều, effective source-after-NAT route, firewall session logs và VPN tunnel selection. Không tắt firewall hay ép BGP failover production khi chưa có owner. **Phản chứng:** nếu SYN-ACK tới client, nhưng TLS alert sau đó thì không giải thích bởi return SYN-ACK drop.

## 50. Ca thực hành L — DNS cache giữ VIP cũ sau cutover

**Bối cảnh:** DNS A hiện trỏ `203.0.113.26`. Một số Java processes vẫn có pooled connections tới `203.0.113.25`, nơi LB cũ không có backend healthy và trả 503.

**Phân tích:** Shell `dig` trả new A không chứng minh socket Java đã dùng new address. Xem actual remote IP, DNS/cache TTL, client connection pool/resolver version và LB target health. **Phản chứng:** Java connections đều tới new VIP nhưng 503 vẫn còn; không đổ lỗi cache. Không restart fleet để flush khi chưa đánh giá thay đổi.

## 51. Ca thực hành M — IPv6 edge thiếu certificate mới

**Dữ liệu:** IPv4 `203.0.113.25:443` trình cert F2 hợp lệ; IPv6 `[2001:db8:abcd::25]:443` trình F1 thiếu SAN; clients chọn IPv6 fail TLS, IPv4 PASS.

**Phân tích:** Đây là lỗi cấu hình TLS theo IP family/edge, không đơn thuần IPv6 routing. Cần xác minh remote socket IPv6 có TCP established và SNI/cert trên đúng endpoint. Nếu IPv6 SYN không được trả lời, chưa tới TLS; phải kiểm tra IPv6 route/firewall riêng. Không xoá AAAA làm quick fix.

## 52. Ca thực hành N — Proxy trả 502 do upstream mTLS trust thay đổi

**Bối cảnh:** Client→Ingress TLS certificate verify PASS và HTTP request đã được proxy nhận. Proxy→backend mTLS handshake fail do backend server CA hoặc proxy client cert trust chưa rotate đồng bộ; proxy trả 502.

**Phân tích:** Lỗi TLS tồn tại nhưng ở **upstream TLS leg**, không phải certificate phía client nhìn thấy. Xem proxy upstream_tls_error, backend service identity/cert/CA, Pod revision, request ID. **Phản chứng:** nếu upstream TLS handshake OK và backend trả 502, nguyên nhân khác. Không dùng `curl -k` ở client để “sửa” upstream mTLS.

## 53. Ca thực hành O — Forward proxy CONNECT 403 bị nhầm lỗi backend certificate

**Dữ liệu:** Client HTTP library đi qua corporate proxy; proxy trả `403 CONNECT forbidden` trước khi gửi TLS ClientHello tới origin. Cùng thời gian, origin có certificate rotation.

**Phân tích:** Lỗi ở policy của forward proxy/egress, chưa tới origin certificate. Ghép proxy access log và actual client remote address; không thấy origin TLS handshake nên không có bằng chứng TLS leaf sai. Owner xem allowlist/route/proxy permissions, không bypass proxy theo phỏng đoán.

## 54. Ca thực hành P — OCSP/revocation behavior khác nhau giữa clients

**Bối cảnh:** Sau thay chain, một nhóm clients kiểm tra OCSP/revocation theo policy chặt hơn và thất bại khi responder không reachable, nhóm khác PASS. Certificate SAN/NotAfter đúng ở cả hai.

**Giả thuyết:** Khác biệt chain/revocation policy hoặc network tới responder; không phải cứ “certificate valid” theo OpenSSL local là mọi clients đều PASS. Cần client-specific validation logs, OCSP stapling status, cert chain và mạng policy. **Không** tắt revocation/verification để giải quyết nhanh.

## 55. Ca thực hành Q — Retry che mất hai lỗi song song

**Bối cảnh:** Logical request cuối trả 200, nhưng attempt 1 handshake fail trên edge B, attempt 2 đến edge A TLS PASS rồi upstream trả 503 ở R12, attempt 3 vào R11 trả 200.

**Phân tích:** Một kết quả thành công **không phủ nhận lỗi ở attempts trước**. Ghi attempt IDs, connection IDs, edge cert fingerprints và Pod revisions để thấy hai nguyên nhân: B TLS và R12 backend. Không cộng số lỗi attempt thành số user failures hoặc gán một 200 cho edge B.

## 56. Ca thực hành R — Triển khai và thay đổi route bị confounding

**Dữ liệu:** R12 chỉ được deploy zone west; cùng lúc route BGP chuyển 40% khách sang west. Requests ở west fail 8%, east dưới 0.2%. Team bảo R12 bug vì “chỉ west có R12”.

**Phân tích:** Revision và route/zone **thay đổi cùng nhau**, chưa phân biệt được. Phép thử an toàn: so R11/R12 trong cùng zone/path nếu sẵn cohort được phép, hoặc telemetry tách TLS/HTTP/route per attempt; không chủ động chuyển traffic production để tự tạo đối chứng. Khi thiếu overlap cohort, báo “không đủ điều kiện quy một nguyên nhân” và xin owner thiết kế staged validation.

## 57. Bài tập tự luyện có đáp án

### Bài 1 — Ba change cùng phút có chứng minh change nào là root cause?

**Đáp án:** Không. Phải biết **effective time trên từng instance**, request/attempt đi qua certificate, revision và route nào, cơ chế lỗi và cohort đối chứng. Audit API event và lỗi cùng phút chỉ là tương quan.

### Bài 2 — Certificate Secret cập nhật xong có đồng nghĩa Ingress đã trình cert mới?

**Đáp án:** Không. Controller/proxy phải nhận, reload và áp dụng vào listener/SNI thực. Kiểm tra fingerprint/SAN/chain ở **từng endpoint** cùng reload logs; Secret resourceVersion mới chỉ là desired/config state.

### Bài 3 — Vì sao existing HTTP/2 connections PASS khi fresh TLS fail?

**Đáp án:** Kết nối đã thiết lập trước rotation có thể tiếp tục gửi HTTP streams mà không full-handshake và verify leaf lại mỗi request. Fresh handshake mới thấy certificate/trust state hiện tại; cần connection age/resumption và selected edge.

### Bài 4 — `openssl s_client -connect IP:443` không có SNI có thể gây kết luận sai như thế nào?

**Đáp án:** LB có thể trình **default certificate** khác certificate cho hostname yêu cầu. Cần `-servername api.shop.example` và hostname verification khi được hỗ trợ, kiểm tra đúng endpoint IP/client trust và không dùng cert default như bằng chứng production request.

### Bài 5 — Hai leaf SHA-256 fingerprints khác nhau có nghĩa một cái sai?

**Đáp án:** Không. Cả hai có thể hợp lệ cho hostname, trust chain và validity. Fingerprint giúp định danh phiên bản/instance; kết luận lỗi cần validation error hoặc policy mismatch cụ thể.

### Bài 6 — NotBefore ở tương lai có liên quan network delay không?

**Đáp án:** Chủ yếu là **certificate validity và client wall clock**. Nếu cert được sử dụng trước NotBefore hoặc đồng hồ lệch, TLS fail dù TCP path khỏe. Đối chiếu validity window, clock UTC và peer certificate thật.

### Bài 7 — Leaf đúng SAN nhưng Java PKIX fail: kiểm tra gì?

**Đáp án:** Intermediate chain, issuer/trust anchor, JVM truststore, certificate path building, expiry, EKU và client-specific PKI policy. Curl dùng OS truststore PASS không tự xác minh Java client tương đương.

### Bài 8 — mTLS client certificate chưa cập nhật: backend handler có nhận request không?

**Đáp án:** Nếu handshake clientAuth bị từ chối trước HTTP, thường backend handler không nhận request. Nhưng proxy có thể terminate mTLS và tạo HTTP error. Phải đọc **TLS terminator** đang validate client cert và lỗi ở hop nào.

### Bài 9 — TLS verified rồi proxy trả HTTP 503: có nên đổi root CA?

**Đáp án:** Không có bằng chứng. Khi downstream TLS đã thành công, ưu tiên proxy/Service/backend ready target, resource quota, app dependency và request ID. Có thể upstream mTLS lỗi riêng, nhưng phải xem proxy logs.

### Bài 10 — Deployment status Updated/Ready có chứng minh mọi request dùng release mới?

**Đáp án:** Không. Existing connections, LB target updates, endpoint propagation, traffic weights/sticky sessions và canary ảnh hưởng. Cần per-request upstream Pod UID/revision hoặc proxy target IDs.

### Bài 11 — Vì sao Ready Pod vẫn trả 503 cho một nghiệp vụ?

**Đáp án:** Readiness probe có thể chỉ kiểm tra process hoặc route health khác; dependency hoặc handler cụ thể chưa sẵn sàng. So HTTP business endpoint, startup/DB/mTLS logs, Pod revision và readiness time.

### Bài 12 — Pod terminating gây proxy 502 qua cơ chế nào?

**Đáp án:** Stale upstream pooled connection hoặc drain chưa đồng bộ; proxy gửi request tới target đóng socket/RST, trả 502 hoặc retry. Cần proxy upstream target, TCP FIN/RST, EndpointSlice conditions và termination timestamps.

### Bài 13 — Canary R12 10%, lỗi 10%: đủ kết luận bug R12?

**Đáp án:** Chưa. Sticky sessions, retries, AZ/route, cert edge và traffic mix có thể tạo tỷ lệ tương tự. So error rates conditional on revision trong **cùng source/path/cert cohort** và ghi attempts.

### Bài 14 — DNS A record không đổi: có thể route change không?

**Đáp án:** Có. BGP/anycast/ECMP/VPN preference đổi next hop tới cùng VIP. Cần selected route/FIB, edge ID/peer certificate và packet evidence, không chỉ `dig`.

### Bài 15 — DNS mới trỏ VIP B nhưng Java vẫn gọi VIP A: đó là DNS lỗi?

**Đáp án:** Có thể là DNS cache hoặc reused connection pool, custom resolver hay app hardcode; không vội gọi resolver sai. Đọc **actual socket remote IP**, pool lifetime, cache TTL và process runtime.

### Bài 16 — BGP change dẫn client tới edge hết hạn cert: lỗi gì?

**Đáp án:** Có thể có **trigger là route selection** và **failure mechanism là TLS certificate invalid ở edge mới**. Báo cả chuỗi và owner tương ứng; không buộc chọn một đội bằng cách bỏ qua mắt xích.

### Bài 17 — SYN retransmit nhưng chưa có TLS ClientHello: cert vừa hết hạn có phải nguyên nhân trực tiếp?

**Đáp án:** Không có bằng chứng handshake đã tới bước certificate. Ưu tiên route, firewall, VIP listener, NAT/stateful return path; cert ở nơi khác chỉ liên quan nếu có sự kiện chung được chứng minh.

### Bài 18 — Có thể dùng `curl -k` làm phép thử xác nhận sửa lỗi?

**Đáp án:** Không. `-k` bỏ certificate verification và có thể che đúng root cause, làm giảm bảo mật. Dùng hostname/SNI và trust phù hợp, giữ validation; nếu cần chẩn đoán chain, thu metadata public cert an toàn.

### Bài 19 — `curl --resolve` luôn ép được origin IP khi có HTTP forward proxy?

**Đáp án:** Không chắc. Proxy có thể resolve/connect origin riêng và đường client→proxy mới là socket thực. Phải ghi proxy decision và proxy logs; không tự bypass proxy bắt buộc.

### Bài 20 — Cùng VIP nhưng source AZ khác, lỗi chỉ AZ west: kiểm tra gì?

**Đáp án:** Source/return routes, VPN tunnel, ECMP/anycast edge selection, IPv4/IPv6, SG/NACL/egress proxy và revision placement. Dựng cohort có cùng app/revision/cert để tách path khỏi deploy.

### Bài 21 — Retry thành công có chứng minh attempts trước không lỗi?

**Đáp án:** Không. SDK có thể retry qua edge/backend khác. Ghi logical request ID **và attempt IDs**, remote IP, cert fingerprint, upstream target/status từng attempt. Không cộng attempt errors thành user-visible failures.

### Bài 22 — Flow log ACCEPT trong window 60 giây có chứng minh request cụ thể tới backend?

**Đáp án:** Không. Đây thường là verdict/counters aggregated tại một hook, không phải per-request end-to-end success. Cần captures/proxy logs/backend request ID theo đúng flow, hiểu sampling và ingestion delay.

### Bài 23 — Hai thay đổi xảy ra gần nhau nhưng clock skew ±10 giây: được nói change A trước B 2 giây không?

**Đáp án:** Không đủ độ chính xác. Quy đổi UTC, đo offset/drift và event semantics, hoặc kết luận “cùng khoảng quan sát”; không làm timeline giả chính xác từ ingestion timestamps.

### Bài 24 — Tại sao không rollback cert, app và BGP cùng lúc để tìm nguyên nhân?

**Đáp án:** Rollback đồng loạt có thể gây downtime, schema/trust/security incompatibility, mất state và **không xác định được biến nào gây lỗi**. Owner cần dependency/change/rollback plan và phased validation có đối chứng.

### Bài 25 — Khi nào đủ điều kiện báo root cause được xác minh?

**Đáp án:** Khi có request/attempt identity, chứng cứ flow đi qua đúng edge/revision/path, effective change xảy ra trước lỗi trong sai số cho phép, có cơ chế TLS/TCP/HTTP giải thích triệu chứng, phép phản chứng/alternative causes hợp lý được kiểm tra và hậu kiểm sau remediation được phê duyệt chứng minh cohort lỗi cải thiện mà security vẫn đúng. Nếu thiếu peer logs/capture/revision mapping, báo hypothesis với giới hạn, không gọi confirmed.

## 58. Mẫu báo cáo sự cố, tiêu chí hậu kiểm và checklist cuối bài

### 58.1. Biên bản điều tra theo request, thay đổi và ranh giới

```text
Incident:
  Intermittent HTTPS TLS error + HTTP 503 during cert/deploy/route changes
Window:
  2026-12-08T03:00:00Z to 2026-12-08T03:20:00Z (illustrative)
Service/request:
  FQDN=api.shop.example, endpoint=/checkout, method=POST
  source client PodUID=client-abc, client build=3.4
  request_id=req-001; attempt_id=req-001/a1
  event_time_utc=03:00:03.120Z; log_ingestion_time recorded separately
  client clock offset and capture precision recorded
Network:
  original source IP:port=10.10.4.20:51872
  DNS A=203.0.113.25, AAAA not used for this attempt
  actual remote socket=203.0.113.25:443/TCP
  source namespace, selected route/next hop, tunnel/edge=backup/edge-B
  source-after-NAT and return route (known or UNKNOWN)
TLS:
  fresh handshake=yes, TLS version/SNI=api.shop.example
  edge=proxy-B, peer leaf fingerprint SHA-256=F1 (placeholder)
  peer subject/issuer/SAN/NotBefore/NotAfter; cert trust result
  error=hostname mismatch (illustrative); no HTTP request received
Changes:
  cert change_id=CHG-111, Secret desired generation 8 at 03:00:00
  edge-A effective fingerprint=F2 since 03:00:01
  edge-B effective fingerprint=F1 at error time
  deploy change_id=CHG-112, R12 rollout from 03:00:01
  network change_id=CHG-113, BGP selected backup at 03:00:02
Backend:
  for req-001/a1: NOT APPLICABLE (TLS failed before HTTP)
  separate request req-002/a1:
    TLS verified, HTTP 503 from proxy/upstream
    proxy upstream PodUID=new-7, revision=R12, timestamp=03:00:04
Evidence:
  cert-probe to edge-B with SNI/hostname verification
  client SSLHandshakeException and edge error log for req-001
  route selection/log proving req-001 to backup edge-B
  EndpointSlice and backend request logs for req-002
Hypotheses:
  H1: edge-B stale cert after route switch -> new TLS failures
  H2: R12 readiness or business dependency -> HTTP 503
Falsifiers:
  H1: fresh handshake to edge-B fully verifies for same client/SNI
  H2: R12 requests same route/cert all PASS while R11 FAIL
Unverified:
  selected return route during a short BGP flap
  other client truststore versions and full request population
Safety:
  no TLS bypass, proxy bypass, forced BGP reset or unapproved rollout
Owner / remediation:
  PKI+Ingress for edge-B cert; app+platform for R12 readiness
  network owner verifies failover to both edges with valid certificate
  approved change IDs, risk assessment and rollback dependencies
Post-change acceptance:
  every intended edge presents approved cert chain and SNI
  new TLS/mTLS handshakes verify from relevant client truststores
  R11/R12 or final release cohort returns expected app status
  primary/backup routes and return path pass TCP/TLS/HTTP
  repeated sample windows include non-error cohorts and error-rate trend
```

**Giới hạn:** Đây là mẫu giảng dạy, không phải log của hệ thống thật. Không gán `edge-B` hay `revision=R12` cho request chỉ từ sự trùng thời gian. Nếu chưa có evidence để nối request với upstream Pod, hãy ghi `UNKNOWN`. Với mTLS, phải che private identity/secret; fingerprint public leaf có thể dùng để so cert phiên bản nhưng vẫn phải theo chính sách dữ liệu.

### 58.2. Mẫu kết luận đúng mức độ chắc chắn

> “Trong cửa sổ quan sát, lỗi TLS chỉ xuất hiện trên các kết nối mới đi qua route dự phòng đến edge-B. Edge-B trình leaf certificate F1 có SAN không khớp hostname, trong khi edge-A trình F2 hợp lệ. Route change làm tăng traffic vào B, còn nguyên nhân handshake fail trực tiếp là certificate state ở B. Riêng các HTTP 503 sau TLS được ghi trên backend revision R12, là một nhóm sự cố khác đang điều tra theo readiness/dependency. Chúng tôi chưa quy tất cả 5xx cho route hay certificate; các hướng khắc phục và hậu kiểm sẽ được chủ PKI, application và network phê duyệt độc lập nhưng phối hợp.”

Đoạn trên tách **trigger, failure mechanism và independent concurrent problem**. Nếu chưa có direct certificate observation của B, phải hạ ngôn từ thành “nghi vấn” thay vì kết luận.

### 58.3. Checklist đóng sự cố

- [ ] Biết incident window UTC, log timezone, NTP offset/uncertainty, event time và ingestion time.
- [ ] Có request ID và attempt ID; không chỉ final status sau SDK retry.
- [ ] Đã phân loại lỗi DNS, TCP, TLS handshake, mTLS, proxy, HTTP hay app.
- [ ] Xác định đúng source Pod/VM, IP:port, namespace, client version và truststore.
- [ ] Biết actual destination socket IP:port, family IPv4/IPv6 và proxy leg.
- [ ] Đã phân biệt DNS answer hiện tại với remote IP của connection từng fail.
- [ ] Có danh sách thay đổi certificate, Deployment, route/BGP/DNS, LB/proxy và owner.
- [ ] Mỗi change ghi accepted time **và** effective time trên từng instance/path.
- [ ] Không coi Secret update hay Deployment Progressing là chứng minh rollout đã tác động mọi requests.
- [ ] Đã xác minh TLS peer leaf SHA-256 fingerprint, SAN, validity, issuer/chain và SNI.
- [ ] Đã dùng fresh TLS handshake khi cần kiểm tra cert mới, không suy từ pooled HTTP connection.
- [ ] Đã xác nhận client truststore và intermediate CA riêng; không dùng OpenSSL local PASS cho mọi clients.
- [ ] Đã xét client certificate/mTLS identity, CA overlap, EKU và service mesh trust reload nếu áp dụng.
- [ ] Không dùng `--insecure`/trust-all hoặc xuất private key để tạo kết quả PASS.
- [ ] Đã so certificate actually presented ở từng Ingress/LB/CDN edge và IPv4/IPv6 endpoint liên quan.
- [ ] Đã đọc reload errors, cert/config version và điểm tạo TLS alert.
- [ ] Đã thu Deployment revision, Pod UID/image ID, Ready/available replicas và EndpointSlice state.
- [ ] Đã ghép proxy upstream target và request ID với backend revision thật.
- [ ] Đã kiểm tra readiness, startup, connection draining, stale upstream keepalive và RST/GOAWAY.
- [ ] Đã phân biệt HTTP 502/503 từ proxy với response thực của backend.
- [ ] Đã xác minh route selection cho đúng source/dest/VRF, cả đi và về, không chỉ BGP session Established.
- [ ] Với hybrid VPN/ECMP/anycast, đã đọc selected edge/tunnel và NAT/firewall state cho cohort lỗi.
- [ ] Không dùng traceroute/ping thay TCP/TLS/HTTP của request.
- [ ] Đã xem DNS TTL/cache, connection pool, affinity và proxy remote resolution.
- [ ] Đã so new vs reused connections và full handshake vs session resumption.
- [ ] Đã xác định retry/fallback có che lỗi ở attempt đầu không.
- [ ] Đã xây ma trận edge/revision/route/IP family/client trust với cohort PASS và FAIL.
- [ ] Đã xem confounding, đặc biệt khi một revision chỉ nằm ở một AZ/path.
- [ ] Đã dùng packet/flow/proxy/app logs với cùng request/5-tuple và hiểu giới hạn sampling/aggregation.
- [ ] Đã ghi quan sát, giả thuyết, phép phản chứng, alternative causes và phần chưa có evidence.
- [ ] Không sửa certificate, route/BGP, firewall, proxy, Secret hoặc rollout khi chưa có approval.
- [ ] Có change coordinator, owner, rủi ro rollback liên quan DB/trust/traffic và kế hoạch quay lui.
- [ ] Sau khắc phục, TLS/mTLS với đầy đủ hostname verification PASS ở mọi edge/path dự kiến.
- [ ] Sau khắc phục, HTTP nghiệp vụ từ Java/app thật PASS trên revision đích, không chỉ health probe.
- [ ] Kiểm tra route failover dự kiến không tới edge thiếu cert và không làm return path bất đối xứng.
- [ ] Error rate, attempts và logical request SLO được đo qua nhiều cửa sổ với denominator rõ.
- [ ] Security regression (mTLS trust/CA, proxy egress, segmentation, firewall) vẫn đạt.

### 58.4. Bài học tổng hợp

Không có một dashboard có thể tự thay việc ghép **thời gian + request + endpoint + phiên bản + route + chứng thư**. Một luồng chẩn đoán tốt phải trả lời được năm câu hỏi:

1. Client **đã kết nối tới đâu**, và có tới được TCP/TLS/HTTP tương ứng không?
2. **Certificate/trust state nào** thực sự xuất hiện trong handshake lỗi?
3. **Pod/Ingress/LB phiên bản nào** đã nhận request hoặc tạo lỗi?
4. **Route/next hop nào** đang được chọn đúng lúc đó, gồm chiều trả lời?
5. Có **phép đo đối chứng** nào chứng minh một change là nguyên nhân, trigger hoặc chỉ trùng thời điểm?

**Kết luận:** Lỗi HTTPS gián đoạn trong cửa sổ luân chuyển chứng thư, triển khai phần mềm và thay đổi tuyến không nhất thiết có một nguyên nhân duy nhất. Chứng thư sai có thể chỉ ảnh hưởng fresh TLS handshakes trên một edge; rollout có thể tạo 503 trên một revision; BGP/DNS/anycast có thể chuyển traffic tới edge đó hoặc gây TCP timeout độc lập. Muốn chẩn đoán đúng, phải ghép request/attempt IDs với peer certificate được trình bày, Pod/Ingress revision, actual remote IP, đường đi–về, packet và log theo cùng thời gian đã hiệu chỉnh. Chỉ sau khi phân biệt tương quan, trigger và failure mechanism, có bằng chứng phản chứng cùng hậu kiểm được duyệt, mới nên sửa cấu hình. Đó là cách khoanh vùng lỗi gián đoạn dựa trên bằng chứng của module `NETWORK_TROUBLESHOOTING`.




