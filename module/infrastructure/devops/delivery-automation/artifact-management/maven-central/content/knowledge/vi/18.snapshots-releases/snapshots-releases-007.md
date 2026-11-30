# Đối chiếu chính sách lưu giữ SNAPSHOT và ảnh hưởng đến khả năng dựng lại

Một bản build có thể thành công hôm nay nhưng thất bại hoặc cho ra binary khác khi chạy lại vài tuần sau. Một nguyên nhân thường bị bỏ qua là dependency có hậu tố `-SNAPSHOT`: tọa độ này đại diện cho một phiên bản đang thay đổi, không phải một bộ byte bất biến. Repository có thể thay snapshot bằng lần deploy mới hơn, xóa các bản timestamp cũ theo chính sách lưu giữ, hoặc cập nhật metadata để trỏ tới artifact mới.

Để đánh giá khả năng dựng lại, cần phân biệt ba chính sách độc lập:

1. **Retention của repository**: repository giữ snapshot và metadata trong bao lâu, xóa theo tuổi, mức sử dụng hay số lượng bản.
2. **Cache của build tool**: Maven/Gradle giữ kết quả resolve cục bộ trong bao lâu trước khi hỏi repository lại.
3. **Tính bất biến của release**: artifact release đã công bố có giữ nguyên nội dung để các lần build sau lấy đúng cùng binary hay không.

Bài học so sánh Central Publisher Portal với Nexus Repository hosted, giải thích metadata timestamp của Maven, ảnh hưởng của cache Maven/Gradle và cách thiết kế quy trình lưu giữ để có thể điều tra, dựng lại và phát hành an toàn.

## 1. SNAPSHOT và release có cam kết khác nhau

Maven dùng hậu tố `-SNAPSHOT` cho phiên bản đang phát triển. Ví dụ `2.3.0-SNAPSHOT` là tên phiên bản cơ sở mà nhóm có thể tiếp tục deploy nhiều lần. Khi cần công bố một bản ổn định, nhóm phát hành `2.3.0` (hoặc version release tiếp theo) và không ghi đè nội dung đã công bố.

| Thuộc tính | SNAPSHOT | Release |
| --- | --- | --- |
| Mục đích | Tích hợp sớm, kiểm thử thay đổi chưa ổn định | Phân phối phiên bản đã được phê duyệt |
| Nội dung theo tọa độ | Có thể thay đổi qua các lần deploy | Bất biến sau khi publish lên Central |
| Tên phiên bản | Thường kết thúc bằng `-SNAPSHOT` | Version cố định, không có hậu tố snapshot |
| Repository | Snapshot repository được bật riêng | Release repository |
| Metadata | Dùng metadata để ánh xạ base version tới timestamp/build cụ thể | Đường dẫn version cố định |
| Lưu giữ | Theo chính sách cleanup của repository | Cần giữ lâu dài theo cam kết của kho release |
| Dùng làm dependency của release chính thức | Không nên; Central không chấp nhận release phụ thuộc snapshot chưa phát hành | Có thể dùng nếu dependency cũng là release đã có trên Central |

