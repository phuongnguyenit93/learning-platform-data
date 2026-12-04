# Biến đặc biệt và biến tự động của shell

## 1. Vì sao cần hiểu những biến do shell tự cung cấp?

Không phải mọi giá trị trong một phiên làm việc đều do người dùng gán bằng lệnh thông thường. Shell tự cung cấp các **tham số đặc biệt**, **biến nội bộ** và **biến tự động** để biểu diễn kết quả lệnh vừa chạy, tham số script, danh tính tiến trình, thư mục hiện tại, vị trí mã nguồn hoặc đối tượng đang đi qua pipeline.

Ví dụ, hai câu lệnh Bash sau nhìn giống nhau về mục tiêu nhưng có thể in kết quả khác:

```bash
false
printf 'Mã thoát của false: %s\n' "$?"
printf 'Mã thoát hiện tại: %s\n' "$?"
```

Lệnh `false` trả trạng thái khác 0; dòng `printf` đầu tiên mở rộng `$?` trước khi chạy và in trạng thái đó. Nhưng sau khi dòng `printf` kết thúc thành công, `$?` thường trở lại `0`. Nếu đọc biến quá muộn, bạn đang kiểm tra **lệnh khác**, không phải lỗi ban đầu.

Bài nằm trong chương **Biến và phạm vi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Việc nắm chắc biến tự động gắn liền với cách làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, script và tiến trình trong Bash và PowerShell để xây dựng tự động hóa an toàn, có thể kiểm tra.

Sau bài học, bạn có thể:

- Phân biệt biến do người dùng tạo, biến môi trường, **tham số đặc biệt** của Bash và **biến tự động** của PowerShell.
- Dùng đúng các biến phục vụ kiểm tra trạng thái thực thi, nhận tham số và làm việc với pipeline.
- Giải thích sự khác nhau giữa `$?`, `$PIPESTATUS`, `$!`, `$$` của Bash và `$?`, `$LASTEXITCODE`, `$PSItem`, `$PID` của PowerShell.
- Xác định đường dẫn script thay vì dựa vào working directory của người gọi.
- Nhận biết giá trị chỉ đúng ở một thời điểm/phạm vi và tránh ghi đè hoặc làm lộ thông tin nhạy cảm khi debug.

## 2. Phân loại trước khi ghi nhớ tên biến

| Nhóm | Ai cung cấp? | Ví dụ Bash | Ví dụ PowerShell |
|---|---|---|---|
| Biến người dùng | Script hoặc người dùng tạo | `project='demo'` | `$project = 'demo'` |
| Biến môi trường | Môi trường tiến trình, có thể truyền cho tiến trình con | `export APP_MODE=dev`, `$PATH` | `$env:APP_MODE = 'dev'`, `$env:Path` |
| Tham số đặc biệt | Shell duy trì, nhiều tham số không gán được như biến thường | `$?`, `$#`, `$@`, `$$`, `$!` | Không có bộ ký hiệu hoàn toàn tương đương |
| Biến nội bộ/động | Bash duy trì theo ngữ cảnh thực thi | `BASHPID`, `PIPESTATUS`, `LINENO`, `BASH_SOURCE` | Không có cùng tên/cơ chế |
| Biến tự động | PowerShell tự cấp phát và cập nhật theo ngữ cảnh | Không dùng cách gọi chính thức này cho mọi tham số Bash | `$?`, `$LASTEXITCODE`, `$PSItem`, `$PID`, `$PSScriptRoot` |
| Biến ưu tiên, thiết lập | Shell sử dụng để quyết định hành vi | `SHELLOPTS`, `IFS` hoặc các tùy chọn `set` | `$ErrorActionPreference`, `$VerbosePreference` |

Không nên nghĩ rằng biến môi trường như `PATH` và biến đặc biệt như `$?` là cùng một loại. Biến môi trường là dữ liệu của **tiến trình** có thể được truyền cho tiến trình con; trạng thái như `$?` thuộc **logic thực thi của shell** và thay đổi khi shell chạy lệnh.

```mermaid
flowchart TD
  A["Shell đang chạy"] --> B["Đọc lệnh / script / pipeline"]
  B --> C["Thực thi và nhận kết quả"]
  C --> D["Cập nhật trạng thái tự động"]
  D --> E["Script đọc biến / tham số đặc biệt"]
  E --> F{"Đọc ngay, đúng scope?"}
  F -->|"Có"| G["Dùng được để quyết định bước tiếp theo"]
  F -->|"Không"| H["Giá trị có thể đã đổi hoặc không còn hợp lệ"]
```

Hãy phân biệt **giá trị có sẵn**, **thời điểm nó cập nhật** và **phạm vi nào được phép đọc giá trị đó**. Một số biến tồn tại toàn phiên; số khác phụ thuộc lệnh, hàm, pipeline hoặc khối xử lý lỗi.

## 3. Bash: các tham số đặc biệt quan trọng

Bash có những *special parameters* với ý nghĩa do shell quy định. Trong ví dụ Markdown, các chuỗi bắt đầu `$` dưới đây là cú pháp được Bash mở rộng khi lệnh chạy.

