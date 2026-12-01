# Vai trò của WSL 2 trong môi trường Docker Desktop trên Windows

Trong chương **Chuẩn bị môi trường và thao tác với container engine**, WSL 2 là lớp nền tảng giúp Docker Desktop chạy Linux containers trên Windows. WSL 2 cung cấp một môi trường Linux có kernel thật bên trong một máy ảo nhẹ do Windows quản lý. Docker Desktop sử dụng môi trường này để chạy Docker Engine, còn người phát triển có thể thao tác từ PowerShell, Windows Terminal hoặc các bản phân phối Linux đã bật tích hợp WSL.

Đây là kiến thức nền tảng của **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Khi hiểu vai trò của WSL 2, người học có thể phân biệt rõ Windows host, Linux environment, Docker Engine và container; từ đó thiết lập đúng môi trường, tổ chức mã nguồn và dữ liệu, xử lý mạng, giới hạn tài nguyên và khắc phục lỗi khi phát triển ứng dụng container trên Windows.

## 1. WSL 2 là gì?

**Windows Subsystem for Linux (WSL)** cho phép chạy môi trường Linux trên Windows mà không cần người dùng tự quản lý một máy tính Linux riêng. WSL có hai thế hệ chính:

- **WSL 1** chuyển đổi các lời gọi hệ thống Linux để tương tác với kernel Windows. Nó không chạy một Linux kernel thực thụ.
- **WSL 2** chạy một Linux kernel thực bên trong một máy ảo nhẹ được Windows quản lý. Kernel được cập nhật thông qua cơ chế cập nhật WSL.

Sự khác biệt này quan trọng với container Linux. Docker cần các khả năng của kernel Linux như namespaces, cgroups, filesystem và network stack để tạo và cô lập container. WSL 2 cung cấp môi trường kernel tương thích để Docker Desktop vận hành Linux containers trên máy Windows.

WSL 2 vẫn sử dụng công nghệ ảo hóa. Điểm thuận tiện là Windows quản lý máy ảo nền, tích hợp filesystem, mạng và công cụ phát triển; người dùng không phải tự cài đặt và quản trị một máy ảo Linux đầy đủ như khi dùng giải pháp ảo hóa truyền thống.

WSL 2 và Docker Engine có nhiệm vụ khác nhau:

- WSL 2 cung cấp Linux kernel và môi trường chạy Linux.
- Docker Engine quản lý image, container, network, volume và vòng đời container.
- Docker Desktop cài đặt, cấu hình và kết nối các thành phần Docker trên Windows với backend Linux.
- Bản phân phối Linux như Ubuntu là môi trường làm việc mà người dùng có thể mở terminal, chạy shell, Git, compiler và công cụ phát triển.

Vì vậy, chỉ cài WSL 2 chưa có nghĩa là đã có Docker Engine. Docker Desktop hoặc một cách cài đặt Docker Engine phù hợp vẫn cần thiết để tạo và quản lý container.

## 2. Kiến trúc Docker Desktop khi dùng WSL 2

Khi bật WSL 2 backend, Docker Desktop dùng một môi trường Linux do chính Docker Desktop quản lý để chạy Docker Engine. Các bản phân phối Linux của người dùng có thể được bật WSL Integration để truy cập Docker Engine đó.

Sơ đồ khái quát:

~~~text
Windows host
  |
  +-- PowerShell / Windows Terminal
  |       |
  |       +-- Docker CLI
  |
  +-- Docker Desktop
          |
          +-- WSL 2 backend
                  |
                  +-- Linux kernel trong lightweight VM
                  |
                  +-- Linux environment do Docker Desktop quản lý
                          |
                          +-- Docker Engine
                                  |
                                  +-- Images và container layers
                                  +-- Networks và volumes
                                  +-- Linux containers

Ubuntu / Debian / distro WSL của người dùng
  |
  +-- Shell, Git, compiler, editor và ứng dụng phát triển
  |
  +-- WSL Integration
          |
          +-- Docker CLI và kết nối tới Docker Engine của Docker Desktop
