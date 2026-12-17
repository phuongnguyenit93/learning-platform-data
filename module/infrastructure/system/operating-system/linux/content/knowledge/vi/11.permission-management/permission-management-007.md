# Linux capabilities và cấp quyền tối thiểu cho chương trình

Một dịch vụ cần thực hiện một thao tác đặc quyền không có nghĩa nó cần chạy toàn bộ vòng đời với quyền root. Linux capabilities chia một số đặc quyền của siêu người dùng thành những đơn vị có tên, giúp quản trị viên và chương trình chọn quyền phù hợp hơn với nhu cầu.

Tuy vậy, “chỉ có một capability” chưa đủ để kết luận quyền đã nhỏ. Một capability có thể bao phủ nhiều tài nguyên hoặc nhiều thao tác. Muốn áp dụng nguyên tắc quyền tối thiểu, cần xác định đúng hành động, phạm vi tài nguyên, danh tính chạy, cách nhận quyền và cách thu hồi.

Bài học lấy Ubuntu làm môi trường quan sát. Ví dụ chính là dịch vụ giả định `catalog-httpd` cần bind một cổng thuộc dải đặc quyền. Các lệnh thay đổi thuộc tính tệp hoặc cấu hình dịch vụ chỉ là ví dụ cho chương trình đã được triển khai và kiểm soát, không yêu cầu sửa các chương trình hệ thống trên máy học tập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích capability khác quyền mode, ACL và việc chạy bằng UID `0` thế nào.
- Phân biệt capability gắn trên tệp với các tập capability của tiến trình.
- Đọc vai trò của permitted, effective, inheritable, bounding và ambient.
- Dùng công cụ libcap và procfs để quan sát capability.
- So sánh cấp quyền trên tệp thực thi với cấp quyền tại systemd unit.
- Thiết kế một phương án giới hạn quyền cho một dịch vụ có nhu cầu cụ thể.
- Kiểm chứng và thu hồi quyền mà không nhầm trạng thái trên đĩa với tiến trình đang chạy.

## 1. Capability giải quyết vấn đề gì?

Theo mô hình truyền thống, một chương trình thường bị đặt trước lựa chọn quá rộng: chạy bằng người dùng thông thường hoặc chạy bằng root. Linux tách nhiều đặc quyền thành các capability độc lập. Ở mức nhân, capability là thuộc tính theo **luồng thực thi**; trong vận hành thường quan sát trạng thái của tiến trình hoặc luồng chính. [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)

Ví dụ, nhu cầu bind một cổng đặc quyền không đồng nghĩa phải cho ứng dụng sửa cấu hình mạng, bỏ qua quyền đọc tệp hoặc đổi chủ mọi dữ liệu.

Cách suy nghĩ:

```text
Nhu cầu cụ thể
     |
     v
Thao tác nào của nhân cần đặc quyền?
     |
     v
Có cách đáp ứng mà không cấp thêm quyền không?
     |
     v
Nếu cần capability, chọn tập nhỏ và đúng phạm vi khởi chạy
     |
     v
Quan sát trạng thái thật, kiểm tra chức năng và thu hồi được
```

Quyền tối thiểu cũng có thể đạt bằng cách không cấp capability cho ứng dụng: dùng cổng không đặc quyền, dùng một thành phần phía trước hoặc dùng cơ chế truyền socket đã mở nếu kiến trúc hỗ trợ. Cần chọn theo nhu cầu hệ thống, không mặc định thêm capability là bước đầu tiên.

## 2. Một số capability và phạm vi của chúng

| Capability | Ví dụ phạm vi đặc quyền | Điều dễ cấp thừa |
|---|---|---|
| `CAP_NET_BIND_SERVICE` | Bind cổng Internet thuộc dải yêu cầu đặc quyền | Không giới hạn tự động vào đúng một cổng ứng dụng |
| `CAP_NET_RAW` | Dùng RAW hoặc PACKET socket | Rộng hơn nhu cầu kết nối TCP/UDP thông thường |
| `CAP_NET_ADMIN` | Nhiều thao tác quản trị mạng như cấu hình interface, route và firewall | Rộng hơn nhu cầu bind một cổng |
| `CAP_DAC_OVERRIDE` | Vượt qua nhiều kiểm tra quyền truy cập tệp thông thường | Rộng hơn quyền ghi một thư mục dữ liệu cụ thể |
| `CAP_SYS_ADMIN` | Một tập rất rộng các thao tác quản trị | Dễ trở thành lựa chọn tổng quát làm mất mục tiêu thu hẹp quyền |

Phạm vi từng capability được tài liệu nhân và [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) mô tả. Không suy tên gần giống nhau thành quyền tương đương.

Ví dụ, lỗi bind không phải lý do đủ để thêm `CAP_NET_ADMIN`. Trước tiên phải biết lỗi do quyền, cổng đang dùng, địa chỉ không có trên máy hay cấu hình khác.

### Capability thường giới hạn theo loại thao tác, chưa theo từng tài nguyên

