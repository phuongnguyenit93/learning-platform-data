# Khai báo dependency bằng tọa độ trong `pom.xml`

Khi phát triển ứng dụng Java hoặc thư viện JVM bằng Maven, ta thường sử dụng lại thư viện xử lý chuỗi, logging, JSON, kiểm thử hoặc một thư viện nội bộ đã được phát hành. Để Maven tìm đúng thư viện và đưa nó vào quá trình biên dịch/chạy, ta **khai báo dependency trong `pom.xml` bằng các tọa độ artifact**. Cách này giúp xác định dự án sử dụng thư viện nào, phiên bản nào và cần nó ở giai đoạn nào.

Bài học thuộc phần **Sử dụng với Maven** trong quy trình dùng và xuất bản thư viện JVM qua Maven Central. Người học sẽ khai báo GAV, theo dõi cách Maven tải JAR và POM, chọn scope, quản lý phiên bản rồi kiểm chứng dependency thực tế của dự án.

Sau bài học, bạn có thể:

- Viết `<dependency>` đúng cấu trúc trong `pom.xml` bằng `groupId`, `artifactId` và `version`.
- Giải thích vai trò của Maven Central, POM phát hành, JAR chính và dependency bắc cầu.
- Lựa chọn `scope` phù hợp và hiểu cách `dependencyManagement` hoặc BOM quản lý phiên bản.
- Dùng các lệnh Maven để kiểm tra dependency, xác định lỗi resolve và xung đột phiên bản.

## 1. `pom.xml` và tọa độ của một thư viện

`pom.xml` là tệp **Project Object Model (POM)** ở thư mục gốc dự án Maven. POM mô tả dự án, plugin, cấu hình build, metadata và các thư viện dự án cần dùng. Một dependency thông thường được nhận diện bằng ba tọa độ **GAV**:

| Trường XML | Ví dụ | Ý nghĩa |
|---|---|---|
| `groupId` | `org.apache.commons` | Nhóm hay namespace của đơn vị phát hành thư viện. |
| `artifactId` | `commons-lang3` | Tên artifact trong nhóm. |
| `version` | `3.14.0` | Phiên bản cụ thể cần sử dụng. |

Có thể viết gọn thành `org.apache.commons:commons-lang3:3.14.0`. Đây là tọa độ của một bản phát hành Apache Commons Lang trên Maven Central.

Phân biệt ba khái niệm:

- `groupId` không nhất thiết trùng tên package Java của thư viện, dù cách đặt tên thường có liên hệ.
- `artifactId` là tên artifact trong repository, không phải tên lớp Java hoặc một phương thức API.
- `version` phải là phiên bản sẵn có trong repository dự án truy cập được, hoặc đã được cài trong kho Maven cục bộ.

Khi **tiêu thụ** một thư viện có sẵn trên Maven Central, ta dùng tọa độ do nhà phát hành công bố. Xác minh quyền sở hữu namespace thuộc về quy trình **xuất bản** artifact; người dùng dependency không cần xác minh lại quyền sở hữu của `groupId`.

## 2. Khai báo dependency trong `pom.xml`

Giả sử tạo dự án Java có tọa độ `com.example:sample-app:1.0.0` và cần thư viện Commons Lang. Tệp `pom.xml` tối giản sau được cấu hình để biên dịch với JDK 17:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>sample-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Ở đây có **hai nhóm tọa độ**:

1. `groupId`, `artifactId`, `version` trực tiếp dưới `<project>` mô tả **dự án đang xây dựng**, tức `com.example:sample-app:1.0.0`.
2. Các trường bên trong `<dependencies><dependency>` mô tả **thư viện mà dự án dùng**, tức `org.apache.commons:commons-lang3:3.14.0`.

Thẻ `<dependencies>` bao bọc danh sách thư viện; mỗi `<dependency>` khai báo một dependency. Viết `<dependency>` trực tiếp dưới `<project>` sẽ sai cấu trúc. Với JAR thông thường, Maven ngầm hiểu `<type>jar</type>` và `<scope>compile</scope>` khi chúng không được ghi, nên ví dụ không cần khai báo thêm hai trường này.

### Dùng thư viện từ mã nguồn Java

Tạo tệp `src/main/java/com/example/app/Main.java`:

```java
package com.example.app;

import org.apache.commons.lang3.StringUtils;

public class Main {
    public static void main(String[] args) {
        System.out.println(StringUtils.isBlank("   ")); // true
    }
}
```

Chạy tại thư mục chứa `pom.xml`:

```sh
mvn clean compile
```

