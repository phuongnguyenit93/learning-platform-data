# Container là tiến trình được cách ly trên nhân dùng chung

Một máy chủ có thể cần chạy nhiều ứng dụng với phiên bản thư viện, cấu hình và yêu cầu tài nguyên khác nhau. Nếu cài tất cả ứng dụng trực tiếp lên cùng một hệ điều hành, các phụ thuộc có thể xung đột và việc triển khai trở nên khó lặp lại. **Container** giải quyết một phần vấn đề đó bằng cách đóng gói môi trường chạy của ứng dụng và dùng các cơ chế của hệ điều hành để cách ly những tiến trình bên trong.

Container thường được mô tả như một môi trường thực thi nhẹ. Điểm cốt lõi của mô hình này là các container trên cùng một máy Linux **dùng chung nhân hệ điều hành (kernel)**, trong khi mỗi container có thể nhìn thấy một tập tiến trình, cây thư mục, tên máy, giao diện mạng và giới hạn tài nguyên riêng. Vì không phải khởi động một kernel khách cho từng container, container thường khởi động nhanh và dùng ít tài nguyên hơn máy ảo đầy đủ.

Trong phạm vi hệ thống máy tính, container kết nối trực tiếp kiến thức về tiến trình, không gian địa chỉ, hệ thống tệp, mạng, quyền truy cập và lập lịch. Hiểu container đòi hỏi phân biệt phần nào do kernel cung cấp, phần nào do runtime thiết lập và phần nào được đóng gói trong image.

## 1. Container là gì?

Container là một môi trường thực thi trong đó một hoặc nhiều tiến trình được chạy với các góc nhìn tài nguyên và quyền truy cập được giới hạn bằng cơ chế của hệ điều hành. Trên Linux, các cơ chế nền tảng quan trọng gồm **namespaces**, **cgroups**, cùng các cơ chế kiểm soát bảo mật như Linux capabilities, seccomp và Linux Security Modules.

Một container đang chạy thường có:

- Một tiến trình khởi đầu, thường được gọi là tiến trình chính hoặc tiến trình PID 1 bên trong PID namespace của container.
- Một hệ thống tệp gốc (*root filesystem*) chứa chương trình, thư viện và tệp cấu hình mà ứng dụng cần.
- Một tập namespace tạo góc nhìn riêng về một số tài nguyên hệ thống.
- Các thiết lập tài nguyên và quyền truy cập do runtime hoặc nền tảng triển khai cấu hình.
- Có thể có mạng, volume, thiết bị hoặc các tài nguyên được gắn từ máy chủ.

Container không phải là một loại tiến trình hoàn toàn mới mà kernel phải mô phỏng như một máy tính riêng. Trên Linux, runtime cấu hình các cơ chế kernel rồi khởi chạy tiến trình trong môi trường đó. Kernel vẫn lập lịch các tiến trình container như những tiến trình thông thường, nhưng áp dụng namespace, cgroup và các chính sách bảo vệ đã cấu hình.

Trong thực tế, từ “container” có thể chỉ môi trường thực thi, nhóm tiến trình liên quan, hoặc đơn vị được một công cụ như Docker quản lý. Một container có thể chứa nhiều tiến trình, dù cách dùng phổ biến là đóng gói một dịch vụ hoặc một thành phần ứng dụng và để tiến trình chính điều phối công việc.

## 2. Container dùng chung kernel với máy chủ

Kernel chịu trách nhiệm quản lý CPU, bộ nhớ, tiến trình, thiết bị, hệ thống tệp và mạng. Khi một ứng dụng chạy trong container Linux, các lệnh hệ thống (*system calls*) của nó vẫn được xử lý bởi kernel Linux của máy chủ.

    Máy vật lý hoặc máy ảo Linux
    ┌─────────────────────────────────────────────────────────────┐
    │  Kernel Linux dùng chung                                     │
    │  Tiến trình, bộ nhớ, hệ thống tệp, mạng, namespaces, cgroups │
    ├──────────────────────┬──────────────────────┬───────────────┤
    │ Container A          │ Container B          │ Tiến trình host│
    │ Ứng dụng A           │ Ứng dụng B           │ Dịch vụ hệ thống│
    │ Thư viện A           │ Thư viện B           │               │
    │ Root filesystem A    │ Root filesystem B    │               │
    │ Namespace A          │ Namespace B          │               │
    └──────────────────────┴──────────────────────┴───────────────┘

