# Chuẩn bị thư mục, cổng và dữ liệu mẫu trước khi làm bài tập

Trong chương **Chuẩn bị môi trường và thao tác với container engine**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` hướng dẫn cách đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Trước khi bắt đầu các bài thực hành, cần chuẩn bị một workspace có cấu trúc rõ ràng, chọn các cổng có thể sử dụng và tạo dữ liệu mẫu nhất quán.

Việc chuẩn bị trước giúp bài tập có thể chạy lặp lại, dễ quan sát và dễ dọn dẹp. Người học biết file nào được mount vào container, cổng nào được công bố ra máy host, dữ liệu nào được giữ qua lần chạy và dữ liệu nào chỉ dùng tạm thời. Đây cũng là bước giảm lỗi do sai đường dẫn, cổng bị chiếm, quyền truy cập file hoặc dữ liệu cũ còn lưu trong volume.

## 1. Xác định phạm vi workspace cho bài thực hành

Mỗi bài thực hành nên có một thư mục gốc riêng. Các file đầu vào, cấu hình, dữ liệu bền vững và kết quả sinh ra cần được đặt ở vị trí dễ nhận biết. Cấu trúc thống nhất giúp các lệnh `docker run` và `docker compose` dùng đường dẫn tương đối ổn định, đồng thời tránh mount nhầm thư mục cá nhân hoặc dữ liệu của dự án khác.

Ví dụ, tạo workspace `container-lab` với cấu trúc:

```text
container-lab/
├── compose.yaml
├── .env.example
├── .gitignore
├── web/
│   └── index.html
├── data/
│   └── sample-products.csv
├── db/
│   └── init/
│       └── 001-schema.sql
└── output/
    └── .gitkeep
```

Ý nghĩa của từng thư mục:

| Đường dẫn | Nội dung | Cách sử dụng thường gặp |
| --- | --- | --- |
| `web/` | Trang HTML, CSS, JavaScript hoặc file tĩnh | Bind mount vào web server để quan sát thay đổi |
| `data/` | CSV, JSON hoặc dữ liệu đầu vào nhỏ | Mount chỉ đọc để container xử lý hoặc phục vụ tải xuống |
| `db/init/` | Script SQL khởi tạo schema và dữ liệu ban đầu | Mount vào thư mục init của image cơ sở dữ liệu |
| `output/` | Báo cáo hoặc file được bài tập sinh ra | Mount có quyền ghi từ container về host |
| `compose.yaml` | Khai báo service, port, mount, network và volume | Khởi chạy nhiều container cùng một môi trường |
| `.env.example` | Mẫu biến môi trường cho máy học viên | Sao chép thành `.env` rồi điều chỉnh giá trị cục bộ |
| `.gitignore` | Quy định file cục bộ không đưa vào Git | Tránh commit mật khẩu thử nghiệm và kết quả sinh ra |

Không cần tạo quá nhiều thư mục cho một bài đơn giản. Chỉ thêm thư mục khi có dữ liệu hoặc mục đích sử dụng rõ ràng. Đặt tên file và thư mục nhất quán, tránh dấu cách hoặc ký tự đặc biệt nếu các lệnh và script cần chạy trên nhiều hệ điều hành.

### Tạo cấu trúc thư mục

Trên Linux hoặc macOS:

```bash
mkdir -p container-lab/web
mkdir -p container-lab/data
mkdir -p container-lab/db/init
mkdir -p container-lab/output
cd container-lab
touch output/.gitkeep
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path `
  .\container-lab\web, `
  .\container-lab\data, `
  .\container-lab\db\init, `
  .\container-lab\output

