# Không gian địa chỉ riêng và các tài nguyên thuộc tiến trình

Một tiến trình có thể chạy cùng lúc với nhiều tiến trình khác trên một máy. Mỗi tiến trình cần một môi trường thực thi đủ độc lập để mã của nó đọc và ghi đúng dữ liệu của mình, sử dụng tài nguyên được cấp và không tùy ý làm hỏng trạng thái của tiến trình khác. Hệ điều hành và phần cứng thường phối hợp bằng **không gian địa chỉ ảo riêng**, các bảng quản lý tài nguyên và cơ chế bảo vệ.

Bài học thuộc chương **Tiến trình** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là mô hình tiến trình trong các hệ thống có quản lý tiến trình; các hệ thống nhúng, máy ảo, host hoặc môi trường bare-metal có thể tổ chức tương đương theo cách khác.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích không gian địa chỉ ảo riêng của tiến trình và phân biệt nó với bộ nhớ vật lý.
2. Mô tả các vùng thường gặp trong không gian địa chỉ và cách hệ thống ánh xạ, bảo vệ chúng.
3. Giải thích vai trò của cơ chế dịch địa chỉ, quyền trang nhớ và chia sẻ bộ nhớ.
4. Phân loại tài nguyên thuộc tiến trình, tài nguyên thuộc luồng và tài nguyên do hệ thống quản lý.
5. Phân biệt quyền sở hữu, tham chiếu, kế thừa và chia sẻ tài nguyên giữa các tiến trình.
6. Giải thích điều gì được thu hồi khi tiến trình kết thúc và điều gì có thể tồn tại bên ngoài tiến trình.
7. Đọc sơ đồ tiến trình và tài nguyên để phân tích lỗi, rò rỉ tài nguyên và rủi ro cách ly.

## 1. Tiến trình và không gian thực thi của nó

**Tiến trình** (*process*) là một thực thể thực thi được hệ thống quản lý. Trong hệ điều hành đa nhiệm thông dụng, tiến trình thường bao gồm ảnh chương trình, không gian địa chỉ, một hoặc nhiều luồng thực thi, cùng trạng thái và tài nguyên được gắn với tiến trình.

Tiến trình không chỉ là mã máy. Để chạy được, nó cần trạng thái điều khiển như định danh, trạng thái lập lịch, thông tin bảo vệ, ánh xạ bộ nhớ, các đối tượng tài nguyên và những quan hệ với tiến trình khác.

Một mô hình khái niệm:

```mermaid
flowchart TB
    P["Tiến trình"]
    P --> A["Không gian địa chỉ ảo"]
    P --> T["Một hoặc nhiều luồng"]
    P --> R["Bảng tham chiếu tài nguyên"]
    P --> C["Trạng thái điều khiển và bảo vệ"]
    A --> A1["Mã, dữ liệu, heap, stack, vùng ánh xạ"]
    T --> T1["Thanh ghi, stack và trạng thái từng luồng"]
    R --> R1["Tệp, socket, pipe, IPC, handle"]
    C --> C1["PID, credentials, trạng thái, giới hạn"]
```

Sơ đồ chỉ ra các nhóm trạng thái thường cần xem xét, không phải cấu trúc dữ liệu bắt buộc của mọi hệ điều hành. Có nền tảng tích hợp bảng tài nguyên vào cấu trúc kernel riêng; có môi trường không dùng PID hoặc không có khái niệm tiến trình theo cùng nghĩa.

### 1.1. Tiến trình khác chương trình

**Chương trình** là tạo tác hoặc mô tả có thể được thực thi, chẳng hạn một tệp nhị phân, script hoặc mô-đun. **Tiến trình** là một lần thực thi được quản lý của chương trình trong một môi trường cụ thể.

Cùng một tệp chương trình có thể được khởi chạy nhiều lần, tạo ra nhiều tiến trình với trạng thái, không gian địa chỉ và tài nguyên riêng. Mỗi tiến trình có thể nhận tham số, cấu hình, danh tính bảo mật và thời điểm khởi chạy khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Chương trình | Tạo tác có thể được chạy. | Tệp thực thi của công cụ xử lý dữ liệu. |
| Tiến trình | Một lần thực thi do hệ thống quản lý. | Hai lần chạy công cụ với hai bộ tham số. |
| Luồng | Đơn vị thực thi được lập lịch bên trong tiến trình hoặc runtime. | Các luồng đọc dữ liệu và tạo báo cáo trong cùng tiến trình. |
| Công việc | Đơn vị nghiệp vụ hoặc tác vụ cần hoàn tất. | Một yêu cầu tạo báo cáo có thể được xử lý bởi một hay nhiều luồng. |

Một tiến trình có thể tồn tại dù không có luồng đang chạy CPU tại thời điểm quan sát; nó có thể đang chờ sự kiện hoặc tài nguyên. Ngược lại, một tiến trình có nhiều luồng nhưng vẫn dùng chung phần lớn không gian địa chỉ và tài nguyên tiến trình.

## 2. Không gian địa chỉ ảo riêng là gì?

**Không gian địa chỉ** (*address space*) là tập hợp các địa chỉ mà một ngữ cảnh thực thi có thể tham chiếu theo quy tắc của hệ thống. Trên hệ thống có bộ nhớ ảo, tiến trình thường nhìn thấy một **không gian địa chỉ ảo** (*virtual address space*) riêng.

Khi mã trong tiến trình đọc hoặc ghi một địa chỉ ảo, phần cứng quản lý bộ nhớ và hệ điều hành phối hợp xác định vùng bộ nhớ tương ứng, kiểm tra quyền truy cập và xử lý các trường hợp trang chưa sẵn sàng hoặc không hợp lệ.

Hai tiến trình có thể dùng cùng một giá trị địa chỉ ảo, ví dụ `0x400000`, nhưng địa chỉ đó có thể ánh xạ tới các trang vật lý khác nhau. Vì vậy, một con trỏ trong tiến trình A không mặc nhiên là con trỏ hợp lệ trong tiến trình B.

