# GNU/Linux, phần mềm tự do và giấy phép sử dụng trong thực tế

Một máy Ubuntu có thể chạy công cụ GNU, nhân Linux, ứng dụng nguồn mở và phần mềm độc quyền cùng lúc. Người quản trị cần hiểu từng thành phần đến từ đâu và được phép sử dụng, sửa đổi, phân phối theo điều kiện nào. Chỉ biết một chương trình “chạy trên Linux” chưa đủ để quyết định có thể đưa nó vào bộ cài giao khách hàng hay không.

Bài học thuộc phần Tổng quan Linux của module OPERATING_SYSTEM_LINUX, sử dụng Ubuntu làm môi trường thực hành. Nội dung giúp hình thành thói quen kiểm tra nguồn gốc và giấy phép trước khi quản lý gói, thay đổi hệ thống hoặc bàn giao máy chủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt nhân Linux, thành phần GNU và bản phân phối như Ubuntu.
- Giải thích phần mềm tự do, nguồn mở, miễn phí và mã nguồn chỉ được phép xem.
- Nhận diện hai nhóm giấy phép phổ biến: permissive và copyleft.
- Phân biệt sử dụng nội bộ, phân phối bản sao và cung cấp dịch vụ qua mạng.
- Tìm thông tin giấy phép của gói đã cài trên Ubuntu và ghi nhận chứng cứ cần thiết.

## 1. GNU, Linux và Ubuntu có vai trò gì?

### Nhân Linux

Nhân là thành phần quản lý tài nguyên và làm trung gian giữa chương trình với phần cứng: lập lịch CPU, quản lý bộ nhớ, thiết bị, hệ thống tệp và giao tiếp mạng. Trong ngữ cảnh kỹ thuật chính xác, Linux là tên nhân; một nhân riêng lẻ chưa cung cấp toàn bộ môi trường làm việc thường thấy trên máy tính.

### Thành phần GNU

GNU là dự án phát triển một hệ thống phần mềm tự do kiểu Unix. Nhiều thành phần quen thuộc trên Ubuntu đến từ hệ sinh thái GNU, chẳng hạn Bash, GNU Coreutils và GCC. Shell nhận lệnh của người dùng; các tiện ích thực hiện công việc như sao chép tệp; trình biên dịch hỗ trợ xây dựng chương trình. Chúng có vai trò khác với nhân.

Tên GNU/Linux nhấn mạnh sự kết hợp giữa nhân Linux và nhiều thành phần GNU trong một hệ thống. Trong giao tiếp thường ngày, “Linux” cũng được dùng như tên gọi ngắn cho cả hệ điều hành. Khi chẩn đoán lỗi, nên nói rõ đang đề cập đến nhân, tiện ích hay bản phân phối để tránh nhầm phạm vi xử lý.

### Bản phân phối

Ubuntu tập hợp nhân, công cụ dòng lệnh, thư viện, dịch vụ hệ thống, trình quản lý gói và có thể cả môi trường đồ họa. Nhà phát hành lựa chọn phiên bản, tích hợp chúng, cung cấp kho gói và phát hành cập nhật. Những thành phần này không nhất thiết do cùng một tổ chức viết hoặc dùng cùng giấy phép.

```text
Ứng dụng và dịch vụ
        ↓
Shell, tiện ích, thư viện trong không gian người dùng
        ↓
Nhân Linux
        ↓
CPU, bộ nhớ, ổ đĩa, thiết bị mạng

Ubuntu = tập hợp và tích hợp các lớp thành một bản phân phối
```

Trên Ubuntu, có thể quan sát hai lớp thông tin khác nhau:

```bash
uname -r
cat /etc/os-release
```

`uname -r` cho biết phiên bản nhân đang chạy; `/etc/os-release` mô tả bản phân phối. Hai kết quả phục vụ nhận diện hệ thống, không phải chứng nhận giấy phép cho mọi chương trình trên máy.

## 2. “Tự do” nói về quyền, không nói về giá

