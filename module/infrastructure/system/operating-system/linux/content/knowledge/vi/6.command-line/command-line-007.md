# Pipeline, tee và kết hợp lệnh với toán tử điều kiện

Một báo cáo quản trị Linux thường bắt đầu từ nhiều lệnh nhỏ: đọc dữ liệu, lọc dòng cần quan tâm, tổng hợp rồi lưu kết quả. Pipeline nối các luồng dữ liệu đó; `tee` tạo thêm bản sao; `&&` và `||` quyết định có chạy công việc tiếp theo hay không. Hiểu đúng ba vai trò giúp tránh một lỗi khó thấy: terminal đã in “thành công” trong khi lệnh thu thập dữ liệu trước đó thất bại.

Bài thuộc chương Dòng lệnh, thực hành bằng **Bash trên Ubuntu**. Các ví dụ dùng lệnh phổ biến như `printf`, `grep`, `cut`, `sort`, `uniq`, `wc` và GNU `tee`. Không cần quyền quản trị, không thay cấu hình mạng, cài gói hay sửa tệp hệ thống. Những cấu trúc như `PIPESTATUS` và `|&` được trình bày theo Bash; không mặc định một script chạy bằng `/bin/sh` có cùng tính năng.

## 1. Phân biệt đường dữ liệu với đường điều khiển

| Cú pháp | Ý nghĩa chính | Điều quyết định |
| --- | --- | --- |
| `A | B` | Nối stdout của A vào stdin của B | Luồng byte giữa hai lệnh |
| `A && B` | Chạy B nếu A có exit status bằng 0 | Mã kết thúc của A |
| `A || B` | Chạy B nếu A có exit status khác 0 | Mã kết thúc của A |
| `A; B` | Chạy B sau A, không kiểm tra A thành công hay không | Thứ tự thực hiện |
| `A > file` | Đổi đích stdout của A thành tệp | Chuyển hướng do shell thiết lập |
| `A | tee file` | Sao chép dữ liệu của A ra stdout và vào tệp | `tee` đọc stdin rồi ghi nhiều đích |

Dấu `|` không phải cách viết khác của `&&`. Với `A | B`, shell có thể khởi chạy cả hai phía để chúng làm việc đồng thời; B không đợi A hoàn thành thành công rồi mới bắt đầu. B có thể phải chờ dữ liệu hoặc chờ kết thúc luồng đầu vào.

Ngược lại, với `A && B`, B chỉ được chạy sau khi A đã kết thúc với mã 0. Không có đường nối stdout–stdin nào tự được tạo bởi `&&`.

Ví dụ:

```bash
printf '%s\n' 'Ubuntu' | wc -l
printf '%s\n' 'Ubuntu' && printf '%s\n' 'Buoc tiep theo'
```

Dòng đầu cho `wc` đếm một dòng dữ liệu. Dòng sau in hai thông điệp theo thứ tự; thông điệp đầu không trở thành đầu vào của lệnh `printf` thứ hai.

## 2. Chuẩn bị dữ liệu thực hành có kết quả xác định

Tạo một thư mục tạm mới và một log mô phỏng. Các mục `apt`, `network` và `disk` chỉ là nhãn dữ liệu, không gọi APT hoặc thay đổi hệ thống:

```bash
lab_pipe_dir=$(mktemp -d) &&
printf '%s\n' \
  'INFO boot started' \
  'WARN disk nearing-limit' \
  'ERROR network timeout' \
  'INFO apt checked' \
  'ERROR disk read-failed' \
  'WARN network retrying' \
  'ERROR network unreachable' \
  'INFO boot ready' > "$lab_pipe_dir/events.log"
```

Chỉ tiếp tục khi khối chuẩn bị chạy thành công. `mktemp -d` tạo thư mục mới; `&&` ngăn bước ghi chạy nếu việc tạo thư mục thất bại. Giá trị `lab_pipe_dir` được giữ trong Bash hiện tại, nên hãy chạy các ví dụ tiếp theo trong cùng phiên đó.

Xem đường dẫn và dữ liệu:

```bash
printf 'Thu muc lab: %s\n' "$lab_pipe_dir"
cat -- "$lab_pipe_dir/events.log"
wc -l < "$lab_pipe_dir/events.log"
```

