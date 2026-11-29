# Thiết lập

## Kiểm tra dependency và tự động cấu hình khi khởi động thất bại

Khi ứng dụng Spring Boot tích hợp Spring AI không khởi động được, nguyên nhân thường nằm ở một trong các lớp: dependency không được resolve đúng, các thư viện không tương thích, auto-configuration không được kích hoạt, cấu hình provider thiếu hoặc sai, hay các bean bị thiếu hoặc trùng. Đọc đúng dấu hiệu lỗi và kiểm tra theo từng lớp giúp tìm ra nguyên nhân gốc nhanh hơn.

Spring AI cung cấp các abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Các provider starter đưa phần tích hợp cụ thể vào classpath và thường kết hợp với Spring Boot auto-configuration để tạo bean cần thiết. Vì vậy, một ứng dụng có thể biên dịch thành công nhưng vẫn thất bại khi khởi động nếu starter không có trong runtime classpath, điều kiện cấu hình không thỏa mãn hoặc provider không nhận được cấu hình hợp lệ.

```mermaid
flowchart TD
    A[Ứng dụng khởi động thất bại] --> B[Đọc toàn bộ exception và deepest cause]
    B --> C{Nhóm lỗi nào?}
    C -->|Resolve hoặc linkage| D[Kiểm tra BOM và dependency graph]
    C -->|Thiếu hoặc trùng bean| E[Kiểm tra auto-configuration và component scan]
    C -->|Bind hoặc thiếu property| F[Kiểm tra cấu hình provider và profile]
    C -->|Kết nối provider| G[Kiểm tra endpoint, credential, network]
    D --> H[Đối chiếu condition evaluation report]
    E --> H
    F --> H
    G --> H
    H --> I[Điều chỉnh một nguyên nhân có bằng chứng]
    I --> J[Build, kiểm tra context và khởi động lại]
    J --> K{Ứng dụng hoạt động?}
    K -->|Không| B
    K -->|Có| L[Ghi lại cấu hình và kết quả đã xác minh]
```

### 1. Đọc lỗi khởi động theo thứ tự

Spring Boot thường bọc lỗi phát sinh sâu bên trong bằng các exception tổng quát như `ApplicationContextException`, `BeanCreationException` hoặc `UnsatisfiedDependencyException`. Dòng đầu tiên trong log có thể chỉ cho biết quá trình khởi động thất bại; nguyên nhân cụ thể thường nằm trong các đoạn `Caused by` phía sau.

Khi nhận log, hãy:

1. Lấy toàn bộ stack trace từ lần khởi động thất bại, bao gồm các đoạn `Caused by`.
2. Tìm nguyên nhân sâu nhất có ý nghĩa (deepest cause), sau đó đọc ngược lên exception bao quanh để biết bean hoặc cấu hình nào dẫn đến lỗi.
3. Xác định thời điểm lỗi: lúc resolve dependency, tạo application context, tạo bean, bind property hay khi gọi mạng đến provider.
4. Ghi lại tên bean, class, property hoặc artifact được nhắc đến trong lỗi.
5. Chỉ thay đổi một nguyên nhân có bằng chứng rồi chạy lại để xác nhận.

Không nên kết luận rằng provider bị lỗi chỉ vì exception cuối cùng có chữ “AI”. Ví dụ, `NoSuchMethodError` thường gợi ý các phiên bản thư viện không đồng bộ; `NoSuchBeanDefinitionException` cho biết Spring không tìm thấy bean phù hợp; lỗi kết nối chỉ xuất hiện khi ứng dụng thực sự tạo kết nối hoặc gửi request đến provider.

### 2. Phân loại nhóm lỗi thường gặp

