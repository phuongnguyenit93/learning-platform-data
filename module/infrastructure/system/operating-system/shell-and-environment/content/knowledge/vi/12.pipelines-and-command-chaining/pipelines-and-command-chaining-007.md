# Trạng thái kết thúc của pipeline và tùy chọn pipefail

Một pipeline như `generate-report | filter | save` nhìn rất gọn: dữ liệu đi từ chương trình này sang chương trình khác mà không cần tạo file trung gian. Nhưng nếu `generate-report` thất bại, `filter` không nhận đủ dữ liệu và `save` vẫn trả thành công thì **pipeline có được coi là thành công không?** Theo hành vi mặc định của Bash, câu trả lời có thể là **có**, vì trạng thái kết thúc của pipeline thường đến từ **lệnh cuối**. Đó là lý do tùy chọn `pipefail` đặc biệt quan trọng trong script tự động hóa.

Bài này thuộc chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta sẽ tìm hiểu trạng thái kết thúc của pipeline, cách bật và kiểm tra `pipefail`, cách đọc `PIPESTATUS`, tác động của `&&`/`||` và `set -e`, các trường hợp `grep`, `head`, `tee` và tín hiệu SIGPIPE; đồng thời phân biệt hành vi của Bash, POSIX `sh`, PowerShell và Command Prompt để viết script **an toàn, dễ kiểm chứng** trong CI/CD.

> **Nguyên tắc:** Khi thành công của một công việc phụ thuộc vào **tất cả các bước** trong pipeline, đừng chỉ kiểm tra mã thoát mặc định của lệnh cuối. Hãy dùng cơ chế xác định thất bại của các thành phần và xử lý lỗi có chủ đích.

## 1. Pipeline là gì và mỗi bước có trạng thái riêng ra sao?

Trong shell Unix, ký hiệu `|` thường nối **stdout** của một lệnh vào **stdin** của lệnh kế tiếp:

```bash
printf 'apple\nbanana\navocado\n' | grep '^a' | sort
```

Kết quả:

```text
apple
avocado
```

Sơ đồ:

```text
printf              grep                 sort
  |                  |                     |
  +--- stdout ------>+--- stdout --------->+---> terminal
       stdin              stdin
    [exit ?]            [exit ?]           [exit ?]
```

Mỗi tiến trình/lệnh trong pipeline có thể có **mã thoát riêng**. Với Bash, mã thoát `0` thường biểu thị thành công, còn giá trị khác `0` thường biểu thị lỗi hoặc điều kiện cụ thể do chương trình định nghĩa.

Ví dụ `grep` có quy ước phổ biến:

- `0`: tìm thấy ít nhất một dòng khớp.
- `1`: không có dòng nào khớp (đôi khi là kết quả bình thường).
- `2` hoặc mã khác theo hệ/phiên bản: có lỗi xử lý.

Điều quan trọng là **mã khác 0 không luôn đồng nghĩa “hỏng hệ thống”**. Shell chỉ chuyển một giá trị trạng thái; script phải hiểu hợp đồng của chương trình phát ra nó.

### 1.1. Stderr không tự đi vào pipeline

```bash
bash -c '
  printf "apple\nbanana\n"
  printf "WARNING: sample diagnostic\n" >&2
' | grep apple
```

`grep` nhận stdout của Bash con, không nhận stderr theo mặc định. Dòng cảnh báo vẫn thường xuất hiện ở terminal. Ngược lại, nếu cố ý gộp stderr bằng `2>&1`, `grep` có thể đọc cả chẩn đoán như dữ liệu, nhưng **gộp luồng không thay đổi định nghĩa cơ bản của mã thoát pipeline**.

## 2. Mặc định Bash: trạng thái của pipeline là trạng thái lệnh cuối

Hãy chạy:

```bash
false | true
printf 'pipeline status: %s\n' "$?"
```

Trong Bash mặc định (không bật `pipefail`), trạng thái pipeline thường là `0` vì `true` cuối cùng thành công, mặc dù `false` đầu tiên đã thất bại.

Một ví dụ có thông báo:

```bash
bash -c 'printf "ERROR: source failed\n" >&2; exit 7' | cat
printf 'pipeline status: %s\n' "$?"
```

Kết quả minh họa:

```text
ERROR: source failed
pipeline status: 0
```

Giải thích:

1. Bash con bên trái in lỗi ra stderr và kết thúc với mã `7`.
2. `cat` bên phải chỉ đọc stdin, nhận EOF và thường kết thúc thành công.
3. Bash cha lấy trạng thái của **lệnh cuối** là `cat`, nên `$?` có thể bằng `0`.

**Không được kết luận** “nguồn dữ liệu đã thành công” chỉ từ `$?=0` của pipeline mặc định.

### 2.1. `$?` chỉ phản ánh trạng thái vừa hoàn thành

```bash
false | true
status=$?
printf 'saved status: %s\n' "$status"
```

Gán `status=$?` **ngay sau pipeline** để giữ trạng thái. Nếu bạn chạy một lệnh khác trước rồi mới đọc `$?`, bạn sẽ nhận trạng thái của lệnh mới, không còn của pipeline cần kiểm tra.

### 2.2. Ba lệnh có ba mã thoát khác nhau

Giả sử pipeline:

```text
command-A | command-B | command-C

A exit = 8
B exit = 3
C exit = 0
```

Bash mặc định trả trạng thái **0** cho cả pipeline vì lệnh C thành công. Điều đó là hợp lệ theo quy tắc mặc định, dù dữ liệu đưa đến C có thể chưa đủ hoặc không đúng.

## 3. `pipefail` trong Bash: phát hiện lỗi upstream

Bash hỗ trợ tùy chọn `pipefail`:

```bash
set -o pipefail
```

Khi `pipefail` bật, trạng thái pipeline là **trạng thái khác 0 của lệnh thất bại nằm xa nhất về bên phải**, hoặc `0` nếu mọi lệnh thành công.

Thử trong **subshell**, tránh làm thay đổi phiên tương tác hiện tại:

```bash
(
  set -o pipefail
  bash -c 'exit 7' | cat
  printf 'pipeline with pipefail: %s\n' "$?"
)
```

Nếu `cat` thành công, kết quả thường là `pipeline with pipefail: 7`.

Điểm then chốt: `pipefail` **không thay đổi số lệnh được chạy**, không gộp stderr, không tự thử lại tác vụ và không bảo đảm nội dung stdout chính xác. Nó **thay đổi cách shell tính mã thoát của cả pipeline**.

### 3.1. Vì sao là “lệnh thất bại bên phải nhất”?

Xét:

```bash
(
  set -o pipefail

  bash -c 'exit 7' | bash -c 'exit 4' | bash -c 'exit 0'
  printf 'pipeline status: %s\n' "$?"
)
```

Các mã lần lượt là `7`, `4` và `0`. `pipefail` chọn `4`, vì đây là trạng thái khác `0` của lệnh **bên phải nhất có lỗi**. Nó **không** chọn số lớn nhất, không cộng mã và cũng không luôn chọn mã của lệnh đầu tiên.

| Mã thoát từng thành phần (trái sang phải) | Bash mặc định | Bash có `pipefail` |
| --- | ---: | ---: |
| `0, 0` | 0 | 0 |
| `7, 0` | 0 | 7 |
| `0, 4` | 4 | 4 |
| `7, 4, 0` | 0 | 4 |
| `7, 4, 9` | 9 | 9 |
| `0, 0, 5` | 5 | 5 |

**Chú ý:** Quy tắc là **rightmost non-zero**, không phải “bất kỳ lỗi nào thì luôn trả 1”. Điều này hữu ích khi script cần log mã thực mà không làm mất tín hiệu lỗi.

