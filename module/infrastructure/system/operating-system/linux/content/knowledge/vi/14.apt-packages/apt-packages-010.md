# Pin phiên bản, đặt hold và xử lý thay đổi phiên bản gói

## 1. Mục tiêu và môi trường

Trong chương Gói APT của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn kiểm soát version trên Ubuntu mà vẫn hiểu được kế hoạch dependency. Cần phân biệt việc tạm giữ package, ưu tiên một version và yêu cầu cài một version trong một giao dịch.

Sau bài học, bạn có thể:

- Đọc installed, candidate và các version khả dụng.
- Dùng apt-mark hold/unhold và xác minh trạng thái.
- Viết pin có phạm vi hẹp, kiểm tra priority hiệu lực rồi hoàn tác.
- Giải thích vì sao pin, hold và lựa chọn =version không thay thế nhau.
- Lập kế hoạch nâng/hạ version có xét dependency, cấu hình và dữ liệu.
- Chẩn đoán package bị giữ lại mà không mặc định mọi trường hợp đều do hold.

Thực hành trên máy ảo Ubuntu có snapshot, APT/dpkg bình thường và tài khoản thường có sudo. Bài dùng GNU hello chưa có trên máy; không giữ hoặc hạ version các gói lõi, kernel, SSH, mạng hay cơ sở dữ liệu đang phục vụ công việc.

Phạm vi bài là quản trị version gói trên Ubuntu, không mở rộng sang nâng bản phát hành LTS hoặc trộn kho của các bản Ubuntu khác.

Các lệnh là hướng dẫn cho người học tự thực hiện, không phải báo cáo đã chạy trên một máy Ubuntu cụ thể khi biên soạn bài.

## 2. Ba cơ chế cần tách

| Cơ chế | Nó thay đổi điều gì? | Tồn tại sau giao dịch? | Không tự bảo đảm |
| --- | --- | --- | --- |
| Cài với ten-goi=version | Chọn version cho yêu cầu cài cụ thể | Version installed có thể đổi, nhưng yêu cầu không tự thành một pin | Các lần nâng sau sẽ luôn giữ version đó |
| apt-mark hold | Đánh dấu package để ngăn các thay đổi tự động tương ứng | Có, tới khi được bỏ hold/thay đổi trạng thái | Candidate trong policy phải đổi thành installed |
| APT pin | Ưu tiên lựa chọn version/nguồn qua preferences | Có, khi rule còn được nạp | Artifact luôn còn tải được, dependency và dữ liệu luôn tương thích |

Ví dụ ý nghĩa, chưa phải lệnh để chạy nguyên văn:

```text
apt install ten-goi=version
    → yêu cầu một version trong lần xử lý này

apt-mark hold ten-goi
    → giữ package khỏi thay đổi tự động theo cơ chế hold

preferences: Package + Pin + Pin-Priority
    → thay cách APT đánh giá các version
```

Hold là trạng thái package; pin là chính sách lựa chọn. Có thể tồn tại cả hai, nhưng khi đó phải kiểm tra cả hai để hiểu vì sao một version không đổi.

Cả hai đều không phải ranh giới bảo mật để ngăn quản trị viên có quyền thay đổi hệ thống.

## 3. Đọc dữ liệu trước khi đặt chính sách

### 3.1. Installed và candidate

Với một package đã xác định:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' ten-goi

apt-cache policy ten-goi
apt-cache madison ten-goi
apt-mark showhold ten-goi
```

Thay ten-goi bằng tên thật. Nếu package chưa có trong cơ sở dữ liệu dpkg, truy vấn có thể báo không có bản ghi; đọc đó là trạng thái đầu vào.

Trong policy:

- Installed là version máy đang ghi nhận.
- Candidate là ứng viên theo metadata và chính sách APT hiện tại.
- Version table cho biết các version, priority và nguồn liên quan.

madison là cách xem các version APT hiện biết, không phải truy vấn toàn bộ lịch sử package trên Internet. Cache có thể cũ hoặc không có một architecture chưa lấy chỉ mục.

policy đặc biệt hữu ích để kiểm tra preferences, được mô tả trong [apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

### 3.2. Làm mới metadata khác áp dụng thay đổi version

```bash
sudo apt update
```

Update lấy metadata. Nó không bỏ hold, không tự sửa pin và không tự nâng package installed.

Nếu update báo lỗi nguồn, phải hiểu dữ liệu nào đang cũ trước khi dùng candidate để quyết định. Một pin không tạo ra version chưa có trong dữ liệu hoặc archive khả dụng.

### 3.3. Mô phỏng trước lệnh thật

```text
apt-get --simulate install ten-goi=version-da-xac-nhan
```

Đây là cú pháp mẫu. Đọc toàn bộ gói sẽ được thêm, nâng, hạ hoặc gỡ. Mô phỏng không chạy maintainer script và không chứng minh ứng dụng chắc chắn tương thích với version mới/cũ.

Trong tương tác, apt là giao diện thuận tiện; với script, dùng công cụ và cách đọc output phù hợp như apt-get/apt-cache. Phạm vi giao diện được mô tả trong [apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

## 4. Hiểu version Debian trước khi so sánh

Định dạng khái quát:

```text
[epoch:]upstream-version[-debian-revision]
```

Epoch mặc định là 0 nếu không ghi. Revision đóng gói là một phần của version, không phải thông tin có thể bỏ tùy ý khi yêu cầu =version.

Một số ví dụ giả định:

| So sánh | Quan hệ |
| --- | --- |
| 1.10-1 và 1.9-1 | 1.10-1 mới hơn |
| 1.0~rc1-1 và 1.0-1 | Bản có ~rc1 đứng trước 1.0-1 |
| 1:1.0-1 và 2.0-1 | Bản có epoch 1 được so sau epoch mặc định 0 |

Không dùng sort chuỗi thông thường hay quy tắc semantic version để thay thuật toán của dpkg. Có thể hỏi trực tiếp:

```bash
if dpkg --compare-versions '1.0~rc1-1' lt '1.0-1'; then
    printf 'Bản rc đứng trước bản 1.0 theo quy tắc dpkg.\n'
