# Ảnh hưởng của thay đổi tới ứng dụng đã chạy

## 1. Vì sao vừa sửa PATH mà ứng dụng vẫn báo không tìm thấy lệnh?

Một tình huống phổ biến trên Windows:

1. Bạn cài một công cụ dòng lệnh và thêm thư mục của nó vào **PATH** trong giao diện **Environment Variables**.
2. Trong cửa sổ PowerShell hoặc CMD đã mở trước đó, bạn chạy tên công cụ nhưng nhận thông báo không tìm thấy.
3. Bạn mở một cửa sổ shell khác và lệnh lại chạy được; hoặc thậm chí cửa sổ mới vẫn chưa nhận thay đổi nếu nó được khởi chạy từ một ứng dụng cha đang giữ môi trường cũ.

Điều này không nhất thiết là lỗi cài đặt. Nguyên nhân quan trọng là **biến môi trường trong Windows tồn tại dưới nhiều phạm vi**. Mỗi tiến trình có một **environment block** của riêng nó, thường được tạo từ environment của tiến trình cha tại thời điểm tiến trình con được tạo. Thay đổi giá trị lưu ở mức User hoặc Machine **không tự ghi đè environment của mọi tiến trình đang chạy**.

Minh họa khái niệm:

~~~text
10:00  Explorer/launcher  [PATH phiên bản A]
             |
             +-- PowerShell cũ       [PATH phiên bản A]
             |       +-- child.exe   [thừa hưởng A nếu không override]
             |
10:05  Cập nhật PATH User/Machine lên phiên bản B
             |
             +-- PowerShell cũ       [vẫn có thể giữ A]
             |       +-- new.exe     [vẫn có thể thừa hưởng A]
             |
10:10  Launcher đã làm mới environment [PATH phiên bản B]
             |
             +-- PowerShell mới      [thừa hưởng B]
~~~

Sơ đồ chỉ thể hiện một **kịch bản có thể xảy ra**. Windows không bảo đảm mọi launcher sẽ tự làm mới environment sau khi thay đổi Registry. Một cửa sổ mới được mở từ **tiến trình cha nào** mới là yếu tố quan trọng; cụm từ “cửa sổ mới” tự nó không đảm bảo có biến mới.

Bài học thuộc chương **Môi trường Windows** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; thực hành script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này tập trung vào câu hỏi: **một thay đổi môi trường tác động tới ứng dụng đã chạy, ứng dụng sẽ chạy tiếp và các tiến trình được khởi chạy sau đó như thế nào?**

**Sau bài học, bạn sẽ có thể:**

- Phân biệt phạm vi **Process**, **User** và **Machine** của biến môi trường Windows.
- Giải thích vì sao ứng dụng đang chạy thường **không tự nhận** biến PATH mới.
- Dự đoán child process sẽ kế thừa môi trường cũ hay mới dựa vào **launcher thực tế**.
- Dùng PowerShell và CMD để quan sát, thay đổi **phạm vi Process** và thử nghiệm không gây thay đổi vĩnh viễn.
- Hiểu Registry, thông báo <code>WM_SETTINGCHANGE</code>, Explorer, Windows Terminal, services và scheduler.
- Phân biệt cập nhật environment với việc ứng dụng tự **đọc lại file cấu hình** hoặc tự reload.
- Chọn cách xử lý phù hợp: sửa environment của shell hiện tại, tạo process mới, khởi động lại launcher hoặc restart dịch vụ khi cần.
- Kiểm tra PATH, command lookup, quoting và mã thoát mà không làm hỏng cấu hình máy.

## 2. Environment block: bức ảnh riêng của từng tiến trình

Trên Windows, một tiến trình có một tập các cặp **tên biến → giá trị**, ví dụ:

~~~text
TEMP=C:\Users\Example\AppData\Local\Temp
USERPROFILE=C:\Users\Example
PATH=C:\Windows\System32;C:\Windows;C:\Tools
MY_APP_MODE=development
~~~

Giá trị trên **chỉ để minh họa**, không phải PATH chuẩn của mọi máy. Một process được tạo bằng API như <code>CreateProcess</code> thường được cung cấp một environment block **sao chép từ tiến trình tạo nó**, trừ khi caller truyền block được xây dựng riêng hoặc có cơ chế khởi chạy khác.

Vì vậy:

- Tiến trình A có thể có <code>MY_APP_MODE=old</code>.
- Tiến trình B được tạo sau đó từ A có thể thừa hưởng <code>old</code>.
- Tiến trình C chạy từ một launcher khác có thể có <code>MY_APP_MODE=new</code>.
- Cả ba vẫn cùng tồn tại trên **một máy Windows và cùng tài khoản**.

Không có một “bảng biến môi trường đang chạy” duy nhất mà mọi process tự đồng bộ theo thời gian thực.

### 2.1. Các mức cấu hình và các process không phải một thứ

| Phạm vi | Lưu ở đâu, hiểu thế nào? | Ai thường thấy thay đổi? |
| --- | --- | --- |
| **Process** | Environment block của **process hiện tại** | Process đó và những child được tạo sau đó nếu kế thừa |
| **User** | Cấu hình môi trường bền vững của **tài khoản người dùng**; trên Windows thông thường được quản lý qua Registry | Những environment được xây dựng/làm mới từ cấu hình user sau thay đổi |
| **Machine** | Cấu hình môi trường bền vững ở mức **máy**; thường cần quyền nâng cao để sửa | Những environment được xây dựng/làm mới có sử dụng cấu hình máy |
| **Child tùy biến** | Environment do launcher tự tạo/truyền cho child | Riêng child đó và descendants phù hợp |
| **Application config** | File/Registry/settings riêng của ứng dụng | Tùy ứng dụng có reload hay không; **khác environment block** |

Một biến Process có thể có tên trùng biến User hoặc Machine và **giá trị khác**. Khi quan sát giá trị từ một shell, bạn thường thấy **giá trị trong environment của shell đó**, không phải kết quả truy vấn Registry ở thời điểm hiện tại.

### 2.2. Environment được kế thừa ở thời điểm tạo child

~~~mermaid
flowchart TD
    A["PowerShell cha: MY_MODE=old"] -->|"Tạo child #1"| B["Child #1 nhận old"]
    A -->|"Cha đổi MY_MODE=new"| C["PowerShell cha hiện có new"]
    C -->|"Tạo child #2"| D["Child #2 nhận new"]
    B --> E["Child #1 thường vẫn có old"]
    D --> F["Child #2 sử dụng new"]
~~~

Đây là trường hợp **mặc định khi launcher cho child kế thừa environment**. Một launcher có thể truyền một environment tùy biến, hoặc child tự sửa environment sau khi khởi động; khi ấy các giá trị có thể khác sơ đồ.

### 2.3. Điều gì không tự lan truyền?

- Child sửa biến environment của nó **không tự thay đổi** environment của parent.
- Parent sửa biến của chính nó **không tự sửa** biến của một child **đã được tạo trước đó**.
- Cập nhật User/Machine trong Registry **không tự ghi lại** environment của mọi process đang sống.
- Chỉ đóng tab và mở tab mới **không chắc** đã lấy biến mới nếu ứng dụng điều khiển tab vẫn giữ environment cũ.

**Nguyên tắc cốt lõi:** quan hệ cha–con mô tả đường **khởi tạo/kế thừa**, không phải đường đồng bộ environment hai chiều sau đó.

## 3. Nhìn từ PowerShell: ba phạm vi khác nhau

PowerShell trên Windows có hai kiểu thao tác thường gặp:

1. Provider <code>Env:</code> (ví dụ <code>$env:MY_VAR</code>) để đọc/đổi environment của **process PowerShell hiện tại**.
2. API .NET <code>[Environment]</code> với <code>EnvironmentVariableTarget</code> như <code>Process</code>, <code>User</code>, <code>Machine</code> để thao tác theo phạm vi được yêu cầu.

### 3.1. Đọc process environment đang chạy

~~~powershell
$env:Path

Get-Item Env:Path

[Environment]::GetEnvironmentVariable('Path', 'Process')
~~~

Những lệnh này hướng tới giá trị PATH **trong PowerShell hiện tại**. Windows thông thường coi tên biến môi trường **không phân biệt chữ hoa/chữ thường**, nên <code>Path</code> và <code>PATH</code> thường nói đến cùng một biến trên Windows. Đừng suy điều đó áp dụng giống hệt trên Linux, macOS hoặc Bash.

Để tránh in một PATH rất dài hoặc có thông tin nội bộ lên log chia sẻ, có thể chỉ kiểm tra một biến bài tập nhỏ thay vì dump toàn bộ environment.

### 3.2. Đọc cấu hình User và Machine

~~~powershell
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

Các câu lệnh trên truy vấn giá trị theo target **User** hoặc **Machine** ở Windows, có thể khác giá trị Process. Không nên cố ghép chúng thủ công rồi tuyên bố đã tái tạo chính xác PATH process:

- Environment của process có thể đã được launcher tùy biến.
- Các biến có thể được mở rộng/xử lý theo dạng giá trị Registry và quy tắc OS.
- PATH của User và Machine thường được kết hợp khi tạo environment, nhưng **quy tắc và những thành phần thực tế** còn tùy launcher/tài khoản.
- App hoặc shell có thể đã thêm các thư mục riêng sau khi startup.

### 3.3. Đổi giá trị trong PowerShell hiện tại

~~~powershell
$env:LESSON_WIN_ENV = 'alpha'
Write-Output "Current process: $env:LESSON_WIN_ENV"

[Environment]::SetEnvironmentVariable(
    'LESSON_WIN_ENV',
    'beta',
    'Process'
)

Write-Output "After process change: $env:LESSON_WIN_ENV"

Remove-Item Env:LESSON_WIN_ENV
~~~

Đây là thí nghiệm chỉ thay đổi **process PowerShell hiện tại**; nó không tạo cấu hình User/Machine bền vững. Kết thúc hoặc xóa biến trong chính session này không sửa Registry User/Machine.

