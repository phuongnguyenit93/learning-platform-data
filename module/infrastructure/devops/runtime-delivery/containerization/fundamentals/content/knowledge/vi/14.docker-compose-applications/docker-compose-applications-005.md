# Project name và cách tách tài nguyên của nhiều stack

Docker Compose dùng project để nhóm các tài nguyên thuộc cùng một lần triển khai ứng dụng nhiều container. Project name là tên định danh của nhóm đó. Khi chạy cùng một Compose file với hai project name khác nhau, Compose có thể tạo hai nhóm container, network và named volume riêng, giúp chạy song song môi trường development, staging, production hoặc nhiều bản kiểm thử.

Project name tạo một phạm vi quản lý và đặt tên tài nguyên. Nó không phải ranh giới bảo mật độc lập: các project vẫn dùng chung Docker daemon, host, tài nguyên phần cứng và có thể chia sẻ network, volume hoặc port nếu cấu hình như vậy. Một số tài nguyên như bind mount, host port và image tag cũng không tự động được tách chỉ nhờ đổi project name. Vì vậy, cần hiểu chính xác tài nguyên nào được Compose đặt tên theo project và tài nguyên nào vẫn dùng chung trên host.

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, người học tìm hiểu cách tổ chức service, network, volume và cấu hình triển khai theo project. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói và chạy container, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Project trong Docker Compose là gì?

Một Compose project là một nhóm service và các tài nguyên liên quan được quản lý cùng nhau. File Compose mô tả service, network, volume, config hoặc secret; khi thực thi, Compose tạo tài nguyên tương ứng và gắn nhãn để nhận biết chúng thuộc project nào.

Ví dụ một ứng dụng có:

~~~yaml
services:
  web:
    image: example/orders-web:1.0
    ports:
      - "8080:8080"
    networks:
      - frontend
      - backend
  api:
    image: example/orders-api:1.0
    networks:
      - backend
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

networks:
  frontend:
  backend:

volumes:
  db-data:
~~~

Compose tạo các container cho web, api và db; các network frontend, backend; cùng named volume db-data. Các tài nguyên do Compose quản lý thường mang dấu hiệu nhận diện project qua tên được tạo và label metadata.

Project giúp:

- Nhóm các container cùng một lần triển khai.
- Tạo network mặc định riêng cho project.
- Đặt tên cho named volume và network theo phạm vi project khi không cấu hình tên toàn cục.
- Lọc, xem trạng thái và dọn dẹp tài nguyên theo đúng project.
- Chạy nhiều bản của cùng một Compose file mà không trùng tên tài nguyên do Compose tự sinh.

## 2. Project name ảnh hưởng đến tên tài nguyên như thế nào?

Khi Compose tự quản lý tài nguyên, project name thường tham gia vào tên container, network và named volume. Quy tắc tên cụ thể có thể khác theo loại tài nguyên và phiên bản Compose. Ví dụ, network mặc định và named volume thường có dạng project_resource; container do Compose V2 tạo thường dùng dấu gạch ngang để phân tách project, service và chỉ số replica.

Với project name là orders-dev, service web và volume db-data, tên tài nguyên có thể có dạng:

| Loại tài nguyên | Tên logic trong Compose | Ví dụ tên được tạo |
|---|---|---|
| Container | service web, replica 1 | orders-dev-web-1 |
| Default network | default | orders-dev_default |
| Named network | backend | orders-dev_backend |
| Named volume | db-data | orders-dev_db-data |

Tên minh họa có thể thay đổi theo phiên bản và cấu hình. Hãy dùng docker compose ps, docker network ls, docker volume ls và docker inspect để xác nhận tên thực tế.

Ngoài tên, Compose gắn label như com.docker.compose.project và com.docker.compose.service cho nhiều tài nguyên được quản lý. Label giúp công cụ xác định quyền sở hữu logic ngay cả khi tên đã được tùy chỉnh.

### 2.1. Service name và project name là hai cấp khác nhau

Service name định danh một loại workload trong file Compose, ví dụ web, api hoặc db. Project name phân biệt một lần triển khai của toàn bộ mô hình đó.

Nếu chạy cùng file hai lần:

~~~bash
docker compose -p orders-dev up -d
docker compose -p orders-test up -d
~~~

Compose tạo hai nhóm service riêng về mặt quản lý:

