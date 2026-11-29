# Tạo môi trường tái lập và lưu bằng chứng cấu hình

Khi một bài kiểm thử Tomcat thất bại, kết quả chỉ hữu ích nếu nhóm có thể dựng lại môi trường đã tạo ra kết quả đó. Một dòng log như “ứng dụng trả về HTTP 500” chưa đủ để xác định nguyên nhân: lỗi có thể phụ thuộc vào bản JDK, bản vá Tomcat, cấu hình Connector, biến môi trường, dữ liệu cơ sở dữ liệu, múi giờ hoặc cách ứng dụng được đóng gói.

Môi trường tái lập là môi trường mà các thành phần ảnh hưởng đến hành vi đã được xác định, khóa phiên bản và khởi tạo theo một quy trình có thể lặp lại. Bằng chứng cấu hình là tập hợp tệp và kết quả ghi nhận những thành phần thực sự được dùng trong một lần chạy kiểm thử. Hai việc này bổ trợ cho nhau: cấu hình tạo ra điều kiện chạy; bằng chứng cho phép người khác xác minh điều kiện ấy.

Bài học này hướng dẫn xây dựng môi trường kiểm thử Apache Tomcat có thể tái tạo, ghi nhận cấu hình và lưu bằng chứng đủ để điều tra lỗi hoặc so sánh kết quả giữa các lần chạy.

## 1. Xác định những yếu tố cần cố định

Không phải mọi thông tin của máy đều ảnh hưởng đến kết quả. Hãy bắt đầu bằng cách liệt kê những yếu tố có thể làm thay đổi hành vi của ứng dụng.

| Nhóm | Thông tin cần ghi nhận | Vì sao quan trọng |
|---|---|---|
| Hệ điều hành và kiến trúc | Bản phân phối, phiên bản, kiến trúc CPU, image hệ điều hành | Ảnh hưởng thư viện native, đường dẫn, quyền truy cập và hành vi hệ thống |
| Java | Nhà cung cấp JDK, phiên bản đầy đủ, bản build, tùy chọn JVM | Ảnh hưởng bytecode, TLS, garbage collection, charset và tương thích |
| Tomcat | Phiên bản đầy đủ, bản phân phối, các thư viện được nạp | Ảnh hưởng Servlet API, Jakarta namespace, Connector và cách triển khai ứng dụng |
| Ứng dụng | Git commit, lệnh build, phiên bản dependency, checksum của WAR | Xác định chính xác mã nguồn và artifact được kiểm thử |
| Cấu hình Tomcat | server.xml, context.xml, web.xml, logging.properties, setenv.sh hoặc setenv.bat | Các giá trị này quyết định cổng, thread pool, classloader, logging và tài nguyên ứng dụng |
| Dịch vụ phụ thuộc | Cơ sở dữ liệu, cache, message broker, dịch vụ giả lập, phiên bản và cấu hình | Lỗi tích hợp thường phụ thuộc vào trạng thái và phiên bản dịch vụ |
| Dữ liệu kiểm thử | Schema, migration, dữ liệu seed, mã định danh và thứ tự khởi tạo | Giúp kết quả không phụ thuộc vào dữ liệu còn sót từ lần chạy trước |
| Ngữ cảnh chạy | Biến môi trường, múi giờ, locale, charset, DNS, proxy và cổng | Tránh khác biệt giữa máy phát triển, CI và môi trường kiểm thử |
| Quy trình kiểm thử | Lệnh chạy, bộ test, tham số, seed ngẫu nhiên, thời điểm bắt đầu | Cho phép lặp lại cùng một thao tác và đối chiếu kết quả |

Với Tomcat, cần ghi nhận cả phiên bản Java và phiên bản Tomcat. Ví dụ, Tomcat 9 sử dụng không gian tên Java EE với các API như javax.servlet, trong khi Tomcat 10 trở lên chuyển sang Jakarta EE với jakarta.servlet. Một ứng dụng biên dịch cho một thế hệ API có thể không chạy trực tiếp trên thế hệ còn lại.

Hãy ghi nhận phiên bản đầy đủ thay vì chỉ ghi “Java 21” hoặc “Tomcat 10”. Bản cập nhật nhỏ, nhà cung cấp JDK và bản build vẫn có thể làm thay đổi TLS, chứng chỉ tin cậy, lỗi JVM hoặc hành vi runtime.

