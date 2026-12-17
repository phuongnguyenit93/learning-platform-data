# Nén, giải nén và lưu trữ bằng tar, gzip, xz và zip

Đóng gói một cây thư mục để chuyển sang máy khác cần giữ tên, đường dẫn và dữ liệu bên trong. Giảm dung lượng của một tệp log là một việc khác. `tar` giúp gom nhiều đối tượng thành archive; `gzip` và `xz` nén một luồng dữ liệu; ZIP vừa lưu nhiều thành viên vừa có cơ chế nén của định dạng đó. Phân biệt các vai trò giúp chọn lệnh đúng và hiểu mình sẽ nhận được gì khi giải nén.

Bài thuộc chương Tệp và thư mục, dùng **Bash trên Ubuntu**, GNU tar, GNU gzip, XZ Utils và Info-ZIP. Người học sẽ tạo archive, xem danh sách trước khi giải, kiểm tra luồng nén và khôi phục vào một thư mục mới để đối chiếu. Dữ liệu thực hành hoàn toàn nằm trong thư mục tạm riêng; không cần giải nén vào `/etc` hay chạy với quyền root.

## 1. Archive và compression là hai lớp

**Lưu trữ/đóng gói** ghi nhiều tệp, thư mục và thông tin liên quan vào một cấu trúc chung. **Nén** mã hóa dữ liệu theo cách có thể giảm dung lượng mà vẫn phục hồi dữ liệu gốc với các định dạng không mất dữ liệu đang học.

```text
Nhiều tệp + cấu trúc thư mục
              |
              v
             tar  -> package.tar
              |
       +------+------+
       |             |
      gzip           xz
       |             |
 package.tar.gz  package.tar.xz
```

ZIP có cấu trúc archive riêng, không phải chỉ là `gzip` đổi đuôi:

```text
Nhiều tệp + đường dẫn -> zip -> package.zip
```

| Đuôi thường gặp | Các lớp dữ liệu | Cách đọc ý định |
| --- | --- | --- |
| `.tar` | Archive tar | Gom tệp, không tự có nghĩa đã nén |
| `.gz` | Luồng gzip | Thường là một tệp/luồng đã nén |
| `.tar.gz` hoặc `.tgz` | Tar bên trong gzip | Giải nén gzip rồi đọc archive tar |
| `.xz` | Luồng xz | Không tự là một cây thư mục |
| `.tar.xz` hoặc `.txz` | Tar bên trong xz | Giải nén xz rồi đọc archive tar |
| `.zip` | Archive ZIP | Dùng công cụ hiểu ZIP |

Đổi tên `data.tar` thành `data.tar.gz` không nén dữ liệu. Đuôi là quy ước nhận biết, không phải bằng chứng về định dạng thực.

Nén cũng không phải mã hóa bảo mật. Các tệp trong một `.tar.gz` bình thường có thể được người có quyền đọc archive giải ra. Việc có mật khẩu, nếu một định dạng hỗ trợ, cần được đánh giá theo cơ chế mã hóa cụ thể; không suy từ chữ “compressed” rằng nội dung đã được bảo vệ.

## 2. Kiểm tra công cụ và chuẩn bị lab

Xem các lệnh có sẵn:

```bash
command -v tar
command -v gzip
command -v xz
command -v zip
command -v unzip
```

Nếu máy Ubuntu lab được phép cài phần mềm và thiếu công cụ cần dùng, các gói liên quan là `tar`, `gzip`, `xz-utils`, `zip`, `unzip`. Ví dụ cài riêng các công cụ nén còn thiếu:

```bash
sudo apt install xz-utils zip unzip
```

Không cần cài lại phần đã có. Cài gói là thay đổi quản trị của máy, khác với các thao tác dữ liệu mẫu bên dưới.

Tạo khu vực làm việc mới:

```bash
lab_archive_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_archive_dir"
```

Chỉ tiếp tục khi tạo thành công. Giữ nguyên biến `lab_archive_dir` trong cùng phiên Bash.

Tạo cây nguồn và các thư mục đầu ra:

```bash
mkdir -p -- "$lab_archive_dir/package/docs" \
  "$lab_archive_dir/package/config" \
  "$lab_archive_dir/package/cache" \
  "$lab_archive_dir/package/empty-dir" \
  "$lab_archive_dir/out" \
  "$lab_archive_dir/single"

printf '%s\n' 'Ubuntu archive lab' 'Du lieu nguon phai duoc giu nguyen' \
  > "$lab_archive_dir/package/README.txt"

printf '%s\n' 'Ghi chu mau, khong phai cau hinh he thong' \
  > "$lab_archive_dir/package/docs/ghi chu.txt"

printf '%s\n' 'mode=lab' 'port=8080' \
  > "$lab_archive_dir/package/config/app.conf"

printf '%s\n' 'tep an cua bai thuc hanh' \
  > "$lab_archive_dir/package/.lab-note"

printf '%s\n' 'cache chi de minh hoa loai tru' \
  > "$lab_archive_dir/package/cache/transient.log"
```

Cây nguồn có năm tệp thường, một thư mục rỗng và các thư mục cha. `app.conf` chỉ là mẫu văn bản, không được dịch vụ thật sử dụng. Các tệp archive sẽ đặt trong `out`, **ngoài cây package đang đóng gói**, để tránh tự đưa archive đang tạo vào chính nó.

