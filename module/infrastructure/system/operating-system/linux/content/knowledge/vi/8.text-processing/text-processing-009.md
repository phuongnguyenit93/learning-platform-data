# Xử lý mã xuống dòng Windows, BOM và chuyển đổi bảng mã

Một tệp trông bình thường trong trình soạn thảo Windows có thể làm script Ubuntu báo lỗi trình thông dịch, khiến grep không khớp cuối dòng hoặc đưa ký tự lạ vào tên khóa cấu hình. Nguyên nhân có thể là CRLF, BOM hoặc cách giải mã byte. Ba yếu tố này liên quan tới biểu diễn văn bản nhưng không phải cùng một vấn đề và không được sửa bằng một lệnh xóa ký tự bất kỳ.

Bài thuộc chương Xử lý văn bản, thực hành bằng **Bash và các công cụ dòng lệnh trên Ubuntu**. Người học sẽ nhận diện byte xuống dòng, phân biệt BOM với mã hóa, chuyển đổi bằng dos2unix và iconv, rồi kiểm chứng đầu ra. Các thao tác chỉ áp dụng cho tệp mẫu trong thư mục tạm mới; bản nguồn được giữ nguyên để đối chiếu.

## 1. Ba câu hỏi độc lập về một tệp văn bản

| Câu hỏi | Ví dụ giá trị | Công cụ/biểu hiện liên quan |
| --- | --- | --- |
| Các dòng kết thúc bằng gì? | LF, CRLF, có thể trộn lẫn | `od`, `cat -A`, `dos2unix -i` |
| Đầu luồng có dấu nhận diện Unicode không? | Không BOM, UTF-8 BOM, UTF-16 BOM | Byte đầu tệp, cấu hình encoder |
| Các byte biểu diễn ký tự theo bảng mã nào? | UTF-8, UTF-16, ISO-8859-1, Windows-1258 | Nguồn xuất tệp, `iconv`, công cụ nhận diện |

Một tệp có thể đồng thời là **UTF-8, có BOM và dùng CRLF**. Một tệp khác có thể là **UTF-8, không BOM và dùng LF**. Đổi xuống dòng không nhất thiết đổi bảng mã; chuyển bảng mã cũng không nhất thiết chuẩn hóa xuống dòng.

Đuôi `.txt`, `.sh` hay `.conf` không xác định ba thuộc tính đó. Tệp từ Windows cũng không mặc định là UTF-16 hoặc luôn có CRLF: ứng dụng và lựa chọn khi lưu quyết định dữ liệu thực.

Đổi `LANG` trong shell chỉ thay môi trường mà tiến trình có thể dùng; nó không viết lại byte của tệp đã tồn tại. Chọn một phông chữ khác có thể sửa hình ảnh hiển thị, nhưng không loại CR trong nội dung hay phục hồi một ký tự đã bị thay bằng `?`.

## 2. CR, LF và CRLF ở mức byte

| Ký hiệu | Tên | Hex | Escape thường gặp |
| --- | --- | --- | --- |
| CR | Carriage Return | `0d` | `\r` |
| LF | Line Feed | `0a` | `\n` |
| CRLF | CR rồi LF | `0d 0a` | `\r\n` |

Văn bản Unix/Linux thường kết thúc dòng bằng LF. Nhiều định dạng và ứng dụng Windows dùng CRLF. Các hệ Mac cổ có quy ước CR đơn; không lấy điều đó để mô tả macOS hiện đại.

Trên Linux, nhiều công cụ tách dòng theo LF và có thể giữ CR ngay trước đó như một ký tự dữ liệu. Vì vậy:

```text
PORT=80 + CR + LF
```

có một ký tự CR sau chữ số 0 trước ranh giới dòng. Một regex yêu cầu `^PORT=80$` có thể không khớp như dự đoán nếu chương trình không tự xử lý CRLF theo cách người viết nghĩ.

Ký hiệu `^M` thường là **cách một công cụ hiển thị byte CR**, không phải hai ký tự literal `^` và `M` trong nguồn. Đừng tìm và thay hai ký tự đó nếu dữ liệu thật chứa byte `0d`.

Dòng bị bẻ trên màn hình do terminal hẹp cũng không chứng minh trong tệp có newline tại chỗ đó. Word wrap là hình thức hiển thị, khác ranh giới dòng được lưu thành byte.

## 3. Chuẩn bị các mẫu có byte biết trước

Tạo khu vực thực hành mới:

```bash
lab_text_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_text_dir"
```

Chỉ tiếp tục khi lệnh thành công. Giữ biến `lab_text_dir` trong cùng Bash trong suốt bài.

Tạo hai tệp cùng chữ alpha, beta nhưng khác newline:

```bash
printf 'alpha\r\nbeta\r\n' > "$lab_text_dir/windows.txt"
printf 'alpha\nbeta\n' > "$lab_text_dir/unix-reference.txt"
```

Tạo UTF-8 BOM kèm CRLF, và một tệp newline hỗn hợp:

```bash
printf '\357\273\277alpha\r\nbeta\r\n' \
  > "$lab_text_dir/bom-windows.txt"

printf 'alpha\r\nbeta\ngamma\r\n' > "$lab_text_dir/mixed.txt"
```

Các escape bát phân tạo byte BOM `ef bb bf`, nên mẫu không phụ thuộc editor tự thêm BOM. Nội dung alpha/beta là ASCII, cũng là UTF-8 hợp lệ.

Tạo nguồn UTF-16LE có BOM, chứa A và B, mỗi chữ ở một dòng CRLF:

```bash
printf '\377\376\101\000\015\000\012\000\102\000\015\000\012\000' \
  > "$lab_text_dir/utf16le-windows.txt"

printf 'A\nB\n' > "$lab_text_dir/ab-reference.txt"
```

Tạo nguồn biết trước là ISO-8859-1 chứa `café`, rồi CRLF:

```bash
printf 'caf\351\r\n' > "$lab_text_dir/latin1-windows.txt"
printf 'caf\303\251\n' > "$lab_text_dir/cafe-reference.txt"
```

Mẫu ISO-8859-1 dùng để minh họa một bảng mã nguồn đã được xác định, không phải khẳng định đó là bảng mã của tiếng Việt. Không đổi nhãn nguồn này thành Windows-1258 chỉ vì cả hai đều là mã một byte.

Các mốc đối chiếu:

| Tệp mẫu | Số byte | Đặc điểm đã tạo |
| --- | ---: | --- |
| `windows.txt` | 13 | ASCII/UTF-8, hai CRLF, không BOM |
| `unix-reference.txt` | 11 | Cùng chữ, hai LF, không BOM |
| `bom-windows.txt` | 16 | UTF-8 BOM 3 byte, hai CRLF |
| `utf16le-windows.txt` | 14 | UTF-16LE BOM 2 byte, A và B với CRLF |
| `ab-reference.txt` | 4 | UTF-8/ASCII, A và B với LF |
| `latin1-windows.txt` | 6 | ISO-8859-1, một CRLF |
| `cafe-reference.txt` | 6 | UTF-8, một LF |

Hai tệp cuối cùng cùng số byte nhưng khác mã hóa và newline. Số byte giống nhau không chứng minh nội dung byte hay định dạng giống nhau.

## 4. Quan sát trước khi chuyển đổi

Các lệnh đầu tiên nên chỉ đọc:

```bash
od -An -tx1 "$lab_text_dir/windows.txt"
od -An -tx1 -N 16 "$lab_text_dir/bom-windows.txt"
od -An -tx1 "$lab_text_dir/utf16le-windows.txt"
```

`windows.txt` phải có:

```text
61 6c 70 68 61 0d 0a 62 65 74 61 0d 0a
```

`bom-windows.txt` bắt đầu bằng `ef bb bf`, sau đó là toàn bộ dãy trên. Tệp UTF-16LE bắt đầu:

```text
ff fe 41 00 0d 00 0a 00 42 00 0d 00 0a 00
```

Những byte `00` xen trong mẫu UTF-16 là một phần biểu diễn ký tự. Xóa mọi byte NUL không phải một phép chuyển UTF-16 tổng quát; nó chỉ có thể làm vài chữ ASCII nhìn đúng tình cờ rồi phá các ký tự khác.

Với mẫu ASCII/UTF-8, xem cách hiển thị điều khiển:

```bash
cat -A -- "$lab_text_dir/windows.txt"
```

Kết quả thường có dạng:

```text
alpha^M$
beta^M$
```

`$` của cat là dấu minh họa cuối dòng, không phải byte `$` được thêm vào tệp. `cat -A` không phải phép kiểm tra trực quan tốt cho mọi chữ UTF-8: nó có thể biểu diễn byte nhiều ký tự theo cách khó đọc. Dùng `od` khi cần chứng minh chính xác dãy byte.

Nếu có `file`, có thể lấy nhận xét hỗ trợ:

```bash
file -- "$lab_text_dir/windows.txt" \
  "$lab_text_dir/bom-windows.txt" \
  "$lab_text_dir/utf16le-windows.txt"
```

Kết quả cụ thể có thể khác phiên bản. Nhận diện của công cụ là một manh mối từ nội dung, không thay tài liệu nguồn cho mọi trường hợp bảng mã cũ hoặc tệp ngắn mơ hồ.

## 5. BOM là gì và khi nào có thể gây vấn đề?

BOM là biểu diễn của U+FEFF tại đầu một luồng Unicode khi được dùng làm dấu nhận diện. Các chữ ký byte thường gặp:

| Byte đầu | Cách diễn giải thường gặp |
| --- | --- |
| `ef bb bf` | UTF-8 BOM |
| `ff fe` | UTF-16 little-endian, cần xét thêm byte để phân biệt UTF-32LE |
| `fe ff` | UTF-16 big-endian |
| `ff fe 00 00` | UTF-32 little-endian |
| `00 00 fe ff` | UTF-32 big-endian |

Không kết luận UTF-16LE chỉ từ hai byte `ff fe` khi còn khả năng đầu vào là UTF-32LE. Mẫu lab đã biết nguồn nên không có mơ hồ đó.

