# Cấu hình theo môi trường mà không đưa bí mật vào mã nguồn

Ứng dụng MyBatis tích hợp Spring Boot cần thay đổi datasource, timeout, pool và mức log giữa môi trường phát triển, kiểm thử và sản xuất. Các thông tin vận hành có thể nằm trong cấu hình được quản lý cùng mã nguồn, nhưng mật khẩu, token và khóa truy cập phải được cung cấp từ nguồn bí mật của môi trường chạy.

Cách tổ chức tốt là giữ cùng một artifact cho nhiều môi trường, đưa các giá trị thay đổi vào hệ thống external configuration của Spring Boot và xác định rõ nguồn cấp từng bí mật. MyBatis nhận datasource đã cấu hình từ Spring; không cần chèn mật khẩu vào mapper XML hoặc vào câu SQL.

## 1. Phân loại giá trị trước khi đặt vào cấu hình

| Nhóm | Ví dụ | Cách quản lý thường dùng |
|---|---|---|
| Cấu hình chức năng MyBatis | Mapper locations, camel-case mapping | Có thể quản lý cùng mã nguồn |
| Tham số vận hành | Pool size, timeout, mức log | Giá trị mặc định hợp lý trong cấu hình, ghi đè theo môi trường |
| Định danh môi trường | Tên database, schema, endpoint | Ngoại hóa khi cần; xem xét mức nhạy cảm của hệ thống |
| Bí mật | Mật khẩu database, token, private key | Secret manager, tệp bí mật được mount hoặc cơ chế cấp bí mật của nền tảng |

Tên người dùng hoặc URL không phải lúc nào cũng là bí mật, nhưng URL có thể chứa thông tin xác thực nếu được viết theo dạng nhúng credential. Không coi toàn bộ URL là dữ liệu có thể log công khai mà chưa kiểm tra cấu trúc.

Một placeholder trong source không phải mật khẩu; giá trị thực được cung cấp lúc chạy mới là phần cần bảo vệ.

## 2. Giữ cấu hình chung không chứa bí mật

`application.yml` có thể chứa các lựa chọn ổn định:

```yaml
spring:
  application:
    name: catalog-service

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 10
```

Ví dụ không có password, host sản xuất hoặc tài khoản thật. Đường dẫn mapper và chính sách ánh xạ có thể giống nhau giữa các môi trường.

Không cần tạo một bản build khác chỉ để thay URL hoặc mật khẩu. Việc cấu hình khi chạy giúp giảm số artifact phải quản lý và tránh nhúng bí mật vào JAR.

Các số timeout và pool trong bài chỉ minh họa cách ngoại hóa. Giá trị thực tế cần được chọn theo tải, giới hạn cơ sở dữ liệu và hành vi truy vấn của ứng dụng.

## 3. Dùng profile cho khác biệt môi trường, không dùng để cất mật khẩu

Cấu trúc resources:

```text
application.yml
application-dev.yml
application-test.yml
application-prod.yml
mybatis/mapper/...
```

`application-dev.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/catalog_dev}
    username: ${DB_USERNAME:catalog_dev}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: ${DB_POOL_SIZE:5}
```

`application-prod.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: ${DB_POOL_SIZE:20}

mybatis:
  configuration:
    default-statement-timeout: ${SQL_TIMEOUT_SECONDS:10}
```

Ví dụ dùng PostgreSQL và Hikari; dự án cần driver cùng hạ tầng phù hợp. Với pool khác, không sao chép nguyên nhóm `hikari` rồi kỳ vọng nó có tác dụng.

Mật khẩu không có fallback trong cả hai profile. Giá trị kiểu `${DB_PASSWORD:password}` dễ làm ứng dụng chạy bằng một bí mật mặc định ngoài ý muốn, nên không dùng làm chính sách cho môi trường cần xác thực thật.

Kích hoạt profile từ môi trường triển khai, chẳng hạn bằng `SPRING_PROFILES_ACTIVE=prod`. File `application-prod.yml` vẫn là một phần của source nếu được commit; tên profile không làm nội dung của nó trở thành bí mật.