| Ký hiệu | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| `$?` | Trạng thái kết thúc của pipeline foreground vừa hoàn thành | Kiểm tra lệnh thành công/thất bại |
| `$#` | Số tham số vị trí của script/hàm hiện tại | Kiểm tra số đối số |
| `$1`, `$2` … | Tham số vị trí thứ 1, thứ 2, ... | Lấy giá trị từ CLI |
| `$@` | Tập hợp tham số vị trí; `"$@"` giữ từng đối số riêng | Chuyển tiếp đối số chính xác |
| `$*` | Tập hợp tham số vị trí; `"$*"` ghép thành một chuỗi | Trường hợp chủ đích muốn gộp |
| `$0` | Tên dùng để gọi shell hoặc script, tùy cách chạy | Thông tin gọi script |
| `$$` | PID của shell Bash ban đầu theo ngữ cảnh hiện tại | Chẩn đoán tiến trình |
| `$!` | PID của job bất đồng bộ gần nhất được khởi chạy từ shell | `wait` một job nền |
| `$-` | Các cờ tùy chọn một ký tự đang bật trong Bash | Kiểm tra chế độ shell |
| `$_` | Giá trị phụ thuộc ngữ cảnh, thường liên quan đối số cuối cùng | Chẩn đoán nâng cao; không nên dựa vào trong logic nhạy cảm |

Những tên thuộc nhóm khác, chẳng hạn `BASHPID`, `PIPESTATUS` và `BASH_SOURCE`, cũng được Bash duy trì nhưng **không phải cùng loại ký hiệu đặc biệt `$?`/`$@`**. Sự phân biệt này quan trọng khi thảo luận về việc gán giá trị, phạm vi và tính di động sang shell khác.

## 4. Bash: `$?` và thời điểm lưu mã thoát

Trong Bash, `$?` lưu trạng thái của **pipeline foreground vừa hoàn tất**. Thông lệ: `0` biểu thị thành công, số khác `0` có ý nghĩa tùy chương trình. Bash còn sử dụng các mã như `127` cho “không tìm thấy lệnh” và `126` cho trường hợp tìm thấy nhưng không thể thực thi; đừng áp các mã này như quy tắc của mọi chương trình.

```bash
grep -q 'không-tồn-tại' /dev/null
grep_status=$?
printf 'grep status: %s\n' "$grep_status"
```

`grep -q` thường trả `1` nếu không tìm thấy mẫu, và có thể trả mã lỗi khác khi không thể đọc file hoặc thực thi. Đoạn trên **lưu trạng thái ngay sau lệnh cần kiểm tra**. Nếu chèn một lệnh như `echo`, `printf` hoặc `test` vào trước dòng gán, `$?` sẽ phản ánh lệnh mới.

Một cách có thể dễ bảo trì hơn là kiểm tra ngay bằng cấu trúc điều kiện:

```bash
if grep -q 'ERROR' ./application.log; then
  printf 'Đã có dòng chứa ERROR\n'
else
  result=$?
  if (( result == 1 )); then
    printf 'Không có dòng khớp\n'
  else
    printf 'grep thất bại với mã %s\n' "$result" >&2
  fi
fi
```

Ví dụ giả định file `application.log` tồn tại ở thư mục làm việc. Trong nhánh `else`, giá trị `$?` phản ánh điều kiện `grep` vừa kiểm tra. Ta phân biệt “không tìm thấy mẫu” với lỗi thực thi.

**Một cạm bẫy:** với Bash, `set -e` có các ngoại lệ theo ngữ cảnh (`if`, `while`, `&&`, `||` và pipeline), vì thế đừng dùng nó để thay thế kiểm tra kết quả có chủ đích. Trong script sản xuất, hãy xác định trường hợp nào là lỗi nghiệp vụ cần dừng và trường hợp nào chỉ là kết quả hợp lệ như `grep` không tìm thấy mẫu.

## 5. Bash: pipeline và mảng `PIPESTATUS`

Khi chạy:

```bash
printf 'a\nb\n' | grep z | wc -l
```

`grep` không thấy dòng khớp và thường kết thúc với `1`; `wc` vẫn có thể kết thúc thành công và in `0`. Bash mặc định đặt `$?` của pipeline theo **trạng thái lệnh cuối**. Vì vậy, chỉ kiểm tra `$?` có thể bỏ sót lỗi ở những thành phần trước.

Bash có mảng `PIPESTATUS` chứa trạng thái từng thành phần pipeline foreground **vừa chạy**:

```bash
printf 'a\nb\n' | grep z | wc -l
statuses=("${PIPESTATUS[@]}")
printf 'printf=%s grep=%s wc=%s\n' "${statuses[0]}" "${statuses[1]}" "${statuses[2]}"
```

Khi lưu mảng bằng phép gán `statuses=(...)`, Bash mở rộng `PIPESTATUS` **trước khi phép gán hoàn tất**, nên có thể giữ được trạng thái pipeline trước đó. Nhưng chính phép gán và các lệnh tiếp theo cũng cập nhật `PIPESTATUS`. Do đó, hãy **chụp mảng ngay sau pipeline**, trước khi làm bất kỳ thao tác shell nào khác.

Nếu chỉ cần kết luận tổng thể rằng có thành phần nào đó thất bại, Bash hỗ trợ tùy chọn `pipefail`:

```bash
(
  set -o pipefail
  false | true
  pipeline_status=$?
  printf 'Trạng thái pipeline: %s\n' "$pipeline_status"
)
```

Đoạn dùng **subshell** `(...)` để không thay đổi tùy chọn của shell cha. Với `pipefail`, trạng thái pipeline là trạng thái của lệnh **ngoài cùng bên phải có trạng thái khác 0**, hoặc `0` nếu tất cả thành công. Không mặc định shell `/bin/sh` trên mọi nền tảng đều hỗ trợ `PIPESTATUS` hay `pipefail`; chúng gắn với Bash hoặc các shell có tính năng tương ứng.

## 6. Bash: tham số vị trí `$0`, `$#`, `$1`, `$@` và `$*`

Khi chạy script, Bash cung cấp các tham số vị trí:

```bash
# Ví dụ nội dung một file script argument-demo.sh
printf 'Tên gọi script: %s\n' "$0"
printf 'Số đối số: %s\n' "$#"
printf 'Đối số thứ nhất: <%s>\n' "${1-<chưa có>}"

for arg in "$@"; do
  printf 'Đối số: <%s>\n' "$arg"
done
```

Nếu gọi:

```bash
bash ./argument-demo.sh 'báo cáo tháng 12.txt' '-draft'
```

thì script nhận **hai đối số**; dấu cách nằm trong một tên file được giữ nguyên nhờ quoting tại nơi gọi và `"$@"` trong vòng lặp.

### Vì sao `"$@"` khác `"$*"`?

Đây là một trong những khác biệt quan trọng nhất khi viết script:

```bash
# Chạy trong file/hàm đang có tham số vị trí
printf '<%s>\n' "$@"    # mỗi tham số là một đối số riêng
printf '<%s>\n' "$*"    # tất cả tham số thành một đối số
```

Trong dấu nháy kép, `"$@"` giữ nguyên ranh giới từng tham số (khi không có tham số thì không tạo đối số nào); `"$*"` ghép chúng thành một chuỗi, với ký tự đầu của `IFS` làm dấu ngăn cách nếu có. Không có nháy, mở rộng tham số có thể chịu ảnh hưởng của tách từ và mở rộng glob trong Bash.

Khi chuyển tiếp tham số từ wrapper script sang chương trình khác, thường dùng:

```bash
# Wrapper có thể nhận những tên file chứa dấu cách và - ở đầu.
target_program -- "$@"
```

Dấu `--` chỉ dùng khi **target_program hỗ trợ quy ước kết thúc option**; nó bảo vệ tên file bắt đầu bằng `-` khỏi option parser của chương trình đích. `"$@"` giữ nguyên từng đối số. Đây là hai tầng xử lý khác nhau.

### Tham số của hàm và `shift`

Bash cũng cấp tham số vị trí cho hàm. Trong khi hàm chạy, `$1` và `$#` nói đến **đối số của hàm**; khi hàm trả về, các tham số của nơi gọi vẫn giữ phạm vi của chúng.

```bash
show_args() {
  printf 'Số đối số: %s\n' "$#"
  for item in "$@"; do
    printf ' - <%s>\n' "$item"
  done
}

show_args 'a b' '-c'
unset -f show_args
```

Lệnh `shift` loại bỏ tham số vị trí đầu và đẩy những tham số còn lại sang trái trong phạm vi hiện tại. Nó thường dùng trong vòng lặp xử lý CLI nhưng cần kiểm tra `$#` trước khi truy cập hoặc shift; với `set -u`, truy cập tham số chưa tồn tại có thể gây lỗi.

## 7. Bash: PID shell, subshell, job nền và `wait`

Các giá trị về tiến trình dễ nhầm:

| Ký hiệu | Giá trị | Lưu ý |
|---|---|---|
| `$$` | PID của shell Bash ban đầu | Trong subshell `(...)` có thể vẫn giữ PID Bash cha |
| `BASHPID` | PID của tiến trình Bash đang thực thi | Có thể khác `$$` trong subshell |
| `PPID` | PID cha mà Bash lưu/quan sát theo cơ chế của nó | Không dùng làm kiểm chứng tuyệt đối nếu tiến trình cha thay đổi |
| `$!` | PID của job bất đồng bộ gần nhất do shell khởi chạy | Đọc ngay sau `&`, rồi dùng `wait` |
| `$?` | Trạng thái lệnh/pipeline vừa hoàn tất | Sau `wait`, phản ánh trạng thái của thao tác chờ |

Ví dụ quan sát khác biệt giữa shell và subshell:

```bash
printf 'Shell ban đầu: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
(
  printf 'Trong subshell: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
)
```

Trong Bash, `$$` thường không đổi trong subshell `(...)`, còn `BASHPID` phản ánh PID Bash con. Kết quả PID là giá trị của lần chạy thực tế, không cố định.

Ví dụ theo dõi một job nền:

```bash
bash -c 'exit 7' &
job_pid=$!
wait "$job_pid"
job_status=$?
printf 'Job PID=%s, exit=%s\n' "$job_pid" "$job_status"
```

`$!` được lưu ngay sau lần khởi chạy nền; `wait` chờ job đó và trả trạng thái tương ứng nếu có thể thu thập. Trong pipeline chạy nền, PID/job và mã chờ có quy tắc riêng; khi kiểm soát nhiều job, hãy giữ các PID cụ thể và kiểm tra trạng thái của từng `wait`, đừng dựa vào `$!` sau những lần tạo job khác.

## 8. Bash: biến nội bộ hữu ích khác

| Biến | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `PWD` | Thư mục làm việc logic hiện tại do shell duy trì | `printf '%s\n' "$PWD"` |
| `OLDPWD` | Thư mục trước khi `cd` gần nhất theo cơ chế shell | `cd -` nếu muốn quay lại |
| `IFS` | Ký tự phân tách trường trong những thao tác mở rộng/đọc | Dùng cẩn thận; thay đổi có thể tác động tới parsing dữ liệu |
| `RANDOM` | Số giả ngẫu nhiên do Bash cung cấp | Thử nghiệm đơn giản; không dùng cho bí mật hoặc token bảo mật |
| `SECONDS` | Số giây tính từ khi shell khởi chạy hoặc từ lần được gán lại | Đo thời gian thô |
| `LINENO` | Số dòng hiện tại trong ngữ cảnh Bash | Hỗ trợ thông báo lỗi |
| `BASH_VERSION` | Chuỗi phiên bản Bash | Kiểm tra tính năng riêng của Bash |
| `BASH_VERSINFO` | Mảng thông tin phiên bản Bash | So sánh tính năng |
| `REPLY` | Biến mặc định cho một số thao tác như `read` không có tên biến | Nhận dữ liệu người dùng |
| `BASH_SOURCE` | Mảng file nguồn của các lớp gọi Bash hiện hành | Xác định vị trí file/hàm |
| `FUNCNAME` | Mảng tên hàm trong call stack | Theo dõi khi debug |
| `BASH_LINENO` | Mảng số dòng tương ứng trong call stack | Báo vị trí lời gọi |
| `SHELLOPTS`, `BASHOPTS` | Các tập tùy chọn shell do Bash duy trì | Kiểm tra cấu hình, không tùy tiện ghi đè |

