# Xác minh nguồn artifact thực tế thay vì chỉ kiểm tra URL group

## 1. Vì sao URL group chưa đủ để kết luận nguồn?

Nexus Repository cho phép gom nhiều repository cùng format vào một **group repository**, để Maven, npm, Docker và các client khác dùng một URL ổn định. Ví dụ consumer tải dependency qua `maven-public` mà không cần biết thư viện đến từ hosted nội bộ hay proxy tới Maven Central.

Điều này tạo ra một điểm mù khi điều tra: **client chỉ nhìn thấy URL group**, trong khi phía sau Nexus có thể tìm thấy artifact trong nhiều member khác nhau. Nếu cùng một GAV tồn tại ở hosted và proxy, hoặc proxy cache một bản cũ, việc chỉ kiểm tra URL group hay thấy HTTP 200 **không chứng minh được nguồn dữ liệu thực tế**.

Bài học thuộc chương **Group và định tuyến** của module vận hành Sonatype Nexus Repository. Mục tiêu là xác định có căn cứ repository member nào đã phục vụ artifact, request đi qua cache hay upstream, và bytes nhận được có khớp bản phát hành dự kiến không.

Sau bài học, bạn có thể:

1. Giải thích cách Nexus tìm artifact theo thứ tự member của group.
2. Phân biệt URL client gọi, repository group, member hosted, member proxy và upstream.
3. Dùng request log, outbound request log, Search/Components/Assets API và cấu hình group để điều tra.
4. Kiểm chứng asset theo path, GAV, timestamp và checksum/digest.
5. Phân biệt cache hit, cache miss, negative cache và metadata refresh.
6. Xác định giới hạn của từng loại bằng chứng, tránh suy luận quá mức từ một mã HTTP.
7. Điều tra xung đột cùng tọa độ giữa hosted/proxy và thiết kế routing rule phù hợp.

> **Nguyên tắc:** URL group cho biết **đường vào Nexus**. Nó không tự cho biết **member nào cung cấp bytes**. Muốn kết luận nguồn, hãy đối chiếu cấu hình group, dữ liệu từng member, request logs và checksum của asset.

## 2. Mô hình đường đi qua group

Một group kết hợp các repository cùng format (hosted, proxy hoặc group khác) thành một URL. Khi request tới group, Nexus tìm trong danh sách member theo **thứ tự cấu hình** và trả về kết quả phù hợp đầu tiên theo cơ chế của format.

Ví dụ:

~~~text
Client
  |
  | GET /repository/maven-public/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
  v
Nexus group: maven-public
  |
  +-- 1. maven-releases       (hosted)
  |
  +-- 2. maven-snapshots      (hosted)
  |
  +-- 3. maven-central-proxy  (proxy)
          |
          +-- local proxy cache
          |
          +-- Maven Central (upstream, khi cần)
~~~

Nếu `maven-releases` chứa đúng asset đó, request có thể được đáp ứng từ hosted ở vị trí phù hợp đầu tiên. Nếu không, Nexus tiếp tục tìm các member tiếp theo. Khi tới proxy, Nexus kiểm tra cache cục bộ; nếu cần và được phép, proxy mới yêu cầu upstream.

~~~mermaid
flowchart TD
  A["Client gọi URL group"] --> B["Nexus nhận request"]
  B --> C["Duyệt member theo thứ tự cấu hình"]
  C --> D{"Member hiện tại có thể phục vụ path?"}
  D -->|Có, hosted| H["Trả asset từ hosted"]
  D -->|Có, proxy cache hit| P["Trả asset từ cache proxy"]
  D -->|Có, proxy cache miss hoặc stale| U["Proxy kiểm tra upstream theo cache policy"]
  U -->|Upstream trả content| R["Lưu cache rồi trả content"]
  U -->|Upstream lỗi hoặc không có| N["Áp dụng kết quả lỗi và negative cache nếu cấu hình"]
  D -->|Không match| E["Thử member tiếp theo"]
  E --> C
~~~

Sơ đồ thể hiện logic điều tra ở mức khái niệm. Các định dạng có quy tắc metadata và tìm kiếm khác nhau; không coi mọi format đều phân giải path giống Maven.

### 2.1. Ba địa chỉ cần phân biệt

| Địa chỉ | Ý nghĩa | Có xác định member không? |
|---|---|---|
| `https://nexus.example.org/repository/maven-public/...` | URL group mà client gọi | Không |
| `https://nexus.example.org/repository/maven-releases/...` | URL trực tiếp tới hosted member | Có, nếu request thực sự đi qua endpoint này |
| `https://repo.maven.apache.org/maven2/...` | URL upstream mà proxy có thể truy cập | Là upstream, không phải URL client gọi khi dùng group |

