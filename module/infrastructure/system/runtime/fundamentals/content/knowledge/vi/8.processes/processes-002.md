# Định danh tiến trình, tiến trình cha và cây tiến trình

## 1. Vì sao cần định danh tiến trình?

Khi một chương trình được khởi chạy trong hệ điều hành có mô hình tiến trình, nó trở thành một thực thể đang hoạt động với trạng thái, tài nguyên và luồng thực thi riêng. Máy tính có thể chạy nhiều thực thể cùng lúc, thậm chí nhiều lần của cùng một chương trình. Vì vậy, hệ thống cần một cách phân biệt **tiến trình nào đang được nói đến**, theo dõi ai đã tạo ra nó và hiểu quan hệ giữa các tiến trình.

Hệ điều hành thường cấp một **định danh tiến trình (Process ID, PID)** cho mỗi tiến trình đang tồn tại trong phạm vi quản lý của nó. Quan hệ tạo tiến trình có thể được biểu diễn bằng **tiến trình cha (parent process)** và **tiến trình con (child process)**. Khi nhiều tiến trình tạo ra các tiến trình khác, các quan hệ này hình thành **cây tiến trình (process tree)** hoặc một cấu trúc phân cấp tương ứng.

Bài thuộc chương **Tiến trình** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là cơ chế thực thi chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. PID và cây tiến trình chủ yếu là khái niệm của môi trường hệ điều hành có hỗ trợ process; thiết bị bare-metal hoặc một runtime nhúng đơn giản có thể không có tiến trình theo nghĩa này.

Sau bài này, người học có thể:

- Phân biệt chương trình, tiến trình, luồng và tác vụ.
- Giải thích PID định danh điều gì và vì sao PID có thể được tái sử dụng.
- Hiểu PPID, quan hệ cha-con và quá trình tạo tiến trình.
- Đọc cây tiến trình và theo dõi quan hệ phân cấp.
- Phân biệt tiến trình mồ côi với tiến trình zombie trong những hệ điều hành có các khái niệm này.
- Hiểu ảnh hưởng của container, PID namespace và các cơ chế quản lý tiến trình.

## 2. Chương trình, tiến trình, luồng và tác vụ

Những thuật ngữ này có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Câu hỏi được trả lời |
| --- | --- | --- |
| **Chương trình (program)** | Mã và dữ liệu được chuẩn bị để thực hiện một chức năng; có thể đang nằm trên lưu trữ và chưa chạy. | Phần mềm nào có thể được khởi chạy? |
| **Tiến trình (process)** | Thực thể thực thi được hệ điều hành quản lý, thường có không gian địa chỉ, trạng thái và tài nguyên riêng. | Phiên chạy cụ thể nào đang tồn tại? |
| **Luồng (thread)** | Đơn vị thực thi được lập lịch bên trong tiến trình trong mô hình có luồng. | Luồng lệnh nào đang tiến triển? |
| **Tác vụ (task/job)** | Đơn vị công việc do ứng dụng, runtime hoặc bộ điều phối quản lý. | Công việc nào cần được thực hiện? |
| **PID** | Định danh mà hệ điều hành gán cho một tiến trình trong một phạm vi nhất định. | Hệ điều hành đang nói đến tiến trình nào? |

Một chương trình có thể được chạy nhiều lần, tạo ra nhiều tiến trình khác nhau. Mỗi tiến trình có thể có nhiều luồng. Một tiến trình cũng có thể xử lý hàng nghìn tác vụ logic mà không tạo một tiến trình mới cho từng tác vụ.

Ví dụ, mở hai cửa sổ của cùng một ứng dụng có thể tạo ra hai tiến trình hoặc hai phiên làm việc trong một tiến trình, tùy kiến trúc ứng dụng. Tên chương trình giống nhau không đủ để xác định hai phiên chạy là một. Ngược lại, một tiến trình có thể nạp nhiều thư viện và mô-đun nhưng vẫn giữ cùng PID.

**PID định danh tiến trình, không định danh chương trình, cửa sổ, luồng hay người dùng.** Một PID cũng không nhất thiết là định danh duy nhất vĩnh viễn trên toàn bộ máy và mọi thời điểm.

## 3. PID: định danh trong phạm vi của hệ điều hành

