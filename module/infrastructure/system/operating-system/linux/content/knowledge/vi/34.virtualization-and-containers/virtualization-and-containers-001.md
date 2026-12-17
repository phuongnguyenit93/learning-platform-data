# Phân biệt máy ảo, container và cách ly bằng kernel

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định kernel nào đang phục vụ một ứng dụng trong máy ảo hoặc container.
- Phân biệt phạm vi nhìn thấy tài nguyên, giới hạn tài nguyên và quyền truy cập.
- Chọn môi trường phù hợp để học quản trị Ubuntu mà không nhầm container với một máy chủ độc lập.

Bài học nói về máy ảo đầy đủ và container Linux thông thường dùng chung kernel. Các runtime có lớp máy ảo hoặc kernel trung gian cần được đánh giá theo kiến trúc riêng.

## 1. Ba khái niệm không nằm ở cùng một cấp

**Máy ảo (virtual machine, VM)** cung cấp một máy tính ảo để hệ điều hành khách khởi động kernel riêng. **Container** là môi trường chạy các tiến trình được cô lập trên kernel đang có. **Cách ly bằng kernel** là tập hợp cơ chế tạo nên ranh giới đó, không phải một sản phẩm thứ ba cạnh tranh với VM và container.

Container có thể nằm trong VM. Khi ấy, kernel được các container chia sẻ chính là kernel của VM Linux, không phải kernel của máy vật lý bên ngoài. [Docker: container và máy ảo](https://docs.docker.com/learn/content/what-is-a-container/).

```text
Máy ảo đầy đủ                    Container Linux thông thường

Ứng dụng A    Ứng dụng B         Ứng dụng A        Ứng dụng B
User space A  User space B       User space A     User space B
Kernel khách A Kernel khách B   [namespace, quyền và giới hạn]
       Máy ảo A / B                  Kernel Linux chung
  Lớp ảo hóa và phần cứng             Phần cứng
```

Sơ đồ lược bỏ công cụ quản lý. Điểm cần nhớ là vị trí của kernel, không phải số lượng hộp được vẽ.

## 2. Máy ảo trên Ubuntu

Một VM có CPU ảo, RAM được cấp, thiết bị lưu trữ và giao diện mạng ảo. Hệ điều hành khách quản lý môi trường riêng của nó. VM phù hợp khi cần thử kernel, quá trình boot hoặc một hệ điều hành khác với host.

Trong hệ sinh thái Ubuntu:

- **KVM** là thành phần kernel hỗ trợ ảo hóa bằng phần cứng.
- **QEMU** cung cấp mô hình máy và thiết bị; có thể kết hợp KVM để tăng tốc thực thi guest.
- **libvirt** cung cấp API và công cụ quản lý tài nguyên ảo hóa.
- **virt-manager** là giao diện đồ họa quản lý VM qua libvirt.

Đây là các tầng phối hợp, không phải bốn tên gọi của cùng một chương trình. [Ubuntu: các công cụ máy ảo](https://ubuntu.com/server/docs/explanation/virtualisation/vm-tools-in-the-ubuntu-space/).

Ví dụ lựa chọn: dùng VM Ubuntu để tập cấu hình bootloader hoặc nâng cấp LTS. Trước khi thực hành, chuẩn bị bản sao lưu và đường truy cập console; không xem môi trường thử nghiệm là lý do bỏ qua khả năng khôi phục.

## 3. Container mang theo gì?

Container thường mang theo ứng dụng, thư viện, công cụ và cấu hình trong **user space**, tức phần chạy ngoài kernel. Nó không khởi động một kernel độc lập như VM đầy đủ.

Có hai cách sử dụng phổ biến:

- **Application container:** đóng gói một dịch vụ hoặc một nhóm tiến trình phục vụ chức năng cụ thể.
- **System container:** có user space giống một hệ thống Linux nhiều dịch vụ hơn, nhưng vẫn dùng kernel của host.

Sự hiện diện của nhiều dịch vụ hoặc một tiến trình init không biến system container thành VM. [Ubuntu: phân loại container](https://ubuntu.com/server/docs/explanation/intro-to/virtualisation/).

**Image** là gói dữ liệu đầu vào để tạo container; **container** là một phiên bản được tạo từ image, có trạng thái chạy hoặc đã dừng. Các thay đổi trong lớp ghi của container không sửa image gốc. Dữ liệu cần giữ lâu phải có phương án lưu trữ và sao lưu riêng. [Docker: image, lớp dữ liệu và container](https://docs.docker.com/learn/content/what-is-a-container/#what-an-image-is).

Ví dụ, container có user space Ubuntu vẫn có thể dùng kernel do một host Linux thuộc bản phân phối khác cung cấp. Khả năng chạy còn phụ thuộc kiến trúc CPU, giao diện kernel và tính năng ứng dụng yêu cầu; tên bản phân phối không bảo đảm tương thích mọi trường hợp.

## 4. Bảng đối chiếu khi quản trị

| Câu hỏi | Máy ảo đầy đủ | Container Linux thông thường |
|---|---|---|
| Có kernel khách riêng? | Có | Không |
| Có chu trình boot hệ điều hành khách? | Có | Khởi chạy tiến trình, không boot kernel riêng |
| Đơn vị quản lý chính? | Máy khách và hệ điều hành khách | Tiến trình, image và cấu hình runtime |
| Khởi động và tài nguyên nền? | Thường nhiều hơn vì có hệ điều hành khách | Thường nhẹ hơn nhờ chia sẻ kernel |
| Thử thay kernel? | Phù hợp | Không thay được kernel đang dùng chỉ bằng đổi image |
| Ranh giới chủ yếu? | Lớp ảo hóa, kernel khách và cấu hình VM | Kernel chung cùng các chính sách cách ly |

Đây là so sánh kiến trúc, không phải kết quả đo hiệu năng hay cam kết an toàn tuyệt đối. [Ubuntu: tổng quan ảo hóa](https://ubuntu.com/server/docs/explanation/intro-to/virtualisation/), [Docker: so sánh VM và container](https://docs.docker.com/learn/content/what-is-a-container/#containers-versus-virtual-machines).

## 5. Kernel xây dựng sự cách ly như thế nào?

Một runtime kết hợp nhiều cơ chế. Mỗi cơ chế trả lời một câu hỏi khác nhau.

### 5.1. Namespace: tiến trình nhìn thấy phạm vi nào?

Namespace tạo cách nhìn riêng đối với một loại tài nguyên hệ thống.

| Loại namespace | Phạm vi được tách |
|---|---|
| PID | Không gian định danh tiến trình |
| Mount | Các điểm gắn hệ thống tệp |
| Network | Thiết bị, ngăn xếp mạng và cổng |
| UTS | Hostname và tên miền NIS |
| IPC | System V IPC và hàng đợi thông điệp POSIX |
| User | UID, GID và phạm vi quyền liên quan |
| Cgroup | Cách nhìn đối với cây cgroup |
| Time | Độ lệch một số đồng hồ như monotonic và boottime |

Không phải runtime luôn tạo đủ mọi loại namespace. Namespace khác nhau cũng không có nghĩa dữ liệu luôn khác nhau: hai mount namespace vẫn có thể được cấu hình để truy cập cùng dữ liệu.

Linux biểu diễn namespace qua các mục trong `/proc/<pid>/ns/`. Chúng hỗ trợ quan sát thành viên namespace; không chứng minh toàn bộ cấu hình bảo mật. [Linux man-pages: namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html).

### 5.2. cgroup: tiến trình được dùng bao nhiêu?

cgroup tổ chức tiến trình theo cây và áp dụng các bộ điều khiển tài nguyên. Trong cgroup v2:

| Giao diện | Ý nghĩa khái quát |
|---|---|
| `cpu.max` | Hạn ngạch thời gian CPU |
| `memory.max` | Giới hạn cứng bộ nhớ được tính cho nhóm |
| `pids.max` | Giới hạn số task, gồm cả thread |
| `io.max` | Giới hạn thông lượng hoặc số thao tác I/O với thiết bị được chỉ định |

Controller phải được hỗ trợ và bật trong cây liên quan. Giới hạn cấp cha tiếp tục ràng buộc cấp con.

**Namespace không tự đặt hạn ngạch; cgroup không tự tạo hệ thống tệp riêng.** Một dịch vụ có namespace riêng nhưng không có giới hạn tài nguyên vẫn có thể gây tranh chấp trên host. [Linux kernel: cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

### 5.3. User namespace: root của phạm vi nào?

UID 0 bên trong một user namespace có thể ánh xạ sang UID không đặc quyền ở namespace bên ngoài. Vì vậy, phải xét cả UID nhìn thấy và ánh xạ quyền, không chỉ nhìn chữ `root`.

Việc một runtime sử dụng namespace cho PID hoặc mạng không có nghĩa nó tự động bật ánh xạ user namespace phù hợp. [Linux man-pages: user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html).

Phân biệt ba lựa chọn:

- **Non-root trong container:** tiến trình ứng dụng không chạy với UID 0.
- **User namespace remapping:** ánh xạ danh tính container sang dải UID/GID khác ở host.
- **Rootless runtime:** với Docker rootless, cả daemon và container chạy không có quyền root trên host, sử dụng user namespace.

Các lựa chọn này có thể bổ sung nhau; `--user` không tự biến Docker daemon thành rootless. [Docker: rootless mode](https://docs.docker.com/engine/security/rootless/).

### 5.4. Quyền, syscall và chính sách truy cập

**Capabilities** chia quyền quản trị truyền thống thành các nhóm quyền nhỏ hơn. Ứng dụng không cần quyền quản trị nên được chạy với tập capability tối thiểu, thay vì chỉ đổi hostname hoặc thư mục làm việc. [Linux man-pages: capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html).

**Seccomp** lọc lời gọi hệ thống, giảm phần giao diện kernel mà tiến trình có thể sử dụng. Nó không tự là một sandbox hoàn chỉnh và không thay thế kiểm soát tệp hay mạng. [Linux kernel: seccomp](https://docs.kernel.org/userspace-api/seccomp_filter.html).

**AppArmor** bổ sung kiểm soát truy cập bắt buộc theo profile, bên cạnh quyền tệp UNIX. Trên Ubuntu, cần kiểm tra profile thực sự được áp dụng và thực thi; cài AppArmor không đồng nghĩa mọi ứng dụng đều đã được bảo vệ bởi profile phù hợp. [Ubuntu: AppArmor](https://ubuntu.com/server/docs/how-to/security/apparmor/).

**no-new-privileges** ngăn tiến trình nhận thêm đặc quyền qua cơ chế thực thi chương trình. Nó không thu hồi mọi quyền đang có, nên vẫn cần non-root và giảm capabilities. [Docker: tùy chọn bảo mật](https://docs.docker.com/reference/cli/docker/container/run/#optional-security-options---security-opt).

## 6. Hiểu đúng ranh giới bảo mật

Container thông thường tin cậy kernel chung. Một lỗi kernel, runtime hoặc cấu hình cấp quyền quá rộng có thể ảnh hưởng ranh giới giữa các workload. Người quản trị host cũng không bị container ngăn truy cập chỉ vì container có namespace riêng.

Các điểm cần rà soát:

- Ai được điều khiển daemon hoặc API quản lý container?
- Có chia sẻ dữ liệu, thiết bị hoặc giao diện quản trị không cần thiết không?
- Có giới hạn tài nguyên và cập nhật các thành phần liên quan không?
- Workload có phù hợp với mức tin cậy của môi trường không?

Quyền điều khiển Docker daemon là quyền nhạy cảm, không phải quyền ứng dụng thông thường. [Docker: tổng quan bảo mật Engine](https://docs.docker.com/engine/security/).

Với mã không tin cậy hoặc các bên thuê có yêu cầu tách biệt cao, nên đánh giá ranh giới VM chuyên dụng, chính sách mạng và quản trị độc lập. Đây là khuyến nghị lựa chọn kiến trúc, không phải bảo đảm VM miễn nhiễm lỗi. Container trong VM là cách kết hợp hai lớp, không phải hai phương án loại trừ nhau.

## 7. Thực hành: quan sát một container hạn quyền

### 7.1. Phạm vi và điều kiện

Chỉ làm trên VM Ubuntu 24.04 LTS dùng cho học tập do bạn sở hữu hoặc được phép quản trị. VM đã được quản trị viên cài Docker Engine, cấu hình cgroup và bật seccomp mặc định. Không thực hiện bài này trên máy sản xuất.

Dùng terminal Bash trong chính VM và Docker Engine của VM đó, không dùng Docker context trỏ tới máy từ xa. Ví dụ dùng `sudo docker` cho daemon rootful đã được cấp phép. Không thêm người dùng vào nhóm quản trị Docker chỉ để bỏ `sudo`.

Bài tập chỉ đọc thông tin của môi trường và ghi một tệp tạm bên trong container. Không chia sẻ thư mục host, không mở cổng, không gắn Docker socket và không kiểm thử vượt ranh giới cách ly.

### 7.2. Ghi nhận môi trường trước khi chạy

```bash
uname -r
readlink /proc/self/ns/pid
readlink /proc/self/ns/mnt
readlink /proc/self/ns/net

sudo docker context show
sudo docker info
```

Xác nhận daemon thuộc đúng VM thực hành và có hỗ trợ các giới hạn cần dùng. Nếu không rõ đích kết nối hoặc thiếu cơ chế bảo vệ, dừng và nhờ người quản trị kiểm tra, không tắt chính sách bảo mật để tiếp tục.

Tải image trước:

```bash
sudo docker pull ubuntu:24.04
```

Thao tác tải cần kết nối registry và dùng dung lượng đĩa VM. Tag là tên tham chiếu có thể được cập nhật; khi cần tái lập nghiêm ngặt, ghi nhận và dùng digest của image đã được phê duyệt.

### 7.3. Chạy một lần, không mạng và không quyền quản trị

```bash
sudo docker run --rm --pull=never \
  --network none \
  --user 10000:10000 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --memory 128m --memory-swap 128m \
  --cpus 0.5 --pids-limit 64 \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777 \
  ubuntu:24.04 sh -eu -c '
    printf "Danh tinh tien trinh:\n"
    id
    printf "\nKernel dang phuc vu:\n"
    uname -r
    printf "\nUser space cua image:\n"
    cat /etc/os-release
    printf "\nNamespace:\n"
    readlink /proc/self/ns/pid
    readlink /proc/self/ns/mnt
    readlink /proc/self/ns/net
    printf "\nDu lieu tam duoc phep ghi:\n"
    printf "hello container\n" > /tmp/lesson-note
    cat /tmp/lesson-note
  '
```

Cú pháp chạy và các cờ quản lý vòng đời, người dùng, root filesystem được mô tả trong [Docker: running containers](https://docs.docker.com/engine/containers/run/).

Ý nghĩa các lớp giới hạn:

- `--user`, `--cap-drop ALL` và `no-new-privileges`: giảm quyền của tiến trình.
- `--read-only`: root filesystem chỉ đọc, nhưng các mount riêng được phép ghi vẫn có thể ghi.
- `--network none`: container chỉ có loopback, không có kết nối mạng thông thường ra ngoài. Việc tải image trước đó là hoạt động của daemon, không phải của tiến trình trong container. [Docker: none network driver](https://docs.docker.com/engine/network/drivers/none/).
- `--memory 128m`: trần bộ nhớ 128 MiB; đặt tổng memory và swap cùng giá trị để không cho container dùng swap.
- `--cpus 0.5`: hạn ngạch tương đương nửa CPU, không ghim vào một lõi và không bảo đảm cấp riêng nửa lõi. [Docker: resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).
- `--pids-limit 64`: giới hạn task trong nhóm; không chỉ đếm tiến trình ứng dụng cấp cao.
- `--tmpfs`: vùng ghi tạm tối đa 16 MiB. Dữ liệu mất khi container kết thúc; tmpfs không phải cam kết dữ liệu không bao giờ chạm đĩa vì còn liên quan cấu hình swap. `noexec` không phải cơ chế chặn mọi hình thức chạy mã. [Docker: tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/).

Ví dụ không thay profile seccomp mặc định. Docker khuyến nghị giữ cơ chế này thay vì vô hiệu hóa để xử lý lỗi ứng dụng. [Docker: seccomp profiles](https://docs.docker.com/engine/security/seccomp/).

### 7.4. Tự đối chiếu kết quả

Các giá trị cụ thể có thể khác nhau, nhưng cần hiểu được:

1. `id` cho UID/GID 10000, không phải root.
2. `uname -r` trong container trùng kernel của VM chạy daemon.
3. `/etc/os-release` mô tả Ubuntu trong image, không xác định kernel khách riêng.
4. Các mã namespace PID, mount và network khác các mã ghi trên VM trước đó với cấu hình bài tập này.
5. Dòng `hello container` được đọc từ vùng tạm được cho phép.
6. Container thoát rồi được xóa nhờ `--rm`; image đã tải vẫn ở lại.

Chỉ so sánh mã namespace giữa các tiến trình trên cùng kernel đang chạy. Không dùng các số đó để so sánh hai máy ảo khác nhau.

Kết quả trên là quan sát kiến trúc, không phải chứng nhận bảo mật hay phép đo hiệu lực của mọi hạn ngạch. Không cần tạo tải lớn, thử leo quyền hoặc truy cập dữ liệu host để hoàn thành bài.

## 8. Chẩn đoán mà không nới lỏng cách ly

| Hiện tượng | Cách hiểu và bước tiếp theo an toàn |
|---|---|
| Không kết nối được daemon | Kiểm tra đúng VM, context và trạng thái dịch vụ với người quản trị |
| Không tải được image | Kiểm tra quyền truy cập registry và kết nối ở bước tải; không bỏ `--network none` trong bước chạy |
| Không ghi được vào đường dẫn khác | Có thể đúng thiết kế chỉ đọc hoặc do quyền UNIX; dùng đúng vùng tạm đã cho phép |
| Runtime cảnh báo thiếu controller | Không coi giới hạn đã có hiệu lực; kiểm tra cấu hình host trước |
| Ứng dụng báo bị từ chối thao tác | Đối chiếu log và nhu cầu thực tế; không xử lý bằng cách cấp toàn quyền |
| `uname` khác kết quả trên terminal | Trước hết kiểm tra daemon có chạy từ xa hoặc trong VM khác không |

Bảng là quy trình suy luận cho tình huống thực hành, không kết luận nguyên nhân chỉ từ một thông báo. Chỉ đọc log thuộc môi trường được phép quản trị; khi nhờ hỗ trợ, loại bỏ token và dữ liệu riêng tư.

## 9. Chọn môi trường cho bài tập quản trị Linux

Các đề xuất sau dựa trên ranh giới kernel và phạm vi thay đổi cần thử:

| Mục tiêu | Lựa chọn ưu tiên | Lý do |
|---|---|---|
| So sánh quá trình boot hoặc kernel của các bản phân phối | VM | Mỗi guest có kernel và chu trình khởi động riêng |
| Thực hành nâng cấp Ubuntu LTS hoàn chỉnh | VM có phương án khôi phục | Bao gồm kernel, boot và dịch vụ hệ thống |
| Đóng gói ứng dụng với phiên bản thư viện khác nhau | Container | Tách user space, thuận tiện tạo lại môi trường |
| Thử thay đổi Netplan của một máy chủ | VM có console | Tránh nhầm cấu hình mạng container với cấu hình host |
| Nhiều dịch vụ cùng mức tin cậy trong một VM | Container trong VM | Kết hợp đóng gói ứng dụng và ranh giới máy khách |

Cài gói bằng APT trong container chủ yếu thay đổi user space của container. Không suy ra rằng kernel host đã được cập nhật. Tương tự, việc một công cụ quản trị chạy được trong VM không bảo đảm nó hoạt động giống hệt trong application container tối giản.

## 10. Kiểm tra mức hiểu

**Câu hỏi**

1. Hai container có tệp `/etc/os-release` khác nhau thì có chắc dùng kernel khác nhau không?
2. Đổi hostname có ngăn dịch vụ dùng hết RAM không?
3. Chạy ứng dụng với UID 10000 có đồng nghĩa runtime là rootless không?
4. Muốn thử kernel mới trước khi áp dụng cho máy chủ, nên chọn gì?

**Tự đối chiếu**

1. Không. Tệp này mô tả user space; container thông thường dùng kernel của host chạy nó.
2. Không. Hostname thuộc phạm vi UTS; tài nguyên cần giới hạn bằng cơ chế như cgroup.
3. Không. Danh tính ứng dụng và đặc quyền của daemon là hai vấn đề riêng.
4. VM thử nghiệm có kernel khách riêng, kèm kế hoạch kiểm tra và khôi phục.

## Tóm tắt

- VM đầy đủ có kernel khách riêng; container Linux thông thường dùng kernel chung.
- Namespace tách phạm vi nhìn thấy, cgroup kiểm soát tài nguyên, các lớp quyền và chính sách truy cập giảm thao tác được phép.
- Image không phải VM, non-root không đồng nghĩa rootless, và cách ly không đồng nghĩa an toàn tuyệt đối.
- Chọn công cụ theo thay đổi cần thực hiện và mức tin cậy, không chỉ theo tốc độ khởi động.
