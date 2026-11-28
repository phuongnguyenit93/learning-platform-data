# Environment input

Ứng dụng không chỉ nhận dữ liệu từ HTTP request, biểu mẫu hoặc tệp. Khi một tiến trình khởi động, nó còn nhận nhiều giá trị từ môi trường thực thi: biến môi trường, tham số dòng lệnh, cấu hình triển khai, secret được inject, metadata của container và thiết lập do nền tảng cloud cung cấp. Những giá trị này quyết định ứng dụng kết nối tới đâu, dùng danh tính nào, ghi dữ liệu vào đâu và bật những chức năng nào.

**Environment input (đầu vào môi trường)** là dữ liệu hoặc cấu hình được tiến trình nhận từ môi trường thực thi và dùng để điều khiển hành vi của ứng dụng. Nguồn phổ biến nhất là environment variables (biến môi trường), nhưng phạm vi còn có cấu hình runtime, tham số khởi chạy, file cấu hình được mount, metadata từ orchestrator và giá trị được truyền từ CI/CD hoặc nền tảng cloud.

Các giá trị này thường được xem là cấu hình vận hành, nhưng chúng vẫn có thể bị thay đổi bởi người triển khai, tài khoản quản trị, pipeline, container orchestrator hoặc tiến trình cha. Nếu ứng dụng dùng chúng mà không xác định nguồn tin cậy, kiểu dữ liệu, giới hạn và quyền sở hữu, environment input có thể trở thành đường tấn công.

## 1. Environment input là gì?

Mỗi tiến trình chạy trong một môi trường có nhiều thuộc tính. Ví dụ:

- Tên môi trường triển khai như development, staging hoặc production.
- Địa chỉ database, cache, message broker và dịch vụ bên ngoài.
- Cổng lắng nghe, thư mục dữ liệu và đường dẫn tạm.
- Tên dịch vụ, tenant mặc định hoặc feature flag.
- Thời hạn timeout, số worker và giới hạn tài nguyên.
- Danh tính workload, credential hoặc tham chiếu tới secret.
- Cấu hình TLS, proxy, logging và telemetry.
- Tùy chọn của runtime hoặc thư viện.

Các giá trị trên có thể được cung cấp qua biến môi trường, file cấu hình, command-line argument hoặc API metadata. Ứng dụng thường đọc chúng khi khởi động, đôi khi đọc lại trong lúc chạy.

### 1.1. Biến môi trường của tiến trình

Environment variable là cặp tên và giá trị được lưu trong môi trường của một tiến trình. Khi một tiến trình tạo tiến trình con, nó thường truyền một bản sao môi trường cho tiến trình con, trừ khi chương trình chủ động thay đổi danh sách được truyền.

Ví dụ minh họa:

~~~text
APP_ENV=production
APP_PORT=8080
APP_LOG_LEVEL=info
DATABASE_HOST=db.internal.example
UPLOAD_ROOT=/srv/app/uploads
~~~

Biến môi trường thuận tiện để tách cấu hình khỏi mã nguồn và cùng một artifact có thể chạy ở nhiều môi trường. Tuy nhiên, chúng không tự động trở thành dữ liệu đáng tin cậy hoặc nơi lưu secret an toàn.

### 1.2. Environment input và cấu hình ứng dụng

Environment input là một trong các nguồn của application configuration. Một ứng dụng có thể lấy cấu hình từ:

| Nguồn | Ví dụ | Rủi ro cần quản lý |
|---|---|---|
| Biến môi trường | APP_PORT, DATABASE_HOST | Giá trị bị override hoặc lộ qua process inspection |
| Command-line argument | --config, --mode | Lộ secret trong command history hoặc process listing |
| File cấu hình | YAML, JSON, TOML | Quyền đọc/ghi, parser và nguồn phát hành |
| Secret manager | Secret tham chiếu theo tên | Quyền truy cập, rotation và audit |
| Container/orchestrator | ConfigMap, Secret, task definition | Quyền quản trị và phạm vi inject |
| Cloud metadata | Workload identity, instance metadata | SSRF hoặc truy cập metadata ngoài phạm vi |
| CI/CD pipeline | Build variables, deployment variables | Quyền pipeline, log và pull request không tin cậy |
| Runtime defaults | HOME, PATH, TMPDIR | Giá trị kế thừa từ tiến trình cha hoặc host |

Không nên gộp tất cả nguồn thành một khái niệm mơ hồ. Mỗi nguồn có ranh giới tin cậy, quyền truy cập, vòng đời và cách kiểm chứng khác nhau.

## 2. Environment input nằm ở đâu trong attack surface?

Environment input có thể ảnh hưởng tới nhiều lớp của ứng dụng:

~~~mermaid
flowchart TD
  admin["Operator / deployment"] --> platform["Host / cloud / orchestrator"]
  pipeline["CI/CD pipeline"] --> platform
  secret["Secret manager"] --> platform
  platform --> process["Process environment / mounted config"]
  process --> startup["Application startup"]
  startup --> config["Configuration parsing and validation"]
  config --> runtime["Runtime behavior"]
  runtime --> db["Database / cache / message broker"]
  runtime --> child["Child processes / workers"]
  runtime --> external["External services / network"]
