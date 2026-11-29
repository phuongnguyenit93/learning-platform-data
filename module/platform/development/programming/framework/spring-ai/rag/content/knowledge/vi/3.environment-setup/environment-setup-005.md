# Cấu hình thông tin xác thực, endpoint và profile bên ngoài mã nguồn

## Vì sao phải tách cấu hình khỏi mã nguồn?

Ứng dụng Spring AI RAG thường kết nối đến nhiều dịch vụ: mô hình chat, mô hình embedding, vector store, cơ sở dữ liệu metadata và các nguồn tài liệu. Mỗi môi trường phát triển, kiểm thử và production có thể sử dụng endpoint, model, tài khoản hoặc quyền truy cập khác nhau.

Nếu ghi trực tiếp API key, mật khẩu, URL nội bộ hay tên model vào mã nguồn, mỗi lần đổi môi trường có thể buộc phải sửa và đóng gói lại ứng dụng. Thông tin nhạy cảm cũng dễ bị đưa vào Git, log, bản build hoặc ảnh container. Khi một khóa bị lộ, việc thu hồi và xác định nơi đã sử dụng khóa đó sẽ khó khăn hơn.

Spring Boot hỗ trợ **externalized configuration**: ứng dụng đọc cấu hình từ nhiều nguồn bên ngoài như file cấu hình, biến môi trường, tham số dòng lệnh và hệ thống quản lý bí mật. Spring AI sử dụng cơ chế cấu hình của Spring Boot để nhận thông tin xác thực, endpoint và tùy chọn cho các mô hình hoặc vector store.

Mục tiêu là để cùng một artifact ứng dụng có thể chạy ở nhiều môi trường bằng cấu hình được cấp tại thời điểm triển khai. Với module **SPRING_AI_RAG**, cách tổ chức này giúp thay endpoint, model và thông tin kết nối mà không phải đưa bí mật vào mã nguồn, đồng thời tạo nền tảng để quản lý quyền truy cập, quan sát pipeline và kiểm soát chi phí.

## Những loại cấu hình cần quản lý

Nên phân biệt cấu hình vận hành thông thường với thông tin xác thực.

| Loại cấu hình | Ví dụ | Đặc điểm |
|---|---|---|
| Thông tin xác thực | API key, mật khẩu database, token truy cập | Bí mật, cần giới hạn người và tiến trình được đọc |
| Endpoint | URL dịch vụ chat, embedding, vector store, database | Có thể thay đổi theo môi trường; cần xác định nguồn tin cậy |
| Profile | dev, test, staging, prod | Chọn nhóm cấu hình phù hợp khi khởi động |
| Tùy chọn mô hình | Tên model, timeout, giới hạn token, tham số sinh | Có thể thay đổi theo năng lực và ngân sách của môi trường |
| Cấu hình RAG | Top K, ngưỡng tương đồng, giới hạn context | Nên được đánh giá và điều chỉnh theo chất lượng truy xuất |

Một ứng dụng có thể sử dụng nhiều credential riêng biệt. Ví dụ, API key cho chat model không nhất thiết có quyền gọi embedding model; tài khoản vector store cũng nên có quyền tối thiểu trên schema hoặc collection mà ứng dụng cần dùng. Không nên dùng một khóa quản trị chung cho tất cả dịch vụ.

## Spring Boot đọc cấu hình từ đâu?

Spring Boot tổng hợp thuộc tính từ nhiều nguồn. Những nguồn thường dùng trong ứng dụng là:

- **File cấu hình đóng gói:** application.yml cung cấp giá trị mặc định không nhạy cảm.
- **File cấu hình bên ngoài:** application-dev.yml, application-prod.yml hoặc file ở thư mục cấu hình do môi trường triển khai quản lý.
- **Biến môi trường:** nhận endpoint, profile và bí mật được nền tảng triển khai cấp cho tiến trình.
- **Tham số dòng lệnh:** ghi đè một số thuộc tính cho một lần chạy hoặc một tác vụ cụ thể.
- **Nguồn bí mật chuyên dụng:** secret manager, kho bí mật của nền tảng container hoặc file được mount với quyền đọc giới hạn.

Các nguồn cấu hình có độ ưu tiên khác nhau. Thông thường, tham số dòng lệnh có thể ghi đè giá trị từ file cấu hình; biến môi trường cũng có thể cung cấp giá trị thay thế cho file. Cần xem thứ tự ưu tiên chính xác của phiên bản Spring Boot và loại nguồn cấu hình đang sử dụng nếu một thuộc tính được khai báo ở nhiều nơi.

