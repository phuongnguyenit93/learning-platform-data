# Phân biệt bộ nhớ đệm .m2 cục bộ với bộ nhớ đệm Nexus

> **Chương:** Maven client  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Bối cảnh:** Sonatype Nexus Repository giúp chuỗi CI/CD quản lý, phân phối và kiểm soát artifact qua Maven hosted/proxy/group. Khi Maven tải sai bản dependency, không thấy release mới hoặc SNAPSHOT cũ, phải phân biệt hai tầng cache trước khi can thiệp.  
> **Phạm vi:** Maven 3.x/Resolver và Nexus Repository 3, có lưu ý cho Maven/Gradle trên máy developer, runner CI và container. Các đường dẫn/hostname trong ví dụ đều giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao `~/.m2/repository` của Maven **khác hoàn toàn** blob store/cache của Nexus Repository.
2. Mô tả đường đi của dependency từ Maven local repository, qua Nexus group/proxy, đến upstream như Maven Central.
3. Hiểu vai trò **release, SNAPSHOT, Maven metadata, updatePolicy, local failure markers**, **Maximum Component Age**, **Maximum Metadata Age** và **Negative Cache**.
4. Khoanh vùng chính xác lỗi cache bằng phép thử trên client, HTTP GET và giao diện quản trị Nexus.
5. Sử dụng `-U`, `-o`, local repo tạm, `dependency:purge-local-repository` và `Invalidate Cache` đúng mục đích.
6. Tổ chức cache CI/CD an toàn, tối ưu băng thông mà vẫn bảo đảm tính lặp lại, versioning, quyền truy cập và khả năng phục hồi.

**Nguyên tắc thực hành:** Có **ít nhất hai nơi có thể lưu lại dữ liệu hoặc trạng thái “đã tìm thấy/không tìm thấy”**. Xóa cache ở một tầng không mặc nhiên xóa hay làm mới tầng còn lại.

## 2. Hai tầng cache nằm ở đâu?

```mermaid
flowchart LR
  M["Maven/Gradle client\nDeveloper hoặc CI runner"] --> L["Local repository\n~/.m2/repository\nJAR · POM · metadata"]
  L -->|"Thiếu hoặc cần kiểm tra cập nhật"| G["Nexus Maven group\nmaven-public"]
  G --> H["Hosted\nmaven-releases / snapshots"]
  G --> P["Proxy cache\nmaven-central"]
  P -->|"Cache miss / stale theo policy"| U["Upstream\nMaven Central"]
```

Hình trên mô tả **thứ tự tra cứu logic**, không có nghĩa mọi dependency đều tạo request qua toàn bộ các nút. Trường hợp artifact hợp lệ đã có trong local repository, Maven có thể dùng lại ngay. Nếu local cần lấy từ remote, Maven gọi URL group; Nexus chọn hosted hoặc proxy member theo cấu hình. Nếu artifact thuộc proxy, Nexus tra cache server rồi mới quyết định có cần gọi upstream.

| Câu hỏi | Maven local repository | Nexus proxy cache |
|---|---|---|
| **Nằm ở đâu?** | Thư mục trên máy chạy Maven, thường `~/.m2/repository` | Blob store và metadata database trên **server Nexus** |
| **Phục vụ ai?** | Maven process sử dụng đúng đường local repository, thường một user/runner | Nhiều developer/CI runner được cấp quyền truy cập cùng Nexus |
| **Ai điều khiển?** | Maven Resolver, Maven CLI, `settings.xml`, Maven dependency plugin | Nexus proxy settings, task, group, blob store, administrator |
| **Lưu những gì?** | Artifact download, plugin, metadata, file theo dõi origin/failure, artifact do `mvn install` tạo | Component/asset cache từ upstream, metadata, trạng thái cache âm |
| **Khi thiếu dữ liệu?** | Maven kiểm tra remote theo chính sách local/update | Nexus proxy xem có trong cache không; khi thiếu hoặc stale có thể gọi upstream |
| **Cơ chế làm mới?** | `-U`, update policy, xóa có chọn lọc, dùng local repo mới | Cache ages, TTL của Not Found Cache, `Invalidate Cache` |
| **Có phải source of truth cho release nội bộ?** | Không: máy developer có thể bị xóa, thay đổi tùy người dùng | **Proxy không**; **hosted repository** trên Nexus mới là nơi tổ chức publish |
| **Có tác dụng giữa các CI runner?** | Chỉ khi dùng chung/persist cache đúng cách | Có, cùng một Nexus URL với quyền phù hợp |
| **Có thể dùng để build offline?** | `mvn -o` chỉ dùng những thứ client đã có và Resolver chấp nhận | Nexus có cache vẫn không giúp được client **đang chạy offline** |

**Phân biệt thêm một tầng thứ ba:** CI platform có thể nén và lưu `~/.m2/repository` làm **cache giữa các job**, hoặc gắn persistent volume cho runner. Đây vẫn là **bản sao local của Maven**, không biến thành cache server Nexus. Ngược lại, khi build job tạo trên máy hoàn toàn mới, local trống nhưng Nexus proxy có thể đã nóng từ những người dùng khác.

## 3. Cấu trúc thư mục .m2 và dữ liệu bên trong

Trên Linux/macOS, đường mặc định:

```text
/home/<user>/.m2/
├── settings.xml                 # CẤU HÌNH: mirror, servers, credentials
├── repository/                  # LOCAL REPOSITORY (cache + installed artifacts)
│   └── org/example/demo/1.2.3/
│       ├── demo-1.2.3.jar
│       ├── demo-1.2.3.pom
│       ├── _remote.repositories
│       └── ... .lastUpdated nếu từng gặp lỗi tải
└── ...                          # Các file khác tùy Maven/plugin
```

Trên Windows, mặc định tương đương `C:\Users\<user>\.m2\repository`. Trên container runner, `user.home` có thể là `/root`, `/home/jenkins` hoặc thư mục service account khác. Không đoán đường dẫn theo máy chủ: phải xem process Maven thực sự đang chạy dưới account nào và `localRepository` có bị override không.