Sonatype mô tả SNAPSHOT trên Central là bản tiền phát hành phục vụ thử nghiệm, được phép ghi đè. Release trên Central không được thay đổi hoặc xóa sau khi publish; nếu phát hiện lỗi, publisher phải phát hành version mới. Vì vậy, không dùng SNAPSHOT như một cách đặt tên khác cho release ổn định. [Chính sách SNAPSHOT của Central](https://central.sonatype.org/publish/publish-portal-snapshots/) và [chính sách bất biến của release](https://central.sonatype.org/publish/requirements/immutability/).

## 2. Chính sách lưu giữ SNAPSHOT trên Central Publisher Portal

Central Publisher Portal có khu vực SNAPSHOT riêng. Trước khi publish, publisher cần bật SNAPSHOT cho namespace tại trang quản lý namespace. Đây là quyền riêng; việc namespace đã được xác minh để publish release không tự động có nghĩa SNAPSHOT đã được bật.

Endpoint snapshot của Portal:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

Các điểm cần ghi nhớ theo tài liệu Sonatype hiện hành:

- SNAPSHOT được dọn sau một khoảng thời gian, hiện là **90 ngày**.
- Đây là thời hạn cleanup do dịch vụ quản lý; publisher không cấu hình retention tùy ý theo từng component trên Portal.
- SNAPSHOT không phải release cuối cùng và không nhận các bảo đảm bất biến như release trên Maven Central.
- Quy trình publish SNAPSHOT không chạy validation component như quy trình release.
- Nếu cần kiểm thử deployment đã qua validation trước khi phát hành, dùng luồng deployment staging của Portal thay vì coi SNAPSHOT repository là bản release đã kiểm định.

Mốc 90 ngày là chính sách hiện hành tại tài liệu Sonatype, không phải cam kết lưu trữ lâu dài. Khi kế hoạch điều tra sự cố, bảo trì nhánh cũ hoặc dựng lại build có thời hạn dài hơn 90 ngày, không thể dựa vào SNAPSHOT trên Portal làm bản lưu duy nhất. [Sonatype — Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/).

### Publish SNAPSHOT bằng Maven và Gradle

Central Publishing Maven Plugin hỗ trợ SNAPSHOT trực tiếp từ phiên bản `0.7.0` trở lên. Nếu dùng Maven Deploy Plugin hoặc Gradle Maven Publish Plugin, có thể cấu hình repository snapshot tại endpoint riêng của Portal.

Ví dụ cấu hình Maven:

```xml
<distributionManagement>
  <snapshotRepository>
    <id>central-snapshots</id>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Đoạn này chỉ khai báo đích SNAPSHOT. Release lên Central Portal được xử lý bằng Central Publishing Maven Plugin và cấu hình publishing tương ứng; không đặt API upload của Portal làm URL Maven repository trong `distributionManagement`. Credential được khai báo theo repository ID trong `settings.xml` hoặc secret store của CI.

Ví dụ Maven consumer chỉ bật SNAPSHOT ở repository riêng:

```xml
<repositories>
  <repository>
    <id>central-portal-snapshots</id>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>
```

`updatePolicy=always` phù hợp với môi trường tích hợp cần nhận snapshot mới ở mỗi lần resolve. Với build thông thường, cân nhắc chính sách ít truy vấn hơn như `daily` hoặc `interval:X`; cập nhật thường xuyên hơn không làm artifact trở nên bất biến.

Gradle consumer có thể giới hạn snapshot repository vào đúng module:

```kotlin
repositories {
    maven {
        name = "Central Portal Snapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")

        content {
            includeModule("com.example", "payment-client")
        }
    }

    mavenCentral()
}
```

Content filter tránh truy vấn snapshot repository cho mọi dependency. Hãy giữ release dependencies trên Maven Central và chỉ mở snapshot repository cho module đang thử nghiệm.

## 3. Lưu giữ SNAPSHOT trong Nexus Repository hosted

Khi tổ chức tự host Maven repository bằng Nexus Repository, chính sách lưu giữ do quản trị viên cấu hình. Không có một thời hạn chung áp dụng cho mọi Nexus server. Quyết định phụ thuộc vào dung lượng, tần suất deploy, thời gian cần tái hiện lỗi, số nhánh đang được duy trì và nghĩa vụ audit của tổ chức.

Nexus hỗ trợ hosted, proxy và group repository. Với bài toán lưu giữ snapshot do đội phát triển phát hành, cần xem chính sách của **Maven hosted repository**. Proxy repository lại lưu cache của upstream; tuổi và mức sử dụng của cache có ý nghĩa khác với dữ liệu authoritative do nhóm upload. [Nexus — Repository Types](https://help.sonatype.com/en/repository-types.html).

### Cleanup Policies hiện hành

Trong Nexus Repository, quản trị viên tạo Cleanup Policy, gán policy cho repository và lên lịch cleanup. Với Maven, có thể chọn loại phát hành pre-release để nhắm đến version chứa `-SNAPSHOT`. Các tiêu chí thường gặp:

| Tiêu chí | Cách tính | Tác động |
| --- | --- | --- |
| Component Age | Tuổi component | Trên hosted repository, tính từ lúc upload hoặc cập nhật; trên proxy repository, tính từ lần đầu tải về |
| Component Usage | Thời gian từ lần tải gần nhất | Có thể dọn component không còn được dùng; nếu chưa từng được tải, ngày publish/update được dùng làm mốc |
| Release Type | Loại version | Maven version chứa `-SNAPSHOT` được phân loại là pre-release |
| Retain Select Versions | Giữ một số version gần nhất | Với Maven, tài liệu hiện hành áp dụng cho Releases; không nên giả định đây là bộ đếm snapshot tương đương task cũ |

Các policy có thể được gán cho cả hosted và proxy repository. Hãy xem trước danh sách component bị đánh dấu để tránh xóa nhầm artifact đang được nhánh bảo trì hoặc pipeline phụ thuộc. Tài liệu Sonatype lưu ý preview chỉ là ảnh chụp tại một thời điểm; kết quả thực tế có thể thay đổi khi có upload/download mới. [Nexus — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).

### Soft delete và thu hồi dung lượng

Cleanup Policy không nhất thiết xóa blob ngay khi task chạy:

1. Cleanup task đánh dấu component để soft-delete.
2. Component không còn xuất hiện trong giao diện repository, nhưng dữ liệu có thể vẫn chiếm dung lượng.
3. Task Compact Blob Store mới dọn blob đã soft-delete để thu hồi dung lượng lưu trữ.

Điều này quan trọng khi lập kế hoạch khôi phục. Soft-delete có thể tạo một khoảng thời gian phục hồi, nhưng không nên xem đó là bản backup hay cam kết giữ artifact. Với self-hosted Nexus, cần có backup repository/blob store và metadata theo quy trình vận hành riêng. [Nexus — Cleanup Tasks và Compact Blob Store](https://help.sonatype.com/en/cleanup-policies.html).

### Task Delete SNAPSHOT kiểu cũ

Một số phiên bản hoặc quy trình Nexus cũ có task **Maven — Delete SNAPSHOT**. Task này dọn các bản timestamped bên trong thư mục version `-SNAPSHOT` dựa trên các tham số:

- **Minimum snapshot count**: số bản snapshot tối thiểu giữ lại cho mỗi base version.
- **Snapshot retention (days)**: dọn bản cũ hơn số ngày quy định, đồng thời giữ số lượng tối thiểu.
- **Remove if released**: dọn snapshot khi đã tồn tại release cùng `groupId`, `artifactId` và base version; quy tắc này được ưu tiên trước minimum count.
- **Grace period after release**: số ngày chờ sau khi có release trước khi dọn snapshot tương ứng.

Ví dụ, khi `com.example:payment-client:2.3.0` đã được phát hành, task có thể dọn các bản timestamped thuộc `2.3.0-SNAPSHOT` theo thiết lập remove-if-released. Task **Delete Unused SNAPSHOT** dựa trên số ngày từ lần artifact được request đã được thay thế bằng Cleanup Policies. Kiểm tra phiên bản Nexus đang vận hành trước khi làm theo tài liệu task cũ. [Nexus — Maven SNAPSHOT Tasks](https://help.sonatype.com/en/maven-snapshot-tasks.html).

### So sánh nhanh Central Portal và Nexus hosted

| Khía cạnh | Central Portal SNAPSHOT | Nexus Maven hosted |
| --- | --- | --- |
| Ai đặt retention? | Sonatype quản lý; hiện cleanup sau 90 ngày | Quản trị viên tổ chức cấu hình |
| Tiêu chí dọn | Thời hạn dịch vụ công bố | Tuổi, mức sử dụng, loại version; task cũ còn có minimum snapshot count và grace period |
| Số bản gần nhất | Publisher không đặt được số lượng giữ lại | Có thể cấu hình bằng task Delete SNAPSHOT cũ; Cleanup Policy hiện hành có giới hạn tính năng theo edition/database |
| Cách thu hồi dữ liệu | Dịch vụ quản lý | Cleanup soft-delete, sau đó Compact Blob Store để thu hồi dung lượng |
| Mức phù hợp | Chia sẻ snapshot ngắn hạn cho thử nghiệm | Lưu snapshot nội bộ theo vòng đời nhánh và chính sách của tổ chức |

Không nên hiểu Nexus hosted tự động giữ snapshot vô thời hạn chỉ vì đó là kho nội bộ. Nếu không có cleanup policy, backup và người chịu trách nhiệm, dữ liệu vẫn có thể mất do thao tác quản trị hoặc sự cố lưu trữ.

## 4. Maven lưu trữ và resolve SNAPSHOT như thế nào?

Một dependency khai báo `2.3.0-SNAPSHOT` không nhất thiết được lưu trên repository dưới đúng tên file `payment-client-2.3.0-SNAPSHOT.jar`. Khi deploy với unique version (mặc định của Maven), repository tạo bản timestamped và build number.

Ví dụ:

```text
Base version:       2.3.0-SNAPSHOT
Timestamp:          20250129.130020
Build number:       7
Resolved version:   2.3.0-20250129.130020-7
```

File binary có thể có tên:

```text
payment-client-2.3.0-20250129.130020-7.jar
```

Trong thư mục base version `2.3.0-SNAPSHOT`, file `maven-metadata.xml` chứa thông tin ánh xạ base version tới timestamp/build cụ thể. Metadata có các phần `versioning/snapshot/timestamp`, `versioning/snapshot/buildNumber` và `versioning/snapshotVersions`; mỗi cặp classifier/extension có mapping riêng. Metadata cấp version này chỉ có ở snapshot repository. Maven dùng nó để tìm binary tương ứng với tọa độ base version mà consumer khai báo. [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html).

Ví dụ rút gọn:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.3.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20250129.130020</timestamp>
      <buildNumber>7</buildNumber>
    </snapshot>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>2.3.0-20250129.130020-7</value>
        <updated>20250129130020</updated>
      </snapshotVersion>
      <snapshotVersion>
        <classifier>sources</classifier>
        <extension>jar</extension>
        <value>2.3.0-20250129.130020-7</value>
        <updated>20250129130020</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

Đây là ví dụ minh họa cấu trúc. Khi deploy snapshot tiếp theo, metadata được cập nhật để trỏ tới bản mới nhất cho từng classifier/extension. Người dùng khai báo `2.3.0-SNAPSHOT` thường nhận bản mới nhất theo metadata và chính sách cập nhật của client.

### Vì sao metadata và binary cũ đều quan trọng?

Nếu cleanup xóa file timestamped nhưng metadata vẫn trỏ tới file đó, consumer có thể gặp 404. Nếu metadata được cập nhật để trỏ tới bản mới hơn, consumer resolve base version sẽ nhận binary mới thay vì binary của lần build cũ. Nếu metadata và lịch sử cũ đều bị dọn, việc xác định chính xác snapshot đã được dùng trong một build cũ trở nên khó khăn hơn.

Do đó, chỉ lưu tọa độ `2.3.0-SNAPSHOT` trong log CI là chưa đủ để dựng lại chính xác. Cần ghi lại timestamped version hoặc digest của binary thực tế đã resolve.

## 5. Retention khác với cache của Maven

Maven có chính sách cập nhật metadata repository, thường được khai báo bằng `updatePolicy`. Các giá trị thường dùng:

| Giá trị | Hành vi |
| --- | --- |
| `always` | Kiểm tra cập nhật ở mỗi lần resolve |
| `daily` | Kiểm tra mỗi ngày; đây là mặc định |
| `interval:X` | Kiểm tra theo khoảng X phút |
| `never` | Không kiểm tra lại khi artifact/metadata đã có cục bộ |

Ví dụ cấu hình snapshot repository:

```xml
<repository>
  <id>team-snapshots</id>
  <url>https://repo.example.com/repository/maven-snapshots</url>
  <releases>
    <enabled>false</enabled>
  </releases>
  <snapshots>
    <enabled>true</enabled>
    <updatePolicy>interval:15</updatePolicy>
    <checksumPolicy>fail</checksumPolicy>
  </snapshots>
