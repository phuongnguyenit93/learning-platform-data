# Tạo group làm endpoint tải phụ thuộc dùng chung trong Sonatype Nexus Repository

## Mục tiêu bài học

Trong một hệ thống DevOps có nhiều dự án Java, các Maven build thường sử dụng đồng thời thư viện **nội bộ**, thư viện **bên ngoài** và đôi khi cả bản **SNAPSHOT** đang phát triển. Nếu mỗi dự án tự cấu hình hàng loạt repository URL, việc quản trị nguồn dependency, phân quyền, cache và thay đổi hạ tầng sẽ dễ sai lệch.

Bài học thuộc chương **Kho Maven** hướng dẫn tạo **Maven group repository** trên **Sonatype Nexus Repository** làm điểm truy cập đọc phụ thuộc dùng chung, từ cấu trúc hosted/proxy/group, cách cấu hình `settings.xml`, đến kiểm thử từ CI/CD và xử lý sự cố.

Sau bài học, bạn có thể:

1. Giải thích vì sao Maven group giúp chuẩn hóa endpoint tải dependency và Maven plugin cho nhiều pipeline.
2. Thiết kế nhóm repository **release**, **snapshot**, **proxy Maven Central** và **group** phù hợp môi trường development/production.
3. Tạo Maven group bằng giao diện Nexus, chọn member và kiểm tra thứ tự phân giải.
4. Chuyển Maven client sang endpoint group bằng `settings.xml` mà không làm sai đường publish artifact.
5. Phân biệt vấn đề do Maven mirror, snapshot policy, local cache, proxy/upstream, quyền hoặc repository member.
6. Viết kịch bản kiểm thử khả năng tải dependency Maven từ một endpoint chung, kể cả khi upstream lỗi hoặc có tọa độ trùng nhau.

> **Phạm vi phiên bản:** Ví dụ mô tả mô hình **Maven 2 repository** của Nexus Repository 3. Tên màn hình, các thuộc tính repository, tác vụ cache và cách triển khai authentication có thể thay đổi theo phiên bản/edition. Hãy kiểm tra giao diện hoặc tài liệu của phiên bản đang vận hành trước khi dùng trong production.

## 1. Bài toán: nhiều nguồn Maven, một nơi đọc

Giả sử công ty xây ba ứng dụng Java:

- Ứng dụng A dùng JAR `vn.example.platform:common-utils:2.3.0` do nhóm platform phát hành.
- Ứng dụng B cần `org.apache.commons:commons-lang3:3.14.0` từ Maven Central.
- Ứng dụng C ở môi trường dev dùng `vn.example.platform:common-utils:2.4.0-SNAPSHOT`.

Nếu cấu hình riêng từng URL hosted/proxy trong mỗi `pom.xml`, sau này thay hostname Nexus hoặc cấm truy cập trực tiếp ra Internet sẽ phải sửa hàng loạt dự án. Không có một endpoint thống nhất cũng khiến khó xác nhận build đang lấy dependency từ nguồn nào.

**Giải pháp:** tạo group repository đọc, chẳng hạn `maven-public`, chứa Maven hosted release và Maven proxy; tạo thêm `maven-dev` khi cần đưa hosted snapshot vào đường đọc của các build phát triển.

```mermaid
flowchart LR
    D["Maven developer/CI production"]
    T["Maven build development"]
    P["Group: maven-public"]
    G["Group: maven-dev"]
    HR["Hosted: maven-releases"]
    HS["Hosted: maven-snapshots"]
    PX["Proxy: maven-central-proxy"]
    UP["Maven Central"]

    D -->|"resolve dependencies / plugins"| P
    T -->|"resolve including snapshots"| G
    P --> HR
    P --> PX
    G --> HS
    G --> HR
    G --> PX
    PX -->|"cache miss / refresh theo chính sách"| UP
```

Một build chỉ cần biết **URL group dùng để đọc**; Nexus tìm nội dung qua member phù hợp. Dữ liệu nhị phân vẫn nằm ở hosted hoặc proxy cache, và metadata/component/asset được Nexus quản lý theo định dạng Maven. Group không tạo bản sao độc lập chứa mọi JAR của các member.

### 1.1. Hosted, proxy và group có vai trò khác nhau

| Kiểu repository | Vai trò | Ví dụ trong bài | Client thường làm gì? |
| --- | --- | --- | --- |
| **Hosted** | Lưu JAR/POM do tổ chức publish | `maven-releases`, `maven-snapshots` | CI **deploy** artifact vào hosted; các build khác **download** |
| **Proxy** | Truy cập/cache repository bên ngoài | `maven-central-proxy` | Maven đọc dependency qua Nexus; proxy tải từ upstream khi cần |
| **Group** | Tổng hợp đường **đọc** của nhiều Maven repository thành viên | `maven-public`, `maven-dev` | Maven dùng **một URL** để phân giải dependency và plugin |

Một cấu hình thực tế thường là **publish vào hosted, đọc qua group**. Cấu hình group làm endpoint `mvn deploy` không phải mặc định khuyến nghị; nếu một tính năng ghi qua group được phiên bản cụ thể hỗ trợ thì phải xác minh điều kiện và member ghi đích, không suy diễn từ khả năng đọc.

### 1.2. Lợi ích và giới hạn

Lợi ích thường thấy:

- Giảm URL phải cấu hình trong `settings.xml` và CI.
- Dễ chuyển upstream mà không đổi mọi `pom.xml`.
- Chuẩn hóa nơi các build kéo thư viện Maven và plugin.
- Dùng được proxy cache để hạn chế tải lặp từ Maven Central.
- Có thể xây nhóm đọc theo chính sách development/production.
- Dễ gắn quyền truy cập, mạng, monitoring và quy tắc bảo vệ artifact vào dịch vụ chung.

Giới hạn cần nhớ:

- Group **không tự bảo đảm** dependency đáng tin cậy, không quét lỗ hổng thay công cụ bảo mật tương ứng.
- Group không tự khóa phiên bản dependency hay đảm bảo một bản release không bị ghi đè.
- Proxy không chứa toàn bộ Maven Central; artifact chưa cache có thể cần Internet.
- Khi các member chứa cùng tọa độ/path nhưng byte khác nhau, cần kiểm tra thứ tự phân giải và checksum để tránh dùng nhầm.
- Khi Nexus/group ngừng phục vụ, nhiều build dùng endpoint chung có thể cùng bị ảnh hưởng.

## 2. Thiết kế trước khi tạo repository

Đối với tổ chức có cả release và snapshot, một bố cục đề xuất:

| Tên repository | Loại Maven 2 | Chính sách version | Mục đích |
| --- | --- | --- | --- |
| `maven-releases` | hosted | **Release** | Đích publish bản phát hành ổn định của doanh nghiệp |
| `maven-snapshots` | hosted | **Snapshot** | Đích publish bản thử nghiệm đang phát triển |
| `maven-central-proxy` | proxy | **Release** hoặc cấu hình tương ứng upstream | Tải/cache dependency công khai đã cho phép |
| `maven-public` | group | Đọc release | Group cho CI build chính thức: releases + proxy |
| `maven-dev` | group | **Mixed** khi cần cả snapshot và release | Group dev: snapshots + releases + proxy |

Tên là ví dụ, có thể đổi theo quy tắc nội bộ. Phiên bản Nexus sẽ quyết định các lựa chọn **Version policy** (Release/Snapshot/Mixed), **Layout policy** và **Deployment policy** thực tế. Đối với nhóm chỉ đọc release, tránh thêm nguồn snapshot để giảm nguy cơ phụ thuộc vào bản chưa ổn định.

### 2.1. Nguyên tắc phân tách luồng đọc và ghi

```mermaid
flowchart TB
    APP["CI xây dựng ứng dụng"]
    REL["Job phát hành JAR/POM nội bộ"]
    SNAP["Job phát hành SNAPSHOT"]
    GROUP["Group Maven dùng chung (đọc)"]
    HOSTR["Hosted releases"]
    HOSTS["Hosted snapshots"]
    PROXY["Proxy Maven Central"]

    APP -->|"Maven dependency/plugin resolution"| GROUP
    GROUP --> HOSTR
    GROUP --> HOSTS
    GROUP --> PROXY
    REL -->|"mvn deploy release"| HOSTR
    SNAP -->|"mvn deploy snapshot"| HOSTS
```

Trong sơ đồ, `GROUP` có thể là `maven-public` hoặc `maven-dev`; `maven-public` **không** chứa snapshot. Sơ đồ chỉ biểu diễn các vai trò logic.

### 2.2. Tránh xung đột tên và phiên bản

Một artifact Maven được nhận diện chủ yếu bằng:

```text
groupId:artifactId:version[:packaging[:classifier]]
```

Ví dụ:

```text
vn.example.platform:common-utils:2.3.0
org.apache.commons:commons-lang3:3.14.0
```

Khi các member có cùng đường dẫn `groupId/artifactId/version` nhưng chứa nội dung khác nhau, group có thể phục vụ một nguồn không như dự định tùy cơ chế phân giải, thứ tự member, cache và phiên bản Nexus. Vì vậy:

- Dùng `groupId` nội bộ do tổ chức quản lý, không đặt tên trùng vô ý với namespace công khai.
- Quy định bản release không được bị thay thế tùy tiện; phân biệt SNAPSHOT.
- Cố định version dependency khi cần tính tái lập, kiểm soát BOM/lock strategy và lưu checksum.
- Kiểm thử một artifact có khả năng trùng trước khi thay đổi thứ tự group.
- Đánh giá nguy cơ **dependency confusion** khi kết hợp hosted và proxy public; group không tự xác thực uy tín package.

## 3. Điều kiện cần trước khi cấu hình

Môi trường thực hành cần:

1. Một Nexus Repository đã khởi động và có quyền quản trị repository.
2. Endpoint HTTP cục bộ cho lab hoặc HTTPS có DNS/chứng chỉ hợp lệ cho môi trường dùng chung.
3. Quyền truy cập đến Maven Central hoặc upstream khác theo chính sách tổ chức, nếu muốn thử proxy cache.
4. Một Maven client tương thích đã cài đặt; có thể kiểm tra bằng `mvn -version`.
5. Một project Maven mẫu có `pom.xml` và một dependency release công khai để thử download.
6. Ít nhất hai tài khoản hoặc vai trò: **người đọc** dependency và **CI publisher** đối với hosted nếu bài thực hành có publish.

Trong ví dụ dùng:

```text
Nexus HTTPS: https://nexus.example.internal

Hosted release URL:
https://nexus.example.internal/repository/maven-releases/

Hosted snapshot URL:
https://nexus.example.internal/repository/maven-snapshots/

Proxy Maven Central URL:
https://nexus.example.internal/repository/maven-central-proxy/

Group đọc release URL:
https://nexus.example.internal/repository/maven-public/

Group đọc development URL:
https://nexus.example.internal/repository/maven-dev/
```

Đây là hostname minh họa. Thay bằng endpoint thật được Nexus công bố; không mặc định DNS này tồn tại.

### 3.1. Lưu ý môi trường lab và production

Trong lab có thể dùng localhost và các artifact có thể xóa; production cần TLS, chứng chỉ được runner tin cậy, backup metadata/blob, storage đủ dung lượng, phân quyền tối thiểu, log và monitoring. Đừng dùng token quản trị để cấu hình các build hằng ngày. Một đường URL group hoạt động trên laptop không chứng minh CI runner ở subnet khác có DNS, TLS và route hợp lệ.

## 4. Bước 1 — Tạo Maven hosted cho release và snapshot

Trong Nexus Repository 3, vào khu vực quản trị **Repositories**, chọn tạo repository có định dạng **Maven 2 (hosted)**. Tên menu chính xác phụ thuộc phiên bản.

### 4.1. Hosted release