### 3.1. PID được dùng để làm gì?

Hệ điều hành cấp PID để các thành phần có thể tham chiếu đến tiến trình trong những thao tác như:

- Hiển thị danh sách tiến trình đang tồn tại.
- Theo dõi trạng thái, mức sử dụng tài nguyên và thời gian hoạt động.
- Gửi yêu cầu điều khiển hoặc tín hiệu đến một tiến trình nếu có quyền.
- Liên kết thông tin tiến trình với log, sự kiện và công cụ giám sát.
- Theo dõi quan hệ cha-con hoặc chờ kết quả kết thúc trong những mô hình hỗ trợ.

PID thường được biểu diễn bằng số nguyên, nhưng cách cấp phát, độ rộng, phạm vi và giao diện sử dụng phụ thuộc hệ điều hành. Một số nền tảng còn cung cấp **process handle** hoặc đối tượng tham chiếu có vòng đời riêng; handle không giống PID dạng số.

### 3.2. PID không phải định danh vĩnh viễn

PID thường được đảm bảo không trùng với PID của một tiến trình khác đang sống trong cùng phạm vi quản lý, nhưng sau khi tiến trình kết thúc, giá trị ấy có thể được cấp lại cho một tiến trình mới. Vì vậy, một PID quan sát hôm nay có thể không còn chỉ đến cùng thực thể khi được dùng lại sau đó.

Ví dụ:

~~~text
Thời điểm A:
PID 4200 -> tiến trình "worker" đang chạy

Tiến trình 4200 kết thúc.

Thời điểm B:
PID 4200 -> tiến trình "reporter" mới được tạo
~~~

Nếu một công cụ lưu PID 4200 rồi nhiều phút sau mới gửi lệnh điều khiển mà không xác minh, nó có nguy cơ tác động nhầm vào tiến trình mới đã nhận lại số PID đó. Đây là một dạng **PID reuse race**.

Đối với giám sát dài hạn, nên kết hợp PID với thông tin nhận diện khác như thời điểm tạo tiến trình, định danh phiên chạy do supervisor cấp hoặc process handle có vòng đời được quản lý. Cách chính xác phụ thuộc nền tảng; tên tiến trình đơn thuần cũng không đủ vì nhiều tiến trình có thể cùng tên.

### 3.3. PID và quyền điều khiển

Biết PID không có nghĩa người gọi được phép đọc mọi thông tin hoặc kết thúc tiến trình đó. Hệ điều hành có thể kiểm tra danh tính, quyền, mức đặc quyền, namespace và chính sách bảo vệ trước khi cho phép thao tác. PID là **địa chỉ nhận diện đối tượng**, còn quyền truy cập là câu hỏi riêng.

## 4. Tiến trình cha và tiến trình con

Trong mô hình tạo tiến trình có quan hệ cha-con, tiến trình đang tồn tại yêu cầu hệ điều hành hoặc môi trường thực thi tạo một tiến trình mới. Tiến trình yêu cầu tạo được gọi là **cha**, thực thể mới được tạo là **con**.

~~~mermaid
flowchart TD
    P["Tiến trình A<br/>PID 120"]
    C1["Tiến trình B<br/>PID 245"]
    C2["Tiến trình C<br/>PID 246"]
    G1["Tiến trình D<br/>PID 390"]
    P -->|"tạo"| C1
    P -->|"tạo"| C2
    C1 -->|"tạo"| G1
~~~

Trong ví dụ, A tạo B và C; B tạo D. A là cha của B và C, còn B là cha của D. D là hậu duệ của A, nhưng không phải con trực tiếp của A.

### 4.1. Parent PID (PPID)

Trên nhiều hệ điều hành, thông tin tiến trình có trường **PPID (Parent Process ID)** để thể hiện PID của tiến trình cha theo mô hình nền tảng. Khi quan sát, PPID giúp lần ngược quan hệ tạo tiến trình:

| Tiến trình | PID | PPID minh họa |
| --- | ---: | ---: |
| A | 120 | 1 |
| B | 245 | 120 |
| C | 246 | 120 |
| D | 390 | 245 |

