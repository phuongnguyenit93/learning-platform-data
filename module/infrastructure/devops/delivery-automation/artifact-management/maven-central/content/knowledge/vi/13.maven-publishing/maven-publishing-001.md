# Vai trò của central-publishing-maven-plugin trong quy trình Portal

Central Publisher Portal là nơi tiếp nhận, kiểm tra và phát hành các artifact Maven Central. Để một dự án Maven gửi release qua Portal, nhóm có thể dùng **`org.sonatype.central:central-publishing-maven-plugin`**. Plugin kết nối lifecycle Maven với quy trình Portal: tập hợp artifact đã build, chuẩn bị cấu trúc bundle, tạo checksum, xác thực bằng user token, upload deployment và theo dõi trạng thái xử lý.

Plugin đóng vai trò **cầu nối xuất bản** giữa Maven và Central Portal. Nó không thay thế việc chuẩn bị thư viện, viết POM đúng chuẩn, tạo Sources/Javadoc JAR, ký GPG/PGP hoặc kiểm tra chất lượng artifact. Hiểu rõ ranh giới này giúp phân công đúng trách nhiệm cho từng bước trong pipeline phát hành.

Bài học thuộc chương **Xuất bản với Maven** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, tập trung vào vai trò, cấu hình và hành vi của plugin trong quy trình Portal.

## 1. Plugin nằm ở đâu trong chuỗi phát hành?

Một quy trình Maven Central thường có các bước:

1. Chuẩn bị source, GAV, POM và metadata dự án.
2. Build, chạy test và tạo artifact chính cùng các artifact bổ trợ.
3. Tạo chữ ký GPG/PGP cho các tệp cần ký.
4. Để Central Publishing Maven Plugin thu thập các tệp, tạo checksum và đóng gói bundle.
5. Plugin dùng user token trong Maven `settings.xml` để upload bundle lên Central Portal.
6. Portal kiểm tra bundle và chuyển deployment qua các trạng thái xử lý.
7. Người dùng publish thủ công sau validation hoặc cấu hình auto-publish.
8. Kiểm tra bản phát hành đã có trên Maven Central và thử tiêu thụ từ một dự án độc lập.

Sơ đồ vai trò:

```mermaid
flowchart TD
    A[Source, GAV và POM] --> B[Maven build và tests]
    B --> C[JAR, Sources, Javadoc]
    C --> D[Ký GPG/PGP]
    D --> E[Central Publishing Maven Plugin]
    E --> F[Stage files và tạo checksums]
    F --> G[Bundle ZIP]
    G --> H[Upload bằng Portal user token]
    H --> I[Central Portal validation]
    I --> J{Publish mode}
    J -- Manual --> K[Người có quyền xác nhận Publish]
    J -- Automatic --> L[Portal tự publish sau validation]
    K --> M[Maven Central]
    L --> M
    M --> N[Consumer verification]
```

Plugin đảm nhiệm chủ yếu các bước E đến I, đồng thời có thể điều khiển cách chờ và publish theo cấu hình. Những bước chuẩn bị trước đó vẫn thuộc trách nhiệm của dự án và các plugin chuyên dụng khác.

## 2. Cài đặt plugin trong POM

Theo tài liệu Sonatype hiện hành tại thời điểm biên soạn, phiên bản plugin được tài liệu hướng dẫn là **0.12.0** (phát hành ngày 13-10-2026). Nên ghim một phiên bản cụ thể trong POM và kiểm tra release notes trước khi nâng cấp.

Cấu hình tối thiểu:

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
            </configuration>
        </plugin>
    </plugins>
