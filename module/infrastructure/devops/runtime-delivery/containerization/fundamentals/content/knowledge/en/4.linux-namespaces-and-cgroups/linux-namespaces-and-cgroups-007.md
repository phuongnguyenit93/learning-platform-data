# User namespace và ánh xạ UID hoặc GID giữa container với host

Linux user namespace tạo một phạm vi định danh user và group riêng cho tiến trình. Một tiến trình có thể nhìn thấy UID 0 và có quyền quản trị trong user namespace của nó, trong khi trên host tiến trình đó vẫn chạy dưới một UID không đặc quyền. Cơ chế ánh xạ UID/GID nối các định danh bên trong namespace với định danh ở namespace cha, thường là user namespace ban đầu của host.

Đây là một lớp cô lập quan trọng của container. Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. User namespace giúp hiểu vì sao quyền root bên trong container không nhất thiết là quyền root trên host, và vì sao quyền sở hữu file trên volume có thể khác nhau giữa hai môi trường.

## 1. User namespace giải quyết vấn đề gì?

Trên Linux, mỗi tiến trình có UID và GID dùng trong kiểm tra quyền truy cập tài nguyên. Trong mô hình truyền thống, UID 0 là root và có quyền đặc biệt trên hệ thống. Nếu container dùng trực tiếp cùng không gian định danh với host, tiến trình chạy bằng UID 0 trong container cũng có thể là UID 0 trên host, trừ khi các cơ chế khác giới hạn quyền của nó.

User namespace tạo một không gian định danh riêng. Các UID và GID trong namespace con được ánh xạ sang UID/GID trong namespace cha. Nhờ vậy, container có thể chạy tiến trình với UID 0 bên trong nhưng host nhìn tiến trình đó dưới một UID khác, thường là UID không đặc quyền.

Ví dụ khái quát:

~~~text
Trong container (user namespace con)       Trên host (namespace cha)
UID 0  ---------------------------------->  UID 100000
UID 1  ---------------------------------->  UID 100001
UID 2  ---------------------------------->  UID 100002
...
~~~

Ánh xạ trong ví dụ cho thấy UID 0 bên trong container tương ứng UID 100000 ở host. Con số 100000 chỉ là giá trị minh họa; hệ thống thực tế lấy dải UID được cấp hoặc cấu hình bởi quản trị viên.

User namespace cũng tạo phạm vi cho các capability của Linux. Một tiến trình có thể có capability trong user namespace con mà không có capability tương ứng trong namespace cha. Vì thế, quyền quản trị trong namespace con bị giới hạn theo phạm vi tài nguyên và namespace mà nó quản lý; nó không tự động trở thành quyền quản trị host.

## 2. UID, GID và ba cột trong uid_map/gid_map

UID (User Identifier) định danh user; GID (Group Identifier) định danh group. Kernel dùng các giá trị số này trong nhiều phép kiểm tra quyền. Tên user và group mà lệnh như id hiển thị được tra cứu từ cơ sở dữ liệu tên trên hệ thống, nhưng kernel chủ yếu xử lý định danh số.

Mỗi user namespace có hai tệp quan trọng trong procfs:

- **/proc/<pid>/uid_map** mô tả ánh xạ UID của tiến trình.
- **/proc/<pid>/gid_map** mô tả ánh xạ GID của tiến trình.

Mỗi dòng trong map có ba cột:

~~~text
ID_bên_trong_namespace  ID_trong_namespace_cha  độ_dài_dải
~~~

Ví dụ:

~~~text
0 100000 65536
~~~

Dòng này có nghĩa:

- UID 0 bên trong namespace con ánh xạ đến UID 100000 trong namespace cha.
- UID 1 bên trong namespace con ánh xạ đến UID 100001.
- Tiếp tục theo thứ tự cho đến UID 65535 bên trong, tương ứng UID 165535 bên ngoài.
- Độ dài 65536 là số lượng ID trong dải, không phải UID cuối cùng.

Quy tắc tương tự áp dụng cho GID trong gid_map. Mỗi map có thể có nhiều dòng để ánh xạ các dải không liên tục. Các dải không được chồng lấn theo những quy tắc của kernel; một ID không có ánh xạ sẽ không được chuyển đổi thành một ID host hợp lệ qua map đó.

