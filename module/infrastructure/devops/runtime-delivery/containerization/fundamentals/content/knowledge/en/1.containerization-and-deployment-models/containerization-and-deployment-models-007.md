# Ứng dụng stateless, stateful và dữ liệu cần tồn tại sau triển khai

Trong chương **Nền tảng container hóa và lựa chọn mô hình triển khai**, việc phân loại ứng dụng theo cách chúng sử dụng dữ liệu giúp chọn đúng cách đóng gói, chạy và cập nhật container. Đây là một phần cốt lõi của **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**: hiểu image, các layer, runtime, cơ chế cô lập bằng namespaces và cgroups để xây dựng, phân phối và vận hành ứng dụng an toàn.

Một container có thể bị dừng, xóa rồi tạo lại từ cùng một image. Vì vậy, thiết kế triển khai cần trả lời hai câu hỏi: thành phần nào có thể thay thế bất cứ lúc nào, và dữ liệu nào phải còn nguyên sau khi thành phần đó được thay thế? Câu trả lời dẫn đến hai khái niệm **stateless** và **stateful**.

## 1. Trạng thái ứng dụng nằm ở đâu?

Container image là gói bất biến gồm các layer chỉ đọc. Khi runtime tạo container, nó bổ sung một writable layer cho các thay đổi phát sinh trong lúc chạy. Runtime dùng namespaces để cô lập góc nhìn về tiến trình, mạng, mount và các tài nguyên khác; cgroups giới hạn và theo dõi mức sử dụng CPU, bộ nhớ cùng một số tài nguyên hệ thống.

Writable layer thuộc về vòng đời của container. Nó thường còn nguyên khi container chỉ được stop rồi start lại, nhưng sẽ mất khi container bị xóa và tạo mới. Một lần triển khai có thể tạo container mới từ image mới, thay thế container cũ hoặc chuyển workload sang máy khác. Do đó, dữ liệu nghiệp vụ đặt trong writable layer có nguy cơ biến mất khi triển khai.

Có thể hình dung các lớp lưu trữ như sau:

~~~text
Image
  ├── Layer hệ điều hành và thư viện (chỉ đọc)
  ├── Layer ứng dụng (chỉ đọc)
  └── Layer cấu hình mặc định (chỉ đọc)
             |
             v
Container runtime
  ├── Writable layer của container (vòng đời ngắn)
  ├── Mount volume hoặc bind mount (vòng đời riêng)
  └── Kết nối tới dịch vụ dữ liệu bên ngoài
~~~

Image mô tả cách tạo môi trường chạy ứng dụng; nó không phải nơi lưu trạng thái phát sinh trong quá trình xử lý người dùng. Việc tạo image mới cũng không nên phụ thuộc vào dữ liệu thực tế của môi trường production.

Máy ảo thường có đĩa ảo gắn với vòng đời máy ảo, trong khi container dùng chung kernel của máy chủ và có thể được tạo lại nhanh từ image. Tuy nhiên, cả hai mô hình đều cần một kế hoạch lưu trữ và sao lưu rõ ràng. Không nên xem việc dữ liệu nằm trên đĩa máy ảo hay trong container là bảo đảm đủ cho khả năng khôi phục.

## 2. Ứng dụng stateless

Một ứng dụng **stateless** không cần giữ trạng thái phiên làm việc hoặc dữ liệu nghiệp vụ cục bộ giữa các request để xử lý request tiếp theo. Mỗi instance có thể nhận một request độc lập và dựa vào dữ liệu được gửi kèm hoặc các dịch vụ lưu trữ dùng chung.

Ví dụ, một API nhận yêu cầu xem thông tin sản phẩm, đọc dữ liệu từ database rồi trả kết quả. Nếu một instance API dừng đột ngột, instance khác có thể tiếp tục xử lý request kế tiếp vì thông tin sản phẩm không chỉ nằm trong bộ nhớ hoặc filesystem của instance đã dừng.

Những đặc điểm thường gặp:

- Có thể tạo mới hoặc thay thế instance từ cùng một image mà không cần phục hồi dữ liệu cục bộ.
- Có thể chạy nhiều bản sao sau load balancer để tăng khả năng phục vụ.
- Không phụ thuộc vào một container cụ thể để giữ phiên người dùng.
- Cấu hình môi trường, thông tin xác thực và dữ liệu nghiệp vụ được cung cấp qua cơ chế bên ngoài.
- Log được ghi ra stdout/stderr hoặc chuyển tới hệ thống thu thập log tập trung, thay vì chỉ lưu trong filesystem của container.

Stateless không có nghĩa là toàn hệ thống không có trạng thái. Một API stateless thường vẫn đọc và ghi database, cache hoặc message broker. Ý nghĩa của stateless là bản thân instance API không phải nơi duy nhất giữ trạng thái cần thiết để instance tiếp tục phục vụ.

### 2.1. Xử lý session và dữ liệu tạm

Nếu lưu session trong bộ nhớ của một instance, người dùng có thể bị mất phiên khi request tiếp theo được chuyển sang instance khác. Có thể khắc phục bằng cách lưu session ở một kho dùng chung như Redis hoặc database, để mọi instance truy cập cùng một trạng thái.

Sticky session có thể giữ người dùng trên cùng một instance trong một khoảng thời gian, nhưng nó tạo phụ thuộc vào instance đó. Khi instance bị thay thế hoặc mất kết nối, phiên vẫn có thể mất nếu không có nơi lưu trữ dùng chung. Với hệ thống cần mở rộng và triển khai thường xuyên, lưu session bên ngoài thường dễ vận hành hơn.

Dữ liệu tải lên cũng không nên chỉ nằm ở thư mục trong container API. Hãy lưu file vào object storage hoặc một hệ thống lưu trữ dùng chung, rồi lưu metadata và khóa tham chiếu trong database. Khi đó, mọi instance API có thể truy cập cùng một file mà không cần chia sẻ writable layer.

### 2.2. Vì sao stateless thuận lợi khi triển khai?

Khi ứng dụng không giữ dữ liệu quan trọng trong từng instance, hệ thống có thể:

- Thêm instance để đáp ứng tải tăng.
- Thay instance lỗi bằng instance mới.
- Triển khai phiên bản mới theo rolling update.
- Chuyển workload sang node khác khi bảo trì hoặc node gặp sự cố.
- Khôi phục năng lực phục vụ bằng cách tạo lại container từ image đã phát hành.

Các khả năng này chỉ hoạt động tốt khi những phụ thuộc bên ngoài như database, cache, object storage và message broker cũng được thiết kế phù hợp về dung lượng, tính sẵn sàng, bảo mật và khả năng phục hồi.

## 3. Ứng dụng stateful

Một ứng dụng hoặc workload **stateful** cần giữ dữ liệu hoặc danh tính ổn định qua các lần restart, thay thế hay chuyển vị trí chạy. Trạng thái có thể là dữ liệu giao dịch, hàng đợi, chỉ mục tìm kiếm, tệp người dùng, log cần lưu lâu dài hoặc dữ liệu phục vụ đồng bộ giữa các node.

Ví dụ phổ biến:

- PostgreSQL hoặc MySQL lưu dữ liệu nghiệp vụ.
- Message broker lưu message chưa được xử lý.
- Hệ thống tìm kiếm lưu chỉ mục đã xây dựng.
- Dịch vụ lưu trữ file quản lý dữ liệu được tải lên.
- Một workload phân tán cần danh tính node ổn định để phối hợp thành viên.

Với workload stateful, cần quản lý đồng thời vòng đời container và vòng đời dữ liệu. Xóa container có thể là thao tác bình thường trong triển khai; xóa volume chứa database có thể là sự cố nghiêm trọng.

Stateful không đồng nghĩa với một tiến trình duy nhất hoặc không thể mở rộng. Database có thể dùng replication, sharding hoặc clustering. Tuy nhiên, những cơ chế đó cần quy tắc về đồng bộ, phân quyền ghi, quorum, phục hồi và nhất quán dữ liệu. Chỉ tăng số replica container không tự động tạo ra một cụm dữ liệu an toàn.

## 4. Phân loại theo nơi lưu trạng thái

Hãy phân loại từng thành phần theo vị trí lưu trạng thái và hậu quả khi instance bị thay thế. Một hệ thống thực tế thường kết hợp cả hai kiểu:

| Thành phần | Cách sử dụng trạng thái | Cách triển khai thường phù hợp |
|---|---|---|
| API xử lý request | Không giữ trạng thái nghiệp vụ cục bộ | Stateless, có thể chạy nhiều replica |
| Web frontend phục vụ nội dung tĩnh | Nội dung nằm trong image hoặc CDN | Stateless |
| Session người dùng | Dùng chung giữa các instance | API stateless, session lưu ở Redis/database |
| Database | Dữ liệu phải tồn tại qua triển khai | Stateful, volume bền vững hoặc dịch vụ database được quản lý |
| Message broker | Message có thể cần tồn tại sau restart | Stateful, lưu trữ bền vững và cơ chế replication phù hợp |
| File người dùng | Cần truy cập từ nhiều instance và tồn tại lâu dài | Object storage hoặc hệ thống file dùng chung |
| Cache có thể tái tạo | Có thể mất và nạp lại từ nguồn chính | Có thể dùng cache ngoài; mức độ bền vững tùy yêu cầu |
| Log vận hành | Cần tra cứu sau khi container bị xóa | Thu thập log tập trung |

Một ứng dụng có thể có phần xử lý stateless và phần lưu trữ stateful. Chẳng hạn, dịch vụ thương mại điện tử có nhiều replica API stateless, một database stateful, một cache dùng chung và object storage cho hình ảnh sản phẩm. Thiết kế này cho phép cập nhật API thường xuyên mà không phải gắn dữ liệu nghiệp vụ vào từng replica.

## 5. Các lựa chọn lưu trữ và vòng đời dữ liệu

### 5.1. Writable layer của container

Writable layer phù hợp với dữ liệu tạm trong lúc tiến trình chạy, chẳng hạn file trung gian, cache có thể tạo lại hoặc dữ liệu scratch. Nó không phù hợp để giữ database, file người dùng hay bất kỳ dữ liệu nào cần sống qua việc tạo lại container.

Không nên coi stop/start là cách kiểm chứng duy nhất cho độ bền dữ liệu. Hãy kiểm tra đúng tình huống triển khai thực tế: xóa container cũ, tạo container mới từ image và xác minh dữ liệu cần giữ vẫn truy cập được từ nơi lưu trữ đã chọn.

### 5.2. Bind mount

Bind mount gắn một đường dẫn cụ thể trên máy chủ vào container. Nó hữu ích trong phát triển, khi cần sửa mã nguồn trên máy chủ và thấy thay đổi trong container, hoặc khi một ứng dụng cần truy cập một thư mục do máy chủ quản lý.

Bind mount phụ thuộc vào cấu trúc filesystem và quyền trên host. Khi container chuyển sang node khác, đường dẫn đó có thể không tồn tại hoặc chứa dữ liệu khác. Vì vậy, cần quản lý đường dẫn, quyền truy cập, backup và quy trình di chuyển dữ liệu.

### 5.3. Named volume

Named volume được runtime quản lý và có vòng đời tách khỏi container. Đây là lựa chọn phổ biến để lưu dữ liệu database trong môi trường container đơn máy hoặc môi trường phát triển.

Volume giúp dữ liệu còn lại khi container bị xóa, miễn là volume không bị xóa và storage phía dưới vẫn an toàn. Volume không tự tạo bản sao lưu, không tự nhân bản sang máy khác và không bảo đảm database có thể khôi phục sau lỗi logic hoặc hỏng dữ liệu.

### 5.4. Storage do nền tảng hoặc dịch vụ bên ngoài quản lý

Trong môi trường nhiều node, workload có thể dùng persistent volume do nền tảng điều phối gắn vào. Storage có thể dựa trên block storage, network filesystem hoặc giải pháp chuyên dụng. Cần kiểm tra chế độ truy cập, hiệu năng, khả năng gắn volume, giới hạn vùng triển khai và cách xử lý khi node gặp sự cố.

Object storage phù hợp với file và blob cần truy cập qua API, có khả năng mở rộng và không gắn chặt với filesystem của một container. Database được quản lý có thể giảm công việc vận hành hạ tầng, nhưng đội phát triển vẫn phải chịu trách nhiệm về schema, quyền truy cập, backup, retention và kiểm thử phục hồi.

