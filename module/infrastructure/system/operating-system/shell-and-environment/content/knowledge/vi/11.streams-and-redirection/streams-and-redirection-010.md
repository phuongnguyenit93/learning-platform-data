# Tệp bị mở hoặc cắt nội dung trước khi lệnh thực thi

## 1. Mục tiêu bài học và tình huống mở đầu

Giả sử bạn có tệp `report.txt` chứa dữ liệu quan trọng. Bạn muốn đọc tệp rồi ghi lại kết quả vào chính nó:

```sh
cat report.txt > report.txt
```

Lệnh nhìn có vẻ như “đọc `report.txt` rồi ghi nội dung trở lại”. Thực tế, trên shell Unix thông dụng, **shell mở tệp ở bên phải dấu `>` và cắt nội dung về độ dài 0 trước khi `cat` bắt đầu đọc**. Vì vậy, `cat` thường nhận một tệp đã rỗng; dữ liệu ban đầu có thể mất ngay lập tức.

Đây là chủ đề trung tâm của chương **Luồng và chuyển hướng** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`: làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và script an toàn. Khi hiểu **thời điểm mở tệp** và **thứ tự xử lý redirection**, bạn có thể tránh lỗi mất dữ liệu, kể cả khi chương trình đích chưa kịp chạy.

Sau bài học, bạn có thể:

1. Phân biệt **tạo/mở tệp**, **cắt nội dung** (*truncate*), **ghi đè** và **ghi nối tiếp** (*append*).
2. Giải thích vì sao `> file` có thể làm trống tệp **trước khi** chương trình thực thi và ngay cả khi không tìm thấy chương trình.
3. Đọc đúng `0<`, `1>`, `2>`, `2>&1`, `>>`, thứ tự chuyển hướng từ trái sang phải.
4. Nhận diện nguy cơ khi vừa đọc vừa xuất kết quả vào **cùng tệp**, kể cả với pipeline.
5. Dùng tệp tạm cùng thư mục, kiểm tra mã thoát và thay thế tệp sau khi thành công.
6. Phân biệt redirection của POSIX sh/Bash với PowerShell và CMD trên Windows.

**Cảnh báo thực hành:** Không thử các câu lệnh tự ghi đè trên tệp thật có dữ liệu cần giữ. Các ví dụ có tác dụng phá hủy nội dung đều được giải thích và nên chỉ chạy trong thư mục thử nghiệm riêng.

## 2. Mô hình ba luồng chuẩn

Khi một tiến trình khởi chạy, thông thường nó có ba luồng gắn với những **file descriptor** tiêu chuẩn:

| Descriptor trên Unix | Tên | Mặc định khi chạy trong terminal | Mục đích |
|---|---|---|---|
| `0` | stdin (standard input) | Bàn phím/terminal | Nhận dữ liệu |
| `1` | stdout (standard output) | Terminal | Xuất kết quả bình thường |
| `2` | stderr (standard error) | Terminal | Xuất thông báo lỗi/chẩn đoán |

Với POSIX sh/Bash, ký hiệu chuyển hướng được shell diễn giải **khi chuẩn bị thực thi một lệnh**, thay vì tự động truyền nguyên các ký hiệu cho chương trình.

```sh
# stdout vào tệp, tạo tệp nếu chưa tồn tại, cắt tệp nếu đã tồn tại
printf '%s\n' 'Xin chào' > output.txt

# stdin lấy từ tệp, bản thân < không cắt nội dung tệp
wc -l < output.txt

# stderr riêng
ls /duong-dan-khong-ton-tai 2> errors.txt

# stdout nối vào cuối tệp
printf '%s\n' 'Dòng thêm' >> output.txt
```

Ký hiệu `>` là cách viết ngắn của `1>`. Dấu `2>` chọn riêng descriptor stderr. Việc một lệnh có ghi gì ra stdout hay stderr **không quyết định thời điểm tệp đích bị mở**: tệp được mở khi shell thiết lập chuyển hướng.

```mermaid
flowchart TD
    A["Shell nhận lệnh và phân tích cú pháp"] --> B["Mở rộng đường dẫn/biểu thức của redirection"]
    B --> C["Mở tệp đích và thiết lập descriptor"]
    C --> D{"Mở/chuyển hướng thành công?"}
    D -->|"Có"| E["Builtin chạy hoặc tiến trình ngoài được thực thi"]
    D -->|"Không"| F["Báo lỗi redirection; lệnh không chạy bình thường"]
    E --> G["Chương trình đọc stdin, ghi stdout/stderr"]