PPID là thông tin tại thời điểm quan sát và cách cập nhật khi tiến trình cha kết thúc tùy OS. Nếu cha đã kết thúc, hệ điều hành có thể gán con cho một tiến trình nhận nuôi hoặc một cơ chế quản lý khác. Vì vậy, PPID hiện tại không phải lúc nào cũng cho biết đầy đủ lịch sử ai đã tạo ra tiến trình ban đầu.

### 4.2. Quan hệ cha-con có ý nghĩa gì?

Tùy hệ điều hành và kiến trúc ứng dụng, quan hệ này có thể hỗ trợ:

- Theo dõi tiến trình nào được tạo bởi tiến trình nào.
- Thu nhận trạng thái kết thúc của tiến trình con.
- Tổ chức một ứng dụng thành tiến trình điều phối và nhiều tiến trình xử lý.
- Quản lý vòng đời tiến trình con khi ứng dụng cha dừng.
- Áp dụng chính sách tài nguyên hoặc bảo vệ theo nhóm/quan hệ.

Không nên mặc định cha luôn kiểm soát toàn bộ vòng đời của con. Trong một số hệ điều hành, tiến trình con có thể tiếp tục chạy sau khi cha kết thúc; trong hệ khác, cơ chế job, session hoặc chính sách của supervisor có thể kết thúc cả nhóm. Quan hệ tạo tiến trình và chính sách kết thúc nhóm là hai việc khác nhau.

## 5. Tạo tiến trình: cơ chế chung và khác biệt nền tảng

Một quy trình tạo tiến trình khái quát thường có các bước:

1. Tiến trình hoặc thành phần quản lý yêu cầu tạo thực thể mới.
2. Hệ điều hành kiểm tra quyền và tài nguyên cần thiết.
3. Hệ thống tạo cấu trúc quản lý, định danh, không gian địa chỉ hoặc bối cảnh thực thi.
4. Chương trình/mã cần chạy được nạp hoặc ánh xạ, các tài nguyên ban đầu được thiết lập.
5. Tiến trình mới bắt đầu thực thi tại điểm khởi động thích hợp.
6. Tiến trình cha có thể tiếp tục công việc, theo dõi hoặc chờ tiến trình con tùy thiết kế.

~~~mermaid
sequenceDiagram
    participant P as Tiến trình cha
    participant O as Hệ điều hành
    participant C as Tiến trình con
    P->>O: Yêu cầu tạo tiến trình
    O->>O: Kiểm tra quyền và cấp tài nguyên
    O->>C: Tạo thực thể và gán PID
    O->>C: Nạp/thiết lập trạng thái chạy
    C-->>O: Bắt đầu thực thi
    O-->>P: Trả thông tin tiến trình mới
    P->>P: Tiếp tục hoặc theo dõi/chờ con
~~~

Sơ đồ là mô hình khái quát. Trình tự cụ thể có thể khác đáng kể:

- Trong một số hệ điều hành kiểu Unix, thao tác tạo tiến trình có thể bắt đầu bằng việc nhân bản bối cảnh của tiến trình hiện tại rồi thay ảnh chương trình bằng một chương trình khác.
- Trong các hệ điều hành khác, thao tác tạo có thể trực tiếp tạo một tiến trình mới từ chương trình được chỉ định.
- Firmware hoặc RTOS có thể tạo task thay vì process; task đó có thể chia sẻ không gian bộ nhớ với những task khác.

Các cơ chế trên khác nhau về cách kế thừa tài nguyên, trạng thái ban đầu, đồng bộ và chi phí. Không nên lấy một API hay mô hình tạo tiến trình cụ thể làm quy tắc cho mọi runtime.

## 6. Cây tiến trình (process tree)

Khi mỗi tiến trình có thể tạo ra các tiến trình con, các quan hệ cha-con tạo thành cấu trúc phân cấp. Một biểu diễn đơn giản:

~~~text
Hệ thống / tiến trình gốc
└── A  (PID 120)
    ├── B  (PID 245)
    │   └── D  (PID 390)
    └── C  (PID 246)
        ├── E  (PID 510)
        └── F  (PID 511)
~~~

Trong hình:

- A là cha trực tiếp của B và C.
- B là cha trực tiếp của D.
- C là cha trực tiếp của E và F.
- D, E, F là hậu duệ của A.
- B và C là tiến trình anh em (siblings) vì có cùng cha trực tiếp.

