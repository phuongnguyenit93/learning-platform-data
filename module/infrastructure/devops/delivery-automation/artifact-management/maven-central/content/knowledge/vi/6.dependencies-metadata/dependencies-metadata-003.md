# Phân biệt quản lý phiên bản với khai báo một phụ thuộc thực sự

## 1. Một thư viện có “trong POM” nhưng lại không nằm trên classpath

Giả sử nhóm phát triển có ứng dụng Java `report-service`. Trưởng nhóm thêm thư viện Apache Commons Lang vào phần `<dependencyManagement>` của `pom.xml` để chuẩn hóa phiên bản. Sau đó lập trình viên viết:

```java
import org.apache.commons.lang3.StringUtils;

public class ReportName {
    public static String normalize(String name) {
        return StringUtils.trimToEmpty(name);
    }
}
```

Khi biên dịch, Maven báo lỗi kiểu `package org.apache.commons.lang3 does not exist` hoặc `cannot find symbol`. Tại sao thư viện đã được viết trong POM nhưng Java vẫn không nhìn thấy?

**Vì quản lý phiên bản và khai báo phụ thuộc là hai thao tác khác nhau.** `<dependencyManagement>` mô tả quy tắc áp dụng cho một dependency **nếu** dependency ấy được sử dụng trong đồ thị phù hợp. Nó **không tự thêm JAR của dependency vào classpath**. Để mã của module trực tiếp sử dụng thư viện, thông thường cần có mục `<dependency>` trong `<dependencies>` của module đó.

Trong chương **Phụ thuộc và siêu dữ liệu** thuộc module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, sự phân biệt này rất quan trọng khi sử dụng hoặc phát hành thư viện JVM qua Maven Central. GAV xác định artifact; POM mô tả dependency và quy tắc phiên bản; Maven, Gradle và CI/CD dựa vào metadata đó để phân giải đồ thị phụ thuộc. Hiểu nhầm giữa quy tắc và phụ thuộc thực sự có thể làm ứng dụng thiếu JAR, dùng sai phiên bản, hoặc công bố POM khiến người tiêu thụ thất bại.

Sau bài học, bạn có thể:

- Giải thích chính xác vai trò của `<dependencies>` và `<dependencyManagement>` trong Maven.
- Chỉ ra khi nào một version được **quản lý**, khi nào một module **thật sự phụ thuộc** vào artifact, và khi nào artifact xuất hiện trong **đồ thị đã phân giải**.
- Sử dụng parent POM và BOM để đồng bộ phiên bản giữa các module mà không tự động đưa mọi thư viện vào build.
- Hiểu tương ứng giữa Maven và Gradle: dependency declaration, version constraints, platforms/BOM và version catalogs.
- Kiểm tra kết quả bằng effective POM, dependency tree và hành vi biên dịch, đồng thời đối chiếu POM đã công bố trên Maven Central.

## 2. Ba lớp cần phân biệt trong quản lý dependency

Hãy tách ba khái niệm thường bị gộp lại:

| Lớp | Câu hỏi | Ví dụ Maven | Kết quả |
| --- | --- | --- | --- |
| **Quy tắc chọn phiên bản** | *Nếu thành phần này xuất hiện, dùng thông tin nào để quản lý nó?* | `<dependencyManagement>` | Có quy tắc, chưa nhất thiết xuất hiện trong dependency graph |
| **Khai báo quan hệ phụ thuộc** | *Module của tôi cần thành phần nào?* | `<dependencies><dependency>...` | Tạo một cạnh phụ thuộc trực tiếp từ module tới artifact |
| **Đồ thị phụ thuộc đã phân giải** | *Sau khi xét các quan hệ, scope, phiên bản và quy tắc khác, build dùng những artifact nào?* | Kết quả `mvn dependency:tree` | Gồm dependency trực tiếp và có thể cả dependency bắc cầu |

```mermaid
flowchart TD
    M["dependencyManagement: quy tắc phiên bản"] -.->|"quản lý nếu có dependency khớp"| R["Dependency resolution"]
    D["dependencies: khai báo module cần thư viện"] -->|"tạo cạnh phụ thuộc"| R
    T["POM của dependency trực tiếp"] -->|"khai báo các dependency bắc cầu"| R
    R --> C["Đồ thị đã phân giải: GAV, scope, xung đột"]
    C --> P["Classpath biên dịch/chạy/kiểm thử phù hợp"]
```

Ví dụ giả định, một parent POM quản lý `com.example:logging-api:2.4.0`, nhưng một module chỉ dùng `com.example:json-core:1.5.0`. Nếu không có dependency trực tiếp hoặc bắc cầu nào dẫn tới `logging-api`, JAR `logging-api` sẽ không xuất hiện trên classpath chỉ nhờ khai báo quản lý phiên bản.

