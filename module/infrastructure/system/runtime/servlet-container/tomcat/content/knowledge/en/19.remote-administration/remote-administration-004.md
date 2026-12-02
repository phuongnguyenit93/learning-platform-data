# Phân biệt giao diện HTML với API quản trị

Apache Tomcat có thể quản trị ứng dụng qua hai cách phổ biến trong **Tomcat Manager**: giao diện **HTML dành cho người vận hành** và giao diện **text-based HTTP API dành cho công cụ tự động**. **Tomcat Host Manager** cũng có cặp giao diện tương tự nhưng phục vụ nhiệm vụ khác: quản lý virtual host thay vì quản lý ứng dụng web. Dù cùng chạy bên trong Tomcat và có thể dùng chung cơ chế xác thực Realm, các giao diện có **đường dẫn, quyền (role), luồng tương tác, đặc điểm bảo vệ CSRF và rủi ro vận hành khác nhau**.

Điểm cốt lõi: **HTML UI không phải API ổn định để pipeline tự động bấm nút; text interface không phải một API REST/JSON công khai nên trình duyệt tùy ý sử dụng.** Cả hai là bề mặt quản trị có quyền cao, phải được giới hạn trong mạng vận hành, yêu cầu xác thực, phân quyền tối thiểu, dùng HTTPS khi đi qua mạng và có nhật ký thay đổi.

Bài học này hướng dẫn nhận diện chính xác các endpoint quản trị, lựa chọn UI hay API theo tác vụ, thiết kế tài khoản/role và kết nối an toàn, kiểm chứng kết quả từ response thực tế và lập quy trình vận hành có thể rollback.

## 1. Vì sao Tomcat có nhiều loại giao diện quản trị?

Một hệ thống Tomcat có thể có ba đối tượng cần quan sát hoặc quản lý:

1. **Web Application Context:** ứng dụng như `/orders`, `/shop` hoặc `/api` được deploy vào một Host.
2. **Virtual Host:** Catalina `Host` đại diện hostname và tập Context của một website.
3. **JVM/Connector/runtime:** trạng thái thread pool, session, HTTP Connector và các MBean phục vụ giám sát.

Tomcat tách các nhóm chức năng này thành ứng dụng và bề mặt quản trị khác nhau:

| Thành phần | Dùng để | Giao diện thường gặp |
|---|---|---|
| Tomcat Manager | Deploy, start, stop, reload, undeploy và xem trạng thái ứng dụng | HTML UI, text commands, status pages, JMX proxy |
| Tomcat Host Manager | Thêm/xóa/khởi động/dừng virtual Host theo tính năng được hỗ trợ | HTML UI và text commands |
| JMX/MBeans | Quan sát hoặc thao tác một phần trạng thái JVM/Tomcat | JMX remote, công cụ MBean; có thể được bộc lộ qua Manager JMX proxy |

Không nên đánh đồng các giao diện trên. Đặc biệt, **text API của Manager không tương đương JMX remote**; chúng dùng giao thức và mô hình quyền khác nhau.

Các đường dẫn mô tả dưới đây là **đường mặc định khi ứng dụng Manager/Host Manager được deploy dưới Context path thông thường**. Nếu quản trị viên đổi Context path hoặc không deploy các ứng dụng này, URL tương ứng có thể khác hoặc không tồn tại.

## 2. Kiến trúc truy cập: Browser khác automation client

~~~mermaid
flowchart TD
    U[Người vận hành] --> VPN[VPN / mạng quản trị]
    P[CI/CD runner] --> VPN
    VPN --> GW[Gateway / reverse proxy quản trị]
    GW --> TOMCAT[Tomcat instance]
    TOMCAT --> M[Manager application]
    TOMCAT --> H[Host Manager application]
    M --> HTML[HTML UI - người dùng]
    M --> TEXT[Text commands - tự động hóa]
    M --> STATUS[Status / JMX proxy theo quyền]
    H --> HHTML[Host Manager HTML]
    H --> HTEXT[Host Manager text]
    M --> CTX[Ứng dụng trong các Context]
    H --> HOST[Virtual Host]
~~~

Sơ đồ nhấn mạnh hai điểm:

- **Người dùng giao diện HTML** tương tác qua trang, form và trạng thái trình duyệt; thao tác sửa đổi vẫn do server thực hiện.
- **Automation** gọi endpoint text bằng HTTP request, tự xử lý mã trạng thái, nội dung response và kết quả triển khai.

Việc mọi luồng đều đi qua gateway quản trị là một ví dụ kiến trúc an toàn, không phải điều Tomcat tự dựng sẵn. Nếu chạy Tomcat sau proxy hoặc trong container, cần áp dụng ACL và firewall đúng lớp thực sự kết nối đến Manager.

## 3. Manager HTML: giao diện dùng cho con người

Đường dẫn phổ biến:

~~~text
https://admin.example.test/manager/html
~~~

Giao diện HTML của Manager thường hiển thị danh sách ứng dụng, trạng thái chạy/dừng, thông tin deploy và các thao tác tương ứng được cho phép. Giao diện này phù hợp khi người vận hành cần:

- Xem Context nào đang triển khai trên Host.
- Kiểm tra trạng thái ứng dụng trước và sau thay đổi.
- Thực hiện một thao tác quản trị có kiểm soát trong môi trường được phép.
- Đọc phản hồi dễ quan sát trong browser.
- Điều tra sự cố deploy/reload khi không có pipeline tự động phù hợp.

**Ưu điểm:** thao tác trực quan và không cần tự viết HTTP client.

**Giới hạn:** HTML markup, form và đường dẫn hành động là giao diện người dùng, không phải hợp đồng dữ liệu ổn định dành cho parser hoặc browser automation lâu dài. Thay đổi phiên bản Tomcat có thể làm hỏng mã “screen scraping” hoặc script giả lập click. Với quy trình CI/CD, nên dùng text interface hoặc công cụ deployment được hỗ trợ, không dựa vào parse HTML.

Các thao tác trong GUI vẫn có thể làm dừng Context hoặc thay WAR và ảnh hưởng session/request đang chạy. Có giao diện trực quan không làm chúng trở thành thao tác “chỉ đọc”.

## 4. Manager text interface: API lệnh qua HTTP

Đường dẫn phổ biến:

~~~text
https://admin.example.test/manager/text
~~~

Text interface được thiết kế cho script, công cụ build/deploy và các HTTP client như `curl`. Các lệnh thường được gọi qua URL có hậu tố tương ứng:

| Endpoint ví dụ | Chức năng khái quát | Mức độ tác động |
|---|---|---|
| `GET /manager/text/list` | Liệt kê các ứng dụng đã deploy | Đọc trạng thái |
| `GET /manager/text/serverinfo` | Thông tin máy chủ/runtime theo chức năng được hỗ trợ | Đọc thông tin |
| `GET /manager/text/sessions?path=/shop` | Xem thông tin session của một Context | Đọc trạng thái |
| `GET /manager/text/reload?path=/shop` | Reload Context | Thay đổi vòng đời |
| `GET /manager/text/start?path=/shop` | Start Context đã deploy | Thay đổi vòng đời |
| `GET /manager/text/stop?path=/shop` | Stop Context | Thay đổi vòng đời |
| `GET /manager/text/undeploy?path=/shop` | Undeploy một Context | Có thể gây gián đoạn, cần rollback |
| `PUT /manager/text/deploy?path=/shop` kèm WAR | Deploy WAR qua request body | Thay artifact và có thể làm mất session |

Tên/ý nghĩa command và phương thức HTTP cần đối chiếu với phiên bản Tomcat đang chạy; bảng là các ví dụ phổ biến, **không phải cam kết mọi bản Tomcat cung cấp API identically**.

Giao diện này là **HTTP text commands**, không phải API JSON REST theo mặc định. Phản hồi thường là văn bản có thông báo thành công hoặc lỗi, ví dụ dạng:

~~~text
OK - Listed applications for virtual host [localhost]
/:running:0:ROOT
/shop:running:12:shop
~~~

Dòng và số liệu trên chỉ minh họa. Pipeline phải đọc cả **HTTP status** và **text body** của response. Không viết parser cứng vào một thông báo tiếng Anh cụ thể nếu muốn hỗ trợ nhiều phiên bản và ngôn ngữ.

## 5. HTML và text khác nhau ở những điểm nào?

| Tiêu chí | Manager HTML | Manager text |
|---|---|---|
| Người dùng chính | Người quản trị thao tác bằng browser | CI/CD, script, HTTP client |
| Đường dẫn thường gặp | `/manager/html` | `/manager/text/...` |
| Định dạng trả về | HTML | Plain text |
| Phương thức thao tác | Form và control của UI | HTTP request tới command endpoint |
| Phân quyền chủ đạo | `manager-gui` | `manager-script` |
| Định hướng chống CSRF | UI có cơ chế chống CSRF phù hợp với giao diện browser | Text interface không có cơ chế chống CSRF tương tự HTML UI |
| Tích hợp pipeline | Dễ vỡ khi scrape/click automation | Có thể gọi và parse kết quả bằng script |
| Rủi ro khi lộ quyền | Quản trị ứng dụng qua browser | Tự động gọi lệnh quản trị có thể thay đổi runtime |
| Cách vận hành tốt | Người có quyền, kết nối quản trị riêng | Service account độc lập, secret vault, audit, giới hạn runner |

**Không nên cấp cả `manager-gui` và `manager-script` cho cùng một tài khoản**. Lý do không chỉ là nguyên tắc tối thiểu quyền, mà còn là khác biệt cơ chế bảo vệ CSRF giữa hai giao diện; Tomcat khuyến cáo tách quyền như vậy.

## 6. Phân biệt Tomcat Manager với Host Manager

**Tomcat Manager** quản lý **ứng dụng trong một Host**: một WAR tại `/orders` có thể start/stop/reload/undeploy.

**Tomcat Host Manager** quản lý **Catalina virtual Host**: hostname và cấu hình liên quan các Host theo những chức năng được hỗ trợ. Nó không chỉ là trang khác của Manager cùng quyền; Host Manager có Context và role riêng.

