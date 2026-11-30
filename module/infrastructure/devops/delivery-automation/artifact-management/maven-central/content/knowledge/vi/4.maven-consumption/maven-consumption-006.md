# Quản lý phiên bản bằng `dependencyManagement` và BOM trong Maven

Trong một ứng dụng JVM, các thư viện thường có quan hệ phụ thuộc lẫn nhau. Nếu từng module tự chọn phiên bản cho cùng một thư viện, bản build có thể xuất hiện những phiên bản không đồng nhất, gây xung đột API hoặc khiến việc nâng cấp mất nhiều công sức. Maven cung cấp hai cơ chế liên quan chặt chẽ: **`dependencyManagement`** để tập trung quy tắc quản lý phụ thuộc và **BOM (Bill of Materials)** để đóng gói các quy tắc phiên bản thành một POM có thể chia sẻ.

Khi sử dụng thư viện từ Maven Central, nắm đúng hai cơ chế này giúp một nhóm kiểm soát tọa độ GAV, phân phối bộ phiên bản đã kiểm tra và xác minh chính xác tập dependency mà bản build sử dụng. Đây cũng là nền tảng để tạo BOM riêng rồi xuất bản cùng các thư viện JVM qua Maven và CI/CD.

## 1. Tại sao cần quản lý phiên bản tập trung?

Giả sử hệ thống có ba module Maven: `order-api`, `order-worker` và `order-admin`. Cả ba đều sử dụng thư viện `com.example.tools:json-core`, nhưng theo thời gian có thể xuất hiện:

```text
order-api    -> com.example.tools:json-core:1.6.0
order-worker -> com.example.tools:json-core:1.5.2
order-admin  -> com.example.tools:json-core:1.6.0
```

Các tọa độ trên chỉ là **ví dụ giả định**, không khẳng định hiện có trên Maven Central. Những module được build riêng có thể vẫn chạy, nhưng phiên bản thiếu nhất quán làm việc nâng cấp, tích hợp và điều tra lỗi khó hơn.

Nhóm có thể quyết định dùng `json-core:1.6.0` và ghi phiên bản đó ở một nơi. Thay vì sửa nhiều thẻ `<version>`, dự án dùng `<dependencyManagement>` để xác định phiên bản mặc định cho những dependency phù hợp. Nếu nhiều dự án khác nhau cần chung một bộ phiên bản, nhóm có thể phát hành một **BOM POM** để các dự án cùng nhập.

Điểm cốt lõi:

- `<dependencies>`: khai báo **dự án thực sự phụ thuộc vào thư viện nào**.
- `<dependencyManagement>`: quy định **các giá trị sẽ áp dụng cho dependency tương ứng**, như version, scope, exclusions, khi chúng được Maven giải quyết.
- BOM: một POM chứa `dependencyManagement` để **nhiều dự án cùng dùng một danh mục phiên bản**. Bản thân việc import BOM không tự thêm toàn bộ thư viện trong danh mục vào classpath.

## 2. Cơ chế `dependencyManagement` trong Maven

