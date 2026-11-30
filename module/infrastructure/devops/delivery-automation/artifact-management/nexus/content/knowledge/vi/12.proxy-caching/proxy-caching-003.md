# Hiểu negative cache khi artifact chưa tồn tại

## Mục tiêu bài học

Sonatype Nexus Repository được dùng làm điểm truy cập tập trung cho Maven, npm, Docker và nhiều định dạng artifact trong CI/CD. Khi Nexus **proxy** một registry bên ngoài, không phải yêu cầu nào cũng tìm được package. Nếu upstream trả về kết quả “không tồn tại”, Nexus có thể ghi nhớ kết quả đó để **không phải hỏi lại upstream cho những yêu cầu lặp lại**. Cơ chế này gọi là **negative cache**, trên giao diện Nexus thường mang tên **Not Found Cache (NFC)**.

Negative cache giúp bảo vệ upstream khỏi các request vô ích, giảm latency và hạn chế nguy cơ bị rate limit. Nhưng nó cũng tạo ra một tình huống dễ gây nhầm lẫn: **artifact vừa được publish lên upstream vẫn có thể trả 404 qua Nexus proxy** cho đến khi bản ghi “not found” hết hạn hoặc cache được invalidated hợp lệ.

Bài thuộc chương **Proxy và cache** của module vận hành Sonatype Nexus Repository. Sau bài này, bạn có thể:

- Giải thích chu trình cache một **kết quả không tìm thấy**, phân biệt với cache binary và metadata đã tồn tại.
- Xác định nơi cấu hình **Not Found Cache Enabled** và **Not Found Cache TTL**, hiểu giá trị mặc định và đánh đổi khi thay đổi.
- Phân biệt Nexus **proxy**, **hosted**, **group**, cache ở Maven/npm/Docker client và cache ở hệ thống proxy/CDN khác.
- Chẩn đoán trường hợp “upstream đã có artifact nhưng Nexus vẫn trả 404” theo một chuỗi kiểm tra có bằng chứng.
- Dùng **Invalidate Cache** đúng phạm vi (UI hoặc REST API), không xóa artifact hay can thiệp blob store/database.
- Thiết kế chính sách TTL và runbook phù hợp cả hiệu năng, độ tươi của phiên bản và tính an toàn chuỗi cung ứng.
- Kiểm thử tình huống artifact chưa có → publish ở upstream → xuất hiện qua Nexus bằng môi trường thử nghiệm.

> **Phạm vi:** Nexus Repository 3.x, tập trung vào *proxy repositories*. Các trường Not Found Cache được Sonatype ghi nhận với giá trị mặc định **1.440 phút (24 giờ)**; mặc định thực tế có thể bị thay đổi bởi cấu hình/phiên bản. Hướng dẫn khái niệm và API dưới đây cần được đối chiếu với bản Nexus đang chạy. Không đánh đồng mọi lỗi HTTP 404 với negative cache.

## 1. Negative cache là gì?

### 1.1. Cache “đã tìm thấy” và “chưa tìm thấy”

Một proxy repository của Nexus nằm giữa client và remote registry:

~~~mermaid
flowchart LR
    Client["CI / Maven / npm / Docker"] --> Group["Nexus group đọc (tùy chọn)"]
    Group --> Proxy["Nexus proxy repository"]
    Proxy --> Remote["Registry upstream"]
    Proxy --> Pos["Positive cache: nội dung/metadata có thật"]
    Proxy --> Neg["Negative cache: kết quả không tìm thấy"]
~~~

Khi client hỏi một artifact, proxy có các tình huống khái niệm:

| Tình huống | Proxy làm gì? | Kết quả cho client |
|---|---|---|
| Có asset trong cache và còn hợp lệ | Phục vụ dữ liệu đã lưu; có thể kiểm tra cập nhật theo chính sách | Thường trả nội dung thành công |
| Chưa có asset, không có bản ghi “not found” còn hiệu lực | Hỏi upstream theo URL/định dạng được cấu hình | Trả kết quả upstream và có thể lưu cache |
| Upstream báo **không tìm thấy**, NFC bật | Ghi nhận kết quả âm theo TTL | Client thấy “not found” |
| Cùng yêu cầu lặp lại trong thời hạn NFC | Có thể trả “not found” **mà không hỏi lại upstream** | Client tiếp tục thấy “not found” |
| Bản ghi NFC hết hạn hoặc bị invalidate | Cho phép kiểm tra upstream lại | Nếu đã publish thì có cơ hội tải nội dung mới |

**Định nghĩa:** Negative cache là **bản ghi rằng một yêu cầu trước đó không tìm thấy nội dung ở nguồn remote**, không phải “một artifact bị lỗi” được lưu thành file JAR, tarball hoặc Docker layer. Mục đích của nó là tránh lặp lại các lần gọi upstream cho cùng yêu cầu trong một khoảng thời gian.

Không nên suy đoán rằng Nexus dùng nguyên một cache key chung cho mọi giao thức: cách biểu diễn URL, thông tin metadata, request và asset có thể khác giữa Maven, npm, Docker và phiên bản Nexus. Trong xử lý sự cố, phải xem **repository proxy cụ thể và đường dẫn thực tế** được client yêu cầu.

### 1.2. Vì sao negative cache có lợi?

Các hệ thống build có thể hỏi cùng một package không tồn tại hàng nghìn lần:

- Một nhánh CI vẫn yêu cầu dependency version bị viết nhầm.
- Dependency scanner/plugin kiểm tra nhiều phiên bản chưa từng được publish.
- Nhiều runner chạy song song cùng một commit, cùng phát sinh các request giống nhau.
- Một registry public đã từ chối một tọa độ version không hợp lệ.

Nếu **mỗi** request đều chuyển tiếp ra upstream, hệ thống phải chịu nhiều kết nối, TLS handshake, độ trễ và chi phí mạng. Remote registry có thể áp rate limit hoặc chặn traffic bất thường. NFC giúp tránh một phần chi phí đó.

### 1.3. Mặt trái: kết quả 404 có thể lỗi thời

Khi artifact **chưa tồn tại ở thời điểm truy vấn**, kết quả “not found” là chính xác. Nếu artifact **được publish sau thời điểm đó**, bản ghi âm trước đây có thể tiếp tục khiến client thấy 404.

Điều quan trọng là **phân biệt “chưa tồn tại lúc hỏi lần đầu” với “hiện tại không tồn tại”**. Negative cache không thể tự biết ngay rằng remote vừa xuất bản một version mới.

## 2. Ví dụ theo thời gian: 404 sau khi publish

Giả sử hệ thống có:

- **Upstream**: Maven hosted của một Nexus đối tác, ví dụ `https://upstream.example.org/repository/releases/`.
- **Downstream proxy**: `maven-partner-proxy` trên Nexus của công ty, trỏ tới upstream.
- **Group đọc**: `maven-company`, chứa `maven-partner-proxy` và các member đã được phê duyệt.
- **Artifact**: `com.example.partner:integration-client:4.2.0`.
- **Not Found Cache TTL**: `1440` phút — chỉ là cấu hình giả định theo default tài liệu.

