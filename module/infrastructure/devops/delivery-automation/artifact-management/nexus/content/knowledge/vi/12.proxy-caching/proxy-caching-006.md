# Kiểm tra tự động chặn upstream và trạng thái kết nối trong Sonatype Nexus Repository

## Mục tiêu bài học

Một Maven build có thể tải được thư viện đã từng dùng nhưng thất bại khi cần phiên bản mới. Một lệnh `npm install` có thể gặp lỗi dù giao diện **Sonatype Nexus Repository** vẫn mở bình thường. Một Docker proxy có thể trả image đã cache nhưng không kéo được image chưa từng yêu cầu. Những hiện tượng này có thể xảy ra khi **proxy repository vẫn online với client nhưng kết nối tới upstream bị Nexus tạm chặn tự động**.

Bài thuộc chương **Proxy và cache** giải thích cơ chế **auto-blocking**, cách đọc **trạng thái remote**, phân biệt lỗi remote với cache/negative cache, và cách kiểm tra phục hồi mà không vô tình làm gián đoạn CI/CD.

Sau khi học, bạn có thể:

1. Giải thích vì sao Nexus tự động chặn kết nối tới một upstream không phản hồi và điều gì xảy ra với artifact đã cache.
2. Phân biệt các trạng thái `Online - Remote Available`, `Online - Remote Auto Blocked and Unavailable`, `Online - Remote Manually Blocked`, `Online - Remote Unavailable` và `Offline - Repository Offline`.
3. Phân biệt **auto-blocking** với **cấu hình Blocked thủ công**, với **negative cache 404**, và với **metadata/component cache TTL**.
4. Kiểm tra từ giao diện quản trị, log Nexus và đường mạng **Nexus → upstream**, thay vì chỉ kiểm tra Internet trên máy developer.
5. Tạo bài thử an toàn chứng minh cache hit vẫn có thể hoạt động khi upstream lỗi, còn cache miss chịu ảnh hưởng.
6. Đánh giá timeout, retry, HTTP proxy doanh nghiệp, DNS, TLS/truststore và authentication trước khi sửa cấu hình.
7. Xây dựng runbook theo dõi, cô lập nguyên nhân, khôi phục và kiểm thử lại Maven, npm, Docker trong CI/CD.

> **Phạm vi phiên bản:** Nội dung tham chiếu mô hình Nexus Repository 3 và tài liệu Sonatype được công bố vào thời điểm biên soạn. Tên trường UI, trạng thái, timer, mặc định timeout và API có thể thay đổi theo phiên bản/edition. Cần đối chiếu đúng bản sản phẩm đang vận hành, nhất là trước khi thay đổi cấu hình production.

## 1. Proxy cache hoạt động ra sao?

**Proxy repository** là một repository Nexus được cấu hình với **Remote Storage URL** trỏ tới upstream phù hợp định dạng, ví dụ:

- Maven proxy đến `https://repo.maven.apache.org/maven2/`.
- npm proxy đến `https://registry.npmjs.org/`.
- Docker proxy đến registry upstream được tổ chức cho phép và cấu hình tương thích.

Client tải thông qua Nexus, thường qua **group** chứa proxy hoặc endpoint proxy trực tiếp. Khi artifact chưa có trong cache và chính sách cho phép, Nexus liên hệ upstream để lấy nội dung/metadata. Khi đã có dữ liệu local hợp lệ, Nexus có thể trả từ cache mà không cần tải lại byte.

~~~mermaid
flowchart LR
    CI["Developer / Maven / npm / Docker / CI"]
    G["Nexus group đọc"]
    H["Hosted nội bộ"]
    P["Nexus proxy"]
    C["Cache blob + metadata"]
    U["Upstream remote repository"]

    CI --> G
    G --> H
    G --> P
    P <--> C
    P -->|"Chỉ khi cần và remote được phép"| U
~~~

**Lợi ích:** giảm lượt truy cập upstream, chuẩn hóa endpoint, tận dụng cache cho nhiều runner và áp dụng quyền/quy trình vận hành chung. **Giới hạn:** Nexus proxy không tự sao chép toàn bộ Internet hoặc mọi phiên bản từ upstream. Dữ liệu chưa cache vẫn phụ thuộc remote.

### 1.1. Ba trường hợp của một yêu cầu

| Tình huống | Nexus có thể xử lý như thế nào? | Phụ thuộc upstream? |
| --- | --- | --- |
| Asset đã cache và còn có thể phục vụ | Trả từ blob/metadata local theo chính sách | Không nhất thiết phải truy vấn ngay |
| Asset chưa cache | Cần tìm hoặc tải từ upstream nếu remote khả dụng | Thường có |
| Metadata cũ cần làm mới | Có thể cần kiểm tra remote theo TTL/định dạng | Tùy nội dung và cấu hình |

Trường hợp “đã cache” không phải bảo đảm mọi client request luôn thành công khi remote bị chặn. Metadata mới, quyền, trạng thái datastore/blob, cache age và cách thực thi từng định dạng còn tác động đến kết quả.

### 1.2. Group không loại bỏ nhu cầu kiểm tra từng proxy

Một Maven group có thể chứa `maven-releases` (hosted) và `maven-central` (proxy). Nếu upstream Central chậm, hosted vẫn có thể phục vụ thư viện nội bộ, trong khi dependency mới từ Central không tải được.

Trong group nhiều thành viên, một proxy upstream chậm có thể khiến các request chờ đợi và gây áp lực lên tài nguyên Nexus. Cơ chế tự động chặn giúp hạn chế tác động dây chuyền này.

## 2. Auto-blocking là gì và vì sao tồn tại?

Khi **Auto Blocking Enabled** được bật cho một proxy, Nexus có thể **tạm ngừng gửi yêu cầu nội dung ra remote** sau khi xác định remote không phản hồi hoặc không thể truy cập theo logic kiểm tra sức khỏe/timeout. Trong trạng thái bị chặn:

- Nexus **vẫn có thể phục vụ nội dung đã cache** nếu dữ liệu và chính sách cho phép.
- Nexus không tiếp tục cố tìm package chưa có ở remote trên mỗi request client.
- Nexus định kỳ kiểm tra lại sức khỏe remote và **tự bỏ chặn khi kết nối được phục hồi**.
- Người vận hành cần điều tra **nguyên nhân remote không hoạt động**, không chỉ nhìn thấy chữ “Blocked”.

Đây là cơ chế bảo vệ tài nguyên. Nếu 100 runner cùng cần một dependency và mỗi request chờ upstream lỗi hàng chục giây, request đang chờ có thể tích lũy, làm giảm khả năng phục vụ cả repository khác trên Nexus.

