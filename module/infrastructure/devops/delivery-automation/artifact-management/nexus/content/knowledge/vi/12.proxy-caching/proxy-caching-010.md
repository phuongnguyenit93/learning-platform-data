# Kiểm tra chính sách cache sau khi thay cấu hình hoặc phiên bản Nexus Repository

## 1. Mục tiêu bài học và bối cảnh

Trong chuỗi build và phát hành, **Sonatype Nexus Repository** thường được đặt giữa Maven, Gradle, npm, Docker và các registry upstream để **cache artifact** nhằm giảm truy cập mạng, tăng độ ổn định và kiểm soát nguồn dependency. Tuy nhiên, cache hiệu quả không có nghĩa lúc nào cũng trả về dữ liệu mới nhất. Sau khi **thay Remote Storage URL, TTL, quyền truy cập, Group member hoặc nâng cấp Nexus**, đội DevOps phải kiểm chứng hành vi cache thực tế, thay vì chỉ nhìn một cấu hình đã được lưu trên giao diện.

Bài thuộc chương **Proxy và cache**. Mục tiêu trực tiếp là **kiểm tra chính sách cache sau khi thay cấu hình hoặc phiên bản** của Nexus Repository:

1. Phân biệt **component cache**, **metadata cache**, **negative/not-found cache**, **client cache** và **upstream/CDN cache**.
2. Hiểu cách dùng **Maximum Component Age**, **Maximum Metadata Age**, **Not Found Cache TTL**, **Blocked** và **Auto Blocking Enabled**.
3. Lập baseline trước khi thay đổi; xây ma trận thử nghiệm **cache hit, miss, refresh, negative cache, upstream outage, Group**.
4. Phân biệt thao tác **Invalidate Cache** với **Rebuild Index**, **cleanup**, xóa blob hay làm sạch cache ở máy client.
5. Chọn ca kiểm thử phù hợp Maven, npm và Docker; đối chiếu response với số lượt request upstream và các mốc thời gian.
6. Đánh giá tác động phiên bản Nexus, phê duyệt thao tác trên production, theo dõi sau rollout và có kế hoạch rollback.

> **Phạm vi:** Hướng dẫn chủ yếu áp dụng cho **Nexus Repository 3 self-hosted**, với ý nghĩa cấu hình dựa trên tài liệu Sonatype tại thời điểm biên soạn (**30/11/2026**). **Nexus One UI** là giao diện mặc định từ dòng **3.98.x**; tên nút/menu có thể khác **Classic UI**, edition và bản cũ. Luôn kiểm tra release notes và cấu hình trên **instance thực tế**.

## 2. Mô hình nhiều lớp: tại sao “tải được file” chưa chứng minh cache đúng?

```mermaid
flowchart LR
    C["Maven / npm / Docker client"] --> LC["Cache ở máy client"]
    LC --> G["Nexus Group"]
    G --> H["Nexus Hosted"]
    G --> P["Nexus Proxy: metadata + component cache"]
    P --> U["Upstream registry / CDN"]
    P --> NEG["Not-found (negative) cache"]
```

Sơ đồ trên là **mô hình khái niệm**; Group không nhất thiết tồn tại cho mọi format và client không bắt buộc truy vấn mạng khi cache cục bộ còn đáp ứng. Đối với các định dạng có Group, client thường đọc từ Group, còn việc kiểm tra chính sách cache cụ thể cần quan sát thêm **Proxy member** và upstream.

| Lớp | Lưu gì? | Kiểu lỗi thường gặp | Cách kiểm chứng |
|---|---|---|---|
| **Client cache** | Maven `~/.m2`, npm cache, Docker local layers/manifests | Client trả bản cũ **không gửi request tới Nexus** | Dùng môi trường test/cache mới và theo dõi request tới Nexus |
| **Nexus Group** | Endpoint tổng hợp; metadata đã hợp nhất/các cache phụ thuộc format | Metadata Group chưa cập nhật member, sai thứ tự member | Gọi cả Group và Proxy member; xem Group members |
| **Proxy component cache** | Nội dung artifact/nhị phân và dữ liệu component đã tải | Binary cũ hoặc revalidation quá thường xuyên | So checksum và upstream requests tại các thời điểm |
| **Proxy metadata cache** | Version list, Maven `maven-metadata.xml`, npm packument, metadata từng format | Có bản mới trên upstream nhưng client chưa thấy | Dùng **canary version** và so metadata upstream/Proxy/Group |
| **Negative cache** | Kết quả “không tìm thấy” từ upstream | Bản vừa publish vẫn báo `404` vì đã cache miss trước đó | Thử request chưa tồn tại → publish upstream → thử trước/sau TTL |
| **Upstream/CDN** | Metadata và binary do registry nguồn cung cấp | CDN trả stale hoặc rate limit làm test sai | So trực tiếp với upstream, dùng logs và tiêu chí tương thích auth |

**Ba câu hỏi độc lập** khi kiểm tra:

- Có tải được artifact đã biết tồn tại không? (**khả dụng và quyền truy cập**)
- Nexus có **gửi request upstream** khi cache phải refresh, và tránh gửi khi còn hợp lệ không? (**chính sách TTL/hit-miss**)
- Bản trả về có đúng **bytes/metadata/version** theo chính sách không? (**tính đúng đắn và tái lập**)

Một `HTTP 200` duy nhất không trả lời được cả ba. Ngay cả khi khách hàng nhận `200`, response có thể đến từ client cache, Nexus Proxy cache hoặc upstream; một header như `Age` hay `X-Cache` cũng không được bảo đảm xuất hiện/giữ nguyên qua mọi phiên bản, format và reverse proxy.

## 3. Các trường chính sách cache cần đọc đúng

