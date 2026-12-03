# Tạo tiến trình mới, thay thế chương trình và kế thừa tài nguyên

Một chương trình có thể khởi chạy chương trình khác, tạo worker riêng, hoặc tự thay thế phần mã đang chạy bằng một chương trình mới. Những thao tác này liên quan đến **tiến trình (process)**, **ảnh chương trình (program image)** và **tài nguyên của tiến trình**. Hiểu đúng chúng giúp giải thích vì sao một lệnh chạy ra tiến trình con, vì sao một chương trình có thể thay thế chính nó mà vẫn giữ PID, và vì sao một số tài nguyên được truyền sang tiến trình mới trong khi những tài nguyên khác phải được tạo lại.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không gắn với một language cụ thể. Các cơ chế tiến trình là trách nhiệm của hệ điều hành và môi trường host; runtime hoặc ứng dụng sử dụng những cơ chế ấy để tổ chức vòng đời chương trình.

## 1. Phân biệt chương trình, tiến trình và luồng

Ba khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Program (chương trình)** | Tập mã và dữ liệu được lưu dưới dạng tệp, gói hoặc module có thể được nạp để thực thi. | Một executable trên ổ đĩa, một gói ứng dụng, một script. |
| **Process (tiến trình)** | Một thực thể đang thực thi do OS hoặc môi trường quản lý, có định danh, trạng thái và tập tài nguyên riêng theo mô hình hệ thống. | Một instance của ứng dụng đang chạy với PID. |
| **Thread (luồng)** | Một luồng điều khiển thực thi bên trong tiến trình, có trạng thái CPU và stack riêng, thường chia sẻ không gian địa chỉ cùng tài nguyên tiến trình. | Luồng chính và các worker thread của một service. |

Một tệp chương trình chưa chạy không phải là tiến trình. Cùng một chương trình có thể được khởi chạy nhiều lần, tạo nhiều tiến trình. Một tiến trình cũng có thể nạp nhiều thư viện hoặc module trong vòng đời của nó.

~~~mermaid
flowchart TD
    P["Một chương trình trên bộ lưu trữ"]
    P --> A["Tiến trình A<br/>PID A"]
    P --> B["Tiến trình B<br/>PID B"]
    A --> A1["Thread A1"]
    A --> A2["Thread A2"]
    B --> B1["Thread B1"]
~~~

Mỗi tiến trình thường có không gian địa chỉ ảo và trạng thái bảo vệ riêng. Các thread trong cùng tiến trình chia sẻ nhiều vùng nhớ và tài nguyên tiến trình, nhưng mỗi thread có luồng điều khiển riêng. Các tiến trình khác nhau có thể trao đổi dữ liệu bằng IPC, shared memory hoặc dịch vụ bên ngoài theo cơ chế được cấp phép.

**Tạo tiến trình không đồng nghĩa tạo thread.** Khi tạo process, OS thiết lập một thực thể tiến trình và thường có một thread ban đầu để bắt đầu thực thi. Ứng dụng hoặc runtime có thể tạo thêm thread sau đó.

## 2. OS tạo một tiến trình mới cần chuẩn bị những gì?

Một tiến trình mới không chỉ là một bản sao của tệp chương trình. OS phải thiết lập một ngữ cảnh thực thi có thể được lập lịch và bảo vệ.

Tùy hệ điều hành, các bước thường bao gồm:

1. **Cấp định danh:** tạo process object hoặc cấu trúc quản lý tiến trình, gắn PID hay định danh tương đương.
2. **Thiết lập không gian địa chỉ:** tạo hoặc cấu hình không gian địa chỉ ảo, ánh xạ mã, dữ liệu và những vùng cần thiết.
3. **Nạp program image:** đọc hoặc ánh xạ executable, xử lý định dạng, thư viện và relocation theo nền tảng.
4. **Thiết lập trạng thái bảo mật:** xác định user, group, token, quyền, sandbox hoặc chính sách áp dụng.
5. **Thiết lập tài nguyên ban đầu:** thư mục làm việc, environment, handle/file descriptor được truyền, standard input/output/error và các thuộc tính khởi chạy khác.
6. **Tạo thread ban đầu:** thiết lập stack, thanh ghi và điểm bắt đầu để thread có thể chạy.
7. **Đưa vào trạng thái có thể lập lịch:** khi các điều kiện cần thiết đã được đáp ứng, thread có thể được OS chọn chạy.

~~~mermaid
flowchart TD
    R["Yêu cầu tạo tiến trình"]
    V["Xác thực tham số và quyền"]
    P["Tạo process context"]
    M["Thiết lập address space"]
    L["Nạp program image và phụ thuộc"]
    H["Thiết lập handle, environment, cwd, security"]
    T["Tạo thread ban đầu"]
    S["Đưa vào trạng thái có thể chạy"]
    R --> V --> P --> M --> L --> H --> T --> S
~~~