## 4. Xem và điều chỉnh trạng thái `pipefail`

Trong Bash:

```bash
set -o | grep '^pipefail'
```

Kết quả thường có `pipefail off` hoặc `pipefail on`. Có thể dùng cách kiểm tra trực tiếp trạng thái tùy chọn:

```bash
if set -o | grep -q '^pipefail[[:space:]]*on$'; then
  printf 'pipefail is enabled\n'
else
  printf 'pipefail is not enabled\n'
fi
```

Cách in trạng thái dựa vào định dạng mô tả của `set -o` trong Bash; khi cần hành vi xác định, cách đơn giản là **tự thiết lập rõ tùy chọn** tại nơi script chạy thay vì parse đầu ra giao diện.

Bật:

```bash
set -o pipefail
```

Tắt:

```bash
set +o pipefail
```

Đặt trong subshell:

```bash
(
  set -o pipefail
  false | true
  printf 'inside status: %s\n' "$?"
)

false | true
printf 'outside status (assuming pipefail off): %s\n' "$?"
```

Khi phiên bên ngoài chưa bật `pipefail`, ví dụ cho thấy **tùy chọn của subshell không làm thay đổi shell cha**.

### 4.1. Tại sao nên thiết lập ở đầu script?

Script không tương tác có thể chạy dưới môi trường khác với terminal của bạn. Nếu muốn áp dụng `pipefail` một cách nhất quán, hãy **chỉ định Bash** và bật nó trong script:

```bash
#!/usr/bin/env bash
set -o pipefail

# Các pipeline phía sau sẽ dùng chính sách pipefail.
```

Dòng shebang `#!/usr/bin/env bash` tìm Bash qua môi trường; nó không khóa bản Bash cụ thể. Trong CI, hãy kiểm tra shell thật sự của runner và phiên bản cần hỗ trợ, thay vì chỉ dựa vào tên tệp `.sh`.

## 5. `PIPESTATUS`: xem mã thoát từng thành phần trong Bash

`pipefail` cho biết **một trạng thái tổng hợp**, nhưng đôi khi bạn cần biết **bước nào** thất bại. Bash cung cấp mảng đặc biệt `PIPESTATUS`: mỗi phần tử là mã thoát của một lệnh trong pipeline vừa hoàn thành, theo **thứ tự từ trái sang phải**.

Ví dụ:

```bash
bash -c 'exit 7' | bash -c 'exit 4' | bash -c 'exit 0'
codes=( "${PIPESTATUS[@]}" )

printf 'A=%s B=%s C=%s\n' "${codes[0]}" "${codes[1]}" "${codes[2]}"
```

Kết quả:

```text
A=7 B=4 C=0
```

Tập mã của `PIPESTATUS` giúp giải thích pipeline, bất kể `pipefail` đang bật hay tắt. Khi `pipefail` bật, trạng thái tổng hợp của pipeline này là `4`; khi tắt là `0`.

### 5.1. Phải lấy `PIPESTATUS` ngay sau pipeline

**Bẫy rất phổ biến:**

```bash
false | true
printf 'pipeline status: %s\n' "$?"
printf 'PIPESTATUS now: %s\n' "${PIPESTATUS[*]}"
```

`printf` đầu tiên là **một lệnh mới**, đã cập nhật `PIPESTATUS`. Vì vậy, `PIPESTATUS` được in ở dòng sau **không còn phản ánh pipeline `false | true`**.

Mẫu đúng:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )  # Sao chép ngay vào mảng riêng

printf 'left=%s right=%s\n' "${codes[0]}" "${codes[1]}"
```

Câu lệnh gán mảng cũng là một lệnh Bash, nhưng khi mở rộng `"${PIPESTATUS[@]}"`, nó đọc trạng thái của pipeline **trước** khi bản thân câu gán hoàn tất. Sau đó hãy sử dụng `codes` cho những phép kiểm tra tiếp theo.

### 5.2. Bắt mã tổng hợp và mã từng bước: chọn chiến lược rõ ràng

Nếu cần **trạng thái tổng hợp**, đọc `$?` ngay sau pipeline. Nếu cần **mã từng bước**, chụp `PIPESTATUS` ngay sau pipeline. Không chạy thêm lệnh giữa chúng.

Khi cần cả hai trong một script Bash đơn giản, có thể dùng `PIPESTATUS` làm nguồn dữ liệu và tự tính trạng thái theo quy tắc mong muốn:

```bash
bash -c 'exit 7' | bash -c 'exit 4' | bash -c 'exit 0'
codes=( "${PIPESTATUS[@]}" )

# Tính quy tắc pipefail thủ công: mã khác 0 ở xa nhất bên phải.
combined=0
for code in "${codes[@]}"; do
  if (( code != 0 )); then
    combined=$code
  fi
done

printf 'component codes: %s\n' "${codes[*]}"
printf 'pipefail-equivalent code: %s\n' "$combined"
```

Mục đích ví dụ là **hiểu quy tắc**, không khuyến khích tự viết lại `pipefail` thay vì dùng tính năng có sẵn. `PIPESTATUS` là **Bash-specific**; không dùng nó trong script `#!/bin/sh` như thể đó là biến POSIX.

### 5.3. Với stage là nhóm lệnh thì xem mã nào?

```bash
( printf 'data\n'; exit 6 ) | cat
codes=( "${PIPESTATUS[@]}" )
printf 'producer=%s consumer=%s\n' "${codes[0]}" "${codes[1]}"
```

Ở đây stage bên trái là **một nhóm/subshell**; `PIPESTATUS` thấy mã kết thúc của nhóm, **không** tự liệt kê mọi lệnh bên trong nhóm. Nếu cần chi tiết từng lệnh con, phải thiết kế logic log hoặc trạng thái riêng trong stage đó.

## 6. Toán tử `&&`, `||` dựa vào **trạng thái pipeline**

Bash dùng:

- `A && B`: chạy B khi A trả mã `0`.
- `A || B`: chạy B khi A trả mã khác `0`.
- `A; B`: chạy B sau A bất kể mã thoát của A, nếu shell vẫn tiếp tục.

Với pipeline ở vị trí A, **toán tử ghép lệnh đọc trạng thái của cả pipeline**, không tự nhìn thấy mọi stage.

```bash
# Giả sử chưa bật pipefail:
false | true && printf 'Next step runs\n'
```

Trong Bash mặc định, `true` cuối thành công, nên bước tiếp theo **vẫn chạy**.

Nếu bật `pipefail`:

```bash
(
  set -o pipefail
  false | true && printf 'Next step runs\n'
  printf 'This independent command still runs\n'
)
```

Lần này pipeline có trạng thái lỗi; lệnh ngay sau `&&` **không chạy**, nhưng câu `printf` độc lập bên dưới vẫn chạy (vì không dùng `set -e` ở đây).

### 6.1. Nhánh lỗi với `||`

```bash
(
  set -o pipefail
  false | true || printf 'Pipeline failed\n' >&2
)
```

Dòng chẩn đoán xuất hiện vì pipeline thất bại theo `pipefail`.

**Bẫy:** Nếu cần giữ mã lỗi gốc, đừng chỉ làm:

```bash
# Không giữ được mã lỗi làm trạng thái cuối của cả chuỗi:
# failing-pipeline || printf 'ERROR\n' >&2
```

`printf` có thể thành công, khiến trạng thái cuối cùng của cả câu `||` là `0`. Muốn CI thất bại đúng, cần **lưu mã và trả lại mã**.