| Ứng dụng | Giao diện HTML | Text API | Role GUI | Role text |
|---|---|---|---|---|
| Manager | `/manager/html` | `/manager/text` | `manager-gui` | `manager-script` |
| Host Manager | `/host-manager/html` | `/host-manager/text` | `admin-gui` | `admin-script` |

Ví dụ text commands của Host Manager (tùy phiên bản):

~~~text
GET /host-manager/text/list
GET /host-manager/text/add?name=example.test&appBase=/srv/apps/example
GET /host-manager/text/remove?name=example.test
~~~

Thao tác thêm/xóa Host có rủi ro lớn: có thể ảnh hưởng routing của nhiều Context và miền. Các URL trên là minh họa học thuật, **không gọi vào production khi chưa có phê duyệt và phương án rollback**.

Nếu tổ chức quản lý virtual host hoàn toàn qua `server.xml`/configuration management, có thể không cần deploy Host Manager trên server production.

## 7. Vai trò nào được phép dùng giao diện nào?

Các role quản trị phổ biến của Manager:

| Role | Khả năng chính | Nguyên tắc cấp |
|---|---|---|
| `manager-gui` | Truy cập Manager HTML UI | Chỉ cấp cho admin trực tiếp thao tác UI |
| `manager-script` | Gọi Manager text interface | Chỉ cấp cho pipeline hoặc script đáng tin cậy |
| `manager-status` | Xem các trang trạng thái theo chức năng được cho phép | Dành cho người/công cụ chỉ cần quan sát |
| `manager-jmx` | Gọi JMX proxy của Manager | Rất nhạy cảm; hạn chế tối đa |

Host Manager thường sử dụng:

- `admin-gui`: dùng giao diện HTML quản trị Host.
- `admin-script`: dùng text command API quản trị Host.

**Role chỉ mô tả khả năng trong ứng dụng quản trị; không thay thế IP filtering, TLS, MFA ở gateway hoặc audit.** Một tài khoản có `manager-script` không nên tự động được cấp `admin-script` nếu nhiệm vụ chỉ deploy WAR. Cũng không cần gán `manager-gui` cho job CI/CD.

### Nguồn user và quyền

Người dùng/role có thể được xác thực bằng một Realm mà Tomcat cấu hình: `UserDatabaseRealm`, JDBC Realm, LDAP hoặc nguồn khác. `tomcat-users.xml` là một nơi thường gặp, **không phải nơi duy nhất**.

Không suy đoán rằng bản cài Tomcat nào cũng có tài khoản quản trị mặc định. Hãy xem Realm thực tế; không tạo tài khoản test với password yếu chỉ để truy cập Manager trong staging rồi quên gỡ.

## 8. Ví dụ tách tài khoản GUI và automation

Ví dụ minh họa một phần cấu hình user/role trong nguồn tài khoản tương thích `tomcat-users.xml`:

~~~xml
<tomcat-users>
    <role rolename="manager-gui"/>
    <role rolename="manager-script"/>
    <role rolename="manager-status"/>

    <!-- Các giá trị sau chỉ là tên định danh ví dụ. -->
    <user username="ops-ui"
          password="DO_NOT_USE_THIS_PLACEHOLDER"
          roles="manager-gui"/>

    <user username="release-bot"
          password="DO_NOT_USE_THIS_PLACEHOLDER"
          roles="manager-script"/>

    <user username="status-reader"
          password="DO_NOT_USE_THIS_PLACEHOLDER"
          roles="manager-status"/>
</tomcat-users>
~~~

Đây là **đoạn minh họa mô hình role**, không phải một tệp cấu hình nên copy nguyên lên production: password placeholder phải được thay bằng một nguồn secret đáng tin cậy, Realm phù hợp, chính sách mật khẩu mạnh và cơ chế bảo vệ kết nối. Không đưa password thật vào Git hoặc tài liệu.

Nếu sử dụng Realm không lưu user trong `tomcat-users.xml`, hãy thực thi phân quyền tương ứng tại hệ thống đó. Một service account nên có quyền riêng theo pipeline/project, không chia sẻ với tài khoản đăng nhập UI của con người.

## 9. Authentication và HTTPS cho cả HTML lẫn API

Bản cài Manager thông thường dựa vào cơ chế xác thực HTTP của ứng dụng/Realm, thường là HTTP Basic Authentication theo cấu hình đi kèm. Với Basic Auth, username/password có thể được gửi qua header `Authorization` được mã hóa Base64, **không phải được mã hóa bảo mật bởi Base64**.

Do đó:

- Chỉ cho phép truy cập qua HTTPS hoặc kênh quản trị được bảo vệ với TLS thích hợp.
- Hạn chế truy cập theo VPN, private network, bastion và firewall.
- Không nhúng username/password vào URL như `https://user:pass@host/...`.
- Không hard-code `curl -u user:password` trong shell history hoặc build log.
- Không gửi credential vào query string hoặc in ra console.
- Định kỳ rotate/revoke secret và thu hồi tài khoản của nhân sự/runner không còn được phép.
- Kiểm tra certificate và hostname của endpoint quản trị; không dùng `curl -k` như bằng chứng bảo mật đúng.

