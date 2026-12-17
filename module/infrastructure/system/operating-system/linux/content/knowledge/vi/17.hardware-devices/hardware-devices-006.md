# Viết quy tắc udev đơn giản cho thiết bị có định danh ổn định

Một bộ chuyển USB–serial có thể xuất hiện là `/dev/ttyUSB0` hôm nay và `/dev/ttyUSB1` ở lần cắm sau. Nếu cấu hình ứng dụng ghi cứng tên có số đó, ứng dụng có thể mở nhầm thiết bị khi thứ tự nhận diện thay đổi.

udev có thể tạo thêm một đường dẫn có ý nghĩa, chẳng hạn `/dev/lab-sensor`, trỏ tới node hiện tại của đúng thiết bị. Bài này hướng dẫn quan sát định danh, viết một rule hẹp, kiểm tra kết quả và gỡ thay đổi của bài học. Ví dụ thực hành dùng **một bộ chuyển USB–serial một cổng, có serial riêng đã xác minh**, trên máy Ubuntu do bạn quản lý.

Phần khảo sát và soạn rule có thể hoàn thành mà chưa cài rule. Phần áp dụng là tùy chọn khi có thiết bị học tập phù hợp, có thể rút/cắm mà không ảnh hưởng công việc khác.

## 1. Mục tiêu và sản phẩm

Sau bài học, bạn có thể:

- Phân biệt tên kernel, node thiết bị và symlink bổ sung.
- Chọn định danh theo thiết bị hoặc theo vị trí cắm đúng với mục tiêu.
- Dùng `udevadm info` để đọc property và chuỗi thuộc tính sysfs.
- Viết một rule gồm điều kiện khớp và phép gán symlink.
- Giải thích khác biệt giữa `ATTR`, `ATTRS` và `ENV`.
- Áp dụng rule cho một thiết bị học tập, kiểm chứng sau cắm lại và xử lý việc hoàn tác.
- Nhận biết khi không nên tạo rule vì định danh chưa đủ phân biệt.

Sản phẩm tối thiểu là một phiếu định danh và một rule dự thảo đã giải thích từng điều kiện. Sản phẩm của nhánh áp dụng có thêm bằng chứng symlink trỏ đúng đối tượng và kết quả hoàn tác hoặc lý do tiếp tục giữ rule.

Không dùng ổ đĩa chứa dữ liệu, bàn phím đang điều khiển máy, thiết bị mạng đang phục vụ phiên làm việc hoặc bộ chuyển serial của hệ thống thật để học cách rút/cắm. Nếu không có thiết bị phù hợp, dùng bài tập trên giấy và dừng trước áp dụng.

## 2. udev giải quyết vấn đề gì?

