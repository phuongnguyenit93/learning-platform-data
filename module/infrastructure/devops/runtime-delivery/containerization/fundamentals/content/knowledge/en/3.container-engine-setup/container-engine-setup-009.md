# Lựa chọn môi trường rootful hoặc rootless cho thực hành

## Bối cảnh và mục tiêu

Khi chuẩn bị máy để học và thực hành container, một quyết định quan trọng là chạy container engine theo chế độ **rootful** hay **rootless**. Hai chế độ khác nhau ở quyền của tiến trình quản lý container trên máy chủ. Sự khác biệt này ảnh hưởng trực tiếp đến mức độ cô lập, quyền truy cập filesystem, network, thiết bị, khả năng áp dụng giới hạn tài nguyên và cách người học xử lý sự cố.

Ở chế độ rootful, engine hoặc runtime được khởi chạy với quyền quản trị của máy chủ, thường là tài khoản root. Ở chế độ rootless, người dùng thông thường khởi chạy và quản lý engine/container trong phạm vi quyền của chính tài khoản đó. Rootless sử dụng user namespace cùng các cơ chế kernel và công cụ hỗ trợ để ánh xạ danh tính bên trong container sang các UID/GID không đặc quyền trên máy chủ.

Bài học thuộc chương **Chuẩn bị môi trường và thao tác với container engine** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích rootful và rootless dựa trên quyền của engine/runtime trên host.
- Mô tả cách user namespace ánh xạ UID/GID trong môi trường rootless.
- So sánh lợi ích bảo mật, khả năng tương thích và giới hạn vận hành của hai chế độ.
- Kiểm tra engine hiện tại đang chạy rootful hay rootless.
- Chọn chế độ phù hợp cho bài thực hành, máy phát triển và môi trường thử nghiệm.
- Nhận biết các vấn đề thường gặp về port, volume, ownership, network và cgroups.

## Rootful và rootless là gì?

### Rootful

**Rootful** là chế độ trong đó tiến trình quản lý container có quyền root trên máy chủ. Ví dụ thường gặp là Docker Engine chạy daemon dockerd với quyền root hoặc người dùng gọi Podman bằng sudo.

Trong mô hình Docker Engine rootful, Docker CLI thường gửi yêu cầu đến daemon qua Unix socket. Người có quyền truy cập socket Docker có thể yêu cầu daemon mount filesystem của host, tạo container với nhiều quyền hoặc điều khiển các tài nguyên hệ thống. Vì daemon có quyền root, quyền truy cập socket Docker thường tương đương quyền quản trị máy.

Rootful không có nghĩa mọi tiến trình bên trong container mặc định có toàn bộ quyền root trên host. Runtime vẫn áp dụng namespace, capabilities, seccomp, cgroups và các thiết lập bảo mật. Tuy nhiên, container rootful thường có ánh xạ UID trực tiếp hơn; nếu cấu hình quyền quá rộng hoặc khai thác được lỗ hổng runtime/kernel, hậu quả có thể ảnh hưởng đến host nghiêm trọng hơn.

### Rootless

**Rootless** là chế độ người dùng thông thường khởi chạy và quản lý engine/container mà không cần daemon quản lý chạy với quyền root trên host. Docker Rootless Mode chạy cả daemon và container trong user namespace của người dùng. Podman hỗ trợ chạy container rootless trực tiếp dưới tài khoản người dùng; Podman không cần daemon thường trực trong cách dùng cục bộ phổ biến.

Rootless dựa vào **user namespace** của Linux để ánh xạ danh tính. Bên trong container, tiến trình có thể mang UID 0 và nhìn thấy mình là root, nhưng UID đó được ánh xạ sang một UID không đặc quyền trên host. Do vậy, quyền root trong container rootless không tự động trở thành quyền root trên máy chủ.

Ví dụ, một user namespace có thể ánh xạ UID 0 bên trong container thành UID của người dùng host, còn các UID/GID khác được ánh xạ vào một dải subordinate UID/GID được cấp cho tài khoản đó. Cách ánh xạ cụ thể phụ thuộc cấu hình và công cụ.

