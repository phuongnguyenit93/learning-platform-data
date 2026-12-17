# Cài gói DEB cục bộ và chuẩn bị gói cho môi trường hạn chế mạng

## 1. Mục tiêu và môi trường

Trong chương Gói APT của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn đưa phần mềm tới một máy Ubuntu khi không thể dựa vào việc tải trực tiếp trong lúc cài. Tình huống có thể là đường truyền yếu, chỉ có một cửa sổ được phép truy cập kho hoặc một máy đích hoàn toàn ngoại tuyến.

Sau bài học, bạn có thể:

- Đọc metadata của DEB trước khi đưa vào quy trình cài đặt.
- Dùng APT cài archive cục bộ và hiểu giới hạn giải dependency.
- Phân biệt tải một DEB với chuẩn bị toàn bộ kế hoạch cho máy đích.
- Tải trước trên đúng trạng thái máy rồi cài với tùy chọn không tải package.
- Chọn cách chuẩn bị khi máy đích không có mạng ngay từ đầu.
- Kiểm tra nguồn, tính toàn vẹn, trạng thái package và chức năng sau cài.

Thực hành dùng máy ảo Ubuntu, Bash, tài khoản thường có sudo và snapshot. Gói mẫu là GNU hello chưa cài trên VM. Không dùng daemon sản xuất, kernel hoặc gói điều khiển kết nối từ xa để thử.

Bài không yêu cầu thêm kho ngoài, đổi bản Ubuntu, bỏ xác thực hoặc vô hiệu hóa cơ chế bảo vệ mạng. Với nhánh ngắt mạng, dùng console của VM để không tự cắt phiên SSH đang cần.

Các lệnh là hướng dẫn để người học thực hiện trên Ubuntu; chúng không phải báo cáo đã được chạy trên một máy Ubuntu cụ thể khi biên soạn bài.

## 2. Ba tình huống khác nhau

| Tình huống | Cách tiếp cận phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Có một DEB cục bộ, máy vẫn có mạng | APT đọc DEB và có thể lấy dependency từ nguồn khả dụng | Nguồn của file, tương thích và kế hoạch |
| Máy được online trước nhưng cần cài lúc không có mạng | Dùng đúng máy/trạng thái đó để tải trước kế hoạch | Đủ archive, metadata và trạng thái không trôi |
| Máy đích hoàn toàn offline, máy khác có Internet | Tạo yêu cầu dựa trên máy đích hoặc dùng bản sao môi trường khớp | Tránh tính dependency theo nhầm máy tải hộ |

Có file cục bộ không đồng nghĩa giao dịch cài sẽ không truy cập mạng. APT vẫn có thể cần lấy dependency, còn script của package hoặc ứng dụng có thể có nhu cầu riêng.

Ngược lại, mất Internet không làm APT mất khả năng giải kế hoạch nếu metadata phù hợp và archive cần thiết đã có. Cần chuẩn bị đúng dữ liệu trước khi tới bước thực thi.

## 3. Kiểm tra một DEB trước khi cài

### 3.1. Định danh bằng control metadata

Tên file có thể bị đổi. Đọc thông tin bên trong:

```text
dpkg-deb --info ./tep-da-xac-minh.deb
dpkg-deb --field ./tep-da-xac-minh.deb Package Version Architecture Depends Pre-Depends
dpkg-deb --contents ./tep-da-xac-minh.deb
```

Đây là cú pháp minh họa; thay bằng đường dẫn đúng tới file có nguồn đã xác định. Không cần sudo để đọc một file mà tài khoản có quyền đọc.

| Dữ kiện | Câu hỏi cần trả lời |
| --- | --- |
| Package | Có đúng package cần triển khai không? |
| Version | Có đúng version đầy đủ đã chọn không? |
| Architecture | Có phù hợp với máy và mô hình đa kiến trúc không? |
| Depends/Pre-Depends | Cần các version/điều kiện nào? |
| Payload | Có đường dẫn và nội dung phù hợp với mục đích không? |
| Nguồn phân phối | Ai cung cấp và căn cứ nào để tin file? |

Không có Depends không đồng nghĩa package không thể cần môi trường, kernel feature hoặc dữ liệu ngoài để hoạt động. Metadata là một phần kiểm tra, không thay kiểm thử ứng dụng.