```

Sơ đồ mô tả **một lệnh đơn giản** trong POSIX sh/Bash. Các phép mở rộng của shell, command substitution, subshell và pipeline có thêm quy tắc riêng. Điểm cốt lõi không đổi: **không được giả định chương trình đã đọc hết đầu vào rồi shell mới mở tệp đầu ra**.

## 3. `>` mở tệp với ý nghĩa cắt nội dung

Với tệp thông thường và không bị chặn bởi `noclobber`, chuyển hướng:

```sh
tool > result.txt
```

thường tương đương, về mặt ý định hệ thống, với việc mở tệp để ghi theo kiểu có `O_CREAT` và `O_TRUNC`, rồi nối stdout của lệnh vào tệp vừa mở.

- Nếu `result.txt` **chưa có**, shell thường tạo tệp. Quyền truy cập của tệp mới chịu tác động của quyền mặc định và `umask`.
- Nếu `result.txt` **đã có** và là tệp thường, độ dài tệp thường bị đặt về **0 ngay khi mở thành công**, trước khi công cụ ghi byte đầu tiên.
- Nếu không có quyền, đường dẫn không hợp lệ hoặc đích là thư mục, bước mở có thể thất bại và chương trình đích **không được chạy thành công**.
- Nếu đường dẫn là **symbolic link**, thao tác thông thường đi theo link và có thể cắt **tệp đích**. Không nhầm “tên đường dẫn trông mới” với “đích chắc chắn an toàn”.
- Thiết bị đặc biệt, named pipe và các loại file khác có hành vi mở riêng; không áp máy móc khái niệm “cắt về 0 byte” cho mọi loại đối tượng.

Vì vậy, `>` không phải “đợi chương trình có dữ liệu để thay nội dung”. Nó là **một thao tác hệ thống có tác dụng ngay** trong quá trình thiết lập môi trường thực thi.

### 3.1. Ví dụ thực nghiệm trong tệp giả lập

Chỉ chạy trong thư mục thử nghiệm mới:

```sh
mkdir -p ./demo-redirection
cd ./demo-redirection
printf '%s\n' 'NOI DUNG BAN DAU' > report.txt

# NGUY HIỂM với dữ liệu thật: minh họa cắt chính tệp đầu vào
cat report.txt > report.txt

# Kỳ vọng: 0 byte nếu lệnh cat không tạo ra dữ liệu mới
wc -c < report.txt
```

Khi shell xử lý `> report.txt`, tệp bị cắt trước khi `cat` mở đường dẫn đó để đọc. Kết quả thường là `0`, chứ không phải dòng `NOI DUNG BAN DAU`. Không có cơ chế “chống ghi vào chính mình” mặc định trong ký hiệu `>`.

### 3.2. Ngay cả lệnh không tồn tại cũng có thể cắt tệp

```sh
printf '%s\n' 'QUAN TRONG' > demo.txt

# Tên lệnh cố ý không tồn tại; KHÔNG chạy trên tệp thật!
lenh_khong_ton_tai_12345 > demo.txt

wc -c < demo.txt
```

Trong các shell thông dụng, `demo.txt` đã được mở/cắt ở giai đoạn redirection, rồi shell mới báo không tìm được chương trình. **Exit code khác 0 không hoàn tác thao tác cắt tệp**. Đây là lý do một script thất bại vẫn có thể đã làm mất dữ liệu.

Chẳng hạn, một lệnh `: > log.txt` cố ý làm rỗng tệp bằng builtin `:` (lệnh không làm gì). Một câu lệnh chỉ chứa redirection như `> log.txt` cũng có thể dùng để tạo/cắt tệp mà không có ứng dụng ngoài. Điều đó minh họa rõ redirection là **công việc của shell**.

## 4. `>>` khác `>` như thế nào?

```sh
printf 'A\n' > events.log
printf 'B\n' >> events.log
cat events.log
```

Kết quả:

```text
A
B
```

| Toán tử | Ý định | Nếu tệp tồn tại | Nếu tệp chưa tồn tại |
|---|---|---|---|
| `> file` | Mở stdout để ghi mới | **Cắt nội dung cũ** khi mở thành công | Tạo tệp |
| `>> file` | Mở stdout để ghi nối | Không cắt; mỗi lần ghi hướng vào cuối tệp | Tạo tệp |
| `2> file` | Chuyển stderr sang tệp | **Cắt nội dung cũ** khi mở thành công | Tạo tệp |
| `2>> file` | Ghi nối stderr | Không cắt | Tạo tệp |
| `< file` | Mở tệp cho stdin | Đọc; không tự cắt tệp | Thường báo lỗi không tìm thấy |

Đừng coi `>>` là cơ chế ghi log hoàn toàn an toàn trong mọi hoàn cảnh. Nhiều tiến trình cùng append có thể tạo **thứ tự dòng không xác định**, và một dòng logic có thể được thực hiện qua nhiều thao tác ghi. Kích thước, quyền truy cập, dung lượng đĩa và lỗi chương trình vẫn cần được xử lý.

## 5. Redirection được áp dụng từ trái sang phải

Một lệnh có thể chứa nhiều redirection, mỗi redirection có thể **mở/cắt một tệp mới** trước khi chương trình chạy.

```sh
printf 'du lieu\n' > first.txt > second.txt
```

Giải thích theo thứ tự:

1. Shell mở `first.txt` cho stdout và cắt nội dung cũ.
2. Shell tiếp tục mở `second.txt` cho stdout và cắt nội dung cũ.
3. Chương trình `printf` được thực thi với stdout trỏ vào **second.txt**.
4. `first.txt` thường **rỗng**, còn `second.txt` chứa `du lieu`.

Thứ tự còn quan trọng khi gộp stdout và stderr. Thử hai lệnh độc lập:

```sh
# Cả stdout và stderr trỏ tới combined.log
sh -c 'printf "STDOUT\n"; printf "STDERR\n" >&2' > combined.log 2>&1

