# Khởi tạo Keycloak trong container phục vụ học tập

## 1. Mục tiêu của môi trường lab

Môi trường này giúp người học tự khởi động một Keycloak cục bộ, đăng nhập quản trị, tạo realm và tài khoản thử nghiệm, kiểm tra endpoint OIDC rồi xác nhận dữ liệu còn tồn tại sau khi container được tạo lại.

Sau bài học, cần phân biệt được:

- Image Keycloak chứa phần mềm; container là một lần chạy của phần mềm đó.
- Cổng công bố trên máy học tập khác cổng bên trong container.
- Tài khoản bootstrap phục vụ khởi tạo quản trị, không phải tài khoản người dùng của mọi realm.
- Xóa container và xóa volume dữ liệu là hai thao tác khác nhau.
- Chế độ `start-dev` thuận tiện cho học tập nhưng không đại diện một triển khai vận hành an toàn, có tính sẵn sàng cao.

Lab sử dụng Docker Compose, Keycloak chạy ở chế độ development và cơ sở dữ liệu dạng file dành cho phát triển được bản phân phối hỗ trợ. Dịch vụ chỉ được công bố trên loopback của máy học tập. Chưa cần database bên ngoài, reverse proxy hay một ứng dụng viết bằng ngôn ngữ cụ thể.

## 2. Kiến trúc và phạm vi

```mermaid
flowchart LR
    B[Trình duyệt trên máy học tập] -->|HTTP localhost:8080| P[Cổng 8080 trên loopback]
    P -->|Ánh xạ cổng| K[Container Keycloak:8080]
    K --> D[(Named volume /opt/keycloak/data)]
    C[Docker Compose] --> K
    E[File .env cục bộ] -->|Cấu hình khởi động| C
```

Điểm vào chính là:

```text
http://localhost:8080
```

Trong mô hình này, `localhost` ở trình duyệt là máy của người học. Nếu một ứng dụng khác chạy trong container, `localhost` bên trong container đó lại là chính container ấy. Đây là hai ngữ cảnh mạng khác nhau; bài lab không dùng việc thay hostname tùy tiện để giải quyết tích hợp giữa các mạng.

Các giới hạn được chọn có chủ đích:

| Thành phần | Lựa chọn cho lab | Ý nghĩa |
|---|---|---|
| Chế độ chạy | `start-dev` | Giảm bước cấu hình ban đầu |
| Truy cập HTTP | Chỉ qua loopback | Không công bố lab trực tiếp ra mạng ngoài |
| Database | Dạng file dành cho phát triển | Đủ cho một instance thử nghiệm |
| Dữ liệu | Named volume | Tồn tại độc lập với vòng đời container |
| Tài khoản | Chỉ dùng tài khoản và dữ liệu giả | Tránh đưa thông tin thật vào lab |
| Số instance | Một | Không dùng volume database file chung cho nhiều node |

Nếu Docker chạy trên máy chủ từ xa, địa chỉ loopback công bố ở máy chủ đó, không phải máy cá nhân của người học. Khi ấy cần một cách truy cập được thiết kế riêng, chẳng hạn đường hầm được quản lý; không thay `127.0.0.1` thành mọi giao diện mạng chỉ để thử nhanh.

## 3. Chuẩn bị công cụ và chọn phiên bản

Máy học tập cần:

1. Docker Engine đang hoạt động; trên máy cá nhân có thể dùng Docker Desktop phù hợp hệ điều hành.
2. Docker Compose theo cú pháp `docker compose`.
3. Trình duyệt hiện đại.
4. Kết nối để tải image từ registry.
5. Một cổng local còn trống, mặc định là 8080 trong bài.

Kiểm tra công cụ:

```text
docker version
docker compose version
```

Nếu Docker CLI có mặt nhưng báo không kết nối được daemon, cần khởi động Docker trước. Có cả thông tin client và server là dấu hiệu hữu ích để phân biệt “đã cài lệnh” với “dịch vụ container đang chạy”.

### Chốt phiên bản thay vì dùng `latest`