Set-Location .\container-lab
New-Item -ItemType File -Force .\output\.gitkeep
```

Các lệnh `-Force` hoặc `mkdir -p` cho phép tạo thư mục nếu chưa tồn tại. Nếu thư mục đã có dữ liệu từ bài trước, hãy kiểm tra nội dung trước khi ghi đè file. Luôn chạy các lệnh tiếp theo từ thư mục gốc `container-lab` để đường dẫn tương đối trong Compose được diễn giải đúng.

## 2. Chuẩn bị file cấu hình và dữ liệu mẫu

Một bộ dữ liệu mẫu tốt nên nhỏ, dễ đọc, có cấu trúc ổn định và không chứa thông tin cá nhân thật. Dữ liệu giả lập giúp tất cả học viên nhận được kết quả gần giống nhau, thuận tiện so sánh log, truy vấn và output.

### Trang web mẫu

Tạo `web/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Container Lab</title>
</head>
<body>
  <h1>Container Lab</h1>
  <p>Trang web mẫu được mount từ workspace trên máy host.</p>
  <p><a href="/data/sample-products.csv">Tải dữ liệu sản phẩm mẫu</a></p>
</body>
</html>
```

File này giúp kiểm tra bind mount và port mapping. Khi chỉnh sửa nội dung trên host, web server có thể phục vụ phiên bản mới mà không cần build lại image, vì thư mục được mount trực tiếp vào container.

### Dữ liệu CSV mẫu

Tạo `data/sample-products.csv`:

```csv
id,name,category,price
101,Notebook,stationery,4.50
102,Pen,stationery,1.25
103,Water Bottle,accessories,12.00
104,Desk Lamp,home,24.90
105,USB Cable,electronics,6.75
```

Giữ hàng tiêu đề, kiểu dữ liệu và cách viết số nhất quán. Ví dụ này dùng dấu phẩy làm dấu phân cách, mã định danh dạng số nguyên và giá dạng số thập phân với dấu chấm. Nếu bài tập yêu cầu đọc CSV bằng chương trình, cần thống nhất encoding UTF-8 và cách xử lý dấu phân cách, dấu nháy kép hoặc ký tự xuống dòng.

### Script khởi tạo cơ sở dữ liệu

Tạo `db/init/001-schema.sql`:

```sql
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0)
);

INSERT INTO products (id, name, category, price) VALUES
    (101, 'Notebook', 'stationery', 4.50),
    (102, 'Pen', 'stationery', 1.25),
    (103, 'Water Bottle', 'accessories', 12.00),
    (104, 'Desk Lamp', 'home', 24.90),
    (105, 'USB Cable', 'electronics', 6.75)
ON CONFLICT (id) DO NOTHING;
```

Script tạo bảng và chèn các bản ghi giả lập. `ON CONFLICT DO NOTHING` giúp câu lệnh insert không thêm lại các hàng có cùng khóa chính nếu script được thực thi trong một ngữ cảnh đã có dữ liệu. Với image PostgreSQL chính thức, script trong `/docker-entrypoint-initdb.d` thường chỉ chạy khi thư mục dữ liệu của database được khởi tạo lần đầu và còn trống. Chỉnh sửa script sau khi volume đã có database không tự động chạy lại script.

## 3. Phân biệt bind mount, named volume và thư mục output

Chuẩn bị dữ liệu cần xác định dữ liệu nằm trên host hay thuộc vòng đời của container. Ba kiểu lưu trữ thường gặp có mục đích khác nhau:

| Kiểu lưu trữ | Dữ liệu nằm ở đâu? | Dùng khi nào? |
| --- | --- | --- |
| Bind mount | Một đường dẫn cụ thể trên máy host | Chia sẻ source code, file mẫu, cấu hình hoặc kết quả bài tập |
| Named volume | Do container engine quản lý | Lưu dữ liệu bền vững như database, không phụ thuộc thư mục làm việc |
| Writable layer | Lớp ghi của container | Lưu thay đổi tạm thời trong vòng đời container |

Ví dụ bind mount thư mục web ở chế độ chỉ đọc:

```bash
docker run --rm -d \
  --name lab-web \
  -p 127.0.0.1:8080:80 \
  --mount type=bind,source="$(pwd)/web",target=/usr/share/nginx/html,readonly \
  nginx:alpine