### 2.1. Dòng thời gian

| Thời điểm ví dụ | Diễn biến | Quan sát |
|---|---|---|
| **09:00** | CI A hỏi `integration-client:4.2.0` qua group. Artifact chưa có ở upstream. | Remote trả 404; proxy có thể ghi nhận negative cache |
| **09:05** | Đối tác publish bản `4.2.0` lên upstream thành công. | Upstream đã có POM/JAR |
| **09:07** | CI B yêu cầu đúng artifact qua cùng Nexus proxy. | Vẫn có thể nhận 404 vì NFC cũ chưa hết hạn |
| **09:10** | Quản trị xác minh upstream có artifact và proxy có NFC; thực hiện targeted cache invalidation được phê duyệt. | NFC proxy bị purge; request sau có thể hỏi upstream |
| **09:11** | CI chạy lại với cache client được kiểm soát. | Nếu URL/quyền/metadata đúng, có thể tải được POM/JAR |
| **Không invalidate** | Chờ đến khi bản ghi NFC hết hạn theo TTL. | Request mới sau thời hạn có thể kiểm tra lại upstream |

~~~mermaid
sequenceDiagram
    participant CI as CI Maven client
    participant Group as Nexus Maven group
    participant Proxy as Nexus maven-partner-proxy
    participant Remote as Maven hosted upstream
    CI->>Group: GET integration-client-4.2.0.pom
    Group->>Proxy: Resolve artifact
    Proxy->>Remote: GET POM (chưa được publish)
    Remote-->>Proxy: 404 Not Found
    Note over Proxy: NFC ghi nhận lần không tìm thấy
    Proxy-->>Group: Not found
    Group-->>CI: 404
    Note over Remote: 09:05: publish thành công
    CI->>Group: GET cùng POM lần hai
    Group->>Proxy: Resolve cùng yêu cầu
    Note over Proxy: Negative cache còn TTL
    Proxy-->>Group: Not found (không cần hỏi upstream)
    Group-->>CI: 404
    Note over Proxy: TTL hết hoặc invalidate cache có kiểm soát
    CI->>Group: Thử lại khi client cho phép truy vấn
    Group->>Proxy: Resolve POM
    Proxy->>Remote: GET POM mới
    Remote-->>Proxy: 200 + POM
    Proxy-->>Group: POM
    Group-->>CI: 200
~~~

**Lưu ý:** Đây là mô hình giải thích, không khẳng định mọi định dạng và phiên bản đều thực hiện các bước đúng từng request như sơ đồ. Client còn có **cache riêng**; metadata, quyền truy cập, CDN và group merge cũng có thể ảnh hưởng thời gian thấy artifact. Thời gian trong bảng **không phải** cam kết artifact chắc chắn xuất hiện ngay sau một thao tác invalidate.

### 2.2. Câu hỏi “vừa publish xong, sao vẫn 404?”

Hãy tách hai mệnh đề:

1. **Upstream hiện có version 4.2.0**: chứng minh bằng GET đúng URL với identity có quyền đọc, hoặc bằng log publish và đọc lại từ nguồn gốc.
2. **Nexus proxy/group hiện trả version 4.2.0**: chứng minh bằng GET qua chính endpoint mà CI dùng.

Nếu (1) thành công còn (2) thất bại, **NFC là một giả thuyết đáng kiểm tra**, chứ chưa phải kết luận duy nhất. Có thể proxy trỏ sai upstream, group thiếu member, role/content selector chặn truy cập, metadata đã cũ, remote đang lỗi hoặc Maven giữ cache kết quả thất bại.

## 3. Ba chính sách cache thường bị nhầm lẫn

Trong cấu hình **proxy repository**, Sonatype phân biệt ít nhất ba nhóm tùy chọn:

| Tùy chọn | Cái gì được lưu/đánh giá? | Tác dụng chính | Liên quan đến artifact mới? |
|---|---|---|---|
| **Maximum component age** | Nội dung/component đã từng lấy được | Sau thời hạn, Nexus có thể hỏi remote để kiểm tra content có đổi không | Chủ yếu kiểm tra bản đã tồn tại; hữu ích với image tag có thể thay đổi |
| **Maximum metadata age** | Metadata phiên bản, chỉ mục/package information đã cache | Sau thời hạn, có thể làm mới danh sách phiên bản và khả năng resolve | Quan trọng khi remote thường xuyên có **version mới** |
| **Negative Cache Enabled + TTL** | Kết quả **không tìm thấy** từ lần hỏi remote trước | Trì hoãn việc hỏi lại cùng yêu cầu không tồn tại | Quan trọng khi artifact **từ chưa có chuyển sang đã có** |

Tài liệu Sonatype giải thích:

- **Not Found Cache TTL mặc định: 1.440 phút (24 giờ)**; nhập theo **phút**.
- **Maximum metadata age = 0** có ý nghĩa thường xuyên kiểm tra metadata mới khi cần; **-1** có thể ngăn việc kiểm tra phiên bản mới. Đây **không** phải giá trị thích hợp mặc định cho upstream thường xuyên phát hành.
- Với Maven release bất biến, **Maximum component age = -1** có thể tránh kiểm tra lại content đã có; không dùng suy luận này cho mọi nguồn có khả năng đổi tag/nội dung.
- Các giá trị mặc định hoặc cách diễn giải cụ thể theo format/version phải kiểm tra trên instance, đặc biệt khi chạy Docker proxy và upstream có tag mutable.

Nguồn: [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) và [How should I configure Proxy Repository Cache setting](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting).

### 3.1. Không dùng Maximum metadata age để thay TTL của NFC

Ví dụ `Maximum metadata age = 10` phút **không đồng nghĩa** mọi 404 sẽ tự biến mất trong 10 phút. Nếu một request asset riêng đã nằm trong Not Found Cache với TTL lớn hơn, nó có thể tiếp tục bị coi là chưa tồn tại. Ngược lại, nếu chỉ metadata bị cũ, giảm NFC sẽ không tự làm mới đúng phiên bản trong danh sách metadata.

### 3.2. Không dùng Maximum component age để xử lý một artifact chưa hề tồn tại

Trường này hướng tới **kiểm tra nội dung đã cache thành công**. Nếu client chưa từng lấy được phiên bản 4.2.0, vấn đề thường nằm ở **khám phá metadata**, **NFC**, nguồn upstream hoặc request path. Hãy chẩn đoán từng lớp, không đổi tất cả trường cache về `0` theo phản xạ.

### 3.3. Negative cache khác “client nhớ lần trước 404”

Maven có thể ghi trạng thái tải thất bại trong local repository, Gradle có dependency metadata cache, npm có cache client và Docker có cache layer/manifest. Vì thế **một client tiếp tục báo 404 chưa đủ chứng minh NFC của Nexus còn hiệu lực**.

Một phép thử tốt cần dùng cùng tọa độ và endpoint qua HTTP, so sánh với client sạch hoặc cache được kiểm soát. Không xóa toàn bộ cache của hàng trăm CI runner chỉ để xử lý một artifact nghi bị stale.

## 4. Negative cache nằm ở repository nào?

