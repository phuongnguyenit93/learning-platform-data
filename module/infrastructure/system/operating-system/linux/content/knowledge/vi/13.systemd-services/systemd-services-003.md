# Đọc trạng thái dịch vụ và phân biệt active với enabled

Một dịch vụ có thể đang chạy nhưng không được enable. Một dịch vụ khác đã enable nhưng hiện dừng hoặc khởi động thất bại. Hai trạng thái này trả lời hai câu hỏi khác nhau, nên không thể nhìn một từ “enabled” rồi kết luận dịch vụ đang phục vụ người dùng.

Bài học dùng Ubuntu với systemd để đọc trạng thái unit, phân biệt vòng đời hiện tại với cách unit được gắn vào cơ chế kích hoạt, và xác minh kết quả bằng dữ kiện phù hợp.

Tên dịch vụ và đầu ra vận hành trong ví dụ là giả định. Phần thực hành chỉ tạo một user service riêng chạy `sleep`, không yêu cầu dừng SSH, mạng hoặc dịch vụ hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc những phần quan trọng của `systemctl status`.
- Phân biệt load state, active state, substate và unit-file state.
- Giải thích bốn tổ hợp thường gặp của active/inactive và enabled/disabled.
- Dùng `is-active`, `is-enabled` và `show` theo đúng câu hỏi.
- Hiểu vì sao `active (exited)` có thể là kết quả bình thường.
- Phân biệt disabled với masked, static và những trạng thái unit-file khác.
- Chọn đúng giữa start/stop và enable/disable.
- Kiểm tra trạng thái sau thao tác thay vì suy từ một lệnh đã chạy.
- Nhận ra giới hạn của trạng thái systemd khi đánh giá sức khỏe ứng dụng.

## 1. Hai câu hỏi phải được tách riêng

### Dịch vụ hiện đang ở trạng thái nào?

Đây là câu hỏi về **runtime state**, trạng thái vòng đời mà manager đang quan sát.

Ví dụ:

```text
active (running)
inactive (dead)
failed (Result: exit-code)
activating (start)
```

Các trạng thái này có thể thay đổi khi dịch vụ được khởi động, dừng, hoàn tất, lỗi hoặc restart.

### Unit được gắn vào cơ chế kích hoạt ra sao?

Đây là câu hỏi về **unit-file state**, thường được xem bằng `is-enabled` hoặc `list-unit-files`.

Ví dụ:

```text
enabled
disabled
static
masked
```

Với một service có thông tin cài đặt phù hợp, enable thường tạo các liên kết để unit được kéo vào khi target hoặc cơ chế liên quan được kích hoạt. Nó không tự đồng nghĩa một lần start vừa thành công.

### Ma trận bốn tổ hợp thông dụng

| Trạng thái hiện tại | Unit-file state | Một cách giải thích hợp lệ |
|---|---|---|
| active | enabled | Đang active và có cấu hình enablement |
| active | disabled | Đã được start thủ công hoặc được kích hoạt bằng đường khác |
| inactive | enabled | Đã enable nhưng đang dừng, chưa được kích hoạt hoặc đã hoàn tất |
| inactive | disabled | Hiện không active và không được enable theo thông tin cài đặt đó |

Bảng mô tả hai trục độc lập. Nó chưa bao trùm failed, static, masked hoặc các loại service có vòng đời khác nhau.

Điểm cần nhớ:

```text
active/inactive: manager đang xem vòng đời hiện tại như thế nào?
enabled/disabled: unit-file đang được gắn vào cơ chế kích hoạt ra sao?
```

## 2. Chọn đúng manager và đúng tên unit

### System service và user service là hai phạm vi

Với system manager:

```bash
systemctl status catalog.service --no-pager
```

Với user manager của tài khoản hiện tại:

```bash
systemctl --user status catalog.service --no-pager
```

Cùng một tên có thể được hỏi ở hai phạm vi khác nhau. Không thấy user unit không chứng minh system unit cùng tên không tồn tại, và ngược lại.

Thay đổi ở system manager thường cần quyền quản trị. Các truy vấn đọc cơ bản thường có thể dùng không cần `sudo`, nhưng thông tin log hoặc một số dữ kiện có thể bị giới hạn bởi quyền.

### Xác minh môi trường thật sự có systemd manager phù hợp

Một Ubuntu trong container, môi trường tối giản hoặc cách khởi chạy đặc biệt có thể không có systemd làm PID 1, hoặc không có user manager đang sử dụng được.

Nếu `systemctl` báo không kết nối được manager, trước hết xác định môi trường đang chạy. Không coi lỗi kết nối manager là bằng chứng riêng dịch vụ bị hỏng.

Có thể xem phiên bản:

```bash
systemctl --version
```

Phiên bản giúp đối chiếu tài liệu; nó không tự chứng minh manager đang hoạt động.

### Dùng tên đầy đủ khi học và ghi nhận

Tên kết thúc bằng `.service` cho biết bạn đang hỏi service unit. Việc ghi rõ tên giảm nhầm với socket hoặc timer cùng tiền tố.

Ví dụ:

```text
catalog.service
catalog.socket
catalog.timer
```

Đó là ba unit khác nhau. Một socket active không tự có nghĩa service liên quan đang có daemon active tại mọi thời điểm.

Alias và template còn có thể làm một chương trình xuất hiện dưới nhiều tên hoặc nhiều instance. Khi kết quả bất ngờ, xem tên thật và đường dẫn unit thay vì đổi tên theo suy đoán.

## 3. Đọc systemctl status theo từng lớp

Dùng:

```bash
systemctl status catalog.service --no-pager --full
```

`--no-pager` in trực tiếp; `--full` giúp hạn chế việc rút gọn tên và dòng thông tin.

Ví dụ rút gọn, giả định:

```text
● catalog.service - Catalog API
     Loaded: loaded (/usr/lib/systemd/system/catalog.service; disabled; preset: enabled)
     Active: active (running) since Tue 2026-12-15 09:00:00; 4min ago
   Main PID: 4312 (catalogd)
      Tasks: 8
     Memory: 24.0M
        CPU: 2.100s
     CGroup: /system.slice/catalog.service
             ├─4312 /usr/bin/catalogd
             └─4320 /usr/bin/catalog-worker
```

Đọc lần lượt:

1. Tên unit và mô tả.
2. `Loaded`: định nghĩa unit được manager nạp ra sao.
3. Trạng thái unit-file trong ngoặc của dòng Loaded.
4. `Active` và substate trong ngoặc.
5. PID, cgroup và những tiến trình liên quan.
6. Các dòng log gần nhất nếu có.

Một màu xanh hoặc dấu chấm không thay cho việc đọc những lớp này.

### Dòng Loaded có nhiều dữ kiện khác nhau

Trong ví dụ:

```text
loaded (...; disabled; preset: enabled)
```

Có ba thông tin:

| Thành phần | Cách đọc |
|---|---|
| `loaded` | Định nghĩa unit đã được nạp |
| Đường dẫn | Vị trí định nghĩa chính được hiển thị |
| `disabled` | Trạng thái enablement hiện tại |
| `preset: enabled` | Chính sách preset được báo cáo cho unit |

Preset không phải trạng thái enablement hiện tại. Ví dụ cho thấy chính sách preset có thể đề xuất enabled trong khi unit hiện disabled.

Cũng không suy từ việc tệp chính ở `/usr/lib/systemd/system` rằng không có cấu hình ghi đè. Drop-in hoặc những nguồn cấu hình khác có thể ảnh hưởng.

### Dòng Active cho biết trạng thái cấp cao và substate

```text
active (running)
```

Ở đây:

- `active` là active state cấp cao.
- `running` là substate cụ thể của service.

Trong một unit khác, active có thể đi cùng `exited`. Không bỏ qua phần trong ngoặc rồi áp cùng ý nghĩa cho mọi service.

Danh sách state/substate có thể thay đổi theo phiên bản systemd và loại unit. Xem đúng dữ liệu tại máy; các trạng thái phổ biến không phải một tập cố định vĩnh viễn. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

### PID, cgroup và các con số tài nguyên

| Thông tin | Cách diễn giải phù hợp |
|---|---|
| `Main PID` | Tiến trình chính mà service manager xác định cho lần chạy |
| Cây `CGroup` | Các tiến trình thuộc phạm vi được hiển thị |
| `Tasks` | Số task theo cách hạch toán, có thể bao gồm nhiều luồng |
| `Memory` | Thông tin bộ nhớ được thống kê cho phạm vi unit |
| `CPU` | Thời gian CPU tích lũy được báo cáo, không phải % CPU tức thời |

Main PID không phải danh sách đầy đủ mọi worker. Một giá trị CPU time nhỏ không chứng minh ứng dụng đang khỏe; nó chỉ là một phần thống kê tài nguyên.

### Log trong status chỉ là một phần gần nhất

`status` thường kèm những dòng journal gần đây. Nếu lỗi gốc nằm trước phần cuối này, bạn có thể chưa thấy.

Truy vấn rõ hơn:

```bash
journalctl -u catalog.service -b -n 50 --no-pager
```

`-b` giới hạn trong boot được chọn ở đây là boot hiện tại; `-n 50` lấy một số dòng gần nhất. Khi cần một khoảng khác, chọn thời gian hoặc boot phù hợp.

Không có dòng log trong góc nhìn hiện tại có thể do quyền, lưu trữ journal hoặc khoảng lọc. Không tự kết luận dịch vụ chưa bao giờ chạy.

## 4. Những active state thường gặp

| Active state | Câu hỏi cần đặt |
|---|---|
| `active` | Unit đã đạt trạng thái active theo loại và cấu hình nào? |
| `inactive` | Nó đã dừng, chưa start hay vừa hoàn tất bình thường? |
| `failed` | Thao tác hoặc tiến trình nào lỗi, kết quả và thời điểm là gì? |
| `activating` | Nó đang bắt đầu, chờ readiness hoặc đang trong một nhịp restart? |
| `deactivating` | Nó đang dừng theo quy trình nào và đã chờ bao lâu? |
| `reloading` | Unit active đang thực hiện nạp lại theo cơ chế hỗ trợ |

Đối với service, substate và `Result` giúp trả lời sâu hơn.

### inactive không tự đồng nghĩa lỗi

Một tác vụ định kỳ có thể chạy xong và trở lại inactive. Một service chưa được yêu cầu start cũng có thể inactive. Cần xem mục đích và bằng chứng lịch sử.

Một lời giải thích đủ dữ kiện:

> Service oneshot đã thực hiện lệnh thành công trong lần chạy vừa quan sát, rồi trở lại inactive theo cấu hình.

Một lời giải thích thiếu dữ kiện:

> Inactive nên service bị hỏng.

### failed là trạng thái cần xem nguyên nhân

Ví dụ:

```text
Active: failed (Result: exit-code)
Process: 5102 ExecStart=/opt/catalog/catalogd (code=exited, status=1/FAILURE)
```

Dữ kiện gợi ý chương trình hoặc bước start có mã lỗi. Cần đọc log và cấu hình để biết vì sao.

Những khả năng khác gồm timeout, signal, dependency hoặc lặp restart quá nhiều. Không chọn một cách sửa chỉ từ chữ failed.

`reset-failed` có thể xóa dấu trạng thái failed và một số bộ đếm liên quan, nhưng không sửa tệp cấu hình, không phục hồi dữ liệu và không tự chứng minh ứng dụng đã khỏe. Đừng dùng nó để biến màn hình trông sạch thành kết quả sửa lỗi.

### active lúc này chưa mô tả toàn bộ lịch sử

Một service có thể đang running sau nhiều lần restart lỗi. Nếu vấn đề là gián đoạn, cần xem lịch sử và số lần restart trong ngữ cảnh thời gian thích hợp.

Một ảnh chụp active hiện tại không loại trừ lỗi đã xảy ra trước đó hoặc sẽ lặp lại.

## 5. Vì sao active (exited) có thể đúng?

Xem ví dụ định nghĩa giả định:

```ini
[Service]
Type=oneshot
ExecStart=/usr/bin/true
RemainAfterExit=yes
```

Lệnh thực hiện xong. Với `RemainAfterExit=yes`, manager vẫn có thể giữ unit ở active sau khi các lệnh của nó đã hoàn tất.

Khi đó:

```text
Active: active (exited)
MainPID có thể bằng 0
```

Đây không nhất thiết là một daemon “đã chết mà systemd không biết”. Unit được thiết kế để biểu diễn một trạng thái đã thiết lập thành công, không nhất thiết một tiến trình chạy mãi.