~~~mermaid
flowchart TD
    REQ["Yêu cầu client cần upstream"]
    OK{"Remote đang cho phép kết nối?"}
    HIT{"Nội dung phục vụ được từ cache?"}
    GET["Truy vấn upstream"]
    RET["Phục vụ từ cache"]
    RES["Xử lý phản hồi/cache theo định dạng"]
    BLOCK["Auto-block: tạm dừng outbound"]
    HEALTH["Kiểm tra sức khỏe remote định kỳ"]
    END["Trả kết quả hoặc lỗi phù hợp"]

    REQ --> HIT
    HIT -->|"Có"| RET
    HIT -->|"Không / cần refresh"| OK
    OK -->|"Có"| GET
    OK -->|"Đang auto-blocked"| BLOCK
    GET -->|"Remote đáp ứng"| RES --> END
    GET -->|"Remote không đáp ứng đủ điều kiện"| BLOCK
    BLOCK --> END
    BLOCK -. "Kiểm tra sau khoảng chờ" .-> HEALTH
    HEALTH -. "Khôi phục" .-> OK
~~~

Sơ đồ mô tả logic tổng quát, **không phải mã nguồn nội bộ**. Trật tự quyết định cache, các lỗi kích hoạt block, cách kiểm tra remote và retry phụ thuộc phiên bản, định dạng và policy.

### 2.1. Tại sao không nên tắt auto-block một cách vội vàng?

Nếu tắt auto-block, các yêu cầu đi qua proxy có thể liên tục cố truy cập remote chậm/không hoạt động. Với group đông người dùng, điều này có thể tạo hàng đợi dài và tăng áp lực tài nguyên Nexus. Vì vậy, khuyến nghị thông thường là **giữ auto-blocking bật**, sửa nguyên nhân thực tế về network/upstream/TLS và kiểm tra khả năng phục hồi.

Một ngoại lệ hiếm gặp được Sonatype lưu ý: cơ chế health check không tương thích với hành vi của một remote đặc biệt, chẳng hạn remote từ chối request HEAD đến đường gốc dù các đường package hợp lệ vẫn hoạt động. Trường hợp đó phải **có bằng chứng, thử nghiệm và đánh giá rủi ro**, thay vì mặc định tắt auto-block cho mọi proxy.

### 2.2. Auto-block không đồng nghĩa cache đã bị xóa

Dấu hiệu `Remote Auto Blocked and Unavailable` không tự cho biết cached asset đã mất. Nếu đã từng tải JAR `commons-lang3` và nội dung/cache còn hợp lệ, việc đọc có thể vẫn thành công trong thời gian remote bị tạm chặn. Nhưng một version chưa được cache có thể fail.

Do đó, tình huống **“lệnh cũ chạy, lệnh mới lỗi”** là gợi ý cần kiểm tra trạng thái proxy và cache, không phải bằng chứng duy nhất về nguyên nhân.

## 3. Đọc đúng trạng thái repository và remote

Nexus Repository có **hai khái niệm khác nhau**:

- **Repository online/offline:** repository có bật phục vụ client ở lớp Nexus hay không.
- **Remote connection availability:** proxy có thể hoặc được phép thực hiện outbound request đến upstream hay không.

Đọc trạng thái “Online” một cách độc lập có thể dẫn đến kết luận sai rằng upstream hoạt động.

### 3.1. Các trạng thái proxy thường gặp trong Nexus Repository 3

| Trạng thái UI | Ý nghĩa vận hành | Cần xử lý thế nào? |
| --- | --- | --- |
| `Online - Uninitialized` | Proxy mới, chưa có trạng thái remote được xác lập | Kiểm cấu hình, thử request hợp lệ và quan sát trạng thái |
| `Online - Ready to Connect` | Proxy online và sẵn sàng kết nối remote | Thử một tài nguyên hợp lệ nếu cần, không kết luận remote chắc chắn khỏe |
| `Online - Remote Available` | Đã có yêu cầu/kiểm tra remote thành công | Xác nhận thêm từ workload thực nếu vẫn có lỗi |
| `Online - Remote Manually Blocked` | Cấu hình **Blocked** thủ công đang ngăn outbound | Kiểm tra lý do và chủ sở hữu thay đổi trước khi bỏ chặn |
| `Online - Remote Auto Blocked and Unavailable` | Nexus đang tự chặn vì remote không truy cập/không phản hồi | Điều tra log, kết nối, TLS, timeout, proxy outbound; chờ/kiểm tra tự phục hồi |
| `Online - Remote Unavailable` | Remote không truy cập được nhưng auto-block không được áp dụng | Xác định vì sao cơ chế auto-block không bật/áp dụng; điều tra cùng nguyên nhân remote |
| `Offline - Repository Offline` | Bản thân repository đã bị đưa offline | Kiểm tra cấu hình Online và quy trình thay đổi; không chỉ xử lý upstream |

Tên hiển thị có thể khác khi nâng cấp; dùng **trạng thái quan sát được trên phiên bản thật** và log tương ứng. Hosted/group có trạng thái Online/Offline theo cấu hình nhưng **không có remote upstream** giống proxy.

### 3.2. Phân biệt manual block với auto-block

| Cơ chế | Ai/điều gì kích hoạt | Khi nào nên bỏ chặn? |
| --- | --- | --- |
| **Blocked** thủ công | Quản trị viên cấu hình proxy ngừng outbound | Theo change/incident đã phê duyệt, sau khi hiểu lý do |
| **Auto Blocking Enabled** | Nexus tự phát hiện remote không khỏe theo cơ chế hỗ trợ | Nexus có thể tự mở lại khi health check thành công |
| **Repository Offline** | Online setting bị tắt | Cần quyết định quản trị để đưa repository trở lại online |
| **Negative cache** | Nexus cache kết quả không tìm thấy asset, thường 404 | Hết TTL hoặc làm mới cache theo quy trình khi phù hợp |

Một repository **manually blocked** có thể vẫn online để phục vụ cache. Nó không có nghĩa remote đang lỗi, và không nên tự động bỏ block nếu đó là quyết định bảo trì hoặc sự cố bảo mật.

## 4. Auto-block, cache TTL và negative cache khác nhau ra sao?

Đây là ba cơ chế dễ nhầm nhất trong ca trực vận hành.

### 4.1. Component cache và metadata cache

Một Maven proxy có thể đã cache JAR `1.0.0` nhưng chưa biết có version `1.1.0`; npm proxy có thể giữ metadata package cũ; Docker proxy có thể có một manifest/layer nhưng chưa có tag mới.

Nexus có những cấu hình dạng **Maximum Component Age** và **Maximum Metadata Age** (tên/đơn vị phụ thuộc phiên bản và format), xác định khi nào cần xem xét lại nội dung hoặc metadata từ remote.

**Không** có một quy tắc “tăng TTL là hết auto-block”. TTL phục vụ chính sách cache; còn auto-block nói về khả năng kết nối remote. TTL quá thấp có thể khiến Nexus gọi upstream nhiều hơn cần thiết, trong khi quá cao có thể làm metadata chậm cập nhật.

### 4.2. Negative cache: đã từng không tìm thấy

Một upstream có thể trả **404 Not Found** khi một GAV/package chưa tồn tại. Nexus proxy có thể cache kết quả “không tìm thấy” trong **Not Found Cache TTL** để tránh hỏi lại remote cho mỗi request.

