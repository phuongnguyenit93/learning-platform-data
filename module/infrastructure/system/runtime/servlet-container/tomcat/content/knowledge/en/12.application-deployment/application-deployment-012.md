# Triển khai bất biến thay cho sửa trực tiếp ứng dụng đang chạy

Triển khai bất biến (immutable deployment) là cách phát hành trong đó mỗi lần triển khai sử dụng một artifact đã được build, kiểm thử và định danh rõ ràng. Sau khi artifact được đưa vào môi trường, nội dung của nó không bị sửa trực tiếp trên máy chủ. Khi cần thay đổi mã nguồn hoặc tài nguyên ứng dụng, đội phát triển tạo một artifact mới và triển khai phiên bản mới theo quy trình có kiểm soát.

Với Apache Tomcat, artifact thường là file WAR. Tomcat có thể giải nén WAR thành thư mục ứng dụng, nhưng thư mục được giải nén vẫn thuộc về một bản phát hành cụ thể và cần được xem như nội dung chỉ đọc. Cấu hình theo môi trường, secret, log, file tạm và dữ liệu người dùng phải có vị trí quản lý riêng. Cách làm này giúp biết chính xác instance đang chạy bản nào, triển khai lại được cùng một nội dung và rollback về artifact đã xác minh.

## 1. Vì sao không sửa trực tiếp ứng dụng đang chạy?

### 1.1. Những thay đổi thủ công thường gặp

Khi vận hành Tomcat, đôi khi người quản trị đăng nhập vào máy chủ rồi:

- Sửa file `.class`, JSP, HTML, JavaScript hoặc CSS trong thư mục WAR đã giải nén.
- Thay một file cấu hình bên trong `WEB-INF/classes`.
- Chép đè một số file vào `webapps/orders` để sửa lỗi nóng.
- Chỉnh file trong WAR bằng công cụ archive ngay trên production.
- Thay thư viện JAR trong `WEB-INF/lib` mà không build lại ứng dụng.
- Sửa nội dung ứng dụng đang được nhiều instance cùng phục vụ.

Những thao tác này có thể giải quyết một sự cố trước mắt, nhưng làm cho trạng thái thực tế của máy chủ khác với artifact đã được kiểm thử. Nếu có hai instance, một instance có thể chứa file mới trong khi instance còn lại vẫn chứa file cũ. Một lần redeploy hoặc restart có thể ghi đè thay đổi thủ công và làm lỗi xuất hiện trở lại.

### 1.2. Rủi ro của việc sửa tại chỗ

| Rủi ro | Hệ quả vận hành |
|---|---|
| Không biết chính xác file nào đã thay đổi | Khó tái hiện lỗi và khó xác định phiên bản thực tế |
| Các instance không đồng nhất | Người dùng có thể nhận kết quả khác nhau tùy instance được định tuyến |
| WAR và thư mục giải nén lệch nhau | Lần deploy sau có thể phục hồi nội dung cũ hoặc phát sinh hành vi khó đoán |
| Không có artifact tái tạo được | Không thể dựng lại đúng môi trường khi máy chủ hỏng hoặc cần mở rộng |
| Rollback không đầy đủ | Chỉ phục hồi một số file, bỏ sót thư viện hoặc cấu hình liên quan |
| Thay đổi không qua kiểm thử | Lỗi cú pháp, tương thích, bảo mật hoặc hiệu năng có thể xuất hiện trực tiếp trên production |
| Secret bị đặt trong ứng dụng | Credential có thể bị đóng gói, sao lưu hoặc chia sẻ cùng artifact |
| Không có lịch sử và chủ sở hữu | Khó kiểm toán ai thay đổi gì, khi nào và vì sao |

### 1.3. Immutable deployment giải quyết điều gì?

Một bản phát hành bất biến có các đặc điểm:

1. Artifact được tạo từ một commit/build xác định.
2. Artifact được kiểm thử trước khi phát hành.
3. Artifact được lưu trong kho có version hoặc digest duy nhất.
4. Cùng một artifact được promote qua staging và production, không build lại với nội dung khác.
5. Runtime không chỉnh sửa mã nguồn, thư viện hoặc tài nguyên đóng gói.
6. Cấu hình môi trường và secret được cấp riêng khi chạy.
7. Mỗi instance ghi nhận phiên bản/digest đang chạy và có thể quay về artifact trước đó.

“Bất biến” không có nghĩa ứng dụng không bao giờ được nâng cấp. Mỗi lần nâng cấp tạo một artifact mới; bản phát hành cũ được giữ lại để truy vết hoặc rollback theo chính sách.

## 2. Artifact bất biến trong mô hình Tomcat

### 2.1. WAR là đơn vị phát hành

WAR là một archive chứa ứng dụng web Java, thông thường gồm:

```text
orders.war
├── META-INF/
│   └── context.xml             # Nếu ứng dụng đóng gói Context descriptor
├── WEB-INF/
│   ├── classes/                # Class và tài nguyên ứng dụng
│   ├── lib/                    # Dependency JAR
│   └── web.xml                 # Deployment descriptor nếu có
├── index.jsp
└── static/
```

WAR cần được build từ source và dependency đã xác định. Không sửa nội dung WAR sau khi CI tạo artifact. Nếu cần thay đổi JSP, class, thư viện hoặc tài nguyên tĩnh, build một WAR mới.

### 2.2. Thư mục giải nén không phải nơi chỉnh sửa production

Khi Host có `unpackWARs="true"`, Tomcat có thể giải nén WAR thành thư mục ứng dụng trong `appBase`, ví dụ:

```text
$CATALINA_BASE/
└── webapps/
    ├── orders.war
    └── orders/
        ├── WEB-INF/
        ├── META-INF/
        └── static/
```