Nếu <code>LESSON_WIN_ENV</code> đã tồn tại từ trước, bạn cần **lưu và khôi phục giá trị ban đầu** thay vì xóa; phần thực hành sau sẽ sử dụng tên riêng và kiểm tra tồn tại để giảm nguy cơ ảnh hưởng.

### 3.4. Đặt User/Machine là thay đổi bền vững

~~~powershell
# Chỉ minh họa API; KHÔNG chạy nếu không chủ động muốn đổi cấu hình:
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'User')
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'Machine')
~~~

- Target <code>User</code> cập nhật cấu hình bền vững của tài khoản trên Windows.
- Target <code>Machine</code> cập nhật cấu hình bền vững của hệ thống và thường cần quyền quản trị.
- **Không có lời hứa** các cửa sổ PowerShell đã mở sẽ đổi giá trị <code>$env:MY_TOOL_HOME</code> ngay.
- Cần hiểu **cơ chế thông báo/làm mới environment** và cách launcher tạo child mới.

Thay đổi bền vững không nên được thực hiện ngẫu nhiên trong bài tập. Đặc biệt tránh sửa PATH Machine trên máy đang dùng cho công việc quan trọng chỉ để minh họa inheritance.

## 4. Windows lưu cấu hình môi trường bền vững ở đâu?

Windows thông thường lưu nhiều cấu hình biến môi trường ở những Registry locations như:

~~~text
User:
  HKEY_CURRENT_USER\Environment

Machine:
  HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
~~~

Đây là những vị trí cấu hình **thường gặp trên Windows**, không phải nơi mọi process đọc mỗi lần dùng biến. Ngoài ra Windows có những giá trị môi trường phát sinh từ session, profile hoặc launcher; Registry locations kể trên **không mô tả hết** environment của một process thực tế.

### 4.1. Phân biệt cấu hình lưu và bản sao đang dùng

~~~mermaid
flowchart LR
    U["User configuration"] --> B["Launcher / OS tạo environment"]
    M["Machine configuration"] --> B
    X["Biến riêng do launcher thêm"] --> B
    B --> P["Process A environment block"]
    P -->|"Spawn với kế thừa"| C["Child B environment block"]
    U -.->|"Thay đổi User sau đó"| N["Cấu hình bền vững mới"]
    N -.->|"Không tự sửa mọi process cũ"| P
~~~

Nếu bạn chỉnh PATH User, cấu hình bền vững có thể đổi ngay, nhưng tiến trình PowerShell đang chạy vẫn giữ PATH của process nó. **Đổi cấu hình lưu và đổi environment của process là hai thao tác khác nhau.**

### 4.2. Đừng sửa Registry PATH bằng chuỗi nối ngây thơ

Một PATH hiện có thể chứa các mục hệ thống quan trọng, một phần do user và một phần do máy. Việc ghi đè nguyên PATH bằng một chuỗi mới có thể làm ứng dụng không tìm thấy executable, công cụ hệ thống hoặc công cụ build.

Nếu phải cập nhật PATH bền vững trong công việc thật, cần:

1. Xác định sửa **User** hay **Machine**.
2. Đọc và sao lưu **đúng phạm vi** trước khi thay.
3. Chuẩn hóa thành phần đường dẫn và tránh thêm trùng.
4. Không loại bỏ những mục không thuộc quyền quản lý.
5. Thực hiện thay đổi theo policy và quyền phù hợp.
6. Xác minh ở **một process mới được khởi tạo đúng launcher** thay vì chỉ nhìn ngay shell cũ.
7. Có đường rollback và thông báo rõ ứng dụng/service nào phải tạo lại.

**Không** dùng bài tập trong chương này để viết đè PATH Registry thật.

## 5. Thay đổi User/Machine có làm ứng dụng đang chạy nhận ngay không?

**Thông thường là không.** Một process đang chạy giữ environment block của nó. Nếu app gọi API lấy biến môi trường từ environment của **chính process**, nó thường nhận giá trị hiện tại của block đó — không tự thấy thay đổi Registry do một process khác vừa thực hiện.

Có ngoại lệ quan trọng nhưng phải gọi đúng tên:

- **Ứng dụng tự theo dõi/thăm dò Registry** hoặc đọc lại config riêng của nó: nó **có thể** cập nhật thiết lập nội bộ mà không restart.
- **Ứng dụng xử lý thông báo thay đổi** và chủ động làm mới phần cấu hình hoặc environment: kết quả phụ thuộc thiết kế ứng dụng.
- **Ứng dụng thay đổi environment của chính nó** qua API: các lần đọc environment tiếp theo trong process có thể thấy giá trị mới, nhưng phần cấu hình đã cache có thể không đổi.
- **Process mới được tạo từ launcher đã làm mới environment**: nó có thể nhận giá trị mới theo cách thông thường.
- **Process mới từ launcher chưa refresh**: vẫn có thể mang giá trị cũ.

Không gọi mọi trường hợp trên là “Windows tự đồng bộ các biến môi trường”. Đây là **hành vi cụ thể của ứng dụng, launcher hoặc hệ thống tạo process**.

### 5.1. Ứng dụng đọc biến một lần hay nhiều lần?

Giả sử một dịch vụ làm:

~~~text
Startup:
  appLogDir = getenv("MY_APP_LOG_DIR")
  open log file at appLogDir

Runtime:
  cứ 1 giây ghi thêm log vào file đã mở
~~~

Dù chính process sau đó được cập nhật biến <code>MY_APP_LOG_DIR</code>, file log **đã mở** cũng không tự đổi sang thư mục mới. Ứng dụng cần có logic rõ ràng để đóng/mở lại file hoặc reload cấu hình.

Vì vậy phải phân biệt:

- **Giá trị environment hiện tại của process.**
- **Cấu hình đã được ứng dụng đọc và cache.**
- **Tài nguyên đã mở** (file, socket, handle).
- **Giá trị cấu hình bền vững** trong User/Machine.

Đổi một trong bốn lớp không đồng nghĩa ba lớp còn lại tự thay đổi.

### 5.2. Thay đổi file trên đĩa là một câu chuyện khác

Bạn có thể sửa một file cấu hình trong khi ứng dụng vẫn chạy; điều đó chỉ thay đổi dữ liệu **trên đĩa**. Ứng dụng có thể đọc lại file mỗi lần cần, dùng file watcher, hoặc giữ nội dung cache cho đến khi restart.

Bài này bàn về environment, nhưng quy tắc suy luận giống nhau: muốn kết luận “thay đổi có hiệu lực ngay”, phải biết **ứng dụng lấy dữ liệu từ đâu và vào thời điểm nào**.

## 6. WM_SETTINGCHANGE: thông báo thay đổi không phải phép đồng bộ toàn hệ thống

Khi cấu hình môi trường User/Machine được thay đổi bằng những cơ chế Windows phù hợp, hệ thống hoặc công cụ cập nhật có thể phát thông báo **<code>WM_SETTINGCHANGE</code>** tới các cửa sổ để ứng dụng biết rằng một số thiết lập hệ thống đã thay đổi. Với thay đổi liên quan môi trường, thông báo thường dùng phần dữ liệu <code>lParam</code> mang chuỗi <code>Environment</code>.

~~~mermaid
flowchart LR
    A["Công cụ sửa cấu hình User/Machine"] --> B["Registry configuration thay đổi"]
    A --> C["Có thể thông báo WM_SETTINGCHANGE / Environment"]
    C --> D["Ứng dụng hoặc launcher có message loop"]
    D --> E{"Ứng dụng có xử lý?"}
    E -->|Có| F["Có thể đọc lại cấu hình / làm mới trạng thái"]
    E -->|Không| G["Giữ trạng thái đang dùng"]
    B -.->|"Không tự thay thế"| H["Environment block mọi process cũ"]
~~~

**Giới hạn then chốt:**

- <code>WM_SETTINGCHANGE</code> chỉ là **thông báo**; nó không tự chép giá trị mới vào environment block của tất cả các process.
- Không phải mọi process có **window/message loop**, đặc biệt process console, background worker và Windows service.
- Nhận được thông báo **không bắt buộc** ứng dụng cập nhật PATH/environment: phải có logic xử lý.
- Công cụ sửa biến có thể cập nhật Registry mà **không phát đúng thông báo**, hoặc thông báo có thể không tới mọi đối tượng mong muốn.
- Dù launcher đã refresh, những process con **đã tạo trước đó** vẫn không tự đổi.

Vì vậy câu “Windows gửi broadcast nên mọi ứng dụng lập tức nhận PATH mới” là **không chính xác**.

### 6.1. Explorer đôi khi giúp người dùng thấy cấu hình mới

Windows Explorer (<code>explorer.exe</code>) thường đóng vai trò launcher của nhiều ứng dụng GUI. Trong những môi trường và phiên bản Windows phù hợp, Explorer có thể phản ứng với thông báo thay đổi môi trường và làm mới một số giá trị, khiến ứng dụng được **khởi chạy mới từ Explorer** nhận cập nhật.

Nhưng:

- Explorer không phải parent duy nhất của mọi app.
- Một chương trình được mở từ terminal đang chạy thường thừa hưởng môi trường của **terminal/host process**, không nhất thiết của Explorer mới nhất.
- Một cửa sổ/tab mới có thể do một process terminal cũ tạo, không có đường nhận giá trị mới.
- Cơ chế refresh còn phụ thuộc phiên bản/launcher/thông báo và chính sách phiên đăng nhập.

**Cách kiểm chứng tốt nhất:** mở đúng kiểu cửa sổ/app bạn sẽ dùng, in giá trị từ **process mới**, so sánh với cấu hình User/Machine; đừng lấy một hành vi của Explorer làm lời hứa toàn hệ thống.

### 6.2. Có phải lúc nào cũng phải đăng xuất hoặc khởi động lại?

Không. Nhiều thay đổi environment có thể có hiệu lực cho process mới khi **launcher đã có environment đúng**, mà không cần reboot.

Tuy nhiên, nếu launcher hoặc service vẫn giữ environment cũ, đôi khi cần:

- Tạo shell/process mới từ một launcher đã refresh.
- Khởi động lại **ứng dụng launcher** đang giữ môi trường cũ, nếu an toàn và được phép.
- Khởi động lại một **service/job** theo quy trình của hệ thống, sau khi đã bảo đảm cleanup và downtime.
- Đăng xuất/đăng nhập hoặc restart máy **chỉ khi** chính sách, môi trường hoặc phần mềm cụ thể thực sự yêu cầu.

Đừng đề xuất restart toàn máy như bước đầu tiên khi chỉ có một PowerShell cũ chưa nhận PATH.

## 7. Explorer, Windows Terminal và IDE: “mở cửa sổ mới” chưa đủ

Để suy luận môi trường một process mới, hỏi: **ai thực sự tạo process này?**

~~~text
Explorer (môi trường có thể đã refresh)
  ├── IDE (khởi động trước thay đổi, giữ env cũ)
  │    └── Terminal tích hợp mới
  │          └── PowerShell mới (có thể vẫn nhận env cũ)
  └── Windows Terminal (mở trước thay đổi)
       ├── Tab PowerShell A (đã chạy trước)
       └── Tab PowerShell B (tạo sau, qua launcher có thể vẫn env cũ)
~~~

Sơ đồ mô tả **đường khởi chạy có thể xảy ra**; hệ điều hành và ứng dụng có thể dùng launcher trung gian hoặc environment tùy chỉnh nên không nên xem nó là cây PID cố định.

### 7.1. Windows Terminal có thể tái dùng process host

Khi mở tab trong Windows Terminal, một process quản lý terminal có thể đã tồn tại từ trước và chủ động tạo shell mới. Trong một số trường hợp, tab mới vẫn mang biến cũ nếu process quản lý chưa được làm mới hoặc lệnh gọi chỉ kế thừa từ môi trường cũ.

Giải pháp chẩn đoán:

1. Đọc PATH Process trong **tab hiện tại**.
2. Đọc PATH User/Machine để biết cấu hình đã lưu.
3. Tạo một shell **theo cách thực tế sẽ dùng**; đọc PATH ở đó.
4. Nếu vẫn cũ, xác định process launcher và xem có cần khởi chạy lại ứng dụng terminal/IDE bằng cách an toàn không.
5. Không mặc định chỉ bấm nút “New Tab” là đủ.

### 7.2. IDE, editor và extension cũng là launcher

Ví dụ terminal tích hợp trong IDE được tạo từ process IDE. Nếu IDE vẫn sống từ trước khi PATH được cập nhật, terminal mới **có thể** thừa hưởng environment mà IDE đang giữ.

Việc đóng terminal tab không đóng IDE. Khi cần refresh, xem cách IDE tạo environment cho terminal, extension có override PATH hay không, và chính sách restart IDE; lưu công việc trước khi khởi động lại.

### 7.3. Dịch vụ Windows là trường hợp riêng

Một Windows service thường được quản lý bởi **Service Control Manager** và chạy trong account/session riêng. Environment của nó có thể được tạo từ account, cấu hình service, hệ thống hoặc launcher, chứ không nhất thiết từ Explorer của người dùng đang đăng nhập.

Vì vậy:

- Đổi User PATH của **tài khoản cá nhân** không đồng nghĩa đã đổi environment của một service chạy dưới **LocalSystem**, NetworkService hoặc tài khoản khác.
- Đổi Machine PATH không tự ép process service đã chạy phải reload.
- Restart service là thao tác có tác động tới dữ liệu/người dùng: cần hiểu graceful shutdown, dependencies, maintenance window và quyền.
- Một số service tự có cơ chế reload cấu hình khác environment; hãy dùng cơ chế chính thức của ứng dụng.

**Không chạy <code>Restart-Service</code> lên dịch vụ production chỉ để thử biến môi trường.**

## 8. CMD: set thay đổi process hiện tại, setx lưu cấu hình cho tương lai

CMD có hai công cụ dễ bị nhầm: builtin <code>set</code> và chương trình <code>setx</code>.

### 8.1. set là thao tác tạm thời trong CMD hiện tại

~~~cmd
set "LESSON_WIN_ENV=alpha"
echo %LESSON_WIN_ENV%
~~~

Giá trị tồn tại trong **process CMD hiện tại**. Một child được CMD khởi chạy sau đó thường thừa hưởng giá trị này; nhưng cửa sổ CMD/PowerShell khác đã chạy từ trước **không tự nhận**.

Để xóa biến trong CMD:

~~~cmd
set "LESSON_WIN_ENV="
~~~

Cách đặt dấu quote quanh toàn biểu thức giúp tránh vô tình đưa khoảng trắng phía cuối vào giá trị. Lệnh này **không chỉnh Registry User/Machine**.

### 8.2. setlocal/endlocal giới hạn tác động trong batch file

~~~cmd
@echo off
setlocal
set "LESSON_WIN_ENV=inside"
echo Within scope: %LESSON_WIN_ENV%
endlocal
~~~

Trong batch file, <code>setlocal</code> giúp tạm thay environment cho đoạn xử lý; <code>endlocal</code> khôi phục environment theo quy tắc CMD. Child chạy **trong** phạm vi đó có thể kế thừa giá trị tạm nếu launcher không override.

Đây là pattern tốt để batch script không làm ô nhiễm environment của CMD caller sau khi kết thúc.

### 8.3. setx tạo thay đổi bền vững, không đổi shell đang chạy

~~~cmd
REM Minh hoa; KHONG chay neu khong muon sua User environment:
REM setx MY_TOOL_HOME "C:\Tools\MyApp"
~~~

<code>setx</code> trên Windows thường ghi giá trị environment bền vững vào cấu hình **User**, hoặc dùng chế độ sửa **Machine** với quyền phù hợp. Nó **không sửa environment block của chính cửa sổ CMD/PowerShell đang gọi**.

Một lỗi phổ biến:

~~~cmd
REM Gia su ban vua chay setx:
REM setx LESSON_WIN_ENV "new"
echo %LESSON_WIN_ENV%
~~~

Dòng <code>echo</code> sau đó có thể vẫn hiển thị giá trị cũ hoặc biến chưa tồn tại trong CMD hiện tại. Đó là hành vi phạm vi environment, không nhất thiết là <code>setx</code> thất bại.

### 8.4. Cẩn trọng đặc biệt với setx PATH

Không dùng mẫu như sau trong ví dụ thực hành:

~~~cmd
REM KHONG KHUYEN NGHI: co nguy co lam hong PATH ben vung
REM setx PATH "%PATH%;C:\MyTools"
~~~

Vì:

- <code>%PATH%</code> là giá trị đã mở rộng trong **CMD process hiện tại**, có thể là kết quả ghép từ User/Machine và thay đổi của app.
- Ghi nó sang **User PATH** có thể nhân bản hoặc đưa nhầm các mục Machine vào phạm vi User.
- <code>setx</code> có giới hạn/xử lý chuỗi đặc thù theo phiên bản; có nguy cơ **cắt ngắn** hoặc làm thay đổi cách tham chiếu biến.
- Lỗi PATH bền vững có thể làm nhiều công cụ mới không tìm được executable.

Khi cần sửa PATH, ưu tiên giao diện môi trường Windows hoặc công cụ quản trị có kiểm soát từng phạm vi và khả năng rollback. Bài học này **không yêu cầu sửa PATH thực**.

### 8.5. CMD có bẫy mở rộng biến trong khối lệnh

Trong batch file:

~~~cmd
@echo off
set "LESSON_WIN_ENV=before"
(
    set "LESSON_WIN_ENV=after"
    echo %LESSON_WIN_ENV%
)
echo %LESSON_WIN_ENV%
~~~

CMD có thể mở rộng <code>%VAR%</code> cho **cả khối ngoặc** khi parse trước khi thực thi từng lệnh; vì vậy dòng <code>echo</code> bên trong không nhất thiết hiện <code>after</code>. Đây là **vấn đề thời điểm mở rộng cú pháp CMD**, không phải dấu hiệu Registry hay child process chậm đồng bộ.

Trong batch script chủ động dùng delayed expansion, có thể cần <code>setlocal EnableDelayedExpansion</code> và cú pháp <code>!VAR!</code>, nhưng phải xem tác động tới dữ liệu chứa dấu <code>!</code>. Đừng áp dụng cách sửa chung mà chưa hiểu input thực tế.

## 9. PowerShell: cú pháp và phạm vi Process/User/Machine

### 9.1. $env:VAR cập nhật process đang chạy

~~~powershell
$env:LESSON_WIN_ENV = 'before'
Write-Output "PowerShell sees $env:LESSON_WIN_ENV"

$env:LESSON_WIN_ENV = 'after'
Write-Output "PowerShell now sees $env:LESSON_WIN_ENV"
~~~

Trong môi trường Windows thông thường, cập nhật <code>$env:</code> sửa process environment của PowerShell, không tự sửa Registry User/Machine.

Để xem biến có tồn tại:

~~~powershell
Test-Path Env:LESSON_WIN_ENV
Get-Item Env:LESSON_WIN_ENV -ErrorAction SilentlyContinue
~~~

### 9.2. SetEnvironmentVariable có target rõ ràng

~~~powershell
# Chi thao tac process hien tai:
[Environment]::SetEnvironmentVariable(
    'LESSON_WIN_ENV', 'value', 'Process'
)

# Chi minh hoa, khong tu chay sua User/Machine:
# [Environment]::SetEnvironmentVariable('LESSON_WIN_ENV','value','User')
# [Environment]::SetEnvironmentVariable('LESSON_WIN_ENV','value','Machine')
~~~

Có sự khác biệt giữa **đổi target Process** và **ghi target User/Machine**. Khi cần thao tác bền vững, người thực hiện phải có quyền, kế hoạch rollback và xác nhận đúng account/scope.

### 9.3. So sánh giá trị theo từng target mà không chỉnh sửa

~~~powershell
$name = 'Path'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
~~~

Đây là phép **đọc**. Các trường có thể khác nhau hoàn toàn và có thể rất dài. Không copy kết quả rồi ghi ngược vào Registry một cách tự động. Nếu đang chia sẻ log, xem có thành phần đường dẫn nội bộ cần giữ riêng hay không.