~~~

Một giá trị môi trường có thể ảnh hưởng đến:

- Endpoint và giao thức mà ứng dụng kết nối.
- Danh tính hoặc credential dùng để truy cập dịch vụ.
- Thư mục mà ứng dụng đọc hoặc ghi.
- Module, thư viện hoặc executable được nạp.
- Quyền và chức năng được bật.
- Hành vi của shell, runtime và tiến trình con.
- Log, telemetry và dữ liệu được gửi ra ngoài.

Vì vậy, kiểm kê attack surface cần ghi nhận cả nguồn cấu hình và nơi tiêu thụ giá trị, không chỉ ghi hostname hoặc API endpoint.

## 3. Nguồn gốc và ranh giới tin cậy

Trước khi sử dụng một biến môi trường, cần biết ai có thể đặt hoặc thay đổi nó.

### 3.1. Các nguồn có thể kiểm soát environment

- Người vận hành máy chủ hoặc tài khoản có quyền quản trị.
- Hệ thống init, service manager hoặc scheduler.
- Docker image, entrypoint và container runtime.
- Kubernetes manifest, ConfigMap, Secret và admission policy.
- CI/CD workflow, runner và deployment environment.
- Nền tảng serverless hoặc managed runtime.
- Tiến trình cha tạo ứng dụng.
- Script khởi động hoặc wrapper shell.
- Người dùng có quyền gọi chức năng thay đổi cấu hình.

Một ứng dụng có thể chạy đúng khi được khởi động từ terminal của nhà phát triển nhưng có hành vi khác trong service manager hoặc container vì môi trường kế thừa khác nhau.

### 3.2. Không mặc định môi trường production là đáng tin

Tên biến như APP_ENV=production chỉ là dữ liệu. Nếu người có quyền sửa deployment có thể đổi nó, ứng dụng không nên xem giá trị đó là bằng chứng về danh tính hoặc quyền quản trị.

Tương tự, biến IS_ADMIN=true, TENANT_ID=..., USER_ROLE=admin hoặc TRUSTED_PROXY=true không thể thay thế cơ chế xác thực và authorization. Các giá trị này chỉ có thể dùng làm cấu hình khởi tạo trong phạm vi được quản trị và kiểm soát.

### 3.3. Phân biệt cấu hình và dữ liệu của người dùng

Một số giá trị môi trường được quản trị viên thiết lập, nhưng sau đó có thể bị nối với dữ liệu người dùng. Ví dụ, biến UPLOAD_ROOT chứa thư mục gốc tin cậy, còn tên tệp đến từ request. Ứng dụng phải giữ ranh giới giữa hai nguồn: cấu hình root không được bị client ghi đè, và tên tệp không được phép chọn thư mục ngoài root.

Nếu một biến môi trường được tạo từ dữ liệu của người dùng hoặc đối tác, nó vẫn mang mức tin cậy của nguồn ban đầu. Việc chuyển dữ liệu qua pipeline hoặc file cấu hình không tự làm dữ liệu trở nên đáng tin.

## 4. Quản lý cấu hình và thứ tự ưu tiên

Ứng dụng thường có nhiều nguồn cấu hình cùng lúc. Ví dụ, một giá trị có thể được định nghĩa trong file mặc định, file môi trường, biến môi trường, command-line argument và remote configuration.

Nếu thứ tự ưu tiên không rõ, một giá trị có thể bị ghi đè ngoài dự kiến.

### 4.1. Xác định precedence

Mỗi ứng dụng nên công bố thứ tự ưu tiên cấu hình, ví dụ:

1. Giá trị mặc định an toàn trong ứng dụng.
2. File cấu hình đã được quản lý và kiểm soát quyền.
3. Biến môi trường của deployment.
4. Tham số khởi chạy được phê duyệt.
5. Remote configuration nếu có cơ chế xác thực và audit riêng.

Thứ tự thực tế có thể khác. Điều quan trọng là phải được tài liệu hóa, kiểm thử và hiển thị trong trạng thái cấu hình mà không tiết lộ secret.

### 4.2. Tránh fallback nguy hiểm

Nếu biến bắt buộc bị thiếu hoặc sai định dạng, ứng dụng nên dừng khởi động với thông báo an toàn thay vì âm thầm dùng giá trị mặc định yếu.

Ví dụ:

- Không tự chuyển sang database production mặc định khi DATABASE_HOST bị thiếu.
- Không tự bật debug mode khi APP_ENV không nhận diện được.
- Không bỏ qua kiểm tra TLS khi CA bundle không đọc được.
- Không cấp quyền rộng khi biến cấu hình role mapping không tồn tại.
- Không dùng secret mẫu hoặc mật khẩu mặc định trong production.

Fallback chỉ phù hợp khi giá trị mặc định an toàn, được công bố rõ và không làm thay đổi ranh giới bảo mật.

