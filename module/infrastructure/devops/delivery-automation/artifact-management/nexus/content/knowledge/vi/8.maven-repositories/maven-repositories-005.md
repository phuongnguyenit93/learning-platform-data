# Tạo Maven proxy repository đến Maven Central hoặc kho Maven bên ngoài trong Sonatype Nexus

## 1. Mục tiêu và tình huống thực tế

Sonatype Nexus Repository giúp nhóm DevOps quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Với ứng dụng Java, Maven cần tải dependency, parent POM, BOM, Maven plugin và các tệp metadata từ những kho khác nhau. Nếu mỗi máy developer hoặc CI runner trực tiếp truy cập Internet, tổ chức khó theo dõi nguồn package, quyền truy cập, lưu lượng mạng và sự cố upstream.

Một **Maven 2 proxy repository** trong Nexus là điểm trung gian: Maven client gửi request tới Nexus; Nexus lấy artifact từ một **upstream Maven repository** khi cần rồi lưu vào cache để phục vụ lần sau. Maven Central là ví dụ điển hình với URL chính thức `https://repo.maven.apache.org/maven2/`. Cùng mô hình có thể áp dụng cho một kho Maven của nhà cung cấp hoặc đối tác.

Bài trong chương **Kho Maven** tập trung vào quy trình:

1. Chuẩn bị URL upstream và phân biệt hosted, proxy, group.
2. Tạo Maven 2 proxy `maven-central-proxy` với policy thích hợp.
3. Cấu hình `maven-public` group và Maven `settings.xml`.
4. Tải thử một dependency Maven; xác minh cache cục bộ và cache tại Nexus.
5. Xử lý nguồn Maven ngoài có xác thực, HTTPS, mạng và cache metadata.
6. Kiểm soát quyền, bảo mật chuỗi cung ứng và vận hành CI/CD.

Các tên repository, domain `nexus.example.org`, gói nội bộ và địa chỉ nhà cung cấp là **ví dụ**. Tên trường, nút và giá trị mặc định của Nexus có thể khác nhau theo version/edition; kiểm tra tài liệu và UI của phiên bản triển khai trước khi áp dụng.

## 2. Maven proxy hoạt động như thế nào?

### 2.1. Luồng request và cache theo nhu cầu

Giả sử CI cần thư viện `org.apache.commons:commons-lang3:3.14.0`. Maven lấy POM theo cấu trúc path:

```text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
```

Nếu Maven được trỏ vào Nexus proxy, request đến:

```text
https://nexus.example.org/repository/maven-central-proxy/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
```

```mermaid
sequenceDiagram
    participant M as Maven client / CI
    participant N as Nexus maven-central-proxy
    participant B as Proxy cache / Blob store
    participant U as Maven Central (upstream)
    M->>N: GET commons-lang3-3.14.0.pom
    N->>B: Kiểm tra cache và metadata
    alt Nội dung trong cache còn dùng được
        B-->>N: Trả byte POM đã lưu
    else Cần truy xuất hoặc kiểm tra upstream
        N->>U: HTTP request theo cache policy
        U-->>N: Artifact, metadata hoặc HTTP status
        N->>B: Lưu nội dung/metadata được cache
    end
    N-->>M: Phản hồi cho Maven
```

Proxy **không tải trước toàn bộ Maven Central**. Nexus lấy từng asset khi có request. Lần đầu build có thể tải nhiều hơn file JAR trực tiếp: parent POM, BOM, dependency bắc cầu, plugin và POM của plugin. Những file đã cache có thể dùng lại theo chính sách; một phần nội dung chưa từng được tải sẽ không tự có sẵn khi upstream bị ngắt.

### 2.2. Hosted, proxy và group khác nhau ở đâu?

| Kiểu repository | Nguồn nội dung | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| **Hosted** | CI hoặc người có quyền publish | Lưu artifact nội bộ, release và snapshot | `maven-releases`, `maven-snapshots` |
| **Proxy** | Upstream Maven repository | Tải theo nhu cầu, cache, phục vụ client qua Nexus | `maven-central-proxy` |
| **Group** | Tập các hosted/proxy member | Gom thành một endpoint Maven đọc chung | `maven-public` |

```mermaid
flowchart LR
    C["Maven / Developer / CI"] --> G["maven-public (group)"]
    G --> R["maven-releases (hosted)"]
    G --> S["maven-snapshots (hosted)"]
    G --> P["maven-central-proxy (proxy)"]
    P --> U["Maven Central"]
    R --> BS[("Blob store")]
    S --> BS
    P --> BS
```

