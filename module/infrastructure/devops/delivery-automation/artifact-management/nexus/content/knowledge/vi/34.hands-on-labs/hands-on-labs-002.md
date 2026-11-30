# Tạo bộ Maven release, snapshot, proxy và group

Trong bài thực hành này, bạn sẽ dựng một bộ repository Maven hoàn chỉnh trên Sonatype Nexus Repository: hai hosted repository tách release và snapshot, một proxy repository lấy dependency từ Maven Central, và một group repository cung cấp một URL chung cho các máy build. Sau đó bạn cấu hình Apache Maven để resolve dependency qua group, deploy bản snapshot và release vào đúng hosted repository, rồi kiểm tra artifact có thể được tải lại qua group.

Bộ repository dùng tên riêng có hậu tố `lab` để dễ nhận diện và tránh ghi nhầm vào repository dùng chung. Thay `https://nexus.example.com` bằng URL Nexus của môi trường thực hành. Nếu instance đã có repository tương đương, hãy kiểm tra kỹ tên và cấu hình trước khi tạo repository mới.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể chứng minh các điều sau:

- Maven version kết thúc bằng `-SNAPSHOT` được deploy vào `maven-lab-snapshots`.
- Maven release version như `1.0.0` được deploy vào `maven-lab-releases`.
- Dependency công khai được lấy từ Maven Central qua `maven-lab-central` và được cache trong Nexus.
- `maven-lab-public` tổng hợp cả hai hosted repository và proxy repository, để Maven consumer chỉ cần một URL khi resolve dependency.
- Repository group trả về artifact nội bộ và artifact bên ngoài; thứ tự member ảnh hưởng đến nơi Nexus tìm kiếm trước.
- Quyền đọc, quyền deploy và chính sách redeploy có thể được kiểm tra riêng.

Kiến trúc đích:

```mermaid
flowchart TD
    DEV[Developer / CI Maven] -->|resolve dependency| GROUP[maven-lab-public]
    GROUP --> RELEASE[maven-lab-releases<br/>Hosted / Release]
    GROUP --> SNAPSHOT[maven-lab-snapshots<br/>Hosted / Snapshot]
    GROUP --> PROXY[maven-lab-central<br/>Proxy / Release]
    PROXY --> CENTRAL[Maven Central]
    DEV -->|deploy version 1.0-SNAPSHOT| SNAPSHOT
    DEV -->|deploy version 1.0.0| RELEASE
```

## 2. Chuẩn bị môi trường

Bạn cần:

1. Một instance Nexus Repository có thể truy cập qua HTTPS và một tài khoản quản trị repository để tạo cấu hình.
2. Apache Maven 3.8 trở lên và JDK tương thích với phiên bản Maven/project đang dùng. Ví dụ bên dưới dùng Java 17.
3. Một tài khoản đọc repository group và tài khoản deploy vào hosted repository. Trong môi trường dùng chung, nên tách quyền snapshot và release để dễ kiểm soát.
4. Kết nối từ Nexus tới `https://repo1.maven.org/maven2/` để proxy lấy dependency.

Kiểm tra Maven và Java:

```bash
mvn -version
java -version
```

Ghi lại URL Nexus, ví dụ:

```text
https://nexus.example.com
```

Các URL repository sẽ có dạng:

| Repository | URL |
|---|---|
| `maven-lab-releases` | `https://nexus.example.com/repository/maven-lab-releases/` |
| `maven-lab-snapshots` | `https://nexus.example.com/repository/maven-lab-snapshots/` |
| `maven-lab-central` | `https://nexus.example.com/repository/maven-lab-central/` |
| `maven-lab-public` | `https://nexus.example.com/repository/maven-lab-public/` |

Các ví dụ sử dụng HTTPS. Nếu môi trường dùng certificate CA nội bộ, hãy cài CA vào trust store của máy chạy Maven và cấu hình trust của Nexus cho kết nối outbound tới upstream khi cần. Không tắt xác minh TLS để khắc phục lỗi certificate.