## 2. Tổ chức thư mục môi trường và bằng chứng

Nên tách cấu hình có thể kiểm soát phiên bản khỏi dữ liệu sinh ra trong từng lần chạy. Cấu trúc tham khảo:

~~~text
tomcat-test/
├── compose.yaml
├── .env.example
├── .gitignore
├── conf/
│   ├── server.xml
│   ├── context.xml
│   └── logging.properties
├── app/
│   └── sample-app.war
├── test-data/
│   ├── schema/
│   └── seed/
├── scripts/
│   ├── start-test.sh
│   └── capture-evidence.sh
└── evidence/
    └── <run-id>/
        ├── manifest.yml
        ├── runtime-version.txt
        ├── compose-config-sanitized.yml
        ├── config-check.txt
        ├── startup.log
        ├── application.log
        ├── access.log
        ├── checksums.txt
        └── test-results/
~~~

Các tệp cấu hình mẫu, script khởi tạo và dữ liệu kiểm thử tổng hợp nên được quản lý trong Git. Thư mục evidence được tạo riêng cho từng lần chạy; có thể lưu trong hệ thống CI hoặc kho artifact có thời hạn lưu trữ phù hợp.

Không đưa mật khẩu, token, private key, cookie phiên, dữ liệu cá nhân hoặc thông tin xác thực vào Git hay gói bằng chứng. Đặt bí mật trong secret store hoặc tệp môi trường được bảo vệ và loại trừ khỏi Git. Tệp .env.example chỉ chứa tên biến và giá trị giả lập. Khi cần lưu cấu hình đã phân giải, hãy tạo bản đã loại bỏ bí mật trước khi chia sẻ.

Một lần chạy nên có mã định danh riêng, chẳng hạn thời điểm UTC kết hợp với mã build. Không ghi nhiều lần chạy vào cùng một thư mục vì log và checksum cũ có thể bị nhầm với kết quả mới.

## 3. Khóa runtime và tạo Tomcat instance riêng

### 3.1. Khóa phiên bản

Trong môi trường container, hãy chọn image có phiên bản Tomcat và JDK cụ thể. Sau khi tải image, ghi nhận digest của image và sử dụng tham chiếu digest trong lần chạy tái lập. Tag có thể được cập nhật theo thời gian; digest xác định nội dung image cụ thể.

Ví dụ khai báo trong Compose dưới đây dùng biến TOMCAT_IMAGE. Tệp .env cục bộ cần cung cấp tham chiếu image đã khóa phiên bản và digest trước khi chạy:

~~~yaml
services:
  tomcat:
    image: ${TOMCAT_IMAGE:?Set a version-pinned image reference in .env}
    ports:
      - "127.0.0.1:18080:8080"
    environment:
      CATALINA_OPTS: "-Xms512m -Xmx512m -Duser.timezone=UTC -Dfile.encoding=UTF-8"
    volumes:
      - ./conf/server.xml:/usr/local/tomcat/conf/server.xml:ro
      - ./app/sample-app.war:/usr/local/tomcat/webapps/ROOT.war:ro
      - ./logs:/usr/local/tomcat/logs
    restart: "no"
~~~

Đây là khung cấu hình. Đường dẫn trong container cần điều chỉnh theo image Tomcat đã chọn. Hãy khóa image bằng một tham chiếu dạng registry/repository:tag@sha256:digest thực tế; không dùng latest hoặc tag trôi nổi làm căn cứ tái lập. Ví dụ mount WAR riêng ở chế độ chỉ đọc yêu cầu cấu hình Host phù hợp: nếu unpackWARs đang bật, Tomcat có thể cần ghi thư mục ứng dụng đã giải nén. Hãy đặt unpackWARs="false" để chạy trực tiếp từ WAR, hoặc sao chép WAR vào vùng webapps có quyền ghi trong bước khởi tạo rồi kiểm tra log triển khai.

Ví dụ tệp .env.example:

~~~dotenv
# Thay bằng image Tomcat/JDK đã chọn và digest lấy từ registry.
TOMCAT_IMAGE=registry.example/tomcat-test:10.1.x-jdk21@sha256:replace-with-real-digest
~~~

