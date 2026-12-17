# Tra cứu phiên bản, nguồn gói và tệp do gói cung cấp trên Ubuntu với APT và Fedora với DNF

Khi một lệnh có sẵn trên máy, người quản trị thường cần trả lời ba câu hỏi: nó thuộc gói nào, gói đang ở phiên bản nào và có thể nhận cập nhật từ nguồn nào. Khi một lệnh chưa có, câu hỏi lại là kho đang bật có gói nào cung cấp nó hay không. Hai hướng tra cứu này dùng dữ liệu khác nhau.

Bài học thuộc chương Bản phân phối của module OPERATING_SYSTEM_LINUX. Ubuntu với APT là môi trường chính; Fedora với DNF giúp đối chiếu cách làm trong hệ RPM. Trọng tâm là truy vấn và giải thích kết quả, chưa thực hiện cài đặt hoặc nâng cấp phần mềm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dữ liệu gói đã cài với metadata của các kho đang cấu hình.
- Tra phiên bản đã cài, phiên bản có trong kho và nguồn cung cấp trên Ubuntu, Fedora.
- Tìm danh sách tệp của một gói và tìm ngược gói sở hữu một tệp.
- Tìm gói cung cấp một đường dẫn ngay cả khi gói chưa cài.
- Ghi nhận giới hạn của kết quả khi cache cũ, kho bị tắt hoặc đường dẫn đi qua liên kết.

## 1. Chọn câu hỏi trước khi chọn lệnh

Có hai nguồn dữ liệu chính:

```text
Cơ sở dữ liệu gói trên máy             Metadata từ kho
          │                                  │
          ├─ gói đã cài, trạng thái            ├─ phiên bản được công bố
          ├─ phiên bản đã cài                  ├─ nguồn cung cấp
          └─ tệp được gói ghi nhận             └─ tệp/capability có thể được cung cấp

Không bên nào tự mô tả đầy đủ phần mềm cài ngoài hệ quản lý gói.
```

Một kết quả “không tìm thấy trong kho” chưa chứng minh gói không có trên máy. Một kết quả “gói có trong kho” cũng chưa chứng minh nó đã cài.

Tên lệnh và tên gói không luôn giống nhau. Ví dụ, một gói có thể chứa nhiều lệnh; tên một lệnh cũng có thể được nhiều gói cung cấp theo cách khác nhau. Luôn bắt đầu bằng tên hoặc đường dẫn thực tế rồi xác định gói, thay vì đoán tên gói từ tên chương trình.

### Hai tầng công cụ

| Hệ | Tầng làm việc với kho và phụ thuộc | Tầng truy vấn cơ sở dữ liệu gói cục bộ |
| --- | --- | --- |
| Ubuntu | APT: `apt`, `apt-cache`; bổ sung `apt-file` cho chỉ mục tệp | `dpkg-query` và các lệnh liên quan của dpkg |
| Fedora | DNF, gồm các thế hệ DNF4 và DNF5 | `rpm` |

