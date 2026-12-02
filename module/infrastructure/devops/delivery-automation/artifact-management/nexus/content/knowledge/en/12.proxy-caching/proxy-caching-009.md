# Cân bằng độ mới dữ liệu với số lần gọi upstream

> **Chương:** Proxy và cache  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, chính sách lưu giữ, tích hợp CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **độ mới dữ liệu (freshness)**, **cache hit/miss**, **thời gian sống/tuổi cache**, **negative cache** và yêu cầu kiểm tra lại nguồn upstream trong Nexus proxy repository.
2. Phân biệt cache **metadata** với cache **artifact/component** và các lớp cache khác ở Maven, npm, Docker client, proxy ngược hoặc registry phía trước.
3. Chọn chiến lược TTL/hết hạn cho dependency release, snapshot, npm dist-tag và Docker tag/digest dựa trên mức độ biến động, mục tiêu độ mới và giới hạn lưu lượng upstream.
4. Lượng hóa sơ bộ sự đánh đổi giữa **staleness window** và số request/bytes từ upstream bằng một mô hình đo đạc có giả định rõ ràng.
5. Thực hiện kiểm thử lab: warm/cold cache, thay đổi metadata tại upstream, 404 được cache, upstream gián đoạn, rồi xác định lúc nào nên invalidation.
6. Chẩn đoán hiện tượng artifact mới chưa xuất hiện hoặc client vẫn tải bản cũ mà không tùy tiện xóa blob store, nới quyền hay hạ thấp kiểm soát chuỗi cung ứng.

## 1. Bài toán: nhanh, ổn định hay mới nhất?

Nexus Repository có ba loại repository quen thuộc:

- **Hosted:** lưu artifact nội bộ do CI publish, ví dụ Maven JAR, npm package hoặc Docker image.
- **Proxy:** đại diện cho một upstream cùng định dạng và có thể lưu nội dung/metadata đã tải để phục vụ yêu cầu sau.
- **Group:** cung cấp endpoint đọc hợp nhất từ các hosted/proxy **cùng format**; các request của group được phân giải qua thành viên phù hợp.

Khi 200 runner cùng tải thư viện Maven từ một Nexus group, proxy có thể giảm đáng kể các lần truy cập Maven Central nhờ dùng chung cache. Nhưng cache tạo ra một câu hỏi: **nếu upstream vừa xuất hiện version mới hoặc metadata vừa thay đổi, khi nào người dùng Nexus nhìn thấy?**

Ngược lại, nếu mọi request đều kiểm tra upstream, người dùng có thể thấy thông tin mới sớm hơn nhưng phải trả giá bằng:

- Nhiều request mạng ra ngoài, độ trễ và lỗi phụ thuộc đường truyền/upstream.
- Nguy cơ chạm rate limit, quota hoặc chi phí egress của registry.
- Tăng số lần trao đổi metadata dù nội dung artifact bất biến.
- Gia tăng blast radius khi upstream chậm, bảo trì hoặc gặp sự cố.

**Cân bằng tốt không có nghĩa luôn chọn TTL thấp nhất hoặc cao nhất.** Mục tiêu là đặt chính sách theo đặc tính artifact, hậu quả của dữ liệu cũ và khả năng chịu tải, rồi chứng minh bằng quan sát thực tế.

## 2. Trước tiên phân biệt bốn lớp cache

Một yêu cầu tải package không phải lúc nào cũng đi thẳng từ client đến upstream. Ví dụ:

~~~mermaid
flowchart LR
    C["Maven / npm / Docker client"] --> L["Client local cache / lockfile"]
    L -->|"Cần truy cập remote"| G["Nexus group (endpoint đọc)"]
    G --> P["Nexus proxy repository"]
    G --> H["Nexus hosted repository"]
    P --> M["Metadata cache"]
    P --> B["Cached components / blobs"]
    P --> N["Negative cache"]
    P -->|"Khi cần kiểm tra / tải"| U["Registry upstream"]
~~~

**Lưu ý:** Các ô metadata/component/negative trong sơ đồ chỉ biểu diễn trách nhiệm logic của cache; không khẳng định Nexus lưu chúng trong ba thư mục hay truy vấn theo thứ tự cố định. Cách triển khai bên trong và hành vi theo từng format có thể thay đổi theo phiên bản/edition.

| Lớp | Dữ liệu được giữ | Vì sao cần quan tâm? |
| --- | --- | --- |
| **Client local cache** | JAR/POM trong `~/.m2/repository`, npm cache/lockfile, local Docker images | Client có thể không gọi Nexus dù Nexus đã có dữ liệu mới |
| **Nexus metadata cache** | Thông tin mô tả version/package/tag hoặc chỉ mục từ proxy, theo khả năng format | Metadata cũ có thể khiến version mới chưa được phát hiện |
| **Nexus component/content cache** | Nội dung nhị phân đã được proxy tải về như JAR, tarball, manifest/layer | Giảm bandwidth và tăng khả năng phục vụ khi cần tải lại |
| **Nexus negative cache** | Kết quả xác định nội dung **không tìm thấy** trên upstream trong một thời hạn | Giảm các request lặp cho path/package không tồn tại; cũng có thể tạm che nội dung vừa được publish |

Ngoài ra có thể có DNS cache, corporate HTTP proxy, CDN, reverse proxy hoặc các tầng cache của chính upstream. **Thấy artifact cũ không đủ để kết luận do Nexus** nếu chưa phân biệt những tầng này.

### Cache hit và cache miss

