# Triển khai ứng dụng bằng APT và Snap rồi thực hành cập nhật, hoàn tác

## Mục tiêu và phạm vi

Bài thực hành tổng hợp này thuộc module **OPERATING_SYSTEM_LINUX**, tập trung vào quản trị vòng đời phần mềm trên Ubuntu: chọn nguồn, cài đặt, kiểm thử, cập nhật có kiểm soát và phục hồi khi không đạt yêu cầu. Không nâng cấp bản phân phối, thay kernel hay sửa Netplan trong bài này.

Sau bài học, bạn cần làm được bốn việc:

- Nhận diện chính xác bản ứng dụng đang chạy do APT hay Snap cung cấp.
- Lưu phiên bản, kế hoạch thay đổi và điểm phục hồi trước khi cập nhật.
- Thực hành hạ phiên bản gói APT và quay về revision Snap khi đủ điều kiện.
- Phân biệt phục hồi mã chương trình, cấu hình, dữ liệu và toàn bộ máy ảo.

> Đây là hướng dẫn cho người học trong máy ảo Ubuntu được phép quản trị. Các lệnh và kết quả minh họa không phải bằng chứng rằng chúng đã được chạy. Không áp dụng quy trình hạ phiên bản trực tiếp lên máy sản xuất.

## 1. Một tình huống xuyên suốt: triển khai htop trên máy lab

Bạn chuẩn bị một máy Ubuntu để quan sát tiến trình bằng **htop**. Nhóm muốn đối chiếu hai cách đóng gói của cùng ứng dụng, sau đó diễn tập quay lại trạng thái trước cập nhật. Bài dùng cả bản APT và bản Snap trên cùng máy, nhưng luôn gọi rõ nguồn để không kiểm thử nhầm.

Chọn công cụ nhỏ, không mở dịch vụ mạng, giúp tập trung vào vòng đời gói thay vì cấu hình một ứng dụng phức tạp. Khi mở htop, chỉ quan sát rồi nhấn `q` để thoát; không dùng chức năng gửi tín hiệu hoặc thay đổi độ ưu tiên tiến trình.

### Môi trường do người học chuẩn bị

- Một máy ảo Ubuntu 24.04 LTS thông thường, Desktop hoặc Server; không dùng Ubuntu Core hay container tối giản.
- Tài khoản có `sudo`, terminal tương tác và quyền tạo/khôi phục snapshot bằng hypervisor.
- Mạng NAT để truy cập kho Ubuntu và Snap Store; không nối vào hệ thống sản xuất, không dùng thư mục chia sẻ chứa dữ liệu thật.
- Kho APT chính thức của đúng bản Ubuntu, không thêm PPA hoặc kho của bản Ubuntu khác để kiếm phiên bản cũ.
- `snapd` hoạt động. Máy lab khởi đầu chưa cài htop bằng APT hoặc Snap và không có quy tắc giữ phiên bản htop.

Đây là điều kiện bài tập, không phải khẳng định về máy hiện tại của bạn. Nếu môi trường khác, tạo clone sạch trước khi tiếp tục.

### Các mốc cần ghi

| Ký hiệu | Ý nghĩa |
|---|---|
| S0 | Snapshot máy ảo sạch, trước khi cài htop |
| A0 | Chuỗi phiên bản đầy đủ của gói htop APT tại baseline |
| A1 | Phiên bản APT mục tiêu, mới hơn A0 nếu kho cung cấp |
| R0 | Số revision Snap đang hoạt động tại baseline |
| R1 | Revision Snap sau lần thay đổi thực sự |
| D0 | Bộ snapshot dữ liệu do `snap save htop` tạo |
| S1 | Snapshot máy ảo sau khi cả hai bản htop chạy được, trước cập nhật |

