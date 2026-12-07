# Cài đặt InfluxDB bằng binary hoặc gói hệ điều hành

> **Chương:** Cài đặt và công cụ  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Mục tiêu:** Cài InfluxDB theo đúng thế hệ, hiểu khi nào nên chọn binary độc lập hoặc gói DEB/RPM, kiểm tra dịch vụ và dữ liệu ghi thử; chuẩn bị cấu hình để tiếp tục học measurement/table, tags, fields, timestamp, InfluxQL/Flux/SQL, Telegraf, retention, cảnh báo và vận hành.

## 1. Vì sao phải chọn thế hệ InfluxDB trước khi tải?

Tên “InfluxDB” chỉ một **họ sản phẩm qua nhiều thế hệ**, không phải một bộ lệnh cài đặt giống nhau. Chọn nhầm gói dễ dẫn đến lỗi cấu hình và truy vấn dù tiến trình đã chạy thành công. Ví dụ: lệnh `influx` thường là CLI của 1.x/2.x, còn `influxdb3` là CLI của InfluxDB 3; Flux được dùng trong 2.x, **không phải** ngôn ngữ truy vấn của InfluxDB 3.

| Thành phần | InfluxDB 1.x OSS | InfluxDB 2.x OSS (TSM) | InfluxDB 3 Core |
|---|---|---|---|
| Tiến trình server | `influxd` | `influxd` | `influxdb3 serve` |
| CLI phổ biến | `influx` (InfluxQL shell) | `influx` phiên bản 2.x, có thể cần cài riêng | `influxdb3` tích hợp các lệnh quản trị và truy vấn |
| Cổng HTTP mặc định thường gặp | **8086** | **8086** | **8181** |
| Tổ chức dữ liệu | Database + retention policy | Organization + bucket | Database + table |
| Query chính | InfluxQL | Flux; InfluxQL nếu cấu hình chế độ tương thích tương ứng | SQL và InfluxQL; không hỗ trợ Flux |
| Hình thức cài đặt | DEB/RPM, tarball binary trên nền tảng được phát hành | DEB/RPM, tarball binary trên nền tảng được phát hành | Binary/installer của InfluxDB 3 Core; sự hiện diện gói OS phải xác nhận ở trang phân phối của đúng bản |
| Khởi tạo sau khi cài | Cấu hình database, user và auth | Setup user/org/bucket/token lần đầu | Chạy server với node ID và storage; tạo token/database theo CLI 3.x |

**Phạm vi ví dụ:** môi trường Linux x86_64 (amd64) có systemd; các câu lệnh shell dùng cú pháp Bash. Với Linux ARM64, macOS, Windows/WSL hoặc bản Enterprise/Cloud, phải chọn artifact và hướng dẫn tương ứng. Phiên bản patch, cách đóng gói và endpoint quản trị có thể thay đổi; vì thế các bước dùng biến `VERSION` hoặc `ARTIFACT_URL` khi cần thay bằng đường dẫn **thực tế của trang phát hành chính thức**.

Bài này tập trung cài đặt **binary hoặc gói hệ điều hành**. Container, Kubernetes, managed Cloud và backup/HA là những chủ đề triển khai khác; đừng suy ra một bản lab đơn nút đã sẵn sàng production.

## 2. Chọn binary hay gói hệ điều hành?

| Tiêu chí | Binary/tarball | Gói DEB/RPM hoặc repository APT/DNF |
|---|---|---|
| Cách phân phối | Giải nén, đặt binary vào thư mục xác định | Trình quản lý gói cài file thực thi, metadata và có thể kèm service/config |
| Khi phù hợp | Lab, môi trường không muốn thêm repo, cần kiểm soát chính xác vị trí hoặc chạy nhiều phiên bản thử nghiệm | Máy Linux chạy dài hạn, dùng systemd, chuẩn hóa inventory, tự động hóa quản lý gói |
| Quản lý version | Chủ động tải/đặt binary của từng bản | Quản lý version qua tên package và chính sách repo |
| Khởi chạy cùng hệ thống | Thường phải tự tạo unit systemd hoặc quản lý tiến trình | Nhiều package cung cấp unit systemd; **phải kiểm tra tên unit thực tế** |
| Nơi lưu dữ liệu | Do tham số/cấu hình và user chạy quyết định | Thường có đường dẫn mặc định; cần kiểm tra config và quyền |
| Nâng cấp/gỡ cài | Tự thay binary, bảo toàn data dir/config, quản lý rollback | Dùng APT/DNF/RPM, vẫn cần backup và kiểm tra migration |
| Rủi ro thường gặp | Binary sai kiến trúc, thư viện thiếu, chạy nhầm tài khoản root, mất dữ liệu do chọn thư mục tạm | Repo sai thế hệ, tự nâng major version, service tên khác kỳ vọng, ghi đè config |

**Khuyến nghị khởi đầu:** với Linux server tiêu chuẩn và gói chính thức cho đúng thế hệ, dùng package manager giúp dễ quản lý vòng đời. Với InfluxDB 3 Core, nếu bản phân phối đang chọn cung cấp binary/installer chính thức nhưng chưa cung cấp gói distro phù hợp, cài binary và tạo systemd unit riêng. Đừng giả định mọi thế hệ đều có cùng tên package.

## 3. Preflight: xác nhận hệ điều hành, kiến trúc và quyền

Trên máy đích, thực hiện các lệnh chỉ đọc:

```bash
cat /etc/os-release
uname -s
uname -m
getconf LONG_BIT
command -v systemctl
id
df -h
free -h
```

Giải thích:

- `uname -m` trả về `x86_64` thường tương ứng artifact `amd64`; `aarch64` thường tương ứng `arm64`. Không chạy binary ARM64 trên x86_64 hoặc ngược lại.
- `/etc/os-release` xác định distro và version để chọn gói đúng: Debian/Ubuntu thường dùng DEB/APT; RHEL/Rocky/Alma/Fedora thường dùng RPM/DNF.
- Distro dùng glibc, musl hoặc thư viện hệ thống khác nhau có thể yêu cầu artifact khác nhau; **không** suy ra tương thích chỉ từ kiến trúc CPU.
- `systemctl` cho biết công cụ systemd có trên máy; máy container/WSL không bật systemd có thể phải quản lý process bằng cách khác.
- `df -h` và `free -h` giúp phát hiện thiếu dung lượng/RAM; mức tài nguyên tối thiểu còn phụ thuộc ingest rate, cardinality, query và bản engine.

Kiểm tra cổng thường dùng:

```bash
sudo ss -lntp | grep -E ':8086|:8181' || true
```

Cổng đang được dùng chưa chắc là InfluxDB: kiểm tra PID/process trước khi đổi config. Nếu máy đã có InfluxDB, đọc phiên bản từ binary đang chạy và biết rõ data dir trước khi cài bản khác; đừng dùng cùng một thư mục dữ liệu cho hai thế hệ.

### 3.1. Những thông tin cần ghi vào phiếu triển khai

| Trường | Ví dụ | Lý do |
|---|---|---|
| Engine | InfluxDB 3 Core hoặc 2.x OSS | Quyết định lệnh, storage và query |
| Bản phát hành | Phiên bản xác định từ artifact chính thức | Lặp lại được và tránh vô tình nhảy major |
| OS/architecture | Ubuntu x86_64 | Chọn tarball/DEB đúng |
| Bind address | `127.0.0.1:8181` trong lab nếu cấu hình được | Hạn chế bề mặt truy cập |
| User chạy dịch vụ | `influxdb3` hoặc `influxdb` | Không chạy root khi không cần |
| Data dir | `/var/lib/influxdb3` | Bền vững qua restart |
| Port, TLS, auth | Cổng và cơ chế phù hợp bản | Kết nối và bảo mật |
| Nguồn artifact và checksum | Trang InfluxData + SHA-256 đã kiểm | Truy vết tính toàn vẹn |
| Backup/rollback | Snapshot trước nâng cấp | Bảo vệ dữ liệu |

## 4. Tải binary từ nguồn chính thức, kiểm tra rồi giải nén

Luồng chung áp dụng cho tarball của 1.x, 2.x hoặc 3 Core, với tên file khác nhau. Lấy **URL đúng hệ điều hành, kiến trúc và phiên bản** từ trang phát hành chính thức của InfluxData: <https://www.influxdata.com/downloads/> hoặc trang Install của dòng sản phẩm.

### 4.1. Quy trình shell có kiểm chứng artifact

Ví dụ sau **cố ý dùng biến đầu vào** để không ghim một số phiên bản/URL có thể lỗi thời:

```bash
# Bash/Linux. Thay URL và SHA256 bằng giá trị công bố cho artifact ĐÚNG bản.
ARTIFACT_URL='https://<official-influxdata-download-url>/<artifact>.tar.gz'
EXPECTED_SHA256='<64-hex-digits-from-official-checksum>'
ARCHIVE='influxdb-release.tar.gz'

curl --fail --location --show-error \
  --output "$ARCHIVE" "$ARTIFACT_URL"

# So sánh hash tải về với checksum lấy từ kênh phát hành đáng tin cậy.
printf '%s  %s\n' "$EXPECTED_SHA256" "$ARCHIVE" | sha256sum --check -

# Chỉ giải nén khi checksum PASS.
mkdir -p ./influxdb-extracted
tar -tzf "$ARCHIVE" | head -n 20
tar -xzf "$ARCHIVE" -C ./influxdb-extracted
```

Nếu trang phát hành có **checksum file** hoặc **chữ ký PGP**, kiểm tra đúng file và fingerprint/khóa đã xác nhận từ kênh chính thức. SHA-256 giúp phát hiện sai khác so với checksum; **không** chứng minh nguồn đáng tin nếu checksum cũng lấy từ nơi không tin cậy. Không chạy ngay một script tải về qua `curl | sh` trước khi kiểm tra nội dung và nguồn của nó.

**Không chạy nguyên ví dụ với dấu `<...>`:** các giá trị trên là placeholder, phải được thay bằng URL/checksum thật. Kiểm tra exit code: nếu `sha256sum --check` không PASS thì dừng, tải lại và xác minh nguồn.

### 4.2. Xác định đường dẫn binary thực tế trong tarball

Cấu trúc thư mục bên trong archive **khác nhau theo thế hệ/bản phát hành**. Tìm binary trong thư mục vừa giải nén:

```bash
find ./influxdb-extracted -type f \
  \( -name 'influxd' -o -name 'influx' -o -name 'influxdb3' \) \
  -print
```

Sau khi xác định đúng file cần dùng và thử version, có thể dùng:

```bash
# Ví dụ nguyên tắc: thay đường dẫn bằng file thực tế vừa tìm.
sudo install -m 0755 \
  /absolute/path/to/extracted/influxd \
  /usr/local/bin/influxd

command -v influxd
influxd version
```