| Dấu hiệu | Nguyên nhân cần kiểm tra trước |
| --- | --- |
| `Could not resolve ...` hoặc artifact không tìm thấy | Sai group/artifact/version, BOM chưa được import, repository hoặc mạng không truy cập được |
| `NoClassDefFoundError` hoặc `ClassNotFoundException` | Thiếu dependency ở runtime, exclusion ngoài ý muốn hoặc artifact không nằm trên classpath |
| `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError` | Các module được biên dịch với phiên bản API khác nhau, dependency bị ghi đè hoặc trộn release train |
| `NoSuchBeanDefinitionException` | Bean không được tạo, auto-configuration không match, thiếu starter hoặc component nằm ngoài phạm vi scan |
| `NoUniqueBeanDefinitionException` | Có nhiều bean cùng kiểu, thường gặp khi đăng ký nhiều provider hoặc tự khai báo bean trùng |
| `UnsatisfiedDependencyException` | Bean cần inject không tồn tại hoặc một dependency của bean đó tạo thất bại; cần đọc nguyên nhân lồng bên trong |
| `ConfigurationPropertiesBindException` hoặc lỗi bind | Property sai tên, sai kiểu, sai cấu trúc hoặc cấu hình không tương thích với phiên bản |
| HTTP 401/403 khi gọi model | API key, quyền truy cập, project/organization hoặc thông tin xác thực không phù hợp |
| HTTP 404 hoặc model không tồn tại | Sai endpoint, model identifier hoặc model không được provider cho phép |
| Timeout, DNS hoặc connection refused | Endpoint, proxy, DNS, firewall, TLS, giới hạn mạng hoặc trạng thái dịch vụ provider |

Một lỗi có thể kéo theo lỗi khác. Ví dụ thiếu provider starter khiến `ChatModel` không được tạo, sau đó bean service inject `ChatClient` thất bại. Hãy xử lý lỗi gốc đầu tiên thay vì thêm bean thủ công để che lỗi phía trước.

### 3. Kiểm tra dependency graph của Maven

Trước tiên, xác nhận Maven Wrapper đang chạy bằng JDK dự kiến:

```bash
./mvnw -version
```

Sau đó xem dependency tree và effective POM:

```bash
./mvnw help:effective-pom
./mvnw dependency:tree -Dscope=runtime -Dverbose -Dincludes=org.springframework.ai:*
./mvnw dependency:tree -Dscope=runtime -Dverbose -Dincludes=org.springframework:*,io.projectreactor:*
```

Trên Windows, dùng `mvnw.cmd` thay cho `./mvnw`.

Khi đọc kết quả, kiểm tra các điểm sau:

- BOM Spring AI có được import trong `dependencyManagement` và có đúng release train dự kiến không.
- Provider starter có xuất hiện trên runtime classpath không; chỉ khai báo ở `test` hoặc `provided` có thể khiến ứng dụng đóng gói thiếu dependency.
- Các module Spring AI có bị kéo về những version khác nhau không.
- Có dependency nào bị đánh dấu `omitted for conflict`, bị exclude hoặc bị ghi đè bởi parent/BOM khác không.
- Có khai báo version trực tiếp cho Spring Framework, Reactor hoặc thư viện mà Spring Boot quản lý làm lệch dependency set không.

`help:effective-pom` cho biết cấu hình Maven sau khi kế thừa parent và áp dụng profile. Điều này hữu ích khi version thực tế khác với version nhìn thấy trong `pom.xml`. Nếu dependency không resolve, kiểm tra chính xác tọa độ artifact và repository trước khi thử làm mới cache.

### 4. Kiểm tra dependency graph của Gradle

Xác nhận JVM của Gradle và xem các dependency runtime:

```bash
./gradlew -version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-boot --configuration runtimeClasspath
```

Trên Windows, dùng `gradlew.bat`.

`dependencies` cho biết cây dependency tổng thể; `dependencyInsight` giải thích vì sao một module được chọn ở phiên bản hiện tại và dependency nào yêu cầu phiên bản đó. Nếu một phiên bản Spring AI bị nâng hoặc hạ ngoài dự kiến, xem các constraint, resolution strategy, platform/BOM và dependency bắc cầu đã đưa nó vào.

Với Gradle Kotlin DSL, import BOM qua `platform(...)` là cách thông dụng để quản lý một nhóm artifact Spring AI:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:SPRING_AI_PROVIDER_STARTER")
}
```

`SPRING_AI_PROVIDER_STARTER` là chỗ giữ chỗ, không phải tên artifact có thể copy nguyên trạng. Hãy thay bằng starter được công bố trong release train đang dùng. Cách đặt tên starter thay đổi giữa các thế hệ Spring AI; đối chiếu tài liệu của đúng phiên bản thay vì sao chép dependency từ một bài hướng dẫn cũ.

### 5. Bật condition evaluation report

Spring Boot auto-configuration dựa trên các điều kiện như class có mặt trên classpath, property có giá trị, bean đã tồn tại hay chưa và loại ứng dụng. Khi bật chế độ debug, Spring Boot có thể in **Condition Evaluation Report**, cho biết auto-configuration nào được áp dụng (positive matches) và điều kiện nào không thỏa (negative matches).

Có thể chạy ứng dụng với cờ debug:

```bash
./mvnw spring-boot:run -Dspring-boot.run.arguments=--debug
```

Hoặc với JAR đã đóng gói:

```bash
java -jar app.jar --debug
```

Trong IDE, thêm `--debug` vào program arguments. Có thể bật log chi tiết cho auto-configuration bằng cấu hình logging trong môi trường phát triển:

```yaml
logging:
  level:
    org.springframework.boot.autoconfigure: DEBUG