`CAP_NET_BIND_SERVICE` không mang thông tin “chỉ được bind cổng 80”. Nếu cần ràng buộc một cổng hoặc một địa chỉ, phải kết hợp thiết kế ứng dụng và các cơ chế liên quan.

Tương tự, một quyền vượt qua kiểm tra DAC không có nghĩa “chỉ bỏ qua quyền của đúng tệp nhật ký”. Nếu chỉ cần ứng dụng ghi vào một đường dẫn, chủ sở hữu, nhóm hoặc ACL thường là dữ kiện cần xử lý trước khi cấp một đặc quyền bỏ qua kiểm tra rộng.

### Namespace cũng tham gia phạm vi quyền

Một capability được xét trong ngữ cảnh user namespace và tài nguyên liên quan. Root hoặc một capability bên trong namespace không tự đồng nghĩa có quyền tương ứng trên toàn máy chủ. [user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html)

Do đó, phải ghi rõ đang quan sát trên máy chủ, trong container hay một môi trường có namespace riêng. Không dùng kết quả của một môi trường để suy nguyên trạng sang môi trường khác.

## 3. Capability không phải một dấu bật/tắt duy nhất

Một tiến trình có nhiều **tập** capability. Những tập này phục vụ các vai trò khác nhau:

| Tập | Vai trò cần nhớ |
|---|---|
| **Permitted**, thường viết `P` | Những capability tiến trình được phép đưa vào effective theo quy tắc áp dụng |
| **Effective**, `E` | Những capability nhân dùng cho kiểm tra đặc quyền hiện tại |
| **Inheritable**, `I` | Tham gia cơ chế truyền capability qua việc thực thi chương trình |
| **Bounding**, `B` | Giới hạn capability có thể nhận qua một số nhánh tính quyền khi `execve` |
| **Ambient**, `A` | Cơ chế giữ capability qua thực thi chương trình không đặc quyền trong những điều kiện nhất định |

Không đọc mọi tập như thể chúng đều đang cho phép hành động ngay lập tức.

Ví dụ, capability chỉ xuất hiện trong bounding không có nghĩa nó đang effective. Tập inheritable không có nghĩa mọi chương trình con tự động nhận toàn bộ những quyền đó vào effective.

Một tiến trình có thể có quyền trong permitted nhưng chưa bật trong effective. Chương trình có thể được thiết kế để chỉ bật trong thời gian cần dùng, rồi bỏ hoặc hạ quyền theo logic của nó.

### Kế thừa qua tạo tiến trình và qua thực thi là hai việc khác nhau

Khi tạo tiến trình con bằng `fork`, các tập capability được sao chép theo cơ chế của nhân. Khi thực thi một chương trình bằng `execve`, các tập được tính lại theo trạng thái trước đó, thuộc tính tệp và những quy tắc liên quan.

Ambient giúp duy trì capability qua thực thi chương trình không đặc quyền; một capability muốn ở ambient phải đồng thời có trong permitted và inheritable. Thực thi tệp có đặc quyền có thể làm ambient bị xóa.

Bài này không yêu cầu ghi nhớ toàn bộ công thức `execve`. Mục đích là tránh cách nói sai rằng “cấp inheritable là mọi lệnh con đều có quyền” hoặc “bounding có tên capability tức chương trình đã dùng được nó”.

## 4. Phân biệt capability của tệp và của tiến trình

| Loại thông tin | Nằm ở đâu? | Trả lời câu hỏi gì? |
|---|---|---|
| File capabilities | Thuộc tính mở rộng của tệp thực thi trong hệ thống tệp hỗ trợ | Tệp này có thông tin nào tham gia cấp quyền khi được thực thi? |
| Process/thread capabilities | Trạng thái đang sống của tiến trình hoặc luồng | Lần chạy hiện tại đang có và dùng được những capability nào? |
| Cấu hình khởi chạy | Unit, runtime hoặc công cụ quản lý | Cách hệ thống dự định thiết lập hoặc giới hạn trạng thái cho lần chạy |

Ba lớp này có thể khác nhau.

Một tệp không có file capabilities vẫn có thể được một service manager khởi chạy với ambient capability. Ngược lại, một tệp có thuộc tính capability không bảo đảm mọi lần chạy đều nhận được quyền tương ứng; bounding, no_new_privs, cách gắn hệ thống tệp và ngữ cảnh chạy có thể tác động.

Xóa thuộc tính trên tệp cũng không tự thay trạng thái một tiến trình đã chạy từ trước. Khi kiểm chứng hoặc thu hồi, cần quan sát cả trên đĩa và trong lần chạy hiện tại.

## 5. Công cụ quan sát trên Ubuntu

Các tiện ích như `getcap`, `setcap` và `capsh` được cung cấp qua gói `libcap2-bin` trên Ubuntu. Có thể kiểm tra công cụ sẵn có:

```bash
command -v getcap
command -v setcap
command -v getpcaps
command -v capsh
```

Nếu môi trường thực hành cần và được phép cài thêm:

```bash
sudo apt update
sudo apt install libcap2-bin
```

