# Điều chỉnh cấu hình dịch vụ và sysctl dựa trên số liệu

## Mục tiêu và phạm vi

Tinh chỉnh hiệu năng không phải là tìm một bộ giá trị “tối ưu cho Linux”. Công việc đúng là xác định giới hạn đang cản một tải cụ thể, thay đổi nhỏ nhất có thể kiểm chứng, rồi chứng minh trải nghiệm của người dùng tốt hơn mà không làm hỏng dịch vụ khác.

Sau bài này, bạn có thể:

- Phân biệt cấu hình ứng dụng, giới hạn của dịch vụ systemd và tham số kernel.
- Lập đường cơ sở, giả thuyết, tiêu chí chấp nhận và phương án quay lui.
- Thử một khóa sysctl lúc chạy trước khi lưu cấu hình qua khởi động lại.
- Thực hiện một ca điều chỉnh hàng đợi kết nối NGINX trên Ubuntu và giải thích vì sao chỉ tăng một lớp có thể không hiệu quả.

Môi trường minh họa là Ubuntu Server 24.04 LTS dùng systemd, NGINX cài bằng APT, chạy trực tiếp trên máy ảo, không nằm trong container. Những con số trong ca thực hành là **dữ liệu giả định để học cách quyết định**, không phải kết quả benchmark của Ubuntu và không phải cấu hình khuyến nghị cho mọi máy.

Chỉ chạy thử tải trên hệ thống bạn quản lý và được phép kiểm thử. Làm ở staging trước; trên production cần cửa sổ thay đổi, cách giảm tải và đường truy cập quản trị dự phòng.

## 1. Chọn đúng lớp trước khi chọn giá trị

Một yêu cầu có thể đi qua nhiều giới hạn:

```text
Máy khách
   → TCP của kernel
   → socket lắng nghe của dịch vụ
   → worker / hàng đợi ứng dụng
   → cơ sở dữ liệu hoặc dịch vụ phía sau

systemd/cgroup có thể giới hạn tài nguyên của cả nhóm tiến trình
```

| Lớp | Ví dụ | Bằng chứng cần tìm trước khi sửa |
| --- | --- | --- |
| Ứng dụng | Số worker, pool kết nối, backlog, cache, timeout | Worker bận, hàng đợi tăng, log chỉ rõ giới hạn |
| Dịch vụ | CPU quota, giới hạn bộ nhớ, số tiến trình, file descriptor | Cgroup bị chặn CPU, sự kiện bộ nhớ hoặc lỗi mở file |
| Kernel | Trần backlog socket, chính sách bộ nhớ, giới hạn mạng | Bộ đếm kernel và trạng thái tài nguyên phù hợp với triệu chứng |
| Hạ tầng/phụ thuộc | CPU vật lý, lưu trữ, mạng, cơ sở dữ liệu | Giới hạn không nằm trong tiến trình đang quan sát |

Không tăng worker khi cơ sở dữ liệu đã hết khả năng nhận việc. Không tăng timeout chỉ để yêu cầu nằm chờ lâu hơn. Không tăng giới hạn toàn máy nếu chỉ một dịch vụ bị cấu hình sai.

### Đọc giới hạn hiệu lực của dịch vụ

Ví dụ với NGINX:

```bash
systemctl cat nginx.service
systemctl show nginx.service -p ControlGroup -p CPUQuotaPerSecUSec -p MemoryHigh -p MemoryMax -p TasksMax -p LimitNOFILE
systemctl status nginx.service --no-pager
```

Cần phân biệt:

- `CPUQuota=100%` là mức thời gian CPU tương đương **một CPU**, không phải toàn bộ máy nhiều CPU.
- `CPUWeight=` là trọng số tương đối khi tranh chấp, không phải phần trăm được bảo đảm.
- `MemoryHigh=` gây áp lực thu hồi/chậm lại; `MemoryMax=` là giới hạn cứng có thể dẫn đến OOM trong cgroup.
- Giới hạn từ slice cha vẫn có thể ràng buộc dịch vụ con.

