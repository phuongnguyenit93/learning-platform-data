# Kiểm kê phần mềm, PPA, driver và ứng dụng trước khi nâng cấp

## 1. Mục tiêu và phạm vi

Trước một lần nâng cấp bản phát hành Linux, câu hỏi quan trọng không chỉ là “máy đã cài những gói nào?” mà còn là “những công việc nào phải tiếp tục chạy, nhờ các thành phần nào, và có bằng chứng gì rằng chúng sẽ chạy trên bản đích?”.

Trong phạm vi quản trị hệ điều hành Linux, bài này dùng **Ubuntu 24.04 LTS, tên mã `noble`**, làm máy nguồn để thực hành kiểm kê. Chưa chọn một bản đích cụ thể và không thực hiện nâng cấp hệ điều hành, cài driver, gỡ gói hay thay cấu hình kho phần mềm. Nếu máy thực tế đang chạy bản khác, phải ghi đúng bản đó, không sửa tên mã thành `noble` để làm giống ví dụ.

Sau bài học, người học có thể:

- Lập danh sách gói Debian đã cài, gói đánh dấu cài thủ công, gói bị giữ và kiến trúc bổ sung.
- Đọc cả nguồn APT kiểu `.list` lẫn Deb822 `.sources`, nhận diện PPA và các kho bên thứ ba cần xác minh.
- Phân biệt driver đã cài, module đang nạp và khả năng hỗ trợ một kernel khác.
- Kiểm kê Snap và ứng dụng không do APT quản lý.
- Biến danh sách kỹ thuật thành quyết định “đủ điều kiện chuẩn bị nâng cấp” hoặc “còn điểm chặn”, kèm kế hoạch kiểm thử.

**Sản phẩm cần có:** một bộ báo cáo có thời điểm thu thập, một bảng ứng dụng quan trọng và một danh sách rủi ro có người xử lý. Đây là hồ sơ hiện trạng, không phải bản sao lưu có thể khôi phục toàn bộ máy.

## 2. Kiểm kê phải có nhiều lớp

Một phần mềm người dùng nhìn thấy có thể liên quan đến nhiều thành phần: gói ứng dụng, thư viện, plugin, dịch vụ nền, driver, cấu hình và dữ liệu.

| Lớp kiểm kê | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Hệ điều hành và kernel | Máy nguồn thực sự chạy gì? | Bản Ubuntu, kiến trúc, kernel đang chạy |
| Gói Debian | Thành phần nào đã được dpkg ghi nhận? | SSH server, thư viện, gói driver |
| Nguồn APT và chính sách | APT đang được phép chọn gói ở đâu? | Kho Ubuntu, PPA, pin, hold |
| Driver và phần cứng | Chức năng phần cứng phụ thuộc gì? | Wi-Fi, GPU, bộ điều khiển lưu trữ, module DKMS |
| Kênh ứng dụng khác | Có thứ gì nằm ngoài danh sách Debian? | Snap, AppImage, chương trình trong `/opt` |
| Công việc thực tế | Mất thành phần nào sẽ làm gián đoạn công việc? | VPN để quản trị từ xa, hệ thống báo cáo, máy ảo |

Không gộp các khái niệm sau:

- **Đã cài** không có nghĩa là đang được sử dụng.
- **Dịch vụ đang chạy** không có nghĩa là chức năng của nó hoạt động đúng.
- **Nguồn còn cấu hình** không chứng minh mọi gói từ nguồn đó tương thích với bản đích.
- **Không thấy lỗi hiện tại** không chứng minh nâng cấp sẽ thành công.
- **Có danh sách gói** không có nghĩa là đã có dữ liệu, giấy phép hoặc cấu hình để dựng lại ứng dụng.

## 3. Chuẩn bị một thư mục báo cáo an toàn

Ví dụ thực hành dùng Bash trên một máy Ubuntu 24.04 LTS đang khởi động bình thường. Những lệnh thu thập bên dưới chỉ đọc hiện trạng và ghi báo cáo vào thư mục riêng trong `$HOME`. Các công cụ tùy chọn chỉ chạy nếu đã có; không cài thêm công cụ hoặc thay driver chỉ để hoàn thành bài.

Chạy các khối trong **cùng một phiên Bash** để giữ biến `audit`:

~~~bash
umask 077
audit="$(mktemp -d "$HOME/pre-upgrade-audit-XXXXXXXX")"
printf 'Thu muc bao cao: %s\n' "$audit"

date -Is > "$audit/collected-at.txt"
cat /etc/os-release > "$audit/os-release.txt"
uname -r > "$audit/running-kernel.txt"
dpkg --print-architecture > "$audit/native-architecture.txt"
dpkg --print-foreign-architectures > "$audit/foreign-architectures.txt"
~~~