Kiểm tra cả tên ẩn:

```bash
ls -la -- "$lab_archive_dir/package"
find "$lab_archive_dir/package" -type f -print
```

Trong bài này không sửa cây `package` sau khi tạo. Điều đó giúp các phép so sánh sau phản ánh quá trình đóng gói–khôi phục, không bị thay đổi nguồn xen vào.

## 3. Đọc các tùy chọn cốt lõi của tar

| Tùy chọn | Vai trò |
| --- | --- |
| `-c` | Tạo archive mới |
| `-t` | Liệt kê thành viên trong archive |
| `-x` | Trích xuất thành viên |
| `-f FILE` | Chọn tệp archive để đọc hoặc ghi |
| `-v` | In thêm tên/thông tin trong thao tác |
| `-C DIR` | Chuyển thư mục làm việc của tar tại vị trí tương ứng |
| `-z` | Lọc qua gzip |
| `-J` | Lọc qua xz; chữ J hoa |

Chọn một thao tác chính như tạo, liệt kê hoặc trích xuất. Không ghép `-c` với `-x` rồi mong tar hiểu đó là “tạo ra các tệp từ archive”. Hai thao tác có hướng dữ liệu trái nhau.

Để dễ đọc, bài thường tách `-f` cùng đối số:

```text
tar -c -f ARCHIVE -C THU_MUC_CHA TEN_NGUON
```

Đối số ngay sau `-f` là tên archive, không phải tệp thành viên. Nhầm vị trí này có thể chọn sai tệp để đọc hoặc ghi.

`-v` là chế độ hiển thị thêm, không phải chế độ chạy thử. `tar -cvf ...` vẫn thực hiện việc tạo và có thể thay archive đích đã tồn tại.

