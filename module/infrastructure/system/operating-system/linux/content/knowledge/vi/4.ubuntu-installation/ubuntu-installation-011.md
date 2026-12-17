# Kiểm tra hệ thống sau cài đặt và áp dụng cập nhật ban đầu

Đăng nhập được sau khi cài Ubuntu là dấu mốc đầu tiên, chưa phải bằng chứng toàn bộ môi trường đã sẵn sàng. Bạn cần xác nhận đúng hệ điều hành, quyền quản trị, lưu trữ, mạng và thời gian; sau đó áp dụng cập nhật từ những nguồn đã chọn và kiểm tra lại khả năng khởi động cùng các chức năng cần dùng.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Cài đặt Ubuntu**, tạo trạng thái nền có thể kiểm chứng trước khi học sâu APT, Snap, kernel, Netplan và nâng cấp LTS.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Thực hiện một vòng kiểm tra có mục tiêu sau cài đặt.
- Phân biệt làm mới chỉ mục, nâng cấp gói và nâng cấp bản phát hành.
- Đọc kế hoạch cập nhật trước khi xác nhận.
- Nhận diện gói giữ lại, khóa quản lý gói và lỗi tải chỉ mục mà không sửa theo cảm tính.
- Kiểm tra Snap nếu môi trường có sử dụng.
- Xác nhận kết quả sau khởi động lại và ghi rõ những vấn đề còn tồn tại.

Giả định bạn đang dùng một máy Ubuntu lab đã cài lên đĩa, có tài khoản sudo và có đường mở console. Các lệnh kiểm tra chủ yếu chỉ đọc; các bước cập nhật và reboot là thao tác thay đổi hệ thống, cần thực hiện vào thời điểm phù hợp với công việc đang chạy.

Nếu môi trường là WSL hoặc container, phải ghi rõ và dùng quy trình vòng đời tương ứng. Đừng lấy một lần dừng WSL hoặc tạo lại container làm bằng chứng cho chuỗi boot của một máy Ubuntu độc lập.

## 2. Định nghĩa “sẵn sàng” theo chức năng cần dùng

Một máy học quản trị cần đáp ứng ít nhất:

| Nhóm | Kết quả cần xác nhận |
|---|---|
| Nhận diện | Đúng Ubuntu, dòng phát hành và kiến trúc đã chọn |
| Truy cập | Tài khoản đăng nhập và sudo hoạt động theo kế hoạch |
| Khởi động | Chạy từ đĩa đã cài và có thể khởi động lại |
| Lưu trữ | Mount point đúng, đủ dung lượng và inode cho công việc |
| Mạng | Có đường kết nối cần thiết và phân giải được tên liên quan |
| Thời gian | Múi giờ đúng quy ước, trạng thái đồng hồ được kiểm tra |
| Gói phần mềm | Nguồn hợp lệ, cập nhật hoàn tất hoặc vấn đề còn lại được giải thích |
| Chức năng | Những thiết bị và dịch vụ cần cho bài học hoạt động |

Không yêu cầu mọi máy có cùng số dịch vụ, cùng RAM hoặc cùng lượng cập nhật. Mục tiêu là kết quả đúng với kế hoạch của máy, không phải làm đầu ra giống một ảnh chụp của người khác.

## 3. Xác nhận hệ thống đang chạy từ đĩa đã cài

Tháo ISO khỏi ổ quang ảo hoặc tháo USB khi hệ thống đã được cài và tắt đúng cách, rồi khởi động từ đĩa. Nếu vẫn đang ở môi trường live, những cập nhật của phiên đó không chứng minh hệ thống cài trên đĩa đã được cập nhật.

Trong Ubuntu đã cài:

```bash
cat /etc/os-release
uname -r
uname -m
dpkg --print-architecture
hostnamectl --static
whoami
id
```

Đọc riêng từng lớp: bản phân phối, nhân đang chạy, tên kiến trúc, kiến trúc gói, tên máy và người dùng. Nhân đang chạy chưa chắc là nhân mới nhất đã được cài nếu có một lần cập nhật đang chờ reboot.

Xác nhận quyền quản trị:

```bash
sudo -v
sudo -l
```