Nếu TLS kết thúc ở reverse proxy, cần đánh giá an toàn đoạn proxy → Tomcat. Backend HTTP nằm trong mạng tin cậy có thể phù hợp với một số topology, nhưng cần giới hạn kết nối và không bỏ qua rủi ro nội bộ.

## 10. CSRF: khác biệt bảo mật quan trọng nhất giữa hai giao diện

**Cross-Site Request Forgery (CSRF)** xảy ra khi browser của một người đã xác thực bị điều hướng để gửi request thay đổi trạng thái tới hệ thống khác mà không có chủ đích của người dùng.

Giao diện HTML của Tomcat Manager có cơ chế bảo vệ CSRF dành cho các thao tác browser. Text interface, được thiết kế cho script, **không cung cấp cùng cơ chế chống CSRF như HTML UI**.

Hệ quả thực hành:

1. **Không kết hợp `manager-gui` và `manager-script` trên cùng một tài khoản.**
2. Không dùng browser đã lưu credential của tài khoản script để mở các trang web không tin cậy.
3. Không lấy text API làm “backend AJAX công khai” cho một trang quản trị tự viết nếu không bổ sung đầy đủ biện pháp xác thực/CSRF/bảo vệ nguồn.
4. Text API dành cho HTTP client đáng tin cậy chạy trong môi trường vận hành có network/secret controls.
5. Không tin rằng việc một endpoint “chỉ dùng GET” là an toàn: có những lệnh text thay đổi trạng thái như `stop` hoặc `reload` được gọi bằng URL command.

Có thể gặp UI sử dụng POST và token chống CSRF trong form. Không tự viết script cố scrape token đó rồi mô phỏng browser; thay vì vậy hãy dùng giao diện text đúng mục đích với tài khoản tách biệt và quyền tối thiểu.

## 11. Manager text API không phải REST JSON API

Trong một REST API tự thiết kế, bạn có thể quen với JSON body, resource URL và chuẩn status code tách bạch. Tomcat Manager text có cách tổ chức khác:

- Command được đặt trong path như `/list`, `/reload` hoặc `/deploy`.
- Nhiều tham số được truyền qua query string, ví dụ `path` của Context.
- Một số lệnh nhận WAR bytes qua HTTP PUT.
- Response thông thường là plain text với thông điệp `OK - ...` hoặc `FAIL - ...`.
- Không có một tài liệu OpenAPI/JSON contract mặc định tương tự dịch vụ CRUD phổ thông.

Vì vậy client cần kiểm tra:

1. HTTP request có tới đúng Manager Context không?
2. Authentication/role có hợp lệ không?
3. HTTP response status là gì?
4. Body text báo thành công hay thất bại?
5. Trạng thái cuối của Context có đúng hay không sau thao tác?

Một script chỉ nhìn HTTP `200` hoặc kiểm tra rằng response không rỗng sẽ dễ báo deploy thành công giả khi command trả kết quả lỗi trong nội dung. Cần xem cả body **và** trạng thái runtime qua lệnh `list`/health check.

## 12. Demo chỉ đọc: liệt kê ứng dụng bằng curl

Với một endpoint quản trị trên mạng staging riêng, có thể sử dụng `curl` và một tệp credential được bảo vệ.

Ví dụ:

~~~bash
curl --silent --show-error \
  --netrc-file /secure/path/to/manager.netrc \
  --include \
  "https://admin.example.test/manager/text/list"
~~~

Ý nghĩa:

- `--netrc-file`: đọc credential từ file do hệ thống secret/deployment quản lý; **file phải được cấp quyền tối thiểu**.
- `--include`: hiện HTTP response headers để kiểm tra status.
- `--silent --show-error`: giữ output tương đối gọn nhưng vẫn báo lỗi kết nối.
- URL chỉ là địa chỉ minh họa thuộc miền `.test` cho lab.

File netrc là **tệp chứa secret**: không đưa vào source control, artifact, chat hoặc log; không cho mọi người trên máy đọc. Không có netrc hợp lệ thì request có thể nhận `401 Unauthorized`, đây là điều bình thường.

Ví dụ body phản hồi có thể theo dạng:

~~~text
OK - Listed applications for virtual host [localhost]
/:running:0:ROOT
/shop:running:4:shop
/api:running:0:api
~~~

Tên Host, các Context, session count và định dạng chi tiết thay đổi theo môi trường. Nếu nhận HTML login/error page thay vì text, hãy kiểm tra URL, role và routing; không mặc định coi đó là một phản hồi lệnh hợp lệ.

## 13. Demo có thay đổi trạng thái: deploy WAR qua text API

Chỉ trong staging hoặc một pipeline được ủy quyền, text interface có thể nhận WAR bằng HTTP PUT. Ví dụ:

~~~bash
curl --silent --show-error \
  --netrc-file /secure/path/to/manager.netrc \
  --upload-file build/shop.war \
  "https://admin.example.test/manager/text/deploy?path=%2Fshop&update=true"
~~~

Với `--upload-file`, curl gửi nội dung file theo phương thức PUT. Tham số `path=%2Fshop` biểu diễn Context path `/shop` sau khi URL decode. `update=true` cho phép cơ chế update/deploy lại theo quy tắc Manager trong phiên bản tương ứng.