- **Hit:** dữ liệu cần thiết đã có và còn được phục vụ theo chính sách; không cần tải lại toàn bộ nội dung từ upstream.
- **Miss:** proxy chưa có dữ liệu cần dùng hoặc không thể sử dụng cache hiện tại; cần lấy/kiểm tra upstream nếu chính sách cho phép.
- **Revalidation:** proxy cần kiểm tra upstream để xác định metadata/nội dung cache còn phù hợp. Một số giao thức hỗ trợ yêu cầu có điều kiện; không giả định tất cả format đều dùng cùng một cơ chế.
- **Negative hit:** proxy trả kết quả không tồn tại dựa trên thông tin thiếu đã cache, thay vì hỏi upstream ở mỗi lần.

Một request đã được proxy phục vụ nhanh **không đồng nghĩa** upstream đang khỏe hoặc tất cả metadata đều mới nhất.

## 3. Thành phần nào cần “mới”? Metadata khác artifact bytes

Khi nói “cache mới”, phải chỉ rõ đang nói đến **danh sách phiên bản, thông tin tag, manifest hay bytes gói**.

### 3.1. Metadata có thể thay đổi thường xuyên

Ví dụ:

- **Maven:** `maven-metadata.xml` ghi danh sách version và thông tin snapshot; metadata của SNAPSHOT có thể cập nhật liên tục.
- **npm:** package metadata có danh sách versions và dist-tags như `latest`, `next`; dist-tag có thể trỏ sang version khác mà không thay bytes của các version đã publish.
- **Docker:** tag `image:stable` có thể được gán lại cho một manifest khác; việc resolve tag qua registry API có thể cho digest khác theo thời điểm.

Những dữ liệu này thường cần chính sách kiểm tra lại phù hợp với mức thay đổi mong đợi.

### 3.2. Nội dung theo định danh bất biến thay đổi ít hơn

Một bản Maven release được quản lý chặt theo GAV, npm package version không tái sử dụng và image theo **digest** thường có ý nghĩa ổn định hơn một alias động.

| Yêu cầu | Tính biến động | Tư duy cache |
| --- | --- | --- |
| Maven JAR release `com.example:lib:1.2.0` | Kỳ vọng gần như bất biến nếu repository chặn redeploy | Ưu tiên cache hiệu quả và kiểm tra checksum; không đánh đổi tính toàn vẹn |
| Maven snapshot `1.3.0-SNAPSHOT` | Metadata/build cụ thể có thể cập nhật nhiều lần | Metadata cần độ mới cao hơn release tùy pipeline |
| npm `@example/ui-kit@2.4.0` | Version cố định theo hợp đồng phát hành | Giữ nguyên bản đã xác minh; pin bằng lockfile/integrity |
| npm dist-tag `@example/ui-kit@next` | Alias có thể chuyển thường xuyên | Theo dõi thay đổi metadata và cache ở npm client |
| Docker `inventory-api:latest` | Tag có thể chuyển đến digest khác | Không coi tag là artifact immutable |
| Docker `inventory-api@sha256:...` | Digest định danh nội dung manifest | Phù hợp để ghim bản deploy; vẫn cần registry giữ dữ liệu |

**Quan trọng:** “Kỳ vọng bất biến” là **hợp đồng vận hành**, không phải bằng chứng mọi upstream đều ngăn ghi đè. Nếu một upstream thay bytes dưới cùng tọa độ/version, cache có thể khiến các client nhận các bản khác nhau; đó là vấn đề toàn vẹn và quản trị release, không nên giải quyết chỉ bằng cách giảm TTL.

## 4. Các nhóm cấu hình cache cần biết trong Nexus

Với proxy repository, Nexus Repository 3 thường cung cấp những tùy chọn theo format/recipe. Tên và sự hiện diện của trường có thể thay đổi theo **phiên bản/edition**; luôn kiểm tra UI hoặc schema REST API của instance thực tế.

| Khái niệm cấu hình | Vai trò | Tác động nếu đặt quá thấp | Tác động nếu đặt quá cao |
| --- | --- | --- | --- |
| **Maximum metadata age** | Thời gian tối đa dữ liệu metadata được xem là đủ mới trước khi cần kiểm tra lại, theo cơ chế format | Nhiều lần kiểm tra upstream, tăng độ trễ/rate-limit | Metadata version/tag có thể cũ lâu hơn |
| **Maximum component age** | Tuổi cache liên quan nội dung/component trước khi Nexus có thể cần đánh giá lại, tùy recipe | Tăng hoạt động upstream, có thể làm chậm tải | Khó phát hiện thay đổi bất thường tại upstream nếu nội dung mutable |
| **Negative cache / TTL** | Trong bao lâu kết quả “không tìm thấy” được ghi nhớ | Lặp 404 cho cùng đường dẫn, tăng upstream requests | Package/version vừa xuất hiện có thể vẫn trả 404 một thời gian |
| **Remote storage URL** | Địa chỉ upstream thật của proxy | — | Sai URL khiến cache miss không thể tải đúng nội dung |
| **HTTP/HTTPS, credentials, trust** | Cách Nexus kết nối và xác thực với upstream | Không phải biến freshness thuần túy | Lỗi auth/TLS dễ bị nhầm với lỗi cache |
| **Blob store, cleanup** | Vị trí lưu nội dung và vòng đời nội dung đã cache | Cache bị dọn thường xuyên → tăng miss/download | Cache phình to, tốn dung lượng |

Các trường “Maximum ... age” là cấu hình **chính sách thời gian** chứ không phải cam kết “đến giây thứ N mọi client lập tức nhận bản mới”. Độ mới thực tế còn phụ thuộc lúc request tiếp theo xuất hiện, Maven/npm/Docker client caching, proxy/group, upstream và việc revalidation thành công.