Thiết lập các trường tương ứng với:

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Name | `maven-releases` | Điểm upload bản release nội bộ |
| Maven version policy | Release | Không dùng cho phiên bản snapshot |
| Layout policy | Strict, nếu đáp ứng quy tắc công ty | Phát hiện path không đúng layout Maven thông thường |
| Deployment policy | Disable redeploy, khi phù hợp | Ngăn ghi đè release đã xuất bản |
| Blob store | Backend được hỗ trợ đã chọn | Lưu nội dung JAR/POM |
| Cleanup policy | Theo retention release được duyệt | Tránh xóa bản vẫn cần rollback |

Chính sách **Disable redeploy** hữu ích cho bản release cần bất biến. Cần xác minh điều kiện và nhãn trường trên phiên bản Nexus đang chạy; không coi đây là giải pháp duy nhất cho toàn vẹn artifact. Quyền CI vẫn phải giới hạn theo từng repository.

### 4.2. Hosted snapshot

Tạo `maven-snapshots` dạng **Maven 2 (hosted)** với Version policy phù hợp **Snapshot**. Snapshot thường có thể được cập nhật qua mỗi lần build và Maven có cơ chế snapshot metadata/timestamp. Chính sách deploy và retention nên khác release:

- Job build phát triển publish snapshot theo quyền được cấp.
- Group production không chứa hosted snapshot.
- Chọn thời gian giữ đủ cho debug và kiểm thử, đồng thời có cleanup tránh tích lũy không giới hạn.
- Không sử dụng snapshot như định danh phát hành production cần tái triển khai chính xác trong thời gian dài.

**Phân biệt:** một dependency có version kết thúc bằng `-SNAPSHOT` không được Maven tự động tải chỉ vì group chứa snapshot. Còn phụ thuộc vào cấu hình repository và chính sách snapshots của Maven client; phần 8 sẽ hướng dẫn kiểm tra.

## 5. Bước 2 — Tạo proxy đến Maven Central

Chọn **Maven 2 (proxy)** trong danh sách loại repository.

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Name | `maven-central-proxy` |
| Remote storage | `https://repo.maven.apache.org/maven2/` |
| Version policy | Release hoặc cấu hình tương ứng upstream |
| Blob store | Blob store hợp lệ, đã có dự toán dung lượng |
| Cache/metadata age | Theo phiên bản và kỳ vọng cập nhật |
| HTTP/HTTPS connectivity | Theo DNS, proxy outbound, firewall và chứng chỉ tổ chức |

**Ý nghĩa proxy:** khi Maven cần `org.apache.commons:commons-lang3:3.14.0`, Nexus kiểm tra nội dung và metadata cache. Nếu chưa có hoặc cần làm mới, proxy có thể yêu cầu upstream, sau đó phân phối cho client và cache theo chính sách.

Một số nhầm lẫn cần tránh:

- Tạo proxy không có nghĩa Nexus đã tải sẵn Maven Central.
- File JAR được cache không chứng minh metadata của mọi version luôn đầy đủ.
- Khi upstream lỗi, artifact chưa có trong cache có thể không tải được.
- Cache âm tính/metadata chưa hết hạn có thể khiến artifact mới chưa xuất hiện ngay; thay đổi TTL cần có lý do và kiểm chứng.
- Không tự đổi cấu hình proxy thành HTTP hoặc bỏ xác minh TLS để chữa lỗi kết nối.
- Cần kiểm tra điều khoản sử dụng và chính sách nguồn dependency được tổ chức cho phép.

**Kiểm tra nhanh:** dùng URL proxy để yêu cầu một JAR công khai đã biết (từ mạng có quyền truy cập). Sau đó thử lại qua group ở phần kế tiếp. Nếu URL proxy hoạt động nhưng group không hoạt động, kiểm tra membership, quyền và định dạng.

## 6. Bước 3 — Tạo Maven group làm endpoint đọc chung

Đây là bước trung tâm của bài học.

### 6.1. Tạo group cho build release

Trong giao diện quản trị Nexus:

1. Mở khu vực **Repositories** và chọn **Create repository**.
2. Chọn **Maven 2 (group)**.
3. Đặt tên `maven-public`.
4. Chọn **Maven version policy** phù hợp luồng release, và các thuộc tính khác theo bản Nexus.
5. Trong danh sách **Member repositories**, thêm `maven-releases` và `maven-central-proxy` (theo thứ tự đã được phê duyệt).
6. Lưu cấu hình, ghi nhận URL group do Nexus hiển thị.
7. Dùng tài khoản đọc để thử tải **một thư viện nội bộ** và **một thư viện công khai** qua chính URL group.

Ví dụ URL:

```text
https://nexus.example.internal/repository/maven-public/
```

Cơ chế group phân giải request qua các member, không lưu bản sao độc lập của mọi JAR. Nếu ngắt member `maven-releases`, artifact chỉ nằm trong member đó sẽ không còn được tìm qua group, dù blob của hosted chưa bị xóa.

### 6.2. Tạo group cho development cần snapshot

Lặp lại với group `maven-dev`, thêm các member:

```text
maven-snapshots       (hosted)
maven-releases        (hosted)
maven-central-proxy   (proxy)
```

Chọn Version policy phù hợp trường hợp đọc cả release và snapshot (thường là **Mixed** nếu được phiên bản Nexus cung cấp). Sắp thứ tự các member dựa trên nhu cầu thật và thử xung đột path/version.

**Điểm kiểm soát:** không thêm `maven-snapshots` vào `maven-public` chỉ vì một project production đang fail dependency snapshot. Nếu production cần bản này, nên phát hành release thích hợp sau kiểm thử hoặc xử lý quy trình package thay vì âm thầm nới rộng group.

### 6.3. Group member có thể ảnh hưởng kết quả build

Nếu hai member có cùng:

```text
com/example/shared/1.0.0/shared-1.0.0.jar
```