### 2.1. Không gian địa chỉ không phải RAM riêng được chia sẵn

Từ “riêng” nói về **không gian tên địa chỉ và quyền truy cập**, không có nghĩa mỗi tiến trình được cấp một dải RAM vật lý tách biệt và cố định. Các trang ảo có thể:

- Ánh xạ tới các khung trang vật lý khác nhau.
- Cùng ánh xạ tới một trang vật lý khi có chia sẻ hợp lệ.
- Chưa có trang vật lý tương ứng cho đến khi được truy cập.
- Được đưa ra vùng lưu trữ phụ hoặc tái tạo từ tệp theo cơ chế của hệ thống.
- Bị thu hồi hoặc ánh xạ lại trong quá trình tiến trình chạy.

Không gian địa chỉ là một mô hình mà tiến trình sử dụng; hệ thống bộ nhớ quyết định cách mô hình đó liên hệ với RAM và các nguồn lưu trữ khác.

### 2.2. Sơ đồ hai tiến trình

```mermaid
flowchart TB
    subgraph PA["Không gian địa chỉ ảo của tiến trình A"]
        A1["0x400000: mã A"]
        A2["0x600000: dữ liệu A"]
        A3["0x7FFF0000: stack A"]
    end
    subgraph PB["Không gian địa chỉ ảo của tiến trình B"]
        B1["0x400000: mã B"]
        B2["0x600000: dữ liệu B"]
        B3["0x7FFF0000: stack B"]
    end
    A1 --> M1["Trang vật lý X"]
    A2 --> M2["Trang vật lý Y"]
    B1 --> M3["Trang vật lý Z"]
    B2 --> M4["Trang vật lý W"]
    A3 --> M5["Trang vật lý V"]
    B3 --> M6["Trang vật lý U"]
```

Các địa chỉ ảo trong hai tiến trình có thể giống nhau nhưng nội dung và ánh xạ khác nhau. Những con số trong sơ đồ là ví dụ minh họa, không phải địa chỉ chuẩn của nền tảng nào.

## 3. Những vùng thường gặp trong không gian địa chỉ

Bố cục thực tế phụ thuộc kiến trúc, hệ điều hành, định dạng chương trình, runtime và cấu hình. Một hình dung phổ biến gồm các vùng sau:

| Vùng | Chứa gì? | Đặc điểm |
| --- | --- | --- |
| Mã chương trình (*text/code*) | Chỉ thị máy của chương trình và có thể một phần thư viện. | Thường được ánh xạ chỉ đọc và thực thi. |
| Dữ liệu khởi tạo (*initialized data*) | Biến toàn cục hoặc dữ liệu có giá trị ban đầu. | Thường có quyền đọc/ghi. |
| Dữ liệu chưa khởi tạo (*BSS-like region*) | Vùng cần có giá trị khởi tạo mặc định theo quy ước. | Có thể không chiếm dung lượng tương ứng trong tệp nhị phân. |
| Heap | Bộ nhớ cấp phát động trong quá trình chạy. | Có thể tăng/giảm theo cơ chế cấp phát và giới hạn. |
| Stack của luồng | Khung gọi hàm, biến cục bộ, trạng thái gọi. | Mỗi luồng thường có stack riêng. |
| Vùng thư viện được ánh xạ | Mã và dữ liệu của thư viện dùng chung. | Có thể chia sẻ trang mã giữa các tiến trình. |
| Vùng ánh xạ tệp | Nội dung tệp hoặc vùng dữ liệu được ánh xạ. | Có thể dùng để chia sẻ dữ liệu hoặc truy cập tệp hiệu quả. |
| Vùng chia sẻ/IPC | Bộ nhớ được nhiều tiến trình cùng ánh xạ. | Cần giao thức đồng bộ và quyền phù hợp. |
| Vùng bảo vệ/guard | Vùng không được phép truy cập hoặc dùng để phát hiện vượt giới hạn. | Có thể giúp phát hiện stack overflow hoặc truy cập sai. |

Không phải hệ thống nào cũng đặt heap và stack theo cùng hướng hoặc ở cùng vị trí. Một số hệ thống dùng nhiều vùng heap, nhiều stack, vùng TLS, vùng runtime, vùng ánh xạ thiết bị hoặc các vùng đặc thù khác.

### 3.1. Mã và dữ liệu có quyền khác nhau

Một trang chứa mã thường cần quyền đọc và thực thi nhưng không cần ghi. Dữ liệu cần đọc/ghi thường không cần thực thi. Việc tách quyền như vậy giúp giảm nguy cơ dữ liệu bị diễn giải thành mã chạy được.

Các cơ chế như **NX** (*No-eXecute*), **DEP** (*Data Execution Prevention*) và chính sách **W^X** (một vùng không đồng thời có quyền ghi và thực thi) có thể được dùng để hạn chế một số kiểu khai thác. Khả năng và cách áp dụng tùy kiến trúc, hệ điều hành và cấu hình.

### 3.2. Stack và heap có vòng đời khác nhau

Stack thường gắn với luồng và khung gọi hàm; vùng stack được dùng lại khi hàm trả về hoặc luồng kết thúc theo quy tắc runtime. Heap thường được quản lý bởi bộ cấp phát và có thể tồn tại qua nhiều lời gọi hàm, thậm chí được chia sẻ giữa các luồng trong cùng tiến trình.

Không nên suy ra mọi biến cục bộ đều nằm trên stack hoặc mọi đối tượng cấp phát động đều nằm trực tiếp trong một heap duy nhất. Compiler, runtime và bộ cấp phát có thể tối ưu hoặc quản lý bộ nhớ theo cách khác, nhưng mô hình stack/heap vẫn hữu ích để phân tích quyền sở hữu và vòng đời.

## 4. Cơ chế bảo vệ không gian địa chỉ

