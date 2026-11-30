# Đánh giá khả năng phục vụ khi kho nguồn mất kết nối

## 1. Bối cảnh và mục tiêu

Trong hệ thống build/phát hành, **Sonatype Nexus Repository** thường đóng vai trò điểm truy cập chung tới dependency và artifact. Nexus có thể vận hành **hosted repository** để lưu gói nội bộ, **proxy repository** để truy cập và cache nội dung từ kho nguồn (*upstream repository*), hoặc **group repository** để cung cấp một endpoint đọc hợp nhất cho Maven, npm, Docker/OCI và các định dạng được phiên bản đang chạy hỗ trợ.

Proxy giúp giảm tải kho nguồn và hạn chế phụ thuộc vào đường mạng bên ngoài, nhưng **proxy cache không đồng nghĩa với bản sao ngoại tuyến đầy đủ**. Nếu Maven Central, npm registry hoặc một Docker registry upstream mất kết nối, một số request có thể vẫn được Nexus phục vụ; những request khác sẽ thất bại hoặc bị trì hoãn. Kết quả phụ thuộc vào tài nguyên đã cache, metadata, chính sách làm mới, trạng thái kết nối và cách client giải quyết dependency.

Bài học thuộc chương **Proxy và cache** giúp người học:

1. Phân biệt **cache hit**, **cache miss**, **cache còn hạn** và **cache cần làm mới** khi upstream gặp sự cố.
2. Đánh giá khả năng truy cập artifact theo **repository, định dạng gói và điều kiện đã cache thực tế**, không suy đoán chỉ từ việc Nexus còn chạy.
3. Hiểu ảnh hưởng của **Content Maximum Age**, **Metadata Maximum Age** và **negative cache** trong Nexus Repository 3.
4. Thiết kế phép thử có kiểm soát để đo tỷ lệ build thành công khi upstream tạm thời không truy cập được.
5. Xây dựng quy trình giảm thiểu sự cố, bảo vệ toàn vẹn artifact và phục hồi khi upstream hoạt động trở lại.

Ví dụ xuyên suốt giả định Nexus được truy cập tại <code>https://nexus.example.internal</code> với các proxy như <code>maven-central-proxy</code>, <code>npm-proxy</code> và <code>dockerhub-proxy</code>. **Tên repository, địa chỉ và đường dẫn trong bài chỉ là minh họa**; phải thay theo instance, edition và định dạng thực tế.

## 2. Một request qua Nexus proxy được xử lý như thế nào?

Nexus proxy không đơn giản chuyển tiếp mọi request ra Internet. Nó có thể sử dụng nội dung đã lưu trong **blob store** cùng metadata trong database và các thông tin cache liên quan.

~~~mermaid
flowchart TD
    C["Maven / npm / Docker / CI"] --> G["Nexus group hoặc proxy endpoint"]
    G --> P["Nexus proxy: kiểm tra asset và trạng thái cache"]
    P --> H{"Dữ liệu có thể được phục vụ trực tiếp từ cache?"}
    H -- "Có" --> R["Trả nội dung đã lưu"]
    H -- "Không / phải kiểm tra lại" --> U{"Upstream truy cập được?"}
    U -- "Có" --> V["Tải / kiểm tra metadata hoặc nội dung"]
    V --> S["Cập nhật cache nếu cần và trả cho client"]
    U -- "Không" --> F["Lỗi / trì hoãn / xử lý theo cache và chính sách"]
    R --> C
    S --> C
    F --> C
~~~

Sơ đồ thể hiện **quyết định ở mức khái niệm**. Nội bộ Nexus thay đổi theo phiên bản, loại repository và request; không được suy rằng một object đã lưu thì **luôn** được trả thành công khi upstream mất kết nối. Một số request phải xác minh lại metadata hoặc cần tệp chưa có; cache có thể đã hết thời hạn làm mới.

### Các thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Upstream** | Kho nguồn mà proxy kết nối tới | Maven Central, npm registry, Docker registry |
| **Warm cache** | Nội dung đã được tải qua proxy trước sự cố | JAR <code>slf4j-api-2.0.16.jar</code> đã được CI tải |
| **Cold cache** | Nội dung chưa từng được lưu tại proxy | Version mới của một package chưa ai yêu cầu |
| **Cache hit** | Nexus có thể phục vụ request nhờ dữ liệu cache | Yêu cầu lại một binary đã được lưu |
| **Cache miss** | Không có nội dung cần thiết trong cache | Pull image/tag mới chưa được sử dụng |
| **Freshness** | Trạng thái còn hợp lệ theo chính sách kiểm tra lại | Metadata chưa đến kỳ refresh |
| **Stale** | Đã đến kỳ kiểm tra lại theo chính sách | Metadata Maven hoặc npm cần tái xác minh |
| **Negative cache** | Lưu trạng thái không tìm thấy trong một khoảng thời gian | Upstream từng trả 404 cho version không tồn tại |
| **Availability** | Khả năng phục vụ request đúng và kịp thời | 95/100 dependency request từ mạng CI thành công |

Một **cache hit** không thể được suy ra từ HTTP 200 đơn lẻ. Nexus có thể trả 200 sau khi **đã liên hệ upstream**; để biết thực sự được phục vụ ngoại tuyến, cần kiểm thử trong điều kiện upstream không thể kết nối và quan sát log/metrics phù hợp.

## 3. Phân biệt ba tầng cache trong chuỗi build

Khi Maven hoặc npm cài dependency thành công, chưa chắc Nexus có thể phục vụ gói đó khi upstream mất mạng. Client thường có **cache cục bộ riêng**.

~~~text
Developer / CI runner
  ├─ Maven ~/.m2/repository
  ├─ npm local cache
  └─ Docker daemon image/layer store
                 |
                 v
        Nexus group / proxy
          ├─ Cache metadata
          └─ Blob/asset đã lưu
                 |
                 v
        Maven Central / npm / Docker upstream
~~~

Nếu CI runner đã có JAR trong <code>~/.m2</code>, build có thể thành công mà **không gửi request nào tới Nexus**. Nếu Docker daemon đã có image, lệnh chạy container có thể không cần pull. Điều này khác hoàn toàn với việc Nexus proxy có warm cache.

**Khi kiểm thử tính sẵn sàng của Nexus lúc upstream outage**, phải:

1. Kiểm soát hoặc cô lập cache client.
2. Chứng minh request thực sự đi tới **đúng Nexus proxy/group endpoint**.
3. Xác nhận Nexus không truy cập được upstream trong thử nghiệm.
4. Kiểm chứng byte, checksum hoặc digest của nội dung nhận được.

Ngược lại, nếu mục tiêu đánh giá **khả năng pipeline tiếp tục hoàn thành** thì có thể đo thêm lợi ích của cache client, nhưng phải **tách riêng kết luận** về từng tầng.

## 4. Bốn trạng thái quan trọng khi upstream mất kết nối

Giả sử một upstream không thể truy cập trong khoảng thời gian thử nghiệm. Những tình huống khác nhau sẽ có kết quả khác nhau:

| Trạng thái tại Nexus | Tình huống | Khả năng phục vụ |
|---|---|---|
| **Đã cache binary và thông tin cần thiết, cache chưa cần kiểm tra lại** | Client tải một Maven release JAR quen thuộc | Thường có thể phục vụ từ cache nếu Nexus và storage khỏe |
| **Đã cache binary, nhưng metadata hoặc cache cần xác minh lại** | Client resolve dynamic version/snapshot, npm package metadata hoặc Docker tag | **Phụ thuộc phiên bản/chính sách**; có thể trả dữ liệu cũ, thử upstream hoặc lỗi |
| **Chỉ cache một phần** | Có Maven POM nhưng thiếu JAR, hoặc Docker có một số layer nhưng thiếu manifest | Không bảo đảm client hoàn tất thao tác; có thể lỗi |
| **Chưa cache** | Version mới/tarball/image chưa từng tải | Thường không thể phục vụ từ proxy nếu upstream hoàn toàn không sẵn sàng |

Ví dụ Maven:

~~~text
com.example:catalog-api:2.4.0
  POM đã cache: Có
  JAR đã cache: Không
  Maven metadata cần dùng: Tùy cách resolve
  Upstream: Mất kết nối

Kết luận: không thể coi dependency là "đã có cache đủ";
consumer có thể không tải được JAR.
~~~

**Nguyên tắc:** điều cần đánh giá là **tập asset hoàn chỉnh mà workload cần**, không phải chỉ tên component hay một record trong Nexus Search UI.

### Mất kết nối không phải lỗi duy nhất

Cần phân biệt:

- Upstream thật sự down (service không trả lời).
- DNS của Nexus không phân giải được host upstream.
- TLS certificate bị lỗi/CA không tin cậy.
- Firewall/proxy công ty chặn outbound.
- Upstream rate-limit hoặc trả 401/403 do token hết hạn.
- Nexus proxy bị người quản trị tắt **Online**.
- Nexus còn online nhưng blob store hoặc database bị lỗi.

**Tắt Online của repository** là một phép thử khác với **mất kết nối upstream**: khi repository bị tắt, Nexus có thể không phục vụ request ngay cả khi asset đã cache. Để đánh giá tính sẵn sàng offline, cần mô phỏng **upstream không truy cập được trong khi Nexus, proxy repository và storage vẫn hoạt động**.

## 5. Ba thiết lập cache cần kiểm tra trên Nexus

Trong giao diện quản trị Nexus Repository 3, khi chỉnh một proxy repository có thể gặp các trường như **Maximum component age**, **Maximum metadata age**, cùng phần **Negative cache / Not found cache**. Tên menu và cách biểu diễn có thể thay đổi tùy version và format; xem tài liệu ứng với instance đang dùng.

### 5.1 Content/Component Maximum Age

Đây là khoảng thời gian trước khi Nexus cần **xem xét làm mới/kiểm tra lại nội dung đã cache** theo cơ chế của format. Nó không phải thời gian tự động xóa object khỏi blob store.

Ví dụ: tổ chức để component age cao hơn đối với Maven release bất biến nhằm giảm lượt kiểm tra upstream; nhưng đối với registry có nội dung/tag thay đổi, việc tăng quá cao có thể làm client thấy dữ liệu cũ.

**Không kết luận rằng tăng thời hạn cache luôn tăng availability.** Nếu một request yêu cầu metadata mới hoặc gói chưa có, một cache age dài không tự tạo ra artifact đó. Giá trị <code>0</code>, <code>-1</code> và hành vi mặc định có thể mang ngữ nghĩa đặc biệt theo version; không tự dùng chúng làm “chế độ offline vĩnh viễn” nếu chưa tra tài liệu chính thức.

### 5.2 Metadata Maximum Age

Metadata mô tả phiên bản, dependency hoặc tag đang được công bố. Một số ví dụ:

- <code>maven-metadata.xml</code> của Maven snapshot/version list.
- Metadata của package npm (thường gọi là packument) gồm versions, dist-tags và URL tarball.
- Manifest/tag hoặc thông tin liên quan ở Docker/OCI registry.

Metadata age tác động đến **độ mới** và khả năng nhận biết version vừa được upstream xuất bản. Khi upstream down, metadata đã cache có thể giúp một số request tiếp tục hoạt động, nhưng **nội dung cần tải chưa có vẫn là cache miss**. Với Maven snapshot hoặc npm dist-tag, stale metadata có thể chỉ về phiên bản **không còn là mới nhất**; phải ghi rõ rủi ro này.

### 5.3 Negative Cache

Negative cache giúp Nexus tránh gửi liên tục lên upstream những request đã được xác nhận **không tồn tại**, thường liên quan HTTP 404, trong thời gian TTL được cấu hình.

Ví dụ:

~~~text
09:00  CI yêu cầu foo:9.9.9 -> upstream trả 404
09:01  CI yêu cầu lại -> Nexus có thể dùng negative cache
09:05  Foo 9.9.9 được upstream công bố
09:06  Client vẫn có thể gặp "không thấy" nếu TTL chưa hết
~~~

Các mốc thời gian trên chỉ minh họa. **Negative cache không phải cache artifact thành công.** Nó không giúp phục vụ một version chưa từng tải khi upstream mất kết nối. Khi điều tra “version vừa publish nhưng Nexus vẫn báo 404”, phải xét TTL và quy trình **invalidate cache** được hỗ trợ, không xóa trực tiếp metadata/blob.

