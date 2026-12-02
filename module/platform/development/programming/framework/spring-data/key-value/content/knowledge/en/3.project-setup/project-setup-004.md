# Phân biệt thư viện spring-data-keyvalue với starter của kho dữ liệu cụ thể

Khi khởi tạo một ứng dụng dùng Spring Data KeyValue, cần xác định rõ bạn đang cần **hạ tầng trừu tượng KeyValue** hay cần **kết nối tới một kho dữ liệu cụ thể**. Hai nhu cầu này liên quan với nhau nhưng không phải cùng một loại dependency. Thư viện `spring-data-keyvalue` cung cấp API và hạ tầng chung để làm việc với dữ liệu dạng khóa–giá trị; Spring Boot starter của một kho dữ liệu cụ thể tập hợp các dependency và cấu hình tích hợp cần thiết cho backend đó.

Trong module **SPRING_DATA_KEY_VALUE**, bạn sẽ học entity, keyspace, `KeyValueTemplate`, repository, adapter và cách lưu dữ liệu bằng `Map`. Vì vậy, bước chọn dependency cần giúp bạn hiểu được lớp trừu tượng mà ứng dụng sử dụng, backend nào thực sự lưu dữ liệu và phần cấu hình nào do Spring Boot tự động đảm nhiệm.

## 1. Hai loại dependency giải quyết hai vấn đề khác nhau

### 1.1. `spring-data-keyvalue` là thư viện của Spring Data

`spring-data-keyvalue` là artifact thuộc hệ sinh thái Spring Data. Nó cung cấp các thành phần nền tảng cho mô hình key-value, chẳng hạn:

- `KeyValueTemplate` và các API thao tác dữ liệu thông qua abstraction KeyValue.
- Hợp đồng `KeyValueAdapter` để kết nối abstraction với cơ chế lưu trữ cụ thể.
- Metadata ánh xạ đối tượng miền, định danh và keyspace.
- Hạ tầng repository và các thành phần hỗ trợ truy vấn theo khả năng của adapter.
- Adapter dựa trên `Map`, hữu ích cho thực hành và kiểm thử trong bộ nhớ.

Artifact này là thư viện Java được đưa vào classpath của ứng dụng. Bản thân nó không cài đặt một máy chủ Redis, không tạo ra một dịch vụ lưu trữ từ xa và không tự quyết định nơi dữ liệu được lưu. Khi sử dụng adapter Map, dữ liệu nằm trong bộ nhớ của tiến trình ứng dụng; khi sử dụng backend khác, cần có adapter và các thành phần tích hợp tương ứng.