Ví dụ:

~~~text
09:00  CI yêu cầu package phiên bản 2.0.0 chưa được publish
09:00  Upstream trả 404 -> Nexus ghi negative cache theo cấu hình
09:10  Nhà cung cấp publish phiên bản 2.0.0
09:12  CI thử lại -> vẫn có thể nhận 404 từ negative cache
Sau TTL hoặc quy trình làm mới phù hợp -> Nexus kiểm tra remote lại
~~~

Điều này **khác với auto-blocking**: remote hoàn toàn có thể vẫn khỏe, trạng thái `Remote Available`, nhưng asset vừa xuất hiện chưa được tìm lại vì negative cache chưa hết hạn.

### 4.3. Bảng chẩn đoán nhanh

| Hiện tượng | Nghi vấn ưu tiên | Phân biệt bằng gì? |
| --- | --- | --- |
| Tất cả asset chưa cache lỗi khi upstream gặp sự cố | Remote unavailable / auto-block | Proxy remote status, log network/timeout |
| Một version mới báo 404, version cũ bình thường, remote available | Negative cache hoặc metadata age | TTL, POM/package metadata, request thật |
| Nhiều version chậm do upstream timeout | Remote chậm, auto-block chưa kích hoạt/không bật | Latency, timeout/retry, trạng thái proxy |
| Chỉ một user bị 401/403 qua Nexus | Credential/role Nexus | Phân biệt inbound auth với outbound auth upstream |
| Một package cached tải được nhưng checksum sai kỳ vọng | Version/metadata/cache hoặc nguồn bị thay | So hash, nguồn member, provenance |
| UI “Online” nhưng new package lỗi | Có thể remote auto-blocked dù repository online | Trạng thái chi tiết proxy, cache miss |

Đừng chọn “Invalidate Cache” là phản xạ đầu tiên trong mọi sự cố: nếu remote đang hỏng, xóa/đánh dấu cache không hợp lệ có thể làm tăng request lỗi và giảm khả năng phục vụ dữ liệu cũ.

## 5. Kiểm tra trạng thái từ giao diện quản trị

Một quy trình trên Nexus Repository 3 (nhãn giao diện có thể đổi theo phiên bản):

1. Đăng nhập bằng tài khoản **có quyền xem cấu hình/hoạt động repository**.
2. Mở khu vực **Administration/Repository/Repositories** hoặc trang repository tương ứng.
3. Lọc repository loại **proxy**, đúng định dạng Maven/npm/Docker bị ảnh hưởng.
4. Đọc cột **Status** hoặc thông tin remote status của proxy; ghi chính xác chuỗi trạng thái và thời gian quan sát.
5. Mở cấu hình proxy, kiểm tra **Online**, **Remote Storage**, **Blocked**, **Auto Blocking Enabled**, thiết lập cache và HTTP request settings.
6. Ghi lại member group mà client đang sử dụng. Kiểm tra endpoint thực của client (một Maven group có thể chứa nhiều proxy).
7. Đối chiếu `nexus.log` và các log liên quan quanh thời điểm lỗi, **không chỉ dựa trên một ảnh chụp UI**.
8. Nếu cần thử lại, dùng một asset đã biết và một asset chưa cache theo **môi trường và quyền được phép**, xem client result cùng remote status.

### 5.1. Mẫu phiếu quan sát

~~~text
Thời điểm (timezone):
Nexus version/edition:
Repository name:
Format/type: Maven/npm/Docker proxy
Remote Storage URL:
Online configuration:
Blocked (manual) setting:
Auto Blocking Enabled:
Remote status text:
Cache policy / negative cache TTL:
HTTP proxy / request timeout / retries:
Group endpoint của client:
Ví dụ artifact cache hit:
Ví dụ artifact cache miss:
Client error/HTTP status:
nexus.log: thời điểm + loại exception (đã loại bí mật)
Người phụ trách / ticket:
~~~

Bản ghi này giúp phân biệt **cấu hình hiện tại** với **trạng thái remote tạm thời**, và giúp người khác tiếp quản ca trực không phải bắt đầu điều tra từ đầu.

### 5.2. Không nhầm trạng thái tại một thời điểm với SLA

`Online - Remote Available` cho biết có kết nối/kiểm tra remote thành công, **không bảo đảm** mọi đường dẫn và mọi package đều có sẵn, token luôn hợp lệ hay upstream sẽ không lỗi trong 5 phút tới.

Ngược lại, `Online - Remote Auto Blocked and Unavailable` mô tả remote đang bị chặn; nó **không có nghĩa toàn bộ Nexus bị down**. Hosted và cached content có thể còn phục vụ tùy trường hợp.

## 6. Đọc log để biết vì sao Nexus auto-block

Trong nhiều triển khai Nexus Repository 3, log ứng dụng chính thường nằm tại vùng dữ liệu Nexus, ví dụ:

~~~text
<nexus-data-directory>/log/nexus.log
~~~

Đường dẫn thực tế khác nhau giữa Docker, VM, Kubernetes và cách cấu hình. Cần đọc log bằng cơ chế log tập trung hoặc quyền vận hành được cấp; không đưa log chứa URL/token nhạy cảm lên nơi công khai.

Những nhóm lỗi cần tìm quanh thời điểm status chuyển sang auto-block:

| Dấu hiệu / lỗi | Nhóm nguyên nhân | Hướng điều tra |
| --- | --- | --- |
| `UnknownHostException` | DNS resolution thất bại | DNS từ **máy/pod Nexus**, search domain, DNS policy |
| `ConnectException`, `Connection refused` | Không thiết lập TCP đến endpoint | Host/port, firewall, upstream listener, network policy |
| `SocketTimeoutException`, `Read timed out` | Kết nối hoặc response chậm quá timeout | Upstream latency, proxy outbound, retry, tải thực |
| `NoRouteToHostException` | Route/firewall hoặc hạ tầng mạng | Egress, NAT, routing, network ACL |
| `SSLHandshakeException`, `PKIX path building failed` | Chứng chỉ/CA/truststore hoặc proxy TLS inspection | Cert chain, hostname, Nexus/JDK truststore |
| HTTP `401/403` ở remote | Upstream yêu cầu auth, token/ACL sai hoặc hạn chế quyền | Phân biệt outbound credential và inbound Nexus credential |
| HTTP `407 Proxy Authentication Required` | HTTP proxy doanh nghiệp cần auth | Cấu hình outbound proxy và chính sách xác thực |
| HTTP `429` hoặc `5xx` | Upstream rate limiting, service unavailable hoặc overloaded | Quota, retry policy, cảnh báo upstream, vendor status |
| Redirect bất thường / root path bị từ chối | Remote URL sai, auth/health check không tương thích | Response theo đường gốc và đường package, cấu hình remote |

**Không** khẳng định từng lỗi trên luôn khiến Nexus auto-block ngay; cơ chế quyết định và HTTP status được coi là remote unavailable tùy phiên bản/định dạng. Chúng là các dấu hiệu cần điều tra, không phải bảng ánh xạ một-một.