Với 3 Core, file server/CLI có tên `influxdb3`, ví dụ cài vào `/usr/local/bin/influxdb3` rồi xác minh:

```bash
# Thay /absolute/path/to/extracted/influxdb3 bằng binary đã xác nhận.
sudo install -m 0755 \
  /absolute/path/to/extracted/influxdb3 \
  /usr/local/bin/influxdb3

command -v influxdb3
influxdb3 --version
influxdb3 serve --help
```

**Kiểm tra trước khi chạy:** nếu máy đã có binary trùng tên trong `/usr/bin` hoặc `/usr/local/bin`, `command -v` và `type -a` giúp phát hiện đang gọi bản nào. Không ghi đè một binary đang phục vụ production khi chưa có cửa sổ nâng cấp và phương án rollback. Trong môi trường lab có thể đặt đường dẫn version hóa, chẳng hạn `/opt/influxdb3/<version>/bin`, rồi chọn executable rõ ràng trong systemd.

### 4.3. Binary không mặc định bằng dịch vụ tự khởi động

Giải nén/copy binary mới chỉ làm lệnh **có thể chạy được**. Nó chưa tạo user chạy service, data dir bền vững, unit systemd, bảo mật API hoặc backup. Vì thế gói hệ điều hành thường thuận tiện hơn với bản có packaging chính thức. Với binary, phải hoàn thiện vòng đời dịch vụ ở mục 6.

## 5. Cài bằng gói DEB trên Debian/Ubuntu

Với 1.x và 2.x, trang phát hành chính thức cung cấp gói DEB cho những nền tảng được hỗ trợ. **Package name là điểm phân biệt quan trọng**:

- InfluxDB **1.x** thường dùng package `influxdb`.
- InfluxDB **2.x** dùng package `influxdb2`; CLI `influx` 2.x có thể là gói/artifact riêng tùy bản và distro.
- InfluxDB **3 Core**: không tự giả định có gói `influxdb3` trên mọi distro; xem mục Install của đúng phiên bản. Nếu chỉ có binary/installer, dùng cách ở mục 4 và 6.

### 5.1. Cài trực tiếp một DEB đã tải và kiểm tra checksum

Đây là ví dụ **InfluxDB 2.x**, giả định bạn đã tải gói DEB chính thức đúng bản vào thư mục hiện tại:

```bash
# Thay tên gói bên dưới bằng file .deb thực sự tải từ InfluxData.
ls -lh ./influxdb2_*.deb

# APT có thể xử lý dependency cho gói local.
sudo apt install ./influxdb2_<version>_amd64.deb

# Kiểm tra package và binary sau khi cài.
dpkg-query -W influxdb2
command -v influxd
influxd version
```

Với 1.x, file/gói thường mang tên `influxdb`, thay đúng theo artifact đã tải:

```bash
# Chỉ áp dụng khi chủ động cài InfluxDB 1.x có gói tương thích.
sudo apt install ./influxdb_<version>_amd64.deb
dpkg-query -W influxdb
influxd version
```

**Lưu ý:** shell sẽ coi tên chứa ký tự `<version>` là cú pháp đặc biệt nếu chạy nguyên văn. Hãy **thay bằng tên file thật** trước khi chạy. Cách cài gói local không tự bảo đảm file an toàn: phải kiểm tra nguồn và checksum/signature trước đó.

### 5.2. Dùng APT repository cho cập nhật được quản lý

Nếu tổ chức muốn cập nhật thông qua APT, chỉ dùng repository và khóa ký từ **hướng dẫn Install của bản đang chọn**. Quy trình quản trị gồm:

1. Kiểm tra URL repo thuộc InfluxData và lấy GPG public key theo tài liệu hiện hành.
2. Xác minh fingerprint khóa với thông tin công bố độc lập trên kênh chính thức.
3. Lưu khóa vào `/etc/apt/keyrings/` và cấu hình source với `signed-by=...`.
4. Chạy `sudo apt update`, kiểm tra `apt-cache policy influxdb2` (với bản 2.x) để chắc chắn origin và version.
5. Chỉ cài `sudo apt install influxdb2` khi candidate là đúng **thế hệ/phiên bản**. Pin/hold version theo chính sách release của hệ thống.

Ví dụ kiểm tra sau khi **repo chính thức đã được cấu hình**:

```bash
sudo apt update
apt-cache policy influxdb2
sudo apt install influxdb2
dpkg-query -W influxdb2
```

Không chép source-list, khóa GPG hoặc repository dành cho một dòng sản phẩm/OS khác. Không sử dụng `apt-key` cũ để thêm khóa một cách toàn cục; ưu tiên cách `signed-by` được hướng dẫn cho distro đang dùng.

**Không được nhầm package `influxdb` và `influxdb2`**, hoặc để dependency resolver tự gỡ bản đang chạy khi cố cài song song. Nếu cần so sánh nhiều thế hệ, dùng máy ảo/container hoặc instance/data directory độc lập.

## 6. Cài RPM trên RHEL/Rocky/Alma/Fedora

Tương tự DEB, dùng gói RPM do InfluxData công bố cho đúng distro/kiến trúc hoặc repository DNF đã xác minh. Gói 1.x và 2.x có tên riêng; không đoán tên bản Core 3.

Ví dụ **InfluxDB 2.x** sau khi đã xác minh file RPM tải về:

```bash
# Đổi tên placeholder thành tên RPM thực tế.
sudo dnf install ./influxdb2-<version>.x86_64.rpm

rpm -qi influxdb2
command -v influxd
influxd version
```

Trên hệ thống chỉ có `yum`, dùng trình quản lý phù hợp bản hệ điều hành; không cài thêm công cụ chỉ để chạy nguyên văn một câu lệnh. Với repository chính thức đã cấu hình, kiểm tra:

```bash
sudo dnf info influxdb2
sudo dnf list --installed influxdb2
```

**Trước khi cài**, cần xác nhận gói ký bởi khóa đúng nguồn. Lệnh `rpm -K ./file.rpm` hữu ích khi đã import đúng khóa ký, nhưng dấu “OK” chỉ có ý nghĩa nếu bạn tin cậy khóa đã xác minh. Nếu bị xung đột package/SELinux/service, xem log và chính sách distro; tránh tắt SELinux hoặc firewall toàn cục để “cho chạy nhanh”.

## 7. Khởi chạy và quản lý systemd

### 7.1. Gói 1.x/2.x: tìm unit thật, đừng đoán tên

Ở nhiều gói InfluxDB, systemd unit có tên `influxdb.service`, nhưng **không** nên coi đây là tên bất biến của mọi package/phiên bản. Sau khi cài:

```bash
systemctl list-unit-files 'influx*'
systemctl list-units --all 'influx*'
```

Nếu máy có unit `influxdb.service` như trong ví dụ:

```bash
sudo systemctl enable --now influxdb
sudo systemctl status influxdb --no-pager
sudo journalctl -u influxdb -b --no-pager -n 80
systemctl cat influxdb
```

Nếu unit có tên khác, **đổi `influxdb` trong lệnh sang tên thực** tìm được. `enable --now` vừa bật tự khởi động vừa khởi chạy ngay. `status` và `journalctl` giúp phân biệt lỗi binary, quyền data dir, parse config, thiếu thư viện, bind cổng hoặc storage.

Nhiều gói có user service và thư mục config/data được tạo sẵn; đọc `systemctl cat`, file cấu hình của phiên bản và đường dẫn trong unit **trước khi** thay chúng. Không copy data directory của 1.x/2.x sang 3 Core rồi khởi chạy như thể storage format giống nhau.

### 7.2. Binary cài tay: nguyên tắc tạo service

Nếu cài binary độc lập, cần quản lý nó như một service:

- Tạo **system account** không đăng nhập để chạy binary.
- Chọn data directory trên đĩa bền vững, chủ sở hữu là service account.
- Đặt binary ở một đường dẫn version hóa hoặc đường dẫn cố định đã kiểm soát.
- Dùng `ExecStart` chỉ tới binary và tham số **của đúng thế hệ**.
- Giới hạn quyền filesystem/network; triển khai auth, TLS/proxy và backup theo yêu cầu.

Ví dụ **InfluxDB 3 Core**, giả định bản đã cài chấp nhận tham số `serve --node-id --object-store file --data-dir`; hãy kiểm tra bằng `influxdb3 serve --help` trước khi dùng:

```bash
# Tạo service account và thư mục dữ liệu (có thể đã tồn tại).
sudo useradd --system --home-dir /var/lib/influxdb3 \
  --shell /usr/sbin/nologin influxdb3

sudo install -d -o influxdb3 -g influxdb3 -m 0750 /var/lib/influxdb3
```

Nội dung minh họa cho `/etc/systemd/system/influxdb3.service`:

```ini
[Unit]
Description=InfluxDB 3 Core time-series database
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=influxdb3
Group=influxdb3
ExecStart=/usr/local/bin/influxdb3 serve --node-id node01 --object-store file --data-dir /var/lib/influxdb3
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/influxdb3

[Install]
WantedBy=multi-user.target
```

Sau khi **chủ động lưu unit này trên máy đang triển khai**, chạy:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now influxdb3
sudo systemctl status influxdb3 --no-pager
sudo journalctl -u influxdb3 -b --no-pager -n 80
```

Đây là unit **minh họa**, không phải file mặc định của mọi bản InfluxDB 3 Core. Tùy bản, có thể phải bổ sung tham số xác thực, giới hạn bind, cấu hình write-ahead log hoặc quyền thư mục khác. `--node-id` phải ổn định giữa các lần restart; không đổi tùy tiện khi đang dùng cùng data dir. Nếu bật bảo vệ filesystem, kiểm tra mọi thư mục ghi cần thiết qua log và CLI. Không đặt database trên `/tmp` hoặc ổ đĩa sẽ bị xóa khi restart.

**Không áp dụng `ExecStart` của 3.x cho 1.x/2.x:** binary `influxd` của 1.x/2.x có các tham số/config/env khác. Đối với 1.x, có thể sinh config mặc định bằng `influxd config` rồi chỉ định `-config`; với 2.x, kiểm tra `influxd --help` để chọn config/environment phù hợp.

### 7.3. Cấu hình mạng và cổng

Mặc định nhiều ví dụ chạy bằng HTTP ở `localhost:8086` (1.x/2.x) hoặc `localhost:8181` (3 Core). Ở máy production:

1. Không phơi dịch vụ database ra Internet công khai.
2. Ràng buộc địa chỉ bind vào localhost hoặc mạng riêng khi sản phẩm cho phép; kiểm soát firewall/network policy.
3. Bật xác thực và TLS, hoặc dùng reverse proxy/TLS gateway được cấu hình an toàn.
4. Tách user/token có quyền ghi cho Telegraf và quyền đọc cho dashboard; không dùng token admin trong collector.
5. Xác nhận các cổng/endpoint thực tế bằng `ss -lntp` và log, không suy từ số cổng trong tài liệu minh họa.

## 8. Khởi tạo và kiểm tra InfluxDB 1.x sau khi cài

**Chỉ áp dụng InfluxDB 1.x**. Giả định server `influxd` đã chạy và client `influx` 1.x tương ứng có sẵn. Trong lab localhost chưa bật xác thực, kiểm tra:

```bash
influxd version
influx -execute 'SHOW DATABASES'
```

Tạo database lab bằng InfluxQL:

```bash
influx -execute 'CREATE DATABASE lab_v1'
influx -execute 'SHOW DATABASES'
```

Ghi một point qua HTTP API v1:

```bash
curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/write?db=lab_v1&precision=ns' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000'
```

Truy vấn dữ liệu với time range bao trùm point:

```bash
influx -database lab_v1 \
  -execute "SELECT temperature_c FROM environment WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z'"
