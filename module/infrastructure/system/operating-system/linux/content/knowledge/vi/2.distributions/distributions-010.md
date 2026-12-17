# Đối chiếu tên gói và cách tra cứu phụ thuộc bằng apk trên Alpine, pacman trên Arch và Zypper trên openSUSE

Một hướng dẫn Ubuntu yêu cầu cài `zlib1g-dev` không có nghĩa Alpine, Arch hoặc openSUSE cũng dùng tên đó. Khi chuyển một quy trình sang bản phân phối khác, cần giữ lại yêu cầu chức năng rồi tra lại gói, nội dung và quan hệ phụ thuộc trên hệ thống đích. Thay tên trình quản lý gói trong một dòng lệnh thường chưa đủ.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành chính để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Bản phân phối**, mở rộng cách đọc hệ sinh thái gói sang Alpine, Arch và openSUSE để giúp bạn hiểu những gì có thể đối chiếu với APT, những gì phải kiểm chứng lại trước khi cài phần mềm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Tìm tên gói theo chức năng thay vì dịch tên theo một công thức cố định.
- Phân biệt dữ liệu gói đã cài với dữ liệu kho.
- Tra phụ thuộc thuận, phụ thuộc ngược và năng lực mà gói cung cấp.
- Đọc các truy vấn phổ biến của apk, pacman và Zypper.
- Giải thích vì sao danh sách phụ thuộc không đồng nghĩa kế hoạch cài đặt hoặc gỡ bỏ.
- Ghi lại một kết quả đối chiếu đủ rõ để dùng cho công việc quản trị.

Bài tập tập trung vào tra cứu. Không yêu cầu cài thêm ba trình quản lý gói vào Ubuntu và không yêu cầu thay đổi các gói hệ thống để thử lệnh.

## 2. Trước hết cần biết mình đang tìm điều gì

Cùng một phần mềm có thể được chia thành nhiều gói: tệp thực thi, thư viện chạy, header để biên dịch, tài liệu, tiện ích bổ sung hoặc thành phần tích hợp dịch vụ. Tên của dự án nguồn không nhất thiết là tên gói nhị phân chứa tệp bạn cần.

Ví dụ, yêu cầu “cần zlib” còn thiếu mục đích:

- Chạy một ứng dụng đã được biên dịch và cần thư viện dùng chung?
- Biên dịch mã C cần header `zlib.h`?
- Cần tệp metadata cho công cụ khám phá thư viện khi xây dựng?
- Cần một tiện ích dòng lệnh thuộc dự án khác sử dụng zlib?

Các mục đích này có thể dẫn tới những gói khác nhau. Một kết quả tìm kiếm trùng tên không chứng minh nó chứa đúng thành phần cần dùng.

### Tên lệnh, tên tệp, tên gói và capability

| Khái niệm | Ví dụ minh họa | Điều cần nhớ |
|---|---|---|
| Tên dự án | zlib | Là tên phần mềm nguồn, chưa chắc là tên gói cần cài |
| Tên tệp | `zlib.h` | Có thể tìm gói sở hữu hoặc cung cấp tệp |
| Tên gói | `zlib-dev` | Do bản phân phối quyết định cách đóng gói |
| Capability hoặc provide | Một biểu thức về thư viện hay tính năng được cung cấp | Có thể được thỏa mãn bởi một gói không trùng tên biểu thức |
| Ràng buộc phiên bản | Một yêu cầu bằng, lớn hơn hoặc nhỏ hơn phiên bản nào đó | Phải diễn giải theo quy tắc của trình quản lý gói |

Do đó, “tìm gói theo tên” và “tìm thứ cung cấp một yêu cầu” là hai truy vấn khác nhau. Cần chọn đúng kiểu truy vấn trước khi đọc kết quả.

## 3. Phân biệt phụ thuộc thuận và phụ thuộc ngược

Giả sử có quan hệ giả định:

```text
ứng-dụng-A ----cần----> thư-viện-X ----cần----> thư-viện-Y
ứng-dụng-B ----cần----> thư-viện-X
```