Thư mục `orders/` là nội dung triển khai được giải nén từ WAR. Dù file hệ thống có thể cho phép ghi, không nên chỉnh sửa nội dung tại đây như một cơ chế phát hành. Nếu sửa trực tiếp, nội dung thư mục có thể không còn khớp với WAR, gây khó xác định Tomcat đang phục vụ file nào và thay đổi có tồn tại sau redeploy hay không.

Nếu muốn tránh giải nén WAR, có thể cấu hình `unpackWARs="false"` theo yêu cầu ứng dụng và phiên bản Tomcat. Quyết định này có tác động tới cách truy cập tài nguyên, JSP compilation và hiệu năng; hãy kiểm thử trước. Dù giải nén hay chạy trực tiếp từ WAR, nguyên tắc vẫn là artifact phát hành không bị chỉnh sửa tại runtime.

### 2.3. Phân biệt `CATALINA_HOME`, `CATALINA_BASE` và `appBase`

Tomcat hỗ trợ tách distribution cài đặt khỏi cấu hình/dữ liệu của từng instance:

| Thành phần | Vai trò |
|---|---|
| `CATALINA_HOME` | Thư mục chứa Tomcat binary, script và thư viện cài đặt |
| `CATALINA_BASE` | Thư mục cấu hình, log, temp, work và ứng dụng của một instance |
| `Host appBase` | Thư mục Host dùng để tìm WAR và ứng dụng được triển khai, thường là `webapps` |
| `docBase` | Vị trí nội dung ứng dụng mà Context phục vụ; có thể là WAR hoặc thư mục ứng dụng |

Ví dụ một instance:

```text
/opt/apache-tomcat-11/             # CATALINA_HOME
└── bin/

/srv/tomcat-orders/                # CATALINA_BASE
├── conf/
│   ├── server.xml
│   └── Catalina/localhost/
├── logs/
├── temp/
├── work/
└── webapps/                       # Host appBase
    └── orders.war
```

Có thể dùng chung một `CATALINA_HOME` cho nhiều instance nếu chúng được cấu hình và vận hành đúng cách, nhưng mỗi instance cần `CATALINA_BASE` riêng, cổng riêng, log riêng và quy trình phát hành riêng. Không dùng chung một thư mục `webapps` có thể ghi đồng thời cho nhiều instance nếu chưa thiết kế rõ quyền sở hữu và cơ chế đồng bộ.

### 2.4. Nội dung nào được phép thay đổi khi runtime?

Một ứng dụng bất biến vẫn cần dữ liệu thay đổi trong quá trình hoạt động. Hãy tách các loại nội dung:

| Nội dung | Nơi quản lý phù hợp | Có nên nằm trong WAR? |
|---|---|---|
| Class, JAR, JSP, static asset | WAR/artifact repository | Có |
| Cấu hình không bí mật theo môi trường | Context descriptor ngoài WAR, environment, system property hoặc config store | Tùy thiết kế; thường không đóng giá trị riêng môi trường vào WAR |
| Password, token, private key | Secret manager hoặc secret injection runtime | Không |
| Log | `CATALINA_BASE/logs`, logging backend hoặc nền tảng thu thập log | Không |
| File upload, báo cáo sinh ra, dữ liệu người dùng | Database, object storage hoặc volume dữ liệu riêng | Không |
| File tạm và JSP compiled output | `CATALINA_BASE/temp` và `CATALINA_BASE/work` | Không |
| Session runtime | Session manager, shared store hoặc cơ chế persistence/replication | Không đóng vào WAR |

Không để ứng dụng ghi file upload, log hoặc dữ liệu nghiệp vụ vào thư mục WAR đã giải nén. Khi thay artifact, các file đó có thể bị xóa hoặc không được mang sang bản mới.

## 3. Xây dựng artifact có thể tái tạo

### 3.1. Build một lần, promote nhiều môi trường

Pipeline nên tạo artifact một lần từ source commit đã xác định, sau đó dùng đúng file đó cho các môi trường:

```mermaid
flowchart LR
    A[Source commit] --> B[Build WAR]
    B --> C[Unit / integration tests]
    C --> D[Security and quality checks]
    D --> E[Publish immutable artifact]
    E --> F[Deploy staging]
    F --> G[Acceptance / smoke tests]
    G --> H[Promote same artifact]
    H --> I[Deploy production]
    I --> J[Verify health and version]
```

Không build lại WAR riêng cho production chỉ để thay URL hoặc password. Nếu build output khác nhau giữa staging và production, việc so sánh kết quả kiểm thử không còn đáng tin cậy. Hãy để endpoint và secret được cung cấp khi chạy.

### 3.2. Định danh artifact

Mỗi artifact cần có định danh duy nhất và không bị tái sử dụng cho nội dung khác. Có thể dùng:

- Version release, ví dụ `orders-2.8.4.war`.
- Commit SHA hoặc build number trong metadata.
- SHA-256 checksum của file WAR.
- Build provenance, SBOM và chữ ký artifact nếu pipeline hỗ trợ.

Ví dụ tính SHA-256:

```bash
sha256sum orders-2.8.4.war
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\orders-2.8.4.war -Algorithm SHA256
```

Checksum giúp xác minh file đã nhận đúng nội dung đã publish. Checksum không thay thế chữ ký hoặc kiểm soát quyền truy cập artifact repository; người có thể thay cả WAR lẫn checksum vẫn có thể giả mạo cả hai.

### 3.3. Không ghi đè cùng một version

Kho artifact nên coi version release là bất biến. Không upload nội dung mới lên cùng tọa độ `orders:2.8.4` hoặc cùng tên file `orders-2.8.4.war` sau khi đã phát hành. Nếu cần sửa lỗi, tạo `2.8.5` hoặc version mới theo quy tắc release.