Không gian địa chỉ riêng giúp cách ly tiến trình khi được hỗ trợ bởi phần cứng và hệ thống quản lý bộ nhớ.

### 4.1. Dịch địa chỉ

Trên CPU có MMU, địa chỉ ảo được dịch qua cấu trúc bảng trang hoặc cơ chế tương đương. TLB thường lưu các kết quả dịch gần đây để giảm chi phí tra cứu. Nếu một địa chỉ không có ánh xạ hoặc quyền không cho phép thao tác, CPU có thể phát sinh ngoại lệ để hệ điều hành xử lý.

```mermaid
flowchart LR
    A["Chỉ thị truy cập địa chỉ ảo"] --> B["MMU / cơ chế dịch địa chỉ"]
    B --> C{"Ánh xạ và quyền hợp lệ?"}
    C -->|Có| D["Truy cập trang vật lý"]
    C -->|Chưa có trang| E["Page fault / xử lý trang"]
    C -->|Không có quyền| F["Lỗi bảo vệ bộ nhớ"]
    E --> G["Hệ điều hành kiểm tra và xử lý"]
    G --> D
```

Không phải mọi page fault đều là lỗi chương trình. Một trang có thể chưa được nạp từ tệp hoặc chưa được cấp phát vật lý; hệ điều hành có thể xử lý rồi cho phép lệnh tiếp tục. Nếu địa chỉ hoặc quyền thực sự sai, hệ thống có thể báo lỗi và chấm dứt tiến trình.

### 4.2. Bảng trang và quyền

Thông tin ánh xạ thường ghi nhận trang ảo nào tương ứng với khung trang nào và các quyền liên quan. Tùy kiến trúc, quyền có thể gồm đọc, ghi, thực thi, quyền người dùng/đặc quyền và thuộc tính bộ nhớ khác.

Khi chuyển sang tiến trình khác, hệ thống phải đảm bảo CPU sử dụng ngữ cảnh dịch địa chỉ đúng. Một cơ chế như thay đổi bảng trang hoặc định danh không gian địa chỉ giúp tránh việc tiến trình mới truy cập nhầm ánh xạ của tiến trình cũ.

### 4.3. Ranh giới bảo vệ và giới hạn của nó

Cách ly không gian địa chỉ ngăn tiến trình bình thường tùy tiện đọc/ghi bộ nhớ riêng của tiến trình khác. Tuy nhiên, nó không phải lời bảo đảm tuyệt đối rằng mọi dữ liệu đều bí mật hoặc không thể bị tác động:

- Các tiến trình có thể chủ động chia sẻ vùng nhớ hoặc đối tượng IPC.
- Kernel, hypervisor hoặc thiết bị có quyền đặc biệt có thể truy cập nhiều vùng hơn.
- Lỗi trong kernel, driver hoặc cấu hình bảo vệ có thể phá vỡ cách ly.
- Kênh phụ phần cứng có thể làm lộ thông tin dù quyền truy cập kiến trúc vẫn được kiểm soát.
- Tiến trình cùng quyền người dùng có thể có những cách tương tác hoặc quan sát khác tùy chính sách hệ thống.

Vì vậy, **không gian địa chỉ riêng là một lớp bảo vệ quan trọng**, không thay thế xác thực, phân quyền, mã hóa, sandbox hay các biện pháp an toàn khác.

## 5. Tài nguyên nào thuộc tiến trình?

Ngoài bộ nhớ, tiến trình thường có nhiều tài nguyên và trạng thái do hệ thống quản lý. Có thể phân nhóm như sau:

| Nhóm | Ví dụ | Cách quản lý thường gặp |
| --- | --- | --- |
| Định danh và điều khiển | PID hoặc process handle, trạng thái, quan hệ cha/con. | Kernel hoặc host quản lý. |
| Không gian địa chỉ | Ánh xạ mã, dữ liệu, heap, stack, thư viện, vùng chia sẻ. | Hệ thống bộ nhớ và runtime phối hợp. |
| Tài nguyên tệp | File descriptor, file handle, luồng I/O. | Bảng tham chiếu của tiến trình trỏ tới đối tượng hệ thống. |
| Giao tiếp | Socket, pipe, endpoint, message queue, shared memory. | Kernel, broker hoặc dịch vụ IPC quản lý. |
| Danh tính và quyền | User/group identity, credentials, token, capability. | Hệ thống bảo mật áp dụng. |
| Môi trường chạy | Tham số, biến môi trường, thư mục làm việc, cấu hình. | Được thiết lập khi khởi chạy và có thể thay đổi theo quy tắc. |
| Giới hạn và thống kê | Hạn mức bộ nhớ/CPU/tệp, mức tiêu thụ tài nguyên. | Kernel, host hoặc bộ điều phối theo dõi. |
| Trạng thái tín hiệu/sự kiện | Quy tắc xử lý tín hiệu, timer, event subscription. | Phụ thuộc hệ điều hành và mô hình runtime. |

Không phải tất cả các đối tượng này đều được tiến trình **sở hữu tuyệt đối**. Nhiều khi tiến trình chỉ giữ một handle hoặc descriptor trỏ tới đối tượng do kernel hay dịch vụ khác quản lý. Từ “tài nguyên thuộc tiến trình” trong bài có nghĩa là tài nguyên được gắn với hoặc được tiến trình tham chiếu trong phạm vi vòng đời của nó.

### 5.1. Tài nguyên thuộc tiến trình và tài nguyên thuộc luồng

Một tiến trình có thể chứa nhiều luồng. Các luồng thường chia sẻ không gian địa chỉ và phần lớn tài nguyên tiến trình, nhưng mỗi luồng cần trạng thái thực thi riêng.

