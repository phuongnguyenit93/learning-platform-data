# Cấu hình thư mục plugin và môi trường thực thi

> **Chương:** Processing Engine (3.x)  
> **Phạm vi:** Cấu hình nơi InfluxDB 3 tìm plugin Python, cách bật Processing Engine, cách giữ thư mục plugin bền vững trong Docker/systemd/binary deployment, cách chọn Python virtual environment và cài dependency. Bài tập trung vào InfluxDB 3 Core và Enterprise; các thiết lập chỉ có trong Enterprise được đánh dấu riêng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao Processing Engine cần một plugin directory và cách cấu hình directory đó.
2. Phân biệt đường dẫn plugin mặc định của Docker, DEB/RPM và binary/source deployment.
3. Bật hoặc tắt Processing Engine đúng cách bằng CLI flag hay environment variable.
4. Hiểu thứ tự ưu tiên giữa CLI options, environment variables và TOML config của systemd packages.
5. Tổ chức plugin directory cho plugin một file hoặc plugin nhiều file.
6. Mount plugin directory bền vững trong Docker và cấp quyền ghi cho user chạy container.
7. Phân biệt thư mục plugin với Python runtime và virtual environment.
8. Dùng Python đi kèm InfluxDB 3 khi tạo virtual environment tùy chỉnh.
9. Cấu hình plugin repository, package installation và các tùy chọn kiểm soát dependency.
10. Nhận biết các khác biệt cấu hình Core/Enterprise và những thay đổi quan trọng từ InfluxDB 3.10/3.11/3.12.

## 2. Processing Engine chạy trong server InfluxDB 3

Processing Engine là Python virtual machine được nhúng trong tiến trình InfluxDB 3. Server tải mã plugin từ filesystem và gọi mã đó khi trigger tương ứng được kích hoạt. Vì vậy môi trường chạy plugin gắn với chính tiến trình/server node, không phải một Python service độc lập mà người vận hành tự cài riêng.

Các thành phần cấu hình cần phân biệt:

| Thành phần | Mục đích | Được cấu hình bằng |
|---|---|---|
| Plugin directory | Nơi chứa mã Python plugin và test files | `--plugin-dir` / `INFLUXDB3_PLUGIN_DIR` |
| Plugin repository | Base URL để tải plugin tham chiếu bằng tiền tố `gh:` | `--plugin-repo` / `INFLUXDB3_PLUGIN_REPO` |
| Python virtual environment | Nơi chứa Python packages dùng bởi plugin runtime | `--virtual-env-location` / `VIRTUAL_ENV` |
| Package installation policy | Quy định server có cho cài dependency qua API/CLI hay không | Tùy chọn package manager và chính sách Enterprise |
| Plugin package allowlist | Giới hạn package/version được phép cài trong Enterprise | `--plugin-package-allowlist` |

Không coi plugin directory, Python interpreter và virtual environment là một khái niệm:

- Plugin directory chứa source code và cấu trúc thư mục plugin.
- Python interpreter là runtime được InfluxDB 3 đóng gói cùng bản cài.
- Virtual environment chứa các package Python mà plugin import khi thực thi.

## 3. Bật Processing Engine bằng plugin directory

Processing Engine được kích hoạt khi server được cấu hình `--plugin-dir` hoặc environment variable `INFLUXDB3_PLUGIN_DIR`. Khi không có cấu hình này, Python environment và PyO3 bindings không được khởi tạo; các API/CLI liên quan plugin trả lỗi không có plugin directory.

### 3.1. Cấu hình bằng CLI

Ví dụ chạy InfluxDB 3 Core với thư mục plugin riêng:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3/data \
  --plugin-dir ~/.influxdb3/plugins
~~~

`--plugin-dir` nhận đường dẫn local của server. Đường dẫn có thể tuyệt đối hoặc tương đối với working directory của tiến trình `influxdb3`. Với systemd, Docker hoặc Kubernetes, nên dùng đường dẫn tuyệt đối để tránh kết quả thay đổi khi working directory khác nhau.

### 3.2. Cấu hình bằng environment variable

Thay vì CLI option, có thể đặt:

~~~bash
export INFLUXDB3_PLUGIN_DIR="$HOME/.influxdb3/plugins"
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/.influxdb3/data"
~~~

Hai cách trên cùng cấu hình plugin directory. Nếu đồng thời đặt environment variable và CLI option, CLI option có ưu tiên cao hơn.

### 3.3. Mặc định theo kiểu cài đặt

