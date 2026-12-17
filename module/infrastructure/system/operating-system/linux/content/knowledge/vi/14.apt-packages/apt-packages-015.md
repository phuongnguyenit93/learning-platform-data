# So sánh phiên bản ứng viên trên hai máy Ubuntu cùng bản phát hành trước khi quyết định cập nhật

Hai máy cùng chạy một bản Ubuntu không nhất thiết nhìn thấy cùng phiên bản package, chọn cùng ứng viên hoặc thực hiện cùng giao dịch cập nhật. Một máy có thể vừa làm mới chỉ mục; máy kia đang dùng dữ liệu cũ. Chúng cũng có thể khác nguồn, kiến trúc, pinning, trạng thái đã cài hoặc chính sách triển khai theo giai đoạn.

Vì vậy, câu hỏi cần trả lời không chỉ là “Candidate trên máy nào cao hơn?” mà là:

```text
Có đang so sánh cùng package và kiến trúc?
                    |
Hai máy biết những version nào, từ nguồn nào, tại thời điểm nào?
                    |
Chính sách nào chọn ứng viên trên từng máy?
                    |
Cùng thao tác dự định sẽ tạo ra hai kế hoạch thay đổi nào?
                    |
Có đủ bằng chứng và điều kiện vận hành để cập nhật hay cần xử lý trước?
```

Bài học lấy Ubuntu làm môi trường thực hành, dùng APT để khảo sát và dpkg để đọc trạng thái đã cài, so sánh chuỗi version. Các tên lab-agent, máy A/B và số version trong tình huống là dữ liệu giả định, không phản ánh một package đang phát hành.

Phần thực hành chỉ truy vấn và mô phỏng. Bước làm mới chỉ mục được tách riêng vì có ghi dữ liệu APT; bài không yêu cầu nâng cấp, hạ cấp, đổi nguồn hay sửa pinning trên máy thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bản Ubuntu, version package đã cài, version có trong chỉ mục và version ứng viên.
- Tạo bảng đối chiếu hai máy với định danh package, kiến trúc và thời điểm rõ ràng.
- Đọc Installed, Candidate, Version table, nguồn và mức ưu tiên trong đầu ra policy.
- Phân biệt thiếu một version trong dữ liệu APT với có version nhưng không được chọn.
- Điều tra ảnh hưởng của nguồn, độ mới chỉ mục, pinning, hold và phased updates.
- Dùng quy tắc version của dpkg thay cho so sánh chuỗi hoặc số thập phân.
- Mô phỏng cùng thao tác trên từng máy và nhận ra khác biệt dependency, removal hoặc cấu hình.
- Viết quyết định cập nhật có bằng chứng, phạm vi và điều kiện kiểm chứng.

## 1. “Cùng bản phát hành” chỉ là điểm bắt đầu

Một nhãn như Ubuntu 24.04 LTS xác định series hệ điều hành. Nó không đóng băng toàn bộ package vào đúng bộ version của ngày phát hành.

Sau khi phát hành, package có thể được cập nhật trong các pocket phù hợp. Máy còn có thể bật nguồn bên thứ ba, nguồn nội bộ hoặc dịch vụ hỗ trợ bổ sung.

Hai máy cùng series cũng có thể được tạo ở những thời điểm khác nhau, dùng image khác nhau, phục vụ vai trò khác nhau và có lịch bảo trì khác nhau.

### Những thứ cần tách biệt

| Dữ kiện | Trả lời câu hỏi nào? | Không tự chứng minh điều gì? |
|---|---|---|
| VERSION_ID, VERSION_CODENAME của Ubuntu | Máy thuộc series nào? | Hai máy có cùng package set |
| Kiến trúc dpkg | Đang xét package cho kiến trúc nào? | Mọi kiến trúc đều có cùng build/version |
| Installed | Dpkg ghi nhận version nào đã cài? | Version đó còn tải được từ nguồn hiện tại |
| Các version trong cache APT | APT hiện biết những lựa chọn nào? | Chỉ mục đã mới và tải package sẽ thành công |
| Candidate | Policy hiện chọn version nào làm ứng viên? | Giao dịch sẽ chắc chắn thực hiện được |
| Kế hoạch mô phỏng | Solver dự kiến làm gì với yêu cầu cụ thể? | Script và ứng dụng sẽ hoạt động sau cập nhật |

Cùng series nhưng khác kernel không phải bằng chứng đủ để giải thích mọi chênh lệch package. Ngược lại, cùng kernel cũng không chứng minh hai máy dùng cùng nguồn APT.

### Cùng point release cũng chưa đủ

Dòng mô tả hệ điều hành có thể nhắc một point release. Không dùng riêng dòng đó làm mã đại diện cho toàn bộ trạng thái cập nhật.

Muốn biết package nào đã cài, phải đọc package ấy. Muốn biết ứng viên hiện tại, phải đọc policy trên chính máy đang xét.

## 2. Mô hình chọn ứng viên

Một mô hình thực dụng:

```text
Nguồn được bật + giới hạn kiến trúc + lần lấy chỉ mục thành công
                              |
                    Tập version APT biết
                              |
Version đã cài + policy ưu tiên + ngữ cảnh APT/phasing
                              |
                        Candidate
                              |
Yêu cầu install/upgrade cụ thể + trạng thái dependency + hold
                              |
                    Kế hoạch giao dịch
```

Mô hình này nhấn mạnh các lớp cần kiểm tra. Nó không thay thế thuật toán đầy đủ của APT, cũng không có nghĩa mọi lệnh APT đều cho cùng kết quả khi bạn đổi tùy chọn.

### Candidate không đồng nghĩa “version lớn nhất nhìn thấy”

Một version mới hơn có thể đến từ nguồn ưu tiên thấp, bị pin theo chính sách hoặc chịu cơ chế phasing. Version đã cài cũng ảnh hưởng việc chọn, đặc biệt khi nó mới hơn những version còn trong nguồn.

Để hiểu kết quả, đọc cả bảng version và priority. Không chỉ lấy dòng đầu tiên có số version cao.

### Candidate không phải cam kết cài đặt

Một ứng viên riêng lẻ có thể đòi dependency mà máy hiện chưa thỏa. Giao dịch còn phải xét các package khác, conflict, hold và yêu cầu lệnh.

Chính vì vậy, sau khi so sánh candidate vẫn phải mô phỏng **đúng thao tác dự định** trên từng máy.

### Cùng candidate vẫn có thể tạo hai kế hoạch khác nhau

Máy A đã có một thư viện mới, máy B còn thư viện cũ. Cùng yêu cầu nâng lab-agent lên cùng version có thể:

- Chỉ nâng lab-agent trên A.
- Nâng lab-agent cùng nhiều dependency trên B.
- Không giải được yêu cầu trên một máy vì hold hoặc conflict.

Dòng Candidate bằng nhau chỉ giải quyết một phần phép so sánh.

## 3. Xác lập hai đối tượng so sánh

Trước khi đọc policy, ghi danh tính máy bằng nhãn phù hợp phạm vi quản trị, ví dụ A và B. Không cần đưa định danh nhạy cảm hoặc toàn bộ machine-id vào báo cáo chia sẻ.