### 4.1. Proxy là nơi có NFC

Sonatype nêu rõ trong hướng dẫn xử lý lỗi: **group repository không có Not Found Cache riêng; Not Found Cache thuộc các proxy repository là member của group**. Như vậy:

- `maven-partner-proxy` có thể cache một lần upstream báo “không tìm thấy”.
- `maven-company` là group giúp client truy cập chung nhưng **không phải** một NFC độc lập cho mọi member.
- `maven-releases` hosted nhận artifact do pipeline publish; lỗi 404 ở hosted có thể đơn giản vì asset chưa được upload hoặc quyền/path sai — không mặc nhiên do NFC của một proxy khác.

Nếu group chứa nhiều proxy upstream, mỗi proxy có cấu hình NFC riêng. Cùng tên artifact xuất hiện hoặc không xuất hiện ở các member khác nhau, tùy nội dung và quyền.

### 4.2. Ví dụ hai đường đọc khác nhau

~~~mermaid
flowchart TD
    Maven["Maven client"] --> Group["maven-company (group)"]
    Group --> Host["maven-internal-releases (hosted)"]
    Group --> PX1["maven-central-proxy"]
    Group --> PX2["maven-partner-proxy"]
    PX1 --> Public["Maven Central"]
    PX2 --> Partner["Partner Maven hosted"]
    PX1 -.-> NFC1["Not Found Cache riêng của PX1"]
    PX2 -.-> NFC2["Not Found Cache riêng của PX2"]
~~~

**Điều cần nhớ:**

- Publish **trực tiếp vào hosted member** khác với publish vào **remote được một proxy member theo dõi**. Trường hợp remote publish sau lần 404 đầu tiên là tình huống NFC điển hình.
- Nếu artifact đã vào hosted cùng instance nhưng group chưa có member hoặc content selector từ chối, **invalidate proxy NFC không giải quyết** được thiếu group member/quyền.
- Một **group có thể cache/merge metadata riêng** theo format; invalidate group còn có thể ảnh hưởng các cache/member liên quan. Không gọi tên mọi stale metadata là NFC.

### 4.3. Vì sao không nên “clear cache toàn bộ”?

Invalidate cache trên **proxy cụ thể** tác động hẹp hơn. Invalidate **group** có thể lan tới các member của group và làm stale metadata được kiểm tra lại; đặc biệt các proxy có nhiều lưu lượng sẽ phát sinh thêm yêu cầu upstream.

Nexus **không xóa các binary đã cache** khi thực hiện Invalidate Cache thông thường; Sonatype mô tả thao tác này làm hết hạn cached metadata/component age và **purge Not Found Cache**. Nhưng nó **tạo áp lực kiểm tra lại từ xa**, nên cần chọn phạm vi đúng và quan sát lưu lượng sau thay đổi.

