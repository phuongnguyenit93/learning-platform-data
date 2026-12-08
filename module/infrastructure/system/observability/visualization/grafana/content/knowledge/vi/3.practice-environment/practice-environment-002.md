# Chọn chạy cục bộ bằng container và cố định phiên bản

> **Chương:** Môi trường thực hành  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Bối cảnh học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Trong các bài thực hành Grafana, một môi trường dễ khởi động, có thể xóa rồi dựng lại và ít khác biệt giữa các máy giúp người học tập trung vào truy vấn và điều tra. **Container** phù hợp cho mục đích này: ứng dụng Grafana cùng các thư viện của nó được đóng gói trong image, còn cấu hình chạy, cổng truy cập và nơi lưu dữ liệu được mô tả tường minh. Để các bước thực hành tái lập được, cần **cố định phiên bản image**, giữ dữ liệu ngoài vòng đời container và kiểm tra kết nối tới các nguồn metrics, logs, traces.

Sau bài học, người học có thể chọn khi nào nên chạy Grafana cục bộ bằng container, dựng một instance với Docker Compose, phân biệt tag phiên bản và image digest, kiểm chứng phiên bản đang chạy, bảo toàn dữ liệu sau khi tạo lại container, đồng thời nhận biết giới hạn của một Grafana cục bộ khi kết nối Prometheus, Loki và Tempo.

## 1. Khi nào nên chọn container?

| Phương án | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|
| **Docker/Podman và Compose** | Thực hành trên máy cá nhân, cần dựng lại nhanh, chia sẻ cấu hình giữa thành viên | Phải có container runtime; cần hiểu volume, network, cổng và image |
| Cài trực tiếp trên hệ điều hành | Muốn dùng Grafana như một dịch vụ hệ thống, cần tích hợp chặt với host | Cài đặt/cập nhật và xử lý xung đột phụ thuộc theo từng máy |
| Grafana đã triển khai sẵn của tổ chức | Bài học tập trung vào dashboards, Explore và dữ liệu dùng chung | Cần quyền truy cập; không tự kiểm soát được version và data source |
| Kubernetes hoặc dịch vụ được quản lý | Thực hành vận hành phân tán, tự động triển khai, mô hình production | Thêm nhiều thành phần vượt quá nhu cầu học panel đầu tiên |

**Lựa chọn cho bài này:** một container Grafana chạy qua **Docker Compose** trên máy cá nhân. Nó đủ để học đăng nhập, Explore, panel, variable, transformation, dashboard, phân quyền cơ bản và lưu cấu hình. Khi cần metrics/logs/traces thực, thêm hoặc kết nối các data source tương ứng; Grafana **không tự sinh dữ liệu ứng dụng** chỉ vì container đã chạy.

### Điều kiện đầu vào

- Máy có Docker Engine và plugin **Docker Compose V2** (hoặc nền tảng cung cấp hai khả năng tương đương). Trên Windows/macOS, Docker Desktop thường là cách chuẩn bị đơn giản; trên Linux có thể dùng Engine và plugin Compose.
- Có quyền chạy container, tải image và truy cập cổng localhost. Máy cần đủ tài nguyên cho Grafana cùng các nguồn dữ liệu bổ sung nếu định chạy toàn bộ stack.
- Biết thao tác với terminal, cú pháp YAML cơ bản và ý nghĩa của `image`, `ports`, `environment`, `volumes`.
- Có một **phiên bản Grafana cụ thể** đã được nhóm học tập kiểm thử; ví dụ `12.0.0` trong phần minh họa dưới đây là **mốc cố định để luyện tập**, không có nghĩa là phiên bản mới nhất hoặc bản được khuyến nghị về bảo mật ở thời điểm triển khai.
- Nếu dùng Prometheus, Loki hoặc Tempo, cần biết địa chỉ thực tế của từng dịch vụ và chuẩn bị dữ liệu thử nghiệm có thể truy vấn.