Các thao tác nền được trình bày trong [GNU tar: Basic Operations](https://www.gnu.org/software/tar/manual/html_node/Basic-tar.html). Khi gặp cú pháp khác trên Internet, đọc thao tác và đối số thay vì chỉ ghi nhớ một chuỗi chữ như `czvf`.

## 4. Tạo archive tar chưa nén

```bash
tar -c -f "$lab_archive_dir/out/package.tar" \
  -C "$lab_archive_dir" package
```

Đọc lệnh:

1. Tạo mới `out/package.tar`.
2. Tar chuyển sang thư mục lab để chọn nguồn.
3. Ghi cây có tên `package` và các thành viên bên trong.

Tên được lưu trong archive bắt đầu bằng `package/`, không phải toàn đường dẫn `/tmp/...` của máy đang tạo. Cấu trúc tên tương đối giúp khôi phục ở một vị trí khác mà vẫn có một thư mục bao bên ngoài.

Nguồn không bị xóa. Archive là một tệp mới chứa bản đóng gói của dữ liệu được đọc, không phải một lần di chuyển cây nguồn.

`-C` chỉ thay thư mục làm việc của tiến trình tar, không đổi thư mục hiện tại của Bash sau khi lệnh kết thúc. Vị trí của `-C` có ý nghĩa đối với những tên được xử lý sau đó. [GNU tar về thay thư mục làm việc](https://www.gnu.org/software/tar/manual/html_node/directory.html) giải thích cách chọn tên được ghi vào archive.

### Vì sao không dùng package/*?

Đưa chính thư mục `package` cho tar cho phép nó đi qua cây, gồm cả `.lab-note` và `empty-dir`. Nếu để Bash mở rộng `package/*` theo cấu hình thông thường, các tên ẩn trực tiếp bên trong có thể bị bỏ sót trước khi tar nhận danh sách.

Nếu muốn archive chỉ chứa các mục bên trong mà không có lớp `package/`, có thể dùng một tên archive mới:

```bash
tar -c -f "$lab_archive_dir/out/contents-only.tar" \
  -C "$lab_archive_dir/package" .
```

Lúc này các tên thường bắt đầu bằng `./...`. Khi giải ra, chúng xuất hiện trực tiếp trong thư mục đích, không tự được bao thêm `package`. Lựa chọn này tác động cấu trúc khôi phục nên phải chủ động, không chọn chỉ vì lệnh ngắn hơn.

## 5. Xem danh sách trước khi trích xuất

```bash
tar -t -f "$lab_archive_dir/out/package.tar"
```

Có thể xem thêm thông tin:

```bash
tar -tv -f "$lab_archive_dir/out/package.tar"
```

Những mục cần nhận ra gồm:

```text
package/
package/README.txt
package/docs/
package/docs/ghi chu.txt
package/config/
package/config/app.conf
package/.lab-note
package/cache/
package/cache/transient.log
package/empty-dir/
```

Thứ tự liệt kê có thể khác; điều quan trọng là tập tên và cấu trúc. `tar -t` đọc archive, không giải các tệp đó ra filesystem.

Trước một archive từ nguồn khác, quan sát xem:

- Có một thư mục bao hay nhiều mục sẽ rải trực tiếp vào đích?
- Tên, loại thành viên và số lượng có hợp lý với dữ liệu mong đợi?
- Có symlink, tên bất thường hoặc dữ liệu rất lớn cần xem xét riêng?

Danh sách giúp hiểu archive nhưng không tự chứng minh nguồn đáng tin, mọi byte nội dung đúng hoặc việc giải ra không gặp lỗi môi trường. Với archive có lượng lớn thành viên, đọc vài dòng đầu không thay thế xem xét toàn bộ phạm vi.

## 6. Trích xuất tar vào một thư mục mới

Tạo đích trống:

```bash
mkdir -- "$lab_archive_dir/restore-tar"
```

Chỉ giải khi việc tạo đích thành công và đó đúng là thư mục mới của lab:

```bash
tar -x -f "$lab_archive_dir/out/package.tar" \
  -C "$lab_archive_dir/restore-tar"
```

Kết quả có đường dẫn:

```text
restore-tar/package/README.txt
restore-tar/package/docs/ghi chu.txt
restore-tar/package/config/app.conf
restore-tar/package/.lab-note
restore-tar/package/cache/transient.log
restore-tar/package/empty-dir/
```

Tar không tự tạo `restore-tar` thay cho bước `mkdir` trong cách dùng này; thư mục `-C` cần tồn tại. Tệp archive nguồn vẫn còn sau trích xuất.

Kiểm tra:

```bash
ls -la -- "$lab_archive_dir/restore-tar/package"
diff -r -- "$lab_archive_dir/package" \
  "$lab_archive_dir/restore-tar/package"
```

Nếu hai cây có cùng tên và nội dung tệp theo phép so sánh này, `diff -r` không in chênh lệch và trả 0. Nếu nó in khác biệt hoặc lỗi, đọc và xác định trước khi coi bản khôi phục dùng được.

`diff -r` ở đây kiểm tra dữ liệu/cấu trúc cần cho bài mẫu, không chứng minh toàn bộ ACL, xattr, ownership hoặc mọi metadata đặc biệt giống nguồn. Những yêu cầu đó cần kiểm tra riêng khi làm backup hệ thống.

### Trích xuất chỉ một thành viên

Dùng đúng tên đã xuất hiện trong danh sách archive:

```bash
mkdir -- "$lab_archive_dir/restore-one"
tar -x -f "$lab_archive_dir/out/package.tar" \
  -C "$lab_archive_dir/restore-one" \
  'package/docs/ghi chu.txt'
```

Các thư mục cha cần thiết cho thành viên được tạo trong đích. Việc chọn một tên không tự cắt bỏ các thành phần `package/docs` khỏi đường dẫn. Đừng đoán tên thành viên từ vị trí nguồn trên máy; dùng `tar -t` để đối chiếu.

## 7. gzip: nén một tệp và giữ bản gốc

Đặt một tệp riêng ngoài cây package:

```bash
cp -- "$lab_archive_dir/package/README.txt" \
  "$lab_archive_dir/single/demo-gzip.txt"
```

Nén nhưng giữ bản gốc:

```bash
gzip -k -- "$lab_archive_dir/single/demo-gzip.txt"
```

Sau thành công, cả `demo-gzip.txt` và `demo-gzip.txt.gz` tồn tại. Không có `-k` hoặc cơ chế ghi stdout, gzip thông thường thay tệp nguồn bằng bản nén sau khi thành công. Vì vậy đừng thử trên bản duy nhất của dữ liệu chưa có backup.

Theo [hướng dẫn GNU gzip](https://www.gnu.org/software/gzip/manual/html_node/Invoking-gzip.html), `-k` giữ đầu vào, `-c` gửi đầu ra tới stdout và `-d` chọn giải nén. Viết rõ các tùy chọn giúp dự đoán tệp nào sẽ còn sau lệnh.

### Nén ra một đường dẫn do mình chọn

```bash
gzip -c -- "$lab_archive_dir/package/README.txt" \
  > "$lab_archive_dir/out/readme.txt.gz"
```

Nguồn giữ nguyên vì gzip gửi dữ liệu nén ra stdout; shell ghi stdout sang tệp đích. Không để byte nén chạy thẳng ra terminal và đừng chọn cùng đường dẫn cho nguồn với redirection đích.

Shell có thể tạo hoặc cắt tệp đích trước khi gzip đọc xong nguồn. Nếu lệnh nén thất bại, một tệp đích dở dang vẫn có thể tồn tại. Chỉ sử dụng nó sau khi lệnh thành công và được kiểm tra phù hợp.

### Kiểm tra và giải ra tệp mới

```bash
gzip -t -- "$lab_archive_dir/out/readme.txt.gz"
```

Kiểm tra thường không in thông điệp khi thành công; xem mã kết thúc, không yêu cầu phải có một câu “OK”. Sau đó:

```bash
gzip -dc -- "$lab_archive_dir/out/readme.txt.gz" \
  > "$lab_archive_dir/single/readme-from-gzip.txt"

cmp -- "$lab_archive_dir/package/README.txt" \
  "$lab_archive_dir/single/readme-from-gzip.txt"
```

`-dc` giải nén ra stdout; tệp `.gz` vẫn được giữ. `cmp` không in khác biệt khi hai tệp giống hệt và phép so sánh thành công.

`gzip -r` nếu được dùng sẽ xử lý các tệp trong cây, không biến cả cây thành một archive duy nhất có cấu trúc như tar. Muốn một gói gồm nhiều tệp thì dùng tar kết hợp gzip.

## 8. xz: cùng mô hình luồng, định dạng khác

Nén một tệp mẫu riêng:

```bash
cp -- "$lab_archive_dir/package/README.txt" \
  "$lab_archive_dir/single/demo-xz.txt"

xz -k -- "$lab_archive_dir/single/demo-xz.txt"
```

`-k` giữ tệp nguồn. Nếu không giữ và không ghi stdout, xz cũng thường bỏ nguồn sau khi tạo đầu ra thành công. `xz` không mặc định gom nhiều tệp thành một archive có cấu trúc thư mục.

Tạo đầu ra bằng stdout:

```bash
xz -c -- "$lab_archive_dir/package/README.txt" \
  > "$lab_archive_dir/out/readme.txt.xz"
```

Kiểm tra:

```bash
xz -t -- "$lab_archive_dir/out/readme.txt.xz"
```

Giải vào một tên mới:

```bash
xz -dc -- "$lab_archive_dir/out/readme.txt.xz" \
  > "$lab_archive_dir/single/readme-from-xz.txt"

cmp -- "$lab_archive_dir/package/README.txt" \
  "$lab_archive_dir/single/readme-from-xz.txt"
```

Các chế độ giữ nguồn, stdout và kiểm tra được mô tả trong [hướng dẫn chính thức XZ Utils](https://tukaani.org/xz/man/xz.1.html). `xz -t` kiểm tra luồng nén mà không tạo cây tệp khôi phục.

XZ thường là lựa chọn đáng cân nhắc khi muốn tỉ lệ nén tốt cho dữ liệu phù hợp, đổi lại có thể cần nhiều CPU/RAM và thời gian hơn. Không có quy tắc “xz luôn nhỏ hơn” cho mọi đầu vào. Tệp rất nhỏ, dữ liệu ngẫu nhiên hoặc dữ liệu đã nén có thể không giảm, thậm chí tăng vì phần thông tin bổ sung của định dạng.

Các mức như `-1` đến `-9` điều chỉnh đánh đổi tài nguyên và nén; số lớn không phải lựa chọn tốt nhất cho mọi server. Bài dùng mức mặc định và dữ liệu nhỏ, không suy hiệu năng thực từ vài byte chênh lệch trong lab.

## 9. Tạo tar.gz và tar.xz trực tiếp

### Tar kết hợp gzip

```bash
tar -cz -f "$lab_archive_dir/out/package.tar.gz" \
  -C "$lab_archive_dir" package
```

### Tar kết hợp xz

```bash
tar -cJ -f "$lab_archive_dir/out/package.tar.xz" \
  -C "$lab_archive_dir" package
```

Cả hai lưu cùng cây nguồn. `-z` chọn gzip, `-J` chọn xz. Đây là các lựa chọn tích hợp của tar để khỏi tạo tệp `.tar` trung gian bằng tay; tar vẫn cần chương trình nén tương ứng hoạt động.

Xem danh sách:

```bash
tar -tz -f "$lab_archive_dir/out/package.tar.gz"
tar -tJ -f "$lab_archive_dir/out/package.tar.xz"
```

Kiểm tra riêng lớp nén:

```bash
gzip -t -- "$lab_archive_dir/out/package.tar.gz"
xz -t -- "$lab_archive_dir/out/package.tar.xz"
```

GNU tar thường có thể nhận dạng lớp nén khi đọc tệp archive thông thường. Bài ghi rõ tùy chọn để người học thấy định dạng đang dùng, thay vì dựa vào tên đuôi hay khả năng tự nhận dạng của một công cụ khác.

### Giải vào hai đích độc lập

```bash
mkdir -- "$lab_archive_dir/restore-gzip" \
  "$lab_archive_dir/restore-xz"

tar -xz -f "$lab_archive_dir/out/package.tar.gz" \
  -C "$lab_archive_dir/restore-gzip"

tar -xJ -f "$lab_archive_dir/out/package.tar.xz" \
  -C "$lab_archive_dir/restore-xz"
```

Sau khi từng lệnh hoàn thành thành công:

```bash
diff -r -- "$lab_archive_dir/package" \
  "$lab_archive_dir/restore-gzip/package"

diff -r -- "$lab_archive_dir/package" \
  "$lab_archive_dir/restore-xz/package"
```

Việc đọc được danh sách và lớp nén hợp lệ là các tín hiệu hữu ích. Một lần khôi phục thực tế vào đích mới còn kiểm tra khả năng tạo cây và đối chiếu nội dung; đừng bỏ qua bước này khi archive có mục tiêu dùng để phục hồi.

## 10. Phân biệt giải nén luồng và trích xuất archive

Giả sử chạy `gzip -d package.tar.gz` theo cách ghi tệp thông thường. Kết quả là một tệp `package.tar`, không phải thư mục `package` đã được tạo ra. Gzip đã hoàn thành đúng lớp việc của nó.

Muốn lấy cây nguồn, còn cần tar đọc tệp `.tar`. Lệnh `tar -xz -f ...` kết hợp hai lớp đó trong một thao tác.

Tương tự, `xz -d package.tar.xz` tạo lớp tar, trong khi `tar -xJ -f ...` xử lý cả lớp nén lẫn archive. Với một tệp `readme.txt.xz` chỉ chứa văn bản nén, không có lớp tar nào để `tar -t` liệt kê.

Có thể kết nối qua pipeline khi cần làm việc với luồng:

```bash
(
    set -o pipefail
    tar -c -f - -C "$lab_archive_dir" package |
      gzip -c > "$lab_archive_dir/out/package-stream.tar.gz"
)
```

Trong cú pháp tar này, đối số `-` sau `-f` có nghĩa stdout. Gzip nhận luồng tar từ stdin. `pipefail` giúp một chặng thất bại làm pipeline trả khác 0 thay vì chỉ xét lệnh cuối; ngoặc tròn giới hạn tùy chọn ở shell con.

Không cần pipeline cho các ví dụ cơ bản khi `tar -cz` đã đủ rõ. Dạng luồng hữu ích để hiểu cách các công cụ phối hợp, đồng thời nhắc rằng một archive dở dang có thể đã xuất hiện ở đích nếu quá trình thất bại.

## 11. ZIP: đóng gói và nén trong một định dạng

Để tạo ZIP có tên thành viên tương đối, chạy trong thư mục lab bằng subshell:

```bash
(
    cd -- "$lab_archive_dir" || exit
    zip -r out/package.zip package
)
```

`-r` đi qua cây package. Chọn thư mục `package` trực tiếp giúp bao gồm cả `.lab-note` và thư mục rỗng theo cách công cụ ghi cây. Không dùng `package/*` để rồi bỏ sót tên ẩn ở bước shell mở rộng.

Subshell giúp Bash bên ngoài vẫn ở thư mục trước đó. Đường dẫn đầu ra `out/package.zip` nằm ngoài cây nguồn.

[Hướng dẫn zip trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/zip.1.html) mô tả cách đệ quy và khớp tên. `zip` có thể cập nhật một archive đã có; chạy lại cùng tên không được mặc định hiểu là “xóa mọi thành viên cũ rồi tạo đúng ảnh nguồn hiện tại”. Nếu một tệp đã biến mất khỏi nguồn, bản cũ của nó vẫn có thể còn trong ZIP được cập nhật.

Với bài lab, dùng tên archive mới khi muốn một ảnh mới rõ ràng. Không sử dụng các tùy chọn xóa/cập nhật đặc biệt chỉ để mô phỏng lại trạng thái ban đầu mà chưa hiểu tác dụng.

### Xem danh sách và kiểm tra

```bash
unzip -l "$lab_archive_dir/out/package.zip"
unzip -t "$lab_archive_dir/out/package.zip"
```

`-l` xem danh sách, kích thước và thông tin được công cụ hiển thị. `-t` đọc và kiểm tra dữ liệu các thành viên mà không trích xuất thành cây đích. Cả hai cần được đánh giá cùng mã kết thúc và thông báo.

### Trích xuất vào đích mới

```bash
mkdir -- "$lab_archive_dir/restore-zip"
unzip "$lab_archive_dir/out/package.zip" \
  -d "$lab_archive_dir/restore-zip"
```

Kiểm tra:

```bash
diff -r -- "$lab_archive_dir/package" \
  "$lab_archive_dir/restore-zip/package"
```

Không có chênh lệch nội dung là kết quả mong đợi của dữ liệu mẫu. Những chế độ liệt kê, kiểm tra và trích xuất được nêu trong [unzip(1) trên Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man1/unzip.1.html).

ZIP tiện cho trao đổi với nhiều hệ điều hành, nhưng độ tương thích tên Unicode, symlink và metadata Unix phụ thuộc công cụ hai phía. Nếu cần giữ chính xác ownership, ACL hoặc xattr của Linux, đừng mặc định ZIP của mọi ứng dụng khôi phục được chúng.

## 12. Kiểm tra tính toàn vẹn có nhiều mức

| Kiểm tra | Câu hỏi được trả lời | Không tự bảo đảm |
| --- | --- | --- |
| `tar -t` | Tar có đọc được danh sách thành viên theo archive không? | Mọi byte nội dung đúng như bản gốc |
| `gzip -t`, `xz -t` | Luồng nén có qua kiểm tra của định dạng/công cụ không? | Nội dung đáng tin hoặc đúng ý định |
| `unzip -t` | Các thành viên ZIP có qua kiểm tra dữ liệu của công cụ không? | Danh tính người tạo, metadata đầy đủ |
| Giải ra rồi `diff -r` | Cây mẫu có cùng tên/nội dung theo phép so sánh không? | Mọi thuộc tính filesystem đặc biệt |
| Đối chiếu checksum nguồn tin cậy | Byte khớp giá trị tham chiếu không? | Giá trị tham chiếu có đáng tin nếu lấy cùng nguồn sai |

Một kiểm tra checksum nội bộ có thể phát hiện hỏng dữ liệu, nhưng không phải chữ ký xác thực nguồn. Người có thể thay cả archive và checksum đi kèm có thể làm chúng vẫn khớp nhau.

### Tạo manifest dữ liệu cho lab

Lưu checksum của năm tệp, dùng tên tương đối bên trong package:

```bash
(
    cd -- "$lab_archive_dir/package" || exit
    sha256sum -- README.txt 'docs/ghi chu.txt' config/app.conf \
      .lab-note cache/transient.log
) > "$lab_archive_dir/out/package.sha256"
```

Kiểm tra tại cây đã giải từ tar.gz:

```bash
(
    cd -- "$lab_archive_dir/restore-gzip/package" || exit
    sha256sum -c "$lab_archive_dir/out/package.sha256"
)
```

Mỗi tệp cần được báo khớp và lệnh hoàn thành thành công. Manifest này không liệt kê thư mục rỗng hay ownership, cũng không tự phát hiện mọi tệp thừa ngoài danh sách; dùng nó cho đúng phạm vi đã định nghĩa.

Không cần đưa thêm dữ liệu nhạy cảm vào archive để kiểm tra. Phần mẫu chứa toàn nội dung được tạo riêng và có thể giữ lại để đối chiếu.

## 13. Tên thành viên và loại trừ dữ liệu

Để bỏ cache khỏi một gói mới:

```bash
tar --exclude='package/cache' \
  -cz -f "$lab_archive_dir/out/package-no-cache.tar.gz" \
  -C "$lab_archive_dir" package
```

Mẫu loại trừ được quote để chương trình nhận mẫu theo ý định, không để shell biến thành danh sách tên trước. Ở ví dụ này, mẫu được chọn theo tên `package/cache` trong cách đóng gói đang dùng.

Kiểm tra:

```bash
tar -tz -f "$lab_archive_dir/out/package-no-cache.tar.gz"
```

Cây archive không có nhánh cache; các thành viên khác, gồm `.lab-note`, vẫn cần có. Không giả định bộ lọc đã đúng chỉ vì lệnh trả 0: một mẫu sai có thể không loại được gì mà archive vẫn được tạo.

Nếu nguồn có bí mật như khóa riêng, token hoặc cấu hình chứa mật khẩu, cần xác định phạm vi cần lưu/chia sẻ trước. Tên ẩn không có nghĩa tự bị loại; đóng gói cả thư mục thường đưa chúng vào theo quy tắc của công cụ.

GNU tar có những tùy chọn đổi tên khi trích xuất như `--strip-components`, nhưng dùng sai có thể làm mất lớp thư mục cần thiết hoặc khiến nhiều tên va chạm. Ở bài cơ bản, chọn đúng cấu trúc lúc tạo và giải vào đích mới dễ kiểm chứng hơn thay đổi cấu trúc ngay khi khôi phục.

## 14. Archive đã có và tệp đích đã tồn tại

Có ba trường hợp khác nhau:

1. **Tạo tar bằng `-c` với tên archive cũ:** có thể thay archive cũ bằng nội dung mới.
2. **Chạy zip với tên ZIP cũ:** thường cập nhật/thêm thành viên theo quy tắc ZIP, không phải ảnh sạch tự động.
3. **Giải vào thư mục đã có dữ liệu:** có thể gặp tên trùng và ghi đè, hỏi hoặc bỏ qua theo công cụ/tùy chọn.

Vì vậy, thực hành dùng các tên archive riêng và các đích mới. Chạy lại nguyên bài trên cùng thư mục không tự trả lab về ban đầu; cần nhận biết trạng thái đang có thay vì thêm tùy chọn ép ghi đè.

GNU tar có `--keep-old-files` để từ chối thay tệp đã có khi trích xuất và báo vấn đề tương ứng. Info-ZIP unzip có `-n` để không ghi đè, trong khi `-o` cho phép ghi đè mà không hỏi. Đọc chính sách và kết quả thực tế trên bản cài trước khi dùng trong script.

Tránh xếp nhiều tùy chọn đối nghịch chỉ để không còn prompt. Bỏ qua một thành viên vì trùng tên có thể là chính sách được yêu cầu, nhưng không được báo “đã khôi phục đầy đủ” nếu kết quả còn dùng bản cũ ở đích.

Không xem `--strip-components`, `--overwrite`, `-o` hay `-f` của các công cụ khác nhau như một tập tùy chọn có ý nghĩa chung. Đặc biệt, `-f` của tar là chọn archive, còn `-f` của gzip/xz liên quan ép thao tác; cùng ký tự có thể làm việc rất khác.

## 15. Giải archive từ bên ngoài và giữ đúng phạm vi

Archive có thể chứa cấu trúc khác dự kiến, tệp rất lớn, symlink hoặc nhiều mục rải trực tiếp vào thư mục đích. Thực hiện quy trình có mục đích:

1. Xác định nguồn và công cụ đọc phù hợp.
2. Xem danh sách, kích thước và tên trước khi trích xuất.
3. Dùng một thư mục mới, trống, do tài khoản thường sở hữu.
4. Không tự chạy script hoặc chương trình vừa lấy ra chỉ vì giải nén thành công.
5. Kiểm tra kết quả, dung lượng và nội dung cần dùng trước khi chuyển tới nơi thật.

Đích mới giúp tránh va chạm với dữ liệu đang làm việc nhưng không phải một môi trường cô lập hoàn chỉnh. Với nguồn không tin cậy, cần môi trường cách ly phù hợp với rủi ro của tác vụ; không trông chờ một tùy chọn tar thay thế toàn bộ việc kiểm soát nguồn.

Không dùng `sudo` để giải một gói tài liệu bình thường. Không bật `--absolute-names`/`-P` của tar chỉ để bỏ cảnh báo về đường dẫn, vì nó thay cách công cụ xử lý tên đường dẫn và có thể mở rộng nơi ghi theo archive. [GNU tar về tính toàn vẹn khi trích xuất](https://www.gnu.org/software/tar/manual/html_node/Integrity.html) nêu rõ lý do cần chú ý đích trống, liên kết và tên tuyệt đối.

Dữ liệu nén nhỏ không đảm bảo cây sau giải cũng nhỏ. Phần mở rộng dung lượng, lượng file tạo ra và tài nguyên giải nén là điều cần xem khi tiếp nhận archive, đặc biệt trên phân vùng hệ thống có chỗ trống hạn chế.

## 16. Metadata và giới hạn của “backup bằng tar”

Tar được dùng nhiều trên Unix vì có thể lưu cây và nhiều thông tin về thành viên. Tuy nhiên, phải tách các yêu cầu:

- Nội dung byte của tệp.
- Tên và quan hệ thư mục.
- Symlink/hard link.
- Quyền, người sở hữu và timestamp.
- ACL, extended attributes, security context và thuộc tính riêng filesystem.

Chế độ mặc định, quyền của người chạy và khả năng của đích quyết định phần nào được lưu/khôi phục. Các tùy chọn như `--acls`, `--xattrs` cần được chọn và kiểm chứng khi công việc yêu cầu; không tự thêm vào bài lab rồi tuyên bố backup toàn hệ thống đã hoàn chỉnh.

Tar thông thường lưu symlink như liên kết thay vì đọc toàn dữ liệu đích. Tùy chọn dereference thay hành vi đó, nên có thể kéo dữ liệu ngoài cây dự kiến vào archive. Bài dùng tệp thường để người học nắm luồng cơ bản trước.

Nguồn đang thay đổi là giới hạn khác. Nếu ứng dụng sửa tệp trong lúc tar đọc, archive có thể không là một trạng thái nhất quán ở cấp ứng dụng. Thông báo `file changed as we read it` cần được xử lý theo mục đích backup, không bỏ qua chỉ vì cuối cùng vẫn có tệp `.tar.gz`.

Backup hữu ích còn cần bản sao ở vị trí phù hợp, lịch lưu giữ và khả năng phục hồi đã thử. Một archive nằm cạnh nguồn trên cùng đĩa không tự bảo vệ khỏi mọi sự cố của đĩa hoặc thao tác xóa nhầm cả thư mục.

## 17. Chọn định dạng theo yêu cầu

| Nhu cầu | Lựa chọn thường hợp lý để bắt đầu | Cần cân nhắc |
| --- | --- | --- |
| Gom cây Linux, chưa cần giảm dung lượng | `.tar` | Dung lượng và metadata cần giữ |
| Đóng gói cây với lựa chọn nén phổ biến | `.tar.gz` | Thời gian và dung lượng thực tế |
| Ưu tiên giảm dung lượng cho dữ liệu phù hợp | `.tar.xz` | CPU/RAM, tốc độ nén và giải |
| Chuyển tài liệu cho nhiều môi trường | `.zip` | Công cụ hai phía, Unicode và metadata |
| Nén riêng một tệp log/văn bản | `.gz` hoặc `.xz` | Chính sách giữ nguồn và công cụ đọc |

Không có lựa chọn thắng trong mọi trường hợp. Ảnh JPEG, video, ZIP và nhiều định dạng đã nén khác thường giảm ít khi nén lại. Archive tar chưa nén của bộ lab nhỏ có thể lớn hơn tổng byte tệp do header và căn khối; đó không phải bằng chứng đóng gói sai.

Có thể quan sát kích thước đầu ra:

```bash
ls -lh -- "$lab_archive_dir/out/package.tar" \
  "$lab_archive_dir/out/package.tar.gz" \
  "$lab_archive_dir/out/package.tar.xz" \
  "$lab_archive_dir/out/package.zip"
```

Số byte cụ thể không cố định giữa các phiên bản công cụ, thời gian tạo, metadata và môi trường. Dùng kết quả để hiểu chi phí của bộ mẫu, không biến nó thành benchmark đại diện cho toàn hệ thống.

Nếu cần tốc độ và tỉ lệ nén để ra quyết định vận hành, đo trên dữ liệu đại diện trong giới hạn tài nguyên đã biết, đồng thời kiểm tra khôi phục. Không chỉ so kích thước rồi bỏ qua công cụ của người nhận.

## 18. Đọc lỗi theo từng lớp

| Tình huống | Hướng kiểm tra |
| --- | --- |
| `not in gzip format` | Định dạng thực có đúng gzip không; có tải nhầm trang HTML hoặc đổi đuôi không? |
| `This does not look like a tar archive` | Có lớp tar thật không; đang đưa văn bản nén đơn vào tar hay không? |
| `Unexpected EOF` hoặc kiểm tra dữ liệu thất bại | Tệp có thể bị cắt/hỏng; kiểm tra nguồn chuyển và bản gốc |
| `Cannot open` | Đường dẫn, thư mục cha, quyền đọc/ghi và tên có dấu cách |
| `No space left on device` | Chỗ trống hoặc tài nguyên filesystem tại nơi ghi |
| Đích xuất hiện nhưng thiếu thành viên | Lệnh có lỗi, bị bỏ qua do trùng tên hoặc chọn sai thành viên không? |
| Archive có cả cache dù định loại | Mẫu exclude có khớp tên thành viên trong cách tạo hiện tại không? |
| Sau giải chỉ có `.tar` | Mới bỏ lớp gzip/xz, chưa trích xuất lớp tar |

Nếu công cụ nhận diện định dạng như `file` đã có, nó có thể giúp kiểm tra đầu vào thay vì đoán từ đuôi. Nhưng kết quả nhận diện không thay thế phép kiểm tra dữ liệu và nguồn gốc.

Xem mã kết thúc ngay sau lệnh nếu cần lưu bằng `lab_rc=$?`. Không chạy một lệnh in thông báo trước rồi mới đọc `$?`, vì khi đó mã có thể thuộc lệnh in.

Một lệnh thất bại vẫn có thể để lại tệp archive hoặc cây trích xuất dở dang. Không dùng sự tồn tại của đường dẫn làm điều kiện thành công duy nhất. Chọn một đích mới cho lần khôi phục tiếp theo để tránh trộn phần dở của hai lần thử.

## 19. Bài thực hành

### Đề bài

Dùng cây `package` của bài, không thay bằng thư mục home hoặc cấu hình thật:

1. Tạo ba gói chứa cùng cây: `.tar`, `.tar.gz`, `.tar.xz`. Xem danh sách và chỉ ra lớp dữ liệu của từng gói.
2. Giải `.tar.gz` vào một thư mục mới. Chứng minh tệp có dấu cách, tệp ẩn và thư mục rỗng còn được khôi phục.
3. Tạo `.zip`, kiểm tra bằng `unzip -t` rồi giải ra một đích mới khác.
4. Nén riêng README bằng gzip và xz theo cách giữ nguyên nguồn. Khôi phục ra tên mới, so byte bằng `cmp`.
5. Tạo một tar.gz loại cache nhưng giữ các mục khác. Xem danh sách để xác nhận bộ lọc có tác dụng.
6. Giải thích vì sao chỉ `gzip -d package.tar.gz` chưa tạo ra cây package.
7. Nếu `xz -t` thành công, có thể kết luận archive do người gửi đáng tin tạo ra và giữ đầy đủ ACL không?
8. Giải thích sự khác nhau giữa tạo lại tar bằng tên cũ và cập nhật ZIP bằng tên cũ.

### Hướng đối chiếu

**Câu 1:** `.tar` là lớp archive; hai định dạng còn lại có lớp nén gzip/xz bọc ngoài tar. Ba danh sách thành viên phải phản ánh cùng cây package, không chứa chính các archive trong out.

**Câu 2:** Tìm `package/docs/ghi chu.txt`, `package/.lab-note` và `package/empty-dir` trong đích. Dùng `ls -la` cho tên ẩn và so cây bằng `diff -r`; không chỉ đếm các tệp nhìn thấy bằng `ls` mặc định.

**Câu 3:** `unzip -l` là xem danh sách, `unzip -t` kiểm tra, còn `unzip ... -d ...` mới tạo dữ liệu ở đích. Đích mới giúp đối chiếu không bị tệp cũ che kết quả.

**Câu 4:** Dùng `-k` hoặc `-c` để giữ nguồn; giải bằng `-dc` sang đường dẫn khác. `cmp` hoàn thành với mã 0 là bằng chứng byte giống nhau cho hai tệp đang so.

**Câu 5:** Mẫu `--exclude='package/cache'` phù hợp với cách tạo của bài. Danh sách gói mới không có nhánh cache nhưng vẫn có README, docs, config, tệp ẩn và thư mục rỗng.

**Câu 6:** Gzip chỉ bỏ lớp nén, nên còn một tệp tar. Tar mới hiểu danh sách thành viên và cấu trúc cây bên trong.

**Câu 7:** Không. Phép kiểm tra xz nói về luồng nén; nguồn tin cậy, dữ liệu đúng ý định và metadata là các yêu cầu khác cần bằng chứng tương ứng.

**Câu 8:** Tar với `-c` tạo một archive mới tại đích và có thể thay nội dung cũ. Zip thông thường cập nhật/thêm thành viên; các thành viên cũ không còn trong nguồn có thể vẫn ở archive. Dùng tên mới khi cần một ảnh nguồn sạch và dễ kiểm chứng.

### Tiêu chí hoàn thành

Người học dự đoán được đường dẫn thành viên, biết tệp nguồn nào còn sau thao tác nén, giải vào đích mới và kiểm tra được dữ liệu đã phục hồi. Nếu có lỗi hoặc phần khôi phục dở dang, báo đúng giới hạn thay vì coi “đã tạo được một file archive” là kết thúc công việc.

Trong quản trị Ubuntu, khả năng đóng gói chỉ là một nửa kỹ năng. Nửa còn lại là chọn đúng phạm vi, hiểu nội dung của gói và chứng minh nó khôi phục được dữ liệu cần dùng.