### 4.3. Kiểu dữ liệu và miền giá trị

Environment variable thường được truyền dưới dạng chuỗi. Ứng dụng cần parse và kiểm tra trước khi dùng:

- Boolean phải có quy ước rõ, tránh coi mọi chuỗi khác rỗng là true.
- Số nguyên phải có giới hạn tối thiểu và tối đa.
- URL phải kiểm tra scheme, host, port và path được phép.
- Tên môi trường phải thuộc danh sách định nghĩa.
- Đường dẫn phải được chuẩn hóa và giới hạn trong root tin cậy.
- Danh sách scope hoặc role phải dùng allowlist.
- Timeout và số worker cần có giới hạn chống cấu hình gây cạn tài nguyên.

Không nên dùng một chuỗi tùy ý để điều khiển cú pháp của một thành phần nhạy cảm.

## 5. Environment variable poisoning

Environment variable poisoning xảy ra khi kẻ tấn công có thể kiểm soát một hoặc nhiều biến môi trường và dùng chúng để thay đổi cách ứng dụng, runtime hoặc tiến trình con hoạt động.

Mức độ ảnh hưởng phụ thuộc vào quyền của người kiểm soát biến, cách tiến trình được khởi chạy và những biến mà runtime hoặc thư viện sử dụng.

### 5.1. PATH và lựa chọn executable

Biến PATH ảnh hưởng đến nơi hệ thống tìm executable khi chương trình gọi một lệnh bằng tên thay vì đường dẫn đã xác định. Nếu PATH chứa thư mục không tin cậy hoặc thư mục có thể ghi bởi người dùng, tiến trình có thể gọi nhầm executable.

Biện pháp:

- Dùng đường dẫn tuyệt đối tới executable đã được phê duyệt.
- Nếu phải dùng PATH, tạo giá trị tối thiểu từ các thư mục quản trị tin cậy.
- Không thêm thư mục upload, temporary hoặc working directory của người dùng vào PATH.
- Kiểm tra quyền ghi của mọi thư mục trong PATH.
- Không để dữ liệu request quyết định tên executable.

### 5.2. Biến ảnh hưởng tới runtime và thư viện

Một số biến môi trường có thể thay đổi cách runtime nạp module, thư viện hoặc tùy chọn khởi động. Ví dụ theo nền tảng và runtime:

| Biến | Ảnh hưởng có thể có | Rủi ro |
|---|---|---|
| LD_PRELOAD | Nạp thư viện trước trên một số hệ Unix | Có thể thay đổi hành vi tiến trình |
| DYLD_INSERT_LIBRARIES | Nạp thư viện động trên một số môi trường Apple | Có thể ảnh hưởng mã được nạp, tùy cơ chế bảo vệ hệ thống |
| PYTHONPATH | Thay đổi vị trí tìm module Python | Có thể nạp module ngoài dự kiến |
| NODE_OPTIONS | Thêm tùy chọn cho Node.js runtime | Có thể thay đổi hành vi khởi động hoặc debug |
| JAVA_TOOL_OPTIONS | Cung cấp tùy chọn cho JVM | Có thể thay đổi cấu hình runtime |
| RUBYOPT | Cung cấp tùy chọn khởi động Ruby | Có thể nạp hoặc cấu hình thành phần ngoài dự kiến |

Danh sách này không có nghĩa mọi biến đều có thể bị khai thác trong mọi môi trường. Khả năng ảnh hưởng phụ thuộc runtime, phiên bản, quyền tiến trình và các cơ chế bảo vệ của hệ điều hành. Cần kiểm soát nguồn đặt biến và môi trường thực tế.

### 5.3. Biến proxy và chứng thư

Các biến HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY hoặc biến chỉ định CA bundle có thể thay đổi đường đi của traffic và cách ứng dụng xác minh TLS.

Nếu bị sửa, request có thể đi qua proxy không được phép hoặc bỏ qua proxy kiểm soát. Cấu hình CA không tin cậy có thể làm ứng dụng chấp nhận chứng thư không mong muốn hoặc không kết nối được dịch vụ.

Biện pháp:

- Quản lý proxy và CA từ nguồn triển khai có kiểm soát.
- Kiểm tra host và scheme của endpoint quan trọng.
- Không tắt xác minh TLS để xử lý lỗi chứng thư.
- Giới hạn NO_PROXY theo danh sách rõ ràng.
- Theo dõi thay đổi cấu hình outbound.

### 5.4. Biến thư mục và tệp tạm

HOME, TMPDIR, TEMP, TMP và các biến tương tự có thể ảnh hưởng đến nơi ứng dụng lưu cấu hình, cache hoặc tệp tạm.

Nếu thư mục được chọn có quyền quá rộng, bị người dùng khác ghi hoặc nằm trên filesystem không tin cậy, ứng dụng có thể đọc nhầm, ghi đè hoặc thực thi tệp ngoài dự kiến. Cần dùng thư mục tạm riêng, quyền hạn chế và API tạo tệp an toàn.

## 6. Shell và tiến trình con

