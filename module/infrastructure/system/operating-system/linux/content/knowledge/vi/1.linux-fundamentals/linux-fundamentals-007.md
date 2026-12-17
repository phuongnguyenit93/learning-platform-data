# Tài liệu man, info, trợ giúp lệnh và tài liệu Ubuntu

Quản trị Linux không đòi hỏi ghi nhớ mọi tùy chọn. Kỹ năng quan trọng hơn là biết cần tra ở đâu, đọc cú pháp như thế nào và đối chiếu tài liệu với hệ thống đang sử dụng. Một dòng lệnh tìm thấy trên Internet chỉ hữu ích khi bạn hiểu tác dụng, điều kiện áp dụng và cách xác nhận kết quả của nó.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc phần **Tổng quan Linux**, hướng dẫn sử dụng tài liệu cục bộ và tài liệu Ubuntu trước khi thực hiện những công việc như cài gói bằng APT hoặc Snap, sửa mạng bằng Netplan, quản lý nhân và nâng cấp bản LTS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn đúng nguồn tra cứu cho cú pháp lệnh, định dạng tệp cấu hình hoặc quy trình quản trị.
- Đọc một trang `man`, tìm trong nội dung và phân biệt các section.
- Phân biệt trợ giúp của lệnh bên ngoài với trợ giúp cho lệnh nội tại của Bash.
- Giải thích khi nào tài liệu `info` hữu ích hơn một phần trợ giúp ngắn.
- Kiểm tra phiên bản và phạm vi áp dụng trước khi dùng hướng dẫn Ubuntu.
- Xây dựng một quy trình tra cứu có thể lặp lại khi gặp lệnh hoặc lỗi chưa biết.

## 2. Chọn nguồn theo câu hỏi

Không có một nguồn duy nhất trả lời tốt mọi loại câu hỏi. Hãy bắt đầu từ câu hỏi cụ thể thay vì tìm kiếm một chủ đề quá rộng.

| Câu hỏi | Nguồn bắt đầu phù hợp | Điều cần lưu ý |
|---|---|---|
| Lệnh này nhận những tùy chọn nào? | `--help` nếu lệnh hỗ trợ, sau đó `man` | Không phải mọi lệnh đều hỗ trợ `--help` |
| Lệnh nội tại của Bash hoạt động ra sao? | `help` của Bash | Chương trình bên ngoài cùng tên có thể có hành vi khác |
| Một tùy chọn có ý nghĩa và tương tác gì? | Trang `man` hoặc tài liệu chi tiết của chương trình | Đọc cả ghi chú, giới hạn và trạng thái thoát |
| Tôi biết chức năng nhưng chưa biết tên lệnh | `apropos`, tương đương `man -k` trên hệ thống dùng man-db | Kết quả phụ thuộc cơ sở dữ liệu tài liệu đã có |
| Tệp cấu hình có cú pháp gì? | Trang `man` section 5 hoặc tài liệu cấu hình của phần mềm | Cần đúng phần mềm và phiên bản |
| Muốn học một công cụ GNU theo mạch giải thích | `info` nếu tài liệu đã được cài | Không phải phần mềm nào cũng cung cấp tài liệu Info |
| Cần quy trình triển khai trên Ubuntu | Tài liệu Ubuntu phù hợp sản phẩm và bản phát hành | Phân biệt Desktop, Server và bối cảnh triển khai |
| Cần hiểu một lỗi trong môi trường cụ thể | Thông báo lỗi, tài liệu chính thức và bằng chứng hệ thống | Một cách sửa từ diễn đàn có thể không phù hợp máy của bạn |

Tài liệu ngắn giúp tìm nhanh; tài liệu dài giúp hiểu điều kiện và hệ quả. Khi một thao tác có thể làm mất kết nối hoặc thay đổi dữ liệu, phần cú pháp thường chưa đủ để quyết định cách thực hiện.

## 3. Tra cứu bằng man

### 3.1. Mở và đọc một trang hướng dẫn

`man` hiển thị các trang hướng dẫn đã được hệ thống cài đặt hoặc tìm thấy theo cấu hình tìm kiếm của nó. Ví dụ:

```bash
man ls
```

