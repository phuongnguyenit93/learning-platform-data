# Xử lý lần phát hành nhiều mô-đun mà không giả định mọi bước luôn thành công cùng nhau

Một thư viện JVM nhiều mô-đun thường gồm parent POM, BOM, các thư viện con và module tích hợp hoặc ví dụ. Các module có thể được build trong cùng một Maven reactor, nhưng điều đó không có nghĩa mọi module đều hoàn tất, được đóng gói, được validation và được publish cùng một lúc.

Ví dụ, telemetry-core build thành công nhưng telemetry-json bị lỗi test; hoặc toàn bộ reactor build xong nhưng một POM thiếu metadata khiến Portal validation thất bại. Một tình huống khác là một số module đã được publish ở lần trước, trong khi module còn lại cần phát hành version mới. Nếu pipeline coi cả dự án như một thao tác duy nhất, nhóm dễ upload nhầm component, bỏ sót dependency hoặc cố ghi đè release đã công khai.

Cần nhìn release nhiều mô-đun qua từng lớp: **Maven reactor**, **bundle**, **Portal deployment** và **GAV của từng component**. Mỗi lớp có trạng thái và cách phục hồi riêng. Bài học thuộc chương **Đa mô-đun và BOM** của dịch vụ quản lý và xuất bản thư viện JVM lên Maven Central.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt aggregator POM, parent POM, BOM và module tạo artifact.
2. Giải thích cách Maven reactor sắp xếp và thực thi các module có quan hệ phụ thuộc.
3. Chọn --fail-fast, --fail-at-end, --resume-from, --projects và --also-make theo tình huống.
4. Giải thích cách Central Publishing Maven Plugin gom component thành bundle và tạo deployment.
5. Sử dụng failOnBuildFailure, ignorePublishedComponents, skipPublishing và skipUpload đúng mục đích.
6. Phân biệt lỗi build, lỗi bundle validation, lỗi publish và lỗi xảy ra sau khi một số GAV đã công khai.
7. Phục hồi release bằng deployment mới, đồng thời giữ đúng version và dependency alignment.
8. Giải thích vì sao deployAtEnd không bảo đảm atomicity và không có rollback.
9. Thiết kế release record cho từng module, bundle và deployment ID.

## 2. Bốn lớp cần theo dõi trong một lần release

Một dự án nhiều mô-đun có thể chứa các thành phần như:

```text
telemetry-parent       Parent POM và cấu hình build
telemetry-bom          BOM quản lý version dependency
telemetry-core         Thư viện JVM nền tảng
telemetry-json         Adapter JSON, phụ thuộc telemetry-core
telemetry-http         Adapter HTTP, phụ thuộc telemetry-core
telemetry-integration  Kiểm thử tích hợp hoặc ví dụ
```

Các thành phần này đi qua bốn lớp:

| Lớp | Đơn vị theo dõi | Câu hỏi cần trả lời |
| --- | --- | --- |
| Maven reactor | Module trong một build | Module nào đã build, module nào thất bại, dependency nào cần build trước? |
| Central bundle | Tập file POM/JAR/sidecar được gom vào ZIP | Bundle chứa đúng module và đúng GAV nào? |
| Portal deployment | Một lần upload bundle, có deployment ID | Upload, validation và publish đã tới trạng thái nào? |
| Component/GAV | Một tọa độ groupId:artifactId:version | Component nào đã công khai, component nào còn thiếu hoặc cần version mới? |

```mermaid
flowchart TD
    A["Maven multi-module project"] --> B["Reactor build"]
    B --> C["Module outputs"]
    C --> D["Central Publishing plugin stages components"]
    D --> E["Central bundle ZIP"]
    E --> F["Portal deployment ID"]
    F --> G["Validation"]
    G --> H{"Deployment hợp lệ?"}
    H -->|"Không"| I["FAILED: sửa bundle và tạo deployment mới"]
    H -->|"Có"| J["VALIDATED"]
    J --> K["Publish thủ công hoặc tự động"]
    K --> L["PUBLISHED"]
    L --> M["Kiểm chứng từng GAV bằng consumer"]
```

Maven reactor quản lý thứ tự build. Central Publishing Maven Plugin thu thập các file cần publish thành bundle và upload bundle đó lên Portal. Portal theo dõi deployment; consumer cuối cùng vẫn sử dụng từng component theo GAV. Vì vậy, BUILD SUCCESS, VALIDATED và PUBLISHED là ba tín hiệu khác nhau.