**Không lấy TTL làm cơ chế bắt buộc kiểm tra bảo mật.** Security scanning, signature verification, SBOM và provenance là các lớp khác, cần tích hợp riêng.

### 4.1. Một lần tải đi qua cache như thế nào?

~~~mermaid
flowchart TD
    A["Client yêu cầu asset / metadata"] --> B{"Nexus proxy có thể phục vụ từ cache?"}
    B -->|"Có, còn phù hợp"| C["Trả dữ liệu từ cache"]
    B -->|"Chưa có hoặc cần kiểm tra lại"| D{"Remote upstream truy cập được?"}
    D -->|Có| E["Kiểm tra / tải theo giao thức format"]
    E --> F{"Upstream trả nội dung?"}
    F -->|Có| G["Cập nhật cache, trả kết quả"]
    F -->|Không tìm thấy| H["Trả 404, có thể ghi negative cache"]
    D -->|Không| I["Trả lỗi hoặc xử lý theo cơ chế cache/format hiện có"]
~~~

Sơ đồ là mô hình tư duy. Nexus **không bảo đảm** rằng một yêu cầu chưa có nội dung sẽ thành công trong lúc upstream lỗi; kết quả đối với nội dung đã cache nhưng cần revalidation cũng phụ thuộc phiên bản, format và trạng thái. Hãy **thử nghiệm outage** trong lab thay vì giả định có fallback offline tự động.

### 4.2. Sự đánh đổi freshness và availability

Một cấu hình cache lâu có thể giúp nhiều request trúng cache và giảm phụ thuộc upstream, nhưng:

- Metadata mới hoặc tag vừa thay đổi có thể đến client chậm.
- Một package vừa publish có thể bị 404 tạm thời nếu negative cache còn hiệu lực.
- Cache không thay thế mirror bất biến, backup hay kế hoạch khôi phục sau sự cố.

Một cấu hình quá ngắn có thể phát hiện thay đổi nhanh hơn nhưng khi upstream trục trặc, request cần kiểm tra lại có thể thất bại. **Độ bền vận hành cần được thiết kế trên nhiều lớp**: hosted cho artifact nội bộ, pin version/digest, cache phù hợp, retry có giới hạn và giám sát upstream.

## 5. Chọn chính sách theo đặc tính Maven, npm và Docker

Không có một con số TTL tối ưu cho mọi định dạng. Bảng sau chỉ là **định hướng quyết định**, không phải giá trị mặc định hoặc khuyến nghị số phút cố định của Sonatype.

| Workload | Freshness quan trọng nhất | Cách thiết kế |
| --- | --- | --- |
| **Maven Central release proxy** | Version mới xuất hiện trong metadata; release JAR đã có kỳ vọng bất biến | Cache component hiệu quả; metadata đủ mới theo tốc độ phát hành và SLO của CI |
| **Maven snapshot proxy** (nếu thực sự proxy nguồn SNAPSHOT được hỗ trợ) | `maven-metadata.xml` và timestamped snapshots | Đặt mục tiêu cập nhật metadata ngắn hơn; đo tải và xác minh client update policy |
| **npm public proxy** | Danh sách version và dist-tag `latest`/`next` | Đo độ trễ nhận version mới; không dùng dist-tag biến động trong release build |
| **Docker registry proxy** | Mapping tag → manifest/digest; layers theo digest ít thay đổi | Pin digest cho CD; tính rate-limit, TLS/auth và endpoint Registry API |
| **Build artifact nội bộ** | Bản vừa CI publish lên hosted có sẵn | Đọc trực tiếp hosted hoặc qua group; không cần vòng qua proxy upstream công cộng |
| **Release/production CI** | Tính tái lập và truy vết hơn “luôn mới nhất” | Pin GAV/version/digest/lockfile; không thay đổi dependency tùy thời điểm |

### 5.1. Maven: client cache có thể che thay đổi của Nexus

Maven dùng local repository ở `~/.m2/repository` và **update policy** cho metadata/snapshot. Dù Nexus đã kiểm tra upstream và thấy version mới, Maven client vẫn có thể không yêu cầu lại metadata ngay theo chính sách client.

Ví dụ một phiên bản snapshot được cập nhật nhưng CI vẫn dùng bản cũ. Khi điều tra cần kiểm tra **cả hai phía**:

- Maven `settings.xml` và repository/mirror/group thực tế.
- Local cache, update policy, `maven-metadata.xml` và một lần thử `mvn -U` trên runner **sạch**.
- Metadata của proxy/hosted trên Nexus, tuổi cache, upstream URL và thành viên group.
- Tọa độ GAV, timestamped snapshot cụ thể và checksum.

**Không tăng hoặc giảm Nexus metadata TTL vô điều kiện** khi nguyên nhân là local Maven cache hoặc một group không chứa repo cần thiết.

### 5.2. npm: dist-tag là alias, không phải version

Giả sử `@example/ui-kit@2.4.0-dev.16` đã publish, nhưng dist-tag `next` trên upstream vừa đổi sang `2.4.0-dev.17`. Nexus npm proxy có thể chưa thấy metadata mới; npm client cũng có cache và lockfile ảnh hưởng kết quả.

Để build ổn định, ưu tiên version cụ thể và dùng `npm ci` với lockfile. Không hiểu nhầm việc `npm view ... dist-tags` chưa thay đổi là package tarball bị hỏng; có thể **metadata alias** đang cũ trong một tầng cache.

### 5.3. Docker: tag khác digest

Các yêu cầu theo tag như `example/api:stable` có thể trả tới manifest khác sau khi upstream đổi tag. Bản theo digest `example/api@sha256:...` dùng định danh nội dung cụ thể hơn.