nhưng checksum khác nhau, request qua group không có đủ ngữ cảnh để nhận biết bản nào “đúng”. Thứ tự member và quy tắc phân giải/caching của format là yếu tố phải kiểm tra. Đối với metadata Maven (đặc biệt danh sách version/snapshot), hành vi có thể phức tạp hơn việc chỉ đọc một file.

Không thay thứ tự group trong production mà bỏ qua regression test về dependency và checksum. Đối với nội bộ/public, ưu tiên tránh trùng tọa độ ngay từ thiết kế.

## 7. Bước 4 — Cấu hình Maven `settings.xml` trỏ vào group

Một ứng dụng Maven thường đã có repository mặc định (Central) trong Maven Super POM. Cách tập trung đường truy cập cho nhiều dự án là cấu hình **mirror** trong `settings.xml` của developer/CI.

### 7.1. Ví dụ mirror cho build release

Tạo một file `settings.xml` dùng cho các pipeline release hoặc thiết lập tại `~/.m2/settings.xml` trên máy thử. Nội dung tối giản:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Giải thích:

- **`id`** là định danh mirror. Nếu mirror cần xác thực, `<server>` tương ứng trong settings phải có **`id` trùng chính xác**.
- **`mirrorOf=external:*`** định tuyến những repository bên ngoài phù hợp đến Nexus group, thường bao gồm Central và plugin repositories dùng đường bên ngoài. Không tự ý dùng cùng cấu hình cho repository file/localhost hoặc những ngoại lệ đặc biệt khi chưa kiểm tra.
- **`url`** trỏ vào **group đọc**; CI build và developer nhất quán một endpoint.
- File này không định nghĩa nơi deploy release. Việc publish có cấu hình khác.

**Cần hiểu chính xác:** mirror chỉ **thay URL được Maven chọn cho một repository đã được biết đến**. Nó không tự khai báo repository snapshots, không tự bật quyền dùng SNAPSHOT và không tự giải quyết mọi repository được định nghĩa ngoài Maven (ví dụ Gradle có hệ thống cấu hình riêng).

Nếu bạn muốn mirror tất cả repository được Maven biết đến, `mirrorOf=*` có phạm vi rộng hơn. Hãy cân nhắc các repository đặc biệt và chính sách nguồn tin cậy trước khi thay đổi; `external:*` thường là ví dụ an toàn hơn cho việc bắt đầu gom các nguồn bên ngoài.

### 7.2. Nếu group yêu cầu đăng nhập

Maven lưu cấu hình xác thực bằng một mục `<server>` có `id` khớp **ID mirror**. Có thể dùng biến môi trường được CI nạp tại runtime:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USERNAME}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>

  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`NEXUS_READ_USERNAME` và `NEXUS_READ_TOKEN` chỉ là tên biến minh họa. CI phải cấp biến bí mật trước khi chạy Maven; không commit giá trị thật vào Git, tránh in toàn bộ `settings.xml` hoặc môi trường CI vào log. Nếu dùng Maven password encryption hoặc secret management của pipeline, tuân theo phương án được tổ chức hỗ trợ. Token/realm cụ thể cần kiểm tra với cơ chế xác thực của Nexus hiện tại.

**Lỗi hay gặp:** `<server><id>maven-releases</id></server>` trong khi mirror có `id=nexus-maven-public`. Maven sẽ không chọn credential đó cho URL mirror chỉ vì chúng cùng máy chủ.

### 7.3. Maven `settings.xml` áp dụng ở đâu?

Maven có settings global và user settings. Với CI, có thể chỉ định file cụ thể:

```bash
mvn --settings ci-settings.xml --batch-mode verify
```

Đây là lệnh minh họa, cần có `pom.xml` của project và file settings thật. Dùng một file settings được quản lý bởi CI giúp các runner nhất quán, không phụ thuộc cấu hình `~/.m2/settings.xml` nằm trong image hoặc máy chủ build.

Đối với Maven chạy trong container, phải bảo đảm file settings và credential được đưa vào **container chạy Maven**, không chỉ lưu ở host hoặc máy quản trị Nexus.

## 8. Bước 5 — Xử lý snapshot đúng cách

Maven **không chỉ nhìn tên group** để quyết định được tải snapshot hay không. Maven còn dựa trên repository configuration và chính sách `<snapshots><enabled>...` cùng metadata.

### 8.1. Vì sao đã thêm snapshot member nhưng build vẫn báo thiếu?

Một project khai báo:

```xml
<dependency>
  <groupId>vn.example.platform</groupId>
  <artifactId>common-utils</artifactId>
  <version>2.4.0-SNAPSHOT</version>
</dependency>
```

Nexus `maven-dev` có chứa `maven-snapshots`, nhưng client Maven đang chỉ biết Central mặc định, vốn không bật snapshot. Việc mirror Central sang group **không tự bật snapshot policy** cho repository gốc. Build vẫn có thể không thực hiện yêu cầu snapshot.

Một profile Maven dành riêng cho development có thể khai báo repository bật snapshots:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>nexus-dev</id>
      <repositories>
        <repository>
          <id>nexus-dev-dependencies</id>
          <url>https://nexus.example.internal/repository/maven-dev/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots>
            <enabled>true</enabled>
            <updatePolicy>always</updatePolicy>
          </snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>nexus-dev-plugins</id>
          <url>https://nexus.example.internal/repository/maven-dev/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>nexus-dev</activeProfile>
  </activeProfiles>