Điều cần nhớ là rootless giảm quyền tối đa mà engine/container có thể sử dụng trên host. Nó không thay thế mọi lớp bảo mật khác và không loại bỏ lỗ hổng trong kernel, runtime, ứng dụng hoặc image.

## User namespace và ánh xạ UID/GID

User namespace cho phép một tiến trình có góc nhìn riêng về user ID và group ID. Một tiến trình có thể có quyền quản trị bên trong namespace nhưng chỉ có danh tính không đặc quyền trong namespace cha.

Trong nhiều cấu hình rootless trên Linux:

- Người dùng host có UID/GID thực, ví dụ UID 1000.
- File cấu hình subordinate ID, thường là /etc/subuid và /etc/subgid, cấp một dải UID/GID bổ sung cho người dùng.
- Công cụ như newuidmap và newgidmap hỗ trợ thiết lập ánh xạ nhiều ID.
- Runtime tạo user namespace và ánh xạ UID/GID của container vào các ID được cấp trên host.

Ví dụ minh họa:

    Host
    UID 1000: người dùng dev
    UID 100000-165535: dải subordinate được cấp cho dev
                 |
                 | user namespace mapping
                 v
    Container
    UID 0: root bên trong container
    UID 1, 2, ...: các user khác bên trong container

Sơ đồ chỉ mang tính minh họa; dải ID thực tế do hệ thống cấu hình. Không nên tự ý gán một dải đã được cấp cho người dùng hoặc dịch vụ khác.

Ánh xạ này ảnh hưởng đến quyền sở hữu file. Một file được tạo bởi UID 0 bên trong container rootless có thể xuất hiện trên host với UID của người dùng hoặc một UID subordinate tùy cách ánh xạ. Khi bind mount thư mục từ host, ứng dụng có thể gặp lỗi permission nếu UID/GID bên trong container không tương thích với quyền của thư mục đó.

Một số công cụ hỗ trợ tùy chọn ánh xạ user namespace hoặc giữ UID của người gọi, nhưng cần chọn theo yêu cầu của bài thực hành. Không nên khắc phục lỗi ownership bằng cách cấp quyền ghi rộng cho toàn bộ filesystem.

### Rootless khác với userns-remap

Docker có thể chạy daemon rootful nhưng bật tính năng user namespace remapping. Khi đó, daemon vẫn chạy với quyền root trên host, nhưng UID/GID của tiến trình trong container được ánh xạ sang các ID không đặc quyền.

Hai cơ chế có mục tiêu gần nhau ở lớp ánh xạ danh tính nhưng khác nhau về quyền của daemon:

| Cơ chế | Quyền của daemon/engine trên host | Ánh xạ user trong container |
|---|---|---|
| Docker rootful mặc định | Root | Thường ánh xạ trực tiếp, trừ khi bật userns-remap |
| Docker rootful + userns-remap | Root | UID/GID container được ánh xạ sang dải ID không đặc quyền |
| Docker Rootless Mode | Người dùng thông thường | Dùng user namespace để ánh xạ UID/GID |
| Podman rootless | Người dùng thông thường | Dùng user namespace và subordinate ID khi cần |

Vì vậy, chỉ nhìn thấy container có user namespace chưa đủ kết luận engine đang chạy rootless. Cần kiểm tra quyền của tiến trình engine và chế độ mà công cụ báo cáo.

## So sánh rootful và rootless

