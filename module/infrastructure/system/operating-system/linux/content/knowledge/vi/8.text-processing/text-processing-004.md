# Chỉnh sửa luồng văn bản bằng sed

## Mục tiêu và phạm vi

`sed` giúp chọn dòng, thay nội dung và lọc văn bản theo một chương trình nhỏ. Trên Ubuntu, công cụ này hữu ích khi chuẩn bị đầu ra báo cáo, đọc một phần log hoặc tạo bản cấu hình đã biến đổi để kiểm tra. Điểm cần nắm là một phép thay thế không tự biết ý nghĩa của dữ liệu; bạn phải xác định đúng mẫu, phạm vi và cách kiểm chứng.

Sau bài học, bạn có thể:

- Giải thích việc `sed` đọc luồng, xử lý và in kết quả.
- Chọn dòng theo số, mẫu hoặc khoảng địa chỉ.
- Dùng `s///`, `p`, `d` và `-n` mà dự đoán được đầu ra.
- Phân biệt thay khớp đầu với thay mọi khớp trên một dòng.
- Sử dụng neo đầu/cuối dòng, nhóm và tham chiếu trong những biểu thức đơn giản.
- Xem trước, so sánh và chỉnh sửa bản sao có backup trước khi cân nhắc dữ liệu thật.

Ví dụ dùng Bash và GNU `sed` trên Ubuntu. Phần thực hành chỉ tạo tệp mẫu trong thư mục mới, không sửa cấu hình hệ thống hay tự áp dụng thay đổi vào dịch vụ đang chạy.

## 1. sed chỉnh luồng trước khi nói đến chỉnh tệp

Cú pháp cơ bản:

```bash
sed 'chuong_trinh_sed' input.txt
```

Đối với những lệnh đơn giản trong bài, có thể hình dung một chu kỳ:

```text
Đọc một dòng → đưa vào vùng xử lý → thực hiện các lệnh phù hợp
           → tự in kết quả nếu không bị tắt/bỏ → đọc dòng tiếp theo
```

Vùng xử lý thường gọi là pattern space. `sed` có khả năng xử lý nhiều dòng và vùng giữ phụ, nhưng bài này tập trung mô hình một dòng mỗi chu kỳ để dễ kiểm chứng.

Mặc định, kết quả đi ra stdout. Với các lệnh xem và thay thế được dùng trong bài, nguồn không bị viết lại nếu bạn không chọn cơ chế ghi. Mở một tệp bằng `sed` không đồng nghĩa nó đã bị sửa trên đĩa.