</repository>
```

`updatePolicy` điều khiển tần suất Maven kiểm tra metadata/cập nhật từ remote. Nó **không** quy định repository giữ snapshot trong bao lâu. Ví dụ `never` không ngăn quản trị viên Nexus xóa snapshot ở server; nó chỉ khiến Maven ít kiểm tra lại khi đã có cache cục bộ.

Có thể yêu cầu Maven kiểm tra snapshot mới bằng:

```bash
mvn -U clean verify
```

`-U` yêu cầu Maven kiểm tra snapshot cập nhật. Nếu repository đã xóa bản timestamped mà metadata cũ hoặc cache không còn đủ dữ liệu, lệnh refresh không thể khôi phục file đã bị xóa.

Maven local repository mặc định thường nằm ở `~/.m2/repository`. Đây là cache cục bộ và có thể giúp một máy tiếp tục build sau khi remote cleanup, nhưng máy CI mới hoặc developer mới không có cache đó. Không coi Maven local repository là kho lưu trữ dài hạn của nhóm.

## 6. Retention khác với cache của Gradle

Gradle tự nhận diện version có hậu tố `-SNAPSHOT` là changing dependency. Với changing module, Gradle mặc định cache kết quả resolve trong **24 giờ**. Sau thời hạn đó, Gradle có thể hỏi repository để xem snapshot đã thay đổi chưa.

Có thể cấu hình TTL cho changing dependency:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(2, "hours")
}
```

