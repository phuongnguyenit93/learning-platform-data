# Tránh tải lặp và truy vấn diện rộng không cần thiết

Một nhóm phát hành thư viện lên Maven Central có thể tạo ra nhiều request hơn mức cần thiết nếu mỗi build đều tải lại dependency, mỗi job CI tự resolve cùng một cây dependency, hoặc script liên tục tìm kiếm toàn bộ artifact để kiểm tra một GAV đã biết. Request thừa làm pipeline chậm, tăng tải lên repository, dễ gặp throttling và khiến lỗi mạng tạm thời ảnh hưởng đến nhiều job cùng lúc.

Ví dụ, dự án có 20 module Maven và pipeline chạy ma trận trên nhiều JDK. Nếu mỗi job dùng một local repository trống, tất cả đều tải lại cùng các plugin và dependency. Một script khác truy vấn Search API bằng wildcard mỗi vài phút để xem version đã xuất hiện hay chưa, trong khi release job đã có deployment ID và có thể hỏi đúng trạng thái deployment đó.

Để vận hành ổn định, cần phân biệt **tìm metadata, tải artifact, resolve dependency và theo dõi deployment**. Mỗi việc có nguồn dữ liệu và cách giảm request khác nhau. Bài này hướng dẫn thu hẹp truy vấn Maven Central, tận dụng cache Maven/Gradle/CI, dùng repository proxy, kiểm soát concurrency và retry, đồng thời theo dõi một deployment theo ID thay vì polling diện rộng.

## 1. Nhận diện các loại request

Không phải request nào tới hệ sinh thái Maven Central cũng phục vụ cùng mục đích.

| Hoạt động | Nguồn thường dùng | Khi nào cần |
|---|---|---|
| Tìm artifact theo tên, group hoặc version | Central Search API | Chưa biết chính xác GAV hoặc cần khám phá các version |
| Tải POM/JAR/sources/Javadoc | Maven Central repository | Đã biết GAV và cần resolve dependency hoặc kiểm tra file |
| Resolve dependency graph | Maven/Gradle repository resolver | Build hoặc kiểm tra consumer |
| Kiểm tra deployment | Central Publisher Portal API | Theo dõi lần upload đã có deployment ID |
| Kiểm tra file đã công bố | Đường dẫn Maven repository theo GAV | Xác nhận POM/JAR/checksum/signature có thể truy cập |

Một lỗi thiết kế phổ biến là dùng Search API để kiểm tra file đã biết, hoặc liên tục tải POM/JAR chỉ để xem release đã sẵn sàng. Khi đã có GAV, dùng đường dẫn repository trực tiếp. Khi đã có deployment ID, hỏi trạng thái deployment đó. Chỉ tìm kiếm khi thực sự cần khám phá tọa độ.

### 1.1. Search API và repository endpoint không thay thế nhau

Central Search API phục vụ truy vấn chỉ mục metadata. Nó hữu ích khi tìm artifact theo tên, groupId, artifactId hoặc version. Repository endpoint phục vụ lấy các file thực tế theo Maven layout.

Kết quả tìm kiếm cho biết chỉ mục đã nhận diện tọa độ; nó không thay thế việc tải POM/JAR và kiểm tra dependency. Ngược lại, khi đã biết GAV, không cần tìm kiếm lại để tạo URL tải file.

### 1.2. Không giả định có một hạn mức request cố định cho mọi dịch vụ

Search API, repository download và Publisher Portal API là các endpoint khác nhau, có thể có chính sách vận hành và giới hạn riêng. Hạn mức cũng có thể thay đổi theo thời điểm, loại request và điều kiện dịch vụ.

Không hard-code một con số request/phút như thể áp dụng cho mọi endpoint. Khi nhận HTTP 429 hoặc thông tin giới hạn trong response, hãy xử lý theo hướng dẫn trả về, tôn trọng `Retry-After` nếu có và giảm concurrency. Nếu cần một quota cụ thể, kiểm tra tài liệu hiện hành của đúng endpoint hoặc trao đổi với nhà cung cấp dịch vụ.