Kiểm tra công cụ trước khi tạo môi trường:

~~~console
docker version
docker compose version
docker info
~~~

`docker version` cho biết client/server, `docker compose version` xác minh plugin, còn `docker info` giúp kiểm tra Docker Engine có chạy và tài khoản có quyền kết nối hay không. Khi lệnh báo lỗi không kết nối được daemon, hãy khởi động runtime hoặc sửa quyền truy cập trước khi thử khởi động Grafana.

## 2. Hiểu ba thứ phải cố định và một thứ phải giữ lại

Một thí nghiệm tái lập được cần phân biệt:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| **Image repository** | `grafana/grafana` | Nơi phát hành image Grafana |
| **Version tag** | `12.0.0` | Tên phiên bản được chỉ định khi tải image; rõ ràng hơn `latest` |
| **Image digest** | `sha256:...` | Mã băm định danh nội dung image theo manifest; pin bằng digest để khớp đúng artifact |
| **Volume dữ liệu** | `grafana-data` | Giữ database, dashboard và dữ liệu nội bộ mà Grafana lưu tại `/var/lib/grafana` |

Ví dụ `grafana/grafana:12.0.0` có **tag phiên bản chính xác**; nó tránh việc phiên bản tự nhảy theo tag `latest`. Tuy nhiên, tag về nguyên tắc có thể được nhà phát hành cập nhật trỏ sang image khác. Khi cần tái lập chặt chẽ giữa nhiều máy hoặc pipeline CI, dùng **digest lấy từ registry đã xác minh**. Dù pin bằng digest, vẫn cần ghi rõ kiến trúc CPU và các tùy chọn triển khai có ảnh hưởng tới hành vi.

Đừng nhầm **cố định version ứng dụng** với **bảo toàn dữ liệu**: ghim tag không ngăn việc mất dashboard nếu đặt dữ liệu bên trong filesystem tạm thời của container. Ngược lại, volume giữ dữ liệu nhưng không bảo đảm dashboard tiếp tục tương thích khi nâng cấp Grafana tùy ý.

## 3. Mô hình một container Grafana cục bộ

~~~mermaid
flowchart LR
    B["Trình duyệt trên máy học"] -->|"http://127.0.0.1:3000"| G["Grafana container"]
    G <-->|"lưu cấu hình, dashboard"| V[("Named volume: grafana-data")]
    G -.->|"Prometheus query API"| P["Prometheus (nếu có)"]
    G -.->|"LogQL"| L["Loki (nếu có)"]
    G -.->|"TraceQL / trace API"| T["Tempo (nếu có)"]
~~~

Sơ đồ có hai ranh giới:

1. **Ranh giới truy cập:** cổng `3000` của Grafana chỉ mở trên loopback `127.0.0.1` của máy chạy container; đây là cấu hình thích hợp cho bài thực hành trên máy cá nhân.
2. **Ranh giới lưu trữ:** volume gắn vào `/var/lib/grafana` tồn tại riêng với container. Lệnh tạo lại container không xóa volume nếu người dùng không yêu cầu xóa volume.

Các đường nét đứt tới Prometheus, Loki, Tempo chỉ có khi bạn **đã triển khai hoặc có quyền truy cập** các dịch vụ này. Không nên kiểm chứng dashboard metrics bằng cách giả định Grafana mới cài đã có các metric nghiệp vụ.

## 4. Viết Docker Compose với image được ghim phiên bản

Tạo một thư mục thực hành riêng, chẳng hạn `grafana-lab/`, rồi chuẩn bị file `compose.yaml` với nội dung:

~~~yaml
services:
  grafana:
    image: grafana/grafana:12.0.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SERVER_HTTP_PORT: "3000"
      GF_SECURITY_ADMIN_USER: "admin"
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:?Set a local Grafana admin password}
    volumes:
      - grafana-data:/var/lib/grafana

