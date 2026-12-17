# Diễn tập bàn giao dịch vụ sau chuyển nút trong cụm HA và đối chiếu thời gian phục hồi với mục tiêu đã đặt

## 1. Kết quả cần đạt và giới hạn của bài

Trong bài thực hành tổng hợp này, bạn đóng vai người vận hành một dịch vụ HTTP thử nghiệm trên Ubuntu Server 24.04 LTS. Bạn cần bàn giao dịch vụ từ nút đang phục vụ sang nút dự phòng, kiểm tra người dùng vẫn gọi được đúng dịch vụ qua địa chỉ chung và giải thích kết quả so với mục tiêu thời gian đã thống nhất.

Sau bài học, bạn phải làm được bốn việc:

1. Phân biệt tài nguyên đã đổi nút với dịch vụ đã phục hồi từ góc nhìn máy khách.
2. Lập điều kiện bắt đầu, điều kiện dừng và trình tự bàn giao có kiểm soát.
3. Thu bằng chứng về phản hồi HTTP hợp lệ, chủ sở hữu tài nguyên và hoạt động fencing.
4. Bàn giao một báo cáo có mục tiêu, số đo, giới hạn phép đo và quyết định đạt hoặc không đạt.

**Đây là tài liệu hướng dẫn cho phòng lab cô lập, không phải biên bản đã chạy thử.** Các lệnh dưới đây chỉ dành cho người học thực hiện trong môi trường được phép. Các số liệu ở phần tự đối chiếu là dữ liệu giả định, không phải kết quả đo thực tế.