</settings>
```

Đây là **một cấu hình development độc lập**, không phải phần cần dán thêm nguyên xi vào settings có mirror production trỏ `maven-public`. Nếu vừa khai báo snapshot repository vừa dùng mirror `external:*` trỏ tới group **không có snapshots**, mirror có thể chuyển cả yêu cầu này đến nhóm production và build vẫn thất bại.

Cách áp dụng nhất quán: với pipeline dev, sử dụng một settings profile **có snapshot enabled và endpoint group đúng**; nếu dùng mirror, mirror đó phải hướng đến group dev. Với pipeline production, duy trì policy release-only và không kích hoạt profile snapshot.

**Thận trọng với `updatePolicy=always`:** lựa chọn này là ví dụ để minh họa kiểm thử snapshot mới; tải/kiểm tra metadata thường xuyên có thể tăng request và phụ thuộc upstream. Chọn chính sách cập nhật theo vòng đời dự án.

### 8.2. Snapshot có metadata và timestamp

Một version như `2.4.0-SNAPSHOT` có thể được xuất bản thành các artifact timestamped và metadata phiên bản. Maven client cần cả POM, JAR và `maven-metadata.xml` phù hợp. Khi snapshot tải không được:

1. Xác nhận artifact đã publish vào **hosted snapshot**, không chỉ tồn tại trong workspace CI.
2. Xác nhận group dev chứa hosted snapshot.
3. Xem Maven repository snapshots có được bật.
4. Kiểm tra metadata và local Maven cache cùng quyền.
5. Chỉ dùng `-U` để yêu cầu Maven kiểm tra cập nhật theo cơ chế của Maven; không coi đó là cách sửa mọi lỗi Nexus.

### 8.3. Không nhập snapshot vào production tùy tiện

Release pipeline cần một bộ dependency có thể truy xuất và tái tạo. Nếu production đọc snapshot thay đổi theo thời gian, dù source commit giữ nguyên, byte dependency có thể khác qua các lần build. Vì vậy cần xây quy trình phát hành phiên bản release, kiểm thử và giữ artifact đủ lâu cho rollback.

## 9. Bước 6 — Cấu hình đường publish riêng cho CI release

Một điểm dễ nhầm là **Maven group cho download** còn **Maven hosted cho publish**. Khi xuất bản thư viện nội bộ, `mvn deploy` dùng đích từ `distributionManagement` hoặc tùy chọn tương đương.

Ví dụ trong `pom.xml` của dự án thư viện:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Maven chọn `repository` cho version release và `snapshotRepository` cho version SNAPSHOT theo cơ chế của Maven. Các phần tử này thuộc `<project>` của POM; đoạn mã trên không phải một POM hoàn chỉnh.

Credential publish được khai báo trong settings có **server ID khớp với `distributionManagement.repository.id`**, ví dụ:

```xml
<servers>
  <server>
    <id>nexus-maven-releases</id>
    <username>${env.NEXUS_PUBLISH_USERNAME}</username>
    <password>${env.NEXUS_PUBLISH_TOKEN}</password>
  </server>
  <server>
    <id>nexus-maven-snapshots</id>
    <username>${env.NEXUS_SNAPSHOT_USERNAME}</username>
    <password>${env.NEXUS_SNAPSHOT_TOKEN}</password>
  </server>
</servers>
```

Đoạn này là thành phần của `settings.xml` thực sự, cần ghép vào cấu hình settings hiện có. Không cấp quyền admin Nexus cho publisher; chỉ cho publish vào hosted đúng phạm vi, và dùng credential khác với tài khoản chỉ đọc.

### 9.1. Kiểm chứng phát hành thành công

Sau khi chạy pipeline publish:

- Dùng UI/API/đường GET được hỗ trợ để xác nhận version mới tồn tại trong hosted.
- Dùng tài khoản **chỉ đọc**, tải từ **group** tương ứng trên một máy/runner khác.
- Đối chiếu `sha256` hoặc checksum hỗ trợ với artifact được CI build, bảo đảm đúng byte.
- Ghi nhận liên kết `commit → CI run → Maven coordinates → artifact checksum → deployment`.

Dùng chính file ở `target/` của publisher để chứng minh download thành công là kiểm thử yếu; nó không kiểm tra permission, group membership hoặc blob read từ runner tiêu thụ.

## 10. Bước 7 — Kiểm thử endpoint group từ Maven client

Mỗi group cần được kiểm tra với package đại diện từ **hosted** và **proxy**. Có thể bắt đầu bằng request HTTP rồi dùng Maven client thực để xác nhận toàn bộ dependency resolution.

### 10.1. Xác minh URL đọc public dependency

Lệnh thử với artifact công khai đã biết:

```bash
curl --fail --location \
  --output commons-lang3-3.14.0.jar \
  "https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar"
```

Tiếp theo tính checksum:

```bash
sha256sum commons-lang3-3.14.0.jar
```

`curl` chỉ xác nhận một asset có thể tải qua group; nó **không chứng minh Maven đã tải đầy đủ POM/transitive dependencies/plugin metadata**. Nếu endpoint có auth, dùng một cơ chế nạp credential an toàn thay vì đặt token trực tiếp trong tham số lệnh bị shell history và log ghi lại.

### 10.2. Dùng Maven với local repository riêng cho bài thử

Chọn `ci-settings.xml` ở phần 7 và một thư mục cache thử riêng:

```bash
mvn --batch-mode --update-snapshots \
  --settings ci-settings.xml \
  -Dmaven.repo.local=./.m2-group-smoke \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0 \
  -Dtransitive=false
```

Phiên bản plugin và dependency là ví dụ kiểm thử, nên pin rõ version để dễ đối chiếu. Lệnh dùng cú pháp shell Bash; trên PowerShell có thể đặt trên một dòng hoặc dùng ký tự nối dòng của PowerShell.

Kiểm tra:

1. Maven thực sự tải plugin và JAR qua mirror group, không âm thầm dùng một cache cũ.
2. Nếu proxy chưa cache, Nexus liên lạc upstream theo cấu hình và lưu nội dung khi phù hợp.
3. Chạy lại lệnh và quan sát số request/latency để đánh giá cache hoặc local Maven repository.
4. Download một artifact **nội bộ** chỉ có ở `maven-releases` để xác minh hosted member.
5. Với `maven-dev`, thử một snapshot đã publish và đối chiếu version/timestamp.

**Quan trọng:** chạy lại mà không xóa local Maven cache có thể khiến Maven phục vụ nội dung từ `.m2` trên runner, không chạm tới Nexus. Muốn đo cache proxy, dùng môi trường cache Maven cô lập hoặc ghi nhận request thật ở Nexus; đừng xóa cache của hệ thống production chỉ để đo.

### 10.3. Build dự án thật

Bài kiểm thử cuối phải chạy project đã được pin dependency:

```bash
mvn --batch-mode --settings ci-settings.xml \
  -Dmaven.repo.local=./.m2-project-test \
  clean verify