Sơ đồ thể hiện các môi trường người dùng khác nhau cùng dựa trên một kernel. Root filesystem và namespace riêng giúp tiến trình trong container có góc nhìn khác nhau, nhưng không tạo ra kernel độc lập cho mỗi container.

Điều này giải thích một số đặc điểm:

- Container Linux thường khởi động nhanh vì không cần khởi động hệ điều hành khách.
- Các container trên cùng máy phải tương thích với kernel đang chạy. Image có thể chứa thư viện và chương trình của một bản phân phối Linux khác, nhưng không mang theo một kernel Linux riêng để tự khởi động.
- Lỗi hoặc lỗ hổng nghiêm trọng trong kernel có thể ảnh hưởng đến nhiều container cùng máy.
- Container có thể đóng gói không gian người dùng (*user space*) khác nhau, nhưng vẫn dựa vào giao diện system call của kernel máy chủ.

Trên Linux, container thường chạy trực tiếp trên kernel của máy Linux. Trên Windows hoặc macOS, công cụ chạy Linux container phổ biến thường sử dụng một máy ảo Linux hoặc môi trường Linux tương thích làm nơi cung cấp kernel. Vì vậy, khi dùng Docker Desktop trên máy Windows, kernel phục vụ Linux container có thể thuộc máy ảo nền chứ không phải kernel Windows của máy chủ.

## 3. Namespace: tạo góc nhìn riêng về tài nguyên

**Namespace** là cơ chế kernel Linux giúp một nhóm tiến trình nhìn thấy một tập tài nguyên hoặc định danh riêng. Hai nhóm tiến trình có thể sử dụng cùng kernel nhưng nhìn thấy các đối tượng hệ thống khác nhau.

Các loại namespace thường gặp:

| Namespace | Tài nguyên hoặc góc nhìn được cách ly | Ví dụ trong container |
|---|---|---|
| PID | Định danh và cây tiến trình | Tiến trình chính có PID 1 bên trong container |
| Mount | Các điểm gắn kết và cây hệ thống tệp | Container có root filesystem riêng |
| Network | Giao diện mạng, địa chỉ, bảng định tuyến, socket và một số cấu hình mạng | Container có giao diện mạng và địa chỉ IP riêng |
| UTS | Tên máy và tên miền NIS | Container có hostname riêng |
| IPC | Một số cơ chế giao tiếp liên tiến trình System V và POSIX | Không gian IPC được phân tách |
| User | Ánh xạ UID/GID và quyền người dùng | UID 0 bên trong container có thể ánh xạ sang UID không đặc quyền trên host |
| Cgroup | Góc nhìn về cây cgroup | Tiến trình nhìn thấy phạm vi cgroup được giới hạn |

Không phải mọi container đều phải sử dụng tất cả loại namespace theo cùng một cấu hình. Runtime và nền tảng triển khai quyết định namespace nào được tạo, namespace nào được chia sẻ và namespace nào được dùng chung với host hoặc container khác.

### 3.1. PID namespace

PID namespace tạo không gian định danh tiến trình riêng. Một tiến trình có thể có PID 1 bên trong container nhưng có PID khác khi nhìn từ host. Tiến trình trong namespace thông thường chỉ nhìn thấy các tiến trình thuộc namespace đó và các namespace con phù hợp.

Ví dụ, khi chạy lệnh ps bên trong container, danh sách có thể chỉ gồm tiến trình ứng dụng và các tiến trình mà nó tạo ra. Trên host, quản trị viên có thể nhìn thấy tiến trình đó cùng nhiều tiến trình khác của toàn máy.

Tiến trình đầu tiên trong PID namespace thường nhận PID 1. Nó có trách nhiệm đặc biệt trong việc nhận tín hiệu và thu gom các tiến trình con mồ côi (*orphaned processes*) được chuyển giao cho nó. Nếu ứng dụng không xử lý tín hiệu kết thúc hoặc không thu gom tiến trình con đúng cách, container có thể dừng không sạch hoặc để lại tiến trình zombie trong phạm vi của nó. Với ứng dụng phức tạp, có thể dùng một chương trình init nhỏ làm tiến trình PID 1 để xử lý các trách nhiệm này.