Tài liệu InfluxDB 3 Core và Enterprise hiện hành mô tả:

| Cách triển khai | Processing Engine mặc định | Plugin directory |
|---|---|---|
| Docker image chính thức | Bật | `INFLUXDB3_PLUGIN_DIR=/plugins` |
| DEB/RPM packages | Bật | `/var/lib/influxdb3/plugins` |
| Binary/tar archive hoặc source build | Tắt | Không cấu hình `plugin-dir` |

Vì vậy, không nên giả định mọi bản cài đều tự bật Processing Engine. Với binary/source deployment, cần chủ động truyền `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`.

### 3.4. Để tắt Processing Engine

Muốn tắt Processing Engine, phải bỏ cấu hình plugin directory:

- Docker: unset `INFLUXDB3_PLUGIN_DIR` trong entrypoint hoặc dùng cơ chế unset biến của image.
- DEB/RPM: comment hoặc xóa `plugin-dir` trong file cấu hình systemd package rồi restart service.
- Binary/source: không truyền `--plugin-dir` và không đặt `INFLUXDB3_PLUGIN_DIR`.

**Đặt giá trị rỗng không đồng nghĩa tắt.** `plugin-dir=""` hoặc `INFLUXDB3_PLUGIN_DIR=""` không vô hiệu hóa Processing Engine. Phải bỏ dòng cấu hình hoặc unset biến.

Khi Engine bị tắt, Python environment và PyO3 bindings không được khởi tạo; thao tác plugin trả lỗi “No plugin directory configured”. Server tiếp tục phục vụ các chức năng database khác với mức sử dụng tài nguyên thấp hơn.

## 4. Chọn và tổ chức plugin directory

Plugin directory là thư mục local trên node chạy Processing Engine. Mã plugin phải nằm trong thư mục này hoặc thư mục con của nó.

### 4.1. Plugin một file

Ví dụ cấu trúc đơn giản:

~~~text
/var/lib/influxdb3/plugins/
├── temperature_alert.py
├── system_metrics.py
└── tests/
    └── test_temperature_alert.py
~~~

Mỗi file Python có thể được dùng làm entry point cho một plugin tương ứng với trigger interface của nó. Tên file và đường dẫn tương đối cần nhất quán với cấu hình plugin/trigger được quản trị.

### 4.2. Plugin nhiều file

InfluxDB 3 hỗ trợ cấu trúc plugin nhiều file. Mỗi thư mục plugin cần có `__init__.py` làm entry point; các module hỗ trợ nằm bên trong cùng thư mục:

~~~text
/var/lib/influxdb3/plugins/
├── sensor_pipeline/
│   ├── __init__.py
│   ├── transforms.py
│   ├── validation.py
│   └── constants.py
└── tests/
    └── test_sensor_pipeline.py
~~~

Trong cấu trúc này, `__init__.py` chứa hàm entry point tương thích trigger; các file khác cung cấp hàm xử lý và cấu hình dùng chung. Đừng đặt package hỗ trợ ở vị trí ngoài plugin directory nếu plugin runtime không thể import được.

### 4.3. Đường dẫn plugin là đường dẫn tương đối với plugin directory

Khi tạo trigger tham chiếu plugin local, path thường là tên file hoặc thư mục tương đối:

~~~text
temperature_alert.py
sensor_pipeline
~~~

Server tìm các path này bên trong plugin directory đã cấu hình. Không đưa path tùy ý bên ngoài vào như thể plugin directory chỉ là thư mục làm việc.

Trong Enterprise, plugin path validation chặn path traversal như `../`, path tuyệt đối và symlink thoát khỏi plugin directory. Vì vậy, đặt plugin directory làm ranh giới lưu trữ mã chạy được và giữ các file hỗ trợ ở bên trong ranh giới đó.

### 4.4. Phân tách mã plugin và dữ liệu database

Nên tách plugin directory khỏi data directory:

~~~text
/var/lib/influxdb3/
├── data/
└── plugins/
    ├── .venv/
    ├── temperature_alert.py
    └── sensor_pipeline/
        └── __init__.py
~~~

`data/` lưu dữ liệu và metadata theo cấu hình object store local; `plugins/` lưu mã plugin và virtual environment. Tách riêng giúp backup, cấp quyền, deploy code và quản lý dependency độc lập.

## 5. Cấu hình Docker: mount plugin directory bền vững

