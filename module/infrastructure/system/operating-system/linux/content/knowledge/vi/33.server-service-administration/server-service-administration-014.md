# Cấu hình và kiểm chứng fencing STONITH bằng cơ chế phù hợp môi trường ảo hóa trước khi cho phép tài nguyên ghi dữ liệu

## Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn chọn đường điều khiển fencing, ánh xạ đúng nút với máy ảo và thu thập bằng chứng cô lập trước khi đưa dịch vụ ghi dữ liệu vào cụm HA. Môi trường minh họa là Ubuntu Server 24.04 LTS với Pacemaker 2.1, Corosync và `pcs` 0.11.

Đây là thao tác quản trị được ủy quyền. Lệnh fencing có thể **cắt nguồn máy ảo ngay lập tức**, làm mất phiên làm việc và dữ liệu chưa đồng bộ. Chỉ thực hành trên cụm lab dùng một lần, không chứa dữ liệu thật, có console quản trị độc lập và người quản trị hypervisor theo dõi. Các địa chỉ, tên nút và tên VM bên dưới là dữ liệu giả định, không phải thông tin hạ tầng có sẵn.

## 1. Điều kiện an toàn mà fencing phải bảo đảm

Khi mất heartbeat, nút còn lại chỉ biết rằng không liên lạc được với đối tác. Đối tác có thể vẫn chạy và vẫn ghi vào cùng vùng lưu trữ. Nếu khởi động thêm một writer, hai bên có thể làm hỏng dữ liệu.

Fencing là cơ chế cưỡng chế khiến nút không còn khả năng chạy tài nguyên, kể cả khi nút không đáp ứng lệnh của cụm. STONITH thường thực hiện bằng cắt nguồn hoặc khởi động lại; một số cơ chế khác thu hồi quyền truy cập lưu trữ. Không dùng SSH vào **guest đích** rồi gọi shutdown làm hàng rào cuối cùng, vì cách đó phụ thuộc chính guest đang có thể bị treo. Xem [định nghĩa và yêu cầu fencing của ClusterLabs](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/fencing.html).

Nguyên tắc nghiệm thu của bài:

> Khi chưa chứng minh được writer cũ đã mất quyền ghi, không cho writer mới tiếp quản cùng dữ liệu.

Phân biệt ba loại bằng chứng:

| Quan sát | Kết luận hợp lệ |
|---|---|
| Ping guest thất bại | Đường ICMP không đáp ứng; chưa chứng minh guest đã dừng |
| Agent trả được trạng thái hoặc monitor thành công | Có thể truy vấn thiết bị tại thời điểm đó; chưa chứng minh cắt nguồn được |
| Pacemaker ghi fencing thành công và hypervisor xác nhận đúng VM đã tắt | Bằng chứng cho lần thử cắt nguồn đó; còn phải kiểm tra các hướng và tình huống lỗi khác |

## 2. Chọn cơ chế theo quyền điều khiển thực tế

Không chọn agent chỉ vì đã thấy tên nó trong một hướng dẫn. Hãy xác định nơi có quyền cưỡng chế tắt đúng VM:

| Môi trường | Hướng lựa chọn |
|---|---|
| KVM/libvirt, VM cố định trên host | Có thể dùng `fence_virsh` để điều khiển từ hypervisor qua SSH |
| Nền tảng có bộ quản lý VM tập trung | Chọn agent/API tương thích và được nhà cung cấp hỗ trợ; định danh VM phải bền vững |
| Cloud công cộng | Dùng cơ chế/agent được nền tảng hỗ trợ, với quyền dừng đúng instance và kiểm tra trạng thái thực |
| Không có API nguồn phù hợp | Đánh giá fencing lưu trữ hoặc watchdog/SBD theo thiết kế được hỗ trợ; không thay bằng agent giả |