## 2. Thu hẹp truy vấn Central Search API

Khi cần khám phá artifact, hãy thêm điều kiện càng cụ thể càng tốt. Solr query của Search API hỗ trợ các trường như group (`g`), artifact (`a`) và version (`v`).

Ví dụ, tìm đúng một version:

~~~bash
curl --get \
  --data-urlencode "q=g:com.example AND a:order-client AND v:2.1.0" \
  --data-urlencode "rows=5" \
  --data-urlencode "start=0" \
  --data-urlencode "wt=json" \
  "https://search.maven.org/solrsearch/select"
~~~

Query giới hạn kết quả vào tọa độ `com.example:order-client:2.1.0`. `rows` giới hạn số kết quả trả về và `start` xác định vị trí bắt đầu của trang. Chọn số dòng nhỏ phù hợp với mục tiêu; không yêu cầu hàng nghìn kết quả khi chỉ cần xác nhận một artifact.

### 2.1. Chọn truy vấn theo điều cần biết

| Mục tiêu | Điều kiện truy vấn phù hợp |
|---|---|
| Tìm một tọa độ đã biết | `g:... AND a:... AND v:...` |
| Xem các version của một artifact | `g:... AND a:...` |
| Tìm artifact trong một namespace | `g:...` |
| Khám phá theo tên | Dùng trường tên phù hợp và bổ sung group/version nếu đã biết |

Không dùng truy vấn toàn cục như `*:*` để kiểm tra một thư viện cụ thể. Không gọi Search API lặp lại trong từng module hoặc từng bước CI nếu kết quả có thể được tính một lần và truyền qua job dưới dạng metadata nhỏ.

### 2.2. Phân trang có giới hạn

Response Search API có thể cho biết tổng số kết quả và danh sách kết quả của trang hiện tại. Chỉ phân trang khi nghiệp vụ thực sự cần xem toàn bộ danh sách.

Một cách làm hợp lý:

1. Gửi truy vấn đã lọc.
2. Chọn `rows` vừa đủ cho màn hình hoặc bước xử lý.
3. Đọc tổng số kết quả để biết có cần trang tiếp theo không.
4. Dừng khi đã đủ dữ liệu cho quyết định.
5. Không lặp lại trang đầu chỉ để xác nhận dữ liệu chưa thay đổi.

Nếu cần lập báo cáo toàn bộ version của một artifact, lưu kết quả đã lấy và chỉ truy vấn lại theo lịch phù hợp hoặc khi có thay đổi cần kiểm tra. Không biến thao tác tìm kiếm thành polling liên tục.

### 2.3. Không scrape giao diện web để thay Search API

Không tải trang HTML kết quả tìm kiếm rồi phân tích bằng selector hoặc regex trong CI. Cấu trúc giao diện có thể thay đổi và một trang có thể tải thêm dữ liệu không cần thiết.

Dùng API có cấu trúc khi cần tìm kiếm. Dùng repository path khi cần lấy file. Ghi rõ mục đích để request không bị lặp giữa nhiều script.

## 3. Khi đã biết GAV, truy cập trực tiếp Maven repository

Maven repository dùng layout xác định từ groupId, artifactId và version. Dấu chấm trong groupId được chuyển thành dấu gạch chéo.

Với GAV `com.example:order-client:2.1.0`, đường dẫn cơ sở là:

~~~text
https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/
~~~

Các file thường cần kiểm tra:

~~~text
order-client-2.1.0.pom
order-client-2.1.0.jar
order-client-2.1.0-sources.jar
order-client-2.1.0-javadoc.jar
order-client-2.1.0.jar.asc
order-client-2.1.0.pom.asc
~~~

Không phải mọi publication đều có cùng classifier hoặc file phụ. Kiểm tra đúng danh sách artifact mà dự án đã tạo và công bố.

### 3.1. Chỉ tải file cần dùng

Nếu mục tiêu là kiểm tra consumer resolution, để Maven hoặc Gradle resolve dependency thay vì viết script tự tải lại POM, JAR, sources, Javadoc và signature trong mỗi job.