### 3.2. Mount namespace và root filesystem

Mount namespace cho phép mỗi nhóm tiến trình có bảng gắn kết riêng. Runtime có thể chuẩn bị một cây thư mục cho container, gắn root filesystem vào đó, rồi chuyển tiến trình vào góc nhìn mới.

Từ bên trong container, ứng dụng có thể thấy /etc, /usr, /app hoặc /var như một hệ thống tệp của riêng nó. Các đường dẫn đó được phân giải theo mount namespace của container. Một thư mục trên host có thể được gắn vào một vị trí trong container, nhưng đường dẫn host và đường dẫn container không nhất thiết giống nhau.

Ví dụ, thư mục /srv/site trên host có thể được bind mount vào /usr/share/nginx/html trong container. Ứng dụng bên trong container đọc dữ liệu ở đường dẫn thứ hai, còn quản trị viên trên host quản lý dữ liệu tại đường dẫn thứ nhất.

### 3.3. Network namespace

Network namespace tạo góc nhìn mạng riêng, bao gồm giao diện mạng, địa chỉ IP, bảng định tuyến, bảng neighbor và các cấu hình mạng liên quan. Container có thể có một cặp giao diện mạng ảo nối với bridge trên host.

Trong cấu hình bridge phổ biến, tiến trình trong container sử dụng địa chỉ IP nội bộ. Runtime có thể thiết lập NAT hoặc ánh xạ cổng để lưu lượng từ bên ngoài đến được dịch vụ trong container. Ví dụ, ánh xạ cổng host 8080 đến cổng 80 của container cho phép người dùng truy cập dịch vụ qua host:8080.

Network namespace không tự động bảo đảm mọi container có mạng riêng biệt hoàn toàn. Các container có thể được cấu hình dùng chung network namespace, kết nối cùng một mạng ảo hoặc dùng chế độ mạng host tùy công cụ và mục đích.

## 4. Cgroups: theo dõi và giới hạn tài nguyên

**Control groups (cgroups)** là cơ chế của kernel Linux để tổ chức tiến trình thành nhóm, theo dõi mức sử dụng và áp dụng giới hạn cho một số tài nguyên. Namespace tạo góc nhìn riêng; cgroups tập trung vào việc quản lý và kiểm soát mức tiêu thụ tài nguyên.

Các loại tài nguyên thường được quản lý gồm:

- **CPU:** giới hạn tỷ lệ hoặc ngân sách thời gian CPU, đồng thời theo dõi mức sử dụng.
- **Bộ nhớ:** đặt giới hạn bộ nhớ và ghi nhận mức sử dụng; nếu vượt giới hạn, kernel có thể thực hiện hành động như kích hoạt OOM handling trong phạm vi liên quan.
- **Số tiến trình:** giới hạn số lượng tiến trình hoặc luồng được tạo trong nhóm.
- **Vào/ra khối:** theo dõi hoặc giới hạn lưu lượng đọc/ghi trên thiết bị được hỗ trợ.

Ví dụ, quản trị viên có thể cấu hình container có giới hạn bộ nhớ 512 MiB và tối đa 1,5 CPU. Khi ứng dụng tăng mức sử dụng tài nguyên, kernel áp dụng chính sách cgroup tương ứng.

Nếu không đặt giới hạn, không nên giả định container tự động có một phần CPU hoặc RAM cố định. Container vẫn có thể cạnh tranh tài nguyên với tiến trình khác trên host. Cgroups giúp nền tảng triển khai đặt giới hạn, phân bổ tương đối và quan sát mức sử dụng một cách có hệ thống.

Linux có cgroups v1 và cgroups v2. Cgroups v2 cung cấp mô hình phân cấp thống nhất hơn; chi tiết controller và cách cấu hình phụ thuộc phiên bản kernel, bản phân phối và runtime.

## 5. Các lớp tạo nên một container

Để hiểu container được tạo ra như thế nào, cần phân biệt image, container đang chạy, runtime và công cụ quản lý container.

### 5.1. Container image

**Image** là gói bất biến theo phiên bản hoặc digest, chứa hệ thống tệp gốc và metadata cần thiết để tạo môi trường chạy. Image thường gồm nhiều lớp (*layers*), chẳng hạn:

- Lớp nền của hệ điều hành người dùng, ví dụ một bộ thư viện tối thiểu.
- Các thư viện phụ thuộc của ứng dụng.
- Mã nguồn đã biên dịch hoặc tệp ứng dụng.
- Cấu hình mặc định như lệnh khởi chạy, biến môi trường và thư mục làm việc.

Image không phải là máy ảo hoàn chỉnh và không mang theo kernel để khởi động. Image cũng không nhất thiết chứa mọi dữ liệu mà ứng dụng cần trong suốt vòng đời; dữ liệu bền vững thường được đặt trên volume hoặc dịch vụ lưu trữ bên ngoài.

### 5.2. Container được tạo từ image

Khi tạo container từ image, runtime chuẩn bị một môi trường thực thi với root filesystem, cấu hình namespace, cgroup, quyền và các kết nối tài nguyên. Một cách triển khai phổ biến là kết hợp các lớp image chỉ đọc với một lớp ghi riêng của container.

Nếu dùng hệ thống tệp dạng union như OverlayFS, các lớp chỉ đọc được ghép với một lớp ghi để tạo góc nhìn thống nhất. Khi ứng dụng sửa hoặc tạo tệp trong container, thay đổi thường được ghi vào lớp ghi của container. Xóa container có thể làm mất lớp ghi này; do đó không nên dùng lớp ghi tạm của container làm nơi duy nhất lưu dữ liệu quan trọng.

### 5.3. Runtime và engine

Các thành phần thường gặp trong hệ sinh thái container:

| Thành phần | Vai trò |
|---|---|
| Công cụ hoặc engine | Cung cấp giao diện tạo, chạy, dừng, xem log và quản lý container, image, network, volume |
| Runtime cấp cao | Quản lý vòng đời container, chuẩn bị cấu hình và phối hợp các thành phần khác |
| Runtime cấp thấp | Thiết lập môi trường kernel cần thiết và khởi chạy tiến trình container |
| Kernel | Cung cấp namespaces, cgroups, hệ thống tệp, mạng và các cơ chế bảo mật |

Trong hệ sinh thái OCI, đặc tả image mô tả định dạng image, đặc tả runtime mô tả cấu hình và môi trường thực thi, còn đặc tả phân phối mô tả cách trao đổi image. Các runtime như runc hoặc crun có thể thực hiện việc tạo môi trường container ở tầng thấp. Docker Engine và các công cụ tương tự cung cấp trải nghiệm quản lý ở tầng cao hơn. Cách phối hợp cụ thể thay đổi theo sản phẩm và cấu hình.

## 6. Vòng đời container

Một container thường trải qua các giai đoạn sau:

1. **Chuẩn bị image:** công cụ tìm image cục bộ hoặc tải image từ registry.
2. **Tạo container:** thiết lập metadata, root filesystem, mount, namespace, cgroup, biến môi trường và cấu hình mạng.
3. **Khởi chạy:** runtime tạo tiến trình chính trong môi trường đã chuẩn bị.
4. **Đang chạy:** kernel lập lịch các tiến trình container, xử lý system call và áp dụng chính sách tài nguyên.
5. **Dừng:** công cụ gửi tín hiệu kết thúc cho tiến trình chính; nếu tiến trình không dừng trong thời gian cho phép, công cụ có thể gửi tín hiệu cưỡng bức.
6. **Xóa:** metadata và lớp ghi tạm được giải phóng theo chính sách của công cụ; volume hoặc dữ liệu bên ngoài có thể vẫn tồn tại.

Container dừng không có nghĩa image bị xóa. Image có thể được dùng để tạo container mới. Tương tự, xóa container không nhất thiết xóa volume đã gắn vào container.

### Container và tiến trình chính

Trong cách dùng phổ biến, vòng đời container gắn với tiến trình chính. Khi tiến trình chính kết thúc, runtime thường coi container đã dừng, ngay cả khi mục đích ban đầu của ứng dụng chưa hoàn tất. Vì vậy, lệnh khởi chạy container cần chạy tiến trình foreground phù hợp.

Một mô hình dễ vận hành là để một dịch vụ chính chạy ở foreground trong container. Nếu cần nhiều thành phần độc lập, thường nên quản lý chúng bằng các container riêng và để hệ thống điều phối kết nối chúng. Tuy nhiên, một container vẫn có thể chạy nhiều tiến trình nếu ứng dụng cần, miễn là có cơ chế quản lý tiến trình và tín hiệu rõ ràng.

