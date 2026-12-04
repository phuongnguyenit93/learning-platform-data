# Terminal trong IDE và môi trường được kế thừa

Trong chương **Phiên làm việc** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, một câu hỏi thường gặp là: *Vì sao cùng một lệnh chạy được trong terminal bên ngoài nhưng thất bại trong terminal của IDE, hoặc ngược lại?* Nguyên nhân có thể nằm ở shell, thư mục làm việc, biến môi trường, `PATH` hoặc cách IDE khởi chạy tiến trình.

Terminal tích hợp trong IDE (Integrated Terminal) giúp viết code và thực thi lệnh ngay tại nơi đang làm việc. Tuy nhiên, cửa sổ terminal chỉ là một phần của chuỗi tiến trình. Để sử dụng shell, đường dẫn, quoting, luồng vào/ra, pipeline, mã thoát và script một cách có thể kiểm tra, bạn cần hiểu tiến trình nào tạo ra môi trường và tiến trình nào kế thừa môi trường ấy.

Sau bài này, bạn có thể:

- Phân biệt terminal của IDE với shell thực sự đang xử lý câu lệnh.
- Mô tả cách biến môi trường được truyền từ tiến trình cha sang tiến trình con.
- Kiểm tra shell, thư mục làm việc, `PATH` và phiên làm việc bằng Bash hoặc PowerShell.
- Giải thích vì sao terminal tích hợp, terminal bên ngoài và thao tác Run/Debug có thể cho kết quả khác nhau.
- Khoanh vùng và sửa những lỗi thường gặp khi một lệnh hoặc công cụ không chạy được trong IDE.

## 1. Terminal tích hợp trong IDE thực sự là gì?

IDE (Integrated Development Environment, môi trường phát triển tích hợp) thường cung cấp trình soạn thảo, quản lý dự án, công cụ build, bộ gỡ lỗi và một khu vực terminal. Ví dụ, VS Code, IntelliJ IDEA và nhiều IDE khác cho phép mở terminal ngay bên trong cửa sổ dự án.

**Terminal** là giao diện nhận thao tác bàn phím và hiển thị kết quả; **shell** là chương trình diễn giải lệnh; **chương trình con** là ứng dụng thực hiện công việc. Terminal tích hợp không biến mọi lệnh thành một loại lệnh riêng của IDE: cách lệnh được hiểu vẫn phụ thuộc shell và môi trường đang chạy.

Ví dụ, khi nhập `git status` vào một terminal đang chạy Bash, Bash tìm và khởi chạy chương trình `git`. Khi nhập câu lệnh tương tự vào PowerShell, PowerShell dùng cơ chế phân giải lệnh của nó. Đối với nhiều chương trình ngoài, kết quả có thể giống nhau; nhưng các cú pháp như gán biến, pipeline, quoting và xử lý lỗi có thể khác.

Một IDE có thể cung cấp nhiều profile terminal, chẳng hạn Bash, Zsh, PowerShell hoặc Command Prompt. **Chọn terminal profile quyết định shell được mở**, còn môi trường mà shell nhận lúc khởi tạo lại phụ thuộc cả IDE, hệ điều hành và cấu hình khởi chạy.

## 2. Chuỗi tiến trình và cơ chế kế thừa môi trường

Mỗi tiến trình thường được khởi tạo với một tập biến môi trường (environment variables). Khi một tiến trình tạo tiến trình con, tiến trình con thường nhận một bản môi trường được tiến trình cha truyền cho tại thời điểm khởi chạy. Tiến trình cha hoặc công cụ khởi chạy có thể thay đổi, bổ sung hay loại bỏ biến trước khi tạo con.

Sơ đồ đơn giản khi sử dụng terminal tích hợp:

```mermaid
flowchart TD
    A[Tiến trình khởi chạy IDE] --> B[Tiến trình IDE]
    B --> C[Terminal tích hợp: phiên shell]
    C --> D[Chương trình được gọi: git, node, python...]
    B --> E[Build task / Run / Debug]
    E --> F[Tiến trình chạy ứng dụng]
```

Các mũi tên biểu thị quan hệ khởi chạy thường gặp, không phải quy tắc bắt buộc của mọi IDE. Một số IDE sử dụng tiến trình trung gian, máy ảo, container hoặc cơ chế kết nối từ xa. Điều quan trọng là **môi trường của tiến trình con được xác định lúc nó bắt đầu chạy**; các nhánh khác nhau có thể nhận biến khác nhau.