volumes:
  grafana-data:
~~~

**Giải thích cấu hình:**

- `services.grafana.image` chọn chính xác một tag Grafana cho bài tập. Đây là image Grafana; **không** bao gồm Prometheus/Loki/Tempo.
- `restart: unless-stopped` giúp container được khởi động lại theo chính sách của Docker sau khi dịch vụ/runtime khởi động; dừng thủ công vẫn được tôn trọng theo hành vi chính sách.
- `"127.0.0.1:3000:3000"` ánh xạ cổng host vào cổng container nhưng giới hạn truy cập từ máy cục bộ. Nếu `3000` của host đã bị chiếm, có thể đổi thành `"127.0.0.1:3300:3000"` và truy cập qua `http://127.0.0.1:3300`.
- `GF_SECURITY_ADMIN_USER` và `GF_SECURITY_ADMIN_PASSWORD` cấu hình tài khoản quản trị khởi tạo. Đối với một database Grafana đã được tạo trước đó, thay biến môi trường password có thể **không thay lại mật khẩu** của tài khoản đã tồn tại; hãy dùng cơ chế reset phù hợp khi cần.
- `grafana-data:/var/lib/grafana` dùng **named volume**, giúp Docker quản lý vùng lưu trữ độc lập với container. Trên máy cá nhân, nó giảm rủi ro sai quyền sở hữu file khi so với bind mount host.

### Cung cấp mật khẩu thực hành

Compose yêu cầu biến môi trường `GRAFANA_ADMIN_PASSWORD`. Có thể cung cấp qua môi trường shell hoặc file `.env` cục bộ trong thư mục thực hành:

~~~dotenv
GRAFANA_ADMIN_PASSWORD=<mat-khau-rieng-do-ban-tao>
~~~

Hãy thay phần giữ chỗ trong dấu `<...>` bằng một giá trị bí mật thực tế **trước khi chạy**. File `.env` và những file chứa secret phải được loại khỏi Git; không dùng mật khẩu production trong môi trường học tập. Giá trị được Compose thay vào môi trường container, có thể xuất hiện trong đầu ra cấu hình/kiểm tra container, vì vậy cách này phù hợp với **lab cục bộ**, không phải hướng dẫn bảo vệ secret cho hệ production. Khi triển khai môi trường nhạy cảm, sử dụng cơ chế secret thích hợp với nền tảng đang dùng.

Chú ý: trường `version:` ở đầu Compose YAML không cần thiết với Compose V2; **nó không dùng để cố định phiên bản Grafana**. Phiên bản Grafana được chọn ở trường `image`.

## 5. Chạy và xác minh môi trường

Từ thư mục chứa `compose.yaml`, thực hiện lần lượt:

~~~console
docker compose config --images
docker compose pull grafana
docker compose up -d
docker compose ps
docker compose logs --tail=80 grafana
~~~

Lệnh `config --images` cho biết image đã được Compose phân giải từ file cấu hình; `pull` tải image trước khi chạy; `up -d` khởi tạo container nền; `ps` kiểm tra trạng thái và ánh xạ cổng; `logs` dùng để xác nhận quá trình Grafana khởi động hoặc tìm lỗi quyền ghi, cấu hình, database.

Sau đó mở **`http://127.0.0.1:3000`**. Đăng nhập bằng người dùng `admin` và mật khẩu đã đặt, rồi xác nhận giao diện hoạt động. Có thể kiểm tra API health từ host:

~~~console
curl http://127.0.0.1:3000/api/health
~~~

Phản hồi hợp lệ thường chứa thông tin `database`, `version` và `commit`. Nếu dùng Windows PowerShell, `curl` có thể là alias của `Invoke-WebRequest`; cũng có thể mở URL health trực tiếp trong trình duyệt hoặc dùng `curl.exe`.