Đây là ví dụ **thao tác thay đổi trạng thái**:

- Có thể thay ứng dụng đang phục vụ, ảnh hưởng session và HTTP request đang chạy.
- Cần lưu checksum artifact, approval, maintenance/rollout plan và phương án rollback.
- Cần kiểm tra response body, startup/deploy logs, `/manager/text/list` và health check sau lệnh.
- Không tự động chạy từ terminal cá nhân hoặc trong job chưa được kiểm soát.
- Không nên dùng cho một node public nếu release yêu cầu rolling deployment nhiều instance.

Không dùng một tài khoản `manager-gui` để thực hiện text deployment. Pipeline nên có credential riêng được cấp role `manager-script` và chỉ có quyền kết nối tới các instance mà job đó được phép quản lý.

## 14. Những tác vụ API nào có thể gây gián đoạn?

| Tác vụ | Điều xảy ra ở Context | Rủi ro cần đánh giá |
|---|---|---|
| `list` | Liệt kê trạng thái | Lộ thông tin deployment nếu người đọc không được phép |
| `sessions` | Đọc thông tin session | Lộ số liệu người dùng/hoạt động nếu không giới hạn quyền |
| `reload` | Reload ứng dụng | Classloader/session/request/background task có thể bị ảnh hưởng |
| `stop` | Dừng Context | Request tới ứng dụng ngừng phục vụ |
| `start` | Khởi động lại Context đã deploy | Có thể lỗi cấu hình hoặc dependency |
| `deploy` | Thêm hoặc cập nhật WAR/Context | Có thể thay mã và dữ liệu session |
| `undeploy` | Gỡ Context | Có thể mất dịch vụ, mất trạng thái và asset |

Đừng đánh giá lệnh theo việc dùng HTTP GET hay PUT mà bỏ qua **ngữ nghĩa vận hành**. Một URL GET command như `/reload` vẫn có tác dụng phụ lớn.

Phải đặt giới hạn đồng thời cho pipeline, tránh hai lần deploy/reload cùng Context ở các job khác nhau. Gắn lệnh quản trị với change ID, artifact digest và lịch sử deployment.

## 15. Trường hợp HTTP 401, 403, 404 hoặc 200

Khi gọi endpoint quản trị, status code giúp khoanh vùng, nhưng không kết luận được toàn bộ nguyên nhân.

| Kết quả | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `401 Unauthorized` | Chưa cung cấp credential hoặc Realm không xác nhận | Credential source, TLS endpoint, auth config |
| `403 Forbidden` | Đã xác thực nhưng thiếu role, hoặc IP/Valve bị chặn | Role, Realm, RemoteAddrValve, proxy ACL |
| `404 Not Found` | Manager không được deploy, Context path khác, proxy không route | Context inventory, Host, appBase/docBase, proxy mapping |
| `200 OK` và trang HTML | Có thể đã vào giao diện HTML hoặc trang proxy thay vì text API | Content-Type và body; xác nhận URL |
| `200 OK` với body `FAIL - ...` | Command có thể đã bị từ chối/không thực hiện như mong đợi | Parse body, log và state thực tế |
| `5xx` hoặc timeout | Tomcat/proxy, lỗi runtime, deploy quá lâu | Logs, health checks, network, task state |

**HTTP status không luôn phản ánh trạng thái nghiệp vụ của command.** Một pipeline phải xác nhận kết quả cuối như app đã chạy đúng version và health check thành công, không chỉ process `curl` đã thoát.

## 16. Điều gì xảy ra khi Manager hoặc Host Manager không được deploy?

Nếu tổ chức dùng GitOps, immutable image hoặc deployment do orchestration và CI/CD thực hiện, có thể **không cần cài Manager/Host Manager** trên instance production.

Khi đã gỡ ứng dụng Manager:

- `/manager/html` và `/manager/text/...`, nếu không có route thay thế, không tồn tại.
- Không thể deploy bằng Manager API trên instance đó.
- Cần dùng cách phát hành đã thiết kế: copy WAR có kiểm soát, rolling restart, orchestration hoặc công cụ điều phối khác.
- Phải kiểm tra các công cụ monitoring có phụ thuộc Manager status/JMX proxy hay không.

**Không cài lại Manager chỉ để giải quyết một lần chạy script không thành công** nếu chính sách hardening đã yêu cầu loại bỏ. Đầu tiên cần xác định phương án triển khai chính thức của hệ thống.

Cần phân biệt 404 do Manager không deploy với 404 do reverse proxy chặn. Để chắc chắn, kiểm tra đúng runtime Context và đường backend trong phạm vi được phép.

## 17. Truy cập từ xa: không mở Manager trực tiếp ra Internet

Các endpoint quản trị là bề mặt có quyền cao; để lộ `manager-script` hoặc `admin-script` cho Internet có thể tạo nguy cơ thay đổi ứng dụng/Host trái phép nếu credential bị lộ hoặc có lỗi cấu hình.

Kiến trúc gợi ý:

~~~text
Admin workstation / CI runner
           |
        VPN / mTLS
           |
     Admin gateway
           |
     Private network
           |
     Tomcat Manager
           |
        Webapps