### 6.1. Cây tiến trình hữu ích ở đâu?

Cây giúp người vận hành hiểu nguồn gốc của một tiến trình, nhận ra tiến trình con do ứng dụng nào tạo ra và phát hiện những tiến trình còn sót lại sau khi ứng dụng chính kết thúc. Nó cũng hữu ích khi phân tích một bộ điều phối chạy nhiều worker, một trình duyệt tạo tiến trình con hoặc một dịch vụ khởi chạy công cụ phụ trợ.

Tuy nhiên, cây tiến trình là **ảnh chụp quan hệ tại một thời điểm**. Các tiến trình có thể được tạo hoặc kết thúc trong lúc công cụ đang đọc thông tin; quan hệ có thể thay đổi khi tiến trình cha kết thúc và con được nhận nuôi. Vì vậy, một bản hiển thị không nhất thiết là lịch sử đầy đủ.

### 6.2. Cây không phải lúc nào cũng mô tả mọi nhóm quản lý

Hệ điều hành còn có những khái niệm khác:

- **Process group/session:** nhóm tiến trình có thể được điều khiển hoặc gửi tín hiệu cùng nhau trong một số hệ thống.
- **Job object hoặc cơ chế nhóm tương đương:** quản lý một tập tiến trình theo chính sách, tùy nền tảng.
- **Container/cgroup:** nhóm hoặc cách ly tài nguyên và tiến trình theo cơ chế hệ điều hành/nền tảng.
- **Service/supervisor:** thành phần quản lý dịch vụ, có thể khởi chạy và giám sát nhiều tiến trình.

Những quan hệ này không nhất thiết trùng với cây cha-con. Hai tiến trình không cùng cha vẫn có thể thuộc một nhóm quản lý; tiến trình con có thể được chuyển sang một cơ chế giám sát khác tùy hệ thống.

## 7. Tiến trình mồ côi và tiến trình zombie

Hai khái niệm này thường gặp trong mô hình tiến trình kiểu Unix/POSIX, nhưng không phải tên gọi phổ quát cho mọi hệ điều hành.

### 7.1. Tiến trình mồ côi (orphan process)

Một tiến trình mồ côi là tiến trình con còn sống trong khi tiến trình cha ban đầu đã kết thúc. Trên hệ thống có cơ chế nhận nuôi tiến trình, OS chuyển quan hệ cha hiện tại sang một tiến trình hệ thống phù hợp, thường là tiến trình khởi tạo hoặc một tiến trình nhận nuôi được cấu hình.

~~~mermaid
flowchart TD
    I["Tiến trình hệ thống / reaper"]
    P["Cha ban đầu"]
    C["Tiến trình con còn chạy"]
    P --> C
    P -.->|"kết thúc"| X["Cha không còn tồn tại"]
    C -->|"được nhận nuôi theo chính sách OS"| I
~~~

Việc được nhận nuôi không nhất thiết làm con kết thúc. Tiến trình con có thể tiếp tục công việc của nó và sau này kết thúc bình thường hoặc do lỗi. Cơ chế cụ thể và tên tiến trình nhận nuôi tùy hệ điều hành/cấu hình.

### 7.2. Tiến trình zombie

Trong mô hình Unix/POSIX, tiến trình con có thể đã kết thúc nhưng vẫn còn một bản ghi tối thiểu trong bảng tiến trình để cha có thể thu nhận trạng thái kết thúc. Trạng thái này thường được gọi là **zombie**. Zombie **không còn thực thi lệnh**, không phải một tiến trình đang chạy bị treo; nó chỉ còn thông tin cần thiết cho việc thu nhận kết quả.

Khi cha gọi thao tác chờ phù hợp (thường được gọi là wait/reap trong mô hình này), OS trả trạng thái kết thúc và giải phóng bản ghi zombie. Nếu cha không thu nhận trạng thái, bản ghi có thể tồn tại cho đến khi cha kết thúc hoặc một cơ chế khác xử lý.

~~~mermaid
stateDiagram-v2
    [*] --> Running: tiến trình con đang chạy
    Running --> Exited: con kết thúc
    Exited --> Zombie: còn giữ trạng thái chờ cha thu nhận
    Zombie --> Reaped: cha hoặc cơ chế nhận nuôi thu nhận trạng thái
    Reaped --> [*]
