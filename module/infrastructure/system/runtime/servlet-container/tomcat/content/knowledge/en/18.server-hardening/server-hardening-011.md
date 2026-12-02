# Theo dõi cảnh báo bảo mật và cập nhật đúng nhánh hỗ trợ

Một Apache Tomcat đã được cấu hình an toàn hôm nay chưa chắc còn an toàn sau vài tháng. Lỗ hổng mới có thể được phát hiện trong HTTP Connector, xử lý request, session, JSP, WebSocket, DefaultServlet, quản lý ứng dụng hoặc các thành phần triển khai. Đồng thời, phiên bản Tomcat mà tổ chức đang vận hành có thể đi tới **cuối vòng đời hỗ trợ (End of Life — EOL)**: bản cài vẫn chạy bình thường nhưng không còn nhận bản vá bảo mật mới trong nhánh đó.

Bảo vệ máy chủ vì vậy không chỉ là tắt tài khoản mặc định hay đóng cổng quản trị. Cần có quy trình lặp lại để **nhận cảnh báo → xác định ảnh hưởng thật → chọn bản sửa thuộc nhánh còn hỗ trợ → kiểm thử → triển khai có kiểm soát → xác nhận bản vá đã chạy → tiếp tục giám sát**. Với Tomcat làm servlet container cho ứng dụng web Java, quyết định cập nhật còn phải xét API Servlet/Jakarta, JDK, thư viện, cấu hình `server.xml`, các WAR và hệ thống cân bằng tải.

Mục tiêu của bài này là xây dựng một quy trình có thể vận hành trong production, không phụ thuộc việc một kỹ sư nhớ tự mở trang phát hành mỗi vài tháng. Không có danh sách phiên bản hỗ trợ hoặc CVE cố định nào đúng mãi; phải đối chiếu trạng thái nhánh và bản vá với nguồn chính thức **tại thời điểm xử lý**.

## 1. Ba câu hỏi phải trả lời trước khi vá

Khi thấy tin “Tomcat có CVE”, không nên lập tức tải JAR mới hay restart toàn bộ cụm. Trước tiên cần phân biệt:

1. **Hệ thống đang chạy bản nào, lấy từ đâu, ở node nào?** Ví dụ upstream Apache Tomcat, gói của Linux vendor hoặc image/container do tổ chức tự build. Cùng một chuỗi `9.0.x` không chứng minh hai artifact chứa cùng các bản vá.
2. **CVE có ảnh hưởng tới cách hệ thống sử dụng Tomcat không?** Advisory có thể giới hạn theo nhánh, khoảng phiên bản, module, tùy chọn cấu hình, quyền truy cập hoặc điều kiện khai thác. Cần đọc *affected versions*, *fixed versions* và điều kiện tiên quyết, không chỉ nhìn CVSS.
3. **Nhánh đang chạy còn nhận bản vá không?** Nếu còn, chọn patch release đã sửa lỗi trong chính nhánh tương thích. Nếu nhánh EOL, cần lập kế hoạch chuyển nhánh có hỗ trợ; không coi “bản cuối cùng của nhánh cũ” là giải pháp bảo mật lâu dài.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A[Phát hiện advisory hoặc CVE] --> B[Đối chiếu inventory Tomcat / JDK / artifact]
    B --> C{Phiên bản và điều kiện sử dụng có bị ảnh hưởng?}
    C -->|Không, có bằng chứng| D[Ghi nhận NOT AFFECTED và bằng chứng]
    C -->|Có hoặc chưa rõ| E{Nhánh hiện tại còn được hỗ trợ?}
    E -->|Có| F[Chọn fixed patch release trong nhánh]
    E -->|Không| G[Lập kế hoạch migration sang nhánh được hỗ trợ]
    F --> H[Thử staging, bảo mật và tương thích]
    G --> H
    H --> I{Release gate đạt?}
    I -->|Không| J[Giữ/quarantine candidate, xử lý giảm thiểu tạm thời]
    I -->|Có| K[Rolling / canary rollout có rollback]
    K --> L[Xác minh từng node, cập nhật inventory, tiếp tục theo dõi]