# Stderr giữ đích stdout BAN ĐẦU; stdout mới chuyển tới stdout.log
sh -c 'printf "STDOUT\n"; printf "STDERR\n" >&2' 2>&1 > stdout.log
```

`2>&1` **sao chép điểm đến hiện tại của descriptor 1 cho descriptor 2**, chứ không tạo một liên kết sống sẽ tự đi theo stdout nếu stdout đổi sau đó.

| Thứ tự | stdout khi chương trình chạy | stderr khi chương trình chạy |
|---|---|---|
| `> combined.log 2>&1` | `combined.log` | `combined.log` |
| `2>&1 > stdout.log` | `stdout.log` | Điểm đến stdout **trước** khi mở `stdout.log` |

Nếu stdout ban đầu là terminal, stderr ở ví dụ hai thường hiện trên terminal; nếu stdout ban đầu là một pipe hoặc tệp khác thì stderr đi theo đích đó, **không mặc định luôn là terminal**.

Trong Bash, `&> both.log` là cú pháp gộp stdout/stderr đặc thù (về cơ bản tương tự `> both.log 2>&1`). Không coi `&>` là cú pháp POSIX sh. Hãy dùng `> both.log 2>&1` khi cần script POSIX dễ mang sang máy khác.

## 6. Tại sao không nên vừa đọc vừa ghi vào cùng tệp?

Một số lệnh rất dễ dẫn đến cắt mất dữ liệu:

```sh
# CẢNH BÁO: các lệnh sau có thể làm mất nội dung input
grep 'ERROR' app.log > app.log
sort records.txt > records.txt
sed 's/old/new/g' config.txt > config.txt
head -n 50 data.txt > data.txt
```

Đặc điểm chung là **đường dẫn nguồn cũng chính là đích của `>`**. Shell cắt đích khi chuẩn bị lời gọi, nên chương trình ngoài đọc lại một file đã bị rỗng (hoặc bị thay đổi) và kết quả có thể không như dự tính. Một tên đường dẫn khác trỏ tới **cùng inode** (hard link) hoặc cùng tệp thông qua đường dẫn tương đối/tuyệt đối cũng có thể vướng lỗi.

**Không chữa bằng cách đổi thứ tự hai tên tệp trong một câu lệnh** nếu vẫn để shell redirect stdout vào chính tệp đầu vào. Cần thay đổi cách xuất kết quả, thường là xuất ra một tệp khác rồi thay thế khi đã kiểm tra thành công.

### Có ngoại lệ khi chương trình thiết kế để xử lý đầu vào và đầu ra cùng đường dẫn

Một số tiện ích có **tùy chọn riêng** để tránh tình huống cắt tệp quá sớm. Ví dụ, GNU `sort` hỗ trợ:

```sh
# GNU sort được thiết kế để xử lý trường hợp dùng cùng tệp với -o
sort -o records.txt records.txt
```

Đây **không phải** mẹo thay thế tổng quát cho mọi tiện ích. Chỉ tin cậy khi tài liệu công cụ nói rõ hỗ trợ đọc và ghi vào cùng đường dẫn. Tương tự, nhiều phiên bản `sed -i` hoặc công cụ định dạng tệp sử dụng cơ chế thay thế nội bộ, nhưng hành vi đối với symlink, quyền tệp, metadata, encoding hoặc lỗi giữa chừng có thể khác nền tảng.

## 7. Pipeline: có thể xảy ra cạnh tranh khi đọc và cắt tệp

Bạn có thể nghĩ rằng thêm pipe sẽ giúp lệnh bên trái đọc xong trước:

```sh
# KHÔNG an toàn, nhất là với cùng input/output
cat data.txt | grep 'ERROR' > data.txt
```

Trong pipeline, shell thường khởi tạo các phần tử **gần như đồng thời**, không bảo đảm `cat` đã đọc hết tệp trước khi shell thiết lập chuyển hướng stdout của `grep`. Tệp có thể bị cắt trước khi `cat` đọc, hoặc trong lúc đang đọc, tùy lịch chạy và buffering.

Không nên dựa vào việc “thỉnh thoảng chạy thấy đúng” để kết luận pipeline an toàn. Cùng nguy cơ xuất hiện ở:

```sh
# KHÔNG an toàn: tee có thể mở/cắt cùng nguồn
cat data.txt | tee data.txt
```

`tee` thường mở tệp đích để ghi mới (trừ khi dùng append), và cũng không bảo đảm `cat` đã hoàn tất đọc dữ liệu nguồn. Ghi vào một tệp khác sẽ rõ ràng và an toàn hơn:

```sh
cat data.txt | grep 'ERROR' > filtered.txt
```

Lúc này `filtered.txt` là **tệp khác**. Tuy nhiên, nếu dữ liệu quan trọng và muốn thay thế `data.txt`, đừng đổi ngay sang ghi trực tiếp; sử dụng cơ chế tệp tạm và kiểm tra mã thoát ở phần tiếp theo.

## 8. Mẫu an toàn: ghi tệp tạm, xác minh rồi thay thế

Mẫu làm việc đáng tin cậy với một tệp dữ liệu cần cập nhật là:

1. Giữ nguyên tệp gốc khi bắt đầu.
2. Tạo **tệp tạm riêng**, tốt nhất ở **cùng thư mục** với tệp đích.
3. Ghi toàn bộ kết quả vào tệp tạm.
4. Kiểm tra chương trình tạo kết quả có thành công hay không, và khi cần, kiểm tra thêm nội dung/định dạng đầu ra.
5. **Chỉ sau khi kiểm tra đạt**, thay thế tệp đích bằng tệp tạm.
6. Dọn tệp tạm nếu gặp lỗi.

Mẫu dành cho **Bash trên GNU/Linux** (có `mktemp`, `sed`, `mv`):

```bash
#!/usr/bin/env bash
set -euo pipefail