Docker image chính thức đặt mặc định `INFLUXDB3_PLUGIN_DIR=/plugins`. Nếu container bị xóa và plugin directory chỉ nằm trong writable layer của container, mã plugin và virtual environment có thể mất cùng container. Hãy mount một thư mục host hoặc volume vào đúng đường dẫn mà server dùng.

### 5.1. Ví dụ Docker với đường dẫn riêng

Ví dụ dưới đây dùng thư mục host riêng cho data và plugins, sau đó mount vào container:

~~~bash
mkdir -p "$HOME/.influxdb3/core/data" \
  "$HOME/.influxdb3/core/plugins"

# Official images run as UID:GID 1500:1500.
# Prepare write access before starting the server.
docker run --rm --user root \
  --volume "$HOME/.influxdb3/core:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins

docker run --interactive --tty \
  --name influxdb3-core \
  --publish 127.0.0.1:8181:8181 \
  --volume "$HOME/.influxdb3/core/data:/var/lib/influxdb3/data" \
  --volume "$HOME/.influxdb3/core/plugins:/var/lib/influxdb3/plugins" \
  influxdb:3-core influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Trong ví dụ:

- Thư mục host `~/.influxdb3/core/plugins` được mount vào `/var/lib/influxdb3/plugins`.
- CLI option chỉ rõ plugin directory trong container.
- Quyền ghi được cấp cho UID/GID `1500:1500`, là user mặc định của image chính thức.
- Data và plugin files sống trên host nên vẫn còn khi container bị remove.

Nếu muốn giữ đường dẫn mặc định `/plugins`, hãy mount volume vào `/plugins` và không override `--plugin-dir` sang một đường dẫn khác. Điểm quan trọng là mount target phải trùng với directory server thực sự sử dụng.

### 5.2. Docker Compose

Ví dụ rút gọn:

~~~yaml
services:
  influxdb3-core:
    image: influxdb:3-core
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - ./influxdb-data:/var/lib/influxdb3/data
      - ./influxdb-plugins:/var/lib/influxdb3/plugins
~~~

Trước khi chạy, tạo hai thư mục host và cấp quyền cho UID/GID mà image sử dụng. Nếu Compose có khai báo `INFLUXDB3_PLUGIN_DIR` trong environment, hãy bảo đảm giá trị không mâu thuẫn với CLI option.

### 5.3. Không mount nhầm đường dẫn

Các lỗi thường gặp:

- Server dùng `/plugins` nhưng volume mount vào `/var/lib/influxdb3/plugins`.
- CLI chỉ định `--plugin-dir` khác với environment variable mà operator tưởng đang có hiệu lực.
- Host directory không writable bởi user chạy container.
- Volume mount rỗng đè lên plugin files đã được tạo trong image.
- Container mới tạo lại nhưng plugin directory không được mount, khiến code/venv cũ biến mất.

Kiểm tra cả mount source trên host, mount target trong container và giá trị cuối cùng của `plugin-dir`.

## 6. Cấu hình DEB/RPM và systemd

Các package DEB/RPM cài file cấu hình TOML:

- Core: `/etc/influxdb3/influxdb3-core.conf`.
- Enterprise: `/etc/influxdb3/influxdb3-enterprise.conf`.

Giá trị mặc định của plugin directory là:

~~~toml
plugin-dir = "/var/lib/influxdb3/plugins"
~~~

### 6.1. TOML được systemd launcher chuyển thành environment

Ở các package hiện hành, `influxdb3 serve` chưa tự đọc TOML config file. Systemd launcher đọc file TOML, chuyển từng entry thành environment variable theo quy tắc:

1. Thêm tiền tố `INFLUXDB3_`.
2. Đổi dấu gạch ngang thành dấu gạch dưới.
3. Viết hoa tên biến.

Ví dụ:

| TOML key | Environment variable |
|---|---|
| `plugin-dir` | `INFLUXDB3_PLUGIN_DIR` |
| `plugin-repo` | `INFLUXDB3_PLUGIN_REPO` |
| `virtual-env-location` | `VIRTUAL_ENV` |

Riêng `virtual-env-location` được tài liệu ánh xạ trực tiếp tới `VIRTUAL_ENV`; không tự áp dụng quy tắc tên biến chung cho option này.

CLI options được truyền trực tiếp cho `influxdb3 serve` có ưu tiên cao hơn environment variables mà systemd launcher tạo từ TOML. Vì vậy, nếu cùng một setting xuất hiện trong TOML và command line, hãy kiểm tra giá trị CLI.