fi
```

Lệnh compare chỉ trả kết quả so sánh, không đổi version installed. Quy tắc được mô tả tại [deb-version(7)](https://manpages.debian.org/bookworm/dpkg-dev/deb-version.7.en.html).

Khi ghi nhận version cần phục hồi, lưu nguyên chuỗi đầy đủ và architecture. Một tên package đơn lẻ chưa đủ mô tả artifact.

## 5. Đặt hold và bỏ hold

### 5.1. Giữ package có mục đích

```text
sudo apt-mark hold ten-goi
apt-mark showhold ten-goi
```

Hold dùng để ngăn package bị tự động cài/nâng/gỡ theo cơ chế tương ứng. Nó có thể hữu ích khi đang điều tra regression và cần một khoảng thời gian kiểm thử có kiểm soát.

Hold không làm mới metadata và không xóa các version mới khỏi policy. Candidate có thể vẫn mới hơn installed. Một dòng candidate mới không tự chứng minh hold đã thất bại.

Ý nghĩa hold/unhold được mô tả tại [apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

### 5.2. Hold khác auto/manual

auto/manual liên quan cách APT ghi nhận package được cài chủ động hay theo dependency, ảnh hưởng đánh giá autoremove. Nó không đồng nghĩa giữ version.

| Trạng thái | Mục đích |
| --- | --- |
| manual | Gói được chủ động giữ như một yêu cầu sử dụng |
| auto | Gói được quản lý như dependency tự động |
| hold | Ngăn thay đổi tự động tương ứng đối với package |

Không dùng apt-mark manual để thay hold. Cũng không tự chuyển hàng loạt package sang manual chỉ để không thấy gợi ý autoremove.

### 5.3. Bỏ hold không tự nâng ngay

```text
sudo apt-mark unhold ten-goi
apt-mark showhold ten-goi
```

Unhold bỏ dấu giữ; nó không tự phát sinh giao dịch nâng package. Sau đó cần đọc lại policy và kế hoạch khi muốn cập nhật.

Một yêu cầu cài version tường minh hoặc công cụ được cấu hình bỏ qua hold có thể có hành vi khác một đợt cập nhật tự động thông thường. Vì vậy, không dùng hold như lời hứa package không thể thay đổi bằng bất cứ cách nào.

Quy trình dễ theo dõi là bỏ hold có chủ đích, kiểm tra chính sách còn lại, mô phỏng rồi mới thực hiện thay đổi cần thiết.

### 5.4. Mỗi hold cần có điểm rà soát

Ghi ít nhất:

- Package/version và lý do.
- Sự cố hoặc kết quả kiểm thử liên quan.
- Ai theo dõi và thời điểm rà soát.
- Điều kiện gỡ hold.
- Cách theo dõi bản vá cần thiết trong thời gian giữ.

Hold có thể trì hoãn cả bản sửa bảo mật phù hợp. Giữ package vô thời hạn mà không theo dõi không phải cách bảo đảm ổn định.

## 6. Pin bằng APT preferences

### 6.1. File và cấu trúc record

Các vị trí quản trị thường dùng là /etc/apt/preferences và /etc/apt/preferences.d/. Một file riêng cho một mục đích giúp xem và hoàn tác rõ hơn.

Đoạn minh họa cho package giả định, không ghi nguyên văn lên máy:

```text
Package: demo-client
Pin: version 2.4.1-1ubuntu1
Pin-Priority: 900
```

Ba field trả lời:

- Package: rule áp dụng cho package nào.
- Pin: version hoặc thuộc tính nguồn nào được khớp.
- Pin-Priority: mức ưu tiên gán cho các version khớp.

Filename trong preferences.d phải tuân quy tắc APT, thường dùng hậu tố .pref và ký tự tên đơn giản. Các record được tách bằng dòng trống. Không đặt bản sao lưu vẫn có tên hợp lệ trong thư mục này rồi nghĩ APT sẽ tự biết bỏ qua.

Định dạng và việc chọn version được mô tả tại [apt_preferences(5)](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).

### 6.2. Các priority cần nhận diện

Những giá trị dưới đây là các mốc phổ biến, không phải trạng thái cố định cho mọi máy:

| Priority | Ý nghĩa thường gặp |
| --- | --- |
| 100 | Bản installed hoặc một số archive có chính sách đặc biệt |
| 500 | Version từ nguồn thông thường khi không có ưu tiên target release riêng |
| 990 | Version thuộc target release khi được cấu hình tương ứng |
| 1 | Một số nguồn NotAutomatic hoặc version chưa được phased cho máy |
| Số âm | Ngăn version khớp được chọn theo chính sách đó |
| 900 trong bài | Một ưu tiên cụ thể cao hơn 500, không tự mở downgrade theo mặc định |
| Trên 1000 | Có thể cho phép chính sách chọn version dẫn tới downgrade |

Không dùng priority 0 trong ví dụ vì hành vi của mức này không được định nghĩa như một chính sách nên dựa vào.

Khi các mức ưu tiên bằng nhau, APT xét version theo quy tắc của hệ quản lý gói. Còn có các ràng buộc như dependency và quy tắc không tự downgrade ở mức thông thường.

Các mốc phải được đọc trong cấu hình hiệu lực. Nhiều rule, target release và metadata có thể làm kết quả khác dự đoán từ một file đơn lẻ.

### 6.3. Pin không phải khóa toàn bộ ứng dụng

Pin một package không tự giữ mọi library, plugin hoặc package cùng source. Nếu ứng dụng cần một tập version đồng bộ, phải xác định chính xác tập đó và đọc kế hoạch dependency.

Một exact-version pin có thể giữ không nhận revision sửa lỗi mới, kể cả khi version upstream nhìn giống nhau. Một pattern rộng lại có thể nhận version ngoài ý định. Chọn phạm vi phải dựa trên mục tiêu rõ ràng.

Đừng dùng Package: * cùng priority rất cao như cách đóng băng nhanh toàn máy. Nó tác động rộng hơn một package và có thể tạo kế hoạch gỡ/hạ version khó kiểm soát.

### 6.4. Sửa preferences không cần daemon-reload

APT đọc preferences khi tính chính sách. Sau khi sửa file, dùng apt-cache policy để kiểm tra, không cần systemctl daemon-reload.

Không cần apt update chỉ để APT nhận nội dung pin mới. Update cần khi muốn làm mới metadata nguồn; đó là công việc khác.

Đọc priority của version trong policy. Một dòng nguồn bên dưới có thể vẫn hiện priority nguồn gốc, trong khi priority hiệu lực của version đã được pin. Đừng chỉ nhìn một con số 500 ở dòng mirror rồi kết luận rule không có hiệu lực.

## 7. Pin theo version, release và origin

### 7.1. Pin version

```text
Package: demo-client
Pin: version 2.4.1-1ubuntu1
Pin-Priority: 900
```

Exact version giúp ý định dễ đối chiếu. Pattern version có thể dùng trong preferences, nhưng cần hiểu nó khớp chuỗi version nào và kiểm tra kết quả thay vì suy từ tên “nhánh ổn định”.

Pin version không làm DEB luôn còn tải được. Một repository thông thường có thể ngừng cung cấp một bản cũ.

### 7.2. Pin release

Release metadata có các thuộc tính như origin/vendor, archive/suite, codename, label và component. Ví dụ cú pháp minh họa:

```text
Package: demo-client
Pin: release o=Ubuntu
Pin-Priority: 700
```

Không áp dụng mẫu này trước khi đọc các giá trị release mà policy thực sự báo. Một rule rộng theo vendor không tự giới hạn đúng pocket hoặc version bạn đang cần.

Không dùng pinning để hợp thức hóa việc trộn tùy tiện gói của hai bản Ubuntu. Priority chỉ tác động lựa chọn; nó không sửa ABI, script hoặc cấu hình khác nhau giữa các release.

### 7.3. Pin origin không phải Origin trong Release

Ví dụ cú pháp:

```text
Package: demo-client
Pin: origin "mirror.example.net"
Pin-Priority: 700
```

origin ở dạng này khớp hostname nguồn. Nó khác field Origin trong metadata Release, nơi có thể ghi tên như Ubuntu.

Đây là khác biệt thực tế khi đổi mirror: pin theo hostname có thể hết khớp dù nội dung archive vẫn là Ubuntu. Không dùng domain mẫu example.net như một nguồn thật hoặc thêm nó vào cấu hình máy.

## 8. Tách hiệu ứng của hold và pin bằng dữ kiện giả định

Mọi dòng dưới đây là các ca độc lập, không phải lịch sử thật của một package Ubuntu:

```text
Installed: demo-client 2.0-1
Available: 2.0-1 và 2.1-1
Priority thông thường: 500
Không có ràng buộc dependency khác
```

| Chính sách | Nhận định |
| --- | --- |
| Không hold, không pin riêng | Candidate thường là 2.1-1 |
| Chỉ hold | Thay đổi tự động bị giữ; policy vẫn có thể cho thấy candidate 2.1-1 |
| Pin đúng 2.0-1 ở 900, không hold | 2.0-1 được ưu tiên hơn bản 2.1-1 ở 500 |
| Bỏ hold nhưng pin 900 còn | Việc bỏ hold chưa trả lựa chọn về như không pin |
| Bỏ pin nhưng hold còn | Candidate có thể đổi nhưng thay đổi tự động vẫn chịu hold |

Biến thể riêng: nếu installed đã là 2.1-1, pin 2.0-1 ở 900 không có nghĩa APT sẽ tự downgrade về 2.0-1. Mức ưu tiên phải được xét cùng quy tắc downgrade.

Dùng priority 1001 có thể làm kế hoạch chọn bản thấp hơn, nhưng đó là quyền cho phép một hướng thay đổi nguy hiểm hơn, không phải bằng chứng ứng dụng chịu downgrade. Không thực hành mức này trên gói hệ thống.

## 9. Yêu cầu thay đổi version có chủ đích

### 9.1. Yêu cầu =version không tạo chính sách lâu dài

```text
sudo apt install ten-goi=version-day-du
```

Yêu cầu này chọn version trong giao dịch. Những lần sau có thể chọn version khác nếu không có hold/pin phù hợp.

APT phải có archive/version và giải được ràng buộc. Với ứng dụng chia nhiều gói, có thể cần một tập version cụ thể, không chỉ tên gói chính.

Cú pháp version và khả năng gây downgrade được mô tả tại [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 9.2. Quy trình cho nâng version có kiểm soát

1. Ghi installed version, architecture, hold và pin hiện có.
2. Kiểm tra nguồn/version đích cùng điều kiện dependency.
3. Đọc thay đổi ứng dụng, chuẩn bị backup và kiểm tra phục hồi phù hợp.
4. Bỏ hoặc điều chỉnh đúng chính sách tạm đang cản mục tiêu.
5. Mô phỏng tập thay đổi.
6. Thực hiện với kế hoạch thật đã đọc.
7. Kiểm tra package state, service/readiness và chức năng.
8. Ghi lại chính sách cuối cùng và lịch rà soát nếu còn giữ version.

Không bỏ mọi hold hoặc xóa toàn bộ preferences chỉ để một package được nâng.

### 9.3. Hạ version cần xét cả dữ liệu

Downgrade package không tự rollback database schema, nội dung file hoặc trạng thái ứng dụng đã được bản mới chuyển đổi.

Trước khi cân nhắc hạ:

- Xác nhận nhà phát hành hỗ trợ đường quay lại nào.
- Có archive, dependency và cấu hình phù hợp.
- Biết dữ liệu đã bị migration gì.
- Có backup/snapshot phục hồi đã được kiểm tra.
- Đánh giá tác động dừng dịch vụ và kiểm tra sau phục hồi.

Một lệnh apt chấp nhận version cũ không bảo đảm dịch vụ sẽ chạy đúng. Không dùng tùy chọn ép downgrade và tự xác nhận để né việc đọc kế hoạch.

### 9.4. Unhold hoặc xóa pin không tự rollback installed

Các thao tác này thay chính sách cho việc lựa chọn/thực thi sau, không tự đổi byte của chương trình đang installed. Muốn về một version khác cần giao dịch riêng và đánh giá tương thích tương ứng.

Ngược lại, khôi phục file pin từ backup cũng không tự đảo ngược các giao dịch đã diễn ra trong thời gian rule bị thay.


## 10. Phòng thực hành giới hạn ở package hello

### 10.1. Phạm vi

Bài dùng một tiện ích dòng lệnh nhỏ để quan sát chính sách, không thử hạ version của daemon hoặc thư viện hệ thống.

Thành phần sẽ tạo:

- Một lần cài mới hello từ nguồn Ubuntu đã xác minh.
- Hold tạm cho đúng hello.
- Một file /etc/apt/preferences.d/lab-hello-version.pref.
- Một thư mục ghi chép mới trong home.

Không thêm repository và không cần archive tự tạo hoặc bỏ kiểm tra chữ ký. Nếu kho chỉ cung cấp một version hello, vẫn kiểm tra được hold và priority của pin; không giả vờ đã quan sát một lần chặn nâng version chưa tồn tại.

### 10.2. Preflight không mượn chính sách có sẵn

Dùng máy ảo có snapshot, không có giao dịch package khác đang chạy:

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường với sudo cho bài này.\n' >&2
    exit 1
fi

audit_output=$(dpkg --audit 2>&1)
audit_code=$?
if [ "$audit_code" -ne 0 ] || [ -n "$audit_output" ]; then
    printf 'STOP: cần hiểu trạng thái dpkg trước khi thực hành.\n%s\n' \
        "$audit_output" >&2
    exit 1
fi

package_state=$(dpkg-query -W -f='${db:Status-Status}' hello 2>/dev/null)
case "$package_state" in
    ""|not-installed)
        ;;
    *)
        printf 'STOP: hello có trạng thái sẵn cần bảo toàn: %s\n' \
            "$package_state" >&2
        exit 1
        ;;
esac

hold_list=$(apt-mark showhold hello) || exit 1
if [ -n "$hold_list" ]; then
    printf 'STOP: hello đã có hold từ trước.\n' >&2
    exit 1
fi

pin_file=/etc/apt/preferences.d/lab-hello-version.pref
if sudo test -e "$pin_file" || sudo test -L "$pin_file"; then
    printf 'STOP: file pin của bài đã tồn tại.\n' >&2
    exit 1
fi

if [ ! -d /etc/apt/preferences.d ]; then
    printf 'STOP: môi trường preferences khác giả định.\n' >&2
    exit 1
fi

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS. Một trạng thái config-files vẫn là dữ liệu cũ, không purge để qua bước kiểm tra.

Ngoài ra, đọc policy và các preferences hiện có để xác nhận không có rule riêng khác đang điều khiển hello:

```bash
apt-cache policy hello