Hoặc đánh dấu một dependency version không có hậu tố SNAPSHOT nhưng có nội dung thay đổi là changing:

```kotlin
dependencies {
    implementation("com.example:payment-client:2.3.0-SNAPSHOT")

    implementation("com.example:internal-client:2.3.0") {
        isChanging = true
    }
}
```

Gradle hỗ trợ:

- `--refresh-dependencies`: yêu cầu resolve lại metadata/dependency và kiểm tra thay đổi; không có nghĩa luôn tải lại toàn bộ file nếu checksum cho thấy artifact vẫn giống.
- `--offline`: chỉ dùng dependency có trong cache; nếu cache thiếu artifact cần thiết, build thất bại.
- Cache cleanup: Gradle định kỳ dọn các artifact cache không được sử dụng hơn 30 ngày. Đây là dọn cache cục bộ, không phải retention policy của remote repository.

Các con số 24 giờ và 30 ngày mô tả hai cơ chế khác nhau: TTL cho changing dependency và dọn cache không dùng. Chúng không thay đổi thời hạn lưu snapshot của Central hoặc Nexus. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 7. Ảnh hưởng của retention tới khả năng dựng lại

Giả sử pipeline của ứng dụng đã build thành công với `com.example:payment-client:2.3.0-SNAPSHOT` vào ngày 1/8. Build log chỉ ghi base version. Sau đó nhóm deploy nhiều lần, repository cleanup xóa bản timestamped cũ, và ngày 1/12 một runner sạch chạy lại commit cũ.

