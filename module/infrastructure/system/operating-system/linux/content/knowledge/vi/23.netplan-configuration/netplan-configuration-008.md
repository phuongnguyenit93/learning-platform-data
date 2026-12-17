# Áp dụng từ xa bằng netplan try và chuẩn bị phương án hoàn tác

Đổi cấu hình mạng qua SSH có một điểm khó: thao tác đang thực hiện có thể cắt chính đường kết nối mà bạn cần để sửa lỗi. Địa chỉ mới có thể đúng nhưng không có route trả về máy quản trị; DNS có thể hỏng trong khi phiên SSH đang mở vẫn hoạt động. Vì vậy, thành công của lệnh chưa đủ để xác nhận thay đổi thành công.

Bài này thuộc phần **Cấu hình Netplan** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là thực hiện một thay đổi Netplan từ xa có thời hạn thử, kiểm tra bằng kết nối mới, quyết định giữ hoặc bỏ, và khôi phục được cả nguồn cấu hình lẫn trạng thái mạng khi kết quả không đạt.

## 1. Hiểu đúng cơ chế thử và phạm vi hoàn tác

### 1.1. Ba lớp phải theo dõi

| Lớp | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Nguồn cấu hình | YAML trong các nguồn Netplan | Lần áp dụng hoặc khởi động tới sẽ đọc gì? |
| Cấu hình backend | Tệp sinh cho networkd hoặc NetworkManager | Netplan đã chuyển ý định thành cấu hình nào? |
| Trạng thái đang chạy | Địa chỉ, route, DNS, giao diện và kết nối | Máy hiện đang liên lạc bằng cách nào? |

Chỉnh YAML chưa làm runtime thay đổi ngay. Ngược lại, một thao tác runtime thủ công có thể khiến mạng đang chạy khác YAML. Khi lập phương án quay lại, phải biết trạng thái ban đầu ở cả hai phía: “tệp ban đầu” và “mạng đang chạy ban đầu”.

Giả sử trước khi bắt đầu, YAML đã chứa gateway sai nhưng máy vẫn dùng gateway cũ từ runtime. Nếu chỉ sao lưu YAML đó, bạn chưa có một cấu hình tốt đã biết để phục hồi. Cần giải thích được sự khác biệt và xác lập cấu hình phục hồi trước khi đổi tiếp.

### 1.2. Netplan try làm gì?

Lệnh điển hình:

~~~bash
sudo netplan try --timeout 240
~~~