Nguồn: [Repository Actions](https://help.sonatype.com/en/repository-actions.html).

## 5. Chẩn đoán 404 theo định dạng artifact

### 5.1. Maven: chú ý GAV, POM/JAR và metadata

Giả sử CI yêu cầu:

~~~text
groupId:    com.example.partner
artifactId: integration-client
version:    4.2.0
~~~

Maven repository layout:

~~~text
com/example/partner/integration-client/4.2.0/
  integration-client-4.2.0.pom
  integration-client-4.2.0.jar

Cấp artifactId:
com/example/partner/integration-client/maven-metadata.xml
~~~

Một phép thử chỉ đọc từ máy có quyền truy cập Nexus:

~~~bash
NEXUS="https://nexus.example.org"
PROXY="maven-partner-proxy"
GROUP="maven-company"
PATH_TO_POM="com/example/partner/integration-client/4.2.0/integration-client-4.2.0.pom"

curl -sS -o /dev/null -w 'proxy_http=%{http_code}\n' \
  "$NEXUS/repository/$PROXY/$PATH_TO_POM"

curl -sS -o /dev/null -w 'group_http=%{http_code}\n' \
  "$NEXUS/repository/$GROUP/$PATH_TO_POM"
~~~

Ví dụ không chứa password và giả định quyền đọc cho phép request; nếu yêu cầu auth, phải cung cấp **read-only credential** qua cách an toàn và không ghi token vào URL/log.

**Khi phân tích:**

1. Xác nhận GAV và Maven path từ POM thực tế, không tự đoán dấu gạch/phiên bản.
2. Kiểm tra **upstream** thật sự có POM/JAR bằng một phép thử có quyền, hoặc evidence từ owner upstream.
3. Thử **proxy trực tiếp**, sau đó **group**: nếu proxy 200 nhưng group 404, xem group membership, rules, quyền và metadata, không vội đổ cho NFC.
4. So metadata cấp `artifactId` khi dùng version ranges/`latest`, và metadata cấp `-SNAPSHOT` khi dùng snapshot timestamp.
5. Xác nhận local Maven cache và chính sách update của client.

Ví dụ:

~~~bash
# Chạy trong Maven project dùng mirror tới Nexus đã cấu hình hợp lệ.
# -U yêu cầu Maven kiểm tra cập nhật dependency SNAPSHOT / metadata.
mvn -B -ntp -U -s settings.xml dependency:resolve
~~~

`mvn -U` **không thể bắt buộc Nexus bỏ qua NFC**. Nó xử lý hành vi kiểm tra ở Maven client; nếu proxy trả 404 từ negative cache còn hiệu lực, Maven có thể vẫn báo thiếu. Dùng local repository riêng khi cần loại bỏ ảnh hưởng cache trên CI runner:

~~~bash
mvn -B -ntp -U -s settings.xml \
  -Dmaven.repo.local=./.m2-nfc-test dependency:resolve
~~~

Chỉ dùng thư mục test được phép; không xóa `~/.m2` dùng chung trên máy runner.

### 5.2. npm: package metadata, scope và dist-tag

npm client thường cần registry metadata để tìm version và tarball. Ví dụ package nội bộ phát hành qua upstream npm registry, được Nexus proxy bằng `npm-partner-proxy`.

Nếu CI hỏi version **trước khi nó được publish**, một request npm đến upstream có thể trả Not Found. Negative cache proxy có thể lưu thông tin đó. Sau publish, có thể cần kiểm tra lại cả **package metadata** và **tarball** theo URL cụ thể.

Ví dụ truy vấn từ client với registry Nexus:

~~~bash
npm view @acme/checkout-utils@2.0.0 version \
  --registry=https://nexus.example.org/repository/npm-company/
~~~

**Không suy rằng mọi lỗi npm “No matching version found” đều do NFC.** Có thể package tồn tại nhưng version bị giấu bởi metadata lỗi thời, dist-tag `latest` chưa chuyển, package bị gỡ/quarantine, token không đủ quyền, upstream trả `429`, hoặc lockfile vẫn ghim bản khác.

Để phân biệt, kiểm tra:

- Registry thực tế trong `.npmrc` hoặc biến môi trường CI.
- Metadata package tại endpoint phù hợp và URL tarball được metadata công bố.
- Package name có scope (ví dụ `@acme/checkout-utils`); khi tự tạo HTTP URL cần mã hóa ký tự theo protocol, không tùy tiện suy đường dẫn từ tên hiển thị.
- `npm ci` dựa vào lockfile; vừa publish version mới **không làm một lockfile cũ tự cập nhật**.
- npm cache cục bộ, CDN/upstream và Nexus proxy cache có thể tạo các thời gian làm mới khác nhau.

**Một chiến lược tốt:** dùng `npm view` để xác minh registry/Nexus có nhìn thấy version, sau đó chạy `npm ci` trên workspace đã cập nhật lockfile và runner sạch/được kiểm soát. Không xóa tarball trong blob store để “ép” npm tải lại.

### 5.3. Docker/OCI: tag chưa tồn tại khác tag đã bị thay đổi

Với Docker proxy, client yêu cầu manifest theo tag/digest. Nếu upstream chưa có tag `payments-api:2.1.0` tại lần hỏi đầu, tùy format/endpoint, proxy có thể ghi nhận trạng thái không tìm thấy theo cache được hỗ trợ. Khi tag vừa xuất hiện, cần phân biệt:

- **Tag trước đó không tồn tại**: tình huống gần với negative cache.
- **Tag đã tồn tại nhưng được cập nhật để trỏ digest khác**: chủ yếu liên quan đến **Maximum component age** và hành vi cache manifest, không nên chỉ chỉnh NFC.
- **Manifest tồn tại nhưng layer không tải được**: có thể là permission, storage, upstream, digest/manifest hoặc protocol, không nhất thiết NFC.
- **Image thuộc hosted nội bộ**: không áp dụng một cách máy móc quy tắc NFC của proxy public.

Ví dụ thao tác đọc (chỉ trong môi trường được phép):

~~~bash
# Tên host/port của Docker registry qua Nexus phụ thuộc cấu hình
# Docker connector hoặc reverse proxy; ví dụ chỉ mang tính minh họa.
docker pull docker.nexus.example.org/library/sample:2.1.0
~~~

Khi log trả `manifest unknown` hoặc `not found`, ghi lại **registry host, repository path, tag/digest, thời điểm, identity** và xác minh upstream. Không tự chọc vào bucket chứa layer. Với production, nên pin image bằng **digest** khi cần tái lập chính xác bản đã phê duyệt.

## 6. Quy trình chẩn đoán “upstream có, Nexus vẫn 404”

### 6.1. Thu thập bằng chứng trước khi chỉnh cache

Một runbook ngắn gồm bảy câu hỏi:

1. Client nào báo lỗi: Maven, Gradle, npm, Docker hay HTTP script? **Thời điểm** và **request cụ thể** là gì?
2. URL Nexus đang truy cập là **group**, **proxy** hay **hosted**? Nếu group, member nào thực sự có thể chứa artifact?
3. Upstream đã publish thành công chưa? Có thể **đọc lại POM/JAR/package manifest** từ upstream bằng account được phép không?
4. Cùng artifact qua **proxy trực tiếp** có 404 hay chỉ group mới 404?
5. Proxy đó có **Not Found Cache Enabled** không, TTL bao nhiêu phút? Lần không tìm thấy đầu tiên diễn ra trước hay sau thời điểm publish?
6. Client có cache lỗi riêng hoặc dùng `--offline`, lockfile cũ, wrong version, wrong repository ID không?
7. Có bằng chứng rủi ro khác: `401/403`, routing rule, content selector, group member order, TLS/upstream outage, firewall/quarantine hoặc remote rate limit?

Nếu thiếu bằng chứng upstream có artifact, đừng cho rằng Nexus đang “giữ 404 sai”. Một bản publish có thể đang trong quá trình hoàn tất, đã bị reject hoặc được upload nhầm registry.

### 6.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    Start["Client báo artifact không tìm thấy"] --> Path{"Đúng GAV/package/tag và URL Nexus?"}
    Path -->|Không| FixPath["Sửa tọa độ, repo endpoint hoặc config client"]
    Path -->|Đúng| Origin{"Upstream/hosted gốc xác nhận artifact tồn tại?"}
    Origin -->|Không| Publish["Xem publish logs, quyền, version và nguồn thật"]
    Origin -->|Có| Kind{"Yêu cầu đang qua Nexus proxy?"}
    Kind -->|Không| Group["Kiểm tra hosted/group membership, RBAC, metadata"]
    Kind -->|Có| Direct{"Proxy trực tiếp vẫn báo không tìm thấy?"}
    Direct -->|Không| Group
    Direct -->|Có| NFC{"NFC bật và có dấu hiệu miss trước publish?"}
    NFC -->|Có| Invalidate["Xem xét invalidate đúng proxy / TTL sau phê duyệt"]
    NFC -->|Chưa rõ| Other["Xem metadata cache, upstream, auth, routing, logs"]
    Invalidate --> Check["Kiểm tra lại từ client cache riêng"]
    Other --> Check
    Group --> Check
    Check --> Result{"POM/JAR/package/manifest và client resolve thành công?"}
    Result -->|Có| Done["Ghi kết quả, bổ sung runbook và metrics"]
    Result -->|Không| Escalate["Điều tra sâu, hỗ trợ Platform/Sonatype khi cần"]
~~~

### 6.3. Bảng phân biệt nguyên nhân

| Tín hiệu | Có chắc là NFC? | Cần xác minh |
|---|---|---|
| Upstream vừa publish sau một lần 404, proxy vẫn 404 | **Khả năng cao hơn** | NFC enabled/TTL, thời điểm first miss, path và logs |
| Proxy 200, nhưng group 404 | **Không đủ** | Member group, quyền, metadata group, routing/selector |
| Hosted có artifact nhưng chưa trong group | **Không** | Thêm/điều chỉnh member sau review, xác minh read path |
| Maven vẫn lỗi, GET cùng POM qua proxy trả 200 | **Không còn là NFC ở proxy cho path đó** | `.m2`, `.lastUpdated`, mirror và policy client |
| npm view báo không có version, metadata upstream cũ | **Không đủ** | Dist-tag, metadata age, lockfile, upstream publish |
| Nexus trả `401/403` | **Không kết luận NFC** | Token, auth realm, role, content selectors |
| Gateway trả `502/504` | **Không kết luận NFC** | Network, proxy upstream, TLS, timeout |
| Upstream trả `429` | **Không kết luận NFC** | Rate limit, retry policy và điều phối traffic |
| Docker tag cũ vẫn ra digest cũ | **Có thể là cache nội dung** | Maximum component age, manifest/registry protocol |
| Cache đã invalidate, upstream thực vẫn 404 | **Không phải bản ghi NFC cũ còn hiệu lực là nguyên nhân chính** | Publish chưa có, nhầm URL, quyền/upstream |

HTTP `404` chỉ là **triệu chứng ở client**; chính sách auth/proxy đôi khi làm cùng một sự cố xuất hiện với mã lỗi khác. Chẩn đoán phải dựa vào nhiều điểm quan sát, không chỉ một log line.

## 7. Cấu hình Not Found Cache trong Nexus

### 7.1. Vào đúng proxy repository

Với tài khoản có quyền quản trị repository:

1. Mở **Settings → Repositories** (vị trí menu Classic UI có thể khác theo bản).
2. Chọn **proxy repository** cần kiểm tra, ví dụ `maven-partner-proxy`; không nhầm với `maven-company` group.
3. Kiểm tra **Negative Cache**: `Not Found Cache Enabled` và `Not Found Cache TTL` (đơn vị **phút**).
4. Ghi lại cấu hình hiện tại và **Maximum metadata age** / **Maximum component age** để hiểu toàn bộ chu trình.
5. Nếu cần thay đổi chính sách, ghi lý do, owner, mức tải upstream, kế hoạch rollback và kiểm thử trước khi Save.

Giá trị `1440` phút là mặc định Sonatype công bố, không có nghĩa tất cả tổ chức đang dùng 24 giờ. Người vận hành phải **đọc giá trị thực** đang cấu hình; việc trước đây thay từ 1.440 xuống 15 phút có thể là quyết định đã được cân nhắc để hỗ trợ pipeline đối tác.

### 7.2. Cân nhắc khi giảm TTL

Nếu proxy tới hosted nội bộ/đối tác vừa được publish thường xuyên, chờ 24 giờ có thể không đáp ứng SLA. Có thể đánh giá **TTL nhỏ hơn**, chẳng hạn 5, 15 hoặc 30 phút trong môi trường thử nghiệm, theo yêu cầu nghiệp vụ.

Đây là **ví dụ tham số để đo**, không phải mức tối ưu chung:

| Loại upstream | Hành vi | Định hướng chính sách |
|---|---|---|
| Public registry lớn, nhiều package không tồn tại | Nhiều request lặp lại; nguy cơ rate limit | Giữ NFC enabled và TTL đủ dài trừ khi có lý do rõ |
| Nội bộ/đối tác publish version mới liên tục | Nhiều artifact bị hỏi trước khi xuất hiện | Giảm TTL có kiểm soát hoặc đồng bộ publish/consumer tốt hơn |
| Registry có rate limit thấp hoặc kết nối đắt | Mỗi miss gây thêm round trip và chi phí | Tránh TTL quá thấp và hạn chế request vô ích |
| Pipeline cần artifact ngay sau publish | Độ tươi quan trọng hơn một số cache hit | Thiết kế trigger sau publish, kiểm tra readiness và invalidate có chọn lọc |
| Upstream không đáng tin cậy | Có nguy cơ 404 do upstream/routing bất thường | Ưu tiên khắc phục upstream/policy; không tắt NFC tùy tiện |

**Trade-off:** TTL ngắn giảm cửa sổ 404 lỗi thời nhưng tăng số request đến upstream. TTL dài giảm request nhưng khiến artifact mới xuất hiện chậm sau một lần missing trước đó. Đừng tắt NFC toàn bộ registry chỉ vì một package xuất hiện chậm; phải hiểu request volume, dependency patterns và SLA.

### 7.3. Cân nhắc bảo mật và provenance

Không nên tạo một cơ chế tự động “thấy 404 là tắt cache hoặc chuyển sang registry public khác”. Việc bypass Nexus có thể:

- Vượt qua kiểm soát nguồn package và Repository Firewall/policy intake đang được áp dụng.
- Làm client tải một gói trùng tên từ nguồn không được phê duyệt (**dependency confusion**).
- Phá khả năng truy vết package/digest và gây khác biệt giữa dev/CI/production.
- Tiết lộ package name nội bộ cho registry ngoài.

Nếu thư viện nội bộ chưa có ở Nexus, ưu tiên xác minh **pipeline publish và nguồn gốc thật**, thay vì thêm một public fallback vào Maven/npm/Docker client.

## 8. Làm mới bằng Invalidate Cache đúng phạm vi

### 8.1. Tác dụng thực tế của Invalidate Cache

Theo Sonatype, **Invalidate Cache**:

- Làm stale các giá trị cached liên quan **Maximum metadata age** và **Maximum component age** để request kế tiếp có thể kiểm tra lại upstream.
- **Xóa/purge Not Found Cache** của repository proxy liên quan.
- **Không xóa file binary/component đã cache** trong blob store.
- Có thể áp dụng tới các member liên quan nếu invalidate **group**; vì vậy nhóm có nhiều proxy có thể tạo nhiều HTTP request upstream ở lần sử dụng tiếp theo.

**Không nhầm** với `Cleanup Policy`, xóa component, `Compact Blob Store` hay rebuild search index. Những thao tác đó có mục đích và rủi ro khác, **không phải cách tiêu chuẩn để chữa stale 404 do NFC**.

### 8.2. Thao tác trên giao diện

Quy trình khuyến nghị trong sự cố:

1. Xác nhận bằng chứng: upstream có artifact, path đúng, NFC proxy có thể đang giữ negative result.
2. Chọn **proxy repository** có liên quan trong **Settings → Repositories**.
3. Thực hiện **Invalidate Cache** trên đúng proxy bằng tài khoản có quyền và theo quy trình thay đổi đã được phê duyệt.
4. Ghi thời điểm thao tác và repository bị ảnh hưởng.
5. Thử lại GET **đúng path** trên proxy/group, sau đó chạy Maven/npm/Docker client với cache được kiểm soát.
6. Theo dõi upstream request rate, lỗi 429/5xx và các pipeline khác sau khi cache được làm mới.

Khi một group có nhiều member, invalidate **proxy mục tiêu** thường là bước có tác động hẹp hơn. Chỉ invalidate group nếu cần làm mới metadata/group hoặc các member liên quan và đã chấp nhận tác động lan rộng.

### 8.3. REST API cho automation có phê duyệt

Nexus REST API có endpoint:

~~~http
POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache
~~~

API áp dụng cho **proxy hoặc group**, theo tài liệu tham chiếu của Nexus. Ví dụ dùng `curl` để invalidate **một proxy đã xác định rõ**:

~~~bash
NEXUS="https://nexus.example.org"
TARGET_REPOSITORY="maven-partner-proxy"

# Lệnh này gây thay đổi trạng thái cache: chỉ chạy sau phê duyệt.
# curl -u chỉ nêu username, có thể hỏi password tương tác;
# không nhúng password/token vào URL hoặc source code.
curl -sS -u ops-repository-admin -X POST \
  -o /dev/null -w 'invalidate_http=%{http_code}\n' \
  "$NEXUS/service/rest/v1/repositories/$TARGET_REPOSITORY/invalidate-cache"
~~~

Không chạy lệnh này trên production trong bài tập khi chưa có quyền và change approval. Mã HTTP thành công tùy endpoint/version; nên kiểm tra status và response theo API instance, **không tuyên bố thành công chỉ vì command đã thực thi**. Nếu trả 401/403, kiểm tra quyền API; nếu 404, xác minh tên repository và API base path.

**Trong automation CI:** không phát token quản trị Nexus cho tất cả pipeline dự án. Nếu muốn invalidate sau khi upstream publish, dùng workflow riêng có bảo vệ, chỉ cho phép repository định danh được phê duyệt, hạn chế tần suất và ghi audit. Một cơ chế tốt hơn đôi khi là cho consumer chờ **bằng chứng upstream và Nexus đã sẵn sàng** thay vì xóa cache trên mọi lần build.

### 8.4. Điều cần lưu ý sau invalidate

- Request sau invalidate vẫn có thể trả 404 nếu upstream chưa có nội dung hoặc path/quyền sai.
- Maven/Gradle/npm client có thể còn cache kết quả thất bại và không tạo request mới; hãy kiểm tra bằng client test/cụ thể.
- Group metadata có thể được làm mới ở thời điểm khác tùy format và cấu hình; cần so proxy trực tiếp và group.
- Ở giờ cao điểm, invalidate nhiều group/proxy có thể làm tăng đột biến outbound requests. Giới hạn và theo dõi tác động.
- Nếu một artifact bị tạm khóa bởi policy bảo mật, **invalidate không được dùng để vượt qua quyết định chặn**.

## 9. Thiết kế vận hành để tránh negative cache gây gián đoạn CI

### 9.1. Không cho consumer chạy trước khi producer publish

Đối với upstream nội bộ hoặc đối tác do doanh nghiệp kiểm soát, một cấu hình cache tốt không cứu được pipeline có thứ tự không đúng.

~~~mermaid
flowchart TD
    Build["Producer build + test"] --> Publish["Publish vào upstream hosted"]
    Publish --> Verify["Read-back từ upstream bằng read-only account"]
    Verify --> Ready{"POM/JAR/manifest thực sự sẵn sàng?"}
    Ready -->|Không| Wait["Điều tra publish, chưa kích hoạt consumer"]
    Ready -->|Có| ProxyCheck["Kiểm tra qua Nexus proxy/group"]
    ProxyCheck --> ProxyReady{"Proxy đọc được?"}
    ProxyReady -->|Không| Diagnose["Xem NFC/TTL/metadata/quyền; invalidate có kiểm soát"]
    Diagnose --> ProxyCheck
    ProxyReady -->|Có| Consume["Kích hoạt CI consumer"]
    Consume --> Record["Ghi GAV/digest/checksum và kết quả"]
~~~

Nếu hai hệ thống là **cùng Nexus instance**, cân nhắc cho client dùng group có **hosted member** trực tiếp thay vì publish vào một upstream rồi đọc lại qua proxy không cần thiết. Nếu upstream do đối tác kiểm soát, cần giao thức bàn giao version/đường dẫn và xác minh publication hoàn tất trước khi fan-out CI.

### 9.2. Thiết lập SLA theo mức độ thay đổi của nguồn

Một chính sách cache không nên được chọn chỉ theo cảm giác “càng thấp càng mới”. Ví dụ:

- **Maven releases công cộng**: artifact version thường bất biến; NFC mặc định có thể hợp lý khi nhiều dependency sai.
- **Partner Maven releases**: đối tác phát hành 20 lần/ngày, CI nhiều khi hỏi version chưa có; cần TTL thấp hơn, nhưng đo trước outbound load.
- **npm public**: package metadata/dist-tag thay đổi; phối hợp NFC với metadata max age và policy supply chain.
- **Docker proxy**: tag có thể mutable; cần xem cả component cache age khi image tag đã tồn tại, chứ không chỉ NFC.

Tạo bảng theo dõi cho từng proxy: owner, remote URL, format, thông số max-age, NFC enabled/TTL, lưu lượng request, mức lỗi 404/429/5xx, đường xử lý khi upstream publish gói mới.

### 9.3. Tránh spam retry

Nếu CI thiếu package do NFC, retry mỗi giây trên hàng trăm runner **không chắc giúp thấy nhanh hơn** trong TTL. Nó chỉ tạo lưu lượng tới Nexus và tăng log. Dùng exponential backoff có giới hạn trong workflow hợp lệ, phân biệt lỗi tạm thời với version/path sai và dừng sau khoảng chờ có SLA. Khi có publication event tin cậy, dùng nó để điều phối consumer thay vì đoán thời điểm có gói.

## 10. Monitoring và dấu hiệu cần cảnh báo

### 10.1. Những số liệu nên ghi

| Nhóm chỉ số | Mục đích | Nguồn quan sát |
|---|---|---|
| HTTP status theo repository/format | Phát hiện tăng 404 bất thường | Nexus access/request logs, reverse proxy/ingress |
| Outbound request đến upstream | Biết proxy có hỏi lại hay không, nhận diện retry/rate limit | Nexus outbound logs/metrics, network telemetry |
| Tỷ lệ 429/5xx/timeout | Phát hiện upstream quá tải hoặc mạng lỗi | HTTP telemetry và logs |
| Thời gian từ publish tới first successful proxy read | Đo mức độ tươi thực tế theo SLA | Producer CI event + consumer test |
| Tần suất manual invalidate | Phát hiện cấu hình TTL không phù hợp hoặc pipeline hỏi trước publish | Audit/change log |
| Số cache invalidation theo group | Đánh giá tác động trên nhiều proxy | Repository management audit |
| Metadata/component/NFC TTL | Giúp liên hệ sự cố với chính sách cache | Nexus repository config snapshot |
| Nexus/CI client cache hit | Phân biệt cache của runner và cache của server | CI build log và monitoring |

Không giả định mọi phiên bản Nexus xuất sẵn một metric tên `negative_cache_hits`. Nếu không có counter công khai, thu thập bằng chứng từ **log, timeline request** và sự chênh lệch giữa upstream trực tiếp với proxy. Bật logging chi tiết phải có thời hạn và được phê duyệt vì log có thể chứa package names, URL nội bộ hoặc thông tin nhạy cảm.

### 10.2. Alert có ý nghĩa hơn “mọi 404 đều là sự cố”

Một tỷ lệ 404 cao có thể đến từ package/version sai trong ứng dụng; không phải cứ 404 là Nexus hỏng. Cảnh báo nên xét đồng thời:

- Một artifact **được xác nhận đã publish** nhưng **liên tục không tải được qua proxy** sau cửa sổ TTL/SLA.
- 404 mới xuất hiện đồng loạt sau thay đổi group member, proxy URL hoặc chính sách auth.
- Upstream bắt đầu trả 429/5xx sau khi giảm TTL hoặc invalidate nhóm lớn.
- Nhiều CI release job bị chặn dù upstream có package và đúng quyền.

Với tỷ lệ request, so sánh theo endpoint và team để tránh trộn 404 do “not found bình thường” với 404 của release quan trọng.

## 11. Các tình huống xử lý sự cố

### Tình huống A — Maven artifact mới ở đối tác nhưng proxy vẫn 404

**Bối cảnh:** Đối tác publish `com.example.partner:integration-client:4.2.0` lúc 09:05. Trước đó CI đã yêu cầu artifact lúc 09:00 và nhận 404. `maven-partner-proxy` đặt Not Found Cache TTL 1.440 phút.

**Suy luận:** NFC là ứng viên hợp lý vì request “không tìm thấy” đến trước publication. Không có gì lạ nếu một request tiếp theo qua proxy vẫn trả 404 trong TTL.

**Runbook:** xác minh upstream bằng POM/JAR GET có quyền; đọc config proxy và log; thử proxy trực tiếp; nếu đủ bằng chứng thì invalidate **proxy đích** theo change approval; thử lại bằng Maven cache riêng; nếu vẫn 404, kiểm tra metadata, group membership và role.

### Tình huống B — Maven POM ở proxy đã có nhưng group chưa thấy

**Bối cảnh:** GET POM qua `maven-partner-proxy` trả 200, nhưng GET đúng POM qua `maven-company` trả 404.

**Suy luận:** Không thể quy trực tiếp cho NFC còn giữ bản ghi âm của **proxy đối với cùng path** vì proxy đã trả POM. Cần xem **group membership, content selector, metadata group, các điều kiện route và quyền**.

**Runbook:** so member list, thứ tự, quyền dùng credential giống CI; nếu chỉ metadata group lỗi thời, cân nhắc invalidate **group** sau khi đánh giá impact. Không chạy cleanup hoặc xóa blob.

### Tình huống C — npm vừa publish nhưng lockfile không đổi

**Bối cảnh:** Version `@acme/checkout-utils@2.0.0` đã tồn tại ở upstream và proxy đã trả metadata mới, nhưng `npm ci` vẫn cài bản `1.9.0`.

**Suy luận:** Có thể `package-lock.json` vẫn pin 1.9.0. Đây không phải vấn đề NFC nếu `npm view ...@2.0.0` qua Nexus đã thành công.

**Runbook:** kiểm tra semver range, lockfile, registry trong `.npmrc`, version thực đã chọn; cập nhật dependency/lockfile qua quy trình review rồi chạy CI test. Không invalidate toàn registry nếu không cần.

### Tình huống D — Docker tag cũ vẫn trỏ manifest cũ

**Bối cảnh:** Upstream đổi tag `stable` sang digest mới. Nexus Docker proxy vẫn phục vụ digest cũ; chưa từng có 404 trước đó.

**Suy luận:** Đây thiên về **positive component cache/staleness**, không phải negative cache. Hãy kiểm tra maximum component age, upstream, registry manifest và policy immutable-tag của tổ chức.

**Runbook:** xác minh digest upstream qua công cụ được phê duyệt, xem caching policy của Docker proxy và cân nhắc invalidate theo phạm vi; với môi trường release, ưu tiên deployment theo digest đã phê duyệt để tránh tag mutable gây bất ngờ.

### Tình huống E — CI chạy `mvn -U` vẫn 404

**Bối cảnh:** Developer nói đã thêm `-U`, nhưng CI vẫn báo `Could not find artifact`.

**Suy luận:** `-U` yêu cầu **Maven client** cập nhật thông tin theo policy, không ép Nexus proxy bỏ NFC. Mặt khác, client có thể đang hỏi nhầm group/version hoặc không có quyền.

**Runbook:** thử request HTTP đúng POM/JAR tới proxy; kiểm tra upstream và TTL; nếu NFC được xác nhận thì invalidate đúng proxy theo quy trình; sau đó chạy lại `-U` trên cache riêng để tách server/client.

### Tình huống F — Nhiều 404 do package bị đánh máy sai

**Bối cảnh:** Một module POM chứa dependency `org.example:utilitiy:3.1` thay vì `org.example:utility:3.1`. Toàn bộ runner CI liên tục hỏi tên sai.

**Suy luận:** Đây là một trong những tình huống mà negative cache **đang có ích**, vì lặp lại hỏi upstream sẽ không tạo ra artifact.

**Runbook:** sửa tọa độ, mở PR và khóa version đúng. Không giảm TTL, tắt cache hoặc thêm registry public chỉ để làm im 404.

## 12. Bài tập thực hành: tái hiện negative cache trong staging

### 12.1. Chuẩn bị môi trường được phép

Bài tập chỉ thực hiện ở **Nexus staging/test**, không tác động production:

- Một **Maven hosted upstream** `maven-upstream-test` được phép upload bản thử.
- Một **Maven proxy downstream** `maven-upstream-proxy` trỏ đúng URL upstream. Có thể dùng hai instance Nexus hoặc một hệ thống test có cấu hình proxy/remote hợp lệ theo kiến trúc đã duyệt; tránh tạo vòng proxy hoặc xung đột endpoint.
- Một **Maven group** `maven-training-read` chứa proxy downstream.
- Một artifact định danh riêng chưa tồn tại, ví dụ `org.example.training:nfc-demo:0.0.7`.
- Tài khoản test publish chỉ được ghi hosted upstream; account consumer chỉ được read qua proxy/group.
- Đã ghi lại **NFC Enabled/TTL**, max component age, max metadata age và thời điểm bắt đầu.

### 12.2. Các bước thực hành

**Bước 1 — Xác nhận artifact chưa có ở upstream.** Tìm đúng POM/JAR bằng hosted URL và xác nhận nhận Not Found (không phải 401/403). Tránh tìm kiếm bằng tên gần giống.

**Bước 2 — Tạo lần không tìm thấy đầu tiên qua proxy.** Dùng HTTP GET hoặc một Maven client test với cache độc lập để yêu cầu đúng POM:

~~~bash
PROXY_BASE="https://nexus-staging.example.org/repository/maven-upstream-proxy"
ARTIFACT_PATH="org/example/training/nfc-demo/0.0.7/nfc-demo-0.0.7.pom"

curl -sS -o /dev/null -w 'first_proxy_http=%{http_code}\n' \
  "$PROXY_BASE/$ARTIFACT_PATH"
~~~

Lưu timestamp và response. Nếu proxy không trả 404, kiểm tra upstream đã có gói, quyền auth hoặc cấu hình test trước khi tiếp tục. **Không giả định mọi response 404 chắc chắn tạo NFC**: cần đối chiếu request thực sự đi tới remote, trạng thái NFC và log.

**Bước 3 — Publish artifact qua phương thức được hỗ trợ.** Dùng `mvn deploy`, `maven-deploy-plugin` hoặc Gradle `maven-publish` với hosted upstream trong môi trường test. Không chép POM/JAR vào thư mục blob store. Ghi commit/version và bản publish thành công.

**Bước 4 — Xác minh upstream đã có dữ liệu.** GET POM/JAR trực tiếp từ upstream bằng account được phép, xác nhận HTTP 200 và checksum nếu cần.

**Bước 5 — Yêu cầu lại qua proxy trong TTL.** Dùng cùng URL và so trạng thái; với NFC enabled và dữ liệu còn trong thời hạn, bạn có thể quan sát lại kết quả không tìm thấy dù upstream hiện đã có artifact. Nếu không tái hiện được, có thể request đầu chưa tạo NFC, cache đã hết hạn/bị invalidate hoặc endpoint được xử lý khác theo format/version. Ghi kết quả thực, không sửa log để khớp kỳ vọng.

**Bước 6 — Thử Invalidate Cache đúng proxy.** Xin phép người quản trị staging, invalidate `maven-upstream-proxy`, rồi gọi lại cùng POM/JAR. Kiểm tra GET qua group với danh tính consumer.

**Bước 7 — So sánh client cache.** Maven `-U` hoặc cache test mới có ảnh hưởng gì so với HTTP GET trực tiếp? Ghi nhận cả request qua proxy và qua group.

**Bước 8 — Thảo luận tối ưu.** Giả sử 100 runner mỗi phút hỏi một version chưa có: TTL 5 phút và 1.440 phút khác nhau thế nào về số lần kiểm tra upstream và thời gian chờ artifact? Không cần bịa số request thực; hãy giải thích rằng request rate, cache key, client concurrency và TTL quyết định lượng traffic.

### 12.3. Bảng kết quả cần nộp

| Thử nghiệm | Expected logic | Kết quả thực |
|---|---|---|
| Upstream trước publish | 404 đúng vì gói chưa có | Ghi HTTP/time |
| Proxy request lần đầu | Có thể trả 404 và ghi NFC | Ghi HTTP/log |
| Upstream sau publish | 200 với đúng POM/JAR | Ghi HTTP/checksum |
| Proxy sau publish, trước TTL | Có thể vẫn 404 do NFC | Ghi HTTP/time |
| Proxy sau invalidate | Có thể đọc được gói nếu không có lỗi khác | Ghi HTTP/time |
| Group sau invalidate | Consumer read được đúng version | Ghi HTTP/time |
| Maven cache test | Resolve được bằng chính endpoint Nexus | Ghi command/output |
| Tác động tới upstream | Request có tăng khi cache bị làm mới không? | Ghi logs/metrics |

**Yêu cầu kết luận:** chỉ ghi “đã tái hiện negative cache” khi có timeline, bằng chứng upstream có gói và việc thay đổi trạng thái theo hết hạn/invalidate phù hợp. Đừng suy ra mọi 404 trong tương lai đều có nguyên nhân này.

## 13. Câu hỏi ôn tập

**Câu 1. Negative cache khác positive cache ở điểm nào?**  
Negative cache lưu *kết quả đã không tìm thấy* thay vì nội dung/metadata thành công. TTL tránh hỏi lại remote trong thời gian quy định.

**Câu 2. NFC nằm ở Nexus group hay proxy?**  
Theo tài liệu Sonatype, NFC thuộc các **proxy repository**; group không có NFC riêng. Invalidate group có thể tác động cache các member.

**Câu 3. TTL mặc định của Not Found Cache là bao nhiêu?**  
Sonatype công bố **1.440 phút / 24 giờ**, nhưng người quản trị phải kiểm tra cấu hình thực tế.

**Câu 4. Vì sao `mvn -U` vẫn có thể thấy 404?**  
`-U` tác động kiểm tra/cập nhật của Maven client, không buộc Nexus proxy bỏ qua NFC còn hạn.

**Câu 5. Có nên disable NFC trên toàn bộ hệ thống không?**  
Không có lý do chung để làm vậy. Việc disable/giảm TTL tăng request đến upstream, chi phí và nguy cơ rate limit; cần đo theo từng proxy và nhu cầu publication.

**Câu 6. Khi upstream 200 nhưng group 404, làm gì?**  
So proxy trực tiếp với group, member, quyền, content selector và metadata; không vội invalidate toàn bộ Nexus.

**Câu 7. Invalidate Cache có xóa artifact đã cache không?**  
Sonatype mô tả nó **không xóa cached binary**. Nó làm expire cache age và purge NFC, khiến request sau có thể kiểm tra lại upstream.

**Câu 8. Một Docker tag vừa đổi digest nhưng trước đó luôn tồn tại thì có chắc là NFC không?**  
Không. Đây chủ yếu là câu chuyện **positive component cache/manifest staleness** và mutable tags.

**Câu 9. Vì sao 404 cũng có thể là tín hiệu bảo mật?**  
Nếu client tự động bỏ Nexus chuyển sang registry public khác khi gặp 404, có thể vượt qua policy và tăng nguy cơ dependency confusion.

**Câu 10. Có thể chữa NFC bằng cách xóa blob trong data directory không?**  
Không. Xóa blob trực tiếp có thể phá nhất quán database↔blob và làm mất các artifact đang sử dụng; dùng UI/REST **Invalidate Cache** theo quyền.

## 14. Checklist vận hành

- [ ] Ghi **repository name, format, type và upstream URL**; phân biệt group/proxy/hosted.
- [ ] Xác nhận đúng GAV/package/tag/digest, repository endpoint và identity của client.
- [ ] Xác minh **upstream có artifact** bằng thao tác đọc được phép, không chỉ dựa vào log publish.
- [ ] Đọc các thông số **Not Found Cache Enabled/TTL**, Maximum metadata age, Maximum component age.
- [ ] Phân biệt 404 thực, NFC còn hiệu lực, metadata lỗi thời và cache ở client.
- [ ] Với group, thử cùng path qua **proxy member trực tiếp** để thu hẹp phạm vi.
- [ ] Không dùng `mvn -U` hoặc `npm cache clean` như biện pháp thay thế cho kiểm tra NFC server.
- [ ] Không xóa/ghi trực tiếp blob store hoặc database nhằm “chữa cache”.
- [ ] Chỉ **Invalidate Cache** đúng proxy khi đã có bằng chứng và quyền/phê duyệt; hiểu tác động nếu chọn group.
- [ ] Sau invalidate, thử lại POM/JAR/npm metadata/Docker manifest bằng client/cache được kiểm soát.
- [ ] Theo dõi outbound request, HTTP 429/5xx, latency và lỗi CI sau thay đổi.
- [ ] Thiết kế **producer publish → verify → consumer resolve**, hạn chế consumer hỏi version trước thời điểm xuất bản.
- [ ] Có owner và ngày rà soát định kỳ TTL theo từng proxy; không giảm TTL toàn bộ do một sự cố đơn lẻ.
- [ ] Lưu biên bản gồm timestamp, endpoint, phiên bản Nexus, tình trạng NFC, HTTP status trước/sau và quyết định thay đổi.

## Tài liệu tham khảo chính thức

1. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): các trường **Not Found Cache Enabled**, **Not Found Cache TTL** (mặc định 1.440 phút) và các nhóm cấu hình repository.
2. [Sonatype Support — How should I configure Proxy Repository Cache setting](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting): phân biệt maximum component age, maximum metadata age, negative cache và tác dụng invalidate.
3. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): **Invalidate Cache** đối với proxy/group, purge NFC, metadata/component cache và tác động đến group members.
4. [Sonatype Support — Repository: Troubleshooting Artifact Download Failures](https://support.sonatype.com/hc/en-us/articles/23865666617747-Repository-Troubleshooting-Artifact-Download-Failures): NFC chỉ ở proxy, các nguyên nhân 404 khác như group membership, quyền và metadata.
5. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hành vi hosted/proxy/group và cache trong repository proxy.
6. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): endpoint `POST /v1/repositories/{repositoryName}/invalidate-cache` trong REST API.
7. [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): cân nhắc cache giữa proxy nodes và hệ thống upstream.
8. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local Maven repository và hành vi phân giải dependency.
9. [npm — Configuring npm](https://docs.npmjs.com/cli/v10/using-npm/config): registry, cache và cấu hình npm client.
10. [Docker — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifest, blob, HTTP response và mã lỗi trong Docker registry protocol.