## 3. Phân biệt aggregator, parent POM và BOM

Ba loại POM thường cùng xuất hiện trong dự án nhiều mô-đun nhưng có vai trò khác nhau.

### 3.1. Aggregator POM

Aggregator POM liệt kê module để Maven xây dựng cùng một reactor:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-build</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <modules>
    <module>telemetry-bom</module>
    <module>telemetry-core</module>
    <module>telemetry-json</module>
    <module>telemetry-http</module>
  </modules>
</project>
```

Việc liệt kê trong modules không tự làm cho POM đó trở thành dependency của consumer. Nếu aggregator chỉ phục vụ build nội bộ, nhóm có thể không cần publish nó. Nếu POM đó cũng là parent mà các dự án bên ngoài kế thừa, POM phải được publish để consumer resolve được parent.

### 3.2. Parent POM

Parent POM cung cấp cấu hình kế thừa như properties, pluginManagement, dependencyManagement và thông tin chung. Khi một POM con khai báo parent, Maven phải resolve parent đó khi consumer đọc POM con.

Nếu phát hành module cho người dùng bên ngoài và POM con tham chiếu một parent POM riêng, parent phải có mặt ở repository mà consumer sử dụng. Không nhầm việc POM được cài trong local repository trong lúc build với việc POM đã được publish lên Maven Central.

### 3.3. BOM POM

BOM (Bill of Materials) tập trung version của các dependency để consumer có thể import một bộ version nhất quán. BOM thường có packaging là pom và dùng dependencyManagement:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-bom</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.4.0</version>
      </dependency>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>telemetry-json</artifactId>
        <version>1.4.0</version>
      </dependency>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>telemetry-http</artifactId>
        <version>1.4.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
```

Consumer import BOM trong dependencyManagement:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-bom</artifactId>
      <version>1.4.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-core</artifactId>
  </dependency>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-json</artifactId>
  </dependency>
</dependencies>
```

BOM không kéo các thư viện vào classpath chỉ vì chúng được liệt kê trong dependencyManagement; BOM quản lý version khi consumer khai báo dependency tương ứng. BOM cũng là một component POM có GAV riêng và cần được publish nếu consumer import nó.

### 3.4. Không dùng dependencyManagement để điều khiển thứ tự reactor

Maven reactor sắp xếp module theo các quan hệ được khai báo và được khởi tạo, ví dụ dependency trực tiếp, parent module, plugin hoặc build extension. Một mục trong dependencyManagement hoặc pluginManagement tự nó không tạo quan hệ build order.

Maven cũng cảnh báo không import một BOM được định nghĩa trong chính submodule của POM đang import; build sẽ không resolve được POM đó. Trong reactor, hãy dùng parent POM cho kế thừa build configuration, hoặc đặt BOM ở một project/repository có thể resolve độc lập. Nếu BOM được phát hành để consumer bên ngoài import, kiểm tra POM của BOM có tham chiếu đúng version component đã publish. [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) và [Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 4. Reactor build order và hành vi khi module lỗi

Maven reactor thu thập module, sắp xếp theo dependency graph rồi chạy lifecycle theo thứ tự đó. Ví dụ telemetry-json phụ thuộc telemetry-core, nên core phải được xử lý trước json. Thứ tự module trong modules được dùng khi không có quy tắc dependency khác chi phối.

Một số tùy chọn quan trọng:

| Tùy chọn | Hành vi | Khi phù hợp |
| --- | --- | --- |
| --fail-fast (-ff) | Mặc định; dừng khi module đầu tiên thất bại | CI cần phản hồi sớm |
| --fail-at-end (-fae) | Tiếp tục các module độc lập rồi báo lỗi tổng hợp ở cuối | Muốn biết thêm module nào còn lỗi trong cùng lần build |
| --fail-never (-fn) | Maven vẫn báo module BUILD FAILURE nhưng kết thúc với exit code 0 | Không dùng cho release gate |
| --projects (-pl) | Chọn một hoặc nhiều module để build | Chỉ build phần thay đổi |
| --also-make (-am) | Kèm các module mà module được chọn phụ thuộc | Build lại dependency cần thiết |
| --also-make-dependents (-amd) | Kèm các module phụ thuộc vào module được chọn | Kiểm tra tác động ngược |
| --resume-from (-rf) | Tiếp tục reactor từ module được chỉ định | Phục hồi sau khi đã xác định module lỗi |

Ví dụ:

```bash
# Build tất cả module, dừng ngay khi có lỗi
mvn -B -ff clean verify

