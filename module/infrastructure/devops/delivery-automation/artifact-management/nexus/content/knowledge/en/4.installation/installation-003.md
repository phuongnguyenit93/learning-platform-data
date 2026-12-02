# Cài đặt từ bản phân phối chính thức và kiểm tra tính toàn vẹn

## 1. Mục tiêu và phạm vi

**Sonatype Nexus Repository** là máy chủ lưu trữ, phân phối và quản lý artifact cho các quy trình build, kiểm thử và phát hành. Trong một hệ thống DevOps, Nexus có thể cung cấp hosted, proxy và group repository cho Maven, npm, Docker/OCI và các định dạng được phiên bản đang sử dụng hỗ trợ.

Bài này hướng dẫn cách **lấy bản phân phối chính thức**, **xác minh tệp tải xuống trước khi thực thi**, **cài đặt Nexus Repository trên Linux** và **kiểm tra dịch vụ sau khi khởi động**. Đây là bước nền tảng trước khi cấu hình repository, CI/CD, quyền truy cập, cleanup policy hoặc backup.

Sau bài học, người đọc cần:

1. Chọn đúng phiên bản/kiến trúc và nhận diện nguồn tải thuộc Sonatype.
2. Phân biệt HTTPS, mã băm SHA-256 và chữ ký số trong xác minh gói cài đặt.
3. Kiểm tra checksum thực tế, phát hiện tệp sai hoặc hỏng và dừng cài đặt khi không đạt.
4. Tách thư mục chương trình khỏi vùng dữ liệu bền vững và chạy Nexus với tài khoản dịch vụ.
5. Kiểm tra HTTP endpoint, log, quyền truy cập và lưu trữ sau lần khởi động đầu tiên.

Ví dụ thao tác tập trung vào một máy Linux và gói nén của Nexus Repository 3. **Tên tệp, đường dẫn, yêu cầu Java, database, kiến trúc CPU và cách phân phối có thể thay đổi theo release.** Khi triển khai thật, hãy kiểm tra tài liệu phát hành và hướng dẫn cài đặt tương ứng với **đúng phiên bản/edition** đã chọn trước khi thực thi lệnh.

## 2. Bản phân phối chính thức nằm ở đâu?

Sonatype công bố thông tin sản phẩm, tài liệu và đường tải Nexus Repository qua các kênh của hãng, chẳng hạn:

- Trang sản phẩm: <https://www.sonatype.com/products/sonatype-nexus-repository>.
- Trung tâm tài liệu: <https://help.sonatype.com/>.
- Đường tải cụ thể được liên kết từ trang download/release chính thức của Sonatype; tệp có thể được phân phối qua CDN hoặc dịch vụ tải xuống do hãng sử dụng.

**Không chọn gói cài đặt chỉ vì tên tệp chứa chữ “nexus”.** Một kho gói, liên kết rút gọn, bài blog hoặc máy chủ mirror không xác minh được nguồn gốc có thể phục vụ phiên bản cũ, tệp bị thay đổi hoặc bản đóng gói không thuộc hãng.

### Những yếu tố phải kiểm tra trước khi tải

| Yếu tố | Câu hỏi cần trả lời | Tác động |
|---|---|---|
| Phiên bản Nexus | Release này còn được nhà cung cấp hỗ trợ và phù hợp kế hoạch nâng cấp không? | Khả năng tương thích, lỗi bảo mật, thay đổi định dạng dữ liệu |
| Edition/license | Tính năng cần dùng có được hỗ trợ trong edition dự kiến không? | Repository format, cơ sở dữ liệu, HA, blob storage, quyền sử dụng |
| Hệ điều hành/kiến trúc | Gói dành cho Linux và CPU hiện tại là loại nào? | Không thể chạy đúng nếu tải nhầm nền tảng |
| Java/runtime | Bản phân phối đã có runtime phù hợp hay yêu cầu cài Java riêng? | Tránh lỗi khởi động do JDK không tương thích |
| Database và storage | Phiên bản này hỗ trợ backend dữ liệu và blob store nào? | Quyết định cách triển khai bền vững, sao lưu và phục hồi |
| Release notes | Có thay đổi bắt buộc hoặc vấn đề đã biết ảnh hưởng tới môi trường không? | Giảm rủi ro nâng cấp/cài mới |
| Dung lượng/tài nguyên | RAM, CPU, dung lượng, I/O và số file descriptor đã đáp ứng sizing chưa? | Nexus có thể khởi động nhưng lỗi khi tải/đẩy artifact lớn |