Trên **mỗi máy**, thu thập:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures
apt --version
```

Đọc VERSION_ID và VERSION_CODENAME, không suy từ hostname. Ghi timezone hoặc dùng UTC để tránh hiểu nhầm thứ tự sự kiện.

Nếu hai máy không cùng series, dừng kết luận “chỉ khác mức cập nhật”. Phải làm rõ phạm vi so sánh trước.

### Ghi rõ kiến trúc của package

Một package amd64 và một package arm64 là hai đối tượng phân phối khác nhau dù cùng tên cơ sở. Chúng có thể có lịch build hoặc khả năng cung cấp khác nhau.

Với package apt có sẵn trên máy Ubuntu dùng APT:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${Status}\n' apt
```

Đầu ra này dùng để đọc trạng thái đã cài. Nếu điều tra package khác, thay đúng tên từ yêu cầu; khi có nhiều kiến trúc, dùng định danh như `ten-goi:amd64` thích hợp với máy.

Không sao chép amd64 vào mọi lệnh nếu máy dùng arm64. Package có Architecture: all cũng cần được ghi nhận đúng, không tự đổi thành kiến trúc máy.

### So sánh ngữ cảnh thực thi

Ghi phiên bản APT khi đầu ra hoặc hành vi phasing khác nhau. Nếu một lần khảo sát dùng cấu hình riêng qua `-c`, tùy chọn `-o` hoặc biến `APT_CONFIG`, nó không tự đại diện cho lần chạy mặc định.

Không dùng một lệnh bên A với target release rồi so trực tiếp với một lệnh mặc định bên B mà không nêu khác biệt.

Trong container hoặc chroot, đọc hệ điều hành và package database **bên trong môi trường đó**. Kernel host không xác định series package của container.

### Mẫu dòng cơ sở

| Trường | Máy A | Máy B |
|---|---|---|
| Thời điểm khảo sát UTC | … | … |
| VERSION_ID / VERSION_CODENAME | … | … |
| Môi trường VM/máy thật/container | … | … |
| Kiến trúc dpkg | … | … |
| Package và kiến trúc đang xét | … | … |
| Phiên bản APT | … | … |
| Lệnh và tùy chọn khảo sát | … | … |

Nếu chưa có dữ kiện, ghi “chưa xác minh”. Không điền “giống nhau” chỉ vì hai máy được tạo từ một template.

## 4. Đọc apt-cache policy có tên package

Truy vấn chính:

```bash
apt-cache policy apt
```

Dùng `apt` để thực hành với một package thực có trên máy; trong ca thật, thay bằng package cần quyết định.