| Thường gắn với tiến trình | Thường gắn với từng luồng |
| --- | --- |
| Không gian địa chỉ và các ánh xạ. | Bộ đếm lệnh và tập thanh ghi khi luồng được lưu trạng thái. |
| Bảng file descriptor/handle chung của tiến trình trong nhiều hệ thống. | Stack của luồng. |
| Credentials hoặc token ở phạm vi tiến trình/nhóm bảo mật theo nền tảng. | Trạng thái lập lịch và mức ưu tiên có thể có riêng. |
| Thư mục làm việc và môi trường ban đầu. | Thread-local storage (TLS). |
| Các tài nguyên IPC được mở hoặc tham chiếu. | Trạng thái chờ, đồng bộ và thông tin luồng. |

Ranh giới cụ thể có thể khác nhau. Một số hệ điều hành cho phép một số thuộc tính thay đổi theo luồng; runtime có thể có tác vụ người dùng được quản lý mà không tương ứng một-một với luồng kernel.

### 5.2. Vì sao phân biệt quan trọng?

Nếu một luồng bị kết thúc, stack và trạng thái riêng của luồng đó có thể được thu hồi, nhưng không gian địa chỉ và socket của tiến trình vẫn có thể còn được các luồng khác sử dụng. Nếu tiến trình kết thúc, hệ thống thường thu hồi bảng tham chiếu và tài nguyên gắn với tiến trình, nhưng đối tượng được chia sẻ hoặc tài nguyên bên ngoài có thể vẫn tồn tại.

Không nên đóng một socket dùng chung chỉ vì một luồng kết thúc nếu các luồng khác còn cần nó. Ngược lại, nếu tiến trình không còn luồng nào nhưng vẫn giữ tài nguyên mở do lỗi quản lý, vòng đời tiến trình và vòng đời tài nguyên có thể không trùng nhau trong một số runtime hoặc host.

## 6. Handle, descriptor và đối tượng hệ thống

Một tiến trình thường không trực tiếp sở hữu phần cứng hoặc cấu trúc kernel. Nó sử dụng **định danh tham chiếu** như file descriptor, handle hoặc capability để yêu cầu hệ thống thao tác trên đối tượng.

### 6.1. Mô hình descriptor

Ví dụ trên một hệ thống dùng descriptor:

```mermaid
flowchart LR
    P["Tiến trình A"] --> T["Bảng descriptor của A"]
    T --> D0["fd 0"]
    T --> D1["fd 1"]
    T --> D2["fd 2"]
    D0 --> O1["Đối tượng luồng vào"]
    D1 --> O2["Đối tượng luồng ra"]
    D2 --> O3["Đối tượng tệp hoặc socket"]
    O1 --> K["Kernel quản lý đối tượng"]
    O2 --> K
    O3 --> K
```

Descriptor là số hoặc token dùng để tra cứu trong bảng của tiến trình. Bản thân số descriptor không phải nội dung tệp và cũng không phải địa chỉ bộ nhớ của đối tượng kernel.

Trên hệ thống khác, handle có thể là giá trị opaque, capability hoặc một tham chiếu theo quy ước API. Không nên giả định mọi nền tảng đều có bảng descriptor giống POSIX.

### 6.2. Sao chép descriptor và chia sẻ trạng thái

Khi một descriptor được nhân bản hoặc kế thừa, hai descriptor có thể tham chiếu cùng một đối tượng mở bên dưới. Khi đó, một số trạng thái như vị trí đọc/ghi có thể được chia sẻ, tùy cơ chế.

Ví dụ khái niệm:

```text
Tiến trình cha: fd 4 ──┐
                      ├──> cùng một open-file description
Tiến trình con: fd 7 ─┘       (có thể dùng chung offset/trạng thái)
```

Điều này khác với việc mở cùng một đường dẫn hai lần độc lập. Hai lần mở riêng có thể tạo hai đối tượng mở với vị trí đọc/ghi riêng, dù cùng trỏ tới một tệp lưu trữ.

### 6.3. Quyền sở hữu và thời gian sống của đối tượng

Một đối tượng hệ thống có thể được giữ sống khi còn tham chiếu hợp lệ. Tiến trình đóng descriptor có thể chỉ làm giảm số tham chiếu; đối tượng thực sự được giải phóng khi không còn tham chiếu hoặc khi điều kiện hệ thống khác đã thỏa mãn.

Điều này giải thích vì sao:
- Đóng một handle không nhất thiết xóa tệp.
- Xóa tên tệp không nhất thiết làm dữ liệu đang mở biến mất ngay.
- Một vùng shared memory có thể còn tồn tại sau khi một tiến trình rời khỏi nó, nếu chính sách hệ thống cho phép.
- Socket đóng ở một đầu có thể làm đầu bên kia quan sát được trạng thái kết nối, nhưng không hoàn tác dữ liệu đã gửi.

Chi tiết vòng đời phụ thuộc loại đối tượng và hệ điều hành. Khi thiết kế phần mềm, nên ghi rõ ai tạo, ai giữ tham chiếu, ai đóng và ai chịu trách nhiệm dọn dẹp.

## 7. Chia sẻ tài nguyên giữa các tiến trình

Không gian địa chỉ riêng không cấm chia sẻ. Các tiến trình có thể trao đổi dữ liệu bằng những cơ chế được hệ thống cung cấp.

### 7.1. Chia sẻ bộ nhớ

**Shared memory** cho phép nhiều tiến trình ánh xạ cùng một vùng dữ liệu vào các không gian địa chỉ của chúng. Mỗi tiến trình có thể thấy vùng đó ở địa chỉ ảo khác nhau nhưng cùng tham chiếu tới nội dung vật lý hoặc đối tượng bộ nhớ chung.

```mermaid
flowchart TB
    A["Không gian địa chỉ A"] --> M["Vùng shared memory"]
    B["Không gian địa chỉ B"] --> M
    M --> P["Đối tượng bộ nhớ chung"]
```

Chia sẻ bộ nhớ nhanh vì dữ liệu không nhất thiết phải được sao chép qua thông điệp cho mỗi lần trao đổi. Đổi lại, các tiến trình cần giao thức đồng bộ để tránh đọc dữ liệu đang được ghi dở hoặc ghi đè trạng thái của nhau.