Có ba khả năng:

1. **Repository vẫn giữ snapshot cũ và metadata còn truy cập được**: build có thể resolve đúng bản timestamped nếu build được cấu hình để dùng đúng timestamp/digest.
2. **Metadata base version đã trỏ tới snapshot mới**: build cũ resolve cùng base version nhưng nhận binary khác. Kết quả build không còn tương đương lần chạy trước.
3. **Snapshot timestamp cũ đã bị cleanup**: build cần chính binary cũ có thể không resolve được. Cache trên máy developer có thể che giấu lỗi này; runner sạch sẽ bộc lộ nó.

Retention quá ngắn so với vòng đời nhánh bảo trì làm giảm khả năng dựng lại. Retention dài hơn tăng khả năng điều tra và tái hiện lỗi, nhưng làm repository tăng dung lượng. Chính sách cần cân bằng giữa chi phí lưu trữ và thời gian nhóm có thể cần tái dựng một release candidate.

### Ma trận ảnh hưởng

| Thay đổi/chính sách | Tác động với build hiện tại | Tác động với clean rebuild lịch sử |
| --- | --- | --- |
| Deploy lại cùng base SNAPSHOT | Có thể resolve binary mới sau khi cache hết hạn | Khó nhận lại binary cũ nếu chỉ ghi base version |
| Xóa timestamped snapshot cũ | Máy còn cache có thể vẫn build | Runner sạch không lấy được binary đã xóa |
| Xóa metadata version-level | Client khó resolve timestamped snapshot qua base version | Phải có tọa độ timestamp/digest và artifact archive riêng |
| Gradle cache TTL hết hạn | Gradle kiểm tra remote lại | Kết quả có thể đổi nếu snapshot đã thay |
| Gradle/Maven offline cache còn đủ file | Build có thể chạy offline | Chỉ tái hiện được trên máy có đúng cache; không đảm bảo cho máy khác |
| Chuyển dependency sang release immutable | Build ổn định hơn | Có thể resolve lại đúng version và nội dung theo repository release |

