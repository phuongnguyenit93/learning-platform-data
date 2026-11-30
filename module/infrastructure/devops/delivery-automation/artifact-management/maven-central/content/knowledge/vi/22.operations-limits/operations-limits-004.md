# Xử lý giới hạn tốc độ và lỗi 429 bằng chính sách thử lại có kiểm soát

## 1. Vì sao Maven Central trả về 429?

HTTP `429 Too Many Requests` cho biết máy chủ đang giới hạn tốc độ yêu cầu. Với Maven Central, một nguyên nhân quan trọng là lượng tải artifact quá lớn trong một khoảng thời gian hoặc theo mô hình tiêu thụ tổng hợp. Lưu lượng không nhất thiết đến từ một máy build: nhiều developer, CI runner, scanner, container build, repository proxy hoặc người dùng chung NAT/VPN có thể cùng tạo request đi ra từ một hạ tầng.

Một pipeline vừa gặp 429 không có nghĩa riêng pipeline đó là nguồn gây tải. Có thể một job khác đang tải lại cùng dependency, security scanner bỏ qua cache, container build dùng môi trường sạch ở mỗi lần chạy, hoặc repository manager chưa được cấu hình để phục vụ cache. Vì vậy, xử lý 429 cần hai lớp:

1. **Điều khiển request:** đọc phản hồi, tôn trọng `Retry-After`, giới hạn số lần thử lại và tránh tạo đợt request đồng loạt.
2. **Giảm nguyên nhân:** cache dependency, gom lưu lượng qua repository manager, tìm các client bypass cache và giới hạn tải đồng thời.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này giúp thiết kế chính sách retry có kiểm soát khi tải và phân phối thư viện JVM. Nội dung phân biệt 429 khi tiêu thụ artifact, phản hồi từ Publisher API và giới hạn publish theo tháng; đây là các cơ chế khác nhau, không nên xử lý bằng một vòng retry chung.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa HTTP 429 và vai trò của `Retry-After`.
- Phân biệt lỗi tạm thời với giới hạn tiêu thụ kéo dài hoặc lỗi cấu hình.
- Thiết kế exponential backoff, jitter, retry budget và circuit breaker.
- Xác định request nào có thể retry an toàn và request nào cần kiểm tra trạng thái trước.
- Giảm lưu lượng Maven/Gradle bằng repository manager, cache và giới hạn concurrency.
- Điều tra lưu lượng tổng hợp qua NAT, VPN, CI và các công cụ quét dependency.
- Phân biệt rate limit tải artifact với publishing limits trong Central Usage Center.
- Thu thập dữ liệu cần thiết khi liên hệ Sonatype Support.

## 2. Phân biệt các loại giới hạn

Không phải mọi lỗi hoặc giới hạn đều có cùng nguyên nhân. Trước khi retry, hãy xác định request đang đi tới đâu và đang thực hiện thao tác gì.

| Tình huống | Ví dụ endpoint/hoạt động | Ý nghĩa | Hướng xử lý |
| --- | --- | --- | --- |
| Maven Central consumption 429 | Tải POM/JAR từ `repo.maven.apache.org` hoặc `repo1.maven.org` | Lưu lượng tải tổng hợp vượt ngưỡng tiêu thụ | Giảm request, kiểm tra egress/cache, tôn trọng thời gian chặn |
| Publisher API 429 | Upload, status hoặc publish qua `central.sonatype.com` | API trả về giới hạn tốc độ hoặc điều kiện tạm thời | Đọc response/header; với POST thay đổi trạng thái, kiểm tra deployment trước khi gửi lại |
| Publishing usage limit | Central Usage Center báo vượt file count, release size hoặc release count | Hạn mức publish theo tháng ở cấp organization/namespace | Theo dõi Usage Center, tối ưu số file/kích thước/tần suất hoặc trao đổi với Sonatype |
| HTTP 401/403 | Tải artifact hoặc gọi Publisher API | Xác thực, quyền, chính sách hoặc chặn truy cập | Kiểm tra credentials/quyền và thông báo; không retry liên tục |
| HTTP 404 | Tải GAV/path không tồn tại | Tọa độ hoặc đường dẫn không đúng, artifact chưa có | Kiểm tra GAV, version, classifier và trạng thái phát hành |
| HTTP 5xx | Server/proxy gặp lỗi | Có thể là lỗi hạ tầng tạm thời | Retry có giới hạn với request an toàn, theo `Retry-After` nếu có |