Các công cụ phối hợp có thể gồm mutex liên tiến trình, semaphore, futex, event hoặc giao thức khóa riêng. Cơ chế cụ thể và khả năng dùng giữa các tiến trình phụ thuộc nền tảng.

### 7.2. IPC dạng thông điệp

Các tiến trình cũng có thể giao tiếp bằng pipe, socket, message queue, RPC hoặc cơ chế gửi thông điệp của host. Mô hình này thường tạo ranh giới rõ hơn: bên gửi gửi dữ liệu, bên nhận nhận thông điệp và cập nhật trạng thái riêng.

| Cơ chế | Đặc điểm | Lưu ý |
| --- | --- | --- |
| Pipe | Luồng byte giữa các đầu giao tiếp. | Cần quy ước định dạng và ranh giới thông điệp nếu ứng dụng cần. |
| Socket | Giao tiếp cục bộ hoặc qua mạng. | Có thể phát sinh độ trễ, lỗi kết nối, timeout và dữ liệu một phần. |
| Message queue | Thông điệp được lưu trong hàng đợi theo chính sách. | Cần xác định thứ tự, độ bền và hành vi khi hàng đợi đầy. |
| Shared memory | Nhiều tiến trình truy cập cùng vùng dữ liệu. | Cần đồng bộ và quy ước layout/phiên bản. |
| RPC | Gọi dịch vụ từ xa hoặc qua broker bằng giao diện yêu cầu/phản hồi. | Timeout không chứng minh thao tác phía nhận chưa xảy ra. |

### 7.3. Chia sẻ không có nghĩa cùng quyền

Hệ thống có thể cho phép hai tiến trình ánh xạ cùng trang nhưng với quyền khác nhau, chẳng hạn một bên đọc/ghi và bên kia chỉ đọc. Quyền truy cập có thể được giới hạn bởi credentials, ACL, capability hoặc chính sách sandbox.

Khi chia sẻ, phải xác định:
- Ai tạo đối tượng và ai có quyền mở?
- Ai được đọc, ai được ghi?
- Ai đồng bộ và ai chịu trách nhiệm khi một bên chết?
- Dữ liệu có còn tồn tại sau khi tiến trình tạo đối tượng kết thúc không?
- Cách xác định phiên bản và tính nhất quán của dữ liệu?

## 8. Kế thừa tài nguyên khi tạo tiến trình

Một tiến trình mới có thể nhận một số trạng thái từ tiến trình cha hoặc từ môi trường tạo nó. Điều này thường được gọi là **kế thừa** (*inheritance*) hoặc truyền tài nguyên.

Các ví dụ:
- Tham số và biến môi trường được truyền khi khởi chạy.
- Thư mục làm việc ban đầu có thể được kế thừa.
- Một số descriptor hoặc handle có thể được giữ mở cho tiến trình con.
- Một số thuộc tính bảo mật, giới hạn và cấu hình có thể được kế thừa hoặc thiết lập lại.
- Không gian địa chỉ có thể được tạo mới, sao chép theo cơ chế copy-on-write hoặc thay bằng ảnh chương trình khác, tùy thao tác tạo tiến trình.

### 8.1. Sơ đồ cha và con

```mermaid
flowchart TB
    P["Tiến trình cha"]
    P --> E["Môi trường / tham số"]
    P --> H["Một số handle được phép kế thừa"]
    P --> C["Yêu cầu tạo tiến trình con"]
    C --> CH["Tiến trình con"]
    E --> CH
    H --> CH
    CH --> M["Không gian địa chỉ của con theo quy tắc tạo"]
```

Sơ đồ chỉ thể hiện khả năng truyền một số thuộc tính, không khẳng định con luôn nhận bản sao giống hệt mọi trạng thái của cha.

### 8.2. Copy-on-write

Một số hệ thống có thể dùng **copy-on-write (COW)** khi tạo tiến trình hoặc sao chép vùng bộ nhớ. Thay vì sao chép ngay toàn bộ trang, hệ thống cho phép hai không gian địa chỉ cùng tham chiếu trang chỉ đọc trong một thời gian. Khi một bên ghi, hệ thống tạo bản sao phù hợp rồi cập nhật ánh xạ để hai bên có dữ liệu độc lập.

```mermaid
flowchart TD
    A["Trước khi ghi: A và B cùng ánh xạ trang P"] --> B{"Tiến trình B ghi vào P?"}
    B -->|Không| C["Tiếp tục dùng chung trang P"]
    B -->|Có| D["Tạo bản sao P' cho B"]
    D --> E["A -> P; B -> P'"]
```

COW giúp giảm chi phí sao chép ban đầu, nhưng lần ghi đầu có thể phát sinh page fault và chi phí tạo bản sao. Đây là tối ưu triển khai, không phải cam kết rằng mọi thay đổi bộ nhớ của cha/con luôn độc lập ngay từ đầu trong mọi API.

### 8.3. Kế thừa handle cần có chính sách

Kế thừa mọi handle đang mở có thể làm tiến trình con giữ tài nguyên lâu hơn dự kiến hoặc vô tình nhận quyền không cần thiết. Nhiều hệ thống cung cấp cờ không kế thừa hoặc cơ chế đóng khi thực thi ảnh mới. Thiết kế an toàn nên chỉ truyền các tài nguyên cần thiết và đóng những tham chiếu còn lại.

Ví dụ, tiến trình cha tạo một tiến trình con để xử lý dữ liệu. Nếu descriptor ghi log không cần thiết vẫn được kế thừa, log có thể không đóng khi cha kết thúc vì con còn giữ tham chiếu. Một pipe có đầu ghi bị con giữ ngoài ý muốn cũng có thể khiến bên đọc không bao giờ nhận được dấu hiệu kết thúc luồng.

## 9. Thu hồi tài nguyên khi tiến trình kết thúc