`apt-cache` dùng metadata cục bộ, không tự lấy chỉ mục mới từ Internet mỗi lần gọi. `policy` trình bày lựa chọn ưu tiên của package; khi không có tên package, nó hiển thị các nguồn cùng ưu tiên để hỗ trợ điều tra. [apt-cache(8)](https://manpages.debian.org/trixie/apt/apt-cache.8.en.html)

### Ví dụ policy rút gọn

Ví dụ sau **giả định**, chỉ để học cách đọc:

```text
lab-agent:
  Installed: 2.4-1ubuntu1
  Candidate: 2.4-1ubuntu1.2
  Version table:
     2.4-1ubuntu1.2 500
        500 https://mirror.example.invalid/ubuntu noble-updates/main amd64 Packages
 *** 2.4-1ubuntu1 500
        500 https://mirror.example.invalid/ubuntu noble/main amd64 Packages
        100 /var/lib/dpkg/status
```

Không thêm URI minh họa này vào cấu hình nguồn.

Cách đọc:

- Installed ghi version hiện có trong trạng thái dpkg.
- Candidate ghi version mà policy đang chọn trong ngữ cảnh truy vấn.
- Version table cho biết những version được biết cùng ưu tiên liên quan.
- Dòng URI/suite/component/architecture chỉ nơi APT biết bản đó.
- Dấu `***` đánh dấu version đang cài; nó không phải nhãn “mới nhất”.
- Dòng `/var/lib/dpkg/status` phản ánh trạng thái đã cài, không phải một kho có thể tải package.

Không gộp các số priority trên nhiều dòng thành tổng. Dòng version và các dòng nguồn con thể hiện những khía cạnh của lựa chọn, không phải các điểm cộng.

### Một version có thể xuất hiện ở nhiều nguồn

Cùng version có thể có ở cả -security và -updates hoặc nhiều mirror. APT có thể liệt kê nhiều dòng nguồn dưới cùng version.

Điều đó không có nghĩa sẽ nâng hai lần. Nó cũng không cho phép bỏ qua nguồn chỉ vì chuỗi version giống nhau.

Khi hai nguồn cùng cung cấp một version, chính sách chọn version và cách chọn nơi lấy bản package là hai câu hỏi khác nhau. Muốn xác nhận gói sẽ được lấy từ đâu, phải tiếp tục đọc kế hoạch và thông tin nguồn phù hợp.

### Candidate là none thì ghi nhận đúng

Nếu hiện `Candidate: (none)`, không biến nó thành version rỗng để đem so sánh.

Các khả năng cần xem gồm package/kiến trúc sai, chỉ mục không có lựa chọn phù hợp, nguồn bị tắt hoặc policy loại trừ. Đây là trạng thái cần giải thích trước khi quyết định, không phải lời mời tải một file .deb bất kỳ.

## 5. So sánh version theo dpkg

Version package Debian/Ubuntu là chuỗi có quy tắc, không phải số thập phân. Không dùng so sánh văn bản theo bảng chữ cái, thứ tự tên file hoặc phép tính số thực để quyết định version nào mới hơn.

Một cấu trúc thường gặp:

```text
[epoch:]upstream_version[-debian_revision]
```

Phần revision có thể chứa thay đổi đóng gói của Ubuntu. Bản vá được backport có thể nằm ở revision trong khi phần version upstream giữ nguyên.

### Dùng công cụ có cùng quy tắc với package manager

Ví dụ giả định:

```bash
dpkg --compare-versions '2.10-1ubuntu1' gt '2.9-1ubuntu1'
printf 'exit=%s\n' "$?"
```

Với biểu thức đúng, mã thoát là 0. Biểu thức sai trả 1; lỗi sử dụng có thể trả mã lỗi khác. Đọc mã thoát ngay sau lệnh cần xét.

Một cách diễn đạt dễ quan sát:

```bash
version_a='2.4-1ubuntu1.2'
version_b='2.4-1ubuntu1.10'

if dpkg --compare-versions "$version_a" eq "$version_b"; then
  printf '%s\n' 'Hai version bằng nhau theo quy tắc dpkg'
elif dpkg --compare-versions "$version_a" lt "$version_b"; then
  printf '%s\n' 'Version A thấp hơn version B'
else
  printf '%s\n' 'Cần xét A cao hơn B hoặc lỗi đầu vào'
fi
```

Đoạn này dùng các chuỗi ví dụ hợp lệ đã biết. Trong script quản trị tổng quát, phải tách lỗi đầu vào khỏi kết quả so sánh, không coi mọi mã khác 0 là “lớn hơn”.

Không dùng đoạn so sánh để tự kích hoạt cập nhật. Nó chỉ trả lời thứ tự version.

### Epoch và dấu ngã có ý nghĩa

| Cặp giả định | Quan hệ theo quy tắc version |
|---|---|
| 2.10 so với 2.9 | 2.10 mới hơn |
| 2.4-1ubuntu1.10 so với 2.4-1ubuntu1.2 | Revision .10 mới hơn .2 |
| 1:2.0-1 so với 3.0-1 | Epoch 1 khiến bản thứ nhất có thứ tự cao hơn |
| 2.0~rc1-1 so với 2.0-1 | Bản có ~rc1 có thứ tự thấp hơn |

Quy tắc phiên bản và `--compare-versions` được mô tả trong [deb-version(7)](https://manpages.debian.org/trixie/dpkg-dev/deb-version.7.en.html) và [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).

Khi báo cáo, giữ toàn bộ version, gồm epoch và revision. Cắt `1:` hoặc phần `ubuntu...` có thể làm mất dữ kiện quyết định.

### Mới hơn không tự có nghĩa phù hợp hơn

Một version có thứ tự cao hơn nhưng đến từ nguồn không được chấp nhận vẫn chưa đủ điều kiện cập nhật. Tương tự, một chuỗi upstream thấp không chứng minh thiếu bản vá bảo mật nếu bản phân phối đã backport bản vá.

So sánh bảo mật cần đối chiếu Ubuntu Security Notice/CVE và version package đúng cho series, thay vì nhìn riêng số upstream. Ubuntu giải thích việc cung cấp bản vá theo hướng này trong [Security updates](https://documentation.ubuntu.com/security/security-updates/).

## 6. Chỉ mục cục bộ: hai máy có thể đang nhìn hai thời điểm

`apt-cache policy` trả lời từ dữ liệu mà máy hiện có. Nó không tự chứng minh mọi nguồn vừa được liên hệ thành công.

Ví dụ:

| Dữ kiện | Máy A | Máy B |
|---|---|---|
| Nguồn được cấu hình | Giống nhau theo đối chiếu | Giống nhau theo đối chiếu |
| Lần update gần nhất liên quan | Thành công lúc 09:00 | Lỗi mạng lúc 09:03 |
| Version mới trong policy | Có | Chưa thấy |
| Kết luận hợp lý | Đã biết version theo chỉ mục hiện có | Chưa đủ căn cứ kết luận nguồn không cung cấp version |

Mốc “đã chạy update” khác mốc “đã lấy thành công mọi chỉ mục liên quan”.

### Update và upgrade là hai loại thay đổi

`sudo apt-get update` tải/làm mới chỉ mục APT. Nó ghi dữ liệu quản lý cục bộ, cần lock và có thể chạy hook được cấu hình; nó không phải yêu cầu nâng các package đã cài.

Upgrade hoặc install thực hiện một kế hoạch thay đổi package. Không nối hai bước thành một chuỗi chạy tự động trong lúc mục tiêu mới là khảo sát.

Nếu đang điều tra khác biệt, nên giữ kết quả ban đầu trước khi làm mới. Sau update, bạn đang so sánh một mốc mới; đừng mất dấu hiện tượng ban đầu.

### Nếu cần làm mới để có cơ sở chung

Chỉ làm trong phạm vi quản trị cho phép và khi không xung đột với giao dịch package khác:

```bash
sudo apt-get update
printf 'update_exit=%s\n' "$?"
```

Đọc cả thông báo tải chỉ mục, cảnh báo và mã thoát. Một lần update có thể giữ dùng chỉ mục cũ khi một nguồn bị lỗi; không lấy riêng mã 0 làm bằng chứng mọi nguồn đã mới.

Trên phiên bản APT hỗ trợ, có thể dùng chế độ báo lỗi nghiêm ngặt cho quá trình cập nhật chỉ mục:

```bash
sudo apt-get --error-on=any update
```

Kiểm tra hỗ trợ trong `man apt-get` của máy trước khi dùng trong quy trình tự động. Dù mã thoát đạt, vẫn cần xác nhận đúng các nguồn dự định, không phải cấu hình đã bỏ mất một nguồn nên không còn báo lỗi. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Nếu có lỗi chữ ký, chứng thư, Release hết hạn, DNS, proxy hoặc truy cập nguồn, xử lý nguyên nhân thay vì tắt kiểm tra xác thực. Nguyên tắc xác thực metadata được mô tả trong [apt-secure(8)](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html).

### Mirror có thể đang ở hai mốc đồng bộ

Hai URI khác nhau có thể cùng đại diện archive Ubuntu nhưng chưa đồng bộ ở đúng thời điểm bạn lấy chỉ mục. Một proxy/cache trung gian cũng có thể làm hai máy nhận dữ liệu khác nhau.

Nếu chỉ khác mirror, cần đối chiếu suite, component, kiến trúc và trạng thái đồng bộ trước khi quy cho pinning. Nếu chỉ khác version trong một thời gian ngắn mà mọi nguồn hợp lệ, quan sát/làm mới sau có thể giúp xác định chênh lệch tạm thời.

Không đổi hàng loạt mirror trong lúc chưa lưu bằng chứng. Không tắt kiểm tra ngày hợp lệ của metadata để làm hai đầu ra giống nhau.

### Timestamp file đơn lẻ không đủ

Mtime của một file dưới vùng lists không đại diện chắc chắn cho mọi chỉ mục, mọi component hoặc việc toàn bộ lần update thành công. Một máy có thể cập nhật nguồn chính nhưng lỗi nguồn bổ sung.

Báo cáo nên ghi kết quả update của **nguồn liên quan tới package**, cùng thời điểm policy được thu thập.

## 7. So sánh nguồn theo nội dung, không chỉ hostname

Nguồn APT có thể dùng định dạng dòng truyền thống trong file .list hoặc định dạng deb822 trong file .sources. Các image Ubuntu mới thường dùng ubuntu.sources; image nâng cấp từ trước có thể có cấu trúc khác.

Vì thế, “hai file sources.list giống nhau” chưa chứng minh cấu hình nguồn APT giống nhau. Những file dưới sources.list.d cũng có thể hoạt động. [sources.list(5)](https://manpages.debian.org/trixie/apt/sources.list.5.en.html)

### Những trường cần đối chiếu

| Thuộc tính | Vì sao ảnh hưởng phép so sánh? |
|---|---|
| URI | Xác định archive/mirror hoặc snapshot được dùng |
| Suite/codename/pocket | Chọn nhánh phát hành và vòng đời cập nhật |
| Component | Quyết định nhóm package được lấy chỉ mục |
| Architectures hoặc arch= | Giới hạn kiến trúc có chỉ mục |
| Enabled và comment | Cấu hình có thật sự được bật không |
| Types | deb cung cấp binary; deb-src phục vụ mã nguồn |
| Signed-By và trạng thái xác thực | Xác nhận nguồn được tin theo cấu hình dự định |
| Snapshot/thời điểm archive cố định nếu có | Có thể chủ động giữ một mốc cũ |
| Nguồn bổ sung/PPA/nội bộ | Có thể cung cấp version hoặc policy khác |

Không kết luận đủ chỉ từ hai dòng URI có cùng domain.

### Phân biệt suite và component

Ví dụ với series noble:

- noble là pocket cơ sở của series.
- noble-updates, noble-security, noble-backports và noble-proposed phục vụ các vai trò khác nhau.
- main, restricted, universe và multiverse là các component, không phải hậu tố version package.

Vai trò archive được trình bày trong [Ubuntu — Package archive](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/package-archive/).

Bật một component không đảm bảo có mọi package cho mọi kiến trúc. Bật một pocket cũng không bảo đảm version của pocket đó sẽ trở thành candidate nếu policy còn chọn khác.

Không bật -proposed chỉ để làm candidate “bằng máy có số cao hơn”. Đó là thay đổi nguồn và mức thử nghiệm, cần mục tiêu quản trị riêng.

### Quan sát nguồn bằng công cụ APT

```bash
apt-cache policy
```

Đầu ra không có tên package cho thấy các nguồn đã biết cùng metadata/ưu tiên. Dùng nó để nối version của package với archive và release liên quan.

Nếu cần xem cấu hình file trên máy học tập, kiểm tra những file thật có mặt thay vì giả định một bố cục:

```bash
ls -l /etc/apt/sources.list
ls -l /etc/apt/sources.list.d
```

File sources.list không tồn tại có thể là bình thường nếu máy dùng .sources. Sau khi biết tên file cụ thể, đọc đúng file đó. Ví dụ chỉ khi file có thật:

```bash
cat /etc/apt/sources.list.d/ubuntu.sources
```

Không chép nguyên cấu hình từ A sang B để “chuẩn hóa” khi chưa biết vai trò và quyền truy cập của B. Cũng không chép keyring, auth.conf hoặc thông tin đăng nhập giữa máy để né lỗi nguồn.

### Nội dung kho và dịch vụ hỗ trợ có thể khác

Nếu một máy bật Ubuntu Pro/ESM hoặc nguồn doanh nghiệp, còn máy kia không, cùng series vẫn có tập version và ưu tiên khác nhau.

Khi công cụ Pro có sẵn, đọc `pro status` và đối chiếu các nguồn liên quan theo chính sách vận hành. Không attach/detach dịch vụ chỉ để hoàn thành phép so sánh.

Ubuntu mô tả ESM có các nguồn và cấu hình ưu tiên riêng trong [Expanded Security Maintenance](https://documentation.ubuntu.com/security/security-updates/esm/).

## 8. Pinning, target release và hold: đừng gộp thành một nguyên nhân

Các cơ chế này đều có thể liên quan tới việc một máy không nâng package, nhưng không có cùng ý nghĩa.

### Pinning ảnh hưởng lựa chọn version

APT preferences gán ưu tiên cho các lựa chọn. Với các ràng buộc khác tương ứng, ưu tiên cao hơn có thể khiến một version thấp hơn được chọn thay vì version mới hơn.

Không cần thuộc mọi ngưỡng ưu tiên để điều tra. Hãy bắt đầu từ số priority thực thấy trong policy, rồi tìm cấu hình giải thích sự khác biệt.

Tài liệu [apt_preferences(5)](https://manpages.debian.org/trixie/apt/apt_preferences.5.en.html) mô tả cơ chế ưu tiên và cảnh báo việc trộn release hoặc đặt policy sai có thể tạo tập package không cài được.

### Target release là ngữ cảnh cần ghi lại

Một cấu hình APT::Default-Release hoặc tùy chọn target release có thể thay đổi ưu tiên. Truy vấn/cập nhật có tùy chọn riêng phải được ghi cùng bằng chứng.

Dùng `apt-config dump` khi cần đọc cấu hình APT hiệu lực, rồi chỉ trích các khóa liên quan:

```bash
apt-config dump
```

Đầu ra có thể dài. Công cụ này trình bày cấu hình, không nâng package. Cách truy vấn được mô tả trong [apt-config(8)](https://manpages.debian.org/trixie/apt/apt-config.8.en.html).

Khi chia sẻ, tránh đưa các URI có thông tin xác thực, proxy có mật khẩu hoặc cấu hình nhạy cảm. Không đọc/gửi file credential để chứng minh policy.

### Hold thường xuất hiện ở kế hoạch hành động

```bash
apt-mark showhold
```

Hold thể hiện chủ đích ngăn các thay đổi tự động đối với package. Nó có thể khiến giao dịch giữ package lại ngay cả khi policy cho biết có một candidate khác. Không coi hold là cơ chế chắc chắn làm dòng Candidate quay về Installed. [apt-mark(8)](https://manpages.debian.org/trixie/apt/apt-mark.8.en.html)

Vì vậy cần hai câu hỏi riêng:

1. Vì sao ứng viên được chọn như đầu ra policy?
2. Vì sao thao tác cập nhật dự định có hoặc không thay đổi package ấy?

Nếu showhold trống, vẫn còn khả năng pinning, phasing, dependency hoặc tập nguồn khác. Nếu có hold, tìm lý do giữ trước khi đề xuất bỏ.

Không unhold hàng loạt. Một hold có thể đang bảo vệ khả năng tương thích đã được ghi trong quy trình vận hành.

## 9. Phased updates: cùng chỉ mục vẫn có thể chưa cùng lượt

Ubuntu có cơ chế triển khai một số cập nhật theo giai đoạn nhằm giới hạn phạm vi chịu ảnh hưởng nếu xuất hiện regression. Vì thế, hai máy không nhất thiết nhận cùng cập nhật thông thường ở cùng thời điểm.

APT xét metadata phasing cùng dữ kiện nhận diện máy và version liên quan. Hai máy có thể thuộc hai nhóm đủ điều kiện khác nhau dù cùng series và cùng nguồn. [Ubuntu — About apt upgrade and phased updates](https://ubuntu.com/os/docs/latest/explanation/software/updates/about-apt-upgrade-and-phased-updates/)

### Dấu hiệu cần đọc

Với package liên quan:

```bash
apt policy ten-goi
apt-cache show ten-goi
```

`ten-goi` là chỗ thay bằng package thật. Quan sát thông tin phasing nếu phiên bản APT/metadata hiện tại hiển thị, chẳng hạn tỷ lệ hoặc trường Phased-Update-Percentage.

Không chỉ nhìn một nhãn rồi bỏ qua bảng version, lệnh mô phỏng và cấu hình. Cách trình bày hoặc tác động quan sát được có thể khác theo phiên bản APT và loại thao tác.

Trong một số ngữ cảnh, khác biệt phasing xuất hiện ở ứng viên/ưu tiên hiệu lực; trong ngữ cảnh khác, dấu hiệu rõ nhất là package bị hoãn ở kế hoạch upgrade. Hãy ghi điều đang thấy thay vì áp đặt một mẫu đầu ra cố định.

### Phasing khác hold thủ công

Package bị trì hoãn vì phasing không nhất thiết có trong `apt-mark showhold`. Ngược lại, package có hold không tự chứng minh nó đang thuộc một đợt phasing.

Cần nối các bằng chứng:

- Metadata có thông tin phasing cho đúng version.
- Máy đang dùng APT có cơ chế liên quan.
- Chính sách phasing không bị thay bằng cấu hình riêng.
- Kế hoạch dự định trên máy phản ánh việc trì hoãn phù hợp.
- Không có nguyên nhân khác giải thích rõ hơn, như hold hoặc dependency.

Máy A nhận trước không có nghĩa máy B lỗi. Đôi khi sự khác nhau chính là kết quả thiết kế của triển khai theo giai đoạn.

### Chính sách máy có thể khác

Các khóa cấu hình như `APT::Machine-ID`, `APT::Get::Always-Include-Phased-Updates` và `APT::Get::Never-Include-Phased-Updates` có thể làm khác cách xét phasing. Ý nghĩa các khóa được mô tả trong [apt_preferences(5)](https://manpages.debian.org/trixie/apt/apt_preferences.5.en.html).

Khi điều tra, chỉ cần ghi nhận giá trị cấu hình liên quan hoặc việc chưa thấy override. Không công khai toàn bộ /etc/machine-id để giải thích vì sao hai máy khác lượt.

Không đổi machine-id của hệ điều hành cho bằng máy khác. Nếu quản trị một fleet cần phối hợp các nhóm nhận cập nhật, đó là thiết kế chính sách riêng, phải có phạm vi và mục tiêu rõ ràng.

### Không vượt phasing chỉ để làm bảng bằng nhau

Một yêu cầu install trực tiếp hoặc override phasing có thể làm hành vi khác với đợt upgrade thông thường. Vì vậy, dùng install làm “phép thử” có thể không tái hiện đúng kế hoạch upgrade bạn đang so sánh.

Với máy không cần tham gia thử nghiệm sớm, việc chờ theo phasing có thể là lựa chọn hợp lý. Bản cập nhật bảo mật của Ubuntu không dùng phasing theo cơ chế cập nhật thông thường này; nếu thiếu một bản vá bảo mật cần thiết, phải tiếp tục điều tra thay vì mặc định “đợi phasing”. [Ubuntu — Phased updates](https://ubuntu.com/server/docs/about-apt-upgrade-and-phased-updates/)

Không kết luận từ riêng hậu tố -updates hoặc một dòng kept back rằng đã biết toàn bộ tình trạng bảo mật.

## 10. Phân loại chênh lệch trước khi đề xuất thay đổi

Sau khi có policy hai máy, đặt chúng vào đúng nhóm. Các nhóm có thể cùng xuất hiện.

### Nhóm 1: Hai máy biết tập version khác nhau

Ví dụ A có 2.4-1ubuntu1.2 trong bảng, B chỉ có 2.4-1ubuntu1.

Ưu tiên xem:

1. Đúng package/kiến trúc chưa?
2. Nguồn, suite, component và giới hạn kiến trúc có giống không?
3. Các lần update nguồn liên quan có thành công không?
4. Mirror/proxy/snapshot có ở cùng mốc không?
5. Có nguồn bổ sung hoặc dịch vụ hỗ trợ chỉ có ở một máy không?

Chưa cần sửa pinning nếu bản mới thậm chí chưa có trong tập dữ liệu máy B biết.

### Nhóm 2: Hai máy biết cùng version nhưng chọn khác

Ví dụ cả hai đều có 2.4-1ubuntu1.2, song candidate khác nhau.

Ưu tiên xem:

- Các priority hiệu lực trong policy.
- Target release và preferences liên quan.
- Version hiện đã cài.
- Phasing và override tương ứng.
- Phiên bản APT, tùy chọn và môi trường khảo sát.

Không đổi mirror như phản xạ nếu cả hai đã biết đúng cùng version từ nguồn liên quan.

### Nhóm 3: Candidate giống nhau nhưng hành động khác nhau

Khi candidate bằng nhau mà một máy được nâng còn một máy giữ lại, xem:

- Hold và selection state.
- Các dependency đang cài và version của chúng.
- Conflict, package cài ngoài nguồn hoặc multiarch.
- Loại thao tác và các tùy chọn thực sự dùng.
- Trạng thái package chưa hoàn tất.
- Phasing trong đường thực thi đang so sánh.

Một dòng Candidate không thay thế solver của toàn giao dịch.

### Nhóm 4: Installed mới hơn nguồn hiện tại

Ví dụ giả định:

```text
Máy A:
  Installed: 2.4-1ubuntu1.3
  Candidate: 2.4-1ubuntu1.3
  Version table:
 *** 2.4-1ubuntu1.3 100
        100 /var/lib/dpkg/status
     2.4-1ubuntu1.2 500
        500 https://mirror.example.invalid/ubuntu noble-updates/main amd64 Packages
```

Điều cần nhận ra: bản installed .3 chỉ có dòng status trong dữ liệu đang hiển thị; không thể suy nó còn tải lại được từ mirror này.

Nguồn từng cung cấp .3 có thể đã bị tắt, package từng được cài trực tiếp hoặc archive đã thay đổi. Cần đọc lịch sử phù hợp. Candidate không bắt buộc quay về .2 chỉ vì nguồn hiện có .2.

Không tự ép downgrade để “bằng B”. Cần hiểu đường thay đổi cấu hình/dữ liệu và khả năng tương thích của ứng dụng.

### Nhóm 5: Cùng version nhưng nguồn khác

Hai máy có thể cùng chuỗi version từ hai kho có chủ thể quản lý khác nhau.

Không suy từ chuỗi bằng nhau rằng nội dung package, mức tin cậy và đường bảo trì đều giống nhau. Xem nguồn và metadata phù hợp; nếu cần tái lập chính xác, phải quản lý artifact/checksum qua cơ chế được tổ chức chấp nhận.

Cũng không kết luận package đang cài chắc chắn có nguồn gốc từ dòng URI hiện xuất hiện trong policy. Policy chủ yếu cho biết nguồn hiện biết; nó không phải hồ sơ bất biến về nơi package đã được tải trong quá khứ.

## 11. Mô phỏng cùng thao tác trên từng máy

Đến đây đã biết ứng viên và nguyên nhân chênh lệch có căn cứ. Bước tiếp theo là xác định thay đổi dự kiến.

### Trước hết, gọi đúng tên thao tác

| Mục tiêu dự định | Điều cần giữ nhất quán khi so sánh |
|---|---|
| Nâng toàn bộ theo apt upgrade | Cùng frontend, action và tùy chọn |
| Nâng theo apt-get upgrade | Không đánh đồng với hành vi cho thêm package của apt upgrade |
| Cài/nâng một package cụ thể | Cùng định danh, kiến trúc và ràng buộc version |
| Full-upgrade/dist-upgrade | Đọc khả năng gỡ package, không thay cho upgrade chỉ để hết kept back |

Theo giao diện được tài liệu mô tả, `apt upgrade` có thể thêm package để thỏa dependency, còn `apt-get upgrade` mặc định không thêm package mới; các thao tác full/dist có thể gỡ package để giải giao dịch. [apt(8)](https://manpages.debian.org/trixie/apt/apt.8.en.html), [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Một phép so sánh A chạy apt upgrade còn B chạy apt-get upgrade có thể tạo khác biệt từ chính yêu cầu, chưa cần có lỗi nguồn.

### Mô phỏng một đợt upgrade đúng loại

Ví dụ nếu kế hoạch đang đánh giá là apt-get upgrade:

```bash
apt-get --simulate upgrade
```

Nếu kế hoạch thật dùng apt upgrade, mô phỏng bằng chính frontend và action tương ứng:

```bash
apt --simulate upgrade
```

Không chạy cả hai rồi lấy kết quả thuận mắt hơn. Chọn đúng mục tiêu và nêu rõ lệnh nào đang được đánh giá.

Nếu cần cùng quyền đọc cấu hình với lần chạy quản trị, dùng quyền được cấp nhưng vẫn giữ `--simulate`. Không đưa credential hoặc thay cấu hình trong lúc mô phỏng.

### Mô phỏng một package là một câu hỏi khác

Khi đã xác định một package thật và cần biết kế hoạch yêu cầu trực tiếp, ví dụ:

```bash
apt-get --simulate install ten-goi
```

Đây là yêu cầu solver về package cụ thể; kết quả có thể khác đợt upgrade thông thường, nhất là với hold/phasing và dependency. Không tự nâng bằng lệnh thật chỉ vì mô phỏng install đưa ra một đường thực hiện.

Nếu muốn đánh giá đúng một version và version ấy được biết:

```bash
apt-get --simulate install ten-goi=version-day-du
```

Thay các chỗ giữ tên bằng dữ kiện thật. Yêu cầu version trực tiếp có thể dẫn đến downgrade hoặc các thay đổi khác; phải đọc đầu ra, không dùng để ép hai máy đồng nhất.

### Đọc kế hoạch theo ý nghĩa

Quan sát:

- Package nào được nâng và version trước/sau.
- Package mới nào được thêm để thỏa dependency.
- Package nào bị gỡ.
- Package nào bị giữ lại và lý do được báo.
- Package nào chỉ được configure do công việc cũ chưa hoàn tất.
- Lỗi nào khiến solver không lập được kế hoạch.

Ký hiệu mô phỏng thường có `Inst`, `Conf` và `Remv`. `Conf` là configure, không phải conflict. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Nếu đầu ra chỉ có package mục tiêu trong dòng tóm tắt nhưng nhiều dependency trong kế hoạch, phải tính toàn bộ phạm vi. Số package không trực tiếp đo mức ảnh hưởng tới dịch vụ.

### Mô phỏng có giới hạn

Mô phỏng không thi hành maintainer script, không chứng minh dịch vụ sẽ start và không kiểm tra mọi điều kiện thời gian chạy.

APT không giữ lock cho chế độ mô phỏng; state có thể thay đổi trong lúc xem. User thường cũng có thể không đọc được toàn bộ cấu hình. Những giới hạn này được nêu trong [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html).

Nếu một tác vụ tự động tiếp tục cập nhật hoặc chỉ mục thay đổi, cần lấy lại policy và kế hoạch trước khi áp dụng. Không dùng một kế hoạch cũ để chấp nhận một kế hoạch mới khác.

Nếu audit cho biết package chưa hoàn tất, hoặc solver báo dpkg interrupted, đây là điều kiện cần giải quyết riêng. Không dùng một đợt upgrade lớn để che việc máy đang có giao dịch dở.

## 12. Quyết định cập nhật theo mục tiêu, không theo máy có số cao hơn

Một quyết định có thể là cập nhật, đợi theo chính sách, sửa điều kiện rồi đánh giá lại, hoặc chưa đủ dữ kiện. Không phải ca nào cũng phải kết thúc bằng thay package.

### Cập nhật khi cơ sở đã rõ

Có thể đề xuất một kế hoạch cập nhật khi:

- Package và version mục tiêu đúng nhu cầu, nguồn được chấp nhận.
- Chỉ mục và policy đã đủ rõ để giải thích lựa chọn.
- Kế hoạch không có thay đổi ngoài phạm vi đã đánh giá.
- Có điều kiện vận hành thích hợp cho script, service và khả năng restart/reboot liên quan.
- Có cách kiểm tra kết quả và phục hồi phù hợp mức ảnh hưởng.

Nếu đây là bản vá bảo mật, đối chiếu thông báo và phạm vi ảnh hưởng thay vì xem máy còn lại đã cập nhật hay chưa.

### Đợi có lý do và mốc xem lại

Có thể chờ khi đã xác minh cập nhật thông thường đang phased và không có yêu cầu phải triển khai sớm theo chính sách.

Một quyết định “đợi” nên nêu version đang xét, bằng chứng phasing, điều kiện kiểm tra lại và thời điểm/đợt bảo trì kế tiếp. Không viết “máy B không cần cập nhật” chỉ từ candidate bằng installed trong một lần khảo sát.

### Sửa điều kiện trước

Nếu thiếu nguồn hợp lệ, update lỗi, pinning không phù hợp hoặc kế hoạch định gỡ ứng dụng cần giữ, ưu tiên giải quyết đúng vấn đề đó.

Không dùng các đường tắt:

- Thêm kho từ series khác để lấy version cao.
- Bỏ xác thực nguồn.
- Gỡ hold khi chưa biết lý do.
- Đặt pin toàn bộ kho ở mức rất cao.
- Ép downgrade hoặc --force để theo máy khác.
- Tắt phasing toàn máy chỉ vì muốn đầu ra đồng nhất.

Mỗi thay đổi chính sách có thể ảnh hưởng nhiều package, vượt xa package đang so sánh.

### Hai máy có thể được quyết định khác nhau

Máy A là môi trường thử nghiệm, B là máy phục vụ chính; dù cùng candidate, kế hoạch triển khai có thể khác thời điểm.

Ngược lại, hai máy trong cùng cụm có yêu cầu tương thích có thể cần phối hợp version theo cơ chế quản lý phát hành của tổ chức. Điều đó không được giải bằng cách sao chép database package từ máy này sang máy kia.

Sau một cập nhật thật được phép thực hiện, kiểm tra lại version/state, dependency, log và chức năng liên quan. Đừng coi việc Candidate vừa bằng Installed là bằng chứng đủ về sức khỏe ứng dụng.

## 13. Thực hành đối chiếu hai máy: truy vấn và mô phỏng

Dùng hai máy Ubuntu cùng series mà bạn được phép quan sát. Nếu chỉ có một máy, thực hiện phần thu thập trên máy đó rồi dùng tình huống giả định ở mục sau để tập so sánh; không cần tạo thêm VM hoặc đổi cấu hình chỉ để sinh chênh lệch.

Bài thực hành không nâng/hạ package, không làm mới chỉ mục, không sửa nguồn, preferences, hold hoặc phasing. Mọi trạng thái đang có đều là dữ kiện.

### Bước 1: Chọn cùng một package thật

Dùng package `apt` cho cả hai máy vì đây là công cụ sẵn có trong môi trường đang học. Nếu lớp học chọn package khác, phải xác nhận đúng tên, kiến trúc và mục tiêu so sánh.

Ghi tên máy bằng nhãn A/B trong ghi chép. Không cần công khai hostname nội bộ.

### Bước 2: Thu thập cùng bộ dữ kiện

Trên từng máy:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures
apt --version
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${Status}\n' apt
apt-cache policy apt
apt-mark showhold
```

Giữ nguyên đầu ra cần thiết để đối chiếu, nhưng bỏ thông tin không liên quan nếu chia sẻ ngoài phạm vi quản trị.

Không đọc riêng dòng Installed rồi gọi nó là ứng viên. Không đọc riêng apt --version rồi dùng nó thay version package mục tiêu khi bạn đang khảo sát một package khác.

### Bước 3: Xác định có thể so sánh trực tiếp chưa

Hoàn thành bảng:

| Trường cần so sánh | A | B | Nhận xét |
|---|---|---|---|
| Series | … | … | Cùng hay khác? |
| Kiến trúc package | … | … | Có cùng đối tượng không? |
| Version APT | … | … | Có khác hành vi/hiển thị cần xét không? |
| Installed và state | … | … | Khác mốc đã cài hay khác trạng thái? |
| Candidate | … | … | Bằng, cao/thấp theo dpkg hay none? |
| Version table | … | … | Cùng tập version đã biết chưa? |
| Nguồn/priority liên quan | … | … | Có khác biệt đã thấy không? |
| Hold liên quan | … | … | Có tác động cần xét ở giao dịch không? |
| Độ mới chỉ mục đã xác minh | … | … | Đã biết hay còn thiếu bằng chứng? |

Không bắt buộc mọi dòng phải có kết luận chắc chắn. Một khoảng chưa rõ giúp chỉ ra truy vấn tiếp theo, tốt hơn là gán nguyên nhân không có bằng chứng.

### Bước 4: Điều tra vừa đủ theo nhánh

Nếu tập version khác nhau, đọc `apt-cache policy` không có tên và cấu hình nguồn liên quan. Nếu cùng tập version nhưng ứng viên khác, ưu tiên policy/phasing/version đã cài và ngữ cảnh lệnh.

Chỉ đọc cấu hình nhạy cảm khi có quyền và có nhu cầu; không sao chép credential vào ghi chép. Không chỉnh cấu hình trong phần điều tra.

Nếu chỉ mục chưa được xác minh mới, ghi rõ “kết quả dựa trên cache hiện có”. Việc làm mới chỉ mục, nếu cần, là thao tác quản trị riêng ngoài bài thực hành này.

### Bước 5: Mô phỏng cùng kế hoạch

Để có một thao tác chung, mô phỏng apt-get upgrade trên cả hai:

```bash
apt-get --simulate upgrade
```

Đọc toàn bộ kế hoạch, tập trung vào package apt và các package liên quan. Không loại bỏ những hành động khác khỏi nhận xét chỉ vì bạn bắt đầu bằng một package mục tiêu.

Mô phỏng dưới user thường có thể cảnh báo giới hạn đọc cấu hình. Ghi nhận điều đó. Nếu cần dùng quyền quản trị đã cấp để đọc cùng ngữ cảnh, giữ `--simulate`; tuyệt đối không bỏ nó.

Nếu có giao dịch package đang chạy hoặc mô phỏng báo trạng thái thay đổi/không nhất quán, dừng việc kết luận kế hoạch và quan sát lại sau. Không ngắt công việc khác để hoàn thành bài tập.

### Bước 6: Viết quyết định ở dạng đề xuất

Chưa thực hiện cập nhật thật. Báo cáo ngắn nên đủ:

```text
Package và kiến trúc đang xét:
Thời điểm/series/phiên bản APT hai máy:
Installed và Candidate A:
Installed và Candidate B:
Các version và nguồn/priority tạo khác biệt:
Bằng chứng đã có:
Điều chưa xác minh:
Lệnh mô phỏng dùng chung:
Khác biệt hành động của hai kế hoạch:
Đề xuất: cập nhật / chờ / sửa điều kiện / cần thêm dữ kiện
Lý do và bước kiểm tra tiếp theo:
```

Ví dụ một đề xuất hợp lệ:

```text
Hai máy cùng series và kiến trúc; ứng viên package mục tiêu khác nhau.
Máy B chưa có version mới trong cache, và lần update nguồn liên quan bị lỗi.
Chưa đủ cơ sở kết luận B bị pin hoặc đang phased.
Đề xuất giải quyết lỗi nguồn/lấy chỉ mục ở thời điểm quản trị thích hợp,
sau đó thu lại policy và mô phỏng trước khi quyết định nâng package.
```

Kết quả thực hành thành công là giải thích đúng giới hạn bằng chứng, không phải làm cho hai cột version giống nhau.

## 14. Tình huống tổng hợp: cùng version có sẵn nhưng chọn khác

Đây là dữ liệu học tập giả định, không phải lệnh cần chạy.

### Dữ kiện

Hai máy A và B:

- Cùng Ubuntu 24.04 LTS, codename noble.
- Cùng kiến trúc amd64 và cùng phiên bản APT.
- Cùng khảo sát lúc 09:10 UTC.
- Những chỉ mục nguồn liên quan đã được lấy thành công lúc 09:00 UTC.
- Không có package đang cấu hình dở và không có giao dịch đang ghi.
- Không có hold liên quan.
- Package lab-agent không có phasing trong ca này.
- Các nguồn/metadata liên quan giống nhau, chỉ khác một preferences cụ thể nêu bên dưới.
- Cả hai máy đang cài lab-agent 2.4-1ubuntu1 và muốn giữ chức năng ứng dụng này.

Policy rút gọn trên A:

```text
lab-agent:
  Installed: 2.4-1ubuntu1
  Candidate: 2.4-1ubuntu1.2
  Version table:
     2.4-1ubuntu1.2 500
        500 https://mirror.example.invalid/ubuntu noble-updates/main amd64 Packages
 *** 2.4-1ubuntu1 500
        500 https://mirror.example.invalid/ubuntu noble/main amd64 Packages
        100 /var/lib/dpkg/status
```

Policy rút gọn trên B:

```text
lab-agent:
  Installed: 2.4-1ubuntu1
  Candidate: 2.4-1ubuntu1
  Version table:
     2.4-1ubuntu1.2 500
        500 https://mirror.example.invalid/ubuntu noble-updates/main amd64 Packages
 *** 2.4-1ubuntu1 900
        500 https://mirror.example.invalid/ubuntu noble/main amd64 Packages
        100 /var/lib/dpkg/status
```

Máy B có policy cục bộ đặt ưu tiên 900 cho đúng version 2.4-1ubuntu1 của lab-agent. Policy này được nhóm vận hành tạo trước đó để giữ khả năng tương thích với một plugin cũ; trạng thái plugin hiện chưa được xác minh.

Mô phỏng cùng `apt-get --simulate upgrade` cho thấy:

| Kết quả rút gọn | A | B |
|---|---|---|
| lab-agent | Nâng từ 2.4-1ubuntu1 lên 2.4-1ubuntu1.2 | Giữ version đã cài |
| Gỡ package | Không | Không |
| Dependency mới cho lab-agent | Không | Không |

### Câu hỏi

1. B có thiếu version mới trong cache không?
2. Dữ kiện nào giải thích ứng viên khác nhau?
3. Có cần đổi mirror hoặc update thêm ngay để giải thích ca này không?
4. Có thể kết luận B lỗi và phải xóa pin ngay không?
5. Nếu plugin đã tương thích với version mới, bước tiếp theo nên có những bằng chứng nào?
6. Mô phỏng không gỡ package đã đủ để xác nhận ứng dụng sẽ chạy đúng sau cập nhật chưa?

## 15. Tự đối chiếu tình huống tổng hợp

### Hai máy biết cùng lựa chọn, chọn khác vì policy đã xác định

B có 2.4-1ubuntu1.2 trong bảng version. Đây không phải ca “không thấy bản mới”.

Chênh lệch priority 900 của version cũ trên B, cùng dữ kiện preferences đã được xác nhận, giải thích lựa chọn. Dòng nguồn con vẫn 500 không phủ nhận hiệu lực ưu tiên cụ thể của version.

Vì đã xác minh chỉ mục liên quan mới và cùng nguồn, đổi mirror không giải quyết nguyên nhân đã thấy. Chạy update thêm cũng không tự xóa policy giữ version cũ.

### Pin có chủ đích cần đánh giá lại theo nhu cầu

Chưa được xóa pin chỉ vì A chọn bản cao hơn. Ca đã cho một lý do vận hành: plugin cũ.

Cần xác minh trạng thái plugin, ghi nhận yêu cầu tương thích hiện tại và xác định chủ thể chịu trách nhiệm quyết định chính sách. Nếu lý do giữ version không còn, điều chỉnh policy phải có phạm vi phù hợp rồi thu policy và mô phỏng lại trên B.

Không chấp nhận một kế hoạch install trực tiếp bản mới như bằng chứng rằng tương thích plugin đã được kiểm tra.

### Kế hoạch package và kết quả ứng dụng là hai mốc

Không removal là một bằng chứng hữu ích về phạm vi solver. Nó chưa thực thi script, chưa thử plugin và chưa chứng minh dịch vụ phục vụ được.

Trước một đợt cập nhật thật, cần kế hoạch kiểm tra chức năng, thời điểm phù hợp và khả năng khôi phục tương ứng. Sau cập nhật cần đọc state/version thực tế và kiểm tra chức năng đã nêu.

## 16. Các ca ngắn độc lập

### Ca A: Bản mới không có trên B sau lỗi nguồn

A thấy 3.1-1ubuntu1.1; B chỉ thấy 3.1-1ubuntu1. Cùng cấu hình nguồn, nhưng B báo không tải được chỉ mục noble-updates và dùng lại dữ liệu cũ.

**Câu hỏi:** Có đủ bằng chứng nói B bị hold không? Dòng Candidate của B có chứng minh không còn cập nhật ở nguồn không?

**Tự đối chiếu:** Chưa. B đang dùng dữ liệu chưa được xác minh mới. Xử lý lỗi cập nhật chỉ mục liên quan rồi khảo sát lại; không bắt đầu bằng bỏ hold hoặc đổi pin.

### Ca B: Cùng candidate, khác hold

Hai máy cùng candidate 3.1-1ubuntu1.1 và cùng installed 3.1-1ubuntu1. Trên B có hold cho package mục tiêu; kế hoạch upgrade giữ nó lại.

**Câu hỏi:** Có mâu thuẫn giữa candidate mới và việc không nâng trên B không?

**Tự đối chiếu:** Không. Policy lựa chọn version và việc áp dụng giao dịch là hai lớp. Điều tra lý do hold trước khi đề xuất thay đổi, không sửa cách đọc Candidate.

### Ca C: Cùng dữ liệu, khác nhóm phasing

Hai máy cùng chỉ mục và policy quản trị, đều thấy metadata một cập nhật thông thường có phasing. APT trên từng máy đưa ra kết quả đủ điều kiện khác nhau; kế hoạch upgrade trên B hoãn package đó. Không có hold hoặc lỗi dependency liên quan.

**Câu hỏi:** Có nên đổi machine-id B hoặc tắt phasing để bằng A không?

**Tự đối chiếu:** Không dùng các thay đổi ấy làm cách sửa hiện tượng bình thường. Xác nhận policy mong muốn và lập mốc xem lại. Không suy phần trăm phasing thành tỷ lệ package đã được cài trên hai máy.

### Ca D: Version upstream thấp hơn nhưng epoch cao

A có candidate 1:2.0-1ubuntu1, B có 3.0-1ubuntu1 từ nguồn khác. Bạn được yêu cầu chỉ so thứ tự version, chưa quyết định nguồn nào phù hợp.

**Câu hỏi:** Version nào có thứ tự cao hơn theo dpkg? Kết quả đó có đủ để quyết định cập nhật không?

**Tự đối chiếu:** Bản có epoch 1 có thứ tự cao hơn. Nhưng nguồn, hỗ trợ, dependency và mục tiêu vẫn phải được đánh giá; thứ tự version không thay thế chính sách.

### Ca E: Installed chỉ còn dòng status

A đang cài một version cao hơn mọi version của nguồn hiện bật; bản ấy chỉ có dòng /var/lib/dpkg/status. B chưa từng cài bản này.

**Câu hỏi:** Có thể coi dòng status là nguồn để B tải về không?

**Tự đối chiếu:** Không. Cần xác định nguồn gốc và khả năng có lại artifact hợp lệ. Không copy status hoặc file chương trình rời từ A sang B để giả lập cài package.

### Ca F: Cùng version, khác nguồn

A và B có cùng Candidate, nhưng A lấy từ archive được tổ chức chấp nhận, B thấy nó từ kho cá nhân chưa được xác minh.

**Câu hỏi:** Bảng version bằng nhau đã đủ cho một quyết định áp dụng đồng loạt chưa?

**Tự đối chiếu:** Chưa. Cần làm rõ nguồn và đường bảo trì. Chuỗi version giống nhau không chứng minh nguồn có cùng mức tin cậy hoặc artifact trùng nhau.

### Ca G: Một máy arm64, một máy amd64

Hai máy cùng series, nhưng package trên A là amd64 và B là arm64. Có chênh lệch version trong policy.

**Câu hỏi:** Có thể quy ngay cho mirror chậm không?

**Tự đối chiếu:** Không. Phải ghi rõ hai đối tượng kiến trúc, kiểm tra bản build/khả năng cung cấp và chỉ mục tương ứng trước. “Cùng Ubuntu” chưa đưa chúng về cùng đối tượng package.

### Ca H: Kế hoạch muốn gỡ ứng dụng cần giữ

Cùng ứng viên mục tiêu nhưng mô phỏng trên B định gỡ lab-web mà nhóm vận hành vẫn cần.

**Câu hỏi:** Có nên chuyển sang full-upgrade hoặc thêm -y để cập nhật hết không?

**Tự đối chiếu:** Dừng đánh giá. Xác định dependency/conflict và mục tiêu giữ ứng dụng. Một solver có thể đạt trạng thái package hợp lệ nhưng không đạt mục tiêu chức năng của bạn.

## 17. Mẫu quyết định có thể kiểm chứng

Một biên bản ngắn nên nối đủ từ dữ kiện tới hành động:

| Phần | Nội dung cần có |
|---|---|
| Phạm vi | Hai máy nào theo nhãn, series, package, kiến trúc |
| Mốc dữ liệu | Thời điểm policy và trạng thái lấy chỉ mục liên quan |
| So sánh | Installed, candidate, version table và nguồn/priority |
| Nguyên nhân | Bằng chứng giải thích chênh lệch, giả thuyết còn mở |
| Kế hoạch | Cùng lệnh mô phỏng và các khác biệt quan trọng |
| Quyết định | Cập nhật, đợi, sửa điều kiện hoặc cần thêm dữ kiện |
| Kiểm chứng | State/version, dependency và chức năng cần kiểm tra |
| Mốc xem lại | Khi nào hoặc điều kiện nào đánh giá tiếp |

Ví dụ:

```text
Quyết định: chưa cập nhật B.
Lý do: candidate B giữ ở version cũ bởi pin đã xác định,
pin được tạo vì plugin; chưa có bằng chứng plugin đã tương thích.
Không có lỗi lấy chỉ mục hoặc thiếu version mới trong cache của B.
Bước tiếp theo: xác minh plugin và quyết định policy,
sau đó lấy lại policy và mô phỏng cùng thao tác trước đợt bảo trì.
```

Không viết “B lạc hậu” hoặc “A đúng” thay cho nguyên nhân cụ thể. Cũng không để một quyết định đợi vô thời hạn mà không có mốc xem lại.

## 18. Câu hỏi tự kiểm tra

1. Vì sao cùng VERSION_ID không bảo đảm cùng Candidate?
2. Dấu *** và dòng /var/lib/dpkg/status nói gì, và không nói gì?
3. Khi version mới không có trong bảng của B, cần kiểm tra lớp nào trước?
4. Khi version mới có trên cả hai nhưng ứng viên khác, cần ưu tiên dữ kiện nào?
5. Vì sao hold có thể làm khác kế hoạch dù Candidate giống nhau?
6. Vì sao cùng chỉ mục vẫn có thể khác kết quả vì phasing?
7. Vì sao không so version bằng phép so sánh chuỗi thông thường?
8. Vì sao cùng Candidate chưa bảo đảm cùng dependency plan?
9. Vì sao apt-get upgrade và apt upgrade không được mặc định xem là cùng yêu cầu?
10. Những dữ kiện nào còn thiếu sau một lần mô phỏng thành công để quyết định cập nhật máy chủ?

Mục tiêu của phép so sánh là hiểu **hai máy đang dựa trên dữ liệu và chính sách nào**, rồi chọn thay đổi phù hợp. Bảng version bằng nhau chỉ là một kết quả có thể có; quyết định đúng cần giữ cả tính nhất quán package và chức năng mà hệ thống phải phục vụ.