Không có một yêu cầu tài nguyên cố định phù hợp cho mọi số lượng artifact, người dùng hoặc quy mô Docker registry. Hãy lấy sizing và support matrix từ tài liệu ứng với bản phát hành thực tế.

## 3. Tính toàn vẹn và tính xác thực của gói cài đặt

Việc tải qua HTTPS là cần thiết nhưng **chưa phải toàn bộ quy trình xác minh**. Người vận hành cần phân biệt ba lớp:

| Cơ chế | Kiểm chứng điều gì? | Giới hạn |
|---|---|---|
| **HTTPS/TLS** | Kết nối tới endpoint đã được xác thực theo chuỗi chứng chỉ tin cậy và dữ liệu được bảo vệ trên đường truyền | Không bảo đảm bản phát hành không có lỗ hổng; không thay thế việc kiểm tra tệp |
| **SHA-256 checksum** | Tệp đã tải có đúng byte như giá trị băm tham chiếu được công bố không? | Nếu kẻ tấn công thay cả gói lẫn giá trị băm ở cùng nguồn, phép so khớp vẫn có thể qua |
| **Chữ ký số (nếu được phát hành)** | Nội dung tệp được ký bởi khóa có danh tính đã kiểm chứng hay không? | Phải xác minh fingerprint/chuỗi tin cậy của khóa; chỉ chạy <code>gpg --verify</code> chưa đủ nếu tin nhầm khóa |

**Checksum là giá trị tham chiếu độc lập với tên phiên bản.** Hai tệp cùng tên có thể có nội dung khác nhau và sinh SHA-256 khác nhau. Giá trị SHA-256 gồm 64 ký tự hệ thập lục phân; cần đối chiếu từng ký tự, không chỉ một đoạn đầu hoặc kích thước tệp.

Nếu Sonatype phát hành file checksum và/hoặc chữ ký cho đúng gói đã chọn, hãy lấy chúng từ kênh chính thức và xác minh theo hướng dẫn của hãng. **Không tự bịa SHA-256, URL của file <code>.sha256</code>/<code>.asc</code> hoặc fingerprint khóa ký** nếu nhà cung cấp chưa công bố cho bản đó.

### Sơ đồ quyết định trước khi cài

~~~mermaid
flowchart TD
    A["Chọn release và gói từ kênh Sonatype"] --> B["Tải tệp qua HTTPS"]
    B --> C{"Có SHA-256 chính thức?"}
    C -- "Có" --> D["Tính SHA-256 của tệp"]
    D --> E{"Khớp hoàn toàn?"}
    E -- "Không" --> X["DỪNG: không giải nén hoặc chạy"]
    E -- "Có" --> F["Xác minh chữ ký nếu release có cung cấp"]
    C -- "Không" --> Y["Xem lại hướng dẫn phát hành và nguồn xác thực"]
    Y --> F
    F --> G{"Nguồn và các kiểm tra có đạt?"}
    G -- "Không / chưa xác minh" --> X
    G -- "Đạt" --> H["Giải nén và cài bằng user dịch vụ"]
~~~

Không buộc mọi release phải có cả checksum lẫn chữ ký; **bước nào khả dụng phụ thuộc kênh phát hành chính thức**. Nếu không có thông tin đủ để xác thực nguồn và nội dung theo chính sách tổ chức, phải dừng để xác minh thêm thay vì tùy tiện bỏ qua.

## 4. Chuẩn bị máy Linux và môi trường lưu trữ

Trước khi tải, ghi nhận thông tin hệ thống:

~~~bash
uname -s
uname -m
df -h
free -h
command -v curl
command -v tar
command -v sha256sum
~~~

Các lệnh này kiểm tra nền tảng và công cụ cơ bản, **không tự kết luận máy đã đủ tài nguyên cho production**. Trước khi cài bản thật, cần đối chiếu OS/kernel, CPU, JVM/JDK và các yêu cầu storage/DB theo release notes.