Tệp có **8 dòng**, trong đó **3 dòng ERROR**: 2 của `network`, 1 của `disk`. Tên đường dẫn được quote để dấu cách, nếu có, không tách thành nhiều đối số.

Các lần dùng `tee` bên dưới chỉ tạo hoặc ghi lại tệp trong thư mục lab này. Không cần thêm thao tác xóa theo biến để học pipeline; có thể giữ thư mục để đối chiếu rồi dọn theo quy trình của môi trường thực hành.

## 3. Pipeline nối những gì?

Các luồng chuẩn thường được gọi theo số file descriptor:

| Luồng | Số | Vai trò thường gặp |
| --- | --- | --- |
| stdin | 0 | Dữ liệu đầu vào |
| stdout | 1 | Dữ liệu kết quả |
| stderr | 2 | Thông báo lỗi, chẩn đoán |

Với pipeline thông thường:

```text
stdout của A ──pipe──> stdin của B
stderr của A ────────> giữ đích riêng của nó
stdout của B ────────> terminal hoặc đích đã chuyển hướng
```

Ví dụ:

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" | wc -l
```

`grep` đọc tệp được truyền bằng đối số và đưa các dòng khớp ra stdout. `wc -l` không nhận tên tệp từ lệnh trước; nó đọc các byte từ stdin và đếm newline. Với dữ liệu mẫu, kết quả là `3`.

### Đầu vào chuẩn khác đối số dòng lệnh

So sánh:

```bash
printf '%s\n' "$lab_pipe_dir/events.log" | wc -l
wc -l < "$lab_pipe_dir/events.log"
```

Dòng đầu đếm dòng chứa **tên đường dẫn**, nên kết quả là 1. Dòng sau mở tệp làm stdin, nên đếm 8 dòng nội dung. Đưa tên tệp vào pipe không làm mọi chương trình tự mở tệp đó.

Tương tự, pipe không tự biến từng dòng thành đối số của một lệnh tùy ý. Cần biết lệnh bên phải có đọc stdin không và đọc theo định dạng nào. Không ghép một pipeline chỉ vì hai lệnh có đầu ra nhìn giống nhau.

### Pipeline truyền byte, không truyền bảng có kiểu dữ liệu

Bash không biết dòng nào là “bản ghi lỗi”, cột nào là “tên dịch vụ” hay số nào là “dung lượng”. Các công cụ diễn giải văn bản theo quy tắc của chính chúng. Nếu nhà sản xuất đổi định dạng, công cụ ở bước sau có thể vẫn trả mã 0 nhưng tạo kết quả sai ý định.

Với dữ liệu thực tế, ưu tiên định dạng đầu ra ổn định hoặc tùy chọn dành cho máy xử lý khi chương trình có hỗ trợ. Không dùng cách tách cột đơn giản cho tên tệp tùy ý có dấu cách hoặc newline rồi xem đó là phép xử lý tổng quát.

## 4. Xây pipeline từng chặng

Mục tiêu: đếm số dòng ERROR theo thành phần.

### Chặng 1 — Chọn đúng loại dòng

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log"
```

Mẫu bắt đầu bằng `^ERROR ` yêu cầu nhãn ERROR ở đầu dòng, sau đó là dấu cách. Nó tránh lấy mọi dòng chỉ tình cờ chứa chữ ERROR ở vị trí khác.

### Chặng 2 — Lấy thành phần ở trường thứ hai

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" |
  cut -d ' ' -f 2
```

Kết quả theo thứ tự dữ liệu là `network`, `disk`, `network`. Cách dùng `cut` này đúng với **dữ liệu mẫu có đúng dấu cách phân trường như đã cho**; nó không phải bộ phân tích mọi loại log.

### Chặng 3 — Gom các giá trị giống nhau rồi đếm

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" |
  cut -d ' ' -f 2 |
  LC_ALL=C sort |
  uniq -c
```

`uniq -c` chỉ gom các dòng trùng **liền nhau**. Vì thế cần `sort` trước nếu các bản ghi giống nhau đang nằm rải rác. `LC_ALL=C` ở đây chỉ áp cho lệnh `sort` đó, giúp thứ tự sắp xếp của bài dễ đối chiếu.

### Chặng 4 — Đưa nhóm nhiều lỗi lên trước

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" |
  cut -d ' ' -f 2 |
  LC_ALL=C sort |
  uniq -c |
  LC_ALL=C sort -k1,1nr -k2,2