```

`clean verify` cần dự án có POM và plugin phù hợp; đây là lệnh mẫu, không cam kết mọi dự án đều có test giống nhau. Xem log để biết Maven có sử dụng mirror Nexus, đồng thời kiểm tra pipeline không lộ secret.

Đừng xem việc `curl` tới group thành công là đủ để nghiệm thu Maven integration; Maven còn tải POM, plugins, metadata và transitive dependencies.

## 11. Phân quyền đối với group và hosted

Một URL group chung vẫn cần kiểm soát ai được truy cập và làm gì.

| Chủ thể | Nơi truy cập | Mức quyền cần kiểm chứng |
| --- | --- | --- |
| Developer | `maven-public` hoặc `maven-dev` | Đọc các dependency được cho phép |
| CI build | Group theo môi trường | Chỉ đọc; không có quyền upload/xóa |
| CI publish release | `maven-releases` | Publish đúng repository release, không được quản trị |
| CI publish snapshot | `maven-snapshots` | Publish snapshot, giới hạn phạm vi |
| Deployment process | Group hoặc hosted phù hợp | Đọc release theo version và checksum |
| Nexus admin | Quản trị repository/role/policy | Quyền thay đổi có kiểm soát và audit |

Trong Nexus, cách đánh giá privilege khi client truy cập **group** so với **member trực tiếp** có thể phụ thuộc phiên bản, cách định nghĩa role, content selector và endpoint. Vì vậy:

- Thử **GET group URL** bằng tài khoản đọc.
- Thử **GET hosted URL** bằng cùng tài khoản nếu chính sách yêu cầu tách biệt.
- Thử **PUT/publish** bằng tài khoản chỉ đọc để xác nhận bị từ chối.
- Thử publish vào hosted bằng credential CI publisher.
- Xác nhận tài khoản publisher không có quyền sửa member group, thêm user, thay role hoặc xóa blob ngoài phạm vi.

Không dựa vào tên group để suy ra đã có bảo mật. TLS, tài khoản dịch vụ riêng và secret rotation thuộc trách nhiệm cấu hình/vận hành.

## 12. Thứ tự member, cache và tính tái lập

### 12.1. Group có thể trả nội dung khác khi membership thay đổi

Giả sử cùng tọa độ Maven `com.example:utils:1.0.0` xuất hiện ở hosted và proxy, với hai JAR khác checksum. Nếu đổi thứ tự hoặc thay member, artifact mà client thấy có thể thay đổi.

Khi triển khai thay đổi:

1. Ghi lại danh sách member, thứ tự và cấu hình cũ.
2. Kiểm kê các package/version có nguy cơ trùng.
3. Kiểm thử trên staging bằng Maven client, checksum và metadata.
4. Đối chiếu **dependency tree**, version và byte thực tế, không chỉ xem HTTP 200.
5. Áp dụng thay đổi theo cửa sổ bảo trì nếu cần và theo dõi CI failures.
6. Có bản cấu hình để rollback, lưu ý local/proxy cache có thể cần thời gian cập nhật.

### 12.2. Maven local cache và proxy cache là hai nơi khác nhau

```mermaid
flowchart LR
    MV["Maven client"]
    LOC["Maven local repository (~/.m2/repository)"]
    GR["Nexus Maven group"]
    PX["Nexus proxy cache"]
    UP["Maven Central"]
    MV -->|"kiểm tra artifact trước"| LOC
    MV -->|"nếu cần tải/check metadata"| GR
    GR --> PX
    PX -->|"cache miss/refresh"| UP