Ngược lại, dependency **bắc cầu** (*transitive dependency*) có thể xuất hiện dù không được viết trực tiếp trong `<dependencies>` của ứng dụng: thư viện A mà ứng dụng sử dụng có thể khai báo tiếp thư viện B trong POM của A. Việc một artifact nằm trong đồ thị đã phân giải vì quan hệ bắc cầu khác với việc nó chỉ được liệt kê trong `dependencyManagement`.

## 3. `<dependencies>`: khai báo module thực sự cần gì

Giả sử ứng dụng cần Apache Commons Lang bản `3.17.0`. Khai báo trong `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
```

Đây là một **direct dependency**. Maven cố phân giải artifact theo GAV `org.apache.commons:commons-lang3:3.17.0` từ repository có hiệu lực, chẳng hạn Maven Central hoặc mirror nội bộ; sau đó dùng artifact trong những classpath phù hợp với scope. Nếu artifact đã có trong local cache hợp lệ, Maven có thể không cần tải lại ở lần build đó.

Một dependency declaration còn có thể chứa các trường:

| Trường | Công dụng | Lưu ý |
| --- | --- | --- |
| `groupId`, `artifactId` | Định danh thành phần | Cần phân biệt chính xác namespace với artifact có tên gần giống |
| `version` | Phiên bản yêu cầu | Có thể được lấy từ `dependencyManagement` khi không khai trực tiếp |
| `scope` | Ảnh hưởng tới classpath và tính bắc cầu | Các giá trị phổ biến: `compile`, `provided`, `runtime`, `test` |
| `type`, `classifier` | Chọn loại artifact hoặc classifier cụ thể | Ví dụ `jar` mặc định; `tests` classifier nếu dự án phát hành |
| `optional` | Điều chỉnh tính bắc cầu đối với người tiêu thụ | `optional=true` không có nghĩa module hiện tại không dùng dependency |
| `exclusions` | Loại bỏ đường phụ thuộc bắc cầu được chỉ định | Không xóa một dependency nếu nó vẫn được đưa vào qua đường khác |

**Scope quan trọng:** thêm dependency thực sự không đồng nghĩa JAR sẽ có mặt trong mọi ngữ cảnh. Ví dụ `test` chỉ phục vụ kiểm thử; `provided` cho phép biên dịch nhưng kỳ vọng môi trường cung cấp khi chạy theo ngữ cảnh tương ứng. Vì vậy, khi gặp lỗi runtime hãy kiểm tra cả scope và kết quả phân giải.

### Ví dụ: dependency trực tiếp có phiên bản

```xml
<project>
    <!-- Các phần khác của POM được lược bỏ -->
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>
</project>
```

Nếu không chỉ định `scope`, mặc định thông dụng của dependency JAR là `compile`. Không cần viết tường minh `<scope>compile</scope>` nếu không có lý do làm rõ. Chú thích “các phần khác được lược bỏ” có nghĩa đoạn XML minh họa chỉ là một phần POM, chưa phải toàn bộ file cấu hình có thể dùng riêng.

## 4. `<dependencyManagement>`: quản lý quy tắc khi dependency xuất hiện

Phần sau **chỉ định version được quản lý**, chưa tạo dependency trực tiếp:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Nếu đó là phần duy nhất nhắc tới Commons Lang trong POM hiệu lực của module, việc thêm nó không khiến `StringUtils` sẵn có để import trong Java. Khi module cần dùng thư viện, thêm:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

Maven dùng version `3.17.0` từ `dependencyManagement` khi dependency tương ứng không tự ghi version. Lợi ích là version được khai báo tại một nơi, còn từng module quyết định có dùng thư viện hay không.

| Trạng thái trong POM hiệu lực | Khai báo trực tiếp Commons Lang? | Version dự kiến | Có dependency trực tiếp? |
| --- | --- | --- | --- |
| Chỉ có `dependencyManagement` quản lý `3.17.0` | Không | Quy tắc `3.17.0` đã có | **Không** |
| Có quản lý `3.17.0` và `dependencies` khai G/A không có version | Có | `3.17.0` theo quản lý | **Có** |
| Không quản lý nhưng `dependencies` khai trực tiếp `3.17.0` | Có | `3.17.0` | **Có** |
| Có quản lý `3.17.0` nhưng dependency trực tiếp ghi `3.18.0` | Có | Thông thường dùng phiên bản khai rõ `3.18.0` cho dependency trực tiếp | **Có** |
| Có quản lý `3.17.0`, thư viện khác phụ thuộc bắc cầu vào Commons Lang | Không | Quy tắc quản lý có thể tác động đến phiên bản bắc cầu | Không có dependency trực tiếp, nhưng có thể có dependency bắc cầu |