- orders-dev có web, api và db thuộc project orders-dev.
- orders-test có web, api và db thuộc project orders-test.

Tên service vẫn là web, api và db trong cả hai project. Project name tạo không gian tên để các tài nguyên do Compose sinh ra không đụng nhau.

### 2.2. Project name không tự thay đổi image

Nếu cả hai project khai báo:

~~~yaml
services:
  api:
    image: example/orders-api:dev
~~~

thì cả hai cùng tham chiếu image tag example/orders-api:dev trên Docker host hoặc registry. Project name không tự thêm tiền tố vào image repository hay tag.

Nếu hai lần build dùng cùng image tag cục bộ, lần build sau có thể cập nhật tag trỏ đến image mới. Container đã tạo vẫn tham chiếu image ID mà nó được tạo từ đó, nhưng lệnh pull hoặc tạo container mới theo tag có thể nhận nội dung mới. Để tách artifact giữa các pipeline, dùng tag duy nhất, digest hoặc repository riêng theo quy ước phát hành.

### 2.3. Project name không tự tách host port

Nếu cả hai project đều publish:

~~~yaml
ports:
  - "8080:8080"
~~~

thì cả hai muốn bind cùng host port 8080. Project name khác nhau không làm cho cùng một host port trở thành hai cổng độc lập. Một container có thể khởi động thất bại vì port đã được sử dụng.

Hãy dùng biến nội suy hoặc file cấu hình theo môi trường để cấp host port khác nhau, hoặc chỉ publish cổng ở reverse proxy/gateway dùng chung.

## 3. Các cách đặt project name

Compose có nhiều nguồn để xác định project name. Theo thứ tự ưu tiên thông dụng từ cao xuống thấp:

1. Tùy chọn dòng lệnh -p hoặc --project-name.
2. Biến môi trường COMPOSE_PROJECT_NAME.
3. Thuộc tính name ở cấp cao nhất trong Compose file.
4. Tên thư mục project được xác định từ project directory.
5. Tên thư mục hiện tại khi không có project directory hoặc Compose file chỉ định khác.

Khi dùng nhiều file Compose qua -f, project directory mặc định thường được xác định theo thư mục của file Compose đầu tiên; có thể điều chỉnh bằng --project-directory. Cần giữ cách gọi nhất quán giữa up, ps, logs và down.

### 3.1. Đặt tên bằng -p hoặc --project-name

Đây là cách tường minh và có độ ưu tiên cao nhất:

~~~bash
docker compose -p orders-dev up -d
~~~

Hoặc:

~~~bash
docker compose --project-name orders-staging up -d
~~~

Mọi lệnh quản lý project sau đó nên dùng cùng project name:

~~~bash
docker compose -p orders-dev ps
docker compose -p orders-dev logs -f
docker compose -p orders-dev down
~~~

Nếu chạy up với -p orders-dev nhưng chạy down không có -p, Compose có thể suy ra một project name khác từ môi trường hoặc thư mục hiện tại. Khi đó, lệnh down không tác động đến nhóm container mà người vận hành định dọn.

### 3.2. Dùng biến COMPOSE_PROJECT_NAME

Có thể đặt biến môi trường trước khi gọi Compose:

~~~bash
COMPOSE_PROJECT_NAME=orders-dev docker compose up -d
~~~

Trong PowerShell:

~~~powershell
$env:COMPOSE_PROJECT_NAME = "orders-dev"
docker compose up -d
~~~

Biến này hữu ích trong script và CI. Cần xóa hoặc thay đổi biến khi chuyển sang project khác để tránh vô tình điều khiển nhầm stack:

~~~powershell
Remove-Item Env:COMPOSE_PROJECT_NAME
~~~

Trên shell kiểu POSIX, có thể đặt biến chỉ trong một lệnh như ví dụ đầu để không giữ nó trong session.

### 3.3. Dùng thuộc tính name trong Compose file

Có thể khai báo project name ngay trong file:

~~~yaml
name: orders-dev

services:
  app:
    image: example/orders:1.0
~~~

Khi chạy Compose mà không có nguồn ưu tiên cao hơn, project dùng tên orders-dev. Tùy chọn -p hoặc biến COMPOSE_PROJECT_NAME có thể ghi đè giá trị name trong file.

