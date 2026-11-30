# Gộp nhiều thành phần liên quan vào một lần triển khai khi phù hợp

Một dự án JVM nhiều module có thể tạo ra nhiều artifact: API, implementation, adapter, BOM và parent POM. Nếu các thành phần này cùng thuộc một đợt phát hành và cần được kiểm tra như một nhóm, nhà phát hành có thể **đóng gói chúng vào cùng một deployment trên Central Publisher Portal**. Một deployment có thể chứa nhiều component với các tọa độ GAV khác nhau; mỗi component vẫn có POM, artifact và các file đi kèm theo Maven Repository Layout.

Gộp deployment giúp quản lý một lần upload, một lượt validation và một quyết định publish cho một nhóm component có quan hệ phát hành rõ ràng. Việc gộp chỉ phù hợp khi các thành phần đã sẵn sàng cùng nhau, có quyền xuất bản hợp lệ và đã được kiểm tra như một tập hợp. Module kiểm thử, demo hoặc thành phần chưa được phê duyệt cần được loại khỏi bundle.

Bài học thuộc chương **Gói triển khai** của quy trình phân phối thư viện JVM lên Maven Central. Nội dung hướng dẫn chọn nhóm component, đóng bundle, cấu hình multi-module Maven, upload thủ công và kiểm tra trạng thái deployment.

Sau bài học, bạn có thể:

- Phân biệt artifact, component, deployment và deployment bundle.
- Xác định khi nào nên gộp nhiều GAV vào một deployment và khi nào nên tách thành các đợt phát hành.
- Đọc cấu trúc Maven Repository Layout khi một archive chứa nhiều component.
- Cấu hình Central Publishing Maven Plugin cho build multi-module và chọn module cần publish.
- Kiểm tra bundle trước upload, theo dõi validation và xử lý module đã được phát hành.
- Thiết kế quy trình CI/CD có thể tái lập và tránh phát hành nhầm thành phần nội bộ.

## 1. Phân biệt component, bundle và deployment

Các thuật ngữ gần nhau nhưng mô tả những lớp khác nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Artifact** | Một file được phát hành, như JAR hoặc POM | `json-core-1.4.0.jar` |
| **Component** | Một sản phẩm Maven được định danh bằng GAV và các file đi kèm | `com.acme.codec:json-core:1.4.0` |
| **Deployment bundle** | Archive chứa một hoặc nhiều component cùng metadata, checksum và chữ ký | `codec-release-1.4.0.zip` |
| **Deployment** | Một lần gửi bundle lên Central Publisher Portal để validation và publish | Deployment có tên `codec-release-1.4.0` |

Ví dụ, một thư viện có ba module:

- `com.acme.codec:codec-api:1.4.0`
- `com.acme.codec:codec-core:1.4.0`
- `com.acme.codec:codec-jackson:1.4.0`

Ba GAV này có thể nằm trong **một bundle** và được gửi bằng **một deployment**. Bên trong bundle, mỗi GAV có thư mục riêng theo Maven Repository Layout. Sau khi deployment được validation thành công, người phát hành thực hiện publish theo chế độ đã cấu hình.

Central Publisher Portal hỗ trợ archive chứa nhiều component. Với giao diện upload thủ công, mỗi publishing request nhận một archive; archive có thể chứa nhiều component. Tài liệu Sonatype hiện nêu các định dạng phổ biến như ZIP và TAR.GZ, giới hạn kích thước archive là **1 GB**. [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/).

## 2. Khi nào nên gộp nhiều component?

Gộp thành phần khi chúng có quan hệ phát hành và cần được người tiêu thụ nhận cùng một đợt. Ví dụ:

- API và implementation luôn thay đổi cùng nhau.
- Core library và adapter cần cùng một bộ version đã kiểm thử.
- BOM quản lý phiên bản của các module được phát hành trong cùng release train.
- Một nhóm module cùng được tạo từ một tag/revision và cùng vượt qua một bộ kiểm thử tích hợp.
- Parent POM và các module con có quan hệ kế thừa, và parent POM đó là thành phần cần được consumer tải về.

Bảng quyết định:

| Tình huống | Cách phát hành phù hợp | Lý do |
| --- | --- | --- |
| API, core và adapter cùng version, cùng kiểm thử và được release cùng lúc | Gộp một deployment | Consumer nhận một nhóm phiên bản đồng bộ |
| BOM quản lý chính các module trong cùng đợt | Gộp BOM và các module liên quan | Một deployment chứa đầy đủ bộ component dự kiến |
| Các thư viện có lịch phát hành và người duy trì độc lập | Tách deployment | Một thay đổi không cần chờ hoặc kéo theo release khác |
| Một module chỉ dùng để test, demo hoặc build nội bộ | Loại khỏi bundle | Không tạo artifact công khai không có giá trị tiêu thụ |
| Một component đã phát hành version hiện tại, component khác cần version mới | Chỉ đưa component mới vào bundle | Tránh gửi lại GAV đã tồn tại |
| Các module có trạng thái kiểm thử hoặc phê duyệt khác nhau | Tách theo đợt đã sẵn sàng | Không buộc thành phần chưa sẵn sàng đi cùng release |

**Mức độ liên quan quan trọng hơn số lượng module.** Không nên gom các thư viện không liên quan chỉ để giảm số lần upload. Việc gộp khiến chúng cùng đi qua một vòng validation và cùng chờ quyết định publish; hãy chọn nhóm mà nhóm phát triển có thể chịu trách nhiệm như một đơn vị release.

Một deployment có thể chứa các version khác nhau nếu chính sách dự án yêu cầu. Central định danh từng component bằng GAV; Portal không yêu cầu mọi component trong archive phải có cùng version. Tuy nhiên, với một release train, dùng cùng version hoặc một quy tắc version rõ ràng giúp người tiêu thụ hiểu được bộ thành phần tương thích.

## 3. Ví dụ một bộ thư viện nhiều module

Giả sử dự án `json-codec` có cấu trúc:

~~~text
json-codec/
├── pom.xml
├── codec-api/
│   └── pom.xml
├── codec-core/
│   └── pom.xml
├── codec-jackson/
│   └── pom.xml
├── codec-bom/
│   └── pom.xml
├── codec-test-fixtures/
│   └── pom.xml
└── integration-tests/
    └── pom.xml
~~~

Các module có thể được phân loại như sau:

| Module | Có thể phát hành? | Vai trò |
| --- | --- | --- |
| `codec-api` | Có | API mà consumer compile và import |
| `codec-core` | Có | Implementation chính, phụ thuộc API |
| `codec-jackson` | Có | Adapter tích hợp Jackson, consumer lựa chọn khi cần |
| `codec-bom` | Có | BOM quản lý version cho các module public |
| `codec-test-fixtures` | Thường không | Fixture phục vụ test, không phải dependency runtime thông thường |
| `integration-tests` | Không | Kịch bản test, dữ liệu và cấu hình kiểm thử |

Nếu BOM được phát hành, POM của BOM có thể quản lý version của API, core và adapter. Consumer import BOM rồi khai báo module cần dùng. Việc đưa BOM và các module vào cùng deployment giúp kiểm tra một bộ release nhất quán trước khi công bố.

Parent/aggregator POM cần được đánh giá riêng:

- **Aggregator POM** liệt kê `<modules>` để Maven chạy reactor. Nó không nhất thiết là parent POM mà consumer cần tải.
- **Parent POM** được các POM con kế thừa. Nếu POM đã phát hành của module con tham chiếu parent đó, parent phải có thể được consumer phân giải.
- Nếu root POM chỉ dùng để điều phối build và không phải dependency của consumer, có thể loại nó khỏi bundle.
- Nếu parent POM là một component public, hãy phát hành đúng GAV và bảo đảm child POM tham chiếu đúng version.

Không suy ra rằng cứ có file `pom.xml` ở root thì phải publish nó. Hãy xem POM cuối cùng của từng module và nhu cầu thực tế của consumer.

## 4. Một bundle chứa nhiều GAV theo Maven Repository Layout

Archive upload lên Central phải tuân theo Maven Repository Layout. Đường dẫn thư mục được tạo từ GAV:

1. Chuyển dấu chấm trong `groupId` thành dấu `/`.
2. Thêm `artifactId`.
3. Thêm `version`.
4. Đặt POM, artifact và các file đi kèm vào thư mục version tương ứng.

Ví dụ bundle gồm API, core, adapter và BOM:

~~~text
codec-release-1.4.0.zip
├── com/
│   └── acme/
│       └── codec/
│           ├── codec-api/
│           │   └── 1.4.0/
│           │       ├── codec-api-1.4.0.pom
│           │       ├── codec-api-1.4.0.pom.asc
│           │       ├── codec-api-1.4.0.jar
│           │       ├── codec-api-1.4.0.jar.asc
│           │       ├── codec-api-1.4.0-sources.jar
│           │       ├── codec-api-1.4.0-sources.jar.asc
│           │       └── codec-api-1.4.0-javadoc.jar
│           ├── codec-core/
│           │   └── 1.4.0/
│           │       ├── codec-core-1.4.0.pom
│           │       ├── codec-core-1.4.0.pom.asc
│           │       ├── codec-core-1.4.0.jar
│           │       └── codec-core-1.4.0.jar.asc
│           ├── codec-jackson/
│           │   └── 1.4.0/
│           │       ├── codec-jackson-1.4.0.pom
│           │       ├── codec-jackson-1.4.0.pom.asc
│           │       └── codec-jackson-1.4.0.jar
│           └── codec-bom/
│               └── 1.4.0/
│                   ├── codec-bom-1.4.0.pom
│                   └── codec-bom-1.4.0.pom.asc
~~~

Đây là sơ đồ rút gọn để minh họa vị trí nhiều GAV. Bundle thực tế còn phải có các file source/Javadoc theo yêu cầu áp dụng, checksum và chữ ký tương ứng cho file được triển khai. BOM có packaging `pom`, nên không có JAR chính như library JAR.

**Thư mục GAV là phần gốc của archive.** Khi giải nén, cần thấy ngay `com/`, `org/` hoặc groupId tương ứng ở root. Tránh tạo thêm một lớp thư mục bao ngoài như `codec-release-1.4.0/com/...`, vì điều đó làm sai repository layout mà Portal mong đợi.

Mỗi component phải có POM đúng GAV và metadata hợp lệ. Nếu một component phụ thuộc component khác trong cùng bộ, kiểm tra dependency version trong POM của nó để consumer phân giải đúng bộ thư viện.

## 5. Gộp multi-module Maven bằng Central Publishing Maven Plugin

Central Publishing Maven Plugin hỗ trợ tạo bundle từ các artifact của build Maven và upload bundle đó lên Central Publisher Portal. Với dự án multi-module, hãy chạy release từ aggregator/root POM để Maven thực hiện reactor build và plugin thu thập các module được cấu hình phát hành.

Cấu hình plugin trong POM dùng chung:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <deploymentName>codec-release-1.4.0</deploymentName>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`publishingServerId` trỏ tới server credentials trong Maven `settings.xml`. `deploymentName` là tên hiển thị trong danh sách Deployments của Portal; nó giúp nhận diện đợt phát hành và **không thay thế GAV**. Với `autoPublish=false`, deployment được upload và validation, sau đó người phát hành có thể xem kết quả và chủ động bấm Publish trên Portal.

Chạy từ thư mục gốc dự án:

~~~bash
mvn deploy
~~~

