# Hoàn thiện tài liệu vận hành, hồ sơ cấu hình và phương án cứu hộ

## Mục tiêu bài thực hành

Một hệ thống Linux chỉ có thể bàn giao khi người tiếp nhận biết nó đang chạy gì, trạng thái nào được coi là đúng, cách xử lý sự cố và cách khôi phục dữ liệu. Bài thuộc chương **Thực hành tổng hợp** của module **OPERATING_SYSTEM_LINUX**, dùng Ubuntu làm môi trường tham chiếu cho máy trạm và máy chủ.

Sau bài này, người học có thể:

- Phân biệt tài liệu vận hành, hồ sơ cấu hình chuẩn và phương án cứu hộ.
- Liên kết phiên bản Ubuntu, nhân Linux, nguồn APT, ứng dụng Snap, mạng Netplan và dữ liệu với bằng chứng tương ứng.
- Viết quy trình có điều kiện bắt đầu, điểm dừng, cách xác nhận và người chịu trách nhiệm.
- Xác định mục tiêu mất dữ liệu và thời gian phục hồi; chọn bản sao phù hợp.
- Hoàn thiện một bộ hồ sơ bàn giao có thể kiểm tra, thay vì một danh sách lệnh rời rạc.

> **Giới hạn thực hành:** toàn bộ tài sản, người phụ trách, địa chỉ, thời gian, bản sao và kết quả trong bài là dữ liệu giả lập. Bài chỉ yêu cầu soạn hồ sơ và diễn tập trên giấy; không chạy lệnh hệ thống, không sửa cấu hình máy thật, không thu thập hay ghi bí mật thật. Các tên tài liệu bên dưới là cấu trúc đề xuất trong hồ sơ, không phải yêu cầu tạo thêm tệp ngoài bài học.

## 1. Ba phần của một bộ hồ sơ bàn giao

| Phần | Câu hỏi phải trả lời | Nội dung chính |
|---|---|---|
| Tài liệu vận hành | Người trực cần làm gì để duy trì dịch vụ? | Kiểm tra định kỳ, bảo trì, cập nhật, xử lý cảnh báo, đầu mối và điều kiện chuyển cấp |
| Hồ sơ cấu hình | Trạng thái nào đã được phê duyệt, và máy đang ở trạng thái nào? | Tài sản, phần mềm, đĩa, mạng, quyền truy cập, cấu hình tùy chỉnh, lịch sử thay đổi |
| Phương án cứu hộ | Khi hệ thống không thể phục vụ bình thường, khôi phục bằng cách nào? | Phân loại lỗi, đường vào độc lập, bản sao, thứ tự phục hồi, tiêu chí mở lại dịch vụ |

Ba phần dùng chung mã tài sản, mã thay đổi và mã bản sao. Nếu tài liệu vận hành nói dịch vụ dùng một phân vùng dữ liệu riêng nhưng phương án khôi phục chỉ sao chép phân vùng gốc, hồ sơ chưa nhất quán.

### 1.1. Phân biệt bốn loại trạng thái

Không trộn các nhận định sau vào một ô “đã cấu hình”:

1. **Mong muốn:** thiết kế được phê duyệt.
2. **Đã lưu:** nội dung cấu hình nằm trên đĩa.
3. **Đang có hiệu lực:** trạng thái thực tế của phiên chạy hiện tại.
4. **Đã kiểm chứng:** phép thử cụ thể đã chứng minh điều gì, vào lúc nào.

Ví dụ về nguyên tắc ghi nhận: nhân đang chạy có thể khác nhân mới cài nhưng chưa khởi động lại; cấu hình mạng đã lưu có thể chưa có hiệu lực. Đây là hai loại sai lệch cần ghi rõ, không tự coi là lỗi và cũng không tự coi là hoàn tất.

Mỗi thông tin quan trọng nên có các trường: **giá trị, nguồn bằng chứng, thời điểm, người xác nhận và giới hạn**. “Đã kiểm tra mạng” thiếu địa điểm kiểm tra và đích kiểm tra nên chưa đủ để bàn giao.

### 1.2. Gói tài liệu tối thiểu

| Mục trong gói | Nội dung bắt buộc |
|---|---|
| Trang tổng quan | Phạm vi, tài sản, chủ sở hữu, người thay thế, mức độ quan trọng |
| Hồ sơ cấu hình chuẩn | Phiên bản chuẩn, cấu hình hiện hành, ngoại lệ, bằng chứng và mã thay đổi |
| Quy trình vận hành | Kiểm tra thường ngày, cập nhật, bảo trì và xác nhận sau thay đổi |
| Kế hoạch sao lưu | Dữ liệu được bảo vệ, lịch, lưu giữ, nơi lưu, quyền đọc và cách phục hồi |
| Phương án cứu hộ | Cây quyết định, đường truy cập, điều kiện phục hồi, điểm dừng |
| Biên bản diễn tập | Đầu vào, mốc thời gian, kết quả kiểm tra, mục tiêu đạt/chưa đạt |
| Nhật ký bàn giao | Người giao/nhận, phiên bản tài liệu, điểm còn mở và hạn xử lý |

Bản đọc ngoại tuyến phải đủ để tìm được đường cứu hộ và người có quyền cấp quyền truy cập. Không để bản duy nhất của phương án cứu hộ nằm trên chính máy có thể hỏng.

## 2. Xây dựng hồ sơ cấu hình có thể dùng để khôi phục

### 2.1. Nhận diện tài sản và lựa chọn hệ điều hành

Tối thiểu phải ghi:

- Mã máy, vai trò, môi trường và quan hệ với các máy khác.
- Máy vật lý hay máy ảo; kiến trúc CPU, dung lượng RAM, bộ điều khiển lưu trữ và giao diện mạng.
- Tên bản phân phối, phiên bản phát hành, kiến trúc gói và phương thức cài đặt.
- Lý do chọn bản phân phối và giới hạn tương thích đã biết.
- Phạm vi hỗ trợ cần duy trì, người kiểm tra vòng đời và lần rà soát tiếp theo.
- Đường truy cập thông thường và đường truy cập khi mạng trong máy khách không hoạt động.

Trong bài này, Ubuntu 24.04 LTS là **mốc môi trường giả lập cố định**, không phải khẳng định đó là bản mới nhất. Nếu chuyển từ bản phân phối khác, không mặc định tên gói, trình quản lý mạng, vị trí cấu hình hay quy trình cứu hộ giống Ubuntu.

Máy trạm cần bổ sung hồ sơ người dùng, thư mục làm việc, ứng dụng đồ họa, driver và quyền riêng tư. Máy chủ cần làm rõ luồng phục vụ, dữ liệu dùng chung, tài khoản dịch vụ và phụ thuộc bên ngoài. Không thay thế cả hai bằng cùng một danh sách gói.

### 2.2. Nhân Linux và chuỗi khởi động

| Nhóm thông tin | Cần ghi | Vì sao quan trọng khi cứu hộ |
|---|---|---|
| Nhân Linux | Nhân đang chạy, các nhân đã cài, nhánh GA/HWE nếu áp dụng, bản đã kiểm thử trước đó | Chọn đúng trạng thái tham chiếu khi lỗi xuất hiện sau cập nhật |
| Module/driver | Phần cứng phụ thuộc driver bổ sung, module ngoài cây nhân, yêu cầu Secure Boot | Nhân khởi động được chưa bảo đảm có mạng hoặc truy cập được đĩa |
| Firmware và boot | BIOS/UEFI, trạng thái Secure Boot, bootloader, vị trí phân vùng EFI nếu có | Chọn môi trường cứu hộ và quy trình phục hồi phù hợp |
| Lưu trữ gốc | Thiết bị, phân vùng, LVM/RAID nếu có, filesystem, điểm gắn | Tránh thao tác nhầm ổ hoặc nhầm tầng lưu trữ |
| Mã hóa | Có/không, lớp mã hóa, mã tham chiếu hồ sơ cấp quyền giải mã | Biết cần ai hỗ trợ mà không đưa khóa vào tài liệu |
| Trạng thái chờ | Cập nhật đã cài nhưng chưa kiểm thử qua một lần khởi động | Tránh bàn giao một trạng thái chưa được xác nhận |

Đừng dùng riêng tên thiết bị như `/dev/sda` làm định danh lâu dài cho kế hoạch. Hồ sơ cần mô tả quan hệ giữa ổ, phân vùng và điểm gắn; trong môi trường thật, các định danh lưu trữ phải được quản lý theo mức độ nhạy cảm phù hợp.

Khi phục hồi sang ổ hoặc máy ảo mới, các định danh và tên giao diện có thể thay đổi. Việc chép lại một tệp cấu hình cũ không chứng minh nó còn phù hợp.

### 2.3. Gói APT và nguồn phần mềm

Một bản kê gói hữu ích cần vượt quá danh sách tên:

| Trường | Nội dung |
|---|---|
| Gói trực tiếp phục vụ vai trò máy | Tên, kiến trúc, phiên bản đã kiểm chứng, lý do cài |
| Nguồn APT | Kho chính thức hay bên thứ ba, suite, component, người chịu trách nhiệm |
| Chính sách | Cập nhật bảo mật, cập nhật tự động, gói giữ phiên bản và lý do ngoại lệ |
| Cấu hình cục bộ | Tệp đã thay đổi so với gói, bản chuẩn, bản sao trước thay đổi |
| Khả năng dựng lại | Nguồn lấy lại gói, điều kiện truy cập, giới hạn lưu giữ phiên bản |
| Lịch sử | Mã thay đổi, thời điểm, người phê duyệt, phép thử sau cập nhật |