### 6.2. Mẫu `if` giúp bắt lỗi và bảo toàn mã

```bash
(
  set -o pipefail

  if bash -c 'printf "ERROR: source unavailable\n" >&2; exit 7' | cat; then
    printf 'Pipeline succeeded\n'
  else
    code=$?
    printf 'Pipeline failed with status %s\n' "$code" >&2
    exit "$code"
  fi
)
```

`if` kiểm tra trạng thái **sau khi pipeline hoàn thành**, còn `else` giữ đúng mã mà pipeline trả về. Mẫu này kiểm soát được thông báo và cách báo thất bại.

**Không dùng nhầm** `if ! pipeline; then code=$?` để lưu mã gốc: toán tử `!` **đảo trạng thái** dùng cho điều kiện, nên `$?` bên trong nhánh có thể đã trở thành `0`, không phải mã lỗi ban đầu.

## 7. `set -e` và `pipefail` không phải cùng một tùy chọn

Bash có hai tính năng hay được dùng cùng nhau:

- `set -e` (còn gọi là `errexit`): yêu cầu shell dừng trong **một số ngữ cảnh** khi câu lệnh trả lỗi.
- `set -o pipefail`: thay đổi **cách tính trạng thái của pipeline**.

`set -e` **không tự biến lỗi ở stage đầu thành lỗi của pipeline** khi `pipefail` đang tắt.

Ví dụ hai Bash con được khởi chạy riêng để không đóng terminal của bạn:

```bash
# Bash con 1: errexit bật, pipefail tắt.
bash -c 'set +o pipefail; set -e; false | true; printf "continued\n"'

# Bash con 2: errexit và pipefail đều bật.
bash -c 'set -e; set -o pipefail; false | true; printf "continued\n"'
```

Ở Bash con 1, pipeline thường trả `0` nên in `continued`. Bash con 2 thường kết thúc trước dòng `printf` vì pipeline trả trạng thái lỗi do `pipefail`.

### 7.1. Các ngoại lệ của `errexit` quan trọng

`set -e` có quy tắc khác nhau theo ngữ cảnh:

- Điều kiện của `if` và `while` thường không khiến shell thoát ngay khi mã khác `0`.
- Trong danh sách ghép bằng `&&`/`||`, một số câu lệnh đang được dùng để quyết định nhánh không tự kích hoạt `errexit`.
- Pipeline có quy tắc riêng: `set -e` không đơn giản là kiểm tra mọi thành phần độc lập.
- Command substitution, subshell, function và các chế độ tương thích của Bash có thêm chi tiết mà script cần kiểm chứng khi xử lý lỗi phức tạp.

Vì vậy, câu “`set -e` + `pipefail` sẽ bắt tất cả lỗi” là **quá mức**. Khi trạng thái thất bại cần được biến thành hành động cụ thể (retry, rollback, ghi log, trả mã), hãy dùng điều kiện rõ và kiểm tra kết quả thay vì chỉ tin vào một chế độ dừng tự động.

### 7.2. Mẫu đầu script quen thuộc

```bash
#!/usr/bin/env bash
set -euo pipefail
```

Ba thành phần có ý nghĩa khác nhau:

| Thành phần | Mục đích |
| --- | --- |
| `-e` | Dừng trong một số ngữ cảnh khi câu lệnh lỗi |
| `-u` | Báo lỗi khi tham chiếu một số biến chưa được gán |
| `-o pipefail` | Cho pipeline trả lỗi từ stage khác lệnh cuối |

`-u` không liên quan trực tiếp đến mã thoát pipeline; khi dùng nó phải xử lý biến tùy chọn bằng cú pháp an toàn như `"${VAR:-}"`. Dù `set -euo pipefail` phổ biến, nó **không phải cơ chế xử lý ngoại lệ hoàn chỉnh**; luôn xác định rõ lỗi nào được phép, lỗi nào phải dừng và cách log an toàn.

## 8. Toán tử `!` đảo trạng thái tổng hợp của pipeline

Bash/POSIX shell cho phép viết `! pipeline` để đảo trạng thái logic của pipeline:

```bash
! false | true
printf 'negated pipeline status: %s\n' "$?"
```

Với `pipefail` tắt, `false | true` là thành công, nên `!` biến trạng thái thành lỗi. Với `pipefail` bật, `false | true` là lỗi, nên `!` biến trạng thái thành thành công.

`!` **không làm thay đổi mã thoát thật của từng chương trình** trong pipeline; nó thay đổi trạng thái của **toàn biểu thức pipeline** được shell báo cho control flow.

Vì vậy, khi cần **mã gốc của bước lỗi**, tránh đọc `$?` của một biểu thức đã bị đảo bằng `!`; hãy thiết kế rõ việc thu mã trước khi đảo hoặc dùng `if pipeline; then ... else code=$?; fi`.

## 9. `grep` không khớp: lỗi nghiệp vụ hay trường hợp bình thường?

Một tình huống tinh tế là `grep` trả mã `1` khi **không tìm thấy dòng khớp**. Với mục tiêu tìm kiếm tùy chọn, đây có thể là kết quả hợp lệ chứ không phải lỗi hệ thống.

Giả sử file `sample.txt` tồn tại:

```bash
grep 'needle' sample.txt | sort
```

Nếu không có dòng khớp:

- `grep` thường trả `1`.
- `sort` nhận đầu vào rỗng và có thể trả `0`.
- Bash mặc định có thể báo pipeline thành công (`0`).
- Bash với `pipefail` có thể báo pipeline thất bại (`1`).

**Không nên tắt `pipefail` chỉ vì xuất hiện mã 1 của `grep`.** Hãy quyết định liệu “0 match” có phải trạng thái mong đợi và xử lý nó riêng.

### 9.1. Phân biệt không khớp với lỗi đọc file

Trong Bash, có thể đọc mã của từng bước:

```bash
grep 'needle' ./sample.txt | sort
codes=( "${PIPESTATUS[@]}" )

grep_code=${codes[0]}
sort_code=${codes[1]}

if (( sort_code != 0 )); then
  printf 'ERROR: sorting failed (status %d)\n' "$sort_code" >&2
elif (( grep_code == 0 )); then
  printf 'Search found matches\n'
elif (( grep_code == 1 )); then
  printf 'Search completed; no matches\n'
else
  printf 'ERROR: grep failed (status %d)\n' "$grep_code" >&2
fi
```

Tệp `./sample.txt` phải tồn tại khi thực hành; bạn có thể tạo tệp demo trong thư mục thử nghiệm. Ví dụ giữ các trạng thái riêng để không vô tình biến lỗi đọc file của `grep` thành “không có kết quả”.

**Cảnh báo:** `grep` có thể gặp lỗi đọc sau khi đã tìm thấy kết quả, và phiên bản/triển khai có quy tắc chi tiết riêng. Khi chẩn đoán thực tế, đọc cả stderr và mã thoát theo tài liệu công cụ.

### 9.2. Khi muốn kiểm tra có match mà không cần pipeline

Nếu chỉ muốn xác nhận **có dòng khớp không**, dùng giao diện `grep -q` và phân nhánh rõ:

```bash
if grep -q 'needle' ./sample.txt; then
  printf 'Found a matching line\n'
else
  code=$?
  if (( code == 1 )); then
    printf 'No matching line\n'
  else
    printf 'ERROR: grep could not complete (status %d)\n' "$code" >&2
    exit "$code"
  fi
fi
```

Điều này **không kiểm tra một pipeline**; nó minh họa rằng khi yêu cầu chỉ là có/không, không cần tạo pipeline phức tạp và dựa vào `pipefail` để hiểu mã của `grep`.