Không đưa giá trị ví dụ này vào môi trường chạy thật. Hãy thay bằng image đã được phê duyệt, kiểm tra digest và lưu tham chiếu cuối cùng trong manifest của lần chạy.

Nếu chạy Tomcat trực tiếp trên máy thay vì container, hãy cố định thư mục cài đặt và tạo một CATALINA_BASE riêng cho mỗi môi trường. CATALINA_HOME trỏ đến bản cài đặt Tomcat; CATALINA_BASE chứa cấu hình, log, ứng dụng, thư mục tạm và dữ liệu riêng của instance. Cách tách này giúp nhiều môi trường kiểm thử dùng chung bộ cài đặt nhưng không ghi đè cấu hình hoặc log của nhau.

Ví dụ trên Linux:

~~~bash
export JAVA_HOME=/opt/jdk-21
export CATALINA_HOME=/opt/apache-tomcat-10.1.x
export CATALINA_BASE="$PWD/.run/tomcat-test"

mkdir -p "$CATALINA_BASE"/{conf,logs,temp,webapps,work}
cp -a "$CATALINA_HOME/conf/." "$CATALINA_BASE/conf/"
cp sample-app.war "$CATALINA_BASE/webapps/ROOT.war"

"$CATALINA_HOME/bin/catalina.sh" configtest
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Thay đường dẫn và phiên bản bằng giá trị đã khóa trong dự án. Không chỉnh trực tiếp bộ cài đặt dùng chung giữa các lần chạy. Mỗi lần chạy nên khởi tạo CATALINA_BASE từ cấu hình chuẩn đã quản lý phiên bản, sau đó mới nạp ứng dụng và dữ liệu kiểm thử.

### 3.2. Khóa cấu hình Tomcat

Lưu các tệp cấu hình có ảnh hưởng đến bài kiểm thử, tối thiểu gồm những tệp đang được sử dụng:

- server.xml: Connector, cổng, giao thức, TLS, Engine, Host và các thiết lập liên quan.
- context.xml hoặc tệp Context riêng của ứng dụng: session, resource, reloadable và các thuộc tính context.
- web.xml: cấu hình mặc định của ứng dụng web và khai báo liên quan đến Servlet.
- logging.properties: mức log, handler, formatter và vị trí log.
- setenv.sh hoặc setenv.bat: JVM options và CATALINA_OPTS nếu dự án sử dụng.
- Tệp trong conf/Catalina/localhost: cấu hình triển khai riêng theo context path.
- Tệp cấu hình ứng dụng: URL dịch vụ, pool kết nối, JNDI name và feature flag.

Không sao chép một server.xml từ môi trường khác rồi giả định rằng nó phù hợp. Hãy kiểm tra các giá trị gắn với máy như đường dẫn keystore, cổng, địa chỉ bind, tên host và vị trí log. Với TLS, lưu cấu hình Connector, phiên bản giao thức và fingerprint của chứng chỉ công khai; không lưu private key trong bằng chứng thông thường.

Đối với kiểm thử hiệu năng, cần cố định thêm các thông số như maxThreads, acceptCount, maxConnections, connectionTimeout, giới hạn heap và garbage collector. Với kiểm thử chức năng, vẫn cần lưu những thiết lập có thể ảnh hưởng đến kết quả, nhưng không nên thay đổi hàng loạt thông số hiệu năng khi chưa có giả thuyết cụ thể.

### 3.3. Khóa dịch vụ và dữ liệu phụ thuộc

Nếu ứng dụng dùng cơ sở dữ liệu, hãy cố định phiên bản image hoặc phiên bản server, schema, migration và dữ liệu seed. Mỗi lần chạy nên tạo database hoặc schema mới, nạp dữ liệu từ bộ seed xác định rồi chạy test. Tránh dùng chung database phát triển có dữ liệu thay đổi liên tục.

Với dịch vụ bên ngoài, ưu tiên stub hoặc mock có phản hồi xác định. Nếu cần kết nối đến dịch vụ thật, hãy ghi endpoint theo môi trường, phiên bản API, cấu hình proxy, timeout và trạng thái phụ thuộc tại thời điểm chạy. Không lưu token hoặc header xác thực trong evidence.