Các giá trị ở cột thứ hai được biểu diễn theo namespace cha của namespace đang xét. Với namespace con trực tiếp của host, namespace cha thường là user namespace ban đầu. Với namespace lồng nhau, cột này chỉ namespace cha trực tiếp, không nhất thiết là host ban đầu.

### 2.1. Đọc map của tiến trình hiện tại

Có thể xem ánh xạ của shell hiện tại bằng:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/setgroups
id
~~~

Đường dẫn /proc/self trỏ đến tiến trình đang chạy lệnh đọc. Nếu shell nằm trong user namespace mới, nội dung map cho biết định danh bên trong được nối với namespace cha như thế nào. Tệp setgroups có thể hiển thị trạng thái cho phép hoặc từ chối syscall thay đổi group trong namespace đó.

Khi điều tra một container, có thể đọc map từ tiến trình bên trong container hoặc từ host thông qua PID tương ứng. Cần nhớ rằng cách nhìn và quyền đọc procfs phụ thuộc mount namespace, procfs và quyền của người quan sát.

### 2.2. ID không được ánh xạ

Một namespace không nhất thiết ánh xạ mọi UID/GID có thể tồn tại. Nếu một tiến trình hoặc file sử dụng ID không có trong map, kernel không thể biểu diễn ID đó như một ID tương ứng trong namespace đang quan sát. Một số công cụ hiển thị giá trị overflow UID/GID, thường là 65534, nhưng cách hiển thị còn phụ thuộc cấu hình và ngữ cảnh.

Điều này có thể gây nhầm lẫn khi xem owner của file. Một file có thể mang UID số hợp lệ trên host nhưng không có ánh xạ trong namespace container, nên tên owner bên trong container có thể hiện thành nobody hoặc một giá trị overflow. Đây không nhất thiết là file bị hỏng; có thể đơn giản là ID nằm ngoài phạm vi ánh xạ.

## 3. User namespace và capability

Linux capabilities chia một phần quyền quản trị truyền thống của root thành các quyền nhỏ hơn, ví dụ quản lý mạng, mount, thay đổi owner hoặc quản lý tiến trình. User namespace làm cho phạm vi của một số capability gắn với namespace thay vì áp dụng toàn hệ thống.

Tiến trình có thể có capability trong user namespace mà nó thuộc về. Capability đó có thể cho phép quản lý các namespace con hoặc tài nguyên được sở hữu bởi user namespace tương ứng, tùy loại thao tác và các ràng buộc của kernel. Nó không mặc nhiên cấp quyền trên tài nguyên thuộc namespace cha.

Ví dụ, tiến trình có UID 0 trong user namespace con có thể có tập capability đầy đủ trong namespace con. Tuy nhiên, tiến trình đó vẫn không có quyền tùy ý thay đổi file host thuộc UID 0 hoặc thực hiện mọi thao tác quản trị trên host. Những thao tác cần quyền trong user namespace ban đầu vẫn phải đáp ứng kiểm tra quyền ở phạm vi đó.

User namespace là một lớp trong mô hình phòng thủ. Nó không thay thế việc cấu hình seccomp, Linux capabilities, LSM như AppArmor/SELinux, giới hạn tài nguyên bằng cgroups và quản lý mount. Một container có user namespace vẫn cần các ranh giới bảo mật khác phù hợp với workload.

## 4. Cách Docker ánh xạ UID/GID

Docker có hai mô hình thường được nhắc đến khi nói về user namespace: user namespace remapping của daemon rootful và Docker rootless mode. Cả hai đều sử dụng ánh xạ định danh, nhưng vị trí daemon chạy và phạm vi quyền khác nhau.

### 4.1. User namespace remapping trên daemon rootful

Trong chế độ user namespace remapping, Docker daemon vẫn chạy với quyền root trên host, nhưng các tiến trình trong container được ánh xạ sang một dải UID/GID không đặc quyền. UID 0 trong container vì vậy không còn tương ứng UID 0 của host.

Quản trị viên có thể cấu hình remapping trong file cấu hình daemon, ví dụ:

~~~json
{
  "userns-remap": "default"
}
~~~