Thuộc tính name phù hợp khi file được thiết kế cho một project cố định. Nếu cùng file cần chạy nhiều bản song song, dùng -p hoặc biến môi trường thường linh hoạt hơn.

### 3.4. Quy tắc tên hợp lệ

Project name phải bắt đầu bằng chữ thường hoặc chữ số và chỉ gồm chữ thường, chữ số, dấu gạch ngang hoặc dấu gạch dưới. Tên có khoảng trắng, dấu chấm, dấu gạch chéo hoặc chữ hoa có thể không hợp lệ.

Ví dụ tên hợp lệ:

~~~text
orders
orders-dev
orders_pr482
team2-staging
~~~

Ví dụ không nên dùng:

~~~text
Orders-Dev
orders.dev
orders/dev
orders dev
~~~

Với tên branch hoặc tên pipeline có ký tự đặc biệt, cần chuẩn hóa thành project name hợp lệ trước khi gọi Compose. Cũng nên giới hạn độ dài và bảo đảm tên duy nhất trong phạm vi Docker daemon.

## 4. Chạy nhiều stack từ cùng một Compose file

Một ưu điểm của project name là có thể dùng lại cùng cấu hình để tạo các môi trường độc lập về tài nguyên Compose.

Ví dụ:

~~~bash
docker compose -p orders-dev -f compose.yaml up -d
docker compose -p orders-staging -f compose.yaml up -d
~~~

Mỗi project có container và network riêng; named volume được Compose quản lý cũng được đặt tên theo project nếu không khai báo tên cố định. Điều này phù hợp để chạy development và staging trên cùng Docker host.

### 4.1. Tách host port theo môi trường

File Compose có thể dùng biến nội suy:

~~~yaml
services:
  web:
    image: example/orders-web:1.0
    ports:
      - "${PUBLIC_PORT:-8080}:8080"
~~~

File env cho development:

~~~dotenv
PUBLIC_PORT=8080
~~~

File env cho staging:

~~~dotenv
PUBLIC_PORT=18080
~~~

Chạy từng project:

~~~bash
docker compose -p orders-dev --env-file ./env/dev.env up -d
docker compose -p orders-staging --env-file ./env/staging.env up -d
~~~

Trong ví dụ, project name tách tài nguyên Compose còn PUBLIC_PORT tách host port. Hai cơ chế giải quyết hai phạm vi khác nhau.

### 4.2. Tách dữ liệu bền vững

Named volume được khai báo trong Compose thường mang project prefix nếu không có tên tùy chỉnh. Ví dụ:

~~~yaml
services:
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Với project orders-dev và orders-staging, Compose có thể tạo hai volume độc lập tương ứng orders-dev_db-data và orders-staging_db-data. Điều này giúp database của hai môi trường không dùng chung thư mục dữ liệu.

Không đổi tên project tùy tiện giữa các lần triển khai nếu muốn tiếp tục dùng volume cũ. Đổi project name có thể làm Compose tìm hoặc tạo volume khác, khiến ứng dụng khởi động với dữ liệu rỗng và gây nhầm rằng dữ liệu đã mất. Trước khi đổi tên, xác định volume hiện tại và lên kế hoạch migration hoặc khai báo volume external có chủ đích.

### 4.3. Tách network mặc định

Compose thường tạo một default network riêng cho mỗi project. Các service trong cùng project có thể giao tiếp qua tên service trên network đó.

Khi chạy hai project khác nhau, default network của chúng tách biệt. Service web trong orders-dev không tự phân giải service db của orders-staging qua DNS service discovery của network riêng.

Đây là cách cô lập mạng hợp lý cho các stack độc lập. Nếu cần giao tiếp có chủ đích, có thể tạo network dùng chung và khai báo external; việc đó cần được thiết kế và kiểm soát riêng.

## 5. Tài nguyên được project name tách và tài nguyên không được tách

Project name giúp Compose đặt tên và nhóm các tài nguyên mà Compose quản lý. Không phải mọi tài nguyên Docker đều tự động nằm trong namespace này.