## 4. Khởi tạo và xác minh môi trường

Trước khi chạy test, thực hiện theo một thứ tự cố định:

1. Lấy đúng Git commit và xác nhận trạng thái working tree. Nếu có thay đổi chưa commit, phải ghi lại patch cần thiết trong nơi lưu trữ được bảo vệ để người khác có thể tái tạo mã nguồn.
2. Dựng image và dịch vụ phụ thuộc theo phiên bản đã khóa.
3. Tạo dữ liệu kiểm thử từ schema và seed đã quản lý phiên bản.
4. Khởi động Tomcat với cấu hình đã chọn.
5. Kiểm tra cấu hình, phiên bản runtime và trạng thái ứng dụng.
6. Chạy cùng một lệnh test, cùng tham số và cùng bộ dữ liệu.
7. Thu thập log, kết quả test, checksum và manifest trước khi dừng môi trường.

Với Tomcat cài trực tiếp, lệnh configtest giúp kiểm tra khả năng đọc cấu hình trước khi khởi động:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Trong container, có thể chạy lệnh tương ứng qua Compose:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh configtest
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh version
docker compose ps
~~~

Tên service tomcat trong các lệnh trên phải khớp với compose.yaml. Nếu image không có công cụ hoặc script mong đợi, hãy dùng lệnh tương đương được cung cấp bởi image đã chọn và ghi rõ lệnh đó trong manifest.

Sau khi Tomcat khởi động, kiểm tra endpoint health của ứng dụng. Ví dụ, nếu ứng dụng cung cấp endpoint /health:

~~~bash
curl -fsS http://127.0.0.1:18080/health
~~~

Thay endpoint bằng đường dẫn thật của ứng dụng. Một phản hồi HTTP 200 chỉ chứng minh endpoint đó đang trả lời; nó không thay thế kiểm thử tích hợp với database, JNDI, session hoặc dịch vụ bên ngoài.

Khi kiểm thử qua reverse proxy hoặc load balancer, hãy kiểm tra cả đường truy cập trực tiếp đến Tomcat và đường truy cập qua proxy nếu mục tiêu kiểm thử yêu cầu. Ghi lại header chuyển tiếp, scheme, host và context path vì cấu hình proxy có thể làm thay đổi redirect, cookie Secure hoặc URL mà ứng dụng tạo ra.

## 5. Thu thập bằng chứng cấu hình

Bằng chứng phải trả lời được ba câu hỏi: lần chạy dùng thành phần nào, thành phần đó được cấu hình ra sao, và test tạo ra kết quả gì.

Một bộ bằng chứng tối thiểu nên có:

| Bằng chứng | Nội dung cần lưu | Lưu ý |
|---|---|---|
| Manifest | Run ID, thời điểm UTC, Git commit, JDK, Tomcat, image digest, artifact checksum và lệnh test | Không ghi bí mật |
| Cấu hình Tomcat | Các tệp cấu hình đã dùng và checksum tương ứng | Giữ nguyên bản gốc đã kiểm thử |
| Cấu hình container | Compose đã phân giải hoặc bản đã làm sạch, image digest và thông tin service | Loại bỏ password, token và biến môi trường nhạy cảm |
| Phiên bản runtime | Kết quả java -version và catalina.sh version | Ghi cả nhà cung cấp JDK |
| Log | Log khởi động, log ứng dụng, access log và log dịch vụ phụ thuộc | Giữ timestamp và múi giờ |
| Kết quả test | Lệnh chạy, test report, exit code, seed và thời lượng | Lưu cả test thất bại |
| Checksum | SHA-256 của WAR và các tệp cấu hình quan trọng | Dùng để phát hiện artifact hoặc config bị thay đổi |
| Môi trường dữ liệu | Phiên bản schema, migration và định danh bộ seed | Chỉ dùng dữ liệu tổng hợp hoặc đã ẩn danh |

Ví dụ tạo thư mục bằng chứng và thu thập một số thông tin trên Linux:

~~~bash
set -eu

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
EVIDENCE_DIR="evidence/$RUN_ID"
mkdir -p "$EVIDENCE_DIR"