Một group **không tự lưu bản sao vật lý riêng** của mọi asset thành viên. Hình minh họa cho các member dùng chung blob store; trên thực tế từng repository có thể được gán blob store khác nhau. Client thường đọc qua group, còn `mvn deploy` publish tới **hosted**.

### 2.3. Hai lớp cache không được nhầm lẫn

- **Maven local repository** thường ở `~/.m2/repository` trên máy developer hoặc CI runner. Maven có thể dùng lại dependency mà không gửi request mới đến Nexus.
- **Nexus proxy cache** nằm tại máy chủ Nexus, dùng chung cho các client đọc qua proxy/group tương ứng. Nexus lưu metadata và nội dung đã tải theo cơ chế quản lý repository/blob store.

Xóa Maven local cache ở một runner không làm sạch cache của Nexus. Invalidate cache tại Nexus cũng không xóa file sẵn có ở mọi máy developer. Khi kiểm tra cache hit/miss, phải xác định đúng tầng.

## 3. Chuẩn bị trước khi tạo proxy

### 3.1. Chọn upstream và policy

| Thuộc tính | Lựa chọn ví dụ | Lý do |
| --- | --- | --- |
| Format/type | **maven2 (proxy)** | Truy xuất Maven repository bên ngoài |
| Name | `maven-central-proxy` | Tên rõ ràng, không trùng kho khác |
| Remote storage URL | `https://repo.maven.apache.org/maven2/` | Maven Central repository endpoint |
| Version policy | **Release** | Phù hợp kho Maven Central chứa các release |
| Layout policy | **Strict** | Maven repository layout chuẩn |
| Blob store | Store được tổ chức phê duyệt | Quản lý byte artifact và dung lượng proxy cache |
| Online | Bật | Cho phép Nexus phục vụ qua proxy |
| HTTP/TLS | HTTPS upstream được xác thực chứng chỉ | Bảo vệ nội dung và kết nối |
| Group tiêu thụ | `maven-public` | Maven client đọc từ một URL được quản lý |

**Không dùng** trang tìm kiếm `https://search.maven.org/` làm **Remote storage URL**; đó không phải lựa chọn cơ sở URL Maven repository được mô tả ở đây. URL phải trỏ tới endpoint phục vụ layout Maven 2.

Với một repository vendor, chọn URL **Maven repository thực** của họ. Cần biết vendor phục vụ release, snapshot hay cả hai; yêu cầu xác thực; TLS CA; chính sách caching và giấy phép. Nếu kho không dùng layout chuẩn, đánh giá layout policy tương ứng theo tài liệu Nexus/upstream.

### 3.2. Kiểm tra nền tảng

Trước khi lưu cấu hình:

1. Nexus có thể truy cập DNS, TCP/443 và TLS tới upstream từ **máy/chạy container Nexus**, không chỉ từ laptop developer.
2. Nếu công ty dùng outbound HTTP proxy, cấu hình đúng chức năng outbound proxy của Nexus và các ngoại lệ mạng.
3. Blob store đủ dung lượng, có quyền ghi, backup và cleanup policy phù hợp.
4. Người thao tác có quyền tạo/cấu hình repository; Maven/CI sau đó chỉ cần quyền đọc trong phạm vi đã cho phép.
5. Kiểm tra repository/group hiện có để tránh tên trùng và xung đột dependency coordinates.
6. Ghi lại phiên bản Nexus và đường tích hợp để đánh giá ảnh hưởng khi nâng cấp.

## 4. Tạo Maven Central proxy trong giao diện Nexus

Đăng nhập bằng tài khoản quản trị được ủy quyền, mở **Administration → Repository → Repositories** (nhãn UI có thể khác), chọn **Create repository** và **maven2 (proxy)**.

### Bước 1. Đặt tên và Remote storage

Nhập:

```text
Name:           maven-central-proxy
Remote storage: https://repo.maven.apache.org/maven2/
```

Sau khi lưu, URL mà **Maven client** gọi thường có dạng:

```text
https://nexus.example.org/repository/maven-central-proxy/
```

Đừng nhầm hai URL: **Remote storage** là hướng Nexus → upstream; **Nexus repository URL** là hướng Maven/CI → Nexus. Nếu developer có internet nhưng server Nexus bị firewall chặn, Maven qua Nexus vẫn không tải được package chưa cache.

### Bước 2. Chọn policy