Đây là kiểm tra quyền theo chính sách thực tế. Không bật đăng nhập root hoặc cấp sudo không mật khẩu chỉ để làm bước này thuận tiện hơn.

Nếu prompt có tên máy cũ, đối chiếu bằng lệnh truy vấn và mở phiên shell mới. Nếu đăng nhập hoặc sudo chưa đúng, giải quyết đường quản trị trước khi bắt đầu thay đổi tập gói.

## 4. Kiểm tra lưu trữ và bộ nhớ trước khi tải cập nhật

```bash
lsblk -f
findmnt --target /
df -h
df -i
free -h
swapon --show
```

Những câu hỏi cần trả lời:

- Root đang nằm trên thiết bị hoặc logical volume nào?
- Home và boot có tách riêng như kế hoạch không?
- Hệ thống tệp cần ghi có đủ chỗ và inode không?
- RAM có phù hợp tài nguyên được cấp cho máy không?
- Swap có được cấu hình và hoạt động theo kế hoạch không?

`df -h` mô tả dung lượng hệ thống tệp đã gắn; nó không phải bảng tổng hợp toàn bộ dung lượng đĩa. `df -i` kiểm tra inode trên những hệ thống tệp có mô hình inode tương ứng. Thiếu inode có thể gây lỗi tạo tệp dù còn dung lượng tính theo byte.

Nếu dùng `/boot` hoặc ESP riêng, quan sát chúng trong kết quả. Cập nhật nhân có thể cần tạo initramfs và các tệp boot mới; một vùng boot đầy sẽ ảnh hưởng công việc dù home còn trống.

Với đĩa ảo cấp phát động, cũng kiểm tra dung lượng thật trên host bằng công cụ của host. Guest thấy còn dung lượng trong đĩa ảo không bảo đảm host còn đủ nơi lưu dữ liệu mới.

Đừng bắt đầu bằng việc xóa thủ công tệp trong `/boot`, cơ sở dữ liệu dpkg hoặc thư mục hệ thống. Nếu thiếu không gian, cần xác định nguyên nhân và phương án xử lý theo đúng thành phần.

## 5. Kiểm tra mạng, DNS và thời gian

### 5.1. Quan sát cấu hình mạng đang có

```bash
ip -brief address
ip route
```

Kiểm tra giao diện dự kiến có hoạt động, địa chỉ có hợp lý và có tuyến phục vụ kết nối cần thiết. Với IPv6 hoặc nhiều tuyến, cần đọc theo thiết kế tương ứng; một dòng IPv4 không mô tả toàn bộ mạng.

Xác định hostname kho APT mà máy thật sự sử dụng, rồi kiểm tra phân giải tên. Ví dụ sau chỉ phù hợp nếu bạn đang cần truy cập tên đó:

```bash
getent hosts archive.ubuntu.com
```

Kết quả phân giải không chứng minh mọi kết nối HTTP hoặc HTTPS tới kho đều thành công. Ngược lại, ping bị chặn không đủ để kết luận máy không tải được gói. Cần kiểm tra chức năng đích bằng kết quả của công cụ cập nhật.

Nếu hệ thống sử dụng systemd-resolved và có `resolvectl`, có thể đọc trạng thái DNS:

```bash
resolvectl status
```

Không sửa Netplan hoặc DNS chỉ vì một lệnh chưa cho kết quả mong muốn. Trước hết phân biệt lỗi địa chỉ, tuyến, phân giải tên, proxy và khả năng kết nối tới dịch vụ đích.

### 5.2. Kiểm tra đồng hồ

```bash
timedatectl status
date -u '+%Y-%m-%d %H:%M:%S UTC'
```

Múi giờ và đồng bộ là hai vấn đề khác nhau. Đồng hồ lệch lớn có thể ảnh hưởng kiểm tra chứng chỉ hoặc thời hạn dữ liệu gói. Đổi múi giờ không sửa được một đồng hồ sai thời điểm.

Trong máy ảo, ghi nhận cả điều kiện đồng hồ của host và cách guest đồng bộ nếu cần chẩn đoán sâu. Không bật nhiều dịch vụ đồng bộ thời gian cùng lúc để thử một cách ngẫu nhiên.

