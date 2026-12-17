# Theo dõi log thời gian thực và liên kết với trạng thái dịch vụ

## Mục tiêu và môi trường

Trong chương **Nhật ký hệ thống** của module `OPERATING_SYSTEM_LINUX`, bài này hướng dẫn quan sát một dịch vụ trên Ubuntu bằng hai nguồn bằng chứng: log và trạng thái systemd. Sau bài học, bạn có thể mở luồng log trực tiếp, xác định lần chạy gây lỗi và kiểm tra lại sau khi khắc phục.

Thực hành trên máy ảo Ubuntu 22.04/24.04 LTS dùng systemd, có hai cửa sổ terminal và quyền `sudo`. Không áp dụng nguyên xi trong container không chạy systemd. Các lệnh thay đổi hệ thống bên dưới chỉ dành cho unit thử nghiệm `log-follow-lab.service`, không dùng để tùy tiện khởi động lại dịch vụ thật.

## 1. Log kể diễn biến, trạng thái cho biết hiện tại

Một thông báo lỗi có thể thuộc lần chạy trước. Ngược lại, dịch vụ đang chạy vẫn có thể trả kết quả sai. Khi điều tra, hãy hỏi đồng thời:

- **Đã xảy ra gì?** Đọc log quanh thời điểm sự cố.
- **Hiện giờ ra sao?** Đọc trạng thái và thông tin tiến trình.
- **Có đúng lần chạy không?** Đối chiếu thời điểm và mã lần chạy.