| Tài nguyên | Được tách theo project mặc định? | Điểm cần chú ý |
|---|---|---|
| Container do Compose tạo | Có | Tên tự sinh và project label |
| Default network | Có | Mỗi project có network mặc định riêng |
| Named network do Compose tạo | Thường có | Tên tùy chỉnh có thể bỏ prefix |
| Named volume do Compose tạo | Thường có | Tên tùy chỉnh có thể bỏ prefix |
| Anonymous volume | Có đối tượng riêng khi tạo | Không nên dựa vào tên ngẫu nhiên để quản lý dữ liệu |
| Bind mount | Không | Dùng đường dẫn host được khai báo |
| Host port | Không | Port là tài nguyên dùng chung trên host |
| Image tag | Không | Cùng repository:tag là cùng tham chiếu trên daemon/registry |
| External network/volume | Không | Được chia sẻ theo tên thật đã khai báo |
| Docker daemon và host kernel | Không | Các project cùng dùng hạ tầng host |

### 5.1. Bind mount không tự có project prefix

Ví dụ:

~~~yaml
services:
  app:
    volumes:
      - ./data:/var/lib/app
~~~

Đường dẫn ./data được phân giải trên host theo project directory và quy tắc Compose. Nếu hai project cùng dùng một project directory hoặc cùng khai báo đường dẫn tuyệt đối /srv/orders/data, chúng có thể cùng mount một dữ liệu nguồn. Project name không tạo bản sao hoặc thư mục riêng cho bind mount.

Để tách dữ liệu, khai báo đường dẫn riêng theo môi trường:

~~~yaml
services:
  app:
    volumes:
      - "${DATA_DIR:-./data}:/var/lib/app"
~~~

File dev.env:

~~~dotenv
DATA_DIR=./data-dev
~~~

File staging.env:

~~~dotenv
DATA_DIR=./data-staging
~~~

Kiểm tra đường dẫn đã nội suy và quyền truy cập host trước khi chạy. Nếu dùng bind mount, người vận hành chịu trách nhiệm tạo, sao lưu và phân quyền thư mục nguồn.

### 5.2. Host port là tài nguyên toàn cục trên host

Hai project có network riêng nhưng vẫn chia sẻ không gian port của host. Nếu cả hai publish 8080:8080, chúng không thể cùng bind cùng địa chỉ host và giao thức trong điều kiện thông thường.

Có thể:

- Dùng host port khác nhau theo môi trường.
- Chỉ publish một reverse proxy/gateway và để các service nội bộ không publish trực tiếp.
- Bind vào địa chỉ IP host khác nhau nếu host có nhiều interface và kiến trúc cho phép.
- Dùng một orchestrator hoặc ingress layer để định tuyến theo hostname/path.

Không xem project name là cơ chế phân bổ port.

### 5.3. container_name có thể phá vỡ tính tách biệt

Nếu khai báo:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    container_name: orders-api
~~~

Compose dùng tên container cố định orders-api thay vì tên tự sinh theo project và service. Khi chạy cùng file trong project thứ hai, tên đó có thể xung đột. container_name cũng hạn chế khả năng scale service thành nhiều replica bằng Compose.

Để chạy nhiều stack, nên để Compose tự đặt tên container. Chỉ dùng container_name khi có yêu cầu tương thích rõ ràng và bảo đảm tên duy nhất trên host.

## 6. Tùy chỉnh tên network và volume

Mặc định, Compose tạo tài nguyên có tên theo project. Nếu khai báo thuộc tính name ở network hoặc volume, tên thật có thể được dùng nguyên vẹn thay vì thêm project prefix.

Ví dụ:

~~~yaml
services:
  app:
    image: example/orders:1.0
    networks:
      - shared-backend
    volumes:
      - shared-data:/var/lib/shared

networks:
  shared-backend:
    name: company-backend

volumes:
  shared-data:
    name: company-orders-data
~~~

Tên thực tế là company-backend và company-orders-data. Nếu nhiều project dùng cùng cấu hình, chúng có thể cùng kết nối network hoặc dùng cùng volume đó tùy cách khai báo và driver. Đây là hành vi có chủ đích hoặc cũng có thể là nguồn xung đột nếu không thiết kế trước.

### 6.1. external true có ý nghĩa gì?

Khi một network hoặc volume được khai báo external, Compose sử dụng tài nguyên đã tồn tại bên ngoài vòng đời project:

~~~yaml
services:
  app:
    image: example/orders:1.0
    networks:
      - shared-backend
    volumes:
      - shared-data:/var/lib/shared