### 6.1. Cách lọc log đọc, không sửa

Trên Linux host/VM được quản trị (thay path bằng data directory thực tế):

~~~bash
grep -Ei "auto.block|remote|timeout|SSLHandshake|PKIX|UnknownHost|ConnectException" \
  /path/to/nexus-data/log/nexus.log
~~~

Tùy cách log và phiên bản, chuỗi hiển thị có thể khác nên phải điều chỉnh bộ lọc; không dùng việc “grep không thấy” để kết luận không có lỗi.

Với Docker lab có tên container được phép xem:

~~~bash
docker logs --since 30m --tail 300 nexus-lab
~~~

**Lưu ý:** `docker logs` chỉ cho biết output mà container gửi ra stdout/stderr; không bảo đảm đã chứa mọi nội dung trong `nexus.log`. Nếu không thấy thông tin, đọc log ứng dụng từ data directory hoặc hệ thống log tập trung được hỗ trợ.

### 6.2. Bảo vệ thông tin bí mật khi chẩn đoán

Ghi lại repository, remote URL **đã bỏ credential/query secret**, thời điểm, mã lỗi và exception; hạn chế xuất username, Bearer token, `Authorization` header, cookies hay private certificate. Nếu log có giá trị nhạy cảm, redact trước khi chia sẻ hoặc gửi vào kênh vận hành được kiểm soát.

## 7. Kiểm tra kết nối từ đúng vị trí mạng

**Sai lầm phổ biến:** developer mở Maven Central trên laptop được và kết luận Nexus proxy phải truy cập được. Hai thiết bị có thể dùng DNS, firewall, CA trust, HTTP proxy, NAT hoặc vị trí mạng khác nhau.

Một luồng kiểm tra thực tế:

~~~mermaid
flowchart LR
    PC["Laptop developer"]
    CI["CI runner"]
    NX["Nexus host / pod"]
    FW["Egress / HTTP proxy / firewall"]
    DNS["DNS + TLS / certificate trust"]
    UP["Remote upstream"]

    PC --> NX
    CI --> NX
    NX --> FW --> DNS --> UP
~~~

**Đường cần điều tra khi proxy auto-block là `Nexus → upstream`**, gồm cả outbound HTTP/HTTPS proxy nếu tổ chức dùng. Đường `CI → Nexus` vẫn phải kiểm tra để loại trừ lỗi client, nhưng không thay thế kiểm tra outbound.

### 7.1. Thử DNS và HTTPS có giới hạn

Trên máy hoặc container kiểm thử có **cùng network path với Nexus**, được phép truy cập upstream:

~~~bash
nslookup repo.maven.apache.org
curl --verbose --head --connect-timeout 5 --max-time 20 \
  https://repo.maven.apache.org/maven2/
~~~

`HEAD` giúp xem cơ bản DNS/TLS/HTTP, nhưng một số upstream có thể **không hỗ trợ hoặc từ chối HEAD tại đường gốc**; `403/405` tại root không đủ kết luận đường package hỏng. Hãy thử một **đường artifact hợp lệ được cho phép** bằng `GET` nếu cần, giới hạn tải và không đặt token trên dòng lệnh.

Nexus chạy bằng Java có thể dùng **truststore và outbound proxy configuration khác** với `curl` trong shell. Do đó, `curl` thành công không tự chứng minh kết nối HTTPS từ Nexus cũng sẽ thành công. Cần so sánh cấu hình Java/Nexus và log ứng dụng.

### 7.2. Những câu hỏi về mạng và TLS

1. Remote URL có đúng hostname và path upstream cho **format** đó không?
2. DNS từ Nexus resolve đến IP được phép? Có thay đổi CDN, load balancer hoặc IP range mới không?
3. Network policy/firewall/security group có cho Nexus ra Internet/remote trên port cần thiết không?
4. Nếu qua corporate HTTP proxy, Nexus đã cấu hình HTTP/HTTPS proxy, credential và non-proxy hosts đúng chưa?
5. Chứng chỉ upstream có chain hợp lệ? Nếu doanh nghiệp TLS interception, CA nội bộ được Nexus/JDK tin cậy chưa?
6. Remote có yêu cầu Basic/Bearer/API credential và token còn hiệu lực không?
7. Timeout/retry có phù hợp độ trễ upstream thực tế hay đang tạo request tồn đọng?
8. Có redirect đến hostname hoặc path mà firewall/TLS/proxy không cho phép không?

**Không** sửa lỗi bằng cách tắt TLS verification, chuyển từ HTTPS sang HTTP hay cấp mở outbound toàn Internet khi chưa đánh giá bảo mật.

## 8. HTTP timeout và retry: đừng điều chỉnh theo cảm tính

Nexus có cấu hình outbound HTTP, trong đó các khái niệm quan trọng là:

| Thiết lập | Ý nghĩa | Rủi ro khi cấu hình không phù hợp |
| --- | --- | --- |
| Connection timeout | Chờ thiết lập kết nối TCP/TLS ban đầu | Quá thấp gây lỗi ở mạng xa; quá cao khiến chờ lâu |
| Request/read timeout | Chờ response sau khi đã kết nối | Quá thấp với upstream chậm; quá cao làm treo request lâu |
| Retry attempts | Số lần thử lại khi request lỗi phù hợp | Quá nhiều làm tăng tải/rủi ro kéo dài latency |
| HTTP/HTTPS outbound proxy | Tuyến Nexus đi qua proxy mạng doanh nghiệp | Sai host/auth/non-proxy hosts dẫn tới không kết nối |
| Per-repository HTTP overrides | Tinh chỉnh riêng một remote | Sai lệch giữa proxy này và proxy khác gây khó chẩn đoán |

Sonatype có công bố mặc định thường gặp như timeout 20 giây trong tài liệu một số phiên bản, nhưng **không hardcode mặc định đó thành sự thật cho mọi bản Nexus**. Có tài liệu phân biệt connection/socket timeout với request timeout và retry cấp hệ thống.

### 8.1. Tại sao “tăng timeout lên rất lớn” không phải giải pháp mặc định?

Giả sử upstream có 60 giây latency do quá tải, và 40 runner cùng tải dependency mới. Nếu mỗi request có thể treo nhiều phút, thread và connection trong Nexus có thể bị chiếm lâu. Tăng timeout có thể giúp **upstream chậm nhưng vẫn đáp ứng ổn định**, nhưng cũng có thể làm sự cố lan rộng.

Để thay đổi cần:

1. Lấy bằng chứng thời gian phản hồi và loại lỗi từ log/metrics.
2. Xác định có thực sự timeout do remote hợp lệ phản hồi chậm, thay vì DNS/TLS/credential sai.
3. Ước lượng số request song song và tổng thời gian chờ sau retry.
4. Thử mức timeout/retry trên staging với workload đại diện.
5. Quan sát p95 latency, error rate, queue/backlog và trạng thái auto-block.
6. Ghi lại quyết định và rollback plan.

