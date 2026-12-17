# Ghi đè cấu hình bằng drop-in và áp dụng daemon-reload

Khi cần đổi một vài thuộc tính của service, bạn thường không cần sao chép rồi sửa toàn bộ unit do gói cung cấp. Drop-in cho phép bổ sung hoặc thay đổi những phần cụ thể trong một tệp riêng. Để áp dụng đúng, cần hiểu cách hợp nhất cấu hình và phân biệt tệp đã lưu với cấu hình manager cùng tiến trình đang sử dụng.

Bài học thuộc phần **Dịch vụ systemd**, lấy Ubuntu làm môi trường minh họa. Phần lab dùng một user service có tên riêng và dữ liệu giả, không sửa dịch vụ hệ thống hoặc cấu hình của gói.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định unit gốc, các drop-in và phạm vi manager.
- Giải thích thứ tự xử lý các tệp .conf.
- Phân biệt thuộc tính đơn, danh sách và danh sách có khóa.
- Thay ExecStart hoặc EnvironmentFile bằng thao tác reset phù hợp.
- Chọn daemon-reload, reload hoặc restart theo lớp cần cập nhật.
- Kiểm chứng cấu hình trên đĩa, thuộc tính manager và hành vi ứng dụng.
- Hoàn tác đúng một drop-in mà không xóa thay đổi khác.

## 1. Ba lớp cấu hình cần đọc riêng

| Lớp | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Tệp trên đĩa | Nội dung nào đang được lưu ở các đường dẫn cấu hình? | Đọc tệp, systemctl cat |
| Manager đã nạp | systemd hiện hiểu unit và thuộc tính thế nào? | systemctl show |
| Tiến trình đang chạy | Lần thực thi hiện tại nhận lệnh/môi trường nào? | PID, dữ liệu tự báo, log, kiểm thử chức năng |

Một thay đổi có thể đã có ở lớp đầu nhưng chưa có ở lớp hai. Sau daemon-reload, lớp hai đã đổi nhưng một tiến trình cũ vẫn giữ đối số hoặc môi trường từ lúc bắt đầu.

Vì vậy, “tôi đã lưu tệp” và “ứng dụng đã dùng cấu hình mới” không phải cùng một kết quả.

### 1.1. Ví dụ một thay đổi chưa đủ

Giả sử app.service có một tiến trình đang chạy với APP_MODE=blue. Bạn thêm một drop-in đặt APP_MODE=green:

1. Lưu tệp: đĩa có nội dung green.
2. daemon-reload: manager có định nghĩa dùng green cho lần thực thi phù hợp.
3. Tiến trình cũ: vẫn có thể tiếp tục dùng blue.
4. Restart hoặc cơ chế ứng dụng phù hợp: lần chạy mới mới nhận giá trị mong muốn.

Không phải mọi thuộc tính systemd đều chỉ tác động khi khởi tạo tiến trình. Một số thuộc tính runtime có cách áp dụng riêng. Nhưng đối với ExecStart, môi trường và nhiều điều kiện thực thi, cần kiểm tra vòng đời của chính tiến trình.

## 2. Drop-in là gì?

### 2.1. Một đoạn cấu hình trong thư mục .d

Với tên report.service, cấu trúc minh họa là:

~~~text
report.service
report.service.d/
├── 10-environment.conf
└── 20-command.conf
~~~

Mỗi tệp drop-in cần hậu tố .conf và section phù hợp, chẳng hạn:

~~~ini
[Service]
RestartSec=5s
~~~

Bạn chỉ khai báo phần muốn điều chỉnh. Các phần khác tiếp tục đến từ unit gốc và những cấu hình liên quan.

Một tệp văn bản không có section đúng không tự trở thành một đoạn cấu hình hợp lệ chỉ vì đặt trong thư mục .d.

### 2.2. Vì sao giữ thay đổi riêng?

Nếu sửa trực tiếp unit của gói, lần nâng cấp có thể làm thay đổi khó theo dõi hoặc ghi đè. Nếu sao chép toàn bộ unit sang vị trí quản trị, bản sao có thể che những cải tiến sau này của định nghĩa gốc.

Drop-in nhỏ giúp người đọc thấy ngay mục tiêu thay đổi. Nó vẫn cần được kiểm tra sau nâng cấp vì định nghĩa gốc hoặc khả năng ứng dụng có thể thay đổi.

Drop-in không phải một bản vá theo số dòng của tệp. Manager phân tích các chỉ thị và hợp nhất theo quy tắc của từng loại thuộc tính.

### 2.3. Chọn system hay user manager trước

| Phạm vi | Lệnh quản lý | Vị trí quản trị thường dùng |
|---|---|---|
| System unit | systemctl | /etc/systemd/system |
| User unit | systemctl --user | ~/.config/systemd/user theo cấu hình mặc định |

Đường dẫn user thực tế còn phụ thuộc XDG và đường tìm kiếm. Xác nhận bằng:

~~~bash
systemd-analyze --user unit-paths
~~~

Cùng một tên ở hai manager không mặc định là cùng một đối tượng. Không thêm sudo vào systemctl --user như một cách sửa chung cho lỗi bus.

## 3. Thứ tự hợp nhất cấu hình

### 3.1. Unit gốc rồi tới các drop-in

Đối với phạm vi tên unit thông thường, manager đọc định nghĩa chính và áp các drop-in theo quy tắc tìm kiếm/hợp nhất. Các tệp .conf có tên khác nhau được xử lý theo thứ tự tên.

Ví dụ:

~~~text
10-environment.conf
20-command.conf
90-local.conf
~~~

Dùng tiền tố có độ dài nhất quán giúp thứ tự dễ đọc. Đây là thứ tự từ điển của tên tệp, không phải một bộ đếm số nguyên tùy ý.

Nếu cùng một thuộc tính đơn được đặt ở nhiều nơi, lần đặt được xử lý sau có thể thay giá trị trước theo quy tắc thuộc tính đó.