Nếu cần kiểm tra nội dung file, tải một lần vào workspace kiểm tra, tính checksum và tái sử dụng file đó cho các bước tiếp theo. Không gửi một chuỗi HEAD/GET lặp lại cho cùng URL khi response trước vẫn còn hiệu lực và không có lý do cần xác minh lại.

Ví dụ kiểm tra endpoint cho một POM đã biết:

~~~bash
curl -fI \
  "https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.pom"
~~~

Đây là kiểm tra HTTP header cho một file cụ thể. Không chạy lệnh này cho mọi file ở mọi lần build nếu Maven/Gradle đã kiểm tra và cache dependency.

### 3.2. Search index có thể cập nhật khác thời điểm repository

Search API là chỉ mục metadata, còn file được phân phối qua repository/CDN. Hai hệ thống có thể không phản ánh thay đổi cùng thời điểm ngay sau khi publish.

Nếu Portal báo deployment đã PUBLISHED nhưng Search API chưa trả kết quả, đừng truy vấn wildcard liên tục. Kiểm tra trực tiếp đường dẫn GAV dự kiến, POM/JAR và trạng thái deployment. Nếu repository chưa phục vụ file, chờ một khoảng hợp lý rồi thử lại có giới hạn; nếu kéo dài, thu thập deployment ID và thông tin response để điều tra.

## 4. Tận dụng Maven local repository

Maven local repository lưu artifact đã tải và artifact được cài bằng `mvn install`. Mặc định thường ở `~/.m2/repository`, nhưng có thể thay đổi qua Maven settings hoặc thuộc tính `maven.repo.local`.

Trong pipeline có nhiều module hoặc nhiều lần chạy, tái sử dụng local repository giúp tránh tải cùng plugin và dependency nhiều lần.

### 4.1. Tránh buộc Maven kiểm tra remote ở mọi lần build

Các lệnh như:

~~~bash
mvn -U clean verify
~~~

yêu cầu Maven kiểm tra cập nhật từ remote cho các trường hợp thuộc chính sách update, bao gồm snapshot và release còn thiếu. Không thêm `-U` vào mọi build chỉ vì muốn “chắc chắn mới nhất”. Với dependency release có version cố định, nên dựa vào tọa độ bất biến và cache bình thường.

Maven repository policy có thuộc tính `updatePolicy` như `daily`, `interval:X`, `always` hoặc `never`. Giá trị này điều khiển tần suất kiểm tra cập nhật metadata của repository; nó không phải chỉ thị tải lại toàn bộ JAR trong mọi build.

Ví dụ cấu hình release repository với chính sách metadata thông thường:

~~~xml
<repository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
    <releases>
        <enabled>true</enabled>
        <updatePolicy>daily</updatePolicy>
    </releases>
    <snapshots>
        <enabled>false</enabled>
    </snapshots>
</repository>
~~~

Maven Central chỉ phân phối release artifact theo quy trình công bố của nó; không dựa vào snapshot để đại diện cho một release chính thức.

### 4.2. Ưu tiên version cố định

Tránh khai báo dependency bằng:

- `1.+`;
- `latest.release`;
- version range rộng;
- snapshot trong release build.

Version động khiến build phải tìm hiểu version phù hợp theo thời điểm và có thể tạo request metadata thường xuyên hơn. Hãy ghim version release cụ thể và dùng dependency management để giữ version nhất quán giữa các module.

### 4.3. Không xóa local repository theo lịch nếu không cần

Xóa toàn bộ `~/.m2/repository` trước mỗi build sẽ buộc Maven tải lại dependency và plugin. Việc này tăng thời gian build và request đến remote repository.

Chỉ xóa một tọa độ cụ thể khi đang điều tra cache hỏng hoặc muốn xác minh trong môi trường sạch. Đối với kiểm chứng release độc lập, tạo local repository tạm riêng thay vì phá cache dùng chung của developer hoặc runner.

## 5. Tận dụng Gradle dependency cache

