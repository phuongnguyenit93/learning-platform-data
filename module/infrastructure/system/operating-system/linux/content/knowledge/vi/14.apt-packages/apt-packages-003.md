# Tìm kiếm gói, xem phiên bản và kiểm tra phụ thuộc

Trước khi cài một công cụ, bạn cần biết đúng gói nào cung cấp chức năng, phiên bản nào APT đang chọn và những gói khác có thể bị tác động. Một kết quả tìm kiếm chưa phải xác nhận gói đã được cài; một phiên bản hiện trong danh sách cũng chưa chắc là phiên bản sẽ được chọn.

Bài học dùng Ubuntu và các công cụ APT, dpkg. Các lệnh tìm kiếm và truy vấn chủ yếu chỉ đọc. Phần mô phỏng giữ lựa chọn `--simulate` để không cài hoặc gỡ gói. Những phiên bản và gói bắt đầu bằng `lab-` trong bài tập là dữ liệu giả định, không phải gói để cài trên máy thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tìm gói theo chức năng hoặc tên mà không nhầm regex với tìm literal.
- Phân biệt tên package, tên chương trình và tệp được cài.
- Đọc metadata của đúng phiên bản và kiến trúc.
- Phân biệt installed, candidate và các phiên bản APT đang biết.
- So sánh phiên bản theo quy tắc Debian thay vì thứ tự chuỗi.
- Đọc quan hệ Depends, Pre-Depends, Recommends, Suggests và lựa chọn thay thế.
- Nhận ra virtual package và các provider.
- Dùng reverse dependency để tìm manh mối, không coi đó là kế hoạch gỡ gói.
- Mô phỏng giao dịch để xem tác động trên trạng thái máy hiện tại.

## 1. Có ba nguồn thông tin khác nhau

| Nguồn | Trả lời câu hỏi nào? | Công cụ ví dụ |
|---|---|---|
| Chỉ mục và metadata APT đang có | Kho đã cấu hình cho APT biết những gói/phiên bản nào? | `apt search`, `apt-cache show`, `apt-cache policy` |
| Cơ sở dữ liệu dpkg cục bộ | Gói nào được ghi nhận trên máy và ở trạng thái nào? | `dpkg-query` |
| Chương trình thật được shell chọn | Khi gõ lệnh, binary/wrapper nào đang chạy? | `type -a`, lệnh xem phiên bản của ứng dụng |

Một công cụ có thể được cài qua APT nhưng shell đang chọn một bản khác trong virtual environment hoặc `/usr/local/bin`. Một gói có thể xuất hiện trong APT dù chưa được cài. Một gói đã cài có thể không còn phiên bản tải xuống trong những kho hiện đang cấu hình.

Vì vậy, đừng dùng một câu “trên máy có phiên bản X” để trộn cả ba nghĩa.

### APT không tìm trên toàn Internet cho mỗi truy vấn

Các truy vấn dùng dữ liệu chỉ mục được tải từ những nguồn đã cấu hình. Chúng không tự tìm mọi PPA, trang nhà dự án hoặc bản phát hành mới nhất trên Internet.

Kết quả phụ thuộc vào:

- Bản phát hành Ubuntu và các kho/component được cấu hình.
- Kiến trúc mà APT đã có dữ liệu.
- Thời điểm cập nhật chỉ mục.
- Chính sách chọn phiên bản.
- Tình trạng truy cập metadata tại máy.

Không tìm thấy trong cache chưa chứng minh phần mềm không tồn tại ở bất kỳ nơi nào.

### Có thể đọc khi offline, nhưng dữ liệu có thể cũ

Nếu đã có chỉ mục, một số truy vấn hoạt động không cần kết nối mạng. Đổi lại, chúng phản ánh metadata đã có tại máy, không tự chứng minh tình trạng kho hiện tại.

Khi thực sự cần làm mới chỉ mục trên môi trường được phép quản trị:

```bash
sudo apt update
```

Lệnh update tải thông tin package; nó không đồng nghĩa cài các bản nâng cấp. Tuy nhiên, đây là thao tác ghi vào dữ liệu chỉ mục, khác các bước truy vấn chỉ đọc.

Phải đọc các lỗi và cảnh báo. Nếu một nguồn tải thất bại và dùng lại dữ liệu cũ, không gọi toàn bộ cache là đã được làm mới hoàn chỉnh.

Không cần chạy update trong mỗi lần lặp tìm tên khi mục đích chỉ là học cách đọc dữ liệu hiện có.

## 2. Chọn công cụ theo câu hỏi

| Câu hỏi | Lệnh khởi đầu |
|---|---|
| Tìm gói theo chức năng | `apt search` hoặc `apt-cache search` |
| Thu hẹp theo tên | `apt-cache search --names-only` |
| Xem mô tả và các trường metadata | `apt show` hoặc `apt-cache show` |
| Installed và candidate là gì? | `apt-cache policy` |
| APT thấy những phiên bản nào? | `apt list --all-versions`, `apt-cache madison` |
| Gói cục bộ đã cài ở trạng thái nào? | `dpkg-query` |
| Gói phụ thuộc gì? | `apt-cache depends` |
| Gói nào khai báo phụ thuộc ngược? | `apt-cache rdepends` |
| Nếu yêu cầu cài, APT sẽ làm gì? | `apt-get --simulate install` |

`apt` phù hợp thao tác tương tác. Khi viết tự động hóa, ưu tiên giao diện chuyên biệt của apt-cache, apt-get và định dạng truy vấn dpkg có chủ đích; đừng phân tích các dòng trang trí của apt như một API ổn định.