# Tiếp tục build các module độc lập để thu thập nhiều lỗi hơn
mvn -B -fae clean verify

# Build module JSON và các dependency của nó trong reactor
mvn -B -pl :telemetry-json -am verify

# Sau khi sửa module HTTP, tiếp tục từ module đó
mvn -B -rf :telemetry-http verify
```

Không dùng -fn trong release pipeline. Tùy chọn này có thể trả exit code 0 dù một module đã BUILD FAILURE, làm cho job phía sau hiểu nhầm rằng build đã đạt. Với -rf, đọc Reactor Summary và kiểm tra dependency trước khi tiếp tục; module bị bỏ qua ở phần trước có thể chưa được build/install trong workspace sạch.

Một chiến lược hữu ích là chạy -fae ở bước verify để phát hiện nhiều lỗi độc lập, nhưng vẫn giữ release gate thất bại nếu bất kỳ module bắt buộc nào lỗi. Khi sửa xong, chạy lại build sạch trước bước ký và upload.

## 5. Gom nhiều module thành một Central bundle

Central Publishing Maven Plugin được gắn vào lifecycle Maven và thu thập các artifact được chọn để tạo bundle. Với multi-module project, plugin có thể đưa POM, JAR, sources/Javadoc, chữ ký và checksum của nhiều component vào cùng một ZIP rồi upload thành một deployment trên Central Publisher Portal.

Ví dụ cấu hình ở root POM:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
        <failOnBuildFailure>true</failOnBuildFailure>
        <deploymentName>telemetry-platform-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Server ID phải khớp với server ID trong Maven settings.xml; username/password là Portal user token. Phiên bản 0.12.0 là phiên bản được tài liệu plugin công bố tại thời điểm biên soạn; hãy ghim phiên bản đã kiểm thử.

Các điểm quan trọng:

- failOnBuildFailure mặc định là true: plugin có thể dừng trước khi upload/publish nếu build của project đã thất bại.
- autoPublish mặc định là false: deployment đã validated sẽ chờ người có quyền Publish.
- waitUntil mặc định là validated: Maven chờ đến khi Portal validation hoàn tất.
- Plugin tạo checksum cho các file trong bundle theo cấu hình mặc định; plugin không tự tạo mọi prerequisite như sources/Javadoc hoặc chữ ký GPG.
- Một lần upload bundle tạo deployment ID; lưu ID đó cùng release record.

Với release nhiều mô-đun, nên giữ failOnBuildFailure=true, chạy test/verify đầy đủ và dùng autoPublish=false trong giai đoạn đầu để review deployment trước khi công khai. Khi pipeline đã có cổng chất lượng tin cậy, có thể bật auto publish và waitUntil=published. [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 6. Chọn module nào được đưa vào bundle?

Trong dự án nhiều mô-đun, không phải mọi module đều cần được publish trong mọi lần release. Central Publishing Maven Plugin cung cấp các tùy chọn riêng:

| Tùy chọn | Tác động | Dùng khi |
| --- | --- | --- |
| ignorePublishedComponents | Bỏ qua component đã được publish trước đó khi tạo bundle | Một số module/parent đã phát hành và chỉ module mới hoặc version mới cần publish |
| skipPublishing | Loại artifact của module khỏi staging/bundle | Module chỉ phục vụ build/test hoặc không phải component public |
| excludeArtifacts | Loại component theo artifactId | Cần loại một hoặc nhiều artifact theo tên |
| skipUpload | Vẫn stage và tạo bundle, nhưng không upload | Muốn kiểm tra ZIP hoặc upload thủ công sau |

### 6.1. ignorePublishedComponents

Mặc định false. Khi bật true, plugin bỏ các component đã được publish trong quá khứ khỏi bundle. Ví dụ parent, child1 và child2 đã được phát hành; lần sau chỉ child2 có version mới 1.0.1, còn parent và child1 không đổi. Tùy chọn này giúp bundle chỉ chứa component cần phát hành, tránh đưa lại các tọa độ đã tồn tại khiến publish thất bại.

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <ignorePublishedComponents>true</ignorePublishedComponents>
  <autoPublish>false</autoPublish>
  <waitUntil>validated</waitUntil>
</configuration>
```