```

Nếu đang có dấu hiệu khai thác thực tế, quy trình có thể chuyển sang ứng cứu sự cố: hạn chế đường khai thác, cô lập thành phần dễ bị tấn công, tăng giám sát và triển khai bản vá nhanh hơn bình thường. Không để yêu cầu kiểm thử hoàn hảo trở thành lý do giữ lỗ hổng nghiêm trọng đang bị khai thác ngoài Internet.

## 2. Nguồn theo dõi bảo mật và thứ tự ưu tiên

### 2.1. Nguồn gốc phải là Apache Tomcat project

Những nguồn cần duy trì trong runbook:

| Nguồn | Mục đích | Cách sử dụng |
|---|---|---|
| [Apache Tomcat Security](https://tomcat.apache.org/security.html) | Advisory chính thức và liên kết security theo nhánh | Đọc phạm vi affected/fixed, điều kiện khai thác và biện pháp khắc phục |
| [Apache Tomcat Which Version](https://tomcat.apache.org/whichversion.html) | Đối chiếu nhánh, Servlet API/Jakarta và yêu cầu Java | Dùng khi chọn nhánh đích hoặc lên kế hoạch nâng cấp lớn |
| [Apache Tomcat Downloads](https://tomcat.apache.org/download-11.cgi) và trang download của đúng nhánh | Nhận release/artifact từ dự án | Chọn link của nhánh **thực sự phù hợp**, kiểm tra chữ ký và checksum |
| Apache Tomcat announce/security mailing lists | Nhận thông báo phát hành và vấn đề bảo mật | Đăng ký hộp thư/nhóm trực và có người chịu trách nhiệm xử lý |
| Changelog/release notes của đúng nhánh | Các sửa lỗi, thay đổi behavior và tương thích | Đọc các release từ bản đang chạy đến bản muốn nâng |

Đường dẫn download ở bảng chỉ là một ví dụ của nhánh 11; không phải khuyến nghị nâng tất cả hệ thống lên 11. Trang nhánh và trạng thái hỗ trợ cần được kiểm tra trực tiếp mỗi lần lập kế hoạch. Trang advisory chính thức là nguồn quyết định đối với các phạm vi ảnh hưởng được dự án công bố.

### 2.2. Nguồn bổ trợ

- **NVD và bản ghi CVE:** dùng để liên kết định danh, tham khảo mô tả/các đường dẫn kỹ thuật; dữ liệu có thể được cập nhật chậm hơn thông báo của vendor.
- **CISA Known Exploited Vulnerabilities (KEV)** hoặc nguồn tình báo khai thác đáng tin cậy: đánh giá liệu lỗ hổng đã bị khai thác thực tế và mức khẩn cấp. Không giả định mọi CVE có điểm CVSS cao đều đang được khai thác.
- **OS/distribution vendor advisories:** quan trọng nếu Tomcat đến từ gói đã được vendor backport patch. Chuỗi phiên bản có thể không tăng theo cách upstream, vì thế cần đối chiếu advisory và package build ID của vendor.
- **SCA/SBOM và container image scanner:** giúp phát hiện artifact có thành phần bị cảnh báo, nhưng kết quả cần xác minh; scanner có thể không hiểu backport hoặc packaging tùy biến.
- **Internal SOC/SIEM, WAF, IDS, access log và application metrics:** cung cấp dấu hiệu khai thác, request bất thường và tình trạng hiệu quả của biện pháp giảm thiểu.

Quy tắc thực dụng: một nguồn thứ ba phát hiện CVE là tín hiệu **bắt đầu điều tra**, không thay thế bước đọc advisory gốc và xác nhận artifact runtime. Nếu không tìm được thông tin rõ ràng, đánh dấu là *đang điều tra* thay vì khẳng định vô can.

### 2.3. Theo dõi có người phụ trách, không phải chỉ đăng ký email

Luồng vận hành tối thiểu:

1. Nhận thông báo phát hành/advisory vào kênh được giám sát.
2. Phân loại theo thành phần/nhánh; tự động nối tới inventory Tomcat của tổ chức.
3. Tạo ticket có owner, mức ưu tiên, hạn xử lý và liên kết đến nguồn chính thức.
4. Nhóm chịu trách nhiệm xác minh affected/fixed versions, exposure và cách giảm thiểu.
5. Khi thay đổi code/runtime, liên kết ticket với deployment ID, artifact checksum và kết quả kiểm thử.
6. Đóng ticket chỉ sau khi **mọi instance liên quan** đã được cập nhật hoặc có bằng chứng rõ ràng không bị ảnh hưởng.

Một dashboard “không có cảnh báo” có thể chỉ phản ánh feed đã ngừng đồng bộ. Hãy giám sát cả **thời điểm cập nhật gần nhất của feed và inventory**. Nếu dữ liệu đầu vào quá cũ, hệ thống phải báo lỗi quan sát chứ không tự chuyển sang trạng thái an toàn.

## 3. Lập inventory đúng phiên bản đang chạy

Inventory là điều kiện tiên quyết cho patch management. Một bản ghi nên có:

| Trường | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| Service / môi trường | `orders-prod` | Xác định chủ sở hữu, độ quan trọng và SLO |
| Host / instance / pod | `tomcat-03` | Tránh bỏ sót node trong rolling update |
| Tomcat product/version | `Apache Tomcat 10.1.x` | Đối chiếu affected/fixed branch (không thay bằng `x` trong inventory thật) |
| Nguồn artifact | Official binary / OS vendor / container image | Biết ai chịu trách nhiệm backport và cập nhật |
| SHA-512 hoặc digest image | Digest của artifact thực tế | Đảm bảo node chạy đúng build đã được phê duyệt |
| Java runtime | Vendor, major version, patch version | Kiểm tra tương thích và JDK CVE riêng |
| `CATALINA_HOME`, `CATALINA_BASE` | Hai đường dẫn cụ thể của process | Phân biệt binary engine và cấu hình/data theo instance |
| Connector exposure | HTTP 8080 nội bộ, HTTPS 8443, AJP nếu có | Đối chiếu điều kiện CVE và đường tấn công |
| Ứng dụng/WAR | `orders.war`, build ID | Ràng buộc runtime với Servlet/Jakarta/framework |
| LB/Ingress/Proxy | Tên listener và backend pool | Xác định nơi thực hiện TLS/HTTP parsing/route |
| Owner, change window và rollback | Nhóm trực / runbook | Có người quyết định và có cách khôi phục |

### 3.1. Xác nhận bản Tomcat bằng công cụ của chính instance

Trên Windows hoặc Linux, script `version` của Tomcat có thể hiển thị version, build và JVM:

```bash
# Chạy trong môi trường của đúng Tomcat installation/instance.
"$CATALINA_HOME/bin/version.sh"