Docker client thường cần một **registry endpoint** theo host/port/connector/reverse proxy riêng, không phải endpoint Maven tại `/repository/maven-public/`. Nếu proxy registry được cấu hình sai host, token realm, TLS hoặc Docker Registry API, request lỗi có thể không liên quan đến TTL.

**Đề xuất cho CD:** ghi digest sau build/push, triển khai theo digest và giữ đúng image đó đủ lâu để rollback. Cache freshness của tag vẫn hữu ích cho người dùng/dev muốn cập nhật, nhưng không phải nguồn quyết định artifact production.

## 6. Định lượng sự đánh đổi: mô hình request đến upstream

Giả sử **ví dụ giả định trong lab**:

- 50 client độc lập yêu cầu **cùng một metadata key** một lần mỗi phút.
- Tổng thời gian quan sát là 60 phút.
- Nếu không có cache chung, mỗi yêu cầu sẽ đi tới upstream.
- Nếu Nexus proxy dùng một TTL metadata 10 phút và liên tục nhận traffic, một lần kiểm tra thành công có thể phục vụ các lần yêu cầu sau trong một cửa sổ.
- Giả định đơn giản không có race/concurrent revalidation, cache eviction, client cache hay biến động cấu hình.

Khi **không có cache**:

~~~text
50 clients × 60 requests/client/hour = 3.000 upstream requests/hour
~~~

Với **cache chung có TTL lý tưởng 10 phút**:

~~~text
60 minutes / 10 minutes ≈ 6 revalidations/hour/key

Độ giảm số request trong ví dụ:
1 - (6 / 3.000) = 99,8%
~~~

**Đây là ước lượng mô hình, không phải số đo Nexus thực tế.** Hành vi Nexus còn phụ thuộc TTL thực sự, concurrency, các key khác nhau, client-side caching, upstream conditional request và lỗi. Dữ liệu thực phải lấy từ Nexus logs/metrics, reverse proxy/egress logs hoặc upstream registry nếu có quyền quan sát.

### 6.1. TTL dài hơn đem lại điều gì?

Trong mô hình đơn giản, nếu request được phân bố đều theo thời gian và không có invalidation chủ động:

- Cửa sổ có thể quan sát metadata cũ sau khi upstream thay đổi **tối đa xấp xỉ TTL** kể từ lần cache hợp lệ cuối, *nếu* tầng upstream/client không thêm trễ và lần revalidation thành công.
- TTL 5 phút → nhiều lần xác minh upstream hơn, nhưng metadata mới có thể được phát hiện sớm hơn.
- TTL 30 phút → ít lần xác minh hơn, nhưng thời gian chậm cập nhật có thể dài hơn.
- TTL bằng 0 (nếu được recipe hỗ trợ với ý nghĩa tương ứng) không mặc nhiên bảo đảm *mỗi* request đều đến upstream hoặc không cache ở tầng client.

Độ trễ thấy bản mới có thể gồm:

~~~text
Thời gian từ lúc upstream đổi đến khi client thấy
  ≈ chờ Nexus cần revalidate
  + chờ client yêu cầu lại / hết cache local
  + độ trễ upstream / CDN / propagation
  + thời gian retry khi một tầng có lỗi
~~~

Các thành phần có thể chồng lấp thay vì cộng tuyến tính; công thức chỉ nhấn mạnh **không có một TTL duy nhất quyết định toàn bộ freshness**.

### 6.2. Một bài toán chi phí khác: bytes khác số request

Một metadata revalidation nhỏ có thể ít tốn bandwidth hơn tải nguyên Docker layer lớn. Vì vậy đừng chỉ tối ưu **tổng số request** mà quên:

- Request upstream nào là metadata/manifest, request nào tải blob lớn?
- Cache hit byte ratio so với request hit ratio?
- Độ trễ p95/p99 của lần cold miss và revalidation?
- Những request bị `429 Too Many Requests`, `5xx` hoặc timeout?
- Cache có làm đầy ổ đĩa dẫn tới cleanup thường xuyên và tải lại không?

Một thiết kế tốt giảm request/bytes ở nơi có ích trong khi vẫn đạt **SLO độ mới** của nghiệp vụ.

## 7. Quy trình cấu hình trong Nexus (không phụ thuộc ảnh UI)

Tên menu có thể khác giữa các bản phát hành. Với một Maven/npm/Docker **proxy repository** đã được phê duyệt:

1. Kiểm tra **format + type**: proxy phải đúng hệ sinh thái client; group đọc phải chứa member cùng format.
2. Xác nhận **remote storage URL**, TLS, credential upstream (nếu cần), proxy HTTP/firewall và khả năng truy cập.
3. Xem mục **Caching** của repository: nhận diện trường tương đương **Maximum metadata age** và **Maximum component age** nếu recipe cung cấp.
4. Xem **Negative Cache**, trạng thái bật/tắt và TTL tương ứng nếu có.
5. Ghi lại **đơn vị thời gian do phiên bản UI/API hiển thị**, mặc định hiện hành và giới hạn hợp lệ; đừng đoán rằng mọi giá trị đều tính theo giây hoặc phút.
6. Xác định blob store, cleanup/retention, quyền đọc và lịch theo dõi dung lượng.
7. Thay **một tham số mỗi lần** trong môi trường lab; đo request/bytes upstream, thời gian phát hiện version/tag mới và lỗi cache miss.
8. Áp dụng lên production bằng change record có rollback, giám sát sau thay đổi và lịch kiểm tra.

### Ma trận policy minh họa (không phải số mặc định)

