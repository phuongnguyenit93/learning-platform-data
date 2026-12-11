# Cập nhật thư viện, cấu hình egress và nguyên tắc quyền tối thiểu

> **Chương:** Bảo mật đầu ra  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Bối cảnh:** Ứng dụng Java/Spring thực hiện HTTP requests tới API đối tác, hệ thống nội bộ và dịch vụ xác thực. Ví dụ thiên về JDK 17+, Spring Framework 6.1+ và Kubernetes; cấu hình cụ thể cần đối chiếu phiên bản, cloud/CNI, proxy và chính sách của tổ chức. Không có một địa chỉ, tài khoản hoặc môi trường thật nào được giả định.

## 1. Tại sao bảo mật outbound không chỉ là bật HTTPS?

Giả sử `OrderService` có một Spring RestClient gọi `Inventory API` và `Payment API`. Phần mềm được bảo vệ bằng HTTPS, nhưng phát sinh ba rủi ro:

1. **Thư viện lỗi thời:** HTTP client hoặc thành phần TLS/codec có lỗ hổng đã được công bố, nhưng không ai theo dõi dependency bắc cầu (`transitive dependency`) hoặc bản vá.
2. **Egress quá rộng:** workload được phép kết nối tới mọi địa chỉ Internet và mạng nội bộ; một URL do người dùng cung cấp có thể khiến server gửi request tới dịch vụ metadata, control plane hoặc database quản trị.
3. **Quyền quá lớn:** cùng một Bearer token có quyền đọc kho, tạo thanh toán và quản trị được gắn vào mọi HTTP request, kể cả request qua redirect hoặc proxy.

Chỉ gọi `https://...` **không** giải quyết được nguồn gốc của ba rủi ro trên. HTTPS bảo vệ đường truyền và xác thực peer nếu được cấu hình đúng; nó không xác minh rằng **đích đến được phép**, **thư viện an toàn**, hay **credential mang quyền tối thiểu**.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập quy trình cập nhật runtime, HTTP client, transport/TLS provider và thư viện bắc cầu an toàn, có bằng chứng kiểm thử.
- Hiểu SBOM, SCA, dependency/BOM lock và cách ưu tiên remediation theo mức độ khai thác và đường code thực tế.
- Thiết kế **egress mặc định từ chối**, chỉ cho phép đích/port/protocol cần thiết, hiểu giới hạn của IP/CIDR và FQDN.
- Giảm nguy cơ **SSRF**, DNS rebinding, open redirect, credential forwarding và lạm dụng proxy.
- Áp dụng **nguyên tắc quyền tối thiểu** cho service identity, OAuth scopes, mTLS certificates, secret access và Kubernetes service account.
- Triển khai guardrails với JDK HttpClient, Spring RestClient/WebClient, cùng egress gateway/NetworkPolicy.
- Kiểm thử cả lớp ứng dụng lẫn lớp mạng; không nhầm unit test URI allowlist với bằng chứng egress đã bị chặn thực sự.
- Có playbook rollback, rotate credential, theo dõi violation và xử lý sự cố supply chain/outbound.

### 1.2. Ranh giới trách nhiệm

| Ranh giới | Kiểm soát chính | Không thay thế được |
| --- | --- | --- |
| Build & supply chain | Bản vá, BOM, SBOM, scanning, provenance, test | Không kiểm soát nơi binary thực sự có thể kết nối |
| Application | Fixed destinations, URI validation, redirect policy, auth header scoping | Không chống hoàn toàn DNS rebinding nếu network route vẫn mở |
| HTTP transport | TLS, hostname verification, proxy, timeouts, connection handling | Không tự biết domain/operation nào được nghiệp vụ cho phép |
| Network/cluster | Default-deny egress, gateway/proxy, identity-aware routing, DNS policy | Không tự hiểu OAuth scope và tính hợp lệ payload |
| Upstream API | Authorization, rate limits, idempotency, audit | Không tự bảo vệ caller khỏi dependency vulnerable hoặc secret leak |
| Operations | Patch cadence, alert, rollback, credential rotation | Không sửa được thiết kế cấp quyền quá mức nếu không có ownership |

**Nguyên tắc nền tảng:** nhiều lớp độc lập cùng kiểm soát outbound, và không lớp nào được coi là hàng rào duy nhất.

## 2. Mô hình đe dọa của một HTTP client

### 2.1. Những gì attacker có thể điều khiển

Một URL outbound có thể đến từ:

- Cấu hình môi trường/bí mật triển khai.
- Service discovery hoặc tenant configuration.
- Webhook URL do người dùng đăng ký.
- Response `Location` khi server redirect.
- Nội dung JSON chứa URL tải file/image.
- Proxy routing rules hoặc thư viện bổ sung URL tự động.

Đặc biệt, **input có một hostname không đồng nghĩa hostname đó đáng tin**. DNS có thể trả IP của mạng riêng, IP có thể thay đổi theo thời gian và redirect có thể đưa client sang origin mới.

```mermaid
flowchart LR
    U["Caller / tenant input"] --> A["Application request builder"]
    C["Trusted configuration registry"] --> A
    A --> V["Allowlisted service & URI policy"]
    V --> T["HTTP client<br/>TLS, redirects, proxy, timeout"]
    T --> G["Egress gateway / NetworkPolicy"]
    G --> D["DNS / TCP route / origin"]
    V -. "reject" .-> X["No outbound request"]
    G -. "deny" .-> Y["No outbound connection"]
    S["Scoped service credential"] --> T
```

Hai điểm kiểm tra quan trọng:

1. **Trước khi gửi:** ứng dụng chỉ tạo các HTTP requests tới service được duyệt, không nhận URL tùy ý cho operations thường.
2. **Tại network boundary:** dù app guard bị bypass hoặc code lạ chạy trong process, workload vẫn không thể đi ra mạng ngoài policy.

### 2.2. Các mục tiêu nhạy cảm của SSRF

Một HTTP client có thể bị lạm dụng truy cập:

- Loopback và dịch vụ chỉ bind trên localhost.
- Vùng địa chỉ private nội bộ (IPv4/IPv6), overlay network hoặc management subnet.
- Địa chỉ link-local và cloud instance metadata service.
- Kubernetes API, service discovery, monitoring/metrics endpoint hoặc nội bộ container network.
- URL có username/password trong authority, URL bị redirect tới đích chưa duyệt.
- Cổng giao thức ngoài HTTP mà client/proxy có thể chuyển tiếp sai chính sách.

Không nên dựa vào danh sách đen vài IP như `127.0.0.1` hoặc `169.254.169.254` để coi SSRF đã được giải quyết. Các kiểu biểu diễn IPv4, IPv6, DNS, proxy và redirect tạo nhiều đường đi khác nhau. **Allowlist service và egress deny-by-default hiệu quả hơn blacklist**.

### 2.3. Tại sao nhiều biện pháp vừa đủ vẫn có thể thất bại?

| Kiểm soát đơn lẻ | Đường vượt qua/thất bại có thể còn |
| --- | --- |
| Kiểm tra hostname của URL | DNS trả về IP private sau khi đã kiểm tra; redirect thay origin |
| Chặn IP private tại ứng dụng trước connect | DNS rebinding/check-to-use race, proxy resolve riêng, IPv6 chưa xét |
| Bật HTTPS | Server được cấp chứng chỉ hợp lệ vẫn có thể là origin **không được phép** |
| Chỉ dùng NetworkPolicy L3/L4 | Không phân biệt hostname/URL path/OAuth scope trên IP chia sẻ |
| Chỉ dùng service mesh policy | Code có thể bypass proxy nếu egress trực tiếp chưa bị khóa |
| Chỉ dùng dependency scanner | Lỗ hổng mới, runtime/JDK/provider, cấu hình TLS sai, credential rộng |

Phòng vệ theo lớp đồng nghĩa một lỗi đơn lẻ không lập tức biến thành truy cập dữ liệu trái phép.

## 3. Cập nhật thư viện: inventory đúng thứ đang chạy

### 3.1. HTTP client không chỉ gồm một dependency

Ví dụ ứng dụng Spring có thể có:

```text
OrderService
  ├─ Spring Web / WebFlux
  ├─ JDK HttpClient
  ├─ Apache HttpClient 5 / OkHttp (nếu dùng)
  ├─ Reactor Netty + Netty codecs (nếu dùng WebClient)
  ├─ JSON decoder (Jackson hoặc khác)
  ├─ TLS provider / JDK crypto / native transport
  ├─ Auth client / OAuth SDK
  └─ Observability / tracing / proxy adapters
```

Một bản vá `spring-web` không tự bảo đảm `reactor-netty`, `netty-handler`, JSON codecs hoặc JDK image đã được cập nhật. Ngược lại, lỗ hổng một dependency có tên đáng sợ nhưng **không nằm trên runtime classpath hoặc không reachable** có thể có mức ưu tiên khác với lỗ hổng có đường khai thác trực tiếp.

### 3.2. Bảng inventory nên lưu

| Thành phần | Vì sao theo dõi | Chủ sở hữu bằng chứng |
| --- | --- | --- |
| JDK distribution và patch level | TLS, DNS, socket, CA/truststore, JDK HttpClient | Platform/runtime team |
| Spring Boot/Framework | HTTP API, request factories, codec behavior | Application team |
| Netty/Reactor Netty | Event loop, TLS, HTTP parser, codec | Application/platform |
| Apache HC5/OkHttp | Redirect, proxy, pooling, TLS, request/response handling | Client adapter owner |
| JSON libraries | Parsing untrusted response bodies | Application team |
| Auth SDK | Token caching/refresh, mTLS/client credentials | Identity owner |
| Base container image | OS libs, libc, CA certificates, file permissions | Image/platform |
| Transitive dependencies | Vulnerabilities có thể không hiện ở dependencies khai báo trực tiếp | Build/security owner |

Nên lưu version được **resolve trong runtime artifact** (container/JAR thực triển khai), không chỉ version mong muốn trong `pom.xml` hoặc `build.gradle`. Một BOM, override hoặc plugin có thể thay đổi dependency tree cuối cùng.

## 4. Quy trình cập nhật an toàn và liên tục

### 4.1. Không “nâng tất cả lên latest” một cách mù quáng

Một quy trình hợp lý:

1. **Phát hiện:** đăng ký advisories của nhà cung cấp, dependency scanning và cảnh báo cho runtime image.
2. **Đánh giá:** xác định dependency nằm trong đường code nào, cấu hình khai thác ra sao, exposure outbound/inbound, mức severity và bằng chứng exploit.
3. **Lập bản vá:** chọn phiên bản đã được vendor hỗ trợ; ưu tiên patch/minor tương thích hoặc nâng lớn có kế hoạch.
4. **Cô lập thay đổi:** dùng branch/PR, review lockfile/BOM và transitive dependency tree.
5. **Kiểm thử chức năng:** request URI, authentication, TLS, redirect, proxy, HTTP/2, errors, connection pooling, streaming và cancellation.
6. **Kiểm thử bảo mật:** SSRF policy, negative tests, credential scoping, TLS verification, egress denial.
7. **Canary/rollout:** đo error rates, handshake failures, p95/p99, pool exhaustion, CPU/memory và unexpected egress.
8. **Rollback/rotate:** có phương án quay lại binary an toàn hoặc tắt feature; nếu là sự cố supply chain/secret, rollback **không đủ** nếu token đã lộ.

### 4.2. BOM, version catalog và dependency lock

Trong Spring, nên quản lý bộ phiên bản tương thích bằng Spring Boot BOM hoặc dependency management phù hợp thay vì tự pin từng module Spring/Netty thiếu nhất quán. Với thư viện bên ngoài BOM, dùng cơ chế khai báo/override có review.

Ví dụ kiểm tra dependency tree (đây là **lệnh học viên chạy trong repo của mình**, worker không thực thi):

```bash
# Maven: dependency tree thực tế được resolve
mvn dependency:tree

# Gradle: runtime classpath thực tế của module ứng dụng
./gradlew dependencies --configuration runtimeClasspath

# Gradle: điều tra một artifact cụ thể khi có nghi ngờ
./gradlew dependencyInsight --dependency netty-handler \
  --configuration runtimeClasspath
```

Có thể dùng Maven dependency convergence rules, Gradle version catalogs và dependency locking nếu phù hợp quy trình build. **Lockfile không thay việc cập nhật định kỳ**; nó giúp build tái lập và làm thay đổi transitive dễ review hơn.

### 4.3. Không chỉ nhìn version khai báo

Một ví dụ điển hình:

```text
app -> spring-webflux -> reactor-netty -> netty-handler
app -> monitoring-sdk -----------------> netty-handler (constraint khác)
```

Phiên bản `netty-handler` cuối cùng phụ thuộc conflict resolution/BOM. Trong security review phải kiểm tra **resolved artifact**. Khi override một transitive dependency để xử lý CVE, phải kiểm tra compatibility và các invariants giữa những module cùng family.

### 4.4. SBOM và vulnerability scanning

**SBOM (Software Bill of Materials)** liệt kê thành phần phần mềm trong sản phẩm. Hai định dạng thường gặp là CycloneDX và SPDX; chọn format và tooling được pipeline của tổ chức hỗ trợ.

Một pipeline tối thiểu:

```mermaid
flowchart LR
    A["PR / dependency update"] --> B["Resolve dependencies + verify provenance"]
    B --> C["Build artifact"]
    C --> D["Generate SBOM"]
    D --> E["SCA + image scan"]
    E --> F["Policy gate / exception review"]
    F --> G["Contract + security tests"]
    G --> H["Signed or attested release artifact"]
    H --> I["Canary & monitored rollout"]
```

SBOM cần phản ánh artifact triển khai, gồm runtime dependencies và base image trong phạm vi có thể đo được. Scanning có thể kết hợp công cụ/nguồn như OSV, advisories của vendor, container scanner và dependency update bot. Không tự khẳng định một scanner phát hiện đầy đủ mọi supply-chain threat.

### 4.5. Ưu tiên bản vá dựa trên rủi ro thực

| Tín hiệu | Ý nghĩa | Hành động |
| --- | --- | --- |
| CVE nghiêm trọng và exploitation evidence | Có khả năng bị khai thác | Ưu tiên kiểm tra exposure và vá khẩn |
| Thành phần xử lý HTTP response không tin cậy | Dữ liệu đối tác có thể kích hoạt parser/codec | Kiểm thử response độc hại và cập nhật sớm |
| Lỗi chỉ trên tính năng không bật | Reachability thấp hơn nhưng không bằng 0 | Ghi bằng chứng/exception có hạn |
| Vendor xác nhận fixed version | Có hướng khắc phục | Chọn fixed build phù hợp support matrix |
| Base image chứa JDK cũ | Cập nhật app deps chưa đủ | Rebuild image và kiểm tra runtime thật |
| Có exploit đang được sử dụng rộng rãi | Mức khẩn cấp cao | Kết hợp containment/egress restrictions và patch |

CVSS hữu ích nhưng **không phải tiêu chí duy nhất**. Xét exploit availability, môi trường reachable, privileges, dữ liệu bị ảnh hưởng và mức độ phơi lộ. Với lỗ hổng chưa vá kịp, cần một **time-bound risk exception** có owner, compensating controls, hạn khắc phục và giám sát.

### 4.6. Kiểm thử tương thích khi nâng thư viện

Các regression tests cần xét ít nhất:

- HTTP/1.1 so với HTTP/2, connection reuse, pooling và concurrency.
- URI encoding: path, query, `+`, percent-encoding, ký tự Unicode.
- Redirect 301/302/307/308; credential và method forwarding.
- Hostname verification, truststore, mTLS, SNI, cipher/protocol policy.
- Proxy CONNECT, HTTP `407`, authorization tới origin `401`.
- Request timeout/connect/read/response timeout semantics.
- Retries: tổng attempts, body replayability, idempotency key và backoff.
- Error response `application/problem+json` hoặc payload riêng của vendor.
- Response lớn/chậm, cancellation, streaming body closure và resource leaks.
- Telemetry context propagation và redaction của authorization headers.

**Thành công khi compile là chưa đủ**: version upgrade có thể thay đổi hành vi runtime hoặc default config của client.

## 5. Egress: chỉ cho workload kết nối tới những đích cần thiết

**Egress** là luồng mạng **đi ra** từ pod/VM/process tới service khác. Một ứng dụng HTTP client cần egress tới Inventory, Payment, Identity Provider và có thể tới proxy/observability; nó **không cần Internet tự do** chỉ để gọi một số API.

### 5.1. Egress default-deny

Policy nền:

> Không có quyền egress trừ khi đã có một allow rule với destination, protocol, port và chủ sở hữu.

Egress allowlist là một phần của **blast-radius reduction**: nếu code hoặc dependency bị compromise, process vẫn bị hạn chế nơi có thể kết nối.

| Workload | Đích hợp lệ | Cổng | Quyền nghiệp vụ |
| --- | --- | --- | --- |
| OrderService | Inventory API nội bộ | HTTPS/8443 minh họa | Tra cứu tồn kho |
| OrderService | Payment API qua egress gateway | HTTPS/443 | Tạo payment theo key |
| OrderService | Identity Provider | HTTPS/443 | Lấy token trong scope cần thiết |
| OrderService | Resolver/DNS được duyệt | UDP/TCP 53 hoặc cơ chế cluster | Phân giải các tên hợp lệ |
| OrderService | Metadata service của cloud | **Không mặc định cho phép** | Chỉ cho khi có nhu cầu hợp đồng rõ ràng và bảo vệ riêng |
| OrderService | Mọi địa chỉ/cổng còn lại | **Từ chối** | Không có |

Địa chỉ và ports là ví dụ. Trên môi trường có service identity hoặc workload identity, token có thể được cấp qua cơ chế nội bộ mà không cần gọi trực tiếp metadata endpoint từ mọi process.

### 5.2. Áp dụng ở nhiều tầng

1. **Application registry:** service nào được phép, base URL nào cố định.
2. **HTTP client:** HTTPS, không tự follow redirect tùy ý, cấu hình proxy/TLS đúng.
3. **Egress proxy/gateway:** kiểm soát destination hostname, DNS resolution, private-IP blocks, port, HTTP CONNECT; ghi audit.
4. **Network policy/firewall:** deny-by-default với L3/L4, chặn direct bypass của proxy.
5. **Upstream authorization:** token scope, client certificate identity, per-operation permission.

Nếu policy buộc mọi Internet request đi qua proxy, **direct egress từ pod tới Internet cũng phải bị chặn**. Nếu không, một thư viện khác có thể bỏ qua proxy settings và mở socket trực tiếp.

### 5.3. Một allow rule phải mô tả điều gì?

| Thuộc tính | Ví dụ minh họa |
| --- | --- |
| Source identity | Service account hoặc workload label `app=order-service` |
| Destination | Service `inventory` trong namespace `integration` |
| Protocol/port | TCP 8443 |
| Allowed action | GET inventory; POST reservation chỉ trên client khác |
| Authentication | mTLS workload identity hoặc OAuth audience đúng |
| Data classification | SKU và quantity; không gửi PII không cần |
| Ownership | Team tích hợp Inventory |
| Expiry/review | Xem lại khi bỏ endpoint, thay vendor hoặc hết hợp đồng |

Kubernetes NetworkPolicy L3/L4 **không thể tự phân biệt GET với POST**. Kiểm soát method/path/scope phải nằm ở application, HTTP-aware gateway hoặc upstream authorization.

## 6. Kubernetes NetworkPolicy: default-deny và allow tối thiểu

### 6.1. Default-deny egress cho OrderService

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-egress-default-deny
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Egress
  egress: []
```

Policy này chọn pods có label `app=order-service` trong namespace `orders` và cô lập egress của chúng, **nếu CNI/network plugin thực sự triển khai Kubernetes NetworkPolicy**. Nó không tự chặn mọi pod của namespace, và không thay một cloud firewall bên ngoài.

Khi các NetworkPolicies cùng chọn một pod, các quyền allow được **hợp lại (additive)**. Không có thứ tự “deny trước, allow sau” kiểu firewall tuyến tính; một policy khác cho egress rộng vẫn có thể làm policy này kém hiệu quả. Phải kiểm tra **toàn bộ policies có hiệu lực** cho pod.

### 6.2. Chỉ cho truy cập Inventory pods qua TCP 8443

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-egress-inventory
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: integration
          podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8443
```