| Loại lưu trữ | Dữ liệu thường đặt ở đó | Điểm cần quản lý |
|---|---|---|
| Writable layer | File tạm, cache có thể tái tạo | Mất khi container bị xóa |
| Bind mount | Mã nguồn phát triển, thư mục host được quản lý | Đường dẫn và quyền trên host |
| Named volume | Dữ liệu bền vững của container trên một runtime | Vòng đời volume, backup, phục hồi |
| Persistent volume của nền tảng | Database hoặc dữ liệu cần gắn vào workload trên nhiều node | Access mode, vị trí, hiệu năng, khả năng gắn lại |
| Object storage | Ảnh, video, tệp đính kèm, bản xuất | Quyền truy cập, versioning, retention, lifecycle |
| Dịch vụ database bên ngoài | Dữ liệu giao dịch và dữ liệu có cấu trúc | Kết nối, xác thực, backup, HA và chi phí |

## 6. Mẫu triển khai: API stateless và PostgreSQL stateful

Ví dụ dưới đây dùng Docker Compose để chạy một API và PostgreSQL. API được tạo từ image và có thể thay thế. PostgreSQL lưu dữ liệu trong named volume tên là **pgdata**. Cả hai dịch vụ đọc mật khẩu từ secret file được mount vào container.

~~~yaml
services:
  api:
    image: registry.example.com/catalog-api:1.4.0
    ports:
      - "8080:8080"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: app_user
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_user -d appdb"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong ví dụ:

- API kết nối database qua tên dịch vụ **db** trên mạng mặc định do Compose tạo. API không cần biết địa chỉ IP cố định của container database.
- API nhận đường dẫn secret qua biến **DB_PASSWORD_FILE**; ứng dụng cần được lập trình để đọc nội dung file đó.
- PostgreSQL nhận mật khẩu qua **POSTGRES_PASSWORD_FILE**, một tùy chọn được image chính thức của PostgreSQL hỗ trợ.
- **pgdata** được mount vào thư mục dữ liệu của PostgreSQL. Khi container database được tạo lại, volume tiếp tục cung cấp dữ liệu cũ.
- Healthcheck giúp Compose chờ database báo sẵn sàng trước khi khởi động API. Ứng dụng vẫn cần xử lý trường hợp database mất kết nối sau thời điểm khởi động.
- File mật khẩu chỉ là ví dụ cho môi trường được kiểm soát. Không commit file secret vào Git; production nên dùng kho quản lý secret của nền tảng và giới hạn quyền đọc file.

Khởi chạy và kiểm tra dịch vụ:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f api
~~~

Sau khi xác nhận database có dữ liệu, có thể thử tạo lại container:

~~~bash
docker compose down
docker compose up -d
~~~

Named volume mặc định vẫn được giữ sau lệnh **docker compose down**, vì vậy PostgreSQL có thể sử dụng lại dữ liệu trong **pgdata**. Ngược lại, lệnh dưới đây xóa cả các volume do Compose quản lý cho dự án:

~~~bash
docker compose down -v
~~~

Chỉ dùng tùy chọn **-v** khi chủ đích xóa dữ liệu. Trong môi trường có dữ liệu cần giữ, phải kiểm tra volume đích và quy trình backup trước khi thực hiện thao tác xóa.

Có thể xem các volume bằng:

~~~bash
docker volume ls
docker volume inspect <ten-volume>
~~~

Ví dụ này minh họa cách tách vòng đời API và dữ liệu database. Nó chưa phải một cấu hình production hoàn chỉnh: cần bổ sung quản lý secret phù hợp, backup tự động, giám sát, giới hạn tài nguyên, chính sách cập nhật image, phục hồi sau sự cố và cấu hình bảo mật theo môi trường.

## 7. Triển khai và mở rộng mà không làm mất dữ liệu

### 7.1. Mở rộng thành phần stateless

Với API stateless, bộ điều phối hoặc load balancer có thể phân phối request tới nhiều replica. Khi triển khai phiên bản mới, hệ thống có thể tạo replica mới, kiểm tra readiness rồi chuyển traffic dần sang phiên bản mới. Replica cũ được dừng sau khi request đang xử lý hoàn tất hoặc hết thời gian drain.