~~~

Cần hiểu một điểm quan trọng: Docker Engine của Docker Desktop không nhất thiết chạy bên trong bản Ubuntu mà người dùng mở terminal. Docker Desktop quản lý môi trường Linux backend riêng; WSL Integration kết nối các distro được chọn tới engine đó.

Một lệnh như sau có thể được chạy từ PowerShell hoặc từ một distro WSL đã bật tích hợp:

~~~bash
docker version
~~~

Kết quả có phần Client và Server. Client là công cụ dòng lệnh mà người dùng gọi; Server phản ánh Docker Engine đang phục vụ yêu cầu. Nếu chỉ thấy Client nhưng không kết nối được Server, cần kiểm tra Docker Desktop, backend và Docker context.

### 2.1. Luồng xử lý khi chạy container

Khi người dùng chạy:

~~~bash
docker run --rm hello-world
~~~

luồng xử lý khái quát như sau:

1. Docker CLI nhận lệnh và gửi yêu cầu tới Docker Engine.
2. Docker Engine kiểm tra image cục bộ; nếu chưa có, engine tải image từ registry.
3. Engine chuẩn bị các image layers và writable layer cho container.
4. Engine yêu cầu runtime tạo tiến trình container trong môi trường Linux.
5. Kernel Linux của WSL 2 cung cấp cơ chế cô lập tiến trình, mạng, mount và giới hạn tài nguyên cần thiết.
6. Container chạy, trả kết quả về terminal và được xóa sau khi tiến trình kết thúc vì có tùy chọn **--rm**.

Container Linux dùng chung kernel Linux trong môi trường WSL 2. Mỗi container có filesystem, network namespace và góc nhìn tiến trình được cô lập theo cấu hình, nhưng không có một kernel riêng như một máy ảo độc lập.

## 3. Vì sao Docker Desktop sử dụng WSL 2?

WSL 2 giúp Docker Desktop cung cấp môi trường Linux phù hợp cho Linux containers trên Windows. Những lợi ích chính gồm:

**Tương thích với Linux kernel.** Docker có thể sử dụng các tính năng kernel Linux cần thiết cho container, thay vì phải mô phỏng toàn bộ hành vi Linux bằng một lớp tương thích như WSL 1.

**Tích hợp với công cụ phát triển trên Windows.** Người dùng có thể mở dự án bằng editor trên Windows, làm việc trong shell Linux và gọi Docker CLI từ cả hai môi trường khi đã cấu hình tích hợp.

**Giảm công việc quản trị máy ảo.** Windows và Docker Desktop quản lý backend ảo hóa. Người dùng không cần tự tạo, cài hệ điều hành, cấp card mạng và bảo trì một máy ảo Linux riêng chỉ để chạy Docker.

**Môi trường gần với Linux triển khai.** Khi ứng dụng đích là Linux, việc build và chạy container trên Linux kernel giúp phát hiện sớm nhiều khác biệt về package, quyền file, shell, filesystem và hành vi tiến trình.

**Hỗ trợ quy trình nhiều dịch vụ.** Docker Compose có thể khởi động API, database, cache và message broker trong cùng môi trường phát triển. WSL 2 cung cấp nền tảng Linux để các container đó chạy.

WSL 2 không làm cho container trở thành máy ảo. Các container Linux vẫn chia sẻ kernel của môi trường Linux backend, trong khi mỗi máy ảo có kernel và hệ điều hành riêng. WSL 2 cung cấp một lớp máy ảo nền cho toàn bộ môi trường container Linux của Docker Desktop.

## 4. WSL Integration và các bản phân phối Linux

WSL có thể cài nhiều bản phân phối Linux, ví dụ Ubuntu hoặc Debian. Docker Desktop cho phép bật tích hợp cho từng distro. Khi bật, terminal trong distro có thể sử dụng Docker CLI và kết nối tới Docker Engine do Docker Desktop quản lý.

