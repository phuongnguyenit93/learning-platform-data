# Phân biệt Docker Engine trên Linux và môi trường Docker Desktop

Trong chương **Chuẩn bị môi trường và thao tác với container engine**, việc chọn đúng môi trường chạy Docker giúp người học hiểu container đang dùng kernel nào, dữ liệu nằm ở đâu và lệnh Docker đang điều khiển máy nào. Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần nắm cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Docker Engine trên Linux và Docker Desktop đều có thể cung cấp môi trường để build image và chạy container. Khác biệt quan trọng nằm ở nơi Docker Engine hoạt động và cách môi trường đó kết nối với hệ điều hành máy phát triển:

- Trên Linux, Docker Engine có thể chạy trực tiếp trên hệ điều hành host và sử dụng kernel Linux của host.
- Trên macOS và Windows, Docker Desktop thường chạy Linux containers bên trong một máy ảo Linux được quản lý tự động. Docker Desktop cung cấp giao diện, cấu hình tài nguyên và tích hợp với hệ điều hành host.

Docker Desktop cũng có thể chạy trên Linux và vẫn sử dụng một máy ảo riêng cho môi trường Docker của nó. Vì vậy, không nên hiểu đơn giản rằng Docker Desktop chỉ là giao diện đồ họa của Docker Engine trên host.

Sau bài học, người học có thể:

- Mô tả các thành phần chính của Docker Engine và vai trò của Docker Desktop.
- Giải thích vì sao Docker Engine trên Linux có thể dùng trực tiếp kernel host, trong khi Docker Desktop thường cần một Linux VM để chạy Linux containers trên macOS và Windows.
- Kiểm tra Docker context và xác định Docker CLI đang gửi yêu cầu đến engine nào.
- Phân biệt hệ thống tệp, mạng và giới hạn tài nguyên của host với những tài nguyên mà engine trong VM nhìn thấy.
- Chọn môi trường phù hợp cho phát triển cục bộ, kiểm thử và vận hành trên máy chủ Linux.

## 1. Docker Engine là gì?

**Docker Engine** là nền tảng phía máy chủ dùng để tạo và quản lý image, container, network và volume. Trong cách triển khai Docker phổ biến, các thành phần chính gồm:

- **Docker daemon (dockerd)**: tiếp nhận yêu cầu qua Docker API, quản lý image, container, network, volume và phối hợp các thành phần bên dưới.
- **Docker API**: giao diện mà client sử dụng để gửi yêu cầu đến daemon. API thường được truy cập qua Unix socket trên Linux hoặc một endpoint được cấu hình.
- **containerd**: thành phần quản lý vòng đời container và các hoạt động liên quan đến image, snapshot, runtime.
- **OCI runtime (chẳng hạn runc)**: thực hiện việc tạo môi trường tiến trình container theo cấu hình, bao gồm namespaces, cgroups, filesystem và các thiết lập cô lập khác.
- **Docker CLI**: chương trình dòng lệnh mà người dùng gõ lệnh như docker build, docker pull hoặc docker run. CLI là client gửi yêu cầu đến Docker Engine thông qua API.

Kiến trúc ở mức khái quát:

~~~mermaid
flowchart LR
    U["Người dùng"] --> CLI["Docker CLI"]
    CLI --> API["Docker API"]
    API --> D["Docker daemon (dockerd)"]
    D --> C["containerd"]
    C --> R["OCI runtime (runc)"]
    R --> P["Tiến trình container"]
    D --> IMG["Image, network, volume"]
~~~

Các chi tiết đóng gói và ranh giới giữa thành phần có thể thay đổi theo phiên bản Docker. Sơ đồ trên thể hiện vai trò chính để người học hiểu luồng yêu cầu, không phải sơ đồ mọi lời gọi nội bộ.

Docker Engine không đồng nghĩa với một cửa sổ terminal hay riêng lệnh Docker CLI. CLI có thể được cài trên máy phát triển nhưng kết nối đến daemon ở máy khác. Khi chạy lệnh, cần biết client đang gửi yêu cầu đến endpoint nào.