### 6.2. Ví dụ cấu hình package

Trong file Core:

~~~toml
object-store = "file"
data-dir = "/var/lib/influxdb3/data"
plugin-dir = "/var/lib/influxdb3/plugins"
~~~

Trong file Enterprise, các trường plugin/data path có cùng ý nghĩa, nhưng cluster Enterprise còn có các tùy chọn mode và cluster riêng. Đừng copy toàn bộ config của Core sang Enterprise hoặc ngược lại mà không đối chiếu config reference của sản phẩm.

Sau khi sửa TOML:

1. Kiểm tra file vẫn hợp lệ và đường dẫn tồn tại.
2. Bảo đảm service account đọc được plugin files và ghi được virtual environment.
3. Restart đúng systemd unit, ví dụ `influxdb3-core` hoặc `influxdb3-enterprise`.
4. Xem startup logs để xác nhận cấu hình được nhận.

### 6.3. Tắt Engine trên DEB/RPM

Để tắt Processing Engine, comment hoặc xóa dòng plugin-dir trong TOML rồi restart:

~~~toml
# plugin-dir = "/var/lib/influxdb3/plugins"
~~~

Không thay bằng chuỗi rỗng. Directory trên filesystem có thể vẫn tồn tại; Engine chỉ bật khi setting plugin-dir được cấu hình.

## 7. Binary và source installation

Với binary/tar archive hoặc source build, Processing Engine mặc định tắt. Bật bằng `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`.

### 7.1. Giữ Python runtime đi cùng binary

Khi cài thủ công từ tar archive, binary `influxdb3` cần thư mục `python/` nằm cạnh nó trong cùng parent directory:

~~~text
influxdb3-install/
├── influxdb3
└── python/
~~~

Không di chuyển riêng binary ra khỏi thư mục cài đặt và không xóa `python/`. Thêm parent directory vào PATH để gọi binary, giữ nguyên quan hệ thư mục của hai thành phần.

### 7.2. Ví dụ khởi động

~~~bash
export INFLUXDB3_PLUGIN_DIR="$HOME/influxdb3/plugins"

influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data"
~~~

Hoặc chỉ định trực tiếp:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins"
~~~

Trong deployment chạy từ service manager, nên khai báo biến/flag rõ ràng trong unit hoặc environment file thay vì phụ thuộc vào shell tương tác của người quản trị.

## 8. Python virtual environment và interpreter

### 8.1. Virtual environment mặc định

Khi server khởi động với plugin directory, InfluxDB 3 tạo Python virtual environment tại:

~~~text
<PLUGIN_DIR>/.venv/
~~~

Ví dụ:

~~~text
/var/lib/influxdb3/plugins/
├── .venv/
│   ├── bin/
│   └── lib/
├── temperature_alert.py
└── sensor_pipeline/
    └── __init__.py
~~~

Các package dùng bởi plugin được cài trong virtual environment này. Môi trường này được tách khỏi package Python toàn hệ thống để giảm xung đột với ứng dụng khác.

### 8.2. Dùng Python được InfluxDB 3 đóng gói

Nếu cần tạo virtual environment tùy chỉnh, dùng Python interpreter đi kèm InfluxDB 3. Không dùng system Python để chạy `python -m venv` rồi trỏ Processing Engine vào môi trường đó; khác biệt interpreter/build có thể gây lỗi runtime hoặc plugin failure.

Trong bản cài tar archive, yêu cầu giữ binary và thư mục `python/` cạnh nhau cũng là một phần của runtime contract.

### 8.3. Đổi vị trí virtual environment

Tùy chọn `--virtual-env-location` chỉ định nơi đặt virtual environment; environment variable tương ứng là `VIRTUAL_ENV`:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins" \
  --virtual-env-location "$HOME/influxdb3/python-env"
~~~

Khi dùng vị trí tùy chỉnh:

- Đường dẫn phải tồn tại hoặc có thể được server tạo theo quyền của service account.
- User chạy InfluxDB cần quyền đọc/ghi môi trường đó.
- Đặt virtual environment trên storage bền vững nếu muốn giữ dependencies qua lần recreate container.
- Không trỏ vào virtual environment của một ứng dụng Python khác.

Nếu không có nhu cầu đặc biệt, giữ mặc định `<PLUGIN_DIR>/.venv` giúp cấu trúc plugin và dependency dễ quản lý hơn.

## 9. Cài dependency cho plugin

Plugin chỉ import được package có trong Python environment của Processing Engine. Cài package bằng CLI:

~~~bash
influxdb3 install package pandas requests
~~~

Trong Docker, thực hiện lệnh bên trong container hoặc qua API của server. API cài packages cần token có quyền quản trị theo tài liệu Processing Engine.

Không dùng `pip install` từ một terminal bất kỳ rồi giả định package đã nằm trong environment của server. Phải cài vào đúng virtual environment mà Processing Engine sử dụng.

### 9.1. Package manager và thay đổi từ 3.10

Tài liệu cấu hình hiện hành ghi nhận:

| Phiên bản | Hành vi package manager |
|---|---|
| Trước 3.10 | `--package-manager` có thể chọn `discover`, `pip`, `uv` hoặc `disabled` theo tài liệu release |
| InfluxDB 3 Core 3.10+ | `--package-manager` deprecated; Python và pip được bundle, pip luôn được dùng |
| InfluxDB 3 Enterprise 3.10+ | `--package-manager` deprecated; Python và pip được bundle, pip luôn được dùng |

Từ 3.10, nếu vẫn đặt `--package-manager`, server vẫn có thể khởi động nhưng phát cảnh báo deprecation. Giá trị `disabled` tiếp tục được giữ để tương thích và chặn các yêu cầu cài package qua API/CLI.

Ví dụ chế độ khóa cài package:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins" \
  --package-manager disabled
~~~

Trong chế độ này, plugin runtime vẫn có thể hoạt động với dependencies đã cài sẵn; lệnh/API cài package bị chặn và trả lỗi 403. Cài đủ package được duyệt trước khi bật chế độ này.

### 9.2. Quản lý dependencies trong môi trường offline

Với môi trường air-gapped hoặc kiểm soát supply chain:

1. Xác định danh sách package và version cần thiết.
2. Chuẩn bị wheel files hoặc package mirror nội bộ.
3. Cài dependencies vào đúng virtual environment dùng bởi Processing Engine.
4. Kiểm tra import của từng plugin trong môi trường tương ứng.
5. Sau đó mới chặn package installation ở server.

Không tạo venv bằng system Python trên máy build rồi copy nguyên thư mục sang server nếu interpreter/runtime khác nhau.

## 10. Plugin repository và nguồn mã từ xa

`--plugin-repo` cấu hình base URL của repository phục vụ plugin được tham chiếu bằng tiền tố `gh:`. Environment variable tương ứng là `INFLUXDB3_PLUGIN_REPO`.

Default hiện hành là repository plugin chính thức:

~~~text
https://raw.githubusercontent.com/influxdata/influxdb3_plugins/main/
~~~

Ví dụ dùng mirror nội bộ:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins" \
  --plugin-repo "https://plugins.example.internal/influxdb3/"
~~~

URL có hoặc không có dấu slash cuối đều được xử lý. Khi plugin được tham chiếu với tiền tố `gh:`, InfluxDB nối path plugin vào base URL đã cấu hình và tải mã từ repository đó.

Chọn repository theo mô hình vận hành:

- Public example plugins: dùng repository chính thức.
- Plugin nội bộ: dùng HTTPS endpoint nội bộ có kiểm soát quyền truy cập.
- Môi trường không được ra Internet: mirror/host artifact nội bộ và cố định version/revision theo quy trình release.

Repository chỉ quyết định nơi tải mã plugin từ xa; nó không thay thế plugin directory local, Python interpreter hoặc virtual environment.

## 11. Cấu hình riêng cho InfluxDB 3 Enterprise

Core và Enterprise dùng chung nhiều tùy chọn cơ bản, nhưng Enterprise có thêm cấu hình liên quan cluster và kiểm soát plugin.

### 11.1. plugin-dir tác động đến process mode

Trong Enterprise cluster, đặt `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR` sẽ bật `process` mode trên node đó, kể cả khi `--mode` không liệt kê process. Vì vậy không đặt plugin directory trên ingest/query nodes nếu không muốn node đó chạy plugin.

Kiến trúc cluster thường khuyến nghị chạy Processing Engine trên standalone process node:

- Node process chạy plugin.
- Ingest nodes tiếp nhận writes.
- Query nodes thực thi truy vấn.
- Plugin node liên lạc với các node còn lại theo internode protocol.

Standalone process node yêu cầu Enterprise **3.12.0 trở lên** để WAL triggers đọc được WAL của các ingest nodes khác. Trước 3.12.0, node process độc lập không đọc được WAL của node khác và WAL triggers không chạy đúng dù trigger có thể được chấp nhận. Đây là ràng buộc phiên bản quan trọng khi chọn nơi đặt plugin directory.

