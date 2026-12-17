# Xử lý lỗi, pipefail và các giới hạn của set -e

Một script Bash có thể in ra con số rồi kết thúc với mã `0`, dù lệnh tạo dữ liệu ở đầu pipeline đã thất bại. Ngược lại, một công cụ có thể trả mã `1` để báo “không có dòng phù hợp”, trong khi đó là một kết quả bình thường mà chương trình cần xử lý. Xử lý lỗi bắt đầu bằng việc hiểu trạng thái của từng thao tác, không chỉ thêm một dòng tùy chọn ở đầu tệp.

`pipefail` thay đổi cách tính trạng thái của pipeline. `set -e` yêu cầu shell thoát trong một số ngữ cảnh có trạng thái không thành công. Chúng có ích, nhưng không tự định nghĩa thế nào là lỗi nghiệp vụ, không tự phục hồi dữ liệu và không thay thế việc kiểm tra các bước quan trọng.

Bài học dùng Bash trên Ubuntu. Các ví dụ chỉ tạo dữ liệu thực hành, in kết quả và chủ động tạo trạng thái không thành công bằng `false`. Những phần thay đổi tùy chọn được thực hiện trong subshell hoặc một Bash con, không yêu cầu đổi tùy chọn của phiên tương tác đang dùng. Không cần `sudo` hoặc thay đổi cấu hình hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt mã thoát, stdout và stderr khi đánh giá kết quả.
- Lưu trạng thái đúng thời điểm và không làm mất mã cần xử lý.
- Giải thích mã pipeline khi có hoặc không có `pipefail`.
- Lấy trạng thái từng thành phần qua `PIPESTATUS`.
- Nhận biết các ngữ cảnh mà `set -e` không tự dừng như trực giác đơn giản.
- Xử lý một hàm hoặc command substitution bằng kiểm tra tường minh.
- Phân biệt kết quả không có dữ liệu với lỗi đọc dữ liệu trong script.

## 1. Xác định hợp đồng của lệnh trước khi xử lý lỗi

Một lệnh có các kênh riêng:

| Kênh | Thông tin có thể nhận được |
|---|---|
| stdout | Dữ liệu kết quả hoặc nội dung do chương trình chủ động in |
| stderr | Chẩn đoán, cảnh báo hoặc lỗi theo thiết kế chương trình |
| Mã thoát | Trạng thái hoàn tất để shell và bên gọi xử lý |

Một lệnh in dữ liệu không chứng minh toàn bộ thao tác thành công. Một lệnh không in gì cũng có thể thành công. Khi có lỗi giữa chừng, một phần dữ liệu có thể đã được ghi ra stdout trước khi chương trình trả mã khác `0`.

Đối với shell, mã `0` là thành công, mã khác `0` là trạng thái không thành công dùng cho điều kiện. Nhưng ý nghĩa chi tiết phụ thuộc công cụ:

- `grep` thông thường trả `0` khi có dòng được chọn, `1` khi không có dòng được chọn và `2` khi có lỗi theo quy ước GNU grep.
- `diff` thông thường trả `1` khi có khác biệt; đó có thể chính là dữ kiện bạn muốn biết.
- Một script của bạn có thể chọn `2` cho sai cách dùng và `1` cho lỗi tác vụ, nhưng cần ghi rõ quy ước.