networks:
  shared-backend:
    external: true
    name: company-backend

volumes:
  shared-data:
    external: true
    name: company-orders-data
~~~

Compose không tạo các tài nguyên external này. Nếu network hoặc volume không tồn tại, thao tác có thể thất bại. Compose cũng không xóa tài nguyên external khi chạy down.

external true không tự làm tài nguyên an toàn hoặc chỉ đọc. Nếu nhiều project cùng kết nối external network, container của chúng có thể giao tiếp theo cấu hình network và firewall. Nếu nhiều project mount cùng external volume ở chế độ ghi, dữ liệu có thể bị thay đổi đồng thời.

### 6.2. Khi nào nên chia sẻ network?

Có thể dùng network external khi hai stack cần giao tiếp có chủ đích, ví dụ nhiều ứng dụng phía sau một reverse proxy dùng chung. Khi đó:

- Chỉ gắn những service cần giao tiếp vào shared network.
- Không đưa database hoặc service quản trị vào network chung nếu không cần.
- Dùng tên service hoặc alias rõ ràng và tránh trùng tên DNS.
- Kiểm soát port, firewall và quyền truy cập Docker daemon.
- Xác định stack nào sở hữu network và ai có quyền xóa nó.

Nếu chỉ cần giao tiếp giữa service trong cùng một stack, dùng network mặc định riêng của project thường đơn giản hơn.

### 6.3. Khi nào nên chia sẻ volume?

Chia sẻ volume giữa các project chỉ phù hợp khi ứng dụng được thiết kế để truy cập dữ liệu chung và có cơ chế đồng bộ, khóa hoặc phân quyền phù hợp. Hai database instance không nên mount cùng thư mục data của một database engine cùng lúc nếu engine không hỗ trợ mô hình đó.

Nếu cần dữ liệu dùng chung, cân nhắc object storage, database service riêng, NFS hoặc giao thức ứng dụng thay vì để nhiều container ghi trực tiếp vào cùng một filesystem tùy tiện.

## 7. Label và cách xác định project sở hữu tài nguyên

Compose gắn label để xác định project, service và các thông tin liên quan. Có thể xem label trên container:

~~~bash
docker inspect -f '{{ index .Config.Labels "com.docker.compose.project" }}' orders-dev-api-1
~~~

Xem cả label:

~~~bash
docker inspect -f '{{json .Config.Labels}}' orders-dev-api-1
~~~

Các network và volume do Compose quản lý cũng thường có label project:

~~~bash
docker network inspect orders-dev_backend
docker volume inspect orders-dev_db-data
~~~

Label là cách đáng tin cậy để truy vết quyền sở hữu logic khi tên tài nguyên đã tùy chỉnh. Không nên chỉ dựa vào tiền tố tên vì tài nguyên có thể dùng name cố định hoặc được tạo thủ công.

### 7.1. Liệt kê project

~~~bash
docker compose ls
docker compose ls --all
~~~

Lệnh liệt kê các Compose project mà Docker CLI nhận diện. Tùy trạng thái và phiên bản, project đã dừng có thể chỉ xuất hiện khi dùng tùy chọn hiển thị tất cả.

### 7.2. Liệt kê service trong một project

~~~bash
docker compose -p orders-dev ps
docker compose -p orders-dev ps --all
~~~

Luôn chỉ định project name trong script vận hành nếu có nhiều stack dùng chung host. Điều này làm rõ nhóm tài nguyên mà lệnh đang truy vấn.

## 8. Dọn dẹp đúng project

Project name cũng xác định phạm vi các lệnh quản lý và dọn dẹp. Ví dụ:

~~~bash
docker compose -p orders-dev down
~~~

Lệnh down dừng và xóa container cùng network do project quản lý theo phạm vi lệnh, nhưng mặc định giữ named volume và image. Tài nguyên external không bị Compose xóa.

Nếu thêm -v:

~~~bash
docker compose -p orders-dev down -v
~~~

Compose xóa named volume được khai báo trong Compose file và anonymous volume gắn với container theo hành vi của lệnh. External volume không bị xóa. Đây là thao tác có thể làm mất dữ liệu bền vững, nên chỉ dùng khi đã xác định đúng project và có kế hoạch dữ liệu.

### 8.1. --remove-orphans

