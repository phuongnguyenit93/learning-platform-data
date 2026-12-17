# Phạm vi hỗ trợ, kho phần mềm và lựa chọn phiên bản phù hợp

Một bản Ubuntu còn được hỗ trợ không có nghĩa mọi chương trình trên máy đều nhận cùng loại bản vá và cùng cam kết xử lý sự cố. Máy có thể dùng gói từ kho chính thức, PPA, kho của nhà cung cấp, Snap và phần mềm tự biên dịch; mỗi nguồn tạo ra một phần trách nhiệm vận hành riêng.

Bài học thuộc chương Bản phân phối của module OPERATING_SYSTEM_LINUX. Mục tiêu là nối ba câu hỏi: **hệ thống được hỗ trợ đến đâu, phần mềm đến từ đâu và phiên bản nào phù hợp với yêu cầu sử dụng**. Ubuntu là môi trường thực hành cho cả máy trạm và máy chủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bảo trì bảo mật, hỗ trợ kỹ thuật và hỗ trợ tương thích của ứng dụng.
- Đọc cấu trúc cơ bản của nguồn APT theo bản phát hành, pocket và component.
- Nhận diện sự khác nhau giữa kho chính thức và nguồn bên thứ ba.
- Kiểm tra nguồn gói và trạng thái hỗ trợ trên máy Ubuntu.
- Lập một quyết định chọn phiên bản có căn cứ và thời điểm xem xét lại.

## 1. “Được hỗ trợ” cần một phạm vi cụ thể

Khi một tài liệu nói “hỗ trợ Ubuntu”, hãy tìm cả phiên bản, kiến trúc, thành phần và loại hỗ trợ. Không thể thay những chi tiết này bằng một nhãn chung.

| Loại hỗ trợ | Câu hỏi cần làm rõ | Ví dụ chứng cứ |
| --- | --- | --- |
| Bảo trì bảo mật | Ai đánh giá và phát hành bản sửa cho gói nào, trong thời gian nào? | Chính sách bảo mật, phạm vi gói, thông báo bản vá |
| Sửa lỗi chức năng | Lỗi nào được tiếp nhận và có chính sách đưa bản sửa ra sao? | Chính sách cập nhật, hệ thống theo dõi lỗi |
| Hỗ trợ kỹ thuật | Có kênh yêu cầu trợ giúp, thời gian phản hồi và điều khoản nào? | Hợp đồng hoặc chính sách dịch vụ |
| Tương thích ứng dụng | Nhà cung cấp chấp nhận ứng dụng chạy trên nền tảng nào? | Ma trận hỗ trợ ứng dụng và phiên bản |
| Tương thích phần cứng | Thiết bị, firmware, driver và kernel nào đã được kiểm chứng? | Chứng nhận đúng mẫu máy và kết quả thử thực tế |

Một gói có bản vá bảo mật không tự mang theo hợp đồng hỗ trợ sự cố 24/7. Ngược lại, có một kênh hỗ trợ kỹ thuật cũng không cho phép bỏ qua việc cập nhật.

Cần tách **được phép tiếp cận bản vá** với **đã áp dụng bản vá**. Máy vẫn có thể chạy gói cũ do chưa cập nhật, bị giữ phiên bản, lỗi nguồn hoặc chưa khởi động lại thành phần cần thiết.

### Vòng đời dài phải đi cùng phạm vi gói

