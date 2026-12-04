# Nối đầu ra một lệnh với đầu vào lệnh kế tiếp

Trong terminal, bạn có thể lấy kết quả của một chương trình làm đầu vào cho chương trình khác mà không cần tạo tệp trung gian:

~~~bash
printf '%s\n' banana apple banana | sort | uniq -c
~~~

Trên một hệ Unix-like thông thường, kết quả là:

~~~text
      1 apple
      2 banana
~~~

Dấu **`|` (pipe)** yêu cầu shell nối **đầu ra chuẩn (`stdout`)** của lệnh đứng trước với **đầu vào chuẩn (`stdin`)** của lệnh đứng sau. Nhờ đó, nhiều công cụ nhỏ như `grep`, `sort`, `uniq` và `wc` có thể phối hợp thành một **pipeline** xử lý dữ liệu.

Nhưng `|` không đơn thuần là “chạy tiếp lệnh”: nó tạo một **kênh truyền dữ liệu**. Nó không mặc nhiên chuyển `stderr`, không đảm bảo mọi chương trình đọc stdin, và mã thoát của pipeline có thể che mất lỗi ở lệnh đầu. Trên PowerShell, pipeline còn có một khác biệt nền tảng: giữa nhiều cmdlet, nó truyền **đối tượng** thay vì chỉ một luồng văn bản.

Bài học thuộc chương **Pipeline và ghép lệnh** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung giúp bạn nối các lệnh đúng cách, hiểu quoting, luồng vào/ra, mã thoát, điều khiển tiến trình và lựa chọn cú pháp Bash/PowerShell phù hợp để tự động hóa an toàn, dễ kiểm tra.

> **Phạm vi:** Ví dụ chính dùng Bash và các công cụ Unix-like. Những tính năng như `PIPESTATUS`, `pipefail`, `|&` và process substitution là của Bash hoặc một số shell có hỗ trợ; chúng không phải tất cả đều thuộc chuẩn POSIX `sh`. Những ví dụ PowerShell được ghi riêng, không sao chép cú pháp giữa hai shell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cơ chế **stdout → pipe → stdin** và sự khác nhau giữa pipeline với chạy hai lệnh độc lập.
- Xây dựng pipeline nhiều bước để lọc, sắp xếp, đếm và biến đổi dữ liệu.
- Phân biệt `stdout`, `stderr`, redirection `>` và dấu pipe `|`.
- Biết khi nào `2>&1` hoặc `|&` khiến stderr đi vào pipeline, và khi nào không nên gộp hai luồng.
- Đọc đúng **exit status** của pipeline; dùng `$?`, `PIPESTATUS` và `set -o pipefail` trong Bash.
- Hiểu việc một bước **đọc sớm rồi thoát**, **buffering** và **SIGPIPE** có thể ảnh hưởng các bước trước.
- Nhận diện vì sao biến được sửa trong vòng `while read` phía sau pipe có thể không còn thay đổi ở shell cha.
- Giữ đúng ranh giới đối số bằng quoting, xử lý tên tệp có khoảng trắng/newline và tránh biến dữ liệu thành mã shell.
- Phân biệt pipeline **byte/text của công cụ Unix** với pipeline **đối tượng PowerShell**, và lựa chọn phương án portable khi chạy script.

## 2. Pipeline nối những luồng nào?

Mỗi chương trình CLI thông thường có ba kênh chuẩn:

| Kênh | File descriptor thông dụng trên Unix | Vai trò |
| --- | --- | --- |
| Standard input | `0` | Nhận dữ liệu đầu vào |
| Standard output | `1` | Xuất kết quả bình thường |
| Standard error | `2` | Xuất chẩn đoán hoặc thông báo lỗi |

Khi chạy:

~~~bash
producer | consumer
~~~

shell bố trí để **stdout của `producer`** đi vào **stdin của `consumer`**. Stderr của `producer` mặc định **không** đi qua pipe đó.

~~~mermaid
flowchart LR
    A["producer"] -->|"stdout / fd 1"| B["Pipe"]
    B -->|"stdin / fd 0"| C["consumer"]
    A -->|"stderr / fd 2"| D["Terminal hoặc đích stderr khác"]
    C -->|"stdout"| E["Terminal hoặc bước kế tiếp"]
    C -->|"stderr"| F["Terminal hoặc đích stderr khác"]
~~~

Ví dụ nhỏ:

~~~bash
printf '%s\n' one two three | wc -l
~~~

`printf` ghi ra ba dòng. `wc -l` đọc byte từ stdin, đếm ký tự xuống dòng và in kết quả:

~~~text
3
~~~

Bash **không lấy kết quả của `printf` làm tên lệnh mới**. Nó tạo một đường truyền dữ liệu giữa hai chương trình.

### Kiểm tra một lệnh có đọc stdin hay không

Nhiều tiện ích Unix đọc stdin nếu **không** nhận tên file:

~~~bash
printf '%s\n' alpha beta | sort
printf '%s\n' alpha beta | grep -F 'beta'
printf '%s\n' alpha beta | wc -l
~~~

Nhưng không phải chương trình nào cũng đọc stdin theo mặc định. Ví dụ `git status` thường lấy dữ liệu từ repository và các tham số riêng, không tự xử lý những dòng pipe vào stdin như một danh sách file. **Hợp đồng của lệnh nhận** quyết định dữ liệu có được tiêu thụ hay không.

## 3. Đọc từng phần của một pipeline

Xét:

~~~bash
printf '%s\n' warn error info error |
  grep -F 'error' |
  sort |
  uniq -c
~~~

Dòng dữ liệu đi qua các bước:

1. `printf` tạo bốn dòng: `warn`, `error`, `info`, `error`.
2. `grep -F 'error'` chỉ giữ hai dòng chứa chuỗi literal `error`.
3. `sort` sắp xếp các dòng được giữ.
4. `uniq -c` gộp các dòng **liền kề giống nhau** và in số lần xuất hiện.

Kết quả:

~~~text
      2 error
~~~