Nếu `mktemp` báo lỗi, dừng và khắc phục trước khi chạy các khối tiếp theo. `umask 077` giới hạn quyền mặc định của những tệp mới trong phiên shell này; nó không mã hóa dữ liệu.

Đọc `os-release.txt` để xác nhận `VERSION_ID` và `VERSION_CODENAME`. Ghi riêng kernel đang chạy vì máy có thể đã cài một kernel mới nhưng chưa khởi động vào nó. Không giả định mọi máy Ubuntu 24.04 đều chạy cùng một phiên bản kernel.

**Bảo vệ báo cáo:** tên máy, danh sách phần mềm bảo mật, URL kho nội bộ và thông tin dịch vụ có thể nhạy cảm. Một URI nguồn cũng có thể chứa thông tin đăng nhập. Không tải nguyên bộ báo cáo lên nơi công khai; tạo bản đã che thông tin nhạy cảm khi cần chia sẻ. Bài không yêu cầu đọc các tệp mật khẩu của APT hoặc thu thập khóa riêng.

## 4. Kiểm kê gói Debian, trạng thái và chủ đích cài đặt

### 4.1. Lấy danh sách có trạng thái rõ ràng

Dùng định dạng xuất tường minh thay vì lấy ảnh màn hình hoặc phân tích bảng phụ thuộc chiều rộng cửa sổ:

~~~bash
LC_ALL=C dpkg-query -W \
  -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Status}\n' \
  > "$audit/dpkg-state.tsv"

awk -F '\t' '$4 == "installed"' "$audit/dpkg-state.tsv" \
  > "$audit/installed-debs.tsv"

dpkg --audit > "$audit/dpkg-audit.txt"
~~~

Các cột của tệp TSV lần lượt là tên gói, phiên bản, kiến trúc và trạng thái. `binary:Package` có thể bao gồm hậu tố kiến trúc để phân biệt các gói cùng tên.

Cần giữ cả `dpkg-state.tsv` và bản đã lọc:

- `installed-debs.tsv` trả lời “gói nào đang ở trạng thái installed?”.
- Bản đầy đủ giữ lại những trạng thái cần xem xét như `config-files`, `unpacked` hoặc `half-configured`.
- `config-files` thường chỉ ra phần cấu hình còn lại sau khi gỡ gói; không được đếm thành một ứng dụng đang cài.
- Tệp `dpkg-audit.txt` có cảnh báo thì phải điều tra trước khi tiến tới nâng cấp. Không chạy một chuỗi lệnh sửa tự động khi chưa hiểu gói nào đang dở dang.

Cú pháp truy vấn và trường định dạng được mô tả trong [dpkg-query của Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man1/dpkg-query.1.html); cách xử lý cơ sở dữ liệu gói và `--audit` nằm trong [dpkg của Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man1/dpkg.1.html).

### 4.2. Ghi dấu manual và hold

~~~bash
apt-mark showmanual | LC_ALL=C sort > "$audit/apt-manual.txt"
apt-mark showhold | LC_ALL=C sort > "$audit/apt-holds.txt"
~~~

`manual` là dấu quản lý phụ thuộc, không phải nhật ký “do chính người dùng bấm cài”. Danh sách có thể chứa metapackage hoặc thành phần đã được trình cài đặt đánh dấu. Nó giúp xác định ý định cài đặt, nhưng không thay thế danh sách gói đầy đủ.

`hold` cho biết những gói đã bị giữ không tự động thay đổi theo cách thông thường. Với mỗi gói bị giữ, ghi người đặt, lý do, phụ thuộc liên quan và điều kiện bỏ giữ. Không tự bỏ toàn bộ hold để buộc quá trình nâng cấp đi tiếp. Xem định nghĩa các dấu trong [apt-mark của Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man8/apt-mark.8.html).

Kiến trúc bổ sung cũng phải được đánh giá. Ví dụ, một máy `amd64` có thể đang dùng thư viện `i386` cho một ứng dụng cụ thể. Không xóa kiến trúc hoặc gói tương ứng chỉ vì thấy chúng khác kiến trúc chính.

### 4.3. Danh sách không phải lệnh phục hồi

Không đem toàn bộ tệp tên gói trên bản cũ đưa thẳng vào `apt install` trên bản mới:

- Tên gói có thể đổi, bị thay thế hoặc không còn.
- Phiên bản ghi lại có thể không còn trong kho.
- Bộ thư viện cũ có thể không phù hợp với bản mới.
- Danh sách không chứa dữ liệu ứng dụng, bí mật, cấu hình tự sửa hay trình cài đặt ngoài APT.

