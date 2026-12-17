# Nâng cấp Ubuntu Desktop và xử lý lựa chọn giữ hoặc thay tệp cấu hình

## 1. Mục tiêu và phạm vi

Nâng cấp một máy trạm Linux chỉ thành công khi người dùng vẫn đăng nhập, kết nối mạng và làm việc được sau khi khởi động lại. Việc hoàn tất tải gói chưa đủ, đặc biệt khi hệ thống có cấu hình đã chỉnh sửa.

Sau bài này, bạn có thể:

- Chuẩn bị một Ubuntu Desktop trước khi nâng cấp bản phát hành.
- Phân biệt cập nhật gói trong bản hiện tại với chuyển sang bản Ubuntu khác.
- Đọc yêu cầu giữ hoặc thay tệp cấu hình và chọn dựa trên khác biệt thực tế.
- Hợp nhất thay đổi cần thiết, kiểm tra kết quả và khôi phục môi trường thực hành.

**Mốc thực hành:** Ubuntu Desktop **24.04 LTS** là hệ thống ban đầu. **26.04 LTS chỉ là đích có điều kiện**: công cụ nâng cấp trên chính máy phải đề nghị đúng đích, các bước kiểm tra phải đạt và release notes không có trở ngại liên quan. Không suy ra khả năng nâng cấp chỉ từ việc đã có ISO của bản đích. Đọc [release notes 26.04 LTS](https://documentation.ubuntu.com/release-notes/26.04/) trước khi quyết định.

> Các lệnh dưới đây là hướng dẫn cho người học, không phải nhật ký lệnh đã được thực thi. Chỉ thực hành thay đổi hệ thống trong VM riêng, không dùng máy đang làm việc hoặc máy chủ thật.

## 2. Chuẩn bị đường lui trước đường tiến

### 2.1. Môi trường thực hành đề xuất

Tạo VM Ubuntu Desktop 24.04 LTS có màn hình console trong trình quản lý máy ảo. Dùng NAT để tải gói, không dùng bridge vào mạng nghiệp vụ, không gắn ổ dữ liệu thật và không dùng tài khoản sản xuất. Tắt thư mục chia sẻ có quyền ghi nếu không cần.

Lập hai lớp bảo vệ:

1. **Bản sao ngoài VM:** sao lưu tài liệu cần giữ và các cấu hình đã tùy biến vào nơi có kiểm soát truy cập. Thử mở một tệp từ bản sao.
2. **Snapshot hoặc bản sao toàn VM:** tắt VM theo quy trình của hypervisor, tạo mốc `desktop-24.04-before-release-upgrade`, rồi bật và kiểm tra lại. Xác nhận snapshot bao phủ các ổ đĩa cần khôi phục; ổ gắn ngoài và dữ liệu qua thư mục chia sẻ có thể không nằm trong snapshot.

Snapshot giúp hoàn tác thí nghiệm, nhưng không thay cho sao lưu độc lập. Việc phục hồi snapshot sẽ làm mất các thay đổi sau mốc đó. Lưu báo cáo hoặc dữ liệu mới ra nơi an toàn trước khi phục hồi.

### 2.2. Phiếu kiểm tra trước nâng cấp

| Hạng mục | Bằng chứng cần có | Khi chưa đạt |
| --- | --- | --- |
| Truy cập phục hồi | Mở được console VM, biết cách restore snapshot | Không bắt đầu |
| Dữ liệu | Đọc được bản sao độc lập | Làm lại bản sao |
| Nguồn điện và kết nối | Máy host ổn định, không tự ngủ, mạng tải gói hoạt động | Đổi lịch thực hành |
| Dung lượng | Còn chỗ ở các filesystem cần dùng và ổ host chứa VM | Bổ sung dung lượng trước |
| Gói phần mềm | Không còn gói cài dở, lỗi phụ thuộc hoặc cập nhật chưa giải quyết | Chẩn đoán trên 24.04 trước |
| Tương thích | Đã đọc vấn đề đã biết cho đồ họa, mã hóa, VPN, ứng dụng quan trọng | Hoãn hoặc thử trên bản sao khác |
| Cấu hình riêng | Có danh sách tệp, mục đích chỉnh sửa và cách kiểm tra | Hoàn thiện danh sách |

Không lấy một con số dung lượng cố định làm bảo đảm. Cần cả dung lượng tải gói, giải nén và chỗ trống trên host nếu đĩa VM tăng động. Dùng ước tính mà trình nâng cấp đưa ra và để khoảng dự phòng.

## 3. Kiểm tra máy và lời mời nâng cấp

### 3.1. Ghi nhận trạng thái ban đầu

Trong terminal **của VM**, các lệnh sau phục vụ kiểm tra:

```bash
lsb_release -ds
uname -r
df -h / /boot
df -i / /boot
dpkg --audit
apt-mark showhold
grep '^Prompt=' /etc/update-manager/release-upgrades
```

Ghi lại bản Ubuntu, nhân đang chạy, dung lượng và các gói bị giữ. Nếu `/boot` không tách riêng, hai đường dẫn có thể thuộc cùng filesystem. `dpkg --audit` không có nội dung là kết quả mong muốn, nhưng vẫn cần kiểm tra lỗi mà công cụ báo. Gói `hold` không nhất thiết sai; phải tìm hiểu lý do giữ thay vì bỏ giữ hàng loạt.

Đối với đường LTS, mở **Software & Updates → Updates → Notify me of a new Ubuntu version**, chọn **For long-term support versions**. Cấu hình tương ứng là `Prompt=lts` trong `/etc/update-manager/release-upgrades`. Xem [hướng dẫn chọn loại bản phát hành](https://ubuntu.com/desktop/docs/en/latest/how-to/switch-between-an-lts-and-interim-release/).

### 3.2. Hoàn tất cập nhật 24.04 trước

Có thể dùng Software Updater để cài các cập nhật của bản hiện tại. Nếu dùng terminal trong VM:

```bash
sudo apt update
sudo apt upgrade
```

Đọc kết quả của từng lệnh trước khi tiếp tục. Nếu còn gói chưa nâng cấp hoặc trình nâng cấp yêu cầu hoàn tất cập nhật, tìm nguyên nhân. Một đợt nâng cấp phụ thuộc có thể cần `apt full-upgrade`, nhưng phải đọc kế hoạch cài/gỡ trước, không chấp thuận gỡ desktop hay driver thiết yếu một cách máy móc.

`apt update` cập nhật chỉ mục; nâng cấp các gói với nguồn 24.04 không tự chuyển máy thành 26.04. Đây là hai nhiệm vụ khác nhau. Xem [quản lý phần mềm bằng APT](https://ubuntu.com/server/docs/tutorial/managing-software/).

Kiểm tra yêu cầu khởi động lại:

```bash
if [ -e /run/reboot-required ]; then
    cat /run/reboot-required
fi
```

Nếu có yêu cầu, lưu công việc, khởi động lại và kiểm tra phiên Desktop hoạt động trước khi nâng cấp bản phát hành.

### 3.3. Kiểm tra lời mời, không ép mở đường

Trong VM, có thể kiểm tra riêng mà chưa thực hiện nâng cấp:

```bash
do-release-upgrade -c
```

`-c` là chế độ kiểm tra bản nâng cấp, không phải lần nâng cấp thử đầy đủ. Cần có mạng và đọc kết quả thực tế; lỗi truy cập máy chủ không đồng nghĩa không tồn tại bản mới. Tra tùy chọn bằng `man do-release-upgrade` hoặc [manpage của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/do-release-upgrade.8.html).

Chỉ tiến hành nhánh 24.04 → 26.04 khi Software Updater hoặc công cụ kiểm tra đề nghị đúng 26.04 và các điều kiện an toàn đều đạt. Nếu chưa có lời mời, dừng ở bài tập cấu hình mô phỏng bên dưới. Không dùng `-d`/`--devel-release`, không đổi tên bản trong nguồn APT và không đổi sang nhánh interim chỉ để vượt điều kiện.

## 4. Quy trình qua giao diện Ubuntu Desktop

Đường đi thông thường là **Software Updater → Upgrade**, đọc release notes, xem tổng quan gói sẽ cài/gỡ, xác nhận, theo dõi câu hỏi, rồi khởi động lại. Lời mời LTS thường mở sau point release đầu tiên và có thể bị chặn bởi vấn đề đã biết. Sau nâng cấp phải kiểm tra hoạt động thực tế. Đây là quy trình theo [hướng dẫn nâng cấp Desktop của Canonical](https://ubuntu.com/desktop/docs/en/latest/how-to/upgrade-ubuntu-desktop/).

Tại mỗi điểm xác nhận, tự trả lời:

1. **Đích có đúng không?** Nếu công cụ nêu bản khác với kế hoạch, chưa xác nhận.
2. **Gói bị gỡ có ảnh hưởng công việc không?** Mở phần chi tiết; đặc biệt chú ý thành phần Desktop, driver và phần mềm phụ thuộc kho ngoài.
3. **Có thời gian theo dõi không?** Đừng bắt đầu ngay trước lúc cần đóng laptop hoặc tắt host.
4. **Có câu hỏi cấu hình đang chờ không?** Kiểm tra cửa sổ nâng cấp và vùng chi tiết, tránh để hộp thoại bị che rồi tưởng tiến trình treo.

Không chạy đồng thời Software Updater, APT khác hay một trình nâng cấp thứ hai. Khi đã vào pha thay đổi gói, không đóng cưỡng bức, tắt VM hoặc reset host để thoát câu hỏi. Chỉ hủy tại điểm mà trình nâng cấp còn cho phép hủy an toàn.

Với PPA và kho bên thứ ba, ghi nhận kho nào bị vô hiệu hóa, gói nào đang phụ thuộc chúng. Sau nâng cấp chỉ bật lại từng kho khi nhà cung cấp hỗ trợ bản đích. Không bật lại tất cả nguồn cũ ngay lập tức.

## 5. Tại sao công cụ hỏi giữ hoặc thay cấu hình?

### 5.1. Ba phiên bản cần phân biệt

Một tệp có thể có:

- **Bản gốc cũ:** nội dung mà gói cũ đã cung cấp.
- **Bản hiện dùng:** nội dung trên máy sau chỉnh sửa của người quản trị hoặc công cụ quản lý cấu hình.
- **Bản do gói mới cung cấp:** nội dung của nhà bảo trì cho phiên bản mới.

Quyết định cần dựa vào phần tùy biến thực sự cần giữ và yêu cầu của phần mềm mới, không dựa riêng vào tuổi của tệp.

Conffile là tệp được nhà bảo trì đánh dấu để `dpkg` xử lý cấu hình. Không phải mọi tệp dưới `/etc` đều là conffile; cũng không thể nhận diện bằng đuôi `.conf`. Với một tệp cụ thể, có thể tra gói và danh sách conffile:

```bash
dpkg-query -S /etc/ssh/ssh_config
dpkg-query -W -f='${Conffiles}\n' openssh-client
```

Nếu đường dẫn hoặc gói không có trên VM, không tạo chúng chỉ để khớp ví dụ. Dùng tệp thực tế đang được hỏi và gói tìm được. Các lệnh tra cứu này không chứng minh cấu hình đã đúng cú pháp. Xem [cách xác định và thay đổi tệp của gói](https://ubuntu.com/server/docs/explanation/software/changing-package-files/).

### 5.2. Phạm vi của hộp thoại

Bài này tập trung vào cấu hình hệ thống của gói `.deb`. Cấu hình người dùng trong thư mục home, cấu hình Snap, cấu hình được sinh tự động hoặc quản lý bằng `ucf` có cơ chế khác; không gán mọi hộp thoại cho `dpkg`. Với `ucf`, có thể có lựa chọn hợp nhất khác, tùy cách gói gọi công cụ. Tham khảo [ucf trong Ubuntu Manpages](https://manpages.ubuntu.com/manpages/stonking/man1/ucf.1.html).

Vì vậy, trước khi chọn, đọc **đường dẫn đang hỏi, tên gói nếu có, mô tả và lựa chọn hiện trên màn hình**. Không dùng ký tự thuộc menu khác.

## 6. Đọc lựa chọn và ra quyết định

### 6.1. Các lựa chọn thường gặp của dpkg

Giao diện đồ họa có thể trình bày thành nút hoặc danh sách. Trong prompt terminal của `dpkg`, các ký tự thường có nghĩa:

| Lựa chọn | Ý nghĩa | Việc còn phải làm |
| --- | --- | --- |
| `Y` hoặc `I` | Cài bản cấu hình do gói mới cung cấp | Kiểm tra và đưa lại tùy biến còn cần |
| `N` hoặc `O` | Giữ tệp đang dùng | Kiểm tra tương thích và đưa vào thay đổi mới cần thiết |
| `D` | Xem khác biệt | Đọc xong rồi quyết định; thao tác này không hợp nhất |
| `Z` | Mở shell để xem xét | Không chạy trình quản lý gói lồng nhau; `exit` để quay về |

Mặc định trong dạng prompt này thường là giữ bản hiện tại. Mặc định giúp tránh mất tùy biến ngoài ý muốn, không chứng minh bản cũ tương thích. Xem mục Configuration changes trong [hướng dẫn release upgrade](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

Không bật `--force-confnew` hoặc `--force-confold` cho toàn đợt chỉ để khỏi trả lời. Một tệp cần giữ chính sách riêng, trong khi tệp khác cần chuyển sang mặc định mới. Tương tự, chế độ không tương tác không thay cho kế hoạch xử lý xung đột.

### 6.2. Cây quyết định thực dụng

Với mỗi tệp, dùng quy trình sau:

1. **Đọc diff trước.** Xác định bên nào là hiện tại và bên nào là đề nghị bằng phần đầu diff. Dòng `-`/`+` chỉ có nghĩa theo thứ tự so sánh, không mang nghĩa xấu/tốt.
2. **Gọi tên tùy biến.** Ví dụ địa chỉ proxy, máy chủ nội bộ, đường dẫn chứng chỉ hoặc chính sách truy cập. Nếu không biết ai đã sửa, đừng giả định thay đổi đó vô ích.
3. **Tìm thay đổi bắt buộc.** Có tùy chọn bị bỏ, đổi cú pháp, đổi đường dẫn hay mặc định mới liên quan bảo mật không? Đối chiếu tài liệu gói và release notes.
4. **Chọn điểm xuất phát.** Giữ bản cũ nếu tùy biến cần thiết và bản đó vẫn hợp lệ; chọn bản mới nếu muốn quay về mặc định hoặc cần cấu trúc mới.
5. **Ghi việc hợp nhất.** Nêu chính xác dòng nào sẽ giữ, bỏ, chuyển sang tệp include hoặc bổ sung sau đó.
6. **Kiểm tra trước khi nạp lại.** Dùng trình kiểm tra đúng của phần mềm. Những cấu hình ảnh hưởng khởi động, mạng hoặc đăng nhập phải được rà soát trước lần reboot cuối.

| Tình huống | Hướng xử lý có lý do |
| --- | --- |
| Bản hiện tại chỉ có thử nghiệm cũ đã được xác nhận bỏ | Có thể nhận bản mới, lưu bản cũ để đối chiếu |
| Có cấu hình proxy bắt buộc, cú pháp vẫn hợp lệ | Có thể giữ hiện tại, đưa thay đổi mới cần thiết vào sau |
| Bản cũ dùng chỉ thị đã không còn được hỗ trợ | Không giữ nguyên; chuẩn bị bản tương thích trước khi kích hoạt |
| Khác biệt chạm mạng, xác thực hoặc boot mà chưa hiểu | Giữ trạng thái tại prompt để điều tra trên console; không trả lời ngẫu nhiên |

Giữ hiện tại cũng là một quyết định cần hậu kiểm. Nếu bản cũ không dùng được với gói mới, kế hoạch giữ rồi sửa sau có thể quá muộn khi dịch vụ được khởi động lại trong lúc nâng cấp.

## 7. Tệp phụ và hợp nhất sau lựa chọn

Với conffile do `dpkg` quản lý, khi giữ tệp cũ, bản đề nghị có thể được lưu ở `ten-tep.dpkg-dist`; khi nhận bản mới, bản cũ có thể được lưu ở `ten-tep.dpkg-old`. Không bảo đảm mọi prompt đều tạo các tệp này. Các hậu tố `.dpkg-new` có thể phục vụ quá trình cài đặt, không phải bản cấu hình đã được duyệt. Xem [dpkg và các tên tệp phụ](https://manpages.ubuntu.com/manpages/tenacious/man1/dpkg.1.html).

Sau khi trình nâng cấp đã hoàn tất xử lý gói, có thể tìm các tệp cần rà soát:

```bash
sudo find /etc -type f \( -name '*.dpkg-dist' -o -name '*.dpkg-old' \) -print
```

Đây là danh sách điều tra, không phải danh sách để xóa hàng loạt. Tệp phụ có thể từ đợt cũ. Kiểm tra thời gian, gói sở hữu, nội dung và nhật ký quyết định trước khi kết luận.

Ví dụ, **chỉ khi đã xác nhận hai tệp tồn tại và đúng đợt này**, so sánh:

```bash
sudo diff -u /etc/ssh/ssh_config /etc/ssh/ssh_config.dpkg-dist
```

`diff` trả mã `0` nếu giống nhau, `1` nếu có khác biệt và giá trị lớn hơn `1` khi có lỗi. Không hiểu mã `1` là trình nâng cấp thất bại.

Quy trình hợp nhất nên diễn ra trên bản làm việc riêng:

- Lưu cả bản đang dùng và bản mới, giữ quyền truy cập phù hợp nếu có bí mật.
- Chọn cấu trúc phù hợp cho phiên bản phần mềm mới rồi chuyển từng tùy biến có lý do.
- Không chép toàn bộ `/etc` cũ đè lên hệ thống mới.
- Chỉ dùng thư mục drop-in/include nếu gói đó hỗ trợ; xác minh thứ tự ưu tiên thay vì đoán.
- Kiểm tra cú pháp, quyền sở hữu và quyền truy cập trước khi đặt tệp vào vị trí thật.
- Nạp lại hoặc khởi động lại đúng dịch vụ khi an toàn, rồi thử chức năng thật.

Đừng xem sự tồn tại của `.dpkg-old` là khả năng rollback cả bản phát hành. Nó chỉ có thể giúp khôi phục một phần nội dung tệp.

## 8. Bài tập mô phỏng quyết định, không cần nâng cấp thật

### 8.1. Đề bài

Giả sử VM có một ứng dụng **hư cấu** tên `lab-agent`. Các nội dung dưới đây chỉ là dữ liệu học tập, không đại diện cho gói Ubuntu và không được ghi vào `/etc`.

**Bản gốc cũ:**

```ini
[agent]
endpoint=https://collector.example.invalid
timeout_seconds=10
legacy_mode=true
```

**Bản hiện dùng:**

```ini
[agent]
endpoint=https://collector.lab.example.invalid
timeout_seconds=30
legacy_mode=true
```

**Bản gói mới:**

```ini
[agent]
endpoint=https://collector.example.invalid
timeout_seconds=15
transport=tls
```

Dữ kiện bổ sung của tình huống:

- Địa chỉ collector trong mạng lab và timeout `30` giây là yêu cầu của bài.
- Phiên bản mới **không chấp nhận** `legacy_mode`; bắt buộc dùng `transport=tls`.
- Không có bí mật hoặc dữ liệu thật. Các tên miền `.invalid` chỉ là ký hiệu, không dùng để kiểm tra kết nối.

Hãy lập quyết định trước khi xem đáp án:

1. Hai tùy biến nào thuộc nhu cầu của môi trường?
2. Vì sao chọn giữ nguyên hoặc thay nguyên cả tệp đều chưa hoàn thành yêu cầu?
3. Bản hợp nhất cần chứa những dòng nào?
4. Cần bằng chứng gì trước khi tuyên bố cấu hình hoạt động?

Nếu muốn dùng công cụ, lưu ba đoạn thành `base.conf`, `current.conf`, `new.conf` trong một thư mục riêng thuộc home của VM rồi so sánh, không dùng `sudo`:

```bash
diff -u base.conf current.conf
diff -u base.conf new.conf
diff -u current.conf new.conf
```

### 8.2. Tự đối chiếu

Hai thay đổi tại máy là endpoint và timeout. Thay đổi cần tiếp nhận từ bản mới là bỏ `legacy_mode`, thêm `transport=tls`. Một bản hợp nhất đúng theo **dữ kiện hư cấu** là:

```ini
[agent]
endpoint=https://collector.lab.example.invalid
timeout_seconds=30
transport=tls
```

Nhận nguyên bản mới sẽ mất địa chỉ lab và timeout đã yêu cầu. Giữ nguyên bản đang dùng sẽ giữ chỉ thị không còn hợp lệ. Việc hợp nhất giải quyết cả hai yêu cầu.

Không có ứng dụng `lab-agent` thật để chạy kiểm tra trong bài này. Với hệ thống thật, phải có kết quả kiểm tra cú pháp bằng công cụ của ứng dụng, trạng thái dịch vụ và phép thử kết nối tới đích được cho phép. Việc đọc tệp thấy đúng chỉ xác nhận nội dung dự kiến, chưa xác nhận hoạt động.

## 9. Thực hành có điều kiện trong VM và kiểm tra sau reboot

### 9.1. Hai nhánh thực hành

**Nhánh A: chưa có lời mời 26.04 hoặc precheck chưa đạt**

- Giữ VM ở 24.04 LTS.
- Ghi nguyên nhân chưa nâng cấp, kết quả kiểm tra và nguồn tham chiếu.
- Hoàn thành bài mô phỏng, lập bảng quyết định và diễn tập phục hồi snapshot.
- Kết luận đúng là “chưa nâng cấp”, không ghi thành công giả.

**Nhánh B: có lời mời đúng đích và precheck đạt**

- Xác minh snapshot và bản sao, rồi nâng cấp VM qua Software Updater.
- Ghi các gói bị gỡ và mọi câu hỏi cấu hình thực sự xuất hiện.
- Với mỗi tệp, ghi diff, lựa chọn, lý do, phần cần hợp nhất và phép thử.
- Nếu không có prompt cấu hình, ghi “không xuất hiện”; không sửa tệp hệ thống hoặc ép cài lại gói để tạo xung đột.
- Hoàn tất xử lý cấu hình cần thiết, khởi động lại theo yêu cầu và kiểm tra.

### 9.2. Bằng chứng sau nâng cấp

Trong VM, thu thập trạng thái:

```bash
lsb_release -ds
uname -r
dpkg --audit
systemctl --failed
nmcli general status
```

Đối chiếu với trạng thái trước đó, không đặt cứng phiên bản nhân mong đợi vì nhân có thể thay đổi qua các đợt cập nhật. Kiểm tra bổ sung bằng thao tác thực tế:

- Đăng nhập vào Desktop bằng tài khoản thường, mở terminal và trình quản lý tệp.
- Kiểm tra kết nối mạng và phân giải DNS tới tài nguyên được phép.
- Mở ứng dụng quan trọng; thử VPN, âm thanh, in ấn hoặc màn hình ngoài nếu thuộc yêu cầu của VM/môi trường.
- Với cấu hình đã thay đổi, kiểm tra giá trị hiệu lực, không chỉ nội dung tệp.
- Mở Software Updater và xử lý thông báo còn lại có liên quan.

Ví dụ `/etc/ssh/ssh_config` là cấu hình **SSH client**, không phải cấu hình daemon SSH server. Có thể xem cấu hình client hiệu lực mà không kết nối:

```bash
ssh -G example.invalid
```

Dùng lệnh đúng vai trò. Kết quả `ssh -G` không chứng minh đăng nhập SSH thành công, cũng không kiểm tra cấu hình server.

### 9.3. Khép lại bằng phục hồi

Sau khi lưu bằng chứng cần giữ ra ngoài snapshot, tắt VM đúng cách và phục hồi mốc `desktop-24.04-before-release-upgrade` trong hypervisor. Bật VM, xác minh lại Ubuntu 24.04, mở Desktop và kiểm tra dữ liệu mẫu. Kết quả nâng cấp và kết quả diễn tập khôi phục phải được ghi riêng.

Không thử “hạ cấp” bằng cách sửa nguồn APT về 24.04 rồi ép gói cũ. Đối với máy thật, đường lui phải là khôi phục bản sao/ảnh đĩa phù hợp hoặc cài lại bản được hỗ trợ rồi phục hồi dữ liệu, không giả định có nút Undo.

## 10. Khi xảy ra vấn đề

| Hiện tượng | Kiểm tra trước | Tránh làm |
| --- | --- | --- |
| Không được đề nghị nâng cấp | Phiên bản hiện tại, `Prompt`, cập nhật còn thiếu, lỗi mạng, thông báo chính thức | Ép nhánh phát triển hoặc đổi codename trong nguồn |
| Tiến trình có vẻ đứng | Hộp thoại chờ, phần chi tiết, hoạt động tải và nhật ký | Tắt nguồn hay chạy thêm APT |
| Lỗi sau lựa chọn thay tệp | Diff với bản lưu, cú pháp, quyền tệp, giá trị hiệu lực | Chép lại toàn bộ cấu hình cũ |
| Desktop hoặc mạng không hoạt động | Console VM, lỗi dịch vụ, nhật ký khởi động | Xóa hàng loạt gói/driver để thử |
| Gói cài dở sau gián đoạn | Không còn tiến trình quản lý gói đang chạy; lưu nhật ký trước | Xóa lock của APT/dpkg khi chưa biết chủ sở hữu |

Có thể xem lỗi của phiên khởi động hiện tại:

```bash
journalctl -b -p err
```

Giữ lại thông báo nguyên văn và các log nâng cấp đang có, nhưng che địa chỉ nội bộ, tên người dùng hoặc bí mật trước khi chia sẻ. Chẩn đoán lỗi phải tách biệt với quyết định khôi phục.

Các thao tác như `dpkg --configure -a` hoặc sửa phụ thuộc sẽ **thay đổi trạng thái gói**, không phải kiểm tra chỉ đọc. Chỉ cân nhắc sau khi chắc chắn không có trình nâng cấp khác chạy, đã lưu bằng chứng và hiểu đề xuất sửa. Với VM học tập, nếu không xác định được nguyên nhân trong phạm vi bài, phục hồi snapshot là đường lui rõ ràng hơn việc thử nhiều lệnh không có giả thuyết.

## 11. Tiêu chí hoàn thành

Báo cáo thực hành tối thiểu gồm:

```text
Máy/VM và bản ban đầu:
Bản đích dự kiến:
Lời mời thực tế và thời điểm kiểm tra:
Kết quả precheck, bản sao và snapshot:
Quyết định GO / NO-GO, lý do:
Tệp được hỏi, gói/cơ chế quản lý:
Khác biệt, chọn giữ/thay, lý do:
Nội dung đã hợp nhất và phép kiểm tra:
Kết quả sau reboot hoặc lý do chưa nâng cấp:
Kết quả phục hồi về mốc 24.04:
Vấn đề còn mở:
```

Điểm cốt lõi là giải thích được **vì sao** giữ hoặc thay từng tệp và chứng minh máy vẫn thực hiện được công việc. Không có quy tắc “luôn giữ” hay “luôn nhận bản mới” đúng cho mọi cấu hình.