Ví dụ `3.18.0` trong bảng chỉ để minh họa cách một version khai trực tiếp có thể ghi đè phiên bản được quản lý; bảng không khẳng định version đó đã xuất bản. Khi phân tích thực tế, cần xem POM hiệu lực và đồ thị đã phân giải để xác định chính xác phiên bản.

### Vì sao người ta dùng dependencyManagement?

Một hệ thống có nhiều module có thể dùng cùng thư viện theo cách khác nhau: module A cần JSON, module B cần Commons Lang, module C cần cả hai. Dùng `dependencyManagement` trong parent POM giúp:

1. Tập trung version ở một nơi, giảm việc lặp version trong từng module.
2. Giữ các module có nhu cầu sử dụng cùng một phiên bản đã thống nhất.
3. Tạo quy tắc quản lý một số phiên bản bắc cầu khi nhiều dependency yêu cầu phiên bản khác nhau.
4. Cho phép nâng cấp có kiểm soát: thay một version được quản lý rồi chạy kiểm thử những module chịu ảnh hưởng.

**Không nên hiểu rằng cập nhật dependencyManagement tự động ép mọi module sử dụng tất cả thư viện trong danh sách.** Một module chưa có quan hệ phụ thuộc phù hợp thì vẫn không thêm cạnh mới chỉ vì parent thay đổi.

## 5. Ví dụ Maven nhiều module: parent quản lý, module con lựa chọn

Giả sử repository có cấu trúc:

```text
invoice-platform/
├── pom.xml                 # parent/aggregator
├── invoice-domain/
│   └── pom.xml
└── invoice-api/
    └── pom.xml
```

Parent POM có `packaging=pom`, khai báo modules và dependency management:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.billing</groupId>
    <artifactId>invoice-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>invoice-domain</module>
        <module>invoice-api</module>
    </modules>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Module `invoice-domain/pom.xml` kế thừa parent nhưng **không khai báo Commons Lang**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>invoice-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>invoice-domain</artifactId>
</project>
```

Module `invoice-api/pom.xml` cũng kế thừa parent, đồng thời **khai báo dùng Commons Lang**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>invoice-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>invoice-api</artifactId>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
```

Kết quả mong đợi:

- `invoice-domain` biết quy tắc quản lý version do parent cung cấp nhưng **không có dependency trực tiếp** vào Commons Lang.
- `invoice-api` tạo dependency trực tiếp vào Commons Lang và sử dụng version `3.17.0` từ parent.
- Nếu cả hai module không có dependency bắc cầu nào khác dẫn tới Commons Lang, chỉ `invoice-api` cần JAR đó trong classpath tương ứng.

**Một khác biệt quan trọng:** phần `<modules>` cho Maven biết các module được build cùng reactor (*aggregation*). Nó **không tự tạo quan hệ kế thừa POM**. Các module cần khai `<parent>` trỏ đúng parent (hoặc sử dụng cơ chế quản lý được import) để nhận `dependencyManagement`. Trong ví dụ trên, cả hai vai trò aggregator và parent cùng nằm ở một POM, nhưng về bản chất chúng tách biệt.

## 6. BOM: đưa vào một bảng phiên bản, chưa đưa vào các thư viện

**BOM** (*Bill of Materials*) trong bối cảnh Maven là một POM có `packaging=pom`, thường công bố một tập hợp các quy tắc dependency management đã được kiểm thử để hoạt động cùng nhau. BOM hữu ích khi một bộ thư viện có nhiều module cần đồng bộ version.

Một BOM **giả định** tại tọa độ `com.example.platform:service-bom:2.4.0` có nội dung chính:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.platform</groupId>
    <artifactId>service-bom</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>json-helper</artifactId>
                <version>2.4.0</version>
            </dependency>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>http-client</artifactId>
                <version>2.4.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Các tọa độ `com.example.platform:*` dùng để giải thích mô hình; không khẳng định chúng đã xuất hiện trên Maven Central.

Ứng dụng tiêu thụ **import BOM** vào `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>service-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Từ đây Maven có quy tắc version cho `json-helper` và `http-client`. Nhưng **chưa có JAR nào của hai thư viện đó được thêm trực tiếp vào module**. Module chỉ cần `json-helper` thì khai:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>json-helper</artifactId>
    </dependency>
</dependencies>
```

Khi đó `json-helper` có version được quản lý từ BOM. `http-client` vẫn không tự nhiên trở thành dependency của module, trừ khi xuất hiện qua một khai báo khác hoặc quan hệ bắc cầu thực sự.