## 2. Docker Engine chạy trực tiếp trên Linux

Trên máy Linux, Docker Engine có thể được cài như một dịch vụ hệ thống. Khi dịch vụ hoạt động, Docker daemon sử dụng kernel Linux của chính máy host để tạo và quản lý container Linux.

~~~mermaid
flowchart TB
    subgraph HOST["Máy Linux host"]
        CLI["Docker CLI"] --> D["Docker daemon"]
        D --> C["containerd và runc"]
        C --> CT["Các tiến trình container"]
        D --> K["Kernel Linux host"]
        CT --> K
    end
~~~

Trong mô hình này:

- Container Linux sử dụng kernel của máy Linux host.
- Namespaces tạo các góc nhìn cô lập về process, network, mount, user và các tài nguyên khác.
- Cgroups theo dõi và giới hạn mức sử dụng CPU, bộ nhớ cùng những tài nguyên được hỗ trợ.
- Network bridge, port publishing, volume và filesystem của container được quản lý trên môi trường Linux host.
- Không cần một máy ảo Linux riêng chỉ để chạy Linux containers.

Docker Engine phù hợp với máy chủ Linux, máy ảo Linux trên cloud, máy build và các môi trường triển khai cần chạy container trực tiếp trên kernel Linux. Đây cũng là mô hình thường gặp khi vận hành workload container trên các máy chủ Linux.

### Kiểm tra dịch vụ và phiên bản

Trên các hệ thống Linux sử dụng systemd, có thể kiểm tra dịch vụ bằng:

~~~bash
sudo systemctl status docker
~~~

Nếu Docker Engine đã được cài đặt và cần khởi động dịch vụ:

~~~bash
sudo systemctl enable --now docker
~~~

Tên gói, cách cài đặt và cấu hình dịch vụ có thể khác giữa các bản phân phối Linux. Hãy dùng hướng dẫn cài đặt phù hợp với bản phân phối và nguồn package mà tổ chức lựa chọn.

Kiểm tra client và server:

~~~bash
docker version
docker info
docker context ls
~~~

Lệnh **docker version** hiển thị thông tin client và server. Nếu phần server không xuất hiện hoặc báo lỗi kết nối, CLI chưa liên lạc thành công với daemon đang được chọn. **docker info** cho biết thông tin engine như hệ điều hành, kiến trúc, runtime, số container và cấu hình lưu trữ. **docker context ls** liệt kê các endpoint mà CLI có thể sử dụng.

Thử chạy một container kiểm tra:

~~~bash
docker run --rm hello-world
~~~

Lệnh yêu cầu engine lấy image nếu chưa có, tạo container, chạy chương trình kiểm tra rồi xóa container khi tiến trình kết thúc. Image có thể vẫn được giữ trong kho image cục bộ sau khi container bị xóa.

### Quyền truy cập Docker Engine trên Linux

Trên Linux, Docker CLI thường kết nối đến Unix socket của daemon. Tùy cách cài đặt, người dùng có thể cần quyền quản trị để truy cập socket:

~~~bash
sudo docker info
~~~

Một số hướng dẫn cho phép thêm người dùng vào nhóm **docker** để chạy lệnh không cần sudo. Cần hiểu rằng quyền truy cập socket Docker hoặc nhóm docker thường tương đương quyền quản trị rất cao trên host: người có quyền điều khiển daemon có thể tạo container mount filesystem host và thực hiện thao tác với quyền mạnh. Chỉ cấp quyền này cho tài khoản đáng tin cậy và theo chính sách của tổ chức.

## 3. Docker Desktop là gì?

**Docker Desktop** là ứng dụng dành cho máy phát triển, cung cấp một môi trường Docker tích hợp. Docker Desktop bao gồm hoặc quản lý các thành phần như Docker Engine, Docker CLI, Docker Compose, Buildx, giao diện đồ họa và những tính năng tích hợp khác. Một số tính năng như Kubernetes có thể được bật tùy nhu cầu và phiên bản.