## 7. Mạng và lưu trữ của container

### Mạng

Container có thể giao tiếp qua loopback bên trong network namespace, qua mạng ảo giữa các container hoặc qua giao diện kết nối với host. Cấu hình phổ biến trên máy Linux là:

    Client bên ngoài
          |
          v
      Host:8080
          |
          | ánh xạ cổng / NAT
          v
      Bridge mạng ảo
          |
          v
      Container:80
          |
          v
      Tiến trình web server

Ánh xạ cổng là cơ chế chuyển lưu lượng giữa cổng host và cổng trong container. Nó không đồng nghĩa dịch vụ tự động an toàn trước Internet; firewall, địa chỉ bind, xác thực và chính sách mạng vẫn cần được cấu hình.

### Lưu trữ

Có ba kiểu dữ liệu cần phân biệt:

- **Lớp ghi của container:** thay đổi trong root filesystem của container; thường gắn với vòng đời container và có thể mất khi xóa container.
- **Bind mount:** gắn một đường dẫn có sẵn trên host vào một đường dẫn trong container.
- **Volume do nền tảng quản lý:** vùng lưu trữ được công cụ quản lý độc lập với lớp ghi của container, phù hợp cho dữ liệu cần tồn tại qua các lần tạo container.

Ví dụ, một cơ sở dữ liệu có thể chạy trong container nhưng lưu thư mục dữ liệu trên volume. Khi cập nhật image hoặc thay container, dữ liệu vẫn có thể được giữ lại nếu volume không bị xóa và ứng dụng ghi đúng vào vị trí đã gắn.

Không nên gắn tùy tiện các thư mục nhạy cảm của host vào container. Bind mount có thể cấp cho ứng dụng quyền đọc hoặc sửa dữ liệu trên máy chủ tùy quyền và tùy chọn mount. Gắn Docker socket vào container cũng có thể trao quyền kiểm soát rất lớn đối với daemon và host.

## 8. Container khác máy ảo như thế nào?

Container và máy ảo đều giúp tách môi trường thực thi, nhưng ranh giới cách ly được tạo ở những lớp khác nhau.

| Tiêu chí | Container | Máy ảo (VM) |
|---|---|---|
| Kernel | Dùng chung kernel của hệ điều hành host hoặc kernel của máy ảo nền | Mỗi VM chạy kernel của hệ điều hành khách |
| Đơn vị cách ly chính | Tiến trình và tài nguyên được cấu hình qua cơ chế kernel | Máy tính ảo với CPU, bộ nhớ, thiết bị ảo và hệ điều hành khách |
| Khởi động | Thường nhanh, vì khởi chạy tiến trình | Thường lâu hơn, vì phải khởi động hệ điều hành khách |
| Tài nguyên cơ sở | Thường ít hơn, chia sẻ kernel và nhiều dịch vụ nền | Thường cần tài nguyên cho kernel và hệ điều hành khách |
| Khác hệ điều hành kernel | Container Linux không tự mang kernel Linux riêng | VM có thể chạy kernel và hệ điều hành khách khác host nếu hypervisor hỗ trợ |
| Cách ly | Dựa nhiều vào cấu hình và bảo mật kernel | Có ranh giới hypervisor và phần cứng ảo hóa |

Container phù hợp khi cần đóng gói ứng dụng, triển khai nhanh và chạy nhiều dịch vụ trên cùng nền kernel tương thích. VM phù hợp khi cần kernel riêng, hệ điều hành khách khác biệt hoặc ranh giới ảo hóa ở cấp máy. Hai cách tiếp cận có thể kết hợp: nhiều container Linux có thể chạy bên trong một VM Linux.

Không nên hiểu container luôn kém an toàn hoặc VM luôn an toàn tuyệt đối. Mức độ bảo vệ phụ thuộc cấu hình, lỗ hổng, quyền được cấp và cách vận hành. Tuy nhiên, việc dùng chung kernel khiến container có một bề mặt rủi ro chung mà VM không có theo cùng cách.

## 9. Bảo mật và giới hạn cách ly