Với giá trị default, Docker thường sử dụng tài khoản remap chuyên dụng như dockremap và các dải subordinate UID/GID được khai báo cho tài khoản đó. Cấu hình cụ thể và cách Docker chuẩn bị thư mục dữ liệu phụ thuộc phiên bản và hệ thống.

Các file /etc/subuid và /etc/subgid thường chứa dải ID được ủy quyền. Một dòng có dạng:

~~~text
tên_tài_khoản:UID_bắt_đầu:số_lượng
~~~

Ví dụ minh họa:

~~~text
dockremap:231072:65536
~~~

Dòng này cấp một dải 65536 UID bắt đầu từ 231072 cho tài khoản dockremap. /etc/subgid khai báo dải GID tương tự. Docker có thể dùng các dải này để xây dựng ánh xạ cho container. Không sao chép giá trị ví dụ vào host mà chưa kiểm tra các dải đã được cấp và chưa bị dùng bởi tài khoản khác.

Trong một map minh họa, container có thể có UID 0..65535 được ánh xạ sang host UID 231072..296607. UID 0 bên trong container vì thế không phải UID 0 của host.

Khi bật remapping trên daemon đang có workload, cần lập kế hoạch cho dữ liệu và storage. Quyền sở hữu các thư mục Docker, volume và bind mount có thể cần điều chỉnh; một số storage driver hoặc tính năng có hạn chế tương thích. Thay đổi cấu hình daemon cũng thường yêu cầu khởi động lại dịch vụ và có thể ảnh hưởng container đang chạy. Hãy thử nghiệm, sao lưu và lên lịch bảo trì trước khi áp dụng.

### 4.2. Docker rootless mode

Trong rootless mode, cả Docker daemon và container chạy dưới một tài khoản người dùng không đặc quyền. User namespace giúp daemon và container có thể sử dụng UID 0 bên trong namespace mà không cần daemon chạy bằng root của host.

Một kiểu ánh xạ thường gặp trong rootless mode là:

| ID trong container | ID trên host | Ý nghĩa |
|---|---:|---|
| UID 0 | UID của người chạy Docker, ví dụ 1000 | Root bên trong được ánh xạ về user host |
| UID 1..65536 | Dải subordinate UID, ví dụ 100000..165535 | Các ID bổ sung được ánh xạ vào dải được cấp |
| GID 0 | GID của người chạy Docker, ví dụ 1000 | Group root bên trong được ánh xạ về group host |
| GID 1..65536 | Dải subordinate GID tương ứng | Các group bổ sung được ánh xạ vào dải được cấp |

Các giá trị trong bảng chỉ minh họa. Số lượng ID và dải thực tế phụ thuộc /etc/subuid, /etc/subgid, cấu hình runtime và phiên bản phần mềm. Một số triển khai có thể chia map thành nhiều đoạn.

Rootless mode giúp giới hạn hậu quả nếu daemon hoặc container bị xâm nhập: quyền cao nhất của daemon bị ràng buộc bởi tài khoản host đã khởi chạy nó. Tuy vậy, tiến trình điều khiển daemon vẫn có thể đọc hoặc sửa dữ liệu mà user đó truy cập, sử dụng tài nguyên của user và gây ảnh hưởng đến workload khác trong cùng daemon. Rootless không loại bỏ nhu cầu bảo vệ socket, secret, volume và dữ liệu.

### 4.3. So sánh userns-remap và rootless

| Khía cạnh | User namespace remapping | Rootless Docker |
|---|---|---|
| Quyền của daemon | Daemon vẫn chạy root trên host | Daemon chạy dưới user không đặc quyền |
| Ánh xạ container | UID/GID container ánh xạ sang dải không đặc quyền | UID/GID container ánh xạ về user và dải subordinate của user |
| Phạm vi giảm đặc quyền | Giảm quyền của tiến trình container so với host | Giảm đặc quyền của cả daemon và container |
| Quản trị | Cấu hình daemon và dải remap chuyên dụng | Cấu hình user, subordinate IDs và dịch vụ rootless |
| Tác động đến tài nguyên | Cần xem xét ownership của Docker data root, volume và bind mount | Tài nguyên daemon nằm trong phạm vi user rootless; vẫn cần xử lý quyền dữ liệu |