```

Kết quả mong đợi, bỏ qua số dấu cách căn lề:

```text
2 network
1 disk
```

Khóa thứ nhất được sắp xếp như số theo chiều giảm dần; khóa thứ hai giúp thứ tự giữa các nhóm cùng số đếm có quy tắc rõ. Mỗi chặng làm một việc và nhận đầu ra của chặng ngay trước.

Đặt `|` ở cuối dòng cho Bash biết lệnh chưa hoàn chỉnh, nên không cần thêm backslash ở những điểm đó. Khi chẩn đoán, chạy lần lượt từng chặng với dữ liệu nhỏ trước khi đọc cả chuỗi dài.

## 5. Dùng tee để vừa quan sát vừa lưu

Chuyển hướng thông thường:

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" > "$lab_pipe_dir/errors.txt"
```

Stdout đi vào tệp, nên các dòng khớp không còn hiện trực tiếp trên terminal. Nếu muốn tạo bản sao đồng thời:

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" |
  tee "$lab_pipe_dir/errors.txt"
```

`tee` đọc stdin rồi chép vào tệp và stdout. Khi stdout chưa bị chuyển hướng, ta thấy dữ liệu trên terminal. Nếu `tee` còn có lệnh phía sau, stdout của nó sẽ đi tới lệnh đó:

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" |
  tee "$lab_pipe_dir/errors.txt" |
  wc -l
```

Tệp nhận ba dòng ERROR; terminal nhận kết quả đếm `3`. Ở cách viết này, `tee` không tự có thêm một đầu ra trực tiếp tới terminal ngoài stdout đã nối cho `wc`.

### Ghi đè, nối thêm và nhiều đích

```bash
printf '%s\n' 'lan-1' | tee "$lab_pipe_dir/session.log"
printf '%s\n' 'lan-2' | tee -a "$lab_pipe_dir/session.log"
```

Lần đầu tạo tệp hoặc ghi đè nội dung cũ. `-a` ở lần sau nối thêm. Chạy lại các ví dụ sẽ thay đổi hoặc thêm dữ liệu theo đúng lựa chọn đó; `tee` không mặc định tạo bản sao lưu của tệp cũ.

Có thể ghi nhiều tệp:

```bash
printf '%s\n' 'ban sao lab' |
  tee "$lab_pipe_dir/copy-a.txt" "$lab_pipe_dir/copy-b.txt"
```

Hoặc chỉ giữ bản sao trên đĩa, bỏ stdout của chính `tee`:

```bash
printf '%s\n' 'chi luu vao tep' |
  tee "$lab_pipe_dir/quiet.txt" > /dev/null
```

