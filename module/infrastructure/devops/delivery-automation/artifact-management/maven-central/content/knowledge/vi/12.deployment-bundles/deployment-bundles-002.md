# Tổ chức đường dẫn trong gói theo Maven Repository Layout

Khi chuẩn bị phát hành thư viện JVM lên Maven Central, nhóm không chỉ tạo JAR và POM mà còn phải tổ chức chúng theo một cấu trúc đường dẫn mà Maven và các công cụ tương thích có thể hiểu. Cấu trúc chuẩn này gọi là **Maven Repository Layout**. Nó ánh xạ tọa độ artifact thành thư mục và tên tệp, nhờ đó công cụ có thể tìm đúng POM, JAR, classifier, chữ ký và metadata trong repository.

Một gói triển khai có nhiều module hoặc nhiều loại artifact cần giữ nguyên cấu trúc này. Nếu gom mọi tệp vào một thư mục phẳng, đổi tên tùy ý hoặc bỏ metadata cần thiết, repository client có thể không tìm được artifact dù tệp vẫn nằm trong gói. Bài này trình bày quy tắc ánh xạ GAV thành đường dẫn, cách bố trí release và snapshot, cách tổ chức các tệp bổ sung và cách kiểm tra gói trước khi phát hành.

## 1. Maven Repository Layout là gì?

Maven Repository Layout là quy ước đặt thư mục và tên tệp trong Maven repository. Với một artifact thông thường, đường dẫn được tạo từ:

1. Group ID, chuyển dấu chấm thành dấu gạch chéo để tạo các cấp thư mục.
2. Artifact ID, tạo thư mục module.
3. Version, tạo thư mục phiên bản.
4. Tên tệp, gồm artifact ID, version, classifier (nếu có) và extension.

Quy tắc tổng quát:

~~~text
<repository-root>/
  <groupId-as-path>/
    <artifactId>/
      <version>/
        <artifactId>-<version>[-<classifier>].<extension>
~~~

Ví dụ GAV:

~~~text
org.example.tools:date-kit:1.2.0
~~~

Đường dẫn artifact chính:

~~~text
org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar
~~~

Đường dẫn POM:

~~~text
org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom
~~~

Tên miền và tọa độ trên chỉ là ví dụ minh họa. Điểm quan trọng là mỗi thành phần GAV có vị trí xác định; Maven dùng vị trí và metadata để tìm artifact mà dependency yêu cầu.

## 2. Chuyển GAV thành đường dẫn

### 2.1. Group ID thành các thư mục

Group ID thường được đặt theo tên miền đảo ngược, ví dụ:

| Group ID | Đường dẫn group |
| --- | --- |
| org.example | org/example |
| com.acme.platform | com/acme/platform |
| io.github.devname | io/github/devname |

Mỗi dấu chấm trong group ID trở thành một dấu gạch chéo. Không giữ nguyên dấu chấm trong phần đường dẫn group. Các phần khác của tọa độ không được biến đổi theo quy tắc này.

### 2.2. Artifact ID và version

Sau thư mục group là thư mục artifact ID, tiếp theo là thư mục version. Ví dụ:

~~~text
com/acme/platform/date-kit/1.2.0/
~~~

Không gộp artifact ID và version thành một thư mục như date-kit-1.2.0. Version phải là một cấp riêng để repository client có thể liệt kê hoặc tra cứu các bản phát hành của cùng module.

### 2.3. Tên tệp artifact

Tên tệp theo quy ước:

~~~text
<artifactId>-<version>[-<classifier>].<extension>
~~~

Classifier là phần tùy chọn, dùng để phân biệt biến thể của cùng module/version. Extension phản ánh định dạng tệp thực tế.

Với date-kit phiên bản 1.2.0:

| Biến thể | Tên tệp |
| --- | --- |
| JAR chính | date-kit-1.2.0.jar |
| POM | date-kit-1.2.0.pom |
| Source JAR | date-kit-1.2.0-sources.jar |
| Javadoc JAR | date-kit-1.2.0-javadoc.jar |
| Test JAR có classifier tests | date-kit-1.2.0-tests.jar |

Không phải module nào cũng có đủ các biến thể trên. Gói chỉ nên chứa artifact thực sự được tạo và khai báo trong publication.

## 3. Classifier và extension: hai khái niệm khác nhau