Đây là chuỗi khái niệm. OS có thể gộp, đảo thứ tự hoặc trì hoãn một số bước. Ví dụ, executable và thư viện có thể được ánh xạ theo kiểu demand paging; nội dung trang chỉ được đưa vào RAM vật lý khi cần. Một loader trong user space cũng có thể thực hiện một phần công việc sau khi kernel đã tạo tiến trình.

### 2.1. Process context bao gồm những gì?

Process context thường bao gồm nhiều nhóm trạng thái:

- **Định danh và quan hệ:** PID, parent PID, session hoặc nhóm tiến trình theo mô hình OS.
- **Bộ nhớ:** không gian địa chỉ, ánh xạ mã/dữ liệu, vùng heap, stack và shared memory đã gắn.
- **Tài nguyên I/O:** bảng file descriptor hoặc handle, socket, pipe, thiết bị và đối tượng kernel được tham chiếu.
- **Thông tin thực thi:** thread, trạng thái lập lịch, ưu tiên, affinity và giới hạn.
- **Bảo mật:** user identity, group, token, capability, quyền và chính sách sandbox.
- **Môi trường:** environment variables, working directory, umask hoặc thuộc tính tương tự tùy OS.

Không phải mọi trường đều được lưu trong một cấu trúc duy nhất. Một số tài nguyên thuộc process object, một số gắn với thread, một số là đối tượng kernel được process tham chiếu.

## 3. Tạo tiến trình mới: quan hệ cha – con

Một tiến trình có thể yêu cầu OS tạo một tiến trình khác. Tiến trình yêu cầu thường được gọi là **parent process**; tiến trình được tạo là **child process**. Quan hệ này giúp hệ thống và ứng dụng quản lý vòng đời, thu nhận trạng thái kết thúc và tổ chức công việc.

~~~mermaid
flowchart TD
    S["Parent process"]
    S -->|"Yêu cầu tạo process"| K["OS / process manager"]
    K --> C["Child process"]
    S --> P1["Parent tiếp tục công việc"]
    C --> C1["Child thực hiện nhiệm vụ"]
    C1 --> X["Child kết thúc"]
    X --> W["Parent hoặc supervisor thu nhận trạng thái"]
~~~

Cha và con là hai tiến trình riêng sau khi tạo thành công. Parent có thể tiếp tục chạy, chờ child, gửi tín hiệu/yêu cầu điều khiển, trao đổi qua IPC hoặc kết thúc trước child. Quy tắc khi parent kết thúc và ai nhận child mồ côi phụ thuộc OS.

**Parent-child không có nghĩa là cùng một process.** Chúng có PID riêng và trạng thái tiến trình riêng. Chúng có thể cùng tham chiếu một số đối tượng tài nguyên ban đầu hoặc dùng vùng nhớ chia sẻ được thiết lập rõ ràng.

## 4. Hai kiểu tạo tiến trình thường gặp

Các hệ điều hành có giao diện tạo process khác nhau. Hai mô hình nổi tiếng giúp hiểu các lựa chọn thiết kế là:

- **Tách bước nhân bản ngữ cảnh và thay thế ảnh chương trình:** parent tạo child với trạng thái ban đầu dựa trên parent, rồi child có thể nạp một program image khác.
- **Tạo process và nạp ảnh chương trình trong một thao tác:** API nhận executable, tham số, environment và thuộc tính khởi chạy để OS tạo process mới.

Hai mô hình này không đại diện cho mọi OS, nhưng giúp phân biệt rõ **tạo process** và **thay thế program image**.

### 4.1. Mô hình fork

Trong hệ thống cung cấp cơ chế kiểu POSIX, lời gọi fork tạo một tiến trình con từ tiến trình gọi. Sau khi thành công, parent và child tiếp tục từ điểm trả về của fork, với kết quả trả về giúp phân biệt nhánh thực thi.

- Parent nhận định danh của child.
- Child nhận giá trị trả về đặc biệt để biết mình đang ở nhánh con.
- Child có trạng thái bộ nhớ logic ban đầu tương tự parent.
- Hai tiến trình sau đó có thể tiếp tục theo các đường điều khiển khác nhau.

~~~text
parent:
    result = fork()

    if result indicates failure:
        handle creation error

    else if result identifies child branch:
        run child-side setup
        continue child work

    else:
        continue parent work
        optionally wait for child
~~~

Đây là giả mã mô tả ý tưởng, không phải cú pháp của một ngôn ngữ cụ thể.

### 4.2. Copy-on-write không phải sao chép toàn bộ RAM ngay lập tức

Nhiều hệ thống triển khai fork bằng **copy-on-write (COW)**. Ban đầu, parent và child có thể cùng ánh xạ các trang bộ nhớ vật lý theo cách được bảo vệ. Khi một bên ghi vào trang, OS tạo bản sao cần thiết để giữ ngữ nghĩa bộ nhớ riêng.

Điều này giúp tránh sao chép toàn bộ vùng nhớ ngay tại thời điểm fork nếu phần lớn trang không bị sửa. Tuy nhiên:

- COW không có nghĩa parent và child có chung một không gian địa chỉ logic.
- Khi ghi vào nhiều trang, chi phí sao chép có thể tăng.
- Bộ nhớ dùng chung được thiết lập rõ ràng vẫn có thể tiếp tục chia sẻ theo cơ chế riêng.
- Chi tiết triển khai và tối ưu COW phụ thuộc OS.

### 4.3. Mô hình tạo process trực tiếp

Một số API, ví dụ CreateProcess trên Windows, nhận đường dẫn executable, command line, environment, working directory và thông tin khởi động để tạo một process mới cùng thread ban đầu.

Mô hình này **không yêu cầu tạo một bản sao đầy đủ của không gian địa chỉ parent trước rồi mới thay thế nó**. OS thiết lập process mới và nạp program image theo giao diện của nền tảng.

Tùy API và cờ được sử dụng, parent có thể chỉ định handle nào được kế thừa, console hoặc cửa sổ, token bảo mật, thuộc tính tiến trình và những thông tin khởi chạy khác.

### 4.4. Không áp đặt một mô hình lên mọi hệ điều hành

| Cách tiếp cận | Ý tưởng | Hệ quả cần nhớ |
| --- | --- | --- |
| **fork-like** | Tạo child dựa trên trạng thái parent. | Parent và child tiếp tục ở hai nhánh; thường cần bước tiếp theo nếu muốn chạy executable khác. |
| **spawn / create-process** | Tạo process mới với executable và tham số được chỉ định. | OS thiết lập process image và trạng thái khởi chạy theo API. |
| **Host-managed worker** | Host hoặc supervisor tạo tiến trình/worker qua cơ chế riêng. | Có thể thêm sandbox, giới hạn và cấu hình riêng. |

Tên API và ngữ nghĩa cụ thể thay đổi giữa nền tảng. Không nên giả định mọi hệ điều hành đều có fork, hoặc mọi API mang tên spawn đều có cùng cách kế thừa tài nguyên.

## 5. Thay thế chương trình đang chạy: exec model

Trong hệ thống kiểu POSIX, họ hàm exec nạp một program image mới vào **tiến trình hiện tại**. Điểm quan trọng:

- Tiến trình không biến thành một tiến trình con mới chỉ vì gọi exec.
- PID thường được giữ nguyên.
- Ảnh chương trình cũ được thay bằng ảnh chương trình mới.
- Luồng điều khiển cũ không tiếp tục sau khi exec thành công.
- Một số thuộc tính tiến trình và tài nguyên được giữ lại theo quy tắc OS; những thuộc tính khác được thiết lập lại.

~~~mermaid
flowchart LR
    A["Process PID 420<br/>Program image A"] -->|"exec thành công"| B["Process PID 420<br/>Program image B"]
    A -.->|"Ảnh chương trình cũ bị thay thế"| X["Không còn mã A để tiếp tục"]
~~~

PID 420 chỉ là ví dụ. Sơ đồ minh họa cùng một tiến trình thay program image.

### 5.1. Vì sao cần thay thế program image?

Một mô hình phổ biến là launcher hoặc child chuẩn bị môi trường, sau đó thay ảnh chương trình bằng executable thực sự cần chạy:

1. Parent tạo child.
2. Child chuẩn bị file descriptor, working directory, quyền hoặc môi trường.
3. Child yêu cầu OS thay program image bằng executable đích.
4. Nếu thay thế thành công, executable mới bắt đầu chạy trong tiến trình đó.
5. Nếu thất bại, child vẫn ở ảnh chương trình cũ và phải xử lý lỗi.

Cách làm này cho phép tách **chuẩn bị tiến trình** khỏi **thực thi chương trình đích**.

### 5.2. Exec khác spawn ở điểm nào?

| Thuộc tính | Thay program image kiểu exec | Tạo process mới kiểu spawn/create |
| --- | --- | --- |
| Số tiến trình | Tiến trình hiện tại tiếp tục tồn tại. | Tạo một tiến trình mới. |
| PID | Thường giữ PID hiện tại. | Process mới có định danh mới. |
| Ảnh chương trình | Thay ảnh cũ bằng ảnh mới. | Nạp ảnh chương trình cho process mới. |
| Luồng hiện tại | Không quay lại lệnh sau exec nếu thành công. | Parent tiếp tục độc lập; child bắt đầu theo entry point mới. |
| Tài nguyên | Giữ những tài nguyên được OS quy định là còn hiệu lực. | Nhận tài nguyên được truyền hoặc kế thừa theo API. |
| Mục đích thường gặp | Biến child/launcher thành chương trình đích. | Chạy thêm một chương trình mà parent vẫn tiếp tục. |

Một shell có thể cung cấp lệnh nội bộ tên exec để thay chính shell bằng chương trình khác. Đây là cách dễ thấy để hiểu vì sao **thay ảnh chương trình không nhất thiết tạo PID mới**.

### 5.3. Exec không phải lúc nào cũng là bước bắt buộc