Khi tiến trình kết thúc, hệ thống thường thu hồi tài nguyên gắn riêng với tiến trình và các luồng của nó. Tuy nhiên, cần phân biệt **tài nguyên nội bộ**, **tham chiếu tới đối tượng hệ thống** và **tác động bên ngoài**.

| Khi tiến trình kết thúc | Hành vi thường gặp | Điều không nên giả định |
| --- | --- | --- |
| Không gian địa chỉ | Ánh xạ riêng được gỡ và trang không còn được giữ nếu không có tham chiếu khác. | Mọi trang vật lý lập tức bị xóa hoặc không còn được chia sẻ. |
| Stack và trạng thái luồng | Trạng thái luồng của tiến trình được thu hồi. | Mọi tác vụ bên ngoài đã được tiến trình khởi chạy cũng tự kết thúc. |
| Descriptor/handle | Các tham chiếu thuộc tiến trình thường được đóng/giải phóng theo quy tắc. | Tệp, thiết bị, socket ở phía xa hoặc đối tượng được chia sẻ đều bị xóa. |
| Bộ nhớ chia sẻ | Mapping của tiến trình được gỡ. | Đối tượng shared memory luôn bị hủy nếu tiến trình tạo nó kết thúc. |
| Tệp đã tạo | Descriptor đóng; dữ liệu đã ghi có thể vẫn tồn tại. | Nội dung tệp được hoàn tác. |
| Yêu cầu mạng/IPC đã gửi | Tiến trình không còn nhận phản hồi. | Bên nhận chắc chắn chưa xử lý yêu cầu. |
| Tác vụ ở dịch vụ ngoài | Phụ thuộc bên ngoài quyết định. | Tác vụ tự hủy cùng tiến trình gửi yêu cầu. |

### 9.1. Bộ nhớ được thu hồi không đồng nghĩa tác động được hoàn tác

Giả sử tiến trình gửi lệnh thanh toán tới một dịch vụ từ xa rồi bị chấm dứt trước khi nhận phản hồi. Khi tiến trình chết, hệ điều hành thu hồi không gian địa chỉ và đóng socket của nó theo cơ chế nền tảng. Nhưng dịch vụ từ xa có thể đã nhận và xử lý yêu cầu.

Vì vậy, **kết thúc tiến trình không đồng nghĩa giao dịch bên ngoài bị hủy**. Muốn thử lại an toàn cần có định danh yêu cầu, tra cứu trạng thái hoặc cơ chế xử lý lặp an toàn theo hợp đồng hệ thống.

### 9.2. Tham chiếu cuối cùng và vòng đời đối tượng

Một số đối tượng kernel hoặc IPC được quản lý theo số lượng tham chiếu. Khi một tiến trình đóng handle, đối tượng có thể còn sống vì tiến trình khác hoặc dịch vụ hệ thống vẫn giữ tham chiếu. Ngược lại, một đối tượng có thể được giải phóng khi tham chiếu cuối cùng biến mất, tùy loại đối tượng.

Đây là lý do nên tách ba khái niệm:
- **Vòng đời tiến trình:** thời gian thực thể tiến trình tồn tại.
- **Vòng đời tham chiếu:** thời gian tiến trình giữ một handle/descriptor.
- **Vòng đời đối tượng:** thời gian tài nguyên thực sự tồn tại trong hệ thống.

Ba khoảng thời gian này có liên quan nhưng không luôn trùng nhau.

## 10. Tài nguyên, giới hạn và rò rỉ

Tài nguyên thuộc tiến trình thường bị giới hạn để một chương trình không sử dụng vô hạn tài nguyên của máy hoặc của người dùng khác.

### 10.1. Các loại giới hạn

- **Bộ nhớ:** không gian địa chỉ, RAM cư trú, commit hoặc quota của host.
- **CPU:** thời gian xử lý, quota hoặc mức ưu tiên.
- **Tệp/handle:** số lượng descriptor đang mở hoặc đối tượng được giữ.
- **Tiến trình/luồng:** giới hạn số tiến trình con, luồng hoặc tác vụ.
- **I/O và mạng:** băng thông, số kết nối, tốc độ hoặc hạn mức dịch vụ.
- **IPC:** kích thước vùng chia sẻ, dung lượng hàng đợi, số lượng semaphore hoặc endpoint.

Tên và cách đo giới hạn phụ thuộc hệ thống. Ví dụ, “bộ nhớ của tiến trình” có thể được báo theo virtual size, resident set, private bytes hoặc giới hạn container; các số liệu này không đồng nghĩa.

### 10.2. Rò rỉ tài nguyên

**Rò rỉ tài nguyên** (*resource leak*) xảy ra khi một thành phần giữ tài nguyên lâu hơn cần thiết hoặc mất khả năng giải phóng tham chiếu mà nó đã tạo. Ví dụ:
- Mở tệp nhưng không đóng trong nhiều lần lặp.
- Tạo socket cho mỗi yêu cầu rồi không giải phóng.
- Tạo luồng hoặc tác vụ nhưng không thu hồi/đợi kết thúc theo hợp đồng.
- Giữ tham chiếu tới đối tượng lớn khiến bộ nhớ không thể được thu hồi.
- Kế thừa handle không cần thiết sang tiến trình con.
- Không giải phóng khóa hoặc vùng chia sẻ khi hoàn tất.

Rò rỉ có thể xảy ra trong một tiến trình sống lâu. Nếu tiến trình kết thúc, hệ điều hành thường thu hồi nhiều tài nguyên gắn với tiến trình, nhưng điều đó không thay thế việc quản lý vòng đời đúng trong khi chạy. Tài nguyên bên ngoài hoặc đối tượng có tham chiếu khác có thể vẫn còn.

### 10.3. Cách theo dõi