Bài dùng Pacemaker để điều phối tài nguyên, Corosync cho thông tin thành viên cụm và `pcs` để quản trị. Canonical khuyến nghị dùng `pcs` từ Ubuntu 23.04 trở đi. Không ghép lẫn cú pháp hướng dẫn dành cho `crmsh` của các bản Ubuntu cũ. [Canonical: High availability](https://ubuntu.com/server/docs/reference/high-availability/)

## 2. Đề bài và mô hình lab

### 2.1. Tình huống

Nhóm vận hành muốn đưa nút đang chạy dịch vụ vào bảo trì. Dịch vụ phải được chuyển sang nút còn lại trước khi bàn giao máy cho người bảo trì.

Dịch vụ trong bài là một endpoint chỉ đọc, không có dữ liệu thật, không ghi cơ sở dữ liệu và không gọi hệ thống bên ngoài:

```text
GET http://192.168.56.100:8080/ready.json

HTTP 200
{"service":"ha-handover","generation":"lab-v1","node":"ha-a"}
```

Sau bàn giao, trường `node` phải đổi sang `ha-b`. Hai trường `service` và `generation` phải giữ nguyên.

### 2.2. Sơ đồ

```text
probe: 192.168.56.50
        |
        | HTTP mới cho từng lần đo
        v
VIP: 192.168.56.100:8080
        |
        +---- ha-a: 192.168.56.11  [ban đầu giữ VIP + nginx]
        |
        +---- ha-b: 192.168.56.12  [dự phòng]

Corosync: mạng lab đã cấu hình, không ngắt trong bài
Fencing: kênh quản trị độc lập, đã được kiểm chứng từ trước
```

| Thành phần | Quy ước |
|---|---|
| Hệ điều hành hai nút | Ubuntu Server 24.04 LTS, cùng cấu hình dịch vụ thử nghiệm |
| Tên nút trong Pacemaker | `ha-a`, `ha-b` |
| Máy đo | `probe`, nằm ngoài hai nút HA, không bỏ phiếu chỉ vì có tên trong sơ đồ |
| Mạng dịch vụ | `192.168.56.0/24`, mạng riêng của lab |
| Giao diện mạng dịch vụ | `enp1s0` trên cả hai nút, phải xác minh trước |
| Nhóm tài nguyên | `grp-ha-lab` |
| Thành viên nhóm | `vip-lab` rồi `web-lab` |
| Quorum | Cơ chế của cụm hai nút đã được thiết kế và nghiệm thu trước |
| Fencing | Thiết bị hoặc cơ chế thật của hypervisor/lab, ánh xạ đúng cả hai nút |
| Dữ liệu | Nội dung JSON nhỏ, chỉ đọc; không shared storage |

Đây là địa chỉ và tên mẫu. Chỉ thay bằng địa chỉ dành riêng cho lab sau khi xác minh không trùng. Không gắn VIP này lên mạng cơ quan hoặc mạng gia đình đang sử dụng.

Bài bắt đầu từ **cụm đã được dựng và nghiệm thu**. Cấu hình Corosync, quorum, xác thực `pcsd` và thiết bị fencing không phải các bước được làm tắt trong bài này. Nếu chưa có môi trường nền đó, chỉ làm phần thiết kế và đánh dấu phần thực nghiệm là chưa thực hiện.

### 2.3. Mục tiêu nghiệm thu đặt trước

Dùng mục tiêu riêng cho **bàn giao có kế hoạch**, ký hiệu `RTO_lab`:

> Không quá 15,0 giây từ lúc máy probe ghi mốc phát lệnh đưa nút nguồn vào standby đến lúc nhận xong phản hồi hợp lệ thứ năm liên tiếp từ nút đích qua VIP.

Mốc bắt đầu nằm trước lời gọi SSH điều khiển. Vì vậy phép đo này **bao gồm cả chi phí SSH và phát lệnh**. Không diễn giải nó thành thời gian gián đoạn HTTP thuần túy hoặc RTO của sự cố mất điện.

Ngoài ngưỡng thời gian, phải đạt tất cả điều kiện:

- Trước bàn giao có ít nhất 10 giây phản hồi hợp lệ ổn định từ nút nguồn.
- Năm mẫu xác nhận phục hồi phải thuộc năm yêu cầu bắt đầu sau mốc phát lệnh.
- Sau xác nhận tiếp tục theo dõi 30 giây: không có mẫu HTTP sai, không trả lại định danh nút nguồn.
- Nhóm tài nguyên nằm trên đúng một nút; trạng thái thực tế của VIP và nginx phù hợp với lịch sử chuyển nhóm.
- Kịch bản standby bình thường không có lần fencing mới. Nếu fencing xuất hiện, phải dừng nghiệm thu ca bình thường và điều tra.
- Không còn lỗi chưa giải thích, tài nguyên unmanaged hoặc thao tác khôi phục dang dở.

Không đổi ngưỡng 15 giây sau khi nhìn thấy kết quả. Nếu đơn vị cần một mục tiêu khác, ghi và phê duyệt nó trước lượt đo đầu tiên.

## 3. Điều gì thực sự được kiểm chứng?

### 3.1. Ba tầng bằng chứng

| Tầng | Bằng chứng mẫu | Có thể kết luận | Chưa thể kết luận |
|---|---|---|---|
| Bộ điều phối | `pcs status --full` báo tài nguyên Started trên ha-b | Cụm ghi nhận vị trí tài nguyên | Máy khách nhận đúng nội dung HTTP |
| Hệ điều hành | VIP có trên ha-b, nginx active, cổng 8080 lắng nghe | Các thành phần cục bộ đã chạy | Tuyến mạng từ khách, nội dung, dependency ứng dụng đều tốt |
| Máy khách | HTTP 200, JSON đúng dịch vụ, đúng phiên bản, đúng nút | Endpoint thử nghiệm dùng được từ vị trí probe | Giao dịch nghiệp vụ thật, phiên đăng nhập, dữ liệu ghi đều phục hồi |

`ocf:pacemaker:Dummy` hữu ích để học cách scheduler đặt tài nguyên. Tuy nhiên Dummy không phục vụ HTTP. Đo thời gian Dummy đổi nút chỉ là **thời gian chuyển tài nguyên giả**. Tương tự, VIP trả lời ping không chứng minh nginx đã phục vụ đúng endpoint.

Trong bài này, `systemd:nginx` quản lý vòng đời dịch vụ; monitor đó không thay thế kiểm tra nội dung HTTP. Máy probe đảm nhiệm kiểm tra ở tầng người dùng. Canonical có ví dụ cho cả `IPaddr2` và tài nguyên `systemd:<tên-unit>`. [Canonical: Pacemaker resource agents](https://ubuntu.com/server/docs/explanation/high-availability/pacemaker-resource-agents/)

### 3.2. Bàn giao có kế hoạch không phải lỗi nút

Trong ca chính, nút nguồn còn hoạt động và nhận lệnh standby. Cụm có thể dừng dịch vụ một cách hợp tác rồi khởi động nó ở nút khác.

Nếu nút mất liên lạc, việc không thấy nó không có nghĩa nó đã ngừng phục vụ. Fencing tạo cơ sở để cô lập nút không đáng tin trước khi khôi phục an toàn ở nơi khác. Một VIP xuất hiện đồng thời trên hai máy cũng là xung đột dù ứng dụng không ghi dữ liệu. [ClusterLabs: Fencing](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/fencing.html)

Vì thế, kết quả tốt của ca standby không chứng nhận rằng ca mất nút, mất mạng hoặc lỗi fencing cũng đạt cùng mục tiêu.

## 4. Cổng an toàn trước khi bắt đầu

Lập một phiếu preflight. Mỗi dòng phải có người kiểm tra và bằng chứng, không chỉ đánh dấu bằng cảm giác.

| Kiểm tra | Điều kiện cho phép tiếp tục |
|---|---|
| Phạm vi | Chỉ các VM lab, không kết nối lưu trữ hay dịch vụ production |
| Quyền thao tác | Người thực hiện được phép thay đổi tài nguyên lab và standby nút nguồn |
| Kênh cứu hộ | Truy cập được console hypervisor của cả hai VM |
| Thành viên | Đúng hai nút mong đợi, không có nút lạ, tên khớp cấu hình |
| Quorum | Kết quả hiện tại đúng thiết kế đã duyệt; có hồ sơ cơ chế cụm hai nút |
| Fencing | Đã kiểm tra thật trước đó cho từng nút, đúng ánh xạ, có kết quả và thời điểm |
| Tài nguyên | Không có resource production; các ID của bài chưa được dùng |
| Quyền điều khiển nginx | Không có script, cron hay người khác tự start nginx ngoài Pacemaker |
| Mạng | VIP còn trống; probe đi được đến mạng dịch vụ; cổng 8080 chỉ mở trong lab |
| Quan sát | Đủ chỗ lưu log, thời gian UTC được đồng bộ, probe không reboot giữa lượt đo |
| Tải nền | Không nâng cấp APT/Snap, đổi kernel hay áp dụng Netplan trong lượt đo |

Không dùng các thay đổi như tắt STONITH, bỏ qua quorum hay gán giả trạng thái đã fence để vượt qua preflight. Trạng thái một resource fencing trong danh sách không tự chứng minh thiết bị thực sự cô lập đúng VM.

Các lệnh **chỉ đọc** cần thu trên một nút điều khiển:

```bash
hostnamectl
pcs --version
dpkg-query -W pcs pacemaker corosync resource-agents-base nginx
sudo pcs status --full
sudo pcs quorum status
sudo pcs property config --all
sudo pcs resource config
sudo pcs constraint config --full
sudo pcs stonith config
sudo pcs stonith history
ip -br address
timedatectl status
```

Ghi phiên bản thực tế, không giả định mọi máy Ubuntu 24.04 đã cập nhật giống nhau. Đọc trợ giúp cục bộ nếu cú pháp khác:

```bash
pcs node standby --help
pcs resource create --help
pcs stonith history --help
```

Cú pháp quản trị trong bài theo dòng `pcs` 0.11. Tài liệu upstream mô tả `pcs node standby`, `unstandby`, trạng thái và lịch sử fencing. [ClusterLabs: pcs 0.11 manual](https://github.com/ClusterLabs/pcs/blob/v0.11.7/pcs/pcs.8.in)

**Dừng ngay** nếu mất quorum ngoài dự kiến, fence đang lỗi/pending, có hai chủ sở hữu VIP, tài nguyên nguồn không dừng được, hoặc không xác định chắc chắn máy mình đang điều khiển.

## 5. Chuẩn bị endpoint thử nghiệm

Chỉ thực hiện phần này trên hai VM lab chưa được Pacemaker quản lý nginx. Nếu đang tiếp tục một lab đã có nhóm tài nguyên, kiểm tra và dùng lại cấu hình phù hợp; không chạy lại lệnh tạo một cách mù quáng.

### 5.1. Gói phần mềm và quyền sở hữu dịch vụ

Trên cả hai nút:

```bash
sudo apt update
sudo apt install nginx resource-agents-base
sudo systemctl disable --now nginx
sudo install -d -m 0755 /var/www/ha-lab
```

Gói nginx có thể tự khởi động khi được cài; vì vậy bước dừng trên chỉ dành cho giai đoạn chuẩn bị trước khi đưa nginx vào cụm. [Canonical: Install nginx](https://ubuntu.com/server/docs/how-to/web-services/install-nginx/)

Không mask unit: Pacemaker còn cần khởi động nó. Không enable nginx lúc boot sau này. ClusterLabs yêu cầu tránh để systemd tự khởi động dịch vụ đã giao cho Pacemaker. [ClusterLabs: Systemd resources](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html#systemd)

Trên probe cần Python 3 và SSH client. Không cài hoặc thay đổi gói giữa lượt đo.

### 5.2. Nội dung và cấu hình web

Trên **ha-a**, tạo nội dung:

```bash
echo '{"service":"ha-handover","generation":"lab-v1","node":"ha-a"}' | sudo tee /var/www/ha-lab/ready.json
sudo chmod 0644 /var/www/ha-lab/ready.json
```

Trên **ha-b**, dùng cùng lệnh nhưng trường `node` là `ha-b`. Hai máy không dùng chung một file có định danh nút cố định.

Trên cả hai máy, tạo `/etc/nginx/conf.d/ha-lab.conf` với nội dung:

```nginx
server {
    listen 8080;
    server_name _;
    root /var/www/ha-lab;

    location = /ready.json {
        default_type application/json;
        add_header Cache-Control "no-store" always;
        try_files $uri =404;
    }

    location / {
        return 404;
    }
}
```

Sau đó:

```bash
sudo nginx -t
systemctl is-enabled nginx
systemctl is-active nginx
sudo ss -ltnp 'sport = :8080'
cat /var/www/ha-lab/ready.json
```

Kỳ vọng trước khi tạo resource: cấu hình hợp lệ, unit disabled và inactive, chưa có listener 8080. Hai lệnh `systemctl is-*` có thể trả exit code khác 0 khi trạng thái là disabled/inactive; đây là dữ kiện mong đợi ở giai đoạn này.

Cấu hình lắng nghe địa chỉ wildcard để nginx không phụ thuộc việc VIP đã xuất hiện trong kiểm tra cú pháp. Firewall vẫn phải giới hạn truy cập vào mạng lab. Không tắt toàn bộ firewall để chữa một lỗi cổng 8080.

## 6. Tạo nhóm tài nguyên có thứ tự

Trong giai đoạn chuẩn bị, trên một nút có quyền quản trị cụm:

```bash
sudo pcs resource describe ocf:heartbeat:IPaddr2
sudo pcs resource create vip-lab ocf:heartbeat:IPaddr2 ip=192.168.56.100 cidr_netmask=24 nic=enp1s0 op monitor interval=5s timeout=20s meta resource-stickiness=100 --disabled
sudo pcs resource create web-lab systemd:nginx op start timeout=30s op stop timeout=30s op monitor interval=5s timeout=10s meta resource-stickiness=100 --disabled
sudo pcs resource group add grp-ha-lab vip-lab web-lab
sudo pcs resource config
sudo pcs resource enable vip-lab web-lab --wait=60
sudo pcs status --full
```

Chạy từng lệnh và kiểm tra kết quả trước lệnh kế tiếp. Nếu agent, NIC hoặc unit không tồn tại, dừng và sửa điều kiện nền, không dùng `--force`.

Với thứ tự nhóm trên, mô hình mong đợi là:

```text
Khởi động: vip-lab -> web-lab
Dừng:      web-lab -> vip-lab
Vị trí:    hai thành viên cùng một nút
```

Group tạo quan hệ cùng vị trí và thứ tự; không tạo cơ chế sao chép dữ liệu hay chuyển nguyên trạng kết nối TCP. [ClusterLabs: Groups](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/collective.html#groups-a-syntactic-shortcut)

Nếu nhóm ban đầu chạy trên ha-b, hãy đổi vai nguồn/đích trong phiếu và các lệnh của lượt đo. Không thực hiện một lần chuyển không ghi nhận chỉ để tạo ra màn hình giống ví dụ.

Kiểm tra cả hai máy bằng SSH hoặc console:

```bash
ip -4 address show dev enp1s0
systemctl is-active nginx
sudo ss -ltnp 'sport = :8080'
```

Trước lượt chính, đúng một nút có VIP và nginx phục vụ. Từ probe, một yêu cầu thủ công phải trả JSON đúng. Việc cấu hình stickiness không phải lời hứa luôn ở một nút: constraint, failcount và điều kiện sẵn có khác vẫn ảnh hưởng quyết định.

## 7. Thiết kế phép đo phía máy khách

### 7.1. Quy tắc một mẫu hợp lệ

Một mẫu chỉ được ghi `valid=true` nếu:

- Hoàn tất yêu cầu qua **VIP**, không gọi địa chỉ riêng của nút.
- HTTP status là 200.
- Body giải mã được thành JSON object.
- `service == "ha-handover"`.
- `generation == "lab-v1"`.
- `node` thuộc `ha-a` hoặc `ha-b`.

Để xác nhận bàn giao hoàn thành, còn phải có `node` là nút đích trong năm mẫu liên tiếp. HTTP 200 với trang mặc định nginx hoặc JSON sai phiên bản vẫn là mẫu lỗi.

Mỗi mẫu mở kết nối TCP mới. Phép đo kiểm tra khả năng khách **kết nối lại và nhận kết quả đúng**, không kiểm tra giữ nguyên phiên, WebSocket hay tải file đang truyền.

### 7.2. Đồng hồ và độ phân giải

Dùng `time.monotonic_ns()` để tính khoảng thời gian. UTC chỉ phục vụ đối chiếu log. Mốc sự kiện và mẫu HTTP được ghi trên cùng probe, trong cùng một lần boot.

Chu kỳ mong muốn là 0,25 giây. Khi yêu cầu chờ timeout, khoảng cách giữa mẫu dài hơn; phải tính từ timestamp thật, không lấy số dòng lỗi nhân 0,25. Timeout socket của chương trình không phải cam kết thời gian tối đa cho toàn bộ một giao dịch HTTP.

Không khẳng định downtime bằng 0 khi không thấy mẫu lỗi. Chỉ nói: “Không quan sát thấy phản hồi lỗi với cách lấy mẫu này”.

### 7.3. Chương trình ghi mẫu

Lưu đoạn sau thành `probe.py` trên probe. Đây là mã đo chỉ đọc endpoint, **không có lệnh chuyển nút**:

```python
import datetime as dt
import http.client
import json
import time

VIP = "192.168.56.100"
PORT = 8080
PERIOD = 0.25
DURATION = 180.0
stop_at = time.monotonic() + DURATION
seq = 0

while time.monotonic() < stop_at:
    seq += 1
    t_start = time.monotonic_ns()
    utc = dt.datetime.now(dt.timezone.utc).isoformat()
    status = None
    node = None
    valid = False
    error = None
    conn = http.client.HTTPConnection(VIP, PORT, timeout=0.8)
    try:
        conn.request(
            "GET",
            "/ready.json?probe=" + str(seq),
            headers={"Connection": "close", "Cache-Control": "no-cache"},
        )
        response = conn.getresponse()
        status = response.status
        body = response.read(4097)
        if len(body) > 4096:
            raise ValueError("body_too_large")
        obj = json.loads(body)
        if not isinstance(obj, dict):
            raise ValueError("body_not_object")
        node = obj.get("node")
        valid = (
            status == 200
            and obj.get("service") == "ha-handover"
            and obj.get("generation") == "lab-v1"
            and node in ("ha-a", "ha-b")
        )
        if not valid:
            error = "unexpected_status_or_body"
    except Exception as exc:
        error = type(exc).__name__ + ":" + str(exc)
    finally:
        conn.close()
    t_end = time.monotonic_ns()
    print(json.dumps({
        "seq": seq,
        "utc_start": utc,
        "t_start_ns": t_start,
        "t_end_ns": t_end,
        "elapsed_ms": round((t_end - t_start) / 1_000_000, 3),
        "status": status,
        "valid": valid,
        "node": node,
        "error": error,
    }), flush=True)
    spent = (time.monotonic_ns() - t_start) / 1_000_000_000
    time.sleep(max(0.0, PERIOD - spent))
```

Chương trình không dùng HTTP proxy từ biến môi trường và không đi qua DNS. Đây là lựa chọn cô lập phép đo vào VIP của lab. Dịch vụ thật có DNS, TLS hay load balancer cần thêm lượt đo qua đường truy cập thật của khách.

## 8. Trình tự diễn tập có kiểm soát

### 8.1. Phân vai

- **Người điều khiển:** xác nhận phạm vi, phát đúng một lệnh standby, ghi kết quả lệnh.
- **Người quan sát:** theo dõi nhóm tài nguyên, trạng thái cục bộ và sự kiện fencing.
- **Người nghiệm thu:** đối chiếu mẫu HTTP và ký quyết định sau khi đủ bằng chứng.

Một người có thể kiêm vai trong lab nhưng phải giữ riêng hành động và nhận định.

### 8.2. Thu baseline

Trên probe, tạo thư mục mới cho mỗi lượt:

```bash
mkdir run-01
python3 probe.py > run-01/client.jsonl
```

Để lệnh trên chạy ở terminal thứ nhất. Từ terminal thứ hai cùng thư mục làm việc, kiểm tra các dòng mới trong file và đợi đủ ít nhất 10 giây ổn định từ nguồn. Không dùng dữ liệu của lượt trước để bù baseline.

Trước sự kiện, lưu:

- Snapshot `pcs status --full` và cấu hình nhóm/constraint.
- VIP, trạng thái nginx và listener 8080 trên cả hai nút.
- Lịch sử fencing trước ca.
- Thời điểm UTC bắt đầu thu log.
- Cơ chế quorum và bằng chứng fencing đã kiểm chứng từ preflight.

Có thể theo dõi liên tục từ console riêng:

```bash
sudo crm_mon --interval=1
```

Ảnh chụp mỗi giây không chứng minh không có chồng lấn giữa hai ảnh. Cần thêm lịch sử hành động stop/start và bằng chứng cục bộ của cả hai nút.

### 8.3. Đánh dấu rồi phát đúng một sự kiện

Ví dụ dưới đây giả định **nguồn ha-a, đích ha-b**. Đã kiểm tra SSH host key và quyền sudo phù hợp từ trước; không vô hiệu hóa host key checking, không cấp sudo không giới hạn chỉ để chạy bài.

Tại terminal thứ hai trên probe, chạy nguyên khối sau sau khi xác nhận baseline:

```bash
python3 - <<'PY' > run-01/event.json
import datetime as dt
import json
import time
print(json.dumps({
    "event": "dispatch_standby",
    "source": "ha-a",
    "target": "ha-b",
    "t0_ns": time.monotonic_ns(),
    "utc": dt.datetime.now(dt.timezone.utc).isoformat()
}))
PY
ssh ha-a 'sudo -n pcs node standby ha-a' > run-01/standby-command.txt 2>&1
rc=$?
echo "standby_command_exit_code=$rc" >> run-01/standby-command.txt
```

Mốc `t0_ns` nằm trước SSH. Không dùng lúc SSH trả về làm mốc bắt đầu. Lệnh không có `--wait`; vì vậy exit code 0 chỉ cho biết lệnh quản trị được chấp nhận, không phải endpoint đã phục hồi.

Standby loại nút nguồn khỏi nơi có thể đặt tài nguyên. Maintenance mode lại ngăn cụm tự start/stop tài nguyên bị ảnh hưởng, nên không phải cách thay thế cho thao tác này. [ClusterLabs: Administrative modes](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Administration/html/administrative.html)

Trong cụm dành riêng cho bài, ngoài nhóm thử nghiệm có thể còn tài nguyên fencing. Vì standby tác động đến nút chứ không chỉ một resource, phải biết toàn bộ ảnh hưởng từ preflight; không áp dụng nguyên lệnh vào cụm dùng chung.

### 8.4. Quan sát, không can thiệp chồng chéo

Kỳ vọng:

1. Nguồn vào standby nhưng vẫn còn liên lạc với cụm.
2. Nhóm được dừng trên nguồn.
3. Cụm khởi động nhóm trên đích theo thứ tự đã định.
4. Probe chuyển từ định danh nguồn sang đích; có thể quan sát một khoảng lỗi HTTP.
5. Không có fencing mới trong ca bàn giao hợp tác bình thường.

Không chạy thêm lệnh move, restart nginx hoặc xóa failcount khi chưa kết luận lượt đo. Can thiệp thêm làm kết quả không còn đại diện cho một sự kiện duy nhất.

Nếu có sự kiện fencing bất ngờ hoặc stop thất bại, giữ log, dừng ca nghiệm thu và làm theo mục xử lý bất thường. Không “sửa cho xanh” rồi gộp các mẫu sau sửa vào lượt ban đầu.

### 8.5. Chốt dữ liệu

Tiếp tục đo tối thiểu 30 giây sau khi đã có năm mẫu hợp lệ liên tiếp từ đích. Chương trình tự kết thúc sau khoảng 180 giây; có thể để nó hoàn tất để tránh thiếu cửa sổ quan sát.

Thu snapshot sau ca và log trên **cả hai nút**:

```bash
sudo pcs status --full
sudo pcs resource config
sudo pcs constraint config --full
sudo pcs stonith history
ip -4 address show dev enp1s0
systemctl is-active nginx
sudo ss -ltnp 'sport = :8080'
sudo journalctl -u pacemaker -u corosync --since 'THOI_DIEM_UTC_BAT_DAU' -o short-iso-precise
sudo journalctl -u nginx --since 'THOI_DIEM_UTC_BAT_DAU' -o short-iso-precise
```

Thay chuỗi thời điểm bằng giá trị thật, ví dụ một mốc ISO 8601 có múi giờ. Nếu cấu hình Pacemaker ghi chi tiết ra file riêng thay vì journal, thu thêm file log đúng cấu hình của lab. Không coi journal thiếu chi tiết là bằng chứng rằng không xảy ra sự kiện.

Giữ CIB và log nội bộ ở nơi chỉ người làm lab truy cập. Cấu hình fencing có thể chứa thông tin quản trị; che bí mật trước khi đính kèm báo cáo chia sẻ.

## 9. Tính thời gian và ra quyết định

### 9.1. Các mốc cần lấy

Đọc lần lượt các mẫu:

- `t0`: mốc trong `event.json`.
- `t_first_target`: kết thúc phản hồi hợp lệ đầu tiên từ đích, với yêu cầu bắt đầu sau `t0`.
- `t_confirm`: kết thúc phản hồi hợp lệ thứ năm liên tiếp từ đích.
- `T_lab = (t_confirm - t0) / 10^9`.

Một mẫu lỗi hoặc trả đúng dịch vụ nhưng từ nguồn sẽ đặt lại bộ đếm xác nhận về 0.

Báo cáo thêm số mẫu không hợp lệ và thời điểm của chúng. Không dùng số mẫu sai làm “số giây downtime”. Thời điểm lỗi thực có thể nằm giữa hai lần lấy mẫu và khoảng chờ timeout làm độ phân giải thay đổi.

### 9.2. Đoạn mã tổng hợp tối thiểu

Sau khi kết thúc ghi mẫu, lưu thành `summarize.py` trên probe:

```python
import json
from pathlib import Path

folder = Path("run-01")
event = json.loads((folder / "event.json").read_text())
rows = [
    json.loads(line)
    for line in (folder / "client.jsonl").read_text().splitlines()
    if line.strip()
]
t0 = event["t0_ns"]
target = event["target"]
after = [r for r in rows if r["t_start_ns"] >= t0]

streak = 0
first_target = None
confirmed = None
for r in after:
    if r["valid"] and r["node"] == target:
        if first_target is None:
            first_target = r["t_end_ns"]
        streak += 1
        if streak == 5:
            confirmed = r
            break
    else:
        streak = 0

if confirmed is None:
    print("CHUA_XAC_NHAN: khong du 5 mau lien tiep tu dich")
else:
    tc = confirmed["t_end_ns"]
    end_window = tc + 30_000_000_000
    follow = [
        r for r in rows
        if tc <= r["t_start_ns"] < end_window
    ]
    enough = any(r["t_end_ns"] >= end_window for r in rows)
    clean = bool(follow) and all(
        r["valid"] and r["node"] == target for r in follow
    )
    duration = (tc - t0) / 1_000_000_000
    bad = sum(not r["valid"] for r in after)
    print("first_target_seconds =", round((first_target - t0) / 1e9, 3))
    print("T_lab_seconds =", round(duration, 3))
    print("within_15_seconds =", duration <= 15.0)
    print("invalid_samples_after_event =", bad)
    print("enough_30s_followup =", enough)
    print("clean_target_followup =", clean)
    print("CAN_KIEM_TRA_THEM: baseline, lenh, ownership, quorum, fencing, log")
```

Chạy:

```bash
python3 summarize.py
```

Đây chỉ là trợ giúp tính số, không phải chương trình tự nghiệm thu. Nếu log rỗng, lỗi JSON, timestamp không thuộc cùng probe/lần boot, hoặc file bị cắt giữa dòng, phải kiểm tra nguồn dữ liệu trước khi dùng kết quả.

Kiểm tra riêng baseline: ít nhất 10 giây liên tiếp trước sự kiện đều hợp lệ và thuộc nguồn. Kiểm tra khoảng cách giữa các mẫu để phát hiện probe bị treo hoặc lịch lấy mẫu có lỗ hổng lớn. Có đủ 30 giây trên đồng hồ nhưng chỉ có vài mẫu cách xa nhau không phải một lượt quan sát tốt.

### 9.3. Công thức quyết định

```text
Đạt ca bàn giao có kế hoạch =
    baseline hợp lệ
    VÀ đúng sự kiện đã phát, không có can thiệp thêm
    VÀ T_lab <= 15,0 s
    VÀ có đủ 30 s quan sát tiếp theo, mọi mẫu đều hợp lệ từ đích
    VÀ ownership và lịch sử chuyển tài nguyên phù hợp
    VÀ không có fencing mới ngoài dự kiến
    VÀ không có lỗi an toàn chưa giải thích
```

Nếu `T_lab > 15`, ghi **không đạt mục tiêu thời gian** dù cuối cùng endpoint hoạt động. Nếu thời gian nhỏ nhưng hai nút cùng giữ VIP, ghi **không đạt an toàn**, không đổi thành đạt vì ứng dụng thử nghiệm không có dữ liệu thật.

Không xác nhận phục hồi trong cửa sổ đo nghĩa là “chưa xác nhận được”, không gán một con số suy đoán hoặc coi 180 giây là thời gian phục hồi.

## 10. Bằng chứng một chủ sở hữu và fencing

Báo cáo cần ghi **kỳ vọng** cạnh **quan sát thực tế**, thay vì chỉ chèn ảnh màn hình màu xanh:

| Hạng mục | Kỳ vọng ca standby | Quan sát phải điền |
|---|---|---|
| Trước ca | Nhóm trên nguồn; chỉ nguồn giữ VIP, nginx active | Nút, UTC, đường dẫn log |
| Stop nguồn | Có kết quả stop thành công cho nhóm trước khi phục vụ ở đích | Resource/action, kết quả, thứ tự sự kiện |
| Sau ca | Nhóm trên đích; nguồn standby, không còn VIP và nginx inactive | Snapshot của cả hai nút |
| HTTP | Đúng service/generation, node đổi sang đích | Sequence và timestamp mẫu xác nhận |
| Fencing | Không có yêu cầu/thành công fencing mới trong lượt này | So sánh history và log trước/sau |
| Quorum | Phù hợp thiết kế trong suốt ca | Kết quả quan sát và sự kiện liên quan |
| Can thiệp | Chỉ một standby; chưa failback trong cửa sổ đo | Nhật ký hành động |

Chỉ thấy body `node=ha-b` chưa loại trừ một nginx khác đang chạy trên ha-a. Chỉ thấy một VIP ở hai snapshot cũng chưa loại trừ xung đột ở giữa. Kết luận phải dựa trên tổng hợp lịch sử hành động cụm và kiểm tra trạng thái thật.

Nếu hai nguồn log có đồng hồ lệch đủ lớn để không sắp được thứ tự stop/start, ghi mức không chắc chắn và chưa nghiệm thu tính không chồng lấn. Không trừ trực tiếp timestamp monotonic của hai host.

### Tình huống lỗi nút: chỉ phân tích trên bàn trong bài này

Không ngắt mạng, kill Corosync hay tắt VM để “thử thêm” trong lượt standby. Một bài diễn tập lỗi nút riêng cần phê duyệt phạm vi và cơ chế fencing đã kiểm chứng.

Khi đọc bằng chứng của một ca lỗi nút, cần xác định:

- Nút nào mất liên lạc và lúc nào cụm nhận biết.
- Thiết bị nào thực hiện fencing, kết quả thành công hay thất bại.
- Nút cũ đã bị cô lập trước khi tài nguyên có nguy cơ xung đột được khởi động ở nút mới hay chưa.
- Client nhận lại phản hồi hợp lệ ở thời điểm nào.
- Mục tiêu RTO riêng của ca đó được định nghĩa từ mốc nào.

Không thay bằng chứng fencing bằng một lần ping thất bại. Nếu chưa có bằng chứng đủ tin cậy về cô lập nút, không cưỡng bức khởi động tài nguyên trên đích.

## 11. Tự đối chiếu bằng dữ liệu giả định

Phần này tách khỏi đề thực hành. Dùng để kiểm tra cách đọc số liệu, **không sao chép làm kết quả lab của bạn**.

### 11.1. Một lượt đáp ứng mục tiêu

Giả định các mốc sau đều quy đổi từ cùng đồng hồ monotonic của probe, lấy `t0 = 0`:

| Mốc | Thời điểm tương đối |
|---|---:|
| Phát standby | 0,00 s |
| Mẫu lỗi HTTP đầu tiên kết thúc | 1,10 s |
| Cluster ghi nhận nhóm Started trên ha-b | 3,90 s |
| Phản hồi hợp lệ thứ nhất từ ha-b | 4,20 s |
| Phản hồi hợp lệ thứ hai từ ha-b | 4,45 s |
| Phản hồi hợp lệ thứ ba từ ha-b | 4,70 s |
| Phản hồi hợp lệ thứ tư từ ha-b | 4,95 s |
| Phản hồi hợp lệ thứ năm từ ha-b | 5,20 s |

Kết quả tính:

```text
T_lab = 5,20 - 0,00 = 5,20 s
Phần còn lại so với mục tiêu = 15,00 - 5,20 = 9,80 s
```

Giả định có thêm bằng chứng: baseline 12 giây sạch; log stop nguồn hoàn tất trước start đích; chỉ đích giữ VIP sau ca; không fencing mới; 30 giây tiếp theo toàn bộ mẫu đều đúng từ ha-b.

Khi đó kết luận phù hợp là:

> Lượt bàn giao có kế hoạch đạt mục tiêu lab 15 giây, với T_lab quan sát 5,20 giây. Endpoint xác nhận phục hồi bằng năm phản hồi HTTP hợp lệ liên tiếp từ ha-b. Không quan sát fencing mới; bằng chứng cụm và hệ điều hành phù hợp với một chủ sở hữu.

Không viết “RTO mọi sự cố là 5,20 giây” hoặc “downtime là 5,20 giây”. Con số này còn bao gồm phát lệnh, thời gian nguồn tiếp tục phục vụ và cửa sổ xác nhận.

### 11.2. Một lượt không đáp ứng mục tiêu

Giả định resource đã Started trên đích ở giây 4,0 nhưng endpoint trả 404 đến giây 16,2. Phản hồi hợp lệ thứ năm chỉ kết thúc ở giây 17,2.

```text
T_lab = 17,2 s
Vượt mục tiêu = 17,2 - 15,0 = 2,2 s
```

Kết luận: dịch vụ cuối cùng dùng được nhưng ca không đạt mục tiêu. Thời gian resource Started ở giây 4,0 không được dùng để thay cho thời gian client nhận đúng nội dung. Kiểm tra nội dung trên đích, cấu hình vhost và đường dẫn file trước khi điều chỉnh timeout của cluster.

Một lượt là bằng chứng của lượt đó. Muốn báo cáo độ ổn định, thực hiện các lượt độc lập có reset điều kiện ban đầu và ghi riêng; không cộng các khoảng thời gian của các lượt thành RTO.

## 12. Chẩn đoán kết quả lệch kỳ vọng

| Hiện tượng | Hướng kiểm tra đầu tiên | Không nên làm |
|---|---|---|
| Nhóm còn ở nguồn | Lệnh standby có thành công, tên nút có đúng không | Phát lệnh lặp liên tục |
| Nhóm không chạy ở đâu | Quorum, constraint, target-role, trạng thái nguồn, lỗi agent | Bỏ quorum hoặc tắt fencing |
| VIP ở đích nhưng kết nối bị từ chối | nginx, listener 8080, group order, log start | Kết luận client đã hồi vì ping được |
| HTTP 404 hoặc JSON sai | File JSON và cấu hình nginx trên đích | Chỉ chấp nhận HTTP 200 bất kỳ |
| Cụm báo Started nhưng client timeout | Firewall, VLAN/bridge, ARP, route từ probe | Xóa toàn bộ firewall/ARP khi chưa lưu bằng chứng |
| Cả hai nginx cùng active | Boot enable, script ngoài cụm, lịch sử thao tác | Tiếp tục nghiệm thu thời gian |
| Có fencing mới khi standby | Stop thất bại, lỗi liên lạc, sự kiện khác | Gọi đó là hành vi bình thường mà không điều tra |
| T_lab dài nhưng ít mẫu lỗi | Chi phí điều khiển, thời gian nguồn vẫn phục vụ, cửa sổ xác nhận | Đồng nhất T_lab với downtime |
| Không đủ năm mẫu từ đích | Kiểm tra thời lượng thu, đúng node, sai nội dung, dịch vụ chập chờn | Tự điền thời điểm phục hồi |

Giữ bằng chứng trước mọi thao tác cleanup. Reset failcount có thể khiến scheduler thử lại tài nguyên; không phải thao tác chỉ để làm đẹp báo cáo.

Không giảm timeout start/stop một cách mù quáng để “đạt 15 giây”. Timeout là giới hạn cho một hành động, không phải mục tiêu chất lượng dịch vụ. Một hành động hợp lệ nhưng chậm cần được đo và tìm nguyên nhân.

## 13. Khôi phục trạng thái lab và bàn giao

Sau khi chốt cửa sổ đo, xác nhận dịch vụ ổn định trên đích rồi mới bỏ standby của nguồn:

```bash
sudo pcs node unstandby ha-a
sudo pcs status --full
```

Bỏ standby chỉ cho nút nguồn đủ điều kiện nhận tài nguyên trở lại; không đồng nghĩa phải chuyển dịch vụ về nguồn. Theo dõi xem group có tự chuyển do constraint hay không. Nếu muốn failback, ghi nó thành **một thay đổi riêng**, có baseline và log riêng, không gộp vào lượt vừa đo.

Nếu tiếp tục dùng lab, có thể giữ nhóm trên đích và bàn giao rõ ai đang phục vụ. Nếu được yêu cầu tháo riêng bài thử nghiệm:

```bash
sudo pcs resource disable grp-ha-lab --wait=60
sudo pcs status --full
```

Chỉ sau khi đã xác nhận hai thành viên thực sự dừng, VIP không còn và không có phụ thuộc ngoài bài mới xóa nhóm thử nghiệm:

```bash
sudo pcs resource delete grp-ha-lab
sudo pcs status --full
```

Không xóa cluster, quorum hoặc fencing nền. Không khôi phục mù một CIB cũ đè lên thay đổi của người khác. Các file nginx chỉ được dọn sau khi chắc chắn không còn resource hay bài lab nào dùng chúng.

### Mẫu biên bản bàn giao

```text
Run ID:
Người thực hiện / người nghiệm thu:
Ngày giờ và múi giờ:
Phiên bản Ubuntu / pcs / Pacemaker / Corosync:
Nguồn / đích / VIP / endpoint:
Mục tiêu: RTO_lab <= 15,0 s; năm mẫu từ đích; theo dõi thêm 30 s
Phạm vi: bàn giao có kế hoạch, không phải thử lỗi nút

Preflight và baseline:
- Quorum theo thiết kế:
- Fencing đã được kiểm chứng trước ca:
- Baseline ổn định ... s:
- Ownership trước ca:

Sự kiện:
- t0 trên probe:
- Lệnh đã phát và exit code:
- Có can thiệp ngoài kịch bản không:

Quan sát thực tế:
- Phản hồi đúng đầu tiên từ đích:
- Phản hồi đúng thứ năm liên tiếp:
- T_lab:
- Số mẫu không hợp lệ và khoảng lấy mẫu thực tế:
- Cửa sổ 30 s sau xác nhận:
- Stop nguồn / start đích:
- VIP và nginx trên từng nút:
- Fencing mới: không / có / chưa đủ bằng chứng
- Quorum trong ca:
- Giới hạn, lỗ hổng bằng chứng:

Đối chiếu:
- Mục tiêu thời gian: đạt / không đạt / chưa xác nhận
- An toàn một chủ sở hữu: phù hợp bằng chứng / không đạt / chưa xác nhận
- Kết luận chung và lý do:

Trạng thái bàn giao cuối:
- Nút đang phục vụ:
- Standby của từng nút:
- Constraint hoặc lỗi còn lại:
- Việc cần xử lý, người nhận, điều kiện hoàn tất:
- Vị trí lưu log đã che bí mật khi cần:
```

## 14. Câu hỏi tự kiểm tra

1. Vì sao Dummy đổi nút trong hai giây không chứng minh dịch vụ HTTP có RTO hai giây?
2. HTTP 200 nhưng body là trang mặc định có được tính hợp lệ không?
3. Vì sao t0 được ghi trên probe và không lấy lúc SSH trả về?
4. Năm phản hồi hợp lệ từ nguồn sau t0 có hoàn thành bàn giao không?
5. Vì sao ca standby không chứng nhận RTO khi mất mạng Corosync?
6. Nếu không có mẫu lỗi HTTP nào, có được nói downtime tuyệt đối bằng 0 không?
7. Tại sao không bật maintenance mode trước khi mong cluster tự chuyển dịch vụ?
8. Thời gian đạt ngưỡng nhưng có hai VIP đồng thời thì kết luận ra sao?

**Gợi ý đối chiếu:** Dummy không phải endpoint; phải kiểm tra status lẫn nội dung; mốc cùng máy đo tránh trừ đồng hồ khác host và bao gồm đúng phạm vi đã định; xác nhận cần đúng nút đích; lỗi nút cần xét phát hiện lỗi và fencing; lấy mẫu không quan sát được mọi thời điểm; maintenance ngăn tự điều phối phần tài nguyên bị ảnh hưởng; vi phạm một chủ sở hữu làm ca không đạt dù số đo ngắn.

## 15. Điểm cần nhớ

Một cuộc bàn giao HA hoàn tất khi **dịch vụ đúng đã dùng được qua đường truy cập của khách**, bằng chứng cho thấy cụm chuyển tài nguyên an toàn và trạng thái cuối đủ rõ để người khác tiếp quản.

Trong bài này, T_lab là số đo có phạm vi hẹp, được định nghĩa trước và kiểm chứng bằng endpoint HTTP thật nhưng vô hại. Nó không thay thế thử phục hồi ứng dụng có dữ liệu, kiểm tra phiên kết nối, kiểm chứng fencing khi mất nút hoặc một cam kết RTO cho toàn bộ hệ thống.