Một child được tạo theo mô hình fork có thể tiếp tục chạy mã của chính ảnh chương trình ban đầu mà không gọi exec. Một process được tạo trực tiếp bằng API create-process thường đã nhận executable đích trong thao tác tạo. Một host nhúng có thể nạp module mới vào process hiện có mà không thay toàn bộ program image.

Do đó, hãy xác định rõ đang nói về **nạp module**, **tạo process mới** hay **thay toàn bộ program image**.

## 6. Kế thừa tài nguyên là gì?

Khi tạo tiến trình, OS hoặc API có thể chuyển một phần trạng thái và tài nguyên từ parent sang child. Việc này thường được gọi là **resource inheritance**. Tuy nhiên, “kế thừa” không có nghĩa mọi thứ được sao chép nguyên vẹn, và cũng không có nghĩa parent với child luôn cùng sở hữu một tài nguyên theo cùng cách.

Có thể chia thành các dạng:

1. **Sao chép giá trị/trạng thái:** child nhận bản riêng ban đầu của một số dữ liệu như environment block.
2. **Tạo tham chiếu hoặc handle mới tới cùng đối tượng:** hai process có thể tham chiếu một kernel object hoặc open file description chung.
3. **Chia sẻ có chủ đích:** hai process ánh xạ vùng shared memory hoặc dùng đối tượng đồng bộ liên tiến trình.
4. **Kế thừa thuộc tính khởi chạy:** child nhận working directory, security context hoặc thiết lập ban đầu theo quy tắc nền tảng.
5. **Không kế thừa:** tài nguyên không được chọn, đã đánh dấu close-on-exec, hoặc không có ngữ nghĩa truyền sang process mới.

### 6.1. Bảng phân loại tài nguyên

| Tài nguyên / trạng thái | Hành vi thường gặp khi tạo child | Điều cần xác minh |
| --- | --- | --- |
| **Không gian địa chỉ** | Có trạng thái ban đầu riêng; fork-like có thể dùng COW. | Vùng nào thực sự shared memory? |
| **Environment variables** | Thường được sao chép thành environment ban đầu của child. | API có truyền block riêng hoặc môi trường rỗng không? |
| **Working directory** | Thường child bắt đầu với thư mục hiện tại của parent hoặc giá trị được chỉ định. | Có đổi trước khi chạy executable đích không? |
| **File descriptor / handle** | Có thể được kế thừa có chọn lọc hoặc tạo bản tham chiếu. | Flag kế thừa, close-on-exec, quyền và ownership. |
| **Standard input/output/error** | Thường được cấu hình, kế thừa hoặc chuyển hướng qua pipe/file. | Child đọc/ghi vào thiết bị hay luồng nào? |
| **Socket / pipe** | Có thể được truyền handle để giao tiếp hoặc chia sẻ đầu cuối. | Ai đóng đầu nào, ai chịu trách nhiệm protocol? |
| **Credentials / security token** | Có thể được kế thừa, biến đổi hoặc chỉ định lại theo policy. | Quy tắc OS, user, group, capability, token và privilege transition. |
| **Signal / event state** | Một phần có thể được giữ, reset hoặc thiết lập lại. | Ngữ nghĩa riêng của OS, đặc biệt qua exec. |
| **Resource limits / job policy** | Có thể được thừa kế hoặc gán từ supervisor. | Limit nào áp dụng cho child và có thể thay đổi không? |
| **Thread state** | Process mới thường có thread ban đầu; không phải bản sao nguyên vẹn mọi thread của parent. | Hành vi của API và quy tắc khi parent đa luồng. |

Bảng là tổng quan. Hành vi cụ thể phải tra theo API và OS đang dùng; không có quy tắc chung cho mọi loại tài nguyên.

## 7. File descriptor, handle và đối tượng phía sau

File descriptor (trong nhiều hệ Unix-like) và handle (trong nhiều API hệ thống) là **định danh/điểm tham chiếu trong ngữ cảnh process**, không nhất thiết là chính tài nguyên vật lý.

Ví dụ, một process có descriptor trỏ tới một open file description. Khi descriptor được kế thừa qua fork, parent và child có thể có hai descriptor riêng cùng tham chiếu một open file description. Trạng thái như file offset hoặc một số status flag có thể được chia sẻ theo ngữ nghĩa nền tảng.

~~~mermaid
flowchart TD
    P["Parent descriptor table"]
    C["Child descriptor table"]
    P -->|"descriptor 3"| O["Open file description"]
    C -->|"descriptor 3"| O
    O --> F["Tệp / kernel I/O object"]
~~~

Điều này có nghĩa:

- Bảng descriptor của hai process là bảng riêng.
- Hai descriptor có thể tham chiếu cùng một đối tượng phía kernel.
- Đóng descriptor trong một process không nhất thiết làm đối tượng đóng ngay nếu còn tham chiếu khác.
- Thao tác đọc/ghi có thể ảnh hưởng trạng thái dùng chung như file offset, tùy loại đối tượng.
- Nếu cần trạng thái độc lập, có thể phải mở lại tài nguyên thay vì chỉ kế thừa tham chiếu.