Một trang thường có những mục sau, tùy chương trình:

| Mục | Nội dung cần tìm |
|---|---|
| `NAME` | Tên và mô tả ngắn |
| `SYNOPSIS` | Dạng cú pháp |
| `DESCRIPTION` | Hành vi và ý nghĩa của các tùy chọn |
| `OPTIONS` | Tùy chọn, nếu tác giả tách thành mục riêng |
| `EXIT STATUS` | Ý nghĩa mã thoát |
| `FILES` | Các tệp liên quan |
| `ENVIRONMENT` | Biến môi trường ảnh hưởng hành vi |
| `EXAMPLES` | Ví dụ sử dụng, nếu có |
| `SEE ALSO` | Những trang hoặc nguồn liên quan |

Không phải trang nào cũng có đủ các mục. Đọc từ đầu đến cuối có thể hữu ích khi học công cụ mới; khi đang xử lý một câu hỏi cụ thể, hãy tìm mục liên quan rồi đọc thêm phần ngữ cảnh xung quanh.

### 3.2. Di chuyển và tìm kiếm

`man` thường hiển thị nội dung qua một chương trình phân trang. Nếu chương trình đó là `less`, các phím thường dùng là:

- `Space`: tiến một màn hình.
- `b`: lùi một màn hình.
- `/` rồi nhập từ khóa và nhấn Enter: tìm theo hướng tiến.
- `n`: tới kết quả tìm tiếp theo; `N`: tới kết quả theo hướng ngược lại.
- `q`: thoát khỏi trình phân trang.

Ví dụ, trong `man ls`, nhập `/human-readable` để tìm phần mô tả tùy chọn định dạng dung lượng dễ đọc. Sau khi đến vị trí tìm thấy, cần kiểm tra bạn đang đọc đúng mục tùy chọn chứ không chỉ một câu nhắc đến nó.

Các phím có thể khác nếu máy được cấu hình dùng trình phân trang khác. Khi chưa rõ, kiểm tra phần trợ giúp của trình phân trang đang chạy.

### 3.3. Section giúp phân biệt các tài liệu cùng tên

Trong ký hiệu `passwd(5)`, số `5` là section của tài liệu, không phải phiên bản của chương trình. Trên hệ thống có bộ trang hướng dẫn tương ứng, một số section thường gặp là:

| Section | Loại nội dung thường gặp | Ví dụ về cách tra |
|---|---|---|
| 1 | Lệnh người dùng | `man 1 passwd` |
| 2 | Lời gọi hệ thống | `man 2 open` |
| 3 | Hàm thư viện | Tra cứu hàm thuộc thư viện tương ứng |
| 4 | Giao diện hoặc tệp thiết bị | Tra theo thiết bị hoặc giao diện cần tìm |
| 5 | Định dạng tệp và tệp cấu hình | `man 5 passwd` |
| 7 | Tổng quan, quy ước, giao thức hoặc khái niệm | Tra theo chủ đề |
| 8 | Lệnh quản trị hệ thống | Tra theo công cụ quản trị |

Không phải mọi section hoặc trang ví dụ đều được cài sẵn. Đặc biệt, tài liệu phục vụ lập trình có thể cần các gói tài liệu riêng.

Hai trang sau phục vụ hai mục đích khác nhau:

```bash
man 1 passwd
man 5 passwd
```

Trang thứ nhất nói về lệnh thay đổi mật khẩu. Trang thứ hai giải thích định dạng tệp thông tin tài khoản có tên `passwd`. Nếu mục tiêu là hiểu một trường trong `/etc/passwd`, chỉ đọc trang của lệnh `passwd` sẽ không trả lời đúng câu hỏi.

Số section cũng không đồng nghĩa mức quyền cần có để đọc tài liệu. Người dùng thông thường có thể đọc trang hướng dẫn cho công cụ quản trị dù không có quyền thực hiện mọi thao tác mà công cụ hỗ trợ.

### 3.4. Tìm khi chưa biết tên chính xác

Trên hệ thống dùng man-db, có thể thử:

```bash
apropos password
man -k password
whatis ls
man -f ls
```