- **Version policy: Release.** Maven Central dùng cho release. Đối với nguồn snapshot chuyên biệt, tạo proxy riêng nếu được hỗ trợ và cấu hình policy phù hợp; không kỳ vọng Maven Central chứa snapshot nội bộ.
- **Layout policy: Strict.** Ưu tiên tuân thủ Maven 2 repository layout. Chỉ dùng tùy chọn permissive nếu upstream thực tế không chuẩn và tổ chức đã đánh giá rủi ro.
- **Content disposition** và các trường chuyên biệt khác: giữ cấu hình mặc định được hỗ trợ trừ khi có yêu cầu có thể kiểm chứng.

Không cần làm cho mọi repository đều dùng `Mixed`. Release và snapshot có ngữ nghĩa cập nhật khác nhau; tách kho giúp quản lý policy, caching và quyền rõ hơn.

### Bước 3. Chọn blob store, trạng thái Online và cache

Chọn blob store của tổ chức và kiểm tra repo ở trạng thái **Online**. Nội dung proxy tải từ Central có thể làm tăng dung lượng; cần chính sách dọn cache hợp lý, khác với hosted release nội bộ cần giữ để rollback.

Trong các phiên bản Nexus Repository 3, UI có thể có các trường:

| Cấu hình | Ảnh hưởng |
| --- | --- |
| Maximum component age | Khi nào các thành phần/nội dung cần được kiểm tra lại với upstream theo cơ chế proxy cache |
| Maximum metadata age | Tần suất/tình huống refresh metadata của package |
| Negative cache | Lưu tạm kết quả “not found” để giảm request lặp lại |
| HTTP request / connection timeout | Giới hạn chờ hoặc hành vi khi upstream chậm |
| Cleanup policy | Xác định điều kiện dọn nội dung cache không còn cần thiết |

Giá trị mặc định và ngữ nghĩa số `0` có thể khác theo phiên bản/trường. Tránh sao chép một bộ TTL tùy ý. Bắt đầu từ mặc định phù hợp, đo thực tế và chỉ điều chỉnh nếu có mục tiêu rõ ràng.

### Bước 4. Lưu và xác nhận

Trước khi chọn **Create repository/Save**, kiểm tra định dạng đúng `maven2 proxy`, upstream đúng URL, version/layout policy đúng, blob store có thể ghi và mạng HTTPS sẵn sàng. Maven Central công khai thường không cần user/password upstream.

Khi đã tạo, Nexus cung cấp endpoint cho repo theo tên. Repository proxy dùng để phục vụ yêu cầu đọc; **không phải endpoint cho `mvn deploy` artifact nội bộ**.

## 5. Kiểm tra proxy bằng một artifact thật

Dùng một gói Maven public đã biết, ví dụ:

```text
groupId:    org.apache.commons
artifactId: commons-lang3
version:    3.14.0
```

Tệp POM tương ứng có path:

```text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
```

### 5.1. Kiểm tra trực tiếp qua curl

```bash
curl --fail --location --show-error \
  --output commons-lang3-3.14.0.pom \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-central-proxy/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
```

Nếu URL được bảo vệ, dùng `curl --user USERNAME` để nhập mật khẩu tương tác (nếu cơ chế Basic Auth được hỗ trợ), không gắn mật khẩu vào URL/shell history. Với Windows PowerShell, có thể cần gọi `curl.exe` để tránh alias khác.

HTTP 200 và POM hợp lệ xác nhận Nexus có thể phục vụ asset. Nhưng một yêu cầu thành công **không chứng minh nó vừa lấy dữ liệu trực tiếp từ Central**; gói có thể đã nằm trong cache. Kiểm chứng checksum/signature theo mức độ quan trọng của package và nguồn tin cậy.

Khi thất bại, phân biệt status: 401/403 liên quan xác thực và quyền, 404 liên quan path/version/policy/negative cache, 5xx có thể do lỗi proxy hoặc upstream. Tránh suy luận từ một mã HTTP khi chưa xem log/URL thực tế.

### 5.2. Kiểm tra cache trong Nexus

Mở phần duyệt assets/components của `maven-central-proxy` và tìm gói vừa lấy. Proxy thường cache theo **nhu cầu**, không có sẵn danh sách đầy đủ mọi phiên bản trên upstream. Maven local cache có thể che giấu request khi thử từ máy phát triển; bài kiểm tra Maven riêng ở phần sau sử dụng local repo cô lập để tránh điều này.

## 6. Tạo Maven group để gom hosted và proxy

Khi tổ chức có repository nội bộ và bên ngoài, client thường đọc qua một group:

```text
maven-public (maven2 group)
  - maven-releases       (hosted)
  - maven-snapshots      (hosted, nếu người dùng được phép đọc snapshot)
  - maven-central-proxy  (proxy)
```

Trong Nexus, chọn **Create repository → maven2 (group)**, đặt tên `maven-public` và thêm member theo nhu cầu. Xem kỹ **thứ tự member và hành vi resolution** theo phiên bản: nếu cùng Maven coordinates tồn tại ở nhiều member, kết quả trả về có thể phụ thuộc thứ tự và trạng thái cache.

Đừng đưa snapshot vào group công khai chỉ vì nó sẵn có. Một số tổ chức cần group riêng cho developer, CI build hoặc release production. Với namespace gói nội bộ, dùng `groupId` do tổ chức quản lý và tránh trùng tọa độ với upstream công khai để giảm rủi ro dependency confusion.

Sau khi lưu, endpoint client:

```text
https://nexus.example.org/repository/maven-public/
```

**Group dùng cho resolve**, còn publish release cần đích `maven-releases` (hosted) và snapshot cần `maven-snapshots` (hosted). Quyền đọc group/member phụ thuộc cấu hình Nexus và chính sách, nên kiểm tra với service account client thật.

## 7. Cấu hình Maven settings.xml và thử build

### 7.1. Mirror toàn bộ repository Maven phù hợp

Ví dụ `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf="*"` hướng các repository Maven mà mirror áp dụng về endpoint group, bao gồm việc tải plugin theo cơ chế Maven. Nếu tổ chức dùng thêm file repository, localhost hoặc kho cần ngoại lệ, phải chỉnh quy tắc `mirrorOf` theo thiết kế, tránh mirror quá rộng.

Maven client cần trỏ tới **Nexus**. Việc Nexus đã tạo proxy không tự động thay đổi cấu hình Maven trên laptop và CI runner.

### 7.2. Xác thực với Nexus

Nếu group yêu cầu đăng nhập, Maven `settings.xml` cần phần `servers` có `id` khớp **mirror ID**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Đây là ví dụ dùng khả năng nội suy environment variables trong Maven settings; biến phải được cung cấp bằng secret manager/cấu hình CI an toàn. Không commit credential thật, không in file đã nội suy ra log, và không dùng tài khoản `admin` để resolve dependency. **Maven → Nexus** là một bộ credential, còn **Nexus → upstream vendor** (nếu cần) là bộ khác.

### 7.3. Tải thử với local Maven repository riêng

Trong môi trường lab/CI có Maven và `settings.xml` đã điều chỉnh:

```bash
mvn -B -ntp -s settings.xml \
  -Dmaven.repo.local=./.m2-nexus-proxy-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0
```

Tham số `-Dmaven.repo.local=./.m2-nexus-proxy-test` dùng cache cục bộ riêng cho bài thử, giúp tránh ảnh hưởng từ cache có sẵn của developer. Lệnh có thể tải cả Maven Dependency Plugin và dependency transitives qua Nexus. Dùng `-ntp` để giảm output tiến độ tải, `-B` để chạy non-interactive.

Kiểm tra log Maven để xác nhận request đến `https://nexus.example.org/repository/maven-public/`, sau đó xem cache của proxy trong Nexus. Chạy lại cùng lệnh có thể nhanh hơn nhờ cả **Maven local cache** lẫn **Nexus proxy cache**. Muốn xác định cache hit/miss tại Nexus, hãy quan sát log/metrics server thay vì chỉ đo thời gian Maven.

Không cần xóa `~/.m2/repository` thực của người dùng hoặc xóa cache Nexus production. Thư mục local của ví dụ dùng riêng và có thể dọn khi chắc chắn không còn tiến trình khác sử dụng.

## 8. Proxy đến kho Maven của nhà cung cấp hoặc đối tác

Không phải mọi dependency đều nằm ở Maven Central. Một dự án có thể dùng SDK thương mại, thư viện đối tác, repository mirror nội bộ hoặc kho Maven của nhà cung cấp. Khi đó có thể tạo một Maven 2 proxy khác thay vì để từng CI runner kết nối trực tiếp tới vendor.

Ví dụ cấu hình giả định:

```text
Proxy name:    vendor-maven-proxy
Remote URL:    https://packages.vendor.example/maven/releases/
Format/type:   maven2 (proxy)
Version:       Release
Layout:        Strict (nếu vendor tuân thủ Maven 2 layout)
Group:         maven-public (chỉ khi được tổ chức phê duyệt)
```

