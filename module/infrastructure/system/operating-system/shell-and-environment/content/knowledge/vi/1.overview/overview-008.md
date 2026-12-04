# Phân biệt giao diện đồ họa và giao diện dòng lệnh

Khi làm việc với hệ điều hành, người dùng thường tương tác qua hai kiểu giao diện chính: giao diện đồ họa (Graphical User Interface, GUI) và giao diện dòng lệnh (Command-Line Interface, CLI). Cả hai đều giúp thực hiện công việc như mở chương trình, quản lý tệp, tìm kiếm dữ liệu và cấu hình hệ thống, nhưng chúng tổ chức thao tác theo những cách khác nhau.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, việc phân biệt hai giao diện này là bước nền tảng để làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát và script. Khi hiểu công việc đang được thực hiện ở lớp nào, bạn sẽ chọn được cách thao tác phù hợp và dễ tìm nguyên nhân khi có lỗi.

## 1. Giao diện đồ họa (GUI) là gì?

GUI cho phép người dùng tương tác với hệ điều hành hoặc ứng dụng thông qua các thành phần trực quan như cửa sổ, biểu tượng, nút bấm, menu, hộp thoại, thanh công cụ và con trỏ chuột. Trên thiết bị cảm ứng, thao tác chạm và cử chỉ có thể thay thế chuột.

Ví dụ quen thuộc là File Explorer trên Windows, Finder trên macOS và các trình quản lý tệp trên môi trường Linux. Khi muốn mở một thư mục, người dùng có thể nhấp đúp vào biểu tượng của thư mục. Khi muốn sao chép tệp, họ có thể chọn tệp, dùng lệnh Copy rồi Paste hoặc kéo thả đến vị trí đích.

GUI thường cung cấp những gợi ý trực tiếp về thao tác có thể thực hiện. Menu hiển thị các lệnh, biểu tượng gợi ý chức năng, hộp thoại cho phép chọn tệp và nhiều ứng dụng hiển thị trạng thái ngay trên màn hình. Vì vậy, GUI thuận tiện khi cần quan sát bố cục, xem trước nội dung hoặc thao tác với một số ít đối tượng.

Tuy nhiên, giao diện trực quan không có nghĩa là mọi trạng thái đều dễ nhìn thấy. Một số tùy chọn nằm sâu trong nhiều lớp menu; phần mở rộng tệp hoặc tệp ẩn có thể đang bị giấu; thao tác kéo thả cũng có thể tạo ra kết quả khác nhau tùy vị trí và ứng dụng. Khi cần lặp lại chính xác một chuỗi thao tác trên nhiều tệp, việc thực hiện bằng chuột có thể mất thời gian và khó kiểm tra.

## 2. Giao diện dòng lệnh (CLI) là gì?

CLI cho phép người dùng điều khiển hệ thống bằng cách nhập lệnh dưới dạng văn bản. Một lệnh thường chỉ rõ chương trình cần chạy, các tùy chọn, dữ liệu đầu vào và đối tượng cần xử lý. Kết quả thường được trả về dưới dạng văn bản, mã trạng thái hoặc dữ liệu được chuyển tiếp cho lệnh khác.

Ví dụ, thay vì mở trình quản lý tệp để xem thư mục hiện tại, người dùng có thể nhập một lệnh. Trong Bash:

```bash
pwd
ls -la
```

Trong PowerShell:

```powershell
Get-Location
Get-ChildItem -Force
```

Lệnh đầu tiên trong mỗi ví dụ hiển thị thư mục làm việc hiện tại. Lệnh thứ hai liệt kê nội dung thư mục, kể cả các mục ẩn theo cách hiển thị của shell tương ứng.

CLI đặc biệt hữu ích khi cần xử lý hàng loạt, tự động hóa công việc, kết hợp nhiều chương trình, làm việc qua kết nối từ xa hoặc vận hành máy chủ không có màn hình đồ họa. Một script có thể lưu lại chuỗi lệnh để chạy lại, chia sẻ và đưa vào quy trình triển khai.

