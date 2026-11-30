# Điều chỉnh cache dựa trên độ mới và độ ổn định nguồn

> **Chương:** Hiệu năng  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích cache freshness khác retention/cleanup và cache eviction như thế nào.
2. Phân biệt Maximum Component Age, Maximum Metadata Age và Negative Cache TTL.
3. Chọn cache age dựa trên tính bất biến của artifact và tần suất metadata thay đổi ở upstream.
4. Cân bằng freshness, cache hit ratio, outbound requests và khả năng upstream bị rate limit.
5. Nhận biết tác động của cache ở proxy repository, group repository và client package manager.
6. Dùng Invalidate Cache đúng lúc và hiểu dữ liệu nào bị ảnh hưởng.
7. Thiết kế phép đo trước/sau thay đổi, xử lý cache stale và tránh invalidation gây tải đột biến.

## 1. Cache freshness là gì?

Nexus proxy repository lưu nội dung lấy từ remote repository để phục vụ các request tiếp theo. Khi có request, Nexus kiểm tra cache cục bộ; nếu nội dung có sẵn và còn hợp lệ theo cache settings, Nexus có thể trả từ local storage. Khi cache cần được kiểm tra lại, Nexus liên hệ upstream để xác minh/cập nhật theo semantics của format.

Cache freshness là câu hỏi: **Nexus có nên tiếp tục tin dữ liệu đã cache, hay cần hỏi upstream để kiểm tra thay đổi?** Đây khác với retention:

| Khái niệm | Câu hỏi | Cơ chế |
| --- | --- | --- |
| Cache freshness | Khi nào kiểm tra upstream để biết component/metadata có mới không? | Maximum Component Age, Maximum Metadata Age |
| Negative cache | Bao lâu giữ kết quả “không tìm thấy” trước khi hỏi lại upstream? | Not Found Cache TTL |
| Retention/cleanup | Component nào được giữ hoặc xóa khỏi repository? | Cleanup policy/task |
| Blob storage compaction | Khi nào thu hồi dung lượng vật lý sau khi nội dung bị xóa? | Compact blob store |
| Client cache | Package manager/OS giữ bản sao riêng trong bao lâu? | Cấu hình Maven, Gradle, npm, Docker hoặc client khác |

Giảm Maximum Component Age không xóa component đã cache; nó làm Nexus kiểm tra remote sớm hơn khi có request tiếp theo. Ngược lại, cleanup policy loại nội dung theo điều kiện retention, không phải cơ chế refresh metadata.

## 2. Ba thông số cache chính của proxy repository

Nexus cung cấp các cấu hình cache quan trọng trên proxy repository:

| Setting | Áp dụng cho | Ý nghĩa |
| --- | --- | --- |
| Maximum Component Age | Component/file đã cache | Tuổi tối đa trước khi Nexus kiểm tra remote xem component có được redeploy/đổi hay không |
| Maximum Metadata Age | Metadata như package index, version list hoặc metadata file theo format | Thời gian chờ trước khi lấy metadata mới từ remote |
| Not Found Cache TTL | Kết quả component không tồn tại (404) | Bao lâu giữ kết quả “không có” trước khi thử remote lại |

Các giá trị được nhập bằng **phút**. Ví dụ `1440` phút tương đương 24 giờ. Default phổ biến của nhiều proxy repository là 1440 phút, nhưng cấu hình thực tế cần xem trên từng repository và version/format.

### 2.1. Maximum Component Age

Setting này điều khiển khi nào Nexus kiểm tra remote về một component đã cache. Theo tài liệu Sonatype:

- Giá trị dương, ví dụ `1440`: chỉ hỏi remote khi cached component cũ hơn số phút đã đặt.
- `0`: yêu cầu kiểm tra remote mỗi lần request component, làm tăng outbound request và có thể giảm lợi ích cache.
- `-1`: tắt kiểm tra remote đối với component đã redeploy; nội dung được xem là immutable theo giả định của policy.

Giá trị `-1` chỉ phù hợp khi upstream thực sự tuân thủ immutability và tổ chức chấp nhận không tự động phát hiện nội dung bị thay tại cùng tọa độ. Không dùng cho nguồn hay repository cho phép ghi đè cùng path/version nếu freshness là yêu cầu.

