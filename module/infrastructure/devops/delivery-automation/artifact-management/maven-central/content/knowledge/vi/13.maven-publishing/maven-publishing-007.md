# Phân biệt tải lên để thẩm định với tự động công khai bằng autoPublish

Khi phát hành thư viện JVM lên Maven Central, **upload bundle để Portal kiểm tra** và **publish phiên bản ra kho công khai** là hai chặng khác nhau. Central Publisher Portal nhận bundle, tạo deployment, chạy validation và sau đó xử lý việc công khai. Deployment có thể dừng ở trạng thái đã được thẩm định để chờ người dùng bấm Publish, hoặc tự động chuyển sang publish nếu cấu hình cho phép.

Trong Central Publishing Maven Plugin, `autoPublish` quyết định **điều gì xảy ra sau khi validation thành công**. Giá trị `false` giữ deployment ở chế độ người dùng quản lý; giá trị `true` cho Portal tự publish deployment hợp lệ. Cấu hình này không bỏ qua upload, không bỏ qua validation và không làm một bundle lỗi trở nên hợp lệ.

Bài học thuộc chương **Xuất bản với Maven** của dịch vụ quản lý vòng đời thư viện JVM. Nội dung tập trung vào vòng đời deployment, cấu hình `autoPublish`, cách pipeline chờ đúng trạng thái và cách kiểm soát rủi ro khi phát hành tự động.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt upload, validation, manual publish và automatic publish.
2. Giải thích các trạng thái `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED` và `FAILED`.
3. Nêu giá trị mặc định và tác động của `autoPublish` trong Central Publishing Maven Plugin.
4. Cấu hình chế độ quản lý thủ công để giữ deployment chờ phê duyệt.
5. Cấu hình tự động công khai sau validation và chọn `waitUntil` phù hợp.
6. Phân biệt `BUILD SUCCESS` với bằng chứng rằng phiên bản đã được công khai.
7. Theo dõi `deploymentId`, xử lý validation failure và kiểm chứng release sau publish.

## 2. Upload và publish là hai chặng khác nhau

Một release Maven Central thông thường đi qua các bước:

1. Maven build và test mã nguồn.
2. Plugin thu thập POM, JAR, sources/Javadoc, chữ ký và checksum để tạo bundle.
3. Bundle được upload lên Central Publisher Portal.
4. Portal tạo deployment và kiểm tra metadata, tọa độ, chữ ký, checksum và cấu trúc bundle.
5. Deployment đạt validation.
6. Deployment được publish thủ công hoặc tự động.
7. Portal phân phối artifact lên Maven Central để consumer tải theo tọa độ GAV.

```mermaid
flowchart TD
    A["Build, test và đóng gói"] --> B["Tạo Central bundle"]
    B --> C["Upload bundle"]
    C --> D["Portal tạo deployment"]
    D --> E["Validation"]
    E --> F{"Validation đạt?"}
    F -->|"Không"| X["FAILED<br/>Đọc lỗi, sửa bundle"]
    X --> A
    F -->|"Có"| G["VALIDATED"]
    G --> H{"autoPublish?"}
    H -->|"false"| I["Chờ người có quyền bấm Publish"]
    H -->|"true"| J["Tự động chuyển sang publish"]
    I --> K["PUBLISHING"]
    J --> K
    K --> L["PUBLISHED"]
    L --> M["Consumer tải từ Maven Central"]
```

| Mốc | Điều đã xảy ra | Điều chưa thể kết luận |
| --- | --- | --- |
| Upload thành công | Portal đã nhận bundle và tạo deployment | Bundle chưa chắc đã hợp lệ hoặc công khai |
| Validation thành công | Bundle vượt qua các kiểm tra của Portal | Deployment có thể vẫn chờ Publish |
| Publish thành công | Portal đã phân phối deployment lên Maven Central | Consumer vẫn cần kiểm tra đúng GAV và khả năng resolve |
| Consumer kiểm chứng thành công | Dự án độc lập tải và sử dụng được GAV vừa phát hành | Đã có bằng chứng thực tế về khả năng tiêu thụ |

Một lệnh `mvn deploy` có thể hoàn tất upload và validation nhưng chưa công khai artifact nếu chế độ publish là thủ công. Không dùng riêng thông báo `BUILD SUCCESS` để kết luận release đã có trên Maven Central.