Với JDK 17 và kết nối repository hoạt động bình thường, Maven sẽ giải quyết dependency và biên dịch mã nguồn. Việc biên dịch thành công chứng minh `StringUtils` đã có trên **compile classpath**. Lệnh `mvn clean package` có thể tạo `target/sample-app-1.0.0.jar`, nhưng JAR thông thường **không tự chứa bytecode của Commons Lang**. Để chạy ứng dụng, Commons Lang vẫn phải có trên runtime classpath, trừ khi bạn dùng cách đóng gói có kèm dependency.

## 3. Maven tìm thư viện bằng GAV như thế nào?

Maven có bộ giải quyết dependency (*dependency resolution*). Từ GAV, Maven tra cứu kho cục bộ cùng các kho từ xa theo cấu hình hiệu lực. **Maven Central** thường được cấu hình sẵn trong Maven; không cần thêm `<repository>` riêng nếu chỉ dùng các artifact có sẵn trên Central và không có cấu hình mirror đặc biệt.

```text
pom.xml
   |
   v
org.apache.commons:commons-lang3:3.14.0
   |
   v
Maven Resolver, repositories và mirrors
   |
   +--> Kho cục bộ (.m2/repository): đã có artifact?
   |
   +--> Kho từ xa (ví dụ Maven Central): tải khi cần
   |
   v
Đọc POM phát hành và giải quyết dependency bắc cầu
   |
   v
Đưa JAR chính cùng các dependency cần thiết vào classpath
```

Trên Maven Central, dấu chấm trong `groupId` trở thành dấu `/` của đường dẫn. Với ví dụ này, thư mục phiên bản có dạng:

```text
org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
```

Tệp `.pom` chứa metadata và khai báo các phụ thuộc; tệp `.jar` chứa các lớp đã biên dịch cùng tài nguyên thư viện. Các tệp `-sources.jar` và `-javadoc.jar`, nếu được nhà phát hành cung cấp, hỗ trợ IDE đọc mã nguồn và tài liệu API. Khai báo dependency mặc định vẫn tải **JAR chính** cho biên dịch và runtime.

Maven có thể dùng mirror doanh nghiệp, kho nội bộ hoặc repository riêng theo cấu hình `settings.xml`/POM. Vì thế địa chỉ được tải thực tế không nhất thiết trực tiếp là Maven Central. Chỉ thêm kho ngoài Central khi xác định được nguồn phát hành cần dùng và tin cậy.

### Dependency trực tiếp và dependency bắc cầu

Nếu dự án A khai báo B, còn POM của B khai báo C, Maven có thể tải C như **transitive dependency**:

```text
sample-app (A)
└── library-b (B)      <- khai báo trực tiếp
    └── library-c (C)  <- dependency bắc cầu có thể được kéo theo
```

Phạm vi kéo theo phụ thuộc vào scope, optional, exclusions và thuật toán giải quyết xung đột; không phải mọi dependency của B đều được chuyển sang A.

Nếu các nhánh yêu cầu nhiều phiên bản của cùng một artifact, Maven thực hiện **dependency mediation**. Với các dependency không bị quản lý phiên bản ghi đè, Maven thường chọn phiên bản theo quy tắc đường đi gần dự án nhất (*nearest definition*); khi cùng độ sâu, thứ tự khai báo có thể quyết định. Do đó, phiên bản trong POM của thư viện con chưa chắc là phiên bản cuối cùng nằm trên classpath. Có thể xem kết quả bằng `mvn dependency:tree`.

## 4. `scope` xác định nơi dependency được dùng

Ngoài GAV, `<scope>` ảnh hưởng đến giai đoạn biên dịch, chạy và kiểm thử.

| Scope | Compile classpath chính | Runtime classpath chính | Classpath kiểm thử | Trường hợp sử dụng |
|---|---|---|---|---|
| `compile` (mặc định) | Có | Có | Có | Thư viện mà mã ứng dụng gọi thông thường. |
| `provided` | Có | Không | Có | API do môi trường triển khai dự kiến cung cấp. |
| `runtime` | Không | Có | Có | Thành phần cần khi chạy nhưng không dùng trực tiếp trong mã biên dịch chính. |
| `test` | Không | Không | Có | Thư viện chỉ cần cho mã kiểm thử. |

Ví dụ JUnit Jupiter dành cho test:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Đoạn trên chỉ minh họa khai báo dependency; để phát hiện và thực thi JUnit 5 trong dự án thực tế cần cấu hình plugin kiểm thử tương thích.

`provided` không bảo đảm runtime đã có sẵn thư viện: người triển khai phải tự cung cấp. Đặt thư viện bắt buộc lúc chạy vào `provided` có thể khiến build thành công nhưng báo `ClassNotFoundException` khi chạy. Đặt một thư viện test thành `compile` có thể đưa thêm các thành phần kiểm thử vào classpath ứng dụng không cần thiết.