Gợi ý cấu trúc dữ liệu cho trường hợp cài từ archive:

~~~text
/opt/sonatype/
  nexus-<version>/        ứng dụng sau giải nén, có bin/nexus
  nexus -> nexus-<version>/  symlink để service tham chiếu ổn định
  sonatype-work/
    nexus3/               dữ liệu runtime thường gặp ở nhiều bản Nexus 3

/etc/systemd/system/nexus.service  (nếu dùng systemd)
~~~

**Phân biệt program files và data files.** Các thư mục chứa database, blob store, log và cấu hình trạng thái phải nằm trên storage bền vững và được sao lưu nhất quán. Một số phiên bản/kiểu triển khai có cách định vị dữ liệu khác cấu trúc minh họa, vì vậy luôn kiểm tra cấu hình thực tế trước khi đưa vào vận hành. Nếu sử dụng PostgreSQL hoặc object storage bên ngoài, bản sao lưu thư mục máy chủ Nexus không bao phủ toàn bộ dữ liệu.

Trong ví dụ, người vận hành có <code>sudo</code> để cài đặt và tạo tài khoản dịch vụ riêng. Không chạy Nexus lâu dài bằng tài khoản <code>root</code>.

## 5. Tải gói từ nguồn chính thức

Truy cập trang download của Sonatype, chọn đúng release, kiến trúc và dạng phân phối. **Sao chép nguyên văn URL HTTPS được cung cấp**, thay vì tự ghép URL dựa trên quy luật tên tệp vì quy ước đóng gói có thể thay đổi giữa các phiên bản.

Trên Linux có Bash:

~~~bash
# Dán URL HTTPS thực lấy từ kênh chính thức của Sonatype.
read -r -p 'URL HTTPS bản phân phối Nexus: ' DOWNLOAD_URL

mkdir -p "$HOME/nexus-downloads"
ARCHIVE="$HOME/nexus-downloads/nexus-official.tar.gz"

curl --fail --location --show-error --silent \
  --proto '=https' --tlsv1.2 --retry 3 \
  --output "$ARCHIVE" "$DOWNLOAD_URL"

# Tệp phải tồn tại và không rỗng.
test -s "$ARCHIVE"
ls -lh "$ARCHIVE"
~~~

Ví dụ dùng tên tệp lưu cục bộ <code>nexus-official.tar.gz</code> để các lệnh phía dưới thống nhất; tên này **không phải tên release chính thức**. Nếu bản phân phối được cung cấp ở định dạng khác, chẳng hạn <code>.zip</code> hoặc archive với cấu trúc khác, phải dùng cách kiểm tra/giải nén thích hợp theo tài liệu của release đó.

**Không thêm <code>-k</code>/<code>--insecure</code> cho <code>curl</code>.** Lựa chọn đó bỏ qua bước xác minh chứng chỉ TLS. Nếu máy thiếu CA tin cậy hoặc dùng proxy TLS trong doanh nghiệp, sửa cấu hình CA/proxy một cách có kiểm soát rồi tải lại.

Kiểm tra sơ bộ định dạng file mà không chạy chương trình:

~~~bash
file "$ARCHIVE"
tar -tzf "$ARCHIVE" | head -n 30
~~~

Kết quả kỳ vọng là một archive tar/gzip đọc được, liệt kê cây thư mục hợp lý của bản phân phối. **Giải nén chỉ sau khi kiểm tra toàn vẹn và nguồn gốc đạt yêu cầu**. Lệnh liệt kê archive không tự thay thế phép xác minh SHA-256/chữ ký.

## 6. Xác minh SHA-256 đúng cách

### Cách 1 — Đối chiếu bằng mắt và lưu bằng chứng

Trên Linux:

~~~bash
sha256sum "$ARCHIVE"
~~~

Kết quả có dạng:

~~~text
<64-ky-tu-hex-do-cong-cu-tinh>  /home/user/nexus-downloads/nexus-official.tar.gz
~~~

Sao chép chuỗi 64 ký tự vừa tính, đối chiếu **toàn bộ** với SHA-256 được Sonatype công bố cho **đúng tệp và đúng release**. Nếu sai một ký tự, không giải nén và không thử chạy gói. Kiểm tra lại tên file/version, quá trình tải, checksum tham chiếu rồi tải lại từ nguồn hợp lệ.