Netplan thử áp dụng cấu hình rồi chờ người vận hành xác nhận. Nếu không xác nhận trong thời hạn, nó thực hiện cơ chế quay lại. Thời hạn mặc định được tài liệu nêu là 120 giây; ví dụ dùng 240 giây để có khoảng kiểm tra phù hợp với lab. Hãy đọc lời nhắc thực tế của phiên bản đang cài. Tham khảo [netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

Điều cần nhớ: cấu hình mới đã có tác động trong lúc chờ. `try` không phải kiểm tra cú pháp thuần túy và không chạy một mạng giả lập. Nếu cấu hình làm mất đường quản trị, sự gián đoạn xảy ra ngay trong giai đoạn thử.

`netplan try` cũng không tự xác minh DNS, đăng nhập SSH hay dịch vụ ứng dụng. Người vận hành đặt tiêu chí và thực hiện kiểm tra trước khi chấp nhận.

### 1.3. Khác nhau giữa get, generate, try và apply

| Lệnh | Vai trò trong quy trình |
| --- | --- |
| `netplan get` | Đọc kết quả YAML đã hợp nhất để kiểm tra ý định |
| `netplan generate` | Sinh cấu hình backend, phát hiện một số lỗi trước khi thay runtime |
| `netplan try` | Áp dụng thử, chờ xác nhận trong thời hạn |
| `netplan apply` | Áp dụng cấu hình hiện tại, không có cửa sổ xác nhận tương đương try |

Trong sử dụng tương tác thông thường trên hệ thống đã khởi động, `generate` không áp dụng cấu hình mạng vừa sinh. Tuy nhiên, sinh thành công không xác nhận gateway, VLAN hoặc DNS có thật. Xem [netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

`apply` gọi backend để đưa cấu hình vào hệ thống đang chạy. Không cần chạy nó trước `try`; nếu làm vậy, bạn đã áp dụng thay đổi trước khi có cửa sổ thử. Sau khi `try` được xác nhận thành công, cũng không cần chạy thêm `apply` chỉ để “lưu”. Tham khảo [netplan apply](https://netplan.readthedocs.io/en/stable/netplan-apply/).

### 1.4. Hoàn tác có giới hạn

Tài liệu Netplan yêu cầu kiểm tra việc quay lại sau timeout hoặc hủy, đồng thời lưu ý các vấn đề liên quan thiết bị ảo. Vì thế kế hoạch không được dừng ở câu “hết giờ là tự tốt lại”. Cần có người hoặc kênh khác quan sát kết quả và phương án phục hồi thủ công nếu cần. Xem [các giới hạn của netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

Phạm vi hoàn tác của Netplan không bao gồm mọi thay đổi hạ tầng bạn làm cùng lúc. Firewall, security group, ACL trên switch, daemon SSH, bản ghi DNS phía server hoặc route trên router có vòng đời riêng. Nếu đổi chúng trong cùng đợt, cần phương án phục hồi riêng và phối hợp thứ tự. Lab này chỉ thay cấu hình Netplan.

## 2. Tình huống thực hành và các giả định

### 2.1. Lab một giao diện, giữ nguyên địa chỉ quản trị

Bài thực hành chính cố ý giữ nguyên IP và gateway, chỉ bổ sung một DNS nội bộ đã chuẩn bị. Người học tập trung vào quy trình thử và hoàn tác mà vẫn có một thay đổi quan sát được.

| Thành phần | Dữ kiện minh họa |
| --- | --- |
| Máy đích | Ubuntu, có sudo và Netplan |
| Giao diện | `enp1s0` |
| Backend | networkd đang quản lý giao diện |
| Resolver | systemd-resolved đang hoạt động |
| Địa chỉ quản trị | `192.0.2.20/24`, giữ nguyên |
| Gateway | `192.0.2.1`, giữ nguyên |
| DNS ban đầu | `192.0.2.53` |
| DNS bổ sung | `192.0.2.54`, phục vụ cùng vùng với DNS ban đầu |
| Miền lab | `lab.example.test` |
| Tên thử | `api.lab.example.test`, bản ghi phải được người dựng lab tạo |
| Tệp nguồn được chọn | `/etc/netplan/50-lab.yaml` đã tồn tại |
| Máy quản trị nhìn từ máy đích | Minh họa là `198.51.100.25` |
| Kênh dự phòng | Console của hypervisor hoặc console ngoài băng đã thử đăng nhập |

Các địa chỉ và tên là dữ liệu tài liệu, không phải dịch vụ đang cung cấp sẵn. Hãy thay bằng thông số thật của một lab được phép quản trị. Muốn kiểm tra liên lạc qua gateway và DNS, các thành phần ấy phải có thật và có đường trả về tương ứng. Bài không cung cấp kết quả đã chạy thành công trên một máy Ubuntu.

IP máy quản trị có thể thay đổi vì NAT, VPN hoặc bastion. Nếu SSH đi qua bastion, phía máy đích thường nhìn thấy peer của chặng SSH đến nó; đừng mặc định đó là IP laptop của bạn.

Nếu máy dùng NetworkManager, giữ renderer đang sử dụng và chọn công cụ quan sát tương ứng. Không chuyển sang networkd chỉ để khớp ví dụ. Nếu Netplan đang định danh giao diện bằng `match`, giữ cách định danh phù hợp thay vì chép tên `enp1s0`.

### 2.2. Kênh kiểm tra và kênh cứu hộ có vai trò khác nhau

Chuẩn bị ba vị trí làm việc:

1. **Phiên A:** terminal tương tác chạy `netplan try`, dành để đọc lời nhắc và xác nhận hoặc bỏ cấu hình.
2. **Phiên B:** terminal dùng kiểm tra kết nối mới và các phép thử đã chuẩn bị.
3. **Console cứu hộ:** kênh vào máy không phụ thuộc vào giao diện mạng đang sửa.

Hai phiên SSH qua cùng địa chỉ, cùng card và cùng tuyến có ích để quan sát nhưng có thể mất đồng thời. Chúng không tạo ra đường cứu hộ độc lập. Tương tự, tmux hoặc screen có thể giúp giữ phiên terminal, nhưng không cung cấp đường IP thay thế khi card mạng mất cấu hình.

Console “đã có” chỉ có giá trị khi bạn đã mở được đúng máy, đăng nhập được và có quyền phục hồi. Hãy kiểm tra trước các điều kiện ấy, kể cả phương thức đăng nhập không dựa vào dịch vụ mạng đang thay đổi. Không đợi đến khi SSH mất mới tìm tài khoản console.

## 3. Lập kế hoạch thay đổi trước khi mở trình soạn thảo

### 3.1. Xác định đường quản trị hiện tại

Trên máy Ubuntu đích:

~~~bash
printf '%s\n' "$SSH_CONNECTION"
ip -br link
ip -br address
ip -4 route show
ip -6 route show
ip rule show
~~~

Nếu có, `SSH_CONNECTION` cho biết địa chỉ và cổng hai đầu kết nối SSH hiện tại. Dùng nó như một dữ kiện để đối chiếu, không như bằng chứng về toàn bộ đường mạng. Nó không liệt kê mọi router trung gian và không thay cho kế hoạch mạng.

Tra cứu đường trả về peer quản trị bằng địa chỉ thực tế. Ví dụ minh họa:

~~~bash
ip -4 route get 198.51.100.25
ip -4 route get 198.51.100.25 from 192.0.2.20
~~~

Quan sát giao diện, next hop, địa chỉ nguồn và bảng/rule liên quan. Nếu bạn dự định đổi gateway, metric, rule hoặc địa chỉ nguồn, hãy dự đoán trước các trường đó sẽ thay đổi thế nào. SSH cần đường đi và đường trả về; một route “có vẻ đúng” ở máy chủ chưa chứng minh router bên ngoài có thể trả gói.

`ip route get` tra cứu quyết định định tuyến của kernel, không gửi phép thử đến peer. Tham khảo [ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

### 3.2. Xác định nguồn cấu hình và bên sở hữu

~~~bash
sudo netplan get
sudo netplan get ethernets.enp1s0
systemctl is-active systemd-networkd
systemctl is-active NetworkManager
systemctl is-active systemd-resolved
resolvectl status
~~~

`netplan get` trả về kết quả hợp nhất từ các nguồn Netplan. Giá trị trong một tệp riêng có thể không phải giá trị cuối cùng. Tham khảo [netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Cần biết các tệp nào thực sự đóng góp vào giao diện cần sửa. Tệp cùng tên có cơ chế che theo vị trí; các tên khác nhau được xem theo thứ tự từ điển, với scalar có thể thay thế và sequence được nối. Vì thế thêm một tệp `99-...yaml` không tự xóa toàn bộ địa chỉ, DNS hoặc route từ tệp trước. Xem [quy tắc hợp nhất Netplan](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Nếu image do cloud-init hoặc hệ thống quản lý cấu hình sở hữu, xác định nguồn được phép sửa và khả năng cấu hình bị tạo lại. Thay đổi thủ công một tệp sinh ra chưa đủ để bảo đảm tồn tại qua vòng đời máy. Tham khảo [các nguồn mạng của cloud-init](https://docs.cloud-init.io/en/latest/reference/network-config.html).

Trong lab này, giả sử `50-lab.yaml` là nguồn cần sửa, không có nguồn khác mâu thuẫn, cấu hình hiện hành đã hoạt động đúng và có thể dùng làm điểm quay lại. Khi giả định không đúng, hãy xử lý sự khác biệt trước khi chạy try.

### 3.3. Viết tiêu chí giữ và bỏ cấu hình

Trước khi sửa, điền một kế hoạch ngắn bằng dữ liệu thật:

| Mục | Ví dụ cho lab |
| --- | --- |
| Mục tiêu | Bổ sung DNS nội bộ thứ hai; giữ IP, gateway và renderer |
| Nguồn được sửa | Chỉ `/etc/netplan/50-lab.yaml` |
| Giá trị cần giữ | `192.0.2.20/24` và default route qua `192.0.2.1` |
| Thời hạn thử | 240 giây, đã tập các lệnh kiểm tra |
| Điều kiện chấp nhận | Kết nối SSH mới được; địa chỉ/route đúng; DNS hiện hành đúng; tên lab phân giải được |
| Điều kiện bỏ | Không tạo được kết nối mới, sai route, mất DNS cần thiết hoặc không đủ bằng chứng trước hạn |
| Cứu hộ | Đăng nhập console, dùng bản sao đã chỉ rõ, phục hồi nguồn rồi áp dụng và kiểm chứng |
| Kết quả dự kiến sau bỏ | Mạng và nguồn cấu hình trở về điểm tốt đã ghi nhận |

Lần đầu nên tập trình tự bằng một thay đổi nhỏ, sau đó tập nhánh không xác nhận trong một lab có console. Không cố ý phá gateway của máy sản xuất để “thử rollback”.

Nếu không có kênh phục hồi đủ tin cậy cho phạm vi thay đổi, chưa thực hiện một thay đổi có thể cắt đường duy nhất. Hãy chuẩn bị cửa sổ có console hoặc người hỗ trợ tại chỗ. Đây là quyết định kỹ thuật dựa trên khả năng phục hồi, không phải điều mà một timeout dài hơn giải quyết được.

### 3.4. Chọn thời hạn theo việc phải làm

Thời hạn cần đủ cho mạng ổn định, đăng nhập mới, kiểm tra bắt buộc và quyết định. Nếu gateway thay đổi qua một mô hình có bridge, bond, VLAN hoặc STP, thời gian hội tụ có thể lớn hơn lab Ethernet đơn giản. Đặt quá ngắn khiến bạn chưa kiểm tra xong; đặt quá dài kéo dài sự cố nếu mọi kết nối bị mất.

Chuẩn bị các lệnh kiểm tra ở phiên B trước khi bắt đầu. Thực hiện sẵn một kết nối mới và đo thời gian đăng nhập trong trạng thái bình thường. Nếu riêng quá trình xác thực đã gần hết cửa sổ thử, cần chỉnh kế hoạch, không dựa vào việc bấm xác nhận sớm.

## 4. Sao lưu nguồn và thu thập điểm quay lại

### 4.1. Sao lưu đúng tệp, ở ngoài thư mục cấu hình đang được đọc

Các lệnh dưới đây chạy trong **Bash trên máy Ubuntu đích**, không chạy trên máy Windows quản trị. Ví dụ giả định tệp nguồn đã tồn tại và chỉ một tệp sẽ được sửa:

~~~bash
NETPLAN_FILE=/etc/netplan/50-lab.yaml

sudo test -f "$NETPLAN_FILE"
sudo install -d -m 0700 /root/netplan-changes
CHANGE_DIR=$(sudo mktemp -d /root/netplan-changes/change.XXXXXXXX)
BACKUP_FILE="$CHANGE_DIR/50-lab.yaml.before"

sudo cp -a -- "$NETPLAN_FILE" "$BACKUP_FILE"
sudo cmp -- "$NETPLAN_FILE" "$BACKUP_FILE"
sudo stat -c '%a %U:%G %n' "$BACKUP_FILE"
printf 'Change directory: %s\nBackup file: %s\n' "$CHANGE_DIR" "$BACKUP_FILE"
~~~

Chạy từng bước và kiểm tra lỗi. Nếu sao lưu hoặc so sánh không thành công, dừng trước khi sửa. `cmp` không in khác biệt khi hai tệp giống nhau và trả mã 0; hãy xác nhận nó thành công.

Ghi lại hai đường dẫn thực tế vào kế hoạch phục hồi. Biến trong shell không tự xuất hiện ở console khác hoặc sau khi đăng nhập lại. Bản sao trên chính máy đích vẫn truy cập được từ console khi mạng hỏng, nhưng không bảo vệ trước hỏng đĩa; snapshot máy ảo có thể là một lớp bổ sung theo quy trình của lab.

Giữ backup ngoài các thư mục nguồn Netplan. Đừng tạo một bản sao mang tên `backup.yaml` ngay trong thư mục cấu hình rồi quên rằng nó có thể tham gia hợp nhất. Giữ quyền hạn chế vì YAML có thể chứa thông tin xác thực. Netplan khuyến nghị nguồn YAML thuộc root và chỉ root đọc, ghi. Xem [Netplan security](https://netplan.readthedocs.io/en/stable/security/).

### 4.2. Khi thay đổi nhiều tệp

Với mỗi tệp, kế hoạch phải có:

- Đường dẫn gốc, đường dẫn bản sao và cách kiểm tra bản sao.
- Hành động dự kiến: sửa, tạo mới, đổi tên hoặc chuyển ra khỏi nguồn.
- Hành động đảo ngược tương ứng.
- Công cụ sở hữu tệp và các thay đổi khác có thể diễn ra đồng thời.

Tệp mới không có bản “before” để chép lại; khi bỏ thay đổi, cần đưa đúng tệp mới ra ngoài các nguồn Netplan. Chỉ chép lại tệp cũ mà để một tệp mới chứa gateway sai vẫn ở đó thì cấu hình hợp nhất có thể tiếp tục sai.

Trong bài chính, không tạo tệp bổ sung và không đổi tên tệp; vì vậy phục hồi một bản sao là đủ cho phạm vi đã chọn. Trên hệ thống nhiều nguồn, đừng suy rộng rằng một lệnh cp có thể hoàn tác mọi thứ.

### 4.3. Ghi lại runtime ban đầu

Trước thay đổi, ghi nhận kết quả các nhóm lệnh sau vào nhật ký của đợt thực hành:

~~~bash
date --iso-8601=seconds
ip -br address
ip -4 route show
ip -6 route show
ip rule show
ip -4 route get 198.51.100.25
resolvectl status enp1s0
sudo netplan get ethernets.enp1s0
~~~

Thay IP peer quản trị bằng giá trị thật. Nếu có policy routing, lưu các bảng mà rule đang tham chiếu. Nếu có IPv6 phục vụ quản trị, ghi cả route lookup IPv6 đến peer tương ứng. Nếu môi trường không dùng systemd-resolved, thay nhóm DNS bằng công cụ đúng với resolver đã xác định.

Ghi rõ thời điểm và điều kiện kiểm tra ứng dụng. Chỉ một tệp cấu hình không cho biết DNS lúc đó có phản hồi hay một cổng dịch vụ có truy cập được. Điểm quay lại cần đủ dữ kiện để phân biệt lỗi mới với sự cố vốn đã tồn tại.

## 5. Sửa và kiểm tra trước khi áp dụng thử

### 5.1. Cấu hình ứng viên

Trong lab đã mô tả, cấu hình ban đầu đã có một DNS là `192.0.2.53`. Cấu hình ứng viên thêm `192.0.2.54` và giữ các giá trị còn lại:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.20/24
      nameservers:
        addresses:
          - 192.0.2.53
          - 192.0.2.54
        search:
          - lab.example.test
      routes:
        - to: default
          via: 192.0.2.1
~~~

Đây là mẫu cho giả định lab, không phải cấu hình để ghi đè lên mọi máy. Khi tệp hiện hữu có cấu hình khác đang cần, giữ nguyên các phần ấy. Bài không thay đổi chính sách IPv6; `dhcp4: false` chỉ nói về DHCPv4.

Để tập quy trình trên máy có cấu trúc khác, chọn một thay đổi nhỏ tương đương đã được cấp thông số và được phép thực hiện. Không tự đổi renderer, địa chỉ quản trị, route và DNS trong một lần thử đầu tiên.

### 5.2. Sửa và xem diff

~~~bash
sudoedit "$NETPLAN_FILE"
sudo chown root:root "$NETPLAN_FILE"
sudo chmod 0600 "$NETPLAN_FILE"
sudo diff -u -- "$BACKUP_FILE" "$NETPLAN_FILE"
~~~

Đọc diff trước khi chạy bất kỳ lệnh áp dụng nào. Với lab này, nội dung cần khác là việc bổ sung DNS thứ hai. Nếu thấy đổi IP, route, renderer hoặc xóa một khối không liên quan, dừng và sửa kế hoạch hoặc nội dung.

`diff` trả mã 1 khi có khác biệt; đó là tình huống bình thường khi so sánh ứng viên với bản trước. Mã khác biệt không có nghĩa Netplan đã kiểm tra cấu hình. Không đưa chuỗi lệnh này vào một script tự động rồi bỏ qua ý nghĩa từng mã trả về.

### 5.3. Xem kết quả hợp nhất và sinh backend

~~~bash
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Đối chiếu kết quả hợp nhất với kế hoạch. Trong lab, địa chỉ vẫn là `192.0.2.20/24`, gateway vẫn là `192.0.2.1`, DNS có cả hai địa chỉ đúng và search vẫn là `lab.example.test`. Nếu danh sách có giá trị ngoài dự kiến, hãy tìm nguồn đóng góp trước khi tiếp tục.

Kiểm tra thông báo và mã trả về của generate. Với khóa không hỗ trợ, kiểm tra phiên bản Netplan và renderer của máy, không giả định tài liệu phiên bản mới nhất áp dụng cho mọi Ubuntu LTS. Không cài nâng cấp gói mạng giữa lúc đang chẩn đoán một thay đổi YAML nhỏ nếu chưa có kế hoạch riêng.

Không dùng một tệp ứng viên bổ sung để né việc đọc hợp nhất. Tùy chọn `--config-file` của try, khi được hỗ trợ, bổ sung vào cấu hình thông thường; nó không mang nghĩa chỉ thử duy nhất tệp đó và bỏ mọi nguồn khác.

### 5.4. Cổng quyết định trước try

Chỉ tiếp tục khi tất cả điều sau đã có câu trả lời:

| Điều kiện | Bằng chứng |
| --- | --- |
| Đúng máy và giao diện | Nhận diện máy, IP và tên/link đã đối chiếu |
| Điểm quay lại tốt | Backup so sánh khớp, runtime ban đầu đã ghi |
| Biết phạm vi nguồn | Danh sách tệp liên quan và chủ sở hữu đã rõ |
| Ứng viên đúng ý định | Diff và kết quả hợp nhất đã được đọc |
| Sinh cấu hình không lỗi | Generate thành công, cảnh báo đã được giải thích |
| Có thể kiểm tra nhanh | Phiên B và lệnh kiểm tra sẵn sàng |
| Có thể cứu hộ | Console đã đăng nhập thử và đường backup đã ghi |
| Không có thay đổi cạnh tranh | Không có phiên khác đang apply, try hoặc sửa cùng nguồn |

Nếu không đạt, giải quyết trước khi bắt đầu cửa sổ thử. Giữ cấu hình ứng viên chưa áp dụng trên đĩa cũng cần được quản lý: nếu quyết định hoãn, trả nguồn về trạng thái tốt theo kế hoạch để tránh một lần apply hoặc reboot sau đó vô tình áp dụng ứng viên chưa kiểm chứng.

## 6. Thực hiện cửa sổ thử có kiểm soát

### 6.1. Bắt đầu ở phiên A

Dùng terminal tương tác trên máy đích:

~~~bash
sudo netplan try --timeout 240
~~~

Đọc đầy đủ lỗi, cảnh báo và lời nhắc. Để terminal ấy chờ, không bấm Enter ngay. Nếu lệnh báo không thể thực hiện thử hoặc yêu cầu xử lý điều kiện nào đó, dừng theo thông báo, kiểm tra nguồn và runtime. Đừng tự thay bằng apply để bỏ qua trở ngại.

Không chạy try như một lệnh không tương tác qua pipeline có sẵn câu trả lời. Không dùng `echo`, `yes` hoặc một script tự động bấm xác nhận ngay khi prompt xuất hiện. Cách xác nhận đó làm mất điểm quyết định dựa trên kết quả kiểm tra.

### 6.2. Kiểm tra kết nối mới từ máy quản trị

Từ một terminal khác trên máy quản trị, dùng tài khoản và địa chỉ thật. Ví dụ với OpenSSH:

~~~bash
ssh -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=10 labadmin@192.0.2.20
~~~

Hai tùy chọn Control ở đây nhằm tránh tái sử dụng kết nối SSH multiplex đã có; bạn cần quan sát một lần thiết lập kết nối mới. Giữ cơ chế khóa, bastion và xác thực phù hợp với hạ tầng. Nếu đường truy cập yêu cầu ProxyJump, dùng cấu hình tương ứng; không bỏ nó chỉ để giống ví dụ. Tham khảo [các tùy chọn OpenSSH](https://man.openbsd.org/ssh_config).

Không tắt kiểm tra host key để vượt một cảnh báo bất ngờ. Khi đổi địa chỉ, xác minh danh tính máy qua dữ kiện đáng tin cậy, nhất là nếu IP mới từng thuộc một máy khác. Host key khác có thể là sai máy, không phải hệ quả mặc nhiên của việc đổi mạng.

Thử vào được shell mới là bằng chứng có giá trị hơn việc phiên A vẫn hiển thị. Tuy vậy nó vẫn chưa xác nhận DNS hay ứng dụng. Tiếp tục các phép kiểm tra đã đặt ra.

### 6.3. Kiểm tra runtime và tên từ phiên mới

Trên máy đích qua phiên mới:

~~~bash
ip -br address show dev enp1s0
ip -4 route get 198.51.100.25
ip -4 route get 192.0.2.53
ip -4 route get 192.0.2.54
resolvectl status enp1s0
resolvectl query api.lab.example.test
resolvectl query api
~~~

Địa chỉ peer phải là giá trị thật. Với lab, địa chỉ nguồn và đường quản trị phải phù hợp hiện trạng ban đầu. Resolver phải thấy hai DNS được khai báo và domain đúng; tên đầy đủ và tên ngắn phải đáp ứng yêu cầu của lab đã dựng. `resolvectl status` hiển thị thiết lập DNS hiện hành, còn query thực hiện tra cứu qua systemd-resolved. Xem [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

Một truy vấn thành công không chứng minh cả hai DNS đều tốt: resolver có thể dùng một server hoặc cache. Nếu tiêu chí bổ sung DNS mới gồm xác nhận dịch vụ trên DNS thứ hai, hãy chuẩn bị phép hỏi trực tiếp đến server đó bằng công cụ DNS sẵn có trong lab. Việc kiểm tra ấy phải dùng bản ghi thật đã chuẩn bị, không lấy địa chỉ tài liệu làm dịch vụ có sẵn.

Nếu yêu cầu chỉ ra một dịch vụ ứng dụng quan trọng, kiểm tra đúng dịch vụ từ nơi sử dụng nó. Không thay việc đó bằng ping. Mỗi lệnh phải có thời gian chờ phù hợp để bạn còn đủ thời gian quyết định.

### 6.4. Xác nhận giữ khi đủ bằng chứng

Khi các tiêu chí đạt, quay về phiên A và xác nhận theo lời nhắc của chương trình. Chỉ dùng thao tác mà prompt phiên bản đang cài yêu cầu; không gửi ký tự ngẫu nhiên hoặc tín hiệu tới một tiến trình chưa xác định.

Sau khi chương trình kết thúc, đọc thông báo kết quả. Nếu trạng thái mơ hồ hoặc phiên mất đúng lúc xác nhận, kiểm tra lại nguồn và runtime qua console hoặc kết nối mới trước khi kết luận. Sau đó lặp nhanh phép kiểm tra quản trị và các tiêu chí cốt lõi.

Nếu không đủ bằng chứng trước hạn, chọn bỏ theo kế hoạch. Áp lực thời gian không phải lý do để chấp nhận một cấu hình chưa kiểm chứng.

## 7. Khi kiểm tra thất bại hoặc mất SSH

### 7.1. Còn phiên A nhưng kết quả không đạt

Không xác nhận giữ cấu hình. Dùng cách bỏ được chương trình hướng dẫn hoặc để hết thời hạn đã chọn. Theo dõi tiến trình từ console nếu cần. Tránh chạy một lệnh apply hoặc một lần try khác trong lúc lần thử hiện tại còn kiểm soát cấu hình; các thao tác cạnh tranh có thể làm kết quả khó dự đoán.

Ghi nhận kiểm tra nào thất bại và ở thời điểm nào. Ví dụ, “SSH mới vào được nhưng tên lab timeout” khác với “TCP đến cổng SSH không thiết lập được”. Sau khi hệ thống quay lại điểm tốt, xử lý nguyên nhân trên ứng viên rồi mới thử một lượt mới.

### 7.2. Cả hai phiên SSH mất

Thực hiện nhánh đã chuẩn bị:

1. Ghi thời điểm bắt đầu thử và thời hạn dự kiến; không nhấn xác nhận từ một terminal đang treo.
2. Vào console đã kiểm tra trước để quan sát tiến trình và trạng thái máy.
3. Sau khi lần thử kết thúc hoặc được từ chối theo cách hỗ trợ, kiểm tra địa chỉ và route hiện hành.
4. Kiểm tra nguồn YAML thực tế, không chỉ dựa vào việc SSH đã quay lại.
5. Nếu chưa về điểm tốt, phục hồi thủ công theo kế hoạch.

Nếu kết nối quay lại, đừng vội thử lại cùng ứng viên. Trước tiên xác nhận phiên thử đã kết thúc, các nguồn trên đĩa đúng trạng thái mong muốn và không còn quá trình thay đổi cạnh tranh.

Giữ phiên tmux không làm route sai trở thành đúng. Nếu bạn không còn đường vào terminal để xác nhận, để cơ chế thử kết thúc theo kế hoạch và kiểm tra bằng console. Không tìm cách gửi tín hiệu hàng loạt đến các tiến trình Netplan hoặc restart mọi dịch vụ mạng.

### 7.3. SSH mới không vào được nhưng console cho thấy địa chỉ đúng

Địa chỉ đúng chỉ là một phần. Kiểm tra:

- Route trả về đúng peer quản trị, đúng địa chỉ nguồn và rule.
- Default route, metric hoặc bảng khác có làm đường trả về đổi không.
- Địa chỉ mới có được hạ tầng cấp phép, route bên ngoài có biết nó không.
- Firewall hoặc ACL có ràng buộc địa chỉ, giao diện hay mạng quản trị không.
- Daemon SSH có lắng nghe trên địa chỉ mới nếu bạn đang đổi IP không.
- Kết nối mới có dùng đúng cổng, bastion và danh tính máy không.

Đừng thay firewall và SSH trong cùng lúc chỉ để “thử cho được”. Nếu nguyên nhân ở một thành phần ngoài phạm vi đã lập, bỏ ứng viên trước rồi lập thay đổi tiếp theo với điều kiện rõ ràng.

### 7.4. Mạng tự quay lại nhưng YAML vẫn chưa đúng ý định

Có thể quan sát runtime tốt trong khi nguồn chứa ứng viên không muốn giữ. Khi đó một lần apply, generate trong chuỗi khởi động hoặc công cụ quản lý khác có thể đưa cấu hình không mong muốn trở lại. Phục hồi nguồn và đọc kết quả hợp nhất; không coi việc SSH hiện tại hoạt động là kết thúc nhánh rollback.

Ngược lại, nếu tệp đã về bản cũ nhưng runtime còn khác, cần áp dụng cấu hình phục hồi từ console và kiểm chứng. Hai hướng lệch nhau đều cần xử lý.

## 8. Phục hồi thủ công từ console

### 8.1. Điều kiện bắt đầu

Xác nhận đang ở đúng máy, có quyền sudo, đã biết tiến trình try còn hoạt động hay đã kết thúc. Nếu nó còn hoạt động, ưu tiên hoàn tất hoặc bỏ lần thử bằng giao diện hỗ trợ rồi mới sửa phục hồi. Với một tiến trình bất thường không kết thúc, cần chẩn đoán từ console; không chạy nhiều lệnh áp dụng song song để đoán.

Kiểm tra bản sao thuộc đúng đợt thay đổi và đúng tệp. Nếu có nhiều người quản trị, phối hợp để tránh chép một bản cũ đè lên thay đổi hợp lệ vừa diễn ra. Bản sao mới nhất theo tên không tự chứng minh là điểm tốt cần dùng.

### 8.2. Khôi phục tệp đã sửa

Trong console mới, gán lại biến bằng đường dẫn **thực tế đã ghi**. Đoạn dưới minh họa thư mục `change.ABC12345`; phải thay nó bằng tên thật:

~~~bash
NETPLAN_FILE=/etc/netplan/50-lab.yaml
BACKUP_FILE=/root/netplan-changes/change.ABC12345/50-lab.yaml.before

sudo test -f "$BACKUP_FILE"
sudo stat -c '%a %U:%G %n' "$BACKUP_FILE"
~~~

Đọc lại nội dung backup trong môi trường quản trị phù hợp và đối chiếu kế hoạch ban đầu. Sau khi xác nhận đúng:

~~~bash
sudo cp -a -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo chown root:root "$NETPLAN_FILE"
sudo chmod 0600 "$NETPLAN_FILE"
sudo cmp -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Dừng nếu có lỗi. Việc chmod/chown có thể thay metadata theo chính sách đích nhưng `cmp` kiểm tra nội dung byte. Đọc kết quả hợp nhất để bảo đảm nguồn khác không còn đưa cấu hình xấu vào.

Nếu kế hoạch có nhiều tệp, phục hồi các tệp ấy trước khi generate. Nếu từng tạo thêm tệp, đưa chính tệp mới đó ra vị trí cách ly ngoài các nguồn Netplan theo danh sách đã lập. Không xóa mọi YAML hay thay toàn bộ thư mục bằng một bản cũ khi chưa xác định phạm vi.

### 8.3. Áp dụng cấu hình phục hồi

Khi generate thành công và bạn đã đọc đúng cấu hình nguồn, từ console:

~~~bash
sudo netplan apply
~~~

Ở nhánh này, apply có mục đích đưa cấu hình tốt đã phục hồi vào runtime và console vẫn giữ đường kiểm soát. Nó không thay thế bước xác minh sau đó.

Nếu đang phục hồi một thay đổi liên quan bridge, bond, VLAN hoặc thiết bị ảo, hãy kiểm tra cả topology runtime. Một thiết bị còn tồn tại không tự biến mất chỉ vì tên của nó không còn trong YAML. Không xóa bridge hoặc bond từ xa theo một ví dụ chung; phương án xử lý phải xét các cổng thành viên và đường quản trị đang đi qua đó.

### 8.4. Kiểm chứng điểm quay lại

~~~bash
ip -br address
ip -4 route show
ip -6 route show
ip rule show
ip -4 route get 198.51.100.25
resolvectl status enp1s0
~~~

Đối chiếu với dữ kiện trước thay đổi và dùng peer thật. Từ máy quản trị, tạo kết nối SSH mới đến địa chỉ quản trị cũ theo kế hoạch. Kiểm tra DNS và các dịch vụ đã có tiêu chí trước đó.

Đọc lại tệp nguồn và kết quả hợp nhất lần nữa. Nhánh rollback chỉ đạt khi cấu hình nguồn phù hợp điểm tốt, runtime phù hợp và các phép kiểm tra bắt buộc hoạt động. Nếu một lớp chưa xác định, ghi rõ chưa phục hồi hoàn tất.

Không dùng reboot như bước đầu tiên khi không biết trên đĩa đang có gì. Nếu một trường hợp cần reboot để dọn trạng thái thiết bị, trước đó phải xác nhận nguồn cho lần boot tới, console và các ảnh hưởng dịch vụ. Reboot không sửa được một gateway sai còn nằm trong YAML.

## 9. Biến thể: đổi chính địa chỉ hoặc đường quản trị

Bài thực hành chính giữ IP. Khi yêu cầu thực tế là đổi IP, gateway, renderer hoặc topology, cùng một cơ chế try đòi hỏi kế hoạch kiểm chứng chặt hơn.

### 9.1. Đổi IP quản trị

Giả sử một lab độc lập được cấp IP mới `192.0.2.30/24` thay cho `192.0.2.20/24`:

- Xác nhận IP mới không xung đột và được hạ tầng cho phép.
- Kiểm tra route từ mạng quản trị đến IP mới và route trả về peer.
- Chuẩn bị tài khoản, host key, firewall và DNS cần thiết theo phạm vi đã được lập.
- Dự kiến SSH vào IP cũ có thể mất; thử kết nối mới đến IP mới bằng địa chỉ số để tách lỗi DNS.
- Bảo đảm còn đường đến nơi xác nhận try, tốt nhất chạy lần thử từ console độc lập.
- Sau chấp nhận, kiểm tra cả truy cập bằng tên nếu người dùng sẽ dùng tên; thay IP trên host không tự cập nhật bản ghi DNS phía server.

Nếu phiên A chỉ đi qua địa chỉ cũ và bị cắt, việc bạn đăng nhập được một shell mới ở địa chỉ mới không tự đưa bạn trở lại lời nhắc try cũ. Chuẩn bị vị trí chạy và cách truy cập terminal xác nhận trước khi đổi, thay vì tìm cách điều khiển nó trong lúc hết giờ.

Một kế hoạch chuyển tiếp có thể giữ tạm hai địa chỉ hoặc dùng nhiều bước, nhưng phải quản lý riêng thời gian cùng tồn tại, địa chỉ nguồn, chính sách hạ tầng và bước gỡ địa chỉ cũ. Đừng thêm địa chỉ thứ hai vào một tệp khác mà chưa tính quy tắc nối danh sách của Netplan.

### 9.2. Đổi gateway hoặc route

Đổi route có thể giữ nguyên IP và vẫn làm mất SSH vì đường trả về đổi. Kiểm tra `ip route get PEER` với nguồn thích hợp trước và trong lần thử, cùng `ip rule` và các bảng liên quan. Một phép ping gateway thành công không chứng minh đường đến mạng quản trị và đường trả về đã đúng.

Nếu có nhiều gateway, metric chỉ là một yếu tố lựa chọn tuyến. Nó không tự bảo đảm cân bằng lưu lượng, phát hiện sự cố đầu xa hoặc đối xứng đường đi. Đừng dùng “còn một default route khác” làm bằng chứng duy nhất về khả năng phục hồi.

### 9.3. Quản trị qua IPv6 hoặc máy dual stack

Một lần SSH bằng tên có thể dùng IPv6 dù bạn đang kiểm tra thay đổi IPv4. Ghi rõ địa chỉ và họ giao thức của đường quản trị. Nếu tiêu chí yêu cầu IPv4, kiểm tra riêng đường IPv4; nếu dịch vụ cần cả hai, kiểm tra cả hai.

Đổi DHCPv4 không tự bỏ route IPv6 từ RA, và một kết nối IPv6 còn hoạt động không chứng minh cấu hình IPv4 mới đúng. Ngược lại, quản trị được qua IPv4 không chứng minh DNS hay route IPv6 đã đáp ứng yêu cầu.

### 9.4. Chuyển backend hoặc đổi thiết bị ảo

Chuyển renderer, đưa card vật lý vào bridge, thay bond hay VLAN là một thay đổi topology. Nó có thể tác động tên giao diện, địa chỉ gắn trên đối tượng nào, thời gian hội tụ và phạm vi hoàn tác. Hãy chia nhỏ khi có thể, dựng cùng mô hình trong lab và có console độc lập.

Với phạm vi ấy, chỉ backup một tệp Ethernet và kiểm tra “ping còn được” là chưa đủ. Cần bản mô tả topology ban đầu, các nguồn backend liên quan, tiêu chí phục hồi thiết bị và kế hoạch dịch vụ. Không giả định try có thể đảo ngược hoàn hảo mọi thao tác thiết bị.

## 10. Sơ đồ quyết định và các lỗi thường gặp

~~~mermaid
flowchart TD
    A[Điểm quay lại và console đã sẵn sàng] --> B[Sửa nguồn, đọc diff và cấu hình hợp nhất]
    B --> C{Generate thành công?}
    C -- Không --> B
    C -- Có --> D[Chạy try với thời hạn đã chọn]
    D --> E{Kết nối mới và tiêu chí đều đạt?}
    E -- Có --> F[Xác nhận giữ tại terminal try]
    F --> G[Kiểm tra nguồn và runtime sau xác nhận]
    E -- Không hoặc chưa đủ bằng chứng --> H[Bỏ hoặc để hết hạn]
    H --> I{Đã về điểm tốt cả nguồn và runtime?}
    I -- Có --> J[Ghi kết quả và chẩn đoán ứng viên]
    I -- Không --> K[Phục hồi thủ công từ console]
    K --> I
~~~

| Thói quen hoặc triệu chứng | Vấn đề | Cách xử lý trong quy trình |
| --- | --- | --- |
| Chạy apply rồi mới try | Thay đổi đã tác động trước cửa sổ thử | Generate trước, dùng try cho lần áp dụng cần xác nhận |
| Bấm Enter ngay khi có prompt | Chưa có bằng chứng để giữ cấu hình | Chuẩn bị tiêu chí và kiểm tra ở phiên khác |
| Chỉ giữ một phiên SSH | Có thể không còn nơi thao tác khi mất mạng | Chuẩn bị console độc lập |
| Hai terminal SSH được coi là cứu hộ | Có thể cùng mất một tuyến | Dùng chúng để quan sát, có kênh khác cho phục hồi |
| SSH mới được nhưng là multiplex | Có thể đang tái dùng transport cũ | Kiểm tra bằng kết nối không tái dùng phiên |
| Thêm 99-file để “ghi đè hết” | Danh sách có thể nối, nguồn khác vẫn tác động | Đọc get và xác định đúng nguồn |
| Backup chỉ có nội dung YAML | Không có bằng chứng runtime ban đầu | Ghi địa chỉ, route, DNS và kiểm tra dịch vụ |
| Hết hạn rồi reboot ngay | Chưa biết cấu hình trên đĩa | Kiểm tra và phục hồi nguồn trước |
| Chỉ chép lại tệp rồi kết thúc | Runtime có thể chưa quay lại | Generate, áp dụng có kiểm soát và kiểm chứng |
| Chạy nhiều try/apply cùng lúc | Các quá trình thay đổi cạnh tranh | Một người hoặc quy trình sở hữu đợt thay đổi |
| Dùng lệnh xóa IP hoặc default route để thử | Có thể mất đường duy nhất ngoài phạm vi dự kiến | Tập nhánh không xác nhận bằng thay đổi nhỏ trong lab |

Khi cần log, dùng đúng backend và khoảng thời gian của đợt thay đổi:

~~~bash
journalctl -b -u systemd-networkd --no-pager -n 100
journalctl -b -u systemd-resolved --no-pager -n 100
~~~

Máy dùng NetworkManager cần log của NetworkManager. Ghi thời điểm bắt đầu thử giúp liên hệ sự kiện; không lấy một lỗi cũ không liên quan làm nguyên nhân của lần mất kết nối hiện tại.

## 11. Bài thực hành có hai kết quả độc lập

Mỗi ca bắt đầu từ một trạng thái tốt đã biết. Có thể dùng hai bản sao máy ảo hoặc khôi phục snapshot lab theo quy trình. Không cộng dồn thay đổi của ca A vào ca B rồi gọi backup cũ là trạng thái ban đầu của ca mới.

### Ca A — Giữ thay đổi sau khi kiểm chứng

Dùng kế hoạch lab một giao diện, bổ sung DNS thứ hai phục vụ cùng vùng. Trước khi thực hiện, người dựng lab phải chuẩn bị DNS và bản ghi, cấp đúng địa chỉ cho máy và bảo đảm đường quản trị.

Yêu cầu:

1. Ghi nguồn cấu hình, đường quản trị và tiêu chí chấp nhận.
2. Kiểm tra console và sao lưu tệp; chứng minh bản sao khớp nội dung trước sửa.
3. Thay đúng phần DNS, đọc diff, đọc cấu hình hợp nhất và chạy generate.
4. Chạy try có thời hạn đã chọn.
5. Tạo kết nối SSH mới, kiểm tra runtime và tên trong lab.
6. Chỉ khi các tiêu chí đạt mới xác nhận giữ.
7. Kiểm tra lại nguồn và runtime sau khi chương trình kết thúc.

Kết quả cần nộp là nhật ký các kiểm tra và quyết định. Không cần công bố khóa, mật khẩu hay toàn bộ cấu hình chứa thông tin xác thực. Nếu một dịch vụ chưa tồn tại trong lab, ghi chưa xác minh và không đánh dấu ca đạt đầy đủ.

### Ca B — Không xác nhận và kiểm tra hoàn nguyên

Bắt đầu độc lập từ cấu hình tốt ban đầu, có console. Dùng một thay đổi nhỏ hợp lệ như ca A để học nhánh timeout; không cố ý phá đường quản trị.

Yêu cầu:

1. Sao lưu và ghi runtime của chính ca B.
2. Sửa ứng viên, kiểm tra trước áp dụng rồi chạy try.
3. Trong thời gian thử, ghi nhận ứng viên đã có tác động.
4. Không xác nhận giữ; quan sát kết thúc thời hạn từ kênh phù hợp.
5. Kiểm tra nguồn YAML, kết quả hợp nhất và runtime thực tế.
6. Nếu chưa về đúng điểm tốt, phục hồi thủ công bằng backup và kiểm chứng.
7. Ghi rõ phần nào tự quay lại và phần nào cần thao tác bổ sung.

Ca này không được chấm đạt chỉ vì “đợi đủ số giây”. Phải có bằng chứng sau timeout. Nếu lab không hỗ trợ được thao tác thử, ghi đúng thông báo và giới hạn thay vì đổi sang apply để tạo một kết quả giống mong muốn.

## 12. Câu hỏi tình huống

Các tình huống dưới đây độc lập với nhau và không yêu cầu thực hiện trên hệ thống thật.

### Tình huống 1 — Hai cửa sổ đều còn dùng được

Sau khi try bắt đầu, cả hai cửa sổ SSH cũ vẫn chạy lệnh được. Người vận hành định bấm xác nhận ngay. Bằng chứng này còn thiếu gì? Nếu máy quản trị bật SSH multiplex, cần chú ý thêm điều gì?

### Tình huống 2 — Đủ mạng nhưng thiếu thời gian

Nhóm chọn cửa sổ thử 240 giây. Trong một lần tập, thời gian từ khi bắt đầu đến khi hoàn thành đăng nhập mới mất 150 giây; nhóm cần thêm khoảng 80 giây cho các kiểm tra bắt buộc và muốn giữ tối thiểu 30 giây để đọc kết quả, quay về terminal và quyết định.

Kế hoạch hiện tại có đủ thời gian không? Nên điều chỉnh gì trước lần thử tiếp theo? Không giả định tăng timeout có thể thay thế console.

### Tình huống 3 — SSH trở lại sau timeout

SSH vào được lại ở IP cũ, nhưng kết quả get vẫn thể hiện ứng viên mà nhóm đã quyết định bỏ. Có nên đóng đợt thay đổi và reboot để kiểm tra không? Bước tiếp theo là gì?

### Tình huống 4 — Backup đúng một tệp

Nhóm chép lại `50-lab.yaml` từ backup. Trong đợt thay đổi, họ từng tạo `99-extra.yaml` có thêm một default route và DNS khác. Vì sao chép lại tệp ban đầu có thể chưa đủ? Hành động nào cần có trong kế hoạch hoàn tác?

### Tình huống 5 — Đổi IP làm mất nơi xác nhận

Try được chạy qua SSH vào IP cũ. Sau khi đổi sang IP mới, phiên đó rớt. Một shell SSH mới vào IP mới hoạt động. Vì sao chưa thể coi thay đổi đã được giữ? Chuẩn bị nào sẽ làm lần thử dễ kiểm soát hơn?

### Tình huống 6 — Không có kênh cứu hộ

Máy ở xa, chỉ có một đường SSH qua card sắp chuyển vào bridge. Nhóm chưa thử đăng nhập console của nền tảng. Họ đề xuất dùng timeout 900 giây và tmux để đủ an toàn. Kế hoạch này đã giải quyết được thiếu sót chính chưa?

## 13. Gợi ý tự đối chiếu

### Tình huống 1

Kết nối cũ chưa chứng minh thiết lập được kết nối mới, đường xác thực mới hay kết quả DNS và ứng dụng. Cần mở một kết nối thực sự mới đến địa chỉ dự kiến, kiểm tra route/runtime và các tiêu chí còn lại. Khi multiplex bật, một cửa sổ mới có thể tái dùng transport cũ; dùng thiết lập không tái sử dụng cho phép thử kết nối mới.

Ngay cả kết nối mới thành công cũng không đủ nếu mục tiêu là sửa DNS mà tên vẫn chưa được kiểm tra. Chấp nhận cần dựa trên toàn bộ tiêu chí đã đặt.

### Tình huống 2

Tổng thời gian dự kiến là `150 + 80 + 30 = 260` giây, vượt 240 giây khoảng 20 giây. Sau phần đăng nhập và kiểm tra chỉ còn 10 giây, thấp hơn khoảng quyết định 30 giây mà nhóm yêu cầu.

Cần chuẩn bị đăng nhập và các lệnh tốt hơn, xem vì sao chậm, chọn phép thử bắt buộc có thời gian chờ rõ ràng và chọn cửa sổ phù hợp nếu vẫn cần. Tập lại trước khi thay đổi thật. Không bỏ kiểm tra hoặc xác nhận sớm để làm phép tính vừa thời hạn.

### Tình huống 3

Chưa thể kết thúc và không nên reboot khi nguồn còn sai ý định. Cần kiểm tra lần try đã kết thúc, phục hồi đúng nguồn từ bản tốt, đọc kết quả hợp nhất và generate; từ console áp dụng lại nếu cần, rồi xác minh runtime và kết nối mới. Địa chỉ cũ dùng được chỉ là một phần bằng chứng.

### Tình huống 4

Tệp mới vẫn tham gia cấu hình; nó có thể tiếp tục bổ sung route và DNS vào kết quả hợp nhất. Kế hoạch phải ghi rõ sự tồn tại của tệp mới và hành động đưa đúng tệp ấy ra khỏi các nguồn khi bỏ thay đổi, đồng thời phục hồi các tệp đã sửa. Sau đó đọc get, generate, áp dụng có kiểm soát và kiểm chứng.

Không giải quyết bằng xóa cả thư mục. Các tệp khác có thể chứa cấu hình cần thiết không thuộc đợt thay đổi.

### Tình huống 5

Shell mới không tự là terminal chứa lời nhắc của tiến trình try đang chạy. Chưa có xác nhận hợp lệ, cấu hình còn ở giai đoạn thử và có thể hết hạn. Cần kiểm tra trạng thái thật, không suy từ việc IP mới dùng được.

Trước một lần đổi IP như vậy, nên chạy hoặc truy cập terminal thử qua console độc lập đã kiểm tra. Đồng thời lập kế hoạch cho IP mới, kết nối mới, danh tính máy và đường trả về. Công cụ giữ terminal chỉ giúp khi bạn còn truy cập được terminal ấy bằng một đường thích hợp.

### Tình huống 6

Chưa. Timeout dài kéo dài khoảng mất kết nối khi có lỗi; tmux không tạo đường mạng cứu hộ. Chuyển card vào bridge còn thay topology và phạm vi phục hồi. Cần kiểm tra console, quyền phục hồi, bản mô tả cấu hình tốt và phương án thiết bị trước khi thực hiện, hoặc chuyển sang cửa sổ có người hỗ trợ phù hợp.

## 14. Điều kiện đóng đợt thay đổi

Đợt thay đổi có một trong ba kết quả rõ ràng:

| Kết quả | Điều kiện |
| --- | --- |
| Giữ thành công | Đã xác nhận giữ, nguồn đúng ứng viên mong muốn, runtime và mọi kiểm tra bắt buộc đạt |
| Bỏ và phục hồi thành công | Đã bỏ ứng viên, nguồn và runtime về điểm tốt, kiểm tra quản trị và dịch vụ cần thiết đạt |
| Chưa hoàn tất | Chưa vào lại được máy, một lớp trạng thái chưa rõ hoặc còn kiểm tra bắt buộc chưa đạt |

Không gọi kết quả thứ ba là thành công vì lệnh đã thoát hoặc một phần dịch vụ vẫn hoạt động. Ghi rõ phần còn thiếu và chuyển tiếp qua kênh quản trị hiện có.

Báo cáo thực hành nên chứa các dữ kiện sau:

- Máy, phiên bản Ubuntu/Netplan, backend, resolver và giao diện liên quan.
- Mục tiêu, giá trị trước/sau và các nguồn cấu hình đã tác động.
- Đường quản trị, console đã kiểm tra, đường dẫn backup và kết quả so sánh.
- Thời hạn thử, thời điểm bắt đầu, các kiểm tra và kết quả quan sát được.
- Quyết định giữ/bỏ, kết quả sau xác nhận hoặc timeout.
- Tình trạng nguồn trên đĩa, cấu hình hợp nhất và runtime sau cùng.
- Việc phục hồi thủ công nếu có, ảnh hưởng dịch vụ và phần chưa xác minh.

Sau khi giữ thành công, quản lý cấu hình tại đúng nguồn sở hữu để thay đổi tồn tại qua vòng đời máy. Sau khi bỏ thành công, bảo đảm không còn ứng viên bị bỏ trong các nguồn có thể được áp dụng về sau. Chỉ kiểm tra reboot khi đó là một bước có kế hoạch, có console và nguồn đã được xác nhận.

Kỹ năng cần đạt là kiểm soát được cả hai nhánh: giữ một cấu hình đã chứng minh hoạt động và quay về một cấu hình tốt khi kết quả chưa đạt. `netplan try` là công cụ hỗ trợ điểm quyết định đó; bản sao đúng, đường cứu hộ và bằng chứng kiểm tra là những phần còn lại của quy trình.
