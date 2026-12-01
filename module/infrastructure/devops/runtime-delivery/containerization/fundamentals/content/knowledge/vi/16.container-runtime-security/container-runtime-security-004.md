# Giới hạn mạng, lưu trữ và cgroups cần kiểm tra khi chạy rootless

Trong chương **Bảo mật runtime và giảm quyền của container**, bài học này tập trung vào những giới hạn cần hiểu khi chạy container theo chế độ rootless. Rootless giúp giảm quyền của runtime và workload trên host, nhưng cũng làm thay đổi cách tạo mạng, ánh xạ quyền sở hữu file, quản lý volume và áp dụng giới hạn tài nguyên. Người vận hành cần xác định runtime đang dùng, user namespace, network backend, storage driver và cgroup delegation trước khi kết luận một cấu hình có hoạt động như rootful hay không.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Rootless là một cách giảm đặc quyền ở lớp runtime; hiểu rõ các giới hạn mạng, lưu trữ và cgroups giúp triển khai workload an toàn mà vẫn kiểm soát được khả năng kết nối, dữ liệu và tài nguyên.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích rootless container và vai trò của user namespace.
- Phân biệt quyền root bên trong container với quyền root trên host.
- Nhận diện các network backend phổ biến của Docker rootless và Podman rootless.
- Kiểm tra port publishing, DNS, kết nối ra ngoài và giới hạn của user-space networking.
- Giải thích cách rootless storage tách biệt với storage của runtime rootful.
- Kiểm tra graph root, volume, bind mount, UID/GID mapping và quyền truy cập file.
- Hiểu vai trò của subordinate UID/GID, fuse-overlayfs và SELinux label.
- Giải thích vì sao cgroups v2 và delegation thường cần thiết cho resource limits rootless.
- Kiểm tra controller được cấp, giới hạn ở cgroup cha và giới hạn thực tế của container.
- Chẩn đoán lỗi mạng, storage và resource control theo từng lớp.
- Xây dựng checklist trước khi đưa workload rootless vào vận hành.

## 1. Rootless thay đổi ranh giới quyền như thế nào?

Ở chế độ rootful truyền thống, daemon hoặc runtime thường có quyền quản trị trên host. Một lỗi hoặc lỗ hổng trong daemon có thể tạo đường đi tới quyền root của host. Với rootless, người dùng không đặc quyền khởi chạy runtime và quản lý container trong phạm vi quyền của tài khoản đó.

Rootless thường kết hợp user namespace để ánh xạ danh tính bên trong container sang UID/GID không đặc quyền trên host. Vì vậy, tiến trình có UID 0 bên trong container không đồng nghĩa với UID 0 trên host.

~~~text
Host Linux
    |
    +-- User account: alice (UID 1000)
          |
          +-- Rootless runtime
                |
                +-- User namespace
                      |
                      +-- UID 0 trong container
                      |       |
                      |       +-- được ánh xạ sang UID không đặc quyền trên host
                      |
                      +-- UID/GID bổ sung
                              |
                              +-- dùng subordinate ID range nếu được cấu hình
~~~

Rootless làm giảm tác động của nhiều thao tác quản trị container vì runtime không có quyền tùy ý trên toàn host. Tuy nhiên, tiến trình vẫn có thể truy cập những file, socket, process và tài nguyên mà tài khoản host sở hữu hoặc được cấp quyền. Nếu runtime hoặc ứng dụng bị xâm nhập, dữ liệu trong home directory, credential của user và các dịch vụ mà user truy cập vẫn có nguy cơ.

Rootless không thay thế các lớp bảo vệ khác. Vẫn cần giới hạn capability, dùng image đáng tin cậy, bảo vệ secret, cập nhật kernel/runtime, giới hạn network egress và theo dõi workload.

## 2. User namespace và subordinate UID/GID

User namespace cho phép một tiến trình nhìn thấy bộ UID/GID riêng. UID 0 trong namespace có thể được ánh xạ tới một UID không đặc quyền bên ngoài. Để ánh xạ nhiều UID/GID, runtime thường dùng dải subordinate ID được khai báo cho tài khoản.

Trên nhiều Linux distribution, thông tin này nằm trong:

~~~bash
cat /etc/subuid
cat /etc/subgid
~~~

Ví dụ minh họa:

~~~text
alice:100000:65536
~~~

Dòng trên biểu diễn một dải subordinate ID dành cho user alice. Giá trị và phạm vi thực tế do hệ thống cấp; không sao chép ví dụ này vào host mà không kiểm tra xung đột và chính sách quản trị.

Có thể xem mapping của tiến trình hiện tại:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Với Podman, có thể xem namespace mapping mà Podman tạo:

~~~bash
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

Mapping này giải thích vì sao file có owner UID 1000 trên host có thể xuất hiện với UID khác trong container, hoặc vì sao container root không thể tự ý ghi vào file do root host sở hữu.

Nếu thiếu newuidmap/newgidmap hoặc subordinate ID chưa được cấp đúng, runtime có thể không tạo được user namespace đầy đủ, hoặc một số thao tác ownership và image layer bị hạn chế. Không tự ý thay đổi /etc/subuid và /etc/subgid nếu không có quyền quản trị; yêu cầu người quản trị cấp dải không chồng lấn khi cần.

## 3. Rootless networking: không giả định có Linux bridge như rootful

Trong chế độ rootful trên Linux, runtime thường có thể tạo veth pair, Linux bridge, địa chỉ IP và rule firewall trực tiếp trên host. Rootless runtime không có quyền quản trị mạng host tương đương, nên thường dựa vào một lớp user-space networking hoặc helper được cấp quyền giới hạn.

Các backend thường gặp:

- Docker rootless thường dùng RootlessKit với backend như slirp4netns; khả năng và backend có thể thay đổi theo phiên bản, cấu hình và nền tảng.
- Podman rootless có thể dùng pasta hoặc slirp4netns thông qua network backend của Podman, thường là Netavark trên các phiên bản hiện đại.
- Một số cấu hình có thể cung cấp cách kết nối khác, vì vậy cần xem thông tin runtime thay vì suy luận từ tên container hoặc IP.

~~~mermaid
flowchart TB
    subgraph HOST["Linux host"]
      U["Tài khoản user không đặc quyền"]
      R["Rootless runtime"]
      H["Network helper / user-space networking"]
      P["Port forwarding"]
      U --> R --> H --> P
      LAN["Host network / LAN / Internet"]
      P <--> LAN
    end
    subgraph CT["Container network namespace"]
      ETH["Interface và IP của container"]
      APP["Ứng dụng"]
      APP --> ETH
    end
    H <--> ETH
~~~

Với user-space networking, đường đi packet có thể không giống bridge rootful. Container có thể truy cập outbound qua helper nhưng không có một veth peer hoặc bridge port tương ứng để quan sát như cách thường làm với Docker rootful.

Do đó, không nên mặc định:

- Mỗi container rootless có IP có thể được máy LAN truy cập trực tiếp.
- Có interface docker0 hoặc br-... trên host.
- Có thể gắn interface vật lý hoặc tạo bridge host theo cách rootful.
- Mọi giao thức, multicast, broadcast hoặc hành vi Layer 2 đều được hỗ trợ giống nhau.
- Hiệu năng và độ trễ giống đường đi kernel bridge.

Hãy xác định backend đang chạy và kiểm thử đúng giao thức của ứng dụng.

## 4. Kiểm tra backend mạng và trạng thái runtime

Với Docker, xem thông tin daemon:

~~~bash
docker info
docker context show
docker info --format '{{json .SecurityOptions}}'
docker info --format 'CgroupDriver={{.CgroupDriver}} CgroupVersion={{.CgroupVersion}} Root={{.DockerRootDir}}'
~~~

Trong SecurityOptions, Docker thường hiển thị dấu hiệu rootless khi daemon chạy theo chế độ này. Docker context giúp xác nhận CLI đang điều khiển daemon nào; nếu daemon từ xa, network và storage thuộc host daemon.

Với Podman:

~~~bash
podman info --debug
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Host.NetworkBackend}}'
~~~

Tên trường và khả năng format có thể thay đổi theo phiên bản Podman. Nếu template không có trường được hỏi, dùng podman info --debug và đọc các phần host, network, store và cgroup. Tránh suy luận backend chỉ từ một giá trị không được phiên bản hiện tại hỗ trợ.

Kiểm tra network mà runtime quản lý:

~~~bash
docker network ls
docker network inspect bridge
~~~

Với Podman:

~~~bash
podman network ls
podman network inspect podman
~~~

Kết quả inspect giúp nhận diện network driver, subnet, gateway và endpoint theo khả năng của backend. Rootless backend có thể biểu diễn hoặc triển khai kết nối khác rootful; kết quả không nhất thiết liệt kê đầy đủ mọi chi tiết của helper user-space.

## 5. Port publishing và giới hạn cổng đặc quyền

Trong rootless networking, cổng mà ứng dụng lắng nghe bên trong container thường được chuyển tiếp qua helper hoặc port driver tới một cổng trên host. Ví dụ:

~~~bash
docker run -d \
  --name web-rootless \
  -p 8080:80 \
  nginx:alpine
~~~

Với Podman:

~~~bash
podman run -d \
  --name web-rootless \
  -p 8080:80 \
  docker.io/library/nginx:alpine
~~~

Kiểm tra mapping:

~~~bash
docker port web-rootless
~~~

Hoặc:

~~~bash
podman port web-rootless
~~~

Cổng host được publish là điểm client truy cập. IP nội bộ của container rootless có thể không routable trực tiếp từ LAN. Nếu cần client ngoài host truy cập, hãy kiểm tra địa chỉ bind, firewall host, port forwarding helper và network policy.

### Vì sao cổng dưới 1024 có thể thất bại?

Trên Linux, bind vào port dưới 1024 thường yêu cầu quyền đặc biệt hoặc capability phù hợp. Tài khoản rootless không có quyền host root nên publish cổng 80 hoặc 443 có thể thất bại tùy helper và cấu hình hệ thống.

Một hướng đơn giản là publish cổng không đặc quyền như 8080 hoặc 8443 rồi để reverse proxy hoặc load balancer có quyền phù hợp tiếp nhận cổng công khai. Một số hệ thống cho phép thay đổi ngưỡng unprivileged port bằng sysctl, nhưng đây là thay đổi cấp host và có thể ảnh hưởng mọi user. Không tự ý thay đổi sysctl trên host dùng chung chỉ để một container rootless bind được port thấp.

### Bind vào loopback hay mọi interface?

Ví dụ:

~~~bash
docker run -d -p 127.0.0.1:8080:80 nginx:alpine
~~~

Cấu hình này yêu cầu publish trên loopback host trong môi trường hỗ trợ. Nó phù hợp khi reverse proxy cùng host truy cập dịch vụ. Publish trên mọi interface có thể làm dịch vụ xuất hiện trên LAN hoặc mạng ngoài tùy firewall.

Luôn xác minh địa chỉ bind thực tế bằng docker port/podman port và kiểm tra socket trên host:

~~~bash
ss -lntup
~~~

Không suy ra phạm vi truy cập chỉ từ việc container ở chế độ rootless.

## 6. Kiểm tra DNS và kết nối trong rootless network

DNS nội bộ và alias phụ thuộc runtime, network backend và phiên bản. User-defined network của Docker có thể cung cấp embedded DNS cho container trên cùng network; Podman cũng có thể cung cấp DNS plugin khi cấu hình phù hợp. Tuy nhiên, rootless helper có thể có giới hạn hoặc cách phân giải khác.

Kiểm tra resolver bên trong container:

~~~bash
docker exec web-rootless cat /etc/resolv.conf
~~~

Với Podman:

~~~bash
podman exec web-rootless cat /etc/resolv.conf
~~~

Nếu có công cụ phù hợp, thử phân giải tên:

~~~bash
getent hosts service-name
nslookup service-name
~~~

Kiểm tra outbound tới một endpoint đã biết bằng đúng giao thức ứng dụng sử dụng:

~~~bash
curl -v --connect-timeout 5 https://example.com/
~~~

Một số image tối giản không cài curl, dig hoặc getent. Có thể dùng image chẩn đoán tạm thời được phê duyệt và gắn vào network cần kiểm tra.

Cần tách các lớp lỗi:

- Không phân giải hostname: kiểm tra resolver, alias, network membership và DNS backend.
- DNS thành công nhưng TCP timeout: kiểm tra route, port forwarding, firewall và đích.
- Connection refused: kiểm tra listener và port đích.
- TCP thành công nhưng HTTP lỗi: kiểm tra ứng dụng, proxy, TLS và path.
- Chỉ UDP hoặc multicast thất bại: kiểm tra giới hạn của backend user-space và yêu cầu giao thức.

Không dùng ping làm phép thử duy nhất. ICMP có thể bị giới hạn trong khi TCP/HTTP vẫn hoạt động.

## 7. Giới hạn của rootless network so với bridge rootful

| Khả năng | Rootful bridge phổ biến | Rootless user-space networking |
|---|---|---|
| Tạo veth và bridge trên host | Runtime có quyền phù hợp để tạo | Thường không tạo bridge host theo cách rootful |
| IP container truy cập trực tiếp từ LAN | Có thể cấu hình qua routing/bridge | Thường không mặc định routable từ LAN |
| Outbound | Kernel routing/NAT | Thường qua helper user-space |
| Inbound | Port publishing qua firewall/NAT hoặc proxy | Thường qua port forwarding helper |
| Layer 2 broadcast/multicast | Hỗ trợ theo bridge/network policy | Có thể hạn chế hoặc khác backend |
| Hiệu năng | Đường kernel thường ít overhead hơn | Có thể thêm overhead do helper/user-space |
| Quan sát packet | ip, bridge, veth, nftables | Cần thêm log/runtime/helper và kiểm tra socket host |