Ví dụ minh họa trên hệ thống thông thường:

1. Bạn khởi động IDE từ menu ứng dụng của hệ điều hành.
2. IDE nhận môi trường do trình khởi chạy cung cấp.
3. Bạn mở terminal tích hợp; IDE tạo một phiên shell với môi trường ban đầu phù hợp cấu hình terminal.
4. Bạn chạy `node app.js`; chương trình Node.js thường kế thừa môi trường hiện tại của shell.

Nếu bạn thay đổi biến môi trường trong shell, lệnh chạy **sau** thay đổi ấy sẽ nhìn thấy giá trị mới. Tuy nhiên, thao tác đó không tự động sửa môi trường của tiến trình IDE đang chạy, cửa sổ terminal khác hoặc những chương trình đã được tạo trước đó.

> Ghi nhớ: Biến môi trường không phải một kho dữ liệu chung được mọi tiến trình đồng bộ trực tiếp. Mỗi tiến trình có môi trường riêng; giá trị được truyền khi khởi chạy và có thể được điều chỉnh trong phạm vi tiến trình đó.

## 3. Kiểm tra shell đang chạy, thư mục hiện tại và biến môi trường

Khi lệnh thất bại, hãy kiểm tra các dữ kiện đầu tiên trong **chính terminal đang gặp lỗi**. Đừng suy ra shell chỉ từ tên ứng dụng IDE.

| Câu hỏi | Bash | PowerShell |
| --- | --- | --- |
| Đang ở thư mục nào? | `pwd` | `Get-Location` |
| Biến `PATH` có giá trị gì? | `printf '%s\n' "$PATH"` | `$env:PATH` |
| Biến `APP_MODE` là gì? | `printf '%s\n' "$APP_MODE"` | `$env:APP_MODE` |
| Lệnh `git` trỏ tới đâu? | `type -a git` | `Get-Command git -All` |
| Danh sách biến môi trường? | `printenv` | `Get-ChildItem Env:` |
| Thư mục có gì? | `ls -la` | `Get-ChildItem -Force` |

Ví dụ một chuỗi kiểm tra ngắn trong Bash:

```bash
pwd
printf 'PATH=%s\n' "$PATH"
type -a git
git --version
```

Và trong PowerShell:

```powershell
Get-Location
$env:PATH
Get-Command git -All
git --version
```

Nếu `git --version` chạy thành công, bạn biết ít nhất rằng shell có thể tìm và gọi một chương trình Git trong môi trường hiện tại. Kết quả ấy chưa chứng minh IDE sẽ sử dụng cùng chương trình Git khi chạy build task hoặc tiện ích mở rộng. Muốn xác nhận, cần kiểm tra cấu hình hoặc môi trường của tiến trình thực sự chạy tác vụ đó.

**Lưu ý về bảo mật:** `printenv` và `Get-ChildItem Env:` có thể hiển thị token, mật khẩu hoặc thông tin nhạy cảm đã đặt trong môi trường. Chỉ xem cục bộ khi cần và không sao chép toàn bộ kết quả vào log hay báo lỗi công khai.

## 4. Thư mục làm việc khác với thư mục chứa chương trình

**Thư mục làm việc hiện tại** (current working directory, CWD) là điểm xuất phát để phân giải đường dẫn tương đối. CWD không đồng nghĩa với nơi cài IDE, vị trí của shell, hay luôn luôn là thư mục chứa tệp đang mở trong editor.

Ví dụ trong Bash:

```bash
pwd
cat ./config/app.json
```

Hoặc trong PowerShell:

```powershell
Get-Location
Get-Content .\config\app.json
```

Đường dẫn `./config/app.json` hay `.\config\app.json` được hiểu tương đối với vị trí hiện tại. Nếu terminal bắt đầu ở thư mục gốc workspace nhưng cấu hình thật nằm trong thư mục con `server`, lệnh sẽ không tìm thấy tệp dù tệp tồn tại ở dự án.