Gói và công cụ được mô tả trong tài liệu [libcap2-bin của Ubuntu](https://packages.ubuntu.com/resolute/i386/utils/libcap2-bin). Không cần cài thêm chỉ để trả lời những bài tập dữ liệu giả định trong bài này.

### Xem file capabilities

Với một tệp thực thi có thật đã xác định:

```bash
getcap /usr/local/libexec/catalog-httpd
getcap -v /usr/local/libexec/catalog-httpd
```

Đầu ra minh họa:

```text
/usr/local/libexec/catalog-httpd cap_net_bind_service=ep
```

`getcap` đọc capability gắn trên các tệp được chỉ định; `-v` còn hiển thị những mục được tìm mà không có capability. Không có dòng capability không có nghĩa mọi lần chạy chương trình đều không thể nhận quyền từ nơi khác. [getcap(8)](https://man7.org/linux/man-pages/man8/getcap.8.html)

Không cần quét đệ quy toàn hệ thống cho một vấn đề đã biết đường thực thi. Bắt đầu ở chính tệp unit hoặc chương trình thực sự đang dùng.

### Đọc ký hiệu `=ep`

Trong dạng văn bản của libcap:

- `p` liên quan đến permitted.
- `e` liên quan đến effective.
- `i` liên quan đến inheritable.

Dạng văn bản dùng các tên capability và toán tử như `=`, `+`, `-`. [cap_text_formats(7)](https://man7.org/linux/man-pages/man7/cap_text_formats.7.html)

Với file capabilities, cần nhớ effective là một cờ của thuộc tính tệp, không phải một danh sách độc lập tùy ý giống effective của tiến trình. Trong ví dụ `cap_net_bind_service=ep`, tệp mang permitted capability đó và cờ effective để nhánh thực thi phù hợp đưa quyền đã tính được vào effective.

Đây không phải quyền mode kiểu `rwx`, cũng không phải một lệnh đổi UID thành root. Việc nhận capability khi chạy vẫn phải thỏa các điều kiện của môi trường.

### Xem capabilities của shell hiện tại

```bash
capsh --print
getpcaps "$$"
```

`capsh --print` hiển thị trạng thái của tiến trình công cụ đang chạy, thường hữu ích để xem ngữ cảnh được kế thừa từ phiên. Nó không tự đại diện cho một dịch vụ khác. [capsh(1)](https://man7.org/linux/man-pages/man1/capsh.1.html)

`getpcaps` nhận PID để xem các tập capability theo cách công cụ hỗ trợ. [getpcaps(8)](https://man7.org/linux/man-pages/man8/getpcaps.8.html)

### Đọc procfs

Trong shell chính của một phiên Bash:

```bash
sed -n \
    -e '/^Uid:/p' \
    -e '/^Gid:/p' \
    -e '/^CapInh:/p' \
    -e '/^CapPrm:/p' \
    -e '/^CapEff:/p' \
    -e '/^CapBnd:/p' \
    -e '/^CapAmb:/p' \
    -e '/^NoNewPrivs:/p' \
    "/proc/$$/status"
```

Các trường `CapInh`, `CapPrm`, `CapEff`, `CapBnd` và `CapAmb` biểu diễn các tập bằng bitmask hexadecimal. `NoNewPrivs` là thuộc tính khác cần quan sát khi chẩn đoán. [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)

Đối với chương trình khác, thay bằng PID đã xác nhận. Dữ liệu của luồng chính không nhất thiết mô tả mọi thay đổi riêng của từng luồng trong một chương trình phức tạp.

Ví dụ giải mã một giá trị giả định:

```bash
capsh --decode=0000000000000400
```

Giá trị này chứa bit của `CAP_NET_BIND_SERVICE`. Dùng công cụ để đọc tên giúp tránh nhầm một số hex dài thành một UID hoặc một quyền file mode.

Nếu công cụ không nhận tên của một capability mới, kiểm tra sự tương thích giữa phiên bản nhân và thư viện/công cụ. Không suy từ tên lạ thành dấu hiệu mọi quyền đều không hợp lệ.

## 6. Xác định nhu cầu trước khi chọn capability

Một bản mô tả nhu cầu tốt có dạng:

```text
Dịch vụ catalog-httpd chạy bằng tài khoản catalog-httpd.
Nó cần bind TCP cổng 80 trong network namespace đã xác định.
Nó chỉ cần đọc cấu hình và ghi dữ liệu tại những đường dẫn riêng.
Nó không cần thay route, firewall, UID/GID hoặc đọc mọi tệp của máy.
```

Từ mô tả đó, xem xét:

1. Có thể dùng một cổng không đặc quyền ở phía ứng dụng không?
2. Có thành phần phía trước hoặc socket activation đáp ứng được không?
3. Nếu vẫn cần bind trực tiếp, hệ thống có thực sự coi cổng đó là đặc quyền không?
4. Nếu cần capability, cấp tại tệp hay tại đúng lần khởi chạy dịch vụ?
5. Những thành phần nào ứng dụng sẽ nạp hoặc chạy tiếp với quyền đó?

### Kiểm tra ngưỡng cổng trong đúng namespace

Ngưỡng cổng cần đặc quyền được điều khiển bởi `net.ipv4.ip_unprivileged_port_start` trong network namespace. Mặc định được tài liệu nhân nêu là `1024`, nhưng có thể khác, đặc biệt trong môi trường được cấu hình riêng. [IP Sysctl của Linux kernel](https://docs.kernel.org/networking/ip-sysctl.html#ip-variables)

Quan sát:

```bash
sysctl net.ipv4.ip_unprivileged_port_start
```

Nếu cổng mục tiêu đã nằm trong dải không yêu cầu đặc quyền, bind thành công không chứng minh chương trình đang có `CAP_NET_BIND_SERVICE`. Cũng không nên đổi sysctl toàn namespace chỉ để né việc phân tích đúng quyền của một dịch vụ.

Ngoài quyền, lỗi bind có thể do cổng đã có người dùng hoặc địa chỉ không hợp lệ. Cần đối chiếu thông báo lỗi và trạng thái socket thay vì thêm capability theo suy đoán.

## 7. Phương án cấp quyền trên tệp thực thi

File capabilities phù hợp khi chính sách quyền gắn với một chương trình cụ thể và bạn chủ động quản lý thuộc tính đó trong triển khai. Nó có phạm vi khác với việc chỉ cấp quyền cho một service unit.

### Điều kiện cần xác định trước

Với ví dụ `/usr/local/libexec/catalog-httpd`:

- Đây là đúng tệp thực thi chuyên dụng của ứng dụng, không phải shell hoặc trình thông dịch dùng chung.
- Tệp và những thư mục cho phép thay thế nó được quản lý bởi quy trình triển khai tin cậy.
- Đã kiểm tra các file capabilities hiện có và ghi lại trạng thái cần giữ.
- Hệ thống tệp và ngữ cảnh chạy hỗ trợ cơ chế cần dùng.
- Ứng dụng không nạp mã hoặc cấu hình có thể thực thi do đối tượng không được tin cậy tùy ý sửa.

Một đường dẫn do root sở hữu nhưng nằm trong thư mục cho người khác thay tên hoặc thay tệp vẫn cần được xem xét. Quyền trên mỗi thành phần đường dẫn có ý nghĩa đối với việc bảo vệ chương trình.

Quan sát trước:

```bash
readlink -f /usr/local/libexec/catalog-httpd
ls -l /usr/local/libexec/catalog-httpd
namei -l /usr/local/libexec/catalog-httpd
getcap -v /usr/local/libexec/catalog-httpd
```

Nếu đường dẫn là wrapper hoặc script, xác định chương trình nhị phân nào thực sự chạy. Không dựa vào việc đặt file capability trên một script như một cách tương đương với đặt trên tệp nhị phân thực thi.

### Ví dụ đặt capability

Chỉ khi đã xác nhận tập mong muốn của tệp chính là quyền bind cổng:

```bash
sudo setcap cap_net_bind_service=ep /usr/local/libexec/catalog-httpd
getcap -v /usr/local/libexec/catalog-httpd
```

`setcap` thay thuộc tính capability của tệp theo giá trị được chỉ định. Đây là thay đổi quyền, không phải lệnh quan sát. Không giả định chuỗi trên chỉ cộng một quyền và giữ nguyên mọi quyền đã có trước đó. [setcap(8)](https://man7.org/linux/man-pages/man8/setcap.8.html)

Sau đó phải kiểm tra lần chạy bằng danh tính dự kiến, quan sát effective capability và thử đúng chức năng. Chạy bằng root để thử không chứng minh người dùng không đặc quyền đã nhận được capability theo thiết kế.

### Phạm vi cấp quyền cần được hiểu rõ

Thuộc tính gắn với tệp có thể tác động đến những lần thực thi phù hợp của tệp đó, không chỉ lần chạy từ một unit có tên nhất định. Người nào được phép chạy chương trình cũng cần được xem xét trong chính sách.

Không đặt đặc quyền lên một trình thông dịch dùng chung như Bash hoặc Python chỉ để một script thuận tiện hơn. Nếu trình thông dịch có thể xử lý mã tùy ý trong ngữ cảnh nhận quyền, phạm vi người điều khiển được mã sẽ lớn hơn ứng dụng ban đầu.

Cũng không dùng một trình sửa tệp, trình nạp plugin tùy ý hoặc công cụ tổng quát được cấp capability rộng khi chỉ cần một nhiệm vụ hẹp. Giới hạn theo tên tệp thực thi không đủ nếu chương trình đó được thiết kế để làm nhiều việc tùy đầu vào.

### Gỡ thuộc tính khi không còn cần

Với tệp đã xác nhận cần gỡ toàn bộ file capabilities:

```bash
sudo setcap -r /usr/local/libexec/catalog-httpd
getcap -v /usr/local/libexec/catalog-httpd
```

`-r` gỡ capability set khỏi tệp. Nó khác với đặt một capability set rỗng; không dùng hai cách đó như thể hoàn toàn tương đương trong mọi trường hợp ambient.

Sau khi gỡ, xử lý các tiến trình đang giữ quyền theo kế hoạch vòng đời. Một lần thực thi mới không nhận quyền từ thuộc tính đã gỡ, nhưng tiến trình cũ không tự bị sửa trạng thái chỉ bởi thay đổi trên đĩa.

Khi nâng cấp hoặc thay tệp nhị phân, kiểm tra lại thuộc tính trên đúng tệp mới. Thuộc tính mở rộng không phải lời bảo đảm rằng mọi cách sao chép, giải nén hoặc cập nhật đều giữ chính sách như mong muốn.

## 8. Phương án cấp quyền tại systemd unit

Với một dịch vụ hệ thống, quản lý capability ở unit giúp gắn chính sách với đúng cách khởi chạy được quản lý. Trong ví dụ sau, tệp nhị phân không có file capabilities; system manager thiết lập quyền cho dịch vụ.

### Dữ kiện của ví dụ

- Tài khoản và nhóm `catalog-httpd` đã được tạo đúng.
- Chương trình `/usr/local/libexec/catalog-httpd` tồn tại, chạy foreground, hỗ trợ tham số `--listen` theo thiết kế của ứng dụng giả định.
- Dịch vụ cần bind `127.0.0.1:80` và không cần capability khác.
- Cổng đó cần đặc quyền trong namespace đang xét và chưa bị chiếm.
- Quyền đọc cấu hình và ghi dữ liệu đã được cấp bằng quyền tệp phù hợp.
- Không có drop-in khác mở rộng tập capability hoặc thay lệnh khởi chạy.

Đoạn unit minh họa:

```ini
[Service]
Type=exec
User=catalog-httpd
Group=catalog-httpd
ExecStart=/usr/local/libexec/catalog-httpd --listen 127.0.0.1:80
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
AmbientCapabilities=CAP_NET_BIND_SERVICE
NoNewPrivileges=yes
```

Ba dòng cuối có vai trò khác nhau:

| Cấu hình | Mục đích trong ví dụ |
|---|---|
| `CapabilityBoundingSet=` | Giữ giới hạn capability của unit ở tập đã chọn |
| `AmbientCapabilities=` | Thiết lập capability ambient để chương trình không chạy bằng UID root vẫn nhận quyền cần thiết |
| `NoNewPrivileges=yes` | Chặn việc nhận đặc quyền mới qua các lần thực thi về sau, chẳng hạn từ setuid hoặc file capabilities |

systemd hỗ trợ ambient cho dịch vụ chạy bằng người dùng không đặc quyền và thiết lập trạng thái liên quan khi đổi người dùng. Chính sách bounding cũng tác động đến những tập capability liên quan theo cách systemd mô tả. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

### Bounding không tự cấp quyền

Nếu chỉ có:

```ini
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
```

thì không thể kết luận dịch vụ chạy bằng người dùng thông thường đã có capability effective. Đây là giới hạn của cách khởi chạy, không phải một dòng “cấp capability đang hoạt động”.

Đó là lý do ví dụ dùng cả ambient cho việc nhận quyền và bounding cho việc thu hẹp tập.

### Không cộng cấu hình mà không xem tập cuối

Những chỉ thị capability có thể xuất hiện nhiều lần và có quy tắc hợp nhất; một drop-in có thể làm tập cuối khác với một dòng bạn đang nhìn. Vì vậy, cần kiểm tra unit, các drop-in và cấu hình manager đang dùng.

Ví dụ quan sát:

```bash
systemctl show catalog-httpd.service \
    -p User -p Group \
    -p CapabilityBoundingSet -p AmbientCapabilities \
    -p NoNewPrivileges -p MainPID \
    -p FragmentPath -p DropInPaths
```

Sau khi thay cấu hình thực tế, áp dụng theo quy trình quản lý unit và vòng đời dịch vụ, rồi kiểm tra tiến trình mới. Thay tệp cấu hình trên đĩa không tự sửa mọi tiến trình đang chạy.

Không dùng tiền tố đặc biệt để bỏ qua các giới hạn cho một lệnh khởi chạy rồi vẫn coi toàn bộ unit bị ràng buộc như ví dụ. Phải xem chính lệnh nào được thực thi dưới trạng thái nào.

## 9. Hiểu đúng `NoNewPrivileges`

Thuộc tính `no_new_privs` làm cho `execve` không cấp những đặc quyền mới mà tiến trình không có trước lần thực thi đó, bao gồm các cơ chế setuid/setgid và file capabilities liên quan. Khi đã đặt, thuộc tính này được kế thừa và không thể tự gỡ lại trong tiến trình. [PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html)

Điều đó không có nghĩa nó xóa tất cả capability effective đã được thiết lập. Trong thiết kế unit ở phần trước, systemd chuẩn bị quyền cần thiết cho dịch vụ; `NoNewPrivileges` không phải thao tác dọn sạch quyền đó.

Hai tình huống khác nhau:

| Tình huống | Điều cần suy ra |
|---|---|
| Tiến trình đã có capability cần thiết do launcher thiết lập | NoNewPrivileges không tự chứng minh quyền hiện có đã bị loại |
| Tiến trình chưa có capability và chỉ trông chờ file capability khi exec | NoNewPrivileges có thể chặn đường nhận quyền đó |

Vì vậy, kết hợp một tệp có `cap_net_bind_service=ep` với một môi trường `NoNewPrivs: 1` không tự bảo đảm chương trình sẽ nhận được capability từ tệp.

Đây là cơ chế giới hạn tăng quyền qua thực thi, không phải sandbox bao phủ mọi tương tác với dịch vụ khác. Một chương trình có thể yêu cầu thành phần đặc quyền khác làm việc qua IPC theo chính sách của thành phần đó; phải xét đường cấp quyền riêng.

## 10. Những điều kiện có thể làm file capability không tạo hiệu quả mong đợi

Nếu `getcap` cho thấy thuộc tính nhưng thao tác vẫn thất bại, kiểm tra lần lượt:

1. **Đúng chương trình chưa?** Unit có chạy đúng tệp, bản nhị phân mới hay một wrapper khác không?
2. **Đúng danh tính và tập effective chưa?** Đừng dùng thuộc tính tệp để thay cho quan sát trạng thái.
3. **Bounding có loại capability không?** Giới hạn của launcher, container hoặc unit có thể chặn nhánh nhận quyền.
4. **Có no_new_privs không?** Xem `NoNewPrivs` của tiến trình hoặc nơi khởi chạy.
5. **Hệ thống tệp và mount thế nào?** `nosuid` là một điều kiện khiến file capabilities không được dùng để cấp quyền qua exec.
6. **Namespace nào đang được xét?** Quyền và tài nguyên có thể thuộc ngữ cảnh khác.
7. **Ứng dụng có tự hạ quyền không?** Quyền lúc khởi động có thể khác lúc bạn quan sát.
8. **Lỗi có thật do thiếu capability không?** Cần đối chiếu lỗi, policy khác, seccomp và trạng thái tài nguyên.

Các điều kiện như no_new_privs, nosuid và ptrace tác động đến đặc quyền khi thực thi được mô tả trong [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html).

Một lệnh quan sát mount cho đúng đường dẫn:

```bash
findmnt -T /usr/local/libexec/catalog-httpd -o TARGET,OPTIONS
```

Không đổi cách gắn hoặc tắt cơ chế bảo vệ chỉ để làm một thuộc tính capability có hiệu lực. Trước hết xác định thiết kế cấp quyền nào phù hợp môi trường đang quản lý.

## 11. Kiểm chứng quyền tối thiểu

Cần ba loại bằng chứng:

| Loại bằng chứng | Câu hỏi |
|---|---|
| Danh tính và trạng thái | Chương trình chạy bằng UID/GID nào, effective capability là gì? |
| Chức năng được phép | Thao tác cần đặc quyền đã hoạt động dưới đúng danh tính chưa? |
| Giới hạn | Có quyền nào ngoài nhu cầu bị cấp kèm không, chương trình con và mã được nạp nằm trong phạm vi nào? |

Đối với `catalog-httpd`:

- Xác nhận tiến trình không chạy bằng UID `0`.
- Xác nhận `CAP_NET_BIND_SERVICE` có trong effective tại thời điểm cần bind.
- Xác nhận các capability rộng như `CAP_NET_ADMIN` hoặc `CAP_DAC_OVERRIDE` không được cấp ngoài yêu cầu.
- Kiểm tra cổng và địa chỉ ứng dụng thực sự dùng.
- Kiểm tra ứng dụng vẫn đọc cấu hình và ghi dữ liệu qua quyền tệp phù hợp.
- Đối chiếu mọi chương trình con, plugin hoặc hook có thể được thực thi với capability kế thừa.

Có thể lấy PID từ unit:

```bash
systemctl show catalog-httpd.service -p MainPID
```

Sau khi xác nhận PID khác `0` và đúng chương trình, ví dụ PID thực tế là `4312`:

```bash
getpcaps 4312
sed -n \
    -e '/^Uid:/p' \
    -e '/^CapPrm:/p' \
    -e '/^CapEff:/p' \
    -e '/^CapBnd:/p' \
    -e '/^CapAmb:/p' \
    -e '/^NoNewPrivs:/p' \
    /proc/4312/status
```

Số `4312` chỉ là ví dụ, không phải PID để dùng trên mọi máy. Tiến trình có thể restart và đổi PID; nếu dữ liệu không khớp, xác nhận lại lần chạy.

Trạng thái capability chỉ là một thời điểm. Ứng dụng có thể nhận quyền để mở tài nguyên rồi tự bỏ quyền. Ngược lại, thấy cổng đang mở không chứng minh tiến trình hiện vẫn giữ quyền đã dùng trước đó.

Không thử các thao tác phá hủy dữ liệu thật để chứng minh “không có quyền thừa”. Dùng tài nguyên kiểm thử hoặc kiểm tra cấu hình và tập quyền trong phạm vi được quản lý.

## 12. Thực hành quan sát chỉ đọc

Phần này không dùng `setcap` để sửa chương trình hệ thống và không thay cấu hình dịch vụ.

### Bước 1: xem danh tính và ngữ cảnh hiện tại

```bash
id
capsh --print
getpcaps "$$"
```

Phân biệt:

- UID/GID do `id` cung cấp.
- Capability do công cụ libcap hiển thị.
- Tập effective khác bounding thế nào.

Một shell người dùng thông thường có thể không có capability effective nhưng bounding vẫn chứa nhiều mục. Điều đó không biến shell thành tiến trình đang sử dụng tất cả những đặc quyền trong bounding.

### Bước 2: xem các bitmask

```bash
sed -n \
    -e '/^CapInh:/p' \
    -e '/^CapPrm:/p' \
    -e '/^CapEff:/p' \
    -e '/^CapBnd:/p' \
    -e '/^CapAmb:/p' \
    -e '/^NoNewPrivs:/p' \
    "/proc/$$/status"
```

Chọn một bitmask được in ra và dùng `capsh --decode` để đọc tên. Nếu tập bằng không, ghi đúng là tập đó không có bit được bật; không suy từ đó rằng mọi cơ chế quyền của hệ thống đều không tồn tại.

### Bước 3: xem một tệp thực thi đã cài

Nếu có `ping` trong môi trường:

```bash
if command -v ping >/dev/null 2>&1; then
    ping_path=$(readlink -f "$(command -v ping)")
    printf 'path=%s\n' "$ping_path"
    getcap -v "$ping_path"
fi
```

Nếu không có, ghi nhận không có chương trình đó; không cần cài chỉ để khớp ví dụ.

Không đặt trước kết luận rằng ping bắt buộc mang một capability cụ thể. Cách tạo socket, cấu hình nhóm cho ICMP và môi trường triển khai có thể khác nhau. Phép quan sát chỉ trả lời tệp trên máy hiện có thuộc tính gì.

### Bước 4: giải thích ba câu hỏi

1. Công cụ nào cho biết thuộc tính capability của tệp?
2. Công cụ hoặc tệp procfs nào cho biết capability hiện tại của một PID?
3. Vì sao kết quả hai nguồn đó có thể khác nhau?

Hoàn thành phần này khi bạn có thể phân biệt rõ dữ liệu trên đĩa, chính sách launcher và trạng thái tiến trình mà không cần cấp thêm quyền.

## 13. Bài tập phân tích cấu hình dịch vụ

### Dữ kiện

Đây là ba trường hợp giả định độc lập. Cả ba chạy một tệp nhị phân chuyên dụng không có file capabilities, bằng UID `998`. Không có thay đổi capability bên trong chương trình hoặc cơ chế cấp quyền khác.

Mạng đang xét có ngưỡng cổng đặc quyền `1024`. Cổng `80` chưa bị chiếm; ứng dụng bind địa chỉ hợp lệ. Những điều kiện ngoài capability đều cho phép.

| Trường hợp | Capability effective khi cần bind | Bounding | Ambient |
|---|---|---|---|
| A | `CAP_NET_BIND_SERVICE` | Chỉ `CAP_NET_BIND_SERVICE` | `CAP_NET_BIND_SERVICE` |
| B | Rỗng | Chỉ `CAP_NET_BIND_SERVICE` | Rỗng |
| C | `CAP_NET_BIND_SERVICE` và `CAP_NET_ADMIN` | Hai capability đó | Hai capability đó |

Ứng dụng chỉ cần bind cổng `80` và không cần đổi cấu hình mạng.

### Câu hỏi

1. Trường hợp nào có capability cần thiết để bind theo dữ kiện?
2. Vì sao bounding của B chưa đủ?
3. Trường hợp nào đã cấp thêm quyền ngoài nhu cầu được mô tả?
4. A có bị giới hạn tự động vào đúng cổng `80` không?
5. Nếu ngưỡng cổng được cấu hình thành `0` trong một môi trường khác, bind cổng `80` thành công có chứng minh effective chứa `CAP_NET_BIND_SERVICE` không?

### Tự đối chiếu

1. A và C có capability effective cần thiết. B thiếu capability effective theo dữ kiện.
2. Bounding mô tả giới hạn, không tự bật quyền vào effective.
3. C có thêm `CAP_NET_ADMIN` dù nhu cầu không yêu cầu.
4. Không. Capability bind cổng không mã hóa giới hạn chỉ một cổng cụ thể.
5. Không. Khi không còn dải cổng đặc quyền theo ngưỡng đó, phép bind không chứng minh chương trình đã có capability này.

Kết luận A tốt hơn C về tập capability cho nhu cầu đã nêu không có nghĩa A đã được kiểm chứng toàn diện. Vẫn cần xét quyền tệp, code được nạp, cấu hình và đường khởi chạy.

## 14. Bài tập phân biệt thu hồi trên tệp và tiến trình

### Dữ kiện

- Tệp `/usr/local/libexec/catalog-httpd` ban đầu có `cap_net_bind_service=ep`.
- Một tiến trình `P1` đã chạy và đang giữ `CAP_NET_BIND_SERVICE` trong effective.
- Quản trị viên gỡ toàn bộ file capabilities bằng `setcap -r`.
- Launcher không cấp ambient hoặc quyền khác.
- Không có hành động trực tiếp sửa các tập capability của `P1`.
- Những điều kiện khác của các lần chạy mới cho phép thực thi bình thường.

### Câu hỏi

1. `getcap` sau thao tác cho biết điều gì?
2. Có thể kết luận `P1` đã tự mất capability không?
3. Một lần chạy mới `P2` còn nhận capability từ thuộc tính đã gỡ không?
4. Muốn thu hồi cả trạng thái đang sống, cần kiểm tra thêm những gì?

### Tự đối chiếu

1. Nó cho biết trạng thái file capability của tệp hiện tại đã được gỡ, nếu thao tác thành công và đang kiểm tra đúng tệp.
2. Không. Thay đổi trên đĩa không tự sửa tập quyền đang có của `P1`.
3. Không còn nhận từ thuộc tính đó theo dữ kiện; vẫn phải phân biệt với những nguồn cấp khác trong hệ thống thật.
4. Cần xác định các tiến trình và chương trình con còn giữ quyền, tài nguyên đã mở, nguồn khởi chạy khác và cách dừng hoặc tái khởi chạy theo chính sách mới.

Một socket đã bind hoặc một file descriptor đã mở cũng có vòng đời riêng. Thu hồi capability không tự đóng mọi tài nguyên được tạo trước đó.

## 15. Quy trình triển khai và thu hồi có thể kiểm chứng

Một quy trình thực tế có thể gồm:

1. Ghi nhu cầu bằng thao tác, tài nguyên, danh tính và môi trường.
2. Xem có phương án đáp ứng mà không cần cấp capability cho ứng dụng không.
3. Chọn cơ chế cấp tại tệp hoặc launcher; tránh hai nguồn cấp chồng nhau nếu không có mục đích rõ ràng.
4. Ghi lại cấu hình, phiên bản chương trình và thuộc tính tệp trước thay đổi.
5. Áp dụng tập nhỏ đã được xác định.
6. Khởi chạy dưới đúng danh tính và quan sát các tập thực tế.
7. Kiểm tra chức năng cần thiết cùng phạm vi quyền ngoài nhu cầu.
8. Kiểm tra lại sau nâng cấp, thay nhị phân, đổi runtime hoặc đổi unit.
9. Khi thu hồi, gỡ đúng nguồn cấp và xử lý các tiến trình hoặc tài nguyên đang sống.
10. Lưu bằng chứng kết quả và phần chưa được xác minh.

Với một dịch vụ không cần capability nào, một chính sách launcher có thể đặt cả bounding và ambient về rỗng:

```ini
[Service]
CapabilityBoundingSet=
AmbientCapabilities=
NoNewPrivileges=yes
```

Đây là thay đổi chính sách có thể làm chức năng đặc quyền ngừng hoạt động; chỉ dùng khi phù hợp nhu cầu và đã xem tập cấu hình cuối. Nó cũng không tự xóa file capabilities khỏi chương trình trên đĩa hoặc ảnh hưởng mọi cách chạy khác của tệp đó.

## 16. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu cần giữ |
|---|---|
| “Không chạy root thì không có đặc quyền” | Người dùng không phải root vẫn có thể có capability |
| “Chỉ có một capability thì chắc chắn quyền nhỏ” | Phạm vi một capability có thể rất rộng |
| “Bounding có tên quyền thì dùng được quyền đó” | Cần xem effective và cách quyền được cấp |
| “File có `=ep` thì mọi lần chạy đều nhận được quyền” | Còn chịu điều kiện của exec và môi trường |
| “NoNewPrivileges xóa hết capability” | Nó giới hạn tăng quyền qua exec, không phải lệnh dọn mọi quyền đang có |
| “Gỡ setcap là tiến trình cũ hết quyền” | Phải xử lý trạng thái đang sống riêng |
| “Có quyền bind thì đọc được mọi cấu hình” | Quyền đọc tệp vẫn cần được cấp qua cơ chế phù hợp |
| “CAP_NET_ADMIN là cách sửa mọi lỗi mạng” | Phải xác định thao tác và nguyên nhân lỗi trước |
| “Tệp không có capability nên service không có capability” | Launcher có thể cấp quyền qua ambient |
| “Capability trong container có phạm vi như trên host” | Phải xét namespace và tài nguyên liên quan |
| “Nâng cấp giữ nguyên đường dẫn là quyền chắc chắn còn đúng” | Phải kiểm tra lại tệp mới và chính sách triển khai |

Mục tiêu của capabilities là cho phép thiết kế đặc quyền phù hợp hơn với nhiệm vụ. Kết luận quyền tối thiểu cần dựa trên tập quyền thực tế, phạm vi tài nguyên, đường khởi chạy và khả năng thu hồi, thay vì chỉ số lượng tên capability trong một lệnh.
