# Tài khoản hệ điều hành, thư mục làm việc và quyền truy cập

Một Tomcat instance chạy trong JVM nhưng vẫn chịu sự kiểm soát của hệ điều hành: tiến trình được khởi chạy dưới một tài khoản, đọc cấu hình và thư viện, mở socket, ghi log, tạo file tạm và truy cập dữ liệu ứng dụng. Nếu cấp quyền quá rộng, một lỗi hoặc lỗ hổng trong ứng dụng web có thể ảnh hưởng tới nhiều file và dịch vụ khác trên máy chủ. Nếu cấp quyền quá hẹp hoặc sai thư mục, Tomcat có thể không khởi động, không triển khai được WAR hoặc không ghi được dữ liệu cần thiết.

Vận hành an toàn bắt đầu bằng việc dùng một tài khoản dịch vụ riêng, tách thư mục cài đặt khỏi thư mục runtime, rồi chỉ cấp quyền đọc/ghi đúng nơi cần thiết. Các nguyên tắc này áp dụng cho cả Linux và Windows.

## 1. Tài khoản dịch vụ Tomcat có vai trò gì?

Tomcat thường chạy liên tục dưới dạng một service. Tài khoản hệ điều hành chạy tiến trình đó được gọi là **service account**. Mọi quyền truy cập file, thư mục, socket và tài nguyên hệ điều hành của tiến trình đều chịu giới hạn bởi tài khoản này cùng các nhóm và chính sách bảo mật liên quan.

Nên tạo một tài khoản riêng, chẳng hạn `tomcat` trên Linux hoặc `DOMAIN\svc_tomcat` trên Windows. Tài khoản này chỉ phục vụ Tomcat và các ứng dụng được triển khai trong instance đó.

Tài khoản chạy Tomcat nên có các đặc điểm:

- Không có quyền quản trị hệ thống hoặc quyền root.
- Không được dùng để đăng nhập tương tác nếu không cần thiết.
- Không dùng chung với tài khoản của người triển khai, người vận hành hoặc ứng dụng khác.
- Chỉ đọc các file cấu hình, thư viện và artifact cần thiết.
- Chỉ ghi vào các thư mục runtime hoặc vùng dữ liệu ứng dụng đã được chỉ định.
- Có quyền mở cổng mạng và truy cập các dịch vụ phụ thuộc theo đúng yêu cầu.

Không nên chạy Tomcat bằng `root` trên Linux hoặc `LocalSystem`/Administrator trên Windows chỉ để tránh lỗi permission. Khi ứng dụng web gặp lỗ hổng thực thi mã, quyền của tiến trình Tomcat cũng là quyền mà mã đó có thể sử dụng.

## 2. Phân biệt CATALINA_HOME và CATALINA_BASE

Hai biến môi trường quan trọng giúp tách bộ cài Tomcat khỏi cấu hình và dữ liệu của từng instance:

- `CATALINA_HOME`: thư mục chứa bản cài đặt Tomcat, gồm script khởi chạy, thư viện và các file phân phối.
- `CATALINA_BASE`: thư mục chứa cấu hình và dữ liệu runtime của một Tomcat instance, gồm `conf`, `logs`, `temp`, `webapps`, `work` và có thể có `lib`.

Ví dụ bố cục:

```text
/opt/apache-tomcat/                 # CATALINA_HOME
├── bin/
├── lib/
├── LICENSE
└── NOTICE

/srv/tomcat/instance1/              # CATALINA_BASE
├── conf/
│   ├── server.xml
│   ├── web.xml
│   └── ...
├── logs/
├── temp/
├── webapps/
│   ├── ROOT/
│   └── orders/
└── work/
```

Một bộ cài trong `CATALINA_HOME` có thể được dùng chung cho nhiều instance, mỗi instance có một `CATALINA_BASE` riêng. Khi đó, các instance có cấu hình, log, cổng và dữ liệu runtime tách biệt, nhưng vẫn có thể dùng chung một phiên bản thư viện Tomcat. Nếu cần nâng cấp hoặc thay đổi thư viện lõi độc lập, nên quản lý phiên bản `CATALINA_HOME` riêng hoặc triển khai mỗi instance theo một release directory riêng.

Bảng dưới đây mô tả quyền thường cần có:

| Thư mục | Mục đích | Quyền điển hình của tài khoản Tomcat |
|---|---|---|
| `CATALINA_HOME/bin` | Script khởi động và dừng | Đọc và thực thi |
| `CATALINA_HOME/lib` | JAR của Tomcat | Chỉ đọc |
| `CATALINA_BASE/conf` | Cấu hình server và ứng dụng | Chỉ đọc |
| `CATALINA_BASE/logs` | Log runtime | Đọc/ghi |
| `CATALINA_BASE/temp` | File tạm | Đọc/ghi |
| `CATALINA_BASE/work` | Dữ liệu làm việc do container tạo | Đọc/ghi |
| `CATALINA_BASE/webapps` | WAR hoặc ứng dụng đã giải nén | Thường chỉ đọc; cần ghi nếu Tomcat tự bung WAR hoặc tự triển khai artifact |
| Thư mục dữ liệu riêng của ứng dụng | Upload, export, file nghiệp vụ | Chỉ ghi/đọc theo yêu cầu ứng dụng |

Quyền thực tế phụ thuộc cách triển khai. Ví dụ, nếu `unpackWARs="true"`, Tomcat cần ghi vào `appBase` để giải nén WAR. Nếu triển khai sẵn thư mục ứng dụng và khóa quyền ghi trong runtime, tài khoản Tomcat có thể chỉ cần đọc thư mục đó. Hãy thiết kế rõ quy trình triển khai trước khi cấp quyền cho `webapps`.

## 3. Tạo tài khoản dịch vụ trên Linux

Trên Linux, có thể tạo nhóm và tài khoản hệ thống riêng:

```bash
sudo groupadd --system tomcat
sudo useradd --system \
  --gid tomcat \
  --home-dir /var/lib/tomcat \
  --create-home \
  --shell /usr/sbin/nologin \
  tomcat
```

Một số bản phân phối đặt chương trình `nologin` ở `/sbin/nologin`. Hãy kiểm tra đường dẫn thực tế trên hệ điều hành trước khi tạo tài khoản.

Kiểm tra tài khoản và nhóm:

```bash
id tomcat
getent passwd tomcat
getent group tomcat
```

Tài khoản hệ thống thường không cần mật khẩu đăng nhập. Nếu công cụ quản lý service cần một user hoặc group cụ thể, hãy dùng đúng tên đã tạo và ghi nhận trong cấu hình triển khai.

## 4. Cấp quyền cho thư mục trên Linux

Giả sử:

```bash
CATALINA_HOME=/opt/apache-tomcat
CATALINA_BASE=/srv/tomcat/instance1
```

### Quyền cho bộ cài Tomcat

Bộ cài nên thuộc quyền quản trị viên hoặc tài khoản quản lý phần mềm, trong khi nhóm `tomcat` có quyền đọc và thực thi cần thiết:

```bash
sudo chown -R root:tomcat "$CATALINA_HOME"
sudo find "$CATALINA_HOME" -type d -exec chmod 0750 {} +
sudo find "$CATALINA_HOME" -type f -exec chmod 0640 {} +
sudo chmod 0750 "$CATALINA_HOME"/bin/*.sh
```

Các script trong `bin` cần bit thực thi. Nếu bộ cài có file thực thi bổ sung ngoài các script shell, hãy giữ quyền thực thi phù hợp khi cài đặt. Không nên áp dụng một chế độ permission đồng nhất một cách máy móc cho mọi loại file.

### Quyền cho CATALINA_BASE

Cấu hình thường do quản trị viên quản lý và tài khoản Tomcat chỉ đọc. Các thư mục runtime cần quyền ghi cho tài khoản dịch vụ:

```bash
sudo install -d -o root -g tomcat -m 0750 \
  "$CATALINA_BASE/conf" \
  "$CATALINA_BASE/webapps"

sudo install -d -o tomcat -g tomcat -m 0750 \
  "$CATALINA_BASE/logs" \
  "$CATALINA_BASE/temp" \
  "$CATALINA_BASE/work"
```

Sau khi sao chép cấu hình, đặt quyền đọc phù hợp:

```bash
sudo chown -R root:tomcat "$CATALINA_BASE/conf"
sudo find "$CATALINA_BASE/conf" -type d -exec chmod 0750 {} +
sudo find "$CATALINA_BASE/conf" -type f -exec chmod 0640 {} +
```

Nếu ứng dụng được triển khai sẵn dưới dạng thư mục đã giải nén, có thể đặt thư mục đó thuộc quyền của tài khoản triển khai và nhóm đọc cho Tomcat. Ví dụ:

```bash
sudo chown -R deploy:tomcat "$CATALINA_BASE/webapps"
sudo find "$CATALINA_BASE/webapps" -type d -exec chmod 0750 {} +
sudo find "$CATALINA_BASE/webapps" -type f -exec chmod 0640 {} +
```

Tên tài khoản `deploy` chỉ là ví dụ; thay bằng tài khoản triển khai thực tế. Cấu hình này cho phép nhóm `tomcat` đọc nội dung ứng dụng trong khi người triển khai giữ quyền quản lý file. Nếu Tomcat cần tự giải nén WAR, cần cấp quyền ghi có chủ đích cho thư mục đích hoặc thực hiện bước giải nén trước khi khởi động.

Không chạy `chmod -R 777` để xử lý lỗi permission. Lệnh đó cho mọi người dùng trên máy quyền đọc, ghi và truy cập, có thể làm lộ cấu hình, khóa hoặc dữ liệu ứng dụng.

## 5. Quyền đọc, ghi và thực thi trên Linux

Quyền Unix cơ bản gồm:

- `r` (*read*): đọc nội dung file; với thư mục, liệt kê tên các mục.
- `w` (*write*): thay đổi nội dung file; với thư mục, tạo, xóa hoặc đổi tên mục bên trong nếu có thêm quyền truy cập phù hợp.
- `x` (*execute/search*): chạy file thực thi; với thư mục, đi qua và truy cập mục con khi biết tên.

Các quyền được áp dụng cho chủ sở hữu (*owner*), nhóm (*group*) và người dùng khác (*others*). Ví dụ:

| Mode | Ý nghĩa |
|---|---|
| `0750` | Owner đọc/ghi/thực thi; group đọc/thực thi; others không có quyền |
| `0640` | Owner đọc/ghi; group đọc; others không có quyền |
| `0755` | Owner toàn quyền; group và others đọc/thực thi |
| `0600` | Chỉ owner đọc/ghi |

Đối với thư mục, quyền `x` rất quan trọng. Tài khoản Tomcat có thể có quyền đọc một file nhưng vẫn không mở được file nếu thiếu quyền search trên một thư mục cha trong đường dẫn. Vì vậy, khi gặp lỗi `Permission denied`, cần kiểm tra toàn bộ chuỗi thư mục từ gốc tới file.

Dùng các lệnh sau để xem quyền:

```bash
namei -l /srv/tomcat/instance1/conf/server.xml
stat /srv/tomcat/instance1/conf/server.xml
ls -ld /srv/tomcat/instance1/{conf,logs,temp,work,webapps}
```

Có thể dùng `getfacl` khi hệ thống áp dụng ACL bổ sung ngoài mode owner/group/others:

```bash
getfacl /srv/tomcat/instance1/logs
```

## 6. Chạy Tomcat bằng systemd dưới tài khoản riêng

Khi Tomcat được quản lý bởi systemd, chỉ định rõ tài khoản và nhóm chạy service. Ví dụ các dòng quan trọng trong unit:

```ini
[Service]
User=tomcat
Group=tomcat
UMask=0027
Environment="CATALINA_HOME=/opt/apache-tomcat"
Environment="CATALINA_BASE=/srv/tomcat/instance1"
ExecStart=/opt/apache-tomcat/bin/catalina.sh run
```

`User` và `Group` xác định danh tính tiến trình. `UMask=0027` giới hạn quyền mặc định của file và thư mục mới được tạo bởi tiến trình, tránh cấp quyền cho users không thuộc nhóm. Với umask này, file mới thường có quyền tối đa `0640` và thư mục mới thường có quyền tối đa `0750`, tùy mode mà ứng dụng yêu cầu khi tạo.

Dùng `catalina.sh run` để chạy JVM ở foreground cho systemd quản lý trực tiếp. Phần unit thực tế còn cần được điều chỉnh theo cách cài đặt, cơ chế dừng, PID, log và chính sách hardening của máy chủ. Nếu bật các tùy chọn như `ProtectSystem=strict`, phải khai báo chính xác các đường dẫn runtime được phép ghi, nếu không Tomcat có thể không tạo được log, file tạm hoặc dữ liệu làm việc.