Dependency Maven của thư viện có tọa độ:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
</dependency>
```

Với Gradle:

```groovy
dependencies {
    implementation("org.springframework.data:spring-data-keyvalue")
}
```

Các ví dụ trên giả định dự án đã có cơ chế quản lý phiên bản tương thích, chẳng hạn Spring Boot dependency management hoặc Spring Data BOM. Nếu dự án độc lập và không dùng BOM, cần khai báo phiên bản phù hợp thay vì để dependency thiếu version.

### 1.2. Spring Boot starter là gói dependency theo công nghệ lưu trữ

Spring Boot starter là dependency tiện ích tập hợp những thư viện thường cần khi tích hợp một công nghệ. Starter theo backend thường đưa vào classpath module Spring Data tương ứng, driver hoặc client cần thiết và các dependency liên quan. Khi có Spring Boot auto-configuration tương ứng, Boot có thể tạo các bean kết nối và cấu hình mặc định dựa trên classpath cùng cấu hình ứng dụng.

Ví dụ, nếu ứng dụng cần Redis, dependency thường dùng là `spring-boot-starter-data-redis`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

Với Gradle:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

Starter này đưa Spring Data Redis và các thành phần client cần thiết vào ứng dụng theo cấu hình phiên bản Spring Boot đang dùng. Nó hướng tới việc tích hợp Redis; nó không phải tên khác của `spring-data-keyvalue`.

Starter cũng không tự cung cấp một máy chủ Redis đang chạy. Ứng dụng vẫn cần một Redis instance có thể truy cập được, cùng cấu hình kết nối phù hợp với môi trường.

## 2. Quan hệ giữa artifact, module Spring Data và starter

Có thể phân biệt ba lớp như sau:

| Thành phần | Ví dụ | Trách nhiệm chính |
|---|---|---|
| Thư viện hạ tầng chung | `spring-data-keyvalue` | Cung cấp abstraction KeyValue, template, metadata, adapter contract và hạ tầng repository liên quan. |
| Module Spring Data theo backend | `spring-data-redis` | Tích hợp các abstraction Spring Data với Redis và cung cấp API đặc thù cho Redis. |
| Spring Boot starter theo backend | `spring-boot-starter-data-redis` | Tập hợp dependency cho tích hợp Redis và kết nối với cơ chế auto-configuration của Spring Boot. |

Starter thường kéo module Spring Data tương ứng vào theo dependency bắc cầu. Một module backend cũng có thể phụ thuộc vào các module Spring Data dùng chung. Vì vậy, khi thêm starter, bạn có thể đã có `spring-data-keyvalue` trong dependency graph mà không cần tự thêm một bản khác với phiên bản tùy chọn.

Mối quan hệ này không có nghĩa mọi starter đều dùng KeyValue. Mỗi starter phục vụ một công nghệ và mô hình dữ liệu cụ thể. Chẳng hạn, starter JPA hướng tới cơ sở dữ liệu quan hệ; starter MongoDB hướng tới document database; starter Redis hướng tới Redis. Hãy chọn theo backend và API mà ứng dụng thực sự sử dụng.

## 3. Chọn dependency theo mục tiêu của ứng dụng

| Mục tiêu | Dependency nên xem xét | Lý do |
|---|---|---|
| Học abstraction KeyValue hoặc tự dựng ví dụ dùng Map | `org.springframework.data:spring-data-keyvalue` | Cần các API và hạ tầng KeyValue; không cần dịch vụ lưu trữ bên ngoài cho ví dụ Map. |
| Dùng Redis làm backend trong ứng dụng Spring Boot | `org.springframework.boot:spring-boot-starter-data-redis` | Cần Spring Data Redis, client và tích hợp cấu hình của Boot cho Redis. |
| Tích hợp một backend có Spring Data module và starter riêng | Starter Spring Boot tương ứng với backend đó | Cần module dữ liệu, driver/client và auto-configuration theo công nghệ được chọn. |
| Xây adapter riêng cho một kho key-value | `spring-data-keyvalue` cùng dependency của backend hoặc adapter tự xây dựng | Cần hợp đồng và hạ tầng chung, đồng thời phải cung cấp phần triển khai giao tiếp backend. |
| Chỉ cần thao tác Redis bằng API đặc thù | Starter Redis và API của Spring Data Redis | Dùng API phù hợp với Redis, chẳng hạn template hoặc repository của module Redis. |

Không có một starter chung có thể thay thế mọi starter của backend. Starter phải gắn với công nghệ lưu trữ cụ thể vì mỗi backend có driver, cách kết nối, cấu hình và khả năng khác nhau.

### 3.1. Khi chỉ cần thư viện KeyValue và Map

Trong các bài học hoặc test cô lập, adapter Map giúp quan sát cách lưu trữ theo keyspace và key mà không phải cài đặt một dịch vụ ngoài. Trong trường hợp này, dependency `spring-data-keyvalue` là điểm bắt đầu phù hợp.

Ví dụ cấu hình repository Map:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
class KeyValueConfiguration {
}
```

Package cần trỏ tới nơi khai báo repository của ứng dụng. Cấu hình cụ thể phụ thuộc phiên bản Spring Data và cách khởi tạo application context.

Adapter Map giữ dữ liệu trong bộ nhớ của ứng dụng. Dữ liệu có thể mất khi tiến trình dừng hoặc khởi động lại; vì thế không xem Map adapter mặc định là giải pháp lưu trữ bền vững cho production.

### 3.2. Khi cần Redis làm backend

Nếu ứng dụng cần dữ liệu được lưu trong Redis, hãy thêm starter Redis của Spring Boot. Starter đưa các thành phần tích hợp Redis vào classpath; sau đó bạn cấu hình địa chỉ, cổng, thông tin xác thực và các tùy chọn phù hợp với môi trường.