File mẫu bên dưới dùng tag `26.0.8` như một mốc minh họa cố định cho quy trình lab. Đây không phải tuyên bố về bản mới nhất hoặc phiên bản nên dùng trong vận hành. Khi tổ chức khóa học, người phụ trách cần chốt một bản đã được đánh giá, còn phù hợp chính sách cập nhật và điều chỉnh ví dụ theo tài liệu của bản đó.

Không dùng tag `latest` cho một tài liệu cần lặp lại ổn định. Nếu hai người học tải vào hai thời điểm khác nhau, họ có thể nhận phần mềm có hành vi hoặc giao diện khác nhau.

Với yêu cầu tái lập chặt hơn, có thể chốt cả image digest. Cần ghi nhận chính xác image đã dùng khi báo lỗi, thay vì chỉ nói “đang chạy Keycloak bằng Docker”.

## 4. Tạo cấu trúc lab

Tạo một thư mục riêng trên máy học tập, ví dụ:

```text
keycloak-container-lab/
├── compose.yaml
├── .env
└── .gitignore
```

Các file trong phần thực hành là file người học tạo cho môi trường của mình. Không cần đặt chúng trong mã nguồn của một ứng dụng hay sử dụng một framework cụ thể.

### 4.1. File `.env`

Tạo nội dung sau rồi thay mật khẩu mẫu bằng một giá trị riêng cho lab:

```dotenv
KEYCLOAK_IMAGE=quay.io/keycloak/keycloak:26.0.8
KEYCLOAK_HTTP_PORT=8080
KC_BOOTSTRAP_ADMIN_USERNAME=lab-admin
KC_BOOTSTRAP_ADMIN_PASSWORD=CHANGE_ME_TO_A_UNIQUE_LAB_PASSWORD
```

Các biến bootstrap trong ví dụ thuộc cách khởi tạo quản trị của dòng phiên bản đã chọn. Với một phiên bản khác, cần kiểm tra tên biến và hành vi bootstrap của đúng bản đó; không trộn hướng dẫn cũ và mới trong cùng cấu hình.

`.env` là file văn bản, không phải một kho bí mật được mã hóa. Dùng nó để giữ thông tin cục bộ cho lab và không đưa mật khẩu thật vào kho mã nguồn, ảnh chụp màn hình hay nội dung hỗ trợ.

Nếu mật khẩu chứa các ký tự đặc biệt được Compose diễn giải, cần tuân thủ cú pháp `.env` của Compose và kiểm tra cấu hình. Để giảm lỗi ban đầu, có thể dùng một mật khẩu lab ngẫu nhiên dài với tập ký tự dễ nhập, không dùng lại mật khẩu của tài khoản khác.

### 4.2. File `.gitignore`

```gitignore
.env
```

Quy tắc này ngăn việc thêm file `.env` mới bằng thao tác Git thông thường. Nó không xóa bí mật đã từng được commit và không thay cho việc kiểm soát những gì được chia sẻ. Nếu cần chia sẻ cấu hình mẫu, tạo một bản mẫu không có giá trị bí mật riêng.

### 4.3. File `compose.yaml`

```yaml
name: keycloak-container-lab

services:
  keycloak:
    image: ${KEYCLOAK_IMAGE:?Set KEYCLOAK_IMAGE in .env}
    command: ["start-dev"]
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: ${KC_BOOTSTRAP_ADMIN_USERNAME:?Set bootstrap username}
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KC_BOOTSTRAP_ADMIN_PASSWORD:?Set bootstrap password}
    ports:
      - "127.0.0.1:${KEYCLOAK_HTTP_PORT:-8080}:8080"
    volumes:
      - keycloak_lab_data:/opt/keycloak/data
    restart: "no"

volumes:
  keycloak_lab_data:
```

Giải thích các quyết định:

- `name` giữ tên project Compose ổn định cho lab này, giúp các lần `up` và `down` làm việc với cùng nhóm tài nguyên.
- `image` lấy phiên bản từ `.env`; biểu thức có `:?` khiến Compose báo lỗi rõ nếu thiếu giá trị bắt buộc.
- `command: ["start-dev"]` yêu cầu khởi động chế độ development.
- `environment` chuyển cấu hình bootstrap vào container khi tạo tiến trình.
- `127.0.0.1:8080:8080` chỉ công bố cổng trên loopback của host. Số ở giữa là cổng host, số cuối là cổng container.
- Named volume gắn vào `/opt/keycloak/data` giữ dữ liệu phát triển qua các lần tạo lại container.
- `restart: "no"` giúp người học thấy trạng thái dừng/lỗi thay vì container tự khởi động lại liên tục.

Không thêm `container_name` vì Compose đã quản lý định danh container. Tên service `keycloak` là đủ để dùng các lệnh vận hành của lab.

Không đặt mật khẩu trực tiếp trong `compose.yaml`. Tách sang `.env` giúp tránh chia sẻ nhầm file cấu hình chính có mật khẩu, dù bản thân `.env` vẫn cần được bảo vệ.

## 5. Kiểm tra và khởi động

Mở terminal ở thư mục chứa `compose.yaml`.

### 5.1. Kiểm tra Compose

```text
docker compose config --quiet
```

Lệnh này kiểm tra và giải quyết cấu hình mà không in toàn bộ nội dung đã thay biến. Nếu báo thiếu biến, kiểm tra tên file `.env`, thư mục hiện tại và chính tả biến.

Tránh đưa đầu ra `docker compose config` đầy đủ vào kênh hỗ trợ khi nó có thể chứa giá trị môi trường nhạy cảm đã được thay vào cấu hình.

### 5.2. Tải image và chạy nền

```text
docker compose pull
docker compose up -d
```

`pull` tải image đã chọn. `up -d` tạo các tài nguyên cần thiết và chạy container ở chế độ nền. Một lệnh `up` hoàn tất không có nghĩa Keycloak đã phục vụ đăng nhập ngay lập tức.

Kiểm tra trạng thái và log:

```text
docker compose ps
docker compose logs --tail 100 keycloak
```

Có thể theo dõi log liên tục:

```text
docker compose logs -f keycloak
```

Bấm `Ctrl+C` để dừng việc theo dõi log. Thao tác này không dừng container đang chạy nền.

Lần khởi động đầu có thể cần thời gian chuẩn bị và khởi tạo dữ liệu. Cần tìm dấu hiệu máy chủ đã bắt đầu phục vụ; không chỉ dựa vào việc container có trạng thái `running`. Nếu container thoát, đọc lỗi gốc thay vì chạy `up` nhiều lần liên tiếp.

### 5.3. Xem phiên bản đang chạy

```text
docker compose exec keycloak /opt/keycloak/bin/kc.sh --version
```

Kết quả giúp xác nhận nội dung trong container. Nếu cần ghi nhận image ID/digest, sử dụng công cụ quản lý image của Docker và giữ thông tin đó cùng cấu hình lab đã được loại bỏ bí mật.

Không cần cài thêm công cụ mạng vào container chỉ để kiểm tra từ bên ngoài. Image máy chủ có thể không chứa `curl`, `wget`, `ping` hoặc một shell với đầy đủ tiện ích quen thuộc.

## 6. Đăng nhập quản trị lần đầu

Mở trình duyệt trên chính máy có cổng lab được công bố:

```text
http://localhost:8080/admin/
```

Nếu đã đổi `KEYCLOAK_HTTP_PORT`, dùng cổng tương ứng. Trong suốt lab, nên giữ cùng một cách gọi hostname, ví dụ luôn dùng `localhost`, để tránh nhầm giữa origin và cookie của `localhost` với `127.0.0.1`.

Đăng nhập bằng:

```text
Username: giá trị KC_BOOTSTRAP_ADMIN_USERNAME
Password: giá trị KC_BOOTSTRAP_ADMIN_PASSWORD
```

Tài khoản bootstrap được dùng để khởi tạo quản trị trong realm quản trị phù hợp của hệ thống. Với cấu hình mặc định của lab, đó là `master`. Không dùng `master` như realm nghiệp vụ cho người học chỉ vì đây là realm xuất hiện đầu tiên.

Sau khi vào được trang quản trị, xác nhận:

1. Đúng địa chỉ local và cổng lab.
2. Đúng phiên bản/image dự kiến.
3. Có thể chuyển realm và truy cập chức năng tạo realm theo quyền quản trị.

Tên và vị trí mục trên giao diện có thể khác giữa các bản phát hành. Hãy dựa vào chức năng thay vì yêu cầu giao diện luôn có cùng một vị trí nút.

### Bootstrap không phải cơ chế đổi mật khẩu mỗi lần khởi động

Nếu dữ liệu đã có tài khoản quản trị, đổi `KC_BOOTSTRAP_ADMIN_PASSWORD` trong `.env` rồi tạo lại container không có nghĩa mật khẩu tài khoản hiện hữu sẽ đổi theo.

Bootstrap phục vụ khởi tạo, không phải một thao tác đặt lại mật khẩu phổ quát. Sau lần đầu, quản lý tài khoản và mật khẩu bằng quy trình quản trị phù hợp. Với lab có thể xóa toàn bộ dữ liệu để bắt đầu lại, nhưng chỉ làm sau khi đã hiểu thao tác đó sẽ xóa realm, client và người dùng thử nghiệm.

## 7. Tạo realm dành riêng cho học tập

Trong giao diện quản trị, tạo realm mới:

```text
Realm name: learning-lab
```

Sau khi tạo, chuyển sang realm `learning-lab` rồi kiểm tra tên realm đang được chọn trước mỗi thay đổi tiếp theo.

Realm là một phạm vi quản lý danh tính, có người dùng, client, role, group và chính sách của nó. Tạo realm riêng cho lab giúp:

- Tách tài khoản người học khỏi tài khoản quản trị khởi tạo ở `master`.
- Thử nghiệm chính sách mà không làm rối cấu hình realm quản trị.
- Có một issuer rõ ràng cho các bước tích hợp tiếp theo.

Issuer local của realm này thường có dạng:

```text
http://localhost:8080/realms/learning-lab
```

Địa chỉ trên phù hợp mô hình lab đang dùng. Nó không phải hostname chuẩn để đem nguyên sang hệ thống vận hành hoặc gửi cho người dùng ở máy khác.

## 8. Tạo người dùng thử nghiệm và kiểm tra đăng nhập

### 8.1. Tạo tài khoản

Trong realm `learning-lab`, tạo người dùng:

```text
Username: learner01
Enabled: bật
Email: dùng địa chỉ giả hoặc địa chỉ kiểm thử thuộc quyền kiểm soát nếu cần
```

Không cần bật xác minh email hay yêu cầu email cho bài này vì chưa cấu hình SMTP. Nếu một chính sách bắt buộc email được bật sẵn, người học có thể bị chặn ở một hành động không nằm trong phạm vi lab.

Đặt mật khẩu thử nghiệm cho `learner01` ở phần quản lý thông tin xác thực. Để lần kiểm tra đầu tiên đơn giản, đặt mật khẩu không tạm thời nếu giao diện có lựa chọn Temporary. Nếu chọn mật khẩu tạm thời, người dùng có thể được yêu cầu đổi mật khẩu ở lần đăng nhập đầu; đó là hành vi có chủ đích, không phải lỗi container.

Không cấp role quản trị realm cho `learner01`. Tài khoản này dùng để kiểm tra đăng nhập của người dùng thông thường.

### 8.2. Mở Account Console

Dùng một cửa sổ riêng tư hoặc một hồ sơ trình duyệt khác để giảm nhầm lẫn với phiên quản trị. Mở:

```text
http://localhost:8080/realms/learning-lab/account/
```

Đăng nhập bằng tài khoản `learner01` và mật khẩu vừa đặt. Account Console có sẵn trong realm phù hợp và cho phép kiểm tra một hành trình đăng nhập mà chưa cần tự xây ứng dụng.

Kết quả mong đợi:

- Trang đăng nhập thuộc realm `learning-lab`.
- Đăng nhập thành công bằng tài khoản thử nghiệm.
- Có thể xem khu vực tài khoản rồi đăng xuất.

Bước này chứng minh các thành phần cơ bản của lab có thể phục vụ một luồng đăng nhập. Nó chưa chứng minh một ứng dụng riêng đã cấu hình đúng client, redirect URI, PKCE hoặc phân quyền API.