### 2.1. 429 khi tải artifact từ Maven Central

Sonatype hiện mô tả giới hạn tiêu thụ Maven Central dựa trên lưu lượng tổng hợp mà hạ tầng của họ quan sát được từ organization, network, provider, platform, toolchain hoặc shared egress. Một request từ CI có thể bị ảnh hưởng bởi lưu lượng của những job khác cùng đường ra Internet.

Các đợt chặn ban đầu có thể ngắn, nhưng nếu mô hình tiêu thụ quá mức tiếp diễn, thời gian chặn có thể tăng; tài liệu Sonatype nêu mức tối đa có thể lên tới 30 ngày đối với tình trạng tái diễn hoặc kéo dài. Đây không phải một quota request cố định có thể suy ra từ một lần lỗi. Sonatype cũng lưu ý rằng retry nhiều hơn thường làm vấn đề nặng thêm.

### 2.2. 429 từ Publisher API

Publisher API có các thao tác riêng như upload bundle, truy vấn status, liệt kê deployment và publish deployment. Tài liệu Publisher API công khai mô tả các endpoint và cách dùng, nhưng không công bố một quota request/phút cố định cho toàn bộ Publisher API. Không lấy con số giới hạn của một dịch vụ Sonatype khác để áp dụng cho Publisher API.

Nếu Publisher API trả 429, hãy đọc response body và header, ghi lại endpoint, thời điểm và deployment liên quan. Nếu có `Retry-After`, tuân theo giá trị đó. Với thao tác upload hoặc publish, không gửi lại mù quáng khi kết quả trước đó chưa rõ; kiểm tra trạng thái deployment trước.

### 2.3. Publishing limits không phải consumption rate limit

Central Usage Center theo dõi hoạt động **xuất bản** theo tháng, ở cấp organization và có thể gồm nhiều namespace. Các metric chính là:

- `File Count`: số file đã publish, gồm JAR, POM, sources, Javadoc và các artifact khác.
- `Release Size`: tổng dung lượng file được publish.
- `Release Count`: số lần publish release.

Các ngưỡng hiện hành có thể thay đổi và được hiển thị trong Usage Center. Vượt ngưỡng có thể khởi động grace period trước khi enforcement; nếu quá thời gian mà vẫn vượt ngưỡng, các release mới làm tăng metric đó có thể không được chấp nhận. Đây là chính sách publish theo tháng, khác với 429 do tải artifact.

## 3. HTTP 429 và header Retry-After

RFC 6585 định nghĩa `429 Too Many Requests` là phản hồi khi client gửi quá nhiều request trong một khoảng thời gian. Response có thể kèm `Retry-After` để cho biết client nên đợi bao lâu trước khi thử lại. Header này là tùy chọn; client không được giả định lúc nào cũng có.

`Retry-After` có hai dạng:

| Dạng | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Số giây | `Retry-After: 120` | Chờ ít nhất 120 giây |
| HTTP date | `Retry-After: Mon, 30 Nov 2026 10:15:00 GMT` | Chờ tới thời điểm UTC được chỉ định |

RFC 9110 mô tả cú pháp của `Retry-After` là HTTP-date hoặc số giây không âm. Khi nhận header:

1. Đọc đúng giá trị từ response, không suy đoán thời gian reset.
2. Nếu là số giây, chuyển thành thời lượng chờ.
3. Nếu là HTTP date, tính thời lượng từ thời điểm hiện tại; nếu thời điểm đã qua thì coi độ trễ còn lại bằng 0.
4. Không gửi request sớm hơn thời điểm server yêu cầu.
5. Nếu thời gian chờ vượt deadline của job, đưa công việc vào hàng đợi hoặc kết thúc có kiểm soát thay vì bỏ qua header.

RFC 6585 cũng quy định response 429 không được lưu trong cache. Repository manager có thể cache artifact tải thành công; không được biến response lỗi 429 thành một bản cache thành công hoặc giữ nó làm kết quả lâu dài.

## 4. Thiết kế retry policy có kiểm soát

Retry chỉ hữu ích khi request có khả năng thành công sau khi chờ và khi việc gửi lại không tạo thêm tác dụng phụ. Một policy nên có đủ các giới hạn sau:

- **Retry-After:** ưu tiên thời gian do server chỉ định.
- **Exponential backoff:** tăng thời gian chờ qua từng lần thử.
- **Jitter:** thêm ngẫu nhiên để nhiều client không thức dậy cùng lúc.
- **Maximum attempts:** giới hạn số lần thử.
- **Maximum elapsed time:** giới hạn tổng thời gian dành cho retry.
- **Concurrency limit:** giới hạn số request đồng thời tới cùng host.
- **Circuit breaker:** tạm ngừng gửi request khi liên tục gặp lỗi giới hạn.
- **Retry budget:** dành một tỷ lệ hữu hạn request cho retry, tránh retry chiếm toàn bộ lưu lượng.

### 4.1. Exponential backoff

Một công thức cơ bản:

```text
backoff(attempt) = min(maxDelay, baseDelay * 2^attempt)
```

Ví dụ minh họa với `baseDelay = 1 giây`, `maxDelay = 30 giây`:

| Lần thử lại | Backoff tối đa trước jitter |
| --- | --- |
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |
| 6 trở đi | 30 giây |

Các con số chỉ là ví dụ để minh họa thuật toán cho một dịch vụ có lỗi tạm thời. Chúng không phải quota hoặc thời gian chặn do Sonatype công bố. Với Maven Central consumption block, không nên chạy vòng retry liên tục theo bảng này; cần giảm tải và điều tra mô hình tiêu thụ.

### 4.2. Jitter để tránh retry đồng loạt

Nếu 100 CI runner cùng nhận 429 và đều đợi đúng 30 giây, chúng có thể gửi lại gần như đồng thời. Hiện tượng này tạo ra retry storm.

Với full jitter, chọn ngẫu nhiên thời gian chờ trong khoảng từ 0 đến backoff hiện tại:

```text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
```

Nếu response có `Retry-After`, thời gian server chỉ định là mức chờ tối thiểu. Có thể thêm một lượng jitter nhỏ sau mốc đó để phân tán client, nhưng không được giảm thời gian chờ xuống thấp hơn `Retry-After`.

### 4.3. Retry budget và deadline

Một request không nên retry vô hạn. Ví dụ policy nội bộ cho một API có thể quy định:

- Tối đa 4 lần retry sau request ban đầu.
- Tổng thời gian retry tối đa 2 phút.
- Chỉ retry lỗi được phân loại là tạm thời.
- Nếu `Retry-After` vượt deadline, ghi nhận trạng thái deferred và lên lịch chạy lại sau.
- Không để các tầng HTTP client, build tool, wrapper script và CI job cùng retry độc lập mà không chia sẻ một retry budget.

Đây là ví dụ chính sách ứng dụng, không phải cam kết của Maven Central. Nếu nhiều lớp đều tự retry 4 lần, một request gốc có thể nhân thành hàng chục request. Chọn một lớp chịu trách nhiệm retry hoặc cấu hình các lớp phối hợp với nhau.

### 4.4. Pseudocode cho một client có giới hạn

```text
attempt = 0
deadline = now + retry_budget

while request_not_completed:
    response = send_request()

    if response.success:
        return response

    if response.status == 429:
        if response.retry_after exists:
            delay = parse_retry_after(response.retry_after)
        else:
            delay = full_jitter(exponential_backoff(attempt))

        if now + delay > deadline:
            enqueue_for_later()
            stop

        wait(delay)
        attempt += 1
        if attempt > max_attempts:
            enqueue_for_later()
            stop
        continue

    if response.status in [502, 503, 504] and request_is_retry_safe:
        wait(full_jitter(exponential_backoff(attempt)))
        attempt += 1
        continue

    fail_without_retry()
```

Pseudocode trên mô tả cấu trúc chung. Khi áp dụng cho Maven Central, cần thêm quy tắc riêng: nếu 429 thể hiện consumption block đang diễn ra, dừng đợt tải và chuyển sang điều tra traffic/caching thay vì tiếp tục retry theo chu kỳ ngắn.

## 5. Quyết định request nào được retry

HTTP method là một tín hiệu, nhưng phải xét cả ngữ nghĩa thao tác. GET thường an toàn để gửi lại; POST thường không được tự động retry nếu chưa biết request trước đã được xử lý hay chưa.

| Request | Tính chất | Cách xử lý khi kết quả không rõ |
| --- | --- | --- |
| GET tải POM/JAR | Đọc dữ liệu, có thể lặp lại | Tôn trọng 429/Retry-After; với Maven Central block kéo dài, dừng tải và giảm lưu lượng |
| GET liệt kê deployments | Đọc dữ liệu | Có thể retry có giới hạn sau khi chờ |
| POST truy vấn deployment status | API dùng POST nhưng ngữ nghĩa là đọc trạng thái | Có thể gửi lại cùng deployment ID sau khi chờ |
| POST upload bundle | Tạo deployment mới | Không upload lại mù quáng; tìm deployment vừa tạo trước |
| POST publish deployment | Chuyển deployment sang publish | Truy vấn status trước khi gửi lại |
| DELETE drop deployment | Xóa deployment | Kiểm tra trạng thái và ý định trước khi lặp lại |