### Cách 2 — Dùng lệnh kiểm tra tự động

Nếu đã lấy **giá trị tham chiếu chính thức**, có thể nhập thủ công để kiểm tra và tạo trạng thái thành công/thất bại:

~~~bash
# Dán giá trị SHA-256 của đúng artifact từ Sonatype.
read -r -p 'SHA-256 tham chiếu (64 ký tự hex): ' EXPECTED_SHA256

printf '%s  %s\n' "$EXPECTED_SHA256" "$ARCHIVE" | sha256sum --check -
~~~

Khi khớp, công cụ báo <code>OK</code> và exit code bằng 0. Khi không khớp, công cụ báo <code>FAILED</code> và trả exit code khác 0. Trong script CI, cần **dừng pipeline** nếu checksum thất bại, ví dụ:

~~~bash
printf '%s  %s\n' "$EXPECTED_SHA256" "$ARCHIVE" | sha256sum --check - \
  || { echo 'Checksum sai: dừng cài đặt' >&2; exit 1; }
~~~

Không dùng một checksum cố định trong tài liệu này: mỗi bản phát hành hoặc artifact khác có thể có SHA-256 khác nhau. Nếu Sonatype cung cấp file checksum theo định dạng tương thích với <code>sha256sum --check</code>, có thể sử dụng file đó sau khi xác nhận nó tương ứng đúng tên và byte của gói đã tải.

### Trên macOS và Windows

Một máy macOS có thể tính cùng giá trị bằng:

~~~bash
shasum -a 256 /path/to/nexus-package.tar.gz
~~~

PowerShell trên Windows:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Downloads\nexus-package.tar.gz'
~~~

Những lệnh trên dùng để **xác minh tệp đã tải**, không hàm ý mọi bản Nexus đều hỗ trợ cài native trên macOS hoặc Windows. Nền tảng được hỗ trợ phải kiểm tra theo tài liệu release.

### Nếu có chữ ký số

Một số kênh phần mềm công bố chữ ký tách rời. **Chỉ khi release thực sự có file chữ ký và Sonatype công bố hướng dẫn cùng khóa công khai tương ứng**, có thể xác minh theo mô hình:

~~~bash
# Chỉ là cú pháp mẫu; file .asc phải được Sonatype công bố cho gói này.
gpg --verify /path/to/official-package.tar.gz.asc "$ARCHIVE"
~~~

Cần đối chiếu fingerprint khóa ký với thông tin tin cậy được công bố chính thức. Thông báo chữ ký hợp lệ cho một khóa **không đủ** nếu chưa xác minh khóa đó có đúng của nhà phát hành hay không. Nếu hãng không cung cấp chữ ký cho bản đang dùng, không tự suy ra tên file <code>.asc</code> hoặc tự tạo khóa để hợp thức hóa gói.

## 7. Giải nén archive và tách người dùng dịch vụ

Các bước dưới đây minh họa cài mới trên Linux sử dụng cấu trúc archive thường gặp của Nexus Repository 3. **Chỉ tiến hành khi kiểm tra tải xuống ở phần trên đã đạt**.

### Bước 1 — Tạo tài khoản chạy dịch vụ

Trên bản phân phối Linux có <code>groupadd</code>/<code>useradd</code> và đường dẫn <code>nologin</code> tương ứng:

~~~bash
# Chỉ tạo một lần trên máy cài mới.
sudo groupadd --system nexus
sudo useradd --system --gid nexus \
  --home-dir /var/lib/nexus --shell /usr/sbin/nologin nexus
sudo install -d -o nexus -g nexus -m 0750 /var/lib/nexus
~~~

Nếu tài khoản hoặc nhóm đã tồn tại, **xác nhận UID/GID và quyền hiện hữu** rồi điều chỉnh có chủ đích; không chạy lại các lệnh tạo tài khoản một cách mù quáng. Một số distro có <code>/sbin/nologin</code> thay cho <code>/usr/sbin/nologin</code>.

### Bước 2 — Giải nén vào thư mục ứng dụng

