# Giữ release bất biến và xác định quy tắc cập nhật snapshot trong Sonatype Nexus Repository

## 1. Mục tiêu: phát hành có thể tái lập, thử nghiệm có thể cập nhật

Trong chuỗi build và phát hành, **Sonatype Nexus Repository** nhận artifact do CI/CD publish vào hosted repository, phân phối chúng cho developer hoặc môi trường triển khai, đồng thời có thể cung cấp dependency bên ngoài qua proxy và group repository. Đối với Maven, hai nhóm artifact quan trọng nhất có vòng đời khác nhau:

- **Release** là phiên bản đã được phê duyệt để sử dụng ổn định, ví dụ `com.example:payment-api:2.4.0`. Cùng một tọa độ release phải luôn trỏ tới **cùng nội dung đã phát hành**; muốn sửa lỗi phải phát hành phiên bản mới.
- **Snapshot** là phiên bản đang phát triển, ví dụ `com.example:payment-api:2.5.0-SNAPSHOT`. Tọa độ logic này có thể được publish nhiều lần để phản ánh các build mới; Maven thường sử dụng metadata để xác định bản snapshot timestamped tương ứng.

Bài học **Quy trình xuất bản** tập trung vào cách thiết kế ranh giới này trong Nexus và trong pipeline, sao cho bản release không bị thay đổi âm thầm nhưng nhóm phát triển vẫn có thể cập nhật snapshot khi cần.

Sau bài học, bạn có thể:

1. Phân biệt tọa độ release bất biến với tọa độ snapshot có thể thay đổi theo lần build.
2. Cấu hình Maven hosted repository, **Version policy** và **Deployment policy** phù hợp trong Nexus.
3. Viết cấu hình Maven `distributionManagement` và `settings.xml` để đưa release/snapshot tới đúng kho.
4. Xác định quy tắc ai được publish, thời điểm được cập nhật snapshot và cách quản lý cache Maven.
5. Thiết kế kiểm tra CI/CD, lưu bằng chứng checksum, giữ khả năng rollback và đặt chính sách retention.
6. Chẩn đoán lỗi redeploy, 401/403, 400/409, metadata snapshot cũ hoặc mất artifact sau cleanup.

> **Phạm vi và giả định:** Các ví dụ lấy Maven 2 hosted repository trên Nexus Repository 3 với tên `maven-releases` và `maven-snapshots`. URL `https://nexus.example.org`, tên nhóm và phiên bản chỉ là minh họa. Tên lựa chọn UI, mã lỗi, cơ chế giữ/xóa nội dung và khả năng của từng format thay đổi theo phiên bản/edition Nexus; cần đối chiếu hệ thống thực tế khi triển khai.

## 2. Release bất biến khác snapshot cập nhật được như thế nào?

| Tiêu chí | Release | Snapshot |
| --- | --- | --- |
| Tọa độ ví dụ | `com.example:payment-api:2.4.0` | `com.example:payment-api:2.5.0-SNAPSHOT` |
| Mục đích | Mốc phát hành đã duyệt, có thể truy vết và rollback | Chia sẻ kết quả build đang phát triển |
| Hành vi mong muốn | Cùng version không bị publish lại với byte khác | Nhiều lần publish trong vòng đời phát triển |
| Repository khuyến nghị | Maven hosted `maven-releases` | Maven hosted `maven-snapshots` |
| Version policy | **Release** | **Snapshot** |
| Deployment policy thường dùng | **Disable redeploy** | **Allow redeploy** để cập nhật metadata/asset khi cần |
| Quyền CI | Chỉ job phát hành được ủy quyền | Job snapshot được ủy quyền, giới hạn branch/project |
| Consumer | Pin version cụ thể, kiểm tra checksum | Có thể thấy build mới theo update policy/metadata |
| Retention | Giữ theo chính sách phát hành, rollback và tuân thủ | Dọn bản thử cũ theo thời gian/số bản, trừ bản cần điều tra |
| Sử dụng trong production | Phù hợp sau khi phê duyệt | Thường không phù hợp làm mốc triển khai dài hạn |

**Bất biến (immutability)** nghĩa là một artifact đã phát hành với cùng danh tính không bị thay byte âm thầm. Đây là **yêu cầu về quy trình và quyền**, không chỉ là một nhãn `RELEASE` trên tên tệp. Nếu người quản trị có quyền xóa rồi upload lại artifact, nếu blob store bị sửa thủ công, hoặc nếu client resolve sai repository, kết quả vẫn có thể khác dự kiến.

Vì vậy, muốn giữ release bất biến phải có **nhiều lớp bảo vệ**: deployment policy ở repository, RBAC/credential CI, quy trình duyệt phát hành, bằng chứng build, checksum và backup/giám sát. Trong khi đó, snapshot phải được cập nhật **có quy tắc**, không phải cho phép mọi người ghi đè tùy ý.

## 3. Hai loại định danh: Maven coordinates và byte artifact

### 3.1. Release: danh tính cố định cho một bộ artifact

Một release Maven thường bao gồm một component logic với nhiều asset:

```text
Repository: maven-releases
Component:  com.example:payment-api:2.4.0

Assets:
  com/example/payment-api/2.4.0/payment-api-2.4.0.pom
  com/example/payment-api/2.4.0/payment-api-2.4.0.jar
  com/example/payment-api/2.4.0/payment-api-2.4.0-sources.jar  (nếu publish)
```

Trong một lần phát hành chuẩn, mỗi asset có path và checksum riêng. Nếu `payment-api-2.4.0.jar` ở buổi sáng khác byte so với buổi chiều, dù Maven coordinates không đổi, khả năng tái lập và truy vết bản release bị phá vỡ.

Lệnh `mvn deploy` có thể xuất nhiều asset (POM, JAR, sources, javadoc, signature khi cấu hình). Đừng đánh giá “release đã thành công” chỉ bằng một file JAR xuất hiện: cần xác nhận đủ asset mà consumer cần và checksum tương ứng.