Tùy chọn này không cho phép sửa hoặc ghi đè GAV đã công khai. Nếu telemetry-core:1.4.0 đã publish, thay đổi nội dung của cùng version vẫn bị cấm; phát hành 1.4.1 hoặc version mới phù hợp rồi để plugin chọn component mới cần đưa vào bundle.

### 6.2. skipPublishing theo module

Từ plugin 0.9.0, skipPublishing được áp dụng độc lập cho từng module. Khi bật, artifact của module không được stage, không nằm trong bundle và không được upload/publish. Dùng cho module test, demo hoặc aggregator chỉ phục vụ build. Không bỏ qua BOM hoặc parent POM nếu consumer cần import/kế thừa chúng.

Ví dụ cấu hình module không phát hành:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <configuration>
    <skipPublishing>true</skipPublishing>
  </configuration>
</plugin>
```

Kiểm tra cấu hình kế thừa/override trong effective POM để chắc chắn chỉ module dự kiến bị loại.

### 6.3. skipUpload khác skipPublishing

skipUpload=true vẫn stage artifact và tạo ZIP bundle, rồi dừng trước bước upload. Đây là cách hữu ích để review danh sách file trước khi gửi. skipPublishing=true loại module khỏi staging ngay từ đầu; nó không tạo bundle đầy đủ cho module bị skip. Đừng dùng hai tùy chọn thay thế cho nhau.

## 7. Lỗi có thể xuất hiện ở những giai đoạn khác nhau

Một release nhiều mô-đun không có một kết quả duy nhất. Dùng bảng sau để xác định điểm dừng và cách xử lý:

| Giai đoạn | Ví dụ lỗi | Kết quả có thể thấy | Việc cần làm |
| --- | --- | --- | --- |
| Reactor collection | Module không được khai báo hoặc POM không đọc được | Module vắng trong Reactor Summary hoặc build dừng sớm | Sửa aggregator/POM |
| Compile/test | telemetry-json test fail | Reactor BUILD FAILURE | Sửa module lỗi; chưa upload bundle |
| Package/sign | Một module thiếu JAR, sources/Javadoc hoặc .asc | Plugin không tạo bundle hợp lệ hoặc Portal validation fail | Sửa đúng module và tạo lại artifact/sidecar |
| Bundle staging | Module bị skip nhầm hoặc file sai GAV | Bundle thiếu component hoặc có tọa độ sai | Kiểm tra skipPublishing, excludeArtifacts, staging |
| Upload | Token, network hoặc archive lỗi | Không có deployment ID hoặc request lỗi | Kiểm tra log, token và trạng thái Portal trước retry |
| Portal validation | Một POM/chữ ký/checksum không đạt | Deployment FAILED | Đọc Validation Results theo component, sửa và tạo deployment mới |
| Publish | Portal gặp lỗi khi chuyển deployment sang công khai | PUBLISHING rồi FAILED | Giữ deployment ID, errors và kiểm tra Central Status |
| Consumer | BOM trỏ đến GAV chưa có hoặc POM parent không resolve | Dependency resolution failure | Kiểm tra từng GAV, parent/BOM và repository |

### 7.1. Một module build thất bại trước upload

Nếu failOnBuildFailure=true, Central plugin không nên upload bundle sau khi reactor build thất bại. Sửa module lỗi, chạy lại verify và xác nhận tất cả module bắt buộc đều thành công trước khi release.

--fail-at-end có thể giúp thu thập lỗi từ các module độc lập, nhưng build tổng thể vẫn phải được coi là thất bại. Không dùng --fail-never để làm pipeline tiếp tục publish khi có module lỗi.

### 7.2. Portal validation thất bại vì một component

Khi bundle đã upload, Portal tạo một deployment. Nếu validation báo component lỗi, mở Validation Results và xác định đúng module, file hoặc POM gây lỗi. Sửa tại source/build configuration, build lại artifact, ký và checksum lại file thay đổi, rồi tạo bundle mới.

Không vá một file trong ZIP đã upload. Một deployment đại diện cho bundle của lần upload đó; bundle mới cần deployment ID mới. Giữ ID cũ và errors để truy vết.

### 7.3. Publish thất bại sau khi validation đạt

Nếu deployment đã VALIDATED rồi chuyển PUBLISHING và FAILED, lưu deployment ID và lỗi. Kiểm tra trạng thái dịch vụ trước khi gửi lại. Không tạo deployment mới một cách mù quáng khi chưa biết component nào đã được công khai hoặc trạng thái cuối của deployment cũ.

Nếu Portal xác nhận deployment chưa công khai và cần upload lại, tạo bundle/deployment mới. Nếu một số GAV đã công khai từ deployment độc lập trước đó, không đưa lại cùng tọa độ đã phát hành; dùng ignorePublishedComponents hoặc chọn component còn thiếu.

## 8. deployAtEnd giảm rủi ro nhưng không atomic

Maven Deploy Plugin có tùy chọn deployAtEnd. Khi bật, các request deploy của các project được gom lại và thực hiện khi project cuối cùng có deploy execution tới phase deploy. Điều này giảm khả năng một module được deploy trước khi module khác còn chưa build xong.

Ví dụ:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-deploy-plugin</artifactId>
  <configuration>
    <deployAtEnd>true</deployAtEnd>
  </configuration>
</plugin>
```