**Không cố ép Nexus đánh dấu remote “Available” bằng thay timeout khi nguyên nhân gốc là upstream down.**

## 9. Kiểm tra từng định dạng: Maven, npm và Docker

Mỗi hệ sinh thái gửi loại request khác nhau và có cache metadata khác nhau. Vì vậy, một bài `curl` vào homepage upstream không đủ kiểm tra toàn bộ proxy.

### 9.1. Maven proxy

Các request thường liên quan đến POM, JAR và `maven-metadata.xml`. Ví dụ một build dùng dependency:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

Kiểm tra qua endpoint Maven group hoặc proxy được phép:

~~~bash
curl --fail --location --output commons-lang3-3.14.0.pom \
  "https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
~~~

Đây là URL minh họa; nếu cần auth, dùng cơ chế credential đọc phù hợp. `curl` kiểm tra được một asset, nhưng chưa chứng minh Maven có thể resolve toàn bộ transitive dependencies/plugin. Cần chạy project/Maven client với local cache riêng khi điều tra.

Nếu remote auto-blocked, một POM đã cache có thể vẫn tải được, trong khi version chưa từng yêu cầu có thể fail. Nếu chỉ version mới báo 404 và remote đang Available, hãy kiểm **negative cache** và metadata age trước.

### 9.2. npm proxy

npm client có thể yêu cầu package metadata và tarball riêng. Thử từ máy CI có quyền truy cập:

~~~bash
npm view lodash@4.17.21 version \
  --registry=https://nexus.example.internal/repository/npm-read/

npm pack lodash@4.17.21 \
  --registry=https://nexus.example.internal/repository/npm-read/
~~~

`npm view` thành công không bảo đảm tarball chắc chắn tải được; `npm pack` giúp kiểm tra byte package. Nếu dùng một package chưa cache, cần kiểm tra hành vi khi remote unavailable trên **lab/staging**. Trong CI production, tránh cố tình xóa cache hoặc tạo hàng loạt request upstream chỉ để mô phỏng lỗi.

Với package nội bộ có scope, cần xác nhận `.npmrc` theo scope và registry endpoint, tránh nhầm lỗi do cấu hình client với lỗi auto-block.

### 9.3. Docker proxy

Docker client thường gọi Registry API qua endpoint riêng, có token/challenge, manifest và layers. Ví dụ registry endpoint đọc đã cấu hình:

~~~bash
docker pull registry-read.example.internal/library/alpine:3.20
~~~

Image và tag trên chỉ là tình huống minh họa; cần chọn một image được tổ chức cho phép và có thật trong upstream được cấu hình. Một lệnh pull có thể tải nhiều blobs, nên sự cố có thể chỉ ảnh hưởng một manifest/layer.

**Chú ý:** khi truy cập `https://registry.example/v2/` bằng `curl`, mã `401 Unauthorized` kèm `WWW-Authenticate` có thể là **bước challenge bình thường của Docker Registry API**, chưa chứng minh registry down. Cần kiểm tra bằng Docker/OCI client và cơ chế đăng nhập được hỗ trợ.

Một Docker proxy đến upstream còn có thể phụ thuộc endpoint index/auth riêng. Vì thế lỗi ở Docker proxy có thể đến từ token service, rate limits, network hoặc registry endpoint, không chỉ trạng thái của layer blob.

## 10. Thử auto-blocking an toàn trong môi trường lab/staging

Không cần làm hỏng production để học trạng thái remote. Cách tốt nhất là tạo **proxy thử nghiệm** tới một upstream nội bộ mà bạn kiểm soát, cùng các artifact thử nghiệm có thể xóa.

### 10.1. Chuẩn bị

- Dùng Nexus lab/staging với bản và cấu hình tương đương trong phạm vi cần thử.
- Có một upstream kiểm soát được, trả đúng nội dung Maven/npm/registry cho format đã chọn (ví dụ repository Maven test khác).
- Tạo proxy thử nghiệm và bật **Auto Blocking Enabled**.
- Ghi remote URL, request timeout/retry và cache TTL; giữ giá trị xuất phát làm baseline.
- Chọn **artifact A** có thể cache và **artifact B** chưa từng yêu cầu. Ghi hash và đường dẫn logic.
- Đảm bảo có quyền điều khiển upstream thử nghiệm, không tác động đến service chung hoặc upstream công khai.

### 10.2. Quy trình thí nghiệm

~~~mermaid
sequenceDiagram
    participant C as Client lab
    participant N as Nexus proxy
    participant U as Upstream lab
    C->>N: GET artifact A
    N->>U: Truy vấn A (cache miss)
    U-->>N: 200 + nội dung A
    N-->>C: 200 + nội dung A
    Note over U: Quản trị viên lab mô phỏng upstream không đáp ứng
    C->>N: GET artifact B (chưa cache)
    N->>U: Thử truy vấn / kiểm tra remote
    Note over N: Nexus có thể auto-block khi đủ điều kiện
    N-->>C: Lỗi thích hợp cho B
    C->>N: GET artifact A (đã cache)
    N-->>C: Có thể trả A từ cache
    Note over U: Phục hồi upstream
    N->>U: Health check định kỳ
    U-->>N: Remote lại có thể truy cập
    Note over N: Bỏ auto-block khi remote healthy
    C->>N: GET artifact B
    N->>U: Truy vấn B
    U-->>N: 200 + nội dung B
    N-->>C: 200 + nội dung B
~~~

Các mũi tên là minh họa; không đảm bảo số request, thời điểm unblock hoặc HTTP status chính xác ở mọi phiên bản.

### 10.3. Ghi nhận bằng chứng

| Bước | Điều cần quan sát | Kết quả mong đợi |
| --- | --- | --- |
| Upstream khỏe, tải A | Proxy status và checksum | A tải được, kiểm integrity thành công |
| Ngắt upstream test | Nexus log và remote status | Xuất hiện lỗi kết nối; nếu đủ điều kiện auto-block, status chuyển phù hợp |
| Yêu cầu B chưa cache | Client error, có outbound request không | B có thể lỗi trong thời gian remote unavailable |
| Yêu cầu A đã cache | Client result và hash | A có thể tiếp tục được phục vụ từ cache |
| Phục hồi upstream | Remote health check, status | Nexus có thể tự bỏ chặn sau khi phát hiện remote khỏe |
| Tải B sau khôi phục | GET/metadata và hash | B tải được; nếu không, kiểm negative cache/TTL/auth |

**Đừng** mô phỏng bằng cách chặn Maven Central, npmjs hoặc Docker Hub thật, tấn công mạng hoặc sửa firewall production. Việc kiểm thử lỗi chỉ nên diễn ra ở upstream thử nghiệm đã được cấp quyền.

## 11. Thời gian tự phục hồi và kiểm tra lại

Sonatype mô tả rằng khi remote bị auto-block, Nexus **định kỳ kiểm tra sức khỏe và tự mở lại** khi remote phục hồi. Một bài hỗ trợ của Sonatype công bố cuối tháng 10/2026 mô tả chuỗi chờ tăng dần ở triển khai liên quan; **khoảng chờ và thuật toán không nên được giả định cố định cho mọi phiên bản**.