Gradle lưu metadata và artifact đã resolve trong Gradle User Home. Với build lặp lại, cache cho phép tái sử dụng dependency mà không cần tải lại toàn bộ.

### 5.1. Tránh refresh dependencies trong mọi job

`--refresh-dependencies` yêu cầu Gradle kiểm tra lại trạng thái dependency từ repository. Gradle vẫn có thể tái sử dụng file nếu checksum cho thấy artifact không thay đổi; cờ này không có nghĩa mọi JAR chắc chắn được tải lại.

Không gắn `--refresh-dependencies` vào mọi lệnh `build`, `test` hoặc mọi matrix job. Chỉ dùng khi có lý do như cần làm mới metadata, điều tra cache hoặc kiểm tra một thay đổi repository.

### 5.2. Hiểu cache của dynamic và changing modules

Gradle mặc định cache kết quả cho dynamic versions và changing modules trong một khoảng thời gian hữu hạn (mặc định thường là 24 giờ). Các dependency release có version cố định có thể được tái sử dụng lâu hơn theo quy tắc cache của Gradle.

Ví dụ, `1.+` là dynamic version; một dependency được đánh dấu `changing = true` có thể thay nội dung dưới cùng tọa độ. Cả hai làm việc xác định kết quả build khó hơn và có thể tăng số lần kiểm tra metadata.

Với release build:

- Dùng version cố định.
- Tránh đánh dấu release artifact là changing.
- Bật dependency locking khi dự án cần giữ phiên bản đã resolve.
- Dùng dependency verification để xác nhận nội dung artifact.
- Chỉ rút ngắn cache TTL cho snapshot/changing dependency khi có nhu cầu cụ thể.

### 5.3. Không nhầm dependency cache với build cache

Gradle dependency cache lưu artifact và metadata. Gradle build cache lưu output của task. `--no-build-cache` chỉ tắt việc lấy/lưu task output từ build cache; nó không xóa dependency cache và không buộc tải lại dependency.

Tương tự, `clean` xóa output build của project, không xóa Gradle User Home. Dùng đúng công cụ cho đúng loại dữ liệu để tránh tải lặp không cần thiết.

## 6. Thiết kế cache CI có thể tái sử dụng

Nếu mỗi job CI dùng một workspace hoàn toàn mới và không khôi phục dependency cache, mỗi job có thể tải lại cùng bộ plugin và thư viện.

Với ma trận nhiều JDK hoặc nhiều module, chi phí này nhân lên theo số job. Có thể cache thư mục dependency phù hợp, nhưng cần chọn key ổn định và không lưu credential.

### 6.1. Cache Maven

Có thể cache local repository Maven, thường là `~/.m2/repository`, theo các yếu tố như:

- hệ điều hành/runner;
- Maven Wrapper hoặc phiên bản Maven;
- JDK;
- POM và cấu hình repository;
- lock/manifest dependency nếu dự án có.

Không tạo cache key chứa commit SHA cho mọi commit nếu điều đó khiến cache gần như luôn miss. Có thể dùng một key chính theo toolchain và dependency descriptors, sau đó có fallback key phù hợp.

Không cache `settings.xml` chứa token hoặc thư mục home có credential. Tách cache dependency khỏi file cấu hình xác thực.

### 6.2. Cache Gradle

Gradle User Home chứa Wrapper distributions, dependency cache và các thành phần Gradle khác. Chọn phạm vi cache theo nhu cầu CI và phiên bản action/cache đang dùng.

Có thể cache các thư mục cần thiết trong Gradle User Home, nhưng loại trừ:

- daemon state không cần thiết giữa runner;
- file chứa credential;
- signing key/keyring;
- init script cá nhân có secret;
- build output không thuộc dependency cache nếu không chủ đích.

Dùng cache key theo wrapper, lockfile, version catalog và toolchain để cache được tái sử dụng khi dependency không đổi. Khi thay đổi lockfile hoặc plugin version, key mới sẽ giúp pipeline nhận diện cache cần cập nhật.

### 6.3. Tách cache thường và consumer verification sạch