# Nếu Tomcat cài dưới Windows, dùng script tương ứng:
# %CATALINA_HOME%\bin\version.bat
```

Kết quả của script chỉ xác nhận **bản cài được gọi**. Nó không chứng minh Windows Service, systemd unit hay container đang chạy cũng dùng binary đó. Cần đối chiếu process arguments, service definition, image digest hoặc deployment metadata của tiến trình thực tế.

Ví dụ trên Linux, sau khi xác định PID được phép kiểm tra:

```bash
# Thay PID thật; lệnh jcmd có thể yêu cầu quyền của user chạy Tomcat.
jcmd 24680 VM.version
jcmd 24680 VM.command_line
```

`jcmd VM.version` cho biết thông tin **JVM**, không trực tiếp cho biết Tomcat version. Dùng nó để đối chiếu Java runtime và command line, sau đó kiểm tra bản Tomcat đang được process sử dụng. Tránh dump toàn bộ environment/system properties lên ticket vì có thể chứa credential.

Với container, lưu image digest đã deploy và cách image được build. Một tag như `stable` hoặc `latest` có thể trỏ đến nội dung khác vào thời điểm sau; tag **không đủ** làm bằng chứng bản vá.

### 3.2. Kiểm tra `CATALINA_HOME` khác `CATALINA_BASE`

Tomcat cho phép một bộ binary tại `CATALINA_HOME` dùng chung cho nhiều base instance chứa cấu hình và ứng dụng. Một lần nâng cấp binary ở `CATALINA_HOME` có thể tác động nhiều instance; ngược lại, sửa `server.xml` ở một `CATALINA_BASE` không cập nhật hết các instance khác.

Đừng cố suy đoán topology từ tên thư mục. Phải xác định binary, JVM process, `conf`, `lib`, `webapps`, `logs` và external resource sets của đúng instance. Điều này đặc biệt quan trọng khi ứng dụng có JAR riêng ở `$CATALINA_BASE/lib` hoặc dùng Docker image layering.

## 4. Nhánh phát hành, patch version và EOL

Tomcat có nhiều **nhánh phát hành**. Một nhánh thường giữ nguyên mức Servlet/Jakarta API và dòng tính năng chủ đạo, còn các bản vá sửa lỗi và bảo mật được phát hành theo nhịp riêng. Ví dụ để hiểu sự khác nhau giữa các thế hệ:

| Dòng tham chiếu | API chính | Điều cần kiểm tra khi chọn |
|---|---|---|
| Tomcat 9.0.x | Servlet 4.0, namespace `javax.servlet.*` | Trạng thái hỗ trợ tại thời điểm triển khai, Java runtime và dependency `javax` |
| Tomcat 10.1.x | Jakarta Servlet 6.0, namespace `jakarta.servlet.*` | Java runtime tối thiểu, migration Java EE → Jakarta và JSP/EL/WebSocket libraries |
| Tomcat 11.0.x | Jakarta Servlet 6.1, namespace `jakarta.servlet.*` | Yêu cầu Java mới hơn, khác biệt Servlet API và framework tương thích |

Các dòng trên là **ví dụ nhận diện nhánh**, không khẳng định nhánh nào còn được hỗ trợ vào ngày đọc tài liệu. **Tình trạng hỗ trợ/EOL phải đối chiếu bảng chính thức của Apache Tomcat** và quy định hỗ trợ của vendor nếu sử dụng distro. Những nhánh đã hết vòng đời không nên được duy trì chỉ vì ứng dụng vẫn hoạt động.

### 4.1. Patch release trong nhánh so với chuyển major branch

Hai thay đổi không tương đương:

- **Cập nhật patch release trong cùng nhánh:** thường là hướng ưu tiên cho CVE khi có bản sửa được dự án cung cấp; vẫn phải kiểm tra changelog và regression, không giả định hoàn toàn không có thay đổi hành vi.
- **Chuyển major/minor branch có khác biệt API:** có thể yêu cầu thay `javax.*` thành `jakarta.*`, cập nhật Servlet/JSP dependencies, nâng JDK, sửa Filter, listener, security và configuration. Đây là dự án migration riêng, không chỉ thay `catalina.jar`.

Nếu advisory ghi một CVE được sửa ở một số release thuộc **nhiều nhánh**, hãy chọn bản vá tương ứng với nhánh đang dùng mà **vẫn còn hỗ trợ**. Nếu nhánh của hệ thống không có fixed release vì đã EOL, cần lập kế hoạch migration hoặc lựa chọn bản vá vendor có chứng cứ và cam kết hỗ trợ rõ ràng.

### 4.2. `10.1.x` không phải phiên bản đủ để đóng ticket

Trong một ticket bảo mật, ghi đầy đủ version, build ID, artifact hash và nguồn gói. Chuỗi `10.1.x` chỉ giúp thảo luận về họ phiên bản; muốn xác nhận đã sửa CVE phải biết **release cụ thể** thỏa điều kiện fixed version của advisory.

## 5. Đọc advisory đúng cách

Giả sử một advisory **giả định** ghi:

```text
Example only (NOT a real CVE):
Affected: branch X, versions X.a through X.b
Fixed in: branch X release X.c
Conditions: feature F enabled + access to endpoint E
Impact: security consequence described by upstream
```

Không thay các placeholder bằng số đoán từ trí nhớ. Cần điền dữ liệu thật từ advisory chính thức khi điều tra một lỗ hổng cụ thể. Tạo bảng đánh giá theo từng ứng dụng:

| Câu hỏi | Bằng chứng cần thu thập |
|---|---|
| Component nào bị lỗi? | Tên phần mềm, module và đường dẫn xử lý liên quan trong advisory |
| Bản nào bị ảnh hưởng? | Khoảng affected/fixed của **đúng nhánh**, vendor backport nếu có |
| Hệ thống có bật tính năng liên quan? | Cấu hình Connector/Valve/Servlet, network route, feature flags |
| Tác nhân cần quyền gì? | Anonymous/authenticated, network reachability, role, cấu hình đặc biệt |
| Điều kiện khai thác có xảy ra thật không? | Topology, application workflow, payload class, proxy normalization |
| Độ nghiêm trọng đối với hệ thống? | CIA impact, Internet exposure, sensitive data, exploit status và business criticality |
| Có fixed release nào? | Link advisory và verified artifact version/hash |
| Có mitigation tạm thời không? | Biện pháp được xác minh trong môi trường, phạm vi và giới hạn bảo vệ |

**Đừng coi `not affected` chỉ vì “không thấy lỗi trong log”.** Một CVE có thể ảnh hưởng nhưng chưa bị khai thác, hoặc logging chưa đủ. Ngược lại, scanner báo package name giống upstream không đủ để khẳng định có lỗ hổng nếu vendor đã backport patch vào một build có version string cũ. Khi đánh giá không bị ảnh hưởng, ghi nhận bằng chứng cấu hình, phiên bản/build và lý do cụ thể.

### 5.1. Phân biệt CVSS với mức ưu tiên xử lý thực tế

CVSS mô tả đặc điểm kỹ thuật của lỗ hổng; thứ tự xử lý phụ thuộc thêm vào **exposure và khả năng bị khai thác trong môi trường**. Ví dụ một lỗi cần kích hoạt chức năng không sử dụng có phạm vi khác với lỗi trong public HTTP endpoint thường xuyên tiếp nhận request ngoài Internet.

Vẫn cần theo dõi những lỗ hổng chưa có exploit công khai, vì trạng thái có thể thay đổi. Với lỗ hổng đã bị khai thác ngoài thực tế hoặc có khả năng dẫn tới chiếm quyền, hãy kích hoạt incident response, không chờ lịch patch định kỳ.

### 5.2. Phân biệt cấu hình giảm thiểu và bản vá

Advisory đôi khi mô tả cách vô hiệu một tính năng hoặc thay cấu hình để giảm khả năng khai thác. Đây là **mitigation**, không nhất thiết sửa tận gốc. Ví dụ đóng một Connector không dùng hoặc chặn một endpoint quản trị có thể giảm exposure, nhưng binary vẫn chứa mã dễ bị lỗi ở những đường dùng khác.

Với mỗi mitigation phải ghi: ai phê duyệt, phạm vi, điều kiện hiệu lực, cách kiểm tra, hạn thay bằng patch, và nguy cơ ảnh hưởng nghiệp vụ. Không cho rằng WAF rule luôn chặn đúng mọi biến thể payload, nhất là khi proxy và Tomcat có quy tắc decode/normalize URL khác nhau.

## 6. Các bề mặt tấn công cần đối chiếu với CVE

Tomcat chạy nhiều thành phần với cấu hình khác nhau giữa các hệ thống. Khi đọc advisory, kiểm tra các bề mặt liên quan:

| Bề mặt | Ví dụ điều kiện cần kiểm tra | Tác động vận hành |
|---|---|---|
| HTTP/HTTPS Connector | HTTP parsing, HTTP/2, TLS, request limits, proxy headers | Internet-facing ingress, DoS hoặc request ambiguity |
| AJP Connector | Có bật không, có reachable từ mạng không, secret/auth config | Không để AJP mở tùy ý ra Internet |
| DefaultServlet | `readonly`, listings, static resource mapping, partial PUT nếu bật | Các request tới tài nguyên tĩnh và file upload |
| JSP/Jasper | JSP compilation, TLD/resource parsing | WAR/JSP không tin cậy hoặc configuration liên quan |
| Session & authentication | Session ID, FORM, SSO Valve, Realm, cookies | Truy cập trái phép, session confusion, auth bypass |
| Manager/Host Manager | Endpoint có được cài không, role và IP/network restrictions | Nguy cơ deploy WAR hoặc thao tác host từ xa |
| WebSocket | Upgrade, framing, request handling và resource limits | Lưu lượng kết nối dài hoặc dữ liệu khó dự đoán |
| Deployment & classloading | WAR upload, symlink/resource sets, classpath/JAR | Xử lý nội dung triển khai, file system boundary |
| Logging/monitoring | Request log, JMX/RMI, admin interfaces | Lộ cấu hình, credential, debug data |

Không bật AJP, Manager hoặc Host Manager chỉ để “dễ vận hành” khi không cần. Nếu dùng, giới hạn network và quyền bằng nhiều lớp. Cảnh báo bảo mật có điều kiện cấu hình cụ thể phải được kiểm tra đối với **cấu hình đang chạy**, chứ không phải chỉ đối với `conf/server.xml` trong source repository.

## 7. Cập nhật đúng artifact: kiểm tra nguồn và tính toàn vẹn

Tải binary từ nguồn không được xác minh có thể nguy hiểm hơn lỗ hổng định vá. Runbook nên ưu tiên artifact do dự án Apache Tomcat hoặc vendor được tổ chức tin cậy phát hành, với quy trình xác thực nguồn và tính toàn vẹn.

### 7.1. Không chỉ tin một đường link download

Khi tải bản phân phối Apache Tomcat:

1. Chọn **nhánh** và **release cụ thể** đã được xác định từ advisory.
2. Lấy artifact và file chữ ký/checksum từ kênh chính thức thích hợp.
3. Xác minh SHA-512 (nếu được dự án cung cấp) để phát hiện file bị lỗi/thay đổi.
4. Xác minh chữ ký PGP nếu có, với public key/fingerprint được xác nhận qua kênh đáng tin cậy độc lập; tải `KEYS` từ cùng nơi tải artifact không tự tạo được trust.
5. Ghi artifact hash vào release record/SBOM và đảm bảo cùng hash xuất hiện trên mọi node theo kế hoạch.

Ví dụ kiểm tra file được tải trên Linux và Windows:

```bash
# Đối chiếu digest này với SHA-512 chính thức được lấy độc lập.
sha512sum apache-tomcat-VERSION.tar.gz
```

```powershell
# PowerShell: in SHA-512 để đối chiếu với checksum đã xác minh.
Get-FileHash -LiteralPath .\apache-tomcat-VERSION.zip -Algorithm SHA512
```

Nếu checksum không khớp, **không cài artifact**. Nếu không xác minh được chữ ký/nguồn hoặc vendor build, ghi rõ blocker; đừng bỏ bước xác thực chỉ vì lịch deploy gấp.

### 7.2. Upstream binary và gói của hệ điều hành

Một số distro/vendor áp dụng security patch bằng **backport** vào package version riêng. Khi đó scanner có thể thấy upstream version thấp nhưng vendor package đã sửa; hoặc ngược lại, một image tự build dùng phiên bản cũ chưa được vá dù OS host đã cập nhật.

Nếu dùng distro package, hãy xác minh bằng **vendor advisory, package release/build ID và trạng thái repository**; nếu dùng upstream Tomcat, đối chiếu số release và chữ ký của ASF. Không trộn các thành phần binary từ hai nguồn cập nhật khác nhau nếu không có quy trình được kiểm chứng.

### 7.3. Tránh “vá bằng cách copy một JAR”

Tomcat gồm các JAR, scripts, native integration và cấu hình có thể thay đổi theo version. Chỉ copy `catalina.jar` hoặc một JAR bị scanner nêu tên vào bản cài cũ có nguy cơ tạo **runtime hỗn hợp** chưa được kiểm thử. Đường nâng cấp thông thường nên dựa vào một bản phân phối/package/image toàn vẹn, cộng với cấu hình của instance được quản lý và kiểm thử riêng.

Ngoại lệ chỉ nên thực hiện nếu có hướng dẫn chính thức hoặc cam kết vendor cụ thể, cùng bằng chứng kiểm tra tương thích và rollback; không tự đặt ra hotfix không kiểm soát trong production.

## 8. Kế hoạch nâng cấp giữa các nhánh có hỗ trợ

Nếu đang ở nhánh hỗ trợ và bản vá cùng nhánh đã có, quy trình có thể ít thay đổi ứng dụng hơn. Nếu cần chuyển nhánh, kiểm tra đủ các lớp sau:

### 8.1. Compatibility matrix

| Lớp | Câu hỏi khi chuyển nhánh |
|---|---|
| Java runtime | JDK major/minor có đáp ứng yêu cầu của Tomcat đích và chính sách Java security patches không? |
| Servlet API | WAR dùng `javax.servlet` hay `jakarta.servlet`? Framework/Filter/Listener/JSP tương thích chưa? |
| JSP, EL, WebSocket | Dependency compile/runtime và TLD/taglibs có phù hợp với specification mới không? |
| Connector & TLS | `server.xml`, ciphers, HTTP/2, AJP, proxy attributes còn hợp lệ không? |
| Auth & Realm | FORM/SSO/JNDI Realm, role mappings và user store hoạt động như cũ không? |
| Session | Session serialization/replication, session affinity và failover có an toàn giữa hai version không? |
| JDBC/JNDI | Driver có trong đúng Common/webapp classloader và phiên bản JDK tương thích không? |
| Logging/JMX | JULI config, log patterns, JMX names và monitoring exporters có bị đổi không? |
| Native/OS | APR/OpenSSL integration (nếu có), OS libraries, architecture và service scripts còn phù hợp không? |
| WAR & libraries | Framework, Jakarta dependencies, native libraries và security filters đã được nâng theo không? |

Đặc biệt khi đi từ Tomcat 9 tới Tomcat 10+, việc đổi namespace `javax.servlet.*` sang `jakarta.servlet.*` có thể cần chỉnh mã nguồn và thư viện. Không giải quyết bằng cách thêm cả hai Servlet API JAR vào WAR rồi coi như đã hỗ trợ; container cung cấp API của nó và framework phải tương thích đúng namespace.

### 8.2. Đọc migration guide và changelog

Trước mỗi upgrade, đọc migration guide phù hợp với **cặp phiên bản nguồn → đích**, và các changelog trong phạm vi thay đổi. Ghi lại thay đổi mặc định ở Connector, request parsing, cookies, TLS, logging, security constraints và config parameters nếu có. Các điểm thay đổi hành vi bảo mật đôi khi khiến URL hoặc client cũ không còn hoạt động; cần sửa client hoặc cấu hình hợp lệ, không tắt kiểm soát một cách tùy tiện.

### 8.3. Hệ thống nhiều ứng dụng dùng chung Tomcat

Một `CATALINA_HOME` hoặc một JVM có thể chứa nhiều WAR. Một bản nâng cấp phục vụ CVE của một ứng dụng có thể ảnh hưởng **toàn bộ WAR** trong instance. Khi chọn nhánh đích, phải kiểm thử mọi ứng dụng trong cùng container hoặc tách chúng ra các instance khác nhau để tránh chặn lịch nâng cấp bảo mật của nhau.

## 9. Chuẩn bị môi trường staging và rollback

Phân tách các thành phần cần versioning:

```text
release-record/
  tomcat-distribution: version + verified digest
  java-runtime: vendor + version + image digest
  server-config: immutable config revision
  application-wars: build IDs + checksums
  external-libraries: manifest / SBOM
  database-migrations: applied versions
  proxy-lb-configuration: revision
  feature-flags: recorded state