## 10. `head`, `grep -q` và SIGPIPE: `pipefail` có thể phát hiện “lỗi” mong đợi

Một consumer như `head -n 1` thường **dừng đọc sớm** sau khi nhận đủ dữ liệu. Nếu producer còn đang ghi, pipe có thể không còn reader và producer nhận tín hiệu **SIGPIPE** (hoặc lỗi ghi tương ứng).

Ví dụ minh họa, dùng dữ liệu được tạo tại runtime:

```bash
(
  set -o pipefail

  seq 1 1000000 | head -n 1
  printf 'pipeline status: %s\n' "$?"
)
```

Kết quả stdout dự kiến có dòng `1`, nhưng trạng thái pipeline **có thể khác 0** nếu `seq` bị kết thúc bởi SIGPIPE sau khi `head` đóng pipe. Trên nhiều môi trường Unix, mã thoát được shell báo cho tiến trình chết vì SIGPIPE thường là `141` (= 128 + 13), **nhưng không nên coi 141 là giá trị bất biến mọi hệ**.

### 10.1. Vì sao đôi khi không xuất hiện SIGPIPE?

Kết quả phụ thuộc:

- Producer đã ghi xong trước khi consumer đóng pipe hay chưa.
- Kích thước dữ liệu, dung lượng pipe, lịch CPU và buffering.
- Producer xử lý tín hiệu/ghi lỗi ra sao.
- Hệ điều hành và triển khai chương trình.

Vì thế, phép thử `seq | head` có thể có **kết quả khác nhau** giữa máy tính, CI runner và container. Điều đó không có nghĩa `pipefail` bị lỗi: nó đang phản ánh trạng thái thực tế của các lệnh.

### 10.2. `grep -q` cũng có thể đóng pipe sớm

Ví dụ:

```bash
(
  set -o pipefail
  seq 1 1000000 | grep -q '^1$'
  printf 'pipeline status: %s\n' "$?"
)
```

`grep -q` có thể dừng khi thấy một match, trong khi producer còn dữ liệu. Nếu producer nhận SIGPIPE, `pipefail` có thể khiến **toàn pipeline khác 0** dù mục tiêu “tìm thấy `1`” đã đạt.

**Giải pháp thiết kế:** khi chỉ cần tìm trong một tệp, ưu tiên `grep -q pattern file` thay vì tạo producer dài không cần thiết. Khi tiêu thụ pipeline có chủ đích dừng sớm, hãy **xác định rõ mã nào được phép và vì sao**; đừng vô hiệu hóa `pipefail` toàn script hay bỏ qua mọi mã khác 0 mà không đánh giá nguyên nhân.

## 11. `tee` và pipeline: lưu dữ liệu đồng thời hiển thị

`tee` đọc stdin rồi ghi ra stdout và file. Nó thường được dùng để hiển thị log ngay trong CI đồng thời giữ một bản:

```bash
printf 'first\nsecond\n' | tee output.log
```

Nếu chỉ muốn xem stdout của stage cuối trong pipeline thì đây là mẫu đơn giản. Tuy nhiên, với:

```bash
bash -c 'printf "PARTIAL\n"; printf "ERROR\n" >&2; exit 7' | tee output.log
```

- `tee` có thể lưu `PARTIAL` và trả `0` vì ghi file thành công.
- Producer bên trái đã trả `7`.
- Bash mặc định có thể báo **pipeline `0`**, còn Bash bật `pipefail` báo `7`.

Vì vậy, **việc file output.log tồn tại chưa chứng minh bước nguồn thành công**. Nội dung có thể là dữ liệu một phần.

### 11.1. Mẫu `tee` an toàn hơn trong CI

```bash
(
  set -o pipefail

  if bash -c '
    printf "DATA: partial export\n"
    printf "ERROR: export failed\n" >&2
    exit 7
  ' | tee ./report.log; then
    printf 'Export completed successfully\n'
  else
    code=$?
    printf 'ERROR: export pipeline failed with %d\n' "$code" >&2
    exit "$code"
  fi
)
```

- `tee` vẫn cho phép xem đầu ra ngay khi chương trình chạy.
- `pipefail` giúp kiểm tra tình trạng của producer.
- Nhánh lỗi giữ mã pipeline, không chỉ nhìn thấy file `report.log`.
- Bản báo cáo có thể **chưa hoàn chỉnh** khi pipeline lỗi; không dùng trực tiếp làm kết quả đã xác minh.

Khi cần sản phẩm đầu ra chính xác, cân nhắc ghi vào **file tạm có tên riêng**, chỉ đổi tên hoặc công bố sau khi pipeline thành công và dữ liệu đã qua bước kiểm tra cần thiết. Không tự coi `tee` là công cụ đảm bảo tính giao dịch.

## 12. Redirection và `pipefail`: hai nhiệm vụ khác nhau

Redirection quyết định **dòng nào đi đâu**, còn `pipefail` quyết định **mã thoát tổng hợp**. Ví dụ:

```bash
(
  set -o pipefail

  bash -c '
    printf "DATA: one row\n"
    printf "ERROR: simulated\n" >&2
    exit 6
  ' 2> producer.err.log | tee producer.out.log

  printf 'pipeline exit code: %s\n' "$?"
)
```

`producer.err.log` nhận stderr của producer; `producer.out.log` nhận stdout qua `tee`; `pipefail` giúp pipeline phản ánh lỗi mã `6` của producer nếu `tee` thành công.

**Giới hạn:** `2> producer.err.log` ở vị trí trên chỉ gắn vào **lệnh producer**, không tự chặn stderr của `tee`. Nếu `tee` có lỗi ghi file, nó vẫn có thể báo lên stderr của terminal. Khi muốn chuyển stderr của **cả pipeline** vào một file, có thể dùng một nhóm lệnh với redirection ở ranh giới nhóm.

```bash
(
  set -o pipefail
  {
    bash -c 'printf "DATA\n"; printf "WARN\n" >&2' | tee combined-data.log
  } 2> all-errors.log
)
```

Ở đây `all-errors.log` nhận những thông báo stderr trong nhóm; stdout vẫn có thể đi qua `tee`. Nhớ rằng **trộn stderr vào stdout** bằng `2>&1` là cơ chế khác; nó có thể làm dữ liệu JSON/CSV trong pipeline bị nhiễm thông báo lỗi.

## 13. Tính di động: Bash, POSIX `sh`, Zsh và các shell Unix khác

Không nên nhìn tên tệp `.sh` rồi mặc định nó đang được Bash thực thi.

| Môi trường | Điều có thể kỳ vọng | Lưu ý |
| --- | --- | --- |
| Bash | `set -o pipefail` và `PIPESTATUS` | Hai tính năng trực tiếp để tổng hợp và xem mã từng stage |
| POSIX `sh` trên nhiều hệ hiện có | Trạng thái pipeline mặc định từ lệnh cuối | Không giả định mọi `/bin/sh` triển khai `pipefail` hoặc `PIPESTATUS` |
| Dash (thường là `/bin/sh` trên một số Linux) | Thường không có `pipefail` kiểu Bash | Script gọi `set -o pipefail` có thể lỗi |
| Zsh | Có cơ chế `PIPE_FAIL`/`setopt pipefail` theo Zsh | Không nên giả định có mảng `PIPESTATUS` giống Bash |
| Ksh và một số shell khác | Một số triển khai hỗ trợ `pipefail` | Tùy phiên bản và cú pháp, cần xác minh |
| Fish | Có cơ chế trạng thái pipeline riêng (ví dụ `$pipestatus`) | Không dùng cú pháp `set -o pipefail` của Bash như bản thay thế phổ quát |