Build thường nên tận dụng cache để giảm tải. Job cuối xác nhận release public cần có một đường kiểm thử độc lập, dùng Maven local repository hoặc Gradle User Home mới và không restore cache cũ.

Hai mục tiêu này khác nhau:

- Cache thường giúp build hằng ngày nhanh hơn.
- Consumer verification sạch chứng minh GAV có thể được resolve từ repository public.

Không bỏ cache của mọi job chỉ để phục vụ một phép kiểm chứng cuối.

## 7. Dùng repository manager làm proxy cache

Với tổ chức có nhiều developer và CI runner, một repository manager như Nexus Repository hoặc Artifactory có thể làm proxy/cache cho Maven Central.

Luồng request:

~~~mermaid
flowchart TD
    A["Developer và CI jobs"] --> B["Repository manager nội bộ"]
    B --> C{"Artifact đã cache?"}
    C -->|"Có"| D["Trả file từ cache"]
    C -->|"Chưa"| E["Fetch từ Maven Central"]
    E --> F["Lưu cache"]
    F --> D
~~~

Lợi ích:

- Nhiều job dùng chung một bản dependency đã cache.
- Giảm request lặp từ từng runner tới Central.
- Có một điểm quản lý proxy, audit và chính sách repository.
- Có thể kiểm soát network egress của CI.
- Dễ quan sát cache hit/miss và lỗi upstream.

Repository manager không thay thế kiểm tra checksum, chữ ký hoặc nguồn gốc dependency. Cần cấu hình chính sách cache và đồng bộ phù hợp; không để proxy phục vụ một artifact private hoặc artifact sai nguồn dưới tọa độ public.

### 7.1. Cấu hình Maven mirror

Ví dụ mirror Central qua repository manager nội bộ:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>central-cache</id>
            <mirrorOf>central</mirrorOf>
            <url>https://repo.example.org/repository/maven-central/</url>
        </mirror>
    </mirrors>
</settings>
~~~

`mirrorOf` là `central`, vì vậy cấu hình này thay endpoint Central có ID tương ứng. Nếu dùng `mirrorOf=*`, mirror sẽ áp dụng rộng hơn cho nhiều repository; chỉ dùng khi repository manager thực sự proxy hoặc quản lý toàn bộ nguồn plugin/dependency cần thiết.

### 7.2. Cấu hình Gradle repository proxy

Ví dụ trong `settings.gradle.kts` hoặc build script phù hợp:

~~~kotlin
repositories {
    maven {
        name = "centralCache"
        url = uri("https://repo.example.org/repository/maven-central/")
    }
}
~~~

Nếu tổ chức quản lý repository tập trung qua `dependencyResolutionManagement`, đặt proxy ở đó để các module dùng chung. Tránh để một số module đi qua proxy còn module khác truy cập Central trực tiếp ngoài chính sách mạng của tổ chức.

### 7.3. Không biến proxy cache thành điểm nghẽn

Theo dõi dung lượng, tốc độ upstream, số request đồng thời và tỷ lệ cache hit. Đặt timeout và giới hạn concurrency phù hợp với năng lực proxy. Nếu proxy gặp sự cố, không để hàng trăm job cùng lúc chuyển sang tải trực tiếp từ Central mà không có kiểm soát.

## 8. Giới hạn concurrency và retry có kiểm soát

Tải đồng thời giúp build nhanh hơn, nhưng quá nhiều request cùng lúc có thể làm tăng tải repository và gây throttling.

Các nguồn concurrency phổ biến:

- ma trận CI chạy nhiều JDK;
- mỗi module khởi động một Maven/Gradle process riêng;
- nhiều pipeline cùng release;
- script tải từng file artifact bằng vòng lặp song song;
- retry nhiều lần từ nhiều job cùng lúc.

### 8.1. Giảm request trùng trước khi tăng retry

Trước khi cấu hình retry, kiểm tra xem các job có đang tải cùng dependency hay không. Chia sẻ cache hoặc dùng repository proxy thường giảm request tốt hơn việc cho phép mọi job retry nhiều lần.