Đổi lại, người dùng cần biết tên lệnh, cú pháp, tùy chọn và cách shell diễn giải ký tự. Gõ sai đường dẫn hoặc đặt dấu nháy không đúng có thể khiến lệnh thất bại hoặc tác động đến một đối tượng khác dự kiến. Vì vậy, CLI đòi hỏi sự chú ý đến cú pháp và ngữ cảnh thực thi.

## 3. Phân biệt terminal, shell và lệnh CLI

Ba khái niệm này thường xuất hiện cùng nhau nhưng không đồng nghĩa:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Terminal (trình giả lập thiết bị đầu cuối) | Cung cấp cửa sổ hoặc phiên để nhập văn bản và xem kết quả | Windows Terminal, GNOME Terminal |
| Shell | Đọc và diễn giải lệnh, quản lý môi trường, rồi khởi chạy chương trình hoặc xử lý cấu trúc lệnh | Bash, PowerShell, Zsh |
| Chương trình/lệnh | Thực hiện một chức năng cụ thể được yêu cầu | `grep`, `git`, `python`, `Get-ChildItem` |

Có thể hình dung terminal là nơi giao tiếp, shell là bộ phận hiểu câu lệnh, còn chương trình là thành phần thực hiện công việc. Mở Windows Terminal không có nghĩa là bạn đang dùng Bash: cửa sổ đó có thể chạy PowerShell, Command Prompt hoặc một shell khác. Tương tự, một lệnh như `git` là chương trình có thể được gọi từ nhiều shell khác nhau.

Shell cũng không chỉ đơn giản chuyển nguyên văn nội dung người dùng nhập đến chương trình. Tùy shell, nó có thể xử lý biến, dấu nháy, ký tự đại diện, chuyển hướng luồng, pipeline và các cấu trúc điều khiển trước khi chạy lệnh. Vì thế, cùng một chuỗi ký tự có thể có ý nghĩa khác nhau trong Bash và PowerShell.

## 4. So sánh GUI và CLI

| Tiêu chí | GUI | CLI |
| --- | --- | --- |
| Cách tương tác | Nhấp, chạm, kéo thả, chọn menu | Nhập lệnh và tham số bằng văn bản |
| Khả năng khám phá | Thường dễ thấy chức năng qua nút, menu và biểu tượng | Cần biết hoặc tra cứu tên lệnh và cú pháp |
| Công việc trực quan | Thuận tiện khi xem trước ảnh, bố cục, cửa sổ và trạng thái | Có thể cần lệnh hoặc công cụ bổ trợ để xem nội dung trực quan |
| Lặp lại thao tác | Có thể phải thực hiện lại từng bước | Có thể lưu lệnh thành script và chạy nhiều lần |
| Xử lý hàng loạt | Có thể làm được, nhưng thao tác thủ công dễ tốn thời gian | Thường thuận tiện khi lọc, đổi tên hoặc xử lý nhiều đối tượng |
| Tự động hóa | Phụ thuộc khả năng tự động hóa của ứng dụng | Shell và script cung cấp cơ chế tự động hóa trực tiếp |
| Độ chính xác | Phụ thuộc lựa chọn trực quan và trạng thái giao diện | Có thể chỉ rõ đường dẫn, tùy chọn và điều kiện xử lý |
| Phản hồi | Thường thể hiện bằng hình ảnh, thông báo hoặc trạng thái | Thường thể hiện qua văn bản, luồng dữ liệu và mã thoát |
| Yêu cầu ban đầu | Dễ tiếp cận với người mới khi chức năng được hiển thị rõ | Cần học cú pháp và cách môi trường dòng lệnh hoạt động |

Không có giao diện nào luôn tốt hơn giao diện còn lại. Hiệu quả phụ thuộc vào loại công việc, số lượng đối tượng, mức độ lặp lại và khả năng kiểm tra kết quả.