Nhiều IDE có thể mở terminal ở thư mục workspace, thư mục dự án, thư mục gần tệp được chọn hoặc đường dẫn do người dùng cấu hình. Tùy IDE và cách mở, giá trị mặc định có thể khác. **Luôn kiểm tra bằng `pwd` hoặc `Get-Location`** rồi mới đặt giả định về đường dẫn tương đối.

Trong cùng phiên shell, thay đổi CWD bằng `cd` hoặc `Set-Location` thường chỉ ảnh hưởng phiên shell đó và các chương trình được khởi chạy từ nó sau này. Chuyển thư mục trong một terminal không tự làm thay đổi CWD của terminal khác hoặc tiến trình chạy Debug.

## 5. `PATH` được kế thừa như thế nào?

Biến môi trường `PATH` là danh sách các thư mục dùng để tìm chương trình khi bạn gọi một tên lệnh mà không chỉ rõ toàn bộ đường dẫn. Trên nhiều hệ thống Unix, các phần tử của `PATH` được phân tách bằng dấu hai chấm (`:`); trên Windows, chúng thường phân tách bằng dấu chấm phẩy (`;`).

Ví dụ, khi gõ `node`, shell cần phân giải tên ấy thành chương trình thực thi. Nếu đường dẫn chứa `node` chưa nằm trong danh sách tìm kiếm phù hợp hoặc cấu hình shell không biết lệnh này, bạn có thể gặp thông báo kiểu `command not found` (Bash) hoặc `The term 'node' is not recognized` (PowerShell).

Một tình huống thường gặp:

- Terminal bên ngoài tìm được `node` vì phiên shell đã đọc cấu hình bổ sung thư mục cài đặt vào `PATH`.
- IDE được khởi chạy từ menu trước khi cấu hình đó có hiệu lực, nên môi trường IDE đang giữ giá trị cũ.
- Terminal mới tạo **bên trong IDE đang chạy** vẫn không nhìn thấy vị trí chương trình mong muốn nếu cấu hình khởi tạo shell không bổ sung nó.

Chiều ngược lại cũng có thể xảy ra: IDE hoặc cài đặt terminal thêm một thư mục riêng vào `PATH`, nên chương trình chạy trong IDE nhưng không chạy ở terminal bên ngoài.

**Không nên sửa `PATH` bằng cách thay toàn bộ chuỗi mà không biết giá trị cũ.** Cấu hình sai có thể khiến shell không tìm thấy những chương trình cơ bản. Khi chẩn đoán, hãy kiểm tra đường dẫn đến chương trình, cách phiên shell được khởi tạo và nơi cấu hình `PATH` thực sự có hiệu lực.

## 6. Bash, PowerShell và các tập tin cấu hình phiên shell

Môi trường ban đầu của shell là một phần của câu chuyện. Trong quá trình khởi tạo, shell có thể đọc tệp cấu hình và bổ sung biến, alias, hàm hoặc đường dẫn chương trình.

### Bash trên Linux và các môi trường Unix tương thích

Bash phân biệt phiên **login** và **non-login**, **interactive** và **non-interactive**. Các kiểu phiên có thể đọc những tệp khởi tạo khác nhau:

- Bash interactive non-login thường đọc `~/.bashrc`.
- Bash login thường đọc `/etc/profile` và tệp cấu hình login đầu tiên phù hợp trong `~/.bash_profile`, `~/.bash_login` hoặc `~/.profile`.
- Bash non-interactive có quy tắc khác; không nên mặc định rằng nó sẽ đọc cùng cấu hình của terminal tương tác.

Không phải mọi terminal được mở từ IDE đều là login shell; cấu hình terminal và tham số khởi chạy quyết định điều đó. Do vậy, thêm một dòng thiết lập `PATH` vào tệp cấu hình của phiên login có thể không giúp một phiên interactive non-login nhận được giá trị mong muốn, trừ khi các tệp cấu hình có cơ chế nạp lẫn nhau.

Bạn có thể kiểm tra một vài thuộc tính của phiên Bash:

```bash
printf 'Shell được cấu hình: %s\n' "$SHELL"
printf 'Tên tiến trình shell: %s\n' "$0"
case $- in *i*) echo 'interactive';; *) echo 'non-interactive';; esac
```

`$SHELL` thường phản ánh shell mặc định được cấu hình cho tài khoản và **không nhất thiết** là shell đang chạy. `$0` cùng các thông tin tiến trình giúp quan sát phiên hiện tại, nhưng không nên chỉ dựa vào một biến để xác định mọi đặc điểm của shell.