### 2.2. Maximum Metadata Age

Metadata có thể thay đổi thường xuyên hơn binary artifact. Ví dụ Maven `maven-metadata.xml`, npm package metadata hoặc danh sách version có thể cập nhật khi upstream publish release mới.

Giảm Maximum Metadata Age làm Nexus kiểm tra metadata thường xuyên hơn, giúp version mới xuất hiện sớm hơn nhưng tăng request tới remote. Tăng giá trị làm giảm outbound traffic và tăng khả năng dùng metadata cũ lâu hơn.

Tài liệu Sonatype nêu đối với component metadata, Nexus dùng giá trị lớn hơn giữa Maximum Component Age và Maximum Metadata Age trước khi recheck. Vì thế, chỉ giảm metadata age mà component age vẫn rất lớn có thể không tạo hiệu quả refresh như mong đợi trong trường hợp metadata được xử lý theo quy tắc đó. Hãy kiểm tra behavior theo format và version hiện tại.

### 2.3. Negative cache (Not Found Cache)

Khi client hỏi một package/version chưa tồn tại, upstream có thể trả 404. Nexus có thể cache kết quả Not Found để không liên tục gọi upstream cho cùng component.

Negative cache hữu ích khi:
- Consumer liên tục hỏi một tọa độ không có thật.
- Build tool retry nhiều lần cho package/version sai.
- Upstream public có rate limit hoặc bảo vệ chống request quá mức.

Nhưng negative cache có thể làm version vừa được publish ở upstream chưa xuất hiện ngay qua proxy. Khi upstream thường xuyên có release mới, giảm Not Found TTL có thể rút ngắn thời gian chờ; đổi lại, các tọa độ không tồn tại có thể tạo thêm outbound traffic.

Negative cache TTL độc lập với Maximum Component Age và Metadata Age. Hãy điều chỉnh theo pattern tìm package/version mới và tỷ lệ request 404 thay vì đặt thấp nhất một cách mặc định.

## 3. Độ ổn định của nguồn quyết định cache age

Cache policy nên dựa trên behavior thực tế của upstream, không chỉ format name:

| Kiểu nguồn | Đặc điểm | Hướng cache |
| --- | --- | --- |
| Immutable release repository | Một version/path không được ghi đè | Component age dài hoặc `-1` có thể hợp lý; metadata age theo tốc độ phát hành |
| Mutable snapshot repository | Cùng tọa độ snapshot có thể trỏ tới build mới | Component/metadata recheck thường xuyên hơn |
| Public package registry | Package release thường bất biến, metadata có thể cập nhật | Component age dài hơn metadata age trong nhiều trường hợp |
| Internal staging feed | Version mới xuất hiện thường xuyên, index cập nhật liên tục | Metadata age và negative TTL thấp hơn theo nhu cầu |
| Vendor repository có hành vi không ổn định | Nội dung/metadata có thể thay đổi hoặc bị gỡ | Cần recheck phù hợp, pin digest và lưu bản quan trọng nội bộ |
| Upstream hay rate limit/gián đoạn | Request remote đắt hoặc dễ thất bại | Cache dài hơn nếu policy freshness cho phép; giám sát stale risk |

Không mặc định public registry luôn bất biến hoặc mọi repository nội bộ đều mutable. Xác minh deployment policy, quy tắc version, metadata update cadence và thỏa thuận upstream.

### 3.1. Immutable artifact và mutable metadata

Ví dụ với Maven:

- JAR/POM của release `org.example:payment-api:2.4.1` nên không thay đổi sau publish.
- `maven-metadata.xml` có thể đổi khi version mới được publish hoặc snapshot metadata cập nhật.

Trong trường hợp này, có thể giữ component cache lâu hơn nhưng refresh metadata thường xuyên hơn. Tuy nhiên, behavior cụ thể phụ thuộc cách Nexus áp dụng hai age values và Maven/group metadata caching. Cần test trực tiếp với repository topology đang dùng.

### 3.2. Snapshot và prerelease