### 5.1. Upload bundle và kết quả không rõ

Publisher API upload bundle bằng `POST /api/v1/publisher/upload`. Khi upload thành công, API trả về `deploymentId`. Nếu client mất kết nối sau khi gửi body nhưng trước khi nhận response, có thể xảy ra tình huống server đã nhận bundle nhưng client không có ID.

Quy trình xử lý:

1. Không tự động gửi lại cùng bundle nhiều lần.
2. Ghi lại tên deployment, thời điểm gửi, tag/version và workflow run.
3. Truy vấn danh sách deployments qua API hoặc kiểm tra tab Deployments trong Portal.
4. Đối chiếu deployment mới tạo theo tên, thời gian và PURL/component.
5. Nếu tìm thấy deployment tương ứng, tiếp tục bằng ID đó.
6. Chỉ upload lại khi đã xác định request trước không tạo deployment.

Tài liệu Publisher API không công bố idempotency key cho thao tác upload. Vì vậy, client nên thiết kế release name có thể truy vết và có quy trình đối soát khi kết quả request không rõ.

### 5.2. Publish deployment

Với deployment `USER_MANAGED`, publisher gửi `POST /api/v1/publisher/deployment/{deploymentId}` sau khi deployment đạt `VALIDATED`. Nếu request bị timeout hoặc trả 429, hãy gọi status endpoint với đúng ID:

- `VALIDATED`: deployment vẫn đang chờ publish; sau khi hết thời gian chờ và xác nhận policy, có thể gửi lại một lần có kiểm soát.
- `PUBLISHING`: request publish đã được tiếp nhận; không gửi lại.
- `PUBLISHED`: thao tác đã hoàn tất; không gửi lại.
- `FAILED`: đọc `errors`, điều tra nguyên nhân và xử lý deployment theo quy trình.

Không suy ra trạng thái chỉ từ mã HTTP của request publish. Phản hồi thành công cho biết API nhận yêu cầu; status `PUBLISHED` mới xác nhận artifact đã được phát hành.

## 6. Giảm lưu lượng Maven Central bằng repository manager

Repository manager là biện pháp giảm tải quan trọng nhất khi nhiều máy cùng tải dependency. Thay vì mỗi developer, CI runner và scanner kết nối trực tiếp tới Maven Central, các client đi qua một proxy/cache nội bộ.

Luồng tham khảo:

```mermaid
flowchart TD
    A["Developer machines"] --> R["Internal repository manager"]
    B["Maven CI runners"] --> R
    C["Gradle CI runners"] --> R
    D["Dependency scanners"] --> R
    E["Container builds"] --> R
    R -->|"Cache miss"| M["Maven Central"]
    M --> R
    R -->|"Cache hit"| A
    R -->|"Cache hit"| B
    R -->|"Cache hit"| C
    R -->|"Cache hit"| D
    R -->|"Cache hit"| E
```

Lần đầu một artifact được yêu cầu, repository manager tải từ upstream và cache lại. Các lần tiếp theo được phục vụ nội bộ. Điều này giảm số request Maven Central quan sát được, tăng tính nhất quán giữa môi trường và giảm phụ thuộc vào mạng công cộng trong từng build.

### 6.1. Cấu hình Maven mirror

Có thể khai báo mirror trong `~/.m2/settings.xml` hoặc file settings do CI quản lý:

```xml
<settings>
    <mirrors>
        <mirror>
            <id>company-maven-proxy</id>
            <name>Company Maven Repository Manager</name>
            <url>https://repo.example.org/repository/maven-public/</url>
            <mirrorOf>*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
```

`mirrorOf=*` chuyển các repository Maven từ xa qua endpoint nội bộ. Nếu tổ chức chỉ muốn thay Central, có thể dùng `mirrorOf=central`; khi đó các repository khác trong POM có thể vẫn kết nối trực tiếp. Chọn chính sách phù hợp với mô hình bảo mật và quản trị repository.

Kiểm tra cả plugin repository, profile, parent POM và các job scanner để chắc chắn chúng không bypass mirror. Nếu repository manager yêu cầu xác thực, lưu credentials trong Maven `settings.xml` ở secret store của CI.