Classifier phân biệt các biến thể của một artifact; extension cho biết định dạng tệp được lưu. Ví dụ sources là classifier, còn jar là extension. Cặp này tạo ra tên tệp date-kit-1.2.0-sources.jar.

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| GAV | org.example.tools:date-kit:1.2.0 | Định danh module và phiên bản |
| Classifier | sources, javadoc, tests | Phân biệt biến thể của cùng GAV |
| Extension | jar, pom, zip | Định dạng tệp |

Trong Maven dependency, type là loại artifact được yêu cầu và được Maven ánh xạ sang extension/classifier thông qua artifact handler. Vì vậy, không nên mặc định type luôn giống extension trong mọi trường hợp. Ví dụ test-jar thường được ánh xạ thành JAR với classifier tests.

Ví dụ đường dẫn:

~~~text
org/example/tools/date-kit/1.2.0/
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
├── date-kit-1.2.0-javadoc.jar
└── date-kit-1.2.0-tests.jar
~~~

Các biến thể có cùng group, artifact và version nên nằm trong cùng thư mục version. Không tạo thư mục riêng tên sources hoặc javadoc nếu đang tuân theo Maven Repository Layout chuẩn.

## 4. Tổ chức một release bundle hoàn chỉnh

Một release thông thường của thư viện Java có thể gồm POM, JAR chính, source JAR, Javadoc JAR, chữ ký và checksum. Ví dụ cây thư mục trong repository:

~~~text
repository/
└── org/
    └── example/
        └── tools/
            └── date-kit/
                ├── maven-metadata.xml
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.pom.asc
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0.jar.asc
                    ├── date-kit-1.2.0-sources.jar
                    ├── date-kit-1.2.0-sources.jar.asc
                    ├── date-kit-1.2.0-javadoc.jar
                    └── date-kit-1.2.0-javadoc.jar.asc
~~~

Đây là ví dụ rút gọn. Repository có thể lưu thêm checksum như .sha256 hoặc metadata khác tùy cơ chế xuất bản và dịch vụ. Tệp chữ ký tách rời thường giữ nguyên tên artifact rồi nối thêm .asc; ví dụ date-kit-1.2.0.jar.asc.

### Vai trò của từng tệp

- **POM:** mô tả GAV, packaging, metadata dự án và các dependency; đây là thông tin quan trọng để Maven/Gradle hiểu module.
- **JAR chính:** chứa bytecode và tài nguyên runtime của thư viện.
- **Sources JAR:** chứa mã nguồn tương ứng với binary, thường có classifier sources.
- **Javadoc JAR:** chứa tài liệu API HTML, thường có classifier javadoc.
- **Chữ ký .asc:** cho phép người nhận xác minh nội dung artifact bằng khóa công khai.
- **Checksum:** hỗ trợ kiểm tra dữ liệu tải xuống có khớp giá trị hash được cung cấp hay không.
- **maven-metadata.xml:** cung cấp thông tin về các phiên bản và/hoặc snapshot trong phạm vi thư mục mà metadata đại diện.

Không phải tất cả các tệp phụ trợ đều bắt buộc có trong mọi loại module. Tuy nhiên, bộ artifact phát hành phải nhất quán với cấu hình publication và yêu cầu của quy trình Maven Central.

## 5. POM và metadata nằm ở đâu?

POM của một phiên bản nằm trong thư mục version và dùng tên artifact-version.pom. Ví dụ:

~~~text
org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom
~~~

Metadata phiên bản của module thường nằm ở cấp thư mục artifact:

~~~text
org/example/tools/date-kit/maven-metadata.xml
~~~

Tệp metadata có thể liệt kê các phiên bản release đã được công bố, cùng thông tin liên quan do repository quản lý. Nội dung ví dụ rút gọn:

~~~xml
<metadata>
    <groupId>org.example.tools</groupId>
    <artifactId>date-kit</artifactId>
    <versioning>
        <versions>
            <version>1.1.0</version>
            <version>1.2.0</version>
        </versions>
        <release>1.2.0</release>
    </versioning>
</metadata>
~~~

Đây là cấu trúc minh họa, không phải tệp metadata thực tế của một repository cụ thể. Repository quản lý metadata theo cách riêng; không nên tự tạo hoặc sửa metadata release trong một kho do Central quản lý.

POM có thể tham chiếu parent POM, BOM hoặc dependency khác. Những POM đó là artifact riêng với tọa độ và đường dẫn riêng. Việc POM của module date-kit tham chiếu một BOM không có nghĩa phải nhúng bản sao BOM vào thư mục date-kit/1.2.0; công cụ tiêu thụ sẽ giải tọa độ BOM theo repository được cấu hình.