Quy trình cấu hình thường gồm:

1. Cài và khởi chạy WSL 2 trên Windows.
2. Cài Docker Desktop và chọn WSL 2 làm backend cho Linux containers.
3. Khởi chạy Docker Desktop, chờ engine sẵn sàng.
4. Mở Settings của Docker Desktop và vào phần Resources, WSL Integration.
5. Bật tích hợp cho distro cần dùng, ví dụ Ubuntu.
6. Đóng và mở lại terminal của distro, sau đó kiểm tra bằng **docker version**.

Tên và vị trí một số mục trong Settings có thể thay đổi theo phiên bản Docker Desktop. Hãy tìm phần WSL Integration trong nhóm tài nguyên khi cấu hình.

Có thể kiểm tra trạng thái WSL từ PowerShell:

~~~powershell
wsl --status
wsl --list --verbose
~~~

Kết quả **wsl --list --verbose** hiển thị các distro và phiên bản WSL đang dùng. Distro cần chạy ở Version 2 để sử dụng môi trường WSL 2. Nếu một distro đang dùng Version 1, có thể chuyển đổi bằng lệnh:

~~~powershell
wsl --set-version Ubuntu 2
~~~

Thay **Ubuntu** bằng đúng tên distro xuất hiện trong danh sách trên máy. Lệnh chuyển đổi có thể mất thời gian tùy dung lượng filesystem.

Để cập nhật kernel và thành phần WSL:

~~~powershell
wsl --update
~~~

Sau khi thay đổi cấu hình WSL hoặc khi backend bị kẹt, có thể tắt các instance WSL đang chạy:

~~~powershell
wsl --shutdown
~~~

Lệnh này dừng toàn bộ distro WSL đang hoạt động. Hãy lưu công việc trong các terminal và ứng dụng Linux trước khi chạy. Sau đó mở lại Docker Desktop và distro cần dùng.

### 4.1. Không cài hai Docker Engine độc lập một cách tùy tiện

Khi đã bật WSL Integration, Docker Desktop cung cấp khả năng gọi engine của nó từ distro. Cài thêm một Docker Engine độc lập trong cùng distro có thể tạo ra hai daemon, hai bộ lưu trữ image và hai cấu hình socket khác nhau. Khi đó, lệnh **docker** có thể kết nối nhầm engine hoặc hoạt động không nhất quán.

Trong môi trường dùng Docker Desktop, nên chọn một engine làm nơi quản lý container và dùng WSL Integration để các distro truy cập engine đó. Chỉ cài Docker Engine riêng trong distro khi có nhu cầu kiến trúc rõ ràng và đã chủ động quản lý xung đột dịch vụ, socket, context, storage cùng vòng đời daemon.

## 5. Mã nguồn và filesystem: nên đặt dự án ở đâu?

WSL 2 có filesystem Linux riêng cho từng distro. Windows có thể truy cập filesystem này thông qua đường dẫn mạng WSL, còn distro có thể truy cập ổ đĩa Windows qua các mount như **/mnt/c**.

Cả hai cách đều hữu ích, nhưng vị trí mã nguồn ảnh hưởng đến hiệu năng khi container truy cập file qua bind mount.

Với dự án Linux được build hoặc chạy trong Linux containers, thông thường nên đặt mã nguồn trong filesystem Linux, ví dụ:

~~~bash
mkdir -p ~/projects/catalog-api
cd ~/projects/catalog-api
~~~

Nếu mã nguồn nằm trên ổ Windows, ví dụ **C:\Users\dev\projects\catalog-api**, distro thường truy cập qua đường dẫn dạng **/mnt/c/Users/dev/projects/catalog-api**. Cách này thuận tiện khi các công cụ Windows cần truy cập trực tiếp, nhưng thao tác I/O với nhiều file nhỏ có thể chậm hơn khi bind mount vào Linux containers. Các công cụ theo dõi thay đổi file cũng có thể hoạt động khác so với filesystem Linux.

