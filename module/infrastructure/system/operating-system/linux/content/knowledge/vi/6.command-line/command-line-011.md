# Thiết lập locale, mã hóa UTF-8 và hiển thị tiếng Việt

Một máy Ubuntu có thể đang dùng giao diện tiếng Anh nhưng vẫn đọc, ghi và hiển thị tiếng Việt chính xác. Ngược lại, đặt `LANG=vi_VN.UTF-8` không tự sửa một tệp đã lưu sai mã hóa, cài bộ gõ hay bổ sung ký tự còn thiếu trong phông chữ. Muốn chẩn đoán đúng, cần xác định vấn đề nằm ở dữ liệu, môi trường của chương trình hay cách terminal vẽ dữ liệu.

Bài thuộc chương Dòng lệnh, dùng **Bash trên Ubuntu** làm môi trường. Người học sẽ đọc cấu hình locale, hiểu độ ưu tiên của các biến, kiểm tra UTF-8, thử thiết lập trong phạm vi một lệnh và biết cách chọn mặc định trên máy thực hành. Các thao tác ghi dữ liệu mẫu dùng thư mục tạm riêng; phần thay đổi toàn hệ thống được tách rõ vì cần quyền quản trị và ảnh hưởng các phiên đăng nhập sau.

## 1. Bốn lớp thường bị gọi chung là “lỗi tiếng Việt”

| Lớp | Quyết định điều gì? | Ví dụ vấn đề |
| --- | --- | --- |
| Mã hóa dữ liệu | Các byte biểu diễn ký tự ra sao | Tệp dùng mã cũ bị mở như UTF-8 |
| Locale của tiến trình | Quy tắc ký tự, thông báo, sắp xếp, số, ngày giờ | `LC_CTYPE` trỏ tới locale chưa có |
| Terminal và phông chữ | Byte được giải mã và ký tự được vẽ thế nào | Chữ đúng nhưng hiện ô vuông hoặc dấu sai vị trí |
| Phương thức nhập | Cách gõ phím tạo ra chữ có dấu | Gõ được ASCII nhưng chưa có bộ gõ tiếng Việt |

Có thể hình dung một dòng văn bản đi qua:

```text
Bàn phím/bộ gõ hoặc tệp
          |
          v
Các byte -> chương trình xử lý theo cấu hình của nó
          |
          v
Terminal giải mã -> phông chữ và bộ dựng chữ -> hình ảnh
```

Một bước đúng không chứng minh mọi bước còn lại đều đúng. Nếu copy một chuỗi có dấu từ terminal sang ứng dụng khác và nó vẫn đúng, nhưng hình ảnh tại terminal bị lỗi, hướng kiểm tra khác với trường hợp các byte trong tệp đã bị thay bằng dấu `?`.

Locale cũng không phải múi giờ. Đổi `LC_TIME` tác động cách biểu diễn ngày giờ; nó không tự đổi múi giờ hệ thống thành Việt Nam. Việc đồng bộ đồng hồ, múi giờ và ngôn ngữ ngày tháng là các cấu hình có liên quan nhưng khác chức năng.

## 2. Unicode và UTF-8 ở mức đủ dùng cho dòng lệnh

**Unicode** gán mã cho ký tự; **UTF-8** là một cách biểu diễn các mã đó thành byte. Một tệp không trở thành UTF-8 chỉ vì tên của nó có đuôi `.txt` hoặc vì đang nằm trên Linux.

Các ký tự ASCII như `A`, chữ số và dấu `/` dùng một byte trong UTF-8. Nhiều chữ tiếng Việt có dấu dùng nhiều byte. Do đó ba đại lượng có thể khác nhau:

- Số byte của dữ liệu.
- Số mã Unicode được công cụ đếm là ký tự.
- Số hình dạng hoặc ô hiển thị mà người đọc nhìn thấy.

Một chữ nhìn như `é` có thể được biểu diễn bằng một mã dựng sẵn hoặc bằng `e` cộng dấu sắc kết hợp. Hai cách có thể nhìn giống nhau nhưng có dãy byte khác nhau. Chúng không nhất thiết được `cmp`, phép so sánh tên tệp hay mọi chương trình coi là một chuỗi giống hệt.