Nếu file Compose đã bỏ một service nhưng container cũ của service đó vẫn thuộc project, có thể dùng:

~~~bash
docker compose -p orders-dev down --remove-orphans
~~~

Tùy chọn này xóa container thuộc project nhưng không còn được khai báo trong mô hình Compose hiện tại. Nó không phải lệnh dọn mọi container trên host. Dù vậy, cần kiểm tra project name và file Compose trước khi chạy.

### 8.2. Vì sao không nên đổi project name trước khi down?

Giả sử stack được tạo bằng:

~~~bash
docker compose -p orders-dev up -d
~~~

Nếu sau đó chạy:

~~~bash
docker compose -p orders-staging down
~~~

thì lệnh thứ hai nhắm đến orders-staging, không phải orders-dev. Stack cũ vẫn tồn tại. Khi dọn môi trường, hãy lấy project name từ deployment record hoặc label thay vì suy luận từ thư mục đang đứng.

### 8.3. Dữ liệu bind mount không bị down xóa

Bind mount trỏ đến đường dẫn host do người vận hành quản lý. docker compose down không xóa thư mục nguồn bind mount. Tuy nhiên, container có thể đã ghi hoặc xóa file trong thư mục đó trước khi bị xóa. Cần sao lưu và quản lý dữ liệu theo chính sách host.

## 9. Tách project trong CI và môi trường review

CI thường chạy nhiều pipeline hoặc pull request đồng thời. Nếu mọi pipeline dùng cùng project name, chúng có thể cùng quản lý một stack, cập nhật container của nhau hoặc dọn tài nguyên của job khác.

Hãy tạo project name duy nhất cho mỗi pipeline hoặc môi trường review. Ví dụ:

~~~bash
docker compose -p orders-pr-482 up -d
~~~

Sau khi test hoàn tất:

~~~bash
docker compose -p orders-pr-482 down -v --remove-orphans
~~~

Chỉ dùng -v nếu stack review dùng volume tạm và dữ liệu không cần giữ. Nếu cần giữ dữ liệu kiểm thử để điều tra, không xóa volume tự động.

### 9.1. Chuẩn hóa tên từ branch hoặc pull request

Branch name có thể chứa chữ hoa, dấu gạch chéo hoặc ký tự không hợp lệ. Trước khi dùng làm project name:

- Chuyển về chữ thường.
- Thay ký tự không hợp lệ bằng dấu gạch ngang.
- Loại bỏ dấu gạch ở đầu và cuối.
- Thêm tiền tố dự án nếu cần tránh tên quá ngắn hoặc trùng.
- Giới hạn độ dài theo quy ước nội bộ.
- Đảm bảo hai pipeline đồng thời không tạo cùng tên.

Ví dụ tên branch feature/Payment-API có thể được chuẩn hóa thành orders-feature-payment-api, nhưng cần thêm số PR hoặc mã pipeline nếu có khả năng trùng.

### 9.2. Tạo và dọn stack theo cùng một biến

Ví dụ script shell:

~~~bash
PROJECT_NAME="orders-pr-482"

docker compose -p "$PROJECT_NAME" --env-file ./env/ci.env up -d
docker compose -p "$PROJECT_NAME" ps

# Sau khi kiểm thử hoàn tất:
docker compose -p "$PROJECT_NAME" down -v --remove-orphans
~~~

Biến PROJECT_NAME được dùng nhất quán cho cả tạo, kiểm tra và dọn dẹp. Trong CI thực tế, chỉ chạy bước down sau khi kiểm thử kết thúc và xác nhận job đang sở hữu project đó.

### 9.3. Tránh dùng tên project chung chung

Tên như test, app hoặc dev có thể trùng giữa nhiều repository hoặc job trên cùng daemon. Nên kết hợp tên sản phẩm, môi trường và mã phiên chạy:

~~~text
orders-dev
orders-staging
orders-pr-482
catalog-ci-9182
~~~

Tên rõ ràng giúp người vận hành nhận biết stack và giảm nguy cơ dọn nhầm.

## 10. Project name không phải ranh giới bảo mật

Project name giúp nhóm tài nguyên và tránh xung đột tên do Compose tạo. Nó không tạo Docker daemon riêng, network namespace riêng cho toàn project hay quyền truy cập độc lập. Các container vẫn chạy trên cùng host kernel và có thể được người có quyền Docker quản lý.