```

Hành vi thực tế phụ thuộc `updatePolicy`, trạng thái cache và tọa độ Maven. Vì vậy:

- Maven thấy JAR trong local cache có thể không gửi request đến Nexus.
- Nexus proxy cache có thể có JAR nhưng metadata cần refresh theo policy.
- Nexus group không loại bỏ nhu cầu quản lý cache ở CI runner.
- `mvn -U` giúp Maven kiểm tra cập nhật theo quy tắc của Maven, nhưng không chứng minh upstream hay permission đã được sửa.
- Maven cũng có thể nhớ lần tải thất bại qua `.lastUpdated` hoặc repository metadata; cần xem log chính xác và thử cache cách ly khi chẩn đoán.

### 12.3. Group hỗ trợ nhưng không tự tạo build reproducible

Muốn cùng commit cho ra cùng artifact, cần kiểm soát:

- Version dependency và plugin, tránh các version range/độ bất định không cần thiết.
- BOM/parent POM, toolchain JDK, cấu hình profile và repository.
- Version release bất biến; snapshot được dùng có chủ đích và được khóa khi cần tái triển khai.
- Checksum hoặc artifact provenance khi phát hành.
- Pipeline build và trạng thái nguồn dependency theo phiên bản.

Sử dụng group giúp tập trung nguồn, nhưng không thay thế các yếu tố trên.

## 13. Quan sát vận hành và tiêu chí nghiệm thu

Sau khi group đi vào sử dụng, nên theo dõi:

| Chỉ số / kiểm tra | Mục đích |
| --- | --- |
| Success rate và HTTP `4xx/5xx` theo endpoint | Phát hiện lỗi quyền, tên/path, backend hoặc upstream |
| p50/p95 thời gian tải Maven dependencies | Đo hiệu năng từ runner đại diện |
| Thời gian resolve plugin và POM | Phát hiện vấn đề không thấy khi chỉ tải JAR |
| Truy cập upstream / proxy cache | Biết mức độ phụ thuộc Maven Central và khả năng cache |
| Dung lượng proxy blob và hosted | Dự báo storage, retention và cleanup |
| Xung đột tên/path hoặc phiên bản | Ngăn tải nhầm nội dung giữa các member |
| Lỗi chứng chỉ/TLS, DNS, reverse proxy | Đảm bảo runner có thể dùng endpoint chung |
| Backup/restore thử nghiệm | Xác minh khả năng phục hồi hosted release và metadata |
| Kết quả negative permission tests | Tránh publisher hoặc reader có quyền ngoài phạm vi |

**Ví dụ tiêu chí chấp nhận:** “Từ CI runner production, chạy `mvn verify` với settings dùng `maven-public`; tải được một dependency hosted và một dependency public đã pin version, checksum trùng bản chuẩn; job chỉ đọc không publish được; group không cung cấp bản snapshot bị cấm.”

Một tiêu chí như vậy có bằng chứng kỹ thuật rõ hơn việc chỉ thấy group xuất hiện trong UI.

## 14. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân cần xem xét | Cách kiểm tra phù hợp |
| --- | --- | --- |
| Maven vẫn truy cập Central trực tiếp | Settings không được Maven sử dụng, mirrorOf không khớp, build chạy trong container khác | Kiểm tra `--settings`, effective settings, log repository URL và đường mạng |
| `401 Unauthorized` / `403 Forbidden` | Sai credential, `server.id` không trùng mirror id, role/privilege không đủ | Kiểm tra identity thực và quyền đọc group; không thay bằng admin |
| `404 Not Found` qua group | Sai GAV/path, member chưa được thêm, policy version hoặc artifact chưa publish | Đối chiếu URL hosted/proxy và group, metadata Maven |
| Release nội bộ không tìm thấy | Đã deploy sai hosted hoặc group thiếu hosted release | Kiểm tra tọa độ Maven, `distributionManagement`, member và checksum |
| SNAPSHOT không resolve được | Maven chưa bật snapshots; group production không chứa snapshot; metadata chưa cập nhật | Kiểm tra profile repository, group dev, snapshot metadata, `-U` phù hợp |
| Plugin Maven tải lỗi nhưng dependency vẫn được | Plugin repository/mirror hoặc quyền khác với kỳ vọng | Kiểm tra `pluginRepositories`, mirror, log tải plugin POM/JAR |
| Lần đầu tải chậm, lần sau nhanh | Proxy cache miss/upstream hoặc Maven local cache | Đo lại trên local cache riêng và xem request ở Nexus |
| Bản JAR khác mong đợi | Trùng GAV giữa hosted/proxy, release bị ghi đè, cache khác nhau | So checksum, member order, log nguồn, chính sách immutable |
| Lỗi TLS hoặc `PKIX path building failed` | Java truststore không tin CA/cert chain, hostname sai | Kiểm tra CA/cert, runner JDK, reverse proxy và chain hợp lệ |
| Upstream lỗi nhưng một số build vẫn chạy | Một phần dependency đã có cache, phần khác chưa | Đối chiếu cache hit/miss, timeout, network egress |
| UI search thấy package nhưng Maven không tải | Chỉ mục search, path, quyền, metadata hoặc blob | Kiểm tra GET/POM/JAR thật, response code và logs |

### 14.1. Runbook: pipeline không resolve được dependency

Giả sử CI báo:

```text
Could not find artifact
vn.example.platform:common-utils:jar:2.3.0
```

Kiểm tra theo thứ tự:

1. **Tọa độ:** version, packaging, classifier, groupId/artifactId có khớp bản publish?
2. **Client:** CI có dùng đúng `settings.xml` và group không? Maven log đang gọi URL nào?
3. **Repository:** hosted release có JAR/POM thật không? Có đúng asset path không?
4. **Group:** hosted tương ứng có nằm trong member list? Policy có cho release?
5. **Quyền:** tài khoản đọc có được đọc group và asset đó không?
6. **Cache:** local cache có ghi lần tải thất bại? Metadata/negative cache có còn cũ?
7. **Storage:** nếu metadata có nhưng download lỗi, kiểm tra backend blob và log Nexus theo quy trình được hỗ trợ.
8. **Kết quả:** sau khắc phục, tải lại bằng Maven từ cache cô lập và so checksum.

Không xóa thủ công các file trong blob store hoặc sửa database để “đưa JAR vào group”. Phải quản lý artifact qua hosted repository và cơ chế publish được hỗ trợ.

### 14.2. Runbook: Nexus group hoạt động nhưng upstream ngừng

Nếu Maven Central tạm mất kết nối:

- Dependency **đã nằm trong proxy cache** có thể vẫn được cung cấp tùy chính sách cache/metadata.
- Dependency hoặc metadata **chưa có** có thể tải lỗi.
- Group không có bản sao đầy đủ của upstream để đảm bảo mọi build offline.
- Thu thập log proxy, HTTP status, timeout, network/TLS; đánh giá retry/backoff của CI và kế hoạch phát hành.
- Không tự thêm upstream công khai khác chưa qua phê duyệt để chữa lỗi mà không kiểm tra supply-chain policy.

## 15. Bài tập thực hành

### Bài tập 1 — Thiết kế group cho hai môi trường

Một nhóm có `maven-releases`, `maven-snapshots` và `maven-central-proxy`. Development cần snapshot, còn production không được dùng snapshot.

**Yêu cầu:** nêu group và member của từng môi trường; chỉ ra URL upload của CI.

**Gợi ý đáp án:** `maven-public` gồm releases + central proxy; `maven-dev` gồm snapshots + releases + central proxy. Maven release deploy vào hosted `maven-releases`; snapshot deploy vào `maven-snapshots`. Client tải từ group tương ứng, dev bật Maven snapshot policy.

### Bài tập 2 — Mirror có nhưng không tải được SNAPSHOT

Maven `settings.xml` có:

```xml
<mirror>
  <id>nexus</id>
  <mirrorOf>external:*</mirrorOf>
  <url>https://nexus.example.internal/repository/maven-dev/</url>