A0/A1 và R0/R1 là ký hiệu trong báo cáo, **không phải số phiên bản để chép vào lệnh**. Tính sẵn có phụ thuộc kho, kiến trúc và thời điểm. Không có hai phiên bản/revision khác nhau thì phải ghi rõ nhánh đó chưa thực hiện được, không báo hoàn tác thành công.

## 2. Hoàn tác nào đang được nói tới?

| Thao tác | Phạm vi phục hồi | Không được mặc định |
|---|---|---|
| APT cài lại phiên bản A0 | Thay gói được chọn, giải phụ thuộc theo trạng thái hiện tại | Không tự trả toàn bộ phụ thuộc, cấu hình và dữ liệu về trước cập nhật |
| `snap revert` | Chuyển về revision được giữ lại, cùng trạng thái cấu hình gắn với revision | Không phục hồi mọi dữ liệu dùng chung hoặc dữ liệu bên ngoài snap |
| `snap restore` | Phục hồi dữ liệu nằm trong bộ snapshot Snap đã chọn | Không đổi mã chương trình về revision ghi trên snapshot |
| Khôi phục snapshot VM S1 | Đưa các ổ đĩa được snapshot về mốc S1 | Không hoàn tác tác động trên máy khác, ổ ngoài hoặc phần bị loại khỏi snapshot |