UTF-8 không có bài toán endian cho cách sắp byte của một đơn vị 16/32 bit; BOM UTF-8 chỉ làm dấu nhận diện. Nó không bắt buộc cho mọi UTF-8, và một số định dạng/ứng dụng yêu cầu hoặc không chấp nhận nó. [Unicode FAQ về BOM](https://www.unicode.org/faq/utf_bom.html) giải thích sự khác nhau này.

BOM có thể gây ảnh hưởng nếu chương trình coi nó là nội dung trước ký tự đầu:

- Header đầu tiên trở thành một chuỗi khác `service` dù nhìn gần giống.
- Khóa ở đầu tệp không khớp regex `^KEY=`.
- Script cần bắt đầu bằng `#!` nhưng có ba byte BOM đứng trước.
- Nối nhiều tệp có BOM tạo U+FEFF ở giữa dữ liệu.

Một tệp có BOM vẫn có thể là UTF-8 hoàn toàn hợp lệ. “Có BOM” không đồng nghĩa “encoding bị hỏng”. Việc bỏ hoặc giữ phải theo hợp đồng của ứng dụng nhận, không theo quy tắc xóa mọi thứ vô hình.

U+FEFF giữa nội dung không mặc định là BOM cần loại. Không tìm–xóa toàn cục mọi ký tự U+FEFF rồi gọi đó là “bỏ BOM đầu tệp”.

## 6. dos2unix: đổi newline sang một tệp mới

Kiểm tra công cụ:

```bash
command -v dos2unix
dos2unix --version
```

Nếu thiếu và máy Ubuntu thực hành cho phép cài gói:

```bash
sudo apt install dos2unix
```

Các thao tác dữ liệu bên dưới không cần quyền quản trị. Không dùng sudo để chuyển một tệp lab do chính mình sở hữu.

Xem thông tin mà không chuyển:

```bash
dos2unix -i "$lab_text_dir/windows.txt" \
  "$lab_text_dir/mixed.txt" "$lab_text_dir/bom-windows.txt"
```

Chọn chế độ **nguồn–đích mới**:

```bash
dos2unix -n "$lab_text_dir/windows.txt" \
  "$lab_text_dir/windows-lf.txt"
```

`-n` cần các cặp INFILE OUTFILE theo thứ tự. Không dùng wildcard làm một danh sách cặp đoán được; thứ tự mở rộng có thể không tương ứng với ý định.

Nếu chỉ gọi `dos2unix file`, chế độ thông thường sửa chính tệp đó. Bài dùng tệp mới để nguồn CRLF vẫn tồn tại và ta kiểm tra được kết quả. Tệp đích nên là tên mới đã chọn rõ, không trỏ về bản nguồn hoặc dữ liệu cũ cần giữ.

Kiểm chứng:

```bash
od -An -tx1 "$lab_text_dir/windows-lf.txt"
wc -c < "$lab_text_dir/windows-lf.txt"
cmp -- "$lab_text_dir/unix-reference.txt" "$lab_text_dir/windows-lf.txt"
```

Đầu ra cần có LF `0a`, không còn CR của các cặp CRLF, kích thước 11 byte và cmp hoàn thành thành công. Nguồn `windows.txt` vẫn 13 byte.

Một lệnh có thể bỏ qua tệp nhị phân hoặc symlink theo chính sách công cụ; vì vậy mã thành công chưa tự chứng minh mọi tệp trong một danh sách đã được chuyển. Đọc thông báo và kiểm tra đầu ra mong muốn. Không dùng `-f` để ép một nguồn chưa nhận diện rõ thành text.

Các chế độ thông tin, cặp nguồn–đích và chính sách BOM được mô tả trong [hướng dẫn dos2unix](https://dos2unix.sourceforge.io/dos2unix/man1/dos2unix.htm).

## 7. Chọn rõ giữ BOM hay loại BOM khi đổi dòng

Ở tệp **UTF-8 đã biết** của lab, chuyển CRLF sang LF và yêu cầu không ghi BOM:

```bash
dos2unix -r -n "$lab_text_dir/bom-windows.txt" \
  "$lab_text_dir/bom-removed-lf.txt"
```

Đối chiếu:

```bash
cmp -- "$lab_text_dir/unix-reference.txt" \
  "$lab_text_dir/bom-removed-lf.txt"
```

Kết quả phải giống 11 byte của bản chuẩn. `-r` ghi rõ chủ đích bỏ BOM; dos2unix thông thường cũng bỏ BOM khi chuyển sang newline Unix, nhưng viết rõ giúp người đọc không nhầm đó là một thao tác chỉ tác động CRLF.

Nếu ứng dụng nhận yêu cầu giữ BOM UTF-8:

```bash
dos2unix -b -n "$lab_text_dir/bom-windows.txt" \
  "$lab_text_dir/bom-kept-lf.txt"
```

Tệp này phải có 3 byte BOM cộng 11 byte dữ liệu LF, tổng 14 byte. Chỉ `.bom-removed-lf` mới giống byte của bản chuẩn không BOM; không coi cmp báo khác ở bản giữ BOM là lỗi nếu đó đúng là định dạng cần xuất.

Các ví dụ đang nói về UTF-8. Dos2unix có hỗ trợ/chế độ liên quan UTF-16 và giữ UTF-16 tùy bản build; không suy rằng mọi tùy chọn BOM đều chỉ chép nguyên byte của bất kỳ encoding nào. Phần chuyển UTF-16 sau sẽ đặt encoding rõ bằng iconv.

## 8. Nếu chỉ muốn bỏ UTF-8 BOM mà giữ nguyên CRLF

Đổi newline và bỏ BOM có thể phải tách nhau. Với tệp mẫu đã biết là UTF-8, trước tiên xác nhận ba byte đầu:

```bash
lab_bom_hex=$(od -An -tx1 -N 3 "$lab_text_dir/bom-windows.txt" |
  tr -d '[:space:]')
printf 'Prefix: %s\n' "$lab_bom_hex"
```

Chỉ bỏ ba byte khi đúng chữ ký:

```bash
if [ "$lab_bom_hex" = 'efbbbf' ]; then
    tail -c +4 -- "$lab_text_dir/bom-windows.txt" \
      > "$lab_text_dir/without-bom-still-crlf.txt"
else
    printf '%s\n' 'Khong bo byte: nguon khong co UTF-8 BOM da xac nhan' >&2
fi
```

`tail -c +4` bắt đầu từ byte thứ tư, không phải “bỏ bốn byte”. Cách này giữ các byte còn lại, gồm CRLF. Với mẫu lab:

```bash
cmp -- "$lab_text_dir/windows.txt" \
  "$lab_text_dir/without-bom-still-crlf.txt"
```

phải thành công, vì cả hai còn 13 byte CRLF và không có BOM.

Đây là thao tác byte trên một nguồn UTF-8 đã xác nhận, không phải bộ chuyển bảng mã tự nhận diện. Không áp `tail -c +4` cho mọi tệp chỉ vì dòng đầu nhìn kỳ lạ; nếu không có BOM, nó sẽ xóa ba byte dữ liệu thật. Không dùng cách này để xử lý BOM UTF-16, vì độ dài/chức năng khác và người đọc còn phải biết byte order.

Việc giữ bản nguồn giúp có thể đối chiếu và quay lại khi giả định nguồn không đúng. Không nối tệp trung gian vào nguồn trước khi hoàn thành kiểm tra.

## 9. GNU sed và giới hạn của xóa CR

Khi đã biết đầu vào là văn bản UTF-8 hoặc mã tương thích ASCII dùng CRLF, GNU sed trên Ubuntu có thể loại CR ở cuối từng dòng:

```bash
sed 's/\r$//' "$lab_text_dir/windows.txt" \
  > "$lab_text_dir/windows-sed-lf.txt"
```

Đối chiếu với bản LF chuẩn:

```bash
cmp -- "$lab_text_dir/unix-reference.txt" \
  "$lab_text_dir/windows-sed-lf.txt"
```

Trong mẫu này, sed bỏ CR đứng ngay trước ranh giới LF. CR bên trong nội dung không bị xóa bởi mẫu neo cuối. Cú pháp escape `\r` được dùng theo GNU sed; không mặc định mọi sed của mọi hệ điều hành hỗ trợ giống nhau.

Điều khác nhau giữa hai ý định:

- `s/\r$//`: bỏ CR cuối dòng theo mô hình sed đang dùng.
- `tr -d '\r'`: xóa **mọi** CR trong toàn luồng.

Nếu CR là một ký tự dữ liệu có chủ đích hoặc được dùng bên trong bản ghi, cách xóa toàn cục làm thay nội dung vượt yêu cầu. Không dùng `sed 's/.$//'` vì nó có thể xóa ký tự thật ở những dòng vốn đã dùng LF.

Một tệp dùng CR đơn làm ranh giới dòng hoặc UTF-16 cần cách giải mã/phân dòng phù hợp, không được sửa bằng mẫu cho CRLF ASCII nói trên. GNU sed có tài liệu về [escape trong biểu thức](https://www.gnu.org/software/sed/manual/html_node/Escapes.html); chọn công cụ chuyên biệt như dos2unix khi cần quản lý nhiều biến thể newline.

Bài không dùng `sed -i` để sửa tại chỗ. Cũng không dùng `sed ... source > source`, vì shell có thể cắt rỗng nguồn trước khi sed đọc.

## 10. Newline hỗn hợp, newline cuối và chiều ngược lại

### Tệp trộn LF với CRLF

```bash
dos2unix -n "$lab_text_dir/mixed.txt" "$lab_text_dir/mixed-lf.txt"
printf 'alpha\nbeta\ngamma\n' > "$lab_text_dir/mixed-reference.txt"
cmp -- "$lab_text_dir/mixed-reference.txt" "$lab_text_dir/mixed-lf.txt"
```

Các dòng CRLF được chuyển, những LF đã có giữ vai trò newline. Tệp hỗn hợp là một lý do không dùng phép “cắt ký tự cuối mọi dòng”.

### Thiếu newline cuối

Tạo một mẫu không có newline ở cuối:

```bash
printf 'alpha\r\nbeta' > "$lab_text_dir/no-final-eol.txt"
```

Nó có hai đoạn văn bản nhìn như hai dòng nhưng chỉ có một LF. `wc -l` đếm newline nên có thể in 1, không phải số bản ghi người đọc tự hình dung là 2.

Việc đổi CRLF sang LF không nhất thiết tự thêm một newline cuối. Nếu hợp đồng định dạng yêu cầu thêm, hãy coi đó là một quyết định riêng và dùng tùy chọn của phiên bản công cụ đang có hỗ trợ; kiểm tra `dos2unix --help`/man thay vì mặc định mọi bản cài có cùng tùy chọn mới.

Không xóa hay thêm dòng rỗng cuối chỉ để làm diff “đẹp” nếu chưa hiểu ứng dụng nhận. Một newline kết thúc dòng khác với thêm một dòng rỗng nữa.

### Xuất CRLF cho hệ cần nó

Chỉ sau khi đã có nguồn LF biết rõ:

```bash
unix2dos -n "$lab_text_dir/unix-reference.txt" \
  "$lab_text_dir/roundtrip-windows.txt"

cmp -- "$lab_text_dir/windows.txt" "$lab_text_dir/roundtrip-windows.txt"
```

Với dữ liệu ASCII mẫu và lựa chọn BOM tương ứng, kết quả trở lại 13 byte. Không chỉ thêm `\r` trước mọi `\n` một cách thiếu kiểm tra: nguồn đã CRLF có thể thành CRCRLF.

Chuẩn hóa newline không phải yêu cầu “mọi tệp phải LF” trên mọi giao thức. Xuất định dạng mà chương trình/giao thức nhận quy định, đồng thời lưu bản chuẩn nội bộ theo chính sách dự án nếu cần.

## 11. iconv: đặt rõ bảng mã nguồn và đích

Cú pháp:

```text
iconv -f MA_NGUON -t MA_DICH TEP_NGUON > TEP_DICH_MOI
```

Ví dụ chuyển nguồn ISO-8859-1 đã biết:

```bash
iconv -f ISO-8859-1 -t UTF-8 "$lab_text_dir/latin1-windows.txt" \
  > "$lab_text_dir/cafe-utf8-crlf.txt"
```

Sau khi lệnh thành công, ký tự é có byte UTF-8 `c3 a9`, nhưng CRLF vẫn còn. Vì vậy tệp trung gian có 7 byte:

```text
63 61 66 c3 a9 0d 0a
```

Đổi newline bằng bước riêng:

```bash
dos2unix -n "$lab_text_dir/cafe-utf8-crlf.txt" \
  "$lab_text_dir/cafe-utf8-lf.txt"

cmp -- "$lab_text_dir/cafe-reference.txt" "$lab_text_dir/cafe-utf8-lf.txt"
```

Kết quả cuối có 6 byte như bản UTF-8 LF chuẩn. Bản nguồn 6 byte cũng còn, nhưng nó dùng dãy byte khác.

[Hướng dẫn iconv](https://man7.org/linux/man-pages/man1/iconv.1.html) mô tả `-f`, `-t` và danh sách encoding `iconv -l`. Nếu bỏ một trong hai lựa chọn, công cụ có thể lấy bộ mã từ locale; khi chẩn đoán nên đặt rõ để người đọc biết giả định nào đang được áp dụng.

Không đoán mã nguồn bằng cách thử liên tục cho tới khi đầu ra ít ký tự lạ. Một số bảng mã một byte chấp nhận hầu hết byte đầu vào, nên lệnh có thể trả thành công dù ký tự được giải thành chữ sai.

Nguồn đáng tin để chọn mã gồm ứng dụng xuất, thiết lập Save/Export, tài liệu hệ thống và mẫu có ký tự đã biết. Tệp chỉ có ASCII không đủ phân biệt nhiều bảng mã tương thích ASCII; không bịa ra một kết luận chắc chắn từ dữ liệu không chứa dấu hiệu phân biệt.

## 12. UTF-16: giải mã trước, rồi chuẩn hóa newline

Tệp UTF-16LE của lab có BOM xác định và chữ A/B. Dùng nhãn UTF-16 để bộ giải mã đọc BOM của nguồn:

```bash
iconv -f UTF-16 -t UTF-8 "$lab_text_dir/utf16le-windows.txt" \
  > "$lab_text_dir/ab-utf8-crlf.txt"
```

Trên công cụ iconv của Ubuntu trong cách dùng này, BOM được xử lý như dấu byte order của UTF-16. Xem đầu ra thực tế:

```bash
od -An -tx1 "$lab_text_dir/ab-utf8-crlf.txt"
```

Kỳ vọng:

```text
41 0d 0a 42 0d 0a
```

Lớp mã hóa đã chuyển sang UTF-8/ASCII nhưng hai CRLF vẫn còn. Tiếp tục:

```bash
dos2unix -n "$lab_text_dir/ab-utf8-crlf.txt" \
  "$lab_text_dir/ab-utf8-lf.txt"

cmp -- "$lab_text_dir/ab-reference.txt" "$lab_text_dir/ab-utf8-lf.txt"
```

Bản cuối có bốn byte `41 0a 42 0a`. Giữ tách hai bước giúp xác định lỗi thuộc giải mã hay thuộc newline.

Nếu một nguồn UTF-16 **không có BOM** nhưng đã có metadata xác nhận little-endian, dùng nhãn nguồn phù hợp như UTF-16LE. Nếu metadata không có, cần tìm nguồn gốc hoặc yêu cầu làm rõ, không lấy “nhiều byte 00” làm bằng chứng tuyệt đối cho mọi tệp.

Khi khai báo UTF-16LE/BE rõ, công cụ có thể xử lý U+FEFF theo ngữ nghĩa khác cách dùng nhãn UTF-16 nhận BOM. Hãy quan sát đầu ra và đặt chính sách BOM đích riêng thay vì chép một lệnh vào mọi tình huống.

Không sửa UTF-16 bằng cách xóa byte `00`, bỏ `ff fe` rồi đưa phần còn lại cho grep như UTF-8. Chữ ASCII đơn giản có thể che lỗi phương pháp đó, còn tiếng Việt và ký tự ngoài ASCII sẽ không được chuyển đúng.

## 13. Kiểm tra UTF-8 hợp lệ và nội dung đúng là hai việc

Kiểm tra đầu ra theo UTF-8:

```bash
if iconv -f UTF-8 -t UTF-8 "$lab_text_dir/cafe-utf8-lf.txt" > /dev/null; then
    printf '%s\n' 'Dau ra qua kiem tra UTF-8'
else
    printf '%s\n' 'Khong xac nhan duoc UTF-8 hop le' >&2
fi
```

Điều này không kiểm tra rằng văn bản có đúng là café theo nguồn gốc hay không. Một chuỗi bị giải mã nhầm rồi lưu lại có thể trở thành UTF-8 hợp lệ chứa các ký tự sai, thường được gọi là mojibake.

Các trường hợp cần tách:

- **Byte chưa bị sửa, chỉ hiển thị sai:** có thể chọn đúng cách giải mã ở ứng dụng đọc.
- **Đã chuyển sai nhưng nguồn còn:** quay về nguồn và thực hiện đúng một quy trình đã xác định.
- **Đã thay ký tự không biết bằng `?` hoặc U+FFFD rồi mất nguồn:** thông tin có thể đã mất, không có phép chuyển bảng mã chung khôi phục chắc chắn.

Không dùng `iconv -c` hoặc `//IGNORE` làm mặc định để hết lỗi. Chúng có thể loại dữ liệu; `//TRANSLIT` cũng có thể thay chữ bằng dạng gần giống. Khi mục tiêu là giữ nguyên văn bản, sự thành công do bỏ qua mất ký tự không phải bằng chứng đạt yêu cầu.

Với một đầu vào cắt giữa chuỗi nhiều byte, lỗi có thể chỉ xuất hiện gần cuối và tệp đích đã được ghi một phần. Giữ bản gốc, xem mã kết thúc và không dùng bản đích dở chỉ vì nó mở được.

Chuẩn hóa Unicode NFC/NFD là một lớp khác. `iconv` chuyển encoding không mặc định đưa mọi chữ dựng sẵn và dấu kết hợp về một dạng giống byte; BOM/newline cũng không quyết định quy tắc chuẩn hóa.

## 14. Khi dữ liệu là tiếng Việt từ hệ cũ

Đừng gộp mọi vấn đề chữ Việt vào một nhãn “ANSI”. Nhãn đó thường không xác định đủ code page; cùng byte có thể biểu diễn ký tự khác tùy hệ mã được chọn.

Cần làm rõ:

1. Ứng dụng và môi trường đã xuất tệp.
2. Tên encoding/code page thực sự, nếu được cung cấp.
3. Có dùng hệ phông và ánh xạ mã cũ như TCVN3/VNI không.
4. Bản mẫu nào cho biết câu chữ gốc chính xác.
5. Công cụ chuyển có hỗ trợ đúng ánh xạ cần dùng không.

Windows-1258, TCVN3 và các cách gõ Telex/VNI không được xem là cùng một khái niệm. Bảng mã biểu diễn ký tự; bộ gõ là cách nhập; phông là cách vẽ. Một phương thức nhập có tên VNI không tự chứng minh tệp lưu bằng một bảng mã VNI cũ.

Kiểm tra danh sách `iconv -l` khi chọn bộ chuyển có trên máy. Không phải mọi hệ mã/phông cũ đều có thể được xử lý đúng bằng một tên đoán từ danh sách đó; có thể cần công cụ chuyên dụng và đối chiếu theo dữ liệu đã biết.

Đối với tiếng Việt, đọc đúng chữ và dấu trên nhiều câu là phần xác nhận nội dung, bên cạnh kiểm tra UTF-8 hợp lệ. Không dùng một từ ASCII hay một tên người ngắn làm bằng chứng rằng toàn bộ tài liệu đã chuyển chính xác.

Nếu byte đúng và copy sang ứng dụng khác vẫn đúng nhưng terminal thiếu glyph, xem phông và khả năng dựng dấu. Đừng chuyển mã lại bản UTF-8 đã đúng chỉ để chữa lỗi hiển thị.

## 15. Script shell: CRLF và BOM ảnh hưởng đầu tệp

Một script trực tiếp thực thi thường cần dòng đầu bắt đầu bằng hai byte `#!`. Với CRLF, tên trình thông dịch ở shebang có thể chứa thêm CR và dẫn tới thông báo kiểu `bad interpreter` có `^M`; với BOM trước `#!`, phần đầu không còn đúng hai byte đó.

Tạo script lab chỉ in thông điệp, có CRLF:

```bash
printf '#!/bin/bash\r\nprintf "lab ok\\n"\r\n' \
  > "$lab_text_dir/script-windows.sh"
```

Không cần chạy bản lỗi để chứng minh byte. Quan sát:

```bash
od -An -tx1 -N 16 "$lab_text_dir/script-windows.sh"
sed -n '1l' "$lab_text_dir/script-windows.sh"
```

Tạo bản Linux riêng:

```bash
dos2unix -r -n "$lab_text_dir/script-windows.sh" \
  "$lab_text_dir/script-linux.sh"
```

Kiểm tra cú pháp của bản đã chuyển trước khi chạy:

```bash
bash -n "$lab_text_dir/script-linux.sh"
```

Khi lệnh kiểm tra thành công, có thể chạy chính script mẫu đã tạo:

```bash
bash "$lab_text_dir/script-linux.sh"
```

Kết quả là `lab ok`. Cách gọi bash đọc tệp không yêu cầu bit thực thi, nhưng cũng không thay thế việc sửa đúng định dạng nếu quy trình thật sẽ chạy script trực tiếp.

`bash -n` chỉ kiểm tra cú pháp Bash; nó không chứng minh mọi lệnh bên trong an toàn, đúng nghiệp vụ hoặc chạy thành công. Bài chỉ chạy mẫu vô hại do mình tạo, không khuyên thực thi một script tải từ nguồn chưa kiểm tra sau khi chuyển dòng.

Thêm quyền thực thi không xóa CRLF hay BOM. Tương tự, đổi shebang thành một trình thông dịch khác không nên là cách chữa ký tự ẩn chưa được nhận diện.

## 16. Quy trình chuyển đổi có thể đối chiếu

Một quy trình phù hợp cho văn bản cần dùng trên Ubuntu:

1. Giữ nguyên nguồn và xác định định dạng đầu vào bằng thông tin nguồn cùng byte thực.
2. Xác định hợp đồng đầu ra, ví dụ UTF-8 không BOM, LF, có newline cuối nếu định dạng yêu cầu.
3. Nếu cần đổi bảng mã, giải mã nguồn sang một tệp trung gian mới trước.
4. Chuẩn hóa newline và chính sách BOM có chủ đích sang tệp đích khác.
5. Kiểm tra mã kết thúc, byte đầu/cuối, số bản ghi và các đoạn nội dung quan trọng.
6. Đối chiếu bản chuẩn hoặc yêu cầu của ứng dụng rồi mới thay nguồn trong quy trình thật.

Khi cần các bước phụ thuộc nhau, chỉ chạy bước sau nếu bước trước thành công:

```bash
if iconv -f ISO-8859-1 -t UTF-8 \
    "$lab_text_dir/latin1-windows.txt" > "$lab_text_dir/stage-utf8.txt"
then
    if dos2unix -r -n "$lab_text_dir/stage-utf8.txt" \
        "$lab_text_dir/final-utf8-lf.txt"
    then
        cmp -- "$lab_text_dir/cafe-reference.txt" \
          "$lab_text_dir/final-utf8-lf.txt"
    else
        printf '%s\n' 'Khong hoan thanh buoc chuan hoa newline' >&2
    fi
else
    printf '%s\n' 'Khong hoan thanh buoc chuyen encoding' >&2
fi
```

Đây là luồng kiểm tra cho các nguồn biết trước trong lab, không phải một bộ đoán encoding. Khi viết thành script tự động hóa, cần quy ước exit status cho cả báo cáo và các nhánh lỗi, không chỉ in một câu cảnh báo rồi để bên gọi hiểu là thành công.

Không ghi `iconv ... source > source`, không dùng một tệp làm cả đầu vào lẫn redirection đầu ra cho sed hoặc tr. Shell có thể cắt nguồn trước khi công cụ bắt đầu đọc. Ngay cả lệnh ghi bằng `-o` cũng cần đọc tài liệu về việc dùng cùng tên; bài chọn nguồn–đích khác nhau để kết quả dễ kiểm chứng.

Thay tệp thật còn có thể tác động owner, quyền, ACL, xattr và symlink. Một bản dữ liệu đúng byte chưa bảo đảm việc thay thế giữ đủ thuộc tính cần thiết. Với cấu hình hệ thống, phải kiểm tra đích, bản sao lưu và công cụ xác nhận cấu hình theo đúng ứng dụng.

## 17. Chuyển hàng loạt: kiểm kê trước, không quét mù

Trong bài chỉ cần các tên cụ thể. Khi gặp nhiều tệp trong một dự án, bắt đầu từ danh sách ứng viên và báo cáo, không chạy converter trên toàn filesystem.

Một lệnh quan sát các tệp `.txt` ở cây lab, giữ ranh giới tên bằng đối số trực tiếp:

```bash
find "$lab_text_dir" -maxdepth 1 -type f -name '*.txt' \
  -exec dos2unix -i {} +
```

`-i` ở đây là chế độ **thông tin của dos2unix**, không phải sửa tại chỗ như `sed -i`. Cùng ký tự tùy chọn ở hai chương trình có thể làm việc khác nhau.

Sau khi kiểm kê, cần chọn những tệp nào thật sự là văn bản, thuộc bảng mã nào và có cần giữ BOM không. Chỉ một phần mở rộng `.txt` không làm tệp nhị phân hoặc UTF-16 không BOM trở nên dễ chuyển đúng.

Tránh lệnh dạng `for f in $(find ...)` để xử lý tên tùy ý, vì khoảng trắng/newline có thể tách tên. Dùng `find -exec`, hoặc quy ước NUL tương thích ở hai phía nếu xây pipeline. Giữ ranh giới tên không giải quyết được việc chọn sai cây hoặc sai định dạng.

Một file nén, ảnh, cơ sở dữ liệu hay dữ liệu chữ ký không được sửa byte CR/BOM như plain text chỉ vì công cụ có thể mở nó. Chuyển đổi văn bản là thao tác thay nội dung; với tệp có checksum/chữ ký, giá trị tham chiếu cũng sẽ thay theo byte mới.

Không dùng `sudo` để vượt mọi lỗi trong bước kiểm kê. Lỗi quyền và tệp bị bỏ qua là thông tin cần giải thích, không phải lý do ép toàn bộ đầu vào sang một khuôn.

## 18. Bảng chẩn đoán theo dấu hiệu

| Dấu hiệu | Kiểm tra | Hướng xử lý đúng phạm vi |
| --- | --- | --- |
| Thấy `^M` cuối dòng qua công cụ quan sát | Byte `0d 0a` | Đổi CRLF sang LF nếu ứng dụng cần LF |
| Grep neo `^KEY` không khớp dòng đầu | Byte đầu và BOM | Xác định BOM rồi bỏ nếu hợp đồng không cho phép |
| Grep neo `value$` không khớp cuối dòng | CR cuối dòng, khoảng trắng, newline | Không nới regex trước khi biết ký tự thật |
| Script báo trình thông dịch lạ | Shebang và byte đầu/cuối dòng 1 | Sửa CRLF/BOM của script, không chỉ chmod |
| Nhiều byte `00` và chữ xen kẽ | Encoding nguồn, BOM, metadata | Giải mã UTF-16/32 đúng nếu đã xác nhận |
| Qua kiểm tra UTF-8 nhưng chữ sai | Lịch sử đọc/lưu, nguồn chuẩn | Tránh chuyển lặp; quay về bản nguồn đúng |
| Có dấu `?` thay chữ sau chuyển | Tùy chọn bỏ/đổi ký tự, nguồn gốc | Đối chiếu nguồn; thông tin có thể đã mất |
| Tệp đích có nhưng không đầy đủ | Exit status, stderr, dung lượng | Không dùng sự tồn tại làm bằng chứng thành công |
| Terminal vẽ ô vuông, byte đã đúng | Phông/fallback/dựng chữ | Sửa lớp hiển thị, giữ dữ liệu đúng |

Không có một dấu hiệu đơn lẻ xác định chắc chắn mọi nguyên nhân. Một tệp vừa sai newline vừa sai encoding có thể cần nhiều bước, còn một tệp chỉ bị thiếu glyph không cần thay byte nào.

Khi báo cáo kết quả, nói rõ nguồn đã biết gì, các bước nào đã chạy thành công và kiểm tra nào xác nhận đầu ra. Đừng chỉ ghi “đã sửa lỗi font” khi thực tế đã đổi code page và xóa CR.

## 19. Bài thực hành và hướng đối chiếu

### Đề bài

Dùng các tệp được tạo ở đầu bài, không thực hiện trên bản duy nhất của tài liệu thật.

1. Chứng minh `windows.txt` dùng CRLF và có 13 byte. Tạo bản LF giữ nguyên nguồn, đối chiếu với bản chuẩn 11 byte.
2. Với `bom-windows.txt`, tạo một bản bỏ cả UTF-8 BOM và CRLF; tạo thêm bản chỉ bỏ BOM, giữ CRLF. Nêu kích thước hai đầu ra.
3. Chuyển `latin1-windows.txt` sang UTF-8 và quan sát newline trung gian trước khi đổi sang LF. Vì sao nguồn với đích cuối cùng cùng 6 byte không chứng minh chưa có chuyển đổi?
4. Chuyển UTF-16LE có BOM của lab thành UTF-8 LF rồi đối chiếu A/B. Tại sao không xóa mọi byte `00`?
5. Giải thích vì sao một tệp UTF-8 hợp lệ vẫn có thể bị sai chữ hoặc không chạy được như script.
6. Tệp trộn LF/CRLF có được sửa bằng cách xóa ký tự cuối mọi dòng không? Nêu cách phù hợp hơn.
7. Một converter trả thành công nhưng một tệp nhị phân đã bị bỏ qua. Có được báo mọi tệp trong cây đều đã chuẩn hóa không?
8. Nêu bằng chứng cần có trước khi chuyển một tệp chữ Việt cũ sang UTF-8.

### Hướng đối chiếu

**Câu 1:** `od` cho hai cặp `0d 0a`; `wc -c` là 13. `dos2unix -n` sang tên mới phải cho dãy LF và cmp thành công với `unix-reference.txt`. Nguồn vẫn 13 byte.

**Câu 2:** Bỏ BOM và đổi dòng cho 11 byte; chỉ bỏ BOM cho 13 byte. Bản giữ CRLF phải giống `windows.txt`, bản LF phải giống `unix-reference.txt`. Bản giữ BOM nhưng đổi LF, nếu làm thêm, là 14 byte.

**Câu 3:** Iconv tạo `63 61 66 c3 a9 0d 0a`, tổng 7 byte, vì chữ é tăng từ một byte nguồn sang hai byte UTF-8. Bỏ CR của CRLF làm giảm một byte nên đích cuối lại là 6. Cần so byte và nội dung thay vì chỉ số byte.

**Câu 4:** Giải mã nguồn có BOM bằng iconv, rồi đổi CRLF, cho `41 0a 42 0a`. Xóa NUL chỉ làm mất byte không có quy tắc giải mã Unicode; không chuyển được chữ Việt hoặc mọi ký tự UTF-16 đúng cách.

**Câu 5:** UTF-8 hợp lệ không xác nhận chữ có đúng ý định sau một lần chuyển sai. Nó cũng có thể có BOM hoặc CRLF không phù hợp vị trí shebang/cú pháp của một script Linux.

**Câu 6:** Không: cách xóa ký tự cuối sẽ làm mất chữ ở dòng đã LF. Dùng dos2unix hoặc phép bỏ CR cuối dòng được giới hạn cho đầu vào text phù hợp, rồi kiểm tra bản mới.

**Câu 7:** Không. Trạng thái phải được diễn giải cùng chính sách skip, thông báo và tệp đầu ra thực tế. Không ép xử lý binary chỉ để có thể nói mọi tên đều được chuyển.

**Câu 8:** Cần nguồn gốc, nhãn encoding/code page nếu có, mẫu câu chữ đúng và công cụ hỗ trợ ánh xạ tương ứng. Bộ gõ, phông và encoding phải được phân biệt; một phán đoán “ANSI” chưa đủ cụ thể.

### Tiêu chí hoàn thành

Người học giải thích được thứ tự byte xuống dòng, nhận ra BOM đúng vị trí và chọn encoding nguồn dựa trên bằng chứng. Mỗi đầu ra được tạo ở tên mới, có kiểm tra trạng thái và đối chiếu nội dung/byte phù hợp; bản nguồn còn nguyên để khôi phục khi giả định không đúng.

Khi đưa văn bản từ nhiều hệ điều hành vào Ubuntu, chọn định dạng mà công cụ nhận yêu cầu rồi chuyển đổi có chủ đích. Quan sát byte và giữ rõ từng lớp biến đổi giúp sửa đúng dữ liệu thay vì chỉ làm một triệu chứng trên terminal tạm biến mất.