Một ứng dụng có thể gọi chương trình bên ngoài để xử lý ảnh, nén tệp, tạo báo cáo hoặc chạy tác vụ quản trị. Khi tạo tiến trình con, môi trường của tiến trình cha thường được kế thừa.

### 6.1. Rủi ro kế thừa toàn bộ môi trường

Nếu ứng dụng nhận nhiều biến môi trường không cần thiết rồi truyền nguyên môi trường đó cho tiến trình con, tiến trình con có thể nhận:

- Credential database hoặc cloud.
- Proxy hoặc CA configuration.
- Biến runtime ảnh hưởng đến nạp module.
- Đường dẫn thư mục tạm hoặc executable.
- Thông tin tenant hoặc môi trường không liên quan.

Tiến trình con có thể có mã nguồn, thư viện hoặc quyền khác với tiến trình cha. Không nên truyền toàn bộ môi trường một cách mặc định.

### 6.2. Dùng danh sách môi trường tối thiểu

Khi khởi chạy tiến trình con:

- Chọn executable đã được phê duyệt bằng đường dẫn tuyệt đối.
- Truyền một allowlist biến môi trường cần thiết.
- Loại bỏ secret và biến runtime không liên quan.
- Đặt working directory cố định, có quyền phù hợp.
- Truyền dữ liệu qua argument hoặc stdin theo API an toàn.
- Không ghép dữ liệu người dùng vào chuỗi lệnh shell.
- Giới hạn thời gian, CPU, bộ nhớ và quyền của tiến trình con.

Ví dụ pseudocode:

~~~text
child_environment = {
    "LANG": "C.UTF-8",
    "APP_MODE": "image-convert",
    "TMPDIR": "/srv/app/tmp/worker-42"
}

spawn(
    executable = "/usr/bin/approved-converter",
    arguments = ["--input", trusted_input_path],
    environment = child_environment,
    shell = false
)
~~~

Đây là minh họa thiết kế. Tên biến, đường dẫn và API thực tế phụ thuộc nền tảng. Điều quan trọng là chọn executable, argument, working directory và environment một cách tường minh.

### 6.3. Shell expansion và command injection

Giá trị môi trường có thể được mở rộng bởi shell hoặc script khởi động. Nếu script ghép biến vào câu lệnh mà không xử lý đúng, ký tự đặc biệt có thể bị diễn giải như cú pháp shell.

Biện pháp:

- Tránh gọi shell nếu có API tạo tiến trình trực tiếp.
- Truyền từng argument riêng biệt.
- Không dùng eval hoặc cơ chế thực thi chuỗi lệnh được tạo động.
- Dùng allowlist cho lựa chọn chương trình và chế độ.
- Không xem việc quote một chuỗi là thay thế cho thiết kế argument an toàn.
- Rà soát script entrypoint và wrapper khởi động.

## 7. Secret trong environment

Nhiều nền tảng hỗ trợ inject secret dưới dạng environment variable. Cách này thuận tiện nhưng không bảo đảm secret được giữ bí mật trong mọi tình huống.

### 7.1. Những nơi secret có thể bị lộ

- Log ứng dụng hoặc log khởi động.
- Debug endpoint và trang hiển thị environment.
- Process inspection hoặc công cụ chẩn đoán.
- Crash dump, core dump và memory dump.
- CI/CD job log và artifact.
- Container inspect hoặc quyền exec của người có quyền quản trị.
- Child process kế thừa môi trường.
- Telemetry, error reporting hoặc support bundle.
- File cấu hình được tạo từ biến môi trường.

Khả năng đọc môi trường tiến trình phụ thuộc hệ điều hành, user, container boundary và quyền quản trị. Không nên giả định mọi người dùng đều đọc được, nhưng cũng không nên xem process environment là kho secret chuyên dụng.

### 7.2. Nguyên tắc quản lý secret

- Ưu tiên workload identity hoặc secret manager cấp credential ngắn hạn.
- Chỉ inject secret vào tiến trình thực sự cần.
- Tách secret theo ứng dụng, môi trường và quyền.
- Không commit secret vào source code, image hoặc file cấu hình công khai.
- Không in toàn bộ environment trong log hoặc lỗi.
- Giới hạn quyền truy cập process, container và debug tooling.
- Xoay vòng secret và có quy trình thu hồi khẩn cấp.
- Xóa hoặc vô hiệu secret khi workload ngừng hoạt động.

### 7.3. Secret file và secret manager

Một số nền tảng có thể mount secret vào file với quyền đọc hạn chế hoặc cho ứng dụng lấy secret qua API của secret manager. Cách này có thể giảm việc secret xuất hiện trong process environment hoặc command line, nhưng vẫn cần bảo vệ file, volume, API credential và memory khi ứng dụng sử dụng secret.

Không có một cách lưu secret phù hợp cho mọi hệ thống. Hãy chọn theo threat model, khả năng rotation, audit, giới hạn truy cập và cách ứng dụng thực sự tiêu thụ credential.

## 8. Environment input trong container và orchestrator