Hồ sơ kiểm kê là đầu vào cho kế hoạch phục hồi đã thử nghiệm, không phải cam kết rằng chỉ cần cài lại các tên gói là máy sẽ trở lại như cũ.

## 5. Kiểm kê nguồn APT, PPA, pin và nguồn của gói

### 5.1. Phải đọc cả hai định dạng nguồn

Ubuntu 24.04 chuyển cấu hình nguồn Ubuntu mặc định sang `/etc/apt/sources.list.d/ubuntu.sources` theo Deb822. Máy đã nâng cấp hoặc tùy biến vẫn có thể có nguồn kiểu cũ. Chỉ đọc `/etc/apt/sources.list` hoặc chỉ tìm các dòng bắt đầu bằng `deb` sẽ bỏ sót nguồn. Thay đổi này được ghi trong [release notes Ubuntu 24.04 LTS](https://documentation.ubuntu.com/release-notes/24.04/).

Thu thập nội dung và tên tệp, không sửa chúng:

~~~bash
{
  if [ -f /etc/apt/sources.list ]; then
    printf '\n### %s\n' /etc/apt/sources.list
    cat /etc/apt/sources.list
  fi

  for f in /etc/apt/sources.list.d/*.list \
           /etc/apt/sources.list.d/*.sources; do
    [ -f "$f" ] || continue
    printf '\n### %s\n' "$f"
    cat "$f"
  done
} > "$audit/apt-sources.txt"

{
  for f in /etc/apt/preferences /etc/apt/preferences.d/*; do
    [ -f "$f" ] || continue
    printf '\n### %s\n' "$f"
    cat "$f"
  done
} > "$audit/apt-preferences.txt"

apt-cache policy > "$audit/apt-policy.txt"
~~~

Nếu xuất hiện `Permission denied`, báo cáo bị thiếu dữ liệu; ghi rõ tệp chưa đọc được và xử lý quyền theo quy trình của hệ thống. Không coi một tệp báo cáo rỗng do lỗi là bằng chứng rằng không có nguồn hoặc pin.

Với mỗi nguồn, lập một dòng trong bảng:

| Trường | Nội dung cần ghi |
|---|---|
| Tệp và mục nguồn | Đường dẫn chính xác; một tệp có thể chứa nhiều mục |
| Nhà cung cấp | Ubuntu, PPA cụ thể, hãng phần mềm hoặc kho nội bộ |
| Địa chỉ và suite | URI; tên mã hoặc suite mà nguồn công bố |
| Thành phần và kiến trúc | Ví dụ `main`, giới hạn `Architectures` nếu có |
| Xác thực | `Signed-By` hoặc cơ chế hiện có; vị trí khóa công khai liên quan |
| Trạng thái | Đang bật hay bị vô hiệu hóa |
| Vai trò | Cung cấp ứng dụng nào, có thay thư viện/driver nền hay không |
| Bằng chứng bản đích | Tài liệu hỗ trợ, ngày kiểm tra, gói/kiến trúc đã xác minh |

Ở định dạng `.list`, mục nguồn thường là một dòng `deb ...`; dòng được chú thích không hoạt động. Với Deb822 `.sources`, đọc cả khối gồm `Types`, `URIs`, `Suites`, `Components` và các tùy chọn liên quan. `Enabled: no` vô hiệu hóa khối; thiếu trường này không có nghĩa là nguồn bị tắt. Xem quy tắc định dạng trong [sources.list của APT trên Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man5/sources.list.5.html).

Một PPA có thể dùng miền `ppa.launchpadcontent.net`, nhưng không phân loại độ tin cậy chỉ bằng chuỗi miền. Cần xác định chủ sở hữu và mục đích thực tế. Kho Ubuntu dùng mirror cũng không nhất thiết mang địa chỉ `archive.ubuntu.com`.

### 5.2. Phân biệt nguồn đang cấu hình với xuất xứ lịch sử

Đối với gói quan trọng, xem chính sách chọn phiên bản:

~~~bash
apt-cache policy openssh-server
~~~

Chọn thêm các tên gói thực tế trong `installed-debs.tsv` để kiểm tra. Không giả định máy nào cũng có cùng metapackage kernel hoặc cùng ứng dụng.

Đọc ba nhóm thông tin:

1. **Installed:** phiên bản dpkg đang ghi nhận đã cài.
2. **Candidate:** phiên bản APT sẽ ưu tiên theo các chỉ mục và chính sách hiện có.
3. **Version table:** các phiên bản còn được chỉ mục biết đến, nguồn và mức ưu tiên của chúng.

`apt-cache` dùng metadata cục bộ, có thể đã cũ. Nó không kiểm tra danh mục của một bản đích chưa được cấu hình. `policy` cũng không phải nhật ký chứng minh duy nhất nguồn đã từng cài gói. Khi cùng phiên bản có ở nhiều kho, hoặc kho cũ đã bị bỏ, phải kết hợp hồ sơ cài đặt và bằng chứng của nhà cung cấp. Xem [tài liệu apt-cache của dự án APT](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Dấu hiệu cần điều tra: phiên bản đã cài chỉ xuất hiện ở `/var/lib/dpkg/status` nhưng không thấy trong các kho đang có. Đây có thể là gói `.deb` cài tay, phiên bản cũ không còn được công bố hoặc gói từ nguồn đã tắt; chưa đủ để kết luận gói độc hại hay tự động gỡ nó.

Khi cần làm mới dữ liệu, `sudo apt update` cập nhật chỉ mục và tạo lưu lượng mạng, không phải lệnh chỉ đọc. Chỉ thực hiện sau khi kiểm tra nguồn và theo kế hoạch vận hành; lưu lỗi chữ ký, thiếu Release hoặc lỗi suite nếu có. Không bỏ qua lỗi xác thực để làm báo cáo trông “sạch”.

### 5.3. PPA là điểm phải có quyết định, không phải thứ cứ bật lại

Canonical lưu ý kho bên thứ ba có thể xung đột với hệ thống khi nâng cấp. Việc kho có gói cho bản nguồn không chứng minh nó hỗ trợ bản đích. Xem [giải thích về kho bên thứ ba của Ubuntu](https://ubuntu.com/server/docs/explanation/software/third-party-repository-usage/).

Với từng PPA hoặc kho ngoài, chọn một hướng có căn cứ:

- Giữ trong hồ sơ, nhưng chờ nhà cung cấp xác nhận bản đích.
- Thay ứng dụng bằng gói chính thức hoặc kênh khác, sau khi thử dữ liệu và tính năng.
- Gỡ ứng dụng không còn dùng theo một công việc riêng đã được duyệt.
- Hoãn nâng cấp nếu ứng dụng thiết yếu chưa có phương án.

Trình nâng cấp bản phát hành vô hiệu hóa các kho bên thứ ba/PPA trong quá trình nâng cấp. **Tắt nguồn không đồng nghĩa gỡ hoặc hạ phiên bản các gói đã cài từ nguồn đó.** Sau nâng cấp, chỉ xem xét bật lại từng nguồn đã được xác nhận phù hợp, không bật hàng loạt. Hành vi vô hiệu hóa nguồn được mô tả trong [hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

Không thay tên mã trong tất cả tệp nguồn bằng một lệnh tìm-thay để “nâng cấp”. Không dùng `trusted=yes`, bỏ kiểm tra chữ ký hoặc cưỡng ép phụ thuộc để vượt điểm chặn. Một chữ ký hợp lệ xác thực nguồn phân phối, không chứng minh phần mềm tương thích với hệ điều hành mới.

## 6. Kiểm kê driver: gói, module, kernel và Secure Boot

### 6.1. Bốn thứ phải nối được với nhau

Với phần cứng thiết yếu, ghi theo chuỗi:

**Thiết bị → driver/module đang dùng → cách cung cấp → yêu cầu trên bản đích.**

Ví dụ, “máy có Wi-Fi” chưa đủ. Cần biết bộ điều hợp nào đang dùng module nào, module có trong kernel Ubuntu hay được xây ngoài cây kernel, và kết nối đó có phải đường quản trị duy nhất không.

Các lệnh dưới đây là truy vấn; chỉ chạy công cụ đã có:

~~~bash
# Thiet bi PCI va driver dang su dung
lspci -nnk

# Thiet bi USB, huu ich voi bo dieu hop Wi-Fi/ngoai vi
lsusb

# Module dang duoc nap trong kernel hien tai
lsmod

# Module ngoai cay kernel duoc DKMS quan ly
dkms status

# Trang thai Secure Boot neu co mokutil va nen tang phu hop
mokutil --sb-state
~~~

Không có lệnh `dkms` không chứng minh máy không có driver bên ngoài. Một driver có thể đã được cài bằng trình cài đặt riêng. Không có module trong `lsmod` cũng không tự động có nghĩa là thiếu driver: một số driver được tích hợp trực tiếp vào kernel hoặc chỉ nạp khi thiết bị được dùng.

Ghi lại các kết quả tương ứng vào hồ sơ, cùng kernel đang chạy ở bước đầu. Với DKMS, đọc theo từng module, phiên bản, kernel/kiến trúc và trạng thái. `installed` cho kernel hiện tại không đảm bảo xây được với kernel của bản đích. Định nghĩa lệnh `status` nằm trong [DKMS của Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man8/dkms.8.html).

### 6.2. Trường hợp NVIDIA

Nếu máy sử dụng NVIDIA và đã có công cụ Ubuntu tương ứng, có thể truy vấn:

~~~bash
ubuntu-drivers list

if [ -r /proc/driver/nvidia/version ]; then
  cat /proc/driver/nvidia/version
fi
~~~

`ubuntu-drivers list` cho biết các driver phù hợp theo môi trường hiện tại, không phải danh sách driver đã cài và không xác nhận hỗ trợ trên bản đích. Kết hợp nó với danh sách gói và phiên bản driver thực sự đang chạy.

Ghi rõ driver đến từ gói Ubuntu, PPA, kho hãng hay trình cài đặt độc lập. Trộn nhiều cách cài là rủi ro cần giải quyết riêng. Canonical cảnh báo driver từ nguồn ngoài quy trình Ubuntu có thể ghi đè driver được quản lý và ảnh hưởng Secure Boot; xem [hướng dẫn NVIDIA của Ubuntu](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/). Bài này không yêu cầu chọn một nhánh driver hay chạy lệnh cài.

### 6.3. Secure Boot không chỉ là một ô đánh dấu

Với Secure Boot bật, module cần đáp ứng yêu cầu ký và tin cậy tương ứng. DKMS xây thành công và kernel chấp nhận nạp module là hai điều khác nhau. Nếu cần đăng ký Machine Owner Key (MOK), kế hoạch phải tính đến thao tác xác nhận khi khởi động và khả năng truy cập console. Xem [cơ chế Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Không tắt Secure Boot như một bước kiểm kê mặc định. Nếu một giải pháp yêu cầu thay đổi chính sách khởi động, phải đánh giá và phê duyệt riêng.

Bảng driver tối thiểu nên có:

| Thiết bị/chức năng | Driver và cách cài | Kernel đã kiểm chứng | Secure Boot | Phép thử sau nâng cấp |
|---|---|---|---|---|
| Mạng quản trị | Module thực tế và gói cung cấp | Kernel đang chạy | Trạng thái thực tế | Kết nối lại từ phiên mới |
| GPU | Driver đang nạp, nguồn gói | Kernel đã thử | Ký/MOK nếu liên quan | Đăng nhập đồ họa hoặc tác vụ tính toán |
| Ảo hóa/VPN có module | DKMS hoặc cách cài riêng | Mỗi kernel liên quan | Khả năng nạp module | Khởi động máy ảo hoặc kết nối VPN |

Chỉ điền những hàng thực sự có trên máy. Với máy chủ từ xa, driver mạng/lưu trữ chưa rõ hỗ trợ và không có console cứu hộ là điểm chặn nghiêm trọng.

## 7. Kiểm kê Snap và ứng dụng ngoài APT

### 7.1. Snap có hồ sơ riêng

Nếu máy có `snap`:

~~~bash
snap list > "$audit/snap-list.txt"
snap list --all > "$audit/snap-all-revisions.txt"
snap services > "$audit/snap-services.txt"
snap connections > "$audit/snap-connections.txt"
~~~

Ghi tên, Version, Rev, Tracking, Publisher và Notes. `Version` do nhà phát triển đặt, còn `Rev` là định danh revision của Snap Store; không dùng hai giá trị thay thế cho nhau. Bản `--all` giúp ghi nhận cả revision không hoạt động, không phải số lượng ứng dụng độc lập. Xem [cách liệt kê Snap](https://snapcraft.io/docs/tutorials/get-started/).

Với ứng dụng thiết yếu, ghi channel đang theo dõi và không tự chuyển channel trong lúc kiểm kê. Tracking là thông tin về kênh cập nhật, không phải cam kết tương thích với mọi bản Ubuntu; xem [channels và tracks](https://snapcraft.io/docs/channels/).

Dịch vụ và quyền kết nối interface cũng thuộc hiện trạng cần giữ để đối chiếu. Danh sách tên Snap không chứa toàn bộ cấu hình hay dữ liệu. Xem [truy vấn dịch vụ Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/control-services/) và [kết nối interface](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/).

Không chạy `snap refresh` hoặc `snap remove` chỉ để lập danh sách. Dù ứng dụng được đóng gói bằng Snap, vẫn phải thử những chức năng phụ thuộc phần cứng, trình duyệt hệ thống, máy in hoặc tài nguyên bên ngoài.

### 7.2. Tìm những phần mềm không nằm trong danh sách gói

Không có một lệnh APT nào kiểm kê đầy đủ mọi thứ đã được chép hoặc cài lên máy. Dùng hồ sơ vận hành, người sử dụng và các vị trí đã biết, thay vì quét rồi thực thi mọi tệp tìm được.

| Cách cài | Cần ghi thêm |
|---|---|
| Gói `.deb` tải riêng | Tên gói, phiên bản, nguồn tải đã xác minh, kênh cập nhật |
| Flatpak nếu đang dùng | Ứng dụng, runtime, remote và phạm vi user/system |
| AppImage hoặc tệp giải nén | Đường dẫn thực, phiên bản, nguồn, launcher và dữ liệu |
| Chương trình trong `/opt`, `/usr/local` | Cách cài/gỡ, người quản lý, dịch vụ và thư viện cần dùng |
| Môi trường Python/Node/Java riêng | Runtime, môi trường, tệp khóa phụ thuộc, cách dựng lại |
| Container và máy ảo | Engine, image tham chiếu, volume/đĩa, cấu hình mạng và cách khởi động |

Một gói `.deb` cài tay vẫn xuất hiện trong dpkg; thứ bị thiếu thường là nguồn cập nhật và bằng chứng hỗ trợ, không phải tên gói.

Với một lệnh quen thuộc, kiểm tra chương trình nào thực sự được gọi. Ví dụ nếu có Python:

~~~bash
type -a python3
command -v python3
dpkg-query -S /usr/bin/python3
~~~

Đây là ví dụ truy vết một đường dẫn đã biết. Nếu ứng dụng thực tế dùng Python trong `.venv`, kết quả của `/usr/bin/python3` không đại diện cho môi trường đó. Nếu truy vấn chủ sở hữu không tìm thấy gói, tiếp tục điều tra; không suy ra ngay đó là phần mềm sai hoặc không được phép.

Đặc biệt không mang nguyên môi trường ảo chứa thành phần nhị phân sang một runtime khác rồi coi là đã tương thích. Chuẩn bị cách dựng lại từ đầu vào đã khóa và thử chức năng trên máy thử nghiệm. Không đổi Python hệ thống hoặc cài phụ thuộc toàn cục để “sửa trước” khi chưa có kế hoạch.

## 8. Từ gói phần mềm sang danh mục ứng dụng quan trọng

Phân hạng theo ảnh hưởng công việc, không theo dung lượng hoặc số lượng gói.

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Thiết yếu | Hỏng sẽ mất truy cập, dữ liệu hoặc dừng dịch vụ chính | SSH/VPN quản trị, cơ sở dữ liệu, driver lưu trữ |
| Quan trọng | Có thể làm việc tạm thời nhưng ảnh hưởng lớn | IDE, công cụ báo cáo, ứng dụng đồ họa |
| Có thể hoãn | Có thể cài lại hoặc xử lý sau mà không chặn vận hành | Công cụ thử nghiệm không dùng nữa |

Với mỗi ứng dụng thiết yếu, ghi:

1. Chủ sở hữu nghiệp vụ và người chịu trách nhiệm kỹ thuật.
2. Phiên bản hiện tại, cách cài, nguồn cập nhật.
3. Runtime, plugin, module và dịch vụ phụ thuộc.
4. Đường dẫn cấu hình, dữ liệu và bí mật, nhưng không chép bí mật vào bảng dùng chung.
5. Yêu cầu hỗ trợ của nhà cung cấp cho đúng bản đích, kiến trúc và phiên bản ứng dụng.
6. Phép thử thành công cụ thể.
7. Cách khôi phục nếu không đạt; nơi có bản sao lưu và lần kiểm tra phục hồi gần nhất.

Trên máy dùng systemd, có thể bổ sung đường cơ sở dịch vụ:

~~~bash
systemctl list-unit-files --type=service --no-pager \
  > "$audit/service-unit-files.txt"

systemctl list-units --type=service --state=running --no-pager \
  > "$audit/running-services.txt"

systemctl --failed --no-pager > "$audit/failed-units.txt"
~~~

Không coi mọi unit `enabled` là đang chạy, hoặc mọi unit đang chạy là được bật lúc khởi động. Máy trong container/chroot có thể không có một systemd quản lý hệ thống đang hoạt động; ghi “không áp dụng” thay vì suy diễn kết quả.

Ví dụ phép thử có ý nghĩa:

- SSH: đăng nhập bằng **một phiên mới** qua đường mạng quản trị, không chỉ giữ phiên cũ.
- VPN: kết nối, phân giải tên nội bộ và truy cập đúng tài nguyên cần thiết.
- Cơ sở dữ liệu: khởi động, truy vấn kiểm tra và chạy luồng ứng dụng dùng nó.
- Máy trạm: mở tài liệu thực tế, kiểm tra plugin, in hoặc xuất tệp nếu đó là chức năng cần dùng.

Với cơ sở dữ liệu, nâng cấp hệ điều hành và chuyển đổi định dạng dữ liệu là hai rủi ro liên quan nhưng không đồng nhất. Có tên gói và tệp cấu hình chưa đủ thay cho bản sao lưu dữ liệu nhất quán, đã thử phục hồi.

## 9. Kiểm tra APT mà không nhầm thành thử nâng cấp bản phát hành

Có thể xem mô phỏng xử lý gói của **các nguồn hiện đang cấu hình**:

~~~bash
apt-get -s dist-upgrade > "$audit/current-release-package-simulation.txt"
~~~

Giữ nguyên `-s`. Không thêm `-y`, không bỏ cờ mô phỏng, không sửa sources để biến lệnh này thành một cách nâng cấp hệ điều hành.

Mô phỏng này giúp phát hiện đề xuất thêm/gỡ gói hoặc xung đột hiện tại. Nó:

- Không tải và cài thực sự các gói.
- Không chạy đầy đủ kịch bản cài đặt, reboot hay kiểm thử ứng dụng.
- Không khóa trạng thái như một giao dịch thực, nên kết quả có thể thay đổi nếu hệ thống đang được cập nhật đồng thời.
- Không xác nhận quá trình chuyển từ Ubuntu 24.04 sang một bản khác sẽ thành công.

Xem ý nghĩa `--simulate` trong [tài liệu apt-get của APT](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html). Lỗi của lệnh hoặc danh sách gỡ gói bất ngờ phải được ghi lại, không che bằng cách chỉ giữ dòng tổng kết.

## 10. Tình huống thực hành trên Ubuntu 24.04 LTS

### Đề bài

Một máy trạm Ubuntu 24.04 LTS dùng để làm việc và quản trị máy chủ. Kiểm kê thu được những dữ kiện giả định sau; đây không phải đầu ra của một máy thật:

| Thành phần | Hiện trạng | Dữ kiện hỗ trợ bản đích |
|---|---|---|
| `openssh-server` | Gói từ nguồn Ubuntu, đang dùng để hỗ trợ từ xa | Chưa thử trên bản sao thử nghiệm |
| `vpn-client` | Gói từ PPA cho `noble`, bắt buộc để vào mạng nội bộ | Chưa tìm thấy xác nhận của nhà cung cấp |
| Trình duyệt dạng Snap | Theo dõi `latest/stable` | Chưa kiểm tra đăng nhập và truy cập nội bộ |
| Module ảo hóa DKMS | `installed` cho kernel đang chạy | Chưa kiểm chứng với kernel của bản đích |
| Ứng dụng báo cáo Python | Chạy trong `.venv` riêng, có thư viện nhị phân | Có tệp khóa, chưa thử dựng lại |

`dpkg --audit` không có cảnh báo, danh sách hold rỗng. Có một bản sao lưu tệp nhưng chưa thử phục hồi ứng dụng báo cáo. Máy có thể truy cập console trực tiếp.

Hãy trả lời:

1. Có thể kết luận máy sẵn sàng nâng cấp chỉ từ việc dpkg không cảnh báo và không có hold không?
2. Những hạng mục nào cần được ưu tiên xác minh?
3. Cần bổ sung bằng chứng gì để chấp nhận từng ứng dụng?
4. Có được sửa suite của PPA thành tên mã bản đích để tự giải quyết thiếu hỗ trợ không?

### Tự đối chiếu

1. **Chưa thể kết luận.** Hai kết quả APT/dpkg chỉ mô tả một phần sức khỏe gói hiện tại, không giải quyết hỗ trợ VPN, module kernel hoặc dữ liệu ứng dụng.
2. VPN là điểm chặn vì là đường truy cập nghiệp vụ thiết yếu. Module DKMS là điểm chặn nếu máy ảo là chức năng phải giữ. Ứng dụng báo cáo cần xác minh dựng lại và phục hồi trước khi coi bản sao lưu là đủ.
3. Cần xác nhận hỗ trợ đúng bản đích từ nhà cung cấp, thử trên bản sao phù hợp và lưu kết quả chức năng. Với SSH, thử đăng nhập mới; với VPN, thử kết nối và tài nguyên nội bộ; với DKMS, kiểm tra xây/nạp trên kernel cần dùng; với báo cáo, dựng môi trường mới, chạy dữ liệu mẫu và thử phục hồi.
4. **Không.** Kho có thể không có suite đó hoặc có gói không phù hợp. Đổi tên mã không tạo ra hỗ trợ. Nếu nhà cung cấp chưa hỗ trợ, chọn phương án thay thế đã thử hoặc hoãn nâng cấp.

Console trực tiếp là phương án cứu hộ hữu ích, nhưng không biến một ứng dụng chưa tương thích thành đã tương thích.

## 11. Bảng quyết định và điều kiện kết thúc kiểm kê

Dùng bảng sau cho hồ sơ thật:

| Hạng mục | Bằng chứng đã thu | Điểm chưa rõ | Quyết định/người xử lý |
|---|---|---|---|
| Gói và trạng thái | Danh sách, audit, manual, hold | Cảnh báo hoặc hold chưa rõ lý do | Điều tra trước |
| Nguồn APT | Mỗi `.list`/`.sources`, pin, policy | Kho cũ, nguồn không rõ chủ | Xác minh hoặc lên kế hoạch thay thế |
| Driver | Thiết bị, module, kernel, cách cài | DKMS/Secure Boot trên bản đích | Thử trên môi trường phù hợp |
| Ứng dụng ngoài APT | Phiên bản, cách dựng lại, dữ liệu | Runtime/plugin hoặc giấy phép | Người sở hữu xác nhận |
| Chức năng thiết yếu | Danh sách phép thử và kết quả nền | Chưa có tiêu chí đạt | Định nghĩa trước khi nâng cấp |
| Khôi phục | Vị trí sao lưu, cách phục hồi, console | Chưa thử restore | Thử phục hồi |

Chỉ chuyển sang quy trình nâng cấp khi:

- [ ] Máy nguồn, kiến trúc và thời điểm thu thập được xác nhận.
- [ ] Không có trạng thái gói dở dang hoặc lỗi nguồn chưa được giải thích.
- [ ] Mọi hold và pin có lý do, người chịu trách nhiệm và hướng xử lý.
- [ ] Tất cả PPA/kho ngoài đều có quyết định; không có kế hoạch bật lại tự động hàng loạt.
- [ ] Driver thiết yếu có phương án hỗ trợ và kiểm thử cho bản đích.
- [ ] Ứng dụng quan trọng có đầu vào dựng lại, kế hoạch dữ liệu và tiêu chí đạt.
- [ ] Sao lưu và phương án cứu hộ không chỉ được ghi trên giấy mà đã kiểm tra phù hợp.
- [ ] Những điểm chưa rõ được ghi thành điểm chặn, không ngầm coi là đã đạt.

Sau mỗi thay đổi phần mềm đáng kể, cập nhật hồ sơ trước cửa sổ nâng cấp. Sau nâng cấp, thu thập lại để so sánh, nhưng không đánh giá chỉ bằng việc số lượng gói tăng hay giảm. Tiêu chí cuối cùng là các chức năng cần giữ vẫn hoạt động và dữ liệu vẫn sử dụng được.

## 12. Những lỗi cần tránh

| Lỗi | Vì sao sai | Cách làm đúng |
|---|---|---|
| Chỉ lưu `apt list --installed` | Bỏ sót các kênh cài khác và ngữ cảnh nguồn | Kết hợp gói, nguồn, driver và ứng dụng |
| Chỉ đọc `sources.list` | Có thể bỏ qua Deb822 trên Ubuntu 24.04 | Kiểm tra cả thư mục `sources.list.d` |
| Thấy Candidate rồi cho là hỗ trợ bản đích | Candidate thuộc cấu hình/chỉ mục hiện tại | Xác minh riêng bản đích |
| Tắt PPA rồi cho là đã trả về gói Ubuntu | Gói đã cài vẫn còn | Theo dõi từng gói và kế hoạch chuyển đổi |
| Thấy DKMS installed rồi coi là an toàn | Trạng thái gắn với kernel cụ thể | Kiểm chứng kernel và chữ ký cần dùng |
| Có Snap nên bỏ qua kiểm thử | Ứng dụng vẫn có tích hợp và dữ liệu riêng | Thử chức năng thật |
| Có danh sách gói nên không cần backup | Không chứa đủ dữ liệu/cấu hình | Có sao lưu nhất quán và thử phục hồi |
| Gỡ mọi thứ “lạ” trước khi ghi hiện trạng | Mất bằng chứng, có thể mất chức năng | Kiểm kê trước, thay đổi có kế hoạch sau |

**Kết luận:** một bản kiểm kê tốt không chỉ trả lời “có gì trên máy”. Nó chỉ ra mỗi chức năng quan trọng phụ thuộc vào đâu, phần nào chưa được xác minh và điều kiện cụ thể nào phải đạt trước khi nâng cấp.