`PWD` có thể biểu diễn đường dẫn logic với symlink; nếu cần đường dẫn vật lý, có thể dùng `pwd -P`. `IFS` ảnh hưởng cả những phép tách trường và cách `"$*"` ghép tham số; đừng sửa `IFS` toàn cục chỉ để xử lý một dòng dữ liệu khi có giải pháp cục bộ.

Ví dụ đọc dữ liệu vào `REPLY`:

```bash
printf 'Nhập một dòng (có thể chứa dấu cách): '
IFS= read -r
printf 'Đã nhập: <%s>\n' "$REPLY"
```

`IFS= read -r` giữ nguyên khoảng trắng đầu/cuối thay vì để `read` cắt theo `IFS`; `-r` tránh diễn giải dấu gạch chéo ngược. Đây là thao tác tương tác có chờ người dùng nhập; chỉ chạy khi thực sự đang thực hành tại terminal.

Ví dụ dùng `SECONDS`:

```bash
start=$SECONDS
# Chạy thao tác bạn muốn đo tại đây.
elapsed=$(( SECONDS - start ))
printf 'Ước lượng thời gian: %s giây\n' "$elapsed"
```

`SECONDS` chỉ có độ phân giải giây và có thể bị gán lại; khi cần đo thời gian chính xác cao hoặc benchmark, dùng công cụ chuyên dụng thay vì suy ra độ chính xác từ biến này.

## 9. Bash: vị trí script với `BASH_SOURCE` và `$0`

Một script thường cần mở file cấu hình nằm **cạnh file script**, không phải cạnh thư mục terminal đang đứng. `$0` là tên shell/script theo cách được gọi; với script được source hoặc hàm, ngữ nghĩa của nó có thể không chỉ về file đang chạy. Trong Bash, `BASH_SOURCE` giúp nhận diện file nguồn ở ngữ cảnh hiện hành.

Ví dụ trong script Bash:

```bash
script_source=${BASH_SOURCE[0]}
script_dir="$(cd -- "$(dirname -- "$script_source")" && pwd -P)"
printf 'Thư mục script: %s\n' "$script_dir"
```

Đây là mẫu phổ biến khi file được chạy trực tiếp hoặc source. Nó vẫn có giới hạn: đường dẫn tương đối, symlink, file source và tên có ký tự xuống dòng có thể đòi hỏi xử lý riêng; `pwd -P` có thể báo vị trí thư mục thực nhưng không tự giải quyết symlink của chính file script. Với hệ thống cần bảo mật, không tự động coi đường dẫn tính được là nguồn đáng tin cậy.

Trong hàm lồng nhau, `BASH_SOURCE`, `FUNCNAME` và `BASH_LINENO` mô tả các lớp gọi; có thể phục vụ logging nâng cao, nhưng cần đọc đúng chỉ số mảng theo ngữ cảnh. Không dựa vào chúng như API chung giữa Bash, POSIX `sh` và PowerShell.

## 10. PowerShell: các biến tự động quan trọng

PowerShell dùng thuật ngữ **automatic variables** cho những biến được shell tạo và cập nhật theo ngữ cảnh. Tên biến PowerShell thường bắt đầu bằng `$`, nhưng cú pháp, giá trị và phạm vi khác với Bash.

| Biến tự động PowerShell | Vai trò | Lưu ý quan trọng |
|---|---|---|
| `$?` | Trạng thái thành công/thất bại của lệnh PowerShell gần nhất | Có thể đổi sau lệnh kế tiếp; không phải mã thoát số |
| `$LASTEXITCODE` | Mã thoát của chương trình native hoặc script gọi theo cơ chế liên quan | Có thể giữ giá trị cũ sau cmdlet; phải đọc đúng thời điểm |
| `$_` / `$PSItem` | Đối tượng hiện tại trong pipeline, bộ lọc, `catch` và một số ngữ cảnh | Chỉ có ý nghĩa trong ngữ cảnh đang cung cấp nó |
| `$args` | Các đối số chưa được ràng buộc vào tham số khai báo trong phạm vi phù hợp | Không thay `$PSBoundParameters` |
| `$input` | Enumerator biểu diễn đầu vào pipeline của script/hàm trong ngữ cảnh phù hợp | Có thể bị tiêu thụ; không phải một mảng tự nhân bản |
| `$PSBoundParameters` | Dictionary các tham số được truyền **tường minh** cho hàm/script | Giá trị mặc định không có trong map nếu người gọi không truyền |
| `$PID` | PID của tiến trình PowerShell đang chạy | Gần với mục đích xem PID của Bash |
| `$PWD` | Vị trí PowerShell hiện tại (đối tượng `PathInfo`) | Có thể khác working directory ở tầng API của một số host |
| `$HOME` | Thư mục home của người dùng theo PowerShell | Không nhầm với `$env:HOME` ở mọi hệ |
| `$PSScriptRoot` | Thư mục chứa script đang chạy | Thường không có cùng ý nghĩa khi nhập lệnh tương tác |
| `$PSCommandPath` | Đường dẫn đầy đủ của script đang chạy | Hữu ích cho file bên cạnh script |
| `$MyInvocation` | Metadata về cách lệnh/script được gọi | Có thông tin của nơi gọi và invocation |
| `$PSVersionTable` | Thông tin phiên bản và nền tảng PowerShell | Kiểm tra hành vi khác nhau giữa phiên bản |
| `$Error` | Tập hợp các lỗi PowerShell gần đây | Có thể chứa thông tin nhạy cảm; không in toàn bộ vào log |
| `$Matches` | Các nhóm khớp từ toán tử `-match`/`-notmatch` trong một số ngữ cảnh | Không suy luận từ giá trị cũ nếu lần khớp mới thất bại |
| `$true`, `$false`, `$null` | Các giá trị Boolean/null dựng sẵn | Không nên dùng làm tên chứa dữ liệu riêng |