### 3.2. Snapshot: tọa độ logic có thể trỏ sang bản timestamped mới

Trong Maven, phiên bản `2.5.0-SNAPSHOT` là một **base version** đang phát triển. Khi Maven deploy snapshot theo cách timestamped thông dụng, Nexus nhận các asset có tên chứa thời gian và build number, ví dụ minh họa:

```text
Repository: maven-snapshots
Logical version: 2.5.0-SNAPSHOT

Lần publish A:
  payment-api-2.5.0-20261130.083000-1.pom
  payment-api-2.5.0-20261130.083000-1.jar

Lần publish B:
  payment-api-2.5.0-20261130.101500-2.pom
  payment-api-2.5.0-20261130.101500-2.jar

Metadata:
  .../2.5.0-SNAPSHOT/maven-metadata.xml
```

Các timestamp/build number phía trên **chỉ minh họa**, không phải tên file đã được sinh bởi hệ thống cụ thể. Maven metadata có thể cho client biết timestamped snapshot hiện có và bản phù hợp với yêu cầu. Cùng tọa độ `2.5.0-SNAPSHOT` có thể resolve thành **byte khác nhau ở các thời điểm khác nhau**.

Như vậy cần phân biệt:

- **Bất biến của một bản build cụ thể:** timestamped artifact và checksum giúp xác định kết quả của một lần build. Điều này không có nghĩa Nexus không thể xóa hoặc sửa nội dung nếu quyền/chính sách cho phép.
- **Tính động của alias snapshot:** `2.5.0-SNAPSHOT` có thể chuyển sang bản mới thông qua metadata. Đây là hành vi được mong đợi khi phát triển, không phù hợp để làm khóa truy vết production dài hạn.

Một snapshot **không nên được coi như release chỉ vì build đã qua unit test**. Chỉ phiên bản release có quy trình duyệt, danh tính rõ và chính sách không redeploy mới đảm nhiệm vai trò đó.

### 3.3. Vì sao cả metadata cũng quan trọng?

`maven-metadata.xml` và các metadata liên quan giúp Maven tìm bản snapshot cần tải. Trong thực tế, một lần deploy snapshot có thể tạo **asset timestamped mới đồng thời cập nhật metadata ở cùng path**. Vì vậy repository snapshot thường cần **Allow redeploy** cho các thao tác cập nhật phù hợp, thay vì áp dụng máy móc policy của release.

Không tự chỉnh `maven-metadata.xml` hoặc file blob trong Nexus để “ép” Maven chọn build mới. Hãy để Maven deploy plugin và Nexus quản lý đúng giao thức, rồi kiểm tra trạng thái repository, checksum và metadata bằng các API/UI được hỗ trợ.

## 4. Thiết kế repository và luồng phát hành

### 4.1. Hai Maven hosted repository với hai chính sách

Thiết kế điển hình:

```mermaid
flowchart TD
    G["Git commit / tag"] --> CI["CI build + tests + kiểm tra chính sách"]
    CI --> D{"Version có -SNAPSHOT?"}
    D -- "Có" --> S["maven-snapshots (hosted)"]
    D -- "Không" --> A["Release approval + tag đã bảo vệ"]
    A --> R["maven-releases (hosted)"]
    S --> B[("Blob store / metadata Nexus")]
    R --> B
    DEV["Maven client / CI read"] --> GR["maven-public (group)"]
    GR --> R
    GR --> S
    GR --> P["maven-central-proxy (proxy)"]
    P --> UP["Maven Central upstream"]
```

Group `maven-public` ở đây là ví dụ **có chứa cả snapshot**. Trong thực tế, để hạn chế môi trường production vô tình tải snapshot, tổ chức có thể cấu hình **group release riêng** chỉ gồm các kho release và proxy được phê duyệt; developer/CI phát triển có group khác được đọc snapshot.

**Hosted** là nơi nhận publish, **proxy** tải upstream, **group** là điểm đọc tổng hợp; không được publish release trực tiếp vào group hoặc proxy.

### 4.2. Cấu hình Maven 2 hosted trên Nexus

Trong UI quản trị Nexus Repository 3, vào khu vực **Administration → Repository → Repositories** rồi tạo repository **maven2 (hosted)** (tên mục có thể khác theo phiên bản).

Đối với `maven-releases`:

| Trường | Giá trị hướng tới |
| --- | --- |
| Name | `maven-releases` |
| Format/type | Maven 2 hosted |
| Version policy | **Release** |
| Deployment policy | **Disable redeploy** |
| Blob store | Blob store bền vững được phê duyệt |
| Online | Enabled khi phục vụ publish/read |
| Quyền publish | Chỉ release CI/service account được duyệt |

Đối với `maven-snapshots`:

| Trường | Giá trị hướng tới |
| --- | --- |
| Name | `maven-snapshots` |
| Format/type | Maven 2 hosted |
| Version policy | **Snapshot** |
| Deployment policy | **Allow redeploy** trong luồng snapshot cần cập nhật |
| Blob store | Blob store bền vững được phê duyệt |
| Online | Enabled khi phục vụ publish/read |
| Quyền publish | Chỉ snapshot CI/service account theo phạm vi |
| Retention | Cleanup policy có kiểm soát, không giữ snapshot vô hạn |

Tên policy thường gặp trong Nexus là **Allow redeploy**, **Disable redeploy**, và **Read-only**. Ý nghĩa tổng quát:

- **Allow redeploy:** cho phép ghi/cập nhật lại nội dung phù hợp với quyền và format. Không đồng nghĩa mọi thao tác trên repository đều được phép, vì còn cần quyền và validation.
- **Disable redeploy:** ngăn upload ghi đè nội dung đã tồn tại theo cơ chế Nexus hỗ trợ. Đây là hàng rào quan trọng cho release.
- **Read-only:** hạn chế publish vào repository, phù hợp với trường hợp cần đóng băng luồng ghi. Không phải chế độ mặc định cho pipeline snapshot đang hoạt động.

