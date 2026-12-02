# Quản lý phiên bản bằng Spring Boot BOM hoặc Spring Data BOM

Trong module **SPRING_DATA_KEY_VALUE**, ứng dụng làm việc với Spring Data KeyValue thông qua entity, keyspace, `KeyValueTemplate` và repository. Để các API này hoạt động ổn định, những thư viện Spring liên quan cần có các phiên bản tương thích. Khi dự án dùng nhiều module Spring Data, khai báo phiên bản riêng cho từng dependency dễ dẫn đến việc các module thuộc những release train khác nhau.

BOM (Bill of Materials) giải quyết vấn đề quản lý phiên bản tập trung. Thay vì gắn version vào từng dependency, dự án nhập một BOM để nhận bộ phiên bản đã được quản lý, sau đó chỉ khai báo những thư viện thực sự cần dùng. Với ứng dụng Spring Boot, lựa chọn thông thường là **Spring Boot BOM**. Với ứng dụng dùng Spring Data mà không dựa trên Spring Boot để quản lý dependency, có thể dùng **Spring Data BOM**.

## 1. BOM quản lý điều gì?

BOM là một POM Maven có phần `dependencyManagement` mô tả phiên bản của các thư viện. Khi một dự án import BOM, các dependency được BOM quản lý có thể được khai báo mà không cần chỉ định version ở từng nơi.

Ví dụ, thay vì khai báo phiên bản riêng cho từng module:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
        <version>...</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
        <version>...</version>
    </dependency>
</dependencies>
```

Ta import một BOM rồi bỏ version khỏi các dependency được BOM quản lý. Nhờ vậy, các module Spring Data có thể được giữ cùng một release train thay vì vô tình trộn các phiên bản khác nhau.

Một điểm cần nhớ: BOM **quản lý phiên bản**, không tự thêm tất cả thư viện vào classpath. Dự án vẫn phải khai báo `spring-data-keyvalue` hoặc module cần sử dụng trong phần `dependencies`.

## 2. Phân biệt Spring Boot BOM và Spring Data BOM

### Spring Boot BOM

Spring Boot BOM có tọa độ Maven:

```text
org.springframework.boot:spring-boot-dependencies
```

BOM này quản lý một tập hợp rộng các dependency mà ứng dụng Spring Boot thường dùng, bao gồm Spring Framework, các module Spring Data và nhiều thư viện tích hợp khác. Bộ phiên bản được lựa chọn để hoạt động cùng release của Spring Boot.

Vì vậy, nếu dự án là ứng dụng Spring Boot, dùng Spring Boot BOM thường là cách đơn giản và nhất quán nhất. Dự án nhận được bộ phiên bản tương thích với Spring Boot đang chọn, thay vì phải tự ghép phiên bản Spring Framework, Spring Data và các thư viện liên quan.

### Spring Data BOM

Spring Data BOM có tọa độ Maven:

```text
org.springframework.data:spring-data-bom
```

BOM này quản lý phiên bản của các module thuộc hệ sinh thái Spring Data theo cùng một release train, trong đó có `spring-data-keyvalue`. Nó phù hợp khi xây dựng ứng dụng hoặc thư viện Spring Data độc lập, chẳng hạn ứng dụng không dùng Spring Boot làm nền tảng quản lý dependency.

Spring Data BOM tập trung vào các module Spring Data. Dự án vẫn cần quản lý Spring Framework, logging, JSON và những thư viện ngoài phạm vi BOM này bằng cơ chế tương ứng.

| Tình huống | BOM nên chọn | Lý do |
|---|---|---|
| Ứng dụng Spring Boot sử dụng Spring Data KeyValue | Spring Boot BOM | Nhận bộ phiên bản đã được Spring Boot kiểm thử và quản lý cùng nhau |
| Ứng dụng không dùng Spring Boot nhưng dùng nhiều module Spring Data | Spring Data BOM | Giữ các module Spring Data cùng release train |
| Dự án nhiều module Maven có chung nền tảng Spring Boot | Import Spring Boot BOM ở POM cha | Các module con dùng chung một nguồn quản lý phiên bản |
| Thư viện độc lập cần tích hợp Spring Data | Spring Data BOM, cùng cơ chế quản lý các dependency còn lại | Không buộc người dùng thư viện phải theo một release Spring Boot cụ thể |

Không nên import đồng thời hai BOM chỉ vì dự án có cả Spring Boot và Spring Data. Spring Boot BOM đã quản lý các phiên bản Spring Data phù hợp với release Boot. Nếu cố tình ghi đè phiên bản Spring Data bằng một release train khác, cần xác minh tương thích và hiểu rõ dependency nào sẽ được chọn.

## 3. Cấu hình với Maven

### Dùng Spring Boot parent

Nếu dự án có thể kế thừa từ `spring-boot-starter-parent`, parent này đã cung cấp dependency management dựa trên Spring Boot BOM cùng nhiều cấu hình Maven mặc định của Spring Boot.

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

Thay `3.x.y` bằng phiên bản Spring Boot cụ thể mà dự án đã chọn. Vì parent đã quản lý phiên bản dependency, khai báo `spring-data-keyvalue` không cần có phần tử `version`.

### Import Spring Boot BOM khi đã có parent khác

Một dự án doanh nghiệp có thể phải kế thừa POM cha nội bộ. Maven chỉ cho phép một parent trực tiếp, nhưng dự án vẫn có thể import Spring Boot BOM trong `dependencyManagement`:

```xml
<properties>
    <spring-boot.version>3.x.y</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