## 5. Thực hiện cùng một công việc bằng GUI và CLI

Giả sử bạn cần tạo thư mục `reports`, sao chép tệp `report.txt` vào đó và tìm các dòng có chữ `ERROR` trong tệp nhật ký `app.log`.

### Thực hiện bằng GUI

1. Mở trình quản lý tệp và đi đến thư mục đang chứa `report.txt` cùng `app.log`.
2. Tạo thư mục mới có tên `reports`.
3. Chọn `report.txt`, sao chép rồi mở `reports` và dán tệp vào đó.
4. Mở `app.log` bằng trình soạn thảo văn bản, sau đó dùng chức năng tìm kiếm với từ khóa `ERROR`.

Cách này dễ quan sát từng bước. Bạn có thể kiểm tra tên tệp và vị trí thư mục bằng mắt, nhưng phải lặp lại thao tác nếu có nhiều thư mục cần xử lý.

### Thực hiện bằng Bash

```bash
mkdir -p reports
cp report.txt reports/
grep -n "ERROR" app.log
```

- `mkdir -p reports` tạo thư mục `reports`; nếu thư mục đã tồn tại thì lệnh không báo lỗi chỉ vì lý do đó.
- `cp report.txt reports/` sao chép tệp vào thư mục đích.
- `grep -n "ERROR" app.log` tìm các dòng chứa `ERROR` và hiển thị số dòng.

### Thực hiện bằng PowerShell

```powershell
New-Item -ItemType Directory -Path .\reports -Force
Copy-Item -Path .\report.txt -Destination .\reports\
Select-String -Path .\app.log -Pattern 'ERROR'
```

- `New-Item` tạo thư mục; `-Force` cho phép lệnh xử lý trường hợp đường dẫn đã tồn tại theo quy tắc của cmdlet.
- `Copy-Item` sao chép tệp đến thư mục đích.
- `Select-String` tìm văn bản khớp với mẫu trong tệp nhật ký.

Hai nhóm lệnh cho kết quả công việc tương tự nhưng cú pháp và cách biểu diễn dữ liệu khác nhau. Bash thường kết hợp các chương trình nhỏ thông qua văn bản. PowerShell thường truyền các đối tượng có thuộc tính giữa các cmdlet. Khi chuyển từ shell này sang shell khác, không nên mặc định rằng có thể dùng nguyên xi mọi lệnh hoặc cách quoting.

## 6. Đọc một lệnh CLI

Hãy xem lệnh Bash sau:

```bash
grep -n "permission denied" ./logs/app.log
```

Có thể tách lệnh thành các phần:

- `grep` là tên chương trình được gọi.
- `-n` là tùy chọn yêu cầu hiển thị số dòng.
- `"permission denied"` là mẫu tìm kiếm. Dấu nháy giữ cụm từ có dấu cách thành một đối số.
- `./logs/app.log` là đường dẫn tương đối đến tệp cần tìm.

Đường dẫn tương đối được tính từ thư mục làm việc hiện tại của tiến trình. Vì vậy, cùng một lệnh có thể chạy thành công ở thư mục này nhưng thất bại ở thư mục khác. Dùng `pwd` trong Bash hoặc `Get-Location` trong PowerShell để kiểm tra vị trí hiện tại trước khi thao tác.

Nếu đường dẫn có dấu cách, hãy đặt nó trong dấu nháy phù hợp với shell. Ví dụ:

```bash
cd "/home/user/Work Projects/demo"
```

```powershell
Set-Location "C:\Work Projects\demo"
```

Dấu nháy giúp shell coi toàn bộ đường dẫn là một đối số. Quy tắc xử lý dấu nháy, dấu gạch chéo ngược và ký tự đặc biệt phụ thuộc shell; khi viết script, cần dùng cú pháp của đúng môi trường đang chạy.

## 7. Vì sao CLI phù hợp với tự động hóa?