Nếu đã có phiên người dùng phù hợp, một lần truy cập tiếp theo có thể không yêu cầu nhập lại mật khẩu. Muốn thử quy trình nhập thông tin từ đầu, đăng xuất hoặc dùng phiên trình duyệt riêng.

## 9. Kiểm chứng endpoint OIDC từ máy host

Metadata OIDC mô tả issuer và các endpoint giao thức của realm. Đây là cách kiểm tra có ý nghĩa hơn việc chỉ thấy trang chủ mở được.

Địa chỉ discovery:

```text
http://localhost:8080/realms/learning-lab/.well-known/openid-configuration
```

Có thể mở trực tiếp trong trình duyệt. Trên PowerShell, dùng:

```powershell
$keycloakLabBaseUrl = 'http://localhost:8080'
$metadata = Invoke-RestMethod -Uri "$keycloakLabBaseUrl/realms/learning-lab/.well-known/openid-configuration"
$metadata | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
```

Nếu đã đổi cổng host, thay giá trị trong `$keycloakLabBaseUrl` cho khớp. Không đổi cổng bên trong container trong file Compose chỉ vì host cần dùng cổng khác.

Kết quả dự kiến có cấu trúc tương tự:

```json
{
  "issuer": "http://localhost:8080/realms/learning-lab",
  "authorization_endpoint": "http://localhost:8080/realms/learning-lab/protocol/openid-connect/auth",
  "token_endpoint": "http://localhost:8080/realms/learning-lab/protocol/openid-connect/token",
  "jwks_uri": "http://localhost:8080/realms/learning-lab/protocol/openid-connect/certs"
}
```

Payload discovery thực tế có nhiều trường hơn. Ví dụ chỉ giữ các trường dễ dùng để xác nhận URL công bố.

Cần kiểm tra:

- Realm tồn tại và trả metadata thay vì 404.
- `issuer` đúng realm và địa chỉ local đang dùng.
- Các endpoint không vô tình chứa hostname nội bộ mà trình duyệt host không truy cập được.

Không lấy việc discovery thành công làm lý do bỏ kiểm tra issuer hoặc chữ ký khi sau này xây ứng dụng OIDC. Bài này chỉ kiểm chứng môi trường nền.

## 10. Xác nhận dữ liệu tồn tại qua vòng đời container

### 10.1. Dừng và chạy lại cùng container

```text
docker compose stop keycloak
docker compose start keycloak
```

Đợi Keycloak sẵn sàng rồi kiểm tra lại realm `learning-lab` và đăng nhập `learner01`. Cả hai phải còn tồn tại.

### 10.2. Xóa container nhưng giữ volume

```text
docker compose down
docker compose up -d
```

`down` trong ví dụ không có tùy chọn xóa volume. Compose xóa container và mạng thuộc project theo hành vi thông thường, trong khi named volume của lab vẫn được giữ.

Sau khi khởi động lại:

1. Đăng nhập quản trị bằng mật khẩu đang có trong dữ liệu.
2. Xác nhận realm `learning-lab` còn tồn tại.
3. Kiểm tra tài khoản `learner01` còn đăng nhập được.

Đây là bước thể hiện rõ dữ liệu không phụ thuộc vào sự tồn tại của một container cụ thể.

### 10.3. Vì sao có lúc trông như dữ liệu bị mất?

Các khả năng thường gặp:

- Chạy Compose dưới tên project khác và nhận một volume khác.
- Sửa tên volume hoặc đường mount.
- Đã dùng lệnh có tùy chọn xóa volume.
- Chuyển sang một Docker context/daemon khác.
- Đang mở một instance Keycloak khác trên cổng khác.
- Không còn dùng cùng loại/cấu hình lưu dữ liệu.

Không tạo ngay một hệ thống mới rồi kết luận dữ liệu cũ đã hỏng. Cần xác định container nào, project nào và volume nào đang được dùng.

Named volume không thay thế backup. Lab này chỉ chứng minh độ bền qua thao tác tạo lại container thông thường, không kiểm tra phục hồi sau mất máy hoặc hỏng lưu trữ.