Ở đây dấu xuống dòng sau `|` được Bash hiểu là tiếp tục pipeline: shell đang chờ lệnh ở bên phải pipe. Vì vậy không nhất thiết phải thêm `\` ở cuối những dòng đã kết thúc bằng `|`.

### Tại sao phải có `sort` trước `uniq -c`?

`uniq` chỉ gộp những dòng **kề nhau**. Ví dụ:

~~~bash
printf '%s\n' apple banana apple | uniq -c
~~~

có thể in:

~~~text
      1 apple
      1 banana
      1 apple
~~~

Nhưng:

~~~bash
printf '%s\n' apple banana apple | sort | uniq -c
~~~

gộp hai dòng `apple` thành một nhóm:

~~~text
      2 apple
      1 banana
~~~

**Ý nghĩa pipeline phụ thuộc thứ tự các phép biến đổi.** Đổi `sort | uniq -c` thành `uniq -c | sort` là một bài toán khác.

## 4. Pipeline khác chuỗi lệnh `;`, `&&` và `||`

Bash có nhiều toán tử ghép lệnh. Chúng không thay thế cho nhau.

| Cú pháp | Quan hệ giữa hai lệnh | Dữ liệu stdout có tự nối vào stdin lệnh sau? |
| --- | --- | --- |
| `A \| B` | Nối luồng dữ liệu; các thành phần có thể chạy đồng thời | **Có**, stdout của A vào stdin B |
| `A ; B` | Thực hiện A rồi thực hiện B | **Không** |
| `A && B` | Chỉ chạy B nếu A thành công theo trạng thái shell | **Không** |
| `A \|\| B` | Chạy B nếu A thất bại theo trạng thái shell | **Không** |
| `A &` | Chạy A ở nền theo quy tắc shell | **Không** |

Ví dụ:

~~~bash
printf 'alpha\n' ; wc -l
~~~

Lệnh `wc -l` **không tự nhận** chuỗi `alpha`: nếu không có tệp đầu vào, nó có thể chờ stdin của terminal. Đây là ví dụ về **chạy nối tiếp**, không phải truyền dữ liệu.

Ngược lại:

~~~bash
printf 'alpha\n' | wc -l
~~~

là một pipeline thực sự: `wc` nhận dòng `alpha` qua stdin.

**Cần tránh nhầm:** `&&` và `||` quyết định **có gọi lệnh tiếp hay không dựa vào trạng thái**; dấu `|` quyết định **kết nối luồng**. Một script có thể kết hợp chúng có chủ đích, nhưng phải hiểu cách Bash tính trạng thái của toàn pipeline trước.

## 5. Không phải “lệnh đầu chạy xong rồi mới tới lệnh sau”

Một pipeline không nhất thiết hoạt động như hai bước xử lý tuần tự tạo tệp. Shell thường khởi chạy các thành phần để chúng **có thể hoạt động đồng thời**:

~~~bash
producer | filter | consumer
~~~

Khi `producer` ghi byte vào pipe:

- `filter` có thể đọc và xử lý khi có dữ liệu.
- `consumer` có thể bắt đầu nhận đầu ra của `filter` trước khi `producer` hoàn tất.
- Nếu một bước xử lý chậm, pipe có giới hạn bộ đệm và có thể khiến bước ghi **chờ**.
- Nếu một bước **tích lũy dữ liệu** trước khi trả kết quả, downstream có thể không thấy gì ngay lập tức.

~~~mermaid
flowchart LR
    P["Producer: ghi dữ liệu dần"] --> Q["Pipe có bộ đệm hữu hạn"]
    Q --> F["Filter: đọc / biến đổi"]
    F --> R["Pipe có bộ đệm hữu hạn"]
    R --> C["Consumer: đọc kết quả"]
~~~

Đây là cơ chế **streaming**, không phải lời hứa rằng mọi bước đều luôn tạo kết quả theo từng dòng ngay lập tức.

### `sort` có thể đợi nhiều dữ liệu

~~~bash
printf '%s\n' z a q | sort
~~~

`sort` cần biết thứ tự của dữ liệu; nó có thể đọc phần lớn hoặc toàn bộ đầu vào trước khi in. Vì vậy một pipeline có `sort` thường **không hiển thị từng dòng ngay khi producer xuất ra**.

Một số chương trình còn thay đổi **buffering** tùy stdout nối tới terminal hay pipe. Ví dụ chương trình dùng thư viện C có thể line-buffer stdout khi đi tới terminal nhưng block-buffer khi đi qua pipe. Nếu kết quả hiển thị chậm, nguyên nhân có thể là **buffering hoặc logic của chương trình**, không phải dấu `|` bị hỏng.

## 6. Stdout mới vào pipe; stderr mặc định đi đâu?

Thử một chương trình cố tình ghi cả hai luồng:

~~~bash
bash -c '
  printf "DATA\n"
  printf "WARNING\n" >&2
' | wc -l
~~~

Theo cơ chế mặc định, `wc -l` chỉ đếm **DATA** và in `1`. Dòng `WARNING` vẫn được ghi tới stderr của lệnh đầu, thường hiển thị trên terminal.

Đường đi:

~~~text
stdout: DATA\n     → pipe → wc -l → 1
stderr: WARNING\n  → terminal
~~~

Để đưa **cả stdout lẫn stderr** của lệnh đầu vào pipe, Bash cho phép:

~~~bash
bash -c '
  printf "DATA\n"
  printf "WARNING\n" >&2
' 2>&1 | wc -l
~~~

Trong ngữ cảnh thông thường, `wc -l` nhận hai dòng và in `2`. Cú pháp `2>&1` chuyển stderr về **đích stdout hiện tại** của lệnh đầu, lúc này là pipe.

Bash cũng có dạng viết tắt:

~~~bash
bash -c 'printf "DATA\n"; printf "WARNING\n" >&2' |& wc -l
~~~

`|&` kết nối stdout **và** stderr của lệnh bên trái vào pipe theo ngữ nghĩa Bash.

### Khi nào không nên trộn stderr và stdout?

Ví dụ một script chỉ muốn lọc dữ liệu JSON từ stdout:

~~~bash
generate-json | jq -r '.items[]'
~~~

Nếu `generate-json` còn in cảnh báo ra stderr, việc gộp stderr vào pipe có thể khiến `jq` nhận **văn bản không phải JSON** và thất bại. Khi dữ liệu có định dạng máy đọc, **thường nên giữ stderr tách riêng** để không làm hỏng đầu vào downstream.

`jq` ở ví dụ này là tiện ích tùy chọn và `generate-json` chỉ là tên chương trình minh họa. Dùng lệnh tương ứng với môi trường có thật.

## 7. Redirection và pipeline tương tác ra sao?

Shell không chỉ có `|`; nó còn có `>`, `<`, `2>` và các cách mở tệp/đổi file descriptor khác. Một redirection tại thành phần pipeline có thể **thay đổi đường mà pipe dự định sử dụng**.

So sánh:

~~~bash
producer | consumer
~~~

với:

~~~bash
producer > output.txt | consumer
~~~

Ở câu lệnh thứ hai, stdout của `producer` được chuyển **vào `output.txt` thay vì pipe**. `consumer` thường không nhận được dữ liệu stdout của producer và có thể đọc EOF.

Để vừa giữ dữ liệu trong tệp vừa chuyển tiếp pipeline, dùng `tee`:

~~~bash
producer | tee output.txt | consumer
~~~

`tee` nhận stdin, ghi bản sao vào `output.txt` và tiếp tục ghi dữ liệu qua stdout vào `consumer`.

### Chuyển hướng riêng stderr của producer

~~~bash
producer 2> errors.log | consumer
~~~

Đường stdout vẫn đi vào pipe. Stderr được ghi vào tệp `errors.log`. Điều này hữu ích khi cần **giữ log lỗi nhưng không làm hỏng dữ liệu**.

Lưu ý:

- `> output.txt` thường **tạo mới hoặc ghi đè** tệp đã có theo quy tắc shell và thiết lập như `noclobber`.
- `>> output.txt` là **nối thêm** nội dung, không phải tạo một tệp mới từ đầu.
- `2> errors.log` có thể ghi đè log cũ; `2>> errors.log` nối thêm.
- Nếu producer hoặc consumer thất bại khi mở redirection, pipeline có thể không diễn ra như mong muốn.

Không dùng cùng một đường dẫn vừa làm **tệp đầu vào** vừa làm **đích bị truncate** của pipeline nếu không kiểm soát rõ thứ tự: có thể xóa dữ liệu đầu vào trước khi chương trình kịp đọc.

## 8. `tee`: giữ bản sao mà không ngắt luồng

`tee` được thiết kế để lấy một luồng stdin rồi ghi ra **stdout** và **một hoặc nhiều tệp**.

~~~bash
printf '%s\n' alpha beta gamma |
  tee captured.txt |
  grep -F 'beta'
~~~

Thông thường:

- `captured.txt` chứa cả ba dòng.
- `grep` chỉ in `beta` ra terminal.
- Nếu `tee` không gặp lỗi ghi, dữ liệu tới downstream là dữ liệu nó đã nhận trên stdin.

~~~mermaid
flowchart LR
    A["Producer"] --> T["tee captured.txt"]
    T --> F["captured.txt"]
    T --> P["Pipe đến grep"]
    P --> U["Terminal"]
~~~

### Khi cần log nội dung đi qua pipeline

~~~bash
mytool --list |
  tee run-output.log |
  wc -l
~~~

Mục đích là vừa **lưu dữ liệu stdout để kiểm tra**, vừa cho `wc` đếm dòng. Nếu có dữ liệu nhạy cảm, đừng ghi log không kiểm soát. Chọn đường dẫn, quyền truy cập và vòng đời tệp phù hợp.

`tee` không tự đảm bảo mọi nhánh downstream thành công. Nếu một consumer đóng pipe sớm, `tee` có thể nhận lỗi ghi hoặc tín hiệu liên quan; cách tiện ích xử lý các lỗi này tùy triển khai và tùy chọn của `tee`.

## 9. Đếm dòng, đếm byte và lọc dữ liệu đúng cách

Một pipeline có thể mang **dữ liệu text hoặc byte**. Chọn lệnh thống kê phù hợp:

~~~bash
printf 'abc\nxyz\n' | wc -l
printf 'abc\nxyz\n' | wc -c
~~~

Trên hệ dùng ký tự ASCII cho dữ liệu ví dụ, lần lượt là:

~~~text
2
8
~~~

- `wc -l` đếm **số ký tự newline** trong dữ liệu, không trực tiếp đếm “số bản ghi hợp lệ”.
- `wc -c` đếm **byte**.
- `wc -m` trên những triển khai hỗ trợ đếm **ký tự** theo locale, có thể khác byte đối với UTF-8.

Nếu dòng cuối không có ký tự newline:

~~~bash
printf 'alpha' | wc -l
~~~

kết quả thường là `0`, mặc dù dữ liệu có chữ `alpha`. Vì vậy khi nói “đếm dòng”, hãy xác định định nghĩa dòng có cần newline cuối hay không.

### `grep` lọc, không sửa luồng chẩn đoán

~~~bash
printf '%s\n' error warning error |
  grep -F 'error' |
  wc -l
~~~

`grep -F` tìm **chuỗi literal** thay vì diễn giải mẫu như regular expression. Trong trường hợp này có hai dòng phù hợp.

Nếu cần tránh trường hợp mẫu bắt đầu bằng dấu `-` bị xem là tùy chọn, các phiên bản `grep` thông dụng hỗ trợ `--`:

~~~bash
pattern='-ERROR'
printf '%s\n' 'a-ERROR' 'OK' |
  grep -F -- "$pattern"
~~~

Dấu `"$pattern"` giữ mẫu thành một đối số. `--` là quy ước được nhiều CLI hỗ trợ, nhưng không phải mọi CLI trên mọi hệ đều nhận tùy chọn này.

## 10. Quoting trong pipeline vẫn tuân theo quy tắc shell

Pipe **không sửa** lỗi phân tách đối số do quoting:

~~~bash
file='/tmp/my reports/input.log'

# Đúng nếu file tồn tại:
cat -- "$file" | grep -F 'ERROR'
~~~

`"$file"` đảm bảo giá trị đường dẫn chứa khoảng trắng là **một đối số** của `cat`. Nếu viết `cat -- $file`, Bash có thể chia thành nhiều đối số.

### Giữ dữ liệu là dữ liệu

Một chuỗi sinh ra từ pipeline **không tự trở thành lệnh shell**:

~~~bash
printf '%s\n' 'echo hello; whoami' | cat
~~~

Lệnh `cat` chỉ in nội dung được nhận. Nó không thực thi `echo hello` hoặc `whoami`. Tuy nhiên nếu bạn viết logic như:

~~~bash
# Không làm với input không tin cậy:
# eval "$(untrusted-producer)"
~~~

bạn đang yêu cầu Bash **phân tích lại nội dung như mã shell**, có nguy cơ command injection. Hãy định nghĩa hợp đồng đầu vào rõ ràng, dùng parser dữ liệu hoặc các đối số riêng.

### Không cần bao quanh dấu pipe bằng nháy

~~~bash
printf '%s\n' alpha | wc -l
~~~

Dấu `|` là **toán tử cú pháp**. Nếu viết:

~~~bash
printf '%s\n' 'alpha | wc -l'
~~~

thì phần `| wc -l` chỉ là **dữ liệu literal**, không tạo pipeline.

## 11. Exit status mặc định của pipeline Bash

Đây là phần bắt buộc hiểu trước khi viết script đáng tin cậy.

Trong Bash, **nếu không bật `pipefail`**, exit status của toàn pipeline thông thường là **exit status của lệnh cuối cùng**.

Ví dụ:

~~~bash
bash -c 'exit 7' | cat
pipeline_status=$?
printf 'pipeline_status=%s\n' "$pipeline_status"
~~~

`bash -c 'exit 7'` trả `7`; `cat` chỉ đọc EOF rồi thường kết thúc với `0`. Vì thế toàn pipeline có thể được xem là thành công:

~~~text
pipeline_status=0
~~~

Điều này **không** có nghĩa các thành phần đều thành công.

### Tại sao điều này nguy hiểm trong automation?

~~~bash
generate-report | gzip > report.gz
~~~

Nếu `generate-report` thất bại nhưng `gzip` tạo được một tệp nén rỗng hoặc chưa đầy đủ rồi thoát `0`, script có thể kết luận nhầm toàn pipeline thành công nếu chỉ kiểm tra mã thoát mặc định.

**Lưu ý:** Trong các ví dụ về pipeline, file hoặc ứng dụng có thể còn bị ảnh hưởng bởi lỗi mở redirection, filesystem hoặc giới hạn tài nguyên; vì vậy kiểm tra lỗi toàn diện cần xem cả từng bước lẫn tệp đầu ra.

## 12. `PIPESTATUS`: xem trạng thái từng thành phần trong Bash

Bash có mảng đặc biệt `PIPESTATUS`. Ngay sau một pipeline foreground, nó chứa exit status của từng thành phần **theo thứ tự từ trái sang phải**.

Ví dụ:

~~~bash
bash -c 'exit 7' | cat
statuses=("${PIPESTATUS[@]}")

printf 'So thanh phan: %s\n' "${#statuses[@]}"
printf 'Cac ma thoat: %s\n' "${statuses[*]}"
~~~

Dự kiến:

~~~text
So thanh phan: 2
Cac ma thoat: 7 0
~~~

**Vì sao phải lưu ngay?** `PIPESTATUS` được cập nhật khi Bash thực thi lệnh tiếp theo. Ngay cả một phép gán hoặc `printf` sau pipeline cũng có thể thay thế thông tin bạn định xem. Do đó:

~~~bash
producer | consumer
statuses=("${PIPESTATUS[@]}")
~~~

là mẫu thuận tiện khi muốn giữ trạng thái các bước để phân tích sau.

**Không làm theo thứ tự sau nếu cần cả mảng trạng thái:**

~~~bash
producer | consumer
# status=$?          # Một lệnh mới, có thể làm PIPESTATUS thay đổi.
# echo "${PIPESTATUS[*]}"  # Có thể không còn là trạng thái của pipeline.
~~~

`PIPESTATUS` là tính năng của **Bash**, không phải mảng dùng chung của POSIX `sh` hoặc PowerShell.

## 13. `pipefail`: phát hiện lỗi của các thành phần trước

Trong Bash:

~~~bash
set -o pipefail
~~~

khi bật, exit status của một pipeline thông thường sẽ là **mã thoát của lệnh ngoài cùng bên phải có mã khác 0**; nếu **tất cả** thành công, pipeline trả `0`.

~~~bash
set -o pipefail

bash -c 'exit 7' | cat
status=$?

printf 'pipefail_status=%s\n' "$status"
~~~

Dự kiến:

~~~text
pipefail_status=7
~~~

So với `PIPESTATUS`:

| Cách xem | Bạn nhận được gì? |
| --- | --- |
| `$?` mặc định | Mã thoát của **lệnh cuối cùng** trong pipeline |
| `$?` khi bật `pipefail` | Mã thoát của thành phần lỗi ngoài cùng bên phải, hoặc `0` nếu tất cả thành công |
| `PIPESTATUS` (Bash) | **Danh sách mã thoát của từng thành phần** ngay sau pipeline |

### `set -euo pipefail` có nghĩa gì?

Một cấu hình phổ biến trong Bash script:

~~~bash
set -euo pipefail
~~~

- `-e` (`errexit`): trong những ngữ cảnh nhất định, thoát khi lệnh trả trạng thái thất bại; có nhiều ngoại lệ.
- `-u` (`nounset`): báo lỗi ở nhiều trường hợp đọc biến chưa được gán.
- `-o pipefail`: thay đổi cách tổng hợp exit status của pipeline.

Không nên hiểu `set -e` là “mọi lỗi đều luôn được phát hiện”. Các điều kiện `if`, `while`, danh sách `&&`/`||`, command substitution và những ngữ cảnh khác có quy tắc đặc biệt. Đối với hành động quan trọng, kiểm tra kết quả một cách tường minh.

### Khi không khớp cũng là một mã khác 0

`grep` thường trả:

- `0`: tìm thấy ít nhất một dòng phù hợp;
- `1`: **không có dòng phù hợp**;
- giá trị khác lớn hơn 1: lỗi theo quy tắc tiện ích/triển khai.

Vì thế:

~~~bash
set -o pipefail
printf '%s\n' alpha beta | grep -F gamma | wc -l
status=$?
~~~

`wc` có thể in `0`, nhưng pipeline trả trạng thái khác 0 vì `grep` **không tìm thấy kết quả**. Điều đó không nhất thiết là lỗi hệ thống; ứng dụng của bạn phải quyết định “không khớp” là điều kiện hợp lệ hay thất bại.

Đừng tùy tiện thêm `|| true` vào mọi pipeline: nó có thể **che cả lỗi thực sự**. Nếu không khớp là bình thường, hãy xử lý rõ từng trạng thái hoặc dùng một bộ lọc có hợp đồng trạng thái phù hợp.

## 14. Early exit, `head` và `SIGPIPE`

Một consumer có thể ngừng đọc **trước khi producer ghi hết dữ liệu**. Ví dụ:

~~~bash
seq 1 100000 | head -n 3
~~~

`head` đọc đủ ba dòng rồi có thể đóng đầu đọc. Producer còn ghi vào pipe đã bị đóng có thể nhận **SIGPIPE** hoặc lỗi **broken pipe**. Shell có thể biểu diễn việc kết thúc vì tín hiệu bằng một exit status khác 0, thường là `128 + số tín hiệu`; với SIGPIPE trên nhiều hệ Unix, con số thường thấy là `141`. **Không dựa cứng vào 141 ở mọi nền tảng.**

Điều này có hệ quả:

- Khi chỉ cần vài dòng đầu, `head` kết thúc sớm là hành vi **có chủ đích**.
- Khi bật `pipefail`, pipeline có thể mang trạng thái khác 0 do producer nhận SIGPIPE dù consumer đã nhận đủ dữ liệu mong muốn.
- Nếu producer phải hoàn tất một công việc có tác dụng phụ, **đừng** dùng một consumer đóng sớm mà vẫn kỳ vọng producer chắc chắn chạy hết.

### Phân biệt lỗi dữ liệu và đóng luồng có chủ đích

Không phải trường hợp SIGPIPE nào cũng là sự cố. Nhưng cũng không nên bỏ qua mọi SIGPIPE, vì nó có thể xuất hiện do lỗi hoặc do downstream thoát bất thường. Khi triển khai, hãy xác định:

1. Consumer có được phép ngừng đọc sớm không?
2. Producer có cần hoàn thành tất cả dữ liệu/tác dụng phụ không?
3. Exit status nào được xem là thành công theo hợp đồng?
4. Có cần đổi thiết kế để tránh lệnh đọc sớm không?

`pipefail` giúp **quan sát** trạng thái, không tự đưa ra kết luận nghiệp vụ thay bạn.

## 15. Pipeline và vòng `while read`: bẫy subshell

Bash có một đặc điểm dễ gây nhầm: nhiều thành phần pipeline chạy trong **môi trường subshell**.

~~~bash
count=0

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    ((count += 1))
  done

printf 'count=%s\n' "$count"
~~~

Trong cấu hình Bash thông dụng, `while` ở phía phải pipe chạy trong subshell; biến `count` của **shell cha** vì thế có thể vẫn là `0`.

### Một cách tránh phụ thuộc vào subshell

Bash hỗ trợ process substitution:

~~~bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf '%s\n' alpha beta)

printf 'count=%s\n' "$count"
~~~

Trong cấu hình thông thường, `count=2` vì **vòng lặp chạy trong shell hiện tại**, còn `printf` tạo dữ liệu cho đầu vào của vòng lặp.

Nhưng hãy nhớ: **mã thoát của producer bên trong `<(...)` không tự được tổng hợp vào mã thoát của vòng `while`**. Nếu cần kiểm tra thành công của producer, hãy thiết kế kiểm soát tiến trình/đầu vào riêng.

### Ngoại lệ `lastpipe`

Bash có tùy chọn `lastpipe`; trong những điều kiện phù hợp, khi job control không bật, phần tử cuối của pipeline có thể chạy trong shell hiện tại. Vì vậy phát biểu “mọi vòng lặp phía sau pipe luôn chạy subshell” **không hoàn toàn chính xác**.

Đối với script cần tương thích nhiều môi trường, không nên dựa ngầm vào `lastpipe`. Chọn một mô hình rõ ràng, như truyền kết quả qua stdout, dùng redirection hoặc process substitution nếu interpreter hỗ trợ.

## 16. Tên tệp không phải lúc nào cũng phân tách được bằng newline

Một lỗi thực tế là xử lý tên file bằng dòng:

~~~bash
# Không an toàn cho mọi tên file Unix:
find . -type f | while read file; do
  printf 'Found: %s\n' "$file"
done
~~~

Tên file Unix có thể chứa **dấu cách**, **tab** và cả **ký tự newline**. Dùng mỗi dòng làm một tên tệp sẽ sai khi tên tệp có newline; `read` không có `-r` còn có thể xử lý backslash ngoài ý muốn.

### Dùng byte NUL làm delimiter khi phù hợp

Trong Bash với tiện ích `find` hỗ trợ `-print0`:

~~~bash
find . -type f -print0 |
  while IFS= read -r -d '' path; do
    printf 'File: %q\n' "$path"
  done
~~~

- `-print0` gửi mỗi tên file và một byte **NUL** làm dấu kết thúc.
- `IFS=` tránh xử lý khoảng trắng theo quy tắc IFS khi đọc.
- `read -r` giữ backslash literal.
- `-d ''` trong Bash đọc đến NUL.
- `printf '%q'` giúp in tên file ở dạng dễ quan sát các ký tự đặc biệt.

**Không phải chương trình nào cũng nhận dữ liệu NUL-delimited.** Có những tiện ích hỗ trợ `-0` hoặc `-z`, nhưng tùy chương trình và nền tảng. Khi dùng `xargs -0`, `sort -z` hoặc các tùy chọn tương tự, hãy xác nhận bản tiện ích có hỗ trợ.

Vì biến chuỗi Bash không chứa byte NUL một cách thông thường, đừng dùng command substitution `$(find ... -print0)` để “gom dữ liệu NUL” rồi phân tích lại như một chuỗi.

## 17. Pipeline là byte stream, không phải danh sách đối tượng Bash

Một pipeline của các công cụ Unix thông thường chuyển **byte** qua pipe. Nó không tự lưu “mỗi dòng là một đối tượng”, cũng không bảo tồn kiểu số hay bảng dữ liệu của ngôn ngữ.

Ví dụ:

~~~bash
printf '%s\n' 12 3 | sort
~~~

`sort` mặc định sắp xếp theo quy tắc chuỗi/collation, nên với locale phù hợp có thể ra:

~~~text
12
3
~~~

Nếu muốn sắp xếp theo giá trị số:

~~~bash
printf '%s\n' 12 3 | sort -n
~~~

thông thường ra:

~~~text
3
12
~~~

Cùng một byte stream nhưng **logic của chương trình nhận** quyết định kết quả. Đừng giả định dữ liệu text `12` tự thành số nguyên khi truyền qua pipe.

### Locale và encoding cũng ảnh hưởng

~~~bash
LC_ALL=C sort input.txt
~~~

`LC_ALL=C` khiến `sort` dùng quy tắc locale C trong lời gọi cụ thể. Nếu các bước sắp xếp/so sánh dùng locale khác nhau, thứ tự có thể khác. Điều này đặc biệt quan trọng khi `sort` cung cấp dữ liệu cho `uniq` hoặc `comm`.

Với dữ liệu UTF-8 hoặc dữ liệu nhị phân, cần xác định chương trình downstream mong **bytes**, **text với encoding nào**, hay **bản ghi phân tách theo delimiter nào**. Pipeline không tự chuyển đổi định dạng cho bạn.

## 18. PowerShell: pipeline giữa cmdlet thường truyền đối tượng

Trong PowerShell, biểu thức:

~~~powershell
Get-Process |
    Sort-Object CPU -Descending |
    Select-Object -First 5 Name, CPU
~~~

thường chuyển **các đối tượng tiến trình** giữa cmdlet. `Sort-Object` có thể đọc thuộc tính `CPU`; `Select-Object` tạo đối tượng kết quả có các thuộc tính đã chọn. Đây không đơn giản là cắt chuỗi hiển thị trên terminal.

~~~mermaid
flowchart LR
    G["Get-Process: đối tượng Process"] --> S["Sort-Object theo thuộc tính CPU"]
    S --> P["Select-Object: Name, CPU"]
    P --> O["Các đối tượng kết quả / formatter"]
~~~

### Ví dụ lọc bằng thuộc tính

~~~powershell
Get-ChildItem -LiteralPath '.' -File |
    Where-Object { $_.Length -gt 1024 } |
    Select-Object Name, Length
~~~

PowerShell lọc theo thuộc tính `Length` (số byte của tệp) của mỗi đối tượng, thay vì tách cột bằng dấu cách từ output của `ls`.

### Success stream mới vào pipeline

Các cmdlet PowerShell dùng nhiều luồng logic: success, error, warning, verbose, debug, information. Theo mặc định, `|` chuyển **success output** sang bước tiếp theo; error/warning có thể hiển thị riêng.

~~~powershell
Write-Output 'DATA' | ForEach-Object { $_.ToLowerInvariant() }
~~~

Trong ví dụ này, `ForEach-Object` nhận chuỗi `DATA` qua pipeline và tạo `data`.

Nếu cố tình gộp error stream vào success stream bằng `2>&1`, downstream có thể nhận **đối tượng thông báo lỗi**, không chỉ chuỗi dữ liệu. Bởi vậy đừng tự động gộp lỗi vào luồng dữ liệu máy đọc.

### Native executable trong PowerShell

Một chương trình như `git`, `python` hoặc `grep` (khi đã cài) không nhận đối tượng pipeline theo cùng metadata cmdlet. PowerShell phải **chuyển đổi dữ liệu giữa pipeline PowerShell và stdin/stdout của native process**.

Các phiên bản PowerShell khác nhau có khác biệt về encoding, chuyển đối số native và bảo toàn luồng byte. Đặc biệt, PowerShell 7.4 cải thiện cách giữ dữ liệu byte trong một số tình huống nối **native command với native command**. Không mặc định một pipeline PowerShell và pipeline Bash là tương đương ở mức byte trên mọi phiên bản.

**Nguyên tắc:** Khi cả hai bước là cmdlet, hãy tư duy bằng **đối tượng và thuộc tính**. Khi có chương trình native, hãy kiểm tra **định dạng stdin/stdout, encoding, argv và mã thoát** của chính executable đó.

## 19. Windows Command Prompt và tính tương thích shell

Command Prompt của Windows cũng có toán tử pipe:

~~~bat
type input.txt | findstr /i "error"
~~~

- `type` in nội dung tệp ở chế độ text theo quy tắc `cmd.exe`.
- `findstr /i` lọc dòng có mẫu không phân biệt hoa/thường.
- Pipe kết nối đầu ra của phần bên trái với đầu vào bên phải theo cơ chế của Command Prompt.

Nhưng điều đó không có nghĩa mọi cú pháp Bash đều hoạt động trong `cmd.exe`:

- `grep`, `sort`, `uniq` không luôn được cài sẵn hoặc có cùng tùy chọn.
- `PIPESTATUS` là biến mảng **của Bash**, không tồn tại theo cùng cách trong batch.
- `set -o pipefail` không phải tùy chọn của `cmd.exe`.
- Cú pháp quoting, biến môi trường (`%NAME%`) và mở rộng biến khác Bash.

### POSIX `sh` và Bash

Các pipeline cơ bản `A | B` là một phần của POSIX shell và khá di động. Tuy nhiên:

| Tính năng | Bash | POSIX `sh` |
| --- | --- | --- |
| `A \| B` | Có | Có |
| Redirection `2>&1` | Có | Có |
| Mã thoát mặc định từ lệnh cuối | Có | Có theo quy tắc pipeline thông thường |
| `set -o pipefail` | Có | **Không được POSIX `sh` bảo đảm** |
| Mảng `PIPESTATUS` | Có | Không |
| `|&` cho stdout + stderr | Có | Không được bảo đảm |
| `< <(...)` với process substitution | Có | Không thuộc POSIX `sh` |
| `read -d ''` | Có trong Bash | Không được bảo đảm |

Nếu dùng tính năng riêng của Bash, hãy khai báo interpreter thích hợp và chạy bằng Bash:

~~~bash
#!/usr/bin/env bash
set -o pipefail
~~~

Không gọi `sh script.sh` rồi kỳ vọng shell sẽ chuyển sang Bash chỉ vì shebang.

## 20. Viết pipeline trong script CI có kiểm soát lỗi

Một ví dụ tự chứa: cần đọc file log, chọn những dòng chứa chuỗi `[ERROR]` và ghi các dòng duy nhất vào tệp kết quả.

Script Bash minh họa:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
  printf 'Cach dung: %s INPUT_LOG OUTPUT_FILE\n' "$0" >&2
  exit 2
fi

input=$1
output=$2

if [[ ! -f "$input" ]]; then
  printf 'Input khong phai tep thuong: %s\n' "$input" >&2
  exit 2
fi

if [[ "$input" == "$output" ]]; then
  printf 'Khong duoc ghi de len tep input\n' >&2
  exit 2
fi

# awk trả 0 khi không có dòng khớp, phù hợp với hợp đồng
# "không có lỗi được ghi trong log" là kết quả rỗng hợp lệ.
if cat -- "$input" |
   awk 'index($0, "[ERROR]") > 0 { print }' |
   LC_ALL=C sort -u > "$output"; then
  printf 'Da tao bao cao: %s\n' "$output"
else
  status=$?
  printf 'Pipeline tao bao cao that bai: %s\n' "$status" >&2
  exit "$status"
fi
~~~

Ví dụ cần `cat`, `awk`, `sort` và Bash trên Unix-like. Các chi tiết:

1. `set -o pipefail` giúp pipeline trả khác 0 nếu `cat`, `awk` hoặc `sort` gặp lỗi theo quy tắc Bash.
2. `"$input"` và `"$output"` bảo vệ khoảng trắng trong đường dẫn.
3. `awk` dùng `index` để lọc **chuỗi literal `[ERROR]`**, không phải regex. Nếu không có dòng phù hợp, nó có thể kết thúc `0` theo hợp đồng thường dùng của `awk`.
4. `sort -u` sắp xếp và loại các dòng giống nhau. Thứ tự kết quả có thể khác thứ tự xuất hiện đầu tiên trong log.
5. `> "$output"` tạo/ghi đè file kết quả. **Không sử dụng output là cùng file/inode với input**, kể cả qua symlink hoặc hard link. Điều kiện so sánh chuỗi đường dẫn ở ví dụ chỉ bắt được hai tên **giống hệt**, không phát hiện tất cả alias đường dẫn.
6. `if ...; then ... else ...` xử lý rõ trạng thái thất bại; không giấu lỗi bằng `|| true`.

Nếu output là dữ liệu quan trọng, nên tạo tệp tạm cùng filesystem, kiểm tra thành công toàn bộ pipeline, rồi **đổi tên atomically khi phù hợp** thay vì ghi đè đích ngay từ đầu. Đây là yêu cầu độ tin cậy nâng cao, không phải hành vi mà dấu pipe tự cung cấp.

### Nếu cần giữ stderr vào log

Có thể thay bước tạo báo cáo bằng logic định tuyến riêng để ghi stderr ra tệp, nhưng đừng trộn stderr vào file đầu ra dữ liệu. Hãy kiểm soát quyền tệp log và tránh ghi thông tin nhạy cảm.

## 21. Quy trình chẩn đoán pipeline bị sai

Khi một pipeline đưa ra kết quả lạ, hãy kiểm tra theo thứ tự sau:

1. **Tách từng bước:** chạy producer riêng để xác định đúng đầu ra.
2. **Kiểm tra stderr:** lỗi của producer có bị ẩn hoặc bị trộn vào stdin downstream không?
3. **Kiểm tra stdin contract:** consumer có thật sự đọc từ stdin, hay nó cần tên tệp/tùy chọn cụ thể?
4. **Kiểm tra ranh giới dữ liệu:** newline, byte NUL, encoding, cột CSV hay JSON?
5. **Kiểm tra thứ tự lọc/sắp xếp:** `sort`, `uniq`, `grep` có đang được sắp theo đúng logic không?
6. **Kiểm tra buffering:** bước nào đợi EOF hoặc giữ dữ liệu trước khi in?
7. **Kiểm tra trạng thái:** cần mã thoát của lệnh cuối, toàn pipeline với `pipefail` hay từng thành phần qua `PIPESTATUS`?
8. **Kiểm tra side effect:** có tệp nào bị truncate, ghi đè hoặc đối số đường dẫn nào bị split không?
9. **Kiểm tra shell:** Bash, Dash, PowerShell hay cmd.exe đang diễn giải cú pháp?
10. **Kiểm tra thực nghiệm nhỏ:** dùng `printf` tạo vài dòng mẫu có kết quả dự kiến, trước khi dùng dữ liệu thật.

### Công cụ debug hữu ích trong Bash

~~~bash
# In dữ liệu có khung để xem từng dòng:
printf '%s\n' 'alpha beta' 'gamma' |
  while IFS= read -r line; do
    printf 'line=<%s>\n' "$line"
  done
~~~

Đầu ra:

~~~text
line=<alpha beta>
line=<gamma>
~~~

Với script có thể tin cậy:

~~~bash
bash -n ./script.sh   # Chỉ kiểm tra cú pháp
bash -x ./script.sh   # Theo dõi các bước shell thực thi
~~~

`bash -x` có thể in giá trị biến và các đối số nhạy cảm ra stderr. Không bật tracing tùy tiện trên job có secrets; với pipeline, hãy chú ý trace output cũng là một **luồng riêng** chứ không nhất thiết đi vào pipe dữ liệu.

## 22. Sai lầm thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `wc -l` in 0 dù có văn bản | Đầu vào không có newline cuối | Hiểu `wc -l` đếm newline, kiểm tra dữ liệu |
| `uniq -c` không gộp toàn bộ từ trùng | Các dòng trùng không kề nhau | `sort \| uniq -c` nếu mục tiêu gộp toàn bộ |
| Warning không được `grep` lọc | Warning nằm ở stderr, không qua pipe | Giữ riêng hoặc gộp `2>&1` có chủ đích |
| JSON parser lỗi sau khi dùng `2>&1 \|` | Stderr bị trộn vào stdout | Giữ stderr ngoài kênh dữ liệu cấu trúc |
| Consumer nhận EOF, không có dòng | Stdout producer bị chuyển `> file` thay vì pipe | Dùng `tee` nếu muốn cả tệp và pipeline |
| Pipeline trả 0 nhưng producer lỗi | Mặc định Bash dùng status của lệnh cuối | `pipefail` hoặc `PIPESTATUS` |
| Pipeline báo khác 0 dù chỉ cần vài dòng đầu | Consumer đóng sớm, producer gặp SIGPIPE | Xác định hợp đồng early exit, không bỏ lỗi máy móc |
| Biến đếm sau vòng `while read` vẫn 0 | Vòng lặp ở subshell của pipeline | Tính bằng stdout, process substitution hoặc thiết kế khác |
| Đường dẫn chứa dấu cách bị tách | Tham chiếu biến không quote | Dùng `"$file"` |
| Tên file có newline bị đọc sai | Dùng newline làm delimiter | `find -print0` + `read -d ''` khi môi trường hỗ trợ |
| PowerShell mất thuộc tính khi lọc dạng text | Đang xử lý output hiển thị thay vì object | Dùng cmdlet và `Where-Object` trên thuộc tính |
| `sh` báo không hiểu `pipefail` | Dùng tính năng Bash trong shell POSIX khác | Chạy đúng Bash hoặc chọn phương án portable |

## 23. Bài tập thực hành có đáp án

### Bài 1 — Đếm dòng

Dự đoán:

~~~bash
printf '%s\n' one two three | wc -l
~~~

**Đáp án:** `3` vì dữ liệu có ba ký tự newline.

### Bài 2 — Tại sao `uniq` chưa đủ?

~~~bash
printf '%s\n' a b a | uniq -c
~~~

**Câu hỏi:** Vì sao hai chữ `a` không được gộp?

**Đáp án:** `uniq` chỉ xem các dòng liền kề. Để gộp cùng nội dung, dùng `sort | uniq -c` khi thứ tự dữ liệu không cần giữ nguyên.

### Bài 3 — Thử stderr

~~~bash
bash -c 'printf "OK\n"; printf "ERROR\n" >&2' | wc -l
~~~

**Câu hỏi:** `wc` đếm bao nhiêu dòng?

**Đáp án:** Thông thường là `1` vì chỉ stdout `OK` vào pipe; `ERROR` đi stderr. Nếu muốn đếm cả hai, dùng `2>&1 | wc -l` hoặc `|& wc -l` trong Bash.

### Bài 4 — Khác biệt giữa pipe và `&&`

**Câu hỏi:** `A | B` và `A && B` khác nhau thế nào?

**Đáp án:** `A | B` chuyển **stdout A** vào **stdin B**; `A && B` chỉ chạy B khi A thành công, **không tự truyền dữ liệu**. Trong pipeline, shell có thể chạy A/B đồng thời, còn `&&` biểu diễn điều kiện thực thi.

### Bài 5 — Mã thoát của pipeline

~~~bash
bash -c 'exit 9' | cat
status=$?
~~~

**Câu hỏi:** Với `pipefail` tắt, `status` là gì? Khi bật `pipefail`?

**Đáp án:** Thông thường là `0` khi `pipefail` tắt vì `cat` thành công; là `9` khi bật `pipefail`. Cần xem `PIPESTATUS` **ngay sau pipeline** nếu muốn mã từng thành phần.

### Bài 6 — Truyền dữ liệu qua file và pipe

Cho:

~~~bash
producer > result.txt | consumer
~~~

**Câu hỏi:** Vì sao consumer có thể không nhận dữ liệu?

**Đáp án:** Redirection `> result.txt` của producer thay stdout khỏi pipe. Nếu muốn vừa lưu tệp vừa truyền consumer, dùng `producer | tee result.txt | consumer`.

### Bài 7 — Vòng lặp mất biến đếm

Tại sao biến `count` bên ngoài có thể không đổi?

~~~bash
count=0
printf '%s\n' a b | while read -r line; do
  ((count += 1))
done
~~~

**Đáp án:** Trong Bash thông dụng, vòng `while` này có thể chạy ở **subshell**. Dùng process substitution `while ...; done < <(printf ...)` nếu đang dùng Bash và cần cập nhật biến shell cha, hoặc thay thiết kế bằng một kết quả stdout rõ ràng.

### Bài 8 — PowerShell pipeline có gì khác?

~~~powershell
Get-ChildItem -File |
    Where-Object { $_.Length -gt 1024 }
~~~

**Câu hỏi:** `Where-Object` đang xem chuỗi từ màn hình hay thuộc tính của một đối tượng?

**Đáp án:** Trong pipeline cmdlet PowerShell, nó thường nhận **đối tượng file** và kiểm tra thuộc tính `Length` kiểu số. Không nên tự tách text hiển thị như đang xử lý output của một lệnh Unix.

### Bài 9 — Phân biệt không khớp và lỗi

~~~bash
set -o pipefail
printf '%s\n' apple banana | grep -F mango | wc -l
status=$?
~~~

**Câu hỏi:** Tại sao `wc` có thể in 0 trong khi `status` khác 0?

**Đáp án:** `grep` không tìm thấy `mango` nên thường trả `1`, còn `wc` đếm 0 dòng thành công. `pipefail` khiến trạng thái không khớp của `grep` được phản ánh trong pipeline. Ứng dụng phải tự quyết định “không khớp” có phải lỗi nghiệp vụ hay không.

### Bài 10 — Đầu ra bị trộn

Một lệnh in JSON ở stdout và cảnh báo ở stderr. Bạn định cho stdout đi vào chương trình đọc JSON.

**Câu hỏi:** Nên dùng `producer | json-parser` hay `producer 2>&1 | json-parser`?

**Đáp án:** Thông thường nên dùng `producer | json-parser` để chỉ gửi **JSON ở stdout**. Gộp stderr có thể đưa cảnh báo không phải JSON vào parser và gây lỗi. Có thể redirect stderr vào một log riêng nếu cần điều tra.

## 24. Ghi nhớ

**Dấu pipe `|` nối stdout của lệnh phía trước vào stdin của lệnh phía sau.** Nó tạo **đường truyền dữ liệu**, không đơn thuần nối thời gian chạy và cũng không tự chuyển stderr. Bạn có thể xây pipeline nhiều bước với `grep`, `sort`, `uniq`, `wc`; dùng `tee` khi cần **vừa lưu dữ liệu vừa chuyển tiếp**.

Trong Bash, pipeline mặc định trả **mã thoát lệnh cuối**, dễ che lỗi producer. Sử dụng `PIPESTATUS` hoặc `set -o pipefail` khi cần biết lỗi các thành phần, đồng thời xử lý riêng trường hợp **không khớp của grep**, consumer đóng sớm và `SIGPIPE`. Cần nhớ pipeline có thể dùng subshell, các chương trình có thể buffer dữ liệu và output text không tự bảo đảm delimiter hay encoding.

Trong **PowerShell**, pipeline giữa cmdlet thường truyền **đối tượng có thuộc tính**, còn chương trình native dùng các luồng I/O và quy tắc argv riêng. Khi tự động hóa, hãy luôn xác định **shell**, **dạng dữ liệu**, **luồng stdout/stderr**, **cách xử lý lỗi** và **đường dẫn/đối số** trước khi ghép lệnh. Một pipeline ngắn chỉ thực sự tốt khi dữ liệu đi đúng hướng và trạng thái hoàn thành được kiểm tra rõ ràng.