Thay `3.x.y` bằng phiên bản Spring Boot cụ thể. Cách import BOM giúp dự án dùng dependency management của Spring Boot mà vẫn giữ được parent nội bộ. Tuy nhiên, nó không tự thêm các cấu hình build plugin mà `spring-boot-starter-parent` cung cấp; nếu cần, dự án phải khai báo các cấu hình đó riêng.

### Dùng Spring Data BOM trong dự án không dựa trên Spring Boot

Với ứng dụng Spring Data độc lập, import BOM của Spring Data:

```xml
<properties>
    <spring-data.release>202x.x.x</spring-data.release>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.release}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

Thay `202x.x.x` bằng phiên bản release train Spring Data có thật và phù hợp với các dependency nền tảng của dự án. Không lấy số phiên bản Spring Boot để điền vào `spring-data.release`: hai hệ thống phát hành có quy ước phiên bản riêng.

### Đặt BOM ở POM cha trong dự án nhiều module

Nếu nhiều module Maven cùng dùng một bộ dependency, đặt phần `dependencyManagement` trong POM cha mà các module con kế thừa. POM cha có thể là parent nội bộ import Spring Boot BOM hoặc Spring Data BOM. Các module con chỉ khai báo dependency chúng thực sự sử dụng:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

Cách này giúp cập nhật phiên bản tại một nơi và giảm nguy cơ mỗi module chọn một release train khác nhau. Cần phân biệt `dependencyManagement` với `dependencies`: phần đầu quản lý phiên bản mặc định, còn phần sau mới thêm thư viện vào module.

## 4. Cấu hình với Gradle

Gradle có thể đọc Maven BOM bằng dependency platform. Cách này không yêu cầu phải thêm dependency management plugin.

### Dùng Spring Boot BOM

```groovy
dependencies {
    implementation platform("org.springframework.boot:spring-boot-dependencies:3.x.y")

    implementation "org.springframework.data:spring-data-keyvalue"
}
```

`platform(...)` đưa các dependency constraints từ Spring Boot BOM vào quá trình phân giải dependency. Thay `3.x.y` bằng phiên bản Spring Boot mà dự án sử dụng.

### Dùng Spring Data BOM

```groovy
dependencies {
    implementation platform("org.springframework.data:spring-data-bom:202x.x.x")

    implementation "org.springframework.data:spring-data-keyvalue"
}
```

Thay `202x.x.x` bằng release train Spring Data phù hợp. Dự án vẫn phải quản lý riêng phiên bản Spring Framework và các dependency không thuộc Spring Data BOM.

Gradle cũng hỗ trợ `enforcedPlatform(...)`, nhưng cơ chế này áp đặt các phiên bản trong platform mạnh hơn và có thể ảnh hưởng đến dependency resolution của các thành phần phụ thuộc. Với cấu hình thông thường, ưu tiên `platform(...)`; chỉ dùng `enforcedPlatform(...)` khi thực sự muốn áp đặt bộ phiên bản và đã hiểu tác động của nó.

Nếu dự án đang dùng Spring Boot Gradle plugin kết hợp plugin `io.spring.dependency-management`, có thể import Spring Boot BOM trong khối `dependencyManagement` thay cho native platform. Hãy chọn một cách quản lý nhất quán trong dự án và tránh khai báo phiên bản lặp lại ở nhiều nơi.

## 5. Chọn phiên bản tương thích

Chọn BOM là bước đầu; phiên bản cụ thể phải phù hợp với nền tảng của ứng dụng. Khi chọn, hãy kiểm tra:

1. **Phiên bản Java:** Spring Boot và Spring Data release train có yêu cầu Java tối thiểu riêng. Phiên bản JDK của dự án phải đáp ứng yêu cầu của toàn bộ stack.
2. **Spring Boot đang dùng:** Nếu dự án chạy Spring Boot, ưu tiên phiên bản Spring Data được Spring Boot BOM quản lý. Không tự nâng riêng `spring-data-keyvalue` chỉ vì có phiên bản mới hơn.
3. **Các module Spring Data:** Nếu dùng thêm Spring Data Commons hoặc module khác, giữ chúng cùng release train thông qua BOM phù hợp.
4. **Spring Framework và thư viện nền:** Khi không dùng Spring Boot BOM, phải kiểm tra tương thích của Spring Framework và các thư viện liên quan với Spring Data release train đã chọn.
5. **Tài liệu phát hành:** Đối chiếu ma trận tương thích, yêu cầu nâng cấp và ghi chú phát hành chính thức trước khi thay đổi phiên bản.

Ví dụ, một dự án Spring Boot đang dùng BOM của Boot không nên thêm version thủ công cho `spring-data-keyvalue` để lấy một bản thuộc release train khác. Việc ghi đè có thể làm module KeyValue và Spring Data Commons lệch nhau, hoặc làm stack Spring Data không còn khớp với phiên bản Spring Framework mà Boot quản lý.

## 6. Kiểm tra dependency sau khi cấu hình

Sau khi thêm BOM, cần xác nhận build thực sự chọn đúng phiên bản. Đừng chỉ nhìn vào file cấu hình vì dependency có thể được khai báo gián tiếp bởi module khác.

Với Maven, xem dependency tree của các module Spring Data:

```bash
mvn dependency:tree -Dincludes=org.springframework.data
```

Để kiểm tra POM hiệu lực sau khi kế thừa parent và import BOM:

```bash
mvn help:effective-pom
```

Với Gradle, xem dependency đã được phân giải:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-keyvalue \
  --configuration runtimeClasspath
```