```

`source` là thư mục trên host; `target` là đường dẫn bên trong container. Tùy hệ điều hành và shell, cách biểu diễn đường dẫn tuyệt đối có thể khác nhau. Với PowerShell, có thể dùng đường dẫn đầy đủ lấy từ `Resolve-Path .\web` hoặc cú pháp mount tương ứng của Docker Desktop. Nếu đường dẫn nguồn không tồn tại, Docker có thể báo lỗi hoặc tạo đường dẫn theo cách phụ thuộc kiểu mount và nền tảng; hãy tạo và xác minh thư mục trước.

Với Compose, đường dẫn bind mount tương đối thường được tính từ thư mục chứa file Compose. Ví dụ `./web:/usr/share/nginx/html:ro` trỏ tới thư mục `web` bên cạnh `compose.yaml`. Điều này làm workspace dễ di chuyển hơn khi toàn bộ thư mục dự án được giữ nguyên.

Đối với database, dùng named volume để dữ liệu tồn tại qua lần xóa và tạo lại container:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Writable layer của container không phải nơi phù hợp để giữ dữ liệu cần bảo toàn. Nếu container bị xóa và tạo lại, lớp ghi cũ không được tự động chuyển sang container mới. Hãy lưu dữ liệu cần giữ trong bind mount hoặc named volume theo đúng mục đích.

## 4. Lập kế hoạch cổng trước khi khởi chạy

Một dịch vụ mạng trong container thường lắng nghe trên một cổng nội bộ. Để truy cập từ host hoặc máy khác, engine có thể ánh xạ cổng host tới cổng container. Cần phân biệt rõ hai số cổng:

```text
Client trên máy host
        |
        | http://127.0.0.1:8080
        v
Host port 8080
        |
        | Port mapping
        v
Container port 80 -> Nginx
```

Trong lệnh `-p 127.0.0.1:8080:80`, `8080` là cổng trên host, `80` là cổng bên trong container và `127.0.0.1` giới hạn địa chỉ bind ở loopback của host. Client truy cập `http://127.0.0.1:8080`; Nginx tiếp tục lắng nghe ở cổng 80 trong container.

### Lập bảng cổng cho bài tập

Trước khi chạy, ghi rõ service, cổng container, cổng host và phạm vi truy cập:

| Dịch vụ mẫu | Cổng container | Cổng host đề xuất | Phạm vi |
| --- | ---: | ---: | --- |
| Nginx web | 80/TCP | 8080/TCP | Chỉ loopback máy host |
| PostgreSQL | 5432/TCP | 15432/TCP | Chỉ loopback nếu cần client từ host |
| Ứng dụng API mẫu | 8080/TCP | 18080/TCP | Chỉ loopback trong bài tập cục bộ |

Đây là các giá trị minh họa, không phải cổng được bảo đảm luôn trống. Hãy kiểm tra máy trước khi chọn. Tránh dùng cùng một cổng host cho hai service đang chạy đồng thời. Nhiều container có thể cùng lắng nghe cổng 80 bên trong, nhưng mỗi ánh xạ ra host phải dùng một tổ hợp địa chỉ/cổng không xung đột.

### Kiểm tra cổng đang được sử dụng

Trên Linux:

```bash
sudo ss -ltnp
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
sudo lsof -nP -iTCP:15432 -sTCP:LISTEN
```

Trên macOS, `lsof` thường có sẵn:

```bash
lsof -nP -iTCP:8080 -sTCP:LISTEN
lsof -nP -iTCP:15432 -sTCP:LISTEN
```