URL ví dụ `packages.vendor.example` là placeholder, phải thay bằng **repository endpoint do vendor công bố**. Một số repository yêu cầu phiên bản, đường dẫn hoặc policy khác; đừng áp dụng mặc định của Maven Central nếu upstream không tương thích.

### 8.1. Hai lớp xác thực khác nhau

| Luồng kết nối | Credential cần ở đâu? | Ai phải có quyền? |
| --- | --- | --- |
| Maven/CI → Nexus | Maven `settings.xml` hoặc secret của client theo chính sách | User/service account được cấp quyền đọc Nexus |
| Nexus proxy → Vendor upstream | Cấu hình HTTP Authentication của proxy repository trong Nexus | Tài khoản/token của upstream vendor |
| CI publish → Nexus hosted | Credential deploy, khác tài khoản read nếu cần | Tài khoản CI được publish đúng hosted |

Khi vendor yêu cầu Basic Authentication hoặc cơ chế được Nexus hỗ trợ, cấu hình tại **HTTP Authentication** của proxy theo giao diện và tài liệu phiên bản Nexus. Giữ credentials upstream trong cơ chế secrets an toàn của Nexus/hạ tầng, hạn chế người quản trị có thể xem/sửa và thiết kế rotation. Không phát tán username/password vendor tới mọi developer nếu mục tiêu là kiểm soát truy xuất qua Nexus.

Nếu upstream sử dụng client certificate, token header đặc thù hoặc cơ chế đăng nhập không được Nexus hỗ trợ trực tiếp, phải xác minh capability và hợp đồng truy cập. Không nhúng thông tin nhạy cảm vào URL theo dạng `https://user:password@...`.

### 8.2. Proxy mạng doanh nghiệp, TLS và redirect

Máy Nexus (hoặc container/pod của Nexus) cần truy cập upstream. Nếu đi qua outbound HTTP/HTTPS proxy, cấu hình **HTTP proxy của Nexus** theo khả năng của sản phẩm; lưu ý exclude/non-proxy hosts. Nếu vendor dùng CA riêng, cần trust store/cơ chế tin cậy chứng chỉ đúng chuẩn. **Không tắt kiểm tra TLS** để bỏ qua lỗi chứng chỉ.

Upstream có thể trả redirect sang domain khác; domain đích vẫn phải được mạng, TLS và chính sách bảo mật cho phép. Giám sát lỗi DNS, route, timeout, 401/403, 404 và 5xx tại Nexus để phân biệt lỗi vendor với lỗi của Maven client.

### 8.3. Có nên thêm proxy vendor vào group chung?

Chỉ thêm nếu người dùng group thực sự được phép tải gói vendor và giấy phép phân phối/cache cho phép. Group chung có thể tạo rủi ro **xung đột Maven coordinates** hoặc vô tình cung cấp gói có giấy phép hạn chế cho quá nhiều user.

Một lựa chọn khác là group riêng cho nhóm dùng vendor, kèm role/read permission phù hợp. Quyết định phải dựa vào danh sách dependency, quyền, nguồn gói được phê duyệt và chính sách tổ chức.

## 9. Hiểu cache metadata, negative cache và cách làm mới

### 9.1. Positive cache và metadata cache

Nexus proxy có thể lưu POM, JAR và metadata để giảm request lặp lại. Tuy nhiên **cache age không phải một lời hứa mọi request đều gọi upstream sau đúng N phút**: hành vi còn phụ thuộc loại tài nguyên, chính sách của phiên bản Nexus, trạng thái upstream và request client.

Một số tiêu chí cần đánh giá:

- **Component age:** thời gian/điều kiện nội dung cần được revalidate theo cơ chế proxy cache.
- **Metadata age:** khi nào Nexus kiểm tra lại thông tin về version, snapshot, Maven metadata.
- **Cleanup policy:** giúp giới hạn dung lượng proxy cache nhưng có thể yêu cầu Nexus tải lại nội dung khi client yêu cầu sau đó.
- **Timeout/retry:** quyết định cách ứng dụng chờ và xử lý upstream chậm, không tự đảm bảo không gián đoạn.

Release và snapshot có hành vi cập nhật khác nhau. Với Maven Central proxy tập trung release, kiểm soát khả năng cập nhật metadata và việc giữ cache theo yêu cầu. Với upstream snapshot, metadata có thể thay đổi thường xuyên, cần policy riêng.

### 9.2. Negative cache: 404 sau khi upstream mới publish

Giả sử:

1. Maven yêu cầu `com.vendor:client:1.2.3` nhưng upstream chưa có version đó.
2. Nexus proxy có thể cache kết quả **not found** (negative cache).
3. Vendor publish version `1.2.3`.
4. Maven thử lại quá sớm và Nexus vẫn trả lỗi cũ từ negative cache hoặc metadata chưa được làm mới.

Quy trình chẩn đoán đúng:

1. Kiểm tra Maven coordinates/version/path và xác nhận asset thực sự có tại upstream bằng nguồn đáng tin cậy.
2. Kiểm tra version/layout policy của proxy, trạng thái Online và quy tắc auth.
3. Xem cấu hình negative cache, metadata age, log và thời hạn hết hạn.
4. Kiểm tra Maven local cache và những file trạng thái download thất bại như `.lastUpdated`.
5. Khi có lý do và quyền phù hợp, dùng **Invalidate cache**/refresh theo chức năng được Nexus hỗ trợ, rồi thử lại có kiểm soát.

Maven `-U` có thể yêu cầu kiểm tra cập nhật theo cơ chế Maven (đặc biệt snapshot/metadata), nhưng **không tự xóa negative cache của Nexus**. Ngược lại, invalidation ở Nexus cũng không tự xóa toàn bộ local Maven cache trên runner.

### 9.3. Không xóa cache diện rộng tùy tiện

Nếu nhiều pipeline phụ thuộc vào một proxy, vô hiệu hóa/xóa cache diện rộng có thể tạo làn sóng tải lại package, làm chậm CI, tăng băng thông và gây áp lực cho vendor/Maven Central. Xóa logic có thể chưa giải phóng đĩa ngay, vì blob store còn có tác vụ bảo trì/compaction tùy phiên bản.

Ưu tiên xử lý đúng repository/path và quan sát số liệu trước. Với hosted release, yêu cầu lưu giữ phục vụ rollback có thể chặt hơn proxy cache; không áp chung cleanup policy cho hai loại kho.

## 10. Phân quyền và an toàn chuỗi cung ứng

### 10.1. Quyền tối thiểu cho Maven và CI

| Đối tượng | Quyền cần ưu tiên |
| --- | --- |
| Developer dùng Maven | Read trên `maven-public` hoặc endpoint được phép; browse nếu thực sự dùng giao diện |
| CI chỉ build/test | Read dependency và Maven plugin từ Nexus |
| CI phát hành release | Publish trên hosted phù hợp với format và quy trình release |
| Người cấu hình proxy | Privilege quản trị repository/cache/upstream credential cần thiết |
| Production lấy artifact đã duyệt | Read artifact đích; không cần quyền xóa hay chỉnh repository |

**Không cấp** tài khoản quản trị hoặc `add/edit/delete` cho người chỉ cần `mvn verify`. Quyền truy cập group và repository member cần được xác minh trong cấu hình Nexus thực tế. CI chạy trong môi trường cách ly phải dùng credential đọc phù hợp và được cấp qua secret manager.

### 10.2. Ngăn trùng tọa độ và dependency confusion

Một group chứa hosted nội bộ và proxy công khai có thể gặp artifact có **cùng `groupId:artifactId:version`** ở nhiều member. Nếu byte khác nhau, Maven có thể lấy nguồn ngoài dự định tùy thứ tự resolution và trạng thái metadata/cache.

Biện pháp quản trị:

1. Đặt namespace `groupId` nội bộ thuộc domain/tổ chức quản lý.
2. Bảo vệ release khỏi redeploy/overwrite trái phép; ghi version và checksum/digest của artifact đã phát hành.
3. Kiểm tra thứ tự member của group và xử lý trùng tọa độ theo chính sách.
4. Ghim version của dependency và plugin; tránh dải version động khi yêu cầu build tái lập.
5. Bổ sung kiểm tra checksum/signature, nguồn gói, license, CVE, SBOM hoặc kiểm soát an ninh khác khi cần.

Nexus proxy giúp tập trung truy cập nhưng **không tự xác nhận mọi gói từ upstream an toàn hoặc hợp pháp**.

### 10.3. Vận hành có thể quan sát

Theo dõi dung lượng blob store/cache, lỗi 4xx/5xx, độ trễ request, timeout upstream, DNS/TLS và log Nexus. Số liệu cache hit/miss có thể phụ thuộc edition, plugin hoặc giải pháp quan sát. Thử lỗi upstream cần đánh giá package nào đã cache và nhóm pipeline nào còn cần tải dependency mới.

## 11. Tích hợp Maven proxy vào pipeline CI/CD

Một luồng điển hình:

```mermaid
flowchart TD
    G["Git commit + pom.xml"] --> CI["CI checkout đúng commit"]
    CI --> M["mvn verify với Nexus settings.xml"]
    M --> L["Maven local repository của runner"]
    M --> GR["Nexus maven-public group"]
    GR --> H["Hosted nội bộ"]
    GR --> P["Maven Central proxy"]
    P --> U["Maven Central"]
    M --> T{"Build/test đạt?"}
    T -- Không --> F["Ghi nhận lỗi và dừng"]
    T -- Có --> D["mvn deploy tới hosted"]
    D --> A["Artifact version + metadata build"]
```

Khi chuẩn hóa pipeline:

- Dùng cùng mirror URL Nexus cho developer/CI khi phù hợp, để kiểm soát nguồn tải.
- Lưu `settings.xml` và credential trong hệ thống quản lý cấu hình/secrets, tránh lộ mật khẩu trong log.
- Đặt `<distributionManagement>` của Maven POM trỏ tới **hosted release/snapshot**, không trỏ vào group/proxy.
- Có thể giữ Maven local cache giữa các job để tối ưu tốc độ, nhưng phải quản lý khóa cache và không giả định nó là nơi lưu artifact đã phát hành.
- Đo kết quả với runner cache trống nếu muốn kiểm thử khả năng truy xuất từ Nexus; đừng lấy một bản build đã cache hết dependency làm bằng chứng upstream đang khỏe.
- Ghi liên hệ commit SHA, build run, artifact version và checksum/digest để truy vết phát hành/rollback.

Lệnh build ví dụ:

```bash
mvn -B -ntp -s settings.xml clean verify
```

Lệnh này build và test theo lifecycle đến phase verify; **không tự publish artifact**. Bước `mvn deploy` cần được kiểm soát và cấu hình quyền/đích riêng.

## 12. Xử lý sự cố Maven proxy

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Maven nhận `401/403` từ Nexus | User/token sai, quyền read không đủ, `mirror` và `server id` không khớp | URL Maven gọi, credential source, role và log mà không in secret |
| Nexus nhận `401/403` từ vendor | Auth upstream thiếu/sai hoặc token hết hạn | Cấu hình HTTP Authentication tại Nexus proxy, trạng thái tài khoản vendor |
| Maven nhận 404 với package mới publish | Coordinates/path sai, version policy, negative cache, metadata/local cache | Xác nhận upstream có gói, kiểm tra TTL, log và invalidation khi cần |
| Máy developer gọi Central được nhưng Nexus không | Firewall hoặc outbound proxy/DNS/TLS của Nexus server | Thử từ mạng Nexus, kiểm tra forward proxy và trust store |
| Lỗi `PKIX path building failed` | CA hoặc chứng chỉ TLS không được tin cậy | Kiểm tra chain và cấu hình trust theo tài liệu, không bỏ qua TLS validation |
| `502/503/504`, timeout hoặc tải rất chậm | Upstream mất kết nối/quá tải hoặc storage/Nexus chậm | Log hai phía, trạng thái mạng, health, timeout và cache |
| Maven build nhanh nhưng proxy không có request mới | Dependency nằm trong local cache của Maven | Kiểm tra `~/.m2/repository` hoặc dùng repo local thử nghiệm |
| Group không trả package nội bộ | Hosted không là member, version không tồn tại, xung đột thứ tự/quyền | Membership, đúng endpoint group, auth và asset path |
| CI `mvn deploy` lên `maven-public` lỗi | Group không phải hosted để publish | Kiểm tra `distributionManagement` trỏ hosted và quyền ghi |
| Snapshot không tìm thấy trong Central proxy | Maven Central proxy release không chứa snapshot mong đợi | Chọn hosted snapshot hoặc upstream snapshot được phê duyệt |
| UI proxy không liệt kê mọi gói ở Central | Proxy chưa cache những gói chưa ai yêu cầu | Thử một artifact thật; không coi proxy là index đầy đủ |
| Đã cleanup nhưng đĩa vẫn nhiều | Blob store deletion/compaction hoặc retention | Kiểm tra task bảo trì và backend, không xóa blob trực tiếp |

Có thể điều tra theo thứ tự **Maven client → Nexus repository/group và quyền → cache → mạng/upstream → blob store/storage → CI runtime**. Hạn chế thao tác xóa/invalidate trước khi đã xác định tầng lỗi và ảnh hưởng đến các build đang hoạt động.

## 13. Tình huống thực hành

**Tình huống A.** Admin tạo proxy với Remote storage là `https://search.maven.org/`. Maven không truy xuất POM theo Maven 2 layout.

