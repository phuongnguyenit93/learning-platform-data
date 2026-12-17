# Quản lý thiết bị và liên kết tên với udev

Một USB serial hôm nay xuất hiện dưới tên `/dev/ttyUSB0`, lần sau có thể là `/dev/ttyUSB1` khi thứ tự phát hiện thay đổi. Nếu ứng dụng dùng cứng tên đánh số đó, nó có thể mở nhầm thiết bị. udev giúp gắn thông tin và chính sách vào sự kiện thiết bị, đồng thời tạo thêm liên kết có ý nghĩa dựa trên thuộc tính đã xác định.

Bài học dùng Ubuntu 24.04 LTS với systemd-udevd làm môi trường minh họa. Trọng tâm là nhận diện thiết bị, đọc thuộc tính, lựa chọn tên ổn định và tạo một symlink cho USB serial dùng trong phòng thực hành. Không đổi tên card mạng, sửa driver hoặc tác động lên ổ đĩa dữ liệu.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Phân biệt tên kernel, device node, symlink và thuộc tính udev.
- Tra thông tin một thiết bị bằng udevadm.
- Đọc quan hệ thiết bị/thiết bị cha trong sysfs để chọn điều kiện khớp.
- Dùng liên kết có sẵn hoặc viết rule hẹp cho một thiết bị đã xác định.
- Kiểm tra rule, nạp lại và áp dụng vào đúng thiết bị.
- Xác minh liên kết sau sự kiện và hoàn tác rule riêng của bài.

Phần đầu chỉ đọc. Phần tạo rule làm thay đổi cấu hình máy thực hành và cần quyền quản trị. Dùng một USB serial ngoài dành riêng cho thử nghiệm, không giữ phiên console quản trị và không điều khiển thiết bị đang vận hành.

Nếu không có phần cứng phù hợp, hoàn thành bài đọc thuộc tính và bài tập dữ liệu giả định; chưa tạo rule bằng những giá trị đoán. Trong container hoặc WSL, thiết bị và udev có thể do môi trường ngoài quản lý. Xác định nơi thật sự xử lý sự kiện trước khi sửa cấu hình.

Các ID và serial như `0403`, `6001`, `LAB-A001` trong ví dụ chỉ để đọc cấu trúc. Phải thay bằng dữ liệu của thiết bị thật; không coi chúng là thông tin nhận diện có sẵn trên máy.

## 2. Kernel và udev làm những phần việc khác nhau

Quy trình khái quát:

```text
Thiết bị được kết nối hoặc thay đổi trạng thái
                  |
Kernel/driver phát hiện đối tượng, xuất hiện thông tin sysfs
                  |
             kernel uevent
                  |
          systemd-udevd xử lý rules
                  |
Thuộc tính udev, quyền node, symlink và sự kiện đã xử lý
                  |
        Ứng dụng chọn đúng đường dẫn
```

Trên Ubuntu thông thường, kernel và devtmpfs cung cấp các device node cơ sở; udev áp dụng chính sách bổ sung. udev không biến một thiết bị chưa có driver thành thiết bị hoạt động chỉ bằng cách tạo tên.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Tên kernel | `ttyUSB0` | Tên hiện tại do kernel/driver cung cấp trong subsystem. |
| Device node | `/dev/ttyUSB0` | Giao diện truy cập thiết bị ký tự qua major/minor. |
| Symlink | `/dev/lab-meter` | Tên bổ sung trỏ tới device node. |
| Sysfs path | `/sys/devices/...` | Vị trí đối tượng trong mô hình thiết bị kernel. |
| Thuộc tính udev | `ID_SERIAL_SHORT=...` | Thông tin được thu thập hoặc tạo trong quá trình xử lý sự kiện. |

Tạo `/dev/lab-meter` không xóa hoặc đổi tên node `/dev/ttyUSB0`. Khi thiết bị được phát hiện lại dưới số khác, symlink có thể trỏ tới node mới nếu rule vẫn nhận diện đúng.