Với handle của một số OS, việc kế thừa có thể cần đánh dấu handle là inheritable và bật tùy chọn kế thừa khi tạo process. Một số API hỗ trợ **handle allowlist** để chỉ truyền các handle được chỉ định.

## 8. Environment variables và working directory

### 8.1. Environment thường là bản trạng thái ban đầu

Environment variables thường được truyền cho child dưới dạng một tập cặp tên–giá trị tại thời điểm tạo. Sau đó, parent thay đổi environment của chính nó thường không làm environment của child tự cập nhật, và ngược lại.

Điều này khác với một kho cấu hình chia sẻ trực tiếp. Nếu hai process cần đồng bộ cấu hình động, cần dùng IPC, file/config service, shared memory hoặc một cơ chế được thiết kế cho cập nhật chung.

Environment có thể chứa đường dẫn, chế độ chạy, cấu hình runtime và đôi khi cả thông tin nhạy cảm. Không nên truyền bí mật qua environment một cách tùy tiện nếu nền tảng, công cụ giám sát hoặc dump process có thể làm lộ chúng.

### 8.2. Working directory là trạng thái khởi đầu của child

Child thường bắt đầu với working directory kế thừa từ parent hoặc được chỉ định khi tạo. Sau khi child thay đổi working directory của chính nó, thay đổi đó không tự đổi working directory của parent.

Đường dẫn tương đối được giải quyết dựa trên working directory của **process đang thực hiện thao tác**, không nhất thiết là thư mục chứa executable. Vì vậy, cùng một chương trình có thể đọc nhầm file khi được khởi chạy từ service manager, shell hoặc container với working directory khác nhau.

Khi tạo process, nên xác định rõ:

- Working directory mong muốn.
- Environment cần thiết.
- Đường dẫn executable tuyệt đối hoặc quy tắc tìm kiếm đáng tin cậy.
- Các file descriptor/handle đầu vào và đầu ra.
- Quyền của user hoặc security token.
- Những giới hạn tài nguyên cần áp dụng.

## 9. Standard input, output, error và pipe

Một parent có thể nối I/O của child tới terminal, file, pipe hoặc thiết bị khác. Điều này tạo nên nền tảng cho pipeline lệnh và mô hình supervisor thu thập log.

~~~mermaid
flowchart LR
    U["Nguồn dữ liệu / stdin"]
    P["Parent process"]
    C["Child process"]
    O["stdout pipe"]
    E["stderr pipe"]
    R["Parent đọc kết quả"]
    U --> P
    P -->|"stdin của child"| C
    C --> O --> R
    C --> E --> R
~~~

Ví dụ, parent có thể tạo pipe, truyền đầu đọc/ghi thích hợp cho child rồi đóng những đầu mà nó không còn dùng. Khi không đóng đúng đầu pipe, một process có thể chờ mãi vì vẫn còn một bản tham chiếu mở ở nơi khác; parent có thể không nhận được EOF dù child ghi dữ liệu đã kết thúc.

Một thiết kế tốt phải nêu rõ:

- Process nào sở hữu từng đầu pipe?
- Ai đóng đầu ghi khi không còn dữ liệu?
- Parent đọc stdout và stderr đồng thời hay tuần tự?
- Có nguy cơ buffer đầy khiến child bị chặn không?
- Nếu child bị dừng, ai thu nhận trạng thái và dọn các pipe?

Không nên chuyển toàn bộ handle của parent cho child nếu child chỉ cần một vài luồng I/O. **Kế thừa có chọn lọc** giảm rò rỉ tài nguyên và bề mặt quyền truy cập.

## 10. Credentials và quyền bảo mật

Tạo process là một ranh giới bảo mật quan trọng. Child có thể chạy với cùng danh tính parent, danh tính khác hoặc một security context được giới hạn tùy OS và policy.

Các khái niệm có thể gặp:

- **User/group identity:** danh tính người dùng và nhóm.
- **Security token / credential:** thông tin xác thực và quyền gắn với process.
- **Capability:** quyền cụ thể được cấp đối với tài nguyên hoặc hành động.
- **Privilege elevation/drop:** thay đổi mức quyền trong phạm vi được phép.
- **Sandbox:** hạn chế tài nguyên và API có thể truy cập.
- **Resource limits:** giới hạn CPU, bộ nhớ, số process, file handle hoặc các tài nguyên khác.

Không nên mặc định child luôn có chính xác quyền của parent. Một số cơ chế nạp executable có thể thay đổi credential theo thuộc tính tệp hoặc policy; supervisor có thể tạo child bằng token riêng; container hoặc sandbox có thể áp dụng namespace và giới hạn bổ sung.

**Quy tắc an toàn:** chỉ truyền những quyền và tài nguyên mà child cần. Nếu child chỉ cần đọc một tệp, tránh đưa cho nó toàn bộ handle hoặc quyền quản trị của parent.

## 11. Điều gì xảy ra với tài nguyên khi exec thay program image?

