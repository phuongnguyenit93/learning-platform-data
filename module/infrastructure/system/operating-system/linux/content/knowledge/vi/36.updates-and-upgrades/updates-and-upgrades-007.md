# Thiết lập đường nâng cấp LTS được hỗ trợ bằng update-manager-core

## Mục tiêu và giới hạn thực hành

Trong chương **Cập nhật và nâng cấp** của mô-đun **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn chuẩn bị công cụ, chọn chính sách LTS và xác minh đề nghị nâng cấp. Môi trường chuẩn là **máy ảo Ubuntu 24.04 LTS** có quyền `sudo`, dữ liệu thử nghiệm và console của hypervisor.

Sau bài học, bạn có thể:

- Phân biệt cập nhật gói với chuyển phiên bản Ubuntu.
- Giải thích quan hệ giữa `update-manager-core` và `ubuntu-release-upgrader-core`.
- Thiết lập `Prompt=lts`, kiểm tra lại cấu hình và đọc kết quả `do-release-upgrade -c`.
- Quyết định **chưa sẵn sàng**, **chưa có đề nghị** hoặc **đủ điều kiện lập kế hoạch** bằng bằng chứng.

**Điểm dừng của bài là kiểm tra và lập kế hoạch, không thực hiện nâng cấp phiên bản.** Không chạy `do-release-upgrade` thiếu tùy chọn `-c`. Các lệnh thay đổi gói hoặc cấu hình bên dưới chỉ dùng trên VM lab được phép sửa; không áp dụng lên máy đang phục vụ công việc. Không có lệnh nào trong bài đã được chạy thay cho người học.

Ubuntu 26.04 LTS chỉ là **ví dụ đích kế tiếp** của lab 24.04. Không suy ra rằng mọi máy 24.04 đều đã được phép nâng cấp tại thời điểm bạn đọc bài.

## 1. Hiểu đúng “đường nâng cấp được hỗ trợ”

### 1.1. Ba thao tác khác nhau

| Thao tác | Ý nghĩa | Bằng chứng nên kiểm tra |
|---|---|---|
| Làm mới chỉ mục APT | Lấy thông tin gói từ nguồn đang cấu hình | Lỗi mirror, chữ ký, DNS |
| Cập nhật gói trong bản hiện tại | Thay phiên bản gói, có thể gồm kernel | Gói thay đổi và yêu cầu khởi động lại |
| Nâng cấp bản phát hành | Chuyển sang một phiên bản Ubuntu khác | Bản nguồn, bản đích và đề nghị của release upgrader |