### Cách hiểu `type=pom` và `scope=import`

- `<type>pom</type>` cho biết mục được import là POM/BOM thay vì JAR thông thường.
- `<scope>import</scope>` là trường hợp đặc biệt, chỉ có ý nghĩa cho dependency kiểu POM trong phần `dependencyManagement`; Maven dùng nó để lấy các mục dependency management từ BOM.
- Import BOM **không phải** lệnh “import tất cả package Java” và không tương đương `implementation(...)` trong Gradle.
- Maven có thể phải tải POM của BOM và parent POM liên quan để tính toán mô hình build. Điều đó **không có nghĩa Maven đã thêm toàn bộ JAR do BOM quản lý vào ứng dụng**.

Ví dụ, nếu `service-bom` không thể tải được từ repository thì quá trình xử lý POM có thể thất bại ngay cả khi ứng dụng chưa sử dụng `json-helper`. Vì Maven phải biết nội dung quy tắc quản lý, nó cần phân giải **BOM POM**; còn các JAR của danh sách được quản lý chỉ cần khi có quan hệ dependency thật sự và chính sách phân giải yêu cầu.

## 7. BOM khác parent POM và khác dependency thông thường

| Khía cạnh | Parent POM | BOM POM import | Dependency JAR |
| --- | --- | --- | --- |
| Mục tiêu chính | Kế thừa cấu hình dự án, plugin, properties, dependency management | Dùng lại bảng version/dependency management | Thêm thư viện thực sự vào đồ thị |
| Vị trí tham chiếu | `<parent>` | `<dependencyManagement>` với `type=pom`, `scope=import` | `<dependencies>` |
| Có thể quản lý version? | Có | Có | Version được chỉ định hoặc thừa hưởng |
| Tự thêm các JAR được quản lý? | Không | Không | Có thể đưa JAR được khai báo và các dependency bắc cầu phù hợp vào đồ thị |
| Có cần là source module con? | Không; parent có thể tải qua repository | Không; BOM có thể tải qua repository | Không; artifact thường được phân giải từ repository |

Parent POM có thể có chính các dependency trực tiếp trong `<dependencies>`. Khi module con **kế thừa** những dependency ấy, chúng có thể đi vào POM hiệu lực của module con. Điều này khác hoàn toàn với việc parent chỉ ghi danh sách trong `<dependencyManagement>`.

Vì vậy, nguyên tắc tổng quát là **đọc đúng khu vực của POM và cơ chế kế thừa**, không kết luận từ việc nhìn thấy một tọa độ bất kỳ trong file.

## 8. Phiên bản phụ thuộc bắc cầu, xung đột và dependency management

Ứng dụng có thể nhận thư viện gián tiếp. Giả sử:

```text
order-service
├── library-a:1.0 ──> com.example:common-utils:1.4
└── library-b:1.0 ──> com.example:common-utils:2.0
```

Đây là đồ thị **giả định**. Trong Maven, khi nhiều đường đưa cùng artifact vào với những version khác nhau, cơ chế trung gian (*dependency mediation*) mặc định thường ưu tiên đường có **khoảng cách ngắn hơn** tới project. Nếu cùng độ sâu, thứ tự khai báo có thể quyết định version được chọn. Cần quan sát `mvn dependency:tree` vì đồ thị thực tế còn chịu tác động của scope, exclusions, optional và dependency management.

Nếu project khai:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>common-utils</artifactId>
            <version>2.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Mục quản lý này có thể tác động tới version `common-utils` được chọn cho các **quan hệ bắc cầu** trong project, tùy cấu hình và đặc điểm dependency. Tuy nhiên, nó không tạo `common-utils` từ hư không: vẫn phải có ít nhất một nhánh dependency có thể mang thành phần đó vào đồ thị.

Đặc biệt cần tránh hai kết luận sai:

1. “Có `dependencyManagement` là có dependency trực tiếp.” Sai: bảng quản lý không tạo quan hệ phụ thuộc trực tiếp.
2. “`dependencyManagement` chỉ áp dụng cho dependency trực tiếp.” Sai: nó cũng có thể quản lý metadata và version của dependency bắc cầu trong những trường hợp phù hợp.

Nếu module **trực tiếp** cần sử dụng API của `common-utils`, cách biểu đạt rõ ràng nhất là khai dependency trực tiếp, để Maven chọn version theo quy tắc đã xác định. Dựa vào việc một dependency tình cờ xuất hiện bắc cầu qua thư viện khác khiến module dễ gãy khi thư viện trung gian thay đổi POM.

### `optional` và `exclusions` không phải bảng quản lý version