~~~bash
sudo install -d -m 0755 /opt/sonatype
sudo tar -xzf "$ARCHIVE" -C /opt/sonatype
sudo ls -la /opt/sonatype
~~~

Kiểm tra tên và cấu trúc thực tế sau giải nén. Với nhiều bản phân phối Nexus 3, archive tạo thư mục <code>nexus-3.x.y-...</code> chứa <code>bin/nexus</code>, bên cạnh thư mục dữ liệu <code>sonatype-work</code>. **Không giả định tên thư mục version là một chuỗi cố định**.

Sau khi xác nhận đường dẫn ứng dụng từ kết quả giải nén:

~~~bash
# Nhập ví dụ: /opt/sonatype/nexus-3.x.y-z
# Phải thay bằng tên thư mục THỰC TẾ đã giải nén.
read -r -p 'Thư mục ứng dụng Nexus (đường dẫn tuyệt đối): ' NEXUS_APP_DIR
test -x "$NEXUS_APP_DIR/bin/nexus"

sudo ln -s "$NEXUS_APP_DIR" /opt/sonatype/nexus
sudo install -d -o nexus -g nexus -m 0750 \
  /opt/sonatype/sonatype-work/nexus3
sudo chown -R nexus:nexus "$NEXUS_APP_DIR" \
  /opt/sonatype/sonatype-work
~~~

Lệnh <code>ln -s</code> dành cho **máy cài mới chưa tồn tại** <code>/opt/sonatype/nexus</code>. Trong bài toán nâng cấp, phải quản lý symlink, tắt dịch vụ và backup theo quy trình nâng cấp của nhà cung cấp; không ghi đè vào dữ liệu cũ.

Nếu data directory của release đã chọn nằm ở vị trí khác, cần điều chỉnh vị trí và quyền sở hữu phù hợp với cấu hình của release đó. **Không để database/blob store nằm trên lớp filesystem tạm của container hoặc phân vùng dễ bị xóa khi thay gói ứng dụng.**

### Bước 3 — Kiểm tra Java và cấu hình runtime

Tùy bản phân phối, Nexus có thể sử dụng runtime đi kèm hoặc yêu cầu Java phù hợp từ hệ điều hành. Trước khi chạy:

~~~bash
java -version
ls -l /opt/sonatype/nexus/bin/nexus
ls -l /opt/sonatype/nexus/bin/nexus.vmoptions
~~~

Nếu <code>java</code> không có trong PATH, **đó chưa chắc là lỗi** khi gói cung cấp JDK riêng. Hãy đối chiếu yêu cầu của phiên bản và cơ chế chọn runtime trong tài liệu chính thức. Không ép Nexus sử dụng JDK mới nhất theo thói quen khi tài liệu yêu cầu phiên bản cụ thể.

Các tham số JVM heap, cấu hình cổng HTTP, kết nối database và vị trí data directory cần được quản lý theo hướng dẫn của đúng release. Tránh chỉnh đồng loạt mọi thông số mà chưa đánh giá RAM, I/O và định dạng blob store thực tế.

## 8. Khởi động thử và tạo dịch vụ systemd

### Khởi động foreground để quan sát

Trong môi trường thử nghiệm, chạy bằng user dịch vụ:

~~~bash
sudo -u nexus /opt/sonatype/nexus/bin/nexus run
~~~

Lệnh <code>run</code> giữ dịch vụ ở foreground ở các bản Nexus hỗ trợ chế độ này, giúp quan sát thông báo khởi động và dừng có kiểm soát. Lần đầu chạy có thể cần thời gian tạo thư mục dữ liệu và khởi tạo database. Chỉ kết luận dịch vụ hoạt động sau khi kiểm tra endpoint và log. Nếu gặp lỗi quyền ghi, Java/runtime hoặc DB, sửa nguyên nhân rồi thử lại.

### Cấu hình systemd minh họa

Trên hệ điều hành dùng systemd, có thể áp dụng một unit theo mẫu sau khi đã xác minh đường dẫn và chế độ chạy được hỗ trợ:

~~~ini
[Unit]
Description=Sonatype Nexus Repository
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=nexus
Group=nexus
WorkingDirectory=/opt/sonatype/nexus
ExecStart=/opt/sonatype/nexus/bin/nexus run
Restart=on-failure
RestartSec=10
TimeoutStopSec=120
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
~~~