target='./config.txt'
directory=$(dirname -- "$target")

# Tệp tạm được tạo trong cùng thư mục với tệp đích.
tmp=$(mktemp "$directory/.rewrite.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT

# Ghi kết quả sang tệp khác: KHÔNG cắt tệp gốc.
sed 's/old_value/new_value/g' "$target" > "$tmp"

# Đây là nơi có thể kiểm tra định dạng và dữ liệu của "$tmp".
# Ví dụ minh họa: tệp kết quả phải không rỗng.
test -s "$tmp"

# Chỉ thay tệp đích sau khi các bước trên đều thành công.
mv -f -- "$tmp" "$target"
trap - EXIT
```

Ví dụ này giả định `config.txt` đã tồn tại và kết quả **phải có dữ liệu**, nên dùng `test -s`. Nếu trường hợp kinh doanh cho phép tệp rỗng, **không dùng** kiểm tra đó; thay bằng tiêu chí thích hợp như kiểm tra cú pháp JSON/YAML, số bản ghi, checksum hoặc quy tắc nội dung.

**Tại sao có thể an toàn hơn?** Trong giai đoạn `sed ... > "$tmp"`, shell chỉ cắt **tệp tạm**, không cắt `config.txt`. Nếu `sed` không chạy được hoặc bị lỗi, `set -e` khiến script dừng trong ngữ cảnh này và `trap` dọn tệp tạm. Sau khi thành công, `mv` đổi tên/thay tệp.

Lưu ý giới hạn của mẫu:

- Khi **source/destination nằm trên cùng hệ thống tệp**, thao tác đổi tên thay thế thường có tính **nguyên tử ở lớp tên tệp** trên các hệ thống tệp hỗ trợ; không đồng nghĩa với đảm bảo dữ liệu đã được đồng bộ bền vững xuống đĩa sau mất điện.
- Tệp mới có thể có **quyền, chủ sở hữu, ACL, metadata, hard link và symlink** khác với tệp gốc. `mktemp` thường tạo tệp có quyền hạn chế. Nếu cần giữ metadata, hãy thiết kế thêm bước phù hợp trước khi thay thế.
- Nếu có **nhiều tiến trình cùng sửa một tệp**, thao tác thay thế một lần không giải quyết tranh chấp logic (*lost update*). Có thể cần locking, version check hoặc cơ chế transaction của ứng dụng.
- Nếu `target` là **symbolic link**, `mv` có thể thay thế chính liên kết thay vì thay nội dung tệp mà liên kết đang trỏ tới. Xác định rõ cách muốn xử lý symlink.
- Các tiện ích, tùy chọn và chi tiết `rename` khác nhau giữa GNU/Linux, BSD/macOS, Windows và một số hệ thống tệp mạng. Không coi mẫu Bash này là lệnh đa nền tảng nguyên xi.

Khi cần giữ lại bản gốc trước khi thay thế, tạo **bản sao lưu riêng** theo chính sách dự án. Chỉ dựa vào `mv` mà không có backup chưa phải chiến lược khôi phục dữ liệu đầy đủ.

## 9. `noclobber` giảm ghi đè vô ý nhưng không thay thế kiểm tra

POSIX sh và Bash hỗ trợ chế độ `noclobber` để hạn chế ghi đè bằng toán tử `>`:

```sh
# Chạy trong môi trường thử nghiệm
printf '%s\n' 'du lieu goc' > protected.txt

set -C
# Dòng dưới đây thường bị từ chối nếu protected.txt đã là tệp thường:
printf '%s\n' 'du lieu moi' > protected.txt

# Trở lại chế độ mặc định
set +C
```

Trong Bash, `set -o noclobber` tương đương bật chế độ này; `set +o noclobber` là tắt. Với shell POSIX, `>|` có thể được sử dụng để **cố ý vượt qua noclobber**:

```sh
set -C
# CẢNH BÁO: >| cho phép ghi đè dù noclobber đang bật.
printf '%s\n' 'THAY THE' >| protected.txt
set +C
```

Những lưu ý quan trọng:

- `noclobber` chủ yếu bảo vệ trường hợp **`>` lên tệp thường đã có**; không phải cơ chế “read-only” của hệ thống tệp.
- `>>` vẫn có thể append, và chương trình có thể **tự mở/ghi** đường dẫn mà không đi qua redirection của shell.
- `>|` được thiết kế để ghi đè có chủ ý, nên có thể vượt bảo vệ.
- Không dùng `noclobber` làm biện pháp duy nhất chống ghi sai, cập nhật đồng thời hoặc dữ liệu đầu vào do người dùng chọn.

Khi chạy script trong môi trường khác, **không giả định noclobber đang bật**. Nếu muốn một đầu ra mới không ghi đè, hãy tạo tệp theo chế độ “create new, fail if exists” được hỗ trợ bởi API hoặc công cụ thích hợp, thay vì chỉ kiểm tra `[ ! -e file ]` rồi chuyển hướng — phép kiểm tra và phép mở có thể xảy ra **race condition**.

## 10. Lỗi redirection xảy ra trước hoặc độc lập với lỗi của chương trình

Ví dụ:

```sh
cat < missing-input.txt > created-output.txt
```

Các redirection được shell xử lý theo **thứ tự xuất hiện từ trái sang phải**. Ở lệnh này, `< missing-input.txt` đứng trước `> created-output.txt`. Nếu mở input thất bại, shell có thể dừng xử lý trước khi tạo output.

Đảo thứ tự:

```sh
cat > created-output.txt < missing-input.txt
```

Lần này, shell có thể **tạo/cắt `created-output.txt` trước** rồi mới phát hiện thiếu `missing-input.txt`. Dù `cat` không chạy thành công, đầu ra vẫn có thể đã bị thay đổi.

Thứ tự redirection vì vậy ảnh hưởng **không chỉ vị trí dữ liệu đi đâu**, mà cả **tác dụng phụ đã xảy ra tới thời điểm lỗi**.

### Mã thoát không phải cơ chế rollback

```sh
if cat < missing.txt > report.txt; then
    printf '%s\n' 'Thành công'
else
    printf '%s\n' 'Thất bại hoặc không đọc được input' >&2
fi
```

Đoạn trên xử lý tình huống lỗi, nhưng nếu tệp `report.txt` đã bị cắt trong quá trình redirection thì nhánh `else` không tự khôi phục dữ liệu. Với script cập nhật tệp quan trọng, **phòng tránh tác dụng phụ trước khi thành công** tốt hơn cố “khôi phục sau khi lỗi”.

Trong Bash:

```bash
set -euo pipefail
```

có thể giúp script dừng khi một số lệnh hoặc pipeline thất bại, nhưng **`set -e` có ngoại lệ theo ngữ cảnh điều kiện/logic shell**, và **không thể hoàn tác tác dụng cắt tệp đã xảy ra trước đó**. Đừng dùng `set -e` thay cho tệp tạm, kiểm tra kết quả và quy trình thay thế phù hợp.

## 11. PowerShell: `>` cũng có thể ghi đè tệp trước khi xử lý xong

PowerShell có cơ chế **luồng** của riêng nó (Success, Error, Warning, Verbose, Debug, Information) bên cạnh stdin/stdout/stderr của chương trình native. Dấu `>` trong PowerShell chuyển **luồng thành công** sang tệp, với cơ chế gần `Out-File` cho các đối tượng PowerShell.

```powershell
# PowerShell: ghi mới rồi ghi nối vào tệp
'Dòng đầu' > output.txt
'Dòng sau' >> output.txt

# Dùng cmdlet rõ ý định khi cần tùy chỉnh
'Nội dung mới' | Out-File -FilePath output.txt
'Dòng bổ sung' | Out-File -FilePath output.txt -Append
```

Khi sử dụng `>` hoặc `Out-File` không có `-Append`, tệp đích có thể được **tạo mới hoặc ghi đè** khi cơ chế đầu ra được thiết lập, không phải chỉ sau khi tất cả dữ liệu đầu vào đã được đọc và xác minh.

**Lệnh không an toàn nếu nguồn và đích là cùng tệp:**

```powershell
# KHÔNG chạy trên dữ liệu thật!
Get-Content -LiteralPath '.\data.txt' > '.\data.txt'

# Cũng KHÔNG nên dùng để cập nhật chính tệp nguồn:
Get-Content -LiteralPath '.\data.txt' |
    Where-Object { $_ -match 'ERROR' } |
    Set-Content -LiteralPath '.\data.txt'
```

Không giả định toàn bộ `Get-Content` đã đọc xong trước khi tệp đích được mở để ghi: pipeline thực hiện các bước theo cơ chế xử lý luồng, và việc truy cập cùng một tệp có thể gây rỗng dữ liệu, đọc không đầy đủ hoặc lỗi chia sẻ tệp tùy phiên bản/hệ thống. Để **lọc rồi thay** dữ liệu, ghi sang tệp tạm khác trước.

### Mẫu PowerShell với tệp tạm

Ví dụ sau chỉ dùng trong thư mục thử nghiệm, và chỉ thay nội dung khi lệnh đọc/biến đổi thành công:

```powershell
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:TEMP 'redirect-demo'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$target = Join-Path $dir 'data.txt'

@('ERROR: sample', 'OK: sample') |
    Set-Content -LiteralPath $target -Encoding utf8

$temp = Join-Path $dir ('.rewrite.' + [guid]::NewGuid().ToString('N'))
try {
    Get-Content -LiteralPath $target |
        ForEach-Object { $_ -replace 'ERROR', 'INFO' } |
        Set-Content -LiteralPath $temp -Encoding utf8 -ErrorAction Stop

    if (-not (Test-Path -LiteralPath $temp -PathType Leaf)) {
        throw 'Không tạo được tệp kết quả'
    }

    # Trên Windows, thay thế một tệp đang tồn tại bằng tệp khác.
    # Hai tệp cần ở vị trí/hệ thống tệp tương thích.
    [System.IO.File]::Replace($temp, $target, $null)
}
finally {
    if (Test-Path -LiteralPath $temp) {
        Remove-Item -LiteralPath $temp -Force
    }
}
```

Ví dụ dùng `File.Replace` của .NET trên Windows với **hai tệp đã tồn tại**. API có các điều kiện về hệ thống tệp/quyền và có thể báo lỗi khi thay thế; nên xác minh hỗ trợ của môi trường, metadata cần giữ và quy tắc ghi cùng lúc. Nếu môi trường không hỗ trợ `File.Replace`, chọn cơ chế thay tệp thích hợp và **không tuyên bố `Move-Item -Force` là phép thay thế nguyên tử trên mọi Windows/filesystem**.

**Lưu ý mã hóa:** Windows PowerShell 5.1 và PowerShell 7 có mặc định encoding khác nhau cho một số cmdlet và redirection. Đặc biệt, PowerShell 7.4 có thay đổi để bảo toàn luồng byte stdout khi redirect một số chương trình native. Khi xuất tệp văn bản, hãy chủ động chọn encoding phù hợp; với dữ liệu nhị phân, tránh các phép chuyển qua pipeline đối tượng có thể chuyển đổi byte.

### PowerShell: tránh ghi đè bằng `-NoClobber`

`Out-File` có tham số `-NoClobber` để từ chối ghi vào tệp đã tồn tại:

```powershell
'Tạo báo cáo một lần' | Out-File -FilePath '.\new-report.txt' -NoClobber
```

Khi đích đã có, `Out-File` có thể báo lỗi thay vì ghi đè. Tuy nhiên, điều này **không biến mọi lệnh PowerShell thành ghi không ghi đè**; `Set-Content`, `Add-Content` và các chương trình ngoài có cơ chế riêng.

## 12. CMD trên Windows: `>` cũng là thao tác của interpreter

Trong Command Prompt, `>` chuyển stdout vào tệp, `>>` ghi nối, `2>` chuyển stderr và `<` đọc stdin. Lệnh sau có cùng nguy cơ như POSIX sh:

```bat
rem CHỈ MINH HỌA — KHÔNG chạy trên tệp cần giữ
type report.txt > report.txt
```

`cmd.exe` có thể mở/cắt `report.txt` trước khi `type` đọc nội dung. `type` là lệnh nội bộ của CMD, nhưng nguyên tắc không phụ thuộc chuyện chương trình có phải tệp `.exe` hay không.

Với tập lệnh batch cần chuyển hướng cả stdout và stderr:

```bat
someprogram.exe > output.log 2>&1
```

Tương tự POSIX, thứ tự chuyển hướng trong CMD cần được xem xét cẩn thận. Tuy nhiên, CMD có **quy tắc quoting, mở rộng biến `%NAME%`, delayed expansion** và phân tích các ký tự đặc biệt khác với Bash.

Một ví dụ batch đơn giản để ghi sang tệp khác:

```bat
@echo off
rem Chạy trong thư mục thử nghiệm, source phải tồn tại.
sort < data.txt > sorted.tmp
if errorlevel 1 exit /b 1
move /y sorted.tmp data.txt >nul
if errorlevel 1 exit /b 1
```

Khi sort thất bại, script dừng trước bước `move`; tệp nguồn không bị cắt bởi redirect. Tuy vậy, `move /y` **không bảo đảm tính nguyên tử và giữ metadata** trên mọi hệ thống; tên `sorted.tmp` cố định cũng có nguy cơ xung đột giữa các lần chạy đồng thời. Với quy trình quan trọng, dùng tên tạm duy nhất, kiểm tra/backup và một cơ chế thay thế tệp phù hợp. Cần tránh chạy nhiều phiên batch cùng sửa một đường dẫn.

## 13. Ba tình huống nâng cao dễ hiểu nhầm

### 13.1. `exec > file` làm thay đổi stdout của shell đang chạy

Trong POSIX sh/Bash, `exec` dùng với redirection nhưng **không có tên chương trình** có thể thay đổi file descriptor của **chính shell hiện tại**:

```sh
# Ví dụ trong một script riêng, không nên thử vô tình ở shell tương tác
exec > run.log 2>&1
printf '%s\n' 'Bắt đầu công việc'
printf '%s\n' 'Lỗi thử nghiệm' >&2
```

Tệp `run.log` bị tạo/cắt **ngay ở dòng `exec > run.log`**. Các lệnh sau đó đều dùng đầu ra đã chuyển hướng; không cần lặp lại `> run.log` cho từng lệnh.

Nếu muốn **nối log** giữa các lần chạy:

```sh
exec >> run.log 2>&1
```

Điều này tránh cắt nội dung cũ do `>`, nhưng chưa giải quyết vấn đề đồng thời khi nhiều script append cùng tệp. Nếu muốn khôi phục stdout/stderr cũ trong shell hiện tại, cần lưu descriptor trước khi đổi, ví dụ trên Bash `exec 3>&1` rồi `exec 1>&3 3>&-` khi kết thúc; hãy thử trong subshell/script riêng để không làm mất đầu ra của terminal.

### 13.2. `sudo command > file` không nâng quyền cho redirection

Trong POSIX sh/Bash, với:

```sh
# Minh họa: có thể thất bại do không đủ quyền ghi đích
sudo some_tool > /root/protected-output.txt
```

thì shell **hiện tại** xử lý `> /root/protected-output.txt`. Việc `some_tool` dự kiến chạy với quyền cao hơn **không khiến redirection do shell cha mở có quyền đó**. Vì vậy, dòng trên có thể báo `Permission denied` và `some_tool` không chạy.

Để thực thi trong môi trường có quyền thích hợp, bạn phải chọn một cơ chế khiến việc ghi đích được thực hiện với quyền hợp lệ. Ví dụ thường thấy là:

```sh
# Chỉ là ví dụ kỹ thuật; sudo tee sẽ ghi đè trực tiếp vào tệp đích!
printf '%s\n' 'Nội dung được kiểm soát' |
    sudo tee /root/protected-output.txt > /dev/null
```

Ở đây `tee` chạy với quyền cao hơn và tự mở đích. **Không dùng trực tiếp lên cấu hình quan trọng** nếu cần cập nhật an toàn; áp dụng tệp tạm, kiểm tra và thay thế bằng cơ chế quản trị phù hợp. Đừng ghép dữ liệu không tin cậy thành chuỗi `sudo sh -c '...'` có thể bị phân tích lại như mã lệnh.

### 13.3. “Trước khi lệnh chạy” không có nghĩa “trước mọi phép tính”

Shell có thể thực hiện **mở rộng biến, thay thế lệnh và tính tên tệp đích** trong quá trình chuẩn bị một lệnh. Ví dụ:

```sh
printf '%s\n' "$(date)" > today.txt
```

Lệnh `date` bên trong `$(...)` được thực thi trong quá trình mở rộng biểu thức. Sau các bước cần thiết, shell thiết lập redirection cho lệnh `printf` chính.

Vì thế phát biểu chính xác là: **redirection đầu ra được thiết lập trước khi phần thực thi chính của lệnh đơn giản bắt đầu**, chứ không bảo đảm shell tuyệt đối chưa chạy bất kỳ phép mở rộng hoặc lệnh con nào. Thời điểm và phạm vi mở rộng cần được xét riêng khi viết script phức tạp.

### 13.4. Luôn quote tên tệp đích khi nó đến từ biến

```sh
output='./bao cao thang 12.txt'
printf '%s\n' 'Nội dung' > "$output"
```

Quoting tránh việc shell diễn giải dấu cách hoặc mẫu wildcard trong đường dẫn theo cách không mong muốn (một số shell có thể báo `ambiguous redirect` nếu kết quả mở rộng ra nhiều từ). Nhưng **quoting không ngăn cắt tệp**: nó chỉ giúp redirection trỏ đúng đến một đường dẫn. Hãy xác minh đường dẫn đích trước khi ghi và dùng thiết kế tệp tạm nếu nội dung cũ quan trọng.

## 14. Bảng quyết định: dùng cơ chế nào?

| Mục tiêu | Cách thường dùng | Cảnh báo |
|---|---|---|
| Tạo báo cáo mới, chấp nhận thay nội dung cũ | `tool > report.txt` | Có thể cắt tệp ngay cả khi tool không chạy được |
| Chỉ thêm log mới vào cuối tệp | `tool >> run.log` | Không cắt, nhưng có thể chen nội dung khi nhiều tiến trình ghi |
| Chỉ chuyển stderr sang tệp | `tool 2> errors.txt` | Chính tệp `errors.txt` cũng bị cắt nếu đã có |
| Gộp stdout và stderr vào cùng tệp | `tool > all.log 2>&1` | Thứ tự trái sang phải quyết định đường đi |
| Tránh ghi đè khi tệp đã có | `set -C` / `Out-File -NoClobber` | Phạm vi bảo vệ khác nhau giữa shell/công cụ |
| Sửa nội dung của **chính tệp nguồn** | Ghi tệp tạm, kiểm tra rồi thay thế | Cần xét metadata, symlink, lock, backup |
| Lọc nhiều tệp rồi lưu kết quả | Dùng đích **khác** nguồn hoặc vùng làm việc tạm | Không dùng pipeline ghi thẳng vào input |
| Công cụ có `-o` hoặc `--output` riêng | Đọc tài liệu về cách tool quản lý output | Không mặc định hỗ trợ input=output |
| Quy trình cần tính bền vững sau mất điện | Cơ chế transaction/fsync/backup theo hệ thống | Rename nguyên tử không đồng nghĩa dữ liệu đã được sync |
| Đầu ra là dữ liệu nhị phân trên PowerShell | Dùng API/phiên PowerShell bảo toàn byte phù hợp | Tránh vô tình đổi encoding qua pipeline văn bản |

## 15. Thực hành có lời giải

### Bài A — Dự đoán trạng thái hai tệp

Giả sử `first.txt` và `second.txt` đều đã có nội dung. Trong POSIX sh:

```sh
printf 'KET QUA\n' > first.txt > second.txt
```

**Câu hỏi:** Sau lệnh, tệp nào có kết quả?

**Đáp án:** Shell mở/cắt `first.txt` trước, rồi mở/cắt `second.txt`. Stdout cuối cùng trỏ tới `second.txt`, nên tệp này chứa `KET QUA`; `first.txt` đã bị cắt và thường rỗng.

### Bài B — Lệnh thất bại thì tệp có an toàn không?

Trong thư mục thử nghiệm:

```sh
printf 'KHONG DUOC MAT\n' > protected-demo.txt
lenh_khong_ton_tai_12345 > protected-demo.txt
```

**Câu hỏi:** Lệnh thứ hai không tồn tại, liệu `protected-demo.txt` có chắc còn nguyên dữ liệu?

**Đáp án:** Không. Shell có thể cắt tệp ngay ở bước mở redirection trước khi phát hiện thiếu chương trình. Câu lệnh thất bại hoặc exit code khác 0 **không rollback**.

### Bài C — Phân biệt hai thứ tự stderr

```sh
sh -c 'printf "O\n"; printf "E\n" >&2' > both.txt 2>&1
sh -c 'printf "O\n"; printf "E\n" >&2' 2>&1 > just-output.txt
```

**Câu hỏi:** `both.txt` và `just-output.txt` có cùng nội dung không?

**Đáp án:** Không. `both.txt` nhận cả `O` và `E`. `just-output.txt` chỉ nhận stdout `O`; stderr `E` đi tới **đích stdout ban đầu** (thường là terminal). Đừng giả định thứ tự biểu thức redirection không quan trọng.

### Bài D — Chọn cách biến đổi tệp không làm hỏng nguồn

Bạn cần đổi mọi chữ `WARN` thành `WARNING` trong `alerts.txt` nhưng muốn giữ bản gốc đến khi quá trình xử lý hoàn tất. Cách nào phù hợp?

1. `sed 's/WARN/WARNING/g' alerts.txt > alerts.txt`.
2. `cat alerts.txt | sed 's/WARN/WARNING/g' > alerts.txt`.
3. `sed 's/WARN/WARNING/g' alerts.txt > tmp-file`; kiểm tra kết quả rồi thay thế bằng thao tác thích hợp.

**Đáp án:** **Cách 3**. Cách 1 cắt nguồn trước khi `sed` đọc; cách 2 có cạnh tranh giữa tiến trình đọc và redirection đầu ra. Khi triển khai thật, tạo tệp tạm **cùng thư mục** với tên duy nhất, dọn khi lỗi và xét backup/metadata.

### Bài E — Hiểu giới hạn của `noclobber`

```sh
(
    set -C
    printf 'OK\n' > example.txt
    printf 'NOI THEM\n' >> example.txt
)
```

Giả sử `example.txt` đã tồn tại và là tệp thường. **Đáp án:** Chuyển hướng `> example.txt` thường báo lỗi vì noclobber; chuyển hướng `>> example.txt` vẫn có thể ghi nối. `noclobber` không khóa tệp khỏi tất cả loại ghi.

## 16. Checklist và ghi nhớ

Khi thấy một lệnh có `>`, `2>` hoặc `&>`, hãy tự hỏi:

1. **Tên tệp đích** đã tồn tại chưa? Có trùng tên hoặc trỏ tới cùng dữ liệu với tệp đầu vào không?
2. Tệp được mở **lúc nào**, và các redirection có được thực hiện theo thứ tự nào?
3. Nếu chương trình lỗi, chưa tồn tại, hoặc không sinh đầu ra, **tệp đích có bị cắt trước đó không**?
4. Có đang dùng pipeline, `tee` hoặc tiến trình chạy song song khiến thứ tự đọc/ghi không xác định không?
5. Có cần **nối tiếp** thay vì ghi mới, hoặc cần **tránh ghi đè** bằng cơ chế phù hợp không?
6. Nếu cập nhật chính dữ liệu nguồn, đã có **tệp tạm, kiểm tra kết quả, thay thế thích hợp và backup** chưa?
7. Đang chạy **Bash/POSIX sh, PowerShell hay CMD**? Các luồng, quoting, encoding, mã thoát và tác dụng phụ có tương đương không?

**Kết luận:** Chuyển hướng là thao tác **thiết lập luồng trước khi lệnh chính chạy**, không phải giai đoạn “ghi kết quả cuối cùng sau khi chương trình thành công”. Với `>`, việc tệp bị tạo hoặc cắt nội dung có thể xảy ra **ngay cả khi chương trình chưa chạy hoặc thất bại**. Khi cần biến đổi tệp đang có dữ liệu, cách làm đáng tin cậy là **ghi sang một tệp khác, xác minh rồi mới thay thế**, thay vì trỏ stdout vào chính tệp nguồn.

### Tài liệu kỹ thuật tham khảo

- [GNU Bash Manual — Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).
- [GNU Bash Manual — The Set Builtin (`noclobber`)](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Redirection](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Redirection (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — Out-File (`-Append`, `-NoClobber`)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/out-file).
- [Microsoft Learn — File.Replace Method (.NET)](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.replace).
