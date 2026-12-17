# Lập kế hoạch bảo trì, yêu cầu khởi động lại và thông báo gián đoạn

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Viết kế hoạch bảo trì có phạm vi, người chịu trách nhiệm, thời gian dự phòng và điều kiện dừng.
- Phân biệt cập nhật gói, khởi động lại dịch vụ và khởi động lại toàn bộ máy.
- Kiểm tra tín hiệu yêu cầu reboot trên Ubuntu, thông báo đúng đối tượng và xác nhận dịch vụ thực sự phục hồi.

Bài thuộc chương **Cập nhật và nâng cấp**, dùng Ubuntu làm môi trường quản trị Linux. Ví dụ thực hành giữ **Ubuntu Server 24.04 LTS** làm nền tảng hợp lệ, không yêu cầu chuyển sang bản LTS mới chỉ để học quy trình bảo trì. Canonical công bố thời hạn bảo trì bảo mật tiêu chuẩn của Ubuntu 24.04 LTS đến tháng 5/2029; phạm vi bảo trì còn phụ thuộc kho và gói đang sử dụng. [Ubuntu release cycle](https://ubuntu.com/about/release-cycle)

Các lệnh thay đổi hệ thống trong bài chỉ dành cho máy lab hoặc hệ thống bạn được phép quản trị. Lập kế hoạch khác với thực thi: có bản kế hoạch chưa đồng nghĩa đã được phép gây gián đoạn.

## 1. Cửa sổ bảo trì phải bao gồm cả kiểm tra và phục hồi

**Cửa sổ bảo trì** là khoảng thời gian được thống nhất để thực hiện thay đổi có thể ảnh hưởng dịch vụ. **Thời gian gián đoạn thực tế** là khoảng thời gian người dùng không thực hiện được chức năng đã cam kết. Hai khoảng này không nhất thiết bằng nhau.

Một lần bảo trì cần chia thời gian cho:

1. Xác nhận điều kiện bắt đầu.
2. Cập nhật hoặc thay đổi đã duyệt.
3. Restart dịch vụ hoặc reboot nếu cần.
4. Kiểm tra từ góc nhìn người dùng.
5. Phục hồi nếu kiểm tra thất bại.
6. Thông báo kết quả và trả hệ thống về vận hành bình thường.

Không lấy thời gian chạy `apt upgrade` làm toàn bộ thời gian bảo trì. Máy có thể cài gói xong nhưng không khởi động được, mất đường quản trị hoặc trả lỗi ứng dụng.

### Phân biệt ba loại thay đổi

| Loại | Điều bị thay đổi | Ảnh hưởng cần dự kiến |
|---|---|---|
| Cập nhật gói trong bản Ubuntu hiện tại | Phiên bản gói và tệp trên đĩa | Script cài đặt hoặc công cụ liên quan có thể restart dịch vụ |
| Restart dịch vụ | Tiến trình của một dịch vụ và các thành phần phụ thuộc | Kết nối đang mở có thể bị ngắt; máy không nhất thiết reboot |
| Reboot máy | Toàn bộ phiên làm việc, kernel đang chạy, dịch vụ khởi động | Mất SSH và dịch vụ trong thời gian máy khởi động lại |

`apt update` làm mới chỉ mục; `apt upgrade` cài các bản cập nhật gói theo nguồn APT của hệ thống. Chúng không tự chuyển Ubuntu 24.04 sang một bản phát hành khác. Nâng cấp bản phát hành là công việc riêng, cần một kế hoạch khác. [Managing your software](https://ubuntu.com/os/docs/latest/tutorial/learn-the-command-line/managing-software/)

Đặc biệt, trên Ubuntu 24.04 LTS, `needrestart` tích hợp với APT có thể tự restart các dịch vụ bị ảnh hưởng theo mặc định. Vì vậy, nhận định “chưa reboot thì chưa gián đoạn” là sai. Tác động có thể bắt đầu ngay trong lúc cập nhật gói. [Thay đổi needrestart trên Ubuntu 24.04](https://discourse.ubuntu.com/t/needrestart-changes-in-ubuntu-24-04-service-restarts/44671)

## 2. Viết một hồ sơ bảo trì đủ để người khác tiếp quản

Trước khi chọn giờ thực hiện, điền đủ các mục sau:

| Mục cần ghi | Câu hỏi phải trả lời |
|---|---|
| Mục tiêu và phạm vi | Sửa rủi ro nào? Cập nhật máy nào, dịch vụ nào? Điều gì không làm trong lần này? |
| Phụ thuộc | Người dùng, job nền, cơ sở dữ liệu, DNS hoặc hệ thống ngoài nào bị ảnh hưởng? |
| Người phụ trách | Ai thao tác, ai quyết định dừng/phục hồi, ai gửi thông báo? |
| Thời gian | Ngày, giờ bắt đầu/kết thúc, múi giờ, mốc cập nhật tiếp theo là gì? |
| Điều kiện bắt đầu | Sao lưu, đường console, tài khoản dự phòng và phép thử trước thay đổi đã đạt chưa? |
| Trình tự | Lệnh hoặc hành động nào làm trước; dấu hiệu nào cho phép sang bước sau? |
| Điều kiện dừng | Kết quả nào khác dự kiến thì không bắt đầu hoặc không mở rộng thay đổi? |
| Phục hồi | Khôi phục từ đâu, bằng cách nào, mất bao lâu, có thể mất dữ liệu nào? |
| Nghiệm thu | Chức năng nào phải chạy được từ máy người dùng, ai xác nhận? |
| Bằng chứng | Lưu phiên bản trước/sau, thời điểm, kết quả kiểm tra và quyết định ở đâu? |

### Chọn thời điểm theo rủi ro, không chỉ theo số người đang đăng nhập

Một máy không có phiên SSH vẫn có thể xử lý thanh toán, nhận request API hoặc chạy sao lưu. Trước khi chốt lịch:

- Kiểm tra giờ sử dụng dịch vụ và lịch job nền.
- Thống nhất với chủ ứng dụng về việc ngừng nhận công việc mới, hoàn tất công việc đang chạy và mở lại.
- Có người trực đủ lâu sau reboot, không xếp thao tác vào vài phút cuối ca.
- Dành riêng ngân sách thời gian cho phục hồi. Hết thời gian kiểm tra mà vẫn “thử thêm một chút” có thể làm mất cơ hội quay lại đúng hạn.
- Với nhiều máy, triển khai theo nhóm nhỏ và có điểm dừng giữa các nhóm. Không reboot đồng thời toàn bộ bản sao của cùng dịch vụ.

Với máy trạm, nhắc người sử dụng lưu tài liệu và đóng ứng dụng. Với máy chủ, cần phối hợp cả người dùng ứng dụng lẫn người vận hành các hệ thống phụ thuộc.

### Sao lưu phải có đường phục hồi thực tế

Cần biết bản sao lưu gồm những gì, nằm ngoài thành phần nào có thể hỏng và đã được thử khôi phục ra sao. Chỉ có bản sao `/etc` chưa đủ khôi phục một ứng dụng có dữ liệu ở nơi khác.

Snapshot có thể giúp quay lại nhanh nhưng không thay thế mọi loại sao lưu. Snapshot trên cùng nơi lưu trữ không bảo vệ được khi nơi lưu trữ đó hỏng. Với ứng dụng đang ghi dữ liệu, cần cơ chế bảo đảm tính nhất quán phù hợp ứng dụng.

Không coi hạ phiên bản vài gói APT là phương án rollback chắc chắn. Thay đổi cấu hình, định dạng dữ liệu và tác vụ migration có thể không đảo ngược cùng gói phần mềm. Đối với nâng cấp bản phát hành Ubuntu, Canonical yêu cầu chuẩn bị sao lưu và đủ thời gian theo dõi quá trình tương tác. Bài này không thực hiện nâng cấp bản phát hành. [Upgrade Ubuntu Server](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/)

## 3. Xác định máy cần restart dịch vụ hay reboot

### 3.1. Kiểm tra tín hiệu yêu cầu reboot

Trên Ubuntu, kiểm tra:

```bash
if [ -e /run/reboot-required ]; then
    echo "Co tin hieu yeu cau reboot"
    if [ -r /run/reboot-required.pkgs ]; then
        cat /run/reboot-required.pkgs
    fi
else
    echo "Khong thay tin hieu reboot-required"
fi
```

Sự tồn tại của `/run/reboot-required` là tín hiệu cần đưa reboot vào kế hoạch. Tệp `reboot-required.pkgs`, nếu có, giúp tìm các gói đã yêu cầu reboot, không phải danh sách mọi tiến trình đang dùng mã cũ. Canonical dùng việc kiểm tra tệp này trong hướng dẫn chuẩn bị nâng cấp Ubuntu. [Kiểm tra reboot trước nâng cấp](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/)

Không có tệp này **không chứng minh mọi tiến trình đã dùng mã mới**. Không tự xóa tệp để làm thông báo biến mất; thao tác đó không thay kernel hoặc restart tiến trình.

### 3.2. Kiểm tra tiến trình còn dùng thư viện cũ

Nếu máy đã có `needrestart`, dùng chế độ chỉ liệt kê:

```bash
sudo needrestart -r l
```

Ký tự cuối là chữ `l` thường, nghĩa là chế độ liệt kê. Lệnh này phục vụ kiểm tra, không yêu cầu tự restart các dịch vụ tìm được. Đọc cả thông tin về kernel và các dịch vụ còn cần xử lý. Nếu công cụ chưa được cài, không cài vội ngoài phạm vi thay đổi; chuẩn bị nó ở lần thiết lập lab hoặc kế hoạch riêng. [needrestart(1), Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/needrestart.1.html)

Lệnh kiểm tra độc lập ở trên không vô hiệu hóa hành vi restart của lần chạy APT tiếp theo.

### 3.3. Ra quyết định

| Quan sát | Hướng xử lý |
|---|---|
| Có yêu cầu reboot | Bố trí reboot có giám sát và đủ thời gian kiểm tra sau đó |
| Chỉ một dịch vụ cần restart | Đánh giá phụ thuộc, phiên đang chạy và phạm vi cho phép trước khi restart |
| Không có yêu cầu reboot nhưng chức năng lỗi | Chẩn đoán ứng dụng; không reboot như một cách che lỗi |
| Phải trì hoãn reboot | Ghi người chịu trách nhiệm, hạn thực hiện và rủi ro còn tồn tại |
| Đã reboot nhưng kiểm tra vẫn lỗi | Chuyển sang chẩn đoán/phục hồi; không tuyên bố bảo trì thành công |

## 4. Không để lịch tự động phá vỡ kế hoạch thủ công

Một kế hoạch chỉ ghi “reboot lúc 22:15” nhưng bỏ qua thời điểm tự cài gói vẫn có thể gây gián đoạn ban ngày.

Kiểm tra các lịch và cấu hình thực tế:

```bash
systemctl list-timers --all apt-daily.timer apt-daily-upgrade.timer
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
apt-config dump | grep -E 'APT::Periodic|Unattended-Upgrade::Automatic-Reboot'
```

Kết quả `grep` không có dòng nào không tự chứng minh chức năng đã tắt: một tùy chọn có thể đang dùng giá trị mặc định. Kiểm tra các tệp cấu hình APT và công cụ quản lý máy theo chính sách của đơn vị.

Theo tài liệu Canonical, `unattended-upgrades` mặc định không tự reboot; bật `Automatic-Reboot` có thể reboot không hỏi lại. `Automatic-Reboot-Time` chỉ điều khiển thời điểm reboot khi tính năng đó được bật và có yêu cầu, không định nghĩa toàn bộ cửa sổ cài gói. [Automatic updates](https://ubuntu.com/os/docs/latest/how-to/software/updates/automatic-updates/)

Nếu cần hạn chế tác động vào khung giờ đã duyệt, phải phối hợp cả lịch **cài cập nhật**, restart dịch vụ và reboot. Kiểm tra thêm công cụ quản lý tập trung và ứng dụng Snap nếu chúng tham gia dịch vụ. Lịch APT không đại diện cho mọi cơ chế cập nhật trên máy.

Không tắt cập nhật bảo mật vô thời hạn để tránh gián đoạn. Nếu có ngoại lệ, phải có người sở hữu và ngày kết thúc. Khi APT/dpkg khác đang hoạt động, không xóa tệp khóa, giết tiến trình hoặc reboot để giành quyền cập nhật.

## 5. Thông báo gián đoạn có ba đối tượng và ba thời điểm

### Đúng đối tượng

- **Người sử dụng dịch vụ:** cần biết chức năng nào bị ảnh hưởng, phải chuẩn bị gì và xem cập nhật ở đâu.
- **Người đang đăng nhập máy:** cần lưu công việc, thoát phiên hoặc ngừng tác vụ dài.
- **Nhóm vận hành/phụ thuộc:** cần biết thời điểm bắt đầu, tình trạng hiện tại và lúc được phép mở lại luồng công việc.

`wall` chỉ gửi thông báo tới các terminal đăng nhập phù hợp. Nó không thay thế email, kênh trạng thái hoặc kênh vận hành mà người dùng ứng dụng theo dõi. Một website có hàng trăm người truy cập vẫn có thể chỉ có một phiên SSH.

### Đúng thời điểm

1. **Trước bảo trì:** nêu ngày giờ kèm múi giờ, phạm vi ảnh hưởng, việc cần chuẩn bị và nơi liên hệ.
2. **Khi bắt đầu hoặc thay đổi kế hoạch:** xác nhận đang thực hiện; nếu hoãn hoặc kéo dài, nêu thời điểm cập nhật tiếp theo.
3. **Khi kết thúc:** thông báo chức năng đã kiểm tra, thời điểm phục hồi và vấn đề còn tồn tại nếu có.

Dùng “có thể gián đoạn trong cửa sổ...” nếu chưa biết chính xác downtime. Không hứa “không mất dữ liệu” chỉ vì dự kiến reboot nhanh. Không ghi lý do bảo trì chứa bí mật cấu hình, token hay dữ liệu khách hàng.

## 6. Ví dụ xuyên suốt: bảo trì một máy web lab Ubuntu 24.04 LTS

### 6.1. Dữ kiện và yêu cầu

Đây là **một tình huống giả định phục vụ học tập**, không phải lịch bảo trì của hệ thống thật:

| Thuộc tính | Dữ kiện lab |
|---|---|
| Máy | VM `web-lab-01`, Ubuntu Server 24.04 LTS, IP `10.20.30.40` |
| Dịch vụ | Nginx phục vụ trang tĩnh, không có cơ sở dữ liệu hay dữ liệu người dùng ghi trong cửa sổ |
| Điểm kiểm tra | `http://10.20.30.40/health.txt` trả HTTP 200 và nội dung `linux-lab-ok` |
| Công cụ đã chuẩn bị | `curl`, `needrestart`, tài khoản có `sudo`, SSH và console của hypervisor |
| Phạm vi | Cập nhật gói trong Ubuntu 24.04; cho phép restart dịch vụ và reboot |
| Ngoài phạm vi | Không đổi Netplan, không sửa firewall, không thêm kho, không nâng cấp bản phát hành |
| Cửa sổ | Ngày thực hành do nhóm chọn, 22:00–22:40, múi giờ `Asia/Ho_Chi_Minh` (UTC+07:00) |
| Phục hồi | Có backup VM độc lập và snapshot trước thay đổi; đã thử phục hồi bản sao trong tối đa 15 phút |
| Điều kiện bổ sung | Chủ lab xác nhận không có tác vụ ghi; không có trình cập nhật khác chạy đồng thời |

Ngày cụ thể phải được điền vào thông báo trước khi dùng. IP trong ví dụ chỉ dùng trong mạng lab đã cấu hình.

**Yêu cầu:** hoàn thành cập nhật, xử lý reboot khi có yêu cầu và chứng minh trang web truy cập được từ máy quản trị khác.

### 6.2. Phương án và các điểm quyết định

| Mốc | Công việc | Điều kiện chuyển bước |
|---|---|---|
| Trước cửa sổ | Thông báo, xác minh backup/console, ghi trạng thái ban đầu | Có đủ bằng chứng; không phát hiện lỗi nền chưa giải thích |
| 22:00 | Xác nhận bắt đầu, đối chiếu gói rồi cập nhật | Danh sách thay đổi vẫn trong phạm vi |
| Trước 22:10 | APT kết thúc, đánh giá restart/reboot | Không có lỗi dpkg; còn đủ thời gian |
| Khoảng 22:10 | Nếu cần, lên lịch reboot sau 5 phút | Không có giao dịch gói hoặc công việc chưa hoàn tất |
| Trước 22:25 | Reconnect và nghiệm thu | Dịch vụ và phép thử từ ngoài máy đều đạt |
| 22:25–22:40 | Ngân sách phục hồi khi cần | Người phụ trách quyết định, không tự kéo dài vô hạn |

Các mốc là **giới hạn vận hành của tình huống**, không bảo đảm cập nhật luôn hoàn thành trong 10 phút. Nếu chưa bắt đầu cài mà thấy không đủ thời gian, hoãn. Nếu APT đang cài dở đến mốc dự kiến, không cắt ngang hoặc reboot; thông báo nguy cơ trễ và xử lý có giám sát. Không chạy phục hồi snapshot chồng lên một giao dịch đang ghi chỉ để giữ đúng giờ trên giấy.

### 6.3. Chuẩn bị và ghi trạng thái trước thay đổi

Trên `web-lab-01`:

```bash
hostnamectl
date --iso-8601=seconds
timedatectl
uname -r
systemctl --failed --no-pager
systemctl is-active nginx
sudo nginx -t
curl --fail --show-error --silent --max-time 5 http://127.0.0.1/health.txt
df -h / /boot
df -i / /boot
```

Trong lab này, Nginx đã được cấu hình phục vụ cùng trang kiểm tra ở địa chỉ loopback và IP của VM. Nếu cấu hình thực tế chỉ phục vụ qua tên miền hoặc HTTPS, phải dùng đúng URL và xác minh chứng chỉ tương ứng, không tắt kiểm tra TLS để làm phép thử đạt.

Từ **máy quản trị khác** có quyền truy cập mạng lab:

```bash
curl --fail --show-error --silent --max-time 5 http://10.20.30.40/health.txt
```

Ghi lại kernel, kết quả HTTP, nội dung trả về, lỗi nền và giờ kiểm tra vào hồ sơ bảo trì. Kiểm tra console bằng một phiên độc lập, không chỉ tin rằng nút console tồn tại.

Kiểm tra dung lượng phải xét kích thước tải về, phần tăng sau cài và chỗ cần cho kernel/initramfs. Không áp dụng một mức dung lượng trống cố định cho mọi máy.

### 6.4. Thông báo trước và bắt đầu

Nội dung gửi qua kênh đã thống nhất, sau khi điền ngày thực hành:

> Bảo trì web-lab-01 ngày [ngày thực hành], 22:00–22:40 (Asia/Ho_Chi_Minh, UTC+07:00). Trang web lab có thể gián đoạn trong cửa sổ này do cập nhật hệ điều hành và khởi động lại. Vui lòng hoàn tất thao tác trước 22:00. Nhóm vận hành sẽ báo bắt đầu, báo hoàn tất hoặc cập nhật tình trạng chậm nhất lúc 22:25. Liên hệ người phụ trách lab qua kênh vận hành.

Đến 22:00, xác nhận người phụ trách đã cho phép bắt đầu rồi gửi thông báo bắt đầu trên cùng kênh. Nhắc các phiên terminal:

```bash
sudo wall "Bat dau bao tri web-lab-01. Luu cong viec va khong khoi chay tac vu dai. Cua so 22:00-22:40 UTC+07."
```

Không dùng kết quả chạy `wall` làm bằng chứng mọi người dùng website đã nhận thông báo.

### 6.5. Đối chiếu và cập nhật có kiểm soát

Trong cửa sổ bảo trì, khi không có trình quản lý gói khác đang hoạt động:

```bash
sudo apt update
```

Nếu có lỗi kho hoặc chỉ mục không tải được đầy đủ, dừng để xử lý nguyên nhân; không tiếp tục chỉ vì vẫn còn chỉ mục cũ.

Xem trước bằng mô phỏng, dùng cùng lựa chọn khi chạy thật:

```bash
sudo apt-get --simulate --with-new-pkgs upgrade
```

Mô phỏng giúp xem dự kiến thay đổi gói mà không cài đặt. Nó không kiểm thử hành vi ứng dụng, không chứng minh reboot thành công và không giữ nguyên trạng thái máy đến lần chạy thật. [apt-get(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html)

Nếu thay đổi vẫn được chấp thuận, chạy:

```bash
sudo apt-get --with-new-pkgs upgrade
```

Không dùng `-y` trong bài lab này. Đọc lại tóm tắt, dung lượng và các câu hỏi cấu hình trước khi xác nhận. `--with-new-pkgs` cho phép thêm phụ thuộc mới khi nâng cấp nhưng không biến thao tác này thành nâng cấp bản phát hành. Nếu có gói bị giữ lại hoặc cần thao tác khác, ghi riêng để đánh giá, không tự thêm `dist-upgrade` hay `autoremove` vào phạm vi.

Theo dõi đến khi giao dịch hoàn tất. Sau đó:

```bash
sudo dpkg --audit
sudo needrestart -r l
if [ -e /run/reboot-required ]; then
    echo "Can bo tri reboot"
else
    echo "Khong thay tin hieu reboot-required"
fi
```

Không kết luận “không có lỗi” chỉ từ một lệnh trả về bình thường. Đọc đầu ra APT/dpkg và kiểm tra lại dịch vụ. Với nhánh minh họa này, **giả định cập nhật hoàn tất trước 22:10 và có yêu cầu reboot**. Không tạo giả tệp `reboot-required` để ép nhánh.

### 6.6. Lên lịch reboot và biết cách hủy

Sau khi xác nhận giao dịch gói đã hoàn tất, không còn việc cần lưu và console sẵn sàng, tại khoảng 22:10 chạy:

```bash
sudo shutdown -r +5 "Bao tri web-lab-01: reboot sau 5 phut. Du kien kiem tra xong truoc 22:25 UTC+07."
sudo shutdown --show
```

`-r` yêu cầu reboot; `+5` là 5 phút kể từ lúc chạy, không tự đồng nghĩa chính xác 22:15 nếu bạn chạy trễ. Đọc thời điểm thực tế trả về. Không lên lịch lại nếu lệnh trước đã thành công.

Nếu cần hoãn **trước khi reboot bắt đầu**, dùng nhánh hủy sau, không chạy nó trong luồng thực hiện bình thường:

```bash
sudo shutdown -c "Hoan reboot web-lab-01; xem thong bao moi tren kenh van hanh."
sudo shutdown --show
```

Hủy phải đi cùng thông báo mới cho người dùng và hạn xử lý reboot còn tồn đọng. `shutdown -c` hủy lịch chờ, không đảo ngược một lần reboot đã diễn ra. Khi dùng lịch shutdown, hệ thống có thể chặn đăng nhập mới ở giai đoạn 5 phút cuối; hãy duy trì đường console. [shutdown, tài liệu systemd 255](https://www.freedesktop.org/software/systemd/man/255/shutdown.html)

Phiên SSH bị ngắt khi reboot là điều dự kiến, không phải bằng chứng máy đã phục hồi. Theo dõi console và kết nối lại bằng tài khoản quản trị khi máy sẵn sàng.

### 6.7. Nghiệm thu và đóng bảo trì

Sau khi vào lại máy:

```bash
date --iso-8601=seconds
uptime -s
uname -r
systemctl --failed --no-pager
systemctl is-active nginx
sudo nginx -t
curl --fail --show-error --silent --max-time 5 http://127.0.0.1/health.txt
sudo dpkg --audit
sudo needrestart -r l
sudo journalctl -b -p err --no-pager
```

Kiểm tra lại `/run/reboot-required` bằng đoạn lệnh ở mục 3. Đối chiếu lỗi với trước bảo trì, không xem mọi dòng lỗi cũ là lỗi mới do cập nhật. Nếu có cập nhật kernel, so sánh kernel đang chạy với kernel đã dự kiến khởi động; không chép cứng một số phiên bản kernel vì gói cập nhật thay đổi theo thời gian.

Từ máy quản trị khác, lặp lại phép thử HTTP:

```bash
curl --fail --show-error --silent --max-time 5 http://10.20.30.40/health.txt
```

**Tiêu chí tự đối chiếu của tình huống:**

- Vào lại được bằng SSH và còn đường console.
- Nginx hoạt động, kiểm tra cấu hình đạt.
- Trang kiểm tra trả HTTP 200 với đúng nội dung `linux-lab-ok` từ cả trong VM và máy quản trị.
- Không có gói cấu hình dở hoặc lỗi mới chưa giải thích làm ảnh hưởng dịch vụ.
- Yêu cầu reboot/restart đã được xử lý, hoặc có ngoại lệ được người phụ trách chấp nhận với hạn cụ thể.
- Ghi đủ giờ bắt đầu/kết thúc, kết quả cập nhật, kiểm tra và quyết định phục hồi nếu đã dùng.

Một trang kiểm tra tĩnh chỉ đủ cho **dịch vụ tĩnh của lab này**. Với ứng dụng thật, cần kiểm tra chức năng nghiệp vụ được chủ ứng dụng xác định; HTTP 200 của một trang đơn giản chưa chứng minh đăng nhập, ghi dữ liệu hay hàng đợi hoạt động.

Nếu đạt, gửi thông báo kết thúc với **giờ thực tế**, nêu web lab đã được kiểm tra truy cập và được phép dùng lại. Nếu không đạt trước 22:25, báo tình trạng, giữ hệ thống trong chế độ bảo trì và người phụ trách quyết định phục hồi theo phương án đã thử. Không gửi “hoàn tất” chỉ vì máy đã trả lời ping.

## 7. Các lỗi lập kế hoạch thường gặp

| Sai lầm | Cách sửa |
|---|---|
| Cập nhật gói ban ngày, chỉ đặt reboot vào ban đêm | Đánh giá cả restart dịch vụ trong lúc cài gói |
| Không ghi múi giờ | Ghi tên múi giờ và UTC offset, kiểm tra giờ hệ thống |
| Xóa tín hiệu reboot để hết cảnh báo | Xử lý nguyên nhân, không sửa dấu hiệu thay cho hành động |
| Coi snapshot là đủ cho mọi dữ liệu | Kiểm tra tính nhất quán, vị trí lưu và thử phục hồi |
| Chỉ kiểm tra SSH hoặc ping | Kiểm tra chức năng dịch vụ từ phía người dùng |
| Thêm dọn gói và đổi mạng vào cùng lần vá | Giữ phạm vi nhỏ, tách thay đổi độc lập |
| Không báo khi hoãn hoặc kéo dài | Nêu trạng thái thật và thời điểm cập nhật tiếp theo |

## 8. Checklist dùng trước khi bấm xác nhận

- [ ] Đúng máy, đúng quyền và đúng phạm vi thay đổi đã được duyệt.
- [ ] Có ngày giờ, múi giờ và thông báo tới các nhóm chịu ảnh hưởng.
- [ ] Đã xác minh backup, cách phục hồi và đường console.
- [ ] Có trạng thái trước thay đổi và phép thử từ ngoài máy.
- [ ] Đã kiểm tra lịch tự động và tránh giao dịch quản lý gói đồng thời.
- [ ] Hiểu lúc nào restart dịch vụ có thể xảy ra, có đủ thời gian reboot.
- [ ] Có mốc dừng và ngân sách phục hồi, không chỉ có mốc cài đặt.
- [ ] Chỉ thông báo hoàn tất sau khi dịch vụ đạt tiêu chí nghiệm thu.

**Nguyên tắc cốt lõi:** một lần bảo trì chỉ kết thúc khi thay đổi đã được xác nhận, tác động còn lại có người chịu trách nhiệm và người dùng biết tình trạng thực tế.