Snapshot thường có khả năng thay đổi, do đó `Maximum Component Age = -1` có thể làm client tiếp tục nhận nội dung cũ theo cache policy. Nếu downstream build cần snapshot mới nhanh, cân nhắc component/metadata age thấp và kiểm tra cách format biểu diễn timestamped snapshot.

Với prerelease hoặc feed nội bộ, kiểm tra cả metadata version index và binary download. Một version xuất hiện trong index nhưng asset chưa có đầy đủ có thể khiến consumer fail khi tải.

## 4. Cân bằng freshness và hiệu năng

Mỗi lần cache cần revalidate hoặc fetch metadata có thể tạo request outbound. Chính sách quá ngắn làm tăng:

- Request tới upstream và khả năng bị rate limit.
- Latency của build khi request phải chờ remote.
- Phụ thuộc vào khả năng sẵn sàng/DNS/TLS của upstream.
- Tải lên Nexus, network và remote service.

Chính sách quá dài làm tăng:

- Độ trễ trước khi thấy version mới.
- Thời gian phục vụ metadata cũ.
- Rủi ro không phát hiện nội dung bị thay ở nguồn mutable.
- Thời gian giữ kết quả 404 cũ dù component đã được publish.

Đánh giá bằng trade-off:

~~~mermaid
flowchart TD
    A["Chọn cache age"] --> B{"Upstream immutable?"}
    B -->|Có| C["Component age dài hơn"]
    B -->|Không / chưa rõ| D["Component recheck thường xuyên hơn"]
    C --> E{"Metadata thay đổi thường xuyên?"}
    D --> E
    E -->|Có| F["Giảm metadata age theo nhu cầu"]
    E -->|Không| G["Giữ metadata age dài hơn"]
    F --> H["Đo cache hit, remote requests, freshness delay"]
    G --> H
    H --> I["Điều chỉnh theo baseline và upstream limits"]
~~~

Không tối ưu chỉ theo cache hit ratio. Cache hit cao nhưng version mới không xuất hiện trong thời hạn release cần thiết có thể không đạt yêu cầu. Ngược lại, metadata age bằng 0 có thể gây request storm trên feed có nhiều client.

## 5. Ví dụ ma trận cấu hình ban đầu

Bảng sau chỉ là điểm xuất phát để thử nghiệm, không phải default bắt buộc:

| Loại proxy | Component age | Metadata age | Negative TTL | Lý do |
| --- | ---: | ---: | ---: | --- |
| Public Maven release | Dài hoặc `-1` nếu immutable được bảo đảm | 60–1440 phút tùy yêu cầu version discovery | Theo 404 rate; thường không cần quá thấp | Binary release ổn định, metadata có thể cập nhật |
| Maven snapshots | 0–60 phút trong môi trường cần snapshot mới nhanh | 0–60 phút | Thấp nếu snapshot vừa được tạo | Snapshot có thể thay đổi liên tục |
| npm public proxy | Dài hơn với tarball immutable | Thấp hơn nếu cần thấy version/dist-tag mới nhanh | 15–60 phút tùy package churn | Package metadata/dist-tags thường thay đổi |
| Internal staging feed | Thấp, theo release cadence | Thấp | Thấp | Version được publish thường xuyên |
| Upstream không ổn định/rate limited | Dài hơn nếu chấp nhận stale | Chọn theo freshness requirement | Tránh retry 404 quá dày | Giảm phụ thuộc remote và request storm |

Trước khi triển khai, xác nhận cấu hình hỗ trợ trên format/repository cụ thể. Ví dụ trên không có nghĩa tất cả format sử dụng cả ba setting theo cùng semantics.

## 6. Negative cache và vấn đề version mới chưa xuất hiện

Một kịch bản phổ biến:

1. CI job A hỏi `com.acme:shared-lib:3.1.0` trước khi release được publish.
2. Upstream trả 404; Nexus lưu kết quả Not Found.
3. Release pipeline publish `3.1.0` lên upstream.
4. CI job B tiếp tục hỏi qua proxy nhưng vẫn nhận 404 cho tới khi negative cache hết hạn hoặc được invalidate.