if [ -f /etc/apt/preferences ]; then
    sed -n '1,200p' /etc/apt/preferences
fi

find /etc/apt/preferences.d -maxdepth 1 -type f -print
```

Nếu có chính sách quản trị liên quan hello, dùng VM sạch khác hoặc chỉ đọc phần phân tích. Không xóa rule có sẵn của hệ thống.

### 10.3. Cài package mẫu sau khi đọc kế hoạch

```bash
sudo apt update
apt-cache policy hello
apt-get --simulate install hello
```

Đọc lỗi update và nguồn candidate. Nếu không có hello từ nguồn phù hợp, dừng để chẩn đoán; không thêm kho khác chỉ để làm bài.

Nếu kế hoạch có gỡ hoặc thay đổi package ngoài ý định, không chấp nhận. Với tập thay đổi đã hiểu:

```bash
sudo apt install hello
```

Không dùng -y. Sau khi hoàn tất:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' hello

hello --version
```

Chỉ tiếp tục khi gói ở installed. Không dùng chu trình hold/pin để che một lỗi cấu hình package chưa xử lý xong.

### 10.4. Ghi nền cho các phần sau

```bash
lab_hello_version=$(dpkg-query -W -f='${Version}' hello)
printf 'Version hello trong bài: %s\n' "$lab_hello_version"

lab_version_dir=$(mktemp -d "$HOME/lab-apt-version.XXXXXX")
```