Một số biến khác như `$ErrorActionPreference`, `$VerbosePreference`, `$WarningPreference` và `$DebugPreference` là **preference variables** điều khiển hành vi PowerShell. Chúng không nên bị đánh đồng với biến tự động lưu trạng thái lệnh, dù PowerShell cũng tạo sẵn giá trị của chúng.

## 11. PowerShell: `$?` khác `$LASTEXITCODE`

Trong PowerShell, `$?` là trạng thái logic **thành công/thất bại** của thao tác vừa chạy; `$LASTEXITCODE` là số mã thoát của một chương trình native hoặc một số ngữ cảnh thực thi script liên quan.

Nếu đã cài `git`, có thể kiểm tra như sau:

```powershell
$gitCommand = Get-Command git -CommandType Application -ErrorAction SilentlyContinue
if ($null -ne $gitCommand) {
    & $gitCommand.Source --version
    $nativeSucceeded = $?
    $nativeExitCode = $LASTEXITCODE

    Write-Output "PowerShell success: $nativeSucceeded"
    Write-Output "Native exit code: $nativeExitCode"
}
else {
    Write-Output 'Máy hiện tại chưa tìm thấy git.'
}
```

Lưu ngay `$?` và `$LASTEXITCODE` **sau chương trình native**. Nếu chạy một cmdlet khác trước khi lưu `$?`, bạn đã thay đổi trạng thái cần kiểm tra. `$LASTEXITCODE` có thể giữ mã của lần chạy native trước đó sau khi chạy cmdlet, nên không nên đọc nó để suy ra trạng thái của một cmdlet.

Với cmdlet PowerShell, các lỗi **không kết thúc** (*non-terminating errors*) và **lỗi kết thúc** (*terminating errors*) có quy tắc khác nhau. Khi cần kiểm soát lỗi rõ ràng, dùng `-ErrorAction Stop` cho cmdlet hỗ trợ và `try/catch`:

```powershell
try {
    Get-Item -LiteralPath './file-khong-ton-tai-007.txt' -ErrorAction Stop | Out-Null
    Write-Output 'Đã đọc được file.'
}
catch {
    Write-Output "Không đọc được file: $($_.Exception.Message)"
}
```

`$_` trong `catch` là một `ErrorRecord` chứa thông tin lỗi đang xử lý. Mã thoát khác `0` của native executable không phải lúc nào cũng tự biến thành ngoại lệ PowerShell theo cùng cách cmdlet; hãy kiểm tra `$LASTEXITCODE` theo giao diện chương trình và hành vi phiên bản PowerShell đang dùng.

## 12. PowerShell: đối tượng pipeline với `$_` và `$PSItem`

Bash pipeline thông thường chuyển luồng byte, trong khi PowerShell pipeline giữa các cmdlet chuyển **đối tượng .NET**. Biến `$_` và alias rõ nghĩa `$PSItem` tham chiếu **đối tượng hiện tại** trong script block nhận dữ liệu từ pipeline.

```powershell
1, 2, 3 |
    Where-Object { $_ -gt 1 } |
    ForEach-Object { "Giá trị: $($_ * 10)" }
```

Kết quả dự kiến:

```text
Giá trị: 20
Giá trị: 30
```

Có thể dùng tên dài để dễ đọc:

```powershell
Get-Process |
    Where-Object { $PSItem.CPU -gt 1 } |
    Select-Object -First 3 Name, CPU
```

Danh sách tiến trình và giá trị CPU phụ thuộc máy đang chạy; lệnh có thể không trả dòng nào nếu chưa có tiến trình thỏa điều kiện. Điều quan trọng là `$PSItem` đại diện cho **đối tượng tại thời điểm pipeline đang xử lý**, không phải một biến global luôn giữ “đối tượng cuối cùng” để dùng về sau.

Bên trong `catch`, `$_` là bản ghi lỗi thay vì đối tượng từ `Where-Object`. Luôn hiểu nó theo **ngữ cảnh cung cấp giá trị**.

### `$input` trong hàm và script

`$input` cho phép truy cập đầu vào pipeline qua một enumerator trong những phạm vi thích hợp. Ví dụ một hàm đơn giản gom dữ liệu nhận qua pipeline:

```powershell
function Show-PipelineInput {
    foreach ($item in $input) {
        Write-Output "Nhận: $item"
    }
}

'a', 'b' | Show-PipelineInput
Remove-Item Function:Show-PipelineInput
```

Dùng `$input` sau khi đã tiêu thụ nó có thể không cho cùng dữ liệu. Với hàm cần xử lý từng đối tượng, đặc biệt hàm nâng cao, mô hình `begin { }`, `process { }`, `end { }` và tham số nhận pipeline thường rõ ràng hơn. Không xem `$input` như mảng có thể lặp lại vô hạn.

## 13. PowerShell: `$args` và `$PSBoundParameters`

