# Sắp xếp, loại trùng và thống kê bằng sort, uniq và wc

Khi xử lý dữ liệu quản trị Linux, bạn có thể cần biết tên dịch vụ nào xuất hiện nhiều nhất, một danh sách có bao nhiêu giá trị khác nhau hoặc tệp kết quả có bao nhiêu dòng. `sort`, `uniq` và `wc` là ba công cụ nhỏ có thể ghép thành pipeline để trả lời những câu hỏi đó.

Điều quan trọng là xác định đơn vị đang xử lý. `sort` sắp xếp các dòng theo quy tắc so sánh; `uniq` xử lý các nhóm dòng giống nhau nằm liền kề; `wc` đếm những đại lượng như ký tự xuống hàng, từ hoặc byte. Nếu hiểu sai đơn vị, một lệnh chạy thành công vẫn có thể trả lời sai câu hỏi.

Bài học dùng Bash trên Ubuntu. Phần thực hành tạo dữ liệu riêng trong thư mục tạm, không cần `sudo`, không đọc nhật ký nhạy cảm và không thay đổi cấu hình hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn sắp xếp văn bản hoặc sắp xếp số theo đúng loại dữ liệu.
- Giới hạn khóa sắp xếp vào trường cần dùng bằng `-k`.
- Giải thích vì sao `uniq` không loại được mọi dòng lặp nếu chúng nằm rải rác.
- Phân biệt một đại diện cho mỗi giá trị với chỉ những giá trị xuất hiện đúng một lần.
- Dùng `uniq -c` để đếm tần suất và xếp hạng kết quả.
- Phân biệt `wc -l`, `wc -w`, `wc -c` và `wc -m`.
- Kiểm tra locale, ký tự xuống hàng và khóa so sánh trước khi kết luận số liệu.

## 1. Ba công cụ trong một luồng xử lý

| Công cụ | Câu hỏi chính | Điều không tự làm |
|---|---|---|
| `sort` | Các dòng đứng theo thứ tự nào? | Không mặc định cộng các giá trị hoặc hiểu ý nghĩa nghiệp vụ |
| `uniq` | Trong mỗi nhóm liền kề, dòng nào giống nhau và có bao nhiêu lần? | Không tự tìm mọi lần lặp nằm cách xa nhau |
| `wc` | Có bao nhiêu newline, từ, ký tự hoặc byte? | Không tự hiểu một “bản ghi” hoặc “sự kiện” của ứng dụng |

Cả ba đều có thể nhận tên tệp; khi không có đầu vào tệp tương ứng, chúng thường đọc stdin. Ký tự `|` nối stdout của một lệnh tới stdin của lệnh tiếp theo.

Một pipeline thường gặp:

```text
Dữ liệu một giá trị trên mỗi dòng
                ↓ sort
Các giá trị giống nhau nằm cạnh nhau
                ↓ uniq -c
Một dòng tần suất cho mỗi giá trị
                ↓ sort theo số lần
Bảng xếp hạng tần suất
```

Pipeline này có ý nghĩa khi cả dòng chính là giá trị cần thống kê. Nếu mỗi dòng nhật ký chứa thời gian, tên máy, mức lỗi và thông báo, đếm nguyên dòng không đồng nghĩa đếm theo tên dịch vụ. Trước tiên phải xác định hoặc trích đúng trường, rồi mới áp dụng phép thống kê.

### Kiểm tra công cụ trên Ubuntu

```bash
type -a sort uniq wc
sort --version
uniq --version
wc --version
```

Tùy bản Ubuntu và cấu hình, các tiện ích có thể do GNU Coreutils hoặc uutils Coreutils cung cấp. Các tùy chọn cơ bản của bài được dùng rộng rãi trong cả hai, nhưng thông báo và một số tính năng nâng cao có thể khác. Dùng `--help` hoặc trang `man` cục bộ khi cần xác nhận cú pháp của bản đã cài.

## 2. sort: thứ tự văn bản khác thứ tự số

### 2.1. Sắp xếp văn bản

```bash
printf '%s\n' 'ssh' 'cron' 'nginx' | LC_ALL=C sort
```