| Tiêu chí | Rootful | Rootless |
|---|---|---|
| Quyền engine trên host | Thường là root hoặc được cấp quyền quản trị | Người dùng thông thường |
| Phạm vi tác động khi engine bị chiếm quyền | Có thể ảnh hưởng toàn máy chủ | Bị giới hạn hơn trong phạm vi quyền người dùng, nhưng vẫn có rủi ro kernel |
| Quyền truy cập thiết bị và tài nguyên host | Linh hoạt hơn, có thể cấp quyền quản trị | Bị giới hạn bởi quyền user và cơ chế ánh xạ |
| Port thấp hơn 1024 | Có thể bind theo quyền hệ thống thông thường | Thường cần cấu hình hỗ trợ đặc biệt hoặc dùng port cao |
| Network | Có thể dùng các cơ chế bridge và host networking với quyền hệ thống | Thường dùng user-mode networking như pasta hoặc slirp4netns tùy công cụ/cấu hình |
| Volume và file ownership | Dễ dùng các quyền host nếu engine chạy root; vẫn cần cấu hình đúng | Dễ gặp vấn đề UID/GID mapping và quyền bind mount |
| Cgroups | Có thể quản lý rộng hơn nếu host cho phép | Phụ thuộc cgroup v2, systemd và quyền delegation của user |
| Thiết bị và thao tác kernel đặc quyền | Phù hợp hơn khi bài học cần quyền host | Nhiều thao tác bị giới hạn hoặc không hỗ trợ |
| Yêu cầu thiết lập | Cần quyền quản trị để cài đặt/cấu hình engine | Cần user namespace và các điều kiện hỗ trợ của hệ thống |
| Môi trường phù hợp | Lab quản trị host, networking, storage hoặc thiết bị | Học tập hằng ngày, phát triển ứng dụng và chạy workload ít cần quyền host |

Rootless thường là lựa chọn phù hợp để bắt đầu thực hành container trên máy Linux cá nhân vì giới hạn quyền của engine theo tài khoản người dùng. Rootful vẫn cần thiết cho một số bài học về quản trị host hoặc tính năng cần quyền đặc biệt. Khi sử dụng rootful, nên làm việc trong máy ảo hoặc máy lab có thể khôi phục.

## Điều kiện để chạy rootless

Khả năng chạy rootless phụ thuộc hệ điều hành, kernel, bản phân phối và phiên bản engine. Trên Linux, các điều kiện thường gặp gồm:

1. **User namespace được kernel và hệ thống cho phép.** Một số máy chủ hoặc môi trường CI giới hạn unprivileged user namespace vì chính sách bảo mật.
2. **Subordinate UID/GID.** Tài khoản cần dải ID trong /etc/subuid và /etc/subgid nếu cấu hình runtime cần nhiều ID để ánh xạ user bên trong container.
3. **Công cụ ánh xạ ID.** Một số cấu hình cần newuidmap và newgidmap.
4. **Cgroup delegation.** Muốn quản lý giới hạn tài nguyên từ rootless container, host thường cần cgroup v2 và cấu hình delegation phù hợp cho user session.
5. **Network helper.** Podman có thể dùng pasta hoặc slirp4netns cho network rootless, tùy phiên bản và cấu hình. Docker Rootless Mode cũng dùng cơ chế user-mode networking.
6. **Storage driver phù hợp.** Overlay filesystem có thể được hỗ trợ trực tiếp tùy kernel; trong một số môi trường cần fuse-overlayfs hoặc driver phù hợp khác.
7. **Phiên đăng nhập và dịch vụ user.** Một số tính năng chạy nền sau khi logout phụ thuộc systemd user service và linger.

Không phải mọi hệ thống đều cần cùng một tập gói hoặc cấu hình. Hãy xem tài liệu của bản phân phối và phiên bản Docker/Podman đang cài trước khi thay đổi cấu hình host. Nếu user namespace bị tắt bởi chính sách của tổ chức, cần nhờ quản trị viên đánh giá thay vì tự ý bật trên máy dùng chung.

### Kiểm tra điều kiện cơ bản trên Linux

Các lệnh sau giúp quan sát tài khoản và một số cấu hình:

    # UID và GID hiện tại
    id

    # Kiểm tra dải subordinate ID của người dùng hiện tại
    grep "^$(id -un):" /etc/subuid
    grep "^$(id -un):" /etc/subgid

    # Kiểm tra kernel và cgroup
    uname -r
    stat -fc %T /sys/fs/cgroup

Nếu file /etc/subuid hoặc /etc/subgid không có dải cho tài khoản, điều đó có thể ảnh hưởng đến cấu hình rootless cần subordinate ID. Không tự thêm hoặc sửa dải trên máy dùng chung khi chưa được quản trị viên cấp phép.