Không chạy một process Maven cho từng module nếu reactor build có thể xử lý các module trong cùng invocation. Không gọi Search API trong mỗi bước chỉ để lấy lại GAV đã có trong release manifest.

### 8.2. Xử lý lỗi theo loại response

| Lỗi | Cách xử lý |
|---|---|
| HTTP 429 | Giảm tốc độ/concurrency, tôn trọng `Retry-After` nếu có, retry có backoff |
| HTTP 5xx | Có thể là lỗi upstream tạm thời; retry hữu hạn với backoff và jitter |
| Timeout/network reset | Kiểm tra kết nối; retry hữu hạn, tránh nhiều job retry đồng thời |
| HTTP 401/403 | Kiểm tra credential/quyền; không retry lặp như lỗi mạng |
| HTTP 404 | Kiểm tra GAV, trạng thái publish và đường dẫn; không polling dồn dập |
| Checksum/signature mismatch | Dừng xử lý và điều tra nguồn/file; không retry tải lặp để bỏ qua lỗi xác minh |

Không retry mọi response theo cùng một chính sách. Đặc biệt, lỗi xác thực hoặc tọa độ không tồn tại thường cần sửa cấu hình hoặc dữ liệu, không cần thêm request.

### 8.3. Exponential backoff có jitter

Với lỗi tạm thời có thể retry, dùng thời gian chờ tăng dần và thêm jitter để nhiều job không đồng loạt gửi request lại:

~~~text
delay = min(baseDelay * 2^attempt + randomJitter, maxDelay)
~~~

Giới hạn số lần thử và tổng thời gian chờ. Nếu response có `Retry-After`, ưu tiên tuân theo chỉ dẫn đó. Khi hết retry, ghi endpoint, status code, request ID nếu có và kết thúc job với lỗi rõ ràng.

Không dùng vòng lặp vô hạn hoặc retry ngay lập tức. Điều đó có thể khuếch đại sự cố và làm dịch vụ khó phục hồi hơn.

## 9. Theo dõi deployment theo ID, không truy vấn diện rộng

Sau khi upload bundle lên Central Publisher Portal, publisher nhận deployment ID. Dùng ID này để hỏi trạng thái của đúng deployment thay vì liệt kê hoặc tìm kiếm toàn bộ deployment trong mỗi lần kiểm tra.

Ví dụ endpoint kiểm tra trạng thái theo deployment ID:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Theo dõi trạng thái cho đến khi deployment đi tới kết quả cuối như `PUBLISHED` hoặc `FAILED`. Không gửi request trạng thái liên tục với khoảng cách rất ngắn chỉ để cập nhật giao diện.

### 9.1. Polling có khoảng chờ tăng dần

Một chiến lược đơn giản:

1. Kiểm tra trạng thái sau khi upload thành công.
2. Nếu deployment vẫn đang chờ/đang xử lý, đợi một khoảng thời gian trước lần kiểm tra tiếp theo.
3. Tăng dần thời gian chờ nếu trạng thái chưa đổi.
4. Tôn trọng rate-limit response và `Retry-After` nếu có.
5. Dừng khi đạt trạng thái cuối hoặc vượt thời gian theo dõi của pipeline.

Thời gian chờ cụ thể nên dựa vào quan sát thời gian xử lý thực tế và hướng dẫn dịch vụ, không hard-code một chu kỳ polling dày cho mọi release.

### 9.2. Không upload lại chỉ vì client timeout

Nếu lệnh upload timeout, chưa thể kết luận server không nhận bundle. Trước khi upload lại:

- kiểm tra log của lần gửi;
- xác định deployment ID nếu response đã trả về;
- kiểm tra trạng thái deployment hiện có;
- đối chiếu deployment name và GAV;
- chỉ tạo lần upload mới khi đã xác định lần trước không tạo deployment phù hợp.

Việc upload lặp có thể tạo deployment trùng, làm reviewer khó xác định bản nào cần publish và tăng request không cần thiết.

