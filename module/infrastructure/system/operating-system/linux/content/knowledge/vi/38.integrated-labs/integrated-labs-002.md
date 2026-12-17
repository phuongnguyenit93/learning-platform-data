# So sánh hai bản phân phối qua hệ thống gói, dịch vụ và vòng đời hỗ trợ

## 1. Mục tiêu và phạm vi

Bài thực hành tổng hợp này thuộc nội dung quản trị hệ điều hành Linux, lấy **Ubuntu Server 24.04 LTS (Noble)** làm môi trường chính và **Debian 13 (Trixie)** làm đối chứng. Hai phiên bản đều đang trong giai đoạn hỗ trợ tại mốc đối chiếu **16/12/2026**; Ubuntu 24.04 được chọn để giữ môi trường thực hành nhất quán, không phải vì đây là Ubuntu LTS mới nhất. Xác minh lại tình trạng hỗ trợ khi tổ chức lớp ở thời điểm khác. [Vòng đời Ubuntu](https://ubuntu.com/about/release-cycle), [thông tin Debian 13](https://www.debian.org/releases/trixie/).

Sau bài học, người học phải làm được:

- Nhận diện bản phân phối, phiên bản hệ điều hành, kiến trúc và nhân đang chạy bằng bằng chứng trên máy.
- Phân biệt gói đã cài, gói ứng viên và kho cung cấp gói; không đồng nhất APT với `dpkg`.
- Đọc kế hoạch cài gói mô phỏng, không thay đổi hệ thống gói.
- Lần theo một dịch vụ từ gói phần mềm tới unit systemd, trạng thái chạy và phản hồi HTTP.
- Đề xuất kế hoạch bảo trì có mốc thời gian, có điều kiện về phạm vi hỗ trợ.

**Đây là một lab đối chiếu cùng một ứng dụng trên hai máy, không phải hướng dẫn cài hai hệ điều hành.** Không cài hay gỡ gói thật; không thay repository, cấu hình mạng, nhân Linux hoặc trạng thái dịch vụ. Snap và Netplan không phải biến thử nghiệm trong bài này.

Thời lượng gợi ý: 75–90 phút. Kết quả cần nộp là một báo cáo ngắn kèm các đoạn đầu ra làm bằng chứng, không phải ảnh chụp mọi lệnh.

## 2. Tình huống và sản phẩm bàn giao

Nhóm vận hành có một dịch vụ web nội bộ dùng **nginx**, cần duy trì tới **31/12/2029**. Nhóm đã quen quản trị Ubuntu nhưng muốn biết chuyển sang Debian ảnh hưởng thế nào tới quy trình quản lý gói, chẩn đoán dịch vụ và kế hoạch hỗ trợ.

Ràng buộc của tình huống:

1. Chỉ khảo sát gói nginx dạng Debian package từ kho chính thức của từng bản phân phối.
2. Không dùng PPA, kho nginx bên thứ ba, container hoặc bản Snap để thay gói đang khảo sát.
3. Chưa có quyết định sử dụng Ubuntu Pro. Không được mặc nhiên tính ESM là đã kích hoạt.
4. Chưa có bằng chứng về phạm vi hỗ trợ từng gói trong Debian LTS. Không được xem nhãn LTS là cam kết bao phủ mọi gói, mọi kiến trúc.
5. Không đo hiệu năng trong lab này. Không kết luận bản phân phối nào nhanh hơn từ một lần gọi HTTP.

Báo cáo phải trả lời câu hỏi: **Quy trình nào dùng chung được, dữ kiện nào cần kiểm tra riêng và phải làm gì trước khi các mốc hỗ trợ thay đổi?**

Sản phẩm bàn giao gồm:

- Một bảng đối chiếu có nguồn cho từng dữ kiện quan trọng.
- Kết quả mô phỏng APT và nhận xét về giới hạn của mô phỏng.
- Một chuỗi bằng chứng `gói → unit → trạng thái → HTTP` cho mỗi máy.
- Một đề xuất chọn môi trường, kèm kế hoạch bảo trì và những điều còn phải xác minh.

## 3. Điều kiện bắt đầu và hàng rào an toàn

### 3.1. Hai máy đã được chuẩn bị

Dùng hai VM độc lập do người phụ trách phòng lab cung cấp:

| Thuộc tính | Máy U | Máy D |
|---|---|---|
| Hệ điều hành | Ubuntu Server 24.04 LTS | Debian 13 |
| Kiến trúc | amd64 | amd64 |
| Kiểu môi trường | VM khởi động đầy đủ, PID 1 là systemd | Tương tự máy U |
| Phần mềm có sẵn | nginx từ kho Ubuntu, curl | nginx từ kho Debian, curl |
| Dịch vụ ban đầu | nginx chạy, trả HTTP trên loopback | Tương tự máy U |
| Dữ liệu APT | Chỉ mục đã được chuẩn bị gần buổi học | Tương tự máy U |
| Khả năng khôi phục | Có snapshot và console VM | Có snapshot và console VM |

Cấu hình tài nguyên tương đương là đủ; bài không so sánh tốc độ. Dùng trang web thử nghiệm không chứa dữ liệu thật. Không đưa cổng HTTP của VM ra Internet.

Người phụ trách cần cung cấp thời điểm làm mới chỉ mục APT gần nhất. Nếu thiếu gói hoặc chỉ mục, ghi **chưa đủ điều kiện** và yêu cầu cấp lại máy lab chuẩn; không tự cài bổ sung trong bài này.

Không thay VM bằng môi trường có PID 1 không phải systemd, vì sẽ mất điều kiện so sánh quản lý dịch vụ. Không cần quyền quản trị để thực hiện phần lớn bước đọc. Nếu không được đọc journal hoặc cấu hình APT, ghi rõ giới hạn quyền thay vì tự mở rộng quyền.

### 3.2. Quy tắc thực hiện

- Chạy các lệnh trong terminal của **từng VM Linux**, không chạy trong terminal máy chủ Windows.
- Giữ nguyên `--simulate` ở mọi lệnh mô phỏng APT.
- Không chạy cài, gỡ, nâng cấp, restart, enable, disable hoặc chỉnh sửa file thật.
- Không tự làm mới chỉ mục APT giữa hai lần ghi bằng chứng. Lab so sánh trạng thái đã chuẩn bị, không kiểm tra kho trực tuyến mới nhất.
- Không đăng nguyên URI chứa mật khẩu, token, tên miền nội bộ hoặc journal có dữ liệu nhạy cảm. Che phần bí mật trước khi nộp.
- Các đầu ra dưới đây là tiêu chí để đọc kết quả, không phải tuyên bố rằng lab đã được chạy.

## 4. Khung đọc kết quả

Ubuntu và Debian trong lab đều dùng gói `.deb`, APT và `dpkg`. APT giải quyết lựa chọn phiên bản, nguồn gói và phụ thuộc; `dpkg` quản lý gói cục bộ ở tầng thấp hơn. Vì vậy, so sánh hai bản phân phối không nhất thiết là so sánh hai cú pháp cài gói khác nhau. [Quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/), [Debian Reference: quản lý gói](https://www.debian.org/doc/manuals/debian-reference/ch02.en.html).

Phân biệt bốn lớp thông tin:

| Lớp | Câu hỏi | Bằng chứng chính |
|---|---|---|
| Hệ điều hành | Đây là bản phân phối nào, phiên bản nào? | `/etc/os-release` |
| Gói | Máy đang cài bản nào, APT sẽ chọn bản nào? | `dpkg-query`, `apt-cache policy` |
| Dịch vụ | Unit có tồn tại, có chạy và có chính sách kích hoạt nào? | `systemctl show/cat/is-active/is-enabled` |
| Vận hành dài hạn | Phiên bản và gói còn được bảo trì tới đâu? | Trang vòng đời, chính sách bảo mật chính thức |

Nhân hiển thị bởi `uname -r` không thay thế nhận diện phiên bản hệ điều hành. Tương tự, thấy `active` không đủ để kết luận ứng dụng đáp ứng đúng yêu cầu của người dùng.

---

## 5. Phần thực hành

Thực hiện lần lượt A–E trên cả hai máy. Luôn ghi rõ cột **U** hay **D**, thời điểm thu thập và tên lệnh tạo bằng chứng.

### A. Chốt danh tính và điều kiện so sánh

Chạy:

```bash
date -Is
cat /etc/os-release
uname -r
dpkg --print-architecture
ps -p 1 -o comm=
apt --version
systemctl --version
```

Ghi các trường:

- `ID`, `VERSION_ID`, `VERSION_CODENAME`.
- Kiến trúc do `dpkg` báo.
- Kernel đang chạy.
- Tên tiến trình PID 1.
- Phiên bản APT và systemd ở dòng đầu tương ứng.

**Điểm dừng:** nếu không đúng Ubuntu 24.04 hoặc Debian 13, kiến trúc không cùng amd64, hoặc PID 1 không phải systemd, ghi lệch điều kiện và dừng phần đối chiếu chuẩn. Không sửa `os-release` để làm dữ liệu khớp đề.

Câu hỏi A:

1. Những dữ kiện nào cho biết bản phân phối? Dữ kiện nào chỉ nói về kernel?
2. Hai kernel khác nhau có tự động chứng minh máy này bảo mật hơn máy kia không?
3. Vì sao cần ghi cả phiên bản công cụ thay vì cho rằng cùng tên lệnh sẽ có mọi tùy chọn giống nhau?

### B. Đối chiếu gói đã cài và nguồn gói

#### B1. Tách trạng thái cục bộ khỏi ứng viên APT

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Status}\n' nginx nginx-common
apt-cache policy nginx
apt-cache show nginx
```

Với `dpkg-query`, lấy tên, phiên bản đầy đủ, kiến trúc và trạng thái. Phải thấy trạng thái `installed` của gói khảo sát. Với `apt-cache policy`, chép riêng:

- `Installed`: phiên bản đã cài.
- `Candidate`: phiên bản APT đang ưu tiên.
- Dòng nguồn và độ ưu tiên gắn với phiên bản ứng viên.

`apt-cache show` có thể in nhiều bản ghi. Chỉ lấy `Version`, `Depends`, `Recommends` của bản ghi khớp ứng viên; không ghép phụ thuộc của nhiều phiên bản thành một danh sách. `apt-cache` đọc dữ liệu cục bộ, nên kết quả không tự chứng minh kho đang ở trạng thái mới nhất. [apt-cache(8)](https://manpages.debian.org/trixie/apt/apt-cache.8.en.html), [dpkg-query(1)](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html).

Không yêu cầu hai máy có cùng số phiên bản nginx. Điều cần so sánh là cách đóng gói, nguồn, phụ thuộc và trạng thái thực tế.

#### B2. Đọc cấu hình nguồn, không chỉnh sửa

```bash
for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; do
    if [ -r "$f" ]; then
        printf '\n=== %s ===\n' "$f"
        cat "$f"
    fi
done
```

Chỉ tóm tắt stanza hoặc dòng đang bật liên quan tới nguồn ứng viên nginx. Với deb822, đọc `URIs`, `Suites`, `Components`, `Signed-By` và `Enabled` nếu có; với dạng một dòng, đọc trường tương đương. File `.list` và `.sources` là hai cách biểu diễn nguồn APT, không phải hai hệ thống gói khác nhau. Một stanza có `Enabled: no` không phải nguồn đang bật. [sources.list(5)](https://manpages.debian.org/trixie/apt/sources.list.5.en.html).

Ghi nhận:

| Câu hỏi | Máy U | Máy D |
|---|---|---|
| File nguồn chứa cấu hình liên quan | … | … |
| Suite/codename quan sát được | … | … |
| Component chứa ứng viên nginx | … | … |
| Nguồn ứng viên có thuộc kho chính thức không? | Bằng chứng hoặc chưa xác minh | Bằng chứng hoặc chưa xác minh |
| Thời điểm làm mới chỉ mục do người phụ trách cung cấp | … | … |

Không suy ra nguồn chỉ từ đuôi phiên bản có chữ `ubuntu` hay `deb`. Đối chiếu bảng policy với cấu hình repository. Nếu ứng viên đến từ nguồn bên thứ ba, đánh dấu không đạt điều kiện lab; không đổi nguồn ngay trong buổi khảo sát.

#### B3. Lần theo gói tới file dịch vụ

```bash
dpkg-query -L nginx nginx-common
systemctl show nginx.service -p FragmentPath -p DropInPaths
systemctl cat nginx.service --no-pager
```

Tìm file thực thi nginx và file `nginx.service` trong danh sách gói. Chọn một đường dẫn vừa quan sát rồi tra chủ sở hữu:

```bash
# Chỉ dùng dòng sau nếu đường dẫn này thực sự có trong đầu ra của máy:
dpkg-query -S /usr/sbin/nginx
```

Với đường dẫn unit, dùng `dpkg-query -S` tương tự nhưng thay bằng đường dẫn thực tế, không tự giả định là `/lib` hay `/usr/lib`.

Nếu đường dẫn `FragmentPath` khác cách viết trong danh sách gói, kiểm tra khả năng liên kết thư mục `/lib` và `/usr/lib` trước khi kết luận unit không thuộc gói. Drop-in cục bộ có thể không do gói cung cấp. `dpkg-query -S` không xác định được chủ sở hữu một file chưa đủ để kết luận file đó độc hại. [Tra cứu file bằng dpkg trong tài liệu Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

Câu hỏi B:

1. Có trường hợp `Installed` khác `Candidate` không? Nếu có, bằng chứng cho thấy điều gì và chưa cho thấy điều gì?
2. Gói nào sở hữu unit trên mỗi máy? Có drop-in nào làm hai môi trường không còn tương đương?
3. Hai máy cùng dùng APT có nghĩa được phép sao chép nguồn Ubuntu sang Debian không? Giải thích theo dữ liệu đã thu.

### C. Mô phỏng kế hoạch gói, không cài thật

Ghi trạng thái gói trước khi mô phỏng:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' nginx nginx-common
apt-get --simulate install nginx
printf 'simulation_exit=%s\n' "$?"
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' nginx nginx-common
```

`--simulate` yêu cầu APT chỉ tính kế hoạch, không thực hiện thay đổi gói. Các dòng `Inst`, `Conf`, `Remv` lần lượt mô tả thao tác giải nén, cấu hình, gỡ **dự kiến**. Mô phỏng không khóa trạng thái hệ thống; tiến trình khác vẫn có thể thay đổi máy. Khi chạy bằng tài khoản thường, thiếu quyền đọc cấu hình có thể làm kết quả khác với một giao dịch có quyền đầy đủ. [apt-get(8), tùy chọn mô phỏng](https://manpages.debian.org/trixie/apt/apt-get.8.en.html).

Điền bảng:

| Trường cần đọc | Máy U | Máy D |
|---|---|---|
| Mã thoát mô phỏng | … | … |
| Số gói dự kiến nâng cấp/cài mới/gỡ | … | … |
| Có dòng `Inst`, `Conf`, `Remv` nào? | … | … |
| Phiên bản đích và nguồn phù hợp policy? | … | … |
| Trạng thái nginx trước/sau có đổi? | … | … |
| Cảnh báo về quyền hoặc dữ liệu thiếu | … | … |

Nếu nginx đã ở đúng ứng viên, kế hoạch không thay đổi gói là kết quả hợp lệ. Không gỡ nginx để ép mô phỏng sinh thêm dòng. Nếu không tìm thấy gói hoặc ứng viên là `(none)`, quay lại ghi nhận điều kiện nguồn/chỉ mục; không tự thêm kho.

**Giới hạn kết luận:** mô phỏng thành công không chứng minh tải gói, chạy maintainer script, khởi động dịch vụ hoặc tương thích ứng dụng sẽ thành công. Trong báo cáo, dùng cụm “kế hoạch dự kiến”, không viết “đã cài thành công”.

### D. Đối chiếu dịch vụ systemd và khả năng phục vụ HTTP

#### D1. Phân biệt tồn tại, đang chạy và chính sách kích hoạt

```bash
systemctl show nginx.service \
    -p LoadState -p ActiveState -p SubState \
    -p UnitFileState -p FragmentPath -p DropInPaths

systemctl is-active nginx.service
printf 'is_active_exit=%s\n' "$?"

systemctl is-enabled nginx.service
printf 'is_enabled_exit=%s\n' "$?"

systemctl status nginx.service --no-pager --full
```

Đọc trạng thái và mã thoát ngay sau lệnh tương ứng; không lấy mã thoát của một lệnh khác.

- `LoadState`: systemd có nạp được định nghĩa unit hay không.
- `ActiveState` và `SubState`: trạng thái hiện tại.
- `UnitFileState`: trạng thái enablement; không thay thế trạng thái đang chạy.
- `FragmentPath`, `DropInPaths`: nơi lấy định nghĩa unit và phần bổ sung.

`is-enabled` có nhiều giá trị, không chỉ `enabled/disabled`; một số trạng thái như `static` cũng có quy tắc mã thoát riêng. Không gom mọi mã 0 thành “dịch vụ đang chạy”. [systemctl(1) của Debian 13](https://manpages.debian.org/trixie/systemd/systemctl.1.en.html).

Cùng một nhóm lệnh có thể dùng trên Ubuntu và Debian trong lab. Khác biệt cần tìm nằm ở unit, drop-in, trạng thái và cách đóng gói cụ thể, không được tự bịa một hệ thống quản lý dịch vụ khác cho Debian. [Quản lý unit systemd trên Ubuntu](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/manage-units-with-systemctl/).

#### D2. Đối chiếu với ứng dụng

```bash
curl --noproxy '*' --head --max-time 5 http://127.0.0.1/
printf 'curl_exit=%s\n' "$?"
journalctl -u nginx.service -b -n 20 --no-pager
```

Chỉ xem journal của dịch vụ trong lần khởi động hiện tại. Nếu quyền không đủ, ghi **không đọc được journal với tài khoản lab**. Không đưa log nhạy cảm vào báo cáo.

Ghi riêng mã thoát curl và dòng trạng thái HTTP:

- Có phản hồi HTTP không đồng nghĩa đã trả mã 200.
- Curl có thể kết thúc thành công dù HTTP là lỗi, vì lệnh này không dùng tùy chọn yêu cầu coi HTTP lỗi là thất bại.
- HTTP trên loopback không chứng minh máy khác truy cập được; bài không kiểm tra firewall, DNS hay mạng từ xa.
- Một lần phản hồi tốt không chứng minh cấu hình bảo mật hoặc độ sẵn sàng dài hạn.

Câu hỏi D:

1. Nếu `ActiveState=active` nhưng `UnitFileState=disabled`, có mâu thuẫn không?
2. Nếu enabled nhưng inactive, có được ghi “nginx đang chạy” không?
3. Nếu systemd báo active nhưng HTTP không đáp ứng yêu cầu, còn phải thu thập bằng chứng ở lớp nào?
4. Với hai máy lab, khác biệt nào có thể do image hoặc cấu hình quản trị thay vì bản phân phối?

Không restart để “thử chữa”. Kết quả không đúng baseline là một phát hiện cần mô tả, không phải lý do thay đổi máy trước khi lưu bằng chứng.

### E. Đối chiếu vòng đời và lập kế hoạch tới cuối năm 2029

Bảng sau là dữ kiện tham chiếu tại 16/12/2026, không phải kết quả suy ra từ terminal:

| Mục | Ubuntu 24.04 LTS | Debian 13 |
|---|---|---|
| Giai đoạn tại mốc đối chiếu | Trong bảo trì bảo mật tiêu chuẩn | Trong hỗ trợ Debian đầy đủ |
| Mốc kết thúc giai đoạn đó | Tháng 05/2029 | 09/08/2028 |
| Giai đoạn tiếp theo được công bố | ESM qua Ubuntu Pro tới tháng 05/2034 | Debian LTS tới 30/06/2030 |
| Điều không được mặc định | Đã có entitlement, đã bật ESM và mọi gói đều cùng phạm vi | Mọi gói và mọi kiến trúc đều được bao phủ trong LTS |

Nguồn cho các mốc: [Ubuntu release cycle](https://ubuntu.com/about/release-cycle), [Debian 13 release information](https://www.debian.org/releases/trixie/).

Ubuntu phân biệt bảo trì tiêu chuẩn cho Main với phạm vi ESM qua Ubuntu Pro; cần đối chiếu component của gói và quyền sử dụng dịch vụ thực tế. Không lấy mốc ESM làm mốc bảo trì tiêu chuẩn. [Chính sách ESM của Ubuntu](https://ubuntu.com/security/esm).

Debian LTS do nhóm LTS tiếp quản khi giai đoạn của nhóm Security kết thúc. Phạm vi kiến trúc có thể giảm; tại mốc đối chiếu, danh sách kiến trúc cho giai đoạn LTS của Debian 13 chưa được chốt trên trang LTS. Cần kiểm tra lại trước khi cam kết vận hành qua giai đoạn này. [Debian LTS](https://wiki.debian.org/LTS).

**Bài toán kế hoạch:** dự án cần tới 31/12/2029. Với mỗi lựa chọn, ghi:

1. Mốc nào tới trước ngày kết thúc dự án?
2. Phải nâng cấp sang bản còn được hỗ trợ hay có thể tiếp tục theo cơ chế mở rộng nào, với điều kiện gì?
3. Những gói nào cần kiểm tra phạm vi hỗ trợ, kể cả phụ thuộc quan trọng?
4. Ai chịu trách nhiệm kiểm chứng, thử tương thích và phê duyệt chuyển đổi?
5. Khi nào cần bắt đầu thử nghiệm, khi nào phải hoàn tất và phương án khôi phục là gì?

Chọn hạn nội bộ sớm hơn mốc hỗ trợ, chẳng hạn:

- Với Ubuntu 24.04 không dựa vào ESM: hoàn tất chuyển sang một LTS phù hợp đã kiểm thử **trước 31/03/2029**, thay vì chờ tới tháng 05/2029.
- Với Debian 13: hoàn tất đánh giá phạm vi LTS và quyết định chuyển giai đoạn/nâng cấp **trước 31/05/2028**, thay vì chờ tới 09/08/2028.

Đây là **hạn quản trị đề xuất của tình huống**, không phải lịch chính thức của nhà phát hành. Bài chỉ lập kế hoạch; không chạy nâng cấp hệ điều hành.

## 6. Mẫu báo cáo đối chiếu

Không điền bằng phỏng đoán. Với ô chưa có bằng chứng, ghi “chưa xác minh” và nêu cách xác minh.

| Tiêu chí | Ubuntu U | Debian D | Bằng chứng và ý nghĩa |
|---|---|---|---|
| ID / phiên bản / codename | … | … | `os-release` |
| Kernel / kiến trúc / PID 1 | … | … | Không dùng kernel thay ID hệ điều hành |
| APT / systemd | … | … | Ghi phiên bản thực tế |
| nginx đã cài | … | … | Phiên bản đầy đủ từ dpkg |
| Ứng viên / nguồn / component | … | … | Policy đối chiếu cấu hình nguồn |
| Phụ thuộc đáng chú ý | … | … | Bản ghi khớp phiên bản ứng viên |
| Kế hoạch mô phỏng | … | … | Không coi là giao dịch đã thực hiện |
| Unit / gói sở hữu / drop-in | … | … | Danh sách gói và systemctl |
| Load / Active / Sub / enablement | … | … | Tách trạng thái chạy với kích hoạt |
| HTTP / quyền đọc journal | … | … | Chỉ kết luận trong phạm vi đã thử |
| Mốc hỗ trợ / phạm vi còn thiếu | … | … | URL chính thức và ngày tra cứu |
| Hành động trước hạn | … | … | Người phụ trách, hạn, điều kiện hoàn tất |

Kết luận đề xuất dài khoảng 150–250 từ, theo cấu trúc:

> Chọn … trong tình huống này vì …, dựa trên các bằng chứng … . Các thao tác có thể dùng chung là … . Những điểm phải giữ cấu hình riêng là … . Lựa chọn này chỉ đáp ứng thời hạn dự án nếu … . Trước ngày …, nhóm phải …; điều còn chưa xác minh là … .

Không kết luận “mọi thứ giống nhau” vì cùng APT; cũng không kết luận “khác hoàn toàn” chỉ vì số phiên bản gói khác.

---

## 7. Tự đối chiếu sau khi hoàn thành

### 7.1. Những kết luận hợp lệ

- **Cùng công cụ, khác dữ liệu và chính sách:** hai môi trường có thể dùng chung phần lớn lệnh đọc APT/dpkg/systemd, nhưng repository, bản gói, phụ thuộc, unit và hỗ trợ phải đối chiếu riêng. Việc trộn nguồn giữa hai bản phân phối không nằm trong quy trình hợp lệ của lab.
- **Gói không phải dịch vụ:** có gói nginx trong cơ sở dữ liệu chưa đủ để chứng minh unit đã nạp, tiến trình đang chạy hoặc HTTP hoạt động.
- **Enabled không phải active:** một service có thể đang chạy dù không enabled; ngược lại enabled chưa chứng minh đã khởi chạy thành công. Muốn biết trạng thái hiện tại phải đọc ActiveState/SubState.
- **Mô phỏng không phải triển khai:** kế hoạch không thao tác gói là bình thường khi bản đã cài phù hợp ứng viên. Kết quả trước/sau không đổi là bằng chứng quan sát của lab, không phải phép chứng minh rằng mọi tiến trình trên máy đều không thay đổi.
- **Số upstream không đủ để đánh giá an toàn:** bản phân phối có thể đưa bản vá bảo mật vào phiên bản đang duy trì. Muốn đánh giá một lỗ hổng cần đối chiếu phiên bản gói đầy đủ và thông báo bảo mật, không chỉ nhìn banner nginx. [Debian Security FAQ](https://www.debian.org/security/faq), [Ubuntu ESM và cơ chế backport](https://ubuntu.com/security/esm).

### 7.2. Đáp án định hướng cho kế hoạch

Không có một bản phân phối thắng tuyệt đối chỉ từ ba trục khảo sát này.

Với nhóm đã quen Ubuntu trong đề bài, tiếp tục Ubuntu là một đề xuất hợp lý để giảm thay đổi quy trình, **nhưng** phải có kế hoạch chuyển sang LTS được hỗ trợ trước hạn tiêu chuẩn của 24.04 hoặc xác minh phương án ESM phù hợp. Không được ghi “24.04 hỗ trợ tiêu chuẩn tới hết 2029”.

Debian 13 có mốc LTS công bố đi qua 31/12/2029, **nhưng** lời hứa vận hành phải đi kèm kiểm tra gói, phụ thuộc, kiến trúc và khả năng tiếp nhận giai đoạn LTS. Không được ghi “Debian hỗ trợ đầy đủ tới 2030”.

Có thể chọn một trong hai nếu giải thích được điều kiện, trách nhiệm và thời hạn. Điểm quan trọng là không biến mốc vòng đời của bản phát hành thành bảo đảm vô điều kiện cho toàn bộ ứng dụng.

### 7.3. Thang tự chấm

| Hạng mục | Điểm | Điều kiện đạt trọn điểm |
|---|---:|---|
| Danh tính môi trường | 15 | Đúng hai phiên bản, cùng kiến trúc, PID 1 phù hợp, có thời điểm thu thập |
| Gói và nguồn | 25 | Tách Installed/Candidate; truy vết nguồn, component, phụ thuộc và gói sở hữu file |
| Mô phỏng | 15 | Giữ tùy chọn an toàn, đọc đúng kế hoạch, không tuyên bố đã cài |
| Dịch vụ và ứng dụng | 20 | Phân biệt trạng thái unit, enablement và HTTP; nêu giới hạn |
| Vòng đời và đề xuất | 25 | Mốc đúng, nguồn chính thức, điều kiện phạm vi và kế hoạch trước hạn |

Tổng: 100 điểm. Chưa đạt yêu cầu nếu thiếu một máy, tự điền đầu ra, không xác minh nguồn hoặc thực hiện thay đổi hệ thống trái phạm vi, bất kể tổng điểm tự chấm.

## 8. Vướng mắc thường gặp

| Hiện tượng | Cách xử lý trong phạm vi lab |
|---|---|
| Không có nginx hoặc curl | Ghi thiếu baseline; yêu cầu máy lab đã chuẩn bị, không tự cài |
| Candidate là `(none)` | Kiểm tra bằng chứng nguồn và thời điểm chỉ mục; báo điều kiện chưa đạt |
| Nhiều bản ghi từ `apt-cache show` | Chọn đúng Version khớp Candidate; không ghép bản ghi |
| Mô phỏng báo không đủ quyền đọc cấu hình | Ghi giới hạn và không coi kết quả là đại diện giao dịch có quyền đầy đủ |
| systemctl báo không kết nối được system bus | Kiểm tra PID 1; dùng đúng VM đã chuẩn bị, không chẩn đoán như lỗi riêng của distro |
| Không tìm được chủ sở hữu FragmentPath | Đối chiếu danh sách gói, liên kết thư mục và drop-in trước khi kết luận |
| Journal trống hoặc bị hạn chế | Ghi điều kiện quyền/lưu log; không suy ra chắc chắn dịch vụ chưa từng lỗi |
| HTTP lỗi dù unit active | Lưu trạng thái và phản hồi; phân biệt lớp tiến trình với lớp ứng dụng, không restart để xóa dấu vết |
| Hai máy có kết quả khác | Kiểm tra image, nguồn, chỉ mục và cấu hình cục bộ trước khi gán khác biệt cho distro |

## 9. Tài liệu tra cứu chính thức

Các nguồn dưới đây đã được đối chiếu tại 16/12/2026. Khi làm lại lab, lưu ngày truy cập và kiểm tra bản tài liệu khớp phiên bản máy:

- [Ubuntu: vòng đời phát hành](https://ubuntu.com/about/release-cycle) và [phạm vi ESM](https://ubuntu.com/security/esm).
- [Ubuntu Server: quản lý gói](https://ubuntu.com/server/docs/how-to/software/package-management/).
- [Ubuntu: quản lý unit bằng systemctl](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/manage-units-with-systemctl/).
- [Debian 13: thông tin phát hành và vòng đời](https://www.debian.org/releases/trixie/) và [Debian LTS](https://wiki.debian.org/LTS).
- [Debian Reference: quản lý gói](https://www.debian.org/doc/manuals/debian-reference/ch02.en.html).
- [apt-cache(8)](https://manpages.debian.org/trixie/apt/apt-cache.8.en.html), [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html), [sources.list(5)](https://manpages.debian.org/trixie/apt/sources.list.5.en.html).
- [dpkg-query(1)](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html) và [systemctl(1)](https://manpages.debian.org/trixie/systemd/systemctl.1.en.html) cho Debian 13.
- [Debian: câu hỏi thường gặp về bảo mật](https://www.debian.org/security/faq).

Trên từng VM, dùng thêm manual cục bộ để kiểm tra tùy chọn của đúng phiên bản công cụ đã cài. Không coi tài liệu cho nhánh testing, unstable hoặc phiên bản mới hơn là bằng chứng rằng máy lab có cùng hành vi.