Bảng là xu hướng khái quát, không phải hợp đồng cho mọi runtime. Backend như pasta có thể có hành vi và hiệu năng khác slirp4netns. Phiên bản, kernel và cấu hình đều ảnh hưởng kết quả.

Nếu ứng dụng cần giao thức Layer 2 đặc thù, multicast phức tạp, địa chỉ container routable trực tiếp hoặc throughput rất cao, cần đánh giá khả năng của rootless backend trước khi chọn kiến trúc.

## 8. Rootless storage: dữ liệu được lưu trong phạm vi user

Rootless runtime thường lưu image, layer và volume trong vùng dữ liệu thuộc user thay vì storage rootful của host. Điều này tạo sự tách biệt giữa container do user quản lý và container do daemon rootful quản lý.

Với Docker rootless, Docker Root Dir thường nằm trong thư mục dữ liệu của user, tùy cấu hình. Có thể kiểm tra:

~~~bash
docker info --format '{{.DockerRootDir}}'
~~~

Với Podman, xem store:

~~~bash
podman info --format '{{.Store.GraphRoot}}'
podman info --format '{{.Store.RunRoot}}'
~~~

Trường có thể thay đổi theo phiên bản; podman info --debug cung cấp thông tin đầy đủ hơn. Volume inspect cho biết mountpoint theo runtime:

~~~bash
podman volume ls
podman volume inspect app-data
~~~

Với Docker:

~~~bash
docker volume ls
docker volume inspect app-data
~~~

Rootless và rootful thường có storage riêng. Một image hoặc volume được tạo bởi runtime rootless không tự động xuất hiện trong storage của daemon rootful, và ngược lại. Khi đổi chế độ, cần xác định daemon/context và store đang được sử dụng.

Không chỉnh sửa trực tiếp file bên trong graph root hoặc thư mục overlay nội bộ. Dùng lệnh volume, image, export/import hoặc backup theo cơ chế runtime để tránh làm hỏng metadata.

## 9. Storage driver và fuse-overlayfs

OverlayFS là storage driver phổ biến để ghép các layer image và writable layer. Rootless overlay phụ thuộc kernel, quyền user namespace và hỗ trợ filesystem. Trên một số hệ thống, runtime dùng fuse-overlayfs làm lớp tương thích user-space; cấu hình khác có thể hỗ trợ native rootless OverlayFS.

Các trường hợp cần kiểm tra:

- Kernel có hỗ trợ OverlayFS trong user namespace không?
- Runtime có tìm thấy fuse-overlayfs nếu cần không?
- Filesystem chứa graph root có hỗ trợ các tính năng cần thiết không?
- Có giới hạn inode hoặc dung lượng trên home directory không?
- Rootless storage đang dùng overlay, fuse-overlayfs hay vfs?
- Image layer có được lưu trong store riêng của user không?

Podman có thể hiển thị driver và graph root trong podman info --debug. Docker info hiển thị Storage Driver và Docker Root Dir.

Nếu dùng VFS fallback, storage có thể tốn dung lượng và thao tác layer chậm hơn do không dùng cơ chế copy-on-write tương đương overlay. Đây không nhất thiết là lỗi chức năng, nhưng ảnh hưởng hiệu năng và dung lượng.

Rootless storage trong home directory cũng có thể bị quota của user hoặc filesystem giới hạn. Kiểm tra dung lượng và inode:

~~~bash
df -h
df -i
du -sh "$HOME/.local/share/containers" 2>/dev/null
~~~

Đường dẫn cụ thể phụ thuộc graph root. Dùng giá trị runtime báo ra thay vì mặc định mọi hệ thống lưu tại cùng một vị trí.

## 10. Bind mount và quyền sở hữu file trong user namespace

Bind mount vẫn trỏ đến file hoặc thư mục trên host. Rootless không tự động cấp quyền đọc/ghi cho container nếu user host không có quyền trên source path.

Ví dụ mount thư mục dự án:

~~~bash
podman run --rm \
  --userns=keep-id \
  -v "$PWD/data:/app/data:Z" \
  docker.io/library/alpine:3.20 \
  sh -c 'id && ls -ld /app/data'
~~~

Tùy chọn keep-id của Podman ánh xạ UID/GID của user gọi Podman để tiến trình trong container có thể dùng danh tính tương ứng. Cú pháp và hành vi cụ thể phụ thuộc phiên bản và cấu hình user namespace.

Hậu tố Z và z liên quan đến SELinux relabel trên nền tảng hỗ trợ:

- Z thường dùng nhãn riêng cho một container.
- z dùng nhãn chia sẻ cho nhiều container cùng truy cập.
- Không dùng relabel trên một thư mục hệ thống rộng hoặc dữ liệu dùng chung không được phép thay đổi label.
- Chỉ áp dụng khi SELinux bật và policy yêu cầu.

Kiểm tra owner/mode bằng số trên host và trong container:

~~~bash
ls -ln ./data
podman exec app ls -ln /app/data
~~~

Nếu container báo permission denied, kiểm tra UID/GID mapping, parent directory, ACL, SELinux label và mount options. Không giải quyết mặc định bằng chmod 777 hoặc chown đệ quy toàn bộ thư mục home.

## 11. Quản lý volume trong rootless

Named volume rootless được tạo và quản lý trong store của runtime rootless. Ví dụ Podman:

~~~bash
podman volume create app-data
podman volume inspect app-data
~~~

Gắn volume vào container:

~~~bash
podman run -d \
  --name app \
  -v app-data:/var/lib/app \
  docker.io/library/alpine:3.20 \
  sh -c 'sleep 3600'
~~~

Với Docker rootless:

~~~bash
docker volume create app-data
docker volume inspect app-data
docker run -d --name app -v app-data:/var/lib/app alpine:3.20 sleep 3600
~~~

Volume thuộc runtime/user context đang chạy lệnh. Nếu mở terminal bằng user khác hoặc chuyển sang Docker rootful, volume có thể không được tìm thấy vì đang ở store khác.

Rootless volume không có nghĩa dữ liệu được mã hóa tự động. Người có quyền truy cập host user, backup hoặc home directory có thể đọc dữ liệu tùy quyền filesystem. Secret và dữ liệu nhạy cảm vẫn cần encryption at rest, quyền truy cập, backup và retention phù hợp.

## 12. Cgroups và giới hạn tài nguyên trong rootless

Cgroups kiểm soát CPU, memory, PIDs và một số tài nguyên khác. Rootless runtime không có quyền tùy ý sửa hierarchy cgroup của host. Để áp dụng giới hạn, runtime thường cần một subtree được systemd hoặc host quản trị delegate cho user/service.

Cgroups v2 cùng systemd delegation là cấu hình thường được khuyến nghị cho resource control rootless. Trên cgroups v1 hoặc khi controller không được delegate, một số giới hạn có thể không hỗ trợ, bị từ chối hoặc không được áp dụng như mong đợi.

Mô hình:

~~~text
Host cgroup hierarchy
    |
    +-- system.slice
    |
    +-- user.slice
          |
          +-- user-1000.slice
                |
                +-- user@1000.service
                      |
                      +-- delegated subtree
                            |
                            +-- rootless runtime
                                  |
                                  +-- container A cgroup
                                  +-- container B cgroup
~~~

User chỉ có thể quản lý controller và phạm vi đã được cấp. Giới hạn cgroup cha vẫn có hiệu lực; child cgroup không thể tự nâng giới hạn vượt mức cha.

## 13. Cgroups v2 và delegation cần kiểm tra gì?

Cgroups v2 dùng một hierarchy thống nhất. Các controller có thể được bật và phân phối xuống subtree theo chính sách của hệ thống. Runtime rootless cần quyền delegation để quản lý cgroup con.

Kiểm tra loại cgroup trên host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

Kết quả cgroup2fs thường cho biết cgroups v2. Kiểm tra controller có sẵn ở root hierarchy:

~~~bash
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.subtree_control
~~~

Hai file này chỉ phản ánh cấp hierarchy đang đọc. Để đánh giá quyền của user, cần xác định cgroup của user service và kiểm tra controller tại subtree được delegate, không chỉ nhìn root của host.

Với systemd user manager, có thể xem control group:

~~~bash
systemctl --user show --property=ControlGroup --value
systemctl --user show --property=Delegate --value
~~~

Nếu runtime chạy trong user service riêng, kiểm tra unit tương ứng và chính sách Delegate. Tên service khác nhau theo Docker, Podman và cách cài đặt. Không tự ý sửa unit systemd cấp host khi chưa xác định đúng service.

Các file controller thường cần quan sát trong cgroup v2:

| File | Ý nghĩa |
|---|---|
| cpu.max | Giới hạn quota/period của CPU |
| memory.max | Hard limit bộ nhớ |
| memory.high | Ngưỡng điều tiết/reclaim bộ nhớ |
| memory.current | Bộ nhớ đang được tính |
| pids.max | Giới hạn số task/process |
| cgroup.controllers | Controller có thể dùng ở subtree |
| cgroup.subtree_control | Controller được bật cho child cgroup |