Plugin staging các component của build, tạo checksums và gom nội dung thành `central-bundle.zip` trước khi upload. Mặc định plugin đợi deployment được validation; kết quả có thể là deployment đã validated nhưng vẫn cần thao tác Publish thủ công. [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### Cần chọn module nào được publish?

Không phải mọi module trong Maven reactor đều cần lên Central. Có ba cơ chế cần phân biệt:

| Cấu hình | Tác dụng | Khi sử dụng |
| --- | --- | --- |
| `skipPublishing` | Bỏ artifact của module khỏi bước staging/bundle | Module nội bộ, test hoặc module không được phát hành |
| `excludeArtifacts` | Loại component theo `artifactId` khỏi bundle | Có danh sách module cụ thể cần loại trong cấu hình release |
| `ignorePublishedComponents` | Bỏ qua component đã từng được publish khi tạo bundle | Multi-module chỉ phát hành module mới hoặc được cập nhật |

Ví dụ loại module test fixture bằng `excludeArtifacts`:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <excludeArtifacts>
        <excludeArtifact>codec-test-fixtures</excludeArtifact>
        <excludeArtifact>integration-tests</excludeArtifact>
    </excludeArtifacts>
</configuration>
~~~

`excludeArtifacts` lọc theo `artifactId`. Nếu dự án có các component ở nhiều groupId nhưng trùng artifactId, hãy xem xét phạm vi ảnh hưởng của bộ lọc trước khi dùng.

Với `skipPublishing`, có thể đặt cấu hình cho module không phát hành:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <configuration>
        <skipPublishing>true</skipPublishing>
    </configuration>
</plugin>
~~~

Cấu hình này loại artifact của module khỏi staging. Từ phiên bản plugin 0.9.0, `skipPublishing` được áp dụng độc lập cho từng module trong multi-module build. Nó không tạo bundle cho module bị skip.

### Module đã được phát hành ở version hiện tại

Mặc định `ignorePublishedComponents` là `false`. Nếu bundle chứa component đã được publish trước đó, gửi lại cùng component có thể làm deployment thất bại vì Central không cho cập nhật GAV đã phát hành.

Với build nhiều module, plugin có thể bỏ qua component đã được publish khi `ignorePublishedComponents` bật:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <ignorePublishedComponents>true</ignorePublishedComponents>
</configuration>
~~~

Ví dụ: parent, `codec-api` và `codec-core` đã phát hành version `1.4.0`; sau đó chỉ `codec-jackson` cần phát hành version `1.4.1`. Khi cấu hình phù hợp, plugin có thể bỏ các component đã phát hành trước đó khỏi bundle và chỉ gửi component mới/cập nhật.

Cần kiểm tra kỹ kết quả staging để bảo đảm các component bị bỏ qua thật sự đã có trên Central và POM của component mới tham chiếu version phù hợp. Tùy chọn này **không cho phép sửa nội dung của một GAV đã phát hành**. Nếu cần thay đổi component đó, hãy tạo version mới.

### Chỉ tạo bundle, chưa upload

Trong một số trường hợp, nhóm muốn review archive hoặc upload thủ công qua giao diện Portal. Dùng `skipUpload`:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <skipUpload>true</skipUpload>
</configuration>
~~~

Plugin vẫn staging và tạo bundle, sau đó dừng trước bước upload. Bundle mặc định nằm tại:

~~~text
target/central-publishing/central-bundle.zip
~~~

`skipUpload` khác `skipPublishing`:

- `skipUpload=true`: vẫn tạo bundle bình thường nhưng không gửi bundle lên Portal.
- `skipPublishing=true`: loại artifact của module khỏi bundle; không tạo bundle cho module bị skip.

Hai tùy chọn cũng không thay thế `excludeArtifacts` hoặc `ignorePublishedComponents`. Đọc kỹ kết quả build để biết chính xác component nào được đưa vào archive.

## 6. Upload bundle thủ công lên Central Publisher Portal

Nếu build tool tự tạo bundle hoặc nhóm tự lắp archive, có thể upload qua giao diện Central Publisher Portal.

Quy trình:

1. Đảm bảo tài khoản có ít nhất một namespace đã xác minh và có quyền publish các groupId trong bundle.
2. Tạo archive ZIP hoặc TAR.GZ theo Maven Repository Layout.
3. Giải nén thử archive ở một thư mục sạch; kiểm tra cấu trúc và danh sách file.
4. Xác nhận archive không vượt giới hạn 1 GB.
5. Mở Central Publisher Portal, vào khu vực Publish Component.
6. Đặt `Deployment Name` có ý nghĩa, ví dụ `codec-release-1.4.0`; có thể thêm mô tả đợt phát hành.
7. Chọn archive và bắt đầu upload.
8. Theo dõi deployment trong trang Deployments và đọc Validation Results.
9. Khi validation thành công, Publish theo quy trình phê duyệt của nhóm.

Một publishing request thủ công nhận một archive; archive có thể chứa nhiều component. Tài liệu Sonatype nêu các định dạng phổ biến ZIP và TAR.GZ, đồng thời giới hạn archive 1 GB. Nếu archive lỗi, trước hết kiểm tra kích thước và khả năng giải nén cục bộ.

### Kiểm tra archive trước khi upload

Có thể dùng công cụ ZIP của hệ điều hành hoặc lệnh sau để xem danh sách file:

~~~bash
unzip -l codec-release-1.4.0.zip
~~~

Giải nén vào thư mục tạm:

~~~bash
mkdir bundle-check
unzip codec-release-1.4.0.zip -d bundle-check
~~~

Sau đó kiểm tra root của thư mục giải nén, từng đường dẫn groupId/artifactId/version, POM, JAR, sources/Javadoc, checksum và chữ ký. Không để file build tạm, log, cache, file cấu hình CI hoặc secret trong archive.

Nếu dùng TAR.GZ:

~~~bash
tar -tzf codec-release-1.4.0.tar.gz
~~~

Không thêm thư mục workspace hoặc thư mục build bên ngoài Maven layout vào archive.

## 7. Validation và trạng thái deployment

Sau khi upload, Central Publisher Portal tạo deployment và thực hiện validation. Các trạng thái trong Publisher API gồm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Deployment đã upload và đang chờ validation |
| `VALIDATING` | Portal đang kiểm tra bundle |
| `VALIDATED` | Bundle đạt validation, chờ người dùng publish nếu là user-managed |
| `PUBLISHING` | Deployment đang được đồng bộ lên Maven Central |
| `PUBLISHED` | Các component trong deployment đã được công bố thành công |
| `FAILED` | Deployment gặp lỗi; thông tin chi tiết nằm trong kết quả lỗi |

Với deployment user-managed, `VALIDATED` chưa có nghĩa artifact đã xuất hiện trên Maven Central. Cần thao tác Publish hoặc cấu hình tự động publish phù hợp. Nếu dùng Maven plugin:

- `autoPublish=false` là mặc định, cho phép review trước khi publish.
- `autoPublish=true` yêu cầu Portal tự publish sau khi validation thành công.
- `waitUntil=validated` đợi đến khi validation hoàn tất.
- `waitUntil=published` đợi đến khi deployment đã được publish; tùy chọn này cần `autoPublish=true`.

Ví dụ CI tự động publish và đợi hoàn tất:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>codec-release-1.4.0</deploymentName>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

Với release quan trọng, nhóm có thể giữ chế độ manual để review deployment trước khi publish. Với pipeline đã có kiểm soát tự động và test đầy đủ, `autoPublish` giúp giảm thao tác thủ công. Quyết định cần phù hợp với quy trình phê duyệt release của tổ chức.

Nếu validation thất bại, mở Validation Results, xác định component và file gây lỗi, sửa cấu hình/build, tạo bundle mới và gửi deployment mới. Không giả định có thể chỉnh sửa trực tiếp file trong deployment đã gửi.

## 8. Không gửi lại GAV đã được publish

Maven Central giữ nguyên component sau khi phát hành. Khi một GAV đã được publish, không thể thay đổi hoặc xóa nội dung của nó. Nếu gửi lại cùng tọa độ với file khác, deployment có thể bị từ chối hoặc không đạt validation.

Ví dụ:

~~~text
Đã phát hành:
com.acme.codec:codec-core:1.4.0

Không dùng lại GAV 1.4.0 để sửa JAR.

Phát hành bản sửa:
com.acme.codec:codec-core:1.4.1
~~~

Khi gộp nhiều component, hãy lập danh sách GAV trước khi tạo bundle và đối chiếu với các release đã công bố. Nếu chỉ một module cần cập nhật, chỉ đưa module đó vào deployment hoặc dùng `ignorePublishedComponents` sau khi xác nhận hành vi staging. Đừng tăng version một cách máy móc cho mọi module nếu chính sách versioning cho phép module độc lập.

Nếu các component có dependency qua lại, kiểm tra POM để bảo đảm version dependency trỏ đến GAV thực sự tồn tại và tương thích. BOM phải quản lý đúng version mà nhóm dự định công bố.

## 9. Kiểm soát số lượng file và kích thước bundle

Gộp nhiều component vào một deployment không làm giảm số lượng file được phát hành. Mỗi POM, JAR, sources, Javadoc, chữ ký và checksum vẫn được tính vào lượng file của tổ chức. Archive lớn hơn cũng làm tăng kích thước release và thời gian upload.

Sonatype khuyến nghị:

- Chỉ phát hành artifact thực sự cần cho consumer.
- Review classifier và loại bỏ file trùng nội dung.
- Không publish archive hoặc tài liệu lớn nếu không có nhu cầu.
- Gộp các thay đổi nhỏ thành một release khi phù hợp với chu kỳ phát triển.
- Kiểm tra build output trước khi publish để hiểu chính xác file nào được gửi.

Vì vậy, hãy xem bundle như cách tổ chức một đợt phát hành liên quan; không coi nó là cách bỏ qua giới hạn file count hoặc release size. Có thể theo dõi mức sử dụng của tổ chức trong Usage Center của Central Portal. [Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/).

## 10. Quy trình release nhiều module trong CI/CD

Một pipeline phù hợp có thể gồm các giai đoạn:

~~~mermaid
flowchart TD
    A["Chọn nhóm module và chốt release version"] --> B["Build Maven reactor"]
    B --> C["Unit tests và integration tests"]
    C --> D["Tạo POM, JAR, sources, Javadoc"]
    D --> E["Ký artifact và tạo checksum"]
    E --> F["Stage các component vào Maven layout"]
    F --> G["Kiểm tra bundle: GAV, file, kích thước"]
    G --> H["Upload một deployment lên Portal"]
    H --> I["Theo dõi validation"]
    I --> J{"Validation đạt?"}
    J -->|Không| K["Đọc lỗi, sửa build và tạo deployment mới"]
    K --> B
    J -->|Có| L["Review và Publish hoặc autoPublish"]
    L --> M["Kiểm tra GAV công khai và consumer smoke test"]
~~~

Một số điểm cần lưu trong CI:

1. **Chốt danh sách component:** xác định module nào public, module nào skip/exclude và lý do.
2. **Chốt phiên bản:** ghi lại GAV của từng component trong manifest release hoặc log pipeline.
3. **Build từ một source revision:** tạo các module trong cùng release train từ tag/commit đã chọn.
4. **Kiểm thử tích hợp:** chạy test liên module trước khi đóng bundle.
5. **Kiểm tra artifact staging:** lưu lại danh sách file và checksum để review.
6. **Upload có kiểm soát:** chỉ cấp Central user token và GPG key cho job release đáng tin cậy.
7. **Theo dõi deployment:** lưu deployment ID, tên deployment, trạng thái validation/published và thời điểm.
8. **Kiểm chứng consumer:** sau publish, tạo build thử dùng GAV công khai từ Maven Central để xác nhận dependency resolution và API.

Nếu pipeline chỉ cần tạo bundle để chờ người review, dùng `skipUpload=true` và lưu archive như build artifact nội bộ. Khi reviewer chấp thuận, upload archive đã được kiểm tra qua Portal. Nếu pipeline upload tự động, cấu hình `autoPublish` chỉ sau khi đã xác lập các cổng kiểm thử và phê duyệt phù hợp.

## 11. Bài thực hành: gom API, core và BOM

Tạo dự án Maven multi-module giả định:

~~~text
codec-suite/
├── pom.xml
├── codec-api/
│   └── pom.xml
├── codec-core/
│   └── pom.xml
├── codec-bom/
│   └── pom.xml
└── integration-tests/
    └── pom.xml
~~~

Các component dự kiến:

~~~text
com.acme.codec:codec-api:1.4.0
com.acme.codec:codec-core:1.4.0
com.acme.codec:codec-bom:1.4.0
~~~

`integration-tests` chỉ dùng để test và không publish.

Thực hành:

1. Cấu hình aggregator POM và khai báo bốn module.
2. Cấu hình Central Publishing Maven Plugin ở nơi phù hợp trong dự án.
3. Loại `integration-tests` khỏi publication bằng `skipPublishing` hoặc `excludeArtifacts`.
4. Build và chạy test từ root.
5. Chạy `mvn deploy` trên môi trường kiểm thử đã cấu hình credentials; nếu chưa muốn upload, bật `skipUpload=true`.
6. Mở `central-bundle.zip`, kiểm tra có đúng ba GAV dự kiến và không có integration test.
7. Kiểm tra mỗi component có POM và các file cần thiết; BOM packaging `pom` không cần JAR chính.
8. Nếu `codec-api` và `codec-core` đã phát hành cùng version, thử cấu hình `ignorePublishedComponents=true` và xác nhận chúng được loại khỏi bundle khi chỉ phát hành BOM version mới.
9. Sau khi có deployment thử nghiệm, xem validation results; không publish nếu danh sách component hoặc metadata không đúng.
10. Trong consumer project, import BOM và khai báo dependency API/core theo version được BOM quản lý; chạy compile/test sau khi các component đã công bố.

Câu hỏi tự kiểm tra:

- Vì sao ba GAV có thể nằm trong cùng một ZIP mà vẫn là ba component độc lập?
- Khi nào nên dùng `skipPublishing`, `excludeArtifacts` và `ignorePublishedComponents`?
- Vì sao `skipUpload` không có nghĩa module đã bị loại khỏi bundle?
- Vì sao root aggregator POM có thể không cần publish, trong khi parent POM mà consumer kế thừa lại cần được phát hành?
- Nếu deployment ở trạng thái `VALIDATED`, cần bước nào trước khi người dùng có thể tải artifact từ Central?
- Nếu một component đã phát hành version `1.4.0` có lỗi, vì sao không thể upload lại JAR mới với cùng GAV?

## 12. Checklist trước khi gộp deployment

- [ ] Các component trong deployment có quan hệ phát hành hoặc dependency rõ ràng.
- [ ] Tất cả groupId thuộc namespace mà tài khoản có quyền publish.
- [ ] Danh sách GAV và version đã được chốt; không chứa GAV đã publish cần gửi lại.
- [ ] Parent POM, BOM và dependency được khai báo đúng version.
- [ ] Module test, sample, demo và build-only đã được loại khỏi bundle nếu không dành cho consumer.
- [ ] Mỗi component có POM hợp lệ và metadata cần thiết.
- [ ] Các artifact chính, source/Javadoc, checksum và chữ ký đã được tạo theo yêu cầu hiện hành.
- [ ] Bundle tuân theo Maven Repository Layout và không có thư mục bao ngoài sai cấu trúc.
- [ ] Archive giải nén được và không vượt giới hạn 1 GB khi upload thủ công.
- [ ] Đã kiểm tra skipPublishing, excludeArtifacts, ignorePublishedComponents và skipUpload theo đúng mục đích.
- [ ] deploymentName giúp nhận diện đợt phát hành.
- [ ] Có lựa chọn rõ ràng giữa manual publish và autoPublish.
- [ ] Đã lưu deployment ID và kết quả validation.
- [ ] Có consumer smoke test sau khi publish.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): archive, Maven Repository Layout, nhiều component trong một bundle và giới hạn upload 1 GB.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): tạo bundle từ Maven build, cấu hình multi-module, skipPublishing, skipUpload, excludeArtifacts, ignorePublishedComponents, autoPublish và waitUntil.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): kiểm soát file count, kích thước và tần suất release.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): trạng thái deployment và cách theo dõi validation/publish.
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): POM, artifact chính, source/Javadoc, checksum và chữ ký.
- [Sonatype Central — Can I change, modify, delete, remove, or update a component?](https://central.sonatype.org/faq/can-i-change-a-component/): chính sách bất biến sau khi component được publish.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repository/layout.html): cách ánh xạ GAV vào cấu trúc thư mục repository.