Không gom mọi mã khác `0` thành cùng một câu “hệ thống bị lỗi”. Trước hết hỏi: đây là một kết quả điều kiện đã dự tính hay là thao tác không hoàn tất? Quy ước `grep` và các ngoại lệ tùy chọn được mô tả trong [GNU grep, phần Exit Status](https://www.gnu.org/s/grep/manual/grep.pdf#page=15).

### Một lỗi cần có quyết định tiếp theo

Với từng bước quan trọng, chọn một trong các hành vi phù hợp: dừng chương trình, bỏ qua đúng mục bị lỗi nhưng giữ trạng thái tổng, dùng phương án dự phòng đã được định nghĩa hoặc coi một kết quả nhất định là bình thường.

Dòng `lenh || true` biến mọi trạng thái khác `0` của `lenh` thành thành công của danh sách. Nó không phân biệt “không tìm thấy dòng” với “không mở được tệp”. Chỉ dùng khi thực sự chấp nhận mọi trường hợp không thành công đó; không thêm như cách làm thông báo lỗi biến mất.

## 2. Kiểm tra trực tiếp và giữ mã trước khi in thông báo

Dạng điều khiển rõ ràng:

```bash
if lenh_can_kiem_tra; then
    printf '%s\n' 'Buoc nay thanh cong'
else
    ma_lenh=$?
    printf 'Buoc nay khong thanh cong, ma = %d\n' "$ma_lenh" >&2
fi
```

Tên `lenh_can_kiem_tra` là chỗ minh họa, không phải một tiện ích có sẵn. Điểm chính là lưu `$?` ngay khi vào nhánh `else`, trước khi một lệnh mới ghi đè trạng thái cần đọc.

Không làm theo thứ tự:

```bash
false
printf '%s\n' 'Da chay xong'
ma_lenh=$?
```

`ma_lenh` lúc này phản ánh `printf`, không còn phản ánh `false`. Nếu `printf` thành công, thông tin lỗi trước đó đã bị che.

### 2.1. Dấu ! đã đảo trạng thái

```bash
if ! false; then
    printf 'Trang thai sau phep dao: %d\n' "$?"
fi
```

Nhánh này chạy và trạng thái được quan sát tại vị trí đó là của điều kiện đã đảo, tức thành công, không phải mã `1` ban đầu của `false`. Nếu cần giữ mã gốc, dùng `if lenh; then ... else ma=$?; ... fi`.

Không suy từ khả năng dùng `!` cho kiểm tra boolean rằng nó thích hợp để vừa đảo vừa truy nguyên mã lỗi trong cùng một bước.

### 2.2. Khai báo local cũng có trạng thái riêng

Trong hàm, tránh gộp việc thu dữ liệu cần kiểm tra với khai báo:

```bash
local ket_qua=$(lenh_tao_du_lieu)
```

Trạng thái cuối có thể là của builtin `local`. Tách hai thao tác:

```bash
local ket_qua
local ma_tao

if ket_qua=$(lenh_tao_du_lieu); then
    printf '%s\n' "$ket_qua"
else
    ma_tao=$?
    printf 'Khong tao duoc du lieu, ma = %d\n' "$ma_tao" >&2
    return "$ma_tao"
fi
```

Khối này là mẫu cho thân hàm, với tên lệnh phải được thay theo tác vụ. Một phép gán chỉ có command substitution có thể cung cấp trạng thái cần kiểm tra; một builtin khai báo ở ngoài lại thêm một lớp trạng thái khác.

## 3. Pipeline không có pipefail có thể che lỗi ở đầu

Một pipeline gồm nhiều lệnh:

```text
A | B | C
```

Theo chế độ Bash thông thường khi `pipefail` tắt, trạng thái chung lấy từ lệnh cuối C. Nếu A đọc nguồn thất bại nhưng C nhận đầu vào rỗng và xử lý bình thường, pipeline có thể trả `0`.

Ví dụ không đọc hoặc ghi dữ liệu thật:

```bash
(
    set +e
    set +o pipefail
    false | true
    ma_pipeline=$?
    printf 'Ma pipeline khong pipefail: %d\n' "$ma_pipeline"
)
```

Kết quả là `0`. Lệnh cuối `true` thành công; việc `false` bên trái không thành công không làm mã chung thay đổi trong chế độ này.

Một biểu hiện tương tự có thể xảy ra ở pipeline đọc dữ liệu rồi đếm: đầu vào không mở được nhưng `wc -l` phía sau vẫn in `0`. Con số ấy không tự chứng minh không có sự kiện; có thể dữ liệu đã không được cung cấp.

`set +e` trong khối giúp các phép quan sát không tự dừng trước khi đọc trạng thái. `set +o pipefail` nêu rõ chế độ cho ví dụ. Cặp ngoặc tròn giới hạn các thay đổi tùy chọn ở subshell.

## 4. pipefail thay quy tắc tính trạng thái, không tự xử lý lỗi

Bật bằng:

```bash
set -o pipefail
```

Khi đó:

- Nếu mọi thành phần trả `0`, pipeline trả `0`.
- Nếu có thành phần khác `0`, pipeline lấy mã khác `0` nằm ngoài cùng bên phải theo vị trí lệnh trong pipeline.

Đó không nhất thiết là lỗi xuất hiện đầu tiên theo thời gian, không phải tổng số lỗi và không phải mã của lệnh thất bại “nghiêm trọng nhất”. Quy tắc được mô tả trong [Bash Reference Manual, phần Pipelines](https://www.gnu.org/software/bash/manual/bash.pdf#page=16).

Ví dụ:

```bash
(
    set +e
    set -o pipefail
    (exit 3) | (exit 7) | true
    ma_pipeline=$?
    printf 'Ma pipeline co pipefail: %d\n' "$ma_pipeline"
)
```

Kết quả là `7`: thành phần giữa là mã khác `0` ở vị trí ngoài cùng bên phải, dù lệnh cuối trả `0`. Các `exit` nằm trong subshell thành phần, không đóng phiên terminal đang dùng.

### pipefail không tự dừng script

Nếu chỉ bật `pipefail` nhưng không có cơ chế chọn nhánh hoặc dừng, lệnh sau pipeline vẫn có thể tiếp tục. Cách xử lý rõ ràng:

```bash
(
    set -o pipefail

    if false | true; then
        printf '%s\n' 'Pipeline thanh cong'
    else
        ma_pipeline=$?
        printf 'Pipeline khong thanh cong, ma = %d\n' "$ma_pipeline" >&2
    fi
)
```

Bạn đã chọn rõ pipeline nào cần được kiểm tra và xử lý thế nào. `pipefail` chỉ giúp trạng thái tổng phản ánh nhiều thành phần hơn.

Nó không hoàn tác các tệp đã được ghi, không thu hồi dữ liệu stdout đã đi tới bước sau, không bảo đảm mọi tiến trình khác dừng ngay khi một tiến trình lỗi và không làm cả chuỗi trở thành một giao dịch nguyên tử.

## 5. Dùng PIPESTATUS để xem từng thành phần

Bash cung cấp mảng `PIPESTATUS`, giữ các trạng thái của pipeline tiền cảnh vừa thực hiện theo thứ tự từ trái sang phải. Các chỉ số bắt đầu từ `0`.

```bash
(
    set +e
    set -o pipefail

    (exit 3) | (exit 7) | true
    anh_trang_thai=( "$?" "${PIPESTATUS[@]}" )

    printf 'Ma chung: %d\n' "${anh_trang_thai[0]}"
    printf 'Thanh phan A: %d\n' "${anh_trang_thai[1]}"
    printf 'Thanh phan B: %d\n' "${anh_trang_thai[2]}"
    printf 'Thanh phan C: %d\n' "${anh_trang_thai[3]}"
)
```

Kết quả phải có mã chung `7`, ba thành phần lần lượt `3`, `7`, `0`. Phép gán array duy nhất chụp cả `$?` và `PIPESTATUS` trước khi thực hiện lệnh mới có thể thay các giá trị ấy.

Không viết `ma_chung=$?` rồi mới đến một lệnh khác để đọc `PIPESTATUS`: bản thân phép gán trước đó cũng là một lệnh đơn và có thể cập nhật thông tin pipeline vừa thực hiện. Tương tự, một `printf` chèn giữa sẽ làm mất bộ trạng thái muốn xem.

Nếu `set -e` đang có hiệu lực và pipeline không thành công ở ngữ cảnh khiến shell thoát ngay, bạn sẽ không đến được dòng chụp phía sau. Khi cần phân tích, đặt pipeline vào một cấu trúc kiểm tra có chủ đích hoặc một phạm vi quan sát không tự thoát như ví dụ này. `PIPESTATUS` là khả năng Bash; tra [bash(1), phần Shell Variables](https://man7.org/linux/man-pages/man1/bash.1.html) khi áp dụng vào phiên bản đang dùng.

### Pipeline dừng đọc sớm có thể tạo trạng thái SIGPIPE

Một công cụ như `head` hoặc một chế độ kiểm tra tìm kiếm có thể dừng đọc khi đã đủ dữ liệu. Nếu tiến trình phía trước tiếp tục ghi vào pipe không còn đầu đọc, nó có thể nhận SIGPIPE hoặc lỗi ghi tương ứng.

Khi bật `pipefail`, trường hợp đó có thể khiến pipeline trả mã khác `0`, dù phía đọc đã tìm được dữ liệu nó cần. Việc có phát sinh lỗi hay không còn phụ thuộc dữ liệu, lượng đệm và thời điểm thực thi; không dự đoán một mã cố định cho mọi pipeline nhỏ.

Không che mọi trường hợp bằng `|| true`. Hãy xác định giao diện pipeline: tác vụ cần đọc toàn bộ để xác nhận hoàn tất hay chủ động chỉ cần một phần? Nếu công cụ có thể đọc trực tiếp tệp và giới hạn kết quả, cân nhắc tránh một tiến trình tạo dữ liệu không cần thiết. Cơ chế đầu đọc đóng và SIGPIPE được mô tả trong [Linux pipe(7)](https://www.man7.org/linux/man-pages/man7/pipe.7.html).

## 6. set -e có ích nhưng không có nghĩa dừng ở mọi lỗi

`set -e`, còn gọi là `set -o errexit`, làm shell thoát khi một trạng thái không thành công rơi vào những ngữ cảnh được quy tắc của tùy chọn này xử lý. Cần đọc cả trạng thái và vị trí cú pháp của lệnh.

Một ví dụ ở một Bash con:

```bash
bash <<'BASH'
set -e
printf '%s\n' 'before'
false
printf '%s\n' 'after'
BASH
ma_bash=$?
printf 'Ma Bash con: %d\n' "$ma_bash"
```

Trong phiên người gọi của bài không bật tự thoát vì ví dụ con, bạn thấy `before`, không thấy `after`, và Bash con trả `1`. `false` là lệnh đơn không nằm trong một ngữ cảnh miễn trừ của ví dụ.

Here-document có `'BASH'` để nội dung được đưa nguyên vào Bash con. Phần sau dấu kết thúc chạy ở shell người gọi. Nếu bạn đang thực hiện các ví dụ từ một script cha đã bật `-e`, chính trạng thái khác `0` của Bash con cũng cần được cha kiểm tra bằng cấu trúc phù hợp; bài giả định thao tác từ dấu nhắc Bash tương tác không bật `-e` ở cha.

### 6.1. Những ngữ cảnh thường không tự thoát

| Ngữ cảnh có trạng thái khác 0 | Cách hiểu cần nhớ |
|---|---|
| Điều kiện sau `if` hoặc `elif` | Trạng thái được dùng để chọn nhánh |
| Điều kiện của `while` hoặc `until` | Trạng thái điều khiển vòng lặp |
| Lệnh trong danh sách `&&` hoặc `||`, ngoại trừ lệnh cuối theo quy tắc áp dụng | Trạng thái tham gia quyết định có chạy lệnh kế tiếp không |
| Trạng thái bị đảo bởi `!` | Phép đảo được xét theo ngữ pháp tương ứng |
| Thành phần chưa phải lệnh cuối trong pipeline | Cần xét mã pipeline và trạng thái pipefail |

Đây là các dạng để nhận biết, không phải một thuật toán “mọi lệnh trong if đều được bỏ qua lỗi”. Ví dụ, một lệnh độc lập trong thân `then` vẫn có thể làm shell dừng nếu ngữ cảnh bao ngoài không làm `-e` bị bỏ qua.

Các ngoại lệ và ảnh hưởng lên hàm được định nghĩa trong [Bash builtins, phần set -e](https://manpages.debian.org/bookworm/bash/bash-builtins.7.en.html).

### 6.2. Không có dòng phù hợp có thể làm script dừng ngoài ý định

Với `grep`, mã `1` có thể là câu trả lời bình thường. Nếu dùng nó như một lệnh đơn dưới `set -e`, script có thể dừng trước khi in được báo cáo “không có lỗi”.

Đặt `grep` trong điều kiện cho phép chủ động phân loại mã: `0` có dữ liệu, `1` không khớp, các trạng thái lỗi khác cần báo. Đừng chỉ chuyển tất cả sang thành công vì muốn script tiếp tục.

Tương tự, `(( dem++ ))` trả trạng thái dựa trên giá trị biểu thức cũ. Khi `dem` bắt đầu là 0, biểu thức có thể có trạng thái `1` dù tác dụng tăng biến đã xảy ra. Dưới `-e` ở ngữ cảnh không được miễn, điều này có thể làm script dừng. Nếu chỉ cần cập nhật biến, phép gán `dem=$((dem + 1))` thường thể hiện ý định rõ hơn; vẫn phải hiểu trạng thái của cấu trúc đang dùng.

## 7. Hàm được gọi trong điều kiện là giới hạn quan trọng

Xem ví dụ trong một Bash con:

```bash
bash <<'BASH'
set -e

worker() {
    printf '%s\n' 'worker: before'
    false
    printf '%s\n' 'worker: after'
}

if worker; then
    printf '%s\n' 'caller: accepted'
else
    printf '%s\n' 'caller: rejected'
fi
BASH
```

Với quy tắc Bash này, các dòng `worker: before`, `worker: after` và `caller: accepted` đều được in khi các `printf` thành công. Hàm được gọi ở điều kiện của `if`, nơi trạng thái đang được kiểm tra; việc chỉ bật `-e` ở đầu không làm `false` bên trong tự chấm dứt thân hàm theo trực giác ban đầu. Lệnh `printf` cuối trả `0`, nên cả hàm có thể trông như thành công.

Thêm `set -e` bên trong chính hàm đó không phải cách bảo đảm thoát khỏi ngữ cảnh miễn trừ. Một hàm dùng lại cần chủ động bảo vệ thao tác bắt buộc:

```bash
worker_checked() {
    local worker_status

    if false; then
        printf '%s\n' 'Buoc bat buoc thanh cong'
    else
        worker_status=$?
        printf 'Buoc bat buoc that bai, ma = %d\n' "$worker_status" >&2
        return "$worker_status"
    fi

    printf '%s\n' 'Chi toi day neu buoc bat buoc thanh cong'
}
```

Trong ví dụ cơ chế, `false` biểu thị bước bắt buộc thất bại; phần dưới không chạy. Trong hàm thực tế, thay bằng thao tác cụ thể và đặt quy ước trạng thái được bên gọi hiểu.

Điểm thiết kế là hàm không được vô tình đổi nghĩa chỉ vì người gọi chuyển từ `worker` sang `if worker`. Thông tin bắt buộc phải được thể hiện trong luồng kiểm tra tường minh.

## 8. Command substitution, subshell và inherit_errexit

Để thu stdout, thường dùng:

```bash
ket_qua=$(lenh_tao_du_lieu)
```

Đó là một môi trường thực thi command substitution. Với Bash không ở POSIX mode và `inherit_errexit` tắt, `-e` thường bị tắt trong môi trường con này. Một lệnh thất bại sớm rồi một lệnh thành công về sau có thể làm toàn bộ substitution trả thành công.

Ví dụ nêu rõ chế độ để quan sát:

```bash
bash <<'BASH'
set +o posix
shopt -u inherit_errexit
set -e

ket_qua=$(false; printf '%s\n' 'continued')
printf 'Da thu: <%s>\n' "$ket_qua"
BASH
```

Trong điều kiện đó, bạn thấy `continued` được thu. Điều này không có nghĩa `set -e` không được bật ở shell cha; môi trường thực thi bên trong có quy tắc khác.

Bash có tùy chọn:

```bash
shopt -s inherit_errexit
```

Nó yêu cầu command substitution kế thừa `errexit`; POSIX mode cũng bật hành vi tương ứng. Xem [The Shopt Builtin, inherit_errexit](https://www.gnu.org/software/bash/manual/html_node/The-Shopt-Builtin.html).

Với cùng ví dụ nếu chủ động bật kế thừa, substitution không nằm ở ngữ cảnh miễn trừ và `false` làm môi trường ấy dừng, phép gán có thể trả lỗi và shell cha dưới `-e` cũng dừng. Tuy nhiên, điều này vẫn không xóa các ngoại lệ theo vị trí gọi: nếu đặt một hàm hoặc substitution trong điều kiện kiểm tra, phải xét lại ngữ cảnh.

Đừng khái quát rằng mọi subshell đều tắt `-e`. Khối `( ... )` thông thường và `$(...)` có quy tắc kế thừa cần được phân biệt. Để tránh phụ thuộc khó nhìn, xử lý các bước quan trọng bên trong hàm hoặc khối tạo dữ liệu và return trạng thái rõ.

Một lệnh ngoài như `printf '%s\n' "$(lenh)"` còn có thể che trạng thái của lệnh bên trong bởi trạng thái của `printf`. Nếu phải thu và kiểm tra, tách thành phép gán có điều kiện rồi mới in kết quả.

## 9. set -e không cung cấp rollback hoặc kiểm tra nghiệp vụ

Nếu script đã ghi một tệp rồi lệnh tiếp theo thất bại, `-e` có thể dừng nhưng không tự trả tệp về phiên bản trước. Dừng sớm và khôi phục dữ liệu là hai yêu cầu khác nhau.

Một chương trình con cũng có thể trả `0` dù dữ liệu không đáp ứng nghiệp vụ hoặc chỉ chứa một tập con đã chọn. Bash không hiểu “báo cáo phải có đủ mọi máy chủ” nếu bạn chưa kiểm tra điều kiện đó.

Những tùy chọn thường ghép với `-e` có mục tiêu riêng:

- `-u` báo lỗi cho một số lần khai triển biến chưa được gán; nó không xác nhận biến có giá trị hợp lệ hoặc khác rỗng.
- `pipefail` thay trạng thái pipeline; nó không tự xử lý mọi trạng thái không khớp của grep.
- `-E` ảnh hưởng kế thừa ERR trap, không làm ERR trap trở thành cơ chế bắt mọi trường hợp lỗi.

ERR trap có các ngoại lệ liên quan ngữ cảnh gần với quy tắc errexit. Nó có thể giúp chẩn đoán khi được thiết kế đúng, nhưng không phải khối `catch` tổng quát tự bắt mọi trạng thái khác `0`. Tham khảo [bash, phần trap và ERR](https://man.archlinux.org/man/bash.1).

Không cần chọn giữa “chỉ dùng tùy chọn” và “không dùng tùy chọn nào”. Chọn mặc định cho script theo yêu cầu, rồi vẫn định nghĩa rõ trạng thái của các bước có ý nghĩa nghiệp vụ và các tác vụ ghi dữ liệu. Các ví dụ thực hành dưới đây dùng kiểm tra tường minh để kết quả không phụ thuộc vào việc hy vọng `-e` sẽ dừng ở đúng nơi.

## 10. Thực hành: không khớp mẫu khác lỗi đọc nguồn

### 10.1. Dữ kiện và mục tiêu

Ta có hai tệp văn bản giả, mỗi dòng kết thúc bằng LF:

```text
events.txt:
INFO boot
ERROR disk
WARN retry
ERROR disk; ERROR retry

clean.txt:
INFO ready
INFO done
```

Định nghĩa của báo cáo: **đếm số dòng chứa chuỗi nguyên văn `ERROR`**, không đếm số lần chuỗi xuất hiện trong một dòng. Vì vậy, events.txt có 2 dòng phù hợp dù tổng chuỗi ERROR trong nội dung là 3; clean.txt có 0 dòng phù hợp.

Một kết quả 0 từ dữ liệu đọc thành công là thành công của báo cáo. Một đường dẫn không đọc được không được đổi thành báo cáo 0. Script chỉ nhận một đường dẫn, không sửa tệp nguồn.

### 10.2. Chuẩn bị

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    printf 'INFO boot\nERROR disk\nWARN retry\nERROR disk; ERROR retry\n' > "$thu_muc_lab/events.txt"
    printf 'INFO ready\nINFO done\n' > "$thu_muc_lab/clean.txt"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu chuẩn bị thành công và biến chứa đúng thư mục mới. Không tạo tệp `missing.txt`; tên vắng sẽ được dùng để quan sát lỗi.

### 10.3. Đề bài A: một số 0 có thể che lỗi pipeline

```bash
(
    set +e
    set +o pipefail
    grep -F -- 'ERROR' "$thu_muc_lab/missing.txt" | wc -l
    ma_pipeline=$?
    printf 'Ma khong pipefail: %d\n' "$ma_pipeline"
)
```

Trong điều kiện bình thường của ví dụ, grep báo lỗi nguồn trên stderr, `wc` nhận không có dòng và in `0`, còn mã pipeline là `0`. Không diễn giải số đó là kết quả đếm đã xác nhận.

Thử lại đúng dữ liệu vắng với pipefail:

```bash
(
    set +e
    set -o pipefail
    grep -F -- 'ERROR' "$thu_muc_lab/missing.txt" | wc -l
    ma_pipeline=$?
    printf 'Ma co pipefail: %d\n' "$ma_pipeline"
)
```

Lệnh cuối vẫn có thể in `0`, nhưng trạng thái chung phản ánh lỗi grep. Với GNU grep của ví dụ, mã thường là `2`. Dữ liệu đầu ra và trạng thái lỗi là hai thông tin cần đọc cùng nhau.

### 10.4. Đề bài B: không khớp không phải lỗi nguồn

```bash
(
    set +e
    set -o pipefail
    grep -F -- 'ERROR' "$thu_muc_lab/clean.txt" | wc -l
    ma_pipeline=$?
    printf 'Ma voi tep doc duoc nhung khong khop: %d\n' "$ma_pipeline"
)
```

Kết quả đếm là `0`, mã pipeline là `1` do grep không chọn dòng nào. Pipefail đang làm đúng chức năng tính trạng thái; chính script cần quyết định mã `1` đó có phải lỗi tác vụ hay là kết quả không có dữ liệu theo định nghĩa.

Thay vì gom mọi trường hợp bằng `|| true`, phần sau dùng `grep -c` trực tiếp để có thể kiểm tra trạng thái rõ ràng mà không cần thêm một pipeline chỉ để đếm.

### 10.5. Tạo script có hợp đồng lỗi rõ

```bash
cat > "$thu_muc_lab/count-errors.sh" <<'EOF'
#!/bin/bash

count_error_lines() {
    local ce_path
    local ce_count
    local ce_status

    if (( $# != 1 )); then
        printf '%s\n' 'count_error_lines: can dung mot duong dan.' >&2
        return 2
    fi

    ce_path=$1

    if [[ ! -f "$ce_path" || ! -r "$ce_path" ]]; then
        printf 'Khong xac nhan duoc tep thuong doc duoc: <%s>\n' "$ce_path" >&2
        return 1
    fi

    if ce_count=$(grep -cF -- 'ERROR' "$ce_path"); then
        printf '%s\n' "$ce_count"
        return 0
    else
        ce_status=$?

        if (( ce_status == 1 )); then
            printf '%s\n' '0'
            return 0
        fi

        printf 'Loi doc/loc du lieu, ma grep = %d: <%s>\n' "$ce_status" "$ce_path" >&2
        return 1
    fi
}

if (( $# != 1 )); then
    printf 'Cach dung: %s TEP\n' "$0" >&2
    exit 2
fi

if error_count=$(count_error_lines "$1"); then
    printf 'error_lines=%s\n' "$error_count"
    exit 0
else
    report_status=$?
    printf '%s\n' 'Khong tao bao cao thanh cong.' >&2
    exit "$report_status"
fi
EOF
```

`-cF` của grep kết hợp đếm dòng được chọn với tìm chuỗi cố định. Dấu phân cách `'EOF'` giữ các biến nguyên trong mã lúc tạo tệp.

Hàm phân loại mã grep trước khi chọn kết quả. Với mã `1`, nó chủ động chuyển thành dữ liệu `0` và trạng thái thành công vì hợp đồng báo cáo chấp nhận không có dòng ERROR. Với lỗi khác, dữ liệu thu được không được công bố như kết quả thành công.

Phép kiểm tra tệp trước khi đọc không bảo đảm nó không thay đổi sau đó. Vì vậy, script vẫn xử lý trạng thái grep thật. Không có `set -e` cũng không làm script này bỏ kiểm tra: các bước quyết định đã được viết rõ. Nếu một quy trình chọn bật thêm tùy chọn ở ngoài, hàm vẫn không trông chờ vào việc tự dừng ngầm.

### 10.6. Kiểm tra cú pháp và ba trường hợp

```bash
bash -n -- "$thu_muc_lab/count-errors.sh"
```

Chỉ chạy tiếp khi cú pháp đúng. Chạy từng ca rồi lưu mã ngay:

```bash
bash -- "$thu_muc_lab/count-errors.sh" "$thu_muc_lab/events.txt"
ma_script=$?
printf 'Ma events: %d\n' "$ma_script"

bash -- "$thu_muc_lab/count-errors.sh" "$thu_muc_lab/clean.txt"
ma_script=$?
printf 'Ma clean: %d\n' "$ma_script"

bash -- "$thu_muc_lab/count-errors.sh" "$thu_muc_lab/missing.txt"
ma_script=$?
printf 'Ma missing: %d\n' "$ma_script"
```

Dự đoán riêng stdout, stderr và trạng thái. Tên tệp vắng là dữ kiện của ca thử, không cần tạo nó để làm phép kiểm tra hết báo lỗi.

## 11. Phần tự đối chiếu

| Trường hợp | stdout chính | Trạng thái cần đọc |
|---|---|---|
| Pipeline đọc tên vắng, pipefail tắt | wc có thể in 0 | Pipeline 0 dù grep có lỗi |
| Pipeline đọc tên vắng, pipefail bật | wc vẫn có thể in 0 | Mã lỗi của grep, thường 2 trong ví dụ |
| Pipeline clean.txt, pipefail bật | wc in 0 | 1 do grep không khớp |
| Script events.txt | error_lines=2 | 0 |
| Script clean.txt | error_lines=0 | 0 |
| Script missing.txt | Không có báo cáo thành công | 1, kèm chẩn đoán stderr |

Nếu không truyền đúng một đối số, script trả `2`. Các mã `1` và `2` ở cấp báo cáo là quy ước của script; không đồng nhất chúng với mọi mã của công cụ con.

Những ví dụ về `-e` ở phần 6 và 7 tạo thêm sự đối chiếu: lệnh đơn `false` có thể làm Bash con dừng, trong khi cùng `false` nằm trong hàm được gọi làm điều kiện có thể bị lệnh cuối che trạng thái. Đây là lý do cần đọc ngữ cảnh gọi thay vì đếm số dòng `set -e` trong chương trình.

Không cần cố làm các thông báo lỗi hệ thống giống nguyên văn giữa mọi máy. Đọc đúng tác vụ, tên đường dẫn, trạng thái và việc báo cáo có được công bố hay không. Nếu nguồn hoặc công cụ khác điều kiện của bài, chẩn đoán khác cần được giữ lại để phân tích.

### Dọn dữ liệu đã tạo

Khi biến vẫn trỏ đúng thư mục lab:

```bash
rm -- "$thu_muc_lab/events.txt" "$thu_muc_lab/clean.txt" "$thu_muc_lab/count-errors.sh"
rmdir -- "$thu_muc_lab"
```

Bài không tạo `missing.txt`. Không cần xóa đệ quy; nếu thư mục còn dữ liệu bạn tạo thêm, kiểm tra các tên đó trước khi dọn.

## 12. Quy trình đọc một script có xử lý lỗi

Bắt đầu bằng các bước có thể thất bại và ảnh hưởng tới kết quả: mở nguồn, truyền dữ liệu, phân tích định dạng, ghi đầu ra và công bố kết quả. Với mỗi bước, kiểm tra nơi mã được đọc, liệu stdout một phần có thể bị hiểu là hoàn chỉnh và lỗi có được chuyển tới cấp điều phối hay không.

Khi thấy pipeline, xác định lệnh cuối, trạng thái pipefail và các thành phần có thể chủ động dừng đọc sớm. Khi thấy hàm, xem cả nơi gọi nó. Khi thấy `$(...)`, tách trạng thái phần tạo dữ liệu khỏi trạng thái lệnh ngoài và quyết định có chấp nhận dữ liệu khi phần tạo thất bại không.

Cuối cùng, phân biệt dừng sớm với phục hồi. Một script thực hiện tác vụ ghi cần kế hoạch bảo vệ hoặc khôi phục riêng nếu công việc không được phép để lại trạng thái dở dang. `set -e` và pipefail có thể hỗ trợ phát hiện một số lỗi, nhưng chính hợp đồng dữ liệu, các nhánh xử lý rõ ràng và kiểm chứng kết quả mới cho biết công việc quản trị Ubuntu đã hoàn tất theo yêu cầu hay chưa.
