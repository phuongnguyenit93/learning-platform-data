# Đọc phạm vi hỗ trợ của gói trong Main và Universe theo bản Ubuntu LTS, Ubuntu Pro, ESM Infra và ESM Apps

## Mục tiêu

Sau bài này, bạn có thể xác định một gói đang cài nhận bảo trì bảo mật từ đâu, còn trong thời hạn nào và máy đã đủ điều kiện nhận bản vá hay chưa. Ví dụ xuyên suốt dùng Ubuntu 24.04 LTS trên máy chủ; cách đọc tương tự áp dụng cho máy trạm Ubuntu.

Đừng dừng ở câu “máy chạy LTS nên mọi phần mềm được hỗ trợ”. Một kết luận có ích phải chỉ rõ **bản phát hành, gói và phiên bản, nguồn gói, component, dịch vụ đang bật và thời điểm kiểm tra**.

## 1. Phân biệt các lớp thông tin

| Thuật ngữ | Câu hỏi nó giúp trả lời |
| --- | --- |
| Bản phát hành, ví dụ `24.04`, tên mã `noble` | Đang áp dụng lịch hỗ trợ của bản Ubuntu nào? |
| Component `Main` hoặc `Universe` | Gói thuộc nhóm nào trong Ubuntu Archive của bản đó? |
| Pocket, ví dụ `noble-security` | Nhánh kho nào phân phối bản cập nhật? |
| Ubuntu Pro | Máy có quyền dùng những dịch vụ bổ sung nào? |
| `esm-infra`, `esm-apps` | Luồng ESM nào áp dụng cho nhóm gói đang xét? |
| Phiên bản cài và phiên bản ứng viên | Bản vá mới chỉ có sẵn hay đã được cài? |

Main và Universe là cách phân nhóm gói trong kho Ubuntu, không phải hai định dạng gói. Bài này xét gói DEB từ Ubuntu Archive qua APT. Không suy từ một gói DEB sang Snap, thư viện trong môi trường `pip`, gói `npm` hoặc phần mềm tự biên dịch chỉ vì chúng cùng tên dự án.

