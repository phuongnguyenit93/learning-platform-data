# Quản lý secret bằng keystore và cơ chế của môi trường triển khai

Elasticsearch cần một số thông tin nhạy cảm để kết nối dịch vụ bên ngoài, mở keystore TLS hoặc truy cập repository snapshot. Ví dụ gồm access key của object storage, mật khẩu private key và thông tin xác thực của plugin. Nếu đặt các giá trị này trực tiếp trong `elasticsearch.yml`, Docker image, script triển khai hoặc Git repository, chúng có thể bị lộ qua source control, log, process inspection hoặc bản sao cấu hình.

Elasticsearch cung cấp **keystore** để lưu secure settings ở cấp node. Môi trường triển khai như Docker, Kubernetes, systemd và secret manager cung cấp cách đưa secret đến node một cách có kiểm soát. Hai lớp này cần phối hợp: secret được cấp bởi nền tảng, sau đó được đưa vào keystore của từng node cần sử dụng. Keystore không thay thế hệ thống quản lý danh tính, API key hay secret manager tập trung.

## 1. Phân biệt setting thông thường và secure setting

Elasticsearch có hai nhóm cấu hình chính:

- **Setting thông thường:** các giá trị không phải bí mật, chẳng hạn `cluster.name`, `node.name`, `network.host`, `path.data`, `path.logs` hoặc `discovery.seed_hosts`. Chúng có thể được khai báo trong `elasticsearch.yml`, truyền bằng tham số `-E` hoặc được cung cấp qua cơ chế cấu hình của môi trường triển khai.
- **Secure setting:** giá trị nhạy cảm như access key, secret key, mật khẩu keystore TLS hoặc credential của plugin. Các giá trị này được lưu trong Elasticsearch keystore và được node đọc khi khởi động hoặc khi reload nếu setting hỗ trợ reload.

Ví dụ, đường dẫn đến file TLS có thể là setting thông thường, còn mật khẩu mở file là secure setting:

```yaml
xpack.security.http.ssl.enabled: true
xpack.security.http.ssl.keystore.path: certs/http.p12
```

Mật khẩu của file keystore TLS được lưu riêng:

```text
xpack.security.http.ssl.keystore.secure_password
```

Không đặt secure setting dưới dạng giá trị rõ trong `elasticsearch.yml`. Elasticsearch từ chối hoặc không hỗ trợ một số secure setting nếu khai báo sai nơi. Hãy tra cứu tên setting và loại setting theo đúng phiên bản Elasticsearch cùng plugin đang sử dụng.

## 2. Elasticsearch keystore lưu gì và nằm ở đâu?

Elasticsearch keystore là file `elasticsearch.keystore` trong thư mục cấu hình của node, thường là `$ES_PATH_CONF` hoặc thư mục `config` của bản cài đặt. Keystore lưu các giá trị secure setting mà tiến trình Elasticsearch cần đọc. Nó là file riêng của từng node, không tự động được đồng bộ qua cluster state và không được Elasticsearch phân phối sang node khác.

Một số secure setting thường gặp:

| Secure setting | Mục đích |
|---|---|
| `s3.client.default.access_key` | Access key để plugin S3 truy cập object storage |
| `s3.client.default.secret_key` | Secret key tương ứng với S3 client |
| `s3.client.default.session_token` | Session token khi dùng credential tạm thời |
| `xpack.security.http.ssl.keystore.secure_password` | Mật khẩu mở HTTP TLS keystore |
| `xpack.security.transport.ssl.keystore.secure_password` | Mật khẩu mở transport TLS keystore |

Ví dụ trên minh họa tên setting; chỉ thêm những setting mà node và plugin thực sự sử dụng. Một số secure setting chỉ được đọc lúc khởi động, trong khi một số khác hỗ trợ reload động.

Keystore có thể được bảo vệ bằng mật khẩu. Dù có đặt mật khẩu hay không, vẫn phải giới hạn quyền truy cập file và thư mục cấu hình cho tài khoản chạy Elasticsearch. Người có quyền đọc keystore hoặc quyền điều khiển tiến trình có thể có khả năng lấy hoặc sử dụng các credential đó; vì vậy keystore không thay thế phân quyền hệ điều hành và bảo vệ máy chủ.

## 3. Tạo và quản lý keystore bằng CLI

Các lệnh quản lý keystore nằm trong thư mục `bin` của bản cài Elasticsearch. Chạy chúng bằng đúng tài khoản hệ điều hành sở hữu tiến trình Elasticsearch để tránh tạo file với owner hoặc permission sai.