`apropos` và `man -k` tìm theo tên cùng mô tả ngắn trong cơ sở dữ liệu tài liệu. `whatis` và `man -f` chủ yếu dùng để xem mô tả ngắn của tên đã biết.

Kết quả có thể chứa nhiều mục không liên quan trực tiếp. Hãy đọc cả tên và section trước khi mở một mục. Nếu không có kết quả, chưa thể kết luận Linux không có công cụ cho chức năng đó: từ khóa có thể chưa phù hợp, tài liệu chưa được cài hoặc cơ sở dữ liệu tìm kiếm chưa sẵn sàng.

### 3.5. Hiểu phạm vi của tài liệu cục bộ

Tài liệu `man` thường đi cùng các gói phần mềm trong hệ thống và vì thế là điểm khởi đầu tốt để đọc hành vi của phần mềm đã cài. Tuy nhiên, cần chú ý:

- Một chương trình có thể đã cài nhưng trang hướng dẫn của nó chưa được cài.
- Một hệ thống có thể có nhiều bản chương trình hoặc nhiều đường dẫn tài liệu.
- Các bản tài liệu ngôn ngữ khác nhau có thể không cập nhật đồng thời.
- Một trang hướng dẫn có thể trỏ sang tài liệu chuyên sâu hơn để giải thích đầy đủ.

Không nên mặc định rằng mọi nội dung tìm thấy cục bộ đều khớp tuyệt đối với mọi tệp thực thi cùng tên. Khi có dấu hiệu khác biệt, hãy kiểm tra chương trình thực tế được gọi và phiên bản của nó.

## 4. Trợ giúp nhanh và trợ giúp của shell

### 4.1. Dùng --help khi công cụ hỗ trợ

Nhiều chương trình cung cấp trợ giúp nhanh:

```bash
ls --help
```

Phần này thường đủ để nhớ tên tùy chọn hoặc định dạng gọi lệnh. Đối với một tùy chọn lạ, hãy xem tiếp tài liệu chi tiết trước khi kết hợp vào thao tác thực tế.

Không có quy tắc buộc mọi chương trình phải hiểu `--help`. Một công cụ khác có thể dùng `-h`, một lệnh con `help` hoặc quy ước riêng. Đặc biệt, `-h` có thể mang ý nghĩa khác, nên không suy từ lệnh này sang lệnh khác. Có thể bắt đầu bằng trang `man` nếu chưa biết cơ chế trợ giúp của chương trình.

### 4.2. Lệnh nội tại của Bash cần được tra trong Bash

Các ví dụ sau giả định bạn đang làm việc trong Bash:

```bash
type cd
help cd
help printf
```

`type` cho biết shell hiện tại phân giải một tên lệnh theo cách nào. `help` là cơ chế trợ giúp cho các lệnh nội tại và chủ đề được Bash hỗ trợ.

Điều này quan trọng với những tên như `printf`: Bash có thể thực thi lệnh nội tại `printf`, trong khi hệ thống cũng cung cấp một chương trình bên ngoài cùng tên. `man printf` thường dẫn đến trang của chương trình bên ngoài theo thứ tự tra cứu, không bảo đảm mô tả chính xác mọi chi tiết của bản nội tại trong shell đang dùng.

Tương tự, truyền `--help` cho một lệnh nội tại không phải lúc nào cũng cho kết quả giống chương trình GNU bên ngoài. Quy trình tốt là xác định lệnh đang được phân giải thế nào, rồi đọc đúng loại tài liệu.

Nếu bạn đang dùng shell khác, cú pháp và cơ chế trợ giúp có thể khác. Không nên kết luận trợ giúp “bị hỏng” chỉ vì lệnh `help` của Bash không tồn tại trong một shell khác.

## 5. Đọc cú pháp thay vì sao chép nguyên dòng

Một dạng cú pháp minh họa có thể trông như sau:

```text
ls [OPTION]... [FILE]...
```

Đây là ký hiệu mô tả, không phải dòng phải nhập nguyên vẹn:

- Dấu ngoặc vuông thường biểu thị phần tùy chọn.
- Dấu ba chấm thường cho biết có thể lặp lại.
- Các tên như `OPTION` và `FILE` là chỗ điền giá trị, không phải từ khóa cần gõ theo nghĩa đen.
- Dấu gạch đứng trong một nhóm lựa chọn thường biểu thị các phương án, nhưng cần đọc quy ước của trang tài liệu đang dùng.