**Điều cần ghi nhớ:** `pipefail` có thể tồn tại ở một số shell khác Bash, nhưng **khả năng hỗ trợ và cách truy cập mã từng stage không đồng nhất**. Một chương trình `#!/bin/sh` muốn chạy ở nhiều môi trường không nên chỉ thêm `set -o pipefail` mà chưa kiểm tra shell thực tế.

### 13.1. Muốn đảm bảo dùng Bash thì hãy chỉ định rõ

Ví dụ nội dung tệp `run-report.sh`:

```bash
#!/usr/bin/env bash
set -o pipefail

generate-report | filter-report
```

`generate-report` và `filter-report` là tên ví dụ, phải thay bằng công cụ có thật. Tập tin được gọi bằng `bash run-report.sh` sẽ sử dụng Bash; nếu chủ động chạy `sh run-report.sh`, shell được chọn là `sh` và shebang có thể bị bỏ qua.

Chỉ định rõ interpreter phù hợp giúp tránh trường hợp script chạy được trên laptop có Bash nhưng thất bại trên container tối giản chỉ có `sh`.

### 13.2. Khi bắt buộc viết POSIX `sh`

Có thể **tách các stage** thay vì phụ thuộc `pipefail`. Ví dụ minh họa với hai chương trình là `producer` và `consumer`:

```sh
#!/bin/sh

# Chỉ dùng các tên chương trình có thật trong triển khai.
temporary_file=./intermediate-output.txt

if ! producer > "$temporary_file"; then
  printf 'ERROR: producer failed\n' >&2
  exit 1
fi

if ! consumer < "$temporary_file"; then
  printf 'ERROR: consumer failed\n' >&2
  exit 1
fi
```

Cách trên minh họa cách **kiểm tra từng bước**, nhưng chưa phải mẫu production hoàn chỉnh: file cố định có thể bị ghi đè, có rủi ro trùng tên/symlink và yêu cầu làm sạch. Khi triển khai thật, dùng **thư mục/file tạm được tạo an toàn**, ví dụ `mktemp` theo quy tắc hệ đích, xử lý cleanup và quyền file.

Nếu muốn giữ **mã gốc** của chương trình bằng POSIX shell mà không dùng `!`:

```sh
if producer > "$temporary_file"; then
  :
else
  status=$?
  printf 'ERROR: producer status=%s\n' "$status" >&2
  exit "$status"
fi
```

Cách này diễn đạt rõ ràng, nhưng đổi từ pipeline streaming sang file trung gian, có hệ quả về dung lượng, bảo mật, hiệu năng. Trong hệ POSIX tối giản, hãy cân nhắc **thiết kế kiến trúc dữ liệu** thay vì cố mô phỏng `pipefail` bằng cú pháp không có sẵn.

## 14. PowerShell: pipeline đối tượng và quy tắc lỗi khác Bash

PowerShell sử dụng pipeline để chuyển **đối tượng** giữa cmdlet, khác mô hình byte stream Unix điển hình. Ví dụ:

```powershell
Get-ChildItem -LiteralPath '.' -File |
    Where-Object { $_.Length -gt 0 } |
    Sort-Object Length
```

PowerShell không có một biến `$PIPESTATUS` tương ứng trực tiếp với mảng `PIPESTATUS` của Bash để liệt kê mã của mọi cmdlet trong pipeline. Khi một cmdlet tạo **non-terminating error**, phần còn lại của pipeline có thể vẫn xử lý dữ liệu khác.

### 14.1. Đọc `$?` và `$LASTEXITCODE` đúng ngữ cảnh

- `$?` phản ánh sự thành công/thất bại của **lệnh PowerShell vừa thực thi** theo quy tắc PowerShell.
- `$LASTEXITCODE` lưu mã thoát của **ứng dụng native được chạy gần nhất** trong phiên liên quan, không phải mảng mã của mọi thành phần pipeline.
- `Write-Error`, `throw`, `-ErrorAction` và `$ErrorActionPreference` ảnh hưởng cơ chế xử lý lỗi của cmdlet/PowerShell.
- PowerShell 7 có thêm những cơ chế điều chỉnh cách lỗi của ứng dụng native tương tác với error action; hành vi có thể khác Windows PowerShell 5.1.

Không lấy `$LASTEXITCODE` sau một pipeline trộn cmdlet và native executable rồi suy rằng nó luôn là **mã tổng hợp của mọi stage**. Hãy tách các tình huống cần kiểm soát và kiểm tra đúng loại lệnh.

### 14.2. Khi một bước PowerShell bắt buộc phải thành công

Mẫu có lỗi kết thúc và `try/catch`:

```powershell
try {
    $files = Get-ChildItem -LiteralPath '.\reports' -File -ErrorAction Stop
    $filtered = $files | Where-Object { $_.Length -gt 0 }
    $filtered | Sort-Object Length
}
catch {
    Write-Error ("Pipeline task failed: {0}" -f $_.Exception.Message)
    throw
}
```

Nếu thư mục `.\reports` không tồn tại hoặc `Get-ChildItem` gặp lỗi có thể chuyển thành lỗi kết thúc, `-ErrorAction Stop` giúp `catch` nhận lỗi. `throw` trong catch phát lại lỗi cho caller; không được hiểu ví dụ là bảo đảm mọi lỗi của mọi ứng dụng native đều sẽ kích hoạt `catch`.

**Giới hạn:** Với cmdlet khác, nếu một lỗi không kết thúc cần biến thành lỗi kết thúc, phải thiết lập cơ chế ErrorAction phù hợp **ở chính bước đó** hoặc trong phạm vi chương trình. Đừng áp dụng `try/catch` như bản sao hoàn toàn của `pipefail`.

### 14.3. Ứng dụng native trong PowerShell

Nếu cần mã thoát chính xác của hai chương trình native, có thể gọi **từng chương trình tuần tự** thay vì pipe trực tiếp và kiểm tra ngay:

```powershell
$toolA = 'C:\Tools\producer.exe'
$toolB = 'C:\Tools\consumer.exe'

# Chỉ là mẫu thiết kế; cần hai executable thật và giao thức dữ liệu phù hợp.
& $toolA --help
$firstStatus = $LASTEXITCODE
if ($firstStatus -ne 0) {
    throw "Producer failed with exit code $firstStatus"
}

& $toolB --help
$secondStatus = $LASTEXITCODE
if ($secondStatus -ne 0) {
    throw "Consumer failed with exit code $secondStatus"
}
```

Ví dụ không phải pipeline; nó minh họa việc **lấy mã native ngay sau mỗi lần gọi**. Nếu cần streaming trực tiếp giữa hai native process, bạn phải xác định rõ phiên bản PowerShell, cách chuyển pipeline và cơ chế thu trạng thái từng tiến trình.

## 15. Command Prompt: `ERRORLEVEL` không phải `PIPESTATUS`

Trong CMD, `%ERRORLEVEL%` thường được dùng để kiểm tra trạng thái lệnh vừa chạy:

```bat
@echo off
cmd /d /c "exit /b 7"
echo status=%ERRORLEVEL%
```

Đối với `commandA | commandB`, CMD có cơ chế chạy pipeline riêng; không mặc định `ERRORLEVEL` cho biết **mọi thành phần** đã thành công. CMD cũng không cung cấp tùy chọn Bash `set -o pipefail`.

Đối với chuỗi thao tác tuần tự, bạn có thể dùng `&&` hoặc `||` **theo quy tắc CMD**:

```bat
@echo off

cmd /d /c "exit /b 7" && echo This should not run
cmd /d /c "exit /b 7" || echo The command failed
```