Cách xử lý:
- Xác nhận component đã tồn tại trực tiếp ở upstream.
- Kiểm tra repository Not Found cache TTL và thời điểm ghi cache.
- Dùng Invalidate Cache khi cần refresh ngay theo runbook, hoặc chờ TTL hết.
- Xác minh consumer query qua proxy sau invalidation.

Không giảm TTL toàn bộ proxy chỉ để sửa một package publish race nếu invalidation có scope nhỏ hơn và phù hợp. Đồng thời xem lại thứ tự pipeline để build consumer không hỏi package trước khi publish hoàn tất.

## 7. Invalidate Cache: làm mới có chủ đích

Repository Actions → **Invalidate Cache** dùng để làm hết hạn các cache age đối với component/metadata, purge Not Found cache và làm mới group member metadata/cache theo mô tả Sonatype.

Điều quan trọng:

- Invalidate Cache không tải lại toàn bộ component ngay lập tức.
- Nó không xóa component đã cache khỏi local storage.
- Nội dung được kiểm tra/lấy lại khi request tiếp theo tới.
- Invalidation group repository có thể tác động các proxy/hosted members và cache dữ liệu như Maven metadata.

Vì vậy, invalidate là hành động yêu cầu refresh ở lần truy cập sau, không phải clear storage hoặc cleanup repository.

### 7.1. Khi nào nên invalidate?

- Một version mới đã được publish nhưng proxy vẫn trả kết quả Not Found.
- Metadata upstream đã thay đổi và release pipeline cần nhìn thấy ngay.
- Sau thay đổi được phê duyệt ở upstream, cần ép kiểm tra lại metadata.
- Điều tra một trạng thái cache stale đã được xác nhận.

Không invalidate định kỳ quá dày nếu chưa có số liệu. Nhiều consumer đồng thời sau invalidation có thể tạo đợt cache miss và outbound fetch lớn.

### 7.2. Group cache và member repositories

Group endpoint có thể cache metadata tổng hợp hoặc phản ánh member behavior. Invalidate group có thể ảnh hưởng cache của members; cần đọc mô tả Sonatype và đánh giá scope trước khi thao tác.

Với Maven, metadata đã merge ở group có thể gây tình huống proxy member đã refresh nhưng group vẫn trả metadata cũ. Phải xác định cache nằm ở proxy, group hay client Maven trước khi invalidation.

## 8. Đo cache hit/miss và outbound load

Trước khi thay đổi, thu thập baseline:

| Chỉ số | Cách sử dụng |
| --- | --- |
| Inbound requests | Số request client gửi vào Nexus |
| Outbound/upstream requests | Số request Nexus gửi tới remote |
| Cache hit/miss | Tỷ lệ request được đáp ứng từ cache so với cần upstream |
| Bytes inbound/outbound | Dung lượng tải xuống/tải lên qua proxy |
| Metadata refresh count | Tần suất metadata được revalidate |
| 404/negative-cache hits | Tần suất component không tồn tại được hỏi lại |
| Latency p50/p95/p99 | Độ trễ consumer và remote fetch |
| Upstream errors/rate limit | Timeout, 429, 5xx hoặc DNS/TLS failures |

Không phải mọi metric cache hit/miss đều được expose sẵn trên mọi Nexus version. Sonatype có hướng dẫn tính cache hit/miss cho proxy-node architecture từ các số liệu inbound/outbound trên metrics endpoint. Nếu instance không expose metric trực tiếp, có thể suy ra qua request logs, proxy logs hoặc edge telemetry, nhưng phải ghi rõ cách tính và giới hạn.

Ví dụ tỷ lệ hit ước lượng:

\[\text{Hit Ratio} = \frac{\text{Requests served from cache}}{\text{Total eligible requests}} \times 100\%\]

Không dùng tổng request inbound làm mẫu số nếu metric outbound có nhiều loại request khác hoặc một request client tạo nhiều remote calls. Định nghĩa tập request tương ứng trước khi so sánh.

## 9. Cache settings theo từng hệ sinh thái

### 9.1. Maven

Maven cần phân biệt component artifacts với metadata. Release JAR/POM thường immutable; `maven-metadata.xml` và SNAPSHOT metadata có thể đổi khi version mới hoặc snapshot mới được publish.