PowerShell hỗ trợ hàm với tham số có tên. `$PSBoundParameters` là dictionary chứa các **tham số mà người gọi đã thực sự truyền**; `$args` giữ các đối số chưa được ràng buộc vào tham số khai báo trong những ngữ cảnh phù hợp.

```powershell
function Show-Mode {
    param([string]$Mode = 'normal')

    "Giá trị Mode: $Mode"
    "Người gọi đã truyền Mode: $($PSBoundParameters.ContainsKey('Mode'))"
}

Show-Mode
Show-Mode -Mode 'debug'
Remove-Item Function:Show-Mode
```

Ở lần gọi đầu, `$Mode` nhận `normal` từ giá trị mặc định nhưng `$PSBoundParameters.ContainsKey('Mode')` là `False`. Ở lần gọi thứ hai, giá trị là `debug` và kết quả là `True`. Vì vậy, kiểm tra **giá trị đã có** và kiểm tra **người dùng có thực sự cung cấp tham số** là hai câu hỏi khác nhau.

Có thể quan sát `$args` với một hàm không khai báo tham số:

```powershell
function Show-ExtraArguments {
    foreach ($argument in $args) {
        "Đối số chưa ràng buộc: <$argument>"
    }
}

Show-ExtraArguments 'a b' '-c'
Remove-Item Function:Show-ExtraArguments
```

Hàm nâng cao có `[CmdletBinding()]` thường có cơ chế ràng buộc tham số nghiêm ngặt hơn và có thể báo lỗi đối số không xác định. Đừng dùng `$args` để thay thế thiết kế tham số rõ ràng khi viết công cụ dùng lại.

## 14. PowerShell: vị trí script, PID và phiên bản

Một script thường cần tìm file dữ liệu đi kèm dù được gọi từ thư mục khác. Trong một file `.ps1`, dùng `$PSScriptRoot` để trỏ tới thư mục chứa script; `$PSCommandPath` cho biết đường dẫn của chính script trong ngữ cảnh thực thi phù hợp.

```powershell
# Ví dụ bên trong scripts/run.ps1:
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
Write-Output "Đường dẫn cấu hình: $configPath"
Write-Output "Đường dẫn script: $PSCommandPath"
```

Nếu chạy các câu trên ngay tại dấu nhắc tương tác, `$PSScriptRoot` và `$PSCommandPath` có thể rỗng hoặc không mang ý nghĩa như khi đang thực thi file script. **Không thay thế chúng bằng `$PWD`** khi mục tiêu là file cạnh script, vì `$PWD` là vị trí hiện tại do người dùng/host lựa chọn.

Kiểm tra PID và thông tin môi trường:

```powershell
Write-Output "PowerShell PID: $PID"
Write-Output "Working location: $($PWD.Path)"
Write-Output "Home: $HOME"
$PSVersionTable.PSVersion.ToString()
```

`$PID` là ID của tiến trình PowerShell hiện tại; nếu mở một PowerShell con, nó có PID riêng. `$PSVersionTable` giúp xác minh phiên bản, rất quan trọng khi hành vi truyền đối số native, xử lý lỗi hoặc cú pháp khác giữa Windows PowerShell 5.1 và PowerShell 7+.

Biến `$MyInvocation` chứa thông tin cách lệnh được gọi, vị trí lời gọi và metadata liên quan; đây là công cụ debug hữu ích. Nhưng các thuộc tính như tên script của người gọi và script hiện tại có ý nghĩa khác nhau. Khi chỉ cần đường dẫn file script, `$PSCommandPath` và `$PSScriptRoot` thường diễn đạt mục tiêu rõ hơn.

## 15. PowerShell: `$Matches`, `$Error` và biến ưu tiên

### `$Matches` chỉ có ý nghĩa trong điều kiện khớp phù hợp

```powershell
$text = 'report-42'
if ($text -match '^report-(\d+)$') {
    Write-Output "Mã số: $($Matches[1])"
}
```

Khi biểu thức `-match` trên chuỗi scalar khớp, `$Matches` có thể chứa các nhóm capture. Nếu phép so khớp sau **không thành công**, `$Matches` có thể giữ dữ liệu của lần khớp trước; đừng sử dụng nó ngoài nhánh xác nhận kết quả hiện tại. Với đầu vào là tập hợp, hành vi `-match` cũng khác khi so với một chuỗi scalar.

### `$Error` là lịch sử lỗi, không phải thông báo duy nhất

`$Error` là tập hợp chứa các bản ghi lỗi PowerShell gần đây, thường với lỗi mới nhất ở vị trí đầu. Nội dung có thể phụ thuộc cách host, phiên bản và script xử lý lỗi. Có thể xem kiểu dữ liệu của bản ghi đầu trong phiên thực hành:

```powershell
if ($Error.Count -gt 0) {
    $Error[0].GetType().FullName
}
```

Không ghi toàn bộ `$Error` vào log công khai: bản ghi lỗi có thể chứa đường dẫn, tham số hoặc dữ liệu nhạy cảm.

### Biến ưu tiên không phải “mã thoát”

`$ErrorActionPreference`, `$VerbosePreference` và `$DebugPreference` ảnh hưởng cách PowerShell xử lý và hiển thị một số loại thông báo. Ví dụ:

```powershell
Get-Variable -Name ErrorActionPreference, VerbosePreference
```

Khi cần thay đổi hành vi cho một cmdlet cụ thể, thường có thể dùng `-ErrorAction` hoặc `-Verbose` ngay trên lời gọi đó. Việc sửa biến ưu tiên có phạm vi và tác dụng phụ; không nên đổi cấu hình toàn phiên chỉ để kiểm tra một lệnh.

## 16. Phạm vi, tiến trình con và sự khác biệt với biến môi trường