Docker Desktop giúp người dùng quản lý engine, xem container và image, cấu hình tài nguyên, điều chỉnh tích hợp hệ điều hành và theo dõi trạng thái từ một ứng dụng. Người dùng vẫn có thể thao tác bằng terminal như với Docker Engine thông thường.

Điểm khác biệt kiến trúc là Docker Desktop trên macOS và Windows thường tạo một môi trường Linux ảo để chạy Linux containers:

- Trên macOS, Docker Desktop quản lý một Linux VM nhẹ. macOS không cung cấp Linux kernel để chạy Linux containers trực tiếp.
- Trên Windows, Docker Desktop thường dùng WSL 2 làm backend Linux mặc định trên cấu hình được hỗ trợ; một số cấu hình có thể dùng Hyper-V. Linux containers chạy trong môi trường Linux ảo đó.
- Trên Linux, Docker Desktop cũng tạo một môi trường VM riêng để chạy engine của Desktop. Người dùng có thể đồng thời có một Docker Engine cài trực tiếp trên host, vì vậy cần chú ý Docker context đang được chọn.

~~~mermaid
flowchart TB
    subgraph MACWIN["Máy phát triển macOS hoặc Windows"]
        APP["Ứng dụng và terminal trên host"]
        DESK["Docker Desktop"]
        VM["Linux VM / WSL 2 backend"]
        ENG["Docker Engine"]
        CT["Linux containers"]
        APP --> DESK
        DESK --> VM
        VM --> ENG
        ENG --> CT
    end
    CT --> LK["Linux kernel trong VM"]
~~~

Docker Desktop kết nối môi trường ảo với host qua các cơ chế tích hợp: chuyển tiếp cổng, chia sẻ thư mục, đồng bộ filesystem và kết nối CLI. Người dùng có thể thao tác từ terminal trên host trong khi Docker Engine thực tế đang chạy bên trong VM.

### Docker Desktop trên Windows và macOS

Trên Windows, backend WSL 2 cho phép Docker Desktop sử dụng một môi trường Linux tích hợp với các bản phân phối WSL. Mã nguồn đặt trong filesystem Linux của WSL thường cho hiệu năng thao tác tệp tốt hơn khi làm việc với Linux containers so với một số đường dẫn được chia sẻ từ filesystem Windows. Hiệu năng thực tế phụ thuộc backend, phiên bản và cách dự án truy cập tệp.

Docker Desktop có thể tích hợp Docker CLI với terminal Windows, PowerShell, Windows Terminal hoặc shell trong WSL. Việc bật tích hợp cho một bản phân phối WSL cho phép lệnh Docker trong môi trường đó gửi yêu cầu đến engine do Desktop quản lý.

Trên macOS, Docker Desktop cũng cung cấp CLI và môi trường Linux ảo. Các thư mục trên macOS cần được chia sẻ hoặc cấp quyền truy cập để container có thể bind mount. Việc chia sẻ filesystem qua ranh giới host và VM có thể tạo chi phí I/O; với workload nhiều thao tác tệp, nên xem xét cơ chế đồng bộ và volume phù hợp.

Trên Windows, Docker Desktop còn hỗ trợ Windows containers trong các cấu hình Windows tương thích. Windows containers sử dụng môi trường kernel Windows và có yêu cầu tương thích riêng về phiên bản hệ điều hành. Đây là chế độ khác với Linux containers trong WSL 2 hoặc Linux VM; không nên trộn lẫn hai mô hình khi phân tích hành vi runtime.

## 4. So sánh hai môi trường