Kiểm tra:
- Maven proxy `Maximum Component Age` và `Maximum Metadata Age`.
- Snapshot policy upstream có cho phép redeploy cùng snapshot coordinate không.
- Group có chứa trực tiếp proxy member không.
- Client Maven có cache metadata riêng hoặc offline mode không.
- Sau refresh, chạy `mvn -U` trong test client để chủ động kiểm tra update phía Maven; `-U` không thay thế Nexus cache invalidation.

**Cảnh báo version:** Sonatype release notes nêu một issue ở Nexus Repository 3.90.0–3.92.x: một số flat Maven group có proxy repository là direct members có thể phục vụ merged `maven-metadata.xml` đã cache vô thời hạn dù proxy metadata age bằng 0. Tài liệu ghi hướng xử lý là nâng cấp lên 3.93.0; workaround trong thời gian chờ là invalidate cache group bằng API phù hợp. Kiểm tra release notes của đúng bản trước khi kết luận đây là nguyên nhân.

### 9.2. npm

npm có package metadata, version list và dist-tags như `latest`; tarball thường được coi là nội dung version cụ thể. Nếu metadata age quá dài, package version hoặc dist-tag mới có thể chưa xuất hiện dù package đã có.

Test bằng `npm view` qua proxy/group và download đúng version. Khi vừa publish, kiểm tra upstream trước, rồi xem negative cache hoặc metadata cache của proxy/group. Không giả định `npm cache clean` trên client sẽ xóa cache ở Nexus.

### 9.3. NuGet

NuGet proxy có metadata/search và package content flow. Một package/version 404 được cache có thể tiếp tục không hiển thị sau khi upstream đã có package. Kiểm tra source URL, v2/v3 endpoint và Not Found TTL.

### 9.4. Docker/OCI

Docker registry có manifest, tag list và blob/layer. Tag có thể mutable; digest content-addressed ổn định hơn. Tách nhu cầu refresh tag/manifest khỏi cache blob layer bất biến khi đánh giá behavior theo repository format/version.

### 9.5. PyPI, Go và Raw

PyPI có project/version metadata và wheel/sdist; Go có module version metadata và module zip; Raw thường không có metadata resolution tiêu chuẩn. Cache setting cụ thể và khả năng áp dụng phụ thuộc repository recipe. Kiểm tra từng format qua client thật, không áp dụng một ma trận Maven cho tất cả.

## 10. Quan hệ giữa Nexus cache và client cache

Request có thể đi qua nhiều lớp cache:

~~~mermaid
flowchart LR
    C["Maven/npm/Docker client cache"] --> N["Nexus group"]
    N --> P["Nexus proxy cache"]
    P --> U["Remote upstream"]
~~~

Xóa hoặc refresh một lớp không tự động làm mới các lớp khác. Ví dụ:

- Maven local repository có thể giữ artifact/metadata theo local cache policy.
- npm client có cache content-addressable riêng.
- Docker daemon giữ image layers và tag mapping cục bộ.
- Nexus proxy có component/metadata/negative cache.
- HTTP proxy/CDN phía trước Nexus có thể cache thêm response.

Khi điều tra stale result, kiểm tra lớp nào trả dữ liệu. Thử bằng client/workspace sạch hoặc truy vấn trực tiếp endpoint được phép để loại trừ local cache. Không xóa toàn bộ cache production nếu chưa xác định nguồn stale.

## 11. Thay đổi cache settings có kiểm soát

Quy trình đề xuất:

1. Chọn một proxy repository và ghi lại giá trị hiện tại.
2. Xác định upstream có immutable release, mutable snapshot hay metadata churn.
3. Thu thập baseline request rate, hit/miss, latency, 404, outbound traffic và rate-limit.
4. Đặt giả thuyết: ví dụ giảm metadata age giúp thấy release mới nhanh hơn.
5. Thay đổi một thông số mỗi lần trên repository thử nghiệm.
6. Chờ cache age có hiệu lực hoặc invalidate cache có chủ đích.
7. Test bằng đúng package client và version đã pin.
8. Đo outbound requests, latency, freshness delay và error rate sau thay đổi.
9. Nếu upstream bị quá tải hoặc không có lợi ích freshness, rollback giá trị cũ.
10. Ghi owner, lý do, phạm vi, thời điểm và review date.