Sau khi thay đổi unit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart tomcat
sudo systemctl status tomcat
sudo journalctl -u tomcat -n 100 --no-pager
```

Kiểm tra tiến trình thực sự chạy dưới tài khoản nào, thay vì chỉ nhìn nội dung unit:

```bash
ps -o user,group,pid,cmd -C java
systemctl show tomcat -p User -p Group -p UMask
```

## 7. Tài khoản dịch vụ và quyền NTFS trên Windows

Trên Windows Server, Tomcat thường chạy dưới dạng Windows Service được cài bởi service wrapper (chẳng hạn Apache Commons Daemon/procrun). Service có thể chạy dưới tài khoản hệ thống hoặc tài khoản được chỉ định trong tab **Log On** của service.

Trong production, nên tạo một tài khoản local hoặc domain chuyên dụng, ví dụ `DOMAIN\svc_tomcat`, với quyền tối thiểu:

- Có quyền **Log on as a service**.
- Không thuộc nhóm Administrators.
- Không cần quyền đăng nhập qua Remote Desktop hoặc đăng nhập cục bộ.
- Được cấp quyền đọc/thực thi bộ cài và cấu hình.
- Được cấp quyền Modify chỉ cho thư mục runtime cần ghi.

Đổi danh tính service bằng Services management console hoặc công cụ cấu hình service tương ứng. Sau khi thay đổi, khởi động lại service và kiểm tra trường tài khoản đăng nhập. Không chỉ chạy `startup.bat` từ cửa sổ terminal của quản trị viên rồi kết luận quyền của Windows Service đã đúng; tiến trình service có thể chạy bằng danh tính khác.

### Ví dụ cấp quyền bằng icacls

Giả sử bộ cài ở `C:\Tomcat\home`, dữ liệu instance ở `D:\Tomcat\instance1`, và service chạy dưới `DOMAIN\svc_tomcat`.

Cấp quyền đọc và thực thi cho bộ cài:

```powershell
icacls "C:\Tomcat\home" /grant "DOMAIN\svc_tomcat:(OI)(CI)RX"
```

Cấp quyền đọc cấu hình:

```powershell
icacls "D:\Tomcat\instance1\conf" /grant "DOMAIN\svc_tomcat:(CI)(RX)" "DOMAIN\svc_tomcat:(OI)(R)"
```

Cấp quyền đọc ứng dụng đã triển khai:

```powershell
icacls "D:\Tomcat\instance1\webapps" /grant "DOMAIN\svc_tomcat:(CI)(RX)" "DOMAIN\svc_tomcat:(OI)(R)"
```

Cấp quyền Modify cho các thư mục runtime:

```powershell
icacls "D:\Tomcat\instance1\logs" /grant "DOMAIN\svc_tomcat:(OI)(CI)M"
icacls "D:\Tomcat\instance1\temp" /grant "DOMAIN\svc_tomcat:(OI)(CI)M"
icacls "D:\Tomcat\instance1\work" /grant "DOMAIN\svc_tomcat:(OI)(CI)M"
```

Các cờ thường gặp:

| Cờ | Ý nghĩa |
|---|---|
| `(OI)` | Quyền kế thừa xuống file con (*Object Inherit*) |
| `(CI)` | Quyền kế thừa xuống thư mục con (*Container Inherit*) |
| `RX` | Đọc và thực thi |
| `R` | Đọc |
| `M` | Modify, gồm đọc/ghi/sửa/xóa trong phạm vi ACL được cấp |
| `F` | Full Control |

Ví dụ trên bổ sung quyền cho tài khoản dịch vụ; nó không tự loại bỏ quyền thừa kế đã có. Hãy xem ACL hiện tại trước khi thay đổi:

```powershell
icacls "D:\Tomcat\instance1"
icacls "D:\Tomcat\instance1\conf"
icacls "D:\Tomcat\instance1\logs"
```

Không dùng `Everyone:Full Control` hoặc cấp Full Control cho tài khoản service trên toàn bộ ổ đĩa. Chỉ cấp quyền Modify ở các thư mục mà tiến trình thật sự cần ghi.

## 8. Quản lý WAR, appBase và quyền ghi của ứng dụng

Quyền trên `webapps` cần được quyết định cùng quy trình triển khai:

**Mô hình triển khai do pipeline hoặc quản trị viên kiểm soát**

- Tài khoản triển khai ghi WAR hoặc thư mục ứng dụng.
- Tomcat đọc artifact khi khởi động.
- Tài khoản Tomcat không có quyền sửa nội dung ứng dụng.
- Việc cập nhật artifact được thực hiện trong cửa sổ triển khai có kiểm soát.

Mô hình này phù hợp với release bất biến (*immutable deployment*). Nếu ứng dụng đã được giải nén trước, Tomcat có thể đọc thư mục ứng dụng. Nếu chỉ đặt WAR và để Tomcat tự bung, thuộc tính `unpackWARs` và cách deploy quyết định việc Tomcat có cần quyền ghi vào `appBase` hay không.

**Mô hình Tomcat tự triển khai**

Nếu bật `autoDeploy` hoặc cho phép Tomcat theo dõi và giải nén artifact trong runtime, tiến trình có thể cần quyền ghi vào `appBase` và một số vùng liên quan. Cần hiểu rõ rủi ro khi một tiến trình ứng dụng bị chiếm quyền có thể sửa artifact hoặc triển khai ứng dụng khác trong cùng Host.

Đối với file nghiệp vụ như ảnh tải lên, báo cáo xuất ra hoặc file người dùng gửi, không nên lưu vào thư mục WAR hoặc thư mục ứng dụng đã triển khai. Hãy cấu hình một thư mục dữ liệu riêng, ví dụ `/var/lib/myapp/uploads` trên Linux hoặc `D:\AppData\MyApp\uploads` trên Windows, rồi chỉ cấp quyền cần thiết cho tài khoản chạy ứng dụng.

## 9. Bảo vệ file cấu hình, mật khẩu và keystore

Các file trong `conf` có thể chứa thông tin nhạy cảm như thông tin kết nối database, mật khẩu resource, đường dẫn keystore hoặc tham số bảo mật. Keystore TLS cũng chứa khóa riêng cần được bảo vệ.

Nguyên tắc nên áp dụng:

- Giữ quyền sở hữu cấu hình thuộc tài khoản quản trị hoặc quy trình quản lý cấu hình.
- Chỉ cho tài khoản Tomcat và nhóm vận hành được ủy quyền đọc file cần thiết.
- Không cấp quyền ghi cho tài khoản Tomcat lên cấu hình nếu ứng dụng không cần sửa cấu hình.
- Đặt keystore và file secret ở vị trí có ACL riêng; tránh đặt trong thư mục được phục vụ công khai hoặc đóng gói vào WAR.
- Không commit mật khẩu, private key hoặc token vào Git.
- Khi xoay vòng secret, cập nhật file, quyền và quy trình restart/reload tương ứng; xác minh log không ghi lộ giá trị bí mật.

Ví dụ trên Linux, nếu file chứa secret cần được đọc bởi nhóm `tomcat`:

```bash
sudo chown root:tomcat /etc/tomcat/instance1/db.properties
sudo chmod 0640 /etc/tomcat/instance1/db.properties
```

Đối với private key hoặc keystore, có thể cần quyền chặt hơn, chẳng hạn chỉ owner đọc. Nếu tài khoản Tomcat cần đọc, hãy cấp quyền đọc đúng cho tài khoản đó hoặc một nhóm riêng; không mở quyền cho mọi user.

## 10. Thư mục làm việc và đường dẫn tương đối

Tomcat và ứng dụng có thể tạo file trong các thư mục khác nhau:

- `CATALINA_BASE/temp`: vùng file tạm được Tomcat sử dụng.
- `CATALINA_BASE/work`: dữ liệu làm việc do container tạo, ví dụ nội dung được biên dịch hoặc cache nội bộ.
- `CATALINA_BASE/logs`: log của Tomcat và ứng dụng nếu ứng dụng được cấu hình ghi tại đây.
- Thư mục dữ liệu riêng: file upload, export hoặc dữ liệu lâu dài do ứng dụng quản lý.

Không nên giả định thư mục làm việc hiện tại (*current working directory*) của JVM luôn là thư mục chứa script hoặc thư mục dự án. Khi chạy bằng systemd hoặc Windows Service, working directory có thể khác lúc chạy thủ công trong terminal. Dùng đường dẫn tuyệt đối hoặc cấu hình rõ thư mục dữ liệu trong môi trường triển khai.

Không lưu dữ liệu cần giữ lâu dài trong `temp` hoặc `work`: các thư mục này có thể được dọn khi khởi động, nâng cấp hoặc triển khai lại. Với dữ liệu bền vững, dùng thư mục hoặc dịch vụ lưu trữ được quản lý riêng.

## 11. Kiểm tra quyền bằng chính tài khoản chạy Tomcat

Một file nhìn có vẻ đúng quyền khi xem bằng tài khoản quản trị vẫn có thể không truy cập được bởi tài khoản dịch vụ. Hãy kiểm tra bằng danh tính thực tế.

Trên Linux:

```bash
sudo -u tomcat test -r /srv/tomcat/instance1/conf/server.xml \
  && echo "config readable" \
  || echo "config NOT readable"

