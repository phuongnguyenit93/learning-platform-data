# So sánh tệp, thư mục và áp dụng bản vá bằng diff và patch

`diff` mô tả sự khác nhau giữa hai đầu vào. `patch` dùng một bản mô tả thay đổi phù hợp để cập nhật một bản gốc. Khi quản trị Ubuntu, hai công cụ giúp bạn xem chính xác phần cấu hình đã sửa, trao đổi một thay đổi nhỏ hoặc tái hiện thay đổi trên một bản sao có cùng nền tảng.

Một bản vá có hướng: từ phiên bản trước sang phiên bản sau. Nó cũng có các đường dẫn và ngữ cảnh cần khớp với dữ liệu nhận. Hiểu những thành phần này quan trọng hơn việc ghi nhớ một câu `patch -p1` rồi dùng ở mọi nơi.

Bài học dùng các tệp văn bản giả trong một thư mục tạm, không áp dụng bản vá lên `/etc`, không sửa phần mềm đã cài và không yêu cầu quyền root. Phần thực hành giữ một cây trước thay đổi, một cây mong muốn và một cây làm việc riêng để có thể đối chiếu kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- So sánh hai tệp bằng `diff`, đọc mã thoát và phân biệt khác biệt với lỗi.
- Đọc các thành phần của unified diff: hai đường dẫn, tiêu đề hunk và ký hiệu từng dòng.
- So sánh cây thư mục theo cách phù hợp với dữ liệu văn bản.
- Tạo bản vá ngoài các cây đang so sánh.
- Chọn thư mục làm việc và số thành phần cần bỏ khỏi đường dẫn bằng `-d`, `-p`.
- Chạy thử, áp dụng rồi kiểm chứng bản vá.
- Nhận biết bản vá đảo chiều, đã áp dụng, lệch ngữ cảnh hoặc chỉ áp dụng một phần.

## 1. So sánh, tạo bản vá và áp dụng là ba hành động riêng

```text
Phiên bản trước ──┐
                 ├── diff ──> Bản mô tả thay đổi
Phiên bản sau ────┘

Bản sao của phiên bản trước ──┐
                             ├── patch ──> Bản đã cập nhật
Bản mô tả thay đổi ──────────┘
```

`diff` không mặc định sửa hai đầu vào. Nó in mô tả ra stdout hoặc báo rằng chúng giống nhau, khác nhau hay không thể so sánh đầy đủ. Chuyển stdout vào một tệp là cách lưu bản mô tả.

`patch` thực hiện thay đổi trên các tệp được xác định. Nó không tự tìm “bản mới nhất” của một phần mềm để xác nhận bạn đang áp dụng đúng phiên bản. Cũng không tự kiểm tra rằng cấu hình sau thay đổi hợp lệ với ứng dụng đang dùng.

Một tệp `.patch` trong bài là dữ liệu mô tả chênh lệch, không phải shell script. Đưa nó cho `patch`; không chạy bằng `bash` hoặc `sh` để thử “cài bản vá”.

### Kiểm tra công cụ

```bash
command -v diff
command -v patch
diff --version
patch --version
```

Các ví dụ dùng tùy chọn GNU diff và GNU patch thường gặp trên Ubuntu. Nếu công cụ chưa có hoặc là một triển khai khác, kiểm tra trợ giúp và môi trường trước; không cần thay hệ thống để quan sát các bản mẫu trong bài.

## 2. So sánh hai tệp và đọc mã thoát

Dạng cơ bản:

```text
diff -- tep-truoc tep-sau
```

Thứ tự đầu vào có ý nghĩa. Mô tả sẽ được đọc theo hướng biến đầu vào thứ nhất thành đầu vào thứ hai.

Một số tùy chọn:

| Tùy chọn | Mục đích |
|---|---|
| `-q`, `--brief` | Chỉ báo khác biệt thay vì liệt kê đầy đủ các thay đổi |
| `-s` | Báo cả trường hợp các đầu vào giống nhau |
| `-u` | Tạo unified diff có các dòng ngữ cảnh |
| `-r` | So sánh thư mục con theo cách đệ quy |
| `-N` | Coi một tệp vắng ở một phía là đầu vào rỗng khi so sánh |