Tuy nhiên, tài liệu Maven nêu rõ deployAtEnd **không phải atomic all-or-nothing**:

- Batch bắt đầu khi project cuối cùng có deploy execution tới phase deploy; module aggregator phía sau không chạy deploy goal vẫn có thể thất bại sau đó.
- Các request được gửi tuần tự. Nếu lỗi giữa chừng, repository đã nhận artifact trước đó vẫn giữ artifact; không có rollback tự động.
- Project có deployAtEnd=false vẫn deploy ngay trong phase của chính nó.

Vì vậy, deployAtEnd là cơ chế trì hoãn thời điểm deploy của Maven Deploy Plugin, không phải giao dịch phân tán và không phải cơ chế rollback. Cũng không nhầm nó với Central Publishing Maven Plugin: Central plugin gom artifact thành bundle và upload qua Portal, còn deployAtEnd thuộc hành vi deploy trực tiếp của Maven Deploy Plugin. [Apache Maven — Deploy Plugin: deployAtEnd](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html).

## 9. Chiến lược version và BOM khi chỉ một số module thay đổi

Không phải dự án nào cũng version tất cả module cùng lúc. Có hai chiến lược phổ biến:

| Chiến lược | Ví dụ | Ưu điểm | Điểm cần quản lý |
| --- | --- | --- | --- |
| Lockstep version | core, json, http, BOM cùng 1.4.1 | Consumer dễ hiểu một release train | Một module thay đổi có thể kéo theo phát hành lại nhiều module |
| Independent version | core 2.0.0, json 1.4.1, http 1.3.2, BOM 1.5.0 | Chỉ module thay đổi cần tăng version | BOM phải tham chiếu chính xác version tương thích của từng module |

Nếu dùng BOM, kiểm tra dependencyManagement sau khi thay đổi module:

- BOM chỉ quản lý version của các component thực sự tồn tại và đã được publish.
- Nếu module telemetry-json cần telemetry-core:1.4.1, BOM phải trỏ tới version đó.
- Khi BOM đã publish, nội dung BOM bất biến; nếu muốn sửa mapping version, phát hành version BOM mới.
- Nếu parent POM đã publish và module bên ngoài kế thừa nó, thay đổi parent cũng cần version mới và POM con phải trỏ đến parent version phù hợp.
- Nếu aggregator không được consumer tham chiếu, không nhất thiết phải publish chỉ vì nó điều phối reactor.

Ví dụ BOM cập nhật riêng module JSON:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-core</artifactId>
      <version>1.4.0</version>
    </dependency>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-json</artifactId>
      <version>1.4.1</version>
    </dependency>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-http</artifactId>
      <version>1.4.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Nếu BOM version 1.4.0 đã công khai với mapping cũ, không sửa nó. Phát hành BOM version mới, ví dụ 1.4.1, rồi hướng dẫn consumer import BOM mới.

## 10. Quy trình release nhiều mô-đun có cổng kiểm soát

Một quy trình an toàn có thể chia thành các chặng:

1. **Chốt phạm vi:** xác định module bắt buộc publish, module chỉ build, module đã publish và GAV/version của từng module.
2. **Kiểm tra reactor:** chạy mvn -B -fae clean verify để thu thập lỗi; nếu bất kỳ module bắt buộc nào fail thì dừng release.
3. **Kiểm tra POM:** xác nhận parent, BOM, dependencyManagement, GAV, license, SCM, developer metadata.
4. **Tạo artifact:** build JAR, sources/Javadoc và POM cho các module được publish.
5. **Ký và checksum:** ký từng file cần ký, tạo checksum từ file cuối cùng.
6. **Stage bundle:** Central plugin gom các component được chọn; dùng ignorePublishedComponents hoặc skipPublishing có chủ đích.
7. **Review ZIP:** kiểm tra file list, GAV, classifier, chữ ký, checksum và không có module ngoài phạm vi.
8. **Upload một deployment:** lưu deployment ID ngay khi Portal trả về.
9. **Validation:** chờ VALIDATED; nếu FAILED, sửa module lỗi và tạo bundle/deployment mới.
10. **Publish:** manual review hoặc automatic publishing theo chính sách.
11. **Consumer smoke test:** resolve từng GAV và import BOM từ một project sạch.
12. **Lưu release record:** giữ mapping giữa module, version, commit, checksum và deployment.

```mermaid
flowchart TD
    A["Chốt GAV và module scope"] --> B["Reactor verify"]
    B --> C{"Mọi module bắt buộc đạt?"}
    C -->|"Không"| D["Sửa module lỗi, verify lại"]
    D --> B
    C -->|"Có"| E["Package, sources/Javadoc, sign"]
    E --> F["Stage bundle + checksums"]
    F --> G["Review component list"]
    G --> H["Upload Portal"]
    H --> I["Lưu deployment ID"]
    I --> J["Validation"]
    J --> K{"VALIDATED?"}
    K -->|"Không"| L["Đọc lỗi, sửa và tạo deployment mới"]
    L --> E
    K -->|"Có"| M["Publish"]
    M --> N["Consumer resolve từng GAV/BOM"]
    N --> O["Release record hoàn chỉnh"]
```

### 10.1. Ví dụ Maven command cho release gate

```bash
# Chạy test/verify trên tất cả module, tiếp tục module độc lập để thu thập lỗi
mvn -B -fae clean verify

# Chỉ khi Reactor Summary cho thấy tất cả module bắt buộc SUCCESS,
# mới chạy bước release/deploy đã được bảo vệ
mvn -B clean deploy
```

Không gộp lệnh release với một bước có thể che lỗi. Nếu dùng pipeline nhiều job, job upload phải phụ thuộc vào kết quả verify thành công của toàn bộ module được phát hành.

## 11. Phục hồi khi chỉ một phần release thành công

Trước khi retry, phân loại trạng thái từng module và deployment:

| Tình huống | Cách phục hồi |
| --- | --- |
| Reactor fail trước upload | Sửa module, build lại; không cần xử lý Portal deployment nếu chưa tạo |
| Bundle upload nhưng validation FAILED | Giữ deployment ID/errors, sửa component, tạo bundle và deployment mới |
| Deployment VALIDATED nhưng chưa publish | Review; nếu bundle cần thay đổi, không publish bundle cũ và tạo deployment mới |
| Deployment PUBLISHING | Theo dõi đến trạng thái cuối; không upload lại trong lúc chưa rõ kết quả |
| Deployment PUBLISHED | Xác minh từng GAV; release đã công khai không thể ghi đè |
| Module A đã publish ở deployment trước, module B chưa publish | Giữ A ở release record; publish B với version phù hợp, dùng ignorePublishedComponents để không đóng gói lại A nếu cần |
| BOM đã publish nhưng mapping chưa đúng | Phát hành BOM version mới; không thay POM dưới cùng GAV |
| Một repository nhận artifact, repository khác lỗi khi deployAtEnd | Giữ log cho biết repository nào đã nhận; không giả định có rollback |

### 11.1. Quyết định giữ hay tăng version

- Nếu GAV chưa từng được publish, có thể sửa bundle và gửi lại version dự kiến sau khi kiểm tra Portal.
- Nếu GAV đã PUBLISHED, không được gửi nội dung khác dưới cùng GAV/version.
- Nếu một số module đã publish nhưng module khác chưa, chỉ publish các component còn thiếu hoặc version mới theo release plan.
- Nếu BOM/parent đã công khai nhưng cần sửa nội dung, tăng version BOM/parent và cập nhật các POM tiêu thụ.
- Không dùng ignorePublishedComponents để thay đổi artifact đã công khai; tùy chọn chỉ giúp loại component đã publish khỏi bundle mới.