| Dấu hiệu | Câu hỏi chẩn đoán |
| --- | --- |
| Số handle tăng theo thời gian | Có mở mà không đóng? Có handle bị kế thừa? |
| Bộ nhớ riêng tăng liên tục | Có giữ tham chiếu, cache không giới hạn hoặc heap không được thu hồi? |
| Số luồng tăng không giảm | Có tạo luồng mới mà không tái sử dụng hoặc kết thúc? |
| Kết nối mạng không giảm | Có đường lỗi bỏ qua đóng kết nối? Có pool không giới hạn? |
| Tiến trình con còn tồn tại | Ai chịu trách nhiệm chờ, giám sát và thu hồi trạng thái con? |

Cần đo theo thời gian và tải thực tế. Một mức tăng bộ nhớ trong giai đoạn khởi động có thể là hành vi bình thường; chỉ từ một ảnh chụp không thể kết luận có rò rỉ.

## 11. Ví dụ: hai tiến trình xử lý cùng một dữ liệu

Giả sử một ứng dụng chia công việc thành tiến trình điều phối và tiến trình xử lý. Tiến trình điều phối đọc cấu hình, tạo công việc và gửi dữ liệu cho worker. Worker tính toán và trả kết quả.

### 11.1. Cách phân chia trạng thái

| Thành phần | Không gian địa chỉ | Tài nguyên | Trách nhiệm |
| --- | --- | --- | --- |
| Tiến trình điều phối | Mã điều phối, cấu hình, trạng thái phân phối công việc. | Socket/pipe tới worker, tệp log, hàng đợi. | Tạo việc, theo dõi, tổng hợp và xử lý worker mất kết nối. |
| Tiến trình worker | Mã xử lý, bộ nhớ tạm và dữ liệu công việc. | Tài nguyên I/O riêng, kết nối trả kết quả. | Xử lý phần việc và báo trạng thái. |
| Hệ điều hành/host | Cấu trúc ánh xạ và trạng thái kernel. | Bảng tiến trình, descriptor, quota và lịch CPU. | Cách ly bộ nhớ, cấp phát tài nguyên, điều phối. |
| Kho dữ liệu hoặc dịch vụ ngoài | Không gian quản lý riêng của dịch vụ. | Bản ghi bền vững, giao dịch, endpoint. | Lưu kết quả theo hợp đồng riêng. |

### 11.2. Đường dữ liệu và ranh giới chia sẻ

```mermaid
flowchart LR
    O["Tiến trình điều phối"] -->|Thông điệp công việc| W["Tiến trình worker"]
    W -->|Kết quả / lỗi| O
    O --> DB["Dịch vụ hoặc kho dữ liệu"]
    W --> DB
    O -.-> OS["OS / host quản lý tiến trình và tài nguyên"]
    W -.-> OS
```

Hai tiến trình có không gian địa chỉ riêng nhưng vẫn giao tiếp qua kênh được cấp. Nếu dùng shared memory thay vì gửi thông điệp, cần thêm vùng ánh xạ chung và giao thức đồng bộ. Nếu worker chết, điều phối phải xác định công việc đang ở trạng thái nào; không được mặc định dữ liệu worker đang giữ trong RAM đã được lưu bền vững.

### 11.3. Khi worker kết thúc bất ngờ

1. Hệ điều hành ghi nhận tiến trình worker kết thúc và thu hồi tài nguyên riêng theo quy tắc.
2. Tiến trình điều phối có thể quan sát trạng thái tiến trình, socket đóng hoặc thông điệp lỗi.
3. Điều phối đối chiếu định danh công việc và trạng thái đã lưu.
4. Nếu chưa biết chắc worker đã ghi kết quả hay chưa, hệ thống cần tra cứu hoặc xử lý lặp an toàn.
5. Một worker mới có thể được tạo để xử lý lại phần việc còn hợp lệ.

Ví dụ này cho thấy cách ly bộ nhớ hỗ trợ tính độc lập, còn giao thức tài nguyên và trạng thái công việc quyết định khả năng phục hồi.

## 12. Tiến trình và cách ly trong container hoặc máy ảo

Các khái niệm tiến trình vẫn hữu ích trong môi trường cô lập, nhưng phạm vi nhìn thấy và tài nguyên được chia sẻ có thể thay đổi.

### 12.1. Container

Container thường dựa trên cơ chế kernel để cô lập hoặc giới hạn một số góc nhìn và tài nguyên như PID, mount, mạng, người dùng, CPU và bộ nhớ. Tiến trình trong container vẫn là tiến trình được kernel máy chủ quản lý; container không nhất thiết có một kernel riêng.

Không gian địa chỉ của tiến trình vẫn được bảo vệ theo cơ chế bộ nhớ của kernel. Việc giới hạn tài nguyên có thể áp dụng ở nhóm tiến trình hoặc phạm vi container, không chỉ một PID.

### 12.2. Máy ảo

Trong máy ảo hệ thống, guest OS quản lý tiến trình và không gian địa chỉ bên trong máy khách. Hypervisor quản lý tài nguyên máy ảo và ánh xạ bộ nhớ của guest tới tài nguyên vật lý. Do đó có nhiều lớp cách ly:
- Không gian địa chỉ tiến trình trong guest.
- Không gian địa chỉ và bộ nhớ vật lý mà guest nhìn thấy.
- Cách hypervisor phân bổ và bảo vệ bộ nhớ giữa các máy ảo.