### PowerShell trên Windows và hệ điều hành khác

PowerShell hỗ trợ **profile script**, thường được truy cập qua biến `$PROFILE`, để cấu hình shell khi khởi động. Tùy host, phiên và tham số khởi chạy như `-NoProfile`, profile có thể được đọc hoặc bỏ qua.

```powershell
$PROFILE
Test-Path $PROFILE
$PSVersionTable.PSVersion
```

Lệnh trên lần lượt cho biết đường dẫn profile gắn với phiên hiện tại, profile ấy có tồn tại không và phiên bản PowerShell. PowerShell cũng phân biệt các profile theo người dùng/host; `$PROFILE` là đường dẫn của một profile cụ thể, không đại diện cho tất cả tệp profile có thể có.

Nếu một biến được thiết lập trong profile, việc nó có xuất hiện trong terminal IDE hay không tùy profile có được tải trong phiên shell ấy. Ngoài ra, PowerShell 5.1 (`powershell.exe`) và PowerShell 7+ (`pwsh`) là những phiên bản khác nhau, có cấu hình và đường dẫn profile không hoàn toàn giống nhau.

## 7. Thay đổi biến môi trường trong một phiên terminal

Hãy phân biệt **biến trong shell**, **biến môi trường được xuất cho chương trình con** và **thiết lập môi trường lâu dài của hệ điều hành**.

Trong Bash:

```bash
APP_MODE=dev
export APP_MODE
printf 'Trong Bash: %s\n' "$APP_MODE"
```

`APP_MODE=dev` tạo hoặc gán biến trong shell. `export` cho phép giá trị đó xuất hiện trong môi trường của các tiến trình con được chạy sau đó. Cú pháp ngắn `APP_MODE=dev node app.js` sẽ truyền giá trị cho lệnh `node` được gọi theo cú pháp đó mà không cần duy trì phép gán trong shell hiện tại.

Trong PowerShell:

```powershell
$env:APP_MODE = 'dev'
Write-Output "Trong PowerShell: $env:APP_MODE"
```

Cú pháp `$env:APP_MODE` thao tác trực tiếp với biến môi trường của tiến trình PowerShell, nên chương trình chạy từ phiên ấy sau đó thường kế thừa giá trị. Nếu chỉ gán `$APP_MODE = 'dev'` thì đây là một biến PowerShell thông thường, không tự trở thành biến môi trường của chương trình con.

Để quan sát quá trình kế thừa trên cả hai shell, bạn có thể dùng một chương trình Node.js đã cài đặt:

```bash
# Bash
export APP_MODE=dev
node -e 'console.log(process.env.APP_MODE)'
```

```powershell
# PowerShell
$env:APP_MODE = 'dev'
node -e 'console.log(process.env.APP_MODE)'
```

Trong cả hai trường hợp, kết quả dự kiến là `dev`. Nếu `node` không được tìm thấy, đó là một vấn đề phân giải chương trình cần xử lý trước khi kiểm tra biến. Có thể thay Node.js bằng bất cứ chương trình đã cài nào có khả năng đọc biến môi trường.

Khi đóng phiên terminal, các giá trị chỉ thiết lập tạm trong shell đó thường mất đi. Để thiết lập bền vững, hãy sử dụng cơ chế cấu hình phù hợp với hệ điều hành, shell hoặc dự án; sau đó xác nhận phiên mới thực sự nhận được giá trị.

## 8. Vì sao terminal mới có thể vẫn dùng môi trường cũ?

Giả sử bạn cài một chương trình và cập nhật `PATH` ở cấp hệ điều hành **sau khi IDE đã mở**. Một terminal mới mở *trong chính tiến trình IDE đó* có thể vẫn dựa trên bản môi trường cũ của IDE. Một số IDE chủ động làm mới hoặc bổ sung môi trường từ shell; cách xử lý cụ thể tùy phần mềm, phiên bản và cấu hình.

Hãy phân biệt các hành động sau:

| Hành động | Ảnh hưởng thường gặp |
| --- | --- |
| Mở thêm tab terminal trong IDE | Tạo phiên shell mới; thường lấy môi trường từ IDE và cấu hình terminal hiện tại |
| Đóng rồi mở lại tab terminal | Khởi tạo lại phiên shell, nên các thay đổi tạm ở phiên cũ không còn |
| Sửa profile shell | Có thể ảnh hưởng các phiên shell mới nếu đúng loại phiên có đọc profile |
| Sửa `PATH` ở cấp hệ điều hành | Không bảo đảm thay đổi môi trường của những tiến trình IDE đang chạy |
| Thoát hoàn toàn và khởi động lại IDE | Giúp IDE có cơ hội nhận môi trường mới từ trình khởi chạy, tùy hệ điều hành và cách khởi động |
| Chạy IDE từ một terminal | Có thể truyền môi trường của terminal đó cho tiến trình IDE mới, nếu thực sự tạo tiến trình mới |

Ở hành động cuối, cần lưu ý: một lệnh mở IDE có thể **tái sử dụng tiến trình IDE đang tồn tại**, khi đó không thể mặc định rằng môi trường của cửa sổ mới giống hoàn toàn môi trường của terminal gọi lệnh.

## 9. Terminal tích hợp khác Run/Debug và build task

Nút **Run**, **Debug** hoặc lệnh **Build Task** trong IDE có thể khởi chạy chương trình theo cơ chế riêng. Thông thường chúng cho phép cấu hình đường dẫn chạy, biến môi trường, đối số và công cụ thực thi; chúng không bắt buộc sử dụng chính terminal tương tác mà bạn đang mở.

Ví dụ, bạn thiết lập trong terminal tích hợp:

```bash
export APP_MODE=dev
```

Sau đó nhấn Run trong IDE. Ứng dụng **không được bảo đảm** sẽ thấy `APP_MODE=dev`, vì tiến trình Run/Debug có thể được khởi chạy bởi IDE hoặc một trình quản lý tác vụ riêng chứ không phải từ phiên shell đã được `export` biến.

Vì vậy, nếu ứng dụng nhận cấu hình sai khi Run/Debug:

1. Kiểm tra cấu hình Run/Debug của đúng mục tiêu đang chạy, đặc biệt biến môi trường và CWD.
2. Kiểm tra cấu hình build task nếu ứng dụng được chạy qua task.
3. Đối chiếu `PATH`, biến liên quan và phiên bản công cụ ngay trong **tiến trình đang lỗi**, bằng cách in ra các giá trị không nhạy cảm nếu cần.
4. Không coi kết quả chạy tay trong terminal tích hợp là bằng chứng mọi chế độ thực thi của IDE sẽ tương đương.

Một terminal được gọi là *integrated* chỉ vì nó nằm trong cửa sổ IDE. Điều này không có nghĩa mọi tiện ích mở rộng, debugger hoặc tác vụ build đều dùng chung shell, CWD hoặc môi trường.

## 10. Ví dụ cấu hình môi trường terminal theo dự án

Một số IDE cho phép chỉ định biến môi trường khi tạo terminal mới. Trong VS Code, ví dụ cấu hình dưới đây đặt biến `APP_MODE` cho các terminal tích hợp trên Windows và Linux:

```json
{
  "terminal.integrated.env.windows": {
    "APP_MODE": "dev"
  },
  "terminal.integrated.env.linux": {
    "APP_MODE": "dev"
  }
}
```

Đây là ví dụ về nội dung **cài đặt VS Code** (trong tệp `settings.json` ở phạm vi phù hợp), không phải cú pháp chạy trong shell. Trên macOS, thiết lập tương ứng là `terminal.integrated.env.osx`. Khi thay đổi cấu hình, hãy mở phiên terminal mới để kiểm tra lại.

Cài đặt của terminal không tự động quyết định môi trường của mọi cấu hình Run/Debug hay build task. Nếu ứng dụng phụ thuộc `APP_MODE`, hãy cấu hình riêng cho cách chạy thực tế hoặc sử dụng cơ chế cấu hình được dự án thống nhất.

Không đưa mật khẩu, API key hoặc token vào cấu hình dự án được đưa lên hệ thống quản lý phiên bản. Sử dụng cơ chế quản lý bí mật phù hợp; nếu cần biến môi trường, hãy tránh ghi giá trị bí mật vào log.

## 11. Terminal cục bộ, WSL, container và môi trường từ xa

