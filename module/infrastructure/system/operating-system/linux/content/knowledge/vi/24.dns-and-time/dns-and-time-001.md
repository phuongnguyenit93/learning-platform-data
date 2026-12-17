# Hostname, FQDN, /etc/hosts và cấu hình hostnamectl

Một máy Ubuntu có thể tự nhận tên là `lab-web01`, phân giải tên đầy đủ thành địa chỉ loopback trên chính máy, trong khi máy khác chưa biết tên ấy. Ba quan sát đó không mâu thuẫn: tên hệ thống, bảng phân giải cục bộ và dữ liệu DNS là những thành phần riêng.

Bài này thuộc chương **DNS và thời gian** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là đặt hostname có chủ đích, hiểu FQDN, dùng `/etc/hosts` đúng phạm vi, kiểm chứng bằng công cụ phù hợp và tránh coi một kết quả cục bộ là bằng chứng DNS toàn mạng đã đúng.

## 1. Tách tên máy khỏi cách tìm địa chỉ

| Thành phần | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| Hostname của hệ điều hành | Máy tự nhận tên nào? | `lab-web01` |
| FQDN | Tên đầy đủ trong không gian tên nào? | `lab-web01.lab.example.test` |
| Bảng hosts | Máy cục bộ ánh xạ tên nào đến địa chỉ nào? | `127.0.1.1` gắn với tên máy |
| DNS | Resolver nhận bản ghi nào từ hệ thống DNS? | A, AAAA, PTR hoặc CNAME trong vùng được quản lý |
| Địa chỉ giao diện | Card mạng thực sự đang có địa chỉ gì? | `192.0.2.20/24` trong lab minh họa |
| Tên dịch vụ | Người dùng kết nối đến tên nào? | `portal.lab.example.test`, có thể độc lập với tên máy |

Đổi hostname không tự gán IP cho card, tạo route, mở cổng dịch vụ hoặc sửa chứng thư TLS. Sửa hosts không tự gửi bản ghi lên DNS. Tạo bản ghi DNS cũng không tự đổi tên hệ điều hành của máy được bản ghi trỏ tới.

Một tên dịch vụ có thể được chuyển từ máy này sang máy khác mà không đổi hostname hai máy. Ngược lại, đổi hostname máy chủ không có nghĩa mọi tên dịch vụ phải đổi theo. Khi quản trị, hãy ghi rõ bạn đang thay thành phần nào và ai sở hữu nó.

## 2. Hostname và FQDN

### 2.1. Tên ngắn và các nhãn của tên đầy đủ

Với tên `lab-web01.lab.example.test`:

- `lab-web01` là nhãn thường được dùng làm tên ngắn của máy trong lab.
- `lab.example.test` là phần miền của ví dụ.
- Toàn bộ tên xác định vị trí trong không gian tên đã chọn.