Khuyến nghị thực tế:

- Đặt mã nguồn trong **/home/<user>** hoặc thư mục Linux tương đương khi phần lớn build và chạy diễn ra trong Linux containers.
- Dùng editor hỗ trợ mở dự án trong WSL, để editor thao tác trực tiếp với filesystem Linux.
- Đặt file cần chia sẻ với Windows ở vị trí phù hợp, nhưng tránh chuyển toàn bộ dự án qua lại giữa hai filesystem trong mỗi lần build.
- Không tự ý sửa quyền hoặc chủ sở hữu file hàng loạt để xử lý lỗi mount; hãy kiểm tra user chạy container và quyền của thư mục cụ thể.
- Dùng **.dockerignore** để loại bỏ thư mục build, cache, dependency cục bộ và file không cần gửi vào build context.

Ví dụ .dockerignore:

~~~text
.git
node_modules
target
build
dist
.env
*.log
~~~

Nội dung cần loại trừ phụ thuộc vào ngôn ngữ và cấu trúc dự án. Không đưa file chứa mật khẩu hoặc token vào build context nếu Dockerfile không cần chúng.

## 6. WSL 2, image, container và dữ liệu Docker

Docker Desktop lưu image, writable layers và dữ liệu volume trong vùng lưu trữ do nó quản lý trên backend. Vùng lưu trữ này được quản lý tách biệt với filesystem của distro mà người dùng dùng để viết mã nguồn.

Điều đó có một số hệ quả:

- Xóa một container không đồng nghĩa xóa image hoặc named volume của nó.
- Xóa distro Ubuntu không nhất thiết xóa dữ liệu Docker do Docker Desktop quản lý.
- Xóa hoặc reset dữ liệu Docker Desktop có thể làm mất container, image và volume được lưu trong vùng dữ liệu của Docker Desktop.
- Dữ liệu trong thư mục của distro và dữ liệu trong Docker named volume có vòng đời riêng.

Với dữ liệu cần tồn tại sau khi container bị tạo lại, hãy dùng named volume hoặc một dịch vụ lưu trữ bên ngoài thay vì ghi vào writable layer. Ví dụ:

~~~bash
docker volume create pgdata
docker run -d \
  --name postgres-dev \
  -e POSTGRES_PASSWORD=dev-password \
  -v pgdata:/var/lib/postgresql/data \
  -p 5432:5432 \
  postgres:17
~~~

Named volume **pgdata** được Docker quản lý và tồn tại độc lập với container **postgres-dev**. Nếu xóa container rồi tạo lại với cùng volume, database có thể sử dụng lại dữ liệu trước đó. Trong ví dụ học tập, mật khẩu được truyền trực tiếp để minh họa cú pháp; không dùng cách này cho thông tin xác thực production hoặc commit mật khẩu vào repository.

Có thể kiểm tra tài nguyên lưu trữ Docker bằng:

~~~bash
docker volume ls
docker system df
~~~

Named volume không phải là bản backup. Dữ liệu vẫn có thể bị xóa do thao tác nhầm, hỏng storage hoặc lỗi logic. Với dữ liệu quan trọng, cần backup ra vị trí độc lập và kiểm thử restore định kỳ.

Docker Desktop có thể cho phép thay đổi vị trí disk image trong Settings. Việc di chuyển hoặc sao lưu vùng dữ liệu Docker cần thực hiện theo quy trình của phiên bản Docker Desktop đang dùng; không sao chép hay chỉnh sửa file đĩa ảo khi backend đang hoạt động.

## 7. Mạng giữa Windows, WSL 2 và container

Docker Desktop quản lý mạng container và cơ chế chuyển tiếp cổng để ứng dụng trên Windows có thể truy cập dịch vụ trong container. Người phát triển thường không cần tự tìm địa chỉ IP của máy ảo WSL 2.

Ví dụ chạy một web server trong container:

~~~bash
docker run --rm -d --name web-demo -p 8080:80 nginx
~~~