Trong mô hình POSIX, exec thay ảnh chương trình của process hiện tại. Một số thuộc tính process tiếp tục tồn tại, nhưng không phải mọi trạng thái cũ đều được giữ nguyên.

Một số quy tắc thường gặp:

- PID và quan hệ process cơ bản tiếp tục thuộc về cùng tiến trình.
- Working directory và một số thuộc tính như umask thường được giữ.
- File descriptor thường vẫn mở qua exec, trừ khi được đánh dấu close-on-exec.
- Signal disposition của một số loại handler được reset theo quy tắc exec.
- Ảnh bộ nhớ cũ, stack và mã cũ được thay bằng ảnh chương trình mới.
- Những thread khác trong process đa luồng không tiếp tục như các thread độc lập sau khi exec thành công; tiến trình chuyển sang ảnh mới với thread thực thi mới theo quy tắc nền tảng.

Đây là mô tả cho họ hành vi POSIX, không phải quy tắc áp dụng nguyên xi cho mọi OS. Các API tạo process trực tiếp có quy tắc khác.

### 11.1. Close-on-exec

Một file descriptor có thể được đánh dấu để tự đóng khi process thực hiện exec thành công. Cơ chế này giúp tránh để executable mới vô tình nhận những tài nguyên mà launcher chỉ dùng trong giai đoạn chuẩn bị.

Ví dụ:

- Parent tạo file descriptor tạm để đọc cấu hình.
- Child chuẩn bị descriptor cần thiết cho chương trình đích.
- Các descriptor không cần thiết được đánh dấu close-on-exec hoặc đóng rõ ràng.
- Khi exec thành công, OS đóng những descriptor được đánh dấu.
- Chương trình mới chỉ nhìn thấy những descriptor được giữ lại theo thiết kế.

Với API handle của nền tảng khác, cơ chế tương đương có thể là cờ không kế thừa hoặc danh sách handle được phép truyền.

## 12. Ví dụ tổng hợp: launcher tạo child rồi thay program image

Giả sử một service manager muốn chạy một worker với stdin/stdout được nối qua pipe, working directory riêng và environment cụ thể.

~~~mermaid
sequenceDiagram
    participant M as Supervisor / parent
    participant O as OS
    participant C as Child process
    participant W as Worker program

    M->>O: Tạo pipe và chuẩn bị thuộc tính khởi chạy
    M->>O: Tạo child
    O-->>M: Trả về child identity / process handle
    C->>C: Chuẩn bị descriptor, cwd, environment
    C->>O: Yêu cầu thay program image (mô hình fork/exec)
    O-->>C: Nạp executable đích
    C->>W: Bắt đầu tại entry point của worker
    W-->>M: Gửi output qua pipe
    M->>O: Chờ hoặc thu nhận trạng thái child
~~~

Trong API tạo process trực tiếp, bước chuẩn bị và nạp executable có thể được OS thực hiện trong một thao tác tạo process. Sơ đồ minh họa cách tách vai trò; không yêu cầu mọi OS dùng cùng chuỗi lệnh.

### 12.1. Giả mã trung lập nền tảng

~~~text
function start_worker(executable, arguments, config):
    pipe_in  = create_pipe()
    pipe_out = create_pipe()

    launch_options = {
        executable: executable,
        arguments: arguments,
        environment: config.environment,
        working_directory: config.working_directory,
        standard_input: pipe_in.read_end,
        standard_output: pipe_out.write_end,
        standard_error: config.error_sink,
        security_context: config.worker_identity,
        inherited_resources: [pipe_in.read_end, pipe_out.write_end]
    }

    child = create_process(launch_options)

    close_parent_copy_of_child_only_ends()

    if child.creation_failed:
        close_all_pipe_ends()
        report_creation_error()
        return FAILURE

    stream_worker_output(child, pipe_out.read_end)
    result = wait_for_process(child)
    close_remaining_resources()
    return result
~~~

Đây là giả mã kiến trúc. Tên trường và ngữ nghĩa cụ thể phụ thuộc OS/API. Trong triển khai thực tế, parent thường giữ đầu pipe cần đọc/ghi cho mình và đóng những đầu chỉ dành cho child để tránh giữ tham chiếu ngoài ý muốn.