Các thao tác đọc archive được mô tả tại [dpkg-deb(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-deb.1.en.html).

### 3.2. Phù hợp bản phân phối và architecture

```bash
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures
```

Cùng hậu tố .deb không bảo đảm một package Debian hoặc bản Ubuntu khác phù hợp với máy hiện tại. Khác version thư viện, ABI, maintainer script và bố trí file có thể gây vấn đề.

Architecture=all biểu thị payload độc lập kiến trúc theo cách đóng gói, không phải lời hứa chạy được trên mọi bản Linux. Dependency của nó vẫn cần được đáp ứng.

Không thêm foreign architecture hoặc ép bỏ kiểm tra architecture chỉ để qua một lỗi. Trước hết chọn đúng archive cho nhu cầu thực sự.

### 3.3. Không chạy script chỉ để “xem có gì”

--info và --contents không thực hiện quy trình cài. Nếu muốn xem phần điều khiển, có thể trích vào một thư mục mới để đọc; không source hoặc chạy preinst/postinst như script thử.

Giải nén payload vào / cũng không phải một cách cài offline đúng. Nó không tạo đầy đủ bản ghi dpkg và không thực hiện đúng các bước cấu hình/trigger.

## 4. Cài DEB cục bộ bằng APT

### 4.1. Đường dẫn khác tên package

```text
sudo apt install ./tep-da-xac-minh.deb
```

./ hoặc đường dẫn tuyệt đối cho biết đây là archive cục bộ. Nếu chỉ gõ tên không có đường dẫn, APT có thể hiểu thành tên package để tìm trong metadata.

Dùng dấu nháy cho đường dẫn có khoảng trắng. Không dùng glob ./*.deb trong một thư mục tải lẫn nhiều phần mềm rồi chấp nhận toàn bộ.

APT đọc control metadata của file, kết hợp trạng thái máy và metadata nguồn để tính kế hoạch. Nếu có mạng và nguồn cung cấp phù hợp, nó có thể tải thêm dependency. Không phải mọi dependency đều nằm sẵn trong DEB chính.

### 4.2. Xem kế hoạch trước

```text
apt-get --simulate install ./tep-da-xac-minh.deb
```

Đọc tên/version của tất cả gói sẽ được thêm, nâng, hạ hoặc gỡ. Một tên DEB trong yêu cầu có thể dẫn tới nhiều thay đổi khác.

Mô phỏng không chạy maintainer script, không chứng minh archive sẽ đọc được hoàn toàn ở bước unpack và không chứng minh chức năng ứng dụng. Mô phỏng không đặc quyền có thể thiếu quyền đọc một phần cấu hình; chú ý cảnh báo.

Dấu hiệu cần dừng là kế hoạch thay thành phần lõi, gỡ gói ngoài ý định, đổi package đang hold hoặc yêu cầu vượt xác thực chưa có căn cứ.

### 4.3. So sánh với dpkg -i

| Cách gọi | Khả năng chính |
| --- | --- |
| apt install ./file.deb | Tính kế hoạch, giải dependency nếu dữ liệu/nguồn phù hợp, điều phối cài |
| dpkg -i ./file.deb | Xử lý archive ở mức máy cục bộ, không tự tìm và tải dependency từ kho |
| dpkg-deb --extract | Trích payload; không phải một lần cài package |

dpkg vẫn kiểm dependency. Khi thiếu điều kiện, package có thể còn unpacked hoặc chưa configure xong. Không dùng dpkg -i như bước bắt buộc trước APT nếu APT đã xử lý được file cục bộ.

Một lệnh sửa dependency sau đó có thể chọn gỡ chính package chưa cấu hình nếu đó là phương án solver tìm được. Vì vậy không chạy lệnh “fix” theo thói quen mà không đọc kế hoạch.

## 5. Tính toàn vẹn và nguồn tin cậy

### 5.1. Archive từ kho và file lấy thủ công

Trong luồng kho đã được cấu hình đúng, APT xác thực metadata Release/InRelease bằng key tin cậy. Hash trong metadata liên kết tới chỉ mục và package.

```text
Key đúng cho archive
    → metadata có chữ ký
        → hash của chỉ mục
            → hash của DEB
```

Cơ chế này khác việc mỗi DEB bắt buộc mang một chữ ký riêng mà apt mặc định kiểm. Cài bằng apt install ./file.deb không tự chứng minh file tải từ trang bất kỳ thuộc chuỗi tin cậy Ubuntu.

Xem [Ubuntu archive integrity verification](https://documentation.ubuntu.com/security/software-integrity/archive-verification/) và [apt-secure(8)](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

### 5.2. Hash trong lúc chuyển file

Một manifest SHA-256 giúp phát hiện file bị thay đổi hoặc hỏng so với bản đã chuẩn bị:

```text
sha256sum -- ./*.deb > SHA256SUMS
sha256sum --check SHA256SUMS
```

Chỉ dùng trong thư mục bundle đã kiểm kê, không áp dụng wildcard vào một thư mục không rõ nội dung.

Nếu kẻ khác thay được cả DEB lẫn manifest, việc check vẫn có thể thành công. Cần bảo vệ manifest hoặc đối chiếu digest/chữ ký qua một kênh tin cậy độc lập theo quy trình vận hành.

Hash tự tạo sau khi tải từ nguồn chưa xác minh không biến file đó thành đáng tin. Hai câu hỏi khác nhau là “file có giữ nguyên không?” và “file ban đầu có nguồn nào?”.

### 5.3. Offline không có nghĩa bỏ xác thực

Không tắt kiểm tra chữ ký, hash hoặc hạn metadata để vượt lỗi của một bộ tải đã cũ. Kiểm tra đồng hồ máy, nguồn, key và thời điểm chuẩn bị.

Một bộ gói đã chuẩn bị vài tháng trước không tự là bộ cập nhật bảo mật phù hợp ở hiện tại. Cần quản lý tuổi dữ liệu và chu kỳ làm mới.

## 6. Dependency được xác định theo máy đích

### 6.1. Vì sao tải trên máy khác có thể thiếu?

Dữ kiện giả định:

```text
app-demo 2.0 cần lib-demo >= 2.0
Máy đích: chưa có lib-demo phù hợp
Máy tải hộ: lib-demo 2.1 đã installed
```

Nếu chỉ chạy một lệnh tải theo kế hoạch của máy tải hộ, resolver có thể coi lib-demo đã được đáp ứng. Bộ archive thu được cho máy đó không nhất thiết đủ cho máy đích.

Cùng Ubuntu LTS và cùng architecture vẫn chưa bảo đảm cùng trạng thái package, sources, pin, hold hoặc cấu hình. Không lấy “máy tôi cài được” làm chứng minh cho máy offline khác.

### 6.2. Tải một package khác tải một kế hoạch

| Lệnh/ý định | Kết quả |
| --- | --- |
| apt-get download ten-goi=version | Tải DEB được chỉ định vào thư mục hiện tại |
| apt-get --download-only install ten-goi=version | Tải các archive cần cho kế hoạch của trạng thái máy đang tính |
| apt-get --no-download install ... | Không cho APT tải package trong lần thực thi đó |
| apt-get --simulate install ... | Tính trước thao tác; không cài |

download không tự thu toàn bộ dependency closure. --download-only tính theo installed state của máy sử dụng lệnh và có thể không tải những dependency đã được đáp ứng.

--reinstall một package cũng không tự yêu cầu tải lại mọi dependency đang installed. Không dựa vào nó để tạo một bộ “cài được trên mọi máy”.

Các chế độ được mô tả tại [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 6.3. Những phần dễ bị bỏ sót

- Pre-Depends, dependency có ràng buộc version và lựa chọn thay thế.
- Recommends được resolver của môi trường đó tính vào kế hoạch.
- Package cần nâng để thỏa ràng buộc dù đã installed.
- Hold/pin làm kế hoạch khác với máy tải hộ.
- Foreign architecture và metadata của architecture đó.
- Artifact bị dọn khỏi cache hoặc version đã rời repository.
- Script cài đặt hoặc chức năng ứng dụng cần dữ liệu ngoài.

Không thay bộ giải dependency bằng cách tự đọc một dòng Depends rồi tải vài tên gói theo phỏng đoán.

## 7. Các cách chuẩn bị theo mức hạn chế mạng

| Phương pháp | Thích hợp khi | Giới hạn |
| --- | --- | --- |
| Tải trước trên chính máy đích | Máy có cửa sổ online, cài sau | Phải giữ trạng thái và cache tới lúc cài |
| Bản sao VM khớp máy đích | Có thể tái tạo trạng thái để tính kế hoạch | Cần khớp package, nguồn, chính sách và metadata |
| Công cụ tạo yêu cầu trên máy đích, như apt-offline | Máy đích không có Internet nhưng có kênh chuyển file | Cần bootstrap công cụ, nhiều lượt chuyển và kiểm tra phiên bản |
| Kho APT nội bộ được quản lý | Nhiều máy cần cập nhật lặp lại trong mạng nội bộ | Cần xuất bản, xác thực, đồng bộ và vận hành kho |

Một thư mục DEB chưa tự trở thành repository APT có metadata và xác thực đầy đủ. Với triển khai lặp lại, một kho nội bộ có quản lý thường dễ truy vết hơn nhiều USB chứa file không rõ phiên bản.

Không thêm nguồn với trusted chỉ để APT chấp nhận một thư mục. Căn cứ tin cậy phải được thiết kế, không loại bỏ bằng một tùy chọn.

## 8. Những điều cần ghi cùng bộ gói

Một bundle có ích cần hơn các file .deb:

| Nhóm dữ kiện | Nội dung |
| --- | --- |
| Máy đích | ID môi trường, codename, architecture, thời điểm ghi trạng thái |
| Mục tiêu | Tên/version cần cài và mục đích |
| Cơ sở tính kế hoạch | Installed state, sources, hold/pin liên quan, thời điểm metadata |
| Artifact | Package, version, architecture, tên file, kích thước và hash |
| Nguồn | Archive/nhà phát hành và bằng chứng xác thực |
| Kế hoạch | Tập gói thêm/nâng/hạ/gỡ đã được chấp nhận |
| Thực thi | Phiên bản công cụ, lệnh, thời gian, log và kiểm tra sau |
| Phục hồi | Snapshot/backup phù hợp với ứng dụng và điều kiện quay lại |

Không xuất toàn bộ môi trường shell hoặc credential trong URL vào manifest dùng chia sẻ. Bản ghi cần đủ để lặp lại quyết định, không cần chứa thông tin bí mật ngoài mục đích.

## 9. --no-download có phạm vi cụ thể

--no-download ngăn APT tải package. Nó không phải tường lửa cho mọi tiến trình, không ngăn một maintainer script tự kết nối và không làm ứng dụng có đầy đủ dữ liệu runtime.

Với một môi trường thực sự không được truy cập mạng, cần cơ chế mạng của hạ tầng áp dụng chính sách đó. Bài thử ngắt NIC trong hypervisor trên VM để quan sát, không sửa Netplan hoặc firewall của một máy đang làm việc.

Không phối hợp --ignore-missing để biến bộ gói thiếu thành một giao dịch có vẻ thành công. Trong quy trình kiểm tra tính đầy đủ, cần nhìn rõ lỗi thiếu archive và chuẩn bị lại đúng phần.

Mô phỏng thành công với --no-download cũng không thay việc thử cài trên một VM tương đương. Nó chủ yếu tính kế hoạch, không thực hiện mọi bước đọc/cache/script như lần thật.


## 10. Phòng thực hành: tải trước và cài DEB cục bộ khi không có mạng

### 10.1. Phạm vi ca thử

Ca này dùng chính một VM để tính và tải kế hoạch lúc online, rồi cài sau khi ngắt NIC của VM. Nó tránh nhầm installed state giữa hai máy và giúp chứng minh việc cài không cần APT lấy thêm package.

Gói hello phải chưa có trước bài. Sẽ tạo một thư mục ghi chép trong home và một cache riêng dưới /var/tmp; không dùng hoặc dọn cache chung của máy.

Không đổi nguồn APT, pin, hold, Netplan hoặc firewall. Dùng console trong hypervisor và snapshot VM trước thao tác package. Nếu chỉ đang có SSH mà không có console, không làm bước ngắt NIC.

### 10.2. Preflight

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường với sudo.\n' >&2
    exit 1
fi

if ! getent passwd _apt >/dev/null; then
    printf 'STOP: không có tài khoản sandbox _apt như giả định Ubuntu.\n' >&2
    exit 1
fi

audit_output=$(dpkg --audit 2>&1)
audit_code=$?
if [ "$audit_code" -ne 0 ] || [ -n "$audit_output" ]; then
    printf 'STOP: cần hiểu tình trạng dpkg trước khi làm bài.\n%s\n' \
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
    printf 'STOP: hello có hold từ trước.\n' >&2
    exit 1
fi

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS. Còn config-files cũng là trạng thái có sẵn; không purge để vượt kiểm tra.

Đọc policy để xác nhận không có pin hoặc nguồn ngoài đang điều khiển hello. Nếu môi trường đã tùy biến phức tạp, dùng VM sạch khác thay vì xóa chính sách có sẵn.

### 10.3. Ghi nền và chọn version

```bash
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures

sudo apt update
LC_ALL=C apt-cache policy hello
apt-cache depends hello
```

Nếu update có lỗi nguồn/chữ ký, dừng để xác định metadata đang dùng có còn mới và hợp lệ không.

Lấy candidate cho ca thử trong cùng phiên Bash:

```bash
lab_deb_version=$(LC_ALL=C apt-cache policy hello |
    awk '/^[[:space:]]*Candidate:/ {print $2; exit}')

printf 'Version chuẩn bị: %s\n' "$lab_deb_version"
```

Chỉ tiếp tục khi có version thật, không rỗng và không phải (none). Đối chiếu nguồn/version bằng mắt từ policy, không chỉ tin một dòng đã trích.

```bash
apt-get --simulate --no-remove install "hello=$lab_deb_version"
```

Ca cơ bản mong đợi chỉ thêm hello hoặc các dependency nhỏ đã hiểu, không gỡ/hạ package và không đổi thành phần lõi. Nếu kế hoạch nâng thư viện nền hoặc thay đổi rộng, chọn nền VM phù hợp hơn hoặc xử lý như một công việc riêng; không chấp nhận để bài đi tiếp.

### 10.4. Tạo thư mục riêng

```bash
lab_deb_notes=$(mktemp -d "$HOME/lab-deb-offline.XXXXXX")
lab_deb_root=$(sudo mktemp -d /var/tmp/lab-apt-debs.XXXXXX)
```

Kiểm tra cả hai biến là đường dẫn mới hợp lệ từ lệnh thành công. Không tiếp tục với biến rỗng. Ghi đường dẫn để tìm lại sau khi thay phiên shell.

```bash
printf 'Ghi chép: %s\nCache root: %s\n' \
    "$lab_deb_notes" "$lab_deb_root"

lab_deb_cache="$lab_deb_root/archives"

sudo chmod 0755 "$lab_deb_root"
sudo install -d -o root -g root -m 0755 "$lab_deb_cache"
sudo install -d -o _apt -g root -m 0700 "$lab_deb_cache/partial"
```

Cache do root quản lý, có đường đi cho sandbox _apt và không chứa secret. Không đổi quyền home hoặc cache chung thành 777 để chữa lỗi đọc file.

Lưu dữ kiện trước tải:

```bash
cat /etc/os-release > "$lab_deb_notes/os-release.txt"
dpkg --print-architecture > "$lab_deb_notes/architecture.txt"
apt-cache policy hello > "$lab_deb_notes/policy.txt"
apt-mark showhold > "$lab_deb_notes/holds.txt"

dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Status}\n' \
    > "$lab_deb_notes/packages.before.tsv"

printf 'hello=%s\n' "$lab_deb_version" > "$lab_deb_notes/request.txt"
```

Bản kê package chỉ ghi thông tin, không sao lưu payload hoặc dữ liệu ứng dụng. Sources/preferences có thông tin riêng phải được lưu theo phạm vi quản trị phù hợp nếu cần lặp lại chính xác môi trường.

### 10.5. Tải kế hoạch nhưng chưa cài

```bash
sudo apt-get \
    -o Dir::Cache::archives="$lab_deb_cache" \
    --download-only --no-remove \
    install "hello=$lab_deb_version"
```

Đọc kế hoạch thật trước xác nhận. Không dùng -y hoặc tùy chọn bỏ xác thực. Tùy cấu hình, APT dùng archive đã có hoặc tải các archive thiếu; cache này mới tạo nên dễ kiểm kê.

Sau thành công:

```bash
find "$lab_deb_cache" -maxdepth 1 -type f -name '*.deb' -print

dpkg-query -W -f='${db:Status-Status}\n' hello
```

Hello chưa được installed bởi --download-only. Truy vấn có thể không có bản ghi, đó là kết quả dự kiến.

Nếu không có DEB hoặc lệnh tải báo lỗi, không ngắt mạng rồi hy vọng APT tự giải quyết. Sửa nguyên nhân trong giai đoạn chuẩn bị.

### 10.6. Kiểm kê archive và tạo manifest

Thư mục cache mới phải chỉ có archive của kế hoạch đã chấp nhận. Nhận diện đúng DEB hello:

```bash
lab_hello_files=("$lab_deb_cache"/hello_*.deb)

if [ "${#lab_hello_files[@]}" -eq 1 ] &&
   [ -f "${lab_hello_files[0]}" ]; then
    lab_hello_deb="${lab_hello_files[0]}"
    printf 'DEB chính: %s\n' "$lab_hello_deb"
    dpkg-deb --field "$lab_hello_deb" Package Version Architecture Depends
else
    printf 'STOP: chưa xác nhận được đúng một DEB hello.\n' >&2
fi
```

Chỉ dùng lab_hello_deb ở phần sau khi nhánh xác nhận thành công. Đọc Package và Version từ control, không chỉ tên file.

Kiểm kê mọi DEB trong cache riêng:

```bash
for archive in "$lab_deb_cache"/*.deb; do
    [ -f "$archive" ] || continue
    printf 'FILE: %s\n' "$archive"
    dpkg-deb --field "$archive" Package Version Architecture
done > "$lab_deb_notes/archives.txt"

(
    cd -- "$lab_deb_cache" &&
    sha256sum -- ./*.deb
) > "$lab_deb_notes/SHA256SUMS"
```

Dòng hash dùng đường dẫn tương đối để dễ đối chiếu sau khi chuyển một bộ có cấu trúc giống nhau. Đọc lại cả inventory và manifest; nếu có file không thuộc kế hoạch, dừng để xác minh, không cài mọi file có trong thư mục.

```bash
cat "$lab_deb_notes/archives.txt"

(
    cd -- "$lab_deb_cache" &&
    sha256sum --check "$lab_deb_notes/SHA256SUMS"
)
```

Trong ca cùng một VM, manifest là bằng chứng file không đổi so với lúc chuẩn bị. Nếu chuyển sang máy khác, cần bảo vệ chính manifest và kiểm tra nhận diện môi trường đích.

## 11. Chuyển sang trạng thái không có mạng

### 11.1. Kiểm tra lần cuối khi còn online

```bash
apt-get --simulate --no-remove \
    -o Dir::Cache::archives="$lab_deb_cache" \
    install "$lab_hello_deb"
```

Ca này đưa DEB cục bộ làm đối tượng cài, còn cache riêng cung cấp các archive dependency cần thiết nếu có.

Kế hoạch phải phù hợp với lần tải trước. Không để APT/dpkg khác làm thay đổi trạng thái máy giữa chuẩn bị và cài. Nếu có thay đổi, tính và tải lại theo trạng thái mới.

Mô phỏng này không chứng minh cache đã đủ chỉ bằng việc resolver tìm ra phương án. Bằng chứng download-only thành công, kiểm kê file và thử cài ngoại tuyến bổ sung những phần khác nhau.

### 11.2. Ngắt NIC qua hypervisor

Từ console VM, tạm bỏ kết nối NIC ảo bằng chức năng của hypervisor. Giữ nguyên cấu hình guest.

Không làm bước này trên một phiên SSH duy nhất. Không xóa route, sửa Netplan, dừng dịch vụ mạng hoặc thay firewall để mô phỏng.

Nếu VM có nhiều NIC, hãy hiểu các đường ra còn lại. Ghi nhận chính xác trạng thái thử: không có Internet, không có mọi kết nối mạng, hoặc chỉ bị chặn một nguồn. Các trạng thái đó không tự đồng nghĩa.

Tùy chọn --no-download ở bước sau chỉ hạn chế APT tải package; việc NIC không có kết nối là điều kiện độc lập để quan sát phòng thực hành.

## 12. Cài từ DEB và cache đã chuẩn bị

### 12.1. Kiểm tra file ngay trước cài

```bash
(
    cd -- "$lab_deb_cache" &&
    sha256sum --check "$lab_deb_notes/SHA256SUMS"
)

dpkg-deb --field "$lab_hello_deb" Package Version Architecture
```

Nếu hash không khớp hoặc file mất, không bỏ kiểm tra để tiếp tục. Chuẩn bị lại bộ file có nguồn xác định.

### 12.2. Không cho APT tải thêm package

```bash
sudo apt-get \
    -o Dir::Cache::archives="$lab_deb_cache" \
    --no-download --no-remove \
    install "$lab_hello_deb"
```

Đọc kế hoạch thật. Không thêm --ignore-missing, tùy chọn force hoặc tắt xác thực. Với bộ archive đủ và trạng thái giữ nguyên, APT có thể dùng DEB cục bộ/cache để thực thi.

--no-remove làm lệnh dừng nếu kế hoạch yêu cầu gỡ package. Nó không ngăn mọi loại nâng version hoặc mọi tác động của script; vẫn phải đọc kế hoạch.

Nếu lệnh thiếu archive hoặc không giải được dependency, ghi nguyên lỗi và dừng. Không chạy dpkg -i lặp lại để ép một trạng thái cấu hình dang dở.

### 12.3. Xác minh hai lớp

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' \
    hello

hello --version
hello
dpkg --audit
```

Cần thấy đúng version đã chuẩn bị, trạng thái installed và tiện ích chạy được. Lời chào có thể khác theo locale.

Chứng minh của ca này gồm: tải trước trên đúng trạng thái, archive giữ nguyên, NIC ở trạng thái thử đã ghi và giao dịch không cho APT tải thêm package. Không từ đó kết luận mọi ứng dụng có script tải dữ liệu ngoài đều cài offline được như hello.

Lưu bản kê sau cài:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Status}\n' \
    > "$lab_deb_notes/packages.after.tsv"
```

Đối chiếu với kế hoạch đã chấp nhận. Nếu phát hiện package ngoài dự kiến, điều tra giao dịch đồng thời và log; không tự gỡ hàng loạt theo một diff chưa hiểu.

## 13. Kết thúc phòng thực hành

Đọc kế hoạch gỡ đúng hello mà bài đã cài mới:

```bash
apt-get --simulate purge hello
```

Chỉ khi phạm vi đúng:

```bash
sudo apt purge hello
```

Không làm việc này nếu bạn đã bỏ qua preflight và dùng package có sẵn. Không autoremove toàn máy để dọn một bài thực hành.

Sau đó:

```bash
dpkg-query -W -f='${db:Status-Status}\n' hello
dpkg --audit

printf 'Giữ ghi chép tại: %s\n' "$lab_deb_notes"
printf 'Giữ cache bài tại: %s\n' "$lab_deb_root"
```

Không còn bản ghi hello sau purge có thể là bình thường. Giữ thư mục mới và cache riêng để xem lại; không cần xóa cache chung, lock hoặc metadata hệ thống.

Nối lại NIC bằng hypervisor nếu chính bài đã ngắt, và khôi phục đúng trạng thái kết nối ban đầu. Nếu VM vốn đã bị cô lập có chủ đích, không bật mạng trái với trạng thái đó.

Package dependency có thể còn sau khi gỡ hello; muốn về đúng ảnh máy ban đầu có thể dùng snapshot đã chuẩn bị. Purge một package không phải rollback toàn bộ VM.

## 14. Máy đích hoàn toàn offline: tạo yêu cầu từ máy đích

### 14.1. Vai trò của công cụ chuyên dụng

Một công cụ như apt-offline tách việc tạo yêu cầu ở máy đích khỏi việc tải ở máy có Internet. Máy tải hộ làm theo yêu cầu, không dùng installed state của chính nó để quyết định dependency cho máy đích.

Cần cài và kiểm tra công cụ cùng dependency trước khi đưa máy vào vùng cô lập, hoặc chuẩn bị bootstrap theo một phương án đã thử trên bản sao. Không giả định apt-offline đã có sẵn trên mọi Ubuntu.

Theo dõi version và tài liệu tại [dự án apt-offline](https://github.com/rickysarraf/apt-offline). Nhánh này độc lập với cache riêng của ca VM phía trên.

### 14.2. Hai vòng chuyển dữ liệu

Dùng một thư mục trao đổi mới, được kiểm soát; các lệnh bên dưới chạy trong thư mục đó ở đúng máy được ghi nhãn. Chuyển đúng file qua kênh được phép, kiểm tra tính toàn vẹn và giữ tên file nhất quán.

Vòng metadata:

```text
Máy đích:
  sudo apt-offline set index-request.sig --update

Máy có Internet, sau khi nhận request:
  apt-offline get index-request.sig --bundle index-data.zip

Máy đích, sau khi nhận bundle:
  sudo apt-offline install index-data.zip
```

Sau khi nhập metadata hợp lệ vào máy đích, đọc policy và kế hoạch rồi mới tạo yêu cầu package:

```text
Máy đích:
  apt-cache policy hello
  apt-get --simulate install hello
  sudo apt-offline set package-request.sig --install-packages hello

Máy có Internet:
  apt-offline get package-request.sig --bundle package-data.zip

Máy đích:
  sudo apt-offline install package-data.zip
  apt-get --simulate install hello
  sudo apt-get --no-download --no-remove install hello
```

Đây là bố cục nhiều máy, không phải một script chạy tất cả trên máy tải hộ. Kiểm tra cú pháp với --help của phiên bản đã cài.

### 14.3. Những điểm phải hiểu đúng

apt-offline install nhập dữ liệu APT đã mang về; không nhầm nó với việc hello đã được unpack/configure. Lệnh quản lý gói cuối cùng mới thực hiện yêu cầu cài.

Tệp request có hậu tố .sig là bản yêu cầu theo cách gọi của công cụ, không tự là chữ ký mật mã xác thực người gửi. Bảo vệ cả request và bundle trong lúc chuyển.

Không gộp một yêu cầu package dựa trên metadata rỗng/cũ rồi cho rằng bundle cập nhật ở cùng chuyến sẽ tự tính lại dependency. Hai vòng trên tạo yêu cầu package sau khi máy đích đã nhận metadata mới.

Giữ checksum/chữ ký được kiểm tra theo công cụ và phiên bản; không dùng tùy chọn bỏ kiểm tra. Một số chế độ kiểm tra DEB chặt hơn có yêu cầu riêng về APT/acquire, cần thử trong môi trường cô lập trước. Xem [apt-offline(8)](https://manpages.debian.org/bookworm/apt-offline/apt-offline.8.en.html).

Nếu trạng thái máy đích đổi hoặc metadata hết phù hợp trước lúc cài, tạo lại yêu cầu. Bundle không phải bộ cài phổ quát cho mọi máy Ubuntu.

## 15. Máy tải hộ là bản sao VM của máy đích

Nếu dùng bản sao thay cho request chuyên dụng, cần khớp ít nhất:

- Codename, architecture và foreign architecture.
- Installed package/version/state.
- Sources, preferences, hold và chính sách Recommends liên quan.
- Metadata dùng tính kế hoạch.
- Công cụ và cấu hình APT ảnh hưởng giao dịch.

Không chép file /var/lib/dpkg/status của máy khác đè vào máy đích để làm chúng “giống nhau”. Cơ sở dữ liệu phải phản ánh phần mềm thực trên chính máy đó.

Một clone khớp trạng thái ban đầu có thể tải trước và thử giao dịch. Sau đó chuyển archive, metadata/nguồn phù hợp hoặc request theo thiết kế đã chọn và xác minh lại ở máy đích.

Nếu bản sao vừa được nâng hệ thống trong lúc máy đích chưa nâng, sự tương đương đã mất. Đừng tiếp tục dùng danh sách archive của clone đó mà không tính lại.

Thử thành công trên clone là bằng chứng hữu ích nhưng còn cần kiểm tra ở máy đích; thiết bị, dữ liệu ứng dụng và cấu hình môi trường có thể khác.

## 16. Mở rộng thành kho APT nội bộ

Khi nhiều máy cần package lặp lại, một kho nội bộ có metadata và xác thực được quản lý có thể cung cấp điểm cập nhật nhất quán qua mạng nội bộ.

Cần thiết kế:

| Nội dung | Yêu cầu vận hành |
| --- | --- |
| Phạm vi | Series, architecture, component và tập package được cung cấp |
| Tính nhất quán | Metadata khớp payload trong suốt lúc xuất bản |
| Xác thực | Key đúng, phân phối key có kiểm soát, giới hạn bằng Signed-By |
| Vòng đời | Làm mới package/bản vá, giữ version cần tái triển khai |
| Thử nghiệm | Kiểm trên nhóm máy phù hợp trước triển khai rộng |
| Truy vết | Ghi ai xuất bản bộ nào, nguồn và thời điểm |
| Phục hồi | Khôi phục snapshot kho và trạng thái ứng dụng theo kế hoạch |

Một mạng kín vẫn cần quản lý nguồn và tuổi bản vá. Không coi việc server chỉ truy cập nội bộ là bằng chứng mọi nội dung đều đúng.

Bài này không yêu cầu tự xuất bản một repository hoặc cấu hình trusted cho thư mục. Đó là công việc triển khai riêng, rộng hơn cài một DEB cục bộ.

## 17. Chẩn đoán có cấu trúc

| Triệu chứng | Câu hỏi chính | Hướng xử lý |
| --- | --- | --- |
| Apt không nhận tên file | Có ./ hoặc đường dẫn rõ không? | Dùng đúng đường dẫn, xác minh file |
| Wrong architecture | Control metadata có phù hợp máy không? | Lấy đúng gói, không ép bỏ kiểm tra |
| Dependency không thỏa | Version yêu cầu có trong bundle/cache hoặc installed chưa? | Tính lại theo trạng thái máy đích |
| Download-only báo không có gì cần tải trên máy hộ | Dependency/package đã installed ở máy hộ? | Không dùng kết quả đó làm chứng minh cho máy đích |
| --no-download thiếu archive | File bị thiếu, dọn cache hoặc resolver chọn version khác? | So kế hoạch, manifest, metadata và trạng thái |
| Hash không khớp | File lỗi hoặc có thay đổi sau chuẩn bị? | Giữ kiểm tra và lấy lại từ nguồn đã xác minh |
| Unpacked/half-configured | Script hoặc điều kiện configure lỗi ở đâu? | Đọc lỗi đầu tiên; không giả định rollback tự động |
| Cài package thành công nhưng chức năng lỗi | Thiếu dữ liệu runtime, cấu hình, quyền hoặc dịch vụ? | Kiểm thử ứng dụng riêng |
| Metadata hết hạn | Bộ dữ liệu cũ hoặc đồng hồ sai? | Làm mới qua quy trình được phép, kiểm thời gian |
| Package cache có file nhưng APT vẫn cần tải | Có đúng version, architecture, tên/cache và nội dung không? | Đối chiếu kế hoạch với inventory, tránh đổi tên phỏng đoán |

Ghi lệnh, thời điểm và lỗi đầu tiên. Xem /var/log/apt/history.log, /var/log/apt/term.log và /var/log/dpkg.log theo cách lưu trữ của máy.

Không xóa lock đang được một tiến trình giữ, không sửa tay trạng thái dpkg và không dùng force để làm thiếu dependency trở thành một lần configure có vẻ hoàn tất.

Nếu một maintainer script cần mạng, đó là yêu cầu của package/quy trình triển khai cần giải quyết trước. --no-download không biến yêu cầu đó thành không tồn tại.

## 18. Bài tập tự kiểm tra

### 18.1. Câu hỏi

1. apt install ./app.deb có tự bảo đảm không dùng mạng không?
2. Đọc được DEB bằng dpkg-deb --info có đủ chứng minh nguồn file đáng tin không?
3. apt-get download app có tự lấy toàn bộ dependency cho mọi máy Ubuntu không?
4. Máy tải hộ cùng LTS và architecture có chắc tính đúng tập archive cho máy đích không?
5. --reinstall app có tự tải lại mọi dependency đã installed trên máy hộ không?
6. Mô phỏng thành công có chứng minh mọi maintainer script sẽ chạy offline không?
7. Một SHA256SUMS tự tạo đi cùng DEB qua USB có tự xác thực nhà phát hành nếu ai cũng sửa được cả hai không?
8. --no-download có phải tường lửa cho script cài đặt không?
9. Một request package dựa trên metadata rỗng có được sửa tự động chỉ nhờ tải metadata mới cùng chuyến không?
10. apt-offline install bundle có đồng nghĩa ứng dụng đã ở trạng thái installed không?
11. Chép mọi file từ /var/cache/apt/archives của một máy khác có bảo đảm bundle đầy đủ và phù hợp không?
12. Gói đã installed nhưng ứng dụng không chạy vì thiếu model/dữ liệu ngoài. Cần kiểm tra ở lớp nào?

### 18.2. Gợi ý đối chiếu

1. Không. APT có thể lấy dependency; script còn có nhu cầu riêng.
2. Không. Nó đọc định dạng/metadata, chưa xác thực nguồn.
3. Không. download tải gói được chỉ định, khác tính toàn bộ kế hoạch theo máy đích.
4. Không. Installed state, nguồn, pin/hold và metadata có thể khác.
5. Không. Dependency đã được đáp ứng không tự trở thành yêu cầu tải lại.
6. Không. Mô phỏng không thực hiện script và mọi bước runtime.
7. Không. Hash giúp phát hiện khác biệt so với manifest đáng tin; cần bảo vệ căn cứ so sánh.
8. Không. Nó hạn chế APT tải package, không chặn kết nối của mọi tiến trình.
9. Không. Nhập metadata phù hợp rồi tạo lại yêu cầu package theo dữ liệu đó.
10. Không. Đó là bước đưa dữ liệu về APT; cần giao dịch cài và kiểm tra sau.
11. Không. Cache có thể thiếu file, chứa package không liên quan hoặc khác version/architecture.
12. Kiểm dữ liệu và quy trình runtime của ứng dụng; thành công quản lý package chưa bao trùm chức năng đó.

### 18.3. Bài tập lập bundle theo trạng thái đích

Ba ca độc lập:

| Ca | Máy đích | Máy tải hộ | Nhu cầu |
| --- | --- | --- | --- |
| A | Có cửa sổ mạng trước giờ bảo trì | Không cần máy khác | Chuẩn bị một giao dịch rồi cài sau |
| B | Luôn offline, có apt-offline đã bootstrap | Có Internet, trạng thái package khác | Tạo yêu cầu đúng máy đích |
| C | Luôn offline, có clone khớp trạng thái | Clone được online trong vùng chuẩn bị | Thử một giao dịch trước chuyển |

Hãy chọn phương pháp, nêu bằng chứng về tính đầy đủ và một điều kiện buộc chuẩn bị lại.

Tự đối chiếu: A dùng download-only trên máy đích, cache riêng, metadata hợp lệ và thử no-download; trạng thái/cache đổi thì tính lại. B tạo request ở máy đích, nhập metadata trước yêu cầu package và kiểm tính toàn vẹn khi chuyển; request cũ sau thay đổi trạng thái cần làm lại. C kiểm sự tương đương của clone rồi thử kế hoạch; clone đã nâng lệch máy đích thì không còn căn cứ dùng nguyên bộ.

Không trộn các ca thành một chu trình buộc phải dùng cả ba cách.

## 19. Tiêu chí hoàn thành

Bạn hoàn thành khi phân biệt được archive chính, tập dependency theo máy đích, metadata và dữ liệu ứng dụng.

Trong ca VM, cần có version/architecture đúng, kế hoạch đã đọc, archive tải trước, inventory/hash, trạng thái mạng thử đã ghi và lần cài không tải thêm package thành công. Kiểm tra package state và chương trình, rồi chỉ gỡ phần bài đã cài mới và khôi phục đúng kết nối của bài.

Với máy offline thật, phải giải thích được yêu cầu được tính từ trạng thái nào, nguồn và manifest được tin bằng cách nào, bộ dữ liệu bao lâu và khi nào phải chuẩn bị lại. Một thư mục chứa DEB không tự là một kế hoạch cài đặt hoàn chỉnh.