Đây là ví dụ về **ghép lệnh theo trạng thái**, không phải bằng chứng CMD đã có `pipefail`. Cách CMD mở rộng `%ERRORLEVEL%` bên trong khối ngoặc cũng cần lưu ý trong batch có delayed expansion; nếu phải kiểm tra từng bước, thực hiện trực tiếp tại ranh giới từng bước và tránh phụ thuộc chuỗi pipeline mơ hồ.

## 16. Bảng đối chiếu nhanh

| Tình huống | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Pipeline liên kết lệnh | `a \| b` chuyển stdout vào stdin | `a \| b` thường là pipeline đối tượng/cmdlet, có giao tiếp native | `a \| b` dùng cơ chế pipeline CMD |
| Trạng thái pipeline mặc định | Thường là mã lệnh cuối | Quy tắc thành công của lệnh PowerShell, không giống hệt Bash | Không có `PIPESTATUS` kiểu Bash |
| Phát hiện lỗi upstream | `set -o pipefail` | Thiết kế lỗi kết thúc, ErrorAction/try-catch, kiểm soát native riêng | Kiểm tra từng bước, chia tác vụ phù hợp |
| Mã từng stage | `PIPESTATUS` | Không có mảng tương ứng trực tiếp cho mọi cmdlet | Không có mảng tương ứng trực tiếp |
| Mã native gần nhất | `$?` ngay sau lệnh đơn/pipeline (trạng thái tổng hợp) | `$LASTEXITCODE` | `%ERRORLEVEL%` |
| Ghép theo thành công | `A && B` | `A && B` trong PowerShell 7+, không phải Windows PowerShell 5.1 | `A && B` |
| Ghép theo thất bại | `A \|\| B` | `A \|\| B` trong PowerShell 7+, không phải Windows PowerShell 5.1 | `A \|\| B` |

**Không sao chép cú pháp giữa shell** chỉ vì ký hiệu `|` hoặc `&&` trông giống nhau. Bash xử lý exit status, PowerShell còn có error stream và đối tượng, CMD có cách thực thi riêng.

## 17. Mẫu CI: pipeline có kiểm soát lỗi và kết quả

Trong CI, một pipeline thường có hai yêu cầu:

1. Dữ liệu phải đi qua mọi bước **thành công** trước khi được coi là kết quả hợp lệ.
2. Mọi lỗi cần có **mã trạng thái** và thông báo đủ để chẩn đoán, nhưng không làm lộ secret.

Mẫu Bash minh họa, chỉ ghi vào những file demo trong thư mục hiện tại:

```bash
#!/usr/bin/env bash

set -o pipefail

log_file='./job-output.log'
error_file='./job-errors.log'

# Mã mô phỏng được giữ nguyên, dữ liệu không lấy từ người dùng.
if {
  bash -c '
    printf "apple\navocado\nbanana\n"
    printf "ERROR: simulated producer failure\n" >&2
    exit 6
  ' | grep '^a' | tee "$log_file"
} 2> "$error_file"; then
  printf 'Pipeline succeeded; output saved to %s\n' "$log_file"
else
  pipeline_status=$?
  printf 'ERROR: pipeline failed (status %d)\n' "$pipeline_status" >&2
  printf 'Diagnostics saved to %s\n' "$error_file" >&2
  exit "$pipeline_status"
fi
```

Diễn giải:

- `set -o pipefail` giúp lỗi mã `6` ở producer được phản ánh trong trạng thái cả pipeline nếu những bước bên phải thành công.
- `grep '^a'` chọn các dòng bắt đầu bằng `a`, còn `tee` vừa hiển thị vừa ghi dữ liệu đã lọc.
- Cặp ngoặc nhọn `{ ...; }` gắn redirection `2> "$error_file"` vào **stderr của cả nhóm**, tránh trộn lỗi vào dữ liệu stdout.
- Vì producer cố ý trả lỗi, file `job-output.log` **chỉ là sản phẩm một phần**. Không đưa file lên hệ thống đích khi nhánh `else` chạy.
- `pipeline_status=$?` lấy mã trả về của nhóm **ngay trong nhánh `else`** và `exit "$pipeline_status"` truyền lỗi về CI runner.

Ví dụ này có thể **tạo/ghi đè** hai file. Trong job thật, chọn tên file riêng theo lần chạy, đặt quyền thích hợp và tránh ghi token, mật khẩu hoặc thông tin riêng tư vào log.

### 17.1. Tách dữ liệu đầu ra khỏi quyết định phát hành

Một pipeline có thể viết dữ liệu một phần trước khi thất bại. Vì vậy, đối với sản phẩm quan trọng:

```text
Chạy pipeline + kiểm tra trạng thái
              |
       +------+------+
       |             |
    Thành công      Thất bại
       |             |
Kiểm tra nội dung   Giữ log lỗi
       |             |
Công bố đầu ra      Không công bố
```

**Không coi “file đã tồn tại” là dấu hiệu thành công.** Hãy kết hợp mã thoát, xác thực định dạng và quy tắc nghiệp vụ. Khi cần đảm bảo file cuối không chứa dữ liệu dở dang, sử dụng file tạm an toàn và chỉ công bố sau khi mọi bước đạt yêu cầu.

### 17.2. Khi nào chỉ cần mã của lệnh cuối?

Nếu các stage upstream được thiết kế có thể kết thúc sớm hoặc mã khác `0` là **kết quả bình thường**, việc bắt buộc toàn pipeline thất bại có thể không phù hợp. Không có một chính sách cho mọi tác vụ. Tuy nhiên, quyết định “chỉ kiểm tra lệnh cuối” phải **có chủ đích và được ghi rõ**, không phải do quên `pipefail`.

## 18. Các tình huống chẩn đoán hay gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Pipeline in lỗi nhưng `$?` là 0 | Stage upstream lỗi, stage cuối thành công | Bật `pipefail` trong Bash hoặc xem `PIPESTATUS` |
| CI vẫn xanh dù producer trả 7 | Chỉ mã của consumer được kiểm tra | Kiểm tra chính sách exit status pipeline |
| Bật `pipefail` làm pipeline `grep` không match thất bại | `grep` trả 1 khi không có dòng | Phân biệt 0 match hợp lệ và lỗi xử lý |
| `head` hiển thị dòng đầu nhưng pipeline báo lỗi | Producer có thể gặp SIGPIPE do head đóng pipe sớm | Xác nhận ý định dừng sớm, quan sát từng mã |
| `tee` tạo được file nhưng job lỗi | Producer hoặc bước khác thất bại | Không phát hành output dở dang |
| `set -e` không dừng sau một lỗi | Đang trong `if`/`&&`/`||` hoặc pipeline mặc định che lỗi upstream | Xem ngoại lệ `errexit` và bật `pipefail` đúng chỗ |
| `PIPESTATUS` chỉ còn một phần tử | Bạn đã chạy lệnh khác trước khi chụp | Sao chép ngay vào mảng sau pipeline |
| `sh: set: Illegal option -o pipefail` | Shell thực thi không hỗ trợ tùy chọn | Kiểm tra shebang, chọn Bash hoặc thiết kế khác |
| PowerShell catch không chạy dù có lỗi | Error là non-terminating hoặc native exit code | Dùng `-ErrorAction Stop` đúng cmdlet và kiểm tra mã native |
| CMD `%ERRORLEVEL%` không cho biết bước nào lỗi | Không có `PIPESTATUS` kiểu Bash | Tách bước, kiểm tra ngay trạng thái của từng lệnh |
| Pipeline có nhiều stage thất bại nhưng báo mã bất ngờ | `pipefail` chọn lỗi **bên phải nhất** | Đọc `PIPESTATUS` để biết toàn bộ mã |
| Một stage báo lỗi nhưng stderr bị bỏ | Chuyển hướng lỗi sang `/dev/null` hoặc log khác | Xem mã thoát và log tại đúng đích |