Xác nhận biến version không rỗng và thư mục mới đã tạo thành công. Giữ cùng phiên Bash.

```bash
apt-cache policy hello > "$lab_version_dir/policy.before.txt"
apt-mark showhold hello > "$lab_version_dir/hold.before.txt"

dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' \
    hello > "$lab_version_dir/state.before.txt"

printf 'Ghi chép tại: %s\n' "$lab_version_dir"
```

Đây là nền trước thay đổi hold/pin, sau lần cài mới của bài. Nó không phải backup toàn bộ hệ thống hoặc ứng dụng.

## 11. Thử hold và unhold riêng biệt

### 11.1. Đặt hold

```bash
sudo apt-mark hold hello
apt-mark showhold hello
apt-cache policy hello

dpkg-query -W -f='${Version}\t${db:Status-Abbrev}\n' hello
```

Kỳ vọng showhold liệt kê hello, còn version installed không tự đổi. Ký hiệu lựa chọn trong dpkg có thể phản ánh hold; đừng chỉ đòi mọi cột tiếp tục giống lúc chưa giữ.

Có thể đọc kế hoạch yêu cầu chung:

```bash
apt-get --simulate install hello
```

Không thực thi một thay đổi version ở bước này. Nếu chỉ có một version, mô phỏng có thể không có việc gì phải làm. Điều đó xác nhận không có thay đổi ở ca này, không chứng minh đã chặn một bản nâng mới.