</mirror>
```

Build cần `common-utils:2.4.0-SNAPSHOT` nhưng Maven không tìm. Group đã có member `maven-snapshots`.

**Câu hỏi:** vì sao vẫn có thể lỗi, và sửa ở đâu?

**Gợi ý đáp án:** Maven client phải có repository/policy cho phép snapshots; mirror chỉ thay endpoint đã được Maven biết đến, không tự bật snapshots. Kiểm tra profile `repositories`/`pluginRepositories`, snapshot metadata, credential và local cache. Cấu hình build dev bật snapshots và dùng group dev, không đưa snapshot vào group production chỉ để hết lỗi.

### Bài tập 3 — Kiểm tra quyền đọc/ghi

Một CI runner có tài khoản `ci-reader` chỉ để build, nhưng có thể dùng tài khoản này `mvn deploy` vào `maven-releases`.

**Câu hỏi:** có vấn đề gì? Cần thay đổi thế nào?

**Gợi ý đáp án:** Tài khoản chỉ đọc đang có quyền ghi vượt phạm vi. Tách role/credential `ci-reader` và `ci-publisher`, thu hẹp quyền trên repository, dùng secret riêng, kiểm tra publish bằng reader phải bị từ chối và publisher không có quyền quản trị Nexus.

### Bài tập 4 — Trùng tọa độ giữa hosted và proxy

Hosted có `com.example:shared:1.0.0` với checksum A; proxy cache có cùng tọa độ với checksum B. Hai repository cùng nằm trong group.

**Câu hỏi:** nên làm gì trước khi group được dùng cho release?

**Gợi ý đáp án:** Xác định nguồn được phê duyệt, kiểm thử hành vi phân giải theo version và member order, tránh trùng namespace, khóa version release và đối chiếu checksum. Không kết luận group luôn lấy bản hosted hoặc bản mới hơn nếu chưa xác minh.

### Bài tập 5 — Đo hiệu quả proxy khi chạy nhiều pipeline

Nhóm nhận định “chỉ cần tạo `maven-public` thì thời gian build sẽ giảm 50%”.

**Yêu cầu:** lập phép thử định lượng.

**Gợi ý đáp án:** Chọn Maven project đại diện, chạy từ runner tương tự, đo build/dependency download trên local cache riêng; quan sát proxy cache lạnh/ấm, số request/upstream bytes, p50/p95 latency, tỷ lệ lỗi. So sánh kết quả trong điều kiện tương đương. Group giúp đơn giản hóa endpoint; hiệu năng chịu tác động của proxy cache, network, storage, local Maven cache và tải concurrent.

### Bài tập 6 — Khôi phục dịch vụ sau sự cố

Backup đã giữ cấu hình `maven-public`, nhưng mất blob store của `maven-releases`. UI group vẫn hiển thị đầy đủ member.

**Câu hỏi:** CI có thể tải lại toàn bộ release nội bộ không? Kế hoạch backup đúng phải bảo vệ gì?

**Gợi ý đáp án:** Không thể bảo đảm; cấu hình group không chứa byte của các JAR/POM. Cần backup/restore nhất quán blob, metadata/datastore và cấu hình Nexus theo phương án được hỗ trợ, sau đó chạy Maven từ runner thử nghiệm và kiểm checksum bản release quan trọng.

## 16. Checklist trước khi dùng Maven group trong CI/CD

| Hạng mục | Điều cần xác nhận |
| --- | --- |
| Repository types | Hosted releases/snapshots, proxy và Maven group đúng format được hỗ trợ |
| Upstream | Maven Central/proxy URL hợp lệ, DNS/TLS/egress và cache policy phù hợp |
| Member list | `maven-public` gồm release + proxy; `maven-dev` bổ sung snapshot nếu cần |
| Version policy | Release-only production, snapshot được bật có chủ đích cho development |
| Member order | Được xem xét theo khả năng trùng GAV và quy tắc phân giải |
| Client mirror | `settings.xml` đúng endpoint group, Maven thực sự đọc file này |
| Plugins | Plugin dependencies cũng tải qua nguồn được phê duyệt |
| Credentials | `server.id` khớp mirror/deploy target; secret nằm trong CI, không trong Git |
| Publish | `distributionManagement` trỏ hosted thay vì group |
| Least privilege | Reader không publish; publisher chỉ có quyền vào hosted đích |
| Integrity | Có version/checksum và test tải lại release từ runner khác |
| Cache | Đã phân biệt Maven local cache, Nexus proxy cache và upstream |
| Failure paths | Đã thử snapshot missing, 401/403, 404, TLS, upstream downtime |
| Lifecycle | Release retention/backup đủ cho rollback; cleanup không xóa dữ liệu đang dùng |
| Recovery | Có restore test và xác nhận JAR/POM thực sự download lại được |
| Ownership | Có chủ sở hữu nhóm Maven repository, monitoring và runbook |

## 17. Tổng kết

**Maven group của Sonatype Nexus Repository là endpoint đọc dùng chung cho các dependency và plugin được phục vụ từ nhiều repository Maven thành viên.** Mô hình thực hành phổ biến gồm **hosted releases**, **hosted snapshots**, **proxy Maven Central** và ít nhất một **group** cho client.

Để triển khai đúng, cần cấu hình group member theo môi trường, dùng `settings.xml`/mirror để Maven tải qua group, bật snapshot policy khi thực sự cần, và giữ `distributionManagement` của `mvn deploy` trỏ vào hosted. Sau khi tạo group, phải kiểm thử từ CI bằng Maven client thật, kiểm tra POM/JAR/plugin và checksum, đồng thời đánh giá quyền truy cập, cache và khả năng khôi phục.

Một endpoint chung giúp giảm công vận hành khi nhiều nhóm phát triển cùng dùng Nexus; tính tin cậy của nó phụ thuộc vào **thành viên đúng, phiên bản nhất quán, chính sách phát hành, bảo mật và vận hành**.