### 6.2. Cấu hình Gradle tập trung

Gradle có thể tập trung repository khai báo ở `settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyMavenProxy"
            url = uri("https://repo.example.org/repository/maven-public/")
        }
    }
}
```

`FAIL_ON_PROJECT_REPOS` giúp phát hiện project tự khai báo repository riêng, có thể bypass proxy tập trung. Cấu hình `pluginManagement.repositories` và repository cho buildscript/plugin riêng biệt nếu chúng cũng cần đi qua repository manager. Dependency resolution của project và plugin resolution là hai luồng cần kiểm tra riêng.

### 6.3. Kiểm tra cache hit và bypass

Nếu đã có repository manager nhưng vẫn gặp 429, hãy kiểm tra:

- Maven/Gradle có đang dùng đúng URL proxy không?
- Các POM con có thêm repository trực tiếp không?
- Gradle plugin portal, buildscript, included build hoặc init script có bypass không?
- Scanner có tự tải dependency từ Maven Central thay vì đọc SBOM/lockfile hoặc dùng proxy không?
- Container build có tạo local cache mới trong mỗi layer/job không?
- Repository manager có bị cấu hình cache TTL quá ngắn hoặc không cache metadata/artifact như mong đợi không?
- Có nhiều repository manager cùng tải một artifact từ upstream không?

Không chỉ nhìn log của một build. Cần thống kê cache hit/miss và traffic upstream ở cấp tổ chức.

## 7. Giảm request dư thừa trong Maven, Gradle và CI

### 7.1. Tránh refresh dependency ở mọi lần build

Các tùy chọn làm mới dependency hữu ích khi cần cập nhật, nhưng nếu bật trong mọi build sẽ tăng request metadata và tải lại các thành phần cần thiết:

| Công cụ | Tùy chọn | Lưu ý vận hành |
| --- | --- | --- |
| Maven | `-U` | Buộc kiểm tra SNAPSHOT và metadata cập nhật; chỉ dùng khi cần refresh |
| Gradle | `--refresh-dependencies` | Yêu cầu kiểm tra lại dependency; tránh bật mặc định cho mọi CI run |

Với release build, ưu tiên version cố định, không dùng SNAPSHOT hoặc version range. Với build phát triển, đặt update policy phù hợp thay vì refresh toàn bộ ở mỗi lần chạy.

### 7.2. Duy trì cache ở đúng tầng

- Giữ Maven local repository hoặc Gradle dependency cache giữa các job khi phù hợp.
- Dùng repository manager làm cache dùng chung giữa developer và CI.
- Tách build cache khỏi dependency repository cache: build cache lưu output task, còn repository manager lưu artifact dependency.
- Dùng container layer hoặc volume cache để tránh tải lại cùng dependency trong mỗi container build.
- Pre-warm các dependency thường dùng trước khi mở rộng số lượng runner mới.
- Khi cần runner ephemeral, để runner dùng proxy cache chung thay vì mỗi runner tải trực tiếp từ Internet.

Không xóa local dependency cache một cách thường xuyên chỉ để “build sạch”. Khi cần kiểm thử khả năng resolve từ đầu, thực hiện có kiểm soát và đi qua repository manager.

### 7.3. Giới hạn concurrency và chống request trùng

Khi nhiều job cùng yêu cầu một GAV chưa có trong cache, repository manager có thể nhận nhiều cache miss đồng thời. Có thể giảm hiện tượng này bằng:

- Giới hạn số build/download đồng thời trong CI.
- Gộp các job tương tự hoặc xếp hàng khi cần.
- Dùng cơ chế single-flight/deduplication ở client/proxy nếu hệ thống hỗ trợ.
- Pre-fetch dependency cho release train hoặc build matrix lớn.
- Tránh chạy nhiều scanner độc lập cùng tải lại toàn bộ graph cho cùng commit.

Không tăng số runner để vượt qua một block. Việc đổi NAT, VPN hoặc egress IP nhằm né giới hạn có thể bị xem là hành vi né enforcement và dẫn tới biện pháp chặn nghiêm trọng hơn.

### 7.4. Không dùng Maven Central làm CDN cho runtime binary

Maven Central được thiết kế chủ yếu cho build-time dependency: tải artifact, cache và dùng lại. Nếu pipeline triển khai tải một server distribution hoặc archive lớn ở mỗi lần deploy/khởi động, hãy dùng kênh phân phối chính thức, CDN, artifact store hoặc object storage phù hợp. Nếu bắt buộc tải từ Central, lấy một lần, cache nội bộ và phân phối từ đó.