**Đáp án:** Đổi Remote storage sang endpoint Maven repository phù hợp, ví dụ `https://repo.maven.apache.org/maven2/`. Trang tìm kiếm không thay cho repository URL; đồng thời kiểm tra outbound/TLS trên Nexus.

**Tình huống B.** Developer vẫn tải trực tiếp từ Central dù Nexus đã tạo proxy.

**Đáp án:** Cấu hình Maven `settings.xml`, mirror hoặc repository URL của project/CI hướng tới Nexus. Tạo proxy trên server chưa tự đổi hành vi client.

**Tình huống C.** Vendor publish phiên bản mới ngay sau khi Nexus đã nhận 404. Runner CI vẫn thất bại.

**Đáp án:** Kiểm tra version/path/upstream, negative cache và metadata age ở Nexus, local Maven cache trên runner; dùng invalidation/refresh có kiểm soát khi cần. `mvn -U` không tự xóa cache âm của Nexus.

**Tình huống D.** CI muốn publish `com.company:payment:2.0.0` lên `maven-public`.

**Đáp án:** Group là endpoint đọc; publish phải trỏ tới hosted release thích hợp cùng service account có quyền cần thiết. Không cấp quyền ghi rộng cho người chỉ resolve dependency.

**Tình huống E.** Maven Central và hosted nội bộ đều có `com.company:shared:1.0.0` nhưng SHA-256 khác nhau.

**Đáp án:** Đây là xung đột nguồn, có nguy cơ dependency confusion. Điều tra thứ tự group member, tọa độ, checksum và chính sách release. Chuẩn hóa namespace và loại bỏ sự mơ hồ.

**Tình huống F.** Vendor yêu cầu username/password cho repository, Maven client cũng yêu cầu đăng nhập Nexus.

**Đáp án:** Có hai cặp credentials độc lập: Nexus → vendor upstream và Maven → Nexus. Mỗi nơi cấp quyền và bảo vệ secrets theo phạm vi, không chia sẻ credential vendor cho toàn bộ client.

**Tình huống G.** Maven build thành công trên máy đã warm local cache khi Nexus không có kết nối Internet.

**Đáp án:** Chưa chứng minh proxy có thể phục vụ tất cả dependency offline. Maven có thể không gửi request; Nexus cũng chỉ cache dữ liệu đã được lấy và còn được phục vụ theo chính sách.

## 14. Checklist hoàn thành

- [ ] Repository `maven-central-proxy` được tạo đúng định dạng **maven2 (proxy)**.
- [ ] Remote storage là `https://repo.maven.apache.org/maven2/` hoặc URL Maven upstream được phê duyệt.
- [ ] Version/layout policy phù hợp nguồn, proxy online, blob store có dung lượng và quyền ghi.
- [ ] Nexus server truy cập upstream qua DNS/HTTPS, trust TLS và forward proxy nếu cần.
- [ ] Đã xem xét component age, metadata age, negative cache, timeout và cleanup policy.
- [ ] Group `maven-public` chứa đúng member, có thứ tự hợp lý và không trùng coordinates không kiểm soát.
- [ ] Maven `settings.xml` trỏ mirror tới Nexus; credentials nếu có được quản lý an toàn.
- [ ] Đã tải thử POM/JAR thật qua proxy hoặc group bằng local repo Maven riêng.
- [ ] Đã phân biệt Maven local cache và Nexus proxy cache khi đọc log/metrics.
- [ ] Service account đọc khác quyền deploy hosted và quyền quản trị.
- [ ] Có quy trình xử lý 401/403, 404 cached, DNS/TLS, timeout và lỗi upstream.

## 15. Tổng kết

**Maven proxy repository** trong Nexus giúp developer và CI/CD truy xuất Maven Central hoặc một kho Maven bên ngoài qua hạ tầng kiểm soát tập trung. **Hosted** lưu gói nội bộ, **proxy** cache nội dung từ upstream theo yêu cầu, còn **group** cung cấp endpoint đọc thống nhất. Thành công của cấu hình phụ thuộc đúng Remote storage, policy Maven, blob store, cache, quyền truy cập và Maven settings.

Khi vận hành, cần phân biệt cache client với cache server; lỗi xác thực đến Nexus với lỗi credential từ Nexus tới vendor; và khả năng phục vụ artifact đã cache với tính khả dụng của upstream. Những phân biệt này giúp pipeline build/phát hành ổn định, dễ kiểm toán, dễ khôi phục và giảm rủi ro từ nguồn dependency.