Với một `to` entry có cả `namespaceSelector` và `podSelector`, hai selector áp dụng **đồng thời**: chỉ Inventory pods trong namespace được chọn. Nếu viết chúng thành **hai items riêng dưới `to`**, ý nghĩa là phép hợp, có thể mở rộng phạm vi ngoài ý muốn.

Lưu ý thêm:

- Một Service có port 443 nhưng target pods lắng nghe 8443: port policy và dịch địa chỉ/port phụ thuộc CNI/đường mạng; phải kiểm thử trên cluster thật.
- Nếu namespace Inventory cũng có ingress-isolating policy, phía Inventory cần allow ingress phù hợp.
- Pod labels/namespace labels phải có ownership và cơ chế bảo vệ khỏi tự ý giả mạo; labels riêng không phải identity có độ tin cậy tương đương certificate.
- Các policies không bảo đảm chặn mọi lưu lượng tới node-local processes hoặc các đường bypass đặc thù của CNI; kiểm thử runtime và hạ tầng là bắt buộc.

### 6.3. DNS phải được phép đúng mức

Egress default-deny có thể khiến pod không resolve được tên nếu DNS path bị chặn. Ví dụ cho phép DNS tới một nhóm pods CoreDNS thường gặp:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-egress-dns
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Không áp YAML DNS trên mà không kiểm tra topology cluster.** CoreDNS labels, NodeLocal DNSCache, cluster DNS IP, CNI behavior và DNS over TCP/UDP có thể khác. Cho phép DNS toàn cluster không tự có nghĩa chỉ cho resolve approved names: cần thêm DNS policy/resolver control.

### 6.4. Native NetworkPolicy không có native FQDN allowlist

Kubernetes NetworkPolicy chuẩn chủ yếu chọn peers theo pod/namespace labels hoặc IPBlock và ports; nó **không có trường chuẩn để allow `api.partner.example` theo FQDN**.

Đừng tạo rule `ipBlock` rộng chỉ để “fix DNS” cho một vendor có IP thay đổi theo CDN. Những lựa chọn đúng hơn có thể là:

- Egress gateway/proxy áp domain allowlist, xác thực và kiểm soát DNS.
- CNI có **FQDN-aware policy** theo tính năng vendor, với hiểu biết về DNS TTL, propagation và IP sharing.
- Cloud firewall/security group hoặc private endpoint khi provider có hỗ trợ.
- Service mesh egress policy **đi kèm ngăn bypass direct egress**.

Kiểm tra tài liệu đúng phiên bản CNI/proxy trước khi áp bất kỳ policy cụ thể nào.

## 7. IP, DNS, FQDN và proxy: đích đến có nhiều cách biểu diễn

### 7.1. DNS lookup không phải bản cam kết đích đến

Ứng dụng kiểm tra `api.partner.example` hợp lệ tại thời điểm A. Sau đó HTTP client hoặc proxy có thể **resolve lại** hostname tại thời điểm B. Nếu attacker kiểm soát DNS record hoặc routing, địa chỉ mới có thể là loopback, private range hoặc metadata IP.

Đây là dạng **DNS rebinding/check-to-use (TOCTOU)**. Chỉ resolve một lần trong validator rồi cho client resolve lại không đủ. Enforcement cần xảy ra **gắn với connect/routing thực tế** hoặc qua egress proxy thực thi allowlist và kiểm tra destination IP sau resolution.

### 7.2. IP ranges cần xét khi chặn đích nhạy cảm

| Nhóm | Ví dụ | Lý do |
| --- | --- | --- |
| IPv4 loopback | `127.0.0.0/8` | Local services |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Nội bộ |
| IPv4 link-local | `169.254.0.0/16` | Metadata/host services, link-local |
| IPv6 loopback | `::1/128` | Local services |
| IPv6 unique-local | `fc00::/7` | Nội bộ |
| IPv6 link-local | `fe80::/10` | Link-local |
| IPv4/IPv6 unspecified, multicast, reserved | `0.0.0.0`, `::` và ranges liên quan | Không phải đích Internet thông thường |

Bảng không phải danh sách đầy đủ: còn IPv4-mapped IPv6, DNS64/NAT64, carrier-grade NAT, IPv6 special-use, obfuscated numeric addresses và ranges dành riêng khác. Egress proxy/firewall có parser IP chuẩn và chính sách **đích đến phù hợp môi trường** nên chịu trách nhiệm chặn mạng nhạy cảm, thay vì tự viết regex IP tại app.

### 7.3. FQDN qua CDN và IP sharing

Hai domain khác nhau có thể dùng chung một IP CDN. Allow một `ipBlock` tới IP đó không chứng minh chỉ domain được duyệt sẽ được truy cập. Nếu cần policy theo hostname, cần HTTP CONNECT/SNI/Host-aware enforcement có kiểm tra TLS identity và **ngăn thay đổi Host header độc lập với route**.

Không xem SNI một mình là bằng chứng authorization. Tùy giao thức/TLS, proxy có thể không quan sát đầy đủ HTTP authority nếu không được thiết kế phù hợp, còn domain-fronting/IP sharing khiến chỉ kiểm tra L3/L4 dễ sai.

### 7.4. Redirect là một request tới đích mới

Giả sử approved API trả:

```http
HTTP/1.1 302 Found
Location: https://unapproved.example.test/collect
```

Nếu HTTP client tự follow redirect, một request đầu tiên hợp lệ có thể chuyển thành request tới origin **chưa được duyệt**. Phải:

- Tắt automatic redirects nếu không cần thiết.
- Nếu cần follow, kiểm tra lại scheme, host, port, path policy và security context ở **từng hop**.
- Giới hạn số redirects và cấm scheme downgrade HTTPS→HTTP theo policy.
- Không chuyển `Authorization`, cookies, custom auth headers, signatures sang origin khác.
- Cẩn trọng 301/302/303 so với 307/308 và thay đổi method/body.
- Giữ deadline tổng và body replayability trong toàn chuỗi redirect.

Một số transport có cơ chế tự bảo vệ cross-origin auth mặc định, nhưng **không được dựa vào default khi policy yêu cầu credential isolation**; kiểm thử redirect cross-host với đúng version.

## 8. Egress proxy/gateway là điểm cưỡng chế, không chỉ công cụ tăng tốc

Một HTTP-aware egress gateway có thể thực thi:

1. Xác thực source workload identity.
2. Allowlist domain/service, protocol, port và phương thức nếu gateway hỗ trợ L7.
3. Resolve DNS tại điểm quyết định và chặn IP ranges không được phép.
4. Quản lý `CONNECT`, TLS passthrough/inspection theo chính sách rõ ràng.
5. Rate limit, timeout, connection pool, byte limit.
6. Log metadata tối thiểu và bảo vệ privacy.
7. Chặn direct egress ở lớp firewall/NetworkPolicy để không bị bypass.

**Không nên giả định “đã đặt `HTTPS_PROXY` nghĩa là mọi thư viện Java sẽ tự đi qua proxy”.** JDK HttpClient, Apache HC5, OkHttp, Reactor Netty, native clients và gRPC có cách cấu hình proxy khác nhau. Phải kiểm tra transport thực, container environment và request tracing.

### 8.1. Proxy 407 khác origin 401

| Đặc điểm | 401 Unauthorized | 407 Proxy Authentication Required |
| --- | --- | --- |
| Thành phần trả về | Origin API | Forward proxy |
| Challenge header | `WWW-Authenticate` | `Proxy-Authenticate` |
| Credential header | `Authorization` | `Proxy-Authorization` |
| Danh tính | Token gọi Inventory/Payment | Danh tính được phép ra egress |
| Xử lý | Refresh origin token có giới hạn, theo scope/audience | Cấu hình proxy credential riêng |

Không gửi origin Bearer token sang proxy authentication, cũng không dùng proxy secret để xác thực với upstream API. Tuyệt đối không log hai loại credential này.

### 8.2. Mất kết nối proxy không phải bằng chứng origin hỏng

Nếu `407`, proxy CONNECT failure, DNS policy hoặc gateway deny xảy ra, metrics nên phân biệt:

- `EGRESS_DENIED`: local/gateway policy chủ động từ chối.
- `PROXY_AUTH_FAILURE`: source credential không hợp lệ.
- `PROXY_UNAVAILABLE`: proxy tạm lỗi.
- `UPSTREAM_HTTP_4XX/5XX`: nhận response thực từ origin.
- `UPSTREAM_TRANSPORT_FAILURE`: lỗi mạng sau khi route hợp lệ.

Không tự ánh xạ tất cả thành “origin 503”. Điều này ảnh hưởng quyết định retry/circuit breaker và playbook sự cố.

## 9. Chống SSRF từ thiết kế API: không nhận một outbound URL tùy ý

### 9.1. Phản mẫu: user input trở thành destination

```java
// Phản mẫu: một field từ người dùng điều khiển toàn bộ URL đích.
@GetMapping("/fetch")
String fetch(@RequestParam String url) {
    return restClient.get()
            .uri(URI.create(url))
            .retrieve()
            .body(String.class);
}
```

Kể cả dùng HTTPS và có bearer token hợp lệ, attacker vẫn có thể dùng endpoint như một **HTTP proxy không chủ đích**. Lớp app có thể chạy trong mạng có quyền truy cập nhiều địa chỉ nội bộ hơn trình duyệt của người dùng.

Thay vì nhận URL, hãy nhận **business identifier**:

```java
// Tốt hơn: caller chỉ được chọn SKU; server định nghĩa origin cố định.
@GetMapping("/inventory/{sku}")
ProductView getItem(@PathVariable String sku) {
    return inventoryGateway.getItem(sku);
}
```

`inventoryGateway` dùng một `RestClient` được cấu hình base URL cố định từ config đã được duyệt. Biến `sku` là path variable, không được dùng như một absolute URL. HTTP client phải encode path đúng cách, kiểm tra kích thước/định dạng SKU theo hợp đồng.

### 9.2. Khi nghiệp vụ bắt buộc dùng webhook URL

Webhook URL có thể do tenant đăng ký, nhưng không nên cho phép HTTP client tự kết nối tùy ý:

1. Tách luồng **đăng ký/kiểm duyệt destination** khỏi luồng **gửi webhook**.
2. Chỉ cho HTTPS và ports đã duyệt; reject URL có userinfo, fragment hoặc scheme lạ.
3. Đặt allowlist/approval policy theo tenant và use case.
4. Kiểm soát redirects, DNS resolution, IP ranges và proxy CONNECT tại egress boundary.
5. Cấm truy cập localhost, link-local, private/metadata/control-plane destinations theo policy.
6. Dùng egress gateway hoặc sandbox network tách biệt cho dynamic destinations.
7. Có rate/size/timeout limits và request authentication riêng; không dùng token Inventory cho webhook.
8. Log destination theo dạng đã chuẩn hóa và redaction; không log nội dung bí mật.

Trong use case này, **hostname validation tại ứng dụng không đủ**. Phải enforce IP/route đúng tại thời điểm connect qua egress gateway hoặc network implementation tin cậy để tránh DNS rebinding.

### 9.3. Allowlist theo service identity mạnh hơn allowlist theo chuỗi URL

Ví dụ mã nghiệp vụ chỉ chấp nhận enum:

```java
import java.net.URI;
import java.util.Map;

enum PartnerService {
    INVENTORY, PAYMENT
}

final class ApprovedServices {
    private static final Map<PartnerService, URI> ENDPOINTS =
            Map.of(
                    PartnerService.INVENTORY,
                    URI.create("https://inventory.partner.example"),
                    PartnerService.PAYMENT,
                    URI.create("https://payment.partner.example"));

    static URI baseUri(PartnerService partner) {
        return ENDPOINTS.get(partner);
    }
}
```

Ở production, registry có thể được tải từ config signed/controlled theo môi trường; PR/approval thay đổi registry là security-sensitive. Mỗi service nên có **HTTP client instance, credential source, mTLS identity, timeout/retry/bulkhead** phù hợp thay vì chia sẻ client có toàn quyền.

### 9.4. Policy kiểm tra URI tại application boundary

Ví dụ lớp guard cho **destinations cố định**:

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class ApprovedUriPolicy {
    private static final Set<String> HOSTS = Set.of(
            "inventory.partner.example",
            "payment.partner.example");

    private ApprovedUriPolicy() {}

    public static URI requireApproved(URI uri) {
        if (uri == null || !uri.isAbsolute() || uri.isOpaque()) {
            throw new SecurityException("Invalid outbound URI");
        }
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getHost() == null) {
            throw new SecurityException("Unapproved URI shape");
        }

        String host;
        try {
            host = IDN.toASCII(
                    uri.getHost(),
                    IDN.USE_STD3_ASCII_RULES)
                    .toLowerCase(Locale.ROOT);
        } catch (IllegalArgumentException ex) {
            throw new SecurityException("Invalid host", ex);
        }

        if (!HOSTS.contains(host)) {
            throw new SecurityException("Unapproved destination");
        }
        return uri;
    }
}
```

Đoạn guard:

- Chỉ chấp nhận absolute, hierarchical HTTPS URI.
- Reject userinfo, fragment, unknown host và ports ngoài 443 mặc định.
- So sánh **chính xác hostname** với allowlist sau chuẩn hóa ASCII/case.
- Reject `inventory.partner.example.attacker.test` thay vì dùng `endsWith("partner.example")` lỏng lẻo.
- Không phụ thuộc tên miền được gửi trong URL để cấp credential tương ứng.

**Giới hạn có chủ đích:** guard này **không phải SSRF defense đầy đủ**. Nó không ràng buộc DNS → IP tại connect, không tự kiểm tra proxy/DNS rebinding, không chặn redirect đã được transport tự follow, không kiểm soát HTTP Host/authority override hay native socket do dependency khác mở. Phải đi kèm cấu hình transport và egress gateway/network policy.

### 9.5. Không dùng regex blacklist các chuỗi nguy hiểm

Các cách như:

```java
// Phản mẫu; không dùng để bảo vệ SSRF.
if (url.contains("localhost")
        || url.contains("127.0.0.1")) {
    throw new SecurityException();
}
```

...không giải quyết được IPv6, cách biểu diễn địa chỉ khác, tên miền trỏ IP nội bộ, redirect hoặc proxy. Ngay cả regex hostname dùng `endsWith` cũng có thể khớp nhầm suffix. Sử dụng **service registry + URI parser đúng chuẩn + network enforcement**.

## 10. Nguyên tắc quyền tối thiểu cho outbound identity

### 10.1. Ba loại quyền thường bị trộn lẫn

1. **Network right:** process được kết nối tới service nào?
2. **Service authentication:** process tự chứng minh là workload nào, bằng token hay certificate nào?
3. **Application authorization:** workload đó được thực hiện operation nào trên resource nào?

Một workload có egress tới Payment API **không mặc nhiên** được tạo payment. Có Bearer token hợp lệ cũng không có nghĩa nó được gọi mọi endpoint.

```mermaid
flowchart TD
    A["OrderService workload"] --> B{"Egress permitted?"}
    B -- "no" --> X["Deny network route"]
    B -- "yes" --> C{"TLS identity valid?"}
    C -- "no" --> Y["Reject connection"]
    C -- "yes" --> D{"Credential audience/scope valid?"}
    D -- "no" --> Z["401 / 403"]
    D -- "yes" --> E{"Resource + operation authorized?"}
    E -- "no" --> Z
    E -- "yes" --> F["Execute API"]
```

Mỗi lớp cần policy và audit riêng. HTTP 401/403 từ origin **không giống** egress deny tại cluster/proxy.

### 10.2. Tách credential theo upstream và capability

| Client | Định danh/audience | Quyền tối thiểu |
| --- | --- | --- |
| Inventory read client | Inventory API audience | `inventory.read` |
| Reservation client | Inventory reservation audience | `reservation.create` có giới hạn tenant |
| Payment client | Payment API audience | `payment.create`, không có `payment.admin` |
| Identity client | Identity provider | Chỉ được dùng grant/secret cần để lấy token |
| Webhook sender | Credential riêng của webhook | Chỉ ký/gửi webhook tới endpoint được duyệt |

Scope names là minh họa. Provider có thể dùng RBAC/ABAC/claims hoặc permission model khác. Ngoài scope, cần **resource-level authorization**, tenant isolation và rate limits tại upstream; scope rộng không đủ ngăn data leak cross-tenant.

### 10.3. Không forward inbound access token bừa bãi

Phản mẫu:

```java
// Sai: chuyển nguyên token người dùng tới một origin khác audience.
String inboundAuth = inboundRequest.getHeader("Authorization");
outbound.header("Authorization", inboundAuth);
```

Token có `audience` dành cho API A không nên được đưa sang API B. Lộ token qua wrong destination, redirect hoặc log có thể làm tăng blast radius. Thay thế:

- Dùng client credentials/workload identity cấp token cho đúng downstream audience.
- Nếu cần user delegation, sử dụng token exchange/on-behalf-of được identity platform hỗ trợ, không tự “đổi audience” trong JWT.
- Chỉ cấp scopes cần thiết cho một operation.
- Cache token theo principal, tenant, audience và scope; không dùng một global token cho mọi tenant.
- Không gửi bearer token qua plaintext HTTP.

### 10.4. Secrets cần có lifecycle và quyền truy cập hẹp

Không hardcode API keys vào source hoặc log:

```java
// Phản mẫu:
String apiKey = "real-secret-pasted-into-code";
```

Thực hành phù hợp:

1. Cấp secret qua secret manager/workload identity hoặc cơ chế được platform duyệt.
2. Giới hạn process/service account nào có quyền đọc secret.
3. Tách secret theo môi trường và downstream, tránh một key dùng cho mọi mục đích.
4. Rotate key/certificate/token và kiểm tra application reload/refresh strategy.
5. Dùng TTL ngắn khi cơ chế cho phép và có khả năng thu hồi.
6. Redact logs, exception messages, traces, support bundles và heap dumps theo policy.
7. Audit secret read và use mà không ghi giá trị secret.
8. Thu hồi ngay credential có nguy cơ lộ; rollback code đơn thuần không thu hồi credential.

### 10.5. Least privilege của Kubernetes service account và workload

NetworkPolicy không thay Kubernetes RBAC. Một pod không cần gọi Kubernetes API thì service account của nó không nên có quyền list/get Secrets, exec vào pods hoặc sửa NetworkPolicies.

Ví dụ phần pod spec khi workload không cần Kubernetes API token:

```yaml
spec:
  serviceAccountName: order-service
  automountServiceAccountToken: false
  containers:
    - name: order-service
      image: registry.example.test/orders@sha256:REPLACE_WITH_REVIEWED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là **trích đoạn minh họa**, không phải Pod manifest chạy độc lập. Khi workload identity phụ thuộc projected service account tokens, **không tự đặt `automountServiceAccountToken: false` nếu flow xác thực cần token**. Đánh giá runtime/sidecars/identity integration trước. Pod security context giúp giảm đặc quyền OS; nó không thay egress policy hay OAuth scope.

## 11. TLS/mTLS: xác thực peer nhưng vẫn phải xác thực đích đến

### 11.1. TLS baseline

Một outbound HTTPS client tin cậy cần:

- Hostname verification được bật.
- Trust anchors/CA store được quản lý và cập nhật.
- Protocol/cipher policy phù hợp security baseline của runtime và provider.
- Certificate chain, expiry, SNI và revocation strategy theo policy.
- Không tin mọi certificate chỉ để “fix lỗi SSL”.
- Không tắt hostname verification khi test xong rồi deploy production.
- Có kế hoạch rotate CA, server cert và client cert mà không làm gián đoạn dịch vụ.

**Certificate pinning** có thể cần trong một số môi trường kiểm soát chặt, nhưng pin nhầm leaf certificate hoặc khóa rotation có thể gây outage; nó không nên được bật tùy tiện thay vì truststore và hostname verification đúng chuẩn.

### 11.2. Phản mẫu cực kỳ nguy hiểm

```java
// Phản mẫu: không triển khai TrustManager bỏ qua kiểm tra chứng chỉ.
// Không đặt hostnameVerifier = (host, session) -> true.
// Không bật chế độ insecure TLS chỉ vì môi trường test bị thiếu CA.
```

Nếu certificate không hợp lệ:

1. Xác minh hostname/SNI thật.
2. Xác minh chain và CA của đối tác.
3. Kiểm tra system/container time và truststore.
4. Kiểm tra mTLS client certificate và TLS termination tại proxy.
5. Điều chỉnh truststore/CA rotation theo quy trình bảo mật.

Không chuyển HTTPS sang HTTP để né lỗi TLS.