### 9.4. Quá trình tạo process phụ thuộc môi trường của launcher

PowerShell có thể gọi lệnh native hoặc <code>Start-Process</code>. Nhiều trường hợp child kế thừa environment từ PowerShell hiện tại, nhưng một số API/tùy chọn launcher cho phép cung cấp hoặc điều chỉnh environment riêng.

Với automation, phải biết **đường khởi chạy thực tế** và những tùy chọn như environment overrides. Không giả định tất cả process mới trên máy đọc Registry User/Machine ngay tại thời điểm mở.

## 10. Phòng thực hành: Process và child mới nhìn giá trị nào?

Các thí nghiệm sau dành cho **PowerShell trên Windows**, sử dụng biến riêng và **không sửa PATH thật, User hoặc Machine environment**. Nếu tên biến thử nghiệm đã tồn tại trong phiên hiện tại, hãy sao lưu và khôi phục nó thay vì xóa.

### 10.1. Parent đổi giá trị trước khi tạo child khác

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'before'

Write-Output "Parent = $env:LESSON_WIN_ENV_DEMO"
cmd.exe /d /c 'echo Child-1 = %LESSON_WIN_ENV_DEMO%'

$env:LESSON_WIN_ENV_DEMO = 'after'

Write-Output "Parent = $env:LESSON_WIN_ENV_DEMO"
cmd.exe /d /c 'echo Child-2 = %LESSON_WIN_ENV_DEMO%'

Remove-Item Env:LESSON_WIN_ENV_DEMO
~~~

Kết quả thông thường:

~~~text
Parent = before
Child-1 = before
Parent = after
Child-2 = after
~~~

Giải thích: Child-1 được tạo khi parent có <code>before</code>; Child-2 được tạo sau khi parent đã đổi thành <code>after</code>. Điều này **không chứng minh child cũ tự cập nhật**; Child-1 đã chạy và hoàn tất trước khi parent đổi biến.

Ví dụ thay đổi chỉ process PowerShell và các child của nó. Không có bước ghi Registry. Lệnh xóa cuối chỉ hợp lý nếu biến này **không tồn tại từ trước**.

### 10.2. Child đang sống không tự nhận thay đổi từ cha

Xét chuỗi thời gian:

~~~text
T0 Parent environment: LESSON_WIN_ENV_DEMO=before
T1 Parent tạo một worker child, worker vẫn đang chạy
T2 Worker đọc biến: before
T3 Parent đổi biến ở CHÍNH parent thành after
T4 Worker đọc lại biến từ environment CHÍNH WORKER: vẫn thường là before
T5 Parent tạo worker mới: worker mới có thể nhận after
~~~

Mỗi process có một environment block riêng. Đổi block của parent ở T3 không tự viết sang block của worker cũ ở T4.

Nếu thử bằng hai cửa sổ CMD/PowerShell đã mở, thay đổi một biến Process trong cửa sổ A rồi quan sát B: B không tự cập nhật. Không cần cài tool hay sửa registry để kiểm chứng.

### 10.3. Process, User, Machine có thể khác ngay trong một cửa sổ

~~~powershell
$name = 'LESSON_WIN_ENV_DEMO'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
~~~

Nếu bạn mới tạo biến Process-only, User và Machine có thể vẫn không có giá trị. Đây là kết quả đúng, không phải bug đồng bộ.

## 11. Thử nghiệm trong CMD: hai cửa sổ và một child

Mở hai cửa sổ CMD ở chế độ thường, không cần quyền admin.

**Cửa sổ A:**

~~~cmd
set "LESSON_WIN_ENV_DEMO=from-A"
echo A: %LESSON_WIN_ENV_DEMO%
~~~

**Cửa sổ B mở từ trước:**

~~~cmd
echo B: %LESSON_WIN_ENV_DEMO%
~~~

B không tự nhận <code>from-A</code>, vì hai process CMD có environment riêng.

Một điểm dễ nhầm: khi dùng CMD A gọi

~~~cmd
cmd.exe /d /c "echo Child: %LESSON_WIN_ENV_DEMO%"
~~~

chuỗi <code>%LESSON_WIN_ENV_DEMO%</code> có thể đã được **CMD A mở rộng khi phân tích dòng lệnh**, trước khi child chạy. Vì vậy đây không phải bài test lý tưởng để chứng minh child đọc biến của chính nó.

Từ CMD A, có thể gọi child PowerShell đọc environment bằng API:

~~~cmd
powershell.exe -NoProfile -Command "[Environment]::GetEnvironmentVariable('LESSON_WIN_ENV_DEMO','Process')"
~~~

PowerShell child lúc đó được tạo từ CMD A, thường nhận giá trị từ A theo cơ chế kế thừa. Nếu chạy câu này từ B, nó phản ánh environment mà B truyền xuống.

### 11.1. Vì sao không dùng setx để thử?

<code>setx</code> tạo thay đổi **bền vững**, có thể ảnh hưởng những process được khởi chạy sau này. Bài tập inheritance chỉ cần <code>set</code>/<code>$env:</code>, an toàn và dễ khôi phục hơn.

## 12. PATH: lệnh được tìm sau thay đổi như thế nào?

PATH được một số shell và launcher dùng khi tìm executable theo tên. Nhưng cách tìm còn phụ thuộc shell/API, current directory, file extensions, alias/function, lệnh built-in và cách ứng dụng tự cache đường dẫn.

### 12.1. Xem thành phần PATH từ PowerShell

~~~powershell
$env:Path

$env:Path -split ';' |
    Where-Object { $_ -ne '' }
~~~

Trong Windows, PATH thường dùng dấu <code>;</code> phân tách thư mục. Output có thể lộ đường dẫn nội bộ của máy/công ty; hạn chế chia sẻ toàn bộ khi không cần.

Kiểm tra một thành phần cụ thể:

~~~powershell
$toolDir = 'C:\Tools\Example'
($env:Path -split ';') -contains $toolDir
~~~

Cách này chỉ so chuỗi; nó không chuẩn hóa trailing slash, junction, biến chưa mở rộng hay các cách biểu diễn path tương đương.

### 12.2. Thay đổi PATH Process tạm thời và khôi phục

~~~powershell
$oldPath = $env:Path

try {
    $candidate = 'C:\Tools\Example'
    $env:Path = "$candidate;$oldPath"

    Write-Output 'PATH changed only for this PowerShell process'
    # Chi goi executable khi da cai va xac minh nguon.
    # Get-Command example-tool -ErrorAction SilentlyContinue
}
finally {
    $env:Path = $oldPath
}
~~~

Khi điều khiển đi qua <code>finally</code>, PATH process được khôi phục. Đây không phải thao tác Registry User/Machine; nếu PowerShell bị cưỡng chế kết thúc thì <code>finally</code> có thể không chạy, nhưng thay đổi Process cũng không tồn tại bền vững sau khi process chết.

**Bảo mật:** một thư mục mới ở đầu PATH có thể chiếm ưu tiên của executable cùng tên. Chỉ chạy chương trình trong thư mục bạn tin cậy.

### 12.3. Get-Command và where.exe không luôn cho kết quả giống nhau

~~~powershell
Get-Command git -ErrorAction SilentlyContinue
where.exe git
~~~

- <code>Get-Command</code> có thể tìm alias, function, cmdlet, script và executable theo quy tắc PowerShell.
- <code>where.exe</code> tìm file theo những quy tắc Windows của chương trình đó; nó không phản ánh toàn bộ command resolution trong PowerShell.
- Trong PowerShell, từ <code>where</code> thường là alias <code>Where-Object</code>; dùng <code>where.exe</code> nếu chủ ý gọi tiện ích Windows.

Nếu kết quả khác nhau, xem cách command được phân giải thực tế thay vì kết luận PATH đã hỏng.

### 12.4. Ứng dụng có thể cache đường dẫn tool

Ứng dụng đã chạy có thể lưu path của compiler, Java, Python hoặc một tool khác ngay lúc startup. Kể cả khi process app được cập nhật PATH, nó cũng không chắc tìm lại executable nếu logic ứng dụng dùng cache.

Khi debug, kiểm tra **tool setting riêng của ứng dụng**, command discovery và đường dẫn tuyệt đối mà app đang dùng.

## 13. Nên xử lý thế nào trong từng tình huống?

| Tình huống | Hướng xử lý phù hợp | Cần xác minh |
| --- | --- | --- |
| PowerShell hiện tại thiếu một biến cho bước build | Đặt <code>$env:VAR</code> ngay trong process | Child tạo sau có nhận đúng không? |
| CMD hiện tại cần PATH mới | Dùng <code>set</code> có kiểm soát hoặc tạo CMD mới từ launcher đã refresh | PATH process và command lookup |
| Đã sửa User PATH nhưng shell cũ vẫn sai | Tạo shell mới từ launcher có môi trường mới | Đừng chỉ tin một nút New Tab |
| Windows Terminal tab mới vẫn thấy cũ | Kiểm tra launcher/host có tái dùng environment cũ không | Tab mới thực sự do process nào tạo |
| IDE terminal mới vẫn thấy cũ | Kiểm tra IDE còn chạy từ trước/override PATH | Environment của IDE và shell con |
| Windows service cần biến mới | Cấu hình đúng account; restart/reload theo quy trình nếu cần | Downtime, dependencies, service logs |
| CI có PATH khác desktop | Đặt biến ở đúng runner/job step | Account, launcher, shell và image |
| App có file cấu hình riêng | Dùng tính năng reload được tài liệu hỗ trợ | App có đọc lại file hay không |
| Cửa sổ mới vẫn thấy cũ | Xác định process cha và environment của nó | Chưa chắc do Registry sai |
| Muốn mọi app đang chạy đổi ngay | Không có bảo đảm đồng bộ toàn cục từ User/Machine | Reload từng app hoặc tạo lại process có chủ đích |

Trình tự xử lý:

1. Đọc giá trị **trong process đang lỗi**.
2. Nếu cần, so sánh với cấu hình User/Machine.
3. Xác định **ai khởi chạy** process đó và nó có override environment không.
4. Xem ứng dụng có cache cấu hình/tool path không.
5. Chọn bước ít ảnh hưởng: đổi Process, tạo child mới, restart launcher hoặc reload/restart service.
6. Xác minh từ **process thật sự sẽ chạy workflow**.
7. Khi sửa lâu dài, có kế hoạch rollback và kiểm tra tác động.

Không vội reboot hoặc ghi đè Registry nhiều lần trước khi phân biệt được hai nguồn environment.

## 14. Không chỉ PATH: biến còn tác động tài nguyên đã khởi tạo

| Biến/nhóm biến | Thường được dùng cho | Tác động tới ứng dụng đang chạy |
| --- | --- | --- |
| <code>PATH</code> / <code>Path</code> | Tìm executable | Chỉ khi cơ chế tìm lệnh dùng giá trị process mới |
| <code>TEMP</code>/<code>TMP</code> | Thư mục file tạm | Không tự dời file tạm đã mở |
| <code>HTTP_PROXY</code>/<code>HTTPS_PROXY</code> | Một số HTTP client | Tùy thư viện đọc lại hay đã cache |
| <code>JAVA_HOME</code> | Toolchain/launcher Java | Không tự đổi JVM đang chạy |
| <code>PYTHONPATH</code> | Module import path lúc khởi tạo/phân giải | Không tự thay <code>sys.path</code> hay module đã import |
| <code>NODE_ENV</code> | Chọn chế độ ứng dụng nếu app hỗ trợ | Tùy app có đọc lại hay không |
| <code>LANG</code> / locale | Một số runtime/tool hỗ trợ locale | Tùy platform và thời điểm đọc |
| Biến do app định nghĩa | Port, endpoint, log directory, feature flag | Cần xem hợp đồng reload của app |

Ví dụ server lấy <code>APP_PORT</code> khi khởi động rồi mở socket cổng 8000. Đổi User environment thành 9000 **không tự làm socket đang mở chuyển cổng**. App phải reload/rebind theo cơ chế riêng hoặc restart.

Đổi <code>TEMP</code> không tự di chuyển file đã tạo; đổi proxy không nhất thiết thay kết nối đang mở. Ngay cả trong process đa luồng, cập nhật environment chưa chắc khiến phần mềm đã cache cấu hình hành xử khác lập tức.

**Environment là nguồn dữ liệu cấu hình, không phải cơ chế tái cấu hình tài nguyên đang hoạt động.**
## 15. Thay đổi PATH bền vững: kiểm tra và rollback có trách nhiệm

Khi một công cụ cài đặt bổ sung thư mục vào PATH User/Machine, mục tiêu là giúp **những process mới** tìm executable theo tên. Đừng trộn thao tác này với việc sửa PATH của cửa sổ PowerShell đang mở.

### 15.1. Đọc từng lớp trước khi quyết định chỉnh

Trong PowerShell trên Windows, **chỉ đọc**:

~~~powershell
$processPath = [Environment]::GetEnvironmentVariable('Path', 'Process')
$userPath    = [Environment]::GetEnvironmentVariable('Path', 'User')
$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')

Write-Output "Process PATH length: $($processPath.Length)"
Write-Output "User PATH length: $($userPath.Length)"
Write-Output "Machine PATH length: $($machinePath.Length)"
~~~

Câu lệnh kiểm tra độ dài thay vì tự in toàn bộ PATH. Khi một target trả <code>$null</code>, PowerShell thường truy xuất thuộc tính <code>.Length</code> của null thành giá trị rỗng/null trong một số chế độ; trong script production nên xử lý null tường minh thay vì dựa vào ngữ nghĩa ngầm đó.

### 15.2. Một đường dẫn mới không nên làm mất những mục cũ

Trước khi sửa User/Machine PATH trong công việc thật:

- Chụp lại **đúng giá trị gốc ở đúng target** và lưu tại nơi có quyền truy cập phù hợp.
- Tách thành phần theo dấu <code>;</code> theo quy ước Windows; kiểm tra rỗng, trùng và cách viết đường dẫn.
- Xác định thư mục được thêm là **đường dẫn tin cậy**, không bị người khác cài executable không mong muốn.
- Giữ thứ tự các mục hệ thống hiện có, tránh nhân bản PATH Machine vào PATH User.
- Kiểm tra công cụ sau thay đổi bằng **process được tạo từ launcher dự kiến**.
- Có kế hoạch rollback đúng scope và thông báo service/runner nào cần refresh.

Trong Windows, một số cấu hình environment Registry có kiểu giá trị chứa các tham chiếu như <code>%SystemRoot%</code>. Việc thay giá trị qua công cụ không hiểu kiểu dữ liệu/expansion có thể làm biến mất tham chiếu động hoặc thay semantics. Hãy ưu tiên giao diện và API quản trị phù hợp thay vì thao tác trực tiếp chuỗi Registry phức tạp.

### 15.3. Trước khi restart một process, kiểm tra trạng thái công việc

Thay PATH không buộc quá trình build đang chạy phải dừng. Nếu một build/IDE/service cần được tái khởi chạy để nhận PATH mới, hãy lưu state, đảm bảo file artifact không bị ghi dở và xem có worker/child còn hoạt động hay không.

**Mục tiêu là tạo lại đúng process cần môi trường mới**, không phải dừng mọi process liên quan tên công cụ hoặc restart toàn máy không cần thiết.

### 15.4. Registry update và broadcast cũng có thể bất đồng bộ

Một công cụ cập nhật environment có thể ghi cấu hình thành công nhưng thông báo chưa được xử lý hoặc không đến launcher đang dùng. Đừng dùng “đã bấm OK trong GUI” làm phép chứng minh rằng app cũ đã có PATH mới.

Kiểm tra cả **cấu hình bền vững đã thay đổi** và **giá trị environment thực tế** của process mới được tạo.

## 16. Windows services, Scheduled Tasks và CI runner

Trong tự động hóa, môi trường của một process không chỉ phụ thuộc tài khoản; còn phụ thuộc **cách khởi chạy**.

### 16.1. Service chạy dưới account nào?

Một service Windows có thể chạy dưới các identity như LocalSystem, LocalService, NetworkService hoặc một tài khoản cụ thể. User environment của tài khoản đang dùng Desktop **không mặc định trở thành User environment của service**.

Hướng chẩn đoán đúng:

1. Xác định account/service identity và quyền.
2. Xác định service executable/launcher có truyền environment riêng không.
3. So sánh PATH **trong process service/worker**, không chỉ PATH của PowerShell administrator.
4. Kiểm tra application có đọc biến lúc startup hay tự hỗ trợ reload.
5. Nếu cần restart, lập kế hoạch downtime, dependencies và rollback.

**Không dùng việc đăng nhập bằng tài khoản cá nhân và sửa User PATH để suy ra service dưới LocalSystem sẽ nhận đúng thay đổi đó.**

### 16.2. Scheduled Task có launcher/session riêng

Task Scheduler có thể chạy job khi user không đăng nhập, với quyền và session khác phiên terminal. Một Scheduled Task không nhất thiết có cùng environment như PowerShell vừa mở trong Windows Terminal.

Nếu job cần một tool cụ thể, nên:

- Chỉ định executable/toolchain bằng đường dẫn tin cậy hoặc cấu hình PATH rõ tại job.
- Chọn account chạy và working directory thích hợp.
- Ghi log chẩn đoán giới hạn về shell, PATH version hoặc đường dẫn được chọn.
- Kiểm tra exit code và quyền đọc/ghi thật.
- Không phụ thuộc environment thay đổi trong một cửa sổ GUI đã mở.

### 16.3. CI runner sống lâu có thể giữ environment cũ

Một CI runner/service hoặc agent có thể là một process tồn tại lâu. Sau khi bạn sửa PATH Machine, **runner đang chạy** vẫn có thể giữ environment cũ và truyền nó xuống những job con mới.

Trong trường hợp đó, tạo job mới chưa đủ; bạn phải xem **runner launcher** có refresh environment hoặc được restart theo quy trình an toàn không. Một số runner còn tạo environment tùy biến cho từng job, nên quy tắc phụ thuộc tài liệu runner.

### 16.4. Không sửa PATH toàn máy chỉ để sửa một job

Nếu một build chỉ cần một tool, cấu hình trong **job step** hoặc launcher riêng có thể an toàn hơn sửa Machine PATH:

~~~powershell
$old = $env:Path

try {
    $env:Path = "C:\TrustedTools;$old"
    # Chay lenh thuc te chi sau khi da xac minh C:\TrustedTools.
    # & 'C:\TrustedTools\build-tool.exe' --version
}
finally {
    $env:Path = $old
}
~~~

Đây là ví dụ cấu trúc. Trước khi đưa vào CI, cần đảm bảo thư mục thực sự tồn tại, quyền ghi chỉ thuộc người được phép và toolchain có version được kiểm soát.

## 17. PowerShell, CMD, Git Bash, WSL: không cùng một thế giới environment

### 17.1. PowerShell và CMD đều là process trên Windows

Dù một lệnh chạy trong PowerShell hay CMD, trên Windows native process thường có environment block riêng. Khác biệt chính nằm ở **cú pháp và cách shell phân giải lệnh**:

| Mục tiêu | PowerShell trên Windows | CMD trên Windows |
| --- | --- | --- |
| Xem một biến | <code>$env:MY_VAR</code> | <code>%MY_VAR%</code> |
| Đổi tạm trong process | <code>$env:MY_VAR = 'value'</code> | <code>set "MY_VAR=value"</code> |
| Xóa biến Process | <code>Remove-Item Env:MY_VAR</code> | <code>set "MY_VAR="</code> |
| Cập nhật User/Machine | API .NET/Windows settings được cấp quyền | Windows settings/<code>setx</code> theo policy |
| Đọc status native | <code>$LASTEXITCODE</code> trong ngữ cảnh phù hợp | <code>%ERRORLEVEL%</code> |
| Kế thừa từ parent | Thường có | Thường có |
| Tự nhận User/Machine mới vào process cũ | **Không được bảo đảm** | **Không được bảo đảm** |