Hai mô hình có thể giúp giảm rủi ro nhưng không thay thế kiểm soát truy cập API, phân tách workload, cập nhật kernel và cấu hình bảo mật khác. Khi chọn mô hình, cần kiểm tra yêu cầu mạng, storage, cgroup, cổng đặc quyền và workload hiện có.

## 5. Ánh xạ UID/GID ảnh hưởng đến filesystem như thế nào?

Kernel kiểm tra quyền file dựa trên UID/GID số. Khi container truy cập một file trên bind mount hoặc volume, quyền sở hữu được diễn giải qua user namespace của tiến trình. Một file thuộc UID 1000 trên host có thể được nhìn thấy dưới một ID khác trong container nếu map tương ứng quy định như vậy; ngược lại, UID 0 bên trong container có thể được host nhìn thấy dưới UID subordinate hoặc UID của user rootless.

Điều này ảnh hưởng đến:

- **File được tạo từ container:** host có thể hiển thị owner là UID subordinate thay vì UID 0.
- **Bind mount:** tiến trình trong container chỉ có thể truy cập file theo quyền host và cách ID được ánh xạ; việc thấy UID 0 trong container không tự động vượt qua quyền của host.
- **Volume:** dữ liệu cũ có thể mang owner theo map trước đây; thay đổi remap có thể làm dữ liệu không truy cập được cho container mới.
- **Chown:** yêu cầu đổi owner sang UID/GID không được ánh xạ có thể thất bại hoặc không tạo ra kết quả như mong đợi.
- **ACL và file capabilities:** các metadata này cũng chịu ảnh hưởng từ quyền và phạm vi namespace; cần kiểm tra hành vi trên filesystem và kernel cụ thể.

Ví dụ: container dùng map **0 231072 65536**. Khi tiến trình bên trong tạo file với UID 0, host có thể thấy file thuộc UID 231072. Nếu quản trị viên nhìn file bằng **ls -ln**, con số này là điều được mong đợi theo map.

### 5.1. Ví dụ bind mount và quyền truy cập

Giả sử thư mục host /srv/app-data thuộc UID/GID 1000:1000 và được mount vào /data trong container. Nếu user namespace của container không ánh xạ UID/GID 1000 theo cách phù hợp, tiến trình có thể không ghi được dữ liệu, dù trong container tiến trình hiển thị là root.

Khi gặp lỗi, hãy kiểm tra cả hai phía:

~~~bash
# Trên host
stat -c '%u:%g %a %n' /srv/app-data

# Trong container
id
stat -c '%u:%g %a %n' /data
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Kết quả giúp xác định owner số, mode và ánh xạ đang có. Không nên giải quyết lỗi bằng cách cấp quyền ghi cho mọi người hoặc đổi owner đệ quy ngay lập tức. Trước hết xác định UID/GID mà ứng dụng thực sự chạy, map của container và chính sách chia sẻ dữ liệu.

### 5.2. Chọn UID ứng dụng trong container

Một image có thể khai báo user không phải root bằng chỉ thị USER trong Dockerfile hoặc khi chạy container có thể chọn user cụ thể. Điều này giúp giảm quyền của tiến trình ứng dụng bên trong container.

Tuy nhiên, chọn UID bằng USER hoặc tùy chọn --user khác với việc bật user namespace. USER chọn danh tính tiến trình trong môi trường container; user namespace xác định cách danh tính đó được ánh xạ sang namespace cha. Hai cơ chế có thể kết hợp:

- User namespace giới hạn định danh và phạm vi capability của container so với host.
- UID/GID ứng dụng không phải root giảm quyền của tiến trình trong container.
- Quyền filesystem, volume và bind mount cần được cấu hình để UID/GID ứng dụng truy cập đúng dữ liệu.

Nếu image chạy ứng dụng bằng UID 10001, hãy bảo đảm thư mục ứng dụng và dữ liệu có quyền phù hợp cho UID đó. Đừng giả định rằng UID 10001 trong container cũng là UID 10001 trên host khi có remapping.

## 6. Cách tạo và quan sát user namespace trên Linux