Quy tắc này giúp:

- Deployment record luôn chỉ ra đúng nội dung đã chạy.
- Rollback có thể tải lại artifact cũ.
- Các môi trường không vô tình nhận những bytes khác nhau dưới cùng tên version.
- Điều tra sự cố và kiểm toán có bằng chứng nhất quán.

### 3.4. Khóa dependency và môi trường build

Để tái tạo artifact, cần quản lý:

- Phiên bản JDK và build tool.
- Dependency trực tiếp và dependency bắc cầu.
- Plugin build, compiler options và profile.
- File lock/BOM hoặc dependency management phù hợp.
- Biến đầu vào build và commit source.
- Base image nếu build trong container.

Không dùng dependency version động như `LATEST`, wildcard hoặc snapshot không kiểm soát trong production build. Nếu dependency thay đổi mà không đổi source, WAR có thể khác dù commit giống nhau.

## 4. Tách cấu hình runtime khỏi artifact

### 4.1. Một WAR cho nhiều môi trường

Giả sử ứng dụng `orders` chạy ở development, staging và production. WAR nên giữ cùng một nội dung; endpoint database, mức log, hostname dịch vụ và credential được cung cấp theo môi trường.

| Cấu hình | Development | Staging | Production |
|---|---|---|---|
| Database URL | `jdbc:postgresql://db-dev/orders` | `jdbc:postgresql://db-stg/orders` | `jdbc:postgresql://db-prod/orders` |
| External API | Sandbox | Pre-production | Production endpoint |
| Log level | DEBUG có giới hạn | INFO | INFO/WARN theo chính sách |
| Secret | Credential dev riêng | Credential staging riêng | Secret production riêng |
| Upload storage | Local test hoặc bucket dev | Bucket staging | Bucket production |

Không đóng password production vào WAR. Không sao chép secret production sang staging chỉ để làm môi trường thử nghiệm giống hơn.

### 4.2. Context descriptor bên ngoài WAR

Tomcat cho phép cấu hình Context bằng descriptor bên ngoài ứng dụng, thường nằm dưới:

```text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
```

File descriptor này có thể chứa Resource, Environment, Valve hoặc tham chiếu cấu hình riêng môi trường. Khi dùng descriptor ngoài, không đưa secret thật vào Git; dùng placeholder và nguồn cấp secret runtime đã được xác minh theo phiên bản Tomcat.