Tên `dist-upgrade` không có nghĩa tự chuyển Ubuntu 24.04 sang 26.04. Với nguồn APT vẫn thuộc bản hiện tại, nó giải quyết cập nhật gói trong bản đó và có thể gỡ gói để giải quyết phụ thuộc. `snap refresh` cũng không phải công cụ chuyển phiên bản hệ điều hành. Xem phân biệt cập nhật gói và bản phát hành trong [hướng dẫn quản lý phần mềm của Ubuntu](https://ubuntu.com/os/docs/latest/tutorial/learn-the-command-line/managing-software/).

### 1.2. Hai cổng quyết định

Theo [hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/), LTS chuyển trực tiếp sang **LTS kế tiếp**, không bỏ qua một LTS. Đề nghị LTS thông thường chỉ mở sau bản điểm đầu tiên; không lấy ngày phát hành ISO làm bằng chứng đủ điều kiện.

Với máy nguồn 24.04, sơ đồ khái niệm là:

```text
Ubuntu 24.04 LTS
       |
       +-- Không có đề nghị được hỗ trợ --> Giữ 24.04, kiểm tra nguyên nhân
       |
       +-- Có đề nghị LTS kế tiếp
                |
                +-- Precheck chưa đạt --> Chưa lập lịch thực hiện
                |
                +-- Precheck đạt --> Lập kế hoạch, dừng bài tại đây
```

Hai cổng độc lập:

1. **Cổng đường nâng cấp:** máy cục bộ, với cấu hình LTS đúng, nhận được đề nghị phù hợp từ công cụ chuẩn.
2. **Cổng vận hành:** ứng dụng, tài nguyên và phương án phục hồi đáp ứng yêu cầu của chính máy đó.

Một máy có đề nghị mới nhưng chưa có bản sao dữ liệu có thể phục hồi vẫn chưa sẵn sàng. Ngược lại, chuẩn bị đầy đủ không tạo ra quyền ép một đường nâng cấp chưa được mở.

[Tóm tắt 26.04 cho người dùng LTS](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/) mô tả thay đổi tích lũy từ 24.04. Đây là nguồn đánh giá tương thích, không phải xác nhận đề nghị trên máy của bạn. Không cần đi qua các bản interim chỉ để nhận những thay đổi đó.

## 2. Thành phần cần biết

| Thành phần | Vai trò trong bài |
|---|---|
| `update-manager-core` | Thành phần lõi hỗ trợ quản lý cập nhật; là gói được cài trong quy trình chuẩn bị này |
| `ubuntu-release-upgrader-core` | Cung cấp công cụ dòng lệnh nâng cấp bản phát hành |
| `do-release-upgrade` | Lệnh kiểm tra hoặc thực hiện chuyển bản; bài chỉ dùng chế độ kiểm tra |
| `/etc/update-manager/release-upgrades` | Chứa chính sách `Prompt` |
| `/etc/update-manager/meta-release` | Cấu hình nguồn metadata phát hành; không sửa để ép xuất hiện đích |

Trên Ubuntu 24.04, `update-manager-core` phụ thuộc vào `ubuntu-release-upgrader-core`. File `/usr/bin/do-release-upgrade` và cấu hình `release-upgrades` thuộc gói thứ hai. Vì vậy, không kết luận chỉ từ tên gói rằng mọi chức năng đều do `update-manager-core` trực tiếp cung cấp. Tham khảo [phụ thuộc của update-manager-core](https://packages.ubuntu.com/noble/update-manager-core) và [danh sách file ubuntu-release-upgrader-core](https://packages.ubuntu.com/noble/all/ubuntu-release-upgrader-core/filelist).

Quy trình này dành cho Ubuntu. Không áp dụng tên gói và file cấu hình này như quy tắc chung cho Debian, Fedora hoặc mọi bản phân phối dùng kernel Linux.

## 3. Nhận diện máy nguồn trước khi sửa

Các lệnh sau chỉ thu thập thông tin:

```bash
cat /etc/os-release
uname -r
dpkg --print-architecture
dpkg-query -W -f='${Package}\t${Status}\t${Version}\n' \
  update-manager-core ubuntu-release-upgrader-core
command -v do-release-upgrade
```

Cần đọc được `ID=ubuntu`, phiên bản thuộc nhánh 24.04 và kiến trúc đang sử dụng. Không nhầm phiên bản kernel từ `uname -r` với phiên bản Ubuntu. Kernel có thể thay đổi trong cùng một LTS.

Nếu `dpkg-query` báo chưa tìm thấy gói, ghi nhận đó là trạng thái thiếu công cụ, không phải bằng chứng hệ điều hành không hỗ trợ nâng cấp. Nếu máy nguồn khác 24.04 hoặc không phải Ubuntu, dừng phần lab này và xác định lại quy trình thích hợp.

Đầu ra minh họa, không phải kết quả trên máy của bạn:

```text
ID=ubuntu
VERSION_ID="24.04"
VERSION_CODENAME=noble
```

Ghi lại bản nguồn, kernel, kiến trúc và thời điểm kiểm tra. Với máy chủ từ xa, xác nhận có console ngoài phiên SSH trước khi lập bất kỳ kế hoạch chuyển bản nào.

## 4. Chuẩn bị công cụ trên VM lab

### 4.1. Quan sát ứng viên trước khi cài

```bash
apt-cache policy update-manager-core ubuntu-release-upgrader-core
sudo apt-get -s install update-manager-core
```

`apt-cache policy` giúp xem bản đã cài, ứng viên và nguồn. Tùy chọn `-s` của APT mô phỏng thay đổi gói. Kiểm tra danh sách cài mới, nâng cấp và gỡ bỏ; mô phỏng không thay thế việc đọc kết quả khi chạy thật. Tài liệu tùy chọn nằm trong [apt-get(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Không có ứng viên có thể do chỉ mục cũ hoặc nguồn lỗi. Không tải một script nâng cấp không rõ nguồn để bù cho lỗi APT.

### 4.2. Cài công cụ, không chuyển bản Ubuntu

**Các lệnh này thay đổi VM lab.** Chỉ dùng khi bạn có quyền quản trị VM và đã chấp nhận kế hoạch gói. Chạy từng lệnh, đọc kết quả trước khi tiếp tục:

```bash
sudo apt update
sudo apt install update-manager-core
```

Không dùng `-y` trong bài. Nếu `apt update` báo lỗi tải chỉ mục, chữ ký hoặc kho không phù hợp, dừng và xử lý lỗi trước khi cài. Nếu đã có gói, APT có thể giữ nguyên hoặc đề nghị cập nhật; vẫn phải xem thay đổi.

Kiểm tra lại:

```bash
dpkg-query -W -f='${Package}\t${Status}\t${Version}\n' \
  update-manager-core ubuntu-release-upgrader-core
command -v do-release-upgrade
do-release-upgrade --help
```

Mong đợi trạng thái gói `install ok installed` và đường dẫn lệnh có thật. Đọc trợ giúp của phiên bản đang cài để xác nhận tùy chọn `-c`; không chạy lệnh nâng cấp chỉ để “thử xem”.

## 5. Chọn chính sách chỉ nhận LTS

### 5.1. Đọc cấu hình hiện tại

```bash
cat /etc/update-manager/release-upgrades
```

| Giá trị | Cách hiểu |
|---|---|
| `Prompt=lts` | Theo dõi đề nghị LTS |
| `Prompt=normal` | Cho phép theo dõi cả bản interim; không phù hợp mục tiêu chỉ LTS |
| `Prompt=never` | Không đề nghị nâng cấp bản phát hành |

Ubuntu hướng dẫn chọn `Prompt=lts` để ngừng nhận đề nghị interim trong [tài liệu chuyển chính sách LTS/interim](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/switch-between-an-lts-and-interim-release/). Thay đổi này không cài hệ điều hành mới, không đổi nguồn APT và không tắt cập nhật bảo mật trong bản hiện tại.

### 5.2. Sao lưu rồi sửa đúng khóa

**Bước này thay đổi một file cấu hình trên VM lab.** Tạo bản sao với tên riêng, sau đó mở bằng trình soạn thảo:

```bash
sudo cp -a /etc/update-manager/release-upgrades \
  "/etc/update-manager/release-upgrades.bak.$(date +%Y%m%d-%H%M%S)"
sudoedit /etc/update-manager/release-upgrades
```

Nếu lệnh sao lưu thất bại, không tiếp tục sửa. Trong file hiện có, giữ các chú thích và sửa giá trị `Prompt` đang hoạt động. Phần cấu hình liên quan phải có dạng:

```ini
[DEFAULT]
Prompt=lts
```

Không nối thêm một khóa mới xuống cuối file khi khóa cũ vẫn còn. Không đặt dấu `#` trước khóa cần dùng. Nếu file thiếu section hoặc có nhiều khóa mâu thuẫn, khôi phục cấu trúc hợp lệ thay vì đoán giá trị nào được chọn.

Xác minh sau khi lưu:

```bash
grep -nE '^[[:space:]]*(\[DEFAULT\]|Prompt[[:space:]]*=)' \
  /etc/update-manager/release-upgrades
```

Đọc toàn file nếu kết quả bất thường. Kết quả cần thể hiện section `[DEFAULT]` và **một** khóa `Prompt=lts` đang hoạt động. Không cần reboot chỉ vì đổi chính sách này.

Bản sao trên cùng ổ đĩa giúp hoàn tác cấu hình, nhưng không phải bản sao lưu hệ thống phục vụ phục hồi sau nâng cấp. Hai mục đích này phải tách biệt.

## 6. Bộ kiểm tra trước khi coi máy là sẵn sàng

Bảng dưới đây là checklist vận hành của lab. Một dòng chưa rõ thì đánh dấu **chưa đạt**, không coi việc chưa thấy lỗi là đã kiểm chứng.

| Nhóm | Bằng chứng cần có | Điều kiện dừng |
|---|---|---|
| Dữ liệu | Bản sao độc lập và thử khôi phục dữ liệu mẫu | Chỉ có snapshot nhưng chưa biết khôi phục dữ liệu ứng dụng |
| Truy cập | Console VM, tài khoản quản trị và thông tin phục hồi | Chỉ còn một phiên SSH không có đường dự phòng |
| Gói | Không có giao dịch dở dang; giải thích được các gói giữ lại | Lỗi phụ thuộc hoặc hold quan trọng chưa xử lý |
| Dung lượng | Kiểm tra các filesystem liên quan và inode | `/boot`, root hoặc vùng tải gói gần đầy |
| Tương thích | Đọc release notes của đích, kiểm thử ứng dụng trên bản sao | Driver, module DKMS hoặc dịch vụ chưa được xác nhận |
| Mạng | DNS, proxy và đường đến nguồn cập nhật hoạt động | Lỗi chứng chỉ hoặc mạng chưa giải thích được |
| Vận hành | Người chịu trách nhiệm, thời gian bảo trì, tiêu chí phục hồi | Chưa biết ai quyết định dừng hoặc phục hồi |

Một số phép quan sát hữu ích:

```bash
sudo dpkg --audit
apt-mark showhold
apt list --upgradable
df -h / /boot /var
df -i / /boot /var
systemctl --failed
test -e /run/reboot-required && echo "Can khoi dong lai"
```

- `dpkg --audit` kiểm tra trạng thái cơ sở dữ liệu gói; xem [dpkg(1)](https://manpages.ubuntu.com/manpages/noble/man1/dpkg.1.html). Không có đầu ra không chứng minh ứng dụng hoạt động đúng.
- Không bỏ hold hàng loạt. Trước tiên xác định ai đặt hold và vì sao.
- Nếu các đường dẫn nằm cùng filesystem, không cộng dung lượng trống của chúng như ba ổ độc lập.
- Lệnh `test` không in gì khi file không tồn tại; đây không phải xác nhận mọi điều kiện đều đạt.
- Ghi nhận unit lỗi hiện có để không nhầm với lỗi xuất hiện sau một thay đổi khác.

Theo [checklist của Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/), bản nguồn cần cập nhật đầy đủ; gói cập nhật theo giai đoạn cũng có thể cản nâng cấp, và máy có thể cần reboot. Bài này chỉ ghi nhận việc còn phải làm, không chạy cập nhật toàn hệ thống hoặc reboot. Hoàn thành công việc đó bằng quy trình bảo trì riêng rồi kiểm tra lại.

### 6.1. Kiểm kê nguồn ngoài Ubuntu

Quan sát cả định dạng nguồn truyền thống và deb822:

```bash
grep -RnsE '^[[:space:]]*(deb |deb-src |Types:|URIs:|Suites:|Enabled:)' \
  /etc/apt/sources.list /etc/apt/sources.list.d 2>/dev/null
```

Đây là kiểm kê, không phải lệnh sửa. Máy không có `/etc/apt/sources.list` vẫn có thể dùng file `.sources`. Không công khai đầu ra nếu URL chứa thông tin nội bộ hoặc thông tin xác thực.

Lập danh sách PPA, agent giám sát, phần mềm sao lưu, driver và kho nhà cung cấp. Với từng mục, cần biết gói nào đang dùng, đích có được nhà cung cấp hỗ trợ không và có thể thử trên bản sao hay không. Không đổi hàng loạt `noble` thành codename của đích trong file APT.

### 6.2. Đọc release notes theo workload

Nếu ví dụ đích là 26.04, hãy mở [tóm tắt dành cho người dùng LTS](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/) và tìm đúng thành phần đang chạy: mạng, kernel, cơ sở dữ liệu, thư mục, máy ảo hoặc desktop. Trang này cũng dẫn tới phần thay đổi chi tiết và known issues.

Ví dụ đánh giá của lab: một máy chạy dịch vụ thư không thể được duyệt chỉ vì desktop và SSH vẫn hoạt động. Bằng chứng thích hợp phải gồm cấu hình dịch vụ, gửi/nhận thử và phục hồi dữ liệu trên bản sao. Không lấy số lượng gói cập nhật thành công thay cho kiểm thử nghiệp vụ.

## 7. Kiểm tra đề nghị bằng chế độ chỉ kiểm tra

Sau khi xác minh công cụ và chính sách, lệnh kiểm tra là:

```bash
sudo do-release-upgrade -c
```

`-c` tương ứng `--check-dist-upgrade-only`: kiểm tra có bản phát hành mới và báo kết quả, không bắt đầu chuyển bản. Nó có thể truy cập mạng và cập nhật dữ liệu kiểm tra cục bộ; không phải phép thử hoàn toàn ngoại tuyến. Xem tùy chọn của [do-release-upgrade(8)](https://manpages.ubuntu.com/manpages/noble/man8/do-release-upgrade.8.html).

**Không bỏ `-c` và không nối lệnh thực hiện nâng cấp phía sau.** Đây cũng không phải dry-run đầy đủ của một giao dịch nâng cấp: nó không chứng minh mọi phụ thuộc, dịch vụ và dữ liệu sẽ chuyển thành công.

### 7.1. Cách đọc ba nhóm kết quả

| Quan sát | Kết luận cho phép | Việc tiếp theo |
|---|---|---|
| Có đề nghị LTS kế tiếp, đúng đích dự kiến | Cổng đề nghị có bằng chứng | Đối chiếu toàn bộ precheck; chỉ lập kế hoạch |
| `No new release found` | Lần kiểm tra này không tìm thấy đề nghị | Kiểm tra bản nguồn, chính sách, kết nối và thông báo chính thức |
| Lỗi mạng, chứng chỉ, metadata hoặc cấu hình | Chưa kiểm tra thành công | Sửa nguyên nhân cụ thể rồi kiểm tra lại |

Không chuyển thông báo “không tìm thấy bản mới” thành “máy lỗi” hoặc “đích chưa phát hành”. Hai kết luận đó cần bằng chứng khác. Một phiên bản tồn tại trên website cũng không chứng minh đề nghị đang mở cho máy này.

Nếu đề nghị là bản interim, dừng: mục tiêu bài là LTS, nên cần kiểm tra lại `Prompt`, bản nguồn và công cụ. Nếu đích không trùng kế hoạch đã đánh giá, không tự đổi kế hoạch chỉ để tiếp tục.

### 7.2. Khi chưa có đề nghị

Kiểm tra theo thứ tự:

1. Có đúng Ubuntu 24.04 và đúng máy lab không?
2. `Prompt=lts` có được lưu ở đúng file, đúng section không?
3. Công cụ có được cài từ nguồn Ubuntu phù hợp không?
4. Lần kiểm tra có lỗi DNS, proxy, TLS hoặc đồng hồ hệ thống không?
5. Có thông báo chính thức về trạng thái mở hoặc tạm dừng đường nâng cấp không?

Nếu không có lỗi cục bộ và chưa có đề nghị, giữ 24.04, tiếp tục bảo trì bản hiện tại và kiểm tra lại sau. Không sửa metadata phát hành, không sử dụng tùy chọn `-d` hoặc `--proposed` để vượt cổng. Việc đổi `Prompt=normal` cũng không phải cách sửa một đường LTS chưa mở.

## 8. Biên bản quyết định mẫu

Biên bản dưới đây là **mẫu điền**, không phải xác nhận máy đã đạt:

```text
May lab:
Thoi diem kiem tra:
Ban nguon / codename / kien truc:
Phien ban hai goi cong cu:
Chinh sach Prompt:
Ket qua kiem tra -c:
Dich duoc de nghi (neu co):

Backup va thu khoi phuc: DAT / CHUA DAT
Console va tai khoan phuc hoi: DAT / CHUA DAT
Trang thai goi va cap nhat ban nguon: DAT / CHUA DAT
Dung luong va inode: DAT / CHUA DAT
Tuong thich workload, driver, kho ngoai: DAT / CHUA DAT

Quyet dinh:
- CHUA KIEM TRA THANH CONG
- CHUA CO DE NGHI DUOC HO TRO
- CO DE NGHI NHUNG CHUA SAN SANG
- DU DIEU KIEN LAP KE HOACH, KHONG THUC HIEN TRONG BAI

Bang chung / viec con thieu:
```

Nếu thay đổi chính sách nhầm, có thể sửa lại giá trị cũ hoặc phục hồi đúng bản sao cấu hình đã tạo. Cách hoàn tác đó chỉ áp dụng cho file chính sách; không thể dùng nó để hạ phiên bản hệ điều hành đã nâng cấp. Phục hồi hệ thống là một kế hoạch riêng cần được thử trước.

## 9. Bài tập tự kiểm tra

### Đề bài

Ba tình huống độc lập, không cộng dồn dữ kiện:

1. **VM A:** Ubuntu 24.04, hai gói công cụ đã cài, `Prompt=normal`, chưa chạy kiểm tra. Hãy nêu thay đổi tối thiểu và bằng chứng cần thu.
2. **VM B:** Ubuntu 24.04, `Prompt=lts`, kiểm tra `-c` trả về `No new release found`. Người học đề xuất đổi nguồn APT sang đích 26.04. Hãy đánh giá.
3. **VM C:** Ubuntu 24.04 nhận đề nghị 26.04 LTS qua kiểm tra chuẩn, nhưng chưa thử phục hồi backup và module driver ngoài Ubuntu chưa được xác nhận. Có đủ điều kiện lập kế hoạch thực hiện chưa?

Với mỗi VM, ghi quyết định và bước tiếp theo. Không chạy nâng cấp để trả lời.

### Tự đối chiếu

1. **A:** Sao lưu file, sửa khóa đang hoạt động thành `Prompt=lts`, đọc lại để xác nhận chỉ có một khóa hợp lệ rồi dùng `-c`. Cài đủ công cụ không đồng nghĩa chính sách đã đúng.
2. **B:** Không đổi codename nguồn và không ép nâng cấp. Xác minh lỗi cục bộ, cấu hình và tình trạng đề nghị chính thức. Chưa có đề nghị thì giữ bản nguồn.
3. **C:** Chưa sẵn sàng. Đề nghị đúng mới đáp ứng cổng đường nâng cấp; cần thử phục hồi và kiểm thử driver/workload trước. Sau khi mọi precheck đạt, bài vẫn dừng ở biên bản và kế hoạch.

## Kết luận

Thiết lập đường LTS gồm ba bằng chứng: **công cụ đúng, chính sách đúng và đề nghị cục bộ phù hợp**. Quyết định tiếp theo còn phụ thuộc khả năng vận hành và phục hồi của máy. Hoàn thành bài nghĩa là xác minh được các bằng chứng đó, không phải đưa máy lab lên phiên bản mới.