Spring Boot hỗ trợ relaxed binding để ánh xạ tên thuộc tính giữa dạng YAML, system property và biến môi trường. Với thuộc tính dạng placeholder, ứng dụng có thể tham chiếu tên biến môi trường do nhóm triển khai quy ước, chẳng hạn OPENAI_API_KEY, mà không cần ghi giá trị bí mật vào file.

Lưu ý: Spring Boot không tự động nạp mọi file có tên .env theo cách một số công cụ JavaScript thực hiện. Nếu chọn dùng file .env, cần có cơ chế rõ ràng để đưa giá trị vào môi trường của tiến trình hoặc tích hợp một thư viện phù hợp; không nên giả định file đó sẽ tự được đọc.

## Khai báo placeholder trong application.yml

Có thể giữ cấu trúc cấu hình trong application.yml và yêu cầu giá trị nhạy cảm đến từ biến môi trường. Ví dụ sau sử dụng tích hợp OpenAI của Spring AI; namespace và tên thuộc tính cần đối chiếu với phiên bản Spring AI và provider mà dự án đang dùng.

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
  # Ví dụ cho ứng dụng dùng JDBC database; cấu hình vector store khác tùy provider.
  datasource:
    url: ${VECTOR_DB_JDBC_URL}
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}
~~~

Trong cấu hình trên:

- OPENAI_API_KEY là khóa xác thực do môi trường cấp.
- OPENAI_BASE_URL xác định endpoint của dịch vụ mô hình. Giá trị mặc định minh họa là endpoint dịch vụ OpenAI; khi dùng máy chủ tương thích API hoặc gateway nội bộ, hãy đặt URL phù hợp.
- OPENAI_CHAT_MODEL xác định model mà ứng dụng sẽ gọi.
- Các biến VECTOR_DB_* cung cấp thông tin kết nối database dùng cho vector store hoặc dữ liệu liên quan.

Cú pháp placeholder có dạng ${TEN_BIEN:gia-tri-mac-dinh}. Phần sau dấu hai chấm là giá trị mặc định nếu biến chưa được đặt. Với credential, thường nên bỏ giá trị mặc định để ứng dụng thất bại sớm khi thiếu cấu hình. Không đặt API key giả hoặc mật khẩu mặc định trong file đóng gói để làm cho ứng dụng khởi động thành công.

Endpoint cần thuộc miền hoặc mạng đã được tổ chức cho phép. Khi kết nối qua mạng, ưu tiên HTTPS và xác thực chứng thư đúng cách. Không cho phép người dùng cuối truyền URL tùy ý để thay đổi endpoint của model hoặc retriever; cách làm đó có thể tạo lỗ hổng SSRF hoặc khiến dữ liệu được gửi đến dịch vụ ngoài dự kiến.

## Cấp biến môi trường khi chạy ứng dụng

Biến môi trường được tiến trình kế thừa từ môi trường khởi chạy. Đây là cách thuận tiện cho phát triển cục bộ, container và nền tảng triển khai.

### Trên Windows PowerShell

Có thể đặt biến trong cửa sổ PowerShell hiện tại trước khi chạy ứng dụng:

~~~powershell
$env:OPENAI_API_KEY = "<api-key-do-nha-cung-cap-cap>"
$env:OPENAI_BASE_URL = "https://api.openai.com"
$env:OPENAI_CHAT_MODEL = "<ten-model>"
$env:VECTOR_DB_JDBC_URL = "jdbc:postgresql://localhost:5432/rag"
$env:VECTOR_DB_USERNAME = "<database-user>"
$env:VECTOR_DB_PASSWORD = "<database-password>"
$env:SPRING_PROFILES_ACTIVE = "dev"

.\mvnw.cmd spring-boot:run
~~~

Các biến được đặt theo cách này có phạm vi trong tiến trình PowerShell hiện tại và những tiến trình được khởi chạy từ nó. Khi đóng cửa sổ, môi trường của cửa sổ đó kết thúc. Cách này phù hợp để thử nghiệm cục bộ, nhưng không nên ghi bí mật thật vào script được commit hoặc chia sẻ.

### Trên Linux hoặc macOS

Có thể export biến trong shell trước khi khởi động:

~~~bash
export OPENAI_API_KEY="<api-key-do-nha-cung-cap-cap>"
export OPENAI_BASE_URL="https://api.openai.com"
export OPENAI_CHAT_MODEL="<ten-model>"
export VECTOR_DB_JDBC_URL="jdbc:postgresql://localhost:5432/rag"
export VECTOR_DB_USERNAME="<database-user>"
export VECTOR_DB_PASSWORD="<database-password>"
export SPRING_PROFILES_ACTIVE="dev"