sudo -u tomcat test -w /srv/tomcat/instance1/logs \
  && echo "logs writable" \
  || echo "logs NOT writable"

sudo -u tomcat test -w /srv/tomcat/instance1/temp \
  && echo "temp writable" \
  || echo "temp NOT writable"

sudo -u tomcat test -w /srv/tomcat/instance1/webapps \
  && echo "webapps writable" \
  || echo "webapps NOT writable"
```

Kết quả mong đợi phụ thuộc mô hình triển khai: cấu hình đọc được, log và temp ghi được; `webapps` có thể trả về `NOT writable` và đó là kết quả đúng nếu artifact đã được chuẩn bị trước và Tomcat không cần tự bung WAR.

Trên Windows, xác minh tài khoản service và ACL:

```powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
  Select-Object Name, StartName, State

icacls "D:\Tomcat\instance1\conf"
icacls "D:\Tomcat\instance1\logs"
icacls "D:\Tomcat\instance1\temp"
icacls "D:\Tomcat\instance1\work"
```

Thay `Tomcat10` bằng tên service thực tế. `StartName` cho biết danh tính service được cấu hình sử dụng.

## 12. Chẩn đoán lỗi permission thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Tomcat không đọc được `server.xml` | Thiếu quyền đọc file hoặc quyền search trên thư mục cha | Kiểm tra owner/group, mode, ACL và đường dẫn đầy đủ |
| Không tạo được log | Thư mục logs không cho service ghi hoặc ổ đĩa hết dung lượng | Kiểm tra quyền, dung lượng và log của service |
| Không tạo được file tạm | `temp` sai owner, sai ACL hoặc bị mount read-only | Kiểm tra `CATALINA_BASE/temp`, filesystem và umask |
| WAR không được bung | Tomcat thiếu quyền ghi appBase khi `unpackWARs` bật | Kiểm tra appBase, cấu hình deploy và log triển khai |
| Ứng dụng không đọc được keystore | Tài khoản service thiếu quyền đọc hoặc đường dẫn sai | Kiểm tra quyền file, thư mục cha và cấu hình TLS |
| Chạy thủ công được nhưng chạy service thất bại | Hai cách chạy dùng tài khoản hoặc working directory khác nhau | So sánh danh tính, environment, working directory và ACL |
| Ứng dụng không lưu được file upload | Ứng dụng ghi vào thư mục WAR hoặc thư mục không được cấp quyền | Chuyển sang thư mục dữ liệu riêng và cấp quyền tối thiểu |

Khi điều tra, đọc log Tomcat và log của service trước. Lỗi `AccessDeniedException`, `Permission denied` hoặc `The system cannot find the path specified` thường cung cấp đường dẫn cần kiểm tra. Không giải quyết bằng cách cấp quyền ghi toàn bộ cây Tomcat; hãy xác định file hoặc thư mục cụ thể mà tiến trình cần truy cập.

## 13. Quy trình cấp quyền trước khi đưa Tomcat vào production

Một quy trình thực tế có thể gồm các bước:

1. Tạo tài khoản service riêng và xác nhận tài khoản không có quyền quản trị.
2. Chọn `CATALINA_HOME` cho bộ cài và `CATALINA_BASE` riêng cho từng instance.
3. Đặt quyền đọc/thực thi cho bộ cài, quyền đọc cho cấu hình và ứng dụng.
4. Cấp quyền ghi cho `logs`, `temp`, `work` và các thư mục dữ liệu ứng dụng được phê duyệt.
5. Xác định Tomcat có tự bung WAR hoặc tự triển khai artifact hay không để quyết định quyền của `webapps`.
6. Bảo vệ file secret, keystore và file cấu hình chứa thông tin nhạy cảm.
7. Cấu hình systemd hoặc Windows Service chạy dưới đúng tài khoản.
8. Kiểm tra quyền bằng chính tài khoản service, khởi động Tomcat và thử các thao tác đọc/ghi cần thiết.
9. Theo dõi log, dung lượng ổ đĩa và các thay đổi ACL sau mỗi lần nâng cấp.

Một cấu hình tốt cho phép Tomcat đọc đúng thành phần cần chạy, ghi đúng vùng runtime và hoạt động mà không cần quyền quản trị. Khi tách rõ tài khoản vận hành, tài khoản triển khai và tài khoản chạy ứng dụng, việc nâng cấp, kiểm toán và xử lý sự cố sẽ an toàn và dễ dự đoán hơn.