### 7.5. Hạn chế tải Maven Central index

Nếu công cụ cần Maven Central Lucene index, tránh tải lại toàn bộ index trên từng developer machine hoặc CI runner. Dùng repository manager để tải một lần và phục vụ nội bộ; nếu công cụ hỗ trợ incremental update, chỉ tải các chunk mới kể từ lần đồng bộ trước.

## 8. Chẩn đoán 429 theo thứ tự

Khi một job báo 429, xử lý theo quy trình:

1. **Xác định host và endpoint:** lỗi đến từ Maven Central repository, Search API, Publisher API hay proxy nội bộ?
2. **Ghi lại thời điểm:** timestamp UTC, URL/path, HTTP status, response body và `Retry-After` nếu có.
3. **Xác định request type:** tải POM/JAR, tải metadata/index, upload bundle, truy vấn status hay publish deployment.
4. **Kiểm tra retry đã chạy:** Maven/Gradle, wrapper script, HTTP client và CI có đang retry chồng nhau không?
5. **Tìm egress chung:** NAT gateway, corporate proxy, VPN, hosted CI, shared runner và repository manager.
6. **Kiểm tra cache:** cache hit/miss, cache bypass, ephemeral runner, clean build và scanner.
7. **Giảm concurrency:** tạm dừng job tải dư thừa, giới hạn request đồng thời và ưu tiên công việc quan trọng.
8. **Theo dõi có kiểm soát:** chỉ tiếp tục sau thời gian chờ phù hợp; nếu block còn tồn tại, không lặp request liên tục.
9. **Liên hệ support khi cần:** chuẩn bị egress IP/IP range và bằng chứng điều tra.

### 8.1. Phân biệt lỗi để tránh retry sai

| HTTP status | Diễn giải thường gặp | Hành động |
| --- | --- | --- |
| 400 | Request sai cấu trúc/tham số | Sửa request; không retry nguyên trạng |
| 401 | Token/credentials không hợp lệ | Kiểm tra token và quyền |
| 403 | Bị từ chối theo chính sách, quyền hoặc enforcement | Đọc body, điều tra và liên hệ support nếu cần; không đổi IP để né |
| 404 | Artifact/path/deployment không tồn tại | Kiểm tra tọa độ, version, ID và trạng thái |
| 408 | Request timeout | Chỉ retry nếu thao tác an toàn hoặc đã đối soát trạng thái |
| 429 | Rate limit/consumption threshold | Tôn trọng `Retry-After`, giảm tải và kiểm tra nguồn traffic |
| 500/502/503/504 | Lỗi server/gateway/tạm unavailable | Retry có giới hạn với thao tác an toàn |

Một số hệ thống dùng 403 cho block hoặc vi phạm chính sách sau khi hành vi quá mức tiếp diễn. Không coi 403 là 429 có thể retry; cần xem response và tài liệu hỗ trợ tương ứng.

## 9. Publisher API: xử lý retry an toàn

Publisher API dùng User Token để gọi các endpoint upload, status, list, drop và publish. Các endpoint có ngữ nghĩa khác nhau:

| Endpoint | Method | Mục đích | Quy tắc khi retry |
| --- | --- | --- | --- |
| `/api/v1/publisher/upload` | POST | Tạo deployment từ bundle | Không lặp upload khi kết quả trước chưa rõ |
| `/api/v1/publisher/status?id=...` | POST | Đọc trạng thái deployment | Có thể truy vấn lại cùng ID sau khi chờ |
| `/api/v1/publisher/deployments` | GET | Liệt kê deployment | Có thể retry có giới hạn |
| `/api/v1/publisher/deployment/{id}` | POST | Yêu cầu publish deployment | Đọc status trước khi gửi lại |
| `/api/v1/publisher/deployment/{id}` | DELETE | Drop deployment | Xác minh trạng thái/ý định trước khi lặp |

### 9.1. Upload

Khi nhận HTTP 201 và deployment ID, lưu ID ngay trong release record. Nếu request timeout sau khi gửi bundle nhưng không nhận được response, truy vấn danh sách deployment hoặc giao diện Portal để tìm deployment tương ứng trước khi upload lại.

Đặt deployment name dễ truy vết, ví dụ:

```text
com.example.platform:report-core:1.4.0
release-tag=v1.4.0
workflow-run=release-1842
```