Một FQDN ở dạng trình bày DNS tường minh có thể viết `lab-web01.lab.example.test.`; dấu chấm cuối biểu diễn gốc. Trong cách viết thông thường, dấu chấm cuối hay được lược bỏ. Tên ngắn chỉ được hiểu đầy đủ khi có ngữ cảnh. Tham khảo [thuật ngữ FQDN và hostname, RFC 9499](https://www.rfc-editor.org/rfc/rfc9499.html).

Trong cấu hình lab, dùng tên không có dấu chấm cuối cho static hostname và các dòng hosts như mẫu ở bài. Dấu chấm cuối hữu ích khi hỏi DNS tuyệt đối bằng công cụ DNS; không thêm nó vào mọi trường cấu hình mà chưa biết yêu cầu của công cụ.

Một máy nhiều card, nhiều dịch vụ hoặc nhiều miền có thể được truy cập bằng nhiều tên đầy đủ. Đừng giả định mọi địa chỉ và mọi tên phải quy về một tên duy nhất mà các ứng dụng luôn chọn giống nhau.

### 2.2. Có tên đầy đủ chưa chắc có bản ghi DNS

Bạn có thể khai báo một tên đầy đủ trong hosts dù vùng DNS chưa được dựng. Điều đó tạo kết quả phân giải cục bộ theo cơ chế đọc hosts, không tạo dữ liệu trong DNS.

Ngược lại, một tên có bản ghi DNS hợp lệ không cần trùng hostname của máy đang chạy dịch vụ. Ví dụ, DNS có thể trỏ một alias dịch vụ đến máy có tên quản trị khác. Vì thế, cần phân biệt “tên chuẩn theo chính sách quản trị” với “tên mà lệnh phân giải đang trả về”.

Nếu phải chứng minh tên đã có trong DNS, hãy hỏi DNS của lab bằng công cụ phù hợp, chỉ rõ server và loại bản ghi khi cần. Không dùng riêng hostname -f hoặc getent để khẳng định điều ấy.

### 2.3. Quy ước đặt tên phù hợp lab

Với hostname máy Linux, bài dùng một nhãn ngắn, chữ ASCII thường, chữ số và dấu gạch ngang; không có dấu cách, gạch dưới hoặc dấu tiếng Việt. Ví dụ `lab-web01` dễ dùng hơn một chuỗi hiển thị dành cho con người.

Kiểm tra thêm:

- Tên không trùng trong phạm vi quản trị liên quan.
- Tên không phụ thuộc vào một IP có thể đổi nếu quy ước không yêu cầu.
- Tên không chứa thông tin nhạy cảm không cần thiết.
- Tên đủ ngắn để ứng dụng và công cụ vận hành xử lý ổn định.
- Mã môi trường/vai trò, nếu dùng, theo một quy ước thống nhất.

DNS có giới hạn theo nhãn và toàn tên; Linux còn giới hạn tên hệ thống riêng. Chọn một tên ngắn hợp lệ giúp tránh việc FQDN dài bị coi là hostname kernel rồi vượt giới hạn. `/etc/hostname` của systemd được khuyến nghị chứa một nhãn đơn. Xem [tệp hostname của systemd](https://www.freedesktop.org/software/systemd/man/latest/hostname.html).

Miền `example.test` dùng cho dữ liệu minh họa và lab; không coi nó là một miền sản xuất đã được đăng ký. Các tên dành cho thử nghiệm được mô tả trong [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606.html). Với môi trường thật, dùng không gian tên do tổ chức quản lý.

Tránh tự chọn hậu tố `.local` cho một vùng DNS unicast mới chỉ vì muốn gọi là “mạng nội bộ”: hậu tố này liên quan mDNS trên liên kết. Tham khảo [Multicast DNS, RFC 6762](https://www.rfc-editor.org/rfc/rfc6762.html).

## 3. Ba loại tên mà hostnamectl quản lý

| Loại | Vai trò | Ví dụ |
| --- | --- | --- |
| Static | Tên cấu hình do người quản trị đặt, dùng bền vững | `lab-web01` |
| Transient | Tên tạm theo trạng thái runtime, có thể đến từ cấu hình mạng | Tên nhận qua DHCP trong môi trường phù hợp |
| Pretty | Nhãn hiển thị cho con người, cho phép cách trình bày phong phú hơn | `Máy thực hành web 01` |

Một static hostname hợp lệ có ưu tiên so với transient trong mô hình systemd. Pretty hostname không phải tên để mặc định đưa vào DNS, lệnh SSH hoặc cấu hình chứng thư. Tham khảo [hostnamectl](https://www.freedesktop.org/software/systemd/man/latest/hostnamectl.html).

Các tệp và trạng thái không thay thế nhau:

| Vị trí | Nội dung liên quan |
| --- | --- |
| `/etc/hostname` | Static hostname theo cấu hình systemd |
| Kernel hostname | Tên hệ thống đang được dùng ở runtime |
| `/etc/machine-info` | Có thể lưu pretty hostname và metadata liên quan |
| `/etc/hosts` | Bảng ánh xạ địa chỉ với tên, không phải nơi đặt kernel hostname |
| DNS | Dữ liệu do dịch vụ DNS và chủ sở hữu vùng quản lý |

Transient hostname cũ còn hiển thị không tự có nghĩa static hostname mới thất bại. Hãy đọc từng loại và tên kernel thực tế. Tương tự, sửa /etc/hostname bằng một editor chỉ thay nguồn trên đĩa; không nên dùng nó như cách duy nhất để khẳng định tên runtime đã đổi ngay.

Hostname cũng khác machine-id và khóa SSH của máy. Không xóa hoặc tái tạo các định danh ấy chỉ để đổi tên. Với image được nhân bản, việc tạo định danh duy nhất là một quy trình riêng.

## 4. Quan sát hiện trạng trước khi đổi

Các lệnh sau chạy trong Ubuntu, không cần thay đổi hostname:

~~~bash
hostnamectl status
hostnamectl --static
hostnamectl --transient
hostnamectl --pretty
hostname
uname -n
cat /etc/hostname
cat /etc/hosts
grep '^hosts:' /etc/nsswitch.conf
~~~

`hostname` không có đối số hiển thị tên hệ thống; `uname -n` là một phép đối chiếu runtime. Đọc riêng static, transient và pretty để biết thành phần nào bạn định sửa. Không chỉ nhìn prompt: một shell hoặc công cụ giao diện có thể giữ tên cũ trong biến hoặc thông tin đã đọc trước đó.

Lệnh trạng thái có thể hiển thị thêm định danh máy và thông tin môi trường. Khi nộp báo cáo, chỉ chia sẻ dữ liệu cần thiết; không cần chép mọi metadata của một hệ thống thật.

Tiếp tục đọc đường phân giải tên hiện tại:

~~~bash
hostname -s
hostname -f
getent hosts lab-web01
getent ahosts lab-web01
~~~

Thay tên ví dụ bằng tên hiện tại trước thay đổi. Nếu hostname -f thất bại, ghi thông báo và tiếp tục xác định nguồn; đừng vội đổi DNS công cộng.

`hostname -f` lấy tên đầy đủ thông qua cơ chế phân giải tên của hệ thống đối với hostname hiện hành; nó không đơn giản là nối hostname với một chuỗi đọc từ resolv.conf. Kết quả có thể bị ảnh hưởng bởi hosts và cấu hình resolver. `hostname -s` cắt phần trước dấu chấm của hostname, không kiểm chứng DNS. Xem [hostname trong net-tools](https://man7.org/linux/man-pages/man1/hostname.1.html).

Không dùng lệnh domainname để “đặt miền DNS” cho máy. Lệnh đó liên quan tên miền NIS/YP trong ngữ cảnh truyền thống; nó không tạo miền DNS hoặc thay search domain của resolver.

## 5. /etc/hosts: cú pháp và phạm vi

### 5.1. Một dòng gồm địa chỉ, tên chuẩn và alias

Cú pháp:

~~~text
IP_address canonical_hostname [aliases...]
~~~

Ví dụ:

~~~text
192.0.2.20   lab-web01.lab.example.test   lab-web01
~~~

Tên ngay sau địa chỉ là tên chuẩn của mục; các tên sau là alias. Có thể dùng khoảng trắng hoặc tab; phần sau dấu # là chú thích. Tệp có thể chứa địa chỉ IPv4 và IPv6. Xem [hosts(5)](https://man7.org/linux/man-pages/man5/hosts.5.html).

Alias trong hosts không phải bản ghi CNAME do DNS server cung cấp. Tệp cũng không chứa cổng, URL, CIDR hoặc wildcard theo kiểu cấu hình web. Các ví dụ sau không phải mục hosts đúng cho mục tiêu này:

~~~text
# Khong dung:
# https://lab-web01.lab.example.test
# 192.0.2.20:443 lab-web01.lab.example.test
# 192.0.2.20/24  lab-web01.lab.example.test
# 192.0.2.20    *.lab.example.test
~~~

Muốn trỏ nhiều tên cụ thể đến một địa chỉ, liệt kê các tên cụ thể. Muốn quản lý một vùng lớn có wildcard và nhiều loại bản ghi, dùng dịch vụ DNS thích hợp thay vì cố mở rộng hosts.

### 5.2. Vì sao Ubuntu thường dùng 127.0.1.1?

Một cách bố trí cục bộ thường gặp:

~~~text
127.0.0.1   localhost
127.0.1.1   lab-web01.lab.example.test lab-web01

::1         localhost ip6-localhost ip6-loopback
~~~

`127.0.1.1` thuộc vùng loopback IPv4. Mục đó giúp máy phân giải tên chính nó theo chính sách cục bộ, kể cả khi IP của card có thể đổi. Nó không gán thêm một địa chỉ LAN và không tạo một máy thứ hai.

Đặt FQDN trước alias ngắn giúp biểu diễn rõ tên chuẩn mong muốn của mục. Kết quả tên chuẩn mà một API trả về vẫn phụ thuộc đường phân giải và nguồn được dùng; hãy kiểm tra thay vì hứa rằng mọi máy sẽ có cùng kết quả.

Đừng xóa localhost hoặc các mục IPv6 sẵn có chỉ để làm tệp ngắn giống ví dụ. Mẫu là phần liên quan đến bài, không phải toàn bộ nội dung phải thay vào mọi hệ thống.

### 5.3. Mục loopback không dùng để công bố dịch vụ cho máy khác

Trên một client khác, dòng:

~~~text
127.0.1.1   lab-web01.lab.example.test lab-web01
~~~

sẽ trỏ tên ấy về loopback của **chính client**, không trỏ về máy chủ. Nếu mục tiêu là client lab truy cập server ở `192.0.2.20`, client cần ánh xạ đến địa chỉ LAN thật của server hoặc dùng DNS đã được cấu hình.

Hai tình huống cần tách:

| Máy đang được chỉnh | Mục tiêu | Địa chỉ mẫu |
| --- | --- | --- |
| Chính máy lab-web01 | Tự phân giải tên cục bộ theo chính sách loopback | `127.0.1.1` |
| Client của dịch vụ | Tìm đúng địa chỉ mạng server | `192.0.2.20` |

Đừng ghép hai cách thành hai dòng mâu thuẫn cho cùng tên rồi chờ resolver tự biết ý định. Một host có thể có nhiều địa chỉ theo thiết kế, nhưng danh sách địa chỉ phải được quản lý và kiểm tra trên đúng môi trường sử dụng.

## 6. Đường phân giải tên: vì sao các lệnh cho kết quả khác nhau?

### 6.1. NSS quyết định các nguồn được hỏi

Trên nhiều ứng dụng Linux dùng glibc, quá trình tìm địa chỉ đi qua Name Service Switch, viết tắt NSS. Dòng hosts trong `/etc/nsswitch.conf` chỉ ra nguồn và các hành động khi tra cứu. Nguồn có thể gồm files, dns, resolve, myhostname, mDNS hoặc nguồn khác đã cài.

Ví dụ tối giản để giải thích:

~~~text
hosts: files dns
~~~

Trong mô hình này, files được hỏi trước DNS. Đây không phải nội dung bắt buộc thay vào máy của bạn. Các điều kiện như `[NOTFOUND=return]` hoặc `[!UNAVAIL=return]` còn có thể thay đổi việc tiếp tục hay dừng; đừng chỉ đếm thứ tự từ trái sang phải rồi bỏ qua điều kiện. Xem [nsswitch.conf](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

Không có quy luật chung “hosts luôn thắng DNS” cho mọi ứng dụng và mọi môi trường. Một ứng dụng có resolver riêng, dùng DNS qua HTTPS hoặc chạy trong container có thể đi đường khác.

### 6.2. Phân biệt các phép kiểm tra

| Lệnh hoặc công cụ | Lớp được hỏi | Giới hạn |
| --- | --- | --- |
| `hostname`, `uname -n` | Tên runtime của hệ thống | Không xác nhận tên phân giải được |
| `hostnamectl --static` | Static hostname | Không xác nhận DNS hoặc hosts |
| `hostname -f` | Tên chuẩn qua cơ chế phân giải cho hostname hiện tại | Có thể phụ thuộc dữ liệu cục bộ |
| `getent hosts NAME` | Cơ sở dữ liệu hosts qua NSS | Có thể từ hosts, DNS hoặc module khác |
| `getent ahosts NAME` | Kết quả getaddrinfo qua NSS | Có thể có nhiều dòng cho các loại socket |
| `resolvectl query NAME` | systemd-resolved | Có thể trả dữ liệu cục bộ hoặc tên tổng hợp |
| `dig @DNS NAME TYPE` | DNS server được chỉ rõ | Không mô phỏng đầy đủ đường NSS của ứng dụng |

`getent ahosts` có thể hiển thị một địa chỉ nhiều lần với STREAM, DGRAM và RAW. Điều đó không tự chứng minh có nhiều bản ghi DNS trùng. Xem [getent](https://man7.org/linux/man-pages/man1/getent.1.html).

Systemd-resolved có thể đọc hosts và tự tạo câu trả lời cho tên cục bộ. Vì thế ngay cả truy vấn đến stub resolver trên máy cũng chưa phải bằng chứng rằng DNS upstream có bản ghi. Tham khảo [các nguồn dữ liệu của systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

Module nss-myhostname cũng có thể giúp tên máy hiện hành phân giải được mà không cần một dòng hosts riêng. Nếu máy có cơ chế này, thành công của getent không chứng minh bạn đã sửa hosts đúng. Hãy đọc nguồn thực tế trước khi thêm dòng thừa. Xem [nss-myhostname](https://www.freedesktop.org/software/systemd/man/latest/nss-myhostname.html).

### 6.3. Kiểm tra riêng dữ liệu trong tệp hosts

Trên Ubuntu có getent của glibc, có thể chọn nguồn files cho cơ sở dữ liệu hosts:

~~~bash
getent -s files hosts lab-web01
getent -s files hosts lab-web01.lab.example.test
~~~

Phép kiểm tra này hữu ích sau khi chỉnh hosts vì nó tách khỏi các nguồn NSS còn lại. Sau đó vẫn phải chạy getent thông thường để kiểm tra đường mà ứng dụng dùng. Nếu getent của môi trường khác không hỗ trợ tùy chọn, đọc trực tiếp đúng dòng và dùng công cụ phù hợp với môi trường; không coi lỗi tùy chọn là lỗi DNS.

Nếu cần kiểm chứng DNS lab, có công cụ dig và DNS thật được phép truy vấn:

~~~bash
dig @192.0.2.53 lab-web01.lab.example.test. A
dig @192.0.2.53 lab-web01.lab.example.test. AAAA
~~~

`192.0.2.53` chỉ là DNS minh họa. Thay bằng server lab thật; đọc mã phản hồi, phần trả lời và server sử dụng. Không có bản ghi AAAA có thể đúng nếu lab chỉ cấp IPv4. Công cụ DNS được mô tả trong [tài liệu BIND về dig](https://bind9.readthedocs.io/en/stable/manpages.html#dig-dns-lookup-utility).

## 7. Quy trình đổi hostname trong lab Ubuntu

### 7.1. Phạm vi và dữ kiện

Lab chính là một máy Ubuntu dùng systemd, được phép đổi tên cục bộ. Máy không phải node cluster, không tham gia miền xác thực và không có phần mềm ràng buộc tên cũ. Tệp hosts theo chính sách cục bộ, không bị công cụ khác ghi lại.

| Mục | Trước | Sau |
| --- | --- | --- |
| Static hostname | `lab-old01` | `lab-web01` |
| Tên runtime mục tiêu | `lab-old01` | `lab-web01` |
| FQDN cục bộ mong muốn | `lab-old01.lab.example.test` | `lab-web01.lab.example.test` |
| Mục tự phân giải | `127.0.1.1` gắn với tên cũ | `127.0.1.1` gắn với tên mới |
| Pretty hostname | Giữ giá trị ban đầu | Không đổi trong lab chính |
| IP giao diện | Giữ kế hoạch hiện có | Không đổi |

Đây là thay đổi cục bộ. Nó không bao gồm tạo bản ghi DNS, đổi IP, cập nhật chứng thư, đổi tên client khác hay đăng ký vào miền. Nếu muốn người dùng khác tìm thấy tên mới, cần một hạng mục riêng ở nguồn phân giải họ sử dụng.

Với hệ thống thật, kiểm kê trước các phụ thuộc: cấu hình cluster, agent giám sát, inventory, ghi log, backup, mail, chứng thư và tài khoản dịch vụ. Một phần mềm có thể dùng hostname lúc khởi động và giữ lại trong runtime. Chọn cửa sổ và các kiểm tra tương ứng, thay vì restart tất cả dịch vụ theo thói quen.

### 7.2. Xác định công cụ sở hữu tên

Trước khi chỉnh, xác nhận máy có dùng cloud-init, công cụ quản lý cấu hình hoặc cơ chế container nào quản lý hostname/hosts không. Đọc thông tin của đúng môi trường và nguồn quản lý được chấp thuận.

Cloud-init có các thiết lập riêng cho hostname và việc quản lý hosts. Ví dụ, quản lý hosts bằng template có thể ghi lại tệp ở các lần chạy theo vòng đời của nó. Không tắt toàn bộ cloud-init chỉ để giữ một dòng tên; xử lý ở nguồn sở hữu phù hợp. Tham khảo [các module hostname và hosts của cloud-init](https://docs.cloud-init.io/en/latest/reference/modules.html#update-etc-hosts).

Trong container, hostname có thể thuộc UTS namespace do runtime đặt; /etc/hosts có thể là tệp được mount hoặc sinh tự động. Khi đó sửa bên trong container hoặc chạy hostnamectl có thể không phù hợp. Hãy đổi qua cấu hình runtime/orchestrator được quản lý, không áp dụng quy trình VM của lab một cách máy móc.

### 7.3. Sao lưu các tệp và ghi tên runtime

Các lệnh dưới đây chạy trong Bash trên Ubuntu. Lab giả định /etc/hostname và /etc/hosts là tệp đang tồn tại:

~~~bash
sudo test -f /etc/hostname
sudo test -f /etc/hosts
sudo install -d -m 0700 /root/hostname-changes
CHANGE_DIR=$(sudo mktemp -d /root/hostname-changes/change.XXXXXXXX)

sudo cp -a -- /etc/hostname "$CHANGE_DIR/hostname.before"
sudo cp -a -- /etc/hosts "$CHANGE_DIR/hosts.before"
sudo cmp -- /etc/hostname "$CHANGE_DIR/hostname.before"
sudo cmp -- /etc/hosts "$CHANGE_DIR/hosts.before"

OLD_STATIC=$(hostnamectl --static)
OLD_RUNTIME=$(hostname)
printf 'Backup: %s\nStatic: %s\nRuntime: %s\n' "$CHANGE_DIR" "$OLD_STATIC" "$OLD_RUNTIME"
~~~

Chạy từng bước, dừng nếu lỗi. Ghi lại đường dẫn backup và các tên thực tế vào kế hoạch; biến shell không tự có ở phiên đăng nhập mới.

Lab không đổi pretty hostname. Nếu bạn chọn thực hành phần pretty riêng, ghi giá trị ban đầu và tình trạng tệp /etc/machine-info trước; bảo đảm có hành động đảo ngược đúng phạm vi. Đừng xóa cả machine-info chỉ vì muốn xóa một nhãn.

Điểm quay lại cần bao gồm cả tên runtime. Chép lại /etc/hostname mà chưa cập nhật runtime có thể để máy đang chạy vẫn dùng tên mới cho đến một thời điểm khác.

### 7.4. Chuẩn bị dòng hosts cho tên mới

Mở bằng editor có quyền phù hợp:

~~~bash
sudoedit /etc/hosts
~~~

Trong lab, sửa dòng tên máy cũ thành:

~~~text
127.0.1.1   lab-web01.lab.example.test lab-web01
~~~

Giữ các mục localhost, IPv6 và các host khác đang cần. Không thay tất cả chuỗi lab-old01 trên toàn hệ thống bằng một lệnh tìm/thay không giới hạn. Dữ liệu cũ có thể là tên dịch vụ hoặc tên máy khác không thuộc phạm vi này.

Kiểm tra trước khi đổi tên runtime:

~~~bash
sudo diff -u -- "$CHANGE_DIR/hosts.before" /etc/hosts
getent -s files hosts lab-web01
getent -s files hosts lab-web01.lab.example.test
~~~

Diff trả mã 1 khi có khác biệt; cần đọc khác biệt chứ không coi mã đó là lỗi cú pháp. Phép tra cứu files cần thấy đúng địa chỉ và tên chuẩn mong muốn của lab. Nếu có dòng mâu thuẫn, sửa tại nguồn thay vì đặt thêm cùng tên ở cuối tệp.

### 7.5. Đặt static và runtime có chủ đích

Trước hết xem cú pháp phiên bản cài:

~~~bash
hostnamectl --help
hostnamectl --version
~~~

Các phiên bản mới có động từ hostname; lab dùng hai thao tác tường minh:

~~~bash
sudo hostnamectl --static hostname lab-web01
sudo hostnamectl --transient hostname lab-web01
~~~

Mục đích là đặt tên static và giá trị runtime/transient mục tiêu, giữ pretty hostname. Một static hợp lệ có ưu tiên trong mô hình systemd, nên lời nhắc về transient cần được đọc theo chính sách đó.

Với phiên bản dùng cú pháp set-hostname, dùng cặp tương ứng **thay cho** cặp trên:

~~~bash
sudo hostnamectl --static set-hostname lab-web01
sudo hostnamectl --transient set-hostname lab-web01
~~~

Không cần chạy cả hai cặp. Cú pháp cũ được mô tả trong [hostnamectl trên Ubuntu 20.04](https://manpages.ubuntu.com/manpages/focal/man1/hostnamectl.1.html), còn động từ hostname được mô tả trong [hostnamectl trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/hostnamectl.1.html).

Nếu dùng lệnh không chọn loại, công cụ có thể tác động nhiều loại tên cùng lúc và xử lý pretty hostname theo quy tắc của nó. Khi muốn giữ một loại, hãy chọn rõ loại thay vì suy từ một lệnh ngắn.

Thao tác thành công thường có thể không in một thông báo dài. Kiểm tra mã trả về và đọc trạng thái ở bước sau. Không reboot để che một lệnh đã báo lỗi.

### 7.6. Xác minh ngay sau thay đổi

~~~bash
hostnamectl --static
hostnamectl --transient
hostname
uname -n
cat /etc/hostname
getent -s files hosts lab-web01
getent hosts lab-web01
getent ahosts lab-web01.lab.example.test
hostname -f
~~~

Đối chiếu từng kết quả:

- Static và tên runtime theo mục tiêu lab.
- /etc/hostname chứa tên mong muốn.
- Nguồn files chứa mục mới đúng cú pháp.
- Đường phân giải thông thường trả kết quả phù hợp chính sách.
- hostname -f trả tên chuẩn dự kiến nếu đường resolver của môi trường hỗ trợ cách bố trí lab.

Nếu hostname -f khác trong khi các phần khác đúng, điều tra NSS và nguồn chuẩn trả về. Đừng sửa ngẫu nhiên tên kernel thành FQDN chỉ để ép một dòng output. Tên chuẩn từ resolver và tên hệ thống là hai dữ kiện khác nhau.

Mở một shell hoặc kết nối mới để quan sát prompt nếu cần, nhưng dùng lệnh trên làm bằng chứng chính. Việc đổi hostname cục bộ không yêu cầu apply Netplan hoặc restart toàn bộ mạng. Với một ứng dụng giữ tên cũ trong runtime, xử lý theo tài liệu của ứng dụng và phạm vi đã lập.

### 7.7. Pretty hostname là phần thực hành riêng

Nếu lab cho phép thay nhãn hiển thị và đã ghi giá trị ban đầu, trên phiên bản có động từ hostname:

~~~bash
sudo hostnamectl --pretty hostname "Máy thực hành web 01"
hostnamectl --pretty
hostnamectl --static
~~~

Với cú pháp cũ, dùng set-hostname cùng --pretty. Xác nhận static vẫn là tên ngắn đã chọn. Pretty có dấu cách hoặc tiếng Việt không làm nó trở thành tên phải đưa vào /etc/hosts.

Không mặc định nhãn pretty được mọi môi trường desktop hay ứng dụng hiển thị giống nhau. Tiêu chí của phần này là giá trị quản lý được đọc lại đúng và static/runtime vẫn phù hợp mục tiêu.

## 8. Hoàn tác khi kết quả không đạt

Lab chính bắt đầu với static hostname không rỗng là lab-old01 và chỉ thay hostname/hosts. Dùng lại đúng backup của đợt thay đổi, không chọn bản sao theo phỏng đoán.

Nếu còn cùng shell, các biến đã có; nếu mở console mới, gán lại bằng dữ liệu thực tế đã ghi. Ví dụ tên thư mục dưới đây phải thay bằng thư mục thật:

~~~bash
CHANGE_DIR=/root/hostname-changes/change.ABC12345
OLD_STATIC=lab-old01
OLD_RUNTIME=lab-old01
~~~

Đọc lại backup và xác nhận đúng máy, đúng đợt. Phục hồi hosts trước để tên cũ có ánh xạ cần thiết:

~~~bash
sudo cp -a -- "$CHANGE_DIR/hosts.before" /etc/hosts
~~~

Với cú pháp hostname của phiên bản mới:

~~~bash
sudo hostnamectl --static hostname "$OLD_STATIC"
sudo hostnamectl --transient hostname "$OLD_RUNTIME"
~~~

Với phiên bản dùng set-hostname, thay hai động từ cho phù hợp. Sau khi công cụ hoàn tất, nếu cần phục hồi chính xác nội dung tệp ban đầu của lab:

~~~bash
sudo cp -a -- "$CHANGE_DIR/hostname.before" /etc/hostname
sudo cmp -- "$CHANGE_DIR/hostname.before" /etc/hostname
sudo cmp -- "$CHANGE_DIR/hosts.before" /etc/hosts
~~~

Bước chép tệp không tự thay runtime, vì vậy hai thao tác qua hostnamectl và kiểm tra runtime vẫn cần thiết. Trong một môi trường mà tên ban đầu đến từ transient hoặc không có tệp static, kế hoạch đảo ngược khác lab này; không tự tạo một tên static mới rồi gọi đó là phục hồi.

Đọc lại:

~~~bash
hostnamectl --static
hostname
cat /etc/hostname
getent -s files hosts lab-old01
getent hosts lab-old01
hostname -f
~~~

Nếu đã đổi pretty, phục hồi riêng giá trị pretty ban đầu theo kế hoạch. Nếu đã sửa nguồn cloud-init, DNS hoặc công cụ quản lý, hoàn tác các nguồn ấy bằng quy trình riêng; backup hosts không đảo ngược bản ghi DNS.

Không xóa machine-id, khóa SSH hoặc tài khoản để “trả tên về cũ”. Không reboot khi chưa biết tên trên đĩa và runtime đang khác nhau ở đâu. Chỉ kết thúc hoàn tác khi các lớp đã được kiểm chứng đúng điểm quay lại.

## 9. Từ tên cục bộ đến dịch vụ mà máy khác truy cập

### 9.1. Kiểm tra trên đúng máy sử dụng tên

Một phép getent trên chính server chỉ nói về đường phân giải ở server. Nếu client không dùng hosts đã sửa, client có thể vẫn không biết tên mới hoặc nhận một địa chỉ khác từ DNS.

Để chứng minh truy cập từ client lab:

1. Xác định client sẽ lấy dữ liệu tên từ hosts hay DNS.
2. Kiểm tra trên chính client rằng tên trả về địa chỉ mạng của server.
3. Kiểm tra đường mạng đến địa chỉ ấy.
4. Kiểm tra dịch vụ tại cổng thật và theo tên mà người dùng sẽ dùng.
5. Nếu có TLS, kiểm tra chứng thư tương ứng với tên yêu cầu.

Đừng sao chép dòng loopback của server sang client. Đừng sửa server hosts rồi chờ mọi máy tự đồng bộ. Với nhiều máy, dùng nguồn quản lý tập trung hoặc DNS thay vì chỉnh từng tệp thủ công không có kiểm soát.

### 9.2. Forward, reverse và tên mà ứng dụng công bố

Các quan hệ có thể khác nhau:

| Quan hệ | Ví dụ |
| --- | --- |
| Forward | lab-web01.lab.example.test → địa chỉ IP |
| Reverse | địa chỉ IP → tên trong PTR DNS |
| Hostname hệ thống | lab-web01 |
| Tên dịch vụ công bố | portal.lab.example.test |

Thêm một dòng hosts không tạo bản ghi PTR phía DNS. Kết quả tra ngược qua NSS cục bộ cũng có thể chịu ảnh hưởng của nguồn cục bộ. Nếu ứng dụng yêu cầu forward/reverse nhất quán, cần kiểm chứng với đúng DNS và mạng sử dụng ứng dụng ấy.

Một máy có nhiều địa chỉ hoặc một IP phục vụ nhiều tên không nhất thiết có một phép tra ngược trả mọi tên ấy. Lập chính sách tên chuẩn theo yêu cầu của dịch vụ, không để kết quả ngẫu nhiên từ thứ tự nguồn quyết định danh tính vận hành.

### 9.3. /etc/hosts không sửa chứng thư hoặc cấu hình ứng dụng

Nếu hosts trỏ portal.lab.example.test đến đúng máy nhưng HTTPS báo tên không khớp, cần xem tên trong chứng thư, SNI và cấu hình dịch vụ. Không tắt kiểm tra TLS để biến phép thử thành “thành công”.

Nếu dịch vụ chỉ lắng nghe trên loopback, client ở xa vẫn không vào được dù phân giải tên đúng. Nếu dịch vụ chọn virtual host theo tên, thử bằng IP có thể nhận nội dung khác thử bằng tên. Vì thế tên → IP đúng là một bước, chưa phải toàn bộ xác minh ứng dụng.

Một bản ghi tạm trong hosts có thể dùng để kiểm tra trước khi thay DNS, nhưng cần ghi người sở hữu, mục tiêu và thời điểm bỏ. Khi DNS thay đổi sau này, mục hosts bị quên có thể tiếp tục ghim client vào IP cũ.

## 10. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Điều cần đọc | Hướng xử lý |
| --- | --- | --- |
| hostnamectl mới nhưng prompt còn tên cũ | hostname, uname -n và cách prompt tạo chuỗi | Kiểm tra bằng lệnh; mở shell mới nếu cần |
| Static mới nhưng transient còn khác | Từng loại hostname, ưu tiên static | So mục tiêu đã chọn; không suy một dòng khác là toàn bộ thay đổi thất bại |
| hostname đổi nhưng /etc/hostname chưa đổi | Lệnh đã dùng, static hay transient, nguồn quản lý | Đặt đúng loại qua công cụ quản lý phù hợp |
| Chỉ sửa /etc/hostname, runtime còn cũ | Nội dung tệp và hostname hiện hành | Cập nhật qua hostnamectl theo kế hoạch |
| hostname -f chỉ trả tên ngắn | Mục hosts, tên chuẩn, NSS, dữ liệu DNS | Điều tra đường phân giải; không nối chuỗi để che lỗi |
| hostname -f lỗi | Hostname hiện tại có phân giải được không | Kiểm tra files và NSS trước khi đổi DNS |
| getent được nhưng dig đến DNS trả NXDOMAIN | Hosts, nguồn tổng hợp, DNS thật được hỏi | Phân biệt cục bộ với DNS upstream |
| Sửa hosts nhưng ứng dụng chưa đổi | Cache ứng dụng, resolver riêng, container | Kiểm tra trong đúng môi trường, làm mới theo tài liệu ứng dụng |
| Client kết nối về chính nó | Hosts của client có dùng 127.x hoặc ::1 không | Dùng địa chỉ mạng thật của server nếu mục tiêu là truy cập từ xa |
| Sau boot tên/hosts lại đổi | Cloud-init, template, công cụ quản lý, runtime container | Sửa ở nguồn sở hữu, kiểm tra vòng đời |
| hostnamectl báo không kết nối được bus | Có systemd/D-Bus đúng môi trường không | Không mặc định đây là lỗi tên; xem VM, WSL hoặc container |
| Tên được nhưng HTTPS lỗi | Chứng thư và cấu hình dịch vụ | Sửa lớp ứng dụng, giữ kiểm tra danh tính |
| sudo cảnh báo unable to resolve host | Tên runtime, hosts và NSS cục bộ | Khôi phục khả năng phân giải đúng tên máy |

Nếu sudo cảnh báo không phân giải được host sau đổi tên, trước tiên đối chiếu tên runtime với dòng hosts liên quan. Không thêm tên vào dòng localhost một cách ngẫu nhiên hoặc xóa mọi alias. Nếu quyền quản trị bị ảnh hưởng, dùng console/quyền root đã chuẩn bị để phục hồi đúng tệp; đừng dùng sự cố đó làm lý do thay firewall hoặc DNS toàn hệ thống.

Một service hostnamed không ở trạng thái chạy thường trực chưa tự chứng minh lỗi: nó có thể được kích hoạt khi có yêu cầu và dừng khi không sử dụng. Nếu hostnamectl thất bại, đọc thông báo và môi trường D-Bus thực tế. Tham khảo [systemd-hostnamed](https://www.freedesktop.org/software/systemd/man/latest/systemd-hostnamed.service.html).

Đừng làm mới cache hoặc restart mọi dịch vụ như bước đầu. Ghi chính xác nguồn đang trả kết quả cũ, rồi làm mới phần có liên quan theo tài liệu của nó. Nếu tên sai đã có trong DNS, flush cache cục bộ không sửa dữ liệu nguồn sai.

## 11. Bài thực hành và câu hỏi tự giải

Các tình huống độc lập. Không cộng dồn các sửa đổi hosts hoặc tên giữa các ca.

### Bài thực hành — Đổi tên cục bộ có kiểm chứng

Dùng VM Ubuntu lab với static hostname ban đầu đã ghi, có quyền sudo và console. Chuẩn bị tên ngắn mới, FQDN lab và chính sách tự phân giải cục bộ. Nếu dùng cách bố trí 127.0.1.1 của bài, không yêu cầu có DNS để hoàn thành phần cục bộ.

Yêu cầu:

1. Ghi static, transient, pretty, runtime và dòng NSS hosts trước thay đổi.
2. Sao lưu hostname/hosts và chứng minh bản sao khớp.
3. Sửa mục hosts được chọn, giữ các dòng không liên quan.
4. Dùng đúng cú pháp hostnamectl của phiên bản để đặt tên theo kế hoạch.
5. Đọc lại tệp, tên runtime, kết quả files và NSS thông thường.
6. Giải thích kết quả hostname -f thay vì chỉ chép đầu ra.
7. Thực hiện nhánh hoàn tác trong lab và kiểm chứng điểm ban đầu.
8. Phân biệt rõ kiểm tra cục bộ nào đã đạt, DNS nào chưa được dựng hoặc chưa kiểm chứng.

Không cần tạo đầu ra giả của dig khi lab chưa có DNS. Kết quả “chưa có điều kiện kiểm chứng DNS upstream” là mô tả đúng giới hạn, không được thay bằng “DNS đã đúng”.

### Tình huống A — Tên ngắn và FQDN

Máy tự nhận `lab-db02`. Tên đầy đủ theo kế hoạch là `lab-db02.lab.example.test`.

Hãy xác định tên ngắn, phần miền và FQDN. Search domain lab.example.test có tự đặt hostname máy thành lab-db02 không? Lệnh domainname có phù hợp để đăng ký tên ấy vào DNS không?

### Tình huống B — Thứ tự tên trên dòng hosts

Hai mục độc lập:

~~~text
# Cach 1
127.0.1.1 lab-app01.lab.example.test lab-app01

# Cach 2
127.0.1.1 lab-app01 lab-app01.lab.example.test
~~~

Trong từng dòng, tên nào là tên chuẩn của mục, tên nào là alias? Nếu chính sách lab muốn biểu diễn FQDN làm tên chuẩn, cách nào thể hiện ý định rõ hơn? Có nên đặt cả hai dòng cho cùng tên để “tăng độ chắc chắn” không?

### Tình huống C — Local được, DNS chưa có

Sau khi sửa hosts trên server, getent trả đúng dữ liệu mong muốn và hostname -f có tên đầy đủ. Hỏi DNS lab bằng dig lại nhận NXDOMAIN.

Điều đó có nhất thiết là hai công cụ bị lỗi không? Có thể tuyên bố máy khác đã dùng tên mới được chưa?

### Tình huống D — Dòng loopback ở client

Một client được thêm:

~~~text
127.0.1.1 lab-web01.lab.example.test lab-web01
~~~

Server thật của lab có địa chỉ 192.0.2.20. Vì sao client không đến server theo ý định? Sửa loại dữ liệu nào trên client nếu lab được thiết kế dùng hosts?

### Tình huống E — Pretty hostname

Người vận hành đặt pretty hostname là “Máy cơ sở dữ liệu 02”, sau đó dùng nguyên chuỗi đó làm đích SSH và muốn thêm nó vào DNS.

Cần phân biệt hai loại tên nào? Nếu chỉ muốn đổi nhãn hiển thị, bằng chứng nào cho thấy static hostname vẫn được giữ?

### Tình huống F — Chỉ sửa tệp rồi reboot

Người quản trị sửa /etc/hostname nhưng không ghi nhận runtime, không biết cloud-init có quản lý hosts không. Họ dự định reboot để kiểm tra và xóa hosts nếu tên vẫn sai.

Kế hoạch thiếu những bước nào? Vì sao xóa toàn bộ hosts không phải cách điều tra có cơ sở?

## 12. Gợi ý tự đối chiếu

### Đáp án A

Tên ngắn là lab-db02, phần miền là lab.example.test, FQDN theo kế hoạch là lab-db02.lab.example.test. Search domain cung cấp ngữ cảnh cho một số truy vấn tên, không tự đặt hostname hoặc tạo bản ghi. Domainname không phải lệnh đăng ký tên DNS; cần thao tác ở nguồn hostname và hệ thống DNS đúng phạm vi.

### Đáp án B

Cách 1 có FQDN làm tên chuẩn, tên ngắn là alias. Cách 2 có tên ngắn làm tên chuẩn, FQDN là alias. Cách 1 thể hiện ý định FQDN chuẩn rõ hơn cho lab.

Không thêm cả hai như cách chống lỗi. Các mục mâu thuẫn làm việc giải thích tên chuẩn khó hơn. Cần giữ một cách bố trí có chủ đích và kiểm chứng trên đường resolver thực tế.

### Đáp án C

Không nhất thiết lỗi công cụ. NSS cục bộ có thể dùng hosts trong khi DNS server chưa có bản ghi. Hostname -f có thể phản ánh dữ liệu cục bộ; dig chỉ rõ DNS lại hỏi một nguồn khác.

Chưa thể tuyên bố máy khác dùng tên mới được. Phải kiểm tra nguồn phân giải của máy khác và liên lạc thực tế. Nếu mục tiêu là DNS, cần bổ sung bản ghi ở hệ thống DNS được quản lý, rồi kiểm tra từ client phù hợp.

### Đáp án D

127.0.1.1 trỏ về loopback của client. Nó không chứa thông tin rằng server ở máy khác. Nếu lab dùng hosts, mục trên client cần trỏ tên đến địa chỉ mạng thật đã cấp của server, ở đây là 192.0.2.20 trong dữ liệu minh họa.

Sau khi sửa, kiểm tra files và NSS ở client rồi kiểm tra dịch vụ. Không chép dòng loopback tự phân giải của server sang mọi máy.

### Đáp án E

Pretty hostname là nhãn cho người đọc; static/runtime hostname là tên hệ thống có quy tắc phù hợp công cụ mạng. Dùng hostnamectl --pretty và --static, cùng hostname để kiểm tra. Nếu thay chỉ --pretty, static cần vẫn là tên kỹ thuật đã chọn.

Một chuỗi pretty hợp lệ không tự là tên DNS hợp lệ hoặc đích SSH đã phân giải được.

### Đáp án F

Cần ghi hiện trạng các loại hostname, nguồn quản lý, backup, chính sách hosts, cập nhật runtime qua công cụ thích hợp và kiểm chứng từng lớp trước khi xét reboot. Cũng cần biết cloud-init hoặc công cụ nào có thể ghi lại tệp.

Xóa hosts có thể mất localhost, các ánh xạ cần cho khởi động hoặc dịch vụ, đồng thời làm mất bằng chứng. Hãy sửa đúng dòng trong phạm vi và giữ đường quay lại, thay vì bỏ cả nguồn dữ liệu.

## 13. Tiêu chí hoàn thành và báo cáo

| Mục | Bằng chứng cần có |
| --- | --- |
| Tên hệ thống | Static và runtime đúng chính sách; pretty được giữ hoặc đổi có chủ đích |
| Nguồn cấu hình | /etc/hostname và bên sở hữu được xác định |
| Hosts | Đúng cú pháp, tên chuẩn/alias, địa chỉ theo mục tiêu cục bộ hoặc từ xa |
| Phân giải | Kết quả files và NSS được giải thích; không nhầm với DNS upstream |
| DNS nếu thuộc yêu cầu | Kiểm tra đúng server, bản ghi và client; ghi rõ giới hạn nếu chưa có |
| Ứng dụng nếu thuộc yêu cầu | Tên, địa chỉ, cổng và danh tính dịch vụ hoạt động theo thiết kế |
| Hoàn tác | Backup và cách phục hồi tên runtime/tệp đã kiểm chứng trong lab |

Báo cáo nên ghi phiên bản Ubuntu/systemd, tên trước/sau, tệp hoặc nguồn đã sửa, các phép kiểm tra và kết quả quan sát được. Phân biệt rõ “đã đổi tên máy”, “đã phân giải cục bộ” và “đã công bố tên qua DNS”.

Khi những lớp ấy được quản lý riêng và kiểm chứng cùng nhau, hostname trở thành một phần danh tính vận hành có thể giải thích và duy trì, thay vì chỉ là chuỗi xuất hiện trên prompt.
