# Theo dõi nhiệt độ, pin và chế độ tiết kiệm điện

Một laptop có thể giảm nhiệt độ sau khi chuyển sang chế độ tiết kiệm điện nhưng mất nhiều thời gian hơn để hoàn thành công việc. Một pin đang hiển thị `80%` cũng có thể chỉ còn một phần khả năng tích điện ban đầu. Muốn đánh giá tình trạng máy, cần hiểu từng số đo biểu diễn gì và thu chúng trong điều kiện nào.

Bài học này hướng dẫn quan sát nhiệt độ, nguồn điện, pin và power profile trên Ubuntu. Mục tiêu là chọn công cụ đúng, đọc đơn vị đúng và thiết kế một phép so sánh có thể giải thích. Những nguyên tắc về tải, nhiệt và năng lượng cũng áp dụng khi quản trị máy chủ, dù máy chủ có thể không có pin hoặc dùng hệ thống giám sát phần cứng riêng.

## Mục tiêu và phạm vi thực hành

Sau bài học, bạn cần:

- Đọc nhiệt độ theo đúng cảm biến, nhãn và đơn vị.
- Phân biệt mức pin hiện tại, dung lượng khi đầy, dung lượng thiết kế và công suất.
- Xem nguồn đang dùng, trạng thái sạc/xả và các giới hạn của ước tính thời gian.
- Xem power profile đang hoạt động và những lựa chọn máy thực sự hỗ trợ.
- Nhận ra nhiều công cụ quản lý điện có thể ghi đè cùng thiết lập.
- So sánh nhiệt, thời gian hoàn thành và năng lượng với một công việc tương đương.
- Lập hồ sơ chẩn đoán mà không tự thay đổi ngưỡng bảo vệ hoặc điều khiển quạt.

Phần thực hành bắt buộc chỉ đọc. Ví dụ chuyển power profile là thao tác thay đổi, được trình bày riêng cho một phép thử đã được phép trên máy của bạn. Bài không yêu cầu gây tải nặng, xả pin cạn, hiệu chỉnh pin, dò chip tự động, thay ngưỡng nhiệt hoặc tắt dịch vụ bảo vệ nhiệt.

Tên cảm biến, đường thiết bị và các con số trong đầu ra mẫu là minh họa. Không dùng chúng làm ngưỡng an toàn chung hoặc bằng chứng về cấu hình sẵn có của mọi máy Ubuntu.

## 1. Ba nhóm dữ kiện cần quan sát cùng nhau

| Nhóm | Câu hỏi cần trả lời | Ví dụ dữ kiện |
|---|---|---|
| Nhiệt và làm mát | Thành phần nào nóng, trong điều kiện nào? | Cảm biến, nhiệt độ, nhãn, quạt, thời gian và công việc |
| Nguồn và pin | Máy dùng nguồn nào, pin còn gì, đang sạc hay xả? | Trạng thái, phần trăm, Wh, W, thông tin đầy/thiết kế |
| Chính sách điện | Thành phần nào đặt ưu tiên hiệu năng và năng lượng? | Power profile, backend quản lý, điều kiện chuyển tự động |

Một số đo rời dễ gây hiểu nhầm:

- `72 °C` chưa có ý nghĩa đầy đủ nếu không biết đó là CPU, GPU, SSD hay một cảm biến khác.
- `80%` chưa đủ nếu không biết là mức pin còn lại hay một chỉ số khả năng tích điện.
- `12 W` chỉ mô tả công suất theo phạm vi của nguồn đo, không phải năng lượng dùng trong cả công việc.
- `power-saver` là tên một profile; không bảo đảm mọi thiết bị đều tiêu thụ ít hơn trong mọi tình huống.

Cách ghi quan sát nên nối các dữ kiện:

```text
Máy: laptop vật lý, kernel đã ghi trong hồ sơ.
Nguồn: đang xả pin, không sạc.
Công việc: phát cùng tệp video ở cùng độ sáng và độ phân giải.
Chính sách: profile đang dùng được đọc trước và sau khoảng đo.
Nhiệt: cùng cảm biến CPU package, không trộn với nhiệt SSD.
Pin: năng lượng đầu/cuối cùng đơn vị, kèm thời gian.
Giới hạn: chưa kiểm tra công việc khác hoặc vòng đời suspend.
```

Nếu đang trong máy ảo hoặc container, số cảm biến và pin nhìn thấy có thể vắng hoặc không phản ánh đầy đủ host. Ghi đúng phạm vi trước khi diễn giải “không có cảm biến” hay “không có pin”.

## 2. Công cụ và môi trường trên Ubuntu

Kiểm tra công cụ đã có:

```bash
command -v sensors
command -v upower
command -v powerprofilesctl
```

Ghi môi trường:

```bash
cat /etc/os-release
uname -r
```

`sensors` thường được cung cấp bởi `lm-sensors`; `upower` là client của dịch vụ UPower; `powerprofilesctl` dùng để giao tiếp với cơ chế quản lý profile tương ứng. Một bản Ubuntu Server tối giản không bắt buộc cài các thành phần desktop này.

Nếu cần bổ sung công cụ trên máy thực hành và đã được phép cài gói, ví dụ có thể cài:

```bash
sudo apt install lm-sensors upower
```

Đây là thay đổi gói, không phải thao tác đọc. Không bắt buộc cài thêm khi mục tiêu chỉ là phân tích đầu ra mẫu hoặc khi hệ thống đã dùng một cơ chế giám sát khác.

Không cài một power manager mới chỉ để có cùng tên lệnh trong bài. Trước hết xác định công cụ và dịch vụ máy đang sử dụng. Một công cụ quản lý mới có thể thay thế hoặc xung đột với thành phần hiện tại.

Với công cụ đã có, xem trợ giúp và phiên bản phù hợp:

```bash
sensors --version
upower --version
powerprofilesctl --help
```

Một số lệnh hoặc trường mới không có trong các LTS cũ. Dùng tập giao diện được bản cài đặt hỗ trợ, ghi lại những gì vắng và không coi đó mặc định là phần cứng hỏng.

## 3. Đọc nhiệt độ bằng sensors

Bắt đầu:

```bash
sensors
```

Ví dụ giả định, rút gọn:

```text
coretemp-isa-0000
Adapter: ISA adapter
Package id 0:  +58.0°C  (high = +85.0°C, crit = +100.0°C)
Core 0:        +54.0°C  (high = +85.0°C, crit = +100.0°C)

nvme-pci-0100
Adapter: PCI adapter
Composite:    +42.0°C
```

Các số trên chỉ để tập đọc. Không lấy `85` hoặc `100` làm ngưỡng dùng cho máy khác.

Đọc theo nhóm:

1. Tên chip/thiết bị giúp biết nguồn thông tin.
2. Nhãn như `Package id 0`, `Core 0` hoặc `Composite` xác định kênh được trình bày.
3. Giá trị hiện tại phải được đọc cùng đơn vị.
4. Ngưỡng, nếu có, là thuộc tính của kênh và nguồn cung cấp, không phải một kết luận chung cho mọi thành phần.