Central giữ tính bất biến của component đã công khai. Phát hành version mới là cách sửa lỗi và duy trì khả năng tái lập cho consumer.

## 12. Release record cho từng module và deployment

Một release nhiều mô-đun cần lưu bằng chứng theo từng GAV, không chỉ ghi một dòng release thành công.

Ví dụ:

```json
{
  "release": "telemetry-platform-1.4.0",
  "gitTag": "v1.4.0",
  "commitSha": "0123456789abcdef",
  "deploymentId": "<portal-deployment-uuid>",
  "deploymentState": "PUBLISHED",
  "components": [
    {
      "gav": "com.acme.platform:telemetry-core:1.4.0",
      "included": true,
      "status": "PUBLISHED",
      "sha256": "<artifact-digest>"
    },
    {
      "gav": "com.acme.platform:telemetry-json:1.4.0",
      "included": true,
      "status": "PUBLISHED",
      "sha256": "<artifact-digest>"
    },
    {
      "gav": "com.acme.platform:telemetry-http:1.4.0",
      "included": false,
      "status": "ALREADY_PUBLISHED",
      "sha256": "<previous-artifact-digest>"
    },
    {
      "gav": "com.acme.platform:telemetry-bom:1.4.0",
      "included": true,
      "status": "PUBLISHED",
      "sha256": "<pom-digest>"
    }
  ]
}
```

Đây là ví dụ minh họa. Trong release record thực tế, giữ:

- Git tag, commit SHA và build URL.
- Module list cùng GAV/version.
- Module nào được include, skip hoặc đã publish trước.
- Bundle checksum và artifact checksum.
- Deployment ID, deployment name và publishing type.
- Validation Results, errors và trạng thái cuối.
- Người phê duyệt và thời điểm publish.
- BOM version cùng danh sách version dependency được quản lý.

Không ghi Portal token, private key hoặc passphrase vào record.

## 13. Bài thực hành: phục hồi release có module lỗi

**Bối cảnh:** Acme phát hành bốn component:

```text
com.acme.platform:telemetry-core:1.4.0
com.acme.platform:telemetry-json:1.4.0
com.acme.platform:telemetry-http:1.4.0
com.acme.platform:telemetry-bom:1.4.0
```

telemetry-json phụ thuộc telemetry-core; telemetry-http cũng phụ thuộc telemetry-core. BOM quản lý version của cả ba thư viện. Trong lần release đầu:

- telemetry-core build và package thành công.
- telemetry-json thất bại integration test.
- telemetry-http build thành công.
- telemetry-bom build thành công.

### Phần A — Reactor failure

1. Chạy mvn -B -fae clean verify.
2. Ghi Reactor Summary và xác định module nào fail.
3. Giải thích vì sao không được upload bundle khi một module bắt buộc chưa đạt.
4. Sửa telemetry-json, chạy lại verify.
5. Xác nhận toàn bộ module cần publish đều SUCCESS.

### Phần B — Bundle và Portal validation

1. Kiểm tra Central plugin failOnBuildFailure=true.
2. Xác định module nào cần publish, module nào chỉ phục vụ build.
3. Tạo JAR, sources/Javadoc, chữ ký và checksum.
4. Tạo bundle, kiểm tra file list và GAV.
5. Upload và lưu deployment ID.
6. Giả lập validation lỗi ở POM của telemetry-http; ghi lại errors.
7. Sửa POM, tạo bundle mới và deployment ID mới.
8. Theo dõi deployment mới đến VALIDATED.

### Phần C — Module đã publish từ trước

1. Giả sử telemetry-core:1.4.0 đã PUBLISHED trong lần trước.
2. Chuẩn bị telemetry-json:1.4.1 và BOM version mới 1.4.1.
3. Bật ignorePublishedComponents=true nếu cần loại các component đã công khai khỏi bundle.
4. Xác nhận BOM mới quản lý đúng telemetry-core:1.4.0 và telemetry-json:1.4.1.
5. Publish deployment mới và kiểm tra consumer project import BOM 1.4.1.

### Câu hỏi đánh giá