## 3. Tạo hosted repository cho release

Trong giao diện Nexus, mở **Settings → Repositories → Create Repository**. Chọn recipe **maven2 (hosted)** và cấu hình:

| Trường | Giá trị |
|---|---|
| Name | `maven-lab-releases` |
| Version Policy | `Release` |
| Layout Policy | `Strict` |
| Blob Store | Blob store mặc định hoặc blob store được cấp cho lab |
| Deployment Policy | `Disable redeploy` |
| Online | Bật |

`Release` chỉ nhận version không có hậu tố `-SNAPSHOT`. `Strict` yêu cầu Maven tuân theo cấu trúc repository Maven chuẩn. `Disable redeploy` là lựa chọn phù hợp cho release đã phát hành: cùng một tọa độ GAV không được upload lại để thay đổi nội dung sau khi đã công bố.

Nhấn **Create repository** và kiểm tra repository xuất hiện trong danh sách với trạng thái Online.

## 4. Tạo hosted repository cho snapshot

Tạo repository thứ hai bằng recipe **maven2 (hosted)**:

| Trường | Giá trị |
|---|---|
| Name | `maven-lab-snapshots` |
| Version Policy | `Snapshot` |
| Layout Policy | `Strict` |
| Blob Store | Cùng blob store mặc định hoặc blob store dành cho lab |
| Deployment Policy | `Allow redeploy` cho luồng snapshot có thể cập nhật |
| Online | Bật |

Snapshot là phiên bản đang phát triển và thường được publish nhiều lần. Version trong `pom.xml` phải kết thúc bằng `-SNAPSHOT`, ví dụ `1.0-SNAPSHOT`. Maven và Nexus quản lý metadata để ánh xạ version này tới các file snapshot có timestamp và số thứ tự build. `Allow redeploy` trong lab cho phép cập nhật snapshot nếu một client gửi lại cùng asset; chỉ bật chính sách này cho repository snapshot được quản lý theo quy trình phù hợp.

Nhấn **Create repository**. Không cấu hình hosted repository này thành `Release` hoặc `Mixed`: mục tiêu của bài là tách rõ luồng phát triển và luồng phát hành.

## 5. Tạo proxy repository cho Maven Central

Tạo repository bằng recipe **maven2 (proxy)**:

| Trường | Giá trị |
|---|---|
| Name | `maven-lab-central` |
| Remote Storage | `https://repo1.maven.org/maven2/` |
| Version Policy | `Release` |
| Layout Policy | `Strict` |
| Blob Store | Blob store mặc định hoặc blob store dành cho lab |
| Online | Bật |

Maven Central phân phối release components, vì vậy proxy này dùng `Release`. Nếu proxy một upstream có cả release và snapshot, chọn `Mixed` theo nội dung thực tế của upstream. Không trỏ proxy vào một group repository khác nếu có thể proxy trực tiếp các upstream member cần thiết; proxy group có thể làm giảm hiệu quả cache và tăng chi phí xử lý.

Giữ các giá trị cache mặc định cho lần thực hành đầu tiên. Sau khi tạo, mở URL proxy trong trình duyệt hoặc dùng Maven ở bước sau để xác nhận Nexus có thể truy cập upstream. Lần request đầu tiên thường làm Nexus tải component về cache; các request tiếp theo có thể được phục vụ từ cache.

## 6. Tạo group repository để gom cả ba nguồn

Tạo repository bằng recipe **maven2 (group)**:

| Trường | Giá trị |
|---|---|
| Name | `maven-lab-public` |
| Blob Store | Blob store mặc định hoặc blob store dành cho lab |
| Member Repositories | `maven-lab-releases`, `maven-lab-snapshots`, `maven-lab-central` |
| Online | Bật |

Đặt member theo thứ tự:

1. `maven-lab-releases`
2. `maven-lab-snapshots`
3. `maven-lab-central`