## 4. Placeholder là hợp đồng đầu vào, cần kiểm tra rõ ràng

Cấu hình:

```yaml
spring:
  datasource:
    password: ${DB_PASSWORD}
```

thể hiện ý định lấy mật khẩu từ môi trường thay vì cung cấp giá trị mặc định. Nhưng cần kiểm tra cách binding và khởi tạo thực tế để biết ứng dụng phát hiện thiếu biến tại thời điểm nào.

Tùy đường sử dụng thuộc tính, cấu hình thiếu có thể gây lỗi giải quyết placeholder, lỗi kết nối hoặc bị phát hiện muộn khi datasource được dùng. Đừng chỉ dựa vào việc không có fallback để kết luận mọi ứng dụng đều fail ngay ở cùng một bước.

Nếu dự án yêu cầu xác thực bằng mật khẩu và muốn kiểm tra tường minh, có thể thêm một kiểm tra khởi tạo nhỏ:

```java
package com.example.catalog.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class DatabaseSecretValidation {
    public DatabaseSecretValidation(
            @Value("${spring.datasource.password}") String password) {
        if (password.isBlank()) {
            throw new IllegalStateException(
                "Thiếu mật khẩu datasource bắt buộc"
            );
        }
    }
}
```

Với cơ chế `@Value` giải quyết placeholder tiêu chuẩn, một biến bắt buộc không giải quyết được sẽ làm tạo bean thất bại; kiểm tra bổ sung ngăn giá trị rỗng. Thông báo không chứa chính mật khẩu.

Đây là ví dụ cho ứng dụng dùng password. Nếu hệ thống dùng cơ chế xác thực khác như danh tính được quản lý hoặc chứng thư, hãy kiểm tra đúng đầu vào bắt buộc của cơ chế đó, không ép phải có một password không được sử dụng.

Ngoài kiểm tra cấu hình, cần có kiểm tra kết nối hoặc readiness phù hợp để biết datasource thực sự truy cập được cơ sở dữ liệu. Không in bí mật ra log để chứng minh chúng đã được cấp.

## 5. Cấp biến môi trường khi chạy

Nền tảng triển khai hoặc công cụ quản lý bí mật có thể đưa các giá trị sau vào tiến trình:

```text
SPRING_PROFILES_ACTIVE
DB_URL
DB_USERNAME
DB_PASSWORD
DB_POOL_SIZE
SQL_TIMEOUT_SECONDS
```

Một lựa chọn khác là dùng trực tiếp tên thuộc tính theo quy tắc biến môi trường của Spring Boot, chẳng hạn `SPRING_DATASOURCE_PASSWORD`. Nên chọn một hợp đồng nhất quán để người vận hành biết cần cấp tên nào và nơi nào tiêu thụ nó.

Biến môi trường giúp tránh ghi literal vào source, nhưng không phải một kho bí mật có kiểm soát truy cập độc lập. Công cụ chẩn đoán, tiến trình có quyền phù hợp hoặc cấu hình CI có thể đọc/hiển thị chúng. Cần xem xét cách nền tảng cấp, giới hạn quyền và che giá trị trong log.

Không truyền mật khẩu dạng literal qua command line chỉ để nhanh hơn:

```text
--spring.datasource.password=GIATRI_BIMAT
```

Cách đó có thể đưa bí mật vào lịch sử lệnh, danh sách tham số tiến trình hoặc log khởi chạy. Chọn cơ chế cấp bí mật mà môi trường đã hỗ trợ.

## 6. Một cách nhập mật khẩu cục bộ không ghi literal vào lệnh

Trong phiên phát triển PowerShell, có thể nhập tương tác rồi chỉ cấp cho tiến trình con:

```powershell
$env:SPRING_PROFILES_ACTIVE = 'dev'
$env:DB_URL = 'jdbc:postgresql://localhost:5432/catalog_dev'
$env:DB_USERNAME = 'catalog_dev'

$localDbSecret = Read-Host 'Database password' -AsSecureString
$env:DB_PASSWORD = [System.Net.NetworkCredential]::new(
    '', $localDbSecret
).Password

try {
    java -jar target/catalog-service.jar
}
finally {
    Remove-Item Env:DB_PASSWORD -ErrorAction SilentlyContinue
    $localDbSecret.Dispose()
}
```