### 11.1. Tại sao upstream đã phục hồi nhưng Nexus vẫn chưa trả ngay?

Có thể có các nguyên nhân:

1. Nexus chưa đến lượt health check tiếp theo của remote auto-blocked.
2. Nexus host/pod vẫn không đi được qua DNS, firewall, proxy outbound hoặc TLS dù upstream phục vụ người dùng khác bình thường.
3. Một URL/path được dùng cho health check vẫn trả response không đúng kỳ vọng, trong khi đường package riêng hoạt động.
4. Metadata age hoặc negative cache còn giữ kết quả cũ.
5. Group/format/client local cache đang dùng nguồn khác hoặc chưa yêu cầu lại asset.
6. Quyền/credential tới remote bị thay đổi hoặc hết hạn.
7. Bản thân Nexus repository vẫn offline hoặc đang **manually blocked**.

Vì thế, việc “remote lên rồi” chưa đủ để kết luận auto-block sẽ biến mất ngay lập tức. Ghi **thời điểm upstream phục hồi**, **thời điểm remote status thay đổi** và **kết quả GET/pull**.

### 11.2. Có nên xóa cache để “bỏ blocked” không?

Thường **không**. Cache invalidation và remote connection health là hai lớp khác nhau. Xóa/invalidate cache có thể buộc nhiều client phải truy vấn lại một remote chưa khỏe, khiến lỗi tăng. Chỉ thao tác cache khi đã biết có vấn đề **stale metadata/negative cache** và đã đánh giá ảnh hưởng, với tác vụ/API phù hợp phiên bản.

### 11.3. Khi nào cân nhắc chỉnh/tắt auto-block?

Chỉ khi có bằng chứng remote hoạt động bình thường với request hợp lệ nhưng health detection của Nexus đánh giá sai, đã so sánh log/HEAD/GET, xác nhận giới hạn của upstream và thử trong môi trường an toàn. Nếu cần tắt, phải cân nhắc nguy cơ Nexus bị quá tải bởi remote chậm và quy trình rollback; ưu tiên đối chiếu tài liệu/hỗ trợ Sonatype.

## 12. Giám sát và cảnh báo

Nếu Nexus là nguồn dependency chung cho CI/CD, sự cố proxy sẽ ảnh hưởng nhiều nhóm. Một runbook chỉ xem UI khi có người báo lỗi là chưa đủ.

| Tín hiệu | Cách diễn giải | Hành động phù hợp |
| --- | --- | --- |
| Proxy status chuyển sang auto-blocked | Remote bị đánh giá không khả dụng | Tạo cảnh báo, kiểm log và upstream từ Nexus network |
| Số proxy remote unavailable tăng | Sự cố có thể ở DNS/HTTP proxy/TLS/network chung | Kiểm thay đổi hạ tầng egress, CA và upstream |
| Tỷ lệ build fail khi tải dependency mới | Có thể do cache miss và remote lỗi | Đối chiếu package/CI log với trạng thái proxy |
| Latency download p95 tăng | Upstream chậm, backend quá tải hoặc retry | Phân tích thời gian theo định dạng và cache hit/miss |
| 401/403 tăng | Inbound user permission hoặc outbound auth | Phân biệt chiều request và identity |
| 404 một version mới, remote available | Negative cache, metadata age hoặc package thực sự chưa có | Kiểm timestamp, TTL và upstream đúng path |
| Lỗi TLS/PKIX | CA/truststore/inspection thay đổi | Kiểm chứng chỉ, Java/Nexus truststore |
| Disk/blob lỗi hoặc gần đầy | Cache không ghi/đọc ổn định | Kiểm storage, không xóa blob thủ công |
| Auto-block tái diễn nhiều lần | Upstream chập chờn hoặc config timeout chưa phù hợp | Phân tích xu hướng, latency, retry và vendor status |

### 12.1. Ngưỡng cảnh báo cần dựa trên ứng dụng

Ví dụ chính sách vận hành do doanh nghiệp tự đặt:

- **Warning:** một proxy quan trọng chuyển auto-block lần đầu; hiển thị ticket cùng tên remote.
- **Critical:** nhiều proxy cốt lõi đồng thời unavailable hoặc CI production không thể resolve những dependency cần thiết trong cửa sổ phát hành.
- **Recovery:** remote được báo Available và **smoke test từ runner đọc được artifact mới**, không chỉ trạng thái UI đổi.

Đây là ví dụ quy trình, **không phải alert threshold có sẵn của Nexus**. Việc xuất số liệu qua API/log/monitoring phụ thuộc công cụ và phiên bản đã triển khai; không tự bịa tên metric hoặc REST endpoint.

## 13. Thiết kế CI/CD chịu lỗi upstream hợp lý

Tập trung artifact qua Nexus tạo lợi ích cache/kiểm soát nhưng cũng khiến nhiều pipeline phụ thuộc một dịch vụ. Kế hoạch nên tính:

1. **Dependency lock/version:** Maven dependency/plugin versions và parent/BOM được kiểm soát; npm dùng lockfile/`npm ci` khi phù hợp; Docker pin digest cho bản triển khai cần tái lập.
2. **Nguồn tin cậy:** chỉ proxy upstream đã được tổ chức phê duyệt; không tự đổi sang public registry không kiểm soát khi Nexus gặp sự cố.
3. **Caching có giới hạn:** dùng cache hợp lệ nhưng không xem đó là backup của toàn bộ upstream.
4. **Retry/backoff ở client:** giới hạn số lần, tránh tạo retry storm làm upstream/người dùng khác chịu tải.
5. **Timeout theo SLO:** pipeline có điều kiện fail rõ ràng và thông báo nguyên nhân, không chờ vô hạn.
6. **Phân biệt phase:** build thông thường có thể dùng dependency đã cache; release quan trọng phải có bằng chứng artifact/provenance đúng.
7. **Khôi phục:** backup blob + metadata/cấu hình Nexus theo quy trình được hỗ trợ; có RPO/RTO và restore test.

### 13.1. Không biến cache thành cam kết offline tuyệt đối

Một hệ thống air-gapped hoặc yêu cầu build hoàn toàn offline cần chiến lược **kiểm kê và pre-populate/nhập có kiểm soát** toàn bộ dependency và plugin cần thiết; có thể dùng hosted repository được quản lý theo chính sách. Nexus proxy cache chỉ có các asset đã từng được yêu cầu và còn được lưu.

Nếu nguồn không khả dụng, việc Maven local cache hoặc Nexus proxy cache giúp một số build tiếp tục chạy là hữu ích nhưng không đủ chứng minh **mọi build từ runner mới** sẽ thành công.

## 14. Những tình huống thực tế

### Tình huống A — Maven Central bị chặn, thư viện cũ vẫn tải