| Workload | Mục tiêu freshness do đội đặt | Quyết định cần kiểm chứng |
| --- | --- | --- |
| Snapshot Maven nội bộ | “CI nhận metadata mới trong vài phút” | Có thật sự cần proxy? Nếu hosted đã có bản mới, xem Maven client/group trước; nếu proxy nguồn snapshot, thử metadata age ngắn |
| Maven release công cộng | “Build reproducible và ít tải upstream” | Pin version, cho cache component hiệu quả; metadata age theo tốc độ release mới cần phát hiện |
| npm `next` trong lab | “Thấy dist-tag đổi trong khoảng thời gian chấp nhận” | Điều chỉnh metadata policy nếu có, đồng thời loại ảnh hưởng npm cache/lockfile |
| Docker production | “Dùng đúng image đã duyệt” | Dùng digest; TTL tag không phải tiêu chí bảo vệ chính |
| Khoan dung khi upstream lỗi | “Những artifact quan trọng vẫn phân phối được” | Đo cache warm, backup/mirror dự phòng, thử outage; không mặc định cache bảo đảm offline |

**Không bịa giá trị mặc định chung.** Các thông số cần dựa vào bản Nexus thực tế, upstream rate-limit, số request và yêu cầu phát hành của tổ chức.

## 8. Kiểm thử cache từ client trên môi trường lab

Mục tiêu là quan sát **thay đổi của upstream và từng tầng cache** mà không tác động repository production. Có thể dùng upstream/registry thử nghiệm do nhóm kiểm soát để tạo version/tag mới có chủ đích. Tránh thử bằng cách ghi đè một release thật.

### 8.1. Các giai đoạn của một test case

~~~text
T0:    Cache chưa có key thử nghiệm; client yêu cầu -> cold miss
T1:    Client yêu cầu lại -> có thể là hit/được phục vụ từ cache
T2:    Upstream publish version/tag mới hoặc tạo key trước đó chưa tồn tại
T3:    Client hỏi lại khi TTL chưa hết -> có thể vẫn thấy metadata/404 cũ
T4:    Đến lượt revalidation hợp lệ -> kỳ vọng thấy dữ liệu mới nếu upstream ổn
T5:    Ghi request count, bytes, status, latency, thời điểm thấy bản mới
~~~

Các mốc là mô hình, không giả định Nexus sẽ trả 304 hay có cùng HTTP status ở mọi format. Thử bằng **client thật** và chỉ dùng phép kiểm tra HTTP bổ sung khi cần.

### 8.2. Maven: thử từ local repository cô lập

Đặt Maven group URL đúng môi trường trong file settings riêng của lab:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-lab</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Nếu group riêng tư, bổ sung `server` cùng ID `nexus-lab` với credential lấy từ CI secret; không ghi token vào Git.

Trên Linux/macOS, từ một dự án Maven lab:

~~~bash
SETTINGS_FILE=/secure/path/nexus-lab-settings.xml
LOCAL_REPO="$(mktemp -d)"

# Mỗi key thử nghiệm phải tồn tại trên một thành viên group/upstream được kiểm soát.
mvn -B -ntp -U -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=com.example.lab:cache-demo:1.0.0
~~~

- Lần đầu: local cache rỗng; Maven gọi Nexus nếu mọi config đúng.
- Lần sau với **cùng local repo**: Maven có thể không gọi Nexus vì cache local. Đó là **client hit**, không chứng minh proxy hit.
- Muốn so hai request Nexus, dùng **hai local repo mới** hoặc client HTTP phù hợp và quan sát log Nexus; không xóa kho mặc định `~/.m2`.
- Với version SNAPSHOT, kiểm tra Maven update policy, timestamped metadata và `-U`; nếu chỉ một client cache bản cũ, thay Nexus TTL có thể không giải quyết vấn đề.

Để quan sát 404 negative cache, chọn một **tọa độ chưa tồn tại ở lab**, thử resolve và ghi timestamp/status. Publish tọa độ đó lên upstream kiểm soát được rồi thử từ local repo mới theo các mốc. Chú ý Maven còn cache kết quả tải thất bại trong `.lastUpdated`; dùng local repo mới để phân biệt với negative cache của Nexus.

### 8.3. npm: phân biệt package version và dist-tag

Giả sử upstream lab có gói `@example/cache-demo`:

~~~bash
# Xem metadata dist-tags qua Nexus group/proxy.
npm view @example/cache-demo dist-tags \
  --registry=https://nexus.example.com/repository/npm-all/

# Xem version cố định theo nguồn đọc Nexus.
npm view @example/cache-demo@1.0.0 version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Thực hiện các lệnh từ client lab, với registry/token đã cấu hình đúng quyền. Sau khi upstream thay `next` hoặc publish `1.0.1`, so sánh kết quả qua Nexus và trực tiếp upstream **chỉ khi tổ chức cho phép**. Không dùng cùng một `npm install` với lockfile đã ghim để kết luận dist-tag đã được cập nhật: lockfile có thể khiến npm không cần hỏi lại alias.

### 8.4. Docker: so sánh tag và digest

Với Docker proxy endpoint đã cấu hình TLS/auth:

~~~bash
docker login docker-proxy.example.com

# Quan sát manifest qua registry endpoint đã được triển khai cho lab.
docker buildx imagetools inspect docker-proxy.example.com/lab/cache-demo:stable
~~~

Nếu Buildx không có sẵn, dùng công cụ OCI/Docker tương thích theo tiêu chuẩn nhóm vận hành. Khi upstream đổi mapping tag `stable` trong lab, ghi thời điểm Nexus thấy digest mới. Với bản `@sha256:...`, kiểm tra có thể kéo đúng digest cũ khi dữ liệu vẫn được giữ.