CLI cho phép ghép các bước thành một quy trình. Kết quả của lệnh này có thể trở thành đầu vào của lệnh tiếp theo thông qua pipeline. Ví dụ trong Bash:

```bash
grep "ERROR" app.log | sort | uniq -c
```

Lệnh trên lọc các dòng chứa `ERROR`, sắp xếp chúng rồi đếm số lần xuất hiện của từng dòng giống nhau. Ký hiệu `|` chuyển đầu ra tiêu chuẩn của lệnh bên trái sang đầu vào tiêu chuẩn của lệnh bên phải.

PowerShell cũng hỗ trợ pipeline:

```powershell
Get-Content .\app.log | Select-String 'ERROR'
```

Trong pipeline PowerShell, dữ liệu thường được truyền dưới dạng đối tượng .NET thay vì chỉ là các dòng văn bản thuần. Sự khác biệt này ảnh hưởng đến cách lọc, sắp xếp và định dạng dữ liệu.

Các chương trình CLI thường sử dụng ba luồng cơ bản:

- **Đầu vào tiêu chuẩn (stdin):** dữ liệu mà chương trình đọc vào.
- **Đầu ra tiêu chuẩn (stdout):** kết quả thông thường của chương trình.
- **Đầu ra lỗi tiêu chuẩn (stderr):** thông báo lỗi hoặc thông tin chẩn đoán.

Chương trình cũng trả về mã thoát để cho biết kết quả thực thi. Theo quy ước phổ biến, mã `0` biểu thị thành công và mã khác `0` biểu thị một trạng thái cần chú ý; ý nghĩa cụ thể vẫn do từng chương trình quy định. Trong Bash, có thể xem mã thoát gần nhất bằng `echo $?`. Trong PowerShell, `$LASTEXITCODE` chứa mã thoát của chương trình thực thi bên ngoài gần nhất; biến `$?` cho biết lệnh hoặc thao tác ngay trước đó có thành công theo cách PowerShell đánh giá hay không.

Khi đưa lệnh vào script, việc kiểm tra mã thoát giúp quyết định có tiếp tục bước kế tiếp hay dừng lại để xử lý lỗi. Đây là một trong những lý do CLI phù hợp với tác vụ định kỳ và quy trình tự động.

## 8. Biến môi trường và PATH trong môi trường dòng lệnh

Shell chạy trong một môi trường có các biến lưu thông tin như thư mục người dùng, cấu hình và vị trí chương trình. Ví dụ, Bash thường dùng `$HOME` để tham chiếu thư mục cá nhân; PowerShell trên Windows thường dùng `$env:USERPROFILE`.

Biến `PATH` chứa danh sách thư mục mà hệ điều hành hoặc shell dùng để tìm chương trình khi người dùng nhập tên lệnh. Nếu một chương trình đã được cài nhưng shell báo không tìm thấy lệnh, một nguyên nhân thường gặp là thư mục chứa chương trình chưa có trong `PATH`, hoặc terminal đang mở chưa nhận cấu hình môi trường mới.

GUI cũng sử dụng thông tin môi trường và có thể khởi chạy chương trình đã cài đặt. Khác biệt nằm ở cách người dùng yêu cầu thao tác và cách kết quả được trình bày. Khi làm việc với CLI, hiểu thư mục hiện tại, đường dẫn tuyệt đối/tương đối và `PATH` giúp xác định chính xác chương trình hoặc tệp mà lệnh đang tham chiếu.

## 9. Khi nào nên chọn GUI, khi nào nên chọn CLI?

GUI thường là lựa chọn thuận tiện khi:

- Bạn cần xem ảnh, video, bố cục trang hoặc nội dung tài liệu bằng giao diện trực quan.
- Bạn chỉ cần thực hiện một vài thao tác trên số lượng nhỏ tệp.
- Bạn cần quan sát trạng thái của ứng dụng qua cửa sổ, biểu đồ hoặc hộp thoại.
- Chức năng cần dùng đã có sẵn trong menu và không cần lặp lại thường xuyên.