~~~

Kiểm soát tối thiểu:

1. Firewall/security group chỉ cho phép subnet quản trị/runner đã phê duyệt.
2. TLS hợp lệ, xác minh certificate và hostname.
3. Gateway xác thực, MFA cho người thao tác UI nếu giải pháp hỗ trợ.
4. IP allowlist và giới hạn truy cập ở backend phù hợp.
5. Account riêng, role tối thiểu, secret rotation, thu hồi khi rời tổ chức.
6. Audit log và cảnh báo truy cập thất bại/lệnh deploy bất thường.
7. Không cho client ngoài đi thẳng vào Connector backend bằng đường vòng qua gateway.

Ẩn URL bằng cách đổi `/manager` thành một path ít ai đoán được **không phải biện pháp bảo vệ chính**.

## 18. RemoteAddrValve và reverse proxy: tránh sai lệch IP

Một bản Manager có thể kèm giới hạn truy cập bằng `RemoteAddrValve`, thường ưu tiên loopback. Khi Tomcat đứng sau reverse proxy, IP socket từ góc nhìn Tomcat là IP của proxy, **không chắc là IP cuối của người vận hành**.

Ví dụ minh họa giới hạn loopback tại Context:

~~~xml
<Context>
    <Valve
        className="org.apache.catalina.valves.RemoteAddrValve"
        allow="127\.0\.0\.1|::1" />
</Context>
~~~

Đoạn này chỉ phù hợp nếu topology và đường truy cập thực sự như mô tả. Nếu gateway chạy trên máy khác, cần chính sách nguồn IP tương ứng. Nếu proxy chạy local, tất cả request proxied có thể trông như loopback: **không thể dựa duy nhất vào allowlist loopback của backend để phân biệt người dùng từ Internet và admin**.

Nếu dùng `X-Forwarded-For`/`X-Forwarded-Proto`, chỉ tin header từ proxy đã được định danh và cấu hình tin cậy; không cho client tự đặt header để vượt kiểm soát địa chỉ. Tùy yêu cầu, kiểm soát truy cập phải thực hiện ở gateway, firewall và cả Context thích hợp.

## 19. Vì sao không nên dùng tài khoản GUI cho CI/CD?

Một tài khoản dùng browser và tài khoản dùng pipeline có các đặc tính rủi ro khác nhau:

| Thuộc tính | Tài khoản người vận hành UI | Tài khoản automation |
|---|---|---|
| Tác nhân | Con người có thể cần MFA qua gateway | Job/runner có identity, secret rotation |
| Quyền | Thao tác GUI cần thiết theo vai trò | Chỉ text commands và phạm vi runner được phép |
| Bề mặt | Browser history, extensions, CSRF, phishing | CI log, secret exposure, artifact compromise |
| Audit | Ai, khi nào, change ticket | Pipeline/job ID, commit, artifact digest, deploy result |
| Vòng đời | Cấp khi nhận nhiệm vụ, thu hồi khi thay vai trò | Cấp cho workload, giới hạn scope và thời hạn |

Gộp hai nhóm vào một user có nhiều role khiến việc thu hồi, audit và bảo vệ CSRF khó hơn. Đặc biệt, Tomcat khuyến cáo **không cấp `manager-script`/`manager-jmx` cho user đang có `manager-gui`**.

Nếu cần phân quyền tinh vi theo ứng dụng, lưu ý các role Manager mặc định không cung cấp một hệ thống RBAC chi tiết đến từng Context cho mọi command. Tách instance, runner, gateway policies hoặc công cụ triển khai bên ngoài có thể cần thiết để tránh một credential deploy được mọi ứng dụng trên Host.

## 20. Quản lý secret khi script dùng Manager text API

Các lựa chọn phổ biến:

- Credential lấy từ secret manager vào runner ở thời điểm job chạy.
- Netrc/curl config file nằm trên filesystem bảo vệ, được cung cấp tạm theo chính sách.
- Identity/gateway riêng có hỗ trợ xác thực mạnh và kiểm tra quyền bổ sung.
- Secret theo từng môi trường, không tái sử dụng credential staging cho production.

**Không dùng:**

- Mật khẩu thật trong tài liệu hoặc ví dụ code.
- Basic Auth credential nằm trực tiếp trong GitHub/GitLab pipeline YAML.
- Secret trong URL query string, request log hoặc artifact.
- Dòng `curl -u username:real-password` lưu vào shell history.
- Tắt TLS verification lâu dài vì chứng thư nội bộ chưa được trust.

Với netrc file, giới hạn quyền đọc ở user runner, không in file ra log và xóa bằng cơ chế cleanup an toàn khi job kết thúc theo yêu cầu tổ chức. Tránh output verbose có thể vô tình chứa header nhạy cảm hoặc nội dung đáp ứng nội bộ.

## 21. CI/CD nên xác nhận những điều gì sau deploy?

Một job deploy đáng tin cậy không dừng ở response `OK`. Quy trình tối thiểu:

~~~mermaid
flowchart TD
    A[Build WAR + kiểm tra hash] --> B[Approval và chọn instance]
    B --> C[Đọc trạng thái Manager list]
    C --> D[Deploy theo chiến lược rolling / drain]
    D --> E{Text response thành công?}
    E -- Không --> F[Fail job, lưu log và đánh giá rollback]
    E -- Có --> G[Kiểm tra Context running và build version]
    G --> H{Health và smoke test PASS?}
    H -- Không --> F
    H -- Có --> I[Ghi audit và đưa node nhận traffic]
~~~

Phải kiểm tra:

1. Artifact là đúng build được phê duyệt; có checksum/hash.
2. Đã chọn đúng môi trường, Host, Context path và instance.
3. Account chỉ có quyền cần thiết, không đăng nhập bằng user GUI.
4. Lệnh deploy được serialize, tránh hai job đụng cùng Context.
5. Manager báo kết quả theo body text; nếu lỗi phải stop pipeline.
6. Context thật sự running và đang dùng đúng build version.
7. Health/readiness và smoke test nghiệp vụ phù hợp.
8. Các session, long-running requests và background tasks được xử lý theo kế hoạch deploy.
9. Audit ghi job ID, commit/hash, thời gian và kết quả mà không lộ password.
10. Có rollback nếu app không sẵn sàng hoặc error rate vượt ngưỡng.

Đối với multi-instance, cập nhật từng node theo đủ capacity và quy trình drain. Chỉ dùng Manager API không tự triển khai rolling update cho cả cụm.

## 22. Cách kiểm tra Manager đã bị lộ ở nơi không nên

Trong môi trường staging hoặc production được phép kiểm thử, có thể kiểm tra từ hai vị trí: máy không thuộc mạng admin và máy thuộc mạng admin.

Ví dụ **chỉ đọc**, không tự động thêm credential:

~~~bash
# Từ nguồn mạng không được phép truy cập quản trị:
curl --silent --show-error --include \
  "https://public.example.test/manager/html"

curl --silent --show-error --include \
  "https://public.example.test/manager/text/list"
~~~

Kết quả cần được so với chính sách: connection bị chặn, proxy trả 403/404, hoặc endpoint không tồn tại. **Nhận 401 không có nghĩa Manager không bị public exposure**—nó chỉ cho biết endpoint yêu cầu xác thực. Nếu policy yêu cầu không có bề mặt này trên Internet, phải kiểm tra routing/firewall/deploy state thay vì chỉ chấp nhận 401.

Từ mạng quản trị, dùng tài khoản role tối thiểu để xác nhận endpoint cần thiết hoạt động; dùng user GUI để thử UI, dùng service account script để thử `/manager/text/list`. Tránh thử các command deploy/undeploy trong production nếu chỉ cần xác minh quyền đọc.

## 23. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Browser mở `/manager/html` thấy 401 | Thiếu credential hoặc Realm từ chối | Realm, auth, TLS/gateway |
| Browser đăng nhập nhưng 403 | Thiếu `manager-gui` hoặc IP Valve chặn | Role và allowlist |
| Script gọi `/manager/text/list` nhận 403 | Account có `manager-gui` nhưng thiếu `manager-script`, hoặc ACL | Tách user/role, nguồn mạng |
| Script nhận HTML thay vì `OK -`/`FAIL -` | Sai URL, proxy redirect, trang error HTML | `Content-Type`, Location, routing |
| Script nhận 200 nhưng lệnh không có hiệu lực | Body báo FAIL hoặc command sai Context | Parse body, deploy logs, Context inventory |
| Curl báo lỗi certificate | CA không được tin hoặc hostname/SAN sai | Cấp CA đúng, xác minh SNI/SAN, không dùng `-k` production |
| Endpoint hoạt động qua localhost nhưng lỗi từ VPN | RemoteAddrValve chỉ cho loopback hoặc firewall chặn | Source IP, proxy topology, ACL |
| Manager không có sau cập nhật image | Đã bị gỡ theo hardening | Xác nhận phương án deploy chính thức |
| Text API bị gọi từ browser ngoài ý muốn | Account có role không phù hợp hoặc credential được lưu trong browser | Tách GUI/script account, CSRF và access logs |
| Host Manager không cho thêm Host | Thiếu `admin-script` hoặc cấu hình/đường dẫn không hợp lệ | Role, Host Manager logs, Host config |
| Deploy thành công nhưng user bị logout | Context reload/redeploy ảnh hưởng session | Session Manager, rolling/parallel deployment |
| CI runner hết thời gian chờ | Network, reverse proxy timeout hoặc deploy chậm | Proxy, Tomcat logs, trạng thái Context thực tế |

Khi xử lý lỗi xác thực, đừng in username/password ra log để “debug”. Có thể xác minh danh tính service account trong hệ thống quản lý secret và ghi log loại lỗi, không phải giá trị credential.

## 24. Quy trình lựa chọn giao diện theo nhiệm vụ

Có thể quyết định nhanh:

- **Cần xem/điều tra thủ công:** HTML UI qua mạng quản trị, tài khoản `manager-gui`, kèm quyền tối thiểu và audit.
- **Cần deploy tự động, lặp lại:** Manager text API với tài khoản `manager-script` riêng, chạy từ runner được kiểm soát, parse kết quả và smoke test.
- **Cần xem trạng thái mà không deploy:** dùng role `manager-status`/phương án metrics phù hợp, không cấp quyền deploy nếu không cần.
- **Cần quản lý virtual Host:** Host Manager (nếu được phê duyệt) với `admin-gui` hoặc `admin-script`, không dùng Manager app roles thay thế.
- **Cần theo dõi MBean:** dùng kênh monitoring/JMX riêng được bảo vệ, không cấp bừa `manager-jmx`.
- **Không cần quản trị trực tiếp qua web:** không deploy Manager/Host Manager trên production; dùng CI/CD, orchestration hoặc cấu hình bất biến.

Phương án tốt là phương án phù hợp chức năng nhưng có khả năng giới hạn, theo dõi, khôi phục và được kiểm chứng.

## 25. Bài thực hành trên Tomcat staging

**Bối cảnh:** hai ứng dụng `/shop` và `/api` chạy trên Tomcat 10.1; nhóm cần UI cho người vận hành, text API cho pipeline và không muốn public Internet nhìn thấy endpoint quản trị.

Mục tiêu thực hành:

1. Kiểm tra Manager có được deploy trong đúng Host/instance không; xác định URL quản trị.
2. Thiết kế mạng quản trị riêng; public proxy không route tới `/manager` hoặc `/host-manager`.
3. Cấp tài khoản `ops-ui` chỉ có `manager-gui` và `release-bot` chỉ có `manager-script` trong nguồn identity/Realm của lab.
4. Từ browser đã vào VPN, truy cập `/manager/html` và quan sát danh sách Context.
5. Từ runner staging, gọi `/manager/text/list` bằng secret source được bảo vệ; xác minh response là text.
6. Thử account GUI gọi text URL và xác nhận bị từ chối theo policy.
7. Thử account script truy cập HTML UI và xác nhận bị từ chối.
8. Dùng một WAR kiểm thử và change ticket lab để thử command deploy; lưu digest và log.
9. Đọc body `OK -`/`FAIL -`, liệt kê lại Context, gọi health endpoint và xác nhận build version.
10. Từ mạng không thuộc admin, xác nhận Manager UI/text không truy cập được theo chính sách; kiểm tra cả backend không bypass gateway.
11. Kiểm tra trong log rằng không ghi Authorization header hoặc password.
12. Thu hồi credential lab, dọn app test có kiểm soát và ghi lại runbook.

Không chạy thử deploy/undeploy trên Context đang phục vụ nghiệp vụ production. Không xem 401 là bằng chứng bề mặt quản trị đã được cô lập khỏi Internet.

## 26. Checklist vận hành Manager HTML và text API

- [ ] Đã xác định Manager/Host Manager có thực sự cần deploy trên production hay không.
- [ ] Đã phân biệt chính xác `/manager/html`, `/manager/text`, `/host-manager/html` và `/host-manager/text`.
- [ ] Người thao tác UI và CI/CD dùng tài khoản khác nhau, role tối thiểu.
- [ ] Không kết hợp `manager-gui` với `manager-script`/`manager-jmx` trên một tài khoản.
- [ ] GUI và API chỉ reachable qua VPN/gateway/mạng quản trị được phê duyệt.
- [ ] TLS certificate hợp lệ và không bỏ xác minh TLS.
- [ ] Không để Basic Auth password trong URL, repo, build log hoặc shell history.
- [ ] Realm, role và quyền được xác minh trên đúng instance.
- [ ] Reverse proxy, RemoteAddrValve và forwarded headers không tạo đường bypass ACL.
- [ ] Script parse HTTP status **và** plain text body của command.
- [ ] Mọi tác vụ thay đổi trạng thái có approval, artifact digest và rollback.
- [ ] Sau deploy luôn kiểm tra Context state, build version, health và smoke test.
- [ ] Host Manager chỉ dùng khi có nhu cầu virtual-host management thực sự.
- [ ] JMX proxy/status endpoint không được cấp quyền quá mức.
- [ ] Access log/audit phát hiện được truy cập bất thường mà không làm lộ secret.
- [ ] Kiểm thử từ cả mạng được phép và mạng bị cấm, gồm cả đường backend trực tiếp.
- [ ] Quy trình hardening/upgrading không vô tình bật lại ứng dụng quản trị.
- [ ] Tài liệu runbook ghi rõ ai dùng HTML UI, ai dùng text API và cách thu hồi quyền.

**Kết luận:** Tomcat Manager HTML là giao diện tương tác cho người vận hành, còn Manager text là giao diện lệnh HTTP cho tự động hóa; Host Manager quản lý virtual host và có cặp giao diện tương tự. Khác biệt then chốt không chỉ ở giao diện hiển thị mà còn ở **role**, **CSRF**, **phương thức gọi**, **định dạng response** và **quy trình kiểm chứng**. Khi dùng đúng giao diện cho đúng tác vụ, tách danh tính GUI/script, giới hạn mạng và kiểm tra kết quả sau deploy, quản trị Tomcat từ xa có thể được tổ chức chặt chẽ mà không mở rộng bề mặt quản trị không cần thiết.

