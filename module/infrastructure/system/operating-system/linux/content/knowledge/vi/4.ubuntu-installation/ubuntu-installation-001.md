# Chọn Ubuntu Desktop hoặc Server và tải bộ cài đúng kiến trúc

Trước khi tạo USB hoặc khởi động một máy ảo, bạn cần chọn đúng sản phẩm Ubuntu, bản phát hành, kiến trúc và loại ảnh triển khai. Một tệp tải về thành công chưa bảo đảm nó dùng được cho máy đích. Cũng không nên chọn Desktop hoặc Server chỉ theo hình dáng máy: một máy tính xách tay có thể làm lab Server, còn một máy ảo có thể chạy Desktop.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này mở đầu chương **Cài đặt Ubuntu**, giúp bạn chuẩn bị bộ cài phù hợp trước những bước về lưu trữ, tài khoản, mạng, APT, Snap, kernel và nâng cấp LTS.

## 1. Mục tiêu và kết quả cần có

Sau bài học, bạn có thể:

- Chọn Ubuntu Desktop hoặc Server dựa trên mục đích sử dụng.
- Phân biệt kiến trúc `amd64` và `arm64` trong tên bộ cài.
- Xác định kiến trúc của máy đích thay vì suy theo máy đang tải tệp.
- Phân biệt ISO cài đặt với cloud image và ảnh WSL.
- Tải từ nguồn chính thức, ghi nhận phiên bản và kiểm tra tệp trước khi sử dụng.

Kết quả của bài là một **hồ sơ lựa chọn bộ cài** cùng tệp tải phù hợp. Bài chưa yêu cầu ghi USB, chia phân vùng hoặc khởi động quá trình cài lên ổ đĩa. Những thao tác đó cần xác định riêng đúng thiết bị đích.

## 2. Desktop và Server khác nhau ở định hướng sử dụng

### Ubuntu Desktop