### 3.1. .m2 không đồng nghĩa repository

- `~/.m2/settings.xml` chứa cấu hình mirror, proxy, thông tin server và có thể chứa credentials. Nó **không phải dữ liệu cache**; xóa cả `~/.m2` có thể làm mất thông tin đăng nhập và thay đổi đường truy cập Maven.
- `~/.m2/repository` là local repository; nó vừa cache artifact tải từ remote, vừa chứa artifact do `mvn install` tạo ra. Cần phân biệt hai nguồn.
- `target/` trong project là **output build**. `mvn clean` thường dọn `target/`, **không xóa** `~/.m2/repository`.
- `.mvn/` trong project là nơi cấu hình Maven wrapper, `maven.config` hoặc cài đặt theo project tùy phiên bản. Không phải thư mục `.m2/repository`.

### 3.2. Những file quản lý trạng thái không phải JAR

Maven Resolver hiện đại dùng *Enhanced Local Repository Manager* để theo dõi nguồn gốc và bối cảnh của artifact tải về. Bên cạnh file `.jar`/`.pom`, có thể thấy:

| File/định dạng | Ý nghĩa thường gặp | Lưu ý |
|---|---|---|
| `_remote.repositories` | Theo dõi artifact đã được lấy từ remote repository nào | Artifact có file trên đĩa nhưng Maven có thể yêu cầu tải lại khi context remote khác |
| `*.lastUpdated` | Theo dõi lần thử tải/metadata và một số lỗi nhận được | Maven có thể chặn retry cho đến khi chính sách cập nhật cho phép |
| `maven-metadata-<repoId>.xml` | Metadata gắn với remote repository cụ thể | Khác `maven-metadata-local.xml` hoặc file upstream `maven-metadata.xml` |
| `resolver-status.properties` | Trạng thái kiểm tra metadata ở một số phiên bản Maven/Resolver | Không phải định dạng public API ổn định |
| `*.sha1`, `*.md5` hoặc checksum khác | Kiểm tra integrity theo artifact/repository support | Không dùng việc có checksum file làm bằng chứng bản đã được ký tin cậy |
| `*.jar` / `*.pom` | Binaries và mô tả dependency đã resolve | Với SNAPSHOT, metadata có thể trỏ tới timestamped build |

Không viết script phụ thuộc tuyệt đối vào cấu trúc file nội bộ vì thay đổi theo Maven/Resolver version và chế độ local repository. Resolver còn có các tùy chọn tách cache theo nguồn gốc; mặc định các cấu hình split không nhất thiết bật.

### 3.3. Local repo có thể khác nhau giữa các build

Maven cho phép đổi local repository thông qua `<localRepository>` trong `settings.xml` hoặc `-Dmaven.repo.local=...` khi chạy. Ví dụ:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <localRepository>/opt/build-cache/maven-repo</localRepository>
</settings>
```

Trong Linux, thử bằng một local repo riêng (không làm mất cache mặc định):

```bash
mvn -B -ntp -Dmaven.repo.local=/tmp/nexus-cache-lab-m2 \
  -s ci-settings.xml dependency:tree
```

Ở máy dùng chung, đặt tên thư mục test riêng cho từng lần để tránh dữ liệu cũ. Nếu thư mục đích đã tồn tại, test có thể vẫn dùng lại artifact ở đó; **không coi nó là cold cache**. Đường `-Dmaven.repo.local` phải trỏ tới vị trí tuyệt đối hợp lệ và có quyền ghi. Maven wrapper hoặc tool khác có thể chạy bằng JVM/user khác; xác minh effective settings và output thực tế.

Nguồn: [Maven Settings Reference](https://maven.apache.org/settings.html), [Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html).

## 4. Cache trên Nexus có loại nào?

Nexus phân biệt ba repository type:

| Type trên Nexus | Vai trò | “Cache” có nghĩa gì? |
|---|---|---|
| **Hosted** | Source of truth của release/SNAPSHOT do tổ chức phát hành | Không phải cache upstream; Nexus lưu artifact được upload |
| **Proxy** | Trung gian tới Maven Central hoặc Nexus upstream khác | **Có cache** component, metadata và negative result |
| **Group** | Một URL tổng hợp hosted/proxy members | Có thể giữ metadata nhóm và định tuyến kết quả, nhưng không tạo bản sao nhị phân đầy đủ của từng member |

Ví dụ:

```text
maven-public (group)
    ├── maven-releases  (hosted, release nội bộ)
    ├── maven-snapshots (hosted, bản phát triển)
    └── maven-central   (proxy Maven Central)
```

Developer cấu hình Maven mirror về `https://nexus.example.internal/repository/maven-public/`. Nếu JUnit chưa tồn tại trong local .m2 và chưa có trong proxy cache Nexus, request sẽ đi tới Maven Central, sau đó Nexus lưu thành phần vừa tải để các client sau dùng lại. Nếu internal release đã được publish vào `maven-releases`, Nexus group có thể phục vụ nó trực tiếp từ hosted member, **không phải qua proxy cache**.

### 4.1. Maximum Component Age

Trên **proxy repository**, `Maximum Component Age` (phút) quy định sau bao lâu Nexus cần kiểm tra remote để biết component đã được redeploy/thay đổi hay chưa.

- `-1`: không kiểm tra thay đổi component đã cache. Thường phù hợp với remote Maven **release bất biến**, giúp tránh request thừa.
- `0`: luôn có thể kiểm tra upstream khi có request; tăng độ mới nhưng tốn mạng/upstream.
- Số dương, ví dụ `1440`: thời gian khoảng 24 giờ.

**Không gán age=0 cho tất cả proxy chỉ để “nhanh thấy artifact mới”**: tăng outbound requests có thể gây chậm build hoặc quá tải upstream. Cần phân biệt kiểm tra **file đã có** với metadata báo **version mới**.

### 4.2. Maximum Metadata Age