Một terminal nằm trong cửa sổ IDE không nhất thiết chạy trên cùng hệ điều hành với giao diện IDE. Ví dụ:

- **Terminal cục bộ trên Windows:** shell chạy trong môi trường Windows, thường dùng đường dẫn như `C:\Projects\demo` và `PATH` của Windows.
- **Terminal trong WSL:** shell có thể chạy trong môi trường Linux của WSL, dùng đường dẫn như `/home/user/demo`, biến môi trường và công cụ của môi trường đó.
- **Terminal trong container:** chương trình chạy trong hệ tệp, bộ công cụ và môi trường của container.
- **Terminal qua SSH:** các lệnh chạy trên máy từ xa với quyền truy cập, công cụ và `PATH` của phiên trên máy đó.

Một IDE có thể hiển thị các bối cảnh này trong giao diện tương tự nhau, nhưng lệnh chạy trên môi trường đích tương ứng. Khi gặp lỗi “tệp tồn tại mà lệnh không thấy” hoặc “có chương trình ở máy mình mà terminal không chạy được”, hãy xác định **mã nguồn và terminal đang chạy ở đâu** trước khi sửa đường dẫn.

Đừng tự động dùng cú pháp của Bash cho PowerShell hoặc đường dẫn Windows cho shell Linux. Khác biệt về dấu phân tách thư mục, định dạng đường dẫn, biến môi trường, quoting và cơ chế tìm lệnh có thể tạo ra lỗi khó nhận ra.

## 12. Quy trình chẩn đoán lỗi: “Chạy được ngoài IDE, lỗi trong IDE”

Giả sử `node --version` chạy thành công trong một terminal hệ thống nhưng báo không tìm thấy lệnh khi nhập vào terminal tích hợp của IDE. Hãy kiểm tra theo thứ tự để tìm đúng nguyên nhân:

**Bước 1 — Xác nhận cùng môi trường thực thi.** Kiểm tra terminal ngoài và terminal trong IDE đang chạy trên Windows, Linux, WSL, container hay máy từ xa. Hai terminal ở hai môi trường khác nhau có thể không có cùng công cụ đã cài.

**Bước 2 — Xác nhận shell.** Terminal ngoài có thể dùng Bash, còn IDE dùng PowerShell, hoặc hai phiên Bash khác loại login/non-login. Kiểm tra profile terminal và cơ chế khởi tạo shell.

**Bước 3 — So sánh kết quả phân giải lệnh.** Trong Bash chạy `type -a node`; trong PowerShell chạy `Get-Command node -All`. Nếu một phía không thấy lệnh, kiểm tra `PATH`, vị trí cài chương trình và tệp cấu hình đã thay đổi môi trường.

**Bước 4 — So sánh CWD và biến liên quan.** Một số chương trình dựa vào đường dẫn tương đối, biến như `JAVA_HOME`, `PYTHONPATH`, cấu hình môi trường dự án hoặc file cấu hình trong thư mục hiện tại. Chỉ so sánh những biến có liên quan, tránh xuất toàn bộ thông tin nhạy cảm.

**Bước 5 — Tạo phiên mới phù hợp.** Sau khi sửa đúng cấu hình, mở terminal tích hợp mới. Nếu IDE đang giữ môi trường cũ, hãy thoát hoàn toàn rồi mở lại IDE bằng cách khởi chạy phù hợp. Kiểm tra lại bằng lệnh kiểm chứng ban đầu.

**Bước 6 — Kiểm tra nhánh Run/Debug nếu đó là nơi lỗi.** Nếu câu lệnh chạy tốt trong terminal tích hợp nhưng thất bại khi nhấn Run, chuyển sang đối chiếu môi trường và CWD của cấu hình Run/Debug thay vì tiếp tục sửa terminal.

Ví dụ, khi xác định `PATH` của phiên terminal không chứa thư mục cài Node.js, kết luận phù hợp là **shell không phân giải được chương trình trong môi trường hiện tại**. Không nên vội kết luận Node.js chưa được cài hoặc mã nguồn dự án có lỗi.

## 13. Liên hệ với script, pipeline, luồng vào ra và mã thoát

