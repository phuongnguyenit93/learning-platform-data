# Vị trí tệp YAML, thứ tự hợp nhất và quyền truy cập tệp cấu hình

Khi mở một tệp trong /etc/netplan, bạn đang nhìn một phần nguồn cấu hình mạng. Tệp đó có thể được hợp nhất với các tệp tên khác, bị một tệp cùng tên ở /run che hoàn toàn hoặc được một công cụ triển khai tạo lại. Vì vậy “tôi đã sửa đúng dòng” chưa đủ để biết cấu hình cuối cùng Netplan sẽ dùng.

Bài này tập trung vào ba việc: xác định tệp nguồn, tính đúng thứ tự hợp nhất và kiểm soát quyền truy cập. Môi trường thực hành là Ubuntu; các ví dụ mạng chỉ dùng dữ liệu tài liệu. Bạn có thể làm phần kiểm kê mà không đổi địa chỉ, route, renderer hoặc trạng thái link.

Sau bài, bạn cần giải thích được một giá trị đến từ đâu, vì sao danh sách địa chỉ/route có thể còn phần tử cũ và cách kiểm tra quyền tệp mà không làm lộ credential.

## 1. Phân biệt nguồn YAML, cấu hình hợp nhất và trạng thái đang chạy

| Lớp | Ví dụ | Điều được xác nhận |
| --- | --- | --- |
| Nguồn | Một tệp dưới /etc/netplan | Nội dung của đúng tệp đó |
| Hợp nhất | Kết quả netplan get | Mô hình Netplan đọc từ tập nguồn |
| Backend được sinh | Tệp dành cho networkd hoặc NetworkManager | Kết quả chuyển đổi cấu hình |
| Runtime | ip address, ip route, công cụ backend | Trạng thái hệ thống đang quan sát |

Sơ đồ:

~~~text
Các nguồn YAML được chọn
          |
          v
Hợp nhất theo tên và kiểu giá trị
          |
          v
Mô hình cấu hình Netplan
          |
          v
Sinh cấu hình cho backend
          |
          v
Áp dụng theo quy trình quản trị
          |
          v
Địa chỉ, route, DNS và link hiện hành
~~~

Không lấy việc runtime đang có địa chỉ A để suy ra tệp đang mở phải là nguồn của A. Địa chỉ có thể được cấp động, được giữ từ lần áp trước hoặc do một thành phần khác quản lý.

Tương tự, một file vừa đổi trên đĩa chưa chứng minh kernel đã đổi theo. Bài dùng từ “merged view” để chỉ cây YAML đã hợp nhất, không dùng nó như tên khác của mạng đang chạy.

### 1.1. Vai trò của các thư mục

| Vị trí nguồn | Vai trò thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| /lib/netplan | Cấu hình do gói hoặc image cung cấp | Sửa trực tiếp có thể bị thay khi cập nhật |
| /etc/netplan | Nguồn quản trị lưu trên đĩa | Vẫn có thể do cloud-init hoặc automation quản lý |
| /run/netplan | Nguồn trong vòng đời runtime | Có thể che nguồn cùng tên và mất/tái sinh khi khởi động |

Đây là vai trò thường gặp, không phải cách chứng minh chủ sở hữu của từng tệp. Một người có quyền quản trị có thể ghi file ở các vị trí khác nhau; tên thư mục chưa thay cho việc truy nguồn.

Trên hệ thống có liên kết giữa /lib và /usr/lib, hai cách viết đường dẫn có thể chỉ về cùng một vị trí vật lý. Không tự đếm thành hai lớp nguồn độc lập chỉ vì thấy hai tên đường dẫn.

