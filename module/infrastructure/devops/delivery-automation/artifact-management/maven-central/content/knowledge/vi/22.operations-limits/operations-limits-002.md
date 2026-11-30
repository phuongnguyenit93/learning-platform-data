# Sử dụng cache và repository manager khi nhu cầu tải tăng

Khi số developer, CI runner, container build và công cụ quét dependency tăng lên, nhiều máy có thể tải đi tải lại cùng một tập JAR và POM từ Maven Central. Lưu lượng này cộng dồn qua NAT gateway, VPN, cloud egress hoặc hạ tầng CI dùng chung. Hệ quả là build chậm, tốn băng thông và có thể gặp `429 Too Many Requests`.

Cách xử lý bền vững là dùng hai lớp cache:

- **Cache cục bộ của build tool**: Maven local repository và Gradle dependency cache giúp một máy hoặc runner tái sử dụng artifact đã tải.
- **Repository manager dùng chung**: Nexus Repository hoặc Artifactory proxy Maven Central, lưu component đã được yêu cầu và phục vụ lại cho nhiều developer/runner trong tổ chức.

Hai lớp bổ trợ nhau. Cache cục bộ giảm lượt tải lặp trên cùng máy; repository manager giảm lượt truy cập ra Internet trên toàn tổ chức. Khi được cấu hình đúng, mỗi artifact public thường chỉ cần được lấy từ Central một lần cho mỗi cache miss, sau đó các build khác có thể dùng bản đã lưu.

## 1. Vì sao tải trực tiếp tăng nhanh theo quy mô?

Giả sử 40 CI runner cùng build một ứng dụng, mỗi build resolve 250 dependency. Nếu runner là máy dùng một lần và không có cache dùng lại, cùng một JAR có thể được tải nhiều lần trong một đợt release. Developer workstation, container build, SCA scanner, IDE và job tạo SBOM còn tạo thêm lưu lượng ngoài các build chính.

Các lượt truy cập không nhất thiết được Central nhìn như từng máy riêng biệt. Nhiều nguồn có thể đi qua cùng egress IP hoặc hạ tầng của nhà cung cấp CI/cloud. Sonatype hiện áp dụng các giới hạn tiêu thụ đối với nhóm lưu lượng có mức sử dụng cao; một phản hồi `429` có thể phản ánh tổng hợp lưu lượng của tổ chức, mạng, nhà cung cấp, nền tảng hoặc đường egress dùng chung, chứ không chỉ job vừa thất bại.

Nguồn tải lặp thường gặp:

- Mỗi runner ephemeral tải lại toàn bộ dependency sau khi khởi tạo.
- Developer và CI cùng truy cập Central trực tiếp, không có proxy cache dùng chung.
- Dependency scanner, công cụ SBOM hoặc container build tự resolve dependency và bỏ qua repository manager.
- Pipeline luôn dùng `--refresh-dependencies`, Maven `-U` hoặc chính sách metadata quá ngắn mà không cần thiết.
- IDE hoặc công cụ tìm kiếm tải lại full Maven Central index trên từng máy.
- Script triển khai tải lặp archive lớn từ Central mỗi lần khởi động một máy chủ.

