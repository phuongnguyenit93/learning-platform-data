# Ghi nhật ký, gỡ lỗi bằng bash -x và kiểm tra bằng ShellCheck

Khi một script quản trị Ubuntu đưa ra kết quả sai, cần biết nó nhận dữ liệu gì, đi qua nhánh nào và thao tác nào thất bại. Chỉ thêm `echo` vào vài chỗ có thể giúp quan sát lúc đầu, nhưng cũng dễ trộn thông báo vào dữ liệu mà chương trình khác đang đọc.

Ba cách quan sát trong bài có vai trò khác nhau. Nhật ký do script chủ động ghi giải thích các sự kiện có ý nghĩa. `bash -x` cho thấy những lệnh được thực hiện sau các phép khai triển tương ứng. ShellCheck đọc mã mà không chạy để phát hiện các mẫu dễ gây lỗi. Dùng chúng cùng việc kiểm tra kết quả giúp bạn phân biệt lỗi cú pháp, lỗi xử lý đối số và lỗi khi thực thi.

Bài dùng Bash trên Ubuntu và dữ liệu tự tạo trong thư mục tạm. Script chỉ đọc một tệp văn bản rồi đếm newline. Không cần quyền root, không sửa cấu hình và không gọi một hệ thống thật để tái hiện lỗi. Các khối Bash dành cho terminal Linux, không nhập trực tiếp vào PowerShell.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách dữ liệu stdout khỏi chẩn đoán và nhật ký stderr.
- Ghi sự kiện có thời gian, mức độ, đối tượng và kết quả cần thiết.
- Chạy `bash -n`, ShellCheck và `bash -x` với cách diễn giải đúng từng công cụ.
- Dùng PS4 để thêm số dòng vào dấu vết thực thi.
- Tách xtrace khỏi stderr bằng BASH_XTRACEFD trong một phạm vi kiểm soát.
- Đọc một cảnh báo ShellCheck theo vị trí, mã quy tắc và nguyên nhân.
- Kiểm tra lại hành vi sau sửa, gồm đường dẫn có khoảng trắng và đầu vào không tồn tại.

## 1. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ hoặc cơ chế phù hợp |
|---|---|
| Script có cú pháp Bash hợp lệ không? | `bash -n` |
| Trong mã có mẫu dễ gây lỗi shell không? | ShellCheck |
| Lần chạy này thực hiện những lệnh nào? | `bash -x` hoặc `set -x` có phạm vi |
| Tác vụ bắt đầu, hoàn tất hay thất bại ở bước nào? | Nhật ký được thiết kế trong script |
| Kết quả có đúng yêu cầu nghiệp vụ không? | Đối chiếu đầu vào, đầu ra và mã thoát với tiêu chí đã xác định |

Không công cụ nào tự trả lời mọi câu hỏi. Một script qua `bash -n` vẫn có thể dùng sai đường dẫn. Một script không còn cảnh báo ShellCheck vẫn có thể cộng sai số liệu. Một dấu vết cho thấy lệnh đã chạy chưa khẳng định lệnh ấy thành công hoặc kết quả là đúng.

### Kiểm tra môi trường

```bash
bash --version
command -v shellcheck
shellcheck --version
```

Bash thường có trong môi trường Ubuntu, còn ShellCheck có thể chưa được cài trong một ảnh tối giản. Nếu không tìm được ShellCheck, cần chuẩn bị công cụ qua quy trình cài gói của môi trường rồi mới thực hiện phần phân tích tĩnh. Không coi việc công cụ chưa có là một kết quả “không có cảnh báo”.

Lưu phiên bản công cụ khi cần so sánh kết quả giữa các máy: tập cảnh báo hoặc cách trình bày có thể thay đổi. Phần thực hành dùng các tùy chọn cơ bản và không yêu cầu một số phiên bản cố định.

## 2. Thiết kế nhật ký trước khi thêm thông báo

Một dòng nhật ký hữu ích trả lời một câu hỏi cụ thể: bước nào đã bắt đầu, đầu vào nào được chọn, số lượng xử lý là bao nhiêu, thao tác nào lỗi và mã của nó là gì.

Có thể dùng các mức quy ước:

| Mức | Mục đích trong một script nhỏ |
|---|---|
| INFO | Sự kiện bình thường cần quan sát, như bắt đầu và hoàn tất |
| WARN | Tình huống cần lưu ý nhưng chương trình vẫn tiếp tục theo chính sách |
| ERROR | Tác vụ hoặc bước bắt buộc không hoàn tất |
| DEBUG | Chi tiết chỉ cần bật trong quá trình điều tra |

Chỉ in chữ ERROR không tự làm script trả mã khác 0. Ngược lại, một mã lỗi mà không có ngữ cảnh khiến người vận hành khó tìm nguyên nhân. Nhật ký và trạng thái phải nhất quán theo giao diện của chương trình.

Một dòng minh họa:

```text
2026-12-15T09:00:00+0700 level=INFO pid=4120 event=completed lines=3
```

Dòng này là dữ liệu giả để giải thích định dạng. Mốc thời gian có múi giờ giúp đối chiếu giữa các máy; PID giúp phân biệt một số lần chạy đồng thời trong cùng môi trường. Nếu cần theo dõi qua nhiều máy hoặc nhiều bước, cần thêm định danh tác vụ phù hợp; PID không phải mã định danh toàn cục và có thể được tái sử dụng.

### Chỉ ghi những dữ liệu cần cho việc điều tra

Một tên tệp cũng có thể chứa thông tin riêng hoặc ký tự xuống hàng. Khi ghi đường dẫn, có thể dùng biểu diễn escape để tránh một giá trị làm vỡ cấu trúc một dòng. Trong bài, Bash `printf '%q'` tạo biểu diễn thích hợp để quan sát giá trị như một từ shell; đây không phải JSON hay một định dạng nhật ký chuẩn cho mọi chương trình đọc.

Không ghi mật khẩu, token hoặc toàn bộ biến môi trường chỉ để “có đủ thông tin”. Chọn các trường cần thiết và giữ nhật ký ở vị trí có quyền đọc phù hợp. Nếu đầu vào chứa bí mật, thiết kế thông báo không đưa phần ấy vào log ngay từ đầu.

Nhật ký là quan sát do chương trình chủ động tạo. Nó không mặc định chống sửa và không thay thế một cơ chế kiểm toán riêng nếu hệ thống có yêu cầu đó.

## 3. Giữ stdout là dữ liệu, stderr là chẩn đoán

Nếu giao diện script nói stdout chỉ chứa một số đếm, đừng thêm các dòng tiến độ vào cùng luồng. Một người có thể đọc hiểu hai dòng ấy, nhưng chương trình nhận stdout có thể không còn phân tích được con số.

Một hàm ghi nhật ký đơn giản dùng trong script Bash:

```bash
log_message() {
    local log_level=$1
    local log_event=$2
    local log_timestamp

    printf -v log_timestamp '%(%Y-%m-%dT%H:%M:%S%z)T' -1
    printf '%s level=%s pid=%d %s\n' \
        "$log_timestamp" "$log_level" "$$" "$log_event" >&2
}
```