`pro security-status` thống kê các gói APT, không phải toàn bộ phần mềm có thể chạy trên máy. [Tài liệu giải thích security-status](https://ubuntu.com/pro-client/docs/en/latest/explanations/how_to_interpret_the_security_status_command/) nêu rõ phạm vi thống kê này.

## 2. Đọc đúng quan hệ Main, Universe và hai luồng ESM

Đối với Ubuntu LTS, Main có bảo trì bảo mật tiêu chuẩn của Canonical trong 5 năm. Universe có thể nhận cập nhật do cộng đồng đóng góp, nhưng khi không dùng Pro, không được gán cho nó cùng cam kết bảo trì của Main. [Security updates của Ubuntu](https://documentation.ubuntu.com/security/security-updates/) phân biệt hai mức này.

Hai luồng ESM không chia theo việc phần mềm “giống ứng dụng” hay “giống hạ tầng”:

- **ESM Infra (`esm-infra`)** nối tiếp bảo trì Main sau giai đoạn tiêu chuẩn.
- **ESM Apps (`esm-apps`)** cung cấp bảo trì cho Universe trong cửa sổ 10 năm tính từ lúc LTS phát hành, kể cả 5 năm đầu.

Vì vậy, một thư viện phục vụ máy chủ vẫn có thể cần Apps nếu thuộc Universe. Không đợi LTS hết 5 năm mới xem xét Apps. [Giải thích chính thức về ESM](https://ubuntu.com/pro-client/docs/en/latest/explanations/about_esm/) mô tả hai luồng theo component.

Bảng sau là mô hình đọc cho gói chính thức trong phạm vi bài, không phải giấy xác nhận hỗ trợ cho mọi phần mềm trên máy:

| Cấu hình | Main trong 5 năm đầu | Main sau giai đoạn tiêu chuẩn, đến hết cửa sổ 10 năm | Universe trong cửa sổ 10 năm |
| --- | --- | --- | --- |
| Không Pro | Bảo trì tiêu chuẩn | Không có ESM Infra | Không có cam kết ESM Apps; hỗ trợ cộng đồng trong giai đoạn tiêu chuẩn |
| Pro chỉ có Infra | Bảo trì tiêu chuẩn | ESM Infra nếu đủ quyền và đã bật | Infra không thay thế Apps |
| Pro có Infra và Apps | Bảo trì tiêu chuẩn | ESM Infra nếu đã bật | ESM Apps nếu đủ quyền và đã bật |

Ubuntu Pro có lựa chọn infra-only. Đừng suy “đã có Pro” thành “có quyền dùng Apps”. Trang [Ubuntu ESM](https://ubuntu.com/security/esm) phân biệt lựa chọn này.

Tài liệu tổng quan còn nhóm Main/Restricted và Universe/Multiverse. Bài này tập trung Main và Universe; với gói thuộc hai component còn lại, hãy đọc điều kiện riêng thay vì mở rộng bảng một cách máy móc.

## 3. Gắn chính sách vào một bản LTS cụ thể

Theo [lịch vòng đời Ubuntu](https://ubuntu.com/about/release-cycle), Ubuntu 24.04 LTS có các mốc:

| Mốc của Ubuntu 24.04 LTS | Ý nghĩa khi lập kế hoạch |
| --- | --- |
| Tháng 4/2024 | Phát hành; bắt đầu tính vòng đời |
| Tháng 5/2029 | Kết thúc bảo trì bảo mật tiêu chuẩn |
| Tháng 5/2034 | Kết thúc cửa sổ Ubuntu Pro thông thường |
| Tháng 5/2039 | Mốc Legacy add-on, nếu có quyền bổ sung phù hợp |

“10 năm” không phải 10 năm kể từ ngày mua Pro hoặc ngày bật dịch vụ. Cũng không cộng 5 năm tiêu chuẩn với 10 năm Pro để mặc nhiên thành 15 năm. Legacy là phần bổ sung riêng. Khi ra quyết định thực tế, tra lại lịch, kiến trúc và điều khoản hiện hành, không chỉ cộng số năm từ tên phiên bản.

Ở thời điểm giả định tháng 6/2030, một máy 24.04 LTS đã qua mốc tiêu chuẩn. Muốn giữ nguyên bản hệ điều hành, cần kiểm tra quyền và trạng thái ESM tương ứng với từng nhóm gói. Đây là bài toán khác với việc lên kế hoạch nâng cấp hệ điều hành.

## 4. Ví dụ: máy chủ SSH và xử lý ảnh

Giả sử máy Ubuntu 24.04 LTS `amd64` dùng hai gói từ kho Ubuntu chính thức:

| Gói | Vai trò trong ví dụ | Component trên Noble |
| --- | --- | --- |
| `openssh-server` | Quản trị máy từ xa | Main |
| `imagemagick` | Tác vụ xử lý ảnh | Universe |

Tra gói theo đúng suite trên [Ubuntu Packages: openssh-server](https://packages.ubuntu.com/noble/openssh-server) và [Ubuntu Packages: imagemagick](https://packages.ubuntu.com/noble/imagemagick). Không dùng kết quả của một bản Ubuntu khác để kết luận cho Noble.

Tại thời điểm giả định tháng 6/2028, nếu máy chưa gắn Pro, không nên viết chung rằng “hai dịch vụ đều có cam kết bảo mật đến 2029”. Hãy ghi riêng đường bảo trì cho từng gói theo bảng mục 2. Cũng không nên kết luận ImageMagick “không bao giờ có bản vá”: cập nhật cộng đồng và cam kết bảo trì là hai chuyện khác nhau.

Ví dụ chỉ xét các bản DEB chính thức. Nếu nhóm vận hành thay ImageMagick bằng bản từ PPA, hoặc ứng dụng dùng bản nhúng riêng, phải kiểm tra lại từ đầu. Tên phần mềm không đủ để chuyển kết luận hỗ trợ sang bản cài khác.

## 5. Quy trình kiểm tra trên máy

### Bước 1: Xác định bản Ubuntu và kiến trúc

```bash
cat /etc/os-release
dpkg --print-architecture
```

Trong ví dụ, cần xác nhận `VERSION_ID="24.04"`, tên mã `noble` và kiến trúc `amd64`. Ghi thời điểm kiểm tra vào biên bản để tránh dùng kết luận cũ sau khi máy được nâng cấp hoặc đổi cấu hình.

### Bước 2: Xác định gói và trạng thái cài

```bash
dpkg-query -W -f='${binary:Package}\t${Status}\t${Version}\n' openssh-server imagemagick
```

Chỉ coi là đang cài hoàn chỉnh khi trạng thái phù hợp, ví dụ `install ok installed`. Nếu không tìm thấy gói, không cài thêm SSH chỉ để làm bài; có thể tra metadata kho và ghi “chưa cài”. `dpkg-query` truy vấn cơ sở dữ liệu gói cục bộ, không chứng minh quyền ESM. [Tham chiếu dpkg-query của Debian](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html) giải thích các trường truy vấn.

### Bước 3: Làm mới chỉ mục, rồi đọc APT policy

```bash
sudo apt update
apt-cache policy openssh-server imagemagick
```

`apt update` tải lại chỉ mục và thay đổi cache cục bộ, **không nâng cấp gói**. Nếu có lỗi tải kho, cần xử lý lỗi trước khi tin vào kết quả.

Trong `apt-cache policy`, đối chiếu:

- `Installed`: phiên bản đang cài.
- `Candidate`: phiên bản APT đang chọn làm ứng viên.
- Các dòng nguồn bên dưới từng phiên bản: URL kho, suite/pocket, component và kiến trúc.

Các dòng nguồn minh họa sau chỉ là trích đoạn cấu trúc, không phải log thực tế:

```text
500 http://archive.ubuntu.com/ubuntu noble/main amd64 Packages
500 http://archive.ubuntu.com/ubuntu noble/universe amd64 Packages
500 http://security.ubuntu.com/ubuntu noble-security/main amd64 Packages
```

Đọc cả host và suite, không chỉ chữ `main`: một kho bên thứ ba cũng có thể đặt tên component là `main`. Policy phản ánh những nguồn APT hiện biết; nó không phải nhật ký đầy đủ về nguồn cài lịch sử. Nếu kho đã bị xóa, hãy ghi rõ chưa xác định được thay vì đoán.

`apt-cache` dựa trên cache nên vẫn có thể hiển thị dữ liệu cũ khi máy mất mạng. [Tham chiếu apt-cache của Debian](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html) mô tả hành vi này và lệnh `policy`.

### Bước 4: Đọc trạng thái dịch vụ Pro

```bash
pro status
```

Ví dụ rút gọn **giả định** của máy đã gắn thuê bao:

```text
SERVICE     ENTITLED  STATUS
esm-apps    yes       disabled
esm-infra   yes       enabled
```

`ENTITLED=yes` nghĩa là hợp đồng cho phép dùng; `STATUS=enabled` nghĩa là dịch vụ đã bật trên máy. Với dòng Apps trên, có quyền nhưng chưa bật. Máy chưa gắn thuê bao thường hiển thị cột `AVAILABLE`; `yes` ở cột đó không chứng minh đã có quyền hoặc đã nhận ESM. Xem [giải thích các cột pro status](https://ubuntu.com/pro-client/docs/en/latest/explanations/status_columns/).

Nếu không có lệnh `pro`, kiểm tra hướng dẫn cài/cập nhật Pro Client chính thức. Không lấy việc thiếu công cụ làm bằng chứng gói đã hết hỗ trợ.

### Bước 5: Đọc phạm vi gói và các ngoại lệ

```bash
pro security-status
pro security-status --esm-infra
pro security-status --esm-apps
pro security-status --thirdparty
pro security-status --unavailable
```

Hai tùy chọn ESM giúp xem các nhóm gói và cập nhật liên quan; hai tùy chọn cuối giúp tách phần mềm bên ngoài kho hoặc không còn nguồn tải mà APT nhận biết. `unavailable` là tín hiệu cần điều tra nguồn gói, không tự nó chứng minh có lỗ hổng. Cú pháp được công bố trong [tham chiếu Pro CLI](https://ubuntu.com/pro-client/docs/en/latest/references/commands/).

Không lấy số gói chờ cập nhật làm số CVE. Một gói có thể sửa nhiều CVE; một CVE có thể liên quan nhiều gói.

## 6. Đọc kho ESM mà không nhầm component

ESM vẫn phân phối gói qua APT, không phải một trình quản lý gói thay thế. Pro Client quản lý nguồn và độ ưu tiên. Với Noble, có thể gặp:

```text
https://esm.ubuntu.com/infra/ubuntu
noble-infra-security

https://esm.ubuntu.com/apps/ubuntu
noble-apps-security
```

Điểm dễ nhầm: cấu hình DEB822 của **kho ESM Apps** có thể ghi `Components: main`. Đây là component bên trong kho ESM đó; không có nghĩa gói vốn thuộc Universe đã trở thành gói Main của Ubuntu Archive. Phải đọc đồng thời URI, suite và luồng dịch vụ. Các cấu hình mẫu nằm trong [tài liệu kho ESM](https://documentation.ubuntu.com/security/security-updates/esm/).

Không tự thêm URL ESM hoặc sao chép thông tin xác thực từ máy khác để “bật hỗ trợ”. Dùng Pro Client với quyền hợp lệ. Khi gói có nhiều nguồn, kiểm tra cả Candidate và pinning trước khi cho rằng bản vá sẽ được chọn.

## 7. Phạm vi hỗ trợ chưa đồng nghĩa đã vá

Một gói có thể thuộc diện bảo trì nhưng máy vẫn thiếu bản vá. Hãy tách bốn trạng thái:

1. **Được bao phủ theo chính sách:** đúng bản LTS, gói và điều kiện dịch vụ.
2. **Có bản sửa được công bố:** đã có phiên bản sửa cho bản Ubuntu đó.
3. **Máy truy cập và chọn được bản sửa:** nguồn kho, quyền và ưu tiên APT phù hợp.
4. **Bản sửa đã có hiệu lực:** đã cài, kiểm tra dịch vụ và thực hiện restart/reboot khi cần.

Ubuntu thường backport bản sửa bảo mật, nên số phiên bản upstream cũ không đủ chứng minh gói còn lỗi. Dùng CVE tracker hoặc Ubuntu Security Notice để đối chiếu đúng release và phiên bản sửa. [Tài liệu Security updates](https://documentation.ubuntu.com/security/security-updates/) giải thích cơ chế backport và các thông báo USN.

ESM cũng không có nghĩa mọi CVE đều được sửa ngay. Canonical nêu phạm vi ưu tiên critical, high và một số medium được lựa chọn trên [trang ESM](https://ubuntu.com/security/esm). Khi cần xác nhận một CVE cụ thể, tra trạng thái của chính CVE đó thay vì suy từ tên dịch vụ.

Với Snap, kiểm tra publisher, channel và cập nhật bằng cơ chế Snap riêng. Ví dụ `snap list` và `snap refresh --list` phục vụ việc quan sát, không chuyển nó thành gói do ESM Apps trên host quản lý. [Tài liệu quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/) mô tả luồng refresh.

## 8. Từ kết quả đọc đến hành động

Không cần thay đổi thuê bao hoặc bật dịch vụ để hoàn thành phần kiểm tra của bài. Nếu sau đó được phép xử lý máy và đã có quyền dịch vụ phù hợp, có thể bật dịch vụ còn thiếu:

```bash
# Chỉ chạy dòng tương ứng sau khi đã kiểm tra quyền và nhu cầu.
sudo pro enable esm-apps
# Hoặc, khi cần ESM Infra:
sudo pro enable esm-infra
```

Sau thay đổi, đọc lại `pro status`, làm mới chỉ mục và kiểm tra kế hoạch nâng cấp. Bật nguồn kho không đồng nghĩa mọi gói đã được cập nhật. Lưu ý tác vụ cập nhật tự động sẵn có có thể bắt đầu lấy bản mới sau khi nguồn được bật. [Hướng dẫn quản lý ESM](https://ubuntu.com/pro-client/docs/en/latest/howtoguides/enable_esm_infra/) nêu sự khác biệt giữa bật dịch vụ và cập nhật gói.

Trước khi cập nhật máy chủ thật, cần cửa sổ bảo trì, bản sao lưu và kiểm tra ứng dụng phù hợp. ESM có thể giúp giữ thời gian chuyển đổi, nhưng không thay cho kế hoạch nâng LTS khi yêu cầu phần cứng hoặc ứng dụng đã thay đổi.

Mẫu ghi nhận ngắn cho một gói:

```text
Thời điểm kiểm tra:
Ubuntu / tên mã / kiến trúc:
Gói DEB / phiên bản đang cài:
Nguồn được xác minh / component:
Giai đoạn vòng đời:
Dịch vụ cần dùng / quyền / trạng thái:
Candidate và kho cung cấp:
CVE hoặc USN đã đối chiếu, nếu có:
Kết luận và việc còn thiếu:
```

Đây là bản ghi có thể kiểm chứng, tốt hơn nhãn chung “máy đã được hỗ trợ đầy đủ”.

## 9. Bài tập tự kiểm tra

### Đề bài

Tình huống giả định: tháng 6/2030, máy Ubuntu 24.04 LTS `amd64` vẫn dùng hai gói DEB chính thức ở mục 4. Dữ liệu kiểm tra cho biết:

- `openssh-server` thuộc Main, `imagemagick` thuộc Universe.
- Máy đã gắn hợp đồng hợp lệ, cho phép cả hai dịch vụ.
- `esm-infra` đang `enabled`; `esm-apps` đang `disabled`.
- Ứng dụng còn có một thư viện tự cài bằng `pip` trong môi trường ảo.
- Nhóm chưa đối chiếu phiên bản đang cài với bất kỳ USN nào.

Trả lời:

1. Chỉ thấy Infra bật có đủ kết luận cả hai gói DEB đều nhận ESM không?
2. Vì sao ngày mua thuê bao không quyết định ngày kết thúc cửa sổ bảo trì?
3. Có thể kết luận thư viện trong môi trường ảo đã được bao phủ không?
4. Nếu Apps được bật thành công, còn cần bằng chứng gì trước khi ghi “đã vá”?

### Tự đối chiếu

1. Không. Đọc từng dòng dịch vụ và áp dụng đúng quan hệ ở mục 2; không dùng Infra thay cho Apps.
2. Dùng các mốc của bản 24.04 ở mục 3. Việc gắn máy vào hợp đồng không tạo một vòng đời LTS mới.
3. Chưa đủ cơ sở. Phải kiểm kê riêng bản cài trong môi trường ảo, nguồn và đường cập nhật; không gộp vào kết quả gói APT.
4. Cần xác nhận nguồn truy cập được, bản sửa áp dụng cho release/gói, phiên bản đã cài và hiệu lực sau xử lý restart/reboot. Không dùng trạng thái bật dịch vụ làm bằng chứng thay thế.

## Kết luận

Đọc phạm vi hỗ trợ là nối được chuỗi **bản Ubuntu → bản cài và nguồn gói → component → mốc vòng đời → quyền và trạng thái dịch vụ → bản vá thực tế**. Nếu một mắt xích chưa rõ, ghi nó là phần cần kiểm tra, không bù bằng nhãn “LTS”, “Main” hoặc “Pro”.