Không phải file nào cũng xuất hiện ở mọi subtree. Thiếu controller hoặc thiếu quyền ghi có thể làm runtime không thể áp dụng giới hạn tương ứng.

## 14. Kiểm tra cgroup mode và khả năng resource control của runtime

Với Docker:

~~~bash
docker info --format 'CgroupDriver={{.CgroupDriver}} CgroupVersion={{.CgroupVersion}}'
docker info
~~~

Kiểm tra daemon có rootless và có cgroup driver phù hợp không. Tùy phiên bản, Docker rootless cần cgroups v2 và systemd để quản lý các giới hạn tài nguyên cgroup. Nếu không có điều kiện phù hợp, Docker có thể cảnh báo rằng resource limits không được hỗ trợ hoặc không áp dụng.

Với Podman:

~~~bash
podman info --debug
~~~

Đọc các trường host liên quan đến cgroup version, cgroup manager, rootless và OCI runtime. Trên rootless Podman, cgroups v2 với systemd thường là cấu hình hỗ trợ tốt hơn cho resource control. Hành vi chính xác phụ thuộc Podman, systemd, kernel và cấu hình user session.

Không kết luận resource limit đã có hiệu lực chỉ vì lệnh run chấp nhận tham số. Hãy xác minh cấu hình container và cgroup files thực tế.

## 15. Thử áp dụng giới hạn CPU, memory và PIDs

Ví dụ với Docker rootless:

~~~bash
docker run -d \
  --name limits-test \
  --memory 512m \
  --cpus 1.5 \
  --pids-limit 128 \
  alpine:3.20 \
  sleep 3600
~~~

Với Podman rootless:

~~~bash
podman run -d \
  --name limits-test \
  --memory 512m \
  --cpus 1.5 \
  --pids-limit 128 \
  docker.io/library/alpine:3.20 \
  sleep 3600
~~~

Kiểm tra cấu hình được runtime ghi nhận:

~~~bash
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}' limits-test
~~~

Với Podman:

~~~bash
podman inspect limits-test
~~~

Sau đó kiểm tra cgroup thực tế của container và quan sát khi tạo tải. Nếu runtime báo không hỗ trợ, controller không được delegate hoặc file limit không thay đổi như mong muốn, không coi tham số đó là rào chắn đang hoạt động.

Giới hạn ở cgroup cha có thể thấp hơn giới hạn khai báo của container. Ngân sách thực tế bị chi phối bởi mọi ancestor trong hierarchy và bởi tài nguyên còn lại của host.

## 16. Cấu hình resource limit trong Compose khi runtime rootless

Compose file có thể mô tả giới hạn ở cấp service:

~~~yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 512m
    cpus: 1.5
    pids_limit: 128
~~~

Hoặc dùng deploy resources tùy phiên bản Compose và môi trường:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          memory: 512M
          cpus: "1.5"
~~~

Cấu hình Compose chỉ là ý định triển khai. Rootless runtime vẫn cần controller và delegation phù hợp để áp dụng. Sau khi up, kiểm tra container inspect, cgroup path, memory.max, cpu.max và pids.max nếu có thể.

Không dùng Compose file để che giấu việc runtime không hỗ trợ cgroup delegation. Nếu host không cung cấp controller, cần điều chỉnh systemd delegation hoặc chính sách host theo quy trình quản trị, hoặc chọn môi trường/runtime phù hợp.

## 17. Quyền và giới hạn khi truy cập cgroup từ container

Rootless container không được mặc định quyền quản trị cgroup của host. Mount cgroup filesystem bên trong container có thể bị giới hạn hoặc read-only. Việc container nhìn thấy một số file cgroup không có nghĩa tiến trình trong đó có quyền thay đổi chúng.

Không mount toàn bộ /sys/fs/cgroup ở chế độ writable chỉ để công cụ trong container có thể thay đổi giới hạn. Việc đó có thể phá vỡ ranh giới quản lý tài nguyên và gây ảnh hưởng workload khác.

Để điều tra, ưu tiên:

- Dùng lệnh inspect/info của runtime.
- Xác định PID và cgroup path trên host.
- Đọc controller files trong subtree được phép.
- Xem systemd delegation và giới hạn của ancestor.
- Dùng metrics exporter có quyền đọc phù hợp thay vì cấp quyền ghi rộng.

## 18. Rootless không đồng nghĩa mọi tài nguyên đều có thể quản lý

Một số tài nguyên cần quyền host hoặc capability đặc biệt. Rootless có thể bị hạn chế khi:

- Gắn block device hoặc mount filesystem đặc biệt.
- Thay đổi network interface của host.
- Tạo bridge hoặc rule firewall cấp host.
- Bind cổng đặc quyền.
- Điều chỉnh kernel parameter.
- Truy cập device node không được cấp quyền.
- Quản lý cgroup ngoài subtree được delegate.
- Thực hiện thao tác ownership vượt user namespace mapping.

Khi ứng dụng yêu cầu một khả năng như vậy, hãy xác định xem có thể thay bằng dịch vụ host, helper được quản trị, proxy, storage API hoặc cấu hình hạ tầng có giới hạn hay không. Không cấp toàn bộ quyền root chỉ vì một lệnh container thất bại.

## 19. Quy trình chẩn đoán rootless theo từng lớp

~~~mermaid
flowchart TD
    A["Xác nhận user và runtime rootless"] --> B["Kiểm tra user namespace và ID mapping"]
    B --> C["Kiểm tra network backend và port forwarding"]
    C --> D["Kiểm tra storage graphroot, volume và bind permissions"]
    D --> E["Kiểm tra cgroup v2 và delegation"]
    E --> F["Thử giới hạn tài nguyên nhỏ"]
    F --> G{"Limit có hiệu lực?"}
    G -->|Có| H["Đo tải và kiểm tra headroom"]
    G -->|Không| I["Xác định controller/permission/ancestor limit"]
    I --> J["Điều chỉnh host policy hoặc runtime config"]
    J --> F
~~~

Một quy trình điều tra nên bắt đầu từ danh tính runtime:

1. Xác nhận đang dùng Docker rootless hay Podman rootless.
2. Xác nhận user và daemon/context đúng.
3. Kiểm tra user namespace mapping.
4. Xác định network backend và thử DNS, outbound, inbound port.
5. Xác định graph root, volume mountpoint và bind mount ownership.
6. Xác định cgroup version, manager và subtree delegation.
7. Thử một giới hạn nhỏ và đọc lại giá trị cgroup.
8. Kiểm tra ancestor limit và log nếu cấu hình không áp dụng.
9. Chỉ thay đổi thành phần gây lỗi, rồi lặp lại phép thử.

## 20. Các tình huống lỗi thường gặp

### Container rootless không publish được port

Kiểm tra port mapping, helper và socket host:

~~~bash
docker port web-rootless
ss -lntup
docker logs web-rootless
~~~

Với Podman:

~~~bash
podman port web-rootless
podman inspect web-rootless
~~~

Kiểm tra cổng host đã bị tiến trình khác chiếm hay chưa, địa chỉ bind có tồn tại không và cổng có thuộc dải đặc quyền không. Thử một port cao chưa sử dụng để tách lỗi privilege khỏi lỗi ứng dụng.

### Container outbound được nhưng inbound không tới

Kiểm tra port forwarding helper, host firewall, địa chỉ bind, routing từ client và chính sách mạng upstream. Đừng giả định IP nội bộ container rootless có thể được LAN route trực tiếp.

### DNS hoạt động với IP nhưng không với tên

Kiểm tra embedded DNS, network alias, resolver file và backend. Xác nhận hai container cùng network theo mô hình runtime hỗ trợ.

### Bind mount báo permission denied

Kiểm tra UID/GID map, owner/mode, ACL, parent directory và SELinux label. Với Podman, cân nhắc userns keep-id hoặc mapping phù hợp. Không mở quyền toàn bộ source path bằng chmod 777.

### Volume không xuất hiện khi đổi sang rootful

Rootless và rootful dùng store khác nhau. Kiểm tra Docker context, user đang chạy lệnh, graph root và volume inspect trong đúng runtime. Không tự copy thư mục nội bộ của storage driver để chuyển volume.

### Image pull hoặc unpack lỗi trong rootless

Kiểm tra dung lượng/inode, subordinate UID/GID, storage driver, fuse-overlayfs, filesystem backing và quyền graph root. Đọc podman info --debug hoặc docker info để xác định driver thực tế.

### Docker/Podman chấp nhận --memory nhưng limit không có hiệu lực

Kiểm tra cgroups v2, systemd cgroup manager, controller delegation và ancestor cgroup limit. Đọc memory.max/memory.high của đúng container cgroup. Không chỉ dựa vào tham số trong lệnh hoặc cấu hình Compose.

### CPU limit không thay đổi hành vi

Kiểm tra controller cpu có được bật trong subtree, cpu.max có giá trị phù hợp và workload có thực sự CPU-bound không. Giới hạn quota không nhất thiết làm CPU usage giảm nếu workload chưa chạm quota.

### PIDs limit không được áp dụng

Kiểm tra pids controller và pids.max trong cgroup của container. Nếu controller không được delegate, runtime có thể không áp dụng được giới hạn.

## 21. Checklist trước khi triển khai rootless