| Tiêu chí | Docker Engine trực tiếp trên Linux | Docker Desktop |
|---|---|---|
| Mục đích thường gặp | Máy chủ, CI runner, máy Linux và môi trường triển khai | Máy phát triển cá nhân, tích hợp GUI và công cụ |
| Vị trí engine Linux | Chạy trên host Linux | Chạy trong VM Linux do Desktop quản lý |
| Kernel cho Linux containers | Kernel Linux của host | Kernel Linux trong VM |
| Thành phần quản lý | Docker daemon và các thành phần runtime trên Linux | Desktop quản lý engine, VM/backend và tích hợp host |
| Giao diện | CLI, API và công cụ quản trị bổ sung | CLI, API và giao diện đồ họa |
| Cấu hình tài nguyên | Host Linux, cgroups và cấu hình engine | Giới hạn tài nguyên của VM/Desktop và giới hạn container bên trong VM |
| Filesystem bind mount | Đường dẫn trên host Linux | Đường dẫn host được chia sẻ hoặc đồng bộ vào VM |
| Network | Network container gắn với stack mạng Linux host | Network container nằm trong môi trường VM và được Desktop tích hợp với host |
| Vận hành máy chủ | Phù hợp cho triển khai trực tiếp trên Linux | Chủ yếu hướng đến trải nghiệm phát triển trên máy cá nhân |
| Quản lý vòng đời | Quản trị dịch vụ daemon và host | Quản trị ứng dụng Desktop cùng backend của nó |

Hai môi trường có thể sử dụng cùng lệnh Docker và cùng định dạng image. Tuy nhiên, cùng một lệnh không có nghĩa container đang chạy trên cùng kernel, cùng filesystem hoặc cùng network namespace. Cần kiểm tra engine đích khi so sánh kết quả giữa máy phát triển và máy chủ.

## 5. Docker context: xác định CLI đang điều khiển engine nào

**Docker context** lưu cấu hình kết nối đến một Docker endpoint. Context giúp một Docker CLI điều khiển nhiều engine khác nhau, chẳng hạn engine cục bộ trên Linux, engine do Docker Desktop quản lý hoặc một daemon từ xa.

Các lệnh hữu ích:

~~~bash
docker context ls
docker context show
docker context inspect
docker info
~~~

Trong danh sách context, dấu sao thường đánh dấu context hiện đang được chọn. Tên context Desktop thường là **desktop-linux** ở các cấu hình phổ biến, nhưng người học cần xem danh sách thực tế trên máy của mình thay vì giả định tên đó luôn tồn tại.

Chọn một context có trong danh sách:

~~~bash
docker context use desktop-linux
~~~

Trên một máy Linux đang dùng Docker Engine mặc định, context thường là **default**:

~~~bash
docker context use default
~~~

Chỉ chạy lệnh chuyển context sau khi đã xác nhận context tương ứng tồn tại và đúng endpoint cần thao tác. Chuyển context thay đổi đích nhận yêu cầu của CLI; nó không tự dừng engine còn lại và cũng không chuyển container từ engine này sang engine kia.

Một số biến môi trường hoặc tùy chọn dòng lệnh có thể ghi đè endpoint được chọn. Nếu kết quả không như mong đợi, hãy kiểm tra context hiện tại, cấu hình endpoint và biến môi trường liên quan trước khi xóa hoặc tạo lại container.

### Ví dụ: xác định nơi container đang chạy

~~~bash
docker context show
docker info
docker ps
~~~

Hãy đối chiếu context, thông tin server và danh sách container. Trên Docker Desktop, phần thông tin server phản ánh môi trường engine bên trong VM; lệnh hệ điều hành chạy trực tiếp trên terminal host có thể cho kết quả khác với thông tin kernel mà Docker Engine báo cáo.

Ví dụ, **uname -a** chạy trong terminal Linux host cho biết kernel host. Nó không nhất thiết mô tả kernel mà một Docker Desktop engine trong VM đang sử dụng. Khi cần kiểm tra môi trường container, hãy xem thông tin server từ Docker Engine và hệ thống bên trong container.

## 6. Khác biệt về filesystem và lưu trữ

Docker Engine trực tiếp trên Linux làm việc với filesystem của Linux host. Bind mount dùng đường dẫn trên host Linux, còn named volume được Docker quản lý trong vùng lưu trữ của engine.

Với Docker Desktop, Linux Engine chạy trong VM. Do đó, cần phân biệt:

- Filesystem của máy host, ví dụ ổ đĩa Windows hoặc filesystem macOS.
- Filesystem của môi trường Linux VM.
- Filesystem riêng của container, được tạo từ image và lớp ghi.
- Named volume do engine quản lý.
- Bind mount hoặc thư mục được Desktop chia sẻ từ host vào VM.

Khi sử dụng bind mount, Docker CLI gửi đường dẫn nguồn đến engine. Engine phải truy cập được đường dẫn đó. Docker Desktop thực hiện thêm bước chia sẻ hoặc đồng bộ thư mục host vào VM; nếu thư mục chưa được phép chia sẻ hoặc đường dẫn không hợp lệ, container có thể không khởi động như mong đợi.

Ví dụ:

~~~bash
docker run --rm -it -v "$PWD:/workspace" -w /workspace alpine sh
~~~

Lệnh trên minh họa bind mount thư mục hiện tại vào **/workspace**. Cách viết biến thư mục hiện tại phụ thuộc shell. Trên PowerShell, **$PWD** cũng có thể được dùng làm đường dẫn nguồn; trên Linux/macOS shell thường dùng **$PWD**. Với Docker Desktop, cần bảo đảm thư mục nguồn được chia sẻ và engine truy cập được.

Named volume do Docker quản lý giúp dữ liệu có vòng đời độc lập với container:

~~~bash
docker volume create app-data
docker run -d --name app -v app-data:/var/lib/app-data nginx:alpine
docker volume inspect app-data
~~~

Volume được quản lý bởi engine đang được context chọn. Nếu chuyển từ Docker Engine Linux sang Docker Desktop, volume cùng tên ở hai engine là hai tài nguyên riêng; việc chuyển context không chuyển dữ liệu volume giữa chúng.

Vì vậy, khi di chuyển dự án giữa máy Linux và Docker Desktop, cần xác định rõ dữ liệu nào nằm trong bind mount, dữ liệu nào nằm trong named volume và dữ liệu nào nằm trong image. Hãy sao lưu hoặc chuyển dữ liệu theo quy trình phù hợp trước khi đổi engine hoặc xóa môi trường Desktop.

## 7. Khác biệt về network và cổng

Trên Docker Engine trực tiếp trên Linux, container thường tham gia các network do engine quản lý trên host. Với network bridge mặc định, Docker cấu hình địa chỉ và quy tắc chuyển tiếp để container giao tiếp và có thể publish cổng ra host.

Trên Docker Desktop, network của Linux containers nằm trong môi trường Linux VM. Docker Desktop tích hợp network này với host để người dùng có thể truy cập dịch vụ đã publish qua địa chỉ host, thường là **localhost**.

Ví dụ:

~~~bash
docker run -d --name web -p 8080:80 nginx:alpine
~~~

Trong cả hai môi trường, cổng 8080 trên endpoint host được ánh xạ đến cổng 80 trong container theo cấu hình publish port. Với Docker Desktop, cơ chế chuyển tiếp đi qua lớp tích hợp giữa host và VM; container không nhất thiết có địa chỉ IP trực tiếp có thể truy cập từ mọi interface của host.

Kiểm tra ánh xạ cổng và network:

~~~bash
docker port web
docker inspect web
docker network ls
docker network inspect bridge
~~~

Nếu ứng dụng chạy được bên trong container nhưng không truy cập được từ host, hãy kiểm tra lần lượt:

1. Tiến trình trong container có lắng nghe đúng cổng và địa chỉ hay không.
2. Container có được publish đúng cổng bằng tùy chọn **-p** hay không.
3. Context có trỏ đến engine mà bạn nghĩ đang sử dụng hay không.
4. Firewall và chính sách mạng của host có cho phép kết nối hay không.
5. Với Docker Desktop, cấu hình backend và lớp chuyển tiếp cổng có hoạt động hay không.

Không nên giả định địa chỉ IP của container trên Linux Engine và Docker Desktop sẽ giống nhau hoặc có thể truy cập theo cùng một cách từ máy host.

## 8. Khác biệt về tài nguyên và hiệu năng

