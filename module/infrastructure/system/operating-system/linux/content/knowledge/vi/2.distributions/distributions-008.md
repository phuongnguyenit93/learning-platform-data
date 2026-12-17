# Kiểm tra phiên bản hệ điều hành, kiến trúc CPU và thông tin bản phân phối

Trước khi cài một gói, chọn ảnh máy ảo hoặc làm theo hướng dẫn quản trị, hãy xác định hệ thống đang chạy là gì. “Linux 64 bit” chưa đủ để quyết định nên tải gói Ubuntu, gói cho ARM hay một tệp thực thi x86-64. Bản phân phối, phiên bản, nhân và kiến trúc gói là những lớp thông tin khác nhau cần được đọc cùng nhau.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán trên máy trạm và máy chủ. Bài này thuộc chương **Bản phân phối**, hướng dẫn thu thập một hồ sơ hệ thống đủ rõ trước các công việc như cài gói bằng APT hoặc Snap, quản lý nhân, sửa mạng với Netplan và nâng cấp LTS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định bản phân phối và phiên bản bằng `os-release`.
- Phân biệt phiên bản Ubuntu với phiên bản nhân đang chạy.
- Đọc thông tin CPU mà hệ thống đang nhìn thấy.
- Phân biệt tên kiến trúc do `uname` báo với tên kiến trúc gói của dpkg.
- Giải thích các kết quả trong máy ảo, container và phiên SSH.
- Chuẩn bị thông tin nền cho việc chọn gói hoặc báo lỗi mà không suy vượt quá bằng chứng.

## 2. Một máy có nhiều lớp nhận diện

| Lớp thông tin | Câu hỏi cần trả lời | Công cụ hoặc nguồn phù hợp |
|---|---|---|
| Bản phân phối | Đây là Ubuntu, Debian hay một bản khác? | `/etc/os-release` |
| Bản phát hành | Dòng hệ điều hành nào đang được sử dụng? | Các field phiên bản trong `os-release` |
| Nhân đang chạy | Kernel nào đang phục vụ môi trường này? | `uname -r` |
| Kiến trúc máy theo ngữ cảnh nhân | Tên kiến trúc mà hệ thống báo là gì? | `uname -m` |
| CPU được hệ điều hành thấy | Có những bộ xử lý, lõi, luồng và khả năng nào? | `lscpu` |
| Kiến trúc gói chính trên Ubuntu | dpkg được xây dựng cho kiến trúc nào? | `dpkg --print-architecture` |
| Các kiến trúc gói bổ sung | dpkg được cấu hình cho phép thêm kiến trúc nào? | `dpkg --print-foreign-architectures` |

Các công cụ này bổ sung cho nhau. Một giá trị không thay thế được tất cả các giá trị còn lại. Đặc biệt, việc CPU có khả năng chạy một tập lệnh không tự chứng minh hệ điều hành, thư viện và gói ứng dụng đã được chuẩn bị cho tập lệnh đó.

## 3. Xác định bản phân phối bằng os-release

### 3.1. Đọc dữ liệu nhận diện

Trên Ubuntu thông thường:

```bash
cat /etc/os-release
```