Maven cũng có `system` và `import` nhưng mục đích khác. `system` dùng đường dẫn JAR cục bộ, làm giảm tính tái lập của dự án và nên tránh. `import` chỉ được dùng trong `<dependencyManagement>` với `<type>pom</type>` để nhập quản lý phiên bản từ BOM.

## 5. Quản lý phiên bản với property và BOM

### Dùng property để đặt tên phiên bản

```xml
<properties>
    <commons-lang3.version>3.14.0</commons-lang3.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>${commons-lang3.version}</version>
    </dependency>
</dependencies>
```

`${commons-lang3.version}` là biểu thức Maven được thay bằng giá trị thuộc tính khi tạo mô hình dự án. Cách này không làm thay đổi GAV cuối cùng, chỉ gom giá trị phiên bản ở một nơi để dễ cập nhật.

### `dependencyManagement` không tự thêm dependency

Trong một POM cha hoặc dự án nhiều module, bạn có thể khai báo phiên bản dùng chung:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Phần này **chỉ quản lý phiên bản**, chưa đưa Commons Lang lên classpath. Module cần dùng thư viện vẫn phải khai báo:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

Khai báo không ghi version này hợp lệ nếu effective POM của module có phiên bản quản lý tương ứng, chẳng hạn thông qua parent POM. Nếu không có, Maven có thể báo lỗi thiếu `'dependencies.dependency.version'`.

### Nhập BOM để đồng bộ một họ thư viện

**Bill of Materials (BOM)** là POM cung cấp danh sách phiên bản được quản lý. Ví dụ sử dụng JUnit BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.10.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

BOM cung cấp phiên bản cho `junit-jupiter`, còn thẻ `<dependency>` mới làm module sử dụng thư viện đó. BOM không tự đưa mọi artifact được quản lý vào classpath.

Để bản build có khả năng tái lập, nên ưu tiên phiên bản phát hành cụ thể hoặc BOM được cố định phiên bản. Maven hỗ trợ version range, nhưng phiên bản được chọn có thể thay đổi khi repository thay đổi. Phiên bản `-SNAPSHOT` dùng cho giai đoạn phát triển, thường được tải từ snapshot repository chuyên biệt chứ không phải kho phát hành Maven Central thông thường.

## 6. Các tùy chọn khác của `<dependency>`

| Thẻ | Giá trị mặc định | Ý nghĩa |
|---|---|---|
| `type` | `jar` | Kiểu artifact; `pom` được dùng cho BOM và một số trường hợp đặc biệt. |
| `classifier` | Không có | Chọn biến thể như `tests`, `sources`, `javadoc` nếu nhà phát hành cung cấp. |
| `optional` | `false` | Khi xuất bản thư viện, `optional=true` làm dependency này không tự truyền tới consumer như phụ thuộc bắt buộc. |
| `exclusions` | Không có | Chặn một dependency bắc cầu trên nhánh đang khai báo. |

Ví dụ sau minh họa cách loại bỏ một phụ thuộc cũ từ một nhánh (GAV `com.example` chỉ là minh họa, cần thay bằng artifact có thật của dự án):

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>old-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

`exclusion` dựa trên `groupId` và `artifactId` của dependency bị chặn trên một nhánh, không tự bổ sung thư viện thay thế. Nếu API của artifact bị loại trừ vẫn cần tại runtime, ứng dụng có thể hỏng.

Với dependency thư viện Java thông thường, **không thêm `<classifier>sources</classifier>` hay `<classifier>javadoc</classifier>` để biên dịch**. Hai biến thể đó phục vụ đọc mã nguồn và tài liệu; JAR chính mới chứa các lớp `.class` mà trình biên dịch/JVM cần.

## 7. Kiểm tra dependency đã được Maven chọn

Chạy tại thư mục dự án:

```sh
mvn -version
mvn clean compile
mvn dependency:tree
```

`mvn -version` cho biết Maven và JDK đang sử dụng; `mvn clean compile` kiểm tra khả năng resolve và biên dịch; `mvn dependency:tree` hiển thị cây phụ thuộc sau khi Maven giải quyết phiên bản. Muốn chỉ xem Commons Lang:

```sh
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
```

Để xem POM sau khi Maven kết hợp parent, profiles và quản lý dependency:

```sh
mvn help:effective-pom
```