Tài liệu mô tả vai trò giao diện tương tác và công cụ chuyên biệt trong [apt(8)](https://manpages.debian.org/trixie/apt/apt.8.en.html).

## 3. Tìm theo chức năng trước khi biết tên gói

Ví dụ chỉ đọc:

```bash
apt search 'json'
```

Kết quả có thể gồm ứng dụng dòng lệnh, thư viện, binding, tài liệu và gói phát triển. Từ khóa xuất hiện trong mô tả chưa chứng minh mọi gói đều là công cụ bạn có thể gọi trực tiếp.

Một cách thu hẹp bằng nhiều mẫu:

```bash
apt-cache search 'json' 'command'
```

Với apt-cache search, các mẫu riêng được kết hợp theo điều kiện cùng thỏa. Chúng được tìm trong dữ liệu tên/mô tả theo quy tắc công cụ; không phải một lệnh tìm chuỗi liên tục “json command” ở đúng một vị trí.

Nếu mô tả dùng từ khác, kết quả có thể không có gói mong muốn. Tìm theo một vài từ chức năng, đọc mô tả rồi kiểm tra metadata.

### Chọn loại gói phù hợp

| Loại thường gặp | Cần hỏi |
|---|---|
| Công cụ dòng lệnh | Có binary và giao diện người dùng cần không? |
| Thư viện runtime | Nó được ứng dụng liên kết hoặc nạp, không nhất thiết có lệnh riêng |
| Gói phát triển, thường có hậu tố -dev | Có header hoặc dữ liệu phục vụ biên dịch không? |
| Gói tài liệu | Có cần tài liệu cục bộ hay chỉ đang tìm chương trình? |
| Plugin/binding | Phụ thuộc nền tảng hay runtime nào? |
| Metapackage | Nó chủ yếu kéo một tập package khác vào không? |
| Transitional package | Nó giúp chuyển từ tên/cách đóng gói cũ sang mới không? |

Hậu tố là manh mối, không thay việc đọc Description và quan hệ package.

Không chọn một gói -dev chỉ vì tên giống thư viện bạn cần dùng ở runtime. Ngược lại, runtime library không tự cung cấp toàn bộ header để biên dịch.

### Binary package khác source package

APT install thông thường nhắm tới binary package đã được xây dựng. Source package là nguồn đóng gói có thể tạo ra nhiều binary package.

Một trường Source trong metadata không nhất thiết trùng Package. Tìm source hoặc build dependencies là câu hỏi khác với phụ thuộc runtime của binary đang định cài.

Bài tập trung binary package và kế hoạch cài đặt; không yêu cầu tải source hay chạy build.

## 4. Tìm theo tên và hiểu regex

Nếu đã có manh mối tên:

```bash
apt-cache search --names-only 'curl'
```

Lựa chọn names-only bỏ việc tìm mô tả dài, nhưng phạm vi tên có thể gồm cả tên được provide theo giao diện. Sau khi có kết quả, kiểm tra trường Package của đối tượng cụ thể.

Muốn hạn chế khớp một tên theo regex:

```bash
apt-cache search --names-only '^curl$'
```

Dấu `^` neo đầu và `$` neo cuối. Chúng không phải một phần tên package.

### Regex không giống chuỗi literal

Ví dụ mẫu giả định:

```text
libdemo.
```

Dấu chấm trong regex có ý nghĩa khớp một ký tự, không tự là dấu chấm văn bản.

Một số ký tự như `.`, `*`, `[` hoặc `]` có thể làm kết quả rộng hơn người mới dự kiến. Đặt mẫu trong dấu nháy còn giúp shell không mở rộng wildcard theo những tệp trong thư mục hiện tại trước khi apt-cache nhận nó.

### Tìm kiếm rộng không nên được chép nguyên sang install

Một mẫu dùng để khám phá có thể khớp nhiều package. Sau khi tìm, chọn tên package chính xác và xem metadata riêng.

Quy trình cần giữ:

```text
Từ khóa / mẫu tìm
        |
Nhiều kết quả có thể liên quan
        |
Đọc mô tả và chọn tên package cụ thể
        |
Xem phiên bản, kiến trúc, phụ thuộc
        |
Mô phỏng yêu cầu cài cụ thể
```

Không giả định lệnh install hiểu mẫu giống search trong mọi phiên bản và mọi trường hợp. Việc thay search thành install không phải một cách xem thêm thông tin.

Quy tắc regex và các truy vấn cache được mô tả trong [apt-cache(8)](https://manpages.debian.org/trixie/apt/apt-cache.8.en.html).

## 5. Tên package, tên lệnh và tên tệp có thể khác

Bạn có thể muốn một lệnh nhưng không biết package nào cung cấp nó. Package cũng có thể cung cấp nhiều chương trình.

### Với một tệp đã có trong cơ sở dữ liệu package

Ví dụ chỉ đọc:

```bash
dpkg-query -S /usr/bin/curl
```

Nó hỏi package nào được cơ sở dữ liệu dpkg ghi nhận sở hữu đường dẫn đó. Không có kết quả có thể do tệp không được package quản lý, đường dẫn khác, diversion hoặc cơ chế liên kết cần được hiểu thêm.

Nó không quét mọi package chưa cài trong kho để tìm file.

Để xem shell đang chọn gì:

```bash
type -a curl
```

Nếu shell chọn một wrapper hay binary khác, việc query /usr/bin/curl chưa giải thích toàn bộ lệnh bạn thật sự chạy.

### Với package đã được ghi nhận ở máy

```bash
dpkg-query -L curl
```

Danh sách cho biết các đường dẫn thuộc package theo dữ liệu dpkg, không phải mọi tệp runtime mà chương trình từng tạo.

Nếu package chưa được cài hoặc không có bản ghi tương ứng, không kỳ vọng lệnh này in nội dung mọi phiên bản trong kho.

### Với tệp chưa có trên máy

Công cụ apt-file có thể tìm nội dung package từ chỉ mục phù hợp nếu nó được cài và có dữ liệu. Đó là một loại tìm kiếm khác với tên/mô tả của apt search.

Bài không yêu cầu cài apt-file hoặc thay đổi kho chỉ để hoàn tất phần tìm gói. Điều quan trọng là chọn đúng loại truy vấn: **tên/chức năng**, **metadata package**, hay **nội dung tệp**.

## 6. Xem metadata của package

Với tên đã chọn:

```bash
apt show curl
```

Hoặc:

```bash
apt-cache show curl
```

Hai công cụ có thể khác cách trình bày và mặc định số record. Đừng gộp mọi record liên tiếp thành thuộc tính của một phiên bản duy nhất.

Muốn xem nhiều phiên bản theo giao diện apt:

```bash
apt show --all-versions curl
```

Đọc từng record có Package, Version và Architecture tương ứng.

### Những trường cần đọc

| Trường | Câu hỏi được hỗ trợ |
|---|---|
| Package | Đúng binary package đã chọn chưa? |
| Version | Đang đọc metadata của phiên bản nào? |
| Architecture | Cho kiến trúc nào, hoặc all? |
| Description | Mục đích và chức năng đóng gói là gì? |
| Depends/Pre-Depends | Điều kiện package bắt buộc hoặc có thứ tự mạnh hơn |
| Recommends/Suggests | Thành phần liên quan ở mức khác |
| Provides | Nó có thể đáp ứng tên virtual nào? |
| Conflicts/Breaks/Replaces | Những quan hệ chuyển đổi hoặc không tương thích nào được khai báo? |
| Installed-Size | Ước lượng kích thước phần package sau cài theo trường metadata |
| Download-Size/Size | Kích thước tải hoặc trường lưu trữ theo cách công cụ hiển thị |
| Source/Homepage | Manh mối nguồn đóng gói và dự án, không tự là cùng một khái niệm |

Giữ nguyên đơn vị công cụ in. Metadata thô và giao diện apt có thể biểu diễn kích thước theo cách khác nhau.

Kích thước của một package chưa là dung lượng tăng của cả giao dịch. Còn dependency mới, gói được nâng cấp/thay thế, tệp cache và dữ liệu runtime do ứng dụng tạo.

### Đọc đúng phiên bản cụ thể

Khi APT đã biết phiên bản cần xem, có thể chọn rõ:

```bash
apt-cache show 'lab-worker=2.4-1'
```

Tên và phiên bản trong lệnh là mẫu giả định. Trên máy thực hành, thay bằng một cặp Package=Version thật từ dữ liệu đang có.

Điều này hữu ích nếu Installed và Candidate có metadata phụ thuộc khác nhau. Đừng đọc Depends của bản mới rồi nói đó là quan hệ chính xác của bản cũ đang cài.

### Metadata chưa chứng minh installability

Một record có thể tồn tại nhưng thiếu phiên bản dependency phù hợp trong tập nguồn hiện tại. Vì vậy:

```text
Có metadata
    khác với
Có candidate phù hợp
    khác với
Giải được giao dịch trên máy này
```

Phần mô phỏng phía sau sẽ nối metadata với trạng thái máy hiện tại.

## 7. Installed, Candidate và các phiên bản đang biết

Lệnh quan trọng khi có câu hỏi phiên bản:

```bash
apt-cache policy curl
```

Ba phần cần phân biệt:

| Phần | Ý nghĩa |
|---|---|
| Installed | Phiên bản được ghi nhận đang cài theo góc nhìn package |
| Candidate | Phiên bản APT đang chọn theo policy cho yêu cầu thông thường |
| Version table | Các phiên bản và nguồn/priority mà dữ liệu hiện tại biết |

Một ví dụ giả định:

```text
lab-client:
  Installed: 2.0-1
  Candidate: 2.0-2
  Version table:
     2.0-2 500
        500 https://packages.example/ubuntu lab-updates/main amd64 Packages
 *** 2.0-1 100
        100 /var/lib/dpkg/status
```

Domain, suite và package ở ví dụ là dữ liệu học tập.

Cách đọc:

- Máy có bản ghi installed 2.0-1.
- Candidate hiện là 2.0-2.
- Metadata còn có một phiên bản từ nguồn đang được báo.
- Bản đã cài được đánh dấu riêng trong bảng.

Điều này chưa cho biết một lệnh nâng cấp toàn máy sẽ thay đổi chính xác những gì hoặc ứng dụng có khỏe không.

### Installed là none

Nếu công cụ báo Installed: (none), không có phiên bản đang cài được biểu diễn ở đó.

Nó không tự nói package không tồn tại trong kho: Candidate và bảng version vẫn có thể có.

### Candidate là none

Nếu Candidate: (none), cần xác định vì sao không có phiên bản được chọn:

- Nguồn hiện tại không cung cấp bản phù hợp.
- Kiến trúc hoặc tên không đúng.
- Chính sách ưu tiên loại các phiên bản ra.
- Dữ liệu cache thiếu/cũ.
- Đây là tên virtual cần chọn provider thay vì package cụ thể.

Không kết luận ngay “cần thêm một PPA”. Trước hết hiểu nguồn và policy của máy.

### Candidate không đồng nghĩa số phiên bản cao nhất trên Internet

APT chọn từ metadata và policy tại máy. Priority, target release và những quy tắc chọn phiên bản có thể khiến một bản có số thấp hơn được ưu tiên hơn một bản số cao ở nguồn khác.

Giữ/hạn chế nâng cấp và phased updates cũng có thể ảnh hưởng kế hoạch thực tế. Khi thấy không nâng cấp như dự kiến, xem policy, trạng thái hold và mô phỏng thay vì ép một số phiên bản chỉ vì nó nhìn mới nhất.

Truy vấn hold chỉ đọc:

```bash
apt-mark showhold
```

Có candidate mới không tự chứng minh mọi loại giao dịch sẽ nâng gói lên bản đó bất kể hold, dependency và các yêu cầu khác.

## 8. Liệt kê phiên bản và kiến trúc

Để xem các phiên bản package theo dữ liệu APT:

```bash
apt list --all-versions curl
apt-cache madison curl
```

Không cần hai lệnh trong mọi lần chẩn đoán. Chúng là những cách trình bày bổ sung:

- List thuận tiện khi đọc tương tác.
- Madison có dạng bảng phiên bản/nguồn.
- Policy giúp giải thích lựa chọn candidate và priority.

Danh sách này không tự là kho lưu trữ mọi phiên bản lịch sử từng phát hành. Một bản đã rời khỏi nguồn hiện tại có thể không xuất hiện.

### Đọc kiến trúc rõ ràng

Kiến trúc native của dpkg:

```bash
dpkg --print-architecture
```

Những kiến trúc foreign đã được đăng ký:

```bash
dpkg --print-foreign-architectures
```

Những lệnh này không thêm kiến trúc mới.

Trong môi trường multiarch, có thể cần truy vấn theo tên đủ:

```bash
apt-cache policy 'lab-library:amd64'
```

Đó là cú pháp minh họa. Thay bằng package/architecture thật mà máy đã có dữ liệu.

Một package Architecture: all chứa dữ liệu không gắn một kiến trúc binary cụ thể theo cách đóng gói, nhưng nó vẫn có thể phụ thuộc những package kiến trúc cụ thể. Đừng suy “all” là tự chạy trên mọi hệ điều hành hay mọi bản Ubuntu.

### Không đổi kiến trúc chỉ để có kết quả tìm kiếm

Nếu không thấy phiên bản mong muốn, trước hết xác nhận phần mềm có được đóng gói cho kiến trúc đang dùng và nguồn đang hỏi không.

Thêm foreign architecture là thay đổi cấu hình có hệ quả. Nó không phải bước đọc thông tin và không cần cho bài thực hành này.

## 9. Xác nhận trạng thái package cục bộ bằng dpkg-query

Một truy vấn có định dạng rõ:

```bash
dpkg-query -W \
  -f='${binary:Package}\t${Version}\t${Architecture}\t${Status}\n' \
  curl
```

Dấu nháy đơn giữ những token `${...}` cho dpkg-query phân tích, không để Bash thay chúng.

Đọc cả Status. Có bản ghi hoặc có một số version không luôn đồng nghĩa package đang ở trạng thái installed hoàn chỉnh.

Ví dụ có thể gặp:

```text
install ok installed
deinstall ok config-files
```

Trạng thái config-files thường cho biết package đã được gỡ nhưng còn phần cấu hình được dpkg theo dõi. Không gọi đó là binary package đang cài và sẵn dùng.

Nếu không có bản ghi phù hợp, dpkg-query có thể trả lỗi/không tìm thấy. Ghi nhận đúng trạng thái đó thay vì cài package chỉ để mọi lệnh có đầu ra.

### Phiên bản package khác dòng --version của ứng dụng

Một package có thể có revision phân phối, patch và số version đầy đủ khác dòng version mà binary in.

Ví dụ giả định:

```text
Package version: 1:2.4.0-3ubuntu1
Application prints: 2.4.0
```

Hai chuỗi có thể phù hợp: phần epoch và revision thuộc version package, không nhất thiết được chương trình đưa vào banner.

Nếu shell chọn binary ngoài package đang hỏi, sự khác biệt còn có thể đến từ hai lần cài khác nhau. Kết hợp type -a và truy vấn ownership khi cần.

Tài liệu [dpkg-query(1)](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html) mô tả trạng thái, format và truy vấn tệp.

## 10. So sánh phiên bản theo quy tắc Debian

Cấu trúc tổng quát:

```text
[epoch:]upstream_version[-debian_revision]
```

Một số điều dễ đọc sai:

- Epoch có thể làm một upstream number nhỏ hơn vẫn là package version cao hơn.
- Revision có thể thay đổi trong khi upstream version giữ nguyên.
- Dấu tilde được dùng để đặt một phiên bản trước bản tương ứng không có tilde.
- Thành phần số không được so đơn thuần theo thứ tự ký tự.

Không dùng so chuỗi hoặc sort văn bản thường để tự quyết bản nào mới hơn.

### Dùng dpkg --compare-versions

Ví dụ thuần so sánh, không cài gói:

```bash
if dpkg --compare-versions '1.10-1' gt '1.9-1'; then
    printf '1.10-1 dung sau 1.9-1 theo thu tu version\n'
fi
```

Thử quan hệ bản thử trước bản chính:

```bash
if dpkg --compare-versions '2.0~rc1-1' lt '2.0-1'; then
    printf 'Ban rc dung truoc ban 2.0 chinh thuc trong phep so nay\n'
fi
```

Ví dụ epoch:

```bash
if dpkg --compare-versions '1:1.0-1' gt '2.0-1'; then
    printf 'Epoch lam thay doi thu tu so sanh\n'
fi
```

Các toán tử thường dùng là lt, le, eq, ne, ge và gt. Mã 0 nghĩa quan hệ được thỏa, mã 1 nghĩa không thỏa; lỗi nhập liệu cần được phân biệt theo giao diện.

Những phép so trên xác nhận thứ tự version, không xác nhận bản nào phù hợp policy hoặc dependency của hệ thống.

Cách so sánh được mô tả trong [dpkg(1) — compare-versions](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).

### Số upstream thấp hơn không tự chứng minh thiếu bản vá

Một bản phân phối có thể đưa các sửa lỗi vào revision package mà không đổi upstream major/minor như dự án gốc.

Đánh giá một lỗi bảo mật hoặc tính năng cụ thể cần dữ liệu changelog/advisory và version package tương ứng. Không kết luận từ riêng banner upstream.

Trong phạm vi bài này, mục tiêu là giữ đúng toàn bộ version khi ghi nhận, không tự chứng nhận package an toàn chỉ từ thứ tự số.

## 11. Đọc Depends như một biểu thức điều kiện

Metadata giả định:

```text
Depends: lab-core (>= 2.0), lab-json | lab-yaml
```

Diễn giải:

```text
lab-core có version thỏa >= 2.0
                 AND
một phương án thỏa trong lab-json OR lab-yaml
```

Dấu phẩy nối những nhóm cần cùng thỏa. Dấu pipe biểu diễn lựa chọn thay thế trong một nhóm.

Không đọc thành “chọn một trong cả ba package”, cũng không mặc định phải cài cả lab-json và lab-yaml.

### Quan hệ phiên bản

| Ký hiệu metadata | Ý nghĩa |
|---|---|
| `<<` | Thấp hơn nghiêm ngặt |
| `<=` | Thấp hơn hoặc bằng |
| `=` | Bằng đúng version |
| `>=` | Cao hơn hoặc bằng |
| `>>` | Cao hơn nghiêm ngặt |

Các quan hệ dùng thứ tự phiên bản Debian. Ví dụ một chuỗi upstream giống nhau nhưng revision khác có thể không đáp ứng dependency bằng đúng.

### Các loại quan hệ khác nhau

| Trường | Cách hiểu để đánh giá |
|---|---|
| Depends | Yêu cầu package cho chức năng/cấu hình theo quan hệ khai báo |
| Pre-Depends | Yêu cầu mạnh hơn về thời điểm thỏa trong quá trình cài, không chỉ một thứ tự tùy chọn |
| Recommends | Liên quan mạnh nhưng không cùng mức tuyệt đối với Depends |
| Suggests | Thành phần bổ sung có thể hữu ích |
| Enhances | Quan hệ tăng cường theo chiều được khai báo |
| Conflicts | Quan hệ không tương thích có ảnh hưởng đến việc cùng có trạng thái package |
| Breaks | Những version/package được khai báo là không tương thích ở mức tương ứng |
| Replaces | Quy tắc liên quan thay thế các phần đóng gói như file, không tự là “cài cái này thay mọi thứ kia” |
| Provides | Khả năng đáp ứng một tên virtual hoặc capability package |

APT thường xem Recommends cho việc cài theo mặc định thông dụng, nhưng cấu hình và tùy chọn có thể đổi kế hoạch. Suggests không nên bị đọc thành dependency bắt buộc.

Không tắt Recommends theo thói quen chỉ để danh sách ngắn. Trước hết xem thành phần đó có tạo chức năng mà bạn mong đợi không.

Các trường quan hệ được định nghĩa trong [Debian Policy — relationships between packages](https://www.debian.org/doc/debian-policy/ch-relationships.html).

## 12. Dùng apt-cache depends

Ví dụ:

```bash
apt-cache depends curl
```

Công cụ trình bày dependency và những package có thể đáp ứng. Đọc nhãn quan hệ và cấu trúc lựa chọn, không chỉ đếm số dòng.

Muốn tập trung các quan hệ bắt buộc:

```bash
apt-cache --important depends curl
```

Lựa chọn important ở truy vấn này giới hạn loại quan hệ được hiển thị theo giao diện. Nó không thay đổi cách cài của một lệnh install riêng sau đó.

### Cố định đúng version khi cần

Với metadata thực sự có ở máy:

```bash
apt-cache depends 'lab-worker=2.4-1'
```

Đây vẫn là mẫu giả định. Nếu đang đánh giá bản nâng cấp, dùng đúng version đích hoặc ít nhất đối chiếu candidate trước khi diễn giải.

Khi cần nhìn chuỗi:

```bash
apt-cache depends --recurse curl
```

Đầu ra đệ quy có thể rất lớn và gồm nhiều quan hệ/phương án. Nó không phải danh sách tuyến tính “tất cả sẽ được cài” và không phải thứ tự thực thi.

### Metadata khác lựa chọn solver

Một dependency có hai phương án có thể đã được một package đang cài đáp ứng. Một bản mới còn có thể xung đột với package khác.

Apt-cache depends giúp hiểu đồ thị khai báo. Solver của giao dịch mới xem trạng thái hệ thống và yêu cầu để chọn phương án cụ thể.

Đừng lấy mọi dòng trong depends rồi tạo một lệnh install thủ công chứa toàn bộ chúng. Bạn có thể cài thừa cả những phương án thay thế hoặc những thành phần không cần.

## 13. Virtual package và provider

Virtual package là một tên khả năng mà một hoặc nhiều package cụ thể có thể khai báo Provides.

Ví dụ học tập:

```text
lab-mailer-a Provides: lab-mail-transport
lab-mailer-b Provides: lab-mail-transport

lab-reporter Depends: lab-mail-transport
```

Ứng dụng không nhất thiết yêu cầu một binary package có tên đúng lab-mail-transport. Một provider phù hợp có thể đáp ứng.

### Tìm provider

Với tên đã xác minh trong cache:

```bash
apt-cache showpkg 'lab-mail-transport'
```

Phần Reverse Provides có thể giúp tìm các package cung cấp tên đó. Sau đó đọc metadata và policy của provider cụ thể.

Đừng cài tất cả provider chỉ vì chúng cùng xuất hiện. Chúng có thể là những lựa chọn thay thế và có quan hệ không tương thích.

### Cùng capability package không nghĩa mọi chức năng giống nhau

Hai provider có thể đáp ứng một dependency package nhưng khác cấu hình, giao diện, khả năng và policy triển khai.

Nếu ứng dụng cần một backend cụ thể, đọc yêu cầu ứng dụng và giao diện provider. Provides không phải một bảo đảm mọi lệnh/config của provider A đều áp được cho B.

Versioned Provides cũng có quy tắc riêng. Một Provides không có version không tự đáp ứng mọi dependency có ràng buộc version.

## 14. Reverse dependencies: ai khai báo cần package này?

Ví dụ:

```bash
apt-cache rdepends curl
```

Câu hỏi ở đây là chiều ngược của depends.

```text
A Depends B

depends A  -> xem B và những dependency của A
rdepends B -> tìm A và những quan hệ ngược được dữ liệu trình bày
```

Muốn thu hẹp về các package đang cài trong dữ liệu công cụ:

```bash
apt-cache rdepends --installed curl
```

Lệnh có thể hữu ích khi đánh giá ảnh hưởng, nhưng không tự là kế hoạch gỡ thực tế.

### Vì sao rdepends không đủ quyết định removal?

- Quan hệ có thể có alternative.
- Version hoặc architecture có thể khác.
- Một provider khác có thể đáp ứng.
- Những mức quan hệ khác nhau có ý nghĩa khác nhau.
- Metadata không thể hiện mọi script cục bộ hoặc ứng dụng tự cài ngoài package manager.
- Solver phải xét toàn bộ yêu cầu giao dịch, không chỉ một danh sách cạnh ngược.

Nếu câu hỏi là “gỡ gói này thì máy sẽ đổi những gì?”, phải xem một kế hoạch mô phỏng phù hợp. Reverse dependency là manh mối để đặt câu hỏi và kiểm tra, không phải danh sách được phép gỡ.

## 15. Dùng mô phỏng để xem tác động lên máy hiện tại

Với một package cụ thể đã chọn:

```bash
apt-get --simulate install curl
```

Trong bài, giữ nguyên --simulate. Lệnh không yêu cầu cài thật để hoàn thành mục tiêu tìm hiểu.

Solver dùng metadata, policy, trạng thái package và yêu cầu hiện tại để đưa ra kế hoạch. Nó có thể quyết định:

- Package đã ở version phù hợp, không cần làm thêm.
- Cài thêm dependency.
- Nâng package đã cài.
- Chọn một alternative.
- Thay/gỡ một package đang có nếu các quan hệ yêu cầu.
- Không tìm được kế hoạch thỏa những ràng buộc.

### Đọc đầu ra theo loại thay đổi

| Phần đầu ra | Câu hỏi cần trả lời |
|---|---|
| Package mới | Có đúng công cụ và những thành phần mong đợi không? |
| Package được nâng | Có đụng đến ứng dụng khác đang dùng không? |
| Package bị gỡ | Vì sao phải gỡ và ảnh hưởng chức năng nào? |
| Giữ nguyên hoặc không nâng | Do đã thỏa, hold, policy hay dependency khác? |
| Lỗi giải dependency | Thiếu version nào, phương án nào không thỏa? |
| Kích thước giao dịch | Có đủ tài nguyên và đúng phạm vi không? |

Những dòng mô phỏng có thể dùng nhãn:

| Nhãn | Ý nghĩa cần hiểu |
|---|---|
| Inst | Một thao tác cài/unpack hoặc thay version được mô phỏng |
| Conf | Thao tác configure được mô phỏng, không phải nhãn “conflict” |
| Remv | Một thao tác removal được mô phỏng |

Định dạng có thể khác theo version. Đọc cả phần tóm tắt và thông báo, không chỉ những dòng Inst.

### Chỉ định version đích trong mô phỏng

Khi package/version thật đã có trong metadata:

```bash
apt-get --simulate install 'lab-worker=2.4-1'
```

Tên ở đây vẫn là mẫu. Việc chỉ định version có thể dẫn tới downgrade hoặc lựa chọn khác với policy thông thường; phải xem toàn bộ kế hoạch.

Chỉ định version của package chính không tự cố định mọi dependency của một môi trường triển khai. Những dependency còn được solver chọn theo các ràng buộc và nguồn dữ liệu tại thời điểm đó.

### So sánh policy Recommends khi có lý do

Nếu muốn hiểu phần nào do Recommends tạo ra, có thể so hai mô phỏng:

```bash
apt-get --simulate install curl
apt-get --simulate --no-install-recommends install curl
```

Phép so không thay đổi cấu hình cài đặt thực tế của máy. Nó giúp bạn thấy khác biệt giữa hai yêu cầu.

Không chọn kế hoạch ngắn hơn chỉ vì ít package hơn. Xem chức năng bị thiếu nếu bỏ những thành phần khuyến nghị.

### Mô phỏng removal khi câu hỏi là ảnh hưởng gỡ

Chỉ để xem kế hoạch, không thực hiện:

```bash
apt-get --simulate remove curl
```

Đọc các gói bị gỡ theo solver. Không chép kết quả rdepends thành lệnh remove và không bỏ lựa chọn mô phỏng để “kiểm tra lần cuối”.

Một kế hoạch không đề xuất gỡ ứng dụng khác cũng chưa biết mọi script cục bộ dùng lệnh curl. Quan hệ ở ngoài package metadata còn cần kiểm kê riêng.

### Giới hạn của mô phỏng

Mô phỏng không:

- Chạy maintainer scripts để chứng minh chúng sẽ hoàn tất.
- Kiểm tra ứng dụng sau khi cài.
- Bảo đảm mọi tệp package còn tải được tại một thời điểm tương lai.
- Giữ khóa toàn bộ hệ thống cho đến lúc bạn cài thật.
- Tự bao quát cấu hình APT mà tài khoản đang dùng không đọc được.

Trong lúc mô phỏng, một tác nhân khác có thể đổi package state hoặc metadata. Kế hoạch có thể thay đổi ở lần sau.

Nếu công cụ cảnh báo người dùng thường không đọc được một phần cấu hình, ghi nhận giới hạn. Khi nhiệm vụ yêu cầu kết quả khớp giao dịch quản trị, phải dùng cùng phạm vi cấu hình và danh tính phù hợp, vẫn giữ chế độ mô phỏng.

Cơ chế no-action và nhãn thao tác được mô tả trong [apt-get(8) — simulate](https://manpages.debian.org/trixie/apt/apt-get.8.en.html).

## 16. Khi không tìm thấy gói hoặc version

Đừng sửa nguồn hoặc ép dependency ngay. Phân loại thông báo trước:

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Unable to locate package | Tên đúng chưa, cache có dữ liệu và source phù hợp không? |
| Package không có candidate | Có provider, policy hoặc architecture nào cần xem không? |
| Version không tìm thấy | Version đó có thật trong chỉ mục hiện tại không? Có chép thiếu epoch/revision không? |
| Dependency yêu cầu version không đáp ứng | Policy và metadata của chính dependency ra sao? |
| Cần gỡ thành phần ngoài dự kiến | Alternative, conflict và nguồn package có tương thích không? |
| Gói đã cài không thấy nguồn tải | Có thể version chỉ còn được ghi trong dpkg status |
| Truy vấn app version khác package version | Shell đang chọn binary nào và banner có bỏ revision không? |

### Đọc dependency đang thiếu như một yêu cầu cụ thể

Ví dụ giả định:

```text
lab-worker depends on lab-core (>= 3.0)
but candidate lab-core is 2.8-1
```

Bước tiếp theo là:

```bash
apt-cache policy lab-core
apt-cache show 'lab-worker=4.0-1'
```

Chỉ chạy với tên/version thật phù hợp tình huống của máy. Mục tiêu là hiểu nguồn và ràng buộc của hai bên.

Không cài một bản thư viện ngẫu nhiên từ bản Ubuntu khác chỉ để đạt số version. Tập package giữa các release có những quan hệ và ABI cần phù hợp.

### Priority khác tính tương thích

Một bản có priority cao có thể được policy chọn nhưng vẫn có dependency không giải được. Priority không sửa ABI, maintainer script hoặc nguồn package không tương thích.

Ngược lại, một version mới trong cache không tự được chọn nếu policy ưu tiên một nguồn khác.

Cơ chế chọn version và tác động preferences được mô tả trong [apt_preferences(5)](https://manpages.debian.org/trixie/apt/apt_preferences.5.en.html).

### Không coi dòng “held broken packages” là chẩn đoán đủ

Một thông báo tổng quát có thể xuất hiện trong nhiều trường hợp. Cần xem version, hold thật, package state, nguồn và những dòng dependency trước đó.

Không reset hold hoặc chạy lệnh sửa package toàn máy chỉ vì câu cuối có chữ broken. Những thao tác đó phải dựa trên nguyên nhân đã xác định.

## 17. Thực hành chỉ đọc trên Ubuntu

Bài này không cài/gỡ gói. Có thể chọn package `apt` vì đó là công cụ đang tìm hiểu, hoặc một package cụ thể mà môi trường của bạn đã có dữ liệu.

### Bước A: ghi nhận môi trường

```bash
apt --version
dpkg --print-architecture
dpkg --print-foreign-architectures
```

Bạn không cần sửa architecture hoặc nguồn. Ghi nhận liệu dữ liệu APT đang có có thể cũ hoặc việc update gần nhất có lỗi không, nếu thông tin đó đã biết.

### Bước B: khám phá rồi chọn tên

```bash
apt-cache search --names-only '^apt$'
apt-cache search 'package management'
```

Hai truy vấn có mục đích khác nhau:

- Mẫu tên có neo giúp tìm theo tên/capability tương ứng.
- Mẫu chức năng có thể trả nhiều công cụ liên quan.

Đọc record Package để chọn đúng binary package, không lấy mọi kết quả thành danh sách cài.

Đặt biến phục vụ các bước sau:

```bash
pkg='apt'
```

Chỉ gán một tên package cụ thể, không gán một dòng đầu ra tìm kiếm có mô tả hoặc một regex rộng.

### Bước C: đọc metadata và candidate

```bash
apt show "$pkg"
apt-cache policy "$pkg"
apt list --all-versions "$pkg"
```

Ghi:

- Package, Version và Architecture của record đang đọc.
- Installed.
- Candidate.
- Những source/priority đáng chú ý.
- Liệu có nhiều version không.

Không cần có candidate mới hơn installed để bài có giá trị. Một package đã ở candidate hiện tại vẫn là một kết quả đúng.

### Bước D: đối chiếu dpkg

```bash
dpkg-query -W \
  -f='${binary:Package}\t${Version}\t${Architecture}\t${Status}\n' \
  "$pkg"
```

Đối chiếu version và trạng thái với policy. Nếu khác kỳ vọng, đọc đúng architecture và bản ghi; không cài lại để ép chúng khớp mà chưa biết nguyên nhân.

### Bước E: đọc dependency và reverse dependency

```bash
apt-cache depends "$pkg"
apt-cache --important depends "$pkg"
apt-cache rdepends --installed "$pkg"
```

Chọn một dependency trong kết quả và trả lời:

1. Nó là Depends, Pre-Depends hay quan hệ khác?
2. Có alternative không?
3. Có ràng buộc version không?
4. Nó đã được package hiện có đáp ứng chưa?
5. Package chính đang được hỏi theo version nào?

Nếu cần ràng buộc chính xác, đọc record của đúng version thay vì suy mọi định dạng depends đều in hết chi tiết version theo cách bạn mong muốn.

### Bước F: mô phỏng yêu cầu cài

```bash
apt-get --simulate install "$pkg"
```

Đọc toàn bộ tóm tắt. Nếu không cần thay đổi package nào, ghi nhận “yêu cầu hiện tại đã được thỏa” theo đầu ra; không chọn một package lớn hơn chỉ để tạo danh sách dài.

Nếu có đề xuất nâng/gỡ, phân tích phạm vi đó. Không bỏ --simulate để thực hiện.

Kết thúc biến thực hành khi xong:

```bash
unset pkg
```

Bài không tạo dữ liệu ứng dụng cần dọn. Không chạy clean/autoremove như một phần cleanup của bài truy vấn.

### Phiếu kết quả

| Mục | Dữ kiện người học tự điền |
|---|---|
| Package và architecture | Tên cụ thể đang hỏi |
| Nguồn metadata | Phạm vi nguồn/độ mới đã biết |
| Trạng thái dpkg | Installed hoàn chỉnh hay trạng thái khác |
| Installed/Candidate | Hai giá trị riêng |
| Version khác đáng chú ý | Priority và nguồn liên quan |
| Dependency | Một quan hệ được giải thích đầy đủ |
| Alternative/provider | Có hay không, cách xác minh |
| Reverse dependency | Manh mối, chưa phải kế hoạch removal |
| Mô phỏng | Gói mới, nâng, gỡ hoặc không thay đổi |
| Kết luận | Điều đã biết và điều chưa được kiểm chứng |

## 18. Tình huống tự giải

Các dữ liệu dưới đây hoàn toàn giả định và độc lập. Mọi package lab-* chỉ dùng để học.

### A. Version cao hơn nhưng không phải candidate

Dữ kiện:

```text
lab-client installed: 1.4-1, priority 100

Những version available:
    1.4-2, priority 990
    1.5-1, priority 500

Không có hold, phased update hoặc ràng buộc đặc biệt khác.
Giả định các dependency của version được chọn đều giải được.
```

**Đề bài**

1. Version nào có số cao nhất theo dữ liệu?
2. Theo những priority đã cho, candidate thông thường là version nào?
3. Candidate có phải 1.5-1 chỉ vì số cao hơn không?
4. Lệnh nào giúp nhìn nguồn và priority thật trên một máy?
5. Có cần sửa pin chỉ để luôn chọn số lớn nhất không?

**Tự đối chiếu**

1. 1.5-1.
2. 1.4-2 theo giả định priority và không có điều kiện khác của bài.
3. Không. Priority được xét theo policy, không chỉ số version.
4. Apt-cache policy đối với package cụ thể.
5. Không chỉ vì mục đích đó. Pin là quyết định chính sách; cần xem release, compatibility và mục tiêu triển khai.

### B. Dấu phẩy và lựa chọn thay thế

Metadata:

```text
lab-report Depends:
    lab-core (>= 2.0), lab-json | lab-yaml

Máy đang có:
    lab-core 2.1-1, trạng thái installed
    lab-yaml 1.0-1, trạng thái installed
    lab-json chưa cài

Giả định lab-core 2.1-1 đáp ứng quan hệ version,
lab-yaml đáp ứng alternative, không có điều kiện khác.
```

**Đề bài**

1. Có bắt buộc cài thêm lab-json để thỏa biểu thức không?
2. Lab-core có thể bị bỏ vì đã chọn lab-yaml không?
3. Nếu lab-core chỉ có 1.9-1, alternative có sửa được phần version đó không?
4. Vì sao depends đệ quy không nên được chép thành một lệnh install tất cả?

**Tự đối chiếu**

1. Không theo dữ kiện. Alternative đã được lab-yaml đáp ứng.
2. Không. Dấu phẩy yêu cầu cùng thỏa nhóm lab-core.
3. Không. Cần một version lab-core đáp ứng hoặc một kế hoạch phù hợp khác; lựa chọn JSON/YAML là nhóm riêng.
4. Đồ thị có thể chứa nhiều phương án và quan hệ không cùng mức bắt buộc; solver cần chọn theo trạng thái thực tế.

### C. Giao dịch có removal ngoài dự kiến

Giả định metadata phiên bản đích có quan hệ không tương thích với lab-old-agent. Kế hoạch mô phỏng rút gọn:

```text
Package mới:
    lab-worker

Nâng cấp:
    lab-core 2.0-1 -> 2.1-1

Gỡ:
    lab-old-agent

Chỉ mô phỏng, chưa có thay đổi thật.
```

Lab-old-agent đang cung cấp một chức năng mà người dùng máy còn cần.

**Đề bài**

1. Chỉ có một package được yêu cầu có nghĩa giao dịch chỉ thay một package không?
2. Có thể chấp nhận kế hoạch chỉ vì solver tìm được nghiệm không?
3. Cần kiểm tra quan hệ và phương án nào?
4. Rdepends có đủ để giải thích mọi script đang dùng lab-old-agent không?
5. Có cần cài thật để chứng minh removal sẽ có trong kế hoạch không?

**Tự đối chiếu**

1. Không. Solver còn xử lý dependency, version và quan hệ không tương thích.
2. Không. Nghiệm package có thể không đáp ứng yêu cầu chức năng của người dùng.
3. Đọc metadata/version của các bên, lý do conflict/breaks, nguồn package và khả năng dùng version/giải pháp khác phù hợp.
4. Không. Script cục bộ hoặc ứng dụng ngoài package metadata cần được kiểm kê.
5. Không. Mô phỏng đã cung cấp dữ kiện về kế hoạch tại thời điểm đó; cài thật tạo tác động khác.

### D. Gói còn record nhưng không còn cài binary

Dữ kiện:

```text
dpkg-query:
    lab-tool    3.0-1    amd64    deinstall ok config-files

APT metadata:
    Có lab-tool 3.0-2 với candidate phù hợp.
```

**Đề bài**

1. Có thể nói lab-tool 3.0-1 đang được cài hoàn chỉnh không?
2. Có metadata 3.0-2 có nghĩa bản đó đã được cài chưa?
3. Cần tách hai câu hỏi nào?
4. Nếu shell vẫn tìm được một lệnh cùng tên, cần xem thêm gì?

**Tự đối chiếu**

1. Không. Record biểu diễn phần cấu hình còn lại theo trạng thái đã cho.
2. Không.
3. Trạng thái package cục bộ và phiên bản có thể được chọn từ APT.
4. Type -a, đường dẫn thực tế và ownership hoặc nguồn cài của binary/wrapper đó.

### E. Version và epoch

Cho ba phép so:

```text
1.10-1 so với 1.9-1
2.0~rc1-1 so với 2.0-1
1:1.0-1 so với 2.0-1
```

**Đề bài**

1. Bên nào cao hơn ở mỗi cặp theo quy tắc Debian?
2. Vì sao không dùng so chuỗi thông thường?
3. Thứ tự version có tự chọn candidate cho một nguồn ưu tiên khác nhau không?

**Tự đối chiếu**

1. Lần lượt: 1.10-1 cao hơn; 2.0~rc1-1 thấp hơn 2.0-1; 1:1.0-1 cao hơn 2.0-1.
2. Cần xử lý thành phần số, tilde và epoch theo quy tắc package.
3. Không. Policy và các ràng buộc còn tham gia lựa chọn. Dùng dpkg để so thứ tự, policy/mô phỏng để đánh giá lựa chọn.

### F. Cache có dữ liệu nhưng nguồn vừa lỗi

Dữ kiện:

- Máy có chỉ mục đã tải từ tuần trước.
- Lần update mới không tải được một nguồn.
- Apt-cache vẫn tìm thấy package và policy in candidate.
- Chưa thử tải hoặc cài package.

**Đề bài**

1. Search còn có kết quả có tự chứng minh update mới đã thành công đầy đủ không?
2. Candidate có tự chứng minh file .deb hiện vẫn tải được không?
3. Cần ghi nhận giới hạn nào trước khi chuẩn bị thay đổi thật?
4. Có nên bỏ xác thực nguồn hoặc đổi sang kho ngẫu nhiên để có kết quả nhanh không?

**Tự đối chiếu**

1. Không. Cache có thể vẫn chứa dữ liệu cũ.
2. Không.
3. Độ mới của chỉ mục, nguồn tải lỗi, trạng thái truy cập và khả năng giải/tải trong cùng môi trường sẽ áp dụng.
4. Không. Đó không phải cách xác minh dữ liệu đang có; cần giải quyết đúng nguồn và cấu hình được quản lý.

## 19. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách đọc đúng hơn |
|---|---|
| Có trong search nghĩa đã cài | Kiểm tra trạng thái dpkg riêng |
| Không có trong search nghĩa phần mềm không tồn tại | Kiểm tra phạm vi nguồn, kiến trúc và cache |
| Tên lệnh luôn bằng tên package | Đối chiếu binary và ownership |
| Candidate là version mới nhất trên Internet | Candidate thuộc dữ liệu và policy tại máy |
| Version in bởi binary phải bằng toàn bộ package version | Banner có thể không chứa epoch/revision |
| Một dòng version trong dpkg-query luôn là installed | Đọc cả Status |
| Mọi dòng depends sẽ được cài | Có alternative, provider và những mức quan hệ khác |
| Recommends luôn giống Depends | Đọc mức quan hệ và cấu hình cài |
| Provides nghĩa các provider giống hệt chức năng | Kiểm tra giao diện và yêu cầu ứng dụng |
| Rdepends là danh sách package cần gỡ | Dùng mô phỏng giao dịch và kiểm kê ngoài metadata |
| Conf trong mô phỏng là xung đột | Đó là nhãn thao tác configure |
| Mô phỏng thành công chứng minh cài thật chắc thành công | Còn tải dữ liệu, scripts, state thay đổi và kiểm tra runtime |
| Chỉ định version chính là đóng băng toàn bộ dependency | Mỗi dependency vẫn có lựa chọn và ràng buộc riêng |
| Installed-Size một gói là dung lượng tăng cả giao dịch | Xem cả dependency, package thay thế và dữ liệu ngoài package |

## 20. Tự kiểm tra kiến thức

1. APT cache và dpkg database trả lời hai loại câu hỏi nào?
2. Khi nào nên tìm tên, khi nào nên tìm nội dung tệp?
3. Vì sao regex cần được đặt trong dấu nháy?
4. Installed, Candidate và Version table khác nhau thế nào?
5. Vì sao cần giữ epoch và revision khi ghi version?
6. Dấu phẩy và pipe trong Depends biểu diễn điều kiện gì?
7. Một virtual package được provider đáp ứng ra sao?
8. Vì sao reverse dependency chưa đủ quyết định gỡ package?
9. Mô phỏng cho biết gì và còn chưa kiểm chứng điều gì?
10. Dữ kiện nào cần được ghi trước khi biến kế hoạch thành thay đổi thật?

Kỹ năng cốt lõi là nối **tên package cụ thể, phiên bản/kiến trúc, trạng thái cục bộ, quan hệ khai báo và kế hoạch solver**. Khi những phần này được phân biệt rõ, bạn có thể tìm đúng công cụ và đánh giá tác động trước khi thay đổi hệ thống.