Một ví dụ cụ thể là:

```bash
ls -lah /etc
```

Với `ls` của GNU coreutils, có thể tra để xác nhận:

- `-l`: trình bày dạng danh sách chi tiết.
- `-a`: không bỏ qua các mục có tên bắt đầu bằng dấu chấm.
- `-h`: định dạng kích thước theo dạng dễ đọc khi dùng cùng chế độ hiển thị có kích thước như `-l`.

Nhóm `-lah` là cách viết gộp các tùy chọn ngắn phù hợp trong trường hợp này. Không suy rằng mọi công cụ đều hỗ trợ gộp tùy chọn theo cùng cách, đặc biệt khi một tùy chọn cần nhận đối số.

Các ví dụ trong tài liệu cũng thường đặt dấu nhắc `$` hoặc `#` ở đầu dòng. Đó thường là ký hiệu minh họa môi trường nhập lệnh, không phải ký tự cần sao chép. Hãy đọc lời giải thích kèm theo vì quy ước trình bày có thể khác giữa các tài liệu.

Một trang hướng dẫn đôi khi dùng dấu ngoặc nhọn hoặc giá trị minh họa như `<interface>`. Phải thay chúng bằng giá trị thực phù hợp theo quy ước của tài liệu; không nhập mù quáng vì các ký tự như `<` và `>` cũng có ý nghĩa cú pháp đối với shell.

## 6. Tài liệu info

`info` là trình đọc tài liệu theo cấu trúc các nút và liên kết. Nhiều công cụ GNU có tài liệu Info giải thích theo chương, đưa ra bối cảnh và ví dụ đầy đủ hơn một trang hướng dẫn ngắn.

Nếu trình đọc và tài liệu đã được cài, có thể thử:

```bash
info coreutils
```

Tùy bộ tài liệu đã có, bạn có thể vào phần nói về `ls` hoặc các công cụ xử lý văn bản. Trong trình đọc GNU Info tương tác, những thao tác thường dùng gồm:

- `Tab`: chuyển đến một liên kết tiếp theo trên màn hình.
- `Enter`: mở liên kết đang được chọn.
- `n`, `p`, `u`: đi đến nút tiếp theo, nút trước hoặc nút cha khi tài liệu có các liên kết tương ứng.
- `q`: thoát.

Nếu không quen phím, hãy mở phần trợ giúp của trình đọc thay vì giả định mọi phím của `less` đều có cùng tác dụng. `man` và `info` có thể cùng giải thích một công cụ nhưng cách tổ chức và cách di chuyển khác nhau.

Nếu `info` báo không tìm thấy tài liệu, cần phân biệt “không có trình đọc”, “không có bộ tài liệu” và “tên tài liệu không đúng”. Việc một chương trình chạy được không bảo đảm mọi định dạng tài liệu đi kèm đã được cài trên một ảnh Ubuntu tối giản.

## 7. Tài liệu Ubuntu: đọc theo sản phẩm, phiên bản và nhiệm vụ

Tài liệu cục bộ rất phù hợp với cú pháp lệnh. Với một quy trình quản trị gồm nhiều thành phần, chẳng hạn cấu hình máy chủ hoặc nâng cấp hệ điều hành, cần đọc thêm tài liệu Ubuntu chính thức theo đúng phạm vi.

### 7.1. Tách ba lớp thông tin

Khi tra một chủ đề như cấu hình mạng, hãy phân biệt:

1. **Khái niệm:** địa chỉ IP, tuyến mặc định, DNS hoặc giao diện mạng là gì?
2. **Công cụ:** công cụ nhận cấu hình nào, cú pháp ra sao và áp dụng thế nào?
3. **Tích hợp trong Ubuntu:** bản Ubuntu này tổ chức cấu hình và phối hợp các dịch vụ như thế nào?