Nếu node chưa có keystore, tạo một file mới:

```bash
bin/elasticsearch-keystore create
```

Nếu keystore đã tồn tại, không chạy `create` để ghi đè. Dùng lệnh `add` để thêm secure setting. Ví dụ thêm credential cho S3 repository:

```bash
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key
```

CLI yêu cầu nhập giá trị tương tác và không hiển thị nội dung khi nhập. Không đưa secret trực tiếp vào câu lệnh, tham số dòng lệnh hoặc script được ghi lại trong log.

Có thể liệt kê tên các secure setting đang có:

```bash
bin/elasticsearch-keystore list
```

Lệnh `list` chỉ hiển thị tên setting, không phải giá trị. Để xóa một setting không còn dùng:

```bash
bin/elasticsearch-keystore remove s3.client.default.session_token
```

Nếu cần đặt hoặc thay đổi mật khẩu bảo vệ keystore, dùng:

```bash
bin/elasticsearch-keystore passwd
```

Lệnh sẽ yêu cầu nhập mật khẩu theo tương tác. Khi keystore có mật khẩu, tiến trình Elasticsearch cần được cung cấp mật khẩu theo cơ chế khởi động phù hợp của bản cài đặt. Hãy kiểm tra hướng dẫn triển khai đúng phiên bản và bảo đảm cơ chế cấp mật khẩu không ghi giá trị ra log hoặc process arguments.

### Đưa secret qua stdin trong automation

Khi triển khai tự động, secret có thể được cấp từ file được bảo vệ hoặc secret mount rồi chuyển qua standard input. Ví dụ trên Linux:

```bash
cat /run/secrets/s3_secret_key | bin/elasticsearch-keystore add -x s3.client.default.secret_key
```

Tùy chọn `-x` đọc giá trị từ stdin và tránh prompt tương tác. File nguồn phải có quyền đọc giới hạn, không nằm trong thư mục public và không được in ra terminal. Xóa hoặc unmount bản tạm theo chính sách của môi trường sau khi cập nhật keystore.

Không viết secret trực tiếp trong câu lệnh dạng `echo secret | ...`, vì nội dung có thể bị lưu vào shell history, log CI/CD hoặc bản ghi terminal. Cũng không truyền secret dưới dạng tham số sau tên lệnh vì tham số có thể xuất hiện trong danh sách process.

## 4. Secure setting được reload hay cần restart?

Không phải mọi secure setting đều có thể thay đổi trong lúc node đang chạy. Elasticsearch hỗ trợ reload một số secure setting được đánh dấu reloadable. Những setting còn lại chỉ được đọc khi node khởi động và cần restart node theo quy trình phù hợp.

Đối với secure setting hỗ trợ reload, sau khi cập nhật keystore trên node, có thể gọi API:

```http
POST _nodes/reload_secure_settings
```

Nếu keystore được bảo vệ bằng mật khẩu, gửi mật khẩu keystore trong request body:

```http
POST _nodes/reload_secure_settings
{
  "secure_settings_password": "<keystore-password>"
}
```

Placeholder chỉ biểu diễn vị trí của mật khẩu; không commit giá trị thật vào file request hoặc ví dụ. API yêu cầu quyền cluster phù hợp, thường là quyền `manage`. Response cho biết node nào reload thành công và node nào có lỗi. Hãy kiểm tra từng node trong kết quả, không chỉ dựa vào mã HTTP của request.

Quy trình cập nhật an toàn:

1. Xác định secure setting có hỗ trợ reload trong tài liệu của đúng phiên bản/plugin.
2. Cập nhật giá trị trong keystore trên từng node cần dùng setting đó.
3. Gọi reload secure settings và kiểm tra kết quả của từng node.
4. Xác minh plugin hoặc kết nối bên ngoài đã dùng credential mới.
5. Nếu setting không reload được, lập kế hoạch rolling restart để áp dụng giá trị mới.

Với cluster nhiều node, keystore là file local nên thao tác reload trên một node không cập nhật file trên các node còn lại. Hãy dùng automation để cập nhật đồng nhất, sau đó xác minh toàn bộ node cần credential đều đã reload hoặc restart thành công.

## 5. Đưa secret vào node qua Docker và Docker Compose