Ứng dụng cần:

- Không lưu session hoặc file quan trọng trong filesystem cục bộ.
- Có readiness check phản ánh khả năng nhận request.
- Xử lý tín hiệu dừng, ngừng nhận request mới và hoàn tất công việc đang chạy trong thời hạn cho phép.
- Kết nối lại database, cache và broker khi dịch vụ phụ thuộc khởi động lại.
- Giữ cấu hình bên ngoài image để cùng một image có thể chạy ở nhiều môi trường.

### 7.2. Vận hành thành phần stateful

Với database hoặc broker, cần xác định rõ dữ liệu nằm trên volume nào, volume được gắn vào node nào, ai có quyền ghi và cách khôi phục khi node hoặc storage gặp lỗi. Không nên tăng replica bằng cách gắn cùng một volume cho nhiều instance nếu hệ thống lưu trữ và ứng dụng không hỗ trợ chế độ truy cập đồng thời đó.

Trong Kubernetes, StatefulSet cung cấp danh tính mạng và thứ tự ổn định cho các Pod; PersistentVolumeClaim yêu cầu storage cho từng workload. Hai cơ chế này giúp quản lý workload stateful, nhưng không thay thế backup, replication, kiểm tra tính nhất quán hay quy trình phục hồi. Cần xác minh loại storage và access mode thực tế có đáp ứng yêu cầu của ứng dụng hay không.

### 7.3. Cập nhật schema và tương thích phiên bản

Triển khai ứng dụng mới có thể đồng thời thay đổi schema database. Nếu phiên bản cũ và mới cùng chạy trong rolling update, cả hai có thể truy cập database trong một khoảng thời gian. Migration cần được thiết kế để những phiên bản đang chạy đều tương thích trong giai đoạn chuyển tiếp.

Một quy trình thường dùng:

1. Sao lưu và xác minh khả năng phục hồi dữ liệu trước thay đổi có rủi ro.
2. Thêm cấu trúc mới theo cách phiên bản hiện tại vẫn hoạt động.
3. Triển khai ứng dụng có thể đọc hoặc ghi theo cấu trúc mới.
4. Chuyển dữ liệu theo từng bước và theo dõi lỗi, độ trễ, tính nhất quán.
5. Chỉ xóa cấu trúc cũ sau khi không còn phiên bản nào phụ thuộc vào nó.

Nếu migration đã xóa hoặc biến đổi dữ liệu theo cách không thể đảo ngược, rollback image không đủ để khôi phục trạng thái cũ. Khi đó phải có kế hoạch phục hồi dữ liệu riêng và xác định trước điều kiện dừng triển khai.

## 8. Bảo vệ dữ liệu và tài nguyên

Dữ liệu tồn tại lâu dài cần được bảo vệ trong toàn bộ vòng đời, từ lúc tạo đến lúc xóa:

- **Quyền truy cập:** cấp quyền tối thiểu cho user trong container, dịch vụ và storage; tránh chạy tiến trình với quyền cao khi không cần.
- **Secrets:** không đóng gói mật khẩu, token hoặc khóa riêng vào image hay source code. Dùng secret store, giới hạn người đọc và có quy trình xoay vòng.
- **Mã hóa:** cân nhắc mã hóa khi truyền và khi lưu, đặc biệt với dữ liệu nhạy cảm và backup.
- **Backup:** xác định tần suất, thời gian lưu, phạm vi dữ liệu, điểm khôi phục và người chịu trách nhiệm. Backup phải được lưu tách biệt với workload có thể gặp sự cố.
- **Kiểm thử restore:** định kỳ khôi phục vào môi trường kiểm thử để xác minh backup dùng được và thời gian phục hồi đáp ứng yêu cầu.
- **Giám sát:** theo dõi dung lượng volume, tốc độ tăng dữ liệu, lỗi I/O, kết nối, replication lag và dung lượng còn lại.
- **Giới hạn tài nguyên:** cấu hình CPU và memory phù hợp bằng cơ chế của runtime hoặc nền tảng. Thiếu bộ nhớ có thể làm tiến trình bị dừng; thiếu dung lượng storage có thể khiến database ngừng ghi.
- **Vòng đời dữ liệu:** đặt chính sách retention, lưu trữ dài hạn và xóa dữ liệu theo yêu cầu nghiệp vụ.