Lưu nội dung trên tại <code>/etc/systemd/system/nexus.service</code> bằng quyền quản trị rồi thực hiện:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now nexus
sudo systemctl status nexus --no-pager
sudo journalctl -u nexus -n 100 --no-pager
~~~

Mẫu này áp dụng cho kiểu chạy foreground qua <code>bin/nexus run</code>. Nếu tài liệu release cung cấp unit hoặc phương thức khởi động khác, hãy dùng phương thức được hỗ trợ thay vì sao chép nguyên xi. **Không đồng thời chạy bản foreground thủ công và systemd trên cùng data directory**, vì hai tiến trình có thể tranh chấp cổng hoặc tài nguyên dữ liệu.

## 9. Kiểm tra sau cài đặt: dịch vụ, truy cập, dữ liệu

### Kiểm tra HTTP trên máy chủ

Nexus Repository 3 thường dùng cổng HTTP <code>8081</code> trong cấu hình ví dụ/mặc định. Trên máy chủ, có thể thử:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  http://127.0.0.1:8081/
~~~

Kết quả phải có phản hồi HTTP từ dịch vụ. Mã <code>200</code>, điều hướng đăng nhập hoặc trạng thái yêu cầu xác thực có thể khác nhau theo endpoint, phiên bản và cấu hình; **không coi mọi mã khác 200 là dịch vụ hỏng**. Lỗi kết nối, timeout hoặc <code>000</code> thường cần kiểm tra xem Nexus đã lắng nghe cổng, khởi động hoàn tất hay chưa.

Khi triển khai production, nên để traffic bên ngoài đi qua **HTTPS** qua reverse proxy/load balancer theo thiết kế bảo mật. Hạn chế truy cập trực tiếp đến cổng quản trị từ mạng công cộng. Cần cấu hình đúng URL công khai, forward headers và endpoint connector cho Docker nếu dùng registry.

### Kiểm tra trạng thái trong UI

Sau khi mở giao diện từ mạng quản trị được phép:

1. Xác nhận trang Nexus Repository tải được và phiên bản hiển thị đúng bản đã chọn.
2. Hoàn tất thiết lập tài khoản quản trị ban đầu. Trong nhiều bản Nexus 3, mật khẩu khởi tạo được ghi vào tệp <code>admin.password</code> trong **data directory**; xác định vị trí thực tế từ log/hướng dẫn release. **Không gửi hoặc in mật khẩu ra log CI và không đưa vào Git**.
3. Đổi mật khẩu ban đầu và thiết lập xác thực, quyền truy cập phù hợp, tắt khả năng truy cập không cần thiết.
4. Kiểm tra mục quản lý repository và blob stores; xác nhận dữ liệu được ghi vào storage bền vững.
5. Kiểm tra log khởi động và các task nền quan trọng, tránh chỉ dựa vào biểu tượng “running”.

### Kiểm tra khả năng phục vụ artifact

Một bước smoke test phù hợp là tạo một hosted repository thử nghiệm qua UI/API được hỗ trợ, sau đó dùng tài khoản có quyền phù hợp upload một artifact mẫu nhỏ và tải lại qua **endpoint repository**. So sánh checksum file tải về với file nguồn. Đây là bằng chứng rằng đường đi qua **ứng dụng Nexus → metadata DB → blob store → client** hoạt động.

Với các định dạng Maven, npm và Docker, cách upload/download và cách xác thực khác nhau. Không dùng đường dẫn Maven để thử thay cho Docker registry endpoint. Nên kiểm tra định dạng mà pipeline thực tế sẽ sử dụng.

## 10. Bảo vệ bản cài và chuẩn bị vận hành

Sau khi cài từ nguồn tin cậy, tính toàn vẹn vẫn cần được bảo vệ trong vận hành:

| Hạng mục | Thiết lập và lý do |
|---|---|
| Tài khoản hệ thống | Nexus chạy bằng user dịch vụ có quyền tối thiểu, chỉ ghi vào vị trí dữ liệu và thư mục cần thiết |
| Quyền quản trị UI/API | Thay credential khởi tạo, phân quyền theo vai trò; tài khoản CI/CD dùng token hoặc secret riêng |
| Mạng | Đưa giao diện và API qua TLS; giới hạn cổng quản trị; cấp quyền riêng cho các Docker connector nếu có |
| Dữ liệu bền vững | Đặt database và blob store trên volume/backend được hỗ trợ, giám sát dung lượng và I/O |
| Backup | Sao lưu nhất quán metadata DB, blob store, cấu hình và secret; kiểm thử restore |
| Phiên bản | Theo dõi security advisory, release notes và kế hoạch nâng cấp định kỳ |
| Artifact | Tạo hosted/proxy/group phù hợp, kiểm soát redeploy, cleanup và retention tránh xóa bản còn cần rollback |
| CI/CD | Dùng HTTPS và secret store; tránh credentials hard-code; xác minh digest/checksum artifact xuất bản |

**Không chỉnh sửa hoặc xóa trực tiếp tệp blob/database** để “dọn sạch” sau khi cài. Quản trị repository, cleanup, repair và backup phải theo công cụ/tác vụ được Sonatype hỗ trợ cho phiên bản đó.

### Vì sao backup sớm quan trọng?

Trong một lần cài mới, có thể tạm xem source code và cấu hình thử nghiệm là thứ có thể làm lại. Nhưng khi Nexus đã trở thành điểm lưu artifact của CI/CD, mất DB hoặc blob store có thể khiến bản release đã kiểm thử **không thể tải lại để triển khai hay rollback**.

Ngay sau khi tạo các repository dùng thật, cần xác lập **RPO** (mức mất dữ liệu cho phép) và **RTO** (thời gian khôi phục mong muốn). Backup phải bao phủ cả metadata lẫn payload và các cấu hình ngoài ứng dụng, đồng thời được kiểm thử restore tại môi trường độc lập.

## 11. Sự cố thường gặp khi tải và cài đặt

| Biểu hiện | Nguyên nhân có thể | Cách xử lý có kiểm soát |
|---|---|---|
| <code>curl</code> lỗi chứng chỉ TLS | CA chưa tin cậy, proxy thay chứng chỉ, cấu hình DNS hoặc thời gian hệ thống | Kiểm tra hostname, chuỗi CA, ngày giờ, cấu hình proxy; không dùng <code>--insecure</code> |
| Checksum báo <code>FAILED</code> | Tải thiếu, tải nhầm bản, tham chiếu checksum sai hoặc tệp bị thay đổi | Dừng cài, xác nhận URL/version và digest chính thức, xóa bản lỗi và tải lại |
| <code>tar</code> báo lỗi giải nén | File không phải tar.gz, tệp hỏng hoặc archive sai nền tảng | Dùng <code>file</code>, <code>tar -tzf</code>, đối chiếu checksum trước khi giải nén |
| <code>Permission denied</code> khi ghi log/blob | User dịch vụ không có quyền hoặc volume mount bị read-only | Kiểm tra UID/GID, filesystem/volume, đường dẫn data và quyền ghi |
| <code>bin/nexus</code> không chạy | Sai path, thiếu quyền thực thi, Java/JDK không tương thích | Kiểm tra cấu trúc archive và yêu cầu runtime của release |
| UI không kết nối được | Quá trình khởi động chưa xong, sai port, firewall hoặc reverse proxy | Xem <code>journalctl</code>/log, kiểm tra cổng lắng nghe và truy cập localhost |
| Truy cập UI được nhưng upload lỗi | Quyền repository, cấu hình hosted, storage đầy, DB/blob bị lỗi | Xem HTTP status, log, quyền account, dung lượng và trạng thái DB/blob |
| Cài lại nhưng mất repository và artifact | Xóa/thay data directory hoặc mount sai volume | Dừng thay đổi, xác định data path và khôi phục từ backup nhất quán |
| Chạy thêm instance rồi phát sinh lỗi | Hai tiến trình cùng dùng cổng hoặc data directory; triển khai nhiều node sai cách | Kiểm tra tiến trình/unit; chỉ triển khai HA theo kiến trúc được hỗ trợ |

Không nên phản ứng với lỗi khởi động bằng cách xóa thư mục <code>db</code>, <code>blobs</code> hoặc dữ liệu hệ thống. Trước tiên cần giữ log và xác định nguyên nhân, đặc biệt khi đã có artifact production.