./mvnw spring-boot:run
~~~

Trong CI/CD hoặc môi trường production, nên cấu hình biến trong phần quản lý secrets của nền tảng. Pipeline chỉ nên chuyển bí mật đến job hoặc service cần dùng, giới hạn quyền đọc và tránh in giá trị ra log.

Nếu thay đổi biến môi trường sau khi ứng dụng đã khởi động, tiến trình đang chạy thường không tự nhận giá trị mới. Cần khởi động lại ứng dụng hoặc dùng cơ chế cập nhật cấu hình động đã được thiết kế và kiểm soát riêng.

## Tổ chức cấu hình theo profile

Spring profile cho phép chọn nhóm cấu hình theo môi trường. Một cách tổ chức phổ biến là để giá trị dùng chung trong application.yml, sau đó tạo file application-dev.yml, application-test.yml và application-prod.yml cho các khác biệt của từng môi trường.

Ví dụ, file application.yml có thể chứa các thuộc tính chung:

~~~yaml
spring:
  application:
    name: rag-service
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

File application-dev.yml có thể xác định một số giá trị phục vụ phát triển:

~~~yaml
logging:
  level:
    org.springframework.ai: DEBUG

app:
  rag:
    top-k: 3
    similarity-threshold: 0.65
~~~

File application-prod.yml có thể đặt các giới hạn vận hành chặt hơn:

~~~yaml
logging:
  level:
    org.springframework.ai: INFO

app:
  rag:
    top-k: 5
    similarity-threshold: 0.72
~~~

Các thuộc tính app.rag trong ví dụ là cấu hình riêng của ứng dụng; để sử dụng chúng, cần ánh xạ vào lớp cấu hình phù hợp, chẳng hạn bằng @ConfigurationProperties. Chúng không phải thuộc tính mặc định của Spring AI.

Kích hoạt profile bằng biến môi trường:

~~~bash
export SPRING_PROFILES_ACTIVE=dev
~~~

Hoặc truyền tham số khi chạy:

~~~bash
./mvnw spring-boot:run -Dspring-boot.run.arguments="--spring.profiles.active=dev"
~~~

Trong production, nền tảng triển khai nên chọn profile phù hợp thay vì đóng cứng profile vào mã nguồn. Tránh khai báo credential thật trong application-dev.yml hoặc application-prod.yml rồi commit lên Git. File profile nên chứa các khác biệt không nhạy cảm hoặc placeholder trỏ đến nguồn bí mật.

## Đặt file cấu hình bên ngoài artifact

Khi cần quản lý cấu hình dưới dạng file, có thể đặt file ở thư mục bên ngoài dự án hoặc bên ngoài JAR. Spring Boot tìm cấu hình ở các vị trí mặc định, bao gồm một số vị trí classpath và thư mục làm việc hiện tại như ./config. File bên ngoài có thể ghi đè giá trị mặc định được đóng gói trong ứng dụng.

Ví dụ cấu trúc khi triển khai:

~~~text
rag-service/
  rag-service.jar
  config/
    application.yml
    application-prod.yml
~~~

Có thể yêu cầu Spring Boot đọc thêm một thư mục cấu hình cụ thể bằng biến môi trường SPRING_CONFIG_ADDITIONAL_LOCATION. Ví dụ:

~~~bash
export SPRING_CONFIG_ADDITIONAL_LOCATION=file:/etc/rag-service/
export SPRING_PROFILES_ACTIVE=prod
java -jar rag-service.jar
~~~

Đường dẫn bổ sung phải tồn tại và được tiến trình có quyền đọc. Với cấu hình file dạng location, cần chú ý dấu gạch chéo cuối đường dẫn thư mục và cú pháp file: theo tài liệu Spring Boot. Nếu dùng additional-location, các vị trí được chỉ định sẽ được thêm vào nhóm vị trí cấu hình mặc định; nếu muốn thay thế hoàn toàn nhóm vị trí mặc định, có thể dùng cơ chế location tương ứng của Spring Boot.

File cấu hình bên ngoài vẫn có thể chứa bí mật dạng văn bản thuần. Vì vậy, hãy giới hạn quyền đọc ở cấp hệ điều hành, tránh đưa file vào image hoặc kho mã nguồn và dùng secret manager khi môi trường yêu cầu quản lý vòng đời khóa tập trung.

## Nạp bí mật từ file được mount

Trong container hoặc môi trường điều phối, nền tảng có thể mount mỗi bí mật thành một file riêng. Spring Boot hỗ trợ config tree để ánh xạ tên file thành tên thuộc tính cấu hình.