Những tình huống làm giảm tính tách biệt:

- Hai project cùng gắn vào một external network.
- Hai project cùng mount một external volume hoặc bind mount path.
- Hai project publish cùng host port hoặc dùng host network.
- Một project mount Docker socket và có quyền điều khiển daemon.
- Người dùng có quyền truy cập Docker daemon có thể xem, dừng hoặc thay đổi container của project khác.
- Image tag hoặc registry credential được dùng chung.

### 10.1. Tách network không thay thế quyền truy cập daemon

Default network riêng giúp service ở project này không tự động kết nối qua Docker DNS với service ở project khác. Tuy nhiên, người có quyền quản trị Docker daemon có thể tạo network, kết nối container hoặc mount dữ liệu theo quyền của daemon. Trên nhiều cấu hình Linux, quyền điều khiển Docker daemon tương đương quyền rất cao trên host.

Không cấp Docker socket cho workload chỉ vì nó cần xem trạng thái một service. Nếu cần quyền quan sát, dùng API hoặc agent với quyền giới hạn phù hợp.

### 10.2. Tách project không thay thế resource limits

Project name không giới hạn CPU, RAM, I/O hoặc số process. Nếu nhiều stack cùng chạy, tổng tài nguyên vẫn cạnh tranh trên host. Cần cấu hình resource limits cho service và giám sát mức sử dụng của từng workload.

### 10.3. Tách project không thay thế network policy

Nếu hai stack được nối vào cùng external network, các container có thể giao tiếp theo khả năng network và ứng dụng. Nếu cần giới hạn kết nối, dùng network riêng, firewall, policy của nền tảng và xác thực ở tầng ứng dụng. Đặt project name khác nhau không đủ để chặn lưu lượng.

## 11. Các mẫu cấu hình tách stack

### 11.1. Hai môi trường hoàn toàn độc lập

~~~yaml
services:
  app:
    image: example/orders:1.0
    ports:
      - "${PUBLIC_PORT}:8080"
    volumes:
      - app-data:/var/lib/orders

volumes:
  app-data:
~~~

Chạy:

~~~bash
docker compose -p orders-dev --env-file ./env/dev.env up -d
docker compose -p orders-staging --env-file ./env/staging.env up -d
~~~

Mỗi môi trường có project name, port và named volume riêng. Không khai báo tên volume cố định nếu mục tiêu là để Compose tự tạo volume riêng cho từng project.

### 11.2. Nhiều stack dùng chung reverse proxy

Có thể tạo một network do hệ thống proxy sở hữu trước:

~~~bash
docker network create edge-proxy
~~~

Trong stack ứng dụng:

~~~yaml
services:
  app:
    image: example/orders:1.0
    networks:
      - default
      - edge

networks:
  edge:
    external: true
    name: edge-proxy
~~~

Stack khác có thể kết nối vào cùng network nếu được thiết kế và cấp quyền phù hợp. Chỉ service cần nhận lưu lượng từ proxy nên gắn vào edge-proxy; database và network nội bộ nên ở network riêng của project.

### 11.3. Dùng volume external có chủ đích

Nếu một dữ liệu thực sự cần tồn tại ngoài vòng đời project, tạo volume trước:

~~~bash
docker volume create shared-reference-data
~~~

Khai báo:

~~~yaml
services:
  app:
    image: example/reference-reader:1.0
    volumes:
      - reference-data:/data:ro

volumes:
  reference-data:
    external: true
    name: shared-reference-data
~~~

Trong ví dụ, ứng dụng mount volume external ở chế độ chỉ đọc. Nhiều project có thể dùng cùng dữ liệu nếu được cấp quyền và cần thiết. Việc quản lý backup, cập nhật và xóa volume thuộc quy trình bên ngoài project Compose.

## 12. Kiểm tra trước khi triển khai nhiều stack

Trước khi chạy stack mới, hãy xác định:

1. Project name sẽ dùng là gì và có trùng stack khác không?
2. Có thuộc tính name ở cấp cao nhất ghi đè tên mặc định không?
3. Có container_name cố định gây xung đột không?
4. Các network và volume có tên tùy chỉnh hoặc external không?
5. Có bind mount path nào được nhiều project dùng chung không?
6. Host port có trùng với service đang chạy không?
7. Image tag có bị dùng chung giữa pipeline không?
8. Có mount Docker socket, host network hoặc tài nguyên host nhạy cảm không?
9. Lệnh down có dùng đúng project name và đúng Compose files không?
10. Có volume nào cần giữ lại để rollback hoặc điều tra không?