Docker Engine trực tiếp trên Linux áp dụng cgroups trên host để theo dõi và giới hạn tài nguyên container. Tổng tài nguyên mà các container sử dụng chịu giới hạn bởi phần tài nguyên thực tế và cấu hình của host.

Docker Desktop có thêm một lớp giới hạn ở VM/backend. Các container Linux chia sẻ tài nguyên được cấp cho môi trường Linux VM. Do đó:

- Giới hạn CPU và bộ nhớ của VM đặt trần tài nguyên mà toàn bộ Linux Engine có thể sử dụng.
- Giới hạn CPU hoặc bộ nhớ trên từng container tiếp tục được áp dụng bên trong engine.
- Dung lượng đĩa ảo của Desktop có thể khác với dung lượng trống của ổ đĩa host.
- I/O qua thư mục chia sẻ giữa host và VM có thể chậm hơn truy cập filesystem nằm trực tiếp trong VM.

Ví dụ, chạy container với giới hạn:

~~~bash
docker run -d --name limited-web --cpus=1.5 --memory=512m nginx:alpine
~~~

Lệnh này đặt giới hạn cho container theo khả năng hỗ trợ của engine. Trong Docker Desktop, container vẫn chịu giới hạn tổng thể do VM hoặc backend được cấp. Nếu VM chỉ được cấp ít CPU hoặc bộ nhớ, container không thể sử dụng nhiều hơn phần tài nguyên engine có sẵn.

Khi đánh giá hiệu năng, cần đo trên đúng môi trường đích và cùng kiểu dữ liệu. Một dự án có nhiều file nhỏ có thể cho kết quả khác nhau giữa bind mount từ host vào Desktop VM và filesystem Linux trực tiếp. Không nên lấy một phép đo từ Docker Desktop làm đại diện tuyệt đối cho máy chủ Linux production.

## 9. Bảo mật và vận hành

Docker Engine trực tiếp trên Linux có quyền tương tác mạnh với kernel và filesystem host. Người quản trị cần:

- Cập nhật kernel, Docker Engine và các thành phần runtime.
- Hạn chế quyền truy cập Docker socket và nhóm docker.
- Chạy ứng dụng bằng user không đặc quyền khi có thể.
- Giới hạn capabilities, quyền mount và tài nguyên theo nhu cầu.
- Kiểm tra image nền, dependency, secret và nguồn image.
- Giám sát log, trạng thái, network và tài nguyên trên host.

Docker Desktop bổ sung ranh giới VM cho Linux containers trên macOS và Windows. Ranh giới này có thể giảm mức độ tiếp xúc trực tiếp giữa tiến trình Linux container và kernel host, nhưng không thay thế các biện pháp bảo mật container. Người dùng vẫn phải bảo vệ image, secret, volume, endpoint, tài khoản Desktop và các thư mục được chia sẻ.

Đặc biệt, quyền điều khiển Docker Desktop cho phép thao tác với môi trường container và các tài nguyên được chia sẻ. Chỉ chia sẻ những thư mục cần thiết, tránh mount toàn bộ ổ đĩa host nếu không có lý do rõ ràng, và không đưa thông tin xác thực vào image hoặc file cấu hình được commit vào repository.

Trong môi trường làm việc nhóm, cần thống nhất:

- Phiên bản Docker Engine hoặc Docker Desktop được hỗ trợ.
- Backend được sử dụng trên Windows/macOS.
- Quy tắc đặt context và cách xác minh engine đích.
- Cách quản lý volume, bind mount và dữ liệu phát triển.
- Cách cấp quyền truy cập registry và Docker socket.
- Giới hạn tài nguyên phù hợp cho máy phát triển và máy CI.

## 10. Chọn môi trường nào?

**Docker Engine trực tiếp trên Linux** phù hợp khi:

- Máy chủ hoặc CI runner chạy Linux và cần sử dụng kernel host.
- Cần kiểm soát trực tiếp dịch vụ daemon, filesystem, network và tài nguyên host.
- Môi trường triển khai production dựa trên Linux.
- Muốn tránh thêm lớp VM dành riêng cho Docker Desktop.