Container và orchestrator giúp triển khai nhất quán nhưng tạo thêm lớp cấu hình và quyền quản trị.

### 8.1. Docker và container runtime

Environment có thể được truyền khi tạo container, khai báo trong image hoặc thiết lập qua entrypoint. Giá trị có thể bị override khi chạy container.

Rủi ro cần xem xét:

- Secret được đặt trực tiếp trong Dockerfile hoặc image layer.
- Giá trị nhạy cảm được ghi vào build log.
- Người có quyền inspect hoặc exec container có thể xem cấu hình.
- Container chạy với quyền quá rộng hoặc mount host filesystem.
- Entrypoint shell truyền toàn bộ môi trường cho child process.
- Một biến cấu hình sai khiến ứng dụng lắng nghe trên interface hoặc cổng không mong muốn.

Nên dùng image không chứa secret, cấu hình runtime từ nguồn quản lý, user không đặc quyền, filesystem read-only khi phù hợp và mount tối thiểu.

### 8.2. Kubernetes

Kubernetes có thể đưa cấu hình vào container qua environment variable, ConfigMap, Secret, Downward API hoặc volume mount.

Các điểm cần rà soát:

- RBAC: ai có thể đọc hoặc sửa ConfigMap, Secret và Pod specification?
- Namespace: workload có thể truy cập secret của namespace khác không?
- Service account: token có được mount khi workload không cần không?
- Admission policy: có chặn cấu hình đặc quyền hoặc image không được phép không?
- Secret encryption: dữ liệu secret có được bảo vệ ở nơi lưu trữ theo cấu hình cluster không?
- Pod access: ai có quyền exec vào container hoặc tạo ephemeral container?
- Rollout: thay đổi ConfigMap hoặc Secret có làm ứng dụng nạp lại giá trị không?
- Logging: init container và entrypoint có in giá trị nhạy cảm không?

Kubernetes Secret không tự động giải quyết mọi vấn đề quản lý secret. Cần kiểm soát quyền đọc, encryption at rest, audit, rotation và quyền của workload.

### 8.3. Serverless và managed runtime

Nền tảng serverless thường cung cấp biến môi trường cho function hoặc service. Người có quyền quản trị function có thể thay đổi cấu hình và đôi khi đọc được giá trị đã thiết lập.

Nên tách quyền deploy, quyền chỉnh cấu hình và quyền xem secret; giới hạn function role; tránh chia sẻ một bộ secret rộng giữa nhiều function; và theo dõi thay đổi cấu hình.

## 9. Environment input trong CI/CD

Pipeline có thể cung cấp token registry, cloud credential, signing key, deploy key và nhiều biến điều khiển quá trình build hoặc release. Đây là một phần nhạy cảm của attack surface.

### 9.1. Rủi ro từ pipeline

- Workflow của pull request không tin cậy có thể tiếp cận secret nếu policy cấp quyền sai.
- Build script có thể in biến môi trường ra log.
- Runner dùng chung có thể để lại dữ liệu giữa các job.
- Artifact hoặc cache có thể chứa file cấu hình đã được render với secret.
- Biến môi trường từ branch hoặc tag có thể thay đổi target deploy.
- Token pipeline có thể có quyền rộng hoặc thời hạn dài.

### 9.2. Kiểm soát pipeline

- Tách job chạy mã không tin cậy khỏi job có secret production.
- Dùng runner cô lập hoặc ephemeral cho công việc nhạy cảm.
- Cấp quyền theo job và thời gian ngắn nhất có thể.
- Dùng OIDC/workload identity để lấy credential ngắn hạn khi nền tảng hỗ trợ.
- Mask log chỉ là lớp hỗ trợ; không in secret ngay từ đầu.
- Không đưa secret vào artifact, cache hoặc image.
- Bắt buộc phê duyệt cho deployment production và thay đổi trust.
- Kiểm soát nguồn của script build và action/plugin được gọi.
- Audit thay đổi environment, variable group và protected environment.

## 10. Cấu hình không được dùng làm authorization

Environment input có thể quyết định ứng dụng kết nối hoặc khởi động ra sao, nhưng không nên thay thế quyết định quyền của từng request.

Ví dụ, các biến sau không phải bằng chứng authorization:

- DEFAULT_ROLE=admin.
- IS_TRUSTED=true.
- CURRENT_TENANT=tenant-a.
- DISABLE_AUTH=true.
- INTERNAL_REQUEST=true.

Nếu cấu hình cho phép tắt authentication hoặc bật chế độ debug, cần giới hạn ai có quyền thay đổi và bảo đảm chế độ đó không thể được bật bởi request bên ngoài.

Quyền truy cập nên được xác định từ danh tính đã xác thực, claims hoặc policy có nguồn tin cậy, membership hiện tại và quyền trên tài nguyên. Environment chỉ có thể thiết lập policy hoặc mapping khởi tạo trong một phạm vi quản trị rõ ràng.

## 11. Thiết kế cấu hình an toàn

### 11.1. Có schema cấu hình

Định nghĩa cho mỗi biến:

- Tên và mục đích.
- Kiểu dữ liệu.
- Có bắt buộc hay không.
- Giá trị mặc định an toàn.
- Miền giá trị hoặc allowlist.
- Mức độ nhạy cảm.
- Nguồn được phép thiết lập.
- Thành phần tiêu thụ.
- Owner và quy trình thay đổi.

### 11.2. Validate khi khởi động

Nên parse và kiểm tra toàn bộ cấu hình quan trọng trước khi mở cổng hoặc nhận request. Nếu cấu hình không hợp lệ, ứng dụng nên dừng với thông báo chỉ ra tên biến và loại lỗi, không in giá trị nhạy cảm.

Ví dụ:

~~~text
APP_ENV must be one of: development, staging, production
APP_PORT must be an integer between 1 and 65535
DATABASE_URL must use an approved scheme and host
UPLOAD_ROOT must resolve within the configured storage boundary
APP_DEBUG must be disabled in production
~~~

Thông báo lỗi không nên chứa password, token, private key hoặc toàn bộ connection string.

### 11.3. Cấu hình bất biến trong vòng đời tiến trình

Nếu có thể, đọc cấu hình một lần khi khởi động và coi nó là bất biến trong vòng đời tiến trình. Nếu cần cập nhật runtime, dùng cơ chế có xác thực, audit, version và quy trình rollback.

Tránh để một phần hệ thống đọc lại biến môi trường trong lúc chạy còn phần khác dùng giá trị cũ, vì điều này có thể tạo trạng thái không nhất quán.

### 11.4. Tách cấu hình khỏi secret

Không lưu mọi thứ trong một file hoặc một nhóm biến. Cấu hình thông thường và secret có yêu cầu quyền truy cập khác nhau. Tham chiếu secret theo định danh, lấy giá trị qua kênh được bảo vệ và chỉ giữ trong bộ nhớ khi cần.

## 12. Inventory cho environment input

Một inventory tốt nối được nguồn cấu hình với tiến trình và hành vi mà nó điều khiển.

Các trường nên ghi nhận:

| Trường | Mục đích |
|---|---|
| Variable/config key | Tên biến hoặc khóa cấu hình |
| Description | Mục đích sử dụng |
| Source | CI/CD, orchestrator, secret manager, host hoặc file |
| Trust owner | Nhóm hoặc principal có quyền thay đổi |
| Data type | Boolean, integer, URL, path, list hoặc secret reference |
| Sensitivity | Public, internal, confidential hoặc secret |
| Required/default | Có bắt buộc và mặc định là gì |
| Validation | Schema, allowlist, range và normalization |
| Consumer | Process, library, worker hoặc child process |
| Security impact | Endpoint, identity, filesystem, network hoặc feature |
| Propagation | Có được truyền sang child process/container không |
| Rotation/update | Cách thay đổi và thu hồi |
| Audit | Log thay đổi và bằng chứng |
| Owner/review | Nhóm chịu trách nhiệm và ngày rà soát |

Ví dụ:

| Key | Nguồn | Consumer | Tác động | Kiểm soát |
|---|---|---|---|---|
| APP_ENV | Deployment | Application startup | Chọn profile cấu hình | Allowlist và audit |
| DATABASE_HOST | Deployment config | Database client | Đích kết nối | Host allowlist và TLS |
| DATABASE_SECRET_REF | Secret manager | Database client | Credential truy cập dữ liệu | Workload identity và rotation |
| UPLOAD_ROOT | Runtime config | File service | Vùng đọc/ghi tệp | Root cố định và containment |
| HTTPS_PROXY | Platform config | HTTP client | Đường đi outbound | Proxy được phê duyệt và audit |
| PATH | Process launcher | Runtime / child process | Tìm executable | Giá trị tối thiểu, thư mục không ghi được |
| PYTHONPATH | Runtime launcher | Python process | Tìm module | Không nhận từ nguồn không tin cậy |

Không đưa giá trị secret vào inventory. Ghi tham chiếu tới secret manager, owner và chính sách truy cập.

## 13. Kiểm thử environment input

Kiểm thử cần bao phủ cả giá trị hợp lệ, thiếu, sai kiểu, vượt giới hạn và bị thay đổi từ nguồn triển khai.

### 13.1. Ma trận kiểm thử