## 13. Lệnh kiểm tra và chẩn đoán

Một số lệnh hữu ích:

~~~bash
# Liệt kê Compose project
docker compose ls --all

# Xem service của project
docker compose -p orders-dev ps --all

# Xem container và project label
docker inspect -f '{{.Name}} {{index .Config.Labels "com.docker.compose.project"}}' orders-dev-api-1

# Liệt kê network và volume
docker network ls
docker volume ls

# Kiểm tra network
docker network inspect orders-dev_backend

# Kiểm tra volume
docker volume inspect orders-dev_db-data
~~~

Nếu không chắc tên được tạo, lấy danh sách bằng Docker CLI và đối chiếu label thay vì tự ghép chuỗi theo một quy tắc tên giả định.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chạy stack thứ hai nhưng container bị trùng tên | Có container_name cố định | Bỏ container_name hoặc đặt tên duy nhất |
| Project mới dùng lại dữ liệu database cũ | Volume có name cố định hoặc external | Kiểm tra volume thực tế và tách volume theo project |
| Hai stack tranh chấp cổng | Host port giống nhau | Dùng port khác hoặc reverse proxy |
| down không xóa stack vừa tạo | Project name của down khác project name của up | Dùng cùng -p hoặc COMPOSE_PROJECT_NAME |
| Stack khác kết nối được service nội bộ | Cùng external network hoặc network được chia sẻ | Tách network và chỉ chia sẻ khi có chủ đích |
| Image của stack thay đổi ngoài dự kiến | Cùng image tag bị build/push lại | Dùng tag duy nhất hoặc digest |
| Dọn project làm mất dữ liệu | Dùng down -v với named volume cần giữ | Xác nhận volume và backup trước khi xóa |
| Không thấy project trong docker compose ls | Project dừng, khác Docker context hoặc project metadata không còn | Kiểm tra Docker context, daemon và label container |
| Volume mới được tạo sau khi đổi tên project | Compose tìm tên volume theo project mới | Xác minh volume cũ; migration hoặc khai báo external có kiểm soát |

## 15. Quy trình vận hành nhiều stack

1. Chọn project name duy nhất cho từng môi trường hoặc pipeline.
2. Khai báo project name tường minh bằng -p, COMPOSE_PROJECT_NAME hoặc thuộc tính name.
3. Để Compose tự đặt tên container, network và named volume nếu cần tách biệt.
4. Dùng host port khác nhau hoặc một ingress/reverse proxy dùng chung.
5. Tách bind mount path và image tag nếu dữ liệu hoặc artifact cần độc lập.
6. Chỉ khai báo external network/volume khi có nhu cầu chia sẻ được phê duyệt.
7. Ghi lại project name cùng deployment record để truy xuất đúng stack.
8. Dùng cùng project name cho các lệnh ps, logs, exec và down.
9. Kiểm tra volume trước khi dùng down -v; bảo vệ dữ liệu cần giữ.
10. Theo dõi tài nguyên host vì các project vẫn chia sẻ CPU, RAM, storage và kernel.

## 16. Nguyên tắc kết luận

Project name là khóa định danh một lần triển khai Compose. Nó giúp Compose nhóm container và tạo tên riêng cho network, named volume cùng các tài nguyên do project quản lý. Nhờ vậy, cùng một Compose file có thể chạy nhiều stack song song nếu các tài nguyên dùng chung được kiểm soát.

Đổi project name không tự tách host port, bind mount path, image tag, Docker daemon hoặc tài nguyên external. Những thành phần đó cần cấu hình riêng. Hãy giữ project name ổn định trong toàn bộ vòng đời up, kiểm tra và down; dùng label để xác định quyền sở hữu; và chỉ chia sẻ network hoặc volume khi có chủ đích.

Project name giúp tổ chức và vận hành nhiều stack. Phạm vi bảo mật vẫn cần được xây dựng bằng network isolation, quyền filesystem, user/capability, resource limits, kiểm soát Docker daemon và chính sách truy cập phù hợp.