**Version policy không phải deployment policy.** “Release” quyết định loại version được chấp nhận trong Maven hosted, còn “Disable redeploy” giới hạn khả năng publish lại asset đã có. Chỉ chọn một trong hai không đủ đạt mục tiêu bất biến.

### 4.3. Kiểm soát cả quyền xóa và quyền quản trị

“Disable redeploy” không nên được hiểu là không một ai có thể xóa component/asset hoặc thay đổi cấu hình bằng quyền quản trị cao. Do đó phải:

- Tách **tài khoản đọc**, **snapshot publisher**, **release publisher** và **repository admin**.
- Tránh cấp `delete`, `edit` hay quyền cấu hình repository rộng cho CI thông thường; chỉ cấp quyền thật sự cần theo format/hành động.
- Hạn chế thay deployment policy hoặc xóa release qua quy trình thay đổi có duyệt, log và bằng chứng.
- Không cấp `nx-all` hoặc tài khoản `admin` để khắc phục nhanh lỗi deploy.
- Ghi nhận repository và blob store liên quan trong kế hoạch backup/restore.

Bên cạnh quyền ứng dụng, cần bảo vệ filesystem/object storage chứa blob để không ai tự ghi/xóa file ngoài cơ chế Nexus.

## 5. Cấu hình Maven để publish đúng repository

### 5.1. Tọa độ artifact trong POM

Với một Maven project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>payment-api</artifactId>
  <version>2.5.0-SNAPSHOT</version>
  <packaging>jar</packaging>
</project>
```

Khi chuyển sang phát hành, đổi version thành bản release mới, ví dụ `2.5.0`, theo quy trình quản lý phiên bản. Không sửa mã và build lại với `2.4.0` nếu tọa độ release đó đã được phát hành.

Một số tổ chức dùng Maven Versions Plugin hoặc release automation để đặt version; pipeline vẫn phải kiểm tra version thực tế tại thời điểm publish, tránh bước deploy chạy với giá trị từ một POM phụ thuộc profile không đúng.

### 5.2. Khai báo distributionManagement

Trong POM (hoặc parent POM được tổ chức kiểm soát):

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Maven Deploy Plugin thường chọn `snapshotRepository` khi project version có hậu tố `-SNAPSHOT` và `repository` với release. Vì vậy một POM có hai endpoint rõ ràng giúp tránh CI vô tình upload snapshot vào release hosted.

**Không thay `distributionManagement` bằng mirror:** mirror trong `settings.xml` định tuyến các repository dùng để **đọc/resolve**, còn `distributionManagement` khai báo **đích triển khai**. Một build có thể đọc từ Nexus group nhưng publish tới hosted khác với credential khác.

### 5.3. Credentials qua settings.xml

Ví dụ `settings.xml` dành cho CI dùng Nexus group để đọc và service account tương ứng để deploy:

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
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_SNAPSHOT_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Ví dụ dùng biến môi trường trong Maven settings, phải được cấp từ secret manager và chỉ cho phép job cần quyền tương ứng nhận secret. **Không lưu cả ba nhóm credential trong mọi pipeline nếu job chỉ được phép đọc**; cấu hình thực tế nên tách settings/secret theo loại job. Không commit mật khẩu vào Git, không log toàn bộ settings đã nội suy, không dùng account admin làm service account.

ID trong `<server>` phải khớp ID mà Maven dùng: mirror ID cho **đọc**, `distributionManagement` ID cho **deploy**. Nếu gặp 401, kiểm tra ID trước khi mở rộng role.

### 5.4. Lệnh build và deploy

Trên project đã cấu hình Maven và có `settings.xml` tương ứng:

```bash
mvn -B -ntp -s ci/settings.xml clean verify
mvn -B -ntp -s ci/settings.xml deploy
```

Đây là ví dụ tách hai bước để dễ quan sát; trong thực tế `mvn deploy` chạy các phase trước đó của Maven lifecycle theo packaging và plugin bindings. Nếu pipeline thực hiện `verify` ở job khác rồi chạy `deploy` riêng, phải bảo đảm artifact được publish đúng **output đã được kiểm thử**, không rebuild từ source/trạng thái khác mà không có kiểm soát.

Không dùng `-DskipTests` để “ép publish” chỉ vì build lỗi. Release phải qua test/security gates theo chính sách; snapshot cũng cần mức kiểm tra phù hợp với mục đích của môi trường sử dụng.

## 6. Quy trình CI/CD cho release bất biến

### 6.1. Mô hình công việc

Một release đáng tin cậy thường có các bước:

1. **Chọn nguồn:** lấy đúng commit, branch/tag được bảo vệ; không dùng workspace không xác định.
2. **Kiểm tra version:** bản release không mang hậu tố `-SNAPSHOT`, thuộc chính sách version của tổ chức và chưa được publish ở đích.
3. **Build và test:** chạy kiểm thử, quét/phân tích phù hợp; cố định dependency/plugin và môi trường build đủ để truy vết.
4. **Duyệt phát hành:** kiểm tra changelog, quyền phê duyệt và release gate cần thiết.
5. **Publish một lần:** CI dùng credential release chỉ trên job đã được phê duyệt, deploy vào hosted `maven-releases`.
6. **Xác minh:** có đúng POM/JAR/asset đính kèm; tính hoặc đối chiếu checksum; tải artifact qua endpoint consumer thật.
7. **Ghi provenance:** lưu version, Git commit SHA, pipeline run, thời gian, repository URL, checksum/signature hoặc SBOM khi áp dụng.
8. **Bảo vệ và giám sát:** release không được ghi đè; cảnh báo nếu có thao tác cấu hình/xóa không hợp lệ.

```mermaid
flowchart TD
    G["Protected Git tag / commit"] --> V["Kiểm tra version và release gate"]
    V --> T["Build, tests, policy checks"]
    T --> D{"Gates đạt?"}
    D -- Không --> F["Dừng, không publish"]
    D -- Có --> C["CI lấy release credential tối thiểu"]
    C --> P["mvn deploy -> maven-releases hosted"]
    P --> E{"Repository chấp nhận?"}
    E -- Không --> X["Điều tra version trùng, policy, quyền"]
    E -- Có --> K["Xác minh assets và checksum"]
    K --> R["Ghi build provenance / cho phép triển khai"]