Tùy chọn **-p 8080:80** công bố cổng 80 trong container tại cổng 8080 trên host. Có thể mở trình duyệt trên Windows và truy cập:

~~~text
http://localhost:8080
~~~

Sau khi thử nghiệm xong:

~~~bash
docker stop web-demo
~~~

Một container có thể cần kết nối tới dịch vụ đang chạy trên Windows host. Với Docker Desktop, hostname **host.docker.internal** thường được dùng để container truy cập host. Ví dụ, nếu một dịch vụ phát triển trên Windows lắng nghe cổng 9000, ứng dụng trong container có thể thử kết nối tới **host.docker.internal:9000**, với điều kiện firewall và dịch vụ cho phép kết nối.

Các điểm cần nhớ:

- Các container cùng một Docker network có thể giao tiếp bằng tên service hoặc container theo cấu hình DNS của network.
- Từ Windows host, dùng cổng đã publish để truy cập dịch vụ container.
- Từ container, không mặc định dùng **localhost** để chỉ Windows host; **localhost** bên trong container là chính container đó.
- Không phụ thuộc vào IP nội bộ của WSL 2 vì địa chỉ có thể thay đổi sau khi khởi động lại.
- Nếu cổng đã được một ứng dụng khác sử dụng, Docker có thể không publish được cổng. Hãy chọn cổng host khác hoặc dừng dịch vụ đang chiếm cổng.

## 8. CPU, bộ nhớ và tài nguyên WSL 2

WSL 2 chạy trong máy ảo nhẹ và sử dụng tài nguyên của máy Windows. Docker containers tiêu thụ CPU, memory, dung lượng đĩa và I/O thông qua môi trường Linux backend. Khi chạy nhiều container, database hoặc build image lớn, việc đặt giới hạn tài nguyên giúp máy phát triển ổn định hơn.

Tùy phiên bản Windows và Docker Desktop, tài nguyên WSL 2 có thể được điều chỉnh bằng file **.wslconfig** trong thư mục hồ sơ người dùng Windows. Ví dụ:

~~~ini
[wsl2]
memory=8GB
processors=4
swap=2GB
~~~

Đây chỉ là cấu hình minh họa. Hãy chọn giới hạn phù hợp với RAM, CPU và nhu cầu của máy. Giới hạn quá thấp có thể khiến build thất bại hoặc database bị dừng do thiếu bộ nhớ; cấp quá nhiều cho WSL 2 có thể làm Windows và các ứng dụng khác thiếu tài nguyên.

Sau khi sửa cấu hình WSL 2, cần dừng các instance WSL để cấu hình được áp dụng cho lần khởi động tiếp theo:

~~~powershell
wsl --shutdown
~~~

Sau đó khởi động lại Docker Desktop và distro cần dùng. Một số thiết lập trong Docker Desktop có thể phụ thuộc backend và phiên bản; hãy kiểm tra tài liệu và giao diện Settings hiện tại trước khi thay đổi cấu hình cấp máy.

Ngoài giới hạn của WSL 2, vẫn nên đặt giới hạn CPU và memory cho từng container khi phù hợp. Ví dụ:

~~~bash
docker run --rm --memory=512m --cpus=1 nginx
~~~

Lệnh trên giới hạn container ở mức 512 MiB memory và tối đa một CPU theo cơ chế của Docker. Giới hạn container và giới hạn tổng WSL 2 giải quyết hai phạm vi khác nhau: một bên kiểm soát từng workload, bên còn lại giới hạn tài nguyên của môi trường Linux backend.

## 9. WSL 2 có thay thế được Windows containers không?

WSL 2 backend của Docker Desktop chủ yếu phục vụ **Linux containers** trên Windows. Linux containers dùng Linux kernel được cung cấp bởi WSL 2 backend.