APT không có lệnh tương đương một thao tác “undo giao dịch” tổng quát. Chọn `gói=phiên_bản` là yêu cầu bộ giải phụ thuộc lập một kế hoạch cài đặt mới, có thể không giải được nếu gói cũ hoặc phụ thuộc không còn phù hợp. Xem [hướng dẫn quản lý phần mềm của Ubuntu](https://ubuntu.com/server/docs/tutorial/managing-software/).

Snap phân biệt **version**, nhãn do nhà phát hành đặt, với **revision**, mã bản dựng. Hai revision có thể cùng version; phải ghi revision khi thực hành revert. Channel có dạng `track/risk[/branch]`, chẳng hạn `latest/stable`; các channel không nhất thiết chứa những revision khác nhau. Xem [Channels and tracks](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/).

## 3. Kiểm tra trước khi thay đổi

Chạy từng khối sau khi đã đọc điều kiện dừng. Không dán toàn bộ bài thành một script không có người giám sát.

```bash
export LC_ALL=C
cat /etc/os-release
dpkg --print-architecture
snap version
snap changes
df -h / /var
apt-mark showhold
```

Đối chiếu Ubuntu và kiến trúc với môi trường đã chọn. Trong `snap changes`, không tiếp tục nếu có tác vụ đang chạy chưa kết thúc. Nếu htop đã được cài hoặc đang bị hold, không tự gỡ/ghi đè để tạo trạng thái sạch; dùng clone mới.

Kiểm tra dấu vết cài sẵn:

```bash
dpkg-query -W -f='${Package}\t${Version}\t${Status}\n' htop
snap list htop
```

Trên máy chưa cài, hai lệnh có thể báo không tìm thấy; đây là kết quả dự kiến của bước kiểm tra, không phải lỗi cài đặt. Nếu thấy bản đã cài, dừng nhánh lab trên máy đó.

Tạo **S0** bằng hypervisor khi máy đã tắt sạch, bao gồm ổ hệ thống. Khởi động lại rồi tạo nơi lưu bằng chứng trong tài khoản lab:

```bash
LAB="$HOME/lab-package-lifecycle"
mkdir -p "$LAB/deb-a0"
date -Is > "$LAB/start-time.txt"
printf 'baseline\n' > "$LAB/external-marker.txt"
dpkg-query -W -f='${binary:Package}\t${Version}\n' | sort > "$LAB/packages-s0.tsv"
```

`LAB` chỉ là nơi ghi báo cáo trong máy ảo. Khi đổi terminal, đặt lại biến này. Báo cáo cần giữ sau khi khôi phục VM phải được xuất ra nơi riêng được phép trước khi khôi phục; nếu chỉ nằm trong VM, nó cũng có thể bị quay lùi.

## 4. Triển khai bản APT và giữ đường quay lại

### 4.1. Xác định nguồn và các phiên bản thực có

```bash
sudo apt update
apt-cache policy htop
apt-cache madison htop
```

Chỉ tiếp tục sau khi cập nhật chỉ mục không còn lỗi nguồn hoặc xác thực. `apt update` làm mới chỉ mục, không tự nâng cấp ứng dụng. Trong `policy`, đọc Candidate và nguồn của từng phiên bản. `madison` giúp liệt kê phiên bản từ chỉ mục APT hiện có; nó không đảm bảo một gói cũ vẫn tải được. Xem [quản lý gói Ubuntu](https://ubuntu.com/os/docs/latest/how-to/software/packages/package-management/) và [apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Chọn A1 là Candidate hợp lệ của kho Ubuntu đã kiểm tra. Nếu có A0 thấp hơn A1 trong cùng bộ kho của bản Ubuntu này, có thể chọn A0 để tạo bài tập cập nhật. Nếu chỉ có một phiên bản, dùng nó làm A0 và A1; nhánh cập nhật APT sẽ là **không có thay đổi**. Không thêm kho lạ chỉ để tạo một bản nâng cấp.

Nhập **hai chuỗi thực tế** vào biến, kể cả hậu tố đóng gói Ubuntu:

```bash
read -r -p 'Nhap phien ban A0 tu ket qua APT: ' APT_OLD
read -r -p 'Nhap phien ban A1 (Candidate) tu ket qua APT: ' APT_NEW
printf 'A0=%s\nA1=%s\n' "$APT_OLD" "$APT_NEW"
dpkg --compare-versions "$APT_OLD" le "$APT_NEW"
```

Lệnh so sánh cuối phải trả mã `0`. Nếu khác `0`, kiểm tra lại lựa chọn; không dùng so sánh chuỗi theo bảng chữ cái để quyết định phiên bản Debian mới hơn.

### 4.2. Cài A0 sau khi xem kế hoạch

```bash
sudo apt-get -s install "htop=$APT_OLD"
```

Đọc các gói mới, gói nâng cấp/hạ cấp và gói bị gỡ. Lần cài đầu có thể thêm phụ thuộc hợp lệ; nếu kế hoạch gỡ gói hệ thống, thay đổi ngoài dự kiến hoặc không giải được phụ thuộc, dừng. Mô phỏng không thay thế việc đọc lại kế hoạch ở lần cài thật.

```bash
sudo apt-get install "htop=$APT_OLD"
dpkg-query -W -f='${Package}\t${Version}\n' htop
/usr/bin/htop --version
/usr/bin/htop
```

Quan sát giao diện rồi nhấn `q`. Ghi mã thoát ngay sau khi ứng dụng kết thúc nếu cần: `echo $?`. Chỉ coi cài đặt đạt khi phiên bản gói đúng A0 và bản `/usr/bin/htop` khởi chạy được. Phiên bản ứng dụng in ra có thể ngắn hơn phiên bản gói Debian.

### 4.3. Tải trước gói A0

```bash
cd "$LAB/deb-a0"
apt-get download "htop=$APT_OLD"
sha256sum ./*.deb > SHA256SUMS
cat SHA256SUMS
cd "$LAB"
printf '%s\n' "$APT_OLD" > apt-a0.txt
printf '%s\n' "$APT_NEW" > apt-a1.txt
```

Thư mục `deb-a0` phải chỉ chứa gói htop A0 đã chọn. Kiểm tra `apt-get download` thành công; một bản cài đang tồn tại không đồng nghĩa bạn còn tệp `.deb` để cài lại. Giữ nguồn tải từ kho đã xác thực. Tệp checksum vừa tạo chỉ giúp phát hiện tệp thay đổi về sau, tự nó không chứng minh nguồn đáng tin.

Cú pháp chọn phiên bản, mô phỏng `-s` và tải gói được mô tả trong [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html). Tệp htop A0 **không phải** bộ sao lưu toàn bộ phụ thuộc; S1 vẫn là đường phục hồi rộng hơn của lab.

## 5. Triển khai bản Snap và tạo baseline chung

### 5.1. Kiểm tra danh tính, channel và chạy đúng bản

```bash
snap info htop
sudo snap install htop --channel=latest/stable
snap list htop
snap connections htop
snap run htop --version
snap run htop
```

Đóng htop bằng `q`. Bản Snap của htop là một bản đóng gói được công bố trên Snap Store, không tự động đồng nhất với gói do Ubuntu phân phối. Đối chiếu publisher và quyền trước khi cài; không coi cùng tên ứng dụng là cùng nhà đóng gói. [Trang htop trên Snap Store](https://snapcraft.io/htop) cung cấp danh tính publisher và lệnh cài.

Không thêm `--classic`, không tự nối các interface bổ sung để vượt qua hạn chế. Bản Snap có thể quan sát được tập thông tin khác bản APT do môi trường cô lập. Trong bài, chỉ cần mở được giao diện và quan sát thông tin cơ bản, không yêu cầu mọi trường hệ thống giống hệt nhau.

Kiểm tra đường gọi:

```bash
type -a htop
/usr/bin/htop --version
snap run htop --version
```

Lệnh trần `htop` phụ thuộc `PATH` và alias của shell, nên không dùng nó làm bằng chứng phân biệt hai bản. `snap run` là cách gọi rõ ứng dụng Snap; xem [Get started with snaps](https://snapcraft.io/docs/tutorials/get-started/).

### 5.2. Ghi R0 và tạo dữ liệu kiểm thử không nhạy cảm

```bash
SNAP_OLD=$(snap list htop | awk 'NR==2 {print $3}')
printf 'R0=%s\n' "$SNAP_OLD"
printf '%s\n' "$SNAP_OLD" > "$LAB/snap-r0.txt"
mkdir -p "$HOME/snap/htop/common"
printf 'baseline\n' > "$HOME/snap/htop/common/lab-marker.txt"
```

Đối chiếu số lấy được với cột `Rev` trong `snap list htop`. Nếu không có đúng một bản htop đang hoạt động, không tiếp tục với biến rỗng.

`lab-marker.txt` là dữ liệu do bài tập tạo riêng, không phải tệp cấu hình của htop. Đặt nó ở thư mục user `common` để quan sát giới hạn hoàn tác. Dữ liệu theo revision và dữ liệu dùng chung có phạm vi khác nhau; không suy ra rằng mọi dữ liệu ứng dụng nằm trong snap. Xem [Data locations](https://snapcraft.io/docs/reference/administration/data-locations/).

Đảm bảo mọi cửa sổ htop Snap đã đóng, sau đó:

```bash
sudo snap save htop
snap saved
read -r -p 'Nhap Set ID vua tao cho htop: ' SNAP_SET
sudo snap check-snapshot "$SNAP_SET"
printf '%s\n' "$SNAP_SET" > "$LAB/snap-set-d0.txt"
```

D0 là **Set ID** ở cột `Set`, không phải revision R0. Kiểm tra bộ đó có htop và thao tác kiểm tra thành công. Đóng ứng dụng trước khi save giúp dữ liệu nhất quán. Xem [Create data snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Ghi baseline toàn bộ gói:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\n' | sort > "$LAB/packages-s1.tsv"
snap list --all htop > "$LAB/snap-s1.txt"
sudo apt-get check
sudo dpkg --audit
```

Khi cả hai bản chạy tốt, tắt máy sạch và tạo **S1** bằng hypervisor. S1 phải bao gồm ổ hệ thống chứa cả `/home` và `/var` của lab, hoặc tất cả ổ tương ứng nếu bạn bố trí riêng. Khởi động lại; đặt lại `LAB` và đọc lại A0/A1/R0/D0 từ các tệp đã lưu nếu biến shell không còn.

## 6. Cập nhật APT và diễn tập hạ phiên bản

### 6.1. Chỉ cập nhật htop, không nâng toàn hệ thống

```bash
APT_OLD=$(cat "$LAB/apt-a0.txt")
APT_NEW=$(cat "$LAB/apt-a1.txt")
sudo apt update
apt-cache policy htop
sudo apt-get -s install --only-upgrade "htop=$APT_NEW"
```

Đối chiếu lại A1 còn tải được từ đúng nguồn. Trong nhánh cốt lõi của bài, chỉ chấp nhận kế hoạch **thay đổi phiên bản htop**, không gỡ gói hoặc đổi các gói khác. Nếu cần thay đổi phụ thuộc, dừng nhánh hạ phiên bản đơn gói và dùng clone/S1 để lập kế hoạch rộng hơn. Không tự thêm tùy chọn ép cài.

Nếu A1 bằng A0, ghi `NO_CHANGE`: bạn đã kiểm tra cập nhật, nhưng chưa nâng cấp và chưa có gì để hoàn tác. Không gọi cài lại cùng phiên bản là hạ phiên bản.

Nếu A1 thực sự mới hơn A0 và kế hoạch đạt điều kiện:

```bash
sudo apt-get install --only-upgrade "htop=$APT_NEW"
dpkg-query -W -f='${Package}\t${Version}\n' htop
/usr/bin/htop --version
/usr/bin/htop
```

Thoát bằng `q`, rồi ghi nhận trạng thái:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\n' | sort > "$LAB/packages-after-apt-update.tsv"
diff -u "$LAB/packages-s1.tsv" "$LAB/packages-after-apt-update.tsv"
sudo apt-get check
sudo dpkg --audit
sudo tail -n 80 /var/log/apt/history.log
```

`diff` trả mã `1` khi có khác biệt là bình thường; xem nội dung khác biệt. Nếu xuất hiện gói ngoài htop, không giả định hạ riêng htop sẽ phục hồi hết, kể cả khi thay đổi đến từ một tác vụ cập nhật nền.

### 6.2. Hạ từ A1 về A0

Đây là diễn tập theo yêu cầu, không cần gây lỗi ứng dụng để có lý do hoàn tác. Đóng bản htop APT trước khi thay gói.

Nếu A0 vẫn được APT cung cấp:

```bash
sudo apt-get -s install "htop=$APT_OLD"
sudo apt-get install "htop=$APT_OLD"
```

Chỉ chạy lệnh thứ hai sau khi kế hoạch thứ nhất cho thấy đúng htop bị hạ phiên bản, không có thay đổi ngoài phạm vi. Lệnh cài thật không có `-y`: đọc cảnh báo downgrade và chỉ xác nhận khi kế hoạch vẫn đúng.

Nếu A0 không còn trong kho nhưng tệp đã lưu vẫn còn:

```bash
cd "$LAB/deb-a0"
sha256sum -c SHA256SUMS
sudo apt-get -s install ./*.deb
```

Nếu checksum và kế hoạch đều đạt, cài tệp cục bộ:

```bash
sudo apt-get install ./*.deb
cd "$LAB"
```

Hai cách này là **hai nhánh thay thế**, không phải hai bước phải chạy nối tiếp. Tệp `.deb` vẫn phải thỏa mãn phụ thuộc. Nếu bộ giải yêu cầu gỡ gói khác, thiếu phụ thuộc hoặc gói không còn tương thích, dừng và khôi phục S1; không dùng `dpkg --force-*` để ép trạng thái.

Xác minh sau hạ phiên bản:

```bash
dpkg-query -W -f='${Package}\t${Version}\n' htop
/usr/bin/htop --version
/usr/bin/htop
```

Sau khi thoát giao diện:

```bash
sudo apt-get check
sudo dpkg --audit
dpkg-query -W -f='${binary:Package}\t${Version}\n' | sort > "$LAB/packages-after-apt-return.tsv"
diff -u "$LAB/packages-s1.tsv" "$LAB/packages-after-apt-return.tsv"
```

Đúng A0 và chạy được mới chứng minh phục hồi bản ứng dụng APT. Danh sách gói trùng baseline vẫn chưa chứng minh mọi tệp cấu hình hoặc dữ liệu giống S1. Hạ gói không phải công cụ khôi phục cơ sở dữ liệu.

Nếu cần giữ A0 trong lúc đối chiếu, có thể dùng `sudo apt-mark hold htop`, ghi lại lý do, rồi dùng `sudo apt-mark unhold htop` ngay khi kết thúc. Hold không phải cơ chế rollback và không nên trở thành cách bỏ qua bản vá dài hạn. Xem [apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

## 7. Cập nhật Snap, revert revision và phục hồi dữ liệu riêng

### 7.1. Kiểm soát cửa sổ thử nghiệm

```bash
SNAP_OLD=$(cat "$LAB/snap-r0.txt")
SNAP_SET=$(cat "$LAB/snap-set-d0.txt")
snap info htop
snap list --all htop
sudo snap refresh --hold=2h htop
sudo snap refresh htop
snap list --all htop
snap changes
```

Yêu cầu `--hold` cần snapd hỗ trợ tính năng này, từ 2.58. Nếu không hỗ trợ, không coi cửa sổ thử nghiệm đã được bảo vệ. Hold theo tên giúp ngăn cập nhật nền của htop trong khoảng đối chiếu; lệnh refresh chỉ định chính tên đó vẫn là yêu cầu cập nhật chủ động. Xem [Manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Nếu stable có revision mới, ghi R1 từ cột `Rev`. Nếu không có, có thể dùng **duy nhất trong clone lab** một channel thử nghiệm cùng track do `snap info htop` liệt kê, ưu tiên `latest/candidate` trước `latest/beta`, rồi mới `latest/edge`. Chỉ dùng khi channel đó thực sự có revision khác và bạn chấp nhận phần mềm thử nghiệm.

Ví dụ dưới đây **chỉ được chạy nếu** `latest/candidate` đang tồn tại và trỏ đến revision khác R0:

```bash
sudo snap refresh htop --channel=latest/candidate
```

Nếu không đáp ứng, không chạy lệnh trên. Không có channel/revision phù hợp thì ghi `NO_DISTINCT_REVISION` và bỏ qua nhánh revert mã; vẫn có thể thực hành save/restore dữ liệu. Không khẳng định channel candidate luôn có bản mới hơn stable.

Sau một lần refresh tạo thay đổi thực sự:

```bash
snap list --all htop
snap run htop --version
snap run htop
```

Thoát bằng `q`. Ghi R1 và channel đang theo dõi. `snap changes` cho Change ID; xem chi tiết bằng `snap tasks CHANGE_ID`, thay `CHANGE_ID` bằng ID thật của lần refresh. Trước khi tiếp tục phải thấy tác vụ hoàn tất và R0 còn được giữ trong `snap list --all htop`.

### 7.2. Revert về đúng R0, đồng thời đưa tracking về stable

Trước tiên thay đổi hai tệp kiểm thử:

```bash
printf 'after-refresh\n' > "$HOME/snap/htop/common/lab-marker.txt"
printf 'after-refresh\n' > "$LAB/external-marker.txt"
```

Nếu bạn đã đổi sang channel thử nghiệm, đưa tracking trở về stable **mà chưa refresh**:

```bash
sudo snap switch htop --channel=latest/stable
```

Đóng tất cả bản htop Snap. Chỉ khi đã xác minh R0 còn trên máy và đang có revision khác hoạt động, thực hiện:

```bash
sudo snap revert htop --revision="$SNAP_OLD"
snap list --all htop
snap run htop --version
snap run htop
```

Thoát bằng `q`, rồi kiểm tra marker:

```bash
cat "$HOME/snap/htop/common/lab-marker.txt"
cat "$LAB/external-marker.txt"
```

Điểm cần đối chiếu: revision hoạt động phải là R0, tracking là `latest/stable`, ứng dụng mở được; hai marker vẫn là `after-refresh`. Marker user-common không quay về cùng mã chương trình. Revert cũng không tự đổi channel tracking, nên bước `switch` xử lý một việc khác với `revert`. Không chạy ngay `snap refresh htop` sau revert, vì yêu cầu refresh đích danh có thể đưa revision vừa bỏ trở lại. Các hành vi này được nêu trong [hướng dẫn cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

### 7.3. Phục hồi D0 để thấy khác biệt với revert

Đóng htop Snap trước khi phục hồi. Kiểm tra lại D0 chỉ chứa dữ liệu htop của baseline:

```bash
snap saved
sudo snap check-snapshot "$SNAP_SET"
sudo snap restore "$SNAP_SET" htop
cat "$HOME/snap/htop/common/lab-marker.txt"
cat "$LAB/external-marker.txt"
snap list htop
```

Kỳ vọng: marker trong user-common trở lại `baseline`; marker bên ngoài vẫn là `after-refresh`; revision hoạt động không đổi do lệnh restore. `snap restore` thay thế dữ liệu thuộc phạm vi snapshot, không khôi phục mã chương trình hay tệp ngoài phạm vi đó. Kiểm tra lại ứng dụng sau phục hồi dữ liệu. Xem [phục hồi snapshot dữ liệu Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Nếu nhánh cập nhật không có R1, vẫn có thể đổi hai marker rồi thực hiện bước 7.3. Báo cáo khi đó chỉ được kết luận đã phục hồi dữ liệu D0, **chưa kiểm chứng revert revision**.

## 8. Tự đối chiếu kết quả của tình huống

Bảng sau là diễn biến logic, không phải log mẫu với số phiên bản giả:

| Mốc | Gói APT | Snap đang chạy | Marker user-common | Marker ngoài snap |
|---|---|---|---|---|
| Baseline S1 | A0 | R0 | baseline | baseline |
| Sau cập nhật hai nhánh có thay đổi | A1 | R1 | baseline | baseline |
| Sau đổi marker, hạ APT và revert Snap | A0 | R0 | after-refresh | after-refresh |
| Sau restore D0 | A0 | R0 | baseline | after-refresh |
| Sau khôi phục VM S1, nếu thực hiện | A0 | R0 | baseline | baseline |

Nếu nhánh nào không có phiên bản mới, ghi trạng thái thực tế thay cho A1/R1. Không đánh dấu hàng cập nhật đã đạt chỉ vì lệnh kết thúc với mã `0`.

### Điều kiện nghiệm thu

1. Có thông tin Ubuntu, kiến trúc, nguồn APT, publisher và channel Snap.
2. Gọi đúng `/usr/bin/htop` và `snap run htop`; cả hai chạy được tại baseline.
3. Có A0/A1 đầy đủ, R0/R1 nếu có thay đổi, Set ID D0, snapshot VM S1.
4. Có kế hoạch mô phỏng và chênh lệch danh sách gói APT; không bỏ qua thay đổi phụ thuộc.
5. Sau hạ phiên bản, gói APT đúng A0, kiểm tra phụ thuộc đạt và ứng dụng mở được.
6. Sau revert, Snap đúng R0, tracking đúng channel đích và ứng dụng mở được.
7. Kết quả marker chứng minh được ranh giới giữa revert mã, restore dữ liệu và restore VM.
8. Nhánh không thể thực hiện được phải ghi nguyên nhân, không thay bằng kết luận thành công.

Một báo cáo ngắn nên có dạng:

```text
Moi truong: Ubuntu ..., kien truc ...
APT: A0=...; A1=...; nguon=...
APT update: CHANGED / NO_CHANGE / BLOCKED
APT return: DOWNGRADED_VERIFIED / VM_RESTORED / NOT_TESTED
Snap: R0=...; R1=...; tracking=...
Snap revert: VERIFIED / NO_DISTINCT_REVISION / BLOCKED
Data snapshot: D0=...; restore=...
Marker common: ...; marker external: ...
Kiem thu: phien ban, khoi chay, phu thuoc, tac vu Snap
Gioi han va thay doi con lai: ...
```

## 9. Khi gặp lỗi, chọn đúng phạm vi xử lý

| Dấu hiệu | Kiểm tra đầu tiên | Cách xử lý trong lab |
|---|---|---|
| `Version ... was not found` | A0/A1 đầy đủ, `apt-cache policy`, chỉ mục và nguồn | Dùng `.deb` A0 đã lưu nếu hợp lệ, hoặc S1; không trộn kho các bản Ubuntu |
| APT báo phụ thuộc không thỏa mãn | Kế hoạch `-s`, danh sách gói đã thay đổi | Dừng hạ riêng htop, khôi phục S1 nếu cần |
| APT đang bị khóa | Có trình quản lý gói/cập nhật nền đang chạy không | Chờ tác vụ hợp lệ kết thúc; không xóa tệp lock |
| Snap không có revision để revert | `snap list --all htop` | Không gỡ/cài lại để giả lập revert; dùng S1 hoặc chuẩn bị lại bài tập |
| Snap change chưa kết thúc hoặc lỗi | `snap changes`, `snap tasks` với đúng ID | Thu bằng chứng rồi xử lý nguyên nhân, không coi đã chuyển revision |
| Chạy htop thấy sai phiên bản | `type -a htop`, đường gọi thực tế | Kiểm thử lại đúng bản APT/Snap, không sửa PATH tùy tiện |
| Marker common chưa trở lại sau revert | Revision và phạm vi dữ liệu | Đây là giới hạn cần quan sát; dùng D0 khi muốn phục hồi dữ liệu |

Đừng dùng cài lại, `apt autoremove`, `snap remove` hay xóa thủ công thư mục dữ liệu làm cách hoàn tác mặc định. Chúng có phạm vi khác và có thể làm mất bằng chứng hoặc điểm phục hồi cần dùng.

## 10. Kết thúc và trả lab về trạng thái rõ ràng

- Nếu đã thêm hold APT trong bài, bỏ đúng hold đó: `sudo apt-mark unhold htop`.
- Bỏ hold Snap của bài: `sudo snap refresh --unhold htop`; kiểm tra tracking stable bằng `snap list htop`.
- Không chạy refresh đích danh ngay sau revert chỉ để “dọn dẹp”; nó có thể thay kết quả vừa xác minh. Ghi rõ máy đang ở R0 và cơ chế cập nhật lại đã được mở.
- Xuất báo cáo cần giữ. Nếu không cần giữ trạng thái sau thử nghiệm, tắt sạch rồi khôi phục S0; nếu cần baseline đã cài ứng dụng, khôi phục S1. Kiểm tra hai bản và marker sau khi khởi động lại.
- Chỉ kết luận máy ảo đã được phục hồi khi đã xác minh mốc thực tế. Snapshot không phải bản sao lưu ngoại vi và không hoàn tác được tác động ngoài các ổ đã chụp.

**Điểm cốt lõi:** quản trị phần mềm không kết thúc ở lệnh cài đặt thành công. Một thay đổi tốt phải có danh tính bản chạy rõ ràng, bằng chứng kiểm thử và đường phục hồi đúng phạm vi. APT downgrade, Snap revert, Snap data restore và snapshot VM là bốn công cụ khác nhau, không thể dùng tên gọi “rollback” để coi chúng tương đương.