Không nên đánh đồng không gian địa chỉ tiến trình với ranh giới máy ảo. Chúng là các lớp trừu tượng khác nhau.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Mỗi tiến trình có một vùng RAM vật lý riêng.” | Mỗi tiến trình thường có không gian địa chỉ ảo riêng; các trang có thể dùng chung hoặc được nạp theo nhu cầu. |
| “Hai tiến trình cùng địa chỉ ảo thì cùng dữ liệu.” | Cùng số địa chỉ ảo có thể ánh xạ tới các trang vật lý khác nhau. |
| “Tiến trình là một luồng đang chạy.” | Tiến trình là thực thể quản lý; nó có thể chứa nhiều luồng hoặc đang chờ không chạy CPU. |
| “Mọi tài nguyên đều nằm trong không gian địa chỉ.” | Nhiều tài nguyên là đối tượng kernel, handle, socket hoặc trạng thái host nằm ngoài bộ nhớ người dùng. |
| “Tiến trình sở hữu hoàn toàn mọi handle nó có.” | Handle thường là tham chiếu tới đối tượng được kernel hoặc dịch vụ quản lý. |
| “Cha kết thúc thì mọi tài nguyên con nhận được đều bị xóa.” | Tài nguyên kế thừa có quy tắc riêng; đối tượng có thể còn tham chiếu ở nơi khác. |
| “Tiến trình chết thì giao dịch từ xa bị hoàn tác.” | Tác động bên ngoài có thể đã xảy ra và tồn tại sau khi tiến trình kết thúc. |
| “Không gian địa chỉ riêng bảo đảm bí mật tuyệt đối.” | Cách ly là một lớp bảo vệ; chia sẻ chủ động, lỗi kernel, cấu hình và kênh phụ vẫn cần xét. |
| “Tài nguyên được giải phóng ngay khi một handle đóng.” | Đối tượng có thể còn sống nếu có tham chiếu khác hoặc chính sách vòng đời riêng. |
| “Container là một tiến trình có kernel riêng.” | Container thường cô lập tiến trình trên cùng kernel của host; mức cô lập phụ thuộc cơ chế triển khai. |

## 14. Bài tập tự kiểm tra

### Bài 1. Cùng địa chỉ ảo

Hai tiến trình đều truy cập địa chỉ ảo `0x600000`. Hãy giải thích vì sao dữ liệu chúng đọc được có thể khác nhau và cơ chế nào giúp ngăn tiến trình A tùy ý ghi vào dữ liệu riêng của B.

**Gợi ý:** Mỗi tiến trình có ánh xạ địa chỉ riêng qua bảng trang hoặc cơ chế tương đương. Quyền trang và chế độ thực thi được kiểm tra khi truy cập. Cùng giá trị VA không có nghĩa cùng trang vật lý.

### Bài 2. Luồng kết thúc nhưng tiến trình còn sống

Một tiến trình có bốn luồng. Một luồng kết thúc trong khi ba luồng khác vẫn xử lý yêu cầu. Tài nguyên nào có thể được thu hồi, tài nguyên nào vẫn được chia sẻ?

**Gợi ý:** Stack và trạng thái riêng của luồng kết thúc có thể được thu hồi. Không gian địa chỉ, nhiều handle/descriptor và tài nguyên tiến trình vẫn còn nếu các luồng khác dùng. Chi tiết phụ thuộc hệ điều hành và runtime.

### Bài 3. Kế thừa descriptor

Tiến trình cha tạo tiến trình con. Cả hai cùng giữ tham chiếu tới một đối tượng tệp mở. Vì sao đóng descriptor ở cha chưa chắc làm đối tượng được giải phóng hoặc làm luồng dữ liệu kết thúc?

**Gợi ý:** Con có thể giữ một tham chiếu khác tới cùng đối tượng mở. Đối tượng được quản lý theo quy tắc tham chiếu; cần đóng tất cả tham chiếu thích hợp. Cùng một đối tượng mở còn có thể chia sẻ trạng thái như offset.

### Bài 4. Tiến trình chết sau khi gửi yêu cầu

Worker gửi yêu cầu cập nhật tới dịch vụ dữ liệu rồi bị chấm dứt trước khi nhận phản hồi. Điều gì có thể kết luận? Cần thiết kế gì để điều phối xử lý an toàn?

**Gợi ý:** Chỉ biết worker đã mất; không biết chắc yêu cầu chưa được xử lý. Cần định danh công việc, tra cứu trạng thái, idempotency hoặc quy trình bù trừ theo hợp đồng.

### Bài 5. Tài nguyên tăng liên tục

Một dịch vụ có số socket mở tăng theo số yêu cầu và không giảm khi tải giảm. Hãy liệt kê những vị trí cần kiểm tra và cách phân biệt pool có chủ đích với rò rỉ.

**Gợi ý:** Kiểm tra đường thành công/lỗi, timeout, hủy, đóng socket, giới hạn pool và số tham chiếu. Đo theo thời gian và tải; pool hợp lệ có giới hạn và chính sách tái sử dụng rõ ràng.

## Ghi nhớ

- **Tiến trình** là thực thể thực thi được hệ thống quản lý; chương trình, tiến trình, luồng và công việc là các khái niệm khác nhau.
- **Không gian địa chỉ ảo riêng** tạo góc nhìn địa chỉ và quyền truy cập độc lập; không có nghĩa tiến trình sở hữu một dải RAM vật lý riêng.
- Các vùng mã, dữ liệu, heap, stack, thư viện và ánh xạ có thể có quyền khác nhau; hệ thống bộ nhớ dịch địa chỉ và kiểm tra quyền.
- **Tài nguyên thuộc tiến trình** gồm trạng thái điều khiển, tham chiếu tệp, socket, IPC, danh tính, cấu hình và giới hạn; nhiều đối tượng thực tế do kernel hoặc host quản lý.
- Luồng thường chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình nhưng có thanh ghi, stack và trạng thái lập lịch riêng.
- Chia sẻ, kế thừa và đóng handle phải có quy tắc rõ; vòng đời tiến trình, tham chiếu và đối tượng hệ thống không nhất thiết trùng nhau.
- Kết thúc tiến trình thường thu hồi tài nguyên riêng nhưng không hoàn tác tác động đã gửi ra ngoài hoặc xóa mọi đối tượng còn tham chiếu.
- Cách ly bộ nhớ là một lớp bảo vệ quan trọng trong runtime phần mềm nói chung; nó cần kết hợp với quyền, giao thức chia sẻ và quản lý tài nguyên đúng.