Spring Data Redis cung cấp các API riêng cho Redis, đồng thời hỗ trợ mô hình repository key-value. Bạn cần chọn API theo nhu cầu: dùng template Redis khi cần điều khiển các kiểu dữ liệu và lệnh của Redis; dùng repository khi muốn truy cập đối tượng miền qua abstraction repository. Các API chung của Spring Data KeyValue có thể xuất hiện trong dependency graph thông qua module backend, nhưng backend Redis vẫn quyết định khả năng lưu trữ, truy vấn và tính nhất quán thực tế.

Ví dụ, một ứng dụng có thể sử dụng starter Redis trong `pom.xml` và khai báo cấu hình kết nối ở file cấu hình Spring Boot. Tên property cụ thể cần đối chiếu với phiên bản Spring Boot mà dự án đang dùng; không sao chép cấu hình của một phiên bản khác mà chưa kiểm tra.

## 4. Quản lý phiên bản tương thích

Spring Boot quản lý nhiều dependency thông qua dependency management. Nếu dự án dùng Spring Boot parent hoặc import `spring-boot-dependencies`, thông thường bạn không cần ghi version riêng cho starter và các thư viện Spring Data được Boot quản lý.

Ví dụ Maven khi dự án đã dùng Spring Boot parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>${spring-boot.version}</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>

    <!-- Chỉ thêm khi ứng dụng thực sự dùng Redis. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