`-q` là brief, không có nghĩa luôn im lặng. Nó vẫn có thể in thông báo khác biệt và các chẩn đoán lỗi.

### Mã 1 của diff thường biểu thị khác biệt

| Mã của GNU diff | Ý nghĩa |
|---|---|
| `0` | Không tìm thấy khác biệt theo các quy tắc so sánh đã chọn |
| `1` | Có khác biệt |
| `2` | Có lỗi khi thực hiện so sánh |

Lưu mã ngay sau lệnh cần kiểm tra:

```text
diff -u -- tep-truoc tep-sau
ma_diff=$?
printf 'Ma diff: %d\n' "$ma_diff"
```

Các tên trong khối trên là tên minh họa. Phần thực hành dùng tệp được tạo thật. Quy ước trạng thái được nêu trong [hướng dẫn diff trên Ubuntu](https://manpages.ubuntu.com/manpages/bionic/man1/diff.1.html).

Đừng dùng `diff ... && patch ...` với giả định lệnh sau chạy khi tìm thấy thay đổi: `&&` chỉ tiếp tục khi mã là `0`, còn diff có thay đổi thường trả `1`. Trong script có `set -e`, cũng cần xử lý có chủ đích mã `1` thay vì mặc định coi nó là lỗi thao tác.

Nếu cần phân biệt giống, khác và lỗi, xem cả mã lẫn thông báo. Một kết quả không có các dòng chênh lệch nhưng có `Permission denied` trên stderr không phải bằng chứng hai tệp giống nhau.

## 3. Đọc unified diff theo từng phần

Giả sử tệp trước có bốn dòng:

```ini
# Demo configuration
[server]
port = 8080
log_level = info
```

Tệp sau mong muốn có:

```ini
# Demo configuration
[server]
port = 9090
log_level = debug
```

Một unified diff minh họa có dạng:

```diff
--- before/demo.conf
+++ after/demo.conf
@@ -1,4 +1,4 @@
 # Demo configuration
 [server]
-port = 8080
-log_level = info
+port = 9090
+log_level = debug
```

Trong đầu ra do `diff -u` tạo, hai dòng đầu còn có thể có mốc thời gian sau tên; ví dụ trên lược phần thời gian để tập trung vào cấu trúc.

### 3.1. Hai đường dẫn và hướng thay đổi

- `--- before/demo.conf` mô tả phía trước thay đổi.
- `+++ after/demo.conf` mô tả phía sau thay đổi.
- Những dấu này ở đầu header không phải yêu cầu xóa toàn bộ tệp cũ và tạo toàn bộ tệp mới; nội dung hunk mới chỉ rõ các thay đổi dòng.

Nếu đổi thứ tự đầu vào khi tạo diff, vai trò cũ/mới và các dòng thêm/bỏ sẽ đảo. Tên `.patch` không tự lưu một hướng nghiệp vụ ngoài thông tin được mô tả bên trong.

### 3.2. Hunk và số dòng

Hunk là một vùng thay đổi cùng các dòng ngữ cảnh. Tiêu đề:

```text
@@ -1,4 +1,4 @@
```

có nghĩa vùng phía cũ bắt đầu ở dòng 1, gồm 4 dòng; phía mới cũng bắt đầu ở dòng 1, gồm 4 dòng. Hai số `4` là số dòng của vùng tương ứng, không phải số dòng được sửa.

Trong ví dụ, phía cũ có 2 dòng ngữ cảnh và 2 dòng bỏ; phía mới có 2 dòng ngữ cảnh và 2 dòng thêm. Vì vậy, mỗi phía đều có 4 dòng.

Một dòng có ký hiệu đầu:

| Tiền tố | Ý nghĩa |
|---|---|
| Một dấu cách | Dòng ngữ cảnh có ở cả hai phía |
| `-` | Dòng có ở phía cũ, được bỏ khỏi vùng kết quả |
| `+` | Dòng được thêm vào phía mới |
| `\ No newline at end of file` | Thông tin rằng đoạn cuối tương ứng không được kết thúc bằng newline, không phải dòng nội dung cần chèn |

Không xóa các khoảng trắng đầu dòng ngữ cảnh hoặc tự sửa số dòng hunk để làm một bản vá “dễ đọc hơn”. Các ký tự ấy thuộc định dạng bản vá. Unified format và phạm vi hunk được trình bày trong [GNU Diffutils, phần Unified Format](https://www.gnu.org/software/diffutils/manual/diffutils.pdf#page=20).

## 4. So sánh hai cây thư mục

Để biết các tệp nào khác nhau trong hai cây:

```text
diff -rq -- before after
```

Để có nội dung chênh lệch của các tệp văn bản theo cách đệ quy:

```text
diff -ru -- before after
```

`-r` đi vào các thư mục con tương ứng; `-u` chọn định dạng unified cho các chênh lệch văn bản. Nếu một tên chỉ có ở một phía, chế độ thông thường có thể chỉ báo `Only in ...`.

### 4.1. Thêm hoặc xóa một tệp trong bản vá

Khi muốn mô tả cả thêm/xóa tệp văn bản, thường gặp:

```text
diff -ruN -- before after
```

`-N` coi phía vắng tệp như một đầu vào rỗng, từ đó biểu diễn thay đổi nội dung theo cách công cụ patch có thể sử dụng. Nhưng nó không biến mọi thay đổi cấu trúc thành một bản sao lưu đầy đủ; đặc biệt, tệp rỗng, thư mục rỗng và metadata cần được xét riêng theo nhu cầu.

Phần thực hành chính chỉ sửa nội dung hai tệp đã tồn tại ở cả hai cây. Cách này giúp quan sát đường dẫn và ngữ cảnh mà chưa đưa thêm quyết định về tạo/xóa tệp vào cùng lượt.

### 4.2. Nội dung không đồng nghĩa mọi thuộc tính hệ thống tệp

Một plain text diff không phải định dạng bảo toàn đầy đủ chủ sở hữu, ACL, extended attributes, quan hệ hard link hoặc các bit quyền thực thi. Hai cây không có khác biệt nội dung theo diff chưa chắc tương đương ở mọi thuộc tính cần cho triển khai.

Symlink cũng có cách xử lý riêng. Khi muốn so sánh chính liên kết thay vì đi theo đích, xem tùy chọn như `--no-dereference` của GNU diff và kiểm tra loại đối tượng trước. Bài dùng tệp thường, không yêu cầu áp dụng bản vá lên liên kết hoặc tệp thiết bị.

Với dữ liệu nhị phân, `diff` có thể chỉ báo hai tệp khác nhau. Không mặc định thông báo đó đủ để `patch` tái tạo dữ liệu nhị phân mới. Tùy chọn ép xem như văn bản không biến plain diff thành một cơ chế cập nhật an toàn cho mọi định dạng nhị phân. Những lựa chọn thư mục và so sánh được liệt kê trong [diff(1)](https://www.mywebuniversity.com/man2pdf/diff.pdf#page=2).

### 4.3. Không bỏ qua khoảng trắng khi cần tái hiện chính xác

`-w`, `-b` hoặc các tùy chọn bỏ qua khác biệt có thể hữu ích cho một câu hỏi quan sát cụ thể. Nhưng nếu dùng khi tạo bản vá, bạn có thể bỏ mất những thay đổi cần chuyển giao. Khoảng trắng còn có thể mang ý nghĩa cú pháp, chẳng hạn thụt lề YAML.

Khi mục tiêu là tái hiện nội dung của phiên bản sau, tạo diff không bỏ qua thay đổi rồi đọc kỹ kết quả. Nếu hai phía khác toàn bộ do CRLF/LF hoặc encoding, xác định quy tắc dữ liệu trước khi quyết định chuyển đổi; đừng che khác biệt chỉ để bản vá có ít dòng.

## 5. Chọn đúng tệp nhận bằng thư mục làm việc và -p

Một bản vá thường chứa các tên có tiền tố như:

```text
before/demo.conf
before/docs/info.txt
```

Cây nhận của bạn có thể là:

```text
work/
├── demo.conf
└── docs/
    └── info.txt
```

Bạn muốn cập nhật `work/demo.conf`, không phải tạo một cây `work/before`.

### 5.1. Ý nghĩa của -p0, -p1, -p2

`patch -pN` bỏ tiền tố chứa N thành phần phân cách đường dẫn theo quy tắc của patch. Với các đường dẫn tương đối đơn giản trong bài:

| Header trong bản vá | `-p0` | `-p1` | `-p2` |
|---|---|---|---|
| `before/demo.conf` | `before/demo.conf` | `demo.conf` | Không còn đường dẫn phù hợp theo ý định này |
| `before/docs/info.txt` | `before/docs/info.txt` | `docs/info.txt` | `info.txt` |

`-p1` không có nghĩa “bỏ thư mục hiện tại” hoặc “áp dụng cho một tệp”. Nó là quy tắc xử lý tên bên trong bản vá. Lựa chọn đúng phụ thuộc chính header đó và gốc cây nhận.

### 5.2. Dùng -d để nêu rõ gốc cây nhận

Ví dụ khái niệm:

```text
patch -p1 -d /duong-dan/work < /duong-dan/change.patch
```

`-d` chuyển thư mục làm việc của patch trước khi xử lý. Sau khi bỏ `before/` hoặc `after/`, các tên `demo.conf` và `docs/info.txt` được tìm từ gốc `work`.

Dùng đường dẫn tuyệt đối cho tệp patch ở ngoài các cây dữ liệu giúp tránh mơ hồ sau thay đổi thư mục. Chuyển hướng `<` thuộc shell và cung cấp nội dung bản vá qua stdin; cũng có thể dùng tùy chọn `-i` của patch, với sự lưu ý về cách đường dẫn tương đối được diễn giải.

Cách chọn thư mục và bỏ tiền tố được mô tả trong [patch(1), tùy chọn -d và -p](https://man7.org/linux/man-pages/man1/patch.1.html).

Nếu công cụ hỏi `File to patch:`, đừng gõ một tên theo suy đoán để bỏ qua vấn đề. Kiểm tra header, `-p`, thư mục nhận và phiên bản dữ liệu. Việc chọn được một tệp tồn tại không bảo đảm đó là tệp đúng với bản vá.

## 6. Chạy thử trước khi áp dụng

Mẫu dùng trong bài:

```text
patch --dry-run --batch --forward --fuzz=0 -p1 -d CAY_NHAN < BAN_VA
```

| Tùy chọn | Vai trò |
|---|---|
| `--dry-run` | Thử quy trình mà chưa ghi thay đổi vào các tệp |
| `--batch` | Không chờ trả lời tương tác, dùng hành vi của chế độ batch |
| `--forward` | Không tự xem việc áp dụng ngược là cách xử lý một bản vá có vẻ đã áp dụng hoặc đảo chiều |
| `--fuzz=0` | Không bỏ qua các dòng ngữ cảnh theo cơ chế fuzz khi tìm chỗ ghép |
| `-p1` | Bỏ một cấp tiền tố trong đường dẫn của bản vá này |
| `-d` | Xác định gốc cây nhận |

`--batch` không tự làm bản vá đúng hoặc an toàn. Nó có các giả định riêng, trong đó thông thường có thể xem bản vá là đảo chiều nếu trông như vậy; vì thế bài đặt rõ `--forward` cho lượt áp dụng xuôi. Không dùng `--force` như cách sửa mọi lỗi khớp.

`--fuzz=0` làm phép thử chặt hơn về ngữ cảnh nhưng vẫn có thể chấp nhận vị trí lệch dòng nếu tìm được một vùng khớp. Nó không yêu cầu toàn bộ tệp phải giống byte với phiên bản gốc. Nếu cần bảo đảm nền tảng là một phiên bản cụ thể, hãy kiểm tra nền tảng đó bằng cách riêng, chẳng hạn so với bản gốc đã biết.

Dry-run chỉ mô tả khả năng áp dụng vào trạng thái vừa quan sát; nó không khóa dữ liệu hoặc bảo đảm không có thay đổi xen giữa. Lượt chạy thật cần giữ nguyên lựa chọn đường dẫn, tùy chọn và phiên bản đầu vào đã kiểm tra.

## 7. Mã thoát và chẩn đoán của patch

| Mã của GNU patch | Ý nghĩa chung |
|---|---|
| `0` | Các hunk được áp dụng thành công trong lượt tương ứng |
| `1` | Có hunk không áp dụng được hoặc có vấn đề ghép tương ứng |
| `2` | Có lỗi nghiêm trọng hơn khiến quy trình không thực hiện bình thường |

Đây là quy ước khác `diff`: `diff` có mã `1` khi tìm được khác biệt, nhưng `patch` có mã `1` là tình huống không thể xem là hoàn tất toàn bộ. Tham khảo [GNU Diffutils, phần messages and questions from patch](https://fossies.org/linux/diffutils/doc/diffutils.texi).

Một số thông báo cần hiểu:

- **offset:** tìm được chỗ khớp ở vị trí khác số dòng được nêu trong bản vá.
- **fuzz:** đã bỏ qua một phần dòng ngữ cảnh để tìm chỗ ghép theo mức được cho phép.
- **FAILED / reject:** không áp dụng được một hunk; công cụ thường lưu phần bị từ chối vào tệp như `.rej` trong lượt thật.
- **reversed or previously applied:** trạng thái dữ liệu có vẻ phù hợp hướng ngược hoặc thay đổi đã có, cần kiểm tra nguồn gốc trước khi làm tiếp.

Offset không tự đồng nghĩa ghép sai, vì một số dòng có thể đã được chèn trước vùng đổi. Nhưng nó cho biết đầu vào không còn đúng vị trí như bản gốc; cần đọc lại vùng thay đổi. Fuzz càng không phải xác nhận nội dung vẫn đúng nghiệp vụ.

### Không có rollback toàn cây tự động

Một lượt patch nhiều tệp hoặc nhiều hunk có thể thành công một phần rồi thất bại phần khác. Các phần đã ghi không tự được khôi phục chỉ vì mã cuối khác `0`.

Khi có lỗi, giữ lại chẩn đoán và xem những tên đã được xử lý, những hunk bị reject cùng trạng thái cây hiện tại. Không chạy tiếp một bản vá sau lên một cây chưa biết đang ở phiên bản nào. Có thể quay về bản trước đã xác định trên bản sao thực hành hoặc xử lý thủ công các vùng liên quan sau khi hiểu khác biệt.

Tệp `.orig` có thể là bản trước của một tệp trong cơ chế backup, còn `.rej` chứa các phần chưa ghép được. Đừng gọi `.rej` là dữ liệu đã vá thành công, cũng không mặc định mọi lượt chạy đều tạo đủ các bản backup. Nếu cần backup của patch, chọn rõ `-b` và quy tắc đặt tên; ở bài thực hành, cây `before` riêng đã giữ nền tảng để đối chiếu.

## 8. Thực hành: tạo và áp dụng bản vá cho hai tệp

### 8.1. Dữ kiện và phạm vi

Ta tạo ba cây:

- `before`: nền tảng trước thay đổi, giữ nguyên.
- `after`: nội dung mong muốn, giữ nguyên sau chuẩn bị.
- `work`: bản sao của `before` để nhận bản vá.

Hai tệp trong mỗi cây:

```text
.
├── demo.conf
└── docs/
    └── info.txt
```

Thay đổi mong muốn là hai khóa trong `demo.conf` và một dòng phiên bản trong `docs/info.txt`. Không thêm hoặc xóa tệp, không sửa quyền và không nạp cấu hình vào dịch vụ thật.

### 8.2. Chuẩn bị

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/before" "$thu_muc_lab/after" "$thu_muc_lab/work"
    mkdir -- "$thu_muc_lab/before/docs"
    cat > "$thu_muc_lab/before/demo.conf" <<'EOF'
# Demo configuration
[server]
port = 8080
log_level = info
EOF
    printf 'version=1\n' > "$thu_muc_lab/before/docs/info.txt"
    cp -a -- "$thu_muc_lab/before/." "$thu_muc_lab/after/"
    cp -a -- "$thu_muc_lab/before/." "$thu_muc_lab/work/"
    cat > "$thu_muc_lab/after/demo.conf" <<'EOF'
# Demo configuration
[server]
port = 9090
log_level = debug
EOF
    printf 'version=2\n' > "$thu_muc_lab/after/docs/info.txt"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các bước chuẩn bị thành công. Giữ biến trong cùng phiên shell. Bản vá sẽ được lưu ở ngoài ba cây để nó không trở thành một phần dữ liệu đang so sánh.

### 8.3. Đề bài A: so sánh tệp và cây

```bash
diff -u -- "$thu_muc_lab/before/demo.conf" "$thu_muc_lab/after/demo.conf"
ma_diff=$?
printf 'Ma so sanh tep: %d\n' "$ma_diff"

diff -rq -- "$thu_muc_lab/before" "$thu_muc_lab/after"
ma_diff=$?
printf 'Ma so sanh cay: %d\n' "$ma_diff"
```

Dự đoán số tệp có nội dung khác, phần nào được thêm/bỏ trong `demo.conf` và mã thoát dự kiến. Không coi mã `1` của các so sánh này là lý do sửa dữ liệu trở lại giống nhau: khác biệt chính là đầu vào cần mô tả.

### 8.4. Đề bài B: tạo bản vá với tiền tố gọn

```bash
(
    cd -- "$thu_muc_lab" || exit
    diff -ru -- before after > change.patch
    ma_diff=$?
    printf 'Ma tao diff: %d\n' "$ma_diff"
)
```

Khối chạy trong subshell để không thay thư mục shell bên ngoài. Xác nhận mã là `1` vì có thay đổi. Nếu có lỗi so sánh, dừng trước các bước áp dụng; một tệp patch có vài dòng không bảo đảm nó mô tả đầy đủ dữ liệu khi diff đã gặp lỗi.

Đọc bản vá:

```bash
cat -- "$thu_muc_lab/change.patch"
```

Header phải chỉ tới các tên tương ứng dưới `before/` và `after/`, gồm `demo.conf` và `docs/info.txt`. Xác định tại sao `-p1` đưa chúng về đúng các tên dưới `work`.

### 8.5. Đề bài C: chạy thử

```bash
patch --dry-run --batch --forward --fuzz=0 -p1 -d "$thu_muc_lab/work" < "$thu_muc_lab/change.patch"
ma_patch=$?
printf 'Ma chay thu: %d\n' "$ma_patch"
```

Chỉ tiếp tục nếu mã là `0` và các tên được kiểm tra đúng như dự kiến. Đối chiếu rằng dry-run chưa sửa dữ liệu:

```bash
diff -rq -- "$thu_muc_lab/before" "$thu_muc_lab/work"
ma_diff=$?
printf 'Ma doi chieu sau dry-run: %d\n' "$ma_diff"
```

Với đúng dữ kiện, không có khác biệt nội dung và mã so sánh là `0`.

### 8.6. Đề bài D: áp dụng thật và kiểm chứng

Bỏ riêng `--dry-run`, giữ các lựa chọn còn lại:

```bash
patch --batch --forward --fuzz=0 -p1 -d "$thu_muc_lab/work" < "$thu_muc_lab/change.patch"
ma_patch=$?
printf 'Ma ap dung: %d\n' "$ma_patch"
```

Chỉ xem lượt áp dụng hoàn tất khi mã đúng và các thông báo không thể hiện vấn đề chưa xử lý. Sau đó:

```bash
cat -- "$thu_muc_lab/work/demo.conf"
cat -- "$thu_muc_lab/work/docs/info.txt"
diff -rq -- "$thu_muc_lab/after" "$thu_muc_lab/work"
ma_diff=$?
printf 'Ma so voi ban mong muon: %d\n' "$ma_diff"
```

Hai khóa phải là `9090`, `debug`; tệp thông tin phải là `version=2`. So sánh cây cuối cần có mã `0`. Việc chỉ thấy dòng `patching file ...` chưa thay thế được đối chiếu nội dung này.

### 8.7. Đề bài E: thử nhận biết bản vá đã áp dụng

Chỉ thử, không ghi lần thứ hai:

```bash
patch --dry-run --batch --forward --fuzz=0 -p1 -d "$thu_muc_lab/work" < "$thu_muc_lab/change.patch"
ma_patch=$?
printf 'Ma thu lai cung ban va: %d\n' "$ma_patch"
```

Với tệp đã đúng phiên bản sau, các thay đổi cũ không thể áp dụng xuôi lần nữa theo điều kiện của ví dụ. Mã thường là `1`, kèm thông báo bản vá có vẻ đảo chiều hoặc đã áp dụng. Nhờ `--forward`, bài không yêu cầu tự đảo để đưa dữ liệu trở lại phiên bản cũ.

Nếu cùng bản vá chạy được lần thứ hai trên một dữ liệu khác, không nên suy ra đó là an toàn: một số kiểu thêm nội dung hoặc ngữ cảnh có thể khớp lần nữa. Việc tự nhận diện “đã áp dụng” không phải đảm bảo tổng quát cho mọi bản vá.

## 9. Phần tự đối chiếu

| Giai đoạn | Kết quả cần có với đúng dữ kiện |
|---|---|
| A | Hai tệp khác nội dung; diff trả `1` |
| B | Bản vá mô tả hai tệp, với đường dẫn có một cấp tiền tố `before/` hoặc `after/` |
| C | Patch dry-run trả `0`, cây `work` vẫn giống `before` về nội dung |
| D | Patch thật trả `0`, cây `work` giống `after` về nội dung |
| E | Dry-run xuôi lần nữa không áp dụng được thay đổi như lần đầu; không sửa cây `work` |

Có ba dòng nội dung được thay: hai dòng khóa và một dòng phiên bản. Trong unified diff tương ứng, mỗi thay dòng thường xuất hiện bằng một dòng bỏ và một dòng thêm. Không cộng cả hai phía rồi gọi đó là sáu giá trị cấu hình mới.

Timestamps, đường dẫn tạm ngẫu nhiên và lời chẩn đoán có thể khác giữa các máy. Với các tệp ngắn này, số hunk thông thường là một hunk cho mỗi tệp; điều cần xác nhận quan trọng hơn là đúng tên tệp, đúng vùng sửa và đúng nội dung kết quả.

### Dọn đúng dữ liệu đã tạo

Sau khi hoàn tất và khi biến vẫn trỏ đúng thư mục lab:

```bash
rm -- "$thu_muc_lab/before/demo.conf" "$thu_muc_lab/before/docs/info.txt"
rm -- "$thu_muc_lab/after/demo.conf" "$thu_muc_lab/after/docs/info.txt"
rm -- "$thu_muc_lab/work/demo.conf" "$thu_muc_lab/work/docs/info.txt"
rm -- "$thu_muc_lab/change.patch"
rmdir -- "$thu_muc_lab/before/docs" "$thu_muc_lab/after/docs" "$thu_muc_lab/work/docs"
rmdir -- "$thu_muc_lab/before" "$thu_muc_lab/after" "$thu_muc_lab/work"
rmdir -- "$thu_muc_lab"
```

Nếu một lượt thật đã gặp mismatch, có thể còn `.orig` hoặc `.rej`. Kiểm tra nội dung và trạng thái trước khi dọn các tên ấy. `rmdir` từ chối bỏ thư mục còn dữ liệu, nên không cần thay quy trình bằng lệnh xóa đệ quy để bỏ qua sự khác biệt.

## 10. Đảo bản vá và khôi phục có điều kiện

`patch -R` yêu cầu đọc thay đổi theo hướng ngược. Nó có thể hữu ích khi cần gỡ một bản vá, nhưng không phải một nút Undo mọi thao tác của hệ thống.

Dạng kiểm tra khái niệm:

```text
patch --dry-run --batch --fuzz=0 -R -p1 -d CAY_DA_VA < BAN_VA
```

Chỉ dùng khi đã xác định cây hiện tại phù hợp với phía sau của đúng bản vá. Nếu có chỉnh sửa mới xen giữa, áp dụng ngược có thể thất bại hoặc ảnh hưởng phần công việc cần giữ. Kiểm tra chênh lệch hiện tại và bản nền trước khi chọn cách khôi phục.

Với các dữ liệu quan trọng, giữ một bản nền hoặc cơ chế quản lý phiên bản là cách kiểm soát trạng thái rõ hơn việc trông chờ tự phát hiện hướng của patch. Backup theo từng tệp cũng cần được kiểm tra: nó có thể là bản trước một lần chạy cụ thể, không nhất thiết là trạng thái toàn cây trước mọi thay đổi.

Cách đảo và các khác biệt giữa `--batch`, `--force`, `--forward` được mô tả trong [patch(1), các tùy chọn về hướng và tương tác](https://www.man7.org/linux/man-pages/man1/patch.1.html).

## 11. Đưa một bản vá vào công việc quản trị thật

Trước khi áp dụng một bản vá nhận từ nơi khác, đọc các đường dẫn và nội dung thay đổi. Nó có thể sửa nhiều tệp, tạo hoặc xóa đối tượng, hoặc thay đổi hành vi của chương trình sau khi được nạp. Chạy thử không phải sandbox và không tự chứng minh nguồn bản vá đáng tin cậy.

Bắt đầu ở bản sao của đúng phiên bản đầu vào bằng quyền cần thiết cho phạm vi đó. Xác định gốc nhận và `-p` từ header, thay vì thử các số cho tới khi công cụ không hỏi nữa. Nếu bản vá chứa đường dẫn hoặc đối tượng ngoài phạm vi dự kiến, làm rõ trước khi áp dụng lên dữ liệu quản trị.

Sau khi áp dụng thành công về mặt văn bản, vẫn cần kiểm tra theo loại dữ liệu: parser cấu hình, kiểm tra cú pháp, build hoặc kiểm tra hành vi thích hợp. Một patch có mã `0` chỉ xác nhận các hunk đã được ghép theo cơ chế công cụ; nó không khởi động lại dịch vụ, không xác nhận giá trị cấu hình đúng và không tự bảo toàn mọi metadata của triển khai.

Nếu hệ thống dùng kho Git, cũng cần phân biệt plain unified diff với một bản vá có metadata riêng của Git, như thay đổi mode, rename hoặc dữ liệu nhị phân. Chọn công cụ nhận bản vá theo định dạng và quy trình của kho thay vì mặc định mọi tệp có hậu tố `.patch` đều dùng cùng câu lệnh.

Một quy trình có thể kiểm chứng gồm nền tảng đầu vào rõ, bản vá đọc được, lần chạy thử đúng đường dẫn, áp dụng có kiểm tra mã và đối chiếu đầu ra. Khi mỗi phần đều được xác định, `diff` và `patch` giúp chuyển giao thay đổi văn bản trên Ubuntu mà vẫn giải thích được đã sửa gì và sửa ở đâu.