```

### 6.2. Kiểm tra version trước khi deploy

Ví dụ đoạn Bash dùng Maven Help Plugin để lấy version:

```bash
set -eu

VERSION="$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)"
case "$VERSION" in
  ""|*"SNAPSHOT"*)
    echo "Release job yêu cầu version ổn định, không phải SNAPSHOT"
    exit 1
    ;;
esac

printf 'Preparing release version: %s\n' "$VERSION"
```

Đây là **một lớp kiểm tra sớm**, không thay thế chính sách bất biến ở Nexus. Trong pipeline thực tế, phải bảo đảm Maven project/module đúng và output version được parser xử lý đáng tin cậy, không bị lẫn log/plugin warning. Nên kiểm tra thêm release tag khớp version, commit được phê duyệt và trạng thái version đã phát hành.

Có thể kiểm tra trước xem asset/version đã tồn tại qua API/HTTP được Nexus hỗ trợ, nhưng **kiểm tra trước không chống được race condition** nếu hai job cùng publish. Chính **Disable redeploy tại repository** là chốt bảo vệ cuối cùng; một job trùng version phải thất bại an toàn.

### 6.3. Nếu phát hiện lỗi sau khi release

Không “sửa nóng” byte của `2.4.0`. Thay vào đó:

1. Triage lỗi, xác định release bị ảnh hưởng và phạm vi người dùng.
2. Phát hành bản mới, ví dụ `2.4.1`, từ commit đã sửa và qua lại các bước kiểm tra.
3. Cập nhật consumer hoặc deployment manifest để dùng bản mới (hoặc quay về version release trước đó nếu cần rollback).
4. Ghi chú bản lỗi bị ngừng khuyến nghị, chặn promote nếu policy yêu cầu; **không tự xóa artifact phục vụ audit/forensics**.
5. Nếu tổ chức bắt buộc gỡ bản release nguy hiểm, dùng quy trình quản trị có phê duyệt, ghi log và đánh giá tác động cache/rollback.

Điều này giữ ý nghĩa của một Maven coordinate: người dùng đã tải `2.4.0` hôm qua và hôm nay không nhận hai sản phẩm khác nhau mang cùng tên.

## 7. Quy tắc cập nhật snapshot trong CI/CD

### 7.1. Thế nào là một quy tắc snapshot tốt?

Snapshot phục vụ nhóm phát triển, nhưng vẫn cần quy định:

| Chính sách | Ví dụ hướng triển khai |
| --- | --- |
| Nguồn được publish | Chỉ branch nội bộ đã được tin cậy, hoặc nhánh tích hợp được chỉ định |
| Đích publish | `maven-snapshots`, không dùng `maven-releases` |
| Quyền | Service account snapshot, không có quyền release/admin |
| Tọa độ version | `2.5.0-SNAPSHOT` hoặc qualifier snapshot theo branch khi cần tránh xung đột |
| Tần suất | Mỗi merge vào nhánh tích hợp, hoặc các mốc đã định; tránh mọi thao tác thử cục bộ |
| Điều kiện | Build/tests tối thiểu đạt; không publish artifact chưa kiểm chứng |
| Truy vết | Log commit SHA, CI run, timestamped artifact, checksum |
| Consumer | Chỉ nhóm/môi trường chấp nhận cập nhật động |
| Lưu giữ | Dọn build cũ theo thời gian/số bản, chừa cửa sổ điều tra và dependency test |
| Quản lý sự cố | Có thể pin bản timestamped hoặc build ID khi điều tra; không dùng alias snapshot làm mốc production |

Số ngày giữ snapshot không có một giá trị đúng cho mọi hệ thống. Ví dụ **14–30 ngày** là giả định để thảo luận trong lab, **không phải khuyến nghị mặc định của Sonatype**; tổ chức phải tính dựa trên số CI runs, dung lượng, thời gian điều tra, độ dài nhánh và khả năng tái tạo.

### 7.2. Snapshot không có nghĩa ai cũng được ghi đè

Một snapshot hosted có **Allow redeploy** phục vụ metadata và vòng đời phát triển, nhưng cần **giới hạn publisher và nguồn**. Nếu mọi branch đều deploy `2.5.0-SNAPSHOT` vào cùng repository, các build có thể xen kẽ, metadata trỏ tới lần khác dự kiến hoặc consumer khó biết bản nào đã được test.

Các phương án giảm xung đột:

- Publish snapshot chung từ **một nhánh tích hợp** sau khi merge/kiểm thử.
- Với nhánh cần dùng chung artifact, dùng version qualifier riêng, ví dụ `2.5.0-feature-payments-SNAPSHOT`, bảo đảm chuỗi version hợp lệ theo Maven và naming rule của tổ chức.
- Không cấp secret snapshot publish cho pull request không tin cậy hoặc fork ngoài; tách job build/test khỏi job publish.
- Chặn nhiều publisher đồng thời cho cùng tọa độ khi có yêu cầu; hoặc dùng hàng đợi/lock theo repository/component trong pipeline.
- Ghi timestamped version, SHA-256 và build ID khi downstream cần reproducibility.

Không dùng version snapshot cho hợp đồng artifact lâu dài giữa các đội nếu consumer không có chiến lược pin hoặc xác minh phiên bản thực đã được kiểm thử.

### 7.3. Ví dụ snapshot job

Giả sử POM có version `2.5.0-SNAPSHOT`, CI đã cấp tài khoản snapshot phù hợp và URL `distributionManagement.snapshotRepository` chính xác:

```bash
set -eu

VERSION="$(mvn -q -DforceStdout help:evaluate -Dexpression=project.version)"
case "$VERSION" in
  *-SNAPSHOT) echo "Publishing snapshot: $VERSION" ;;
  *) echo "Snapshot job chỉ nhận version -SNAPSHOT"; exit 1 ;;