Ví dụ, thư mục bí mật được mount tại /run/secrets và chứa file có tên spring.ai.openai.api-key. Nội dung file là API key. Có thể khai báo:

~~~yaml
spring:
  config:
    import: optional:configtree:/run/secrets/
~~~

Spring Boot sẽ ánh xạ tên file thành thuộc tính và nội dung file thành giá trị. Nhờ vậy, ứng dụng không cần chép bí mật vào application.yml. Từ khóa optional cho phép ứng dụng tiếp tục nếu thư mục không tồn tại; với bí mật bắt buộc trong production, cân nhắc bỏ optional để ứng dụng dừng khi không có cấu hình cần thiết.

Tên file trong config tree cần tương ứng chính xác với tên thuộc tính mà thư viện tích hợp sử dụng. Cũng cần kiểm tra quyền đọc file, cách nền tảng cập nhật secret và liệu ứng dụng có cần restart để nhận phiên bản mới hay không.

## Quản lý endpoint cho chat, embedding và vector store

Một ứng dụng RAG có thể gọi nhiều dịch vụ khác nhau. Không nên giả định mọi dịch vụ đều dùng chung một base URL hoặc một credential.

| Thành phần | Cấu hình thường cần | Điều cần xác minh |
|---|---|---|
| Chat model | API key, base URL, model name, timeout | Endpoint đúng provider, model có quyền truy cập và hỗ trợ chức năng cần dùng |
| Embedding model | Credential, endpoint, model embedding | Vector được tạo từ cùng không gian embedding với dữ liệu đã lập chỉ mục |
| Vector store | Host/port hoặc JDBC URL, database, username, password, TLS | Schema/collection đúng, quyền tối thiểu và kết nối an toàn |
| Nguồn tài liệu | Endpoint, token hoặc quyền truy cập file/object storage | Chỉ nạp nguồn được phê duyệt và xử lý quyền đọc phù hợp |

Khi đổi embedding model, cần cân nhắc tính tương thích với vector đã lưu. Các embedding model khác nhau có thể tạo vector có số chiều hoặc không gian biểu diễn khác nhau. Việc thay model thường đòi hỏi tạo lại embedding và lập chỉ mục lại dữ liệu; chỉ đổi tên model trong cấu hình mà tiếp tục truy vấn vector cũ có thể làm kết quả tìm kiếm sai hoặc không tương thích.

Endpoint cũng ảnh hưởng đến nơi dữ liệu được gửi. Nếu dùng gateway nội bộ, cần xác minh gateway xử lý dữ liệu, xác thực và ghi log theo chính sách của tổ chức. Không nên tự động chuyển sang endpoint dự phòng bên ngoài khi endpoint nội bộ lỗi nếu chưa có quyết định về quyền chia sẻ dữ liệu.

## Kiểm tra cấu hình khi ứng dụng khởi động

Một ứng dụng nên phát hiện cấu hình thiếu hoặc sai càng sớm càng tốt. Có thể kiểm tra các điều kiện như:

- Profile đang hoạt động đúng với môi trường triển khai.
- API key bắt buộc đã được cấp và không phải chuỗi rỗng.
- Endpoint có scheme và host hợp lệ, thuộc danh sách được phép.
- Model name được khai báo và tài khoản có quyền sử dụng.
- Database URL, schema và quyền truy cập vector store đúng.
- Timeout và giới hạn tài nguyên có giá trị hợp lý.

Có thể dùng validation trên lớp @ConfigurationProperties cho các thuộc tính do ứng dụng quản lý. Với cấu hình provider do Spring AI quản lý, nên dựa vào validation và thông báo lỗi của phiên bản thư viện, đồng thời bổ sung kiểm tra kết nối phù hợp. Không nên in giá trị API key hoặc mật khẩu trong thông báo lỗi.

Một health check nên xác định rõ nó kiểm tra điều gì. Kiểm tra tiến trình khởi động thành công không chứng minh rằng model endpoint, embedding service và vector store đều truy cập được. Có thể cung cấp readiness check hoặc một phép kiểm tra kết nối nhẹ, nhưng tránh gọi mô hình tốn phí ở tần suất cao chỉ để kiểm tra trạng thái.

## Bảo vệ thông tin xác thực và cấu hình

Credential là quyền truy cập vào dịch vụ. Nếu lộ API key, người khác có thể tiêu thụ hạn mức, đọc hoặc thay đổi dữ liệu tùy quyền của khóa. Các nguyên tắc sau cần được áp dụng xuyên suốt vòng đời triển khai:

1. **Không commit bí mật:** thêm file cấu hình cục bộ có chứa secret vào .gitignore, nhưng nhớ rằng .gitignore không xóa bí mật đã từng được commit. Nếu khóa đã bị đưa lên repository, cần thu hồi hoặc rotate khóa và xử lý lịch sử theo quy trình của tổ chức.
2. **Cấp quyền tối thiểu:** tạo credential riêng theo ứng dụng, môi trường và dịch vụ; giới hạn quyền, phạm vi mạng và hạn mức sử dụng.
3. **Quản lý vòng đời:** đặt ngày hết hạn nếu dịch vụ hỗ trợ, có quy trình rotate và thu hồi khi nhân sự hoặc workload thay đổi.
4. **Che dữ liệu trong log:** không ghi API key, mật khẩu, token, header Authorization, prompt hoặc tài liệu nhạy cảm vào log và trace. Kiểm tra cả log debug của HTTP client và thư viện tích hợp.
5. **Giới hạn quyền đọc cấu hình:** chỉ tiến trình và người vận hành có trách nhiệm mới được đọc file secret hoặc secret store.
6. **Bảo vệ endpoint:** dùng TLS, xác minh chứng thư và kiểm soát endpoint được phép. Không lấy endpoint từ nội dung tài liệu RAG hay yêu cầu của người dùng.
7. **Tách môi trường:** dùng khóa và database riêng cho dev, test và production để thử nghiệm không ảnh hưởng dữ liệu thật.
8. **Kiểm soát trang quản trị:** hạn chế quyền truy cập các endpoint hiển thị environment hoặc configuration properties; chúng có thể tiết lộ cấu trúc và giá trị cấu hình nếu không được bảo vệ đúng cách.

Khi một bí mật bị lộ, chỉ xóa nó khỏi file hiện tại là chưa đủ. Cần thu hồi hoặc rotate credential, rà soát log và lịch sử lưu trữ, kiểm tra mức sử dụng bất thường, rồi triển khai giá trị mới qua kênh bí mật đã được phê duyệt.

## Lỗi cấu hình thường gặp

**Ứng dụng khởi động nhưng API key rỗng.** Placeholder có thể trỏ đến biến môi trường sai tên hoặc không được truyền vào tiến trình. Hãy kiểm tra tên thuộc tính, tên biến và môi trường của chính tiến trình chạy ứng dụng; không in giá trị bí mật để kiểm tra.

**Profile không được kích hoạt.** File application-prod.yml sẽ không được áp dụng chỉ vì file tồn tại. Cần kích hoạt profile prod qua SPRING_PROFILES_ACTIVE hoặc tham số tương ứng và xác nhận profile đang hoạt động.

**Endpoint bị ghi đè ngoài dự kiến.** Một biến môi trường hoặc tham số dòng lệnh có thể có độ ưu tiên cao hơn file YAML. Hãy kiểm tra nguồn cấu hình và thứ tự ưu tiên, đồng thời tránh khai báo cùng một thuộc tính ở nhiều nơi nếu không cần thiết.

**Dùng nhầm endpoint giữa các môi trường.** Ứng dụng dev có thể vô tình gọi production hoặc gửi dữ liệu thử nghiệm đến dịch vụ thật. Cần đặt endpoint theo profile và xác thực host được phép trước khi khởi chạy.

**Thay embedding model nhưng giữ vector cũ.** Không gian vector có thể không tương thích. Cần lập kế hoạch tạo lại embedding, xây dựng index mới và chuyển đổi có kiểm soát.

**Nghĩ rằng file .env tự động được Spring Boot đọc.** Spring Boot không tự động nạp file này trong cấu hình mặc định. Hãy truyền biến vào tiến trình hoặc cấu hình rõ cơ chế import phù hợp.

**Đổi secret nhưng ứng dụng vẫn dùng giá trị cũ.** Tiến trình thường giữ cấu hình đã đọc lúc khởi động. Cần restart hoặc dùng giải pháp refresh được thiết kế rõ ràng; không giả định mọi provider client tự cập nhật credential.

## Ghi nhớ

Spring Boot externalized configuration cho phép ứng dụng Spring AI nhận credential, endpoint và profile từ môi trường triển khai thay vì nhúng vào mã nguồn. Hãy giữ giá trị mặc định không nhạy cảm trong application.yml, dùng profile để mô tả khác biệt giữa các môi trường và cấp bí mật qua biến môi trường, file được mount hoặc secret manager. Cấu hình đúng cần được kiểm tra cùng quyền truy cập, endpoint, khả năng kết nối và việc che dữ liệu trong log; với RAG, cần quản lý riêng chat model, embedding model, vector store và nguồn tài liệu để tránh gửi dữ liệu đến dịch vụ ngoài dự kiến.