git rev-parse HEAD > "$EVIDENCE_DIR/git-commit.txt"
git status --short > "$EVIDENCE_DIR/git-status.txt"
java -version 2> "$EVIDENCE_DIR/host-java-version.txt"

docker compose config > "$EVIDENCE_DIR/compose-config-raw.yml"
docker compose ps > "$EVIDENCE_DIR/compose-ps.txt"
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh version > "$EVIDENCE_DIR/tomcat-version.txt"
docker compose exec -T tomcat java -version > "$EVIDENCE_DIR/container-java-version.txt" 2>&1
docker compose logs --no-color --timestamps > "$EVIDENCE_DIR/startup-and-runtime.log"

sha256sum app/*.war conf/server.xml conf/context.xml > "$EVIDENCE_DIR/checksums.txt"
~~~

Lệnh trên tạo bản Compose thô. Trước khi lưu hoặc chia sẻ tệp đó, hãy rà soát và loại bỏ mọi giá trị bí mật. Tốt hơn, thiết kế cấu hình để bí mật được cấp qua secret store và không xuất hiện trong nội dung Compose đã phân giải. Nếu lệnh checksum có tệp không tồn tại, điều chỉnh danh sách theo các tệp thực tế đã dùng; không bỏ qua lỗi một cách âm thầm.

Trên Windows PowerShell, có thể lấy checksum bằng:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "./app/sample-app.war"
Get-FileHash -Algorithm SHA256 -LiteralPath "./conf/server.xml"
~~~

Có thể ghi kết quả phiên bản Java bằng lệnh java -version và phiên bản Tomcat bằng catalina.bat version. Khi thu thập log, hãy giữ nguyên thời điểm và mã lỗi của tiến trình; không chỉ sao chép một vài dòng cuối khiến mất ngữ cảnh khởi động.

### 5.1. Ghi manifest cho mỗi lần chạy

Manifest là bản kê ngắn, có cấu trúc và được lưu cùng evidence. Ví dụ:

~~~yaml
run:
  id: "20261128T090000Z-build-184"
  started_at_utc: "2026-11-28T09:00:00Z"
  finished_at_utc: "2026-11-28T09:04:32Z"

source:
  repository: "sample-application"
  git_commit: "replace-with-commit-sha"
  working_tree_clean: true
  build_command: "./mvnw clean package"

application:
  artifact: "app/sample-app.war"
  sha256: "replace-with-real-sha256"

runtime:
  os_image: "replace-with-pinned-image"
  architecture: "linux/amd64"
  java_vendor: "replace-with-vendor"
  java_version: "replace-with-full-version"
  tomcat_version: "replace-with-full-version"
  tomcat_image_digest: "sha256:replace-with-real-digest"
  timezone: "UTC"
  file_encoding: "UTF-8"

configuration:
  files:
    - path: "conf/server.xml"
      sha256: "replace-with-real-sha256"
    - path: "conf/context.xml"
      sha256: "replace-with-real-sha256"
  secret_source: "test secret store; values excluded"

test:
  command: "./mvnw verify"
  dataset: "seed-v3"
  random_seed: 481516
  exit_code: 0
  report: "test-results/"
~~~

Các giá trị replace-with... là chỗ cần điền từ lần chạy thật. Manifest không nên chứa mật khẩu, token, private key, cookie, chuỗi kết nối có thông tin xác thực hoặc dữ liệu cá nhân. Nếu test dùng dữ liệu ngẫu nhiên, phải ghi seed và cách khởi tạo để có thể tạo lại cùng dữ liệu.

Nếu môi trường có thay đổi trong lúc chạy, chẳng hạn một service được nâng cấp hoặc cấu hình bị sửa, hãy ghi thời điểm và thay đổi đó. Không chỉnh sửa manifest cũ để làm cho kết quả có vẻ nhất quán; hãy tạo evidence mới cho lần chạy mới.

### 5.2. Giữ liên hệ giữa log và kết quả test

Log cần có timestamp và múi giờ rõ ràng. Nên dùng UTC cho thời điểm thu thập để so sánh log giữa nhiều máy. Nếu ứng dụng hỗ trợ correlation ID hoặc request ID, hãy lưu ID tương ứng trong test report để truy ngược request qua access log, log ứng dụng và log dịch vụ phụ thuộc.

Khi test thất bại, lưu:

- Tên test, đầu vào và bước thất bại.
- HTTP status, response cần thiết và thời gian phản hồi.
- Stack trace đầy đủ cùng các dòng log trước và sau lỗi.
- Access log của request liên quan.
- Trạng thái Tomcat và dịch vụ phụ thuộc tại thời điểm lỗi.
- Exit code của lệnh test và thời điểm kết thúc.

Không chỉ lưu log khi thất bại. Log của lần chạy thành công là mốc so sánh hữu ích để phát hiện cấu hình hoặc hành vi đã thay đổi.

## 6. Tái tạo một lần chạy

Một quy trình tái tạo tốt phải bắt đầu từ trạng thái sạch và dùng lại đúng đầu vào đã ghi trong manifest.

Ví dụ quy trình cho môi trường container:

~~~bash
# 1. Lấy đúng mã nguồn.
git checkout <recorded-commit>

# 2. Xác minh image đã khóa.
docker pull "$TOMCAT_IMAGE"

# 3. Kiểm tra cấu hình trước khi chạy.
docker compose config --quiet

# 4. Khởi tạo dịch vụ và Tomcat.
docker compose up -d

# 5. Xác minh runtime.
docker compose exec -T tomcat /usr/local/tomcat/bin/catalina.sh version

# 6. Nạp schema và seed theo quy trình của dự án.
# Chạy migration/seed bằng script đã được quản lý phiên bản.

# 7. Chạy đúng lệnh test ghi trong manifest.
./mvnw verify

# 8. Thu thập evidence cho lần chạy mới.
docker compose logs --no-color --timestamps
~~~

Thay <recorded-commit> bằng commit thực tế và dùng đúng lệnh migration, seed, test của dự án. Nếu manifest ghi working_tree_clean là false, cần có patch đã lưu an toàn để khôi phục chính xác phần thay đổi chưa commit.

Sau khi tái tạo, so sánh manifest và checksum với lần chạy gốc. Nếu checksum WAR khác, cần xác định khác biệt đến từ mã nguồn, dependency, JDK hay quy trình build. Nếu checksum cấu hình khác, kiểm tra xem cấu hình nào đã thay đổi. Nếu mọi checksum giống nhau nhưng kết quả vẫn khác, tiếp tục so sánh dữ liệu, thời điểm, dịch vụ phụ thuộc, DNS, proxy và tải hệ thống.

Kết quả tái tạo không nhất thiết phải giống tuyệt đối về thời lượng hoặc thứ tự log. Điều cần so sánh là các đầu vào có ảnh hưởng và hành vi quan sát được: trạng thái HTTP, kết quả test, lỗi, số liệu hiệu năng và các điều kiện đã định nghĩa trước.

## 7. Các lỗi thường làm môi trường mất tính tái lập

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Máy này chạy, máy khác lỗi | JDK hoặc Tomcat khác bản vá; khác Jakarta/Javax API | Đối chiếu phiên bản đầy đủ và checksum artifact |
| Lỗi chỉ xuất hiện sau vài lần chạy | Dữ liệu cũ, session còn sót, thư mục work/temp hoặc database không được làm sạch | Tạo CATALINA_BASE và database mới cho mỗi lần chạy |
| Ứng dụng đọc sai cấu hình | Nhầm CATALINA_HOME với CATALINA_BASE hoặc mount nhầm đường dẫn | Ghi đường dẫn runtime và kiểm tra các tệp cấu hình thực tế |
| Redirect hoặc cookie sai khi qua proxy | Sai scheme, host, proxy header hoặc cấu hình proxyName/proxyPort | So sánh truy cập trực tiếp và qua proxy; kiểm tra header chuyển tiếp |
| Lỗi TLS không ổn định giữa máy | Khác truststore, JDK, chứng chỉ hoặc thời gian hệ thống | Ghi JDK, truststore source, fingerprint chứng chỉ và thời gian UTC |
| Test tích hợp lúc đạt lúc trượt | Dịch vụ phụ thuộc chưa sẵn sàng hoặc dữ liệu dùng chung bị thay đổi | Chờ readiness, tạo dữ liệu riêng và ghi trạng thái dependency |
| Log không đủ để điều tra | Log rotation, thiếu access log, timestamp không đồng bộ hoặc chỉ lưu phần cuối | Kiểm tra logging.properties, thời gian hệ thống và phạm vi thu thập |
| Kết quả build khác nhau | Dependency không khóa phiên bản, repository thay đổi hoặc build dùng môi trường khác | Khóa dependency, ghi build tool và checksum WAR |

Một số điểm cần chú ý riêng với Tomcat:

- Cấu hình Connector có thể khiến lỗi chỉ xuất hiện khi tải đồng thời, timeout hoặc kết nối bị giữ lâu. Hãy ghi lại các giới hạn thread và connection có liên quan.
- Cấu hình Context, JNDI và Resource có thể làm ứng dụng kết nối nhầm database hoặc dùng pool khác nhau. Lưu tên resource và cấu hình đã làm sạch.
- Classloader và thư viện đặt trong lib của Tomcat có thể làm thay đổi phiên bản thư viện mà ứng dụng thực sự sử dụng. Ghi nhận các thư viện bổ sung được cài ngoài WAR.
- Session persistence có thể khiến dữ liệu từ lần chạy trước ảnh hưởng lần chạy sau. Xác định rõ có dùng persistent session hay không và xóa trạng thái theo quy trình kiểm thử.
- TLS phụ thuộc vào JDK, truststore, keystore và cấu hình Connector. Chỉ ghi fingerprint và thông tin công khai cần thiết; bảo vệ private key.

## 8. Quản lý và chia sẻ bằng chứng an toàn

Bằng chứng kiểm thử thường chứa nhiều thông tin hơn dự kiến. Log HTTP có thể chứa query string, cookie, địa chỉ email hoặc dữ liệu người dùng. File cấu hình có thể chứa password; dump tiến trình có thể chứa giá trị biến môi trường. Trước khi chia sẻ:

1. Rà soát log và cấu hình để loại bỏ credential, token, cookie, private key và dữ liệu cá nhân.
2. Giữ lại tên biến, cấu trúc cấu hình, phiên bản và checksum cần thiết cho việc tái lập.
3. Dùng tài khoản, chứng chỉ và dữ liệu tổng hợp dành riêng cho kiểm thử.
4. Giới hạn quyền đọc evidence và thời gian lưu theo chính sách của dự án.
5. Ghi rõ tệp nào đã được làm sạch và nội dung nào bị lược bỏ để người nhận hiểu giới hạn của bằng chứng.

Nếu cần chia sẻ bằng chứng nhạy cảm để điều tra, hãy dùng kho lưu trữ được kiểm soát quyền truy cập và gửi tham chiếu đến đúng run ID. Không đính kèm bí mật trực tiếp vào ticket hoặc cuộc trò chuyện công khai.

## 9. Tiêu chí hoàn thành

Một môi trường kiểm thử Tomcat có thể xem là tái lập được khi nhóm có thể thực hiện các việc sau:

- [ ] Xác định chính xác JDK, Tomcat, hệ điều hành hoặc container image đã dùng.
- [ ] Lấy lại đúng mã nguồn và artifact ứng dụng bằng commit và SHA-256.
- [ ] Khôi phục được các tệp cấu hình Tomcat và cấu hình ứng dụng có ảnh hưởng.
- [ ] Khởi tạo được dịch vụ phụ thuộc, schema và dữ liệu seed từ trạng thái sạch.
- [ ] Chạy lại đúng lệnh test với cùng tham số và seed.
- [ ] Đối chiếu được log, test report, exit code và thời điểm chạy.
- [ ] Chia sẻ evidence mà không làm lộ bí mật hoặc dữ liệu cá nhân.

Trong quy trình CI, nên tự động tạo manifest, checksum và log cho mỗi build/test run. Khi có lỗi, đính kèm run ID và đường dẫn evidence vào báo cáo kiểm thử. Cách làm này giúp nhóm chuyển từ mô tả lỗi chung chung sang một lần chạy có thể kiểm chứng, tái tạo và so sánh, đồng thời giảm thời gian tìm nguyên nhân do khác biệt môi trường.