esac

mvn -B -ntp -s ci/settings-snapshot.xml clean deploy
```

Hệ thống cần kiểm tra Maven version đọc được, loại branch, mức độ tin cậy của nguồn và điều kiện build thực tế. Lệnh chỉ minh họa phần routing và lifecycle; secret không được in ra log và job chỉ có quyền phù hợp với `maven-snapshots`.

### 7.4. Snapshot timestamped có thay thế release không?

Không. Timestamped snapshot giúp truy vết **một lần publish**, nhưng repository có thể cleanup bản cũ, phụ thuộc metadata và chính sách lưu giữ khác release. Một môi trường cần khôi phục sau nhiều tháng nên tham chiếu **release bất biến** hoặc một artifact đã được tổ chức lưu giữ/bảo vệ theo chính sách, chứ không dựa vào alias snapshot mới nhất.

## 8. Consumer thấy snapshot mới khi nào? Maven cache và updatePolicy

### 8.1. Maven dùng metadata, không nhất thiết tải mới ở mọi build

Khi consumer khai báo:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>payment-api</artifactId>
  <version>2.5.0-SNAPSHOT</version>
</dependency>
```

Maven có thể dùng local repository `~/.m2/repository` và metadata của repository đã cấu hình để quyết định có kiểm tra lại snapshot không. Trong một số trường hợp, dù CI đã publish bản snapshot mới, consumer vẫn dùng bản cũ do **update policy** hoặc local cache.

Một phần cấu hình repository với chính sách update snapshot có thể như sau:

```xml
<repositories>
  <repository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
    <releases><enabled>false</enabled></releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>interval:15</updatePolicy>
    </snapshots>
  </repository>
</repositories>
```

Cấu hình này là ví dụ **nếu Maven client thực sự sử dụng repository trực tiếp**. Nếu tổ chức dùng mirror/group trong `settings.xml`, phải xác nhận policy và repository được áp dụng hiệu lực tương ứng, thay vì chỉ nhìn vào POM.

Maven thường nhận các giá trị `always`, `daily`, `interval:X` (phút), `never` cho update policy. Lựa chọn nào phù hợp phụ thuộc mức độ cần nhận snapshot mới, tải CI và độ ổn định nguồn. Không đặt `always` cho mọi job nếu tổ chức không cần kiểm tra lại liên tục.

### 8.2. Vai trò của mvn -U

Lệnh:

```bash
mvn -B -ntp -U -s ci/settings.xml verify
```

có thể yêu cầu Maven kiểm tra các bản snapshot cập nhật và các trường hợp metadata/download thất bại theo cơ chế Maven. Tuy nhiên **-U không bảo đảm artifact sẽ là bản mới nhất** nếu request đi qua Nexus group/proxy với cache chính sách khác, repository chưa đồng bộ metadata, quyền bị từ chối, hoặc snapshot chưa được publish thành công.

Hai tầng cache cần phân biệt:

1. **Maven local cache:** trên máy developer/CI runner, có metadata và các artifact đã tải; Maven kiểm soát bằng update policy và flags như `-U`.
2. **Nexus proxy cache:** có thể cache nội dung từ upstream bên ngoài theo TTL/negative cache; lệnh `-U` ở client **không tự xóa** negative cache ở Nexus.

Với snapshot do tổ chức publish trực tiếp vào **hosted repository**, không nên mặc định lỗi hiển thị bản cũ là do proxy cache. Hãy kiểm tra maven-metadata, group member, client settings và policy trước.

### 8.3. Quy trình chẩn đoán khi consumer không nhận snapshot mới

1. Kiểm tra CI publish đã **thành công**, đúng version `-SNAPSHOT` và đúng hosted.
2. Duyệt asset và `maven-metadata.xml` qua UI/API được Nexus hỗ trợ; xác định bản timestamped mới thực sự có.
3. Kiểm tra URL Maven client dùng: group nào, hosted nào, policy snapshot có bật không?
4. Xác minh `settings.xml`, mirror ID, profile và `help:effective-settings`/`help:effective-pom` nếu cần.
5. Xem local Maven cache; thử ở một **local repo cô lập** thay vì xóa cache của các job khác.
6. Dùng `-U` khi phù hợp rồi đối chiếu request/log; nếu qua proxy, kiểm tra metadata TTL và cache server.
7. So sánh **checksum** artifact nhận được với build ID/timestamped artifact dự kiến.

Không sửa metadata trực tiếp trong blob store hoặc xóa hàng loạt proxy cache production chỉ để kiểm tra một snapshot.

## 9. Xác minh release hoặc snapshot sau publish

### 9.1. Kiểm tra version và các asset kỳ vọng

Một Maven component có thể chứa POM, JAR, sources, javadoc hoặc chữ ký. Sau publish:

- Mở đúng hosted repository; xác nhận tọa độ `groupId:artifactId:version`.
- Kiểm tra POM/JAR cần thiết đã có; không suy từ việc thấy một component là mọi asset đầy đủ.
- Lấy `downloadUrl` và checksum bằng giao diện/API Nexus được phiên bản hỗ trợ.
- Thử tải với service account **chỉ có quyền read**, tức cùng kiểu credential mà consumer dùng.
- Ghi lại Git SHA, CI run và digest/hash ở hệ thống release.

Khi cần xem qua REST API Nexus Repository 3, các endpoint danh sách thường dùng ở mức component/asset là:

```http
GET /service/rest/v1/components?repository=maven-releases
GET /service/rest/v1/assets?repository=maven-releases
```

Đối với snapshot, thay tên repository tương ứng. Phản hồi có thể phân trang bằng `continuationToken`; tên trường JSON và cách biểu diễn theo format/version cần đối chiếu thực tế. Không đồng nhất component ID/asset ID của REST API với blob ID nội bộ.

### 9.2. Thử tải lại bản release đã publish