**Docker Desktop** phù hợp khi:

- Nhà phát triển sử dụng macOS hoặc Windows nhưng cần build và chạy Linux containers.
- Cần giao diện quản lý container, image, volume và cấu hình tài nguyên.
- Muốn tích hợp Docker với WSL 2, terminal và công cụ phát triển trên máy cá nhân.
- Cần môi trường phát triển nhất quán mà không phải tự cài và vận hành Linux VM.

Trên máy Linux cá nhân, có thể dùng Docker Engine trực tiếp hoặc Docker Desktop tùy yêu cầu. Nếu cài cả hai, hãy xác minh context trước khi chạy lệnh để tránh thao tác nhầm engine hoặc nhầm kho volume.

Khi ứng dụng được phát triển trên Docker Desktop nhưng triển khai trên Linux Engine, nên:

1. Build image từ cùng Dockerfile và cùng build context đã được kiểm soát.
2. Dùng tag có thể truy vết và ghi nhận digest của image.
3. Đưa image qua registry thay vì dựa vào image chỉ tồn tại trên máy cá nhân.
4. Cấu hình biến môi trường, secret, network và volume riêng cho môi trường triển khai.
5. Kiểm thử trên môi trường Linux tương đồng với production trước khi phát hành.

Docker image giúp đóng gói artifact nhất quán, nhưng không tự làm cho mọi khác biệt giữa host biến mất. Kiến trúc CPU, kernel, quyền filesystem, network, volume và cấu hình runtime vẫn có thể ảnh hưởng đến hành vi ứng dụng.

## 11. Thực hành: kiểm tra Docker context và chạy thử

Mục tiêu thực hành là xác định engine đang được sử dụng, chạy cùng một image trên engine đó và quan sát khác biệt về môi trường.

### Bước 1: Xem các context hiện có

~~~bash
docker context ls
docker context show
docker version
docker info
~~~

Ghi lại tên context hiện tại, endpoint và thông tin server. Nếu dùng Docker Desktop, khởi động ứng dụng và xác nhận backend đã sẵn sàng trước khi chạy lệnh.

### Bước 2: Chạy container kiểm tra

~~~bash
docker run -d --name engine-check -p 8080:80 nginx:alpine
docker ps
docker port engine-check
~~~

Mở **http://localhost:8080** từ host để kiểm tra dịch vụ. Quan sát image được pull, container được tạo và ánh xạ cổng được cấu hình trên engine hiện tại.

### Bước 3: Kiểm tra thông tin engine và container

~~~bash
docker info
docker inspect engine-check
docker logs engine-check
~~~

Đối chiếu hệ điều hành server, runtime, network và mount. Trên Docker Desktop, thông tin server có thể phản ánh Linux VM, trong khi terminal host đang chạy macOS hoặc Windows.

### Bước 4: Nếu có nhiều engine, chuyển context có chủ đích

Liệt kê context và chọn đúng context có sẵn:

~~~bash
docker context ls
docker context use desktop-linux
docker context show
docker info
~~~

Ví dụ trên chỉ áp dụng khi danh sách thực tế có context **desktop-linux** và đó là engine cần kiểm tra. Nếu cần quay lại Docker Engine Linux mặc định, chọn context **default** nếu nó được cấu hình cho daemon đó.

Sau khi đổi context, chạy **docker ps** để xem danh sách container của engine mới. Danh sách container có thể khác vì mỗi engine quản lý tài nguyên riêng.

### Bước 5: Dọn dẹp container thử nghiệm

Quay lại context đã tạo container **engine-check**, sau đó:

~~~bash
docker stop engine-check
docker rm engine-check
~~~

Nếu chuyển context trước khi dọn dẹp, hãy chọn lại engine chứa container. Lệnh stop hoặc rm gửi đến engine đang được chọn; nó không tự tìm container ở các engine khác.

## 12. Những nhầm lẫn thường gặp

**“Docker Desktop chỉ là giao diện cho Docker Engine trên host.”** Trên macOS và Windows, Linux Engine thường chạy trong VM do Desktop quản lý. Desktop cung cấp cả backend và lớp tích hợp với host.