```

Trên một máy dùng `CATALINA_HOME`/`CATALINA_BASE` tách biệt, không nên ghi đè trực tiếp bản binary đang chạy mà không có đường quay lại. Có thể triển khai một Tomcat distribution mới trong thư mục/image versioned và dùng cấu hình `CATALINA_BASE` được kiểm soát; nhưng **không copy đè toàn bộ `conf` mặc định từ nhánh mới lên cấu hình cũ** hoặc dùng lại cấu hình cũ mà bỏ qua thay đổi schema. Hãy so sánh, migration và review trước khi kích hoạt.

Trong staging cần có:

- Cùng nhánh JDK, Connector, TLS termination và network topology tương ứng production.
- Các WAR và external libs cùng version theo release candidate.
- Data/test fixtures phù hợp, tránh dùng credential production không cần thiết.
- Kịch bản request bình thường, request biên, xác thực/phân quyền, upload, JSP, session và WebSocket nếu có.
- Kiểm thử rollback từ binary mới về binary cũ **khi database schema và session state còn tương thích**.
- Kiểm tra resource usage, startup duration, readiness, access log, errors và JVM GC/threads.

Đối với sự cố nghiêm trọng, staging không cần mô phỏng mọi traffic trước khi triển khai mitigation; nhưng các kiểm thử tối thiểu để tránh mất toàn bộ dịch vụ vẫn cần thực hiện theo mức rủi ro.

## 10. Rolling update và release gates

Khi có nhiều Tomcat node sau load balancer, tránh thay tất cả cùng lúc. Quy trình tiêu biểu:

```mermaid
flowchart TD
    A[Advisory xác nhận và fixed artifact đã verify] --> B[Build staging image / distribution]
    B --> C[Security + compatibility tests]
    C --> D{Gates đạt?}
    D -->|Không| E[Giữ bản ổn định, sửa candidate hoặc mitigation]
    D -->|Có| F[Drain một backend khỏi LB]
    F --> G[Deploy runtime mới + config + WAR đúng revision]
    G --> H[Startup / readiness / smoke tests]
    H --> I{Node healthy và đã có fixed version?}
    I -->|Không| J[Rollback node hoặc giữ cách ly]
    I -->|Có| K[Đưa node vào pool / canary traffic]
    K --> L[Theo dõi error rate, latency và security signals]
    L --> M{Release gate đạt?}
    M -->|Không| J
    M -->|Có| N[Tiếp tục node khác; xác minh toàn cụm]
