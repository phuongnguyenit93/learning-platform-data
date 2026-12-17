# Cắt cột, ghép dòng và chuyển đổi ký tự bằng cut, paste và tr

## Mục tiêu và phạm vi

Các công cụ dòng lệnh nhỏ có thể kết hợp để rút thông tin từ tệp văn bản và tạo đầu ra mới. Muốn kết quả đúng, bạn cần biết dữ liệu được chia thành dòng và trường như thế nào. Một bảng nhìn thẳng cột trên màn hình chưa chắc sử dụng tab; một dấu phẩy cũng chưa chắc là dấu ngăn trường thật của định dạng CSV.

Sau bài học, bạn có thể:

- Dùng `cut` chọn trường theo dấu phân cách hoặc chọn vị trí trong từng dòng.
- Dùng `paste` ghép các dòng tương ứng và nối nhiều dòng thành một dòng.
- Dùng `tr` chuyển ký tự, xóa ký tự hoặc nén chuỗi ký tự lặp.
- Kết hợp các công cụ qua stdin và stdout mà giữ nguồn nguyên vẹn.
- Nhận ra giới hạn khi dữ liệu thiếu trường, khác số dòng, chứa CSV có nháy hoặc ký tự Unicode.
- Kiểm tra kết quả bằng dữ liệu mẫu có đầu ra dự đoán được.

Ví dụ dùng Bash và những tùy chọn phổ biến của GNU coreutils trên Ubuntu. Phần bắt buộc chỉ ghi tệp mẫu trong thư mục lab mới, không sửa tệp tài khoản, cấu hình hệ thống hoặc dữ liệu sản xuất.

## 1. Trước hết xác định dòng, trường và ký tự

Giả sử có một tệp TSV đơn giản, mỗi bản ghi một dòng, các trường ngăn bằng ký tự tab:

| host | role | state | port |
|---|---|---|---|
| node-a | web | up | 443 |
| node-b | db | down | 5432 |
| node-c | cache | up | 6379 |

Trong biểu diễn dưới đây, `<TAB>` chỉ cách minh họa, không phải chuỗi chữ thật trong tệp:

```text
node-a<TAB>web<TAB>up<TAB>443
```

Ba công cụ tập trung vào những đơn vị khác nhau:

| Công cụ | Câu hỏi chính | Đơn vị thao tác |
|---|---|---|
| `cut` | Lấy phần nào của từng dòng? | Trường hoặc vị trí byte/ký tự |
| `paste` | Đặt các dòng cạnh nhau thế nào? | Các dòng tương ứng theo thứ tự |
| `tr` | Thay, xóa hoặc nén ký tự nào? | Những ký tự/byte theo quy tắc công cụ |

Một pipeline có thể là:

```text
Tệp TSV → chọn cột bằng cut → đổi chữ ASCII bằng tr → đầu ra mới
```

Các công cụ không tự hiểu ý nghĩa “host”, “trạng thái” hoặc “khóa quan hệ”. Bạn phải biết cấu trúc đầu vào và chọn phép biến đổi tương ứng.

## 2. cut theo trường: dùng đúng dấu phân cách

### 2.1. Mặc định là tab

```bash
cut -f 1,3 -- inventory.tsv
```

Với TSV đúng như mô hình, lệnh chọn trường 1 và 3 của mỗi dòng. Số trường bắt đầu từ 1, không phải 0. Tab là dấu phân cách trường mặc định.

Dấu cách mà terminal dùng để hiển thị bảng không tự trở thành tab. Nếu đầu vào là các từ cách nhau bằng nhiều dấu cách, câu lệnh trên có thể không tách như bạn dự đoán.

Có thể kiểm tra ký tự tab và kết thúc dòng của một tệp mẫu nhỏ:

```bash
cat -T -E -- inventory.tsv
```

Tab thường được biểu diễn thành `^I`; dấu kết thúc newline thành `$`. Đây là ký hiệu quan sát, không phải dữ liệu được thêm vào tệp.