APT và DNF làm việc với kho; dpkg và RPM cung cấp truy vấn cục bộ chính xác hơn cho nhiều câu hỏi về gói đã cài. Đây là quan hệ bổ sung, không phải phải chọn duy nhất một tầng công cụ. [Tài liệu quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/), [tham chiếu truy vấn RPM](https://rpm.org/docs/4.20.x/man/rpm.8).

## 2. Chuẩn bị: nhận diện hệ và phiên bản công cụ

Trên máy đang dùng:

```bash
cat /etc/os-release
```

Trên Ubuntu:

```bash
apt --version
dpkg-query --version
```

Trên Fedora:

```bash
dnf --version
rpm --version
```

Không giả định tên `dnf` luôn chỉ cùng một thế hệ trên mọi máy. DNF5 có một số thay đổi cú pháp và định dạng kết quả so với DNF4. Nếu máy có `dnf5`, bạn có thể dùng tên đó để gọi rõ thế hệ. Các ví dụ DNF5 dưới đây dùng `dnf5`; nếu lệnh `dnf` của máy đã là DNF5 thì có thể dùng `dnf` tương ứng. [Các thay đổi giữa DNF và DNF5](https://dnf5.readthedocs.io/en/latest/changes_from_dnf4.7.html).

Khi một tùy chọn không được nhận diện, kiểm tra `--help` và man page của đúng công cụ trên máy. Không cài thêm một trình quản lý gói của hệ khác để làm bài tra cứu.

## 3. Ubuntu: phiên bản và nguồn gói với APT

### Phiên bản thực sự đã cài

Dùng gói `bash` để minh họa:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' bash
```

Đọc cả phiên bản và trạng thái. Trạng thái `install ok installed` xác nhận gói đang ở trạng thái đã cài bình thường. Không coi mọi mục có tên trong cơ sở dữ liệu đều là một gói đã cài hoàn chỉnh.

Định dạng `-W` cho phép chọn trường rõ ràng và phù hợp để ghi hồ sơ hơn việc sao chép một cột hiển thị bị cắt theo chiều rộng terminal. [Tham chiếu dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### Phiên bản được APT biết và ứng viên hiện tại

```bash
apt-cache policy bash
apt-cache madison bash
```

Trong `policy`, tìm:

| Nội dung | Cách đọc |
| --- | --- |
| `Installed` | Phiên bản đang cài mà APT nhận diện |
| `Candidate` | Ứng viên APT chọn theo dữ liệu kho và chính sách ưu tiên hiện có |
| Bảng phiên bản | Các phiên bản được biết, nguồn và mức ưu tiên |
| `/var/lib/dpkg/status` | Bản ghi cục bộ, không phải URL kho tải gói |

`madison` hữu ích khi muốn liệt kê gọn các phiên bản trong dữ liệu APT. Cả hai lệnh sử dụng cache, vì vậy có thể hoạt động khi ngoại tuyến nhưng thông tin không nhất thiết mới. [Tham chiếu apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Không nên diễn giải `Candidate` thành “phiên bản upstream mới nhất” hoặc “phiên bản đã được phê duyệt cho ứng dụng của tôi”. Nó là kết quả lựa chọn trong cấu hình APT hiện tại.

### Xem mô tả gói

```bash
apt show bash
```

Các trường như phiên bản, phụ thuộc, mô tả và dòng nguồn tải nếu được hiển thị giúp đọc ngữ cảnh. Khi cần xem các bản ghi sẵn có thay vì chỉ bản được chọn mặc định:

```bash
apt show --all-versions bash
```

`apt` được thiết kế cho sử dụng tương tác. Đối với tự động hóa, tránh phụ thuộc vào toàn bộ bố cục hiển thị của nó; ưu tiên giao diện hoặc trường định dạng phù hợp với mục đích. [Hướng dẫn apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

### Nguồn hiện có khác lịch sử cài đặt

Nếu cùng một phiên bản xuất hiện ở hai kho, bảng `policy` cho biết cả hai đang cung cấp bản đó. Điều này chưa chứng minh lần cài trước đã tải từ kho nào. Một gói cũng có thể được cài trực tiếp từ tệp `.deb`, sau đó kho thay đổi hoặc bị xóa.

Để điều tra lịch sử, cần đối chiếu thêm log giao dịch, hồ sơ triển khai và dữ liệu còn được giữ. Không gán một URL nguồn lịch sử chỉ vì nó đang xuất hiện bên cạnh cùng chuỗi phiên bản.

Trong bài này, “nguồn gói” chủ yếu là **kho cung cấp gói**. Nó khác với **gói mã nguồn** dùng để xây dựng gói nhị phân. Khi cần truy mã nguồn, phải tìm thông tin source package của đúng phiên bản; địa chỉ kho nhị phân chưa phải toàn bộ mã nguồn và quy trình xây dựng.

## 4. Ubuntu: đi từ gói đến tệp và từ tệp đến gói

### Liệt kê tệp của gói đã cài

```bash
dpkg-query -L bash
```

Danh sách gồm các đường dẫn được cơ sở dữ liệu gói ghi nhận. Nó không phải phép kiểm tra rằng tất cả tệp vẫn còn tồn tại hoặc chưa bị sửa. Tệp được script cài đặt hay ứng dụng tạo thêm cũng có thể không nằm trong danh sách này.

### Tìm gói sở hữu một đường dẫn

Ví dụ tra một đường dẫn được gói Bash ghi nhận trên nhiều bản Ubuntu:

```bash
dpkg-query -S /bin/bash
```

Nếu đường dẫn này không được tìm thấy, xem danh sách `dpkg-query -L bash` để chọn đúng đường dẫn mà máy của bạn ghi nhận rồi truy vấn lại. Kết quả truy vấn gói cục bộ phải được đọc theo cơ sở dữ liệu trên chính máy đó. Các tác vụ `-L` và `-S` không bao quát đầy đủ các tệp được script tạo thêm hoặc cơ chế alternatives. [dpkg-query(1), listfiles và search](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

Có thể xem nơi shell tìm thấy lệnh:

```bash
command -v bash
ls -ld /bin /usr/bin
```

Trên hệ có hợp nhất `/usr`, `/bin` có thể là liên kết tới `/usr/bin`. Vì vậy, một đường dẫn hoạt động để chạy lệnh có thể khác cách đường dẫn được ghi trong dữ liệu gói. Không kết luận rằng lệnh được cài thủ công chỉ từ một lần tra cứu chủ sở hữu không thành công.

Tương tự, một lệnh có thể là alias, hàm shell hoặc shell builtin. Khi cần kiểm tra cách Bash đang diễn giải tên lệnh:

```bash
type -a bash
```

Chỉ sau khi biết đó là một tệp thực thi và đã xác định đường dẫn phù hợp, hãy dùng truy vấn sở hữu tệp.

### Tìm tệp trong gói chưa cài bằng apt-file

`dpkg-query -S` tìm trong dữ liệu gói của máy, không tìm toàn bộ nội dung kho. Để tra các gói chưa cài, có thể dùng `apt-file` với chỉ mục Contents đã có:

```bash
apt-file search --regexp '/usr/bin/curl$'
apt-file list curl
```

Biểu thức kết thúc bằng `$` giúp tìm đúng tên cuối đường dẫn thay vì mọi tệp chứa một đoạn tên tương tự. Kết quả phụ thuộc nguồn, kiến trúc và chỉ mục đã tải. [Hướng dẫn apt-file(1)](https://manpages.debian.org/bookworm/apt-file/apt-file.1.en.html).

`apt-file` có thể chưa được cài hoặc chưa có chỉ mục. Khi đó, ghi rõ bước này chưa thực hiện được. Trong một môi trường thực hành cho phép cài công cụ, cần chuẩn bị gói `apt-file` và tải chỉ mục theo hướng dẫn của bản Ubuntu đang dùng; thao tác này có dùng mạng và ghi cache. Không coi lỗi thiếu công cụ hoặc thiếu Contents là bằng chứng rằng gói không tồn tại.

Nếu đã có một tệp `.deb` được phép kiểm tra, có thể đọc danh sách nội dung mà chưa cài nó:

```bash
dpkg-deb --contents ./package.deb
```

`package.deb` là tên minh họa; thay bằng tệp thực tế. Lệnh đọc archive này khác với `dpkg-query -L`, vốn đọc dữ liệu gói đã ghi trên máy. [Hướng dẫn dpkg-deb(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-deb.1.en.html).

## 5. Fedora: phiên bản và nguồn với DNF

### Đọc gói đã cài bằng RPM

```bash
rpm -q bash
```

Kết quả thường gồm tên, version, release và kiến trúc. Khi ghi nhận, giữ nguyên phần release của Fedora; nó có ý nghĩa để phân biệt các bản đóng gói cùng một phiên bản upstream.

Đây là truy vấn cơ sở dữ liệu RPM cục bộ, không yêu cầu đồng bộ metadata kho. Nếu gói không có, thông báo “not installed” chỉ nói về trạng thái cục bộ.

### Đọc riêng phần đã cài và phần sẵn có

Với DNF5:

```bash
dnf5 info --installed bash
dnf5 info --available bash
```

Với DNF4:

```bash
dnf info --installed bash
dnf info --available bash
```

Tách hai truy vấn giúp tránh nhầm bản đã cài với bản kho đang công bố. Bố cục và tên trường có thể khác giữa các thế hệ. [Lệnh info của DNF5](https://dnf5.readthedocs.io/en/latest/commands/info.8.html), [tham chiếu DNF4](https://dnf.readthedocs.io/en/latest/command_ref.html).

Các lệnh DNF truy kho có thể cần mạng và tự tải metadata nếu cache hết hạn. Chúng không cài gói trong ví dụ này, nhưng vẫn có thể ghi cache. Trên máy ngoại tuyến, có thể thử chế độ cache:

```bash
dnf5 --cacheonly info --available bash
```

Hoặc với DNF4:

```bash
dnf --cacheonly info --available bash
```

Nếu cache cần thiết chưa có hoặc không phù hợp với người đang chạy, truy vấn có thể thất bại. `--cacheonly` không biến dữ liệu cũ thành dữ liệu hiện thời. [Tùy chọn DNF5](https://dnf5.readthedocs.io/en/latest/dnf5.8.html), [cacheonly của DNF4](https://dnf.readthedocs.io/en/latest/command_ref.html).

### Xem kho đang bật

Với DNF5:

```bash
dnf5 repo list --enabled
```

Với DNF4:

```bash
dnf repolist --enabled
```

Ghi repository ID và đối chiếu với nguồn của gói. Danh sách này mô tả các kho được bật trong cấu hình hiện tại, không phải tất cả kho tồn tại trên Internet. [Lệnh repo của DNF5](https://dnf5.readthedocs.io/en/latest/commands/repo.8.html).

### Nguồn hiện tại và nguồn cài được ghi nhận

DNF5 có thể xuất một bản ghi gọn:

```bash
dnf5 repoquery --available --queryformat '%{name} %{evr}.%{arch} %{repoid}\n' bash
dnf5 repoquery --installed --queryformat '%{name} %{evr}.%{arch} %{from_repo}\n' bash
```

`repoid` mô tả kho của bản đang truy vấn; `from_repo` là thông tin nguồn cài được lưu cho gói đã cài. Trường nguồn cài có thể thiếu, không còn đối chiếu được hoặc phản ánh quá trình quản lý trước đó chưa đầy đủ. Không thay thế nó bằng trường `vendor`, vì tên nhà đóng gói không phải repository ID. [Các trường repoquery DNF5](https://dnf5.readthedocs.io/en/latest/commands/repoquery.8.html).

Với DNF4, có thể bắt đầu từ `dnf info --installed bash` và đọc trường nguồn nếu có. Không chép nguyên queryformat của DNF5 sang DNF4 mà chưa xem các trường được phiên bản đó hỗ trợ.

## 6. Fedora: tra tệp và gói cung cấp

### Gói đã cài cung cấp tệp nào?

```bash
rpm -ql bash
```

### Đường dẫn có trên máy thuộc gói nào?

```bash
rpm -qf /usr/bin/bash
```

Hai lệnh RPM này đọc dữ liệu cục bộ. Chúng không yêu cầu gói vẫn có trong kho đang bật. Việc một đường dẫn được gói ghi nhận cũng chưa chứng minh nội dung tệp hiện tại còn nguyên như lúc cài. [Tham chiếu chế độ query của RPM](https://rpm.org/docs/4.20.x/man/rpm.8).

### Kho có gói nào cung cấp một lệnh hoặc đường dẫn?

Với DNF5:

```bash
dnf5 provides /usr/bin/curl
```

Với DNF4:

```bash
dnf provides /usr/bin/curl
```

Nếu chưa biết đường dẫn đầy đủ, có thể tra mẫu có trích dẫn:

```bash
dnf5 provides '*/curl'
```

Dấu nháy giữ mẫu cho DNF xử lý, tránh shell tự mở rộng theo tệp trong thư mục hiện tại. Kết quả có thể gồm nhiều gói hoặc nhiều kiến trúc; đọc cả đường dẫn và repository tương ứng. [Lệnh provides của DNF5](https://dnf5.readthedocs.io/en/latest/commands/provides.8.html).

Để xem danh sách tệp từ metadata gói sẵn có trên DNF5:

```bash
dnf5 repoquery --available --files bash
```

Với DNF4 có lệnh tương ứng:

```bash
dnf repoquery --available --list bash
```

Một số môi trường DNF4 cần có thành phần cung cấp `repoquery`; khi lệnh không tồn tại, dùng các truy vấn RPM cho gói đã cài và kiểm tra trợ giúp trước khi bổ sung công cụ. Metadata tệp từ kho cũng có thể cần được tải thêm. Danh sách này thuộc phiên bản gói đang được truy vấn trong kho, không tự mô tả bản đã cài. [repoquery DNF5](https://dnf5.readthedocs.io/en/latest/commands/repoquery.8.html), [repoquery DNF4](https://dnf.readthedocs.io/en/latest/command_ref.html).

## 7. Bảng chọn nhanh theo mục đích

| Mục đích | Ubuntu | Fedora |
| --- | --- | --- |
| Phiên bản đã cài | `dpkg-query -W bash` | `rpm -q bash` |
| Thông tin và nguồn gói trong kho | `apt-cache policy bash` | `dnf5 info --available bash` hoặc DNF4 tương ứng |
| Danh sách tệp gói đã cài | `dpkg-query -L bash` | `rpm -ql bash` |
| Gói sở hữu tệp đã cài | `dpkg-query -S /bin/bash` | `rpm -qf /usr/bin/bash` |
| Gói chưa cài nào có tệp cần tìm | `apt-file search ...` với Contents sẵn có | `dnf5 provides ...` hoặc DNF4 tương ứng |
| Tệp trong phiên bản gói ở kho | `apt-file list bash` | `dnf5 repoquery --available --files bash` |

Đường dẫn trong bảng là ví dụ cần đối chiếu trên máy. Đặc biệt với Ubuntu hợp nhất `/usr`, xem lại tên đường dẫn mà cơ sở dữ liệu gói lưu trước khi diễn giải lỗi tìm chủ sở hữu.

## 8. Bài thực hành: lập hồ sơ một gói trên hai hệ

### Phần bắt buộc trên Ubuntu

Dùng máy Ubuntu có Bash và làm lần lượt:

1. Ghi phiên bản hệ điều hành và công cụ.
2. Truy vấn trạng thái, phiên bản đầy đủ của `bash`.
3. Đọc `apt-cache policy bash`, ghi ứng viên và các nguồn liên quan.
4. Liệt kê tệp bằng `dpkg-query -L bash` và chọn đường dẫn tệp thực thi Bash.
5. Tra ngược chủ sở hữu bằng chính đường dẫn vừa tìm được.
6. Nếu có `apt-file` và Contents, tra `/usr/bin/curl`; nếu thiếu, ghi rõ điều kiện chưa đáp ứng.

### Phần đối chiếu trên Fedora

Dùng máy Fedora hoặc máy ảo riêng, không chạy các lệnh Fedora trên Ubuntu:

1. Xác định đang dùng DNF4 hay DNF5.
2. Tra phiên bản Bash đã cài bằng RPM.
3. Đọc thông tin installed và available bằng DNF của máy.
4. Liệt kê tệp Bash và tra chủ sở hữu `/usr/bin/bash`.
5. Tìm gói cung cấp `/usr/bin/curl` từ kho đang bật.
6. Ghi repository ID và giới hạn dữ liệu nguồn cài nếu chưa xác định được.

Không cần cài hoặc gỡ Bash hay curl để hoàn thành các bước truy vấn. Nếu không có Fedora, hoàn thành phần Ubuntu và giữ bảng Fedora như hướng dẫn đối chiếu cho lần thực hành có môi trường phù hợp.

### Bảng kết quả

| Trường | Ubuntu | Fedora |
| --- | --- | --- |
| Hệ điều hành | Ghi từ máy | Ghi từ máy |
| Thế hệ công cụ | APT/dpkg | DNF4 hoặc DNF5, RPM |
| Gói và phiên bản đã cài | Giữ đầy đủ chuỗi | Giữ version, release, kiến trúc |
| Phiên bản trong kho | Theo cache hiện có | Theo metadata đã dùng |
| Nguồn cung cấp hiện tại | URL/suite/component khi xác định được | Repository ID |
| Đường dẫn được gói ghi nhận | Chọn từ danh sách gói | Chọn từ danh sách gói |
| Kết quả tra ngược | Tên gói sở hữu | Tên gói sở hữu |
| Giới hạn | Cache, nguồn hoặc công cụ còn thiếu | Cache, thế hệ hoặc nguồn cài chưa rõ |

Kết quả của hai máy không cần cùng phiên bản Bash. Mục tiêu là chứng minh được mỗi thông tin đến từ lớp dữ liệu nào.

## 9. Tự luyện: giải thích kết quả bất thường

### Đề bài

Xét các tình huống độc lập:

1. `dpkg-query` báo một gói đã cài, nhưng `apt-cache policy` chỉ thấy bản đó từ dữ liệu cục bộ, không có URL kho đang cung cấp.
2. `dpkg-query -S` không tìm thấy đường dẫn `/usr/bin/...`, trong khi `command -v` vẫn chạy được chương trình đó.
3. `dnf5 provides` cho kết quả gói cung cấp tệp, còn `rpm -q` báo gói chưa cài.
4. DNF chạy ngoại tuyến báo thiếu cache, một người kết luận Fedora không có gói đó.

### Gợi ý tự đối chiếu

1. Gói có thể được cài từ tệp, từ kho đã tắt hoặc phiên bản không còn trong metadata hiện tại. Cần kiểm tra cấu hình nguồn và hồ sơ cài đặt, chưa đủ để gán nguồn lịch sử.
2. Kiểm tra alias/hàm, liên kết tượng trưng, đường dẫn được dữ liệu gói ghi nhận và khả năng phần mềm cài ngoài dpkg. Không chọn một nguyên nhân duy nhất khi chưa có bằng chứng.
3. Hai lệnh trả lời hai câu hỏi khác nhau: kho có gói cung cấp tệp, nhưng máy chưa cài gói đó. Không có mâu thuẫn.
4. Lỗi cache chỉ giới hạn khả năng truy vấn ở thời điểm đó. Cần có metadata phù hợp hoặc truy nguồn khi có kết nối, không suy rộng thành kết luận về toàn bộ kho.

Khi báo cáo một vấn đề gói, giữ phiên bản đầy đủ, tên công cụ, thời điểm và nguồn dữ liệu đã dùng. Phân biệt rõ “đã cài”, “kho đang cung cấp” và “nguồn cài được xác minh” giúp chẩn đoán Ubuntu và Fedora chính xác hơn trước khi đưa ra thao tác thay đổi.