Container tạo ra các ranh giới hữu ích, nhưng cấu hình sai có thể làm suy yếu chúng. Vì kernel được chia sẻ, việc kiểm soát quyền của tiến trình và giảm bề mặt tấn công là rất quan trọng.

Các cơ chế bảo vệ thường được kết hợp:

- **Linux capabilities:** chia quyền đặc quyền của root thành các quyền nhỏ hơn. Có thể loại bỏ capability không cần thiết thay vì chạy ứng dụng với toàn bộ quyền.
- **Seccomp:** lọc các system call mà tiến trình được phép thực hiện.
- **Linux Security Modules:** các cơ chế như SELinux hoặc AppArmor áp dụng chính sách kiểm soát truy cập bổ sung.
- **User namespace:** ánh xạ UID/GID bên trong container sang định danh khác trên host, giúp hỗ trợ chạy rootless hoặc giảm đặc quyền.
- **Cgroups:** giới hạn tài nguyên để một container khó chiếm toàn bộ CPU, RAM hoặc số tiến trình của máy.
- **Filesystem và mount options:** dùng root filesystem chỉ đọc khi phù hợp, giới hạn thiết bị, tránh gắn các đường dẫn nhạy cảm và cấu hình quyền tối thiểu.

Một số nguyên tắc vận hành:

1. Chạy ứng dụng bằng người dùng không đặc quyền khi có thể.
2. Chỉ cấp capability và quyền truy cập thật sự cần thiết.
3. Dùng image có nguồn gốc rõ ràng, cập nhật bản vá và kiểm tra các thành phần phụ thuộc.
4. Đặt giới hạn CPU, bộ nhớ và số tiến trình phù hợp với tải dự kiến.
5. Không dùng chế độ privileged nếu không có lý do rõ ràng; chế độ này có thể cấp nhiều quyền host cho container.
6. Tránh gắn socket quản lý container hoặc thư mục nhạy cảm của host vào ứng dụng không đáng tin cậy.
7. Theo dõi log, lỗ hổng image và hành vi bất thường khi container chạy.

Container có thể giúp giảm ảnh hưởng giữa các ứng dụng, nhưng không phải ranh giới bảo mật tuyệt đối. Lỗ hổng kernel, runtime cấu hình sai, quyền đặc quyền quá rộng hoặc mount không an toàn có thể cho phép tiến trình container ảnh hưởng đến host hay container khác.

## 10. Thực hành với Docker

Các lệnh dưới đây minh họa vòng đời container bằng Docker CLI. Cần có Docker Engine hoặc môi trường tương thích đã được cài đặt và đang hoạt động.

    # Tải image nginx từ registry nếu máy chưa có
    docker pull nginx:stable

    # Tạo và chạy container, ánh xạ cổng host 8080 đến cổng 80 trong container
    docker run -d --name web-demo -p 8080:80 nginx:stable

    # Liệt kê container đang chạy
    docker ps

    # Xem log của tiến trình chính
    docker logs web-demo

    # Mở một shell tương tác bên trong container nếu image có shell
    docker exec -it web-demo sh

    # Dừng container
    docker stop web-demo

    # Xóa container đã dừng
    docker rm web-demo

Trong ví dụ này, image nginx:stable cung cấp chương trình và các tệp cần thiết. Lệnh -p 8080:80 yêu cầu công cụ ánh xạ cổng 8080 trên host đến cổng 80 trong container. Tên web-demo là tên quản lý do người dùng đặt; nó không phải PID.

Có thể cấu hình giới hạn tài nguyên và mount dữ liệu khi chạy:

    # Giới hạn bộ nhớ và CPU; gắn thư mục site vào document root ở chế độ chỉ đọc
    docker run -d --name web-limited --memory=512m --cpus=1.5 \
      -p 8081:80 \
      --mount type=bind,src="$PWD/site",dst=/usr/share/nginx/html,readonly \
      nginx:stable

Lệnh trên dùng cú pháp shell kiểu Unix. Trên PowerShell, cách biểu diễn đường dẫn hiện tại và cách xuống dòng khác nhau; cần điều chỉnh lệnh theo shell đang sử dụng. Đường dẫn nguồn của bind mount phải tồn tại và được Docker daemon truy cập được.

Một số lệnh quan sát:

    # Xem cấu hình và trạng thái container
    docker inspect web-limited

    # Xem mức sử dụng tài nguyên hiện tại
    docker stats web-limited

    # Xem tiến trình bên trong container
    docker top web-limited