Trong PowerShell, <code>$LASTEXITCODE</code> không phải status của mọi cmdlet; còn CMD có các quy tắc parse/expansion riêng. Việc so biến môi trường cũng cần biết **process nào** đọc biến trước khi so status.

### 17.2. Git Bash/MSYS có lớp chuyển đổi đường dẫn

Git Bash hoạt động trên Windows với runtime/translation riêng. Khi gọi native executables Windows, PATH và đường dẫn kiểu POSIX có thể được xử lý/biến đổi; Bash sử dụng cú pháp:

~~~bash
printf '%s\n' "$PATH"
export MY_VAR='value'
~~~

Không lấy output <code>$PATH</code> trong Git Bash rồi so chữ-một-chữ với <code>$env:Path</code> trong PowerShell và kết luận hai process không kế thừa environment. Cần xét cách MSYS/Git Bash biểu diễn và chuyển đổi PATH giữa hai thế giới.

### 17.3. WSL là Linux process environment

Bash/PowerShell chạy **bên trong WSL Linux** theo quy tắc process và environment của Linux. Lớp tương tác Windows–WSL có cơ chế đưa một số environment qua ranh giới, nhưng không phải mọi chỉnh sửa User/Machine Windows tự làm mới shell WSL đã chạy.

Ngoài ra PATH Windows dùng dấu <code>;</code> còn Unix PATH dùng dấu <code>:</code>; cú pháp <code>C:\Tools</code> cũng khác cú pháp đường dẫn Linux. Khi có lỗi, xác định **process đang chạy trên Windows hay Linux** trước khi chỉnh PATH.

### 17.4. Windows Terminal không phải một shell

Windows Terminal là ứng dụng terminal/launcher; một tab có thể chạy PowerShell, CMD, WSL hoặc chương trình khác. Mỗi chương trình có environment và quy tắc startup riêng.

Vì vậy “cùng một cửa sổ Windows Terminal” không đủ để khẳng định tab PowerShell và tab WSL có cùng PATH. Hãy xác định process/OS và cách launcher chuyển environment cho từng tab.

## 18. Bảo mật: environment không phải kho bí mật và PATH là đường thực thi

### 18.1. Environment variables có thể bị ghi ra log

API, tool debug, crash report, CI runner hoặc một số chương trình chẩn đoán có thể in environment. Nếu biến chứa secret (token, password, connection string), việc dump toàn bộ <code>Get-ChildItem Env:</code> hoặc <code>set</code> có thể làm lộ thông tin.

Vì thế:

- Không đăng toàn bộ environment lên ticket/CI logs.
- Không đưa secret vào ví dụ bài tập hoặc script chia sẻ.
- Sử dụng kho secrets và cơ chế cấp quyền được tổ chức hỗ trợ.
- Không giả định biến User/Machine bền vững là nơi an toàn cho mật khẩu chỉ vì nó không hiện trên màn hình bình thường.

### 18.2. PATH hijacking và thứ tự thư mục

Nếu thư mục đầu PATH có quyền ghi không phù hợp, executable trùng tên có thể được chọn thay vì tool dự kiến. Nguy cơ đặc biệt lớn trong job có quyền cao hoặc runner dùng chung.

Ví dụ:

~~~text
PATH=C:\UntrustedWritable;C:\Windows\System32;...
~~~

Đây là **mẫu minh họa rủi ro**, không phải cấu hình được khuyến nghị. Không dùng <code>PATH</code> có đầu là thư mục chưa kiểm soát rồi gọi công cụ đặc quyền bằng tên trần.

Khi cần chắc chắn executable, nên dùng đường dẫn tuyệt đối tới binary tin cậy và kiểm tra nguồn cài đặt, signature/hash nếu workflow yêu cầu.

### 18.3. Không tùy tiện chỉnh environment của process khác

Thông thường, không có API người dùng đơn giản nào để một PowerShell cửa sổ A sửa environment block của process B đang chạy theo cách **được bảo đảm an toàn và ứng dụng tự sử dụng đúng**. Những cách can thiệp bộ nhớ process hoặc inject code có rủi ro cao, có thể vi phạm policy.

Giải pháp đúng là **hỗ trợ reload trong app**, giao tiếp với app qua API được công bố, hoặc restart process có kiểm soát từ launcher có environment mới.

### 18.4. Quyền sửa Machine cần kiểm soát

Thay đổi Machine environment có thể tác động nhiều tài khoản, service và job được tạo sau đó. Chỉ thực hiện khi được phép và có cơ chế kiểm tra/rollback; không nâng quyền chỉ để làm cho một lệnh “command not found” trong shell cá nhân biến mất.

## 19. Đừng nhầm thay đổi môi trường với thay đổi Registry/config riêng

Một ứng dụng có thể có:

- Environment variable dùng khi startup.
- Cấu hình User/Machine của Windows.
- File config của ứng dụng.
- Registry keys riêng của ứng dụng.
- Runtime setting do người dùng chỉnh trong giao diện.
- Tham số command line được truyền lúc khởi chạy.

Mỗi nguồn có **quy tắc đọc và thời điểm áp dụng khác nhau**. Nếu app có nút **Reload configuration**, nút ấy có thể chỉ đọc lại file cấu hình của app, chứ không phải yêu cầu Windows làm mới environment block.

Khi cần giải thích vì sao thay đổi có hay không có hiệu lực, hỏi:

1. **Giá trị thực sự được ứng dụng lấy từ đâu?**
2. **Nó đọc lúc nào?** Startup, mỗi lần thao tác, theo timer, khi nhận signal/event hay khi người dùng nhấn Reload?
3. **Nó có cache hoặc giữ handle đã tạo không?**
4. **Có thể reload an toàn không hay cần restart?**
5. **Ứng dụng có đang chạy dưới account/launcher khác không?**

Đó là cách suy luận đúng với môi trường Windows, thay vì chỉ hỏi “tôi đã sửa Environment Variables, sao chương trình chưa đổi?”.
## 20. Bảng chẩn đoán: thay đổi rồi nhưng ứng dụng chưa nhận

| Triệu chứng | Giả thuyết thường gặp | Kiểm tra đúng lớp |
| --- | --- | --- |
| PowerShell cũ không thấy PATH mới | Environment Process còn giá trị cũ | Đọc <code>$env:Path</code> và so User/Machine |
| CMD cũ không thấy biến vừa tạo bằng setx | <code>setx</code> ghi cấu hình bền vững, không sửa process gọi | Dùng <code>set</code> nếu chỉ cần phiên hiện tại |
| New Tab vẫn dùng PATH cũ | Terminal/IDE launcher còn chạy với environment cũ | Xem process nào tạo shell mới |
| Shell mở từ Explorer thấy giá trị mới nhưng từ IDE không thấy | Hai launcher có environment khác nhau | Đối chiếu PATH process của cả hai |
| Service vẫn dùng endpoint cũ | Service đã đọc và cache biến khi startup | Xem application reload contract, service account |
| Restart shell rồi vẫn không thấy cấu hình User | Launcher chưa làm mới hoặc process được tạo bởi service khác | So Process/User/Machine và process tree |
| Đổi PATH nhưng app vẫn dùng compiler cũ | App cache đường dẫn tool hoặc cấu hình toolchain riêng | Xem executable path/phiên bản app thực dùng |
| CI runner không nhận PATH Machine mới | Agent đang sống, tạo job từ environment cũ | Xem runner lifecycle và environment job step |
| <code>where.exe</code> thấy file nhưng <code>Get-Command</code> khác | Các shell có quy tắc command lookup khác nhau | Kiểm tra alias/function/cmdlet và path |
| User PATH xuất hiện nhiều mục hệ thống lặp | Đã ghi giá trị PATH Process vào User PATH | Kiểm tra scope, sao lưu, rollback theo policy |
| <code>setx</code> làm PATH quá dài hoặc mất tham chiếu | Giới hạn/biến đổi khi lưu chuỗi | Khôi phục bằng giá trị gốc; tránh setx PATH |
| Task Scheduler chạy khác khi gõ tay | Account, working directory, launcher khác | Kiểm tra task principal, command và environment |
| App đang chạy nhận config file mới nhưng không nhận PATH | File reload do app xử lý; env block không được cập nhật | Phân biệt nguồn dữ liệu và thời điểm đọc |
| Windows app và WSL Bash in PATH khác | OS/translation/path separator khác | Xác định process là Windows hay Linux |
| Thấy thay đổi ở Machine nhưng Process vẫn cũ | Config bền vững chưa trở thành block mới | Khởi chạy bằng launcher đúng hoặc thiết kế reload |
| Chương trình vẫn giữ file log/cổng cũ | Tài nguyên đã được mở trước thay đổi | Cần reload/reopen/restart app theo API chính thức |

### 20.1. Quy trình điều tra mười bước

1. **Ghi lại biểu hiện đúng**: lỗi command not found, sai executable, cổng cũ, hay giá trị env cũ?
2. **Xác định process bị lỗi**: PID, tên app, tài khoản, Windows shell hay WSL?
3. **Đọc môi trường process đó**, khi app có cách kiểm tra an toàn, thay vì mặc định dùng environment của PowerShell admin.
4. **Đọc cấu hình User/Machine** bằng API, không sửa khi chưa rõ nguyên nhân.
5. **Xác định launcher và thời điểm tạo process**: Explorer, Windows Terminal, IDE, service, scheduler hay CI runner?
6. **Kiểm tra app cache cấu hình không**: environment được đọc lúc startup hay mỗi lần cần?
7. **Kiểm tra command lookup**: PATH Process, đường dẫn executable thật, alias/function và tool version.
8. **Chọn biện pháp ít ảnh hưởng nhất**: update Process cho một job, tạo shell mới, restart launcher, reload app hay restart service.
9. **Xác minh bằng một process phù hợp được tạo lại**, và kiểm tra cả output, status, nguồn executable.
10. **Ghi nhận rollback**: nếu có thay đổi bền vững, backup đúng target và cách trả lại cấu hình gốc.

### 20.2. Không có công cụ mặc định cho phép đọc environment của mọi process