Ubuntu Desktop phục vụ công việc tương tác trên PC hoặc laptop với môi trường đồ họa và các thành phần cho trải nghiệm máy trạm. Đây là điểm bắt đầu hợp lý khi bạn cần dùng trình duyệt, ứng dụng đồ họa, công cụ phát triển và terminal trong cùng một không gian làm việc. Trang tải Desktop cung cấp bộ cài và thông tin yêu cầu theo bản phát hành. [Tải Ubuntu Desktop](https://ubuntu.com/download/desktop).

Khi cài trên máy làm việc chính, ngoài CPU, RAM và dung lượng còn phải kiểm tra thiết bị như Wi-Fi, đồ họa, âm thanh, màn hình ngoài và những ứng dụng bắt buộc. Khởi động được hệ điều hành chưa đủ để xác nhận máy đáp ứng công việc của bạn.

### Ubuntu Server

Ubuntu Server hướng tới hệ thống cung cấp dịch vụ, quản trị và tự động hóa. Tuyến cài đặt Server thông thường không đưa bạn vào một desktop đầy đủ như Desktop; người quản trị thường dùng dòng lệnh hoặc truy cập từ xa. Trang tải Server cung cấp ISO cài đặt và những lựa chọn triển khai khác. [Tải Ubuntu Server](https://ubuntu.com/download/server).

Server phù hợp khi mục tiêu lab là tài khoản, dịch vụ, nhật ký, mạng và vận hành máy chủ. Tuy nhiên, không nên nghĩ rằng cài Server là mọi dịch vụ cần thiết đã được cài và cấu hình. Bạn vẫn phải chọn, quản lý và kiểm tra những thành phần phục vụ ứng dụng.

### Không có ranh giới tuyệt đối về chức năng

Máy Desktop có thể chạy một dịch vụ web; máy Server có thể được cài thêm công cụ đồ họa khi có mục đích phù hợp. Sự khác nhau ban đầu liên quan đến tập phần mềm, trải nghiệm cài đặt, mặc định và cách sử dụng được hướng tới.

Không nên biến một bộ cài thành bộ kia bằng cách gỡ hàng loạt gói chỉ để tiết kiệm lần tải. Hãy chọn ảnh phù hợp từ đầu nếu đang tạo một máy mới. Với máy đã vận hành, mọi thay đổi tập gói cần được đánh giá theo ứng dụng và cấu hình thực tế.

## 3. Chọn theo công việc, không theo tên gọi thiết bị

| Nhu cầu | Hướng lựa chọn ban đầu | Lý do cần kiểm chứng |
|---|---|---|
| Dùng máy như môi trường làm việc có giao diện | Ubuntu Desktop | Cần xác nhận ứng dụng và phần cứng phục vụ công việc |
| Học quản trị dịch vụ qua terminal hoặc SSH | Ubuntu Server | Môi trường gọn về trải nghiệm tương tác, phù hợp tuyến quản trị máy chủ |
| Làm lab trên máy host có hạn chế RAM | Đánh giá Ubuntu Server và cấu hình máy ảo | Phải giữ đủ tài nguyên cho host và guest, không chỉ so dung lượng ISO |
| Cần học cả trải nghiệm máy trạm và máy chủ | Hai môi trường riêng nếu đủ tài nguyên, hoặc tạo lần lượt | Có thể quan sát rõ vai trò và mặc định của từng môi trường |
| Cần chạy một ứng dụng có điều kiện hỗ trợ riêng | Bắt đầu từ tài liệu của ứng dụng | Tên edition chưa đủ; còn cần dòng Ubuntu, kiến trúc và phụ thuộc |

Trong module này, một máy ảo Ubuntu Server LTS phù hợp cho nhiều bài quản trị; Ubuntu Desktop cũng hữu ích để học terminal và công cụ Linux trong giao diện quen thuộc. Nếu một bài sau quy định môi trường cụ thể, cần dùng môi trường đó thay vì suy mọi kết quả đều tương đương.

### Cách đọc yêu cầu tài nguyên

Đọc yêu cầu cho đúng bản phát hành và edition đang chọn. Không dùng một con số RAM trong bài hướng dẫn cũ làm chuẩn cho mọi bản mới. Các nhu cầu của ứng dụng, dữ liệu và số tác vụ chạy đồng thời có thể cao hơn yêu cầu cài đặt hệ điều hành.

Với máy ảo, RAM và CPU được cấp cho guest chỉ là một phần bài toán. Host vẫn phải có tài nguyên để chạy hệ điều hành của nó, hypervisor và các ứng dụng khác. Đĩa ảo cấp phát động cũng cần dung lượng thật khi nó tăng, kèm chỗ cho snapshot hoặc bản sao nếu bạn dùng.

## 4. Chọn dòng phát hành trước khi bấm tải

Ubuntu có bản LTS và các bản trung gian. Với một môi trường học quản trị cần sử dụng lâu, hãy đánh giá một dòng LTS còn được hỗ trợ và tương thích phần mềm cần học. Không cần đổi sang bản mới nhất chỉ vì nó xuất hiện ở đầu trang tải.

Những thông tin cần xác minh gồm:

1. Bản phát hành được module hoặc môi trường học lựa chọn, nếu có.
2. Thời hạn và phạm vi bảo trì còn áp dụng.
3. Hỗ trợ của ứng dụng, driver hoặc hypervisor cần dùng.
4. Các vấn đề đã biết trong release notes của bản phát hành.
5. Khả năng phục hồi hoặc tạo lại môi trường khi thử nghiệm.

Một point release vẫn thuộc cùng dòng LTS. Số xuất hiện sau dòng phiên bản giúp nhận diện ảnh cập nhật, không khởi động lại toàn bộ thời hạn hỗ trợ từ ngày bạn tải về.

Bài không cố định một số phiên bản mới nhất để người học ghi nhớ. Trang tải và ghi chú phát hành là nơi kiểm tra lựa chọn thực tế tại thời điểm làm bài. Nếu cần một bản cũ hơn còn phù hợp, đi từ các liên kết bản phát hành thay thế chính thức thay vì tìm một tệp có tên gần giống trên nguồn bất kỳ. [Các bộ cài và phương thức tải thay thế](https://ubuntu.com/download/alternative-downloads).

## 5. Hiểu kiến trúc: amd64 và arm64 đều có thể là 64 bit

Kiến trúc CPU liên quan đến tập lệnh mà chương trình thực thi. Hai môi trường đều là 64 bit chưa chắc chạy cùng một tệp nhị phân hoặc cùng một bộ cài.

| Nhãn thường thấy | Họ kiến trúc | Cách hiểu khi chọn ảnh |
|---|---|---|
| `amd64`, thường liên quan `x86_64` | x86-64 | Dành cho môi trường x86-64 tương thích, gồm nhiều CPU Intel và AMD |
| `arm64`, thường liên quan `aarch64` | ARM 64 bit | Cần môi trường ARM64 và điều kiện nền tảng được hỗ trợ |
| Các nhãn khác | Những kiến trúc riêng | Phải đọc trang tải và hướng dẫn cho nền tảng tương ứng |

`amd64` không có nghĩa chỉ CPU AMD dùng được. Ngược lại, một máy dùng bộ xử lý ARM không trở thành máy x86-64 chỉ vì chạy Windows hoặc vì hệ điều hành hiện tại là 64 bit.

### CPU đúng kiến trúc chưa bảo đảm hỗ trợ toàn bộ máy

Một bộ cài còn phụ thuộc firmware, driver, thiết bị lưu trữ và cách nền tảng khởi động. Điều này đặc biệt cần chú ý trên các hệ thống ARM: một ảnh ARM64 chung không nhất thiết là ảnh cài trực tiếp phù hợp mọi thiết bị có CPU ARM64.

Ubuntu có các lựa chọn và hướng dẫn riêng cho ARM. Kiểm tra đúng loại máy, ảnh và điều kiện được công bố thay vì suy từ một chữ `arm64` trong tên tệp. [Ubuntu Server cho ARM](https://ubuntu.com/download/server/arm).

Tương tự, không giả định một ảnh ARM64 chung sẽ cài trực tiếp lên mọi máy Mac dùng Apple silicon. Cần phân biệt cài trên phần cứng và chạy một guest ARM64 trong giải pháp ảo hóa có hỗ trợ.

### Kiến trúc và chế độ boot là hai vấn đề khác nhau

UEFI hoặc chế độ boot cũ không phải tên kiến trúc CPU. Một bộ cài đúng x86-64 vẫn cần được dùng theo điều kiện boot phù hợp. Các lựa chọn Secure Boot, bố cục lưu trữ và firmware sẽ được kiểm tra ở các bước cài đặt liên quan, không được thay thế bằng việc chọn “64 bit”.

## 6. Xác định máy đích trước khi xác định kiến trúc

Máy dùng để tải tệp có thể khác máy sẽ chạy Ubuntu. Ví dụ, bạn dùng laptop x86-64 để tải ISO cho máy chủ ARM64. Khi đó, kiến trúc máy chủ mới quyết định bộ cài cần dùng.

### Nếu máy đích đang chạy Linux

Có thể đọc:

```bash
uname -m
lscpu
```

Trên Ubuntu hoặc Debian, đọc thêm:

```bash
dpkg --print-architecture
```

`uname -m` và dpkg dùng hệ thống tên khác nhau. Một đối chiếu thường gặp là `x86_64` với `amd64`, hoặc `aarch64` với `arm64`. Kết quả dpkg nói về môi trường gói hiện tại; lệnh trong máy ảo hoặc container có thể chỉ mô tả lớp đang quan sát, không phải kiểm kê toàn bộ host vật lý.

Nếu đang ở phiên SSH, các lệnh chạy trên máy từ xa. Ghi rõ môi trường đó chính là máy đích hay chỉ là một điểm trung gian.

### Nếu máy đích đang chạy Windows

Đọc thông tin hệ thống, loại bộ xử lý và kiểu hệ thống trong phần thông tin máy của Windows hoặc tài liệu chính xác theo model thiết bị. Không dừng ở dòng cho biết Windows là 64 bit, vì vẫn cần phân biệt x86-64 với ARM64.

Nếu Windows đang chạy trong một máy ảo, kết quả hệ thống có thể mô tả cấu hình guest. Cần biết bạn chuẩn bị cài Ubuntu trong chính máy ảo đó, tạo guest mới hay cài lên máy vật lý khác.

### Nếu máy chưa có hệ điều hành

Dùng model máy, model CPU, tài liệu nhà sản xuất và thông tin firmware. Nếu chưa xác định được kiến trúc hoặc nền tảng cài đặt, giữ trạng thái “chưa xác minh” trong hồ sơ; tải một ISO bất kỳ rồi thử khởi động không phải cách nhận diện có kế hoạch.

### Nếu Ubuntu sẽ chạy trong máy ảo

Kiểm tra hypervisor hỗ trợ guest nào trên host hiện tại. Tuyến ảo hóa tăng tốc thông thường thường dựa vào khả năng tương thích kiến trúc giữa host và guest. Giả lập khác kiến trúc là một phương án riêng, có thể khác đáng kể về hiệu năng và điều kiện cấu hình.

Không lấy việc một phần mềm có tên “máy ảo” làm bằng chứng rằng mọi ISO đều chạy được trên mọi host.

## 7. Phân biệt loại ảnh triển khai

Trang Ubuntu có nhiều loại ảnh phục vụ những quy trình khác nhau. Tất cả cùng liên quan Ubuntu nhưng không thể dùng thay thế tùy ý.

| Loại ảnh | Mục đích chính | Có phải lựa chọn mặc định cho bài cài thủ công từ bộ cài? |
|---|---|---|
| Desktop ISO | Khởi động môi trường cài hoặc dùng thử Desktop theo điều kiện ảnh | Có, khi học cài Desktop |
| Server installer ISO | Khởi động trình cài Server | Có, khi học cài Server |
| Cloud image | Cấp phát hệ thống theo quy trình cloud hoặc công cụ khởi tạo | Chỉ khi bài yêu cầu quy trình đó |
| Ảnh WSL | Tạo môi trường Ubuntu trong WSL | Không dùng thay ISO boot của máy độc lập |
| Ảnh dành cho một thiết bị cụ thể | Đáp ứng yêu cầu boot và phần cứng của thiết bị đó | Chỉ khi đúng thiết bị và hướng dẫn |

Cloud image được Ubuntu xây dựng cho những môi trường triển khai tương ứng. Nó thường được dùng qua quy trình cấp phát và khởi tạo riêng, không phải một ISO trình cài đặt cần gắn vào ổ quang ảo. [Kho Ubuntu Cloud Images](https://cloud-images.ubuntu.com/).

Một ảnh đĩa có định dạng mà hypervisor đọc được vẫn cần hiểu cách thiết lập tài khoản, khóa đăng nhập và cấu hình ban đầu. Không nên tải cloud image chỉ vì tệp nhỏ hơn rồi mong màn hình cài thủ công giống ISO.

Với máy ảo học cài đặt, chọn ISO trình cài đặt để quan sát các bước. Với WSL, dùng tuyến cài WSL. Với đám mây, chọn ảnh được nhà cung cấp và Ubuntu công bố cho dịch vụ đó.

## 8. Đọc tên tệp và trang tải cùng nhau

Tên tệp thường có cấu trúc gợi ý như sau:

```text
ubuntu-<phiên-bản>-desktop-amd64.iso
ubuntu-<phiên-bản>-live-server-amd64.iso
```

Đây là **mẫu minh họa**, không phải tên tệp hoặc lệnh tải có thể sao chép nguyên vẹn. Định dạng tên ảnh thực tế có thể khác theo kiến trúc và nền tảng; luôn đối chiếu với trang tải.

Các phần cần nhận diện:

- Dòng hoặc point release của Ubuntu.
- Desktop hay ảnh cài Server.
- Kiến trúc.
- Loại tệp hoặc định dạng ảnh.
- Nguồn phát hành và checksum tương ứng.

Từ `live` trong tên ảnh Server không có nghĩa ảnh đó cung cấp một desktop đồ họa để sử dụng hằng ngày. Đó cũng không phải tín hiệu cho biết đây là bản chưa ổn định. Hãy đọc mô tả chức năng của ảnh thay vì diễn giải một từ đơn lẻ.

Tương tự, một tên chứa `daily`, `beta` hoặc ngữ cảnh phát triển cần được phân biệt với bản phát hành chính thức đã chọn cho lab. Không dùng ảnh đang phát triển để làm môi trường chuẩn chỉ vì ngày xây dựng gần nhất.

## 9. Quy trình tải bộ cài có thể kiểm chứng

### Bước 1: Chốt yêu cầu trong một câu

Ví dụ về cấu trúc:

> Tôi cần cài Ubuntu Server LTS trong một máy ảo x86-64 để học quản trị, sử dụng ISO cài đặt thủ công và một đĩa ảo mới.

Câu này làm rõ edition, loại phát hành, kiến trúc, phương thức triển khai và mục tiêu. Nếu một yếu tố chưa biết, hãy xác minh trước khi chọn tệp.

### Bước 2: Đi từ trang chính thức

Mở trang Desktop hoặc Server phù hợp, chọn đúng bản phát hành và kiến trúc. Nếu phải dùng bản hoặc ảnh khác, theo liên kết chính thức tới khu vực tải thay thế. Các mirror hoặc BitTorrent là phương thức phân phối; chúng không thay đổi edition hoặc kiến trúc của ảnh.

Không nhầm nút tải quảng cáo với liên kết bộ cài. Kiểm tra tên tệp được tải và mô tả trên trang, thay vì chỉ dựa vào nhãn “Linux” hay “Ubuntu” trong một kết quả tìm kiếm.

### Bước 3: Giữ nguyên tên và metadata cần thiết

Lưu tệp ở thư mục bạn có thể tìm lại, giữ tên phát hành để tránh nhầm giữa nhiều ISO. Ghi địa chỉ trang nguồn và ngày tải. Không đổi đuôi tệp để biến một cloud image thành ISO hoặc để làm một công cụ chấp nhận tệp.

Không giải nén ISO chỉ để gắn vào máy ảo. Hypervisor thường nhận ISO như một phương tiện quang ảo; việc tạo USB là một thao tác riêng ở bài tiếp theo.

### Bước 4: Tải dữ liệu xác minh tương ứng

Nếu khu vực phát hành cung cấp `SHA256SUMS` cùng chữ ký, dùng đúng dữ liệu cho bộ ảnh và tên tệp đã tải. Kiểm tra hash của một tệp rồi so với dòng của tệp khác sẽ cho kết luận sai.

Ví dụ tính SHA-256:

**PowerShell trên Windows:**

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Lab\ubuntu-image.iso'
```

**Terminal Linux:**

```bash
sha256sum /duong-dan/ubuntu-image.iso
```

Thay đường dẫn minh họa bằng tên thật. Tính được hash không tự xác nhận nguồn; đối chiếu giá trị với checksum chính thức, và dùng hướng dẫn xác minh chữ ký khi cần kiểm chứng nguồn của danh sách checksum. [Xác minh bộ cài Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu).

### Bước 5: Đọc release notes trước khi dùng ảnh

Tìm các yêu cầu và vấn đề đã biết liên quan đến máy đích, đồ họa, mạng, lưu trữ, firmware hoặc hypervisor. Một ghi chú giới hạn theo model thiết bị có thể ảnh hưởng trực tiếp đến lựa chọn của bạn dù ảnh đã đúng kiến trúc.

Có thể tham khảo danh mục phần cứng được Ubuntu chứng nhận để tìm thông tin theo model và bối cảnh kiểm thử. Một mục chứng nhận cần được đọc theo cấu hình và bản Ubuntu liên quan; không mở rộng thành bảo đảm cho mọi biến thể có tên gần giống. [Phần cứng được Ubuntu chứng nhận](https://ubuntu.com/certified).

## 10. Hồ sơ lựa chọn bộ cài

Điền bảng trước khi chuyển sang tạo phương tiện cài đặt:

| Trường | Giá trị cần ghi |
|---|---|
| Mục đích của máy | Máy trạm, lab quản trị, dịch vụ cụ thể... |
| Máy đích | Máy vật lý, guest máy ảo, nền tảng khác |
| Nguồn xác minh kiến trúc | Thông tin hệ thống hoặc tài liệu model |
| Kiến trúc đích | ... |
| Desktop hoặc Server | ... |
| Dòng và point release nếu có | ... |
| Loại ảnh | ISO cài đặt, cloud image hoặc loại phù hợp khác |
| Tên tệp đầy đủ | ... |
| Trang nguồn và ngày tải | ... |
| Kết quả checksum | Đã khớp / chưa kiểm tra / có sai khác |
| Điều kiện phần cứng và tài nguyên | ... |
| Ghi chú phát hành cần chú ý | ... |

Nếu một kết quả chưa có, ghi “chưa kiểm tra”. Không thay bằng dự đoán để làm bảng đủ dòng. Với một máy quan trọng, hồ sơ này cũng giúp người khác hiểu vì sao bạn chọn bộ cài và có thể tìm lại đúng nguồn.

## 11. Tình huống luyện tập

### Đề bài

Ba tình huống sau độc lập:

**A. Laptop lập trình:** máy đích dùng CPU Intel hỗ trợ x86-64. Người dùng cần trình duyệt, công cụ đồ họa và terminal, muốn cài Ubuntu làm môi trường làm việc.

**B. Máy ảo học quản trị:** host là Linux x86-64 có KVM khả dụng. Guest được dùng để học APT, dịch vụ, Netplan và quy trình cài đặt; không cần desktop. Người học muốn quan sát trình cài thủ công.

**C. Máy chủ ARM64:** bạn dùng máy Windows x86-64 để tải tệp cho một máy chủ ARM64. Có tài liệu nhà sản xuất về cách cài Ubuntu trên máy chủ đích.

Với mỗi tình huống, chọn hướng Desktop hoặc Server, kiến trúc, loại ảnh và một thông tin cần kiểm tra thêm. Không dùng kiến trúc của máy tải tệp cho cả ba trường hợp.

### Tự đối chiếu

**A:** Ubuntu Desktop cho môi trường `amd64` là hướng phù hợp để đánh giá. Cần kiểm tra yêu cầu của bản phát hành, driver và các ứng dụng bắt buộc. Nhãn Intel không làm tên kiến trúc `amd64` trở thành lựa chọn sai.

**B:** Ubuntu Server LTS dạng ISO cài đặt `amd64` là hướng nhất quán với mục tiêu. Cần cấp đủ tài nguyên, xác nhận bản LTS và phương thức boot được hypervisor hỗ trợ. Cloud image có thể dùng trong quy trình khác nhưng không đáp ứng trực tiếp mục tiêu quan sát trình cài thủ công.

**C:** Bắt đầu từ Ubuntu Server cho ARM64 hoặc ảnh mà tài liệu nền tảng đích chỉ định. Kiến trúc Windows trên máy tải không quyết định kiến trúc bộ cài. Cần đọc đúng yêu cầu firmware, thiết bị và phương thức triển khai của máy chủ.

## 12. Những lỗi lựa chọn thường gặp

| Nhầm lẫn | Cách kiểm tra lại |
|---|---|
| “CPU Intel thì không tải amd64” | Xác định họ kiến trúc x86-64 thay vì thương hiệu CPU |
| “Cả hai là 64 bit nên dùng cùng ISO” | Phân biệt x86-64, ARM64 và những kiến trúc khác |
| “Server chỉ cài được lên thiết bị máy chủ” | Chọn theo mục đích và yêu cầu, kể cả guest máy ảo |
| “Desktop không thể chạy dịch vụ” | Phân biệt vai trò phần mềm với tập mặc định của edition |
| “Ảnh nhỏ hơn luôn tốt hơn” | Đọc đúng mục đích của ISO, cloud image hoặc ảnh thiết bị |
| “Tải thành công nghĩa là sẵn sàng cài” | Kiểm tra tệp, checksum, kiến trúc, hỗ trợ và release notes |
| “Đúng CPU là chạy được mọi phần cứng” | Xem firmware, driver, model và hướng dẫn nền tảng |
| “Một point release bắt đầu thời hạn LTS mới” | Đọc vòng đời của dòng phát hành và phạm vi bảo trì |

Chọn bộ cài đúng nghĩa là nối được mục tiêu sử dụng với một ảnh triển khai cụ thể, có nguồn và điều kiện rõ ràng. Khi hồ sơ đã đủ, bạn có thể tiếp tục bước tạo phương tiện hoặc gắn ISO vào máy ảo mà biết chính xác mình chuẩn bị cài gì lên hệ thống nào.