Ví dụ minh họa DataSource:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="${ORDERS_DB_URL}"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30" />
</Context>
```

Placeholder cần có property source phù hợp trong phiên bản Tomcat đang chạy. Không giả định Tomcat tự đọc mọi environment variable nếu chưa bật nguồn thay thế thuộc tính. Secret phải được cấp cho đúng tiến trình và không được ghi vào file cấu hình version control.

### 4.3. Cấu hình ứng dụng trong WAR

Nếu framework đọc `application.properties`, YAML hoặc XML bên trong WAR, cơ chế placeholder có thể khác với cơ chế property replacement của Tomcat. Cần chọn một trong các cách được framework hỗ trợ:

- Environment variable được framework đọc khi khởi động.
- System property không nhạy cảm.
- Config file mount ngoài artifact.
- Secret manager API hoặc integration do nền tảng cung cấp.

Không cho rằng `${ORDERS_DB_PASSWORD}` trong mọi file đều được Tomcat thay thế giống `server.xml` hoặc Context descriptor. Xác định thành phần nào đọc file và kiểm thử cách nạp cấu hình trong đúng runtime.

### 4.4. Externalize dữ liệu ghi được

Nếu ứng dụng cần ghi upload hoặc báo cáo, cấu hình đường dẫn ra ngoài `webapps/orders`:

```properties
orders.upload.directory=/var/lib/orders/uploads
orders.export.directory=/var/lib/orders/exports
```

Đường dẫn ví dụ cần được cấp quyền phù hợp cho tài khoản chạy Tomcat. Trong môi trường container, dùng volume hoặc object storage thay cho việc ghi vào container filesystem nếu dữ liệu cần tồn tại qua lần thay image/container.

## 5. Quy trình triển khai WAR bất biến trên Tomcat

### 5.1. Chuẩn bị trước khi triển khai

Trước khi thay đổi production:

1. Xác định instance, `CATALINA_BASE`, Host, `appBase`, Context path và phiên bản Tomcat.
2. Lấy WAR từ artifact repository theo version/digest đã phê duyệt.
3. Xác minh checksum/chữ ký và build metadata.
4. Kiểm tra cấu hình runtime và secret reference đã sẵn sàng.
5. Xác nhận database schema tương thích với bản ứng dụng mới.
6. Chuẩn bị health check, smoke test và tiêu chí dừng rollout.
7. Xác nhận artifact trước đó còn sẵn để rollback.

Không build hoặc sửa WAR trên production server. Máy chủ triển khai chỉ nhận artifact đã được tạo và kiểm thử trong pipeline.

### 5.2. Stop-and-redeploy cho một instance

Với một instance đơn giản, quy trình có thể gồm:

1. Đưa ứng dụng vào maintenance/drain nếu có reverse proxy.
2. Dừng Context hoặc dừng Tomcat theo quy trình vận hành.
3. Lưu lại version/digest hiện tại và bảo đảm dữ liệu ghi được nằm ngoài thư mục ứng dụng.
4. Đưa WAR mới vào vị trí staging trên cùng filesystem.
5. Xác minh checksum lần cuối.
6. Triển khai artifact bằng cơ chế đã chọn: Tomcat Manager, deploy lúc startup hoặc cơ chế automation của tổ chức.
7. Chờ Context khởi động và chạy health/smoke test.
8. Chỉ mở traffic lại khi ứng dụng đạt tiêu chí sẵn sàng.

Nếu dừng toàn bộ Tomcat, dùng service manager hoặc script phù hợp. Nếu chỉ stop Context, bảo đảm các request đang chạy và task nền được xử lý theo lifecycle của ứng dụng.

### 5.3. Deploy có kiểm soát khi dùng `autoDeploy`

Tomcat Host có các thuộc tính như `deployOnStartup`, `autoDeploy` và `unpackWARs`:

- `deployOnStartup` điều khiển việc triển khai ứng dụng trong `appBase` khi Host khởi động.
- `autoDeploy` cho phép Host theo dõi thay đổi và triển khai/redeploy ứng dụng khi Tomcat đang chạy.
- `unpackWARs` điều khiển việc giải nén WAR thành thư mục ứng dụng.

Nếu `autoDeploy=true`, việc chép file vào `appBase` có thể kích hoạt quá trình deploy/redeploy theo cơ chế Host. Không chép một WAR còn đang truyền dở vào tên file cuối cùng mà Tomcat đang theo dõi; có thể tạo trạng thái archive chưa hoàn chỉnh hoặc kích hoạt triển khai sai thời điểm.

Một phương án là upload vào thư mục staging ngoài `appBase`, xác minh checksum rồi đưa file hoàn chỉnh vào vị trí deploy theo bước cuối có kiểm soát. Nếu tổ chức yêu cầu lịch triển khai rõ ràng, có thể tắt `autoDeploy` và dùng quy trình deploy tường minh. Cần đọc Host Configuration Reference và kiểm thử hành vi của đúng phiên bản Tomcat trước khi chọn cách triển khai.

### 5.4. Tránh ghi đè WAR khi Context đang sử dụng

Không thay bytes của WAR hoặc file trong thư mục ứng dụng khi Context đang xử lý request. Việc thay file tại chỗ có thể tạo ra trạng thái hỗn hợp: class đã được nạp từ bản cũ, resource được đọc từ bản mới, JSP được compile từ thời điểm khác hoặc thư viện không còn nhất quán.

Hãy dùng quy trình deploy/redeploy có kiểm soát hoặc triển khai instance mới. Khi thay artifact, đảm bảo Tomcat nhận một bản hoàn chỉnh và chỉ khởi tạo Context sau khi nội dung đã sẵn sàng.

## 6. Các chiến lược phát hành

### 6.1. Stop-and-start

Stop-and-start dừng ứng dụng/instance, thay artifact rồi khởi động lại. Đây là cách đơn giản, phù hợp hệ thống nhỏ hoặc có maintenance window.

Ưu điểm:

- Quy trình dễ hiểu và dễ kiểm soát.
- Chỉ có một phiên bản phục vụ tại một thời điểm.
- Có thể phục hồi artifact cũ nếu startup mới thất bại.

Hạn chế:

- Có thời gian gián đoạn.
- Request đang chạy cần drain hoặc có thể bị ngắt.
- Session trong bộ nhớ có thể mất nếu không có persistence/replication.

### 6.2. Rolling deployment

Với nhiều Tomcat instance sau load balancer, có thể cập nhật từng instance:

```mermaid
flowchart TD
    A[Load balancer: Instance A + B + C] --> B[Drain A]
    B --> C[Deploy artifact mới lên A]
    C --> D[Health check A]
    D --> E[Đưa A trở lại pool]
    E --> F[Drain B]
    F --> G[Deploy và kiểm tra B]
    G --> H[Đưa B trở lại pool]
    H --> I[Drain C]
    I --> J[Deploy và kiểm tra C]
    J --> K[Hoàn tất rollout]
```

Mỗi instance chỉ trở lại load balancer khi health check đạt. Nếu một instance thất bại, dừng rollout và đánh giá rollback trước khi cập nhật instance tiếp theo.

Rolling deployment yêu cầu:

- Các instance cũ và mới có thể cùng phục vụ trong giai đoạn chuyển tiếp.
- Database schema tương thích với cả hai phiên bản trong lúc rollout.
- Session hoặc request routing được thiết kế phù hợp.
- Load balancer có cơ chế drain/readiness.
- Artifact và cấu hình mỗi instance được quản lý độc lập.

### 6.3. Blue-green deployment

Blue-green dùng hai nhóm môi trường:

- **Blue:** phiên bản hiện đang phục vụ.
- **Green:** nhóm instance mới đã triển khai artifact mới và được kiểm tra.

Khi Green sẵn sàng, thay đổi route/load balancer để chuyển traffic sang Green. Nếu phát hiện lỗi, chuyển traffic trở lại Blue trong giới hạn tương thích dữ liệu.

```mermaid
flowchart LR
    U[Users] --> LB[Load balancer]
    LB -->|Trước chuyển đổi| B[Blue: version N]
    LB -.->|Sau chuyển đổi| G[Green: version N+1]
    B --> DB[(Shared database)]
    G --> DB