Candidate trong policy vẫn là dữ kiện lựa chọn version, khác trạng thái hold. Ghi cả hai:

```bash
apt-mark showhold hello > "$lab_version_dir/hold.active.txt"
apt-cache policy hello > "$lab_version_dir/policy.held.txt"
```

### 11.2. Bỏ hold

```bash
sudo apt-mark unhold hello
apt-mark showhold hello
dpkg-query -W -f='${Version}\t${db:Status-Abbrev}\n' hello
```

showhold không còn dòng hello. Version installed vẫn giữ nguyên vì unhold không cài một bản mới.

Bài tiếp theo thử pin trong trạng thái không hold để hai hiệu ứng không bị trộn. Nếu bỏ qua bước này, không được kết luận kết quả solver chỉ do pin.

## 12. Tạo pin đúng version đang thử

### 12.1. Viết một rule hẹp

Xác nhận lại version và tên file của bài:

```bash
printf 'Package: hello; version: %s\n' "$lab_hello_version"
lab_pin_file=/etc/apt/preferences.d/lab-hello-version.pref
```

Chỉ ghi khi biến version đúng với installed hiện tại và file đích vẫn chưa có. Không dùng tên file này cho một chính sách cũ.

```bash
printf 'Package: hello\nPin: version %s\nPin-Priority: 900\n' \
    "$lab_hello_version" |
    sudo tee "$lab_pin_file" >/dev/null

sudo chown root:root "$lab_pin_file"
sudo chmod 0644 "$lab_pin_file"
```

Rule chỉ áp dụng hello và một version đầy đủ. Nó không chứa Package: * và không dùng mức cho phép downgrade tự động.

### 12.2. Kiểm tra chính sách hiệu lực