**“Docker Engine trên Linux cũng luôn chạy trong VM.”** Docker Engine cài trực tiếp trên Linux có thể sử dụng kernel host mà không cần VM riêng. Một máy Linux vẫn có thể chạy Docker Desktop, nhưng đó là một môi trường Desktop riêng.

**“Lệnh docker luôn điều khiển Docker trên máy đang mở terminal.”** CLI điều khiển endpoint được chọn qua context hoặc cấu hình kết nối tương ứng. Endpoint có thể nằm trong VM hoặc trên một máy từ xa.

**“Container và volume tự chuyển khi đổi context.”** Context chỉ thay đổi engine nhận yêu cầu. Image, container, network và volume do từng engine quản lý là các tài nguyên độc lập.

**“Docker Desktop có tài nguyên bằng toàn bộ máy host.”** Linux Engine trong Desktop chịu giới hạn tài nguyên được cấp cho VM/backend, sau đó từng container còn có thể bị giới hạn riêng.

**“Bind mount hoạt động giống hệt trên mọi hệ điều hành.”** Docker Desktop cần chia sẻ hoặc đồng bộ đường dẫn host vào VM. Đường dẫn, quyền truy cập và hiệu năng I/O có thể khác Linux Engine trực tiếp.

**“VM của Docker Desktop thay thế bảo mật container.”** VM tạo thêm một ranh giới môi trường, nhưng vẫn cần quản lý image, secret, quyền, volume, network và cấu hình runtime an toàn.

## 13. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Một nhà phát triển dùng macOS chạy lệnh **docker run** để khởi động Linux container. Kernel Linux nào phục vụ container và Docker Engine đang chạy ở đâu?
2. Một máy Linux cài Docker Engine trực tiếp. Vì sao Linux container trên máy này không cần một Linux VM riêng?
3. Trên Windows, Docker Desktop đang dùng WSL 2. Lệnh **docker info** cho biết server chạy Linux. Điều đó có mâu thuẫn với việc terminal đang chạy trong Windows không? Giải thích.
4. Máy Linux có cả Docker Engine cài trực tiếp và Docker Desktop. Vì sao cùng tên image hoặc volume có thể dẫn đến tài nguyên khác nhau khi đổi context?
5. Container chạy tốt trong Docker Desktop nhưng bind mount trên máy Linux production bị lỗi quyền. Hãy nêu các yếu tố cần kiểm tra ở đường dẫn, user và quyền filesystem.
6. Vì sao giới hạn bộ nhớ của một container trên Docker Desktop có thể thấp hơn dung lượng bộ nhớ vật lý còn trống trên máy host?
7. Một nhóm muốn dùng Docker Desktop để phát triển và Docker Engine Linux để triển khai. Hãy mô tả cách build, push, pull, kiểm tra digest và cấu hình volume để triển khai nhất quán.

## 14. Ghi nhớ

- Docker Engine là nền tảng phía máy chủ quản lý image, container, network và volume. Docker CLI gửi yêu cầu đến engine thông qua Docker API.
- Docker Engine chạy trực tiếp trên Linux có thể dùng kernel Linux host; namespaces và cgroups hỗ trợ cô lập tiến trình và giới hạn tài nguyên.
- Docker Desktop là môi trường tích hợp cho máy phát triển. Trên macOS và Windows, Linux containers thường chạy trong Linux VM hoặc backend WSL 2; Desktop kết nối môi trường đó với host.
- Docker context xác định endpoint mà CLI điều khiển. Chuyển context không di chuyển container, image hay volume giữa các engine.
- Filesystem, network và tài nguyên của Docker Desktop chịu ảnh hưởng bởi ranh giới VM và cơ chế tích hợp host. Cần kiểm tra các yếu tố này khi ứng dụng chạy khác nhau giữa máy phát triển và máy chủ.
- Dù dùng môi trường nào, vẫn cần kiểm soát quyền truy cập daemon, image, secret, network, volume và giới hạn tài nguyên.