## 3. Các trạng thái deployment trên Central Publisher Portal

Portal Publisher API cung cấp trường `deploymentState` để theo dõi tiến trình của từng deployment:

| Trạng thái | Ý nghĩa | Việc cần làm |
| --- | --- | --- |
| `PENDING` | Bundle đã upload, đang chờ validation service xử lý | Theo dõi deployment |
| `VALIDATING` | Portal đang kiểm tra bundle | Chờ kết quả |
| `VALIDATED` | Bundle đã vượt validation; ở chế độ thủ công đang chờ người dùng publish | Review kết quả và Publish nếu đúng quy trình |
| `PUBLISHING` | Deployment đã được yêu cầu publish và đang được đưa lên Maven Central | Chờ hoàn tất |
| `PUBLISHED` | Deployment đã được upload thành công lên Maven Central | Kiểm tra artifact và consumer |
| `FAILED` | Deployment gặp lỗi; API có thể trả thêm trường `errors` | Đọc lỗi, xác định lỗi validation hay publish |

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation đạt
    VALIDATING --> FAILED: Validation lỗi
    VALIDATED --> PUBLISHING: Publish thủ công hoặc tự động
    VALIDATED --> FAILED: Lỗi xử lý
    PUBLISHING --> PUBLISHED: Phân phối thành công
    PUBLISHING --> FAILED: Publish lỗi
    FAILED --> [*]: Điều tra và tạo deployment mới
    PUBLISHED --> [*]