~~~

### 7.3. Phân biệt orphan và zombie

| Đặc điểm | Orphan | Zombie |
| --- | --- | --- |
| Tiến trình còn thực thi? | Có, nếu chưa tự kết thúc. | Không. |
| Điều gì đã xảy ra với cha ban đầu? | Đã kết thúc trước con. | Có thể còn sống nhưng chưa thu nhận trạng thái con; cũng có thể có biến thể xử lý khác. |
| Còn bản ghi trong hệ thống? | Có, vì tiến trình con còn sống. | Có bản ghi tối thiểu chờ thu nhận trạng thái. |
| Cách xử lý khái quát | Hệ thống gán cha mới theo chính sách. | Cha hoặc tiến trình nhận nuôi thu nhận trạng thái kết thúc. |

**Orphan là tiến trình còn sống mất cha ban đầu; zombie là tiến trình đã kết thúc nhưng trạng thái chưa được thu nhận.** Không nên dùng hai từ này thay thế cho nhau.

## 8. PID namespace và định danh trong container

Trong môi trường có **PID namespace**, cùng một tiến trình có thể được nhìn thấy bằng các PID khác nhau từ những namespace lồng nhau. Một container có thể thấy tiến trình của nó với PID nhỏ, trong khi hệ thống host thấy tiến trình ấy bằng PID khác.

Ví dụ khái niệm:

| Góc nhìn | PID quan sát |
| --- | ---: |
| Bên trong namespace của container | 1 |
| Namespace cha/host | 24860 |

Điều này không có nghĩa có hai tiến trình riêng biệt. Đó có thể là cùng một thực thể được ánh xạ vào hai phạm vi định danh khác nhau. Trong một PID namespace, PID 1 thường có vai trò đặc biệt đối với việc nhận nuôi và thu nhận trạng thái các tiến trình con trong namespace ấy.

Vì vậy, khi đối chiếu PID từ log trong container với công cụ quan sát trên host, cần biết **PID thuộc namespace nào**. Không nên gửi một PID nhìn thấy bên trong container cho công cụ quản lý host mà không xác định đúng phạm vi.

Container cũng có thể dùng cgroup hoặc cơ chế khác để giới hạn và theo dõi tài nguyên. PID namespace giải quyết phạm vi hiển thị/định danh tiến trình; cgroup và cơ chế tương tự giải quyết những chính sách nhóm tài nguyên. Chúng thường được kết hợp nhưng không phải một khái niệm.

## 9. Quan hệ cha-con và quyền sở hữu không giống nhau

Tiến trình cha là quan hệ tạo tiến trình trong mô hình OS. Nó không tự động có nghĩa cha:

- Sở hữu mọi tài nguyên mà con sử dụng.
- Có quyền đặc biệt để đọc bộ nhớ hoặc điều khiển con.
- Phải tồn tại lâu hơn con.
- Luôn chịu trách nhiệm dọn dẹp mọi tác dụng phụ do con tạo ra.
- Có thể kết thúc con theo cùng một cơ chế trên mọi nền tảng.

Quyền điều khiển phụ thuộc danh tính, đặc quyền, handle, chính sách OS và cơ chế quản lý nhóm. Ví dụ, một supervisor có thể quản lý tiến trình dù nó không phải tiến trình cha ban đầu; ngược lại, một tiến trình cha có thể mất quyền thao tác sau khi quyền hoặc bối cảnh bảo vệ thay đổi.

Tương tự, biến môi trường, thư mục làm việc, handle mở sẵn và một số thuộc tính có thể được kế thừa khi tạo tiến trình, nhưng danh sách và quy tắc kế thừa phụ thuộc hệ điều hành cũng như cách tạo. **Kế thừa tài nguyên là chính sách riêng, không suy ra chỉ từ quan hệ cha-con.**

## 10. Ví dụ: một ứng dụng tạo các tiến trình xử lý

Giả sử một ứng dụng quản lý tài liệu có tiến trình chính điều phối các công việc:

~~~text
Document Manager (PID 700)
├── Preview Worker (PID 715)
├── Index Worker (PID 716)
│   └── Helper Tool (PID 730)
└── Sync Worker (PID 717)
~~~

Ứng dụng chính có thể tạo ba worker cho việc tạo bản xem trước, lập chỉ mục và đồng bộ. Worker lập chỉ mục tiếp tục gọi một công cụ phụ trợ để xử lý định dạng đặc biệt. Khi quan sát cây:

- Nếu CPU cao ở PID 730, có thể cần kiểm tra công cụ phụ trợ và công việc mà nó xử lý.
- Nếu PID 716 kết thúc, cần xác định PID 730 còn sống hay đã kết thúc theo chính sách của OS/ứng dụng.
- Nếu PID 700 dừng, không thể mặc định các worker đều dừng theo; phải xem cơ chế quản lý tiến trình và chính sách shutdown.
- Nếu PID 715 và PID 717 vẫn hoạt động, giao diện chính biến mất chưa chắc mọi công việc nền đã dừng.

Ứng dụng có thể thiết kế worker như tiến trình độc lập để cách ly lỗi, hoặc dùng thread/task trong một tiến trình để giảm chi phí. Lựa chọn phụ thuộc mức cô lập, chia sẻ dữ liệu, khả năng phục hồi và tài nguyên.

## 11. Quan sát và chẩn đoán cây tiến trình

Khi một tiến trình lạ xuất hiện hoặc tiến trình con không kết thúc như mong đợi, nên thu thập các thông tin:

| Thông tin | Ý nghĩa |
| --- | --- |
| PID và phạm vi namespace | Định danh tiến trình trong góc nhìn nào. |
| PPID | Quan hệ cha hiện tại theo thông tin OS cung cấp. |
| Tên/đường dẫn tạo tác | Chương trình hoặc ảnh thực thi được dùng, nếu có thể truy xuất. |
| Thời điểm tạo | Giúp phân biệt tiến trình mới nhận lại PID cũ. |
| Trạng thái | Đang chạy, chờ, kết thúc chờ thu nhận hoặc trạng thái nền tảng tương ứng. |
| Người dùng/định danh bảo mật | Chủ thể chạy tiến trình và bối cảnh quyền. |
| Luồng và tài nguyên | Số luồng, CPU, bộ nhớ, I/O và các handle nếu công cụ hỗ trợ. |
| Nhóm quản lý | Session, job, cgroup, container hoặc supervisor liên quan. |

### Một quy trình kiểm tra

1. Xác định PID và namespace của PID đang quan sát.
2. Đối chiếu thời điểm tạo và tên/đường dẫn thực thi để tránh nhầm PID đã được tái sử dụng.
3. Xem PPID và lần ngược cây tiến trình đến tiến trình gốc hoặc supervisor.
4. Kiểm tra trạng thái tiến trình cha và con, đặc biệt khi một bên đã kết thúc.
5. Xác định tiến trình có thuộc một nhóm quản lý hoặc container hay không.
6. Nếu tiến trình con đã kết thúc nhưng còn bản ghi, kiểm tra cơ chế thu nhận trạng thái của OS.
7. Chỉ gửi yêu cầu điều khiển sau khi đã xác minh đúng thực thể và quyền thao tác.

Không nên kết luận một tiến trình là đáng ngờ chỉ vì nó có tên lạ hoặc PPID khác dự kiến. Phần mềm hợp lệ có thể tạo helper process, và một tiến trình có thể được nhận nuôi sau khi cha ban đầu kết thúc. Cần kết hợp đường dẫn tạo tác, chữ ký/nguồn cài đặt, quyền, thời điểm tạo và hành vi thực tế.

## 12. Những nhầm lẫn thường gặp

**“PID là định danh duy nhất mãi mãi.”** Không. PID có thể được tái sử dụng sau khi tiến trình kết thúc và có phạm vi namespace riêng.

**“Tên tiến trình giống nhau nghĩa là cùng một tiến trình.”** Không. Nhiều phiên chạy có thể cùng tên nhưng PID, thời điểm tạo và trạng thái khác nhau.

**“PPID luôn là tiến trình đã tạo ra nó ban đầu.”** Không nhất thiết. Khi cha kết thúc, OS có thể gán con cho tiến trình nhận nuôi; PPID hiện tại có thể thay đổi theo chính sách.