Thay tên JAR bằng artifact thực tế. Đoạn lệnh tránh đặt password literal vào nội dung command, nhưng khi được chuyển thành biến môi trường thì giá trị vẫn là chuỗi mà tiến trình ứng dụng cần đọc. Không coi `SecureString` ở bước nhập là bảo đảm rằng toàn bộ quá trình chạy không có plaintext trong bộ nhớ.

Tránh dùng lệnh tạo biến môi trường vĩnh viễn cho mọi máy/người dùng chỉ để chạy thử một ứng dụng. Giữ phạm vi cấp bí mật phù hợp với phiên phát triển hoặc công cụ chạy dự án.

## 7. Tệp .env không tự được Spring Boot nạp

Một file như:

```text
.env
```

có thể được Docker Compose, IDE, script hoặc một thư viện riêng đọc rồi chuyển thành biến môi trường. Nhưng chỉ tạo file `.env` cạnh dự án không bảo đảm Spring Boot mặc định sẽ đọc nó.

Cần biết thành phần nào thực hiện bước nạp. Nếu không có thành phần đó, ứng dụng vẫn có thể báo thiếu `DB_PASSWORD` dù file `.env` đang tồn tại.

Có thể commit một file mẫu không có bí mật thực:

```dotenv
SPRING_PROFILES_ACTIVE=dev
DB_URL=jdbc:postgresql://localhost:5432/catalog_dev
DB_USERNAME=catalog_dev
DB_PASSWORD=
```

Mẫu chỉ mô tả các tên cần cung cấp. Không dùng một mật khẩu thật hoặc một tài khoản dùng chung đang hoạt động làm “ví dụ”.

Nếu dùng tệp local chứa bí mật, loại trừ đúng tệp khỏi version control và giới hạn quyền đọc. Tuy nhiên, `.gitignore` không xóa dữ liệu đã được commit trước đó và không ngăn file bị đưa vào một artifact qua cấu hình đóng gói khác.

## 8. Cấp bí mật bằng tệp được mount và configtree

Với phiên bản Spring Boot có hỗ trợ Config Data/config tree phù hợp, nền tảng có thể mount bí mật thành các file riêng.

Ví dụ thư mục lúc chạy:

```text
/run/secrets/
  spring.datasource.password
```

Nội dung file là mật khẩu do nền tảng cấp, không nằm trong repository hoặc image ứng dụng.