Cgroups giúp kiểm soát tài nguyên tiến trình, nhưng giới hạn CPU hoặc memory không thay thế việc lập kế hoạch dung lượng database và storage. Một workload stateful cần theo dõi cả tài nguyên tính toán lẫn sức khỏe của lớp lưu trữ.

## 9. Những lỗi thiết kế thường gặp

**Lưu file người dùng trong thư mục của container API.** Khi API được triển khai lại hoặc chạy nhiều replica, file có thể mất hoặc chỉ tồn tại trên một instance. Hãy chuyển file sang object storage hoặc một hệ thống lưu trữ dùng chung và lưu tham chiếu trong database.

**Lưu session trong bộ nhớ của từng replica.** Request tiếp theo có thể đến replica khác. Hãy dùng session store dùng chung hoặc thiết kế cơ chế xác thực stateless phù hợp.

**Cho rằng named volume đồng nghĩa với backup.** Volume chỉ tách dữ liệu khỏi vòng đời container. Nó vẫn có thể bị xóa, hỏng hoặc bị ảnh hưởng bởi lỗi logic. Hãy có backup độc lập và kiểm thử restore.

**Dùng một volume cho nhiều replica database mà không kiểm tra khả năng ghi đồng thời.** Việc gắn cùng storage không tự tạo cơ chế đồng bộ giao dịch. Hãy dùng mô hình replication hoặc clustering được database hỗ trợ.

**Đóng gói dữ liệu production vào image.** Image nên chứa ứng dụng và dependency cần thiết. Dữ liệu runtime, secret và cấu hình môi trường cần được quản lý riêng.

**Triển khai migration không tương thích với phiên bản cũ.** Rolling update có thể khiến hai phiên bản truy cập schema khác nhau trong cùng thời điểm. Hãy lập kế hoạch migration theo từng giai đoạn và chuẩn bị phương án phục hồi.

**Xóa volume trong quy trình dọn dẹp.** Các lệnh xóa tài nguyên có thể làm mất dữ liệu ngoài dự kiến. Hãy phân biệt tài nguyên tạm với volume cần giữ, kiểm tra đúng tên và xác nhận trạng thái backup trước khi xóa.

## 10. Quy trình lựa chọn mô hình triển khai

Khi thiết kế một dịch vụ container, hãy đi lần lượt qua các câu hỏi sau:

1. Thành phần có cần giữ trạng thái giữa hai request hoặc hai lần khởi động không?
2. Trạng thái đó có thể được chuyển sang database, cache, broker hoặc object storage dùng chung không?
3. Nếu container bị xóa ngay lúc này, dữ liệu nào phải còn nguyên và dữ liệu nào có thể tạo lại?
4. Storage có cần truy cập từ nhiều node hoặc nhiều replica không? Cơ chế truy cập đồng thời có được hỗ trợ không?
5. Ai chịu trách nhiệm backup, restore, replication, mã hóa, quyền truy cập và retention?
6. Khi cập nhật image hoặc schema, phiên bản cũ và mới có thể cùng chạy trong thời gian chuyển tiếp không?
7. Làm thế nào để kiểm chứng dữ liệu còn nguyên sau khi tạo container mới và khôi phục được sau sự cố?

Với một API stateless, mục tiêu là tạo và thay thế instance dễ dàng bằng image đã phát hành. Với database hoặc workload stateful, mục tiêu là giữ dữ liệu nhất quán và có thể phục hồi qua các thay đổi về container, node và phiên bản. Nhiều hệ thống kết hợp cả hai: lớp xử lý stateless mở rộng linh hoạt, còn lớp dữ liệu stateful được vận hành với storage, backup và quy trình khôi phục phù hợp.

Thiết kế tốt bắt đầu từ việc xác định rõ dữ liệu cần tồn tại bao lâu, ai cần truy cập và điều gì xảy ra khi một container biến mất. Khi những yêu cầu đó được thể hiện trong lựa chọn storage và quy trình triển khai, container có thể được tạo mới thường xuyên mà dữ liệu nghiệp vụ vẫn được quản lý có chủ đích.