Một consumer tải thành công qua `maven-public` chỉ chứng minh **group endpoint đã trả response thành công cho request đó**. Nó không chứng minh artifact nằm trong hosted hay được tải mới từ Maven Central.

## 3. Group member order ảnh hưởng kết quả

Trong Nexus UI, cấu hình group liệt kê các member theo thứ tự. Tài liệu Sonatype xác nhận **khi tìm component trong group, Nexus trả về match đầu tiên**. Thứ tự cũng có thể ảnh hưởng metadata hiệu lực. Best practice phổ biến là đặt hosted local trước proxy để Nexus tìm artifact nội bộ nhanh và tránh truy vấn remote khi đã có bản nội bộ.

~~~text
maven-public
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy
~~~

Nếu cùng tọa độ Maven `com.acme.billing:billing-sdk:1.4.0` xuất hiện trong `maven-releases` và proxy, member order có thể khiến hosted được chọn trước. Tuy nhiên, **chỉ nhìn order không đủ để khẳng định request lịch sử cụ thể lấy bytes từ đâu**: cấu hình có thể đã thay đổi, asset có thể được cache, metadata có thể refresh và path được request có thể khác.

### 3.1. Cùng GAV ở nhiều member là dấu hiệu cần điều tra

| Hosted | Proxy | Ý nghĩa có thể |
|---|---|---|
| Có GAV, proxy không có | Hosted thường là candidate đầu tiên nếu được đặt trước | Nguồn nội bộ có thể được ưu tiên |
| Không có GAV, proxy có cache | Proxy có thể trả từ cache | Kiểm tra cache và checksum |
| Hosted và proxy có GAV, hash giống nhau | Hai nơi đang có cùng bytes lúc kiểm tra | Chưa chứng minh request lịch sử đã lấy từ member nào |
| Hosted và proxy có GAV, hash khác nhau | Xung đột nguồn hoặc nguy cơ dependency substitution | Kiểm tra member order, request history và bản đã triển khai |
| Hosted có POM nhưng thiếu JAR, proxy có cả hai | Kết quả có thể khác theo path được request | Điều tra từng asset, không suy nguồn theo GAV chung |
| Member offline hoặc thiếu quyền | Member có thể không phục vụ request như mong đợi | Kiểm tra trạng thái repository và quyền |

Không nên để hosted và proxy cùng chứa cùng tọa độ nhưng bytes khác nhau. Với Maven release nội bộ, dùng namespace tránh xung đột với upstream, đặt hosted lên trước và áp dụng policy release bất biến.

## 4. Ghi nhận request client thực sự gửi

Khi lỗi xảy ra, lưu lại:

- Thời gian chính xác, múi giờ và sai lệch đồng hồ giữa client, reverse proxy và Nexus.
- HTTP method, URL đầy đủ, query parameters và path.
- Repository URL client cấu hình: group hay member trực tiếp.
- Status code, bytes nhận được, response time và User-Agent.
- Danh tính client/service account (không ghi secret).
- Artifact coordinate, classifier/extension hoặc Docker image tag/digest.
- Client cache có thể ảnh hưởng không (Maven local, Gradle cache, npm cache, Docker daemon cache).

Ví dụ yêu cầu Maven:

~~~http
GET /repository/maven-public/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
Host: nexus.example.org
User-Agent: Apache-Maven/...
~~~

Nếu client dùng `~/.m2/repository` hoặc Gradle cache và không gọi Nexus trong lần build đó, Nexus request log sẽ không có request tương ứng. Cần phân biệt **client local cache** với **Nexus proxy cache**.

### 4.1. URL group không phải đường dẫn blob store

Không dùng filesystem blob store để suy ra URL hoặc member. Nexus lưu bytes và metadata theo cơ chế storage riêng. Đường dẫn `/repository/<group>/...` là endpoint phục vụ client; asset URL dưới member là đường truy cập logic, không phải đường dẫn file vật lý trong blob store.

## 5. Dùng request.log để tìm request inbound

Nexus ghi log HTTP request vào `<data-dir>/log/request.log` và các file archive/rotated. Những trường thường gặp gồm thời gian, client IP, user đã xác thực (theo cấu hình), User-Agent, HTTP status, số bytes trả về và thời gian xử lý.

Ví dụ dòng log minh họa:

~~~text
10.20.3.15 - ci-reader [30/Nov/2026:10:14:22 +0700] "GET /repository/maven-public/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar HTTP/1.1" 200 28412 42
~~~