**Bối cảnh:** 30 pipeline tải dependency qua `maven-public`. Một proxy `maven-central` báo `Online - Remote Auto Blocked and Unavailable`. Dự án dùng `commons-lang3:3.14.0` vẫn build, nhưng thử `commons-lang3` phiên bản mới hơn thất bại.

**Giải thích:** bản cũ có thể đã cache, còn version mới cần upstream. Kiểm tra Nexus log, outbound DNS/TLS/network, thời điểm lỗi và remote status. Không xóa proxy cache hoặc tắt auto-block ngay; trước tiên sửa lỗi remote rồi kiểm lại từ runner sạch.

### Tình huống B — Package mới xuất hiện ở upstream nhưng Nexus vẫn 404

**Bối cảnh:** Vendor vừa publish `org.example:library:2.0.0`; Maven direct upstream đã thấy package. Nexus proxy vẫn trạng thái `Remote Available`, nhưng CI qua proxy nhận 404.

**Giải thích:** có thể là negative cache từ request trước khi package được publish hoặc metadata chưa đến lúc refresh. Kiểm GAV/path, TTL, log request và thời điểm publish. Không kết luận auto-block khi remote status Available và không có lỗi kết nối.

### Tình huống C — Proxy npm trả lỗi sau đổi corporate proxy

**Bối cảnh:** Nhóm mạng thay HTTP proxy bắt buộc, Nexus không có cấu hình outbound proxy phù hợp. Developer mở npmjs.com bằng laptop bình thường vì máy sử dụng proxy công ty, còn Nexus không ra được.

**Hướng xử lý:** kiểm chính đường mạng Nexus → upstream, HTTP/HTTPS proxy settings, authentication, DNS và TLS inspection; test `npm view` cùng tarball download sau khi sửa. Không yêu cầu mọi developer đổi registry ra public để tránh Nexus.

### Tình huống D — Docker registry trả 401 và bị kết luận down

**Bối cảnh:** Người vận hành chạy `curl https://registry.example/v2/` nhận `401`, báo registry down và định tắt auto-block.

**Đánh giá:** `401` ở `/v2/` có thể là challenge hợp lệ. Cần xem header, thực hiện `docker login` và `docker pull` được phép, kiểm token service/registry endpoints và log proxy. Không dùng một status code thiếu bối cảnh để thay cấu hình.

### Tình huống E — Upstream tự phục hồi nhưng trạng thái chưa đổi ngay

**Bối cảnh:** Vendor báo đã khắc phục sau 10 phút, nhưng Nexus vẫn hiển thị auto-blocked tại thời điểm người trực kiểm tra.

**Đánh giá:** health check có nhịp riêng; đồng thời Nexus network/TLS vẫn có thể gặp lỗi. Ghi timestamp, theo dõi health status và kiểm đường mạng từ Nexus. Không liên tục clear cache hay restart Nexus chỉ để thúc ép trạng thái khi chưa có bằng chứng.

### Tình huống F — Nhầm manual blocked với lỗi remote

**Bối cảnh:** Proxy được bảo trì và quản trị viên bật `Blocked` thủ công. Người trực sau đó thấy không thể tải dependency mới và nghĩ đây là auto-block.

**Đánh giá:** Cần kiểm trạng thái chính xác và lịch sử change. Manual block là quyết định quản trị, không tự bỏ chặn khi upstream phản hồi được. Trước khi đổi cấu hình, xác nhận mục tiêu bảo trì/quyền thay đổi.

## 15. Runbook xử lý sự cố auto-block production

### Bước 1 — Xác nhận phạm vi ảnh hưởng

Thu thập tên proxy, định dạng, group, remote URL đã redact, thời điểm, package/version, CI jobs bị lỗi và loại asset (đã cache hay chưa). Xác định có hosted/repository khác còn phục vụ được không.

### Bước 2 — Đọc trạng thái thật

Kiểm tra cả **Repository Online**, **Blocked thủ công**, **Auto Blocking Enabled** và **Remote connection status**. Chụp bằng chứng trước khi chỉnh cấu hình; không tắt/block khi chưa hiểu nguyên nhân.

### Bước 3 — Phân loại lỗi client

- `401/403`: phân biệt credential đọc Nexus với auth outbound upstream.
- `404`: xác nhận package tồn tại, đúng path, negative cache/metadata TTL.
- Timeout/`5xx`: kiểm remote response, reverse proxy, network, backend.
- Docker `401` ở `/v2/`: kiểm auth challenge trước khi xem là lỗi.

### Bước 4 — Đọc log Nexus

Dựa trên timestamp và proxy name để tìm DNS, connection, timeout, TLS/truststore, HTTP proxy, upstream status, storage. Không dùng log từ laptop thay cho đường outbound của Nexus.

### Bước 5 — Thử từ cùng đường mạng Nexus

Kiểm DNS, TLS, HTTP proxy, authentication, firewall, route, upstream health với host/pod tương đương. Dùng request nhỏ, hợp pháp; tránh tạo retry storm.

### Bước 6 — Khắc phục nguyên nhân gốc

Ví dụ sửa DNS/proxy outbound, cấp lại credential upstream, cập nhật CA trust được xác minh, xử lý firewall hoặc chờ vendor phục hồi. Nếu là latency có đo lường, thử điều chỉnh timeout/retry trên staging; giữ auto-block trừ khi có ngoại lệ rõ ràng.

### Bước 7 — Xác nhận phục hồi

Sau khi remote có thể truy cập và Nexus bỏ auto-block theo cơ chế hỗ trợ, kiểm:

- Tài nguyên **đã cache** vẫn đọc và hash đúng.
- Tài nguyên **chưa cache** lấy được từ upstream.
- Maven/npm/Docker client thực chạy được bài test đại diện.
- Group phục vụ đúng member; quyền và TLS không bị nới lỏng.
- CI jobs phục hồi với error rate/latency trong mục tiêu.

### Bước 8 — Hậu kiểm

Lưu root cause, thời gian downtime, thời điểm auto-block/unblock, ảnh hưởng cache miss, các thay đổi timeout/proxy/TLS, hành động khôi phục, bài test và cải tiến alert. Nếu sự cố lặp lại, cân nhắc năng lực upstream, dependency inventory và kiến trúc cấp phát artifact.

## 16. Ma trận kiểm tra nhanh

| Câu hỏi | Cách kiểm chứng | Kết quả đủ căn cứ |
| --- | --- | --- |
| Repository của Nexus đang online? | UI/config repository | Không suy chỉ từ HTTP 200 UI |
| Remote có tự bị chặn? | Remote status, auto-block setting, log | Có status và timestamp tương ứng |
| Có bị block thủ công? | Blocked setting và lịch sử change | Biết ai/để làm gì |
| Upstream lỗi thật? | Nexus network, DNS/TLS/HTTP response, vendor status | Phân biệt lỗi mạng, auth, server |
| Cache hit còn phục vụ? | GET/PULL artifact đã cache, so hash | Byte đúng và quyền đúng |
| Cache miss có hoạt động? | GET/PULL artifact chưa cache trên lab/staging | Có bằng chứng remote được truy vấn |
| 404 có phải negative cache? | TTL, thời điểm request đầu, upstream package existence | Không nhầm với auto-block |
| Maven có tải đủ POM/JAR/plugin? | Maven client cache sạch | Project resolve/build được |
| npm có đủ metadata/tarball? | `npm view` + `npm pack`/consumer install | Đúng version và package |
| Docker có pull đầy đủ layers? | Docker/OCI client thật | Manifest và layer truy cập được |
| Đã phục hồi an toàn? | Status + client smoke test + log | Không chỉ nhìn trạng thái UI |
| Có phương án rollback thay đổi? | Change record/runbook | Có thể hoàn nguyên cấu hình hợp lệ |