UTF-8 hợp lệ không tự bảo đảm văn bản có ý nghĩa, đúng chính tả, đúng chuẩn hóa Unicode hay đúng nguồn gốc. Nó chỉ giải quyết một lớp biểu diễn. [Tài liệu UTF-8 của Linux](https://www.man7.org/linux/man-pages/man7/utf-8.7.html) giải thích quan hệ giữa byte, ký tự nhiều byte và vị trí hiển thị.

Đối với tệp cấu hình và script Linux, UTF-8 không BOM thường là lựa chọn dễ tương thích. BOM và ký tự xuống dòng CRLF là các đặc điểm riêng, không đồng nghĩa “không phải UTF-8”. Một tệp UTF-8 vẫn có thể chứa CRLF; ký tự CR dư có thể gây vấn đề khi chạy script dù chữ tiếng Việt hiển thị bình thường.

## 3. Locale là một tập quy tắc, không chỉ một tên ngôn ngữ

Tên locale thường có dạng:

```text
ngon_ngu_VUNG.ma_hoa
```

Ví dụ:

- `vi_VN.UTF-8`: tiếng Việt, quy ước vùng Việt Nam, mã hóa UTF-8.
- `en_US.UTF-8`: tiếng Anh, quy ước vùng Hoa Kỳ, mã hóa UTF-8.
- `C` hoặc `POSIX`: môi trường quy ước cơ sở, hữu ích trong nhiều tác vụ cần đầu ra ổn định.
- `C.UTF-8`: một locale dùng quy ước kiểu C với mã hóa UTF-8 trên các môi trường có hỗ trợ.

Không mặc định mọi bản phân phối, container hay image tối giản đều có tất cả các tên trên. Danh sách thực có trên môi trường đích mới là căn cứ để sử dụng.

Trên Ubuntu, danh sách có thể viết tên theo dạng chuẩn hóa như `vi_VN.utf8`. Dạng tên hiển thị và dạng thường dùng trong cấu hình có thể khác cách viết; cần kiểm tra lệnh thực sự nhận locale thay vì chỉ so chuỗi tên trên màn hình.

### Các nhóm quan trọng

| Biến | Phạm vi ý nghĩa thường gặp |
| --- | --- |
| `LANG` | Mặc định cho các nhóm chưa bị đặt riêng |
| `LC_CTYPE` | Cách xử lý chuỗi byte như ký tự, phân loại chữ và ký tự nhiều byte |
| `LC_MESSAGES` | Ngôn ngữ thông báo của chương trình có bản dịch và hỗ trợ locale |
| `LC_COLLATE` | Quy tắc so sánh, sắp xếp văn bản |
| `LC_TIME` | Biểu diễn ngày và giờ |
| `LC_NUMERIC` | Quy ước định dạng số, chẳng hạn dấu thập phân |
| `LC_MONETARY` | Quy ước tiền tệ |
| `LC_ALL` | Ghi đè toàn bộ các nhóm locale khi có giá trị khác rỗng |

Các nhóm là độc lập có chủ đích. Một quản trị viên có thể cần thông báo tiếng Anh để đối chiếu tài liệu, nhưng vẫn xử lý văn bản UTF-8 và dùng định dạng ngày phù hợp môi trường làm việc.

Không phải chương trình nào cũng tuân theo mọi biến: ứng dụng có thể đặt ngôn ngữ riêng hoặc xử lý tệp theo cấu hình riêng. Đối với chương trình dùng cơ chế locale của thư viện C, quy tắc ưu tiên được mô tả trong [locale(7)](https://www.man7.org/linux/man-pages/man7/locale.7.html).

## 4. Đọc trạng thái hiện tại trước khi sửa

Bắt đầu bằng các lệnh chỉ đọc:

```bash
locale
locale charmap
locale -a
```

Vai trò:

1. `locale` cho biết thiết lập hiệu lực của các nhóm dựa trên môi trường hiện tại.
2. `locale charmap` cho biết bộ mã ký tự đang được locale sử dụng.
3. `locale -a` liệt kê các locale có sẵn để dùng trên môi trường đó.

Một đầu ra ví dụ có thể gồm:

```text
LANG=en_US.UTF-8
LC_CTYPE="en_US.UTF-8"
LC_TIME="en_US.UTF-8"
LC_MESSAGES="en_US.UTF-8"
LC_ALL=
```

Đây chỉ là phần trích minh họa; lệnh thực có thể in thêm các nhóm khác. `LC_ALL=` rỗng là trạng thái thường gặp và không tự là lỗi. Các giá trị có dấu nháy trong đầu ra `locale` có thể là giá trị suy ra, không có nghĩa từng biến đó đều đã được người dùng `export` riêng.

Nếu `locale charmap` in `UTF-8` và không có cảnh báo, điều đó xác nhận môi trường locale của **lệnh đang chạy**. Nó không kiểm tra mã hóa của mọi tệp trên máy và không kiểm tra phông chữ terminal. Các chức năng lệnh này được trình bày trong [locale(1)](https://www.man7.org/linux/man-pages/man1/locale.1.html).

Có thể kiểm tra riêng vài biến đã được export:

```bash
printenv LANG
printenv LC_ALL
printenv LC_CTYPE
printenv LC_MESSAGES
printenv LANGUAGE
```

Một biến chưa được export có thể khiến `printenv` không in gì và trả mã khác 0; đừng suy rằng máy đã hỏng. `locale` và `printenv` trả lời hai câu hỏi khác nhau: giá trị nhóm được suy ra là gì, và biến môi trường nào đã được truyền cho tiến trình.

Nếu lệnh cảnh báo `cannot change locale` hoặc `Cannot set ...`, hãy ghi lại **tên biến và giá trị trong cảnh báo**, rồi so với danh sách `locale -a`. Không tiếp tục thêm các dòng export ngẫu nhiên vào nhiều tệp khởi động.

## 5. Độ ưu tiên: vì sao đổi LANG chưa chắc có tác dụng?

Đối với một nhóm locale của chương trình dùng quy tắc thông thường, thứ tự là:

```text
LC_ALL khác rỗng
    -> LC_tên_nhóm khác rỗng
        -> LANG khác rỗng
            -> môi trường mặc định của chương trình
```

Ví dụ, nếu đang có:

```text
LANG=vi_VN.UTF-8
LC_TIME=en_US.UTF-8
LC_ALL=C
```

Thì `LC_ALL=C` thắng cả hai giá trị bên dưới. Bỏ riêng `LC_ALL` sẽ cho `LC_TIME` dùng `en_US.UTF-8`, còn các nhóm không có giá trị riêng mới dùng `LANG`.

Vì thế, trước tình huống “đã export LANG mà chương trình vẫn không thay đổi”, hãy hỏi:

- Có `LC_ALL` khác rỗng không?
- Có biến `LC_...` riêng cho nhóm đang quan tâm không?
- Chương trình có đọc môi trường mới, hay nó đã chạy từ trước?
- Có cơ chế chọn ngôn ngữ riêng của ứng dụng không?

Một biến sai nhưng có ưu tiên cao không được giải quyết bằng cách đặt thêm biến ưu tiên thấp.

### LANGUAGE có chức năng riêng

`LANGUAGE` là danh sách ưu tiên bản dịch, thường gặp trong ứng dụng dùng GNU gettext. Ví dụ dạng `vi:en` biểu thị ưu tiên tiếng Việt rồi tiếng Anh khi có bản dịch phù hợp.

Nó không thay `LC_CTYPE`, không đặt bộ mã tệp và không phải một nhóm locale dùng chung cho mọi chương trình. Khi cơ chế bản địa hóa có hiệu lực, nó có thể khiến thông báo không theo lựa chọn mà người học chỉ suy từ `LANG` hoặc `LC_MESSAGES`. Trong locale `C`, GNU gettext bỏ qua danh sách này. [Tài liệu GNU gettext](https://www.gnu.org/software/gettext/manual/gettext.html#The-LANGUAGE-variable) mô tả phạm vi và giới hạn đó.

Sinh locale tiếng Việt không tự cung cấp mọi bản dịch của mọi chương trình. Một ứng dụng không có bản dịch tương ứng vẫn có thể dùng thông báo tiếng Anh dù việc xử lý ký tự tiếng Việt hoàn toàn đúng.

## 6. Thử cho một lệnh trước khi đặt lâu dài

Cách thử ít ảnh hưởng nhất là đặt biến ngay trước lệnh:

```bash
LC_ALL=C date
LC_ALL=C locale charmap
```

Biến được áp cho lệnh đó; không trở thành cấu hình mới của shell sau khi lệnh kết thúc. `C` hữu ích để tái hiện đầu ra cơ sở, nhưng không chọn nó làm cách xử lý mặc định cho văn bản tiếng Việt nhiều byte.

Chỉ khi `locale -a` xác nhận có locale thích hợp, thử:

```bash
LC_ALL=vi_VN.UTF-8 locale charmap
LC_ALL=vi_VN.UTF-8 date '+%A %d %B %Y'
```

Lệnh đầu nên xác nhận UTF-8 mà không có cảnh báo. Lệnh ngày cho thấy cách biểu diễn phụ thuộc locale; ngày cụ thể sẽ theo thời điểm và múi giờ của máy, không có một ngày cố định cần chép lại.

Dùng `LC_ALL` trong phạm vi một lệnh giúp bài thử không bị các biến `LC_...` đang có ghi đè. Điều đó khác việc export `LC_ALL` vĩnh viễn cho mọi phiên.

Nếu chỉ cần thử một nhóm và giữ nhóm khác theo môi trường đang có:

```bash
env -u LC_ALL LC_TIME=vi_VN.UTF-8 date '+%A %d %B %Y'
```

`env -u LC_ALL` bỏ biến đó **trong môi trường của lệnh được chạy**, rồi đặt `LC_TIME`. Nó không xóa biến của shell cha. Nếu locale tiếng Việt chưa sẵn có, dừng ví dụ này và làm phần tạo locale trước.

Không thêm `sudo` chỉ để chạy `locale` hoặc thử biến cho `date`. Quyền cao không sửa được một tên locale chưa tồn tại và có thể đưa ta vào môi trường khác với người dùng đang gặp lỗi.

## 7. Tạo locale tiếng Việt còn thiếu trên Ubuntu

Phần này dành cho **máy Ubuntu thực hành được phép quản trị**. Tạo dữ liệu locale là thay đổi hệ thống; khác với export một biến ở phiên hiện tại.

Kiểm tra công cụ:

```bash
command -v locale-gen
command -v update-locale
```

Trên bản cài Ubuntu tối giản, nếu gói `locales` chưa có thì cần cài nó từ kho APT của máy:

```bash
sudo apt install locales
```

Chỉ thực hiện khi đúng là thiếu gói và môi trường cho phép cài phần mềm. Máy có sẵn công cụ không cần cài lại để chữa lỗi hiển thị.

Tạo locale tiếng Việt:

```bash
sudo locale-gen vi_VN.UTF-8
```

Sau khi lệnh hoàn thành thành công, kiểm tra lại:

```bash
locale -a
LC_ALL=vi_VN.UTF-8 locale charmap
```

Kết quả cần đạt là locale đã có và phép thử nhận UTF-8 không cảnh báo. Nếu lệnh tạo thất bại, đọc lỗi về dữ liệu/gói hoặc quyền; không chỉ đặt `LANG` rồi xem như đã tạo xong.

Các bước tạo và kiểm tra locale trên Ubuntu được minh họa trong [Ubuntu Community Help: Locale](https://help.ubuntu.com/community/Locale). Image container, môi trường cứu hộ hoặc bản phân phối khác có thể dùng cách đóng gói khác; không áp lệnh quản trị Ubuntu cho mọi Linux.

Cần phân biệt:

- `locale-gen`: chuẩn bị dữ liệu locale để chương trình có thể sử dụng.
- Thiết lập môi trường: chọn locale cho tiến trình hay phiên đăng nhập.
- Gói ngôn ngữ của ứng dụng: cung cấp các bản dịch khi ứng dụng tách chúng thành gói riêng.

Hoàn thành việc đầu không có nghĩa hai việc sau đã tự đáp ứng mọi nhu cầu.

## 8. Chọn phạm vi cấu hình: một phiên hay mặc định toàn máy?

### Một phiên thử trong subshell

Muốn thử một shell con mà không đổi shell hiện tại:

```bash
(
    unset LC_ALL
    export LANG=vi_VN.UTF-8
    export LC_CTYPE=vi_VN.UTF-8
    locale charmap
    printf '%s\n' 'Phiên thử tiếng Việt'
)
```

Sau khi ngoặc tròn kết thúc, các thay đổi biến ở trong không cập nhật môi trường của shell ngoài. Ví dụ đặt rõ `LC_CTYPE` vì một giá trị nhóm được kế thừa có thể thắng `LANG`; các nhóm khác vẫn cần xem bằng `locale` nếu quan tâm.

### Mặc định toàn máy Ubuntu

Chỉ chọn bước này khi muốn đổi mặc định cho các phiên sau trên máy thực hành. Trước khi sửa, đọc cấu hình hiện có nếu tệp tồn tại:

```bash
cat /etc/default/locale
```

Ghi nhận hoặc sao lưu giá trị ban đầu theo quy trình của máy để có thể khôi phục. Không dùng một giá trị “mặc định cũ” đoán từ bài học; mỗi máy có lựa chọn riêng.

Một ví dụ đặt LANG và bỏ hai biến ghi đè khỏi tệp mặc định toàn cục là:

```bash
sudo update-locale LANG=vi_VN.UTF-8 LC_ALL LANGUAGE
```

Ở lệnh này, đối số có dạng `LANG=...` đặt giá trị; tên `LC_ALL` và `LANGUAGE` không có phép gán yêu cầu xóa định nghĩa tương ứng khỏi tệp cấu hình do công cụ quản lý. Những biến khác như `LC_TIME` nếu đã có **không tự bị xóa**, nên phải đọc lại và quyết định có muốn giữ chúng hay không.

[Trang hướng dẫn update-locale của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man8/update-locale.8.html) mô tả việc cập nhật `/etc/default/locale`, cách xóa biến và các kiểm tra hợp lệ. Không dùng tùy chọn bỏ kiểm tra chỉ để che một lỗi locale.

Sau đó đăng xuất rồi đăng nhập mới và kiểm tra:

```bash
locale
locale charmap
```

Lệnh cập nhật không đi ngược lại thời gian để sửa môi trường của shell hay ứng dụng đang chạy. Một terminal mới mở từ phiên desktop cũ vẫn có thể kế thừa môi trường cũ. Đăng nhập mới là bước kiểm chứng có ý nghĩa hơn chỉ nhìn tệp cấu hình.

Cấu hình cá nhân, chương trình khởi động phiên hoặc môi trường được truyền từ bên ngoài vẫn có thể ghi đè mặc định toàn máy. Không thêm cùng một export vào `.bashrc`, `.profile` và nhiều tệp khác đồng thời; hãy xác định điểm đang tạo giá trị sai.

Nếu không muốn đổi giao diện, có thể giữ `LANG` tiếng Anh với locale UTF-8 đã có và chỉ chỉnh nhóm cần thiết. Tiếng Việt trong tệp không bắt buộc mọi thông báo hệ thống phải được dịch sang tiếng Việt.

## 9. Tạo mẫu UTF-8 không phụ thuộc bộ gõ

Để tách lỗi nhập tiếng Việt khỏi lỗi hiển thị, tạo một tệp có byte biết trước. Các lệnh bên dưới chỉ dùng ký tự ASCII trong phần biểu diễn byte:

```bash
lab_locale_dir=$(mktemp -d) &&
printf 'Ti\341\272\277ng Vi\341\273\207t\n' \
  > "$lab_locale_dir/vietnamese.txt"
```

Chỉ tiếp tục nếu khối tạo thư mục và ghi mẫu thành công. Dãy byte được chọn biểu diễn dòng `Tiếng Việt` bằng UTF-8, kết thúc bằng newline. Tệp mẫu không phụ thuộc việc bộ gõ đã cấu hình Telex/VNI hay chưa.

Kiểm tra dữ liệu:

```bash
od -An -tx1 "$lab_locale_dir/vietnamese.txt"
```

Dãy byte mong đợi:

```text
54 69 e1 ba bf 6e 67 20 56 69 e1 bb 87 74 0a
```

Hai chữ có dấu được dùng ở đây là `ế` với byte `e1 ba bf` và `ệ` với byte `e1 bb 87`. Byte `0a` cuối là newline.

Kiểm tra UTF-8 hợp lệ bằng chuyển đổi cùng bộ mã:

```bash
if iconv -f UTF-8 -t UTF-8 "$lab_locale_dir/vietnamese.txt" > /dev/null; then
    printf '%s\n' 'Mẫu là UTF-8 hợp lệ'
else
    printf '%s\n' 'Không xác nhận được UTF-8 hợp lệ' >&2
fi
```

Ở bài thử này, `-f` và `-t` đặt rõ mã nguồn và mã đích; không phụ thuộc bộ mã mặc định của locale. Đầu ra được bỏ vào `/dev/null`, tệp nguồn không bị thay đổi.

Xem bằng terminal:

```bash
cat -- "$lab_locale_dir/vietnamese.txt"
```

Nếu byte đúng, phép kiểm tra thành công nhưng hình ảnh vẫn sai, hãy kiểm tra cấu hình giải mã UTF-8 của terminal và phông chữ. Không dùng `iconv` chuyển đổi đi chuyển đổi lại một mẫu đã đúng chỉ để chữa lỗi vẽ chữ.

## 10. Đếm byte khác đếm ký tự

Với tệp mẫu vừa tạo:

```bash
wc -c < "$lab_locale_dir/vietnamese.txt"
LC_ALL=vi_VN.UTF-8 wc -m < "$lab_locale_dir/vietnamese.txt"
```

Khi locale tiếng Việt đã sẵn có, kết quả mong đợi là:

| Phép đo | Kết quả | Giải thích |
| --- | --- | --- |
| `wc -c` | 15 | Đếm toàn bộ byte, gồm newline |
| `wc -m` trong locale UTF-8 | 11 | 10 ký tự của `Tiếng Việt` và 1 newline |

Không chép lại con số này cho một chuỗi nhìn tương tự nhưng có Unicode kết hợp, dấu cách khác hoặc newline khác. Nó đúng với dãy byte mẫu đã cho.

Thêm một cặp mẫu nhìn có thể giống nhau:

```bash
printf '\303\251\n' > "$lab_locale_dir/precomposed.txt"
printf 'e\314\201\n' > "$lab_locale_dir/combining.txt"
```

Mẫu đầu là một mã `é` và newline; mẫu sau là `e`, dấu sắc kết hợp và newline. Trong locale UTF-8, số ký tự do `wc -m` đếm lần lượt là 2 và 3. Nếu terminal dựng chữ tốt, cả hai có thể trông như cùng một chữ có dấu.

Điều này giải thích vì sao đếm ký tự không luôn là đếm “chữ người dùng nhìn thấy” hay độ rộng cột terminal. Chuẩn hóa Unicode là một bước xử lý riêng theo nhu cầu ứng dụng; `iconv` kiểm tra UTF-8 không tự đảm bảo hai cách biểu diễn trở thành cùng một dạng.

## 11. Kiểm tra và chuyển mã tệp: không đoán bừa

### Phép kiểm tra hợp lệ trả lời câu hỏi hẹp

Một tệp qua được `iconv -f UTF-8 -t UTF-8` chứng minh nó có thể được xử lý như UTF-8 theo công cụ đó. Nó không chứng minh tác giả ban đầu định viết gì.

Ví dụ, văn bản bị đọc sai mã rồi lưu lại có thể trở thành một chuỗi UTF-8 **hợp lệ nhưng sai nội dung**. Đổi locale không tự khôi phục ý định ban đầu. Nếu dữ liệu đã bị thay bằng `?` hoặc ký tự thay thế và nguồn gốc không còn, thông tin có thể đã mất.

Công cụ nhận diện tệp như `file` có thể gợi ý bộ mã khi có sẵn, nhưng kết quả là suy đoán dựa trên nội dung. Đối với tệp cũ, hãy tìm thông tin từ ứng dụng xuất tệp, lựa chọn encoding khi lưu, tài liệu hệ thống hoặc một mẫu nguồn đã biết đúng.

### Thực hành chuyển mã với nguồn biết trước

Tạo tệp mẫu ISO-8859-1 chứa `café`:

```bash
printf 'caf\351\n' > "$lab_locale_dir/latin1.txt"
```

Đây là nguồn được bài xác định mã hóa, không phải tệp UTF-8. Chuyển sang **một tệp khác**:

```bash
iconv -f ISO-8859-1 -t UTF-8 \
  "$lab_locale_dir/latin1.txt" \
  > "$lab_locale_dir/cafe-utf8.txt"
```

Chỉ sử dụng kết quả khi lệnh hoàn thành thành công. Nếu chuyển đổi lỗi, tệp đích có thể đã được tạo và chứa một phần dữ liệu; sự tồn tại của nó không chứng minh chuyển đổi hoàn chỉnh.

Không dùng cùng một đường dẫn nguồn và đích với redirection như:

```text
iconv ... tep-nguon > tep-nguon
```

Shell có thể cắt rỗng tệp đích trước khi `iconv` đọc nguồn. Giữ nguyên bản nguồn, ghi sang tệp mới, kiểm tra mã kết thúc và đối chiếu nội dung rồi mới thay thế theo quy trình cần thiết.

Theo [hướng dẫn iconv trên Ubuntu](https://manpages.ubuntu.com/manpages/focal/man1/iconv.1.html), `-f` chọn bộ mã nguồn và `-t` chọn bộ mã đích. Các tùy chọn bỏ qua ký tự hoặc chuyển tự có thể làm mất thông tin; không dùng chúng như cách “sửa” dữ liệu quan trọng mà chưa hiểu phần nào bị loại.

Với dữ liệu tiếng Việt cũ, Windows-1258, TCVN3 và những hệ mã/phông cũ không được xem là một thứ. Khả năng chuyển đổi phụ thuộc công cụ và mã cụ thể; `iconv -l` cho biết các mã mà bản cài hiện tại nhận. Không thử hàng loạt bộ mã rồi chọn kết quả chỉ vì nó ít ký tự lạ hơn.

## 12. Terminal, phông chữ và bộ gõ

### Terminal đồ họa và terminal qua SSH

Terminal cần giải mã byte theo UTF-8, đồng thời phông được chọn hoặc phông thay thế cần có ký tự tiếng Việt. Các vấn đề có thể khác nhau:

- Chuỗi xuất hiện thành những cụm ký tự lạ: kiểm tra mã hóa và việc giải mã không thống nhất.
- Ô vuông hoặc glyph thiếu: kiểm tra phông chữ, không chỉ locale.
- Dấu kết hợp đứng lệch hoặc độ rộng bất thường: kiểm tra phông và bộ dựng chữ.
- Mẫu byte biết trước hiển thị đúng nhưng không gõ được: kiểm tra bộ gõ, không chuyển mã tệp mẫu.

Không đặt tên một phông cụ thể làm điều kiện duy nhất; terminal có thể dùng cơ chế fallback. Hãy chọn phông hỗ trợ tiếng Việt trong cấu hình terminal đang dùng và thử lại với cùng tệp mẫu.

### Console ảo không giống terminal đồ họa

Console văn bản chuyển bằng tổ hợp phím chức năng có giới hạn phông và khả năng dựng chữ khác terminal đồ họa. Việc terminal đồ họa hiển thị đúng chưa đảm bảo console cũng hiển thị giống hệt.

Không chạy công cụ đổi phông console ở một phiên SSH rồi mong terminal trên máy khách thay phông theo. Màn hình nào vẽ chữ thì cấu hình phông của màn hình đó mới có ý nghĩa.

### Bộ gõ là cấu hình nhập, không phải locale

Để gõ tiếng Việt, môi trường desktop cần phương thức nhập phù hợp và bố cục phím được chọn đúng. Cách đặt trong Settings, IBus hoặc Fcitx phụ thuộc desktop và bộ gõ đã cài; máy Ubuntu Server chỉ truy cập SSH thường nhận văn bản đã được bộ gõ ở máy khách tạo sẵn.

Nếu paste `Tiếng Việt` từ một nguồn đúng thì hiển thị bình thường, nhưng tự gõ không ra dấu, bước tiếp theo là kiểm tra phương thức nhập. Không cần đổi toàn bộ locale của máy chủ chỉ để sửa bộ gõ ở máy khách.

## 13. SSH, container và tiến trình đang chạy

### Môi trường SSH có thể khác đăng nhập tại máy

Một máy có thể hoạt động bình thường tại console nhưng cảnh báo locale khi SSH từ một máy khác. Nguyên nhân có thể là máy khách gửi tên locale mà máy chủ chưa có.

So sánh tại hai phía:

```bash
locale
locale -a
```

Ở đây “hai phía” nghĩa là chạy trên máy khách và trong phiên máy chủ, không chỉ mở hai terminal trên cùng một hệ điều hành.

OpenSSH có `SendEnv` ở phía khách và `AcceptEnv` ở phía máy chủ để điều khiển việc gửi/nhận các biến môi trường. Xem cấu hình có hiệu lực và chính sách hệ thống trước khi chỉnh; không tắt mọi biến môi trường hoặc thay cấu hình SSH toàn cục chỉ vì thấy một cảnh báo. [Tài liệu ssh_config](https://man7.org/linux/man-pages/man5/ssh_config.5.html) mô tả cơ chế `SendEnv`.

Hướng sửa có thể là chuẩn bị locale cần dùng trên máy chủ, hoặc điều chỉnh phạm vi biến gửi cho đúng máy. Chọn theo chính sách của môi trường thay vì đoán rằng locale của máy cá nhân phải tồn tại trên mọi server.

### Container có hệ thống tệp và gói riêng

Host có `vi_VN.UTF-8` không đảm bảo container có dữ liệu locale đó. Đặt `ENV LANG=vi_VN.UTF-8` trong image mà không chuẩn bị hỗ trợ tương ứng có thể chỉ tạo một giá trị môi trường không dùng được.

Kiểm tra ngay bên trong container. Nếu image dùng libc hoặc bản phân phối khác Ubuntu, cách tạo locale có thể khác. Với công việc chỉ cần UTF-8 và không cần quy ước vùng tiếng Việt, một locale UTF-8 đã có có thể phù hợp hơn việc thêm mọi dữ liệu ngôn ngữ.

### Dịch vụ không kế thừa shell vừa sửa

Một dịch vụ đã chạy từ trước, tác vụ định kỳ hoặc ứng dụng được desktop khởi động có thể nhận môi trường khác terminal đang mở. Export trong Bash không tự sửa môi trường các tiến trình độc lập đó.

Khi cùng tệp hiển thị đúng ở terminal nhưng dịch vụ xử lý sai, cần xem môi trường và cấu hình mã hóa của chính dịch vụ. Việc khởi động lại dịch vụ là thao tác vận hành riêng, không phải bước bắt buộc để thử toàn bộ bài học này.

## 14. Locale trong script quản trị

Locale tác động cả hành vi xử lý, không chỉ cách dịch thông báo. Sắp xếp, lớp ký tự, số thập phân và tên tháng có thể thay đổi giữa môi trường cá nhân với server.

Nếu một thao tác cần thứ tự byte ổn định cho dữ liệu máy xử lý, có thể giới hạn biến cho đúng lệnh:

```bash
LC_ALL=C sort "$lab_locale_dir/vietnamese.txt"
```

Lệnh vẫn có thể chuyển các byte nguyên vẹn ra đầu ra, nhưng quy tắc xử lý không còn là quy tắc ngôn ngữ tiếng Việt. Không lấy cách này làm bằng chứng rằng mọi công cụ chạy trong `C` đều hiểu đầy đủ ký tự nhiều byte.

Nếu chỉ muốn cố định sắp xếp mà vẫn giữ nhóm ký tự của môi trường UTF-8, cần bỏ biến ghi đè toàn bộ trong phạm vi lệnh rồi đặt riêng nhóm:

```bash
env -u LC_ALL LC_COLLATE=C sort "$lab_locale_dir/vietnamese.txt"
```

Các giả định còn lại, đặc biệt `LC_CTYPE`, phải được kiểm tra theo yêu cầu. Không export `LC_ALL=C` toàn phiên rồi quên rằng các bước đếm/xử lý ký tự sau cũng bị ảnh hưởng.

Đối với ngày giờ dùng trong tên tệp hoặc báo cáo máy đọc, ưu tiên format rõ thay vì phân tích tên thứ/tháng đã dịch:

```bash
date '+%Y-%m-%dT%H:%M:%S%z'
```

Format này không tự đổi múi giờ và không thay thế mọi yêu cầu chuẩn hóa thời gian của ứng dụng. Nó chỉ làm ý định định dạng rõ hơn so với việc cắt cột từ đầu ra `date` mặc định.

Một script cần UTF-8 nên ghi rõ yêu cầu về dữ liệu đầu vào, môi trường và cách xuất tệp. Đừng coi việc một lần chạy đúng trên laptop là đủ để bảo đảm cùng kết quả trong SSH, container hoặc dịch vụ nền.

## 15. Quy trình chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý hợp lý |
| --- | --- | --- |
| Cảnh báo tên locale không tồn tại | `locale`, `locale -a`, biến ưu tiên cao | Sửa giá trị hoặc chuẩn bị locale đúng trên môi trường đang chạy |
| Mọi tệp đúng ở máy khác nhưng sai tại terminal này | Mẫu byte biết trước, giải mã terminal | Đồng bộ UTF-8, kiểm tra phông |
| Chỉ một tệp bị sai chữ | Nguồn gốc tệp, byte, cấu hình mở tệp | Xác định mã nguồn trước khi chuyển sang tệp mới |
| Có ô vuông nhưng byte và UTF-8 đúng | Phông và fallback | Chọn phông có ký tự cần thiết |
| Paste đúng, gõ không ra tiếng Việt | Phương thức nhập và bố cục phím | Sửa bộ gõ tại máy đang nhập |
| Sửa LANG mà nhóm không đổi | `LC_ALL`, nhóm `LC_...`, tiến trình cũ | Gỡ đúng lớp ghi đè, thử trong tiến trình mới |
| Chỉ SSH mới cảnh báo | Locale hai phía, biến gửi/nhận | Chọn cấu hình tương thích theo máy |
| UTF-8 hợp lệ nhưng câu chữ vẫn sai | Lịch sử đọc/lưu/chuyển mã | Tìm nguồn đúng, không chuyển mã ngẫu nhiên |

Thứ tự hiệu quả là **quan sát môi trường → kiểm tra dữ liệu biết trước → khoanh vùng lớp lỗi → thay đổi trong phạm vi nhỏ → xác minh lại**. Chỉ đổi mặc định toàn máy khi đã biết đó là mục đích cần đạt.

## 16. Bài thực hành và hướng đối chiếu

### Đề bài

1. Ghi lại `LANG`, `LC_ALL`, charmap hiện tại và các locale UTF-8 sẵn có trên máy lab. Giải thích vì sao `LC_ALL` rỗng chưa phải lỗi.
2. Không gõ trực tiếp tiếng Việt, tạo tệp mẫu `vietnamese.txt` từ dãy byte ở phần trước. Kiểm tra byte, tính hợp lệ UTF-8 và cách hiển thị.
3. Khi locale UTF-8 đã có, so sánh `wc -c` và `wc -m` của tệp mẫu. Tính cả newline.
4. Cho `LANG=vi_VN.UTF-8`, `LC_TIME=en_US.UTF-8`, `LC_ALL=C`. Giải thích locale của nhóm thời gian và điều gì xảy ra khi chỉ bỏ `LC_ALL`.
5. Tạo hai tệp biểu diễn `é` bằng mã dựng sẵn và bằng dấu kết hợp. Giải thích vì sao trông giống nhau nhưng đếm khác nhau.
6. Một tệp qua kiểm tra UTF-8 nhưng toàn chữ sai; một tệp khác có chữ đúng nhưng hiện ô vuông. Nêu hướng chẩn đoán riêng cho mỗi trường hợp.
7. Máy khách SSH gửi `vi_VN.UTF-8`, máy chủ không có locale đó. Đổi phông ở máy chủ có giải quyết cảnh báo locale không? Cần kiểm tra ở đâu?

### Hướng đối chiếu

**Câu 1:** `LANG` là mặc định, `LC_ALL` khác rỗng mới ghi đè các nhóm. Giá trị rỗng để các nhóm riêng hoặc `LANG` có hiệu lực. `locale -a` là danh sách có sẵn, khác giá trị đang được chọn.

**Câu 2:** Byte phải trùng dãy `54 69 e1 ba bf 6e 67 20 56 69 e1 bb 87 74 0a`. Phép thử `iconv` không được báo lỗi. Nếu các điều kiện đó đạt mà chữ vẫn sai hình ảnh, chuyển hướng sang terminal và phông thay vì sửa tệp mẫu.

**Câu 3:** Tệp đúng mẫu có 15 byte và 11 ký tự tính cả newline trong locale UTF-8. Không loại newline khỏi một phép đếm nhưng giữ ở phép kia rồi so sánh.

**Câu 4:** Khi còn `LC_ALL=C`, nhóm thời gian dùng C. Khi bỏ nó, `LC_TIME=en_US.UTF-8` thắng `LANG` cho riêng nhóm thời gian, với điều kiện locale đó hợp lệ và có sẵn.

**Câu 5:** Một tệp có một mã chữ `é`, tệp kia có hai mã `e` và dấu sắc kết hợp; newline tạo thêm một ký tự ở cả hai. Giống hình ảnh không đồng nghĩa giống byte hay đã được chuẩn hóa về cùng dạng.

**Câu 6:** Trường hợp câu chữ sai cần tìm lịch sử encoding và bản nguồn đúng; UTF-8 hợp lệ chưa khẳng định nội dung đúng. Trường hợp ô vuông với dữ liệu đúng cần kiểm tra glyph/phông và khả năng dựng chữ.

**Câu 7:** Phông không tạo dữ liệu locale cho thư viện của máy chủ. Kiểm tra `locale`, danh sách locale tại máy chủ và chính sách gửi/nhận biến SSH; phông terminal nằm ở nơi thực sự vẽ chữ, thường là máy khách.

### Tiêu chí hoàn thành

Người học giải thích được giá trị nào có hiệu lực, chứng minh được byte của tệp mẫu và phân biệt được lỗi nhập, lỗi mã hóa, lỗi locale với lỗi hiển thị. Nếu đã đổi mặc định hệ thống, phải kiểm tra bằng một phiên đăng nhập mới và biết giá trị cấu hình trước đó để có thể khôi phục.

Một môi trường Linux xử lý tiếng Việt tốt không chỉ có tên locale đúng. Nó cần dữ liệu được lưu đúng mã, chương trình được chạy với môi trường phù hợp và terminal có khả năng hiển thị những ký tự đó.