Các lệnh Docker là giao diện của công cụ quản lý. Chúng không phải system call trực tiếp của ứng dụng; engine/runtime chuyển yêu cầu thành cấu hình và thao tác phù hợp với kernel.

## 11. Container trong hệ thống nhiều dịch vụ

Một ứng dụng hiện đại có thể được chia thành nhiều dịch vụ: giao diện web, API, cơ sở dữ liệu, hàng đợi và tác vụ nền. Mỗi dịch vụ có thể được đóng gói thành image riêng, triển khai thành container riêng và giao tiếp qua mạng.

    Người dùng
        |
        v
    Container Web
        |
        v
    Container API
       / \
      v   v
    Container Database    Container Queue
                                |
                                v
                          Container Worker
                                |
                                v
                          Container Database

Việc chia dịch vụ thành các container giúp cập nhật, mở rộng và giới hạn tài nguyên từng thành phần. Tuy nhiên, nó cũng làm tăng yêu cầu vận hành: cấu hình mạng, lưu trữ bền vững, bí mật, giám sát, sao lưu và xử lý lỗi giữa các dịch vụ.

Khi số lượng container lớn hoặc cần chạy trên nhiều máy, nền tảng điều phối như Kubernetes có thể quản lý lịch chạy, khôi phục container, phân phối dịch vụ và mở rộng số bản sao. Nền tảng điều phối không thay thế kernel; nó ra quyết định và gọi các runtime trên từng node để tạo môi trường thực thi.

## 12. Những nhầm lẫn thường gặp

- **Container không có kernel riêng trong mô hình Linux container thông thường.** Nó dùng kernel của host hoặc kernel Linux do môi trường máy ảo nền cung cấp.
- **Image và container khác nhau.** Image là mẫu hệ thống tệp và metadata; container là một môi trường được tạo từ image và có trạng thái vòng đời riêng.
- **Namespace và cgroups có vai trò khác nhau.** Namespace tạo góc nhìn riêng về tài nguyên; cgroups theo dõi và giới hạn mức sử dụng tài nguyên.
- **Container không tự động có giới hạn CPU/RAM.** Cần cấu hình cgroup hoặc chính sách của nền tảng.
- **Dữ liệu trong lớp ghi container có thể không bền vững.** Dữ liệu quan trọng nên đặt trên volume hoặc hệ thống lưu trữ phù hợp.
- **PID 1 bên trong container có trách nhiệm đặc biệt.** Tiến trình chính cần xử lý tín hiệu và tiến trình con đúng cách.
- **Container không phải ranh giới bảo mật tuyệt đối.** Quyền đặc quyền, mount nhạy cảm và lỗ hổng kernel có thể làm suy yếu cách ly.
- **Đường dẫn trong container không nhất thiết là đường dẫn trên host.** Mount namespace có thể trình bày cùng dữ liệu dưới một đường dẫn khác.

## 13. Tự kiểm tra

1. Vì sao có thể nói container là tiến trình được cách ly trên kernel dùng chung?
2. PID namespace và network namespace tạo ra những góc nhìn riêng nào?
3. Cgroups khác namespaces ở mục tiêu quản lý ra sao?
4. Vì sao image có thể chứa thư viện của một bản phân phối Linux nhưng không cần mang theo kernel của bản phân phối đó?
5. Điều gì có thể xảy ra với dữ liệu chỉ được ghi vào lớp ghi của container khi container bị xóa?
6. Vì sao một container chạy với quyền root hoặc chế độ privileged cần được xem xét cẩn thận?
7. Nếu một container lắng nghe cổng 80 nhưng người dùng truy cập host qua cổng 8080, cơ chế nào có thể nối hai cổng đó?
8. Trên Windows, vì sao Docker Desktop có thể cần một máy ảo Linux để chạy Linux container?

Khi trả lời được các câu hỏi này, người học có thể giải thích container bằng các cơ chế hệ điều hành cụ thể: kernel dùng chung xử lý tiến trình, namespaces tạo góc nhìn riêng, cgroups kiểm soát tài nguyên, runtime thiết lập môi trường và image cung cấp hệ thống tệp cùng cấu hình cho ứng dụng.