- [ ] Xác nhận runtime rootless và user host sở hữu runtime.
- [ ] Kiểm tra UID/GID mapping và subordinate ID range.
- [ ] Xác định network backend đang dùng.
- [ ] Kiểm tra outbound, DNS và giao thức thực tế của ứng dụng.
- [ ] Xác minh port publishing, địa chỉ bind và firewall host.
- [ ] Không giả định IP container có thể routable trực tiếp từ LAN.
- [ ] Xác định storage graph root và volume store đúng user.
- [ ] Kiểm tra storage driver, filesystem, dung lượng và inode.
- [ ] Xác minh quyền bind mount, UID/GID, ACL và SELinux label.
- [ ] Dùng named volume cho dữ liệu cần tồn tại qua vòng đời container.
- [ ] Xác nhận cgroups v2 và cgroup manager/delegation nếu cần resource limits.
- [ ] Kiểm tra memory, CPU và PIDs controller ở subtree thực tế.
- [ ] Đọc lại giới hạn cgroup sau khi tạo container.
- [ ] Xác định giới hạn cgroup cha và ngân sách user.slice.
- [ ] Kiểm thử OOM, port forwarding và restart trong môi trường lab.
- [ ] Ghi nhận khác biệt giữa rootless và rootful để tránh giả định sai khi vận hành.

## Những nhầm lẫn thường gặp

### Root trong container rootless là root trên host

UID 0 trong container được ánh xạ qua user namespace sang danh tính không đặc quyền trên host. Quyền thực tế phụ thuộc mapping và quyền của user host.

### Rootless luôn tạo docker0 hoặc Linux bridge

Rootless thường dùng user-space network helper. Không nhất thiết có veth/bridge host như rootful bridge networking.

### Có IP container nghĩa là LAN truy cập trực tiếp được

IP nội bộ rootless thường không được route trực tiếp từ LAN. Inbound thường cần port forwarding hoặc một kiến trúc mạng phù hợp.

### Rootless không cần quan tâm port thấp

Port dưới 1024 thường cần quyền đặc biệt trên host. Helper và cấu hình hệ thống quyết định khả năng publish.

### Volume rootless giống volume rootful

Hai chế độ thường có graph root và volume store riêng. Đổi user hoặc đổi daemon có thể khiến volume không xuất hiện.

### Container rootless có thể đọc mọi file host vì nó có root bên trong

Quyền đọc/ghi bị giới hạn bởi UID/GID mapping và quyền filesystem của user host. Root trong namespace không vượt qua được mọi permission trên host.

### Cgroups v2 luôn tự động áp dụng mọi limit

Runtime cần controller được bật và subtree được delegate. Cần đọc lại cgroup files để xác minh.

### Khai báo limit trong Compose chứng minh limit đã có hiệu lực

Compose mô tả cấu hình mong muốn. Kernel chỉ áp dụng được khi runtime có quyền và controller tương ứng.

### Rootless loại bỏ mọi rủi ro container escape

Rootless giảm đặc quyền của runtime nhưng vẫn chia sẻ kernel. Lỗ hổng kernel, runtime, ứng dụng và dữ liệu user vẫn là rủi ro cần quản lý.

## Tự kiểm tra

1. Rootless container dùng user namespace để ánh xạ UID/GID như thế nào?
2. Vì sao UID 0 trong container không tương đương root trên host?
3. Docker rootless và Podman rootless có thể dùng network backend nào?
4. Vì sao không nên giả định rootless container có veth và bridge host?
5. Port publishing và port thấp dưới 1024 có những giới hạn nào?
6. Làm thế nào kiểm tra DNS và outbound connectivity trong rootless network?
7. Vì sao rootless và rootful có storage graph root khác nhau?
8. Subordinate UID/GID ảnh hưởng bind mount và ownership ra sao?
9. fuse-overlayfs được dùng trong trường hợp nào?
10. SELinux :Z và :z có ý nghĩa gì khi bind mount với Podman?
11. Vì sao rootless resource control thường cần cgroups v2 và systemd delegation?
12. Làm thế nào xác minh memory.max, cpu.max và pids.max thực sự có hiệu lực?
13. Nếu runtime nhận --memory nhưng cgroup không có hard limit, cần kiểm tra những thành phần nào?
14. Hãy xây dựng checklist triển khai một API rootless cần publish HTTP, lưu upload trong volume và giới hạn memory/CPU/PIDs.

Khi xác định đúng network backend, storage mapping và cgroup delegation, người học có thể vận hành rootless container với quyền thấp hơn mà vẫn hiểu rõ giới hạn thực tế của kết nối, dữ liệu và tài nguyên.