```

Nếu ghi trả **HTTP 204 No Content**, đó thường là phản hồi ghi thành công của API v1; khi dùng `curl --fail` không có body thì cần xem exit code hoặc chạy `curl -i` trong lab. Nếu truy vấn không có dòng, kiểm tra độ chính xác timestamp, database/RP và time range; không mặc định dữ liệu nằm trong giờ hiện tại.

**Bảo mật:** 1.x có các cấu hình auth khác 2.x/3.x; trước khi truy cập qua mạng, phải thiết lập user/password và bật HTTP authentication theo hướng dẫn 1.x, kiểm tra firewall/TLS. Không coi trạng thái mặc định lab là an toàn cho production.

## 9. Khởi tạo và kiểm tra InfluxDB 2.x sau khi cài

**Chỉ áp dụng InfluxDB 2.x OSS.** Server vẫn thường là `influxd` và HTTP trên 8086, nhưng mô hình là organization, bucket, token.

Kiểm tra binary và health:

```bash
influxd version
curl --fail --show-error http://127.0.0.1:8086/health
```

Tại lần mở đầu, truy cập UI `http://127.0.0.1:8086` để chạy setup: tạo **operator**, **organization**, **bucket** và **token**. CLI 2.x cũng hỗ trợ `influx setup`, nhưng nên đọc `influx setup --help` và tránh đưa password/token trực tiếp vào dòng lệnh hay lịch sử shell. Với môi trường production, giới hạn truy cập UI qua mạng riêng/TLS.

### 9.1. Ghi dữ liệu qua API v2

Giả sử sau setup đã tạo `lab-org`, bucket `lab_raw` và có token chỉ được ghi vào bucket đó. Thiết lập token qua secret manager hoặc biến môi trường đã bảo vệ:

```bash
# Ví dụ: biến INFLUX_TOKEN đã có trong môi trường shell; không in token ra log.
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=lab_raw&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000'
```

Nếu nhận 401/403, kiểm tra token, quyền của token, org, bucket và URL. Một số môi trường yêu cầu dùng **organization ID** thay tên hiển thị; kiểm tra thông tin theo API/CLI phiên bản đang dùng.

### 9.2. Query Flux trên InfluxDB 2.x

Ví dụ query có thể nhập vào giao diện Data Explorer (Flux) hoặc CLI 2.x đã kết nối:

```flux
from(bucket: "lab_raw")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-02T00:00:00Z)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.device_id == "s07"
  )
```

Nếu máy chỉ có `influxd` mà lệnh `influx` không tồn tại, điều đó không chứng minh server cài lỗi: InfluxDB 2.x có thể cần **CLI 2.x riêng**. Cài đúng artifact CLI từ trang phát hành và kiểm tra `influx version`. Không dùng client 1.x như thể hỗ trợ hết các lệnh `influx setup`/`influx query` của 2.x.

## 10. Khởi tạo và kiểm tra InfluxDB 3 Core sau khi cài

InfluxDB 3 Core có server/CLI `influxdb3` và sử dụng **database/table**. Khi cài binary, trước hết xác minh chính xác bản và các tham số:

```bash
influxdb3 --version
influxdb3 serve --help
```

Ví dụ chạy **đơn nút lab** với local file object store:

```bash
# Chạy dưới service account và data dir bền vững đã chuẩn bị.
influxdb3 serve \
  --node-id node01 \
  --object-store file \
  --data-dir /var/lib/influxdb3
```

Đây là **lệnh server chạy foreground**; nếu chạy trực tiếp trong terminal, tiến trình chiếm terminal cho tới khi dừng. Để chạy dài hạn, dùng unit systemd riêng tương ứng mục 7.2. Cổng HTTP thông thường là **8181**; kiểm tra log và `ss -lntp` vì bind/port có thể thay đổi theo cấu hình. Không sử dụng data dir của InfluxDB 1.x/2.x.

### 10.1. Tạo token, database và query bằng CLI 3.x

Các bản InfluxDB 3 Core cung cấp CLI quản trị dạng `influxdb3 create ...`. Với bản có hỗ trợ các lệnh này:

```bash
# Kiểm tra help thực tế trước khi cấp quyền.
influxdb3 create --help
influxdb3 create token --help
influxdb3 create database --help
influxdb3 query --help
```

Sau khi CLI xác nhận cú pháp và server đã khởi chạy, quy trình lab thường là:

1. Tạo **admin token** lần đầu qua `influxdb3 create token --admin` theo tài liệu **đúng bản**; lưu token an toàn khi CLI hiển thị, tránh chia sẻ trong terminal log. Token không phải password của 2.x.
2. Dùng token phù hợp để tạo database `lab_v3`, chẳng hạn lệnh `influxdb3 create database lab_v3` nếu CLI của bản đang chạy hỗ trợ.
3. Ghi line protocol qua CLI `influxdb3 write` hoặc HTTP v3; cú pháp, tham số token và chế độ xác thực cần kiểm tra bằng `--help`.
4. Query SQL, không dùng Flux.

Ví dụ truy vấn SQL sau khi đã nạp table `environment` trong database `lab_v3`:

```sql
SELECT time, site, device_id, temperature_c
FROM environment
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
ORDER BY time DESC
LIMIT 20;
```

Từ CLI (nếu đã cấu hình endpoint/token theo hướng dẫn bản đang chạy):

```bash
influxdb3 query \
  --database lab_v3 \
  --language sql \
  "SELECT time, site, device_id, temperature_c FROM environment WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z' LIMIT 20"
```

**Lưu ý tương thích:** InfluxDB 3 Core hỗ trợ SQL và InfluxQL; **không hỗ trợ Flux**. CLI 3 có cấu trúc command khác 1.x/2.x. Không dùng lệnh `influx setup` để thiết lập InfluxDB 3, không dùng `/api/v2/write` khi chưa hiểu rõ chế độ tương thích của bản đó.

### 10.2. HTTP write v3 và độ chính xác timestamp

Ví dụ endpoint native InfluxDB 3: `/api/v3/write_lp`. Sau khi database/token được tạo, một lệnh dạng sau minh họa HTTP v3:

```bash
# Token đã được cung cấp an toàn qua môi trường shell.
test -n "$INFLUXDB3_AUTH_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_v3&precision=ns' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000'
```

Ví dụ cố định timestamp là **nanosecond**; không truyền giá trị Unix tính theo giây rồi để endpoint giải nghĩa như nano. Tùy phiên bản, native v3 có hành vi mặc định/suy đoán precision khác API v1/v2 compatibility; luôn gửi đơn vị tường minh khi cần tái lập. Nếu server dùng TLS, proxy hoặc địa chỉ khác, thay URL phù hợp. Lỗi 401, 404 hoặc 400 cần phân biệt quyền token, tên database, API version và line protocol.

**Giới hạn vận hành:** InfluxDB 3 Core có các giới hạn truy vấn theo file/data range và chính sách retention khác 2.x; không suy diễn rằng dữ liệu lưu dài ngày có thể query qua nhiều năm với cấu hình mặc định. Khả năng của Core, Enterprise và Cloud không hoàn toàn giống nhau.

## 11. Chọn package hay binary cho Telegraf và kiểm tra pipeline

InfluxDB server không tự thu thập mọi metric hệ thống. **Telegraf** là agent có nhiều input plugin (CPU, memory, disk, MQTT, SNMP, HTTP, v.v.) và output plugin gửi tới InfluxDB. Telegraf cũng có binary/package riêng; phải kiểm tra version của Telegraf và khả năng output tương ứng.

Đường pipeline:

```mermaid
flowchart LR
    S["Thiết bị / ứng dụng / hệ điều hành"] --> C["Telegraf input + parser"]
    C --> M["Measurement / tags / fields / timestamp"]
    M --> O["Output plugin theo phiên bản"]
    O --> I["InfluxDB 1.x / 2.x / 3 Core"]
    I --> Q["InfluxQL / Flux / SQL"]
    Q --> D["Dashboard và alert rule"]
```

| Đích | Output Telegraf thường dùng | Lưu ý |
|---|---|---|
| InfluxDB 1.x | `outputs.influxdb` | Database, retention policy, HTTP auth theo 1.x |
| InfluxDB 2.x | `outputs.influxdb_v2` | URL, organization, bucket, token có quyền ghi |
| InfluxDB 3 Core | `outputs.influxdb_v3` nếu Telegraf đủ mới; hoặc v1/v2 compatibility nếu bản hỗ trợ | Tên database, token và API native v3; đọc tài liệu plugin và bản Telegraf |

Ví dụ Telegraf **dành riêng cho InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "lab-org"
  bucket = "lab_raw"
