# Đọc thông tin dự án, người phát hành và liên kết mã nguồn trên Maven Central

## 1. Vì sao phải đọc metadata trước khi dùng một thư viện?

Giả sử một ứng dụng Java cần thư viện xử lý chuỗi. Kết quả tìm kiếm có thể hiển thị tên gần giống nhau, nhiều phiên bản và nhiều tổ chức phát hành. Nếu chỉ sao chép dòng dependency đầu tiên, nhóm phát triển có nguy cơ chọn nhầm package, dùng bản quá cũ hoặc tin vào một thư viện tự nhận thuộc dự án quen thuộc. Câu hỏi cần trả lời trước khi thêm dependency là:

- **Đây có đúng dự án cần tìm không?** Kiểm tra tên, mô tả, bộ định danh GAV và phiên bản.
- **Ai công bố artifact?** Đối chiếu namespace `groupId`, thông tin tổ chức, maintainer và dấu vết phát hành.
- **Mã nguồn nằm ở đâu?** Kiểm tra trang dự án, liên kết SCM, tag hoặc commit tương ứng với release.
- **Những dữ liệu nào đã được xác thực?** Phân biệt metadata do publisher khai báo với cơ chế xác minh namespace, chữ ký và bằng chứng từ CI/CD.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, kỹ năng này giúp người học sử dụng và xuất bản thư viện JVM có nguồn gốc rõ ràng. Việc tra cứu artifact là bước đầu nối giữa **định danh GAV**, **namespace**, **POM**, **mã nguồn**, **chữ ký** và quy trình kiểm chứng một bản phát hành trên Maven Central.

Sau bài học, bạn có thể tự tra cứu một bản phát hành, đọc những trường metadata quan trọng, kiểm tra liên kết source repository, nhận diện điểm đáng ngờ và lập một phiếu đánh giá ngắn trước khi đưa thư viện vào dự án.

## 2. Bốn nơi cung cấp thông tin về một artifact

Không phải toàn bộ thông tin xuất hiện ở một trang. Khi tra cứu, nên phân biệt bốn nguồn sau:

| Nguồn | Tìm ở đâu? | Đọc được gì? | Cần thận trọng điều gì? |
| --- | --- | --- | --- |
| **Trang tra cứu Central** | [central.sonatype.com](https://central.sonatype.com/) | Tên artifact, GAV, phiên bản, liên kết metadata và thông tin dự án được lập chỉ mục | Thông tin có thể chậm cập nhật; cách trình bày giao diện có thể thay đổi |
| **POM của phiên bản đã phát hành** | [repo.maven.apache.org/maven2/](https://repo.maven.apache.org/maven2/) | Metadata do publisher công bố: tọa độ, tên, URL, license, developer, SCM, dependency | Nội dung là khai báo từ phía publisher; có thể thiếu, cũ hoặc không chính xác |
| **Repository mã nguồn** | Liên kết trong POM, trang dự án hoặc nguồn chính thức của tổ chức | Mã nguồn, tag/commit, release notes, lịch sử thay đổi, quy trình build | Phải xác nhận đúng repository, đúng revision và quan hệ với artifact đã phát hành |
| **Bằng chứng phát hành/kiểm chứng** | Chữ ký `.asc`, checksum, thông tin release, tài liệu CI và provenance nếu có | Hỗ trợ kiểm tra nội dung tệp, khóa ký, thời điểm và quy trình tạo release | Không phải dự án nào cũng cung cấp cùng mức độ bằng chứng; chữ ký chỉ hữu ích khi đã xác thực khóa |

Ví dụ, trang Central có thể hiển thị liên kết tới một repository GitHub. **Liên kết xuất hiện trên trang không tự chứng minh JAR đã được biên dịch từ commit ở repository đó.** Cần đối chiếu thêm thông tin trong POM, tag, source JAR và dấu vết release khi quyết định mức độ tin cậy.

```mermaid
flowchart TD
    A["Tìm GAV trên Central Portal"] --> B["Chọn phiên bản cụ thể"]
    B --> C["Đọc POM đã xuất bản"]
    C --> D["Đối chiếu project URL và SCM URL"]
    D --> E["Kiểm tra repository, tag/commit và release notes"]
    E --> F["Xem sources JAR, chữ ký và thông tin CI nếu có"]
    F --> G["Đánh giá, ghi nhận GAV và quyết định dùng thư viện"]
```

## 3. Bắt đầu từ định danh GAV, tránh nhầm tên dự án

Một thư viện Maven có bộ tọa độ cơ bản:

```text
groupId:artifactId:version
org.apache.commons:commons-lang3:3.17.0
```

Trong ví dụ thực hành:

| Thành phần | Giá trị | Cách hiểu |
| --- | --- | --- |
| `groupId` | `org.apache.commons` | Namespace dùng để xác định nhóm hoặc tổ chức của module |
| `artifactId` | `commons-lang3` | Tên artifact thuộc namespace đó |
| `version` | `3.17.0` | Một phiên bản phát hành cụ thể của module |

Tọa độ `org.apache.commons:commons-lang3:3.17.0` được dùng làm **ví dụ thực hành** cho thư viện Apache Commons Lang. Không nên suy ra phiên bản `3.17.0` đang là phiên bản mới nhất; danh sách version và yêu cầu tương thích thay đổi theo thời gian.

### 3.1. Quy trình tra cứu trên Central Portal

1. Truy cập `https://central.sonatype.com/`, dùng ô tìm kiếm để nhập `commons-lang3` hoặc tọa độ cần tra.
2. Xem **`groupId` và `artifactId` đồng thời**. Nhiều artifact có tên giống nhau nhưng thuộc namespace khác, hoặc một tổ chức xuất bản nhiều module tương tự.
3. Chọn đúng module và đọc danh sách phiên bản, loại artifact, mô tả và các liên kết được cung cấp.
4. Chọn **phiên bản cố định** mà nhóm dự kiến sử dụng. Đừng mặc định kết quả được gắn nhãn mới nhất là phiên bản phù hợp nhất với Java, API và dependency hiện có.
5. Mở POM của chính phiên bản đó, ghi lại URL dự án, developer, giấy phép và SCM. Nếu giao diện không trình bày đầy đủ trường, đọc **POM XML gốc** từ repository.
6. Chỉ sau khi xác minh đúng GAV mới sao chép đoạn khai báo dependency cho Maven hoặc Gradle.

Tên hiển thị, mô tả và ảnh đại diện (nếu có) không phải khóa định danh. **GAV mới là tọa độ để công cụ build phân giải artifact**. Thư viện khác namespace có thể cố ý chọn tên gần giống một dự án phổ biến, một kiểu rủi ro thường được gọi là *typosquatting*.

### 3.2. Từ GAV tới đường dẫn artifact thực tế

Kho Maven thông thường ánh xạ dấu chấm trong `groupId` thành dấu gạch chéo, rồi nối thêm `artifactId` và `version`:

```text
GAV:
  org.apache.commons:commons-lang3:3.17.0

Đường dẫn tương ứng:
  org/apache/commons/commons-lang3/3.17.0/

Tệp POM:
  commons-lang3-3.17.0.pom
```

URL truy xuất POM đã công bố:

```text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom
```

Cách tra đường dẫn gốc rất hữu ích khi giao diện tìm kiếm thiếu liên kết hoặc hiển thị thông tin đã lập chỉ mục. Hãy kiểm tra mã HTTP: `200` cho biết tài nguyên hiện có tại URL, còn `404` có thể do sai GAV, sai phiên bản hoặc artifact chưa xuất bản; `404` **không đủ** để kết luận có hành vi độc hại.

## 4. Cách đọc metadata dự án trong POM

**POM** (*Project Object Model*) là tệp XML mô tả module Maven. Công cụ tiêu thụ dependency dựa vào metadata đã công bố, còn người đánh giá thư viện có thể đọc POM để hiểu ngữ cảnh phát triển và chuỗi phụ thuộc.

Một POM minh họa, **hoàn toàn giả định**, có thể trông như sau:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>text-kit</artifactId>
    <version>1.4.2</version>
    <packaging>jar</packaging>

    <name>Text Kit</name>
    <description>Thu vien minh hoa cac ham xu ly van ban cho JVM</description>
    <url>https://example.org/text-kit</url>

    <organization>
        <name>Example Open Source Team</name>
        <url>https://example.org</url>
    </organization>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>maintainer-a</id>
            <name>Example Maintainer</name>
            <url>https://example.org/team</url>
            <roles>
                <role>maintainer</role>
            </roles>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/source/text-kit.git</connection>
        <developerConnection>scm:git:ssh://git@example.org/source/text-kit.git</developerConnection>
        <url>https://example.org/source/text-kit</url>
        <tag>v1.4.2</tag>
    </scm>

    <issueManagement>
        <system>Web</system>
        <url>https://example.org/text-kit/issues</url>
    </issueManagement>
</project>
```

Các tên miền và nhân vật trong POM này chỉ là dữ liệu minh họa, không đại diện cho một artifact thực tế trên Central.

### 4.1. Những trường quan trọng nhất

| Trường POM | Ý nghĩa khi đánh giá | Câu hỏi cần đặt ra |
| --- | --- | --- |
| `groupId`, `artifactId`, `version` | Tọa độ của module | Có khớp chính xác với GAV đang định sử dụng? |
| `name` | Tên dễ đọc của dự án/module | Tên có phù hợp tài liệu chính thức? |
| `description` | Mô tả ngắn chức năng | Mô tả có cụ thể, tương ứng với API cung cấp? |
| `url` | Trang chủ dự án | Trang có hoạt động, liên kết ngược lại đến dự án/repository đáng tin? |
| `organization` | Tổ chức được publisher khai báo | Tổ chức có thực sự nhận là đơn vị duy trì module? |
| `licenses` | Giấy phép được khai báo | Có tương thích chính sách sử dụng; có khớp tệp LICENSE trong source? |
| `developers`, `contributors` | Người phát triển/đóng góp được khai báo | Có đầu mối duy trì rõ ràng, cập nhật và đối chiếu được? |
| `scm` | Cách tìm/clone source repository và revision | Đúng repository gốc, đúng nhánh/tag của bản phát hành? |
| `issueManagement` | Nơi báo lỗi và xem phản hồi | Có issue tracker hoạt động; đường dẫn thuộc đúng dự án? |
| `dependencies` | Những module khác mà artifact công bố cần | Có dependency bất thường hoặc phiên bản ngoài chính sách? |
| `parent` | Parent POM có thể cung cấp metadata/tham số kế thừa | Thông tin thiếu ở POM con có được khai báo ở parent? |

Không phải POM nào cũng có mọi trường. Một dự án hợp lệ có thể không khai báo `contributors`, `issueManagement` hoặc `organization`. Khi trường quan trọng bị thiếu, cần tìm thêm nguồn dữ liệu phù hợp và ghi rõ **chưa xác minh được**, thay vì tự điền từ suy đoán.

### 4.2. Metadata trong POM đã phát hành có thể khác `pom.xml` trên Git

Nội dung trên repository mã nguồn có thể thay đổi sau khi release, hoặc build sử dụng plugin tạo POM dành riêng cho công bố. Gradle có thể sinh POM từ cấu hình `maven-publish`; một dự án Maven có thể kế thừa thông tin từ parent POM hoặc dùng công cụ *flatten POM*. Vì vậy:

- **POM tải từ Maven Central theo đúng version** là bằng chứng trực tiếp cho các metadata đã phát hành cho consumer.
- **`pom.xml` ở nhánh mặc định của source repository** có thể mô tả phiên bản mới hơn và chưa chắc trùng với artifact đang tra.
- Nếu POM khai báo `<parent>`, một số trường hoặc dependency có thể được kế thừa. Cần đọc parent và cách tính *effective POM* khi cần phân tích đầy đủ.

Không kết luận “artifact giả” chỉ vì POM công bố khác tệp build hiện tại. Hãy đối chiếu **revision của release**, quy trình xuất bản và kết quả build tương ứng.

## 5. Đọc thông tin “người phát hành” cho đúng nghĩa

Cụm “ai phát hành thư viện này?” có ít nhất bốn lớp ý nghĩa:

| Vai trò | Nguồn dữ liệu có thể tham khảo | Mức độ kết luận |
| --- | --- | --- |
| **Chủ thể kiểm soát namespace** | Namespace `groupId` và quy trình xác minh trên Central Portal | Quyền publish được kiểm soát trong phạm vi namespace theo chính sách của Central |
| **Tài khoản thực hiện thao tác publish** | Audit/deployment information mà người quản trị publisher có quyền xem; log CI nếu được cung cấp | Chi tiết danh tính tài khoản không nhất thiết được công khai đầy đủ qua trang tra cứu |
| **Tổ chức và người duy trì dự án** | `organization`, `developers`, trang chủ, tài liệu dự án | Đây là thông tin do publisher tự khai báo; cần đối chiếu độc lập |
| **Người tạo và ký artifact** | Chữ ký `.asc`, fingerprint, tài liệu phát hành, attestation/provenance nếu có | Cần xác thực khóa và chuỗi bằng chứng; không tự động trùng với maintainer ghi trong POM |

### 5.1. Namespace xác minh được điều gì?

Central Portal yêu cầu publisher có quyền trên một namespace trước khi công bố artifact thuộc namespace đó. Với namespace dựa trên tên miền viết ngược, tổ chức có thể phải chứng minh quyền kiểm soát miền qua DNS hoặc phương thức được hỗ trợ. Điều này giúp giảm khả năng người bất kỳ tự xuất bản dưới `groupId` của tổ chức khác.

Tuy vậy, **namespace không đồng nghĩa với danh tính tác giả của từng dòng mã**. Một tổ chức có thể dùng tài khoản dịch vụ trong CI để phát hành, giao cho nhiều maintainer quản lý, hoặc tiếp nhận dự án từ nhóm cũ. Cùng một namespace cũng có thể chứa nhiều artifact của các nhóm khác nhau.

Ví dụ: POM ghi `<developer><name>Nguyen A</name></developer>` không tự chứng minh người đó đã upload JAR. Tương tự, một thư viện dùng `org.example` và ghi URL tổ chức uy tín vẫn cần đối chiếu bằng nguồn chính thức. Nội dung POM do người phát hành nhập, không phải chứng thư nhận dạng do Maven Central phát hành.

### 5.2. Khi nào cần tăng mức kiểm tra?

Nên điều tra sâu hơn nếu có một hoặc nhiều dấu hiệu:

1. `groupId` gần giống nhưng khác một ký tự so với namespace chính thức.
2. Trang dự án, tên tổ chức, license hoặc source repository mâu thuẫn nhau.
3. Artifact mới xuất hiện và tự nhận là bản tiếp nối của dự án lớn nhưng không được dự án đó dẫn nguồn.
4. Source URL chuyển sang repository không liên quan, repository rỗng hoặc không có tag tương ứng.
5. POM mô tả dependency không giống những gì nhóm dự án công bố.
6. Chữ ký đi kèm dùng khóa không xác định, hoặc fingerprint thay đổi mà không có thông báo từ kênh chính thức.

Các dấu hiệu này cần được **xác minh thêm**; một mình chúng chưa đủ chứng minh artifact độc hại. Một dự án mới có thể hợp lệ, và repository có thể đổi địa chỉ sau khi tổ chức chuyển hạ tầng.

## 6. Đọc liên kết SCM và tìm đúng mã nguồn của release

Trong POM, `<scm>` là nhóm trường mô tả hệ thống quản lý mã nguồn (*Source Control Management*). Chúng thường có chức năng khác nhau:

| Trường SCM | Cách dùng | Lưu ý |
| --- | --- | --- |
| `<url>` | Trang xem source bằng trình duyệt, ví dụ trang GitHub/GitLab | Thường tiện để xem README, cây thư mục và release |
| `<connection>` | Địa chỉ kết nối thường dùng để đọc/clone repository | Thường bắt đầu bằng `scm:git:...`; không phải URL HTTP thông thường để mở trên trình duyệt |
| `<developerConnection>` | Địa chỉ kết nối dành cho developer, có thể dùng SSH với quyền ghi | Không được suy ra người đọc POM có quyền truy cập; không cần dùng để xem source |
| `<tag>` | Tag hoặc revision được publisher khai báo cho bản phát hành | Có thể thiếu, ghi `HEAD`, hoặc không trỏ tới đúng version nếu cấu hình phát hành sai |

Để tìm nguồn gốc một bản cụ thể, thực hiện theo thứ tự:

1. Mở `<scm><url>` của **POM phiên bản đã xuất bản**. Nếu URL hỏng, tìm liên kết mới từ trang chính thức của tổ chức và ghi nhận việc thay đổi.
2. Kiểm tra repository có thuộc đúng tổ chức/nhóm dự án hay không. Quan sát README, thông báo chuyển repository và liên kết ngược từ website chính thức.
3. Tìm tag hoặc commit tương ứng với version. So sánh `<scm><tag>`, trang Releases và changelog. Không giả định tên tag luôn bằng `v` cộng với version.
4. Nếu dự án là monorepo, xác định thư mục/module sản sinh `artifactId`; một repository có thể xuất bản nhiều module khác nhau.
5. Đọc cấu hình build tại revision đó để xem tọa độ, dependency, plugin đóng gói và cách xuất bản.
6. Khi cần độ tin cậy cao, đối chiếu source JAR, checksum/chữ ký và bằng chứng CI/provenance có sẵn.

```mermaid
flowchart LR
    A["Artifact GAV"] --> B["POM đã phát hành"]
    B --> C["SCM URL"]
    C --> D["Repository nguồn"]
    D --> E["Tag hoặc commit release"]
    E --> F["Module và cấu hình build"]
    F --> G["So với JAR / sources JAR đã phát hành"]
```

### 6.1. Source JAR khác gì liên kết tới source repository?

Nhiều thư viện Java công bố thêm tệp `*-sources.jar`. Tệp này thường giúp IDE hiển thị nguồn, phục vụ gỡ lỗi và đọc code đúng với phiên bản đã đóng gói. Ngược lại, source repository cung cấp lịch sử commit, issue, cấu hình CI, tag và tài liệu phát triển.

| Nội dung cần tìm | `-sources.jar` | Repository Git |
| --- | --- | --- |
| Mã nguồn được đính kèm trong release | Thường có | Có thể tìm tại tag tương ứng |
| Lịch sử commit, author, review | Không | Có |
| CI/CD, script build, test | Thường không đầy đủ | Thường có, tùy cách công bố |
| Dấu vết phiên bản nguồn | Phụ thuộc metadata đóng gói | Tag và commit hash có thể kiểm tra |
| Chứng minh JAR được build từ đúng nguồn | **Không tự chứng minh** | **Không tự chứng minh**, cần thêm build provenance hoặc tái tạo build để đối chiếu |

Vì vậy, có source JAR và liên kết Git là **điều kiện hỗ trợ truy vết**, không phải bằng chứng mật mã rằng bytecode và source hoàn toàn tương ứng. Muốn chứng minh quan hệ đó mạnh hơn, cần quy trình build có thể tái lập hoặc provenance được ký và kiểm chứng.

### 6.2. Xử lý URL bị hỏng, repository đổi tên hoặc tag bị thiếu

Các dự án lâu năm có thể chuyển từ SVN sang Git, đổi nhóm GitHub, dùng mirror hoặc đổi cấu trúc monorepo. Khi một URL không hoạt động:

- Ghi nhận URL cũ lấy từ POM và phiên bản đang đánh giá.
- Theo các liên kết chuyển hướng hợp lệ; tìm thông báo di chuyển trên website và tổ chức nguồn chính thức.
- Đối chiếu `groupId`, tên dự án, release notes, issue tracker và lịch sử trước khi chấp nhận repository mới.
- Nếu không xác định được nguồn của **đúng phiên bản**, đánh dấu kết quả là “chưa xác minh liên kết source cho release này”.

Đừng âm thầm thay URL trong phiếu đánh giá bằng kết quả tìm kiếm bất kỳ chỉ vì trùng tên artifact.

## 7. Thực hành tra cứu Apache Commons Lang

Mục tiêu của thực hành là đọc một POM có thật thay vì tin vào phần mô tả rút gọn của công cụ tìm kiếm. Sử dụng tọa độ:

```text
org.apache.commons:commons-lang3:3.17.0
```

### Bước 1. Định vị artifact

Trên Central Portal, tìm `commons-lang3`; xác nhận `groupId` là `org.apache.commons` và `artifactId` là `commons-lang3`. Chọn bản `3.17.0` để khảo sát cố định. Có thể dùng URL POM theo cấu trúc repository:

```text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom
```

### Bước 2. Tải POM đã phát hành

Trên Linux/macOS hoặc terminal có lệnh `curl` thực:

```bash
curl -fL --retry 2 \
  -o commons-lang3-3.17.0.pom \
  "https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.pom"
```

Trong Windows PowerShell 5.1, có thể dùng `curl.exe` thay cho `curl` vì `curl` có thể là alias của `Invoke-WebRequest`. Lỗi HTTP hoặc mạng phải được xử lý trước khi đọc file; nếu tải thất bại, không nên tiếp tục bằng một bản POM cũ vô tình còn trên máy.

### Bước 3. Đọc các trường bằng câu hỏi cụ thể

Mở tệp POM vừa tải bằng trình soạn thảo có hỗ trợ XML. Tìm `<name>`, `<description>`, `<url>`, `<licenses>`, `<developers>`, `<organization>`, `<scm>` và `<parent>`. Ghi lại:

| Câu hỏi | Dữ liệu cần ghi vào phiếu tra cứu |
| --- | --- |
| Đây là module và phiên bản nào? | GAV từ POM và GAV trên trang tìm kiếm |
| Ai được khai báo là nhóm duy trì? | Tên tổ chức, developer hoặc liên kết đến trang đội ngũ |
| Trang chính thức là gì? | `project.url` và các liên kết xác nhận từ website tổ chức |
| Giấy phép nào được khai báo? | Tên và URL license; cần đối chiếu với LICENSE/NOTICE trong source |
| Repository nào được chỉ định? | `scm.url`, `connection`, `tag` nếu có |
| Có parent POM hay không? | Tọa độ parent và metadata quan trọng được kế thừa |
| Bản phát hành có những tệp nào? | POM, JAR, sources JAR, Javadoc, chữ ký/checksum nếu hiện diện |

**Không điền bằng dữ liệu suy đoán**. Nếu một trường không xuất hiện trong POM con, ghi “chưa tìm thấy ở POM con”, sau đó đọc parent POM hoặc nguồn chính thức nếu thông tin thực sự cần thiết.

### Bước 4. Kiểm tra source và release

Tham khảo website dự án Apache Commons Lang tại `https://commons.apache.org/proper/commons-lang/` và repository `https://github.com/apache/commons-lang`. Mở đường dẫn `<scm><url>` thực tế của POM vừa tải, kiểm tra có tương ứng với repository của dự án không, rồi tìm tag/release của phiên bản đang khảo sát.

Để xem những tag mà một Git repository công khai khai báo, có thể dùng:

```bash
git ls-remote --tags "https://github.com/apache/commons-lang.git"
```

Lệnh này liệt kê tag; không tự lựa chọn đúng tag cho `3.17.0`. Hãy đọc `<scm><tag>`, hướng dẫn release và lịch sử dự án trước khi xác định tên tag. Một số tag có dạng khác `v3.17.0`, và repository có thể chứa nhiều module.

### Bước 5. Xem artifact đi kèm

Trong cùng thư mục version của repository Maven, kiểm tra sự hiện diện của:

```text
commons-lang3-3.17.0.pom
commons-lang3-3.17.0.jar
commons-lang3-3.17.0-sources.jar
commons-lang3-3.17.0-javadoc.jar
*.asc
```

Khi cần kiểm tra chữ ký tách rời, tải đủ file nội dung và `.asc` tương ứng. Ví dụ cú pháp:

```bash
gpg --verify commons-lang3-3.17.0.jar.asc commons-lang3-3.17.0.jar
```

Lệnh chỉ hoạt động sau khi đã tải các file và có khóa công khai cần thiết. Một chữ ký hợp lệ về mặt toán học vẫn đòi hỏi **xác minh fingerprint/nguồn khóa qua kênh đáng tin** trước khi kết luận đúng người ký mong đợi.

### Bước 6. Đối chiếu khi đưa dependency vào build

Với Maven:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
```

Với Gradle Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

Trong dự án thực, xem cây dependency để xác nhận phiên bản **được chọn sau phân giải**:

```bash
# Maven: xem cây phụ thuộc
mvn dependency:tree

# Gradle: dùng trong dự án Java có runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Các lệnh trên phụ thuộc môi trường và cấu hình dự án; chúng không phải thao tác gửi artifact lên Central. Nếu dependency bị BOM, parent POM, version catalog hoặc quy tắc chọn phiên bản chi phối, version thực tế có thể khác so với dự đoán khi chỉ nhìn một dòng khai báo.

## 8. Tình huống nhận diện mạo danh và metadata mâu thuẫn

Giả sử nhóm phát triển tìm thấy hai kết quả:

| Thuộc tính | Kết quả A | Kết quả B |
| --- | --- | --- |
| Tọa độ | `org.apache.commons:commons-lang3:3.17.0` | `org.apache.example:commons-lang3:3.17.0` |
| Tên hiển thị | Apache Commons Lang | Apache Commons Lang |
| URL được khai báo | Website Apache Commons | Một trang không được Apache Commons dẫn nguồn |
| SCM được khai báo | Repository gắn với Apache Commons | Repository không xác định tổ chức sở hữu |
| Đánh giá ban đầu | Có cơ sở để tiếp tục đối chiếu | **Cần xác minh namespace và nguồn chính thức trước khi sử dụng** |

**Kết quả B là ví dụ giả định**, không khẳng định tọa độ đó tồn tại hay có mã độc. Điểm khác biệt quyết định là **`groupId` khác nhau dù `artifactId` và tên hiển thị giống nhau**. Sao chép nhầm dependency có thể đưa một thư viện hoàn toàn khác vào ứng dụng.

Một trường hợp tinh vi hơn: `groupId` đúng nhưng POM của phiên bản mới đổi `scm.url` sang một tài khoản không liên quan. Đây là lý do cần so sánh thông tin phát hành qua thời gian, đọc thông báo chính thức và rà soát thay đổi dependency trong pull request. Không nên khẳng định bị tấn công chỉ từ một URL: có thể đó là quá trình chuyển giao dự án hợp lệ.

## 9. Phương pháp đánh giá độ tin cậy trước khi chấp nhận dependency

Tra cứu đúng metadata là **bước thu thập bằng chứng**, còn tin cậy là một kết luận phải có phạm vi. Có thể phân loại kết quả như sau:

| Mức độ | Bằng chứng đã có | Điều có thể kết luận |
| --- | --- | --- |
| **Nhận dạng cơ bản** | Đúng GAV; trang Central và POM khớp nhau | Đã tìm được artifact theo tọa độ xác định |
| **Nguồn dự án có thể đối chiếu** | Website, tổ chức và SCM liên kết nhất quán; có tag/release phù hợp | Có dấu vết hợp lý liên kết artifact với dự án nguồn |
| **Tính toàn vẹn được kiểm tra** | Checksum mạnh được đối chiếu; chữ ký hợp lệ với khóa đã xác thực | Có bằng chứng mạnh hơn về nội dung tệp và khóa ký |
| **Nguồn gốc build được kiểm tra sâu** | Quy trình CI, provenance, SBOM hoặc build có thể tái lập được kiểm chứng | Có thêm cơ sở đánh giá nguồn, dependency và quy trình xây dựng artifact |

Các mức trên là **khung thực hành cho người học**, không phải điểm đánh giá chính thức do Maven Central cấp. Kết quả ở mức cao vẫn không bảo đảm phần mềm không có lỗ hổng. Việc đánh giá bảo mật còn cần kiểm tra dependency bắc cầu, license, chính sách tổ chức và kiểm thử khi tích hợp.

### Những giới hạn cần ghi nhớ

- **Metadata tự khai báo:** `name`, `organization`, `developers` và `scm` có thể do bất cứ publisher có quyền namespace nhập. Chúng không tự xác nhận danh tính cá nhân.
- **Liên kết không chứng minh nguồn gốc bytecode:** một URL Git hợp lệ không bảo đảm JAR đã được biên dịch từ commit hiện tại hay tag được khai báo.
- **Tải qua HTTPS không tương đương xác minh người phát hành:** HTTPS bảo vệ kết nối tới máy chủ, còn niềm tin vào nguồn gốc artifact cần bằng chứng khác.
- **Checksum chưa đủ để xác thực tác giả:** tệp và checksum lấy cùng từ một nguồn bị thay đổi có thể cùng khớp nhau. Chữ ký chỉ có giá trị xác thực publisher khi khóa công khai được đối chiếu đúng.
- **Thông tin tra cứu có độ trễ:** chỉ số tìm kiếm và giao diện Portal có thể cập nhật chậm so với artifact trong repository. Khi cần biết byte nào đã được công bố, kiểm tra theo tọa độ/version trong kho phân phối.
- **Bản phát hành bất biến không có nghĩa mã an toàn:** release đã xuất bản không được ghi đè tùy tiện, nhưng vẫn có thể chứa lỗi hoặc lỗ hổng cần xử lý ở bản mới.

### Phiếu tra cứu mẫu dùng cho review dependency

```text
GAV chính xác:
Tệp POM và URL POM:
Tên, mô tả dự án:
Website chính thức:
Namespace và tổ chức:
Developers/maintainers được khai báo:
License và nguồn xác nhận license:
SCM URL, repository và tag/commit:
Nguồn chứng thực repository là chính thức:
Sources JAR / Javadoc / checksum / chữ ký:
Dependency đáng chú ý:
Bằng chứng release/CI/provenance (nếu có):
Điểm chưa xác minh:
Kết luận và người review:
```

Mẫu này phù hợp cho PR thêm dependency mới, kiểm kê thành phần ứng dụng, rà soát giấy phép, điều tra nguồn gốc một phiên bản hoặc thiết kế cổng kiểm tra trong CI/CD. Tách rõ **dữ liệu đọc được** và **kết luận của người đánh giá** giúp hạn chế việc biến thông tin tự khai báo thành sự thật đã xác thực.

## 10. Câu hỏi và bài tập thực hành

1. Hai dependency có cùng `artifactId` và `version` nhưng khác `groupId`. Vì sao đây là hai thành phần khác nhau dù trang kết quả hiển thị cùng tên?
2. POM ghi `<developers><developer><name>A</name></developer></developers>`. Có đủ cơ sở kết luận A trực tiếp ký và upload JAR không? Thiếu bằng chứng gì?
3. POM của phiên bản `1.4.2` liên kết đến trang GitHub nhưng nhánh mặc định hiện ở `2.0.0`. Bạn cần tìm gì để kiểm tra source của `1.4.2`?
4. Nếu `<scm><tag>HEAD</tag></scm>` và không có release notes, bạn sẽ ghi nhận mức độ chắc chắn về revision nào đã được dùng?
5. Một thư viện có source JAR, POM và checksum khớp nhau. Điều đó có chứng minh source JAR tương ứng hoàn toàn với JAR bytecode không?
6. Người dùng xem trang Central thấy `3.17.0`, nhưng dự án Gradle chọn phiên bản khác. Nên kiểm tra phần nào của cấu hình build và dependency graph?

**Gợi ý trả lời:** (1) GAV bao gồm namespace, nên khác `groupId` là khác tọa độ. (2) Không; developer trong POM là khai báo, cần thông tin người có quyền publish, khóa ký đã xác minh và dấu vết release nếu có. (3) Đọc POM đã phát hành, tìm tag/commit và cấu hình build tại revision tương ứng. (4) Chưa xác định được commit release chính xác, phải tiếp tục điều tra. (5) Không; cần bằng chứng build, provenance hoặc tái tạo build để kết luận mạnh hơn. (6) Kiểm tra BOM, version constraints, dependency management, resolution strategy và `dependencyInsight` hoặc dependency tree.

## 11. Tài liệu chính thức và điểm tiếp tục học

- [Sonatype Central Portal](https://central.sonatype.com/) — tra cứu artifact, phiên bản và thông tin công bố trên Maven Central.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html) — định nghĩa `project`, `organization`, `developers`, `licenses`, `scm`, `dependencies` và metadata kế thừa.
- [Apache Maven Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) — mô hình remote/local repository và cách artifact được tra cứu.
- [Sonatype Central — Namespace Registration](https://central.sonatype.org/register/namespace/) — ý nghĩa và quy trình xác minh namespace khi phát hành.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/) — yêu cầu về POM, source JAR, Javadoc, chữ ký và checksum.
- [Apache Commons Lang](https://commons.apache.org/proper/commons-lang/) và [Apache Commons Lang source](https://github.com/apache/commons-lang) — nguồn chính thức phục vụ bài tập đọc project và SCM.

Khi tra cứu một thư viện, hãy luôn bắt đầu với **GAV chính xác và POM của phiên bản đã công bố**. Từ đó nối thông tin dự án với namespace, người duy trì được khai báo, repository nguồn và tag/commit của release; ghi rõ chỗ nào có bằng chứng và chỗ nào chưa thể kiểm chứng. Đây là nền tảng để dùng Maven Central một cách có kiểm soát và chuẩn bị cho các bước ký artifact, tích hợp CI/CD và xác minh nguồn gốc bản phát hành trong module.