- Từ ứng-dụng-A nhìn về thư-viện-X là **phụ thuộc thuận**: A cần gì?
- Từ thư-viện-X nhìn về A và B là **phụ thuộc ngược**: ai cần X?
- Y là phụ thuộc gián tiếp của A trong sơ đồ này.

Một truy vấn có thể chỉ trả quan hệ trực tiếp, hoặc có thể duyệt thành cây. Phải đọc hành vi của công cụ; không tự coi mọi danh sách là toàn bộ chuỗi quan hệ.

Cũng cần phân biệt phụ thuộc bắt buộc với gợi ý, khuyến nghị hoặc thành phần tùy chọn. Mỗi hệ sinh thái có mô hình metadata riêng. Không nên gộp tất cả field thành “những gói chắc chắn sẽ được cài”.

### Giới hạn của kết quả

Các quan hệ trong metadata không nhìn thấy mọi cách ứng dụng sử dụng phần mềm. Một chương trình được biên dịch thủ công có thể cần thư viện nhưng không được khai báo trong cơ sở dữ liệu gói. Một script nội bộ có thể gọi một tiện ích mà không có gói đại diện cho script đó.

Vì thế, kết quả phụ thuộc ngược rỗng chỉ là một bằng chứng trong phạm vi truy vấn. Nó không tự cho phép kết luận “gỡ gói này chắc chắn không ảnh hưởng gì”.

## 4. Xác định phạm vi dữ liệu trước khi đối chiếu

Có hai nguồn dữ liệu thường gặp:

1. **Cơ sở dữ liệu cục bộ:** các gói đã cài trên máy.
2. **Metadata kho:** các gói có thể tìm thấy từ những kho đang cấu hình, theo dữ liệu đã tải.

Hai nguồn có thể khác về phiên bản hoặc độ đầy đủ. Một gói đang cài có thể không còn xuất hiện trong kho hiện tại. Một gói có trong kho chưa chắc đã cài. Tìm thấy mô tả trên web cũng không chứng minh kho tương ứng đã được bật trên máy.

Bất cứ kết quả nào dùng trong hồ sơ quản trị cũng nên kèm:

- Bản phân phối, bản phát hành hoặc nhánh.
- Kiến trúc máy hoặc kiến trúc gói phù hợp.
- Kho và phiên bản gói được quan sát.
- Truy vấn dùng dữ liệu đã cài hay dữ liệu kho.
- Ngày kiểm tra và tình trạng mới cũ của metadata nếu biết.

Làm mới metadata là một thao tác khác với cài gói, nhưng nó vẫn thay đổi dữ liệu cache của công cụ và có thể dùng mạng. Bài này dùng dữ liệu đã có; nếu thiếu hoặc cũ, hãy ghi nhận giới hạn và làm theo quy trình cập nhật của môi trường thực hành khi được yêu cầu.

## 5. Tra cứu bằng apk trên Alpine