Tài liệu của một dự án phần mềm có thể mô tả tính năng mới hơn phiên bản Ubuntu đang sử dụng. Ngược lại, một bài hướng dẫn Ubuntu cũ có thể sử dụng cơ chế không còn phù hợp với hệ thống hiện tại. Cần nối ba lớp thông tin thay vì chỉ tìm một đoạn lệnh có vẻ liên quan.

### 7.2. Thông tin cần đối chiếu trước khi áp dụng

```bash
cat /etc/os-release
uname -r
```

Khi câu hỏi liên quan tới một gói, có thể đọc phiên bản đã cài, ví dụ:

```bash
dpkg-query -W bash coreutils
```

Đây là ví dụ cho những gói cụ thể, không phải phép kiểm tra phiên bản của mọi thành phần Ubuntu. Kết quả giúp đặt câu hỏi rõ hơn: hướng dẫn này áp dụng cho bản phát hành và phiên bản phần mềm nào, còn máy của mình đang có gì?

Đối với tài liệu trên web, hãy kiểm tra:

- Đơn vị phát hành: tài liệu Ubuntu chính thức, tài liệu dự án phần mềm hay bài viết của cộng đồng.
- Sản phẩm: Ubuntu Desktop, Ubuntu Server hoặc một sản phẩm chuyên biệt.
- Bản phát hành và phiên bản thành phần được nhắc đến.
- Điều kiện môi trường: máy vật lý, máy ảo, container hay phiên SSH.
- Thời điểm và trạng thái cập nhật của tài liệu, nếu được công bố.
- Những giả định về quyền quản trị, tên giao diện, thiết bị lưu trữ và kết nối mạng.

Trang mới hơn không tự động phù hợp hơn; trang dành cho đúng môi trường và phiên bản mới là nguồn cần ưu tiên. Với kế hoạch nâng cấp LTS, phạm vi hỗ trợ và lộ trình được cho phép, cần xác minh trực tiếp tài liệu chính thức tại thời điểm thực hiện.

### 7.3. Dùng nguồn cộng đồng có kiểm chứng

Diễn đàn, câu hỏi cộng đồng và bài viết cá nhân có thể cung cấp bối cảnh lỗi rất hữu ích. Tuy nhiên, hãy xem câu trả lời như một giả thuyết cần đối chiếu:

- Triệu chứng có giống nhau nhưng nguyên nhân có thật sự giống nhau không?
- Phiên bản và kiến trúc môi trường có tương đương không?
- Tác giả đã giải thích vì sao lệnh có tác dụng chưa?
- Thao tác đó thay đổi tệp, quyền, gói hoặc dữ liệu nào?
- Có cách kiểm tra trước và khôi phục sau thao tác không?

Không chạy một chuỗi lệnh chỉ vì có nhiều lượt đồng ý hoặc vì nó xuất hiện đầu kết quả tìm kiếm. Khi lệnh có quyền quản trị hoặc thay đổi dữ liệu, phải hiểu từng phần có liên quan đến nhiệm vụ.

## 8. Quy trình tra cứu một lệnh chưa biết

Có thể dùng trình tự sau cho công việc hằng ngày:

1. **Nêu câu hỏi cụ thể.** Ví dụ: “Làm sao hiển thị cả tên bắt đầu bằng dấu chấm trong `/etc`?”
2. **Xác định công cụ hoặc thành phần.** Nếu chưa biết tên, tìm từ khóa bằng `apropos` hoặc tài liệu theo chủ đề.
3. **Xác định lệnh thực tế.** Dùng `type` trong shell thích hợp để kiểm tra alias, hàm, lệnh nội tại hay chương trình bên ngoài.
4. **Đọc trợ giúp đúng nguồn.** Bắt đầu bằng trợ giúp ngắn, rồi chuyển sang `man`, `help` của shell hoặc `info` khi cần.
5. **Đối chiếu điều kiện áp dụng.** Kiểm tra phiên bản, quyền và các đường dẫn hoặc tên tài nguyên được minh họa.
6. **Thử trong phạm vi phù hợp.** Ưu tiên ví dụ chỉ đọc hoặc môi trường thực hành trước thao tác thay đổi hệ thống.
7. **Xác nhận kết quả.** Đối chiếu đầu ra, mã thoát và mục tiêu ban đầu; đọc thông báo lỗi thay vì chỉ lặp lại lệnh.