Sonatype khuyến nghị giảm lưu lượng không cần thiết bằng cách cache artifact, gom request qua repository manager và tìm các công cụ đang bypass cache. Retry nhiều hơn thường làm tăng tải thay vì giải quyết nguyên nhân. [Sonatype — 429 Too Many Requests and Maven Central consumption limits](https://central.sonatype.org/faq/429-error/).

## 2. Phân biệt cache cục bộ và repository manager

| Thành phần | Phạm vi | Dữ liệu giữ | Giá trị chính | Giới hạn |
| --- | --- | --- | --- | --- |
| Maven local repository | Một user/máy hoặc runner | JAR, POM, metadata đã resolve | Tránh tải lại trên cùng máy | Không tự chia sẻ giữa các runner |
| Gradle dependency cache | Một Gradle User Home | Artifact và metadata dependency | Reuse và kiểm tra checksum | Runner mới thường bắt đầu với cache rỗng |
| CI cache | Một hoặc nhiều job theo cache key | Thư mục cache được nền tảng CI lưu | Khôi phục cache giữa các lần chạy | Có thể hết hạn, eviction hoặc cache miss |
| Repository manager proxy | Toàn tổ chức hoặc nhóm build | Component lấy từ remote repository | Chia sẻ cache cho mọi client | Cần vận hành, dung lượng và giám sát |
| Hosted repository | Tổ chức sở hữu | Artifact nội bộ do nhóm publish | Nguồn phân phối nội bộ có kiểm soát | Cần quyền upload và chính sách retention |
| Group repository | Một URL tổng hợp | Các hosted/proxy repository thành viên | Client dùng một endpoint thống nhất | Cần quản lý thứ tự và nguồn trùng GAV |

Không nên coi CI cache là nguồn lưu trữ authoritative. Nền tảng CI có thể xóa cache hoặc tạo cache key mới; một runner sạch vẫn phải resolve dependency từ repository. Repository manager proxy là lớp cache dùng chung và bền hơn đối với nhiều runner, nhưng vẫn cần backup và vận hành phù hợp nếu nó lưu artifact nội bộ.

Kiến trúc thường dùng:

```mermaid
flowchart TD
  A["Developer workstation"] --> D["Maven / Gradle"]
  B["Ephemeral CI runners"] --> D
  C["Scanners / SBOM / container builds"] --> E["Repository manager group URL"]
  D --> E
  E --> F["Hosted: internal releases/snapshots"]
  E --> G["Proxy: Maven Central"]
  G --> H["Maven Central HTTPS"]
  G --> I["Shared proxy cache"]
  I --> E
```

Mọi client nên dùng endpoint nội bộ được chỉ định. Nếu chỉ build Maven/Gradle đi qua proxy nhưng scanner hoặc script vẫn truy cập Central trực tiếp, tổng lưu lượng có thể không giảm như mong đợi.

Sonatype gọi loại lưu lượng đi vòng qua repository manager là **shadow downloads**. Khi đã có proxy nhưng vẫn gặp 429, hãy điều tra các request trực tiếp tới `repo1.maven.org` và `repo.maven.apache.org` trong DNS, proxy, firewall hoặc egress logs. Các request này có thể dùng chung NAT với request hợp lệ đi qua Nexus, nên ảnh hưởng đến toàn bộ tổ chức. [Sonatype — I already have a repository manager](https://central.sonatype.org/faq/429-has-repo-manager/).

## 3. Thiết kế Nexus Repository cho Maven Central

Nexus Repository hỗ trợ ba loại repository thường dùng trong mô hình này:

- **Proxy**: cache nội dung từ repository từ xa như Maven Central. Khi component chưa có trong cache, Nexus lấy từ upstream, lưu lại rồi trả cho client.
- **Hosted**: lưu artifact do tổ chức sở hữu, ví dụ release nội bộ và snapshot nội bộ.
- **Group**: tổng hợp nhiều repository thành một endpoint để client không cần biết từng kho thành viên.

Ví dụ cấu trúc:

| Tên repository | Loại | Nguồn/nội dung |
| --- | --- | --- |
| `maven-central-proxy` | Proxy | `https://repo.maven.apache.org/maven2` |
| `maven-internal-releases` | Hosted | Release nội bộ bất biến |
| `maven-internal-snapshots` | Hosted | Snapshot nội bộ có thể thay đổi |
| `maven-public` | Group | Hosted nội bộ + proxy Central |

Trong Nexus, tạo proxy repository với Remote Storage URL trỏ tới Maven Central, rồi tạo group chứa các repository nội bộ và proxy. Thứ tự member cần được thống nhất để xử lý trường hợp cùng GAV xuất hiện ở nhiều nguồn. Tốt nhất là không publish hai nội dung khác nhau dưới cùng GAV ở hosted và Central proxy; nếu có trùng, cần quy tắc nguồn rõ ràng thay vì phụ thuộc tình cờ vào thứ tự.

Nexus mô tả proxy repository là cache: request đầu tiên lấy component từ remote và lưu tại chỗ; request sau có thể được phục vụ từ cache. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html).

### Dùng một URL group cho client

Ví dụ URL mà developer và CI sử dụng:

```text
https://repo.example.com/repository/maven-public/
```

Client không cần khai báo riêng Central proxy, hosted releases và hosted snapshots nếu group đã tổng hợp đúng các nguồn cần thiết. Nếu có repository private yêu cầu xác thực, cấp credential đọc riêng; không dùng credential upload để build thông thường.

Với Artifactory, mô hình tương tự gồm remote repository proxy Central, local repository cho artifact nội bộ và virtual repository kết hợp chúng. Dù sản phẩm khác nhau, nguyên tắc vẫn là một điểm truy cập được quản lý và một cache dùng chung.

## 4. Cấu hình Maven để đi qua repository manager

Maven có thể thay repository URL bằng mirror trong `settings.xml`. Nếu tổ chức muốn mọi dependency và plugin repository đi qua Nexus group, cấu hình `mirrorOf` phù hợp:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven</id>
      <name>Company Maven group</name>
      <url>https://repo.example.com/repository/maven-public/</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>company-maven</id>
      <username>${env.REPO_READ_USERNAME}</username>
      <password>${env.REPO_READ_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

`mirrorOf=*` yêu cầu Maven dùng mirror cho tất cả remote repository phù hợp. Vì vậy, group URL phải chứa/proxy đầy đủ các repository mà build cần, bao gồm kho nội bộ và plugin repository cần thiết. Nếu tổ chức có một repository không được group phục vụ, cần thiết kế mirror selector cụ thể hơn thay vì ép mọi request vào một endpoint thiếu nguồn.

Credential nằm trong Maven `settings.xml`, không nằm trong POM. Dùng biến môi trường hoặc secret store để cấp thông tin đăng nhập đọc; không commit token/mật khẩu vào source control. ID của server phải khớp ID của mirror để Maven chọn đúng credential.

Có thể xác nhận Maven đã dùng cấu hình settings bằng cách chạy build với log phù hợp và kiểm tra URL repository trong output. Tránh bật debug toàn phần trong môi trường có credential nếu log có thể chứa dữ liệu nhạy cảm.

### Tách đường tải dependency và đường publish

Repository manager group thường là endpoint **đọc**. Không deploy artifact nội bộ hoặc release lên group/proxy Central. Hãy cấu hình riêng hosted release/snapshot repository làm đích publish cho artifact nội bộ. Central Publishing Portal cũng có quy trình upload riêng. Tách quyền đọc và quyền ghi giúp consumer chỉ cần read credential, còn job release mới có quyền publish.

## 5. Cấu hình Gradle để dùng repository manager

Với project Gradle, khai báo group URL trong `repositories`:

```kotlin
repositories {
    maven {
        name = "companyMaven"
        url = uri("https://repo.example.com/repository/maven-public/")
    }
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Nếu group yêu cầu xác thực, cấp credential qua environment variables hoặc Gradle properties ngoài source control:

```kotlin
repositories {
    maven {
        name = "companyMaven"
        url = uri("https://repo.example.com/repository/maven-public/")

        credentials {
            username = providers.environmentVariable("REPO_READ_USERNAME").orNull
            password = providers.environmentVariable("REPO_READ_PASSWORD").orNull
        }
    }
}
```

Nếu tổ chức có repository private và public, có thể cấu hình content filter để chỉ group nội bộ được truy vấn ở kho nội bộ. Khi dùng group URL đã tổng hợp tất cả nguồn, filter cần theo chính sách repository manager và tránh vô tình loại dependency hợp lệ.

Plugin resolution có cấu hình repository riêng trong `pluginManagement.repositories`; buildscript dependencies cũng có thể dùng `buildscript.repositories`. Nếu chỉ thay `repositories` trong project mà bỏ sót plugin/buildscript/scanner, một phần lưu lượng vẫn có thể đi thẳng ra Internet. Kiểm tra cả ba luồng khi chuẩn hóa repository.

## 6. Tối ưu cache của repository manager

Proxy cache cần cân bằng hai mục tiêu: giảm request upstream và nhận biết metadata mới khi cần. Với Maven Central, release component đã publish là bất biến, còn metadata liệt kê version có thể thay đổi khi version mới được phát hành.

Nexus có các trường cache quan trọng:

| Trường | Tác dụng | Cách cân nhắc |
| --- | --- | --- |
| Maximum Component Age | Thời gian trước khi proxy kiểm tra lại component đã cache | Với release artifact bất biến, có thể dùng giá trị không kiểm tra lại; nếu upstream cho phép redeploy, cần revalidate theo chính sách |
| Maximum Metadata Age | Thời gian dùng metadata/version list đã cache | Đặt theo nhu cầu phát hiện version mới và mức tải upstream chấp nhận |
| Negative Cache / Not Found Cache | Giữ kết quả component không tồn tại | Tránh lặp request 404; giảm TTL nếu upstream thường xuyên xuất hiện version mới |
| Not Found Cache TTL | Thời gian giữ kết quả 404 | Mặc định hiện hành thường là 1440 phút; cân nhắc trước khi giảm |

Sonatype giải thích Maximum Component Age điều khiển việc kiểm tra lại component đã cache; với artifact thường bất biến, giá trị `-1` có thể tránh request upstream không cần thiết. Maximum Metadata Age điều khiển thời điểm proxy hỏi lại danh sách version. Negative cache ngăn nhiều client liên tục hỏi một component đang không tồn tại. [Sonatype — Proxy Repository Cache Settings](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting) và [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

Không áp dụng cấu hình giống nhau cho mọi remote:

- Maven Central release: component bất biến; ưu tiên cache artifact dài hạn, cập nhật metadata theo nhu cầu.
- Snapshot repository nội bộ: metadata và component có thể thay đổi; cần kiểm tra lại thường xuyên hơn.
- Proxy tới kho vendor có chính sách redeploy: không đặt component age vô hạn nếu upstream cho phép thay file cùng version.
- Kho nội bộ publish version mới thường xuyên: điều chỉnh metadata age và negative cache để không che giấu version vừa xuất hiện quá lâu.

### Negative cache có thể giữ 404 sau khi artifact vừa được publish

Nếu Nexus hỏi upstream trước khi version mới tồn tại, proxy có thể lưu kết quả Not Found. Sau khi publisher đưa version lên, client vẫn có thể nhận 404 cho tới khi negative cache hết TTL hoặc được invalidate.

Trước khi invalidate, xác nhận artifact đã thực sự có ở upstream và URL/GAV chính xác. Invalidate cache của một proxy cụ thể sẽ khiến lần request tiếp theo hỏi lại metadata remote và xóa negative cache tương ứng. Invalidate cả group có thể tác động nhiều proxy thành viên và tạo thêm request upstream; hãy giới hạn phạm vi. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html).

## 7. Tận dụng Maven local repository và Gradle dependency cache

Repository manager không loại bỏ cache cục bộ. Mỗi developer/runner vẫn nên tái sử dụng dependency đã tải trong workspace hoặc home directory.

### Maven local repository

Maven mặc định lưu artifact trong `~/.m2/repository` (Windows thường nằm dưới `%USERPROFILE%\.m2\repository`). Các build sau có thể dùng file đã resolve mà không cần tải lại từ group URL.

Một runner ephemeral có thể khôi phục thư mục này từ CI cache, nhưng cần cân nhắc:

- Cache key nên phản ánh hệ điều hành, JDK/Maven và thay đổi dependency lock/POM khi phù hợp.
- Không coi cache là bản backup; runner có thể cache miss hoặc nền tảng có thể eviction.
- Không chia sẻ cache ghi được giữa job không tin cậy và job release có quyền publish.
- Không xóa cache toàn bộ khi gặp một lỗi resolve; xác định dependency/metadata cụ thể trước.

`mvn -U` yêu cầu kiểm tra snapshot/metadata cập nhật và có thể tăng remote traffic. Chỉ dùng khi cần nhận snapshot mới hoặc điều tra cache metadata cũ, không bật mặc định cho mọi build release. Với release dependency bất biến, cache bình thường là phù hợp.

### Gradle dependency cache

Gradle lưu artifact và metadata dưới Gradle User Home, thường tại `~/.gradle/caches`. Có thể dùng `--offline` để build chỉ từ cache hoặc `--refresh-dependencies` để yêu cầu resolve lại metadata/dependency.

- `--offline` không tạo artifact còn thiếu; build thất bại nếu cache không có module cần dùng.
- `--refresh-dependencies` không nhất thiết tải lại toàn bộ file; Gradle có thể so sánh checksum và chỉ tải khi cần.
- Changing dependencies như SNAPSHOT có TTL mặc định 24 giờ; giảm TTL làm tăng request metadata.
- Gradle định kỳ dọn artifact cache không được sử dụng trong hơn 30 ngày.

Gradle cache dùng file locking. Chia sẻ cùng Gradle User Home giữa nhiều process chỉ an toàn trong điều kiện các process có thể phối hợp lock; các container build độc lập thường không đáp ứng điều kiện đó. Không mount một thư mục cache có thể ghi đồng thời cho nhiều container độc lập nếu chưa có cơ chế hỗ trợ phù hợp. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 8. CI/CD: kết hợp cache runner và repository manager

Với CI nhiều runner, dùng repository manager làm cache chung; CI cache là lớp tăng tốc bổ sung cho từng runner. Ví dụ:

1. Runner khởi động, khôi phục cache Maven/Gradle nếu có.
2. Build tool kiểm tra cache cục bộ.
3. Cache miss được gửi tới Nexus/Artifactory group URL.
4. Repository manager trả component đã cache hoặc lấy từ Maven Central.
5. Artifact được lưu tại proxy cache và local cache.
6. Runner tiếp theo dùng cache cục bộ của nó hoặc nhận component từ proxy cache dùng chung.

Sơ đồ:

```mermaid
sequenceDiagram
  participant R1 as CI runner A
  participant RM as Repository manager
  participant MC as Maven Central
  participant R2 as CI runner B
  R1->>RM: GET library-2.0.0.jar
  RM->>MC: Cache miss, fetch artifact
  MC-->>RM: JAR + metadata
  RM-->>R1: Serve and cache
  R2->>RM: GET same GAV
  RM-->>R2: Cache hit
```

Các lưu ý triển khai:

- Đặt Maven mirror hoặc Gradle repository group URL trong cấu hình dùng chung của runner.
- Bảo đảm dependency scanner, SBOM generator, container build và plugin resolution cũng dùng endpoint nội bộ.
- Cấp read-only credentials cho job build; chỉ job publish mới có quyền ghi vào hosted repository.
- Cache key của CI không nên chứa credential hoặc token.
- Dùng runner cache có giới hạn dung lượng và eviction policy rõ ràng.
- Không dùng cùng cache có quyền ghi cho code từ fork/untrusted pull request và release job.
- Theo dõi cache hit/miss của repository manager để biết proxy có thực sự giảm request upstream không.

Nếu runner được tạo theo autoscaling và thường xuyên mất cache cục bộ, repository manager càng có giá trị vì cache không phụ thuộc vòng đời runner.

## 9. Tránh tải lặp Maven Central index và artifact vận hành

### Maven Central Lucene index

Một số IDE và công cụ tải Maven Central Lucene index để tìm kiếm offline hoặc autocomplete. Full index thường rất lớn (khoảng 400–600 MB nén) và được cập nhật theo chu kỳ khoảng hai tuần, không phải ngay khi một artifact mới publish.

Không để từng developer/runner tải full index độc lập. Dùng repository manager để tải index một lần và phân phối nội bộ; sau lần tải đầu, ưu tiên incremental chunks và chỉ tải phần mới hơn. Sonatype mô tả cách này trong [429: Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/).

### Runtime/operational artifacts

Maven Central được thiết kế chủ yếu cho build-time dependency: POM/JAR được resolve, cache trong repository manager và tái sử dụng. Một archive lớn bị tải lại ở runtime hoặc mỗi lần triển khai nhiều server là operational dependency, tạo mô hình lưu lượng khác.

Nếu cần phân phối server tarball, runtime bundle hoặc archive lớn, hãy tải và cache nó trong artifact store/object storage nội bộ hoặc dùng cơ chế phân phối phù hợp. Không để hàng trăm máy chủ cùng tải lại cùng archive từ Central mỗi lần deploy. [Sonatype — 429 Operational and Runtime Artifacts](https://central.sonatype.org/faq/429-operational-dependencies/).

## 10. Xử lý 429 và 403 đúng cách

`429 Too Many Requests` và `403 Forbidden` không cùng ý nghĩa:

| Phản hồi | Ý nghĩa | Hành động |
| --- | --- | --- |
| `429` | Lưu lượng đã vượt ngưỡng tiêu thụ tạm thời | Dừng retry dồn dập, điều tra nguồn tải tổng hợp, giảm request và route qua cache |
| `403` | Có thể đã bị chặn theo chính sách/abuse detection hoặc hành vi không được phép | Kiểm tra terms, nguồn traffic và làm theo hướng dẫn hỗ trợ |
| `404` | Artifact/version/metadata không có tại URL hoặc bị negative cache | Xác minh GAV, URL, trạng thái publish và cache 404 |
| `5xx`/timeout | Upstream hoặc mạng tạm thời lỗi | Kiểm tra trạng thái dịch vụ; retry có giới hạn và backoff cho lỗi tạm thời |

Khi gặp `429`:

1. Ghi nhận thời điểm, endpoint, egress IP và job/tool phát sinh lỗi.
2. Kiểm tra các runner, NAT gateway, VPN, scanner, container build và công cụ tự động cùng dùng egress.
3. Xác nhận Maven/Gradle và các công cụ khác có thực sự đi qua repository manager.
4. Kiểm tra proxy cache hit/miss, negative cache và các job đang tải cùng dependency lặp lại.
5. Dừng các vòng retry không giới hạn; không tăng số worker để thử vượt giới hạn.
6. Nếu sau khi điều chỉnh vẫn bị block, liên hệ Central Support và cung cấp egress IP/range, endpoint bị ảnh hưởng, công cụ tạo traffic, repository manager và các bước đã điều tra.

Sonatype nêu rõ các block `429` là tạm thời và có thể kéo dài hơn khi mô hình tiêu thụ quá mức tiếp tục lặp lại. Thời gian và ngưỡng được điều chỉnh dần, nên không nên xây pipeline dựa trên một con số request cố định. [Sonatype — Contact Support for 429](https://central.sonatype.org/faq/429-contact-support/).

Không xoay IP, giả mạo User-Agent, dùng open proxy hoặc né tránh cơ chế hạn mức. Sonatype phân biệt 403 với 429 và coi việc né hạn mức, scraping hoặc systematic mirroring là hành vi có thể dẫn tới enforcement nghiêm trọng hơn. [Sonatype — 403 Forbidden](https://central.sonatype.org/faq/403-error-central/).

## 11. Theo dõi hiệu quả cache và tải upstream

Chỉ cài repository manager chưa bảo đảm lưu lượng giảm. Cần theo dõi dữ liệu vận hành:

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Proxy cache hit ratio | Tỷ lệ request được trả từ cache | Thấp kéo dài dù dependency lặp lại |
| Upstream request count | Số request proxy gửi ra Central | Tăng theo số runner thay vì theo số dependency mới |
| Bytes downloaded from upstream | Băng thông lấy từ Central | Tăng đột biến hoặc tải lặp archive lớn |
| 429/403 count | Tần suất bị rate limit/block | Tăng sau khi mở thêm runner/scanner |
| Resolution latency | Thời gian resolve dependency | Tăng do proxy miss, upstream hoặc cache cấu hình |
| Negative cache hit | Số request được trả 404 từ cache | Version mới publish nhưng vẫn chưa resolve được |
| Repository storage growth | Tốc độ tăng dung lượng proxy/hosted | Cache tăng nhanh, cleanup hoặc sizing chưa phù hợp |
| Direct-to-Central traffic | Lưu lượng không đi qua proxy | Scanner/job/runner còn bypass group URL |

Nên thiết lập dashboard theo thời gian và phân loại theo egress, runner pool, repository, công cụ và endpoint. Khi `429` xuất hiện, có thể xác định nguồn phát sinh từ log egress và access log proxy thay vì chỉ nhìn log của build thất bại.

Một thay đổi cấu hình nên được đánh giá bằng số request upstream và cache hit trước/sau, thời gian resolve, tỷ lệ build thành công và số lỗi 429. Nếu cache hit tăng nhưng dependency mới không được nhận do metadata quá cũ, điều chỉnh metadata age có mục tiêu thay vì xóa toàn bộ cache.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Vẫn gặp 429 dù đã có Nexus | Một số runner/scanner/container/script bypass Nexus | Tìm URL Central trong cấu hình, log egress và chuyển sang group URL |
| Mỗi CI job vẫn tải lại toàn bộ dependency | Runner ephemeral và không có cache cục bộ; proxy chưa được dùng | Giữ repository manager làm cache chung, thêm CI cache nếu phù hợp |
| Version mới publish nhưng Nexus trả 404 | Negative cache còn giữ kết quả Not Found | Xác minh upstream rồi invalidate cache đúng proxy |
| Version mới không xuất hiện | Maximum Metadata Age quá dài | Giảm metadata age có mục tiêu hoặc invalidate proxy liên quan |
| JAR release bị revalidate liên tục | Maximum Component Age quá ngắn | Với artifact Central bất biến, xem xét không revalidate component đã cache |
| Snapshot nội bộ không cập nhật | Cache component/metadata quá dài cho repository mutable | Tách snapshot proxy/hosted và dùng TTL ngắn hơn |
| Maven tải từ Central thay vì Nexus | `settings.xml` mirror không áp dụng hoặc bị ghi đè | Kiểm tra `mirrorOf`, `settings.xml` thực tế và server ID |
| Gradle vẫn gọi Plugin Portal trực tiếp | Chỉ cấu hình project `repositories`, bỏ qua `pluginManagement` | Cấu hình pluginManagement repository và proxy tương ứng |
| Cache Gradle lỗi khi nhiều container cùng ghi | Chia sẻ Gradle User Home ngoài điều kiện locking được hỗ trợ | Dùng cache riêng mỗi container hoặc cơ chế chia sẻ được Gradle hỗ trợ |
| Invalidate group làm upstream traffic tăng | Cache nhiều proxy thành viên bị hết hạn cùng lúc | Invalidate đúng proxy; tránh thao tác group không cần thiết |
| IDE tải lại full Central index | Mỗi máy tự đồng bộ index lớn | Cache index tập trung và phân phối nội bộ; dùng incremental chunks |
| Deployment tải archive runtime từ Central lặp lại | Operational dependency bị dùng như build dependency | Cache ở artifact store/object storage hoặc hệ thống phân phối runtime |

## 13. Quy trình triển khai repository manager theo từng bước

1. **Đo baseline**: ghi số request, bytes, thời gian resolve và lỗi 429/403 theo egress, CI, scanner và developer.
2. **Tạo proxy Central**: cấu hình remote URL HTTPS tới Maven Central.
3. **Tạo hosted repository nội bộ**: tách release và snapshot; đặt quyền upload riêng.
4. **Tạo group repository**: kết hợp hosted nội bộ và Central proxy theo thứ tự có chủ đích.
5. **Cấu hình Maven**: áp dụng mirror trong settings.xml trên workstation và runner.
6. **Cấu hình Gradle**: đổi repository của dependency, pluginManagement và buildscript sang endpoint nội bộ.
7. **Cập nhật công cụ ngoài build**: scanner, SBOM, IDE index, container build và script runtime.
8. **Đặt cache policy**: component age, metadata age, negative cache và dung lượng lưu trữ theo tính bất biến của nguồn.
9. **Kiểm thử cache hit**: resolve một dependency trên runner A, sau đó resolve cùng GAV trên runner B và quan sát proxy logs.
10. **Bật monitoring/alert**: theo dõi hit ratio, upstream bytes, request rate, 429/403 và storage growth.
11. **Điều chỉnh có kiểm soát**: thay từng policy một, đo tác động và ghi lại lý do.
12. **Rà soát định kỳ**: tìm các client bypass, cache lỗi thời, dependency snapshot và job tải archive lớn.

Checklist trước khi đưa vào vận hành:

- [ ] Tất cả developer/CI runner dùng một group URL được quản lý.
- [ ] Central proxy cache hoạt động và truy cập upstream bằng HTTPS.
- [ ] Hosted release/snapshot tách biệt với proxy repository.
- [ ] Maven mirror áp dụng đúng phạm vi; Gradle project/plugin/buildscript đều được kiểm tra.
- [ ] Scanner, container và script phụ trợ không bypass repository manager.
- [ ] Cache policy phân biệt release bất biến với snapshot/metadata thay đổi.
- [ ] Negative cache có TTL phù hợp và quy trình invalidate cụ thể.
- [ ] Consumer chỉ có quyền đọc; quyền publish được giới hạn cho job release.
- [ ] Cache hit, upstream request, egress bytes và 429/403 được theo dõi.
- [ ] Có runbook xử lý 429 và thông tin egress IP để liên hệ hỗ trợ.
- [ ] Maven Central index được cache tập trung; runtime artifact lớn có kênh phân phối phù hợp.

## 14. Bài tập tình huống có đáp án

**Tình huống A.** Một tổ chức có 60 runner ephemeral. Mỗi runner tải cùng dependency từ Maven Central ở mỗi lần build. Nên ưu tiên thay đổi gì?

**Đáp án:** Triển khai repository manager proxy dùng chung cho Central và route mọi runner qua group URL. CI cache cục bộ có thể bổ sung, nhưng proxy dùng chung mới giảm request upstream giữa các runner.

**Tình huống B.** Một build nhận `429`, nhóm tăng retry lên 20 lần và tăng số worker. Vì sao cách này có thể làm tình hình xấu hơn?

**Đáp án:** 429 phản ánh lưu lượng tổng hợp đã vượt ngưỡng. Retry dồn dập và thêm worker tạo thêm request, khiến mô hình tiêu thụ không giảm. Cần điều tra egress, cache hit/miss và các công cụ bypass thay vì retry nhiều hơn.

**Tình huống C.** Nexus proxy trả 404 cho version vừa publish dù URL Central đã tải được JAR. Nên kiểm tra gì?

**Đáp án:** Kiểm tra Not Found Cache của proxy. Nếu cache 404 còn hiệu lực, xác minh URL/GAV trên upstream rồi invalidate cache đúng proxy để lần request kế tiếp hỏi lại.

**Tình huống D.** Nhóm đặt Maximum Component Age và Maximum Metadata Age đều rất dài. Sau đó version mới không xuất hiện. Nguyên nhân nào có thể xảy ra?

**Đáp án:** Component age quyết định kiểm tra lại file đã cache; metadata age quyết định khi nào hỏi danh sách version mới. Metadata quá cũ có thể làm version mới chưa được phát hiện. Điều chỉnh metadata age theo nhu cầu cập nhật; không cần xóa toàn bộ component cache.

**Tình huống E.** Maven build đã qua Nexus nhưng SCA scanner vẫn tải từ repo.maven.apache.org. Vì sao 429 chưa giảm?

**Đáp án:** Lưu lượng từ scanner vẫn đi trực tiếp ra Central và được cộng vào traffic tổng hợp. Cấu hình scanner dùng group URL hoặc cơ chế proxy tương ứng, rồi kiểm tra access log/egress để xác nhận.

**Tình huống F.** Một developer đề nghị mọi máy tải full Maven Central index mỗi đêm để autocomplete luôn mới. Có nên làm vậy không?

**Đáp án:** Không. Full index rất lớn và không cập nhật theo thời gian thực. Dùng repository manager để cache một bản tập trung, sau đó phân phối nội bộ và áp dụng incremental chunks.

**Tình huống G.** Nhóm cần tải một archive runtime 500 MB cho 100 máy chủ mỗi lần deploy. Repository manager proxy Central có phải đích phân phối phù hợp duy nhất không?

**Đáp án:** Không. Đây là operational dependency được tải lặp ở runtime. Nên cache trong artifact store/object storage hoặc hệ thống phân phối runtime nội bộ để tránh tạo lưu lượng Central lớn theo mỗi đợt triển khai.

## 15. Tài liệu tham khảo chính thức

- [Sonatype — 429 Too Many Requests and Maven Central consumption limits](https://central.sonatype.org/faq/429-error/): nguyên nhân traffic tổng hợp, hướng xử lý và khuyến nghị giảm request.
- [Sonatype — I do not have a repository manager](https://central.sonatype.org/faq/429-no-repo-manager/): vai trò proxy cache dùng chung giữa developer, CI, scanner và container.
- [Sonatype — I already have a repository manager](https://central.sonatype.org/faq/429-has-repo-manager/): điều tra shadow downloads, traffic bypass và cách buộc client dùng repository manager.
- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy và group repository.
- [Sonatype — Proxy Repository Cache Settings](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting): Maximum Component Age và Maximum Metadata Age.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): negative cache và Not Found Cache TTL.
- [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): invalidate cache và tác động đến proxy/group.
- [Sonatype — Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/): full index, incremental chunks và cache tập trung.
- [Sonatype — 429 Operational and runtime artifacts](https://central.sonatype.org/faq/429-operational-dependencies/): phân biệt build dependency với artifact tải lặp khi vận hành.
- [Sonatype — 403 Forbidden error downloading from Central](https://central.sonatype.org/faq/403-error-central/): phân biệt 403 với 429 và chính sách chống scraping/né hạn mức.
- [Sonatype — 429 Contact Support](https://central.sonatype.org/faq/429-contact-support/): egress IP và dữ liệu cần cung cấp khi liên hệ hỗ trợ.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache metadata/artifact, locking, cleanup, changing dependencies và offline mode.
- [Gradle — Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): tránh dependency mutable và đầu vào không ổn định.

Cache cục bộ giúp một runner tái sử dụng dependency; repository manager biến cache đó thành dịch vụ dùng chung cho toàn đội. Khi lưu lượng tăng, hãy đo nguồn request, route các client qua proxy cache, đặt chính sách metadata/component phù hợp và theo dõi upstream traffic. Mục tiêu là để Central chỉ nhận những request thật sự cần thiết, còn developer và CI vẫn resolve được dependency ổn định.