1. Maven reactor sắp xếp module dựa trên những quan hệ nào?
2. Vì sao dependencyManagement không tự quyết định reactor order?
3. --fail-at-end khác --fail-fast thế nào?
4. Vì sao không dùng --fail-never trong release pipeline?
5. failOnBuildFailure=true bảo vệ giai đoạn nào?
6. ignorePublishedComponents giải quyết tình huống gì trong multi-module project?
7. skipPublishing có tạo bundle cho module bị skip không?
8. skipUpload khác skipPublishing thế nào?
9. deployAtEnd=true có rollback nếu deploy một module thất bại giữa batch không?
10. Nếu BOM đã PUBLISHED với version sai, có thể sửa cùng GAV không?
11. Nếu một module đã PUBLISHED và module khác chưa, nên xử lý ra sao?
12. Vì sao cần lưu deployment ID cùng trạng thái của từng GAV?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | Dependency trực tiếp, parent module, plugin declaration/dependency, build extension và thứ tự modules khi không có quy tắc khác. |
| 2 | Maven chỉ dùng quan hệ đã được khởi tạo để sắp xếp; dependencyManagement là metadata quản lý version, không phải dependency thực thi. |
| 3 | --fail-fast dừng ngay module đầu tiên lỗi; --fail-at-end tiếp tục module độc lập và báo lỗi ở cuối. |
| 4 | Maven có thể trả exit code 0 dù module báo BUILD FAILURE. |
| 5 | Ngăn Central plugin upload/publish khi build đã thất bại. |
| 6 | Loại component đã publish trước đó khỏi bundle để chỉ gửi component mới/cập nhật. |
| 7 | Không. Module bị skip không được stage và không nằm trong bundle. |
| 8 | skipUpload vẫn tạo bundle rồi dừng; skipPublishing loại module khỏi bundle. |
| 9 | Không. Deploy requests có thể chạy tuần tự; một phần đã publish sẽ không tự rollback. |
| 10 | Không. Phát hành version BOM mới. |
| 11 | Giữ release record của module đã publish, chỉ phát hành component còn thiếu hoặc version mới; không ghi đè GAV cũ. |
| 12 | Để liên kết build, bundle, Portal deployment và trạng thái từng component phục vụ audit/khôi phục. |

## 14. Checklist trước khi publish multi-module

- [ ] Đã phân loại aggregator, parent POM, BOM và module tạo artifact.
- [ ] Đã xác định module nào cần publish và module nào chỉ build/test.
- [ ] Reactor order và dependency graph đã được kiểm tra.
- [ ] Không import BOM được định nghĩa trong submodule của chính POM đang import.
- [ ] Build/test tất cả module bắt buộc đều thành công.
- [ ] failOnBuildFailure được giữ true.
- [ ] Không dùng --fail-never trong release gate.
- [ ] Đã chọn ignorePublishedComponents, skipPublishing, excludeArtifacts có chủ đích.
- [ ] Đã kiểm tra bundle ZIP chứa đúng GAV và sidecar.
- [ ] POM/BOM/parent có metadata và version alignment phù hợp.
- [ ] Đã lưu bundle checksum và deployment ID.
- [ ] Đã chờ Portal validation trước khi publish.
- [ ] Đã kiểm tra trạng thái từng GAV sau publish.
- [ ] Nếu dùng Maven Deploy Plugin, hiểu deployAtEnd không atomic và không rollback.
- [ ] Nếu component đã PUBLISHED cần sửa, đã chọn version mới.

## 15. Tài liệu tham khảo chính thức

- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven reactor, thứ tự module, fail-fast, fail-at-end và resume.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependencyManagement, BOM import và giới hạn khi import BOM từ submodule.
- [Apache Maven — Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): deployAtEnd, retry và hành vi deploy nhiều module.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): bundle, failOnBuildFailure, ignorePublishedComponents, skipPublishing, skipUpload, autoPublish và waitUntil.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): metadata POM, sources/Javadoc, chữ ký và checksum.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): release đã công khai không thể bị sửa hoặc ghi đè.

Các GAV, module name và deployment ID trong bài là ví dụ. Khi vận hành thật, đối chiếu Reactor Summary, effective POM, danh sách file trong bundle và trạng thái Portal cho từng deployment; không suy ra toàn bộ release thành công chỉ từ kết quả của một module.