| Thiết lập | Vấn đề chính giải quyết | Rủi ro nếu chỉnh thiếu kiểm soát |
|---|---|---|
| Component age | Giảm tần suất phải kiểm tra/tải lại nội dung | Quá cao: nội dung cũ nếu upstream cho phép thay đổi |
| Metadata age | Cân bằng độ mới và khả năng dùng metadata cache | Quá cao: version list/dist-tag/snapshot stale |
| Negative cache TTL | Giảm request lặp lại cho tài nguyên không tồn tại | Giữ kết quả not-found cũ sau khi version mới xuất hiện |

Các tham số cache liên quan **freshness**, không thay thế kiểm tra **checksum, chữ ký, nguồn gốc và tính bất biến** của artifact.

## 6. Proxy trạng thái remote, retry và HTTP error

Nexus Repository có cơ chế quản lý tình trạng kết nối tới remote; trong nhiều phiên bản, một proxy có thể bị **auto-blocked** khi các yêu cầu ra upstream liên tiếp không thành công và sau đó được thử phục hồi theo chính sách. Trạng thái/biểu tượng UI có thể khác phiên bản và cơ chế loại repository.

Không nên nhầm:

| Trạng thái | Ý nghĩa vận hành | Có bảo đảm cached artifact đọc được? |
|---|---|---|
| **Proxy online, upstream bình thường** | Nexus có thể dùng cache hoặc kiểm tra upstream | Không bảo đảm nếu asset/metadata/permissions có vấn đề |
| **Proxy online, upstream unreachable** | Nexus vẫn nhận request; remote không trả lời | **Tùy asset và trạng thái cache**, không bảo đảm mọi request |
| **Remote auto-blocked** | Nexus hạn chế các thử kết nối ra remote theo cơ chế bảo vệ | Hành vi cached response cần kiểm chứng thực tế |
| **Repository bị đặt Offline/Online tắt** | Chính repository Nexus không sẵn sàng phục vụ thông thường | Không coi đây là cách mô phỏng upstream outage |
| **Blob store/database lỗi** | Hệ thống Nexus không đọc được dữ liệu đã lưu | Warm cache cũng có thể không phục vụ được |

HTTP status trên đường client → Nexus là tín hiệu khoanh vùng, **không đủ để khẳng định nguyên nhân**:

| Kết quả client | Khả năng ban đầu cần xét |
|---|---|
| 200/206 | Nội dung được phục vụ; cần chứng minh là đúng byte và có/không liên hệ upstream |
| 401/403 | Quyền client tại Nexus hoặc xác thực upstream/proxy; xem log và realm |
| 404 | Asset không tồn tại, negative cache, sai URL/group, hoặc policy khác |
| 429 | Rate limit tại upstream/gateway; xem header và bối cảnh |
| 500/502/503/504 | Nexus, gateway, remote, timeout hoặc backend; cần đối chiếu log |
| Timeout | Kết nối client–Nexus, Nexus–upstream hoặc backend lưu trữ có thể bị chậm |

Nếu upstream trả lỗi nhưng Nexus có cached object, tùy request/format/cache policy mà Nexus có thể hoặc không phục vụ object đó. **Không suy đoán tính sẵn sàng từ tài liệu cấu hình mà không kiểm thử thực tế.**

## 7. Cách đánh giá theo từng định dạng artifact

### 7.1 Maven release: thử cả POM, JAR và dependency bắc cầu

Maven release với version cố định thường là trường hợp thuận lợi để dùng cache; nhưng một build có thể yêu cầu nhiều POM/JAR/plugin chưa được tải trước đây.

~~~text
com.example:catalog-client:1.3.0
  ├─ catalog-client-1.3.0.pom
  └─ catalog-client-1.3.0.jar

Dependency bắc cầu:
  ├─ org.slf4j:slf4j-api:2.x (POM + JAR)
  └─ org.example:another-lib:1.x (POM + JAR)

Build plugin:
  └─ maven-compiler-plugin và dependency của plugin
~~~

Mỗi mắt xích có thể là **cache hit riêng biệt hoặc cache miss**. Nếu chỉ warm một JAR mà quên plugin/parent POM/transitive dependency, build trên runner sạch vẫn có thể thất bại trong lúc upstream outage.

**Kiểm thử đúng:** dùng Maven local repository riêng, chỉ định đúng Nexus endpoint, chạy build/resolve ở môi trường cô lập. Ghi dependency tree và plugin resolution. Phân biệt plugin repository với dependency repository khi kiểm tra mirror/settings.

### 7.2 Maven snapshot và version động

Maven snapshot có metadata và unique timestamp/build number; version động hoặc version range cần metadata để quyết định bản được chọn. Khi upstream mất kết nối:

- Nếu client đã biết **exact timestamped asset** và Nexus có đủ POM/JAR tương ứng, một số truy cập có thể tiếp tục.
- Nếu client phải lấy metadata mới để biết snapshot hiện tại, đường refresh có thể gặp lỗi hoặc trả dữ liệu cũ tùy chính sách.
- Nếu upstream vừa có snapshot mới nhưng chưa qua Nexus, proxy **không thể tự tạo** bản mới đó.

Vì tính không bất biến, **không coi snapshot là nền tảng bảo đảm offline build**. Với phát hành cần tái hiện, nên dùng release đã phê duyệt và lưu checksum/tọa độ chính xác; snapshot chỉ phù hợp một số môi trường phát triển/QA có chính sách riêng.

### 7.3 npm: metadata package, dist-tags và tarball

Một <code>npm install</code> không chỉ tải tarball. npm cần metadata package để phân giải phiên bản theo semver, dist-tag và dependency graph.

Ví dụ package <code>left-pad</code> đã có tarball cho version cố định nhưng metadata cache đã cũ; một client hỏi <code>latest</code> có thể yêu cầu metadata refresh. Nếu upstream mất kết nối, yêu cầu có thể không lấy được phiên bản mới hoặc gặp lỗi tùy cấu hình.

Đánh giá từng phần:

1. Metadata package (packument) có trong Nexus và dùng được không?
2. Tarball của **exact version** có trong blob store không?
3. Transitive dependencies và optional dependencies có đủ không?
4. <code>package-lock.json</code>/<code>npm-shrinkwrap.json</code> có khóa version và integrity không?
5. Registry URL của npm client có đang trỏ vào Nexus thay vì registry công khai trực tiếp không?

Một lockfile tốt giảm dao động phiên bản và tăng khả năng tái hiện, nhưng **không tải sẵn tất cả tarball**. Cần warm cache cho toàn bộ dependency graph đã khóa và xác minh bằng runner sạch.