Trong định nghĩa phần mềm tự do, người dùng có bốn quyền cơ bản: chạy chương trình cho mục đích của mình; nghiên cứu và sửa đổi; chia sẻ bản sao; chia sẻ bản đã sửa. Hai quyền liên quan đến nghiên cứu và sửa đổi đòi hỏi khả năng tiếp cận mã nguồn. Một sản phẩm có thể thu phí mà vẫn là phần mềm tự do. Xem [định nghĩa của dự án GNU](https://www.gnu.org/philosophy/free-sw.html).

Các thuật ngữ sau trả lời những câu hỏi khác nhau:

| Thuật ngữ | Ý nghĩa cần kiểm tra |
| --- | --- |
| Free software — phần mềm tự do | Người dùng có các quyền tự do đối với phần mềm |
| Open source — phần mềm nguồn mở | Giấy phép đáp ứng tiêu chí nguồn mở, gồm quyền phân phối và tạo bản sửa đổi |
| Freeware — phần mềm miễn phí | Không thu phí trong một phạm vi sử dụng; có thể vẫn hạn chế sao chép hoặc sửa đổi |
| Source-available | Cho xem mã nguồn, nhưng quyền sử dụng hoặc phân phối có thể bị hạn chế |
| Public domain | Tình trạng quyền tác giả riêng biệt; không thể suy ra chỉ từ việc tải được mã nguồn |

Theo [Open Source Definition của OSI](https://opensource.org/osd), chỉ cho truy cập mã nguồn chưa đủ để gọi là nguồn mở. Ví dụ, giấy phép cấm sử dụng thương mại không đáp ứng tiêu chí không phân biệt lĩnh vực sử dụng. Free software và open source có phạm vi thực tế giao nhau rất lớn, nhưng nhấn mạnh những cách lý giải khác nhau về quyền và cách phát triển phần mềm.

Một kho mã công khai thiếu giấy phép cũng chưa cho bạn căn cứ để tự do phân phối lại. Khi kiểm kê, ghi nhận trạng thái “chưa xác định”, tìm thông báo quyền tác giả và xin thông tin từ bên cung cấp. Không tự gán MIT hoặc GPL vì thấy dự án khác làm như vậy. [Debian giải thích quan hệ giữa quyền tác giả và giấy phép](https://www.debian.org/intro/free).

## 3. Đọc giấy phép theo hành động thực tế

Giấy phép là tập điều kiện cho phép thực hiện các hành động với phần mềm. Khi đọc, đừng chỉ tìm tên giấy phép; hãy xác định:

1. Thành phần và phiên bản nào được cấp phép?
2. Bạn chạy, sửa mã, liên kết thư viện hay phân phối bản sao?
3. Ai nhận bản sao hoặc tương tác với phiên bản đã sửa?
4. Cần giữ thông báo, cấp bản giấy phép, cung cấp nguồn hay đáp ứng điều kiện nào khác?

### Permissive và copyleft

**Permissive** thường cho phép tái sử dụng rộng, kể cả trong sản phẩm độc quyền, với các điều kiện như giữ thông báo và bản giấy phép. “Ít điều kiện” không có nghĩa là không cần làm gì.

**Copyleft** dùng điều kiện giấy phép để duy trì quyền của người nhận đối với phần mềm thuộc phạm vi điều chỉnh. Phạm vi có thể là chương trình, thư viện hoặc các tệp cụ thể, tùy giấy phép. Không nên áp dụng một quy tắc chung cho mọi loại copyleft.

| Giấy phép tiêu biểu | Điểm người quản trị cần nhận diện | Nguồn đối chiếu |
| --- | --- | --- |
| MIT | Cho phép sử dụng và phân phối rộng; giữ thông báo quyền tác giả và thông báo cấp phép trong các bản sao hoặc phần đáng kể | [MIT tại OSI](https://opensource.org/license/mit) |
| BSD-3-Clause | Giữ các thông báo bắt buộc; không dùng tên chủ sở hữu hoặc người đóng góp để quảng bá sản phẩm phái sinh khi chưa có phép | [Văn bản BSD-3-Clause](https://spdx.org/licenses/BSD-3-Clause.html) |
| Apache-2.0 | Có điều khoản bằng sáng chế; khi phân phối phải giữ giấy phép, thông báo liên quan, ghi rõ tệp sửa và xử lý NOTICE nếu có | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| GPL-2.0 / GPL-3.0 | Copyleft đối với chương trình thuộc phạm vi giấy phép; phân phối mã thực thi kéo theo yêu cầu về nguồn tương ứng theo đúng điều khoản của phiên bản | [GPLv2](https://spdx.org/licenses/GPL-2.0-only.html), [GPLv3](https://spdx.org/licenses/GPL-3.0-only.html) |
| LGPL, ví dụ LGPL-2.1 | Có điều kiện cho phép liên kết ứng dụng dùng giấy phép khác; vẫn phải đáp ứng nghĩa vụ với thư viện và khả năng sửa/thay hoặc liên kết lại theo cách áp dụng | [LGPLv2.1](https://spdx.org/licenses/LGPL-2.1-only.html) |
| AGPL-3.0 | Có thêm điều kiện về việc cung cấp nguồn tương ứng cho người dùng tương tác từ xa với phiên bản đã sửa qua mạng | [AGPLv3, mục 13](https://spdx.org/licenses/AGPL-3.0-only.html) |

Bảng chỉ giúp nhận diện điểm cần đọc; không thay toàn văn giấy phép. Ví dụ, “dùng thư viện LGPL” chưa đủ để kết luận cách đóng gói hợp lệ: liên kết tĩnh, liên kết động và quyền thay thư viện của người nhận có thể dẫn đến cách thực hiện nghĩa vụ khác nhau.

### Phiên bản và ngoại lệ có ý nghĩa

`GPL-2.0-only` và `GPL-2.0-or-later` khác nhau. Dạng thứ nhất chỉ cho phép phiên bản 2; dạng thứ hai cho phép lựa chọn phiên bản 2 hoặc một phiên bản sau theo thông báo cấp phép. Không tự chuyển mọi gói GPL sang GPLv3. Xem [ghi chú định danh GPLv2 của SPDX](https://spdx.org/licenses/GPL-2.0-only.html).

Nhân Linux được cấp phép GPLv2-only cho toàn thể nhân, với ngoại lệ syscall được ghi rõ. Chương trình trong không gian người dùng không tự động phải theo GPL chỉ vì gọi hệ thống để làm việc với nhân. Các tệp thành phần có thể mang thông báo giấy phép tương thích riêng. Đây là ví dụ cho thấy phải đọc cả ngoại lệ và phạm vi áp dụng. [Tài liệu giấy phép nhân Linux](https://docs.kernel.org/process/license-rules.html).

Không suy từ quy tắc syscall sang mọi loại tích hợp. Sao chép mã, liên kết thư viện và phát triển mô-đun nhân là các tình huống cần kiểm tra riêng; chúng không tương đương với việc chạy một ứng dụng trên Ubuntu.

## 4. Ba tình huống thường gặp

### Chạy và sửa phần mềm GPL để dùng nội bộ

Một nhóm quản trị sửa công cụ GPL rồi chỉ sử dụng trong cùng tổ chức, không chuyển bản sao ra ngoài. GPL không tự yêu cầu đưa bản sửa đó lên một kho công khai. Tuy nhiên, cần phân biệt người dùng nội bộ với việc cung cấp bản sao cho khách hàng hoặc các pháp nhân khác. [GNU GPL FAQ về sử dụng và phát hành bản sửa](https://www.gnu.org/licenses/gpl-faq.html#GPLRequireSourcePostedPublic).

Việc dùng GNU Coreutils để sao chép tệp của doanh nghiệp cũng không tự biến các tệp đó thành phần mềm GPL. Cần phân biệt chương trình với dữ liệu được chương trình xử lý.

### Bàn giao bản sao cho khách hàng

Một đội đóng gói máy ảo có chứa chương trình GPL đã sửa rồi giao cho khách hàng. Đây là thời điểm phải xem xét nghĩa vụ phân phối. Kế hoạch bàn giao cần xác định bản nguồn tương ứng, thông báo thay đổi, giấy phép và cách người nhận lấy nguồn theo phương án được giấy phép cho phép. Một liên kết chung đến trang chủ dự án không chứng minh rằng khách hàng lấy được nguồn đúng với bản nhị phân đã giao. [GPLv3, mục 4–6](https://spdx.org/licenses/GPL-3.0-only.html).

Đưa nhiều chương trình độc lập vào cùng máy ảo không tự khiến toàn bộ chúng có một giấy phép duy nhất. Dù vậy, mỗi thành phần được phân phối vẫn cần được kiểm tra. Container, ảnh máy ảo và USB cài đặt đều có thể chứa các bản sao phần mềm; đổi định dạng đóng gói không loại bỏ nghĩa vụ sẵn có.

### Chạy dịch vụ có sửa mã qua mạng

Nếu một ứng dụng GPL thông thường chỉ được chạy trên máy chủ và người dùng truy cập qua mạng, riêng việc tương tác đó không đồng nghĩa với trao bản sao chương trình. AGPLv3 có điều kiện bổ sung: nếu sửa chương trình, phiên bản sửa phải cung cấp rõ cơ hội nhận nguồn tương ứng cho người tương tác từ xa qua mạng theo mục 13. Vì vậy, khi triển khai một dịch vụ AGPL đã sửa, cần kiểm tra cả giao diện cung cấp nguồn. [AGPLv3](https://spdx.org/licenses/AGPL-3.0-only.html).

Đừng ghi một kết luận chung rằng “dịch vụ web không bao giờ phải cung cấp nguồn”. Hãy ghi tên giấy phép, phiên bản, phần đã sửa và cách dịch vụ hoạt động trước khi quyết định.

## 5. Thực hành: tìm giấy phép của một gói trên Ubuntu

### Điều kiện và kết quả cần đạt

Dùng một máy Ubuntu có gói `bash` đã cài. Những lệnh dưới đây chỉ đọc thông tin, không cần `sudo` và không cài hoặc gỡ gói. Mục tiêu là liên kết được **tên gói → phiên bản → tệp giấy phép**, thay vì chỉ đoán từ tên lệnh.

### Bước 1: xác định gói và phiên bản

```bash
dpkg-query -W -f='${Package}\t${Version}\t${Status}\n' bash
```

Kiểm tra trạng thái có nội dung `install ok installed`. Phiên bản thực tế tùy bản Ubuntu và mức cập nhật, vì vậy không cần khớp một chuỗi phiên bản cố định trong bài.

`dpkg-query` đọc cơ sở dữ liệu gói Debian trên máy. Nó không phải danh mục đầy đủ cho phần mềm cài qua Snap, mã tự biên dịch, chương trình chép tay hoặc các thư viện nằm trong container.

### Bước 2: tìm tệp copyright do gói cung cấp

```bash
dpkg-query -L bash | grep '/copyright$'
less /usr/share/doc/bash/copyright
```

Trong `less`, dùng phím mũi tên để đọc và nhấn `q` để thoát. Ubuntu quy định gói cài thông tin quyền tác giả và giấy phép tại `/usr/share/doc/<tên-gói>/copyright`. [Tài liệu đóng gói Ubuntu](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/debian-directory/).

Khi đọc, tìm chủ sở hữu, giấy phép, phiên bản giấy phép, phạm vi tệp và ngoại lệ. Có thể một tệp copyright liệt kê nhiều giấy phép vì gói gồm mã của nhiều tác giả. Không chỉ đọc dòng đầu rồi gán một giấy phép cho tất cả tệp.

Nếu tài liệu chỉ đến một giấy phép dùng chung, kiểm tra tiếp đường dẫn được nêu, ví dụ:

```bash
ls /usr/share/common-licenses
```

Không giả định có một field `License` chuẩn, đầy đủ cho mọi kết quả `apt show`. Tệp copyright và thông báo trong nguồn mới là các chứng cứ cần đọc tiếp.

### Bước 3: lập một bản ghi kiểm kê

Ghi lại kết quả vào bảng làm việc của bạn:

| Trường | Nội dung cần ghi |
| --- | --- |
| Thành phần | Tên gói thực tế, ví dụ `bash` |
| Phiên bản | Chuỗi do `dpkg-query` trả về |
| Nguồn cài | Kho APT hoặc kênh thực tế đã sử dụng, nếu đã xác minh được |
| Chứng cứ giấy phép | Đường dẫn copyright, văn bản được tham chiếu và thông báo liên quan |
| Thay đổi | Chưa sửa; đã sửa; hoặc chưa xác định |
| Cách sử dụng | Nội bộ, bàn giao bản sao, hoặc dịch vụ mạng |
| Việc cần làm | Chẳng hạn giữ thông báo và kiểm tra nguồn tương ứng trước khi phân phối |

Bảng này là một phần dữ liệu kiểm kê, không phải kết luận pháp lý tự động. Trong đợt bàn giao thật, cần kiểm kê cả phụ thuộc và các thành phần ngoài hệ quản lý gói.

### Khi kết quả không như mong đợi

| Hiện tượng | Cách xử lý |
| --- | --- |
| Không tìm thấy gói `bash` trong cơ sở dữ liệu | Xác nhận đang ở đúng máy Ubuntu và tên gói; không suy rằng mọi hệ dùng Linux đều có Bash |
| Đường dẫn copyright không tồn tại | Kiểm tra danh sách tệp của gói; xác minh máy có bị lược tài liệu hoặc cài đặt chưa đầy đủ |
| Tệp copyright dẫn sang một tệp khác | Theo đường dẫn đó và ghi nhận quan hệ tham chiếu |
| Chương trình cài từ Snap hoặc do nhà cung cấp chép vào | Tìm tài liệu giấy phép của chính bản đóng gói và nhà cung cấp; lệnh `dpkg-query` không bao quát được nó |
| Công cụ quét báo nhiều giấy phép | Đối chiếu phạm vi tệp và phụ thuộc; không chọn giấy phép thuận tiện nhất để bỏ qua các giấy phép còn lại |

APT, Snap và tệp nhị phân tải trực tiếp là các cách phân phối hoặc cài đặt. Chúng không phải tên giấy phép và không quyết định phần mềm có nguồn mở hay không.

## 6. Tự luyện và tự đối chiếu

### Đề bài

Xét ba tình huống độc lập sau; không cộng dồn chúng thành một sản phẩm:

1. Công ty chỉ chạy một tiện ích GPL đã sửa trong nội bộ, chưa bàn giao bản sao cho bên ngoài.
2. Nhóm phát hành đưa một thư viện MIT không sửa vào gói phần mềm bán cho khách hàng, nhưng đã xóa toàn bộ thông báo bản quyền.
3. Nhóm vận hành sửa một ứng dụng AGPLv3 và mở dịch vụ để khách hàng tương tác qua mạng, chưa có cách nhận nguồn tương ứng.

Với mỗi tình huống, nêu hành động nào quan trọng đối với giấy phép và thông tin hoặc công việc còn thiếu. Sau đó dùng bài thực hành để ghi nhận giấy phép của một gói thực tế trên máy Ubuntu của bạn.

### Gợi ý tự đối chiếu

1. Điểm quan trọng là sử dụng nội bộ và chưa phân phối ra ngoài. GPL thông thường không tự buộc công bố bản sửa ra công chúng chỉ vì đã sửa mã. Vẫn phải xác định đúng giấy phép và ranh giới tổ chức trước một lần bàn giao sau này.
2. MIT cho phép bán sản phẩm, nhưng phải giữ thông báo theo điều kiện giấy phép. Nhóm cần khôi phục các thông báo bắt buộc trong bản phân phối; “thư viện miễn phí” không phải lý do hợp lệ để xóa chúng.
3. Cần đọc mục 13 của AGPLv3 và cung cấp cơ hội nhận nguồn tương ứng cho người tương tác qua mạng. Việc chưa trao tệp thực thi cho khách hàng không đủ để bỏ qua điều kiện này.

Bản ghi thực hành đạt yêu cầu khi có tên gói, phiên bản lấy từ máy thật, vị trí chứng cứ giấy phép và mô tả cách sử dụng. Nếu chưa xác định được giấy phép, một bản ghi trung thực “chưa xác định” kèm bước xác minh tiếp theo tốt hơn một kết luận dựa trên phỏng đoán.

## 7. Đưa vào công việc quản trị thường ngày

Khi cài thêm gói, cập nhật bản LTS hoặc chuẩn bị ảnh hệ thống để bàn giao, giữ thông tin giấy phép cùng hồ sơ phiên bản. Một bản nâng cấp có thể thay thành phần và phụ thuộc; tên sản phẩm giữ nguyên không đảm bảo tập giấy phép giữ nguyên.

Trước khi phân phối, nhóm kỹ thuật cần biết chính xác sẽ giao những bản sao nào, có sửa mã hoặc kết hợp thành phần ra sao, và cần đưa kèm nguồn hoặc thông báo gì. Những trường hợp về phạm vi tác phẩm phái sinh, giấy phép không tương thích hoặc điều khoản tùy biến cần được người phụ trách giấy phép xem xét trên dữ kiện cụ thể.

Khả năng đọc nguồn tạo điều kiện học tập và kiểm tra, nhưng không tự bảo đảm phần mềm an toàn hay được hỗ trợ vô thời hạn. Người quản trị vẫn phải chọn nguồn cài đáng tin cậy, cập nhật bảo mật, kiểm thử thay đổi và quản lý vòng đời máy trạm, máy chủ. Giấy phép, hỗ trợ thương mại và bảo hành là những nội dung cần được đọc riêng trong các điều khoản tương ứng.