Trên Linux hỗ trợ user namespace và cho phép user hiện tại tạo namespace không đặc quyền, công cụ unshare có thể minh họa việc ánh xạ user hiện tại thành root bên trong namespace mới:

~~~bash
unshare --user --map-root-user sh
~~~

Trong shell mới, chạy:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/setgroups
~~~

Lệnh --map-root-user yêu cầu công cụ ánh xạ user hiện tại thành UID 0 bên trong user namespace mới. Kết quả cụ thể của GID và trạng thái setgroups phụ thuộc cách util-linux thiết lập namespace và kernel. Hãy đọc map thực tế thay vì suy ra chỉ từ dòng lệnh.

Khi thoát shell namespace, quay lại môi trường ban đầu:

~~~bash
exit
~~~

Nếu lệnh thất bại, nguyên nhân có thể là kernel hoặc bản phân phối vô hiệu hóa user namespace không đặc quyền, giới hạn số namespace, thiếu tính năng của công cụ hoặc chính sách bảo mật của môi trường chạy. Trong container lồng nhau, runtime bên ngoài cũng có thể không cho phép tạo user namespace mới.

## 7. Quy trình ánh xạ và các ràng buộc kernel

Một tiến trình tạo user namespace mới sẽ có map ban đầu chưa hoàn chỉnh. Tiến trình hoặc helper có đủ quyền phải thiết lập uid_map và gid_map trước khi các ID mong muốn có thể được sử dụng đầy đủ.

Để thiết lập map, kernel áp dụng các ràng buộc nhằm ngăn tiến trình tự nhận một UID/GID tùy ý trong namespace cha:

- Tiến trình ghi map phải đáp ứng các yêu cầu capability trong user namespace cha và các điều kiện về quan hệ tiến trình.
- Với user không đặc quyền, các helper như newuidmap và newgidmap có thể xác minh dải ID được ủy quyền rồi ghi map thay mặt tiến trình.
- Dải subordinate UID/GID thường được khai báo trong /etc/subuid và /etc/subgid; mỗi tài khoản chỉ nên được cấp dải không chồng lấn theo chính sách hệ thống.
- Việc ghi gid_map của tiến trình không đặc quyền thường cần ghi deny vào /proc/<pid>/setgroups trước. Một khi đã ghi deny, tiến trình trong user namespace đó không thể dùng syscall setgroups() để thay đổi group bổ sung.

Ví dụ về các helper có thể được dùng bởi công cụ tạo namespace:

~~~bash
newuidmap <pid> <inside-id> <outside-id> <count>
newgidmap <pid> <inside-id> <outside-id> <count>
~~~

Đây là cú pháp khái quát để giải thích vai trò của helper; các giá trị phải khớp tiến trình và dải ID được cấp. Không chạy lệnh với PID hoặc dải tùy ý. Công cụ quản lý container thường tự thiết lập map và gọi helper khi cần.

### 7.1. Subordinate UID/GID không phải tài khoản đăng nhập

Các dải subordinate IDs là những ID host được ủy quyền cho user namespace mapping. Chúng không nhất thiết tương ứng với các user/group có tên hoặc tài khoản có thể đăng nhập. Mục đích của chúng là cung cấp đủ định danh số để nhiều user bên trong container có thể được ánh xạ mà không cần tạo hàng chục nghìn tài khoản host.

Ví dụ:

~~~text
# /etc/subuid
alice:100000:65536

# /etc/subgid
alice:100000:65536
~~~

Ví dụ trên cấp cho tài khoản alice một dải UID và một dải GID bắt đầu từ 100000, mỗi dải dài 65536. Trong triển khai thực tế, cần kiểm tra dải đã được phân bổ duy nhất, helper có quyền phù hợp và runtime đang sử dụng đúng tài khoản.