Nexus tìm member theo thứ tự trong danh sách và trả về kết quả khớp đầu tiên. Đặt hosted repository trước proxy giúp artifact nội bộ được tìm thấy trước và tránh phải kiểm tra upstream khi artifact đã có trong hosted repository. Khi có nhiều repository chứa cùng GAV, thứ tự member cũng quyết định nội dung nào được trả về.

Nhấn **Create repository**. URL group để client resolve dependency là:

```text
https://nexus.example.com/repository/maven-lab-public/
```

Group là điểm truy cập tổng hợp cho consumer trong bài lab. Phần deploy vẫn dùng trực tiếp URL hosted release hoặc snapshot để giữ rõ ràng đích ghi và quyền tương ứng.

## 7. Cấu hình quyền cho Maven client

Không dùng tài khoản admin trong Maven hoặc CI/CD. Tạo hoặc nhờ quản trị viên cấp các quyền tối thiểu sau:

| Tài khoản/nhóm | Repository | Quyền cần có |
|---|---|---|
| Maven consumer | `maven-lab-public` | `read`; thêm `browse` nếu cần duyệt nội dung qua UI |
| Snapshot publisher | `maven-lab-snapshots` | `add`, `edit` |
| Release publisher | `maven-lab-releases` | `add`, `edit` |
| Repository administrator | Cấu hình repository | Quyền quản trị repository phù hợp |

Nếu dùng chung một service account cho lab, tài khoản đó cần quyền đọc group và quyền deploy vào hai hosted repository. Trong môi trường production, tách service account snapshot và release sẽ giúp giảm quyền và truy vết tốt hơn. Quyền trên group áp dụng cho request đi qua group; nó không tự động cấp quyền gọi trực tiếp từng member repository.

## 8. Cấu hình Maven `settings.xml`

Maven dùng `settings.xml` để khai báo mirror, profile và credential. Tạo hoặc cập nhật file `~/.m2/settings.xml` trên máy thực hành. Giữ nguyên các cấu hình hiện có khác của bạn.

Ví dụ cấu hình:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <servers>
    <!-- Credential đọc group; nếu group cho phép anonymous read thì có thể bỏ server này. -->
    <server>
      <id>nexus-mirror</id>
      <username>LAB_READ_USERNAME</username>
      <password>LAB_READ_PASSWORD</password>
    </server>

    <!-- ID phải khớp với distributionManagement trong pom.xml. -->
    <server>
      <id>nexus-releases</id>
      <username>LAB_RELEASE_USERNAME</username>
      <password>LAB_RELEASE_PASSWORD</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>LAB_SNAPSHOT_USERNAME</username>
      <password>LAB_SNAPSHOT_PASSWORD</password>
    </server>
  </servers>

  <mirrors>
    <mirror>
      <id>nexus-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-lab-public/</url>
    </mirror>
  </mirrors>

  <profiles>
    <profile>
      <id>nexus-lab</id>
      <repositories>
        <repository>
          <id>central</id>
          <url>https://repo1.maven.org/maven2/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>central</id>
          <url>https://repo1.maven.org/maven2/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>

  <activeProfiles>
    <activeProfile>nexus-lab</activeProfile>
  </activeProfiles>
</settings>
```

Thay hostname và các giá trị `LAB_*` bằng thông tin của môi trường. Không commit `settings.xml` có password/token vào Git. Trong môi trường thật, dùng Maven password encryption hoặc secret management của CI để bảo vệ credential. ID `nexus-mirror` phải khớp với mirror ID nếu group yêu cầu xác thực; `nexus-releases` và `nexus-snapshots` phải khớp với các ID deploy trong POM.

`mirrorOf` bằng `*` chuyển các request repository của Maven, bao gồm dependency và plugin repository, qua group Nexus. Profile bật snapshot resolution cho repository Maven được mirror; nếu bỏ cấu hình snapshot này, Maven có thể không tìm snapshot dù `maven-lab-snapshots` đã nằm trong group.

## 9. Tạo Maven project dùng thử

Tạo thư mục project và file `pom.xml`:

```text
nexus-maven-lab/
  pom.xml
  src/
    main/
      java/
        vn/acme/lab/Message.java