CLI thường phù hợp khi:

- Bạn cần xử lý nhiều tệp hoặc nhiều thư mục theo cùng một quy tắc.
- Bạn muốn lưu lại quy trình trong script để chạy lại.
- Bạn cần lọc, chuyển đổi hoặc kết hợp dữ liệu từ nhiều chương trình.
- Bạn làm việc trên máy chủ từ xa hoặc môi trường không có GUI.
- Bạn cần ghi lại chính xác lệnh đã chạy để kiểm tra hoặc chia sẻ với đồng đội.

Trong thực tế, hai giao diện thường được dùng kết hợp. Chẳng hạn, bạn có thể dùng GUI để đọc kết quả, xem ảnh hoặc chỉnh sửa tài liệu; dùng CLI để tìm tệp, xử lý hàng loạt, chạy kiểm tra và khởi động dịch vụ. Biết cả hai giúp bạn linh hoạt khi môi trường làm việc thay đổi.

## 10. Thực hành an toàn với CLI

Trước khi chạy lệnh có thể thay đổi dữ liệu hoặc cấu hình, hãy xác nhận ba điều:

1. **Đang đứng ở đâu?** Kiểm tra thư mục hiện tại bằng `pwd` hoặc `Get-Location`.
2. **Lệnh sẽ tác động đến đối tượng nào?** Đọc kỹ đường dẫn, mẫu tìm kiếm, tùy chọn và dấu nháy; kiểm tra lại nếu đường dẫn chứa dấu cách hoặc ký tự đặc biệt.
3. **Kết quả có đúng không?** Xem đầu ra, thông báo lỗi và mã thoát; với thao tác quan trọng, hãy kiểm tra lại tệp hoặc trạng thái sau khi chạy.

Trong PowerShell, nhiều cmdlet hỗ trợ `-WhatIf` để xem trước hành động mà không thực hiện thay đổi, ví dụ `Remove-Item -Path .\old-report.txt -WhatIf`. Chỉ dùng tùy chọn này khi cmdlet có hỗ trợ. Với lệnh từ chương trình bên ngoài, hãy đọc tài liệu và xác minh đối số trước khi thực thi vì `-WhatIf` không tự động áp dụng cho mọi chương trình.

Không nên chạy một lệnh chỉ vì tìm thấy nó trên mạng. Hãy hiểu lệnh nhận đầu vào gì, thay đổi những gì và chạy trong thư mục nào. Thói quen này đặc biệt quan trọng với các lệnh xóa, ghi đè, di chuyển hoặc thay đổi quyền truy cập.

## 11. Bài tập tự kiểm tra

1. Mở trình quản lý tệp và terminal. Xác định thư mục hiện tại trong terminal, sau đó tìm đúng thư mục đó trong GUI.
2. Tạo một thư mục tên `practice` bằng GUI, rồi liệt kê thư mục hiện tại bằng Bash hoặc PowerShell để xác nhận thư mục đã xuất hiện.
3. Tạo một tệp văn bản có vài dòng nội dung, trong đó có ít nhất một dòng chứa từ `ERROR`. Dùng chức năng tìm kiếm của trình soạn thảo và một lệnh CLI để tìm từ này.
4. Chạy một lệnh không tồn tại có chủ đích, quan sát thông báo lỗi và phân biệt thông báo đó với kết quả thành công của lệnh hợp lệ.
5. Giải thích terminal, shell và chương trình CLI khác nhau ở điểm nào. Nêu một công việc bạn sẽ chọn GUI và một công việc bạn sẽ chọn CLI, kèm lý do.

Sau khi hoàn thành, hãy tự kiểm tra xem bạn có thể xác định được giao diện đang sử dụng, shell đang chạy, thư mục làm việc và chương trình thực sự thực hiện lệnh hay chưa. Đây là nền tảng để học sâu hơn về đường dẫn, quoting, biến môi trường, pipeline, mã thoát và script.