Các nguồn YAML và cấu hình backend được sinh là hai loại khác nhau. Đừng sửa file dưới /run/systemd/network hoặc profile NetworkManager được sinh rồi kỳ vọng thay đổi đó trở thành YAML bền vững. [Giới thiệu kiến trúc Netplan](https://netplan.readthedocs.io/en/stable/structure-id/).

### 1.2. Tên file không phải một lệnh thực thi

Tên như 10-vendor.yaml, 50-cloud-init.yaml hoặc 90-local.yaml là quy ước giúp tổ chức thứ tự. Số 50 không phải thời gian chờ 50 giây; số 90 cũng không mang quyền root cao hơn.

Không có một tên file bắt buộc cho mọi bản cài Ubuntu. Hãy kiểm kê máy đang quản trị thay vì tự tạo file có tên giống một bài hướng dẫn.

Đuôi chuẩn dùng xuyên bài là .yaml. Bản sao mang tên backup.yaml đặt trong thư mục được đọc vẫn có thể trở thành nguồn cấu hình. Nếu cần sao lưu, dùng thư mục riêng có quyền phù hợp và giữ lại đường dẫn gốc trong biên bản.

## 2. Hai bước xác định đầu vào trước khi hợp nhất

### 2.1. Bước một: chọn nguồn khi trùng tên

Với cùng basename, ưu tiên thư mục là:

~~~text
/run/netplan
      trước
/etc/netplan
      trước
/lib/netplan
~~~

Ví dụ:

~~~text
/lib/netplan/50-base.yaml
/etc/netplan/50-base.yaml
/run/netplan/50-base.yaml
~~~

Chỉ bản /run được chọn cho basename 50-base.yaml. Nội dung /etc và /lib cùng tên không được dùng như các lớp bổ sung khóa cho bản /run đó.

Giả sử bản /etc có một cấu hình bridge còn bản /run cùng tên chỉ khai báo DHCP cho Ethernet. Không được suy bridge trong /etc vẫn tồn tại nhờ merge với /run. Shadowing ở bước này là chọn cả tệp, khác với việc ghi đè từng khóa giữa những tệp tên khác.

### 2.2. Bước hai: sắp tên khác nhau

Sau bước chọn cùng tên, các file còn lại được xét theo tên lexicographic, không phải gom toàn bộ /lib rồi /etc rồi /run.

Ví dụ tập nguồn đã chọn:

~~~text
/run/netplan/10-runtime.yaml
/etc/netplan/50-local.yaml
/lib/netplan/90-vendor.yaml
~~~

Thứ tự xét là 10, 50 rồi 90. Vì các basename khác nhau, /run không bảo đảm khóa trong file 10 luôn thắng khóa tương ứng ở file 90.

Ưu tiên thư mục trả lời câu hỏi “chọn bản nào của cùng tên?”. Thứ tự tên trả lời “hợp nhất các file đã chọn theo thứ tự nào?”. Hai câu hỏi cần được làm riêng. [Netplan: xử lý nhiều tệp](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

### 2.3. Bước ba: hợp nhất theo kiểu giá trị

| Kiểu | Quy tắc cơ bản trong bài |
| --- | --- |
| Scalar/boolean | Giá trị ở nguồn sau thay giá trị cùng khóa ở nguồn trước |
| Mapping | Hợp nhất các khóa con theo quy tắc tương ứng |
| Sequence | Nối phần tử của nguồn sau vào danh sách trước |

Một scalar như dhcp4 false không xóa tự động một list addresses. Một mapping chỉ nêu nameservers không xóa mọi khóa khác của cùng interface. List rỗng ở nguồn sau cũng không nên được dùng như cam kết rằng list cũ đã bị xóa; hãy đọc kết quả của phiên bản đang dùng.

Không mượn cú pháp tag kiểu !override hoặc !reset của một công cụ YAML khác để giả định Netplan hỗ trợ. Dùng cơ chế được tài liệu Netplan của phiên bản xác nhận, hoặc sửa đúng nguồn quản trị và kiểm tra merged view.

### 2.4. Ví dụ tính đầu vào theo từng bước

Cho:

~~~text
/lib/netplan/10-base.yaml
/etc/netplan/10-base.yaml
/run/netplan/20-session.yaml
/etc/netplan/90-local.yaml
~~~

Quy trình:

1. Chọn /etc/netplan/10-base.yaml; bản /lib cùng tên bị che.
2. Hợp nhất các basename 10-base.yaml, 20-session.yaml, 90-local.yaml.
3. Với mỗi khóa, xét scalar, mapping hay sequence.
4. Đọc netplan get để kiểm tra dự đoán.
5. Đối chiếu runtime riêng nếu mục tiêu là trạng thái đang chạy.

Một bảng truy nguyên có thể viết:

| Khóa | Nguồn trước | Nguồn sau | Kỳ vọng |
| --- | --- | --- | --- |
| dhcp4 | true ở 10 | false ở 90 | false |
| addresses | một địa chỉ ở 10 | một địa chỉ ở 20 | Danh sách gồm các phần tử đã khai báo |
| nameservers | search ở 10 | addresses ở 90 | Mapping có thể giữ cả hai khóa con |

Đây là quy tắc cấu hình, chưa kiểm tra địa chỉ/gateway có hợp lệ trong topology thật. Dữ liệu mẫu ở phần sau dùng các prefix tài liệu và không cần gửi lưu lượng ra mạng.


## 3. Kiểm kê file và metadata trước khi đọc nội dung nhạy cảm

### 3.1. Liệt kê theo thư mục và đuôi file

~~~bash
sudo find /lib/netplan /etc/netplan /run/netplan \
    -maxdepth 1 -type f -name '*.yaml' -print 2>/dev/null |
    sort
~~~

Nếu một thư mục không tồn tại, đó là thông tin cần ghi lại; không tự tạo file rỗng để làm danh sách “đủ”. Phiên bản cụ thể có thể chấp nhận thêm đuôi yml, nhưng các ví dụ chuẩn thường dùng yaml. Khi cần quyết định file có được đọc hay không, đối chiếu tài liệu và trợ giúp của phiên bản đang cài.

Dùng đường dẫn đầy đủ khi ghi báo cáo. Không gộp nhiều file vào một khối output rồi bỏ mất ranh giới giữa chúng.

### 3.2. Ghi quyền, owner và thời gian sửa

~~~bash
sudo stat -c '%A %a %U:%G %s %y %n' \
    /lib/netplan/*.yaml /etc/netplan/*.yaml /run/netplan/*.yaml \
    2>/dev/null
~~~

Các trường cho biết quyền, mode số, owner/group, kích thước, thời gian sửa và tên file. Metadata giúp nhận diện file runtime mới sinh, file owner bất thường hoặc nguồn đang thay đổi.

Không đọc nội dung toàn bộ file chỉ vì muốn có một bản sao. YAML có thể chứa mật khẩu Wi-Fi, khóa VPN hoặc thông tin nhạy cảm.

### 3.3. Quyền YAML chứa credential

Tài liệu Netplan khuyến nghị YAML trong các thư mục Netplan không cho người dùng không đặc quyền đọc; một chính sách thường dùng là root sở hữu và mode 0600. Điều này đặc biệt quan trọng khi file có khóa riêng, mật khẩu hoặc thông tin xác thực.

Kiểm tra file đã xác định:

~~~bash
sudo stat -c '%A %a %U:%G %n' /etc/netplan/50-example.yaml
~~~

Kết quả theo chính sách mẫu có dạng:

~~~text
-rw------- 600 root:root /etc/netplan/50-example.yaml
~~~

Không áp chmod đệ quy cho cả thư mục chỉ để sửa một cảnh báo. Xác định file nào chứa secret, owner mong muốn và quy tắc truy cập của tổ chức. Khi chia sẻ output, thay giá trị nhạy cảm bằng <redacted> mà vẫn giữ indent và kiểu YAML.

### 3.4. File trong /run là runtime

File trong /run thường nằm trên vùng runtime và có thể biến mất sau reboot. Nó có thể che file cùng tên ở /etc hoặc đến sau theo thứ tự tên nếu tên khác.

Nếu thấy file mới trong /run:

1. Ghi owner, thời gian sửa, kích thước và hash nếu cần.
2. Tìm nguồn sinh file: cloud-init, DHCP, agent triển khai hoặc công cụ khác.
3. Đọc merged view.
4. Không copy file runtime thành chính sách lâu dài trước khi hiểu nguồn.
5. Ghi cách hoàn tác nếu file tái xuất.

Không xóa file /run lặp lại để thử. Nếu file được sinh lại, đó là bằng chứng một nguồn quản lý vẫn hoạt động.

### 3.5. Sửa owner/mode cho đúng một tệp đã xác định

Ví dụ này chỉ dùng khi tệp local thực sự thuộc phạm vi quản trị của bạn và chính sách yêu cầu root:root, mode 0600. Đổi đường dẫn mẫu thành đúng tệp đã kiểm kê; không áp vào toàn bộ cây file.

~~~bash
netplan_file=/etc/netplan/60-local-example.yaml

sudo stat -c '%F %A %a %U:%G %n' "$netplan_file"

if sudo test -f "$netplan_file" && ! sudo test -L "$netplan_file"; then
    sudo chown -- root:root "$netplan_file"
    sudo chmod -- 600 "$netplan_file"
    sudo stat -c '%A %a %U:%G %n' "$netplan_file"
else
    printf '%s\n' 'Chưa xác nhận tệp thường độc lập; kiểm tra đường dẫn trước.'
fi
~~~

Các lệnh chown/chmod là thao tác ghi metadata. Đọc kết quả sau thay đổi: không chỉ nhìn việc lệnh không báo lỗi.

Nếu đường dẫn là symlink, xác định đích và nguồn quản lý trước khi sửa. Không bỏ kiểm tra rồi thay ownership của một đích ngoài dự kiến. Cũng không đổi owner của tệp vendor/generated mà không sửa nguồn tạo, vì lần sinh/cập nhật sau có thể đặt lại.

Đổi quyền tệp không yêu cầu apply mạng chỉ để quyền mới có hiệu lực. Ngược lại, chmod không xác minh syntax, merge hoặc địa chỉ/route.

### 3.6. Hiểu 0600 và quyền của thư mục

Mode 0600 biểu diễn quyền đọc/ghi cho owner; group và other không được cấp quyền theo các bit cơ bản. Nó không mã hóa nội dung và không thu hồi những bản sao đã được tạo trước đó.

Thư mục có ngữ nghĩa khác tệp: quyền tìm kiếm/đi xuyên đường dẫn dùng bit execute. Áp 0600 cho thư mục có thể làm việc truy cập nội dung sai ý định. Hãy giữ quyền thư mục theo chính sách quản trị và chỉ sửa file đã xác định.

Có thể xem thành phần đường dẫn:

~~~bash
sudo namei -l /etc/netplan/60-local-example.yaml
~~~

Nếu hệ thống dùng ACL, có thể đọc ACL khi công cụ được cài:

~~~bash
sudo getfacl -p /etc/netplan/60-local-example.yaml
~~~

Thiếu getfacl không có nghĩa ACL chắc chắn trống. Nếu có ACL không mong muốn, tìm hiểu nguồn/quy trình quản lý trước khi dùng một lệnh xóa ACL; bài không yêu cầu thay ACL hàng loạt. [chmod(1)](https://man7.org/linux/man-pages/man1/chmod.1.html), [stat(1)](https://man7.org/linux/man-pages/man1/stat.1.html).

### 3.7. Bản sao, editor và credential cũng nằm trong phạm vi bảo vệ

Một tệp chính có mode 0600 nhưng bản sao backup đọc được bởi mọi user vẫn có thể làm lộ cùng thông tin. Kiểm tra quyền của nơi sao lưu, bản xuất merged view và file tạm của trình soạn thảo theo quy trình đang dùng.

Chọn thư mục backup riêng có quyền hạn chế; không tạo thêm backup có đuôi .yaml ngay cạnh file trong tập nguồn. Nếu một bản sao chứa mật khẩu từng bị chia sẻ công khai, sửa mode tệp chính chưa xử lý được phần thông tin đã lộ; cần quản trị credential theo sự cố thực tế.

Không dùng trang kiểm tra YAML trực tuyến với cấu hình Wi-Fi/VPN thật. Bài staging bên dưới chỉ dùng địa chỉ tài liệu và không có secret.

## 4. Đọc YAML an toàn và phân biệt file với merged view

### 4.1. Kiểm tra indent và tab

~~~bash
sudo sed -n '1,160l' /etc/netplan/50-example.yaml
~~~

Cách hiển thị này giúp phát hiện tab hoặc ký tự không in được. Không tự động thay tab trong file production khi chưa có bản sao, diff và console phục hồi.

Một lỗi parse ở file có thể khác với việc file hợp lệ nhưng bị file sau ghi đè. Giữ thông báo gồm tên file và dòng.

### 4.2. Đọc từng file theo thứ tự đã xác định

~~~bash
sudo sed -n '1,220p' /lib/netplan/10-vendor.yaml
sudo sed -n '1,220p' /etc/netplan/50-local.yaml
sudo sed -n '1,220p' /run/netplan/90-runtime.yaml
~~~

Đổi tên theo các file thật đã kiểm kê. Khi báo cáo, ghi nguồn, khóa liên quan, giá trị và file sau cùng có cùng khóa.

Ví dụ:

~~~text
Nguồn: /etc/netplan/50-local.yaml
Khóa: network.ethernets.enp1s0.dhcp4
Giá trị: false
Nguồn sau cùng: /run/netplan/90-runtime.yaml
~~~

Không chụp nguyên file có credential nếu chỉ cần kiểm tra một route.

### 4.3. Mapping, scalar và sequence

File sớm:

~~~yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: true
      addresses:
        - 192.0.2.10/24
      routes:
        - to: 203.0.113.0/24
          via: 192.0.2.1
~~~

File muộn:

~~~yaml
network:
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 198.51.100.10/24
      routes:
        - to: 198.51.100.0/24
          via: 198.51.100.1
~~~

Theo quy tắc hợp nhất:

- dhcp4 là scalar, nên giá trị sau có thể ghi đè true thành false.
- addresses là sequence, nên có thể giữ cả địa chỉ cũ và mới.
- routes là sequence, nên có thể giữ route cũ và thêm route mới.
- Mapping được hợp nhất đệ quy theo từng khóa con.

Vì vậy đọc riêng file muộn rồi nói interface chỉ còn địa chỉ mới có thể sai. Hãy đọc merged view.

Lists thường gây bất ngờ: addresses, routes, nameservers.addresses, search và interfaces của bridge/bond có thể nối thêm. Một hotfix nhằm “thêm một route” có thể giữ route cũ ngoài ý định.

### 4.4. Scalar sau có thể đổi renderer hoặc DHCP

Nếu file sau có:

~~~yaml
network:
  renderer: NetworkManager
~~~

renderer trong merged view có thể đổi. Nếu file sau đặt dhcp4 false, DHCP có thể tắt nhưng addresses/routes từ file trước vẫn còn nếu là sequence. Đây là lý do không suy ý định cuối từ một dòng trong một file.

Đổi renderer là thay đổi lớn. Không thêm một dòng renderer thử vào file muộn trên host thật.

## 5. Dùng netplan get để xem YAML đã hợp nhất

### 5.1. Toàn cây hoặc một subtree

~~~bash
sudo netplan get all
sudo netplan get 'ethernets.enp1s0'
~~~

Cú pháp ở đây dùng key như ethernets.enp1s0. Ký hiệu [network.] trong một số tài liệu biểu diễn tiền tố tùy chọn; không chép nguyên dấu ngoặc vuông vào lệnh. Dùng netplan get --help để đối chiếu phiên bản. [Netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/) mô tả việc đọc cây cấu hình hợp nhất.

Merged view minh họa:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.10/24
        - 198.51.100.10/24
      routes:
        - to: 203.0.113.0/24
          via: 192.0.2.1
        - to: 198.51.100.0/24
          via: 198.51.100.1
~~~

Kết quả này là cơ sở tốt hơn một file đơn lẻ để trả lời Netplan đang hiểu interface có gì.

### 5.2. Merged view chưa phải runtime

Đối chiếu:

~~~bash
sudo netplan get 'ethernets.enp1s0'
ip address show dev enp1s0
ip route show dev enp1s0
~~~

Nếu khác nhau, có thể file đã đổi nhưng chưa apply, backend báo lỗi, runtime bị công cụ khác thay đổi hoặc bạn đang nhìn sai interface/namespace.

Không dùng ip để sửa runtime rồi gọi đó là sửa YAML. Thay đổi bằng ip có thể mất sau reload/reboot.

### 5.3. Quyền khi chạy get

Nếu file mode 0600 và user thường không đọc được, netplan get có thể thiếu dữ liệu hoặc báo lỗi tùy thành phần. Dùng quyền quản trị trên host được phép, không nới quyền file secret chỉ để làm output dễ đọc.

Khi chia sẻ, trích subtree không nhạy cảm hoặc redacted. Không đưa nguyên netplan get all lên kênh công khai nếu có khóa riêng.

### 5.4. Root staging

Có thể kiểm tra cây file riêng:

~~~bash
sudo netplan get --root-dir=/srv/netplan-stage all
sudo netplan generate --root-dir=/srv/netplan-stage
~~~

Cây staging cần có các thư mục lib/netplan, etc/netplan và run/netplan phù hợp. Generate ở root staging không apply cấu hình cho host đang chạy.

Không dùng symlink staging trỏ vào file production chứa credential khi mục tiêu là kiểm thử quyền và precedence.

## 6. Nguồn tạo file: vendor, local, runtime và cloud-init

### 6.1. File trong /lib

File trong /lib thường do gói hoặc image cung cấp. Không sửa trực tiếp để đặt chính sách local vì nâng cấp có thể ghi đè.

Có thể kiểm tra gói sở hữu:

~~~bash
dpkg -S /lib/netplan/TEN_FILE.yaml 2>/dev/null || true
~~~

Nếu không có gói sở hữu, vẫn cần xác định quy trình tạo file trước khi sửa.

### 6.2. File trong /etc

/etc thường là nơi đặt cấu hình persistent local, nhưng image hoặc automation vẫn có thể quản lý file. Trước khi sửa hãy xác định:

- Ai tạo file.
- File có thuộc cloud-init/image không.
- Công cụ nào sẽ ghi lại sau reboot.
- Đây có phải nguồn quản lý chủ đích không.
- Cách rollback và review.

Không xóa file cloud-init chỉ vì muốn làm merged view đơn giản. Trên cloud image, file có thể được tái tạo từ metadata.

### 6.3. File trong /run

File /run có ưu tiên cao và vòng đời runtime. Nếu file tái xuất sau khi xóa, hãy tìm generator/agent. Không copy file thành /etc trước khi hiểu tại sao nó được sinh.

### 6.4. Cloud-init

Cloud-init có thể nhận network config từ datasource, system config hoặc kernel command line, rồi sinh cấu hình cho instance. Khi không có nguồn khác, nó có thể tạo fallback DHCP. Một số môi trường hỗ trợ vô hiệu hóa network config bằng chính sách image.

Kiểm tra ở mức khái quát:

~~~bash
cloud-init status --long
sudo ls -ld /etc/cloud /etc/cloud/cloud.cfg.d
sudo stat -c '%A %a %U:%G %y %n' /etc/netplan/50-cloud-init.yaml
~~~

Đường dẫn 50-cloud-init.yaml chỉ dùng nếu đã xác nhận có file đó; tên thực tế có thể khác. Các lệnh metadata chưa xác nhận toàn bộ chính sách cloud-init. Sau đó đọc đúng nguồn đã được xác định, giữ phần cần thiết và tránh quét toàn bộ dữ liệu instance. Không vô hiệu hóa cloud-init trên host thật chỉ để làm bài. [Nguồn network config của cloud-init](https://docs.cloud-init.io/en/latest/reference/network-config.html).

## 7. Sequence merge và cấu hình thừa

### 7.1. Addresses

Nguồn A có addresses 192.0.2.10/24, nguồn B có addresses 198.51.100.10/24. Merged view có thể chứa cả hai. Điều đó có thể là multi-address có chủ ý hoặc lỗi nối list.

Nếu chỉ muốn một địa chỉ, sửa nguồn cũ hoặc thiết kế lại nguồn merge. Chỉ xóa file sau không chứng minh địa chỉ cũ không còn trong runtime; hãy đọc merged và ip address.

### 7.2. Routes

Nguồn A:

~~~yaml
routes:
  - to: default
    via: 192.0.2.1
~~~

Nguồn B:

~~~yaml
routes:
  - to: default
    via: 198.51.100.1
~~~

Có thể có hai default sau merge. Tùy metric, table, policy và backend, chúng có thể hợp lệ hoặc gây lỗi. Không nói file B thay file A chỉ vì nó tên muộn.

Nếu mục tiêu bỏ route DHCP, dùng khóa phù hợp như dhcp4-overrides.use-routes theo ý định; không thêm default mới để hy vọng route cũ biến mất.

### 7.3. Nameserver/search

nameservers.addresses và search cũng có thể là sequence. Resolver cũ có thể còn trong merged view. Đọc:

~~~bash
sudo netplan get 'ethernets.enp1s0.nameservers'
resolvectl status 2>/dev/null || true
~~~

Merged DNS và DNS runtime là hai lớp. Không kết luận resolver thực tế chỉ từ list YAML.

### 7.4. Bridge/bond interfaces

List interfaces của bridge hoặc bond có thể được nối thêm. File local thêm enp2s0 có thể giữ enp1s0 của vendor.

Đọc:

~~~bash
sudo netplan get 'bridges'
ip link show master TEN_BRIDGE
~~~

Không rút cổng vật lý đang mang quản trị để kiểm tra một list. Dùng VM/staging/console.

## 8. netplan set là thao tác ghi

netplan set ghi key/value hoặc subtree vào một YAML dưới /etc/netplan và kiểm tra định dạng. Nó không phải lệnh đọc.

Ví dụ hình thức trên một VM thử:

~~~bash
sudo netplan set --origin-hint=90-lab \
    'network.ethernets.enp1s0.dhcp4=true'
sudo netplan get all
~~~

File tên 90 có thể ghi đè scalar và nối sequence. Luôn đọc merged view sau khi dùng set.

Muốn thử cây riêng, dùng root-dir. Không dùng set trên host có automation khác nếu chưa xác định nguồn quản lý. Ghi YAML là thay đổi persistent source, dù chưa apply runtime.

## 9. Generate, try và apply

### 9.1. Generate

~~~bash
sudo netplan generate
~~~

Generate chuyển merged YAML thành cấu hình backend và thường không apply runtime. Nó vẫn có thể sinh output và báo parse/validation error. Generate thành công chưa chứng minh gateway, switch, interface, backend hay đường quản trị hoạt động.

### 9.2. Try

~~~bash
sudo netplan try --timeout 120
~~~

Try áp cấu hình và chờ xác nhận; không xác nhận thì cố rollback. Tài liệu yêu cầu kiểm tra việc rollback thực tế sau timeout/hủy và lưu ý caveat với virtual device.

Trước khi try qua SSH cần console/đường phụ, backup YAML, snapshot runtime và điều kiện xác nhận. Sau timeout kiểm tra cả runtime và file trên đĩa. Không reboot khi chưa biết trạng thái.

### 9.3. Apply

~~~bash
sudo netplan apply
~~~

Apply thay đổi runtime theo YAML trên đĩa. Dùng sau generate/try phù hợp. Không dùng apply làm kiểm tra syntax đầu tiên hoặc để “dọn” virtual device cũ; Netplan có thể không xóa mọi device không còn được mô tả.

## 10. Quy trình chỉ đọc trước khi sửa

Ghi môi trường:

~~~bash
date -Is
hostname
uname -r
netplan --version
readlink "/proc/$$/ns/net"
~~~

Kiểm kê:

~~~bash
sudo find /lib/netplan /etc/netplan /run/netplan \
    -maxdepth 1 -type f -name '*.yaml' -print 2>/dev/null | sort
sudo stat -c '%A %a %U:%G %s %y %n' \
    /lib/netplan/*.yaml /etc/netplan/*.yaml /run/netplan/*.yaml \
    2>/dev/null
~~~

Đọc merged view:

~~~bash
sudo netplan get all
~~~

Đọc runtime:

~~~bash
ip -br address show
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
~~~

Đặt giả thuyết trước thay đổi. Ví dụ: một file /run cùng tên đang che file /etc và được sinh bởi runtime agent; cần xác định nguồn trước khi sửa persistent YAML.

Nếu chỉ cần parse/merge, dùng root staging hoặc VM. Nếu cần apply, dùng console và kế hoạch rollback.

## 11. Tình huống luyện chẩn đoán

### Tình huống 1 — Cùng tên trong /run che /etc

/etc/netplan/50-cloud-init.yaml có dhcp4 true, /run/netplan/50-cloud-init.yaml có dhcp4 false. File /run được đọc cho tên đó và file /etc không được merge từng khóa. Tìm nguồn sinh file runtime.

### Tình huống 2 — File 90 nối thêm addresses

50-main có 192.0.2.10/24, 90-hotfix có 198.51.100.10/24. Merged view có thể có cả hai. Không xóa hotfix hoặc main trước khi biết địa chỉ nào là chủ ý.

### Tình huống 3 — Hai default nối thêm

50-main có default gateway A, 90-vpn có default gateway B. Đọc metric/table/policy/backend và mục tiêu VPN. Không kết luận file 90 thay file 50.

### Tình huống 4 — YAML 0600

Không mở quyền chỉ để user thường đọc. Dùng root hoặc trích thông tin đã redacted. Quyền chặt có thể là chính sách bảo vệ credential đúng.

### Tình huống 5 — Generate thành công, runtime cũ

Generate không apply theo cách chạy thông thường. Đọc ip và backend; không báo Netplan đã áp chỉ từ exit code generate.

### Tình huống 6 — Try timeout nhưng chưa chắc rollback

Kiểm tra runtime, YAML trên đĩa và đường quản trị bằng console. Không tự reboot hoặc apply thêm khi trạng thái chưa rõ.

### Tình huống 7 — Cloud-init tái tạo file

Sửa local bị mất sau reprovision. Điều chỉnh nguồn quản lý/image hoặc chính sách cloud-init; không xóa file runtime lặp lại.

## 12. Bài tập và câu hỏi

### Bài tập 1 — Bảng precedence

Cho các file:

~~~text
/lib/netplan/10-vendor.yaml
/etc/netplan/50-local.yaml
/run/netplan/90-runtime.yaml
/run/netplan/50-local.yaml
~~~

Xác định file cùng tên nào bị shadow, tên khác được sắp ra sao, sequence có thể làm gì và dữ liệu nào xác định nguồn runtime.

### Bài tập 2 — File với merged view

1. Ghi owner/mode/time.
2. Đọc subtree liên quan từng file.
3. Chạy netplan get.
4. Ghi scalar bị ghi đè và sequence bị nối.
5. So với ip address/route.

Không đưa secret vào sản phẩm.

### Bài tập 3 — Root staging

Tạo cây test có lib/netplan, etc/netplan và run/netplan. Đặt các file có scalar/list khác nhau, chạy:

~~~bash
sudo netplan get --root-dir=/tmp/netplan-stage all
sudo netplan generate --root-dir=/tmp/netplan-stage
~~~

Nêu merged view và vì sao host runtime không đổi.

### Bài tập 3 mở rộng — Một phép merge có dữ liệu và kết quả dự đoán

Phần này chỉ tạo một cây file dưới /tmp và đọc/sinh cấu hình trong cây đó. Không gọi apply hoặc try với host. Dùng Bash trên Ubuntu đã có các tùy chọn root-dir cần thiết:

~~~bash
netplan get --help
netplan generate --help
~~~

Nếu phiên bản không hỗ trợ, phân tích trên giấy hoặc dùng VM phù hợp; không bỏ root-dir khỏi lệnh để làm ví dụ chạy.

Tạo đường dẫn mới và giữ chính biến vừa nhận:

~~~bash
stage_root=$(umask 077; mktemp -d /tmp/netplan-merge.XXXXXX)
printf 'Staging root: %s\n' "$stage_root"

if [[ "$stage_root" == /tmp/netplan-merge.* && -d "$stage_root" ]]; then
    mkdir -p "$stage_root/lib/netplan" \
             "$stage_root/etc/netplan" \
             "$stage_root/run/netplan"
    chmod 700 "$stage_root" "$stage_root/lib/netplan" \
              "$stage_root/etc/netplan" "$stage_root/run/netplan"
else
    printf '%s\n' 'Chưa có staging root hợp lệ; dừng tại đây.'
fi
~~~

Chỉ tiếp tục nếu bước tạo thành công. Ba đường dẫn dưới đây nằm dưới root staging, không phải ba thư mục cấu hình của host.

Tệp vendor:

~~~bash
cat > "$stage_root/lib/netplan/10-base.yaml" <<'YAML'
network:
  version: 2
  renderer: networkd
  ethernets:
    lab0:
      dhcp4: true
      mtu: 1500
      addresses:
        - 192.0.2.10/24
YAML
~~~

Tệp local cùng tên:

~~~bash
cat > "$stage_root/etc/netplan/10-base.yaml" <<'YAML'
network:
  version: 2
  renderer: networkd
  ethernets:
    lab0:
      dhcp4: false
      addresses:
        - 192.0.2.20/24
YAML
~~~

Tệp runtime tên khác:

~~~bash
cat > "$stage_root/run/netplan/20-extra.yaml" <<'YAML'
network:
  ethernets:
    lab0:
      mtu: 1400
      addresses:
        - 192.0.2.30/24
YAML
~~~

Tệp local cuối:

~~~bash
cat > "$stage_root/etc/netplan/90-final.yaml" <<'YAML'
network:
  ethernets:
    lab0:
      dhcp4: true
      optional: true
YAML

chmod 600 "$stage_root/lib/netplan/10-base.yaml" \
          "$stage_root/etc/netplan/10-base.yaml" \
          "$stage_root/run/netplan/20-extra.yaml" \
          "$stage_root/etc/netplan/90-final.yaml"
~~~

Các tệp test thuộc user tạo lab; quyền 0600 ở đây giúp giữ cây thử kín. Nếu phiên bản/quy trình yêu cầu quyền root để parse/generate, chạy đúng lệnh root-dir bên dưới với sudo, không đổi root-dir sang dấu /.

Trước khi đọc kết quả, tự điền bảng:

| Khóa | Dự đoán sau chọn nguồn và merge |
| --- | --- |
| dhcp4 | Giá trị nào ở nguồn cuối? |
| mtu | Có giữ 1500 từ vendor không, rồi nguồn nào đặt lại? |
| addresses | Còn .10 hay chỉ .20/.30? |
| optional | Khóa mới có được giữ? |

Đọc:

~~~bash
netplan get --root-dir="$stage_root" ethernets.lab0
~~~

Kết quả dự kiến về giá trị, không yêu cầu thứ tự trình bày:

~~~yaml
dhcp4: true
mtu: 1400
optional: true
addresses:
  - 192.0.2.20/24
  - 192.0.2.30/24
~~~

Giải thích:

1. Bản /etc cùng tên che cả bản /lib, nên .10 và mtu 1500 từ tệp vendor không tham gia merge.
2. Tệp 20-extra bổ sung mtu 1400 và nối .30 vào list .20.
3. Tệp 90-final thay dhcp4 thành true và thêm optional.
4. Thứ tự tên áp dụng giữa các file còn lại dù chúng ở các thư mục khác nhau.

Thử một câu hỏi thứ hai: nếu tệp vendor được đổi sang basename 95-vendor.yaml trong cây staging, nó không còn bị bản /etc/10-base.yaml che. Tên 95 sẽ được xét sau 90; dự đoán lại scalar và list trước khi thực hiện trong một cây thử mới. Không dùng thao tác đổi tên đó trên vendor file của host.

Khi muốn kiểm tra parser/backend, trong một hệ thống đã khởi động đầy đủ:

~~~bash
sudo netplan generate --root-dir="$stage_root"
~~~

Lệnh có thể tạo backend output dưới cây staging. Không có yêu cầu interface lab0 phải tồn tại trên host để bài này chứng minh quy tắc hợp nhất nguồn; nó là configuration ID mẫu. Không gọi apply và không tạo card lab0 trên host để bổ sung một kết quả parse.

Sau generate, phân biệt:

~~~text
Merged values khớp dự đoán: xác nhận bài merge
Generate thành công:       xác nhận parser/sinh backend của cây thử
Host network hoạt động:    chưa phải điều phép thử này đo
~~~

Giữ cây staging nếu cần đối chiếu. Khi dọn, kiểm tra lại đường dẫn tuyệt đối đã in, đúng prefix /tmp/netplan-merge. và đúng đối tượng do lần thử này tạo; không dùng biến rỗng hoặc đường dẫn / làm mục tiêu dọn. Cây không có dịch vụ/network runtime cần dừng.


### Bài tập 4 — Try trên VM

Snapshot VM, sao lưu YAML, ghi runtime, tạo thay đổi nhỏ, chạy netplan try, kiểm tra trong cửa sổ, hủy hoặc timeout, rồi xác minh runtime và file trên đĩa.

### Câu hỏi

1. Ba thư mục Netplan là gì?
2. Cùng tên ở /run và /etc thì file nào được đọc?
3. Tên khác nhau được sắp theo gì?
4. Scalar và sequence merge khác nhau thế nào?
5. Vì sao thêm routes không chắc xóa routes cũ?
6. netplan get cho biết lớp nào?
7. generate có apply runtime không?
8. Vì sao cần ghi nguồn sinh file /run?
9. Quyền thường dùng cho YAML có credential?
10. Vì sao không nới quyền?
11. Cloud-init có thể là nguồn nào?
12. Vì sao sửa /etc có thể bị ghi đè?
13. try bảo đảm gì và không bảo đảm gì?
14. Vì sao cần console?
15. Merged đúng nhưng runtime cũ: đọc gì thêm?
16. netplan set đọc hay ghi?
17. File tên 99 có luôn thắng file 10 không?
18. Cùng tên /run và /etc có merge từng khóa không?
19. Sequence nối thêm gây vấn đề nào?
20. Vì sao apply không phải bước kiểm tra đầu tiên?

## 13. Gợi ý tự đối chiếu

1. /run, /etc và /lib là ba vị trí được xét.
2. /run shadow /etc khi cùng tên.
3. Lexicographic trên các file có tên khác nhau, cùng quy tắc precedence thư mục trong trường hợp cùng tên.
4. Scalar sau ghi đè; sequence thường nối thêm; mapping hợp nhất đệ quy.
5. Routes là sequence có thể được giữ và nối.
6. Lớp YAML đã hợp nhất, không phải runtime kernel.
7. Không trong cách chạy thông thường.
8. File có thể ephemeral, ưu tiên cao và tái tạo bởi agent.
9. Root sở hữu, chỉ root đọc/ghi, thường mode 0600 theo chính sách credential.
10. Vì lộ password/key và phá chính sách least privilege.
11. Datasource, system config, kernel command line hoặc fallback theo lifecycle.
12. Cloud-init/automation có thể tái sinh file.
13. Try áp thử và cố rollback khi không xác nhận; không bảo đảm rollback hoàn hảo nên phải kiểm tra.
14. Thay đổi mạng có thể cắt SSH.
15. ip address/route, service backend và merged view theo cùng thời điểm.
16. Ghi YAML.
17. Không; thứ tự toàn bộ tên file và thư mục cùng ảnh hưởng.
18. Không; file cùng tên ở /run che file /etc.
19. Địa chỉ, route, nameserver hoặc member cũ có thể còn ngoài ý định.
20. Apply có thể làm mất mạng; generate/get/try an toàn hơn tùy mục tiêu.

## 14. Mẫu báo cáo và tiêu chí hoàn thành

~~~text
Thời gian / host / VM / namespace:
Phiên bản Netplan và backend:

Nguồn file:
- /lib:
- /etc:
- /run:
- Cùng tên bị shadow:
- Thứ tự tên khác:
- Owner/mode/time:
- Nguồn cloud-init/automation nếu có:

Merged view:
- Renderer:
- Interface:
- Addresses:
- Routes:
- DNS:
- Bridge/bond/VLAN:

Runtime:
- ip address:
- ip route/rule:
- Backend service:
- Chênh lệch merged/runtime:

Hành động:
- get/generate/try/apply/set:
- Có thay đổi persistent không:
- Console/rollback:
- Kết quả sau xác minh:

Secret:
- Đã redacted:
- Quyền file đã kiểm tra:
~~~

Bạn hoàn thành bài khi có thể truy nguyên một giá trị từ file nguồn qua merged view tới runtime, giải thích đúng precedence/list merge, kiểm tra quyền credential và chọn generate/try/apply phù hợp. Kết luận phải nêu rõ lớp nào đã được xác nhận.

Tài liệu tra cứu:

- [Netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/): thư mục, precedence và merge.
- [Netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/): đọc YAML hợp nhất.
- [Netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/): áp thử và rollback.
- [Netplan set](https://netplan.readthedocs.io/en/stable/netplan-set/): ghi snippet vào YAML.
- [Netplan security](https://netplan.readthedocs.io/en/stable/security/): quyền và credential.
- [Netplan YAML](https://netplan.readthedocs.io/en/stable/netplan-yaml/): cấu trúc và khóa.
- [Netplan FAQ](https://netplan.io/faq): vị trí cấu hình, merge và giới hạn deconfigure.
- [Cloud-init network configuration](https://docs.cloud-init.io/en/latest/reference/network-config.html): nguồn và lifecycle cloud image.

Phiên bản Netplan/backend có thể thay đổi chi tiết. Đối chiếu help/man page tại máy và giữ output thực tế; không sửa file production hoặc nới quyền chỉ để làm ví dụ khớp bài.