`fence_virsh` chạy lệnh `virsh` trên host quản lý VM, khác với gửi shutdown vào guest. Ubuntu có [hướng dẫn chính thức về agent này](https://ubuntu.com/server/docs/explanation/high-availability/pacemaker-fence-agents/#fence-virsh).

Trước khi chọn, trả lời bốn câu hỏi:

1. Nút còn sống có tới được thiết bị fencing khi mạng heartbeat bị lỗi không?
2. Thiết bị có hoạt động khi guest đích treo không?
3. Nếu VM chuyển host, agent còn tìm được và tắt đúng VM không?
4. Tài khoản có đủ quyền tắt VM nhưng không mở quyền không cần thiết lên hạ tầng khác không?

Nếu VM có live migration hoặc nền tảng tự khởi động lại VM, cấu hình trỏ vào một host cố định có thể trở nên sai. Phải tích hợp vòng đời VM, vị trí hiện tại và cơ chế khôi phục của hypervisor vào thiết kế; không coi “không thấy VM trên host này” là “VM chắc chắn đã tắt”.

## 3. Chuẩn bị cổng chặn trước khi cấu hình

Lab này chưa tạo tài nguyên filesystem, database hay replication có quyền ghi. Không gắn đĩa dùng chung chứa dữ liệu thật. Nếu áp dụng quy trình vào cụm đang có dịch vụ, cần kế hoạch dừng writer, xác nhận đã dừng và giữ tài nguyên ở trạng thái không được khởi động trong suốt thay đổi.

`maintenance-mode=true` không phải lệnh dừng dịch vụ: Pacemaker ngừng quản lý start/stop, trong khi dịch vụ đang chạy có thể tiếp tục ghi. Thuộc tính `target-role=Stopped` yêu cầu cụm dừng tài nguyên được quản lý, nhưng vẫn phải kiểm tra kết quả thực. Xem [Cluster Options](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/cluster-options.html) và [Resource Meta-Attributes](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html#resource-meta-attributes).

Trước buổi thử, lưu bản cấu hình cụm, danh mục VM/UUID, quyền truy cập console và kế hoạch đưa VM trở lại. Chốt người có quyền ra quyết định dừng thử; không thử đồng thời cả hai nút.

## 4. Một ví dụ xuyên suốt: hai VM KVM/libvirt cố định

### 4.1. Giả định lab

| Nút Pacemaker | Tên domain libvirt | Hypervisor, IP quản trị |
|---|---|---|
| `node-a` | `vm-lab-a` | `kvm-a`, `192.0.2.11` |
| `node-b` | `vm-lab-b` | `kvm-b`, `192.0.2.12` |

Cụm đã được dựng, hai nút đang online và thiết kế quorum hai nút đã được kiểm chứng riêng. Bài không thay đổi quorum, không thêm `no-quorum-policy=ignore` để vượt lỗi. Quorum quyết định phía nào được hành động; fencing thực hiện việc cô lập. [ClusterLabs giải thích quan hệ giữa fencing và quorum](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/fencing.html#fencing-and-quorum).

Các giả định bổ sung:

- Hai VM nằm trên hai host riêng; không migration, không tự bật lại VM trong thời gian thử.
- Mạng quản trị hypervisor có đường truy cập độc lập với mạng heartbeat đang được kiểm thử.
- Từ cả hai nút, tài khoản thực thi agent có thể dùng khóa riêng `/root/.ssh/fence_lab` để đăng nhập tài khoản chuyên dụng `fence-lab` trên hai host.
- Quản trị viên đã xác minh fingerprint SSH bằng kênh tin cậy và cấu hình quyền chạy các thao tác `virsh` cần thiết qua sudo không hỏi mật khẩu. Không dùng `NOPASSWD: ALL`, không tắt kiểm tra host key và không đưa khóa riêng vào tài liệu hay kho mã.
- Những đường dẫn và quyền đó tồn tại trên **mọi nút có thể thực thi agent**, không chỉ nút dùng để nhập lệnh `pcs`.

Thiếu bất kỳ giả định nào thì dừng ở bước chuẩn bị, không chạy lệnh cắt nguồn.

### 4.2. Kiểm tra công cụ và định danh

Trên **mỗi nút Ubuntu**:

```bash
sudo apt update
sudo apt install fence-agents-virsh

pcs --version
sudo pcs status --full
sudo pcs stonith describe fence_virsh
man fence_virsh
```

Gói và tên tham số phụ thuộc bản Ubuntu. Ví dụ này dùng gói `fence-agents-virsh` của Noble; đối chiếu [manpage Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/fence_virsh.8.html) và metadata vừa cài trước khi thay đổi. Không lấy tài liệu của bản mới hơn thay cho metadata trên máy.

Trên console quản trị của **kvm-a**, xác nhận tên và UUID; làm tương tự trên kvm-b với `vm-lab-b`:

```bash
sudo virsh -c qemu:///system domuuid vm-lab-a
sudo virsh -c qemu:///system domstate vm-lab-a --reason
```

Đối chiếu UUID với hồ sơ VM được phép thử. Không dùng domain ID dạng số vì đó là định danh runtime. Các lệnh tra cứu trạng thái và UUID được mô tả trong [tài liệu virsh của libvirt](https://www.libvirt.org/manpages/virsh.html#domstate).

Từ mỗi nút có thể thực thi fencing, thử truy vấn **không cắt nguồn** cho VM a:

```bash
sudo fence_virsh \
  --ip=192.0.2.11 --username=fence-lab \
  --identity-file=/root/.ssh/fence_lab \
  --ssh --use-sudo --plug=vm-lab-a --action=status
```

Lặp lại truy vấn với cặp `192.0.2.12` và `vm-lab-b`. Luôn ghi rõ `--action=status`; không dựa vào action mặc định của agent. Kết quả cần khớp VM đang chạy trên console. Bước này chỉ kiểm tra truy cập và định danh, chưa phải nghiệm thu STONITH.

### 4.3. Tạo cấu hình STONITH trong cụm lab

Từ **một nút** đang online, tạo hai thiết bị. `pcs` cập nhật cấu hình dùng chung, không chạy lại hai lệnh create trên mọi nút:

```bash
sudo pcs property set stonith-enabled=true
sudo pcs property set startup-fencing=true

sudo pcs stonith create fence-a fence_virsh \
  ip=192.0.2.11 login=fence-lab \
  identity_file=/root/.ssh/fence_lab ssh=true use_sudo=true \
  pcmk_host_check=static-list \
  pcmk_host_map="node-a:vm-lab-a" pcmk_host_argument=plug \
  pcmk_off_timeout=120s pcmk_reboot_timeout=180s \
  op monitor interval=60s timeout=30s

sudo pcs stonith create fence-b fence_virsh \
  ip=192.0.2.12 login=fence-lab \
  identity_file=/root/.ssh/fence_lab ssh=true use_sudo=true \
  pcmk_host_check=static-list \
  pcmk_host_map="node-b:vm-lab-b" pcmk_host_argument=plug \
  pcmk_off_timeout=120s pcmk_reboot_timeout=180s \
  op monitor interval=60s timeout=30s

sudo pcs constraint location fence-a avoids node-a=INFINITY
sudo pcs constraint location fence-b avoids node-b=INFINITY

sudo pcs stonith config
sudo pcs property config
sudo pcs cluster verify --full
```

Tên bên trái trong `pcmk_host_map` phải đúng tên nút Pacemaker; tên bên phải là domain VM. `pcmk_host_argument=plug` yêu cầu Pacemaker truyền đích qua tham số `plug`. Không dùng ánh xạ rộng cho các VM ngoài lab. Hai location constraint ngăn nút đích trở thành nơi thực thi thiết bị fencing của chính nó.

Các timeout trên là **giá trị khởi đầu của lab**, không phải chuẩn cho mọi hệ thống. Đo thời gian hoàn tất thực tế, tính cả độ trễ API/SSH và retry rồi hiệu chỉnh. Monitor thành công không thay cho phép thử `off`. Tham số do Pacemaker xử lý khác với tham số agent; xem [pacemaker-fenced](https://manpages.ubuntu.com/manpages/noble/man7/pacemaker-fenced.7.html). Nếu kiểm tra cấu hình báo lỗi, giữ nguyên cổng chặn writer và sửa lỗi trước.

### 4.4. Kiểm chứng cắt nguồn qua Pacemaker, lần lượt từng hướng

**Cảnh báo: lệnh tiếp theo tắt cưỡng chế VM a.** Xác nhận lại UUID, mục tiêu, console và việc không có writer trước khi chạy. Từ node-b:

```bash
sudo pcs stonith fence node-a --off
sudo pcs stonith history node-a
sudo pcs status --full
sudo journalctl -u pacemaker --since "10 minutes ago" --no-pager
```

`--off` yêu cầu tắt thay vì reboot. Cú pháp quản trị và xem lịch sử nằm trong [manpage pcs của Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man8/pcs.8.html).

Trong cùng lần thử, trên console **kvm-a**:

```bash
sudo virsh -c qemu:///system domstate vm-lab-a --reason
```

Chỉ chấp nhận khi lịch sử có fencing thành công cho **node-a** và hypervisor xác nhận **vm-lab-a ở trạng thái shut off**. Guest mất kết nối hoặc node báo OFFLINE chưa đủ. Lưu thời điểm bắt đầu, kết thúc, executor, target, kết quả và bằng chứng từ hypervisor.

Sau đó quản trị viên bật lại đúng VM bằng console, đợi node-a gia nhập ổn định, kiểm tra không có dịch vụ ghi tự chạy. Khi cả cụm khỏe lại mới thực hiện cùng quy trình **từ node-a để tắt node-b**, đối chiếu trên kvm-b. Không chạy hai lệnh fencing song song. Phép thử trực tiếp agent thành công nhưng thử qua Pacemaker thất bại vẫn được tính là chưa đạt.

## 5. Nghiệm thu đường lỗi trước khi mở quyền ghi

Hai lần `off` ở trên chứng minh đường điều khiển end-to-end khi các thành phần khỏe. Chúng chưa chứng minh mọi tình huống phân vùng mạng. Trong cùng lab, thực hiện thêm các ca có kiểm soát, từng ca một và khôi phục hoàn toàn trước ca tiếp theo:

| Ca kiểm tra | Bằng chứng cần có |
|---|---|
| Mất riêng mạng heartbeat, vẫn giữ console và đường quản trị hypervisor | Cụm hành động đúng thiết kế quorum; phía được phép tiếp quản cô lập đúng đối tác trước khi tiếp quản |
| Guest đích không đáp ứng | Agent vẫn điều khiển được từ ngoài guest; hypervisor xác nhận VM đã tắt |
| Không truy cập được thiết bị fencing hoặc tài khoản mất quyền | Không được báo thành công giả; khi cần fencing mà chưa hoàn tất, tài nguyên phụ thuộc không được tiếp quản |
| VM khởi động lại sau fencing | Không có writer tự chạy ngoài Pacemaker; nút chỉ quay lại phục vụ theo điều kiện cụm |
| Thay đổi vị trí/định danh VM | Phải cập nhật thiết kế và kiểm thử lại; cấu hình host cố định của ví dụ không được tái sử dụng nguyên trạng |

Không cắt nhầm mạng quản trị đang dùng để cứu hộ. Người vận hành hypervisor phải có sẵn đường hoàn tác ngoài cụm.

Với trường hợp kiểm tra thứ tự tiếp quản, dùng tài nguyên thử vô hại hoặc bản sao lưu trữ bỏ đi. Giữ dữ liệu thật bị cách ly. Khi tạo lỗi, cần bảo đảm kế hoạch thử thực sự đưa cụm vào nhánh **cần fencing**; việc dịch vụ chuyển nút sau một lần dừng bình thường không kiểm chứng được nhánh này. Nếu dùng tài nguyên không ghi, kết quả chỉ chứng minh điều phối, chưa xác nhận tính nhất quán của database hoặc filesystem thật.

Hồ sơ nghiệm thu phải nối được chuỗi sự kiện:

```text
phát hiện lỗi
    -> yêu cầu fencing đúng nút
    -> hypervisor thực sự cô lập đúng VM
    -> Pacemaker nhận kết quả thành công
    -> sau đó mới start/promote tài nguyên thử ở nút tiếp quản
```

Khi cắt đường fencing trong ca âm tính, chuỗi phải dừng trước bước start/promote có nguy cơ tạo writer thứ hai. Không giả mạo xác nhận đã tắt nút bằng `pcs stonith confirm` để làm bài thử “xanh”.

## 6. Mở cổng writer là bước riêng, không phải hệ quả của lệnh create

Pacemaker có thể nhận cấu hình hợp lệ nhưng cấu hình đó chưa từng được thử cắt nguồn. Vì vậy, ngoài cơ chế tự động của cụm cần có quyết định nghiệm thu của người quản trị.

Trước khi cho tài nguyên thật chạy, kiểm tra:

- [ ] Mỗi nút có cơ chế fencing đã thử từ nút còn sống; ánh xạ tên và UUID được lưu.
- [ ] Có bằng chứng trạng thái nguồn thực, lịch sử Pacemaker và kết quả các ca lỗi quan trọng.
- [ ] Quorum, timeout và đường quản trị đáp ứng đúng thiết kế; không còn lỗi fencing chưa giải thích.
- [ ] `stonith-enabled` và `startup-fencing` được giữ bật.
- [ ] Writer không được chạy bằng systemd tự khởi động, cron, script hoặc mount ngoài quyền điều phối của cụm.
- [ ] Tài nguyên ghi có điều kiện `requires=fencing`, hoặc `requires=unfencing` khi cơ chế lưu trữ yêu cầu; không bị hạ xuống `nothing` để vượt lỗi.
- [ ] Quan hệ storage, mount, start/promote và stop/demote của ứng dụng đã được kiểm chứng trên dữ liệu thử.
- [ ] Có sao lưu, kế hoạch phục hồi và người chịu trách nhiệm chấp thuận mở dịch vụ.

`requires=fencing` ràng buộc việc khởi động vào quorum và việc fence các nút lỗi/không rõ trạng thái theo ngữ nghĩa Pacemaker. Nó không tự kiểm tra chất lượng agent hay thay thế biên bản nghiệm thu. Không tạo một order constraint thông thường kiểu “fence resource started rồi mới chạy database” để thay thế cơ chế này. Các điều kiện tài nguyên và yêu cầu không tự khởi động service nằm trong [Cluster Resources](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html).

Sau nghiệm thu mới tạo hoặc cho phép start/promote tài nguyên thật theo quy trình riêng của ứng dụng. Bài này không đưa lệnh mở ghi chung cho mọi database hoặc filesystem.

## 7. Chẩn đoán mà không hạ hàng rào an toàn

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Status đọc được nhưng off bị từ chối | Quyền tắt VM, sudo không tương tác và phạm vi phân quyền hypervisor |
| Agent chạy tay được, Pacemaker thất bại | Khóa/quyền đọc trên executor thực tế, tên tham số trong CIB, mapping và location constraint |
| Báo timeout | Đường mạng quản trị, SSH/API, tiến trình trên host và thời gian tác vụ thực; không tăng timeout vô hạn |
| Node offline nhưng VM còn chạy | Fencing chưa đạt; giữ writer bị chặn, đọc lịch sử và xác minh lại đích |
| Đổi host xong không tìm thấy VM | Cấu hình trỏ sai nơi; kiểm kê vị trí/UUID, không coi VM vắng mặt là đã tắt |
| VM bật lại rồi dịch vụ ghi xuất hiện | Có cơ chế tự khởi động ngoài cụm; dừng thử và sửa quyền sở hữu vòng đời dịch vụ |

Không xử lý lỗi bằng cách tắt STONITH, vô hiệu hóa startup fencing hoặc đổi quorum chỉ để tài nguyên chạy lên. [Clusters from Scratch](https://clusterlabs.org/projects/pacemaker/doc/2.1/Clusters_from_Scratch/html/fencing.html) cảnh báo việc vô hiệu hóa fencing không phù hợp với cụm production.

Nếu chưa sửa được, kết quả an toàn là **chưa cho phép writer mới**, kèm bằng chứng lỗi và kế hoạch khắc phục. Sau đổi agent, khóa, quyền API, topology mạng, vị trí VM hoặc nâng cấp gói Ubuntu LTS, thực hiện lại các phép thử liên quan trước khi tin vào kết quả cũ.

## 8. Tự kiểm tra

1. Vì sao mất ping không đủ để chuyển database sang nút khác?
2. Hai VM nằm cùng host có làm mất nhu cầu fencing không?
3. Vì sao một lần monitor thành công chưa chứng minh tài khoản có quyền tắt VM?
4. Nếu không thể truy cập hypervisor khi cần fence đối tác, writer mới nên làm gì?
5. Thử qua Pacemaker có giá trị gì khác so với chỉ chạy agent bằng tay?

**Gợi ý đối chiếu:** Mất mạng không đồng nghĩa mất quyền ghi. Cùng host không giải quyết phân vùng giữa guest và còn tạo chung miền lỗi. Quyền đọc trạng thái khác quyền thay đổi nguồn. Khi không chứng minh được cô lập, phải chặn tiếp quản nguy hiểm. Thử qua Pacemaker kiểm tra thêm cấu hình, ánh xạ và executor thực tế. Điều cần bảo vệ cuối cùng là dữ liệu, không phải việc bảng trạng thái luôn hiện màu xanh.