```

Tên và nội dung các condition thay đổi theo phiên bản Spring Boot và Spring AI. Hãy tìm phần report nhắc đến cấu hình model/provider hoặc class đang thiếu, sau đó đọc lý do cụ thể: class không có trên classpath, property không có, bean đã tồn tại hoặc điều kiện khác không đạt.

Ví dụ cách diễn giải:

- Nếu auto-configuration của provider bị bỏ qua vì class không có, kiểm tra starter và runtime dependency.
- Nếu bị bỏ qua vì property không được thiết lập, kiểm tra tên property, profile đang chạy và nguồn cấu hình.
- Nếu bị bỏ qua vì đã có bean cùng loại, kiểm tra bean tự khai báo và điều kiện `@ConditionalOnMissingBean` của cấu hình liên quan.
- Nếu auto-configuration match nhưng bean vẫn không tạo được, đọc exception của factory method hoặc cấu hình properties được bind.

Không cần bật DEBUG toàn bộ ứng dụng trong môi trường production để chẩn đoán thường xuyên. Log quá chi tiết có thể tạo nhiều dữ liệu và vô tình làm lộ thông tin cấu hình.

### 6. Kiểm tra endpoint conditions của Actuator

Nếu dự án đã dùng Spring Boot Actuator, endpoint `conditions` có thể hiển thị kết quả điều kiện auto-configuration qua HTTP. Trong môi trường phát triển, có thể cấu hình exposure như sau:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,conditions
```

Khi endpoint được bật và ứng dụng đã khởi động đủ để phục vụ Actuator, có thể xem `/actuator/conditions`. Endpoint này giúp kiểm tra positive/negative matches mà không cần đọc toàn bộ log khởi động.

Chỉ expose endpoint chẩn đoán ở môi trường phù hợp và bảo vệ bằng xác thực, phân quyền hoặc giới hạn mạng. Không công khai thông tin điều kiện cấu hình, bean và môi trường nội bộ ra Internet. Nếu ứng dụng chết trước khi web server và Actuator hoạt động, dùng `--debug` và log khởi động thay thế.

### 7. Kiểm tra vì sao ChatModel hoặc ChatClient không được tạo

`ChatClient` là API cấp cao được xây dựng dựa trên `ChatModel`. Trong cấu hình Spring AI được hỗ trợ, provider starter cùng các property cần thiết cho phép auto-configuration đăng ký model và các bean liên quan. Nếu injection thất bại, kiểm tra theo thứ tự:

1. Provider starter đúng release có nằm trong runtime classpath không?
2. Artifact có bị exclude, khai báo sai scope hoặc bị version conflict không?
3. Auto-configuration tương ứng có xuất hiện trong condition report không?
4. Điều kiện classpath, property và bean hiện có có thỏa mãn không?
5. Property có được nạp từ đúng profile hoặc nguồn cấu hình không?
6. Có exception khi tạo bean provider trước khi tạo `ChatClient` không?

Một vài trường hợp điển hình:

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Không tìm thấy `ChatModel` | Kiểm tra provider starter, auto-configuration match và property bắt buộc |
| Không tìm thấy `ChatClient.Builder` | Xác minh cấu hình Spring AI có tạo được `ChatModel` và auto-configuration của client có được kích hoạt trong release đang dùng |
| Có nhiều bean `ChatModel` | Xác định provider nào cần dùng; dùng cấu hình bean rõ ràng hoặc qualifier khi inject |
| Bean tự khai báo làm auto-configuration không chạy | Kiểm tra kiểu bean và điều kiện missing-bean; xác nhận bean tùy chỉnh có cấu hình đầy đủ |
| Ứng dụng khởi động nhưng gọi model lỗi | Kiểm tra property, credential, endpoint, model identifier và kết nối; đây có thể là lỗi runtime thay vì lỗi tạo bean |