Khai báo `<optional>true</optional>` ở dependency của thư viện có nghĩa dependency ấy không tự truyền sang người tiêu thụ như dependency bắc cầu thông thường; bản thân module phát hành vẫn có thể dùng nó. `<exclusions>` trên một quan hệ dependency chặn một số nhánh bắc cầu. Cả hai điều chỉnh **quan hệ hoặc khả năng truyền dependency**, không giống cơ chế quản lý version của `dependencyManagement`.

Trong một POM có rất nhiều mục, việc kiểm tra đúng bốn yếu tố **GAV, vị trí khai báo, scope và đường bắc cầu** giúp tránh nhầm lẫn.

## 9. Khác biệt giữa dependencyManagement và pluginManagement

Maven còn có `<pluginManagement>`, dễ bị nhầm vì tên giống `<dependencyManagement>`:

| Cấu hình | Quản lý thông tin gì? | Khai báo sử dụng tương ứng |
| --- | --- | --- |
| `<dependencyManagement>` | Version/scope/type/exclusions của project dependencies được quản lý | `<dependencies>` |
| `<pluginManagement>` | Version và cấu hình của build plugins khi plugin được dùng | `<build><plugins>` hoặc plugin gắn với lifecycle theo cơ chế Maven |

Một mục trong `pluginManagement` không tự bảo đảm plugin sẽ chạy ở mọi build. Tuy nhiên, plugin mặc định gắn với lifecycle của một `packaging` có thể được Maven kích hoạt mà không cần mọi plugin được viết trực tiếp trong `<plugins>`. Vì vậy, khi chẩn đoán plugin cần xem cả lifecycle binding, effective POM và cấu hình plugin.

**Không nên dùng `dependencyManagement` để quản lý version của Maven build plugin**, vì đây là hai hệ cơ chế khác nhau. Ngược lại, các dependency của plugin cũng không nhất thiết bị điều khiển bởi `dependencyManagement` của project như dependency ứng dụng.

## 10. Gradle: ý tưởng tương tự nhưng cơ chế không giống Maven

Gradle có các cơ chế quản lý version và dependency declaration riêng. Từ khóa khác nhau, nhưng câu hỏi nền tảng giống nhau: **“quy tắc phiên bản” hay “module thực sự cần thư viện”?**

### 10.1. `implementation` tạo một dependency thực sự

Trong `build.gradle.kts` của một module Java:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

`implementation(...)` khai một dependency dùng trong cấu hình mà Java plugin quản lý. Tên cấu hình Gradle không ánh xạ một-một với `scope` của Maven: `implementation`, `api`, `runtimeOnly` và `testImplementation` có ý nghĩa gắn với plugin và mô hình classpath của Gradle.

### 10.2. Version constraints đặt quy tắc, không tự tạo JAR

Ví dụ Gradle Kotlin DSL trong dự án Java:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3:3.17.0") {
            because("Dong bo phien ban Commons Lang neu duoc su dung")
        }
    }
}
```

Khai báo bên trong `constraints` là **version constraint**. Nó tác động tới việc chọn version **nếu module Commons Lang được yêu cầu** qua một dependency có hiệu lực; bản thân constraint không thêm Commons Lang vào classpath.

Khi module thực sự dùng Commons Lang, khai báo thêm:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3")
}
```

Trong dự án thực, cả hai phần phải nằm trong cấu hình hợp lệ. Constraint của Gradle có các mức như `strictly`, `require` và `prefer` với hành vi khác nhau; không nên coi chúng tương đương hoàn toàn với quy tắc chọn version của Maven.

### 10.3. Gradle platform và Maven BOM

Gradle có thể tiêu thụ Maven BOM:

```kotlin
dependencies {
    implementation(platform("com.example.platform:service-bom:2.4.0"))
    implementation("com.example.platform:json-helper")
}
```

Tọa độ là ví dụ giả định. `platform(...)` tạo dependency vào thành phần platform để mang các version constraints tới quá trình phân giải; nó **không tự thêm các JAR do BOM liệt kê**. Dòng `implementation("...:json-helper")` mới yêu cầu module cần thư viện `json-helper`.

Gradle còn hỗ trợ Java Platform plugin để công bố các constraints/BOM và biến thể `enforcedPlatform` để áp dụng ràng buộc mạnh hơn; không nên dùng `enforcedPlatform` tùy tiện vì constraints cưỡng chế có thể ảnh hưởng tới consumer.

### 10.4. Version catalog chỉ giúp đặt tên và chia sẻ tọa độ

Một dự án Gradle có `gradle/libs.versions.toml`:

```toml
[versions]
commonsLang = "3.17.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
```

Catalog này **định nghĩa alias và phiên bản dự kiến**, chưa thêm Commons Lang vào module nào. Khi một module thực sự dùng thư viện, nó cần:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