`sensors` hiển thị dữ liệu qua libsensors. Chế độ `-s` lại dùng để áp dụng các câu lệnh thiết lập trong cấu hình, nên không thuộc phần quan sát này. [sensors(1)](https://manpages.debian.org/bookworm/lm-sensors/sensors.1.en.html).

### Nhãn và phần cứng không có ánh xạ chung

Không mặc định `temp1` luôn là CPU hoặc `fan1` luôn là quạt CPU. Kết nối cảm biến, nhãn và phép chuyển đổi có thể khác theo bo mạch. Các thuộc tính hwmon cũng có thể không được cung cấp đầy đủ. [Quy tắc hwmon của kernel](https://docs.kernel.org/hwmon/sysfs-interface.html).

Nếu một nhãn chưa rõ, ghi tên nguồn và nhãn nguyên văn. Không đổi tên kênh theo cảm giác chỉ để bảng theo dõi dễ nhìn.

Một máy có thể hiển thị cùng nguồn nhiệt qua nhiều giao diện. Không coi hai dòng gần giống nhau là hai phép đo độc lập và lấy trung bình để tăng độ tin cậy. Trước hết xác định chúng có cùng nguồn hay không.

### Một mức nhiệt phải được đánh giá trong điều kiện cụ thể

Nhiệt độ phụ thuộc tải, nhiệt môi trường, luồng khí, trạng thái sạc, chính sách hiệu năng và thời gian kể từ lúc bắt đầu công việc. Một đỉnh ngắn và một giai đoạn duy trì có cùng số cao nhất nhưng ý nghĩa vận hành khác nhau.

Không có một ngưỡng Celsius chung để phân loại mọi CPU, SSD, GPU và pin. Dùng tài liệu của thành phần/nền tảng cùng các dấu hiệu như cảnh báo, giảm hiệu năng do giới hạn nhiệt hoặc tắt máy. Không lấy ngưỡng tới hạn làm mục tiêu vận hành.

Khi cảm thấy máy chậm, cần kiểm tra nhiệt song song với công việc và các giới hạn khác. Tần số thấp có thể do nhàn rỗi, chính sách điện hoặc giới hạn nguồn; chưa đủ để gọi là thermal throttling.

### Quạt quay 0 RPM chưa xác định được nguyên nhân

`0 RPM` có thể phù hợp với chế độ dừng quạt ở tải nhẹ, cũng có thể là cảm biến không được cung cấp đúng hoặc quạt cần được kiểm tra. Cần biết máy có quạt đó hay không, kênh nào đang được đọc, trạng thái nhiệt và chính sách nền tảng.

Không ép PWM hoặc tắt điều khiển tự động để “thử quạt” trong bài quan sát. Các thao tác đó thay đổi hệ thống làm mát và cần quy trình riêng theo phần cứng.

Nếu một giá trị liên tục bất hợp lý, chưa vội coi máy đang ở nhiệt độ đó. Đối chiếu nhãn, driver, trạng thái kênh và nguồn giám sát khác phù hợp; một kênh không kết nối hoặc dữ liệu lỗi cần được ghi nhận đúng.

## 4. Lấy nhiều mẫu mà không tạo thêm vấn đề đo lường

Để quan sát một khoảng ngắn:

```bash
watch -n 5 sensors
```

Thoát bằng `Ctrl+C`. `5` giây là khoảng minh họa cho quan sát thủ công, không phải yêu cầu cho mọi hệ thống.

Tốc độ đọc dày hơn tốc độ cập nhật cảm biến không tạo thêm dữ liệu vật lý mới. Công cụ theo dõi cũng dùng tài nguyên; không cần đọc liên tục mỗi phần nhỏ của giây chỉ để quan sát một laptop đang nhàn rỗi.

Khi lưu kết quả, kèm dấu thời gian:

```bash
date --iso-8601=seconds
sensors
```

Hai lệnh tạo một ảnh chụp có mốc gần nhau, không phải phép đo đồng thời tuyệt đối. Nếu đang theo dõi sự kiện nhanh, cần công cụ và phương pháp phù hợp hơn.

Có thể dùng `sensors -u` để xem tên trường chi tiết hoặc `sensors -j` khi phiên bản hỗ trợ đầu ra JSON. Đừng giả định một giá trị từ các chế độ này có cùng đơn vị số nguyên với tệp sysfs chỉ vì tên trường giống nhau; cần hiểu giao diện đang đọc.

Điều có ích hơn một danh sách dài là một chuỗi có chú thích: lúc nhàn rỗi, khi bắt đầu công việc đã định, khi công việc ổn định và khi kết thúc. Không cần chạy stress test để tạo nhiệt độ cao cho bài.

## 5. Quan sát sysfs khi cần đối chiếu

Ưu tiên công cụ đã hiểu nhãn và phép chuyển đổi. Sysfs có ích để xem nguồn hoặc giải thích dữ liệu, nhưng không nên đọc mọi tệp rồi đoán đơn vị.

Để xem các nguồn hwmon hiện có:

```bash
for hw in /sys/class/hwmon/hwmon*; do
    [ -d "$hw" ] || continue
    printf '%s: ' "$hw"
    cat "$hw/name"
done
```

Tên `hwmon0` hoặc `hwmon1` có thể đổi theo quá trình phát hiện. Sau khi xác định một nguồn thực tế, mới chọn thuộc tính của nó. Không gắn ý nghĩa “CPU luôn ở hwmon0” vào script vận hành.

Với kênh nhiệt chuẩn hwmon thông thường, giá trị sysfs được biểu diễn theo milli-độ Celsius: `58000` tương ứng `58 °C`. Một số phần cứng có cách biểu diễn đặc biệt cần phép chuyển đổi, vì vậy phải đối chiếu ABI/driver và không áp một phép chia cho mọi tệp có chữ `temp`. [Thuộc tính hwmon](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-class-hwmon).

Các thermal zone dưới `/sys/class/thermal` là một góc nhìn khác. Nếu khảo sát chúng, đọc `type` và tài liệu giao diện để hiểu zone; không mặc định `thermal_zone0` là nhiệt CPU cần dùng. Các trip point và cooling device thuộc cơ chế quản lý nhiệt, không phải các tệp cần chỉnh để số đo trông tốt hơn. [Giao diện thermal của kernel](https://docs.kernel.org/driver-api/thermal/sysfs-api.html).

### Không chạy dò chip tự động như một bước đọc thường xuyên

`sensors-detect` thăm dò phần cứng để nhận dạng chip; nó không chỉ in dữ liệu cảm biến đã có. Tài liệu công cụ nêu việc dò có thể ảnh hưởng tới phần cứng/hệ thống và không bảo đảm an toàn cho mọi cấu hình. Vì vậy bài này không yêu cầu chạy `sensors-detect --auto`. [sensors-detect(8)](https://manpages.debian.org/bookworm/lm-sensors/sensors-detect.8.en.html).

Nếu `sensors` không có dữ liệu, kiểm tra môi trường, khả năng kernel/driver và tài liệu máy trước. “Không có cảm biến được xuất” không có nghĩa máy không tỏa nhiệt hoặc các bảo vệ nhiệt chắc chắn không tồn tại.

## 6. Xem pin và nguồn bằng UPower

Trên máy có UPower, liệt kê các đối tượng:

```bash
upower -e
```

Ví dụ:

```text
/org/freedesktop/UPower/devices/line_power_AC
/org/freedesktop/UPower/devices/battery_BAT1
/org/freedesktop/UPower/devices/DisplayDevice
```

Không mặc định pin luôn tên `BAT0`. Dùng đối tượng thực tế được liệt kê rồi xem:

```bash
upower -i /org/freedesktop/UPower/devices/battery_BAT1
```

Nếu có nhiều pin hoặc pin ngoại vi, không lấy dòng đầu chứa chữ `battery` rồi coi đó là pin cấp điện cho laptop. Xem loại, đường gốc, model và vai trò của đối tượng. `DisplayDevice` là đối tượng phục vụ hiển thị tổng hợp, không mặc định là một viên pin vật lý khác để cộng thêm.

Các chế độ `-e` và `-i` dùng để liệt kê/xem. Có thể theo dõi thay đổi bằng `upower --monitor-detail` khi cần, rồi thoát bằng `Ctrl+C`. [Công cụ upower](https://upower.freedesktop.org/docs/upower.1.html).

### Đọc đầu ra minh họa

```text
native-path:          BAT1
power supply:         yes
updated:              <thoi diem gan lan doc>
state:                discharging
energy:               18 Wh
energy-empty:         0 Wh
energy-full:          36 Wh
energy-full-design:   48 Wh
energy-rate:          9 W
percentage:           50%
capacity:             75%
time to empty:        2.0 hours
```

Đây là bộ dữ liệu giả định nhất quán để học cách phân biệt các trường. Không phải mọi thiết bị đều cung cấp tất cả chúng.

| Trường | Câu hỏi nó giúp trả lời |
|---|---|
| `state` | Pin đang sạc, xả, đầy hay một trạng thái khác? |
| `energy` | Năng lượng đang được báo là bao nhiêu? |
| `energy-full` | Năng lượng tương ứng trạng thái đầy hiện được báo là bao nhiêu? |
| `energy-full-design` | Mức đầy thiết kế là bao nhiêu? |
| `energy-rate` | Tốc độ dòng năng lượng theo phép đo của nguồn, với đơn vị W |
| `percentage` | Mức còn lại hiện tại theo phần trăm |
| `capacity` | Chỉ số khả năng tích điện so với thiết kế mà UPower trình bày |
| `time to empty` | Ước tính thời gian còn lại theo thông tin hiện tại |
| `updated` | Dữ liệu đã được cập nhật khi nào? |

UPower có các thuộc tính riêng cho năng lượng, trạng thái, phần trăm và thời gian; một số thuộc tính không có ý nghĩa hoặc không được cung cấp ở mọi loại nguồn. Đọc giá trị cùng loại thiết bị và độ mới của dữ liệu. [Giao diện thiết bị UPower](https://upower.freedesktop.org/docs/Device.html).

Không coi một thuộc tính vắng hoặc giá trị không xác định là bằng chứng pin không còn năng lượng. Nếu dữ liệu bất hợp lý, kiểm tra trạng thái và nguồn báo trước khi làm phép tính.

## 7. Phân biệt mức pin, khả năng tích điện và công suất

Từ ví dụ, với `energy-empty = 0 Wh`:

```text
Mức còn lại so với đầy hiện tại:
18 Wh / 36 Wh × 100 = 50%

Tỷ lệ đầy hiện tại so với thiết kế:
36 Wh / 48 Wh × 100 = 75%
```

Hai tỷ lệ trả lời hai câu hỏi khác nhau. Pin có thể được sạc tới `100%` của mức đầy hiện tại nhưng mức đầy đó thấp hơn thiết kế ban đầu.

Trong trường hợp có mức rỗng khác không, ước tính phần năng lượng sử dụng được cần tính tới mốc đó. Một số thiết bị chỉ báo phần trăm mà không báo đầy đủ các giá trị năng lượng; không tự tạo số Wh từ phần trăm nếu không có cơ sở.

### Một tỷ lệ không phải chẩn đoán toàn bộ tình trạng pin

Tỷ lệ đầy/thiết kế là dữ kiện về khả năng tích điện được báo, không phải xét nghiệm đầy đủ tình trạng phần cứng. Nó có thể chịu ảnh hưởng của độ chính xác bộ đo, tuổi pin, nhiệt và cách firmware cập nhật ước tính.

Không dùng một lần đọc thấp hơn một con số cố định để tự quyết định pin phải thay. Xem xu hướng qua thời gian, thời lượng thực tế, trạng thái phần cứng và hướng dẫn của nhà sản xuất. Tương tự, chỉ báo `health` kiểu “Good” của một giao diện không đồng nghĩa dung lượng hiện tại bằng thiết kế.

Nếu pin có dấu hiệu phồng, hư hỏng hoặc nóng bất thường, dừng phép thử pin và xử lý theo hướng dẫn phần cứng phù hợp. Chế độ tiết kiệm điện không phải cách sửa những tình trạng đó.

### W là tốc độ, Wh là lượng năng lượng

`9 W` là công suất. `18 Wh` là năng lượng. Nếu công suất xả giữ không đổi và toàn bộ `18 Wh` được coi là sử dụng được, ước tính đơn giản là:

```text
Thời gian ≈ 18 Wh / 9 W = 2 giờ
```

Đây là mô hình có giả định, không phải lời hứa máy sẽ chạy đúng hai giờ. Tải thay đổi, độ sáng, mạng, GPU, mức pin và chính sách có thể làm tốc độ tiêu thụ đổi sau vài giây.

Ở chiều ngược lại:

```text
Năng lượng ≈ Công suất trung bình × Thời gian
```

Phải dùng đúng đơn vị thời gian: `10` phút là `1/6` giờ, không phải `10` giờ. Nếu công suất biến thiên, cần dữ liệu trung bình hoặc chênh lệch năng lượng phù hợp theo cả khoảng, không lấy một mẫu cao nhất làm mức tiêu thụ của toàn bộ công việc.

### Ước tính thời gian còn lại có thể nhảy

Sau khi mở ứng dụng nặng, thời gian còn lại có thể giảm nhanh; khi công việc kết thúc, ước tính có thể tăng. Điều đó không tự chứng minh pin được sạc trở lại. Nó có thể phản ánh cách dự báo sử dụng tốc độ tiêu thụ gần đây.

Đọc thêm trạng thái sạc/xả và năng lượng. Khi máy đang sạc, một con số tốc độ năng lượng không phải phép đo trực tiếp toàn bộ công suất từ ổ điện mà hệ thống sử dụng. Muốn đo phía nguồn AC, cần thiết bị đo/phương pháp tương ứng.

Không quy một chỉ số CPU package power thành công suất toàn laptop. Màn hình, GPU, bộ nhớ, thiết bị và tổn hao cũng nằm trong bức tranh năng lượng, còn phạm vi mỗi bộ đo khác nhau.

## 8. Đọc power_supply trong sysfs

Kernel cung cấp lớp nguồn điện dưới:

```text
/sys/class/power_supply/
```

Liệt kê các đối tượng hiện có:

```bash
ls /sys/class/power_supply
```

Tên có thể là `BAT0`, `BAT1`, `AC`, `ADP1`, nguồn USB hoặc tên khác. Máy không có pin có thể không có đối tượng kiểu battery.

Xem loại của từng đối tượng:

```bash
for supply in /sys/class/power_supply/*; do
    [ -d "$supply" ] || continue
    printf '%s: ' "$supply"
    if [ -r "$supply/type" ]; then
        cat "$supply/type"
    fi
done
```

Sau khi đã chọn đúng pin thực tế, ví dụ `BAT1`:

```bash
cat /sys/class/power_supply/BAT1/status
cat /sys/class/power_supply/BAT1/capacity
```

Không có tệp là một giới hạn của driver/giao diện cần ghi nhận; không tạo các tệp còn thiếu bằng tay.

### Các họ đơn vị không được trộn

| Thuộc tính sysfs chuẩn | Đơn vị/cách đọc |
|---|---|
| `energy_now`, `energy_full`, `energy_full_design` | µWh |
| `charge_now`, `charge_full`, `charge_full_design` | µAh |
| `power_now` | µW |
| `current_now` | µA |
| `voltage_now` | µV |
| `capacity` | Phần trăm mức còn lại |
| `temp` trong lớp power_supply | Thường theo một phần mười độ Celsius theo ABI này |
| `cycle_count` | Số chu kỳ được thiết bị/driver báo, nếu có |

Lớp power_supply phân biệt rõ charge, energy và capacity, và không bắt buộc thiết bị cung cấp mọi thuộc tính. [Lớp nguồn điện của kernel](https://docs.kernel.org/power/power_supply_class.html).

Các ví dụ chuyển đổi:

```text
energy_now = 18000000 µWh -> 18 Wh
power_now  =  9000000 µW  -> 9 W
voltage_now = 12000000 µV -> 12 V
temp = 320               -> 32 °C theo thuộc tính power_supply chuẩn
```

Đừng chia `temp=320` của pin cho `1000` chỉ vì vừa đọc nhiệt độ hwmon. Các giao diện có thể dùng đơn vị khác nhau cho trường có tên giống nhau.

`µAh` đo điện lượng, `µWh` đo năng lượng. Không chia `energy_now` cho `current_now` rồi báo thời gian. Nếu chỉ có điện lượng và dòng, dùng cặp đúng đơn vị với các giả định phù hợp; không trộn hai họ.

### Cùng tên capacity, hai cách trình bày cần phân biệt

| Nơi đọc | Ý nghĩa cần giữ trong bài |
|---|---|
| `/sys/class/power_supply/.../capacity` | Mức còn lại theo phần trăm |
| Trường `capacity` trong đầu ra pin UPower | Khả năng tích điện so với thiết kế được UPower trình bày |
| Trường `percentage` trong UPower | Mức còn lại hiện tại |

Trong ví dụ `50%` mức còn lại và `75%` khả năng tích điện, hai nguồn có thể báo `capacity` bằng các số khác nhau mà không mâu thuẫn. Khi ghi báo cáo, kèm nguồn và tên trường; đừng chỉ ghi “capacity = 75”.

### Nhiều pin và các trường thiếu

Với máy có nhiều pin, không cộng trực tiếp các phần trăm. Pin `50%` và pin `50%` không tạo thành `100%` cho máy. Nếu tổng hợp năng lượng, cần các giá trị tương thích và cùng thời điểm, biết rõ vai trò và mốc đầy/rỗng.

Không cộng µAh của các pin khác điện áp rồi coi kết quả là dung lượng năng lượng. Nếu không có thông tin đủ để tổng hợp, dùng đối tượng tổng hợp được hệ thống hỗ trợ hoặc trình bày từng pin riêng với giới hạn rõ ràng.

`cycle_count` không có hoặc không xác định không có nghĩa chắc chắn pin chưa từng được sạc. Chu kỳ cũng không đơn giản là số lần cắm sạc. Dùng định nghĩa và khả năng báo của thiết bị.

## 9. Đang cắm nguồn không đồng nghĩa pin đang sạc

Xem đối tượng nguồn ngoài thực tế, ví dụ:

```bash
cat /sys/class/power_supply/AC/online
```

Nếu máy không có tên `AC`, chọn đúng đối tượng đã liệt kê. Không tạo hoặc đổi tên để khớp ví dụ.

`online` và trạng thái pin là hai loại dữ kiện. Có nguồn được báo online nhưng pin có thể đang đầy, tạm ngừng sạc do chính sách/ngưỡng, bị giới hạn theo điều kiện hoặc đang gặp vấn đề cần điều tra. Một bộ nguồn/cáp/đường kết nối cũng cần đáp ứng yêu cầu của nền tảng.

Nếu pin dừng quanh một mức nhất định, kiểm tra tính năng giới hạn sạc mà máy thực sự hỗ trợ trước khi kết luận hỏng. Một số phần cứng có `charge_control_start_threshold` hoặc `charge_control_end_threshold`; có thuộc tính nào và cách áp dụng phụ thuộc driver/phần cứng. [ABI power_supply](https://github.com/torvalds/linux/blob/master/Documentation/ABI/testing/sysfs-class-power).

Không có một lệnh đặt ngưỡng `80%` chung dùng được cho mọi laptop. Bài này chỉ đọc ngưỡng đang có khi phù hợp, không ghi sysfs hay cài một công cụ mới để ép máy hỗ trợ.

Phân biệt ba mục tiêu:

- Profile tiết kiệm điện tác động tới cách dùng năng lượng/hiệu năng.
- Ngưỡng sạc giới hạn hành vi sạc theo khả năng nền tảng.
- Hành động khi pin yếu bảo vệ phiên làm việc theo chính sách hệ thống.

Đổi một mục không tự đổi hai mục còn lại. Nếu thử nguồn hoặc chính sách sạc, ghi riêng mục đã đổi để không nhầm nguyên nhân.

## 10. Xem chế độ tiết kiệm điện bằng power profile

Trên Ubuntu Desktop có giao diện phù hợp, mục Power trong Settings cho phép chọn các chế độ như Balanced, Power Saver và Performance khi phần cứng/backend hỗ trợ. Chế độ có thể vắng hoặc bị hạn chế theo nền tảng và trạng thái máy. [Chọn power profile trên Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/power-profile.html.tr).

Không cần bật Performance để chứng minh máy hỗ trợ quản lý điện. Bài quan sát chỉ cần biết các lựa chọn thực tế và chế độ đang hoạt động.

Với client có sẵn:

```bash
powerprofilesctl list
powerprofilesctl get
```

`list` cho biết các profile được cung cấp; `get` cho biết profile đang hoạt động. Một số bản còn có `list-holds` để xem yêu cầu giữ profile của ứng dụng. Tra `--help` trước khi dùng tùy chọn ngoài giao diện cơ bản. [powerprofilesctl của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/powerprofilesctl.1.html).

### Cách đọc các tên chế độ

| Tên thường gặp | Ý định chính sách | Điều không nên suy ra |
|---|---|---|
| `power-saver` | Ưu tiên giảm sử dụng năng lượng theo khả năng backend | Mọi tác vụ đều dùng ít Wh hơn hoặc mọi thiết bị đều được ngủ |
| `balanced` | Cân bằng đáp ứng và năng lượng | Đây là cấu hình tối ưu tuyệt đối cho mọi công việc |
| `performance` | Ưu tiên hiệu năng trong giới hạn máy | Vượt được giới hạn nhiệt/nguồn hoặc luôn chạy nhanh hơn |

Tác động cụ thể phụ thuộc driver, firmware nền tảng và backend. Một máy có thể chỉ cung cấp hai lựa chọn; một máy khác có driver placeholder hoặc thông tin giới hạn. Ghi nguyên kết quả và môi trường trước khi đề xuất thay đổi.

Nếu lệnh báo không liên lạc được dịch vụ, chưa kết luận CPU không hỗ trợ tiết kiệm điện. Có thể thiếu client/backend, dịch vụ không hoạt động hoặc cơ chế quản lý máy dùng giao diện khác.

### Tên profile không phải số đo

Đọc `power-saver` chỉ xác nhận chính sách được backend báo là đang dùng. Nó chưa đo công suất toàn máy, nhiệt độ hay thời lượng pin thực tế.

Cùng một profile có thể cho mức tiêu thụ khác nhau khi độ sáng màn hình, ứng dụng hoặc thiết bị thay đổi. Vì thế kết quả đo phải ghi cả profile lẫn điều kiện công việc.

Không dùng một lần chụp `get` làm bằng chứng rằng profile giữ nguyên cả ngày. Desktop có thể có chính sách pin yếu, ứng dụng có thể yêu cầu profile, và thay đổi nguồn hoặc thành phần quản lý khác có thể làm trạng thái đổi theo cấu hình.

## 11. Thử chuyển profile và trả lại trạng thái đã ghi nhận

Đây là phần thao tác thay đổi, chỉ dành cho phép thử được phép trên máy riêng. Không cần chạy để hoàn thành phần thực hành chỉ đọc.

### Trước khi đổi

1. Đọc danh sách hỗ trợ và profile hiện tại.
2. Ghi profile cũ ra ghi chép để không phụ thuộc một biến shell.
3. Xác định một công việc thử cùng chỉ số cần đo.
4. Ghi nguồn, mức pin, nhiệt ban đầu, độ sáng và các yếu tố liên quan.
5. Chuẩn bị tiêu chí dừng và cách trả profile cũ.

Có thể lưu tên đã đọc trong cùng phiên Bash:

```bash
initial_profile=$(powerprofilesctl get)
printf 'Profile truoc phep thu: %s\n' "$initial_profile"
```

Chỉ tiếp tục khi lệnh đọc thành công, tên đã được kiểm tra và ghi lại. Biến này không giữ qua mọi phiên terminal.

### Áp dụng profile được hỗ trợ

Nếu `power-saver` thực sự nằm trong danh sách, lệnh ví dụ là:

```bash
powerprofilesctl set power-saver
```

Quyền thao tác phụ thuộc chính sách phiên làm việc. Nếu bị từ chối, kiểm tra quyền theo quản trị của máy; không tự sửa chính sách để bỏ qua yêu cầu đó.

Đọc lại:

```bash
powerprofilesctl get
```

Sau đó quan sát công việc và các chỉ số đã chọn. Nếu lệnh thành công nhưng trạng thái đổi lại sau đó, điều tra sự kiện/chủ thể ghi thay vì lặp lệnh liên tục.

`set` là thay đổi chính sách, không tự hết hiệu lực khi lệnh kết thúc hoặc khi đóng terminal. Thời gian duy trì và việc áp dụng lại qua các sự kiện phụ thuộc backend/chính sách máy; cần kiểm tra đúng vòng đời cần dùng.

### Trả lại profile trước thử nghiệm

Nếu vẫn ở phiên đã lưu và đã đối chiếu tên gốc, dùng:

```bash
powerprofilesctl set "$initial_profile"
powerprofilesctl get
```

Không chạy khi biến rỗng hoặc không biết nguồn gốc. Nếu mất phiên, lấy tên từ ghi chép và xác minh nó vẫn hợp lệ. Không mặc định mọi máy ban đầu đều dùng `balanced`.

Việc trả profile cũ không hoàn lại năng lượng đã dùng hoặc thời gian công việc đã trôi qua. Nhiệt độ cũng có quán tính; không kỳ vọng ngay lập tức quay về số nền.

Nếu đã tạo thêm chính sách tự động hoặc thay cấu hình backend trong một công việc khác, phải khôi phục cả nguồn đó. Chỉ đặt lại profile hiện tại có thể bị chính sách còn tồn tại áp dụng lại sau sự kiện tiếp theo.

## 12. Chỉ dùng một nguồn quản lý có chủ đích

Một hệ thống có thể có power-profiles-daemon, TLP, tuned hoặc công cụ của nhà sản xuất. Các phiên bản mới còn có backend tương thích cùng giao diện profile. Không suy từ việc có `powerprofilesctl` rằng mọi máy nhất định đang dùng cùng một daemon hoặc cùng cách điều chỉnh.

Nếu máy thực tế dùng power-profiles-daemon trên systemd, có thể xem:

```bash
systemctl status power-profiles-daemon.service --no-pager
journalctl -b -u power-profiles-daemon.service --no-pager
```

Nếu dùng backend khác, xem đúng service tương ứng. Không khởi động mọi dịch vụ có tên liên quan để thử; một số chức năng được áp dụng theo sự kiện, nên trạng thái một unit cũng phải đọc theo thiết kế của công cụ.

Các công cụ có thể chạm cùng thiết lập kernel và ghi đè nhau. TLP mô tả xung đột với power-profiles-daemon và các power manager khác; cách tích hợp phụ thuộc phiên bản. Không cài TLP chồng lên cấu hình hiện tại chỉ vì muốn “thêm tiết kiệm”. [TLP và các công cụ quản lý điện khác](https://linrunner.de/tlp/faq/conflicts.html).

### Phân biệt các vai trò có thể cùng tồn tại

| Vai trò | Ví dụ trách nhiệm |
|---|---|
| Power profile | Ưu tiên hiệu năng/năng lượng theo chính sách |
| Quản lý nhiệt | Phản ứng với điều kiện nhiệt và cơ chế làm mát |
| Cài đặt desktop | Độ sáng, tắt màn hình, tự suspend theo phiên |
| Quản lý sạc | Ngưỡng/chính sách sạc theo phần cứng |
| Cơ chế kernel/firmware | Các giới hạn và điều khiển thấp hơn |
| Công cụ giám sát | Thu số đo, lịch sử và cảnh báo |

Có nhiều thành phần không tự có nghĩa xung đột. Cần biết chúng có ghi cùng tham số hay không và ai được thiết kế làm nguồn quản lý. Đừng tắt thermal daemon hoặc bảo vệ kernel chỉ để giữ một profile/tần số theo ý muốn.

Một kiểu lỗi cần dựng dòng thời gian:

```text
09:00  Người vận hành chọn profile A.
09:05  Nguồn điện thay đổi.
09:05  Công cụ/chính sách đang quản lý áp dụng profile B.
09:10  get hiển thị B.
```

Chỉ đọc B không chỉ ra duy nhất thành phần gây thay đổi. Kết hợp nhật ký, cấu hình và sự kiện; nếu phiên bản hỗ trợ, xem các profile hold hiện có. Sửa ở chính sách quản lý đã xác định thay vì tạo một vòng lặp cưỡng ép A.

## 13. Power profile khác CPU governor

Một câu hỏi thường gặp là: “Tôi chọn Balanced nhưng đọc `scaling_governor` vẫn là `powersave`; có phải profile không hoạt động?”

Không thể kết luận từ sự khác tên đó. Power profile là chính sách mức cao; CPU governor/thuật toán scaling là một phần của cơ chế điều khiển CPU. Có thể còn các gợi ý ưu tiên năng lượng/hiệu năng hoặc profile nền tảng khác.

Để xem các policy CPUFreq hiện có:

```bash
for policy in /sys/devices/system/cpu/cpufreq/policy*; do
    [ -d "$policy" ] || continue
    printf '\n%s\n' "$policy"
    if [ -r "$policy/scaling_driver" ]; then
        cat "$policy/scaling_driver"
    fi
    if [ -r "$policy/scaling_governor" ]; then
        cat "$policy/scaling_governor"
    fi
done
```

Một policy có thể bao gồm các CPU cùng giao diện điều khiển; không đếm số thư mục policy như số máy hoặc luôn coi nó bằng số lõi vật lý. Tên driver và các thuộc tính cần được diễn giải theo CPUFreq. [CPU Performance Scaling](https://docs.kernel.org/admin-guide/pm/cpufreq.html).

Đặc biệt, `powersave` của `intel_pstate` ở chế độ active không có cùng hành vi với governor generic cùng tên. Nó không đơn giản là khóa CPU luôn ở tần số thấp nhất. [Tài liệu intel_pstate](https://docs.kernel.org/admin-guide/pm/intel_pstate.html).

Một mẫu `scaling_cur_freq` cũng không bảo đảm là phép đo chính xác tần số phần cứng tại mọi thời điểm. Không dùng một ảnh tần số làm phép đo năng lượng hoặc bằng chứng duy nhất về thermal throttling.

Bài không yêu cầu đổi governor, tắt boost hoặc ghi các giới hạn CPU trực tiếp. Nếu đang dùng một power manager, những thay đổi trực tiếp ấy còn có thể bị ghi đè và làm phép thử khó giải thích.

## 14. Tiết kiệm điện có nhiều cấp độ

Một số lựa chọn ít phức tạp nằm ở mức công việc và desktop:

- Giảm độ sáng tới mức vẫn dùng được cho nhu cầu.
- Cho màn hình tắt khi không sử dụng.
- Dừng hoặc lên lịch công việc nền không cần tại thời điểm đó.
- Chọn profile phù hợp thay vì giữ hiệu năng cao cho một phiên nhàn rỗi.
- Giảm phụ tải từ ngoại vi không cần dùng theo đúng quy trình của chúng.
- Cấu hình suspend tự động phù hợp với vai trò máy.

Ubuntu mô tả các lựa chọn như độ sáng, blanking và suspend để giảm tiêu thụ khi phù hợp. [Sử dụng ít điện và cải thiện thời lượng pin](https://help.ubuntu.com/stable/ubuntu-help/power-batterylife.html.en).

Các lựa chọn này vẫn phải theo mục đích sử dụng. Không tự suspend một máy chủ đang phục vụ hoặc laptop đang thực hiện công việc từ xa. Tắt màn hình, suspend và tắt máy là các trạng thái khác nhau; màn hình tối không có nghĩa toàn máy đã ngủ.

Thiết lập tiết kiệm điện cho thiết bị cũng có thể ảnh hưởng tới độ trễ hoặc khả năng tương thích. Với một thiết bị gặp lỗi sau autosuspend, chẩn đoán đúng đường thiết bị và chính sách; không vô hiệu hóa mọi tiết kiệm điện toàn máy theo một triệu chứng.

### PowerTOP không chỉ là màn hình xem

PowerTOP có thể giúp khảo sát tiêu thụ và hoạt động. Tuy nhiên, chế độ tương tác có các mục thay đổi thiết lập; `--auto-tune` áp dụng các tunable, còn `--calibrate` tạo các hoạt động hiệu chỉnh và thay đổi điều kiện đo. Chúng không phải kiểm tra chỉ đọc. [Tài liệu PowerTOP](https://github.com/fenrus75/powertop/blob/master/doc/powertop.8).

Bài không yêu cầu chạy hai chế độ đó. Một mục mang nhãn “Good” là đánh giá theo chính sách công cụ, chưa chứng minh thiết lập phù hợp mọi thiết bị và công việc.

Nếu dùng PowerTOP trong một ca riêng, phân biệt số đo tổng với các ước tính quy cho tiến trình/thiết bị. Không đọc mọi hàng như các công tơ độc lập có thể cộng tùy ý.

## 15. Thiết kế phép so sánh nhiệt và năng lượng

Trước khi đổi một thiết lập, viết câu hỏi có thể kiểm chứng. Ví dụ:

```text
Với cùng tác vụ X, profile B có giảm năng lượng sử dụng
mà vẫn hoàn thành trong giới hạn thời gian đã định không?

Tôi sẽ đọc cùng nguồn nhiệt và năng lượng,
giữ các điều kiện liên quan tương đương,
ghi thời gian hoàn thành và mọi lỗi,
rồi trả lại profile nền.
```

Không đặt mục tiêu chung chung là “làm mọi số nhỏ hơn”. Nhiệt, độ trễ, thời lượng pin và năng lượng mỗi công việc là các mục tiêu liên quan nhưng không giống nhau.

### Chọn hai loại công việc cho đúng câu hỏi

| Loại công việc | Cách đánh giá hợp lý |
|---|---|
| Công việc có điểm kết thúc | Cùng đầu vào/đầu ra, thời gian hoàn thành, Wh cho mỗi công việc, lỗi/chất lượng |
| Công việc liên tục | Cùng thời lượng và chất lượng phục vụ, W trung bình/Wh trong khoảng, độ đáp ứng |
| Nhàn rỗi | Điều kiện thật sự nhàn rỗi, ngoại vi/mạng/độ sáng giống nhau, khoảng quan sát đủ dài |
| Sự kiện như resume | Dòng thời gian, trạng thái trước/sau, mức tiêu thụ sau sự kiện |

Không so một lần biên dịch hoàn chỉnh với một lần chỉ sửa vài tệp rồi quy khác biệt cho power profile. Không so video có độ phân giải khác nhau hoặc màn hình có độ sáng khác nhau nếu mục tiêu là đánh giá riêng profile.

### Ghi các yếu tố có thể gây nhiễu

| Yếu tố | Điều cần giữ hoặc ghi nhận |
|---|---|
| Nguồn | AC hay pin, đang sạc/xả, bộ nguồn và ngoại vi |
| Pin | Cùng thiết bị đo, vùng mức pin, giá trị đầy/thiết kế đang báo |
| Nhiệt | Cùng cảm biến, trạng thái nhiệt ban đầu, nhiệt môi trường và thông gió |
| Màn hình | Độ sáng, màn hình ngoài, tốc độ làm tươi nếu liên quan |
| Công việc | Đầu vào, phiên bản ứng dụng, kết quả/chất lượng cần đạt |
| Trạng thái nền | Cập nhật, đồng bộ, tải mạng, ứng dụng khác |
| Chính sách | Profile trước/trong/sau, backend và các thay đổi tự động |
| Đo lường | Công cụ, đơn vị, chu kỳ cập nhật, thời lượng và dấu thời gian |

Không nhất thiết kiểm soát tuyệt đối mọi yếu tố trong một phép thử thực hành. Phải biết những yếu tố chưa kiểm soát để không diễn giải quá mức.

Với pin đang sạc, chênh lệch năng lượng của pin không phải năng lượng toàn máy đã dùng. Để so sánh bằng năng lượng pin, chọn trạng thái xả ổn định được phép trong vùng mức pin phù hợp, hoặc sử dụng một nguồn đo khác đúng mục tiêu.

### Quy trình thực nghiệm có giới hạn

1. Thu nền trước khi đổi; xác nhận nguồn, profile và các trường hợp cần dừng.
2. Quan sát hoặc chạy công việc đại diện đã được phép ở trạng thái A.
3. Ghi năng lượng đầu/cuối, thời gian, nhiệt và kết quả công việc.
4. Thay đúng một yếu tố sang B, đọc lại để xác nhận.
5. Đợi điều kiện phù hợp cho so sánh, thực hiện cùng loại phép đo.
6. Lặp lại khi cần để thấy biến thiên; cân nhắc thay thứ tự A/B.
7. Trả lại trạng thái nền và ghi phần chưa kiểm tra.

Nhiệt độ có quán tính. Chạy B ngay sau một tác vụ A nóng có thể làm B bắt đầu từ điều kiện khác. Cache và công việc nền cũng có thể làm lần sau khác lần đầu. Không giả định đổi profile là xóa sạch lịch sử trạng thái máy.

Không chạy tới ngưỡng bảo vệ để lấy dữ liệu. Dừng khi pin xuống mức đã định cho phép thử, máy có dấu hiệu bất thường hoặc công việc bị ảnh hưởng ngoài phạm vi đã chấp nhận.

### Tính năng lượng và công suất trung bình

Nếu cùng một nguồn báo năng lượng pin giảm từ `30 Wh` xuống `27 Wh` trong một khoảng đang xả:

```text
Năng lượng đã giảm = 30 - 27 = 3 Wh
```

Nếu khoảng đó dài `6` phút:

```text
6 phút = 0,1 giờ
Công suất trung bình suy ra ≈ 3 Wh / 0,1 h = 30 W
```

Công thức dựa trên dữ liệu và giả định của khoảng đo. Độ phân giải và tốc độ cập nhật bộ đo giới hạn mức chính xác. Nếu hai mẫu rất gần nhau báo cùng một giá trị, không được kết luận máy đã dùng `0 W`.

Chỉ báo công suất tức thời có ích cho quan sát biến động, nhưng năng lượng của cả công việc cần xét toàn khoảng. Khi công việc kéo dài hơn, phần công suất nền của màn hình và các thành phần khác cũng tiếp tục tiêu thụ.

### Khi công suất thấp hơn nhưng Wh cao hơn

Ví dụ toán học độc lập:

```text
A: trung bình 30 W trong 6 phút
   E_A ≈ 30 × 6/60 = 3 Wh

B: trung bình 15 W trong 15 phút
   E_B ≈ 15 × 15/60 = 3,75 Wh
```

B có công suất bằng một nửa nhưng dùng nhiều năng lượng hơn cho khoảng công việc đã cho. Không được rút kết luận chung rằng Power Saver luôn tốn pin hơn; dữ kiện chỉ cho thấy vì sao phải đo thời gian và năng lượng cùng nhau.

Trong một công việc liên tục như đọc tài liệu, chất lượng/độ đáp ứng chấp nhận được và công suất giảm có thể mang lại thời lượng tốt hơn. Với một công việc có điểm kết thúc, tiêu chí năng lượng mỗi tác vụ có thể dẫn tới lựa chọn khác.

### Báo cáo kết quả có mức độ chắc chắn phù hợp

Một kết luận tốt có dạng:

```text
Trong các lần đo cùng công việc và điều kiện đã ghi,
B giảm nhiệt trên cảm biến đã chọn, nhưng thời gian tăng.
Dữ liệu năng lượng hiện tại chưa cho thấy lợi ích đủ rõ.
Chưa triển khai thành chính sách; đã trả lại trạng thái nền.
```

Nếu chỉ có một lần đo, ghi rõ điều đó. Không biến chênh lệch nhỏ hơn độ phân giải hoặc nằm trong biến thiên tự nhiên thành tuyên bố tiết kiệm chắc chắn.

## 16. Chẩn đoán theo triệu chứng

| Triệu chứng | Cần đối chiếu | Bước quan sát phù hợp |
|---|---|---|
| Máy nóng khi tưởng đang nhàn rỗi | Công việc nền, GPU, sạc, ngoại vi, luồng khí | Xem tải cùng nguồn nhiệt và điều kiện |
| Chỉ nóng khi sạc | Trạng thái sạc, profile, tải và điều kiện nền tảng | So sánh trong hoàn cảnh tương đương, không quy một nguyên nhân từ một mẫu |
| Pin tụt nhanh | Công suất xả, mức đầy hiện tại, công việc | Đọc Wh/W và xu hướng, không chỉ phần trăm |
| Mức pin còn cao nhưng máy tắt | Dữ liệu pin, cảnh báo, phần cứng và log | Không cố xả cạn để tái hiện trên dữ liệu quan trọng |
| Cắm nguồn nhưng không sạc | Online, trạng thái, ngưỡng và nguồn hỗ trợ | Phân biệt chính sách với lỗi nguồn/pin |
| Không có dữ liệu nhiệt | Kernel/driver, phạm vi VM/container, loại cảm biến | Ghi giới hạn, không dò tự động theo phản xạ |
| Nhiệt đọc phi lý | Đúng nguồn, nhãn, đơn vị và trạng thái kênh | Đối chiếu nguồn và tài liệu trước khi báo quá nhiệt |
| Profile không có Performance | Khả năng nền tảng/backend và giới hạn | Dùng danh sách thực tế, không ép tạo |
| Profile tự đổi | Sự kiện nguồn, pin yếu, hold, công cụ quản lý | Dựng dòng thời gian và xác định nguồn ghi |
| Máy chậm ở pin | Profile, nguồn, tải, nhiệt và giới hạn nền tảng | Đo cùng công việc, không chỉ đổi governor |
| Sau resume dùng điện cao | Công việc/thiết bị và trạng thái trước/sau | Thu dữ liệu đúng vòng đời, không coi reboot thử là tương đương |
| Đã chọn tiết kiệm nhưng không khác | Phạm vi tác động, công việc và độ phân giải | Xem lại giả thuyết và phép đo trước khi đổi thêm |

### Xem tải mà không làm mất bằng chứng

Có thể dùng `top` hoặc trình giám sát hệ thống để quan sát tiến trình. Nếu thấy một công việc dùng CPU, xác định nó là tác vụ cần thiết hay nền đang chạy; đừng dừng ngay khi chưa hiểu mục đích.

CPU ít tải không chứng minh toàn máy đang nhàn rỗi. GPU, màn hình, mạng hoặc ngoại vi có thể góp phần. Ngược lại, một đỉnh CPU ngắn không nhất thiết giải thích một giai đoạn nhiệt kéo dài.

### Xem nhật ký đúng khoảng

Khi có dấu hiệu nhiệt, nguồn hoặc resume bất thường, đọc nhật ký liên quan:

```bash
journalctl -k -b --no-pager
```

Nếu cần dịch vụ cụ thể, xem unit đúng với backend thực tế. Dữ liệu trống hoặc không có từ khóa thermal không bảo đảm không từng có giới hạn nhiệt; không phải mọi sự kiện đều được ghi ở mức bạn đang đọc.

Kết hợp thời gian, trạng thái tải và nguồn đo. Một cảnh báo từ lần khởi động trước không tự giải thích số đo hiện tại.

### Giữ cơ chế bảo vệ hoạt động

Đừng chỉnh ngưỡng tới hạn, tắt thermal zone, cưỡng ép quạt dừng hoặc vô hiệu hóa hành động pin yếu để kéo dài phép đo. Nếu cần kiểm tra phần cứng làm mát, thực hiện theo quy trình nền tảng phù hợp.

Tiết kiệm điện có thể giảm lượng nhiệt phát ra trong một công việc nhưng không sửa được mọi vấn đề thông gió hay phần cứng. Nếu bằng chứng cho thấy điều kiện làm mát không bình thường, chọn hướng xử lý đó thay vì cố che triệu chứng bằng một profile.

## 17. Thực hành chỉ đọc trên máy được phép quan sát

Không rút sạc, đổi độ sáng, chuyển profile hoặc tạo tải chỉ để hoàn thành phần này. Dùng trạng thái hiện tại và ghi rõ giới hạn nếu không có pin/cảm biến.

### Bước 1: nhận dạng và bối cảnh

Ghi Ubuntu, kernel, máy vật lý/VM/container, nguồn đang dùng và công việc đang chạy. Kiểm tra các công cụ đã có.

Nếu đang SSH tới máy khác, mọi kết quả thuộc máy chạy lệnh; đừng gắn chúng với laptop trước mặt chỉ vì bạn đang dùng terminal của laptop đó.

### Bước 2: đọc nhiệt

Chạy `sensors` nếu có. Chọn một kênh rõ nguồn, ghi tên chip, nhãn, giá trị và đơn vị. Quan sát thêm vài mẫu với khoảng thời gian hợp lý.

Nếu không có dữ liệu, ghi “không có dữ liệu được xuất qua công cụ hiện có”. Không tự chạy dò phần cứng hoặc tải module đoán tên.

### Bước 3: đọc pin và nguồn

Dùng `upower -e` rồi chọn đúng đối tượng pin cấp điện cho máy, nếu có. Ghi trạng thái, phần trăm, năng lượng, mức đầy/thiết kế và thời điểm cập nhật; để trống có chú thích các trường không được cung cấp.

Nếu đối chiếu sysfs, liệt kê đối tượng và đọc `type` trước. Ghi đơn vị gốc cùng đơn vị chuyển đổi. Không trộn `charge_*` với `energy_*`.

Không có pin là kết quả hợp lệ cho máy trạm/máy chủ phù hợp. Không cần giả lập pin để hoàn thành bài.

### Bước 4: đọc chính sách

Nếu client/backend hỗ trợ, dùng `powerprofilesctl list` và `powerprofilesctl get`. Ghi profile đang hoạt động cùng tập lựa chọn thực tế.

Nếu máy dùng cơ chế khác, ghi tên công cụ/backend đã xác định. Không cài power manager mới hoặc khởi động một service chỉ để làm ví dụ.

### Bước 5: lập đề xuất phép đo

Viết một câu hỏi cụ thể, một yếu tố dự định đổi và bộ điều kiện phải giữ. Chưa thực hiện đổi.

Mẫu:

```text
Thiết bị và thời điểm:
Nguồn/công việc hiện tại:
Cảm biến đã chọn, đơn vị:
Đối tượng pin và các trường có dữ liệu:
Power profile/backend hiện tại:
Điều chưa biết:
Câu hỏi phép thử:
Yếu tố sẽ thay:
Chỉ số mục tiêu: nhiệt, thời gian, Wh hoặc độ đáp ứng:
Yếu tố cần giữ:
Tiêu chí dừng:
Trạng thái phải trả lại:
Phần chưa thể kiểm tra ở môi trường này:
```

Bản ghi đạt yêu cầu phải phân biệt được quan sát hiện tại, phép tính có giả định và kết luận chưa có đủ dữ kiện. Không cần cho ra một giá trị “tối ưu” dùng chung.

## 18. Tình huống tự đối chiếu: hai phần trăm pin

Đây là ca giả định độc lập để thực hành cách đọc. Máy có một pin cấp điện, dữ liệu các nguồn được thu cùng trạng thái ổn định. Tất cả số đo trong đề được coi là hợp lệ cho bài toán; không suy ra phần cứng máy thật của bạn.

UPower của pin báo:

```text
state:                discharging
energy:               18 Wh
energy-empty:         0 Wh
energy-full:          36 Wh
energy-full-design:   48 Wh
energy-rate:          9 W
percentage:           50%
capacity:             75%
```

Các thuộc tính sysfs tương ứng đã được xác nhận là thuộc chính pin này:

```text
status               = Discharging
capacity             = 50
energy_now           = 18000000
energy_full          = 36000000
energy_full_design   = 48000000
power_now            = 9000000
temp                 = 320
```

Trong đề, các thuộc tính energy/power/temp dùng đơn vị chuẩn của power_supply đã trình bày trong bài. Không có nguồn AC tham gia và không có pin thứ hai.

### Câu hỏi

1. `capacity = 50` trong sysfs và `capacity: 75%` của UPower có nhất thiết mâu thuẫn không?
2. Giải thích phép tính tạo ra mức còn lại `50%` từ bộ dữ liệu này.
3. Tỷ lệ đầy hiện tại so với thiết kế là bao nhiêu? Nó có nghĩa hiện còn `75%` pin để sử dụng không?
4. Chuyển `energy_now`, `power_now` và `temp` sang Wh, W và °C.
5. Với giả định công suất giữ `9 W` và năng lượng còn lại sử dụng được là `18 Wh`, thời gian ước tính là bao nhiêu?
6. Nếu công suất xả tăng lên `18 W` trong khi các giả định khác giữ nguyên, ước tính thay đổi thế nào?
7. Các dữ kiện có đủ để chẩn đoán toàn bộ tình trạng pin hoặc quyết định phải thay pin ngay không?
8. Nếu máy báo còn ít thời gian hơn sau khi mở công việc nặng, có nhất thiết pin vừa mất thêm dung lượng thiết kế không?

### Tự đối chiếu

1. Không. Trong ca này, sysfs `capacity` là mức còn lại, còn UPower `capacity` là chỉ số khả năng tích điện so với thiết kế. Phải giữ nguồn của từng trường.
2. Với mốc rỗng `0 Wh`, mức còn lại là `18/36 × 100 = 50%` của mức đầy hiện tại.
3. `36/48 × 100 = 75%`. Đây là tỷ lệ mức đầy hiện tại được báo so với thiết kế, không phải mức năng lượng hiện còn.
4. `18000000 µWh = 18 Wh`, `9000000 µW = 9 W`, `320` phần mười độ là `32 °C`.
5. `18/9 = 2` giờ theo mô hình của đề.
6. `18/18 = 1` giờ. Đây là thay đổi của dự báo theo tải, không phải bằng chứng mức đầy thiết kế đã đổi.
7. Chưa đủ. Bộ dữ liệu mô tả trạng thái và khả năng tích điện được báo; cần bối cảnh, xu hướng, tình trạng phần cứng và yêu cầu sử dụng.
8. Không. Dự báo có thể phản ánh tốc độ tiêu thụ mới. Cần đọc năng lượng, trạng thái và mức đầy/thiết kế thay vì đồng nhất mọi thay đổi thời gian với lão hóa pin.

Ca này cho thấy một bản báo cáo chỉ ghi “capacity giảm” rất dễ gây hiểu nhầm. Hãy ghi nguồn, tên trường, đơn vị và thời điểm.

## 19. Tình huống tự đối chiếu: mát hơn nhưng có tiết kiệm năng lượng không?

Ca này độc lập với ca pin phía trên. Một laptop thực hiện cùng một tác vụ tạo ra cùng đầu ra đã kiểm tra. Nhóm so sánh hai profile `A` và `B` mà máy hỗ trợ. Theo dữ kiện đề:

- Máy xả pin trong toàn bộ mỗi lần đo.
- Cùng nguồn báo năng lượng được dùng cho đầu và cuối.
- Mỗi lần bắt đầu ở `30 Wh`; các lần đo là các phép chạy riêng, không nối tiếp các giá trị năng lượng.
- Độ sáng, ngoại vi và công việc nền đã được giữ tương đương theo kế hoạch.
- Mỗi lần bắt đầu trong vùng nhiệt nền tương đương.
- Cột nhiệt độ đỉnh luôn lấy từ cùng cảm biến CPU package đã xác định.
- Profile được kiểm tra trước và sau từng lần, không đổi trong khoảng đo.
- Mục tiêu thời gian đã đặt là hoàn thành trong không quá `10` phút.
- Dữ liệu ít lần đo nên kết luận chỉ giới hạn ở phép thử này.

| Lần | Profile | Năng lượng đầu | Năng lượng cuối | Thời gian | Nhiệt đỉnh của kênh đã chọn |
|---|---|---:|---:|---:|---:|
| A1 | A | 30,0 Wh | 27,0 Wh | 6 phút | 78 °C |
| A2 | A | 30,0 Wh | 26,9 Wh | 6 phút | 79 °C |
| B1 | B | 30,0 Wh | 26,4 Wh | 12 phút | 66 °C |
| B2 | B | 30,0 Wh | 26,5 Wh | 12 phút | 67 °C |

### Câu hỏi

1. Tính năng lượng dùng của từng lần.
2. Tính công suất trung bình suy ra cho từng lần, dùng W.
3. Profile nào có công suất trung bình thấp hơn trong dữ liệu?
4. Profile nào dùng ít năng lượng hơn cho cùng tác vụ trong dữ liệu?
5. Có thể gọi B “tốt hơn” chỉ vì nhiệt thấp hơn không?
6. B có đạt mục tiêu thời gian đã cho không?
7. Có thể khẳng định một trong các nhiệt độ đỉnh là nguy hiểm cho mọi máy không?
8. Các dữ kiện cho phép khẳng định mọi công việc đều nên dùng A không?
9. Trước khi triển khai một chính sách, cần bổ sung điều gì?

### Tự đối chiếu

Năng lượng là chênh lệch đầu/cuối:

```text
A1: 30,0 - 27,0 = 3,0 Wh
A2: 30,0 - 26,9 = 3,1 Wh
B1: 30,0 - 26,4 = 3,6 Wh
B2: 30,0 - 26,5 = 3,5 Wh
```

`6` phút bằng `0,1` giờ; `12` phút bằng `0,2` giờ:

```text
A1: 3,0 Wh / 0,1 h = 30 W
A2: 3,1 Wh / 0,1 h = 31 W
B1: 3,6 Wh / 0,2 h = 18 W
B2: 3,5 Wh / 0,2 h = 17,5 W
```

Trong các lần đã cho, B có công suất trung bình và nhiệt đỉnh thấp hơn, nhưng dùng nhiều Wh hơn để hoàn thành tác vụ và không đạt giới hạn `10` phút. Nếu mục tiêu là năng lượng mỗi tác vụ cùng yêu cầu thời gian này, dữ liệu đang ủng hộ A hơn B.

Tuy nhiên, không suy ra A tốt hơn cho mọi nhu cầu. Một công việc liên tục khác, một mức đáp ứng khác hoặc một mục tiêu nhiệt khác có thể cần đánh giá riêng. Hai lần cho mỗi profile chưa đại diện đầy đủ biến thiên và điều kiện vận hành.

Các giá trị nhiệt trong đề không cung cấp model và ngưỡng của phần cứng nên không tạo kết luận an toàn chung. Cần tài liệu nền tảng, xu hướng nhiệt và dấu hiệu vận hành phù hợp.

Trước triển khai, bổ sung số lần/điều kiện đủ đại diện, xem mức biến thiên và độ phân giải số đo, kiểm tra các công việc quan trọng khác, rồi giữ phương án trả về chính sách trước. Kết luận phải theo mục tiêu đã định thay vì chọn riêng cột có lợi cho profile mình muốn.

## 20. Hồ sơ theo dõi và bảng tự kiểm tra

Một bản ghi vận hành ngắn có thể dùng:

```text
Máy và phạm vi:
Thời điểm, Ubuntu, kernel:
Nguồn điện và trạng thái sạc/xả:
Công việc và điều kiện màn hình/ngoại vi:
Nguồn cảm biến, nhãn, đơn vị, mẫu theo thời gian:
Đối tượng pin, độ mới của dữ liệu:
Mức pin, Wh đầy/thiết kế, W và các trường thiếu:
Profile đang dùng và backend quản lý:
Sự kiện/chính sách có thể đổi trạng thái:
Giả thuyết và chỉ số mục tiêu:
Thay đổi đã làm, nếu có:
Kết quả cùng giới hạn:
Cách trả lại trạng thái và xác nhận sau đó:
```

Trước khi kết luận, tự kiểm tra:

| Nhận định | Điều phải xác minh |
|---|---|
| “Máy đang quá nóng” | Đúng cảm biến, điều kiện tải, ngưỡng nền tảng và dấu hiệu liên quan |
| “Pin chỉ còn 75%” | Đó là mức còn lại hay tỷ lệ đầy/thiết kế, nguồn nào báo? |
| “Tiêu thụ 12 W nên chạy được lâu hơn” | Wh sử dụng được, tải tương lai và thời gian thực hiện công việc |
| “Cắm nguồn nhưng không sạc là hỏng” | Trạng thái nguồn, chính sách ngưỡng, điều kiện sạc và phần cứng |
| “Power Saver đã bật nên mọi thứ đã tối ưu” | Profile thực tế, phạm vi tác động và kết quả đo theo mục tiêu |
| “Governor powersave nghĩa là CPU luôn chậm nhất” | Driver và chế độ scaling cụ thể |
| “Cài thêm power manager sẽ tiết kiệm hơn” | Nguồn quản lý hiện có và khả năng ghi đè/xung đột |
| “Đã trả profile cũ là số đo quay về ngay” | Quán tính nhiệt, công việc đang chạy và các chính sách còn tồn tại |
| “Không có số liệu là bằng 0” | Trường vắng, không xác định, chưa cập nhật hoặc sai phạm vi |

Theo dõi hiệu quả là nối được số đo với nguồn, thời điểm, điều kiện và mục tiêu. Khi những mối liên hệ đó rõ, bạn có thể chọn chế độ điện phù hợp và phát hiện bất thường mà không phải đánh đổi bằng các thay đổi khó giải thích ở cơ chế bảo vệ hoặc phần cứng.