Lưu ý Docker Registry API, auth/token, reverse proxy và remote registry có nhiều hành vi riêng; lỗi `401`, `429` hoặc TLS có thể không phải lỗi TTL.

## 9. Negative cache: vì sao package vừa publish vẫn trả 404?

Đây là tình huống đặc biệt dễ gây hiểu lầm:

1. Lúc 10:00, CI runner hỏi phiên bản `cache-demo:1.0.1` **chưa tồn tại** trên remote.
2. Nexus proxy nhận phản hồi không tìm thấy và có thể **lưu kết quả âm tính** theo policy.
3. Lúc 10:02, upstream publish `1.0.1`.
4. Lúc 10:03, runner mới hỏi lại qua Nexus nhưng vẫn có thể nhận 404 từ negative cache.
5. Khi negative entry hết hạn, được invalidation đúng cách hoặc chính sách cho phép kiểm tra lại, request sau mới thấy artifact mới.

**Chẩn đoán theo thứ tự:**

- Artifact **thật sự đã publish và truy cập được trên upstream** chưa? Kiểm tra path và metadata, không chỉ nhìn tên pipeline “success”.
- Client có dùng đúng proxy/group member và đúng GAV/package/version không?
- Lỗi 404 đến từ **Nexus negative cache**, từ **Maven/npm local cache**, hay từ **upstream**/remote auth?
- TTL negative cache được cấu hình bao lâu và lần request đầu tiên xảy ra lúc nào?
- Có cần **invalidation có mục tiêu** trong lab hay nên chờ hết thời hạn để tránh tăng upstream load?

**Không tắt negative cache toàn bộ chỉ để giải quyết một package lab.** Với nhiều CI job yêu cầu version sai hoặc do dependency graph lỗi, negative cache là lớp bảo vệ upstream khỏi hàng nghìn request vô ích.

Nếu upstream trả `401`, `403`, `429`, `5xx` hoặc response lỗi không chuẩn, không được mặc định Nexus sẽ cache nó giống 404. Đọc log và xác minh hành vi của format/phiên bản cụ thể.

## 10. Khi nào invalidation cache là lựa chọn đúng?

**Cache invalidation** làm Nexus xem một phần trạng thái cache là cần kiểm tra lại; tùy thao tác và phiên bản, nó có thể ảnh hưởng metadata/negative entries và làm tăng request tiếp theo. **Không được đồng nhất invalidation với xóa toàn bộ blob store hoặc thực hiện cleanup.**

| Tình huống | Hành động ưu tiên | Khi nào cân nhắc invalidation? |
| --- | --- | --- |
| Upstream vừa publish một version hoàn toàn mới, Nexus còn 404 | Xác minh upstream và client local cache trước | Khi freshness SLO quan trọng và negative cache thực sự là nguyên nhân |
| npm dist-tag vừa đổi, Nexus còn metadata cũ | Kiểm tra alias/URL/client cache và metadata age | Khi có căn cứ metadata đang stale trên proxy |
| Docker tag trả digest cũ | Kiểm tra Docker client/registry endpoint và policy tag | Khi cần cập nhật mapping tag trong môi trường phù hợp; CD production vẫn dùng digest pin |
| Lỗi TLS hoặc upstream `401/429` | Sửa certificate, credential, quota hoặc timeout | Invalidation không chữa lỗi upstream |
| Blob store sắp đầy | Cleanup/retention qua Nexus theo quy trình được hỗ trợ | Invalidation không thay tác vụ dọn blob |
| Có thông tin artifact release bị ghi đè ở upstream | Dừng, điều tra integrity và provenance | Không chỉ invalidation để “nhận bytes mới”; xem xét sự cố chuỗi cung ứng |

Quy trình an toàn:

1. Chụp log/metrics, ghi repository, format, path/GAV, timestamp và trạng thái upstream.
2. Xác định chính xác tầng stale: client, proxy metadata, negative cache, Docker tag hay một CDN khác.
3. Xem chức năng tương đương **Invalidate cache** trong Nexus cho đúng repository, hoặc REST API phù hợp phiên bản khi được hỗ trợ. Thao tác có thể có tác dụng trên phạm vi rộng; đánh giá blast radius trước.
4. Nếu bắt buộc thực hiện, làm trong cửa sổ phù hợp và giám sát upstream requests/rate limit sau đó.
5. Thử lại từ **client mới**, kiểm tra đúng version, checksum/digest và cập nhật tài liệu vận hành.

**Không xóa trực tiếp file trong blob store hoặc database** để ép Nexus quên một artifact; như vậy có thể làm metadata và bytes mất tính nhất quán. Không chạy nhiều thao tác invalidation lặp liên tục khi upstream đang outage.

## 11. Quan sát và đo hiệu quả cache

Một policy tốt phải đo được. Trước khi chỉnh TTL, thu thập ít nhất một chu kỳ build/ngày làm baseline, có phân tách theo định dạng và repo.