Version catalog không tự ép tất cả consumer hoặc toàn bộ dependency bắc cầu dùng cùng version như một cơ chế resolution constraint. Nếu cần kiểm soát phiên bản được chọn, phải dùng dependency constraints, platforms và/hoặc chiến lược phân giải phù hợp, rồi kiểm tra dependency graph.

### Bảng đối chiếu tư duy Maven và Gradle

| Câu hỏi | Maven | Gradle |
| --- | --- | --- |
| Module có yêu cầu thư viện trực tiếp? | `<dependencies>` | `implementation(...)`, `api(...)`, `runtimeOnly(...)`,... |
| Quản lý version mà không tự thêm dependency? | `<dependencyManagement>` | Version constraints, conventions; version catalog cung cấp alias/version nhưng không tự thêm dependency |
| Chia sẻ bảng version giữa nhiều module? | Parent POM hoặc import BOM | Platform/Java Platform/BOM và cơ chế quản lý tập trung |
| Đọc đồ thị thực tế? | `mvn dependency:tree` | `gradlew dependencies`, `dependencyInsight` |
| Lấy artifact từ đâu? | Repository trong POM/settings/Super POM và mirror | Repository được khai báo trong Gradle settings/build theo cấu hình dự án |

## 11. Cách chứng minh bằng Maven thay vì chỉ nhìn POM

Đây là bài thực hành có thể chạy trên máy đã có Maven, JDK và kết nối tới Maven Central hoặc mirror hợp lệ.