`systemctl status` là ảnh chụp trạng thái kèm một số dòng log gần nhất, không phải màn hình tự cập nhật. `journalctl -f` tiếp tục in bản ghi mới. Không dùng vài dòng cuối của `status` thay cho toàn bộ diễn biến. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html), [tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

## 2. Mở luồng log đúng phạm vi

Với một unit đã biết tên, mẫu lệnh theo dõi là:

```bash
sudo journalctl -b -u ten-dich-vu.service -n 30 -f -o short-iso-precise
```

Thay `ten-dich-vu.service` bằng tên thật, không nhập nguyên chỗ giữ chỗ này.

| Thành phần | Tác dụng |
|---|---|
| `-b` | Chỉ xem lần khởi động hệ điều hành hiện tại |
| `-u ...` | Chọn log liên quan đến unit |
| `-n 30` | In 30 bản ghi gần nhất trước khi theo dõi tiếp |
| `-f` | Chờ và in bản ghi mới |
| `-o short-iso-precise` | Hiển thị thời gian có ngày, múi giờ và phần giây chi tiết |

Dùng `-n 0 -f` nếu chỉ muốn quan sát bản ghi mới từ lúc mở lệnh. Nhấn `Ctrl+C` để ngừng theo dõi; thao tác này không dừng dịch vụ. [Các tùy chọn journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Không lọc mức lỗi ngay từ đầu: bạn cần cả các dòng trước và sau lỗi để dựng diễn biến. Cũng đừng mặc định mọi ứng dụng đều ghi vào journal. Journald có thể nhận stdout/stderr của service; đích ghi thực tế chịu ảnh hưởng bởi cấu hình unit và ứng dụng. [Cơ chế thu thập log của journald](https://www.freedesktop.org/software/systemd/man/latest/systemd-journald.service.html).

## 3. Đọc trạng thái bên cạnh log

Ở terminal thứ hai:

```bash
systemctl --no-pager --full status ten-dich-vu.service
systemctl show ten-dich-vu.service \
  -p ActiveState -p SubState -p MainPID -p Result \
  -p ExecMainCode -p ExecMainStatus -p InvocationID
```

`show` trả về các thuộc tính dạng `Tên=Giá trị`, thích hợp để lưu hoặc xử lý bằng script. `status` thuận tiện cho người đọc. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

| Thuộc tính | Cách sử dụng khi đối chiếu |
|---|---|
| `ActiveState`, `SubState` | Trạng thái tổng quát và chi tiết của unit |
| `MainPID` | PID chính hiện tại; `0` nghĩa là hiện không có PID chính |
| `Result` | Kết quả thực thi, chẳng hạn `exit-code`, `signal`, `timeout` |
| `ExecMainCode`, `ExecMainStatus` | Đọc cùng nhau để phân biệt thoát có mã trả về với bị kết thúc bởi tín hiệu |
| `InvocationID` | Mã để nhận diện một chu kỳ chạy của unit |

Thông tin `ExecMain...` có thể phản ánh lần chạy gần nhất, không chứng minh tiến trình đó còn tồn tại. [Các thuộc tính runtime của systemd](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html).

`active` không thay thế kiểm tra chức năng. Đặc biệt, `Type=exec` chỉ xác nhận chương trình chính đã được thực thi, chưa xác nhận ứng dụng sẵn sàng phục vụ. Một unit `oneshot` hoàn thành công việc rồi dừng cũng không nhất thiết là lỗi. [Các loại service và hành vi khởi động](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

## 4. Ví dụ xuyên suốt: từ đang chạy đến lỗi rồi phục hồi

### 4.1. Tạo unit thử nghiệm

**Tình huống:** một chương trình ghi thông báo bắt đầu, chờ 20 giây rồi cố ý thoát với mã `7`. Bạn cần chứng minh lần chạy nào thất bại, sau đó đổi sang chương trình phát nhịp đều.

Trước hết kiểm tra tên unit:

```bash
systemctl cat log-follow-lab.service
```

Nếu lệnh hiển thị một unit có sẵn, dừng bài thực hành này để tránh ghi đè. Chỉ tiếp tục khi thông báo không tìm thấy unit và đường dẫn `/etc/systemd/system/log-follow-lab.service` chưa tồn tại.

```bash
sudo tee /etc/systemd/system/log-follow-lab.service >/dev/null <<'EOF'
[Unit]
Description=Lab correlating live logs with service state

[Service]
Type=exec
User=nobody
Group=nogroup
ExecStart=/bin/sh -c 'echo "LAB: started"; sleep 20; echo "LAB: simulated failure" >&2; exit 7'
Restart=no
StandardOutput=journal
StandardError=journal
EOF

sudo systemctl daemon-reload
```

Bài dùng tài khoản không đặc quyền có sẵn trên Ubuntu, không mở cổng mạng và không bật tự khởi động cùng máy. Đây là unit minh họa, không phải mẫu triển khai production.

`StandardOutput=journal` và `StandardError=journal` đưa hai luồng đầu ra vào journal. Ghi vào stderr không tự động biến nội dung thành mức ưu tiên `err`; vì vậy đừng kỳ vọng bộ lọc `-p err` giữ lại mọi câu có chữ “failure”. [Cấu hình đầu ra và mức log của systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

### 4.2. Mở theo dõi trước khi khởi động

**Terminal A**, chạy và để nguyên cửa sổ này:

```bash
sudo journalctl -b -u log-follow-lab.service -n 0 -f -o short-iso-precise
```

**Terminal B**, thực hiện ngay các lệnh sau:

```bash
sudo systemctl start log-follow-lab.service
failed_id=$(systemctl show log-follow-lab.service -p InvocationID --value)
printf 'ID cua lan chay thu nhat: %s\n' "$failed_id"
systemctl --no-pager --full status log-follow-lab.service
```

Nếu chụp trong khoảng chờ 20 giây, bạn sẽ thấy `active (running)`. Sau đó:

```bash
sleep 22
systemctl --no-pager --full status log-follow-lab.service
systemctl show log-follow-lab.service \
  -p ActiveState -p SubState -p MainPID -p Result \
  -p ExecMainCode -p ExecMainStatus
```

Với unit nguyên trạng, các giá trị cần đối chiếu là:

```text
ActiveState=failed
SubState=failed
MainPID=0
Result=exit-code
ExecMainStatus=7
```

Thứ tự thuộc tính có thể khác. `status` còn cho biết tiến trình `code=exited` và mã `7`; lệnh `status` có thể trả mã kết thúc khác `0` khi unit thất bại. Đó không phải lỗi của công cụ xem trạng thái.

Terminal A dự kiến có chuỗi sự kiện tương đương:

```text
LAB: started
LAB: simulated failure
... Main process exited, code=exited, status=7/...
... Failed with result 'exit-code'.
```

Đây là **đầu ra minh họa**, không phải bản ghi đã chạy trên máy của bạn. Thời gian, PID, hậu tố tên mã lỗi và câu chữ phụ thuộc phiên bản. Trong lab, mã `7` là lựa chọn cố ý của script; không suy từ hậu tố hiển thị rằng có lỗi mạng hay lỗi phần cứng.

**Kết luận của lần chạy thứ nhất:** log ứng dụng báo thất bại ngay trước khi systemd ghi nhận tiến trình thoát; trạng thái sau đó là `failed`, kết quả `exit-code`, mã thoát `7`. Dòng `LAB: started` trước đó không chứng minh dịch vụ vẫn còn chạy.

### 4.3. Phục hồi và kiểm tra lại

Giữ Terminal A tiếp tục theo dõi. Ở Terminal B, mở đúng file lab:

```bash
sudoedit /etc/systemd/system/log-follow-lab.service
```

Thay **duy nhất dòng `ExecStart=`** bằng:

```ini
ExecStart=/bin/sh -c 'echo "LAB: ready"; while :; do echo "LAB: heartbeat"; sleep 5; done'
```

Sau đó:

```bash
sudo systemctl daemon-reload
sudo systemctl start log-follow-lab.service
new_id=$(systemctl show log-follow-lab.service -p InvocationID --value)
printf 'ID cu: %s\nID moi: %s\n' "$failed_id" "$new_id"
sleep 12
systemctl --no-pager --full status log-follow-lab.service
```

Đối chiếu đủ ba dấu hiệu:

1. Trạng thái là `active (running)` ở lần kiểm tra mới.
2. Terminal A xuất hiện `LAB: ready` và nhiều dòng `LAB: heartbeat` mới, cách nhau khoảng 5 giây.
3. `new_id` khác `failed_id` và cả hai không rỗng.

Trong lab, các dấu hiệu này đáp ứng yêu cầu phát nhịp. Với dịch vụ thật, cần thêm phép thử chức năng riêng, chẳng hạn một yêu cầu HTTP được cho phép, thay vì chỉ kiểm tra tiến trình.

`daemon-reload` nạp lại định nghĩa unit; nó không tự khởi động lại ứng dụng. Sau khi đổi dòng thực thi của unit lab, cần một lần chạy mới như trên. Không lẫn thao tác này với `reload` cấu hình nội bộ của ứng dụng. [Các thao tác systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 5. Tách log của lần chạy cũ khỏi lần chạy mới

Ở **cùng Terminal B**, biến `failed_id` vẫn giữ mã đã chụp. Nếu mã không rỗng, xem log ứng dụng của lần lỗi:

```bash
if [ -n "$failed_id" ]; then
  sudo journalctl -b "_SYSTEMD_INVOCATION_ID=$failed_id" \
    -o short-iso-precise --no-pager
fi
```

`_SYSTEMD_INVOCATION_ID` gắn bản ghi với chu kỳ chạy của unit. Thông báo do systemd manager ghi về unit có thể dùng trường khác, nên truy vấn trên không bảo đảm chứa mọi dòng vòng đời. Để xem cả bối cảnh, đối chiếu thêm truy vấn theo unit và khoảng thời gian. [Các trường journal của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.journal-fields.html).

```bash
sudo journalctl -b -u log-follow-lab.service \
  --since '-5 min' -o short-iso-precise --no-pager
```

Mở rộng khoảng thời gian nếu bạn làm lab lâu hơn. Bộ lọc theo unit tiếp tục hữu ích qua nhiều lần chạy; bộ lọc một invocation chỉ dành cho chu kỳ đó.

## 6. Khi cửa sổ theo dõi không có log mới

Đừng lập tức kết luận dịch vụ đã chết. Kiểm tra theo thứ tự:

1. Chụp lại `status`: ứng dụng còn chạy, đang chờ hay đã thất bại?
2. Bỏ các bộ lọc quá hẹp, nhất là mức ưu tiên hoặc mã lần chạy cũ.
3. Dùng `sudo` nếu tài khoản không đủ quyền đọc journal hệ thống. Không mở rộng quyền đọc log cho mọi người để chữa nhanh.
4. Xem định nghĩa unit và đích ghi log, chỉ đọc các chi tiết cần thiết:

```bash
systemctl cat log-follow-lab.service
systemctl show log-follow-lab.service -p StandardOutput -p StandardError
```

Ứng dụng có thể đang im lặng, chưa đẩy dữ liệu ra luồng ghi, hoặc ghi vào file riêng. Journald tách dữ liệu luồng thành bản ghi theo dấu xuống dòng hoặc NUL; việc chưa thấy bản ghi không tự chứng minh không có hoạt động. [Cách journald xử lý luồng](https://www.freedesktop.org/software/systemd/man/latest/systemd-journald.service.html).

Nếu journal báo đã bỏ bớt thông điệp, kiểm tra giới hạn tốc độ ghi. Cấu hình lưu trữ và giới hạn có thể làm bằng chứng không đầy đủ; không tắt toàn bộ giới hạn trong production chỉ để tiện xem. [Thiết lập lưu trữ và rate limit](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

## 7. Lưu bằng chứng và dọn lab

Trước khi khởi động lại một dịch vụ đang lỗi, nên lưu đoạn log liên quan và trạng thái hiện tại. Sau restart, thông tin runtime có thể thuộc lần chạy mới. Với lab, có thể xuất đoạn gần đây vào file riêng tư:

```bash
(umask 077
 sudo journalctl -b -u log-follow-lab.service \
   --since '-10 min' -o short-iso-precise --no-pager > log-follow-lab.txt
)
```

Kiểm tra nội dung trước khi chia sẻ, đặc biệt với log thật có thể chứa địa chỉ, mã truy cập hoặc dữ liệu cá nhân. Không xóa hay vacuum journal để “làm sạch” màn hình chẩn đoán.

Dọn đúng tài nguyên đã tạo; không chạy các lệnh này với tên dịch vụ thật:

```bash
sudo systemctl stop log-follow-lab.service
sudo rm -- /etc/systemd/system/log-follow-lab.service
sudo systemctl daemon-reload
```

Các bản ghi lab đã lưu có thể còn trong journal; xóa unit không có nghĩa là xóa lịch sử log.

## Tự đối chiếu

- Sau lần lỗi, bạn tìm được thông báo ứng dụng, thông báo systemd và mã thoát `7` không?
- Sau phục hồi, những dòng lỗi cũ có còn chứng minh dịch vụ hiện đang lỗi không? **Không**; cần đối chiếu thời điểm, trạng thái mới và lần chạy.
- Nhấn `Ctrl+C` trong Terminal A có dừng dịch vụ không? **Không**; chỉ dừng lệnh theo dõi.
- Thấy `active (running)` đã đủ xác nhận một website phục vụ đúng chưa? **Chưa**; cần phép thử chức năng phù hợp.

Nguyên tắc cốt lõi: **cùng unit, đúng thời điểm, đúng lần chạy; kiểm tra trạng thái và chức năng sau mỗi thay đổi**.