Biến đặc biệt và biến tự động thuộc về **môi trường thực thi của shell**, không phải tất cả đều là biến môi trường có thể truyền tới tiến trình con.

Trong Bash, thử:

```bash
project='shell-only'
export APP_MODE='practice'

bash -c 'printf "APP_MODE=%s\n" "$APP_MODE"; printf "project=%s\n" "${project-<không có>}"'
```

Bash con thường nhận `APP_MODE` qua môi trường, nhưng `project` không được export nên không tự đi theo. Đồng thời, Bash con có **`$?`, `$$`, `BASHPID` và tham số vị trí riêng theo ngữ cảnh của nó**, chứ không kế thừa nguyên trạng “đối tượng biến đặc biệt” từ Bash cha.

Trong PowerShell:

```powershell
$project = 'shell-only'
$env:APP_MODE = 'practice'

# Với PowerShell 7+ đã cài:
# pwsh -NoProfile -Command 'Write-Output $env:APP_MODE'
```

`$project` là biến PowerShell trong scope/phiên hiện tại; `$env:APP_MODE` là biến môi trường của tiến trình, thường được truyền cho tiến trình con. Thay đổi `$env:...` trong cùng tiến trình PowerShell có thể ảnh hưởng những lệnh sau ngay cả khi được tạo trong một child scope; muốn giữ nguyên môi trường ban đầu, phải khôi phục giá trị cũ sau khi thử.

Đọc lại ba khái niệm:

| Khái niệm | Ví dụ | Có tự theo sang shell con? |
|---|---|---|
| Biến shell thông thường | Bash `project`; PowerShell `$project` | Không tự truyền dưới dạng biến môi trường |
| Biến môi trường | Bash `export APP_MODE`; PowerShell `$env:APP_MODE` | Thường được sao chép vào môi trường tiến trình con |
| Trạng thái do shell duy trì | Bash `$?`, `PIPESTATUS`; PowerShell `$?`, `$PSItem` | Shell con tạo/cập nhật giá trị theo ngữ cảnh thực thi riêng |

Các biến có thể trùng tên nhưng khác loại; ví dụ `$HOME` trong PowerShell không luôn tương đương với `$env:HOME` trên mọi nền tảng. Khi viết tự động hóa đa nền tảng, hãy xác định dữ liệu nào là thuộc tính của **PowerShell**, dữ liệu nào thuộc **môi trường tiến trình**.

## 17. Mẫu thực hành và chẩn đoán lỗi

### Bài A. Bash: kiểm tra nhiều đối số và trạng thái

Dán đoạn sau vào Bash tương tác; nó tạo hàm tạm thời và xóa sau khi dùng:

```bash
inspect_args() {
  printf 'Số đối số: %s\n' "$#"
  for value in "$@"; do
    printf 'Giá trị: <%s>\n' "$value"
  done
}

inspect_args 'file có dấu cách.txt' '-report.txt'
unset -f inspect_args

false
last_status=$?
printf 'Mã thoát được lưu: %s\n' "$last_status"
```

**Kỳ vọng:** hàm in 2 đối số độc lập; `$last_status` lưu `1` của `false`, dù lệnh `printf` sau cùng thành công.

### Bài B. Bash: đọc ngay trạng thái pipeline

```bash
printf 'a\nb\n' | grep z | wc -l
snapshot=("${PIPESTATUS[@]}")
printf 'Mã: %s / %s / %s\n' "${snapshot[0]}" "${snapshot[1]}" "${snapshot[2]}"
```

**Kỳ vọng phổ biến:** các mã lần lượt là `0 / 1 / 0`. Nếu chèn `echo` trước phép gán `snapshot`, mảng `PIPESTATUS` sẽ bị cập nhật và không còn phản ánh đúng ba thành phần trước đó.

### Bài C. PowerShell: phân biệt đối tượng hiện tại và trạng thái cuối

```powershell
10, 20, 30 | ForEach-Object {
    $doubled = $_ * 2
    "Giá trị: $doubled"
}

$success = $?
Write-Output "Pipeline thành công: $success"
```

**Kỳ vọng:** in lần lượt `20`, `40`, `60`, sau đó lưu trạng thái của pipeline. Đừng dùng `$_` ở ngoài `ForEach-Object` với giả định nó vẫn mang giá trị 30.

### Bài D. PowerShell: nhận biết tham số có thực sự được truyền

```powershell
function Test-Provided {
    param([string]$Label = 'default')
    [pscustomobject]@{
        Value = $Label
        Explicit = $PSBoundParameters.ContainsKey('Label')
    }
}

Test-Provided
Test-Provided -Label 'manual'
Remove-Item Function:Test-Provided
```

**Kỳ vọng:** lần đầu `Explicit = False`; lần sau `Explicit = True`. Đây là cách tách **giá trị mặc định** với **ý định của người gọi**.

### Bảng chẩn đoán nhanh

| Triệu chứng | Biến hoặc khái niệm nên xem | Hướng kiểm tra |
|---|---|---|
| Script Bash mất mã thoát gốc | `$?` | Lưu ngay sau lệnh trước khi chạy lệnh khác |
| Pipeline có lỗi giữa nhưng báo thành công | `PIPESTATUS`, `pipefail` | Chụp mảng hoặc bật tùy chọn có chủ đích |
| Mất khoảng trắng trong tên file khi chuyển tiếp | `"$@"` so với `"$*"` | Dùng `"$@"` để giữ ranh giới đối số |
| Bash in sai PID khi ở subshell | `$$` và `BASHPID` | Phân biệt PID Bash cha và môi trường hiện hành |
| Một job nền không được chờ đúng | `$!`, `wait` | Lưu PID ngay và kiểm tra mã của `wait` |
| PowerShell kiểm tra nhầm mã thoát của cmdlet | `$?`, `$LASTEXITCODE` | Với native xem mã thoát; với cmdlet xử lý lỗi PowerShell |
| PowerShell tìm file bên cạnh script không ra | `$PWD`, `$PSScriptRoot` | Dùng thư mục file script thay vì working directory |
| Hàm không biết tham số nào do người gọi cấp | `$PSBoundParameters` | Kiểm tra `ContainsKey`, không suy từ giá trị mặc định |
| Dữ liệu `$Matches` sai so với regex gần nhất | `$Matches` | Chỉ đọc sau khi xác nhận phép so khớp hiện tại thành công |
| Biến không tồn tại trong tiến trình con | Biến shell và biến môi trường | Kiểm tra `export` hoặc `$env:...` |

