# Thiết lập khởi động lại, thời gian chờ và giới hạn tần suất lỗi

Một dịch vụ tự restart liên tục chưa chắc đang được “tự chữa lành”. Nó có thể tạo tải lặp lại lên cơ sở dữ liệu, làm đầy log và che một lỗi cấu hình cố định. Ngược lại, một daemon bị treo nhưng vẫn còn PID có thể không được Restart=on-failure xử lý nếu manager chưa quan sát một sự kiện được xem là thất bại.

Bài thuộc chương Dịch vụ systemd của module OPERATING_SYSTEM_LINUX. Bạn sẽ thiết kế chính sách khôi phục có giới hạn, đặt thời gian chờ theo đúng giai đoạn và đọc bằng chứng trên Ubuntu trước khi thay các thông số.

## 1. Mục tiêu và môi trường

Sau bài, bạn cần:

- Chọn Restart theo loại kết thúc của dịch vụ, không chỉ theo mong muốn “luôn sống”.
- Phân biệt RestartSec, TimeoutStartSec, TimeoutStopSec và RuntimeMaxSec.
- Giải thích StartLimitIntervalSec/StartLimitBurst giới hạn số lần start, không phải đếm mọi dòng lỗi ứng dụng.
- Nhận ra ảnh hưởng của Type, readiness và giao thức watchdog.
- Đọc Result, exit code/signal, NRestarts và log theo thời gian.
- Khôi phục sau start-limit-hit mà không chỉ xóa bộ đếm rồi lặp lỗi.
- Thử bằng các unit riêng, không cố gây lỗi cho dịch vụ hệ thống.

Baseline là máy ảo Ubuntu có systemd làm system manager, terminal Bash và tài khoản quản trị thường có quyền sudo. Các phần lab không enable unit khi boot, không dùng dịch vụ SSH/mạng thật và không tạo vòng lặp dùng CPU hoặc fork không giới hạn.

Những câu lệnh trong bài là hướng dẫn, không phải báo cáo đã thực thi trên máy bạn.

## 2. Bốn quyết định khác nhau trong một chính sách

| Câu hỏi | Thiết lập chính |
| --- | --- |
| Sự kiện kết thúc nào cần tự chạy lại? | Restart |
| Chờ bao lâu trước lần tự restart kế tiếp? | RestartSec |
| Một giai đoạn start/stop được chờ thế nào? | TimeoutStartSec, TimeoutStopSec |
| Bao nhiêu lần start được phép trong khoảng kiểm tra? | StartLimitIntervalSec, StartLimitBurst |

Một cấu hình minh họa:

```ini
[Unit]
StartLimitIntervalSec=60s
StartLimitBurst=3

[Service]
Restart=on-failure
RestartSec=5s
TimeoutStartSec=30s
TimeoutStopSec=10s
```

Đây là dữ kiện để đọc cú pháp, không phải bộ số tối ưu cho mọi ứng dụng.

StartLimit* nằm ở [Unit]. Restart và timeout của service nằm ở [Service]. Viết đúng tên nhưng đặt sai section có thể khiến thiết lập không được nhận như dự định; phải kiểm tra unit và log cảnh báo.

## 3. Restart: khôi phục theo loại sự kiện

### 3.1. Các lựa chọn thường dùng

| Restart | Ý nghĩa khái quát |
| --- | --- |
| no | Không tự restart theo chính sách này |
| on-failure | Tự restart với các kết thúc/lỗi được xem là thất bại phù hợp |
| on-abnormal | Nhắm những kết thúc bất thường như signal/timeout phù hợp, khác nonzero exit thông thường |
| on-success | Tự restart sau kết thúc sạch, với các loại service được phép dùng |
| always | Tự restart cả kết thúc sạch lẫn lỗi, trừ các ngoại lệ quản lý liên quan |
| on-watchdog | Chỉ nhắm sự kiện watchdog phù hợp |
| on-abort | Nhắm kết thúc do signal không bắt và không được xem là sạch |

