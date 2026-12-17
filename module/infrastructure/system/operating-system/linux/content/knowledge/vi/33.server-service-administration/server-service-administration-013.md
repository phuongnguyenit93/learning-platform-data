# Thiết lập thành viên và quorum phù hợp số nút rồi kiểm thử mất liên lạc để nhận diện nguy cơ split-brain

## Mục tiêu và phạm vi

Trong quản trị dịch vụ máy chủ Linux, một máy không trả lời chưa chắc đã tắt: nó có thể chỉ mất mạng cụm nhưng vẫn phục vụ ứng dụng hoặc ghi dữ liệu. Bài học dùng Corosync trên Ubuntu Server 24.04 LTS để xác định nhóm nút nào còn đủ phiếu khi mạng bị phân hoạch.

Sau bài học, người học có thể:

- Lập danh sách thành viên với định danh và địa chỉ ổn định.
- Tính quorum theo số phiếu, phân biệt cấu hình hai nút với đa số thông thường.
- Kiểm thử phân hoạch mạng có giới hạn và có đường phục hồi.
- Đọc bằng chứng ở cả hai phía thay vì chỉ nhìn một màn hình trạng thái.
- Giải thích vì sao quorum không thay thế fencing.

**Lab chỉ chạy Corosync trên ba VM mới, không chạy Pacemaker, cơ sở dữ liệu, VIP hay ổ đĩa dùng chung.** Mục tiêu là quan sát membership và quorum, không chứng nhận khả năng chuyển dịch vụ hoặc tính toàn vẹn dữ liệu.

## 1. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi được trả lời | Không chứng minh được điều gì? |
|---|---|---|
| Membership | Nút cục bộ đang thuộc nhóm liên lạc nào? | Nút vắng mặt đã tắt hoặc đã ngừng ghi |
| Quorum | Nhóm hiện tại có đủ phiếu theo cấu hình không? | Ứng dụng đã dừng an toàn ở phía kia |
| Fencing | Nút đáng ngờ đã bị ngăn tiếp tục truy cập tài nguyên chưa? | Bản sao dữ liệu nào mới nhất sau một sự cố ghi kép |