Hai lệnh `dependency:tree` và `help:effective-pom` gọi Maven plugin; lần chạy đầu có thể cần tải plugin từ repository. Khi đánh giá kết quả, cần phân biệt dependency **được khai báo trực tiếp** với dependency **bắc cầu**, cũng như phiên bản **được yêu cầu** với phiên bản **thực tế được chọn**.

### Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
`Could not find artifact` | GAV sai, phiên bản chưa phát hành hoặc repository không chứa artifact | Đối chiếu tọa độ với nguồn phát hành và cấu hình repository. |
`dependencies.dependency.version is missing` | Thiếu version và không có version trong `dependencyManagement` hiệu lực | Ghi phiên bản trực tiếp hoặc quản lý qua parent/BOM. |
`package ... does not exist` | Thiếu dependency trên compile classpath, sai scope hoặc import Java không chính xác | Xem `scope`, `dependency:tree` và tên package API. |
`ClassNotFoundException` hoặc `NoClassDefFoundError` khi chạy | Artifact không có trên runtime classpath, bị exclusion hoặc khai báo sai scope | Kiểm tra runtime classpath, scope và cách chạy/đóng gói. |
`Could not transfer artifact` | Mạng, proxy/mirror, TLS hoặc xác thực repository có lỗi | Kiểm tra kết nối và `settings.xml`, đặc biệt với kho riêng. |
IDE dùng phiên bản khác mong đợi | Parent/BOM hoặc dependency mediation chọn phiên bản khác | Kiểm tra `help:effective-pom` và `dependency:tree`. |

Nếu Maven đang dùng chế độ offline (`-o`), nó chỉ sử dụng artifact đã có trong kho cục bộ. `mvn -U clean compile` có thể buộc Maven kiểm tra lại cập nhật snapshot/metadata và một số kết quả resolve đã cache, nhưng **không sửa được tọa độ sai hoặc artifact chưa được phát hành**. Tránh xóa toàn bộ cache Maven khi chưa xác định được nguyên nhân.

## 8. Quy trình sử dụng thư viện từ Maven Central

1. **Chọn artifact chính xác.** Dựa vào tài liệu phát hành hoặc trang Maven Central để lấy `groupId`, `artifactId`, `version` đã công bố và kiểm tra khả năng tương thích với JDK.
2. **Khai báo dependency.** Thêm `<dependency>` vào `<dependencies>`; chọn scope theo thời điểm cần thư viện; nếu dự án có parent/BOM thì dùng nguồn quản lý phiên bản thống nhất.
3. **Biên dịch và kiểm thử.** Chạy `mvn clean compile`, sau đó chạy test và các kiểm tra phù hợp với thay đổi thực tế.
4. **Kiểm tra cây phụ thuộc.** Xem `mvn dependency:tree` để phát hiện dependency bắc cầu, xung đột phiên bản và artifact không mong muốn.
5. **Kiểm tra runtime.** Đảm bảo thư viện cần chạy có trên runtime classpath hoặc trong bản đóng gói của ứng dụng; ghi nhận version để truy xuất nguồn gốc bản build.

Quy trình này cũng liên quan trực tiếp đến người **xuất bản** thư viện lên Maven Central: POM phát hành chứa dependency chính xác sẽ giúp dự án consumer tự động resolve các phụ thuộc phù hợp. Ngược lại, việc ghi sai tọa độ, scope hoặc phiên bản trong POM có thể làm consumer gặp lỗi dù bản JAR chính đã được ký và phát hành.

## 9. Bài tập tự kiểm tra

**Bài 1.** Xét khai báo:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Dự án muốn gọi `StringUtils.isBlank(...)` trong `src/main/java`. Nếu không có phiên bản được quản lý, có **hai lỗi**: thiếu `version` và dùng `test` scope nên lớp không có trên compile classpath chính. Khai báo sửa:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

**Bài 2.** Parent POM có `dependencyManagement` cho Commons Lang nhưng module không khai báo `<dependency>`. Module tự động có thể gọi `StringUtils` không? **Không**. `dependencyManagement` quản lý phiên bản; module phải thực sự khai báo dependency.

**Bài 3.** Dự án A khai báo B, B phụ thuộc C. C được gọi là gì đối với A? **Dependency bắc cầu**. Dùng `mvn dependency:tree` để xem liệu C được kéo vào và phiên bản nào được chọn.

Việc sử dụng Maven Central bắt đầu từ khai báo GAV chính xác trong `pom.xml`, rồi kiểm tra cả **scope, phiên bản được resolve và các dependency bắc cầu**. Khi nắm vững các bước này, bạn có thể giải thích vì sao một thư viện xuất hiện trên classpath, nó được lấy từ kho nào và được dùng trong giai đoạn nào của vòng đời build.