Các giá trị giả lập; format thật có thể đổi theo version/configuration. Từ dòng này có thể xác định client đã gọi **group path**, nhận HTTP 200, nhận một lượng bytes và mất một khoảng thời gian. **Không thể chỉ từ dòng này kết luận member nào đã trả asset.**

### 5.1. Tìm request trên Linux

Thay đường dẫn bằng data directory thực tế:

~~~bash
grep -F '/repository/maven-public/com/acme/billing/billing-sdk/1.4.0/' \
  /opt/sonatype-work/nexus3/log/request.log

# Kiểm tra cả log đã rotate hoặc nén trong thư mục log
ls -lh /opt/sonatype-work/nexus3/log/
~~~

Khi tìm log lịch sử, kiểm tra archive nén và retention. Không giả định log luôn tồn tại đủ lâu hoặc chứa mọi trường nếu request logging đã được tùy chỉnh.

### 5.2. Đối chiếu reverse proxy/load balancer

Nếu client truy cập qua hostname bên ngoài, reverse proxy có thể có log riêng. So sánh:

1. Request URI bên ngoài.
2. Route/backend được proxy chọn.
3. URL upstream mà reverse proxy gọi.
4. Request tương ứng trong Nexus.
5. Response status/bytes và thời gian.

Một request có thể được kết thúc ở CDN/cache/reverse proxy trước khi đến Nexus. Nếu không có request tương ứng tại Nexus, kiểm tra cache và proxy phía trước trước khi kết luận Nexus không ghi log.

## 6. outbound-request.log: xác định proxy có gọi upstream không

Nexus có log request outbound để hỗ trợ điều tra các request đi ra upstream. Tài liệu Sonatype mô tả `outbound-request.log` tại `<data-dir>/log/`, ghi thời điểm, user, method, URL, status, bytes và thời gian phản hồi; log này hữu ích khi proxy phải liên hệ remote repository.

Ví dụ minh họa:

~~~text
[30/Nov/2026:10:14:22 +0700] user=anonymous method=GET
url=https://repo.maven.apache.org/maven2/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
status=200 bytesReceived=28412 elapsed=180ms
~~~

Format thật tùy phiên bản và logging configuration. Mục tiêu tra cứu là xem tại thời điểm request, proxy có gửi request tới upstream hay không.

| Quan sát | Diễn giải phù hợp | Điều chưa chứng minh |
|---|---|---|
| Có inbound group request, không thấy outbound request phù hợp | Có thể hosted hit hoặc proxy cache hit; cũng có thể log đã nằm ngoài khoảng thu thập | Chưa phân biệt hosted với cache hit |
| Có outbound request tới Maven Central cùng path/time | Proxy đã liên hệ upstream trong khoảng đó | Cần đối chiếu status và bytes để xác nhận liên quan response client |
| Outbound trả 404 | Upstream không tìm thấy path tại thời điểm đó hoặc route/policy sai | Không chứng minh hosted cũng thiếu |
| Outbound trả 401/403 | Upstream auth/policy hoặc proxy credential có vấn đề | Không phải mặc nhiên là lỗi credential client với Nexus |
| Outbound timeout/5xx | Vấn đề kết nối hoặc upstream | Cache còn hợp lệ có thể vẫn phục vụ request khác |
| Không có outbound log nhưng response 200 | Có thể cache hit, hosted hit hoặc log không bao phủ request | Không kết luận chỉ từ việc không có log |

**Không thấy outbound log không phải bằng chứng đủ để kết luận hosted đã cung cấp artifact.** Proxy cache hit cũng không cần gọi upstream trong request đó.

## 7. Phân biệt cache hit, cache miss và metadata refresh

Proxy repository cache nội dung từ remote. Nexus kiểm tra cache trước; nếu nội dung có sẵn và còn hợp lệ theo cache settings, proxy có thể phục vụ từ cache. Nếu chưa có hoặc cache cần làm mới, proxy mới có thể hỏi upstream.

Các thiết lập quan trọng:

- **Maximum Component Age:** thời gian nội dung component có thể được dùng trước khi kiểm tra remote lại.
- **Maximum Metadata Age:** thời gian metadata/index/version list có thể được dùng trước khi refresh từ remote.
- **Negative Cache:** cache kết quả “không tìm thấy” để giảm request lặp về upstream; thời hạn và trạng thái phụ thuộc cấu hình.