Terminal tích hợp cũng có thể dùng để phát triển và thử script. Script chạy từ shell trong IDE thường dùng CWD và môi trường của tiến trình khởi chạy nó, vì vậy luôn kiểm tra biến và đường dẫn trước khi tự động hóa hàng loạt.

Ví dụ Bash:

```bash
node --version > tool-version.txt 2> tool-error.txt
echo "Mã thoát: $?"
```

Ký hiệu `>` chuyển đầu ra tiêu chuẩn (stdout) vào một tệp, còn `2>` chuyển đầu ra lỗi tiêu chuẩn (stderr) vào tệp khác. Giá trị `$?` trong Bash ngay sau lệnh phản ánh mã thoát của lệnh vừa chạy. Nếu IDE không tìm thấy `node`, shell có thể ghi thông tin lỗi vào `tool-error.txt` và trả về mã thoát khác `0`.

Ví dụ PowerShell:

```powershell
node --version 1> tool-version.txt 2> tool-error.txt
Write-Output "Mã thoát chương trình: $LASTEXITCODE"
```

PowerShell có cơ chế luồng dữ liệu riêng và sự khác biệt về cách chuyển hướng, mã hóa hoặc định dạng đầu ra tùy phiên bản. Với chương trình bên ngoài như `node`, `$LASTEXITCODE` là nơi xem mã thoát gần nhất của chương trình; cần đọc ngay sau lệnh cần kiểm tra. Với cmdlet PowerShell, việc đánh giá thành công/thất bại có quy tắc riêng, nên không nên xem `$LASTEXITCODE` là mã thoát áp dụng cho mọi loại lệnh.

Trong Bash, một pipeline thông thường có mã thoát của lệnh cuối, trừ khi cấu hình như `set -o pipefail` được bật. PowerShell xử lý pipeline theo mô hình đối tượng và quản lý lỗi khác Bash. Khi tự động hóa trong IDE, các điểm khác biệt này ảnh hưởng đến việc build task báo thành công hay thất bại, cũng như cách phát hiện lỗi ở các bước trung gian.

## 14. Bài tập thực hành

**Bài 1 — Ghi nhận môi trường của terminal.** Mở terminal tích hợp và terminal ngoài. Với từng phiên, ghi lại shell đang dùng, kết quả của `pwd` hoặc `Get-Location`, đường dẫn đến một công cụ có sẵn (`git`, `node` hoặc `python`) và phiên bản công cụ. Giải thích điểm nào giống, điểm nào khác.

**Bài 2 — Thử kế thừa biến.** Trong Bash, chạy `export APP_MODE=dev`; trong PowerShell, chạy `$env:APP_MODE = 'dev'`. Dùng một chương trình đã cài để đọc biến này từ tiến trình con. Mở terminal mới và kiểm tra liệu giá trị còn tồn tại không; giải thích kết quả dựa trên phạm vi của biến.

**Bài 3 — Thay đổi thư mục làm việc.** Tạo một thư mục thử nghiệm, mở terminal từ một vị trí khác rồi dùng đường dẫn tương đối để truy cập tệp trong thư mục ấy. Dùng `pwd`/`Get-Location` để giải thích vì sao một đường dẫn tìm được hoặc không tìm được tệp.

**Bài 4 — Đối chiếu Run/Debug.** Nếu IDE cho phép, chạy một chương trình in ra CWD và một biến không nhạy cảm bằng hai cách: chạy tay trong terminal tích hợp và nhấn Run/Debug. So sánh giá trị; chỉ ra tiến trình và cấu hình nào cần thay đổi nếu kết quả khác nhau.

**Bài 5 — Phân tích tình huống.** Một công cụ mới cài chạy được trong terminal hệ thống nhưng terminal IDE không nhận. Nêu ít nhất ba giả thuyết có thể kiểm tra và lệnh quan sát tương ứng. Trình bày thứ tự xử lý trước khi quyết định cài đặt lại công cụ.

Khi làm việc trong IDE, hãy luôn xác định bốn yếu tố: **terminal đang kết nối đến môi trường nào, shell nào đang chạy, thư mục làm việc hiện tại là gì và những biến môi trường nào được kế thừa**. Từ bốn dữ kiện này, bạn có thể giải thích phần lớn sự khác biệt giữa chạy lệnh thủ công, viết script và chạy ứng dụng qua các cơ chế tích hợp của IDE.