### Bước 1. Tạo một POM với version được quản lý

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>management-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Nếu không có Java source sử dụng Commons Lang, lệnh biên dịch có thể thành công: build không yêu cầu module có thư viện ấy. Nhưng khi thêm file `src/main/java/demo/Example.java`:

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public class Example {
    public static boolean isBlank(String text) {
        return StringUtils.isBlank(text);
    }
}
```

Thì lệnh `mvn compile` sẽ không có Commons Lang trên compile classpath chỉ vì mục `dependencyManagement`. Lỗi compilation trong trường hợp này là dấu hiệu đúng của việc thiếu dependency thực sự, nếu JDK và compiler plugin tương thích cấu hình Java 17 đã được cung cấp.

### Bước 2. Xem dependency tree trước khi thêm dependency

```bash
mvn dependency:tree
```

Bạn **không nên thấy Commons Lang là dependency trực tiếp** của `management-demo` chỉ nhờ mục trong `dependencyManagement`. Nếu nó xuất hiện vì một dependency khác, cần đọc cây và scope để biết đường dẫn; đừng nhầm với việc bản thân mục quản lý tạo cạnh.

### Bước 3. Thêm dependency thực sự

Bổ sung bên cạnh `<dependencyManagement>`, ở cấp project:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

Không cần lặp `<version>3.17.0</version>` vì Maven đã có thông tin quản lý. Chạy:

```bash
mvn compile
mvn dependency:tree
```

Khi môi trường có plugin compiler phù hợp và repository cung cấp artifact, compilation sẽ tìm được `StringUtils`. Trong cây dependency, Commons Lang xuất hiện như dependency trực tiếp; phiên bản được lấy từ mục quản lý.

### Bước 4. So effective POM với cây dependency

```bash
mvn help:effective-pom
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
```

**Effective POM** giúp bạn nhìn các phần được kế thừa/import từ parent hoặc BOM. Nó có thể hiển thị Commons Lang trong `dependencyManagement` ngay cả khi chưa có dependency thật sự. **Dependency tree** cho biết các cạnh thực tế Maven phân giải cho project, với thông tin scope và phiên bản theo cơ chế của plugin. Nên dùng hai góc nhìn cùng nhau.

Nếu cần log trình giải quyết dependency, có thể dùng `mvn -X dependency:tree`. Lưu ý lệnh Maven đôi khi cần tải chính plugin hỗ trợ chẩn đoán, và bản build ở CI có thể đi qua mirror/proxy trong `settings.xml`; lỗi network không phải bằng chứng rằng mô hình `dependencyManagement` sai.

## 12. Quy tắc thực hành khi xuất bản thư viện lên Maven Central

Sự phân biệt này còn quan trọng **đối với người phát hành**. Khi một thư viện JVM được công bố, POM phát hành cung cấp metadata để Maven/Gradle của người tiêu thụ biết thư viện phụ thuộc vào artifact nào, version nào và theo scope nào.

### 12.1. POM của publisher cần mô tả quan hệ thật

Giả sử `com.example:reporting-core:1.0.0` dùng trực tiếp `commons-lang3` trong code chạy. Nếu POM chỉ có:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

thì consumer **không tự nhận Commons Lang như dependency bắc cầu của reporting-core** chỉ vì mục quản lý đó. Nếu reporting-core thực sự cần Commons Lang ở runtime nhưng POM công bố không mô tả quan hệ dependency, consumer có thể tải được `reporting-core.jar` mà gặp lỗi `NoClassDefFoundError` khi chạy.

Publisher cần khai báo dependency trong `<dependencies>` với scope thích hợp, ngoài việc quản lý version. Ví dụ:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

Với mô hình này, version có thể được kế thừa từ parent hoặc BOM trong quá trình Maven xây POM hiệu lực. Tuy nhiên, cần **kiểm tra POM thực sự được upload lên Maven Central** để xác nhận consumer nhận được dependency/metadata phù hợp, nhất là khi build dùng Gradle, flatten plugin hoặc plugin công bố sinh POM.

### 12.2. Xác minh bản phát hành từ phía consumer

Một quy trình kiểm tra hữu ích:

1. Xác nhận GAV của release trên Central và tải đúng POM `groupId/artifactId/version` từ Maven Central hoặc mirror được phép.
2. Đọc `<dependencies>` đã xuất bản, kiểm tra scope, optional, exclusions và những phần quản lý version liên quan.
3. Kiểm tra POM có khai parent/BOM nào cần tải để hiểu version hiệu lực.
4. Tạo một dự án consumer sạch, thêm **dependency thực sự** tới artifact vừa phát hành rồi chạy `mvn dependency:tree` và bài kiểm thử tích hợp API chính.
5. So kết quả với graph dự kiến, kiểm tra dependency bị thiếu và phiên bản bắc cầu ngoài ý muốn.
6. Nếu cần bảo đảm nguồn gốc, tiếp tục kiểm tra namespace, POM, SCM, checksum/chữ ký đã xác thực và provenance CI/CD; quản lý version tự nó không phải cơ chế xác thực tác giả.

### 12.3. Vì sao một BOM được công bố lên Central nhưng không kèm nhiều JAR?

BOM là artifact POM chứa quy tắc phối hợp phiên bản; người dùng tải/import BOM để nhận metadata quản lý. Từng thư viện mà BOM nhắc tới vẫn có tọa độ GAV và artifact release riêng. Điều đó giải thích vì sao:

- `com.example.platform:service-bom:2.4.0` có thể là POM artifact hoàn chỉnh dù không chứa JAR code.
- Consumer import BOM mà chưa thêm thư viện vẫn có thể phân giải BOM POM.
- Consumer có thể chỉ dùng một module trong bộ thư viện; không cần kéo tất cả module do BOM quản lý.
- Khi công bố BOM, publisher cần bảo đảm version/tọa độ nó quản lý khớp release thật và được kiểm thử tương thích.

## 13. Những hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Thêm thư viện vào dependencyManagement sẽ tự tải JAR để compile.” | **Sai** | Mục quản lý không tạo dependency trực tiếp |
| “Module con khai dependency nhưng không ghi version vẫn có thể build.” | **Đúng có điều kiện** | Cần version được quản lý phù hợp qua parent/import BOM/effective POM |
| “Import một BOM đồng nghĩa dùng mọi module trong BOM.” | **Sai** | BOM cung cấp các mục quản lý version |
| “Nếu thư viện xuất hiện trong dependency tree thì chắc chắn có dòng khai trực tiếp.” | **Sai** | Nó có thể đến từ dependency bắc cầu |
| “Một mục dependencyManagement không bao giờ ảnh hưởng dependency bắc cầu.” | **Sai** | Quy tắc quản lý có thể kiểm soát version bắc cầu |
| “Khai parent bằng `<modules>` là đủ để mọi module kế thừa parent.” | **Sai** | Aggregation khác inheritance |
| “Version catalog của Gradle tự thêm dependency cho mọi module.” | **Sai** | Catalog cung cấp alias và version, module vẫn cần khai dependency |
| “POM đã công bố trên Central cần được kiểm tra từ góc nhìn consumer.” | **Đúng** | Consumer sử dụng metadata của artifact đã phát hành, có thể khác file ở working tree |

### Một sơ đồ ghi nhớ

```mermaid
flowchart LR
    A["Quản lý version"] -->|"không tạo cạnh"| B["Danh sách quy tắc"]
    C["Khai báo dependency"] --> D["Cạnh trực tiếp"]
    D --> E["Phân giải với quy tắc + metadata"]
    B --> E
    E --> F["Đồ thị thực tế"]
    F --> G["Classpath theo scope/configuration"]
