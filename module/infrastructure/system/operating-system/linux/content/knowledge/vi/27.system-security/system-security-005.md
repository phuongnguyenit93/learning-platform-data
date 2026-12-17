# Đọc trạng thái AppArmor và phân biệt enforce với complain

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Đọc kết quả `aa-status` theo ba lớp: cơ chế AppArmor, profile đã nạp và tiến trình thực tế.
- Giải thích đúng `enforce`, `complain` và `unconfined`.
- Đối chiếu nhãn của một PID với bản ghi AppArmor khi chẩn đoán lỗi truy cập.
- Viết kết luận có bằng chứng thay vì chỉ nói “AppArmor đã bật”.

Môi trường thực hành là máy Ubuntu do bạn quản trị, ưu tiên máy ảo Ubuntu LTS. Cần biết terminal, PID, quyền tệp và `sudo`. Bài thuộc phần **Bảo mật hệ thống**, tập trung quan sát và chẩn đoán, không thay profile, chuyển chế độ hay tắt cơ chế bảo vệ. Tên chương trình, PID và bản ghi có chữ “giả lập” chỉ là dữ liệu học tập.

## 1. AppArmor kiểm soát điều gì?

AppArmor là một cơ chế kiểm soát truy cập bắt buộc, thường viết tắt là MAC, trong nhân Linux. Nó giới hạn thao tác của ứng dụng bằng **profile**, tức chính sách bảo mật gắn với quá trình thực thi. Đây là lớp bổ sung cho quyền Unix truyền thống, không phải phần thay thế `chmod` hay chủ sở hữu tệp. [Kiến trúc AppArmor của Ubuntu](https://documentation.ubuntu.com/security/security-features/privilege-restriction/apparmor/)

Ví dụ: tài khoản chạy chương trình có quyền đọc thư mục báo cáo, nhưng profile của chương trình chỉ cho đọc một phần dữ liệu. Việc tài khoản đọc được tệp bằng một công cụ khác chưa chứng minh chương trình cũng đọc được tệp đó.

Ở chiều ngược lại, một quy tắc cho phép trong AppArmor không tự cấp thêm quyền mà DAC đang từ chối. Chuyển sang `complain` cũng không sửa quyền Unix, ACL hoặc hệ thống tệp chỉ đọc. [Nguyên tắc quyền trong AppArmor](https://apparmor-documentation-c38b15.gitlab.io/documentation/getting-started/rules-basics/)

Khi gặp `Permission denied`, hãy đặt câu hỏi: **tiến trình nào, thao tác nào, tài nguyên nào, và lớp kiểm soát nào đã từ chối?**

## 2. Enforce và complain khác nhau thế nào?

Hai chế độ này là thuộc tính của **từng profile**, không phải một công tắc duy nhất áp dụng đồng loạt cho mọi ứng dụng.

| Tình huống thuộc phạm vi profile thông thường | Enforce | Complain |
|---|---|---|
| Thao tác được quy tắc cho phép | AppArmor cho qua | AppArmor cho qua |
| Thao tác thiếu quyền cho phép trong profile | AppArmor chặn | AppArmor thường cho qua và ghi nhận vi phạm |
| Thao tác khớp quy tắc từ chối tường minh `deny` | Bị từ chối | Quy tắc `deny` vẫn có hiệu lực |
| Mục đích chính | Áp dụng chính sách bảo vệ | Thu thập hành vi khi phát triển, kiểm thử profile |

`Complain` không phải mức bảo vệ tương đương `enforce`. Ngoại lệ `deny` cũng có nghĩa là không được diễn giải nó thành “mọi thao tác đều thành công”. [Hành vi được mô tả trong aa-complain(8)](https://manpages.ubuntu.com/manpages/noble/man8/aa-complain.8.html)

Ví dụ tư duy: một chương trình cần đọc `/srv/reports/input.csv` nhưng profile chưa cho phép đường dẫn này. Nếu các lớp quyền khác cho phép:

- Với `enforce`, yêu cầu đọc bị AppArmor từ chối.
- Với `complain`, yêu cầu thiếu quyền có thể được cho qua và ghi vào log.
- Nếu tệp không tồn tại, cả hai trường hợp vẫn có thể thất bại vì nguyên nhân khác.

Không dùng việc “chương trình chạy được” làm bằng chứng rằng profile đang bảo vệ đúng. Chương trình có thể chỉ mới thực hiện những thao tác chưa bị giới hạn hoặc đang chạy dưới một nhãn khác.

### Unconfined không đồng nghĩa với complain

`Unconfined` cho biết tiến trình không bị một profile hạn chế thông thường ràng buộc trong ngữ cảnh đang quan sát. `Complain` vẫn gắn với profile và có cơ chế ghi nhận vi phạm của profile đó. Đừng gộp hai trạng thái này thành một cột “được bảo vệ”.

Nhãn không bị ràng buộc cũng không nói rằng DAC, tường lửa hay mọi cơ chế bảo mật khác đã mất tác dụng.

## 3. Đọc trạng thái theo ba lớp

### Lớp 1: cơ chế có khả dụng không?

Chạy trong terminal trên máy cần kiểm tra:

```bash
sudo aa-status
```

`aa-status` báo trạng thái hiện tại, mặc định là bản chi tiết. Cần quyền quản trị để đọc đầy đủ chính sách. Thông báo thiếu quyền không có nghĩa AppArmor đã tắt. [aa-status(8)](https://manpages.ubuntu.com/manpages/noble/man8/aa-status.8.html)

Nếu lệnh không được tìm thấy, chỉ kết luận rằng công cụ chưa khả dụng trong môi trường shell hiện tại. Không suy ra trạng thái nhân từ lỗi `command not found`. Nếu đang ở container, cần ghi rõ phạm vi quan sát; kết quả bên trong container chưa đủ để kết luận về toàn bộ máy chủ.

### Lớp 2: profile nào đã nạp, ở chế độ nào?

Đọc các nhóm `profiles` và tên profile bên dưới. Có profile trên đĩa chưa đồng nghĩa profile ấy đang được nhân sử dụng.

### Lớp 3: tiến trình đang chạy có nhãn nào?

Đọc phần `processes`, sau đó kiểm tra PID của dịch vụ quan trọng. Một profile có thể được nạp nhưng không có tiến trình nào sử dụng ở thời điểm kiểm tra. Một profile cũng có thể áp dụng cho nhiều tiến trình. Vì vậy, không so số profile với số tiến trình theo quan hệ một-một.

Ba lớp trả lời ba câu khác nhau:

| Lớp quan sát | Câu hỏi cần trả lời |
|---|---|
| Cơ chế | Máy có cho quan sát AppArmor đang hoạt động không? |
| Chính sách | Profile cần kiểm tra đã nạp và nằm ở nhóm nào? |
| Thực thi | PID phục vụ công việc đang mang nhãn gì? |

## 4. Giải thích một kết quả giả lập

Trích đoạn dưới đây được tạo để luyện đọc, không phải kết quả mặc định của Ubuntu:

```text
apparmor module is loaded.
4 profiles are loaded.
3 profiles are in enforce mode.
   lab.report-agent
   lab.backup-reader
   lab.log-reader
1 profiles are in complain mode.
   lab.preview-agent
2 processes have profiles defined.
1 processes are in enforce mode.
   lab.report-agent (2460)
1 processes are in complain mode.
   lab.preview-agent (2468)
```

Cách đọc:

1. Có bốn profile được nạp trong dữ liệu giả lập.
2. Ba profile đang enforce, một profile complain.
3. PID 2460 là đối tượng cần kiểm tra tiếp nếu đang chẩn đoán `report-agent`.
4. `backup-reader` và `log-reader` không xuất hiện trong trích đoạn tiến trình. Không được tự suy ra rằng dịch vụ tương ứng đang hỏng.
5. Trích đoạn không chứng minh mọi tiến trình của máy đều được bảo vệ.

Số lượng, cách trình bày và các nhóm trạng thái có thể khác giữa phiên bản. Một số bản còn báo `kill`, `prompt`, `unconfined` hoặc chế độ hỗn hợp của profile xếp chồng. Không ép mọi dòng lạ vào hai nhóm enforce/complain. Tra `man aa-status` trên chính máy đang vận hành. [Các tùy chọn trạng thái của aa-status](https://manpages.ubuntu.com/manpages/noble/man8/aa-status.8.html)

### Không dùng một con số làm điểm an toàn

“Có nhiều profile enforce” chưa đủ để đánh giá máy chủ. Hãy chọn dịch vụ cần bảo vệ trước, rồi tìm bằng chứng về đúng dịch vụ đó. Một máy chủ có ít profile nhưng bảo vệ đúng các dịch vụ nhạy cảm khác với máy có nhiều profile nhưng dịch vụ quan trọng vẫn không bị ràng buộc.

## 5. Kiểm tra nhãn của một PID

Dùng PID thực tế của tiến trình cần xem. Ví dụ dưới đây giả sử PID là 2460; phải thay trước khi chạy:

```bash
pid=2460
ps -p "$pid" -o pid,comm

if [ -e "/proc/$pid/attr/apparmor/current" ]; then
    sudo cat "/proc/$pid/attr/apparmor/current"
else
    sudo cat "/proc/$pid/attr/current"
fi
```

Giao diện riêng `attr/apparmor/current` được ưu tiên khi có; giao diện cũ `attr/current` có thể thuộc LSM khác trên hệ thống xếp chồng nhiều cơ chế bảo mật. [Ghi chú giao diện nhân trong mã nguồn libapparmor](https://gitlab.com/apparmor/apparmor/-/blob/v3.0.3/libraries/libapparmor/src/kernel.c)

Những kết quả đơn giản có thể gặp:

```text
lab.report-agent (enforce)
```

```text
lab.preview-agent (complain)
```

```text
unconfined
```

Đây là ví dụ minh họa cách đọc nhãn, không phải ba dòng cùng xuất hiện cho một PID. Nội dung gồm tên profile và có thể kèm chế độ. [Giao diện đọc nhãn tiến trình của AppArmor](https://gitlab.com/apparmor/apparmor/-/blob/apparmor-4.0/parser/techdoc.tex)

Lưu ý khi kiểm tra:

- Chọn đúng tiến trình làm công việc, không chỉ shell dùng để khởi chạy nó.
- Dịch vụ có nhiều worker cần kiểm tra các PID liên quan, không lấy một PID đại diện cho tất cả.
- Nếu PID đã kết thúc, đọc `/proc` có thể lỗi. Xác định lại tiến trình, không coi lỗi đó là kết luận về AppArmor.
- Ghi lại thời điểm kiểm tra vì PID và trạng thái có thể thay đổi.

### Vì sao file profile và tiến trình có thể không khớp?

Profile thường được gắn khi chương trình thực hiện `exec`. Việc nạp profile mới không tự làm một tiến trình đang chạy không bị ràng buộc trở thành tiến trình được bảo vệ. Ngược lại, thay thế một profile đã gắn có thể tác động ngay tới tiến trình đang dùng nó. [Vòng đời áp dụng profile trong apparmor(7)](https://apparmor-documentation-c38b15.gitlab.io/documentation/manpages/manpage_apparmor.7/)

Vì vậy, một cuộc kiểm tra sau triển khai phải xem cả chính sách đã nạp lẫn nhãn của tiến trình phục vụ thật. Bài này không yêu cầu khởi động lại dịch vụ. Nếu phát hiện không khớp, ghi nhận bằng chứng và xử lý theo kế hoạch thay đổi được phê duyệt.

## 6. Đừng nhầm trạng thái systemd với mức bảo vệ của ứng dụng

Hai lệnh đọc bổ sung:

```bash
systemctl status apparmor.service --no-pager
sudo journalctl -b -u apparmor.service --no-pager
```

Unit AppArmor tham gia nạp chính sách. Trạng thái unit giúp chẩn đoán quá trình nạp nhưng không xác nhận profile của từng PID. Cách nạp còn có thể có chính sách sớm do systemd xử lý. [AppArmor và systemd trên Ubuntu](https://documentation.ubuntu.com/security/security-features/privilege-restriction/apparmor/)

Cách dùng bằng chứng:

- Unit báo thành công, nhưng PID cần kiểm tra là `unconfined`: chưa đạt bằng chứng bảo vệ cho PID đó.
- Unit báo lỗi nạp: đọc thông báo lỗi, sau đó kiểm tra lại chính sách thực tế. Không tự suy ra tất cả profile đều đã biến mất.
- Chỉ có ảnh chụp `systemctl status`: yêu cầu bổ sung `aa-status` và nhãn PID trước khi kết luận.

Không chạy lệnh dừng, gỡ profile hoặc chuyển chế độ chỉ để hoàn thành bài kiểm tra đọc trạng thái.

## 7. Đối chiếu log với enforce và complain

### 7.1. Tìm sự kiện trong đúng khoảng thời gian

Trước tiên xem kernel log của lần khởi động hiện tại, giới hạn 30 phút gần nhất:

```bash
sudo journalctl -k -b --since "30 minutes ago" --no-pager | grep -F 'apparmor='
```

`-k` lọc thông điệp nhân, `-b` chọn lần khởi động hiện tại, `--since` giới hạn thời gian và `--no-pager` in trực tiếp. [Tài liệu journalctl của systemd](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

Nếu không có kết quả, kiểm tra cả journal rộng hơn trong cùng khoảng thời gian:

```bash
sudo journalctl -b --since "30 minutes ago" --no-pager | grep -F 'apparmor='
```

Đường đi của audit phụ thuộc cấu hình. Máy dùng auditd có thể lưu sự kiện tại `/var/log/audit/audit.log`; một số hệ thống đưa vào syslog. Chỉ đọc nguồn thực sự được cấu hình trên máy. [Vị trí và cấu trúc bản ghi trong hướng dẫn Ubuntu](https://ubuntu.com/server/docs/how-to/security/apparmor/#checking-and-debugging-denies)

Không chỉ lọc `DENIED`: làm vậy dễ bỏ sót sự kiện vi phạm được cho qua khi profile ở complain.

### 7.2. Đọc các trường thay vì chỉ nhìn từ DENIED

Hai trích đoạn **giả lập**, đã bỏ tiền tố thời gian và audit ID:

```text
apparmor="DENIED" operation="open" profile="lab.report-agent" name="/srv/reports/archive.csv" pid=2460 comm="report-agent" requested_mask="r" denied_mask="r"
```

```text
apparmor="ALLOWED" operation="open" profile="lab.preview-agent" name="/srv/reports/draft.csv" pid=2468 comm="preview-agent" requested_mask="r" denied_mask="r"
```

Ở bản ghi complain điển hình, vi phạm được ghi bằng `ALLOWED`. Trường `denied_mask` vẫn có thể xuất hiện để mô tả quyền không được chính sách cho phép; không được đọc riêng tên trường này để kết luận thao tác đã bị chặn. [Ví dụ audit trong apparmor(7)](https://apparmor-documentation-c38b15.gitlab.io/documentation/manpages/manpage_apparmor.7/)

Với các bản ghi giả lập trên, hãy đặt câu hỏi:

| Trường | Câu hỏi |
|---|---|
| `profile` | Chính sách nào được nhắc tới? |
| `pid`, `comm` | Sự kiện thuộc tiến trình nào? |
| `operation` | Tiến trình cố làm gì? |
| `name` | Đường dẫn tài nguyên nào liên quan? |
| `requested_mask` | Tiến trình yêu cầu quyền nào? |
| `denied_mask` | Phần quyền nào không được chính sách cho phép? |

Suy luận từ ví dụ thứ nhất: PID 2460 có một yêu cầu đọc bị AppArmor từ chối tại thời điểm ghi log. Chưa đủ dữ kiện để nói toàn bộ chương trình thất bại, hoặc mọi lỗi của chương trình đều do AppArmor.

Suy luận từ ví dụ thứ hai: có một yêu cầu thiếu quyền được AppArmor cho qua theo hành vi complain. Chưa đủ dữ kiện để nói thao tác cuối cùng thành công, vì lớp khác vẫn có thể từ chối.

### 7.3. Không có log không chứng minh không có vấn đề

Quy tắc `deny` tường minh thường làm im lặng bản ghi từ chối mặc định. Ngoài ra, hệ thống có thể bỏ bản ghi do giới hạn tốc độ, đệm log hoặc cấu hình thu thập. [Các giới hạn quan sát được nêu trong hướng dẫn chẩn đoán AppArmor](https://apparmor-documentation-c38b15.gitlab.io/documentation/getting-started/troubleshooting/)

Trước khi kết luận, kiểm tra đúng máy, đúng lần khởi động, khoảng thời gian, PID và nguồn log. Không cần thay thiết lập audit toàn cục để thực hiện bài đọc trạng thái này.

## 8. Quy trình chẩn đoán an toàn

Khi ứng dụng báo lỗi truy cập:

1. **Ghi triệu chứng:** tên dịch vụ, thời điểm, thao tác hợp lệ đang thực hiện và tài nguyên liên quan. Không sao chép bí mật từ dữ liệu ứng dụng.
2. **Xác định tiến trình:** lấy PID thực tế, không đoán theo tên gói.
3. **Chụp trạng thái:** chạy `sudo aa-status`, ghi profile và chế độ liên quan.
4. **Đọc nhãn PID:** xác nhận tiến trình có thực sự dùng profile đó không.
5. **Tìm sự kiện tương ứng:** đối chiếu profile, thời gian, PID, đường dẫn và thao tác.
6. **Phân loại bằng chứng:** AppArmor từ chối; có dấu hiệu complain; không khớp profile/PID; hoặc chưa đủ dữ kiện.
7. **Lập bước xử lý:** nếu là nhu cầu hợp lệ, chuyển cho người quản lý chính sách đánh giá quyền tối thiểu. Nếu là truy cập không mong muốn, giữ bằng chứng và điều tra ứng dụng.

Không tự biến mọi bản ghi bị từ chối thành quy tắc cho phép. Một lần từ chối có thể là chính sách đang làm đúng nhiệm vụ.

Mẫu ghi nhận ngắn:

```text
Máy/phạm vi kiểm tra:
Thời điểm:
Dịch vụ và PID:
Profile từ aa-status:
Nhãn đọc từ /proc:
Sự kiện tương ứng:
Điều đã xác nhận:
Điều chưa xác nhận:
Bước xử lý tiếp theo:
```

Một kết luận tốt là: “PID 2460 mang nhãn lab.report-agent (enforce). Log cùng khoảng kiểm tra có DENIED cho yêu cầu đọc archive.csv. Cần xác minh đây có phải dữ liệu hợp lệ của dịch vụ không.”

Tránh kết luận: “AppArmor bật nên máy an toàn” hoặc “đổi sang complain là sửa xong”.

## 9. Thực hành chỉ đọc

### Nhiệm vụ trên máy lab

1. Ghi phiên bản Ubuntu và thời điểm kiểm tra.
2. Chạy `sudo aa-status`, tìm ít nhất một tên profile trong kết quả.
3. Nếu có tiến trình liên quan đang chạy, ghi PID và đọc nhãn từ `/proc`.
4. Xem journal trong khoảng thời gian phù hợp.
5. Hoàn thành mẫu ghi nhận ở mục 8.

Nếu không có profile complain hoặc không có sự kiện AppArmor, ghi đúng điều đó. Không tạo vi phạm, chuyển chế độ hoặc mở ứng dụng nhạy cảm chỉ để có dữ liệu minh họa.

**Tiêu chí hoàn thành:** báo cáo phải phân biệt điều quan sát trực tiếp với điều chưa đủ bằng chứng; không yêu cầu máy lab có cùng số profile như ví dụ.

### Bài tập suy luận

Cho ba quan sát độc lập:

- **A:** `aa-status` có profile `lab.report-agent` trong nhóm enforce; chưa kiểm tra PID.
- **B:** PID 2468 có nhãn `lab.preview-agent (complain)`; ứng dụng báo `Permission denied`.
- **C:** dịch vụ AppArmor báo nạp thành công; PID của dịch vụ cần bảo vệ trả về `unconfined`.

Hãy trả lời cho mỗi quan sát:

1. Điều gì đã được xác nhận?
2. Kết luận nào sẽ vượt quá dữ kiện?
3. Bước kiểm tra chỉ đọc tiếp theo là gì?

### Tự đối chiếu

- **A:** xác nhận profile đã nạp ở enforce. Chưa xác nhận tiến trình phục vụ đang dùng profile. Bước tiếp theo là xác định PID và đọc nhãn.
- **B:** xác nhận nhãn complain tại thời điểm kiểm tra. Chưa biết lỗi do DAC, explicit deny hay nguyên nhân khác. Đối chiếu sự kiện và quyền của đúng tài nguyên.
- **C:** chưa có bằng chứng profile hạn chế thông thường đang bảo vệ PID đó. Đối chiếu PID thực thi, tên profile dự kiến và chính sách đã nạp; không chuyển chế độ để che mất sai lệch.

## 10. Ghi nhớ

- Đọc trạng thái theo thứ tự **cơ chế → profile → PID → sự kiện**.
- `Enforce` áp dụng giới hạn; `complain` chủ yếu ghi nhận các vi phạm thiếu quyền, không cho mức bảo vệ tương đương.
- `Explicit deny` là ngoại lệ quan trọng khi giải thích complain.
- Profile có trên đĩa, profile đã nạp và tiến trình đang dùng profile là ba dữ kiện khác nhau.
- Trạng thái hiện tại và log lịch sử phải được đối chiếu theo thời điểm.
- Không tắt bảo vệ để thay cho việc xác định nguyên nhân.

### Tra cứu tại máy

```bash
man aa-status
man apparmor
man aa-complain
man journalctl
```

Ưu tiên tài liệu đúng phiên bản công cụ cài trên máy khi tên mục hoặc định dạng đầu ra khác ví dụ.