Theo tài liệu [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) và [Repository Types](https://help.sonatype.com/en/repository-types.html), các trường sau quan trọng cho **Proxy repository**:

| Trường | Ý nghĩa | Điểm cần nhớ khi kiểm thử |
|---|---|---|
| **Maximum Component Age** | Số **phút** cho phép dùng component cache trước khi **xem xét kiểm tra lại upstream** | Tài liệu hiện nêu default **1440 phút**; `0` yêu cầu kiểm tra trên mỗi request; `-1` tắt kiểm tra component bị redeploy trên upstream |
| **Maximum Metadata Age** | Số **phút** trước khi Nexus kiểm tra lại metadata từ upstream | Cấu hình thấp giúp bản mới lộ diện nhanh hơn nhưng tăng outbound traffic |
| **Not Found Cache Enabled** | Có lưu kết quả upstream trả **404 Not Found** hay không | Không bật/tắt bừa trên production; tránh khuếch đại request sai |
| **Not Found Cache TTL** | Số **phút** giữ kết quả miss/404 trong negative cache | Default được tài liệu nêu **1440 phút (24 giờ)**; điều chỉnh theo tốc độ publish mới |
| **Blocked** | Chủ động chặn Proxy thực hiện request outbound tới remote | Cache local còn có thể được phục vụ tùy nội dung và điều kiện |
| **Auto Blocking Enabled** | Tự chặn tạm khi remote unavailable, thử lại định kỳ | Phân biệt auto-block với TTL; cold miss có thể fail dù warm cache hoạt động |

### 3.1. Component Age không phải thời gian phải xóa file

Nếu **Maximum Component Age = 1440**, Nexus có thể dùng component đã cache mà **chưa hỏi lại upstream về thay đổi** cho tới khi tuổi cache vượt ngưỡng. Điều này **không** có nghĩa 1440 phút sau thì Nexus xóa nhị phân khỏi blob store. Khi cần, Nexus có thể **revalidate**, sử dụng conditional HTTP requests và tiếp tục dùng file local nếu không thay đổi, tùy upstream/format.

Với đa số bản **release bất biến**, việc không kiểm tra thay đổi quá thường xuyên giúp giảm tải. Chọn `-1` cho component age nghĩa là **không kiểm tra upstream để phát hiện binary bị redeploy**, chỉ thích hợp khi bạn đã quyết định không cần nhận các sửa đổi cùng tọa độ và đã hiểu rủi ro stale content. Ngược lại, đặt `0` trên mọi Proxy có thể làm phát sinh lượng lớn request và rate limiting.

### 3.2. Metadata Age khác Component Age

**Maximum Metadata Age** liên quan thông tin **danh sách phiên bản**, metadata npm và dữ liệu tương tự. Một điểm dễ bỏ sót trong tài liệu Sonatype: đối với **component metadata**, Nexus dùng **giá trị lớn hơn giữa Maximum Component Age và Maximum Metadata Age** trước khi kiểm tra lại upstream. Vì vậy giảm metadata age xuống 5 phút nhưng giữ component age 24 giờ **không đảm bảo tất cả loại metadata** được recheck sau 5 phút.

Ví dụ: Maven release **`1.4.0` đã cache** có thể tiếp tục trả nguyên JAR cũ, trong khi `maven-metadata.xml` được refresh để xuất hiện `1.5.0`. Đây là hành vi **khác mục tiêu**, không nhất thiết mâu thuẫn. Khi đọc ma trận test phải tách **phát hiện version mới** với **kiểm tra lại bytes của version cũ**.

### 3.3. Negative Cache không phải lỗi mạng

Với một yêu cầu tới artifact **chưa được publish** trên upstream, upstream có thể trả `404` và Nexus cache kết quả theo **Not Found Cache TTL**. Nếu artifact được publish **sau request miss**, Proxy vẫn có thể tiếp tục trả `404` trong cửa sổ TTL. Điều này khác với:

- `401` vì client không được xác thực với Nexus.
- `403` do quyền read/content selector hoặc upstream authorization.
- `429` do upstream rate limit.
- `5xx` vì upstream/gateway đang lỗi.

Không quy mọi mã lỗi HTTP thành **negative cache**. Thử nghiệm negative cache nên dùng package hoặc version **canary được quyền tạo trên registry thử nghiệm**, không bắn hàng nghìn URL sai lên Maven Central hay Docker Hub.

### 3.4. Blocked và Auto Blocking Enabled

Khi Proxy được đặt **Blocked**, Nexus không gửi outbound request tới remote. Với **Auto Blocking Enabled**, Nexus có thể tự tạm dừng liên hệ upstream khi remote unavailable, rồi kiểm tra định kỳ để mở lại. Artifact đã cache có thể vẫn tải được; **artifact mới chưa có cache** có thể không tải được. Vì vậy test chỉ dùng warm artifact có thể che khuất sự cố mạng.

Không dùng thao tác **Blocked** như một công cụ thanh lọc security policy hoặc thay thế giới hạn quyền Nexus. Cần rà soát thêm network, TLS, remote credentials và quyền read.

## 4. Phân biệt những thao tác dễ bị gọi chung là “clear cache”

Tài liệu [Repository Actions](https://help.sonatype.com/en/repository-actions.html) mô tả rõ **Invalidate Cache**:

- Làm hết hạn các giá trị **Maximum Metadata Age** và **Maximum Component Age** đã cache, để request tiếp theo có thể kiểm tra upstream.
- **Xóa thông tin negative/not-found cache**, hỗ trợ lấy bản vừa được upstream publish sau khi từng miss.
- **Không xóa component binary** và **không tải lại toàn bộ component ngay lập tức**.
- Nếu invalidate **Group repository**, có thể ảnh hưởng các Proxy/Hosted member và metadata được giữ tại Group, **phạm vi tác động rộng hơn** invalidate một Proxy riêng.

| Hành động | Làm gì? | Có xóa nhị phân đã cache không? | Khi nào nên dùng? |
|---|---|---|---|
| **Invalidate Cache** | Hết hạn metadata/component cache, clear negative-cache; làm mới khi request tiếp theo | **Không**, theo tài liệu Sonatype | Sau đổi upstream/TTL, lỗi metadata cũ hoặc 404 đã được khắc phục |
| **Rebuild Index** | Đồng bộ **search index** với repository content | **Không phải** cơ chế làm mới upstream cache | Khi Search/Browse index sai, theo scope được hỗ trợ |
| **Cleanup Policy** | Chọn/xóa component theo chính sách vòng đời | **Có thể loại bỏ asset/data** theo policy và task khác | Quản lý retention, không dùng cho việc test TTL |
| **Compact Blob Store** | Xử lý blob được đánh dấu và thu hồi storage theo chức năng | Có ảnh hưởng không thể hoàn tác tới dữ liệu bị xóa | Bảo trì có kế hoạch, hoàn toàn khác invalidate |
| **Xóa local Maven/npm/Docker cache** | Xóa dữ liệu trên **client** | Không tác động trực tiếp blob Nexus | Loại bỏ biến nhiễu khi xác minh luồng mạng |
| **Restart Nexus** | Khởi động lại dịch vụ | Không tự bảo đảm làm mới metadata hay loại bỏ cache lưu bền | Chỉ khi thay cấu hình cần restart/upgrade; không dùng như thao tác refresh mặc định |

> **Cảnh báo:** Đừng xóa `blob store`, database, `/nexus-data`, thư mục cache hay chạy compact chỉ để “chứng minh cache đã đổi”. Thao tác phá dữ liệu có thể làm hỏng repository và xóa artifact không thể tái tạo. Khi chỉ cần hết TTL, dùng cơ chế Invalidate Cache được hỗ trợ, có phạm vi và change approval.

## 5. Những thay đổi bắt buộc phải chạy lại kiểm thử cache

| Loại thay đổi | Nguy cơ chính | Ca kiểm thử phải chạy |
|---|---|---|
| **Maximum Component Age** | Component revalidate quá dày hoặc không phát hiện thay đổi dự kiến | Warm hit, quá TTL, checksum, upstream request count |
| **Maximum Metadata Age** | Version mới không xuất hiện hoặc tăng truy vấn upstream | Metadata canary mới, trước/sau TTL, Group merged metadata |
| **Negative Cache TTL** | Mới publish vẫn nhận 404 hoặc request miss gây rate limit | 404 → publish canary → trước/sau TTL |
| **Remote Storage URL** | Proxy lấy nhầm upstream, checksum/namespace khác | Warm/cold artifact, URL/upstream log, metadata, auth |
| **Remote authentication / CA / HTTP proxy** | Cold miss fail, warm hit che lỗi mạng | Thử artifact mới, `401/403/407/5xx`, TLS handshake |
| **Blocked/Auto Blocking** | Không tự hồi phục khi remote phục vụ trở lại | Warm vs cold, health/retry interval |
| **Group members và thứ tự** | Chọn artifact sai hoặc metadata hợp nhất stale | So Group và từng member, checksum, version list |
| **Nexus upgrade hoặc format/plugin version** | Thay đổi thuật toán cache, header, metadata parsing | Regression Maven/npm/Docker theo release notes |
| **PCCS / Repository Firewall policy** | Một version bị lọc khỏi metadata hoặc waiver chưa phản ánh | Kiểm tra chính sách, metadata, invalidation và thời gian tối thiểu |
| **Cleanup/retention** | Cache vừa được kiểm thử bị dọn, dẫn tới tải lại | So usage/storage và kiểm tra task cleanup |
| **Chained Proxy / proxy node** | Cùng URL nhưng nhiều tầng cache, stale ở tầng giữa | Đo mỗi tầng và origin; test metadata/hit/miss end-to-end |

Với nâng cấp **Nexus Repository 3.90.4**, release notes nêu một số sửa lỗi rất liên quan: Maven Group tôn trọng `metadataMaxAge` thấp nhất từ proxy members; npm Group cập nhật metadata khi **Policy-Compliant Component Selection** lọc versions; npm proxy sử dụng ETag đúng để tarball có thể trả `304`; và npm Invalidate Cache tránh browser timeout. Những sửa lỗi này là ví dụ thực tế vì sao sau nâng phiên bản phải test lại **hành vi**, không chỉ xác nhận field UI vẫn mang giá trị cũ. Xem [3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html).

Các dòng mới hơn (ví dụ **3.96.x, 3.97.x**) có các cải tiến liên quan npm metadata và **chained proxy**, nên cần kiểm tra release notes **của build nâng cấp thực tế**, cả phần **Known Issues & Upgrade Guidance**. Không coi toàn bộ tính năng đời mới đã có trên mọi bản 3.x.

## 6. Preflight: ghi baseline trước khi đổi cấu hình hoặc upgrade

Để xác nhận **chính sách cache đã thay đổi đúng**, trước hết phải biết hành vi **cũ**. Baseline giúp phân biệt tác động của bản nâng cấp với lỗi upstream hoặc cấu hình client vốn đã tồn tại.

### 6.1. Thu thập bản chụp cấu hình

Ghi cho **từng Proxy được kiểm thử**:

| Nhóm dữ liệu | Trường cần ghi |
|---|---|
| Phiên bản | Nexus version/build, edition/license, ngày thay đổi, phiên bản plugin/format liên quan |
| Repository | `name`, `format`, `type=proxy`, online, Remote Storage URL (đã che thông tin nhạy cảm) |
| TTL | Maximum Component Age, Maximum Metadata Age, Negative Cache enabled và TTL, **đơn vị phút** |
| Mạng | Blocked, Auto Blocking, TLS truststore/remote certificate, outbound HTTP proxy, timeout/retry |
| Upstream | Loại registry, URL, authentication mode, có ETag/Last-Modified hay không |
| Group | Group name, member order, có Hosted trùng tọa độ hay không |
| Bảo mật | Anonymous access, role đọc, content selectors, Firewall/PCCS nếu có |
| Storage | Blob store, cleanup policy, task liên quan, dung lượng trống và rủi ro quota |
| Quan sát | Nexus request/access logs, proxy logs, upstream request logs/metrics, CI build/test |

Thông thường người quản trị mở `Settings → Repositories`, chọn **đúng Proxy** để xem cấu hình. UI có thể khác giữa Nexus One và Classic; **không** suy ra repository chưa hỗ trợ chỉ vì một nút thay vị trí sau nâng cấp. Có thể kiểm tra API `GET /service/rest/v1/repositories` để xác định kho hiện có; endpoint trả về **danh sách repository**, không nhất thiết toàn bộ cấu hình TTL. Nếu cần truy xuất chi tiết qua REST, sử dụng tài liệu Swagger **của instance và định dạng cụ thể**, cấp quyền chỉ đọc phù hợp. Không đưa HTTP auth password, upstream token hoặc truststore secret vào biên bản baseline.

### 6.2. Xác định thay đổi và kỳ vọng trước khi chạy

Ví dụ một đề xuất trên **Proxy staging**:

| Tham số | Trước | Sau | Mục tiêu |
|---|---:|---:|---|
| Maximum Component Age | 1440 phút | 1440 phút | Release bất biến vẫn ít bị revalidate |
| Maximum Metadata Age | 1440 phút | 30 phút | Phát hiện version mới nhanh hơn |
| Negative Cache TTL | 1440 phút | 5 phút | Sau publish, 404 cũ không tồn tại quá lâu |
| Auto Blocking | Bật | Bật | Tận dụng warm cache khi upstream lỗi |

Giá trị **30/5** là **giả định minh họa cho staging**, không phải khuyến nghị mặc định cho mọi loại format/upstream. Với một số component metadata, thời gian refresh vẫn bị ảnh hưởng bởi giá trị lớn hơn giữa Component Age và Metadata Age; vì vậy cần test bằng metadata canary thực tế. Đặt negative TTL thấp trên Maven Central/Docker Hub quy mô lớn có thể làm tăng request tới upstream nếu nhiều client liên tục hỏi version không tồn tại.

### 6.3. Chọn canary, không thử trên artifact production nhạy cảm

Chuẩn bị một **upstream staging do tổ chức kiểm soát**, ví dụ Maven Hosted ở instance nguồn và Maven Proxy ở instance nhận. Định nghĩa ít nhất:

| Canary | Trạng thái ban đầu | Vì sao cần |
|---|---|---|
| A — **immutable release** | `com.acme.cachetest:client:1.0.0` tồn tại trên upstream, đã tải vào Proxy | Test warm hit/TTL/component checksum |
| B — **new version** | `1.0.1` chưa tồn tại, sẽ được publish upstream sau baseline | Test Maximum Metadata Age |
| C — **negative cache** | `1.0.2` chưa tồn tại, client đã request và nhận 404, rồi mới publish | Test Not Found Cache TTL hoặc Invalidate Cache |
| D — **cold artifact** | `com.acme.cachetest:probe:1.0.0` có trên upstream nhưng chưa ở Proxy | Test upstream connectivity và cold miss |
| E — **existing cached artifact under outage** | A vẫn còn trong Proxy, upstream tạm lỗi có kiểm soát | Test Blocked/Auto Blocking |

**Không cố tình redeploy** một release có người dùng thực để tạo scenario "bytes đổi dưới cùng version". Nếu doanh nghiệp cần kiểm thử hành vi này, dùng repository staging có **cấu hình cho phép redeploy** và tọa độ synthetic, ghi checksum trước/sau; production Maven release nên bất biến. Với các dạng npm tag mutable hoặc Docker tag, test theo quy tắc format riêng.

## 7. Ma trận kiểm thử cache có thể lặp lại

Một bộ smoke/regression test nên gồm **tối thiểu tám ca**. Mỗi ca ghi **đầu vào, thời điểm, response, checksum, upstream count và kết luận**:

| ID | Điều kiện chuẩn bị | Thao tác | Kỳ vọng |
|---|---|---|---|
| **T01 Warm hit** | A đã cache, TTL chưa hết | GET A hai lần | Cùng bytes/hash; không phát sinh fetch nhị phân không cần thiết từ upstream |
| **T02 TTL expiry** | A đã quá tuổi thành phần theo cấu hình | GET A | Revalidation upstream theo policy; nếu không đổi, nội dung trả về vẫn giống A |
| **T03 New metadata** | Publish B lên upstream sau baseline | GET metadata Proxy/Group qua mốc TTL | B xuất hiện theo hành vi refresh của format |
| **T04 Negative hit** | Request C trước khi upstream có; nhận 404 | Request C lại khi còn negative TTL | Có thể tiếp tục 404 mà không hỏi upstream; ghi lại thời điểm |
| **T05 Negative refresh** | Publish C lên upstream | Đợi TTL hoặc invalidate **đúng Proxy** rồi GET C | Kết quả chuyển thành nội dung mới nếu role/upstream hợp lệ |
| **T06 Cold miss** | D chưa cache trên Proxy | GET D từ Proxy | Có outbound request; tải và cache D thành công |
| **T07 Upstream unavailable** | A warm, D khác chưa cache; remote bị chặn có kiểm soát | GET warm/cold | Warm có thể phục vụ từ cache; cold có thể lỗi, không coi là policy sai |
| **T08 Group routing** | Group có Proxy + Hosted | GET metadata/artifact qua Group rồi qua member | Kết quả theo member order/permission, không nhầm Hosted với Proxy |
| **T09 Auth/Firewall** | Policy/role đã thay | Request bằng account read và denied | Cho phép/đình chỉ đúng; `403` không tự được quy là cached `404` |
| **T10 Client cache isolation** | Maven/npm/Docker client cũ có cache | Chạy từ môi trường test mới và máy cũ | Phân biệt hành vi Nexus với client cache |

**Kỳ vọng không đồng nghĩa "bắt buộc 1 HTTP GET upstream"**: ứng dụng có thể dùng conditional requests `If-None-Match`/`If-Modified-Since`, trả `304 Not Modified`, các request đồng thời được hợp nhất hoặc bị xử lý theo format. Vì vậy phải quan sát **tổng số request, loại request và bytes tải** thay vì cứng nhắc đếm mỗi lần tải là một yêu cầu GET không điều kiện.

### 7.1. Bảng trạng thái kiểm thử

| Trạng thái | Định nghĩa | Có được chấp nhận sau upgrade? |
|---|---|---|
| `PASS` | Kết quả đúng với cấu hình đã phê duyệt và bằng chứng đủ | Có |
| `FAIL` | Kết quả trái kỳ vọng, đã loại trừ lỗi client/upstream | Không; cần xử lý/rollback |
| `INCONCLUSIVE` | Không xác định được nguồn response, upstream log thiếu hoặc có race | Chưa; cần kiểm tra lại |
| `BLOCKED` | Không có quyền tạo canary, truy cập log hoặc môi trường an toàn | Chưa; không đoán kết quả |
| `NOT_APPLICABLE` | Ca test không phù hợp format/edition/kiểu thay đổi | Có thể bỏ qua nếu lý do được phê duyệt |

Mỗi ca nên được chạy **trước và sau** đổi cấu hình; nếu chỉ có số liệu sau, không thể kết luận chắc thay đổi gây ra sai khác.

## 8. Thao tác đọc-only với Maven Proxy: kiểm tra bytes và metadata

Giả sử hệ thống có:

```text
Nexus:  https://nexus.example.internal
Proxy:  maven-canary-proxy
Group:  maven-canary-public
Upstream kiểm soát: registry Maven staging của tổ chức
groupId: com.acme.cachetest
artifactId: client
```

Không dùng hostname này như một endpoint thật. **Chuẩn bị canary upstream** và quyền read trước khi chạy. Ví dụ lệnh Unix:

```bash
export NEXUS_BASE='https://nexus.example.internal'
export PROXY_NAME='maven-canary-proxy'
export GROUP_NAME='maven-canary-public'
export MAVEN_PATH='com/acme/cachetest/client'

# 1. Đọc metadata từ Proxy (GET thật, không chỉ HEAD).
curl --silent --show-error --location \
  --dump-header proxy-headers.txt \
  --output proxy-maven-metadata.xml \
  --write-out 'proxy metadata HTTP=%{http_code}; time=%{time_total}s\n' \
  "$NEXUS_BASE/repository/$PROXY_NAME/$MAVEN_PATH/maven-metadata.xml"

# 2. Đọc metadata từ Group để phát hiện khác biệt member/merge.
curl --silent --show-error --location \
  --dump-header group-headers.txt \
  --output group-maven-metadata.xml \
  --write-out 'group metadata HTTP=%{http_code}; time=%{time_total}s\n' \
  "$NEXUS_BASE/repository/$GROUP_NAME/$MAVEN_PATH/maven-metadata.xml"

# 3. Đọc artifact immutable A từ Proxy.
curl --fail --silent --show-error --location \
  --output client-1.0.0.jar \
  --write-out 'component HTTP=%{http_code}; bytes=%{size_download}\n' \
  "$NEXUS_BASE/repository/$PROXY_NAME/$MAVEN_PATH/1.0.0/client-1.0.0.jar"
sha256sum client-1.0.0.jar
```

`sha256sum` có thể được thay bằng `shasum -a 256` trên macOS hoặc `Get-FileHash` trên Windows. Dùng **HTTPS và tài khoản đọc được cấp quyền** nếu repository không cho anonymous; các câu lệnh minh họa trên giả định môi trường canary cho phép read theo network/policy. Nếu thiếu quyền, đừng đặt mật khẩu vào URL hoặc history; chọn secret manager/curl credential config được kiểm soát.

**Phải ghi lại:** mã HTTP, thời điểm, tên repository, bytes tải, SHA-256, metadata version list và số request upstream quan sát được. Không thể kết luận cache hit từ một file được tải nhanh: network local/CDN nhanh cũng có thể làm thời gian tương tự.

### 8.1. Tạo baseline warm hit

1. Từ upstream canary, xác minh `client:1.0.0` đã có và hash gốc được ghi trong release manifest.
2. GET lần đầu qua Proxy để tạo cache, nếu chưa cache. Ghi outbound traffic.
3. GET lần thứ hai **trước khi TTL hết**. So hash và theo dõi outbound request không cần thiết.
4. Kiểm tra client Maven riêng với local repo sạch để tránh cache máy developer che khuất request.
5. Không dọn blob store giữa hai lần GET. Nếu invalidate ở giữa, bài test **warm hit** không còn hợp lệ.

### 8.2. Kiểm tra metadata version mới

Với Maven, metadata versions thường nằm ở:

```text
com/acme/cachetest/client/maven-metadata.xml
```

Sau khi publish `client:1.0.1` lên **upstream canary**, ghi thời điểm phát hành. Đọc metadata trực tiếp upstream để xác nhận `1.0.1` xuất hiện, rồi đọc lại Proxy và Group:

- **Trong TTL:** metadata cũ có thể vẫn được phục vụ, tùy cấu hình và loại metadata.
- **Khi vượt TTL:** metadata dự kiến được revalidate; nếu upstream có `1.0.1` nhưng Proxy vẫn không thấy, kiểm tra component/metadata max age, Group merge và URL/upstream.
- **Sau Invalidate Cache đúng Proxy (trong staging):** request tiếp theo có cơ hội lấy metadata mới. Điều này không đồng nghĩa tự tải tất cả JAR của các version.

Đừng dùng duy nhất `mvn dependency:get` với một version cố định để suy rằng **version list** đã đổi: lệnh có thể tải artifact trực tiếp qua path dù metadata index chưa xuất hiện. Kiểm tra cả metadata và asset mới.

### 8.3. Kiểm tra Negative Cache bằng canary publish sau 404

**Điều kiện:** upstream Maven staging có thể publish version canary `1.0.2` sau khi đã xác nhận ban đầu chưa tồn tại.

```bash
# Trước publish: giả định 1.0.2 chưa có trên upstream.
curl --silent --show-error \
  --output /dev/null \
  --write-out 'before publish: HTTP=%{http_code}\n' \
  "$NEXUS_BASE/repository/$PROXY_NAME/$MAVEN_PATH/1.0.2/client-1.0.2.pom"
```

Ghi lần `404` và thời điểm vào bảng. **Sau đó**, team sở hữu upstream publish `1.0.2` và xác minh **trực tiếp trên upstream** thành công. Gọi lại cùng path qua Proxy:

- Nếu còn **negative TTL**, `404` có thể tiếp tục xuất hiện do not-found cache.
- Khi TTL hết hoặc sau **Invalidate Cache có phê duyệt** trên **Proxy staging**, GET phải trả POM mới nếu upstream/auth/path hợp lệ.
- Nếu vẫn `404`, không vội giảm TTL về `0`: xem việc publish thực sự hoàn tất chưa, Group member, role read, cache ở tầng upstream và format path.

Để giảm rủi ro false positive, thử **một path mới chưa từng bị request trước đó**. Nếu path mới tải được còn `1.0.2` đã request trước vẫn 404, đó là dấu hiệu nghiêng về negative cache; nhưng cần xác nhận với log/upstream và policy.

## 9. Thử tác động khi upstream mất kết nối

Trong **staging** có remote do tổ chức kiểm soát, có thể gây outage có kiểm soát hoặc tạm đặt Proxy **Blocked** theo change ticket. Không được cố tình chặn production upstream chỉ để quan sát:

1. Tải trước artifact A vào Proxy; lưu digest và thời điểm.
2. Chuẩn bị artifact D **chỉ có upstream**, chưa qua Proxy.
3. Tạo outage/Blocked có kiểm soát trong khoảng thử nghiệm.
4. GET A (warm cache) và D (cold miss).
5. Ghi HTTP status, headers, upstream request count, Auto Blocking state, service errors.
6. Khôi phục remote/clear Blocked, đợi lần kiểm tra auto-block theo cơ chế hệ thống, rồi GET D để xác nhận recovery.
7. Xác minh không có thay đổi permission/cleanup ngoài kế hoạch.

Warm cache **có thể** tiếp tục phục vụ khi upstream lỗi; nhưng không bảo đảm mọi format, mọi manifest và mọi endpoint đều sống offline (ví dụ metadata phụ thuộc upstream hoặc token auth đã hết hạn). Nếu warm object phục vụ nhưng cold miss thất bại, đây có thể là **hành vi dự kiến của Proxy** chứ không phải bằng chứng cache bị hỏng.

Với yêu cầu vận hành offline thật, chỉ dựa vào Proxy cache không bảo đảm toàn bộ graph dependency và Docker layers đã sẵn có. Phải kiểm tra bằng **build/deploy offline scenario đầy đủ** với artifact đã được prefetch và policy của tổ chức.

## 10. Kiểm thử riêng với npm Proxy và npm Group

Không bê nguyên lệnh Maven sang npm: npm có **package metadata/packument**, `dist-tags`, version list và tarball, đồng thời npm client có **cache cục bộ**.

### 10.1. Chọn hai mục tiêu kiểm thử khác nhau

| Mục tiêu | Dữ liệu kiểm tra | Lỗi sau đổi TTL/upgrade |
|---|---|---|
| **Metadata freshness** | `npm view @acme/cache-test versions --json`, `dist-tags` và metadata packument | Version mới hoặc `latest` không cập nhật dù upstream đã thay |
| **Tarball availability/integrity** | `npm pack` hoặc `npm install` vào thư mục sạch, so digest | Metadata đã có version nhưng tarball vẫn 404, corrupt hoặc auth lỗi |

Ví dụ npm registry Group staging:

```bash
export NPM_REGISTRY='https://nexus.example.internal/repository/npm-canary-all/'

# Xem danh sách versions/metadata, không giả định npm tự xóa cache.
npm view '@acme/cache-test' versions --json --registry="$NPM_REGISTRY"
npm view '@acme/cache-test' dist-tags --json --registry="$NPM_REGISTRY"

# Thử tải tarball của canary version đã được phép xuất bản.
npm pack '@acme/cache-test@1.0.0' \
  --registry="$NPM_REGISTRY" \
  --pack-destination=.
```

**Lưu ý:** tên package `@acme/cache-test` là minh họa; package **phải tồn tại** và CI/token có quyền đọc. Nếu package private yêu cầu authentication, dùng `.npmrc` tạm trong môi trường CI được bảo vệ, không đặt token trong câu lệnh hoặc commit. Tránh in toàn bộ `.npmrc` vào log.

Để cô lập local cache mà **không xóa toàn bộ cache của người dùng**:

```bash
mkdir -p ./npm-canary-cache
npm view '@acme/cache-test' versions --json \
  --registry="$NPM_REGISTRY" \
  --cache=./npm-canary-cache \
  --prefer-online
```

`--prefer-online` chỉ ảnh hưởng chính sách fetch của **npm client**; nó không bắt Nexus Proxy bỏ qua TTL. Các phiên bản npm có chi tiết caching khác nhau; ghi npm version và so request upstream trước/sau.

### 10.2. Scenario đổi npm dist-tag

Trên **upstream staging có quyền publish**, phát hành version `1.0.1` và điều chỉnh tag `latest` theo quy trình. Đầu tiên xác nhận bằng **registry upstream trực tiếp** (không qua Nexus), sau đó đọc từ npm Proxy và npm Group. Kỳ vọng metadata Group phản ánh thay đổi **trong giới hạn TTL đã chọn**, với caveat của PCCS nếu bật. Khi metadata mới đã thấy mà tarball còn lỗi, phân loại riêng **cache tarball**, **permissions**, **upstream URL** hoặc **client cache**.

Sau nâng cấp Nexus, kiểm tra [3.90.4 release notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html): các sửa lỗi npm **ETag 304**, npm Group cache invalidation và npm Invalidate Cache cho thấy metadata/HTTP caching có thể thay đổi theo bản vá. Không dùng một header `ETag` hay `304` làm tiêu chí duy nhất: một proxy, CDN hoặc phiên bản ứng dụng có thể dùng cách revalidate khác.

## 11. Kiểm thử riêng với Docker Proxy và Docker Group

Docker/OCI sử dụng registry protocol, **manifest**, **image tag** và **digest**. Một tag như `stable` có thể được di chuyển tới manifest mới trên upstream; một digest dạng `sha256:...` trỏ tới nội dung bất biến theo digest. Cache layer và manifest không đồng nhất với Maven metadata.

| Đối tượng | Đặc trưng | Cần kiểm tra |
|---|---|---|
| **Manifest theo tag** | Tag có thể thay đổi trên upstream tùy policy | Khi TTL phù hợp, Group/Proxy có trả manifest/digest mới không |
| **Manifest theo digest** | Định danh nội dung gắn với digest | Có thể pull đúng content; digest nhất quán |
| **Layers/blobs** | Có thể được cache riêng theo digest | Pull image mới không fail khi layer chưa cache |
| **Registry auth** | `docker login`, token realm/challenge, host/port riêng | `401` challenge hợp lệ khác lỗi credential thực |
| **Client Docker cache** | Local image/layers có thể đã tồn tại | Dùng tag canary mới hoặc client/runner test cô lập |

Ví dụ canary Registry V2 được cấu hình **hostnames minh họa**:

```bash
export DOCKER_PULL_REGISTRY='registry-canary.example.internal'
export TEST_IMAGE='team/cache-test'
export TEST_TAG='v1'

# Đăng nhập qua phương thức do hệ thống CI cung cấp.
# Ví dụ không in token; CI cần dùng --password-stdin từ secret manager.

# Quan sát manifest của image đã có trên registry canary.
docker manifest inspect "$DOCKER_PULL_REGISTRY/$TEST_IMAGE:$TEST_TAG"

# Thực hiện pull trên runner staging được phép.
docker pull "$DOCKER_PULL_REGISTRY/$TEST_IMAGE:$TEST_TAG"
```

Để quan sát **cache tag mutable**, chỉ dùng một tag thử nghiệm `cache-probe` mà upstream cho phép thay đổi. Ghi **manifest digest trước và sau** khi thay upstream tag; xác nhận Proxy/Group refresh theo policy. Không ghi đè tag release dùng bởi production. Nếu muốn kiểm chứng blob/cache offline, cần chắc đã pull **toàn bộ multi-arch manifests/layers** cho kiến trúc test; một bản kiểm tra từ client `linux/amd64` không chứng minh `linux/arm64` có đủ layers.

Không lấy `curl -I` tới `/v2/` làm kết luận Docker Proxy lỗi khi nhận `401`: registry có thể trả **authentication challenge** đúng protocol. Quan sát kết quả `docker login`, `manifest inspect` và `docker pull` với account đã cấp quyền; kiểm tra URL connector/reverse proxy, TLS trust, Docker Bearer Token Realm và upstream auth. `HTTP 404` cho image mới có thể do tag không tồn tại, negative cache, auth/namespace mapping hoặc sai registry endpoint.

Với các bản Nexus mới có hỗ trợ **OCI repository type**, hãy phân biệt format Docker với OCI trong UI/REST, kiểm tra release notes và công cụ được sử dụng; không suy rằng mọi config cache giữa Docker và OCI giống hệt nhau.

## 12. PCCS/Repository Firewall làm việc kiểm tra metadata phức tạp hơn

Nếu instance có **Sonatype Repository Firewall** và **Policy-Compliant Component Selection (PCCS)**, metadata client nhận có thể được **lọc để ẩn các version không đạt chính sách**. Khi một version tồn tại ở upstream nhưng **không thấy qua Proxy/Group**, có ít nhất hai nhóm khả năng:

1. **Cache freshness:** metadata chưa refresh hoặc negative-cache vẫn có.
2. **Policy filtering:** version bị lọc bởi PCCS, quarantine hoặc kết quả policy có thời gian cache riêng.

[Policy-Compliant Component Selection](https://help.sonatype.com/en/policy-compliant-component-selection.html) nêu PCCS áp dụng **minimum cache duration 5 phút** cho việc đánh giá metadata, ngay cả khi Maximum Metadata Age đặt dưới 5 hoặc bằng `0`. Sau thay waiver/policy, nên **invalidate cache** của repository có liên quan hoặc đợi tối thiểu 5 phút, đồng thời kiểm tra hành vi trên đúng phiên bản.

Vì vậy, nếu một bản bị ẩn sau khi giảm metadata age về `0`, **không** ngay lập tức kết luận cache sai. Cần xem:

- Upstream có publish package/version và phản hồi đúng không?
- PCCS/Firewall có áp chính sách lọc, cảnh báo hoặc quarantine không?
- Có waiver mới hoặc policy chưa được áp sau thay đổi không?
- Nexus Proxy và Group nhận metadata như thế nào?
- Bản đang chạy có nằm trong mốc sửa lỗi liên quan npm Group/PCCS không?

**Cấm cách “sửa nhanh” bằng cách tắt Repository Firewall/Policy** trong production chỉ để một canary vượt qua test; điều đó thay đổi ranh giới an ninh. Hãy dùng package canary hợp lệ và review chính sách hoặc waiver theo đúng quy trình.

## 13. Quan sát cache đúng: logs, counters và thời gian

Để phân biệt **request từ client tới Nexus** với **request từ Nexus tới upstream**, cần dữ liệu ở **cả hai bên**. Một sample log từ client không đủ nếu chưa biết proxy/CDN nào khác tham gia.

| Chỉ số | Nguồn | Giải thích |
|---|---|---|
| Request rate tới Nexus | Reverse proxy/Nexus request log hoặc metric | Thay đổi tải client sau rollout |
| Request rate outbound tới upstream | Upstream/CDN log, egress proxy, metric HTTP client nếu hỗ trợ | Cache có giảm truy cập upstream hay không |
| Upstream 2xx/304/404/429/5xx | Remote access logs hoặc telemetry | Freshness, revalidation, miss, throttling |
| Cache hit/miss hoặc bytes served | Metrics được phiên bản và định dạng hỗ trợ | Hiệu quả cache, cần đọc semantics metric |
| p50/p95 latency của metadata/artifact | Client/HTTP measurements | Chi phí refresh, nhưng bị ảnh hưởng mạng/size |
| Nexus resource usage | JVM memory, CPU, storage IOPS, network, file descriptors | Rủi ro đặt TTL quá thấp |
| Remote blocked/auto-block events | Nexus status/logs | Phân biệt upstream outage với cache TTL |
| Package availability/integrity | GET, Maven/npm/Docker canary checksums và versions | Tính đúng đắn của nội dung |

### 13.1. Công thức đơn giản để đo hiệu quả

Nếu hệ thống thu được **số request client** và **số request upstream tương ứng cho một workload**, có thể ước lượng:

```text
Cache request offload ratio
  = 1 - (upstream requests for workload / client requests for workload)
```

Ví dụ: 100 client requests và 12 upstream requests ⇒ **88% request offload** theo phép đếm đó. Đây **không phải cache-hit metric chính thức**: một client request có thể tạo nhiều upstream requests hoặc không cùng cách đếm; nên dùng thông số đúng từ monitoring được hỗ trợ nếu có và chú thích rõ phương pháp.

Ngoài ra, cần so **bytes outbound upstream**, vì một revalidation `304` có thể làm tăng request count nhưng không tải lại toàn bộ tarball/JAR. Đánh giá bằng cả **request count, bytes, freshness và latency** tránh kết luận sai rằng một policy “tệ” chỉ vì số request tăng.

### 13.2. Ghi log an toàn

Không log `Authorization`, bearer token, Basic credentials, cookie, private remote credentials, `.npmrc` hoặc Docker config chứa secrets. Đối với asset URL, có thể giữ **path canary không nhạy cảm**, repo type và HTTP code. Dùng correlation ID/timestamp để so client-side với upstream logs; khi có nhiều Nexus nodes và load balancer, ghi node/region để phân tích tránh nhầm lẫn.

Không bật trace/debug log mức cao trên production vô thời hạn; có thể làm đầy storage, tăng CPU và rò dữ liệu. Nếu cần, bật tạm theo change ticket, xác định nơi lưu và chính sách xóa log.

## 14. Quy trình thực hiện thay đổi an toàn

Một thay đổi TTL hoặc nâng cấp nên được điều hành như một change có **điều kiện chấp nhận và rollback rõ ràng**:

```mermaid
flowchart TD
    A["Đọc phiên bản + snapshot cấu hình hiện tại"] --> B["Chọn canary và ghi baseline"]
    B --> C["Đánh giá risk/TTL, change approval"]
    C --> D["Thay đổi trên staging hoặc rollout canary"]
    D --> E["Chạy T01–T10 và đo upstream"]
    E --> F{"Kỳ vọng đạt?"}
    F -->|Có| G["Rollout production theo lịch"]
    F -->|Không| H["Dừng rollout, rollback/điều tra"]
    G --> I["Monitor và lưu biên bản sau thay đổi"]
```

**Trước thay đổi:**

1. Đọc release notes, Known Issues, compatibility và plan rollback cho build đang dùng; có backup database/blob store **nhất quán** trước nâng cấp theo tài liệu Sonatype.
2. Sao lưu **cấu hình hiện tại** của từng Proxy (Remote URL, TTL, auth mode, TLS, members, Blocked) nhưng **không xuất secret** vào ticket.
3. Xem upstream rate limits và điều khoản của registry; dự đoán lượng request tăng nếu giảm TTL hoặc invalidate Group.
4. Chọn Maven/npm/Docker canary tương ứng với workload, có cả warm/cold, version mới, negative cache.
5. Xác định **pass/fail threshold**, người duyệt, cửa sổ theo dõi và cách khôi phục cấu hình.

**Khi thay đổi:**

1. Thực hiện trên staging trước; nếu production cần chỉnh, rollout từng Proxy/nhóm theo phạm vi nhỏ.
2. Lưu từng giá trị **trước/sau**, thời điểm và Nexus version/build.
3. Thử kiểm tra config đã được Save/readback đúng, không bị profile/automation ghi đè.
4. Chỉ **Invalidate Cache khi cần** và hiểu rằng thao tác trên Group ảnh hưởng các member, có thể gây tăng tải upstream. Không mặc định invalidate toàn Group sau mọi thay đổi.
5. Chạy test cùng tên, account, path và tiêu chí trước/sau; tránh thay nhiều tham số cùng lúc khiến nguyên nhân khó xác định.

**Sau thay đổi:**

1. Chạy smoke test đúng format và xác nhận freshness/hit-miss như kỳ vọng.
2. So p95 latency, error rate, upstream requests/bytes và auto-block events; quan sát trong cửa sổ đủ bao trùm ít nhất một chu kỳ TTL liên quan khi khả thi.
3. Kiểm tra Maven/npm/Docker consumer từ runner tương tự production và cache cục bộ có kiểm soát.
4. Đảm bảo không thay đổi quyền repository, upload/cleanup policy hoặc artifact checksum ngoài ý định.
5. Đóng change chỉ khi có bằng chứng, hoặc rollback và ghi sự cố.

### 14.1. Rollback có giới hạn

**Rollback config TTL** có thể khôi phục giá trị cũ, nhưng **không tự đảo ngược mọi trạng thái cache** đã hình thành trong quá trình test (ví dụ negative cache mới, metadata đã được refresh hoặc artifact đã tải vào Proxy). Vì vậy:

- Khôi phục TTL/Remote URL/Blocked về giá trị baseline được duyệt.
- Nếu hành vi stale vẫn tồn tại, cân nhắc **Invalidate Cache có phạm vi** để lần truy cập sau đối chiếu upstream, nhưng không xem đây là “hoàn nguyên nhị phân”.
- Nếu đổi upstream khiến cùng GAV trỏ tới bytes khác, cần đánh giá rủi ro provenance; cache invalidation **không xóa nhị phân** đã lưu và có thể không đạt mục tiêu “loại bỏ artifact sai”. Dùng quy trình repair/remediation chính thức.
- Sau **nâng cấp ứng dụng**, quay về bản cũ có thể không được hỗ trợ nếu schema/database đã migration. Chỉ rollback ứng dụng/dữ liệu theo **hướng dẫn chính thức của đúng phiên bản**, không copy ngược blob/database tùy tiện.

Đừng giả định restart Nexus hoặc thay TTL từ 30 lên 5 có thể buộc tất cả metadata được cập nhật ngay; thực hiện kiểm thử và quan sát TTL/invalidations thực tế.

## 15. Bảng chẩn đoán lỗi sau đổi cache policy hoặc nâng phiên bản

| Triệu chứng | Giả thuyết cần kiểm tra | Cách xử lý/đo đạc đúng |
|---|---|---|
| Maven release cũ tải rất nhanh nhưng upstream đã có bản mới | Release client/local cache hoặc component chưa tới thời gian revalidate | Kiểm tra GAV, hash, component age, local `~/.m2` và upstream history; không mặc nhiên cần đổi release bất biến |
| New Maven version đã có trên upstream nhưng `maven-metadata.xml` của Proxy chưa thấy | Metadata Age, component metadata dùng max(Component Age, Metadata Age) | So XML upstream/Proxy, timestamp, TTL, revalidate có kiểm soát |
| Proxy metadata có bản mới, Group không có | Group metadata merge/cache, member order, bug theo version | So từng member, Group, quyền và release notes; cân nhắc invalidate đúng scope |
| Request version chưa có nhận 404 và **sau publish vẫn 404** | Negative-cache TTL còn hiệu lực | Xem lịch sử 404; đợi TTL hoặc invalidate Proxy được duyệt, không xóa blob |
| Mọi request unknown package làm tăng request upstream | Negative cache bị tắt/TTL quá thấp | Khôi phục policy phù hợp và theo dõi rate limits |
| Ở upstream `200` nhưng Nexus trả `401/403` | Nexus user/role, upstream credentials, proxy authentication hoặc PCCS | Tách client→Nexus và Nexus→upstream, xem realm/policy/HTTP status |
| Warm JAR tải được, cold JAR không tải | Remote blocked, auto-block, firewall mạng, TLS, upstream outage | Kiểm tra trạng thái remote, outbound connectivity, Proxy logs và canary cold |
| Sau đổi CA Nexus không thể pull | Truststore/chứng chỉ HTTPS hoặc remote URL đã đổi | Kiểm tra certificate chain, hostname và CA được tin cậy; không tắt TLS |
| Xuất hiện `429 Too Many Requests` từ upstream | Component/metadata TTL giảm quá thấp, negative cache bị bỏ, invalidation diện rộng | Giảm tần suất truy vấn, điều chỉnh policy và theo dõi traffic/rate limits |
| npm `latest` không thay sau publish | Packument/metadata cache, client npm cache, PCCS filter | So npm metadata từ upstream/Proxy/Group và token, kiểm tra PCCS 5 phút |
| npm tarball tải lại quá thường xuyên | Conditional revalidation không đúng, ETag/remote behavior hoặc bản Nexus cũ | So `304`/bytes/upstream headers, kiểm tra release note/format |
| Docker `pull` trả `401` khi thử `/v2/` | Có thể là auth challenge hợp lệ, không phải TTL | Kiểm tra registry hostname, login, token realm, client logs |
| Docker tag mới chưa thấy nhưng digest cũ pull được | Manifest tag cache và client local layers | So manifest digest upstream/Proxy và thời gian refresh, dùng runner canary |
| Search API/Browse thiếu asset nhưng GET bằng path được | Search index chưa đồng bộ hoặc UI read permission | Phân biệt **Rebuild Index** và **Invalidate Cache**; test URL/file thật |
| Tăng disk I/O sau thay TTL | Workload cache miss, revalidation, background task hoặc cleanup | So request/bytes, CPU, storage IOPS và lịch task |
| Upstream không nhận request dù TTL hết | Client chưa gửi request, remote blocked, proxy auth hoặc Group route sang Hosted khác | Đo Nexus ingress và egress, kiểm tra Group members và client cache |
| Sau rollback TTL kết quả vẫn không giống trước | Cache đã được refresh/miss lại, config đổi upstream, client cache chưa reset | Không giả định rollback config hoàn nguyên cache; theo dõi nguồn/bytes và kế hoạch remediation |
| Một region/node mới sau upgrade khác node cũ | Chained Proxy, proxy node cache, cấu hình rollout không đồng nhất | Ghi node/region, test cùng URL qua mỗi tuyến và so config |

### 15.1. Lưu ý khi phân biệt lỗi mã HTTP

- `200`: nội dung đã được trả, **không** tự chứng minh cache hit hoặc freshness.
- `304`: revalidation có thể thành công mà **không truyền lại toàn bộ nội dung**; do upstream/HTTP conditional semantics.
- `401`: thường liên quan authentication challenge hoặc credential; với Docker Registry V2 cần đọc protocol.
- `403`: có thể là thiếu permission hoặc policy filtering, không đương nhiên là cache.
- `404`: có thể là upstream thật sự thiếu, negative cache hoặc URL/format path sai.
- `407`: HTTP proxy trung gian yêu cầu xác thực.
- `429`: upstream/client bị rate limit; có thể do truy vấn quá thường xuyên.
- `5xx`: lỗi ứng dụng, gateway hoặc upstream; kiểm tra blocked/auto-block và routing.

Đối chiếu HTTP code tại **client, Nexus và upstream** là tốt nhất. Khi có reverse proxy/CDN, mã ở phía ngoài có thể đã được biến đổi; không suy nguyên nhân bằng một status đơn lẻ.

## 16. Bài thực hành: nâng phiên bản và giảm metadata TTL

**Tình huống:** tổ chức chạy Nexus Repository 3 self-hosted cho hai nhóm consumer:

- Maven build tải dependency qua `maven-public`, trong đó `maven-internal-proxy` trỏ tới Maven Hosted upstream của đội khác.
- npm build tải dependency qua `npm-all`, trong đó `npm-upstream-proxy` cache một registry upstream có kiểm soát.
- Container build có `docker-pull-group` với Docker Proxy member.

Đội vận hành dự định **nâng cấp Nexus staging**, đồng thời giảm **Maximum Metadata Age** của Maven Proxy từ **1440 xuống 30 phút** và **Not Found Cache TTL** từ **1440 xuống 5 phút** nhằm giúp các package mới xuất hiện nhanh hơn. **Maximum Component Age giữ ở 1440 phút**. Cần chứng minh sau thay đổi không làm tăng outbound traffic mất kiểm soát hay gây rò quyền.

### Nhiệm vụ A — thiết kế baseline

1. Ghi version/build Nexus trước/sau upgrade, edition, tên Proxy và Group members.
2. Lưu các TTL hiện tại, Remote Storage URL, Blocked/Auto Blocking, upstream auth/CA và policy Firewall nếu có.
3. Chọn Maven canary A/B/C/D theo mục 6; cố định sha256 của A trước thay đổi.
4. Lấy số client requests, upstream requests/bytes, `404/429/5xx`, latency và storage usage trong một cửa sổ đủ đại diện.
5. Trên runner có Maven/npm/Docker client cache riêng, ghi phiên bản client và phương pháp cô lập cache.

### Nhiệm vụ B — trả lời trước khi thử

1. Sau đổi metadata age 1440 → 30 nhưng component age vẫn 1440, **mọi loại metadata** có chắc refresh sau 30 phút không? Vì sao?
2. Khi đã GET `com.acme.cachetest:client:1.0.2` trước publish và nhận 404, có nhất thiết nên **xóa blob store** để Proxy nhìn thấy version mới?
3. Một file `1.0.0.jar` tải nhanh trong thời gian upstream offline có chứng minh cache đã preload đầy đủ dependency graph không?
4. Sau Invalidate Cache trên **Group**, phạm vi tác động có thể lớn hơn invalidate một Proxy member như thế nào?
5. `mvn -U` hoặc npm `--prefer-online` có buộc Nexus bỏ qua TTL được cấu hình không?

### Nhiệm vụ C — chạy thử nghiệm có kiểm soát

1. Chạy T01, T03, T04/T05, T06 và T08 trước upgrade, ghi response/hash/upstream count.
2. Thực hiện upgrade **trên staging** theo kế hoạch; xác nhận service/DB và configuration consistency.
3. Đổi TTL **đúng Proxy** sau khi được duyệt. Ghi mốc thời gian thay đổi và đọc lại cấu hình.
4. Thử B mới và negative-cache C theo sequence **404 → upstream publish → Proxy retest**.
5. So Proxy và Group metadata, không bỏ qua trường hợp metadata Group chưa merge.
6. Chạy npm canary metadata/tarball và Docker manifest/pull theo đúng registry endpoint; không dùng credentials admin.
7. Đo outbound requests/bytes và error rate so với baseline.
8. Chỉ invalidate scoped Proxy nếu có lý do, ghi lại hành động; không xóa cache blob hay database.

### Nhiệm vụ D — đánh giá kết quả

Giả sử sau upgrade:

| Kiểm thử | Kết quả đo | Nhận xét ban đầu |
|---|---|---|
| A release JAR | Hash không đổi, 200 qua Proxy | Nội dung tương thích; cần xem upstream count để kết luận cache |
| B version mới | Upstream có, Group chưa thấy ngay | Có thể vẫn nằm trong TTL hoặc component metadata max; chưa đủ kết luận fail |
| C negative | 404 trước publish, sau publish 404 rồi chuyển 200 sau invalidate | Phù hợp giả thuyết negative cache; cần đối chiếu request logs |
| D cold | 200 khi upstream online | Chứng minh được tuyến outbound ở thời điểm thử |
| npm latest | Version mới được hiển thị nhưng tarball 403 | Cần điều tra auth/policy; **không** mặc nhiên là TTL |
| Docker `/v2/` | Trả `401` challenge | Có thể là auth negotiation hợp lệ; thử bằng Docker client |
| Upstream traffic | Tăng mạnh khi negative TTL hạ, nhiều version không tồn tại | Cần điều chỉnh TTL theo workload hoặc giới hạn nguồn query |

Đánh dấu **PASS/FAIL/INCONCLUSIVE** cho mỗi mục bằng tiêu chí có số liệu; không được chuyển cả change sang PASS chỉ vì service trả `200` cho một JAR.

### Đáp án định hướng cho nhiệm vụ B

1. **Không chắc**. Sonatype nêu component metadata có thể phải chờ giá trị **lớn hơn** giữa Component Age và Metadata Age. Cần kiểm thử theo loại metadata.
2. **Không**. Chờ negative TTL hoặc **Invalidate Cache** được hỗ trợ trên đúng Proxy; thao tác này không xóa binary.
3. **Không**. Warm JAR là một asset; POM, transitive dependencies, metadata hoặc Docker layers khác vẫn có thể cold.
4. Group invalidate ảnh hưởng metadata Group và các **member liên quan**, có thể gây outbound revalidation diện rộng.
5. **Không**. Các tùy chọn của client chủ yếu ảnh hưởng **client cache**; Nexus Proxy vẫn áp chính sách của nó.

**Tiêu chí hoàn thành:** Có baseline trước/sau, các bản ghi GAV/path, TTL, checksum, upstream request count, các ca warm/cold/negative/Group, dấu hiệu Firewall/auth và quyết định rollout/rollback có căn cứ. Người học giải thích được tại sao **TTL nhỏ hơn** không luôn có nghĩa mọi thứ sẽ mới tức thì và tại sao **Invalidate Cache ≠ Delete Cached Components**.

## 17. Mẫu biên bản kiểm thử cache sau thay đổi

| Trường | Gợi ý ghi |
|---|---|
| Change ID | Ticket nâng phiên bản/thay cache settings |
| Môi trường | `staging` / `production` và node/region |
| Nexus version trước → sau | Build xác minh từ instance |
| Edition/plugin/format | Các thành phần ảnh hưởng Proxy |
| Proxy và Group | Tên, format, member order |
| Upstream | URL nguồn sau khi loại bỏ credentials |
| TTL trước/sau | Component, Metadata, Negative; giá trị **phút** |
| Blocked/Auto Blocking | Trạng thái, mốc bắt đầu/kết thúc |
| Cache invalidation | Thao tác, lúc nào, **đúng repository**, phạm vi member |
| Canary | Package/GAV/tag/digest và owner upstream |
| Kết quả T01–T10 | PASS/FAIL/INCONCLUSIVE/BLOCKED và lý do |
| Hash/metadata | SHA-256 và version list/manifest digest |
| HTTP/network | Mã HTTP client/Nexus/upstream, request count, outbound bytes |
| Hiệu năng | p95 latency và system resource trước/sau |
| Lỗ hổng/quyền | PCCS/Firewall/role test và kết quả |
| Rollback | Đã/không rollback, giá trị cấu hình và giới hạn khôi phục |
| Chấp nhận | Người duyệt, ngày giờ, link bằng chứng/log đã che secret |

### Checklist production

- [ ] Đã đọc release notes và Known Issues của bản Nexus đang nâng.
- [ ] Đã ghi baseline trước thay đổi, gồm TTL, upstream URL, Group members và mạng.
- [ ] Đã xác định rõ số **phút** cho Component Age, Metadata Age và Negative Cache TTL.
- [ ] Đã giải thích quan hệ component metadata với **max(Component Age, Metadata Age)**.
- [ ] Đã chọn canary hợp lệ, không dùng bản phát hành production để cố tạo 404/redeploy.
- [ ] Đã kiểm thử warm hit, cold miss, metadata mới, negative cache và Group routing.
- [ ] Đã kiểm thử ít nhất một client thật (Maven/npm/Docker) từ môi trường cô lập cache.
- [ ] Đã phân biệt `401/403/404/429/5xx` và quan sát outbound requests upstream.
- [ ] Đã hiểu **Invalidate Cache** không xóa binary, có thể tác động Group members.
- [ ] Không dùng Rebuild Index, cleanup, compact blob hoặc restart để thay thế invalidate.
- [ ] Đã kiểm tra PCCS/Firewall và thời gian cache tối thiểu nếu được bật.
- [ ] Đã so latency, error rate, upstream bytes và storage impact với baseline.
- [ ] Đã xác định rollback config, backup/upgrade plan và người có quyền phê duyệt.
- [ ] Đã lưu ticket/biên bản không chứa token, secret, cookie hay header Authorization.

## 18. Nguồn tham khảo chính thức

1. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum Component Age, Maximum Metadata Age, Negative Cache TTL, Blocked/Auto Blocking và cấu hình upstream.
2. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): cách Proxy cache content, phân biệt Hosted, Proxy, Group.
3. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): ý nghĩa Invalidate Cache, tác động tới Group members, khác biệt Rebuild Index.
4. [Sonatype — Policy-Compliant Component Selection](https://help.sonatype.com/en/policy-compliant-component-selection.html): cache metadata, minimum 5 phút và invalidation sau thay policy/waiver.
5. [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): cache nhiều tầng, proxy node, negative cache và freshness.
6. [Sonatype — Self-Hosted Nexus Repository 2026 Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): mốc phiên bản, format changes và hướng dẫn nâng cấp.
7. [Sonatype — 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html): các sửa lỗi Maven Group metadata, npm invalidation, npm ETag/304.
8. [Sonatype — 3.96.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html): các thay đổi npm metadata và hỗ trợ chained proxy.
9. [Sonatype — 3.97.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-97-0-release-notes.html): cải tiến chained proxies và các vấn đề tương thích.
10. [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html): `maven-metadata.xml`, release/snapshot metadata.
11. [npm CLI — npm view](https://docs.npmjs.com/cli/commands/npm-view/): đọc package metadata từ registry; cần đối chiếu npm version cụ thể.
12. [Docker — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifest, layers và cơ chế xác thực registry.

**Ghi nhớ:** Sau khi đổi cấu hình hoặc nâng cấp Nexus Repository, đừng đánh giá cache chỉ bằng việc “download thành công”. Hãy kiểm tra **Component Age, Metadata Age, Negative Cache TTL, Blocked/Auto Blocking**, so **upstream → Proxy → Group → client** bằng canary, checksum, metadata và số request thực. **Invalidate Cache** làm hết hạn cache/404 để lần request tiếp theo đối chiếu nguồn nhưng **không tự xóa binary**. Bản kiểm chứng đủ chặt phải có baseline, test matrix, số liệu quan sát, kết quả PASS/FAIL và kế hoạch rollout/rollback an toàn.