Để chọn giữa các giá trị ít dùng, đọc bảng exit causes trong manual đúng phiên bản. Không gộp mọi signal, timeout và exit code thành một nhóm duy nhất. [systemd.service: Restart](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

### 3.2. On-failure không có nghĩa mọi lần tiến trình biến mất

Một kết thúc exit 0 thường là sạch. Với loại service khác oneshot, một số signal như SIGTERM, SIGINT, SIGHUP và SIGPIPE cũng được systemd xem là sạch theo quy tắc mặc định.

Vì vậy, đừng dùng việc gửi SIGTERM rồi không thấy restart để kết luận on-failure không hoạt động. Cần đọc code/signal và cách manager phân loại.

Nếu ứng dụng báo lỗi trong log nhưng tiếp tục chạy, Restart không tự hiểu nội dung dòng log. Nếu ứng dụng bị treo trong trạng thái active mà không exit, không có operation timeout/watchdog phù hợp, policy cũng chưa có sự kiện để thực hiện khôi phục.

### 3.3. Stop chủ động không phải crash để chống lại

```bash
sudo systemctl stop ten-dich-vu.service
```

Yêu cầu stop chủ động qua manager không bị hiểu đơn giản là một lỗi để Restart=always lập tức bật lại. Đây là cách người quản trị dừng chính sách chạy hiện tại một cách có chủ đích.

Một trigger khác như socket/timer hoặc supervisor ngoài có thể gửi yêu cầu start mới sau đó; đó là câu hỏi khác. Không chỉ nhìn Restart= để giải thích mọi lần unit được kích hoạt.

### 3.4. Chính sách restart không thay enablement

Restart chỉ nói phản ứng trong vòng đời service được quản lý. Nó không tự enable service khi boot và không mở một unit đã masked.

Một service disabled nhưng được start thủ công vẫn có thể tự restart theo policy. Ngược lại, enabled không bảo đảm một service đã thất bại sẽ tiếp tục được phép start sau khi chạm rate limit.

### 3.5. Oneshot có quy tắc riêng

Type=oneshot mô tả công việc có giai đoạn chạy hữu hạn. Restart=always và on-success không được chấp nhận cho oneshot theo quy tắc service này.

Nếu một batch job cần chạy theo lịch, không biến nó thành daemon luôn restart chỉ để lặp lại. Xác định lịch/timer hoặc cơ chế orchestration phù hợp với mục tiêu.

## 4. RestartSec: khoảng nghỉ, không phải số lần thử tối đa

```ini
[Service]
Restart=on-failure
RestartSec=5s
```

Sau một lỗi đủ điều kiện, manager đợi khoảng được cấu hình rồi thử lại. Nó không có nghĩa “khởi động lại đúng sau năm giây kể từ bất kỳ lúc nào”, vì còn thời gian dừng/dọn, hàng đợi và các điều kiện của unit.

Khoảng quá ngắn có thể tạo restart storm. Khoảng dài hơn giảm tần suất nhưng cũng tăng thời gian khôi phục khi lỗi chỉ thoáng qua. Cần xem thời gian phục hồi của dependency, tải và mục tiêu vận hành.

RestartSec không phải giới hạn tổng số lần lỗi hoặc tổng vòng đời. Nếu các lần thử cách nhau đủ xa để không chạm rate limit, một lỗi kéo dài vẫn có thể tạo nhiều lần thử trong thời gian dài.

### 4.1. Backoff cần xét phiên bản

Một số systemd mới hỗ trợ RestartSteps và RestartMaxDelaySec để tăng dần khoảng chờ. Chúng có từ phiên bản 254; không sao chép vào máy cũ rồi mặc định đã có hiệu lực.

Bài lab dùng RestartSec cố định để quan sát rõ cơ chế cơ bản. Nếu dùng backoff trong công việc thật, kiểm tra systemd --version, manual và giá trị manager đã nhận, rồi đánh giá cùng StartLimit*.

Không coi mọi tùy chọn xuất hiện trong tài liệu “latest” đều có trên bản Ubuntu đang thực hành.

### 4.2. Retry của ứng dụng và retry của service có thể chồng nhau

Ứng dụng có thể đã tự retry kết nối. Nếu manager lại restart toàn tiến trình quá nhanh, trạng thái retry bị xóa liên tục và dependency có thể nhận nhiều đợt kết nối mới.

Hãy xác định lớp nào chịu trách nhiệm phục hồi từng loại lỗi. Restart là công cụ quản lý vòng đời, không thay thế mọi cơ chế retry bên trong ứng dụng.

## 5. StartLimit*: giới hạn lượt start, không chỉ lượt lỗi

```ini
[Unit]
StartLimitIntervalSec=30s
StartLimitBurst=3
```

Thiết lập nói có bao nhiêu lượt start được phép trong khoảng kiểm tra theo cơ chế manager. Nó áp dụng cả yêu cầu start thủ công và start do Restart, không chỉ các lần auto-restart.

Ví dụ một chương trình lỗi ngay, RestartSec 1s, burst 3 trong 30s: các lần thử nhanh có thể dùng hết ngân sách, rồi yêu cầu tiếp theo bị từ chối với trạng thái như start-limit-hit.

Đừng gọi đây là “đếm ba dòng ERROR”. Log ứng dụng có thể có hàng nghìn lỗi trong một lần chạy mà bộ đếm start chỉ thấy một lần start.

### 5.1. Đã chạm limit thì không tự hẹn chạy lại sau cooldown

Khi auto-restart đã bị rate limit chặn, việc khoảng thời gian trôi qua không tự tạo một lần restart mới từ chính vòng lặp đã dừng ấy. Sau khi điều kiện cho phép trở lại, một yêu cầu start mới từ quản trị viên hoặc cơ chế kích hoạt phù hợp có thể làm dịch vụ chạy lại.

Vì thế, “đợi hết 30 giây rồi chắc chắn nó tự sống lại” là kết luận thiếu một nguồn tạo yêu cầu start. [systemd.unit: start rate limiting](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)

### 5.2. Reset-failed xóa trạng thái/bộ đếm, không sửa nguyên nhân

```bash
sudo systemctl reset-failed ten-dich-vu.service
```

Lệnh có thể xóa failed state và các bộ đếm liên quan, gồm start rate counter/restart counter theo hành vi của công cụ. Nó không tự sửa file cấu hình, không tạo lại dependency bị thiếu và không mặc định start service.

Quy trình hợp lý:

1. Lưu bằng chứng lỗi và xác định nguyên nhân.
2. Sửa điều kiện gây thất bại.
3. Kiểm tra cấu hình.
4. Reset counter khi cần để cho phép lần thử có chủ đích.
5. Start lại và kiểm tra kết quả.

Không tạo một job cứ reset-failed rồi start liên tục để vượt cơ chế bảo vệ.

### 5.3. Không vô hiệu hóa rate limit để làm mất cảnh báo

StartLimitIntervalSec=0 tắt cơ chế rate limiting tương ứng; nó không phải một cách sửa lỗi ứng dụng. Restart=no mới là quyết định không tự restart theo policy.

Các unit bị bỏ qua do condition không thỏa cũng không đồng nghĩa một crash thông thường và không được tính như mọi lượt start đã qua condition. Nếu unit không chạy, phân biệt skipped condition, lỗi khởi động và start-limit-hit.

Bộ đếm của manager không thay thế lịch sử giám sát bền vững; reset hoặc garbage collection có thể ảnh hưởng việc lưu counter. Cần giữ journal và số liệu theo thời gian.

## 6. TimeoutStartSec: giới hạn giai đoạn khởi động được manager nhận biết

```ini
[Service]
TimeoutStartSec=30s
```

Tác dụng phụ thuộc cách Type xác định hoàn thành startup:

| Type/tình huống | Manager đang chờ điều gì? |
| --- | --- |
| simple | Main process được khởi chạy theo giao thức simple; không tự chờ app readiness |
| exec | Hoàn tất exec theo giao thức; không tự biết backend/app đã sẵn sàng |
| forking | Quy trình daemon hóa tương ứng, cần thiết kế đúng |
| notify | Thông báo READY=1 và các điều kiện giao thức |
| oneshot | Công việc ExecStart hữu hạn hoàn tất |

Một script Type=exec in “starting” rồi ngủ để đợi backend không tự làm manager biết nó chưa ready. TimeoutStartSec không biến Type=exec thành một health check nghiệp vụ.

Với Type=oneshot, startup timeout mặc định có quy tắc riêng là không bật trần theo cùng mặc định daemon; khi muốn kiểm soát, đặt giá trị tường minh như lab.

### 6.1. Hết timeout không phải chỉ trả lỗi cho terminal

Khi startup vượt hạn, service được coi thất bại và manager thực hiện quy trình dừng/termination theo các thiết lập liên quan. Nếu Restart áp dụng, lỗi timeout có thể dẫn đến chu kỳ restart rồi tiếp tục chịu StartLimit*.

Một timeout quá ngắn có thể biến startup hợp lệ nhưng chậm thành crash loop. Chọn thời gian dựa trên đo đạc và giao thức readiness, không chỉ lấy một con số nhỏ cho màn hình nhanh hết chờ.

### 6.2. Timeout của service khác timeout toàn bộ transaction

Một lệnh start có thể liên quan dependency, job đang chờ hoặc nhiều giai đoạn. TimeoutStartSec không phải lời hứa mọi phần của một transaction lớn luôn kết thúc trong đúng N giây đồng hồ.

Systemd có các job timeout khác với service timeout. Khi điều tra, đọc timestamp và giai đoạn thật; không đổi ngẫu nhiên mọi timeout có chữ “start”.

## 7. TimeoutStopSec và quá trình dừng có giới hạn

```ini
[Service]
TimeoutStopSec=10s
KillMode=control-group
```

Khi không có ExecStop riêng, manager thường gửi tín hiệu dừng phù hợp, mặc định SIGTERM, rồi chờ. Nếu tiến trình không kết thúc trong thời gian áp dụng, cơ chế termination cuối có thể dùng SIGKILL theo thiết lập.

Với ExecStop, TimeoutStopSec còn liên quan thời gian chờ từng lệnh dừng và giai đoạn tiến trình thực sự kết thúc. Không gọi nó một deadline tuyệt đối duy nhất cho mọi lệnh dừng phức tạp cộng lại. [systemd.service: timeouts](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

### 7.1. SIGTERM là cơ hội dọn dẹp, SIGKILL không phải sự bảo đảm dữ liệu sạch

Ứng dụng nên xử lý yêu cầu dừng phù hợp: ngừng nhận việc mới, hoàn tất hoặc hủy theo thiết kế, flush dữ liệu và kết thúc.

SIGKILL không chạy handler dọn dẹp của chương trình. Một unit không còn PID sau force kill chưa chứng minh dữ liệu ứng dụng nhất quán.

Thời gian quá ngắn có thể cắt một shutdown hợp lệ; thời gian quá dài làm deploy/shutdown chờ lâu khi app thật sự bị kẹt. Chọn theo hành vi và mục tiêu vận hành, không chỉ theo cảm giác.

### 7.2. KillMode xác định phạm vi, không chỉ cách chọn signal

Control-group giúp manager xử lý các tiến trình thuộc service, không chỉ MainPID. Chuyển sang process hoặc none để làm stop “nhanh thành công” có thể để worker còn sống và lệch vòng đời quản lý.

Lab giữ control-group và để manager dừng toàn bộ unit demo. [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html)

Thời điểm tín hiệu được xử lý còn phụ thuộc trạng thái nhân; không dùng một phép thử Bash ngủ để hứa rằng mọi tiến trình chờ kernel đều biến mất tức thì khi gửi SIGKILL.

## 8. RuntimeMaxSec và watchdog là hai cơ chế bổ sung

### 8.1. RuntimeMaxSec giới hạn một lần chạy active

RuntimeMaxSec không phải startup timeout. Nó giới hạn thời gian một lần chạy của daemon sau khi active theo thiết kế tương ứng.

Nếu hết runtime được xem là lỗi và Restart cho phép, service có thể bắt đầu một lần chạy mới. Vì vậy, đặt RuntimeMaxSec không tự bảo đảm tổng vòng đời của unit có auto-restart sẽ hữu hạn.

Với oneshot, cơ chế thích hợp để giới hạn phần thực thi startup là TimeoutStartSec, không suy từ RuntimeMaxSec như một daemon dài hạn.

### 8.2. Watchdog cần chương trình thực sự hỗ trợ

WatchdogSec trông chờ thông báo sống theo giao thức systemd khi được cấu hình. Nó không tự biết mọi ứng dụng còn đáp ứng nghiệp vụ hay không.

Đặt WatchdogSec cho một chương trình không gửi thông báo đúng có thể tạo lỗi giả và restart loop. Nếu cần phát hiện treo khi PID còn sống, phải thiết kế giao thức/watchdog hoặc health supervision phù hợp; Restart=on-failure đơn độc chưa làm điều đó.

### 8.3. Phân loại exit có chủ đích

SuccessExitStatus có thể bổ sung trạng thái được coi là sạch. RestartPreventExitStatus có thể ngăn restart với mã lỗi cụ thể mà ứng dụng định nghĩa là không nên retry.

Ví dụ một mã cấu hình không hợp lệ có thể cần sửa trước khi chạy lại, nhưng chỉ dùng số khi tài liệu ứng dụng thật sự quy định. Không thêm mọi exit code thường gặp vào SuccessExitStatus để xóa màu failed.

Định nghĩa “thành công”, “retry được” và “cần người can thiệp” cần nhất quán với ứng dụng, không chỉ với mong muốn status luôn xanh.

## 9. Đọc cấu hình và bằng chứng trước khi đổi policy

Với unit thật đã được xác nhận:

```bash
systemctl cat ten-dich-vu.service
systemctl show ten-dich-vu.service -p Type -p Restart -p RestartUSec -p TimeoutStartUSec -p TimeoutStopUSec -p StartLimitIntervalUSec -p StartLimitBurst
systemctl show ten-dich-vu.service -p ActiveState -p SubState -p Result -p ExecMainCode -p ExecMainStatus -p NRestarts -p MainPID -p InvocationID
journalctl -u ten-dich-vu.service --since '-10 min' --no-pager
```

Tên unit là chỗ giữ chỗ. Tên property báo cáo có thể khác tên directive trên file; xem giá trị manager đã nhận, không chỉ file vừa sửa.

NRestarts không phải tổng số lỗi ứng dụng suốt đời. Nó còn chịu thời điểm reset và cách manager đếm. Dùng log các lần chạy, timestamp và InvocationID để dựng chuỗi nguyên nhân.

Sau khi sửa unit/drop-in, cần daemon-reload rồi áp dụng vòng đời phù hợp. Không coi manager đã đọc file là chứng minh PID cũ nhận mọi tham số khởi tạo mới.

## 10. Chuẩn bị phòng thực hành có giới hạn

Thực hành trên máy ảo Ubuntu dùng systemd làm PID 1, có snapshot và quyền sudo. Không dùng container thiếu system manager, WSL chưa bật systemd hoặc máy chủ đang phục vụ người dùng để suy kết quả từ bài này.

Các lệnh bên dưới chạy trong cùng một phiên Bash. Dòng lệnh Ubuntu là nội dung để người học tự thực hiện; việc biên soạn bài không đồng nghĩa các thử nghiệm đã được chạy trên một máy Ubuntu cụ thể.

Ta dùng ba unit riêng, không enable khởi động cùng máy:

| Unit | Mục đích | Cơ chế chặn vòng lặp/thời gian |
| --- | --- | --- |
| labrestart-demo.service | So sánh lỗi, thoát sạch và dừng chủ động | Tối đa 3 lượt start trong cửa sổ 30 giây |
| labrestart-start-timeout.service | Startup của oneshot vượt timeout | TimeoutStartSec=2s, không restart |
| labrestart-stop-timeout.service | Tiến trình bỏ qua TERM khi dừng | TimeoutStopSec=2s, RuntimeMaxSec=60s, không restart |

Không tạo tải CPU lớn, không làm đầy bộ nhớ, không sửa dịch vụ hệ thống có sẵn và không cấu hình hành động reboot khi chạm giới hạn.

### 10.1. Kiểm tra tên và đường dẫn trước khi tạo

Chạy kiểm tra sau. Chỉ tiếp tục khi thấy PREFLIGHT PASS. Nếu có tài khoản, nhóm, unit hoặc đường dẫn trùng tên, dừng bài thực hành để xác minh chủ sở hữu; không ghi đè.

```bash
sudo -v

bash <<'CHECK'
if getent passwd labrestart_demo >/dev/null ||
   getent group labrestart_demo >/dev/null; then
    printf 'STOP: tài khoản hoặc nhóm labrestart_demo đã tồn tại.\n' >&2
    exit 1
fi

for path in \
    /usr/local/libexec/labrestart-demo.sh \
    /etc/labrestart-demo.mode \
    /etc/systemd/system/labrestart-demo.service \
    /etc/systemd/system/labrestart-start-timeout.service \
    /etc/systemd/system/labrestart-stop-timeout.service
do
    if sudo test -e "$path" || sudo test -L "$path"; then
        printf 'STOP: đường dẫn đã tồn tại: %s\n' "$path" >&2
        exit 1
    fi
done

for unit in \
    labrestart-demo.service \
    labrestart-start-timeout.service \
    labrestart-stop-timeout.service
do
    load_state=$(systemctl show "$unit" --property=LoadState --value 2>/dev/null)
    if [ "$load_state" != not-found ]; then
        printf 'STOP: không xác nhận được unit chưa tồn tại: %s (%s)\n' \
            "$unit" "$load_state" >&2
        exit 1
    fi
done

printf 'PREFLIGHT PASS\n'
CHECK
```

Kiểm tra LoadState còn giúp phát hiện unit được nạp từ vị trí khác với /etc/systemd/system. Nếu không kết nối được system manager, sửa môi trường thực hành trước; không bỏ kiểm tra để chạy tiếp.

### 10.2. Tạo tài khoản và chương trình mẫu

Tài khoản chỉ dùng chạy tiến trình mẫu, không có home được tạo, không có shell đăng nhập và không được thêm vào nhóm sudo.

```bash
sudo useradd --system --user-group --no-create-home \
    --home-dir /nonexistent --shell /usr/sbin/nologin labrestart_demo

if ! sudo test -d /usr/local/libexec; then
    sudo install -d -o root -g root -m 0755 /usr/local/libexec
fi

sudo tee /usr/local/libexec/labrestart-demo.sh >/dev/null <<'SCRIPT'
#!/bin/bash
set -u

case "${1:-}" in
    policy)
        mode=$(cat /etc/labrestart-demo.mode) || exit 2
        printf 'policy-mode=%s pid=%s\n' "$mode" "$$"

        case "$mode" in
            fail)
                /bin/sleep 0.2
                exit 1
                ;;
            success)
                exit 0
                ;;
            run)
                trap 'printf "policy-stop-clean pid=%s\n" "$$"; exit 0' TERM INT
                printf 'policy-ready pid=%s\n' "$$"
                /bin/sleep 60 &
                wait "$!"
                exit 0
                ;;
            *)
                printf 'invalid-mode: %s\n' "$mode" >&2
                exit 2
                ;;
        esac
        ;;
    stubborn)
        trap '' TERM INT
        printf 'stubborn-ready pid=%s\n' "$$"
        while :; do
            /bin/sleep 1
        done
        ;;
    *)
        printf 'usage: %s policy|stubborn\n' "$0" >&2
        exit 2
        ;;
esac
SCRIPT

printf 'fail\n' | sudo tee /etc/labrestart-demo.mode >/dev/null
sudo chown root:root /usr/local/libexec/labrestart-demo.sh /etc/labrestart-demo.mode
sudo chmod 0755 /usr/local/libexec/labrestart-demo.sh
sudo chmod 0644 /etc/labrestart-demo.mode
```

File mode được đọc như văn bản thông thường. Không source hay eval nội dung cấu hình. Ở chế độ run, chương trình kết thúc sạch sau tối đa khoảng 60 giây nếu không bị dừng trước. Ở chế độ stubborn, mỗi vòng đều sleep để không chiếm một lõi CPU bằng vòng lặp rỗng; unit sẽ có giới hạn runtime riêng.

### 10.3. Tạo ba unit

Unit thử restart:

```bash
sudo tee /etc/systemd/system/labrestart-demo.service >/dev/null <<'UNIT'
[Unit]
Description=Lab restart policy and start rate limit
StartLimitIntervalSec=30s
StartLimitBurst=3
StartLimitAction=none

[Service]
Type=exec
User=labrestart_demo
Group=labrestart_demo
ExecStart=/usr/local/libexec/labrestart-demo.sh policy
Restart=on-failure
RestartSec=1s
TimeoutStartSec=5s
TimeoutStopSec=3s
KillMode=control-group
StandardOutput=journal
StandardError=journal
UNIT
```

Unit thử startup timeout:

```bash
sudo tee /etc/systemd/system/labrestart-start-timeout.service >/dev/null <<'UNIT'
[Unit]
Description=Lab explicit oneshot startup timeout

[Service]
Type=oneshot
User=labrestart_demo
Group=labrestart_demo
ExecStart=/bin/sleep 5
TimeoutStartSec=2s
TimeoutStopSec=2s
Restart=no
KillMode=control-group
UNIT
```

Unit thử stop timeout:

```bash
sudo tee /etc/systemd/system/labrestart-stop-timeout.service >/dev/null <<'UNIT'
[Unit]
Description=Lab stop timeout and final kill

[Service]
Type=exec
User=labrestart_demo
Group=labrestart_demo
ExecStart=/usr/local/libexec/labrestart-demo.sh stubborn
TimeoutStartSec=5s
TimeoutStopSec=2s
RuntimeMaxSec=60s
Restart=no
KillMode=control-group
SendSIGKILL=yes
StandardOutput=journal
StandardError=journal
UNIT

sudo chown root:root \
    /etc/systemd/system/labrestart-demo.service \
    /etc/systemd/system/labrestart-start-timeout.service \
    /etc/systemd/system/labrestart-stop-timeout.service

sudo chmod 0644 \
    /etc/systemd/system/labrestart-demo.service \
    /etc/systemd/system/labrestart-start-timeout.service \
    /etc/systemd/system/labrestart-stop-timeout.service
```

Các unit không có phần [Install], vì bài chỉ start thủ công. RuntimeMaxSec ở unit cuối là giới hạn dự phòng nếu người học quên stop, không thay thế TimeoutStopSec.

### 10.4. Kiểm tra cú pháp và nạp cấu hình

```bash
sudo systemd-analyze verify \
    /etc/systemd/system/labrestart-demo.service \
    /etc/systemd/system/labrestart-start-timeout.service \
    /etc/systemd/system/labrestart-stop-timeout.service

sudo systemctl daemon-reload

systemctl show labrestart-demo.service \
    -p Type -p Restart -p RestartUSec \
    -p TimeoutStartUSec -p TimeoutStopUSec \
    -p StartLimitIntervalUSec -p StartLimitBurst
```

Nếu verify báo lỗi ở file vừa tạo, sửa đúng lỗi rồi chạy lại trước khi start. daemon-reload nạp lại định nghĩa unit, không tự chạy ba chương trình.

Trong những phần tiếp theo, systemctl status có thể trả mã khác 0 khi unit failed hoặc inactive. Đó là bằng chứng cần đọc. Đừng đặt cả bài trong một script có set -e rồi hiểu việc dừng ở một lỗi dự kiến là bài chưa chạy đúng.

## 11. Thử restart policy và giới hạn lượt start

### 11.1. Lỗi nhanh dẫn đến start-limit-hit

Mode ban đầu là fail. Lưu mốc thời gian trước khi chạy:

```bash
case_fail_since=$(date --iso-8601=seconds)
sudo systemctl start labrestart-demo.service
sleep 6

systemctl show labrestart-demo.service \
    -p ActiveState -p SubState -p Result \
    -p ExecMainCode -p ExecMainStatus -p NRestarts

sudo journalctl -u labrestart-demo.service \
    --since "$case_fail_since" --no-pager
```

Cần quan sát chuỗi sự kiện:

1. Script ghi policy-mode=fail rồi thoát với mã 1.
2. systemd lên lịch auto-restart theo Restart=on-failure và RestartSec=1s.
3. Sau ba lượt start được chấp nhận trong cửa sổ giới hạn, lượt start tiếp theo bị từ chối.
4. Log xuất hiện thông báo tương đương “start request repeated too quickly”; Result có thể đọc được là start-limit-hit.

Khoảng chờ 6 giây là thuận tiện trên máy thực hành bình thường, không phải deadline chính xác cho mọi tải hệ thống. Nếu chuỗi chưa hoàn tất, đọc log và chờ thêm một khoảng ngắn; không bấm start liên tiếp vì chính các lượt start thủ công cũng chịu giới hạn.

Đếm những dòng policy-mode=fail để nhận biết số lần script thật sự chạy. Không buộc NRestarts phải bằng số dòng đó: số lần manager lên lịch retry, số start đã được chấp nhận và số lần chương trình chạy là các quan sát khác nhau.

Giữ log trước khi reset. Cửa sổ 30 giây trôi qua sẽ cho phép một yêu cầu start mới được xét lại, nhưng bản thân việc chờ không tạo ra yêu cầu đó. Service đang dừng ở giới hạn sẽ không mặc nhiên sống lại chỉ vì hết cửa sổ. Chi tiết về giới hạn start nằm trong [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

### 11.2. Sửa điều kiện rồi thử một lần thoát sạch

Chuyển mode sang success. Đây là ca độc lập sau khi đã lưu bằng chứng và thay nguyên nhân gây lỗi:

```bash
printf 'success\n' | sudo tee /etc/labrestart-demo.mode >/dev/null
sudo systemctl reset-failed labrestart-demo.service

case_success_since=$(date --iso-8601=seconds)
sudo systemctl start labrestart-demo.service
sleep 2

systemctl show labrestart-demo.service \
    -p ActiveState -p SubState -p Result -p ExecMainStatus -p NRestarts

sudo journalctl -u labrestart-demo.service \
    --since "$case_success_since" --no-pager
```

Với cấu hình bài này, script ghi policy-mode=success rồi exit 0. Restart=on-failure không yêu cầu chạy lại khi thoát sạch. Vì không có RemainAfterExit=yes, kết quả bình thường là unit trở về inactive/dead với Result=success.

Không cần daemon-reload khi chỉ đổi dữ liệu trong file mode mà chương trình đọc ở lần chạy sau. Nếu đổi nội dung unit, quy trình nạp cấu hình lại khác.

reset-failed ở đây mở một ca thử mới có điều kiện đã thay đổi. Chỉ reset rồi start lại mode fail sẽ tái tạo lỗi; nó không phải cách khắc phục ứng dụng. Tham khảo ý nghĩa thao tác tại [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

### 11.3. Dừng chủ động không tạo auto-restart

```bash
printf 'run\n' | sudo tee /etc/labrestart-demo.mode >/dev/null
sudo systemctl reset-failed labrestart-demo.service

case_run_since=$(date --iso-8601=seconds)
sudo systemctl start labrestart-demo.service

sudo journalctl -u labrestart-demo.service \
    --since "$case_run_since" --no-pager --grep='policy-ready'
```

Chỉ chuyển sang stop khi log của ca hiện tại đã có policy-ready. Nếu chưa có, chờ ngắn rồi đọc lại. Type=exec xác nhận exec thành công; nó không xác nhận script đã chạy tới dòng cài trap hoặc tới trạng thái sẵn sàng nghiệp vụ.

```bash
sudo systemctl stop labrestart-demo.service
sleep 2

systemctl show labrestart-demo.service \
    -p ActiveState -p SubState -p Result -p NRestarts -p MainPID

sudo journalctl -u labrestart-demo.service \
    --since "$case_run_since" --no-pager
```

Kỳ vọng có dòng policy-stop-clean, unit dừng và không có lần chạy mới do Restart. systemctl stop là yêu cầu dừng do quản trị, không phải một lỗi cần auto-restart.

Nếu đã đợi quá lâu khiến 60 giây chạy tự nhiên kết thúc trước lệnh stop, đó là ca thoát sạch, chưa chứng minh đường đi xử lý TERM. Ghi nhận đúng bằng chứng và lặp lại ca run từ đầu nếu muốn quan sát dừng chủ động.


## 12. Thử giới hạn thời gian khởi động

Unit oneshot chạy sleep 5 nhưng chỉ được startup trong 2 giây:

```bash
case_start_timeout_since=$(date --iso-8601=seconds)
sudo systemctl start labrestart-start-timeout.service
```

Lệnh start ở ca này dự kiến báo job thất bại sau khi hết startup timeout. Đọc tiếp bằng các lệnh riêng:

```bash
systemctl show labrestart-start-timeout.service \
    -p Type -p ActiveState -p SubState -p Result \
    -p TimeoutStartUSec -p TimeoutStopUSec \
    -p ExecMainCode -p ExecMainStatus

sudo journalctl -u labrestart-start-timeout.service \
    --since "$case_start_timeout_since" --no-pager
```

Cần nối ba dữ kiện: Type=oneshot phải đợi chương trình hoàn tất, sleep cần khoảng 5 giây, TimeoutStartSec chỉ cho 2 giây. Kết quả mong đợi là Result=timeout và log cho biết hoạt động startup hết hạn rồi tiến trình được kết thúc.

Không có auto-restart vì Restart=no. Không cần đợi hết StartLimitIntervalSec để giải thích việc unit không chạy lại.

So sánh tư duy, không cần tạo thêm unit:

- Nếu bỏ TimeoutStartSec khỏi oneshot, không được mặc định kết luận vẫn có startup timeout hữu hạn như một daemon thông thường.
- Nếu đổi thành Type=exec mà vẫn dùng sleep 5, việc exec sleep thành công có thể đã hoàn thành startup của unit; 5 giây ngủ sau đó thuộc thời gian chạy.
- Nếu cần giới hạn thời gian chạy của daemon sau startup, xem RuntimeMaxSec. Với oneshot đang thực hiện startup, đặt timeout rõ ở TimeoutStartSec.

Những khác biệt này đến từ mốc systemd coi là startup đã hoàn tất, được mô tả trong [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

## 13. Thử graceful stop và cưỡng chế khi hết hạn

Unit thứ ba cố ý bỏ qua TERM/INT. Bài này giúp quan sát hậu quả của một chương trình không chịu dừng, không phải mẫu lập trình nên dùng cho daemon thực tế.

```bash
case_stop_timeout_since=$(date --iso-8601=seconds)
sudo systemctl start labrestart-stop-timeout.service

sudo journalctl -u labrestart-stop-timeout.service \
    --since "$case_stop_timeout_since" --no-pager --grep='stubborn-ready'

systemctl show labrestart-stop-timeout.service \
    -p ActiveState -p SubState -p MainPID -p RuntimeMaxUSec
```

Chỉ chạy stop khi đã thấy stubborn-ready của ca hiện tại và unit còn chạy với MainPID khác 0. Dòng log xác nhận script đã cài trap bỏ qua TERM; Type=exec đơn độc chưa xác nhận điều đó.

Nếu trì hoãn quá 60 giây, RuntimeMaxSec có thể đã kích hoạt dừng trước. Khi đó dùng timestamp để nhận diện nguyên nhân, reset-failed đúng unit rồi chạy lại ca này nếu cần. Không dùng log cũ để khẳng định lần thử mới đã sẵn sàng.

```bash
sudo systemctl stop labrestart-stop-timeout.service

systemctl show labrestart-stop-timeout.service \
    -p ActiveState -p SubState -p Result \
    -p ExecMainCode -p ExecMainStatus -p MainPID

sudo journalctl -u labrestart-stop-timeout.service \
    --since "$case_stop_timeout_since" --no-pager
```

Chuỗi cần tìm trong log:

1. Yêu cầu dừng khiến systemd gửi tín hiệu kết thúc theo cấu hình mặc định.
2. Script không kết thúc sau TERM.
3. Hết khoảng TimeoutStopSec=2s, systemd dùng tín hiệu cưỡng chế cuối cùng vì SendSIGKILL=yes.
4. Các tiến trình thuộc nhóm điều khiển của service bị thu hồi; không có lần restart mới.

Trong ca này, Result thường là timeout; thông tin tiến trình chính có thể thể hiện kết thúc bởi SIGKILL, tín hiệu số 9. Không đặt tiêu chí chỉ dựa vào exit code của lệnh systemctl stop. Đọc đồng thời Result, thông tin kết thúc tiến trình, MainPID và journal.

Thời gian quan sát có thể nhỉnh hơn 2 giây do lập lịch và các bước chuyển trạng thái. Đừng suy một số đo đơn lẻ thành cam kết thời gian tuyệt đối cho mọi unit có nhiều ExecStop.

SIGKILL không thể bị bắt để chạy trap cleanup. Ứng dụng thật cần xử lý TERM, ngừng nhận công việc mới, hoàn tất hoặc lưu công việc đang làm và thoát trong ngân sách dừng. Không dùng việc tăng timeout vô hạn để che một chương trình không xử lý tín hiệu. Chi tiết phạm vi gửi tín hiệu và bước cưỡng chế nằm trong [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html).

## 14. Chẩn đoán theo sự kiện gây lỗi đầu tiên

Một dòng báo start-limit-hit ở cuối log thường chỉ nói rằng bộ giới hạn đã chặn vòng lặp. Nguyên nhân khởi đầu có thể là sai tham số, thiếu quyền đọc cấu hình hoặc startup timeout. Hãy lần ngược tới lần chạy đầu tiên của đợt lỗi.

| Bằng chứng | Câu hỏi cần trả lời | Hướng xử lý |
| --- | --- | --- |
| Result=start-limit-hit | Trước khi bị chặn, từng lần chạy đã thất bại vì gì? | Đọc log các invocation trước; sửa nguyên nhân rồi mới mở ca chạy lại |
| Result=exit-code | Chương trình hay lệnh chuẩn bị nào trả mã khác 0? | Đối chiếu ExecStart, log ứng dụng, quyền, đường dẫn và cấu hình |
| Result=timeout trong startup | Chưa exec được, oneshot chưa xong hay chương trình chưa báo readiness? | Xác định Type và mốc chờ; đo startup trong điều kiện thực |
| Result=timeout lúc stop | Đang chờ ExecStop hay tiến trình chưa chịu thoát? | Đọc trình tự log; kiểm tra xử lý TERM và ngân sách hoàn tất công việc |
| Tiến trình chết bởi signal/core dump | Ai gửi tín hiệu, hay có lỗi chương trình? | Liên hệ journal hệ thống, thông tin ứng dụng và dữ liệu crash nếu có |
| inactive/dead, Result=success | Đây là tác vụ hữu hạn hay daemon cần tiếp tục phục vụ? | Đối chiếu thiết kế ứng dụng và policy, không tự coi inactive là lỗi |
| Unit bị skipped vì điều kiện | Điều kiện nào không đạt? | Kiểm tra Condition tương ứng; condition không đạt không phải một lần crash |
| Lệnh start chờ lâu | Job của unit, dependency hay giao thức readiness đang chờ? | Xem status, log và systemctl list-jobs; không chỉ đo thời gian của shell |

Một quy trình làm việc có thể lặp lại:

1. Ghi lại thời điểm, tên unit chính xác, trạng thái, Result và log của đợt lỗi trước khi reset.
2. Đọc systemctl cat để tìm unit gốc và drop-in. Đọc systemctl show để biết giá trị hiệu lực.
3. Tách lỗi chương trình, lỗi startup, lỗi shutdown và việc bị giới hạn start.
4. Sửa một nguyên nhân có bằng chứng. Nếu đổi unit, kiểm tra và daemon-reload.
5. Khi cần chạy lại sau start-limit-hit, bảo đảm điều kiện đã được xử lý; reset-failed có chủ đích hoặc đợi cửa sổ rồi gửi yêu cầu start mới.
6. Xác nhận một lần chạy mới thành công và quan sát đủ lâu để thấy ứng dụng tiếp tục phục vụ hoặc hoàn thành đúng thiết kế.

Không xóa journal để “làm sạch lỗi”. reset-failed không thay thế việc lưu bằng chứng, sửa lỗi và kiểm tra nghiệp vụ.

### 14.1. Các lựa chọn dễ gây hiểu sai

**Giảm RestartSec xuống gần 0 để hồi phục nhanh:** có thể biến lỗi cấu hình thành vòng lặp tạo log, kết nối lại dependency liên tục và chạm giới hạn rất nhanh. Khoảng nghỉ phải phù hợp với thời gian dependency có thể hồi phục.

**Tăng StartLimitBurst rất lớn hoặc đặt interval bằng 0:** chỉ thay bảo vệ ở tầng start. Nó không sửa ứng dụng. Nếu chủ ý cho retry liên tục, cần kiểm soát nhịp, tải, cảnh báo và quy trình can thiệp tương ứng.

**Tăng TimeoutStartSec khi readiness bị sai:** nếu Type=notify nhưng ứng dụng không gửi READY=1, thêm vài phút chỉ làm lỗi lộ ra muộn hơn. Trước hết xác nhận giao thức và cấu hình đúng.

**Giảm TimeoutStopSec để restart nhanh hơn:** có thể làm ứng dụng bị KILL giữa lúc ghi dữ liệu. Cần ngân sách dựa trên cách ứng dụng hoàn tất công việc và yêu cầu vận hành thực tế.

**Restart=always để che mọi lỗi:** phù hợp với một số daemon nhưng có thể khởi chạy lại cả khi chương trình tự thoát sạch. Không dùng cho Type=oneshot; cũng không coi lệnh stop thủ công là phép thử auto-restart do lỗi.

**Thêm tính năng backoff từ tài liệu mới mà không kiểm tra bản cài:** xem systemctl --version và man trên máy. RestartSteps cùng RestartMaxDelaySec cần systemd từ 254; bản phân phối có thể backport một phần tính năng. Không suy từ số phiên bản Ubuntu rằng mọi directive của tài liệu latest đều dùng được.

### 14.2. Dependency và giám sát bên ngoài

Restart policy thuộc service này. Nó không tự mô tả đầy đủ chính sách khôi phục cho mọi unit liên quan hoặc cho một dependency nằm trên máy khác.

Ví dụ API liên tục exit vì database chưa sẵn sàng: cần đọc log kết nối, kiểm tra địa chỉ/quyền truy cập và thiết kế retry có nhịp. Việc tăng timeout của API chỉ có ích nếu startup thực sự đang tiến triển và chờ dependency theo thiết kế.

Cảnh báo nên phát hiện ít nhất hai tình huống: service đã dừng hẳn và service liên tục thay invocation dù mỗi lần có thể active rất ngắn. Một ảnh chụp status tại thời điểm xanh chưa đủ chứng minh hệ thống ổn định.

## 15. Chuyển kết quả đo thành cấu hình thực tế

Giả sử đã đo một daemon thực: startup lạnh có thể cần 70 giây, shutdown có thể cần 25 giây để hoàn tất công việc. Một cấu hình để đem thử nghiệm có thể là:

```ini
[Unit]
StartLimitIntervalSec=300s
StartLimitBurst=4

[Service]
Restart=on-failure
RestartSec=10s
TimeoutStartSec=90s
TimeoutStopSec=30s
```

Đây là dữ kiện minh họa của một ca giả định, không phải giá trị mặc định khuyến nghị cho mọi máy. Chỉ áp dụng khi Type, cách báo readiness và yêu cầu shutdown của ứng dụng đã phù hợp.

Với lỗi thoát rất nhanh, cấu hình trên có thể dùng hết bốn lượt start trong khoảng ngắn hơn 300 giây rồi dừng retry tự động. RestartSec không tạo quyền vượt StartLimitBurst. Cần quyết định ai hoặc cơ chế nào phát hiện và kích hoạt lần chạy tiếp theo sau khi đã xử lý nguyên nhân.

Đối với dịch vụ do gói cung cấp, ưu tiên drop-in do quản trị viên quản lý thay vì sửa trực tiếp file vendor. Trước khi áp dụng, lưu giá trị hiệu lực và bản thay đổi để có thể quay lại. Sau khi kiểm tra cú pháp và daemon-reload, chọn thời điểm restart phù hợp với tác động ngừng dịch vụ; reload cấu hình ứng dụng không mặc nhiên thay một tiến trình bằng các tham số startup mới.

Lần xác minh cuối cần bao gồm readiness/nghiệp vụ, khả năng dừng đúng hạn và hành vi khi gặp lỗi đã chọn. Việc parser chấp nhận file chưa chứng minh policy phù hợp với ứng dụng.

## 16. Dừng phòng thực hành và lưu kết quả

Sau khi đọc đủ bằng chứng, dừng đúng ba unit của bài:

```bash
sudo systemctl stop \
    labrestart-demo.service \
    labrestart-start-timeout.service \
    labrestart-stop-timeout.service

sudo systemctl reset-failed \
    labrestart-demo.service \
    labrestart-start-timeout.service \
    labrestart-stop-timeout.service

for unit in \
    labrestart-demo.service \
    labrestart-start-timeout.service \
    labrestart-stop-timeout.service
do
    systemctl show "$unit" \
        -p Id -p ActiveState -p SubState -p MainPID -p UnitFileState
done
```

Kỳ vọng các unit không còn tiến trình chạy, MainPID=0 và trạng thái inactive. Do không có [Install] và không enable, các unit này thông thường được báo static.

Giữ lại script, file mode, unit và tài khoản hệ thống để có thể xem cấu hình đã dùng. Các file vẫn do root sở hữu; tài khoản không có shell đăng nhập. Bài không yêu cầu xóa hàng loạt, kill theo tên tiến trình chung, enable unit hoặc khởi động lại máy.

Bảng ghi kết quả gợi ý:

| Ca | Cấu hình quyết định | Bằng chứng cần lưu |
| --- | --- | --- |
| Lỗi nhanh | on-failure, nghỉ 1s, 3 start/30s | Các lần policy-mode=fail, log retry, thời điểm chạm giới hạn |
| Thoát sạch | on-failure và exit 0 | policy-mode=success, Result=success, không có lần tự chạy mới |
| Dừng chủ động | systemctl stop khi mode run đã ready | policy-ready, policy-stop-clean, trạng thái sau stop |
| Startup timeout | oneshot, sleep 5, timeout 2s | Job start thất bại, Result và log startup timeout |
| Stop timeout | Bỏ qua TERM, timeout 2s | stubborn-ready, log chờ dừng rồi cưỡng chế, thông tin tiến trình |

Không bắt buộc các dòng log phải giống từng chữ giữa các bản systemd. Điều cần chứng minh là chuỗi hành vi tương ứng với cấu hình.

## 17. Bài tập tự kiểm tra

### 17.1. Câu hỏi

1. Một service Type=exec dùng Restart=on-failure, chương trình exit 0. Nó có tự chạy lại không? Nếu unit trở về inactive thì đã đủ để kết luận lỗi chưa?
2. Thay policy thành Restart=always rồi quản trị viên dùng systemctl stop. Có phải manager luôn chạy lại service ngay sau stop?
3. StartLimitBurst=3 và StartLimitIntervalSec=30s có nghĩa là “cho phép ba dòng ERROR trong 30 giây” không? Start thủ công có liên quan tới bộ giới hạn không?
4. Unit đã chạm giới hạn và dừng. Sau 31 giây, vì sao vẫn chưa có PID mới? reset-failed có tự sửa và start ứng dụng không?
5. Với Type=exec, lệnh start trả thành công có chứng minh ứng dụng đã kết nối xong database và mở cổng phục vụ không?
6. Một oneshot chạy tác vụ dài. Muốn giới hạn giai đoạn chạy ExecStart của nó, cần nghĩ tới TimeoutStartSec hay chỉ đặt RuntimeMaxSec?
7. Daemon bỏ qua TERM và hết TimeoutStopSec với SendSIGKILL=yes. Có thể trông chờ trap của ứng dụng chạy cleanup khi SIGKILL tới không?
8. Service có RuntimeMaxSec=60s và một policy cho phép restart khi runtime hết hạn. Tổng thời gian unit tồn tại có chắc bị chặn ở 60 giây không?
9. Log cuối là start-limit-hit, trước đó script nhiều lần báo permission denied. Nên tăng burst hay xác minh quyền của tài khoản chạy service trước?
10. Máy báo directive backoff không được nhận diện. Cần kiểm tra những gì trước khi sao chép tiếp cấu hình từ tài liệu latest?

### 17.2. Gợi ý đối chiếu

1. Không tự restart do exit 0 trong ca này. inactive có thể là kết quả bình thường của chương trình hữu hạn; cần đối chiếu thiết kế daemon/tác vụ và Result.
2. Không. Dừng chủ động bằng systemctl stop là ngoại lệ đối với auto-restart. always không có nghĩa là bỏ qua yêu cầu dừng của quản trị viên.
3. Không. Bộ giới hạn kiểm soát lượt start, gồm yêu cầu thủ công và tự động, không phân tích số dòng ERROR trong log.
4. Hết cửa sổ chỉ cho phép xét một yêu cầu start mới, không tự sinh yêu cầu. reset-failed xóa trạng thái/bộ đếm liên quan, không sửa nguyên nhân và không tự chạy chương trình.
5. Không. Type=exec xác nhận bước exec thành công. Readiness nghiệp vụ cần cơ chế hoặc phép kiểm tra phù hợp.
6. Đặt TimeoutStartSec rõ cho startup của oneshot. Không dùng RuntimeMaxSec để suy ra giới hạn cho giai đoạn oneshot đó.
7. Không. SIGKILL không thể bắt hay bỏ qua; cần xử lý TERM và hoàn tất việc dừng trước khi hết ngân sách.
8. Không. Mỗi invocation mới có thể được cấp một thời lượng runtime mới; cả vòng đời còn phụ thuộc restart policy và giới hạn start.
9. Xác minh đường dẫn, quyền file/thư mục và tài khoản service trước. Bộ giới hạn đang phản ứng với lỗi lặp, không tạo ra permission denied.
10. Xem phiên bản systemd thực cài, man trên máy, ghi chú phiên bản và kết quả verify. Kiểm tra cả vị trí directive trong section; không chỉ dựa vào tên bản Ubuntu.

## 18. Tiêu chí hoàn thành

Người học hoàn thành khi có thể:

- Chọn restart policy theo cách ứng dụng định nghĩa thành công/lỗi, và giải thích ngoại lệ dừng thủ công.
- Phân biệt thời gian nghỉ giữa hai lần chạy, thời gian startup, thời gian shutdown và cửa sổ giới hạn start.
- Đọc được cấu hình hiệu lực, trạng thái, Result, thông tin kết thúc tiến trình và log của từng ca.
- Chứng minh được các tình huống thực hành bằng bằng chứng, không chỉ bằng một exit code hoặc một dòng status.
- Sửa nguyên nhân trước khi mở retry lại, nhận biết giới hạn của reset-failed và việc chờ hết cửa sổ.
- Kết thúc thực hành với cả ba unit đã dừng, không enable và không còn tiến trình lab.

Các tài liệu tham chiếu theo directive: [restart và timeout của service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html), [giới hạn start của unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html), [tín hiệu và phạm vi dừng tiến trình](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html), [thao tác và truy vấn bằng systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html). Tài liệu latest có thể mô tả tính năng mới hơn bản Ubuntu đang dùng; luôn đối chiếu man và phiên bản tại máy thực hành.
