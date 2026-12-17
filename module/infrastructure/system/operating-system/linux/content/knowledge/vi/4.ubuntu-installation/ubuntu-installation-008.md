# Cấu hình hostname, tài khoản quản trị, múi giờ và bàn phím

Sau khi cài Ubuntu, một số thiết lập nhỏ ảnh hưởng trực tiếp đến mọi thao tác tiếp theo. Hostname giúp nhận diện đúng máy; tài khoản quản trị quyết định ai được thay đổi hệ thống; múi giờ giúp đọc thời gian nhất quán; bố trí bàn phím quyết định những ký tự thực sự được nhập. Cần kiểm tra từng thiết lập bằng kết quả cụ thể thay vì chỉ dựa vào việc đã đi qua một màn hình trong bộ cài.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Cài đặt Ubuntu**, hoàn thiện các thiết lập nền trước khi dùng APT, Snap, cấu hình Netplan, quản lý nhân và nâng cấp LTS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Đặt và kiểm tra hostname mà không nhầm với DNS hoặc địa chỉ IP.
- Dùng tài khoản cá nhân có quyền sudo và xác nhận quyền thực tế.
- Đặt múi giờ theo tên vùng và phân biệt với đồng bộ đồng hồ.
- Chọn bố trí bàn phím phù hợp cho console hoặc desktop.
- Phân biệt ngôn ngữ giao diện, locale, keyboard layout và bộ gõ.
- Ghi nhận cấu hình có thể kiểm tra lại sau khi đăng nhập hoặc khởi động lại.

Các ví dụ giả định một máy Ubuntu Desktop hoặc Server đã cài, khởi động với systemd và có console để phục hồi thao tác. Nếu bạn đang trong WSL, container hoặc một ảnh cloud được quản lý tự động, cần đối chiếu cách môi trường đó cung cấp và duy trì cấu hình.

## 2. Chuẩn bị bảng thiết lập trước khi đổi

Ví dụ dưới đây là một **cấu hình lab minh họa**, không phải những giá trị bắt buộc cho mọi máy:

| Thành phần | Giá trị minh họa | Cách chọn thực tế |
|---|---|---|
| Hostname | `ubuntu-lab-01` | Dễ nhận diện và phân biệt với các máy khác |
| Tài khoản quản trị | `labadmin` | Tài khoản cá nhân hoặc tài khoản lab được quản lý rõ |
| Múi giờ | `Asia/Ho_Chi_Minh` | Theo yêu cầu hiển thị của lab; máy chủ có thể có quy ước UTC riêng |
| Bố trí bàn phím | English (US) trên bàn phím tương ứng | Theo bàn phím và thói quen nhập thực tế |
| Ngôn ngữ giao diện | Theo nhu cầu người dùng | Độc lập với layout |

Trước khi thay đổi, đọc trạng thái:

```bash
hostnamectl status
whoami
id
timedatectl status
localectl status
```

Các lệnh thuộc các lớp khác nhau. `localectl` mô tả thiết lập locale và bàn phím ở phạm vi hệ thống mà công cụ biết; nó không bảo đảm phản ánh mọi input source riêng của một phiên desktop. Một thông tin “không có” cần được đọc trong đúng ngữ cảnh, không tự xem là lỗi cài đặt.

Nếu thực hành từ xa, xác nhận bạn đang trên đúng máy. Tên hiện trong prompt có thể là dữ liệu đã được shell tạo trước đó; dùng truy vấn hệ thống để kiểm chứng trước thao tác quản trị.

## 3. Hostname: tên của máy, không phải địa chỉ mạng

Hostname giúp nhận diện máy trong nhiều ngữ cảnh như prompt, nhật ký, công cụ giám sát và cấu hình dịch vụ. Tên cần dễ quản lý và không gây nhầm giữa các máy lab.

Một quy ước đơn giản là dùng chữ thường ASCII, số và dấu gạch ngang, không có khoảng trắng; tránh bắt đầu hoặc kết thúc một nhãn bằng dấu gạch ngang. Ví dụ `ubuntu-lab-01` dễ dùng hơn một tên có dấu và nhiều khoảng trắng.