</dependencies>
```

Đây là ví dụ minh họa cách khai báo dependency; `${spring-boot.version}` phải được thay bằng phiên bản Spring Boot mà dự án đã chọn. Nếu ứng dụng chỉ dùng Redis và không trực tiếp làm việc với API của `spring-data-keyvalue`, hãy bắt đầu bằng starter Redis rồi kiểm tra dependency graph trước khi thêm khai báo trực tiếp.

Với Gradle khi đã áp dụng Spring Boot dependency management:

```groovy
dependencies {
    implementation("org.springframework.data:spring-data-keyvalue")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

Nếu không dùng Spring Boot dependency management, hãy dùng Spring Data BOM hoặc quản lý các phiên bản Spring Data theo cùng một release train. Tránh tự ghép một phiên bản `spring-data-keyvalue` mới với một module backend cũ, vì các module Spring Data thường được phát hành và kiểm thử theo bộ phiên bản tương thích.

Một số nguyên tắc thực tế:

- Ưu tiên phiên bản do Spring Boot hoặc Spring Data BOM quản lý.
- Không đặt version thủ công cho từng module Spring Data nếu BOM đã quản lý chúng.
- Không thêm `spring-data-commons`, `spring-data-keyvalue` hoặc module backend ở các phiên bản khác nhau chỉ để xử lý lỗi compile mà chưa hiểu nguyên nhân.
- Nếu nâng cấp Spring Boot, kiểm tra lại các override version và dependency bắc cầu đã được thêm trước đó.
- Chỉ khai báo trực tiếp thư viện mà mã nguồn của bạn phụ thuộc vào khi cần thể hiện rõ dependency compile; vẫn để BOM quản lý version.

## 5. Kiểm tra dependency graph

Sau khi thêm dependency, hãy xác nhận module nào thực sự được đưa vào ứng dụng và phiên bản nào đang được chọn. Việc này đặc biệt hữu ích khi starter đã kéo `spring-data-keyvalue` vào theo dependency bắc cầu.

Với Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.data:spring-data-keyvalue
```

Với Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-keyvalue \
  --configuration runtimeClasspath
```

Kết quả giúp bạn trả lời:

1. `spring-data-keyvalue` có trong classpath hay chưa?
2. Nó được khai báo trực tiếp hay được kéo vào bởi một dependency khác?
3. Phiên bản nào đã được chọn sau khi giải quyết dependency?
4. Có dependency nào yêu cầu một phiên bản khác dẫn tới xung đột hay không?

Nếu dependency không xuất hiện, hãy kiểm tra cấu hình build, scope hoặc configuration đang truy vấn. Nếu có nhiều đường dẫn dependency, hãy xác định thành phần nào yêu cầu từng phiên bản và dùng BOM hoặc dependency constraints để giải quyết một cách nhất quán.

## 6. Những nhầm lẫn thường gặp

**Coi `spring-data-keyvalue` là starter.** Đây là thư viện Spring Data. Nó không tự mang ý nghĩa rằng một backend cụ thể đã được cấu hình và sẵn sàng kết nối.

**Cho rằng thêm thư viện KeyValue sẽ tạo Redis server.** Dependency chỉ thêm mã thư viện vào ứng dụng. Redis là dịch vụ riêng cần được triển khai và có thể truy cập.

**Thêm starter Redis nhưng kỳ vọng nó hoạt động như Map adapter.** Redis là backend riêng, có cấu hình kết nối và ngữ nghĩa lưu trữ riêng. Việc sử dụng Redis không đồng nghĩa với việc ứng dụng đang dùng Map.

**Thêm cả thư viện lõi và starter rồi tự ghim hai phiên bản khác nhau.** Starter có thể đã kéo module lõi theo dependency bắc cầu. Hãy kiểm tra dependency graph và để BOM quản lý phiên bản tương thích.

**Cho rằng mọi starter đều cung cấp cùng API.** Starter tích hợp công nghệ cụ thể. API và khả năng của Redis, MongoDB hay một backend khác không thể suy ra chỉ từ tên gọi chung “Spring Data”.

**Dùng Map adapter như một kho bền vững.** Map phù hợp để học và thử nghiệm trong bộ nhớ. Dữ liệu mặc định không được bảo đảm tồn tại sau khi tiến trình kết thúc.

## 7. Quy trình chọn dependency cho một dự án mới

Hãy thực hiện theo trình tự sau trước khi bắt đầu viết repository hoặc service:

1. **Xác định mục tiêu lưu trữ.** Bạn chỉ muốn học API KeyValue bằng Map hay cần một backend chạy độc lập như Redis?
2. **Chọn abstraction phù hợp.** Nếu cần template và repository theo mô hình KeyValue, xác định API của Spring Data KeyValue mà mã nguồn sẽ sử dụng.
3. **Chọn module hoặc starter theo backend.** Nếu dùng Redis trong Spring Boot, thêm starter Redis. Với backend khác, chọn starter và module tương ứng.
4. **Kiểm tra dependency management.** Xác nhận dự án đang dùng Spring Boot BOM hoặc Spring Data BOM tương thích.
5. **Kiểm tra dependency graph.** Xác định `spring-data-keyvalue` đã được kéo vào hay chưa và phiên bản được chọn.
6. **Cấu hình backend và xác minh kết nối.** Với dịch vụ bên ngoài, kiểm tra endpoint, thông tin xác thực và khả năng truy cập; với Map, xác minh adapter và repository được khởi tạo.
7. **Kiểm tra đặc tính lưu trữ.** Xác định dữ liệu có bền vững hay không, giới hạn truy vấn và hành vi khi ứng dụng khởi động lại.

## 8. Bài tập củng cố

**Bài 1 — Chỉ dùng Map:** tạo một ứng dụng nhỏ có entity `Product`, cấu hình Map repository và thực hiện lưu, tìm, cập nhật, xóa. Liệt kê dependency trực tiếp và giải thích vì sao không cần starter Redis.

**Bài 2 — Chuyển sang Redis:** thêm starter Redis, cấu hình kết nối tới một Redis instance và xác định Spring Data Redis cùng `spring-data-keyvalue` xuất hiện trong dependency graph như thế nào. Phân biệt các bean do auto-configuration tạo với repository mà ứng dụng khai báo.

**Bài 3 — So sánh dependency:** ghi lại các thư viện được kéo vào ở hai cấu hình Map và Redis. Giải thích thành phần nào thuộc Spring Data KeyValue, thành phần nào thuộc module Redis, thành phần nào thuộc Spring Boot và thành phần nào là client/driver.

**Bài 4 — Kiểm tra phiên bản:** cố ý kiểm tra dependency tree khi có override version, nhận diện đường dẫn gây xung đột, rồi đưa cấu hình về một bộ phiên bản được BOM quản lý.

Sau các bài tập, bạn cần có thể giải thích vì sao `spring-data-keyvalue` và `spring-boot-starter-data-redis` có vai trò khác nhau, khi nào mỗi dependency cần được khai báo và cách xác minh phiên bản thực tế mà build đang sử dụng. Đây là cơ sở để thiết lập dự án Spring Data KeyValue đúng với mục tiêu lưu trữ và tránh nhầm lẫn giữa abstraction, backend và cơ chế tự động cấu hình của Spring Boot.