## Lựa chọn rootless với Podman

Podman hỗ trợ rootless theo tài khoản người dùng. Khi người dùng chạy lệnh podman mà không dùng sudo, Podman thường thao tác với kho image và container riêng của người dùng.

Kiểm tra chế độ:

    # Xem thông tin rootless
    podman info --format '{{.Host.Security.Rootless}}'

    # Xem thông tin tổng quát
    podman info

Kết quả định dạng có thể là true hoặc false tùy phiên bản và cấu hình. Nếu chạy lệnh bằng sudo, Podman sẽ sử dụng ngữ cảnh rootful và kho lưu trữ của root.

Thử chạy một container đơn giản:

    # Chạy lệnh id bên trong container rồi xóa container
    podman run --rm docker.io/library/alpine:3.20 id

Có thể thấy UID bên trong container là 0 nếu image chạy mặc định bằng root. Trong chế độ rootless, UID này được ánh xạ trong user namespace; nó không có nghĩa tiến trình đang là root của host.

Thử chạy một web server và ánh xạ cổng cao:

    podman run -d --name web-lab -p 8080:80 docker.io/library/nginx:alpine

    # Kiểm tra container và ánh xạ cổng
    podman ps
    podman port web-lab

    # Dừng và xóa container sau khi thực hành
    podman rm -f web-lab

Cổng 8080 trên host được chuyển đến cổng 80 bên trong container. Dùng cổng cao giúp tránh yêu cầu bind port đặc quyền thường gặp ở cổng dưới 1024 trong rootless networking.

### Thực hành bind mount và quyền file

Tạo một thư mục trong workspace của người dùng rồi mount vào container:

    mkdir -p site
    printf 'Hello from a rootless container\n' > site/index.html

    podman run -d --name web-lab -p 8080:80 \
      -v "$PWD/site:/usr/share/nginx/html:ro" \
      docker.io/library/nginx:alpine

Ứng dụng web chỉ đọc nội dung từ thư mục site. Nếu container không đọc được file, hãy kiểm tra quyền của thư mục trên host, UID/GID mà tiến trình trong container sử dụng và cơ chế ánh xạ user namespace.

Trên host Linux bật SELinux, Podman có thể cần gắn nhãn volume phù hợp. Tùy trường hợp, tùy chọn :Z tạo nhãn riêng cho container, còn :z dùng nhãn chia sẻ. Chỉ áp dụng cho thư mục dữ liệu của lab; không gắn nhãn lại các thư mục hệ thống hoặc dữ liệu không thuộc phạm vi thực hành.

Kết thúc bằng cách dừng container nếu lệnh chạy ở chế độ nền:

    podman rm -f web-lab

Nếu lệnh chạy foreground, nhấn Ctrl+C trong terminal đó.

## Lựa chọn rootless với Docker

Docker Engine truyền thống thường chạy daemon dockerd với quyền root. **Docker Rootless Mode** cho phép người dùng khởi chạy daemon trong user namespace mà không cần daemon rootful.

Khi đã cài đặt và cấu hình Rootless Mode theo hướng dẫn phù hợp với bản phân phối, kiểm tra context và trạng thái:

    # Liệt kê Docker contexts
    docker context ls

    # Xem các tùy chọn bảo mật mà daemon báo cáo
    docker info --format '{{json .SecurityOptions}}'

Trong thông tin bảo mật, cấu hình rootless thường được thể hiện bằng mục rootless. Hãy kiểm tra context hiện tại để chắc chắn CLI đang kết nối đến daemon mong muốn; một Docker CLI có thể đang nói chuyện với daemon rootful hoặc rootless tùy context.

Một số hệ thống cài đặt Docker Rootless Mode bằng bộ công cụ rootless của Docker và quản lý daemon qua systemd user service. Các lệnh cài đặt cụ thể phụ thuộc bản phân phối và phiên bản. Không nên sao chép một lệnh cài đặt đặc quyền từ môi trường khác khi chưa xác minh nguồn và tài liệu tương ứng.

### Cẩn trọng với quyền truy cập Docker socket