Ví dụ URL POM release:

```bash
curl --fail --show-error --location \
  --output payment-api-2.4.0.pom \
  'https://nexus.example.org/repository/maven-releases/com/example/payment-api/2.4.0/payment-api-2.4.0.pom'
```

Nếu endpoint cần xác thực, sử dụng cách phù hợp để nhập credential an toàn (ví dụ `curl --user USERNAME` và nhập password khi có prompt), không đưa mật khẩu vào URL hoặc log. Tải lại POM/JAR để xác minh nội dung, kiểm tra checksum theo quy trình.

Cần chú ý rằng **một lần HTTP 200 không chứng minh chính sách Disable redeploy đang hoạt động**. Chính sách bất biến phải được kiểm tra qua cấu hình và một phép thử được phép trong sandbox, không bằng cách cố tình upload đè lên release production.

### 9.3. Kiểm thử chặn redeploy an toàn

Trong một **Maven release hosted sandbox riêng** có policy tương đương production và asset thử không nhạy cảm:

1. Publish version demo chưa tồn tại và xác minh thành công.
2. Giữ nguyên version, thay nội dung build thử và cố publish lại bằng service account được cấp cho sandbox.
3. Xác nhận Nexus **từ chối** ghi đè theo deployment policy; mã HTTP/lỗi chi tiết phụ thuộc version/plugin và server.
4. Kiểm tra artifact tải về vẫn có checksum của lần publish đầu.
5. Dọn dữ liệu thử theo quy trình sandbox, không tự đổi policy production.

Không dùng release thật hoặc endpoint do nhóm khác sở hữu để làm thử nghiệm phá hủy.

## 10. Retention, cleanup và khả năng rollback

### 10.1. Vì sao snapshot thường cần cleanup?

Mỗi lần publish snapshot có thể sinh asset timestamped mới và cập nhật metadata. CI chạy liên tục trên nhiều branch sẽ làm tăng số component/asset và dung lượng blob store. Nếu giữ mọi snapshot không giới hạn, chi phí lưu trữ, backup và thời gian bảo trì có thể tăng nhanh.

Thiết kế retention nên trả lời:

- Các nhánh đang phát triển cần giữ bao nhiêu build gần nhất để điều tra?
- Một build snapshot có đang được environment test, QA hoặc khách hàng thử nghiệm tham chiếu không?
- Thời gian hoàn thành test end-to-end và cửa sổ rollback của nhóm phát triển là bao lâu?
- Có yêu cầu pháp lý/kiểm toán hay incident cần giữ một bản cụ thể không?
- Blob store có dung lượng dự phòng và task bảo trì/compaction phù hợp không?

Nexus hỗ trợ các cơ chế cleanup policy/task tùy phiên bản và format. Cần kiểm tra **điều kiện chọn nội dung**, lịch task và tác động tới asset/version thực tế; không mặc định một cleanup rule sẽ giữ chính xác “3 bản gần nhất” nếu bản Nexus không có tiêu chí tương ứng.

### 10.2. Release không đồng nghĩa không bao giờ có thể xóa

Release bất biến nghĩa là **không ghi đè cùng danh tính**, không nhất thiết toàn bộ release phải giữ vô hạn bất kể luật và ngân sách. Quyết định xóa một release cũ thuộc chính sách retention, audit, rollback, bảo mật và tuân thủ của tổ chức; không được quyết định ngẫu hứng từ nhu cầu giảm dung lượng.

Nếu một release phải được giữ để rollback, pháp lý hoặc điều tra, cấu hình backup/retention phải bảo vệ đúng asset và metadata tương ứng. Nếu cần gỡ một bản bị phát hiện rủi ro, dùng quy trình quản trị có duyệt và lưu bằng chứng.

### 10.3. Dung lượng blob store không giảm ngay

Xóa component/asset qua Nexus có thể tạo trạng thái xóa logic; giải phóng byte vật lý tùy backend, task bảo trì và chức năng compact. Không truy cập trực tiếp thư mục/bucket để xóa blob theo tên file Maven; việc đó có thể làm mất nhất quán giữa metadata và nội dung.

Backup cũng phải **nhất quán giữa metadata/database và blob store**. Khôi phục chỉ một phía có thể khiến artifact xuất hiện trong danh sách nhưng không tải được, hoặc blob vẫn tồn tại mà metadata không còn tham chiếu. Hãy thử restore trên môi trường riêng, xác nhận checksum và luồng Maven resolve/deploy.

## 11. Rollback và chứng minh đúng bản được triển khai

### 11.1. Rollback release bằng cách đổi tham chiếu phiên bản

Một ứng dụng đang dùng release `payment-api:2.4.1` gặp lỗi. Nếu release `2.4.0` vẫn còn và được phê duyệt, rollback có thể đổi dependency/deployment manifest sang `2.4.0`.

Với artifact Maven thông thường, ví dụ:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>payment-api</artifactId>
  <version>2.4.0</version>
