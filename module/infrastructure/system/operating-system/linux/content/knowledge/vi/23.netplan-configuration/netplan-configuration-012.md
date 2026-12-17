# Phối hợp Netplan với cloud-init và tránh cấu hình bị ghi đè

## 1. Vấn đề cần giải quyết

Trên một Ubuntu VM, bạn sửa IP trong `/etc/netplan/50-cloud-init.yaml`, chạy Netplan và thấy mạng hoạt động. Sau một lần khởi động hoặc tái tạo instance, tệp lại chứa cấu hình cũ.

Một cách xử lý thường gặp là tiếp tục sửa tệp, đổi tên thành `99-local.yaml` hoặc khóa tệp không cho ghi. Các cách đó chưa trả lời câu hỏi quan trọng: **thành phần nào được quyền tạo cấu hình mạng và nguồn mong muốn nằm ở đâu?**

Bài này giúp bạn:

1. Phân biệt datasource, cloud-init, Netplan, backend và trạng thái mạng đang chạy.
2. Nhận diện tệp được sinh tự động mà không suy diễn chỉ từ tên tệp.
3. Giải thích vì sao một cấu hình có thể bị tạo lại hoặc hợp nhất ngoài dự kiến.
4. Chọn giữa giữ cloud-init quản lý mạng và chuyển quyền quản lý mạng sang cấu hình local.
5. Vô hiệu hóa riêng khả năng cấu hình mạng của cloud-init khi thiết kế thực sự yêu cầu.
6. Kiểm tra nguồn, backup, generate, áp thử và hoàn nguyên trên VM riêng.
7. Kiểm chứng cả hoạt động tức thời lẫn tính bền vững sau boot được kiểm soát.

Môi trường minh họa là Ubuntu dùng Netplan. Bài không mặc định mọi Ubuntu đều có cloud-init, mọi cloud đều dùng cùng datasource, hoặc mọi phiên bản cloud-init hỗ trợ giống tài liệu mới nhất.

Phần thực hành ghi chỉ áp dụng cho VM lab dùng riêng, có console và snapshot. Không thay địa chỉ do cloud provider cấp, không đổi metadata instance và không chạy lại toàn bộ cloud-init trên một máy đang phục vụ công việc.

## 2. Ai tạo gì trong chuỗi cấu hình mạng?

### 2.1. Sơ đồ vai trò

~~~text
Nguồn hạ tầng:
  cloud metadata / config drive / seed NoCloud / cấu hình image
                         |
                         v
cloud-init chọn cấu hình mạng theo datasource và policy
                         |
                         v
Tệp Netplan nguồn trên Ubuntu
  ví dụ: /etc/netplan/50-cloud-init.yaml
                         |
                         v
Netplan đọc và hợp nhất các nguồn YAML
                         |
                         v
Netplan sinh cấu hình cho backend
                         |
                         v
systemd-networkd hoặc NetworkManager quản lý link
                         |
                         v
Address / route / DHCP / trạng thái kernel và resolver
~~~

Ngoài chuỗi đó còn có thể có hệ thống cấu hình, công cụ quản lý VM hoặc thao tác GUI ghi nguồn cấu hình. Khi tìm nguyên nhân bị ghi đè, cần tìm mọi thành phần có quyền ghi thực tế, không chỉ cloud-init.

### 2.2. Bảng trách nhiệm

| Thành phần | Vai trò chính trong bài | Không được suy ra |
|---|---|---|
| Datasource | Cung cấp dữ liệu/định danh instance và thông tin mạng tùy nền tảng | Mọi dữ liệu đều có thể sửa bằng một tệp local |
| cloud-init | Xử lý khởi tạo và có thể render cấu hình mạng | Luôn là daemon giữ link hoạt động |
| Netplan | Đọc YAML, hợp nhất và sinh cấu hình backend | Tự là DHCP client hoặc kernel routing engine |
| networkd/NetworkManager | Quản lý kết nối theo cấu hình/backend | Tự biết yêu cầu mong muốn trên cloud portal |
| Kernel networking | Giữ address, route và xử lý packet | Runtime luôn bằng nội dung YAML hiện trên đĩa |
| Resolver | Xử lý cấu hình/phân luồng DNS theo dịch vụ đang dùng | DNS đúng chỉ vì đã có default route |

Nếu xóa một địa chỉ bằng lệnh runtime, backend có thể cấp lại. Nếu sửa cấu hình backend do Netplan sinh, Netplan có thể tạo lại. Nếu sửa tệp Netplan do cloud-init sinh, nguồn cloud-init vẫn có thể tạo lại nội dung theo vòng đời của nó.

Giải quyết độ bền vững thường bắt đầu ở nguồn được quản lý, không bắt đầu bằng việc tranh quyền ghi với đầu ra của một generator.

### 2.3. Hai nghĩa của renderer

Từ renderer xuất hiện ở hai tầng:

- Ở cloud-init: renderer đầu ra có thể là Netplan hoặc định dạng hệ điều hành khác.
- Trong YAML Netplan: `renderer: networkd` hoặc `renderer: NetworkManager` chỉ backend sẽ quản lý mạng.

Vì vậy “cloud-init render ra Netplan” không có nghĩa backend cũng tên cloud-init. Một VM có thể nhận cấu hình từ cloud-init, lưu YAML Netplan và chạy link bằng networkd.

Bài không đổi renderer trong khi chuyển quyền quản lý nguồn. Trộn hai thay đổi này làm khó xác định nguyên nhân khi mất mạng.

## 3. Ba dạng YAML nhìn giống nhau nhưng ở những tầng khác nhau

### 3.1. Tệp Netplan local

Ví dụ một tệp nguồn Netplan:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
~~~

Tệp này thường nằm dưới một thư mục nguồn Netplan, với đuôi `.yaml`. Nó mô tả mạng cho Netplan, không phải chính sách tắt/bật cloud-init.

### 3.2. Network-config của datasource NoCloud

Một tệp tên `network-config` của seed NoCloud dùng nội dung network config tương ứng, ví dụ:

~~~yaml
version: 2
ethernets:
  enp1s0:
    dhcp4: true
~~~

Trong ví dụ nguồn NoCloud này, không bọc thêm `network:` ở ngoài. Đó là ranh giới đầu vào khác với tệp `/etc/netplan/*.yaml`.