```

Blue-green giảm thời gian gián đoạn và tạo đường rollback traffic nhanh. Tuy nhiên, nó cần tài nguyên để chạy hai nhóm instance cùng lúc và yêu cầu database/schema, message format, cache và session tương thích trong giai đoạn song song.

### 6.4. Canary deployment

Canary triển khai phiên bản mới tới một tỷ lệ traffic hoặc nhóm người dùng nhỏ trước. Theo dõi error rate, latency, saturation, business metric và log. Nếu các chỉ số nằm trong ngưỡng, tăng dần tỷ lệ traffic; nếu không, ngừng rollout và quay lại phiên bản ổn định.

Canary cần routing có thể phân nhóm ổn định. Không chỉ gửi một vài request ngẫu nhiên nếu session hoặc luồng nghiệp vụ cần giữ người dùng ở cùng một phiên bản.

### 6.5. So sánh chiến lược

| Chiến lược | Gián đoạn | Tài nguyên cần thêm | Khả năng rollback | Phù hợp |
|---|---|---|---|---|
| Stop-and-start | Có thể có | Thấp | Khôi phục artifact cũ và restart | Một instance, hệ thống nhỏ |
| Rolling | Thấp nếu còn đủ replica | Vừa | Rollback từng instance hoặc toàn cụm | Cụm nhiều instance |
| Blue-green | Thấp khi chuyển route tốt | Cao, thường cần hai môi trường | Chuyển route về nhóm cũ | Hệ thống cần release nhanh và rollback traffic |
| Canary | Thấp, tăng theo tỷ lệ | Vừa đến cao tùy routing | Dừng tăng traffic và chuyển về bản cũ | Hệ thống có telemetry và traffic segmentation |

Không có chiến lược nào tự động bảo đảm không mất dữ liệu. Cần phối hợp session, database migration, message processing và state bên ngoài.

## 7. Parallel deployment theo version của Tomcat

### 7.1. Cơ chế versioned Context

Tomcat hỗ trợ parallel deployment cho cùng một Context path bằng cách đặt version suffix trong tên WAR hoặc thư mục ứng dụng theo định dạng:

```text
orders##2026-11-28.war
orders##2026-12-05.war
```

Hai artifact cùng ánh xạ tới context path `/orders` nhưng có version khác nhau. Tomcat có thể giữ nhiều phiên bản Context cùng tồn tại để hỗ trợ session đang gắn với phiên bản cũ trong lúc người dùng mới được định tuyến tới phiên bản mới theo quy tắc parallel deployment.

Tên version là chuỗi định danh; cần tuân thủ quy tắc version ordering của Tomcat. Không dùng tên file có version suffix nếu tổ chức chưa kiểm thử cơ chế định tuyến/session trên đúng phiên bản Tomcat.

### 7.2. Session-aware routing

Parallel deployment có hành vi đặc biệt với session:

- Request chưa có session có thể được chuyển tới phiên bản mới nhất.
- Request có session được tạo bởi một phiên bản có thể tiếp tục được phục vụ bởi phiên bản đó trong thời gian phiên bản còn được triển khai.
- Phiên bản cũ có thể được gỡ khi không còn session liên quan theo quy tắc và cấu hình của Tomcat.

Điều này hữu ích khi triển khai ứng dụng có session, nhưng không thay thế hoàn toàn rolling hoặc blue-green. Cần kiểm tra session timeout, session persistence, serialization compatibility và hành vi khi client gửi cookie session cũ.

### 7.3. Ví dụ triển khai hai version

```text
$CATALINA_BASE/webapps/
├── orders##2026-11-28.war
└── orders##2026-12-05.war
```

Tomcat nhận diện cùng context path `/orders` và hai version riêng. Khi triển khai, cần kiểm tra log Host/Context, trạng thái ứng dụng, session routing và thời điểm version cũ được undeploy. Nếu cả hai WAR cùng khai báo cấu hình riêng hoặc dùng cùng external resource, phải bảo đảm chúng tương thích khi chạy song song.

### 7.4. Giới hạn cần lưu ý

- Không phải mọi ứng dụng đều tương thích khi hai phiên bản cùng chạy trong một JVM.
- Hai version có thể cùng kết nối database và message broker; schema/message contract phải tương thích.
- Session object được serialize có thể không tương thích giữa hai version.
- Static state, cache cục bộ hoặc file dùng chung có thể gây tương tác giữa các version.
- Version cũ có thể tiếp tục tồn tại lâu nếu session chưa hết hạn.
- Cần tính tài nguyên CPU, heap, thread và connection pool cho hai phiên bản đồng thời.

## 8. Database migration và dữ liệu bền vững

### 8.1. Artifact bất biến không làm database bất biến

Ứng dụng thường cần thay đổi schema database khi phát hành phiên bản mới. Tuy nhiên, rollback artifact không tự động rollback dữ liệu. Nếu phiên bản mới xóa cột hoặc đổi semantics dữ liệu, phiên bản cũ có thể không chạy được sau khi chuyển traffic trở lại.

Do đó, database migration phải được thiết kế tương thích với giai đoạn rollout và rollback.

### 8.2. Mô hình expand-and-contract

Một quy trình thường dùng:

1. **Expand:** thêm bảng/cột/index mới nhưng vẫn giữ cấu trúc cũ.
2. **Deploy compatible app:** phát hành ứng dụng có thể đọc/ghi theo cách tương thích với schema cũ và mới.
3. **Migrate data:** backfill hoặc chuyển đổi dữ liệu theo batch có kiểm soát.
4. **Switch behavior:** chuyển ứng dụng sang cấu trúc mới sau khi xác minh.
5. **Contract:** ở một release sau, khi không còn phiên bản cũ sử dụng schema cũ, mới loại bỏ cột/bảng cũ.

Không xóa cột hoặc đổi kiểu dữ liệu ngay trong cùng release nếu phiên bản cũ vẫn có thể được khởi động lại khi rollback.

### 8.3. Migration phải có version và audit

Dùng công cụ migration như Flyway hoặc Liquibase nếu phù hợp. Migration cần được version hóa, review, chạy theo pipeline có kiểm soát và có bằng chứng trạng thái đã áp dụng.

Không để mỗi instance Tomcat tự chạy migration phá hủy hoặc chạy đồng thời không kiểm soát khi khởi động. Nếu migration cần lock hoặc chỉ được chạy một lần, thực hiện qua một job/release step chuyên biệt.

### 8.4. Lưu dữ liệu ngoài thư mục ứng dụng

Không đặt dữ liệu cần tồn tại qua redeploy trong:

- `webapps/orders/uploads`.
- `webapps/orders/exports`.
- `WEB-INF/classes` hoặc thư mục nằm trong WAR.
- Thư mục giải nén mà Tomcat có thể xóa khi redeploy.

Ưu tiên database, object storage hoặc volume dữ liệu riêng. Cần backup, retention, quyền truy cập và quy trình phục hồi độc lập với WAR.

## 9. Session, cache và công việc nền khi rollout

### 9.1. Session

Khi thay Context hoặc Tomcat instance, session trong bộ nhớ có thể mất. Nếu yêu cầu người dùng giữ phiên đăng nhập qua deploy, cân nhắc:

- Session persistence phù hợp.
- Session replication hoặc shared session store.
- Sticky session trong thời gian chuyển đổi.
- Parallel deployment nếu hành vi session-aware phù hợp.
- Thiết kế ứng dụng để có thể yêu cầu người dùng đăng nhập lại khi cần.

Không serialize session chứa object không tương thích giữa các version. Tránh đưa các service, JDBC Connection, thread hoặc object phụ thuộc classloader vào session.

### 9.2. Cache

Cache cục bộ trong JVM không tự đồng bộ giữa instance hoặc version. Khi rollout, phiên bản cũ và mới có thể đọc/ghi cùng cache bên ngoài. Cần quản lý cache key, schema và invalidation sao cho hai phiên bản không diễn giải dữ liệu khác nhau.

Nếu cache key đổi cấu trúc, có thể version hóa key hoặc dùng chiến lược dual-read/dual-write trong giai đoạn chuyển tiếp. Không xóa toàn bộ cache production một cách tùy tiện vì có thể tạo tải đột biến lên database.

### 9.3. Message consumer và background jobs

Rolling deployment có thể làm hai version cùng chạy consumer. Cần kiểm tra:

- Có cơ chế leader/consumer group để tránh xử lý trùng không?
- Message schema có tương thích giữa hai version không?
- Shutdown có pause/stop consumer và hoàn tất message đang xử lý không?
- Handler có idempotent khi message được gửi lại không?
- Cron job có chạy đồng thời ở nhiều instance không?

Nếu một job chỉ được phép chạy một lần, dùng distributed lock, scheduler cluster hoặc job runner chuyên biệt thay vì dựa vào việc chỉ có một Tomcat instance.

## 10. Rollback một bản phát hành bất biến

### 10.1. Rollback ứng dụng

Rollback ứng dụng là triển khai lại artifact trước đó đã được lưu, cùng cấu hình runtime tương thích. Không khôi phục bằng cách chép một số file cũ vào thư mục hiện tại.

Một quy trình rollback:

1. Dừng rollout và xác định phạm vi instance bị ảnh hưởng.
2. Drain instance lỗi hoặc chuyển traffic khỏi nhóm lỗi.
3. Lấy artifact cũ theo version/digest đã ghi nhận.
4. Khôi phục cấu hình runtime tương ứng nếu cấu hình cũng thay đổi.
5. Triển khai artifact cũ bằng quy trình đầy đủ.
6. Chạy health check, smoke test và kiểm tra metric.
7. Chỉ mở traffic khi phiên bản cũ hoạt động ổn định.
8. Ghi nhận nguyên nhân, thời điểm, artifact và kết quả rollback.

### 10.2. Rollback không nhất thiết đảo ngược database

Nếu database migration theo expand-and-contract, thường có thể rollback artifact mà không rollback schema ngay. Điều này an toàn hơn việc cố đảo ngược migration có thể đã làm mất dữ liệu.

Nếu migration có thay đổi phá hủy hoặc chuyển đổi dữ liệu không thể đảo ngược, cần có backup/restore và quyết định riêng. Không tuyên bố rollback thành công chỉ vì WAR cũ đã khởi động; phải kiểm tra dữ liệu và các luồng nghiệp vụ quan trọng.

### 10.3. Giữ lại artifact và cấu hình release

Mỗi release nên lưu:

- WAR hoặc image digest chính xác.
- Source commit và build ID.
- Checksum/chữ ký/SBOM nếu có.
- Cấu hình runtime hoặc version của config bundle.
- Database migration đã áp dụng.
- Thời gian deploy và danh sách instance.
- Kết quả health/smoke test.
- Người hoặc pipeline thực hiện.
- Artifact trước đó dùng cho rollback.

Không lưu secret thật trong release manifest; chỉ lưu tên secret reference hoặc version của secret store nếu phù hợp.

## 11. Bảo mật và quyền filesystem

### 11.1. Tài khoản Tomcat không nên có quyền sửa artifact

Nếu mô hình triển khai cho phép, dùng tài khoản deploy để ghi artifact vào thư mục release, sau đó đặt quyền đọc cho tài khoản chạy Tomcat. Tài khoản Tomcat chỉ cần đọc nội dung ứng dụng và ghi vào các thư mục runtime được chỉ định như `logs`, `temp`, `work` và volume dữ liệu.

Không cấp quyền ghi rộng trên toàn bộ `CATALINA_BASE` nếu không cần. Đặc biệt, tránh để ứng dụng web ghi vào `webapps` hoặc thư mục chứa WAR.

### 11.2. Quyền tối thiểu cho từng thư mục

Ví dụ phân chia quyền:

| Thư mục | Quyền của deploy user | Quyền của Tomcat user |
|---|---|---|
| WAR/release artifact | Ghi khi phát hành | Đọc |
| `conf` | Quản lý theo quy trình cấu hình | Đọc |
| `logs` | Đọc/thu thập theo quyền | Ghi |
| `temp`, `work` | Không cần ghi thường xuyên | Ghi |
| Upload/data volume | Theo chính sách dữ liệu | Ghi đúng thư mục ứng dụng cần |
| Secret mount | Quản lý bởi secret platform | Chỉ đọc nếu workload cần |

Đây là mô hình tham khảo; quyền chính xác tùy hệ điều hành, service account và công cụ triển khai. Không dùng `chmod 777` hoặc cấp quyền ghi cho mọi người dùng để khắc phục lỗi permission.

### 11.3. Không dùng Tomcat Manager như một API công khai

Tomcat Manager có thể triển khai, reload và undeploy ứng dụng. Nếu dùng Manager trong pipeline:

- Chỉ bật ứng dụng Manager khi thật sự cần.
- Hạn chế truy cập bằng network policy/IP allowlist.
- Dùng tài khoản riêng, role tối thiểu và secret được quản lý an toàn.
- Không đưa credential Manager vào source code hoặc script công khai.
- Ghi audit log cho hoạt động deploy/undeploy.
- Tắt endpoint quản trị không cần thiết trên production.

Không expose Manager qua Internet chỉ để pipeline có thể upload WAR. Có thể chạy deployment agent hoặc pipeline runner trong mạng quản trị riêng.

## 12. Kiểm tra tính bất biến sau triển khai

### 12.1. Xác minh version và checksum

Sau deploy, ghi nhận:

- Version ứng dụng từ build metadata hoặc endpoint version nội bộ.
- SHA-256 của WAR được triển khai.
- Tomcat version và Java runtime.
- Instance/Host/Context path.
- Config bundle version hoặc config revision.

Nếu Tomcat giải nén WAR, checksum của thư mục không giống checksum WAR vì cách lưu trữ khác nhau. Vì vậy, lưu checksum artifact gốc trong deployment record và xác minh WAR nguồn trước khi triển khai. Nếu cần kiểm tra thư mục giải nén, dùng manifest/file hash được tạo từ pipeline và so sánh theo quy trình phù hợp.

### 12.2. Kiểm tra file system

Sau triển khai:

- Xác nhận WAR đúng version và không bị thay đổi.
- Kiểm tra thư mục ứng dụng không có file lạ được sửa trực tiếp.
- Xác nhận tài khoản Tomcat không có quyền ghi vào artifact nếu kiến trúc cho phép.
- Kiểm tra log/temp/work và data volume ở đúng vị trí.
- Kiểm tra secret không xuất hiện trong WAR, image, log hoặc release manifest.

### 12.3. Health check và smoke test

Health check nên phân biệt:

- **Liveness:** tiến trình/ứng dụng còn sống và có thể tiếp tục hoạt động.
- **Readiness:** ứng dụng đã sẵn sàng nhận traffic, dependency cần thiết đã hoạt động.
- **Startup:** ứng dụng đã hoàn thành khởi tạo ban đầu.

Không để liveness thất bại chỉ vì database tạm thời chậm nếu việc restart liên tục làm sự cố nặng hơn. Readiness có thể phản ánh dependency thiết yếu, nhưng cần tránh biến health endpoint thành một truy vấn nặng tới mọi hệ thống phụ thuộc.

Smoke test nên kiểm tra các luồng quan trọng như đăng nhập, đọc dữ liệu, tạo giao dịch thử nghiệm an toàn, upload/download và kết nối dependency. Không chỉ kiểm tra HTTP 200 ở trang chủ.

### 12.4. Theo dõi sau rollout

Theo dõi ít nhất:

- HTTP 4xx/5xx và exception rate.
- Latency p50/p95/p99.
- Thread pool và connection pool saturation.
- Heap, GC, CPU và số thread.
- Database latency và lỗi downstream.
- Queue lag, consumer errors và retry.
- Business metric như tỷ lệ tạo đơn thành công.

So sánh với baseline trước deploy. Nếu vượt ngưỡng, dừng rollout hoặc rollback theo tiêu chí đã định trước.

## 13. Ví dụ quy trình release từ CI tới Tomcat

Giả sử ứng dụng `orders` phát hành `2.8.5`.

**Bước 1 — Build.** CI checkout commit đã xác định, dùng JDK/build tool và dependency đã khóa, tạo `orders-2.8.5.war`.

**Bước 2 — Kiểm thử.** Chạy unit test, integration test, kiểm tra dependency, scan bảo mật và smoke test trong môi trường thử nghiệm.

**Bước 3 — Publish.** Tính SHA-256, lưu WAR và metadata vào artifact repository. Đánh dấu version không được ghi đè.

**Bước 4 — Staging.** Pipeline tải artifact theo version/digest, cấp cấu hình và secret staging, triển khai lên Tomcat staging và chạy acceptance test.

**Bước 5 — Phê duyệt release.** Xác nhận database migration tương thích, kế hoạch rollout, health check, rollback artifact và cửa sổ triển khai.

**Bước 6 — Production.** Pipeline tải đúng WAR đã dùng ở staging, xác minh checksum, drain từng instance và deploy theo rolling hoặc blue-green.

**Bước 7 — Verify.** Kiểm tra version endpoint, Context readiness, access log, error rate, latency và business metric.

**Bước 8 — Complete.** Ghi release record gồm digest, config revision, migration, instance và kết quả. Giữ artifact `2.8.4` để rollback nếu cần.

### 13.1. Ví dụ lệnh kiểm tra artifact

Linux:

```bash
sha256sum orders-2.8.5.war
unzip -t orders-2.8.5.war
```

Windows PowerShell:

```powershell
Get-FileHash .\orders-2.8.5.war -Algorithm SHA256
```

`unzip -t` chỉ kiểm tra cấu trúc archive, không xác minh ứng dụng chạy đúng. Cần triển khai vào môi trường thử nghiệm và chạy test thực tế.

### 13.2. Ví dụ release manifest

```yaml
application: orders
release: 2.8.5
artifact: orders-2.8.5.war
sha256: "<sha256-from-build-pipeline>"
source_commit: "<git-commit-sha>"
build_id: "<ci-build-id>"
tomcat_target: "11.0.x"
java_target: "17+"
config_revision: "orders-production-config-42"
database_migrations:
  - "V20261128_01"