**“Cha kết thúc thì mọi con đều bị kết thúc.”** Không phải quy tắc chung. Có hệ thống cho con tiếp tục; có cơ chế nhóm hoặc supervisor áp dụng chính sách dừng riêng.

**“Orphan và zombie đều là tiến trình bị treo.”** Không. Orphan còn sống nhưng cha ban đầu đã kết thúc; zombie đã kết thúc và chỉ còn trạng thái chờ thu nhận trong mô hình POSIX.

**“PID 1 luôn có cùng ý nghĩa trên mọi OS.”** Không. Vai trò đặc biệt của PID 1 thường gắn với các hệ thống có PID namespace hoặc mô hình kiểu Unix; không phải khái niệm phổ quát.

**“Một tiến trình con luôn được tạo với toàn bộ tài nguyên của cha.”** Không. Cơ chế kế thừa phụ thuộc OS và tùy chọn tạo; một số tài nguyên có thể được chia sẻ, sao chép, đóng hoặc không kế thừa.

**“Có PID nghĩa là có process.”** Không phải mọi runtime đều dùng mô hình tiến trình của OS. Firmware bare-metal có thể chỉ có vòng lặp chính, ngắt và task nội bộ mà không có PID.

## 13. Tình huống tự kiểm tra

**Tình huống A — PID được cấp lại.** Một tiến trình có PID 5100 kết thúc. Sau đó công cụ quan sát thấy PID 5100 đang chạy một chương trình khác. Có phải tiến trình cũ đã tự đổi tên? **Không nhất thiết.** PID có thể đã được cấp lại cho thực thể mới; cần kiểm tra thời điểm tạo và định danh khác.

**Tình huống B — Cha kết thúc trước con.** Tiến trình cha đóng nhưng một tiến trình con vẫn hoạt động. Điều này có bất khả thi không? **Không.** Tùy OS, con có thể tiếp tục và được nhận nuôi bởi tiến trình hệ thống hoặc cơ chế phù hợp.

**Tình huống C — Tiến trình con đã thoát.** Công cụ kiểu Unix vẫn hiển thị một bản ghi zombie. Nó có còn tiêu thụ CPU như tiến trình đang chạy không? **Không.** Nó không còn thực thi lệnh; bản ghi còn lại để trạng thái kết thúc được thu nhận.

**Tình huống D — Hai PID khác nhau trong container và host.** Có thể chúng cùng đại diện một tiến trình không? **Có.** PID namespace cho phép cùng một thực thể có định danh khác nhau ở các phạm vi quan sát lồng nhau.

**Tình huống E — Supervisor quản lý tiến trình.** Supervisor không phải cha ban đầu nhưng vẫn khởi động lại dịch vụ khi tiến trình kết thúc. Có mâu thuẫn không? **Không.** Quan hệ giám sát/quản lý không đồng nhất với quan hệ cha-con.

**Tình huống F — Firmware nhúng.** Một vòng lặp điều khiển chạy liên tục trên vi điều khiển nhưng không có PID. Có thể nói nó không có runtime? **Không.** Runtime trong phạm vi module rộng hơn PID/process; chương trình vẫn có thể có mã khởi động, thư viện, ngắt và cơ chế thực thi mà không có mô hình tiến trình OS.

## 14. Ghi nhớ

**PID** định danh một tiến trình trong phạm vi do hệ điều hành quy định; nó có thể được tái sử dụng và có thể khác nhau giữa các PID namespace. **PPID** mô tả quan hệ cha hiện tại theo nền tảng. Khi các tiến trình tạo ra tiến trình con, quan hệ đó hình thành cây giúp theo dõi nguồn gốc và cấu trúc thực thi.

Hãy phân biệt tiến trình với chương trình, luồng và tác vụ; phân biệt quan hệ cha-con với quyền sở hữu hoặc nhóm quản lý; và chỉ dùng các khái niệm orphan/zombie trong đúng mô hình hệ điều hành hỗ trợ chúng. Các khái niệm này giúp hiểu cách hệ điều hành quản lý phần mềm đang chạy, đồng thời vẫn giữ được phạm vi rộng của runtime: chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