systemd-udevd lắng nghe uevent và chạy các chỉ thị phù hợp với từng sự kiện; xem [tài liệu daemon systemd-udevd](https://www.freedesktop.org/software/systemd/man/255/systemd-udevd.service.html). Thiết kế liên kết ổn định phải bắt đầu từ việc nhận diện đúng đối tượng.

## 3. Chọn loại tên phù hợp trước khi viết rule

### 3.1. Xem liên kết hệ thống đã tạo

Với USB serial:

```bash
ls -l /dev/serial/by-id
ls -l /dev/serial/by-path
```

Các thư mục có thể chưa tồn tại nếu không có thiết bị phù hợp hoặc không đủ thuộc tính để tạo liên kết. Đây chưa phải bằng chứng udev bị hỏng.

| Kiểu tên | Gắn chủ yếu với | Phù hợp khi |
|---|---|---|
| `/dev/ttyUSB0`, `/dev/ttyACM0` | Lần phát hiện và cách driver đánh số. | Khảo sát tức thời, chưa dùng như danh tính bền vững. |
| `/dev/serial/by-id/...` | Thông tin nhận diện thiết bị/interface/port mà rule thu thập. | Muốn theo một thiết bị có danh tính phù hợp khi đổi cổng. |
| `/dev/serial/by-path/...` | Đường đi kết nối được hệ thống biểu diễn. | Muốn theo vị trí cắm trong topology đã kiểm soát. |
| Symlink riêng như `/dev/lab-meter` | Chính sách nhận diện do người quản trị đặt. | Ứng dụng cần tên theo vai trò và điều kiện khớp đã rõ. |

Các rule serial của systemd tạo by-id/by-path dựa trên thuộc tính thu thập được, có xét interface và port khi thích hợp; xem [rule serial của systemd 255](https://github.com/systemd/systemd/blob/v255/rules.d/60-serial.rules).

Nếu liên kết có sẵn đã đáp ứng yêu cầu ứng dụng, dùng nó thường đơn giản hơn duy trì một rule riêng. Đọc đích:

```bash
readlink -f -- /dev/serial/by-id/TEN_LIEN_KET_THUC_TE
```

Thay tên giữ chỗ bằng đường dẫn thật. Không dùng một liên kết chỉ vì tên dài có vẻ duy nhất; kiểm tra serial và trường hợp có nhiều thiết bị giống nhau.

### 3.2. Danh tính thiết bị khác vị trí cắm

Nếu chọn serial, tên đi theo thiết bị được nhận diện. Nếu chọn đường kết nối, tên đi theo vị trí; thay thiết bị khác vào cùng cổng có thể vẫn nhận vai trò đó.

Hai chính sách phục vụ hai mục tiêu khác nhau. Ghi rõ mục tiêu trước khi soạn rule, chẳng hạn “tên lab-meter phải theo bộ chuyển đổi A khi đổi cổng” hoặc “tên này dành cho cổng USB của bàn đo số 1”.

Serial có thể không có, không duy nhất hoặc không đáng tin trên một số thiết bị. Vendor/product chỉ nhận diện một loại sản phẩm, thường không phân biệt được hai chiếc cùng model. Thiết bị nhiều interface hoặc nhiều cổng cũng cần phân biệt cổng logic, không chỉ vỏ thiết bị.

## 4. Khảo sát đúng một thiết bị bằng udevadm

### 4.1. Ghi môi trường và node thực tế

```bash
date -Is
uname -r
udevadm --version
ls -l /dev/serial/by-id /dev/serial/by-path
```

Xác nhận node thử nghiệm từ liên kết, hồ sơ thiết bị hoặc thao tác kết nối có kiểm soát. Giả sử đã xác nhận node là ttyUSB0:

```bash
device='/dev/ttyUSB0'
ls -l -- "$device"
udevadm info --query=all --name="$device"
udevadm info --query=property --name="$device"
udevadm info --query=symlink --name="$device"
```

Các truy vấn đọc thông tin thiết bị và cơ sở dữ liệu udev. Không cần phát lại sự kiện chỉ để lấy thông tin. Các chế độ info được mô tả trong [tài liệu udevadm 255](https://www.freedesktop.org/software/systemd/man/255/udevadm.html).

Các trường bạn có thể gặp:

```text
DEVNAME=/dev/ttyUSB0
SUBSYSTEM=tty
ID_VENDOR_ID=0403
ID_MODEL_ID=6001
ID_SERIAL_SHORT=LAB-A001
ID_USB_INTERFACE_NUM=00
DEVLINKS=/dev/serial/by-id/...
```

Đây là ví dụ giả định. Tên trường và giá trị thực tế phụ thuộc thiết bị và rule đã chạy. ID_SERIAL_SHORT là property udev, không tự là một thuộc tính tên `serial` của node tty trong sysfs.

### 4.2. Lấy syspath và kiểm tra nó có đúng đối tượng

```bash
udevadm info --query=path --name="$device"
```

Kết quả thường bắt đầu bằng `/devices/...`, được hiểu dưới `/sys`. Sau khi đọc kết quả thật, có thể đối chiếu đường dẫn tuyệt đối:

```bash
readlink -f -- /sys/class/tty/ttyUSB0
```

Thay ttyUSB0 bằng tên hiện tại đã xác định. Đừng dùng một biến đường dẫn rỗng hoặc `/sys` làm đích trigger rồi cho rằng nó chỉ áp dụng một thiết bị.

### 4.3. Đi ngược cây thuộc tính

```bash
udevadm info --attribute-walk --name="$device" | less
```

Đầu ra chia thành đối tượng hiện tại và các thiết bị cha. Trong từng nhóm, đọc tên subsystem, kernel name và các thuộc tính; giữ ranh giới nhóm khi ghi lại.

Ví dụ rút gọn:

```text
looking at device '.../ttyUSB0/tty/ttyUSB0':
  KERNEL=="ttyUSB0"
  SUBSYSTEM=="tty"

looking at parent device '.../usb1/1-2':
  SUBSYSTEMS=="usb"
  ATTRS{idVendor}=="0403"
  ATTRS{idProduct}=="6001"
  ATTRS{serial}=="LAB-A001"
```

Trong ví dụ, ba thuộc tính USB nằm cùng một thiết bị cha. Tên node tty và danh tính USB được lấy ở hai tầng khác nhau. Không chép một thuộc tính ở tầng interface rồi ghép với thuộc tính thiết bị USB khác tầng mà không xét quy tắc match cha.

sysfs xuất cấu trúc đối tượng, thuộc tính và quan hệ ra không gian người dùng; xem [tài liệu sysfs của kernel](https://docs.kernel.org/filesystems/sysfs.html). Đây là lý do việc đọc cả cây có ích hơn chỉ nhìn một danh sách tên.

## 5. Đọc và viết cấu trúc rule

### 5.1. Khóa để khớp khác khóa để gán

Một rule là danh sách biểu thức ngăn bằng dấu phẩy. Các điều kiện khớp trên cùng dòng phải thỏa thì các phép gán của rule mới được áp dụng.

| Biểu thức | Ý nghĩa |
|---|---|
| `ACTION=="add|change"` | Khớp một trong hai action add hoặc change. |
| `SUBSYSTEM=="tty"` | Khớp subsystem của đối tượng đang phát sự kiện. |
| `KERNEL=="ttyUSB[0-9]*"` | Khớp mẫu tên kernel của đối tượng hiện tại. |
| `ATTR{key}=="value"` | Khớp thuộc tính sysfs của chính đối tượng hiện tại. |
| `ATTRS{key}=="value"` | Tìm thuộc tính trên một đối tượng trong chuỗi cha. |
| `ENV{key}=="value"` | Khớp property của sự kiện/thiết bị ở giai đoạn rule chạy. |
| `SYMLINK+="lab-meter"` | Thêm tên liên kết dưới /dev, không thay node cơ sở. |

`==` dùng để so sánh, còn `=` và `+=` dùng để gán theo ý nghĩa khóa. Với một khóa dạng danh sách, `=` có thể thay danh sách trước đó, còn `+=` thêm phần tử. Vì vậy dùng `SYMLINK+=` để bổ sung tên mà vẫn giữ các liên kết hệ thống đã tạo.

Giá trị nằm trong dấu nháy kép. Rule không phải shell script: các mẫu tên thường là shell glob, không phải biểu thức chính quy tổng quát. Một dòng chỉ chứa so sánh đúng nhưng không có phép gán hữu ích có thể khớp mà không tạo liên kết nào.

Các toán tử và khóa được định nghĩa trong [tài liệu udev rules](https://www.freedesktop.org/software/systemd/man/255/udev.html).

### 5.2. Phân biệt ATTR và ATTRS

Nếu idVendor, idProduct và serial nằm trên thiết bị USB cha, dùng `ATTRS` để tìm chúng. Dùng `ATTR` trên tty node sẽ không tự đi lên tìm giá trị.

Nếu nhiều điều kiện tìm trên chuỗi cha xuất hiện cùng một rule, chúng phải cùng khớp trên một thiết bị cha, không phải mỗi điều kiện tìm một tầng bất kỳ. Ví dụ:

```text
ATTRS{idVendor}=="0403"
ATTRS{idProduct}=="6001"
ATTRS{serial}=="LAB-A001"
```

Có thể ghép ba điều kiện khi attribute-walk cho thấy chúng cùng thuộc một đối tượng. Nhưng thêm `ATTRS{bInterfaceNumber}=="00"` từ một tầng USB interface khác có thể khiến toàn bộ rule không khớp.

Với thiết bị nhiều interface, có thể cần property đã được rule trước đó thu thập, chẳng hạn `ENV{ID_USB_INTERFACE_NUM}`, hoặc một thiết kế nhiều rule rõ ràng. Chỉ dùng một property khi đã xác nhận nó có ở đúng sự kiện và đúng thời điểm xử lý. Đừng chép giá trị từ một bản info rồi mặc định nó đã tồn tại ở mọi rule.

### 5.3. Chọn điều kiện đủ hẹp

Rule chỉ có vendor/product thường áp dụng cho mọi chiếc cùng loại. Thêm serial duy nhất giúp phân biệt thiết bị; với nhiều port, vẫn phải xác định port muốn dùng.

Trong bài thực hành, chỉ dùng thiết bị USB serial một cổng, có serial đã được kiểm chứng không trùng với các thiết bị cùng môi trường. Rule kết hợp subsystem, dạng node, vendor, product và serial. Nếu không đáp ứng điều kiện này, dùng phần thiết kế trên giấy trước khi thay đổi máy.

KERNEL là một bộ lọc loại node, không phải nguồn nhận diện bền vững. Khớp chính xác `ttyUSB0` sẽ làm rule mất tác dụng khi thiết bị đổi số; mẫu `ttyUSB[0-9]*` tránh gắn danh tính vào riêng số 0.

### 5.4. Không dùng NAME để đổi tên node serial

`NAME=` trong udev hiện được dùng cho tên interface mạng; udev không đổi tên node thiết bị thông thường bằng khóa này. Với serial, tạo thêm symlink bằng `SYMLINK`. Không thay `/dev/ttyUSB0` bằng một node mới tự tạo.

Đặt tên symlink không trùng tên node kernel hoặc liên kết do nguồn khác quản lý. Tên đơn giản như `lab-meter` thuận tiện hơn một chuỗi có khoảng trắng. Trong phép gán dùng tên tương đối dưới `/dev`, không thêm tiền tố `/dev/`.

Một symlink không phải cơ chế xác thực thiết bị. Một thiết bị khác có thể khai báo danh tính giống; rule giúp vận hành theo thuộc tính, không chứng minh nguồn gốc phần cứng.

## 6. Nơi đặt rule và thứ tự xử lý

Các thư mục phổ biến gồm:

| Thư mục | Vai trò |
|---|---|
| `/usr/lib/udev/rules.d` | Rule do hệ thống/gói cung cấp. |
| `/usr/local/lib/udev/rules.d` | Rule từ phần mềm cài cục bộ theo bố trí hệ thống. |
| `/run/udev/rules.d` | Rule ở trạng thái runtime. |
| `/etc/udev/rules.d` | Rule do quản trị viên duy trì. |

Một số Ubuntu dùng đường dẫn `/lib/udev/rules.d` qua bố trí thư mục của bản cài. Không sửa trực tiếp rule do gói quản lý để tạo tùy chỉnh của bài.

Các tệp được sắp theo tên theo thứ tự từ điển trên tập thư mục. Trường hợp trùng chính xác tên tệp, bản trong `/etc` có ưu tiên thay bản cùng tên ở nơi thấp hơn. Điều này khác với ý tưởng “mọi rule trong /etc luôn chạy cuối”.

Rule riêng của bài dùng tên `99-lab-meter.rules` để tránh ghi đè tệp hệ thống có tên giống. Không dùng cơ chế vô hiệu hóa cả rule hệ thống chỉ để tạo một symlink. Tệp phải có đuôi `.rules`; đuôi `.txt` sẽ không được nạp như rule.

Một rule chạy muộn vẫn có thể tương tác với rule khác, tùy khóa và toán tử. Không giải quyết mọi xung đột bằng cách đổi số tiền tố lớn hơn. Đọc phép gán, nguồn tên và phạm vi khớp trước.

## 7. Tạo rule cho thiết bị thực hành đã xác định

### 7.1. Ghi hiện trạng và kiểm tra tên chưa được sử dụng

Giả sử `device` vẫn trỏ tới node đã xác nhận. Trước khi mở cấu hình:

```bash
udevadm info --query=property --name="$device"
udevadm info --query=symlink --name="$device"
ls -l -- "$device"
ls -ld -- /etc/udev/rules.d/99-lab-meter.rules
ls -ld -- /dev/lab-meter
```

Hai lệnh cuối có thể báo không tồn tại; ở đây điều đó giúp xác nhận chưa có tệp hoặc tên liên kết. Nếu đã có một trong hai, xác định chủ quản và nội dung liên quan; không ghi đè chỉ vì tên trùng ví dụ.

Cần kiểm tra cả symlink hỏng: `ls -ld` hiển thị chính liên kết nếu nó tồn tại dù đích đã mất. Không chỉ hỏi tên đó có trỏ tới một tệp đang tồn tại không.

Ghi lại bộ nhận diện đã chọn và chính sách “theo thiết bị” hay “theo cổng”. Cũng ghi các liên kết hiện có để đối chiếu sau thay đổi.

### 7.2. Soạn một tệp riêng

Chỉ sau khi xác nhận tên tệp chưa do người khác quản lý:

```bash
sudoedit /etc/udev/rules.d/99-lab-meter.rules
```

Tệp mẫu dưới đây có hai dòng: một comment và một rule hoàn chỉnh trên cùng dòng. Thay ba giá trị USB bằng dữ liệu cùng thiết bị cha đã đọc:

```udev
# USB serial mot cong dung cho ban do thuc hanh.
ACTION=="add|change", SUBSYSTEM=="tty", KERNEL=="ttyUSB[0-9]*", SUBSYSTEMS=="usb", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", ATTRS{serial}=="LAB-A001", SYMLINK+="lab-meter"
```

Nếu thiết bị thật là ttyACM thay vì ttyUSB, phải thiết kế bộ lọc phù hợp với dữ liệu thật; không đổi một ký tự chỉ để rule có vẻ khớp mà bỏ kiểm chứng đối tượng. Với bộ chuyển đổi nhiều port, mẫu này chưa đủ nếu nhiều node cùng chia sẻ serial.

Không thêm GROUP, MODE hay RUN vào rule mẫu. Nhu cầu hiện tại là tạo liên kết ổn định; đổi quyền hoặc chạy chương trình là các chính sách khác cần phạm vi riêng.

### 7.3. Kiểm tra tệp trước khi nạp

```bash
sudo cat /etc/udev/rules.d/99-lab-meter.rules
sudo udevadm verify /etc/udev/rules.d/99-lab-meter.rules
```

Ubuntu 24.04 dùng hệ công cụ có lệnh verify theo dòng systemd tương ứng. Trên môi trường khác, kiểm tra `udevadm --version` và `udevadm --help` trước. Nếu không có verify, không coi thông báo unknown command là lỗi thiết bị; cần dùng cách kiểm tra được phiên bản đó hỗ trợ.

verify kiểm tra cú pháp, ngữ nghĩa và quy tắc phong cách của tệp, không chứng minh serial duy nhất hoặc thiết bị sẽ được nhận đúng. Đọc cả cảnh báo; chưa tiếp tục nếu rule còn lỗi. Chức năng này có trong [tài liệu udevadm verify](https://www.freedesktop.org/software/systemd/man/255/udevadm.html).

### 7.4. Debug bằng test khác với kiểm tra văn bản

`udevadm test` mô phỏng quá trình xử lý rule cho một thiết bị và in debug. Nó hữu ích để xem rule nào được đọc và giá trị nào được tính, nhưng không nên coi đó là bộ kiểm tra văn bản hoàn toàn không có tác động.

Nó có thể đánh giá các chỉ thị và gọi helper/builtin theo tập rule đang được xử lý; cũng không tái tạo đầy đủ một sự kiện thiết bị thật hoặc mọi hành động hậu kỳ. Trong bài này, verify và sự kiện hẹp trên thiết bị thử nghiệm là đường thực hành chính. Nếu cần dùng test, chỉ làm ở môi trường kiểm soát với syspath đúng và hiểu các rule liên quan.

Đừng chạy test-builtin với một tên builtin đoán để mong sửa driver. Lệnh đó chạy một chức năng builtin cụ thể, không phải chỉ đọc tài liệu của nó.

## 8. Nạp rule và áp dụng vào đúng thiết bị

### 8.1. Reload không tự sửa thiết bị đang tồn tại

Sau khi kiểm tra đạt:

```bash
sudo udevadm control --reload-rules
```

Lệnh báo daemon nạp lại rule và dữ liệu liên quan. Nó không tự áp dụng thay đổi cho mọi thiết bị đang tồn tại. Rule mới có hiệu lực khi sự kiện phù hợp tiếp theo được xử lý. Sự khác biệt này được nêu trong [tài liệu udevadm control](https://www.freedesktop.org/software/systemd/man/255/udevadm.html).

Không cần restart hoặc dừng daemon để thay một rule riêng. Đừng dùng thao tác ngừng hàng đợi sự kiện như bước reload thông thường.

### 8.2. Lấy lại đường dẫn của chính node trước khi kích hoạt

Tên đánh số có thể thay đổi nếu thiết bị đã được kết nối lại. Xác nhận lại `device`, property và serial trước mỗi lần phát lại sự kiện.

Trong cùng phiên Bash, lấy đường dẫn và kiểm tra:

```bash
devpath=$(udevadm info --query=path --name="$device")
printf 'DEVPATH: %s\n' "$devpath"
```

Chỉ tiếp tục nếu lệnh thành công và kết quả là đường dẫn đầy đủ của đúng đối tượng dưới `/devices/`. Sau đó gán:

```bash
syspath="/sys$devpath"
printf 'Đích sự kiện: %s\n' "$syspath"
test -d "$syspath"
udevadm info --query=property --path="$syspath"
```

Nếu devpath rỗng, không bắt đầu bằng `/devices/`, thư mục không tồn tại hoặc property không đúng thiết bị, dừng nhánh. Không phát lại sự kiện với đích `/sys` hoặc một thư mục cha rộng hơn để “thử cho chắc”.

### 8.3. Xem trước phạm vi rồi phát change cho node đó

Vì rule mẫu đã khớp action change, có thể áp dụng vào thiết bị tty đang tồn tại bằng sự kiện tổng hợp có mục tiêu:

```bash
sudo udevadm trigger --dry-run --verbose --action=change "$syspath"
```

Đầu ra phải chỉ ra đúng đối tượng dự kiến. Dry-run ở đây chỉ xem đích sẽ được trigger; nó không đánh giá và chứng minh rule đã tạo liên kết.

Khi đích đã xác nhận và thiết bị dành cho thực hành:

```bash
sudo udevadm trigger --verbose --action=change "$syspath"
sudo udevadm settle --timeout=10
```

Trigger thực sự yêu cầu sự kiện kernel và làm các rule phù hợp được xử lý, kể cả rule của hệ thống. Nó là thao tác thay đổi trạng thái, không phải một truy vấn. Không chạy `udevadm trigger` không đích trên toàn máy chỉ để thử một symlink.

settle chờ hàng đợi sự kiện hiện tại được xử lý, trong giới hạn đã đặt. Thành công không chứng minh ứng dụng đã hoạt động hoặc không còn sự kiện nào xuất hiện về sau. Nếu timeout, xem log và trạng thái thiết bị; không tăng thời gian chờ mãi để bỏ qua nguyên nhân.

## 9. Xác minh liên kết sau khi áp dụng

### 9.1. Kiểm tra có tên và có đúng đích

```bash
ls -l -- /dev/lab-meter
readlink -f -- /dev/lab-meter
udevadm info --query=property --name=/dev/lab-meter
udevadm info --query=symlink --name="$device"
```

Kết quả cần đạt:

1. `/dev/lab-meter` là symlink.
2. Đích là node của thiết bị thử nghiệm hiện tại.
3. Property tại đích khớp vendor, product, serial và cổng logic đã chọn.
4. Các liên kết hệ thống vẫn còn theo chính sách ban đầu.

Một đường dẫn tồn tại nhưng trỏ sai thiết bị là thất bại, không phải “đã tạo được tên”. So sánh thuộc tính, không chỉ nhìn số ttyUSB.

Nếu ứng dụng đã mở node trước khi tên thay đổi, file descriptor cũ của nó không tự được “chuyển” sang thiết bị khác chỉ vì symlink thay đích. Ứng dụng cần quản lý vòng đời mở/đóng và sự kiện mất kết nối phù hợp.

### 9.2. Không cần mở cổng để chứng minh symlink

Lệnh info, readlink và ls đủ cho việc xác minh tên trong bài. Không chạy `cat /dev/lab-meter`, ghi dữ liệu thử hoặc dùng một terminal serial chỉ để xem có quyền mở hay không.

Mở serial thật có thể chiếm cổng, thay trạng thái điều khiển hoặc làm thiết bị gắn sau phản ứng. Kiểm tra chức năng giao tiếp là bước riêng, dùng chương trình và điều kiện được thiết bị hỗ trợ.

### 9.3. Kiểm tra bền vững sau kết nối lại có kiểm soát

Nếu muốn xác minh tính ổn định, chỉ thao tác với adapter thử nghiệm đã ngừng sử dụng:

1. Dừng ứng dụng đang dùng adapter đó.
2. Ghi đích hiện tại và danh tính.
3. Ngắt rồi kết nối lại adapter theo cách phù hợp.
4. Xác định node hiện tại, không mặc định vẫn là ttyUSB0.
5. Kiểm tra lại symlink và toàn bộ thuộc tính nhận diện.
6. Nếu mục tiêu là theo thiết bị, có thể thử một cổng khác trong môi trường đã chuẩn bị.
7. Nếu mục tiêu là theo vị trí, giữ đúng đường kết nối đã định nghĩa.

Chưa thử đổi cổng thì chưa báo “ổn định qua mọi cổng”. Chưa thử trong cấu hình nhiều adapter thì chưa khẳng định không có xung đột khi cắm nhiều chiếc.

Không rút adapter đang làm console quản trị hoặc điều khiển hệ thống vận hành. Một bài đặt tên không đòi hỏi tạo mất kết nối trên thiết bị quan trọng.

## 10. Quan sát sự kiện để hiểu vì sao rule chạy

### 10.1. Theo dõi riêng subsystem cần dùng

Mở một terminal quan sát:

```bash
udevadm monitor --kernel --udev --property --subsystem-match=tty
```

Lệnh chờ sự kiện mới, không yêu cầu phát lại sự kiện. Nhấn Ctrl+C để dừng. Nếu cần quyền đọc bổ sung trong môi trường, dùng theo quyền được cấp; không thay đổi toàn bộ cấu hình daemon.

Đối chiếu hai loại dòng:

- `KERNEL`: sự kiện ở phía kernel.
- `UDEV`: sự kiện sau bước xử lý của udev.

Giữ DEVPATH, ACTION và các property liên quan để biết sự kiện thuộc đối tượng nào. Một lần cắm USB có thể tạo nhiều sự kiện cho thiết bị USB, interface và tty; vì đang lọc tty, bạn không nhìn thấy mọi tầng của lần cắm đó.

Tài liệu monitor giải thích cách quan sát sự kiện trước/sau xử lý tại [udevadm monitor](https://www.freedesktop.org/software/systemd/man/255/udevadm.html). Không suy ra thời gian khởi tạo toàn thiết bị chỉ từ một cặp dòng nếu còn nhiều đối tượng và dịch vụ khác.

### 10.2. Log daemon bổ sung cho kết quả info

```bash
journalctl -u systemd-udevd.service -b --no-pager
```

Nếu tài khoản không đọc đủ journal, ghi giới hạn hoặc dùng quyền phù hợp. Không thấy dòng về symlink ở mức log bình thường chưa có nghĩa rule không chạy. Đối chiếu kết quả info và đích liên kết trước.

Nếu cần chẩn đoán sâu hơn trên hệ thống đang vận hành, thay đổi mức debug cần có mục tiêu và thời gian kết thúc rõ ràng. Bài này không yêu cầu bật debug toàn daemon; dữ liệu info, verify và một sự kiện hẹp thường đủ cho bài tập.

## 11. Symlink không tự cấp quyền truy cập

Quyền của đích device node quyết định phần quan trọng của truy cập, cùng ACL, capability và các chính sách bảo vệ khác. Dòng symlink trông như có quyền rộng không có nghĩa mọi tài khoản mở được thiết bị.

Đối chiếu mà không mở cổng:

```bash
ls -l -- "$device" /dev/lab-meter
stat -L -c '%n %a %U %G' -- /dev/lab-meter
id
```

Nếu máy có công cụ ACL và cần xem:

```bash
getfacl -- "$device"
```

Một tài khoản có thể bị từ chối do group, ACL phiên đăng nhập, cấu hình dịch vụ, chính sách bảo vệ hoặc thiết bị đã bị ứng dụng khác sử dụng. Symlink chỉ giải quyết chọn tên, không giải quyết mọi nguyên nhân “Permission denied” hay “Device busy”.

Không dùng chmod 666 trên node hoặc một rule SUBSYSTEM rộng để chữa lỗi tên thiết bị. Quyền gán trực tiếp có thể mất khi node được tạo lại, còn quyền quá rộng có thể áp dụng nhầm nhiều thiết bị.

Nếu thực sự cần cấp quyền cho dịch vụ, phải xác định tài khoản dịch vụ, nhóm, chính sách ACL và cấu hình bảo vệ của unit. Cơ chế truy cập cho người dùng đăng nhập tại máy không mặc định thích hợp cho một daemon. Bài thực hành giữ nguyên quyền hiện có.

## 12. Những việc udev không nên gánh trong một rule đặt tên

Một rule có thể khai báo helper hoặc tác vụ RUN, nhưng vòng xử lý sự kiện cần ngắn. Không đặt tác vụ chạy dài, vòng lặp chờ, đồng bộ mạng, sao lưu hoặc mount filesystem trong rule của bài.

Theo mô hình systemd-udevd, các tác vụ chạy dài và truy cập mạng hoặc mount trong sandbox không phù hợp với cơ chế xử lý rule. Khi cần kích hoạt công việc dài theo vòng đời thiết bị, thiết kế một dịch vụ systemd với điều kiện và phụ thuộc thích hợp là nhánh riêng. Xem giới hạn RUN trong [tài liệu udev](https://www.freedesktop.org/software/systemd/man/255/udev.html).

Không coi việc thiết bị phát sự kiện add là bằng chứng ứng dụng đã sẵn sàng. Một số thiết bị có thể cần khởi tạo ở phần người dùng sau udev. Tương tự, settle chỉ nói về hàng đợi đang xử lý, không chứng minh thiết bị đo đã hoàn tất khởi động bên trong.

Không tự tạo symlink thủ công bằng ln rồi gọi đó là cấu hình udev bền vững. Một liên kết thủ công tới ttyUSB0 không chứa chính sách theo danh tính và có thể sai sau khi thứ tự phát hiện đổi.

## 13. Hoàn tác riêng rule của bài

Chỉ hoàn tác tệp và tên đã tạo cho bài. Nếu tệp đã được người khác thay đổi hoặc có nhiều rule hơn, đọc lại và hoàn tác riêng dòng của mình, không xóa cả tệp.

Với tệp riêng chỉ chứa rule thực hành đã xác nhận:

```bash
sudo cat /etc/udev/rules.d/99-lab-meter.rules
```

Sau khi đối chiếu đúng nội dung và phạm vi:

```bash
sudo rm -- /etc/udev/rules.d/99-lab-meter.rules
sudo udevadm control --reload-rules
```

Đây là xóa đúng một tệp cấu hình của bài, không dùng wildcard. Reload không tự làm mọi dấu vết của sự kiện trước biến mất ngay.

Để udev đối chiếu trạng thái thiết bị hiện tại với tập rule mới, có thể phát lại change vào **syspath đã xác nhận lại** của adapter thực hành, như mục 8, rồi kiểm tra liên kết. Một chu kỳ ngắt/kết nối lại adapter thử nghiệm khi không còn ứng dụng sử dụng cũng cho phép kiểm tra vòng đời đầy đủ.

Nếu tên còn tồn tại, xác định nó là symlink do nguồn nào tạo và có rule khác cùng yêu cầu tên hay không. Không xóa một device node hoặc dùng lệnh dọn hàng loạt dưới /dev. Thay đổi cấu hình đặt tên không gỡ driver hay xóa phần cứng.

Cuối cùng xác nhận:

- Rule riêng của bài không còn được nạp.
- Liên kết lab-meter không còn được tạo cho thiết bị đó.
- Node cơ sở và các liên kết hệ thống hoạt động theo chính sách ban đầu.
- Ứng dụng thử nghiệm đã được trả lại cấu hình phù hợp nếu trước đó đã đổi đường dẫn trong ứng dụng.

## 14. Phạm vi với đĩa và interface mạng

### 14.1. Thiết bị lưu trữ đã có nhiều kiểu tên

Đối với đĩa, có các tên như by-id, by-path, by-uuid và by-partuuid trong `/dev/disk`, khi hệ thống có đủ thông tin và rule tương ứng. Chúng không biểu diễn cùng danh tính:

- by-id liên quan nhận diện thiết bị được cung cấp.
- by-path liên quan đường kết nối.
- by-uuid liên quan UUID filesystem.
- by-partuuid liên quan định danh phân vùng.

Clone filesystem hoặc phân vùng có thể làm trùng định danh. Đổi filesystem cũng có thể đổi UUID trong khi phần cứng không đổi. Khi ứng dụng cần một volume cụ thể, chọn lớp định danh phù hợp thay vì đổi tên kernel sda/sdb.

Bài này không tạo rule trên đĩa, không format, mount hoặc trigger cả subsystem block. Việc đặt tên lưu trữ phải xét các lớp RAID, device mapper, LVM và cách hệ thống quản lý chúng.

### 14.2. Interface mạng không phải một node serial khác loại

Đổi tên interface mạng có cơ chế riêng, gồm chính sách tên và tệp systemd.link; Ubuntu còn có thể quản lý match/set-name qua cấu hình mạng tương ứng. Không chép `SYMLINK+="lab-meter"` thành cách tạo interface mạng mới.

Tài liệu udev dẫn tới [systemd.link](https://www.freedesktop.org/software/systemd/man/255/systemd.link.html) như cơ chế cấp cao hơn cho chính sách tên interface. Đổi tên card đang giữ kết nối có thể ảnh hưởng cấu hình và dịch vụ mạng; tác vụ đó cần kế hoạch riêng.

Điểm chung là chọn thuộc tính bền vững và kiểm chứng danh tính. Cách áp dụng cho serial, volume và interface mạng cần phù hợp với từng subsystem.

## 15. Chẩn đoán khi tên không như mong muốn

| Triệu chứng | Kiểm tra ưu tiên | Điều cần tránh |
|---|---|---|
| Không có node tty cơ sở | Thiết bị có được kernel/driver nhận không, đúng môi trường và đúng subsystem không. | Viết thêm symlink rule để thay thế driver chưa hoạt động. |
| Node có, không có by-id | Thuộc tính ID/serial/interface và rule serial có áp dụng không. | Kết luận udev hỏng chỉ vì một thư mục chưa có. |
| Rule verify đạt nhưng không có symlink | Match đúng thiết bị chưa, action hiện tại là gì, đã có sự kiện sau reload chưa. | Cho rằng kiểm tra cú pháp đã chứng minh kết quả runtime. |
| ATTR không khớp vendor/product | Thuộc tính có nằm trên node hiện tại hay trên USB cha. | Thay tất cả thành ATTRS mà không đọc cây. |
| Thêm điều kiện interface làm rule ngừng khớp | Điều kiện ATTRS có thuộc cùng một thiết bị cha hay bị ghép khác tầng. | Ghép mọi dòng thấy trong attribute-walk vào một rule. |
| Có hai adapter nhưng tên chỉ trỏ một chiếc | Rule có đủ danh tính duy nhất và cổng logic không. | Dựa vào thứ tự cắm hoặc link_priority để che nhận diện mơ hồ. |
| Symlink đổi đích sau kết nối lại | Đối chiếu danh tính, serial trùng và có nhiều rule dùng cùng tên không. | Coi việc link tồn tại là thành công. |
| Symlink đúng nhưng Permission denied | Quyền node đích, ACL, tài khoản và chính sách dịch vụ. | Chmod 666 hoặc đổi quyền cả subsystem. |
| Quy tắc mới chưa áp dụng sau reload | Reload chỉ nạp cấu hình; cần sự kiện phù hợp. | Restart daemon hoặc trigger toàn máy theo thói quen. |
| Không thấy sự kiện trong monitor | Bộ lọc subsystem, thời điểm bắt đầu theo dõi và nơi udev thực sự chạy. | Coi monitor là kho lịch sử sự kiện đã xảy ra trước khi mở lệnh. |
| Rule không được nạp | Đuôi .rules, đường dẫn, tên tệp trùng và lỗi cú pháp. | Sửa trực tiếp tệp do gói cung cấp. |
| Thiết bị nhiều cổng nhận cùng danh tính | Interface number, port và các liên kết hệ thống sẵn có. | Dùng một serial của vỏ thiết bị cho mọi cổng mà không phân vai trò. |

Khi debug, giữ ba cột ghi chú: thuộc tính thực tế, điều kiện rule và kết quả. Cách đối chiếu này dễ tìm sai lệch hơn việc thay nhiều điều kiện rồi trigger lặp lại mà không biết biến nào vừa sửa.

## 16. Bài thực hành có giới hạn

### 16.1. Tình huống

Một ứng dụng đo cần đường dẫn theo vai trò `/dev/lab-meter`. Adapter USB serial một cổng có serial duy nhất trong phòng thực hành. Bạn được phép cấu hình tên cho adapter đó; không thay quyền, cài driver hoặc điều khiển thiết bị gắn phía sau.

Mục tiêu là xác minh tên đi theo adapter kể cả khi số node thay đổi, sau đó có thể hoàn tác. Nếu chỉ có dữ liệu giả định, làm bài thiết kế và báo “chưa kiểm chứng runtime”, không viết rule lên máy thật.

### 16.2. Các bước

1. Ghi thời điểm, môi trường và phiên bản udevadm.
2. Xác định chính xác node, syspath và subsystem của adapter.
3. Đọc property, attribute-walk và các liên kết by-id/by-path hiện có.
4. Quyết định có thực sự cần symlink riêng; nếu liên kết có sẵn đáp ứng mục tiêu, ghi phương án đó.
5. Nếu cần tên riêng, chọn điều kiện đủ hẹp; xác nhận các ATTRS dùng cùng một USB cha và adapter một cổng.
6. Kiểm tra tệp và tên lab-meter chưa do nguồn khác sử dụng.
7. Soạn một rule riêng, verify, rồi reload.
8. Lấy lại syspath của đúng thiết bị, xem trước phạm vi trigger và chỉ phát change cho đối tượng đó.
9. Kiểm tra symlink, đích và thuộc tính; không mở cổng để thử giao tiếp.
10. Nếu điều kiện cho phép, làm một chu kỳ kết nối lại adapter đã dừng sử dụng, rồi xác minh danh tính và liên kết lần nữa.
11. Ghi kết quả và hoàn tác nếu đây chỉ là bài diễn tập.

Sau mỗi bước có thay đổi, đối chiếu kết quả trước khi tiếp tục. Nếu nhận diện mơ hồ hoặc xuất hiện hai thiết bị cùng đáp ứng, dừng nhánh áp dụng; chưa đặt một tên vai trò duy nhất cho tập thiết bị không phân biệt được.

### 16.3. Mẫu ghi nhận

```text
Thời điểm và môi trường:
Phiên bản udevadm:
Nơi udev xử lý sự kiện:

Mục tiêu tên:
  Theo danh tính thiết bị hay theo vị trí cắm:
  Ứng dụng cần tên này vì:

Thiết bị:
  Node hiện tại:
  DEVPATH/syspath:
  Subsystem:
  Vendor/product:
  Serial và bằng chứng không trùng:
  Interface/port nếu có:
  Thuộc tính lấy từ đối tượng nào:

Tên có sẵn:
  by-id:
  by-path:
  Lý do dùng/không dùng trực tiếp:

Rule:
  Tệp cấu hình riêng:
  Điều kiện match:
  Phép gán symlink:
  Kết quả verify:
  Reload và action áp dụng:

Xác minh:
  Đích lab-meter:
  Thuộc tính tại đích:
  Kết quả sau kết nối lại hoặc chưa thử:
  Giới hạn chưa kiểm chứng:

Hoàn tác:
  Tệp/dòng đã bỏ:
  Sự kiện sau reload:
  Trạng thái cuối:
```

Đưa vào báo cáo những trường nhận diện cần cho đối chiếu nội bộ. Khi chia sẻ ra ngoài, cân nhắc lược bớt serial và đường dẫn nhận diện nếu không cần, đồng thời vẫn giữ cấu trúc để người đọc hiểu rule.

## 17. Tình huống dữ liệu giả định

Hai adapter một cổng cùng model được cung cấp dữ liệu:

```text
Adapter A:
  Node hiện tại: /dev/ttyUSB1
  Subsystem: tty
  USB parent:
    idVendor=0403
    idProduct=6001
    serial=LAB-A001

Adapter B:
  Node hiện tại: /dev/ttyUSB0
  Subsystem: tty
  USB parent:
    idVendor=0403
    idProduct=6001
    serial=LAB-B002
```

Yêu cầu là lab-meter theo A, lab-console theo B, không phụ thuộc số thứ tự node.

Thiết kế rule giả định:

```udev
ACTION=="add|change", SUBSYSTEM=="tty", KERNEL=="ttyUSB[0-9]*", SUBSYSTEMS=="usb", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", ATTRS{serial}=="LAB-A001", SYMLINK+="lab-meter"
ACTION=="add|change", SUBSYSTEM=="tty", KERNEL=="ttyUSB[0-9]*", SUBSYSTEMS=="usb", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", ATTRS{serial}=="LAB-B002", SYMLINK+="lab-console"
```

Kết quả mong đợi ở lần quan sát hiện tại:

```text
/dev/lab-meter   -> /dev/ttyUSB1
/dev/lab-console -> /dev/ttyUSB0
```

Nếu lần sau hai node đánh số đổi chỗ, tên vai trò vẫn cần theo serial tương ứng. Không sửa rule từ ttyUSB1 sang ttyUSB0 theo mỗi lần cắm.

Đây mới là thiết kế từ dữ liệu đề bài. Trên máy thật cần kiểm tra thuộc tính, serial không trùng, số cổng và kết quả sự kiện; không lấy kết quả mong đợi làm bằng chứng đã thử.

## 18. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Tên node và symlink**

Sau khi áp dụng rule, cả `/dev/ttyUSB2` và `/dev/lab-meter` đều tồn tại, lab-meter trỏ tới ttyUSB2. Một người cho rằng rule chưa đổi tên thành công vì ttyUSB2 vẫn còn. Bạn giải thích thế nào?

**Bài 2 — Chỉ khớp model**

Hai adapter cùng vendor/product được cắm đồng thời. Rule chỉ dùng hai ID đó và cùng thêm lab-meter. Có thể dựa vào thứ tự cắm để bảo đảm lab-meter luôn là adapter A không? Cần thêm quyết định nhận diện gì?

**Bài 3 — Khác tầng cha**

attribute-walk có idVendor/idProduct/serial trên đối tượng USB device, còn bInterfaceNumber trên USB interface. Rule dùng cả bốn thuộc tính dưới dạng ATTRS trên cùng dòng và không khớp. Vì sao?

**Bài 4 — Reload nhưng chưa có tên**

Rule verify đạt và reload thành công, adapter vẫn cắm từ trước, chưa có sự kiện mới. Symlink chưa xuất hiện. Trạng thái này đã chứng minh rule sai chưa? Bước tiếp theo nào phù hợp trong phòng thực hành?

**Bài 5 — Mặc định action của trigger**

Rule chỉ khớp ACTION==add. Người học chạy trigger không chọn action và không thấy tên. Nêu điều cần kiểm tra về action; vì sao bài dùng add|change và ghi action rõ ràng?

**Bài 6 — Quyền truy cập**

Symlink đúng thiết bị, thuộc tính đúng, nhưng ứng dụng báo Permission denied. Có nên đổi symlink thành MODE=0666 hoặc chmod toàn bộ ttyUSB* không? Nêu lớp cần kiểm tra.

**Bài 7 — Thiết bị nhiều cổng**

Một adapter có cùng serial cho hai cổng tty. Rule của bài dùng serial duy nhất theo chiếc adapter nhưng chưa chọn port. Có thể gọi tên lab-meter là duy nhất cho một cổng chưa? Cần xem thêm dữ liệu nào?

**Bài 8 — Test và dry-run**

So sánh `udevadm verify`, `udevadm test` và `udevadm trigger --dry-run`. Lệnh nào chứng minh chắc ứng dụng sau cùng mở đúng thiết bị và hoạt động?

**Bài 9 — Hoàn tác**

Bạn bỏ tệp rule và reload, nhưng lab-meter vẫn còn ngay sau lệnh. Có nên xóa cả thư mục /dev/serial hoặc cleanup toàn cơ sở dữ liệu udev để sửa không? Nêu trình tự phù hợp.

### Gợi ý đáp án

**Bài 1:** Rule tạo một tên bổ sung, không đổi node cơ sở. ttyUSB2 tiếp tục tồn tại là bình thường. Điều cần kiểm tra là lab-meter có trỏ đúng danh tính thiết bị và còn đúng sau vòng đời cần hỗ trợ hay không.

**Bài 2:** Không. Nhiều thiết bị đòi cùng tên sẽ tạo xung đột; khi không có chính sách ưu tiên cụ thể, không có bảo đảm chiếc nào giữ liên kết. Cần chọn danh tính theo serial duy nhất/interface/port hoặc vị trí cắm theo đúng mục tiêu. Không dùng thứ tự cắm làm cam kết vận hành.

**Bài 3:** Nhiều khóa tìm cha trong cùng rule phải khớp trên cùng một đối tượng cha. Bốn thuộc tính đang lấy từ hai tầng khác nhau. Cần thiết kế lại dựa trên property interface đã có ở thời điểm phù hợp hoặc quy tắc có cấu trúc rõ, sau khi đọc dữ liệu thật.

**Bài 4:** Chưa. Reload nạp rule cho sự kiện sau, không tự thay trạng thái mọi thiết bị đang tồn tại. Xác nhận lại syspath và danh tính, xem trước trigger rồi phát một action mà rule hỗ trợ vào đúng adapter thử nghiệm, hoặc kết nối lại có kiểm soát khi adapter không được dùng.

**Bài 5:** Trigger mặc định dùng change trên hệ công cụ đang minh họa. Rule chỉ add có thể không khớp. Bài ghi add|change để chính sách tên được áp dụng cho hai action đã định nghĩa và chỉ định change khi thử trên node đang có. Không phát add giả hoặc mở rộng action tùy tiện cho thiết bị quan trọng chỉ để tạo đầu ra.

**Bài 6:** Không. Quyền symlink không thay quyền node đích và chính sách truy cập. Kiểm tra owner/group/mode của node, ACL, tài khoản ứng dụng, cấu hình bảo vệ của dịch vụ và các hạn chế môi trường. Quyền truy cập cần một chính sách riêng, không mở rộng cho mọi thiết bị cùng subsystem.

**Bài 7:** Chưa. Serial có thể phân biệt hai chiếc adapter nhưng chưa phân biệt hai cổng trong cùng chiếc. Xem by-id/by-path, ID_USB_INTERFACE_NUM, thông tin port và chuỗi cha. Chọn đúng cổng theo mục tiêu, đồng thời tránh ghép ATTRS khác tầng sai quy tắc.

**Bài 8:** Verify kiểm tra tệp rule, test mô phỏng xử lý và có thể đánh giá các thao tác/helper nên không coi là bộ kiểm tra văn bản không tác động, còn trigger dry-run chỉ cho biết phạm vi sẽ phát sự kiện. Không lệnh nào tự chứng minh ứng dụng cuối cùng hoạt động; phải xác minh liên kết/thuộc tính và kiểm tra chức năng riêng khi được phép.

**Bài 9:** Không dọn hàng loạt. Xác nhận đúng tệp riêng đã bỏ, reload, xác định lại đúng adapter và áp dụng sự kiện phù hợp hoặc chu kỳ kết nối lại an toàn, rồi đọc đích và nguồn tên nếu còn. Reload đơn thuần chưa tự hòa giải mọi trạng thái cũ. Không đụng device node hoặc cấu hình người khác.

## 19. Tiêu chí hoàn thành

Bài thực hành hoàn thành khi bạn có thể chứng minh:

- Biết node, syspath, subsystem và danh tính của đúng thiết bị.
- Hiểu tên theo ID khác tên theo đường kết nối.
- Đã xem xét liên kết hệ thống có sẵn trước khi thêm rule.
- Chọn điều kiện không mơ hồ với số thiết bị/interface/port thực tế.
- Phân biệt ATTR, ATTRS và ENV, giữ đúng quan hệ cùng thiết bị cha.
- Tạo tên bổ sung bằng SYMLINK+= mà không xóa node hoặc liên kết hệ thống.
- Kiểm tra rule trước khi nạp và hiểu giới hạn của verify/test.
- Phân biệt reload với sự kiện áp dụng, chỉ trigger đúng đối tượng đã xác nhận.
- Xác minh đích và thuộc tính, không chỉ xác minh tên tồn tại.
- Giữ quyền truy cập, driver và ứng dụng ngoài phạm vi thay đổi tên.
- Ghi giới hạn của thử nghiệm và hoàn tác riêng cấu hình đã tạo khi cần.