**Tiêu chí đạt:** container đang chạy, web UI truy cập được, endpoint health trả lời và phiên bản hiển thị phù hợp tag đã chọn. Chỉ thấy container trong danh sách `docker ps` **chưa đủ** để kết luận Grafana đã sẵn sàng nhận truy vấn.

### Kiểm tra phiên bản image thực tế

Xem image và phiên bản container đang sử dụng:

~~~console
docker compose images
docker image inspect grafana/grafana:12.0.0 --format '{{index .RepoDigests 0}}'
~~~

Lệnh thứ hai trả về một tham chiếu dạng `grafana/grafana@sha256:...` nếu có RepoDigest đã ghi nhận sau khi pull. **Không tự bịa hoặc sao chép một digest từ ví dụ**: phải lấy digest từ image/registry bạn đang dùng. Có thể thay tag trong Compose bằng tham chiếu digest đã được xác minh, ví dụ theo mẫu:

~~~yaml
services:
  grafana:
    image: grafana/grafana@sha256:<digest-da-xac-minh>
~~~

Đây là **mảnh cấu hình minh họa**, không phải một file Compose đầy đủ và không thể chạy cho tới khi thay placeholder bằng digest thật. Khi cần hỗ trợ cả `amd64` và `arm64`, hãy kiểm tra digest biểu diễn manifest đa kiến trúc hay image của một nền tảng riêng, tránh ghim nhầm image chỉ chạy trên một kiến trúc. Ghi kèm tag và digest trong tài liệu môi trường để dễ hiểu phiên bản, kiểm toán và tái hiện.

Đối với một bài lab ngắn, **tag đầy đủ** đã là bước cải thiện lớn so với `latest`. Đối với bài nộp dùng để so sánh kết quả hoặc tự động triển khai, ưu tiên digest sau khi đã xác minh nguồn phát hành.

## 6. Bảo toàn dashboard, user và data source khi tạo lại container

Grafana thường lưu dashboard, user, cấu hình data source tạo trong UI và metadata khác trong database nội bộ. Với cấu hình cục bộ thông dụng, SQLite nằm dưới `/var/lib/grafana`. Mount volume tại thư mục này giúp giữ trạng thái sau khi container bị thay thế.

**Phép thử có thể tự làm:**

1. Đăng nhập Grafana, tạo một folder hoặc dashboard thử nghiệm và lưu.
2. Chạy:

   ~~~console
   docker compose down
   docker compose up -d
   ~~~

3. Đăng nhập lại và xác nhận folder/dashboard còn tồn tại.

`docker compose down` thường xóa container và network do Compose tạo nhưng **giữ named volume** mặc định. Trong khi đó:

~~~console
docker compose down -v
~~~

Lệnh này **xóa các named volume được khai báo trong Compose**, bao gồm vùng dữ liệu Grafana trong ví dụ. Chỉ dùng khi chủ đích đặt lại lab và chấp nhận mất trạng thái chưa sao lưu. Tương tự, tránh xóa volume trong Docker Desktop hoặc chạy lệnh dọn volume toàn cục khi chưa kiểm tra phạm vi dữ liệu.

**Khác biệt quan trọng:** Nếu cùng container còn chạy thì `docker compose restart` chỉ khởi động lại tiến trình/container, chưa kiểm chứng được dữ liệu có bền khi **tạo lại** container. Phép thử `down` rồi `up -d` phù hợp hơn để xác nhận mount volume.

### Named volume hay bind mount?

| Cách lưu | Ưu điểm | Điểm cần lưu ý |
|---|---|---|
| `grafana-data:/var/lib/grafana` | Gọn, phù hợp Docker Desktop, ít gặp lỗi quyền thư mục host | Muốn kiểm tra/backup cần dùng công cụ Docker hoặc sao lưu chuyên biệt |
| `./grafana-data:/var/lib/grafana` | File hiện rõ trong dự án, dễ quan sát bằng công cụ host | Có thể gặp lỗi UID/GID hoặc quyền ghi; dễ vô tình commit database, secret |
| Không mount volume | Khởi tạo rất nhanh cho demo hoàn toàn dùng một lần | Trạng thái có thể mất khi container bị xóa/tạo lại |