<code>Get-Process</code> thường cung cấp danh tính/trạng thái process, **không tự cung cấp toàn bộ environment block của một process khác** như một đối tượng có thể đọc tùy ý. Những công cụ chẩn đoán chuyên dụng có thể có quyền truy cập riêng, nhưng không được suy rằng mọi người dùng có thể xem hoặc sửa environment của mọi process.

Đối với app của chính mình, cách rõ nhất là cho app **in một vài biến không nhạy cảm** ở chế độ diagnostic hoặc xem cấu hình được app công bố; không dump secrets.

## 21. Bài tập có đáp án định hướng

### Bài 1. Đổi User PATH có làm PowerShell đang chạy đổi ngay?

**Câu hỏi:** PowerShell A mở lúc 9 giờ. Đến 10 giờ, người dùng sửa PATH User trong GUI. Lúc 10 giờ 1 phút, A đọc <code>$env:Path</code>. Có chắc A thấy giá trị mới không?

**Đáp án:** không. A có process environment riêng; cập nhật User/Machine config không tự ghi đè block của mọi process. A có thể tiếp tục giữ PATH cũ tới khi tự cập nhật hoặc kết thúc.

### Bài 2. Vì sao một cửa sổ mới vẫn thấy PATH cũ?

**Câu hỏi:** người dùng mở tab mới trong terminal đã chạy từ sáng; PATH vẫn cũ.

**Đáp án:** tab mới có thể là child của terminal host/launcher còn environment cũ. Tên “new tab” không chứng minh process parent đã refresh. Cần kiểm tra launcher thật.

### Bài 3. Parent đổi biến sau khi child được tạo

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'old'
# Tao worker child dang chay
$env:LESSON_WIN_ENV_DEMO = 'new'
~~~

**Câu hỏi:** child đang sống có tự thấy <code>new</code> không?

**Đáp án:** thường không. Child được tạo ở thời điểm có <code>old</code> sẽ có bản sao environment riêng. Chỉ khi child được thiết kế tự cập nhật environment/config hoặc nhận thông báo qua IPC mới có cơ hội dùng dữ liệu mới.

### Bài 4. Process scope và User scope

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'alpha'
[Environment]::GetEnvironmentVariable('LESSON_WIN_ENV_DEMO','User')
~~~

**Câu hỏi:** câu thứ hai bắt buộc trả <code>alpha</code> không?

**Đáp án:** không. Thao tác <code>$env:</code> đổi Process, còn target User đọc cấu hình bền vững. Hai scope độc lập.

### Bài 5. CMD set và setx

**Câu hỏi:** <code>set "X=1"</code> có tự lưu vào User environment cho lần đăng nhập sau không? <code>setx X 1</code> có tự sửa <code>%X%</code> của CMD hiện tại không?

**Đáp án:** cả hai đều không theo cách câu hỏi gợi ý. <code>set</code> đổi Process CMD hiện tại; <code>setx</code> thường cập nhật cấu hình bền vững nhưng không thay environment block CMD đang gọi.

### Bài 6. Lệnh CMD expansion bị nhầm với inheritance

~~~cmd
set "X=before"
cmd.exe /c "echo %X%"
~~~

**Câu hỏi:** đây có phải bằng chứng chắc chắn child đã đọc environment của nó không?

**Đáp án:** không. CMD parent có thể mở rộng <code>%X%</code> ngay khi parse dòng trước khi child được tạo. Muốn chứng minh child tự đọc, dùng API trong child hoặc cấu trúc gọi không mở rộng ở parent.

### Bài 7. Vì sao không dùng setx PATH "%PATH%;..."?

**Đáp án:** <code>%PATH%</code> có thể là giá trị Process đã ghép và bị thêm/sửa bởi launcher. Ghi chuỗi đó sang target User có thể gây trùng mục Machine, biến đổi tham chiếu và rủi ro cắt ngắn, khiến PATH bền vững bị sai.

### Bài 8. WM_SETTINGCHANGE đảm bảo điều gì?

**Câu hỏi:** app nhận thông báo <code>WM_SETTINGCHANGE</code> với <code>Environment</code>, có tự cập nhật environment block không?

**Đáp án:** không có bảo đảm. Đó là thông báo; app/launcher phải có logic đọc lại và thay đổi trạng thái phù hợp. Process console/service có thể không nhận thông báo dưới cùng cách.

### Bài 9. Service và User PATH

**Câu hỏi:** người dùng thay User PATH của tài khoản cá nhân, một service chạy dưới LocalSystem có chắc dùng PATH mới không?

**Đáp án:** không. Service có identity, session và launcher riêng; cần kiểm tra cấu hình/đường khởi chạy thực tế cùng chính sách restart/reload.

### Bài 10. Đổi TEMP thì file đã mở có di chuyển?

**Đáp án:** không. Environment có thể ảnh hưởng chỗ **tạo file mới** nếu ứng dụng đọc lại biến, nhưng file/handle đã mở ở thư mục cũ không tự chuyển đi.

### Bài 11. Get-Command và where.exe

**Câu hỏi:** <code>Get-Command tool</code> và <code>where.exe tool</code> khác nhau có đủ chứng minh PATH sai không?

**Đáp án:** không. PowerShell nhận biết alias/function/cmdlet/script/native command; where.exe tìm file theo cách riêng. Xác định command type và executable path trước khi kết luận.

### Bài 12. CI runner nhận environment khác desktop

**Câu hỏi:** cùng một repository, lệnh chạy từ PowerShell desktop tìm được compiler, nhưng CI không tìm thấy.

**Đáp án định hướng:** kiểm tra runner account, PATH Process của runner/job, executable thực, toolchain image và cách launcher khởi chạy. Không kết luận phải sửa Machine PATH; có thể đặt PATH ở job step.

### Bài 13. WSL PATH và Windows PATH

**Câu hỏi:** PATH của Bash trong WSL và PATH của Windows PowerShell khác dấu phân tách, vậy chúng có bị hỏng không?

**Đáp án:** không. Linux PATH dùng dấu <code>:</code> và đường dẫn Linux; Windows PATH thường dùng dấu <code>;</code> và đường dẫn Windows. Cần xét OS và cơ chế chuyển đổi giữa môi trường.

### Bài 14. App đã reload nhưng vẫn dùng cổng cũ

**Câu hỏi:** app có nút Reload configuration, người dùng sửa <code>APP_PORT</code> ở User environment, nhưng app vẫn giữ socket cũ.

**Đáp án:** không nhất thiết là lỗi Windows. Nút Reload có thể chỉ đọc file config riêng, còn socket đã bind từ lúc startup. Cần hợp đồng reload/rebind chính thức hoặc restart ứng dụng theo quy trình.

### Bài 15. Phân biệt saved value và process value

Một PowerShell cho biết:

~~~text
Process MY_FLAG = old
User    MY_FLAG = new
Machine MY_FLAG = (empty)
~~~

**Câu hỏi:** giá trị nào sẽ xuất hiện khi script đang chạy trong chính PowerShell đó gọi <code>$env:MY_FLAG</code>?

**Đáp án:** thông thường là <code>old</code> từ Process environment, không phải User config <code>new</code> vừa được lưu.

### Bài 16. Bảo mật khi thay PATH

Một script đặc quyền có PATH bắt đầu bằng thư mục người dùng khác có quyền ghi executable.

**Câu hỏi:** có an toàn nếu gọi tool hệ thống chỉ bằng tên trần?

**Đáp án:** có nguy cơ PATH hijacking; cần kiểm soát quyền ghi, thứ tự PATH hoặc dùng đường dẫn tuyệt đối tới executable đáng tin theo policy.

### Bài 17. Có nên restart toàn máy?

**Câu hỏi:** chỉ một tab PowerShell không thấy PATH User mới, còn một PowerShell khác đã nhận đúng. Có cần reboot ngay không?

**Đáp án:** không. Đầu tiên phân biệt launcher/Process environment của tab lỗi. Tạo lại đúng shell/launcher hoặc cập nhật Process cho phiên hiện tại có thể đủ; reboot là biện pháp có chi phí lớn và không phải bước đầu tiên.
## 22. Tình huống tổng hợp: cài tool mới nhưng CI runner vẫn dùng PATH cũ

Một đội phát triển cài <code>report-cli.exe</code> vào thư mục được quản trị, cập nhật **Machine PATH** trên máy build Windows và thử từ một PowerShell mới mở bằng Explorer: lệnh chạy thành công. Nhưng CI job vẫn báo:

~~~text
report-cli : The term 'report-cli' is not recognized...
~~~

### 22.1. Đừng vội kết luận bản cài lỗi

Một sơ đồ có thể xảy ra:

~~~mermaid
flowchart TD
    A["Máy Windows cập nhật Machine PATH"] --> B["Registry PATH mới"]
    B --> C["Explorer/launcher đã refresh"]
    C --> D["PowerShell mới: tìm được report-cli"]
    A --> E["CI runner service vẫn đang chạy"]
    E --> F["Runner giữ process environment cũ"]
    F --> G["CI job child kế thừa PATH cũ"]
    G --> H["report-cli không được tìm thấy"]
~~~

PowerShell mới thành công chỉ chứng minh **đường khởi chạy đó** có environment/command lookup phù hợp. CI runner service có thể đã chạy từ trước và dùng environment cũ để tạo job con. Ngoài ra CI runner có thể dùng **account khác**, PATH override hoặc toolchain riêng.

### 22.2. Thu dữ liệu chẩn đoán đúng nơi

Trong **chính job CI** bằng PowerShell trên Windows, chỉ đọc thông tin không nhạy cảm:

~~~powershell
Write-Output "PowerShell: $($PSVersionTable.PSVersion)"
Write-Output "Working directory: $(Get-Location)"

$cmd = Get-Command report-cli -ErrorAction SilentlyContinue
if ($null -eq $cmd) {
    Write-Output 'report-cli unavailable in this job'
}
else {
    Write-Output "Found: $($cmd.Source)"
}

$machinePath = [Environment]::GetEnvironmentVariable(
    'Path', 'Machine'
)
Write-Output "Machine PATH available: $(-not [string]::IsNullOrWhiteSpace($machinePath))"