```

Ở chế độ `USER_MANAGED`, deployment đạt `VALIDATED` rồi chờ người dùng bấm Publish trong Portal. Ở chế độ `AUTOMATIC`, nếu validation đạt, Portal tự bắt đầu publish; trạng thái `VALIDATED` có thể tồn tại rất ngắn hoặc không phải điểm dừng để người dùng phê duyệt.

**`VALIDATED` không đồng nghĩa `PUBLISHED`.** Đây là ranh giới quan trọng nhất khi đọc trạng thái hoặc thiết kế pipeline. [Sonatype — Publisher API: deployment states](https://central.sonatype.org/publish/publish-portal-api/)

## 4. autoPublish trong Maven plugin hoạt động thế nào?

Central Publishing Maven Plugin có tùy chọn:

```xml
<autoPublish>true</autoPublish>
```

Ý nghĩa:

- `false`: upload và validation xong thì deployment chờ thao tác Publish thủ công.
- `true`: nếu validation thành công, Portal tự tiếp tục publish deployment.
- Mặc định: `false`.

Khi không khai báo `autoPublish`, plugin dùng chế độ quản lý thủ công. Đây là lựa chọn hữu ích khi nhóm muốn review deployment, xác nhận đúng version, namespace và bundle trước khi công khai. Khi dùng CI release đã có kiểm thử và cổng phê duyệt trước upload, `autoPublish=true` có thể loại bỏ bước bấm Publish thủ công.

`autoPublish` chỉ quyết định bước sau validation. Nếu Portal trả `FAILED` vì thiếu POM, chữ ký, checksum hoặc metadata, deployment vẫn thất bại; tùy chọn tự động không thể vượt qua validation. [Sonatype — Maven plugin: Automatic Publishing](https://central.sonatype.org/publish/publish-portal-maven/)

## 5. Cấu hình Maven ở chế độ quản lý thủ công

Ví dụ POM sử dụng Central Publishing Maven Plugin:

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
        <deploymentName>telemetry-core-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

`0.12.0` là phiên bản plugin được tài liệu công bố tại thời điểm biên soạn. Dự án nên ghim phiên bản đã được kiểm thử.

Thông tin xác thực Portal nằm trong `settings.xml`, không đặt trong POM:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

`publishingServerId` phải khớp với `id` của server. Trong CI, hai giá trị token phải lấy từ secret manager hoặc secret variables. Không commit token vào Git và không in chúng ra log.

Chạy release:

```bash
mvn -B clean deploy
```

Kết quả thường thấy trong chế độ này:

```text
Uploaded bundle successfully
Deployment will require manual publishing
Waiting until Deployment <deployment-id> is validated
Deployment <deployment-id> has been validated
To finish publishing visit https://central.sonatype.com/publishing/deployments
BUILD SUCCESS
```

Thông báo trên có nghĩa:

- Maven đã tạo bundle và upload thành công.
- Portal đã xác nhận deployment vượt qua validation.
- Deployment vẫn cần thao tác Publish thủ công.
- `BUILD SUCCESS` phản ánh goal đã đạt điều kiện chờ được cấu hình; không có nghĩa artifact đã công khai.

Người có quyền publish đăng nhập [Central Publisher Portal — Deployments](https://central.sonatype.com/publishing/deployments), tìm đúng deployment theo tên hoặc ID, kiểm tra GAV và validation results rồi chọn **Publish**. Sau đó theo dõi đến `PUBLISHED`.

### 5.1. Khi nào nên dùng chế độ thủ công?

Chế độ này phù hợp khi:

- Nhóm mới thiết lập namespace hoặc quy trình phát hành.
- Release đầu tiên cần kiểm tra POM, GAV, license, chữ ký và bundle.
- Một người build, người khác review và phê duyệt công khai.
- Release có rủi ro cao hoặc yêu cầu phê duyệt theo quy định nội bộ.
- CI chỉ nên tạo deployment để người phụ trách quyết định thời điểm publish.

Một cổng phê duyệt chỉ có ý nghĩa nếu có người thực sự kiểm tra deployment. Người phê duyệt cần xác nhận deployment đúng release tag, đúng version và đúng phạm vi namespace.



## 6. Cấu hình tự động công khai sau validation

Khi đã có pipeline tin cậy, có thể cấu hình `autoPublish=true`:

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
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
        <deploymentName>telemetry-core-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Với cấu hình này:

1. Maven build và tạo bundle.
2. Plugin upload bundle lên Portal.
3. Portal chạy validation.
4. Nếu validation đạt, Portal tự bắt đầu publish.
5. Plugin tiếp tục theo dõi cho đến khi deployment đạt `PUBLISHED` hoặc gặp lỗi.

`autoPublish=true` không có nghĩa Maven bỏ qua validation hoặc Portal lập tức đưa JAR lên kho công khai khi nhận file. Validation vẫn là điều kiện bắt buộc; chỉ sau khi đạt thì quá trình publish tự động mới được tiếp tục.

### 6.1. Khi nào nên bật autoPublish?

Có thể dùng chế độ tự động khi:

- Release chỉ được kích hoạt bởi Git tag được bảo vệ.
- Unit test, integration test, static analysis và kiểm tra dependency đều đạt.
- POM, sources/Javadoc, chữ ký và checksum đã được xác minh trước upload.
- Namespace và Portal token thuộc đúng tài khoản/nhóm có quyền publish.
- Nhóm đã thử quy trình với deployment thủ công và hiểu kết quả validation.
- Có log, deployment ID, commit SHA và release tag để truy vết.
- Có cảnh báo khi publish thất bại và quy trình phát hành version sửa lỗi.

Không nên bật autoPublish chỉ để pipeline chạy nhanh hơn khi chưa có các cổng chất lượng trước upload. Một khi Portal công khai release, artifact trên Maven Central là bất biến; lỗi cần được sửa bằng version mới.

## 7. waitUntil: pipeline chờ đến upload, validation hay publish?

`autoPublish` quyết định deployment có tự publish sau validation hay không. `waitUntil` quyết định Maven plugin **chờ đến trạng thái nào rồi mới kết thúc goal**.

| waitUntil | Điều kiện plugin chờ | Ý nghĩa với pipeline |
| --- | --- | --- |
| `uploaded` | Bundle đã upload lên Central | Chỉ xác nhận upload; validation có thể vẫn đang chạy hoặc sẽ thất bại |
| `validated` | Bundle đã upload và validation hoàn tất | Xác nhận Portal đã kiểm tra; không khẳng định đã công khai |
| `published` | Bundle đã upload, validation đạt và publish hoàn tất | Xác nhận deployment đã công khai; chỉ dùng cùng automatic publishing |

Mặc định `waitUntil=validated`. Nếu `autoPublish=true` nhưng giữ mặc định này, Maven có thể kết thúc khi Portal đã xác nhận validation, trong khi quá trình publish vẫn đang tiếp diễn. Nếu CI cần chờ cho đến khi artifact thực sự được công khai, cấu hình `waitUntil=published` cùng `autoPublish=true`.

Ví dụ:

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
  <waitMaxTime>1800</waitMaxTime>
  <waitPollingInterval>5</waitPollingInterval>
</configuration>
```