## 17. Bài tập thực hành

### Bài tập 1 — Phân biệt online và auto-blocked

Một Maven proxy hiển thị `Online - Remote Auto Blocked and Unavailable`. Người vận hành nói: “Repository đang online thì không thể lỗi upstream”.

**Câu hỏi:** Nhận định này sai ở đâu?

**Gợi ý đáp án:** Online nói về trạng thái phục vụ của repository trong Nexus; remote status nói về kết nối outbound đến upstream. Proxy có thể online nhưng remote bị auto-block, nên package đã cache có thể dùng còn cache miss có thể thất bại.

### Bài tập 2 — Negative cache hay auto-block?

Ngày thứ nhất một artifact `com.example:lib:1.0.0` chưa được publish, Nexus proxy trả 404. Một giờ sau package xuất hiện trên upstream, nhưng Nexus vẫn trả 404, remote status là Available.

**Câu hỏi:** cần kiểm gì trước?

**Gợi ý đáp án:** Tọa độ/path, negative cache TTL, metadata age và thời gian publish. Không tự kết luận remote auto-block. Nếu cần làm mới cache, phải dùng quy trình được phiên bản hỗ trợ, biết tác động và tránh xóa dữ liệu tùy tiện.

### Bài tập 3 — Timeout tăng có giải quyết mọi vấn đề?

Một upstream luôn `SSLHandshakeException` vì Nexus không tin CA nội bộ. Nhóm đề xuất nâng request timeout từ 20 lên 120 giây.

**Câu hỏi:** cách này có đúng trọng tâm không?

**Gợi ý đáp án:** Không. Đây là lỗi TLS trust/CA, không phải remote trả chậm. Cần kiểm cert chain/hostname và truststore Nexus/JDK theo cách an toàn. Tăng timeout không làm chứng chỉ trở nên đáng tin.

### Bài tập 4 — Thử cache hit và cache miss

Trong lab, trước khi ngắt upstream, bạn đã tải artifact A từ proxy, còn artifact B chưa từng yêu cầu. Sau khi ngắt upstream, A tải lại được còn B không.

**Câu hỏi:** điều này chứng minh gì, và chưa chứng minh gì?

**Gợi ý đáp án:** Phù hợp với cơ chế cache cho A và phụ thuộc remote cho B, nhưng chưa đủ xác định auto-block đã được kích hoạt. Phải kiểm remote status, log, thời điểm, TTL và đường request; đồng thời xác minh checksum của A.

### Bài tập 5 — Docker 401 tại `/v2/`

Một `curl` không xác thực đến `https://registry.example/v2/` nhận HTTP 401 cùng `WWW-Authenticate`.

**Câu hỏi:** có được khẳng định remote down không?

**Gợi ý đáp án:** Không. Đây có thể là bước xác thực chuẩn của registry. Cần kiểm challenge/token service và chạy pull bằng client/credential hợp lệ, cùng log Nexus nếu proxy vẫn lỗi.

### Bài tập 6 — Upstream vừa hồi phục

Remote vendor đã phục hồi sau một sự cố, nhưng proxy vẫn auto-blocked ở lần kiểm tra đầu tiên sau đó.

**Câu hỏi:** nên làm gì?

**Gợi ý đáp án:** Quan sát cơ chế health check và thời điểm unblock, kiểm đường Nexus → remote, DNS/TLS/proxy auth, rồi test asset chưa cache khi trạng thái cho phép. Không restart Nexus/xóa cache liên tục hoặc tắt auto-block vô điều kiện.

### Bài tập 7 — Phạm vi quyền và an toàn khi xử lý

Pipeline production lỗi, một nhân viên đề xuất dùng admin token vào CI, tắt TLS, tắt auto-block và cho mọi runner truy cập trực tiếp Internet.

**Câu hỏi:** những rủi ro và phương án phù hợp?

**Gợi ý đáp án:** Các thay đổi làm mất kiểm soát nguồn, secret và network, đồng thời có thể gia tăng áp lực khi upstream lỗi. Hãy xác định đúng nguyên nhân (inbound auth, outbound remote, TLS, cache) rồi sửa có mục tiêu, dùng tài khoản tối thiểu và quy trình khôi phục đã được phê duyệt.

## 18. Tổng kết

**Auto-blocking trong Nexus Repository proxy là một cơ chế bảo vệ khi upstream không khả dụng**, nhằm tránh cho các yêu cầu client liên tục chờ remote lỗi hoặc chậm. Trạng thái `Online - Remote Auto Blocked and Unavailable` **không có nghĩa Nexus hoặc toàn bộ dữ liệu cache đã offline**: một số artifact đã cache vẫn có thể tải, trong khi metadata mới hoặc cache miss phụ thuộc kết nối remote.

Để xử lý đúng, cần phân biệt **repository online/offline**, **manual block**, **auto-block**, **negative cache 404** và **component/metadata TTL**. Bắt đầu từ trạng thái UI và `nexus.log`, kiểm tra đường mạng **Nexus → upstream**, đối chiếu DNS/TLS/auth/timeout/retry, rồi chờ hoặc xác minh tự phục hồi bằng client thật. Không thay đổi cache, quyền, TLS hoặc cấu hình bảo vệ theo phản xạ.

Một quy trình vận hành đáng tin phải có **bằng chứng trạng thái + log + kiểm thử cache hit/miss + smoke test Maven/npm/Docker + cảnh báo và runbook**, để các pipeline CI/CD tiếp tục sử dụng nguồn artifact được quản lý an toàn ngay cả khi upstream gặp sự cố.

## Tài liệu tham khảo chính thức

- [Sonatype — Repository Management: Repository States](https://help.sonatype.com/en/repository-management.html) — phân biệt các trạng thái proxy, hosted/group, online/offline.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — trường `Blocked`, `Auto Blocking Enabled`, cache age và negative cache.
- [Sonatype Support — Online - Remote Auto Blocked and Unavailable](https://support.sonatype.com/hc/en-us/articles/23276928301971-Repository-A-proxy-repository-is-not-working-status-says-Online-Remote-Auto-Blocked-and-Unavailable) — ý nghĩa trạng thái, tự kiểm tra phục hồi và lưu ý xử lý.
- [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html) — outbound HTTP proxy, timeout và retry của Nexus.