```bash
cat "$lab_pin_file"
apt-cache policy hello
apt-mark showhold hello

apt-get --simulate install hello
```

Cần quan sát priority hiệu lực của version khớp là 900 trong nền đơn giản của bài. showhold vẫn không có hello. Không có version installed nào tự đổi chỉ vì file preferences được tạo.

Lưu bằng chứng:

```bash
apt-cache policy hello > "$lab_version_dir/policy.pinned.txt"
dpkg-query -W -f='${Version}\n' hello
```

Nếu không thấy priority như dự tính, dừng để kiểm tra rule khác, tên file, version và cú pháp. Không tăng lên 1001 để làm con số “mạnh hơn”.

### 12.3. Đọc đúng giới hạn của thử nghiệm

Nếu chỉ có một version hello, candidate có thể không đổi trước/sau pin. Bằng chứng chính là rule đã được nạp và priority hiệu lực đổi.

Nếu sau này có version mới ở priority thấp hơn, chính sách có thể tiếp tục ưu tiên bản đã pin. Tuy nhiên, không cần chờ hoặc thêm nguồn cũ/mới để ép tình huống đó xuất hiện.

Tác động với nhiều version được phân tích bằng dữ kiện ở phần lý thuyết và bài tập. Không dùng package lõi có nhiều version để thay thế hello trong thao tác giữ/hạ trên máy đang dùng.

## 13. Gỡ chính sách đã tạo và kiểm tra lại

### 13.1. Đưa đúng file pin ra ngoài thư mục APT

Giữ file để xem lại nhưng không để APT tiếp tục đọc:

```bash
sudo mv -- \
    /etc/apt/preferences.d/lab-hello-version.pref \
    "$lab_version_dir/lab-hello-version.disabled.pref"

apt-cache policy hello
apt-mark showhold hello
```

Đích là thư mục riêng do mktemp tạo, không phải một file .pref khác vẫn nằm trong preferences.d.

Đọc candidate và priority trở lại theo chính sách nền. Version installed không tự đổi sau khi di chuyển file. Không cần restart APT hay systemd.

Nếu có sự thay đổi khác đồng thời, dùng policy và ghi chép để giải thích; không sửa các file preferences khác để ép output giống bài.

### 13.2. Kết thúc với package do bài cài mới

Xác nhận hello không còn hold. Nếu chính bài vẫn còn giữ nó, bỏ đúng hold đó:

```bash
sudo apt-mark unhold hello
apt-mark showhold hello
```

Đọc kế hoạch gỡ:

```bash
apt-get --simulate purge hello
```

Chỉ khi hello đúng là gói đã cài mới trong bài và kế hoạch có phạm vi đã hiểu:

```bash
sudo apt purge hello
```

Không purge một hello đã được sử dụng từ trước; preflight của bài đã yêu cầu không mượn package đó. Không chạy autoremove hàng loạt.

Kiểm tra kết thúc:

```bash
apt-mark showhold hello

if [ -e /etc/apt/preferences.d/lab-hello-version.pref ] ||
   [ -L /etc/apt/preferences.d/lab-hello-version.pref ]; then
    printf 'Còn file pin của bài: cần kiểm tra.\n'
else
    printf 'Không còn file pin được APT nạp từ bài.\n'
fi

dpkg-query -W -f='${db:Status-Status}\n' hello
dpkg --audit
```

Sau purge, dpkg-query có thể báo không còn bản ghi. Đây là dữ kiện bình thường, không cần cài lại để làm lệnh trả 0.

Ghi chép và file pin đã vô hiệu hóa còn ở home. Metadata APT và dependency đã được chấp nhận trong lần cài có thể còn; bài không hứa purge một gói sẽ khôi phục toàn bộ snapshot VM.

## 14. Quy trình áp dụng cho một thay đổi version thật

### 14.1. Chuẩn bị bằng chứng

Trước khi chỉnh chính sách của một package thật, cần một hồ sơ đủ để người khác hiểu:

| Mục | Cần ghi |
| --- | --- |
| Đối tượng | Package, architecture và các gói liên quan |
| Trạng thái hiện tại | Installed, candidate, hold, pin hiệu lực |
| Mục tiêu | Version đích và lý do |
| Khả dụng | Nguồn archive, xác thực và khả năng tải lại |
| Tương thích | Dependency, cấu hình và định dạng dữ liệu |
| Thực thi | Kế hoạch mô phỏng, thời điểm, kiểm tra sau thay đổi |
| Phục hồi | Backup/snapshot, artifact và điều kiện khôi phục |
| Chính sách cuối | Có còn hold/pin không, ai rà soát và khi nào |

Không chỉ lưu câu lệnh cuối. Hai máy có cùng tên package nhưng khác sources/pin/hold có thể tính kế hoạch khác nhau.

### 14.2. Khi muốn quay về cập nhật thông thường

Bỏ đúng hold và rule tạm thuộc thay đổi đó, rồi đọc lại:

```text
apt-mark showhold ten-goi
apt-cache policy ten-goi
apt-get --simulate install ten-goi
```

Đây là mẫu thao tác; thay tên thật và xem kế hoạch trước lệnh thực thi. Nếu candidate chưa trở lại như dự tính, kiểm tra policy khác và metadata, không mặc định lỗi của unhold.