### 3.2. Đường dẫn ưu tiên và tên tệp là hai chiều khác nhau

Trong ví dụ system unit thông thường:

- Cùng một tên drop-in ở /etc có ưu tiên hơn bản cùng tên ở /run và /usr/lib theo đường tìm kiếm tương ứng.
- Các drop-in **khác tên** được áp theo thứ tự tên, không chỉ theo thư mục chứa.

Do đó, 10-local.conf trong /etc không mặc nhiên thắng một 90-vendor.conf khác tên chỉ vì nằm dưới /etc. Phải xét cả các tệp thực sự được chọn và thứ tự xử lý.

Quy tắc drop-in và đường tìm kiếm được mô tả trong [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

Một sơ đồ chỉ có ba đường dẫn /etc, /run, /usr/lib chưa mô tả mọi vị trí đặc biệt như cấu hình transient/control hoặc đường user. Khi cần kết luận cho máy thật, xem nguồn mà manager đang dùng.

### 3.3. Phạm vi drop-in có thể rộng hơn một tên

Ngoài thư mục đúng tên unit, còn có các cơ chế theo template, instance, tiền tố tên hoặc loại unit. Một cấu hình service.d có thể ảnh hưởng nhiều service hơn bạn dự định.

Bài thực hành chỉ dùng thư mục đúng tên user service mới. Không viết drop-in chung cho mọi .service để thử một thay đổi nhỏ.

Khi kết quả khác dự kiến, xem DropInPaths thay vì chỉ liệt kê thư mục mà bạn vừa sửa.

### 3.4. Đặt bản sao lưu ngoài tập cấu hình được nạp

Không để một bản sao tên 99-backup.conf trong cùng thư mục .d rồi nghĩ nó chỉ là tài liệu. Manager vẫn có thể nạp nó.

Nếu cần bản sao lưu, đặt ở vị trí riêng hoặc dùng cách lưu không nằm trong tập .conf được áp dụng. Ghi rõ bản nào là dữ liệu khôi phục, bản nào là cấu hình hoạt động.

Không đổi tên một drop-in đang dùng mà quên daemon-reload: việc tệp biến mất trên đĩa cũng là một thay đổi định nghĩa cần manager cập nhật.

## 4. Mỗi loại thuộc tính hợp nhất khác nhau

### 4.1. Thuộc tính đơn: thay giá trị

Ví dụ unit gốc có:

~~~ini
[Service]
RestartSec=2s
~~~

Drop-in:

~~~ini
[Service]
RestartSec=6s
~~~

Trong phạm vi đã xét, giá trị sau thay giá trị trước. Không cần xóa toàn bộ section [Service] hoặc sao chép mọi thuộc tính còn lại.

Không suy từ ví dụ này rằng tất cả các mục đều dùng quy tắc “dòng cuối thắng”.

### 4.2. Danh sách có khóa: Environment

Unit gốc:

~~~ini
[Service]
Environment=APP_COLOR=blue APP_REGION=north
~~~

Drop-in:

~~~ini
[Service]
Environment=APP_COLOR=green
~~~

Kết quả cấu hình là APP_COLOR=green và APP_REGION=north. Việc đặt lại một biến không tự xóa biến khác.

Nếu có chủ đích xóa toàn bộ danh sách Environment trước đó:

~~~ini
[Service]
Environment=
Environment=APP_COLOR=green
~~~

Khi đó APP_REGION không còn đến từ các dòng Environment đã bị reset. Nó vẫn có thể đến từ một nguồn môi trường khác, nên không dùng thao tác này để kết luận môi trường tổng thể không bao giờ có APP_REGION.

Các quy tắc Environment, EnvironmentFile và nguồn biến liên quan được mô tả trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Environment không phải kho lưu bí mật. Không chụp hoặc chia sẻ toàn bộ môi trường của dịch vụ nếu không cần.

### 4.3. Danh sách nguồn: EnvironmentFile

Nếu muốn thay danh sách tệp môi trường cũ bằng một tệp mới:

~~~ini
[Service]
EnvironmentFile=
EnvironmentFile=/etc/report/app-new.env
~~~

Nếu chỉ thêm một EnvironmentFile mà không reset, các nguồn cũ có thể vẫn tham gia theo thứ tự. Với biến trùng, thứ tự nguồn ảnh hưởng kết quả.

EnvironmentFile không phải script shell. Không chờ export hoặc phép thay lệnh được thực thi bên trong.

### 4.4. Lệnh khởi động: reset ExecStart trước khi thay

Với service chạy dài Type=exec/simple thông thường, mục tiêu là **thay** một ExecStart:

~~~ini
[Service]
ExecStart=
ExecStart=/opt/report/bin/report --mode=worker
~~~

Dòng rỗng xóa danh sách lệnh cũ rồi đặt lệnh mới. Chỉ thêm một ExecStart thứ hai có thể làm định nghĩa không hợp lệ ở loại service không cho nhiều lệnh như vậy.

Type=oneshot có quy tắc nhiều lệnh khác, nhưng không vì thế mà việc thêm lệnh luôn có cùng ý nghĩa với thay lệnh.

Cú pháp command line và điều kiện nhiều ExecStart được trình bày trong [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

Đổi lệnh cũng phải kiểm tra các ExecStartPre/Post, Type, PIDFile, điều kiện dừng và giả định của ứng dụng còn phù hợp. Một dòng thay executable không tự làm mọi cấu hình cũ tương thích.

### 4.5. Phụ thuộc không phải danh sách có thể tùy ý xóa bằng dòng rỗng

Không áp máy móc:

~~~ini
[Unit]
After=
Requires=
~~~

rồi coi đã xóa các phụ thuộc trước. Quan hệ phụ thuộc có quy tắc riêng; drop-in thường được dùng để bổ sung cạnh, không dùng dòng rỗng như cách reset ExecStart để gỡ mọi cạnh đã có.

Nếu mục tiêu thật sự là bỏ một phụ thuộc của định nghĩa gốc, cần đánh giá cấu hình thay thế và các cạnh tự động liên quan. Đây là thay đổi rộng hơn một drop-in bổ sung thông thường.

Cũng phân biệt After/Before là thứ tự, còn Requires/Wants là yêu cầu kéo unit liên quan vào giao dịch theo ngữ nghĩa tương ứng.

### 4.6. Section và cú pháp là một phần của thay đổi

Một tệp có RestartSec trong [Unit] thay vì [Service] có thể không được hiểu như mục tiêu. Tương tự, đặt Environment trong một section khác không tự có nghĩa nó vẫn áp cho tiến trình.

Quy tắc dòng, section, quoting và continuation có trong [systemd.syntax](https://www.freedesktop.org/software/systemd/man/latest/systemd.syntax.html). Giữ ví dụ đơn giản và đọc cảnh báo thay vì coi mọi tệp kết thúc bằng .conf đều đã có hiệu lực.

## 5. daemon-reload, reload và restart tác động vào đâu?

| Thao tác | Lớp tác động chính | Không nên suy ra |
|---|---|---|
| Lưu/sửa tệp unit hoặc drop-in | Đĩa | Manager đã đọc lại hoặc tiến trình đã nhận giá trị mới |
| daemon-reload | Manager nạp lại định nghĩa và đồ thị | Mọi ứng dụng đã được restart |
| reload tên.service | Ứng dụng tải lại cấu hình theo giao thức được hỗ trợ | Tệp unit đã được manager đọc lại |
| restart tên.service | Vòng dừng/khởi động unit | Đĩa đã đúng hoặc mọi bước khởi động sẽ thành công |
| set-property với thuộc tính hỗ trợ | Thay thuộc tính qua manager theo cơ chế runtime tương ứng | Tương đương sửa mọi loại chỉ thị trong unit |
| daemon-reexec | Chạy lại manager theo cơ chế bảo toàn trạng thái | Là bước thường dùng cho mọi lần sửa drop-in |

daemon-reload không nhận một tên service để chỉ nạp riêng tệp đó. Bạn chọn manager bằng phạm vi system hoặc --user.

Một thay đổi ExecStart cần được manager nạp trước khi lần khởi động phù hợp sử dụng nó. Với dịch vụ thật, việc restart còn cần kế hoạch về gián đoạn và dữ liệu.

reload chỉ có ý nghĩa khi ứng dụng/unit hỗ trợ. Nếu ứng dụng không có reload, gọi lệnh đó không tự tạo một tính năng mới.

## 6. Hai cách tạo drop-in

### 6.1. Dùng systemctl edit

Ví dụ cho một system unit đã tồn tại:

~~~bash
sudo systemctl edit report.service
~~~

Ở user manager:

~~~bash
systemctl --user edit report.service
~~~

Thông thường, lệnh mở trình soạn thảo để tạo/sửa drop-in mặc định. Chỉ ghi phần cấu hình thực sự muốn lưu vào vùng chỉnh sửa được công cụ chỉ dẫn.

Với systemctl edit thành công ở phạm vi system/user thông thường, công cụ tự yêu cầu nạp lại cấu hình manager sau khi lưu. Nó vẫn không tự restart ứng dụng. Phạm vi --global và các biến thể có quy tắc riêng.

--full tạo hoặc chỉnh một bản định nghĩa chính thay thế, không phải cùng thao tác với drop-in nhỏ. Các lựa chọn đặt tên drop-in hoặc đọc từ stdin còn phụ thuộc phiên bản; kiểm tra --help trước khi dùng tùy chọn mới.

Hành vi edit, daemon-reload, reload và revert được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

### 6.2. Tạo tệp .conf có tên riêng

Bạn cũng có thể ghi trực tiếp một tệp ở thư mục đúng tên unit. Cách này tiện khi cần một tên thể hiện mục đích, nhưng phải:

1. Xác nhận đúng manager và thư mục.
2. Kiểm tra không ghi đè tệp có sẵn.
3. Lưu nội dung đúng section.
4. Verify và đọc lại.
5. Chạy daemon-reload thủ công.
6. Chọn bước ứng dụng phù hợp, rồi kiểm chứng.

Lab dùng cách tạo tệp trực tiếp để nhìn thấy mọi lớp. Không trộn nó với giả định “edit đã tự reload” khi thực tế chưa gọi edit.

### 6.3. Runtime drop-in cũng là cấu hình có thứ tự

Một thay đổi runtime có thể nằm dưới vị trí tạm của manager và hết khi môi trường runtime tương ứng được tạo lại. Nó không đồng nghĩa tự biến mất sau một lần restart service.

Cấu hình runtime vẫn tham gia quy tắc ưu tiên và hợp nhất. Không giả định một thử nghiệm trong /run chắc chắn thắng một cấu hình cùng tên ở vị trí ưu tiên cao hơn.

Trước khi thử trên dịch vụ thật, ghi đường dẫn đã tạo và thời gian tồn tại mong muốn. Lab không tạo runtime drop-in để tránh trộn nhiều lớp vị trí trong cùng bài thực hành.

## 7. Đọc cấu hình hiệu lực và kiểm chứng

### 7.1. Xác định nguồn mà manager đang dùng

Với tên unit thật:

~~~bash
systemctl show report.service \
  -p FragmentPath -p DropInPaths -p NeedDaemonReload
systemctl cat report.service
~~~

Ở user manager, thêm --user.

FragmentPath chỉ nguồn định nghĩa chính; DropInPaths liệt kê các drop-in manager biết; NeedDaemonReload là gợi ý rằng định nghĩa cần nạp lại theo dữ kiện manager phát hiện.

systemctl cat hiển thị các tệp backing trên đĩa trong phạm vi nó xác định. Nội dung ấy có thể khác cấu hình đã nạp nếu bạn sửa tệp mà chưa reload. Một drop-in mới chưa được manager biết cũng cần được kiểm tra đúng đường dẫn, thay vì kết luận từ một đầu ra cat đơn lẻ.

NeedDaemonReload không phải phép kiểm chứng nghiệp vụ của ứng dụng. Hãy xem các thuộc tính thực sự liên quan tới thay đổi.

### 7.2. Đọc thuộc tính đã phân tích

~~~bash
systemctl show report.service \
  -p LoadState -p ExecStart -p Environment -p EnvironmentFiles \
  -p Restart -p RestartUSec -p MainPID \
  -p ActiveState -p SubState -p Result
~~~

Tên thuộc tính D-Bus có thể khác cách viết chỉ thị trong unit: RestartSec thường được trình bày qua RestartUSec và định dạng thời lượng của công cụ.

Environment trong show không phải bản chụp đầy đủ môi trường một tiến trình. Đặc biệt, nội dung tệp EnvironmentFile và các nguồn khác cần được hiểu riêng.

Không xuất toàn bộ các trường nhạy cảm nếu chỉ cần kiểm chứng một biến giả. Lab chỉ dùng màu và vùng giả định để tránh phải đọc môi trường ứng dụng thật.

### 7.3. Kiểm tra ứng dụng bằng đúng bằng chứng

Sau restart, có thể đối chiếu PID mới, đối số, log khởi động hoặc endpoint ứng dụng. Nếu ứng dụng ghi lại cấu hình khi bắt đầu, phải ghép đúng dữ liệu với PID/lần chạy.

Một tệp kết quả từ lần cũ có thể còn trên đĩa. Sự tồn tại của nó chưa chứng minh tiến trình mới đã sử dụng cấu hình mong muốn.

Nếu chưa restart và PID không đổi, việc ứng dụng còn dùng giá trị cũ là một kết quả cần giải thích, không phải lý do thêm nhiều drop-in hơn.

### 7.4. Công cụ đọc sai khác

Trên system scope, systemd-delta có thể giúp tìm các định nghĩa được ghi đè hoặc mở rộng ở các vị trí cấu hình nó hỗ trợ. Xem [systemd-delta](https://www.freedesktop.org/software/systemd/man/latest/systemd-delta.html).

Đây là công cụ bổ sung để khám phá nguồn thay đổi, không thay thế việc xem unit cụ thể ở đúng manager. Không giả định một lần chạy mặc định sẽ quét đầy đủ mọi cây cấu hình user.

## 8. Quy trình thay đổi và hoàn tác có phạm vi

Một lượt thay đổi có thể ghi ngắn gọn:

~~~text
Unit và manager:
Mục tiêu:
FragmentPath/DropInPaths trước:
Thuộc tính trước:
Tên tệp drop-in mới:
Nội dung được thêm/reset:
Kết quả verify:
Thao tác nạp:
Thao tác ứng dụng:
Bằng chứng sau:
Cách bỏ đúng thay đổi này:
~~~

Bỏ đúng drop-in rồi daemon-reload thường đưa phần cấu hình đó về kết quả hợp nhất từ các nguồn còn lại. Không mặc định “bỏ tệp mới là trở về vendor” nếu còn các drop-in khác.

Nếu cần ứng dụng nhận lại ExecStart hoặc environment cũ, còn phải có vòng đời phù hợp sau khi nạp lại.

revert có thể tác động nhiều thay đổi địa phương, thuộc tính hoặc trạng thái ghi đè. Không dùng nó như một từ đồng nghĩa với “xóa đúng tệp 20-command.conf” khi còn cấu hình cần giữ.

Đổi [Install] là một phạm vi khác: daemon-reload không tự tái tạo toàn bộ các liên kết enable theo nội dung mới. Nếu mục tiêu liên quan cài đặt khởi động, cần xử lý và kiểm tra liên kết theo quy trình riêng. Lab không enable nên không cần bước đó.

## 9. Lab: quan sát ba lớp cấu hình bằng user service riêng

### 9.1. Điều kiện

Cần Bash, user manager hoạt động, quyền tạo user unit của chính mình và các công cụ cơ bản. Không dùng sudo hoặc sửa unit của gói.

~~~bash
systemctl --user show --property=Version
systemd-analyze --user unit-paths
command -v systemctl systemd-analyze mktemp sha256sum awk
~~~

Nếu môi trường không có user manager hoặc không cho tạo unit, thực hiện các bài tình huống. Không sửa cấu hình hệ thống để thay cho phần lab.

Ứng dụng thử chỉ ghi một bản thông tin lúc khởi động rồi ngủ theo nhịp nhẹ trong khoảng có hạn. Nó không kết nối mạng, tạo tải CPU lớn hoặc dùng dữ liệu thật.

### 9.2. Tạo cây riêng và kiểm tra xung đột

~~~bash
if lab_dir=$(mktemp -d /tmp/dropin-lab.XXXXXX); then
    printf 'Thu muc lab: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi thành công và đường dẫn đúng dưới /tmp/dropin-lab.

~~~bash
demo_unit="$(basename -- "$lab_dir").service"
unit_dir="$HOME/.config/systemd/user"
unit_path="$unit_dir/$demo_unit"
dropin_dir="$unit_path.d"
snapshot_path="$lab_dir/runtime.info"
~~~

Đường dẫn unit_dir của lab phải thuộc đường tìm kiếm đã kiểm tra. Nếu cấu hình XDG của bạn khác, xác nhận vị trí trước khi viết.

~~~bash
if [ -e "$unit_path" ] || [ -L "$unit_path" ] ||
   [ -e "$dropin_dir" ] || [ -L "$dropin_dir" ]; then
    printf 'Da ton tai; khong ghi de: %s\n' "$unit_path"
else
    printf 'Ten moi cho lab: %s\n' "$demo_unit"
fi
~~~

Chỉ tiếp tục với tên mới. Không xóa hoặc ghi đè tệp có sẵn để giải quyết xung đột.

### 9.3. Tạo ứng dụng báo lại cấu hình đã nhận

~~~bash
cat > "$lab_dir/app.sh" <<'EOF'
#!/usr/bin/env bash
snapshot_path=$1
variant=$2

on_stop() {
    printf 'STOP pid=%s\n' "$$"
    exit 0
}
trap on_stop TERM INT

{
    printf 'pid=%s\n' "$$"
    printf 'variant=%s\n' "$variant"
    printf 'color=%s\n' "${APP_COLOR-unset}"
    printf 'region=%s\n' "${APP_REGION-unset}"
} > "$snapshot_path.tmp" || exit 1

mv -- "$snapshot_path.tmp" "$snapshot_path" || exit 1
printf 'START pid=%s variant=%s\n' "$$" "$variant"

deadline=$((SECONDS + 300))
while (( SECONDS < deadline )); do
    sleep 1
done
printf 'DONE pid=%s\n' "$$"
EOF
~~~

Script lấy biến môi trường một lần khi ghi thông tin khởi động. File runtime.info được thay từ file tạm để người đọc không dễ thấy một bản ghi dở.

Nó tự kết thúc bình thường sau khoảng 300 giây. Trong thời gian làm bài, nếu service đã hết hạn, ghi rõ điều đó và start lại chính unit thử khi cần quan sát.

### 9.4. Tạo định nghĩa gốc của lab

~~~bash
mkdir -p -- "$unit_dir"

cat > "$unit_path" <<EOF
[Unit]
Description=Drop-in configuration lab

[Service]
Type=exec
ExecStart=/bin/bash "$lab_dir/app.sh" "$snapshot_path" base
Environment=APP_COLOR=blue APP_REGION=north
Restart=no
RestartSec=2s
TimeoutStopSec=5s
UMask=0077
StandardOutput=journal
StandardError=journal
EOF

base_checksum=$(sha256sum -- "$unit_path" | awk '{print $1}')
printf 'Checksum unit goc: %s\n' "$base_checksum"
~~~

Đây là định nghĩa gốc **do lab tạo**, không phải unit vendor thật. Các phần tiếp theo giữ nguyên tệp này và thay đổi qua drop-in.

Không có [Install], nên unit là static theo điều kiện thông thường và không cần enable.

~~~bash
systemd-analyze --user verify "$unit_path"
systemctl --user daemon-reload
systemctl --user start "$demo_unit"
~~~

Nếu verify hoặc start báo lỗi, đọc nguyên thông báo và dừng để xử lý phạm vi lab trước khi tiếp tục.

### 9.5. Hàm đối chiếu thông tin với MainPID hiện tại

~~~bash
show_lab_process() {
    local attempt current_pid recorded_pid

    for attempt in {1..20}; do
        current_pid=$(systemctl --user show "$demo_unit" -p MainPID --value)
        recorded_pid=''

        if [ -f "$snapshot_path" ]; then
            recorded_pid=$(awk -F= '$1 == "pid" { print $2; exit }' "$snapshot_path")
        fi

        if [[ "$current_pid" =~ ^[0-9]+$ ]] &&
           (( current_pid > 0 )) &&
           [ "$recorded_pid" = "$current_pid" ]; then
            cat -- "$snapshot_path"
            return 0
        fi
        sleep 0.25
    done

    printf 'Chua ghep duoc snapshot voi MainPID hien tai.\n' >&2
    return 1
}
~~~

Chạy:

~~~bash
show_lab_process
systemctl --user show "$demo_unit" \
  -p FragmentPath -p DropInPaths -p ExecStart -p Environment \
  -p RestartUSec -p MainPID
~~~

Dự kiến variant=base, color=blue, region=north. Nếu helper chưa ghép được, xem trạng thái và log; không đọc một snapshot cũ như dữ liệu của lần chạy mới.

## 10. Lab: thêm drop-in rồi nạp và áp dụng

### 10.1. Thay một biến, giữ biến khác và đổi thuộc tính đơn

~~~bash
mkdir -- "$dropin_dir"

cat > "$dropin_dir/10-environment.conf" <<'EOF'
[Service]
Environment=APP_COLOR=green
RestartSec=4s
EOF
~~~

Ý định:

- APP_COLOR đổi sang green.
- APP_REGION=north từ unit gốc vẫn được giữ.
- RestartSec đổi từ 2s sang 4s.
- Restart=no vẫn giữ nguyên; thay RestartSec không tự bật restart policy.

Đọc chính tệp vừa tạo:

~~~bash
cat -- "$dropin_dir/10-environment.conf"
~~~

Chưa lấy việc nội dung green có trên đĩa làm bằng chứng tiến trình đã đổi.

### 10.2. Thay ExecStart bằng reset đúng mục tiêu

~~~bash
cat > "$dropin_dir/20-command.conf" <<EOF
[Service]
ExecStart=
ExecStart=/bin/bash "$lab_dir/app.sh" "$snapshot_path" custom
EOF
~~~

Ứng dụng vẫn cùng script, nhưng đối số variant sẽ là custom ở lần thực thi dùng cấu hình mới.

Không sửa unit gốc. Không bỏ dòng ExecStart= rỗng để biến thay lệnh thành thêm một lệnh khác.

### 10.3. Xem ba lớp trước daemon-reload

~~~bash
cat -- "$dropin_dir/10-environment.conf" "$dropin_dir/20-command.conf"

systemctl --user show "$demo_unit" \
  -p NeedDaemonReload -p DropInPaths \
  -p ExecStart -p Environment -p RestartUSec -p MainPID

show_lab_process
~~~

Ghi riêng:

1. Tệp trên đĩa đã chứa green và custom.
2. Manager có thể vẫn thể hiện định nghĩa đã nạp trước.
3. Tiến trình đang sống vẫn báo base, blue, north.

Không bắt buộc NeedDaemonReload có một giá trị cố định trong mọi phiên bản/thời điểm; hãy dùng các thuộc tính thực và mốc thao tác làm bằng chứng.

Nếu service đã tự kết thúc, kết luận về “tiến trình đang giữ giá trị cũ” không còn áp dụng. Ghi đúng trạng thái rồi chọn thời điểm làm lại phù hợp.

### 10.4. Verify và daemon-reload

~~~bash
systemd-analyze --user verify "$unit_path"
~~~

Đọc các lỗi/cảnh báo trước khi yêu cầu manager dùng định nghĩa mới. Nếu có lỗi, không restart tác vụ chỉ để xem nó hỏng theo cách nào.

Khi định nghĩa phù hợp:

~~~bash
systemctl --user daemon-reload

systemctl --user cat "$demo_unit"
systemctl --user show "$demo_unit" \
  -p FragmentPath -p DropInPaths -p NeedDaemonReload \
  -p ExecStart -p Environment -p RestartUSec -p MainPID

show_lab_process
~~~

Dự kiến manager thấy:

| Nội dung | Cấu hình đã nạp |
|---|---|
| ExecStart | Script với đối số custom |
| APP_COLOR | green |
| APP_REGION | north |
| RestartSec, qua thuộc tính thời lượng | 4s |
| DropInPaths | Có hai tệp của lab |

Trong khi cùng tiến trình cũ còn chạy, snapshot vẫn là base, blue, north. Đây là kết quả trọng tâm: daemon-reload đã nạp định nghĩa nhưng không tự chạy lại ứng dụng.

### 10.5. Restart rồi kiểm chứng đúng lần chạy

~~~bash
systemctl --user restart "$demo_unit"
show_lab_process
~~~

Dự kiến variant=custom, color=green, region=north, cùng PID khớp MainPID hiện tại.

Đọc trạng thái và log:

~~~bash
systemctl --user show "$demo_unit" \
  -p ActiveState -p SubState -p MainPID -p Result

journalctl --user -u "$demo_unit" --since '-5min' \
  -o short-iso --no-pager
~~~

Log có thể chứa STOP/START của nhiều lần chạy. Ghép theo PID và thời gian; không coi mọi dòng trong cùng journal là một tiến trình.

Nếu user journal không đọc được hoặc không giữ dữ liệu, ghi giới hạn. Snapshot đã ghép MainPID là bằng chứng ứng dụng của lab, nhưng không thay toàn bộ thông tin vòng đời nếu cần phân tích lỗi.

## 11. Lab: thứ tự và hoàn tác từng phần

### 11.1. Tệp sau đổi một giá trị

Tạo một thay đổi khác tên:

~~~bash
cat > "$dropin_dir/90-color.conf" <<'EOF'
[Service]
Environment=APP_COLOR=orange
EOF

systemd-analyze --user verify "$unit_path"
systemctl --user daemon-reload

systemctl --user show "$demo_unit" \
  -p DropInPaths -p Environment -p ExecStart -p RestartUSec
~~~

Trong phạm vi lab, 90-color.conf áp sau 10-environment.conf. APP_COLOR được manager nạp là orange; APP_REGION vẫn north; lệnh custom và RestartSec=4s vẫn từ các cấu hình trước.

Chỉ khi bạn restart, lần chạy mới nhận môi trường này:

~~~bash
systemctl --user restart "$demo_unit"
show_lab_process
~~~

Dự kiến custom, orange, north.

Tên 90 ở đây là một lựa chọn đặt tên để dễ quan sát, không phải một cơ chế bất khả ghi đè. Một tệp khác được áp sau theo quy tắc liên quan vẫn có thể thay kết quả.

### 11.2. Bỏ riêng thay đổi orange

~~~bash
rm -- "$dropin_dir/90-color.conf"
systemctl --user daemon-reload

systemctl --user show "$demo_unit" -p DropInPaths -p Environment
~~~

Dự kiến manager trở về green, không phải blue, vì 10-environment.conf vẫn tồn tại.

Nếu ứng dụng còn là tiến trình orange, snapshot chưa tự đổi:

~~~bash
show_lab_process
~~~

Áp lại môi trường đã hợp nhất:

~~~bash
systemctl --user restart "$demo_unit"
show_lab_process
~~~

Dự kiến custom, green, north. Đây là hoàn tác một lớp, không phải xóa mọi điều chỉnh của unit.

### 11.3. Bỏ hai thay đổi còn lại của lab

~~~bash
rm -- "$dropin_dir/20-command.conf" "$dropin_dir/10-environment.conf"
rmdir -- "$dropin_dir"

systemctl --user daemon-reload
systemctl --user restart "$demo_unit"

systemctl --user show "$demo_unit" \
  -p ExecStart -p Environment -p RestartUSec -p DropInPaths

show_lab_process
~~~

Dự kiến quay về variant=base, color=blue, region=north và RestartSec=2s từ unit gốc.

Không xóa thư mục .d bằng thao tác đệ quy. Nếu rmdir báo còn nội dung, đó là dữ kiện cần kiểm tra vì có thể còn tệp ngoài phạm vi bạn định bỏ.

### 11.4. Xác nhận định nghĩa gốc được giữ nguyên

~~~bash
after_checksum=$(sha256sum -- "$unit_path" | awk '{print $1}')

if [ "$after_checksum" = "$base_checksum" ]; then
    printf 'Unit goc duoc giu nguyen trong lab.\n'
else
    printf 'Unit goc da khac; kiem tra truoc khi ket luan.\n' >&2
fi
~~~

Checksum chỉ xác nhận nội dung tệp chính không đổi so với mốc đã lưu. Nó không thay việc kiểm tra drop-in còn lại, cấu hình manager hoặc hành vi ứng dụng.

### 11.5. Tổng hợp bảng quan sát

| Mốc | Đĩa | Manager sau nạp | Ứng dụng sau bước đã nêu |
|---|---|---|---|
| Baseline | Unit chính | base/blue/north, 2s | base/blue/north |
| Thêm 10 và 20, chưa reload | Có green/custom | Có thể còn baseline | Tiến trình cũ còn baseline |
| Sau daemon-reload | Không đổi tệp thêm | custom/green/north, 4s | Vẫn lần cũ nếu chưa restart |
| Sau restart | Không đổi | custom/green/north, 4s | custom/green/north |
| Thêm 90 rồi reload/restart | Có orange ở tệp sau | custom/orange/north | custom/orange/north |
| Bỏ 90 rồi reload/restart | 10 và 20 còn | custom/green/north | custom/green/north |
| Bỏ 10 và 20, reload/restart | Chỉ còn unit gốc của lab | base/blue/north, 2s | base/blue/north |

Các mục ứng dụng phải được ghép với PID thật. Nếu nó đã tự kết thúc hoặc có cấu hình rộng khác từ môi trường, ghi phần khác biệt thay vì chép bảng như kết quả đo.

### 11.6. Dừng và dọn phạm vi

~~~bash
systemctl --user stop "$demo_unit"

if systemctl --user is-failed --quiet "$demo_unit"; then
    systemctl --user reset-failed "$demo_unit"
fi
~~~

Nếu đã hoàn tất hoàn tác, thư mục drop-in không còn. Nếu bỏ qua một bước trước, kiểm tra và chỉ bỏ đúng các tệp mà bạn đã tạo:

~~~bash
for file_name in 10-environment.conf 20-command.conf 90-color.conf; do
    if [ -f "$dropin_dir/$file_name" ]; then
        rm -- "$dropin_dir/$file_name"
    fi
done

if [ -d "$dropin_dir" ]; then
    rmdir -- "$dropin_dir"
fi

rm -- "$unit_path"
systemctl --user daemon-reload
~~~

Lab không enable, nên không có liên kết enable của bài cần disable. Không xóa thư mục user unit hoặc cấu hình của ứng dụng khác.

Sau khi service đã dừng, xem phạm vi dữ liệu:

~~~bash
printf 'Thu muc sap don: %s\n' "$lab_dir"
ls -la -- "$lab_dir"
~~~

Chỉ dọn các tệp của lab đã xác nhận:

~~~bash
rm -- "$lab_dir/app.sh"
if [ -f "$snapshot_path" ]; then
    rm -- "$snapshot_path"
fi
if [ -f "$snapshot_path.tmp" ]; then
    rm -- "$snapshot_path.tmp"
fi
rmdir -- "$lab_dir"
~~~

Không xóa snapshot khi chương trình còn ghi rồi coi đó là thao tác dừng tiến trình. Nếu có nội dung khác, kiểm tra riêng thay vì xóa rộng.

## 12. Những lỗi cần chẩn đoán theo lớp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Drop-in không có trong DropInPaths | Đúng manager, tên unit, đường tìm kiếm, hậu tố .conf và bước nạp chưa? |
| Tệp có giá trị mới nhưng show còn cũ | Manager đã đọc lại đúng định nghĩa chưa? |
| show mới nhưng ứng dụng còn cũ | Đúng tiến trình/lần chạy chưa; đã áp dụng vòng đời phù hợp chưa? |
| Thêm ExecStart rồi verify báo nhiều lệnh | Bạn muốn thay hay nối thêm; loại service cho phép gì? |
| Một biến biến mất ngoài dự kiến | Có Environment= rỗng hoặc nguồn môi trường khác không? |
| Environment= không thắng EnvironmentFile | Xem quy tắc nguồn môi trường, không chỉ thứ tự các dòng nhìn thấy |
| Dòng After= rỗng không bỏ phụ thuộc | Phụ thuộc không dùng quy tắc reset như ExecStart |
| Một tệp /etc không thắng tệp vendor khác tên | Xem thứ tự tên và toàn bộ nguồn được áp |
| Edit xong manager đã đổi mà chưa gọi reload tay | systemctl edit thông thường có thể đã tự nạp lại |
| Restart vẫn lỗi | Cấu hình, đường dẫn, quyền và ứng dụng mới có đúng không? |
| Bỏ một drop-in không quay về vendor | Các drop-in hoặc định nghĩa thay thế khác còn tồn tại |
| Revert làm mất phần cần giữ | Phạm vi hoàn tác đã quá rộng |
| Sửa [Install] nhưng boot hook cũ vẫn còn | Cần kiểm tra các liên kết cài đặt riêng |

Đừng tạo thêm nhiều tệp “để ép thắng” mà chưa đọc các nguồn đang có. Khi một ứng dụng không đổi, trước tiên xác định lớp nào chưa cập nhật.

Một cấu hình hợp lệ về cú pháp cũng có thể không phù hợp với chương trình. Verify không chứng minh quyền dữ liệu, readiness hoặc tương thích đối số.

## 13. Bài tập tình huống

Các ca sau độc lập và giả định không có nguồn cấu hình ẩn ngoài những nguồn đã nêu.

### Ca A — Thuộc tính đơn và biến môi trường

Unit gốc:

~~~ini
[Service]
RestartSec=2s
Environment=MODE=base REGION=north
~~~

10-site.conf:

~~~ini
[Service]
RestartSec=4s
Environment=MODE=site
~~~

90-test.conf:

~~~ini
[Service]
Environment=MODE=test
~~~

Yêu cầu:

1. Sau hợp nhất, RestartSec, MODE và REGION là gì?
2. Bỏ riêng 90-test.conf rồi nạp lại có làm MODE trở về base không?
3. Một tiến trình đã chạy với MODE=test có tự nhận site chỉ vì daemon-reload không?

### Ca B — Reset Environment

Dùng unit gốc của ca A nhưng chỉ có drop-in:

~~~ini
[Service]
Environment=
Environment=MODE=isolated
~~~

Giả định không có EnvironmentFile hay nguồn nào khác cấp MODE/REGION.

1. MODE và REGION sau hợp nhất thế nào?
2. Tại sao bỏ dòng rỗng lại cho một kết quả khác?
3. Có nên dùng Environment= rỗng nếu mục tiêu chỉ đổi MODE và vẫn cần REGION không?

### Ca C — Ưu tiên đường dẫn và tên tệp

**C1:** Có cùng tên 20-policy.conf ở /usr/lib/systemd/system/demo.service.d và /etc/systemd/system/demo.service.d. Hai tệp đặt một thuộc tính đơn khác nhau.

**C2:** Chỉ có 10-local.conf ở /etc và 90-vendor.conf ở /usr/lib trong các thư mục đúng tên của cùng một service; hai tệp khác tên đặt RestartSec khác nhau. Không có phạm vi đặc biệt khác.

Yêu cầu:

1. C1 chọn tệp cùng tên từ vị trí nào theo quy tắc thông thường đã nêu?
2. C2 có thể chỉ nhìn /etc rồi khẳng định RestartSec của 10-local thắng không?
3. Cần giữ những dữ kiện nào khi báo cáo cấu hình cuối?

### Ca D — Thay lệnh

Một Type=exec có ExecStart gốc. Bạn thêm một ExecStart mới trong drop-in nhưng không có dòng reset.

1. Có thể coi đó chắc chắn là thay lệnh cũ không?
2. Mẫu thay lệnh đúng ý định cần phần nào?
3. Ngoài ExecStart, cần xem những cấu hình nào có thể vẫn đang giả định về chương trình cũ?

### Ca E — Ba lớp chưa đồng bộ

Tại 09:00 ứng dụng chạy PID 7000, mode blue. Tại 09:05 tệp drop-in được đổi thành green. Tại 09:06 daemon-reload thành công; show phản ánh green. Tại 09:07 ứng dụng vẫn PID 7000 và báo blue. Ứng dụng không có cơ chế tự reload.

1. Có mâu thuẫn trong các dữ kiện không?
2. Lớp nào đã đổi, lớp nào chưa?
3. Muốn lần thực thi nhận green, cần cân nhắc bước nào?
4. Có cần daemon-reexec chỉ vì PID cũ còn blue không?

### Ca F — Hoàn tác trong môi trường nhiều người quản trị

Bạn tạo 40-lab.conf. Thư mục .d còn có 10-security.conf và 30-storage.conf thuộc những thay đổi vận hành cần giữ.

1. Nên hoàn tác tệp nào?
2. Vì sao không xóa cả thư mục hoặc dùng revert mà chưa đánh giá?
3. Sau khi bỏ tệp, còn cần kiểm chứng gì?

## 14. Hướng dẫn tự đối chiếu

Hãy trả lời trước khi đọc phần này.

### 14.1. Ca A

1. RestartSec=4s, MODE=test, REGION=north.
2. Không. MODE trở về site từ 10-site.conf; unit gốc base vẫn bị thay bởi nguồn đó.
3. Không. Tiến trình đã nhận môi trường lúc bắt đầu cần vòng đời hoặc cơ chế ứng dụng phù hợp để đổi.

### 14.2. Ca B

1. MODE=isolated; REGION không còn được cấp bởi các dòng Environment theo giả định của đề.
2. Nếu không reset, chỉ đặt MODE mới còn REGION=north được giữ từ unit gốc.
3. Không nên reset toàn bộ danh sách khi mục tiêu chỉ đổi một khóa mà giữ các khóa khác. Cần diễn đạt đúng phạm vi thay đổi.

### 14.3. Ca C

1. Với cùng tên và các đường dẫn đã nêu, bản ở /etc có ưu tiên.
2. Không. Hai tên khác nhau tham gia thứ tự từ điển; 90-vendor.conf áp sau 10-local.conf theo giả định và có thể thay RestartSec.
3. Ghi FragmentPath, các drop-in được chọn, thứ tự và giá trị thuộc tính sau nạp. Khi cần, thêm phiên bản/manager và các phạm vi template/loại unit có liên quan.

### 14.4. Ca D

1. Không. Nó có thể tạo danh sách không hợp lệ cho loại service đó thay vì thay lệnh.
2. Cần dòng ExecStart= rỗng rồi ExecStart mới theo mục tiêu.
3. Xem Type, các lệnh chuẩn bị/sau khởi động, PIDFile nếu có, quy trình stop/reload, danh tính, thư mục và môi trường liên quan. Đổi executable chưa xác nhận tất cả giả định còn đúng.

### 14.5. Ca E

1. Không mâu thuẫn.
2. Đĩa và manager đã đổi; tiến trình PID 7000 vẫn dùng môi trường đã nhận từ trước.
3. Cần một lần thực thi mới theo kế hoạch phù hợp, chẳng hạn restart sau khi xác nhận cấu hình và tác động.
4. Không. daemon-reexec không phải cách thay môi trường của một tiến trình ứng dụng cũ trong tình huống này.

### 14.6. Ca F

1. Bỏ đúng 40-lab.conf do bạn tạo.
2. Các thao tác rộng có thể loại những cấu hình đang được yêu cầu giữ.
3. Nạp lại manager, đọc cấu hình hợp nhất từ các nguồn còn lại và áp dụng/kiểm chứng hành vi ứng dụng theo lớp đã thay.

## 15. Mẫu bàn giao một thay đổi drop-in

~~~text
Tên unit và manager:
Mục tiêu cụ thể:
Định nghĩa chính và các drop-in trước:
Thuộc tính trước:
Đường dẫn drop-in đã tạo/sửa:
Thuộc tính đơn/danh sách và thao tác reset:
Kết quả verify:
Daemon-reload đã thực hiện hoặc do edit tự thực hiện:
Thuộc tính manager sau:
Vòng đời/reload ứng dụng đã thực hiện:
PID/lần chạy và bằng chứng chức năng sau:
Giới hạn hoặc dữ kiện chưa có:
Cách hoàn tác đúng phạm vi:
Cấu hình còn lại sau hoàn tác:
~~~

Một thay đổi drop-in được kiểm chứng khi bạn chỉ ra được nguồn cấu hình, kết quả hợp nhất và thời điểm ứng dụng nhận nó. Việc đọc đủ ba lớp giúp tránh sửa thêm cấu hình khi vấn đề thực sự chỉ nằm ở bước nạp hoặc vòng đời tiến trình.