Tên hiển thị thực tế trong API có thể là một chuỗi ngắn; metadata bổ sung có thể được ghi trong release record nội bộ. Không đặt token hoặc thông tin nhạy cảm trong deployment name.

### 9.2. Truy vấn status

Status endpoint dùng POST nhưng chỉ đọc trạng thái deployment. Có thể gọi lại với cùng deployment ID sau khi chờ:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Ghi nhận `deploymentState` và `errors` nếu có. Không truy vấn quá dày; dùng khoảng thời gian tăng dần hoặc cơ chế polling có giới hạn.

### 9.3. Publish

Với deployment `USER_MANAGED`, chỉ publish sau khi state là `VALIDATED` và release đã được duyệt:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Nếu response không rõ hoặc client bị timeout, gọi status endpoint trước. Nếu state là `PUBLISHING` hoặc `PUBLISHED`, không gửi thêm publish request. Nếu vẫn `VALIDATED`, chờ hết thời gian rate limit và thực hiện lại theo retry budget đã định.

## 10. Theo dõi và quan sát lưu lượng

Một dashboard vận hành nên ghi nhận các metric:

| Metric | Ý nghĩa |
| --- | --- |
| Request count theo host/path/status | Xác định endpoint nào tạo nhiều request và lỗi |
| 429 rate và Retry-After | Theo dõi tần suất bị giới hạn và thời gian server yêu cầu chờ |
| Bytes downloaded/uploaded | Phân biệt số request và dung lượng thực tế |
| Cache hit/miss ratio | Đánh giá hiệu quả repository manager |
| Concurrent downloads | Phát hiện đợt tải đồng thời |
| Build/scanner count | Liên hệ traffic với workload |
| Egress IP/NAT/proxy | Nhận diện lưu lượng tổng hợp qua đường ra |
| Retry attempts và retry budget exhausted | Phát hiện retry storm hoặc client cấu hình sai |
| Deployment state transitions | Theo dõi upload, validation và publish |

Trong log, lưu timestamp UTC, hostname, path, status, user agent/tool version, request duration và retry attempt. Không ghi Authorization header, User Token hoặc secret. Khi cần gửi log cho support, loại bỏ thông tin xác thực và dữ liệu nhạy cảm trước khi chia sẻ.

### 10.1. Thu thập thông tin để liên hệ Sonatype

Nếu vẫn gặp 429 sau khi đã kiểm tra cache, repository manager, shared egress và traffic pattern, chuẩn bị:

- Egress IP hoặc IP range mà Maven Central nhìn thấy; nếu có nhiều region/CI provider, liệt kê từng dải.
- Host/endpoint bị ảnh hưởng: repository download, Search API, Publisher API hoặc index.
- Thời điểm bắt đầu, khoảng thời gian, tần suất và response headers/body.
- Công cụ tạo traffic: Maven, Gradle, scanner, container build, CI job hoặc automation.
- Cloud provider, CI platform, NAT/proxy/VPN và repository manager đang sử dụng.
- Cache hit/miss, request volume, concurrency và những thay đổi đã thực hiện.
- Ví dụ build/job bị ảnh hưởng và các bước đã thử.

Sonatype nêu egress IP/IP range là thông tin đầu tiên cần có để tra cứu hoạt động rate limit ở network edge. Liên hệ Central Support theo hướng dẫn hiện hành khi cần điều tra thêm.

## 11. Các tình huống thường gặp

| Tình huống | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Một CI runner nhận 429 nhưng build khác vẫn chạy | Traffic tổng hợp qua shared egress | Kiểm tra NAT/proxy và workload cùng đường ra |
| 429 xuất hiện sau khi tăng runner | Nhiều clean/ephemeral runner tải cùng dependency | Dùng repository manager, pre-warm cache, giảm concurrency |
| Maven dùng mirror nhưng scanner vẫn 429 | Scanner bypass Maven settings | Cấu hình scanner dùng proxy hoặc đọc SBOM/lockfile |
| Gradle vẫn tải trực tiếp | Repository trong project/pluginManagement/init script bypass proxy | Tập trung repository declarations và kiểm tra plugin resolution |
| 429 tăng khi bật `-U`/`--refresh-dependencies` | Build buộc refresh metadata thường xuyên | Chỉ refresh khi cần, dùng policy và cache phù hợp |
| 429 xuất hiện khi tải runtime archive | Maven Central bị dùng như CDN/runtime distribution | Dùng official distribution/CDN hoặc cache nội bộ |
| Upload API bị timeout, không có deployment ID | Server có thể đã nhận bundle nhưng response bị mất | Liệt kê deployment và đối soát trước khi upload lại |
| Publish API bị timeout | Request có thể đã chuyển state | Truy vấn deployment status trước khi gửi lại |
| 403 xuất hiện sau nhiều lần retry | Có thể đã chuyển sang enforcement/chính sách chặn | Dừng retry, điều tra traffic và liên hệ support |
| Usage Center cảnh báo vượt publish limit | File count, release size hoặc release count tăng | Tối ưu file/release, kiểm tra namespace/organization và kế hoạch publish |