Không gỡ toàn bộ hold của máy hoặc di chuyển mọi file preferences. Một chính sách của dịch vụ khác có thể đang phục vụ mục tiêu hợp lệ.

### 14.3. Khi version đích không còn trong repository

Một pin chỉ mô tả ưu tiên, không lưu artifact. Cần biết archive chính thức/snapshot hoặc gói đã lưu có phù hợp với hệ thống và chuỗi tin cậy không.

Không tải DEB từ một trang ngẫu nhiên chỉ vì tên version khớp. Cần xác thực nguồn, architecture và tập dependency. Giữ một version lâu dài còn cần kế hoạch bảo trì bảo mật, không chỉ giữ một bản copy.

### 14.4. Sau thay đổi package

Đọc trạng thái dpkg và thực hiện phép kiểm tra ứng dụng. Với daemon, cần xác nhận process mới chạy đúng version, cấu hình được nhận, readiness và chức năng phù hợp.

Một version trên đĩa đã đổi không luôn chứng minh mọi tiến trình đang chạy đã dùng mã mới. Việc cần reload, restart hoặc bước ứng dụng riêng phải theo tài liệu và kế hoạch vận hành.

## 15. Chẩn đoán package không đổi version

| Triệu chứng | Cần phân biệt | Hướng kiểm tra |
| --- | --- | --- |
| Candidate mới hơn nhưng installed giữ nguyên | Hold, chưa thực hiện giao dịch hoặc ràng buộc kế hoạch | showhold, mô phỏng, trạng thái |
| Unhold xong vẫn không nâng | Pin, dependency, phased update hoặc source | policy và resolver output |
| Pin có file nhưng không có hiệu lực | Tên file bị bỏ qua, sai package/version/architecture hoặc rule khác | Đọc preferences và priority hiệu lực |
| Chọn bản cũ dù version mới có trong bảng | Priority cao hơn ở bản cũ hoặc chính sách khác | So priority trước khi so version |
| Pin 900 bản cũ không làm downgrade | Quy tắc downgrade thông thường | Phân biệt ưu tiên với quyền chọn hướng hạ |
| Apt không tìm version yêu cầu | Metadata/nguồn không cung cấp archive đó | policy/madison và update |
| Báo held broken packages | Có thể là dependency không giải được, không nhất thiết showhold có tên | Đọc lỗi đầu tiên và tập ràng buộc |
| Giữ một package làm package khác không nâng được | Tập phụ thuộc cần đồng bộ | Xem dependency và kế hoạch toàn tập |
| Sau đổi mirror, pin origin hết tác dụng | Rule khớp hostname cũ | Phân biệt hostname với Release Origin |
| Package được kept back nhưng không có hold | Phasing hoặc giới hạn lệnh upgrade/dependency | Đọc thông báo, policy và kế hoạch cụ thể |

### 15.1. Kept back không đồng nghĩa apt-mark hold

APT có thể trì hoãn vì staged/phased update, hoặc một lệnh upgrade cụ thể không thực hiện loại thay đổi dependency cần thiết. Những trường hợp đó khác dấu hold chủ động.

Không tắt phasing hoặc chạy full-upgrade chỉ để làm danh sách cập nhật trống. Trước hết xác định nguyên nhân và tác động của lệnh đang định dùng.

### 15.2. Cẩn thận với nhiều preferences

APT có quy tắc khác nhau cho record cụ thể và record tổng quát. Không suy “file có tên đứng cuối luôn thắng mọi rule”.

Xem manual của bản cài và policy thực tế. Nếu có nhiều chính sách chồng nhau, giảm phạm vi và viết mục đích rõ thay vì thêm một rule mạnh hơn để che rule trước.

### 15.3. Không sửa cơ sở dữ liệu để làm mất hold

Dùng apt-mark và công cụ quản lý tương ứng. Không sửa tay /var/lib/dpkg/status hoặc xóa metadata APT để “xóa pin”.

Pin nằm trong preferences, hold là lựa chọn package; xóa cache không phải phương thức hoàn tác chính sách. Việc làm mất bằng chứng có thể khiến lần xử lý sau khó hơn.

## 16. Tình huống vận hành có giới hạn thời gian

Giả sử một ứng dụng giả định demo-api vừa gặp regression ở bản mới. Nhóm vận hành đã xác nhận một bản trước hoạt động đúng, có backup và artifact phù hợp.

Một cách mô tả chính sách tạm có thể là:

```text
Mục tiêu: duy trì tập package đã kiểm thử trong lúc điều tra regression.
Phạm vi: các package ứng dụng đã xác định, không phải toàn bộ hệ điều hành.
Cơ chế: hold hoặc pin phù hợp với mục tiêu được chọn.
Bằng chứng: installed/candidate, kế hoạch và phép kiểm tra nghiệp vụ.
Rà soát: theo thời điểm đã giao và khi có bản sửa/bản vá liên quan.
Điều kiện gỡ: bản thay thế vượt kiểm thử và có kế hoạch áp dụng.
```