## 11. Đổi cổng và tạo lại cấu hình chạy

Nếu cổng 8080 đã bị dùng, sửa `.env`:

```dotenv
KEYCLOAK_HTTP_PORT=18080
```

Áp dụng cấu hình:

```text
docker compose up -d
```

Sau đó dùng:

```text
http://localhost:18080/admin/
http://localhost:18080/realms/learning-lab/account/
http://localhost:18080/realms/learning-lab/.well-known/openid-configuration
```

Cổng container vẫn là 8080; cổng host chuyển thành 18080. Không cần đổi cổng lắng nghe của Keycloak chỉ để tránh xung đột trên host.

Khác với việc thay cổng, đổi phiên bản Keycloak trên một volume đã có dữ liệu cần xem xét tương thích và hướng dẫn nâng cấp. Không thay image sang các phiên bản tùy ý rồi cho rằng mọi trường hợp đều tương đương khởi động lại.

Tương tự, `docker compose restart` chỉ khởi động lại container hiện có. Khi thay cấu hình tạo container trong Compose hoặc `.env`, thường cần `docker compose up -d` để Compose tạo lại khi nhận diện khác biệt. Đừng dùng restart như bằng chứng biến môi trường mới đã được đưa vào tiến trình.

## 12. Chẩn đoán các lỗi phổ biến

| Triệu chứng | Kiểm tra trước |
|---|---|
| `docker` không được nhận diện | Cài đặt Docker CLI và terminal đang dùng |
| CLI không kết nối được daemon | Docker Engine/Desktop có đang chạy, context có đúng không |
| Compose báo biến bắt buộc chưa có | `.env` có đúng thư mục, tên biến và giá trị không |
| Tải image thất bại | Registry, tag đã chọn, mạng và quyền truy cập |
| Báo cổng đã được dùng | Đổi cổng host trong `.env`, kiểm tra instance cũ |
| Container dừng ngay | Đọc `docker compose logs --tail 100 keycloak` |
| Trình duyệt chưa vào được | Chờ sẵn sàng, đúng host/port, container còn chạy |
| Đổi bootstrap password nhưng không đăng nhập được | Tài khoản cũ đã tồn tại trong volume; bootstrap không đổi mật khẩu hiện hữu |
| Realm mới không thấy | Đúng instance và đúng realm đang chọn trong Admin Console |
| Người dùng bị yêu cầu đổi mật khẩu | Mật khẩu được đặt Temporary hoặc có required action |
| Người dùng bị chặn ở xác minh email | Kiểm tra chính sách realm, required action và SMTP |
| Lỗi quyền ghi dữ liệu | Quyền của mount/volume và cách Docker quản lý lưu trữ |

### Phân biệt lỗi host với lỗi container

Từ trình duyệt host, dùng `http://localhost:<cổng-host>`. Không dùng tên service `keycloak` như hostname công khai vì tên đó chủ yếu có ý nghĩa trên mạng Compose phù hợp.

Từ một container khác trong cùng mạng Compose, tên service có thể được phân giải, nhưng cổng và hostname của kết nối nội bộ khác với URL trình duyệt. Khi tích hợp OIDC ở các bài sau, cần thiết kế hostname/issuer nhất quán cho các bên gọi; không chỉ thay issuer thành `http://keycloak:8080` ở một nơi rồi tắt kiểm tra ở nơi khác.

### Phân biệt chậm sẵn sàng với khởi động lỗi

`docker compose ps` cho biết trạng thái container; log cho biết tiến trình đang làm gì; discovery hoặc trang quản trị cho biết dịch vụ đã phục vụ được yêu cầu cụ thể hay chưa.

Nếu dùng lệnh theo dõi log, việc không thấy thêm dòng mới không tự chứng minh container bị treo. Hãy thực hiện một yêu cầu kiểm tra từ host và đối chiếu trạng thái. Ngược lại, container vẫn còn nhưng máy chủ chưa phục vụ không phải điều kiện để chuyển sang các bước tạo realm.

### Chia sẻ bằng chứng đã loại bỏ bí mật