~~~mermaid
flowchart TD
  A["Request tới proxy member qua group"] --> B{"Asset đã cache?"}
  B -->|Có| C{"Cache component còn hiệu lực?"}
  C -->|Có| D["Phục vụ từ local cache"]
  C -->|Không| E["Kiểm tra upstream"]
  B -->|Không| E
  E --> F{"Upstream trả thành công?"}
  F -->|Có| G["Lưu hoặc refresh cache, phục vụ client"]
  F -->|Không tìm thấy| H["Áp dụng negative cache nếu bật"]
  F -->|Timeout hoặc lỗi| I["Trả lỗi hoặc xử lý theo trạng thái cache"]
~~~

Đây là cách hiểu vận hành; hành vi thực tế chịu ảnh hưởng của format, cache headers, proxy configuration và version.

### 7.1. Negative cache làm file mới vẫn trả 404

Giả sử `billing-sdk:1.4.0` chưa tồn tại ở upstream. Lần đầu proxy hỏi remote nhận 404 và cache kết quả negative. Nếu upstream publish file ngay sau đó, proxy vẫn có thể tiếp tục trả kết quả cũ trong thời gian negative cache còn hiệu lực.

Điều tra:

1. Xác định request đi vào đúng proxy member hay không.
2. Xem proxy remote URL và outbound request log.
3. Xác minh file tồn tại tại upstream bằng đường truy cập tin cậy.
4. Kiểm tra negative cache và Maximum Metadata/Component Age.
5. Nếu phù hợp, quản trị viên dùng **Invalidate Cache** của repository theo hướng dẫn phiên bản.
6. Thử lại và xác minh request outbound/cache mới.

**Invalidate Cache** không phải thao tác xóa mọi component đã cache. Sonatype mô tả thao tác này làm hết hạn một số cache age, xóa negative cache và cập nhật metadata; component đã cache không tự bị xóa khỏi local storage.

### 7.2. Metadata có thể khiến client chọn phiên bản khác

Với Maven, `maven-metadata.xml` có thể liệt kê versions hoặc timestamped SNAPSHOT. Với npm, metadata registry có thể chứa version/tag/dist. Với Docker, tag liên kết manifest digest. Request metadata qua group và request file binary có thể là hai lần tra cứu riêng.

Vì vậy hãy ghi lại **cả metadata request lẫn file request**, cùng thời điểm và endpoint. Chỉ kiểm tra JAR cuối không giải thích được vì sao resolver đã chọn version đó.

## 8. Dùng Search/Components/Assets API ở cấp member

REST Search API giúp tìm component và asset theo repository. Khi mục tiêu là xác định nguồn đang lưu, truy vấn **từng member repository ứng viên**, không chỉ group.

### 8.1. Tìm component trong repository cụ thể

Ví dụ Maven GAV:

~~~http
GET /service/rest/v1/search?repository=maven-releases&group=com.acme.billing&name=billing-sdk&version=1.4.0
~~~

Một truy vấn khác cho proxy:

~~~http
GET /service/rest/v1/search?repository=maven-central-proxy&group=com.acme.billing&name=billing-sdk&version=1.4.0
~~~

API Search có thể trả component gồm repository, format, group, name, version và assets liên quan (theo format/version). Phải đọc hết trang bằng continuation token trước khi kết luận không có kết quả.

### 8.2. Tìm asset cụ thể

~~~http
GET /service/rest/v1/search/assets?repository=maven-releases&group=com.acme.billing&name=billing-sdk&version=1.4.0
~~~

Tìm ở proxy bằng endpoint tương tự nhưng thay repository name. Kiểm tra:

- `repository` trả về là member nào.
- `path` đúng classifier/extension mà client yêu cầu không.
- `downloadUrl` trỏ endpoint nào.
- Checksum thuộc thuật toán gì.
- Component ID/asset ID có thuộc đúng repository không.

Response rút gọn, chỉ minh họa các trường phổ biến:

~~~json
{
  "items": [
    {
      "repository": "maven-releases",
      "format": "maven2",
      "path": "com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
      "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
      "checksum": {
        "sha1": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "continuationToken": null
}
~~~

Các giá trị giả định. API tùy version có thể trả trường/checksum khác; không giả định SHA-256 luôn có. Search API dựa vào index/search backend tương ứng với version. Nếu search không phản ánh trạng thái mới, kiểm tra path trực tiếp và trạng thái index theo hướng dẫn; không xóa cache/blob để ép kết quả.

### 8.3. Download URL group trong search result không nói nơi lưu

Một số API/version có thể tạo download URL dùng group endpoint để tôn trọng quyền chỉ cấp trên group. Search result có URL group **không tự xác định member lưu bytes**. Hãy đọc trường `repository` và truy vấn member trực tiếp. Nếu cần xác minh response của client group, tải lại cùng asset và so digest với từng member.

### 8.4. Quyền truy cập khi tra member

Search UI/API cần quyền tìm kiếm và quyền xem repository phù hợp. User có privilege trên group có thể truy cập nội dung transitive members **khi request đi qua group**; request trực tiếp tới member có thể bị từ chối nếu user không có quyền riêng.

- Dùng account điều tra có quyền read tối thiểu trên các member cần so sánh.
- Phân biệt `401/403` với kết quả “không tìm thấy”.
- Không dùng admin token trong script hoặc command line.
- Nếu account consumer chỉ có group privilege, không kết luận member rỗng chỉ vì direct API trả 403.

## 9. Đọc group configuration và trạng thái member

Trong Nexus UI:

1. Mở **Settings → Repositories** (nhãn có thể khác giữa UI).
2. Chọn group, ví dụ `maven-public`.
3. Ghi format, URL, trạng thái và **Member Repositories theo thứ tự**.
4. Mở từng member để kiểm tra type, URL, online/offline, remote URL nếu là proxy, cache settings và routing rule.
5. Lưu bằng chứng cấu hình tại thời điểm điều tra; cấu hình hiện tại không nhất thiết bằng cấu hình lúc request lịch sử.

| Thuộc tính | Tác dụng khi điều tra |
|---|---|
| Group members/order | Xác định thứ tự Nexus sẽ tìm |
| Member format/type | Phân biệt hosted/proxy/group |
| Member status | Thành viên online/offline hoặc proxy remote không sẵn sàng |
| Proxy remote URL | Xác định upstream thực sự |
| Maximum Component Age | Cache nội dung artifact |
| Maximum Metadata Age | Cache metadata/version listing |
| Negative Cache | Cache kết quả không tồn tại |
| Routing Rule | Giới hạn request remote của proxy |
| Permissions | Xác định client/operator truy cập group/member |

Không chỉ dựa vào tên. `maven-central-proxy` có thể đã đổi remote URL hoặc đang offline; phải kiểm tra cấu hình thật.

## 10. Routing Rules áp dụng cho proxy, không chọn member group

Routing Rules trong Nexus Repository 3 áp dụng cho **proxy repositories**. Có hai mode:

- **ALLOW:** cho phép request path khớp điều kiện.
- **BLOCK:** chặn request path khớp điều kiện.

Rule dùng regular expression theo đường dẫn của format. Một proxy member có thể được gắn routing rule; rule ảnh hưởng request remote qua proxy đó dù proxy nằm trong group nào.

Ví dụ policy khái niệm:

~~~text
Proxy: maven-central-proxy
Mode: BLOCK
Matcher: path namespace nội bộ không được lấy từ Central
~~~

Không copy regex chưa thử vào production: format-specific path, dấu slash, case và hiệu năng regex đều quan trọng. Sonatype cảnh báo regex có thể tốn tài nguyên và trong trường hợp cực đoan gây ReDoS; với quản trị dependency phức tạp, cân nhắc Repository Firewall policy.

### 10.1. Phân biệt các công cụ

| Câu hỏi | Công cụ chịu trách nhiệm |
|---|---|
| Nexus thử member nào trước? | Group member order |
| Proxy có được gọi upstream với path này? | Routing Rule gắn vào proxy |
| Proxy cache còn hợp lệ không? | Cache age/negative cache |
| User có thể đọc endpoint group? | RBAC/privilege |
| Artifact có vi phạm policy bảo mật? | Repository Firewall hoặc công cụ policy tương ứng |
| Bytes có đúng bản release? | Digest/build record/signature verification |

Routing Rules không đổi thứ tự group. Group order cũng không tự chặn remote path nếu proxy vẫn được phép gọi upstream.

## 11. Ma trận bằng chứng xác định nguồn

Không có một trường trong mọi response group đủ chứng minh origin cho tất cả format/version. Hãy kết hợp nhiều bằng chứng độc lập:

| Bằng chứng | Hosted hit | Proxy cache hit | Proxy upstream fetch |
|---|---|---|---|
| URL inbound request.log | Group hoặc hosted trực tiếp | Group hoặc proxy trực tiếp | Group hoặc proxy trực tiếp |
| Group configuration | Hosted là member có thể match | Proxy là member có thể match | Proxy là member có thể match |
| Search asset theo member | Có asset trong hosted | Có asset trong proxy | Sau fetch, asset có thể xuất hiện trong proxy |
| Outbound request log tương ứng | Không cần outbound | Không cần outbound | Thường có request remote |
| Bytes/hash | Có thể khớp release nội bộ | Hash của cache proxy | Hash nội dung remote được cache/phục vụ |
| Bằng chứng mạnh nhất | Member search + download/hash | Asset proxy + kiểm tra cache evidence | Correlate inbound/outbound path/time/status + hash |

**Lưu ý thời điểm:** Search asset hiện tại chỉ cho biết repository đang lưu file khi kiểm tra. Nó không chắc là member đã phục vụ request lịch sử nếu group configuration, cache hoặc asset thay đổi. Với incident lịch sử, cần log/backup/audit hoặc bằng chứng deployment đã lưu lúc đó.

## 12. Tình huống thực tế

### 12.1. Maven: hosted và Central cùng có GAV

**Triệu chứng:** ứng dụng resolve `com.acme.billing:billing-sdk:1.4.0` qua `maven-public`. Team tin artifact nội bộ được dùng, nhưng nghi ngờ Maven lấy bản từ Central.

Quy trình:

1. Lưu request URL và thời điểm từ Maven log hoặc request.log Nexus.
2. Xem member order của `maven-public` tại thời điểm request.
3. Query `maven-releases` và `maven-central-proxy` theo cùng GAV.
4. So sánh POM/JAR từng asset, SHA-256 và metadata SCM.
5. Tìm outbound request tới Maven Central trong khoảng thời gian đó.
6. Correlate path, method, time window và response status.
7. Chốt nguồn khi bằng chứng nhất quán. Nếu hai member chứa cùng GAV nhưng hash khác, coi là xung đột cần xử lý.

**Không kết luận** chỉ vì hosted đứng trước group: nó có thể thiếu chính asset classifier mà client yêu cầu, trong khi proxy có asset đó. Mỗi path/asset có thể có kết quả khác nhau.

### 12.2. SNAPSHOT: POM và JAR có thể được phân giải theo metadata

Client yêu cầu `1.4.0-SNAPSHOT`. Maven đọc `maven-metadata.xml` để xác định timestamped snapshot. Nếu group và member có metadata khác nhau, resolver có thể chọn filename hoặc timestamp khác mong đợi.

Điều tra từng request:

- Request metadata ở group.
- Metadata trong từng hosted/proxy member.
- Request JAR timestamped tương ứng.
- Outbound request nếu proxy cần cập nhật metadata.
- Digest của JAR đã được client tải.

Không chỉ kiểm tra version directory hoặc một URL snapshot tự ghép không có timestamp.

### 12.3. npm: metadata và tarball

npm client có thể tải metadata package trước rồi lấy tarball theo URL trong metadata. Metadata và tarball là những request riêng, có thể chịu cache age và kết quả member khác nhau. Ghi lại package/version, registry URL, metadata response, trường tarball URL/integrity, request tarball, request/outbound logs và hash của tarball.

Đừng suy tarball lấy từ upstream chỉ vì metadata chứa URL công khai: Nexus có thể phục vụ metadata qua proxy rồi client dùng URL được rewrite hoặc xử lý theo cấu hình registry.

### 12.4. Docker: tag, manifest và layer

Docker client có thể yêu cầu manifest/tag, sau đó tải config và nhiều layer blob. Mỗi request cần được xem như một phần của chuỗi; group/proxy có thể xử lý manifest và blobs theo các lần tra riêng.

Thu thập image path/tag, manifest digest, media type/platform, request sequence của manifest/config/blob, connector/reverse-proxy mapping và digest layer. **Một tag response thành công không xác định nguồn của mọi layer**. Với multi-platform, image index trỏ tới manifest của từng kiến trúc; kiểm chứng theo digest đã deploy.

## 13. Invalidate Cache: khi nào dùng?

Sonatype có chức năng **Invalidate Cache**. Nó làm hết hạn các giá trị Maximum Metadata Age/Maximum Component Age và xóa kết quả negative cache để proxy kiểm tra remote trong lần truy cập sau. Tài liệu cũng lưu ý thao tác này không xóa các component đã cache khỏi local storage.

| Triệu chứng | Có cân nhắc invalidate? | Lý do |
|---|---|---|
| Upstream vừa publish nhưng proxy vẫn báo not found | Có, sau khi xác minh remote/cache | Negative cache hoặc metadata age cũ |
| Group lấy metadata cũ | Có thể; xem ảnh hưởng group member | Group invalidate có thể tác động cache metadata của member |
| JAR cache sai checksum hoặc nghi tampering | Không coi invalidate là cách chữa bytes | Phải giữ evidence, xác định nguồn và xử lý incident |
| Hosted chứa release sai | Không | Invalidate proxy cache không sửa hosted |
| Search index thiếu kết quả | Không nhất thiết | Có thể cần rebuild/repair index |
| Upstream đang outage | Không mặc định | Invalidate có thể tạo request remote và biểu hiện lỗi rõ hơn |

Trước khi thao tác production:

1. Xác minh repository đích và phạm vi group/member.
2. Lưu log và checksum hiện tại.
3. Xác định cache symptom: metadata age, component age hay not-found cache.
4. Cân nhắc refresh có kiểm soát.
5. Kiểm tra outbound log, metadata và digest của bytes trả về sau thao tác.

Không xóa blob thủ công, không dọn cache bằng filesystem và không dùng rebuild index thay cho cache invalidation.

## 14. Checklist điều tra theo thứ tự

1. **Đóng băng bằng chứng client:** GAV/package/image, URL, thời gian, HTTP status và hash file nhận được.
2. **Loại trừ local cache:** kiểm tra Maven/Gradle/npm/Docker cache; chứng minh request có tới Nexus.
3. **Định vị endpoint inbound:** request.log/reverse proxy log cho biết group/member URL thực tế.
4. **Đọc cấu hình group:** member list/order, trạng thái và thời điểm thay đổi.
5. **Tra từng member:** hosted/proxy/child group qua Search/Components/Assets API hoặc Browse.
6. **Kiểm tra proxy:** remote URL, cache age, negative cache, online/blocked status và outbound log.
7. **Đối chiếu content:** path/classifier/version/digest; Docker kiểm tra manifest/index; npm kiểm tra tarball integrity.
8. **Kiểm tra permission/routing:** account, privilege group/member, routing rule trên proxy.
9. **Kết luận theo mức tin cậy:** nói rõ điều đã chứng minh và điều log không đủ chứng minh.
10. **Khắc phục có kiểm soát:** sửa group order/namespace/policy/cache khi đã có bằng chứng trước/sau.

### 14.1. Mẫu incident record

~~~yaml
incident:
  id: "ARTIFACT-SOURCE-EXAMPLE-001"
  observedAt: "2026-11-30T10:14:22+07:00"
  client:
    tool: "Maven"
    url: "https://nexus.example.org/repository/maven-public/..."
    userAgent: "Apache-Maven"
    status: 200
    receivedSha256: "ACTUAL_SHA256_FROM_INVESTIGATION"
  component:
    format: "maven2"
    coordinate: "com.acme.billing:billing-sdk:1.4.0"
    asset: "billing-sdk-1.4.0.jar"
  group:
    name: "maven-public"
    membersAtObservedTime:
      - "maven-releases"
      - "maven-snapshots"
      - "maven-central-proxy"
  candidateSource:
    repository: "maven-releases"
    evidence:
      - "member search result"
      - "asset digest comparison"
      - "request/outbound log correlation"
  conclusion:
    status: "verified"
    confidence: "high"
    notes: "Thay bằng bằng chứng thu thập được."
~~~

Đây là phiếu điều tra nội bộ, không phải Nexus API payload. Không ghi token/password/private key. Chỉ chọn trạng thái `verified` khi bằng chứng phù hợp, không chỉ vì asset đang có ở một member hiện tại.

## 15. Bài thực hành: xác định nguồn Maven qua group

**Môi trường lab:**

~~~text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-snapshots (hosted)
  3. maven-central-proxy (proxy)

GAV:
com.acme.training:origin-lab:0.1.0
~~~

Không sử dụng production repository hoặc ghi đè version thực.

### Bài A — Kiểm tra trạng thái ban đầu

1. Gọi endpoint group cho POM và JAR.
2. Ghi thời gian, status, bytes và checksum từng file.
3. Trong Nexus UI, ghi member order của `maven-public`.
4. Dùng Search API tìm GAV trong từng member riêng biệt.
5. So sánh path, checksum và metadata.
6. Đọc request.log; nếu có proxy request, đối chiếu outbound-request.log.

### Bài B — Thử hosted trước proxy

1. Publish component lab chỉ vào `maven-releases`.
2. Xác nhận API/Browse thấy asset trong hosted.
3. Tải qua group và so checksum với hosted.
4. Giải thích vì sao member content + order + checksum mạnh hơn việc chỉ thấy HTTP 200 group.

### Bài C — Thử proxy cache

1. Chọn artifact test có sẵn ở upstream được phép truy cập.
2. Yêu cầu qua `maven-central-proxy` lần đầu; lưu outbound log và checksum.
3. Yêu cầu lại; so request logs/outbound logs để nhận biết có request upstream mới không.
4. Kiểm tra Maximum Component Age/Maximum Metadata Age và giải thích kết quả.
5. Không xóa cache hoặc đổi policy production chỉ để tạo cache miss.

### Bài D — Thử xung đột cùng GAV trong lab (nếu upstream test cho phép)

Không đưa GAV công ty đang dùng lên public upstream. Dùng coordinate lab riêng, kiểm tra cách group chọn member nếu hai nguồn có cùng component/path. So sánh checksum để phát hiện bytes khác. Gỡ cấu hình thử nghiệm theo quy trình môi trường lab.

### Tiêu chí PASS

| Tiêu chí | PASS khi người học... |
|---|---|
| Group | Đọc đúng member list và order |
| Request evidence | Phân tích inbound request, không suy origin từ URL group |
| Proxy | Phân biệt cache hit/miss và upstream fetch |
| API | Tra asset ở member cụ thể và xử lý pagination |
| Integrity | So checksum/hash đúng asset |
| Routing | Giải thích Routing Rule áp dụng cho proxy, không thay group order |
| Troubleshooting | Chọn đúng cache invalidation hoặc sửa group/permission |
| Kết luận | Nêu mức tin cậy và giới hạn bằng chứng |

## 16. Câu hỏi tự kiểm tra

1. **Client tải từ `maven-public`; có thể khẳng định artifact đến từ `maven-releases` không?** Không, cần kiểm tra member và evidence.
2. **Nexus chọn member nào khi nhiều nơi có cùng component?** Theo thứ tự member, trả match đầu tiên theo cơ chế group/format.
3. **Hosted đứng đầu có bảo đảm request lịch sử lấy từ hosted?** Không; cần cấu hình và log tại thời điểm đó, path cụ thể có thể khác.
4. **request.log cho biết điều gì?** Request inbound, user/IP, URL, status, bytes và response time tùy cấu hình.
5. **Không thấy outbound log có nghĩa chắc chắn hosted hit?** Không; proxy cache hit cũng không cần upstream.
6. **outbound-request.log giúp điều tra gì?** Request từ Nexus tới remote/upstream, status và thời gian phản hồi.
7. **Proxy trả 404 dù upstream vừa publish có thể do đâu?** Negative cache hoặc metadata age cũ, ngoài lỗi path/permission.
8. **Routing Rule quyết định điều gì?** Cho phép/chặn path khi proxy truy cập remote.
9. **Routing Rule có đổi thứ tự group không?** Không.
10. **Nên query Search API trên group hay member?** Có thể query cả hai, nhưng để xác định nơi lưu cần query từng member.
11. **Invalidate Cache có xóa component đã cache?** Không theo mô tả chức năng; thao tác làm hết hạn cache age và negative cache, cập nhật metadata.
12. **Một GAV có thể có kết quả khác giữa hai asset?** Có; hosted có thể chứa POM nhưng thiếu JAR trong khi proxy phục vụ JAR.
13. **Docker tag trả 200 có xác định nguồn mọi layer?** Không; cần đối chiếu manifest/index digest và layer requests.
14. **Search result có download URL group nghĩa asset lưu tại group?** Không; đọc trường repository và truy vấn member.
15. **Khi nào kết luận nguồn có độ tin cậy cao?** Khi request, group config tại thời điểm đó, member content, outbound/cache evidence và digest nhất quán.

## Tài liệu tham khảo Sonatype chính thức

- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group, quyền qua group và member order.
- [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): thứ tự member và ảnh hưởng metadata.
- [Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): tránh proxy trùng, sử dụng group và hiệu năng.
- [Search API](https://help.sonatype.com/en/search-api.html): tìm components/assets, repository filter và pagination.
- [API Reference](https://help.sonatype.com/en/api-reference.html): schema/endpoint của version đang chạy.
- [Logging](https://help.sonatype.com/en/logging.html): request.log, outbound-request.log, audit log.
- [Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, negative cache, metadata và search index.
- [Routing Rules](https://help.sonatype.com/en/routing-rules.html): BLOCK/ALLOW, regex và áp dụng trên proxy repository.
- [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html): xem repository, type, format, status và Browse content.
- [Auditing](https://help.sonatype.com/en/auditing.html): lịch sử thay đổi cấu hình và asset/component khi auditing được bật.

*Đường dẫn, repository names, GAV, timestamps, response logs và checksum trong bài là ví dụ. Các trường log, API search và khả năng theo edition có thể khác theo phiên bản Nexus. Khi điều tra production, đối chiếu tài liệu/API Reference trên đúng instance và ghi lại bằng chứng tại thời điểm request.*