Hàm nội bộ này có hợp đồng nhận đúng hai đối số: mức và một chuỗi sự kiện đã được chuẩn bị. `printf -v` gán thời gian vào biến; định dạng thời gian là khả năng của builtin printf trong Bash. Các định dạng và trạng thái printf được mô tả trong [bash(1), phần printf](https://man7.org/linux/man-pages/man1/bash.1.html).

`>&2` đưa dòng ra stderr. Hàm không tự mở tệp log, không tự cấp quyền và không xoay vòng tệp; bên gọi chọn nơi nhận các luồng.

### 3.1. Ghi kết quả và nhật ký vào hai tệp

Với một script và đầu vào đã xác định:

```text
bash script.sh dau-vao.txt > result.txt 2> events.log
```

- stdout đi vào `result.txt`.
- stderr đi vào `events.log`.
- `>` và `2>` tạo hoặc ghi đè các tệp tương ứng.

Muốn nối thêm dùng `>>` hoặc `2>>`. Tuy nhiên, nối mọi lần chạy vào cùng tệp lâu dài cần chính sách dung lượng, quyền và khả năng phân biệt các lần chạy. Thông báo từ nhiều tiến trình cũng có thể xen kẽ; một tệp nối thêm không tự tạo một giao thức ghi bản ghi hoàn hảo.

Nếu muốn gộp hai luồng để đọc thủ công:

```text
bash script.sh dau-vao.txt > combined.log 2>&1
```

Thứ tự quan trọng: stderr được cho trỏ tới nơi stdout đang trỏ sau bước đầu. Dạng `2>&1 > combined.log` không cùng ý nghĩa vì redirection được xử lý từ trái sang phải. Các lỗi phổ biến về thứ tự luồng được giải thích trong [ShellCheck SC2069](https://www.shellcheck.net/wiki/SC2069).

Một lỗi từ công cụ con cũng đi stderr nếu bạn không đổi luồng của nó; tệp `events.log` khi đó có thể chứa cả dòng log có cấu trúc của script lẫn chẩn đoán nguyên bản. Không gọi mọi tệp nhận stderr là một định dạng có schema cố định nếu chưa thực sự chuẩn hóa các nguồn ấy.

### 3.2. Đích nhật ký cũng có thể gặp lỗi

Nếu shell không mở được `events.log`, câu lệnh có thể chưa chạy. Nếu đang ghi thì hết không gian, phần nhật ký có thể không được lưu đầy đủ. Đối với công việc đòi hỏi bắt buộc ghi được log, cần xử lý lỗi ghi như một điều kiện của tác vụ.

Trong ví dụ của bài, các dòng INFO quan trọng được kiểm tra trạng thái khi gọi hàm log. Với một nhánh đã lỗi, dù ghi thêm chẩn đoán thất bại thì tác vụ vẫn được giữ trạng thái lỗi. Không để một thông báo in thành công vô tình đổi mã lỗi trước đó thành 0.

## 4. bash -n, bash -v và bash -x khác nhau

| Cách gọi | Hành vi chính |
|---|---|
| `bash -n script.sh` | Đọc và kiểm tra cú pháp theo Bash, không chạy thân script theo cách thực thi thông thường |
| `bash -v script.sh` | In các dòng đầu vào khi shell đọc, đồng thời vẫn thực hiện script |
| `bash -x script.sh` | In dấu vết các lệnh sau khai triển tương ứng rồi thực hiện chúng |

`-x` không phải dry-run. Nếu script chứa lệnh ghi hoặc xóa, trace vẫn thực hiện các thao tác đó với quyền của lần chạy. Hãy tái hiện trước trên dữ liệu thực hành có phạm vi rõ.

Trace mặc định đi stderr; stdout của chương trình vẫn là một luồng riêng. Vì thế:

```text
bash -x script.sh dau-vao.txt > result.txt 2> trace-and-errors.log
```

đưa dấu vết và chẩn đoán vào cùng một tệp. Dấu vết không chỉ gồm lỗi: nó còn cho thấy nhiều lệnh thành công, phép gán và bước điều khiển đã được thực hiện. `bash -n` thì không kiểm tra quyền của dữ liệu lúc chạy và không xác minh công cụ bên ngoài sẽ hoàn thành.

Các tùy chọn verbose, xtrace và noexec được định nghĩa trong [Bash Reference Manual, phần set builtin](https://www.gnu.org/software/bash/manual/bash.pdf#page=81).

### 4.1. Đọc trace như biểu diễn lệnh, không như bản sao mã nguồn

Một dòng trace có thể trông như:

```text
+ wc -l -- /tmp/lab/du lieu/input.txt
```

Nếu lệnh gốc thiếu dấu nháy, đường dẫn có khoảng trắng có thể đã trở thành nhiều đối số. Nếu được bảo vệ đúng, Bash thường dùng một biểu diễn có dấu nháy hoặc escape thích hợp trong trace. Nhưng đầu ra trace vẫn là biểu diễn chẩn đoán, không phải một tệp script để thực thi lại hoặc một định dạng bảo toàn mọi ranh giới dữ liệu cho parser tùy ý.

Đọc kết hợp mã gốc, giá trị đầu vào và thông báo công cụ. Khi chưa rõ một đối số bị tách ở bước nào, tái hiện bằng dữ liệu nhỏ và in từng giá trị có đánh dấu, thay vì sao chép trace vào shell rồi chạy tiếp.

### 4.2. Phạm vi trace và dữ liệu bí mật

Trace có thể hiện giá trị biến sau khai triển, đối số lệnh, câu lệnh gửi tới API hoặc đầu ra được gán. Vì vậy, bật trace trên một script có token có thể đưa token vào tệp log dù script vốn không chủ động ghi nó.

`set +x` có thể tắt trace trước một vùng cần giới hạn, rồi `set -x` bật lại sau đó. Nhưng nó không tự xóa những gì đã được ghi, và dữ liệu đã lộ còn có thể nằm trong các luồng khác. Với điều tra ban đầu, dùng đầu vào giả và chỉ bật phạm vi cần thiết. Không đăng nguyên trace lên một dịch vụ công cộng khi chưa xem nội dung.

## 5. Thêm vị trí bằng PS4 và tách xtrace

### 5.1. Đánh dấu tệp, dòng và hàm

PS4 là tiền tố cho dấu vết xtrace. Mặc định thường là `+ `. Trong một script Bash, có thể đặt:

```bash
PS4='+ ${BASH_SOURCE[0]}:${LINENO}:${FUNCNAME[0]:-main}: '
```

Dấu nháy đơn lưu nguyên các biểu thức để được khai triển khi tạo từng tiền tố trace, thay vì cố định giá trị ngay lúc gán. Các trường trong mẫu:

- `BASH_SOURCE[0]`: nguồn mã đang được thực hiện theo cơ chế của Bash.
- `LINENO`: số dòng tương ứng khi tạo trace.
- `FUNCNAME[0]`: tên hàm hiện tại; dùng `main` làm nhãn dự phòng ở cấp ngoài hàm.

Một số mức gián tiếp có thể làm ký tự đầu tiền tố lặp lại. Đừng coi số dấu `+` là mã lỗi. PS4 là một biểu thức được khai triển; tránh đặt một lệnh tốn chi phí như gọi `date` riêng cho mọi dòng nếu không cần độ chi tiết ấy. Quy tắc PS4 được mô tả trong [Bash, phần shell variables và prompting](https://man.archlinux.org/man/bash.1.html).

Nếu bắt đầu bằng `bash -x`, trace có thể ghi chính lệnh gán PS4 bằng tiền tố ban đầu; những dòng sau mới có tiền tố được đặt. Đó là khác biệt do thứ tự thực hiện, không phải lỗi số dòng.

### 5.2. BASH_XTRACEFD chọn một file descriptor riêng

Bash cho phép đưa trace tới một descriptor đã mở thay vì stderr:

```text
BASH_XTRACEFD=9 bash -x script.sh ...
```

Dòng này chỉ có ý nghĩa khi descriptor 9 đã được mở phù hợp và được kế thừa vào Bash con. Phần thực hành sẽ dùng một subshell mở descriptor ấy vào `trace.log`, trong khi stdout nhận vào `result.txt` và stderr vào `events.log`.

BASH_XTRACEFD có tác dụng đặc biệt: khi unset hoặc đổi nó, Bash có thể đóng descriptor cũ được gán. Không đặt nó bằng 2 rồi unset theo thói quen, vì điều đó có thể đóng chính stderr. Dùng descriptor riêng và giới hạn vòng đời như bài dễ kiểm soát hơn. Xem [Bash Reference Manual, BASH_XTRACEFD](https://www.gnu.org/software/bash/manual/bash.pdf#page=96).

Tách luồng giúp đọc rõ nguồn thông tin; nó không làm trace ít nhạy cảm hơn và không thay đổi hành vi của tác vụ.

## 6. ShellCheck tìm vấn đề trong mã mà không chạy script

ShellCheck là công cụ phân tích tĩnh cho shell script. Nó đọc cú pháp và các mẫu sử dụng để chỉ ra lỗi cú pháp hoặc hành vi dễ sai khi dữ liệu thay đổi. Việc phân tích không thực hiện các lệnh trong script như `bash -x`.

Cách gọi:

```text
shellcheck script.sh
shellcheck --shell=bash script.sh
```

Shebang giúp công cụ xác định ngôn ngữ đích. Tùy chọn `--shell=bash` nêu rõ shell cần kiểm tra; nó không tự đổi Bash thành trình thông dịch cho một lần thực thi riêng bằng `sh`.

Thông báo thường có tên tệp, số dòng/cột, đoạn mã và một mã như `SC2086`. Mã đó dẫn tới lời giải thích với ví dụ và ngoại lệ. Không chỉ thay văn bản theo gợi ý; hãy xác định chương trình đang muốn truyền một giá trị hay một danh sách.

### Một số cảnh báo có liên quan tới công việc quản trị

| Mã | Vấn đề thường được nhắc |
|---|---|
| SC2086 | Biến không được bảo vệ ở ngữ cảnh có thể word splitting và globbing |
| SC2155 | Gộp khai báo như local với command substitution có thể che mã trả về |
| SC2164 | Đổi thư mục mà không xử lý trường hợp cd thất bại |
| SC2162 | read không có -r có thể xử lý dấu gạch chéo ngược ngoài ý định |
| SC2148 | Chưa xác định được shell đích từ shebang hoặc chỉ dẫn phù hợp |

Ví dụ `wc -l -- $input_path` có thể được cảnh báo SC2086 vì một đường dẫn cần là một đối số. Sửa thành `wc -l -- "$input_path"` giữ ranh giới. Nhưng nếu biến đang chứa nhiều tùy chọn ghép thành chuỗi, bọc cả chuỗi lại có thể làm chúng thành một đối số sai; nên xây danh sách bằng array hoặc các đối số riêng. [SC2086](https://www.shellcheck.net/wiki/SC2086) giải thích các tình huống này.

Với `local count=$(wc ...)`, việc chỉ thêm dấu nháy chưa giải quyết việc builtin local có trạng thái riêng. Tách khai báo và phép gán rồi kiểm tra lần thực hiện; xem [SC2155](https://www.shellcheck.net/wiki/SC2155). Với cd thất bại, chọn return trong hàm hoặc exit ở cấp chương trình theo ý định; xem [SC2164](https://www.shellcheck.net/wiki/SC2164).

### Giới hạn và cách xử lý cảnh báo

Không có cảnh báo chỉ nghĩa công cụ không báo vấn đề theo cấu hình, phiên bản và những tệp đã phân tích. Nó không chứng minh máy có đủ dung lượng, đường dẫn nghiệp vụ đúng, lệnh từ xa thành công hoặc tính toán đáp ứng yêu cầu.

ShellCheck có khả năng dùng chỉ dẫn và cấu hình để xác định shell, tệp được source hoặc loại cảnh báo. Nếu thực sự cần bỏ qua một cảnh báo, giới hạn vào đúng trường hợp và ghi lý do kiểm chứng được. Không tắt cả nhóm cảnh báo chỉ để báo cáo trở nên trống. Việc source một tệp theo đường dẫn động còn có thể hạn chế những gì bộ phân tích nhìn thấy.

Cách sử dụng, các loại vấn đề và phạm vi hỗ trợ được mô tả trong [kho ShellCheck chính thức](https://github.com/koalaman/shellcheck).

## 7. Thực hành: một lỗi có thể qua kiểm tra cú pháp

### 7.1. Chuẩn bị dữ liệu

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/du lieu"
    printf 'alpha\nbeta\ngamma\n' > "$thu_muc_lab/du lieu/input.txt"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu chuẩn bị thành công. Giữ cùng phiên shell và biến đúng đường dẫn. Tệp có ba newline LF, không có dữ liệu nhạy cảm. Dấu cách trong tên thư mục là dữ kiện chủ động để kiểm tra ranh giới đối số.

Tạo script lỗi chỉ dùng để quan sát trên dữ liệu này:

```bash
cat > "$thu_muc_lab/count-bad.sh" <<'EOF'
#!/bin/bash
input_path=$1
printf 'Input: %s\n' $input_path
wc -l -- $input_path
EOF
```

Hai lần dùng biến cuối cố ý không có dấu nháy. Script chỉ in và đọc, nhưng không phải ví dụ giao diện đúng để dùng cho dữ liệu thật.

### 7.2. Đề bài A: so sánh ba công cụ

Kiểm tra cú pháp:

```bash
bash -n -- "$thu_muc_lab/count-bad.sh"
ma_cu_phap=$?
printf 'Ma bash -n: %d\n' "$ma_cu_phap"
```

Sau khi ShellCheck đã có:

```bash
shellcheck --shell=bash "$thu_muc_lab/count-bad.sh"
ma_shellcheck=$?
printf 'Ma ShellCheck: %d\n' "$ma_shellcheck"
```

Cuối cùng thực thi có trace, chỉ dùng dữ liệu lab:

```bash
(
    umask 077
    bash -x -- "$thu_muc_lab/count-bad.sh" "$thu_muc_lab/du lieu/input.txt" > "$thu_muc_lab/bad-result.txt" 2> "$thu_muc_lab/bad-trace.log"
    ma_script=$?
    printf 'Ma script loi: %d\n' "$ma_script"
)
```

`umask 077` trong subshell giới hạn quyền mặc định cho các tệp đầu ra mới được tạo ở khối; nó không sửa quyền những tệp đã tồn tại từ trước. Đọc:

```bash
cat -- "$thu_muc_lab/bad-result.txt"
cat -- "$thu_muc_lab/bad-trace.log"
```

Dự đoán tại sao `bash -n` có thể trả 0, ShellCheck báo vấn đề và `wc` lại không đọc đúng tệp. Thông báo `printf` có thể xuất hiện thành nhiều dòng do định dạng được áp dụng cho các đối số bị tách; đó là dấu hiệu dữ liệu đầu vào không còn được giữ thành một giá trị.

## 8. Viết bản sửa có đầu ra, nhật ký và trạng thái rõ

Mục tiêu của bản sửa:

- Chỉ nhận đúng một đường dẫn tới tệp thường đọc được.
- stdout chỉ in một số newline khi tác vụ hoàn tất.
- stderr ghi sự kiện bắt đầu, hoàn tất hoặc lỗi với thời gian và PID.
- Đường dẫn được biểu diễn bằng `%q` trong log để dễ quan sát ranh giới.
- Mã 0 cho thành công, 2 cho sai số đối số và 1 cho tác vụ không hoàn tất.

Tạo tệp mới để giữ bản lỗi làm tư liệu đối chiếu:

```bash
cat > "$thu_muc_lab/count-good.sh" <<'EOF'
#!/bin/bash
PS4='+ ${BASH_SOURCE[0]}:${LINENO}:${FUNCNAME[0]:-main}: '

log_message() {
    local log_level=$1
    local log_event=$2
    local log_timestamp

    printf -v log_timestamp '%(%Y-%m-%dT%H:%M:%S%z)T' -1
    printf '%s level=%s pid=%d %s\n' \
        "$log_timestamp" "$log_level" "$$" "$log_event" >&2
}

main() {
    local input_path
    local input_repr
    local line_count
    local read_status

    if (( $# != 1 )); then
        log_message ERROR 'event=invalid_arguments expected=1'
        printf 'Cach dung: %s TEP\n' "$0" >&2
        return 2
    fi

    input_path=$1
    printf -v input_repr '%q' "$input_path"

    if ! log_message INFO "event=start input=$input_repr"; then
        return 1
    fi

    if [[ ! -f "$input_path" || ! -r "$input_path" ]]; then
        log_message ERROR "event=invalid_input input=$input_repr"
        return 1
    fi

    if line_count=$(wc -l < "$input_path"); then
        if ! log_message INFO "event=completed lines=$line_count input=$input_repr"; then
            return 1
        fi
        printf '%s\n' "$line_count"
    else
        read_status=$?
        log_message ERROR "event=read_failed status=$read_status input=$input_repr"
        return 1
    fi
}

main "$@"
exit "$?"
EOF
```

`main` kiểm tra đối số trước khi lấy `$1`. Phép kiểm tra tệp giúp đưa ra thông báo sớm nhưng không khóa đối tượng, nên thao tác wc vẫn được kiểm tra riêng. Trong nhánh lỗi đọc, mã được lưu trước khi hàm log thay trạng thái của lệnh vừa chạy.

Chuyển hướng `< "$input_path"` cho wc đọc stdin từ đúng đường dẫn. wc vì thế không thêm tên tệp vào kết quả đếm. Số đếm có thể có khoảng trắng căn lề theo cách trình bày của bản công cụ; trong dữ liệu này, giá trị số cần đọc là 3.

`printf` cuối trong nhánh thành công quyết định trạng thái hàm khi không có return tường minh: nếu ghi stdout thất bại, script không được ép mã trở lại 0 sau đó. Sự kiện completed trong ví dụ mô tả bước đọc/đếm đã hoàn tất; nó không tự xác nhận chương trình nhận stdout phía sau đã sử dụng dữ liệu thành công.

## 9. Kiểm tra bản sửa trước và trong thực thi

### 9.1. Kiểm tra tĩnh rồi chạy bình thường

```bash
bash -n -- "$thu_muc_lab/count-good.sh"
shellcheck --shell=bash "$thu_muc_lab/count-good.sh"
```

Xem trạng thái từng lệnh ngay sau khi chạy nếu cần ghi nhận. Chỉ tiếp tục khi không có lỗi cú pháp hoặc cảnh báo chưa được hiểu và xử lý. Các công cụ không thực hiện tác vụ đọc tệp ở lần kiểm tra này.

Chạy có tách dữ liệu và nhật ký:

```bash
(
    umask 077
    bash -- "$thu_muc_lab/count-good.sh" "$thu_muc_lab/du lieu/input.txt" > "$thu_muc_lab/result.txt" 2> "$thu_muc_lab/events.log"
    ma_script=$?
    printf 'Ma ban sua: %d\n' "$ma_script"
)

cat -- "$thu_muc_lab/result.txt"
cat -- "$thu_muc_lab/events.log"
```

Đầu ra dữ liệu là số 3. Nhật ký có hai sự kiện INFO theo thứ tự start và completed, kèm đường dẫn được escape và lines=3 ở sự kiện hoàn tất. Thời gian, PID và thư mục ngẫu nhiên phụ thuộc phiên thực hành.

### 9.2. Chạy trace ra tệp riêng

Đối với dữ liệu lab đã biết, mở descriptor 9 chỉ trong một subshell:

```bash
(
    umask 077
    exec 9> "$thu_muc_lab/trace.log" || exit 1

    BASH_XTRACEFD=9 bash -x -- "$thu_muc_lab/count-good.sh" "$thu_muc_lab/du lieu/input.txt" > "$thu_muc_lab/result.txt" 2> "$thu_muc_lab/events.log"
    ma_script=$?
    printf 'Ma khi trace rieng: %d\n' "$ma_script"
)
```

Descriptor 9 được kế thừa vào Bash con. Biến môi trường chỉ hướng xtrace của Bash đó tới descriptor riêng; stderr của script vẫn nhận vào events.log. Khi khối kết thúc, descriptor do nó mở được đóng theo vòng đời của khối. Không cần unset BASH_XTRACEFD hoặc tác động lên descriptor của phiên đang dùng.

Ba tệp trả lời ba câu hỏi:

| Tệp | Đọc để biết |
|---|---|
| result.txt | Dữ liệu báo cáo cuối cùng là gì? |
| events.log | Những sự kiện tác vụ và chẩn đoán đã được ghi là gì? |
| trace.log | Các lệnh, phép gán và nhánh đã thực hiện ra sao? |

Đọc trace rồi tìm nơi `input_path` được gán, nơi thử `-f`/`-r`, nơi wc chạy và nơi in kết quả. Các dòng trace của chính hàm log cũng có thể xuất hiện: xtrace theo dõi thực thi, không chỉ hoạt động nghiệp vụ bạn chọn ghi log.

### 9.3. Đầu vào không tồn tại

Tệp missing.txt được cố ý không tạo:

```bash
(
    umask 077
    bash -- "$thu_muc_lab/count-good.sh" "$thu_muc_lab/missing.txt" > "$thu_muc_lab/missing-result.txt" 2> "$thu_muc_lab/missing-events.log"
    ma_script=$?
    printf 'Ma ten vang: %d\n' "$ma_script"
)
```

Với đúng dữ liệu này, stdout không có báo cáo thành công, stderr có start rồi invalid_input, mã script là 1. Đây là một ca đầu vào không đáp ứng yêu cầu, khác với một tệp hợp lệ có 0 newline. Nếu cần báo riêng từng nguyên nhân thiếu quyền hoặc đường dẫn không có, phải thiết kế kiểm tra và thông báo chi tiết hơn theo yêu cầu; không suy nguyên nhân chỉ từ một phép thử gộp.

## 10. Phần tự đối chiếu

| Quan sát | Kết luận đúng trong bài |
|---|---|
| count-bad.sh qua bash -n | Cú pháp Bash hợp lệ, chưa chứng minh xử lý đối số đúng |
| ShellCheck báo SC2086 ở bản lỗi | Giá trị biến có thể bị tách từ hoặc khai triển mẫu tại các vị trí đó |
| wc của bản lỗi không mở đúng đầu vào | Đường dẫn đã bị tách do thiếu dấu nháy, dù người gọi truyền đúng một đối số |
| Bản sửa đọc tên có khoảng trắng | Ranh giới đường dẫn được giữ ở các lần sử dụng cần thiết |
| result.txt chỉ có số đếm | Dữ liệu không bị trộn các dòng INFO của script |
| Trace tách khỏi events.log | BASH_XTRACEFD đã hướng xtrace qua descriptor riêng trong lần chạy |
| Bản sửa có đầu vào vắng | Không công bố con số như báo cáo thành công; trả mã 1 và giữ chẩn đoán |

ShellCheck có thể đưa ra thêm chi tiết tùy phiên bản, nhưng không cần thông báo giống nguyên văn để hiểu cùng vấn đề. Bản sửa phải được đọc lại theo hợp đồng đầu ra và các ca thực thi; một màn hình kiểm tra tĩnh trống không thay các đối chiếu đó.

Đường dẫn được `%q` trình bày trong log có thể chứa dấu gạch chéo ngược, dấu nháy hoặc cú pháp escape theo dữ liệu. Nó dành cho quan sát, không nên được đưa qua eval để khôi phục thành lệnh. Kết quả đếm trong bài là newline, không phải cơ chế phân tích mọi loại bản ghi nhật ký nhiều dòng.

### Dọn dữ liệu đã tạo

Sau khi chạy đủ các phần và biến vẫn trỏ đúng thư mục lab, dọn đúng các tên:

```bash
rm -- "$thu_muc_lab/du lieu/input.txt" "$thu_muc_lab/count-bad.sh" "$thu_muc_lab/count-good.sh"
rm -- "$thu_muc_lab/bad-result.txt" "$thu_muc_lab/bad-trace.log" "$thu_muc_lab/result.txt" "$thu_muc_lab/events.log" "$thu_muc_lab/trace.log" "$thu_muc_lab/missing-result.txt" "$thu_muc_lab/missing-events.log"
rmdir -- "$thu_muc_lab/du lieu"
rmdir -- "$thu_muc_lab"
```

Nếu chưa làm một phần, tệp đầu ra tương ứng có thể chưa tồn tại. Kiểm tra thông báo và dữ liệu còn lại. Không cần xóa đệ quy; rmdir từ chối bỏ thư mục còn dữ liệu.

## 11. Đưa nhật ký vào môi trường quản trị Ubuntu

Một script có thể để stderr cho hệ thống điều phối thu thập. Nếu được chạy bởi một systemd service đã cấu hình ghi ra journal, các dòng ấy có thể đi vào nhật ký của unit theo thiết lập stdout/stderr. Không mặc định mọi script chạy trong terminal tự được thu vào journal đầy đủ.

Khi chủ động cần gửi một sự kiện tới hạ tầng log hệ thống, tiện ích `logger` là một lựa chọn. Ví dụ cú pháp cho một sự kiện thực hành có nhãn riêng:

```text
logger -t demo-script -p user.info -- 'event=completed mode=lab'
```

Đây là thao tác ghi thêm sự kiện vào nguồn log do hệ thống tiếp nhận, không phải phần bắt buộc của bài local. Nơi lưu, khả năng truy vấn, chuyển tiếp và quyền xem phụ thuộc cấu hình thực tế; không giả định luôn có `/var/log/syslog`. Tùy chọn tag và priority được mô tả trong [logger(1)](https://man7.org/linux/man-pages/man1/logger.1.html).

Chỉ dùng một đích log phù hợp với vòng đời tác vụ. Nếu dùng tệp riêng, cần xác định thư mục sở hữu, quyền, giới hạn dung lượng và cơ chế luân chuyển. Nếu dùng journal hoặc hạ tầng tập trung, cần biết cách tìm đúng unit hoặc tag và liệu dữ liệu có được giữ sau reboot không. Không đưa cùng nội dung vào nhiều nơi chỉ để tạo cảm giác đầy đủ; việc đó có thể làm khó đối chiếu và nhân bản dữ liệu nhạy cảm.

Một quy trình gỡ lỗi dễ lặp lại bắt đầu bằng đầu vào nhỏ, kiểm tra cú pháp, phân tích ShellCheck, rồi thực thi có quan sát trong phạm vi được phép. Sau sửa, chạy lại các ca có ý nghĩa và đối chiếu cả dữ liệu lẫn mã thoát. Nhật ký nên ở lại như thông tin vận hành hữu ích; xtrace chỉ nên được bật với phạm vi và dữ liệu đã hiểu rõ.