Ubuntu 24.04 LTS trở đi mặc định dùng nguồn APT dạng deb822 trong `/etc/apt/sources.list.d/ubuntu.sources`. Các hệ thống cũ hoặc đã được tùy biến có thể có cấu trúc khác; hồ sơ phải mô tả đúng máy đang quản lý, không chỉ chép đường dẫn mẫu. Xem [hướng dẫn quản lý gói của Ubuntu](https://ubuntu.com/os/docs/latest/how-to/software/packages/package-management/).

Bản kê phiên bản **không phải bản sao của các gói** và không bảo đảm kho vẫn cung cấp chúng về sau. Với hệ thống yêu cầu dựng lại chính xác, kế hoạch cần chỉ rõ cách bảo đảm khả năng lấy lại phần mềm và phụ thuộc, theo giấy phép và chính sách của tổ chức.

### 2.4. Ứng dụng Snap

Với mỗi Snap thuộc phạm vi vận hành, ghi tên, publisher đã xác minh, channel/track, revision đang dùng, phụ thuộc base, quyền kết nối cần thiết, dữ liệu được bảo vệ và chính sách refresh. Nếu một bản Snap không ảnh hưởng vai trò máy, ghi rõ nó nằm ngoài phạm vi phục hồi dịch vụ.

Snapshot dữ liệu Snap bao gồm dữ liệu người dùng, dữ liệu hệ thống và cấu hình của Snap trong phạm vi tương ứng. Phục hồi snapshot dữ liệu không nên bị diễn giải thành quay lại toàn bộ hệ điều hành hoặc bảo đảm tự chọn đúng phiên bản ứng dụng. Tài liệu chính thức yêu cầu Snap được cài và dịch vụ/ứng dụng tương ứng được dừng trước khi phục hồi dữ liệu. Xem [snapshot dữ liệu Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Hồ sơ phải phân biệt:

- Bản ứng dụng hoặc revision đã kiểm chứng.
- Snapshot dữ liệu của ứng dụng.
- Bản sao toàn máy hoặc bản sao dữ liệu độc lập.
- Dữ liệu ở ngoài phạm vi snapshot đó.

Nếu snapshot chỉ nằm trên ổ hệ thống bị hỏng, nó không đáp ứng tình huống mất ổ. Nếu ứng dụng còn ghi dữ liệu, việc sao chép thư mục đơn thuần có thể không tạo ra bản nhất quán ở mức ứng dụng.

### 2.5. Mạng Netplan và phụ thuộc truy cập

| Thành phần | Trường cần quản lý |
|---|---|
| Giao diện | Tên quan sát được, vai trò, quan hệ với adapter máy ảo/phần cứng |
| Địa chỉ | DHCP hay tĩnh, subnet, gateway, IPv6 nếu dùng |
| Phân giải tên | DNS, search domain và các tên dịch vụ cần phân giải |
| Cấu hình | Các tệp Netplan có liên quan, renderer và nguồn sinh cấu hình |
| Chính sách truy cập | Luồng quản trị và luồng dịch vụ được phép, firewall trong/ngoài máy |
| Đường dự phòng | Console hoặc phương thức truy cập không phụ thuộc SSH trên máy khách |
| Kiểm chứng | Kết nối tại máy, từ mạng quản trị và từ phía người sử dụng |

Cần ghi rõ cấu hình do quản trị viên duy trì hay được sinh bởi công cụ như cloud-init hoặc nền tảng cấp phát. Sửa một tệp do công cụ khác tái tạo có thể chỉ có tác dụng tạm thời.

Trong quy trình thay đổi thật, cơ chế thử cấu hình có hoàn tác của Netplan hỗ trợ giảm nguy cơ mất kết nối, nhưng không thay thế console dự phòng. Tài liệu Netplan cũng lưu ý phải kiểm tra thực tế việc hoàn tác và trạng thái tệp trên đĩa. Bài này chỉ ghi yêu cầu đó vào quy trình, không thực hiện thay đổi mạng. Xem [Netplan: thử cấu hình và giới hạn hoàn tác](https://netplan.readthedocs.io/en/stable/netplan-try/).

### 2.6. Dịch vụ, quyền và cấu hình tùy chỉnh

Mỗi dịch vụ cần liên kết được các lớp sau:

**Luồng người dùng → cổng phục vụ → dịch vụ → cấu hình → dữ liệu → bản sao → phép thử khôi phục.**

Ghi tên unit, tài khoản chạy, quyền sở hữu dữ liệu, phụ thuộc, giới hạn tài nguyên, hành vi khởi động cùng máy và trạng thái quan sát được. Phân biệt “được bật để khởi động” với “đang hoạt động” và “người dùng thực hiện nghiệp vụ thành công”.

Với systemd, cấu hình tùy chỉnh có thể ở unit riêng hoặc thư mục drop-in. Chỉ sao chép unit gốc của nhà cung cấp có thể bỏ sót thay đổi cục bộ. Cơ chế drop-in được mô tả trong [tài liệu systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit).

Các nhóm tệp thường cần đưa vào phạm vi rà soát gồm:

- Cấu hình hệ thống và dịch vụ dưới `/etc`, nhưng không xuất toàn bộ vào bản bàn giao.
- Unit và drop-in cục bộ; lịch timer hoặc tác vụ định kỳ.
- Cấu hình gắn đĩa và các điểm lưu dữ liệu ứng dụng.
- Danh sách tài khoản, nhóm và quyền theo vai trò, chỉ ở mức cần thiết.
- Chính sách log, cảnh báo, lưu giữ và đồng bộ thời gian.
- Tham chiếu tới chứng thư, kho bí mật và cơ chế cấp quyền khôi phục.

## 3. Bảo vệ hồ sơ: đủ để cứu hộ nhưng không chứa bí mật

Tài liệu vận hành có thể trở thành bản đồ hệ thống. Không nên đặt mọi thông tin vào một tệp rồi chia sẻ rộng.

| Lớp tài liệu | Có thể chứa | Không được chứa trong bản bàn giao phổ thông |
|---|---|---|
| Tổng quan | Vai trò, trách nhiệm, thời gian phục vụ | Thông tin đăng nhập hoặc dữ liệu người dùng |
| Kỹ thuật hạn chế | Mã tài sản, luồng mạng, cấu hình đã làm sạch, mã bằng chứng | Khóa riêng, mật khẩu, token, khóa giải mã |
| Dữ liệu khôi phục hạn chế nghiêm ngặt | Bản sao cần thiết và quyền truy cập theo chính sách | Bản sao không mã hóa được chia sẻ ngoài phạm vi được duyệt |

Trong bài, chỉ dùng các mã giả như `LAB-ACCESS-03` để chỉ “hồ sơ cấp quyền cứu hộ”. Không tạo khóa mẫu giống khóa thật; không chép tệp bí mật rồi che vài ký tự.

Những nơi dễ để lọt bí mật gồm ảnh console, URL có token, log xác thực, biến môi trường, tệp cấu hình ứng dụng, bản sao thư mục người dùng và lịch sử thao tác. Bằng chứng nên được tạo riêng với dữ liệu giả. Nếu phát hiện bí mật trong bản bàn giao thực tế, phải hạn chế chia sẻ và xử lý theo quy trình sự cố, không chỉ xóa ở bản mới rồi coi là xong.

## 4. Viết quy trình vận hành có thể bàn giao

### 4.1. Mẫu một quy trình

Một quy trình cần đủ các trường dưới đây, dù được trình bày ngắn:

| Trường | Cần trả lời |
|---|---|
| Mục đích và phạm vi | Tác động đến máy, dịch vụ hoặc dữ liệu nào? |
| Điều kiện bắt đầu | Ai được thực hiện, có phê duyệt nào, có cửa sổ bảo trì không? |
| Đầu vào | Bản cấu hình chuẩn, mã tài sản, đường console, bản sao nào? |
| Các bước | Thứ tự công việc và người thực hiện; mỗi bước thay đổi một nhóm yếu tố |
| Kết quả mong đợi | Dấu hiệu cụ thể để đi tiếp |
| Điểm dừng | Khi nào phải dừng, giữ nguyên hiện trạng hoặc chuyển cấp? |
| Hoàn tác/phục hồi | Khôi phục cấu hình, dữ liệu hay cả máy; có giới hạn gì? |
| Bằng chứng kết thúc | Thời gian, kiểm thử, người nghiệm thu và điểm còn mở |

“Khởi động lại rồi xem có được không” không phải phương án hoàn tác. Cần biết trạng thái đích, dữ liệu có thể mất và cách xác nhận sau hành động.

### 4.2. Nhịp vận hành tối thiểu

Bảng sau là **chính sách đề xuất cho bài học**, không phải mặc định bắt buộc của mọi Ubuntu:

| Nhịp | Nội dung | Bằng chứng mong đợi |
|---|---|---|
| Mỗi ca trực | Khả năng truy cập, dịch vụ, dung lượng, cảnh báo, công việc sao lưu | Phiếu kiểm tra có thời điểm và ngoại lệ |
| Sau thay đổi | Cấu hình hiệu lực, luồng nghiệp vụ, log liên quan, khả năng mở phiên quản trị mới | Biên bản gắn mã thay đổi |
| Theo lịch bảo trì | Cập nhật gói, kiểm tra nhân/driver, ứng dụng Snap, nhu cầu khởi động lại | Kết quả trước/sau và kế hoạch hoàn tác |
| Định kỳ theo rủi ro | Thử phục hồi bản sao, thử console, kiểm tra quyền cứu hộ, rà soát tài liệu | Biên bản diễn tập và lỗi cần sửa |
| Trước nâng cấp LTS | Tương thích, dung lượng, bản sao, nguồn bên thứ ba, diễn tập và thời gian gián đoạn | Quyết định đủ/chưa đủ điều kiện nâng cấp |

Với nâng cấp LTS, quy trình phải viện dẫn đúng hướng dẫn Ubuntu cho phiên bản nguồn và đích. Ubuntu khuyến nghị chuẩn bị sao lưu, xem xét kho bên thứ ba và bố trí thời gian theo dõi quá trình nâng cấp. Đây là công việc khác với cập nhật gói trong cùng bản phát hành. Xem [hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Không ghi “hạ phiên bản toàn hệ thống” như một nút hoàn tác chung. Phương án dự phòng phải chỉ rõ bản sao trước thay đổi, môi trường đích và tính tương thích dữ liệu. Nếu nâng cấp đã làm thay đổi định dạng dữ liệu ứng dụng, quay lại phần mềm cũ có thể không đọc được dữ liệu mới.

### 4.3. Ba lớp nghiệm thu

1. **Hệ điều hành:** khởi động bình thường, đúng đĩa và điểm gắn, mạng quản trị hoạt động, thời gian đúng, không còn lỗi nghiêm trọng chưa giải thích.
2. **Dịch vụ:** tiến trình đúng, quyền truy cập đúng, đọc được cấu hình và dữ liệu, phụ thuộc hoạt động.
3. **Người sử dụng:** hoàn thành một luồng đại diện bằng dữ liệu giả; không chỉ nhìn trạng thái dịch vụ.

Mỗi phép thử phải ghi kỳ vọng và kết quả quan sát riêng. Khi chỉ diễn tập trên giấy, kết quả phải mang nhãn **mô phỏng**, không dùng nó làm bằng chứng hệ thống thật đã đạt.

## 5. Kế hoạch sao lưu gắn với mục tiêu phục hồi

### 5.1. RPO và RTO

- **RPO** là mức mất dữ liệu chấp nhận được, thường biểu diễn theo thời gian. Nó quyết định độ cũ tối đa của điểm dữ liệu có thể phục hồi.
- **RTO** là thời gian gián đoạn mục tiêu tối đa đến khi dịch vụ đáp ứng tiêu chí khôi phục đã thống nhất.

Trong bài, thống nhất mốc bắt đầu RTO là lúc dịch vụ mất khả năng phục vụ người dùng; mốc kết thúc là lúc kiểm thử nghiệm thu đạt và dịch vụ được mở lại. Thời gian phát hiện, cấp quyền, lấy bản sao và kiểm thử đều tính trong khoảng này.

Lịch sao lưu không tự chứng minh RPO. Một tác vụ được lên lịch mỗi 15 phút nhưng thất bại nhiều lần có thể để lại bản dùng được đã quá cũ. Cũng không lấy riêng thời gian chép dữ liệu làm RTO.

### 5.2. Các thông tin của từng tập dữ liệu

| Trường | Nội dung cần có |
|---|---|
| Đối tượng | Cấu hình, dữ liệu ứng dụng, thư mục người dùng hay ảnh toàn máy |
| Phạm vi | Những gì được bao gồm và cố ý loại trừ |
| Tính nhất quán | Dữ liệu có thể đang ghi không, cơ chế tạo điểm nhất quán là gì? |
| Lịch và lưu giữ | Tần suất, độ dài lịch sử và ai nhận cảnh báo lỗi |
| Nơi lưu | Có độc lập với máy gốc, ổ gốc và tài khoản quản trị máy gốc không? |
| Bảo vệ | Mã hóa, quyền đọc/xóa, cơ chế giữ bản theo chính sách |
| Khả năng phục hồi | Công cụ/phần mềm cần có, khả năng lấy quyền, môi trường đích |
| Kiểm chứng | Mã bản sao, kiểm tra toàn vẹn, lần thử phục hồi và kết quả |

Ubuntu nhấn mạnh kế hoạch sao lưu cần xác định nội dung, tần suất, nơi lưu và cách phục hồi; bản quan trọng nên được bảo vệ trước sự cố ở cùng địa điểm. Xem [hướng dẫn sao lưu Ubuntu](https://ubuntu.com/os/docs/latest/how-to/storage/backups/).

Phân biệt rõ ba lớp bằng chứng:

- **Tác vụ thành công:** công cụ báo đã tạo bản sao.
- **Kiểm tra toàn vẹn:** dữ liệu đọc lại phù hợp với bản kê hoặc checksum đã tin cậy.
- **Thử phục hồi:** khôi phục trong môi trường tách biệt và chứng minh ứng dụng dùng được dữ liệu.

Checksum đúng không chứng minh dữ liệu đã nhất quán khi tạo bản sao, không chứng minh đầy đủ phạm vi và không thay thế phép thử nghiệp vụ. Snapshot cục bộ cũng không bảo vệ được mọi tình huống mất máy hoặc mất miền lưu trữ.

## 6. Thiết kế phương án cứu hộ theo tình huống

### 6.1. Luồng ra quyết định

**Xác nhận sự cố → khoanh vùng tác động → bảo toàn bằng chứng → chọn nhánh → sửa hoặc phục hồi → nghiệm thu → mở lại dịch vụ → cập nhật hồ sơ.**

Trước khi chọn nhánh, người trực phải trả lời:

- Sự cố chỉ ở đường mạng, ở dịch vụ hay hệ thống không khởi động?
- Có dấu hiệu lỗi phần cứng hoặc xâm nhập không?
- Console độc lập có hoạt động và người trực có quyền dùng không?
- Bản sao dùng được gần nhất chứa dữ liệu đến thời điểm nào?
- Khắc phục tại chỗ có rủi ro làm mất thêm dữ liệu không?
- Thời gian còn lại trong RTO có đủ cho nhánh đang chọn không?

Không tiếp tục thao tác ghi thử trên thiết bị nghi hỏng chỉ để “chắc chắn”. Nếu nghi xâm nhập, chuyển sang quy trình ứng phó sự cố trước khi khôi phục và mở lại kết nối; không tự coi bản sao mới nhất là bản sạch.

### 6.2. Ma trận nhánh cứu hộ

| Dấu hiệu | Ưu tiên chẩn đoán trong kế hoạch | Hướng xử lý dự kiến | Điều kiện dừng |
|---|---|---|---|
| Mất SSH sau đổi mạng | Console, cấu hình chuẩn, trạng thái giao diện và tuyến | Khôi phục cấu hình đã phê duyệt, xác nhận cả runtime và tệp lưu | Không có console hoặc chưa xác định nguồn sinh cấu hình |
| Lỗi ngay sau đổi nhân/driver | Mốc cập nhật, nhân đã kiểm thử, khả năng đọc đĩa | Đánh giá khởi động bằng trạng thái trước qua phương án đã thử | Dấu hiệu hỏng đĩa, thiếu nhân dự phòng hoặc không rõ tương thích |
| Không khởi động được | Console, boot mode, cấu trúc đĩa, mã hóa | Dùng môi trường cứu hộ phù hợp hoặc phục hồi sang máy thay thế | Chưa nhận diện chính xác ổ/volume hoặc chưa có quyền giải mã |
| Đầy filesystem | Điểm gắn bị đầy, loại dữ liệu tăng, chính sách lưu giữ | Giải phóng theo chính sách hoặc tăng tài nguyên sau phê duyệt | Chưa biết dữ liệu nào được phép xóa; không xóa log/bản sao tùy ý |
| Dữ liệu ứng dụng hỏng | Mốc dữ liệu cuối cùng tin cậy, tính nhất quán bản sao | Phục hồi trong môi trường tách biệt và kiểm thử | Không có bản phù hợp hoặc có nguy cơ ghi đè dữ liệu còn tốt |
| Mất máy/ổ hệ thống | Bản sao ngoài miền lỗi, môi trường thay thế và quyền truy cập | Dựng lại nền tảng hoặc khôi phục ảnh, rồi kiểm tra nghiệp vụ | Bản sao chỉ nằm trên máy đã mất hoặc thiếu thành phần cần thiết |
| Nâng cấp LTS không đạt | Bản sao trước nâng cấp, tương thích dữ liệu và kết quả diễn tập | Dùng phương án phục hồi đã chuẩn bị, không hạ gói hàng loạt tùy ý | Không biết dữ liệu đã chuyển đổi hay chưa |

Đây là ma trận điều phối, không phải hướng dẫn sửa bootloader hay filesystem. Các thao tác ghi vào đĩa, sửa filesystem hoặc cài lại cần quy trình riêng đã kiểm thử, nhận diện đúng mục tiêu và quyền thực hiện. Không đưa các thao tác rủi ro vào bước “thử nhanh”.

### 6.3. Bộ cứu hộ phải chuẩn bị trước

Hồ sơ cần chỉ ra:

- Nơi lưu phương tiện cài đặt/cứu hộ, kiến trúc và phiên bản phù hợp.
- Biên bản kiểm tra nguồn gốc và tính toàn vẹn phương tiện.
- Khả năng khởi động trên BIOS/UEFI của tài sản cần cứu.
- Khả năng nhận diện bộ điều khiển đĩa và mạng trong môi trường cứu hộ.
- Đầu mối cấp quyền console, quyền giải mã và quyền đọc bản sao.
- Bản sơ đồ lưu trữ, mạng, cấu hình chuẩn và danh sách phụ thuộc đọc ngoại tuyến.
- Nơi ghi biên bản, người ra quyết định phục hồi và người nghiệm thu độc lập.

Xác minh ISO cần phân biệt kiểm tra tính toàn vẹn với xác thực nguồn gốc của checksum bằng chữ ký phù hợp. Bài này chỉ ghi yêu cầu và mã bằng chứng giả lập, không tải hay chạy phương tiện cứu hộ. Tham khảo [hướng dẫn xác minh bản tải Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu).

## 7. Ví dụ xuyên suốt: hồ sơ phục hồi máy chủ LAB-SRV-01

Đây là **một ví dụ đã giải hoàn toàn bằng dữ liệu tổng hợp**. Mọi kết quả “đạt” bên dưới chỉ là kết quả mô phỏng trên giấy.

### 7.1. Đề bài và dữ kiện

Một nhóm bàn giao máy chủ Ubuntu cho người trực thay thế. Sự cố giả định làm mất khả năng đọc volume hệ thống, trong khi bản sao ở miền lưu trữ khác vẫn truy cập được.

| Thuộc tính | Dữ kiện giả lập |
|---|---|
| Tài sản | LAB-SRV-01, máy ảo amd64, 2 vCPU, RAM 4 GiB |
| Vai trò | Dịch vụ tra cứu sổ thực hành, chỉ chứa dữ liệu tổng hợp |
| Nền tảng | Ubuntu Server 24.04 LTS; UEFI; nhân nhánh GA đã được kiểm thử theo bản kê K-07 |
| Lưu trữ | Volume 40 GiB cho hệ thống; volume 20 GiB cho dữ liệu ứng dụng |
| Mạng | Giao diện ens3; địa chỉ tài liệu 192.0.2.20/24; gateway mô phỏng 192.0.2.1 |
| Tên dịch vụ | so-lab.example.test, chỉ là tên giả dùng trong hồ sơ |
| Cấu hình mạng | Netplan, renderer networkd; nguồn quản lý thủ công đã được xác nhận trong kịch bản |
| Phần mềm | openssh-server và gói nền theo bản kê P-17; ứng dụng nội bộ theo A-09 |
| Snap | Có snapd trong bản kê; không có ứng dụng Snap nằm trong đường phục vụ dịch vụ này |
| Chủ sở hữu | Vai trò “Trưởng ca LAB”; người phục hồi và người nghiệm thu là hai vai trò khác nhau |
| Truy cập cứu hộ | Console máy ảo đã được giả định sẵn sàng; hồ sơ cấp quyền giả LAB-ACCESS-03 |
| Cấu hình chuẩn | C-17, chốt lúc 08:40 ngày 15/06/2026, múi giờ UTC+07:00 |
| Mục tiêu | RPO không quá 30 phút; RTO không quá 60 phút |
| Sự cố | Dịch vụ ngừng phục vụ lúc 09:00 cùng ngày; volume hệ thống không đọc được |
| Phát hiện | Người trực nhận cảnh báo lúc 09:08 |
| Bản B-0100 | Bản sao nhất quán toàn bộ hai volume, điểm dữ liệu 01:00 cùng ngày |
| Bản B-0845 | Bản sao nhất quán toàn bộ hai volume, điểm dữ liệu 08:45 cùng ngày; bao gồm C-17 |
| Nơi lưu bản sao | Kho LAB-BACKUP-B, độc lập với máy gốc và miền lưu trữ đã lỗi |
| Dữ liệu tại B-0845 | 12.480 bản ghi; mã cuối LAB-12480; tổng kiểm soát giả 248.600 điểm |
| Dữ liệu trước sự cố | Bản ghi cuối đã được chấp nhận là LAB-12489 lúc 08:59, theo sổ đối chiếu độc lập |
| Môi trường đích | Máy ảo thay thế tách biệt; đủ tài nguyên và tương thích UEFI |

Địa chỉ trong dải 192.0.2.0/24 và tên miền dùng trong bài chỉ phục vụ minh họa, không được áp dụng vào mạng thật. Các mã K-07, P-17, A-09 và LAB-ACCESS-03 không chứa phiên bản hay thông tin đăng nhập thật.

Yêu cầu người học giải trên giấy:

1. Hoàn thiện phần tổng quan, hồ sơ cấu hình và quy trình phục hồi.
2. Chọn bản sao; tính mức mất dữ liệu theo thời gian.
3. Lập thứ tự phục hồi có tránh xung đột với máy cũ.
4. Đặt tiêu chí nghiệm thu và ghi kết quả mô phỏng.
5. Tính thời gian phục hồi từ góc nhìn người dùng.

### 7.2. Phần tự đối chiếu: trích hồ sơ cấu hình

| Mã mục | Trạng thái chuẩn | Bằng chứng giả lập | Cách dùng khi phục hồi |
|---|---|---|---|
| CFG-OS | Ubuntu Server 24.04 LTS, amd64 | C-17 liên kết K-07 và P-17 | Đối chiếu nền tảng và nhân sau khởi động |
| CFG-BOOT | UEFI, sơ đồ phân vùng được quản lý trong C-17 | Sơ đồ S-04 đã làm sạch | Kiểm tra máy thay thế tương thích trước phục hồi |
| CFG-DATA | Hệ thống và dữ liệu ứng dụng nằm trên hai volume | S-04 và phạm vi B-0845 | Không bỏ quên volume dữ liệu |
| CFG-NET | ens3, Netplan, networkd; thông số mô phỏng như đề | N-06, chốt cùng C-17 | Đối chiếu adapter mới, không chép tên giao diện một cách mù quáng |
| CFG-SVC | Unit, tài khoản chạy, cấu hình và quyền theo A-09 | Danh mục dịch vụ D-09 | Kiểm tra cấu hình hiệu lực, dữ liệu và luồng sử dụng |
| CFG-BACKUP | B-0845 nhất quán ở mức ứng dụng, đủ hai volume | Báo cáo giả BK-0845 | Chọn bản phục hồi và đối chiếu số liệu |
| CFG-ACCESS | Console độc lập; quyền đọc bản sao được cấp theo vai trò | LAB-ACCESS-03 | Cấp quyền có ghi nhận, không nhúng bí mật vào hồ sơ |

Hồ sơ minh họa không điền phiên bản gói bịa thành một bản kê có thể cài đặt. Trong hệ thống thật, các mã tham chiếu này phải trỏ đến bằng chứng hạn chế truy cập chứa phiên bản và phạm vi đầy đủ.

### 7.3. Chọn điểm phục hồi

Chọn **B-0845**, với điều kiện báo cáo toàn vẹn, phạm vi hai volume và tính nhất quán ứng dụng đều được xác nhận trong dữ kiện mô phỏng.

Khoảng dữ liệu có nguy cơ mất:

**09:00 − 08:45 = 15 phút**, nằm trong mục tiêu RPO 30 phút.

B-0100 chỉ chứa dữ liệu đến 01:00, tạo khoảng mất dữ liệu tiềm năng **8 giờ**, không đáp ứng mục tiêu. Nó vẫn có thể là phương án cuối nếu B-0845 không dùng được, nhưng phải báo rõ vi phạm RPO và để người có thẩm quyền quyết định.

Theo sổ đối chiếu giả lập, có **9 bản ghi**, từ LAB-12481 đến LAB-12489, chưa có trong B-0845. Không tự ghi lại chúng từ trí nhớ. Cần giữ danh sách chênh lệch để chủ sở hữu dữ liệu quyết định xử lý. Nếu không có sổ đối chiếu độc lập, chỉ được kết luận khoảng thời gian có nguy cơ mất dữ liệu, không được khẳng định số bản ghi.

### 7.4. Quy trình phục hồi đã điền

**Điều kiện bắt đầu:** trưởng ca phê duyệt phục hồi; có console, quyền đọc kho sao lưu, môi trường thay thế và người nghiệm thu. Đây là phục hồi từ ảnh sao lưu độc lập, không dựa vào snapshot trên máy đã hỏng.

| Bước | Công việc mô phỏng | Điều kiện để đi tiếp |
|---|---|---|
| 1. Khoanh vùng | Đánh dấu máy gốc không được nhận lưu lượng; lưu mốc sự cố và triệu chứng | Xác nhận máy gốc không thể cùng phục vụ khi máy mới mở lại |
| 2. Chọn bản | Đối chiếu B-0845 với C-17, phạm vi cả hai volume và báo cáo nhất quán | Đúng mã bản sao, đọc được, đủ phạm vi; không có dấu hiệu bị sửa trái phép |
| 3. Chuẩn bị đích | Tạo môi trường thay thế tách biệt, kiểm tra UEFI và dung lượng | Không kết nối vào luồng người dùng; không ghi đè nguồn bằng chứng |
| 4. Phục hồi | Phục hồi cả hai volume theo phương thức đã được giả định kiểm thử | Khôi phục xong và đối chiếu toàn vẹn; không chỉ dựa vào thông báo tác vụ |
| 5. Kiểm tra nền | Kiểm tra khởi động, nhân, điểm gắn, quyền dữ liệu, thời gian và log | Phù hợp cấu hình chuẩn hoặc có ngoại lệ được duyệt |
| 6. Kiểm tra mạng | Đối chiếu adapter, cấu hình và đường quản trị của máy thay thế | Không trùng định danh/địa chỉ với máy gốc; có kế hoạch chuyển sang địa chỉ dịch vụ |
| 7. Kiểm tra ứng dụng | Xác nhận số bản ghi, tổng kiểm soát và luồng nghiệp vụ bằng dữ liệu giả | Tất cả tiêu chí nghiệm thu trong mục sau đạt |
| 8. Mở dịch vụ | Người nghiệm thu chấp thuận; chuyển lưu lượng có kiểm soát | Chỉ một máy giữ vai trò phục vụ chính |
| 9. Theo dõi | Theo dõi cảnh báo, xác nhận có bản sao mới, ghi chênh lệch dữ liệu | Biên bản đầy đủ và có người nhận việc còn mở |

**Điểm dừng:** không đọc được B-0845, thiếu volume, sai mã cấu hình, chưa kiểm soát được máy gốc, dữ liệu kiểm tra không khớp, quyền khôi phục không hợp lệ hoặc xuất hiện dấu hiệu xâm nhập. Khi dừng, giữ hiện trạng, ghi nguyên nhân và chuyển cấp; không tự tiếp tục bằng cách bỏ qua kiểm tra.

### 7.5. Nhật ký thời gian mô phỏng

Tất cả mốc dưới đây cùng ngày 15/06/2026, UTC+07:00.

| Mốc | Sự kiện |
|---|---|
| 09:00 | Dịch vụ ngừng phục vụ người dùng |
| 09:08 | Người trực nhận cảnh báo |
| 09:12 | Phê duyệt nhánh phục hồi; cô lập vai trò phục vụ của máy gốc |
| 09:32 | Hoàn tất phục hồi dữ liệu sang môi trường tách biệt |
| 09:42 | Hoàn tất đối chiếu hệ điều hành, cấu hình và dữ liệu |
| 09:50 | Nghiệm thu luồng sử dụng đạt; mở dịch vụ |
| 10:05 | Kết thúc giai đoạn theo dõi tăng cường ban đầu |

Thời gian phục hồi theo định nghĩa của bài:

**RTO quan sát mô phỏng = 09:50 − 09:00 = 50 phút ≤ 60 phút.**

Nếu tính từ lúc nhận cảnh báo, kết quả sẽ chỉ là 42 phút và bỏ sót 8 phút người dùng đã bị gián đoạn. Giai đoạn theo dõi sau khi mở dịch vụ được ghi riêng; nếu tiêu chí nghiệm thu yêu cầu phải hoàn tất giai đoạn đó mới được coi là phục hồi, mốc kết thúc RTO phải thay đổi theo thỏa thuận ban đầu.

### 7.6. Biên bản nghiệm thu mô phỏng

| Phép thử | Kỳ vọng | Kết quả giả lập | Kết luận |
|---|---|---|---|
| Khởi động và lưu trữ | Đúng nền tảng, đủ hai volume và điểm gắn | Khớp C-17, S-04, K-07 | Đạt trên giấy |
| Cấu hình và quyền | Dịch vụ đọc được cấu hình/dữ liệu bằng đúng vai trò | Khớp A-09; không dùng quyền quản trị thay tài khoản dịch vụ | Đạt trên giấy |
| Toàn vẹn bản phục hồi | Phù hợp bản kê của B-0845 | Báo cáo mô phỏng khớp | Đạt trên giấy |
| Số lượng và kiểm soát dữ liệu | 12.480 bản ghi, mã cuối LAB-12480, tổng 248.600 điểm | Cả ba giá trị đều khớp | Đạt trên giấy |
| Luồng người dùng | Tra cứu bản ghi giả đã biết và thực hiện thao tác thử được phép | Kết quả đúng; thao tác thử được tách khỏi bộ số liệu đối chiếu ban đầu | Đạt trên giấy |
| Truy cập và mạng | Quản trị qua đường được duyệt; không có máy chính trùng vai trò | Đường quản trị và đường người dùng đều đạt trong mô phỏng | Đạt trên giấy |
| Mục tiêu phục hồi | Mất dữ liệu tiềm năng ≤ 30 phút; gián đoạn ≤ 60 phút | 15 phút và 50 phút | Đạt mục tiêu mô phỏng |

Biên bản phải kèm giới hạn: “Đây là diễn tập bàn giấy. Chưa chứng minh tốc độ phục hồi thật, khả năng đọc bản sao thật, quyền console thật hay hành vi ứng dụng thật”.

Việc còn mở: chủ sở hữu dữ liệu rà soát 9 bản ghi chênh lệch; nhóm vận hành lên lịch thử phục hồi kỹ thuật có phê duyệt; người giữ hồ sơ cập nhật kết quả thật khi có. Không kết luận hệ thống đã sẵn sàng sản xuất chỉ từ bảng mô phỏng này.

## 8. Kiểm tra chất lượng bộ hồ sơ trước bàn giao

### 8.1. Danh sách tự kiểm

- [ ] Có phạm vi tài sản, chủ sở hữu và người thay thế.
- [ ] Phân biệt cấu hình chuẩn, cấu hình đã lưu, runtime và kết quả kiểm chứng.
- [ ] Ghi đầy đủ Ubuntu, nhân, boot, đĩa, mạng, APT, Snap và dịch vụ trong phạm vi.
- [ ] Có bản kê thay đổi cục bộ, không chỉ danh sách gói.
- [ ] Biết bản sao chứa gì, không chứa gì và điểm nhất quán dữ liệu.
- [ ] RPO/RTO có đơn vị, mốc bắt đầu/kết thúc và người chấp thuận.
- [ ] Có đường cứu hộ độc lập, điều kiện truy cập và phương án khi máy gốc không còn.
- [ ] Có điểm dừng trước hành động có thể làm mất dữ liệu.
- [ ] Phục hồi không tạo hai máy cùng nhận ghi vào một vai trò dịch vụ.
- [ ] Kiểm tra cả hệ điều hành, dịch vụ và nghiệp vụ.
- [ ] Không chứa bí mật hoặc dữ liệu cá nhân thật.
- [ ] Các kết quả giả lập được ghi rõ, không bị trình bày như bằng chứng vận hành thật.
- [ ] Có bản tài liệu truy cập được khi máy gặp sự cố.
- [ ] Có điểm còn mở, người nhận việc và tiêu chí đóng việc.

### 8.2. Tiêu chí hoàn thành bài

Bài đạt về mặt hồ sơ khi người học nộp được một gói nhất quán cho **chính tình huống ở mục 7**: tổng quan, hồ sơ cấu hình, quy trình vận hành, kế hoạch sao lưu, phương án cứu hộ và biên bản diễn tập bàn giấy.

Người đọc khác phải tự tìm được ba câu trả lời mà không cần hỏi tác giả:

1. Trạng thái nào là chuẩn và bằng chứng nào hỗ trợ?
2. Nếu mất máy ngay bây giờ, dữ liệu và dịch vụ sẽ được phục hồi từ đâu?
3. Ai được phép quyết định, ai kiểm tra và khi nào phải dừng?

Nếu thiếu bản sao có thể truy cập độc lập, thiếu tiêu chí nghiệm thu hoặc chứa bí mật thật, bộ hồ sơ chưa đủ điều kiện bàn giao. Hoàn thành tài liệu không thay thế thử phục hồi kỹ thuật trong môi trường được phép.

## Kết luận

Tài liệu vận hành tốt nối được **cấu hình chuẩn, trạng thái thực tế, bản sao và kết quả kiểm thử**. Hồ sơ cấu hình giúp biết cần phục hồi điều gì; phương án cứu hộ giúp chọn đúng nhánh; biên bản kiểm thử cho biết mức tin cậy thực sự. Với Ubuntu trên máy trạm hay máy chủ, nguyên tắc chung là ghi đúng phạm vi, bảo vệ thông tin nhạy cảm và không tuyên bố phục hồi thành công trước khi đáp ứng tiêu chí đã thống nhất.