Với một oneshot không giữ trạng thái sau thoát, hoàn tất thành công có thể dẫn đến inactive. Muốn đánh giá, xem cả cấu hình và kết quả lần chạy.

### Type quyết định manager coi khởi động xong khi nào

| Type ví dụ | Điểm cần hiểu |
|---|---|
| `simple` | Mốc start không phải một phép kiểm tra ứng dụng đã phục vụ được |
| `exec` | Manager đợi việc thực thi binary thành công, nhưng chưa xác nhận mọi readiness ứng dụng |
| `notify` | Có giao thức thông báo readiness từ chương trình theo cấu hình |
| `oneshot` | Lệnh có thể hoàn tất rồi service chuyển trạng thái phù hợp |

Ngay cả readiness ở mức ứng dụng hỗ trợ manager cũng không bao trùm mọi điều kiện nghiệp vụ mãi về sau.

Mối quan hệ giữa `Type=`, `RemainAfterExit=` và trạng thái service được mô tả trong [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

### active khác kiểm tra chức năng

Một API có thể active (running) nhưng:

- Chưa mở đúng cổng.
- Đang trả lỗi cho một endpoint.
- Mất kết nối cơ sở dữ liệu.
- Hết worker hoặc bị giới hạn tài nguyên.
- Đang phục vụ một cấu hình sai.

Sau trạng thái manager, cần kiểm tra chức năng phù hợp như endpoint, hàng đợi hoặc kết quả công việc. Bài không dùng “active” làm từ đồng nghĩa với “mọi thứ đều tốt”.

## 6. Enabled thực sự được tạo ra thế nào?

Một service thường có phần:

```ini
[Install]
WantedBy=multi-user.target
```

Khi enable theo cấu hình này ở system scope, công cụ có thể tạo liên kết trong thư mục dependency tương ứng, để target kéo service vào khi target được khởi động.

Sơ đồ khái niệm:

```text
multi-user.target
       |
       | Wants= được hình thành qua liên kết enablement
       v
catalog.service
```

`[Install]` được công cụ enable/disable sử dụng. Manager không đọc `WantedBy=` như một lệnh “start ngay” trong mọi lần vận hành bình thường. Những liên kết hoặc dependency được tạo mới là phần đưa unit vào mạng kích hoạt. [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)

### enabled thường liên quan boot nhưng không chỉ có một đường

Với system service được gắn vào target khởi động thông dụng, enabled thường dẫn đến việc service được kéo vào trong quá trình boot bình thường.

Tuy vậy, không thể nói “enabled thì chắc chắn chạy ở mọi lần boot”:

- Target liên quan có thể không được chọn trong lần boot đó.
- Điều kiện của unit có thể không đạt.
- Dependency hoặc chương trình có thể lỗi.
- Một thay đổi chính sách hay cấu hình khác có thể can thiệp.
- Unit có thể được enable theo một cơ chế kích hoạt không phải daemon chạy liên tục.

Đối với user service, enablement theo `default.target` của user manager có ý nghĩa trong vòng đời user manager. Nó không tự hứa service hệ thống khởi chạy ngay từ lúc máy boot khi người dùng chưa có manager phù hợp.

### enabled không phải restart policy

`Restart=` quy định cách service manager có thể khởi chạy lại trong một số kiểu kết thúc. Nó khác enablement.

Một service disabled vẫn có thể đang running và có chính sách restart của lần chạy hiện tại. Một service enabled cũng có thể không có cơ chế tự restart sau lỗi.

Phải đọc từng cấu hình đúng mục đích, không gộp thành một cờ “chạy mãi”.

## 7. Dùng đúng lệnh cho hai trục trạng thái

### Xem runtime state

```bash
systemctl is-active catalog.service
```

Đầu ra có thể là `active`, `inactive`, `failed` hoặc một trạng thái phù hợp khác. Đây là câu hỏi về runtime, không phải enablement.

Trong một điều kiện shell, có thể dùng:

```bash
if systemctl is-active --quiet catalog.service; then
    printf 'Manager bao unit dang active\n'
else
    printf 'Unit khong active hoac truy van gap van de; can xem chi tiet\n'
fi
```

Không gắn nhãn nhánh đầu là “API khỏe”. Nó chỉ phản ánh phép kiểm tra manager thực hiện.

Nhánh else cũng cần phân biệt inactive, failed, không tồn tại hay lỗi truy cập. Khi cần nguyên nhân, xem trạng thái chi tiết và thông báo lỗi.

### Xem unit-file state

```bash
systemctl is-enabled catalog.service
```

Đây là câu hỏi khác. `disabled` không tự giải thích dịch vụ hiện có chạy hay không.

Một kết quả hợp lệ:

```text
is-active: active
is-enabled: disabled
```

Đừng sửa một trạng thái chỉ để hai từ trông giống nhau. So chúng với mục tiêu vận hành.

### is-enabled không phải một phép so chuỗi “enabled” bằng mã 0

Một chi tiết cần chú ý: theo giao diện của công cụ, một số trạng thái như `static`, `alias`, `indirect`, `generated` hoặc `transient` cũng có thể trả mã 0 ở `is-enabled`.

Vì vậy, nếu yêu cầu là **“unit phải ở đúng trạng thái enabled bền vững”**, chỉ kiểm tra:

```text
is-enabled --quiet trả 0
```

chưa đủ biểu diễn yêu cầu đó.

Phải xem chuỗi trạng thái được báo và đối chiếu tài liệu phiên bản tại máy. Đây là lý do không đặt tên biến kiểu “enabled=true” chỉ từ mọi kết quả mã 0.

Ví dụ giữ cả đầu ra và mã trả về trong Bash:

```bash
if unit_file_state=$(systemctl is-enabled catalog.service); then
    unit_file_check_status=0
else
    unit_file_check_status=$?
fi

printf 'state=%s exit=%s\n' \
    "$unit_file_state" "$unit_file_check_status"
```

Sau đó phân loại theo mục tiêu:

```bash
case "$unit_file_state" in
    enabled)
        printf 'Unit-file dang enabled\n'
        ;;
    enabled-runtime)
        printf 'Enablement chi nam trong pham vi runtime\n'
        ;;
    *)
        printf 'Trang thai khac; can doi chieu muc tieu va loi neu co\n'
        ;;
esac
```

Đừng gom mọi nhánh còn lại thành “disabled”: static, masked, không tìm thấy và lỗi truy vấn cần những cách xử lý khác nhau.

### Truy vấn nhiều unit có ý nghĩa “ít nhất một” ở các phép kiểm tra

Ví dụ:

```bash
systemctl is-active service-a.service service-b.service
```

Mã 0 có thể chỉ ra ít nhất một unit phù hợp đang active; không tự chứng minh cả hai active. `is-enabled` với nhiều unit cũng không phải phép kiểm tra “mọi unit đều enabled”.

Nếu cần xác nhận từng dịch vụ trong một danh sách, lấy trạng thái từng unit hoặc dùng dữ liệu cấu trúc phù hợp. Không dùng một mã chung rồi đánh dấu tất cả thành công.

### Mã của is-failed trả lời một câu hỏi đảo chiều

```bash
systemctl is-failed catalog.service
```

Nếu phép kiểm tra xác nhận unit failed, mã trả về có thể là 0 vì câu hỏi “có failed không?” được trả lời đúng.

Mã 0 là kết quả thành công của phép kiểm tra, không luôn có nghĩa “dịch vụ khỏe”. Cần đọc tên lệnh và câu hỏi mà lệnh đang trả lời.

## 8. Dùng show để lấy từng thuộc tính rõ ràng

`status` phù hợp cho con người đọc nhanh. Khi cần ghi nhận hoặc xử lý trong script, `show` giúp hỏi từng thuộc tính.

Ví dụ:

```bash
systemctl show catalog.service \
  -p Id -p Names -p LoadState \
  -p ActiveState -p SubState \
  -p UnitFileState -p UnitFilePreset \
  -p Type -p MainPID -p Result \
  -p ExecMainCode -p ExecMainStatus \
  -p FragmentPath -p DropInPaths
```

Đầu ra giả định:

```text
Id=catalog.service
Names=catalog.service
LoadState=loaded
ActiveState=active
SubState=running
UnitFileState=disabled
UnitFilePreset=enabled
Type=exec
MainPID=4312
Result=success
ExecMainStatus=0
FragmentPath=/usr/lib/systemd/system/catalog.service
DropInPaths=/etc/systemd/system/catalog.service.d/override.conf
```

Không phải mọi phiên bản đều cung cấp mọi thuộc tính giống nhau. Nếu một thuộc tính thiếu hoặc rỗng, phân biệt điều đó với một giá trị cụ thể như disabled.

### Một bộ thuộc tính tối thiểu

Để phân biệt active với enabled, thường có thể bắt đầu bằng:

```bash
systemctl show catalog.service \
  -p LoadState -p ActiveState -p SubState -p UnitFileState
```

Khi cần một giá trị:

```bash
systemctl show catalog.service -p ActiveState --value
```

Nhưng nếu dùng trong tự động hóa, vẫn cần xử lý unit không tồn tại và lỗi truy vấn. Một giá trị trống không phải đáp án “inactive”.

### Result và mã tiến trình cần được đặt trong ngữ cảnh

`Result=success` không phải một kiểm tra chức năng liên tục. Nó phản ánh trạng thái kết quả theo cách service manager hạch toán.

Tương tự:

- `ExecMainStatus` liên quan tiến trình chính hoặc lần thực thi được ghi nhận.
- Một bước `ExecStartPre` có thể lỗi trước khi chương trình chính chạy.
- Kết quả một lần chạy trước không tự mô tả mọi yêu cầu hiện tại.
- Chưa có lần chạy phù hợp thì các giá trị mặc định không chứng minh một tác vụ đã hoàn tất.

Khi diễn giải lỗi, đọc log, thời điểm và những bước thực thi liên quan. Không chỉ lấy một số 0 ở một thuộc tính rồi kết luận toàn unit đã thành công.

### Định nghĩa trên đĩa có thể vừa thay đổi

Nếu có cảnh báo unit file đã thay đổi trên đĩa, manager có thể cần `daemon-reload` để đọc lại định nghĩa.

Phân biệt:

| Thao tác | Ý nghĩa |
|---|---|
| `daemon-reload` | Manager đọc lại cấu hình unit và dựng lại quan hệ cần thiết |
| `reload` của một service | Yêu cầu ứng dụng nạp lại theo cơ chế service hỗ trợ |
| `restart` | Dừng rồi khởi động service theo quy trình tương ứng |

`daemon-reload` không tự thay một lần restart của ứng dụng khi thay đổi cần restart. Nó cũng không có nghĩa mọi service vừa được khởi động lại.

## 9. Không chỉ có enabled và disabled

Bảng dưới hỗ trợ đọc kết quả, không yêu cầu đổi trạng thái những unit sẵn có:

| Unit-file state | Cách hiểu ban đầu |
|---|---|
| `enabled` | Có các liên kết enablement bền vững trong phạm vi quản lý tương ứng |
| `enabled-runtime` | Có enablement trong vùng runtime |
| `disabled` | Có thông tin cài đặt để enable nhưng hiện chưa enabled theo cách đó |
| `static` | Không có thông tin cài đặt để enable theo cách thông thường |
| `masked` | Định nghĩa bị mask để chặn kích hoạt qua unit đó |
| `masked-runtime` | Mask trong phạm vi runtime |
| `alias` | Tên đang hỏi là alias của unit khác |
| `indirect` | Trạng thái liên quan thông tin cài đặt gián tiếp như Also hoặc các instance/alias |
| `linked`, `linked-runtime` | Unit được làm cho khả dụng bằng liên kết, chưa đồng nghĩa enabled |
| `generated` | Định nghĩa được generator tạo ra |
| `transient` | Unit được tạo động qua runtime API |
| `not-found` hoặc lỗi liên quan | Cần xác nhận tên, phạm vi và định nghĩa có tồn tại không |

Chi tiết và mã trả về được liệt kê trong [systemctl — is-enabled](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html#is-enabled%20UNIT%E2%80%A6).

### Static không phải unit hỏng

Một static service có thể được unit khác kéo vào hoặc được start thủ công nếu không có ràng buộc khác ngăn việc đó. Không có `[Install]` phù hợp không tự là lỗi thiết kế.

Ví dụ một helper chỉ có ý nghĩa khi service khác gọi đến không nhất thiết cần được enable độc lập.

Nếu `enable` báo không có installation configuration, xem mục đích và dependency thay vì thêm `WantedBy=` tùy ý vào mọi unit.

### Disabled không chặn mọi cách start

Một service disabled vẫn có thể được kích hoạt bởi:

- Lệnh start thủ công.
- Dependency của unit khác.
- Socket hoặc timer liên quan.
- D-Bus, path hoặc một cơ chế hỗ trợ khác.

Vì vậy, “đã disable” không tự có nghĩa “không bao giờ xuất hiện tiến trình này nữa”.

Nếu mục tiêu bảo trì yêu cầu giữ dịch vụ dừng, cần hiểu những cơ chế kích hoạt còn hoạt động.

### Masked mạnh hơn disabled nhưng không tự là stop

Mask thường dùng liên kết đến `/dev/null` để làm unit không thể được start thông qua định nghĩa đó. Nó không phải một thao tác kết thúc mọi tiến trình cùng tên trên hệ thống.

Nếu chỉ mask mà không yêu cầu stop, một unit đã active có thể vẫn tiếp tục chạy. Vì vậy, active cùng masked có thể xuất hiện và cần được đọc theo hai trục.

Không dùng mask như một cách mặc định để sửa mọi dịch vụ hay tự khởi chạy lại. Trước tiên xác định nguồn kích hoạt và mục tiêu vận hành.

### Runtime không phải bền vững qua reboot

`enabled-runtime` hoặc `masked-runtime` chỉ ra cấu hình nằm trong vùng runtime. Không coi nó là cam kết giữ nguyên sau reboot. Với user scope, còn cần hiểu vòng đời vùng runtime của user manager.

Tên trạng thái này vẫn không cho biết service hiện active hay inactive.

### Preset là chính sách mặc định, không phải trạng thái đang áp dụng

Một dòng:

```text
disabled; preset: enabled
```

không mâu thuẫn. Trạng thái hiện tại có thể đã được quản trị viên thay đổi so với chính sách preset.

Chạy `preset` là một thao tác có thay đổi cấu hình theo chính sách, không phải lệnh chỉ đọc để xem trạng thái. Đừng dùng nó chỉ vì thấy hai từ khác nhau và muốn “đồng bộ”.

## 10. Start/stop và enable/disable tác động gì?

| Lệnh | Runtime hiện tại | Enablement |
|---|---|---|
| `start` | Yêu cầu khởi động | Không tự enable |
| `stop` | Yêu cầu dừng | Không tự disable |
| `restart` | Thực hiện vòng dừng/khởi động phù hợp | Không tự enable |
| `enable` | Không tự start nếu không có yêu cầu bổ sung | Tạo enablement theo thông tin cài đặt |
| `disable` | Không tự stop nếu không có yêu cầu bổ sung | Gỡ các liên kết theo phạm vi thao tác |
| `enable --now` | Thực hiện thêm start sau phần enablement thành công | Enable |
| `disable --now` | Thực hiện thêm stop sau phần unit-file tương ứng | Disable |

Bảng nói về tác động trực tiếp của lệnh. Dependency, trigger hoặc tác nhân quản lý khác còn có thể làm runtime thay đổi về sau.

### Muốn chạy ngay

Với một dịch vụ thực tế đã được xác định và thao tác được phép:

```bash
sudo systemctl start catalog.service
```

Sau đó kiểm tra runtime và chức năng cần thiết. Việc start không tự thay chính sách cho những lần kích hoạt sau.

### Muốn gắn vào cơ chế kích hoạt

```bash
sudo systemctl enable catalog.service
```

Sau đó kiểm tra unit-file state. Nếu dịch vụ đang inactive, riêng lệnh enable thông thường không làm nó active ngay.

### Muốn cả hai

```bash
sudo systemctl enable --now catalog.service
```

Sau đó phải kiểm tra **cả hai trục**:

```bash
systemctl is-enabled catalog.service
systemctl is-active catalog.service
```

Hai bước không phải một giao dịch rollback nguyên tử. Nếu enablement đã tạo thành công nhưng start thất bại, unit có thể vẫn enabled trong khi runtime failed hoặc inactive.

Đó là một trường hợp hợp lệ cần chẩn đoán, không phải lý do suy rằng “lệnh đã thất bại thì chắc chưa có thay đổi gì”.

### Muốn dừng nhưng giữ chính sách khởi động

```bash
sudo systemctl stop catalog.service
```

Unit có thể vẫn enabled. Một lần boot hoặc sự kiện phù hợp về sau có thể đưa nó trở lại.

### Muốn bỏ enablement nhưng giữ lần chạy hiện tại

```bash
sudo systemctl disable catalog.service
```

Unit có thể tiếp tục active. Đây là hệ quả bình thường khi không yêu cầu stop.

Disable cũng có thể xử lý nhiều liên kết cài đặt hoặc unit liên quan theo thông tin như `Also=`. Đọc đầu ra lệnh và cấu hình, không suy mọi lệnh luôn chỉ sửa một liên kết duy nhất.

### Kiểm tra sau thao tác, không chỉ sau lệnh không báo lỗi

Một trình tự ngắn:

```text
Xác nhận tên và phạm vi
       |
Chọn mục tiêu runtime / enablement / cả hai
       |
Thực hiện thao tác được phép
       |
Đọc lại active state và unit-file state
       |
Kiểm tra chức năng hoặc kết quả công việc
```

Nếu thao tác có ảnh hưởng truy cập từ xa, phải tính cả cơ chế quản lý kết nối và các dependency. Bài thực hành dùng user unit riêng để tránh dùng một dịch vụ hệ thống làm phép thử.

## 11. Liệt kê runtime và liệt kê unit file khác nhau

Để xem service unit manager đang biết trong bộ nhớ, gồm cả inactive được giữ:

```bash
systemctl list-units --type=service --all
```

Để xem các unit file theo phạm vi tìm kiếm và trạng thái enablement:

```bash
systemctl list-unit-files --type=service
```

Hai danh sách không bắt buộc có cùng số dòng.

Ví dụ:

- Unit file có thể tồn tại nhưng chưa được nạp thành một runtime unit đang được giữ.
- Một template như `worker@.service` có thể xuất hiện trong danh sách unit file.
- Runtime thường liên quan instance cụ thể như `worker@image.service`.
- Unit được tạo động hoặc generator tạo ra cần được hiểu theo nguồn của nó.

Không dùng việc “không thấy trong list-units mặc định” làm bằng chứng tệp service không được cài. Mặc định danh sách runtime còn có bộ lọc trạng thái.

Khi biết tên cụ thể, truy vấn trực tiếp bằng `status` và `show` thường rõ ràng hơn cố tìm trong một danh sách dài.

## 12. Thực hành bằng một user service riêng

Mục tiêu là quan sát các tổ hợp active/inactive và enabled/disabled mà không thay đổi dịch vụ hệ thống.

Bài dùng:

- User manager của tài khoản đang đăng nhập.
- Một unit mới tên `status-lab.service`.
- Chương trình `sleep` chỉ chờ, không mở cổng hoặc xử lý dữ liệu.
- Thời hạn chờ 300 giây cho mỗi lần start.
- Cleanup gỡ đúng unit do bài tạo.

Không cần `sudo`. Nếu user manager không hoạt động trong môi trường của bạn, dùng các tình huống tự chứa phía sau; không chuyển bài sang sửa system service có sẵn.

### Bước A: kiểm tra tên chưa thuộc unit khác

Chạy:

```bash
systemctl --user show status-lab.service \
  -p LoadState -p ActiveState -p FragmentPath -p UnitFileState
```

Chỉ tiếp tục tạo khi đã xác nhận tên này chưa có định nghĩa hoặc unit đang dùng. Một kết quả not-found ở đúng user manager phù hợp với điều kiện đó.

Nếu nó đã tồn tại, chọn một tên mới chưa dùng và thay nhất quán trong mọi lệnh và đường dẫn của bài. Không stop, disable hoặc ghi đè unit sẵn có để lấy tên.

Kiểm tra binary dùng trong ví dụ:

```bash
test -x /usr/bin/sleep
```

Nếu binary không tồn tại ở vị trí đó, xác định vị trí thực tế trước khi tạo unit, không đặt một đường dẫn đoán vào `ExecStart`.

### Bước B: tạo đúng một unit file mới

Trong Bash:

```bash
lab_unit='status-lab.service'
lab_unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
lab_unit_path="$lab_unit_dir/$lab_unit"
```

Kiểm tra đường dẫn được tạo từ biến:

```bash
printf 'Unit file cua bai: %s\n' "$lab_unit_path"
```

Sau khi đã xác nhận preflight, tạo thư mục cần thiết và ghi unit mới với chế độ không ghi đè:

```bash
mkdir -p -- "$lab_unit_dir"

(
    set -o noclobber
    cat > "$lab_unit_path" <<'EOF'
[Unit]
Description=Practice active and enabled states

[Service]
Type=exec
ExecStart=/usr/bin/sleep 300
Restart=no

[Install]
WantedBy=default.target
EOF
)
```

Nếu bước tạo báo lỗi, dừng phần thao tác và kiểm tra. Không bỏ chế độ chống ghi đè chỉ để lệnh tiếp tục.

Giải thích những dòng cần cho bài:

| Dòng | Vai trò |
|---|---|
| `Type=exec` | Service manager dùng mốc thực thi binary của kiểu exec |
| `ExecStart=/usr/bin/sleep 300` | Tác vụ chờ hữu hạn, không xử lý dữ liệu |
| `Restart=no` | Không tự restart theo policy của unit này |
| `WantedBy=default.target` | Thông tin enablement cho target của user manager |

`default.target` ở đây thuộc **user manager**. Bài không tạo một system service bảo đảm chạy từ lúc host boot.

Nạp lại định nghĩa:

```bash
systemctl --user daemon-reload
```

Lệnh này không phải start service.

### Bước C: đọc trạng thái ban đầu

```bash
systemctl --user show "$lab_unit" \
  -p LoadState -p ActiveState -p SubState -p UnitFileState
```

Với điều kiện bài đã nêu, bạn thường thấy:

```text
LoadState=loaded
ActiveState=inactive
SubState=dead
UnitFileState=disabled
```

Đây là unit đã được biết đến nhưng chưa start và chưa enable.

Một preset khác không làm thay đổi cách đọc hai trục. Hãy ghi giá trị thật, không thay nó để khớp một ảnh minh họa.

### Bước D: enable nhưng chưa start

```bash
systemctl --user enable "$lab_unit"
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p UnitFileState
```

Kỳ vọng:

```text
inactive / dead / enabled
```

User target hiện đã active không biến riêng lệnh enable thành start ngay. Đây là phép quan sát trực tiếp cho tổ hợp inactive + enabled.

Không cần logout hoặc reboot để chứng minh sự khác nhau này.

### Bước E: start và xem active + enabled

```bash
systemctl --user start "$lab_unit"
systemctl --user status "$lab_unit" --no-pager
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p UnitFileState -p MainPID
```

Trong khi `sleep` còn ở trong thời hạn, thường thấy active (running) và enabled.

Đọc PID và cgroup để xác nhận manager đang quản lý chương trình của bài. Đây là một tiến trình chờ; active của bài không biểu diễn một API hoặc dịch vụ mạng khỏe.

### Bước F: disable nhưng để lần chạy tiếp tục

Thực hiện khi tiến trình của bài còn đang chạy:

```bash
systemctl --user disable "$lab_unit"
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p UnitFileState
```

Kỳ vọng trong thời hạn của lần chạy:

```text
active / running / disabled
```

Nếu `sleep` đã tự kết thúc sau 300 giây trước khi đọc, inactive là kết quả phù hợp với việc tác vụ hết thời hạn. Đối chiếu timestamp và log thay vì coi đó là bằng chứng disable đã stop.

Nếu cần lặp lại thao tác cho đúng cửa sổ quan sát, bạn có thể start lại **đúng unit thực hành của mình** rồi đọc trạng thái; không áp cách này lên dịch vụ thật mà chưa xét tác động.

### Bước G: stop và xem inactive + disabled

```bash
systemctl --user stop "$lab_unit"
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p UnitFileState
```

Kỳ vọng:

```text
inactive / dead / disabled
```

Stop thay runtime. Enablement vẫn disabled từ bước trước.

### Bước H: tùy chọn quan sát --now

Với đúng unit bài đã tạo:

```bash
systemctl --user enable --now "$lab_unit"
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p UnitFileState
```

Đối chiếu cả active state và unit-file state.

Sau đó kết thúc và bỏ enablement:

```bash
systemctl --user disable --now "$lab_unit"
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p UnitFileState
```

Không chỉ nhìn mã trả về của lệnh đầu mà bỏ qua lần đọc kiểm chứng.

### Bước I: xem log và dọn đúng tệp đã tạo

Có thể xem log user unit:

```bash
journalctl --user -u "$lab_unit" -b -n 30 --no-pager
```

Khi đã xác nhận unit của bài dừng và enablement đã được gỡ, kiểm tra lại đường dẫn biến là đúng tệp do bạn tạo, rồi dọn:

```bash
rm -- "$lab_unit_path"
systemctl --user daemon-reload
unset lab_unit lab_unit_dir lab_unit_path
```

Không xóa cả thư mục user unit. Thư mục ấy có thể chứa các dịch vụ khác của người dùng.

Sau khi gỡ định nghĩa và manager thu hồi unit không còn cần giữ, truy vấn có thể báo not-found. Thời điểm unit được thu hồi khỏi bộ nhớ không phải tiêu chí thành công duy nhất của cleanup; cần xác nhận đã dừng, bỏ enablement và gỡ đúng tệp bài.

### Tự đối chiếu thực hành

| Sau bước | Runtime dự kiến khi chưa hết thời hạn | Enablement |
|---|---|---|
| Tạo và daemon-reload | inactive | disabled |
| Enable | inactive | enabled |
| Start | active | enabled |
| Disable | active | disabled |
| Stop | inactive | disabled |
| Enable --now | active nếu start thành công | enabled |
| Disable --now | inactive nếu stop hoàn tất | disabled |

Nếu kết quả khác, kiểm tra thông báo lệnh, thời gian và đúng phạm vi manager trước khi suy rằng mô hình hai trục sai.

## 13. Tình huống tự giải

Các tình huống dưới đây độc lập. Không dùng tên hoặc PID giả định để tác động trên máy thật.

### A. Đang chạy nhưng không enabled

Dữ liệu:

```text
Loaded: loaded (/usr/lib/systemd/system/catalog.service; disabled; preset: enabled)
Active: active (running)
Main PID: 7101 (catalogd)
```

**Đề bài**

1. Dịch vụ có đang active theo manager không?
2. Unit-file hiện enabled hay disabled?
3. Có mâu thuẫn với `preset: enabled` không?
4. Có thể khẳng định dịch vụ sẽ không bao giờ được start trong boot sau không?
5. Nếu mục tiêu là giữ nó chạy hiện tại và gắn vào target phù hợp, cần phân biệt thao tác gì?

**Tự đối chiếu**

1. Có, ở substate running tại thời điểm quan sát.
2. Disabled.
3. Không. Preset là chính sách mặc định được báo cáo; trạng thái hiện tại có thể khác.
4. Không. Dependency hoặc cơ chế kích hoạt khác có thể kéo nó vào; đồng thời phải xem cấu hình thực tế của boot.
5. Lần chạy hiện tại đã tồn tại. Enablement là phần cần xem xét riêng theo target và chính sách; không cần suy rằng cứ enable là phải restart.

### B. Enablement thành công nhưng start thất bại

Dữ kiện:

- Người vận hành đã thực hiện `enable --now` cho unit giả định.
- Phần tạo liên kết enablement đã thành công.
- Bước start lỗi và lệnh trả về khác 0.
- Truy vấn sau đó cho kết quả:

```text
UnitFileState=enabled
ActiveState=failed
SubState=failed
Result=exit-code
```

**Đề bài**

1. Vì sao failed cùng enabled không mâu thuẫn?
2. Có thể coi lệnh thất bại nghĩa là chưa có thay đổi enablement không?
3. Enable lại có tự sửa lỗi chương trình không?
4. Cần xem dữ liệu nào tiếp theo?
5. Khi sửa xong, cần kiểm chứng mấy trục?

**Tự đối chiếu**

1. Hai giá trị mô tả hai khía cạnh khác nhau: cấu hình kích hoạt và vòng đời thất bại.
2. Không. Các phần không phải giao dịch rollback nguyên tử; enablement có thể đã còn lại.
3. Không. Tạo lại liên kết không sửa binary, quyền, cấu hình hoặc dependency gây lỗi.
4. Đọc status đầy đủ, journal đúng khoảng, định nghĩa và drop-in; xác định bước thực thi hoặc dependency lỗi.
5. Kiểm tra cả runtime, unit-file state theo mục tiêu và chức năng ứng dụng phù hợp.

### C. Static, active và không còn PID chính

Dữ kiện:

```text
Type=oneshot
RemainAfterExit=yes
UnitFileState=static
ActiveState=active
SubState=exited
MainPID=0
```

Log của lần chạy vừa được quan sát cho thấy lệnh đã hoàn tất thành công.

**Đề bài**

1. Có đủ căn cứ nói daemon chết ngoài dự kiến không?
2. Static có làm unit không thể được dependency kích hoạt không?
3. Có nên thêm WantedBy vào mọi helper static để nó chuyển thành enabled không?
4. Phải đánh giá kết quả theo điều gì?

**Tự đối chiếu**

1. Không. Cấu hình này có thể biểu diễn một oneshot hoàn tất rồi giữ trạng thái active.
2. Không. Static không đồng nghĩa cấm start hoặc cấm dependency.
3. Không. Enable độc lập có thể không phù hợp vai trò helper.
4. Theo mục đích trạng thái mà oneshot thiết lập, log và điều kiện thành công liên quan; không bắt buộc phải có daemon sống.

### D. Service inactive nhưng timer đang chờ

Dữ kiện:

```text
archive.timer:
    UnitFileState=enabled
    ActiveState=active
    SubState=waiting
    lần kích hoạt tiếp theo đã được lên lịch

archive.service:
    UnitFileState=static
    ActiveState=inactive
    lần chạy gần nhất đã hoàn tất thành công
```

Timer được cấu hình để kích hoạt service tương ứng.

**Đề bài**

1. Service inactive có tự chứng minh lịch chạy bị hỏng không?
2. Vì sao hỏi trạng thái timer và service phải dùng đúng tên unit?
3. Có nên enable service bằng mọi cách chỉ vì nó static không?
4. Nếu mục tiêu là kiểm tra lần chạy tiếp theo, cần xem những gì?

**Tự đối chiếu**

1. Không. Một tác vụ theo lịch có thể inactive giữa các lần chạy.
2. Timer quản lý lịch/chờ kích hoạt; service quản lý phần thực hiện. Hai unit có vòng đời khác nhau.
3. Không. Cơ chế kích hoạt đã được cấu hình qua timer.
4. Xem lịch timer, unit đích, điều kiện kích hoạt và sau đó log/kết quả service ở thời điểm dự kiến.

### E. Masked nhưng vẫn active

Dữ kiện:

- Service đang chạy.
- Người vận hành thực hiện mask mà không yêu cầu stop.
- Lần đọc sau thấy unit-file state masked, runtime vẫn active.

**Đề bài**

1. Hai trạng thái có thể cùng tồn tại không?
2. Mask có tự tương đương dừng mọi tiến trình cùng tên không?
3. Nếu mục tiêu thực sự là dừng để bảo trì, cần làm rõ gì?

**Tự đối chiếu**

1. Có thể. Unit-file state và vòng đời hiện tại là hai trục.
2. Không. Mask liên quan khả năng kích hoạt unit; nó không phải một phép gửi tín hiệu theo tên chương trình trên toàn hệ thống.
3. Xác định phạm vi cần dừng, quy trình shutdown và các trigger hoặc dependency liên quan. Sau thao tác phải kiểm chứng runtime và yêu cầu bảo trì.

## 14. Một quy trình đọc trạng thái trước khi quyết định

Có thể dùng sáu bước:

### Bước 1: xác định câu hỏi

Bạn đang muốn biết:

- Có đang active không?
- Có tiến trình daemon không?
- Có được kéo vào khi target kích hoạt không?
- Lần chạy vừa rồi thành công không?
- Ứng dụng có phục vụ đúng không?

Mỗi câu hỏi cần dữ kiện khác nhau.

### Bước 2: xác nhận phạm vi

Ghi hostname, system/user manager, tên unit và instance nếu có. Một câu trả lời đúng cho sai manager vẫn không giải thích được vấn đề của bạn.

### Bước 3: đọc đủ bốn lớp

```text
LoadState
ActiveState
SubState
UnitFileState
```

Nếu có vấn đề, bổ sung Type, Result, PID, đường dẫn định nghĩa và log.

### Bước 4: đối chiếu thiết kế service

Daemon, oneshot và tác vụ theo timer không có cùng vòng đời mong đợi. Hỏi “trạng thái nào là đúng cho unit này?” trước khi sửa.

### Bước 5: chọn đúng thao tác

Chỉ runtime, chỉ enablement hay cả hai? Có trigger nào có thể làm nó khởi động lại? Thao tác có ảnh hưởng dependency hoặc truy cập từ xa không?

### Bước 6: đọc lại và kiểm tra kết quả

Ghi trạng thái sau thao tác, thời điểm và kiểm tra chức năng. Không thay kết quả quan sát bằng việc lệnh trước đó không in lỗi.

Mẫu ghi ngắn:

```text
Host / manager:
Unit / instance:
Thời điểm:
LoadState:
ActiveState / SubState:
UnitFileState / preset nếu cần:
Type, Result, PID hoặc kết quả lần chạy liên quan:
Mục tiêu vận hành:
Thao tác đã thực hiện:
Trạng thái sau thao tác:
Bằng chứng chức năng hoặc kết quả công việc:
Điểm chưa xác minh:
```

## 15. Những lỗi thường gặp

| Lỗi diễn giải | Cách sửa |
|---|---|
| Enabled nghĩa là đang chạy | Kiểm tra ActiveState/SubState riêng |
| Active nghĩa là sẽ tự có ở lần boot sau | Kiểm tra enablement, dependency và target phù hợp |
| Disabled nghĩa là không thể start | Xem các đường kích hoạt khác |
| Stop nghĩa là disable | Đọc lại UnitFileState |
| Disable nghĩa là stop | Đọc lại runtime hoặc dùng thao tác đáp ứng đúng mục tiêu |
| Preset enabled nghĩa hiện enabled | Đọc trạng thái hiện tại tách khỏi policy preset |
| Static là unit hỏng | Xem vai trò helper và dependency |
| Active (exited) luôn là daemon chết | Xem Type và RemainAfterExit |
| is-enabled mã 0 luôn là đúng chuỗi enabled | Đọc unit-file state và đối chiếu yêu cầu |
| is-active nhiều unit mã 0 nghĩa tất cả active | Kiểm tra từng unit khi yêu cầu là tất cả |
| status trả khác 0 nghĩa lệnh không dùng được | Phân biệt trạng thái dịch vụ với lỗi truy vấn |
| Reset failed là đã sửa ứng dụng | Xác nhận nguyên nhân và kết quả sau sửa |
| Daemon-reload tự restart service | Phân biệt manager reload và vòng đời ứng dụng |
| Màu xanh trong status chứng minh chức năng đúng | Thực hiện kiểm tra chức năng cần thiết |

## 16. Tự kiểm tra kiến thức

1. Active và enabled trả lời hai câu hỏi nào?
2. Vì sao active + disabled có thể hoàn toàn bình thường?
3. Vì sao enabled + inactive có thể xuất hiện mà không phải lỗi?
4. Dòng Loaded và dòng Active trong status khác nhau thế nào?
5. Trong active (exited), phần nào cần đọc để biết có đúng thiết kế không?
6. Static khác masked ở khả năng kích hoạt như thế nào?
7. Tại sao enable --now thất bại vẫn có thể để lại trạng thái enabled?
8. Vì sao không dùng mã trả về is-enabled như phép so chuỗi enabled trong mọi trường hợp?
9. Khi một service theo timer đang inactive, cần kiểm tra thêm unit nào?
10. Sau khi service active, còn phải xác minh điều gì để đánh giá chức năng?

Bạn nắm được bài khi có thể đọc một đầu ra và nói rõ **manager đã nạp gì, runtime đang ở đâu, unit-file được gắn vào cơ chế kích hoạt thế nào và dữ kiện nào còn thiếu để đánh giá ứng dụng**.