Xem định nghĩa trong [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html). Đối chiếu thêm `man systemd.resource-control` trên máy vì tài liệu online có thể mô tả phiên bản mới hơn.

Nếu phải sửa unit, dùng drop-in qua `systemctl edit`, không chỉnh file do gói cung cấp dưới `/usr/lib` hoặc `/lib`. Phân biệt `daemon-reload` để systemd đọc lại unit với `reload` để ứng dụng đọc lại cấu hình; chúng không thay thế cho nhau. Kiểm tra lại thuộc tính hiệu lực sau thay đổi. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

## 2. Viết một thử nghiệm có thể bác bỏ

Trước khi sửa, điền một phiếu ngắn:

| Mục | Câu hỏi phải trả lời |
| --- | --- |
| Triệu chứng | Người dùng gặp lỗi gì, trong khoảng nào, với tải nào? |
| Đường cơ sở | p95/p99, lỗi, thông lượng thành công và tài nguyên hiện tại là bao nhiêu? |
| Giả thuyết | Giới hạn nào đang gây chờ hoặc từ chối công việc? |
| Thay đổi | Một giá trị nào sẽ được thay; vì sao chọn mức đó? |
| Dự đoán | Bộ đếm nào phải giảm, hàng đợi nào phải đổi? |
| Rào chắn | Điều kiện nào buộc dừng hoặc quay lui? |
| Quay lui | Giá trị cũ và file cũ nằm ở đâu, ai có thể khôi phục? |

Ví dụ giả thuyết tốt:

> Trong đợt tăng kết nối ngắn, hàng đợi accept đầy trong khi worker còn khả năng xử lý sau đợt tăng. Nâng giới hạn hàng đợi hiệu lực có thể giảm lỗi kết nối, nhưng chỉ chấp nhận nếu p99 vẫn trong mục tiêu.

Đây chưa phải kết luận. Cần chứng minh bằng dữ liệu, không chỉ thấy CPU trung bình thấp.

### Giữ điều kiện đo tương đương

- Cùng máy, phiên bản ứng dụng, dữ liệu, endpoint, kích thước phản hồi và chế độ keep-alive.
- Cùng phân bố tải, không chỉ cùng RPS trung bình.
- Tách giai đoạn làm nóng khỏi giai đoạn đo.
- Đo từ máy khách và máy chủ; xác nhận máy phát tải không tự nghẽn.
- Lặp lại mỗi phương án; không chọn lần chạy đẹp nhất.
- Không nâng cấp kernel, đổi pool và sửa sysctl trong cùng một lượt.

p99 là phân vị trễ, không phải giá trị trung bình. Nếu công cụ chỉ tính trễ của yêu cầu thành công, phải báo tỷ lệ lỗi riêng; bỏ các timeout khỏi biểu đồ có thể làm một hệ thống đang lỗi trông rất nhanh.

Một thay đổi không đạt tiêu chí vẫn hữu ích nếu nó bác bỏ được giả thuyết và được quay lui sạch sẽ.

## 3. Hiểu sysctl: giá trị đang chạy khác với cấu hình trên đĩa

`sysctl` đọc/ghi các tham số kernel dưới `/proc/sys`. Ví dụ:

```bash
# Chỉ đọc
sysctl net.core.somaxconn
cat /proc/sys/net/core/somaxconn

# Ghi lúc chạy; chỉ dùng khi đã có kế hoạch thử và quay lui
sudo sysctl -w net.core.somaxconn=1024
```