## 8. Những tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Không tạo được user namespace | Kernel hoặc chính sách hệ thống chặn namespace không đặc quyền | Kiểm tra chính sách kernel, giới hạn namespace và runtime bên ngoài |
| newuidmap hoặc newgidmap thất bại | Thiếu helper, helper không có quyền cần thiết hoặc dải chưa được cấp | Kiểm tra cài đặt helper và /etc/subuid, /etc/subgid |
| Không ghi được gid_map | Chưa xử lý setgroups hoặc không đáp ứng điều kiện kernel | Kiểm tra /proc/<pid>/setgroups và quyền của tiến trình |
| Container root không ghi được bind mount | UID/GID host và container không khớp map hoặc quyền file không cho phép | So sánh stat, id, uid_map và gid_map |
| File hiện owner là 65534 hoặc nobody | ID file không có ánh xạ trong namespace đang quan sát | Kiểm tra map và owner số trên host |
| Sau khi bật remap, volume cũ không truy cập được | Ownership dữ liệu không phù hợp với dải map mới | Xem lại owner số, storage driver và kế hoạch di chuyển dữ liệu |
| Rootless daemon không chạy | Thiếu subordinate IDs, cấu hình user namespace, cgroup hoặc điều kiện runtime | Kiểm tra log dịch vụ rootless và cấu hình user |

Không nên xử lý lỗi ánh xạ bằng cách chạy mọi container với --privileged hoặc tắt user namespace. Các cách đó có thể làm suy yếu ranh giới cô lập mà hệ thống đang cố thiết lập. Hãy tìm nguyên nhân từ map, ownership và điều kiện kernel trước.

## 9. Thực hành kiểm tra một container có user namespace

Một bài thực hành có thể thực hiện trên host Linux thử nghiệm:

1. Ghi nhận UID/GID của tài khoản host bằng id.
2. Kiểm tra Docker context và xác định daemon đang chạy rootful hay rootless.
3. Nếu được cấu hình, chạy một container thử nghiệm và đọc uid_map, gid_map từ tiến trình trong container.
4. Tạo một file thử nghiệm trong thư mục dữ liệu được mount; xem owner số từ bên trong container và trên host.
5. Đối chiếu owner với từng dòng map để xác định ID container tương ứng với ID host nào.
6. Thử chạy ứng dụng bằng UID không phải root và xác nhận quyền truy cập thư mục dữ liệu.
7. Ghi nhận kết quả trước khi thay đổi cấu hình remap hoặc dải subordinate IDs.

Ví dụ lệnh quan sát trong một container đang chạy:

~~~bash
docker exec ten-container sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map; stat -c "%u:%g %n" /data'
~~~

Trên host, kiểm tra file được tạo trong thư mục bind mount bằng stat -c '%u:%g %n'. So sánh hai kết quả sẽ cho thấy host và container đang nhìn cùng một đối tượng qua hai không gian định danh khác nhau như thế nào. Đường dẫn /data trong ví dụ cần tồn tại và được mount vào container.

## 10. Nguyên tắc thiết kế và vận hành

Khi triển khai container, cần xem UID/GID là một phần của hợp đồng giữa image, runtime, host và storage. Chọn UID ứng dụng có chủ đích, cấp subordinate IDs theo chính sách, bật user namespace khi phù hợp và kiểm tra ownership của volume trước khi triển khai.

Một cấu hình tốt nên đáp ứng các điểm sau:

- UID 0 bên trong container được ánh xạ đến một ID không đặc quyền trên host khi dùng remapping hoặc rootless.
- Dải subordinate UID/GID được quản lý tập trung, không chồng lấn và chỉ cấp cho tài khoản cần thiết.
- Tiến trình ứng dụng chạy bằng UID/GID tối thiểu cần thiết.
- Bind mount và volume có ownership, mode và ACL phù hợp với ánh xạ đang dùng.
- Quy trình backup, restore và di chuyển dữ liệu hiểu được các ID số trên host.
- Capability, seccomp, AppArmor/SELinux, namespaces và cgroups được cấu hình như các lớp bảo vệ phối hợp.
- Thay đổi user namespace remapping được thử nghiệm trước và có kế hoạch cho dữ liệu hiện hữu.

User namespace giúp tách định danh và phạm vi capability giữa container với host. Ánh xạ UID/GID giải thích vì sao root trong container có thể xuất hiện dưới một UID subordinate trên host, đồng thời giúp chẩn đoán những vấn đề ownership trên bind mount và volume. Khi hiểu rõ map, dải subordinate IDs và các giới hạn của kernel, người vận hành có thể triển khai container với quyền tối thiểu và bảo vệ host tốt hơn.