## 13. Những lỗi thường gặp khi tạo process và truyền tài nguyên

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không tạo được child | Executable không tồn tại, quyền không đủ, hết tài nguyên, tham số sai hoặc policy từ chối. | Mã lỗi OS, đường dẫn, user/token, giới hạn process và bộ nhớ. |
| Child chạy sai cấu hình | Environment hoặc working directory không đúng. | Dump cấu hình hiệu lực, command line và cwd của child. |
| Child không đọc được stdin | Pipe/handle không được truyền hoặc đầu đọc đã đóng. | Bảng handle/descriptor và thứ tự đóng pipe. |
| Parent chờ EOF mãi | Một process nào đó còn giữ đầu ghi pipe. | Tìm tất cả bản tham chiếu tới đầu ghi và đóng đúng đầu. |
| Output child bị treo | Buffer stdout/stderr đầy vì parent không đọc. | Đọc hai stream đồng thời hoặc dùng cơ chế thu thập phù hợp. |
| File offset thay đổi ngoài dự kiến | Parent và child cùng tham chiếu open file description. | Kiểm tra cách mở/kế thừa descriptor và trạng thái offset. |
| Executable mới không thấy file/handle mong muốn | Handle bị close-on-exec hoặc không nằm trong danh sách kế thừa. | Cờ kế thừa, handle allowlist và thiết lập I/O. |
| Child có quyền quá rộng | Kế thừa token, capability hoặc handle nhạy cảm. | Security context thực tế và danh sách tài nguyên truyền. |
| Child khởi động nhưng runtime thất bại | Runtime phụ thuộc, thư viện hoặc cấu hình thiếu trong môi trường child. | Loader diagnostics, environment, library path và log bootstrap. |
| Process con còn tồn tại sau khi parent kết thúc | Vòng đời child không được quản lý theo chính sách mong muốn. | Supervisor, parent-death policy, service manager và OS behavior. |

## 14. Vòng đời child: chờ, kết thúc và thu nhận trạng thái

Sau khi tạo process, parent hoặc supervisor thường cần quản lý kết quả. Child có thể kết thúc bình thường với exit status, thất bại, bị yêu cầu dừng hoặc bị hệ thống chấm dứt.

Một vòng đời đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Running: tạo thành công
    Creating --> CreationFailed: không tạo được
    Running --> Exited: kết thúc bình thường
    Running --> Failed: lỗi hoặc bị dừng
    Exited --> Collected: parent/supervisor thu nhận
    Failed --> Collected: parent/supervisor thu nhận
    CreationFailed --> [*]
    Collected --> [*]
~~~

Trên hệ Unix-like, parent có thể dùng wait-family để thu nhận trạng thái child. Nếu child kết thúc nhưng parent chưa thu nhận trạng thái, child có thể ở trạng thái zombie trong một khoảng thời gian để giữ thông tin kết thúc. Khi được wait, thông tin đó được thu hồi. Hệ điều hành khác có mô hình quản lý process object và handle khác.

Không nên nhầm:

- **Process exit:** child đã kết thúc thực thi.
- **Resource cleanup:** OS thu hồi tài nguyên process theo quy tắc nền tảng; một số tài nguyên bên ngoài cần ứng dụng tự xử lý.
- **Status collection:** parent/supervisor nhận exit code hoặc thông tin kết thúc.
- **Process handle close:** đóng tham chiếu tới process object ở những API yêu cầu quản lý handle riêng.

Một process có thể đã kết thúc nhưng parent vẫn còn handle để đọc exit code hoặc trạng thái. Ngược lại, đóng handle không nhất thiết đồng nghĩa với yêu cầu child kết thúc.

## 15. Khi parent kết thúc trước child

Quan hệ vòng đời giữa parent và child phụ thuộc OS và cơ chế quản lý. Một số hệ thống cho phép child tiếp tục chạy sau khi parent thoát; child có thể được nhận nuôi bởi một process quản lý khác. Một số môi trường supervisor hoặc job control có thể cấu hình để dừng cả nhóm child khi parent/service bị dừng.

Vì vậy, nếu ứng dụng tạo worker nền, cần xác định rõ:

- Worker có được phép sống lâu hơn parent không?
- Ai chịu trách nhiệm thu nhận exit status?
- Khi service restart, worker cũ có phải dừng không?
- Có timeout và chính sách terminate/escalate không?
- Ai đóng pipe, socket, file handle và tài nguyên chia sẻ?
- Nếu parent crash, worker có thể tiếp tục gây side effect ngoài dự kiến không?

Một **supervisor** chuyên quản lý worker thường đáng tin cậy hơn việc để process cha tự thoát mà không có chính sách vòng đời.

## 16. Tạo process trong môi trường đa luồng

Tạo process từ một process có nhiều thread cần chú ý tới trạng thái đồng bộ.

Trong mô hình POSIX, sau fork từ process đa luồng, child chỉ còn thread gọi fork. Các mutex trong bộ nhớ có thể đang ở trạng thái bị giữ bởi một thread khác tại thời điểm fork; thread sở hữu khóa đó không tồn tại trong child. Vì vậy, việc gọi tùy tiện các hàm thư viện phức tạp trong child trước exec có thể gây deadlock hoặc hành vi không an toàn.

Một cách thiết kế phổ biến là:

- Chuẩn bị trước những dữ liệu và descriptor cần thiết.
- Giữ đoạn xử lý child giữa fork và exec thật tối thiểu.
- Chỉ gọi những thao tác được nền tảng cho phép ở giai đoạn đó.
- Thực hiện exec sớm.
- Nếu dùng API spawn/create-process trực tiếp, tận dụng giao diện thuộc tính khởi chạy để giảm thao tác hậu tạo.

Đây là chi tiết phụ thuộc nền tảng. Không nên áp dụng quy tắc fork cho API tạo process khác, nhưng nguyên tắc chung vẫn là **không để trạng thái đồng bộ chưa hoàn chỉnh bị đưa sang child**.