`hostnamectl` phân biệt tên tĩnh do người quản trị cấu hình, tên transient có thể đến từ môi trường mạng và pretty hostname phục vụ cách hiển thị. Trong bài, bạn chủ động cấu hình tên tĩnh dễ nhận diện. [Trang hướng dẫn hostnamectl](https://man7.org/linux/man-pages/man1/hostnamectl.1.html).

### 3.1. Đặt tên trên máy lab

Sau khi chốt tên, chạy:

```bash
sudo hostnamectl set-hostname ubuntu-lab-01
```

Kiểm tra lại:

```bash
hostnamectl --static
hostname
cat /etc/hostname
```

Không đổi tên nếu máy đã có đúng giá trị theo kế hoạch chỉ để tạo cảm giác đã thực hiện một bước. Ghi nhận trạng thái đúng cũng là kết quả hợp lệ.

Một shell đã mở có thể vẫn hiển thị tên cũ tùy cách cấu hình prompt. Mở phiên mới để đối chiếu; không cần khởi động lại toàn máy chỉ vì một dòng prompt chưa đổi.

### 3.2. Kiểm tra ánh xạ cục bộ khi đổi tên

Đọc:

```bash
cat /etc/hosts
getent hosts ubuntu-lab-01
```

`/etc/hosts` là nguồn ánh xạ tĩnh cục bộ giữa địa chỉ và tên. `getent` đi qua cơ chế tra cứu tên của hệ thống, nên kết quả có thể đến từ các nguồn đã cấu hình, không chỉ tệp hosts. [Trang hướng dẫn hosts](https://man7.org/linux/man-pages/man5/hosts.5.html).

Trên một lab Ubuntu thông thường, nếu tệp hiện có dòng như:

```text
127.0.1.1   ten-cu
```

và dòng đó dùng để ánh xạ hostname của chính máy, cập nhật riêng tên theo kế hoạch bằng trình soạn thảo có quyền, chẳng hạn:

```bash
sudoedit /etc/hosts
```

Ví dụ sau khi điều chỉnh:

```text
127.0.1.1   ubuntu-lab-01
```

Giữ các dòng localhost và những ánh xạ cần thiết khác. Đây là ví dụ cho một bố cục cục bộ thông dụng, không phải chỉ dẫn ghi đè hosts của mọi máy bằng hai dòng mẫu. Nếu môi trường dùng FQDN, DNS nội bộ hoặc công cụ tự sinh cấu hình, phải tôn trọng thiết kế của môi trường đó.

### 3.3. Điều đổi hostname không tự làm

Đổi hostname không tự tạo bản ghi DNS, thay IP, cập nhật chứng chỉ hoặc đổi tên trong tất cả công cụ giám sát. Hai máy có hostname khác nhau vẫn có thể được cấu hình IP xung đột; hai máy trùng tên cũng không nhất thiết có cùng địa chỉ.

Với máy cloud hoặc máy được công cụ cấu hình quản lý, tên có thể được cấp lại theo dữ liệu khởi tạo. Nếu tên đổi trở lại sau reboot, kiểm tra nguồn quản lý trước khi lặp lại lệnh thủ công.

## 4. Tài khoản quản trị: đăng nhập cá nhân và nâng quyền khi cần

Trên Ubuntu thông thường, tài khoản đầu tiên do trình cài tạo được cấp quyền quản trị qua sudo. Root vẫn tồn tại, nhưng việc quản trị không đòi hỏi phải đăng nhập trực tiếp bằng root cho mọi công việc. Cần xác nhận quyền trên chính máy thay vì giả định từ tên tài khoản. [Quản lý người dùng Ubuntu](https://ubuntu.com/server/docs/how-to/security/user-management/).

Các câu hỏi cần phân biệt:

- Bạn đang đăng nhập bằng ai?
- Tài khoản thuộc những nhóm nào?
- Chính sách sudo thực tế cho phép làm gì?
- Mật khẩu đang nhập là mật khẩu của tài khoản nào theo chính sách hiện tại?

### 4.1. Kiểm tra tài khoản đã tạo trong bộ cài

Trong phiên đăng nhập của người dùng cần kiểm tra:

```bash
whoami
id
sudo -v
sudo -l
```

- `whoami` trả tên người dùng hiện tại.
- `id` trình bày UID, GID và các nhóm của phiên.
- `sudo -v` yêu cầu xác thực hoặc làm mới trạng thái xác thực theo chính sách, không chạy một công việc quản trị khác.
- `sudo -l` trình bày những quyền lệnh mà chính sách sudo cho phép trong ngữ cảnh đó.

Nếu sudo hỏi mật khẩu trong cấu hình Ubuntu thông thường, đó thường là mật khẩu của người dùng đang gọi sudo, không phải một mật khẩu root mà bạn chưa tạo. Chính sách tùy chỉnh có thể khác, nên đọc đúng lời nhắc.

Sau khi dùng sudo, phiên shell thường vẫn là tài khoản của bạn. Nâng quyền cho một lệnh không đồng nghĩa toàn bộ shell đã trở thành root. Có thể dùng `whoami` lại để tự đối chiếu.

### 4.2. Nếu cần tạo thêm tài khoản quản trị cho lab

Chỉ làm phần này khi chưa có tài khoản theo kế hoạch và bạn đang có quyền quản trị hợp lệ. Ví dụ với tên `labadmin`, kiểm tra tồn tại trước:

```bash
getent passwd labadmin
```

Nếu đó là một tài khoản đã có, kiểm tra mục đích và quyền của nó; không cố tạo lại hoặc thay mật khẩu của nó theo một ví dụ. Nếu chưa có và đây là tài khoản bạn được giao tạo:

```bash
sudo adduser labadmin
sudo adduser labadmin sudo
```

Lệnh đầu tạo tài khoản qua quy trình tương tác; lệnh thứ hai thêm tài khoản vào nhóm sudo theo cơ chế Ubuntu thông dụng. Điền mật khẩu qua lời nhắc, không đặt mật khẩu trực tiếp trong dòng lệnh hoặc tài liệu lab.

Đăng nhập một phiên mới bằng tài khoản đó và kiểm tra lại `id`, `sudo -v`, `sudo -l`. Thay đổi nhóm không bắt buộc làm phiên cũ nhận toàn bộ quyền nhóm mới ngay lập tức.

### 4.3. Giữ đường quản trị hoạt động trong lúc xác minh

Nếu đang quản trị qua SSH và tạo tài khoản thay thế, giữ phiên quản trị hiện tại cho đến khi tài khoản mới đăng nhập và dùng quyền đúng như kế hoạch. Không xóa hoặc thu hồi tài khoản đang dùng trước khi có bằng chứng phương án mới hoạt động.

Bài không yêu cầu sửa `/etc/sudoers`, bật đăng nhập root hoặc cấp sudo không mật khẩu. Nếu quyền không đúng, kiểm tra tài khoản, nhóm và chính sách hiện tại thay vì thêm các dòng cấp quyền rộng để làm lỗi biến mất.

### 4.4. Một tài khoản sudo đầy đủ là quyền lớn

Thành viên được chính sách cho phép chạy mọi lệnh qua sudo có thể thay đổi gần như toàn bộ hệ thống. Không xem việc thêm nhóm sudo là một quyền nhỏ tương đương quyền đọc tệp.

Với máy dùng chung, nên có trách nhiệm rõ cho từng tài khoản quản trị và không chia sẻ mật khẩu tùy tiện. Mục tiêu của bài là một đường quản trị được kiểm chứng, không phải tạo càng nhiều tài khoản đặc quyền càng tốt.

## 5. Múi giờ khác với đồng bộ thời gian

Cần phân biệt ba khái niệm:

| Khái niệm | Câu hỏi |
|---|---|
| Đồng hồ hệ thống | Thời điểm mà hệ thống đang ghi nhận là khi nào? |
| Múi giờ | Thời điểm đó được biểu diễn thành giờ địa phương theo vùng nào? |
| Đồng bộ thời gian | Đồng hồ có được điều chỉnh theo nguồn thời gian phù hợp không? |

Đổi múi giờ chủ yếu thay cách biểu diễn giờ địa phương. Nó không phải phương pháp sửa một đồng hồ lệch nhiều phút hoặc nhiều ngày. Ngược lại, đồng bộ đúng không tự chọn múi giờ hiển thị mà nhóm vận hành muốn dùng.

### 5.1. Chọn tên múi giờ từ dữ liệu hệ thống

```bash
timedatectl list-timezones
```

Dùng tên có trong danh sách, thay vì tự ghi một nhãn như “UTC+7” vào một tệp không rõ cơ chế. Với cấu hình lab cần hiển thị theo Việt Nam và có tên tương ứng:

```bash
sudo timedatectl set-timezone Asia/Ho_Chi_Minh
```

Sau đó kiểm tra:

```bash
timedatectl status
date '+%Y-%m-%d %H:%M:%S %Z %z'
date -u '+%Y-%m-%d %H:%M:%S UTC'
```

`timedatectl` hỗ trợ đọc trạng thái, liệt kê và đặt múi giờ. Tên vùng còn mô tả quy tắc thời gian của vùng, hữu ích hơn việc tự cố định một độ lệch trong những nơi có thay đổi theo mùa hoặc lịch sử. [Trang hướng dẫn timedatectl](https://man7.org/linux/man-pages/man1/timedatectl.1.html).

### 5.2. Đọc riêng trạng thái đồng bộ

Trong kết quả, xem các thông tin liên quan đến đồng bộ đồng hồ và dịch vụ NTP nếu công cụ cung cấp. Một dịch vụ đang được bật không phải cùng nghĩa với việc hệ thống đã đồng bộ thành công ở thời điểm quan sát.

Nếu đồng hồ lệch, cần kiểm tra kết nối, dịch vụ đồng bộ và nguồn thời gian. Không cài hoặc bật nhiều dịch vụ đồng bộ song song chỉ vì chưa hiểu một trạng thái. Phần cấu hình đồng bộ chi tiết cần được làm theo công cụ của bản Ubuntu đang dùng.

Với máy chủ, một tổ chức có thể quy định hiển thị UTC để đối chiếu nhật ký giữa nhiều vùng. Khi đó, chọn theo quy ước vận hành thay vì theo vị trí vật lý của người đang mở terminal.

### 5.3. Múi giờ hệ thống không quyết định mọi ứng dụng

Một ứng dụng, cơ sở dữ liệu hoặc phiên người dùng có thể dùng quy tắc thời gian riêng. Biến môi trường `TZ` cũng có thể ảnh hưởng một chương trình. Nếu giờ của ứng dụng khác `date`, kiểm tra cấu hình của lớp đó trước khi đổi múi giờ toàn máy.

Bài không yêu cầu thay chế độ RTC hoặc chỉnh đồng hồ thủ công. Những thao tác đó cần mục đích riêng, đặc biệt khi máy cài song song nhiều hệ điều hành.

## 6. Bàn phím, locale và bộ gõ là những thiết lập khác nhau

| Thiết lập | Vai trò | Ví dụ |
|---|---|---|
| Keyboard layout | Ánh xạ phím sang ký tự hoặc tổ hợp | English (US), English (UK) |
| Locale | Ngôn ngữ và quy ước định dạng cho chương trình | Ngôn ngữ thông báo, ngày tháng, số |
| Input method | Cơ chế nhập văn bản theo một phương thức | Bộ gõ phục vụ tiếng Việt hoặc ngôn ngữ khác |
| Font | Hình dạng và khả năng hiển thị ký tự | Hiển thị đúng Unicode |

Chọn giao diện tiếng Anh không bắt buộc bàn phím phải dùng US. Cài gói ngôn ngữ cũng không tự bảo đảm một bộ gõ đã hoạt động. Một ký tự hiển thị sai có thể liên quan font hoặc mã hóa, không nhất thiết là layout.

Để đọc locale của phiên:

```bash
locale
locale -a
```

Hai lệnh này không đặt lại bàn phím. Hãy giữ câu hỏi cụ thể: bạn đang muốn đổi ngôn ngữ thông báo, định dạng ngày hay vị trí của ký tự `@` trên bàn phím?

## 7. Chọn bàn phím trong bộ cài và trên Desktop

Trong trình cài Ubuntu, chọn model/layout/variant phù hợp nếu màn hình cung cấp. Dùng ô thử để nhập một chuỗi **không bí mật** gồm chữ, số và những ký tự dễ khác giữa layout.

Ví dụ các ký tự cần thử: `@`, `"`, `:`, `;`, `[`, `]`, `{`, `}`, `\`, `|`, `~`. Không gõ mật khẩu thật vào ô văn bản thường để kiểm tra vì nó có thể bị nhìn thấy hoặc ghi lại.

### Trên Ubuntu Desktop

Mở Settings, tìm phần Keyboard và Input Sources hoặc mục tương ứng trong phiên bản đang dùng. Thêm nguồn nhập phù hợp, xem trước bố trí nếu có và kiểm tra cách chuyển giữa các nguồn nhập. Các thiết lập màn hình đăng nhập có thể nằm ở phạm vi khác với thiết lập của một người dùng. [Dùng bố trí bàn phím khác trong Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/keyboard-layouts.html).

Một người dùng có thể có nhiều nguồn nhập. Cần biết nguồn nào đang hoạt động khi nhập lệnh hoặc mật khẩu. Đừng chỉ nhìn chữ in trên phím rồi kết luận phần mềm đang dùng cùng layout.

Nếu học lệnh Linux bằng một layout quen thuộc, giữ một nguồn nhập có thể gõ ổn định các ký tự cú pháp của shell. Các dấu nháy, gạch chéo và ký hiệu đường ống có ý nghĩa đối với lệnh; nhập nhầm chúng có thể làm thay đổi tác dụng của dòng lệnh.

## 8. Cấu hình bàn phím console trên Ubuntu Server

Bàn phím tại console văn bản là một lớp khác với nguồn nhập của ứng dụng terminal ở máy cá nhân. Trên các bản Ubuntu dùng gói keyboard-configuration, có thể khảo sát tệp cấu hình tương ứng:

```bash
cat /etc/default/keyboard
```

Một số field mô tả model, layout, variant và các tùy chọn. Đọc tên field thay vì suy một giá trị như `us` là ngôn ngữ giao diện của cả máy. Cơ chế keyboard-configuration được mô tả trong tài liệu của thành phần. [Tài liệu keyboard-configuration](https://manpages.debian.org/bookworm/keyboard-configuration/keyboard.5.en.html).

Nếu cần cấu hình lại trên một máy lab dùng cơ chế này và gói đã có:

```bash
sudo dpkg-reconfigure keyboard-configuration
```

Chọn đúng bàn phím theo các câu hỏi của công cụ. Sau đó, tại console cục bộ phù hợp, công cụ console-setup có thể áp dụng ánh xạ và font:

```bash
sudo setupcon
```

`setupcon` phục vụ console. Không mặc định nó sẽ đổi bố trí của một cửa sổ terminal đồ họa hoặc bàn phím của máy đang SSH tới server. [Trang hướng dẫn setupcon](https://manpages.debian.org/bookworm/console-setup/setupcon.1.en.html).

### Kiểm tra ở đúng nơi nhập

Nếu đang SSH từ laptop và gõ sai `@`, trước hết kiểm tra layout và bộ gõ ở laptop hoặc ứng dụng terminal đang nhận phím. Thay layout console của server thường không sửa được lớp nhập tại máy khách.

Nếu lỗi xảy ra ở màn hình đăng nhập console, thử ở console. Nếu lỗi xảy ra ở bước mở khóa đĩa trước khi đăng nhập, đó còn là môi trường boot sớm; thay một thiết lập trong phiên desktop không bảo đảm lập tức thay mọi môi trường nhập. Cần kiểm tra hướng dẫn áp dụng của đúng phiên bản và bố cục mã hóa.

Bài không yêu cầu ghi đè tệp cấu hình bằng một mẫu cố định hoặc dựng lại initramfs theo cảm tính. Hãy xác định phạm vi trước khi đổi một thành phần nền tảng.

## 9. Quy trình thực hành có thể kiểm tra lại

Thực hiện trên máy Ubuntu lab mà bạn được phép quản trị. Nếu các giá trị hiện đã phù hợp, giữ chúng và ghi nhận kết quả; không bắt buộc đổi sang tên mẫu.

### Bước 1: Ghi hiện trạng

```bash
hostnamectl --static
whoami
id
timedatectl status
locale
```

Ghi thêm loại môi trường nhập: console, desktop hay SSH. Đây là dữ kiện quan trọng khi đánh giá bàn phím.

### Bước 2: Hoàn thiện hostname

Đặt tên đã chọn, đọc lại giá trị, kiểm tra ánh xạ cục bộ liên quan và mở phiên mới nếu prompt cần cập nhật. Nếu máy được công cụ tự động quản lý, ghi lại nguồn cấu hình thay vì tạo hai cơ chế tranh nhau đặt tên.

### Bước 3: Xác nhận đường quản trị

Đăng nhập bằng tài khoản dự định dùng và kiểm tra sudo. Nếu tạo tài khoản mới, thử trong một phiên mới trước khi kết thúc đường quản trị cũ. Không ghi mật khẩu vào kết quả.

### Bước 4: Chọn và kiểm tra múi giờ

Chọn tên vùng hoặc UTC theo yêu cầu lab. Đối chiếu giờ địa phương và UTC, rồi ghi riêng trạng thái đồng bộ. Nếu chưa đồng bộ, nêu việc cần kiểm tra tiếp thay vì ghi “đã đúng giờ” chỉ vì múi giờ đã đúng.

### Bước 5: Thử bàn phím bằng dữ liệu không bí mật

Trong một ô nhập hoặc trình soạn thảo phù hợp, thử các ký tự cú pháp. Kiểm tra đúng nguồn nhập đang hoạt động. Sau đó kiểm tra riêng môi trường đăng nhập nếu đó là mục tiêu, không dùng mật khẩu thật làm chuỗi thử công khai.

### Bước 6: Xác nhận tính duy trì

Đăng xuất và đăng nhập lại khi cần để áp dụng nhóm hoặc cấu hình phiên. Khi môi trường lab cho phép khởi động lại, kiểm tra các giá trị còn đúng sau reboot. Nếu có công việc khác đang chạy, chọn thời điểm phù hợp thay vì reboot chỉ để hoàn tất một dòng báo cáo.

## 10. Tình huống tự kiểm tra

### Đề bài

Một học viên đã hoàn tất cài Ubuntu Server trong máy ảo. Sau đó học viên ghi nhận:

- Hostname truy vấn bằng lệnh đã mới, nhưng prompt trong một shell cũ vẫn hiển thị tên cũ.
- Tài khoản vừa được thêm vào nhóm sudo, nhưng phiên đăng nhập trước đó chưa có quyền như mong muốn.
- Đã đặt múi giờ đúng nhưng thời điểm hiển thị vẫn lệch vài phút so với nguồn thời gian chuẩn.
- Dấu `@` nhập qua SSH bị sai, trong khi console của máy ảo nhập đúng.

Với mỗi trường hợp, hãy chọn lớp cần kiểm tra tiếp theo và giải thích vì sao không nên lặp lại một thay đổi toàn hệ thống ngay lập tức.

### Tự đối chiếu

- Prompt có thể chưa cập nhật theo cách shell xây dựng nó. Xác nhận hostname bằng lệnh và mở phiên mới trước khi kết luận lệnh đổi tên thất bại.
- Nhóm của phiên cũ có thể chưa được làm mới. Đăng nhập phiên mới bằng tài khoản và đọc chính sách sudo; tên xuất hiện trong một danh sách nhóm chưa thay thế kiểm tra quyền thực tế.
- Múi giờ và đồng bộ là hai vấn đề khác nhau. Kiểm tra trạng thái đồng hồ, dịch vụ và nguồn thời gian thay vì đổi múi giờ lần nữa.
- SSH nhận văn bản từ phía máy khách. Kiểm tra layout, bộ gõ và ứng dụng nhập ở máy khách; console server đúng là bằng chứng cho thấy hai đường nhập có hành vi khác nhau.

## 11. Hồ sơ hoàn thành thiết lập

| Nội dung | Bằng chứng cần lưu |
|---|---|
| Hostname dự kiến và giá trị đọc lại | Kết quả truy vấn, cùng nguồn quản lý nếu có |
| Tài khoản dùng quản trị | Tên tài khoản, không có mật khẩu |
| Quyền thực tế | Kết quả xác nhận sudo phù hợp, không cần chép toàn bộ dữ liệu nội bộ |
| Múi giờ | Tên vùng hoặc UTC đã chọn |
| Đồng bộ thời gian | Trạng thái đã kiểm tra và điều còn cần xử lý |
| Bàn phím console / desktop / máy khách | Phạm vi cùng layout được kiểm tra |
| Locale và bộ gõ nếu liên quan | Ghi riêng với layout |
| Kết quả đăng nhập lại hoặc reboot | Cấu hình có được giữ như dự kiến không? |

Các thiết lập nền đạt mục tiêu khi bạn nhận diện đúng máy, có một tài khoản quản trị hoạt động, hiểu cách hệ thống biểu diễn thời gian và gõ được những ký tự cần dùng trong đúng môi trường nhập. Những bằng chứng này giúp các bài quản lý gói, mạng và kernel tiếp theo bắt đầu trên một hệ thống đã được chuẩn bị rõ ràng.