Kết quả:

```text
cron
nginx
ssh
```

`sort` ghi kết quả ra stdout, không mặc định sửa trực tiếp nguồn đầu vào. Nếu đọc từ một tệp, tệp đó vẫn giữ nguyên trật tự cũ, trừ khi bạn chủ động ghi đè bằng cơ chế thích hợp.

`LC_ALL=C` đặt locale cho đúng lệnh `sort` phía sau. Trong các ví dụ dùng tên ASCII đơn giản của bài, nó giúp việc so sánh có quy tắc rõ và dễ đối chiếu giữa các máy.

Nếu không đặt locale, thứ tự có thể phụ thuộc các biến môi trường như `LC_COLLATE`, cùng quy tắc đối chiếu chữ của môi trường. Một thứ tự chữ tiếng Việt theo ngôn ngữ là yêu cầu khác với thứ tự byte. Không chọn locale chỉ để ép đầu ra giống ví dụ nếu nghiệp vụ thực sự cần cách đối chiếu khác.

### 2.2. Số được viết thành văn bản vẫn là văn bản nếu chưa chọn cách so sánh số

```bash
printf '%s\n' 8 120 25 3 | LC_ALL=C sort
```

Kết quả theo văn bản:

```text
120
25
3
8
```

Muốn theo giá trị số:

```bash
printf '%s\n' 8 120 25 3 | LC_ALL=C sort -n
```

Kết quả:

```text
3
8
25
120
```

Thêm `-r` để đảo chiều, chẳng hạn `sort -nr` cho số lớn trước. Nhưng `-n` không biến mọi chuỗi thành một giá trị đo hợp lệ: nhãn đơn vị, dữ liệu thiếu hoặc văn bản đầu dòng cần được xử lý theo định dạng thực tế.

Một số lựa chọn khác có mục đích riêng:

| Tùy chọn | Khi nào cân nhắc |
|---|---|
| `-n` | Các số theo dạng số thông thường được hỗ trợ |
| `-g` | Số ở dạng tổng quát, chẳng hạn ký pháp số mũ, theo cú pháp của bản công cụ |
| `-h` | Các giá trị có hậu tố kích thước kiểu human-readable phù hợp |
| `-r` | Đảo thứ tự so sánh đã chọn |