Theo [hướng dẫn GNU tee](https://www.gnu.org/software/coreutils/manual/html_node/tee-invocation.html), `tee` có thể gặp lỗi ở các đầu ra và có tùy chọn điều khiển cách phản ứng. Đừng coi việc nhìn thấy dữ liệu trên terminal là bằng chứng mọi bản sao đã ghi thành công; đĩa đầy hoặc thiếu quyền ghi vẫn cần được phát hiện qua chẩn đoán và mã kết thúc.

## 6. Stderr không tự đi qua pipe

Tạo hàm mô phỏng có cả kết quả lẫn thông báo chẩn đoán:

```bash
lab_emit() {
    printf '%s\n' 'DATA ket-qua-lab'
    printf '%s\n' 'WARN thong-bao-chan-doan' >&2
}
```

Thử:

```bash
lab_emit | tee "$lab_pipe_dir/stdout-only.log"
```

Ta có thể thấy cả hai dòng trên terminal, nhưng tệp `stdout-only.log` chỉ nhận dòng DATA. Dòng WARN đi qua stderr, không qua stdin của `tee`.

Nếu chủ đích là ghi cả hai luồng vào cùng log:

```bash
lab_emit 2>&1 | tee "$lab_pipe_dir/combined.log"
```

Trong Bash có dạng rút gọn:

```bash
lab_emit |& tee "$lab_pipe_dir/combined.log"
```

`|&` nối cả stdout và stderr của phía trái vào pipe. Với redirection phức tạp, cần đọc đúng thứ tự thiết lập descriptor; không thêm `2>&1` vào bất kỳ chỗ nào rồi mong tương đương. Các quy tắc của `|` và `|&` được nêu trong [Bash manual về pipeline](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).

Việc gộp stderr hợp lý cho log phục vụ con người, nhưng có thể làm hỏng luồng dữ liệu dành cho chương trình. Ví dụ một bước sau đang chờ toàn các con số sẽ không nhất thiết xử lý được dòng thông báo lỗi trộn vào.

`tee` cũng không tự thêm timestamp, phân loại mức độ log hay bảo đảm giữ bí mật. Nội dung gửi cho nó có thể xuất hiện cả trong tệp lẫn lịch sử hiển thị của terminal.

## 7. Exit status là dữ liệu điều khiển riêng

Một lệnh có thể xuất văn bản ra stdout, thông báo ra stderr và trả về exit status. Đây là các kênh khác nhau.

Quy ước thường dùng:

- `0`: thành công theo tiêu chí của chương trình.
- Khác `0`: một kết quả khác, lỗi hoặc điều kiện không đạt; phải đọc tài liệu của lệnh để hiểu.

Quan sát ngay sau lệnh:

```bash
true
printf 'status=%s\n' "$?"

false
printf 'status=%s\n' "$?"
```

Hai giá trị lần lượt là 0 và 1. `true` và `false` không cần in thông điệp để báo trạng thái.

Nếu cần dùng mã nhiều lần, lưu ngay:

```bash
false
lab_rc=$?
printf 'Da luu status=%s\n' "$lab_rc"
```

Một lệnh xen giữa, kể cả lệnh in thông báo, có thể thay giá trị `$?`. Ngoài ra, có đầu ra rỗng không đồng nghĩa thất bại; có nhiều đầu ra không đồng nghĩa thành công.

Đặc biệt, `grep` thông thường trả 0 khi có dòng được chọn, 1 khi không có dòng được chọn, và 2 khi gặp lỗi theo GNU grep. Vì thế “không tìm thấy” là một điều kiện cần được diễn giải, không phải lúc nào cũng là hỏng hệ thống. [Tài liệu mã kết thúc của GNU grep](https://www.gnu.org/software/grep/manual/html_node/Exit-Status.html) cũng mô tả ngoại lệ liên quan chế độ `-q`.

## 8. Mã của pipeline: vì sao tee có thể che lỗi phía trước?

Theo chế độ thông thường khi `pipefail` tắt, mã của pipeline là mã của **lệnh cuối**. Vì vậy:

```bash
(
    set +o pipefail
    false | tee "$lab_pipe_dir/empty-default.log"
    lab_rc=$?
    printf 'pipeline status=%s\n' "$lab_rc"
)
```

Kết quả là `pipeline status=0` nếu `tee` mở và ghi đích bình thường. `false` đã trả 1, nhưng `tee` nhận một luồng rỗng và hoàn thành công việc của nó thành công.

Cặp ngoặc tròn tạo subshell để thay đổi tùy chọn chỉ có hiệu lực trong khối ví dụ. Nó không sửa tùy chọn của Bash bên ngoài sau khi khối kết thúc.

Đây là lý do dòng sau có thể đưa ra thông báo sai ý định:

```bash
(
    set +o pipefail
    false | tee "$lab_pipe_dir/masked.log" &&
      printf '%s\n' 'Thong bao nay chi phan anh status cua pipeline'
)
```

Bash làm đúng quy tắc, nhưng người viết có thể đã nhầm trạng thái của `tee` với trạng thái của cả quá trình thu thập dữ liệu.

### Bật pipefail trong phạm vi cần thiết

```bash
(
    set -o pipefail
    false | tee "$lab_pipe_dir/empty-pipefail.log"
    lab_rc=$?
    printf 'pipeline status=%s\n' "$lab_rc"
)
```

Lần này kết quả là 1. Khi bật `pipefail`, pipeline trả 0 nếu mọi chặng trả 0; nếu có chặng khác 0, nó trả mã khác 0 của **chặng nằm xa nhất về bên phải trong những chặng thất bại**.

| Mã từng chặng, từ trái sang phải | Khi tắt pipefail | Khi bật pipefail |
| --- | --- | --- |
| `0, 0, 0` | 0 | 0 |
| `7, 0, 0` | 0 | 7 |
| `7, 0, 3` | 3 | 3 |

“Xa nhất về bên phải” không có nghĩa chặng thất bại đầu tiên theo thời gian. `pipefail` cũng không tự hủy các tác dụng đã xảy ra, không đảm bảo dừng các chặng khác ngay lập tức và không tự xóa tệp báo cáo dở dang.

`set -e` là cơ chế riêng, có những ngữ cảnh ngoại lệ. Bài này kiểm tra trạng thái tường minh thay vì coi một dòng cấu hình shell là lời đảm bảo cho toàn bộ xử lý lỗi.

### Khi cần xem mã của từng chặng

Bash có mảng `PIPESTATUS`:

```bash
false | true | true
lab_stage_status=("${PIPESTATUS[@]}")
printf 'stage status: %s\n' "${lab_stage_status[*]}"
```

Kết quả lưu là `1 0 0`. Phải sao chép mảng **ngay sau pipeline**, trước các lệnh khác. Sau phép gán, dùng bản sao `lab_stage_status`; không mong `PIPESTATUS` còn giữ nguyên mã của chuỗi trước đó.

Nếu cần đồng thời điều tra nhiều thông tin, hãy thiết kế bước lưu trạng thái rõ ràng. Đừng in `$?` bằng một lệnh rồi mới đọc `PIPESTATUS` và tưởng hai lần đọc vẫn nói về cùng pipeline. Quy tắc mảng được mô tả trong [trang hướng dẫn Bash](https://www.man7.org/linux/man-pages/man1/bash.1.html).

## 9. Toán tử &&: chạy tiếp khi điều kiện thành công

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" > "$lab_pipe_dir/selected.log" &&
  printf '%s\n' 'Da chon duoc it nhat mot dong ERROR'
```

Thông báo chỉ được in khi `grep` trả 0. Nếu `grep` trả 1 vì không có dòng khớp, hoặc trả mã lỗi, thông báo bị bỏ qua.

Trong công việc có bước tạo thư mục rồi mới ghi dữ liệu, `&&` cũng giúp ràng buộc thứ tự:

```bash
mkdir -p -- "$lab_pipe_dir/reports" &&
  printf '%s\n' 'bao cao lab' > "$lab_pipe_dir/reports/note.txt"
```

Tuy nhiên, `&&` chỉ nhìn exit status; nó không tự xác minh báo cáo có đúng nội dung nghiệp vụ hay không. Nếu lệnh đầu thuộc một pipeline, quy tắc mặc định hoặc `pipefail` sẽ quyết định mã dùng để xét điều kiện.

So sánh với:

```bash
false; printf '%s\n' 'Van chay sau dau cham phay'
```

Dấu `;` không tạo ràng buộc thành công. Không dùng nó giữa các bước phụ thuộc nhau chỉ để tiết kiệm một dòng.

## 10. Toán tử ||: chạy nhánh thay thế khi trạng thái khác 0

```bash
false || printf '%s\n' 'Nhanh thay the duoc chay'
true || printf '%s\n' 'Dong nay khong duoc chay'
```

`||` hữu ích cho thông báo lỗi hoặc cách xử lý thay thế, nhưng phải giữ đúng ý nghĩa trạng thái. Ví dụ:

```bash
grep '^CRITICAL ' "$lab_pipe_dir/events.log" > /dev/null ||
  printf '%s\n' 'Khong khop hoac co loi doc du lieu'
```

Với dữ liệu mẫu không có CRITICAL, thông báo là do mã 1. Nếu tệp không đọc được, nhánh đó cũng chạy. Vì vậy không được tùy tiện đổi thông báo thành “hệ thống không có lỗi nghiêm trọng” mà chưa phân biệt hai tình huống.

Khi cần phân loại, dùng cấu trúc tường minh:

```bash
if grep '^CRITICAL ' "$lab_pipe_dir/events.log" > /dev/null; then
    printf '%s\n' 'Co dong CRITICAL'
else
    lab_rc=$?
    case "$lab_rc" in
        1) printf '%s\n' 'Khong co dong CRITICAL trong tep mau' ;;
        *) printf 'Khong kiem tra duoc log, status=%s\n' "$lab_rc" >&2 ;;
    esac
fi
```

Ví dụ không dùng `-q`, để tránh mang quy tắc dừng sớm của chế độ đó vào phần phân loại này. Nó chỉ kiểm tra log mẫu, không suy ra sức khỏe của toàn máy Ubuntu.

Một nhánh xử lý cuối trả 0 có thể làm cả danh sách lệnh trả 0. Trong script tự động hóa, nếu muốn báo thất bại cho bên gọi, cần giữ mã và kết thúc script hoặc trả khỏi hàm bằng mã phù hợp; chỉ in một câu có chữ “lỗi” chưa thực hiện điều đó.

## 11. Đừng xem A && B || C là if/else tổng quát

Xét:

```bash
true && false || printf '%s\n' 'C van chay'
```

A thành công nên B chạy. B thất bại, do đó C cũng chạy. C không chỉ phụ thuộc A thất bại.

Nếu ý định là “A đúng thì chạy B, A sai thì chạy C”, hãy viết:

```bash
if true; then
    false
else
    printf '%s\n' 'Nhanh else'
fi
```

Ở ví dụ này, nhánh `else` không chạy dù lệnh `false` bên trong nhánh `then` trả 1. Việc xử lý lỗi của B, nếu cần, phải được viết rõ theo mục đích.

Trong danh sách lệnh của Bash, `&&` và `||` có cùng mức ưu tiên, kết hợp từ trái sang phải. Ví dụ:

```bash
true || printf '%s\n' 'A' && printf '%s\n' 'B'
```

Kết quả là `B`. Có thể đọc cấu trúc điều khiển như `(true || A) && B`, chứ không áp thứ tự ưu tiên của một ngôn ngữ lập trình khác vào đây. Các quy tắc này được nêu trong [Bash manual về danh sách lệnh](https://www.gnu.org/software/bash/manual/html_node/Lists.html).

Khi chuỗi bắt đầu có nhiều nhánh, dùng `if` hoặc nhóm lệnh để người đọc thấy điều kiện. Mục tiêu là thể hiện quan hệ phụ thuộc, không phải nhồi nhiều thao tác nhất vào một dòng.

## 12. Nhóm lệnh và phạm vi thực thi

### Dùng ngoặc nhọn để gom nhiều lệnh

```bash
{
    printf '%s\n' '=== bat dau ==='
    printf '%s\n' 'bao cao mo phong'
    printf '%s\n' '=== ket thuc ==='
} | tee "$lab_pipe_dir/group.log"
```

Cả nhóm có chung stdout đi vào `tee`. Khi viết trên một dòng, cần dấu phân tách trước ngoặc đóng, như `{ printf '%s\n' 'lab'; }`.

Bản thân nhóm `{ ...; }` không yêu cầu tạo subshell như `( ... )`. Tuy nhiên, **khi nhóm là một thành phần pipeline**, quy tắc thực thi pipeline vẫn áp dụng. Không suy rằng một phép gán trong nhóm phía trái pipe sẽ cập nhật Bash bên ngoài.

Mã của một nhóm lệnh thông thường là mã của lệnh cuối được thực hiện trong nhóm. Nếu một bước trước thất bại nhưng lệnh in thông báo cuối trả 0, mã nhóm có thể che lỗi đó. Hãy dùng điều kiện trong nhóm khi các bước có quan hệ phụ thuộc.

### Dùng ngoặc tròn để giới hạn thay đổi

```bash
(
    cd -- "$lab_pipe_dir" &&
      printf 'Dang xem lab tai: %s\n' "$PWD"
)
```

Thay đổi thư mục chỉ có hiệu lực trong subshell. Khi kết thúc, thư mục hiện tại của shell ngoài giữ như trước. Đây cũng là cách bài giới hạn ảnh hưởng của `set -o pipefail` trong các ví dụ.

### Biến gán trong pipeline có thể không tồn tại ở shell ngoài

```bash
lab_value='ban-dau'
printf '%s\n' 'gia-tri-moi' | read -r lab_value
printf '%s\n' "$lab_value"
```

Trong Bash tương tác thông thường, chặng `read` chạy trong môi trường riêng, nên dòng cuối vẫn in `ban-dau`. Bash có ngoại lệ liên quan `lastpipe` và job control; không xây một ví dụ quản trị dựa trên giả định biến trong pipeline luôn tồn tại ở shell cha.

Nếu cần giữ một giá trị đơn trong shell hiện tại, một lựa chọn là command substitution:

```bash
lab_value=$(printf '%s' 'gia-tri-moi')
printf '%s\n' "$lab_value"
```

Đây không phải cách chuyên chở mọi dữ liệu: command substitution loại newline cuối, và biến shell không phù hợp cho byte NUL. Chọn cơ chế theo dạng dữ liệu cần giữ.

## 13. Những hành vi dễ gây nhầm khi pipeline dài

### Pipe không phải kho lưu vô hạn

Các chặng chạy đồng thời và pipe có bộ đệm hữu hạn. Nếu phía sau xử lý chậm, phía trước có thể phải chờ. Một số chương trình cũng thay đổi cách đệm stdout khi đầu ra không còn là terminal, khiến người dùng thấy dữ liệu xuất hiện theo đợt.

Không kết luận “lệnh đã treo” chỉ vì chưa có dòng mới, cũng không thêm vô hạn các tầng `tee` để chữa vấn đề chưa được xác định. Kiểm tra lệnh nào đang tạo dữ liệu, lệnh nào cần chờ đủ đầu vào và lệnh nào đang đọc chậm.

### Chặng đọc dừng sớm có thể làm phía trước nhận SIGPIPE

Các công cụ như `head` hoặc một số chế độ tìm kiếm có thể ngừng đọc trước khi nhà sản xuất ghi hết. Khi không còn phía đọc, lệnh phía trước có thể nhận tín hiệu SIGPIPE. Với `pipefail`, điều đó có thể làm pipeline trả khác 0 dù mục đích chỉ là lấy vài dòng đầu đã đạt.

Không áp quy tắc “mọi mã khác 0 đều là lỗi nghiệp vụ” mà bỏ qua thiết kế của pipeline. GNU `tee` có các lựa chọn như `-p` cho một số tình huống đầu ra pipe đóng sớm; chỉ dùng khi đã hiểu chính sách xử lý lỗi mong muốn, không thêm như một cách tắt mọi cảnh báo.

### Pipe không nâng quyền ghi tệp

Redirection do shell thiết lập; `tee` là chương trình riêng mở các tệp đích của nó. Vì thế thêm `sudo` vào một lệnh ở đầu không tự làm mọi redirection hoặc mọi chặng sau chạy với quyền cao hơn. Trong cấu hình thực tế cần xác định chính xác tiến trình nào mở tệp và quyền nào được dùng. Bài này chỉ ghi trong thư mục tạm nên không cần thử quyền cao trên `/etc`.

## 14. Ghép thành một báo cáo có kiểm tra trạng thái

Với dữ liệu mẫu đã chuẩn bị và giả định các lệnh có sẵn, chạy:

```bash
(
    set -o pipefail

    if grep '^ERROR ' "$lab_pipe_dir/events.log" |
        cut -d ' ' -f 2 |
        LC_ALL=C sort |
        uniq -c |
        LC_ALL=C sort -k1,1nr -k2,2 |
        tee "$lab_pipe_dir/error-summary.txt"
    then
        printf 'Da hoan thanh pipeline, tep: %s\n' \
          "$lab_pipe_dir/error-summary.txt"
    else
        lab_rc=$?
        printf 'Pipeline khong thanh cong, status=%s\n' "$lab_rc" >&2
        exit "$lab_rc"
    fi
)
```

Kết quả thống kê là 2 cho `network`, 1 cho `disk`. `tee` vừa lưu bảng vừa đưa bảng ra terminal; thông báo sau đó chỉ in khi pipeline trả 0 theo `pipefail`.

Khối dùng `exit` bên trong subshell: mã được trả ra cho shell gọi mà không chủ ý đóng phiên Bash bên ngoài. Muốn tiếp tục xử lý theo mã đó, lưu `$?` ngay sau cả khối.

Ở dữ liệu này đã biết có ERROR. Nếu đổi đầu vào thành log không có dòng ERROR, `grep` trả 1 và khối đi vào nhánh khác 0. Với ứng dụng xem “không có lỗi” là kết quả hợp lệ, phải thiết kế cách xử lý trường hợp đó riêng; không chèn `|| true` vào cuối để xóa dấu hiệu của cả lỗi đọc tệp hoặc lỗi ghi báo cáo.

Tệp `error-summary.txt` có thể đã được tạo hoặc ghi một phần ngay cả khi pipeline thất bại. Sự tồn tại của tệp không thay thế kiểm tra exit status và không bảo đảm kết quả đầy đủ.

## 15. Bài thực hành

### Đề bài

Dùng cùng thư mục lab và tệp `events.log` đã cho. Không thay bằng log hệ thống đang có dữ liệu thay đổi liên tục.

1. Viết pipeline chọn các dòng WARN và đếm chúng. Dự đoán số trước khi chạy.
2. Chọn các dòng ERROR, lưu vào `errors-copy.txt` và đồng thời đếm số dòng trên terminal bằng một pipeline.
3. Dự đoán mã của `false | true` khi `pipefail` tắt và bật. Dùng subshell để hai lần thử không đổi tùy chọn của shell ngoài.
4. Giải thích các dòng nào xuất hiện từ `false && printf 'A\n' || printf 'B\n'` và `true && false || printf 'C\n'`.
5. Dùng hàm `lab_emit` tạo log chỉ stdout, rồi tạo log gộp stdout với stderr. Giải thích vì sao nhìn terminal chưa đủ biết tệp chứa gì.
6. Một đồng nghiệp dùng `collector | tee report.txt && printf 'OK\n'`. Nêu hai câu hỏi cần trả lời trước khi tin rằng `collector` đã thành công.

### Hướng đối chiếu

**Câu 1:**

```bash
grep '^WARN ' "$lab_pipe_dir/events.log" | wc -l
```

Kết quả là 2. Phép đếm đúng nhờ dữ liệu đã xác định và mỗi bản ghi có newline kết thúc.

**Câu 2:**

```bash
grep '^ERROR ' "$lab_pipe_dir/events.log" |
  tee "$lab_pipe_dir/errors-copy.txt" |
  wc -l
```

Terminal hiện 3; tệp có ba dòng ERROR. Đầu ra của `tee` đã đi cho `wc`, nên terminal không đồng thời nhận ba dòng thô qua stdout này.

**Câu 3:** Mã lần lượt là 0 và 1. Kiểm tra bằng `$?` ngay sau pipeline; nếu muốn xem mã từng chặng thì lưu `PIPESTATUS` ngay, tránh một lệnh in xen giữa.

**Câu 4:** Chuỗi đầu in B. Chuỗi sau in C vì lệnh `false` ở giữa thất bại, dù lệnh `true` ban đầu thành công. Đây là lý do không dùng mẫu đó như if/else tổng quát.

**Câu 5:** Pipeline với `lab_emit | tee ...` không chép stderr vào tệp. `lab_emit 2>&1 | tee ...` mới đưa cả hai luồng vào stdin của `tee`. Dòng chẩn đoán vẫn có thể hiện trên terminal ở trường hợp đầu qua một đường khác.

**Câu 6:** Cần biết pipeline đang dùng chính sách exit status nào, và `tee` có ghi được các đích của nó hay không. Sau đó vẫn phải hiểu mã trả về và tiêu chí dữ liệu đầy đủ của `collector`; trạng thái thành công của một phép chép không chứng minh nguồn đã thu thập đúng dữ liệu.

## 16. Tự kiểm tra trước khi dùng trong quản trị Linux

Trước một pipeline quan trọng, hãy mô tả được từng chặng nhận dữ liệu ở đâu, gửi stdout và stderr đi đâu, rồi chỉ ra mã nào quyết định chạy bước tiếp theo. Dùng dữ liệu nhỏ có kết quả biết trước để xác nhận định dạng và số lượng bản ghi.

Khi thêm `tee`, chọn rõ ghi đè hay nối thêm, đích nào sẽ nhận dữ liệu, và cách nhận biết lỗi ghi. Khi thêm `&&` hoặc `||`, xem đó là điều khiển dựa trên exit status, không phải một kết luận tự động về sức khỏe của Ubuntu hay tính đúng của báo cáo.

Các kỹ năng này được dùng lại khi phân tích log, lưu kết quả chẩn đoán nhân Linux, tổng hợp danh sách gói hoặc chuẩn bị báo cáo trước thay đổi hệ thống. Một chuỗi lệnh dễ tin cậy bắt đầu từ luồng dữ liệu rõ ràng và điều kiện thành công được định nghĩa đúng.