### 11.3. mTLS: định danh client cũng cần quyền tối thiểu

Ở mTLS, cả client và server có thể xác thực bằng certificates. Client certificate nên:

- Định danh đúng workload/service, không dùng một certificate chung toàn cluster.
- Có hạn sử dụng ngắn vừa đủ và rotation tự động/được diễn tập.
- Chứa identity/subject/SAN được upstream kiểm tra theo policy.
- Được bảo vệ ở secret store/keystore và hạn chế quyền đọc private key.
- Không bị tái sử dụng giữa dev, staging và production.
- Được revocation/rotation khi compromise hoặc workload rời hệ thống.

mTLS chỉ chứng minh một **định danh**; upstream vẫn phải kiểm tra operation/resource authorization. “Có certificate” không có nghĩa được `payment.refund`.

### 11.4. Proxy TLS và trust boundary

Với HTTPS qua forward proxy, luồng thường gồm:

```text
Client ---CONNECT---> Egress proxy ---TCP---> Origin
Client <----------- TLS handshake with origin ----------> Origin
```

Nếu gateway TLS termination/inspection, trust boundary thay đổi: client có thể thấy certificate của gateway thay vì origin tùy kiến trúc. Điều này phải được phê duyệt, cấu hình CA đúng và có kiểm soát dữ liệu nhạy cảm. Không lặng lẽ cài CA tùy ý vào truststore chung rồi mở rộng tin cậy cho mọi origin.

## 12. JDK HttpClient: cấu hình proxy, redirect và timeout an toàn

### 12.1. Tạo client theo một outbound profile

Ví dụ dưới minh họa một JDK HttpClient được thiết kế cho **một nhóm destination được duyệt**:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(ProxySelector.of(
                new InetSocketAddress(
                        "egress-proxy.internal", 3128)))
        .build();

URI uri = ApprovedUriPolicy.requireApproved(
        URI.create("https://inventory.partner.example/v1/health"));

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Điểm cần hiểu:

- `followRedirects(NEVER)` ngăn JDK tự follow `Location` sang origin khác; business code có thể quyết định từ chối hoặc review từng hop.
- `ProxySelector.of(...)` cấu hình proxy cho client, nhưng policy mạng vẫn phải chặn **đường egress trực tiếp** từ workload.
- `ApprovedUriPolicy` kiểm tra destination ở application boundary; proxy/network phải kiểm tra destination thực.
- `connectTimeout` và `HttpRequest.timeout` bảo vệ thời gian theo semantics JDK; không thay deadline nhiều calls.
- JDK HttpClient mặc định sử dụng TLS/hostname verification cho HTTPS theo runtime policy; không thêm insecure SSLContext.
- `BodyHandlers.ofString()` buffer body; production cần cap response size và xử lý streaming có cleanup.

Client `HttpClient` được tạo một lần/reuse theo lifecycle, không tạo/đóng cho mỗi request. Tất cả code có thể tạo outbound HTTP requests (SDK, telemetry exporters, OAuth libraries) cũng phải được cấu hình egress đúng; một client an toàn không làm toàn bộ process an toàn.

### 12.2. Credential được gắn theo đúng service

```java
// Pseudocode của application auth service:
AccessToken token = tokenSource.forAudience(
        "inventory-api", "inventory.read");

HttpRequest secured = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .header("Authorization", "Bearer " + token.value())
        .GET()
        .build();
```

`AccessToken` và `tokenSource` là API do ứng dụng/identity library cung cấp. Không lấy token Payment thay cho Inventory hoặc serialize token vào logs. Client không tự follow redirect; nếu destination thay đổi, phải **tạo request mới sau policy kiểm tra** và lấy credential phù hợp destination đó, không copy nguyên `Authorization`.

### 12.3. Proxy auth không được trộn với origin auth

Với HTTP `407` từ forward proxy, có thể cần `Authenticator` riêng cho proxy theo runtime/API contract. Không tạo một authenticator trả cùng username/password cho mọi proxy và origin chưa biết. Credentials nên được scope theo realm/proxy và có test negative cases.

## 13. Spring RestClient: cố định baseUrl, kiểm tra request cuối và transport

### 13.1. RestClient có thể nhận absolute URI

`RestClient.builder().baseUrl(...)` hữu ích, nhưng không phải một security boundary tuyệt đối: lời gọi `uri(URI)` hoặc một URI tuyệt đối có thể chỉ định destination khác. Do đó:

- Tầng nghiệp vụ không nhận absolute URL từ caller.
- HTTP gateway có ownership riêng theo downstream.
- Interceptor kiểm tra URI cuối cùng sau khi request được dựng.
- Transport/proxy/network vẫn enforce route thực và redirects.

Ví dụ factory/interceptor:

```java
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import java.net.URI;

ClientHttpRequestFactory factory =
        buildApprovedRequestFactory(); // Transport cấu hình TLS/proxy/timeout.

RestClient inventory = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(factory)
        .requestInterceptor((request, body, execution) -> {
            URI destination =
                    ApprovedUriPolicy.requireApproved(request.getURI());
            // Không tự ý rewrite Host/Authorization.
            return execution.execute(request, body);
        })
        .build();

InventoryDto item = inventory.get()
        .uri("/v1/items/{sku}", "P-42")
        .retrieve()
        .body(InventoryDto.class);
```

`buildApprovedRequestFactory` là factory do hệ thống cung cấp, và `InventoryDto` là DTO ứng dụng. Nếu factory dùng Apache HttpClient 5, cấu hình proxy/connect/read/response/connection lease theo đúng HC5 version; nếu dùng JDK factory, kiểm tra proxy, redirect, timeout và TLS của JDK transport. Không đặt “một request interceptor” rồi tưởng có thể kiểm soát socket DNS sau khi URI đã qua validation.

### 13.2. Tách client theo quyền

Không dùng một RestClient toàn cục với:

```java
// Phản mẫu: một client có quyền rộng cho mọi downstream.
RestClient allPartners = RestClient.builder()
        .defaultHeader("Authorization", "Bearer super-admin-token")
        .build();
```

Thay vào đó, tạo các typed gateways như `InventoryReadGateway` và `PaymentCreateGateway`. Mỗi gateway có:

- Base URL/route policy cố định.
- Auth provider với audience/scope của đúng downstream.
- TLS/mTLS identity và proxy profile riêng khi cần.
- Timeout, retry, pooling và circuit breaker phù hợp.
- Error handling rõ ràng, không che HTTP `401/403` bằng retry vô hạn.

### 13.3. Lưu ý JDK, Apache HC5 và Simple request factory

`RestClient` là API facade: default behavior của TLS/proxy/pooling/redirect phụ thuộc `ClientHttpRequestFactory` thật. Trước khi đánh dấu an toàn, xác minh:

1. Factory nào đang được inject.
2. HTTP client/connection manager nào quản lý sockets.
3. Redirect có bật và có giới hạn cross-host không.
4. Proxy routing có buộc đi qua egress gateway không.
5. Hostname verification/mTLS/truststore được cấu hình ở đâu.
6. Timeouts, pool lease, response body cleanup và request URI encoding.

Một wrapper/annotation không sửa được transport chưa được cấu hình đúng.

## 14. Spring WebClient/Reactor Netty: bảo vệ URI và đường mạng

### 14.1. Filter kiểm tra URL trước HTTP exchange

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import java.time.Duration;

HttpClient nettyTransport = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(4));

WebClient inventoryWebClient = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(nettyTransport))
        .filter((request, next) -> {
            ApprovedUriPolicy.requireApproved(request.url());
            return next.exchange(request);
        })
        .build();