</build>
```

Ý nghĩa các phần chính:

- `groupId` và `artifactId` xác định plugin của Sonatype Central Portal.
- `version` ghim phiên bản plugin được dự án sử dụng.
- `extensions=true` đăng ký extension để plugin tích hợp vào quá trình deploy của Maven.
- `publishingServerId` trỏ đến server ID chứa credential Portal trong `settings.xml`.

Với cấu hình extension ở trên, lệnh `mvn deploy` sẽ kích hoạt goal publish được plugin tích hợp vào lifecycle. Dự án thông thường không cần tự viết một lệnh curl upload bundle hoặc tự quản lý endpoint Portal trong POM.

Không nhầm plugin này với `maven-deploy-plugin` truyền thống đẩy file lên một repository manager bằng `distributionManagement`. Central Publishing Maven Plugin tạo bundle theo yêu cầu Portal và gửi bundle tới Central Publisher Portal. Cấu hình phát hành legacy qua OSSRH/Nexus Staging là một workflow khác.

## 3. Cấp credential bằng Maven settings.xml

Plugin cần user token Central Portal. Tạo token trong trang [User Tokens](https://central.sonatype.com/usertoken), sau đó lưu cặp token username/password trong Maven settings. Ví dụ:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Ví dụ dùng biến môi trường minh họa cách tách secret khỏi POM. Cần xác nhận cơ chế nội suy biến môi trường mà môi trường Maven/CI đang dùng; có thể tạo settings file tạm từ secret store trước khi gọi Maven. Không commit token thật vào repository và không in settings chứa credential ra log.

Giá trị:

```xml
<publishingServerId>central</publishingServerId>
```

phải trùng với:

```xml
<server>
    <id>central</id>
    ...
</server>
```

Nếu ID khác nhau, Maven không lấy đúng credential cho plugin. Đây là nguyên nhân phổ biến của lỗi không tìm thấy server credentials.

Một pipeline CI nên:

- Đọc token từ secret store hoặc CI protected secret.
- Chỉ cấp secret cho job phát hành đã được bảo vệ.
- Không bật shell tracing hoặc debug có thể in token.
- Giới hạn quyền và thời hạn token theo chính sách tổ chức.
- Thu hồi/thay token khi lộ hoặc người sở hữu không còn trách nhiệm phát hành.

**User token chỉ xác thực publishing client.** Tài khoản vẫn phải có quyền publish trên namespace chứa `groupId`; token hợp lệ không tự cấp namespace permission.

## 4. Điều gì xảy ra khi chạy mvn deploy?

Với dự án đã cấu hình plugin và các prerequisite phát hành, lệnh:

```bash
mvn clean deploy
```

chạy các pha lifecycle Maven trước deploy, như validate, compile, test, package, verify và deploy. Khi đến phần publish, plugin thực hiện các công việc chính:

1. **Kiểm tra build và module:** xác định các module/artifact cần đưa vào deployment.
2. **Stage artifact:** sao chép POM, JAR và các file đã attach vào staging directory theo Maven Repository Layout.
3. **Chuẩn bị checksum:** tạo checksum cho các file trong bundle theo cấu hình `checksums`.
4. **Tạo bundle ZIP:** gom nội dung staging thành bundle theo cấu trúc mà Portal chấp nhận.
5. **Xác thực và upload:** lấy credential từ server ID đã cấu hình và gửi bundle tới Central Portal.
6. **Theo dõi deployment:** tùy `waitUntil`, plugin chờ trạng thái uploaded, validated hoặc published.
7. **Trả kết quả cho Maven:** báo trạng thái hoặc lỗi upload/validation/publishing theo mức chờ đã chọn.

Ví dụ log có thể thể hiện các bước như:

```text
--- central-publishing-maven-plugin:0.12.0:publish ... ---
Using Central baseUrl: https://central.sonatype.com
Using credentials from server id central in settings.xml
Staging files
Generate checksums
Creating central-bundle.zip
Uploading bundle
Deployment will require manual publishing
Waiting until deployment is validated
Deployment has been validated
```

Đây là log minh họa rút gọn; nội dung và thứ tự dòng thực tế có thể khác theo phiên bản plugin và số module. Không lưu hoặc chia sẻ log nếu có thông tin nhạy cảm; plugin hiện hành đã có các cải tiến giảm việc log chi tiết xác thực.

## 5. Phân biệt upload, validation và publish

Một điểm dễ gây nhầm là `mvn deploy` kết thúc bằng `BUILD SUCCESS` không nhất thiết đồng nghĩa artifact đã xuất hiện công khai trên Maven Central.

Portal xử lý deployment qua các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Deployment đã được tiếp nhận và chờ xử lý. |
| `VALIDATING` | Portal đang kiểm tra bundle. |
| `VALIDATED` | Bundle đã vượt qua validation. |
| `PUBLISHING` | Portal đang đưa artifact lên Maven Central. |
| `PUBLISHED` | Deployment đã được phát hành thành công. |
| `FAILED` | Upload, validation hoặc publish gặp lỗi; cần xem chi tiết. |

Với cấu hình tối thiểu, `autoPublish` mặc định là `false`. Plugin chờ tới khi Portal xác nhận validation thành công; deployment sau đó cần người có quyền vào Portal và chọn Publish. Vì vậy, `BUILD SUCCESS` ở chế độ này thường xác nhận quá trình upload và validation đã đạt, không phải bước publish công khai đã hoàn tất.

### Chế độ publish thủ công

Cấu hình thủ công phù hợp khi cần kiểm tra bundle, xác nhận metadata, xem nội dung deployment hoặc yêu cầu người chịu trách nhiệm phê duyệt trước khi phát hành:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>${project.groupId}:${project.artifactId}:${project.version}</deploymentName>
    <autoPublish>false</autoPublish>
    <waitUntil>validated</waitUntil>
</configuration>
```