previous_release: "2.8.4"
```

Manifest này chỉ lưu định danh và tham chiếu cấu hình; không lưu mật khẩu, token hoặc private key. Có thể bổ sung thông tin deploy time, instance và kết quả smoke test trong hệ thống release management.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Sửa file trong `webapps/orders` | Runtime khác WAR đã phát hành | Build WAR mới và triển khai lại |
| Chép WAR khi file còn đang upload vào `appBase` | Tomcat có thể thấy archive chưa hoàn chỉnh | Upload vào staging ngoài `appBase`, xác minh rồi triển khai |
| Ghi đè artifact cùng version | Không biết môi trường nào chạy bytes nào | Version mới cho mọi nội dung mới, không overwrite release đã publish |
| Build lại riêng cho production | WAR khác artifact đã kiểm thử | Promote đúng artifact/digest từ staging |
| Đóng URL/password production vào WAR | Rò rỉ secret và mất khả năng promote cùng artifact | Externalize config và secret |
| Ghi upload vào thư mục ứng dụng | Dữ liệu có thể mất khi redeploy | Dùng volume, database hoặc object storage |
| Copy toàn bộ `conf` cũ sang instance mới | Mang theo cấu hình lỗi thời | Dùng stock config phiên bản đích và chuyển delta có chọn lọc |
| Không drain traffic trước deploy | Request bị ngắt hoặc nhận lỗi | Dùng readiness và load balancer drain |
| Rollback WAR nhưng schema đã phá tương thích | Phiên bản cũ không chạy với database mới | Dùng expand-and-contract và kiểm tra tương thích |
| Dùng Manager mở ra Internet | Tăng nguy cơ bị chiếm quyền deploy | Hạn chế mạng, tài khoản và role tối thiểu |
| Chỉ kiểm tra HTTP 200 | Dependency hoặc nghiệp vụ vẫn lỗi | Smoke test luồng thực tế và business metric |
| Cho Tomcat user ghi toàn bộ `webapps` | Ứng dụng có thể tự sửa artifact | Tách deploy identity và runtime identity, giới hạn quyền |

## 15. Checklist triển khai bất biến

### Trước release

- [ ] WAR được build từ commit xác định và dependency được khóa.
- [ ] Unit/integration/security test đã chạy.
- [ ] Artifact có version và checksum; repository không cho overwrite.
- [ ] Artifact trước đó vẫn còn để rollback.
- [ ] Cấu hình runtime và secret đã externalize.
- [ ] Dữ liệu ghi được nằm ngoài WAR/thư mục ứng dụng.
- [ ] Database migration tương thích với rollout và rollback.
- [ ] Health check, smoke test và tiêu chí dừng rollout đã xác định.

### Khi triển khai

- [ ] Tải đúng artifact theo version/digest.
- [ ] Xác minh checksum trước deploy.
- [ ] Không sửa WAR hoặc thư mục giải nén đang chạy.
- [ ] Kiểm soát `autoDeploy`/`deployOnStartup` theo kế hoạch.
- [ ] Drain traffic trước khi dừng instance.
- [ ] Triển khai theo stop-start, rolling, blue-green, canary hoặc parallel deployment đã chọn.
- [ ] Chỉ đưa instance trở lại traffic sau readiness và smoke test.

### Sau triển khai

- [ ] Version/digest thực tế được ghi nhận.
- [ ] Log, metric và business flow đạt ngưỡng.
- [ ] Không có file artifact bị chỉnh sửa tại runtime.
- [ ] Không có secret trong artifact/log/manifest.
- [ ] Thread, connection pool, session và background job ổn định.
- [ ] Release record có config revision và migration đã áp dụng.
- [ ] Artifact cũ và phương án rollback vẫn sẵn sàng.

## 16. Những điểm cần nhớ

- Immutable deployment nghĩa là mỗi release là một artifact đã định danh; muốn thay đổi ứng dụng thì tạo artifact mới.
- WAR và thư mục Tomcat giải nén từ WAR đều là nội dung phát hành; không chỉnh sửa trực tiếp khi ứng dụng đang chạy.
- `CATALINA_HOME` chứa Tomcat distribution; `CATALINA_BASE` chứa cấu hình và dữ liệu instance; Host `appBase` chứa ứng dụng triển khai.
- Externalize cấu hình theo môi trường, secret, log, file upload, dữ liệu và file tạm.
- Build một lần, kiểm thử rồi promote cùng artifact qua staging và production; không build lại hoặc ghi đè version đã phát hành.
- Kiểm soát `autoDeploy`, `deployOnStartup` và `unpackWARs`; không để Tomcat nhận một WAR đang được chép dở.
- Rolling, blue-green, canary và parallel deployment có yêu cầu khác nhau về traffic, session và database compatibility.
- Dùng expand-and-contract cho database để phiên bản cũ và mới có thể cùng hoạt động trong giai đoạn rollout.
- Rollback bằng artifact cũ đã lưu và cấu hình tương thích; không sửa vài file để cố phục hồi trạng thái cũ.
- Xác minh digest, readiness, smoke test, metric và business flow sau mỗi lần triển khai.

## Tài liệu tham chiếu chính thức

- [Apache Tomcat 11 — Deployment How-To](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Host Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Context Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Parallel Deployment](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html#Parallel_deployment)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