## 6. Release và SNAPSHOT có đường dẫn khác nhau

Release version là phiên bản ổn định, ví dụ 1.2.0. Snapshot version là bản phát triển, ví dụ 1.3.0-SNAPSHOT. Hai dạng này có cách tổ chức và cập nhật metadata khác nhau.

### 6.1. Release

Với release 1.2.0, đường dẫn version giữ nguyên:

~~~text
org/example/tools/date-kit/1.2.0/
├── date-kit-1.2.0.pom
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
└── date-kit-1.2.0-javadoc.jar
~~~

Release phải bất biến: không thay nội dung artifact đã phát hành dưới cùng tọa độ. Nếu sửa lỗi, phát hành version mới, chẳng hạn 1.2.1. Tính bất biến giúp dependency được ghim theo GAV có thể tái lập và chữ ký/checksum tiếp tục có ý nghĩa.

### 6.2. SNAPSHOT

Snapshot sử dụng version cơ sở kết thúc bằng -SNAPSHOT, ví dụ 1.3.0-SNAPSHOT. Trong repository hỗ trợ snapshot, tệp thực tế có thể được lưu bằng version timestamp và build number:

~~~text
org/example/tools/date-kit/1.3.0-SNAPSHOT/
├── maven-metadata.xml
├── date-kit-1.3.0-20261130.061500-4.pom
└── date-kit-1.3.0-20261130.061500-4.jar
~~~

Tên timestamp và build number ở trên chỉ minh họa. Metadata snapshot ánh xạ version cơ sở 1.3.0-SNAPSHOT sang các tệp snapshot duy nhất đã được triển khai. Cấu hình unique snapshot giúp nhiều lần deploy không ghi đè cùng một tên tệp thực tế.

Người tiêu thụ thường khai báo version cơ sở 1.3.0-SNAPSHOT; Maven đọc metadata snapshot để xác định bản timestamp cụ thể cần tải. Vì vậy, khi đóng gói snapshot repository, không được chỉ đổi tên tệp timestamp thành -SNAPSHOT rồi bỏ metadata.

### 6.3. Không trộn snapshot với release của Maven Central

Snapshot thường được lưu ở repository snapshot riêng trong quy trình phát triển. Quy trình phát hành release lên Maven Central sử dụng version ổn định, không phải bản SNAPSHOT. Không đưa thư mục snapshot vào release bundle với kỳ vọng nó được xem là một phiên bản release.

## 7. Multi-module: mỗi module có đường dẫn riêng

Một dự án Maven multi-module có thể tạo nhiều artifact với groupId chung nhưng artifactId khác nhau:

~~~text
com/acme/platform/
├── platform-api/
│   └── 2.0.0/
│       ├── platform-api-2.0.0.pom
│       └── platform-api-2.0.0.jar
├── platform-core/
│   └── 2.0.0/
│       ├── platform-core-2.0.0.pom
│       └── platform-core-2.0.0.jar
└── platform-bom/
    └── 2.0.0/
        └── platform-bom-2.0.0.pom
~~~

Mỗi module có POM và đường dẫn riêng theo GAV của chính nó. BOM có packaging pom nên thường chỉ có POM và các tệp metadata/chữ ký liên quan, không có JAR chính.

Nếu module có classifier sources hoặc javadoc, các tệp này nằm trong thư mục version của module tương ứng. Không gom source JAR của platform-core vào thư mục platform-api chỉ vì chúng thuộc cùng một dự án.

### Parent POM và BOM

Parent POM và BOM đều là artifact dạng POM, nhưng vai trò khác nhau:

- Parent POM được khai báo trong phần parent của POM con để kế thừa cấu hình.
- BOM được import trong dependencyManagement để chia sẻ danh mục phiên bản dependency.

Mỗi POM vẫn có tọa độ riêng và được lưu theo Maven Repository Layout. POM con chỉ tham chiếu tọa độ parent/BOM; nó không yêu cầu sao chép tệp parent/BOM vào thư mục artifact con.

## 8. Tổ chức gói triển khai mà không làm hỏng layout

Khi tạo một thư mục staging hoặc bundle để chuyển tới bước upload, giữ nguyên đường dẫn tương đối tính từ repository root. Ví dụ:

~~~text
central-bundle/
└── org/
    └── example/
        └── tools/
            └── date-kit/
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0-sources.jar
                    ├── date-kit-1.2.0-javadoc.jar
                    └── các tệp chữ ký và checksum tương ứng
~~~