`-w` không tự tạo cấu hình bền vững. `sysctl -p /đường/dẫn/file.conf` nạp các giá trị từ file được chỉ định; khác với `sysctl --system`, vốn nạp nhiều nguồn cấu hình. Không dùng thao tác nạp toàn hệ thống chỉ để thử một khóa. [Hướng dẫn sysctl của procps-ng](https://github.com/procps-ng/procps/blob/master/man/sysctl.8)

Giá trị đọc thành công chỉ chứng minh kernel đã nhận khóa. Nó chưa chứng minh dịch vụ đã dùng giới hạn mới hay hiệu năng tốt hơn. Một số cấu hình được đọc khi tạo tài nguyên hoặc gọi lại thao tác liên quan; luôn kiểm tra đối tượng hiệu lực, chẳng hạn socket đang lắng nghe.

### Lưu bền vững sau khi thử đạt

Dùng một file có mục đích rõ trong `/etc/sysctl.d/`, ghi lý do và mã thay đổi. Với systemd-sysctl:

- File phải có đuôi `.conf`.
- Cùng tên file thì bản trong `/etc` ưu tiên hơn bản của nhà cung cấp.
- Các tên file được sắp theo thứ tự từ điển; khóa trùng trong file tên đứng sau có thể ghi đè khóa trước.

Vì vậy không thể chỉ nhìn tiền tố `80-` rồi cho rằng nó chắc chắn thắng. [Quy tắc sysctl.d](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html)

Đọc nguồn cấu hình trước khi ghi:

```bash
sudo grep -RnsE '^[[:space:]]*net[./]core[./]somaxconn[[:space:]]*=' /etc/sysctl.conf /etc/sysctl.d /run/sysctl.d /usr/local/lib/sysctl.d /usr/lib/sysctl.d
```

Thư mục không có có thể khiến `grep` báo lỗi; không diễn giải lỗi đọc thành “không có cấu hình”. Kiểm tra cả đường nạp thực tế của bản Ubuntu và công cụ quản lý cấu hình đang dùng. Nếu Ansible, cloud-init hoặc hệ thống khác sở hữu khóa, sửa nguồn được quản lý thay vì tạo cấu hình cạnh tranh.

Trong container, sysctl có thể thuộc namespace và bị cấm ghi; cấu hình trên host không nhất thiết là cấu hình ứng dụng nhìn thấy. Ca dưới đây không áp dụng trực tiếp cho mô hình đó.

## 4. Ca thực hành: hàng đợi kết nối bị giới hạn ở hai lớp

### 4.1. Đề bài và số liệu ban đầu

Một máy staging chạy NGINX phục vụ endpoint tĩnh `/healthz` trên IPv4, cổng 8080. Không có proxy upstream, không dùng `reuseport` và không có dịch vụ TCP tải lớn khác trong cùng network namespace.

Dữ kiện:

- Ubuntu Server 24.04 LTS, 4 vCPU, RAM 8 GiB.
- Cấu hình đang dùng chứa `listen 8080 backlog=511;`.
- `sysctl -n net.core.somaxconn` trả về `128`, do một cấu hình cũ còn tồn tại. **Không coi 128 là mặc định của Ubuntu 24.04.**
- Mỗi lần đo phát 12.000 lượt kết nối mới trong 60 giây; mỗi kết nối gửi một yêu cầu GET. Trong đó có 6 đợt dồn 600 kết nối, phần còn lại gồm 8.400 kết nối phân bố đều. Giữ nguyên lịch phát giữa các lần thử.
- Trước mỗi phương án A/B/C, ngừng phát tải, kiểm tra cú pháp rồi restart NGINX trong lab để tạo lại socket; kiểm tra health, làm nóng 30 giây, sau đó mới chụp bộ đếm và đo. Máy phát tải riêng còn dư tài nguyên.
- CPU toàn máy trung bình 45%, RAM khả dụng trên 3 GiB, không thấy lỗi hết file descriptor hay OOM.
- Mục tiêu: lỗi phía khách dưới 0,1%, p99 của yêu cầu thành công dưới 300 ms và không gây sự cố dịch vụ.

Số liệu một lần đo đường cơ sở:

| Chỉ số | Trước thử | Sau 60 giây | Chênh lệch |
| --- | ---: | ---: | ---: |
| TcpExtListenOverflows | 18.800 | 19.200 | 400 |
| TcpExtListenDrops | 19.650 | 20.062 | 412 |
| Lượt lỗi phía khách | 0 | 288 | 288 |
| p99 yêu cầu thành công | Không áp dụng | 1.280 ms | Không áp dụng |

Tỷ lệ lỗi là `288 / 12.000 × 100 = 2,4%`. Tốc độ tăng bộ đếm overflow là `400 / 60 ≈ 6,67 sự kiện/giây`. **Không** lấy 400 làm số kết nối thất bại: bộ đếm có thể phản ánh nhiều sự kiện cho cùng một lượt kết nối, gồm các lần thử lại.

### 4.2. Tại sao phải nhìn cả hai lớp?

NGINX truyền giá trị `backlog=` vào lời gọi `listen()`. Đây không phải số kết nối đang xử lý tối đa của worker. [Chỉ thị listen của NGINX](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)

Trên Linux, backlog liên quan đến hàng đợi kết nối đã hoàn tất bắt tay đang chờ ứng dụng nhận bằng `accept()`; nếu yêu cầu backlog lớn hơn `net.core.somaxconn`, kernel giới hạn nó theo trần này. Có thể dùng mô hình sau để lập giả thuyết cho socket TCP trong ca đơn giản:

```text
backlog hiệu lực xấp xỉ = min(backlog ứng dụng yêu cầu, somaxconn)

Ban đầu: min(511, 128) = 128
Chỉ sửa ứng dụng: min(1024, 128) = 128
Sửa tiếp trần kernel: min(1024, 1024) = 1024
```

Đây là mô hình giới hạn, không phải lời hứa hàng đợi luôn chứa chính xác từng đó kết nối. Cần đọc lại socket thực tế. [Linux listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html)

`net.ipv4.tcp_max_syn_backlog` điều khiển một hàng đợi khác, liên quan yêu cầu chưa hoàn tất bắt tay. Không tăng khóa đó chỉ vì accept queue đầy; cũng không bật `tcp_abort_on_overflow` để che triệu chứng. [Tài liệu IP sysctl của kernel](https://docs.kernel.org/networking/ip-sysctl.html)

### 4.3. Thu thập chứng cứ trước mỗi lần thử

Ghi phiên bản và trạng thái, không suy ra từ tên bản phân phối:

```bash
uname -r
systemd --version
nginx -v
sysctl net.core.somaxconn
sudo ss -lntp 'sport = :8080'
sudo journalctl -u nginx.service --since '-10 minutes' --no-pager
```

Với socket TCP ở trạng thái LISTEN, chú ý `Recv-Q` là số kết nối đang chờ nhận và `Send-Q` thể hiện giới hạn backlog đang được báo. Không dùng cách đọc này cho socket ESTABLISHED vì ý nghĩa cột hàng đợi khác. Có thể quan sát ngắn bằng `watch -n 0.5 "ss -lnt 'sport = :8080'"`, rồi dừng bằng Ctrl+C. Lấy mẫu chậm có thể bỏ lỡ một đợt đầy rất ngắn. [Hướng dẫn ss](https://man7.org/linux/man-pages/man8/ss.8.html)

Chụp bộ đếm ở đầu và cuối cửa sổ đo:

```bash
nstat -asz TcpExtListenOverflows TcpExtListenDrops
```

Ở đây `-a` bỏ qua lịch sử, `-s` không cập nhật lịch sử của công cụ và `-z` vẫn hiển thị số 0. Lấy hiệu số cột giá trị giữa hai ảnh chụp; không dùng cột tốc độ của công cụ thay cho phép tính của cửa sổ thử. [Mã nguồn tùy chọn nstat của iproute2](https://github.com/iproute2/iproute2/blob/main/misc/nstat.c)

Overflow là tín hiệu hàng đợi accept đầy; ListenDrops có phạm vi nguyên nhân rộng hơn. Các bộ đếm không gắn riêng cổng 8080. Vì vậy phải kết hợp độ tăng bộ đếm, hàng đợi socket và trễ/lỗi phía khách; trên máy có nhiều dịch vụ cần tách nguồn gây tăng. [Giải thích bộ đếm của kernel](https://docs.kernel.org/networking/snmp_counter.html#tcp-extended-counters)

### 4.4. Lưu trạng thái quay lui

Các lệnh sau dành cho **máy lab đã có đúng dịch vụ mô tả**, không phải bộ lệnh triển khai mù lên production. Các bước có restart sẽ gián đoạn phục vụ, nên chỉ thực hiện sau khi dừng thử tải trong cửa sổ lab đã cho phép. Ví dụ giả định file site thực là `/etc/nginx/sites-available/perf-demo`; nếu máy dùng đường dẫn khác, xác định và thay đúng đường dẫn trước khi thao tác.

Trong cùng một phiên Bash:

```bash
umask 077
RUN_DIR=$(mktemp -d "$HOME/perf-backlog.XXXXXX")
sysctl -n net.core.somaxconn > "$RUN_DIR/somaxconn.before"
sudo cp -a /etc/nginx/sites-available/perf-demo "$RUN_DIR/perf-demo.before"
sudo nginx -T > "$RUN_DIR/nginx.before.txt" 2>&1
printf 'Thu muc ghi nhan: %s\n' "$RUN_DIR"
```

`nginx -T` hiển thị cấu hình được nạp, có thể chứa thông tin nhạy cảm; không đưa nguyên đầu ra lên diễn đàn. Biến `RUN_DIR` không tồn tại khi mở shell mới, nên ghi nhớ đường dẫn được in ra. Kiểm tra các lệnh sao lưu đã thành công rồi mới sửa.

NGINX có `-t` để kiểm tra cấu hình và `-T` để kiểm tra kèm in cấu hình. [Tham số dòng lệnh NGINX](https://nginx.org/en/docs/switches.html)

### 4.5. Thử B: chỉ sửa cấu hình ứng dụng

Trong file site đang hoạt động, đổi đúng dòng:

```nginx
listen 8080 backlog=1024;
```

Không thêm một server mới trùng cổng, không sửa toàn bộ các chỉ thị `listen` bằng thay thế chuỗi. Giữ nguyên endpoint, worker, logging và những tùy chọn socket khác.

```bash
sudoedit /etc/nginx/sites-available/perf-demo
sudo nginx -t && sudo systemctl restart nginx.service
sudo systemctl is-active nginx.service
sudo ss -lntp 'sport = :8080'
sudo journalctl -u nginx.service --since '-2 minutes' --no-pager
```

Chỉ tiếp tục nếu kiểm tra cú pháp, restart và kiểm tra health thành công. Trong vận hành thường ngày, reload NGINX chuyển worker theo cách graceful; restart là thao tác khác, có gián đoạn. Bài lab dùng cùng quy trình tạo lại socket và làm nóng cho A/B/C, không đưa thời gian restart vào cửa sổ đo. [Cơ chế đổi cấu hình NGINX](https://nginx.org/en/docs/control.html)

Với `somaxconn=128`, giới hạn socket vẫn khoảng 128. Phát lại cùng tải, chụp lại bộ đếm và số liệu phía khách. Kỳ vọng hợp lý là **chưa cải thiện rõ**, không phải giá trị 1024 trên file đã chứng minh thành công.

### 4.6. Thử C: thay đúng một khóa kernel lúc chạy

Giữ cấu hình B, sau đó:

```bash
sudo sysctl -w net.core.somaxconn=1024
sysctl net.core.somaxconn

# Chỉ trong cửa sổ lab: tạo lại socket theo cấu hình không đổi
sudo nginx -t && sudo systemctl restart nginx.service
sudo ss -lntp 'sport = :8080'
```

Việc đọc được sysctl mới không thay thế bước kiểm tra socket. NGINX có nhánh tái sử dụng socket khi đọc lại cấu hình; mã nguồn đánh dấu gọi lại listen khi giá trị backlog cấu hình thay đổi. Từ đó, không nên suy ra rằng chỉ tăng sysctl rồi reload với cùng backlog sẽ cập nhật socket. Lab này chủ động restart đã lên kế hoạch, rồi kiểm tra socket và làm nóng lại. Nếu backlog vẫn cũ, dừng đo và kiểm tra địa chỉ/cổng, unit và log. [Mã nguồn xử lý listening socket của NGINX](https://github.com/nginx/nginx/blob/master/src/core/ngx_cycle.c)

Chọn 1024 trong ca này để thử khả năng hấp thụ các đợt dồn 600 kết nối, không vì 1024 là con số tốt nhất. Hàng đợi lớn hơn không tăng công suất xử lý bền vững. Nếu tốc độ đến liên tục cao hơn tốc độ xử lý, nó chỉ kéo dài thời gian chờ.

### 4.7. Đối chiếu kết quả và quyết định

Bảng dưới là **một bộ số liệu minh họa**, mỗi hàng là một cửa sổ 60 giây, 12.000 lượt kết nối:

| Phương án | backlog ứng dụng | somaxconn | Backlog socket quan sát | Δ overflow | Δ drops | Lượt lỗi phía khách | p99 thành công |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A: ban đầu | 511 | 128 | 128 | 400 | 412 | 288 | 1.280 ms |
| B: chỉ tăng ứng dụng | 1024 | 128 | 128 | 402 | 414 | 282 | 1.240 ms |
| C: tăng tiếp trần kernel | 1024 | 1024 | 1024 | 0 | 0 | 4 | 180 ms |

Tự tính trước khi đọc kết luận:

1. B có chứng minh chỉ cần tăng backlog trong NGINX không?
2. Tỷ lệ lỗi của C có đạt mục tiêu không?
3. Vì sao chưa được lưu vĩnh viễn chỉ sau một lần chạy?

**Tự đối chiếu:**

- B không cho cải thiện rõ: giới hạn hiệu lực vẫn ở kernel. Chênh lệch nhỏ giữa A và B có thể là nhiễu.
- C có tỷ lệ lỗi `4 / 12.000 × 100 ≈ 0,033%`, thấp hơn 0,1%; p99 180 ms thấp hơn 300 ms.
- Các dữ kiện này ủng hộ giả thuyết nghẽn hàng đợi trong ca đã kiểm soát, nhưng chưa chứng minh nguyên nhân của 4 lỗi còn lại.
- Cần lặp A và C, xác nhận khả năng quay lại hiện tượng cũ khi phục hồi A, đồng thời kiểm tra tài nguyên và log. Nếu kết quả không ổn định, chưa chấp nhận thay đổi.
- Nếu CPU tăng đến bão hòa, p99 vượt mục tiêu hoặc lỗi dịch vụ khác xuất hiện, phải giảm tải/quay lui dù overflow đã giảm.

Không so hàng “0 overflow” với một lần không phát đủ tải. Phải lưu số lượt thử thực tế, số thành công và lỗi, không chỉ tốc độ được cấu hình ở máy phát.

## 5. Chấp nhận, lưu bền vững và quay lui

### Lưu sau khi thử đạt

Sau khi các lần thử lặp lại đạt rào chắn, xử lý nguồn cấu hình cũ gây `128` theo quy trình quản lý của máy. Ví dụ dưới giả định bạn đã xác nhận file đích chưa tồn tại, không có công cụ khác ghi đè khóa này và đã giải quyết nguồn trùng.

Tạo `/etc/sysctl.d/80-perf-backlog.conf` bằng trình soạn thảo:

```ini
# PERF-001: staging NGINX 8080, accept queue tran khi tai don.
# Chi giu sau khi test cung tai dat loi <0.1%, p99 <300ms.
# Gia tri runtime truoc thay doi: 128; phai kiem tra lai tren may khac.
net.core.somaxconn = 1024
```

Sau đó nạp **đúng file**, đọc lại và kiểm tra dịch vụ:

```bash
sudo sysctl -p /etc/sysctl.d/80-perf-backlog.conf
sysctl net.core.somaxconn
sudo ss -lntp 'sport = :8080'
```

Trong cửa sổ bảo trì, kiểm tra lại sau reboot: giá trị sysctl, cấu hình NGINX, backlog socket và một phép thử nhẹ. Không reboot máy đang phục vụ chỉ để hoàn thành bài tập.

Lưu kèm hồ sơ: phần cứng, kernel, phiên bản dịch vụ, điều kiện tải, các lần đo, lý do chọn giá trị, đường quay lui và chủ sở hữu. Thử lại sau thay đổi lớn như nâng LTS hoặc đổi mô hình triển khai; không mang file “tuning” cũ sang hệ thống mới mà không đo.

### Quay lui đúng cả runtime và file

Đối với ca lab, nếu chưa đụng nguồn cấu hình khác, dùng bản sao đã lưu:

```bash
# RUN_DIR phải trỏ đúng thư mục đã ghi nhận ở bước sao lưu.
cat "$RUN_DIR/somaxconn.before"
sudo sysctl -w net.core.somaxconn="$(cat "$RUN_DIR/somaxconn.before")"
sudo cp -a "$RUN_DIR/perf-demo.before" /etc/nginx/sites-available/perf-demo
sudo nginx -t && sudo systemctl restart nginx.service
sysctl net.core.somaxconn
sudo ss -lntp 'sport = :8080'
sudo systemctl is-active nginx.service
```

Nếu đã tạo file bền vững, gỡ đúng file **do thay đổi này tạo** hoặc khôi phục bản cũ nếu đó là file được sửa; đồng thời hoàn tác thay đổi trong nguồn quản lý cấu hình. **Xóa file không tự đưa giá trị kernel đang chạy về giá trị trước đó.** Ngược lại, chỉ ghi runtime về 128 mà giữ file 1024 sẽ làm thay đổi xuất hiện lại sau khởi động.

Quay lui cũng cần kiểm tra log và một yêu cầu thật tới endpoint. Nếu lỗi ứng dụng hoặc mất khả năng quản trị xuất hiện, dừng thử tải trước; không tiếp tục tăng giới hạn để tìm cách “cứu” phép đo.

## 6. Những cách tinh chỉnh dễ gây hiểu sai

| Cách làm | Vì sao không đủ hoặc nguy hiểm |
| --- | --- |
| Sao chép hàng chục khóa sysctl từ một blog | Không biết khóa nào có tác dụng, phiên bản nào hỗ trợ, tác dụng phụ gì |
| Thấy CPU thấp rồi tăng mọi hàng đợi | CPU trung bình có thể che bão hòa một lõi hoặc các khoảng dừng ngắn |
| Tăng `fs.file-max` khi tiến trình chạm giới hạn riêng | Có thể sai lớp giới hạn; phải kiểm tra giới hạn tiến trình/dịch vụ |
| Hạ `vm.swappiness` để “tắt swap” | Không thay thế chẩn đoán áp lực bộ nhớ hay sửa rò rỉ |
| Tăng timeout để xóa lỗi timeout khỏi báo cáo | Có thể chỉ đổi lỗi nhanh thành chờ lâu |
| Tắt cơ chế bảo vệ để tăng thông lượng | Đổi tính an toàn/đúng đắn mà chưa lượng hóa lợi ích |
| Lưu file trước, đo sau | Một thử nghiệm chưa đạt có thể sống qua reboot |
| Chỉ báo RPS cao hơn | Có thể đạt bằng cách trả lỗi nhanh hơn hoặc làm trễ đuôi xấu đi |

Quy tắc thực hành: **có số liệu mới chọn tham số; có dự đoán mới thử; có hiệu quả lặp lại mới lưu; có cách quay lui mới triển khai**.

## 7. Kiểm tra khả năng vận dụng

Trước khi gọi một lần tinh chỉnh là hoàn thành, bạn phải trả lời được:

- Dấu hiệu nào phân biệt nghẽn ứng dụng với trần kernel?
- Giá trị trên file, runtime và đối tượng hiệu lực có khớp nhau không?
- Kết quả có đạt cả lỗi, trễ và thông lượng thành công không?
- Bạn có dùng chênh lệch bộ đếm trong cùng cửa sổ thời gian không?
- Những dịch vụ khác có bị ảnh hưởng không?
- Khởi động lại có giữ đúng cấu hình đã chấp nhận không?
- Quay lui có khôi phục cả trạng thái đang chạy lẫn nguồn cấu hình không?

Nếu chưa trả lời được, hãy tiếp tục quan sát thay vì thêm một dòng “tối ưu”.