```

Nội dung `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.acme.lab</groupId>
  <artifactId>nexus-maven-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <packaging>jar</packaging>

  <name>Nexus Maven Repository Lab</name>

  <properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.commons</groupId>
      <artifactId>commons-lang3</artifactId>
      <version>3.17.0</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <name>Nexus Lab Releases</name>
      <url>https://nexus.example.com/repository/maven-lab-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <name>Nexus Lab Snapshots</name>
      <url>https://nexus.example.com/repository/maven-lab-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Tạo `src/main/java/vn/acme/lab/Message.java`:

```java
package vn.acme.lab;

import org.apache.commons.lang3.StringUtils;

public final class Message {
    private Message() {}

    public static String greet(String name) {
        return "Xin chao " + StringUtils.defaultIfBlank(name, "ban");
    }
}
```

POM khai báo hai đích deploy. Maven tự chọn `snapshotRepository` khi version kết thúc bằng `-SNAPSHOT`; các version release sẽ dùng `repository`. Tên ID trong `distributionManagement` phải khớp chính xác với ID trong phần `servers` của `settings.xml`.

## 10. Kiểm tra proxy và group trước khi deploy

Từ thư mục project, yêu cầu Maven tải dependency từ Maven Central qua Nexus:

```bash
mvn -s ~/.m2/settings.xml -U dependency:get \
  -Dartifact=org.apache.commons:commons-lang3:3.17.0 \
  -Dtransitive=false
```

Trên PowerShell, có thể viết cùng lệnh trên một dòng:

```powershell
mvn -s "$HOME/.m2/settings.xml" -U dependency:get -Dartifact=org.apache.commons:commons-lang3:3.17.0 -Dtransitive=false
```

Kiểm tra trong Nexus:

1. `maven-lab-central` đã cache component `org.apache.commons:commons-lang3:3.17.0`.
2. `maven-lab-public` trả được component đó qua URL group.
3. Maven build không gọi trực tiếp Maven Central ngoài Nexus khi mirror `*` đang hoạt động.

Nếu lần đầu tải thất bại, kiểm tra repository proxy đang Online, URL Remote Storage đúng, DNS/TLS outbound và log Nexus. Đừng đổi version policy của proxy sang `Mixed` trừ khi upstream thực sự có snapshot.

## 11. Deploy snapshot lần đầu

Trong project, chạy:

```bash
mvn -s ~/.m2/settings.xml clean verify
mvn -s ~/.m2/settings.xml deploy
```

Vì POM đang dùng `1.0-SNAPSHOT`, Maven sẽ deploy vào:

```text
https://nexus.example.com/repository/maven-lab-snapshots/
```

Mở **Browse → maven-lab-snapshots** và tìm component theo GAV:

```text
vn.acme.lab:nexus-maven-lab:1.0-SNAPSHOT
```

Bạn sẽ thấy POM, JAR và metadata snapshot. File vật lý thường mang version timestamp, ví dụ `1.0-20261130.041500-1`, trong khi consumer vẫn yêu cầu version logic `1.0-SNAPSHOT`. Nexus và Maven dùng metadata để ánh xạ version logic tới bản snapshot cụ thể.

### Publish snapshot lần thứ hai

Sửa một dòng trong `Message.java`, sau đó chạy lại:

```bash
mvn -s ~/.m2/settings.xml clean deploy
```

Kiểm tra `maven-metadata.xml` trong snapshot repository được cập nhật và một timestamp/build number mới được tạo. Đây là hành vi mong đợi của snapshot: version logic vẫn là `1.0-SNAPSHOT`, nhưng mỗi lần publish tạo một bản build cụ thể.

## 12. Deploy release

Đổi version trong `pom.xml`:

```xml
<version>1.0.0</version>
```

Chạy:

```bash
mvn -s ~/.m2/settings.xml clean verify
mvn -s ~/.m2/settings.xml deploy
```