Thư mục central-bundle là repository root của gói ví dụ; phần org/example/... mới là đường dẫn artifact. Khi tạo archive ZIP cho một công cụ nhận bundle, cần tuân thủ đúng cấu trúc root mà công cụ đó yêu cầu. Không tự thêm một cấp thư mục thừa hoặc làm mất cấp group đầu tiên.

### Không làm phẳng các tệp

Không tổ chức bundle như sau:

~~~text
central-bundle/
├── date-kit-1.2.0.pom
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
└── date-kit-1.2.0-javadoc.jar
~~~

Cấu trúc phẳng không còn biểu diễn groupId, artifactId và version trong đường dẫn. Một số thao tác upload thủ công có thể cho phép chọn tệp riêng, nhưng repository client không thể dùng Maven Repository Layout để suy ra tọa độ từ cấu trúc này.

### Không nhúng dependency bắc cầu vào bundle phát hành thông thường

POM khai báo dependency theo tọa độ; Maven/Gradle sẽ tải dependency bắc cầu từ repository khi tiêu thụ. Release bundle của một thư viện thông thường chỉ cần chứa các artifact do publication đó phát hành. Chỉ tạo một repository mirror hoặc bundle offline có chứa dependency bắc cầu khi có yêu cầu riêng và có cách quản lý nguồn gốc, giấy phép, version cho toàn bộ tập artifact.

## 9. Kiểm tra đường dẫn và tên tệp trước khi publish

Trước khi gửi gói lên Central, nên kiểm tra tự động hoặc thủ công các điều kiện:

1. Group ID được chuyển thành đúng đường dẫn thư mục.
2. Artifact ID và version tạo thành hai cấp riêng.
3. Tên POM và JAR khớp chính xác artifactId/version.
4. Classifier được đặt trước extension và không bị bỏ sót.
5. Mọi tệp chữ ký và checksum tham chiếu đúng tệp gốc.
6. Các module trong dự án đa module có thư mục riêng.
7. BOM/parent POM không bị kỳ vọng có JAR khi packaging là pom.
8. Release và snapshot không bị trộn lẫn.
9. Không có tệp thừa, bí mật, log hoặc output build không thuộc publication.
10. Root của bundle đúng cấp để công cụ upload đọc được đường dẫn Maven chuẩn.

### Ví dụ kiểm tra bằng cây thư mục

Giả sử publication là:

~~~text
com.acme.platform:runtime-api:2.1.0
~~~

Đường dẫn POM mong đợi:

~~~text
com/acme/platform/runtime-api/2.1.0/runtime-api-2.1.0.pom
~~~

Đường dẫn JAR mong đợi:

~~~text
com/acme/platform/runtime-api/2.1.0/runtime-api-2.1.0.jar
~~~

Đường dẫn source JAR mong đợi:

~~~text
com/acme/platform/runtime-api/2.1.0/runtime-api-2.1.0-sources.jar
~~~

Nếu cây thư mục có runtime-api/2.1.0-sources/ hoặc runtime-api-2.1.0/ thay cho hai cấp riêng artifact/version, cấu trúc đang không đúng quy ước.

### Kiểm tra trực tiếp trên repository

Sau khi phát hành, có thể kiểm tra đường dẫn tương ứng trên Maven Central Repository. Với tọa độ ví dụ, base path là:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/runtime-api/2.1.0/
~~~

Kiểm tra POM, JAR chính và classifier đã phát hành. Trang tìm kiếm hoặc chỉ mục có thể cập nhật chậm hơn repository, nên phép kiểm tra URL trực tiếp hữu ích để xác nhận tệp đã khả dụng.

## 10. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Maven không tìm thấy artifact dù tệp có trong bundle | Đường dẫn groupId hoặc cấp artifact/version bị sai | Ánh xạ lại GAV thành đường dẫn chuẩn và kiểm tra repository root |
| POM không được nhận diện | Tên POM không khớp artifactId-version hoặc nằm sai thư mục | Đặt POM trong thư mục version với tên artifactId-version.pom |
| IDE không tải được source | Thiếu classifier sources hoặc tên tệp sai | Kiểm tra date-kit-version-sources.jar cùng GAV |
| Javadoc không xuất hiện | Thiếu classifier javadoc hoặc Javadoc JAR rỗng | Kiểm tra archive và đường dẫn classifier javadoc |
| Chữ ký không xác minh được | Chữ ký thuộc tệp khác, artifact bị thay đổi hoặc tên .asc sai | Xác minh từng cặp chữ ký/tệp sau khi bundle hoàn tất |
| Release version bị ghi đè | Dùng lại cùng GAV cho nội dung khác | Tăng version và phát hành release mới |
| Snapshot không cập nhật | Metadata snapshot thiếu hoặc tên timestamp không khớp | Kiểm tra maven-metadata.xml và quy trình deploy snapshot |
| BOM bị coi là thiếu JAR | BOM có packaging pom | Kiểm tra POM, không yêu cầu JAR chính |
| Multi-module bị trộn artifact | Dùng chung thư mục output hoặc làm phẳng bundle | Tạo đường dẫn riêng theo GAV của từng module |
| Upload thành công nhưng dependency không resolve | Sai root layout, thiếu POM hoặc metadata chưa đồng bộ | Kiểm tra repository path và POM của tọa độ được khai báo |