### 11.2. Chỉ bật plugin trên node được chọn

Ví dụ process node:

~~~bash
influxdb3 serve \
  --node-id process0 \
  --cluster-id cluster0 \
  --mode process \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Các ingest/query nodes không nên nhận `--plugin-dir` nếu không chạy Processing Engine. Trong Kubernetes/Docker Compose, kiểm tra cả environment variables được kế thừa từ image vì `INFLUXDB3_PLUGIN_DIR=/plugins` có thể tự bật process mode ngoài ý muốn.

### 11.3. plugin-dir-only

Enterprise hỗ trợ `--plugin-dir-only` / `INFLUXDB3_PLUGIN_DIR_ONLY`. Tùy chọn này chỉ cho phép dùng plugin đã có sẵn trong plugin directory và chặn cài plugin từ nguồn khác.

Chọn chế độ này khi:

- Plugin được deploy trước qua quy trình phát hành được kiểm soát.
- Không muốn trigger có thể tải mã plugin từ repository ngoài.
- Muốn giới hạn nguồn plugin ở một thư mục đã được review.

Đây là tùy chọn Enterprise; không giả định nó có trong mọi bản Core.

### 11.4. plugin-package-allowlist

Enterprise hỗ trợ `--plugin-package-allowlist` / `INFLUXDB3_PLUGIN_PACKAGE_ALLOWLIST` để giới hạn package được phép cài vào virtual environment. File allowlist theo cú pháp requirements của pip, có thể giới hạn index, package và version; server kiểm tra cả dependency kéo theo.

Ví dụ đơn giản ở chế độ version-range:

~~~text
--index-url https://pypi.org/simple
--only-binary :all:
numpy>=1.26,<3
pandas==2.2.*
requests
~~~

Một số điều kiện quan trọng:

- Mỗi node chạy Processing Engine phải có cùng bản allowlist và đọc được file đó khi startup.
- Thay file allowlist cần restart các node liên quan.
- Tài liệu Enterprise hiện hành yêu cầu pip trong virtual environment chạy được và có version ít nhất **26.1** khi dùng allowlist.
- Không kết hợp allowlist với `--package-manager disabled` hoặc `--disable-package-management`.
- Package/version hoặc dependency không có trong allowlist sẽ bị từ chối.

Đây là cấu hình Enterprise nâng cao; kiểm tra đúng release và tài liệu config trước khi áp dụng.

## 12. Bảng tra cứu cấu hình

| Chức năng | CLI option | Environment variable | Ghi chú |
|---|---|---|---|
| Plugin directory | `--plugin-dir` | `INFLUXDB3_PLUGIN_DIR` | Bật Processing Engine |
| Plugin repository | `--plugin-repo` | `INFLUXDB3_PLUGIN_REPO` | Base URL cho plugin `gh:` |
| Virtual environment | `--virtual-env-location` | `VIRTUAL_ENV` | Mặc định `<PLUGIN_DIR>/.venv` |
| Package manager | `--package-manager` | `INFLUXDB3_PACKAGE_MANAGER` | Deprecated từ 3.10; `disabled` vẫn chặn package installs |
| Restrict trigger types | `--restrict-plugin-triggers-to` | `INFLUXDB3_RESTRICT_PLUGIN_TRIGGERS_TO` | Chỉ cho phép `wal`, `schedule` hoặc `request` theo cấu hình |
| Enterprise plugin directory only | `--plugin-dir-only` | `INFLUXDB3_PLUGIN_DIR_ONLY` | Chỉ dùng plugin local có sẵn |
| Enterprise package allowlist | `--plugin-package-allowlist` | `INFLUXDB3_PLUGIN_PACKAGE_ALLOWLIST` | File allowlist pip requirements |

Tên biến environment được đối chiếu theo config reference hiện hành. Một số cấu hình Enterprise có thể bổ sung hoặc đổi theo release; kiểm tra `influxdb3 serve --help-all` và config reference đúng phiên bản.

## 13. Kiểm tra cấu hình sau khi khởi động

Không nên chỉ nhìn file TOML hoặc Compose để kết luận server đã dùng đúng path. Hãy kiểm tra cấu hình runtime, filesystem và plugin visibility.

### 13.1. Kiểm tra filesystem

Trong host/container:

~~~bash
ls -la /var/lib/influxdb3/plugins
ls -la /var/lib/influxdb3/plugins/.venv
~~~

Kiểm tra:

- Plugin files có nằm dưới plugin directory không?
- Thư mục plugin multi-file có entry point `__init__.py` không?
- User chạy InfluxDB có quyền đọc code và ghi vào virtual environment không?
- Volume mount có đúng host path/container path không?
- Virtual environment có được giữ lại sau khi recreate container không?

### 13.2. Xem plugin đã được nạp

Với phiên bản có hỗ trợ lệnh CLI:

~~~bash
influxdb3 show plugins --token "$ADMIN_TOKEN"
~~~

Có thể xuất JSON:

~~~bash
influxdb3 show plugins --format json --token "$ADMIN_TOKEN"
~~~

Lệnh này dùng thông tin từ bảng hệ thống `system.plugin_files` trong database `_internal`. Bảng có thể cho biết plugin name, filename, full file path, size và thời điểm sửa đổi.

Trong một số release/kiến trúc process node, kết quả `show plugins` trên process-only node có thể không phản ánh đầy đủ do giới hạn đã ghi trong release notes. Khi đó đối chiếu file trên filesystem và logs của node, không kết luận plugin directory rỗng chỉ từ một kết quả CLI.

### 13.3. Kiểm tra startup logs

Khi Processing Engine không hoạt động, kiểm tra:

- Server có nhận được `plugin-dir` hay không.
- Đường dẫn có tồn tại trong namespace filesystem của process không.
- User service có quyền truy cập không.
- Binary có thư mục `python/` đi kèm không.
- Virtual environment có khởi tạo thành công không.
- Dependency có cài vào đúng environment không.
- Enterprise node có được gán process mode đúng không.

## 14. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Plugin API báo “No plugin directory configured” | Không có `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR` | Đặt path và restart server |
| Đặt biến plugin-dir rỗng nhưng Engine vẫn bật | Chuỗi rỗng không phải cách disable | Unset biến hoặc bỏ cấu hình |
| Docker chạy được nhưng không thấy plugin | Volume mount sai target hoặc path không khớp flag | So sánh mount target với giá trị plugin-dir |
| Permission denied khi tạo `.venv` | Service/container user không có quyền ghi | Cấp owner/permissions phù hợp |
| Container recreate làm mất plugin/dependency | Plugin dir hoặc venv không được mount persistent | Mount volume cho plugin directory hoặc custom venv |
| ImportError dù đã pip install package | Package được cài vào system Python hoặc venv khác | Dùng `influxdb3 install package` vào plugin environment |
| Plugin fail sau khi chuyển máy | Dùng venv tạo bằng system Python khác build | Dùng bundled Python của InfluxDB 3 |
| Server binary không khởi tạo Python | Di chuyển binary khỏi thư mục `python/` đi kèm | Khôi phục layout cài đặt |
| Core/Enterprise package báo deprecation | Cấu hình `--package-manager` từ trước 3.10 | Cập nhật theo config reference mới; hiểu `disabled` còn tương thích |
| Enterprise ingest/query node bất ngờ chạy plugin | Image/container kế thừa `INFLUXDB3_PLUGIN_DIR=/plugins` | Unset biến hoặc chỉ cấu hình trên process node |
| Plugin path bị từ chối | Path vượt khỏi plugin directory hoặc symlink thoát thư mục | Dùng path tương đối nằm trong plugin directory |
| Plugin từ `gh:` không tải được | Repository URL sai, không truy cập được hoặc file không tồn tại | Kiểm tra plugin-repo, network và path |
| Enterprise allowlist làm server không khởi động | File sai cú pháp, pip cũ hoặc tùy chọn cài package xung đột | Kiểm tra file, pip version và package management flags |

## 15. Bài thực hành: cấu hình Core trong Docker

### Bước 1 — Chọn layout

Chọn hai thư mục host:

~~~text
./influxdb-data/
./influxdb-plugins/
~~~

Data và plugins được tách riêng để backup và deploy độc lập.

### Bước 2 — Chuẩn bị quyền

Đối với official Docker image, cấp quyền ghi cho UID/GID 1500:1500 theo hướng dẫn cài đặt của image.

### Bước 3 — Khởi động server

~~~bash
docker run --rm \
  --name influxdb3-core \
  --publish 127.0.0.1:8181:8181 \
  --volume ./influxdb-data:/var/lib/influxdb3/data \
  --volume ./influxdb-plugins:/var/lib/influxdb3/plugins \
  influxdb:3-core influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