### 11.1. Tránh refresh storm

Khi nhiều repository/client cùng cần metadata mới, đặt age quá thấp hoặc invalidate cùng lúc có thể tạo burst request lên upstream. Giảm rủi ro bằng cách:

- Thử trên một proxy trước và rollout theo nhóm.
- Không invalidate đồng loạt tất cả repository trong giờ build cao điểm.
- Theo dõi 429/5xx và remote latency.
- Đặt timeout/retry có backoff ở client.
- Giữ metadata age đủ dài cho nguồn ổn định.
- Tối ưu pipeline để publish upstream/internal package trước khi consumer resolve.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Package mới chưa xuất hiện | Metadata age hoặc negative cache còn hiệu lực | Xác nhận upstream, kiểm tra TTL và invalidate phù hợp |
| Nexus trả component cũ | Component age dài, nguồn cho phép redeploy | Xác minh upstream digest và component age |
| Build chậm sau khi giảm metadata age | Nexus hỏi upstream thường xuyên hơn | Đo outbound rate, latency và cache hit/miss |
| Upstream trả 429 | Refresh quá thường xuyên hoặc nhiều client miss cùng lúc | Tăng age hợp lý, giảm burst, kiểm tra upstream policy |
| 404 kéo dài sau publish | Negative cache hoặc sai repository/source | Kiểm tra Not Found TTL, path/version và hosted/group topology |
| Invalidate không làm file được tải lại ngay | Invalidate chỉ expire cache; request sau mới kích hoạt refresh | Thực hiện request test và xem proxy logs |
| Group trả metadata cũ | Group merged metadata/client cache hoặc version-specific behavior | Kiểm tra group member, invalidate group/client cache; xem release notes |
| Local Maven vẫn resolve version cũ | Maven local metadata/cache/offline mode | Test workspace sạch hoặc `mvn -U` |
| Download từ proxy thất bại khi upstream down | Cache miss hoặc cache cần revalidate | Xem component đã cache, stale policy và upstream health |
| Cache hit ratio giảm đột ngột | Invalidation hàng loạt, node mới, cleanup hoặc key diversity | Đối chiếu task, traffic và warm-up state |

### 12.1. Runbook khi version mới chưa xuất hiện

1. Xác nhận package/version tồn tại trực tiếp tại upstream bằng client hoặc nguồn độc lập.
2. Xác định Nexus proxy/group endpoint mà consumer gọi.
3. Kiểm tra Negative Cache TTL và metadata age/component age.
4. Kiểm tra group membership và merged metadata nếu là Maven/npm.
5. Dùng Invalidate Cache đúng repository nếu cần refresh ngay.
6. Tạo một request test sau invalidation để kích hoạt fetch.
7. Xác minh component và asset được trả đúng; ghi outbound request và latency.
8. Nếu vẫn stale, kiểm tra client cache và version-specific bug/release notes.

## 13. Bài thực hành: chọn cache age cho nguồn ổn định và nguồn biến động

**Bối cảnh:** Nexus có hai proxy repository: `maven-central-proxy` trỏ tới public Maven release repository; `team-snapshot-proxy` trỏ tới feed snapshot nội bộ. Developer phàn nàn version mới ở snapshot feed xuất hiện chậm, trong khi public upstream có giới hạn request.

### Nhiệm vụ A — đo hiện trạng
1. Ghi Maximum Component Age, Maximum Metadata Age và Not Found Cache TTL của cả hai proxy.
2. Thu thập 7 ngày request inbound/outbound, latency, 404 và remote errors.
3. Chọn một release immutable và một snapshot mutable làm test fixture.
4. Ghi thời điểm publish fixture trên upstream và thời điểm Nexus proxy trả version mới.

### Nhiệm vụ B — đề xuất policy
1. Giữ component cache dài cho nguồn release immutable nếu policy redeploy được đảm bảo.
2. Đặt metadata age theo yêu cầu thấy version mới của public repository; cân nhắc upstream rate limit.
3. Đặt component/metadata age và negative TTL thấp hơn cho snapshot feed nếu cần freshness nhanh.
4. Giải thích trade-off request volume, latency và stale window.
5. Không áp dụng một bộ giá trị cho cả hai nguồn.