Khi xử lý lỗi, lần theo thứ tự **GAV → đường dẫn group/artifact/version → tên tệp/classifier/extension → POM và metadata → chữ ký/checksum → trạng thái repository**. Đừng chỉ đổi tên một tệp nếu thư mục và metadata vẫn không nhất quán.

## 11. Bài tập thực hành

### Bài tập 1: Chuyển GAV thành path

Cho tọa độ:

~~~text
org.example.logging:log-api:3.1.0
~~~

**Câu hỏi:** Viết đường dẫn tương đối của POM và JAR.

**Đáp án:**

~~~text
org/example/logging/log-api/3.1.0/log-api-3.1.0.pom
org/example/logging/log-api/3.1.0/log-api-3.1.0.jar
~~~

### Bài tập 2: Xác định classifier

Module có GAV com.acme:codec:2.0.0 và phát hành thêm source JAR, Javadoc JAR.

**Câu hỏi:** Hai tên tệp bổ sung là gì?

**Đáp án:**

~~~text
codec-2.0.0-sources.jar
codec-2.0.0-javadoc.jar
~~~

Hai tệp nằm trong com/acme/codec/2.0.0/ cùng POM và JAR chính.

### Bài tập 3: Phân biệt POM packaging

Một artifact có tọa độ com.acme:platform-bom:2.0.0 và packaging pom.

**Câu hỏi:** Có bắt buộc phải có platform-bom-2.0.0.jar trong bundle không?

**Đáp án:** Không. BOM thường được phát hành dưới dạng POM. Tệp chính là platform-bom-2.0.0.pom; có thể có chữ ký/checksum và metadata liên quan.

### Bài tập 4: Phát hiện bundle sai

Bundle chứa các tệp date-kit-1.2.0.jar và date-kit-1.2.0.pom ngay ở thư mục root, không có thư mục group/artifact/version.

**Câu hỏi:** Vì sao đây là cấu trúc không phù hợp và cần sửa thế nào?

**Đáp án:** Cấu trúc đã làm phẳng đường dẫn, không biểu diễn GAV. Cần đặt tệp trong đường dẫn groupId chuyển dấu chấm thành slash, sau đó là artifactId/version, rồi giữ tên tệp theo quy ước.

### Bài tập 5: Snapshot timestamp

Một repository snapshot lưu bản thực tế có timestamp và build number trong thư mục 1.3.0-SNAPSHOT.

**Câu hỏi:** Vì sao không thể chỉ đổi tên file thành 1.3.0-SNAPSHOT.jar và xóa metadata?

**Đáp án:** Metadata snapshot ánh xạ version cơ sở sang tên tệp timestamp/build number thực tế. Xóa metadata làm công cụ không còn thông tin cần thiết để tìm bản snapshot tương ứng.

### Bài tập 6: Kiểm tra bundle multi-module

Dự án có platform-api, platform-core và platform-bom, cùng version 2.0.0.

**Câu hỏi:** Mỗi module nên được đặt ở đâu và module BOM cần artifact chính dạng nào?

**Đáp án:** Mỗi module có thư mục riêng theo groupId/artifactId/2.0.0. platform-api và platform-core có thể có POM/JAR và các classifier tương ứng; platform-bom với packaging pom thường có POM, không cần JAR chính.

Một deployment bundle đạt yêu cầu khi **mọi artifact được đặt đúng đường dẫn suy ra từ GAV, classifier và extension**, POM/metadata/chữ ký đi cùng đúng tệp và cấu trúc được giữ nguyên từ staging đến repository. Tuân thủ Maven Repository Layout giúp Maven, Gradle và người tiêu thụ tìm, tải và xác minh thư viện JVM một cách nhất quán.