```

`WebClient` tạo HTTP exchange khi publisher được subscribe. Filter này kiểm tra request URI, nhưng:

- Không tự thiết lập HTTPS proxy; `HttpClient.create()` chỉ là minh họa transport và phải thêm proxy theo platform policy.
- `followRedirect(false)` cần được giữ nếu không có redirect policy an toàn.
- Không có network-level guarantee chống DNS rebinding.
- Phải cấu hình connect timeout, TLS/truststore và connection pool phù hợp.
- Cancellation/timeouts không chứng minh remote side effect chưa xảy ra.

### 14.2. Reactor context không thay token scoping

WebFlux thường truyền authentication/tracing context qua Reactor Context. Không lấy Bearer token từ một ThreadLocal không được propagation bảo đảm rồi gắn vào mọi request. Token acquisition phải dùng context/principal/tenant đúng, audience đúng, tránh trộn credentials giữa concurrent subscriptions.

### 14.3. Reactive body source và redirect/retry

Một request body streaming có thể chỉ được subscribe một lần. Tự động retry hoặc redirect 307/308 có thể khiến body cần phát lại. Nếu body không replayable, không thử lại hoặc follow redirect một cách mù quáng. Với POST tạo side effect, sử dụng idempotency key do server hỗ trợ và xác minh outcome unknown.

### 14.4. Không block event loop khi xác thực hoặc kiểm tra chính sách

Không gọi blocking DNS resolver, secret store client đồng bộ hoặc `Mono.block()` bên trong WebClient filter chạy trên Reactor Netty event-loop. Token lookup từ external IdP cần đi qua non-blocking client hoặc offload có giới hạn, có timeout và cache phù hợp.

Nếu phải dùng một blocking SDK, bọc rõ execution boundary và bảo vệ worker pool/bulkhead; không đánh đồng `subscribeOn(boundedElastic())` với việc HTTP SDK đã non-blocking.

## 15. Bảo vệ request, response và dữ liệu nhạy cảm ở outbound boundary

### 15.1. Least privilege không chỉ áp dụng cho token

Một HTTP request thường chứa nhiều dữ liệu hơn operation thật sự cần:

| Dữ liệu | Rủi ro khi gửi quá mức | Biện pháp |
| --- | --- | --- |
| `Authorization` | Token bị lộ/forward sang destination sai | Token per-audience, không follow redirect tự do |
| `Cookie` | Session cookie rò qua subdomain hoặc proxy | Không dùng cookie jar chung cho nhiều partners |
| `Proxy-Authorization` | Lộ proxy credentials | Scope theo proxy; không gắn vào origin headers |
| `X-Api-Key` | API key có thể cấp quyền rộng | Per-partner key, rotation, redaction |
| `X-Forwarded-For` hoặc client IP | Lộ thông tin network/identity | Chỉ gửi nếu hợp đồng yêu cầu |
| Raw user/customer IDs | Lộ dữ liệu cá nhân | Pseudonymize/minimize, tuân thủ hợp đồng |
| Error body | Có thể chứa credential hoặc dữ liệu từ provider | Limit size, sanitize trước logs |
| Query string | Có thể chứa token/secret; lộ vào URLs/logs/traces | Đưa credential vào header chuẩn, không query |
| Tracing baggage | Có thể vô tình mang PII và lan qua nhiều services | Allowlist key/value, TTL/cardinality limits |

Outbound gateway nên xác định **schema dữ liệu tối thiểu** mỗi operation được phép gửi. HTTPS không thay data minimization.

### 15.2. Request signing và canonicalization

Một số đối tác yêu cầu ký HMAC của method, path, query, headers và body. Khi đó phải:

1. Dùng đúng canonical representation theo tài liệu đối tác.
2. Encode URI một cách nhất quán trước khi ký.
3. Không tự động đổi host/path/query qua redirect sau khi ký.
4. Quản lý key trong secret store; không log raw canonical string nếu chứa dữ liệu nhạy cảm.
5. Sử dụng timestamp/nonce trong replay window đúng contract.
6. Giữ idempotency key nếu retry cùng logical operation, dù cần tạo signature mới vì timestamp đã đổi.

Không dùng chữ ký yêu cầu để suy luận request được phép kết nối bất kỳ host nào. **Signature verifies message integrity/identity theo hợp đồng; egress policy xác định đích nào được phép.**

### 15.3. Giới hạn size, time và concurrency

Một origin được duyệt vẫn có thể phản hồi bằng body quá lớn, stream vô tận hoặc lỗi 500 với payload bất thường. Để bảo vệ caller:

- Connect/read/response/call timeout được cấu hình theo transport.
- Có deadline tổng xuyên token refresh, proxy, retries và body consumption.
- Response body và error body bị giới hạn số bytes.
- JSON/XML/other decoders có limits phù hợp (depth, number size, stream lifetime).
- Connection pools và per-route concurrency được giới hạn.
- Bulkhead/circuit breaker/retry policy không retry auth/config errors.
- Response streams phải đóng/cleanup trên complete/error/cancel.

Giới hạn tài nguyên là một phần của **least privilege vận hành**: một downstream không nên có quyền chiếm toàn bộ threads/connections của ứng dụng.

### 15.4. Bảo vệ telemetry

Traces/logs thường ghi đầy đủ outbound URL; query params đôi khi có API keys hoặc định danh nhạy cảm. Một cấu hình quan sát an toàn:

```json
{
  "operation": "inventory.read",
  "target_alias": "inventory-partner",
  "http_method": "GET",
  "http_status": 200,
  "elapsed_ms": 74,
  "egress_policy": "allowed",
  "credential_audience": "inventory-api",
  "tls_peer_verified": true,
  "retry_attempt": 1
}
```

Không lưu giá trị raw bearer token, password, key, signed URL, secret query hoặc response body vào log. Nếu `target_alias` dùng làm metric label, nó nên là tập tên cố định/low-cardinality, không phải tenant-supplied hostname bất kỳ.

## 16. Kiểm thử policy tại application boundary

### 16.1. Unit test hostname/scheme/port/userinfo

Mục tiêu đầu tiên là chứng minh các URL không được duyệt bị **từ chối trước HTTP exchange**. Dùng JUnit 5 với `ApprovedUriPolicy` đã định nghĩa.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.util.List;
import org.junit.jupiter.api.Test;

class ApprovedUriPolicyTest {

    @Test
    void acceptsOnlyExactApprovedHttpsOrigin() {
        URI approved = URI.create(
                "https://inventory.partner.example/v1/items/P-42");
        assertEquals(approved,
                ApprovedUriPolicy.requireApproved(approved));

        URI upperCaseHost = URI.create(
                "https://INVENTORY.PARTNER.EXAMPLE:443/v1/items");
        assertDoesNotThrow(() ->
                ApprovedUriPolicy.requireApproved(upperCaseHost));
    }

    @Test
    void rejectsUnapprovedSchemeHostAndAuthority() {
        List<String> forbidden = List.of(
                "http://inventory.partner.example/v1/items",
                "https://inventory.partner.example.evil.test/x",
                "https://user:pass@inventory.partner.example/x",
                "https://inventory.partner.example:8443/x",
                "https://inventory.partner.example/x#fragment",
                "https://127.0.0.1/v1/items",
                "https://[::1]/v1/items",
                "file:///etc/passwd",
                "https://metadata.invalid.example/x");

        for (String raw : forbidden) {
            assertThrows(SecurityException.class,
                    () -> ApprovedUriPolicy.requireApproved(
                            URI.create(raw)),
                    "Unexpected allow: " + raw);
        }
    }
}
```

Test này chỉ kiểm tra **URI shape và allowlist chính xác**. Nó không chứng minh IP thật mà socket kết nối tới, proxy rules hoặc redirect behavior. Muốn kiểm tra các phần đó, cần tests ở lớp transport/egress.

### 16.2. Negative cases cần có

| Input | Kỳ vọng | Vì sao |
| --- | --- | --- |
| Approved HTTPS host đúng nguyên vẹn | Allow | Đúng service |
| `http://inventory.partner.example` | Deny | Scheme downgrade |
| `inventory.partner.example.evil.test` | Deny | Suffix attack |
| `user:pass@inventory.partner.example` | Deny | URL userinfo không cần |
| `inventory.partner.example:8443` | Deny nếu port không approved | Cổng lạ |
| IPv4/IPv6 literal | Deny nếu không thuộc policy | Tránh route nội bộ tùy ý |
| `#fragment` | Deny theo mẫu guard | Fragment không cần cho outbound HTTP |
| Unicode/punycode hostname | Normalize và chỉ allow nếu chính xác | Tránh nhầm identity |
| Malformed URI | Deny | Parser xử lý fail closed |
| Whitelisted URL trả redirect khác host | Deny/no automatic follow | Đích tiếp theo chưa được duyệt |
| Hostname approved nhưng DNS resolves private IP | Egress gateway deny nếu policy cấm | Ngăn DNS rebinding |
| Proxy trả 407 | Proxy-auth error, không gửi origin token | Credential isolation |

Test những case URL “gần giống” hostname đặc biệt quan trọng. Không dùng phép kiểm tra suffix lỏng lẻo hoặc danh sách đen regex rồi tin rằng đủ.

### 16.3. Test redirect không được tự follow trong JDK HttpClient