### 18.1. Checklist chẩn đoán thực tế

Khi một pipeline có kết quả khó hiểu:

1. Xác định shell thực thi: Bash, `sh`, Zsh, PowerShell hay CMD.
2. Liệt kê chính xác các stage và đối số; xác định stage nào là producer, consumer.
3. Tìm hiểu **mã thoát theo hợp đồng** của từng công cụ, ví dụ `grep` 1 là không khớp.
4. Xác nhận `pipefail` đang bật hay tắt trong **đúng tiến trình Bash**.
5. Nếu dùng Bash, chụp `PIPESTATUS` **ngay sau pipeline** trước mọi lệnh khác.
6. Xem stderr được gửi đến đâu; thông báo trên terminal không chắc đã đi qua pipe.
7. Kiểm tra ngoại lệ `set -e` và việc ghép `&&`/`||` hoặc `!`.
8. Với `head`/`grep -q`, xem liệu consumer có chủ động đóng pipe sớm và tạo SIGPIPE không.
9. Kiểm tra xem output file có thể là **dữ liệu một phần** sau lỗi hay không.
10. Thử bằng các bước mô phỏng trả mã rõ ràng trước khi đưa vào job thật.

## 19. Bài thực hành có đáp án

Những bài sau dùng lệnh không phá hủy dữ liệu, trừ bài `tee` có ghi file demo. Nên chạy chúng trong Bash hoặc Bash con, **không dùng PowerShell/CMD** để đoán kết quả của cùng cú pháp.

### Bài A — Quy tắc mặc định

```bash
false | true
printf 'status=%s\n' "$?"
```

**Đáp án:** Trong Bash với `pipefail` tắt, thường là `status=0` vì lệnh cuối `true` thành công.

### Bài B — Bật `pipefail` trong phạm vi nhỏ

```bash
(
  set -o pipefail
  false | true
  printf 'status=%s\n' "$?"
)
```

**Đáp án:** `status=1`. Lỗi của `false` được phản ánh mặc dù `true` cuối thành công.

### Bài C — Nhiều bước có mã khác nhau

```bash
(
  set -o pipefail
  bash -c 'exit 8' | bash -c 'exit 4' | true
  printf 'status=%s\n' "$?"
)
```

**Đáp án:** `status=4` vì `pipefail` chọn lệnh thất bại bên phải nhất, không chọn mã lớn nhất.

### Bài D — Lấy cả ba mã

```bash
bash -c 'exit 8' | bash -c 'exit 4' | true
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[@]}"
```

**Đáp án:** in ba mã `8`, `4`, `0` theo thứ tự từ trái sang phải. Nếu có lệnh khác nằm giữa pipeline và câu gán `codes` thì kết quả không còn đáng tin.

### Bài E — `&&` có chạy bước sau?

```bash
(
  set -o pipefail
  false | true && printf 'AFTER\n'
  printf 'DONE\n'
)
```

**Đáp án:** Không in `AFTER` vì pipeline trả lỗi; vẫn in `DONE` vì câu cuối độc lập và ví dụ không bật `set -e`.

### Bài F — Mã lỗi khi dùng `!`

```bash
(
  set -o pipefail
  if ! false | true; then
    printf 'inside status=%s\n' "$?"
  fi
)
```

**Đáp án:** trong nhánh `then`, `$?` thường là `0` do `!` đã đảo trạng thái. Không thể dùng giá trị đó làm mã gốc của `false`. Muốn lấy mã lỗi thật, dùng `if pipeline; then ... else code=$?; fi`.

### Bài G — Không có kết quả từ `grep`

Giả sử `./sample.txt` không chứa `needle` nhưng tồn tại và đọc được:

```bash
(
  set -o pipefail
  grep 'needle' ./sample.txt | sort
  printf 'status=%s\n' "$?"
)
```

**Đáp án:** thường `status=1`, do `grep` trả `1` dù `sort` thành công. Đây có thể là tình trạng “0 match” hợp lệ, cần điều kiện riêng.

### Bài H — `head` có thể gây SIGPIPE

```bash
(
  set -o pipefail
  seq 1 1000000 | head -n 1
  printf 'status=%s\n' "$?"
)
```

**Đáp án:** Dòng `1` thường được in; trạng thái **có thể là 0 hoặc khác 0** tùy producer có nhận SIGPIPE sau khi consumer đóng pipe hay không. Không viết bài kiểm thử giả định mã cố định trên mọi hệ.

### Bài I — `tee` và file một phần

```bash
(
  set -o pipefail
  bash -c 'printf "PARTIAL\n"; exit 9' | tee ./exercise-output.log
  printf 'status=%s\n' "$?"
)
```

**Đáp án:** `tee` có thể ghi `PARTIAL` vào file và thành công, nhưng pipeline vẫn trả `9` theo `pipefail`. File tồn tại **không có nghĩa** toàn bộ tác vụ đã thành công.

### Bài J — Khác biệt giữa `pipefail` và `set -e`

```bash
bash -c 'set +o pipefail; set -e; false | true; printf "CONTINUES\n"'
bash -c 'set -e; set -o pipefail; false | true; printf "CONTINUES\n"'
```

**Đáp án:** Bash con thứ nhất thường in `CONTINUES` vì pipeline mặc định trả `0`; Bash con thứ hai thường thoát trước khi in dòng đó vì `pipefail` làm pipeline trả khác `0`.

### Bài K — Thiết kế nhánh lỗi giữ mã gốc

```bash
(
  set -o pipefail
  if bash -c 'exit 6' | cat; then
    printf 'SUCCESS\n'
  else
    code=$?
    printf 'FAIL: %s\n' "$code" >&2
    exit "$code"
  fi
)
```

**Đáp án:** in `FAIL: 6` ra stderr và subshell trả mã `6`. Đây là mẫu dễ kiểm tra khi CI cần nhận đúng trạng thái.

## 20. Câu hỏi tự kiểm tra

1. **Pipeline `a | b` thường nối luồng nào?** Stdout của a vào stdin của b.
2. **Bash mặc định tính mã pipeline thế nào?** Thường lấy mã của lệnh cuối.
3. **`false | true` trả mã gì khi `pipefail` tắt?** Thường là `0`.
4. **`pipefail` thay đổi điều gì?** Trạng thái pipeline thành mã khác 0 của stage thất bại bên phải nhất, hoặc 0 nếu mọi stage thành công.
5. **`pipefail` có gộp stdout và stderr không?** Không, đó là nhiệm vụ của chuyển hướng luồng.
6. **Nếu các stage trả `7, 4, 0`, `pipefail` báo gì?** `4`.
7. **Bash xem mã từng stage bằng gì?** Mảng `PIPESTATUS`.
8. **Vì sao phải chụp `PIPESTATUS` ngay sau pipeline?** Lệnh tiếp theo sẽ cập nhật trạng thái đặc biệt này.
9. **`&&` sau pipeline dựa trên mã nào?** Mã tổng hợp của pipeline theo tùy chọn hiện hành.
10. **`set -e` có tự bắt lỗi upstream khi `pipefail` tắt không?** Không nhất thiết; pipeline có thể trả 0 vì stage cuối thành công.
11. **Tại sao `if ! pipeline` có thể làm mất mã lỗi gốc?** `!` đảo trạng thái, nên `$?` của biểu thức không còn là mã cũ.
12. **`grep` không match thường trả mã gì?** `1`; có thể là kết quả bình thường.
13. **Tại sao `head` gây pipeline lỗi dù đã in được dòng mong muốn?** Producer có thể nhận SIGPIPE sau khi consumer đóng pipe sớm.
14. **`tee` lưu được file có bảo đảm pipeline thành công không?** Không; nguồn có thể trả lỗi và file chứa dữ liệu một phần.
15. **Có nên chạy `set -o pipefail` trong mọi `#!/bin/sh` không?** Không; một số môi trường `sh` không hỗ trợ.
16. **PowerShell có mảng `PIPESTATUS` của Bash không?** Không; nó có cơ chế trạng thái và lỗi riêng.
17. **`$LASTEXITCODE` trong PowerShell có phải mã của tất cả stage không?** Không; nó liên quan đến ứng dụng native gần nhất.
18. **Cách bảo toàn lỗi cho CI là gì?** Kiểm tra rõ pipeline, lưu trạng thái trong nhánh lỗi và trả mã thích hợp.