Không nên thêm `@Bean ChatModel` rỗng hoặc tạo `ChatClient` thủ công chỉ để làm biến mất `NoSuchBeanDefinitionException`. Trước hết phải hiểu vì sao provider configuration không match. Nếu thật sự cần nhiều provider hoặc cấu hình tùy chỉnh, hãy tạo bean có định danh rõ ràng và chọn bean tương ứng trong service.

### 8. Kiểm tra property, profile và thông tin xác thực

Spring Boot có thể nhận cấu hình từ file YAML/properties, biến môi trường, tham số dòng lệnh, profile hoặc secret store. Một giá trị có trong `application.yml` chưa chắc là giá trị đang được sử dụng nếu profile khác ghi đè hoặc nguồn cấu hình có độ ưu tiên cao hơn.

Khi kiểm tra cấu hình provider:

- Xác nhận đúng profile đang chạy, ví dụ `dev`, `test` hoặc `prod`.
- Đối chiếu chính xác prefix và tên property với tài liệu của phiên bản provider starter.
- Kiểm tra property bắt buộc có thực sự được bind và có giá trị hay không.
- Kiểm tra URL/endpoint, model identifier, timeout và các tùy chọn được provider hỗ trợ.
- Đảm bảo credential có mặt trong runtime process, container hoặc secret store; kiểm tra tên biến môi trường và quyền đọc secret.
- Không in API key, access token hoặc toàn bộ environment vào log hay chia sẻ trong stack trace.

Ví dụ minh họa cách tham chiếu biến môi trường trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Đặt biến môi trường trước khi chạy ứng dụng (PowerShell):

```powershell
$env:OPENAI_API_KEY = "<API_KEY>"
./mvnw spring-boot:run
```

Ứng dụng lấy giá trị bí mật từ `OPENAI_API_KEY` rồi gán vào property provider. Hãy xác nhận prefix và property chính xác trong tài liệu của release đang dùng; không giả định mọi provider dùng cùng tên. Trong môi trường triển khai, ưu tiên secret store hoặc cơ chế quản lý secret của nền tảng thay vì ghi key vào file cấu hình được commit.

Nếu property bị thiếu, auto-configuration có thể không tạo model, hoặc model được tạo nhưng request bị provider từ chối khi gọi. Phân biệt hai trường hợp qua condition report và exception: lỗi tạo bean thường xảy ra lúc startup; lỗi xác thực HTTP thường xảy ra lúc gửi request.

### 9. Phân biệt lỗi cấu hình với lỗi kết nối provider

Một số ứng dụng khởi động thành công dù provider endpoint chưa truy cập được vì kết nối mạng chỉ được tạo khi gửi request đầu tiên. Khi đó, việc context start thành công không chứng minh tích hợp AI đã hoạt động.

Thực hiện smoke test trong môi trường kiểm thử:

1. Xác nhận bean model/client được tạo.
2. Kiểm tra endpoint và credential bằng một request nhỏ tới model được phép sử dụng.
3. Đặt timeout hợp lý và ghi nhận status code, request correlation ID nếu provider hỗ trợ.
4. Phân biệt lỗi xác thực, quota/rate limit, model không khả dụng, timeout và lỗi mạng.
5. Không retry vô hạn; retry có giới hạn chỉ cho lỗi tạm thời phù hợp.

Không đưa nội dung nhạy cảm của prompt hoặc credential vào log. Nếu cần kiểm tra mạng, dùng hostname và endpoint đã cấu hình, xác nhận DNS/TLS/proxy/firewall từ đúng môi trường chạy ứng dụng. Máy phát triển truy cập được provider không có nghĩa container hoặc CI cũng truy cập được.

### 10. Các nguyên nhân dễ bị bỏ sót

**Component scan không bao phủ package ứng dụng.** `@SpringBootApplication` thường xác định package gốc để component scan. Nếu service hoặc cấu hình nằm ngoài package tree đó, bean có thể không được phát hiện. Đặt class main ở package gốc hợp lý hoặc khai báo phạm vi scan có chủ đích.

**Profile khác nhau giữa local và CI.** Máy cá nhân có file cấu hình hoặc biến môi trường mà CI không có. Ghi nhận profile hoạt động và kiểm tra cấu hình bắt buộc ở từng môi trường.