`os-release` là định dạng dữ liệu nhận diện hệ điều hành. Nếu `/etc/os-release` không có, ứng dụng có thể dùng `/usr/lib/os-release` làm nguồn dự phòng; không ghép hai tệp thành một bản dữ liệu. Tệp có thể là liên kết tượng trưng, điều đó không tự biểu thị lỗi. [Đặc tả os-release](https://www.freedesktop.org/software/systemd/man/latest/os-release.html).

Ví dụ rút gọn mang tính minh họa:

```text
NAME="Ubuntu"
ID=ubuntu
ID_LIKE=debian
PRETTY_NAME="Ubuntu 24.04.1 LTS"
VERSION_ID="24.04"
VERSION_CODENAME=noble
```

Đây là ví dụ để học cách đọc field, không phải yêu cầu mọi máy phải có đúng nội dung hoặc đủ các field trên.

- `PRETTY_NAME` phù hợp để con người đọc.
- `ID` là định danh bản phân phối dùng khi xử lý bằng chương trình.
- `VERSION_ID` nhận diện dòng phiên bản nếu được cung cấp.
- `VERSION_CODENAME` cung cấp tên mã nếu có.
- `ID_LIKE` mô tả quan hệ gần gũi với những hệ điều hành khác, không đổi danh tính của bản hiện tại.

Chẳng hạn, `ID=ubuntu` cùng `ID_LIKE=debian` vẫn mô tả một hệ thống Ubuntu. Không được từ đó suy rằng máy có thể dùng mọi kho gói hoặc hướng dẫn Debian mà không kiểm tra.

### 3.2. Phân biệt dòng phiên bản và point release

Một chuỗi hiển thị như `24.04.1 LTS` có thể chứa thông tin point release, trong khi `VERSION_ID` vẫn là `24.04`. Hai field phục vụ mục đích khác nhau nên không bắt buộc trùng hoàn toàn về cách trình bày.

Để quyết định một hướng dẫn có phù hợp hay không, trước hết xác định dòng phát hành. Để chẩn đoán sâu, cần thêm phiên bản gói, nhân và trạng thái cập nhật. Nhãn point release không phải ảnh chụp đầy đủ mọi gói đang có trong hệ thống.

Không tự sửa `os-release` nhằm làm một bộ cài chấp nhận máy. Đổi nhãn nhận diện không cài những thư viện còn thiếu và có thể khiến các công cụ tự động chọn sai nhánh xử lý.

### 3.3. Không phải hệ thống nào cũng cung cấp phiên bản cố định

Một bản phân phối dùng mô hình rolling release có thể không cung cấp `VERSION_ID`. Script cần xử lý trường hợp thiếu field, thay vì mặc định tệp hỏng. Khi chỉ cần đọc cho mục đích học tập, hiển thị nguyên tệp rồi giải thích từng thông tin thường rõ ràng hơn việc lập tức lọc bỏ mọi field chưa quen.

## 4. Xác định nhân đang chạy bằng uname

Các tùy chọn cơ bản:

```bash
uname -s
uname -r
uname -m
```

Theo tài liệu `uname`, `-s` hiển thị tên nhân, `-r` hiển thị bản phát hành nhân, còn `-m` hiển thị tên kiến trúc máy. Đây không phải ba cách khác nhau để hỏi phiên bản Ubuntu. [Trang hướng dẫn uname](https://man7.org/linux/man-pages/man1/uname.1.html).

Một bộ kết quả minh họa:

```text
Linux
6.8.0-xx-generic
x86_64
```

Dòng chứa `xx` được viết như ký hiệu minh họa, không phải phiên bản thực để tra hoặc cài. Điều cần rút ra là tên nhân, chuỗi bản phát hành nhân và kiến trúc nằm ở những trường khác nhau.

### 4.1. Vì sao không suy Ubuntu từ kernel?

Ubuntu có thể cung cấp nhiều nhánh nhân cho những nhu cầu khác nhau. Hệ thống cũng có thể được cài nhân bổ sung. Vì thế, chỉ thấy một chuỗi kernel không đủ để kết luận chính xác bản Ubuntu.

Ngược lại, chỉ biết Ubuntu thuộc một dòng LTS cũng chưa đủ để biết nhân đang chạy. Sau khi cài cập nhật nhân, máy có thể vẫn chạy nhân cũ cho đến khi khởi động lại vào nhân được chọn.

### 4.2. Khi nào dùng uname -a?

```bash
uname -a
```

Lệnh cung cấp một dòng tổng hợp hữu ích khi đọc thủ công, nhưng có thể chứa tên máy và các thông tin không cần cho mọi câu hỏi. Trong báo cáo hoặc script, các tùy chọn riêng thường giúp thông tin có ý nghĩa rõ hơn và tránh phải cắt một chuỗi tổng hợp theo vị trí.

Không lấy kết quả `uname --version` làm phiên bản kernel. Tùy chọn đó cho biết phiên bản chương trình `uname` đang thực thi, không phải bản phát hành nhân.

## 5. Đọc thông tin CPU bằng lscpu

```bash
lscpu
```

`lscpu` tổng hợp thông tin CPU từ các nguồn của hệ thống như sysfs và `/proc/cpuinfo`. Kết quả có thể gồm kiến trúc, CPU logic, lõi, socket và những khả năng của bộ xử lý. Trong máy ảo, thông tin chủ yếu phản ánh cấu hình mà hệ điều hành khách được cung cấp, có thể khác máy chủ vật lý. [Trang hướng dẫn lscpu](https://man7.org/linux/man-pages/man1/lscpu.1.html).

Các tên field và mức độ chi tiết phụ thuộc phiên bản công cụ, kiến trúc và môi trường. Khi muốn đối chiếu đầu ra với ví dụ tiếng Anh, có thể yêu cầu locale cho riêng lệnh:

```bash
LC_ALL=C lscpu
```

Cách đặt biến ở đầu dòng trên áp dụng cho lần gọi đó trong shell tương thích, không yêu cầu đổi ngôn ngữ cho toàn bộ phiên làm việc.

### 5.1. Phân biệt CPU logic, lõi và socket

Một lõi có thể cung cấp nhiều luồng phần cứng. Vì vậy, số CPU logic được hệ điều hành nhìn thấy có thể lớn hơn số lõi. Socket liên quan đến cách các gói bộ xử lý được tổ chức trong mô hình mà hệ thống báo.

Ví dụ giả định:

```text
Socket(s):               1
Core(s) per socket:      4
Thread(s) per core:      2
CPU(s):                  8
```

Với cấu hình minh họa đồng nhất và toàn bộ CPU liên quan đang được nhìn thấy, `1 × 4 × 2 = 8` CPU logic. Không dùng phép nhân này như một phép kiểm chứng chung cho mọi phần cứng có topology phức tạp hoặc môi trường ảo hóa.

Các con số trên cũng không nói được ứng dụng sẽ nhanh gấp bao nhiêu lần. Hiệu năng còn phụ thuộc loại tác vụ, xung nhịp, bộ nhớ, I/O, giới hạn tài nguyên và nhiều yếu tố khác.

### 5.2. Khả năng CPU không phải kiến trúc gói

Một CPU có thể hỗ trợ nhiều chế độ hoặc tính năng, nhưng một ứng dụng cần môi trường thực thi và các thư viện phù hợp. Chỉ đọc một dòng có chữ “64-bit” chưa phân biệt được x86-64 và ARM64: đây đều có thể là môi trường 64 bit nhưng có tập lệnh khác nhau.

Tương tự, hệ thống nhìn thấy tám CPU logic không bảo đảm tiến trình cụ thể được sử dụng toàn bộ tám CPU. Cấu hình máy ảo, cơ chế giới hạn tài nguyên và mức độ cô lập tiến trình có thể ảnh hưởng tài nguyên thực sự được cấp.

## 6. Kiến trúc gói trên Ubuntu: hỏi dpkg

### 6.1. Kiến trúc chính

```bash
dpkg --print-architecture
```

Lệnh đọc kiến trúc gói chính theo dpkg. Trên một môi trường Ubuntu x86-64 thông thường, kết quả có thể là `amd64`; trên môi trường ARM64 phù hợp, có thể là `arm64`. Đây là tên theo hệ sinh thái gói, nên không bắt buộc trùng ký tự với `uname -m`. [Trang hướng dẫn dpkg](https://man7.org/linux/man-pages/man1/dpkg.1.html).

| Tên thường thấy từ uname -m | Tên kiến trúc gói thường gặp trong Ubuntu | Cách hiểu |
|---|---|---|
| `x86_64` | `amd64` | Họ kiến trúc x86-64 trong môi trường tương ứng |
| `aarch64` | `arm64` | Họ kiến trúc ARM 64 bit trong môi trường tương ứng |

Đây là các đối chiếu phổ biến để nhận diện thuật ngữ, không phải quy tắc lấy đầu ra `uname` rồi thay chuỗi một cách mù quáng. Khi quyết định gói cho hệ thống Ubuntu, hãy dùng kết quả dpkg và tài liệu của gói thay vì chỉ suy từ tên CPU.

Tên `amd64` không giới hạn gói cho CPU mang nhãn hiệu AMD. Một máy dùng CPU Intel tương thích x86-64 có thể sử dụng môi trường Ubuntu `amd64`. Tên kiến trúc gói cũng không đủ để suy tất cả khả năng phần cứng mà một chương trình tối ưu hóa có thể yêu cầu.

### 6.2. Kiến trúc bổ sung

```bash
dpkg --print-foreign-architectures
```

Kết quả là danh sách các kiến trúc bổ sung mà dpkg được cấu hình cho phép. Nếu không có đầu ra, điều đó có thể đơn giản là chưa cấu hình kiến trúc bổ sung.

Giả sử kiến trúc chính là `amd64` và danh sách bổ sung có `i386`. Cần hiểu đây là cấu hình của hệ thống quản lý gói. Nó không chứng minh mọi chương trình 32 bit đều đã có đủ thư viện để chạy, và cũng không chứng minh tất cả gói `i386` cần thiết đã được cài.

Bài thực hành chỉ đọc cấu hình. Không thêm kiến trúc bổ sung hoặc ép cài gói để thử sửa một lỗi chưa xác định.

### 6.3. Kiến trúc all không đồng nghĩa không có phụ thuộc

Trong hệ sinh thái gói Debian, một gói có thể mang kiến trúc `all` khi nội dung gói không gắn với một kiến trúc CPU cụ thể theo cách đóng gói đó. Điều này không bảo đảm gói chạy độc lập: nó vẫn có thể cần trình thông dịch, thư viện hoặc những gói phụ thuộc khác.

Vì vậy, chọn đúng kiến trúc là điều kiện cần, chưa phải điều kiện đủ để cài và sử dụng một phần mềm. Còn phải kiểm tra bản phân phối, phiên bản, nguồn gói và các yêu cầu của ứng dụng.

## 7. Công cụ bổ trợ và giới hạn của chúng

### 7.1. lsb_release

Nếu công cụ được cài:

```bash
lsb_release -a
```

Nó có thể cung cấp thông tin bản phân phối theo một cách trình bày quen thuộc. Nếu shell báo không tìm thấy lệnh, không có nghĩa hệ thống không phải Ubuntu. Một ảnh tối giản có thể không có tiện ích này; hãy quay về `os-release` trước khi quyết định cần cài thêm gì.

### 7.2. hostnamectl

Trên môi trường phù hợp:

```bash
hostnamectl status
```

`hostnamectl` có thể trình bày tên máy và thông tin liên quan của hệ thống. Mục đích chính của công cụ gắn với việc truy vấn hoặc thay đổi hostname; lệnh `status` ở đây chỉ đọc. [Trang hướng dẫn hostnamectl](https://man7.org/linux/man-pages/man1/hostnamectl.1.html).

Trong container hoặc môi trường không cung cấp các dịch vụ systemd tương ứng, công cụ có thể không hoạt động như trên máy Ubuntu đầy đủ. Không cần dùng quyền quản trị chỉ để cố làm cho một công cụ tổng hợp chạy khi các nguồn thông tin khác đã trả lời được câu hỏi.

Kết quả có thể có hostname và những định danh máy. Trước khi gửi công khai, chỉ trích các field cần thiết cho vấn đề đang hỏi thay vì dán toàn bộ đầu ra theo thói quen.

### 7.3. Kiểm tra một tệp thực thi khi cần

Nếu có công cụ `file`, có thể khảo sát một tệp hệ thống đã biết:

```bash
file -L /bin/sh
```

Tùy chọn `-L` theo liên kết tượng trưng để mô tả tệp đích. Kết quả giúp nhận diện kiểu của tệp thực thi được quan sát, nhưng không đại diện cho mọi chương trình trên máy. Trong một hệ thống có nhiều kiến trúc, những tệp khác nhau có thể có đặc tính khác nhau.

Đây là một phép kiểm tra bổ trợ khi chẩn đoán tệp cụ thể. Không thay thế kiến trúc gói chính bằng kiến trúc của một tệp được chọn ngẫu nhiên.

## 8. Đọc kết quả đúng trong môi trường đặc biệt

### Máy ảo

Bản phân phối và nhân trong máy ảo thường thuộc hệ điều hành khách. `lscpu` phản ánh CPU và topology được cung cấp cho khách, không phải một bản kiểm kê đầy đủ phần cứng vật lý bên dưới. Khi chọn gói cho máy ảo, bạn quan tâm môi trường khách nơi gói sẽ chạy.

### Container Linux

Một container Linux thông thường dùng chung nhân của hệ thống chủ, trong khi tệp `os-release` bên trong mô tả môi trường hệ điều hành của container. Vì thế, tên Ubuntu trong container và chuỗi nhân không giống một máy Ubuntu độc lập không phải mâu thuẫn.

Khi báo lỗi, cần nói rõ đã chạy lệnh ở trong container hay trên host. Phiên bản thư viện và công cụ trong container có thể khác bên ngoài dù chúng dùng chung nhân.

### Phiên SSH

Sau khi kết nối vào máy từ xa, lệnh thường chạy trên máy từ xa trong phiên đó. Kiến trúc laptop đang hiển thị cửa sổ terminal không quyết định gói cần tải cho máy chủ. Trước khi thao tác, xác nhận bạn đang ở đúng phiên và đúng máy mục tiêu.

### Chroot hoặc môi trường giả lập

Các môi trường này có thể làm khác đi quan hệ thông thường giữa hệ thống tệp, nhân và kiến trúc chương trình. Nếu các giá trị không khớp như dự kiến, hãy xác định ranh giới môi trường trước khi kết luận dữ liệu sai hoặc cố thay cấu hình.

## 9. Quy trình kiểm tra trước khi chọn gói

1. **Xác nhận máy hoặc môi trường mục tiêu.** Máy cá nhân, máy SSH, máy ảo hay container?
2. **Đọc bản phân phối và dòng phát hành.** Dùng `os-release`.
3. **Đọc kiến trúc gói chính trên Ubuntu.** Dùng dpkg.
4. **Đọc nhân và CPU nếu yêu cầu phần mềm liên quan.** Dùng `uname` và `lscpu`.
5. **Đối chiếu tài liệu phân phối phần mềm.** Kiểm tra bản Ubuntu, kiến trúc, phụ thuộc và nguồn gói.
6. **Chọn cách cài đặt được hỗ trợ.** Ưu tiên quy trình quản lý gói phù hợp thay vì ép cài tệp chỉ vì tên có vẻ đúng.

Ví dụ, một trang tải cung cấp bản `amd64` và `arm64`. Nếu máy Ubuntu đích báo kiến trúc gói `arm64`, gói `amd64` không phải lựa chọn gốc cho môi trường đó. Những cơ chế giả lập là một chủ đề riêng và không nên được giả định là đã có sẵn.

Nếu một gói đúng kiến trúc nhưng yêu cầu dòng Ubuntu khác, cần tiếp tục tìm phiên bản phù hợp hoặc phương án được nhà cung cấp hỗ trợ. Không giải quyết khác biệt bản phát hành bằng cách bỏ qua kiểm tra kiến trúc hay kiểm tra phụ thuộc.

## 10. Thực hành lập hồ sơ hệ thống

Thực hiện trên Ubuntu thực hành bằng tài khoản người dùng thông thường. Nhóm lệnh chính đều chỉ đọc và không cần `sudo`:

```bash
cat /etc/os-release
uname -s
uname -r
uname -m
dpkg --print-architecture
dpkg --print-foreign-architectures
lscpu
```

Nếu một lệnh không có hoặc trả lỗi, ghi nguyên thông báo cần thiết và tiếp tục những bước độc lập. Đừng cài thêm phần mềm hoặc đổi cấu hình chỉ để khiến hồ sơ trông giống một ví dụ.

Điền bảng bằng kết quả thực tế:

| Trường | Kết quả và nhận xét |
|---|---|
| Môi trường đang quan sát | Máy vật lý / máy ảo / container / chưa xác minh |
| Bản phân phối | ... |
| Dòng phát hành | ... |
| Tên mã, nếu có | ... |
| Nhân đang chạy | ... |
| Tên kiến trúc từ uname | ... |
| Kiến trúc gói chính từ dpkg | ... |
| Kiến trúc bổ sung, nếu có | ... |
| CPU logic và thông tin topology cần thiết | ... |
| Ngày kiểm tra | ... |

Với một báo lỗi, bảng này giúp người hỗ trợ chọn đúng tài liệu. Với một kế hoạch nâng cấp LTS, nó là điểm xuất phát; bạn vẫn cần thêm phiên bản ứng dụng, dung lượng lưu trữ, cấu hình và các điều kiện vận hành.

## 11. Tình huống tự kiểm tra

### Đề bài

Xét ba tình huống độc lập:

**A. Máy trạm x86-64:** `uname -m` báo `x86_64`; `dpkg --print-architecture` báo `amd64`. Người dùng lo hai giá trị khác nhau nghĩa là cài sai hệ điều hành.

**B. Máy chủ từ xa ARM64:** laptop của người quản trị dùng x86-64. Sau khi SSH vào máy chủ Ubuntu, `uname -m` báo `aarch64` và dpkg báo `arm64`. Trang tải phần mềm có hai gói cho hai kiến trúc tương ứng.

**C. Container:** `/etc/os-release` bên trong container nhận diện Ubuntu. Chuỗi `uname -r` không giống nhân của một máy Ubuntu độc lập mà học viên đã cài trước đó. `systemctl` cũng không sử dụng được theo cách học viên mong đợi.

Với từng tình huống, hãy giải thích dữ kiện, nêu điều có thể kết luận và một điều chưa thể kết luận.

### Tự đối chiếu

**A:** Hai công cụ dùng cách đặt tên khác nhau; `x86_64` và `amd64` là đối chiếu thường gặp trong môi trường tương ứng. Chưa có bằng chứng máy đã cài sai. Các giá trị này vẫn chưa xác nhận ứng dụng cụ thể có đầy đủ phụ thuộc hoặc đạt hiệu năng mong muốn.

**B:** Cần đánh giá gói cho môi trường máy chủ `arm64`, không chọn theo laptop. Vẫn phải xác nhận gói hỗ trợ đúng dòng Ubuntu và đáp ứng những yêu cầu khác của phần mềm.

**C:** Trong container Linux thông thường, nhận diện bản phân phối trong hệ thống tệp và nhân dùng chung với host mô tả hai lớp khác nhau. Một container có thể không khởi động với systemd và không cung cấp môi trường cho `systemctl`. Các dữ kiện chưa đủ để kết luận host dùng bản phân phối nào hoặc nhân đang lỗi.

## 12. Những lỗi suy luận cần tránh

- Lấy `uname -r` làm phiên bản Ubuntu hoặc lấy `uname --version` làm phiên bản nhân.
- Suy kiến trúc gói từ nhãn hiệu Intel hay AMD thay vì đọc môi trường thực tế.
- Coi “64 bit” là một kiến trúc duy nhất.
- Coi `ID_LIKE=debian` là giấy phép trộn kho Debian vào Ubuntu.
- Coi một lệnh nhận diện không có sẵn là bằng chứng hệ điều hành chưa được cài đúng.
- Lấy thông tin trong máy ảo hoặc container để suy toàn bộ phần cứng và cấu hình host.
- Cho rằng chọn đúng kiến trúc đã giải quyết mọi vấn đề tương thích.

Hồ sơ hệ thống hữu ích nhất khi mỗi giá trị đi kèm câu hỏi mà nó trả lời. Giữ riêng bản phân phối, phiên bản, nhân và kiến trúc gói sẽ giúp bạn chọn đúng hướng dẫn và chẩn đoán có cơ sở ở những bài quản trị tiếp theo.