Tổng quan, tùy chọn và các lệnh được mô tả trong [GNU sed manual page](https://manpages.debian.org/bookworm/sed/sed.1.en.html).

### Nhận dữ liệu từ stdin

```bash
printf 'mode=dev\n' | sed 's/dev/prod/'
```

Kết quả:

```text
mode=prod
```

Bạn cũng có thể dùng chuyển hướng đầu vào:

```bash
sed 's/dev/prod/' < input.txt
```

Nếu không chỉ tệp và stdin là terminal, chương trình có thể chờ nhập. Đó chưa phải bằng chứng lệnh bị treo.

### Chương trình sed và đường dẫn là hai đối số khác nhau

Dùng nháy đơn cho một chương trình cố định để Bash không diễn giải ký hiệu bên trong như biến shell. Dùng nháy kép cho biến chứa đường dẫn:

```bash
sed 's/dev/prod/' -- "$file_path"
```

`--` kết thúc phần tùy chọn của GNU `sed`. Khi tên tệp đúng là `-`, dùng đường dẫn như `./-` để tránh ý nghĩa stdin của toán hạng đặc biệt đó.

## 2. Thay thế bằng s/mẫu/chuỗi_thay/

```bash
sed 's/old/new/' -- input.txt
```

Lệnh `s` tìm mẫu và thay phần khớp bằng nội dung mới. Với mô hình xử lý một dòng thông thường, không có cờ `g` thì thay lần khớp đầu tiên trong mỗi dòng được áp dụng, không phải chỉ một lần duy nhất cho toàn tệp.

Ví dụ:

```bash
printf 'dev dev\ndev\n' | sed 's/dev/prod/'
```

cho:

```text
prod dev
prod
```

Thêm `g`:

```bash
printf 'dev dev\ndev\n' | sed 's/dev/prod/g'
```

cho:

```text
prod prod
prod
```

Trong ngữ cảnh này, `g` mở rộng số lần thay trên từng vùng xử lý. Nó không tự biến chương trình thành một parser nhiều dòng hay chỉ dẫn rằng mọi phần tệp phải đổi.

### Dòng không khớp vẫn được in

```bash
printf 'mode=dev\nenabled=yes\n' | sed 's/dev/prod/'
```

Dòng `enabled=yes` không bị thay nhưng vẫn xuất hiện. Đây là kết quả của cơ chế tự in, không có nghĩa mẫu đã khớp cả hai dòng.

### Dùng delimiter khác để đọc đường dẫn dễ hơn

Ký tự ngăn của lệnh `s` không bắt buộc là `/`. Với một đường dẫn có nhiều dấu gạch chéo, có thể dùng:

```bash
sed 's#/srv/app/v1#/srv/app/v2#g' -- input.txt
```

Chọn `#` làm delimiter làm đường dẫn dễ đọc hơn. Điều đó không tắt ý nghĩa regex của mẫu; nếu mẫu có dấu chấm hoặc ký tự đặc biệt khác, vẫn phải cân nhắc cách khớp.

Không chọn một delimiter rồi giả định nó không bao giờ xuất hiện trong dữ liệu động. Với giá trị lấy từ bên ngoài, cần xử lý đúng cả ngữ cảnh regex, replacement và delimiter.

## 3. Địa chỉ quyết định dòng nào nhận lệnh

Không có địa chỉ thì lệnh được xét cho mọi dòng. Đặt địa chỉ trước lệnh để giới hạn phạm vi.

| Địa chỉ hoặc chương trình | Ý nghĩa cơ bản |
|---|---|
| `3` | Dòng 3 |
| `$` | Dòng cuối |
| `2,5` | Khoảng từ dòng 2 đến dòng 5, gồm hai đầu |
| `/ERROR/` | Những dòng có nội dung khớp mẫu ERROR |
| `2s/dev/prod/` | Chỉ thay trên dòng 2 |
| `/^mode=/s/dev/prod/` | Chỉ xét thay trên các dòng khớp địa chỉ mode |

Ví dụ:

```bash
sed '2s/dev/prod/' -- input.txt
```

Chỉ dòng 2 có cơ hội bị thay, nhưng các dòng khác vẫn được in như ban đầu. Địa chỉ giới hạn thao tác; nó không tự tắt đầu ra của các dòng ngoài phạm vi.

### Khoảng theo mẫu

```bash
sed -n '/^BEGIN$/,/^END$/p' -- input.txt
```

Với các dòng marker đứng riêng theo cấu trúc này, lệnh in từ dòng BEGIN đến dòng END, kể cả hai marker. Nếu không gặp điểm kết thúc sau điểm bắt đầu, vùng được chọn có thể kéo dài tới cuối luồng.

Trong khoảng có địa chỉ kết thúc dạng regex, việc kiểm tra regex kết thúc bắt đầu sau dòng đã mở khoảng. Đừng suy ra hai mẫu cùng nằm trên một dòng sẽ luôn tạo một khoảng chỉ một dòng. Quy tắc chọn khoảng được giải thích trong mục Range Addresses của [GNU sed manual](https://www.gnu.org/software/sed/manual/sed.pdf).

Với nhiều tệp đầu vào, GNU `sed` thông thường có thể coi chúng là một luồng liên tục. Nếu mục tiêu là theo số dòng từng tệp, kiểm tra chế độ phù hợp; các bài thực hành ở đây dùng một tệp tại mỗi bước.

## 4. -n, p và d: điều khiển phần được in

### 4.1. p in thêm một lần

```bash
sed '2p' -- input.txt
```

Tự in mặc định vẫn bật, nên dòng 2 được in bởi `p` rồi có thể được in thêm khi kết thúc chu kỳ. Nếu thấy một dòng xuất hiện hai lần, hãy kiểm tra cơ chế in trước khi kết luận nguồn có bản ghi trùng.

Để chỉ in phần được chọn, dùng `-n`:

```bash
sed -n '2p' -- input.txt
sed -n '2,4p' -- input.txt
sed -n '$p' -- input.txt
sed -n '/^ERROR/p' -- input.txt
```

`-n` tắt tự in, còn `p` là yêu cầu in rõ ràng. Không phải cứ có `-n` thì mọi dòng không khớp đều bị xóa khỏi nguồn; bạn chỉ đang kiểm soát đầu ra.

### 4.2. d bỏ dòng khỏi đầu ra của chu kỳ

```bash
sed '/^DEBUG/d' -- input.txt
```

Những dòng khớp bị loại khỏi vùng xử lý và chu kỳ hiện tại kết thúc. Các dòng còn lại được in theo cơ chế mặc định.

Chỉ với cách gọi này, không có `-i` hay thao tác ghi khác, nguồn chưa bị sửa. Nếu ghi kết quả ra một tệp mới, tệp mới là phiên bản đã lọc.

### 4.3. Lọc dòng chú thích và dòng trắng của một định dạng đã biết

```bash
sed -e '/^[[:blank:]]*#/d' -e '/^[[:blank:]]*$/d' -- input.txt
```

Trong mô hình văn bản đơn giản đang xét:

- Mẫu đầu chọn những dòng có thể có dấu cách/tab trước `#`.
- Mẫu sau chọn dòng chỉ chứa dấu cách/tab hoặc rỗng.

Không dùng quy tắc này cho mọi định dạng. Dấu `#` có thể có ý nghĩa khác trong một ngôn ngữ, và khoảng trắng có thể quan trọng. “Lọc cho báo cáo dễ đọc” khác với “tạo cấu hình hợp lệ để dịch vụ sử dụng”.

## 5. Regex cần đủ hẹp để đúng yêu cầu

Theo mặc định, `sed` dùng biểu thức chính quy cơ bản, gọi là BRE. Tùy chọn `-E` chọn biểu thức chính quy mở rộng, gọi là ERE. Một số ký hiệu nhóm và phép lặp có cách viết khác giữa hai chế độ.

Các thành phần thường dùng:

| Ký hiệu | Ý nghĩa định hướng |
|---|---|
| `^` | Neo đầu vùng/dòng trong mô hình thông thường |
| `$` | Neo cuối vùng/dòng trong mô hình thông thường |
| `.` | Một ký tự theo chế độ regex và locale |
| `*` | Lặp phần đứng trước từ 0 lần trở lên |
| `[0-9]` | Một chữ số trong phạm vi ASCII của ví dụ |
| `[[:blank:]]` | Ký tự trắng ngang như space/tab |
| `+` trong ERE | Lặp phần đứng trước ít nhất một lần |
| `( ... )` trong ERE | Nhóm bắt theo cấu trúc biểu thức |

### Thay một khóa cụ thể

Giả sử yêu cầu là đổi đúng dòng `mode=dev` thành `mode=prod`. Mẫu hẹp:

```bash
sed 's/^mode=dev$/mode=prod/' -- app.conf
```

Nó không tự thay các dòng:

```text
# mode=dev is only comment
mode_label=dev
message=dev dev
```

Còn `s/dev/prod/g` sẽ thay mọi chỗ có chuỗi dev khớp, kể cả những vị trí ngoài khóa cần đổi. Thay thế toàn cục không tự mang nghĩa “sửa toàn bộ cấu hình đúng cách”.

Mẫu neo chính xác cũng có giới hạn: dòng có khoảng trắng đầu/cuối hoặc chú thích cùng dòng sẽ không khớp như bạn mong nếu chưa đưa chúng vào quy tắc. Trước khi mở rộng mẫu, kiểm tra cấu trúc thật và cú pháp ứng dụng.

### Dấu chấm literal khác dấu chấm regex

Nếu cần khớp hostname `node.example`, dấu chấm trong mẫu phải được diễn đạt như dấu chấm literal, chẳng hạn `node\.example`. Nếu dùng `node.example` không escape, dấu `.` có thể khớp một ký tự khác.

Một mẫu quá rộng có thể tạo đầu ra nhìn hợp lý nhưng sửa sai dữ liệu. Dùng dữ liệu thử có cả trường hợp phải khớp và trường hợp phải giữ nguyên để đối chiếu.

## 6. Replacement có ký hiệu riêng: & và tham chiếu nhóm

### 6.1. & là toàn bộ phần vừa khớp

```bash
printf 'red blue\n' | sed 's/red/[&]/'
```

Kết quả:

```text
[red] blue
```

Trong phần thay thế, `&` không phải ký tự thường; nó đại diện phần regex vừa khớp. Nếu muốn đưa dấu `&` literal vào kết quả:

```bash
printf 'red blue\n' | sed 's/red/X\&Y/'
```

cho `X&Y blue`.

Dấu gạch chéo ngược và delimiter cũng cần được hiểu theo ngữ cảnh. Không lấy một giá trị tùy ý chèn vào replacement rồi giả định nó chỉ được in nguyên.

### 6.2. Bắt nhóm với -E

Với bản ghi đơn giản gồm khóa chữ thường/gạch dưới và giá trị là chữ số:

```bash
printf 'retries=3\n' | sed -E 's/^([a-z_]+)=([0-9]+)$/\1:\2/'
```

Kết quả:

```text
retries:3
```

Nhóm 1 bắt tên khóa; nhóm 2 bắt giá trị. `\1` và `\2` đưa nội dung đã bắt vào đầu ra. Bạn đang giữ lại dữ liệu phù hợp thay vì viết lại số 3 cố định cho mọi dòng.

Trong ví dụ dùng `-E`, dấu ngoặc không escape tạo nhóm. Nếu chuyển sang BRE mà giữ nguyên mọi ký hiệu, nghĩa có thể khác. Hãy chọn một chế độ rõ ràng cho toàn chương trình và kiểm tra với ví dụ nhỏ.

### Hai tầng xử lý: shell rồi sed

Nháy đơn giúp giữ `\1`, `$` và những ký hiệu khác không bị shell diễn giải trước. Nếu cần dùng biến động, nháy kép chỉ giải quyết một phần ở tầng shell; giá trị còn có thể mang ý nghĩa regex, replacement hoặc delimiter khi `sed` đọc nó.

Với dữ liệu động phức tạp hoặc không tin cậy, không dựng mã `sed` bằng cách nối chuỗi thiếu kiểm soát. Dùng cách truyền dữ liệu hoặc công cụ phù hợp với yêu cầu, và không dùng `eval` để “sửa” vấn đề quote.

## 7. Nhiều lệnh và tệp chương trình sed

### 7.1. -e thêm các bước theo thứ tự

```bash
sed -e 's/^mode=dev$/mode=prod/' -e 's#^path=/srv/app/v1$#path=/srv/app/v2#' -- app.conf
```

Các lệnh được áp dụng lần lượt trong chu kỳ. Một lệnh sau có thể nhìn thấy nội dung đã đổi bởi lệnh trước; chúng không phải các lượt đọc độc lập trên nguyên bản.

Ví dụ:

```bash
printf 'down up\n' | sed -e 's/down/up/g' -e 's/up/ready/g'
```

cho `ready ready`. Lệnh thứ hai cũng tác động đến phần `up` vừa được lệnh thứ nhất tạo ra.

### 7.2. -f đọc chương trình từ tệp

Khi số bước tăng, đặt mỗi lệnh trong một tệp chương trình làm việc đọc lại dễ hơn. Ví dụ một tệp `cleanup.sed` chứa:

```sed
/^[[:blank:]]*#/d
/^[[:blank:]]*$/d
s#^path=/srv/app/v1$#path=/srv/app/v2#
```

Chạy:

```bash
sed -f cleanup.sed -- app.conf
```

`cleanup.sed` là mã lệnh cho trình thông dịch `sed`, không chỉ là dữ liệu cấu hình vô hại. `sed` còn có các lệnh hoặc cờ có thể đọc, ghi tệp hay gọi chương trình ngoài. Những ví dụ trong bài không dùng các chức năng đó, nhưng không chạy một script lạ chỉ vì dòng gọi không có `-i`.

Khi chỉ muốn thử các phép lọc được cho phép trong GNU `sed`, tùy chọn `--sandbox` có thể hỗ trợ chặn các nhóm lệnh `e`, `r`, `w`. Nó không thay thế việc hiểu chương trình và không tự kiểm chứng đúng nội dung nghiệp vụ.

## 8. Xem trước, so sánh và hiểu -i

### 8.1. Bắt đầu bằng đầu ra mới

Một quy trình dễ kiểm chứng:

1. Xác nhận đúng tệp nguồn và yêu cầu thay đổi.
2. In những dòng dự kiến khớp, kiểm tra số lượng và các dòng cần giữ.
3. Chạy phép biến đổi ra stdout hoặc một tệp đích mới.
4. So sánh trước/sau và kiểm tra định dạng theo ứng dụng.
5. Chỉ sau đó mới quyết định cách áp dụng có backup và hoàn tác.

Ví dụ xem dòng khớp cùng số dòng nguồn:

```bash
sed -n '/^mode=dev$/=' -- app.conf
sed -n '/^mode=dev$/p' -- app.conf
```

Mã kết thúc `0` của một phép thay thế thông thường không chứng minh mẫu đã khớp hoặc có đúng một dòng được đổi. Một tệp không chứa mẫu vẫn có thể được xử lý thành công và giữ nguyên. Cần kiểm tra dữ liệu trước/sau theo mục tiêu.

Không dùng `sed '...' input.txt > input.txt`: shell có thể làm rỗng tệp đích trước khi `sed` đọc. Khi chọn tệp mới, cũng kiểm tra nó chưa chứa dữ liệu cần giữ.

### 8.2. -i là thao tác ghi vào đường dẫn nguồn

Trong GNU `sed`, ví dụ:

```text
sed -i.before 'chương_trình_đã_kiểm_chứng' tệp_bản_sao
```

chỉnh đường dẫn đầu vào và tạo backup có hậu tố `.before`. Đây là sơ đồ cú pháp, không chạy nguyên các chữ mô tả làm tên thật.

GNU `sed` thực hiện cơ chế tệp tạm rồi thay đường dẫn kết quả. Điều này có thể ảnh hưởng quan hệ liên kết; không coi `-i` là cách sửa nguyên inode giữ mọi quan hệ hard link hoặc symbolic link. Cách xử lý backup và rủi ro kết hợp `-n` với `-i` được mô tả trong mục Command-Line Options của [GNU sed manual](https://www.gnu.org/software/sed/manual/sed.pdf).

Các điểm cần nhớ:

- Không có suffix backup thì `-i` không tự tạo một bản trước sửa để bạn dùng lại.
- Chạy lại cùng suffix có thể thay bản backup từ lần trước; chọn tên và quản lý phiên bản có chủ đích.
- Kết hợp `-n` với `-i` mà không in nội dung cần giữ có thể tạo tệp kết quả rỗng.
- Quyền ghi tệp, quyền ở thư mục cha, loại đối tượng và cách ứng dụng quản lý cấu hình đều có liên quan.
- Cú pháp tùy chọn in-place giữa GNU và những hệ khác có thể khác; bài lab dùng GNU trên Ubuntu.

Backup hỗ trợ quay lại nhưng không thay bước xác nhận phạm vi sửa. Một thay đổi cấu hình còn cần kiểm tra bằng công cụ ứng dụng trước khi reload hoặc restart dịch vụ.

## 9. Thực hành trên cấu hình giả lập

### 9.1. Tạo thư mục và dữ liệu mẫu

Trong Bash:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-sed.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi lệnh thành công và biến trỏ đến thư mục mới. Nếu biến rỗng hoặc công cụ báo lỗi, dừng; không thay bằng thư mục cấu hình thật.

Tạo một tệp giả lập:

```bash
cat > "$lab_root/app.conf" <<'CONFIG'
# Demo config
mode=dev
path=/srv/app/v1
retries=3

# mode=dev is only comment
mode_label=dev
message=dev dev
enabled=yes
CONFIG
```

Nguồn này có 9 dòng, với dòng 5 rỗng. Đây không phải cấu hình thật của một dịch vụ Ubuntu.

Tạo log văn bản mẫu:

```bash
printf 'INFO boot\nWARN retry retry\nERROR connection failed\nINFO recovered\nERROR disk check failed\n' > "$lab_root/app.log"
```

### 9.2. Chọn dòng và đọc cơ chế in

```bash
sed -n '2,4p' -- "$lab_root/app.log"
sed -n '$p' -- "$lab_root/app.log"
sed -n '/^ERROR/p' -- "$lab_root/app.log"
```

Ghi những dòng được chọn. Sau đó thử:

```bash
sed '2p' -- "$lab_root/app.log"
```

Giải thích vì sao dòng thứ 2 xuất hiện thêm một lần. Kiểm tra lại nguồn nếu cần bằng `cat -n`; không sửa log để loại một bản sao chỉ được tạo ở đầu ra.

### 9.3. Thay một lần và thay toàn bộ trên dòng

```bash
sed 's/retry/again/' -- "$lab_root/app.log"
sed 's/retry/again/g' -- "$lab_root/app.log"
```

So sánh riêng dòng WARN của hai kết quả. Các dòng không khớp có được giữ ở stdout không?

Xem một phép thay quá rộng trên cấu hình, chỉ ra stdout:

```bash
sed 's/dev/prod/g' -- "$lab_root/app.conf"
```

Chỉ rõ những dòng ngoài khóa `mode` bị ảnh hưởng. Sau đó dùng mẫu đúng yêu cầu:

```bash
sed -n '/^mode=dev$/=' -- "$lab_root/app.conf"
sed 's/^mode=dev$/mode=prod/' -- "$lab_root/app.conf" > "$lab_root/app-preview.conf"
diff -u -- "$lab_root/app.conf" "$lab_root/app-preview.conf"
```

Kết quả `diff` có thay đổi là điều mong đợi. Với `diff`, mã 1 biểu thị tệp khác nhau, không tự là lỗi công cụ; mã lớn hơn 1 cần điều tra. Kiểm tra chỉ một dòng nội dung được đổi và các trường hợp cần giữ còn nguyên.

### 9.4. Tạo và chạy chương trình nhiều lệnh

```bash
cat > "$lab_root/cleanup.sed" <<'SED'
/^[[:blank:]]*#/d
/^[[:blank:]]*$/d
s#^path=/srv/app/v1$#path=/srv/app/v2#
SED

sed -f "$lab_root/cleanup.sed" -- "$lab_root/app.conf" > "$lab_root/app-cleaned.conf"
cat -n -- "$lab_root/app-cleaned.conf"
```

Chương trình bỏ các dòng chú thích đầu dòng, bỏ dòng rỗng theo mô hình, rồi đổi đúng giá trị path. Nó không đổi `mode=dev` vì không có lệnh tương ứng trong chương trình này.

### 9.5. Thử replacement và nhóm

```bash
printf 'red blue\n' | sed 's/red/[&]/'
printf 'red blue\n' | sed 's/red/X\&Y/'
printf 'retries=3\n' | sed -E 's/^([a-z_]+)=([0-9]+)$/\1:\2/'
```

Dự đoán chính xác kết quả trước khi chạy. Phân biệt phần khớp toàn bộ với nội dung từng nhóm.

### 9.6. Chỉnh một bản sao bằng -i có backup

Tạo bản sao riêng và xác nhận nội dung:

```bash
cp -- "$lab_root/app.conf" "$lab_root/app-edit.conf"
cat -n -- "$lab_root/app-edit.conf"
```

Đây là lần chỉnh đầu tiên trên bản sao mới. Trước khi chạy, đảm bảo chưa có `app-edit.conf.before` từ lần thử khác; nếu có, giữ nó và chọn tên bản sao mới thay vì ghi đè lịch sử.

```bash
sed -i.before 's/^mode=dev$/mode=prod/' -- "$lab_root/app-edit.conf"
ls -l -- "$lab_root/app-edit.conf" "$lab_root/app-edit.conf.before"
diff -u -- "$lab_root/app-edit.conf.before" "$lab_root/app-edit.conf"
```

Xác nhận backup chứa giá trị dev, bản chỉnh chứa prod và các dòng khác giữ nguyên. Nguồn `app.conf` không tham gia thao tác in-place và phải còn nguyên.

Hoàn tác đúng bản sao đã chỉnh:

```bash
cp -- "$lab_root/app-edit.conf.before" "$lab_root/app-edit.conf"
diff -u -- "$lab_root/app-edit.conf.before" "$lab_root/app-edit.conf"
```

Không có khác biệt và mã 0 của `diff` ở đây là kết quả mong đợi. Đây là phục hồi dữ liệu mẫu, chưa phải hướng dẫn áp dụng cho một tệp hệ thống có metadata, liên kết hoặc dịch vụ cần phối hợp riêng.

### 9.7. Báo cáo ngắn

Nêu chương trình đã dùng, nguồn, đích, các dòng dự kiến thay đổi, kết quả so sánh và cách hoàn tác. Phân biệt rõ xem trước qua stdout với chỉnh đường dẫn bằng `-i`.

Bài không yêu cầu xóa đệ quy thư mục lab hoặc sửa một cấu hình thật sau khi hoàn thành. Có thể giữ dữ liệu mẫu để đối chiếu; thư mục tạm không bảo đảm lưu lâu dài.

## 10. Bài tập tự giải

### Câu 1 — Phạm vi thay thế

Nguồn gồm hai dòng `dev dev` và `dev`. Dự đoán đầu ra của `s/dev/prod/` và `s/dev/prod/g`. Lệnh không có `g` có chỉ thay một lần trong toàn tệp không?

### Câu 2 — In thêm hay chỉ in phần chọn

Vì sao `sed '3p'` có thể in dòng 3 hai lần? Nếu chỉ muốn dòng 3 thì sửa cách gọi thế nào? Nếu muốn bỏ dòng 3 khỏi đầu ra nhưng giữ các dòng khác, dùng lệnh nào?

### Câu 3 — Mẫu cấu hình hẹp

Yêu cầu chỉ đổi đúng dòng `mode=dev`, giữ nguyên `mode_label=dev` và dòng chú thích. Viết một phép thay phù hợp với định dạng không có khoảng trắng quanh `=`. Nếu nguồn có hai dòng `mode=dev`, mã kết thúc 0 có chứng minh chỉ một dòng bị đổi không?

### Câu 4 — Ký hiệu trong replacement

Đầu vào là `red blue`. So sánh kết quả của `s/red/[&]/` và `s/red/X\&Y/`. Vì sao dấu `&` có hai ý nghĩa tùy cách viết?

### Câu 5 — Thứ tự nhiều lệnh

Vì sao pipeline sed có hai biểu thức lần lượt đổi `down` thành `up`, rồi `up` thành `ready` có thể làm cả giá trị down gốc trở thành ready? Làm sao kiểm chứng trước khi áp dụng dữ liệu thật?

### Câu 6 — Đầu ra rỗng với in-place

Một người thêm `-n` vì muốn lệnh im lặng rồi kết hợp với `-i`, nhưng chương trình không có lệnh in nội dung. Vì sao đây không phải cách đúng để “ẩn thông báo khi sửa”? Cần phân biệt đầu ra dữ liệu với thông báo lỗi như thế nào?

### Câu 7 — Khoảng theo marker

Với chương trình `sed -n '/^BEGIN$/,/^END$/p'`, chuyện gì có thể xảy ra nếu đã gặp BEGIN nhưng không còn END ở phần sau? Vì sao cần kiểm tra marker và phạm vi trước một phép xóa hoặc thay theo khoảng?

## 11. Hướng dẫn tự đối chiếu

### Kết quả chính của lab

| Thao tác | Kết quả cần quan sát |
|---|---|
| `-n '2,4p'` trên log | WARN retry retry; ERROR connection failed; INFO recovered |
| `-n '$p'` | ERROR disk check failed |
| `-n '/^ERROR/p'` | Hai dòng bắt đầu bằng ERROR |
| `'2p'` không có `-n` | Tất cả dòng được in và dòng 2 xuất hiện thêm một lần |
| Thay retry không có `g` | WARN again retry |
| Thay retry có `g` | WARN again again |
| `s/dev/prod/g` trên cấu hình | Còn ảnh hưởng chú thích, mode_label và message ngoài yêu cầu hẹp |
| Thay `^mode=dev$` | Chỉ dòng khóa mode chính xác được đổi trong dữ liệu mẫu |
| Chương trình cleanup | Còn 6 dòng nội dung, path là /srv/app/v2, mode vẫn là dev |
| Chỉnh bản sao có backup | Có bản trước sửa và bản kết quả để đối chiếu |
| Hoàn tác bản sao | Bản chỉnh giống backup; nguồn app.conf giữ nguyên xuyên suốt |

Nội dung `app-cleaned.conf` mong đợi:

```text
mode=dev
path=/srv/app/v2
retries=3
mode_label=dev
message=dev dev
enabled=yes
```

Ba ví dụ replacement lần lượt cho `[red] blue`, `X&Y blue` và `retries:3`.

### Gợi ý bài tập

**Câu 1.** Không có `g` cho `prod dev` ở dòng đầu và `prod` ở dòng sau. Có `g` cho `prod prod` rồi `prod`. Không có `g` vẫn có thể thay lần đầu trên mỗi dòng được xử lý, không chỉ một lần toàn tệp.

**Câu 2.** `p` in rõ ràng trong khi tự in vẫn bật. Dùng `sed -n '3p'` để chỉ in dòng 3. Dùng `sed '3d'` để bỏ dòng 3 khỏi đầu ra; với các cách gọi chỉ xem này, nguồn chưa bị sửa.

**Câu 3.** Dùng `s/^mode=dev$/mode=prod/` cho định dạng được nêu. Nếu có hai dòng khớp, cả hai có thể bị đổi. Mã 0 không xác nhận số lượng khớp; phải kiểm tra trước/sau và yêu cầu cấu trúc của ứng dụng.

**Câu 4.** Dạng đầu dùng `&` để đưa phần khớp `red` vào giữa ngoặc vuông. Dạng sau escape `&` để in dấu literal, tạo `X&Y`. Replacement là một ngữ cảnh có cú pháp riêng, không phải toàn bộ nội dung đều được giữ nguyên như chuỗi thường.

**Câu 5.** Các lệnh thực hiện theo thứ tự trên vùng xử lý hiện tại. Lệnh sau nhìn thấy phần up mới tạo, nên tiếp tục đổi nó. Thử với các trường hợp phải đổi và phải giữ, xem stdout và so sánh kết quả trước khi ghi vào nguồn thật.

**Câu 6.** `-n` tắt tự in dữ liệu kết quả, không phải tùy chọn chỉ tắt lời thông báo. Với in-place, phần kết quả không được in có thể không được giữ, làm tệp rỗng. Thông báo chẩn đoán thường thuộc stderr, còn dữ liệu biến đổi thuộc stdout/cơ chế ghi kết quả; không trộn hai vai trò.

**Câu 7.** Phạm vi có thể kéo dài tới cuối luồng sau khi mở. Một giả định sai về marker làm thao tác theo khoảng ảnh hưởng nhiều dòng hơn dự định. Xem trước phạm vi, kiểm tra các điểm bắt đầu/kết thúc và giữ bản sao trước khi áp dụng thao tác ghi.

Một chương trình sed dễ kiểm chứng cần chỉ rõ dòng nào được chọn, mẫu nào được khớp, kết quả nào được in và dữ liệu nào được ghi. Khi bốn điều đó rõ ràng, bạn có thể dùng các phép biến đổi nhỏ mà vẫn giải thích được tác động của chúng.