## 12. Bài tập tự kiểm tra

1. Vì sao 429 của Maven Central có thể do nhiều CI job hoặc scanner cùng shared egress gây ra?
2. `Retry-After` có thể chứa những dạng giá trị nào?
3. Vì sao không nên retry vô hạn hoặc để nhiều tầng client cùng retry độc lập?
4. Full jitter giúp giảm hiện tượng nào?
5. Vì sao Sonatype khuyến nghị giảm request và dùng repository manager thay vì retry nhiều hơn khi bị consumption block?
6. Vì sao response 429 không được lưu trong cache?
7. Maven `-U` và Gradle `--refresh-dependencies` có thể làm tăng traffic trong trường hợp nào?
8. Khi upload Publisher API bị timeout nhưng chưa nhận deployment ID, cần làm gì trước khi gửi lại?
9. Vì sao cần kiểm tra deployment status trước khi lặp publish request?
10. Publishing limits trong Usage Center khác consumption 429 ở điểm nào?
11. Khi liên hệ Sonatype về 429, thông tin network nào cần chuẩn bị đầu tiên?
12. Vì sao đổi egress IP hoặc dùng proxy khác để né rate limit không phải giải pháp vận hành phù hợp?

**Gợi ý trả lời:** (1) Maven Central quan sát traffic tổng hợp từ organization/network/provider/shared egress. (2) Số giây hoặc HTTP date. (3) Có thể tạo retry storm và khuếch đại số request. (4) Nhiều client retry đồng thời sau cùng một khoảng chờ. (5) Consumption block phản ánh mô hình tải quá mức; thêm retry làm traffic tăng. (6) RFC 6585 quy định 429 không được cache. (7) Khi mọi build buộc kiểm tra lại metadata hoặc tải lại dependency dù không cần. (8) Liệt kê deployment/kiểm tra Portal và đối soát theo tên, thời điểm, PURL trước khi upload lại. (9) Publish có thể đã được tiếp nhận và state đang `PUBLISHING` hoặc `PUBLISHED`. (10) Usage Center đo số file, dung lượng và số release publish theo tháng; consumption 429 giới hạn tải artifact. (11) Egress IP/IP range. (12) Có thể bị xem là né enforcement và dẫn tới block nghiêm trọng hơn.

## 13. Tài liệu tham khảo chính thức

- [Sonatype Central — 429 Too Many Requests and Maven Central Consumption Limits](https://central.sonatype.org/faq/429-error/): nguyên nhân 429, traffic tổng hợp, thời gian chặn và cách giảm request.
- [Sonatype Central — 429 Contact Support](https://central.sonatype.org/faq/429-contact-support/): egress IP và thông tin cần thu thập khi liên hệ support.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload, status, deployments, publish/drop và manual testing.
- [Sonatype Central — Usage Center](https://central.sonatype.org/publish/publish-portal-usage-center/): metric publish theo organization và namespace.
- [Sonatype Central — Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/): giới hạn file count, release size, release count và grace period.
- [Sonatype Central — Operational and Runtime Artifacts](https://central.sonatype.org/faq/429-operational-dependencies/): xử lý artifact lớn được tải lặp lại lúc runtime.
- [RFC 6585, Section 4 — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html): định nghĩa 429, Retry-After và quy tắc cache.
- [RFC 9110, Section 10.2.3 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html): cú pháp HTTP-date hoặc delay-seconds.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): tập trung repository và dùng mirror.

Chính sách retry tốt không cố gửi request cho tới khi thành công. Nó chờ đúng chỉ dẫn của server, chỉ retry thao tác an toàn, giới hạn tổng số lần thử và dừng khi cần điều tra. Với Maven Central, giảm traffic bằng cache dùng chung, repository manager và kiểm soát egress/concurrency mới là cách xử lý bền vững khi 429 phản ánh mức tiêu thụ tổng hợp.