## 18. Thực hành an toàn khi dùng biến do shell cung cấp

- **Đọc đúng thời điểm.** Lưu `$?`, `PIPESTATUS`, `$LASTEXITCODE` ngay sau thao tác liên quan; câu lệnh bất kỳ tiếp theo có thể làm thay đổi dữ liệu cần quan sát.
- **Giữ nguyên đối số.** Với Bash, dùng `"$@"` để chuyển tiếp từng tham số và quoting phù hợp cho tên file; trong PowerShell, dùng tham số có tên và các cơ chế ràng buộc của cmdlet.
- **Không ghi đè bừa bãi biến hệ thống.** Một số biến cho phép gán nhưng ảnh hưởng hành vi shell, một số chỉ đọc hoặc được shell tính lại. Dùng tên riêng cho biến ứng dụng.
- **Không log bí mật.** Tránh in tất cả biến môi trường, mảng `$Error`, đối số hoặc bật `set -x` khi thao tác có thể chứa mật khẩu/token.
- **Hiểu phạm vi.** Biến cục bộ trong hàm, biến môi trường tiến trình và trạng thái tự động của shell có vòng đời khác nhau. Đừng giả định lệnh con sửa ngược giá trị của shell cha.
- **Kiểm tra shell và phiên bản.** Bash có `PIPESTATUS`, `BASH_SOURCE`; PowerShell có `$PSBoundParameters` và pipeline đối tượng. Không sao chép máy móc cú pháp giữa các shell.
- **Ưu tiên kiểm soát lỗi tường minh.** Nếu mã thoát ảnh hưởng thao tác phá hủy dữ liệu hoặc triển khai, kiểm tra trạng thái chính xác và chỉ tiến hành khi điều kiện thực sự thỏa.

## 19. Câu hỏi tự đánh giá

1. Vì sao `$?` trong Bash có thể đổi từ 1 về 0 dù bạn không chạy lại lệnh thất bại?
2. `$?` và `PIPESTATUS` của Bash khác nhau thế nào khi một pipeline gồm nhiều chương trình?
3. Khi script Bash nhận `'my file.txt'` và `'-x'`, tại sao nên dùng `"$@"` để chuyển tiếp đối số?
4. `"$*"` có giữ từng đối số như `"$@"` không? `IFS` ảnh hưởng trường hợp nào?
5. Vì sao `$$` của Bash có thể không đổi trong subshell trong khi `BASHPID` đổi?
6. Khi khởi chạy job nền, vì sao cần lưu `$!` ngay rồi gọi `wait` với PID ấy?
7. Trong PowerShell, khác biệt giữa `$?` và `$LASTEXITCODE` là gì?
8. `$PSItem` là gì trong `Where-Object` và trong `catch`? Có thể giả định nó giữ giá trị cuối sau pipeline không?
9. `$PSBoundParameters.ContainsKey('Mode')` cho biết điều gì mà chỉ đọc `$Mode` không cho biết?
10. Trong một file PowerShell `.ps1`, nên dùng `$PSScriptRoot` hay `$PWD` để tìm file nằm cạnh script?
11. Vì sao một biến môi trường có thể có mặt trong tiến trình con, còn biến tự tạo thông thường thì không?
12. Vì sao phải bảo vệ log khi sử dụng `$Error`, `$args` hoặc bật xtrace trong Bash?

**Gợi ý đáp án:** (1) lệnh kế tiếp cập nhật trạng thái; (2) `$?` là trạng thái tổng hợp của pipeline theo quy tắc shell, còn `PIPESTATUS` lưu từng thành phần; (3) `"$@"` bảo toàn số lượng và ranh giới đối số; (4) không, `"$*"` gộp thành một chuỗi theo `IFS`; (5) `$$` là PID shell gốc còn `BASHPID` phản ánh Bash hiện hành; (6) `$!` được thay bằng job nền gần nhất; (7) `$?` là trạng thái Boolean, `$LASTEXITCODE` là mã native dạng số; (8) là đối tượng/error record hiện tại tùy ngữ cảnh, không dùng ngoài ngữ cảnh; (9) phân biệt người gọi có truyền tham số hay giá trị chỉ đến từ mặc định; (10) `$PSScriptRoot`; (11) môi trường tiến trình được sao chép cho con, biến shell thường không; (12) log có thể lộ dữ liệu người dùng, đường dẫn, secret hoặc nội dung lỗi.

Các biến đặc biệt và biến tự động là **bản ghi ngữ cảnh sống** của shell. Chúng rất hữu ích để viết script có thể kiểm tra, nhưng chỉ có ý nghĩa khi đọc **đúng shell, đúng phạm vi và đúng thời điểm**. Khi phân biệt rõ trạng thái lệnh, đối số, tiến trình và đường dẫn mã nguồn, bạn sẽ kiểm soát được hành vi Bash và PowerShell ngay cả trong môi trường tự động hóa phức tạp.