```

## 14. Bài tập và đáp án gợi ý

### Bài 1. Kiểm tra POM trước khi biên dịch

Một POM có:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Người viết Java dùng `StringUtils.isBlank(...)` và gặp lỗi không tìm thấy class. Hãy viết đoạn XML tối thiểu cần bổ sung, giữ version được quản lý.

**Gợi ý:** thêm `<dependencies><dependency>...` với G/A tương ứng, không cần khai version nếu dependency management còn hiệu lực. Sau đó xem `mvn dependency:tree` và chạy `mvn compile`.

### Bài 2. Ba module cùng một parent

Parent quản lý `json-helper:1.0`, `http-client:2.0` và `metrics-core:3.0`. Module A khai trực tiếp `json-helper`, module B khai `http-client`, module C không khai module nào trong ba thư viện. Hỏi những JAR nào được thêm **trực tiếp** vào ba module? Nếu có dependency bắc cầu, có thay đổi cách suy luận không?

**Gợi ý:** A có `json-helper` trực tiếp, B có `http-client` trực tiếp, C không có dependency trực tiếp trong ba thư viện. Bất kỳ module nào cũng có thể nhận thêm thành phần **bắc cầu** khi dependency khác kéo vào; không thể kết luận đồ thị đầy đủ nếu chưa xem POM liên quan và kết quả phân giải.

### Bài 3. BOM và JAR

Ứng dụng import BOM `com.example.platform:service-bom:2.4.0` nhưng không khai `json-helper` hay `http-client` trong `<dependencies>`. Có chắc rằng hai JAR được thêm vào classpath không? Maven có thể cần tải gì để hiểu BOM?

**Gợi ý:** hai JAR không tự được thêm vào classpath. Maven có thể cần tải POM của BOM và các phần POM liên quan để xử lý quy tắc quản lý.

### Bài 4. Dependency bắc cầu bị đổi version

Hai thư viện trực tiếp cùng phụ thuộc `common-utils` nhưng yêu cầu version khác nhau. Project thêm `dependencyManagement` cho `common-utils:2.2.0`. Phần quản lý có thể thay đổi version được chọn không? Nó có tạo thêm dependency trực tiếp không?

**Gợi ý:** có thể ảnh hưởng phiên bản bắc cầu trong đồ thị Maven theo quy tắc quản lý; không tự tạo quan hệ dependency trực tiếp. Xem `mvn dependency:tree`, kiểm thử tương thích API và runtime.

### Bài 5. Gradle version catalog

File `libs.versions.toml` đã định nghĩa alias `commons-lang3`; module Gradle cần dùng `StringUtils`. Chỉ khai alias là đủ chưa? Cần thêm gì?

**Gợi ý:** chưa đủ; module khai `implementation(libs.commons.lang3)` hoặc dependency tương ứng theo configuration cần dùng. Kiểm tra `gradlew dependencies` hoặc `dependencyInsight` trong cấu hình phù hợp.

### Bài 6. POM của thư viện trên Maven Central

Bạn phát hành `reporting-core.jar`, mã sử dụng `commons-lang3` lúc chạy. POM được upload chỉ có Commons Lang trong `dependencyManagement`. Người dùng báo `NoClassDefFoundError`. Cần sửa ở đâu và kiểm chứng bằng cách nào?

**Gợi ý:** phải khai quan hệ trong `<dependencies>` với scope phù hợp, phát hành phiên bản mới theo nguyên tắc release bất biến, rồi thử bằng dự án consumer sạch và dependency tree. Cần kiểm tra POM đã công bố chứ không chỉ file POM trong repository Git.

## 15. Tài liệu tham khảo

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management, dependency mediation, scope, optional và exclusions.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencies`, `dependencyManagement`, parent POM và cấu trúc dự án.
- [Apache Maven — Maven Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): cách xem đồ thị dependency đã phân giải.
- [Apache Maven — Maven Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): xem mô hình POM hiệu lực sau kế thừa/cấu hình.
- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): version constraints và việc chúng không tự thêm dependency.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): Java platform, BOM và các ràng buộc phiên bản.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): alias và cơ chế chia sẻ thông tin phiên bản.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu POM và artifact khi xuất bản thư viện lên Maven Central.

**Điểm cần nhớ:** `dependencyManagement` và BOM quyết định **quy tắc** khi một dependency xuất hiện; `dependencies` và các khai báo tương ứng trong Gradle thể hiện **nhu cầu sử dụng** thư viện. Đồ thị cuối cùng còn phụ thuộc vào quan hệ bắc cầu, scope và luật phân giải. Khi xuất bản hoặc tiêu thụ thư viện trên Maven Central, hãy xác minh cả **POM đã công bố** lẫn **đồ thị dependency thực tế** để bảo đảm artifact cần thiết được đưa vào đúng chỗ và đúng phiên bản.