Sau khi Maven hoàn tất và Portal báo deployment đã validated:

1. Đăng nhập Central Publisher Portal bằng tài khoản có quyền publish.
2. Mở trang Deployments và chọn đúng deployment name/ID.
3. Kiểm tra trạng thái và các thông tin bundle.
4. Chỉ chọn Publish sau khi review đạt yêu cầu.
5. Theo dõi tới trạng thái PUBLISHED rồi kiểm tra repository công khai.

### Chế độ tự động publish

Trong CI/CD có approval gate và điều kiện phát hành đã được kiểm soát, có thể bật:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>${project.groupId}:${project.artifactId}:${project.version}</deploymentName>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
```

`autoPublish=true` cho phép Portal tự publish sau khi bundle vượt qua validation. `waitUntil=published` yêu cầu plugin tiếp tục chờ đến khi deployment được công bố. Tùy chọn `waitUntil=published` yêu cầu automatic publishing.

Không bật auto-publish chỉ để rút ngắn thời gian pipeline nếu nhóm chưa có kiểm tra trước publish và cơ chế phê duyệt phù hợp. Một khi release được publish, version trên Maven Central có tính bất biến; sai sót thường cần phát hành version mới.

## 6. Các tùy chọn cấu hình cần hiểu

| Tùy chọn | Vai trò | Giá trị mặc định/ghi chú |
| --- | --- | --- |
| `publishingServerId` | Server ID trong Maven settings chứa user token. | `central`. |
| `autoPublish` | Tự publish sau validation. | `false`; mặc định cần publish thủ công. |
| `waitUntil` | Trạng thái plugin sẽ chờ. | `validated`; các giá trị gồm `uploaded`, `validated`, `published`. |
| `checksums` | Chọn checksum plugin tạo. | `all`: MD5, SHA-1, SHA-256, SHA-512; `required`: MD5 và SHA-1; `none`: không tạo. |
| `deploymentName` | Tên hiển thị trên trang Deployments. | Mặc định là `Deployment`; nên đặt tên dễ truy vết. |
| `centralBaseUrl` | Base URL cho release upload. | Mặc định `https://central.sonatype.com`. |
| `outputDirectory` | Nơi plugin lưu bundle đầu ra. | Mặc định `target/central-publishing`. |
| `outputFilename` | Tên bundle ZIP. | Mặc định `central-bundle.zip`. |
| `stagingDirectory` | Thư mục stage file trước khi đóng gói. | Mặc định `central-staging`. |
| `waitMaxTime` | Thời gian tối đa chờ trạng thái. | Mặc định 1800 giây; tài liệu không cho đặt thấp hơn 1800. |
| `waitPollingInterval` | Khoảng thời gian giữa các lần kiểm tra. | Mặc định 5 giây; tài liệu không cho thấp hơn 5. |
| `skipUpload` | Stage và tạo bundle nhưng không upload. | Dùng khi cần upload thủ công qua Portal. |
| `skipPublishing` | Loại artifact của module khỏi bundle. | Không tạo bundle thay cho module bị bỏ qua. |
| `excludeArtifacts` | Loại component theo artifactId khỏi bundle. | Dùng có chủ đích và kiểm tra kết quả. |
| `ignorePublishedComponents` | Bỏ qua component đã từng publish trong build multi-module. | Hữu ích khi chỉ phát hành module mới/thay đổi. |
| `centralSnapshotsUrl` | Đích upload snapshot. | Có thể fallback sang `distributionManagement` khi không khai báo. |

### Ba mức chờ không giống nhau

- `waitUntil=uploaded`: chỉ chờ upload hoàn tất. Lỗi validation có thể chưa được phản ánh trong kết quả Maven; cần xem Portal.
- `waitUntil=validated`: chờ upload và validation. Đây là mặc định.
- `waitUntil=published`: chờ upload, validation và publish. Cần `autoPublish=true`.