Kernel phát sinh sự kiện khi thiết bị xuất hiện, biến mất hoặc thay đổi trạng thái. udev xử lý sự kiện và các rule phù hợp để bổ sung thông tin, quyền truy cập hoặc symlink cho node thiết bị. Tổng quan cơ chế: [udev(7)](https://www.freedesktop.org/software/systemd/man/latest/udev.html).

Mô hình của bài:

~~~text
Một USB–serial cụ thể được cắm
              │
              ▼
Kernel và driver tạo node hiện tại
              │
              ▼
Sự kiện tty đi qua udev
              │ rule nhận đúng thiết bị
              ▼
/dev/lab-sensor → /dev/ttyUSBN
~~~

`N` là số thứ tự hiện tại, không phải phần định danh mà ứng dụng cần nhớ.

Một rule symlink không cài driver, không sửa firmware và không làm một thiết bị hỏng trở nên hoạt động. Đầu vào của bài là thiết bị đã có node character phù hợp và có dữ liệu định danh để quan sát.

### 2.1. Ba tên cùng tồn tại

| Tên | Ví dụ | Vai trò |
|---|---|---|
| Tên kernel/node hiện tại | `ttyUSB0` và `/dev/ttyUSB0` | Đối tượng mà hệ thống đã tạo trong lần nhận diện hiện tại |
| Định danh phần cứng hoặc property | Serial, vendor/product ID | Dữ liệu dùng để chọn thiết bị |
| Symlink theo vai trò | `/dev/lab-sensor` | Đường dẫn bổ sung cho ứng dụng |

Không dùng `NAME="lab-sensor"` để đổi tên một node serial. Trong bài này dùng `SYMLINK+=` để tạo đường dẫn bổ sung, còn node kernel vẫn tồn tại.

Nếu hai đường dẫn trỏ tới cùng node, quyền truy cập thiết bị vẫn dựa trên đối tượng đích và các chính sách liên quan. Tạo symlink không tự cấp quyền mở thiết bị.

### 2.2. Không phải mọi thiết bị đều có node thích hợp

Rule tạo symlink trong bài dành cho sự kiện có node `/dev`. Không áp nguyên mẫu này cho một thiết bị USB cha không có node tty hoặc một interface mạng.

Đổi tên interface mạng có cơ chế và yêu cầu riêng. Cũng không dùng alias serial làm đường mount filesystem. Chọn đúng loại thiết bị trước khi chọn khóa rule.

## 3. Kiểm tra xem hệ thống đã có tên phù hợp chưa

Trước khi viết rule, đọc:

~~~bash
ls -l /dev/serial/by-id
ls -l /dev/serial/by-path
~~~

Một thư mục có thể chưa tồn tại nếu không có thiết bị/quy tắc tương ứng. Giữ nguyên thông báo đó; không tạo thủ công cây này chỉ để có kết quả giống ví dụ.

Các rule serial của systemd có thể tạo các tên theo nhận diện và đường kết nối, có phân biệt interface/cổng khi dữ liệu phù hợp. Cách cụ thể phụ thuộc bản cài trên máy; tham khảo [60-serial.rules](https://github.com/systemd/systemd/blob/main/rules.d/60-serial.rules).

Nếu một symlink `by-id` đã xác định đúng thiết bị và ứng dụng dùng được đường đó, bạn có thể không cần rule riêng. Một alias ngắn chỉ thêm giá trị khi có nhu cầu vai trò rõ ràng, ví dụ “cảm biến nhiệt độ của bàn thử”.

Không sửa các rule do gói cung cấp chỉ để đổi một tên cục bộ. Dùng một file quản trị riêng khi thực sự cần.

### 3.1. Theo thiết bị hay theo vị trí?

| Mục tiêu | Loại dữ liệu cần xem | Hệ quả cần chấp nhận |
|---|---|---|
| Mang cùng thiết bị sang cổng USB khác nhưng giữ vai trò | Serial riêng và dữ liệu phân biệt chức năng | Thiết bị thay thế có serial khác sẽ không tự nhận vai trò |
| Thiết bị nào cắm vào một cổng vật lý thì nhận vai trò | Topology/đường kết nối ổn định trong cấu hình máy | Đổi cổng/hub có thể đổi tên; vai trò đi theo vị trí |
| Phân biệt hai adapter cùng mẫu | Cần thuộc tính phân biệt từng chiếc hoặc chính sách vị trí | Vendor/product ID riêng lẻ thường chưa đủ |
| Phân biệt hai chức năng của một thiết bị | Cần định danh thêm interface/cổng | Serial của toàn thiết bị có thể chưa đủ |

Không gọi một tên là “ổn định” mà bỏ qua điều kiện: ổn định qua cắm lại, qua đổi cổng, qua thay thiết bị hay qua thay cấu trúc USB? Bài chính chọn **đi theo một thiết bị cụ thể**, có serial riêng và chỉ một endpoint serial cần đặt tên.

### 3.2. Serial không phải chứng thực an ninh

Một chuỗi serial có thể trống, bị lặp hoặc có thể được thiết bị khác khai báo lại. Rule dùng chuỗi này để nhận diện theo dữ liệu quan sát, không phải xác thực mật mã.

Không cấp quyền đặc biệt cho một lớp thiết bị không tin cậy chỉ vì một serial trông có vẻ duy nhất. Trong bài, symlink không thay đổi quyền và không thực thi chương trình.

## 4. Quan sát thiết bị đích

### 4.1. Chọn node thật

Ghi ngữ cảnh:

~~~bash
date -Is
uname -r
udevadm --version
~~~

Xác định node từ trạng thái thật và quá trình kết nối đã biết. Với ví dụ một adapter USB–serial:

~~~bash
ls -l /dev/ttyUSB*
~~~

Nếu không có kết quả phù hợp, không tự tạo node và không chọn `/dev/ttyS0` làm vật thay thế. Thiết bị CDC ACM có thể có tên `ttyACM...`; chỉ dùng nhánh điều chỉnh khi đã xác định đúng kiểu đó.

Sau khi đã nhận đúng thiết bị, ví dụ:

~~~bash
device_node=/dev/ttyUSB0
test -c "$device_node"
printf 'Mã kiểm tra character device: %s\n' "$?"
~~~

`/dev/ttyUSB0` là ví dụ phải thay nếu node thật khác. Chỉ tiếp tục khi đối tượng đúng và kiểm tra đạt. Không coi số `0` là định danh lâu dài.

### 4.2. Đọc property của udev

~~~bash
udevadm info --query=property --name="$device_node"
udevadm info --query=symlink --name="$device_node"
~~~

Property có thể gồm `DEVNAME`, `DEVPATH`, `SUBSYSTEM`, `ID_BUS`, `ID_SERIAL_SHORT`, `ID_SERIAL`, `ID_VENDOR_ID`, `ID_MODEL_ID` hoặc thông tin interface. Danh sách phụ thuộc thiết bị và các rule đã xử lý; không yêu cầu mọi trường phải có.

Một property trong database không nhất thiết là một tệp thuộc tính trực tiếp của node sysfs hiện tại. Khi viết rule, không đổi mọi tên property thành `ATTRS{...}` theo tên gần giống.

Các truy vấn và cách đi chuỗi thuộc tính được mô tả trong [udevadm(8)](https://www.freedesktop.org/software/systemd/man/latest/udevadm.html).

### 4.3. Đọc chuỗi thuộc tính sysfs

~~~bash
udevadm info --attribute-walk --name="$device_node"
~~~

Đầu ra chia thành nhiều khối: thiết bị sự kiện, rồi các cấp cha. Một cấu trúc giản lược:

~~~text
looking at device '.../ttyUSB0':
    KERNEL=="ttyUSB0"
    SUBSYSTEM=="tty"
    ...

looking at parent device '.../usb-device':
    SUBSYSTEMS=="usb"
    ATTRS{idVendor}=="1a2b"
    ATTRS{idProduct}=="3c4d"
    ATTRS{serial}=="LAB_A17"
    ...
~~~

`1a2b`, `3c4d` và `LAB_A17` là dữ liệu giả định của bài trên giấy. Không đưa chúng vào file rule cho phần cứng thật.

Điểm cần ghi nhận là ba thuộc tính vendor, product và serial cùng xuất hiện trong **một khối cha**. Không cần chép toàn bộ cây PCI/USB vào rule.

### 4.4. Không trộn các cấp cha

Nếu một rule có nhiều điều kiện tìm theo cha, các điều kiện đó phải cùng khớp một đối tượng cha phù hợp. Đặc biệt, nhiều `ATTRS` trên cùng dòng không được lấy tùy ý từ các khối khác nhau.

Ví dụ sai về thiết kế: lấy `idVendor` và `serial` ở khối thiết bị USB, nhưng lấy `bInterfaceNumber` ở khối interface khác rồi ghép hết thành các `ATTRS` trong một rule. Từng giá trị có thể đúng riêng lẻ, nhưng không có một cha chứa đủ để cả nhóm khớp.

Bài chính tránh bài toán đó bằng cách chỉ nhận adapter một cổng, một endpoint tty và lấy bộ thuộc tính nhận diện từ cùng khối. Thiết bị nhiều interface/cổng cần thiết kế riêng thay vì bỏ bớt điều kiện cho rule “chạy được”.

## 5. Phiếu định danh trước khi viết rule

~~~text
Thiết bị vật lý:
Chức năng và lý do cần alias:
Node hiện tại:
Subsystem của sự kiện:
Đường sysfs:
Vendor ID:
Product ID:
Serial:
Các thuộc tính ở cùng khối cha nào:
Có bao nhiêu endpoint tty trên thiết bị:
Có thiết bị khác cùng serial không:
Các symlink sẵn có:
Tên alias dự kiến:
Tên alias hiện có ai sử dụng:
Những giới hạn chưa xác minh:
~~~

Kiểm tra danh tính trên các thiết bị cùng mẫu đang có trong môi trường. Một serial nhìn thấy một lần chưa chứng minh mọi chiếc khác đều khác.

Nếu không có serial riêng hoặc có nhiều endpoint chưa phân biệt, dừng nhánh rule theo thiết bị của bài này. Bạn vẫn có thể hoàn thành phân tích bằng cách mô tả thiếu dữ liệu gì và cân nhắc đường `by-path` nếu mục tiêu thật là vai trò theo cổng.

## 6. Cấu trúc một rule đơn giản

Một rule là danh sách các biểu thức, phân cách bằng dấu phẩy:

~~~text
DIEU_KIEN_1, DIEU_KIEN_2, ..., PHEP_GAN
~~~

Trong phạm vi bài này, tất cả điều kiện trên một dòng phải thỏa thì phép gán trên dòng mới được áp dụng.

| Thành phần | Cách đọc trong ví dụ |
|---|---|
| `ACTION=="add"` | Xét sự kiện thêm thiết bị |
| `SUBSYSTEM=="tty"` | Sự kiện đang xét thuộc subsystem tty |
| `KERNEL=="ttyUSB[0-9]*"` | Tên kernel thuộc mẫu dự kiến |
| `ATTRS{idVendor}=="..."` | Đọc thuộc tính nhận diện từ cấp cha phù hợp |
| `ATTRS{idProduct}=="..."` | Thu hẹp dòng sản phẩm |
| `ATTRS{serial}=="..."` | Thu hẹp tới chiếc đã được nhận diện |
| `SYMLINK+="lab-sensor"` | Thêm alias trong `/dev` |

Bộ lọc `KERNEL` ở đây chọn loại endpoint; không dùng số node làm nhận diện cá thể. Vai trò cá thể nằm ở bộ thuộc tính đã kiểm tra.

### 6.1. So sánh và gán

| Toán tử | Ý nghĩa cần dùng |
|---|---|
| `==` | So sánh |
| `!=` | So sánh không bằng |
| `=` | Gán giá trị; với danh sách có thể thay nội dung đã có |
| `+=` | Thêm mục vào một khóa dạng danh sách |

Vì muốn bổ sung alias mà giữ các link khác, bài dùng `SYMLINK+=`. Đừng thay bằng `SYMLINK=` theo thói quen gán biến Bash.

Rule không phải script shell. Dùng dấu ngoặc kép thẳng `"`, không dùng dấu ngoặc thông minh từ trình soạn thảo văn bản. Không chèn dấu chấm phẩy để chạy chuỗi lệnh.

Chuỗi mẫu như `ttyUSB[0-9]*` là pattern của rule, không phải biểu thức chính quy đầy đủ. Nếu serial chứa ký tự pattern, dấu ngoặc hoặc ký tự cần escape mà bạn chưa phân tích được, dừng việc sao chép vào rule đơn giản; không coi mọi chuỗi nhận từ thiết bị là literal an toàn.

### 6.2. ATTR, ATTRS và ENV

| Khóa | Nguồn dữ liệu |
|---|---|
| `ATTR{ten}` | Thuộc tính sysfs của chính thiết bị sự kiện |
| `ATTRS{ten}` | Tìm thuộc tính theo chuỗi cha, có ràng buộc cùng cha |
| `ENV{TEN}` | Property của thiết bị trong ngữ cảnh xử lý udev |
| `KERNEL` / `KERNELS` | Tên thiết bị hiện tại / tìm tên theo chuỗi cha |
| `SUBSYSTEM` / `SUBSYSTEMS` | Subsystem hiện tại / tìm theo chuỗi cha |

Không dùng `ATTR{serial}` trên node tty khi serial chỉ tồn tại ở thiết bị USB cha. Cũng không dùng `ENV{serial}` chỉ vì thấy một tệp sysfs tên `serial`.

Một phương án dựa vào property như `ENV{ID_SERIAL_SHORT}` có thể hữu ích nếu dữ liệu đó đã được tạo trước thời điểm rule chạy và đủ phân biệt endpoint. Phần thực hành chính dùng `ATTRS` để bạn có thể đối chiếu trực tiếp với cùng một khối cha, chưa dựa vào một property chưa xác minh thứ tự tạo.

Ngữ nghĩa khóa và toán tử được quy định trong [udev(7) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man7/udev.7.html).

## 7. Rule minh họa và cách kiểm tra phạm vi

Với **dữ liệu giả định** ở phần 4:

~~~udev
ACTION=="add", SUBSYSTEM=="tty", KERNEL=="ttyUSB[0-9]*", ATTRS{idVendor}=="1a2b", ATTRS{idProduct}=="3c4d", ATTRS{serial}=="LAB_A17", SYMLINK+="lab-sensor"
~~~

Không cài nguyên dòng này. Với thiết bị thật, thay bằng các giá trị đã quan sát và xác minh; giữ toàn bộ rule thành một dòng.

Đọc thành câu:

> Khi một endpoint ttyUSB được thêm vào, nếu có một cha phù hợp mang đúng vendor, product và serial đã chỉ định, thêm link lab-sensor tới node của endpoint đó.

Điều kiện đủ cho bài thực hành là chỉ có **một endpoint phù hợp trong toàn bộ phạm vi sử dụng**. Nếu hai endpoint cùng khớp và cùng yêu cầu alias, tên có thể trỏ tới đối tượng ngoài ý muốn. Không dùng ưu tiên link để che việc thiếu định danh.

### 7.1. Tại sao vendor/product chưa đủ?

Hai adapter cùng model thường có cùng cặp vendor/product. Rule chỉ dùng cặp này có thể chọn cả hai.

Thêm serial giúp khi serial thực sự phân biệt hai chiếc. Nếu hãng gán cùng serial hoặc để serial trống, cần chiến lược khác. Không tự tạo một số serial trong rule rồi coi nó đã được thiết bị cung cấp.

### 7.2. Tại sao serial vẫn chưa đủ cho thiết bị nhiều cổng?

Một thiết bị USB có thể có nhiều cổng serial dùng chung serial của toàn thiết bị. Khi đó cả các tty con đều nhìn thấy cùng bộ thuộc tính cha.

Cần bổ sung định danh endpoint được xác minh đúng lớp, hoặc dùng tên `by-id` đã gồm interface/cổng. Không thêm một `ATTRS` từ khối khác vào mẫu hiện tại cho đủ số điều kiện.

Nếu thật sự dùng property interface, phải đọc property trên đúng sự kiện tty, kiểm tra thời điểm nó có mặt và thử với mọi endpoint liên quan. Thiết kế đó nằm ngoài nhánh một cổng của bài.

### 7.3. Đặt tên alias

Chọn tên ngắn, rõ vai trò, không có khoảng trắng, ví dụ `lab-sensor`. Trong `SYMLINK` dùng tên tương đối dưới `/dev`; kết quả của ví dụ là `/dev/lab-sensor`.

Không chọn `ttyUSB0`, `sda` hoặc một tên node kernel có thể dùng. Không chiếm tên đang do rule/dịch vụ khác quản lý.

Kiểm tra cả file thường và symlink đứt:

~~~bash
if [ -e /dev/lab-sensor ] || [ -L /dev/lab-sensor ]; then
    ls -ld /dev/lab-sensor
    printf 'Tên đã tồn tại; dừng để xác định chủ sở hữu\n'
else
    printf 'Chưa thấy tên alias tại thời điểm kiểm tra\n'
fi
~~~

Tên chưa tồn tại ngay lúc đọc không chứng minh không có rule khác sẽ tạo nó ở sự kiện sau. Trong môi trường dùng chung cần biết quy ước quản lý tên.

## 8. File rule và thứ tự xử lý

Rule cục bộ của quản trị viên đặt dưới `/etc/udev/rules.d/` với đuôi `.rules`. Tên minh họa:

~~~text
/etc/udev/rules.d/99-lab-usb-serial.rules
~~~

Không sửa file do gói cung cấp dưới thư mục hệ thống. File cùng tên ở lớp quản trị có thể thay thế file cùng tên của lớp khác, vì vậy không lấy tên một rule có sẵn làm tên bài học.

Các file được xét theo thứ tự tên. Tiền tố `99-` không có nghĩa “luôn thắng”, “chỉ áp dụng thiết bị này” hay “không bị ảnh hưởng bởi rule khác”. Phạm vi do điều kiện quyết định; kết quả còn phụ thuộc toàn bộ rule liên quan.

Trong bài, chỉ tạo file riêng nếu tên đích chưa tồn tại và không thay thế rule của bất kỳ công việc nào khác.

## 9. Thực hành A — dự thảo mà chưa đổi /etc

### 9.1. Điều kiện trước

Bạn đã có phiếu định danh từ phần 5 và xác nhận:

- Đây là adapter học tập USB–serial một cổng.
- Chỉ có một endpoint tty đích.
- Vendor/product/serial lấy từ cùng khối cha.
- Serial không trống và không bị lặp trong phạm vi dùng.
- Alias chưa có chủ sở hữu.
- Thiết bị không phục vụ phiên làm việc hoặc hệ thống điều khiển thật.

Nếu một điều kiện không đạt, viết lý do bỏ qua áp dụng và giải các bài tập. Không cắt điều kiện khỏi rule chỉ để làm nhánh thực hành đi tiếp.

### 9.2. Tạo thư mục dự thảo

Trong thư mục làm việc thuộc quyền người dùng:

~~~bash
draft_dir=$(mktemp -d "$PWD/udev-lab.XXXXXX")
draft_rule="$draft_dir/99-lab-usb-serial.rules"
printf 'File dự thảo: %s\n' "$draft_rule"
~~~

Dừng nếu tạo thư mục lỗi. Không tiếp tục với biến chưa có giá trị.

Mở file bằng trình soạn thảo văn bản:

~~~bash
nano "$draft_rule"
~~~

Đưa vào một dòng theo mẫu đã giải thích, bằng giá trị thật của bạn. Có thể thêm dòng comment nói mục tiêu và phạm vi, không ghi thông tin bí mật hoặc dữ liệu thừa.

Đọc lại:

~~~bash
cat "$draft_rule"
~~~

Đối chiếu từng ký tự với phiếu. Không dán trực tiếp đầu ra `udevadm info` như một file rule hoàn chỉnh; đầu ra có nhiều khối và nhiều thuộc tính không cần dùng.

### 9.3. Kiểm tra cú pháp khi phiên bản có hỗ trợ

Xem công cụ cài trên máy:

~~~bash
udevadm --help
~~~

Nếu có subcommand `verify`:

~~~bash
udevadm verify "$draft_rule"
verify_rc=$?
printf 'Mã thoát kiểm tra rule: %s\n' "$verify_rc"
~~~

Nếu không có, ghi “phiên bản không có verify”; không coi đây là lỗi cú pháp file và không nâng cấp cả systemd chỉ để làm bài.

Một kết quả verify đạt chưa chứng minh serial là duy nhất, rule đã khớp thiết bị hay alias trỏ đúng đích. Công cụ không thể suy ra vai trò vật lý mà bạn muốn. Ngược lại, nếu verify báo lỗi, sửa dự thảo và đọc lại trước khi cân nhắc cài.

### 9.4. Kiểm tra logic trên giấy

Với mỗi điều kiện, lập một dòng:

~~~text
ACTION: sự kiện sẽ tạo khi cắm lại là gì?
SUBSYSTEM: lấy từ thiết bị sự kiện nào?
KERNEL: chỉ phân loại endpoint hay đang cố định số node?
ATTRS: mỗi thuộc tính nằm ở đâu, có cùng cha không?
Serial: phân biệt cá thể nào, có bị lặp không?
SYMLINK: có duy nhất một endpoint được quyền tạo tên này không?
~~~

Tạo thêm trường hợp âm: một adapter khác cùng model nhưng serial khác phải **không** nhận alias. Nếu chưa có thiết bị đối chiếu, ghi trường hợp đó chưa kiểm thử, không tuyên bố đã xác nhận bằng phần cứng.

### 9.5. Điều kiện hoàn thành A

Bạn có file dự thảo, kết quả kiểm tra khả dụng và giải thích phạm vi. Chưa có file trong `/etc` và chưa có tác động do rule của bài lên thiết bị.

Kết luận đúng:

> Đã soạn rule cho một endpoint xác định và kiểm tra đầu vào. Chưa cài, chưa tạo sự kiện để áp dụng và chưa kiểm chứng alias runtime.

Đừng ghi “udev đã nhận tên mới” khi mới lưu file ở thư mục dự thảo.

## 10. Thực hành B — cài và áp dụng có kiểm soát

### 10.1. Chuẩn bị phạm vi

Chỉ thực hiện trên máy bạn quản lý và adapter học tập có thể rút/cắm. Trên VM, phải biết thiết bị USB đã được đưa tới đúng guest; nếu guest không nhận thiết bị thì rule trong guest không xử lý được sự kiện của host.

Bài không dùng container để thay rule của máy chủ. Container có thể dùng thiết bị được cấp sẵn nhưng không có đầy đủ chuỗi sự kiện/udev của host.

Trước khi cài, đóng ứng dụng đang dùng adapter học tập. Không thử bằng cách gửi byte ra cổng serial: mở một cổng cũng có thể thay tín hiệu điều khiển hoặc reset thiết bị kết nối phía sau.

### 10.2. Kiểm tra file đích chưa có

~~~bash
rule_path=/etc/udev/rules.d/99-lab-usb-serial.rules

if [ -e "$rule_path" ] || [ -L "$rule_path" ]; then
    ls -ld "$rule_path"
    printf 'File đích đã tồn tại; dừng, không ghi đè\n'
else
    printf 'Tên file đích chưa có tại thời điểm kiểm tra\n'
fi
~~~

Nếu file đã tồn tại, không tiếp tục lệnh cài bên dưới. Dừng để xác định công việc đang sở hữu file. Không đổi tên file của người khác hoặc sửa nó theo rule bài học.

Đọc lại `draft_rule` và xác nhận biến vẫn trỏ đúng file dự thảo đã kiểm tra. Mỗi lần mở terminal mới cần đặt lại biến theo đường thật.

### 10.3. Cài đúng file của bài

Khi mọi điều kiện đã đạt và vừa kiểm tra lại file đích chưa có:

~~~bash
sudo install -o root -g root -m 0644 "$draft_rule" "$rule_path"
install_rc=$?
printf 'Mã thoát cài file rule: %s\n' "$install_rc"
~~~

Nếu lỗi, dừng và ghi nhận. Nếu thành công, đọc lại file đã cài:

~~~bash
sudo cat "$rule_path"
cmp "$draft_rule" "$rule_path"
printf 'Mã so sánh dự thảo với file đã cài: %s\n' "$?"
~~~

`cmp` không có đầu ra và mã `0` cho biết nội dung hai file khớp tại thời điểm đó. Điều này chưa chứng minh rule đã xử lý sự kiện.

Việc đặt file trong thư mục rule có thể được daemon phát hiện; không coi khoảng thời gian trước khi gõ reload là vùng bảo đảm rule chưa thể dùng. Chuẩn bị thiết bị và phạm vi trước khi cài.

### 10.4. Yêu cầu nạp lại rule

~~~bash
sudo udevadm control --reload-rules
reload_rc=$?
printf 'Mã thoát reload: %s\n' "$reload_rc"
~~~

Đọc trợ giúp của phiên bản nếu không nhận tùy chọn. Reload yêu cầu daemon đọc lại rule; nó không tự phát sinh một sự kiện add cho mọi thiết bị đang tồn tại.

Không cần restart cả daemon chỉ để tạo symlink của bài. Restart không thay thế kiểm tra rule hoặc việc chọn đúng sự kiện.

### 10.5. Theo dõi một chu kỳ rút/cắm

Ở terminal theo dõi:

~~~bash
udevadm monitor --kernel --udev --property --subsystem-match=tty
~~~

Nếu bị giới hạn quyền, ghi rõ hoặc dùng quyền quan sát được cấp cho môi trường. Lệnh theo dõi chạy tới khi bạn dừng bằng `Ctrl+C`.

Tại adapter học tập đã xác định:

1. Rút đúng adapter khi không có ứng dụng dùng.
2. Chờ thấy sự kiện tháo tương ứng.
3. Cắm lại adapter.
4. Quan sát sự kiện add của node tty mới.
5. Ghi node hiện tại, đường thiết bị và các property liên quan.
6. Dừng monitor khi đã thu được dữ liệu cần thiết.

Monitor có thể thấy sự kiện của nhiều tty; không gán mọi dòng cho adapter của bài. Nối bằng thời điểm, đường sysfs và bộ thuộc tính.

Không rút/cắm một thiết bị khác để làm xuất hiện dòng add. Sự kiện của sai thiết bị không giúp kiểm chứng rule đích.

### 10.6. Vì sao bài không trigger toàn bộ?

`udevadm trigger` tạo lại sự kiện, làm các rule phù hợp được xử lý. Chạy nó không giới hạn có thể liên quan nhiều thiết bị và các hành động ngoài rule nhỏ vừa viết.

Nhánh chính dùng hotplug thật của adapter học tập để quan sát đúng vòng đời. Nếu không thể rút/cắm, bạn vẫn hoàn thành bản dự thảo và báo chưa thử runtime, thay vì kích hoạt toàn hệ thống.

Khi một quản trị viên dùng trigger trong một công việc chẩn đoán riêng, cần chọn đúng syspath, đúng action và đọc trước phạm vi bằng `--dry-run --verbose`. Bản dry-run đó chỉ cho biết mục tiêu trigger, không chạy thử logic rule.

Lưu ý rule mẫu chỉ khớp `ACTION=="add"`. Một sự kiện `change` không đáp ứng điều kiện đó; không bỏ ACTION khỏi rule một cách máy móc để mọi cách kích hoạt đều “được”.

Các thao tác quản lý, theo dõi, verify và mô phỏng là các chức năng khác nhau của [udevadm](https://manpages.debian.org/bookworm/udev/udevadm.8.en.html).

## 11. Kiểm chứng alias sau sự kiện

### 11.1. Có link chưa?

~~~bash
ls -l /dev/lab-sensor
test -L /dev/lab-sensor
printf 'Mã kiểm tra symlink: %s\n' "$?"
~~~

Nếu link không tồn tại, giữ kết quả để chẩn đoán. Không tạo bằng `ln -s` rồi dùng nó như bằng chứng rule hoạt động.

### 11.2. Link trỏ tới đâu?

~~~bash
readlink -e /dev/lab-sensor
~~~

Đọc node hiện tại và truy ngược:

~~~bash
udevadm info --query=property --name=/dev/lab-sensor
udevadm info --attribute-walk --name=/dev/lab-sensor
~~~

Đối chiếu vendor/product/serial và endpoint với phiếu. Một link trỏ được tới `ttyUSB0` chưa đủ; cần biết node đó thuộc đúng adapter.

Kiểm tra loại đích:

~~~bash
test -c /dev/lab-sensor
printf 'Mã kiểm tra đích character device: %s\n' "$?"
~~~

Một symlink đứt có thể thỏa `-L` nhưng không thỏa kiểm tra đích. Vì vậy, không chỉ xem tên có trong danh sách `ls`.

### 11.3. Cắm lại và đổi cổng trong phạm vi đã chọn

Một vòng kiểm tra gợi ý:

| Ca | Kết quả mong muốn |
|---|---|
| Cắm adapter đích | Alias xuất hiện và trỏ đúng endpoint |
| Rút adapter đích | Alias do udev quản lý không còn đại diện một thiết bị đang hiện diện |
| Cắm lại cùng adapter | Alias trở lại với cùng định danh dù số tty có thể đổi |
| Đổi cổng USB của adapter đích nếu được phép | Rule theo serial vẫn chọn cùng thiết bị trong phạm vi khảo sát |
| Cắm adapter khác cùng model, serial khác | Nó không nhận alias của thiết bị đích |

Không cần thao tác các ca mà bạn chưa có thiết bị hoặc chưa có quyền. Ghi rõ ca chưa thử.

Một ca không đổi số tty vẫn có giá trị kiểm tra hotplug, nhưng chưa phải bằng chứng “đã đổi số và alias vẫn đúng”. Không sửa tên node hoặc cắm thiết bị không cần thiết chỉ để tạo một số khác trong báo cáo.

### 11.4. Alias không chứng minh quyền hoặc chức năng

Rule của bài không đổi `OWNER`, `GROUP`, `MODE` hay ACL. Nếu ứng dụng báo permission denied, đó là câu hỏi quyền truy cập riêng.

Không thêm `MODE="0666"` để làm lỗi biến mất. Cần kiểm tra quyền của đích, tài khoản/nhóm phù hợp và chính sách truy cập của máy. Tên ổn định và quyền truy cập là hai yêu cầu khác nhau.

Bài cũng chưa kiểm tra truyền nhận dữ liệu serial. Chỉ mở đúng node không chứng minh tốc độ baud, dây, giao thức hoặc thiết bị phía sau đã đúng.

## 12. udevadm test không phải một máy ảo cách ly

Có thể bắt gặp cú pháp chẩn đoán:

~~~text
udevadm test --action=add DUONG_SYSFS_CUA_THIET_BI
~~~

Đây là mô phỏng xử lý sự kiện trên thiết bị và môi trường rule hiện tại, không phải một parser chỉ đọc duy nhất file vừa viết. Tùy phiên bản và tập rule, các bước import, chương trình kiểm tra hoặc thay đổi trạng thái liên quan có thể được thực hiện; không coi nó là cam kết “không có tác dụng phụ”.

Các hành động `RUN` cũng không được kiểm chứng đầy đủ bằng việc nhìn thấy chúng trong đầu ra mô phỏng. Nếu bạn dùng test trong VM học tập để điều tra, đọc tài liệu phiên bản và toàn bộ output, ghi nó là kết quả chẩn đoán; kiểm tra runtime bằng sự kiện thật vẫn là bước riêng.

Nhánh chính không cần chạy test để thay cho verify. Nếu không có verify, đọc logic thủ công và áp dụng có kiểm soát trên adapter học tập sau khi đủ điều kiện, hoặc dừng ở dự thảo. Không dùng test trên thiết bị production với các rule không rõ hành động chỉ vì một hướng dẫn gọi nó là “dry run”.

## 13. Hoàn tác rule của bài

### 13.1. Xác nhận đúng file trước

Hoàn tác chỉ dành cho file do bài vừa tạo. Đọc lại và đối chiếu nội dung:

~~~bash
sudo cat /etc/udev/rules.d/99-lab-usb-serial.rules
~~~

Nếu file đã được người khác thay đổi hoặc đang phục vụ công việc thực tế khác, dừng trước đổi tên/xóa. Bài không có quyền thu hồi chính sách của công việc đó.

### 13.2. Vô hiệu hóa đúng file riêng

Khi đã xác nhận đúng file bài học, không có người sử dụng alias và tên đích chưa tồn tại:

~~~bash
ls -ld /etc/udev/rules.d/99-lab-usb-serial.rules.disabled
~~~

Thông báo không tồn tại là điều kiện mong đợi ở nhánh này. Nếu đã có file/symlink đích, không ghi đè.

Sau đó:

~~~bash
sudo mv -- /etc/udev/rules.d/99-lab-usb-serial.rules \
    /etc/udev/rules.d/99-lab-usb-serial.rules.disabled
sudo udevadm control --reload-rules
~~~

Kiểm tra kết quả từng lệnh. Đuôi `.disabled` không được xử lý như file `.rules`; bản này phục vụ lưu nội dung để đối chiếu, không phải một file rule đang hoạt động.

Không đổi tên cả thư mục rules.d và không xóa rule do gói cung cấp.

### 13.3. Kiểm tra sau một chu kỳ mới

Đóng ứng dụng dùng adapter học tập, rút/cắm lại đúng thiết bị như phần B. Đọc:

~~~bash
ls -l /dev/lab-sensor
udevadm info --query=symlink --name=NODE_HIEN_TAI_DA_XAC_DINH
~~~

Thay chỗ giữ chỗ bằng node thật sau cắm. Mục tiêu là alias của bài không được tạo trở lại, trong khi node chính và các tên hệ thống vẫn theo cơ chế bình thường.

Reload hoặc đổi tên file không bảo đảm xóa ngay link đang hiện diện từ một sự kiện trước. Đó là lý do kiểm tra sau vòng hotplug, thay vì xóa thủ công link để tạo ảnh “đã dọn sạch”.

Nếu alias còn xuất hiện, tìm rule khác hoặc phạm vi thay đổi chưa đúng. Không dùng `rm` với đường dẫn `/dev` theo suy đoán; đừng xóa node thật.

### 13.4. Ghi trạng thái cuối

Chọn một trạng thái có giải thích:

| Trạng thái | Khi dùng |
|---|---|
| `DU_THAO_ONLY` | Chỉ quan sát/soạn, chưa cài |
| `AP_DUNG_DA_KIEM_CHUNG` | Đã cài và có bằng chứng alias đúng |
| `DA_HOAN_TAC` | File riêng đã vô hiệu, sự kiện mới không tạo alias của bài |
| `CHUA_XAC_NHAN` | Có bước đã thực hiện nhưng chưa đủ bằng chứng trạng thái cuối |

Nếu giữ rule vì có nhu cầu thật, ghi lý do, người quản lý và giới hạn thiết bị. Không dùng nhãn “đã hoàn tác” chỉ vì đã gọi reload.

## 14. Khi rule chưa cho kết quả mong muốn

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra | Bước đọc phù hợp |
|---|---|---|
| File không được dùng | Sai đuôi, sai thư mục, file cùng tên che nhau | Tên file, vị trí và log parser |
| Có lỗi cú pháp | Dấu ngoặc, toán tử, dấu phẩy, ký tự lạ | Đọc file thật và kết quả verify nếu có |
| Rule không khớp | Sai subsystem/action/node hoặc thuộc tính | Property, attribute-walk và sự kiện monitor |
| Từng thuộc tính đúng nhưng nhóm không khớp | Ghép `ATTRS` từ nhiều cha | Đối chiếu từng khối cha |
| Reload thành công nhưng không có alias | Chưa có sự kiện phù hợp | Monitor và vòng hotplug đã cho phép |
| Trigger không làm rule chạy | Action không khớp hoặc mục tiêu sai | Điều kiện ACTION và phạm vi sự kiện |
| Alias lúc trỏ chiếc này, lúc chiếc khác | Nhiều endpoint cùng khớp | Kiểm tra serial, interface và thiết bị cùng model |
| Alias đúng nhưng mở bị từ chối | Quyền/ACL/chính sách của đích | Quyền thực tế và ngữ cảnh tài khoản |
| Symlink có nhưng đích không tồn tại | Trạng thái cũ/đứt, thiết bị đã tháo | `readlink -e`, node thật và sự kiện |
| Sau hoàn tác vẫn có alias | Chưa có vòng đời mới hoặc rule khác tạo | File hiệu lực, monitor và link sau hotplug |

### 14.1. Đọc log parser

Có thể xem log của daemon theo quyền được cấp:

~~~bash
journalctl -u systemd-udevd -b --no-pager
~~~

Thu hẹp theo mốc thời gian khi cần:

~~~bash
journalctl -u systemd-udevd -b --since "10 minutes ago" --no-pager
~~~

Tên hiển thị và mức chi tiết có thể khác theo bản Ubuntu. Không có dòng lỗi không chứng minh rule khớp đúng thiết bị. Cần đối chiếu kết quả alias sau sự kiện.

Giữ log liên quan, không xóa journal hoặc thay mức debug toàn hệ thống trong thời gian dài để làm bài nhỏ.

### 14.2. Kiểm tra một yếu tố mỗi lần

Một vòng chẩn đoán hợp lý:

1. Xác định file và nội dung đang được dùng.
2. Xác định thiết bị sự kiện thật.
3. Đối chiếu action, subsystem và tên kernel.
4. Đối chiếu khối thuộc tính cha.
5. Kiểm tra có một hay nhiều endpoint khớp.
6. Xác định sự kiện mới đã xử lý chưa.
7. Kiểm tra link và định danh đích.

Nếu bạn sửa cả tên file, action, serial và quyền cùng lúc, kết quả có thể xuất hiện nhưng không giải thích được vì sao. Giữ dự thảo và ghi từng thay đổi có căn cứ.

Không bỏ serial để thử rồi quên thêm lại. Một rule rộng hơn có thể cho link xuất hiện vì chọn sai thiết bị, khiến phép thử trông thành công.

## 15. Giới hạn nên giữ trong một rule đơn giản

### 15.1. Đặt tên khác với cấp quyền

Rule bài học chỉ thêm symlink. Một yêu cầu cấp quyền cần xác định ai cần truy cập, truy cập chức năng gì và chính sách đang dùng.

Không làm mọi tty có quyền ghi cho tất cả người dùng. Cũng không đặt quyền của symlink như thể nó là đối tượng độc lập giải quyết việc mở thiết bị đích.

Các cơ chế nhóm hoặc truy cập theo phiên desktop có yêu cầu riêng về phạm vi và thứ tự rule. Học đặt tên xong không có nghĩa đã thiết kế chính sách truy cập cho toàn bộ thiết bị.

### 15.2. Không nhúng công việc dài vào RUN

Không dùng một rule symlink nhỏ để gọi vòng lặp, tải mạng, sao lưu, mount hoặc chạy daemon. Xử lý sự kiện cần gọn và có vòng đời phù hợp.

Nếu có nhu cầu khởi động dịch vụ dài theo thiết bị, thiết kế service và quan hệ thiết bị của systemd trong một nhiệm vụ riêng. `SYSTEMD_WANTS` có quy tắc kích hoạt và trạng thái riêng; không chỉ thêm một dòng là thay thế mọi quản lý vòng đời. Tham khảo [systemd.device](https://www.freedesktop.org/software/systemd/man/latest/systemd.device.html).

Bài này không có `RUN`, `PROGRAM` hay ghi `ATTR`. Việc không cần chương trình ngoài giúp phạm vi thay đổi của rule dễ xem xét hơn.

### 15.3. Không dùng tên ổn định làm bảo đảm thiết bị sẵn sàng

Node và link xuất hiện không có nghĩa cảm biến đã hoàn tất khởi tạo giao thức hoặc ứng dụng đã có thể đọc ngay dữ liệu hợp lệ.

Ứng dụng cần xử lý trạng thái thiết bị biến mất, lỗi mở và thời gian sẵn sàng theo thiết kế riêng. Đường dẫn ổn định chỉ giải quyết việc chọn đích.

### 15.4. Vòng đời ứng dụng khi cắm lại

Nếu ứng dụng đã mở node rồi thiết bị bị rút, việc alias xuất hiện lại không tự chuyển file descriptor cũ sang thiết bị mới.

Không kỳ vọng rule sẽ làm một tiến trình đang lỗi tự kết nối lại. Kiểm tra hành vi reconnect của ứng dụng theo tài liệu và chỉ làm khi đã có kế hoạch cho chức năng đó.

## 16. Bài tập tình huống

Các dữ liệu dưới đây chỉ dùng để suy luận, không cài nguyên lên máy. Làm phần này trước khi đọc hướng dẫn trả lời.

### Bài 1 — node đổi số

Adapter A có serial riêng `LAB_A17`. Lần đầu là `ttyUSB0`; sau cắm lại là `ttyUSB1`. Rule dùng đầy đủ bộ thuộc tính của A và thêm `lab-sensor`.

1. Đường dẫn nào ứng dụng nên dùng nếu mục tiêu là đi theo A?
2. Node kernel có cần đổi tên thành `lab-sensor` không?
3. Có thể chỉ kiểm tra tên link mà bỏ qua đích không?

### Bài 2 — hai thiết bị cùng model

A và B có cùng vendor/product, serial lần lượt `LAB_A17` và `LAB_B42`. Một rule chỉ dùng vendor/product, mọi endpoint cùng thêm `lab-sensor`.

1. Vì sao đây chưa phải nhận diện A?
2. Cần bổ sung dữ liệu nào trong phạm vi bài?
3. Nếu serial hai chiếc cũng giống nhau, có thể tự đặt chuỗi khác trong rule để sửa phần cứng không?

### Bài 3 — sai ATTR

`serial` chỉ hiện trong khối thiết bị USB cha. Rule đặt `ATTR{serial}=="LAB_A17"` trên sự kiện tty.

1. Sai lệch nằm ở đâu?
2. Sửa sang `ATTRS` có đủ trong mọi thiết bị không?
3. Phải kiểm tra thêm điều gì?

### Bài 4 — trộn hai khối cha

Khối USB device có vendor/product/serial. Khối USB interface có `bInterfaceNumber`. Người học đưa tất cả vào một nhóm `ATTRS` trong cùng rule.

1. Vì sao từng giá trị đúng mà rule vẫn không khớp?
2. Với adapter một cổng của bài, nên làm gì?
3. Với thiết bị nhiều cổng, có nên xóa mọi điều kiện endpoint để dùng chung alias không?

### Bài 5 — reload nhưng chưa có tên

File hợp lệ đã cài, reload trả `0`, adapter vẫn cắm từ trước. Không có alias. Rule chỉ khớp action add.

1. Reload đã chứng minh điều gì?
2. Bước kiểm chứng nào còn thiếu?
3. Có nên restart daemon hoặc trigger mọi thiết bị theo phản xạ không?

### Bài 6 — dùng change với rule add

Người học tạo một sự kiện change cho đúng syspath, nhưng rule yêu cầu `ACTION=="add"`.

1. Vì sao khớp địa chỉ vẫn chưa đủ?
2. Có nên bỏ ACTION khỏi mọi rule để chữa không?
3. Bài thực hành chính dùng cách nào để có sự kiện thích hợp?

### Bài 7 — verify thành công

`udevadm verify` trả `0` cho rule chứa một serial gõ sai nhưng cú pháp hợp lệ.

1. Kết quả đó có mâu thuẫn không?
2. Điều gì verify chưa kiểm tra?
3. Cần đối chiếu gì trước khi cài?

### Bài 8 — alias đúng, permission denied

Alias trỏ đúng adapter. Ứng dụng của người dùng không mở được thiết bị.

1. Có thể coi rule đặt tên đã thất bại không?
2. Tạo symlink có tự cấp quyền không?
3. Vì sao thêm `MODE="0666"` không phải cách sửa mặc định?

### Bài 9 — tên sẵn có

`/dev/serial/by-id/...` đã trỏ đúng adapter. Ứng dụng cho phép dùng đường dẫn này.

1. Có bắt buộc tạo rule riêng không?
2. Khi nào alias theo vai trò có ích?
3. Cần cân nhắc trách nhiệm quản lý nào khi thêm alias?

### Bài 10 — thiết bị nhiều endpoint

Một adapter hai cổng có cùng serial ở cả hai tty con. Rule nhận diện toàn thiết bị và cho cả hai cùng `lab-sensor`.

1. Vấn đề thuộc cú pháp hay phạm vi?
2. Cần dữ liệu nào để phân biệt?
3. Có nên dùng link priority để quyết định cổng nào “may mắn” nhận tên không?

### Bài 11 — hoàn tác chưa đủ

Người học đổi đuôi file sang `.disabled` và reload nhưng chưa có vòng hotplug. Link cũ vẫn hiện.

1. Có thể kết luận hoàn tác thất bại chưa?
2. Cần kiểm chứng gì?
3. Vì sao xóa link thủ công không chứng minh rule đã thôi tạo nó?

### Bài 12 — serial giống người tin cậy

Một thiết bị lạ khai báo serial giống adapter của bài. Một người cho rằng alias chứng minh đây là thiết bị đã được chứng thực.

1. Serial trong rule cung cấp loại nhận diện nào?
2. Rule có kiểm tra mật mã không?
3. Có nên dựa vào alias này để tự cấp quyền đặc biệt hoặc chạy lệnh quan trọng không?

### Bài 13 — không có verify

Máy Ubuntu cũ không nhận subcommand verify. Người học nghĩ cần cập nhật toàn bộ systemd để hoàn thành bài.

1. Thiếu subcommand có chứng minh rule sai không?
2. Những phần nào vẫn hoàn thành được?
3. Nếu chưa có môi trường áp dụng phù hợp, trạng thái cuối là gì?

### Bài 14 — test và bằng chứng runtime

Đầu ra test nhắc tới alias dự kiến. Chưa có sự kiện hotplug thật và chưa kiểm tra đích.

1. Có thể tuyên bố ứng dụng đã dùng đúng adapter chưa?
2. Những bằng chứng nào còn thiếu?
3. Vì sao không coi test là một hộp cát chỉ đọc file mới?

## 17. Hướng dẫn trả lời

### Bài 1

Dùng alias `/dev/lab-sensor` nếu nó đã được kiểm chứng đi theo A. Node kernel giữ tên hiện tại; alias chỉ bổ sung đường dẫn.

Cần kiểm tra cả link, đích đang tồn tại, loại node và thuộc tính của đích. Tên đúng mà trỏ sai là lỗi quan trọng hơn việc không có link.

### Bài 2

Vendor/product nhận diện dòng thiết bị, chưa phân biệt chiếc A với B. Trong phạm vi bài, thêm serial thật đã kiểm tra cùng bộ thuộc tính cha.

Nếu serial lặp, một chuỗi tưởng tượng trong rule không thay đổi định danh thiết bị. Cần chiến lược khác, chẳng hạn vai trò theo cổng nếu đúng nhu cầu, và ghi giới hạn.

### Bài 3

`ATTR` đọc ở thiết bị sự kiện, trong khi dữ liệu đang ở cha. `ATTRS` có thể phù hợp khi đã xác định đúng cấp.

Vẫn phải kiểm tra bộ thuộc tính cùng cha, tính riêng của serial và số endpoint. Đổi tên khóa đúng chưa tự giải quyết mọi vấn đề phạm vi.

### Bài 4

Một nhóm điều kiện tìm cha cần cùng khớp một cha. Hai khối khác nhau không được ghép tùy ý thành một đối tượng.

Ở adapter một cổng, dùng bộ thuộc tính nhận diện cùng khối và giữ điều kiện nhánh bài. Thiết bị nhiều cổng cần định danh endpoint đúng cơ chế; không gom mọi cổng vào cùng một alias.

### Bài 5

Reload chứng minh yêu cầu nạp lại đã thành công theo công cụ, chưa chứng minh có sự kiện add mới hoặc rule đã khớp.

Thực hiện vòng rút/cắm adapter học tập đã cho phép và theo dõi. Không cần restart hoặc phát lại sự kiện toàn máy để chữa một bước kiểm chứng còn thiếu.

### Bài 6

Action cũng là một điều kiện. Đúng thiết bị nhưng sai action thì rule không áp dụng.

Không bỏ điều kiện một cách máy móc. Xác định sự kiện cần xử lý theo vòng đời mong muốn; bài dùng hotplug thật để có sự kiện add cho endpoint.

### Bài 7

Không mâu thuẫn. Chuỗi serial sai vẫn có thể là một giá trị cú pháp hợp lệ.

Công cụ không biết người học muốn chọn chiếc nào. Cần đối chiếu phiếu định danh, đầu ra thuộc tính và trường hợp âm trước khi cài, rồi kiểm chứng runtime.

### Bài 8

Có thể phần đặt tên đã đạt còn quyền truy cập chưa đáp ứng nhu cầu. Symlink không tự cấp quyền mở đích.

Cấp quyền cho mọi người có thể mở rộng truy cập quá phạm vi. Cần thiết kế chính sách cho đúng tài khoản/nhóm/phiên và chức năng, tách khỏi mục tiêu đặt tên.

### Bài 9

Không bắt buộc có rule riêng. Nếu tên có sẵn đáp ứng nhu cầu, dùng nó giúp giảm cấu hình phải duy trì.

Alias vai trò hữu ích khi cần tên ngắn theo công việc. Khi thêm, phải quản lý chủ sở hữu, thiết bị nào được mang vai trò, cách thay thiết bị và tránh trùng tên.

### Bài 10

Đó là lỗi phạm vi: hai endpoint hợp lệ cùng khớp và cùng chiếm tên. Cần thêm dữ liệu interface/cổng hoặc dùng tên sẵn có đã phân biệt.

Link priority không biến một lựa chọn thiếu định danh thành thiết kế đúng. Bài đơn giản dừng ở điều kiện một endpoint, không chọn ngẫu nhiên giữa hai cổng.

### Bài 11

Chưa đủ để kết luận từ trạng thái đang có của sự kiện cũ. Cần vòng đời mới trên adapter học tập và kiểm tra alias có được tạo lại không, đồng thời loại trừ rule khác.

Xóa tay chỉ làm mất link tại một thời điểm; sự kiện sau có thể tạo lại. Nó không kiểm chứng việc vô hiệu file rule.

### Bài 12

Serial là dữ liệu nhận diện do thiết bị báo, chưa phải bằng chứng danh tính mật mã.

Rule không có phép chứng thực. Không dùng một alias như vậy làm căn cứ duy nhất để cấp quyền rộng hoặc chạy công việc quan trọng với thiết bị không tin cậy.

### Bài 13

Phiên bản thiếu verify không chứng minh nội dung rule sai. Vẫn có thể quan sát, soạn, đọc logic và kiểm tra thiết bị trên môi trường học tập đáp ứng điều kiện.

Nếu chưa phù hợp để áp dụng, ghi `DU_THAO_ONLY` với giới hạn, không nâng cấp cả nền tảng chỉ để có một tiện ích kiểm tra.

### Bài 14

Chưa kiểm tra việc ứng dụng dùng đúng adapter, thậm chí chưa có đầy đủ bằng chứng link runtime sau một sự kiện thật.

Cần kiểm tra link, đích, định danh, ca không khớp và chức năng ứng dụng nếu nằm trong mục tiêu. Test dùng tập rule/môi trường thực và có thể đi qua các bước xử lý khác; không phải bộ kiểm tra chỉ đọc riêng file mới.

## 18. Phiếu báo cáo

~~~text
Môi trường:
- Máy vật lý/VM:
- Ubuntu/kernel/udevadm:
- Thiết bị đã được trình bày cho đúng hệ điều hành:
- Thiết bị có thể rút/cắm trong phạm vi học:

Định danh:
- Node trước:
- Subsystem:
- Syspath:
- Vendor/product:
- Serial:
- Khối cha chứa bộ ATTRS:
- Số endpoint tty:
- Kiểm tra trùng định danh:
- Tên by-id/by-path sẵn có:

Rule:
- Mục tiêu theo thiết bị hay theo vị trí:
- Alias:
- Nội dung rule:
- File dự thảo:
- Kiểm tra cú pháp/logic và giới hạn:
- File quản trị đã cài hoặc chưa:
- Xác minh nội dung sau cài:

Áp dụng:
- Kết quả reload:
- Sự kiện thật đã quan sát:
- Node sau:
- Alias/đích:
- Thuộc tính đích khớp:
- Ca âm đã thử:
- Ca chưa thử:
- Quyền/chức năng ứng dụng đã kiểm tra tới đâu:

Kết thúc:
- Giữ rule hay hoàn tác:
- Kết quả sau vòng hotplug mới:
- DU_THAO_ONLY / AP_DUNG_DA_KIEM_CHUNG / DA_HOAN_TAC / CHUA_XAC_NHAN:
- Việc còn thiếu:
~~~

Không ghi “ổn định” mà thiếu phạm vi thử. Một kết luận chính xác có thể là:

> Rule thêm alias cho adapter một cổng có bộ định danh đã ghi. Sau cắm lại, alias trỏ tới đúng endpoint và vẫn có cùng serial; ca adapter khác cùng model chưa có phần cứng để thử. Rule không đổi quyền và chưa kiểm tra truyền nhận serial.

Hoặc:

> Đã hoàn thành khảo sát nhưng serial của hai adapter bị trùng. Chưa cài rule; cần thiết kế vai trò theo vị trí hoặc bổ sung định danh phù hợp. Không có thay đổi cần hoàn tác.

## 19. Tự kiểm tra cuối bài

- Tôi biết vì sao không cố định số tty và không đổi tên node serial bằng NAME.
- Tôi đã xem các tên by-id/by-path sẵn có trước khi thêm rule.
- Tôi xác định rõ vai trò đi theo thiết bị hay cổng kết nối.
- Tôi lấy bộ ATTRS từ cùng cha và kiểm tra số endpoint phù hợp.
- Tôi dùng so sánh cho điều kiện và thêm danh sách cho symlink.
- Tôi không ghi đè file rule có sẵn hoặc chiếm tên node kernel.
- Tôi phân biệt verify, test, reload và sự kiện thật.
- Tôi kiểm tra đích và định danh, không chỉ sự tồn tại của tên alias.
- Tôi không mở rộng quyền hoặc thêm RUN để chữa mục tiêu đặt tên.
- Tôi ghi đầy đủ trạng thái cuối sau áp dụng hoặc hoàn tác.

Một rule tốt cho bài này không cần dài. Điều quyết định là điều kiện đủ hẹp, định danh có ý nghĩa trong phạm vi sử dụng và có bằng chứng tên bổ sung luôn chọn đúng đối tượng đã dự kiến.