Cấu hình minh họa:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
```

Trong mô hình này, key `spring.datasource.password` được cung cấp từ tên file trong config tree. Không cần đồng thời khai báo `password: ${DB_PASSWORD}` cho cùng ví dụ nếu mục tiêu là lấy giá trị từ file.

Tiền tố `optional:` có thể dùng khi một vị trí thực sự được phép vắng mặt. Nếu bí mật là bắt buộc ở sản xuất, không thêm `optional:` chỉ để ứng dụng bỏ qua lỗi thiếu mount. Việc import thư mục thành công cũng chưa chứng minh mọi file bắt buộc đều có và có nội dung hợp lệ; vẫn cần kiểm tra đầu vào và kết nối.

Ứng dụng cần quyền đọc file, còn nền tảng cần quản lý quyền sở hữu và mount phù hợp. Không copy file bí mật vào image chỉ để làm đường dẫn tồn tại.

## 9. Cấu hình ngoài artifact và secret manager

Ứng dụng có thể nhận cấu hình ngoài JAR bằng cơ chế external configuration của Spring Boot hoặc tích hợp secret manager của nền tảng. Cần xác định:

- Nguồn nào cung cấp từng key.
- Nguồn nào được ưu tiên khi có nhiều giá trị.
- Cách xác thực để đọc secret manager.
- Cách xử lý khi bí mật chưa sẵn sàng hoặc bị từ chối truy cập.
- Cách cập nhật khi bí mật được xoay vòng.

Tránh tạo vòng lặp “muốn đọc secret manager phải nhúng một secret cố định trong source”. Khi nền tảng có cơ chế danh tính workload hoặc cơ chế cấp quyền tương ứng, hãy dùng theo thiết kế của môi trường.

Một file cấu hình ngoài repository vẫn có thể chứa bí mật và vẫn cần bảo vệ. “Ngoại hóa” chỉ nói rằng giá trị không bị đóng cứng trong artifact; nó không tự cung cấp kiểm soát truy cập, audit hoặc mã hóa.

Không cần thêm một thư viện đọc secret manager riêng nếu nền tảng đã có thể cấp giá trị qua file hoặc môi trường một cách phù hợp. Chọn một đường cấp rõ ràng, tránh nhiều cơ chế cùng ghi đè một password mà không ai biết nguồn cuối cùng.

## 10. Thứ tự ưu tiên có thể làm ứng dụng dùng nhầm giá trị

Spring Boot có nhiều nguồn thuộc tính: file cấu hình, profile, cấu hình ngoài, biến môi trường, system property và đối số khởi chạy. Một số nguồn có thể ghi đè giá trị từ file đóng gói.

Khi phát hiện ứng dụng kết nối nhầm nơi, đừng chỉ mở `application-prod.yml` rồi kết luận cấu hình đúng. Cần kiểm tra:

1. Profile đang hoạt động thực tế.
2. Các vị trí config được import hoặc bổ sung.
3. Biến môi trường và tham số khởi chạy liên quan.
4. Cấu hình datasource được application code tạo thủ công.
5. Factory/mapper đang dùng đúng datasource nào.

Không in toàn bộ `Environment`, system properties hoặc cấu hình datasource ra log để tìm nguồn. Hãy dùng công cụ chẩn đoán có kiểm soát và chỉ hiển thị các thông tin không nhạy cảm cần thiết.

Cũng cần xem các endpoint quản trị như môi trường hoặc configuration properties theo phiên bản và cấu hình thực tế. Không mặc định mọi tên khóa tùy chỉnh đều được che bí mật đầy đủ chỉ vì có cơ chế sanitization.

## 11. MyBatis không phải nơi lưu credential datasource

Trong Spring Boot, URL, username và password thường được cấp cho `DataSource`. MyBatis nhận datasource qua factory.

Không đưa password vào:

- Mapper XML.
- SQL động.
- Annotation `@Select`, `@Update` hoặc các provider SQL.
- `configuration-properties` chỉ để che nó dưới một tên khác.
- Hằng số Java hoặc lớp helper tạo connection riêng.

`mybatis.configuration-properties` cung cấp biến cho MyBatis, không phải kho bí mật và không có cơ chế bảo vệ riêng cho credential. Nếu một biến chứa bí mật bị nội suy vào SQL hoặc được log khi phân tích cấu hình, phạm vi lộ còn rộng hơn.

Với nhiều datasource, ngoại hóa từng bộ credential và gắn mapper/factory đúng tài nguyên. Không dùng một tài khoản quyền cao chung cho mọi datasource chỉ để giảm số biến cấu hình.

## 12. Log SQL và tham số có thể làm lộ dữ liệu

Ngay cả khi password datasource đã được cấp an toàn, log ứng dụng vẫn có thể chứa dữ liệu nhạy cảm từ truy vấn:

```text
email, số điện thoại, token nghiệp vụ, nội dung cá nhân,
chuỗi kết nối có credential, payload được lưu vào database
```

Không bật log SQL/parameter quá chi tiết ở mọi môi trường mà không kiểm tra nội dung. MyBatis và các datasource proxy có thể log ở các lớp khác nhau; tắt một logger chưa chắc tắt mọi đường ghi tham số.

Chọn mức log theo nhu cầu quan sát. Nếu cần chẩn đoán tạm thời, giới hạn phạm vi, thời gian và quyền truy cập log. Che bí mật tại nguồn sinh log khi phù hợp, thay vì chỉ trông chờ hệ thống thu thập log phát hiện mọi giá trị.

Thông báo lỗi kiểm tra secret chỉ nên nói thiếu hoặc không hợp lệ, không đưa giá trị thật vào exception message.

## 13. CI/CD và artifact cũng cần cùng nguyên tắc

Trong pipeline:

- Cấp bí mật từ cơ chế secrets của CI hoặc môi trường triển khai.
- Giới hạn quyền secret cho job và môi trường cần dùng.
- Không bật chế độ in mọi biến hoặc shell tracing khi nó có thể chứa bí mật.
- Không ghi secret đã render vào file rồi đưa file đó thành artifact công khai.
- Kiểm tra image, JAR và các tệp cấu hình được phát hành không nhúng credential thực.

Dùng dữ liệu và tài khoản kiểm thử riêng cho integration test. Không yêu cầu test mặc định dùng mật khẩu sản xuất từ máy lập trình viên.

Nếu pipeline tạo một file cấu hình tạm có bí mật, phải quản lý vòng đời, quyền đọc và nơi xuất bản của file đó. Xóa bản tạm sau khi dùng không làm mất bản đã được upload hoặc ghi vào log trước đó.

## 14. Kiểm thử cấu hình theo môi trường

Những ca kiểm tra có giá trị:

| Kịch bản | Điều cần xác minh |
|---|---|
| Chạy dev với đầu vào được cấp | Datasource và mapper hoạt động, không cần sửa source |
| Thiếu secret bắt buộc | Ứng dụng thất bại rõ ràng theo chính sách, không tự dùng password mặc định |
| Secret rỗng hoặc sai | Phát hiện ở kiểm tra đầu vào/kết nối, thông báo không lộ giá trị |
| Chạy prod bằng artifact đã đóng gói | Nạp đúng config ngoài và đúng profile |
| Config tree thiếu mount hoặc file | Không vô tình bỏ qua đầu vào bắt buộc |
| Hai môi trường dùng cùng JAR | Khác datasource theo cấu hình, không khác logic mapper do build riêng |
| Nhiều datasource | Mapper gắn đúng bộ credential và đúng transaction manager |
| Log/endpoint quản trị | Không hiển thị bí mật qua đường quan sát thông thường |

Test có thể ghi đè URL, username và password bằng giá trị của cơ sở dữ liệu thử nghiệm. Nếu dùng cơ sở dữ liệu được khởi tạo tạm, chỉ cấp thông tin của instance test đó và không commit secret dùng ngoài test.

Ngoài việc khởi động context, nên chạy một mapper query hoặc một giao dịch nhỏ trên dữ liệu fixture để xác nhận datasource thực sự đúng. Kiểm tra cấu hình không chỉ là kiểm tra YAML có parse được.

## 15. Xoay vòng bí mật và xử lý giá trị đã từng commit

Thay file hoặc biến môi trường không bảo đảm connection pool đang chạy lập tức dùng credential mới cho mọi connection. Cần hiểu vòng đời datasource và cơ chế refresh/restart của nền tảng, rồi kiểm thử quy trình xoay vòng phù hợp.

Nếu một mật khẩu thật đã được commit, bước đầu là thu hồi hoặc thay đổi credential theo quy trình của hệ thống. Xóa dòng khỏi phiên bản hiện tại không làm credential cũ biến mất khỏi lịch sử, clone, log hoặc artifact đã phát hành.

Việc xử lý lịch sử repository cần được thực hiện có phối hợp nếu cần; nó không thay thế việc xoay vòng secret. Một giá trị đã lộ không nên tiếp tục được tin cậy chỉ vì file hiện tại đã sạch.

## 16. Một cấu trúc dễ duy trì

Source nên mô tả những key ứng dụng cần, các mặc định vận hành được phép và cách nạp cấu hình. Môi trường chạy cung cấp giá trị thực và quản lý quyền truy cập bí mật. MyBatis nhận datasource đã được Spring cấu hình, còn mapper chỉ chứa SQL và ánh xạ.

Một cấu hình theo môi trường đạt yêu cầu khi cùng artifact chạy được bằng đầu vào bên ngoài, thiếu secret được phát hiện rõ ràng và bí mật không xuất hiện trong source, artifact hoặc log ngoài ý muốn. Giữ đường cấp giá trị ngắn và có thể giải thích giúp cả phát triển lẫn vận hành kiểm soát được ứng dụng.