## 17. Bảo mật và độ tin cậy khi kế thừa tài nguyên

Resource inheritance rất hữu ích nhưng cũng là một nguồn lỗi bảo mật:

### 17.1. Rò rỉ handle và descriptor

Nếu child nhận mọi handle của parent, nó có thể truy cập tệp, socket hoặc đối tượng mà nó không cần. Những handle còn mở cũng có thể làm tài nguyên không được đóng, giữ file lock hoặc ngăn pipe nhận EOF.

**Cách giảm rủi ro:** dùng allowlist, close-on-exec, non-inheritable handles hoặc đóng rõ ràng những tài nguyên không cần.

### 17.2. Rò rỉ thông tin qua environment

Environment có thể chứa token, đường dẫn nội bộ hoặc cấu hình nhạy cảm. Child không cần biết một bí mật thì không nên nhận bí mật đó. Công cụ quản lý process và diagnostic dump cũng có thể làm lộ command line/environment tùy quyền.

**Cách giảm rủi ro:** truyền tối thiểu, dùng secret provider hoặc IPC có kiểm soát khi phù hợp, tránh đưa bí mật vào command line nếu có nguy cơ bị quan sát.

### 17.3. Quyền quá mức

Child chạy với token hoặc capability của parent có thể thực hiện nhiều hành động hơn yêu cầu. Việc chỉ định executable đáng tin cậy không thay thế việc giới hạn quyền của nó.

**Cách giảm rủi ro:** chạy dưới identity phù hợp, giảm privilege, áp dụng sandbox/resource limits và chỉ truyền những handle cần thiết.

### 17.4. Race condition trên đường dẫn và tài nguyên

Nếu parent kiểm tra tệp rồi child mở lại bằng đường dẫn tương đối, working directory hoặc nội dung tệp có thể thay đổi giữa hai bước. Một số hệ thống cho phép truyền handle đã mở để tránh việc phân giải lại đường dẫn; cách này cần được dùng theo chính sách và quyền thích hợp.

**Cách giảm rủi ro:** xác định đường dẫn tuyệt đối, kiểm tra quyền, dùng handle đã mở khi phù hợp và tránh dựa trên trạng thái thư mục có thể bị thay đổi bởi process khác.

## 18. Các khái niệm dễ nhầm

| Khái niệm | Phân biệt |
| --- | --- |
| **Tạo process vs tạo thread** | Process có ranh giới tài nguyên/không gian địa chỉ; thread là luồng điều khiển bên trong process. |
| **Fork vs exec** | Fork tạo child theo mô hình fork; exec thay program image của process gọi. |
| **Exec vs spawn** | Exec thay ảnh chương trình hiện tại; spawn/create thường tạo process mới. |
| **Inheritance vs sharing** | Inheritance là quy tắc truyền trạng thái/tài nguyên lúc tạo; sharing là nhiều process cùng truy cập một đối tượng hoặc vùng nhớ theo cơ chế cụ thể. |
| **Copy-on-write vs shared memory** | COW tạo bản sao khi ghi để duy trì bộ nhớ riêng; shared memory là cơ chế chia sẻ có chủ đích. |
| **Handle vs underlying resource** | Handle/descriptor là tham chiếu trong process; đối tượng phía kernel có thể được nhiều tham chiếu cùng trỏ tới. |
| **Process exit vs close process handle** | Process kết thúc thực thi khác với việc đóng tham chiếu quản lý process object. |
| **Process image vs runtime** | Process image là mã/dữ liệu được nạp; runtime là phần mềm và dịch vụ hỗ trợ thực thi, có thể nằm trong image hoặc được host cung cấp. |

## 19. Ghi nhớ

**Tạo tiến trình mới** thiết lập một thực thể thực thi độc lập do OS quản lý. **Thay thế chương trình** trong mô hình exec thay program image của tiến trình hiện tại, thường giữ PID. **Kế thừa tài nguyên** truyền có chọn lọc trạng thái hoặc tham chiếu cần thiết sang tiến trình mới; hành vi có thể là sao chép, tham chiếu chung, chia sẻ rõ ràng hoặc không kế thừa.

Khi thiết kế hoặc điều tra một đường khởi chạy, hãy xác định:

1. Ai tạo process và bằng API/mô hình nào?
2. Program image được nạp ngay khi tạo hay được thay sau bước chuẩn bị?
3. PID, parent-child và thread ban đầu thay đổi ra sao?
4. Environment, working directory, I/O, handles và security context nào được truyền?
5. Tài nguyên nào được sao chép, tham chiếu chung, chia sẻ có chủ đích hoặc đóng khi exec?
6. Ai quản lý exit status, cleanup và vòng đời child?

Những câu hỏi này giúp hiểu tiến trình như một phần của môi trường thực thi phần mềm nói chung. Chúng áp dụng bất kể ứng dụng được viết bằng ngôn ngữ nào hoặc dùng runtime cụ thể nào.