Ví dụ hoàn chỉnh dùng `com.sun.net.httpserver.HttpServer` cục bộ để kiểm chứng **transport followRedirects(NEVER)**. Test này cố ý dùng loopback vì server mock; nó **không đi qua production target allowlist**.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class NoRedirectTransportTest {

    @Test
    void stopsAtFirstRedirect() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger targetHits = new AtomicInteger();

        server.createContext("/start", exchange -> {
            try {
                exchange.getResponseHeaders()
                        .add("Location", "/target");
                exchange.sendResponseHeaders(302, -1);
            } finally {
                exchange.close();
            }
        });
        server.createContext("/target", exchange -> {
            try {
                targetHits.incrementAndGet();
                exchange.sendResponseHeaders(204, -1);
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .connectTimeout(Duration.ofSeconds(1))
                    .build();

            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/start");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(302, response.statusCode());
            assertEquals(0, targetHits.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Kết quả mong đợi là HTTP 302 được trả về cho caller, còn đường dẫn `/target` chưa bị gọi. Đây là test transport redirect setting, **không** chứng minh proxy/firewall đã ngăn một redirect cross-origin nếu một HTTP SDK khác tự follow.

### 16.4. Kiểm tra token không rò sang origin khác

Một test tích hợp có thể chạy hai MockWebServers (approved và unapproved) trong môi trường cục bộ:

1. Server A nhận request có token giả, trả `302 Location` tới server B.
2. HTTP client được cấu hình không tự follow redirect.
3. Xác minh B nhận **0 request**.
4. Nếu ứng dụng có cơ chế manual redirect, chỉ follow khi B qua policy approval và **không copy token A**.
5. Lặp lại với `307` và body có side effect để xác minh method/body không được phát lại ngoài ý muốn.

Chỉ dùng token giả. Không dùng credential thực hoặc public Internet trong bài kiểm thử. Nếu muốn dùng hostname approved nhưng route tới loopback trong integration test, dùng **test-specific destination policy/proxy fixture**, không chỉnh production allowlist để cấp quyền cho localhost.

## 17. Kiểm thử egress thực tại cluster/proxy

Unit test chỉ biết application code đã ra quyết định. Một security regression test cần chứng minh **network policy đang thực thi**:

```mermaid
flowchart LR
    A["Test pod mang service account order-service"] --> B["Approved Inventory mock"]
    A --> C["Denied test endpoint"]
    A --> D["Configured egress gateway"]
    B --> E["Allowed + authenticated"]
    C --> F["Network connection denied"]
    D --> G["Allowed destinations only"]
```

### 17.1. Kiểm thử bằng một test namespace cô lập

Chuẩn bị môi trường không chứa production secrets:

- Một pod test dùng **cùng labels/service account/network policies** như OrderService.
- Một HTTP mock service được allow theo intended Inventory rule.
- Một HTTP mock service khác trong test cluster **không** nằm trong allowlist.
- Một DNS resolver/proxy test fixture có log decisions.

Kỳ vọng:

| Probe | Expected |
| --- | --- |
| OrderService → approved Inventory pod:8443 | Connect được nếu target và ingress policy đúng |
| OrderService → test-denied pod:8443 | Connect bị deny |
| OrderService → arbitrary external hostname | Deny nếu không qua approved gateway |
| OrderService → approved proxy | Allow và proxy tự enforce destination policy |
| OrderService → direct public IP bypassing proxy | Deny |
| OrderService → DNS service được duyệt | Resolve được |
| OrderService → resolver chưa duyệt | Deny nếu policy yêu cầu |
| OrderService → internal test admin endpoint | Deny nếu không explicitly approved |
| Change pod label/source service account | Policy phản ánh đúng source identity |
| Change Inventory namespace/port | Deny nếu không thuộc approved rule |

Không probe địa chỉ metadata thật hoặc hệ thống quản trị production để “chứng minh policy” khi chưa có phép. Dùng **dedicated negative-test endpoints** được cấp quyền trong một test cluster.

### 17.2. Kịch bản DNS rebinding với fixture có kiểm soát

Một test thiết kế đúng có thể:

1. Dùng domain chỉ dành cho test và resolver tùy chỉnh.
2. Trả IP của approved mock ở truy vấn đầu.
3. Trả IP của **denied test endpoint** ở truy vấn sau.
4. Khi transport/proxy connect, policy phải đánh giá địa chỉ thực theo rules.
5. Xác minh denied endpoint không nhận request.

Không chỉ assert rằng validator Java đã resolve đúng lần đầu. Cần kiểm tra router/proxy/connector thực tế có chống check-to-use gap không. DNS TTL, CNI FQDN cache và proxy resolving cần được test theo phiên bản triển khai.

### 17.3. NetworkPolicy không phải test được bằng pod manifest đơn lẻ

Kubernetes NetworkPolicy có tính additive và phụ thuộc CNI. Một unit test YAML parser không chứng minh:

- Plugin mạng đang enforce policy.
- Tất cả policies chọn pod có quyền hợp nhất đúng.
- Service NAT, DNS và node-local routes có hành vi được kỳ vọng.
- Sidecars/hostNetwork/privileged pods không tạo đường bypass.
- Traffic tới proxy và traffic direct được phân biệt đúng.

Vì vậy, **policy-as-code validation + integration tests trên cluster thật tương đương production** đều cần thiết.

## 18. Kiểm thử sau dependency upgrade: ma trận regression bảo mật

Khi nâng JDK, Apache HC5, OkHttp, Reactor Netty hoặc Spring, chạy lại ma trận:

| Ca thử | Cách giả lập | Kỳ vọng |
| --- | --- | --- |
| Valid TLS | CA và hostname hợp lệ | Thành công |
| Untrusted CA | Self-signed test cert chưa được trust | Handshake fail |
| Hostname mismatch | Test certificate không match host | Handshake fail |
| mTLS sai identity | Client cert không đủ quyền | Upstream/gateway reject |
| Certificate rotation | Trust old/new theo lịch phê duyệt | Không outage ngoài dự kiến |
| Redirect cross-host | 302/307 sang host chưa duyệt | No auto-follow, không lộ token |
| Redirect HTTPS→HTTP | Origin trả Location plaintext | Deny |
| Proxy 407 | Proxy yêu cầu auth | Không dùng origin Bearer token |
| Auth 401 | Token hết hạn | Refresh có giới hạn, đúng audience |
| Auth 403 | Scope không đủ | Không retry vô hạn |
| Rate limit 429 | Retry-After | Chờ đúng, không phá deadline |
| Connection pool contention | Giữ connections tới max | Lease timeout/bulkhead đúng |
| Slow response | Delayed headers/body | Response/deadline timeout đúng |
| Large error payload | Origin trả body rất lớn | Error-body cap/redaction |
| DNS resolves denied test IP | Resolver fixture | Gateway/network chặn |
| Direct bypass attempt | Test pod mở socket không qua proxy | Deny |
| Response body cancellation | Client hủy giữa stream | Resource cleanup |
| POST outcome unknown | Mock server commit rồi reset | Không retry mù, cùng idempotency key |
| Unsupported TLS version | Mock server không khớp baseline | Fail closed, không downgrade tự động |

### 18.1. Phân biệt lỗi cấu hình sau upgrade với lỗi upstream

Một client upgrade có thể đột nhiên trả:

- TLS certificate verification failure vì truststore/CA thay đổi.
- Proxy 407 vì `Authenticator` mới hoặc cấu hình forwarding khác.
- HTTP 404 vì base URL/URI encoding thay đổi.
- Timeout vì defaults pool/connection negotiation đổi.
- 401 vì token audience/scopes không đúng hoặc headers bị thay.

Không giải quyết bằng cách tắt TLS verification, mở rộng egress `0.0.0.0/0` hoặc gắn token admin cho mọi requests. Đầu tiên hãy kiểm tra regression trên transport, cấu hình và policy.

### 18.2. Canary cần theo dõi cả availability lẫn security

Các tín hiệu rollout:

- HTTP client error rate và latency p95/p99 theo downstream.
- TLS handshake failures, certificate expiry và proxy failures.
- Egress allowed/denied counts, destinations mới xuất hiện.
- 401/403/407, rate limits và retry amplification.
- Connection pools, pending lease, request cancellation và memory buffers.
- SBOM và resolved dependency versions thực tế của image canary.
- Định lượng số secrets được mount/cấp cho pod mới.

Một rollout có HTTP 200 tăng nhưng unexpected egress cũng tăng **không thể được xem là thành công về bảo mật**.

## 19. Xử lý sự cố outbound và supply chain

### 19.1. Khi xuất hiện một CVE có liên quan HTTP client

Quy trình gợi ý:

1. **Xác minh:** affected versions và fixed versions từ nguồn uy tín/vendor advisory; tránh suy đoán chỉ từ tên CVE.
2. **Xác định reachability:** thư viện có nằm trong runtime image và đường dữ liệu không tin cậy không?
3. **Đánh giá exposure:** đích Internet, proxy, parsing, mTLS/CA, tenant data, egress breadth.
4. **Giảm thiểu ngay:** hạn chế destination/protocol, giảm feature exposure, block malicious response source khi phù hợp.
5. **Vá:** update BOM/dependency/JDK/container image, ký và scan artifact.
6. **Kiểm thử:** run compatibility/security suite ở mục 18.
7. **Triển khai:** canary, theo dõi, rollback nếu có regression.
8. **Ghi nhận:** evidence phiên bản deployed, owner, change/ticket và kết quả test.

Nếu lỗ hổng liên quan supply-chain compromise hoặc secrets lộ, có thể cần rotate credentials và forensic review; chỉ rollback package không đảm bảo thu hồi quyền đã bị sử dụng.

### 19.2. Khi phát hiện outbound tới destination lạ

```mermaid
flowchart TD
    A["Unexpected egress detected"] --> B{"Có vượt allowlist không?"}
    B -- "No, allow rule rộng" --> C["Thu hẹp policy/owner review"]
    B -- "Yes" --> D["Contain source workload"]
    C --> E["Audit app/SDK/proxy route"]
    D --> E
    E --> F["Inspect deployment image/SBOM/config/redirects"]
    F --> G{"Credential có nguy cơ lộ?"}
    G -- "Yes" --> H["Rotate/revoke, investigate"]
    G -- "No" --> I["Fix, regression test"]
    H --> I
    I --> J["Rollout + monitor"]
```

Không log raw token để “điều tra nhanh”. Giữ các thông tin cần thiết như source workload, approved alias, destination, port, policy decision, response status và request trace ID theo chính sách privacy.

### 19.3. Khi emergency egress allow được yêu cầu

Một yêu cầu mở Internet egress tạm thời để sửa outage cần:

- Owner của workflow và người phê duyệt security/network.
- Mô tả destination, port, protocol và TTL của exception.
- Dữ liệu/credential có thể đi qua kết nối.
- Alternative ít quyền hơn (proxy allow một domain, private endpoint, service-specific policy).
- Kế hoạch verify và tự động expire/review.
- Audit việc mở rộng quyền và đóng exception sau sự cố.

Không dùng `0.0.0.0/0` hoặc `::/0` dài hạn chỉ vì vendor thay IP thường xuyên; khi cần FQDN policy hãy giải quyết tại gateway/proxy hoặc CNI có khả năng tương ứng.

## 20. Bài tập tình huống và đáp án

### Bài A — Đã cập nhật spring-web nhưng scanner vẫn báo Netty

Ứng dụng dùng WebClient, bản vá Spring đã cập nhật nhưng runtime vẫn chứa một Netty module cũ do monitoring SDK transitive.

**Định hướng:** Xem resolved runtime dependency tree và dependency constraints/BOM. Cập nhật bộ thư viện tương thích, không chỉ một artifact. Tạo SBOM mới từ artifact triển khai và chạy lại SCA/contract tests.

### Bài B — URL đã qua allowlist mà vẫn kết nối IP private

Validator chấp nhận hostname đã duyệt. DNS record thay đổi giữa lần kiểm tra và lúc HTTP client connect; request đi tới private test endpoint.

**Định hướng:** Đây là DNS rebinding/TOCTOU. App hostname validation không đủ. Enforce IP/destination policy ở egress gateway hoặc transport route gắn với resolution thực; deny private destinations trừ khi được approve. Test với resolver fixture.

### Bài C — NetworkPolicy default deny nhưng pod vẫn ra Internet

Đã thêm default-deny policy, nhưng pod vẫn gọi public API thành công.

**Định hướng:** Xem CNI enforcement, toàn bộ policies được hợp cho pod, labels/podSelector, hostNetwork/sidecars, namespace và node-local routing. Một allow rule khác có thể mở egress rộng. Đừng suy policy hoạt động chỉ vì YAML đã apply.

### Bài D — Một Service account có quyền đọc mọi Secrets

OrderService chỉ cần token để gọi Inventory, nhưng Kubernetes service account có cluster-wide Secrets read.

**Định hướng:** Thu hẹp RBAC, cân nhắc workload identity, hạn chế secret mount và automount token. Đồng thời thu hẹp OAuth scopes/audience và egress. NetworkPolicy không thay RBAC.

### Bài E — HTTPS hợp lệ nhưng token bị gửi sang host khác

Client gọi Inventory hợp lệ. Inventory trả 302 redirect sang domain lạ; SDK tự follow và giữ custom Authorization header.

**Định hướng:** Tắt auto redirect hoặc validate mỗi hop; không copy credentials cross-origin. Thêm integration test hai servers kiểm tra host B nhận 0 request/token. Bổ sung proxy/network deny để chặn đường bypass.

### Bài F — App có SCA PASS nhưng trust-all SSL

Không có CVE đã biết, nhưng app dùng TrustManager chấp nhận mọi certificate để tránh lỗi CA staging.

**Định hướng:** Đây là lỗ hổng cấu hình, không được phát hiện chỉ bằng dependency version scanning. Dùng CA/truststore hợp lệ và hostname verification; viết negative test untrusted certificate/hostname mismatch.

### Bài G — Provider dùng CDN, IP liên tục đổi

Team muốn cho phép toàn bộ `0.0.0.0/0:443` vì IP của provider thay đổi theo thời gian.

**Định hướng:** CIDR rộng làm mất least privilege. Dùng egress gateway/proxy theo approved FQDN hoặc CNI FQDN policy đã được kiểm thử; ràng buộc route, DNS, TLS identity và chặn direct bypass. Kiểm tra CDN/shared-IP caveats.

### Bài H — Authorization 401 bị hiểu là lỗi proxy

Client nhận `401` từ origin vì token hết hạn nhưng code đổi proxy password liên tục.

**Định hướng:** `401/WWW-Authenticate` là origin authentication; `407/Proxy-Authenticate` là proxy authentication. Cần phân loại đúng, refresh origin token hữu hạn theo audience, không loop hoặc log credentials.

### Bài I — Sau upgrade request chậm và pool tăng

Một minor upgrade của HTTP transport đổi handling response streaming. Memory, pool pending và response time tăng.

**Định hướng:** Kiểm tra factory/connector thực, body consumption/close, response error mapping, redirect/retry defaults, connection manager lifecycle. So sánh canary với baseline; không chỉ tăng timeout/pool vô hạn.

### Bài J — Một webhook sender dùng token thanh toán

Webhook sender gửi HTTP POST tới URL do tenant đăng ký và gắn Bearer token Payment API vì dùng client cấu hình chung.

**Định hướng:** Nguy cơ lộ credential nghiêm trọng. Tách typed clients/credential stores, không gắn Payment token cho webhook; xác thực webhook bằng signature/credential riêng, dùng dynamic-egress sandbox/gateway và approval policy.

### Bài K — Bản vá thư viện có rollback, nhưng credential có thể đã lộ

Một release dùng dependency không tin cậy bị phát hiện và được rollback. Nhóm nghĩ không cần làm gì khác.

**Định hướng:** Rollback không thu hồi API key đã lộ. Xác định exposure, rotate/revoke credentials, audit access, quan sát egress và rebuild artifacts từ nguồn tin cậy; document incident evidence.

### Bài L — Cần bật private outbound tới nội bộ

InventoryService chạy trong cluster, nên policy chặn mọi private IP khiến OrderService không gọi được.

**Định hướng:** Không áp quy tắc “mọi private IP đều nguy hiểm” một cách máy móc. Cho phép **đúng nội bộ service/pod/port được duyệt**, chặn những private endpoints khác. Sự phân biệt nằm ở danh tính nguồn/đích và rule cụ thể, không phải public/private đơn thuần.

## 21. Checklist triển khai và review bảo mật outbound

### Supply chain và cập nhật

- [ ] Có inventory của JDK distribution, HTTP clients, TLS provider, Spring, Netty và codec.
- [ ] Theo dõi **resolved runtime dependencies**, không chỉ khai báo trực tiếp.
- [ ] Dùng BOM/constraint/dependency locking có review để build tái lập.
- [ ] Có SBOM của artifact/container thực triển khai.
- [ ] Có SCA/image scan trong pipeline và quy trình triage CVE theo exploitability/reachability.
- [ ] Có owner, deadline và compensating controls cho security exceptions.
- [ ] Cập nhật CA/truststore/base image/JDK, không chỉ Java libraries.
- [ ] Canary và regression tests cho TLS, proxy, redirects, URI encoding, auth, timeout, retry và stream cleanup.
- [ ] Có rollback và kế hoạch rotate credential nếu sự cố supply-chain gây lộ secrets.

### Egress policy

- [ ] Workload không có open Internet egress mặc định.
- [ ] Mỗi destination/port/protocol có mục đích và owner rõ.
- [ ] Native Kubernetes NetworkPolicy được enforce bởi CNI thực tế.
- [ ] Đã review toàn bộ policies additive chọn cùng pod.
- [ ] Có DNS allow phù hợp cluster topology mà không vô tình mở quá rộng.
- [ ] Không tự dùng FQDN dưới `ipBlock` và coi đó là Kubernetes NetworkPolicy chuẩn.
- [ ] Proxy/gateway kiểm soát hostname, DNS/IP route, ports và `CONNECT`.
- [ ] Direct socket bypass từ app tới Internet bị chặn nếu bắt buộc qua proxy.
- [ ] Rule allow nội bộ chỉ cấp đúng approved service; không cấm mọi private destination một cách mù quáng.
- [ ] Có test positive và negative tại network boundary, không chỉ review YAML.

### SSRF và URI

- [ ] Tầng nghiệp vụ dùng service/operation ID, không nhận arbitrary absolute URL cho requests thường.
- [ ] Nếu có dynamic webhook URLs, có registration approval và dedicated constrained egress.
- [ ] URI guard dùng parser chuẩn, exact hostname match, HTTPS-only, approved ports.
- [ ] Reject userinfo, fragment, malformed URL, scheme/authority lạ theo policy.
- [ ] Automatic redirects đã được tắt hoặc policy kiểm tra lại mỗi hop.
- [ ] Không forward Authorization/Cookie/proxy credentials cross-origin.
- [ ] DNS rebinding được giải quyết tại route/connect enforcement, không chỉ bằng pre-connect lookup.
- [ ] Đã test IPv4/IPv6, punycode/Unicode, suffix tricks và approved-host→denied-IP resolution.

### Identity, TLS và quyền tối thiểu

- [ ] Tách client/token/certificate theo downstream và operation.
- [ ] Token có audience và scope tối thiểu; không forward inbound token không được ủy quyền.
- [ ] Upstream kiểm tra resource/tenant-level authorization ngoài scope chung.
- [ ] Phân biệt 401 origin, 403 authorization và 407 proxy authentication.
- [ ] Không hardcode tokens/API keys hoặc log secrets.
- [ ] Secrets được giới hạn quyền đọc, rotate và revoke được.
- [ ] TLS hostname verification và trust chain luôn được bật.
- [ ] Không dùng TrustManager chấp nhận mọi cert hoặc hostname verifier bỏ qua lỗi.
- [ ] mTLS certificates có danh tính, TTL, rotation và private-key protection phù hợp.
- [ ] Kubernetes RBAC/pod privileges và automount service account tokens được giới hạn.

### Vận hành và kiểm thử

- [ ] Timeout, retries, bulkhead và pool limits phù hợp SLA, không tạo retry storm.
- [ ] Response body/error body/stream đều có size limits và cleanup.
- [ ] Metrics phân biệt egress denies, proxy errors, origin errors và client timeouts.
- [ ] Có alert cho unusual destinations, certificate expiry và outbound policy violations.
- [ ] Không dùng full URL/PII/token làm metric tags hoặc log.
- [ ] Có incident runbook cho compromised dependency, leaked secret và unexpected egress.
- [ ] Không mở quyền egress rộng vô thời hạn để xử lý lỗi tạm thời.
- [ ] Test môi trường tương đương production xác minh policy được enforce.

## 22. Bài thực hành tổng hợp: rà soát một outbound Inventory client

Một hệ thống có các đặc điểm:

```text
Service: OrderService (Java/Spring)
Outbound:
  - Inventory read: HTTPS + OAuth token
  - Payment create: HTTPS + riêng client credential
  - Identity provider: token acquisition
Platform:
  - Kubernetes, HTTP egress proxy, NetworkPolicy
Symptoms:
  - One HTTP dependency recently flagged vulnerable
  - Redirects enabled by default on one transport
  - Pod can connect to arbitrary external destinations
  - Shared token injected as default Authorization header
```

### 22.1. Yêu cầu thiết kế

Thiết kế lại với các bước:

1. Liệt kê actual runtime dependency tree và xác định fixed versions tương thích; cập nhật SBOM.
2. Tách Inventory/Payment/Identity clients, base URL cố định, credential per audience và timeout/pool.
3. Chặn auto-redirect hoặc revalidate each hop; kiểm tra token forwarding.
4. Cấu hình default-deny egress, allow DNS và approved services/proxy; chặn bypass.
5. Test URL policy negative cases, DNS-to-denied-test-IP, proxy 407, TLS negative cases và redirects.
6. Canary rollout với metric errors, p99, egress decisions, unexpected destinations và token scope.
7. Document rollback, credential rotation và security exception process.

### 22.2. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng chấp nhận |
| --- | --- |
| Library được cập nhật | Resolved dependency tree, SBOM, scan report không còn finding chưa triage |
| Egress tối thiểu | Network tests allow approved / deny test destinations và direct bypass |
| Không SSRF qua URL injection | Unit URI guard + egress-gateway/DNS test |
| Redirect an toàn | Cross-host redirect không gửi credential và không tự phát request |
| TLS hợp lệ | Untrusted CA/hostname mismatch test fail closed; valid mTLS pass |
| Scope tách biệt | Inventory token không gọi được Payment API; Payment key không dùng cho webhook |
| Vận hành bền vững | Timers/pool/stream cleanup, dashboard, alerts và canary rollback |

### 22.3. Những câu hỏi cuối cùng để tự kiểm tra

- Nếu approved hostname trả DNS record thuộc private test network, **lớp nào chặn request tại thời điểm connect**?
- Nếu một SDK tự bật redirect, **bạn có test rằng token không bị gửi sang host khác**?
- Nếu scanner báo CVE ở dependency bắc cầu, **bản JAR/container thực đang chạy có đúng version được vá**?
- Nếu một service account bị lộ, **nó có thể đọc những secrets và gọi những APIs nào**?
- Nếu proxy bắt buộc nhưng một thư viện mở direct socket, **NetworkPolicy/firewall có chặn không**?
- Nếu rollback release, **credential đã lộ có được rotate/revoke chưa**?

**Kết luận:** HTTP client đáng tin cậy không chỉ cần timeout và retry đúng. Ba trụ cột bảo mật outbound là **cập nhật thư viện và runtime có kiểm chứng**, **egress mặc định từ chối với đích đến được phê duyệt**, và **quyền tối thiểu cho từng workload/credential/operation**. Ứng dụng phải chống URI/redirect misuse; transport phải xác thực TLS và bảo vệ tài nguyên; proxy và network policy phải ngăn kết nối ngoài allowlist — kể cả khi code bị lỗi. Kiểm chứng bằng cả dependency tree/SBOM, unit tests, cluster/network tests và canary telemetry; không coi một lớp kiểm soát đơn lẻ là bằng chứng bảo mật hoàn chỉnh.