### Bước 4 — Xác minh virtual environment

Sau startup, kiểm tra:

~~~text
./influxdb-plugins/
├── .venv/
└── ...
~~~

Nếu chưa có plugin file, thư mục vẫn có thể chỉ chứa .venv. Điều đó không có nghĩa Processing Engine chưa được bật.

### Bước 5 — Cài dependency thử nghiệm

Sau khi tạo admin token và cấu hình CLI:

~~~bash
docker exec -it influxdb3-core influxdb3 install package requests
~~~

Xác nhận lệnh thành công và package được cài vào plugin environment. Không cài bằng pip của host.

### Bước 6 — Kiểm tra plugin visibility

Sau khi đã có plugin/trigger theo quy trình triển khai:

~~~bash
influxdb3 show plugins --token "$ADMIN_TOKEN"
~~~

Đối chiếu file path trả về với thư mục plugin đã mount.

## 16. Bài thực hành: Enterprise cluster có process node riêng

Giả sử cluster có ingest/query nodes và một process node độc lập. Trước khi cấu hình:

1. Xác nhận Enterprise server là 3.12.0 trở lên nếu cần standalone node chạy WAL triggers.
2. Chuẩn bị plugin directory persistent trên process node.
3. Chỉ đặt `--plugin-dir` trên process node; không để image environment tự bật process mode trên ingest/query nodes.
4. Đặt `--mode process` cùng plugin directory trên process node.
5. Cài cùng phiên bản plugin files và package dependencies theo release manifest.
6. Với allowlist, copy cùng file đến mọi node chạy Processing Engine.
7. Restart các process nodes sau khi thay đổi config/allowlist.

Ví dụ:

~~~bash
influxdb3 serve \
  --node-id process0 \
  --cluster-id cluster0 \
  --mode process \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Đây là ví dụ minh họa cho node mode và directory. Cluster hoàn chỉnh còn cần cấu hình internode communication, object store, license và các node ingest/query theo tài liệu Enterprise.

## 17. Checklist trước khi đưa cấu hình vào production

- [ ] Đã xác định Core hay Enterprise và đúng server release.
- [ ] Đã xác định cách cài: Docker, DEB/RPM hay binary/source.
- [ ] Plugin directory là path local hợp lệ và ổn định.
- [ ] Giá trị CLI và environment variable không mâu thuẫn.
- [ ] Nếu dùng systemd package, đã hiểu TOML được launcher chuyển thành environment.
- [ ] Docker volume mount đúng target và persistent qua container recreate.
- [ ] Service/container user có quyền đọc plugin code và ghi virtual environment.
- [ ] Binary và thư mục Python đi kèm vẫn ở đúng layout.
- [ ] Virtual environment dùng bundled Python của InfluxDB 3.
- [ ] Dependencies được cài vào đúng plugin environment.
- [ ] Đã xem deprecation của package-manager từ 3.10.
- [ ] Plugin repository dùng HTTPS/mirror phù hợp và có thể truy cập.
- [ ] Enterprise chỉ bật plugin directory trên node được chỉ định.
- [ ] Nếu dùng Enterprise allowlist, file hợp lệ, đồng nhất trên process nodes và pip đủ version.
- [ ] Đã kiểm tra startup logs và plugin visibility.
- [ ] Có quy trình backup/versioning cho plugin files và dependency manifest.

## 18. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
2. [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).
3. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
4. [InfluxDB 3 Core — Set up and activate Processing Engine](https://docs.influxdata.com/influxdb3/core/get-started/process/).
5. [InfluxDB 3 Core — Install plugin packages](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/install/package/).
6. [InfluxDB 3 Core — Docker setup and persistent plugin directory](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
7. [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/).
8. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/).
9. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).
10. [InfluxDB 3 Enterprise — Installation and DEB/RPM configuration](https://docs.influxdata.com/influxdb3/enterprise/install/).

**Điểm chốt:** `--plugin-dir` quyết định nơi InfluxDB 3 tải mã plugin và đồng thời bật Processing Engine. Plugin code nằm trong plugin directory; Python packages nằm trong virtual environment mặc định `<PLUGIN_DIR>/.venv` và phải dùng Python đi kèm InfluxDB 3. Hãy cấu hình đúng theo kiểu triển khai, mount/persist directory, cấp quyền cho service user và xác định đúng node Enterprise nào được chạy process mode trước khi deploy plugin.
