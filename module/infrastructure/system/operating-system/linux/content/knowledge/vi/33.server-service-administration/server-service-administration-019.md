# Khôi phục nút, xác nhận điều kiện chuyển dịch vụ về và kiểm thử quorum, fencing cùng tính nhất quán dữ liệu sau thay đổi

## 1. Mục tiêu và phạm vi

Một nút Linux khởi động lại thành công chưa có nghĩa là nó an toàn để nhận lại dịch vụ. Nút đó có thể đang dùng cấu hình cũ, nhìn nhầm thiết bị lưu trữ, giữ dữ liệu lỗi thời hoặc không còn được thiết bị fencing cô lập đúng cách.

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào quyết định đưa nút trở lại cụm và chuyển dịch vụ về sau sự cố hoặc bảo trì. Môi trường minh họa là Ubuntu Server 24.04 LTS với Corosync, Pacemaker và `pcs`. Ubuntu khuyến nghị dùng `pcs` để quản lý Pacemaker từ Ubuntu 23.04 trở đi; không trộn lệnh `crmsh` và `pcs` trong cùng một quy trình chưa được kiểm chứng. [Ubuntu: chuyển từ crmsh sang pcs](https://ubuntu.com/server/docs/reference/high-availability/migrate-from-crmsh-to-pcs/)

Sau bài học, người học có thể:

- Tách việc sửa nút, cho nút tham gia lại và chuyển quyền phục vụ thành ba quyết định khác nhau.
- Đưa ra điều kiện cho phép hoặc trì hoãn failback bằng bằng chứng cụ thể.
- Phân biệt quorum, fencing và đồng bộ dữ liệu.
- Thiết kế kiểm thử có kiểm soát, xác nhận chỉ một bên được ghi dữ liệu.
- Đối chiếu trạng thái cụm, trải nghiệm máy khách và dữ liệu sau thay đổi.

Bài không hướng dẫn dựng cụm từ đầu, tự động sửa split-brain hay nâng cấp cả cụm lên bản LTS mới. Các thử nghiệm làm mất kết nối hoặc tắt máy chỉ thực hiện trên lab riêng được phép quản trị, có console ngoài băng và dữ liệu có thể bỏ.

## 2. Ba trạng thái không được đánh đồng

| Khái niệm | Ý nghĩa | Chưa chứng minh được điều gì? |
|---|---|---|
| Khôi phục nút | Hệ điều hành, mạng, phần mềm và phần cứng hoạt động lại | Nút đủ điều kiện chạy tài nguyên |
| Tái gia nhập cụm | Corosync/Pacemaker nhận lại thành viên | Dữ liệu đã đúng hoặc dịch vụ nên chuyển về |
| Failback | Chuyển dịch vụ từ nút đang phục vụ về nút đã sửa | Dịch vụ sẽ tốt hơn nếu chuyển ngay |

Failover thường phản ứng với sự cố. Failback nên là thay đổi có kế hoạch. Nếu nút đang phục vụ còn đủ tải và không vi phạm yêu cầu vận hành, giữ dịch vụ tại đó trong khi nút vừa sửa làm dự phòng thường ít rủi ro hơn một lần chuyển bổ sung.

Chuỗi quyết định nên là:

```text
Sửa nguyên nhân
    -> Giữ nút ngoài vai trò phục vụ
    -> Xác minh host, membership, fencing và dữ liệu
    -> Cho phép nút làm ứng viên
    -> Quyết định có cần failback không
    -> Chuyển có kiểm soát nếu cần
    -> Kiểm thử và theo dõi
```

Đừng biến “máy đã lên” thành một tín hiệu tự động đưa dịch vụ trở về.

## 3. Quorum, fencing và dữ liệu bảo vệ ba điều khác nhau

### 3.1. Quorum: phân vùng nào đủ quyền ra quyết định?

Với cấu hình biểu quyết thông thường, quorum yêu cầu đa số phiếu dự kiến. Lab trong bài có ba thành viên, mỗi thành viên một phiếu, không QDevice, không `two_node`, không thay đổi động số phiếu:

```text
Phiếu dự kiến = 3
Ngưỡng đa số = floor(3 / 2) + 1 = 2
Phân vùng 2 nút: đủ quorum
Phân vùng 1 nút: không đủ quorum
```

Đây không phải công thức áp dụng nguyên xi cho mọi cụm. `two_node`, QDevice, `wait_for_all` và các chế độ điều chỉnh quorum làm thay đổi điều kiện vận hành; phải đọc cấu hình thực tế trước khi dự đoán kết quả. QDevice phục vụ phân xử, không phải một bản sao dữ liệu ứng dụng. [Corosync votequorum trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/votequorum.5.html)

Có thể xem quorum bằng:

```bash
sudo corosync-quorumtool -s
sudo corosync-quorumtool -l
```

Với `-s`, mã thoát `0` biểu thị quorate, `2` biểu thị không quorate; mã lỗi khác cần chẩn đoán riêng. Đừng chỉ tìm một dòng “Online” rồi kết luận. [Ubuntu manpage: corosync-quorumtool](https://manpages.ubuntu.com/manpages/noble/man8/corosync-quorumtool.8.html)

Trong lab, `no-quorum-policy=stop` là điều kiện đầu vào. Khi mất quorum, Pacemaker phải dừng các tài nguyên thuộc phân vùng đó. Không đổi sang `ignore` để làm một ca kiểm thử “xanh”. [Pacemaker: tùy chọn toàn cụm](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/cluster-options.html)

### 3.2. Fencing: bên mất liên lạc còn ghi được không?

Fencing làm cho một nút không thể tiếp tục chạy tài nguyên, kể cả khi nó không trả lời lệnh của cụm. Mất ping hoặc mất heartbeat không chứng minh nút đã ngừng ghi. Với một dịch vụ không được chạy hai bản độc lập, khởi động bản mới khi bản cũ chưa được cô lập có thể gây xung đột địa chỉ hoặc hỏng dữ liệu.

Đường điều khiển fencing không được phụ thuộc vào chính nút cần cô lập. Nó cũng không nên chung điểm hỏng duy nhất với mạng liên lạc cụm. Một lệnh SSH yêu cầu nút lỗi tự tắt không thay thế được cơ chế fencing tin cậy. [Pacemaker: fencing](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/fencing.html)

Bằng chứng cần có hai phía:

1. **Phía cụm:** yêu cầu được gửi cho đúng node ID, hoàn thành với kết quả thành công.
2. **Phía hạ tầng:** đúng VM hoặc máy vật lý đã bị tắt hay bị thu hồi quyền truy cập theo thiết kế.

Trạng thái resource fencing “Started” chỉ là tín hiệu giám sát, chưa chứng minh thao tác cô lập thật sự hoạt động. Không dùng xác nhận fencing thủ công để che một lần fencing thất bại.

### 3.3. Đồng bộ dữ liệu: bản nào được phép trở thành nguồn ghi?

Quorum không sao chép dữ liệu. Fencing không sửa dữ liệu đã phân kỳ. Một cụm có thể đủ quorum và fencing đúng nhưng ứng dụng vẫn đọc bản sao cũ.

Tách ít nhất ba lớp kiểm tra:

| Lớp | Cần chứng minh | Ví dụ bằng chứng |
|---|---|---|
| Thiết bị/lưu trữ | Đúng volume, đường dẫn và quyền truy cập | UUID, WWID, đường multipath, trạng thái I/O |
| Cơ chế sao chép | Nút nhận lại đúng vai trò và đã bắt kịp nguồn được chọn | Trạng thái replica, vị trí log đã áp dụng, lịch sử nhánh |
| Ứng dụng | Giao dịch đã xác nhận còn tồn tại, không bị ghi hai lần | ID yêu cầu, tổng kiểm soát, ràng buộc nghiệp vụ |

Không chọn “bản mới nhất” chỉ theo thời gian sửa file hay đồng hồ máy. Không đồng bộ ngược từ nút vừa trở lại vào nút đang phục vụ khi chưa xác định nguồn dữ liệu có thẩm quyền.

## 4. Các cổng kiểm soát trước khi cho nút trở lại

Đây là khung vận hành đề xuất. Mỗi hàng phải có người xác nhận và nơi lưu bằng chứng.

| Cổng | Điều kiện cho phép tiếp tục | Nếu chưa đạt |
|---|---|---|
| Nguyên nhân | Biết nút hỏng vì gì, thay đổi nào đã sửa lỗi và cách phát hiện tái diễn | Giữ ngoài vai trò phục vụ |
| Hệ điều hành | Boot ổn định; kernel, gói, agent và cấu hình nằm trong tổ hợp tương thích đã kiểm thử | Không nâng cấp chéo nhiều thành phần để thử vận may |
| Danh tính | Hostname/node ID không trùng; không có VM clone đang chạy cùng danh tính | Cô lập bản trùng trước khi tham gia |
| Mạng | DNS, route, MTU và mọi liên kết Corosync đúng; đường quản trị/fencing còn hoạt động | Sửa mạng khi nút chưa nhận tải |
| Lưu trữ | Nhìn đúng volume; không lỗi I/O; không tự mount ngoài cluster manager | Không mount cưỡng bức để “kiểm tra nhanh” |
| Fencing | Ánh xạ node sang VM/thiết bị đúng; có bằng chứng thao tác thực đã được kiểm thử | Chặn failback |
| Dữ liệu | Xác định được nguồn chuẩn; hoàn tất bắt kịp hoặc phục hồi theo cơ chế ứng dụng | Giữ replica chưa đủ điều kiện ghi |
| Vận hành | Có cửa sổ thay đổi, ngưỡng dừng, người trực, backup và đường quay lại | Hoãn chuyển dịch vụ |

Trên Ubuntu, kiểm tra thêm những thay đổi dễ bị bỏ sót sau bảo trì:

- Gói được nâng bằng APT có kéo theo phiên bản agent khác giữa các nút không?
- Kernel mới đã thực sự được boot hay máy vẫn chạy kernel cũ?
- Nếu dùng Snap cho thành phần ứng dụng, các nút có chạy revision tương thích không?
- Sửa Netplan có làm mất đường đến storage hoặc mạng điều khiển fencing không?
- Unit ứng dụng có tự khởi động ngoài Pacemaker sau reboot không?
- NTP, chứng thư và quyền truy cập kho bí mật có còn hợp lệ không?

Không chạy một đợt nâng cấp LTS đồng thời với failback để tiết kiệm cửa sổ thay đổi. Cách đó làm khó xác định nguyên nhân khi dịch vụ không trở lại.

## 5. Quan sát trước, thay đổi sau

Các lệnh sau dùng để thu thập hiện trạng trên nút quản trị cụm:

```bash
pcs --version
sudo pcs status --full
sudo pcs property config --all
sudo pcs resource config
sudo pcs constraint config --full
sudo pcs stonith config
sudo pcs stonith history show
sudo journalctl -u corosync -u pacemaker --since "30 minutes ago" --no-pager
```

Bảng ánh xạ lệnh của Ubuntu là điểm đối chiếu khi chuyển từ hướng dẫn `crmsh` sang `pcs`. Cần phân biệt lệnh xem **cấu hình** với lệnh xem **trạng thái chạy**. [Ubuntu: đối chiếu lệnh quản trị](https://ubuntu.com/server/docs/reference/high-availability/migrate-from-crmsh-to-pcs/)

Trên nút vừa sửa, đọc trạng thái hệ điều hành và thiết bị:

```bash
uname -r
systemctl --failed
ip -br address
ip route
lsblk -o NAME,TYPE,FSTYPE,UUID,MOUNTPOINTS
findmnt
sudo journalctl -k -b -p warning --no-pager
```

Không đưa toàn bộ kết quả chứa mật khẩu fencing, địa chỉ quản trị hoặc khóa cụm vào báo cáo công khai. Bản sao cấu hình cần được bảo vệ như một tài liệu vận hành nhạy cảm. Backup cấu hình cụm không phải backup dữ liệu ứng dụng.

### Standby khác maintenance

Standby là cách ngăn nút nhận tài nguyên trong khi vẫn tham gia cụm. Nút standby vẫn đóng góp quorum và vẫn có thể tham gia hoạt động fencing. Maintenance không phải một cách di chuyển dịch vụ an toàn; việc tạm ngừng quản lý/giám sát cần có mục tiêu riêng. [Pacemaker Administration: di chuyển tài nguyên và standby](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Administration/html/moving.html)

Đặt standby trước khi cho nút được phép quay lại, rồi xác nhận trạng thái thực tế sau khi join. Không chỉ dựa vào việc lệnh đặt thuộc tính đã trả về thành công.

## 6. Quyết định có failback hay không

### 6.1. Cho phép nhận tài nguyên không có nghĩa là bắt buộc chuyển về

Gỡ standby làm nút trở thành ứng viên. Vị trí cuối cùng còn phụ thuộc constraint, failcount, điểm ưu tiên và resource stickiness.

Với group, các thành viên được khởi động theo thứ tự khai báo, dừng theo thứ tự ngược lại và có quan hệ đặt cùng nút. Stickiness của các thành viên đang hoạt động cộng vào mức ưu tiên ở lại của group. [Pacemaker: collective resources](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/collective.html)

Ví dụ lab có ba primitive đang hoạt động, mỗi primitive stickiness `100`, không có ưu tiên vị trí khác giữa hai nút dịch vụ. Tổng điểm ở lại là `300`, nên nút vừa unstandby không tự nhiên trở thành nơi chạy tốt hơn. Đừng áp dụng con số này cho cấu hình có rule, utilization hoặc constraint khác mà chưa tính lại.

### 6.2. Chỉ chuyển khi lợi ích rõ hơn rủi ro

Có thể cần chuyển về vì nút hiện tại thiếu năng lực, cần bảo trì tiếp hoặc có yêu cầu vị trí đã phê duyệt. Nếu không, có thể dừng ở trạng thái “nút đã sửa đủ điều kiện dự phòng”.

Trước thao tác chuyển:

1. Kiểm tra dịch vụ hiện tại đang ổn định.
2. Xác định nhóm tài nguyên phải chuyển cùng nhau.
3. Dừng hoặc drain yêu cầu ghi theo giao thức ứng dụng.
4. Chờ giao dịch đang chạy hoàn tất; ghi nhận mốc đã commit.
5. Chuyển bằng cluster manager.
6. Chỉ mở lại ghi khi xác nhận đúng một chủ sở hữu và dữ liệu đúng.
7. Kiểm tra constraint tạm sau thao tác.

Không tự `systemctl start` ứng dụng trên nút đích, không tự gán VIP và không mount filesystem bằng tay để vượt qua quyết định của Pacemaker.

### 6.3. Lưu ý phiên bản pcs

Từ `pcs 0.11`, `resource move` có hành vi tự dọn constraint di chuyển khi đủ điều kiện; hành vi giữ constraint cũ được cung cấp qua `move-with-constraint`. Lab dưới đây cố ý dùng `move-with-constraint` rồi dọn có kiểm soát. Hãy kiểm tra `pcs resource move-with-constraint --help` trên bản đang cài. [Mã nguồn manpage pcs 0.11.7](https://raw.githubusercontent.com/ClusterLabs/pcs/v0.11.7/pcs/pcs.8.in)

`cleanup` xóa thông tin lỗi để cụm thăm dò lại, không sửa nguyên nhân. Nếu chỉ cần xóa một lỗi đã sửa, giới hạn resource, node và dùng `--strict` để tránh lan sang cả group. [Mã nguồn manpage pcs 0.11.7](https://raw.githubusercontent.com/ClusterLabs/pcs/v0.11.7/pcs/pcs.8.in)

## 7. Ví dụ có lời giải: khôi phục một nút của dịch vụ đọc tệp

### 7.1. Bối cảnh lab được chuẩn bị sẵn

Đây là bài kiểm thử trên cụm đã cấu hình, không phải bộ lệnh tạo cụm:

| Thành phần | Dữ kiện |
|---|---|
| Hệ điều hành | Ubuntu Server 24.04 LTS; cú pháp quản trị đối chiếu `pcs 0.11` |
| Thành viên | `ha1`, `ha2`, `ha3`; mỗi nút một phiếu |
| Vai trò | `ha1` và `ha2` chạy dịch vụ; constraint có sẵn cấm group chạy trên `ha3` |
| Quorum | Phiếu dự kiến `3`, ngưỡng `2`; không QDevice hay chế độ quorum đặc biệt |
| Group | `g_lab` gồm `fs_lab -> vip_lab -> web_lab` |
| Dữ liệu | Một volume dùng chung, ext4, mount `/srv/ha-lab`, chỉ được mount trên một nút |
| Dịch vụ | Nginx đọc `/srv/ha-lab/state/ledger.tsv` qua VIP lab, cổng `8080`; không proxy/cache trung gian |
| Fencing | Power fencing qua hypervisor, ánh xạ đúng ba VM; mạng điều khiển độc lập với Corosync |
| Chính sách | `stonith-enabled=true`, `no-quorum-policy=stop`; không maintenance/unmanaged |
| Vị trí | Mỗi primitive của `g_lab` có stickiness `100`; không ưu tiên `ha1` hơn `ha2`; không có ban tạm tồn dư |
| Hiện trạng | `ha1` vừa sửa xong và cluster stack chưa chạy; `ha2` chạy toàn bộ group; `ha3` online |
| Hồ sơ | Có backup dữ liệu và cấu hình; đã kiểm thử fencing cho từng VM trong lab |

Volume chung không phải ba bản sao cần đồng bộ. Tuyệt đối không mount ext4 đó đồng thời trên hai nút, kể cả chỉ để so sánh file. Việc kiểm tra nội dung thực hiện qua nút đang sở hữu volume hoặc qua dịch vụ.

Ledger ban đầu có `1.000` dòng; mỗi dòng là `ID|token|amount`, ID tăng liên tục từ `1` đến `1000`. Chỉ một người vận hành tạo các marker thử nghiệm, không có tiến trình ghi nền. Dịch vụ này chỉ phục vụ đọc, nên marker minh họa kiểm tra lưu trữ xuyên lần chuyển, không đại diện cho commit của cơ sở dữ liệu.

Mọi lệnh trong mục này là lệnh dành cho **lab**. Trước khi chạy, kiểm tra `pcs status` hiển thị đúng cụm và xác nhận console đang ở đúng VM. Không sao chép tên node sang hệ thống thật.

### 7.2. Đề bài và tiêu chí đạt

1. Cho `ha1` tham gia lại nhưng chưa nhận dịch vụ.
2. Nếu mọi cổng kiểm soát đạt, chuyển `g_lab` từ `ha2` về `ha1`.
3. Xác nhận ledger không thay đổi trong khoảng đóng băng ghi.
4. Kiểm thử fencing và mất quorum ở các lượt riêng.
5. Kết thúc với ba phiếu hiện diện, không tài nguyên lỗi, không hai bên cùng mount dữ liệu và không constraint thử nghiệm còn sót.

Ngưỡng dừng do lab chọn: nếu bất kỳ lần chuyển nào chưa ổn định sau `120 giây`, không tiếp tục thử nghiệm tiếp theo. Đây là giới hạn thực hành, không phải thời gian bảo đảm của Pacemaker hay một SLO phổ quát.

### 7.3. Bước A: gia nhập có kiểm soát

Từ `ha2`, đặt standby cho node đã có trong cấu hình:

```bash
sudo pcs node standby ha1
```

Qua console `ha1`, sau khi kiểm tra host và xác nhận không có mount/dịch vụ chạy ngoài cụm:

```bash
sudo pcs cluster start
```

Quan sát từ `ha2`: `ha1` phải online trong trạng thái standby; `g_lab` vẫn trên `ha2`; quorum trở thành `3/3` phiếu với ngưỡng `2`. Nếu `ha1` tự chạy Nginx hoặc mount volume trước khi được cấp tài nguyên, dừng quy trình và sửa quyền quản lý dịch vụ.

Theo dõi host trong khoảng quan sát đã chọn cho lab, ví dụ `15 phút`. Cần không phát sinh lỗi I/O, mất thành viên hoặc lỗi fencing mới. Đạt khoảng thời gian đó chỉ là một điều kiện bổ sung, không thay thế các cổng kiểm soát.

Nếu log cũ ghi `web_lab` lỗi trên `ha1` và nguyên nhân đã được sửa, lưu log trước rồi mới thực hiện riêng:

```bash
sudo pcs resource cleanup web_lab node=ha1 --strict
```

Bỏ qua lệnh này khi không có lỗi cần dọn.

### 7.4. Bước B: tạo mốc đối chiếu trên chủ sở hữu hiện tại

Xác nhận lại `g_lab` và volume đang trên `ha2`. Chỉ trên console `ha2`:

```bash
mountpoint -q /srv/ha-lab || exit 1
printf '%s\n' '1001|lab-before-failback|42' \
  | sudo tee -a /srv/ha-lab/state/ledger.tsv >/dev/null
sudo sync -f /srv/ha-lab/state/ledger.tsv
```

Chỉ chạy khối này **một lần** sau khi kiểm tra ledger chưa có ID `1001`. Nếu lệnh gặp lỗi, không coi marker là đã được chấp nhận. Quyền ghi ở đây dựa trên việc đã xác nhận chủ sở hữu bằng cụm; `mountpoint` một mình không xác minh đúng volume hay quyền sở hữu.

Trên máy khách lab, thay giá trị sau bằng VIP thực của lab:

```bash
VIP=10.77.0.50
curl --fail --silent --show-error --max-time 3 \
  "http://$VIP:8080/ledger.tsv" -o ledger.before.tsv
wc -l ledger.before.tsv
sha256sum ledger.before.tsv
```

Phải thấy `1001` dòng và đúng marker cuối. Bắt đầu khoảng **đóng băng ghi**: không thêm, sửa hoặc xóa ledger cho tới khi đối chiếu xong. Hash của file đang bị ghi không phải mốc so sánh hợp lệ.

### 7.5. Bước C: cho phép ha1 rồi chuyển group

Trước khi unstandby, xác nhận không có constraint ưu tiên bất ngờ khiến tài nguyên tự chuyển:

```bash
sudo pcs node unstandby ha1
sudo pcs status --full
```

Theo dữ kiện lab, group vẫn ở `ha2`. Nếu thực tế khác, dừng để giải thích khác biệt, không chuyển tiếp theo giả định.

Khi mọi điều kiện đạt:

```bash
sudo pcs resource move-with-constraint g_lab ha1 --wait=120
sudo pcs status --full
```

Cần thấy đúng thứ tự: dừng Nginx, gỡ VIP, unmount trên `ha2`; sau đó mount, gán VIP và khởi động Nginx trên `ha1`. Group hỗ trợ thứ tự đó, nhưng vẫn phải xem log khi có nghi ngờ hoặc timeout.

Trên máy khách:

```bash
curl --fail --silent --show-error --max-time 3 \
  "http://$VIP:8080/ledger.tsv" -o ledger.after.tsv
cmp ledger.before.tsv ledger.after.tsv
sha256sum ledger.before.tsv ledger.after.tsv
```

`cmp` phải trả về `0`; hai hash phải bằng nhau. Kiểm tra ID và số dòng:

```bash
awk -F'|' '
  NF != 3 || $1 != NR { bad=1; print "Sai dong", NR > "/dev/stderr" }
  END { if (NR != 1001) bad=1; exit bad }
' ledger.after.tsv
```

Sau đối chiếu, xem constraint do chính lần chuyển này tạo ra. Chỉ khi không có ban/move khác cần giữ cho `g_lab` mới dọn bằng:

```bash
sudo pcs resource clear g_lab
sudo pcs constraint config --full
sudo pcs status --full
```

`clear` không đồng nghĩa “chuyển về vị trí cũ”. Theo điểm ưu tiên đã cho, group tiếp tục ở `ha1`. Nếu có constraint quản trị khác, xóa đúng ID đã ghi nhận thay vì dùng lệnh dọn rộng.

**Kết quả tự đối chiếu của ca failback:** `ha1` sở hữu cả ba tài nguyên; `ha2` không mount volume; ba phiếu hiện diện; file `1001` dòng giữ nguyên; không còn constraint tạm của lần chuyển. Có thể mở lại ghi sau khi mọi kiểm tra đạt.

## 8. Kiểm thử sau thay đổi: tách từng lỗi, khôi phục nền giữa các lượt

Không gây đồng thời mất mạng, lỗi đĩa và tắt nhiều nút rồi cố suy luận nguyên nhân. Mỗi lượt có trạng thái nền, mốc dữ liệu, thao tác duy nhất, kỳ vọng và điểm dừng.

### 8.1. Lượt fencing: chứng minh cô lập thật

Điều kiện nền: ba nút online, `g_lab` trên `ha1`, `ha2` đủ điều kiện nhận group. Đóng băng ghi và lấy lại file chuẩn như ở bước B. Không giả định marker vẫn là `1001` nếu đã có thay đổi khác.

Chỉ trong lab, từ `ha2`, sau khi đối chiếu node ID với VM mục tiêu:

```bash
sudo pcs stonith fence ha1 --off
sudo pcs stonith history show ha1
sudo pcs status --full
```

Kỳ vọng:

- Hypervisor xác nhận đúng `ha1` đã tắt, không phải chỉ mất kết nối quản trị.
- Phân vùng `ha2 + ha3` có hai phiếu và đủ quorum.
- Cụm chỉ phục hồi filesystem và dịch vụ trên `ha2` sau khi việc cô lập được xác nhận.
- Máy khách đọc lại đúng file chuẩn; không thiếu marker đã ghi bền trước thử nghiệm.

Đối chiếu nhật ký: **fencing hoàn tất trước khi bắt đầu tài nguyên xung đột ở nút mới**. Nếu chỉ thấy trạng thái cuối “Started ha2” mà không xác minh được thứ tự và đối tượng bị tắt, chưa đủ để đánh dấu đạt.

Nếu fencing thất bại, không tắt `stonith-enabled`, không khởi động ứng dụng thủ công và không xác nhận giả rằng `ha1` đã tắt. Dừng thử nghiệm, giữ an toàn dữ liệu và sửa đường fencing.

Trước khi bật lại `ha1`, đặt standby từ cụm còn sống; sau khi bật phải kiểm tra lại standby, host, storage và dữ liệu. Chỉ unstandby khi đạt cổng kiểm soát. Giữ group trên `ha2` cho lượt tiếp theo; không cần chuyển về chỉ để “trả lại vị trí”.

### 8.2. Lượt phân vùng mạng: kiểm tra quorum cùng fencing

Điều kiện nền mới: ba nút online, cả `ha1` và `ha2` đủ điều kiện dịch vụ, `g_lab` đang trên `ha2`, không có constraint thử nghiệm còn sót. Lấy mốc ledger mới, đóng băng ghi.

Qua hypervisor lab, chỉ cô lập **mọi liên kết Corosync của ha2** khỏi hai nút còn lại. Không thay mạng client, storage hoặc mạng fencing. Nếu không xác định được chính xác các giao diện đó, không làm lượt này. Giữ console ngoài băng để khôi phục kết nối.

| Phía quan sát | Kết quả cần thấy |
|---|---|
| `ha2` đơn lẻ | Một trong ba phiếu; không quorum; không được tiếp tục cung cấp nhóm dịch vụ ghi |
| `ha1 + ha3` | Hai phiếu; đủ quorum; có khả năng điều khiển fencing tới `ha2` |
| Hypervisor | `ha2` bị fencing đúng mục tiêu khi cụm cần loại bỏ chủ sở hữu cũ |
| `ha1` | Chỉ nhận filesystem/VIP/Nginx sau khi xác nhận loại bỏ nguy cơ chủ sở hữu cũ |
| Máy khách | Có thể gián đoạn trong chuyển đổi; sau phục hồi đọc đúng ledger chuẩn |

Phân vùng thiểu số có thể bị tắt bởi fencing trước khi kịp lưu đủ log dừng tài nguyên. Vì vậy kết hợp log hai phía, lịch sử fencing và trạng thái hypervisor; không yêu cầu một dấu vết không thể tồn tại trên máy đã mất nguồn.

`pcs status` chạy ở một phía không cho biết toàn cảnh. Nếu cả hai phía cùng phục vụ hoặc cùng mount volume, kết quả là **thất bại**, kể cả máy khách vẫn nhận HTTP thành công. Dừng ghi, cô lập theo quy trình sự cố và bảo toàn bằng chứng.

Sau thử nghiệm:

1. Khôi phục các liên kết Corosync đã ngắt.
2. Giữ `ha2` ở standby trước khi cho phép tham gia lại.
3. Lặp lại các cổng host, fencing và dữ liệu.
4. Unstandby khi an toàn; xác nhận ba phiếu, không dịch vụ tự chạy ngoài cụm.
5. Giữ dịch vụ tại nơi đang ổn định; kiểm tra lại constraint và marker.

### 8.3. Điều gì chưa được chứng minh?

Các lượt trên không chứng minh:

- Cụm sống sót khi đồng thời mất hypervisor, storage và mạng quản trị.
- Mọi giao dịch cơ sở dữ liệu đều bền sau failover.
- Không bao giờ có mất dữ liệu khi ứng dụng dùng sao chép bất đồng bộ.
- Backup có thể phục hồi trong RTO.
- Hệ thống chịu được tải thực tế sau chuyển.

Chỉ ghi nhận phạm vi đã thử. Thử reboot một VM không tương đương thử mọi tình huống split-brain.

## 9. Đối chiếu dữ liệu đúng với loại dịch vụ

### 9.1. Dữ liệu file

Hash chỉ có ý nghĩa khi hai phép đọc nhìn cùng một trạng thái ổn định. File lớn hoặc dịch vụ ghi liên tục cần cơ chế snapshot/quiesce phù hợp thay vì đọc hash hai thời điểm rồi kết luận hỏng.

Không chạy `fsck` trên filesystem đang được mount. Không mount thêm volume dùng chung trên nút standby để kiểm tra. Nếu cần sửa filesystem, lập cửa sổ dừng riêng và chứng minh không còn chủ sở hữu ghi.

### 9.2. Cơ sở dữ liệu có replica

Trước khi cho bản sao trở lại làm nguồn ghi, cần kiểm tra theo đúng engine:

- Nó thuộc đúng lịch sử sao chép, không phải nhánh primary cũ đã phân kỳ.
- Vị trí log cần thiết đã được nhận và áp dụng, không chỉ được tải về.
- Vai trò read-only/replica và điều kiện promote đúng.
- Một giao dịch mẫu đã commit được đọc lại qua đường client thực tế.
- Không có cơ chế tự promote độc lập cạnh tranh với Pacemaker.

“Lag bằng 0” là một tín hiệu, không phải bằng chứng độc lập về việc hai bản có cùng lịch sử. Khi đã split-brain, không tự gộp hai thư mục dữ liệu hay chép đè bằng `rsync`.

### 9.3. Đo mất dữ liệu và gián đoạn theo hợp đồng ứng dụng

Đề xuất ghi nhận:

```text
RTO quan sát = thời điểm dịch vụ sử dụng được trở lại
             - thời điểm bắt đầu mất khả năng phục vụ

Mất dữ liệu xác nhận = tập ID đã được ứng dụng xác nhận commit
                    nhưng không còn sau phục hồi
```

Một bộ đếm ID thiếu không tự chuyển thành RPO theo thời gian nếu chưa biết thời điểm commit. Đối với timeout, client có thể không nhận phản hồi dù giao dịch đã commit; cần ID yêu cầu và cơ chế chống ghi lặp để phân biệt “chưa biết kết quả” với “chắc chắn chưa ghi”.

Lab ledger chỉ xác nhận những marker đã được ghi và đồng bộ trước lỗi có còn nguyên hay không. Không dùng kết quả này để tuyên bố RPO bằng 0 cho một dịch vụ giao dịch khác.

## 10. Khi nào phải dừng hoặc quay lại?

| Dấu hiệu | Phản ứng |
|---|---|
| Nút vừa sửa liên tục rời/join | Đưa về standby, giữ tải trên nút ổn định, chẩn đoán mạng/host |
| Fencing trỏ nhầm VM hoặc không tắt được | Chặn mọi bước chuyển cần cô lập, sửa cấu hình và kiểm thử lại |
| Tài nguyên stop timeout | Không chạy bản thứ hai bằng tay; kiểm tra fencing và log |
| Group tách tài nguyên sang nhiều nút | Kiểm tra cấu trúc group/constraint; không chấp nhận trạng thái này trong lab |
| Ledger/hash khác trong khoảng đóng băng | Dừng ghi; xác định đúng volume, đường client và lịch sử thay đổi |
| Replica phân kỳ | Giữ ngoài vai trò ghi, phục hồi theo quy trình dữ liệu của engine |
| Chuyển quá giới hạn lab | Dừng chuỗi kiểm thử; xác định trạng thái thật trước bước tiếp |
| Constraint tạm chặn nút dự phòng | Gỡ đúng constraint do thử nghiệm tạo sau khi đánh giá tác động |

Quay lại không có nghĩa là đẩy dữ liệu cũ trở lại. Nếu nút đích đã nhận giao dịch mới, một lần chuyển ngược cũng cần các điều kiện dữ liệu và quyền sở hữu tương tự. Phục hồi backup hoặc hạ phiên bản có thay đổi định dạng dữ liệu là quy trình riêng.

Pacemaker sử dụng các hoạt động `start`, `stop` và `monitor` để nhận biết tài nguyên; monitor định kỳ phải được cấu hình phù hợp. Một kiểm tra chỉ thấy PID sống không thay thế được việc thử đọc/ghi ở lớp ứng dụng. [Pacemaker: resource operations](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/operations.html)

## 11. Hồ sơ kết thúc thay đổi

Một biên bản ngắn nhưng dùng được nên có:

- Mã thay đổi, người thực hiện, thời gian và phạm vi lab/hệ thống.
- Nguyên nhân, bản sửa và phiên bản kernel/gói/agent liên quan.
- Chủ sở hữu dịch vụ trước, sau và lý do có hoặc không failback.
- Thành viên, phiếu dự kiến, ngưỡng quorum và chính sách mất quorum.
- Đối tượng fencing, bằng chứng hạ tầng và thứ tự các sự kiện quan trọng.
- Mốc dữ liệu, các ID xác nhận, kết quả hash/đối chiếu nghiệp vụ.
- Gián đoạn quan sát, kết quả đọc/ghi từ client và lỗi còn tồn tại.
- Các constraint/standby còn giữ có chủ đích, người chịu trách nhiệm gỡ.
- Phạm vi chưa kiểm thử và kế hoạch theo dõi sau thay đổi.

**Nguyên tắc chốt:** chỉ trả dịch vụ về khi nút đủ khỏe, đủ quyền, có dữ liệu đúng và có thể bị cô lập đáng tin cậy. Cụm “xanh” nhưng chưa chứng minh quyền ghi duy nhất và tính đúng của dữ liệu thì chưa hoàn tất khôi phục.