```

Sau khi lưu cấu hình cho Telegraf và có token, kiểm tra cú pháp/input:

```bash
telegraf --version
telegraf --config /path/to/telegraf.conf --test
```

Chế độ `--test` giúp xem metric được thu thập và chuyển đổi, thường **không** phải phép xác minh ghi thành công qua output pipeline lâu dài. Để kiểm tra end-to-end, chạy agent theo service, quan sát log, rồi truy vấn point mới từ bucket/database. Metric CPU do `inputs.cpu` tạo thường mang measurement `cpu`, field `usage_idle`: đừng mong nó xuất hiện trong table/measurement `environment` của ví dụ cảm biến nếu chưa cấu hình mapping khác.

**Không nhúng token cố định vào file public/repository.** Bảo vệ biến môi trường/secret file và quyền đọc của service account. Với host container hoặc môi trường mạng phân đoạn, `127.0.0.1` từ Telegraf không phải lúc nào cũng trỏ tới server InfluxDB; cần xác định topology thật.

## 12. Kiểm tra cài đặt thành công theo từng lớp

Một binary trả về `--version` **không đủ** để kết luận database hoạt động. Nên kiểm tra theo chuỗi:

| Lớp kiểm tra | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Artifact | Checksum/signature, đúng OS/arch | Hash hợp lệ, binary phù hợp |
| Binary/CLI | `influxd version` hoặc `influxdb3 --version` | Báo đúng thế hệ/bản |
| Service | `systemctl status ...`, `journalctl` | Process chạy ổn định, không restart loop |
| Bind/API | `ss -lntp`, health endpoint tương ứng bản | Cổng đúng, kết nối được |
| Authentication | Token/user đúng vai trò | Request hợp lệ được chấp nhận; sai quyền bị từ chối |
| Ghi | Line protocol tới đúng database/bucket | Không lỗi schema, timestamp, auth |
| Đọc | InfluxQL 1.x, Flux 2.x, SQL 3.x | Trả về point đã ghi trong time range |
| Sau restart | Restart dịch vụ, query lại | Dữ liệu bền vững vẫn còn |
| Telemetry | Telegraf ghi point mới, dashboard đọc | Đủ metric, không mất mẫu bất thường |
| Vận hành | Dung lượng, log, retention, backup | Có khả năng theo dõi và khôi phục |

**Kiểm tra sau restart trong lab** có thể dùng `sudo systemctl restart <unit>` với unit đúng; trên production phải có kế hoạch gián đoạn, cảnh báo và rollback. Tránh restart bất ngờ một instance đang phục vụ người dùng.

## 13. Xử lý lỗi cài đặt thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `Exec format error` | Binary sai kiến trúc CPU/OS | `uname -m`, tải lại artifact phù hợp |
| `command not found` | Binary chưa nằm trong PATH, CLI/server cài riêng | `type -a influxd influx influxdb3`; kiểm tra vị trí và tên |
| `Permission denied` khi khởi chạy | Thiếu execute bit hoặc quyền đọc/thư mục | Kiểm tra `ls -l`, `namei -l`, account chạy |
| Service `failed` hoặc restart liên tục | Thiếu data dir, config sai, flag không hỗ trợ | `systemctl status`, `journalctl`, `--help` đúng binary |
| `Address already in use` | Port 8086/8181 đang bị chiếm | `sudo ss -lntp`, xác nhận process rồi thay bind/port |
| HTTP 401/403 | Sai token/user, chưa setup, thiếu scope | Kiểm tra auth đúng thế hệ, phân quyền read/write |
| HTTP 404 | Sai API endpoint/version, database hoặc route | Xem phiên bản server và endpoint tương ứng |
| HTTP 400 khi write | Line protocol sai, timestamp/precision sai, field type conflict | Gửi một point tối thiểu, kiểm tra schema và content-type |
| Ghi thành công nhưng không thấy dữ liệu | Query time range không khớp; sai bucket/database; field filter sai | Truy vấn đúng khoảng thời gian timestamp đã gửi |
| 2.x `influx` không tồn tại | CLI 2.x chưa cài dù `influxd` đã chạy | Cài CLI đúng bản hoặc dùng UI/API |
| 3 Core chạy Flux lỗi | Flux không được hỗ trợ trên InfluxDB 3 | Dùng SQL/InfluxQL tương ứng |
| Telegraf test có metric nhưng không lên DB | Output config/auth/network chưa đúng | Xem log agent, kiểm tra kết nối end-to-end |
| Dữ liệu biến mất sau restart | Data dir nằm trong thư mục tạm/không được mount hoặc retention xóa | Kiểm tra storage path, quyền, retention, backup |
| `dpkg`/`dnf` báo conflict | Cài nhầm gói/phiên bản hoặc package đang tồn tại | Kiểm tra inventory, kế hoạch nâng cấp; không gỡ tùy tiện |

Trên Linux package, đừng sửa lỗi bằng `chmod -R 777` trên data dir hoặc tắt cơ chế auth/firewall toàn hệ thống. Tìm đúng quyền sở hữu, ngữ cảnh SELinux/AppArmor, socket, network policy hay credential cần thiết.

## 14. Nâng cấp, chuyển thế hệ và gỡ cài có kiểm soát

Cài binary/package dễ hơn chuyển dữ liệu qua nhiều thế hệ. **Nâng patch trong cùng major** và **chuyển từ 1.x/2.x sang 3.x** là những loại thay đổi rất khác nhau.

Trước nâng cấp:

1. Ghi lại server version, CLI version, package version, config, data directory, service unit và quyền truy cập.
2. Kiểm tra release note, compatibility, migration guide và các phiên bản trung gian bắt buộc.
3. Có backup/snapshot và **thử restore** trong môi trường tách biệt.
4. Kiểm tra đường ghi Telegraf/SDK, ngôn ngữ query và dashboard/alert rule.
5. Đặt cửa sổ thay đổi, phương án quay lại có dữ liệu đồng nhất và cách đối soát point/time range.

**Không chạy InfluxDB 3 trực tiếp trên data directory của 1.x/2.x.** Động cơ lưu trữ và khái niệm dữ liệu khác nhau (1.x database/RP, 2.x org/bucket, 3.x database/table); cần migration/export/import hoặc pipeline chuyển dữ liệu theo tài liệu **đúng cặp phiên bản**. InfluxQL 1.x, Flux 2.x và SQL 3.x không phải cùng một cú pháp; phải sửa query và kiểm thử kết quả.

Khi gỡ package, `apt remove`/`dnf remove` có thể giữ hoặc xóa các file khác nhau tùy script package. **Không xóa data directory trước khi backup và xác minh**. Khi gỡ binary, hãy dừng service, quản lý unit và đường dẫn binary cẩn thận; đừng xóa thư mục chứa dữ liệu cùng lúc chỉ vì lệnh server không còn cần dùng.

## 15. Bài thực hành có đáp án

### Bài 1 — Chọn cách cài cho môi trường

Cho ba tình huống:

**A.** Máy Ubuntu nội bộ quản lý bằng APT, chạy InfluxDB 2.x lâu dài, cần cập nhật có kiểm soát.  
**B.** Máy lab cần thử InfluxDB 3 Core mà bản đang chọn chỉ cung cấp binary phù hợp.  
**C.** Máy RHEL có policy bắt buộc quản lý bằng RPM, cần chạy InfluxDB 1.x phục vụ dữ liệu legacy.

**Cách chọn:**

- **A:** dùng package `influxdb2` qua DEB/repo chính thức, pin version theo lịch thay đổi, tìm đúng unit systemd, khởi tạo org/bucket/token và thử API v2.
- **B:** tải binary `influxdb3` chính thức, xác minh checksum, đặt binary/data dir riêng, chạy `influxdb3 serve` với node ID và storage, tạo token/database rồi query SQL.
- **C:** chỉ dùng RPM **1.x** tương thích và theo chính sách tổ chức; kiểm tra vòng đời hỗ trợ/bảo mật, giữ database/RP và InfluxQL, không tự nâng lên 2.x/3.x.

### Bài 2 — Vì sao điểm ghi không xuất hiện?

Bạn gửi:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000
```