Với bài thực hành nhiều buổi, chọn **named volume** và backup trước khi nâng cấp/đặt lại môi trường. Nếu chuyển sang provisioning từ file, dữ liệu dashboard và data source được quản lý một phần qua cấu hình khai báo, nhưng database nội bộ và những trạng thái khác vẫn phải được xem xét.

## 7. Kết nối Grafana container với nguồn metrics, logs, traces

Chạy Grafana thành công chỉ mới tạo được **giao diện**. Các bài thực hành về Explore, panels, variables, transformations và liên kết ba loại tín hiệu cần có nguồn dữ liệu thực:

| Data source | Mục đích | Ví dụ URL **khi chạy cùng mạng Compose** |
|---|---|---|
| Prometheus | PromQL để đọc metrics và time series | `http://prometheus:9090` |
| Loki | LogQL để lọc và tra cứu logs | `http://loki:3100` |
| Tempo | Tìm trace và xem spans | `http://tempo:3200`, nếu Tempo được cấu hình lắng nghe tại cổng HTTP này |

Các URL trên giả định có những service mang tên `prometheus`, `loki` và `tempo`, được cấu hình đúng cổng, và Grafana **cùng network Docker** với chúng. Ví dụ chỉ có service `grafana` ở phần trước **không tạo ra** các service nguồn dữ liệu đó.

### Vì sao `localhost` thường gây lỗi?

Trong container Grafana, `localhost` / `127.0.0.1` trỏ tới **chính container Grafana**, không trỏ tới máy host và không trỏ tới container Prometheus. Vì vậy:

- Nếu Prometheus chạy **cùng Compose project/network**, dùng địa chỉ theo tên service, chẳng hạn `http://prometheus:9090`.
- Nếu Prometheus chạy **trên host** và bạn dùng Docker Desktop, có thể thử `http://host.docker.internal:9090`, với điều kiện nguồn cho phép truy cập từ container.
- Với Docker Engine trên Linux, hostname `host.docker.internal` có thể không có sẵn; một cấu hình explicit kiểu `host-gateway` hoặc địa chỉ phù hợp với network sẽ cần được chuẩn bị riêng.
- Nếu kết nối tới hệ thống dùng chung, nhập endpoint thật và xử lý TLS/credentials theo chính sách của tổ chức.

Sau khi khai báo data source trong UI Grafana, sử dụng nút **Save & test** (hoặc chức năng tương đương theo phiên bản) và vào **Explore** thực hiện truy vấn:

~~~promql
up
~~~

`up` là metric Prometheus về thành công của việc scrape target. Nếu query trả dữ liệu, điều đó xác nhận luồng **Grafana → Prometheus → dữ liệu scrape** đang có kết quả, không phải bằng chứng đầy đủ rằng ứng dụng đang khỏe mạnh. Nếu chưa có Prometheus hay target, không thấy `up` là kết quả dự kiến của môi trường còn thiếu nguồn dữ liệu.

Với Loki, kiểm tra có log và nhãn hợp lệ trước khi viết LogQL. Với Tempo, cần có traces đã được ứng dụng/collector gửi tới; thêm Tempo data source **không tạo trace**. Dữ liệu có nhãn service, environment và trace ID nhất quán sẽ giúp bài học về liên kết metrics–logs–traces có ý nghĩa hơn.

### Có nên chạy cả Prometheus, Loki, Tempo trong một Compose?

Có thể, nếu bài lab yêu cầu môi trường quan sát hoàn toàn tự chứa. Tuy nhiên, mỗi hệ có **cấu hình khởi động, ingestion và lưu trữ** riêng, nên chỉ thêm image của chúng mà thiếu cấu hình hợp lệ không bảo đảm tạo ra dữ liệu. Khi mở rộng stack, hãy:

1. Ghim **phiên bản của từng image** một cách độc lập, thay vì chỉ ghim Grafana.
2. Khai báo rõ file cấu hình, network, storage và nguồn dữ liệu mẫu cho từng dịch vụ.
3. Giới hạn cổng mở ra host ở mức tối thiểu và chỉ định địa chỉ nội bộ từ Grafana.
4. Kiểm tra sự tương thích của schema/cấu hình của từng phiên bản và của pipeline phát telemetry.
5. Ghi nhận các tag/digest đã kiểm chứng để các học viên chạy cùng một bộ phiên bản.

Không nên cho rằng tất cả các phiên bản Grafana, Prometheus, Loki, Tempo đều tương thích với nhau chỉ vì chúng cùng được tải trong một ngày.

## 8. Cố định phiên bản để thực hành có thể tái lập

### Các mức độ cố định

| Cách khai báo | Mức độ tái lập | Nhận xét |
|---|---|---|
| `grafana/grafana:latest` | Thấp | Bản được tải có thể thay đổi theo thời gian |
| `grafana/grafana:12` hoặc `:12.0` | Chưa đủ chặt | Tag theo dòng phát hành có thể tiến tới bản vá khác |
| `grafana/grafana:12.0.0` | Tốt cho bài lab | Cố định tên bản phát hành cụ thể; vẫn cần kiểm soát trường hợp tag bị thay đổi |
| `grafana/grafana@sha256:...` | Chặt hơn | Chọn đúng artifact theo digest đã xác minh; vẫn cần lưu ý kiến trúc và cấu hình chạy |

**Quy tắc thực hành:** chọn phiên bản từ nguồn phát hành chính thức đã được kiểm tra với nội dung bài, lưu tag hoặc digest vào tài liệu/lab, và chỉ thay đổi phiên bản bằng một thay đổi có chủ đích. Không khẳng định ví dụ `12.0.0` là bản mới nhất; các bản phát hành và hỗ trợ bảo mật cần được kiểm tra lại khi triển khai thực tế.

### Ghi “bản kê môi trường”

Để nhóm học được kết quả tương đương, ghi các thông tin sau ngay trong tài liệu bài thực hành hoặc tệp mô tả môi trường do nhóm quản lý:

- **Grafana:** image, tag/digest, edition và architecture nếu có ràng buộc.
- **Container runtime:** Docker Engine và Docker Compose V2 được dùng.
- **Cấu hình:** tên Compose project, host port, loại volume, biến môi trường cần thiết nhưng **không ghi secret**.
- **Data sources:** loại nguồn dữ liệu, endpoint nội bộ, phiên bản của Prometheus/Loki/Tempo nếu chúng thuộc lab, dữ liệu mẫu có sẵn.
- **Tính năng bài tập:** các panel/variables/transformations hoặc liên kết trace yêu cầu plugin và phiên bản nào nếu có.

Như vậy, khi một học viên báo “panel không có dữ liệu”, người hướng dẫn có thể nhanh chóng loại trừ nguyên nhân lệch image hoặc khác pipeline dữ liệu trước khi đào sâu truy vấn.

## 9. Nâng cấp hoặc hạ phiên bản có kiểm soát

Version pinning không đồng nghĩa phải giữ mãi một bản cũ. Bản cũ có thể có lỗi hoặc đã hết hỗ trợ; hãy cập nhật có kế hoạch sau khi kiểm tra release notes, khả năng tương thích plugin và cấu trúc dữ liệu.

Quy trình khuyến nghị:

1. **Ghi nhận phiên bản hiện tại** (tag/digest), các data source, những plugin quan trọng và trạng thái dashboard.
2. **Sao lưu dữ liệu** trước khi nâng cấp. Với SQLite, cần bảo đảm bản sao nhất quán; lựa chọn đơn giản cho lab là dừng Grafana rồi backup volume/database theo quy trình lưu trữ được sử dụng.
3. **Thử nâng cấp trên bản sao lab** hoặc môi trường thử nghiệm. Sửa đúng trường `image` trong Compose sang tag/digest mong muốn.
4. Chạy `docker compose pull grafana` rồi `docker compose up -d`. Đọc logs và xác nhận UI, endpoint health, dashboard, variables và data sources.
5. Kiểm tra lại một truy vấn metrics, một đường dẫn logs và một trace nếu bài học sử dụng cả ba tín hiệu.
6. Chỉ đưa bộ phiên bản mới vào lab chung sau khi kết quả thực hành đã được kiểm chứng.

**Cẩn thận với rollback:** ứng dụng có thể nâng cấp schema database trong lần khởi động đầu tiên. Việc chỉ đổi tag về phiên bản cũ có thể **không** khôi phục được database theo schema cũ. Cần dùng bản backup tương thích và kiểm tra quy trình khôi phục trong môi trường thử nghiệm.

Một nâng cấp hợp lệ còn phải xem xét cả plugin, provisioning và cấu hình data source; những thành phần này có thể thay đổi cách hoạt động của dashboard dù truy vấn không đổi.

## 10. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không mở được `127.0.0.1:3000` | Container chưa chạy, crash, cổng bị chiếm hoặc mapping sai | `docker compose ps`, `docker compose logs grafana`, kiểm tra cổng host |
| Lệnh Compose báo biến password thiếu | Chưa đặt `GRAFANA_ADMIN_PASSWORD` | Kiểm tra môi trường shell/file `.env` và vị trí chạy Compose |
| Đăng nhập thất bại sau đổi mật khẩu trong `.env` | Database đã khởi tạo từ lần chạy trước, tài khoản vẫn lưu thông tin cũ | Xem cấu hình tài khoản và quy trình reset mật khẩu phù hợp |
| Dashboard mất sau khi tạo lại container | Không có volume, mount sai đường dẫn hoặc đã chạy `down -v` | Kiểm tra `volumes` và dữ liệu backup |
| Báo lỗi ghi vào `/var/lib/grafana` | Quyền volume/bind mount không phù hợp | Xem logs; xác nhận quyền ghi của user bên trong container |
| Data source tới `localhost:9090` lỗi | `localhost` đang trỏ vào container Grafana | Dùng tên service Docker hoặc hostname host phù hợp |
| Prometheus data source kết nối được nhưng panel trống | Chưa có target/metric, sai query, nhãn hoặc time range | Thử `up` và truy vấn đơn giản trong Explore |
| Không tìm thấy logs/traces | Chưa cấu hình pipeline ingest, thiếu dữ liệu hoặc filter sai | Kiểm tra ingestion, time range, nhãn/trace ID tại nguồn |
| Các máy hiển thị khác nhau | Dùng `latest`, tag biến đổi, cấu hình hoặc data sources khác | Đối chiếu digest, image, Compose config và bản kê môi trường |
| Sau nâng cấp dashboard bị lỗi | Không tương thích schema, plugin hoặc provisioning | Kiểm tra logs/release notes và khôi phục từ backup nếu cần |

Khi điều tra sự cố, hãy đi theo thứ tự **runtime → container → Grafana HTTP/health → data source → query/dữ liệu → panel**. Cách này phân biệt lỗi hạ tầng chạy ứng dụng với lỗi truy vấn hoặc việc chưa phát telemetry.

## 11. Thực hành tổng hợp: một môi trường có thể xóa và dựng lại

**Nhiệm vụ:** dựng một Grafana local có image được cố định, tạo dashboard tối thiểu, chứng minh dữ liệu sống qua việc tạo lại container và ghi lại phiên bản thực tế.

### Các bước thực hiện