`apk` là trình quản lý gói của Alpine. Công cụ tìm trong các kho được cấu hình; thông tin gói chưa cài có thể ít hơn thông tin gói đã cài. Trước khi áp dụng ví dụ, đọc trợ giúp của phiên bản đang có. [Tài liệu apk của Alpine](https://docs.alpinelinux.org/user-handbook/0.1a/Working/apk.html).

```sh
apk --version
apk search --help
apk info --help
apk search zlib
apk search -e zlib-dev
```

Tìm rộng giúp phát hiện các gói liên quan; `-e` giới hạn tên khớp chính xác theo cách công cụ hỗ trợ. Nếu cần tìm cả mô tả, xem tùy chọn `--description` của `apk search` thay vì mặc định mọi trường đều được tìm.

Các truy vấn thông tin thường dùng:

```sh
apk info --depends zlib-dev
apk info --provides zlib-dev
apk info --rdepends zlib
```

`--depends` hỏi gói cần gì; `--provides` hỏi gói cung cấp gì; `--rdepends` hỏi chiều ngược. Cần đọc phạm vi dữ liệu của phiên bản apk đang dùng, đặc biệt khi gói chưa được cài. [Tài liệu apk-info](https://github.com/alpinelinux/apk-tools/blob/master/doc/apk-info.8.scd).

Nếu một tệp đã tồn tại trên máy, có thể hỏi gói sở hữu bằng:

```sh
apk info --who-owns /usr/include/zlib.h
```

Đây là truy vấn sở hữu tệp trong trạng thái đã cài, không phải lệnh tải tệp từ kho. Nếu tệp chưa có, chuyển sang thông tin nội dung gói của đúng nhánh và kiến trúc trên trang tra cứu gói, thay vì lấy lỗi “không tìm thấy” làm bằng chứng rằng Alpine không cung cấp header đó.

### Cách ghi nhận kết quả apk

Ví dụ về một ghi nhận đúng cấu trúc:

```text
Mục tiêu: tìm header zlib.h để biên dịch ứng dụng.
Môi trường: điền nhánh Alpine và kiến trúc thực tế.
Ứng viên: zlib-dev.
Bằng chứng: mô tả/nội dung gói ở đúng kho; kết quả truy vấn phụ thuộc.
Trạng thái đã cài: ghi riêng, chưa suy từ kết quả search.
Giới hạn: metadata hoặc phạm vi truy vấn nào chưa được xác minh.
```

Không cần ép đầu ra thành một đáp án cố định. Phiên bản gói và quan hệ cụ thể có thể thay đổi theo nhánh Alpine.

## 6. Tra cứu bằng pacman trên Arch

Với pacman, cần nhận ra thao tác ở đầu tùy chọn. Nhóm `-Q` truy vấn gói cục bộ; nhóm `-S` làm việc với cơ sở dữ liệu đồng bộ và các thao tác liên quan đến kho. Các cờ kết hợp xác định hành vi cụ thể. [Tài liệu pacman](https://pacman.archlinux.page/pacman.8.html).

```sh
pacman -Ss zlib
pacman -Si zlib
pacman -Qs zlib
pacman -Qi zlib
```

- `-Ss`: tìm trong dữ liệu kho đồng bộ hiện có.
- `-Si`: xem thông tin một gói theo dữ liệu kho.
- `-Qs`: tìm trong các gói đã cài.
- `-Qi`: xem thông tin gói đã cài.

Đọc các field về phụ thuộc, tùy chọn và những gói cần nó trong ngữ cảnh nguồn dữ liệu đã chọn. Nếu cần tìm gói sở hữu một tệp đã có:

```sh
pacman -Qo /usr/include/zlib.h
```

Các ví dụ chỉ truy vấn. Không đổi thành `pacman -S zlib` khi mục tiêu chỉ là xem metadata: thiếu chữ `i` làm thay đổi bản chất thao tác sang yêu cầu cài đặt.

### Dùng pactree khi cần nhìn quan hệ thành cây

Nếu tiện ích `pactree` đã có trong môi trường:

```sh
pactree -d 1 zlib
pactree -r -d 1 zlib
pactree -s -d 1 zlib
```

Mặc định, `pactree` đọc dữ liệu gói cục bộ. `-r` đảo chiều quan hệ; `-s` dùng cơ sở dữ liệu đồng bộ; `-d 1` giới hạn đến mức phụ thuộc trực tiếp. `pactree` thuộc bộ công cụ pacman-contrib, nên không mặc định nó có trên mọi ảnh Arch. [Tài liệu pactree](https://man.archlinux.org/man/pactree.8.en).

Một cây giúp thấy chuỗi quan hệ nhưng không phải bản mô phỏng giao dịch. Đặc biệt, cây ngược từ dữ liệu kho và cây ngược của gói đã cài trả lời hai câu hỏi khác nhau về phạm vi ảnh hưởng.

Nếu `pactree` chưa có, vẫn có thể học phần đọc metadata bằng pacman mà không cài thêm tiện ích. Ghi rõ giới hạn thay vì tạo thay đổi không cần thiết cho bài tập.

## 7. Tra cứu bằng Zypper trên openSUSE

Zypper truy vấn metadata gói và hỗ trợ tìm theo tên, mô tả hoặc quan hệ. Các ví dụ dùng tùy chọn toàn cục `--no-refresh` để đọc cache hiện có; nếu cache thiếu hoặc cũ, kết quả cần được ghi nhận theo giới hạn đó. [Tài liệu Zypper](https://manpages.opensuse.org/Tumbleweed/zypper/zypper.8.en.html).

```sh
zypper --no-refresh search zlib
zypper --no-refresh search --match-exact zlib-devel
zypper --no-refresh info --requires zlib-devel
zypper --no-refresh info --provides zlib-devel
```

`info --requires` trình bày các yêu cầu của gói; `info --provides` trình bày những capability nó cung cấp. Các biểu thức về thư viện hoặc ABI không nhất thiết là tên gói có thể đưa nguyên vào một công cụ khác.

Tìm theo chiều ngược là một truy vấn khác:

```sh
zypper --no-refresh search --requires --match-exact 'CAPABILITY'
```

Thay `CAPABILITY` bằng yêu cầu cần khảo sát, sao chép chính xác từ metadata phù hợp. Câu lệnh trên hỏi gói nào khai báo cần capability đó; nó không liệt kê những thứ gói có tên tương tự đang cần.

Một số phiên bản có `search --requires-pkg`, giúp tìm những gói cần các provide của gói được chỉ định. Kiểm tra `zypper help search` trước khi dùng tùy chọn theo phiên bản. Không coi một truy vấn theo chuỗi tên gói là tương đương việc xét mọi capability mà gói cung cấp.

### Phân biệt trạng thái cài và phiên bản ứng viên

```sh
zypper --no-refresh search --installed-only --match-exact zlib-devel
zypper --no-refresh search --details --match-exact zlib-devel
```

Đọc cột trạng thái, phiên bản, kiến trúc và kho. Thông tin từ `info` mặc định có thể mô tả gói khả dụng được chọn theo quy tắc công cụ, vì vậy không dùng nó một mình để khẳng định phiên bản đang cài.

Zypper phối hợp với cơ sở dữ liệu RPM. Khi câu hỏi cần metadata chính xác của gói đã cài, có thể dùng truy vấn RPM bổ trợ:

```sh
rpm -q zlib-devel
rpm -q --requires zlib-devel
rpm -q --provides zlib-devel
rpm -qf /usr/include/zlib.h
```

Các lệnh trên đọc trạng thái gói đã cài hoặc tệp đã có. Chúng bổ sung cho việc tra kho bằng Zypper. [Công cụ quản lý phần mềm trên openSUSE Leap](https://doc.opensuse.org/documentation/leap/reference/html/book-reference/cha-sw-cl.html).

## 8. Bảng đối chiếu thao tác tra cứu

Bảng tóm tắt những truy vấn đã giải thích ở trên; không phải bảng chuyển đổi cài đặt tự động.

| Mục tiêu | Alpine | Arch | openSUSE |
|---|---|---|---|
| Tìm ứng viên theo tên | `apk search TÊN` | `pacman -Ss TÊN` | `zypper search TÊN` |
| Đọc thông tin ứng viên | `apk info TÊN` trong phạm vi dữ liệu có sẵn | `pacman -Si TÊN` | `zypper info TÊN` |
| Đọc phụ thuộc thuận | `apk info --depends TÊN` | Field phụ thuộc trong `-Si` hoặc `-Qi` | `zypper info --requires TÊN` |
| Cây phụ thuộc cục bộ | Tùy công cụ và phiên bản bổ trợ | `pactree TÊN` nếu đã có | Đọc metadata và dùng công cụ phù hợp cho mục tiêu |
| Sở hữu tệp đã cài | `apk info --who-owns /đường/dẫn` | `pacman -Qo /đường/dẫn` | `rpm -qf /đường/dẫn` |
| Phụ thuộc ngược | `apk info --rdepends TÊN`, kiểm tra phạm vi | `pactree -r TÊN`, mặc định cục bộ | `zypper search --requires` theo capability |

Trong lệnh thật, thay các chỗ như `TÊN` và `/đường/dẫn` bằng giá trị đã xác định. Không sao chép nguyên các ký hiệu minh họa rồi diễn giải thông báo lỗi như một vấn đề của kho phần mềm.

Với Zypper, có thể giữ `--no-refresh` như các ví dụ ở phần trước khi bài tập chỉ dùng cache đã có. Với mọi công cụ, việc tìm không có kết quả cần được đọc cùng tình trạng metadata và danh sách kho.

## 9. Ví dụ đối chiếu tên gói: header zlib

Giả sử yêu cầu là biên dịch một chương trình cần `zlib.h`. Tên gói ứng viên thường gặp không giống nhau:

| Môi trường | Gói ứng viên cần khảo sát |
|---|---|
| Ubuntu | `zlib1g-dev` |
| Alpine | `zlib-dev` |
| Arch | `zlib` |
| openSUSE | `zlib-devel` |

Ubuntu cung cấp gói phát triển `zlib1g-dev`; Alpine cung cấp `zlib-dev`; danh sách nội dung gói `zlib` của Arch có header `zlib.h`. Các ví dụ cần được kiểm tra lại trên đúng nhánh và kiến trúc của máy học. [Gói Ubuntu](https://packages.ubuntu.com/noble/zlib1g-dev), [gói Alpine](https://pkgs.alpinelinux.org/package/edge/main/x86_64/zlib-dev), [nội dung gói Arch](https://archlinux.org/packages/core/x86_64/zlib/files/).

Ở openSUSE, hãy xác nhận ứng viên `zlib-devel` bằng mô tả và danh sách tệp của kho đã chọn. Nếu kho cung cấp một gói thay thế tương thích với capability tương ứng, cần xem nó là lựa chọn nào và vì sao được đề xuất; đừng ép phải có một tên đã ghi trong bảng.

Điều rút ra không phải công thức “đổi `-dev` thành `-devel`”. Một số bản phân phối tách header, một số gói có thể gộp thành phần khác nhau, và tên thư viện chạy cũng có thể thay đổi theo ABI. Cần dùng chức năng và tệp làm bằng chứng.

### Từ lỗi build đến câu hỏi tra gói

Nếu quá trình biên dịch báo không tìm thấy `zlib.h`, có thể đặt các câu hỏi:

1. Môi trường đang build thuộc bản phân phối nào, phiên bản và kiến trúc nào?
2. Header có trên hệ thống không, và nếu có thì nằm ở đâu?
3. Gói nào chứa header trong đúng môi trường đó?
4. Công cụ build có đang tìm đúng đường dẫn không?
5. Bản phát triển và thư viện chạy có đáp ứng yêu cầu phiên bản của ứng dụng không?

Lỗi thiếu header gợi ý một nhánh điều tra, chưa chứng minh chỉ cần cài một gói là mọi lỗi build sẽ hết. Cấu hình đường dẫn và yêu cầu riêng của dự án vẫn cần được xem xét.

## 10. Quy trình đối chiếu một hướng dẫn Ubuntu

Giả sử bạn nhận một danh sách gói từ hướng dẫn Ubuntu và cần áp dụng trên một máy Alpine, Arch hoặc openSUSE:

1. Ghi chức năng của từng gói trong hướng dẫn gốc.
2. Nhận diện môi trường đích trước khi chọn công cụ.
3. Tìm ứng viên theo tên dự án, mô tả hoặc tệp cần thiết.
4. Xác nhận nội dung gói, kiến trúc và nguồn cung cấp.
5. Đọc phụ thuộc thuận để hiểu yêu cầu và các giới hạn phiên bản.
6. Nếu có ý định thay hoặc gỡ gói, tra cả quan hệ ngược trong trạng thái đã cài.
7. Tách kết quả metadata khỏi kế hoạch thay đổi do bộ giải phụ thuộc đề xuất.
8. Ghi lại điều chưa xác minh trước khi thực hiện thay đổi.

Một danh sách yêu cầu có cùng tên trên hai hệ thống vẫn có thể dẫn đến tập phụ thuộc khác nhau. Môi trường xây dựng, thư viện nền và chính sách đóng gói là những phần của hệ thống đích, không được chuyển nguyên từ bản nguồn bằng việc sao chép tên.

Trong module này, APT và Snap vẫn là công cụ thực hành chính trên Ubuntu. Việc học cách đối chiếu giúp bạn nhận ra bản chất công việc: tìm phần mềm đúng nguồn, hiểu quan hệ và duy trì trạng thái gói nhất quán.

## 11. Thực hành tra cứu theo nhánh môi trường

Chọn đúng một nhánh tương ứng với môi trường bạn đã có. Nếu chỉ có Ubuntu, có thể làm phần phân tích từ các trang gói và tài liệu đã dẫn; không cần cài một trình quản lý gói khác để cố tạo môi trường tương đương.

### Nhánh Alpine

Tìm ứng viên cho header zlib, đọc yêu cầu của nó và khảo sát gói thư viện chạy liên quan. Ghi rõ phiên bản apk và metadata được dùng. Nếu hỏi sở hữu tệp, chỉ làm với tệp đã tồn tại.

### Nhánh Arch

So sánh `pacman -Si zlib` với `pacman -Qi zlib`. Nếu gói chưa cài, giải thích vì sao hai kết quả khác nhau. Nếu đã có `pactree`, dùng giới hạn một mức để vẽ chiều thuận và chiều ngược.

### Nhánh openSUSE

Dùng `search`, `info --requires` và `info --provides` để khảo sát `zlib-devel` hoặc ứng viên kho của bạn cung cấp. Chọn một capability đã đọc được để tìm chiều ngược. Ghi rõ bạn tìm trong kho hay muốn kiểm tra gói đã cài.

### Mẫu báo cáo thực hành

| Nội dung | Kết quả |
|---|---|
| Chức năng cần đáp ứng | Header zlib phục vụ build, hoặc mục tiêu khác đã ghi rõ |
| Bản phân phối, phiên bản, kiến trúc | ... |
| Công cụ và phiên bản | ... |
| Gói ứng viên | ... |
| Nguồn bằng chứng về tệp hoặc chức năng | ... |
| Phụ thuộc trực tiếp cần chú ý | ... |
| Kết quả chiều ngược và phạm vi | ... |
| Điều chưa thể kết luận | ... |

Không chép toàn bộ danh sách dài nếu chỉ cần phân tích một quan hệ. Chọn vài mục đủ giải thích và giữ nguyên biểu thức capability hoặc ràng buộc phiên bản đang được phân tích.

## 12. Tình huống tự đối chiếu

### Đề bài

Một kỹ sư chuyển quy trình build từ Ubuntu sang một môi trường khác. Hướng dẫn gốc có `zlib1g-dev`. Kỹ sư gặp ba nhận xét:

1. “Tìm không có `zlib1g-dev`, vậy bản phân phối đích không hỗ trợ zlib.”
2. “`pacman -Si` cho biết gói có phụ thuộc này, nên máy chắc chắn đã cài phụ thuộc đó.”
3. “Truy vấn ngược không có kết quả, nên có thể gỡ thư viện ngay.”

Hãy giải thích điều sai hoặc chưa đủ bằng chứng trong từng nhận xét và nêu bước kiểm tra tiếp theo.

### Tự đối chiếu

1. Tên gói khác nhau giữa các hệ sinh thái. Cần tìm theo chức năng, header hoặc metadata của zlib và kiểm tra đúng kho, nhánh, kiến trúc.
2. `-Si` đọc dữ liệu kho, không chứng minh trạng thái đã cài. Cần đối chiếu cơ sở dữ liệu cục bộ và phiên bản liên quan, chẳng hạn bằng `-Qi` cho gói cụ thể.
3. Chưa đủ cơ sở. Cần xác nhận phạm vi truy vấn, capability được xét, phụ thuộc trực tiếp hoặc gián tiếp và những ứng dụng ngoài quản lý gói. Kế hoạch gỡ bỏ còn phải được đánh giá trong bối cảnh công việc thực tế.

## 13. Những thói quen cần giữ

Luôn gắn kết quả với đúng câu hỏi: gói có thể cài, gói đã cài, gói chứa tệp, gói cần một capability hay những gì đang phụ thuộc vào gói đó. Hãy đọc tên thao tác và tùy chọn trước khi nhấn Enter, vì chỉ khác một cờ có thể chuyển từ truy vấn sang thay đổi hệ thống.

Việc đối chiếu tốt được xây dựng từ chức năng, nội dung và quan hệ đã kiểm chứng. Tên gói chỉ là một phần của bằng chứng, còn bộ giải phụ thuộc và quy trình kiểm tra sau thay đổi mới giúp duy trì hệ thống có thể quản trị lâu dài.