Một dependency lockfile hữu ích để kiểm soát version được chọn, nhưng khóa `2.3.0-SNAPSHOT` không biến nội dung mutable thành artifact bất biến. Muốn tái dựng chính xác, phải lưu dấu vết của binary đã resolve, không chỉ tên base version.

## 8. Chính sách retention nên thiết kế như thế nào?

Không nên áp dụng cùng một thời hạn cho mọi repository. Tách ít nhất ba nhóm:

| Repository | Nội dung | Mục tiêu lưu giữ |
| --- | --- | --- |
| Developer snapshots | Bản deploy thường xuyên từ nhánh làm việc | Giữ ngắn, phục vụ tích hợp gần thời điểm phát triển |
| Release-candidate / integration snapshots | Bản được dùng để kiểm thử liên nhóm hoặc kiểm thử dài ngày | Giữ đủ lâu để hoàn tất chu kỳ kiểm thử, triage và phê duyệt |
| Release repository | Version đã được phê duyệt | Lưu lâu dài theo chính sách bảo toàn artifact và backup |

Một policy thực tế cần trả lời:

- Nhánh cũ còn được hỗ trợ bao lâu?
- Thời gian tối đa từ lúc phát hiện lỗi đến khi nhóm cần dựng lại build là bao lâu?
- Có giữ tối thiểu một số snapshot gần nhất không?
- Khi release cùng base version được công bố, có dọn snapshot tương ứng không?
- Có ngoại lệ cho snapshot gắn với release candidate hoặc incident không?
- Backup repository và blob store có giữ đủ lâu hơn retention cleanup không?
- Ai được phép thay đổi cleanup policy và ai rà soát preview trước khi áp dụng?

Với Nexus, có thể áp dụng Release Type = Pre-releases/Snapshots và Component Age/Usage phù hợp. Nếu đang dùng task Delete SNAPSHOT kiểu cũ, đánh giá minimum snapshot count, retention days, remove-if-released và grace period. Không dùng một con số mẫu mà chưa so với nhịp build, vòng đời nhánh và yêu cầu audit của tổ chức.

Đặc biệt, Component Usage có thể dọn snapshot không được tải trong thời gian dài. Một snapshot của nhánh cũ có thể ít được tải nhưng vẫn cần để điều tra sự cố sau nhiều tháng. Với loại artifact này, hãy cân nhắc archive riêng hoặc ngoại lệ giữ lại thay vì chỉ dựa vào lượt tải gần nhất.

## 9. Quy trình bảo toàn bằng chứng để dựng lại build

Nếu snapshot có vai trò trong một bản build cần kiểm toán hoặc phát hành, hãy ghi nhận đúng binary đã được resolve:

1. **Ghi tọa độ đầy đủ**: groupId, artifactId, base version, timestamped version, classifier và extension.
2. **Ghi repository nguồn**: URL repository, repository ID, mirror/proxy nếu có.
3. **Lưu digest**: SHA-256 của JAR/POM và các artifact liên quan.
4. **Lưu binary thực tế**: archive artifact, POM và metadata snapshot cần thiết trong artifact store có retention phù hợp.
5. **Ghi source provenance**: Git commit, tag, build number, pipeline run ID và thời điểm build.
6. **Khóa môi trường build**: Maven Wrapper/Gradle Wrapper, JDK/toolchain, plugin version, dependency lock và cấu hình build.
7. **Lưu SBOM và build evidence**: danh sách dependency đã resolve, checksum và kết quả kiểm thử.
8. **Chạy thử clean rebuild định kỳ**: dùng runner/cache sạch để xác nhận repository và archive còn đủ dữ liệu.

Không lưu credential, token hoặc private signing key trong bundle evidence. Artifact đã ký có thể lưu chữ ký và public key/fingerprint để phục vụ kiểm tra; bí mật ký cần được bảo vệ riêng.

### Ví dụ manifest evidence