| Chỉ số | Điều muốn biết | Cảnh báo/điều tra khi |
| --- | --- | --- |
| **Lượng request đến upstream** (request/phút, theo host/format) | Nexus giảm áp lực upstream được bao nhiêu? | Tăng bất thường sau thay TTL/cleanup |
| **Bytes tải từ upstream** | Proxy tiết kiệm bandwidth được bao nhiêu? | Cold miss lặp tải large blob |
| **Cache hit/miss** (nếu có telemetry phù hợp) | Nội dung có thường được phục vụ lại không? | Hit ratio giảm khi workload không đổi |
| **Metadata freshness lag** | Từ lúc upstream thay đổi đến khi client thấy qua Nexus mất bao lâu? | Vượt SLO do đội đặt |
| **Negative cache hit / repeated 404** | Có spam path sai hay đang chặn version mới? | 404 kéo dài sau publish đã xác minh |
| **Upstream error/429/5xx/latency** | Remote có chậm hoặc từ chối không? | Rate limit hoặc p95/p99 tăng |
| **Nexus blob store và filesystem** | Cache có làm đầy đĩa không? | Dung lượng/inode thấp; cleanup tăng |
| **CI build failures by GAV/repository** | Lỗi phụ thuộc thực tế có giảm không? | Nhiều job fail vì metadata cũ/thiếu |
| **Thời gian cold vs warm download** | Lợi ích latency của cache | Warm nhanh nhưng cold liên tục thất bại |

Không phải mọi metric đều được Nexus expose sẵn với cùng tên ở mọi edition. Có thể tổng hợp từ access log, request log, reverse proxy, CI telemetry, network egress và chức năng quan sát của phiên bản Nexus đang dùng. Tránh ghi credentials hoặc private token ra các log dùng để đo.

### 11.1. Đặt SLO có thể kiểm chứng

Ví dụ **mục tiêu nội bộ giả định**:

- Version npm mới trong registry lab được nhìn thấy qua Nexus trong vòng **15 phút** ở 95% bài thử.
- Maven release build **không** dùng version ranges hay SNAPSHOT không pin khi vào production.
- Upstream rate limit **không** gây thất bại hàng loạt trong giờ CI cao điểm.
- Proxy có đủ dung lượng và cleanup không làm xóa những artifact cần để build/rollback theo quy trình.

Sau khi định SLO, thay từng tham số (metadata age, negative TTL, cleanup cadence), lặp phép thử và so sánh: **freshness lag, upstream requests, bytes, p95 latency, error rate**.

### 11.2. Bài toán tối ưu nhiều mục tiêu

Không chỉ nhìn cache hit ratio. Một TTL quá dài có thể đạt hit ratio cao nhưng dữ liệu cũ; TTL quá ngắn có thể có độ mới cao hơn nhưng làm upstream bị `429`, khiến CI lỗi.

Một đánh giá đơn giản:

~~~text
Policy A: metadata TTL ngắn
  + Phát hiện version/tag mới sớm hơn trong thử nghiệm
  - Tăng revalidation và phụ thuộc upstream

Policy B: metadata TTL dài
  + Ít lần gọi upstream hơn
  - Có thể làm chậm nhận biết thay đổi metadata

Policy C: TTL phân hóa theo format/nguồn + pin version cho production
  + Dành độ mới cho metadata cần thiết, giữ build ổn định
  + Giảm phụ thuộc alias/tag biến động trong CD
  - Cần đo đạc và vận hành cấu hình có chủ đích
~~~

Đây là khung đánh đổi, không phải bảng xếp hạng tuyệt đối; độ tốt phụ thuộc workload, khả năng hỗ trợ của Nexus version và upstream.

## 12. An toàn chuỗi cung ứng và tính tái lập

Cache bảo vệ hiệu năng, **không tự xác minh nguồn artifact đáng tin**.

- **Upstream trust:** chỉ proxy tới registry được phê duyệt. Kiểm tra HTTPS/certificate và credential; tránh dùng endpoint HTTP hoặc bỏ xác minh TLS chỉ để tăng khả năng cache.
- **Dependency confusion:** khi group gồm hosted nội bộ và proxy công cộng, cần quy tắc namespace và quản trị thứ tự/khả năng phân giải artifact trùng tên. Không giả định “cache đã có” là đủ để tránh package từ nguồn ngoài chiếm tên nội bộ.
- **Immutability:** với release Maven/npm, dùng version cụ thể, write policy không cho ghi đè nơi phù hợp, checksum/lockfile/signature theo chính sách; với Docker, triển khai bằng digest.
- **Security response:** nếu upstream thu hồi artifact hoặc công bố sự cố, TTL dài có thể giữ bytes cũ; cần quy trình thu hồi/kiểm soát khẩn cấp và thông báo consumer. Giảm TTL không thay quét CVE, SBOM hay signature verification.
- **Reproducibility:** lockfile, dependency graph, Maven GAV, checksum/digest và build provenance nên đi cùng CI. Đừng yêu cầu “luôn version mới nhất” cho production nếu mục tiêu là tái lập bản đã kiểm thử.
- **Offline availability:** cache chỉ chứa những gì đã được tải và giữ. Bảo vệ artifact cốt lõi bằng hosted, retention, backup/restore và kế hoạch dự phòng thay vì dựa vào proxy đã warm một cách tình cờ.

Đặc biệt với Nexus lưu Maven/npm/Docker artifact cho CI/CD, một policy cache phù hợp phải hỗ trợ **cả tốc độ build lẫn khả năng giải thích chính xác điều gì đã được build/deploy**.

## 13. Bài thực hành: điều chỉnh TTL theo SLO thực nghiệm

**Bối cảnh:** Công ty có Nexus phục vụ nhiều CI runner. Maven group tổng hợp releases nội bộ và Maven Central proxy; npm group tổng hợp hosted và npm proxy; Docker proxy được dùng cho base images. Team nhận phản ánh “package vừa publish không thấy” trong khi upstream request/rate limit tăng cao.

### Nhiệm vụ A — lập bản đồ dữ liệu

Lập bảng cho từng yêu cầu:

| Yêu cầu | Cache/nguồn cần kiểm tra | Artifact/metadata cần quan sát |
| --- | --- | --- |
| Maven build cần release mới | Maven local, Nexus group, Maven proxy metadata | GAV, POM/JAR, danh sách version |
| npm `next` vừa chuyển | npm local/lockfile, Nexus npm proxy/group | Package metadata, dist-tag và tarball version |
| Docker `stable` vừa đổi | Local image, Docker proxy, upstream registry | Tag mapping, manifest/index digest |
| Một GAV trước đó 404 nay đã publish | Maven local failure cache, Nexus negative cache | Request timestamp, 404, phiên bản/đường dẫn mới |
| Docker CD cần đúng bản production | Registry và release manifest | Digest cụ thể, không phải alias `latest` |

### Nhiệm vụ B — đo baseline

1. Xác định proxy lab đang dùng **format/type**, remote URL, metadata/component age và negative cache TTL hiện có; ghi **đơn vị** theo UI thật.
2. Chuẩn bị upstream lab kiểm soát được và hai client độc lập để loại trừ client cache.
3. Thực hiện ít nhất một lần cold miss rồi nhiều lần warm request cùng key; ghi request count, bytes và latency qua Nexus/upstream.
4. Publish một version mới ở upstream hoặc cập nhật một alias/tag **chỉ ở lab**, đo thời gian tới khi Nexus thấy thay đổi.
5. Thử một key chưa tồn tại trước, publish key đó sau; đo thời gian negative cache không còn trả 404.
6. Thử outage giả lập của upstream lab, ghi yêu cầu nào còn được phục vụ và yêu cầu nào lỗi; không khẳng định cache bảo đảm offline khi chưa đo.

### Nhiệm vụ C — thay policy có kiểm soát

- Chọn hai cấu hình thử nghiệm có metadata age khác nhau và **giữ nguyên các biến khác**.
- Lặp test cùng số client, cùng nhóm artifact và cùng thời gian quan sát.
- So sánh tốc độ phát hiện nội dung mới, số upstream requests/bytes, thời gian tải và lỗi.
- Thử thay **negative cache TTL riêng** nếu bài toán chính là 404 trước khi package được publish.
- Đề xuất cấu hình cho Maven release, npm metadata và Docker tag, kèm SLO, điểm đánh đổi và kế hoạch rollback.

### Mẫu biên bản

| Trường | Giá trị cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thật được dùng trong thử nghiệm |
| Proxy repository | Name, format, remote URL, member group |
| Policy | Metadata age, component age, negative TTL, đơn vị |
| Client | Maven/npm/Docker version, cấu hình local cache |
| Key | GAV/package/dist-tag/image:tag/digest |
| Thời điểm | T0 yêu cầu đầu, T1 publish upstream, T2 phát hiện qua Nexus |
| Hiệu năng | Upstream request count/bytes, hit/miss nếu đo được, p95 latency |
| Kết quả | Freshness lag, error rate, ngưỡng SLO đạt/không đạt |
| Hành động | Giữ/chỉnh policy, invalidation có mục tiêu, rollback |

### Câu hỏi tự đánh giá

1. Vì sao một Maven dependency vừa được publish nhưng Maven client không thấy **chưa chắc** do Nexus TTL?
2. Negative cache có tác dụng gì và vì sao nó có thể khiến một package mới vẫn trả 404?
3. Tại sao không nên đặt metadata age rất ngắn cho tất cả repository chỉ để “luôn mới nhất”?
4. Khác nhau giữa cache metadata version/tag và cache JAR, npm tarball, Docker layer là gì?
5. Vì sao một npm dist-tag `latest` thay đổi không có nghĩa package version cũ đã đổi bytes?
6. Docker image theo tag và theo digest khác nhau thế nào khi dùng cho CD production?
7. Nếu upstream đang trả 429, invalidation toàn bộ proxy có thể làm tình hình xấu đi ra sao?
8. Nếu hit ratio cao nhưng CI vẫn tải package cũ, metric nào cần đo thêm?
9. Vì sao xóa file blob trực tiếp để làm “cache mới” là nguy hiểm?
10. Khi một release bị upstream ghi đè, TTL thấp có đủ giải quyết vấn đề toàn vẹn không?
11. Cache warm có phải backup không? Khi upstream mất, những request nào có thể vẫn thất bại?
12. Vì sao phải phân biệt số request upstream với bytes tải upstream?

## 14. Ghi nhớ

- **Freshness** và **upstream traffic** là hai mục tiêu cần cân bằng. TTL dài giảm kiểm tra lại nhưng có thể làm metadata/tag chậm cập nhật; TTL ngắn tăng độ mới kỳ vọng nhưng có thể gây tải/rate limit.
- **Metadata, component và negative cache phục vụ mục đích khác nhau.** Một bản 404 có thể được nhớ trong negative cache ngay cả sau khi upstream xuất hiện package mới.
- **Maven, npm, Docker đều có cache client riêng.** Phải xác định tầng stale trước khi sửa tham số Nexus.
- **Không có TTL tối ưu dùng chung.** Đặt SLO theo workload và phiên bản Nexus, đo upstream requests/bytes, freshness lag và tỷ lệ lỗi trước khi thay đổi.
- **Pin version/digest cho phát hành:** Maven release GAV, npm lockfile/integrity, Docker digest giúp bảo vệ tính tái lập ngay cả khi metadata hoặc alias thay đổi.
- **Invalidate có mục tiêu**, tránh xóa blob/database, không kỳ vọng invalidation giải quyết lỗi credential/TLS/rate limit hoặc thay backup.
- Một chiến lược cache có giá trị khi **CI/CD vừa đủ nhanh và ổn định, vừa xác định được chính xác artifact đã được tải và triển khai**.