Ghi API trả thành công nhưng dashboard “last 1 hour” không có dữ liệu.

**Đáp án:** timestamp của point là **2025-01-01T00:00:00Z**, nằm ngoài một giờ hiện tại. Query cần khoảng bao phủ ngày 2025-01-01, đồng thời xác nhận đúng database/bucket, measurement/table và field. Lúc thực hành có thể dùng timestamp hiện tại theo đơn vị API yêu cầu, nhưng phải ghi nhận thời điểm đó để truy vấn lại.

### Bài 3 — Phân biệt ba cấu hình ghi

Ghép đúng thành phần:

| Server | CLI/Output/Query | Đáp án |
|---|---|---|
| InfluxDB 1.x | `influx`, `outputs.influxdb`, InfluxQL | Đúng |
| InfluxDB 2.x | `influx` 2.x, `outputs.influxdb_v2`, Flux | Đúng |
| InfluxDB 3 Core | `influxdb3`, `outputs.influxdb_v3` khi được hỗ trợ, SQL/InfluxQL | Đúng |
| InfluxDB 3 Core | `influx setup` và Flux | Sai thế hệ |

### Bài 4 — Checklist nghiệm thu một cài đặt single-node

- [ ] Đã chọn đúng thế hệ, bản phát hành, kiến trúc và artifact chính thức.
- [ ] Đã kiểm checksum/chữ ký có nguồn tin cậy.
- [ ] Binary/CLI `--version` đúng, không có phiên bản cũ chiếm PATH.
- [ ] Service unit thực tế và data dir được xác nhận, account có quyền tối thiểu.
- [ ] API/port/health và auth hoạt động trong mạng dự kiến.
- [ ] Ghi được một point và query lại bằng **đúng ngôn ngữ** và time range.
- [ ] Restart không mất dữ liệu; Telegraf ghi và query được metric mới.
- [ ] Có config/retention, log/monitoring, backup và kế hoạch nâng cấp.
- [ ] Đã ghi lại thông số đủ để người khác tái lập cài đặt.

## 16. Nguồn tài liệu chính thức

Các trang dưới đây tách rõ **dòng sản phẩm**; chọn đúng phiên bản và OS/arch đang triển khai trước khi sao chép lệnh:

- [InfluxData — Downloads chính thức](https://www.influxdata.com/downloads/).
- [InfluxDB 1.x — Installation](https://docs.influxdata.com/influxdb/v1/introduction/install/).
- [InfluxDB 1.x — InfluxQL và câu lệnh](https://docs.influxdata.com/influxdb/v1/query_language/).
- [InfluxDB 2.x — Installation](https://docs.influxdata.com/influxdb/v2/install/).
- [InfluxDB 2.x — Setup](https://docs.influxdata.com/influxdb/v2/install/#set-up-influxdb).
- [InfluxDB 2.x — Write data using API v2](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
- [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/).
- [InfluxDB 3 Core — Get started](https://docs.influxdata.com/influxdb3/core/get-started/).
- [InfluxDB 3 Core — Write data via HTTP API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/).
- [InfluxDB 3 Core — SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- [Telegraf — Installation](https://docs.influxdata.com/telegraf/v1/install/).

**Điểm cần nhớ:** cài bằng **binary** cho quyền kiểm soát phiên bản/đường dẫn; cài bằng **DEB/RPM** giúp quản trị package và dịch vụ nhất quán khi gói chính thức sẵn có. Dù chọn cách nào, phải xác minh **đúng thế hệ, checksum, user/data dir, cổng, auth, ghi–truy vấn thử và khả năng restart**. Chỉ khi các bước đó đạt, hệ thống mới là nền tảng đáng tin để học mô hình dữ liệu, Telegraf, retention, cảnh báo và tối ưu InfluxDB.