Không mặc định phải dùng đồng thời cả hold lẫn pin. Chọn cơ chế đủ diễn đạt mục tiêu và ghi rõ nó. Nếu cần cả hai, phải giải thích tại sao và cách gỡ từng lớp.

Khi hết nguyên nhân giữ, quay lại cập nhật là một thay đổi có kế hoạch. Không để chính sách tạm trở thành một ngoại lệ không ai nhớ.

## 17. Bài tập tự kiểm tra

### 17.1. Câu hỏi

1. Cài ten-goi=version một lần có tự tạo một pin lưu bền không?
2. Hold có bắt buộc làm Candidate bằng Installed trong apt-cache policy không?
3. apt-mark manual có thay thế hold để giữ version không?
4. Unhold có tự cài version mới ngay không?
5. Một pin đúng version 900 có tự cho phép hạ installed về một bản thấp hơn không?
6. Vì sao không nên dùng Package: * với priority 1001 để “ổn định toàn máy”?
7. Pin: origin "mirror.example.net" có nghĩa khớp field Origin: Ubuntu trong Release không?
8. Có file pin đúng nhưng version trong kho đã bị gỡ. Pin có làm archive xuất hiện lại không?
9. Một thông báo held broken packages có đủ chứng minh package đang được apt-mark hold không?
10. Xóa pin có tự rollback một lần nâng version đã thực hiện trước đó không?
11. Downgrade package có tự đưa database schema về dạng cũ không?
12. Nếu kho chỉ có một version hello, thấy candidate không đổi sau pin có đủ kết luận rule chưa được nạp không?

### 17.2. Gợi ý đối chiếu

1. Không. Đó là yêu cầu cho giao dịch; chính sách lâu dài cần được thiết kế riêng.
2. Không. Hold và lựa chọn candidate là hai lớp cần đọc riêng.
3. Không. Manual/auto chủ yếu liên quan quản lý dependency và autoremove.
4. Không. Nó chỉ bỏ dấu giữ cho các thao tác sau.
5. Không theo quy tắc downgrade thông thường. Cần đọc chính sách và một kế hoạch hạ có chủ đích, không chỉ số 900.
6. Phạm vi rất rộng và mức trên 1000 có thể tạo downgrade; priority không bảo đảm tương thích hay giữ bảo mật.
7. Không. origin ở dạng đó khớp hostname; field Release Origin có ý nghĩa khác.
8. Không. Cần artifact và nguồn phù hợp còn khả dụng.
9. Không. Có thể chỉ là tập dependency không giải được; kiểm showhold và lỗi cụ thể.
10. Không. Đó là thay chính sách, không thực hiện giao dịch ngược.
11. Không. Cần đường phục hồi ứng dụng/dữ liệu phù hợp.
12. Không. Đọc priority hiệu lực; một version duy nhất có thể vẫn là cùng candidate.

### 17.3. Bài tập đọc priority

Các ca dưới đây độc lập, không cộng dồn installed giữa các ca. Giả định dependency đều đáp ứng và không có rule khác:

| Ca | Installed | Version/priority khả dụng | Chính sách bổ sung |
| --- | --- | --- | --- |
| A | 2.0-1 | 2.0-1:500, 2.1-1:500 | Không hold |
| B | 2.0-1 | 2.0-1:900, 2.1-1:500 | Không hold |
| C | 2.0-1 | 2.0-1:500, 2.1-1:500 | Có hold |
| D | 2.1-1 | 2.0-1:900, 2.1-1:500 | Không hold |
| E | 2.1-1 | 2.0-1:1001, 2.1-1:500 | Không hold |

Hãy giải thích lựa chọn thông thường và phân biệt candidate với việc giao dịch thực sự được thực hiện.

Tự đối chiếu:

- A: 2.1-1 được ưu tiên theo version khi priority bằng nhau.
- B: 2.0-1 có ưu tiên cao hơn.
- C: candidate có thể vẫn là 2.1-1, còn hold chặn thay đổi tự động tương ứng.
- D: không tự suy sẽ hạ về 2.0-1 chỉ vì 900 cao hơn 500; còn quy tắc downgrade.
- E: mức 1001 có thể dẫn tới lựa chọn hạ về 2.0-1. Điều này chỉ mô tả chính sách chọn gói, không chứng minh an toàn cho ứng dụng.

Không dòng nào trong bảng tự cài phần mềm chỉ vì policy đã được tính. Cần một yêu cầu thực thi và tập điều kiện hợp lệ.

## 18. Tiêu chí hoàn thành

Bạn hoàn thành khi giải thích được version installed, candidate, hold và pin đang đóng vai trò gì ở cùng một package.

Trong thực hành, cần có bằng chứng hello được giữ rồi bỏ hold, pin exact version được nạp với priority dự tính và file pin được đưa ra ngoài cấu hình khi kết thúc. Nếu chỉ có một version trong kho, ghi đúng giới hạn quan sát đó.

Kết thúc bài không còn hold hoặc file pin do bài để lại trong APT, và chỉ gỡ package đã được bài cài mới. Với công việc thật, mọi ngoại lệ giữ version cần lý do, người theo dõi và điều kiện kết thúc; thao tác nâng/hạ phải xét cả dependency lẫn trạng thái ứng dụng.