Nếu pipeline chỉ cần tạo deployment và giao cho người khác review, `validated` thường phù hợp. Nếu pipeline cần kết quả cuối cùng của publish trước khi đánh dấu job thành công, dùng `autoPublish=true` cùng `published` sau khi đã thiết kế approval và kiểm soát release.

## 7. Plugin tạo checksum nhưng không thay thế các prerequisite

Central Publishing Maven Plugin có thể tạo checksum cho các file trong bundle. Theo mặc định `checksums=all` tạo MD5, SHA-1, SHA-256 và SHA-512. Tuy nhiên, plugin **không tự tạo tất cả thành phần cần thiết** cho một bundle hợp lệ.

| Thành phần | Plugin Central Publishing có tự tạo không? | Trách nhiệm |
| --- | --- | --- |
| Bundle ZIP theo cấu trúc Portal | Có | Plugin stage và bundle artifact. |
| Checksum | Có, theo cấu hình `checksums`. | Plugin tạo checksum cho các file bundle. |
| JAR chính | Không | Maven build/package tạo. |
| Sources JAR | Không | Cấu hình Maven Source Plugin hoặc cơ chế tương ứng. |
| Javadoc JAR | Không | Cấu hình Maven Javadoc Plugin và xử lý Javadoc build. |
| Chữ ký GPG/PGP `.asc` | Không | Cấu hình GPG signing plugin/quy trình ký riêng. |
| Các trường POM bắt buộc | Không enforce đầy đủ | Nhóm phát hành phải kiểm tra POM theo requirements. |
| Namespace ownership/permission | Không | Tài khoản Portal và namespace phải được xác minh/cấp quyền. |
| Chất lượng mã và dependency | Không | Test, review, scan và consumer verification của dự án. |

Không được hiểu `mvn deploy` thành một lệnh tự động biến source thành bundle đáp ứng mọi yêu cầu Maven Central. Nếu Sources/Javadoc JAR hoặc chữ ký còn thiếu, Portal có thể từ chối bundle hoặc người phát hành chưa đáp ứng yêu cầu phân phối.