</dependency>
```

Điều này khác hẳn việc **upload lại byte 2.4.0 vào tọa độ 2.4.1**. Tên version không đổi có thể trở thành chứng cứ lịch sử đáng tin nếu mỗi release bất biến.

Đối với rollback hệ thống đang chạy, còn cần xác định image, cấu hình, migration database và dependency ngoài Maven tương ứng. Bất biến Maven artifact là một điều kiện quan trọng, **không tự đảm bảo toàn bộ deployment có thể rollback**.

### 11.2. Cần lưu những gì trong release record?

| Trường | Mục đích |
| --- | --- |
| Maven coordinates | Danh tính gói phát hành |
| Hosted repository URL | Nơi lưu và phân phối bản release |
| Asset paths | Danh sách POM/JAR/sources/signature cần kiểm chứng |
| SHA-256/checksum | So sánh byte artifact giữa build, publish và download |
| Git commit SHA, Git tag | Nguồn code tạo bản release |
| Pipeline ID / build run | Ai, khi nào và qua gates nào đã build/publish |
| Toolchain và dependency info | Hỗ trợ phân tích khả năng tái lập |
| Thời điểm duyệt/phát hành | Phục vụ quy trình audit |
| Retention/backup location | Bảo đảm còn khả năng lấy lại artifact |

Không được thay checksum lưu trong hồ sơ phát hành chỉ để “khớp” byte mới được upload. Nếu checksum thay đổi ngoài chủ đích, cần dừng promote/deploy và điều tra.

## 12. Snapshot trong group và rủi ro trùng nguồn

Một group Maven có thể chứa cả `maven-releases`, `maven-snapshots` và `maven-central-proxy`. Khi consumer tải gói, thứ tự member và chính sách có thể ảnh hưởng asset nào được trả về nếu **cùng một Maven coordinate** xuất hiện ở nhiều nơi.

Các biện pháp:

- Giữ namespace `groupId` nội bộ dưới quyền tổ chức; tránh trùng gói ngoài (dependency confusion).
- Không publish release từ hai pipeline độc lập dùng cùng version.
- Không publish bản `-SNAPSHOT` vào repository release do lựa chọn sai version policy.
- Dùng group release-only cho consumer yêu cầu ổn định, group có snapshot chỉ cho môi trường phù hợp.
- Kiểm tra version và checksum ở consumer/CI, thay vì phụ thuộc vào một thứ tự group member không được ghi lại.
- Khi có proxy bên ngoài, phân biệt metadata cache của proxy với metadata snapshot hosted nội bộ.

Nếu group vô tình chứa hai bản release cùng coordinates nhưng nội dung khác nhau, đó là **sự cố nguồn artifact và tính toàn vẹn**, không chỉ là một cache miss.

## 13. Đối chiếu Maven với npm và Docker registry

Nguyên tắc release bất biến cũng quan trọng với các format khác Nexus quản lý, nhưng **cách biểu diễn version và tính năng thực thi khác Maven**.

| Format | Danh tính người dùng thường thấy | Điểm cần chú ý |
| --- | --- | --- |
| **Maven** | `groupId:artifactId:version` | `-SNAPSHOT` và metadata timestamped; hosted version/deployment policies |
| **npm** | `@scope/name@version` hoặc dist-tag | Version package và dist-tag là hai khái niệm khác; dist-tag có thể chuyển trỏ theo luồng release |
| **Docker/OCI** | Image `repo/name:tag` hoặc `repo/name@sha256:digest` | **Tag có thể bị trỏ lại** theo khả năng registry/chính sách; digest xác định nội dung manifest |
| **Raw hoặc format khác** | File path/version tự đặt | Tính bất biến cần được thiết kế bằng quy ước, RBAC và khả năng backend |

Ví dụ Docker image tag `service:prod` không tương đương hoàn toàn Maven release version `2.4.0`: tag có thể thay đổi mục tiêu ở nhiều registry, còn manifest digest cung cấp tham chiếu nội dung. Với npm, không suy rằng mọi policy Maven `Disable redeploy` sẽ được áp dụng với ngữ nghĩa giống hệt cho npm tarball hay dist-tag. Phải kiểm tra Nexus version/format, quyền, API và quy trình publish của từng hệ sinh thái.

Một chiến lược chung là **bản phát hành đã phê duyệt phải có định danh và checksum/digest rõ**, còn các nhãn động như snapshot, npm dist-tag hoặc Docker channel/tag cần chính sách cập nhật và kiểm toán.

## 14. Chẩn đoán các lỗi publish và update

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Deploy lại release bị từ chối | `Disable redeploy` hoạt động, tọa độ/asset đã tồn tại | Kiểm tra version trước đó, checksum, CI job trùng; **không mở Allow redeploy** để vượt lỗi |
| Release version có `-SNAPSHOT` bị từ chối | Version policy Release của hosted | Kiểm tra POM/effective version, phân luồng tới snapshot hosted |
| Snapshot deploy thất bại khi metadata cập nhật | Snapshot repo `Disable redeploy`, read-only hoặc quyền không phù hợp | Kiểm tra deployment policy và quyền được duyệt |
| Publish trả 401 | Credential thiếu/sai hoặc `server id` không khớp `distributionManagement` | Maven settings, secret injection, realm, endpoint |
| Publish trả 403 | Account thiếu privilege hoặc policy ngăn thao tác | Role hiệu lực, add/edit/deploy policy, branch gate |
| Publish trả 400/409 hoặc lỗi conflict | Version, metadata, redeploy/policy hoặc request không hợp lệ | Đọc log Nexus/Maven để xác định nguyên nhân thật; mã HTTP phụ thuộc bản/đường đi |
| CI báo thành công nhưng consumer không thấy snapshot mới | Metadata/cache, Maven updatePolicy, group member, sai endpoint | Kiểm tra asset timestamped, maven-metadata, `-U` và local repo cô lập |
| Hai branch dùng cùng `x.y.z-SNAPSHOT` | Tọa độ bị nhiều job cập nhật, consumer khó xác định build | Đặt naming/branch isolation, giảm publisher và lưu build provenance |
| Release tải được hôm qua nhưng nay checksum khác | Artifact bị thay ngoài ý muốn hoặc đọc nhầm nguồn/URL | Tạm dừng deploy, kiểm tra logs, permissions, group source và backup |
| Snapshot cũ biến mất | Cleanup/retention đã xóa asset hoặc quyền/path thay đổi | Kiểm tra cleanup policy, task/log, nhu cầu giữ snapshot và backup |
| Xóa nhiều snapshot nhưng disk chưa giảm | Blob store thu hồi dung lượng chưa hoàn tất | Xem compaction/maintenance, không xóa blob trực tiếp |
| Maven verify tốt nhưng deploy vào group lỗi | Group là endpoint đọc, deploy target sai | Sửa `distributionManagement` sang hosted |
| CI release xuất bản trước khi qua test gate | Pipeline tách job không kiểm tra artifact provenance | Chặn publish, ràng buộc commit/build ID, chỉ phát hành từ artifact đã kiểm thử |

Quy trình điều tra gợi ý: **POM version → Maven effective settings/distributionManagement → CI job và quyền → Nexus hosted/version/deployment policy → asset/metadata → blob store và cache của consumer**. Tránh sửa policy hoặc xóa dữ liệu trước khi phân loại lỗi.

## 15. Tình huống thực hành có đáp án

**Tình huống A.** Job A đã publish `com.example:payment-api:2.4.0`. Job B chạy từ một commit khác nhưng dùng cùng version và Nexus trả lỗi redeploy.

**Đáp án:** Đây là hành vi mong muốn nếu `maven-releases` có `Disable redeploy`. Không bật Allow redeploy để “chạy cho xong”. Cần xác định vì sao hai commit dùng chung version, chọn version release mới và bảo vệ job/tag.

**Tình huống B.** Repository `maven-snapshots` có Version policy Snapshot nhưng Deployment policy Disable redeploy. Lần snapshot thứ hai thất bại khi cần cập nhật metadata.

**Đáp án:** Version policy chỉ cho phép loại version; deployment policy đang chặn một phần luồng ghi cập nhật. Kiểm tra yêu cầu snapshot và cân nhắc `Allow redeploy` cho hosted snapshot, kèm RBAC và kiểm soát CI.

**Tình huống C.** CI publish `2.5.0-SNAPSHOT` thành công hai lần, nhưng consumer vẫn nhận build cũ.

**Đáp án:** Kiểm tra timestamped assets, maven-metadata ở hosted, group membership, Maven local cache/updatePolicy và mirror. Thử `-U`/local repo cô lập khi phù hợp; không xóa cache server hàng loạt ngay.

**Tình huống D.** Hai nhánh phát triển cùng publish `2.5.0-SNAPSHOT`. QA không biết build nào đã được test.

**Đáp án:** Xác lập một publisher cho snapshot chung hoặc dùng branch qualifier hợp lệ; lưu CI run, commit SHA, timestamped artifact/checksum tại thời điểm QA kiểm tra.

**Tình huống E.** Một deployment production tham chiếu `2.5.0-SNAPSHOT` trong nhiều tháng. Sau cleanup, bản cần rollback không còn.

**Đáp án:** Alias snapshot động và retention ngắn không phù hợp làm mốc production lâu dài. Dùng release đã phê duyệt, bất biến, được giữ theo chính sách; hoặc thiết kế bảo vệ đúng artifact theo yêu cầu đặc biệt.

**Tình huống F.** Nhóm đề xuất đổi Docker tag `stable` và npm dist-tag `latest` giống như `2.4.0` Maven release bất biến.

**Đáp án:** Các nhãn động có semantics riêng và có thể thay đổi tham chiếu. Cần phân biệt **nhãn/channel** với artifact version/digest cố định, dùng chính sách ứng với từng format và lưu bằng chứng nguồn.

**Tình huống G.** Một release lỗi bảo mật nghiêm trọng; nhóm muốn upload JAR đã sửa lại cùng Maven version để mọi consumer tự có bản vá.

**Đáp án:** Không ghi đè release. Cần tạo release version mới, thông báo lỗ hổng, kiểm soát dừng dùng bản cũ và triển khai version mới. Nếu phải thu hồi bản cũ, thực hiện theo quy trình bảo mật và audit.

## 16. Checklist triển khai và nghiệm thu

- [ ] Nexus có hai Maven hosted repository với **Version policy** Release/Snapshot phù hợp.
- [ ] `maven-releases` có **Disable redeploy**; `maven-snapshots` có policy cho phép luồng update snapshot được phê duyệt.
- [ ] CI release và snapshot dùng credential tách biệt; không dùng account admin hoặc role quá rộng.
- [ ] `distributionManagement` trỏ đúng hosted; mirror đọc không bị nhầm với đích publish.
- [ ] Release job có version gate, protected tag/commit, test/security approval và chống publish trùng.
- [ ] Snapshot job giới hạn nguồn/branch, kiểm soát collision, lưu build ID và checksum.
- [ ] Đã biết snapshot timestamped và maven-metadata ảnh hưởng cách Maven resolve `-SNAPSHOT`.
- [ ] Quy tắc Maven updatePolicy và `-U` được hiểu đúng, không coi chúng là thao tác invalidate Nexus cache.
- [ ] Release sau publish được xác minh đủ POM/JAR/asset; checksum được ghi cùng provenance.
- [ ] Snapshot cleanup/retention có người phụ trách và không xóa những build đang được dùng để điều tra.
- [ ] Release retention, backup và rollback có phương án thử khôi phục nhất quán metadata/blob store.
- [ ] Mọi phép thử redeploy bị chặn được thực hiện ở sandbox, không tác động release production.
- [ ] Có quy trình xử lý 401/403, version policy, redeploy conflict, snapshot cũ và blob store.

## 17. Tổng kết

**Release bất biến** nghĩa là một Maven version đã được công bố không bị thay byte âm thầm: Nexus hosted dùng **Version policy Release** cùng **Disable redeploy**, CI có release gate và quyền tối thiểu, còn mỗi bản phát hành được lưu checksum và nguồn build để tái lập, kiểm toán và rollback.

**Snapshot có thể cập nhật** nghĩa là tọa độ `-SNAPSHOT` có thể chỉ tới các bản timestamped mới qua metadata, nên hosted snapshot thường dùng **Version policy Snapshot** và **Allow redeploy** kết hợp giới hạn publisher, branch, tần suất và retention. Maven consumer còn chịu ảnh hưởng từ local cache và update policy; vì vậy cần kiểm chứng bản timestamped thực, không chỉ nhìn alias snapshot.

Khi phân biệt đúng hai vòng đời này, tổ chức có thể vận hành Nexus như nguồn artifact đáng tin cho Maven và mở rộng các nguyên tắc truy vết, bất biến, quyền và cập nhật nhãn động sang npm, Docker registry và các pipeline CI/CD khác.

