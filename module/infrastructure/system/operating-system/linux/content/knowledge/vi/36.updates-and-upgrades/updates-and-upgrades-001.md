# Phân biệt cập nhật gói, cập nhật kernel và nâng cấp bản phát hành

## Mục tiêu và môi trường

Bài này thuộc chương **Cập nhật và nâng cấp**, tập trung vào việc nhận diện đúng phạm vi thay đổi trước khi bảo trì Linux. Sau bài học, bạn có thể chọn thao tác phù hợp, biết khi nào cần khởi động lại và kiểm chứng kết quả bằng dữ liệu của hệ thống.

Môi trường thực hành là **Ubuntu 24.04 LTS (Noble)** trên máy ảo. Đây vẫn là nền tảng lab hợp lệ trong thời hạn hỗ trợ; không cần chuyển sang LTS mới hơn để học APT. Bản phát hành mới nhất và thời điểm cho phép nâng cấp là thông tin cần tra lại khi triển khai. Xem [vòng đời hỗ trợ Ubuntu](https://ubuntu.com/about/release-cycle).

## 1. Ba phạm vi thay đổi

| Thao tác | Đối tượng thay đổi | Có chuyển sang Ubuntu release khác không? | Điều cần kiểm chứng |
|---|---|---|---|
| Cập nhật gói | Chương trình, thư viện, công cụ hệ thống dạng gói | Không, nếu vẫn dùng kho của release hiện tại | Phiên bản gói và hoạt động của ứng dụng |
| Cập nhật kernel | Gói nhân Linux, module và thành phần liên quan | Không nhất thiết; thường nằm trong bảo trì release hiện tại | Kernel đã cài **và** kernel đang chạy |
| Nâng cấp bản phát hành | Nền tảng Ubuntu sang release kế tiếp được hỗ trợ | Có | Định danh release, khả năng khởi động và tương thích dịch vụ |

Kernel cũng được Ubuntu phân phối bằng gói. Vì thế một lần cập nhật gói có thể đồng thời cài kernel mới; đây không phải hai quy trình luôn tách rời. Ngược lại, chỉ thấy kernel đổi phiên bản chưa đủ kết luận Ubuntu đã đổi release. Ubuntu cung cấp HWE để đưa kernel mới hơn vào một LTS đang có. Xem [Ubuntu kernel lifecycle](https://ubuntu.com/kernel/lifecycle).

Cách gọi “nâng cấp hệ thống” dễ gây nhầm: phải nói rõ **nâng cấp các gói trong release hiện tại** hay **chuyển release**. Tài liệu Ubuntu phân biệt hai việc này và dùng công cụ riêng cho chuyển release. Xem [Managing your software](https://ubuntu.com/server/docs/tutorial/managing-software/).

## 2. Cập nhật gói: hiểu đúng các lệnh APT

### Chỉ mục khác với phần mềm đã cài

`apt update` tải lại thông tin gói từ các kho đã cấu hình. Nó không tự cài các phiên bản mới vừa tìm thấy. `apt upgrade` mới thực hiện cập nhật các gói đủ điều kiện. Trên Ubuntu 24.04, cấu hình kho mặc định dùng định dạng deb822 tại `/etc/apt/sources.list.d/ubuntu.sources`. Xem [hướng dẫn quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

| Lệnh | Ý nghĩa |
|---|---|
| `sudo apt update` | Làm mới chỉ mục gói |
| `apt list --upgradable` | Liệt kê gói có phiên bản cập nhật theo chỉ mục hiện có |
| `sudo apt upgrade` | Cập nhật gói; có thể thêm phụ thuộc mới nhưng không gỡ gói đã cài để giải quyết nâng cấp |
| `sudo apt full-upgrade` | Cho phép cả việc gỡ gói nếu cần giải quyết phụ thuộc |
| `sudo apt -s upgrade` | Mô phỏng kế hoạch, không thực hiện cài đặt |

Tên `full-upgrade` không có nghĩa “sang Ubuntu mới”. Khi nguồn gói vẫn là Noble, nó giải quyết phụ thuộc trong các nguồn đó. Đọc danh sách gói sẽ gỡ trước khi chấp nhận. Xem [APT: apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

Một khác biệt cần nhớ: `apt-get upgrade` mặc định không thêm gói mới, còn `apt upgrade` có thể thêm phụ thuộc mới. `apt-get dist-upgrade` có thể thêm/gỡ gói để xử lý phụ thuộc; chữ `dist` cũng không tự chọn release Ubuntu kế tiếp. Cờ `-s` dùng cho mô phỏng, không phải phép thử bảo đảm mọi bước cài thật sẽ thành công. Xem [APT: apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### “Mới hơn” không chỉ là số phiên bản upstream

Ubuntu thường đưa bản vá bảo mật trở lại phiên bản phần mềm đang duy trì, gọi là **backport bản vá**. Vì vậy số phiên bản upstream không đổi lớn không đồng nghĩa gói chưa được vá. Cần xét đầy đủ phiên bản gói Ubuntu và thông tin bảo mật liên quan. Backport bản vá bảo mật cũng không đồng nghĩa phải bật kho `-backports`. Xem [Ubuntu Security updates](https://documentation.ubuntu.com/security/security-updates/).

Nếu gói bị “kept back”, đừng lập tức dùng `full-upgrade` hoặc ép cài từng gói. Nguyên nhân có thể là phụ thuộc, chính sách giữ gói hoặc **phased updates**: bản cập nhật được triển khai theo từng nhóm máy. Với phasing, chờ đợt triển khai tiếp theo có thể là cách đúng. Xem [Ubuntu: apt upgrade and phased updates](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).

## 3. Cập nhật kernel: đã cài chưa có nghĩa đang chạy

Kernel điều khiển tài nguyên, thiết bị và các cơ chế nền tảng của hệ thống. Một kernel mới được cài xuống đĩa không thay thế ngay kernel đang chạy trong bộ nhớ. Trong quy trình cập nhật kernel thông thường, cần khởi động lại và boot vào kernel mới.

Phân biệt hai bằng chứng:

- `apt list --installed 'linux-image-*'`: các gói image kernel đã cài trên Ubuntu trong lab.
- `uname -r`: kernel **đang chạy**, không phải kernel mới nhất có trên đĩa.

Trong máy ảo, khởi động lại cả máy ảo để chuyển kernel; khởi động lại terminal hay một dịch vụ không thay thế kernel. Livepatch là cơ chế riêng có thể áp dụng một số bản vá bảo mật vào kernel đang chạy, không phải lý do để bỏ mọi kế hoạch reboot. Xem [Ubuntu: cập nhật và Livepatch](https://documentation.ubuntu.com/security/security-updates/).

**GA và HWE:** GA là dòng kernel của bản phát hành ban đầu; HWE cung cấp kernel mới hơn để hỗ trợ phần cứng trên cùng LTS. Không tự đổi dòng kernel chỉ để làm cho `uname -r` giống một máy khác. Máy Desktop, Server, OEM hoặc cloud có thể theo các dòng khác nhau. Xem [vòng đời và enablement stack](https://ubuntu.com/kernel/lifecycle).

Cũng cần phân biệt **point release** với chuyển release: `24.04.x` vẫn thuộc series Noble. Thông tin phiên bản hiển thị có thể đổi sau các cập nhật bảo trì mà không chuyển sang series mới. Xem [Ubuntu: series và pockets](https://ubuntu.com/server/docs/tutorial/managing-software/).

## 4. Nâng cấp bản phát hành: một thay đổi cần kế hoạch riêng

Chuyển sang LTS kế tiếp có thể đổi đồng thời thư viện nền, mặc định cấu hình và phiên bản dịch vụ. Đây không phải việc cần làm chỉ vì APT báo có gói mới. Trên Ubuntu Server, công cụ chuẩn là `do-release-upgrade`; nó xử lý cả những chuyển đổi cấu hình giữa các release.

Trước khi thực hiện cần có:

1. Bản sao lưu dữ liệu và cấu hình đã kiểm tra khả năng khôi phục.
2. Release notes và xác nhận phần mềm quan trọng hỗ trợ bản đích.
3. Hệ thống hiện tại được cập nhật đầy đủ, đủ dung lượng và đã xử lý yêu cầu reboot.
4. Cửa sổ bảo trì, nguồn điện/mạng ổn định và đường truy cập console dự phòng.
5. Kế hoạch xử lý PPA/kho bên thứ ba và kiểm tra dịch vụ sau chuyển đổi.

LTS nâng cấp trực tiếp theo LTS kế tiếp, không tùy ý bỏ qua nhiều LTS. Việc bản mới đã phát hành chưa bảo đảm nâng cấp LTS đã được mở ngay; thông thường phải chờ point release đầu tiên. Không dùng `-d` để ép một máy sản xuất nâng cấp, và không tự thay codename trong nguồn APT để giả lập quy trình này. Xem [hướng dẫn nâng cấp release Ubuntu](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

## 5. Một ví dụ xuyên suốt: bảo trì máy lab nhưng giữ Ubuntu 24.04 LTS

### Đề bài

Bạn có một máy ảo Ubuntu Server 24.04 LTS đang hoạt động, dùng các kho chính thức Noble và đã cài `curl`. Mục tiêu là cập nhật các gói được cung cấp cho release hiện tại, nhận diện cập nhật kernel nếu có và **không chuyển release**.

Có quyền `sudo`, bản sao lưu hoặc snapshot lab và quyền mở console máy ảo. Các lệnh cài đặt/reboot dưới đây có thay đổi thật; không sao chép chạy trên máy sản xuất ngoài kế hoạch bảo trì.

Không giả định có sẵn bản cập nhật kernel hoặc phiên bản `curl` cụ thể: kết quả phụ thuộc thời điểm chạy và trạng thái máy.

### Bước A: ghi nhận trạng thái ban đầu

Chạy trong terminal Bash của máy ảo:

```bash
grep -E '^(PRETTY_NAME|VERSION_ID|VERSION_CODENAME)=' /etc/os-release
uname -r
apt list --installed 'linux-image-*'
apt-cache policy curl
```

Ghi lại release/codename, kernel đang chạy, các image đã cài và hai mục `Installed`/`Candidate` của `curl`. Candidate là phiên bản APT lựa chọn theo cấu hình hiện tại, không phải lúc nào cũng là phiên bản upstream mới nhất.

### Bước B: làm mới thông tin rồi xem kế hoạch

```bash
sudo apt update
```

Đọc kết quả trước khi đi tiếp. Nếu có lỗi tải kho, DNS hoặc chữ ký, dừng để xử lý nguyên nhân; không coi chỉ mục cập nhật một phần là bằng chứng mọi gói đã mới nhất.

Sau khi cập nhật chỉ mục thành công:

```bash
apt list --upgradable
sudo apt -s upgrade
```

Đọc những gói sẽ cập nhật, gói mới, gói bị giữ lại và dung lượng cần thiết. Nếu xuất hiện `linux-image-...`, đó là dấu hiệu kế hoạch có cài image kernel, không phải bằng chứng kernel đã được thay trong bộ nhớ. Mô phỏng cũng không đặt trước trạng thái kho cho lần chạy thật.

### Bước C: cập nhật gói thật

Chỉ tiếp tục khi kế hoạch phù hợp:

```bash
sudo apt upgrade
```

Không dùng `-y` trong lab này để còn đọc và quyết định ở bước xác nhận. Không tự chuyển sang `full-upgrade` chỉ để có thông báo “0 not upgraded”.

Một số cập nhật thư viện cần khởi động lại dịch vụ; không phải cập nhật nào cũng cần reboot toàn máy. Ubuntu 24.04 có cơ chế `needrestart` có thể tự khởi động lại dịch vụ bị ảnh hưởng theo cấu hình mặc định. Do đó “không reboot” không đồng nghĩa “không gián đoạn”. Xem [Ubuntu: reboots và service restarts](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

### Bước D: kiểm tra yêu cầu reboot và kết quả

```bash
if [ -f /run/reboot-required ]; then
    cat /run/reboot-required
fi
```

Nếu file tồn tại, Ubuntu đã báo cần reboot. File không tồn tại không thay cho việc kiểm tra kernel đang chạy khi bạn vừa cài kernel mới. Cơ chế đánh dấu này được mô tả trong [hướng dẫn nâng cấp Ubuntu](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

Khi có kernel mới cần đưa vào sử dụng hoặc hệ thống yêu cầu reboot, lưu công việc rồi khởi động lại **máy ảo lab**:

```bash
sudo reboot
```

Sau khi máy trở lại, chạy lại các lệnh ở bước A và kiểm tra thêm:

```bash
curl --version
systemctl --failed
```

`systemctl --failed` giúp phát hiện unit lỗi, không thay thế phép thử chức năng của từng ứng dụng. Trong lab này, cần bảo đảm đăng nhập lại được và `curl` khởi chạy bình thường.

### Tự đối chiếu bằng chứng

| Quan sát sau bảo trì | Kết luận đúng |
|---|---|
| `curl` đổi phiên bản, codename vẫn `noble` | Có cập nhật gói, không có bằng chứng chuyển release |
| Có image kernel mới nhưng `uname -r` chưa đổi | Kernel đã cài và kernel đang chạy chưa đồng nhất; kiểm tra reboot và lựa chọn boot |
| Sau reboot, `uname -r` tương ứng image mới, vẫn `noble` | Đã chuyển sang kernel mới trên cùng Ubuntu release |
| Không có gói mới hoặc kernel không đổi | Có thể máy đã cập nhật; không cần tạo thay đổi để “đạt bài” |

Bài lab hoàn tất khi bạn giải thích được bằng chứng thực tế, không phải khi đạt một số phiên bản cố định.

## 6. Câu hỏi tự kiểm tra

1. Vì sao chỉ chạy `apt update` chưa đủ để nói đã vá các gói?
2. Vì sao `full-upgrade` trên các kho Noble không đồng nghĩa chuyển Ubuntu release?
3. Trong lab, bằng chứng nào tách được “kernel đã cài” khỏi “kernel đang chạy”?

**Gợi ý đối chiếu:** chỉ mục không phải nội dung gói; nguồn gói quyết định phạm vi APT đang làm việc; danh sách image đã cài và `uname -r` trả lời hai câu hỏi khác nhau.

## Ghi nhớ

- Cập nhật gói là bảo trì phần mềm; kernel cũng có thể nằm trong đợt cập nhật đó.
- Cài kernel mới thường cần reboot để sử dụng kernel mới.
- Nâng cấp release là chuyển nền tảng Ubuntu, cần công cụ và kế hoạch riêng.
- Luôn xác minh ba lớp độc lập: **release, gói đã cài, thành phần đang chạy**.