Trong container, không nên ghi secret vào Dockerfile, image layer hoặc file compose được commit vào repository. Các cách đó dễ khiến credential tồn tại lâu hơn vòng đời container và có thể bị đọc bởi người có quyền truy cập image hoặc metadata triển khai.

Ưu tiên Docker secrets hoặc cơ chế secret mount của nền tảng. Secret được mount thành file chỉ đọc trong container, ví dụ dưới `/run/secrets`. Một bước khởi tạo có quyền phù hợp đọc file này và đưa nội dung vào Elasticsearch keystore. Elasticsearch sau đó đọc keystore trong thư mục cấu hình được mount với owner và permission đúng.

Ví dụ lệnh trong container sau khi secret đã được mount:

```bash
cat /run/secrets/s3_secret_key | bin/elasticsearch-keystore add -x s3.client.default.secret_key
```

Với Docker Compose, khai báo secret từ file được quản lý bên ngoài cấu hình dịch vụ:

```yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.x
    secrets:
      - s3_secret_key
    volumes:
      - es_config:/usr/share/elasticsearch/config

secrets:
  s3_secret_key:
    file: ./protected-secrets/s3_secret_key

volumes:
  es_config:
```

Đây là ví dụ cấu trúc minh họa; cần bổ sung cấu hình cluster, network, health check và quy trình init keystore phù hợp với image đang dùng. File nguồn secret không được commit vào Git. Volume cấu hình cần được chia sẻ đúng giữa bước khởi tạo và tiến trình Elasticsearch, đồng thời bảo đảm user trong container có quyền đọc keystore.

Không nên truyền credential qua biến môi trường nếu nền tảng có thể hiển thị environment trong inspect, process metadata hoặc giao diện quản trị. Dùng environment variable cho cấu hình không nhạy cảm; dùng secret mount để cấp secret cho bước tạo keystore.

## 6. Quản lý secret trong Kubernetes

Kubernetes Secret có thể được mount vào Pod dưới dạng file. Một init container hoặc entrypoint có kiểm soát đọc file secret, tạo/cập nhật Elasticsearch keystore trên volume cấu hình dùng chung, rồi container Elasticsearch mount file keystore đó.

Luồng triển khai thường gồm:

1. Secret được tạo hoặc đồng bộ từ secret manager bên ngoài cluster.
2. Pod mount secret vào đường dẫn chỉ đọc, giới hạn container được phép truy cập.
3. Init container chạy dưới UID/GID phù hợp, tạo hoặc cập nhật `elasticsearch.keystore` trong volume cấu hình có thể ghi.
4. Init container đặt owner và permission phù hợp cho keystore.
5. Container Elasticsearch mount cùng volume cấu hình và khởi động bằng tài khoản Elasticsearch.
6. Khi secret thay đổi, automation cập nhật keystore và gọi reload nếu setting hỗ trợ; nếu không, thực hiện rolling restart.

Ví dụ phần lệnh của init container, giả sử secret đã được mount tại `/run/secrets` và thư mục cấu hình là volume ghi được:

```bash
bin/elasticsearch-keystore create
cat /run/secrets/s3_secret_key | bin/elasticsearch-keystore add -x s3.client.default.secret_key
```

Trong triển khai thật, chỉ chạy `create` khi keystore chưa tồn tại; nếu volume được giữ qua lần restart, cần cập nhật setting bằng `add -f` hoặc quy trình idempotent đã được kiểm thử, không tạo mới và vô tình bỏ các secure setting khác. Đặt permission file keystore chặt chẽ và bảo đảm init container không ghi secret vào log.

Kubernetes Secret mặc định không đồng nghĩa dữ liệu đã được mã hóa an toàn ở mọi nơi. Cần bật encryption at rest cho datastore của control plane theo khả năng nền tảng, giới hạn RBAC đối với Secret, giới hạn quyền tạo Pod có thể mount Secret và tránh lưu manifest chứa giá trị nhạy cảm trong Git. Base64 trong YAML chỉ là encoding, không phải encryption.

Với nhiều cluster hoặc nhiều môi trường, cân nhắc External Secrets Operator, CSI Secret Store hoặc agent tích hợp secret manager. Chúng giúp đồng bộ secret theo policy, nhưng quyền truy cập, rotation và audit vẫn phải được cấu hình đúng.

## 7. systemd và máy chủ Linux truyền thống