Vì version không kết thúc bằng `-SNAPSHOT`, Maven sẽ deploy vào:

```text
https://nexus.example.com/repository/maven-lab-releases/
```

Trong Browse, xác nhận component `vn.acme.lab:nexus-maven-lab:1.0.0` nằm trong `maven-lab-releases`. Kiểm tra repository không nhận version snapshot. Với `Disable redeploy`, cùng một release version không được upload lại để thay đổi nội dung. Nếu muốn phát hành sửa lỗi, tăng version mới, ví dụ `1.0.1`, thay vì ghi đè `1.0.0`.

Có thể kiểm tra chính sách trên môi trường lab bằng cách thay đổi nội dung rồi deploy lại cùng `1.0.0`; Nexus phải từ chối thao tác redeploy. Chỉ chạy phép thử này trên repository lab cô lập.

## 13. Resolve cả release, snapshot và dependency bên ngoài qua group

Tạo một consumer project riêng hoặc dùng Maven Dependency Plugin để tải từng tọa độ qua cấu hình mirror:

```bash
mvn -s ~/.m2/settings.xml -U dependency:get \
  -Dartifact=vn.acme.lab:nexus-maven-lab:1.0.0 \
  -Dtransitive=false

mvn -s ~/.m2/settings.xml -U dependency:get \
  -Dartifact=vn.acme.lab:nexus-maven-lab:1.0-SNAPSHOT \
  -Dtransitive=false
```

Hai request đều được gửi qua `maven-lab-public`. Kiểm tra log Maven và thư mục local repository (`~/.m2/repository`) để xác nhận release và snapshot được tải thành công. Snapshot resolution cần được bật trong profile Maven ở `settings.xml`.

Kiểm tra lại ba trường hợp:

| Tọa độ cần resolve | Nguồn dự kiến trong group | Kết quả mong đợi |
|---|---|---|
| `vn.acme.lab:nexus-maven-lab:1.0.0` | `maven-lab-releases` | Tải release nội bộ |
| `vn.acme.lab:nexus-maven-lab:1.0-SNAPSHOT` | `maven-lab-snapshots` | Tải timestamped snapshot mới nhất |
| `org.apache.commons:commons-lang3:3.17.0` | `maven-lab-central` | Tải dependency public đã proxy/cache |

Group URL giúp client chỉ cấu hình một repository để đọc cả nội dung nội bộ và dependency public. Khi thêm member repository mới vào group, các client đang dùng group URL có thể truy cập nội dung đó mà không cần thay đổi URL.

## 14. Kiểm tra quyền và ranh giới deploy

Thực hiện các phép thử bằng tài khoản được cấp đúng role:

1. Consumer chỉ có quyền đọc group có thể resolve release, snapshot và dependency public.
2. Snapshot publisher có thể deploy vào `maven-lab-snapshots`.
3. Release publisher có thể deploy vào `maven-lab-releases`.
4. Snapshot publisher không có quyền deploy release nếu không được cấp role release.
5. Consumer chỉ có quyền đọc không thể deploy artifact.
6. Cùng một release GAV không thể redeploy khi policy là `Disable redeploy`.

Nếu dùng một account cho toàn bộ bài lab, hãy ghi rõ đây chỉ là cấu hình thử nghiệm. Khi triển khai cho nhóm hoặc CI/CD, tách role theo repository và loại version để tránh pipeline snapshot có quyền thay đổi release đã phát hành.