### 7.4 Docker/OCI: manifest, config và layer blobs

Một Docker image có thể gồm manifest hoặc OCI index, config blob và nhiều layer. Cache có thể chỉ chứa một số layer, trong khi manifest hoặc digest mới chưa được lấy từ upstream.

~~~text
myapp:2.4.0
  manifest/index digest  (bắt buộc để phân giải image)
  ├─ config blob digest
  ├─ layer digest A
  └─ layer digest B
~~~

Đánh giá cần phân biệt:

- **Tag:** tên như <code>2.4.0</code> hoặc <code>latest</code>, có thể được tái gán nếu registry cho phép.
- **Manifest/index digest:** định danh nội dung; multi-platform index khác manifest của từng platform.
- **Blob/layer digest:** từng thành phần image, không thay thế manifest/index.

Một <code>docker pull</code> thành công trên máy đã có image/layer không chứng minh Nexus proxy đã warm đủ. Hãy thử pull qua **Docker proxy connector** của Nexus từ Docker client sạch hoặc môi trường thử nghiệm với image store tách biệt. Khi muốn tái hiện chính xác, ghim digest và kiểm tra platform tương ứng.

**Docker Registry API** có bước HTTP 401 challenge/Bearer token ngay cả khi workflow pull hợp lệ; đừng dùng riêng kết quả <code>curl -I /v2/</code> để kết luận cached image có thể hay không thể pull.

## 8. Group repository có thể che giấu vấn đề upstream

Nhiều tổ chức cấu hình Maven client chỉ đọc từ <code>maven-public</code>, là group gồm các hosted nội bộ và proxy Maven Central. Khi upstream Maven Central mất mạng, một build vẫn có thể thành công vì:

- Artifact nội bộ đến từ **hosted**, không phụ thuộc upstream.
- Dependency công khai đã có sẵn trong **proxy cache**.
- Maven local cache đã có nội dung và không gửi request đến Nexus.

Do đó cần ghi rõ thành viên group và thứ tự/phạm vi cấu hình. Hai package cùng tọa độ ở nhiều member có thể khiến kết quả khó hiểu; tránh kiểm tra group rồi kết luận một **proxy cụ thể** đã hoạt động ngoại tuyến.