### Nhiệm vụ C — kiểm chứng
1. Publish version mới trên upstream snapshot test feed.
2. Query qua proxy trước khi hết TTL và ghi nhận behavior.
3. Thực hiện Invalidate Cache trong lab.
4. Gửi lại request và quan sát metadata fetch.
5. So sánh với client local cache đã tồn tại và workspace sạch.
6. Tính hit ratio/outbound ratio theo định nghĩa metric của lab.
7. Mô phỏng upstream 429/timeout và điều chỉnh lại age.

### Nhiệm vụ D — rollout và rollback
1. Chọn một proxy pilot.
2. Thay một cache setting mỗi lần.
3. Theo dõi ít nhất một chu kỳ build/release đại diện.
4. So sánh freshness delay, upstream request rate, 404 và latency.
5. Nếu không đạt mục tiêu, khôi phục giá trị ban đầu.
6. Ghi lại setting cuối và owner review.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Proxy repository | Tên, format, remote URL |
| Source stability | Immutable/mutable, release/snapshot |
| Cache settings | Component age, metadata age, negative TTL (phút) |
| Baseline | Inbound/outbound, hit/miss, latency, 404, 429 |
| Freshness target | Thời gian tối đa để thấy version mới |
| Change | Giá trị trước/sau và lý do |
| Invalidation | Repository, thời điểm và request kích hoạt refresh |
| Verification | Client, version, metadata và artifact digest |
| Result | Freshness delay, upstream load, error rate |
| Rollback | Giá trị cũ, owner và điều kiện kích hoạt |

### Câu hỏi tự đánh giá
1. Cache freshness khác retention và cleanup như thế nào?
2. Maximum Component Age điều khiển hành vi gì?
3. Maximum Metadata Age ảnh hưởng version discovery ra sao?
4. Giá trị `-1` và `0` của Maximum Component Age có ý nghĩa gì?
5. Negative cache giúp giảm request nào và tạo stale behavior nào?
6. Vì sao immutable release và snapshot cần cache policy khác nhau?
7. Khi nào metadata age thấp có thể tăng request upstream đáng kể?
8. Invalidate Cache có xóa component đã tải không?
9. Vì sao group metadata cache có thể khác cache ở proxy member?
10. Cache hit ratio cần định nghĩa mẫu số và phạm vi thế nào?
11. Làm thế nào loại trừ client-local cache khi kiểm tra stale result?
12. Cần đo gì trước/sau khi thay cache age để xác nhận hiệu quả?

## 14. Ghi nhớ

- Cache age quyết định **khi nào Nexus hỏi lại upstream**; cleanup/retention quyết định nội dung nào bị xóa khỏi repository.
- Maximum Component Age áp dụng cho component đã cache; Maximum Metadata Age áp dụng cho metadata; Negative Cache TTL lưu kết quả Not Found.
- Các giá trị tính bằng phút. Component age `0` buộc kiểm tra remote mỗi request; `-1` tắt recheck component theo cơ chế được tài liệu mô tả.
- Nguồn immutable phù hợp cache component dài hơn; metadata có thể cần refresh nhanh hơn; snapshot/mutable feed cần freshness ngắn hơn.
- Metadata age hoặc negative TTL quá thấp có thể tăng outbound requests, latency và nguy cơ upstream rate limit.
- Invalidate Cache làm hết hạn cache age và purge Not Found cache; nó không xóa component local hay tải lại ngay cho tới request sau.
- Kiểm tra cache ở proxy, group và client riêng biệt; cache group hoặc local client có thể khiến kết quả vẫn stale sau khi proxy refresh.
- Đo hit/miss, inbound/outbound traffic, freshness delay, 404, 429 và latency trước/sau thay đổi; rollout từng bước và giữ rollback.

## Tài liệu tham khảo

- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html)
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html)
- [Sonatype — Repository Actions / Invalidate Cache](https://help.sonatype.com/en/repository-actions.html)
- [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html)
- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html)
- [Sonatype — Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html)