| Nhóm | Tình huống | Kết quả mong đợi |
|---|---|---|
| Missing config | Biến bắt buộc không tồn tại | Khởi động thất bại an toàn |
| Type validation | Boolean hoặc integer sai định dạng | Từ chối, không tự diễn giải mơ hồ |
| Range | Port, timeout hoặc worker vượt giới hạn | Từ chối hoặc áp dụng giới hạn đã định |
| URL | Scheme hoặc host ngoài allowlist | Không kết nối |
| Path | Root nằm ngoài storage boundary | Từ chối cấu hình |
| Precedence | Nhiều nguồn định nghĩa cùng key | Nguồn ưu tiên đúng tài liệu |
| Debug | Debug bật ở production | Khởi động thất bại hoặc chặn theo policy |
| Secret | Secret bị thiếu hoặc hết hạn | Không dùng credential mặc định |
| Child process | Environment cha có biến không cần thiết | Child chỉ nhận allowlist |
| PATH | Có thư mục không tin cậy trong PATH | Không gọi executable từ thư mục đó |
| Runtime options | Biến runtime ngoài allowlist | Bị loại bỏ hoặc khởi động thất bại |
| Proxy/TLS | Proxy hoặc CA bị thay đổi | Phát hiện và không hạ mức xác minh TLS |
| Container | Người không có quyền sửa config/secret | RBAC từ chối |
| CI/CD | Pull request không tin cậy yêu cầu secret production | Không cấp secret |
| Logging | Khởi động lỗi khi secret có mặt | Log không chứa giá trị secret |
| Reload | Config thay đổi giữa runtime | Chỉ áp dụng qua cơ chế được kiểm soát |

### 13.2. Kiểm thử tiến trình con

Tạo một tiến trình thử nghiệm chỉ ghi lại tên các biến được nhận, không ghi giá trị nhạy cảm. Xác minh child process chỉ nhận allowlist và không kế thừa credential hoặc biến runtime không cần thiết.

### 13.3. Kiểm thử cấu hình triển khai

Rà soát manifest, task definition, service unit, pipeline và secret reference. Xác minh người có quyền thay đổi cấu hình đã được giới hạn và mọi thay đổi quan trọng có audit.

## 14. Logging và giám sát

Không nên ghi toàn bộ environment để hỗ trợ debug. Log chỉ nên thể hiện trạng thái cấu hình cần thiết và che giá trị nhạy cảm.

Nên ghi:

- Tên ứng dụng, phiên bản và environment đã được xác nhận.
- Configuration version hoặc deployment revision.
- Tên biến bị thiếu hoặc sai kiểu, không ghi giá trị secret.
- Nguồn cấu hình hoặc identity đã thay đổi cấu hình.
- Thay đổi endpoint, proxy, trust, debug hoặc storage root.
- Sự kiện secret được cấp, rotation hoặc thu hồi.
- Process tạo child process và nhóm biến được truyền theo policy.
- Kết quả validation và lý do từ chối ở dạng an toàn.

Các tín hiệu cần theo dõi:

- APP_DEBUG hoặc chế độ tương đương được bật ngoài kế hoạch.
- Database, proxy hoặc endpoint outbound thay đổi bất thường.
- PATH hoặc runtime options thay đổi ngoài deployment đã duyệt.
- Secret được truy cập từ workload hoặc pipeline không thuộc owner.
- Một process mới nhận quyền hoặc biến môi trường nhạy cảm.
- CI/CD variable group hoặc protected environment bị thay đổi.
- Container hoặc function được tạo với cấu hình khác baseline.
- Secret xuất hiện trong log, artifact hoặc crash report.

## 15. Xử lý sự cố environment input

Khi phát hiện cấu hình môi trường bị sửa hoặc secret bị lộ:

1. Xác định workload, process, deployment revision và nguồn cấu hình liên quan.
2. Xác định ai hoặc principal nào có thể đặt biến và thời điểm thay đổi.
3. So sánh cấu hình hiện tại với baseline đã được phê duyệt.
4. Xác định biến ảnh hưởng tới identity, network, filesystem, runtime hoặc child process.
5. Nếu secret có dấu hiệu bị lộ, thu hồi và rotation theo quy trình.
6. Nếu endpoint hoặc proxy bị thay đổi, xác minh traffic đã đi tới đâu.
7. Kiểm tra child process, module, executable và thư mục mà ứng dụng đã sử dụng.
8. Khôi phục cấu hình đã xác minh và redeploy khi cần.
9. Kiểm tra log, artifact, dump và hệ thống chẩn đoán có chứa secret không.
10. Xác minh quyền thay đổi cấu hình và pipeline đã được thu hẹp.
11. Cập nhật inventory, owner, bằng chứng và hành động phòng ngừa.

Không chỉ sửa lại biến bị sai. Cần xác định đường nào cho phép thay đổi, liệu credential đã bị sử dụng hay chưa và có bản sao secret ở nơi khác không.

## 16. Những sai lầm thường gặp

- **Coi biến môi trường là đáng tin:** không xác định ai có thể đặt hoặc kế thừa biến.
- **Lưu secret trực tiếp trong environment:** bỏ qua log, process inspection, dump và child process.
- **Truyền toàn bộ environment cho tiến trình con:** làm lộ credential và cấu hình không cần thiết.
- **Dùng biến môi trường để cấp quyền:** biến role hoặc tenant trở thành nguồn authorization không đáng tin.
- **Không kiểm tra kiểu và miền giá trị:** giá trị sai làm thay đổi endpoint, timeout hoặc tài nguyên.
- **Fallback sang cấu hình yếu:** ứng dụng vẫn chạy với secret mặc định hoặc debug mode.
- **Tin PATH và thư mục tạm:** executable hoặc tệp có thể bị thay thế.
- **Không kiểm soát runtime options:** module hoặc tùy chọn khởi động ngoài dự kiến được nạp.
- **In toàn bộ environment khi debug:** tạo bản sao secret trong log.
- **Dùng một bộ secret cho nhiều workload:** khó giới hạn và thu hồi khi một workload bị xâm phạm.
- **Coi ConfigMap/Secret là an toàn mặc định:** bỏ qua RBAC, encryption, audit và quyền exec.
- **Không audit CI/CD variable:** pipeline có thể thay đổi môi trường deploy mà không được phát hiện.