Khi cần hỗ trợ, cung cấp:

```text
Phiên bản Docker và Compose
Image Keycloak/tag hoặc digest
Lệnh đã chạy và bước thất bại
Cổng host sử dụng
Một đoạn log liên quan đã kiểm tra không chứa bí mật
Trạng thái container và việc volume đã có dữ liệu hay chưa
```

Không gửi toàn bộ `.env`, mật khẩu, cookie, token hoặc ảnh chụp có thông tin quản trị. Không cần bật mức log rất chi tiết cho toàn bộ hệ thống trước khi xác định loại lỗi.

## 13. Dọn dẹp và bắt đầu lại

Có hai mức dọn dẹp khác nhau.

### Giữ dữ liệu để học tiếp

```text
docker compose down
```

Đây là lựa chọn phù hợp khi kết thúc buổi học nhưng muốn giữ realm và người dùng cho lần sau. Dùng `docker compose up -d` trong cùng project để tiếp tục.

### Xóa dữ liệu và khởi tạo lại từ đầu

Chỉ thực hiện nếu muốn bỏ toàn bộ trạng thái lab:

```text
docker compose down --volumes
```

Lệnh này xóa cả named volume do Compose quản lý trong cấu hình lab. Realm, người dùng, mật khẩu và các thay đổi lưu trong volume sẽ mất. Sau đó, `docker compose up -d` tạo dữ liệu mới và các biến bootstrap lại tham gia bước khởi tạo theo phiên bản đang dùng.

Cần xác nhận terminal đang ở đúng thư mục/project trước khi thực hiện. Không dùng lệnh dọn toàn bộ tài nguyên Docker của máy chỉ để đặt lại một lab.

Việc xóa image là một thao tác khác. Có thể giữ image đã tải để lần sau khởi động nhanh hơn; không cần xóa image mỗi khi kết thúc buổi học.

## 14. Vì sao cấu hình này chỉ dành cho học tập?

`start-dev` ưu tiên trải nghiệm phát triển và giảm cấu hình ban đầu. HTTP local, một instance, dữ liệu file và tài khoản lab là những lựa chọn có chủ đích để học khái niệm, không phải thiết kế nền tảng danh tính phục vụ người dùng thật.

Một môi trường vận hành cần những quyết định riêng về:

- Phiên bản đã được đánh giá và cập nhật bảo mật.
- Hostname, TLS và reverse proxy.
- Database bên ngoài, backup và phục hồi.
- Quản trị bí mật và tài khoản quản trị.
- Giám sát, log, giới hạn mạng và chính sách truy cập.
- Khả năng nâng cấp, tính sẵn sàng cao và kiểm thử sự cố.

Không biến lab thành môi trường vận hành chỉ bằng cách mở cổng ra Internet hoặc đổi tên realm. Các lựa chọn hạ tầng và bảo mật phải được thiết kế cho mục đích thực tế.

## 15. Tiêu chí hoàn thành

Lab hoàn thành khi người học có thể chứng minh các kết quả sau:

| Kiểm chứng | Kết quả mong đợi |
|---|---|
| Docker Compose | Đọc cấu hình và chạy được service `keycloak` |
| Địa chỉ truy cập | Trang quản trị mở qua loopback ở cổng đã chọn |
| Quản trị | Đăng nhập bằng tài khoản đã khởi tạo |
| Realm | Có realm riêng `learning-lab` |
| Người dùng | `learner01` đăng nhập được Account Console |
| OIDC discovery | Trả metadata có issuer đúng realm và địa chỉ lab |
| Dữ liệu | Realm và người dùng còn sau `down` rồi `up` không xóa volume |
| Dọn dẹp | Giải thích được khác biệt giữa dừng container và xóa dữ liệu |

Kết quả của bài là một môi trường Keycloak local có vòng đời rõ ràng: tạo, chạy, quan sát, kiểm chứng, giữ dữ liệu và đặt lại khi cần. Đây là nền tảng để tiếp tục học cấu hình client, redirect/callback, phân quyền và các luồng xác thực mà không phụ thuộc một ngôn ngữ ứng dụng cụ thể.