### 9.3. Search API không phải công cụ polling trạng thái Portal

Search index có mục đích khám phá artifact và có thể cập nhật khác thời điểm với Portal. Không gọi Search API liên tục để đoán deployment đang ở trạng thái nào. Dùng Publisher API cho deployment lifecycle; dùng repository path để xác minh file sau publish; dùng Search API khi cần tra cứu metadata.

## 10. Quan sát request và xác định điểm gây tải

Không thể giảm request bền vững nếu không biết chúng đến từ đâu.

Theo dõi các chỉ số phù hợp:

| Chỉ số | Điều cần nhận biết |
|---|---|
| Số request theo endpoint | Search, download, status polling hay upload tăng bất thường |
| HTTP 429 và 5xx | Có throttling hoặc lỗi upstream |
| Cache hit/miss | CI có tải lại dependency đã có không |
| Tổng bytes tải | Dependency hoặc artifact nào chiếm nhiều băng thông |
| Số job đồng thời | Matrix/pipeline có tạo burst request không |
| Số lần retry | Có retry storm hoặc timeout kéo dài không |
| Thời gian resolve dependency | Cache/proxy có giúp giảm thời gian không |
| Thời gian deployment | Portal đang xử lý bình thường hay chậm bất thường |

Không log token, password, URL có credential hoặc nội dung private. Dùng request ID/correlation ID nếu dịch vụ trả về để liên hệ với support mà không phải gửi secret.

### 10.1. Tìm dependency tải nhiều lần

Nếu CI có cache miss thường xuyên:

1. So sánh cache key giữa các lần chạy.
2. Kiểm tra lockfile/version catalog/POM có thay đổi không.
3. Xác định job nào xóa hoặc không restore cache.
4. Kiểm tra runner có chia sẻ cache hợp lý không.
5. Xem có nhiều process resolve cùng một dependency song song không.
6. Kiểm tra repository proxy và cache TTL.

Đừng khắc phục bằng cách cache toàn bộ home directory chứa credential. Chỉ cache vùng dependency cần thiết và tách cấu hình bí mật.

## 11. Các lỗi vận hành thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Search API trả nhiều kết quả không liên quan | Query thiếu group/artifact/version | Thu hẹp điều kiện và giảm `rows` |
| Search API bị gọi lặp trong CI | Mỗi module/job tự tra cứu lại cùng GAV | Lấy metadata một lần và chia sẻ release manifest |
| Central trả HTTP 429 | Burst request, concurrency hoặc polling quá dày | Giảm concurrency, cache và backoff |
| Mỗi job tải lại cùng dependency | Không dùng cache hoặc cache key luôn thay đổi | Chọn key ổn định, dùng repository proxy |
| Maven tải metadata thường xuyên | `-U` hoặc update policy quá thường xuyên | Bỏ `-U` mặc định, xem lại `updatePolicy` |
| Gradle liên tục kiểm tra version | Dynamic/changing dependencies hoặc refresh mỗi build | Pin version, locking và refresh có chủ đích |
| Build sạch chậm hơn build thường | Cache đã bị xóa hoặc không được restore | Dùng cache cho job thường; chỉ consumer verification dùng cache mới |
| Publisher polling quá dày | Không có backoff hoặc không lưu deployment ID | Poll theo ID và tăng khoảng chờ |
| Upload bị lặp sau timeout | Không kiểm tra deployment của lần gửi trước | Kiểm tra trạng thái trước khi retry upload |
| Artifact chưa xuất hiện trên Search | Chỉ mục chưa cập nhật hoặc release chưa đồng bộ | Kiểm tra Portal và repository path trực tiếp |

## 12. Quy trình vận hành đề xuất

Một quy trình tiết kiệm request có thể theo thứ tự:

~~~mermaid
flowchart TD
    A["Có GAV hoặc release manifest"] --> B{"Đã biết tọa độ?"}
    B -->|"Chưa"| C["Search API với query hẹp"]
    B -->|"Rồi"| D["Dùng GAV trực tiếp"]
    C --> D
    D --> E["Resolve qua Maven/Gradle cache hoặc proxy"]
    E --> F["Build và kiểm tra"]
    F --> G["Upload một deployment"]
    G --> H["Lưu deployment ID"]
    H --> I["Poll status có backoff"]
    I --> J{"PUBLISHED?"}
    J -->|"Chưa, còn xử lý"| I
    J -->|"Có"| K["Kiểm tra file theo GAV"]
    K --> L["Consumer verification"]
~~~

Các nguyên tắc thực hiện:

1. Lưu GAV trong release manifest, không tìm lại tọa độ đã biết.
2. Dùng Search API với query có điều kiện và phân trang vừa đủ.
3. Tái sử dụng Maven/Gradle dependency cache trong build thông thường.
4. Dùng repository manager proxy khi nhiều runner tải cùng dependency.
5. Không dùng dynamic version hoặc refresh dependency không cần thiết trong release.
6. Giới hạn concurrency và retry theo loại lỗi.
7. Theo dõi deployment bằng deployment ID và polling có backoff.
8. Sau `PUBLISHED`, kiểm tra POM/JAR/checksum/signature theo đường dẫn GAV.
9. Dùng consumer verification sạch để xác nhận khả năng sử dụng public artifact.

## 13. Bài tập thực hành

Một nhóm có pipeline với các hành vi sau:

- 12 job CI cùng chạy `mvn -U clean verify`.
- Mỗi module gọi Search API bằng query `*:*` rồi lọc kết quả trong script.
- Gradle consumer dùng `1.+` cho plugin nội bộ và chạy `--refresh-dependencies` ở mọi build.
- Sau khi upload bundle, một script gọi Publisher API liên tục để xem deployment đã publish chưa.
- Nếu lệnh upload timeout, script lập tức upload lại cùng bundle.
- Mỗi job dùng local repository và Gradle User Home mới.

Hãy xác định:

1. Những request nào có thể bỏ hoặc thu hẹp?
2. Search API nên được truy vấn như thế nào nếu đã biết GAV?
3. Khi nào nên dùng repository proxy?
4. Vì sao `-U` và `--refresh-dependencies` không nên mặc định có mặt ở mọi build?
5. Nên cache vùng nào trong Maven và Gradle?
6. Làm sao giới hạn retry khi nhận 429 hoặc 5xx?
7. Sau upload timeout, cần kiểm tra gì trước khi gửi lại?
8. Nên dùng API nào để theo dõi deployment và khi nào dùng repository path?

**Gợi ý:** Dùng một truy vấn GAV hẹp hoặc bỏ Search nếu GAV đã có; chia sẻ cache và dùng proxy; pin plugin version; chỉ refresh khi cần; giới hạn concurrency; backoff có jitter; lưu deployment ID; kiểm tra trạng thái trước khi upload lại; sau PUBLISHED kiểm tra URL POM/JAR trực tiếp.

Một hệ thống phát hành vận hành tốt không cần truy vấn lại mọi thứ ở mọi bước. **Hãy tìm kiếm có phạm vi khi chưa biết GAV, tải artifact theo tọa độ khi đã biết, tái sử dụng cache/proxy cho dependency ổn định và theo dõi deployment bằng ID với retry có giới hạn.** Cách này giảm request thừa, giúp CI ổn định và giữ quá trình phát hành Maven Central dễ quan sát hơn.

## Tài liệu tham khảo chính thức

- [Maven Central Search API](https://central.sonatype.org/search/rest-api-guide/) — cú pháp tìm kiếm và sử dụng Search REST API.
- [Central Publisher Portal API](https://central.sonatype.org/publish/publish-portal-api/) — upload, kiểm tra trạng thái và quản lý deployment.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — repository policies và updatePolicy.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — local repository và mirror configuration.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — dependency cache, dynamic/changing versions và refresh.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html) — cấu hình repository cho dependency resolution.
- [Sonatype Nexus Repository — Proxy Repositories](https://help.sonatype.com/en/proxy-repositories.html) — proxy repository và caching remote artifacts.