## 17. Checklist thiết kế và vận hành

Trước khi triển khai ứng dụng hoặc workload, hãy kiểm tra:

- [ ] Đã kiểm kê biến môi trường và nguồn cấu hình runtime.
- [ ] Mỗi key có owner, mục đích, kiểu, mức nhạy cảm và consumer.
- [ ] Nguồn có quyền thay đổi cấu hình được xác định và giới hạn.
- [ ] Thứ tự ưu tiên cấu hình được tài liệu hóa.
- [ ] Giá trị được validate theo schema, allowlist và range.
- [ ] Cấu hình bắt buộc thiếu hoặc sai làm ứng dụng dừng an toàn.
- [ ] Debug, authentication và TLS không thể bị hạ mức bởi nguồn không tin cậy.
- [ ] Environment không được dùng thay authorization của request.
- [ ] Child process nhận allowlist environment tối thiểu.
- [ ] Executable và working directory được xác định từ nguồn tin cậy.
- [ ] Secret dùng workload identity hoặc secret manager khi phù hợp.
- [ ] Secret không được in vào log, artifact, dump hoặc command history.
- [ ] Container, orchestrator và CI/CD có RBAC, audit và isolation phù hợp.
- [ ] Có quy trình rotation và thu hồi secret.
- [ ] Có baseline và giám sát thay đổi cấu hình.
- [ ] Có kiểm thử missing config, invalid value, precedence và propagation.

## 18. Ví dụ thực hành: cấu hình service xử lý tệp

Giả sử một service nhận tệp từ API, lưu vào object storage và gọi một chương trình chuyển đổi tài liệu.

Thiết kế cấu hình:

~~~text
APP_ENV=production
APP_PORT=8080
APP_LOG_LEVEL=info
UPLOAD_ROOT=/srv/app/uploads
OBJECT_STORE_BUCKET=customer-files
OBJECT_STORE_CREDENTIAL_REF=secret://prod/file-worker
CONVERTER_PATH=/usr/bin/approved-converter
~~~

Quy trình:

1. Deployment cung cấp các giá trị cấu hình đã được phê duyệt.
2. Ứng dụng parse APP_ENV, APP_PORT và APP_LOG_LEVEL theo allowlist.
3. UPLOAD_ROOT được resolve và xác minh nằm trong storage boundary đã định.
4. Credential được lấy từ secret manager bằng workload identity.
5. Object store host và bucket được kiểm tra theo cấu hình cho phép.
6. Khi cần chuyển đổi tài liệu, worker tạo child process bằng executable tuyệt đối.
7. Child process chỉ nhận biến môi trường cần thiết, không nhận credential của object storage nếu không cần.
8. Log chỉ ghi deployment revision, kết quả validation và file ID; không ghi secret hoặc toàn bộ environment.
9. Thay đổi cấu hình phải đi qua pipeline có phê duyệt và audit.

Kiểm thử:

- Thiếu secret reference thì service không dùng credential mặc định.
- Upload root nằm ngoài boundary thì service từ chối khởi động.
- PATH bị thay đổi không làm chương trình gọi executable khác.
- Child process không nhận secret storage.
- APP_DEBUG không thể bật ở production.
- Endpoint object storage ngoài allowlist không được chấp nhận.
- Log và crash report không chứa giá trị secret.

Ví dụ cho thấy environment input cần được quản lý từ nguồn cấp phát đến từng consumer, thay vì chỉ kiểm tra một lần lúc triển khai.

## 19. Tự kiểm tra

1. Environment input gồm những nguồn nào ngoài biến môi trường?
2. Vì sao không nên xem APP_ENV hoặc IS_ADMIN là bằng chứng authorization?
3. PATH và các biến runtime có thể ảnh hưởng tới tiến trình như thế nào?
4. Vì sao child process chỉ nên nhận allowlist environment?
5. Những nơi nào có thể làm lộ secret được inject qua environment?
6. CI/CD và orchestrator cần kiểm soát quyền thay đổi cấu hình ra sao?
7. Vì sao validation và precedence phải được xác định rõ khi khởi động?

Environment input là một phần của attack surface vì nó điều khiển cách ứng dụng khởi động, kết nối và thực hiện công việc. Khi tổ chức xác định nguồn tin cậy, quản lý precedence, validate cấu hình, giới hạn environment kế thừa, bảo vệ secret và audit thay đổi, các giá trị runtime sẽ được sử dụng trong phạm vi có kiểm soát.