```

Một release gate hợp lý thường gồm:

1. **Runtime correctness:** process dùng đúng Tomcat build và JDK đã được phê duyệt; không có binary lẫn version.
2. **Availability:** readiness, health check và smoke test quan trọng đạt; không có restart loop.
3. **Security:** cấu hình liên quan CVE không quay lại trạng thái nguy hiểm; fixed version/patch bằng chứng rõ ràng.
4. **Performance:** p95/p99, 5xx, timeout, busy threads và DB pool không vượt baseline ngoài ngưỡng đã định.
5. **Routing:** node mới nhận traffic theo tỷ lệ mong muốn; các node cũ được drain và kiểm tra.
6. **Observability:** log, JMX, traces và security alerting tiếp tục hoạt động sau upgrade.

### 10.1. Draining không chỉ là ngừng TCP accept

Ứng dụng có thể có HTTP keep-alive, HTTP/2 streams, async Servlet, SSE, WebSocket và session trong RAM. Load balancer cần ngừng gửi request mới rồi chờ request hiện tại kết thúc trong drain window được phê duyệt. Nếu phải force stop, cần có cơ chế reconnect, retry và idempotency cho các thao tác có side effect.

### 10.2. Phân biệt rollback code với rollback dữ liệu

Binary Tomcat cũ có thể được triển khai lại nếu còn an toàn và tương thích với dữ liệu hiện tại; nhưng schema DB đã migration phá hủy, session object đã đổi format hoặc message đã phát sinh ở version mới có thể không tương thích. Đối với branch migration, dùng expand-and-contract hoặc backward-compatible data changes để cửa sổ rollback còn khả thi.

**Đừng rollback về một bản Tomcat đã biết có lỗ hổng đang bị khai thác ngoài Internet như chiến lược dài hạn.** Nếu patch gây sự cố, ưu tiên cách ly, giảm thiểu có xác minh, bản sửa/hotfix được vendor hỗ trợ hoặc chuyển traffic sang môi trường còn an toàn; mọi phục hồi về bản cũ phải có quyết định rủi ro rõ ràng và thời hạn xử lý.

## 11. Kiểm chứng hậu triển khai: đúng bản vá và đúng phạm vi

Một triển khai có thể báo thành công trong CI/CD nhưng vẫn thiếu một node hoặc chạy nhầm binary. Chỉ đóng ticket sau khi xác minh thực tế:

| Cần chứng minh | Cách kiểm chứng |
|---|---|
| Artifact release là bản được phê duyệt | So sánh version/build ID/hash image hoặc distribution |
| **Process đang chạy** dùng runtime mới | Đối chiếu process, service definition, container digest và Tomcat version thực tế |
| Mọi backend đã được nâng | Inventory theo node/zone, không chỉ theo LB hostname chung |
| Connector và bảo mật hoạt động | HTTP/HTTPS, TLS/SNI, AJP (nếu dùng), headers, authentication/authorization |
| Ứng dụng vẫn hoạt động | Smoke tests, session/login/logout, JSP, static assets, upload/long-running requests |
| Không có regression đáng kể | Error rate, latency, memory/GC, threads, DB pool, access log |
| CVE được xử lý | Fixed release theo advisory hoặc vendor backport có bằng chứng, mitigation còn hiệu lực nếu được dùng |
| Giám sát vẫn hoạt động | Security alerts, CVE feed, logs, SIEM/SCA và người chịu trách nhiệm |

Trong môi trường container orchestrator, số replicas `Ready` không chứng minh image digest của từng pod giống bản release được phê duyệt. Cần truy xuất running image ID/digest hoặc deployment metadata tương ứng. Nếu có node offline trong đợt deploy, phải cập nhật inventory để nó không được đưa lại vào pool trước khi vá.

### 11.1. Đối chiếu theo yêu cầu bảo mật

Nếu scanner tiếp tục báo CVE sau upgrade:

- Xem scanner đã scan **image/artifact đang chạy** hay bản cache cũ.
- Xem CVE thuộc Tomcat runtime, JDK, WAR dependency hay OS package.
- Đối chiếu fixed version và vendor backport; đừng tự whitelist CVE không có bằng chứng.
- Kiểm tra có thư viện Tomcat/JAR cũ còn bị copy vào classpath hay package layer không.
- Nếu scanner báo đúng, mở ticket bổ sung và không đánh dấu đã hoàn tất.

## 12. Xử lý khẩn cấp khi CVE có dấu hiệu bị khai thác

Khi một advisory cho biết khả năng khai thác từ xa và môi trường có exposure phù hợp, nhóm vận hành cần cân nhắc quy trình ứng cứu sự cố, thay vì chỉ chờ change window định kỳ.

1. **Xác nhận và bảo toàn bằng chứng:** ghi lại advisory, thời điểm phát hiện, inventory, LB/proxy access logs, JMX/host telemetry và những tín hiệu bất thường; hạn chế việc xóa log bằng thao tác restart không cần thiết.
2. **Khoanh vùng ảnh hưởng:** liệt kê internet-facing endpoint, Connector/feature liên quan, tài khoản/role và dữ liệu nhạy cảm.
3. **Giảm thiểu trong khi chờ patch:** vô hiệu đường khai thác nếu advisory xác nhận có thể, chặn truy cập mạng không cần thiết, giảm exposure và giám sát; đánh giá tác động nghiệp vụ.
4. **Kiểm tra xâm nhập:** không chỉ hỏi “đã vá chưa”; cần điều tra dấu hiệu truy cập bất thường hoặc thay đổi trái phép nếu tình huống gợi ý đã bị khai thác.
5. **Thay artifact từ nguồn tin cậy:** nếu có nguy cơ compromise host/process, chỉ in-place upgrade có thể không đủ; cần có kế hoạch khôi phục từ image sạch và luân chuyển credential phù hợp.
6. **Xác minh toàn diện:** security smoke tests, fixed version, routing, logs, SIEM, credentials và chính sách giám sát.
7. **Hậu kiểm:** ghi lại thời gian phơi lộ, nguyên nhân chậm cập nhật, biện pháp phòng ngừa và owner hành động.

**Không công khai PoC hoặc thông tin khai thác nhạy cảm của một lỗ hổng chưa có bản vá** trong ticket rộng quyền. Dùng kênh disclosure và incident response có kiểm soát. Khi cần thông báo cho khách hàng/cơ quan có thẩm quyền, làm theo quy định hợp đồng và pháp luật áp dụng.

## 13. Automation và chính sách cập nhật định kỳ

Một quy trình thực dụng có thể chạy theo nhịp:

| Nhịp | Công việc | Kết quả phải có |
|---|---|---|
| Liên tục hoặc mỗi ngày | Nhận upstream/vendor security advisories và exploit alerts | Ticket cho alert liên quan, không bỏ sót feed failure |
| Hàng tuần | Đối chiếu CVE với inventory runtime, dependencies và image | Danh sách hệ thống bị ảnh hưởng, owner và ETA |
| Mỗi kỳ phát hành/maintenance | Kiểm tra patch release của nhánh đang dùng, đánh giá changelog | Release candidate đã ký/verify và kế hoạch kiểm thử |
| Hàng tháng hoặc theo chính sách | Kiểm tra drift version/config, nâng các patch đã được duyệt | Không để node/instance chạy bản cũ bị bỏ sót |
| Hàng quý hoặc theo chu kỳ phù hợp | Rà lại trạng thái support/EOL, branch migration, quy trình rollback | Kế hoạch chuyển nhánh trước EOL và kiểm thử lại runbook |

Đây là **nhịp gợi ý**, không phải SLA cố định. Với lỗ hổng đang bị khai thác, cần hành động theo mức khẩn cấp phù hợp. Bảng KPI có thể theo dõi thời gian từ khi advisory công bố đến khi triage, thời gian deploy fixed artifact và tỷ lệ fleet còn unsupported.

### 13.1. Không tự động triển khai chỉ vì có release mới

Automation có thể tải alert, tạo ticket, kiểm tra signature/checksum, build image và chạy test. Nhưng việc tự động nâng Tomcat trên production không có release gate, monitoring, canary hoặc rollback có thể làm gián đoạn dịch vụ. Với tổ chức đã có progressive delivery và kiểm soát tốt, mức tự động hóa có thể cao hơn; quyết định vẫn phải dựa trên risk policy.

### 13.2. Không để legacy trở thành trạng thái mặc định

Khi một nhánh gần EOL, phải mở migration roadmap trước hạn: inventory ứng dụng còn phụ thuộc `javax`/`jakarta`, nâng framework, JDK, kiểm thử classloading/JNDI, session replication và thay cấu hình. Nếu chờ đến khi có CVE khẩn cấp mới bắt đầu migration, tổ chức sẽ bị buộc phải lựa chọn giữa gián đoạn hệ thống và giữ phiên bản thiếu bản vá.

## 14. Tình huống minh họa: một cụm Tomcat ba node

Giả sử dịch vụ `orders-prod` có ba backend Tomcat `node-a`, `node-b`, `node-c` sau reverse proxy. Một advisory chính thức cho biết nhánh/version cụ thể của hệ thống nằm trong affected range và có fixed patch release cùng nhánh còn hỗ trợ. Không cần gán một CVE hoặc version cụ thể để hiểu quy trình:

1. Inventory xác nhận **cả ba node** dùng đúng bản Tomcat bị ảnh hưởng; `node-b` có thêm custom Connector config cần đánh giá.
2. Đọc advisory, xác nhận điều kiện khai thác phù hợp với network exposure hiện tại; phân loại ưu tiên xử lý.
3. Tải fixed release theo đúng nhánh, xác minh chữ ký/checksum và lưu image digest/binary hash.
4. Build image mới kèm WAR/config đã biết hoạt động; chạy thử Servlet routes, TLS, authentication, HTTP/2 nếu bật và data source.
5. Drain `node-a`, triển khai runtime mới, kiểm tra process version, readiness, smoke test và request error rate.
6. Đưa `node-a` vào pool với tỷ lệ traffic nhỏ, quan sát đủ request/latency và log.
7. Nếu release gate đạt, lặp với `node-b` rồi `node-c`, đồng thời xác nhận các cấu hình đặc thù vẫn an toàn.
8. Sau rollout, truy xuất phiên bản/digest của **từng node** và lưu bằng chứng fixed release vào ticket.
9. Ghi nhận mọi exception, ví dụ node đang offline không được đưa lại vào LB cho đến khi đã cập nhật.

Nếu nhánh hiện tại đã EOL và không còn fixed release chính thức, kế hoạch phải chuyển sang nhánh có hỗ trợ hoặc lựa chọn vendor support/backport có chứng cứ. Không thể đóng ticket bằng cách ghi “đã cập nhật lên bản mới nhất của nhánh EOL” khi lỗ hổng vẫn chưa được sửa.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ xem trang CVE aggregator, không đọc advisory gốc | Hiểu sai affected/fixed range hoặc điều kiện khai thác | Đọc nguồn upstream/vendor có trách nhiệm với artifact |
| Dùng string `latest` làm bằng chứng | Không biết binary thực tế có fixed patch chưa | Pin version/digest, xác minh từng runtime |
| Update một node rồi cho rằng toàn cụm đã an toàn | Node cũ vẫn nhận request hoặc trở lại sau restart | Inventory/release gate theo từng node/zone |
| Tăng version Tomcat nhưng bỏ qua JDK và WAR dependencies | Vẫn còn lỗ hổng ngoài Tomcat hoặc runtime không tương thích | Duy trì SBOM và lifecycle cho toàn bộ stack |
| Copy lẻ JAR vào bản cài cũ | Classpath trộn version, lỗi khó tái hiện | Upgrade bằng distribution/package/image toàn vẹn |
| Giữ nhánh EOL vì ứng dụng vẫn chạy | Không còn fixed release cho CVE mới | Lập migration plan trước EOL |
| Rollback vô thời hạn về bản có CVE đang khai thác | Khôi phục tính sẵn sàng nhưng tiếp tục phơi lộ | Mitigation/cô lập, fix tương thích hoặc vendor-supported patch |
| Tắt security control để qua regression test | Mở lại đường tấn công | Sửa ứng dụng hoặc config tương thích trong phạm vi được phê duyệt |
| Chỉ đánh giá CVSS, không xem exposure | Ưu tiên xử lý không phù hợp | Kết hợp threat model, KEV và business impact |
| Dựa vào scanner rồi auto-whitelist cảnh báo | Bỏ sót CVE thật | Cần evidence từ official/vendor advisory và build ID |
| Không lưu kết quả regression/rollback | Khó chứng minh đã vá hoặc phục hồi | Ghi release record, artifact hash, test và monitoring |

## 16. Checklist cho người vận hành

### Trước khi quyết định cập nhật

- [ ] Đã nhận alert từ upstream/vendor, biết CVE/advisory nào cần đánh giá.
- [ ] Đã xác nhận Tomcat version và artifact **đang chạy** tại từng instance.
- [ ] Đã kiểm tra affected/fixed version của **đúng nhánh**, kể cả vendor backport.
- [ ] Đã đọc điều kiện khai thác, bề mặt expose, mức ưu tiên và bằng chứng.
- [ ] Đã xác nhận nhánh còn hỗ trợ; nếu EOL, có migration/alternate supported plan.
- [ ] Đã ghi owner, hạn xử lý và phương án giảm thiểu tạm thời khi cần.

### Trước và trong rollout

- [ ] Artifact download từ nguồn tin cậy, signature/checksum được xác minh.
- [ ] Đã đọc migration guide/changelog và kiểm tra Servlet/Jakarta/JDK compatibility.
- [ ] Config, WAR, JNDI, Connector, Realm, TLS và logging được kiểm tra ở staging.
- [ ] Có deployment version/digest và rollback plan được thử trong điều kiện phù hợp.
- [ ] Không deploy đồng thời toàn cụm khi cần đảm bảo availability.
- [ ] Node mới có readiness, smoke test, security checks và latency/error gates.
- [ ] Có theo dõi request dài, WebSocket, session và dependency pooling khi drain.

### Sau rollout

- [ ] Tất cả nodes/images thực sự dùng fixed version hoặc vendor patch đã xác minh.
- [ ] Không còn instance offline có nguy cơ quay lại pool với binary cũ.
- [ ] Error rate, latency, auth, session, HTTP/HTTPS và business metrics đạt yêu cầu.
- [ ] Scanner/SIEM được đối chiếu lại; false positive có bằng chứng, true positive vẫn mở ticket.
- [ ] Đã lưu build ID, checksum, changelog, kết quả kiểm thử, người phê duyệt và thời điểm.
- [ ] Lịch theo dõi advisory và kiểm tra EOL tiếp tục hoạt động.

## Kết luận

Hardening Apache Tomcat là một quá trình liên tục, không phải một lần sửa `server.xml`. Khi có cảnh báo bảo mật, phải xác định **phiên bản runtime và nhánh hỗ trợ thực tế**, đọc advisory của đúng nguồn, đánh giá điều kiện khai thác, rồi chọn fixed release hoặc migration được hỗ trợ. Cập nhật an toàn cần artifact được xác minh tính toàn vẹn, kiểm tra tương thích Tomcat–JDK–WAR, canary/rolling rollout và xác nhận từng node đã sử dụng bản vá. Quan trọng hơn, tổ chức phải duy trì feed, inventory, owner, alerting và kế hoạch rời nhánh EOL trước khi xuất hiện tình huống khẩn cấp. **Chỉ đóng cảnh báo khi có bằng chứng đã sửa, không chỉ vì pipeline báo deploy thành công.**