1. Xác nhận `docker version` và `docker compose version` hoạt động.
2. Chuẩn bị `compose.yaml` như ví dụ phần 4; đặt mật khẩu riêng ngoài mã nguồn. Kiểm tra image trong cấu hình đã dùng **tag đầy đủ** hoặc **digest thật**.
3. Chạy `docker compose up -d`, kiểm tra `docker compose ps`, logs và `/api/health`.
4. Đăng nhập, tạo một dashboard `Grafana Local Lab` và lưu. Nếu có Prometheus, tạo Time series dùng query `up` hoặc metric đã xác minh có dữ liệu; nếu chưa có, lưu một dashboard rỗng có mô tả để chứng minh khả năng lưu dữ liệu, đồng thời ghi rõ giới hạn chưa có source.
5. Chạy `docker compose down` rồi `docker compose up -d`; mở lại dashboard để xác minh named volume.
6. Chạy `docker compose images`; nếu dùng tag, đọc `RepoDigests` đã pull và ghi lại tham chiếu đầy đủ. Nếu chưa có digest, mô tả vì sao và cách tra cứu ở registry phù hợp.
7. Nếu có thêm Prometheus/Loki/Tempo, khai báo và kiểm chứng từng data source trong Explore; mô tả địa chỉ container dùng để kết nối. Không dùng `localhost` khi truy cập service khác trong network.
8. Trình bày cách cập nhật tag/digest có backup và giải thích vì sao `down -v` không được dùng trong phép thử lưu dữ liệu.

### Bằng chứng cần nộp

| Bằng chứng | Tiêu chí đạt |
|---|---|
| Cấu hình Compose (đã ẩn secret) | `image` cố định; port loopback; named volume |
| Ảnh/log lệnh `docker compose ps` và kết quả health | Grafana đang chạy, truy cập được |
| Tag và, nếu có, digest của image | Phân biệt được tên phiên bản với artifact đã tải |
| Dashboard trước và sau khi tạo lại container | Dashboard còn nguyên sau `down`/`up -d` |
| Kết quả thử kết nối data source (nếu có) | Câu truy vấn trả dữ liệu hoặc chẩn đoán cụ thể khi chưa có nguồn |
| Mô tả upgrade/rollback | Có bước sao lưu và nhận biết nguy cơ schema thay đổi |

### Câu hỏi tự kiểm tra

1. Vì sao `grafana/grafana:latest` không thích hợp khi cần so sánh kết quả thực hành qua nhiều tuần?
2. Sau `docker compose down`, điều gì giữ dashboard đã lưu? Trường hợp nào làm dữ liệu vẫn mất?
3. Vì sao URL `http://localhost:9090` trong Grafana container thường không kết nối được Prometheus ở container khác?
4. Ghim bằng digest giải quyết được điều gì mà tag bản phát hành chưa bảo đảm tuyệt đối?
5. Vì sao không thể chứng minh “Grafana đã sẵn sàng để phân tích logs/traces” chỉ bằng một lần đăng nhập giao diện thành công?

## 12. Tiêu chí hoàn tất môi trường thực hành

Một môi trường Grafana cục bộ được xem là **sẵn sàng cho bài tiếp theo** khi người học xác nhận được: (1) Docker/Compose chạy ổn định; (2) Grafana truy cập qua localhost và dùng tag/digest xác định; (3) dashboard không mất sau khi tạo lại container nhờ volume; (4) có cách xem logs, health và phiên bản thực; (5) các data source được khai báo và thử truy vấn khi bài học yêu cầu metrics, logs, traces; (6) có bản kê phiên bản, cấu hình và quy tắc sao lưu trước khi nâng cấp.

Từ nền tảng này, người học có thể tiếp tục cấu hình Prometheus/Loki/Tempo, dùng Explore xây dựng query, tạo panels và variables, liên kết metrics–logs–traces, rồi thực hành phân quyền và provisioning Grafana trên cùng một môi trường có thể tái tạo.