Một file manifest đơn giản có thể lưu cạnh build record:

```yaml
build:
  commit: "a1b2c3d4"
  pipelineRun: "release-candidate-1842"
  tool: "Gradle 9.9"
  jdk: "Temurin 21"

dependency:
  groupId: "com.example"
  artifactId: "payment-client"
  baseVersion: "2.3.0-SNAPSHOT"
  resolvedVersion: "2.3.0-20250129.130020-7"
  classifier: ""
  extension: "jar"
  repository: "https://repo.example.com/repository/maven-snapshots"
  sha256: "replace-with-actual-digest"
```

Các giá trị trên chỉ là mẫu; cần ghi dữ liệu thực do build tool/repository trả về. Nếu chỉ ghi `2.3.0-SNAPSHOT`, manifest chưa xác định chính xác binary đã được dùng.

## 10. Chuyển từ SNAPSHOT sang release bất biến

Một quy trình phát hành tốt không promote trực tiếp một dependency mutable rồi tiếp tục tham chiếu `-SNAPSHOT` trong POM release. Thay vào đó:

1. Chọn snapshot đã qua kiểm thử và ghi nhận timestamp/digest.
2. Tạo release candidate từ commit đã cố định.
3. Kiểm tra toàn bộ dependency graph để không còn dependency `-SNAPSHOT`.
4. Build với version release và dependency release bất biến.
5. Tạo checksum, chữ ký, POM và SBOM cho bộ artifact cuối.
6. Publish lên Central theo quy trình validation/publish.
7. Sau publish, kiểm chứng artifact từ repository và lưu release evidence.
8. Duy trì repository release/backup theo chính sách lâu dài; snapshot cũ có thể được cleanup sau khi hết nhu cầu điều tra.