`Maximum Metadata Age` điều khiển chu kỳ kiểm tra metadata mới ở upstream; metadata Maven có thể liệt kê phiên bản release và các timestamp của SNAPSHOT. Giá trị nhỏ giúp proxy thấy version mới nhanh hơn, nhưng tốn request. `-1` ngăn tự kiểm tra metadata mới, không phù hợp proxy theo dõi các release/SNAPSHOT mới liên tục. `0` yêu cầu kiểm tra thường xuyên hơn.

Trong [Repository Types](https://help.sonatype.com/en/repository-types.html), Sonatype lưu ý việc recheck component metadata có thể theo **giá trị lớn hơn** giữa Maximum Component Age và Maximum Metadata Age, tùy loại metadata và nội dung đã cache. Do đó chỉnh một trường về 0 không luôn khiến mọi response làm mới ngay. Đối chiếu version, cấu hình chính xác và log khi cần.

### 4.3. Negative Cache / Not Found Cache

Khi client hỏi một artifact **chưa có trên proxy**, Nexus gọi upstream. Nếu upstream trả “không tồn tại”, proxy có thể lưu **kết quả không tìm thấy** trong **Negative Cache (Not Found Cache)** với TTL, thường mặc định `1440` phút (24 giờ).

Ví dụ:

1. 09:00, Maven yêu cầu `com.vendor:lib:2.1.0`; upstream chưa publish → proxy ghi nhận 404.
2. 09:05, upstream mới publish version đó.
3. 09:10, client khác gọi lại qua Nexus → **vẫn có thể nhận 404** vì negative cache chưa hết hạn.
4. Hết TTL hoặc admin invalidate cache đúng proxy → Nexus mới có cơ hội hỏi lại upstream.

Mục đích negative cache là giảm những yêu cầu vô ích, bảo vệ Nexus và upstream khỏi các lần tra cứu lặp. Không tắt toàn cục chỉ vì một gói vừa phát hành chậm; cần cân nhắc tốc độ upstream cập nhật và chi phí request.

### 4.4. Invalidate Cache trên Nexus làm gì?

Trong **Settings → Repositories → chọn proxy → Invalidate Cache**, hành động này:

- Làm **hết hiệu lực** thời gian cache metadata/component để request tiếp theo có thể kiểm tra upstream.
- Xóa **Not Found Cache** của proxy.
- **Không xóa** các binary/JAR/POM đã cache và **không** tự tải lại mọi component.
- Nếu invalidate **group**, có thể tác động đến cache của member và merged metadata. Phạm vi ảnh hưởng rộng hơn một proxy.

Đây là thao tác quản trị **trên Nexus**, không đụng `~/.m2/repository` của developer hay runner. Không nhầm nó với **Delete Component**, **Cleanup Policy**, **Compact Blob Store** hoặc **Rebuild Search Index**. Các thao tác này có tác dụng khác và có thể ảnh hưởng dữ liệu/tài nguyên.

Theo Sonatype, invalidate có thể làm tăng outbound requests, nên nên **nhắm vào proxy liên quan** thay vì toàn bộ group nếu đã biết lỗi ở đâu.

Nguồn: [Repository Actions](https://help.sonatype.com/en/repository-actions.html), [Proxy Cache Settings — Sonatype Support](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 5. Release và SNAPSHOT được cache khác nhau ra sao?

### 5.1. Release: version nên bất biến

Maven release thường mang version cố định như `1.5.0`; Nexus **hosted release** nên đặt **Disable redeploy**, để không thay bytes của cùng GAV sau khi phát hành. Với proxy Maven Central, phần lớn release cũng được coi là bất biến.

**Hệ quả:** nếu ai đó “sửa” release bằng cách ghi đè cùng version trên server upstream, Maven local hoặc Nexus proxy có thể tiếp tục dùng bản cũ. Việc chỉnh TTL để buộc update một release bị thay đổi làm giảm tính tái lập build và không giải quyết gốc vấn đề. Cách đúng là **xuất bản version mới**, ghim version trong POM và kiểm soát provenance/checksum.

### 5.2. SNAPSHOT: tọa độ logic và bản timestamped

Một artifact có version `2.0.0-SNAPSHOT` có thể có nhiều bản timestamped; Maven dùng `maven-metadata.xml` để xác định bản SNAPSHOT mới nhất:

```text
com/acme/billing/billing-client/2.0.0-SNAPSHOT/
    maven-metadata.xml
    billing-client-2.0.0-20261130.023000-2.jar
    billing-client-2.0.0-20261130.023000-2.pom
    ...
```

Số timestamp/build ở trên chỉ minh họa, không phải artifact có thật.

Nếu developer nói “đã deploy SNAPSHOT mới nhưng Maven vẫn lấy bản cũ”, cần kiểm tra **cả**:

1. Maven local .m2 đang dùng metadata nào? `updatePolicy`/lệnh CLI có cho phép hỏi remote không?
2. Group Nexus có trỏ đúng hosted snapshot hoặc proxy snapshot member không?
3. Nếu SNAPSHOT đi qua **proxy** (remote Nexus khác), `Maximum Metadata Age` và Negative Cache còn hiệu lực không?
4. Phiên bản Nexus có vấn đề merged metadata của group không?
5. Version thực sự đã được publish/permission OK ở upstream chưa?

**Đừng gọi tất cả là “Nexus cache lỗi”** khi release mới có thể chưa được deploy vào đúng hosted, hoặc group chưa chứa repository.

### 5.3. Maven updatePolicy và CLI switches

Trong Maven POM hoặc profile settings, repository releases/snapshots có thể khai báo `updatePolicy`:

| Giá trị updatePolicy | Ý nghĩa |
|---|---|
| `always` | Mỗi khi Maven cần kiểm tra, hỏi remote thay vì chờ |
| `daily` | Kiểm tra theo chu kỳ một ngày (thường là mặc định) |
| `interval:15` | Kiểm tra sau khoảng 15 phút |
| `never` | Không tự kiểm tra cập nhật theo policy đó |

`updatePolicy` này là **quyết định phía Maven client**, khác `Maximum Metadata Age` của **Nexus proxy**. Các điều kiện khác như local repository đã có artifact, origin tracking, offline mode và group cache vẫn ảnh hưởng kết quả.

| Lệnh Maven | Tác dụng thực tế |
|---|---|
| `mvn -U verify` | Buộc kiểm tra **release còn thiếu** và **SNAPSHOT mới** trên remote theo CLI Maven 3.9.x |
| `mvn -o verify` | Chạy **offline**; chỉ dùng artifact local hợp lệ, không gọi Nexus |
| `mvn -nsu verify` | Không cập nhật SNAPSHOT trong lượt chạy |
| `mvn clean` | Dọn output build (thường `target/`); **không xóa** local `.m2/repository` |
| `mvn dependency:purge-local-repository` | Xóa có kiểm soát các dependencies local của project, mặc định cố resolve lại |
| `mvn -Dmaven.repo.local=/path/new-repo verify` | Dùng local repo riêng cho lượt build; hữu ích để chẩn đoán cold client |

**`-U` không phải “clear cache”.** Nó không xóa các JAR release đã có hay vô hiệu hóa Nexus negative cache. Nếu Nexus đang trả 404 do Not Found Cache, Maven ép thử lại vẫn có thể nhận đúng 404 đó.

**`-o` không có nghĩa “dùng cache Nexus nhưng bỏ qua Maven Central”.** Khi offline, Maven không gọi Nexus luôn. Một runner local trống sẽ fail ngay cả khi Nexus proxy đã có dependency.

Nguồn: [Maven CLI Options](https://maven.apache.org/ref/3.9.8/maven-embedder/cli.html), [Maven Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html).

## 6. Chuẩn hóa Nexus Maven group trong settings.xml

Giả sử:

- Nexus base URL: `https://nexus.example.internal`.
- `maven-public`: group chứa hosted releases, snapshots và proxy Maven Central theo nhu cầu.
- Account đọc chỉ có `browse/read` tại group; account publish khác có `add` vào hosted.

Cấu hình `settings.xml` mẫu cho developer hoặc CI:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-read</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>
</settings>
```

**Giải thích:**

- `mirrorOf=*` điều hướng Maven remote repository requests qua group; chỉ dùng khi group bao gồm tất cả nguồn cần dùng, tránh phá trường hợp repository đặc thù.
- `server.id` phải trùng `mirror.id` (`nexus-read`) để Maven tìm đúng credential.
- Token/secret phải được CI inject an toàn, không commit vào Git hoặc in ra console.
- Cấu hình mirror không tự làm trống .m2: artifact cached trước khi chuyển sang Nexus vẫn có thể được Maven dùng lại theo quy tắc Resolver/origin.
- Với Maven 4 và cấu hình project `.mvn/settings.xml`, cần phân biệt setting nào được phép khai báo ở cấp project; secret/user settings nên được giữ riêng ở runner.

### 6.1. Cách kiểm tra đường remote Maven thực sự sử dụng

Trong project kiểm thử, chạy:

```bash
# Đọc effective settings để kiểm tra mirror và localRepository.
mvn -B -ntp -s ci-settings.xml help:effective-settings

# Quan sát resolve dependency; bật debug ở lab nếu cần.
mvn -B -ntp -s ci-settings.xml -X dependency:tree
```

**Cảnh báo vận hành:** `help:effective-settings` và `-X` có thể in thông tin môi trường/cấu hình và log rất lớn. Chỉ chạy với file settings test, kiểm tra dữ liệu nhạy cảm trước khi chia sẻ output; không đưa log chưa lọc vào ticket công khai.

Điều cần tìm trong log:

- Maven có đang dùng **đúng settings file** và đúng local repository không?
- URL download/plugin đã được mirror về `maven-public` chưa?
- Có `Downloading from nexus-read`, `Downloaded from ...` hoặc báo lỗi prior attempt cached in local repository không?
- Nếu Maven không gọi HTTP, có thể nó đã dùng local artifact hoặc đang offline.
- Nếu Maven gọi Nexus nhưng Nexus không gọi upstream, có thể proxy cache còn hợp lệ hoặc negative cache được áp dụng.

## 7. Mô hình thời gian: tại sao hai client thấy hai kết quả?

Giả sử một tổ chức xây library `com.acme:billing-api:3.0.0-SNAPSHOT`. Có hai máy:

- Developer A đã tải SNAPSHOT hôm qua; `~/.m2/repository` có POM/JAR/metadata cũ.
- Runner B là ephemeral, mỗi job có local repository trống.
- Nexus `maven-public` chứa hosted snapshot vừa được publish; hoặc proxy tới upstream Nexus khác.

| Thời điểm | Sự kiện | Developer A | Runner B |
|---|---|---|---|
| 08:00 | Bản SNAPSHOT #10 đã có | .m2 lưu #10 | Chưa chạy |
| 09:00 | CI publish SNAPSHOT #11 | Client A chưa tự hỏi lại | Chưa có local cache |
| 09:05 | Cùng build bắt đầu | Có thể dùng #10 tùy updatePolicy/metadata | Hỏi Nexus vì local trống |
| 09:06 | Nexus group trả metadata | Nếu client có hỏi, phụ thuộc group/hosted/proxy cache | Có thể nhận #11 nếu Nexus thấy bản mới |
| 09:10 | Developer A chạy `-U` | Buộc client thử kiểm tra remote | Không liên quan nếu job đã xong |

Một client có thể “mới hơn” vì cold cache, không phải Nexus phục vụ tùy ý. Nếu Nexus proxy còn stale, **cả A và B** có thể nhận bản cũ dù chạy `-U` hoặc xóa local repo. Điều này cho thấy cần thử từng tầng độc lập.

### 7.1. Tình huống local negative cache

1. Maven local từng thử lấy một GAV chưa có, nhận lỗi và ghi file theo dõi `*.lastUpdated`.
2. Upstream hoặc hosted sau đó đã publish GAV này.
3. Maven vẫn báo lỗi cũ với nội dung tương đương “resolution will not be reattempted until update interval has elapsed”.
4. `-U` có thể khiến Maven thử lại, nhưng nếu Nexus proxy negative cache chưa hết TTL thì response vẫn 404.
5. Xử lý đúng là phân biệt **client còn chặn retry** hay **Nexus/server trả 404**, rồi mới chọn hành động.

### 7.2. Tình huống local có artifact do `mvn install` tạo

Một developer chạy `mvn install` bản `com.acme:billing-api:3.0.0` trước khi server hosted nhận release chính thức. Local repo có artifact do build trên máy developer. Build ở chính máy này có thể dùng artifact đó thay vì binary do CI publish.

Đây là khác biệt quan trọng: local repository **không chỉ là cache từ Nexus**. Để xác minh binary phát hành, dùng một **local repo mới/cách ly** hoặc so checksum theo nguồn đáng tin, tránh kết luận “Nexus đã phục vụ bản đúng” chỉ vì một máy build thành công.

## 8. Chẩn đoán từng tầng mà không xóa dữ liệu diện rộng

Dùng quy trình theo thứ tự an toàn từ ít tác động đến nhiều tác động.

```mermaid
flowchart TD
  A["Build tải thiếu/cũ một Maven GAV"] --> B["Xác nhận GAV, version, Maven settings/mirror"]
  B --> C["Kiểm tra local .m2, Maven offline/updatePolicy"]
  C --> D["Thử local repository mới chỉ trên máy test"]
  D --> E{"Local mới lấy đúng artifact?"}
  E -->|Có| F["Khoanh vùng cache/origin/failure ở .m2 cũ"]
  E -->|Không| G["GET trực tiếp Nexus group với đúng account"]
  G --> H{"GET group đúng artifact?"}
  H -->|Có| I["Xem Maven settings, quyền, URL, metadata"]
  H -->|Không| J["Kiểm tra group members / hosted hoặc proxy"]
  J --> K["Kiểm tra Nexus proxy TTL, negative cache, upstream"]
  K --> L["Nếu phù hợp: invalidate đúng proxy, thử lại"]
```

### Bước 1 — xác minh tọa độ và nguồn mong muốn

Ghi **`groupId:artifactId:version:packaging[:classifier]`**, ví dụ:

```text
com.acme:billing-api:2.5.1:jar
```

Kiểm tra:

- POM `dependencyManagement`, BOM, parent, transitive dependency và plugin dependency có đang thay version thực tế không?
- Có **`-SNAPSHOT`** hay release immutable?
- Endpoint là `maven-public` group, `maven-releases` hosted, `maven-snapshots` hosted hay `maven-central` proxy?
- Content selector, role hoặc group member có thể che giấu component không?
- Client đang offline hay có mirror khác override không?

### Bước 2 — đọc hiện trạng local, chưa xóa

Ví dụ Unix/Linux:

```bash
# Chỉ đọc thông tin các file liên quan tới GAV đang điều tra.
ls -la "$HOME/.m2/repository/com/acme/billing/billing-api/2.5.1/"
# Nếu cần, xem file marker và metadata. Nội dung có thể khác theo phiên bản Maven.
```

Không dùng `rm -rf ~/.m2` như bước đầu tiên. Xóa cả `.m2` có thể mất `settings.xml`, certificates/tooling config, credentials và artifacts `mvn install` chưa publish.

**Windows PowerShell** dùng:

```powershell
Get-ChildItem "$env:USERPROFILE\.m2\repository\com\acme\billing\billing-api\2.5.1" -Force
```

### Bước 3 — thử với local repository mới, độc lập

Trong một project test có sẵn POM/settings và quyền đọc:

```bash
# Linux: tạo một đường local repository riêng cho phép thử.
TEST_REPO="$(mktemp -d)"
mvn -B -ntp -s ci-settings.xml \
  -Dmaven.repo.local="$TEST_REPO" \
  dependency:tree
```

**Kết quả diễn giải:**

- Local repo mới build **đúng** trong khi local cũ build **sai**: nhiều khả năng stale artifact/metadata/origin/failure state phía client.
- Cả hai cùng **sai**: cần kiểm tra Maven settings/URL, Nexus group, proxy/hosted hoặc upstream.
- Local mới fail vì thiếu plugin hoặc bị network policy chặn: chưa thể kết luận cache server; cần đọc log chính xác.

Phép thử cold client có thể tải rất nhiều dependency/plugin, tốn băng thông và I/O. Chạy trong môi trường test hoặc ở thời gian được phép; không dùng lệnh này để xóa dữ liệu cũ.

### Bước 4 — dùng Maven -U có chủ đích

```bash
# Khuyến khích cho SNAPSHOT mới hoặc release từng báo missing.
mvn -B -ntp -s ci-settings.xml -U dependency:tree
```

Theo Maven 3.9 CLI, `-U` buộc kiểm tra remote cho **missing releases** và **updated snapshots**. Nó **không** tự xóa artifact đã tải và không bypass TTL của Nexus. Nếu dùng Nexus proxy và upstream vừa publish mới, kiểm tra cache Nexus khi `-U` chưa đủ.

### Bước 5 — purge có chọn lọc local repository

Maven Dependency Plugin có goal được hỗ trợ:

```bash
# Ví dụ lab: làm mới dependency trực tiếp có tên/namespace chỉ định.
mvn -B -ntp -s ci-settings.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository \
  -Dinclude=com.acme:billing-api \
  -DresolutionFuzziness=version \
  -DreResolve=true
```

Lệnh sẽ xóa artifact trong **local repository của job hiện tại**, sau đó mặc định re-resolve. `include` giới hạn theo `groupId:artifactId`; `resolutionFuzziness=version` điều khiển mức xóa. **Vẫn cần xem dependency tree thực tế**: plugin không thể biết một file thủ công bất kỳ trong .m2 là dữ liệu bạn muốn giữ.

Với parent POM/plugin không nằm trong dependency graph hiện tại, tài liệu Maven còn có `-DmanualInclude=...` và `-DreResolve=false`. Không kết hợp `manualInclude` với `include/exclude` vì mục đích khác nhau.

Phiên bản plugin `3.11.0` trong ví dụ là phiên bản tài liệu Apache Maven được đối chiếu; khi dùng môi trường doanh nghiệp, hãy pin version đã được kiểm thử với Maven/JDK của đội.

**Ưu tiên:** thử local repo mới trước khi purge/can thiệp trạng thái của máy developer. Purge local không thể sửa dữ liệu bị thiếu/sai tại hosted, Nexus group hay upstream.

### Bước 6 — dùng HTTP GET để tách Maven client khỏi Nexus

Ví dụ lấy file POM của một release **đã xác nhận tồn tại**:

```bash
# NEXUS_URL và NEXUS_NETRC đã được cấp an toàn.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -o /dev/null \
  -w 'HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n' \
  "$NEXUS_URL/repository/maven-public/com/acme/billing/billing-api/2.5.1/billing-api-2.5.1.pom"
```

Lưu ý:

- `curl` **không đi qua Maven local repository**; nó trực tiếp kiểm tra URL Nexus.
- Nếu group trả 200 và đúng POM, nhưng Maven fail, kiểm tra mirror, credentials, local failure state, update policy và dependency transitive.
- Nếu group trả 404, thử **direct hosted hoặc proxy member** tương ứng bằng identity đủ quyền; nếu direct hosted 200 nhưng group 404, lỗi có thể do group membership, quyền hoặc metadata.
- Nếu proxy member 404 nhưng upstream đã có, xem cache ages, Negative Cache và trạng thái proxy remote.
- HTTP 200 từ endpoint không bảo đảm JAR đúng checksum/version; khi điều tra sai nội dung, so checksum và metadata, không chỉ status.

**Quan trọng:** GET vào proxy có thể gây **cache miss fetch** và ghi artifact lên Nexus nếu chưa cache. Đây là thay đổi dữ liệu cache thông thường; không dùng nó để tuyên bố đã đo trạng thái thuần read-only của server.

### Bước 7 — invalidate đúng proxy khi có đủ bằng chứng

Quản trị viên Nexus mở **Settings → Repositories → proxy liên quan → Invalidate Cache** khi chứng cứ cho thấy metadata stale hoặc negative cache, rồi thử lại với Maven client mới/`-U` nếu cần.

Trước khi invalidate group, đánh giá tải ở upstream và ảnh hưởng toàn bộ member. Đây **không** phải bước đầu tiên khi một developer có .m2 cũ. Không xóa cache blob, component hoặc chạy cleanup để xử lý lỗi metadata một cách mù quáng.

## 9. Bảng quyết định: cache nào phải xử lý?

| Triệu chứng | Kiểm tra phân biệt | Cách xử lý phù hợp |
|---|---|---|
| Developer A lỗi, CI runner mới build được | So local repo, `*.lastUpdated`, `settings.xml` và Maven version | Thử `-U`, local repo tạm, purge có chọn lọc |
| Maven nói lần lỗi trước đã được cache | Có `*.lastUpdated`, log chỉ retry sau interval | `-U` hoặc chờ update policy; sau đó kiểm tra Nexus nếu vẫn 404 |
| Local cũ và local mới đều nhận 404 từ Nexus proxy | GET group/proxy và kiểm tra remote | Xác minh upstream; xem Negative Cache/TTL, invalidate proxy khi hợp lý |
| Upstream vừa có version nhưng Nexus chưa thấy | Proxy metadata age, Not Found Cache; metadata group | Chờ TTL hoặc invalidate đúng nơi, kiểm tra Nexus version |
| SNAPSHOT mới đã deploy vào hosted nhưng consumer còn bản cũ | Local Maven SNAPSHOT update + group member + metadata | `-U` với client, xác minh group/hosted trước khi sửa server |
| Direct hosted đọc được nhưng group 404 | Group membership, thứ tự và quyền | Sửa cấu hình group theo quy trình; không xóa .m2 hàng loạt |
| Máy developer build thành công, runner fail vì thiếu artifact | Developer từng `mvn install` nhưng chưa publish | Publish bản chính thức vào hosted và consume qua group |
| `mvn -o` fail dù Nexus cache nóng | Local repo client thiếu plugin/dependency | Preload local hoặc cho phép online trước; `-o` không gọi Nexus |
| `mvn clean` không làm dependency tải lại | `clean` chỉ dọn `target/` | Dùng local repo mới/purge nếu thực sự cần |
| Invalidate Cache trên Nexus không đổi JAR local cũ | .m2 còn file JAR đã dùng | Làm mới phía client theo policy, không đoán Nexus hỏng |
| Invalidate Nexus nhưng JAR cache server vẫn còn | Invalidate chỉ hết hạn, không xóa binary | Đúng thiết kế; nếu cần sửa release đã bị ghi đè, dùng phiên bản mới và quy trình artifact integrity |
| Cùng GAV trả binary khác ở hai môi trường | Origin tracking, group order, namespace collision, repository mirror | So GAV + SHA-256, effective settings và group membership |
| Cache CI tăng vô hạn | Runner cache có quá nhiều phiên bản local, plugin, snapshot | Thiết kế TTL/quota/key cho CI cache; không đụng blob server |
| Proxy blob store đầy | Nexus cache, retention và dung lượng server | Điều chỉnh cleanup policy phù hợp proxy và storage capacity, không xóa .m2 để chữa disk Nexus |

## 10. Cache trong CI/CD: tăng tốc nhưng vẫn tái lập được build

### 10.1. Ephemeral runner và shared runner

| Kiểu runner | Maven local repo | Hệ quả |
|---|---|---|
| **Ephemeral** (container/pod mới mỗi job) | Trống nếu không restore cache | Phải tải dependency từ Nexus; Nexus proxy giảm tải upstream |
| **Ephemeral + CI cache** | Restore từ artifact/cache store CI | Nhanh hơn, nhưng có thể mang theo stale metadata, lock và file lỗi |
| **Persistent self-hosted runner** | `.m2` tồn tại qua nhiều job | Tiết kiệm tải, nhưng cần quản trị disk, quyền file và tránh tranh chấp |
| **Runner chung nhiều repo/team** | Có thể share local repo hoặc dùng volume | Nguy cơ lẫn namespace, file permissions, race condition hoặc cache poisoning; cân nhắc cách ly |

**Không dùng chung writable .m2 giữa nhiều process/container** nếu chưa có cơ chế lock và chiến lược hỗ trợ của Maven/Resolver. Cùng một artifact đang tải hoặc bị purge bởi job khác có thể gây lỗi ngẫu nhiên. Với runner đa tenant, ưu tiên **local repo riêng theo job/nhóm tin cậy** và cache CI được quản lý; server Nexus vẫn cung cấp cache dùng chung qua HTTP.

### 10.2. Chiến lược cân bằng tốc độ và tính ổn định

1. **Nexus group** là URL remote thống nhất cho Maven/Gradle; kiểm soát nguồn public/private bằng proxy/hosted, quyền và thành viên.
2. **Cache Maven CI** phục vụ tốc độ cục bộ; đặt key theo OS/JDK/Maven version và chính sách dependency nếu cần. Không dùng chung secret settings.xml trong gói cache.
3. **Release immutable** và version cố định; thay đổi artifact phải phát hành GAV mới. Tránh dynamic version/LATEST/RELEASE tùy tiện.
4. **SNAPSHOT** chỉ dùng ở nhánh thử nghiệm; xác nhận policy làm mới, giảm thời gian cache nếu cần phản hồi nhanh nhưng cân nhắc request lên proxy.
5. **Kiểm thử cold client định kỳ** (Maven local repo mới) để bảo đảm build không chỉ thành công nhờ artifact `mvn install` trên một runner.
6. **Giám sát cả hai tầng**: cache size của CI, số download từ Nexus, hit/miss proxy, request 404, upstream latency, blob store usage, thời gian build.
7. **Không cache credentials**; cấp qua CI secret manager, rotate/revoke và lọc log/debug trước khi lưu artifact.
8. **Tách quyền đọc/ghi**: Maven build đọc qua group, publisher deploy lên hosted đúng repository. Không dùng admin account cho pipeline.

### 10.3. Quy trình kiểm tra cache trong sự cố production

Khi một pipeline release báo “dependency không tìm thấy”, ghi lại:

```text
Ngày giờ, múi giờ: _________________________________________
CI job/run, Maven/Java version: ____________________________
GAV/type/classifier bị lỗi: ________________________________
Local repository thực dùng: ________________________________
Local repo persistent hay restored từ CI cache: ____________
Maven settings.xml path, mirror URL và server ID: __________
Chính sách Maven updatePolicy / offline / -U: ______________
Lần thử trên local repo mới: _______________________________
HTTP GET trên Nexus group: _________________________________
Direct hosted/proxy GET (nếu được phép): ___________________
Proxy remote URL và trạng thái kết nối: _____________________
Metadata Max Age / Component Max Age: ______________________
Negative Cache TTL / có hit 404 trước đó: __________________
Group members và thứ tự: ___________________________________
Checksum artifact kỳ vọng/thực tế (nếu có): ________________
Hành động ở client hay Nexus / owner: ______________________
Kết quả đọc lại và thời gian: ______________________________
```

Biên bản này giúp tránh “sửa cả Nexus” khi lỗi chỉ ở một .m2 cá nhân và tránh xóa cache trên hàng trăm runner khi lỗi nằm ở một proxy/gateway.

## 11. Bốn bài thực hành kiểm chứng cơ chế

### Bài thực hành A — cold Maven, warm Nexus

**Tiền đề:** Nexus `maven-central` proxy đã cache một GAV hợp lệ như `junit:junit:4.13.2` từ lần tải trước. CI runner test có Internet ra Nexus và quyền read group.

1. Tạo local repo test mới và chạy Maven resolve qua `maven-public`.
2. Quan sát Maven tải JAR/POM vào local repo.
3. Chạy lại với cùng local repo: Maven có thể dùng file local, ít request hơn.
4. Dùng một local repo test khác: Maven lại gọi Nexus; proxy đã warm nên thường không cần tải upstream.
5. So thời gian, HTTP logs và bytes truyền thay vì chỉ nhìn `BUILD SUCCESS`.

**Kết luận cần chứng minh:** hai local repo độc lập có thể dùng **chung Nexus proxy cache** trên server.

### Bài thực hành B — stale local negative result

1. Trên repository lab, thử resolve một GAV chưa publish và ghi nhận response/`*.lastUpdated`.
2. Publish cùng GAV qua Maven hosted release **được phép** và bảo đảm group có hosted member.
3. Trên client cũ, chạy lại để xem Maven có còn giữ failure state không.
4. Thử `-U` và một local repo mới; so với GET trực tiếp Nexus group.
5. Không invalidate Nexus nếu GET group đã trả đúng component mới.

**Kết luận:** Maven local có thể giữ **lịch sử thử tải thất bại**, không chỉ file JAR/POM.

### Bài thực hành C — Not Found Cache phía Nexus proxy

1. Dùng một **upstream Nexus lab** và một Nexus proxy lab, chọn artifact chưa có.
2. Gọi GET artifact qua proxy để tạo negative cache.
3. Publish GAV này lên **upstream lab**, giữ nguyên GAV.
4. Gọi lại proxy trước khi TTL hết; kiểm tra logs/response.
5. Invalidate **đúng proxy**, gọi GET lại; xem có tải được artifact không.
6. So sánh với local Maven mới để loại trừ local failure state.

**Kết luận:** xóa local Maven không tự loại bỏ **negative cache trên Nexus**.

### Bài thực hành D — SNAPSHOT và metadata

1. Publish `1.0.0-SNAPSHOT` #1 vào upstream/hosted lab.
2. Dùng Maven client A tải SNAPSHOT, ghi lại timestamped build.
3. Publish SNAPSHOT #2; dùng client A với/không `-U`, client B local rỗng.
4. Nếu có proxy giữa client và upstream, đo cache metadata age; nếu qua group, kiểm tra merged metadata/group members.
5. Ghi bản nào được resolve và nguyên nhân theo tầng.

**Kết luận:** SNAPSHOT cần quản trị cả **Maven updatePolicy** lẫn **Nexus metadata freshness**. Không cố tình redeploy cùng release để mô phỏng SNAPSHOT.

## 12. Những hiểu nhầm phải tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Nexus cache nằm trong thư mục .m2 của developer.” | .m2 là local repository **trên client**, Nexus proxy cache nằm **trên server**. |
| “Xóa .m2 sẽ xóa artifact khỏi Nexus.” | Xóa local chỉ buộc Maven tải lại khi cần; blob/cache server không bị thay đổi. |
| “Invalidate Cache Nexus sẽ xóa mọi JAR đã cache.” | Invalidate hết hạn metadata/component ages và negative cache, **không xóa binary**. |
| “mvn clean làm mới dependency.” | `clean` dọn output project, không xóa Maven local repository. |
| “mvn -U làm Nexus hỏi lại Maven Central bất chấp cấu hình.” | `-U` tác động lên quyết định Maven; Nexus vẫn áp cache age và negative cache. |
| “mvn -o sẽ lấy dependency từ Nexus đang ở LAN.” | Offline chặn mọi remote request, kể cả Nexus nội bộ. |
| “Repo local chứa mọi thứ đều tải từ Nexus.” | `mvn install` cũng ghi artifact được build nội bộ vào local. |
| “Nếu curl tới Nexus trả 200 thì Maven nhất định resolve đúng.” | Maven còn settings, mirror, coordinates, metadata, authentication và local state. |
| “Nếu group trả 404 thì proxy luôn sai.” | Group có thể thiếu member, sai quyền, sai GAV hoặc upstream chưa có dữ liệu. |
| “Metadata Max Age=0 là thuốc chữa mọi stale package.” | Còn Maven local policy, negative cache, group metadata, remote behavior và Nexus version. |

### 12.1. Trường hợp đặc biệt: merged Maven metadata trên một số bản Nexus

Sonatype ghi nhận trong release notes rằng một số bản **Nexus Repository 3.90.x–3.92.x** có lỗi khiến **Maven group có proxy trực tiếp** tiếp tục trả merged `maven-metadata.xml` cũ, ngay cả khi proxy metadata age bằng 0. Hướng khắc phục là **nâng lên 3.93.0 hoặc mới hơn**; trong lúc chưa nâng, admin có thể invalidate group cache sau upstream deployment.

Đây là ví dụ vì sao phải kiểm tra **phiên bản Nexus** khi cả Maven local cache lẫn cấu hình TTL trông hợp lý nhưng SNAPSHOT vẫn cũ. Không áp dụng workaround này cho mọi version mà không kiểm tra symptoms và release notes.

Nguồn: [Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html).

## 13. Câu hỏi tự kiểm tra

1. Maven client sử dụng `~/.m2/repository` để làm gì? File `~/.m2/settings.xml` có phải cache không?
2. Vì sao một CI runner local trống vẫn tải dependency nhanh khi nhiều developer đã từng build qua Nexus?
3. Phân biệt `mvn install` và `mvn deploy` về nơi artifact được ghi.
4. Một developer build thành công với GAV chưa từng publish trên Nexus. Có thể do điều gì trong .m2?
5. `-U` và `Invalidate Cache` lần lượt tác động ở tầng nào?
6. Nếu Nexus đã cache 404 cho package chưa có, xóa .m2 có giúp lấy ngay version vừa publish không?
7. Tại sao `-o` có thể fail dù Nexus proxy đã có đủ artifact?
8. Khi nào nên dùng `Maximum Component Age=-1`? Khi nào metadata age thấp sẽ hợp lý hơn?
9. Vì sao cùng tọa độ SNAPSHOT có thể resolve ra binary khác giữa hai thời điểm dù không sửa POM?
10. `dependency:purge-local-repository` có thay đổi dữ liệu Nexus hosted/proxy hay không?
11. Direct hosted GET 200 nhưng group GET 404; bạn kiểm tra các yếu tố gì trước?
12. Dùng cache CI chia sẻ giữa nhiều job có lợi ích và rủi ro gì?
13. Để chứng minh issue nằm tại Maven local repository, cần những phép thử độc lập nào?
14. Release bị redeploy cùng version làm ảnh hưởng gì đến tính tái lập của build và cache hai tầng?
15. Khi gặp stale `maven-metadata.xml`, vì sao cần kiểm tra Nexus version trước khi chỉnh cache TTL?

## 14. Tài liệu chính thức đối chiếu

Các nguồn dưới đây giải thích hành vi ở **hai hệ thống khác nhau**. Khi Maven hoặc Nexus nâng cấp, kiểm tra lại tài liệu đúng phiên bản và schema hiện hành.

1. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) — local/remote repository, cơ chế dùng cache và offline.
2. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — `localRepository`, `settings.xml`, mirror, servers và credentials.
3. [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html) — vị trí local repository, cách cấu hình ở client.
4. [Apache Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html) — Enhanced Local Repository Manager, cache origin và dữ liệu do install.
5. [Apache Maven — CLI Options](https://maven.apache.org/ref/3.9.8/maven-embedder/cli.html) — `-U`, `-o`, `-nsu` và debug.
6. [Apache Maven Dependency Plugin — purge-local-repository](https://maven.apache.org/plugins/maven-dependency-plugin/purge-local-repository-mojo.html) — cách purge và re-resolve dependencies có chọn lọc.
7. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group và server cache.
8. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Component/Metadata Age và Negative Cache.
9. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html) — Invalidate Cache và tác động với group/proxy.
10. [Sonatype Support — Proxy Repository Cache Settings](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting) — cách chọn age/TTL theo workload.
11. [Sonatype Support — Troubleshooting Artifact Download Failures](https://support.sonatype.com/hc/en-us/articles/23865666617747-Repository-Troubleshooting-Artifact-Download-Failures) — NFC, group, 404 và nguyên nhân.
12. [Sonatype Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html) — lỗi stale merged Maven metadata đã sửa trong 3.93.0.

> **Tiêu chí đạt:** khi một dependency thiếu hoặc cũ, chỉ rõ **cache Maven local**, **Nexus proxy/group**, **hosted** hay **upstream** là nơi cần kiểm tra; chọn hành động tối thiểu và chứng minh kết quả bằng GAV, metadata, HTTP response và checksum, thay vì xóa hàng loạt cache.