Một seed NoCloud có các thành phần như `meta-data`, `user-data` và tùy chọn `network-config`. Tên, cấu trúc và phương thức cung cấp phải theo datasource đang dùng. Không chép nguyên tệp Netplan sang một ô user-data chỉ vì cả hai đều là YAML. Xem [cloud-init: NoCloud](https://docs.cloud-init.io/en/latest/reference/datasources/nocloud.html).

Cloud-init hỗ trợ network config v1/v2 với phạm vi phụ thuộc môi trường; khi dùng Netplan còn có hành vi chuyển tiếp cấu hình phù hợp. Không mặc định mọi khóa Netplan đều tương thích với mọi renderer cloud-init hoặc bản cloud-init cũ. Xem [Networking Config Version 2](https://docs.cloud-init.io/en/latest/reference/network-config-format-v2.html).

### 3.3. Cấu hình hệ thống của cloud-init

Một drop-in hệ thống có thể chứa:

~~~yaml
network:
  config: disabled
~~~

Nếu dùng để tắt riêng cloud-init network configuration, nó thuộc `/etc/cloud/cloud.cfg.d/*.cfg`, không thuộc `/etc/netplan`.

So sánh:

| Nội dung | Nơi dùng điển hình | Được đọc bởi |
|---|---|---|
| `network: version: 2 ...` theo cấu trúc Netplan | `/etc/netplan/60-local-network.yaml` | Netplan |
| `version: 2 ...` của seed network-config | Nguồn `network-config` của NoCloud | cloud-init/datasource |
| `network: config: disabled` | Cloud-init system drop-in `.cfg` | cloud-init |
| `#cloud-config` cùng user-data | Kênh user-data theo nền tảng | Cloud-init cloud-config processing |

Không đưa `config: disabled` vào một definition Netplan rồi kỳ vọng cloud-init ngừng sinh tệp. Cũng không đưa nguyên tệp Netplan vào cloud-init system config mà bỏ qua schema của tầng đó.

### 3.4. User-data không phải kênh mạng sớm thay thế datasource

Cơ chế chọn network configuration của cloud-init có quy tắc riêng; không áp dụng máy móc mọi quy tắc ưu tiên user-data vào cấu hình mạng.

Viết `network: ...` trong user-data không tự biến nó thành cấu hình mạng đầu vào đúng kênh. Một script `write_files`/`runcmd` có thể ghi tệp vào thời điểm khác, nhưng điều đó tạo thêm tác nhân thay đổi, có thể quá muộn hoặc xung đột với mạng đã dùng để khởi tạo.

Nếu muốn hạ tầng quản lý mạng, dùng kênh network config mà nền tảng/datasource hỗ trợ. Nếu muốn local quản lý, chuyển quyền có chủ đích và có khôi phục. Không dùng một script cuối boot để liên tục sửa lại đầu ra cloud-init.

## 4. Nguồn cấu hình và vòng đời cloud-init

### 4.1. Ưu tiên nguồn mạng khác với thứ tự tệp Netplan

Tài liệu cloud-init mô tả nguồn network configuration theo mức ưu tiên tăng dần:

~~~text
Datasource
  < System config của cloud-init
  < Kernel command line cho network configuration
~~~

Ngoài việc chọn nguồn, có các cơ chế disable và các hành vi phụ thuộc datasource/phiên bản. Cần đọc cấu hình thực tế của máy; một tệp local tên `99-...cfg` không phải bằng chứng rằng bạn đã thắng mọi nguồn khác. Xem [cloud-init: Network Configuration](https://docs.cloud-init.io/en/latest/reference/network-config.html).

Đừng nhầm hai câu hỏi:

1. Cloud-init chọn cấu hình mạng đầu vào nào?
2. Sau đó Netplan hợp nhất những tệp YAML đầu ra nào?

Một lựa chọn đúng ở tầng cloud-init vẫn có thể gặp xung đột với một tệp Netplan local khác. Ngược lại, merge Netplan đúng ở thời điểm hiện tại không chứng minh cloud-init sẽ không sinh lại một nguồn vào sự kiện sau.

### 4.2. Fallback không có nghĩa đã tắt cloud-init networking

Khi networking chưa bị disable và không tìm thấy cấu hình mạng thích hợp, cloud-init có thể tạo cấu hình fallback DHCP theo cơ chế chọn interface của nó.

Do đó, xóa tệp Netplan được sinh rồi reboot không phải cách chuyển quyền quản lý. Nó có thể làm thiếu cấu hình hoặc dẫn đến cấu hình được sinh lại/fallback theo điều kiện của hệ thống.

Fallback cũng không phải thiết kế đầy đủ cho host nhiều NIC, bridge, VLAN hoặc tuyến quản trị đặc biệt. Trong lab phải biết nguồn đầu vào, không chờ heuristic chọn đúng mạng mong muốn.

### 4.3. Các giai đoạn boot

Mô hình khái quát:

~~~text
Detect → Local → Network → Config → Final
~~~

Ở giai đoạn sớm, cloud-init xác định nền tảng/datasource và có thể xử lý cấu hình mạng. Các giai đoạn sau sử dụng mạng và thực hiện những tác vụ khởi tạo khác.

Điều này giải thích vì sao một script cuối boot ghi lại Netplan không phải cách thay thế sạch cho đầu vào mạng ban đầu. Máy có thể đã cần mạng trước khi script đó chạy. Xem [cloud-init: Boot Stages](https://docs.cloud-init.io/en/latest/explanation/boot.html).

Tên systemd unit có khác biệt giữa các phiên bản, chẳng hạn tài liệu mới dùng `cloud-init-network.service` cho giai đoạn network; bản cũ có thể thấy `cloud-init.service`. Kiểm tra unit có thật trên máy thay vì coi một tên không tồn tại là bằng chứng cloud-init không chạy.

### 4.4. Không nói “luôn ghi lại ở mọi reboot”

Cloud-init có khái niệm first boot của instance, cache, tác vụ per-instance/per-boot và các sự kiện được datasource hỗ trợ.

Một lần reboot cùng instance không giống:

- Khởi tạo instance mới.
- Tạo VM từ image.
- Thay định danh instance hoặc nguồn seed theo quy trình nền tảng.
- Xóa cache rồi chạy lại khởi tạo.
- Một sự kiện cập nhật mạng được phiên bản/datasource xử lý.

Tệp không thay sau một reboot là dữ kiện có ích, nhưng chưa chứng minh chính sách hiện tại bền vững qua mọi sự kiện trên.

Cloud-init dùng trạng thái cache và định danh instance theo cơ chế first-boot tương ứng. Bài chỉ quan sát; không đổi instance ID hay xóa cache để thử cho tệp bị ghi đè. Xem [cloud-init: First Boot Determination](https://docs.cloud-init.io/en/latest/explanation/first_boot.html).

### 4.5. Không dùng clean làm lệnh “refresh mạng”

Lệnh clean có thể khiến cloud-init xử lý lại các giai đoạn như một lần khởi tạo mới. Các tác vụ ngoài mạng cũng có thể chạy lại, ảnh hưởng tới key, user, package hoặc các tài nguyên khởi tạo khác.

Bài không yêu cầu chạy `cloud-init clean`, `cloud-init init` hay ép module chạy lại. Nếu cần nghiên cứu re-provisioning, dùng một VM mới dùng riêng theo một bài thử khác. Xem [cloud-init: How to Re-run](https://docs.cloud-init.io/en/latest/howto/rerun_cloud_init.html).

Cũng không chỉnh trực tiếp các tệp cache dưới `/var/lib/cloud` để “đổi nguồn thật”. Cache phục vụ vòng đời của cloud-init; việc sửa một bản sao dữ liệu không tương đương cập nhật hạ tầng cấp cấu hình.

## 5. Netplan merge: ghi đè tệp khác với hợp nhất cấu hình

### 5.1. Các nguồn Netplan

Netplan xem các nguồn `*.yaml` trong `/lib/netplan`, `/etc/netplan` và `/run/netplan` theo quy tắc của nó.

Với cùng tên tệp, có quy tắc shadow giữa các thư mục. Với tên khác nhau, thứ tự tên tệp ảnh hưởng việc hợp nhất; scalar, mapping và sequence không được xử lý giống nhau.

Ví dụ, sequence address/route có thể được nối. Tạo `99-local.yaml` không tự xóa toàn bộ sequence ở `50-cloud-init.yaml`. Xem [Netplan Generate: Handling Multiple Files](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

### 5.2. Ví dụ scalar bị đổi nhưng address cũ vẫn còn

Nguồn được sinh:

~~~yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: true
      addresses:
        - 10.88.10.20/24
~~~

Tệp local thêm vào:

~~~yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 10.88.10.30/24
~~~

Không được kết luận chỉ còn `10.88.10.30`. Theo merge thông thường, scalar `dhcp4` có thể thành false nhưng sequence address có thể chứa cả hai địa chỉ.

Các địa chỉ trên chỉ minh họa merge, không được cấp để apply. Muốn thay quyền quản lý, cần xử lý cả nguồn cũ theo một kế hoạch rõ ràng, không chỉ dùng tên tệp lớn.

### 5.3. “Bị ghi đè” có ít nhất ba loại

| Loại | Quan sát điển hình | Câu hỏi tiếp theo |
|---|---|---|
| Nội dung tệp bị tạo lại | Hash/nội dung cùng đường dẫn thay đổi | Ai đã ghi và tại sự kiện nào? |
| Nội dung tệp không đổi nhưng merge khác | Cấu hình effective khác tệp đang đọc | Có nguồn khác/sequence nối/shadow không? |
| Tệp và merge đúng nhưng runtime khác | Address/route/profile không khớp | Backend, lease, profile hoặc lần apply nào đang hiệu lực? |

DHCP lease đổi địa chỉ không tự chứng minh YAML bị ghi đè. Một route khác được VPN thêm cũng không tự chứng minh cloud-init đã chạy lại.

### 5.4. Không sửa đầu ra sinh trong runtime làm nguồn chuẩn

Các tệp backend do Netplan sinh, thường thấy trong các thư mục runtime tương ứng, không phải nơi chốt yêu cầu lâu dài của bài.

Đọc chúng có thể giúp chẩn đoán khi biết bản cài, nhưng sửa chúng dễ bị lần generate/apply sau thay thế. Chốt nguồn ở tầng sở hữu rồi xác minh qua chuỗi xuống runtime.

Trên desktop dùng NetworkManager, thay đổi bằng GUI còn phụ thuộc tích hợp Netplan/profile của bản Ubuntu. Cần biết công cụ nào đang là nguồn quản lý thực tế trước khi kết luận “GUI đã lưu” hoặc “cloud-init phá cấu hình”.



## 6. Điều tra quyền sở hữu trước khi sửa

### 6.1. Ghi một bảng nguồn

Trước hết điền theo dữ liệu của máy được phép kiểm tra:

~~~text
Máy thuộc cloud/hypervisor nào?
Có cloud-init được cài và được kích hoạt không?
Datasource đã nhận diện là gì?
Nguồn cấp network config nằm ở đâu, ai được quyền đổi?
Tệp Netplan nào đang định nghĩa NIC mục tiêu?
Có cloud-init header hoặc bằng chứng log tạo tệp đó không?
Có GUI/configuration management/agent khác ghi cùng nguồn không?
Backend thực tế của NIC là gì?
Cần giữ những route/DNS/MTU/IPv6 nào?
Có console và phương án phục hồi không?
Sự kiện cần bảo đảm: apply, reboot, tạo instance mới hay thay NIC?
~~~

Nếu chưa trả lời được ai sở hữu nguồn, bước tiếp theo là thu bằng chứng, chưa phải tắt một dịch vụ.

### 6.2. Phiên bản và trạng thái cloud-init

Trên Ubuntu lab:

~~~bash
cat /etc/os-release
dpkg-query -W cloud-init netplan.io
cloud-init --version
cloud-init status --long
CLOUDNET_STATUS_RC=$?
printf 'cloud_init_status_rc=%s\n' "$CLOUDNET_STATUS_RC"
~~~

Nếu package/lệnh không tồn tại, ghi nhận thực tế đó. Không cài cloud-init chỉ để làm máy giống bài mẫu.

Với các bản hiện hành, status có thể phân biệt lỗi không phục hồi và lỗi có thể phục hồi bằng exit code. Đọc cả status chi tiết và tài liệu của bản cài; đừng xem mọi nonzero là cùng một loại lỗi. Xem [cloud-init: Reported Status](https://docs.cloud-init.io/en/latest/howto/status.html).

`status: done` nói về quá trình cloud-init, không tự chứng minh IP, route, DNS và kết nối dịch vụ đạt yêu cầu. `status: disabled` cũng không cho biết tự động rằng nguyên nhân là bạn đã tắt riêng mạng; có thể cloud-init bị disable ở mức rộng hơn hoặc không được phát hiện trên nền tảng.

Không sửa tệp trong khi cloud-init đang xử lý khởi tạo. Trên VM lab, chờ hoàn tất có theo dõi rồi đọc lại trạng thái; không cố thắng race bằng cách lưu tệp thật nhanh.

### 6.3. Datasource và kernel command line

Nếu phiên bản có hỗ trợ, có thể đọc một trường chuẩn đã biết:

~~~bash
cloud-init query v1.cloud_name
~~~

Lệnh đọc cached instance data không phải yêu cầu thay đổi metadata. Trường không có hoặc query không được hỗ trợ cần được ghi lại; không chuyển sang dump toàn bộ user-data chỉ để tìm một tên cloud. Cách query được mô tả tại [cloud-init CLI](https://docs.cloud-init.io/en/latest/reference/cli.html).

Đọc kernel command line tại máy:

~~~bash
cat /proc/cmdline
~~~

Tìm dấu hiệu cấu hình mạng như `ip=`, `network-config=` hoặc tham số datasource liên quan. Không chỉnh bootloader trong bài thực hành. Nội dung command line có thể mang dữ liệu riêng của nền tảng; chỉ trích phần cần thiết khi báo cáo.

Nguồn được cache hoặc một tệp đầu ra dưới runtime có thể hỗ trợ điều tra, nhưng không phải mặc nhiên là nơi được phép chỉnh. Không gửi yêu cầu tùy ý tới metadata service để dò thông tin không cần thiết.

### 6.4. Tệp và cấu hình cloud-init liên quan

Kiểm tra tên tệp và quyền:

~~~bash
sudo ls -l /etc/cloud/cloud.cfg.d
sudo ls -l /etc/netplan
~~~

Khi các thư mục `/lib/netplan` hoặc `/run/netplan` tồn tại, kiểm tra chúng theo quy tắc Netplan. Không giả định mọi nguồn đều ở `/etc`.

Đọc đúng tệp nguồn đã xác định. Với đường dẫn mẫu có thật:

~~~bash
sudo stat -c '%U:%G %a %y %F %n' -- /etc/netplan/50-cloud-init.yaml
sudo head -n 20 -- /etc/netplan/50-cloud-init.yaml
~~~

Các lệnh trên dùng tệp mẫu chỉ khi nó thực sự tồn tại. Tên `50-cloud-init.yaml` là phổ biến nhưng không phải hợp đồng cho mọi image.

Header “generated” là dấu hiệu hữu ích. Để quy nguồn ghi, cần kết hợp header, log, cấu hình datasource và thời điểm. Chỉ mtime không xác định chắc process nào ghi tệp.

Đọc các cloud-init system config liên quan tới mạng và file ordering của bản cài. Không sửa mọi tệp `.cfg` có chữ network; một tệp có thể chứa cấu hình nhiều tính năng khác.

### 6.5. Log đúng boot và đúng sự kiện

Trước hết xem các unit có thật:

~~~bash
systemctl list-unit-files 'cloud*'
~~~

Sau đó chọn đúng unit và boot cần đọc. Ví dụ unit local:

~~~bash
sudo journalctl -b -u cloud-init-local.service --no-pager -n 100
~~~

Nếu cần log network, dùng tên unit được liệt kê trên bản cài, không đoán tên. Với tệp log cloud-init tồn tại, có thể tìm có giới hạn:

~~~bash
sudo rg -n -m 40 'netplan|network config|network-config|render|DataSource' /var/log/cloud-init.log
~~~

Nếu không có `rg`, đọc phần log liên quan bằng công cụ sẵn có; không cài thêm chỉ để dùng đúng câu lệnh mẫu.

Đối chiếu timestamp/boot với lần thay đổi được báo cáo. Một dòng log cũ về render không chứng minh tệp vừa bị tạo lại trong boot hiện tại.

Log và dữ liệu khởi tạo có thể chứa nội dung riêng của máy. Trong bài này chỉ cần phần liên quan mạng đã được che dữ liệu không cần thiết; không thu cả gói log/user-data để đưa vào báo cáo.

### 6.6. Cấu hình merge và runtime

Đọc nhánh NIC mục tiêu, ví dụ:

~~~bash
sudo netplan get network.ethernets.enp1s0
ip -br link
ip -4 -br address
ip -4 route show
ip -4 rule show
networkctl status enp1s0
~~~

Dùng `networkctl` khi NIC thực sự do networkd quản lý. Nếu backend là NetworkManager, đọc profile active bằng công cụ tương ứng. Không dùng việc networkd không quản lý NIC làm bằng chứng rằng NIC chưa có cấu hình.

`netplan get` trả cấu hình Netplan đã merge; nó không thay thế việc đọc kernel/backend đang chạy. Xem [Netplan Get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Nếu mục tiêu có DNS hoặc IPv6, thu thêm dữ liệu đúng lớp:

~~~bash
ip -6 -br address
ip -6 route show
resolvectl status
~~~

Lệnh resolver chỉ áp dụng khi máy dùng systemd-resolved. Thiếu IPv4 static trong một tệp không cho phép xóa cấu hình IPv6 hoặc DNS đang được nền tảng yêu cầu.

## 7. Chọn mô hình quản lý

### 7.1. Ba nhánh làm việc

| Nhánh | Phù hợp khi | Nguồn chuẩn | Hành động chính |
|---|---|---|---|
| A. Giữ cloud-init quản lý mạng | VM thuộc hạ tầng tự động cấp cấu hình | Metadata/seed/image theo quy trình nền tảng | Đổi nguồn được hỗ trợ và kiểm chứng vòng đời |
| B. Local quản lý mạng | VM được giao cố định cho quản trị local, có chuyển quyền rõ | Netplan local + policy cloud-init networking đã chốt | Tắt riêng network config cloud-init và thay tập nguồn Netplan có kiểm soát |
| C. Chỉ quan sát | Chưa rõ quyền, thiếu console hoặc chưa có dữ liệu | Giữ nguyên nguồn hiện tại | Thu bằng chứng và lập đề xuất cụ thể |

Không bắt buộc chọn B để bài được xem là hiểu đúng. Trên một cloud VM, A thường phù hợp với mục tiêu vận hành của hạ tầng. Trên một VM lab cố định, B có thể là lựa chọn rõ ràng hơn.

### 7.2. Nguyên tắc một chủ thể cho cùng phần cấu hình

Một NIC có thể có nhiều thành phần chức năng, nhưng mỗi phần yêu cầu cần biết nguồn chịu trách nhiệm:

~~~text
Địa chỉ/prefix: ai cấp?
Route/default/policy: ai quản lý?
DNS/search domain: ai quản lý?
MTU và tên interface/match: ai quản lý?
Vòng đời cập nhật: sự kiện nào và ai thực hiện?
~~~

Không có nguyên tắc rằng “một máy chỉ được có một tệp YAML”. Điều cần tránh là các nguồn độc lập cùng ghi cấu hình chồng chéo mà không có hợp đồng merge và vòng đời.

Một tệp bổ sung một route riêng có thể là chủ đích hợp lệ nếu hạ tầng cho phép và đã thiết kế merge. Nó khác việc dùng một tệp local để tranh quyền cấp địa chỉ với cloud-init.

### 7.3. Nhánh A: đổi nguồn hạ tầng, không sửa đầu ra

Quy trình khái quát:

1. Xác định datasource và cơ chế network config được nền tảng hỗ trợ.
2. Xác định địa chỉ, prefix, route, DNS, MTU và cách match NIC đã được cấp.
3. Sửa nguồn qua quy trình hạ tầng được giao.
4. Kiểm tra cấu trúc theo datasource và phiên bản.
5. Áp dụng theo vòng đời được hỗ trợ; với bài học, ưu tiên tạo VM thử mới từ nguồn đúng.
6. Đọc đầu ra Netplan, merge và runtime của VM thử.
7. Kiểm chứng kết nối, boot và giới hạn của sự kiện đã thử.

Đổi một nguồn seed không bảo đảm instance đang chạy tự đọc lại ngay. Đừng xóa cache hoặc thay instance ID của máy hiện hữu để ép nó coi là first boot.

### 7.4. Ví dụ nguồn NoCloud để phân tích

Giả sử người quản lý lab cấp seed cho một **VM mới dùng riêng** có NIC `enp1s0` và DHCP hợp lệ:

~~~text
meta-data:
  instance-id riêng của VM thử

user-data:
  nội dung cloud-config theo mục tiêu khởi tạo, có thể tối thiểu

network-config:
  cấu hình mạng v2 theo contract của seed
~~~

Nội dung network-config tối thiểu của ví dụ:

~~~yaml
version: 2
ethernets:
  enp1s0:
    dhcp4: true
~~~

Đây là dữ liệu đầu vào của seed, không phải tệp Netplan local hoàn chỉnh. Trong một fixture dùng MAC match hoặc tên NIC khác, phải theo dữ liệu đó.

Không tái sử dụng một địa chỉ static được cấp riêng cho nhiều VM đang chạy. Không đóng gói một instance ID cũ vào nhiều VM rồi kỳ vọng first-boot giống VM mới được provision đúng.

Phần này không hướng dẫn dựng seed ISO, thay firmware hay thao tác cloud portal. Mục đích là xác định nơi phải sửa trong nhánh A; thao tác cấp VM thuộc quy trình hạ tầng của lab.

### 7.5. Nhánh B: chuyển quyền phải gồm hai nửa

Chuyển sang local cần cả:

1. Policy: cloud-init không còn sinh network configuration cho phạm vi thiết kế.
2. Nguồn Netplan: chỉ còn tập định nghĩa chủ đích, đủ để backend cấu hình mạng.

Chỉ làm bước 1 có thể vẫn để lại tệp cũ được Netplan đọc. Chỉ làm bước 2 có thể vẫn để generator tạo lại tệp.

Cần thêm bước kiểm chứng sau boot có kiểm soát, vì `netplan try` không tự kiểm thử policy cloud-init ở lần khởi động tương lai.

## 8. Tắt riêng cloud-init network configuration

### 8.1. Drop-in có đúng vị trí và đúng nội dung

Ví dụ tên tệp local được chọn cho VM lab:

~~~text
/etc/cloud/cloud.cfg.d/99-local-network-disable.cfg
~~~

Nội dung:

~~~yaml
network:
  config: disabled
~~~

Tên cụ thể không có phép thuật; nó là tên quy ước và chịu thứ tự cấu hình thực tế. Cần đọc các nguồn khác cùng kernel command line để xác định policy hiệu lực.

Nội dung này tắt khả năng network configuration của cloud-init theo cơ chế tài liệu; nó không phải lệnh apply Netplan và không tự xóa đầu ra Netplan cũ.

### 8.2. Phân biệt các nút điều khiển

| Cơ chế | Tầng tác động | Có dùng trong lab chính? |
|---|---|---|
| `network: config: disabled` | Cloud-init network configuration | Có, khi chuyển quyền đã được xác định |
| `network-config=disabled` | Cơ chế disable qua kernel command line | Chỉ nhận diện, không sửa bootloader |
| `disable_network_activation: true` | Hành vi kích hoạt mạng của cloud-init theo trường hợp | Không thay cho disable network config |
| Disable toàn bộ cloud-init | Khởi tạo nói chung | Không dùng |
| Tắt backend/network service | Quản lý link đang chạy | Không dùng để giải quyết nguồn bị tạo lại |
| Khóa immutable một tệp | Quyền ghi ở filesystem | Không dùng làm mô hình quản lý |

Khả năng render cấu hình và hành vi activation là hai điều khác nhau. Không dùng `disable_network_activation` như một tên khác của `network.config: disabled`. Cơ chế được mô tả tại [cloud-init: Disabling Network Configuration and Activation](https://docs.cloud-init.io/en/latest/reference/network-config.html#disabling-network-configuration).

### 8.3. Vì sao không disable toàn bộ cloud-init

Cloud-init có thể còn chịu trách nhiệm các công việc khởi tạo khác mà nền tảng cần. Chỉ vì muốn local quản lý IP không có nghĩa đã có yêu cầu loại bỏ toàn bộ cơ chế khởi tạo.

Bài không tạo cờ disable toàn bộ, không mask một loạt unit và không gỡ package. Những thao tác đó có phạm vi rộng hơn mục tiêu mạng. Tài liệu phân biệt việc disable cloud-init nói chung tại [How to Disable Cloud-init](https://docs.cloud-init.io/en/latest/howto/disable_cloud_init.html).

### 8.4. Những việc drop-in không làm

Nó không tự:

- Di chuyển hoặc xóa `50-cloud-init.yaml` đang có.
- Chọn address/gateway/DNS local thay bạn.
- Áp cấu hình backend ở runtime.
- Vô hiệu hóa một agent hạ tầng độc lập.
- Sửa metadata hoặc bảo đảm provider hỗ trợ địa chỉ tự chọn.
- Kiểm chứng cấu hình sau boot.
- Tạo một bản rollback cho thay đổi Netplan.

Do đó, cần hoàn thành cả quy trình nguồn + runtime + boot, thay vì ghi drop-in rồi đánh dấu xong.



## 9. Lab chuyển từ cloud-init sang Netplan local

### 9.1. Mục tiêu và fixture

Mục tiêu của lab là chuyển quyền tạo nguồn mạng mà **giữ hành vi DHCPv4 hiện có**. Không đổi IP sang static trong cùng bài thử; tách hai thay đổi giúp dễ quy nguyên nhân.

Người quản lý lab chuẩn bị:

- Một Ubuntu VM cloud image đã khởi tạo xong, dùng riêng cho bài.
- Cloud-init thực sự đang được kích hoạt với datasource đã biết.
- Một NIC Ethernet `enp1s0` do networkd quản lý.
- Một segment riêng `10.88.10.0/24` có DHCP do lab kiểm soát.
- Router `10.88.10.1` và endpoint `10.88.10.5` được chuẩn bị, cho phép kiểm tra hữu hạn.
- Nếu cần kiểm tra DNS, DHCP/resolver và bản ghi `probe.lab.test` được chuẩn bị trước.
- Console hypervisor đang mở và snapshot trước thay đổi.
- Một tệp `/etc/netplan/50-cloud-init.yaml` có sẵn, được xác minh là nguồn cloud-init và chỉ định nghĩa NIC này.
- Không có tệp Netplan khác chồng lên NIC, không có automation/GUI khác ghi cùng nguồn.
- Hai đường dẫn local mới của lab chưa tồn tại.

Dải IP, tên NIC và tên tệp ở trên là contract của ví dụ. Nếu fixture được cấp khác, thay bằng dữ liệu đã xác nhận; không gán tùy tiện các địa chỉ private này vào mạng đang dùng.

Nếu không có fixture/console đúng điều kiện, làm nhánh quan sát và bài tập thiết kế; không thực hiện các bước ghi trên một cloud VM chưa được giao chuyển quyền.

### 9.2. Tập tệp được quản lý trong lab

| Đường dẫn mẫu | Trước thử | Trong mô hình local |
|---|---|---|
| `/etc/netplan/50-cloud-init.yaml` | Tồn tại, đã xác minh nguồn | Được đưa ra khỏi tập Netplan sau backup |
| `/etc/netplan/60-local-network.yaml` | Chưa tồn tại | Nguồn Netplan do local sở hữu |
| `/etc/cloud/cloud.cfg.d/99-local-network-disable.cfg` | Chưa tồn tại | Policy tắt riêng cloud-init network config |
| Thư mục backup dưới `/var/tmp` | Chưa có | Giữ bản gốc và các bản do lab tạo |

Không dùng kế hoạch này nguyên xi nếu local file/drop-in đã tồn tại. Khi đó cần một kế hoạch khác có backup nội dung trước đó và quyền sở hữu rõ, không được ghi đè như tệp mới.

### 9.3. Thu baseline và chờ khởi tạo xong

Thực hiện các bước read-only ở mục 6. Ghi riêng:

~~~bash
cloud-init status --long
ip -4 -br address show dev enp1s0
ip -4 route show
ip -4 rule show
networkctl status enp1s0
sudo netplan get network.ethernets.enp1s0
~~~

Kiểm tra endpoint theo hợp đồng lab:

~~~bash
ping -4 -c 2 -W 2 10.88.10.5
~~~

Nếu fixture có DNS đã chuẩn bị và dùng systemd-resolved:

~~~bash
resolvectl status
resolvectl query probe.lab.test
~~~

Không dùng một hostname ngẫu nhiên trên Internet làm yêu cầu của lab. Nếu ICMP không được phép, thay bằng phép kiểm tra dịch vụ hữu hạn được quản lý lab cung cấp.

Chốt baseline đạt trước khi chuyển quyền. Nếu mạng ban đầu đã hỏng, cần giải thích lỗi đó trước; một lần migration không phải phép chữa tổng hợp cho mọi lỗi mạng.

### 9.4. Xác minh đường dẫn trước backup

Trong Bash của VM:

~~~bash
CLOUDNET_SOURCE=/etc/netplan/50-cloud-init.yaml
CLOUDNET_LOCAL=/etc/netplan/60-local-network.yaml
CLOUDNET_DISABLE=/etc/cloud/cloud.cfg.d/99-local-network-disable.cfg
~~~

Kiểm tra source là regular file và không phải symlink:

~~~bash
sudo test -f "$CLOUDNET_SOURCE"
sudo test ! -L "$CLOUDNET_SOURCE"
sudo stat -c '%U:%G %a %F %n' -- "$CLOUDNET_SOURCE"
sudo cat -- "$CLOUDNET_SOURCE"
~~~

Mỗi phép kiểm tra phải đúng; nếu không, dừng. Không chuyển sang một tệp khác do đoán tên.

Kiểm tra hai đích mới thật sự chưa có, kể cả symlink hỏng:

~~~bash
sudo test ! -e "$CLOUDNET_LOCAL"
sudo test ! -L "$CLOUDNET_LOCAL"
sudo test ! -e "$CLOUDNET_DISABLE"
sudo test ! -L "$CLOUDNET_DISABLE"
~~~

Đọc đúng các nguồn khác đã xác định để bảo đảm không có định nghĩa NIC trùng, drop-in mạng khác hoặc nguồn kernel có ảnh hưởng. Việc hai tên đích chưa có không tự chứng minh môi trường không có cấu hình cạnh tranh.

### 9.5. Backup ngoài mọi thư mục Netplan

Tạo thư mục riêng:

~~~bash
CLOUDNET_BACKUP=$(sudo mktemp -d /var/tmp/cloudnet-backup.XXXXXX)
printf '%s\n' "$CLOUDNET_BACKUP"
sudo stat -c '%U:%G %a %F %n' -- "$CLOUDNET_BACKUP"
~~~

Dừng nếu lệnh tạo lỗi, biến rỗng hoặc kết quả không phải thư mục mới dưới `/var/tmp/cloudnet-backup.*`. Kỳ vọng thư mục root sở hữu, mode 700.

Sao lưu source:

~~~bash
sudo cp -a -- "$CLOUDNET_SOURCE" "$CLOUDNET_BACKUP/original-netplan.yaml"
sudo cmp -- "$CLOUDNET_SOURCE" "$CLOUDNET_BACKUP/original-netplan.yaml"
sudo sha256sum -- "$CLOUDNET_SOURCE" "$CLOUDNET_BACKUP/original-netplan.yaml"
~~~

`cmp` phải thành công. Ghi đường dẫn backup, hash, trạng thái “hai đích mới ban đầu không tồn tại” và baseline vào ghi chú lab.

Không để backup có đuôi `.yaml` trong `/etc/netplan`. Đó có thể trở thành một nguồn được Netplan đọc, thay vì chỉ là bản lưu.

### 9.6. Ghi policy cloud-init local

Mở đúng đích mới:

~~~bash
sudoedit "$CLOUDNET_DISABLE"
~~~

Nội dung duy nhất của drop-in lab:

~~~yaml
network:
  config: disabled
~~~

Đặt quyền và đọc lại:

~~~bash
sudo chown root:root -- "$CLOUDNET_DISABLE"
sudo chmod 600 -- "$CLOUDNET_DISABLE"
sudo cat -- "$CLOUDNET_DISABLE"
~~~

Đối chiếu đúng `/etc/cloud/cloud.cfg.d`, đuôi `.cfg` và indentation. Không dùng `network-config: disabled` như một khóa mới trong tệp này; đó không phải cấu trúc mẫu.

Chưa restart cloud-init và chưa reboot. Việc ghi policy không tự chuyển runtime sang local, nên phải hoàn tất tập nguồn Netplan và phép thử trước.

### 9.7. Tạo nguồn Netplan local với cùng hành vi

Mở:

~~~bash
sudoedit "$CLOUDNET_LOCAL"
~~~

Với fixture tối thiểu đã xác minh, nội dung:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
~~~

Đặt quyền và đọc lại:

~~~bash
sudo chown root:root -- "$CLOUDNET_LOCAL"
sudo chmod 600 -- "$CLOUDNET_LOCAL"
sudo cat -- "$CLOUDNET_LOCAL"
~~~

Mẫu tối thiểu chỉ dùng vì fixture ban đầu không cần các trường khác. Nếu nguồn ban đầu có `match`/`set-name`, MTU, route, DNS, DHCP overrides, IPv6 hoặc nhiều NIC, không được bỏ chúng chỉ để giống ví dụ.

Chuyển quyền có thể yêu cầu giữ nguyên toàn bộ semantics của cấu hình ban đầu trong nguồn local. Trước hết phải thiết kế và kiểm chứng từng trường. Nếu chưa đủ dữ liệu thì dừng, không dùng template ngắn để thay một cấu hình phức tạp.

DHCP được giữ không có nghĩa địa chỉ lease vĩnh viễn không đổi. Muốn IP ổn định cần cơ chế cấp phát phù hợp, chẳng hạn reservation do người quản lý DHCP chuẩn bị; không tự chuyển sang static trong bài này.

### 9.8. Đưa source cũ ra khỏi tập Netplan

Ngay trước thao tác, so sánh lại source với backup:

~~~bash
sudo cmp -- "$CLOUDNET_SOURCE" "$CLOUDNET_BACKUP/original-netplan.yaml"
sudo test ! -e "$CLOUDNET_BACKUP/retired-cloud-init.yaml"
sudo test ! -L "$CLOUDNET_BACKUP/retired-cloud-init.yaml"
~~~

Chỉ tiếp tục nếu không có thay đổi cạnh tranh và local source đã đầy đủ:

~~~bash
sudo mv -- "$CLOUDNET_SOURCE" "$CLOUDNET_BACKUP/retired-cloud-init.yaml"
sudo cmp -- "$CLOUDNET_BACKUP/original-netplan.yaml" "$CLOUDNET_BACKUP/retired-cloud-init.yaml"
sudo test ! -e "$CLOUDNET_SOURCE"
sudo test ! -L "$CLOUDNET_SOURCE"
~~~

Đây là move chính xác một regular file đã backup tới thư mục backup xác định. Không dùng wildcard, không di chuyển cả `/etc/netplan` và không đụng tệp định nghĩa interface khác.

Việc đưa source cũ ra ngoài làm Netplan chỉ đọc tập nguồn chủ đích trong fixture. Việc tắt cloud-init networking nhằm tránh nó tiếp tục tạo nguồn đó theo vòng đời sau. Hai bước giải quyết hai nửa khác nhau.

### 9.9. Đọc merge và lưu bản đã tạo

Đọc:

~~~bash
sudo netplan get network.ethernets.enp1s0
sudo ls -l /etc/netplan
~~~

Đối chiếu với baseline semantics: DHCPv4 vẫn bật, cùng backend, đúng NIC, không có address/route/DNS khác bị thêm hoặc mất.

Lưu bản chính xác của hai tệp do lab tạo để có thể nhận diện thay đổi cạnh tranh lúc rollback:

~~~bash
sudo cp -a -- "$CLOUDNET_LOCAL" "$CLOUDNET_BACKUP/local-authored.yaml"
sudo cp -a -- "$CLOUDNET_DISABLE" "$CLOUDNET_BACKUP/disable-authored.cfg"
sudo cmp -- "$CLOUDNET_LOCAL" "$CLOUDNET_BACKUP/local-authored.yaml"
sudo cmp -- "$CLOUDNET_DISABLE" "$CLOUDNET_BACKUP/disable-authored.cfg"
sudo sha256sum -- "$CLOUDNET_LOCAL" "$CLOUDNET_DISABLE"
~~~

Đây là backup ngoài thư mục nguồn. Không chép các bản authored đó trở lại một thư mục Netplan dưới tên thứ hai.

### 9.10. Generate kiểm tra phần Netplan

~~~bash
sudo netplan --debug generate
CLOUDNET_GENERATE_RC=$?
printf 'netplan_generate_rc=%s\n' "$CLOUDNET_GENERATE_RC"
~~~

Ghi exit code ngay sau lệnh. Nếu khác 0, dừng trước apply/try, đọc lỗi và trở lại nguồn đã thay.

Generate kiểm tra/sinh cấu hình Netplan cho backend theo bản cài. Nó không xác minh rằng cloud-init drop-in đã được chọn ở một boot tương lai, không thử DHCP server và không kiểm tra endpoint.

Một lệnh `cloud-init schema` cũng có phạm vi schema và phiên bản riêng. Không lấy việc validate user-data thành công làm bằng chứng system drop-in network policy có hiệu lực. Bài không cần một lệnh schema chưa được xác nhận hỗ trợ để đi tiếp.

### 9.11. Áp thử bằng console

Từ console hypervisor, có console thứ hai cho kiểm tra:

~~~bash
sudo netplan try --timeout 180
~~~

Trong cửa sổ chờ, kiểm tra ở console thứ hai:

~~~bash
ip -4 -br address show dev enp1s0
ip -4 route show
ip -4 rule show
networkctl status enp1s0
ip -4 route get 10.88.10.5
ping -4 -c 2 -W 2 10.88.10.5
~~~

Nếu DNS là tiêu chí fixture:

~~~bash
resolvectl status
resolvectl query probe.lab.test
~~~

Chỉ xác nhận khi các chức năng baseline theo hợp đồng vẫn đạt. Một lần áp lại DHCP có thể có thay đổi runtime trong quá trình backend xử lý; không làm trên workload cần liên tục mà chưa có kế hoạch vận hành.

Nếu không đạt, từ chối hoặc để timeout rồi kiểm chứng thực tế. Tài liệu `netplan try` lưu ý phải xác minh rollback sau timeout/cancel. Xem [Netplan Try](https://netplan.readthedocs.io/en/stable/netplan-try/).

### 9.12. Phạm vi rollback của try

`netplan try` không phải giao dịch bao trùm mọi tệp bạn đã sửa trước khi gọi nó.

Trong lab, các thay đổi cần quản lý riêng gồm:

~~~text
Drop-in cloud-init đã được tạo.
Local Netplan đã được tạo.
Source cloud-init cũ đã được di chuyển.
Runtime network đã được áp thử.
~~~

Khi timeout, không mặc định ba thay đổi tệp tự quay về baseline. Đọc lại nguồn trên đĩa, merge và runtime. Nếu cần hoàn nguyên mô hình sở hữu, dùng mục 11.

Nếu try đã xác nhận và runtime đạt, không thêm một lần `netplan apply` chỉ để “lưu”. Bước còn thiếu là kiểm chứng policy ở boot có kiểm soát, không phải một lần apply lặp lại.

## 10. Kiểm chứng sau boot có kiểm soát

### 10.1. Điều kiện trước reboot

Chỉ thực hiện trên VM lab riêng đã có:

- Console và snapshot/khả năng phục hồi đang dùng được.
- Cấu hình local đã generate và try thành công.
- Hai tệp authored đã backup và hash được ghi nhận.
- Source cũ đã được backup ra ngoài Netplan.
- Cloud-init không đang thực hiện khởi tạo cạnh tranh.
- Không có workload khác cần giữ trong VM.
- Kết quả mong đợi và phương án rollback rõ ràng.

Một lần reboot ở đây kiểm tra vòng đời boot của fixture. Nó không mô phỏng đổi instance ID, re-provision hoặc hotplug NIC.

Khi đã đủ điều kiện của lab, có thể khởi động lại có kiểm soát:

~~~bash
sudo systemctl reboot
~~~

Theo dõi console, không chỉ chờ SSH. Nếu không có điều kiện reboot thì ghi “persistence sau boot chưa kiểm tra”, không gán PASS cho phần này.

### 10.2. Sau boot, đặt lại đường dẫn trong shell mới

Các biến shell trước reboot không còn trong phiên mới. Đặt lại đúng các đường dẫn đã ghi:

~~~bash
CLOUDNET_SOURCE=/etc/netplan/50-cloud-init.yaml
CLOUDNET_LOCAL=/etc/netplan/60-local-network.yaml
CLOUDNET_DISABLE=/etc/cloud/cloud.cfg.d/99-local-network-disable.cfg
~~~

Biến backup phải được đặt từ đường dẫn **thật của lần thử**, không để nguyên một chuỗi dấu chấm:

~~~text
CLOUDNET_BACKUP = đường dẫn /var/tmp/cloudnet-backup.<suffix> đã ghi trước boot
~~~

Dòng trên là mô tả, không phải lệnh shell để chép nguyên.

### 10.3. Bằng chứng về nguồn trên đĩa

~~~bash
sudo test ! -e "$CLOUDNET_SOURCE"
sudo test ! -L "$CLOUDNET_SOURCE"
sudo cmp -- "$CLOUDNET_LOCAL" "$CLOUDNET_BACKUP/local-authored.yaml"
sudo cmp -- "$CLOUDNET_DISABLE" "$CLOUDNET_BACKUP/disable-authored.cfg"
sudo netplan get network.ethernets.enp1s0
~~~

Đối chiếu cả tập nguồn Netplan còn lại. Hash local không đổi chưa đủ nếu có một tệp mới khác định nghĩa NIC.

Nếu tệp nguồn cũ xuất hiện lại, ghi nội dung/hash/timestamp và log liên quan trước khi quyết định. Đừng xóa lại nó theo phản xạ; đó là dữ kiện cho thấy quyền sở hữu chưa được giải quyết như dự kiến.

Nếu tên nguồn đầu ra thực tế khác với mẫu, tiêu chí là tập nguồn/definition đã chốt, không chỉ sự vắng mặt của một tên tệp.

### 10.4. Bằng chứng cloud-init và runtime

~~~bash
cloud-init status --long
ip -4 -br address show dev enp1s0
ip -4 route show
networkctl status enp1s0
ip -4 route get 10.88.10.5
ping -4 -c 2 -W 2 10.88.10.5
~~~

Nếu cần DNS, lặp lại phép thử resolver đã chốt. Đọc log boot hiện tại của unit cloud-init liên quan để đối chiếu policy và lỗi, không dựa vào log của boot trước.

Kỳ vọng của fixture:

- Cloud-init không bị disable toàn bộ do thao tác lab.
- Nguồn local và drop-in giữ đúng nội dung đã tạo.
- Nguồn cũ không được tái tạo trong boot đã thử.
- Merge có đúng definition local.
- NIC vẫn nhận DHCP và đạt các chức năng baseline.
- Không có lỗi khởi tạo mạng cần xử lý.

Từng bản có thể khác thông báo log cụ thể. Không yêu cầu phải thấy một câu tiếng Anh cố định để đánh dấu thành công.

### 10.5. Giới hạn kết luận

Nếu đạt, có thể ghi:

~~~text
Chuyển quyền local đạt ở lần áp thử và một boot có kiểm soát
trên fixture/phiên bản/datasource đã ghi.
~~~

Không ghi:

~~~text
Mọi cloud image sẽ không bao giờ ghi đè mạng.
Đổi NIC hoặc tạo instance mới chắc chắn giữ nguyên hành vi.
Chỉ cần tên tệp 99 là thắng mọi nguồn.
~~~

Các sự kiện khác cần ma trận thử riêng và có thể cần thiết kế lại policy. Khi chuyển từ local trở lại quản lý hạ tầng, phải khôi phục cả nguồn và cơ chế sở hữu, không chỉ xóa một tệp local.

## 11. Hoàn nguyên mô hình sở hữu và runtime

### 11.1. Xác định trạng thái trước khi khôi phục

Dùng console. Đọc ba đường dẫn, backup và các tệp hiện tại. Chỉ tiếp tục khi không có chỉnh sửa của công cụ/người khác sau lần authored đã lưu.

~~~bash
printf '%s\n' "$CLOUDNET_SOURCE" "$CLOUDNET_LOCAL" "$CLOUDNET_DISABLE" "$CLOUDNET_BACKUP"
sudo cmp -- "$CLOUDNET_LOCAL" "$CLOUDNET_BACKUP/local-authored.yaml"
sudo cmp -- "$CLOUDNET_DISABLE" "$CLOUDNET_BACKUP/disable-authored.cfg"
sudo test -f "$CLOUDNET_BACKUP/original-netplan.yaml"
~~~

Nếu local/drop-in đã thay đổi ngoài dự kiến, dừng thao tác ghi và điều tra; không ghi đè dữ liệu lạ bằng backup. Nếu source cũ đã được tái tạo, đọc và đối chiếu trước. Quy trình đơn giản phía dưới giả định source cũ vẫn vắng mặt như trạng thái lab đã xác nhận.

### 11.2. Trả source ban đầu về đúng vị trí

Kiểm tra source chưa tồn tại và không phải symlink hỏng:

~~~bash
sudo test ! -e "$CLOUDNET_SOURCE"
sudo test ! -L "$CLOUDNET_SOURCE"
~~~

Sau đó:

~~~bash
sudo cp -a -- "$CLOUDNET_BACKUP/original-netplan.yaml" "$CLOUDNET_SOURCE"
sudo cmp -- "$CLOUDNET_BACKUP/original-netplan.yaml" "$CLOUDNET_SOURCE"
~~~

Đây là khôi phục một tệp ban đầu đã được backup; không yêu cầu chạy lại cloud-init để tạo nó.

Nếu source hiện đã tồn tại và đúng nguyên bản, có thể đánh giá giữ bản đó theo dữ liệu thực tế. Nếu khác, không dùng lệnh copy trên để đè ngay; cần xử lý nguồn cạnh tranh hoặc dùng snapshot của lab.

### 11.3. Rút hai tệp local do lab tạo

Chỉ rút đúng hai tệp đã so khớp bản authored. Xác nhận các đích backup cho bước này chưa tồn tại:

~~~bash
sudo test ! -e "$CLOUDNET_BACKUP/after-trial-local.yaml"
sudo test ! -L "$CLOUDNET_BACKUP/after-trial-local.yaml"
sudo test ! -e "$CLOUDNET_BACKUP/after-trial-disable.cfg"
sudo test ! -L "$CLOUDNET_BACKUP/after-trial-disable.cfg"
~~~

Đưa chúng ra ngoài nguồn active:

~~~bash
sudo mv -- "$CLOUDNET_LOCAL" "$CLOUDNET_BACKUP/after-trial-local.yaml"
sudo mv -- "$CLOUDNET_DISABLE" "$CLOUDNET_BACKUP/after-trial-disable.cfg"
~~~

Vì trước lab hai đích này chưa tồn tại, việc rút chúng đưa tập tệp về baseline. Nếu chúng đã tồn tại trước thử thì quy trình này không áp dụng; phải khôi phục nội dung ban đầu thay vì coi chúng là tài sản mới của lab.

Không xóa cả `/etc/cloud/cloud.cfg.d` và không xóa mọi tệp Netplan có tên local.

### 11.4. Generate, áp thử baseline và đọc lại

~~~bash
sudo netplan get network.ethernets.enp1s0
sudo netplan --debug generate
CLOUDNET_RESTORE_RC=$?
printf 'restore_generate_rc=%s\n' "$CLOUDNET_RESTORE_RC"
~~~

Chỉ tiếp tục khi generate thành công:

~~~bash
sudo netplan try --timeout 180
~~~

Kiểm tra address, route, backend, endpoint và DNS theo baseline trước khi xác nhận.

Khôi phục nội dung tệp không tự bảo đảm runtime đã được áp lại. Ngược lại, runtime có vẻ đúng không chứng minh policy trên đĩa đã trở về baseline.

### 11.5. Xác minh quyền quản lý đã trở lại

Đối chiếu:

- Source ban đầu khớp backup.
- Hai tệp do lab tạo không còn ở vị trí active.
- Không có nguồn Netplan mới chen vào ngoài kế hoạch.
- Runtime đạt chức năng baseline.
- Cơ chế cloud-init networking trở lại policy trước lab.
- Nếu có boot kiểm chứng sau hoàn nguyên, kết quả được ghi riêng.

Không dùng `cloud-init clean` để “bật lại” nguồn. Bỏ một drop-in local vừa tạo không đồng nghĩa mọi nguồn disable khác biến mất; phải đối chiếu với baseline đã biết.

Giữ backup cho tới khi hoàn nguyên được xác minh. Không cần xóa backup trong bài; nếu dọn sau buổi học, chỉ xử lý đúng thư mục của lần thử đã xác minh.



## 12. Các tình huống chẩn đoán thường gặp

### 12.1. Bảng triệu chứng và bằng chứng

| Triệu chứng | Bằng chứng cần thu | Không nên kết luận ngay | Hướng xử lý |
|---|---|---|---|
| `50-cloud-init.yaml` đổi nội dung sau sự kiện | Nội dung/hash trước-sau, log đúng boot, datasource | Mọi reboot đều luôn ghi đè | Xác định sự kiện và nguồn tạo lại |
| Tệp không đổi nhưng có thêm address | Netplan merge, mọi definition NIC, runtime | Cloud-init chắc chắn sửa tệp | Tìm sequence nối hoặc nguồn khác |
| Local file đúng nhưng DHCP vẫn chạy | Merge, profile/backend active, lần apply | Chỉ do tên tệp chưa đủ lớn | Phân biệt cấu hình effective và runtime |
| Đã có drop-in disable nhưng source cũ vẫn hiện | Tập nguồn Netplan và nội dung file | Disable thất bại chỉ vì file cũ tồn tại | Disable không tự xóa đầu ra cũ |
| Source cũ xuất hiện lại sau boot | Policy cloud-init, kernel, log, agent khác | Cứ xóa thêm lần nữa là xong | Tìm chủ ghi thực tế và điều kiện render |
| IP DHCP thay sau boot | Lease, DHCP server/reservation, YAML hash | Tệp đã bị ghi đè | Tách cấp lease với thay nguồn cấu hình |
| Netplan generate báo unknown key | Đường dẫn và schema của tệp | Mọi YAML network đều tương đương | Đặt đúng schema vào đúng tầng |
| Cloud-init done nhưng không có DNS mong muốn | Resolver/link/DHCP options/merge | Toàn bộ khởi tạo mạng đã đạt | Kiểm tra DNS riêng theo baseline |
| Cloud-init status disabled toàn bộ | Boot status, nền tảng, cờ/nguồn disable hiện có | Đó là kết quả đúng của network-only drop-in | So với baseline và phạm vi mong muốn |
| Try timeout rồi reboot mất mạng | Tập tệp trên đĩa sau timeout | Runtime rollback đồng nghĩa đĩa đã an toàn | Khôi phục nguồn trước khi reboot |
| File immutable làm generator lỗi | Quyền file và log | Generator đã được vô hiệu hóa đúng cách | Trả lại mô hình sở hữu rõ ràng |
| Clone VM hoạt động khác VM gốc | MAC, instance ID, seed, first-boot policy | Một reboot test đã bao phủ clone | Thiết kế lifecycle/image riêng |

Bảng này là hướng phân biệt nguyên nhân, không phải checklist buộc chạy mọi lệnh trên mọi hệ thống. Chọn bằng chứng theo câu hỏi và phạm vi được giao.

### 12.2. Ca A: không có ghi đè nhưng có hai IP

Dữ liệu quan sát:

~~~text
50-cloud-init.yaml:
  hash không thay
  có addresses: [10.88.10.20/24]

99-local.yaml:
  có dhcp4: false
  có addresses: [10.88.10.30/24]

netplan get:
  dhcp4: false
  addresses có cả .20 và .30

runtime:
  có cả hai address
~~~

Kết luận hợp lý: các nguồn đang hợp nhất và sequence address được nối trong trường hợp này. Chưa có bằng chứng tệp bị cloud-init ghi lại.

Đổi `99-local.yaml` thành `999-local.yaml` không giải quyết bản chất sequence. Muốn local sở hữu address thì cần xử lý nguồn ban đầu và policy tạo nguồn theo nhánh quản lý được chọn.

Nếu chỉ muốn thêm một địa chỉ secondary do hạ tầng cho phép, việc có hai address có thể là chủ đích. Kết luận “sai” phải dựa vào yêu cầu, không chỉ số lượng address.

### 12.3. Ca B: đổi seed nhưng VM đang chạy chưa thay

Dữ liệu:

~~~text
Người quản lý đã sửa network-config của nguồn provision.
Instance hiện tại vẫn có tệp Netplan cũ.
Một VM mới được cấp từ nguồn mới nhận cấu hình mới.
~~~

Chưa đủ cơ sở để kết luận Netplan bỏ qua seed. Cần xem vòng đời datasource và chính sách áp dụng cấu hình cho instance đã khởi tạo.

Với nhánh A, quy trình phải nói rõ thay nguồn có áp vào instance đang chạy hay chỉ các instance mới. Không đổi instance ID hoặc xóa cache của máy đang dùng để ép kết quả giống VM mới.

### 12.4. Ca C: drop-in đúng nhưng vẫn có một tác nhân khác ghi

Dữ liệu:

~~~text
Cloud-init network policy local đã được xác định.
Sau boot, một tệp Netplan khác xuất hiện.
Log/timestamp cho thấy một agent quản lý hạ tầng ghi tệp đó.
~~~

Tắt cloud-init networking không vô hiệu hóa agent độc lập. Cần đưa agent đó vào mô hình sở hữu, sửa nguồn của nó theo quy trình được phép hoặc chọn fixture phù hợp.

Không thêm immutable hoặc cron xóa tệp của agent. Các cách đó tạo một cuộc tranh quyền ghi và có thể làm trạng thái mất khả năng giải thích.

### 12.5. Ca D: runtime đúng, persistence chưa được chứng minh

Dữ liệu:

~~~text
Generate thành công.
Try đã xác nhận.
Endpoint và DNS đạt.
Chưa reboot.
~~~

Kết luận: chuyển nguồn và hoạt động runtime hiện tại đạt các tiêu chí đã thử. Phần cloud-init ở boot sau chưa được thực nghiệm trong fixture này.

Không ép reboot một máy không có điều kiện chỉ để làm báo cáo đầy đủ. Ghi giới hạn chính xác, lập bước boot có kiểm soát khi đủ điều kiện. Một báo cáo trung thực có giá trị hơn một dòng PASS không có bằng chứng.

## 13. Nguyên tắc vận hành sau khi đã chọn nguồn

### 13.1. Ghi lại quyết định sở hữu

Một ghi chú vận hành ngắn nên trả lời:

~~~text
NIC/phạm vi:
Mô hình quản lý: hạ tầng/cloud-init hay local
Nguồn được phép sửa:
Tệp đầu ra không sửa trực tiếp:
Backend:
Chủ thể cấp address/route/DNS:
Sự kiện cập nhật được hỗ trợ:
Cách kiểm tra và khôi phục:
~~~

Đó là hợp đồng cho người vận hành sau, tránh việc một người sửa seed trong khi người khác sửa đầu ra local.

Không dùng một comment “do not edit” làm cơ chế duy nhất. Comment hỗ trợ con người; quy trình nguồn và automation mới quyết định hành vi thực tế.

### 13.2. Không tự suy ra địa chỉ hợp lệ trên cloud

Một địa chỉ private/public của instance có thể được hạ tầng cấp bằng DHCP hoặc cơ chế riêng. Muốn static trong guest cần đáp ứng contract của provider, route và các cơ chế kiểm tra nguồn bên ngoài guest.

Bài chuyển quyền không cấp quyền tự chọn IP, không thay security group, không đổi route của cloud và không đặt địa chỉ public thấy ở portal vào NIC guest nếu nền tảng không yêu cầu như vậy.

Giữ các thông số cần thiết như MTU, route metadata, route quản trị và IPv6 theo thiết kế thực tế. Một template Ethernet ngắn không đại diện mọi cloud.

### 13.3. Reboot, cập nhật và thay đổi hạ tầng

Sau thay đổi liên quan image/cloud-init/Netplan, cần xem lại phạm vi được kiểm chứng. Một update có thể thay đổi hỗ trợ option, unit hoặc hành vi backend; một lần hotplug NIC có thể đưa vào một sự kiện mạng khác.

Cloud-init có cơ chế events/updates phụ thuộc datasource và phiên bản. Tài liệu này không yêu cầu bật hotplug hoặc cập nhật network event policy; chỉ yêu cầu không xem một reboot test là bao phủ mọi sự kiện. Xem [cloud-init: Events and Updates](https://docs.cloud-init.io/en/latest/explanation/events.html).

Nếu đưa VM đã chuyển local thành image dùng để cấp nhiều VM mới, phải thiết kế lại quy trình image: định danh, address, MAC match và cơ chế provisioning có thể khác máy gốc. Không nhân bản trực tiếp một cấu hình static của một host cho mọi instance.

### 13.4. Khi cần chuyển ngược về hạ tầng

Việc chuyển ngược không chỉ là xóa local YAML. Cần:

1. Chuẩn bị nguồn hạ tầng hợp lệ cho VM.
2. Xác định policy cloud-init network configuration cần khôi phục.
3. Xử lý nguồn local tránh merge chồng.
4. Dùng vòng đời áp dụng được hỗ trợ, có console và backup.
5. Kiểm tra đầu ra, merge, runtime và boot/sự kiện tương ứng.

Trong lab có baseline, mục 11 làm việc này bằng khôi phục tập tệp ban đầu. Với một hệ thống đã thay đổi hạ tầng sau migration, không giả định backup cũ còn là cấu hình đúng của hiện tại.

## 14. Bài tập tự kiểm tra

Làm bài trước khi đọc phần hướng dẫn trả lời ở mục 15.

### Bài 1. Xếp vai trò

Với chuỗi datasource → cloud-init → Netplan → networkd → kernel, hãy ghi chức năng của từng tầng. Nếu sửa một tệp backend do Netplan sinh, thành phần nào có thể tạo lại nó?

### Bài 2. Hai renderer

Một báo cáo viết: “Cloud-init dùng renderer Netplan, nên không thể có networkd.” Hãy sửa lại câu đó cho đúng.

### Bài 3. Đặt YAML đúng nơi

Ghép ba nội dung với nơi dùng phù hợp:

- `network: version: 2 ...` của một tệp Netplan.
- `version: 2 ...` trong ví dụ seed NoCloud network-config.
- `network: config: disabled` của system policy cloud-init.

Điều gì sai khi đặt nội dung thứ ba vào `/etc/netplan/99-disable.yaml`?

### Bài 4. User-data và mạng sớm

Một người định dùng `runcmd` để ghi lại Netplan sau mỗi lần boot, nhằm chống cloud-init tạo nguồn cũ. Phân tích vấn đề về thời điểm, nguồn và quyền sở hữu.

### Bài 5. Hai hệ ưu tiên

Phân biệt thứ tự nguồn network config của cloud-init với thứ tự merge file Netplan. Vì sao tệp Netplan tên `99-local.yaml` không tự thắng mọi nguồn hạ tầng?

### Bài 6. Bằng chứng nguồn ghi

Bạn thấy tên `50-cloud-init.yaml`, header generated và mtime thay đổi. Có đủ kết luận process nào vừa ghi và tại sự kiện nào chưa? Cần thêm dữ liệu gì?

### Bài 7. Reboot khác instance mới

VM không đổi tệp sau một reboot. Khi clone/provision VM mới, tệp được sinh lại. Hai quan sát có mâu thuẫn không? Có nên sửa instance ID hiện hữu để “refresh” mạng không?

### Bài 8. Đã disable nhưng tệp cũ còn

Sau khi tạo drop-in đúng, `50-cloud-init.yaml` vẫn tồn tại và Netplan vẫn đọc nó. Điều đó có tự chứng minh disable thất bại không? Hai việc cần xử lý khi chuyển local là gì?

### Bài 9. Activation và configuration

`disable_network_activation: true` có thay thế hoàn toàn `network: config: disabled` không? Vì sao không dùng một khóa khi chưa hiểu tầng tác động?

### Bài 10. Clean để chữa mạng

Một hướng dẫn đề nghị `cloud-init clean` rồi reboot để áp lại IP trên máy đang phục vụ công việc. Nêu lý do bài này không dùng cách đó và một hướng tiếp cận đúng nguồn hơn.

### Bài 11. Phân tích merge

Cho ca A ở mục 12.2. Hãy dự đoán scalar `dhcp4` và sequence address trong merge theo dữ liệu. Đổi tên tệp local lớn hơn nữa có đủ xóa address cũ không?

### Bài 12. Chọn nhánh quản lý

Xét ba máy:

1. VM cloud được hạ tầng tự động cấp NIC và cấu hình mạng.
2. VM lab cố định đã được giao local quản lý, có console và snapshot.
3. Máy chỉ có SSH, chưa biết nguồn mạng và không có quyền đổi metadata.

Chọn nhánh A/B/C phù hợp, giải thích theo quyền sở hữu và điều kiện thực hành.

### Bài 13. Timeout không phải giao dịch tệp

Trong lab, đã tạo drop-in, tạo local YAML và di chuyển source cũ. Try timeout, runtime có vẻ quay lại baseline. Những nội dung nào còn phải kiểm chứng/khôi phục trước reboot?

### Bài 14. Hash đúng nhưng có nguồn mới

Sau boot, hash local YAML và drop-in đều không đổi, nhưng có một tệp Netplan mới định nghĩa cùng NIC. Có được kết luận persistence đạt chỉ từ hai hash không? Cần kiểm tra gì?

### Bài 15. Mất trường khi migration

Nguồn cũ có MAC match, MTU, DNS và route nội bộ. Người học thay bằng template chỉ `dhcp4: true` và endpoint vẫn ping được. Có đủ kết luận giữ nguyên hành vi chưa? Hãy nêu những tiêu chí còn thiếu.

### Bài 16. Viết kết luận theo bằng chứng

Bạn có generate thành công, try đã xác nhận, endpoint/DNS đạt nhưng chưa boot lại. Viết một câu kết luận chính xác và liệt kê ba bằng chứng bổ sung cần cho một lần boot test có kiểm soát.

## 15. Hướng dẫn trả lời — phần tự đối chiếu riêng

### Đáp án bài 1

Datasource cung cấp dữ liệu theo nền tảng; cloud-init xử lý khởi tạo và có thể sinh network config; Netplan đọc/merge YAML và sinh cấu hình backend; networkd quản lý link; kernel giữ address/route và xử lý packet.

Netplan có thể tạo lại đầu ra backend khi generate/apply hoặc theo quy trình boot. Vì vậy không chốt yêu cầu lâu dài bằng cách sửa đầu ra đã sinh.

### Đáp án bài 2

Cloud-init có thể render cấu hình thành Netplan YAML; Netplan sau đó có thể dùng backend networkd. Hai renderer thuộc hai tầng, không loại trừ nhau.

Cần ghi cả tầng nguồn và backend trong báo cáo để tránh nhầm cloud-init là dịch vụ quản lý link đang chạy.

### Đáp án bài 3

Nội dung đầu thuộc tệp nguồn Netplan; nội dung thứ hai thuộc kênh network-config của NoCloud trong ví dụ; nội dung thứ ba thuộc cloud-init system config drop-in `.cfg`.

Netplan không đọc `network.config: disabled` như chính sách vô hiệu hóa cloud-init. Đặt nó vào `/etc/netplan` có thể gây lỗi schema và không đạt mục tiêu tắt network configuration của cloud-init.

Không thêm hoặc bỏ wrapper YAML theo cảm tính; dùng đúng contract của nguồn.

### Đáp án bài 4

Mạng có thể được cấu hình và sử dụng trước giai đoạn runcmd. Script muộn ghi lại đầu ra không thay nguồn mạng sớm, đồng thời tạo thêm tác nhân ghi và các thời điểm trạng thái không nhất quán.

Cần chọn hạ tầng/cloud-init hoặc local sở hữu phần mạng đó. Nếu giữ hạ tầng, sửa kênh network config đúng; nếu chuyển local, tắt riêng cơ chế network config thích hợp và quản lý tập nguồn Netplan có backup/kiểm chứng.

### Đáp án bài 5

Cloud-init chọn đầu vào từ datasource/system/kernel theo cơ chế mạng của nó. Netplan lại đọc các tệp nguồn được cung cấp và merge theo tên/thư mục/kiểu dữ liệu.

Tệp 99 local chỉ tham gia tầng Netplan tại thời điểm được đọc. Nó không tự thay đổi policy cloud-init và không bảo đảm mọi sequence cũ bị thay thế. Generator vẫn có thể tạo nguồn khác ở sự kiện được hỗ trợ.

### Đáp án bài 6

Chưa đủ. Tên/header hỗ trợ giả thuyết nguồn sinh; mtime hỗ trợ thời điểm nhưng không xác định chắc process.

Cần nội dung/hash trước-sau, log đúng boot/sự kiện, datasource/policy liên quan và dữ liệu về các agent/automation khác. Một dòng log render ở boot cũ không chứng minh sự kiện hiện tại.

### Đáp án bài 7

Không mâu thuẫn. Reboot cùng instance và first boot của instance mới có vòng đời khác. Cache, định danh và chính sách datasource ảnh hưởng quyết định xử lý.

Không sửa instance ID của máy đang dùng để refresh mạng. Với nhánh hạ tầng, dùng quy trình áp dụng được hỗ trợ hoặc VM mới dùng riêng cho thử nghiệm. Một reboot thành công chỉ chứng minh phạm vi reboot đã thử.

### Đáp án bài 8

Không. Tắt cloud-init network configuration không tự xóa tệp đầu ra đã có; Netplan có thể tiếp tục dùng nó.

Chuyển local cần chốt policy để nguồn không tiếp tục được sinh ngoài chủ đích và quản lý tập tệp Netplan để cấu hình effective chỉ chứa các definition mong muốn. Sau đó còn phải kiểm chứng runtime và boot.

### Đáp án bài 9

Không. Activation liên quan hành vi đưa interface lên trong các tình huống datasource; configuration liên quan việc chọn/render cấu hình mạng.

Chọn sai khóa có thể vẫn để đầu ra được sinh hoặc làm thiếu một bước mà nền tảng cần. Bài chỉ dùng network configuration disable trong nhánh local đã thiết kế, không đổi activation để thử vận may.

### Đáp án bài 10

Clean có thể khiến nhiều phần khởi tạo chạy lại, không chỉ địa chỉ IP. Các tác vụ liên quan key, user hoặc tài nguyên khác có thể bị ảnh hưởng; đó không phải một lệnh refresh mạng hẹp.

Hướng đúng là xác định nguồn mạng và lifecycle được hỗ trợ. Nếu hạ tầng quản lý, sửa nguồn qua quy trình đó và thử trên VM riêng. Nếu local quản lý, chuyển quyền có backup và áp thử; không reset toàn bộ khởi tạo.

### Đáp án bài 11

Theo ca đã cho, scalar `dhcp4` trong merge là false, còn sequence address chứa cả `10.88.10.20/24` và `10.88.10.30/24`.

Đổi thành tên lớn hơn không tự đổi cơ chế nối sequence thành thay thế. Cần chốt nguồn/quyền sở hữu và xử lý nguồn cũ theo kế hoạch, đồng thời đọc merge thực tế của bản cài.

### Đáp án bài 12

Máy 1 phù hợp nhánh A khi yêu cầu hạ tầng tiếp tục quản lý; sửa nguồn được hỗ trợ và kiểm chứng đúng vòng đời.

Máy 2 có thể dùng nhánh B nếu đã xác nhận điều kiện không có nguồn cạnh tranh và có phương án phục hồi; không có nghĩa phải đổi thêm IP trong cùng migration.

Máy 3 phù hợp nhánh C. Thu bằng chứng được phép, xác định quyền và chuẩn bị đề xuất cụ thể; chưa thực hiện chuyển quyền trên một phiên SSH không có đường phục hồi.

### Đáp án bài 13

Phải đọc runtime thật sau timeout, cùng nguồn trên đĩa và merge. Drop-in local, local YAML và source đã di chuyển không được coi là tự quay về baseline bởi try.

Nếu hoàn nguyên, khôi phục source gốc, rút đúng hai tệp do lab tạo sau khi kiểm tra không có sửa cạnh tranh, generate rồi áp thử baseline từ console và xác minh chức năng. Chỉ reboot khi nội dung đĩa và phương án phục hồi đã chốt.

### Đáp án bài 14

Không. Hai hash chỉ chứng minh hai tệp đó không đổi; một nguồn khác vẫn có thể thay merge.

Cần kiểm tra tập nguồn ở các thư mục liên quan, nhánh merge NIC, runtime và log/chủ thể sinh tệp mới. Nếu tệp mới chồng cấu hình ngoài thiết kế, quyền sở hữu chưa được giải quyết.

### Đáp án bài 15

Chưa đủ. Ping endpoint chỉ xác nhận một phép kết nối. MAC match có thể quyết định NIC được cấu hình; MTU có thể ảnh hưởng traffic lớn; DNS và route nội bộ có mục tiêu riêng.

Cần đối chiếu toàn bộ semantics đã chốt, gồm address/family, match/tên interface, DHCP overrides, MTU, route/default/policy, resolver và các chức năng quản trị. Nếu thiếu dữ liệu, không dùng template tối thiểu để tuyên bố migration tương đương.

### Đáp án bài 16

Một câu phù hợp: “Cấu hình local đã được generator chấp nhận và đạt endpoint/DNS sau áp thử; hành vi ở boot tiếp theo chưa được kiểm chứng.”

Bằng chứng bổ sung có thể gồm:

- Tập nguồn sau boot, nội dung/hash local/drop-in và việc source cũ không bị tái tạo ngoài kế hoạch.
- Status/log cloud-init của boot mới và policy sở hữu không bị thay.
- Merge/runtime address-route-backend-resolver cùng các phép kiểm tra baseline sau boot.

Cần thêm console/snapshot và điều kiện an toàn trước khi chạy boot test; những điều kiện đó không thay thế kết quả thực nghiệm.

## 16. Mẫu báo cáo thực hành

Điền kết quả quan sát và đánh dấu “chưa kiểm tra” ở mục thiếu dữ liệu:

~~~text
Mục tiêu:
  Giữ cloud-init quản lý / chuyển local / chỉ quan sát:
  Phạm vi NIC/chức năng:
  Sự kiện cần kiểm chứng:

Môi trường:
  Ubuntu:
  cloud-init:
  Netplan:
  Datasource:
  Backend:
  Console/snapshot:
  Điều kiện endpoint/DNS:

Nguồn:
  Nguồn network config hạ tầng:
  Tệp cloud-init system config liên quan:
  Kernel network parameter liên quan:
  Tập Netplan định nghĩa NIC:
  Automation/GUI/agent khác:
  Chủ sở hữu sau thay đổi:

Baseline:
  Address/prefix/family:
  DHCP và các override:
  Route/default/policy:
  DNS/search domain:
  Match/set-name/MTU:
  Endpoint/dịch vụ:
  Hash/nội dung nguồn:
  Trạng thái cloud-init:

Thay đổi:
  Tệp được tạo/sửa/di chuyển:
  Nguồn ban đầu đã backup:
  Hai đích local ban đầu có tồn tại không:
  Backup:
  Nội dung authored đã lưu:
  Không có chỉnh sửa cạnh tranh:

Kiểm tra runtime:
  netplan get:
  generate exit code:
  try xác nhận/từ chối/timeout:
  Address/route/backend:
  Endpoint:
  DNS nếu thuộc tiêu chí:
  Sai khác và nguyên nhân đã xác định:

Kiểm tra boot:
  Chưa thực hiện / boot có kiểm soát đã thực hiện:
  Nguồn/tập definition sau boot:
  Cloud-init status/log của boot mới:
  Runtime và kết nối sau boot:
  Kết luận trong phạm vi đã thử:

Hoàn nguyên hoặc trạng thái cuối:
  Giữ local / đã trả baseline:
  Tệp nguồn trên đĩa:
  Policy sở hữu:
  Runtime:
  Backup còn giữ:
  Bước còn thiếu và lý do:
~~~

Một kết quả tốt giải thích được ai sở hữu nguồn, Netplan thực sự đọc gì và runtime đạt chức năng nào trong sự kiện đã thử. Độ bền vững đến từ mô hình quản lý nhất quán cùng bằng chứng kiểm tra, không đến từ việc đặt tên tệp thật lớn hay liên tục sửa lại một đầu ra được sinh tự động.