Trong Bash, có thể xem mã thoát của lệnh vừa chạy bằng `printf '%s\n' "$?"`, nhưng phải làm ngay trước khi chạy một lệnh khác nếu muốn giữ đúng giá trị đó. Quy ước phổ biến là `0` biểu thị thành công, song ý nghĩa các mã khác cần được đọc trong tài liệu của công cụ. Ví dụ, mã khác không đôi khi biểu thị một kết quả tìm kiếm không có mục khớp thay vì một sự cố vận hành.

## 9. Thực hành tra cứu có mục tiêu

Thực hành trên Ubuntu trong một phiên Bash. Nếu một bộ tài liệu chưa có sẵn, ghi nhận điều đó; bài tập không yêu cầu tự cài thêm gói hoặc thay đổi cấu hình máy.

### Đề bài

1. Dùng `type` để tìm hiểu `cd`, `printf` và `ls` được shell phân giải như thế nào.
2. Mở trợ giúp phù hợp cho `cd`. Tìm ý nghĩa của việc gọi `cd` không có đối số.
3. Trong tài liệu của `ls`, tìm sự khác nhau giữa `-a` và `-A`.
4. Xác định nguồn phù hợp để đọc định dạng `/etc/passwd`.
5. Nếu có tài liệu Info cho coreutils, mở nó và tìm phần về `ls`.
6. Viết một câu hỏi tra cứu cho Ubuntu gồm đủ bản phát hành, thành phần, mục tiêu và triệu chứng. Không đưa thông tin xác thực hoặc dữ liệu nội bộ vào câu hỏi công khai.

### Tự đối chiếu

1. Kết quả phụ thuộc cấu hình shell; mục tiêu là đọc và giải thích kết quả thực tế. Trong Bash thông thường, `cd` là lệnh nội tại. `ls` có thể là alias, còn `printf` có thể được phân giải thành lệnh nội tại.
2. Trong Bash, `help cd` là nguồn phù hợp. Khi không có đối số, `cd` sử dụng giá trị `HOME` theo hành vi được mô tả trong tài liệu; cần chú ý các điều kiện lỗi nếu môi trường không phù hợp.
3. Với `ls` của GNU coreutils, `-a` hiển thị cả các mục bắt đầu bằng dấu chấm; `-A` bỏ hai mục ngầm định `.` và `..` nhưng vẫn hiển thị các tên ẩn khác.
4. Định dạng tệp cần được tra trong `passwd(5)`, chẳng hạn `man 5 passwd` nếu trang đã được cài. `passwd(1)` nói về lệnh và giải quyết câu hỏi khác.
5. Có thể bắt đầu bằng `info coreutils`, rồi đi theo cấu trúc tài liệu. Không tìm thấy bộ tài liệu chưa đủ để kết luận chương trình `ls` không được cài.
6. Một câu hỏi có cấu trúc tốt có thể là: “Trên bản Ubuntu và phiên bản thành phần đã ghi nhận, tôi cần thực hiện mục tiêu này; khi chạy lệnh này thì nhận thông báo này; môi trường là máy ảo quản trị qua SSH.” Khi hỏi thật, điền các giá trị đã kiểm chứng và mô tả thao tác trước khi lỗi xuất hiện.

## 10. Những thói quen giúp tra cứu hiệu quả

Hãy lưu lại lý do chọn một tùy chọn cùng với dòng lệnh, thay vì chỉ lưu dòng lệnh. Khi gặp sự khác biệt giữa tài liệu và máy thực tế, kiểm tra phiên bản và cách phân giải lệnh trước. Khi tài liệu nhắc đến một trang liên quan, đọc đúng section thay vì đoán theo tên.

Với những chủ đề sẽ học tiếp trong module như APT, Snap, Netplan, quản lý nhân và nâng cấp LTS, giữ cùng một cách làm: bắt đầu từ mục tiêu, chọn đúng tài liệu, đối chiếu môi trường và xác nhận kết quả. Kỹ năng này giúp bạn xử lý cả những công cụ chưa từng dùng mà vẫn hiểu mình đang yêu cầu hệ thống làm gì.