Không dùng sắp xếp văn bản cho thời gian trễ dạng số rồi gọi đó là thứ tự nhanh/chậm. Cũng không bỏ đơn vị khỏi câu hỏi: `10 ms` và `2 s` cần được đưa về cùng một cách biểu diễn trước khi so sánh bằng công cụ đơn giản. Các tùy chọn so sánh được mô tả trong [hướng dẫn sort của uutils](https://uutils.org/coreutils/docs/utils/sort.html).

## 3. Sắp xếp theo trường bằng -k

Giả sử đầu vào đơn giản có tên dịch vụ và thời gian trễ theo mili giây, cách nhau bằng khoảng trắng:

```text
nginx 120
ssh 8
cron 25
nginx 3
```

Mục tiêu là xếp thời gian tăng dần mà vẫn giữ tên cùng dòng. Cách chọn khóa:

```text
sort -k2,2n tep-thoi-gian.txt
```

Đọc `-k2,2n` như sau:

- Bắt đầu khóa ở trường 2.
- Kết thúc khóa ở trường 2.
- So sánh khóa bằng giá trị số nhờ `n`.

Kết quả mong đợi:

```text
nginx 3
ssh 8
cron 25
nginx 120
```

`-k2` không giống hoàn toàn `-k2,2`: nếu không chỉ định điểm kết thúc, khóa đi từ trường được chọn đến cuối dòng. Khi chỉ muốn một trường, nêu rõ cả đầu và cuối tránh kéo nhầm phần dữ liệu phía sau vào khóa.

### 3.1. Chọn dấu phân cách

Với dữ liệu hai trường dạng:

```text
nginx:120
ssh:8
cron:25
```

có thể chỉ định dấu `:`:

```text
sort -t ':' -k2,2n tep-thoi-gian.txt
```

Không có `-t`, công cụ có quy tắc trường dựa vào khoảng trắng; đó không phải cơ chế nhận biết mọi định dạng dữ liệu. `-t ','` cũng không biến `sort` thành bộ phân tích CSV đầy đủ: một giá trị CSV có dấu phẩy trong dấu nháy cần parser hiểu quy tắc CSV, thay vì cắt mù tại mọi dấu phẩy.

Nếu dữ liệu có dòng tiêu đề, không mặc định để tiêu đề tham gia phép sắp xếp số. Xác định cách giữ tiêu đề tách khỏi các bản ghi trước khi tạo kết quả.

### 3.2. Nhiều khóa và quy tắc khi bằng nhau

Một bảng tần suất có số lần ở trường 1 và tên một từ ở trường 2 có thể sắp bằng:

```text
sort -k1,1nr -k2,2
```

Khóa thứ nhất là số lần giảm dần; nếu bằng nhau, khóa thứ hai là tên tăng dần theo locale. Với tên dịch vụ ASCII trong bài, kết hợp `LC_ALL=C` cho thứ tự đối chiếu ổn định.

Nếu cần giữ thứ tự đầu vào cho các dòng có khóa bằng nhau, `-s` là tùy chọn stable sort tương ứng. Đừng mặc định sort có khóa chỉ xét mỗi khóa mà không có cơ chế phân xử thêm: GNU sort thông thường có bước so sánh cuối bằng cả dòng khi các khóa bằng nhau, trừ khi bị tắt bởi tùy chọn thích hợp. Điều này quan trọng khi bạn định giữ “dòng xuất hiện trước”.

## 4. uniq chỉ gom những dòng giống nhau nằm liền kề

Xét dữ liệu:

```text
ssh
ssh
nginx
ssh
```

Chạy `uniq` cho:

```text
ssh
nginx
ssh
```

Hai dòng `ssh` đầu được gom, nhưng `ssh` cuối vẫn còn vì có `nginx` ở giữa. `uniq` không giữ một tập hợp mọi giá trị đã thấy trong cả tệp rồi bỏ tất cả lần xuất hiện về sau.

Muốn gom các dòng trùng trên toàn bộ danh sách, trước hết đưa chúng lại cạnh nhau:

```bash
printf '%s\n' 'ssh' 'ssh' 'nginx' 'ssh' | LC_ALL=C sort | LC_ALL=C uniq
```

Kết quả:

```text
nginx
ssh
```

Việc sắp xếp làm mất thứ tự xuất hiện ban đầu. Nếu nhiệm vụ yêu cầu bỏ trùng nhưng vẫn giữ thứ tự lần xuất hiện đầu, pipeline trên không đáp ứng trực tiếp yêu cầu đó. Cần chọn một cách xử lý phù hợp với tiêu chí giữ thứ tự.

Quy tắc về các dòng liền kề được nêu trong [uniq(1)](https://man7.org/linux/man-pages/man1/uniq.1.html).

### 4.1. Phân biệt uniq, uniq -d và uniq -u

Sau khi đã gom toàn bộ các dòng giống nhau bằng cách sắp xếp phù hợp:

| Cách dùng | Ý nghĩa |
|---|---|
| `uniq` | Giữ một dòng đại diện cho mỗi nhóm |
| `uniq -c` | Giữ một đại diện và thêm số dòng trong nhóm |
| `uniq -d` | Chỉ in đại diện của những nhóm có ít nhất hai dòng |
| `uniq -u` | Chỉ in những nhóm có đúng một dòng |

Với ví dụ trên sau khi sort:

- `uniq` cho `nginx` và `ssh`.
- `uniq -d` chỉ cho `ssh`.
- `uniq -u` chỉ cho `nginx`.
- `uniq -c` cho tần suất `nginx` là 1 và `ssh` là 3.

Vì thế, `uniq -u` không có nghĩa “in mỗi giá trị đúng một lần kể cả nó lặp”. Nó loại bỏ các nhóm lặp. Từ “unique” trong tên tùy chọn rất dễ khiến người mới nhầm với câu hỏi về tập giá trị phân biệt.

### 4.2. sort -u cũng cần xem quy tắc so sánh

Với việc so sánh cả dòng văn bản theo cách thông thường, có thể dùng `sort -u` để vừa sắp xếp vừa giữ một đại diện cho mỗi giá trị. Nhưng khi thêm khóa hoặc chế độ so sánh, tiêu chí “bằng nhau” của `sort -u` có thể khác việc `uniq` so cả dòng.

Ví dụ hai dòng:

```text
10 ssh
10 nginx
```

`sort -n -u` có thể coi hai dòng bằng nhau theo phần số đầu và chỉ giữ một đại diện. Còn `sort -n | uniq` vẫn phân biệt hai dòng đầy đủ. Nếu muốn giữ các tên dịch vụ khác nhau, gộp chúng chỉ vì có cùng số không đúng yêu cầu.

Sự khác biệt giữa `sort -u` và `sort | uniq` khi thêm tùy chọn được giải thích trong [GNU Coreutils, phần unique của sort](https://gnu.org/software/coreutils/manual/coreutils.pdf#page=65).

### 4.3. Khoảng trắng và chữ hoa có phải cùng giá trị không?

Các chuỗi `ssh`, `SSH` và `ssh ` có thể là các dòng khác nhau. Một khoảng trắng cuối dòng không dễ nhìn thấy trên terminal nhưng vẫn là dữ liệu. Chỉ chuẩn hóa hoặc bỏ qua chữ hoa khi đó là quy tắc của bài toán, không tự thay dữ liệu để kết quả “đẹp hơn”.

`uniq -i` có thể bỏ qua khác biệt hoa/thường khi so sánh các dòng liền nhau, nhưng nó không tự đưa các biến thể rải rác lại cạnh nhau. Cả bước sắp xếp và bước gom nhóm phải dùng tiêu chí tương thích. Nếu chưa có yêu cầu bỏ qua hoa/thường, giữ nguyên giá trị là cách ít đưa thêm giả định vào thống kê.

## 5. Đếm tần suất bằng sort và uniq -c

Mẫu pipeline khi mỗi dòng là một tên dịch vụ:

```text
sort tep-ten-dich-vu.txt | uniq -c | sort -k1,1nr -k2,2
```

Ba công đoạn có vai trò riêng:

1. `sort` đưa các tên giống nhau lại liền kề.
2. `uniq -c` tạo một dòng cho mỗi tên, kèm số lần.
3. `sort` cuối xếp theo số lần, rồi theo tên khi có cùng số lần.

`uniq -c` có thể đệm khoảng trắng trước số để căn cột. Với dữ liệu tên một từ, số ở trường 1 và tên ở trường 2; không cần đếm các dấu cách căn lề bằng mắt.

Các ví dụ về tần suất được trình bày trong [hướng dẫn uniq của uutils](https://uutils.org/coreutils/docs/utils/uniq.html). Khi áp dụng cho dữ liệu thật, cần tự xác định tên có thể chứa khoảng trắng không, vì tên dài nhiều từ sẽ cần cách chọn khóa phụ khác.

### Các con số trả lời các câu hỏi khác nhau

Giả sử bảng kết quả có bốn dòng với tần suất lần lượt là `4`, `4`, `3`, `1`.

- Tổng số lần xuất hiện là `4 + 4 + 3 + 1 = 12`.
- Số giá trị phân biệt là `4`.
- Số giá trị có lặp là `3`.
- Số giá trị chỉ xuất hiện một lần là `1`.
- Số lần xuất hiện dư nếu chỉ giữ một đại diện mỗi giá trị là `12 - 4 = 8`.

Câu “có bao nhiêu dòng trùng?” còn mơ hồ giữa các khái niệm trên. Viết rõ đơn vị của kết quả trước khi chọn `uniq -d`, `uniq -u` hoặc chỉ đếm số dòng của bảng tần suất.

Nếu có dòng rỗng, nó cũng là một giá trị dòng có thể được nhóm và đếm. Không bỏ dòng rỗng trừ khi yêu cầu dữ liệu cho biết nó không phải bản ghi hợp lệ.

## 6. wc: newline, từ, ký tự và byte

| Tùy chọn | Đại lượng được đếm |
|---|---|
| `-l` | Ký tự newline, thường là LF trong tệp văn bản Linux |
| `-w` | Các chuỗi không rỗng được phân cách theo khoảng trắng và quy tắc locale tương ứng |
| `-c` | Byte |
| `-m` | Ký tự theo locale/encoding đang dùng |

Không có tùy chọn, `wc` thông thường in các số newline, từ và byte theo thứ tự tương ứng. Với nhiều tệp, nó thường thêm một dòng tổng. Khi chỉ cần một đại lượng, chỉ định tùy chọn đó để đầu ra dễ đọc.

```bash
wc -l -- tep.txt
wc -w -- tep.txt
wc -c -- tep.txt
```

Muốn lấy dữ liệu qua stdin để không có tên tệp trong dòng kết quả:

```bash
wc -l < tep.txt
```

Một số dạng hiển thị vẫn có thể đệm khoảng trắng. Trong script, đừng coi hình thức căn cột là một phần giá trị số. Các đơn vị được mô tả trong [wc(1)](https://man7.org/linux/man-pages/man1/wc.1%40%40coreutils.html).

### 6.1. Tệp có đoạn cuối chưa có newline

```bash
printf 'alpha\nbeta' | wc -l
```

Kết quả là `1`, vì chỉ có một LF giữa `alpha` và `beta`. Màn hình trông như có hai dòng nội dung, nhưng `wc -l` đang đếm newline.

Nếu thêm LF cuối:

```bash
printf 'alpha\nbeta\n' | wc -l
```

kết quả là `2`.

Vì vậy, dùng `wc -l` làm số bản ghi chỉ phù hợp khi định dạng bảo đảm mỗi bản ghi được kết thúc bằng một newline và không có một bản ghi chứa nhiều dòng. Một sự kiện stack trace nhiều dòng hoặc một bản ghi JSON nhiều dòng không được đếm đúng theo nghĩa “sự kiện” chỉ bằng lệnh đó.

### 6.2. Đếm từ không phải phân tích ngôn ngữ hoặc cấu trúc dữ liệu

```bash
printf 'a,b c\n' | wc -w
```

Theo quy tắc thông thường, kết quả là `2`: `a,b` là một đơn vị không có khoảng trắng, còn `c` là đơn vị thứ hai. Dấu phẩy không tự biến chuỗi thành nhiều trường CSV đối với `wc -w`.

Trong tiếng Việt, các âm tiết có khoảng trắng có thể bị đếm thành nhiều đơn vị, dù về ngôn ngữ chúng thuộc một từ ghép. Cần diễn giải kết quả là số “word” theo quy tắc công cụ, không tự gọi đó là số từ vựng hay số trường dữ liệu của ứng dụng.

### 6.3. Byte và ký tự khác nhau với UTF-8

Ký tự `é` dạng tiền tổ hợp được mã hóa bằng hai byte UTF-8. Nếu theo sau là LF, dữ liệu có ba byte nhưng hai ký tự được nhận diện trong một locale UTF-8 phù hợp.

Có thể tạo đúng các byte ấy bằng Bash `printf`:

```bash
printf '\303\251\n' | wc -c
```

Kết quả là `3`. Với locale UTF-8 hợp lệ của máy, chẳng hạn `C.UTF-8` thường có trên Ubuntu:

```bash
printf '\303\251\n' | LC_ALL=C.UTF-8 wc -m
```

kết quả mong đợi là `2`. Dùng `locale -a` để xem các locale được cung cấp nếu môi trường không chấp nhận tên đó. Locale `C` thuần túy không phải môi trường để giả định diễn giải mọi byte như Unicode UTF-8.

`wc -m` cũng không phải phép đếm ký tự người đọc nhìn thấy trong mọi trường hợp: một dấu kết hợp hoặc chuỗi emoji có thể gồm nhiều thành phần được mã hóa. Với dữ liệu có yêu cầu Unicode chuyên biệt, chọn cách đếm đúng đơn vị đó.

## 7. Giữ dữ liệu nguồn và kiểm tra pipeline

Những công cụ trong bài thường ghi kết quả ra stdout. Để giữ kết quả, chuyển hướng sang một tên khác với nguồn:

```text
sort -- nguon.txt > ket-qua-da-sap-xep.txt
```

Không dùng dạng `sort nguon.txt > nguon.txt` để sửa tại chỗ. Shell có thể làm rỗng tệp đích của `>` trước khi `sort` kịp đọc dữ liệu nguồn. Nếu thực sự cần sắp trực tiếp cùng tên, đọc cơ chế `sort -o` của bản đang dùng và giữ một bản nguồn phù hợp; bài thực hành không cần làm vậy.

Một pipeline có thể in `0` từ `wc` dù đầu vào bị lỗi, chẳng hạn công cụ đọc tệp phía trước không mở được nguồn. Theo thiết lập thông thường của Bash, mã thoát pipeline lấy từ lệnh cuối nếu `pipefail` không bật.

Trong một tác vụ cần kiểm tra trạng thái cả chuỗi, có thể dùng `set -o pipefail` trong phạm vi shell hoặc subshell được quản lý. Vẫn phải đọc stderr và kiểm tra dữ liệu đầu vào. Không coi một bảng rỗng hoặc con số `0` là bằng chứng chắc chắn rằng hệ thống không có sự kiện.

Các biến môi trường đặt trước một lệnh chỉ áp dụng trực tiếp cho lệnh ấy. Khi muốn cùng quy tắc locale cho cả pipeline, có thể đặt trong subshell:

```bash
(
    export LC_ALL=C
    sort -- tep-ten-dich-vu.txt | uniq -c | sort -k1,1nr -k2,2
)
```

Lệnh bên trong sử dụng locale đã đặt; shell bên ngoài không bị thay đổi biến đó bởi khối này. Đường dẫn `tep-ten-dich-vu.txt` ở đây là tên minh họa; phần thực hành sau dùng tệp thật đã chuẩn bị.

## 8. Thực hành với 12 lượt xuất hiện tên dịch vụ

### 8.1. Tạo tập dữ liệu

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    cat > "$thu_muc_lab/services.txt" <<'EOF'
ssh
nginx
ssh
cron
nginx
nginx
ssh
systemd
cron
ssh
nginx
cron
EOF
    printf '%s\n' 8 120 25 3 > "$thu_muc_lab/numbers.txt"
    printf 'nginx 120\nssh 8\ncron 25\nnginx 3\n' > "$thu_muc_lab/latency.txt"
    printf 'alpha\nbeta' > "$thu_muc_lab/no-final-newline.txt"
    printf '\303\251\n' > "$thu_muc_lab/utf8.txt"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các thao tác chuẩn bị thành công và biến chứa đúng đường dẫn tạm được tạo. Giữ cùng phiên shell. Các tên trong `services.txt` đều là chữ ASCII; mỗi tên một dòng có LF cuối, không có dòng rỗng hoặc khoảng trắng thừa.

Dữ liệu chỉ đại diện các lượt xuất hiện giả định. Một dòng không tự chứng minh một lần dịch vụ khởi động hay một lỗi vận hành; ý nghĩa “lượt xuất hiện” là định nghĩa được dùng riêng cho bài.

### 8.2. Đề bài A: so sánh thứ tự văn bản với thứ tự số

```bash
LC_ALL=C sort -- "$thu_muc_lab/numbers.txt"
LC_ALL=C sort -n -- "$thu_muc_lab/numbers.txt"
LC_ALL=C sort -k2,2n -- "$thu_muc_lab/latency.txt"
```

Dự đoán ba kết quả trước khi chạy. Giải thích vì sao lệnh thứ ba giữ tên dịch vụ đi cùng số đo, thay vì chỉ tách và sắp các số.

### 8.3. Đề bài B: vì sao uniq trực tiếp chưa đủ?

```bash
uniq -- "$thu_muc_lab/services.txt"
uniq -- "$thu_muc_lab/services.txt" | wc -l
```

Trong dữ liệu chỉ có một cặp `nginx` liền nhau. Dự đoán số dòng của kết quả sau `uniq`, rồi đối chiếu với số dịch vụ phân biệt thực sự.

### 8.4. Đề bài C: lập bảng tần suất

```bash
(
    export LC_ALL=C
    sort -- "$thu_muc_lab/services.txt" |
        uniq -c |
        sort -k1,1nr -k2,2
) > "$thu_muc_lab/counts.txt"

cat -- "$thu_muc_lab/counts.txt"
```

Yêu cầu bảng xếp số lần giảm dần. Khi bằng nhau, tên dịch vụ tăng dần theo locale C. Khoảng trắng căn cột không cần giống một ảnh chụp; số lần và tên mới là dữ kiện phải đúng.

Từ bảng, tính tổng các tần suất. Tổng ấy phải bằng số lượt đầu vào, nhưng đếm số dòng của bảng sẽ trả về một đại lượng khác.

### 8.5. Đề bài D: bốn kiểu đếm

Chạy lần lượt:

```bash
wc -l < "$thu_muc_lab/services.txt"
LC_ALL=C sort -u -- "$thu_muc_lab/services.txt" | wc -l
LC_ALL=C sort -- "$thu_muc_lab/services.txt" | LC_ALL=C uniq -d | wc -l
LC_ALL=C sort -- "$thu_muc_lab/services.txt" | LC_ALL=C uniq -u | wc -l
```

Gắn từng kết quả với câu hỏi:

1. Tổng số lượt xuất hiện là bao nhiêu?
2. Có bao nhiêu tên dịch vụ phân biệt?
3. Có bao nhiêu tên xuất hiện từ hai lần trở lên?
4. Có bao nhiêu tên chỉ xuất hiện đúng một lần?

Không gọi cả bốn con số là “số dòng unique”. Nêu đúng đơn vị trong kết luận.

### 8.6. Đề bài E: đếm đúng đơn vị dữ liệu

```bash
wc -l < "$thu_muc_lab/no-final-newline.txt"
wc -w < "$thu_muc_lab/no-final-newline.txt"
wc -c < "$thu_muc_lab/no-final-newline.txt"
wc -c < "$thu_muc_lab/utf8.txt"
```

Nếu locale `C.UTF-8` hợp lệ trên máy:

```bash
LC_ALL=C.UTF-8 wc -m < "$thu_muc_lab/utf8.txt"
```

Giải thích riêng tại sao phần nội dung `alpha` và `beta` có hai đơn vị cách nhau bởi LF nhưng `wc -l` chỉ trả một newline. Sau đó phân biệt ba byte của `utf8.txt` với hai ký tự được nhận diện theo UTF-8.

## 9. Phần tự đối chiếu thực hành

**A:** Sắp văn bản cho `120`, `25`, `3`, `8`. Sắp số cho `3`, `8`, `25`, `120`. Sắp trường thời gian cho bốn dòng theo thứ tự `nginx 3`, `ssh 8`, `cron 25`, `nginx 120`. Khóa chỉ quyết định so sánh; cả dòng vẫn được giữ trong kết quả.

**B:** `uniq` trực tiếp bỏ một bản trong cặp `nginx` liền nhau, nên kết quả có 11 dòng. Nó vẫn giữ các tên lặp ở vị trí cách nhau, trong khi số tên phân biệt thực sự là 4. Đây là khác biệt giữa gom các nhóm liền kề và thống kê cả tập.

**C:** Bảng tần suất theo yêu cầu:

```text
4 nginx
4 ssh
3 cron
1 systemd
```

Các số có thể được đệm khoảng trắng ở đầu. Tổng `4 + 4 + 3 + 1 = 12`. Hai mục có cùng số 4 được xếp theo tên, nên `nginx` đứng trước `ssh`. `wc -l` trên `counts.txt` cho 4, là số dòng tóm tắt, không phải tổng 12 lượt.

**D:** Kết quả lần lượt là:

| Câu hỏi | Kết quả |
|---|---:|
| Tổng số lượt xuất hiện | 12 |
| Số tên phân biệt | 4 |
| Số tên có lặp | 3 |
| Số tên chỉ có một lượt | 1 |

Tên chỉ xuất hiện một lần là `systemd`. Ba tên có lặp là `cron`, `nginx`, `ssh`. Nếu câu hỏi là số lượt dư sau khi giữ một lượt cho mỗi tên, kết quả là `12 - 4 = 8`, không phải 3.

**E:** `no-final-newline.txt` có một LF, hai đơn vị word và 10 byte: `alpha` có 5 byte, LF có 1 byte, `beta` có 4 byte. `utf8.txt` có 3 byte và được đếm là 2 ký tự khi dùng locale UTF-8 phù hợp.

Có thể kiểm thêm `services.txt` theo byte: bốn lần `ssh` đóng góp 12 byte tên, bốn lần `nginx` đóng góp 20, ba lần `cron` đóng góp 12, một lần `systemd` đóng góp 7. Tổng phần tên là 51; cộng 12 LF được 63 byte. Vì dữ liệu tên hoàn toàn ASCII, số ký tự theo UTF-8 cũng là 63. Đây là phép tính dựa trên đúng dữ liệu của bài, không phải công thức cố định cho mọi danh sách dịch vụ.

### Dọn dữ liệu đã tạo

Sau khi đọc kết quả, khi biến vẫn trỏ đúng thư mục thực hành:

```bash
rm -- "$thu_muc_lab/services.txt" "$thu_muc_lab/numbers.txt" "$thu_muc_lab/latency.txt" "$thu_muc_lab/no-final-newline.txt" "$thu_muc_lab/utf8.txt" "$thu_muc_lab/counts.txt"
rmdir -- "$thu_muc_lab"
```

Không cần xóa đệ quy. Nếu bạn chưa tạo `counts.txt` hoặc đã tạo thêm tệp, kiểm tra thông báo và danh sách còn lại; `rmdir` chỉ loại bỏ một thư mục rỗng.

## 10. Chọn pipeline từ câu hỏi cần trả lời

| Mục tiêu | Cách tiếp cận cơ bản |
|---|---|
| Xem các dòng theo thứ tự văn bản | `sort` với locale phù hợp |
| Xếp một trường số | `sort -k...n` với ranh giới khóa rõ ràng |
| Giữ một đại diện cho mỗi dòng phân biệt | `sort -u` theo tiêu chí so sánh đã xác định |
| Đếm số lần của mỗi dòng | Sắp để gom nhóm, sau đó `uniq -c` |
| Chỉ tìm các giá trị có lặp | Gom toàn bộ nhóm phù hợp, sau đó `uniq -d` |
| Chỉ tìm các giá trị có đúng một lượt | Gom toàn bộ nhóm phù hợp, sau đó `uniq -u` |
| Đếm bản ghi kết thúc bằng LF | `wc -l`, sau khi xác nhận định dạng một bản ghi một dòng |
| Đo dữ liệu theo byte | `wc -c` |
| Đếm ký tự theo encoding | `wc -m` với locale phù hợp |

Trên dữ liệu lớn, `sort` có thể cần không gian tạm và thời gian I/O đáng kể; `uniq` sau khi có nhóm phù hợp lại có thể xử lý tuần tự. Đừng tải toàn bộ dữ liệu vào trí nhớ hoặc tự tăng giới hạn bộ đệm nếu chưa xác định nút thắt và dung lượng khả dụng. Bắt đầu bằng một mẫu có dữ kiện rõ để kiểm tra quy tắc trước khi chạy toàn bộ tập.

Một kết quả thống kê có thể kiểm chứng cần ghi rõ đầu vào, đơn vị đếm, tiêu chí bằng nhau và quy tắc sắp xếp. Khi những điều đó đã rõ, các pipeline nhỏ bằng `sort`, `uniq` và `wc` đủ để trả lời nhiều câu hỏi vận hành Linux mà vẫn giải thích được từng bước tạo ra con số cuối.