LTS là một chính sách hỗ trợ dài hạn cho một dòng phát hành. Khi chọn Ubuntu, tra đúng bản và hình thức bảo trì tại [trang vòng đời Ubuntu](https://ubuntu.com/about/release-cycle). Thời hạn cần được ghi bằng ngày hoặc tháng cụ thể tại lúc lập kế hoạch, kèm ngày tra cứu.

Các giai đoạn tiêu chuẩn, mở rộng hoặc add-on không phải cùng một quyền lợi tự động cho mọi máy. Ubuntu Pro mở rộng phạm vi bảo trì theo dịch vụ và điều kiện sử dụng; cam kết cho gói chính thức không tự bao phủ mã tự viết hoặc mọi kho ngoài. [Giới thiệu Ubuntu Pro](https://ubuntu.com/pro).

Tương tự, một bản Ubuntu flavor, một ảnh container, một kernel chuyên biệt hoặc sản phẩm đi kèm có thể có thông tin vòng đời cần kiểm tra riêng. Không lấy thời hạn của một sản phẩm để đại diện cho toàn bộ hệ sinh thái.

## 2. Kho phần mềm làm nhiều việc hơn lưu tệp cài đặt

Kho cung cấp tập gói, chỉ mục phiên bản và dữ liệu để trình quản lý gói giải quyết phụ thuộc. Từ đó máy có thể nhận cập nhật theo một dòng phần mềm đã cấu hình.

Khi lựa chọn kho, người quản trị thực chất đang lựa chọn thêm:

- Ai được tin cậy để cung cấp bản cập nhật.
- Gói được xây cho bản phát hành và kiến trúc nào.
- Chính sách thay đổi và thời gian duy trì.
- Khả năng kiểm kê, kiểm thử và phục hồi khi có sự cố.

Tải được một tệp `.deb` từ Internet chỉ cho thấy có một tệp để cài. Nó chưa cho biết sau này máy nhận bản vá bằng cách nào, ai chịu trách nhiệm và các phụ thuộc có phù hợp với nền tảng không.

### Chữ ký bảo vệ chuỗi phân phối, không thay đánh giá nhà cung cấp

APT kiểm tra dữ liệu xác thực kho để bảo vệ tính toàn vẹn và nguồn phát hành trong chuỗi tin cậy. Tuy vậy, việc một kho có chữ ký hợp lệ không bảo đảm phần mềm bên trong không có lỗi hoặc mã gây hại; bạn vẫn phải quyết định có tin đơn vị nắm khóa xuất bản đó hay không. [Hướng dẫn apt-secure(8)](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

Khi gặp lỗi xác thực, kiểm tra nguồn và cấu hình khóa theo tài liệu chính thức. Tắt xác thực để bỏ qua lỗi không làm nguồn trở nên đáng tin cậy hơn.

## 3. Đọc cấu trúc nguồn Ubuntu

Cần phân biệt ba thông tin:

| Khái niệm | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| Series | Dòng Ubuntu cụ thể | `noble` tương ứng Ubuntu 24.04 LTS |
| Pocket | Nhánh phân phối gói trong dòng đó | `security`, `updates`, `backports` |
| Component | Nhóm gói theo cách phân loại của Ubuntu | `main`, `restricted`, `universe`, `multiverse` |

Suite kết hợp series và pocket; chẳng hạn `noble-security`. Không nhầm `security` với component `main`. Xem [cấu trúc package archive Ubuntu](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/package-archive/).

### Component giúp nhận diện phạm vi ban đầu

| Component | Đặc điểm cần biết |
| --- | --- |
| `main` | Phần mềm tự do, nguồn mở được Canonical duy trì |
| `restricted` | Các thành phần có hạn chế giấy phép, thường gặp ở driver độc quyền |
| `universe` | Tập phần mềm nguồn mở được cộng đồng duy trì |
| `multiverse` | Phần mềm có hạn chế về giấy phép hoặc các điều kiện khác cần kiểm tra |

Đây là phân loại ban đầu, chưa phải kết luận rằng mọi gói thuộc nhóm đó có cùng điều khoản sử dụng hoặc hỗ trợ trong mọi hoàn cảnh. [Giới thiệu các kho Ubuntu](https://help.ubuntu.com/community/Repositories/Ubuntu).

Với Ubuntu LTS, phạm vi bảo trì chuẩn và phạm vi ESM của Ubuntu Pro cần được đối chiếu theo dịch vụ, gói và bản phát hành. Universe có thể nhận đóng góp cộng đồng, nhưng không nên suy từ việc “có trong kho Ubuntu” thành một cam kết bảo trì giống Main trên mọi máy. [Giải thích Main, Universe và ESM](https://ubuntu.com/security/esm).

### Pocket giúp nhận diện luồng cập nhật

| Pocket | Cách hiểu |
| --- | --- |
| Bản gốc, ví dụ `noble` | Gói thuộc thời điểm phát hành ban đầu |
| `noble-security` | Luồng cập nhật bảo mật của dòng đó |
| `noble-updates` | Luồng cập nhật duy trì khác sau phát hành |
| `noble-proposed` | Vùng kiểm chứng cập nhật trước khi phổ biến rộng |
| `noble-backports` | Các phiên bản được đưa ngược về dòng đó theo quy trình backport |

Bảng minh họa cấu trúc, không phải chỉ dẫn bật mọi pocket. `proposed` có mục đích kiểm chứng; `backports` có chính sách duy trì riêng. Chỉ bật một nguồn khi đã hiểu mục đích và người chịu trách nhiệm. [Tài liệu package archive](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/package-archive/).

Trong công việc thực tế, giữ nguồn cùng đúng series là nền tảng để tránh phụ thuộc bị trộn ngoài ý muốn. Không thêm kho của bản Ubuntu khác chỉ vì nó chứa phiên bản ứng dụng mới hơn.

## 4. Nguồn bên thứ ba và phần mềm ngoài APT

### PPA và kho của nhà cung cấp

Một PPA hoặc kho ngoài có thể đáp ứng nhu cầu phần mềm đặc thù. Trước khi dùng, cần biết:

1. Danh tính và kênh công bố chính thức của đơn vị duy trì.
2. Các bản Ubuntu và kiến trúc được hỗ trợ.
3. Gói nào có thể bị thay thế ngoài ứng dụng bạn định cài.
4. Cách xử lý bảo mật, lịch duy trì và thời điểm kết thúc hỗ trợ.
5. Cách gỡ nguồn hoặc chuyển sang nguồn khác mà vẫn giữ dịch vụ hoạt động.

Một gói có số phiên bản cao hơn từ kho ngoài có thể trở thành ứng viên mà APT chọn theo chính sách ưu tiên. Vì vậy, thêm nguồn có thể ảnh hưởng nhiều hơn một lần cài ban đầu. Cần kiểm tra `apt-cache policy` trước khi chấp nhận thay đổi.

Chính sách chất lượng của nguồn được Ubuntu đưa vào mặc định cũng có phạm vi riêng; nó không đồng nghĩa mọi nguồn mà người dùng tự chọn bật đều do Ubuntu chịu trách nhiệm. [Chính sách Ubuntu về nguồn phần mềm bên thứ ba](https://ubuntu.com/project/docs/tech-board/3rd-party-software-sources/).

### Snap, container và phần mềm tự biên dịch

Các kênh này có thể có phiên bản và nhịp cập nhật riêng với kho APT. Với Snap, cần kiểm tra người phát hành và channel đang theo dõi; track và mức risk giúp tổ chức các dòng phát hành khác nhau. [Tài liệu channel Snapcraft](https://ubuntu.com/docs/snapcraft/9/reference/channels/).

Đối với container, danh sách gói của máy chủ không mô tả đầy đủ thư viện bên trong ảnh. Đối với phần mềm tự biên dịch, máy có thể không nhận được bản vá qua APT. Hồ sơ vận hành cần bao quát các phần này thay vì chỉ đếm gói `.deb`.

## 5. Chọn phiên bản từ yêu cầu sử dụng

### Bắt đầu bằng điều kiện bắt buộc

Không nên chọn chỉ bằng số phiên bản mới nhất hoặc thói quen dùng một bản cũ. Trước tiên liệt kê các điều kiện có thể loại một phương án:

| Nhóm yêu cầu | Câu hỏi kiểm tra |
| --- | --- |
| Ứng dụng | Phiên bản ứng dụng và nhà cung cấp hỗ trợ Ubuntu nào? |
| Phần cứng | Kiến trúc, card mạng, GPU, thiết bị lưu trữ có driver phù hợp không? |
| Thời gian vận hành | Còn bao nhiêu thời gian hỗ trợ so với thời hạn sử dụng dự kiến? |
| Gói cần thiết | Có trong nguồn được chấp nhận không, do ai duy trì? |
| Năng lực đội ngũ | Có thể kiểm thử và chuyển phiên bản với nhịp nào? |
| Hỗ trợ sự cố | Có cần cam kết phản hồi hoặc kênh hỗ trợ theo hợp đồng không? |
| Phục hồi | Có thể khôi phục dữ liệu và dịch vụ sau thay đổi không? |

Với phần cứng, có thể tra [danh mục thiết bị Ubuntu Certified](https://ubuntu.com/certified), rồi kiểm tra đúng mẫu máy, cấu hình và bản Ubuntu liên quan. Chứng nhận cho một mẫu hoặc cấu hình không tự áp dụng cho mọi thiết bị mang cùng thương hiệu.

### Cân nhắc LTS và bản trung gian

Một hệ thống cần nền tảng sử dụng dài, ít đợt chuyển phiên bản và có ứng dụng phù hợp thường có lý do chọn LTS còn đủ thời gian hỗ trợ. Một nhu cầu thử nghiệm hoặc yêu cầu thành phần mới có thể dẫn tới bản trung gian, nhưng phải chấp nhận lịch chuyển phiên bản thường xuyên hơn.

Hãy dùng ma trận ứng dụng và thử nghiệm thiết bị để quyết định. Nếu LTS đã đáp ứng được yêu cầu qua một cấu hình được hỗ trợ, không cần chuyển cả nền tảng chỉ vì có một bản mới hơn. Nếu LTS quá cũ không phù hợp với phần cứng hoặc ứng dụng, chữ “LTS” cũng không khắc phục được khoảng cách tương thích đó.

### Đưa vòng đời vào lịch dự án

Đặt mốc xem xét lại trước khi hết hỗ trợ và dành thời gian thử chuyển hệ thống. Một quyết định chọn bản phù hợp hôm nay cần đi kèm đường ra khi ứng dụng, hợp đồng hoặc hỗ trợ nền tảng thay đổi.

Ví dụ hồ sơ quyết định có thể ghi:

```text
Nền tảng dự kiến: Ubuntu LTS được ma trận ứng dụng chấp nhận
Vai trò máy: máy chủ ứng dụng nội bộ
Nguồn phần mềm: kho Ubuntu và một kho nhà cung cấp đã được duyệt
Điều kiện trước triển khai: thử driver, khôi phục dữ liệu, kết nối mạng
Phạm vi bảo trì: xác minh cho từng nhóm gói và dịch vụ đã bật
Mốc xem xét lại: ghi ngày cụ thể trước giới hạn hỗ trợ liên quan
Người chịu trách nhiệm: đội vận hành đã chỉ định
```

Đây là mẫu nội dung, không phải cấu hình tự động hoặc một khuyến nghị phiên bản cho mọi trường hợp.

## 6. Thực hành kiểm kê trên Ubuntu

### Phạm vi thực hành

Các lệnh chỉ đọc thông tin hoặc truy vấn trạng thái hiện có. Không thêm kho, thay khóa, kích hoạt subscription, cài gói hoặc nâng cấp hệ thống. Không cần `sudo` cho những bước thông thường này.

### Bước 1: nhận diện nền tảng và kiến trúc

```bash
cat /etc/os-release
dpkg --print-architecture
uname -r
```

Ghi bản Ubuntu, codename, kiến trúc gói và kernel đang chạy vào các cột riêng. Kiến trúc hiển thị là đầu vào để đối chiếu khả năng cung cấp gói; không thay bằng suy đoán từ tên thương mại của CPU.

### Bước 2: tìm tệp cấu hình nguồn APT

```bash
find /etc/apt -maxdepth 2 -type f \( -name 'sources.list' -o -name '*.list' -o -name '*.sources' \) -print
```

APT dùng cả dạng dòng trong `.list` và dạng deb822 trong `.sources`. Cấu hình thực tế có thể khác theo bản cài hoặc công cụ quản trị, vì vậy xem kết quả trước khi chọn tệp cần đọc. [Hướng dẫn sources.list(5)](https://manpages.debian.org/bookworm/apt/sources.list.5.en.html).

Ví dụ, chỉ chạy lệnh đọc sau nếu tệp tương ứng có trong kết quả:

```bash
cat /etc/apt/sources.list.d/ubuntu.sources
```

Trong dạng deb822, tìm các trường như `URIs`, `Suites`, `Components` và `Signed-By`. Với dạng `.list`, đọc các phần tương ứng trên dòng `deb`. Ghi nguồn nào thuộc Ubuntu, nguồn nào là bên thứ ba, và series có khớp hệ điều hành không. Một mục bị chú thích hoặc có `Enabled: no` không tương đương một nguồn đang hoạt động.

Khi chia sẻ kết quả cho người khác, loại bỏ thông tin truy cập riêng nếu URL của kho nội bộ có chứa chúng. Giữ lại đủ dữ kiện để xác định nguồn mà không công bố thông tin xác thực.

### Bước 3: kiểm tra một gói cụ thể

```bash
dpkg-query -W -f='${Package}\t${Version}\n' bash
apt-cache policy bash
```

Đọc phiên bản đã cài, ứng viên và bảng nguồn. `Candidate` là ứng viên được APT lựa chọn theo dữ liệu và chính sách hiện có, không phải chứng nhận hỗ trợ của gói.

`apt-cache` làm việc với dữ liệu kho lưu trên máy. Nếu chỉ mục cũ, kết quả có thể chưa phản ánh trạng thái kho ở thời điểm quan sát. Ghi rõ giới hạn này trong hồ sơ thay vì kết luận máy đã đầy đủ bản vá. [Hướng dẫn apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

### Bước 4: xem phạm vi bảo trì nếu có Ubuntu Pro Client

Kiểm tra công cụ trước:

```bash
command -v pro
```

Nếu có đường dẫn trả về, có thể xem:

```bash
pro status
pro security-status
```

`pro status` cho biết trạng thái các dịch vụ Pro; `pro security-status` cung cấp góc nhìn về các gói APT đã cài và phạm vi bảo mật tương ứng. Chúng trả lời hai câu hỏi liên quan nhưng khác nhau. [Tham chiếu lệnh Pro Client](https://ubuntu.com/pro-client/docs/en/latest/references/commands/), [giải thích security-status](https://ubuntu.com/pro-client/docs/en/docs/explanations/how_to_interpret_the_security_status_command/).

Nếu không có công cụ, ghi “chưa kiểm tra bằng Pro Client”. Không cài hoặc gắn subscription chỉ để hoàn thành bài thực hành. Nếu lệnh báo lỗi hoặc cảnh báo, giữ thông tin đó làm điểm cần xác minh; không đổi cấu hình để ép trạng thái thành enabled.

Các số liệu APT không bao quát mọi Snap, container, thư viện đóng trong ứng dụng hoặc mã tự biên dịch. Cần kiểm kê các kênh đó riêng khi đánh giá hệ thống thật.

### Bước 5: đối chiếu tài liệu hỗ trợ

Tra đúng bản Ubuntu ở trang vòng đời chính thức và kiểm tra nhóm gói quan trọng trong ứng dụng. Với một vấn đề bảo mật cụ thể, [Ubuntu Security Notices](https://ubuntu.com/security/notices) giúp tìm thông tin bản sửa theo gói và bản phát hành; không chỉ so sánh số phiên bản upstream bằng mắt.

Kết quả thực hành nên có bảng sau:

| Thành phần | Phiên bản và nguồn | Chứng cứ phạm vi hỗ trợ | Việc còn thiếu |
| --- | --- | --- | --- |
| Hệ điều hành | Dữ liệu từ máy | Trang vòng đời đã tra, ngày tra cứu | Mốc chuyển bản nếu cần |
| Gói minh họa | `bash`, phiên bản đầy đủ và nguồn | Kết quả truy vấn và phạm vi tương ứng | Chỉ mục có mới không? |
| Ứng dụng quan trọng | Phiên bản thực tế, kênh cài | Ma trận nhà cung cấp hoặc đơn vị duy trì | Có trùng điều kiện hỗ trợ không? |
| Nguồn ngoài | Đơn vị, series, gói liên quan | Chính sách và tài liệu chính thức | Kế hoạch duy trì hoặc thay thế |

## 7. Tình huống tự luyện

### Đề bài

Một đội chuẩn bị một máy Ubuntu cho ứng dụng nghiệp vụ. Các dữ kiện dưới đây là giả định học tập, không mô tả một bản Ubuntu thực tế:

- Ứng dụng chỉ được nhà cung cấp hỗ trợ trên nền tảng A và kiến trúc amd64.
- Nền tảng A còn 18 tháng trong giai đoạn bảo trì mà đội hiện có quyền sử dụng.
- Đội muốn vận hành máy ít nhất 36 tháng.
- Một phụ thuộc của ứng dụng được cài từ kho ngoài, chỉ cam kết duy trì thêm 12 tháng.
- Đội có cửa sổ thay đổi mỗi quý và có môi trường thử nghiệm.

Hãy trả lời:

1. Có thể kết luận máy được hỗ trợ đầy đủ trong 36 tháng chỉ vì nền tảng A mang nhãn LTS không?
2. Những khoảng trống vòng đời nào phải xử lý?
3. Cần lấy thêm chứng cứ nào trước khi quyết định triển khai?
4. Hai phương án có thể đánh giá là gì?

### Gợi ý tự đối chiếu

1. Không. Nhãn LTS không thay thế thời gian còn lại, quyền sử dụng bảo trì hoặc phạm vi phụ thuộc.
2. Nền tảng mới bao phủ 18 tháng theo dữ kiện hiện tại, còn kho ngoài 12 tháng; cả hai đều ngắn hơn mục tiêu 36 tháng. Không cộng 18 và 12 thành 30 tháng vì chúng là các điều kiện diễn ra đồng thời trên cùng hệ thống.
3. Cần ma trận ứng dụng đầy đủ, khả năng hỗ trợ nền tảng mới của nhà cung cấp, chính sách kho ngoài, điều kiện mở rộng bảo trì nếu có và kết quả thử phần cứng/phục hồi.
4. Có thể đánh giá một kế hoạch chuyển phiên bản trong thời gian còn được hỗ trợ, hoặc một phương án mở rộng bảo trì và thay phụ thuộc bằng nguồn có vòng đời phù hợp. Mỗi phương án phải giữ tương thích ứng dụng và có mốc thực hiện cụ thể.

Một lời giải tốt chỉ ra ai chịu trách nhiệm cho từng khoảng trống. Chỉ ghi “sẽ cập nhật sau” chưa tạo ra kế hoạch đáp ứng mục tiêu vận hành.

## 8. Đưa quyết định vào vận hành

Sau khi chọn phiên bản, giữ hồ sơ nguồn gói, phạm vi hỗ trợ và thời điểm xem xét lại cùng cấu hình hệ thống. Khi thêm kho hoặc thay kênh ứng dụng, cập nhật hồ sơ đó vì phạm vi bảo trì của máy có thể thay đổi dù phiên bản Ubuntu giữ nguyên.

Một lựa chọn phù hợp là lựa chọn đáp ứng được ứng dụng, phần cứng, nguồn phần mềm và khả năng bảo trì trong toàn thời gian dự kiến. Kiểm tra các điều kiện này trước khi cài giúp giảm việc phải xử lý khoảng trống hỗ trợ khi hệ thống đã phục vụ người dùng.