Trên Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080,15432 -ErrorAction SilentlyContinue
```

Nếu cổng đã có tiến trình lắng nghe, xác định tiến trình đó có cần thiết hay không. Có thể chọn cổng host khác hoặc dừng dịch vụ cục bộ nếu được phép. Không kết thúc tiến trình lạ chỉ để giải phóng cổng.

### Chỉ công bố cổng khi cần thiết

`EXPOSE` trong Dockerfile chủ yếu là metadata mô tả cổng ứng dụng dự kiến sử dụng; nó không tự công bố cổng ra host. `expose` trong Compose mô tả cổng có thể truy cập giữa các service trên network được chia sẻ; nó cũng không tạo port mapping ra host. `ports` mới khai báo ánh xạ cổng host tới container.

Với bài tập cục bộ, ưu tiên bind vào `127.0.0.1` để dịch vụ chỉ truy cập được từ máy host. Ví dụ:

```yaml
ports:
  - "127.0.0.1:8080:80"
```

Nếu bỏ địa chỉ bind và dùng `"8080:80"`, engine thường công bố cổng trên các giao diện mạng của host theo cấu hình nền tảng. Điều này có thể khiến thiết bị khác trong mạng truy cập được. Chỉ dùng phạm vi rộng khi bài tập thực sự yêu cầu và firewall đã được xem xét.

Với cơ sở dữ liệu chỉ được service khác trong cùng Compose project sử dụng, thường không cần `ports`. Service khác có thể kết nối tới hostname `db` và cổng `5432` qua network mặc định của Compose. Nếu cần kết nối từ ứng dụng client trên host, mới thêm ánh xạ loopback, chẳng hạn `127.0.0.1:15432:5432`.

### Phân biệt port mapping với cổng ứng dụng lắng nghe

Port mapping chỉ chuyển tiếp lưu lượng; nó không làm ứng dụng tự động lắng nghe trên cổng container. Ứng dụng phải bind vào địa chỉ phù hợp bên trong container, thường là `0.0.0.0` hoặc giao diện container, thay vì chỉ bind `127.0.0.1` trong namespace riêng. Nếu ứng dụng chỉ lắng nghe loopback nội bộ, lưu lượng chuyển tiếp từ host có thể không đến được ứng dụng.

## 5. Chuẩn bị biến môi trường và file bỏ qua Git

Thông tin cấu hình thay đổi theo máy, như tên database hoặc mật khẩu thử nghiệm, nên được tách khỏi file Compose. Tạo `.env.example`:

```dotenv
POSTGRES_DB=labdb
POSTGRES_USER=labuser
POSTGRES_PASSWORD=lab-local-password
```

Sao chép thành `.env` trong thư mục gốc workspace.

Linux/macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Đây là mật khẩu giả lập chỉ dùng trong môi trường học tập cục bộ. Không tái sử dụng mật khẩu này cho hệ thống thật, không đưa secret thật vào image, Dockerfile hoặc kho mã nguồn. File `.env` cần được bỏ qua bởi Git.

Ví dụ `.gitignore`:

```gitignore
.env
output/*
!output/.gitkeep
```

`.env.example` có thể commit vì chỉ chứa giá trị mẫu không nhạy cảm. `.env` được mỗi học viên tạo tại máy của mình. Nếu bài tập yêu cầu biến môi trường khác, thêm tên biến và giá trị mẫu vào `.env.example`, sau đó cập nhật `.env` tương ứng.

## 6. Ghép workspace thành môi trường thực hành bằng Compose

Sau khi có thư mục, file web, CSV, SQL và `.env`, tạo `compose.yaml` ở thư mục gốc:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./web:/usr/share/nginx/html:ro
      - ./data:/usr/share/nginx/html/data:ro

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-labdb}
      POSTGRES_USER: ${POSTGRES_USER:-labuser}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-lab-local-password}
    ports:
      - "127.0.0.1:15432:5432"
    volumes:
      - db-data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db-data:
```

Compose tạo một network mặc định cho project. Các service có thể phân giải tên nhau qua DNS nội bộ: một ứng dụng trong cùng network dùng hostname `db` và cổng `5432` để kết nối PostgreSQL. Cổng `15432` chỉ phục vụ kết nối từ host trong ví dụ này. Nginx phục vụ `index.html` và CSV qua cổng host `8080`.

Health check dùng `pg_isready` để kiểm tra PostgreSQL đã sẵn sàng nhận kết nối. Trạng thái health có thể chuyển từ `starting` sang `healthy`; điều này giúp phân biệt container đang chạy với database đã sẵn sàng. Health check không thay thế việc kiểm tra schema hoặc truy vấn dữ liệu.

Nếu không cần truy cập database từ host, có thể bỏ phần `ports` của service `db`; service web hoặc ứng dụng khác vẫn kết nối nội bộ bằng `db:5432`. Đây là cách giảm số cổng công bố ra host trong các bài tập nhiều service.

## 7. Kiểm tra cấu hình trước khi khởi chạy

Trước khi tạo container, kiểm tra cấu trúc file và biến môi trường. Một số lỗi thường gặp là chạy lệnh ở sai thư mục, chưa tạo `.env`, mount nhầm đường dẫn hoặc khai báo YAML sai thụt lề.

```bash
# Xác nhận đang ở thư mục dự án
pwd
find . -maxdepth 3 -type f -print

# Kiểm tra file Compose sau khi nội suy biến môi trường
docker compose config
```

Trên Windows PowerShell, có thể liệt kê file bằng:

```powershell
Get-Location
Get-ChildItem -Recurse -File | Select-Object FullName
docker compose config
```

`docker compose config` hiển thị cấu hình cuối cùng sau khi xử lý biến môi trường và hợp nhất các file Compose. Vì đầu ra có thể chứa giá trị biến môi trường nhạy cảm, không nên đăng nguyên văn lên nơi công khai hoặc đưa vào log chia sẻ.

Kiểm tra quyền đọc/ghi của thư mục mount. Thư mục `web/`, `data/` và `db/init/` chỉ cần đọc trong ví dụ này; `output/` cần quyền ghi nếu bài tập yêu cầu container tạo file. Trên Linux, UID/GID bên trong container có thể khác người dùng host, nên cần xác minh quyền sở hữu và mode. Tránh giải quyết lỗi quyền bằng cách cấp quyền ghi rộng cho toàn bộ workspace.

## 8. Khởi chạy và xác minh môi trường mẫu

Từ thư mục gốc `container-lab`, chạy:

```bash
# Kiểm tra cấu hình
docker compose config

# Tải image và khởi chạy các service
docker compose up -d

# Xem trạng thái service
docker compose ps

# Xem log nếu có service chưa sẵn sàng
docker compose logs --tail=100 web db
```

Kiểm tra trang web và dữ liệu CSV:

```bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/data/sample-products.csv
```

Có thể mở `http://127.0.0.1:8080/` trong trình duyệt. Nếu web server trả về trang Nginx mặc định thay vì nội dung bài tập, kiểm tra lại bind mount `./web`. Nếu trả về lỗi không kết nối, kiểm tra service, port mapping, cổng host và log.

Kiểm tra dữ liệu PostgreSQL bên trong container:

```bash
docker compose exec db psql -U labuser -d labdb \
  -c "SELECT id, name, category, price FROM products ORDER BY id;"
```

Nếu database chưa sẵn sàng, đợi health check hoặc xem log bằng `docker compose logs db`. Nếu bảng chưa tồn tại, kiểm tra script `db/init/001-schema.sql` và trạng thái volume `db-data`. Thư mục init chỉ chạy tự động khi database được khởi tạo lần đầu trên data directory trống.

Sau khi sửa `web/index.html`, tải lại trang để xác nhận bind mount phản ánh thay đổi. Sau khi sửa SQL init, lưu ý database hiện tại không tự chạy lại script vì named volume vẫn chứa dữ liệu đã khởi tạo.

## 9. Xử lý xung đột cổng và lỗi mount

### Cổng host đã được sử dụng

Nếu `docker compose up` báo không thể bind cổng, kiểm tra tiến trình đang lắng nghe trên host. Có thể đổi cổng host trong `compose.yaml`, ví dụ từ `127.0.0.1:8080:80` thành `127.0.0.1:18080:80`, rồi chạy lại:

```bash
docker compose up -d
docker compose ps
```

URL truy cập cũng phải đổi thành `http://127.0.0.1:18080/`. Cổng container vẫn là 80; chỉ cổng host thay đổi. Với Compose, sau khi sửa cấu hình, lệnh `up -d` sẽ áp dụng cấu hình mới cho service cần thay đổi.

### Mount sai đường dẫn hoặc không đọc được file

Kiểm tra ba điều:

1. Lệnh được chạy từ thư mục chứa `compose.yaml` hoặc đường dẫn được khai báo đúng theo vị trí file Compose.
2. Thư mục nguồn tồn tại và chứa đúng file mong đợi.
3. Docker Desktop được phép chia sẻ đường dẫn đó; trên Linux, quyền đọc/ghi và nhãn bảo mật như SELinux được cấu hình phù hợp.

Khi bind mount một thư mục rỗng vào thư mục trong image vốn có file, nội dung image ở vị trí mount có thể bị che khuất. Vì vậy, nếu mount nhầm thư mục rỗng vào web root, trang mặc định của image có thể không còn xuất hiện. Hãy xác minh nội dung thư mục host trước khi mount.

### Quyền truy cập file

Container có thể chạy với UID/GID khác người dùng host. Với thư mục chỉ đọc, cấp quyền đọc tối thiểu; với output, chỉ cấp quyền ghi cho thư mục kết quả. Một số nền tảng desktop xử lý ánh xạ quyền khác Linux native, vì vậy nên thử một thao tác đọc/ghi nhỏ trước khi chạy bài lớn.

## 10. Dữ liệu mẫu, tính lặp lại và an toàn

Một bộ dữ liệu mẫu nên đáp ứng các nguyên tắc sau:

- **Không chứa dữ liệu thật nhạy cảm:** dùng tên, email, mã khách hàng và giao dịch giả lập; không đưa dữ liệu cá nhân hoặc bí mật công ty vào image hay workspace bài tập.
- **Kích thước phù hợp:** bắt đầu với vài bản ghi để kiểm tra logic; chỉ tăng dữ liệu khi bài tập cần đo hiệu năng.
- **Có schema rõ ràng:** ghi tên cột, kiểu dữ liệu, đơn vị, múi giờ và quy tắc null nếu có.
- **Kết quả xác định:** dữ liệu đầu vào ổn định giúp người học so sánh output và phát hiện lỗi.
- **Encoding nhất quán:** ưu tiên UTF-8; thống nhất dấu phân cách và quy tắc xuống dòng.
- **Có thể tái tạo:** lưu script tạo dữ liệu hoặc seed trong workspace để các lần chạy sau có thể khôi phục.
- **Tách input và output:** không để chương trình ghi đè file nguồn; dành riêng thư mục output cho kết quả.

Với dữ liệu lớn hoặc database cần giữ lâu dài, dùng volume và quy trình backup phù hợp. Không coi volume của bài tập là bản sao lưu. Một thao tác xóa volume có thể xóa dữ liệu database mà không thể khôi phục nếu không có backup.

## 11. Dọn dẹp sau bài thực hành

Khi hoàn thành, dừng các service và xóa container/network do Compose project tạo:

```bash
docker compose down
```

Lệnh này giữ named volume `db-data`, do đó dữ liệu PostgreSQL còn lại để tiếp tục bài sau. Nếu muốn reset hoàn toàn database mẫu và chấp nhận xóa dữ liệu trong volume của project, có thể dùng:

```bash
docker compose down -v
```

`-v` xóa named volume được khai báo trong project cùng container/network liên quan. Chỉ dùng khi chắc chắn volume đó chứa dữ liệu có thể bỏ. Không xóa volume dùng chung hoặc dữ liệu cần giữ. Các file bind mount như `web/`, `data/` và `db/init/` vẫn nằm trên host; Compose không xóa các file này.

Để xem volume và network còn lại:

```bash
docker volume ls
docker network ls
docker ps -a
```

Nếu bài tập tạo file trong `output/`, hãy giữ lại kết quả cần nộp hoặc xóa các file tạm theo hướng dẫn bài tập. Không dùng lệnh dọn dẹp toàn cục như `docker system prune -a --volumes` chỉ để kết thúc một bài đơn lẻ; lệnh đó có phạm vi ảnh hưởng rộng tới tài nguyên Docker khác trên máy.

## 12. Checklist trước khi bắt đầu bài tập

| Hạng mục | Điều cần xác nhận |
| --- | --- |
| Workspace | Có thư mục gốc và các thư mục `web`, `data`, `db/init`, `output` |
| File mẫu | HTML, CSV và SQL đã được tạo; nội dung dùng dữ liệu giả lập |
| Cấu hình | `compose.yaml` hợp lệ; `.env` được tạo từ `.env.example` |
| Git | `.env` và output tạm được bỏ qua theo `.gitignore` |
| Port | Host port còn trống; phân biệt port host và port container |
| Phạm vi mạng | Chỉ công bố cổng cần thiết; ưu tiên bind loopback cho lab cục bộ |
| Mount | Đường dẫn nguồn tồn tại; quyền đọc/ghi phù hợp; dữ liệu cần giữ dùng volume |
| Engine | CLI kết nối đúng Docker context; server engine hoạt động |
| Dữ liệu | Schema, encoding và dữ liệu seed rõ ràng; database health check đạt |
| Dọn dẹp | Biết khi nào dùng `down` và khi nào `down -v`; xác định dữ liệu cần giữ |

## Những ngộ nhận thường gặp

**“Cổng trong container giống cổng trên máy host.”** Hai cổng là hai đầu của port mapping. Ứng dụng lắng nghe ở cổng container; client host truy cập cổng host đã ánh xạ.

**“Khai báo `EXPOSE` là đã mở cổng ra ngoài.”** `EXPOSE` là metadata. Muốn truy cập từ host cần port mapping bằng `ports` hoặc tùy chọn `-p`.

**“Dữ liệu trong container luôn được giữ sau khi xóa container.”** Dữ liệu ở writable layer gắn với vòng đời container. Dữ liệu cần giữ phải được đặt trong bind mount hoặc named volume.

**“Sửa script SQL init là database tự cập nhật.”** Script init của image PostgreSQL chính thức chỉ chạy khi data directory được khởi tạo lần đầu. Volume cũ vẫn giữ database đã tồn tại.

**“Cứ dùng `0.0.0.0` để mọi máy truy cập được là tốt.”** Bind ra mọi giao diện có thể làm dịch vụ lộ trên mạng. Bài tập cục bộ nên ưu tiên `127.0.0.1` và chỉ mở rộng phạm vi khi có yêu cầu.

**“Xóa container là xóa luôn mọi dữ liệu.”** Container, bind mount và named volume có vòng đời khác nhau. `docker compose down` thường giữ named volume; `docker compose down -v` mới xóa volume của project.

## Kết luận

Chuẩn bị workspace, cổng và dữ liệu mẫu là bước nền tảng để bài tập container có thể chạy nhất quán và dễ tái tạo. Một cấu trúc thư mục rõ ràng giúp quản lý source, input, seed và output; kế hoạch port mapping tránh xung đột và giới hạn phạm vi truy cập; bind mount và named volume giữ dữ liệu theo đúng vòng đời; dữ liệu mẫu giả lập giúp kiểm tra kết quả mà không phụ thuộc dữ liệu thật.

Trước khi bắt đầu, hãy xác nhận file và thư mục tồn tại, Compose render được cấu hình, cổng host còn trống, mount có quyền phù hợp và container mẫu trả về kết quả mong đợi. Khi hiểu rõ cách dữ liệu và cổng được nối giữa host với container, người học có thể tập trung vào nội dung bài thực hành và kiểm soát tốt hơn việc khởi chạy, lặp lại và dọn dẹp môi trường.