**Windows containers** cần Windows kernel và môi trường tương thích Windows container. Docker Desktop có chế độ chuyển đổi giữa Linux containers và Windows containers trên các phiên bản, cấu hình được hỗ trợ. Khi chuyển chế độ, loại image có thể chạy cũng thay đổi; một Linux image như **nginx:latest** không thể chạy trực tiếp như một Windows container chỉ vì Docker Desktop đang mở trên Windows.

Hãy chọn loại container theo hệ điều hành đích:

| Nhu cầu | Môi trường phù hợp |
|---|---|
| Phát triển API Linux, web server Linux, database Linux | Docker Desktop với WSL 2 backend |
| Kiểm thử image Linux trước khi triển khai lên máy chủ Linux | Docker Desktop với WSL 2 backend |
| Chạy ứng dụng phụ thuộc Windows APIs hoặc Windows base image | Windows containers trên môi trường Windows được hỗ trợ |
| Phát triển công cụ dòng lệnh và build Linux | Distro WSL 2, có thể bật Docker Desktop WSL Integration |

WSL 2 không biến Windows thành Linux và cũng không làm cho Windows containers chạy trên Linux kernel. Nó cung cấp backend Linux để chạy workload Linux.

## 10. Bảo mật khi tích hợp Docker Desktop với WSL 2

WSL 2 tạo môi trường Linux thuận tiện, nhưng không thay thế các nguyên tắc bảo mật container. Người dùng cần quản lý quyền truy cập vào Docker Engine, distro WSL, filesystem Windows và dữ liệu được mount vào container.

Một số nguyên tắc cần áp dụng:

- Chỉ bật WSL Integration cho các distro cần sử dụng và có nguồn gốc đáng tin cậy.
- Hiểu rằng người có quyền điều khiển Docker Engine có thể tạo container mount filesystem host và truy cập dữ liệu mà tài khoản cho phép.
- Không mount toàn bộ ổ đĩa hoặc thư mục cá nhân vào container nếu ứng dụng chỉ cần một thư mục con.
- Không lưu mật khẩu, token hoặc khóa riêng trong Dockerfile, image layer, file cấu hình được commit hoặc command history.
- Dùng user không phải root trong container khi ứng dụng hỗ trợ; kiểm soát quyền đọc và ghi trên volume.
- Dùng image có nguồn gốc rõ ràng, cập nhật image nền và quét lỗ hổng theo quy trình của dự án.
- Không coi WSL 2 hoặc container là ranh giới bảo mật thay thế cho tài khoản Windows, firewall và chính sách bảo vệ dữ liệu của máy.

Vì các container Linux chia sẻ kernel của backend, lỗ hổng ở kernel hoặc cấu hình Docker có thể ảnh hưởng rộng hơn một container. Hãy cập nhật Windows, WSL, Docker Desktop và image nền theo chính sách bảo trì của tổ chức.

## 11. Quy trình kiểm tra và khắc phục lỗi thường gặp

Khi Docker Desktop không chạy hoặc distro WSL không kết nối được Docker Engine, hãy kiểm tra theo từng lớp.

### 11.1. Xác nhận WSL 2 hoạt động

Trong PowerShell:

~~~powershell
wsl --status
wsl --list --verbose
~~~

Xác nhận distro cần dùng có Version 2. Nếu WSL cần cập nhật:

~~~powershell
wsl --update
~~~

Nếu distro vẫn đang chạy Version 1 và cần chuyển sang Version 2:

~~~powershell
wsl --set-version Ubuntu 2
~~~

### 11.2. Xác nhận Docker Desktop và engine

Mở Docker Desktop, chờ trạng thái engine sẵn sàng, rồi chạy:

~~~bash
docker version
docker info
docker run --rm hello-world
~~~

Nếu **docker version** chỉ hiển thị thông tin Client hoặc báo lỗi kết nối Server, hãy kiểm tra Docker Desktop đã khởi động và đang dùng đúng backend hay chưa. Nếu nhiều Docker context tồn tại, kiểm tra context đang hoạt động:

~~~bash
docker context ls
~~~

### 11.3. Kiểm tra tích hợp distro