~~~mermaid
flowchart LR
    C["Maven CI client"] --> G["maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> P["maven-central-proxy (proxy)"]
    P --> U["Maven Central (upstream DOWN)"]
    H --> R["Artifact nội bộ còn phục vụ"]
    P --> S["Cache warm: tùy freshness và asset"]
    P --> F["Cache miss: không tải được upstream"]
~~~

**Bài kiểm thử nên gồm hai lớp:** kiểm tra **proxy trực tiếp** để biết năng lực cache, rồi kiểm tra **group endpoint** để biết trải nghiệm thực của client. Hai kết quả bổ trợ nhau, không thay thế nhau.

## 9. Chuẩn bị thí nghiệm outage an toàn

Không cắt Internet của Nexus production hoặc thay DNS toàn hệ thống chỉ để thử cache. Thực hiện trong **lab/staging** với Nexus proxy riêng và upstream test hoặc một cơ chế chặn kết nối **chỉ áp dụng cho đường Nexus → upstream** đã được phê duyệt.

### Những thông tin cần chốt

| Hạng mục | Câu hỏi |
|---|---|
| **Phiên bản Nexus** | Đang dùng release/edition nào? Cấu hình cache và proxy status ở đâu? |
| **Endpoint** | Proxy, hosted và group nào sẽ kiểm tra? URL HTTP(S) thật là gì? |
| **Upstream** | Host/port nào; có xác thực, giới hạn rate hay proxy mạng công ty không? |
| **Storage** | Data directory, database, blob store có khỏe và đủ dung lượng không? |
| **Credentials** | Client đọc Nexus với user nào; account có quyền read đúng repository không? |
| **Cache configuration** | Component age, metadata age, negative cache TTL và giá trị hiện tại? |
| **Workload** | Tập artifact từ lockfile, Maven dependency tree hoặc danh sách image digest? |
| **Thử nghiệm** | Mức downtime, cách rollback chặn upstream, quyền tác động và giám sát? |

Chọn ít nhất hai artifact test:

- **Asset A — đã cache:** một release immutable với exact version/path và SHA-256 đã xác nhận bằng cách tải qua Nexus trước khi mất kết nối.
- **Asset B — chưa cache:** một version/path khác nhưng tồn tại ở upstream, **chưa từng được proxy này tải**, được ghi rõ để thử cache miss.

Lý tưởng cần có thêm:

- **Asset C — metadata cần làm mới:** snapshot/version list hoặc npm package metadata đã đến kỳ refresh.
- **Asset D — negative cached:** path ban đầu không tồn tại, sau đó tạo ở test upstream để khảo sát tác động TTL.

Không sử dụng package private hay production credential làm dữ liệu demo nếu không cần thiết.

## 10. Bước 1: xác lập baseline trước khi cô lập upstream

### Đảm bảo Nexus thật sự đang dùng upstream test

Trong UI quản trị Nexus Repository, xác nhận proxy repo **Online**, Remote storage URL đúng, storage health tốt và không có thông báo lỗi. Sau đó ghi thông số cache, thời gian thử và đường client.

Với Maven proxy thử nghiệm, chọn đường asset release cố định đã biết:

~~~bash
# Các URL chỉ là ví dụ; thay bằng asset đã có ở test upstream.
PROXY_BASE="https://nexus.example.internal/repository/maven-central-proxy"
WARM_PATH="org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar"
WARM_URL="$PROXY_BASE/$WARM_PATH"

mkdir -p ./proxy-outage-test

curl --fail --show-error --silent \
  --output ./proxy-outage-test/warm-before.jar \
  "$WARM_URL"

sha256sum ./proxy-outage-test/warm-before.jar
~~~

Trước khi chạy, xác nhận version minh họa thực sự tồn tại tại upstream được chọn. Nếu repository private, bổ sung credential qua cơ chế an toàn được tổ chức cho phép; không thêm password vào URL hoặc log. Xác minh response là JAR đúng định dạng và byte, không phải trang HTML đăng nhập.

**Cần chứng minh Nexus đã cache artifact:** kiểm tra log request, thông tin asset/component trên proxy hoặc metrics phù hợp. HTTP 200 qua proxy cho thấy tải thành công, nhưng nếu đây là lần đầu, Nexus có thể vừa lấy từ upstream.

### Lưu bằng chứng baseline

~~~yaml
test_run:
  nexus_version: "CAN_XAC_MINH"
  repository: "maven-central-proxy"
  warm_asset: "org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar"
  warm_sha256: "SHA256_LAY_TU_LENH_THUC_TE"
  upstream_reachable_before: true
  cold_asset: "VERSION_KHAC_DA_XAC_NHAN_CHUA_CACHE"
  component_age_minutes: "GIA_TRI_THUC_TE"
  metadata_age_minutes: "GIA_TRI_THUC_TE"
  negative_cache_ttl_minutes: "GIA_TRI_THUC_TE"
  test_environment: "STAGING"
~~~

Đây là **mẫu ghi kết quả**, không phải file cấu hình Nexus. Không tự suy luận TTL hoặc checksum từ tên artifact. Nếu Nexus dùng group, ghi cả group member và thực tế request có đi qua proxy nào.

## 11. Bước 2: cô lập upstream nhưng giữ Nexus hoạt động

Người vận hành thực hiện một trong các phương án trong **lab**:

1. Dùng upstream giả/test server do nhóm sở hữu, tạm dừng server đó.
2. Dùng firewall/network policy **chỉ chặn egress** từ Nexus test tới đúng hostname/port upstream.
3. Dùng proxy/gateway test trả lỗi/timeout ở đường upstream; không thay đổi tuyến client → Nexus.

Trước và sau thao tác phải đảm bảo:

- Nexus UI/API và repository endpoint còn truy cập được từ client.
- DB và blob store của Nexus vẫn khỏe.
- Host upstream không thể truy cập **từ môi trường chạy Nexus**, không chỉ từ laptop người kiểm thử.
- Cache client đã được kiểm soát hoặc dùng công cụ HTTP trực tiếp thay vì dựa vào cache Maven/npm/Docker.
- Có cách **khôi phục kết nối upstream ngay** khi kết thúc thí nghiệm.

Không dùng việc **chuyển repository sang Offline** làm thay thế cho mô phỏng remote outage. Điều đó thay đổi tính khả dụng của chính Nexus repository, khiến kết quả không phản ánh warm-cache behavior khi mạng tới upstream mất.

## 12. Bước 3: so sánh warm cache và cold cache

### Thử lại asset đã warm

~~~bash
curl --show-error --silent \
  --output ./proxy-outage-test/warm-during.jar \
  --write-out 'HTTP %{http_code}\n' \
  "$WARM_URL"

sha256sum ./proxy-outage-test/warm-during.jar
~~~

Chỉ đánh dấu **PASS** khi HTTP status thể hiện trả đúng asset, file tải được và SHA-256 **khớp baseline**. Nếu trả 401/403/5xx hoặc body HTML, không coi file đó là JAR hợp lệ dù lệnh <code>sha256sum</code> vẫn tính ra một hash.

Trong Bash, có thể so byte của hai file sau khi xác nhận HTTP success:

~~~bash
cmp -s \
  ./proxy-outage-test/warm-before.jar \
  ./proxy-outage-test/warm-during.jar
~~~

Exit code 0 nghĩa là hai file giống byte. Nếu fail, kiểm tra endpoint, cache freshness, reverse proxy/CDN, nội dung upstream đã đổi hay chưa và các lớp cache khác.

### Thử asset chưa cache

Với một URL **cold asset** được chuẩn bị độc lập trước outage:

~~~bash
COLD_URL="https://nexus.example.internal/repository/maven-central-proxy/REPLACE_WITH_COLD_ASSET_PATH"

curl --show-error --silent \
  --output ./proxy-outage-test/cold-response.bin \
  --write-out 'HTTP %{http_code}\n' \
  "$COLD_URL"
~~~

Kết quả thường sẽ không có artifact đầy đủ do Nexus không tải được từ upstream. Tuy nhiên, cần xem body/status và log để phân biệt **not found, upstream unreachable, timeout, auth failure** và cache negative. Không được coi HTTP 404 là bằng chứng rằng upstream thật sự không có artifact, khi upstream đang bị cô lập.

### Đo khi cache đã đến hạn refresh

Một phép thử khác là điều chỉnh tuổi cache **ở môi trường test** hoặc chờ quá thời điểm cần refresh theo cấu hình; sau đó yêu cầu lại asset/metadata khi upstream vẫn down. Ghi kết quả thực tế, vì hành vi có thể khác theo loại nội dung, version Nexus và kiểm soát TTL.

**Không thay đổi TTL trên production để thử nghiệm mà không có phê duyệt**, đặc biệt với snapshot, npm dist-tag và tag Docker có thể đổi theo thời gian.

## 13. Bước 4: kiểm thử Maven build trên runner sạch

Sau phép thử asset đơn, cần kiểm tra một build dùng nhiều dependency/plugin. Ví dụ chỉ định Maven local repo riêng để tránh cache workstation:

~~~bash
# Giả định settings-nexus.xml chỉ mirror/resolve qua Nexus được kiểm thử.
mvn -B -ntp -s settings-nexus.xml \
  -Dmaven.repo.local=./proxy-outage-test/m2-clean \
  dependency:go-offline
~~~

Lệnh trên có thể tải nhiều plugin và dependency theo khai báo dự án. **<code>dependency:go-offline</code> không bảo đảm mọi plugin động, classifier hoặc bước build tùy biến đều được giải quyết trước**. Do vậy, tiếp tục chạy build/verify thực tế:

~~~bash
mvn -B -ntp -s settings-nexus.xml \
  -Dmaven.repo.local=./proxy-outage-test/m2-clean \
  verify
~~~

**Giải thích quan trọng:** <code>mvn -o</code> là chế độ offline của chính **Maven client**, thường yêu cầu file đã có ở local Maven repository; nó **không** phải phép thử khả năng phục vụ của Nexus proxy khi upstream down. Để đo Nexus cache, client vẫn cần được phép gửi request đến Nexus và local repo phải được cô lập.

Nếu build thất bại, ghi package/plugin đầu tiên không resolve, chính xác URL/client response, proxy status và cache condition; phân biệt file chưa cache với metadata cần refresh.

## 14. Bước 5: đo npm và Docker theo workload thật

### npm với lockfile và cache riêng

Trên môi trường thử nghiệm có <code>package-lock.json</code> đáng tin cậy, cấu hình registry URL về **Nexus npm proxy/group** rồi dùng cache riêng:

~~~bash
npm ci \
  --registry="https://nexus.example.internal/repository/npm-proxy/" \
  --cache="./proxy-outage-test/npm-clean-cache" \
  --prefer-online
~~~

Lưu ý: npm configuration có thể chứa scope registry riêng trong <code>.npmrc</code>; xác minh mọi dependency thực sự dùng endpoint Nexus. Tùy npm version, <code>--prefer-online</code> thay đổi hành vi kiểm tra cache; mục tiêu ở đây là buộc client liên hệ registry khi cần thay vì tin vào cache cũ. **Không chạy <code>npm cache clean --force</code> trên workstation dùng chung** chỉ để phục vụ bài thử.

Đo số package được cài thành công, package nào thiếu tarball, lỗi metadata và thời gian xử lý.

### Docker với môi trường image cache tách biệt

Với Docker proxy connector/hostname đã cấu hình, một ví dụ:

~~~bash
docker pull "docker-proxy.example.internal/library/alpine:3.20"
~~~

Tên image, hostname, tag chỉ minh họa. Để phép thử có giá trị, cần image store mới hoặc isolated daemon/runner, và đảm bảo **tag/manifest + mọi layer cần thiết** đã được yêu cầu qua Nexus ở baseline. Nếu Docker daemon đã có image local, kết quả success không nói gì về Nexus.

Khi làm việc với đa kiến trúc, chỉ rõ platform đang pull, ví dụ amd64/arm64; cùng tag có thể tham chiếu **manifest list/index** và nhiều platform manifest riêng. Một warm cache cho amd64 **không chứng minh** đủ các layer cho arm64.

Nếu registry yêu cầu Bearer token, kiểm tra realm và flow xác thực theo cấu hình Nexus; phản hồi HTTP 401 challenge ở request đầu không nhất thiết là lỗi.

## 15. Ma trận kiểm thử và tiêu chí đánh giá

Một bài test cần kết luận theo **loại request**, không chỉ “Nexus sống/chết”:

| Test case | Điều kiện chuẩn bị | Tiêu chí PASS |
|---|---|---|
| Warm Maven release JAR | Byte và SHA-256 đã ghi trước outage | Lấy lại được đúng JAR, hash khớp |
| Warm Maven POM | POM đã cache | Download POM hợp lệ, đúng tọa độ/dependency |
| Cold Maven artifact | Chưa có trong proxy cache, có ở upstream test | Ghi đúng failure hoặc kết quả thực tế, không kết luận nhầm là cache hit |
| Maven build mới trên runner sạch | Tất cả dependency/plugin phải đi qua Nexus | Build/verify thành công khi upstream bị cô lập, nếu các asset thật sự đủ |
| Maven snapshot metadata cũ | Có snapshot cache, upstream không truy cập | Ghi nhận metadata/asset thực được phục vụ; không tuyên bố fresh nếu chưa xác minh |
| npm package với lockfile | Package + transitive tarball được warm | <code>npm ci</code> thành công, integrity hợp lệ |
| Docker exact manifest digest | Manifest, config, layers đã warm | Pull thành công từ client sạch, digest đúng |
| Docker tag mới chưa cache | Upstream có tag nhưng proxy chưa từng pull | Ghi failure dự kiến và phân loại nguyên nhân |
| Negative cache | Một path test từng trả 404 | Phân biệt 404 cũ do TTL và kết quả sau invalidate/expiry |
| Phục hồi upstream | Gỡ block egress/test upstream trở lại | Artifact cold tải thành công, proxy status hồi phục |

### Chỉ số đo gợi ý

**Tỷ lệ phục vụ yêu cầu trong outage**:

~~~text
Availability (%) =
  100 × (số request test thành công và đúng nội dung)
        / (tổng số request test hợp lệ)
~~~

**Tỷ lệ hoàn thành build trong outage**:

~~~text
Offline-upstream build success (%) =
  100 × (số CI build hoàn tất khi upstream bị cô lập)
        / (tổng số CI build chạy trong thử nghiệm)
~~~

Đây là **chỉ số thực nghiệm**, không phải SLA tự động của Nexus. Phải mô tả mẫu workload, thời gian, version Nexus, điều kiện TTL, tỷ lệ cache warm, endpoint, trạng thái client cache và topology. Một tỷ lệ cao với 10 request được lựa chọn sẵn **không** chứng minh mọi build trong tổ chức đều sống sót khi upstream mất kết nối.

Nên theo dõi thêm:

- P50/P95/P99 latency của download, kể cả timeout.
- HTTP status theo repo/format/path và số lần thử remote.
- Cache hit/miss từ log/metrics nếu deployment có cung cấp.
- Số asset cần có nhưng chưa cache (*coverage gap*).
- Kích thước blob store và số lượng download dẫn đến cache tăng.
- Thời điểm nhận biết outage, thời gian auto-blocked và thời gian phục hồi sau khi upstream trở lại.

## 16. Những cách tăng khả năng phục vụ khi upstream mất kết nối

### 16.1 Pin phiên bản, dùng lockfile và artifact bất biến

Một CI build sử dụng version cố định, dependency lock và checksum sẽ dễ **warm toàn bộ dependency graph** hơn so với dùng version range, <code>latest</code>, <code>SNAPSHOT</code> hoặc image tag có thể bị thay đổi. Điều này cũng giúp kiểm soát rủi ro supply-chain.

**Không biến proxy cache thành nguồn tin cậy duy nhất về bản release.** Nếu artifact quan trọng cần lưu dài hạn hoặc có chính sách bất biến, cân nhắc copy/promote bản đã được phép vào **hosted nội bộ**, với quy trình kiểm tra nguồn, license và checksum. Hosted phục vụ dữ liệu mà tổ chức quản lý và không cần đi upstream cho đúng asset đó.

### 16.2 Warm cache có chủ đích

Khi sắp có release lớn, chạy job trên môi trường có upstream hoạt động để:

1. Resolve dependency Maven/Gradle từ Nexus bằng local cache sạch.
2. Cài <code>npm ci</code> với lockfile từ registry Nexus.
3. Pull chính xác Docker manifest/index và platform layer cần thiết.
4. Ghi danh sách asset/digest thực đã được tải và kiểm tra.
5. Diễn tập lại khi test upstream bị cô lập để xác nhận **không còn cache miss**.

**Prewarm không phải đồng bộ toàn kho upstream.** Những version mới phát sinh sau prewarm hoặc optional dependency chưa gặp sẽ vẫn không có.

### 16.3 Thiết kế thời hạn cache hợp lý

Đánh đổi thường gặp:

| Ưu tiên | Điều chỉnh cân nhắc | Cái giá phải trả |
|---|---|---|
| Độ mới của snapshot/tag | Làm mới metadata thường xuyên | Phụ thuộc upstream hơn khi refresh |
| Khả năng đọc release bất biến | Cho phép cache nội dung đủ lâu theo policy | Cần xác nhận checksum và khả năng bất biến |
| Giảm request not-found | Bật negative cache với TTL phù hợp | Version vừa xuất hiện có thể bị 404 tạm |
| Giảm thời gian fail khi remote lỗi | Timeout hợp lý, giám sát và auto-blocking | Timeout quá ngắn có thể tạo lỗi giả khi upstream chậm |

Không có một TTL tối ưu cho mọi Maven/npm/Docker repository. Áp dụng theo loại nội dung và tỷ lệ update; thử nghiệm với version Nexus thực tế và theo dõi kết quả.

### 16.4 Xác định mức độ sẵn sàng theo nhu cầu kinh doanh

Phân loại workload:

- **Mức cần thiết để triển khai rollback:** phải bảo đảm artifact release có thể lấy từ hosted hoặc cache được xác minh, có backup và khả năng phục hồi.
- **Mức phục vụ build định kỳ:** có thể chấp nhận trì hoãn một số dependency mới khi upstream outage.
- **Mức thử nghiệm snapshot/nightly:** chấp nhận rủi ro freshness cao hơn, dùng thông báo rõ ràng khi tạm ngừng.

Nexus proxy chỉ là một phần của chiến lược; vẫn phải thiết kế storage, database, backup/restore, quyền read, TLS, rate limit và CI runner availability.

## 17. Runbook khi upstream thật sự mất kết nối

### Phát hiện

Những tín hiệu thường gặp:

- Nhiều CI job đồng loạt báo lỗi resolve dependency hoặc pull image.
- Nexus proxy ghi lỗi remote connection, timeout hoặc auto-blocked.
- Request artifact **đã từng tải** vẫn hoạt động trong khi version mới thất bại.
- Maven Central/npm/Docker upstream có sự cố hoặc kết nối egress bị gián đoạn.

**Đầu tiên xác minh Nexus thực sự khỏe:** UI/API, database, blob store, network ingress và account access. Đừng đổ lỗi upstream khi chính Nexus không đọc được cache.

### Phân loại tác động

1. Ghi proxy repository, URL upstream và khoảng thời gian lỗi.
2. Phân loại request theo **hosted vs proxy vs group** và định dạng Maven/npm/Docker.
3. Tách lỗi **cache miss** khỏi lỗi **refresh metadata**, quyền 401/403, negative cache 404 và lỗi storage.
4. Xác định pipeline nào có thể dùng artifact được pin/version cố định; pipeline nào cần dependency mới.
5. Đánh giá khả năng dùng **hosted nội bộ** cho artifact đã được phê duyệt, tránh chuyển URL sang nguồn không kiểm soát.

### Ổn định dịch vụ

- Tránh lặp vô hạn request từ hàng nghìn CI job khiến Nexus và upstream tăng tải.
- Có thể tạm dừng job cần dependency **chưa cache** hoặc thay đổi lịch release; không tự chỉnh TTL toàn bộ repository trong lúc khẩn cấp.
- Giữ endpoint Nexus ổn định cho các client đang dùng; không đổi group member/order hoặc mở anonymous access chỉ để “cho build chạy”.
- Không vô hiệu xác minh TLS, tải artifact từ mirror không tin cậy hoặc bỏ qua checksum.
- Phối hợp với network/DBA để xác định DNS, CA, firewall, proxy outbound, quota và thời gian timeout.

### Phục hồi và xác minh

1. Khôi phục kết nối Nexus → upstream theo quy trình thay đổi.
2. Xác nhận proxy trở về trạng thái remote hoạt động, không còn lỗi auth/TLS.
3. Đọc lại một **warm asset** và tải một **cold asset** vốn thất bại trong outage.
4. Kiểm tra snapshot/npm metadata mới nếu workload cần; khi áp dụng invalidate cache, chỉ dùng thao tác quản trị được Nexus hỗ trợ.
5. Chạy lại Maven verify, npm ci và Docker pull ở runner sạch cho đúng nhóm dependency.
6. Kiểm tra checksum/digest và log, xác nhận không có artifact sai do thay đổi cache/group.
7. Ghi timeline, tác động, cache coverage, nguyên nhân và hành động phòng ngừa.

**Tránh “xóa toàn bộ proxy cache rồi tải lại” như cách chữa lỗi đầu tiên.** Nếu upstream chưa ổn định, hành động đó làm mất chính khả năng phục vụ nội dung đã warm. Xóa blob store trực tiếp còn có thể phá tính nhất quán metadata và gây mất dữ liệu.

## 18. Các lỗi phổ biến và cách suy luận

| Triệu chứng | Có thể do | Cách xác minh |
|---|---|---|
| Một số JAR tải được, một số trả 502/504 | Warm cache so với miss/refresh upstream | Test exact JAR/POM, log remote request, kiểm tra TTL |
| CI Maven thành công trên laptop nhưng fail runner sạch | Laptop có local Maven cache | Dùng <code>-Dmaven.repo.local</code> riêng, kiểm tra request tới Nexus |
| Maven POM đọc được nhưng JAR không | POM có cache, JAR chưa cache hoặc blob lỗi | Test từng asset và storage/log |
| Snapshot không cập nhật sau upstream hồi phục | Metadata TTL, negative cache hoặc cache Maven client | Đối chiếu metadata Nexus/upstream, client update policy |
| npm trả bản cũ dù package mới đã publish | Packument/dist-tag stale, TTL hoặc client cache | Xem <code>npm view</code>, lockfile, registry URL |
| Docker pull thất bại dù máy khác chạy được | Máy khác đã có layer/image local; proxy thiếu manifest/layer | Thử daemon sạch, ghi tag/digest/platform |
| Proxy trả 404 dù upstream vừa có package | Negative cache còn hiệu lực, URL sai hoặc upstream không chứa package | Kiểm tra TTL, invalidate theo UI/tài liệu và thử lại |
| Nexus báo auto-blocked | Remote/TLS/DNS/rate limit/network lỗi | Kiểm tra proxy status và log, sửa nguyên nhân kết nối |
| Toàn bộ asset đã cache vẫn không đọc được | Repository bị Offline, quyền, DB/blob store hoặc ingress lỗi | Kiểm tra Online, RBAC, backend storage và HTTP status |
| Cache tăng nhanh và disk đầy | Prewarm quá nhiều version/layer hoặc lưu giữ không kiểm soát | Đo blob store, cleanup policy, compact được hỗ trợ |

**Phân tích theo asset + trạng thái cache + nguồn request** luôn hữu ích hơn việc chỉ hỏi “Nexus có đang bật cache không?”.

## 19. Tình huống thực hành tổng hợp: Maven và Docker khi upstream down

**Bối cảnh:** một đội sử dụng Nexus cho CI Java và deploy container. Nexus có:

~~~text
maven-central-proxy  -> Maven Central
maven-releases       -> hosted nội bộ
maven-public         -> group(maven-releases, maven-central-proxy)
dockerhub-proxy      -> Docker Hub
~~~

Trong tuần trước, các runner đã tải <code>slf4j-api</code>, một số Maven plugin và base image <code>alpine</code>. Hôm nay kết nối từ Nexus tới Maven Central và Docker Hub bị mất.

**Yêu cầu:**

1. Chứng minh Nexus vẫn trả artifact hosted nội bộ.
2. Kiểm tra một release JAR đã warm qua proxy; lưu SHA-256 trước và trong outage.
3. Kiểm tra một plugin/dependency **chưa warm** bằng runner Maven local repository sạch.
4. Kiểm tra một Docker image đã warm đủ manifest/layer và một image/tag mới chưa warm bằng daemon thử nghiệm.
5. Ghi số lượng thành công, HTTP status, latency, cache state và nguyên nhân.
6. Đánh giá nên ưu tiên prewarm, pin digest, hosted nội bộ hay thay đổi chính sách TTL.
7. Sau khi upstream trở lại, xác minh cold package pull thành công và không có sai lệch checksum.

**Tiêu chí hoàn thành:**

- Có phân biệt **Nexus khỏe** và **upstream không khỏe**.
- Có bằng chứng chính xác asset nào được Nexus phục vụ từ cache.
- Có ghi rõ **một asset thành công không đại diện cho toàn bộ build**.
- Các cache miss hoặc stale metadata được giải thích theo trạng thái thực, không tùy tiện chấp nhận 404 như “không tồn tại ở upstream”.
- Không gây gián đoạn production hay xóa dữ liệu thực trong quá trình thí nghiệm.

### Câu hỏi tự kiểm tra

1. Vì sao một Maven build đã chạy trên laptop vẫn có thể thành công khi Nexus proxy không có warm cache?
2. Cache hit khác cache miss và stale metadata như thế nào?
3. Nếu Maven POM đã cache nhưng JAR chưa cache, điều gì xảy ra khi upstream down?
4. Vì sao không nên tắt cờ Online của Nexus proxy để mô phỏng mất kết nối upstream?
5. Negative cache giúp giảm tải trong trường hợp nào và có thể gây 404 cũ khi nào?
6. Vì sao npm có lockfile vẫn cần prewarm transitive tarball?
7. Vì sao Docker layer tồn tại không đủ chứng minh image có thể pull qua Nexus?
8. Một Docker tag đã được cache cho amd64 có bảo đảm build arm64 không? Vì sao?
9. Trong outage, khi nào nên dùng artifact từ hosted nội bộ thay vì tiếp tục chờ proxy?
10. Tiêu chí nào cho phép kết luận “khả năng phục vụ trong outage đạt yêu cầu của đội”?

## 20. Checklist đánh giá khả năng phục vụ

- [ ] Đã xác định **Nexus version/edition**, proxy/group/hosted và upstream đúng.
- [ ] Đã ghi Content/Component Maximum Age, Metadata Maximum Age, Negative Cache TTL.
- [ ] Thử nghiệm giữ **Nexus repository Online**; chỉ cô lập đường tới upstream trong môi trường được phép.
- [ ] Có **asset warm**, **asset cold** và **metadata cần refresh** được chuẩn bị trước.
- [ ] Đã kiểm tra khác biệt **client local cache** và **Nexus proxy cache**.
- [ ] Đã tải lại warm artifact, so SHA-256 hoặc OCI manifest digest.
- [ ] Đã kiểm tra đủ Maven POM/JAR/plugin/transitive dependency hoặc npm tarball/metadata hay Docker manifest/layer.
- [ ] Đã thử cả proxy trực tiếp và group endpoint để đánh giá đúng trải nghiệm CI/CD.
- [ ] Đã ghi HTTP status, latency, cache hit/miss/remote error và kết quả từng workload.
- [ ] Đã xác định giới hạn thực tế của proxy: cache chưa có không tự sinh artifact khi upstream down.
- [ ] Đã có runbook xử lý outage, kế hoạch prewarm/immutable release/backup và tiêu chí phục hồi.
- [ ] Đã khôi phục kết nối upstream, xác minh cold artifact và metadata, không xóa cache thiếu kiểm soát.

## 21. Kết luận

**Nexus proxy có thể giúp hệ thống build tiếp tục hoạt động khi kho nguồn mất kết nối, nhưng chỉ với những nội dung và metadata thật sự có thể phục vụ theo trạng thái cache và chính sách hiện hành.** Availability không phải thuộc tính “bật/tắt” của proxy. Nó phụ thuộc vào **cache coverage, freshness, loại artifact, phiên bản Nexus, network, DB/blob store và hành vi của client**.

Đánh giá đúng cần có thử nghiệm có kiểm soát: **warm trước → cô lập upstream nhưng giữ Nexus online → thử lại bằng client sạch → so checksum/digest → thử cold asset và metadata → khôi phục upstream**. Khi kết hợp ghim phiên bản, prewarm đúng dependency graph, sử dụng hosted cho artifact quan trọng và theo dõi cache hit/miss, đội DevOps có thể giảm tác động của outage mà không đánh đổi tính toàn vẹn hay khả năng truy vết artifact.