Trong cấu hình Docker rootful phổ biến, người dùng có quyền truy cập socket daemon có thể điều khiển daemon với quyền root. Việc thêm người dùng vào nhóm docker vì vậy thường trao quyền tương đương quản trị máy. Không nên coi membership của nhóm docker là một quyền truy cập container thông thường.

Với máy học tập dùng chung, cần thống nhất ai được phép truy cập daemon, ai có quyền chạy container rootful và ai chịu trách nhiệm quản lý image, volume cùng dữ liệu trên host.

## Lựa chọn rootful cho bài thực hành cần quyền host

Rootful phù hợp khi bài học cần quan sát hoặc thao tác trực tiếp với tài nguyên mà user thông thường không có quyền kiểm soát, chẳng hạn:

- Kiểm tra bridge network, route, firewall hoặc cấu hình network ở cấp host.
- Thực hành bind cổng thấp hoặc thao tác với network namespace theo quyền quản trị.
- Gắn thiết bị hoặc truy cập một số tài nguyên phần cứng được host bảo vệ.
- Quan sát cấu hình cgroups và systemd ở phạm vi host.
- Thử nghiệm các thiết lập mount hoặc filesystem cần quyền quản trị.
- Học cách engine daemon được cài đặt và quản lý như dịch vụ hệ thống.

Với Podman, có thể kiểm tra rootful bằng cách chạy lệnh dưới quyền root:

    sudo podman info --format '{{.Host.Security.Rootless}}'

    # Chạy một container trong kho rootful
    sudo podman run --rm docker.io/library/alpine:3.20 id

Lệnh sudo podman sử dụng cấu hình và storage của root. Image đã pull trong kho rootless của người dùng có thể không xuất hiện trong kho rootful, và ngược lại. Nếu cần image ở cả hai ngữ cảnh, hãy pull riêng hoặc phân phối qua registry.

Với Docker Engine rootful, daemon thường được quản lý bởi system service. Trên hệ thống dùng systemd, quản trị viên có thể kiểm tra trạng thái dịch vụ:

    sudo systemctl status docker

Người học không nên chạy container với --privileged hoặc mount toàn bộ filesystem host chỉ để làm cho một ví dụ hoạt động. Hãy cấp đúng capability, thiết bị, volume và quyền tối thiểu cần thiết cho mục tiêu bài lab. Nếu bài học yêu cầu quyền cao, hãy dùng máy ảo chuyên dụng có snapshot để có thể khôi phục.

## Giới hạn và các vấn đề thường gặp ở rootless

### Không bind được cổng thấp

Trên Linux, bind port dưới 1024 thường yêu cầu quyền đặc biệt hoặc cấu hình kernel phù hợp. Rootless networking thường giải quyết bằng cách publish cổng cao trên host, ví dụ 8080, rồi chuyển tiếp đến cổng 80 bên trong container.

Khi học HTTP server, việc dùng 8080:80 thường đủ. Chỉ cấu hình cho phép bind cổng thấp khi bài thực hành thật sự cần và người quản trị hiểu rõ tác động.

### Không đọc hoặc ghi được bind mount

Rootless sử dụng ánh xạ UID/GID, nên UID bên trong container có thể không trùng UID trên host. Hãy kiểm tra:

- UID/GID của người dùng host.
- User mà ứng dụng trong container đang chạy.
- Dải subordinate UID/GID và ánh xạ user namespace.
- Quyền đọc/ghi của thư mục host.
- SELinux label nếu host bật SELinux.

Ưu tiên tạo thư mục dữ liệu riêng cho lab và cấp quyền phù hợp cho thư mục đó. Tránh dùng chmod 777 trên toàn dự án hoặc thư mục hệ thống để che giấu vấn đề ownership.

### Không áp dụng được giới hạn tài nguyên

Khả năng giới hạn CPU và memory trong rootless phụ thuộc cgroup v2, controller được bật và quyền delegation cho user. Nếu host không cấp controller phù hợp, một số tùy chọn tài nguyên có thể bị bỏ qua hoặc báo lỗi.