`waitMaxTime` là thời gian chờ tối đa tính bằng giây; tài liệu quy định không nhỏ hơn 1800 giây. `waitPollingInterval` là khoảng cách giữa các lần kiểm tra trạng thái, tối thiểu 5 giây. Có thể giữ mặc định nếu nhóm không có nhu cầu đặc biệt.

| Cấu hình | Hành vi | Dùng khi |
| --- | --- | --- |
| `autoPublish=false` + `waitUntil=validated` | Upload, validation, rồi dừng chờ manual Publish | Cần cổng review thủ công |
| `autoPublish=true` + `waitUntil=validated` | Tự publish sau validation; Maven chỉ chờ đến validation | Pipeline không cần chờ publish hoàn tất trong cùng job |
| `autoPublish=true` + `waitUntil=published` | Tự publish và chờ đến trạng thái công khai | Pipeline cần kết quả release cuối cùng |
| `autoPublish=false` + `waitUntil=published` | Không phù hợp; không có thao tác tự publish để đạt trạng thái chờ | Không dùng tổ hợp này |
| `waitUntil=uploaded` | Kết thúc sau upload, không chờ validation | Chỉ dùng khi một quy trình khác theo dõi validation độc lập |

**Lưu ý:** `BUILD SUCCESS` với `waitUntil=uploaded` chỉ chứng minh bundle đã upload. `BUILD SUCCESS` với `waitUntil=validated` chứng minh validation đã đạt. `BUILD SUCCESS` với `waitUntil=published` mới là tín hiệu từ plugin rằng deployment đã đạt trạng thái publish mà nó chờ.

## 8. Cùng một lựa chọn ở Publisher API

Nếu không dùng Maven plugin mà tự động hóa qua Central Publisher API, tham số `publishingType` có ý nghĩa tương ứng:

| publishingType | Hành vi |
| --- | --- |
| `USER_MANAGED` | Mặc định; upload và validation, sau đó người dùng publish qua Portal UI |
| `AUTOMATIC` | Upload, validation và tự động publish nếu validation đạt |

Ví dụ API upload bundle ở chế độ quản lý thủ công:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED"
```

Ở chế độ tự động, đổi tham số thành `publishingType=AUTOMATIC`. API trả về `deploymentId` để theo dõi trạng thái; token phải là Portal user token hợp lệ. Không ghi token thật vào script, command history hoặc log CI.

Tra cứu trạng thái bằng deployment ID:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=<DEPLOYMENT_ID>"
```

Kết quả JSON có trường `deploymentState` và có thể kèm danh sách PURL hoặc thông tin lỗi. Khi deployment `USER_MANAGED` đạt `VALIDATED`, người dùng có thể Publish qua Portal UI hoặc gọi API publish tương ứng nếu hệ thống được phép thao tác. Với `AUTOMATIC`, Portal tự chuyển deployment sang `PUBLISHING` sau validation đạt.