**Nhiều provider trên cùng classpath.** Nhiều starter có thể tạo nhiều bean model. Khi đó, injection theo kiểu đơn lẻ có thể mơ hồ. Chọn provider cụ thể qua bean configuration hoặc qualifier và đặt tên rõ ràng.

**Bean tùy chỉnh làm thay đổi điều kiện.** Auto-configuration thường lùi lại khi đã có bean phù hợp. Một bean tùy chỉnh thiếu property hoặc được tạo sớm có thể khiến cấu hình mặc định không chạy như mong đợi. So sánh condition report trước và sau khi thêm bean tùy chỉnh.

**Lệch Java giữa build và runtime.** Build thành công bằng JDK mới nhưng container dùng runtime cũ có thể tạo lỗi class version hoặc thiếu API. Kiểm tra `java -version`, Maven/Gradle JVM và base image.

**Artifact name thay đổi giữa các release.** Tên starter và property prefix có thể thay đổi qua các thế hệ Spring AI. Dùng ví dụ dependency từ tài liệu không cùng release là nguyên nhân phổ biến gây sai tọa độ hoặc cấu hình.

### 11. Quy trình chẩn đoán thực tế

Khi nhận một lỗi startup mới, có thể đi theo checklist sau:

1. **Thu thập bằng chứng:** lưu stack trace đầy đủ, JDK, profile, lệnh chạy và thời điểm lỗi; che credential và dữ liệu nhạy cảm.
2. **Xác định lớp lỗi:** dependency resolution, linkage, bean creation, property binding hay kết nối provider.
3. **Kiểm tra dependency:** xem Maven effective POM/tree hoặc Gradle dependency insight; xác nhận BOM, starter và runtime scope.
4. **Bật report:** chạy với `--debug` hoặc xem Actuator conditions nếu endpoint an toàn và khả dụng.
5. **Đối chiếu điều kiện:** tìm lý do auto-configuration bị bỏ qua hoặc bean factory thất bại.
6. **Kiểm tra cấu hình:** xác nhận profile, property prefix, credential, endpoint và model identifier.
7. **Sửa nguyên nhân nhỏ nhất:** thay đúng dependency, property hoặc bean configuration có vấn đề.
8. **Xác minh:** chạy build, test context, khởi động ứng dụng và smoke test một lời gọi AI.
9. **Ghi lại kết quả:** lưu bộ version, cấu hình không bí mật và lệnh tái hiện để nhóm có thể xử lý lần sau.

Nếu lỗi vẫn còn, tạo một reproducer tối thiểu chỉ gồm Spring Boot, Spring AI BOM, một provider starter và cấu hình cần thiết. Loại bỏ dependency hoặc cấu hình không liên quan từng bước để xác định thành phần gây xung đột. Không cần xóa toàn bộ cache hay thay nhiều phiên bản cùng lúc khi chưa có dấu hiệu cho thấy cache hoặc nhiều dependency đang là nguyên nhân.

### Tóm tắt dấu hiệu và hành động

| Lớp kiểm tra | Công cụ hoặc bằng chứng | Mục tiêu |
| --- | --- | --- |
| Dependency | Maven `effective-pom`, `dependency:tree`; Gradle `dependencies`, `dependencyInsight` | Xác nhận đúng artifact, version và runtime scope |
| Auto-configuration | `--debug`, Condition Evaluation Report, Actuator `conditions` | Biết cấu hình nào match và vì sao cấu hình khác bị bỏ qua |
| Bean | Stack trace, bean name/type, component scan, qualifier | Tìm bean thiếu, trùng hoặc tạo thất bại |
| Property | Active profile, cấu hình đã bind, biến môi trường và secret store | Xác nhận đúng giá trị mà ứng dụng thực sự nhận |
| Provider runtime | HTTP status, endpoint, timeout, DNS/TLS và quota | Phân biệt lỗi cấu hình với lỗi dịch vụ hoặc mạng |
| Xác minh | Build, context test, startup và smoke test | Đảm bảo sửa lỗi không chỉ che triệu chứng |

Khi tích hợp Spring AI vào Spring Boot, dependency graph quyết định những lớp và auto-configuration nào có mặt; condition evaluation report giải thích vì sao bean được hoặc không được tạo; còn cấu hình provider quyết định khả năng gửi request thực tế. Kết hợp ba nguồn bằng chứng này sẽ giúp chẩn đoán có hệ thống, khôi phục ứng dụng và giữ bộ dependency có thể tái lập.