Kiểm tra thông tin cgroup từ podman info hoặc docker info và so sánh với cấu hình host. Với bài học cần nghiên cứu cgroup ở cấp máy, nên dùng máy lab rootful có quyền quản trị.

### Không truy cập được thiết bị hoặc tính năng kernel

Một container rootless thường không thể tùy ý truy cập thiết bị host, nạp kernel module, thay đổi firewall toàn cục hoặc thực hiện các thao tác đòi hỏi capability mà user namespace không có. Đây là giới hạn quyền có chủ đích.

Nếu bài lab cần thiết bị hoặc quyền kernel, hãy dùng máy ảo hoặc node lab rootful, cấp quyền cần thiết trong phạm vi hẹp và thu hồi sau khi thực hành.

### Network khác với bridge rootful

Rootless networking có thể dùng user-mode network stack như pasta hoặc slirp4netns để chuyển tiếp traffic. Điều này có thể tạo khác biệt về hiệu năng, địa chỉ IP nhìn thấy từ host, multicast, inbound connection hoặc một số giao thức.

Khi bài học tập trung vào khái niệm network container, rootless vẫn hữu ích. Khi cần thực hành bridge, routing và firewall của host, rootful trên VM thường phù hợp hơn.

### Lưu trữ và driver khác nhau

Rootless storage thường nằm trong thư mục dữ liệu của người dùng và có thể sử dụng driver khác với rootful tùy kernel, filesystem và phiên bản công cụ. Nếu overlay filesystem không hoạt động trực tiếp, công cụ có thể cần fuse-overlayfs hoặc cơ chế khác.

Không nên giả định image và container ở rootful/rootless dùng chung storage. Kiểm tra đường dẫn graph root và thông tin storage từ lệnh info của công cụ đang dùng.

## Chọn chế độ nào cho từng mục tiêu thực hành?

| Mục tiêu học tập | Chế độ nên bắt đầu | Lý do |
|---|---|---|
| Pull image, run container và xem log | Rootless | Đủ cho thao tác ứng dụng thông thường, giới hạn quyền host |
| Build image và chạy ứng dụng cục bộ | Rootless nếu builder hỗ trợ | Giảm nhu cầu dùng quyền quản trị trên máy cá nhân |
| Thực hành bind mount và volume | Rootless trước, rootful khi cần so sánh | Giúp quan sát ảnh hưởng của UID/GID mapping và quyền file |
| Publish web service qua cổng cao | Rootless | Thường đáp ứng tốt với port mapping như 8080:80 |
| Thực hành cổng thấp, bridge, route và firewall host | Rootful trong VM | Cần quyền quản trị network host |
| Nghiên cứu cgroups và systemd ở cấp host | Rootful trong VM | Có thể quan sát và thay đổi cấu hình host có kiểm soát |
| Truy cập thiết bị hoặc kernel feature đặc biệt | Rootful trong lab riêng | Rootless có giới hạn quyền truy cập thiết bị và thao tác kernel |
| Chạy workload phát triển hằng ngày trên laptop Linux | Rootless | Giảm phạm vi ảnh hưởng nếu container hoặc daemon gặp sự cố |

Một lộ trình thực hành hợp lý là bắt đầu bằng rootless để làm quen image, container, port mapping, log và volume. Sau đó dùng một VM rootful riêng để quan sát các thao tác cần quyền host. So sánh cùng một bài lab ở hai chế độ sẽ giúp người học hiểu vì sao một lệnh chạy được trong rootful nhưng thất bại hoặc có hành vi khác trong rootless.

## Chuẩn bị một môi trường lab có thể khôi phục

Trước khi thực hành, xác định rõ engine đang chạy trên máy Linux trực tiếp, trong máy ảo hay trong một môi trường desktop có Linux VM ở bên dưới. Trên Windows hoặc macOS, Docker Desktop thường chạy engine bên trong Linux VM; quyền của người dùng trên hệ điều hành desktop không tự động mô tả chính xác chế độ rootful/rootless của daemon Linux bên trong.

Một môi trường học tập nên có:

1. Một tài khoản người dùng thông thường để thực hành rootless.
2. Một engine hỗ trợ rootless và các điều kiện kernel cần thiết.
3. Một VM riêng để thực hành rootful hoặc thao tác cần quyền host.
4. Một thư mục workspace riêng cho source và bind mount.
5. Một registry công khai hoặc registry lab để pull/push image.
6. Snapshot hoặc cơ chế khôi phục VM trước các bài thay đổi network, storage hoặc quyền hệ thống.

Nếu đang dùng máy chủ dùng chung, không tự bật user namespace, sửa subordinate ID, cgroup delegation, firewall hoặc dịch vụ hệ thống khi chưa được quản trị viên cho phép.

### Checklist kiểm tra trước khi chạy lab

- Xác định user hiện tại và quyền của tài khoản.
- Xác định Docker CLI đang kết nối tới context/daemon nào hoặc Podman đang chạy dưới user nào.
- Kiểm tra trạng thái rootless mà engine báo cáo.
- Kiểm tra đường dẫn storage và loại storage driver.
- Kiểm tra network backend và khả năng publish cổng.
- Kiểm tra cgroup version và khả năng áp dụng giới hạn tài nguyên.
- Kiểm tra quyền của thư mục bind mount.
- Xác nhận VM hoặc môi trường thử nghiệm có thể khôi phục nếu bài học cần quyền rootful.

## Bài thực hành so sánh rootless và rootful

Mục tiêu là chạy cùng một image ở hai ngữ cảnh và quan sát khác biệt.

**Phần A — Rootless với Podman**

    # Chạy dưới tài khoản người dùng, không thêm sudo
    id
    podman info --format '{{.Host.Security.Rootless}}'

    # Chạy container và quan sát UID bên trong
    podman run --rm docker.io/library/alpine:3.20 id

    # Publish cổng cao trên host
    podman run -d --name web-rootless -p 8080:80 docker.io/library/nginx:alpine
    podman port web-rootless
    curl http://localhost:8080
    podman rm -f web-rootless

**Phần B — Rootful với Podman**

    # Chuyển sang ngữ cảnh rootful qua sudo
    sudo podman info --format '{{.Host.Security.Rootless}}'

    # Chạy cùng image trong kho rootful
    sudo podman run --rm docker.io/library/alpine:3.20 id

    # Xem image trong kho rootful
    sudo podman images

Lưu ý rằng kho image của root và kho image của user là riêng. Việc phải pull image lại trong ngữ cảnh còn lại là hành vi bình thường.

**Phần C — So sánh kết quả**

Ghi nhận:

- Giá trị rootless mà công cụ báo cáo ở từng ngữ cảnh.
- UID/GID bên trong container và danh tính tương ứng trên host.
- Đường dẫn storage của mỗi ngữ cảnh.
- Khả năng publish port và truy cập bind mount.
- Hành vi khi áp dụng giới hạn CPU/memory.
- Những thao tác cần quyền host mà rootless không cho phép.

Không cần bật --privileged để thực hiện bài so sánh cơ bản. Nếu muốn thử tính năng yêu cầu quyền cao, hãy tạo bài lab riêng trên VM có snapshot và chỉ cấp quyền cụ thể mà bài đó cần.

## Ghi nhớ

Rootful mô tả engine/runtime có quyền quản trị trên host; rootless mô tả engine/container được quản lý trong phạm vi quyền của người dùng thông thường, thường nhờ user namespace và ánh xạ UID/GID. Rootless giảm phạm vi ảnh hưởng khi engine hoặc container bị khai thác, nhưng vẫn dùng chung kernel và cần các lớp bảo mật khác.

Với thực hành phát triển thông thường, rootless là điểm bắt đầu phù hợp trên Linux nếu hệ thống hỗ trợ đầy đủ. Rootful hữu ích cho bài học cần thao tác network, storage, cgroups, thiết bị hoặc cấu hình host; nên thực hiện trong VM có thể khôi phục. Hãy kiểm tra chế độ, context, storage, quyền volume và network trước mỗi bài lab để hiểu đúng môi trường đang sử dụng.