Plugin tạo checksum không đồng nghĩa checksum là chữ ký. Checksum giúp phát hiện file không khớp digest; chữ ký GPG/PGP gắn nội dung với khóa ký và cần được cấu hình riêng. Xem [Requirements](https://central.sonatype.org/publish/requirements/) và [GPG Signatures](https://central.sonatype.org/publish/requirements/gpg/).

## 8. Tạo bundle trước để kiểm tra thủ công

Có thể muốn xem bundle trước khi gửi lên Portal. Khi đó dùng `skipUpload`:

```bash
mvn clean deploy -Dcentral.skipUpload=true
```

Plugin vẫn stage artifact và tạo bundle, sau đó dừng trước bước upload. Theo cấu hình mặc định, bundle thường nằm tại:

```text
target/central-publishing/central-bundle.zip
```

Có thể mở ZIP và kiểm tra:

- Đường dẫn GAV theo Maven Repository Layout.
- POM có đủ trường metadata và dependency.
- JAR chính, sources và Javadoc đúng version.
- Chữ ký `.asc` có mặt cho các file cần ký.
- Checksum được tạo theo cấu hình.
- Không có file tạm, log, artifact ngoài phạm vi hoặc credential.

Sau khi review, có thể upload bundle qua giao diện Central Publisher Portal. `skipUpload` không có nghĩa bỏ qua việc tạo bundle và không phải cách để bỏ module khỏi publication.

### Phân biệt skipUpload và skipPublishing

| Cấu hình | Hành vi |
| --- | --- |
| `skipUpload=true` | Vẫn stage và bundle; không upload. Dùng khi muốn kiểm tra hoặc upload thủ công. |
| `skipPublishing=true` | Artifact của module bị loại ngay khỏi staging/bundle; không có bundle cho module đó. |
| `excludeArtifacts` | Loại component theo artifactId khỏi bundle. |

Trong dự án multi-module, chọn nhầm `skipPublishing` khi định tạo bundle để upload thủ công sẽ khiến artifact bị thiếu. Nếu chỉ muốn tạo ZIP mà không gửi Portal, dùng `skipUpload`.

## 9. Dự án multi-module và component đã publish

Với reactor nhiều module, plugin có thể stage nhiều component trong cùng bundle. Cần xác định rõ module nào sẽ phát hành và version nào đã tồn tại trên Central.

Một số tùy chọn hữu ích:

- `skipPublishing`: bỏ module cụ thể khỏi bundle.
- `excludeArtifacts`: loại artifact theo artifactId.
- `ignorePublishedComponents`: bỏ qua component đã publish trước đó, hữu ích khi chỉ muốn gửi các module mới hoặc thay đổi trong reactor.

Ví dụ tổ chức module:

```text
acme-platform/
├── pom.xml
├── acme-api/
├── acme-core/
└── acme-cli/
```

Nếu chỉ thay đổi `acme-cli`, việc gửi lại parent và các module đã phát hành có thể khiến bundle bị từ chối do version bất biến. Cấu hình loại trừ phải phản ánh chính xác release plan. Không dùng `ignorePublishedComponents` để che lỗi version hoặc bỏ qua thành phần mà module mới thực sự cần; luôn kiểm tra bundle ZIP và dependency graph.

## 10. Snapshot publishing và release publishing

Plugin hỗ trợ đường dẫn snapshot riêng qua `centralSnapshotsUrl`; nếu không khai báo, có thể fallback sang `distributionManagement` của dự án theo tài liệu plugin. Đây là luồng dành cho snapshot, tách biệt với release version bất biến trên Maven Central.

Ví dụ:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <centralSnapshotsUrl>https://central.sonatype.com/repository/maven-snapshots/</centralSnapshotsUrl>
</configuration>
```

Không dùng `-SNAPSHOT` như một release version để phát hành lên Maven Central release. Khi chuẩn bị release, chốt version cố định, tạo bundle đúng tọa độ và kiểm tra đường đi tương ứng.

## 11. Lỗi thường gặp khi dùng plugin

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy credential server | `publishingServerId` không khớp `settings.xml` hoặc Maven nạp settings khác. | Kiểm tra server ID và settings path mà CI dùng. |
| `401 Unauthorized` | User token sai, hết hạn hoặc bị thu hồi. | Tạo/đặt lại token đúng Portal account; không đưa token vào log. |
| `403 Forbidden` | Tài khoản không có quyền publisher cho namespace/GAV. | Kiểm tra namespace Verified và quyền thành viên. |
| Bundle validation thất bại | Thiếu POM metadata, chữ ký, Sources/Javadoc hoặc cấu trúc file. | Xem chi tiết validation trên Portal và rà soát bundle ZIP. |
| Maven báo BUILD SUCCESS nhưng artifact chưa có trên Central | Chỉ upload/validation thành công; autoPublish=false nên còn manual publish. | Mở deployment trên Portal và kiểm tra trạng thái. |
| Pipeline kết thúc trước khi publish hoàn tất | `waitUntil=uploaded` hoặc `validated`. | Chọn `published` cùng autoPublish nếu cần đợi trạng thái cuối. |
| Bundle thiếu module | Dùng `skipPublishing` hoặc `excludeArtifacts` không đúng. | Mở ZIP và kiểm tra module đã stage. |
| Bundle chứa component đã publish | Multi-module build gửi lại version bất biến. | Xem `ignorePublishedComponents`, version và release plan. |
| Build bằng Maven 4.x gặp lỗi plugin | Tài liệu Sonatype hiện liệt kê publishing với Maven 4.x là known issue. | Dùng phiên bản Maven được hỗ trợ trong release workflow và kiểm tra known issues/release notes trước khi nâng cấp. |

Theo trang tài liệu Sonatype được cập nhật cùng plugin 0.12.0, publishing bằng Maven 4.x.x vẫn được liệt kê trong **Known Issues**. Khi triển khai pipeline, kiểm tra mục này trước khi nâng Maven; không suy ra plugin tương thích chỉ vì Maven 3 build thành công.

## 12. Ví dụ cấu hình release có kiểm soát

Ví dụ sau chọn publish thủ công sau khi validation, phù hợp khi nhóm muốn review deployment trên Portal:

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
                <deploymentName>${project.groupId}:${project.artifactId}:${project.version}</deploymentName>
                <autoPublish>false</autoPublish>
                <waitUntil>validated</waitUntil>
                <checksums>all</checksums>
                <failOnBuildFailure>true</failOnBuildFailure>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Với CI/CD đã có approval gate, test, kiểm tra POM, chữ ký và quyền namespace, có thể thay:

```xml
<autoPublish>true</autoPublish>
<waitUntil>published</waitUntil>
```

Không nên bật tự động publish trước khi chứng minh pipeline chỉ chạy từ tag/release đã duyệt, secret được bảo vệ, và mọi prerequisite đã được kiểm tra. Một lần cấu hình sai có thể phát hành nhầm component/version mà không thể ghi đè như file thông thường.

## 13. Bài thực hành: đọc kết quả mvn deploy

Một dự án `dev.acme:retry-client:1.6.0` cấu hình plugin 0.12.0 với:

```xml
<publishingServerId>central</publishingServerId>
<autoPublish>false</autoPublish>
<waitUntil>validated</waitUntil>
```

Maven log kết thúc:

```text
Uploaded bundle successfully, deployment name: dev.acme:retry-client:1.6.0
Deployment will require manual publishing
Waiting until deployment ... is validated
Deployment ... has been validated
BUILD SUCCESS
```

**Câu hỏi:**

1. Plugin đã hoàn thành những công việc gì?
2. Artifact đã được publish công khai chưa?
3. Ai cần thực hiện bước tiếp theo?
4. Nếu muốn CI tự publish và chờ đến khi hoàn tất, thay đổi cấu hình nào?
5. Nếu muốn xem ZIP trước khi upload, dùng `skipUpload` hay `skipPublishing`?

**Hướng giải:**

1. Plugin đã stage artifact, tạo checksum, đóng bundle, upload bundle và chờ Portal validation.
2. Chưa thể kết luận đã publish; cấu hình `autoPublish=false` nên deployment cần thao tác Publish thủ công.
3. Người có quyền publish trong Central Portal cần review deployment và xác nhận Publish.
4. Bật `autoPublish=true` và đặt `waitUntil=published`; đồng thời bảo đảm CI có release gate phù hợp.
5. Dùng `-Dcentral.skipUpload=true` để tạo ZIP nhưng không upload. `skipPublishing` loại module khỏi bundle.

## 14. Checklist trước và sau khi chạy plugin

| Thời điểm | Kiểm tra |
| --- | --- |
| Trước build | Namespace Verified; account có quyền; version release đúng; POM và metadata đạt yêu cầu. |
| Trước deploy | Sources/Javadoc đã tạo; chữ ký GPG/PGP có đủ; resource và artifact đã kiểm tra. |
| Maven settings | User token nằm trong secret store; server ID khớp `publishingServerId`. |
| Plugin config | Version được ghim; deploymentName dễ nhận diện; autoPublish/waitUntil đúng chính sách. |
| Bundle | Đã kiểm tra ZIP nếu cần; không có module/file ngoài phạm vi. |
| Sau upload | Ghi deployment ID và xem trạng thái trên Portal. |
| Sau validation | Publish thủ công hoặc xác nhận auto-publish đã chạy. |
| Sau PUBLISHED | Tải POM/JAR từ Maven Central, so sánh version/checksum và chạy consumer smoke test. |
| Bằng chứng | Lưu commit, build log, deployment ID, trạng thái, checksum và kết quả consumer test. |

Vai trò của `central-publishing-maven-plugin` là đưa kết quả build Maven vào đúng quy trình Central Publisher Portal: stage artifact, tạo bundle/checksum, xác thực bằng user token, upload và theo dõi trạng thái. Chất lượng bundle vẫn phụ thuộc vào các bước chuẩn bị POM, JAR, Sources/Javadoc và chữ ký trước đó; quyết định publish phụ thuộc vào cấu hình manual/automatic và quyền của tài khoản. Khi phân biệt được những trách nhiệm này, nhóm có thể thiết kế pipeline Maven Central rõ ràng, kiểm soát được deployment và tránh nhầm một lần upload thành một release đã công bố.

## Tài liệu chính thức

- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — cấu hình plugin, credentials, lifecycle `mvn deploy`, autoPublish, waitUntil và các tùy chọn.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — POM, checksum, chữ ký và các prerequisite của bundle.
- [Sonatype – Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/) — tạo user token dùng trong Maven settings.
- [Sonatype – GPG Signatures](https://central.sonatype.org/publish/requirements/gpg/) — tạo chữ ký GPG/PGP cho artifact.
- [Sonatype – Publisher Portal](https://central.sonatype.org/publish/publish-portal/) — quy trình và trạng thái deployment trong Portal.