# Trong script production, chi in mot phan thong tin co can thiet.
# Khong dump toan bo environment vao CI logs.
~~~

Trong ví dụ này, <code>report-cli</code> là tên minh họa. <code>Get-Command</code> cho thấy PowerShell trong job có phân giải được tên lệnh không. Nếu cần chứng minh phiên bản, hãy gọi executable **chỉ sau khi xác minh nguồn của nó**.

Tránh dùng lệnh in toàn bộ PATH/Registry khi log được chia sẻ rộng rãi; đường dẫn nội bộ có thể nhạy cảm.

### 22.3. Những giả thuyết cần phân biệt

| Giả thuyết | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Tool chưa cài ở máy chạy job | Không tồn tại executable ở đường dẫn dự kiến | Cài đúng môi trường; không chỉ sửa PATH |
| Job có PATH Process cũ | Machine PATH mới nhưng job thiếu thư mục | Kiểm tra runner process/launcher và restart có kiểm soát nếu cần |
| Runner dùng account riêng | Job khác desktop User PATH | Cấu hình đúng account hoặc job-level PATH |
| Tool ở đường dẫn khác | <code>Get-Command</code> trả executable khác | Pin version hoặc gọi đường dẫn tuyệt đối |
| Runner chủ động override environment | Job-level PATH khác mặc định | Sửa config runner/job theo tài liệu |
| Ứng dụng đã cache tool location | PATH mới nhưng app vẫn dùng binary cũ | Reload app theo cơ chế được hỗ trợ hoặc restart |
| Lệnh được gọi qua CMD thay vì PowerShell | Parse/lookup khác, <code>where.exe</code> có quy tắc riêng | Xác định shell thật và cách gọi |

### 22.4. Hướng giải quyết ít tác động

Nếu tool chỉ phục vụ một job, ưu tiên cấu hình **đường dẫn tuyệt đối của executable** hoặc PATH tạm thời trong job step. Ví dụ phác thảo:

~~~powershell
$toolRoot = 'C:\TrustedTools\Report'
$exe = Join-Path $toolRoot 'report-cli.exe'

if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    Write-Error "Missing tool: $exe"
    exit 2
}

# Trong job that, can xac minh file/tool thuoc nguon tin cay.
& $exe --version
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "report-cli failed: $rc"
    exit $rc
}
~~~

Đoạn này chỉ minh họa giao thức, không nên gọi một executable chưa kiểm chứng trên máy thật. Dùng đường dẫn tuyệt đối tránh phụ thuộc launcher PATH; tuy nhiên **không giải quyết** vấn đề binary bị thay đổi hoặc quyền thư mục không an toàn.

Nếu nhiều job phụ thuộc Machine PATH mới, có thể cần **restart runner service** theo quy trình vận hành: kiểm tra job đang chạy, graceful shutdown, downtime, dependencies, account và rollback. Không restart service khi đang có build cần bảo toàn output.

### 22.5. Tiêu chí hoàn thành của việc sửa lỗi

Chỉ xem là đã giải quyết khi:

1. Job thật chạy trên đúng runner và account.
2. Job tìm/khởi chạy được **đúng executable và đúng phiên bản**.
3. Exit code và output có kiểm tra, không chỉ có thông báo “Found”.
4. Không làm mất những thành phần PATH cũ hoặc ảnh hưởng job khác.
5. Cấu hình có thể tái tạo ở lần chạy runner/job tiếp theo.
6. Có thể rollback bằng cách phục hồi đúng target/launcher config.

**Kết luận của tình huống:** thay đổi Machine PATH và việc job CI dùng PATH mới là **hai chặng riêng**. Chặng thứ hai phụ thuộc process launcher/runner, environment inheritance và ứng dụng.

## 23. Sơ đồ quyết định: cần mở shell mới, reload hay restart?

~~~mermaid
flowchart TD
    A["Ứng dụng chưa thấy thay đổi"] --> B{"Đang sửa Process hay User/Machine?"}
    B -->|"Process trong đúng shell"| C["Kiểm tra giá trị process và lệnh tiếp theo"]
    B -->|"User/Machine"| D["So giá trị đã lưu với environment process"]
    C --> E{"Ứng dụng đã cache hoặc mở tài nguyên?"}
    D --> F{"Launcher đã có environment mới?"}
    F -->|Có| G["Tạo process mới từ launcher đúng"]
    F -->|Không| H["Refresh/restart launcher an toàn"]
    G --> E
    H --> G
    E -->|Không| I["Kiểm tra lại command/config/output"]
    E -->|Có| J["Dùng reload chính thức hoặc restart ứng dụng"]
    J --> I
    I --> K{"Đúng giá trị, tool và trạng thái?"}
    K -->|Có| L["Hoàn tất, ghi nhận thay đổi"]
    K -->|Không| M["Điều tra account, override, tool path, runner"]
~~~

Sơ đồ giúp chọn bước tiếp theo, **không phải quy tắc rằng mọi service có thể restart ngay**. Với process quan trọng, restart/reload phải theo quy trình quản lý thay đổi và đảm bảo dữ liệu.

### 23.1. Dùng một biến để xác minh mà không chỉnh PATH

Nếu mục tiêu là thử khả năng truyền environment từ process cha xuống child, hãy chọn một tên biến bài tập không có ảnh hưởng nghiệp vụ, ví dụ:

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'test'
cmd.exe /d /c 'echo %LESSON_WIN_ENV_DEMO%'
Remove-Item Env:LESSON_WIN_ENV_DEMO
~~~

Chỉ thử trong session dành cho bài tập và không xóa biến nếu đã tồn tại từ trước. Cách này tránh việc thay đổi PATH thật trong khi vẫn minh họa nguyên tắc kế thừa.

### 23.2. Khi nào nên thay đổi Process thay vì Registry?

Chọn **Process** khi:

- Chỉ một build/test/job cần cấu hình.
- Muốn tránh tác động tới user khác và service.
- Cấu hình có thể đặt trong launcher hoặc script và được source control.
- Có thể kiểm tra output/status trong chính job.

Chọn **User/Machine** khi:

- Nhu cầu cấu hình tồn tại qua nhiều process/phiên được thiết kế rõ.
- Có quyền phù hợp, tài liệu triển khai và kế hoạch rollback.
- Biết những launcher/process nào phải tạo lại để nhận thay đổi.
- Đã đánh giá tác động tới các job khác và cơ chế bảo mật PATH.

## 24. Checklist trước khi nói “thay đổi đã có hiệu lực”

- **Xác định đúng biến** và giá trị muốn có; đặc biệt PATH thường rất dài và dễ bị ghi đè.
- **Phân biệt Process/User/Machine**; không coi giá trị Registry là giá trị đang có trong mọi process.
- **Đọc Process environment của ứng dụng lỗi** nếu có cách chẩn đoán an toàn.
- **Xác định launcher thực tế**: Explorer, Windows Terminal, IDE, service, Task Scheduler, CI runner hay WSL.
- **Nhớ thời điểm tạo child**: môi trường thường được sao chép lúc khởi chạy, không đồng bộ hai chiều.
- **Không coi New Tab là fresh environment** nếu terminal host còn giữ giá trị cũ.
- **Không coi WM_SETTINGCHANGE là broadcast đồng bộ** đến mọi process đang chạy.
- **Biết app đọc config lúc nào**: startup, mỗi thao tác, reload hay cache.
- **Không đánh đồng environment với tài nguyên đã mở**: file, socket và executable đã chọn không tự chuyển.
- **Dùng CMD set cho Process**, không nhầm với setx bền vững.
- **Dùng PowerShell $env:VAR cho Process**, và API target khi cần đọc User/Machine.
- **Không dùng setx PATH để nối PATH hiện tại** vì nguy cơ trùng/cắt ngắn/thay semantics.
- **Phân biệt Get-Command và where.exe** khi tìm executable.
- **Kiểm tra executable thực tế** và phiên bản, không chỉ việc biến PATH chứa một thư mục.
- **Không sửa Machine environment tùy tiện**; cần quyền, kiểm tra tác động và rollback.
- **Không in toàn bộ environment vào log** vì có thể chứa thông tin nhạy cảm.
- **Không đặt thư mục không tin cậy ở đầu PATH** cho job đặc quyền.
- **Service và Task Scheduler có account/launcher riêng**; PATH User desktop không tự lan tới chúng.
- **CI runner sống lâu có thể giữ PATH cũ** ngay cả khi job mới được tạo.
- **Windows PowerShell/CMD/WSL/Git Bash có cú pháp và path khác nhau**.
- **Ưu tiên cấu hình job-local** nếu chỉ một workflow cần thay đổi.
- **Restart có kiểm soát**, không reboot toàn máy như phản xạ mặc định.
- **Xác minh với process mới/đã reload đúng ngữ cảnh**, kiểm tra cả mã thoát và dữ liệu.
- **Lưu bản gốc và phương án rollback** trước mọi thay đổi User/Machine bền vững.

---

**Ghi nhớ:** Trên Windows, **mỗi ứng dụng đang chạy có environment block riêng**; những process mới thường nhận một bản sao từ launcher khi khởi tạo. Sửa biến **User/Machine** chỉ thay cấu hình bền vững, **không tự ghi đè environment của mọi process đang hoạt động**. <code>WM_SETTINGCHANGE</code> có thể thông báo để một số ứng dụng/launcher chủ động làm mới cấu hình, nhưng không bảo đảm mọi app phản ứng. CMD <code>set</code> và PowerShell <code>$env:</code> thay môi trường của process hiện tại, còn <code>setx</code> hoặc API target User/Machine có tác dụng bền vững theo phạm vi tương ứng. Khi một công cụ vẫn không tìm thấy PATH mới, hãy xác định **đúng launcher, process, account, thời điểm kế thừa và cấu hình đã cache** trước khi quyết định tạo shell mới, reload hoặc restart. Cấu hình an toàn là cấu hình **đúng phạm vi, không làm hỏng PATH, có thể kiểm thử và rollback**.