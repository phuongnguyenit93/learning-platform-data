# Thiết lập ràng buộc thứ tự, cùng vị trí và ưu tiên nút để điều phối IP ảo, mount và dịch vụ

## Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn mô tả quan hệ giữa các tài nguyên Pacemaker trên Ubuntu: tài nguyên nào phải chạy trước, tài nguyên nào phải nằm cùng nút và nút nào được ưu tiên.

Sau bài học, bạn có thể:

- Phân biệt `order`, `colocation` và `location`.
- Thiết kế chuỗi mount → IP ảo → dịch vụ, kể cả chiều dừng.
- Dùng điểm ưu tiên và `resource-stickiness` mà không vô tình khóa đường chuyển đổi dự phòng.
- Soạn thay đổi trong bản sao CIB, kiểm tra, áp dụng và thu hồi thay đổi có kiểm soát.

Ví dụ duy nhất bên dưới dành cho cụm lab active/passive được phép quản trị, không dùng dữ liệu thật. Môi trường đích là Ubuntu Server 24.04 LTS với Pacemaker 2.1 và công cụ `pcs`. Ubuntu khuyến nghị `pcs` từ bản 23.04; không trộn lệnh `crmsh` vào quy trình này. Kiểm tra `pcs --version` và trợ giúp tại máy trước khi dùng, vì cú pháp có thể khác giữa các phiên bản. [Tài liệu High availability của Ubuntu](https://ubuntu.com/server/docs/reference/high-availability/).

## 1. Tách ba câu hỏi trước khi viết cấu hình

| Câu hỏi | Loại ràng buộc | Điều cần nhớ |
|---|---|---|
| Hành động nào hoàn tất trước hành động nào? | `order` | Không tự bảo đảm hai tài nguyên chạy cùng nút |
| Tài nguyên phụ thuộc phải ở đâu so với tài nguyên nền? | `colocation` | Không tự bảo đảm thứ tự khởi động |
| Tài nguyên được phép hoặc nên chạy trên nút nào? | `location` | Ưu tiên nút không thay thế hai quan hệ trên |

CIB, viết tắt của **Cluster Information Base**, chứa cấu hình và trạng thái mà Pacemaker dùng để lập kế hoạch. Việc viết đúng một lệnh chưa đủ; toàn bộ các ràng buộc phải tạo ra một phương án nhất quán. Nếu không còn phương án hợp lệ, giữ tài nguyên ở trạng thái dừng có thể là kết quả đúng để bảo vệ dữ liệu. [ClusterLabs: Resource Constraints](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/constraints.html).

Một dịch vụ dùng dữ liệu tại điểm mount cục bộ cần cả hai điều kiện: mount nằm trên đúng nút chạy dịch vụ **và** đã sẵn sàng trước khi dịch vụ khởi động. Chỉ thêm một trong hai loại ràng buộc sẽ bỏ sót một phần yêu cầu.

### Thứ tự bắt buộc và chiều ngược

Với `kind=Mandatory`, hành động sau chỉ được tiến hành khi điều kiện hành động trước đã được thỏa mãn. Với `symmetrical=true`, quan hệ khởi động còn sinh quan hệ dừng đảo chiều:

```text
Khởi động:  filesystem → VIP → web
Dừng:       web → VIP → filesystem
```

Như vậy, cụm phải dừng tiến trình dùng dữ liệu trước khi tháo hệ thống tệp. `Optional` chỉ sắp thứ tự khi các hành động liên quan cùng được lập lịch, không phù hợp cho phụ thuộc dữ liệu bắt buộc. `Serialize` nhằm tránh thực hiện đồng thời, không khẳng định tài nguyên A luôn khởi động trước B. [Tài liệu chính thức về ordering](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html/configuring_and_managing_high_availability_clusters/assembly_determining-resource-order.adoc-configuring-and-managing-high-availability-clusters).

### Cùng vị trí có hướng phụ thuộc

Đọc “web with VIP” là: lấy vị trí VIP làm cơ sở đặt web. Với điểm `INFINITY`, nếu VIP không thể chạy, web cũng không được chạy. Đổi thứ tự hai tên tài nguyên làm thay đổi hướng phụ thuộc. Các ưu tiên của tài nguyên phụ thuộc còn có thể ảnh hưởng việc đặt tài nguyên nền, nên không xem mỗi ràng buộc là một quyết định độc lập. [Tài liệu chính thức về colocation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html/configuring_and_managing_high_availability_clusters/assembly_colocating-cluster-resources.adoc_configuring-and-managing-high-availability-clusters).

## 2. Điểm ưu tiên nút và độ bám

Điểm hữu hạn dương thể hiện ưu tiên; điểm âm thể hiện tránh. `-INFINITY` là lệnh cấm đặt tài nguyên tại nút đó. Ưu tiên một nút bằng `INFINITY` không đồng nghĩa cấm mọi nút còn lại, nhưng dễ lấn át những mong muốn mềm khác. Với cấu hình cơ bản, hãy ghi rõ một điểm hữu hạn thay vì dựa vào giá trị mặc định của lệnh `prefers`.

`resource-stickiness` cộng ưu tiên cho nơi tài nguyên đang chạy. Vì vậy, “ưu tiên ha-a” không đồng nghĩa “luôn tự quay về ha-a ngay khi nút này phục hồi”. Cần xem tổng tác động của cấu hình, trạng thái, lỗi và độ bám; không suy kết quả chỉ từ một con số. [Tài liệu location và stickiness](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html/configuring_and_managing_high_availability_clusters/assembly_determining-which-node-a-resource-runs-on-configuring-and-managing-high-availability-clusters).

Ngoài ra, meta-attribute `priority` của tài nguyên không phải điểm ưu tiên **nút**. Bài này dùng location constraint để chọn nút. [ClusterLabs: Resource Options](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html#resource-options).

## 3. Ví dụ lab: một website có dữ liệu trên ổ dùng chung

### 3.1. Dữ kiện và điều kiện đầu vào

Lab đã được chuẩn bị như sau; bài này không tạo cụm, phân vùng hay định dạng ổ đĩa.

| Thành phần | Giá trị trong lab |
|---|---|
| Hai nút Ubuntu | `ha-a`, `ha-b`, đúng tên Pacemaker đang nhận diện |
| Mạng lab | `192.0.2.0/24`, chỉ dùng trên mạng ảo cô lập |
| VIP | `192.0.2.80/24`, đã xác nhận chưa bị sử dụng |
| Điểm mount | `/srv/ha-web` trên cả hai nút |
| Dữ liệu | Một hệ thống tệp ext4 đã chuẩn bị trên cùng LUN dùng chung |
| Nội dung kiểm tra | `index.html` trên LUN chứa chuỗi `HA-LAB-OK` |
| Dịch vụ | nginx trên cả hai nút, cấu hình giống nhau, phục vụ thư mục `/srv/ha-web`, nghe cổng 80 |
| Trạng thái ban đầu | Ba primitive bên dưới đã khai báo, đều có `target-role=Stopped`, chưa có ràng buộc cho chúng |

Ba ID đã tồn tại trong CIB:

| ID tài nguyên | Agent | Công việc |
|---|---|---|
| `lab-fs` | `ocf:heartbeat:Filesystem` | Mount LUN tại `/srv/ha-web`; tham số thiết bị dùng định danh ổn định đã kiểm chứng trên cả hai nút |
| `lab-vip` | `ocf:heartbeat:IPaddr2` | Quản lý riêng VIP `192.0.2.80/24` trên interface mạng lab phù hợp |
| `lab-web` | `systemd:nginx` | Quản lý `nginx.service` |

Các tài nguyên có thao tác monitor định kỳ và timeout đã được lựa chọn cho lab. Nếu thiếu ID, agent hoặc tham số này, dừng tại đây để hoàn tất bước chuẩn bị, không đổi tên tài nguyên trong lệnh một cách phỏng đoán.

Những điều kiện an toàn bắt buộc:

- Hai nút online, cụm có quorum theo thiết kế; fencing đã cấu hình và kiểm chứng riêng trong lab. Không tắt fencing hoặc bỏ qua quorum để làm cho tài nguyên khởi động.
- LUN ext4 chỉ được mount đọc/ghi trên **một** nút tại một thời điểm. Không clone `lab-fs`; không mount thủ công đồng thời để “kiểm tra”.
- Không có mount tự động của LUN qua `/etc/fstab` hay đơn vị khác tranh quyền với Pacemaker.
- nginx không tự bật lúc boot; không có tiến trình nginx ngoài quyền quản lý của cụm. Không mask unit vì Pacemaker vẫn cần khởi động nó.
- Netplan giữ địa chỉ cố định của từng nút; không khai báo VIP thêm trong Netplan.
- Có quyền quản trị và console dự phòng; lab không chứa tải thật.

Fencing ngăn nút không còn đáng tin tiếp tục sử dụng tài nguyên; ràng buộc cùng vị trí không thay thế cơ chế này. Đặc biệt, mất liên lạc giữa hai nút không tự chứng minh nút kia đã ngừng ghi ổ. [Ubuntu: Pacemaker fence agents](https://ubuntu.com/server/docs/explanation/high-availability/pacemaker-fence-agents/). Việc không để dịch vụ systemd tự chạy khi boot cũng là yêu cầu của Pacemaker. [ClusterLabs: Systemd resources](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html#systemd).

### 3.2. Chuyển yêu cầu thành đồ thị

Yêu cầu của website này là:

1. Mount thành công trước khi đưa VIP lên.
2. VIP sẵn sàng trước khi khởi động nginx.
3. VIP theo nút chứa mount; nginx theo nút chứa VIP.
4. Khi khởi động từ trạng thái dừng hoàn toàn, ưu tiên `ha-a`.
5. Sau chuyển đổi sang `ha-b`, tránh di chuyển lại chỉ vì `ha-a` vừa phục hồi.

```text
Thứ tự start:
lab-fs ──Mandatory──> lab-vip ──Mandatory──> lab-web

Vị trí:
lab-web --with INFINITY--> lab-vip --with INFINITY--> lab-fs

Ưu tiên:
lab-fs: ha-a +100
lab-fs đang chạy: độ bám +200
```

Đây là lựa chọn thiết kế cho website lab, không phải quy tắc thứ tự chung cho mọi dịch vụ. Một ứng dụng chỉ được công bố sau khi đã sẵn sàng có thể cần thiết kế khác. Trong lab này vẫn có khoảng ngắn VIP tồn tại trước khi nginx phục vụ được yêu cầu.

### 3.3. Chụp CIB và thao tác trên bản sao

Chạy trên một nút quản trị của **cụm lab**. Bảo quản CIB với quyền hạn chế vì cấu hình có thể chứa thông tin xác thực của tài nguyên khác.

```bash
sudo pcs status --full
sudo pcs resource config
sudo pcs constraint config --full

umask 077
LABDIR=$(mktemp -d "$HOME/ha-constraints.XXXXXX")
cd "$LABDIR"

sudo pcs cluster cib before.xml
sudo cp before.xml planned.xml
```

Xác nhận lại ba tài nguyên đang dừng, không nằm trong group/clone, không bị unmanaged và không có ràng buộc hoặc lỗi cũ ảnh hưởng. Không tiếp tục nếu trạng thái khác dữ kiện đầu vào.

Từ bước tiếp theo đến hết mô phỏng, mọi lệnh sửa cấu hình đều có `-f planned.xml`. Chúng thay đổi file làm việc, chưa đổi cụm đang chạy. Việc giữ bản gốc và áp dụng phần chênh lệch là quy trình được tài liệu `pcs` mô tả. [Lưu thay đổi vào working file](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html/configuring_and_managing_high_availability_clusters/assembly_pcs-operation-configuring-and-managing-high-availability-clusters#proc_saving-a-configuration-change-to-a-working-file-pcs-operation).

### 3.4. Khai báo cùng vị trí, thứ tự và ưu tiên

```bash
sudo pcs -f planned.xml constraint colocation add \
  lab-vip with lab-fs INFINITY id=col-lab-vip-fs

sudo pcs -f planned.xml constraint colocation add \
  lab-web with lab-vip INFINITY id=col-lab-web-vip

sudo pcs -f planned.xml constraint order \
  start lab-fs then start lab-vip \
  kind=Mandatory symmetrical=true id=ord-lab-fs-vip

sudo pcs -f planned.xml constraint order \
  start lab-vip then start lab-web \
  kind=Mandatory symmetrical=true id=ord-lab-vip-web

sudo pcs -f planned.xml constraint location add \
  loc-lab-fs-ha-a lab-fs ha-a 100
```

Ví dụ dùng điểm colocation dạng đối số `INFINITY`, phù hợp dòng `pcs` 0.11. Kiểm tra `pcs constraint colocation add --help`; phiên bản mới có thể yêu cầu dạng `score=INFINITY`. Không dùng `--force` để bỏ qua thông báo không hiểu cú pháp. ID ràng buộc được đặt riêng để có thể thu hồi đúng đối tượng. [Manual pcs(8)](https://manpages.debian.org/bookworm/pcs/pcs.8.en.html#constraint).

Hướng `lab-vip with lab-fs` bảo đảm không đưa VIP sang nút không có mount. Hướng `lab-web with lab-vip` nối nốt dịch vụ vào chuỗi. Hai order constraint bổ sung quan hệ thời gian mà colocation không cung cấp.

Đặt trạng thái mong muốn và độ bám cho chính ba tài nguyên lab:

```bash
sudo pcs -f planned.xml resource meta lab-fs \
  target-role=Started resource-stickiness=200

sudo pcs -f planned.xml resource meta lab-vip \
  target-role=Started resource-stickiness=0

sudo pcs -f planned.xml resource meta lab-web \
  target-role=Started resource-stickiness=0

sudo pcs -f planned.xml constraint config --full
sudo pcs -f planned.xml resource config
```

Chỉ `lab-fs` có độ bám 200; hai tài nguyên còn lại đặt 0 để dễ quan sát chính sách của ví dụ, không sửa defaults toàn cụm. Khi tất cả còn dừng, độ bám chưa tạo lợi thế cho nút nào. Với các giả định đã nêu, `ha-a` được ưu tiên 100 so với 0 của `ha-b`.

### 3.5. Kiểm tra cấu hình và mô phỏng

```bash
sudo crm_verify --xml-file planned.xml --verbose
```

Phải xử lý lỗi và hiểu cảnh báo trước khi áp dụng. `crm_verify` kiểm tra XML, schema và một số cấu hình sai phổ biến; kết quả hợp lệ không chứng minh thiết bị tồn tại, nginx đọc được dữ liệu hay mạng truy cập được VIP. [Manual crm_verify(8)](https://manpages.debian.org/bookworm/pacemaker-cli-utils/crm_verify.8.en.html).

```bash
sudo crm_simulate --xml-file planned.xml --simulate \
  --show-scores --save-dotfile start.dot
```

Đọc Transition Summary, vị trí đích và quan hệ trong `start.dot`. Nếu có Graphviz, có thể chuyển file DOT thành SVG để xem đồ thị. Các probe/monitor ban đầu có thể xuất hiện trước chuỗi start; đó là kiểm tra trạng thái, không phải việc dịch vụ khởi động sai thứ tự.

Kết quả cần đối chiếu:

- Ba tài nguyên được phép chạy và cùng chọn `ha-a`.
- Start của `lab-vip` phụ thuộc start thành công của `lab-fs`.
- Start của `lab-web` phụ thuộc start thành công của `lab-vip`.
- Không có hành động tài nguyên bị chặn mà bạn chưa giải thích được.

Mô phỏng dùng logic lập lịch và giả định kết quả hành động, không thực sự mount ổ hoặc thêm VIP. Nó không thay thử nghiệm vận hành. [ClusterLabs: Simulate Cluster Activity](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Administration/html/tools.html#simulate-cluster-activity-with-crm-simulate).

### 3.6. Áp dụng một lần trong lab

Chỉ làm bước này sau khi kiểm tra đạt, không có quản trị viên khác sửa cùng tài nguyên và bạn chấp nhận website lab bắt đầu chạy.

```bash
sudo pcs cluster cib-push planned.xml diff-against=before.xml
sudo pcs status --full
sudo pcs constraint config --full
```

Bản thay đổi đưa cả ràng buộc và `target-role=Started` vào cụm. Lệnh push thành công chỉ chứng minh cấu hình đã được nhận, chưa phải website hoạt động tốt.

Trên nút đang giữ ba tài nguyên:

```bash
findmnt --mountpoint /srv/ha-web
ip -br address
systemctl is-active nginx
```

Từ máy khách trong mạng lab:

```bash
curl --fail --max-time 5 http://192.0.2.80/
```

Phải thấy đúng `HA-LAB-OK`, không chỉ một trang mặc định HTTP 200. Kiểm tra trên nút còn lại rằng không có VIP, mount hay nginx ngoài mong muốn. VIP phải là địa chỉ riêng được cấp cho dịch vụ, không lấy lại địa chỉ cố định của một nút. [ClusterLabs: floating IP resource](https://clusterlabs.org/projects/pacemaker/doc/2.1/Clusters_from_Scratch/html/active-passive.html#add-a-resource).

### 3.7. Thử chuyển đổi có kiểm soát rồi phục hồi nút

Nếu kết quả hiện tại đúng là cả ba đang trên `ha-a`, đưa **chỉ nút này** vào standby:

```bash
sudo pcs node standby ha-a
sudo pcs status --full
```

Quan sát cụm hoàn tất chuyển đổi trước khi thao tác tiếp. Trong lần chuyển đổi bình thường, chuỗi ở nút cũ phải dừng web → VIP → filesystem; nút mới khởi động filesystem → VIP → web. Không tháo mount hoặc dừng nginx bằng tay để thúc cụm chạy nhanh hơn.

Lặp lại kiểm tra mount, VIP và HTTP, lần này tại `ha-b`. Sau khi đạt:

```bash
sudo pcs node unstandby ha-a
sudo pcs status --full
```

Trong dữ kiện lab không có điểm hoặc lỗi khác, `lab-fs` đang chạy tại `ha-b` có độ bám 200, cao hơn ưu tiên 100 dành cho `ha-a`. Kỳ vọng chuỗi tiếp tục ở `ha-b`, tránh thêm một lần gián đoạn. Nếu không như vậy, xem điểm thực tế thay vì tăng điểm ngẫu nhiên.

Standby là phép thử di chuyển có kế hoạch. Nó không chứng minh cơ chế fencing hoạt động khi một nút mất nguồn hoặc mất liên lạc; hai phép thử có mục đích khác nhau.

## 4. Chẩn đoán khi kết quả không giống dự kiến

Tách “cấu hình được nhận”, “scheduler chọn phương án”, “agent làm được” và “khách dùng được dịch vụ” thành bốn lớp.

| Hiện tượng | Kiểm tra trước | Hướng xử lý |
|---|---|---|
| Cả chuỗi dừng | Quorum, fencing, maintenance, target-role, các nút hợp lệ | Giải thích điều kiện chặn trước; không hạ yêu cầu bảo vệ |
| Mount dừng, VIP và web cũng dừng | Lỗi của `lab-fs` và chuỗi phụ thuộc | Sửa nguyên nhân mount; đây có thể là hành vi đúng của ràng buộc |
| VIP và web nằm khác nút | Hai colocation, đúng ID, trạng thái managed | Kiểm tra bản cấu hình live có đủ ràng buộc, không chỉ file dự thảo |
| Tất cả Started nhưng HTTP sai | Mountpoint thực, nội dung file, cấu hình nginx, firewall và đường mạng | Kiểm tra end-to-end, không chỉ trạng thái tiến trình |
| Không quay về `ha-a` | Stickiness, location, lỗi, ban/move còn sót | So sánh với chính sách mong muốn trước khi coi là lỗi |
| Cụm không dừng được mount | Tiến trình còn dùng dữ liệu, lỗi stop và fencing | Không force-unmount hay khởi động bản sao thứ hai để lách lỗi |

Các lệnh đọc trạng thái hữu ích:

```bash
sudo pcs status --full
sudo crm_mon --one-shot
sudo pcs constraint config --full
sudo journalctl -u pacemaker -u corosync --since "10 minutes ago"
```

`crm_mon` cung cấp góc nhìn theo nút/tài nguyên và thông tin lỗi. Ghi lại hành động đầu tiên thất bại cùng nút xảy ra lỗi; lỗi của phần phụ thuộc thường chỉ là hệ quả. [ClusterLabs: Monitor a Cluster](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Administration/html/tools.html#monitor-a-cluster-with-crm-mon).

Khi cần xem lại quyết định, xuất một CIB mới vào file riêng rồi dùng `crm_simulate --xml-file ... --simulate --show-scores`. Không coi bản `planned.xml` cũ là ảnh trạng thái hiện tại. Có thể dùng các lựa chọn mô phỏng nút lên/xuống, nhưng chúng chỉ sửa tình huống giả lập, không tác động phần cứng thật. [Manual crm_simulate(8)](https://manpages.debian.org/bookworm/pacemaker-cli-utils/crm_simulate.8.en.html).

## 5. Thu hồi thay đổi mà vẫn giữ thứ tự dừng

Nếu chưa push, cụm chưa đổi; chỉ cần không áp dụng file dự thảo. Nếu đã push và muốn trả lab về trạng thái ban đầu, trước hết đưa cả ba tài nguyên về trạng thái dừng trong một bản CIB mới, **giữ nguyên các ràng buộc** để Pacemaker dừng chúng có thứ tự:

```bash
sudo pcs cluster cib running.xml
sudo cp running.xml stopped.xml

sudo pcs -f stopped.xml resource meta lab-fs target-role=Stopped
sudo pcs -f stopped.xml resource meta lab-vip target-role=Stopped
sudo pcs -f stopped.xml resource meta lab-web target-role=Stopped

sudo crm_verify --xml-file stopped.xml --verbose
sudo pcs cluster cib-push stopped.xml diff-against=running.xml
sudo pcs status --full
```

Chỉ sau khi xác nhận cả ba đã dừng, không còn mount hoặc VIP ngoài mong muốn, mới xóa đúng năm ràng buộc của bài:

```bash
sudo pcs constraint delete \
  col-lab-vip-fs col-lab-web-vip \
  ord-lab-fs-vip ord-lab-vip-web loc-lab-fs-ha-a
```

Khôi phục các meta-attribute về giá trị đã lưu trong `before.xml` nếu cần hoàn nguyên đầy đủ; nếu ban đầu không khai báo stickiness, gỡ phần khai báo mới thay vì ghi đè defaults toàn cụm. Đảm bảo `ha-a` không còn standby do phép thử.

Không nạp đè toàn bộ CIB cũ để rollback nhanh vì có thể mất thay đổi của người khác. Không xóa colocation trong khi ứng dụng còn chạy: việc đó có thể mở đường cho các tài nguyên bị tách nút trước khi đã dừng an toàn.

## 6. Khi nào nên dùng group?

Một group biểu diễn gọn chuỗi tài nguyên cùng nút, khởi động theo thứ tự liệt kê và dừng theo thứ tự ngược. Đó thường là lựa chọn thuận tiện cho một ngăn xếp đơn giản như lab này. Group không phải giao dịch “tất cả hoặc không có gì”: nếu thành viên sau không chạy được, các thành viên trước có thể vẫn hoạt động.

Bài dùng ràng buộc tường minh để nhìn rõ từng quan hệ. Nếu chọn chuyển sang group, hãy coi đó là một thay đổi thiết kế riêng và kiểm tra lại ràng buộc cũ; không chồng thêm group vào lab đang chạy chỉ để có cấu hình ngắn hơn. [ClusterLabs: Groups](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/collective.html#groups-a-syntactic-shortcut).

## 7. Tự kiểm tra trên chính ví dụ

Trước khi xem phần đối chiếu, trả lời:

1. Chỉ giữ hai order constraint thì web có chắc cùng nút với mount không?
2. Chỉ giữ hai colocation thì web có chắc khởi động sau mount không?
3. Khi `lab-fs` không thể chạy trên cả hai nút, có nên cho web chạy với thư mục mountpoint rỗng không?
4. Sau failover, `ha-a` phục hồi nhưng cả chuỗi vẫn tại `ha-b`: dữ kiện nào khiến điều này đúng mong muốn?

### Đối chiếu

1. Không. Thứ tự hành động không áp đặt cùng vị trí.
2. Không. Cùng vị trí không xác định thứ tự start/stop.
3. Không. Chuỗi phụ thuộc phải chặn web; mountpoint tồn tại không chứng minh dữ liệu đã được mount.
4. Lab đặt độ bám 200 trên `lab-fs`, lớn hơn điểm ưu tiên 100 cho `ha-a`, với giả định không có tác động khác.

**Nguyên tắc vận hành:** mô tả đủ thứ tự, vị trí và ưu tiên; kiểm tra trên CIB bản sao; xác nhận bằng cả trạng thái cụm lẫn yêu cầu thực của khách; giữ fencing và tính độc quyền dữ liệu làm điều kiện không được bỏ qua.