### 2.2. Chỉ định dấu phân cách bằng -d

Với dữ liệu đơn giản dùng dấu hai chấm:

```bash
cut -d ':' -f 1,3 -- records.txt
```

Bạn đang chọn trường theo dấu `:`, không tìm biểu thức chính quy. Trong bài này dùng dấu phân cách ASCII đơn giản, một ký tự, để hành vi rõ ràng trên các phiên bản Ubuntu khác nhau.

Danh sách trường có thể gồm:

| Danh sách | Ý nghĩa |
|---|---|
| `2` | Trường 2 |
| `1,3` | Các trường 1 và 3 |
| `2-4` | Từ trường 2 đến trường 4, gồm hai đầu |
| `3-` | Từ trường 3 đến cuối dòng |
| `-2` | Từ trường đầu đến trường 2 |

`cut` giữ thứ tự gốc của phần được chọn. `-f 3,1` không phải cách đổi vị trí cột 3 lên trước cột 1; đầu ra vẫn theo thứ tự xuất hiện trong dòng. Quy tắc chọn và cú pháp được nêu trong [GNU cut manual page](https://manpages.debian.org/bookworm/coreutils/cut.1.en.html).

### 2.3. Dấu phân cách đầu ra

```bash
cut -f 1,4 --output-delimiter=':' -- inventory.tsv
```

Với mô hình TSV, kết quả cho mỗi dòng dữ liệu có dạng:

```text
node-a:443
node-b:5432
node-c:6379
```

Nếu nguồn có dòng tiêu đề, tiêu đề cũng được xử lý và có thể tạo `host:port` ở đầu. `cut` không tự biết dòng đầu là tên cột để bỏ qua.

Đổi dấu phân cách đầu ra chỉ thay cách nối những phần đã chọn. Nó không tự escape dữ liệu để bảo đảm kết quả tuân theo mọi quy tắc của một định dạng đích phức tạp.

## 3. Trường rỗng, thiếu trường và dòng không có dấu phân cách

Ba trường hợp dưới đây khác nhau:

```text
tag-only
node-d<TAB>worker<TAB><TAB>8080
node-e<TAB>worker
```

- Dòng 1 không có tab.
- Dòng 2 có trường 3 tồn tại nhưng rỗng.
- Dòng 3 có tab nhưng không có đủ bốn trường theo mô hình.

Khi chạy `cut -f 3`, dòng không có dấu phân cách thường được in nguyên, trừ khi dùng `-s`:

```bash
cut -f 3 -- irregular.tsv
cut -s -f 3 -- irregular.tsv
```

`-s` bỏ các dòng không có dấu phân cách. Nó không xác thực rằng mọi dòng còn lại có đủ số trường và cũng không bỏ mọi trường rỗng.

Với một trường được chọn vượt số trường của dòng đã có dấu phân cách, đầu ra có thể là dòng rỗng. Vì vậy, chỉ nhìn cột đã trích không luôn phân biệt được “giá trị rỗng hợp lệ” với “bản ghi thiếu cấu trúc”.

### Dấu phân cách lặp không tự được nén

Với dấu cách là delimiter:

```text
alpha  beta
```

giữa hai từ có hai dấu cách. Nếu dùng `cut -d ' ' -f 2`, trường 2 có thể rỗng vì hai dấu phân cách liên tiếp tạo một trường rỗng. Nó không tự hiểu cụm dấu cách là một dấu ngăn duy nhất.

Nếu dữ liệu thật là các trường trắng linh hoạt, cần công cụ hoặc tùy chọn phù hợp với phiên bản và cấu trúc đó. Không nén khoảng trắng trước khi biết chúng có thể thuộc nội dung hay biểu thị trường rỗng quan trọng.

## 4. cut theo vị trí: phân biệt byte và ký tự

Với dữ liệu ASCII có chiều rộng cố định:

```text
WEB001up
DBS002dn
```

Bạn có thể chọn ba vị trí đầu:

```bash
cut -c 1-3 -- fixed.txt
```

Kết quả:

```text
WEB
DBS
```

Chọn vị trí 4 đến 6:

```bash
cut -c 4-6 -- fixed.txt
```

cho `001` và `002` ở hai dòng.

`-b` chọn vị trí byte, còn `-c` biểu đạt lựa chọn theo ký tự. Với ASCII, hai đơn vị thường trùng nhau; với UTF-8 chúng có thể khác vì một ký tự dùng nhiều byte. Khả năng xử lý đa byte còn phụ thuộc phiên bản công cụ và locale, nên kiểm tra `cut --version`, `cut --help` và dữ liệu thực tế trước khi dùng để cắt văn bản có dấu.

Các bản GNU cut mới có thay đổi về hỗ trợ ký tự đa byte và tùy chọn; có thể đối chiếu [trang cut của coreutils mới](https://man7.org/linux/man-pages/man1/cut.1.html). Bài thực hành cố định vị trí dùng ASCII để không dựa vào một hành vi không đồng nhất giữa các bản cài.

Đếm ký tự cũng không đồng nghĩa đếm ô hiển thị terminal hoặc cụm chữ mà người đọc nhìn thấy. Một dấu tổ hợp có thể chiếm mã riêng; một ký tự rộng có thể chiếm nhiều ô. Với văn bản tự nhiên hoặc dữ liệu Unicode cần xử lý theo ngữ nghĩa, dùng công cụ thích hợp thay vì mặc định cột nhìn trên màn hình là vị trí byte.

## 5. paste: ghép theo thứ tự dòng

Giả sử `hosts.txt` có:

```text
node-a
node-b
node-c
```

và `states.txt` có:

```text
up
down
up
```

Lệnh:

```bash
paste -- hosts.txt states.txt
```

ghép dòng 1 với dòng 1, dòng 2 với dòng 2, rồi dòng 3 với dòng 3. Mặc định các phần trên cùng dòng được ngăn bằng tab.

```text
node-a<TAB>up
node-b<TAB>down
node-c<TAB>up
```

### 5.1. Đổi delimiter

```bash
paste -d ':' -- hosts.txt states.txt
```

Kết quả theo mô hình:

```text
node-a:up
node-b:down
node-c:up
```

`-d` của `paste` nhận một danh sách ký tự delimiter được dùng luân phiên cho các ranh giới trong dòng. Nó không có cùng ý nghĩa với việc phân tích trường đầu vào của `cut`. Các tùy chọn được mô tả trong [GNU paste manual page](https://manpages.debian.org/bookworm/coreutils/paste.1.en.html).

Đối với hai tệp, một ký tự như `:` hoặc `,` thường đủ để minh họa. Nếu dữ liệu đã chứa ký tự đó, đầu ra không tự thêm nháy hoặc escape theo CSV.

### 5.2. paste không tìm khóa để ghép

Nếu một tệp bị sắp xếp khác hoặc bị lọc mất dòng, `paste` vẫn ghép theo vị trí. Nó không biết trạng thái nào thuộc host nào.

Ví dụ, nếu danh sách trạng thái bị đảo thứ tự mà số dòng vẫn bằng nhau, đầu ra có thể trông như bảng hợp lệ nhưng nội dung đã gán sai. Số dòng bằng nhau là một kiểm tra hỗ trợ, không phải bằng chứng quan hệ đúng.

Khi cần ghép theo mã người dùng, hostname hoặc khóa dữ liệu, chọn công cụ hiểu yêu cầu ghép khóa, chẳng hạn công cụ join hoặc bộ xử lý bảng phù hợp. Không dùng `paste` để thay thế phép ghép quan hệ.

### 5.3. Khi số dòng khác nhau

Nếu một tệp kết thúc sớm, `paste` thông thường vẫn tiếp tục với các tệp còn dữ liệu, để trống phần tương ứng của tệp đã hết. Đầu ra không tự báo “mất bản ghi” theo quy tắc nghiệp vụ của bạn.

Trước khi ghép các cột được tách riêng, kiểm tra chúng cùng được tạo từ một nguồn ổn định, không có phép lọc hoặc thay đổi thứ tự độc lập ngoài dự tính.

### 5.4. Nối nhiều dòng thành một dòng bằng -s

```bash
paste -s -d ',' -- hosts.txt
```

cho:

```text
node-a,node-b,node-c
```

`-s` xử lý các dòng của từng tệp theo chế độ nối tuần tự. Nếu đưa nhiều tệp, không mặc định nó sẽ biến mọi nội dung thành một bản ghi duy nhất của một bảng chung. Luôn thử với dữ liệu nhỏ để xác nhận bố cục cần thiết.

## 6. tr: chuyển ký tự qua stdin và stdout

Khác `cut` và `paste`, `tr` không nhận tên tệp nguồn như một đối số dữ liệu thông thường. Nó đọc stdin và ghi stdout:

```bash
tr 'abc' 'XYZ' < input.txt
```

Một pipeline tương đương về nguồn dữ liệu có thể dùng đầu ra chương trình khác. Không cần `cat` chỉ để mở tệp nếu chuyển hướng `<` đã diễn đạt rõ.

### 6.1. Ánh xạ ký tự, không thay từ

```bash
printf 'cab\n' | tr 'abc' 'XYZ'
```

Ánh xạ là `a` thành `X`, `b` thành `Y`, `c` thành `Z`. Kết quả là:

```text
ZXY
```

`tr` không tìm chuỗi nguyên `abc` để thay bằng chuỗi nguyên `XYZ`. Nó tác động từng ký tự phù hợp ở mọi vị trí trong luồng đầu vào.

Vì thế, không dùng `tr 'down' 'up'` như một lệnh thay trạng thái nguyên từ. Chiều dài tập ký tự không khớp còn có quy tắc riêng và không biểu đạt yêu cầu thay một từ bằng từ khác.

### 6.2. Chuyển chữ hoa/thường trong phạm vi phù hợp

Với dữ liệu ASCII:

```bash
LC_ALL=C tr '[:lower:]' '[:upper:]' < names.txt
```

Hai đối số được quote để shell không mở rộng các dấu ngoặc như glob. `LC_ALL=C` chỉ được đặt cho lần gọi này; không cần đổi locale toàn phiên để thực hành.

GNU `tr` có giới hạn về hỗ trợ locale đa byte. Không xem lệnh trên là phép chuyển chữ Unicode tổng quát hoặc phép bỏ dấu tiếng Việt. Các lớp ký tự và giới hạn được nêu tại [GNU tr manual page](https://manpages.debian.org/bookworm/coreutils/tr.1.en.html), cùng [tr manual của coreutils mới](https://man7.org/linux/man-pages/man1/tr.1.html).

Trong lab, trạng thái `up` và `down` là ASCII nên mục tiêu chuyển thành `UP` và `DOWN` được xác định rõ. Một phép biến đổi phù hợp cho cột trạng thái không tự phù hợp cho tên riêng hoặc nội dung tự nhiên.

### 6.3. Chuyển dấu phân cách đơn giản

```bash
tr '\t' ',' < simple.tsv
```

Lệnh đổi mọi tab thành dấu phẩy. Nó chỉ phù hợp khi bạn đã biết đó là các tab cần chuyển và không cần quy tắc escape bổ sung.

Đổi tab thành dấu phẩy không tự tạo một tệp CSV hợp lệ cho mọi dữ liệu. Nếu một trường chứa dấu phẩy, dấu nháy hoặc newline theo một quy ước có quote, bạn cần bộ phân tích và ghi định dạng tương ứng.

## 7. Xóa và nén ký tự bằng tr

### 7.1. Xóa ký tự bằng -d

```bash
tr -d '\r' < input.txt
```

Lệnh loại mọi ký tự carriage return `\r` trong đầu vào. Với dữ liệu đã biết chỉ có CR ở cuối dòng CRLF, nó có thể giúp tạo kết thúc dòng LF. Nhưng nó không kiểm tra “CR chỉ xuất hiện ở cuối dòng”; CR ở vị trí khác cũng bị xóa.

Nên kiểm tra dữ liệu trước, ghi sang một tệp mới và đối chiếu thay vì sửa nguồn ngay. Biết chính xác cấu trúc đầu vào là điều kiện của phép làm sạch này.

Một ví dụ cần phân tích kỹ là:

```bash
tr -d '[:space:]' < input.txt
```

Tập whitespace có thể gồm cả newline. Kết quả có thể gộp các bản ghi vào cùng một dòng, không chỉ xóa vài khoảng trắng giữa từ. Đừng dùng phép xóa rộng khi mục tiêu chỉ là điều chỉnh dấu cách.

### 7.2. Nén ký tự lặp bằng -s

```bash
printf 'alpha    beta\n' | tr -s ' '
```

Kết quả:

```text
alpha beta
```

`-s` nén chuỗi lặp của ký tự được chọn thành một lần xuất hiện. Nó không xóa mọi dấu cách và không tự trim đầu/cuối dòng.

Nếu một tập chứa cả tab và dấu cách, không giả định mọi chuỗi trộn hai loại tự trở thành một dấu cách. Khi chủ ý xem cả hai là khoảng trắng ngang có cùng ý nghĩa, bạn có thể chuyển chúng về dấu cách rồi nén:

```bash
printf 'alpha   beta\t\tgamma\n' | tr '\t' ' ' | tr -s ' '
```

Kết quả là `alpha beta gamma` với newline cuối. Tuy nhiên, nếu dấu phân cách lặp biểu thị trường rỗng quan trọng, việc nén này làm mất cấu trúc dữ liệu.

### 7.3. Giữ một tập ký tự bằng complement

```bash
LC_ALL=C tr -cd '[:digit:]\n' < input.txt
```

Lệnh giữ chữ số ASCII và newline theo ngữ cảnh C, loại những byte không thuộc tập đã chọn. Đây là một phép lọc ký tự mạnh, không phải parser số.

Nếu đầu vào có `-12.5`, việc chỉ giữ chữ số có thể biến nó thành `125`, làm đổi ý nghĩa. Chỉ dùng khi quy tắc dữ liệu của bạn thật sự yêu cầu điều đó, chẳng hạn một bài tập lọc mã có định dạng đã biết.

## 8. Những giới hạn cần kiểm tra trước pipeline

### CSV có nháy không phải chuỗi chia đơn giản ở mọi dấu phẩy

Xét dòng:

```text
node-a,"web,public",up
```

Theo một quy ước CSV thông dụng, `web,public` có thể là một trường được quote. `cut -d ','` không tự hiểu nháy để bỏ qua dấu phẩy bên trong trường. `tr` đổi mọi dấu phẩy còn có thể làm mất dữ liệu gốc.

Bài dùng TSV đơn giản với giả định mỗi trường không chứa tab hoặc newline nhúng. Khi dữ liệu có những trường hợp vượt giả định, đổi công cụ theo định dạng thay vì ghép thêm các phép thay ký tự ngẫu nhiên.

### Dòng tiêu đề cũng là dữ liệu đối với công cụ

Nếu có header, `cut`, `paste` và `tr` vẫn xử lý nó theo các quy tắc chung. Một danh sách host tạo bằng `paste -s` có thể vô tình đưa tên cột `host` vào danh sách.

Muốn bỏ một dòng đầu đã được xác nhận là header, cần một bước rõ ràng. Trong lab có thể dùng `tail -n +2` để bắt đầu từ dòng thứ 2. Không bỏ dòng đầu chỉ vì một tệp khác thường có header.

### Giữ nguồn và kiểm tra từng bước

Ghi kết quả vào tên tệp mới trong nơi được kiểm soát. Không dùng `tr ... < input.txt > input.txt` hoặc dạng tương tự để mong sửa tại chỗ: shell có thể làm rỗng đích trước khi chương trình đọc xong nguồn.

Với pipeline nhiều bước, xem đầu ra trung gian và kiểm tra mã lỗi khi cần. Mặc định, `$?` của pipeline thường phản ánh lệnh cuối; một bước cuối thành công không tự chứng minh mọi bước trước đều thành công.

Những câu hỏi kiểm tra hữu ích là: delimiter thật là gì, có trường rỗng không, header ở đâu, số dòng có được giữ không, thứ tự có còn đúng không, và phép chuyển ký tự có tác động ngoài cột cần đổi không?

## 9. Thực hành với tệp TSV mẫu

### 9.1. Tạo môi trường riêng

Trong Bash:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-columns.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi thành công và đường dẫn là thư mục mới vừa tạo. Nếu biến rỗng hoặc có lỗi, dừng; không dùng một thư mục có dữ liệu thật để thay thế.

Tạo nguồn TSV bằng `printf`, trong đó `\t` tạo tab thật:

```bash
printf 'host\trole\tstate\tport\nnode-a\tweb\tup\t443\nnode-b\tdb\tdown\t5432\nnode-c\tcache\tup\t6379\n' > "$lab_root/inventory.tsv"
cat -T -E -- "$lab_root/inventory.tsv"
```

Tệp có đúng 4 dòng, gồm một header và ba bản ghi. Không có tab hoặc newline bên trong giá trị trường theo giả định lab.

### 9.2. Trích cột và kiểm tra thứ tự

```bash
cut -f 1,3 -- "$lab_root/inventory.tsv"
cut -f 3,1 -- "$lab_root/inventory.tsv"
cut -f 1,4 --output-delimiter=':' -- "$lab_root/inventory.tsv"
```

Hai lệnh đầu có đổi thứ tự cột khác nhau không? Lệnh cuối có bỏ header không? Viết dự đoán trước khi xem phần tự đối chiếu.

Lưu hai cột riêng để ghép lại:

```bash
cut -f 1 -- "$lab_root/inventory.tsv" > "$lab_root/hosts.txt"
cut -f 3 -- "$lab_root/inventory.tsv" > "$lab_root/states.txt"
wc -l -- "$lab_root/hosts.txt" "$lab_root/states.txt"
```

Cả hai được tạo từ cùng nguồn ổn định và không lọc độc lập nên giữ quan hệ theo vị trí. Số dòng chỉ là một kiểm tra hỗ trợ, vẫn cần đối chiếu nội dung.

### 9.3. Ghép cột và nối danh sách

```bash
paste -- "$lab_root/hosts.txt" "$lab_root/states.txt"
paste -d ':' -- "$lab_root/states.txt" "$lab_root/hosts.txt"
```

Lệnh thứ hai đổi thứ tự tệp để trạng thái nằm trước host. Đây là cách dựng lại bố cục theo vị trí với các cột đã tách đúng, không phải yêu cầu `cut` tự sắp xếp cột.

Tạo một dòng danh sách host không có header:

```bash
tail -n +2 -- "$lab_root/hosts.txt" | paste -s -d ','
```

`tail -n +2` bỏ đúng dòng header trong nguồn lab đã biết. Kết quả mong đợi có ba host.

### 9.4. Chuyển ký tự trong cột trạng thái

```bash
LC_ALL=C tr '[:lower:]' '[:upper:]' < "$lab_root/states.txt" > "$lab_root/states-upper.txt"
paste -d ':' -- "$lab_root/hosts.txt" "$lab_root/states-upper.txt"
```

Đối chiếu cả dòng header lẫn các giá trị dữ liệu. Kiểm tra rằng nguồn `inventory.tsv` vẫn có trạng thái chữ thường và cấu trúc ban đầu.

### 9.5. Quan sát trường rỗng và dòng không có delimiter

```bash
printf 'tag-only\nnode-d\tworker\t\t8080\nnode-e\tworker\n' > "$lab_root/irregular.tsv"
cut -f 3 -- "$lab_root/irregular.tsv" | cat -n
cut -s -f 3 -- "$lab_root/irregular.tsv" | cat -n
```

`cat -n` giúp nhìn thấy các dòng rỗng ở đầu ra. Dòng nào bị `-s` loại? Hai dòng còn lại có thể được phân biệt cấu trúc chỉ bằng cột thứ 3 đã cắt ra không?

### 9.6. Làm sạch CRLF và nén dấu cách có chủ đích

Tạo dữ liệu mà vị trí CR đã biết:

```bash
printf 'alpha\r\nbeta\r\n' > "$lab_root/crlf.txt"
cat -T -v -E -- "$lab_root/crlf.txt"
tr -d '\r' < "$lab_root/crlf.txt" > "$lab_root/lf.txt"
cat -T -v -E -- "$lab_root/lf.txt"
```

Tệp nguồn có thể hiện `^M` trước ký hiệu kết thúc dòng. Ở đích mẫu, ký tự đó đã được loại; newline vẫn còn.

Thử với khoảng trắng ngang:

```bash
printf 'alpha   beta\t\tgamma\n' | tr '\t' ' ' | tr -s ' '
```

Giải thích vì sao pipeline này giữ newline nhưng phép xóa toàn bộ `[:space:]` có thể không giữ ranh giới dòng.

### 9.7. Bài nộp ngắn

Nộp ba kết quả kèm giải thích:

1. Danh sách `host:port`, ghi rõ có giữ header hay không.
2. Bảng `host:STATE` được dựng đúng thứ tự, với trạng thái ASCII đã viết hoa.
3. Một dòng gồm ba hostname, ngăn bằng dấu phẩy và không có tên cột.

Mỗi kết quả cần nêu giả định dữ liệu và lý do chọn công cụ. Không xóa đệ quy thư mục lab để hoàn tất bài; có thể giữ lại để đối chiếu. Dữ liệu tạm không phải nơi lưu lâu dài các tài liệu cần giữ.

## 10. Bài tập tự giải

### Câu 1 — Danh sách trường

Với nguồn TSV có bốn trường theo thứ tự `host`, `role`, `state`, `port`, giải thích các lựa chọn `-f 2-4`, `-f 3-` và `-f 4,1`. Lựa chọn cuối có tự đưa port lên trước host không?

### Câu 2 — Thiếu delimiter

Nguồn có hai dòng:

```text
single-value
left:right
```

Dự đoán kết quả của `cut -d ':' -f 2` và của cùng lệnh có thêm `-s`.

### Câu 3 — Thứ tự ghép

Một tệp host có ba dòng `node-a`, `node-b`, `node-c`. Một tệp trạng thái có ba dòng `down`, `up`, `up`, nhưng được xuất theo thứ tự host khác. `paste` có tự sửa được quan hệ không? Vì sao `wc -l` bằng nhau chưa đủ?

### Câu 4 — Ánh xạ ký tự

Dự đoán đầu ra:

```bash
printf 'abba cab\n' | tr 'abc' 'XYZ'
printf 'a    b\n' | tr -s ' '
```

Lệnh đầu có phải thay mỗi chuỗi `abc` bằng `XYZ` không?

### Câu 5 — Làm sạch gây mất ranh giới

Hai dòng `node-a` và `node-b` được đưa qua `tr -d '[:space:]'`. Vì sao kết quả có thể không còn là hai bản ghi? Nếu chỉ muốn giảm các dấu cách ASCII lặp trong từng dòng, lựa chọn nào hẹp hơn?

### Câu 6 — CSV có dấu phẩy trong trường

Vì sao `cut -d ',' -f 2` chưa đáp ứng đúng việc lấy trường 2 của dòng `node-a,"web,public",up` theo ngữ nghĩa CSV? Cần thay đổi cách tiếp cận thế nào?

### Câu 7 — Bảo toàn nguồn

Người học định chạy `tr -d '\r' < data.txt > data.txt` để sửa CRLF. Lỗi thiết kế nằm ở đâu? Nêu quy trình cơ bản để kiểm tra một bản kết quả trước khi quyết định thay nguồn.

## 11. Hướng dẫn tự đối chiếu

### Kết quả chính của lab

Hai lệnh `cut -f 1,3` và `cut -f 3,1` đều chọn host rồi state theo thứ tự nguồn. Đầu ra có header:

```text
host<TAB>state
node-a<TAB>up
node-b<TAB>down
node-c<TAB>up
```

Trong phần minh họa này, thay `<TAB>` bằng ký tự tab thật khi đối chiếu tệp.

Danh sách host và port có header:

```text
host:port
node-a:443
node-b:5432
node-c:6379
```

Bảng host và trạng thái viết hoa:

```text
host:STATE
node-a:UP
node-b:DOWN
node-c:UP
```

Dòng hostname không có header:

```text
node-a,node-b,node-c
```

Với `irregular.tsv`, `cut -f 3` in nguyên `tag-only`, rồi hai dòng rỗng. Có thêm `-s` thì bỏ `tag-only` nhưng vẫn còn hai dòng rỗng. Chỉ cột trích ra không cho biết một dòng có trường 3 rỗng hay thiếu trường đó.

Ở phép xóa CR của tệp mẫu, chỉ tệp đích `lf.txt` được tạo bằng kết quả; nguồn giữ nguyên CRLF. Pipeline nén khoảng trắng ngang cho `alpha beta gamma` cùng newline cuối.

### Gợi ý đáp án bài tập

**Câu 1.** `2-4` lấy role, state, port; `3-` lấy state và port trong mô hình bốn trường. `4,1` chọn host và port theo thứ tự nguồn, không đưa port lên trước. Muốn dựng thứ tự khác, cần công cụ hoặc bước ghép bố cục phù hợp.

**Câu 2.** Không có `-s`, dòng không chứa `:` được in nguyên, dòng thứ hai cho `right`. Có `-s`, chỉ còn `right`. Đây không phải phép kiểm tra số trường đầy đủ cho mọi cấu trúc.

**Câu 3.** Không. `paste` chỉ ghép theo chỉ số dòng. Hai tệp bằng số dòng vẫn có thể sai quan hệ nếu thứ tự khác nhau. Phải biết chúng cùng căn hàng theo cùng nguồn/thứ tự hoặc dùng cách ghép theo khóa.

**Câu 4.** Kết quả lần lượt là `XYYX ZXY` và `a b`, mỗi kết quả có newline. Lệnh đầu ánh xạ từng ký tự a/b/c thành X/Y/Z; nó không phải thay chuỗi nguyên `abc`.

**Câu 5.** Newline thuộc tập whitespace nên có thể bị xóa, nối nội dung hai dòng. Nếu chỉ muốn nén các dấu cách ASCII lặp, `tr -s ' '` có phạm vi hẹp hơn và không tự xóa newline. Vẫn phải kiểm tra dấu cách có ý nghĩa trong dữ liệu không.

**Câu 6.** Công cụ cắt theo delimiter không hiểu dấu phẩy nằm bên trong trường CSV có quote. Cần dùng bộ phân tích CSV và cách ghi đầu ra đúng định dạng, thay vì coi mọi dấu phẩy là ranh giới giống nhau.

**Câu 7.** Đầu vào và đầu ra là cùng một tệp; shell có thể truncate nguồn khi mở đích trước khi chương trình đọc. Ghi sang tên mới trong nơi được kiểm soát, kiểm tra cấu trúc, số dòng và dữ liệu cần giữ, có bản sao phù hợp rồi mới quyết định thay theo quy trình quản lý tệp.

Một pipeline văn bản đáng tin cậy cần có giả định đầu vào rõ ràng và bước kiểm chứng đầu ra. Chọn đúng trường, giữ đúng quan hệ dòng và giới hạn đúng tập ký tự sẽ giúp các công cụ nhỏ tạo ra kết quả có thể giải thích được.