Với cài đặt trực tiếp trên máy chủ, secret manager hoặc công cụ quản lý cấu hình có thể cấp file secret với owner và permission giới hạn. Một bước bootstrap chạy dưới tài khoản Elasticsearch đọc file đó qua stdin và cập nhật keystore.

Ví dụ:

```bash
sudo -u elasticsearch sh -c \
  'cat /etc/elasticsearch/credentials/s3_secret_key | /usr/share/elasticsearch/bin/elasticsearch-keystore add -x s3.client.default.secret_key'
```

Đường dẫn và user là ví dụ, cần thay theo cách cài đặt thực tế. Thư mục credential phải chỉ cho phép tài khoản dịch vụ hoặc agent được cấp quyền đọc. Nếu dùng systemd, có thể dùng cơ chế credential của systemd hoặc secret agent để cấp file ngắn hạn cho service. Tránh đặt password trực tiếp trong `Environment=` hoặc `EnvironmentFile=` nếu có thể dùng file credential và keystore.

Sau khi cập nhật keystore, reload secure settings nếu setting hỗ trợ. Nếu không, thực hiện rolling restart theo quy trình bảo trì, đặc biệt với cluster nhiều node. Không restart đồng thời nhiều master-eligible node hoặc nhiều data node đến mức làm mất quorum hay replica dự phòng.

## 8. Secret manager bên ngoài và vòng đời credential

Elasticsearch keystore lưu secret mà node cần dùng, còn secret manager bên ngoài quản lý nguồn cấp, quyền truy cập, rotation, audit và thu hồi credential. Trong môi trường production, nên dùng secret manager làm nguồn quản lý chính, sau đó cấp credential đến từng node qua deployment agent hoặc cơ chế secret mount.

Một quy trình rotation có kiểm soát:

1. Tạo credential mới ở hệ thống đích, giữ credential cũ còn hiệu lực trong thời gian chuyển đổi nếu hệ thống hỗ trợ.
2. Cập nhật secret manager và phân phối giá trị mới đến các node cần dùng.
3. Cập nhật keystore từng node, reload các secure setting reloadable hoặc rolling restart với setting cần khởi động lại.
4. Kiểm tra kết nối thực tế, snapshot repository, TLS handshake hoặc plugin phụ thuộc credential.
5. Xác nhận mọi node đã dùng credential mới, sau đó thu hồi credential cũ.
6. Ghi nhận thời gian rotation, chủ sở hữu, node/cluster bị ảnh hưởng và kết quả xác minh.

Không thu hồi credential cũ trước khi xác nhận mọi node đã chuyển đổi thành công. Với credential tạm thời có session token, cần bảo đảm thời gian sống đủ dài cho quy trình triển khai và có cơ chế refresh trước khi hết hạn.

## 9. Phân biệt Elasticsearch keystore với API key và secret của ứng dụng

Elasticsearch keystore dành cho secure settings mà chính tiến trình Elasticsearch hoặc plugin của node sử dụng. Nó không phải nơi lưu mọi password của người dùng, API key của backend hoặc token của ứng dụng.

| Loại secret | Nơi quản lý phù hợp | Ví dụ |
|---|---|---|
| Secure setting của Elasticsearch node | `elasticsearch.keystore` và secret manager cấp nguồn | S3 secret key, TLS keystore password |
| Credential để ứng dụng gọi Elasticsearch | Secret manager của ứng dụng, Kubernetes Secret hoặc cơ chế credential của runtime | API key của service backend |
| API key được Elasticsearch phát hành | Security API của Elasticsearch; lưu giá trị trả về ở secret manager của client | API key chỉ có quyền đọc một số index |
| Mật khẩu người dùng | Cơ chế quản lý user/identity của Elasticsearch hoặc hệ thống identity provider | Native realm, LDAP/Active Directory, SSO |

Khi tạo API key cho ứng dụng, cấp quyền tối thiểu theo index và hành động cần thiết. Giá trị API key thường chỉ được trả đầy đủ khi tạo; lưu nó ngay vào secret manager của client. Không đưa API key của ứng dụng vào Elasticsearch keystore trừ khi một tiến trình Elasticsearch/plugin thực sự cần sử dụng nó như secure setting.

## 10. Bảo vệ file keystore và quy trình triển khai

Keystore là một file nhạy cảm. Áp dụng các biện pháp sau:

- Giới hạn owner và quyền đọc/ghi cho tài khoản chạy Elasticsearch; thường dùng permission chỉ chủ sở hữu đọc/ghi như `0600`.
- Không commit `elasticsearch.keystore`, file secret hoặc file cấu hình có credential rõ vào Git.
- Không đưa secret vào Docker image, command-line argument, shell history, CI log hoặc output debug.
- Hạn chế quyền truy cập thư mục `config`, volume container và Kubernetes Secret.
- Bật audit và encryption at rest cho secret store theo khả năng nền tảng.
- Cấp quyền tối thiểu cho secret manager agent và tài khoản triển khai.
- Không sao chép keystore giữa môi trường development, staging và production nếu chưa kiểm tra nội dung và quyền truy cập.
- Bảo đảm mọi node cần secure setting đều được cấp đúng giá trị, đặc biệt sau khi scale node hoặc thay node.

Nếu backup thư mục cấu hình, xem keystore là dữ liệu nhạy cảm: mã hóa bản backup, giới hạn người có quyền restore và quản lý mật khẩu riêng. Không đính kèm keystore vào ticket hoặc gửi qua kênh chat không được bảo vệ.

## 11. Chẩn đoán lỗi khi Elasticsearch không đọc được secret

Khi node không khởi động hoặc plugin không kết nối được sau khi thay credential, kiểm tra theo thứ tự:

1. **Keystore tồn tại đúng nơi:** xác nhận `elasticsearch.keystore` nằm trong config directory mà node thực sự sử dụng (`ES_PATH_CONF`).
2. **Quyền file đúng:** kiểm tra owner, group và permission; tiến trình Elasticsearch phải đọc được keystore nhưng user không liên quan không được truy cập.
3. **Setting name đúng:** dùng `elasticsearch-keystore list` để kiểm tra tên setting, đối chiếu với tài liệu đúng phiên bản/plugin.
4. **Secret đúng và còn hiệu lực:** kiểm tra nguồn cấp, thời hạn credential, account/role và quyền truy cập dịch vụ bên ngoài.
5. **Reload có được hỗ trợ:** nếu gọi reload API, xem kết quả riêng từng node và `reload_exception`; setting không reloadable cần restart.
6. **Keystore password:** nếu file được bảo vệ bằng mật khẩu, xác nhận tiến trình nhận đúng password qua cơ chế an toàn.
7. **Kiểm tra log và kết nối:** tìm lỗi permission, keystore, TLS handshake hoặc authentication. Không bật debug theo cách làm lộ giá trị secret.

Các lệnh kiểm tra không in giá trị secret:

```bash
bin/elasticsearch-keystore list
ls -l config/elasticsearch.keystore
```

Sau khi sửa, xác minh chức năng thực tế như kiểm tra snapshot repository, kết nối S3 hoặc TLS handshake. Việc `list` thấy tên setting chỉ chứng minh tên có trong keystore, không chứng minh giá trị đúng hoặc dịch vụ đích chấp nhận credential.

## 12. Checklist quản lý secret trong production

- [ ] Phân loại rõ setting thông thường và secure setting.
- [ ] Dùng Elasticsearch keystore cho credential mà node/plugin cần đọc.
- [ ] Dùng secret manager làm nguồn quản lý chính và cấp secret qua file mount hoặc cơ chế tương đương.
- [ ] Không đặt secret trong `elasticsearch.yml`, Git, Docker image, command arguments hoặc log.
- [ ] Tạo/cập nhật keystore bằng đúng tài khoản dịch vụ và giữ permission chặt chẽ.
- [ ] Cấp secure setting trên tất cả node cần sử dụng; không giả định cluster tự đồng bộ keystore.
- [ ] Xác định setting reloadable hay cần restart trước khi rotation.
- [ ] Kiểm tra kết quả reload trên từng node hoặc hoàn tất rolling restart.
- [ ] Xác minh kết nối và thu hồi credential cũ sau khi chuyển đổi thành công.
- [ ] Bảo vệ backup, RBAC, audit log và quy trình khôi phục keystore.

Quản lý secret an toàn cần cả nơi lưu trữ và quy trình cấp phát. Elasticsearch keystore giữ secure setting ở cấp node; Docker, Kubernetes, systemd hoặc secret manager cung cấp credential đến đúng tiến trình; automation đảm bảo rotation đồng nhất và có thể kiểm chứng. Khi tách rõ secret của node với API key của ứng dụng, giới hạn quyền truy cập và xác minh từng node sau mỗi lần thay đổi, cluster sẽ giảm nguy cơ lộ credential và tránh lỗi xác thực trong quá trình vận hành.