Nếu lệnh **docker** không có trong terminal Ubuntu hoặc không kết nối được engine:

1. Kiểm tra Docker Desktop đang chạy.
2. Mở Settings, vào Resources rồi WSL Integration.
3. Xác nhận distro đang sử dụng được bật tích hợp.
4. Đóng terminal distro và mở lại.
5. Chạy lại **docker version**.

Không vội cài một daemon khác trong distro khi nguyên nhân có thể chỉ là WSL Integration chưa được bật.

### 11.4. Khởi động lại backend WSL

Nếu Docker Desktop hoặc distro bị kẹt, lưu công việc rồi chạy từ PowerShell:

~~~powershell
wsl --shutdown
~~~

Mở lại Docker Desktop, đợi engine sẵn sàng và mở lại distro. Nếu vấn đề vẫn còn, ghi nhận thông báo lỗi và phiên bản Windows, WSL, Docker Desktop để đối chiếu với tài liệu hỗ trợ tương ứng.

### 11.5. Xử lý build hoặc bind mount chậm

Nếu build hoặc test chậm khi dự án nằm trên ổ Windows, thử đặt bản làm việc trong filesystem Linux của distro, ví dụ **~/projects**, rồi chạy lại lệnh build. Kiểm tra thêm build context, **.dockerignore**, số lượng file được mount và tiến trình đồng bộ file của editor.

### 11.6. Xử lý lỗi publish port

Nếu container không thể publish cổng, kiểm tra cổng host có bị ứng dụng khác chiếm hay không:

~~~powershell
netstat -ano | findstr :8080
~~~

Có thể chọn cổng host khác, ví dụ **-p 8081:80**, rồi truy cập **http://localhost:8081**. Nếu dịch vụ vẫn không truy cập được, kiểm tra container có đang chạy, ứng dụng có lắng nghe đúng cổng bên trong container và firewall có cho phép kết nối hay không.

## 12. Checklist thiết lập môi trường phát triển

Trước khi bắt đầu dự án container trên Windows, có thể xác nhận các điểm sau:

- [ ] Máy đã bật yêu cầu ảo hóa phần cứng và WSL 2 hoạt động.
- [ ] Các distro cần dùng đang chạy ở WSL Version 2.
- [ ] Docker Desktop đã cài đặt và chọn WSL 2 backend cho Linux containers.
- [ ] WSL Integration đã bật cho distro phát triển.
- [ ] **docker version** hiển thị được cả Client và Server.
- [ ] **docker run --rm hello-world** chạy thành công.
- [ ] Mã nguồn được đặt ở filesystem phù hợp với công cụ build và bind mount.
- [ ] Dữ liệu cần giữ được lưu trong named volume hoặc dịch vụ lưu trữ bên ngoài.
- [ ] Cổng publish, CPU, memory và dung lượng đĩa phù hợp với workload.
- [ ] Secrets và quyền mount filesystem được quản lý cẩn thận.

## 13. Kết luận về vai trò của WSL 2

WSL 2 cung cấp Linux kernel trong một máy ảo nhẹ do Windows quản lý. Docker Desktop sử dụng backend này để chạy Docker Engine và Linux containers; WSL Integration giúp các bản phân phối Linux của người dùng truy cập engine. Nhờ đó, nhà phát triển có thể dùng công cụ Windows và Linux trong cùng quy trình, đồng thời chạy ứng dụng trong môi trường gần với Linux triển khai.

Khi thiết kế môi trường làm việc, hãy phân biệt rõ trách nhiệm của từng lớp: Windows cung cấp host, WSL 2 cung cấp kernel Linux, Docker Desktop quản lý backend và kết nối, Docker Engine quản lý container, còn distro WSL là nơi người dùng làm việc với shell và mã nguồn. Cách phân lớp này giúp lựa chọn đúng vị trí lưu mã nguồn và dữ liệu, hiểu đường đi của network, đặt giới hạn tài nguyên và xử lý sự cố có hệ thống.