## 6. Xác định nguồn phần mềm trước khi cập nhật

APT lấy thông tin từ những nguồn được cấu hình. Trên Ubuntu mới dùng định dạng deb822, nguồn Ubuntu thường xuất hiện trong tệp `.sources`; những môi trường khác có thể còn dùng `sources.list` và các tệp `.list`. Không mặc định mọi bản Ubuntu tổ chức nguồn giống một hướng dẫn cũ. [Quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

Điều cần xác nhận là nguồn thuộc đúng bản phát hành, không có kho lạ được thêm trong quá trình cài và các cơ chế xác minh đang hoạt động. Bài không yêu cầu thêm PPA hoặc kho bên thứ ba chỉ để có nhiều cập nhật hơn.

Có thể đọc tổng quan chính sách nguồn đã biết bằng:

```bash
apt-cache policy
```

Kết quả dựa vào dữ liệu APT hiện có. Sau bước làm mới chỉ mục thành công, đối chiếu lại nếu cần. Khi chia sẻ đầu ra từ máy tổ chức, chỉ giữ thông tin kỹ thuật cần thiết, tránh công khai địa chỉ kho nội bộ không liên quan.

Nếu gặp lỗi chữ ký hoặc thông tin phát hành không khớp, cần tìm nguyên nhân: sai nguồn, sai thời gian, thay đổi kho hay dữ liệu tải lỗi. Không bỏ kiểm tra chữ ký để biến bước cập nhật thành “thành công”.

## 7. Áp dụng cập nhật APT theo từng bước

### 7.1. Làm mới chỉ mục

```bash
sudo apt update
```

Lệnh này tải thông tin về các gói từ nguồn đã cấu hình, không tự cài mọi phiên bản mới. Sau khi chạy, đọc kết quả của từng nguồn cùng các cảnh báo cuối, không chỉ nhìn việc đã trở lại dấu nhắc.

Nếu một số nguồn tải thất bại, APT có thể còn dữ liệu cũ cho chúng. Khi đó, chưa nên dùng số lượng cập nhật được báo như một ảnh chụp đầy đủ hiện tại. Ghi nguồn nào lỗi và sửa đúng vấn đề trước khi tuyên bố đã cập nhật hệ thống.

### 7.2. Đọc các gói có phiên bản mới

```bash
apt list --upgradable
```

Danh sách dựa vào chỉ mục hiện có và chính sách chọn phiên bản. Có thể khảo sát một gói cụ thể bằng:

```bash
apt-cache policy TEN_GOI
```

Thay `TEN_GOI` bằng tên đã thấy. Đọc phiên bản đã cài, phiên bản ứng viên và nguồn; không nhập nguyên tên giữ chỗ rồi lấy thông báo lỗi làm vấn đề của kho.

### 7.3. Đọc kế hoạch nâng cấp trước khi chấp nhận

```bash
sudo apt upgrade
```

Đọc tóm tắt: gói sẽ nâng cấp, gói mới, phần bị giữ lại, dung lượng tải và dung lượng thay đổi. Chỉ chấp nhận khi kế hoạch phù hợp công việc và bạn đã sẵn sàng cho việc dịch vụ hoặc chương trình có thể được khởi động lại.

`apt upgrade` có thể cài các phụ thuộc mới cần thiết nhưng không tự gỡ các gói hiện có để thỏa nâng cấp. `full-upgrade` có thể gỡ gói theo bộ giải phụ thuộc; đó không phải lựa chọn cần chạy mù quáng chỉ để danh sách còn lại bằng không. [Trang hướng dẫn apt](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

Bài dùng lệnh tương tác không có cờ tự đồng ý để bạn quan sát đề xuất. Không ngắt nguồn hoặc đóng công cụ khi quá trình đang cấu hình gói chỉ vì vài phút chưa có nhiều thay đổi trên màn hình.

### 7.4. Các câu hỏi về cấu hình và dịch vụ

Nếu có câu hỏi xử lý tệp cấu hình đã thay đổi, đọc sự khác biệt và bối cảnh của máy. Không chọn cùng một câu trả lời cho mọi tệp. Một cấu hình mới có thể cần thiết, trong khi việc bỏ cấu hình mạng hoặc truy cập từ xa của máy cũng có thể gây gián đoạn.

Cập nhật thư viện hoặc dịch vụ có thể yêu cầu khởi động lại tiến trình đang sử dụng thành phần cũ. Cách xử lý có thể khác theo phiên bản Ubuntu và công cụ hỗ trợ. Đừng suy rằng cập nhật không ảnh hưởng dịch vụ chỉ vì chưa có yêu cầu reboot toàn máy. [Cập nhật tự động và khởi động lại dịch vụ trên Ubuntu](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

## 8. Gói giữ lại không phải một loại lỗi duy nhất

Có thể có nhiều nguyên nhân:

- Cập nhật được phân phối theo giai đoạn.
- Gói được đặt hold có chủ đích.
- Nâng cấp cần thay đổi phụ thuộc mà thao tác hiện tại không thực hiện.
- Phiên bản ứng viên bị ảnh hưởng bởi nguồn hoặc chính sách chọn phiên bản.
- Trạng thái gói đang có vấn đề khác cần chẩn đoán.

Ubuntu có cơ chế phased updates cho một số cập nhật: phiên bản được đưa tới các nhóm máy theo giai đoạn. Do đó, cùng dòng Ubuntu chưa chắc nhận đề xuất giống nhau ở cùng thời điểm. Không tự vô hiệu hóa cơ chế chỉ để máy giống một kết quả mẫu. [Phased updates trong Ubuntu](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).

Đọc các hold hiện có:

```bash
apt-mark showhold
```

Nếu có tên gói, xác định ai đặt và vì lý do gì trước khi thay đổi. Danh sách rỗng cũng không chứng minh mọi gói giữ lại đều là phased updates; vẫn cần đọc metadata và thông báo liên quan.

Nếu cần xem trước một phương án đầy đủ hơn để đánh giá phụ thuộc, có thể mô phỏng:

```bash
sudo apt -s full-upgrade
```

Đây là mô phỏng, không cài hoặc gỡ gói. Đọc những thay đổi mà bộ giải đề xuất, nhất là các gói có vai trò quản trị, mạng hoặc desktop. Không chuyển ngay sang thao tác thật nếu chưa hiểu kết quả.

Kết quả hoàn thành có thể là “đã áp dụng các cập nhật phù hợp; còn gói này đang được giữ vì lý do đã kiểm chứng”. Việc ghi rõ tình trạng có ích hơn tuyên bố “mọi thứ mới nhất” khi chưa đủ bằng chứng.

## 9. Nếu APT đang bị khóa hoặc giao dịch bị gián đoạn

Ngay sau cài, công cụ cập nhật tự động có thể đang làm việc. Nếu APT báo cơ sở dữ liệu bị khóa, trước hết đọc tiến trình hoặc dịch vụ liên quan. Trên môi trường có các đơn vị tương ứng:

```bash
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
systemctl list-timers --all 'apt-daily*' --no-pager
```

Một dịch vụ không hoạt động ở thời điểm kiểm tra có thể chỉ là tác vụ đã hoàn tất; trạng thái và nhật ký mới giúp biết điều gì đã xảy ra. Không xóa tệp lock để ép hai trình quản lý gói cùng ghi cơ sở dữ liệu.

Nếu một giao dịch bị ngắt, thu thập thông báo, kiểm tra dung lượng và trạng thái gói trước khi sửa. Có thể khảo sát:

```bash
dpkg --audit
```

Lệnh kiểm tra những vấn đề nhất quán hoặc trạng thái chưa hoàn tất mà dpkg biết. Không có đầu ra là một dấu hiệu phù hợp, không phải phép kiểm định mọi tệp và ứng dụng trên hệ thống. [Trang hướng dẫn dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

Bài không đưa một chuỗi “sửa mọi lỗi APT” để chạy tự động. Một lỗi hết chỗ, lỗi mạng và một gói cấu hình thất bại cần những nhánh xử lý khác nhau. Ghi chính xác gói và thông báo giúp bước chẩn đoán tiếp theo có cơ sở.

## 10. Kiểm tra cập nhật Snap nếu môi trường có sử dụng

APT và Snap có cơ chế cập nhật riêng. Nếu `snap` và snapd đã có trong hệ thống đang dùng, khảo sát:

```bash
snap version
snap list
snap refresh --list
```

Danh sách cho biết những snap hiện có và bản cập nhật được công cụ tìm thấy theo điều kiện hiện tại. Nếu cần áp dụng các bản phù hợp trong thời điểm bảo trì:

```bash
sudo snap refresh
```

Sau đó kiểm tra:

```bash
snap changes
```

Đọc trạng thái các thay đổi; một giao dịch lỗi cần được xem chi tiết thay vì chỉ chạy lại liên tục. Snap cũng có lịch cập nhật tự động, nên kết quả có thể cho biết không còn gì cần làm. [Quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Nếu môi trường không cài hoặc không dùng Snap, ghi “không áp dụng” thay vì cài thêm chỉ để hoàn thành một dòng kiểm tra. Trong WSL hoặc container, cần đáp ứng điều kiện hỗ trợ của môi trường trước khi diễn giải lỗi snapd.

Cập nhật Snap không chuyển Ubuntu sang LTS mới; cập nhật APT cũng không tự thay thế công việc kiểm tra Snap. Hồ sơ sau cài nên nêu các cơ chế phần mềm thực sự được sử dụng trên máy.

## 11. Xác định và thực hiện khởi động lại khi cần

Một số gói dùng cơ chế báo yêu cầu reboot của Ubuntu. Có thể đọc:

```bash
if [ -e /run/reboot-required ]; then
    cat /run/reboot-required
    if [ -r /run/reboot-required.pkgs ]; then
        cat /run/reboot-required.pkgs
    fi
else
    printf '%s\n' 'Không có cờ reboot-required tại thời điểm kiểm tra'
fi
```

Không có cờ không phải bảo đảm mọi tiến trình đều đang dùng mọi thành phần mới; vẫn đọc kết quả công cụ cập nhật và yêu cầu dịch vụ. Với nhân, gói vừa được cài và nhân đang chạy là hai trạng thái khác nhau.

Trước reboot, lưu công việc, xác nhận không còn giao dịch gói đang thực hiện và có đường vào console nếu máy không trở lại mạng. Với hệ thống đã phục vụ người khác, cần một thời điểm bảo trì phù hợp; bài lab mới vẫn cần tránh ngắt một tác vụ quan trọng ngoài dự kiến.

Khi đã sẵn sàng:

```bash
sudo reboot
```

Đăng nhập lại và đọc:

```bash
uname -r
hostnamectl --static
findmnt --target /
ip -brief address
systemctl --failed --no-pager
```

Nếu có nhân mới được cài nhưng máy vẫn chạy nhân trước đó, kiểm tra lựa chọn boot và tình trạng thực tế trước khi kết luận. Không xóa nhân cũ ngay sau lần boot đầu; nó có thể là lựa chọn hữu ích khi chẩn đoán, và việc dọn nhân phải đi qua quy trình quản lý gói phù hợp.

## 12. Kiểm tra chức năng và nhật ký sau cập nhật

### 12.1. Dịch vụ và cổng mạng

```bash
systemctl --failed --no-pager
ss -lnt
```

Các đơn vị failed cần được giải thích theo vai trò và ảnh hưởng; không nên đơn giản reset trạng thái để danh sách trống. Những socket TCP đang lắng nghe là dữ kiện về tiến trình mạng hiện tại, chưa chứng minh máy khác truy cập được.

Nếu đã chọn cài SSH, kiểm tra dịch vụ và thử đăng nhập theo thiết kế mạng. Nếu không cài SSH, việc không có dịch vụ SSH là trạng thái có thể đúng với kế hoạch. Không mở thêm cổng hoặc tắt tường lửa chỉ để làm danh sách khác đi.

### 12.2. Nhật ký của lần khởi động hiện tại

```bash
journalctl -b -p err --no-pager
```

Nếu quyền người dùng không đủ để xem các bản ghi hệ thống cần thiết, dùng quyền quản trị theo chính sách. Lọc mức lỗi là cách bắt đầu, không phải báo cáo đầy đủ mọi nguyên nhân: thông tin ngữ cảnh có thể nằm ở các mức khác hoặc trong nhật ký ứng dụng.

Nếu thấy lỗi, ghi thành phần, thời điểm và tác động quan sát được. Một thông báo không ảnh hưởng mục tiêu lab vẫn cần được phân loại, nhưng không có nghĩa mọi cài đặt phải bị làm lại.

### 12.3. Thiết bị trên Desktop

Với máy trạm, thử các chức năng cần thiết: mạng, âm thanh, độ phân giải, màn hình ngoài hoặc ngủ và đánh thức nếu công việc phụ thuộc chúng. Cài một ứng dụng mở được chưa xác nhận mọi driver và chế độ phần cứng.

Nếu cần driver bổ sung, dùng hướng dẫn của đúng bản Ubuntu và thiết bị. Bài cập nhật ban đầu không yêu cầu cài hàng loạt driver hoặc phần mềm từ nguồn không được kiểm chứng.

## 13. Ghi trạng thái nền sau cài

Một hồ sơ ngắn giúp đối chiếu khi các bài sau thay đổi hệ thống:

| Nội dung | Bằng chứng |
|---|---|
| Ngày kiểm tra và loại môi trường | Máy vật lý, máy ảo, WSL hoặc môi trường khác |
| Ubuntu và kiến trúc | Kết quả nhận diện |
| Nhân trước và sau cập nhật / reboot | Ghi rõ nếu không thay đổi |
| Tài khoản quản trị | Đã xác nhận quyền; không lưu mật khẩu |
| Lưu trữ và swap | Dung lượng đủ theo kế hoạch, mount point phù hợp |
| Mạng và thời gian | Kết quả kiểm tra liên quan mục tiêu |
| APT | Nguồn đã làm mới, giao dịch và những gói còn lại |
| Snap | Kết quả hoặc không áp dụng |
| Khởi động lại | Thành công, chưa cần hoặc chưa thực hiện và lý do |
| Vấn đề còn lại | Thành phần, ảnh hưởng, bằng chứng và bước tiếp theo |

Nếu tạo snapshot máy ảo làm mốc học tập, nên chọn trạng thái đã xác minh và không có giao dịch đang ghi dở. Snapshot không thay thế bản sao lưu độc lập và không tự xác nhận tính nhất quán của mọi ứng dụng.

Không ghi “PASS” cho những phần chưa làm. Ví dụ, máy đang hoạt động nhưng chưa được reboot sau cập nhật nhân nên được ghi đúng là “đã cài cập nhật, chờ xác nhận sau reboot”.

## 14. Tình huống tự kiểm tra

### Đề bài

Một học viên báo đã hoàn tất cập nhật vì `apt update` chạy xong. Sau đó có các dữ kiện:

- Một nguồn báo lỗi phân giải tên và sử dụng thông tin cũ.
- Một số gói vẫn có bản nâng cấp.
- Một gói được giữ lại, chưa xác minh lý do.
- Có cờ reboot-required.
- Hệ thống vẫn đăng nhập được ở thời điểm báo cáo.

Hãy nêu kết luận có thể đưa ra và những việc còn thiếu. Không giả định mọi dữ kiện cùng có một nguyên nhân.

### Tự đối chiếu

Chưa đủ cơ sở nói hệ thống đã hoàn tất cập nhật. `apt update` làm mới chỉ mục, không tự cài các bản mới; nguồn lỗi còn làm dữ liệu chưa đầy đủ. Cần giải quyết nguyên nhân phân giải tên, làm mới nguồn thành công, đọc và áp dụng kế hoạch gói phù hợp, rồi phân loại gói giữ lại.

Cờ reboot-required cần được xử lý theo kế hoạch và kiểm tra sau khi máy trở lại. Đăng nhập được trước reboot chỉ chứng minh một phần hoạt động hiện tại; nó chưa xác nhận chuỗi boot bằng các thành phần mới hoặc những chức năng cần sau cập nhật.

Hoàn thành bài nghĩa là bạn có một trạng thái sau cài đã kiểm tra, một vòng cập nhật có kết quả rõ ràng và danh sách vấn đề còn lại được giải thích. Từ mốc đó, các thay đổi ở những bài quản lý gói, mạng và nhân sẽ dễ theo dõi và chẩn đoán hơn.