## 12. Tình huống thực hành: kiểm tra một bản phân phối trước khi mở cho CI/CD

**Bối cảnh:** Một nhóm DevOps chuẩn bị đưa Nexus Repository vào hệ thống build Java, npm và Docker. Kỹ sư nhận được một tệp archive từ người khác chuyển qua chat và một SHA-256 được ghi trong cùng tin nhắn. Tên file trông giống Nexus Repository 3 nhưng không có đường dẫn phát hành.

**Cách xử lý:**

1. Truy cập kênh Sonatype chính thức để xác định release mục tiêu, hệ điều hành, kiến trúc và yêu cầu runtime/DB. Ghi lại URL và thông tin phiên bản.
2. Tải trực tiếp gói phù hợp qua HTTPS từ liên kết chính thức, không dựa vào file đính kèm chat chưa rõ nguồn.
3. Lấy checksum được hãng công bố cho đúng gói nếu có; đối chiếu với <code>sha256sum</code> của file cục bộ. Nếu hãng phát hành chữ ký, kiểm tra cả chữ ký với fingerprint khóa được xác minh.
4. Chỉ giải nén sau khi nguồn và toàn vẹn đạt yêu cầu; kiểm tra thư mục chương trình và vùng dữ liệu sẽ được mount.
5. Chạy Nexus bằng service user, truy cập localhost, hoàn tất thiết lập ban đầu, tạo repository thử nghiệm và tải lại artifact để so checksum.
6. Xác nhận đã lập kế hoạch backup, giới hạn quyền, bật TLS tại điểm truy cập bên ngoài và chuẩn bị cấu hình pipeline CI/CD.

**Tiêu chí hoàn thành:**

- Có bằng chứng về **nguồn tải, phiên bản, kiến trúc và kết quả kiểm tra SHA-256/chữ ký áp dụng**.
- Nexus khởi động được bằng tài khoản dịch vụ có quyền phù hợp.
- Dữ liệu nằm trên storage bền vững; xác định được database, blob store và vị trí backup.
- Có thể tải artifact qua endpoint Nexus và xác minh byte nội dung.
- Không có credential quản trị hoặc URL nội bộ chứa secret trong báo cáo kiểm tra.

## 13. Câu hỏi tự kiểm tra

1. Vì sao không thể dùng kích thước tệp hoặc tên version để khẳng định bản phân phối Nexus chưa bị sửa?
2. Kiểm tra SHA-256 từ một file checksum lấy chung với archive ở nguồn không tin cậy còn thiếu yếu tố nào?
3. Nếu <code>sha256sum --check</code> trả <code>FAILED</code>, có nên thử giải nén để xem “chạy được hay không”? Vì sao?
4. Khi cài từ archive, đâu là sự khác nhau giữa thư mục ứng dụng và data directory?
5. Vì sao việc chạy Nexus bằng user <code>root</code> và mở trực tiếp cổng quản trị ra Internet làm tăng rủi ro?
6. Khi UI mở được nhưng Maven upload thất bại, cần kiểm tra những điểm nào ngoài tiến trình ứng dụng?
7. Vì sao chỉ backup tệp chương trình không đủ để khôi phục các bản phát hành đã lưu trên Nexus?

## 14. Tóm tắt

Quy trình cài Nexus Repository có thể chia thành chuỗi **chọn đúng release → tải từ kênh Sonatype → kiểm tra toàn vẹn/xác thực → giải nén → cấu hình user và storage → khởi động → xác minh upload/download → chuẩn bị bảo mật và backup**.

Điểm kiểm soát quan trọng nhất trước khi chạy bất kỳ tệp nào là **xác minh nguồn và nội dung bản phân phối**. SHA-256 chỉ hữu ích khi có giá trị tham chiếu đáng tin cậy; chữ ký số chỉ có giá trị xác thực nhà phát hành khi khóa ký được kiểm chứng. Sau cài đặt, một Nexus được coi là sẵn sàng phục vụ build và phát hành khi ứng dụng phản hồi ổn định, dữ liệu được lưu bền vững, quyền truy cập được kiểm soát và các artifact có thể được tải lại nguyên vẹn.