Tài liệu: [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

## 9. Theo dõi deployment và giữ bằng chứng release

Mỗi lần upload tạo một `deploymentId`. ID này là chìa khóa để tra cứu trạng thái, xử lý sự cố và đối chiếu log CI với deployment trong Portal.

Nên lưu tối thiểu:

| Trường | Mục đích |
| --- | --- |
| GAV của từng module | Biết chính xác thành phần nào được phát hành |
| Git tag và commit SHA | Truy về mã nguồn tạo release |
| Deployment name | Nhận diện release trên trang Deployments |
| `deploymentId` | Tra cứu trạng thái trong Portal API |
| Chế độ publish | Biết deployment dùng USER_MANAGED hay AUTOMATIC |
| `autoPublish` và `waitUntil` | Hiểu pipeline chờ/đưa deployment đi tiếp như thế nào |
| Thời điểm upload, validation, publish | Điều tra độ trễ hoặc lỗi |
| Kết quả validation | Biết bundle đã vượt các kiểm tra nào |
| Log build và phiên bản plugin | Tái hiện quy trình tạo bundle |

Không lưu user token, passphrase hoặc private key trong release record. Chỉ lưu định danh an toàn và log đã loại bỏ bí mật.

### 9.1. Kiểm tra sau khi Portal báo PUBLISHED

Sau khi deployment đạt `PUBLISHED`:

1. Xác nhận GAV trên trang deployment.
2. Kiểm tra POM và artifact theo đường dẫn Maven Repository Layout.
3. Tải POM/JAR từ repository công khai và xác minh checksum/chữ ký.
4. Tạo một consumer project sạch, khai báo GAV và chạy `mvn dependency:tree` hoặc unit test.
5. Ghi lại kết quả cùng commit/tag và deployment ID.

Tìm kiếm trên giao diện Central có thể cập nhật chậm hơn trạng thái publish hoặc repository endpoint. Vì vậy, kiểm chứng bằng tọa độ trực tiếp và consumer độc lập có giá trị hơn việc chỉ thấy tên artifact trong trang tìm kiếm.

## 10. Xử lý validation và publish thất bại

### 10.1. Validation trả FAILED

Các nguyên nhân phổ biến:

- POM thiếu metadata bắt buộc hoặc sai GAV.
- Namespace chưa xác minh hoặc tài khoản không có quyền publish.
- Thiếu sources/Javadoc, chữ ký hoặc checksum.
- Chữ ký không hợp lệ hoặc không tương ứng với file.
- Bundle có layout sai hoặc chứa thành phần không hợp lệ.
- Version release đã tồn tại trên Central.

Cách xử lý:

1. Đọc trường `errors` hoặc Validation Results trong Portal.
2. Xác định file/coordinate cụ thể gây lỗi.
3. Sửa POM hoặc cấu hình build.
4. Tạo lại bundle từ đúng source/tag và ký lại các file đã thay đổi.
5. Upload deployment mới.
6. Chỉ publish khi deployment mới đạt validation.

Không sửa trực tiếp nội dung deployment đã upload. Bundle là đầu vào của một deployment cụ thể; sau khi sửa, cần tạo deployment mới với bundle đã được dựng lại.

### 10.2. Upload thành công nhưng chưa thấy PUBLISHED

Đây có thể là hành vi đúng nếu:

- `autoPublish=false`: deployment đang `VALIDATED` và chờ người dùng.
- `autoPublish=true` nhưng `waitUntil=validated`: Maven đã kết thúc sau validation; Portal vẫn đang publish.
- Deployment đang `PUBLISHING`: Portal đã bắt đầu đồng bộ lên Central.
- Pipeline chỉ dùng `waitUntil=uploaded`: chưa biết kết quả validation.

Đọc trạng thái Portal bằng deployment ID trước khi chạy lại upload. Không tạo deployment trùng chỉ vì pipeline kết thúc trước khi trạng thái publish hoàn tất.

### 10.3. Publish thất bại sau validation

Nếu trạng thái `FAILED` xuất hiện sau `PUBLISHING`, đọc chi tiết lỗi trong Portal/API và lưu lại deployment ID. Kiểm tra Central Status nếu có dấu hiệu lỗi dịch vụ, sau đó làm theo hướng dẫn hỗ trợ.

Nếu cần gửi yêu cầu hỗ trợ cho deployment FAILED, không xóa deployment trước khi thu thập bằng chứng; tài liệu API lưu ý các file của deployment có thể cần thiết cho việc điều tra. Nếu deployment chỉ là thử nghiệm và không cần giữ lại, Portal API cho phép drop deployment ở trạng thái `VALIDATED` hoặc `FAILED`. Không drop deployment đã publish.

### 10.4. Không thể sửa version đã công khai

Maven Central không cho phép sửa hoặc xóa artifact release đã publish theo quy trình thông thường. Nếu phát hiện lỗi sau `PUBLISHED`, tạo version mới (ví dụ `1.4.1`), sửa mã nguồn, build, ký, upload và publish lại. Không dùng lại GAV/version cũ với nội dung khác.

## 11. Phân biệt autoPublish, skipUpload và skipPublishing

Ba tùy chọn này dễ nhầm vì đều có từ publish, nhưng tác động khác nhau:

| Tùy chọn | Tác động | Có upload bundle không? |
| --- | --- | --- |
| `autoPublish` | Quyết định tự công khai sau validation hay chờ người dùng | Có, nếu các bước upload không bị skip |
| `skipUpload` | Tạo/stage bundle rồi dừng, không gửi lên Portal | Không |
| `skipPublishing` | Loại artifact của module khỏi staging/bundle | Bundle có thể vẫn được upload cho các module khác |

Ví dụ `skipUpload=true` phù hợp khi muốn tạo `central-bundle.zip` để kiểm tra nội bộ hoặc upload thủ công sau. `skipPublishing=true` không có nghĩa là tạo bundle đầy đủ rồi dừng; artifact của module bị loại khỏi bundle. Trong multi-module build, tùy chọn này được áp dụng độc lập cho từng module.

Không sử dụng `skipPublishing` như một cách “tạm hoãn công khai” nếu mục tiêu là giữ bundle để review; dùng `skipUpload` hoặc `autoPublish=false` tùy điểm dừng mong muốn. [Sonatype — Maven plugin configuration](https://central.sonatype.org/publish/publish-portal-maven/)

## 12. Thiết kế pipeline CI/CD có cổng kiểm soát

Một pipeline có thể tách làm hai pha:

- **Pha chuẩn bị và thẩm định:** build/test, tạo bundle, upload, chờ validation. Có thể dùng cho release candidate hoặc để người có trách nhiệm review.
- **Pha công khai:** chỉ chạy khi tag được bảo vệ và điều kiện release đã đạt; publish thủ công hoặc bật autoPublish theo chính sách.

Ví dụ cấu hình release tự động trong POM:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
    <deploymentName>release-telemetry-core</deploymentName>
  </configuration>
</plugin>
```

Workflow CI rút gọn:

```yaml
name: Publish Maven release

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up JDK and Maven credentials
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "17"
          cache: maven
          server-id: central
          server-username: CENTRAL_TOKEN_USERNAME
          server-password: CENTRAL_TOKEN_PASSWORD

      - name: Build, validate and publish
        run: mvn -B clean deploy
        env:
          CENTRAL_TOKEN_USERNAME: SECRET_CENTRAL_TOKEN_USERNAME
          CENTRAL_TOKEN_PASSWORD: SECRET_CENTRAL_TOKEN_PASSWORD
```

Đây là cấu trúc minh họa; job thực tế còn phải cấu hình bước import private key/passphrase và Maven GPG Plugin theo chính sách ký của dự án. `setup-java` tạo cấu hình Maven server để plugin Central đọc credential. Các giá trị secret phải được ánh xạ từ secret manager của CI; không đặt giá trị thật trong workflow hoặc log. Không cấp secret cho job chạy từ pull request không tin cậy.

Với quy trình cần review thủ công, đặt `autoPublish=false` và `waitUntil=validated`. Pipeline kết thúc sau validation; người được giao trách nhiệm review và bấm Publish trong Portal. Với quy trình tự động, đặt `autoPublish=true` và `waitUntil=published`; job chỉ báo thành công sau khi Portal xác nhận deployment đã công khai.

### 12.1. Những điều kiện nên có trước autoPublish

- Tag release được bảo vệ và không thể thay đổi tùy tiện.
- CI chạy đúng commit đã được review.
- Unit/integration tests, kiểm tra dependency và license đều đạt.
- POM, GAV, namespace, sources/Javadoc, chữ ký và checksum được xác minh.
- Portal token có quyền đúng namespace và được lưu trong secret manager.
- Có deployment ID, commit SHA và log để truy vết.
- Pipeline kiểm tra trạng thái published và cảnh báo nếu upload, validation hoặc publish thất bại.
- Có quy trình phát hành version mới nếu phát hiện lỗi sau publish.

Không nên để một build trên nhánh bất kỳ có quyền công khai artifact. Quyền đọc secret, trigger release và cổng phê duyệt phải tương ứng với mức độ tin cậy của pipeline.

## 13. Bài thực hành: hai chế độ phát hành cùng một thư viện

**Bối cảnh:** Nhóm phát hành `com.acme.platform:telemetry-core:1.4.0`. POM, JAR, sources/Javadoc và chữ ký đã được chuẩn bị.

### Phần A — Upload để thẩm định

1. Cấu hình `autoPublish=false` và `waitUntil=validated`.
2. Chạy `mvn clean deploy`.
3. Ghi lại deployment ID và trạng thái cuối của Maven.
4. Mở Portal, xác nhận deployment ở `VALIDATED`.
5. Kiểm tra GAV, tên file và validation results.
6. Chưa bấm Publish; mô tả ai có quyền phê duyệt và bằng chứng họ cần xem.

### Phần B — Tự động công khai

1. Bật `autoPublish=true` và `waitUntil=published`.
2. Chạy release từ tag được kiểm soát.
3. Ghi lại deployment ID, trạng thái Portal và kết quả Maven.
4. Xác nhận trạng thái `PUBLISHED`.
5. Tải artifact từ Maven Central và chạy consumer test.

### Câu hỏi đánh giá

1. Nếu phần A trả `BUILD SUCCESS` và `VALIDATED`, artifact đã công khai chưa? Giải thích.
2. Nếu phần B trả `BUILD SUCCESS` với `waitUntil=validated`, có thể kết luận đã publish chưa?
3. `autoPublish=true` có bỏ qua validation không?
4. Vì sao `waitUntil=published` cần đi cùng automatic publishing?
5. Nếu deployment `FAILED` ở validation, có nên bấm Publish hay không?
6. Nếu deployment `PUBLISHING` quá lâu, cần kiểm tra gì trước khi upload lại?
7. Nếu CI dùng `waitUntil=uploaded`, những lỗi nào có thể chưa được phản ánh trong exit code của job?
8. Nếu phát hiện lỗi sau `PUBLISHED`, có thể thay JAR cùng GAV/version không?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | Chưa. `VALIDATED` chỉ cho biết bundle đạt kiểm tra và đang chờ Publish thủ công. |
| 2 | Chưa thể. `waitUntil=validated` chỉ chờ đến validation; publish có thể vẫn đang diễn ra. |
| 3 | Không. Portal vẫn validation và chỉ tự publish khi validation đạt. |
| 4 | `published` là trạng thái cuối cần pipeline xác nhận; tự động publish là điều kiện để deployment đi tiếp mà không cần người dùng bấm Publish. |
| 5 | Không. Cần đọc lỗi, sửa bundle và tạo deployment mới. |
| 6 | Tra cứu deployment ID, trạng thái Portal/API, thông báo Central Status và log; không tạo deployment trùng khi chưa rõ trạng thái cũ. |
| 7 | Lỗi validation và publish có thể xảy ra sau khi upload đã thành công. |
| 8 | Không. Release trên Central là bất biến; phát hành version mới. |

## 14. Checklist chọn chế độ publish

- [ ] Đã xác định ai chịu trách nhiệm phê duyệt release.
- [ ] Nếu cần review thủ công, đặt `autoPublish=false`.
- [ ] Nếu tự động công khai, đặt `autoPublish=true` và chỉ cho phép từ pipeline/tag tin cậy.
- [ ] Đã chọn `waitUntil` đúng với điều pipeline cần chứng minh.
- [ ] Không coi upload hoặc validation thành công là publish thành công.
- [ ] Ghi nhận deployment ID và GAV trong log release.
- [ ] Có quy trình xử lý `FAILED` và không upload lại khi deployment cũ chưa được kiểm tra.
- [ ] Kiểm chứng artifact sau `PUBLISHED` bằng URL repository và consumer độc lập.
- [ ] Có quy trình phát hành version mới khi cần sửa artifact đã công khai.

## 15. Tài liệu tham khảo chính thức

- [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình Central Publishing Maven Plugin, autoPublish, waitUntil, skipUpload, skipPublishing và các mặc định.
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): publishingType, deployment ID, các trạng thái deployment, publish và drop.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): tải bundle lên Portal bằng giao diện.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): điều kiện POM, metadata, sources/Javadoc, checksum và chữ ký.
- [Sonatype — Component Immutability](https://central.sonatype.org/publish/requirements/immutability/): quy tắc không sửa hoặc xóa component đã công khai.
- [Sonatype — Maven plugin release notes](https://central.sonatype.org/publish/publish-portal-maven/): thay đổi phiên bản plugin và các tùy chọn mới.

Các ví dụ GAV, deployment name và secret variables trong bài là giả định. Khi phát hành thật, ghim phiên bản plugin đã kiểm thử, dùng đúng namespace/tài khoản được cấp quyền và đối chiếu tài liệu Sonatype trước khi bật autoPublish trong pipeline.