## 21. Những trường hợp nâng cao dễ làm mất trạng thái lỗi

### 21.1. Command substitution: mã thoát có thể bị che bởi lệnh bên ngoài

Trong Bash, command substitution `$(...)` thu stdout vào một chuỗi. Nếu pipeline chạy bên trong nó, quy tắc `pipefail` vẫn cần được xét:

```bash
if result=$(
  set -o pipefail
  bash -c 'printf "PARTIAL\n"; exit 8' | cat
); then
  printf 'Received: %s\n' "$result"
else
  code=$?
  printf 'Command substitution failed: %s\n' "$code" >&2
fi
```

Ở đây `result=$(...)` là một **lệnh chỉ có phép gán**, nên trạng thái của nó phản ánh command substitution cuối cùng. Với `pipefail` được bật **trong chính command substitution**, lỗi mã `8` có thể đi ra nhánh `else`.

Một bẫy trong hàm Bash:

```bash
get_result() {
  # Không nên trộn khai báo local với command substitution cần kiểm tra mã:
  local result=$(bash -c 'exit 8')
  printf 'local returned status=%s\n' "$?"
}

get_result
```

Builtin `local` có thể trả trạng thái thành công của việc khai báo biến, **che mã lỗi của command substitution**. Để tránh, tách thành hai lệnh:

```bash
get_result() {
  local result
  if result=$(bash -c 'exit 8'); then
    printf 'result=%s\n' "$result"
  else
    code=$?
    printf 'Source failed with status %s\n' "$code" >&2
    return "$code"
  fi
}
```

**Giới hạn:** Command substitution bỏ các ký tự xuống dòng ở cuối đầu ra theo quy tắc Bash. Nếu cần **giữ chính xác dữ liệu nhị phân** hoặc stream dung lượng lớn, không coi biến chuỗi là cơ chế truyền dữ liệu hoàn hảo; hãy chọn file/pipe/API phù hợp.

### 21.2. Process substitution không giống pipeline thông thường

Bash có cú pháp như:

```bash
# Ví dụ minh họa: ứng dụng cat đọc dữ liệu từ process substitution.
cat <(printf 'hello\n')
```

`<(...)` tạo một nguồn dữ liệu do tiến trình phụ sinh ra. Trạng thái của tiến trình trong process substitution **không mặc nhiên trở thành mã thoát của lệnh `cat`**. Vì thế:

```bash
cat <(bash -c 'printf "PARTIAL\n"; exit 9')
printf 'cat status: %s\n' "$?"
```

có thể in `PARTIAL` và báo `cat status: 0` mặc dù producer trong `<(...)` đã trả `9`. Không giả định `set -o pipefail` sẽ đưa mọi lỗi của process substitution vào trạng thái lệnh nhận dữ liệu; đó **không phải cùng cấu trúc** với `producer | consumer`.

Khi cần chắc chắn mọi bước thành công, hãy thiết kế điểm đồng bộ và cơ chế thu trạng thái rõ, hoặc dùng pipeline có kiểm soát, chứ không chỉ thay cú pháp cho ngắn.

### 21.3. Output hợp lệ không đủ chứng minh trạng thái thành công

Một chương trình có thể in dữ liệu trước khi lỗi:

```bash
bash -c 'printf "READY\n"; exit 9'
```

Dòng `READY` không đảm bảo tiến trình thành công. Tương tự, một consumer có thể nhận đủ dữ liệu cần thiết rồi dừng sớm, làm producer báo SIGPIPE. Vì vậy, kết luận **“pipeline thành công”** phải dựa trên hợp đồng rõ giữa các stage, mã thoát và yêu cầu về dữ liệu, không chỉ việc thấy dòng stdout mong muốn.

## 22. Checklist cho script và CI/CD

- [ ] Đã xác định rõ **đúng shell** chạy pipeline (Bash, `sh`, PowerShell hay CMD)?
- [ ] Đã biết **mã thoát mặc định** của pipeline trong shell đó?
- [ ] Nếu dùng Bash và cần phát hiện lỗi mọi stage, đã bật `set -o pipefail` trong đúng tiến trình?
- [ ] Nếu cần biết bước nào lỗi, đã chụp `PIPESTATUS` **ngay sau pipeline**?
- [ ] Đã hiểu `pipefail` chọn **mã khác 0 bên phải nhất**, không phải giá trị lớn nhất?
- [ ] Đã phân biệt mã thoát khác 0 có thể là **kết quả bình thường**, ví dụ `grep` không match?
- [ ] Pipeline có consumer đóng sớm như `head` hay `grep -q` không? Nếu có, đã xét SIGPIPE?
- [ ] Nếu dùng `tee`, đã đảm bảo file đầu ra không bị công bố trước khi trạng thái và dữ liệu được xác nhận?
- [ ] Đã tách stdout dữ liệu khỏi stderr chẩn đoán khi cần giữ định dạng máy đọc?
- [ ] Đã tránh mất mã lỗi gốc vì `!`, `|| printf`, `local output=$(...)` hoặc một lệnh chen giữa?
- [ ] Đã biết các ngoại lệ của `set -e` và chọn nhánh lỗi tường minh ở bước quan trọng?
- [ ] Nếu chạy `#!/bin/sh`, đã tránh phụ thuộc cú pháp `PIPESTATUS`/`pipefail` của Bash khi không có hỗ trợ?
- [ ] Với PowerShell, đã phân biệt `$?`, `$LASTEXITCODE`, terminating/non-terminating errors?
- [ ] Với CMD, đã kiểm tra `ERRORLEVEL` đúng thời điểm, không giả định có `pipefail`?
- [ ] Đã xử lý bảo mật log, quyền file, dữ liệu một phần, exit status và quy tắc phát hành?
- [ ] Đã thử trong **đúng runner/container/tài khoản thực tế**, không chỉ terminal cá nhân?

**Ghi nhớ:** trong Bash mặc định, trạng thái của `A | B | C` thường là mã của **C**. Bật `set -o pipefail` khiến pipeline báo **mã lỗi khác 0 của stage bên phải nhất**, hoặc `0` nếu tất cả thành công. Dùng `PIPESTATUS` khi cần thấy từng mã, đọc nó ngay sau pipeline và không để `&&`, `||`, `!` hay `set -e` che mất ý nghĩa của trạng thái. Với `grep`, `head`, `tee` và những shell khác Bash, luôn hiểu hợp đồng chương trình và xử lý lỗi có chủ đích trước khi coi kết quả là đáng tin.