Maven Central yêu cầu release chỉ phụ thuộc vào các file release đã có sẵn trong repository. Không phát hành một POM release mà dependency graph vẫn chứa SNAPSHOT; build của consumer sẽ thay đổi theo snapshot upstream hoặc thất bại khi snapshot bị dọn. [Apache Maven — Guide to Uploading Artifacts to Central](https://maven.apache.org/repository/guide-central-repository-upload.html).

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Máy developer build được, runner sạch thất bại | Máy cũ có snapshot trong local cache; repository đã cleanup | Lấy artifact từ evidence archive hoặc chuyển dependency sang release |
| Build cùng commit cho kết quả khác | Base SNAPSHOT đã trỏ tới binary mới hơn sau khi metadata đổi | Ghi timestamped version/digest và dùng release immutable khi cần tái lập |
| Maven không nhận snapshot mới | `updatePolicy` còn hiệu lực hoặc local metadata chưa hết hạn | Dùng `-U`/policy phù hợp và kiểm tra repository metadata |
| Gradle vẫn dùng snapshot cũ | Changing dependency còn trong cache TTL mặc định | Dùng `--refresh-dependencies` hoặc cấu hình TTL theo nhu cầu |
| Build offline thất bại | Cache máy không có snapshot đã bị cleanup | Đưa artifact vào repository lưu giữ hoặc archive bằng chứng build |
| Nexus dọn nhầm snapshot của nhánh bảo trì | Cleanup policy chỉ dựa vào tuổi/lượt tải | Preview policy, phân nhóm repository và tạo ngoại lệ retention cho nhánh cần giữ |
| Cleanup đã soft-delete nhưng dung lượng không giảm | Blob chưa được compact | Lên lịch Compact Blob Store theo quy trình vận hành |
| Snapshot biến mất sau khi có release | Policy Remove if released đã được bật | Kiểm tra release cùng GAV/base version và lưu bằng chứng trước khi cleanup |
| Release POM bị từ chối hoặc không tái lập | Dependency graph còn chứa SNAPSHOT | Thay bằng dependency release và build lại trước publish |
| Lockfile vẫn trỏ `-SNAPSHOT` nhưng binary thay đổi | Lock version không pin byte của changing artifact | Lưu timestamped version và digest; không dựa vào lockfile đơn lẻ |
| Tưởng Central SNAPSHOT được lưu vĩnh viễn | Nhầm snapshot repository với release repository | Ghi nhớ thời hạn cleanup hiện tại 90 ngày và archive artifact quan trọng riêng |

## 12. Bài tập tình huống có đáp án

**Tình huống A.** Một nhóm publish `2.3.0-SNAPSHOT` lên Central Portal và dự định dựng lại release candidate sau bốn tháng. Có thể dựa vào cùng tọa độ để lấy đúng binary cũ không?

**Đáp án:** Không nên. Central hiện cleanup SNAPSHOT sau 90 ngày và base version có thể đã trỏ tới bản mới. Hãy archive binary, POM, timestamped version và digest trong hệ thống lưu trữ có retention phù hợp.

**Tình huống B.** Nexus hosted repository có cleanup policy xóa pre-release sau 30 ngày. Một nhánh bảo trì không hoạt động 45 ngày rồi cần build lại. Điều gì có thể xảy ra?

**Đáp án:** Snapshot của nhánh có thể đã bị soft-delete dù trước đó build thành công. Runner sạch sẽ không resolve được binary cũ; cache của máy developer có thể che giấu vấn đề. Điều chỉnh retention theo vòng đời nhánh hoặc archive artifact cần thiết.

**Tình huống C.** Maven dependency khai báo `1.4.0-SNAPSHOT`; file `maven-metadata.xml` cập nhật timestamp mới. Vì sao cùng một POM có thể lấy JAR khác ở hai thời điểm?

**Đáp án:** Base version được metadata ánh xạ tới timestamp/build number mới nhất. Khi publisher deploy snapshot mới, metadata thay đổi và client sau khi kiểm tra update có thể lấy binary mới.

**Tình huống D.** Gradle đã cache SNAPSHOT trong 24 giờ nên build chưa nhận binary mới. Có phải repository cleanup chưa chạy không?

**Đáp án:** Không thể kết luận như vậy. TTL 24 giờ là chính sách cache changing dependency của Gradle; nó độc lập với cleanup trên repository. Dùng `--refresh-dependencies` để yêu cầu resolve lại, rồi kiểm tra metadata và artifact remote.

**Tình huống E.** Một build cần tái hiện sau sáu tháng. Nhóm đã lưu Gradle lockfile nhưng dependency vẫn là `2.3.0-SNAPSHOT`. Đã đủ bằng chứng chưa?

**Đáp án:** Chưa. Lockfile giữ version được chọn, nhưng snapshot version vẫn mutable. Cần lưu binary thực tế, timestamped version, checksum, repository URL, commit và toolchain.

**Tình huống F.** Nexus đã soft-delete snapshot nhưng dung lượng blob store chưa giảm. Vì sao?

**Đáp án:** Soft delete chỉ đánh dấu component để ẩn khỏi repository. Cần chạy Compact Blob Store để dọn blob và thu hồi dung lượng theo hướng dẫn Nexus.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Publish Portal Snapshots](https://central.sonatype.org/publish/publish-portal-snapshots/): bật namespace SNAPSHOT, endpoint, cách publish/consume và thời hạn cleanup hiện hành.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): release trên Central không thể sửa hoặc xóa.
- [Sonatype — Nexus Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup theo tuổi, mức sử dụng, loại release, soft delete và compact blob store.
- [Sonatype — Maven SNAPSHOT Tasks](https://help.sonatype.com/en/maven-snapshot-tasks.html): minimum snapshot count, retention days, remove-if-released và grace period.
- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group và cách cache remote.
- [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html): metadata cấp version và ánh xạ timestamped SNAPSHOT.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): snapshot enablement, updatePolicy và checksumPolicy.
- [Apache Maven — Guide to Uploading Artifacts to Central](https://maven.apache.org/repository/guide-central-repository-upload.html): release và dependency requirements của Central.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): changing dependency, TTL 24 giờ, offline và refresh.
- [Gradle — Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html): SNAPSHOT và changing module semantics.

Một chính sách lưu giữ tốt không chỉ giúp kiểm soát dung lượng repository. Nó quyết định nhóm có thể lấy lại đúng binary từng dùng trong một build lịch sử hay không. Dùng SNAPSHOT cho tích hợp ngắn hạn, giữ release bất biến cho phân phối, và lưu timestamped artifact cùng digest khi cần khả năng dựng lại vượt quá thời hạn cleanup của repository.