## 15. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Maven không resolve được dependency | Mirror không khớp, group thiếu proxy member, proxy Offline hoặc sai Remote Storage | Kiểm tra `mirrorOf`, URL group, trạng thái proxy và log outbound |
| Maven tải trực tiếp từ Central | Thiếu mirror hoặc profile/settings chưa được kích hoạt | Chạy Maven với đúng `-s`; kiểm tra mirror ID và `mirrorOf` |
| Snapshot bị từ chối ở release repository | POM version kết thúc bằng `-SNAPSHOT` nhưng URL đích là release | Kiểm tra `distributionManagement` và version policy |
| Release bị từ chối ở snapshot repository | Version không có hậu tố `-SNAPSHOT` nhưng đích là snapshot | Kiểm tra URL deploy và POM version |
| `401` hoặc `403` khi deploy | Credential sai, thiếu privilege hoặc ID trong `servers` không khớp ID trong POM | So khớp `nexus-releases`/`nexus-snapshots`, user và quyền `add/edit` |
| `400`/lỗi redeploy khi publish release lần nữa | `Disable redeploy` đang chặn ghi đè GAV | Tăng version release; không bật redeploy chỉ để vượt lỗi |
| Snapshot không thấy bản mới nhất | Snapshot metadata chưa được cập nhật, Maven dùng cache hoặc snapshot resolution bị tắt | Kiểm tra `maven-metadata.xml`, bật snapshots trong profile và thử `-U` |
| Proxy không tải được artifact | Upstream URL sai, Nexus không có outbound network hoặc TLS trust lỗi | Kiểm tra Remote Storage, DNS, proxy outbound và certificate |
| Group trả về component từ member không mong muốn | Member order không phù hợp hoặc cùng GAV tồn tại ở nhiều member | Đặt hosted trước proxy và rà soát tọa độ trùng |
| Deploy báo thành công nhưng consumer không tải được | Deploy nhầm hosted repository không nằm trong group hoặc group chưa Online | Kiểm tra member list và request qua group URL |

Khi cần log chi tiết, có thể dùng `mvn -X` trên môi trường lab. Trước khi chia sẻ log, loại bỏ username, password, token, URL có thông tin nhạy cảm và các biến môi trường bí mật.

## 16. Checklist hoàn thành lab

- [ ] Tạo `maven-lab-releases` với Version Policy `Release` và Disable redeploy.
- [ ] Tạo `maven-lab-snapshots` với Version Policy `Snapshot`.
- [ ] Tạo `maven-lab-central` proxy tới Maven Central với Version Policy `Release`.
- [ ] Tạo `maven-lab-public` group và thêm đủ ba member theo thứ tự hosted trước proxy.
- [ ] Cấp quyền đọc group và quyền deploy phù hợp cho hosted repository.
- [ ] Cấu hình mirror, active profile và credentials trong `settings.xml`.
- [ ] Resolve dependency `commons-lang3` qua group và xác nhận proxy cache.
- [ ] Deploy `1.0-SNAPSHOT` hai lần và quan sát timestamp/metadata snapshot.
- [ ] Deploy release `1.0.0` và xác nhận artifact nằm trong release repository.
- [ ] Resolve cả release, snapshot và dependency public qua group URL.
- [ ] Xác nhận release redeploy bị chặn và không dùng quyền admin trong CI.
- [ ] Lưu ảnh chụp cấu hình repository, kết quả Maven và các GAV đã kiểm chứng; không lưu credential.

## 17. Bàn giao và dọn dữ liệu lab

Lưu lại bốn repository name, URL, version policy, deployment policy, member order, tài khoản/role đã dùng và kết quả ba phép resolve. Nếu môi trường sẽ tiếp tục được dùng, giữ các repository và artifact làm bộ mẫu cho bài thực hành sau.

Nếu cần dọn lab, chỉ xóa các component/repository có hậu tố `lab` sau khi xác nhận không có project hoặc pipeline nào đang phụ thuộc. Không xóa repository mặc định như `maven-central`, `maven-releases`, `maven-snapshots` hoặc `maven-public` để dọn bài thực hành.

## Tài liệu tham khảo

- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — version policy, hosted/proxy/group Maven, mirror, `distributionManagement` và cấu hình Maven client.
- [Sonatype: Repository Types](https://help.sonatype.com/en/repository-types.html) — khác biệt hosted, proxy, group và thứ tự member repository.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — deployment policy, remote storage, version policy, layout policy và cấu hình group.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — tạo và quản lý repository.
- [Sonatype: Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html) — vai trò proxy repository trong quản lý cache dependency.