Hoặc liệt kê toàn bộ runtime dependency:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Kết quả cần được kiểm tra để chắc chắn `spring-data-keyvalue` và các module Spring Data liên quan dùng phiên bản thuộc cùng release train đã chọn. Nếu một dependency có phiên bản khác dự kiến, hãy xem đường dẫn phụ thuộc và quy tắc conflict resolution để tìm nguồn đưa phiên bản đó vào.

## 7. Những lỗi quản lý phiên bản thường gặp

| Lỗi | Hệ quả có thể gặp | Cách xử lý |
|---|---|---|
| Khai báo version thủ công cho từng module Spring Data | Các module lệch release train | Dùng một BOM quản lý chung |
| Dùng Spring Data BOM không tương thích với Spring Boot hiện tại | Stack Spring Data và Spring Framework có thể không tương thích | Ưu tiên Spring Boot BOM trong ứng dụng Boot |
| Nghĩ rằng import BOM tự thêm dependency | Thiếu class khi biên dịch hoặc chạy | Khai báo dependency cần dùng trong `dependencies` |
| Dùng version Spring Boot làm version Spring Data BOM | Không tìm thấy BOM hoặc chọn sai release | Chọn version theo quy ước release train Spring Data |
| Import nhiều BOM cùng quản lý một artifact mà không xem thứ tự ưu tiên | Phiên bản cuối cùng khác kỳ vọng | Dùng một nguồn quản lý chính và kiểm tra effective POM/dependency insight |
| Chỉ kiểm tra compile classpath | Lỗi có thể chỉ xuất hiện khi chạy | Kiểm tra cả runtime dependency và chạy test phù hợp |

Các lỗi lệch phiên bản có thể biểu hiện thành lỗi phân giải dependency, `NoSuchMethodError`, `NoClassDefFoundError` hoặc hành vi không tương thích khi chạy. Khi gặp lỗi, hãy xem dependency tree trước khi thêm một version override tùy ý.

## 8. Quy trình đề xuất cho dự án Spring Data KeyValue

Khi khởi tạo dự án, thực hiện theo trình tự sau:

1. Xác định dự án có dùng Spring Boot hay chỉ dùng Spring Data độc lập.
2. Chọn Spring Boot BOM cho ứng dụng Boot; chọn Spring Data BOM khi cần quản lý các module Spring Data mà không dùng Boot BOM.
3. Chốt phiên bản BOM theo yêu cầu Java và ma trận tương thích của nền tảng.
4. Khai báo `org.springframework.data:spring-data-keyvalue` mà không ghi version nếu BOM đang quản lý artifact đó.
5. Nếu dự án có nhiều module, đặt dependency management ở POM cha hoặc cấu hình platform chung để các module kế thừa.
6. Kiểm tra dependency tree hoặc dependency insight để xác nhận phiên bản được phân giải.

Ví dụ, một ứng dụng Spring Boot thực hành `KeyValueTemplate` và repository có thể dùng Spring Boot BOM để quản lý toàn bộ stack, sau đó khai báo `spring-data-keyvalue` như một dependency bình thường. Một thư viện dùng Spring Data KeyValue độc lập có thể import Spring Data BOM để đồng bộ các module Spring Data, đồng thời tự quản lý phiên bản Spring Framework và những thư viện khác.

Quản lý phiên bản tập trung giúp dự án nâng cấp có kiểm soát và giảm lỗi do các module không tương thích. BOM cung cấp bộ phiên bản mặc định; dependency tree và các kiểm tra build xác nhận bộ phiên bản đó thực sự được dùng trong ứng dụng.