Xét một `pom.xml` của ứng dụng:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.app</groupId>
    <artifactId>order-api</artifactId>
    <version>1.0.0</version>

    <properties>
        <json-core.version>1.6.0</json-core.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>json-core</artifactId>
                <version>${json-core.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>json-core</artifactId>
        </dependency>
    </dependencies>
</project>
```

Maven lấy phiên bản `1.6.0` từ `dependencyManagement` cho dependency `com.example.tools:json-core` trong `dependencies`. Ở chỗ sử dụng, không cần khai báo lại `<version>`.

Nếu xóa hẳn khối `<dependencies>` khỏi ví dụ, mục `json-core` **không tự trở thành dependency trực tiếp** chỉ vì xuất hiện trong `dependencyManagement`. Một danh mục có thể quản lý hàng chục thư viện, nhưng module thực tế chỉ dùng một vài thư viện trong số đó.

### `dependencyManagement` có thể quản lý gì?

Các mục quản lý thường cung cấp `version`; ngoài ra Maven có thể áp dụng những thông tin như `scope`, `optional`, `exclusions` khi phù hợp. Trong thực hành quản lý phiên bản, nên ghi rõ mục tiêu và tránh đưa các thiết lập không cần thiết vào một BOM dùng chung, vì chúng có thể ảnh hưởng đến những dự án tiêu thụ.

Quy tắc khớp một dependency không chỉ xét tên: Maven phân biệt `groupId`, `artifactId`, `type` và `classifier` (với `type=jar` và không có `classifier` là dạng thường gặp). Vì vậy, một mục quản lý JAR thông thường không nhất thiết áp dụng cho artifact có `type` hoặc `classifier` khác.

### Không nhầm với `pluginManagement`

`dependencyManagement` quản lý **project dependencies**; `pluginManagement` quản lý cấu hình và phiên bản **Maven build plugins**. Khai báo một plugin trong `dependencyManagement` không có nghĩa bạn đã quản lý phiên bản plugin dùng ở `<build><plugins>`.

## 3. BOM là gì và vì sao dùng được qua Maven Central?

**BOM (Bill of Materials)** trong Maven thường là một artifact với `packaging=pom`. Nó liệt kê những phiên bản thư viện được đề xuất hoặc đã được kiểm tra để sử dụng cùng nhau trong `dependencyManagement`. Ví dụ một nhóm phát hành ba module:

```text
com.example.platform:platform-bom:1.8.0
com.example.tools:json-core:1.6.0
com.example.tools:http-core:2.3.1
com.example.tools:auth-core:3.1.0
```

BOM có tọa độ GAV riêng là `com.example.platform:platform-bom:1.8.0`. **Phiên bản BOM `1.8.0` không bắt buộc trùng với phiên bản của các thư viện nó quản lý**. Nhà phát hành quyết định chính sách đánh version BOM, chẳng hạn tăng BOM version khi danh mục phiên bản thay đổi.

Một POM BOM tối giản:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>1.8.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>json-core</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>http-core</artifactId>
                <version>2.3.1</version>
            </dependency>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>auth-core</artifactId>
                <version>3.1.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Đây chỉ là cấu trúc minh họa. Để phát hành BOM thực tế lên Maven Central, POM còn cần metadata bắt buộc, thông tin giấy phép, nhà phát triển, SCM và các điều kiện phát hành/ký artifact theo quy trình hiện hành.

Vì BOM có `packaging=pom`, khi tra cứu trên Maven Central, thông thường cần kiểm tra tệp `.pom` của nó. **Không có JAR `platform-bom-1.8.0.jar` là điều bình thường**, không chứng tỏ BOM phát hành sai.

## 4. Cách import BOM vào dự án tiêu thụ

Một ứng dụng Maven có thể import BOM bằng cách đặt dependency với **`type=pom`** và **`scope=import`** trong `dependencyManagement`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.app</groupId>
    <artifactId>order-service</artifactId>
    <version>1.0.0</version>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>platform-bom</artifactId>
                <version>1.8.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>json-core</artifactId>
        </dependency>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>http-core</artifactId>
        </dependency>
    </dependencies>
</project>
```

Sau khi import thành công, các dependency trong ví dụ được quản lý như sau:

| Dependency trực tiếp | Phiên bản lấy từ BOM | Có tham gia dependency graph? |
| --- | --- | --- |
| `com.example.tools:json-core` | `1.6.0` | Có, vì được khai báo trong `dependencies`. |
| `com.example.tools:http-core` | `2.3.1` | Có, vì được khai báo trong `dependencies`. |
| `com.example.tools:auth-core` | `3.1.0` | Không tự được thêm vào, dù đã được BOM quản lý. |

Chú ý:

1. `import` là scope đặc biệt dành cho dependency kiểu POM **bên trong `dependencyManagement`**. Đặt BOM như một dependency thông thường của ứng dụng không thực hiện thao tác import danh mục phiên bản.
2. Dự án tiêu thụ phải truy cập được repository chứa BOM POM, đồng thời repository chứa các thư viện được quản lý. BOM trên Maven Central có thể được lấy qua cấu hình Maven Central mặc định hoặc mirror được dự án cho phép.
3. BOM chỉ cung cấp phiên bản cho những tọa độ có mục quản lý phù hợp. Dependency không được quản lý vẫn cần version trực tiếp hoặc nguồn quản lý khác.
4. Bản BOM đưa ra danh sách các version phối hợp với nhau; bản thân BOM không thể đảm bảo mọi cách kết hợp API đều tương thích. Nhà phát hành và nhóm sử dụng cần kiểm thử tập phiên bản đó.

### Đường đi từ BOM đến bản JAR

```mermaid
flowchart TD
    A["POM của ứng dụng"] --> B["Import platform-bom:1.8.0"]
    B --> C["dependencyManagement của BOM"]
    A --> D["dependencies: json-core, http-core"]
    C --> E["Áp phiên bản được quản lý"]
    D --> E
    E --> F["Giải dependency graph và tải POM/JAR"]
```

Sơ đồ cho thấy BOM xác định quy tắc chọn version, còn `dependencies` xác định thư viện mà ứng dụng muốn sử dụng.

## 5. BOM và Parent POM: hai cách chia sẻ cấu hình

Maven có hai cơ chế dùng lại cấu hình quản lý phụ thuộc:

| Tiêu chí | Parent POM | BOM được import |
| --- | --- | --- |
| Quan hệ | POM con khai báo `<parent>` để kế thừa cấu hình. | Dự án import BOM trong `dependencyManagement`. |
| Nội dung chia sẻ | Có thể gồm properties, repositories, plugins, pluginManagement, dependencyManagement và nhiều cấu hình khác. | Chủ yếu chia sẻ **danh mục dependencyManagement**. |
| Số lượng | Mỗi module chỉ có **một parent trực tiếp**. | Có thể import nhiều BOM. |
| Mức độ phụ thuộc cấu trúc build | Tạo quan hệ kế thừa POM giữa các dự án. | Không cần cùng parent hay cùng cây module. |
| Phù hợp khi | Nhóm muốn chuẩn hóa toàn bộ quy trình build của các module liên quan. | Muốn công bố tập phiên bản thư viện cho nhiều dự án độc lập. |

Ví dụ một parent POM có:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.libs</groupId>
            <artifactId>shared-api</artifactId>
            <version>4.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

POM con kế thừa parent có thể khai báo `org.example.libs:shared-api` mà không cần version; Maven sẽ lấy phiên bản được kế thừa. Tuy nhiên, một thư viện bên ngoài muốn dùng cùng bộ phiên bản mà **không muốn kế thừa toàn bộ quy tắc build** có thể chọn BOM nhập bằng `scope=import`.

Trong dự án nhiều module, parent và BOM có thể kết hợp: parent quản lý plugin và cấu hình build, đồng thời import một BOM để áp dụng bộ phiên bản thư viện.

## 6. Quy tắc chọn phiên bản và thứ tự ưu tiên

Đây là phần dễ nhầm vì Maven có cả quản lý version lẫn giải xung đột phiên bản phụ thuộc bắc cầu.

### 6.1. Version khai báo trực tiếp và version được quản lý

Giả sử BOM quản lý `com.example.tools:json-core:1.6.0`.

```xml
<dependencies>
    <dependency>
        <groupId>com.example.tools</groupId>
        <artifactId>json-core</artifactId>
        <version>1.5.0</version>
    </dependency>
</dependencies>
```

Dependency trực tiếp ở đây **đã khai báo version `1.5.0`**, nên Maven không thay nó bằng `1.6.0` từ BOM chỉ vì đã import BOM. Muốn dùng version được quản lý, bỏ `<version>` ở khai báo trực tiếp.

Ngược lại:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.tools</groupId>
        <artifactId>json-core</artifactId>
    </dependency>
</dependencies>
```

Khai báo này có thể lấy `1.6.0` từ BOM, miễn là BOM được import thành công và mục quản lý khớp tọa độ.

### 6.2. `dependencyManagement` ảnh hưởng đến phụ thuộc bắc cầu

Giả sử ứng dụng phụ thuộc vào `feature-client`, và thư viện này kéo theo `json-core:1.5.0`:

```text
order-service
└── feature-client:2.0.0
    └── json-core:1.5.0
```

Khi POM của `order-service` quản lý `json-core:1.6.0`, Maven có thể sử dụng phiên bản được quản lý `1.6.0` cho dependency bắc cầu phù hợp. Do đó, **dependencyManagement của dự án tiêu thụ có ưu tiên trong quản lý version đối với những dependency bắc cầu thuộc phạm vi của nó**.

Nếu không có quy tắc quản lý áp dụng, Maven sử dụng cơ chế *dependency mediation* để giải xung đột, thường là **nearest definition**: bản nằm gần project gốc nhất trong dependency tree được chọn. Khi hai bản nằm ở cùng độ sâu, thứ tự khai báo có thể quyết định phiên bản thắng. Không nên dựa vào các quy tắc này để mặc nhiên có bản mới nhất.

Quy tắc quản lý version không đảm bảo thư viện bắc cầu sẽ tương thích với version được áp dụng. Ví dụ `feature-client:2.0.0` có thể dùng API chỉ có trong `json-core:1.5.0` hoặc không tương thích với `1.6.0`; phải kiểm tra thực tế.

### 6.3. Thứ tự khi có nhiều BOM

Ví dụ `base-bom` và `team-bom` cùng quản lý `json-core` với hai version khác nhau:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>base-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>team-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Đối với các mục trùng nhau được nhập từ nhiều BOM, Maven ưu tiên **mục xuất hiện từ BOM được import trước**. Để chủ động ghi đè một phiên bản, cách rõ ràng là khai báo mục `dependencyManagement` tường minh ở POM của dự án tiêu thụ thay vì hy vọng BOM import sau sẽ thắng.

Ví dụ ghi đè tường minh:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>json-core</artifactId>
            <version>1.7.0</version>
        </dependency>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>base-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Ở ví dụ này, mục quản lý trực tiếp của `json-core` trong POM tiêu thụ có thể ưu tiên `1.7.0`, kể cả khi `base-bom` quản lý version khác. Với cấu hình có parent POM, nhiều BOM và profile, hãy xem **effective POM** để xác nhận kết quả thay vì suy luận từ một mảnh XML.

### Bảng tóm tắt hành vi

| Tình huống | Version thường được áp dụng |
| --- | --- |
| Dependency trực tiếp ghi rõ `<version>1.5.0</version>`; BOM quản lý `1.6.0`. | `1.5.0` cho khai báo trực tiếp đó. |
| Dependency trực tiếp bỏ `<version>`; BOM quản lý `1.6.0`. | `1.6.0`. |
| Dependency bắc cầu `1.5.0`; POM tiêu thụ quản lý `1.6.0`. | `1.6.0` nếu quy tắc quản lý áp dụng cho dependency đó. |
| Hai BOM import cùng quản lý một tọa độ, không có khai báo trực tiếp ghi đè. | Mục quản lý của BOM được import trước thường thắng. |
| Không có BOM, parent hay mục quản lý version phù hợp cho dependency trực tiếp thiếu version. | Build không có version hợp lệ để giải và Maven báo lỗi khi xử lý POM. |

## 7. Kiểm chứng kết quả quản lý version trong dự án

Hãy luôn xác minh Maven thực sự sử dụng phiên bản nào, vì ngoài POM đang mở còn có parent, profile, BOM khác, cấu hình mirror và dependency bắc cầu.

### 7.1. Xem effective POM

Chạy trong thư mục có `pom.xml`:

```bash
mvn help:effective-pom
```

Kết quả thể hiện mô hình POM sau khi Maven xử lý kế thừa và các thành phần cấu hình liên quan. Kiểm tra mục `dependencyManagement` của `json-core`, cùng vị trí import BOM và những cấu hình parent/profile có thể tác động.

Nếu muốn lưu ra tệp khi tự thực hành:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

Tệp `effective-pom.xml` là đầu ra kiểm chứng ở môi trường thực hành, không phải tệp cần phát hành lên Maven Central. Trong một dự án reactor nhiều module, effective POM là theo từng module; cần kiểm tra đúng module mục tiêu.

### 7.2. Xem cây dependency đã giải

```bash
mvn dependency:tree
```

Ví dụ kết quả đã giản lược:

```text
com.example.app:order-service:jar:1.0.0
├── com.example.tools:json-core:jar:1.6.0:compile
└── com.example.tools:http-core:jar:2.3.1:compile
```

Đây là **đầu ra minh họa**, không phải kết quả chạy Maven thực tế. Nó giúp phân biệt rõ hai điều: BOM quyết định một số version, còn cây dependency cho biết những thư viện đã được giải và scope sử dụng.

Có thể lọc cây theo thư viện:

```bash
mvn dependency:tree -Dincludes=com.example.tools:json-core
```

Nếu dùng PowerShell hoặc môi trường có quy tắc truyền ký tự đặc biệt, điều chỉnh cú pháp quote khi cần. Các lệnh yêu cầu Maven và môi trường build hoạt động; dependency resolution có thể thất bại do mạng, repository, credentials hoặc mirror ngay cả khi GAV đúng.

### 7.3. Phân biệt ba nguồn kiểm tra

| Nguồn | Trả lời câu hỏi nào? |
| --- | --- |
| POM nguồn (`pom.xml`) | Nhóm đã **khai báo** parent, BOM, mục quản lý và dependency gì? |
| Effective POM | Maven đang nhận **cấu hình quản lý nào** sau khi xử lý mô hình POM? |
| Dependency tree | Module thực tế đang **giải ra những dependency và phiên bản nào**? |

Đối với yêu cầu truy vết artifact, kiểm tra thêm POM của BOM và các JAR tương ứng tại repository để biết chính xác phiên bản nào đã được công bố. Không xem kết quả tìm kiếm tên thư viện trên Central là bằng chứng đủ cho cả quá trình resolution.

## 8. Phát hành BOM để các dự án dùng chung qua Maven Central

Một đội phát triển nhiều thư viện JVM có thể xuất bản BOM như một artifact độc lập. Quy trình đề xuất:

1. **Chọn tọa độ BOM ổn định.** Chẳng hạn `com.example.platform:platform-bom:1.8.0`; `groupId` phải thuộc namespace mà nhóm được phép xuất bản.
2. **Chọn bộ phiên bản đã kiểm tra.** Liệt kê GAV các module dùng chung; xác minh các version này thực sự có thể tải từ repository đích và hoạt động cùng nhau.
3. **Tạo BOM POM với `packaging=pom`.** Đặt mục quản lý trong `dependencyManagement`, bảo đảm không vô tình thêm chúng thành dependencies của chính BOM.
4. **Hoàn thiện metadata release.** Bổ sung tên/mô tả, URL dự án, license, developer, SCM và các thành phần theo yêu cầu phát hành Maven Central hiện hành; chuẩn bị chữ ký và thông tin xác thực theo kênh xuất bản.
5. **Xuất bản một BOM version mới** khi thay đổi tập phiên bản. Không ghi đè nội dung một release đã công bố cùng GAV.
6. **Xác minh repository.** Ví dụ BOM trên có đường dẫn POM dự kiến là `com/example/platform/platform-bom/1.8.0/platform-bom-1.8.0.pom`. Không đợi thấy JAR vì `packaging=pom`.
7. **Thử tiêu thụ độc lập.** Tạo ứng dụng Maven nhỏ import BOM, khai báo ít nhất một dependency bỏ `<version>`, chạy `mvn help:effective-pom`, `mvn dependency:tree` và bộ test liên quan.
8. **Công bố hướng dẫn nâng cấp.** Ghi phiên bản BOM, danh sách các thư viện được thay đổi và những điểm có thể không tương thích khi ứng dụng nâng cấp.

Trong CI/CD, một bản release BOM có thể được kiểm tra bằng cách tạo một project Maven thử nghiệm và giải dependency theo GAV đã khai báo. Điều này giúp phát hiện BOM có tọa độ sai, quản lý một phiên bản chưa phát hành hoặc thiếu repository cần thiết.

### Khi phát hành BOM và thư viện cùng đợt

Nếu BOM quản lý những thư viện do nhóm mới xây dựng, hãy bảo đảm **các version được BOM tham chiếu đã sẵn sàng tại kho mà người tiêu thụ sẽ truy cập** trước khi thông báo bộ phiên bản hoàn chỉnh. Quá trình phát hành có thể gồm các bước xây dựng, ký, đưa lên kho, xác minh và thử tiêu thụ; không nên coi việc upload POM thành công là đủ để khẳng định cả bộ BOM có thể sử dụng.

## 9. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân điển hình | Cách xử lý |
| --- | --- | --- |
| Đã import BOM nhưng dependency vẫn báo thiếu version. | BOM không quản lý đúng GAV, `type`/`classifier` không khớp hoặc import sai vị trí. | Kiểm tra tọa độ, `type=pom`, `scope=import` trong `dependencyManagement` và effective POM. |
| Không thấy thư viện trong cây dependency dù BOM có liệt kê. | `dependencyManagement` chỉ quản lý, không tự thêm dependency. | Thêm thư viện cần dùng vào `dependencies`. |
| BOM quản lý version mới nhưng cây dependency vẫn là bản cũ. | Dependency trực tiếp ghi version cũ, parent/profile hoặc cấu hình quản lý khác tác động. | Kiểm tra `<version>` trực tiếp, effective POM và dependency tree. |
| Một BOM được import sau không ghi đè BOM trước. | Các BOM cùng quản lý một tọa độ; thứ tự import có ý nghĩa. | Ghi mục quản lý trực tiếp trong POM tiêu thụ nếu muốn override chủ động. |
| Maven báo không tải được BOM POM. | Sai GAV, chưa phát hành, repository/mirror thiếu hoặc lỗi quyền truy cập. | Đối chiếu URL POM và cấu hình repository, `settings.xml`. |
| Tìm BOM trên Central nhưng không có `.jar`. | BOM thuộc loại POM. | Kiểm tra `.pom` theo GAV và metadata phát hành. |
| Nâng BOM version làm hỏng build/runtime. | BOM mới thay đổi nhiều phiên bản có thể gây xung đột API/binary. | Xem thay đổi version, chạy test và kiểm tra dependency tree trước khi merge/release. |
| Thêm BOM mà version của plugin vẫn không đổi. | `dependencyManagement` không quản lý Maven build plugin. | Dùng `pluginManagement` hoặc cấu hình plugin thích hợp. |

Khi gỡ lỗi, nên đi theo thứ tự **GAV và vị trí import → effective POM → dependency tree → repository → thử nghiệm tương thích**. Trình tự này giúp phân biệt vấn đề cấu hình quản lý phiên bản với vấn đề tải artifact và lỗi runtime.

## 10. Bài tập thực hành

### Bài tập 1: BOM có tự tải mọi thư viện không?

Một BOM quản lý `json-core:1.6.0`, `http-core:2.3.1` và `auth-core:3.1.0`. Dự án import BOM nhưng `dependencies` chỉ khai báo `json-core` không có version.

**Câu hỏi:** Những mục nào trong danh sách trên chắc chắn trở thành dependency **trực tiếp** do các khai báo hiện có?

**Đáp án:** Chỉ `json-core`. Hai module còn lại được quản lý phiên bản nhưng không tự trở thành dependency trực tiếp. Chúng vẫn có thể xuất hiện trong cây thực tế nếu được kéo vào theo quan hệ bắc cầu của những dependency đã khai báo, vì vậy cần xem `dependency:tree` để biết tập phụ thuộc cuối cùng.

### Bài tập 2: Version trực tiếp hay BOM?

BOM quản lý `json-core:1.6.0`, nhưng `dependencies` của ứng dụng khai báo:

```xml
<dependency>
    <groupId>com.example.tools</groupId>
    <artifactId>json-core</artifactId>
    <version>1.5.0</version>
</dependency>
```

**Câu hỏi:** Maven dùng phiên bản trực tiếp nào và sửa thế nào để dùng version từ BOM?

**Đáp án:** Khai báo trực tiếp dùng `1.5.0`. Muốn Maven dùng `1.6.0` theo BOM, bỏ thẻ `<version>1.5.0</version>` ở dependency trực tiếp, với điều kiện không có quy tắc quản lý khác ghi đè.

### Bài tập 3: Hai BOM cùng quản lý một thư viện

`base-bom` quản lý `http-core:2.1.0`, `team-bom` quản lý `http-core:2.3.1`. Dự án import `base-bom` trước rồi `team-bom`, không có mục quản lý trực tiếp cho `http-core`.

**Câu hỏi:** Version nào được ưu tiên giữa hai BOM? Làm gì nếu nhóm muốn `2.3.1` một cách rõ ràng?

**Đáp án:** Với mục trùng nhau từ hai BOM, bản từ `base-bom` được ưu tiên theo thứ tự import, tức `2.1.0` trong ví dụ. Để quản lý tường minh `2.3.1`, thêm mục `http-core:2.3.1` ngay trong `dependencyManagement` của dự án; sau đó xác nhận bằng effective POM và dependency tree.

### Bài tập 4: Kiểm chứng BOM vừa phát hành

Giả sử đội phát hành `com.example.platform:platform-bom:1.8.0` lên Maven Central.

**Câu hỏi:** Nêu hai mức kiểm chứng cần làm trước khi thông báo cho các nhóm tiêu thụ.

**Đáp án:** (1) Kiểm tra POM của BOM theo đường dẫn repository của đúng GAV và xác minh các phiên bản được quản lý; (2) trong một dự án Maven độc lập, import BOM, khai báo thư viện bỏ version, chạy `mvn help:effective-pom` và `mvn dependency:tree`, rồi thực thi test để xác nhận bộ thư viện hoạt động.

Quản lý phiên bản có hiệu quả khi nhóm **phân biệt được việc chọn version với việc thêm dependency**, kiểm tra kết quả bằng công cụ build và công bố một BOM ổn định để các dự án dùng chung. Khi đó, GAV của mỗi thư viện và GAV của BOM đều có thể được truy vết, kiểm chứng và nâng cấp có kiểm soát trong chuỗi phát hành JVM lên Maven Central.