Corosync cung cấp lớp liên lạc, membership và quorum; Pacemaker quyết định hành động đối với tài nguyên. Trong hệ thống HA có dữ liệu ghi, cần cả quyết định hợp lệ lẫn cơ chế cô lập nút không thể tin cậy. Xem tổng quan kiến trúc tại [Ubuntu Server: High availability](https://ubuntu.com/server/docs/explanation/intro-to/high-availability/).

**Split-brain** là tình trạng các phía bị chia cắt cùng hành xử như chủ sở hữu hợp lệ của tài nguyên độc quyền. Hai nhóm membership chưa tự động đồng nghĩa với split-brain: nếu chỉ một nhóm được phép hoạt động, hoặc tất cả dừng an toàn, hệ thống đang xử lý phân hoạch như thiết kế.

Ví dụ, ha1 và ha2 không còn thấy ha3. Nếu ha3 vẫn chạy một dịch vụ ghi do người quản trị khởi động ngoài bộ quản lý cụm, việc ha3 mất quorum không tự giết tiến trình đó. Vì vậy cần kiểm tra cả quyền quyết định của cụm lẫn trạng thái thực của tài nguyên.

## 2. Tính quorum trước khi chọn số nút

Với mô hình đa số tĩnh, mỗi nút một phiếu, không QDevice và không cơ chế đặc biệt:

```text
N = tổng số nút có phiếu được cấu hình
Q = floor(N / 2) + 1
Một phân hoạch có quorum khi số phiếu hiện diện >= Q.
Số nút tối đa có thể mất mà phần còn lại vẫn có quorum = N - Q.
```

| Nút có phiếu N | Quorum Q | Mất tối đa bao nhiêu nút mà phần còn lại vẫn đủ phiếu? |
|---:|---:|---:|
| 1 | 1 | 0; không có dự phòng nút |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |

Bảng này là phép tính của mô hình đã nêu, không phải lời hứa chịu mọi loại lỗi. Ba VM nằm trên cùng một hypervisor vẫn có thể mất đồng thời. Hai NIC nối cùng một switch cũng chưa tạo ra hai miền lỗi độc lập.

Khi dùng trọng số, thay N bằng tổng phiếu V và cộng phiếu của từng thành viên, không đếm số máy. Không tự tăng phiếu một nút chỉ để giữ dịch vụ chạy: làm vậy thay đổi nhóm có quyền quyết định.

Lý do đa số ngăn hai nhóm rời nhau cùng hợp lệ là `2 × Q > V`. Nếu hai nhóm đều đủ Q, tổng phiếu của chúng phải vượt V, điều không thể với hai tập rời nhau và một cấu hình nhất quán.

Trong Corosync, `nodelist` có thể cung cấp tổng phiếu dự kiến. Nếu khai báo thêm `quorum.expected_votes`, giá trị đó ghi đè phần tự tính. Cấu hình phải nhất quán giữa các nút. Xem [votequorum(5), Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man5/votequorum.5.html).

### Hai nút và một trọng tài bên ngoài

Cặp hai nút thuần đa số cần cả hai phiếu. Tùy chọn `two_node: 1` hạ quorum xuống một phiếu và tự bật `wait_for_all`. Sau khi điều kiện khởi động đã thỏa, phân hoạch 1+1 có thể khiến cả hai phía có quorum; fencing trở nên đặc biệt quan trọng. `wait_for_all` kiểm soát lần đạt quorum đầu tiên, không phân xử mọi đứt mạng về sau. Đây là hành vi được mô tả trong [votequorum(5)](https://manpages.ubuntu.com/manpages/noble/man5/votequorum.5.html).

Một lựa chọn thiết kế là hai nút cộng QDevice một phiếu. Với mô hình `net`, daemon QDevice trên các nút trao đổi với QNetd bên ngoài để phân xử. QDevice không chứa bản sao dữ liệu và không thay fencing. Hãy đặt trọng tài ngoài miền lỗi chung của hai nút; kiểm tra phiếu thực tế thay vì mặc định mọi QDevice đều một phiếu. Tham khảo [corosync-qdevice(8)](https://manpages.ubuntu.com/manpages/noble/man8/corosync-qdevice.8.html).

Ví dụ thiết kế hai nút + một phiếu trọng tài:

- Hai nút còn liên lạc nhưng trọng tài mất: hai phiếu nút vẫn đạt ngưỡng hai.
- Một nút và trọng tài cùng mất: nút còn lại có một phiếu, không đạt ngưỡng hai.
- Hai nút mất liên lạc với nhau nhưng cùng tới được trọng tài: cần kiểm tra quyết định của thuật toán phân xử, không cộng cùng một phiếu cho cả hai phía.

Không áp dụng công thức đa số đơn giản một cách máy móc cho `two_node`, trọng số không đều, auto tie-breaker hay last-man-standing. Lab dưới đây cố ý không dùng các cơ chế đó.

## 3. Thiết kế lab ba nút an toàn

### 3.1. Dữ kiện thực hành

Chuẩn bị ba VM Ubuntu Server 24.04 LTS, cùng phiên bản gói Corosync, đồng hồ đồng bộ và tài khoản quản trị có sudo.

| Máy | Hostname | Mạng quản trị, NIC enp0s3 | Mạng cụm, NIC enp0s8 | nodeid | Phiếu |
|---|---|---|---|---:|---:|
| A | ha1 | 10.30.0.11/24 | 10.40.0.11/24 | 1 | 1 |
| B | ha2 | 10.30.0.12/24 | 10.40.0.12/24 | 2 | 1 |
| C | ha3 | 10.30.0.13/24 | 10.40.0.13/24 | 3 | 1 |

Máy quản trị dùng địa chỉ `10.30.0.100`. Các địa chỉ và tên NIC trong bảng là dữ kiện của lab; thay chúng nếu môi trường khác. Cấu hình IP tĩnh bằng Netplan trước khi bắt đầu. Không đặt default route trên mạng cụm riêng này.

Điều kiện bắt buộc:

1. Mạng cụm là mạng lab cô lập, không phục vụ người dùng thật.
2. Có console VM hoạt động độc lập với SSH.
3. SSH từ máy quản trị đi qua enp0s3; không đi qua NIC sắp ngắt.
4. Không có Pacemaker đang chạy, tài nguyên HA, shared storage hay dữ liệu cần bảo toàn trên các VM.
5. Mỗi nút chỉ có một đường Corosync trong lab này. Nếu còn đường dự phòng, ngắt một NIC có thể chưa tạo phân hoạch.
6. Firewall chỉ cho phép lưu lượng cụm cần thiết giữa các IP lab. Không tắt firewall toàn máy để làm phép thử thành công.

Trên từng nút, ghi nhận:

```bash
hostname
ip -br address
ip route get 10.30.0.100
systemctl is-active pacemaker
```

Kết quả route phải chỉ ra NIC quản trị. Pacemaker phải không hoạt động hoặc chưa cài; nếu đang hoạt động, dừng bài thực hành và xác minh lại đây có thật sự là VM lab mới hay không. Không tự dừng một cụm chưa rõ quyền sở hữu.

### 3.2. Cài và giữ dịch vụ dừng khi chuẩn bị

Trên cả ba VM:

```bash
sudo apt update
sudo apt install corosync
sudo systemctl disable --now corosync
dpkg-query -W -f='${Package} ${Version}\n' corosync
```

Lệnh `disable --now` giữ lab không tự chạy lại sau reboot trong lúc chuẩn bị; cuối phần cấu hình sẽ khởi động thủ công. Không dùng thao tác này trên một nút đang phục vụ cụm thật.

### 3.3. Dùng chung khóa xác thực, không phát sinh ba khóa khác nhau

Chỉ trên ha1, tạo khóa mới cho cụm lab:

```bash
sudo corosync-keygen
sudo chown root:root /etc/corosync/authkey
sudo chmod 0400 /etc/corosync/authkey
```

Chuyển **đúng cùng khóa** sang ha2 và ha3 bằng kênh SSH hoặc công cụ quản lý bí mật đã được cấp quyền. Không gửi khóa vào chat, repository hay ticket. Trên máy nhận, cài từ đường dẫn bản chuyển tạm được bảo vệ:

```bash
# Thay đường dẫn dưới đây bằng file khóa nhận qua kênh an toàn.
sudo install -D -o root -g root -m 0400 \
  /duong-dan-an-toan/authkey /etc/corosync/authkey
```

Xóa bản chuyển tạm theo quy trình quản lý bí mật sau khi kiểm tra. Không chạy `corosync-keygen` riêng trên ha2/ha3 vì sẽ tạo khóa khác. Hành vi tạo khóa và quyền file được mô tả trong [corosync-keygen(8)](https://manpages.ubuntu.com/manpages/noble/man8/corosync-keygen.8.html).

### 3.4. Khai báo cùng một danh sách thành viên

Sao lưu file cấu hình hiện có của từng VM lab trước khi sửa:

```bash
sudo cp -a /etc/corosync/corosync.conf \
  "/etc/corosync/corosync.conf.before-lab.$(date +%Y%m%d%H%M%S)"
sudoedit /etc/corosync/corosync.conf
```

Ghi cùng nội dung sau trên cả ba nút:

```text
totem {
    version: 2
    cluster_name: quorum-lab
    transport: knet
    ip_version: ipv4
    crypto_cipher: aes256
    crypto_hash: sha256
}

nodelist {
    node {
        name: ha1
        nodeid: 1
        ring0_addr: 10.40.0.11
        quorum_votes: 1
    }
    node {
        name: ha2
        nodeid: 2
        ring0_addr: 10.40.0.12
        quorum_votes: 1
    }
    node {
        name: ha3
        nodeid: 3
        ring0_addr: 10.40.0.13
        quorum_votes: 1
    }
}

quorum {
    provider: corosync_votequorum
}

logging {
    to_syslog: yes
    to_logfile: no
    debug: off
}
```

Mỗi `nodeid` là duy nhất; `name` khớp hostname tương ứng. Không sửa cả ba stanza thành tên hoặc địa chỉ của nút cục bộ. `ring0_addr` là địa chỉ giao tiếp cụm, không phải IP ảo của dịch vụ. `version: 2` là phiên bản định dạng Totem, không phải yêu cầu cài Corosync 2.

Mẫu dùng KNET, xác thực và mã hóa; khóa không được viết trực tiếp vào cấu hình. Cấu trúc được giải thích trong [corosync.conf(5), upstream 3.1.7](https://github.com/corosync/corosync/blob/v3.1.7/man/corosync.conf.5), cùng [mẫu cấu hình upstream](https://github.com/corosync/corosync/blob/v3.1.7/conf/corosync.conf.example).

Trên từng VM:

```bash
sudo corosync -t
sudo sha256sum /etc/corosync/corosync.conf
sudo sha256sum /etc/corosync/authkey
```

Chỉ tiếp tục khi kiểm tra cấu hình thành công, ba hash cấu hình giống nhau và ba hash khóa giống nhau. Hash giống nhau chỉ chứng minh file bằng nhau, không chứng minh địa chỉ hoặc topology đúng. Không xuất nội dung khóa. Tùy chọn `-t` kiểm tra cấu hình rồi thoát theo [corosync(8), upstream](https://github.com/corosync/corosync/blob/v3.1.7/man/corosync.8).

Vì có ba stanza mỗi stanza một phiếu, tổng phiếu dự kiến là ba và quorum là hai. Không thêm `expected_votes: 1` hoặc `two_node: 1` vào mẫu để xử lý lỗi khởi động.

## 4. Đọc trạng thái nền trước khi gây lỗi

Trên cả ba nút, khởi động rồi kiểm tra:

```bash
sudo systemctl start corosync
sudo systemctl status corosync --no-pager
sudo corosync-quorumtool -s
printf 'exit=%s\n' "$?"
sudo corosync-quorumtool -l -i
date -Is
```

Sau khi cả ba đã gia nhập và trạng thái ổn định, các trường cốt lõi phải tương ứng:

```text
Nodes:            3
Quorate:          Yes
Expected votes:   3
Total votes:      3
Quorum:           2
```

Đây là **trích trường kỳ vọng**, không phải toàn bộ output hoặc kết quả đã chạy sẵn. Thứ tự và các trường bổ sung có thể khác. Danh sách thành viên phải có nodeid 1, 2, 3 và đúng địa chỉ.

`corosync-quorumtool -s` trả mã 0 khi có quorum, mã 2 khi không có quorum; mã 1 là lỗi chung. Phải lấy `$?` ngay sau lệnh cần đo, không sau lệnh khác. `-l` liệt kê nút, `-i` hiển thị địa chỉ IP. Xem [corosync-quorumtool(8), upstream](https://github.com/corosync/corosync/blob/v3.1.7/man/corosync-quorumtool.8).

Không tiếp tục nếu ngay đường nền đã thiếu thành viên. Lưu thời điểm, output ở cả ba nút và log liên quan vào biên bản kiểm thử nội bộ. Không kết luận cụm khỏe chỉ vì `systemctl` báo daemon active.

## 5. Worked example: tách ha3 khỏi ha1 và ha2

### 5.1. Dự đoán trước

Giả định cấu hình đúng như mẫu và không thay đổi trong lúc thử:

| Vị trí quan sát | Thành viên sau khi hội tụ | Tổng phiếu hiện diện | Expected votes | Quorum | Kỳ vọng |
|---|---|---:|---:|---:|---|
| ha1 hoặc ha2 | ha1, ha2 | 2 | 3 | 2 | Quorate: Yes |
| ha3 | ha3 | 1 | 3 | 2 | Quorate: No |

Expected votes không tự trở thành một chỉ vì ha3 chỉ còn thấy chính nó. Nếu thấy ngưỡng hạ xuống một, phải tìm cấu hình hoặc thao tác khác mô hình lab.

### 5.2. Đặt đường hoàn tác trước khi ngắt mạng

Mở sẵn console ha3 và ba phiên SSH qua mạng quản trị. Trên ha3, kiểm tra lần cuối:

```bash
ip -br address show dev enp0s8
ip route get 10.30.0.100
```

Chỉ khi xác nhận enp0s8 đúng là NIC lab và đường quản trị không qua đó, đặt timer phục hồi:

```bash
IP_BIN="$(command -v ip)"
rollback="restore-ha3-$(date +%s)"

sudo systemd-run --unit="$rollback" --on-active=90s \
  --timer-property=AccuracySec=1s \
  "$IP_BIN" link set dev enp0s8 up

sudo systemctl status "$rollback.timer" --no-pager
```

Timer phải ở trạng thái chờ trước khi tiếp tục. `--on-active` tạo timer chạy lệnh sau khoảng thời gian chỉ định; đây không phải bảo đảm thời gian thực chính xác. Tham khảo [systemd-run, tài liệu chính thức](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

Timer không thay thế console: reboot, sai tên NIC hoặc lỗi lệnh có thể làm hoàn tác thất bại. Không dùng bài lab này nếu không có khả năng khôi phục độc lập.

### 5.3. Ngắt riêng đường cụm trên ha3

Vẫn trên ha3, trong cùng shell đã đặt biến:

```bash
sudo systemctl is-active --quiet "$rollback.timer" && \
  sudo "$IP_BIN" link set dev enp0s8 down
```

Không sửa Netplan, default route, SSH hay toàn bộ firewall. Lệnh này chỉ thay trạng thái vận hành NIC của VM lab; nó không mô phỏng mọi dạng mất gói, lỗi một chiều hoặc lỗi toàn switch.

Chờ membership hội tụ, rồi chạy trên **từng nút**, qua mạng quản trị:

```bash
date -Is
sudo corosync-quorumtool -s
printf 'exit=%s\n' "$?"
sudo corosync-quorumtool -l -i
sudo journalctl -u corosync --since "-3 min" --no-pager
```

Đối chiếu với bảng dự đoán, không ấn định mọi máy phải phản ứng trong đúng cùng một giây. Trạng thái chuyển tiếp trong quá trình phát hiện lỗi cần được phân biệt với trạng thái ổn định.

### 5.4. Phục hồi và xác minh

Sau khi timer chạy, hoặc muốn kết thúc sớm, dùng console/mạng quản trị ha3:

```bash
sudo ip link set dev enp0s8 up
ip -br address show dev enp0s8
sudo journalctl -u "$rollback.service" --no-pager
```

Nếu phục hồi thủ công trước timer, lệnh `up` chạy lại sau đó không làm hạ NIC. Nếu đổi shell, thay biến `rollback` bằng tên unit đã ghi nhận.

Chạy lại bộ lệnh quorum trên cả ba nút. Chỉ kết thúc ca khi:

- Cả ba cùng thấy ba thành viên, tổng ba phiếu, quorum hai.
- Cả ba báo có quorum.
- NIC và địa chỉ mạng cụm đã phục hồi.
- Không còn một nút bị tách riêng hoặc log lỗi lặp.
- Biên bản có trạng thái trước, trong và sau sự cố.

Để đóng lab, có thể dừng Corosync trên từng VM sau khi đã thu bằng chứng. Không xóa khóa hoặc khôi phục snapshot một nút khi vẫn để nó tham gia cụm đang hoạt động.

## 6. Diễn giải kết quả mà không kết luận quá mức

Một kết quả đúng là: **trong cấu hình ba phiếu tĩnh đã kiểm tra, khi tách ha3, nhóm hai nút giữ quorum và ha3 mất quorum; sau phục hồi, ba nút gia nhập lại**.

Không được suy ra rằng:

- Dịch vụ đã failover, vì lab không chạy dịch vụ.
- Dữ liệu an toàn sau mất liên lạc, vì lab không thử đường ghi hay fencing.
- Mọi phân hoạch một chiều hoặc nhiều đường mạng đều được bảo vệ.
- Việc ping thành công chứng minh liên lạc Corosync hoạt động đúng.

Nếu cả hai phía có quorum, dừng thử và kiểm tra cấu hình hiệu lực: có `two_node`, trọng số khác một, tổng phiếu bị ép thấp, cơ chế phân xử khác, hoặc hai cụm độc lập mang tên giống nhau không? Không tiếp tục nâng cấp hay mở dịch vụ ghi để “thử xem có sao không”.

Nếu cả hai phía **thực sự cùng ghi** vào tài nguyên độc quyền, đó là sự cố nhất quán. Chặn ghi theo runbook, xác minh cô lập, bảo toàn bằng chứng và lựa chọn bản dữ liệu có thẩm quyền trước khi đồng bộ. Không cho hai phía tự hòa nhập chỉ vì mạng đã nối lại.

## 7. Từ lab quorum sang cụm dịch vụ thật

Với Pacemaker, `no-quorum-policy=stop` yêu cầu dừng tài nguyên trong phân hoạch mất quorum. `stonith-enabled=true` cho phép fencing, nhưng chỉ đặt thuộc tính là chưa đủ: phải có thiết bị hoặc cơ chế fencing phù hợp và kiểm thử được. Nút bị treo có thể không thực thi lệnh dừng, nên “đã yêu cầu dừng” khác “đã chắc chắn không còn ghi”. Xem [Pacemaker Explained 2.1: Cluster options](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/cluster-options.html).

Trước khi dùng kết quả cho production, cần một kế hoạch kiểm thử riêng:

| Tình huống | Bằng chứng cần có ngoài quorum |
|---|---|
| Mất một đường mạng cụm | Đường dự phòng hoạt động; không tạo failover không cần thiết |
| Mất toàn bộ liên lạc cụm của một nút | Nút cô lập không còn quyền sở hữu/ghi sau quá trình xử lý |
| Mất nút đang giữ dịch vụ | Fencing hoàn tất trước khi cấp quyền ghi độc quyền ở nút khác |
| Mất QNetd trong thiết kế có QDevice | Phiếu và khả năng phục vụ đúng với ma trận lỗi đã duyệt |
| Nút trở lại sau cô lập | Không tự giành lại vai trò với dữ liệu cũ |
| Mất một miền hạ tầng chung | Số phiếu còn lại phù hợp mục tiêu thiết kế |

Không dùng `no-quorum-policy=ignore`, tắt STONITH hay hạ expected votes như cách sửa nhanh một cụm không đủ phiếu. Chúng thay đổi hàng rào an toàn, không sửa đường mạng hoặc chứng minh nút bên kia đã ngừng hoạt động.

Thêm/bớt thành viên là thay đổi cấu hình có chủ đích, khác với một nút tạm offline. Hãy tính lại ma trận phiếu, dùng công cụ quản trị được hỗ trợ của cụm, xác minh cấu hình đã đồng nhất và diễn tập trong maintenance window. Không xóa stanza của nút mất liên lạc chỉ để làm mất cảnh báo.

## 8. Bài tập tự kiểm tra

### Đề bài

1. Cụm năm nút, mỗi nút một phiếu, không QDevice. Khi tách 3+2, phía nào có quorum? Nếu chỉ còn hai nút thì sao?
2. Với cùng giả định, cụm bốn nút chia 2+2 có phía nào được tự tiếp tục không?
3. Trong lab ba nút, ha3 báo “Total votes: 1”, “Quorum: 2”, “Quorate: No”. Đây có nhất thiết là lỗi cần ép quorum không?
4. Vì sao dừng daemon Corosync có chủ đích không tương đương đầy đủ với mất mạng trong khi máy và ứng dụng vẫn chạy?
5. Tại sao cả ba VM báo quorum sau khi nối mạng lại chưa đủ chứng minh hệ thống dịch vụ chống split-brain?

### Tự đối chiếu

1. Q bằng ba; nhóm ba đủ phiếu, nhóm hai không đủ. Chỉ còn hai nút thì không có quorum.
2. Q bằng ba; cả hai nhóm đều thiếu phiếu. Tạm dừng có thể chính là kết quả bảo vệ nhất quán.
3. Không. Đó là kết quả kỳ vọng của một thành viên bị cô lập; phải sửa liên lạc và xác minh trạng thái, không ép phiếu.
4. Dừng có chủ đích cung cấp thông tin rời cụm sạch; mất mạng để lại sự không chắc chắn về hoạt động phía kia. Cần thử đúng kiểu lỗi muốn bảo vệ.
5. Chỉ mới chứng minh membership/quorum phục hồi. Còn phải chứng minh quyền sở hữu tài nguyên độc quyền, đường ghi và fencing khi lỗi xảy ra.

## Ghi nhớ

Thiết kế số nút và số phiếu trước, xác minh cấu hình trên mọi nút, dự đoán kết quả rồi mới gây lỗi có kiểm soát. Khi mất liên lạc, hãy hỏi riêng ba câu: **ai còn được nhìn thấy, ai đủ phiếu, và ai đã chắc chắn bị ngăn ghi?**

