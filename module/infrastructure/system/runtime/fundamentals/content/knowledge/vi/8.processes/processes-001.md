# Tiến trình như một miền thực thi và quản lý tài nguyên

Một tệp chương trình nằm trên ổ đĩa chưa tự thực thi. Khi được khởi chạy, hệ điều hành tạo một môi trường để mã có thể chạy, giữ trạng thái, sử dụng bộ nhớ và truy cập những tài nguyên cần thiết. Môi trường đó thường được gọi là **tiến trình** (*process*). Hai lần khởi chạy cùng một tệp có thể tạo ra hai tiến trình độc lập, với bộ nhớ, định danh, quyền và vòng đời riêng. Một tiến trình cũng có thể chứa nhiều luồng thực thi cùng tham gia xử lý công việc.

Bài này thuộc chương **Tiến trình** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, *runtime* là các cơ chế hỗ trợ **chương trình và phần mềm nói chung trong quá trình thực thi**, không phải runtime riêng của một ngôn ngữ. Tiến trình là một khái niệm nền tảng của môi trường thực thi và hệ điều hành: nó giúp tổ chức việc thực thi, bảo vệ không gian bộ nhớ, cấp quyền truy cập, quản lý tài nguyên và theo dõi vòng đời chương trình.

Sau bài học, bạn có thể:

- Phân biệt **chương trình**, **tiến trình**, **luồng** và **tác vụ**.
- Giải thích vì sao tiến trình được xem là một miền thực thi và quản lý tài nguyên.
- Mô tả các thành phần thường gắn với tiến trình: không gian địa chỉ, luồng, định danh, quyền, tệp và handle.
- Hiểu cách hệ điều hành tạo, lập lịch, theo dõi và kết thúc tiến trình.
- Phân biệt cô lập tiến trình với VM/container, đồng thời hiểu giới hạn của ranh giới bảo vệ.
- Nhận diện cách các tiến trình trao đổi dữ liệu và những lỗi tài nguyên thường gặp.

## 1. Chương trình và tiến trình không phải cùng một thứ

**Chương trình** (*program*) thường là mã và dữ liệu được lưu dưới dạng tệp hoặc gói có thể được nạp/thực thi. Nó là nội dung mô tả hành vi cần thực hiện.

**Tiến trình** (*process*) là một thể hiện đang được hệ điều hành quản lý để thực hiện chương trình. Nó có định danh và trạng thái riêng; thường gắn với một không gian địa chỉ ảo, một hoặc nhiều luồng, ngữ cảnh bảo mật, thông tin kế toán tài nguyên và các tài nguyên mà nó đang sở hữu hoặc được phép sử dụng.

Có thể hình dung:

```text
Tệp chương trình trên đĩa
        │
        ├── Khởi chạy lần thứ nhất ──► Tiến trình A
        │
        └── Khởi chạy lần thứ hai  ──► Tiến trình B

Tiến trình A và B có thể chạy cùng một mã,
nhưng có định danh, bộ nhớ và trạng thái riêng.
```

Một tệp chương trình không nhất thiết tạo đúng một tiến trình. Tùy cách khởi chạy, cùng một chương trình có thể có nhiều bản chạy song song. Ngược lại, một tiến trình có thể nạp nhiều thư viện, mô-đun hoặc mã bổ sung trong suốt vòng đời của nó.

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Chương trình** | Nội dung mã/tài nguyên được lưu trữ hoặc đóng gói | Một dịch vụ xử lý ảnh đã được build thành tệp thực thi |
| **Tiến trình** | Thể hiện chương trình đang được hệ điều hành quản lý | Một instance của dịch vụ xử lý ảnh đang chạy |
| **Luồng** (*thread*) | Đơn vị thực thi có ngữ cảnh CPU riêng trong tiến trình hoặc mô hình tương đương | Luồng nhận yêu cầu, luồng xử lý ảnh, luồng ghi kết quả |
| **Tác vụ** (*task/job*) | Đơn vị công việc logic do ứng dụng hoặc runtime quản lý | Xử lý một ảnh, gửi một báo cáo, đồng bộ một nhóm dữ liệu |

Từ “chương trình đang chạy” trong giao tiếp hằng ngày thường được dùng thay cho “tiến trình”, nhưng khi phân tích kỹ thuật cần phân biệt nội dung mã với **thể hiện thực thi có trạng thái**.

## 2. Vì sao cần khái niệm tiến trình?

Nếu chỉ có mã máy thực thi trực tiếp mà không có một miền quản lý, hệ thống sẽ khó trả lời những câu hỏi cơ bản:

- Mã nào đang chạy và ai khởi chạy nó?
- Dữ liệu của chương trình nằm ở đâu, tiến trình khác có thể truy cập hay không?
- Tiến trình đang có quyền mở tệp, dùng mạng hoặc truy cập thiết bị nào?
- Nếu một chương trình lỗi, hệ thống cần dừng phần nào và bảo vệ phần còn lại ra sao?
- CPU và bộ nhớ được chia cho những chương trình đang hoạt động như thế nào?

**Tiến trình** tạo ra một đơn vị quản lý giúp hệ điều hành trả lời những câu hỏi đó. Nó không chỉ là “một chương trình đang chạy”, mà còn là một **ranh giới tổ chức trạng thái và tài nguyên**.

### 2.1. Tiến trình như miền thực thi

Một tiến trình thường có:

- **Ngữ cảnh thực thi:** các luồng, trạng thái và thông tin để tiếp tục chạy.
- **Không gian địa chỉ:** cách tiến trình nhìn thấy mã và dữ liệu trong bộ nhớ ảo.
- **Danh tính:** PID hoặc định danh tương ứng, quan hệ cha/con và thông tin quản trị.
- **Ngữ cảnh bảo mật:** người dùng, nhóm, quyền, token hoặc chính sách áp dụng.
- **Tài nguyên:** tệp đang mở, socket, handle, vùng nhớ chia sẻ và những tài nguyên khác.
- **Thông tin kế toán/giám sát:** thời gian CPU, bộ nhớ, trạng thái, mã kết thúc và giới hạn tài nguyên.

Đây là mô hình khái niệm. Cách tổ chức cấu trúc nội bộ và việc thành phần nào nằm trong kernel hay thư viện phụ thuộc hệ điều hành.

### 2.2. Tiến trình như miền quản lý tài nguyên

Hệ điều hành cần biết tài nguyên nào đang được sử dụng bởi tiến trình nào, để có thể:

1. Kiểm tra quyền trước khi cho phép truy cập.
2. Phân phối hoặc giới hạn CPU, bộ nhớ, số handle và những tài nguyên khác.
3. Ghi nhận mức tiêu thụ và hỗ trợ chẩn đoán.
4. Thu hồi tài nguyên khi tiến trình kết thúc theo quy tắc của hệ điều hành.
5. Ngăn lỗi của một tiến trình trực tiếp ghi đè tùy tiện không gian bộ nhớ riêng của tiến trình khác.

Điều này không có nghĩa mọi tài nguyên đều được sở hữu độc quyền. Nhiều tiến trình có thể cùng đọc một tệp, dùng chung một thư viện, kết nối tới cùng một dịch vụ hoặc truy cập một vùng nhớ chia sẻ được thiết kế có chủ đích.

## 3. Các thành phần thường gắn với một tiến trình

```mermaid
flowchart TB
    P["Tiến trình"]
    P --> A["Không gian địa chỉ ảo"]
    P --> T["Một hoặc nhiều luồng"]
    P --> I["Định danh và quan hệ tiến trình"]
    P --> S["Ngữ cảnh bảo mật"]
    P --> R["Tài nguyên / handle"]
    P --> M["Thông tin trạng thái và kế toán"]
    A --> AC["Mã, dữ liệu, heap, stack"]
    T --> TC["Ngữ cảnh CPU và trạng thái lập lịch"]
    R --> RC["Tệp, socket, pipe, thiết bị..."]
```

Sơ đồ cho thấy những nhóm thông tin thường được quản lý quanh một tiến trình. Nó không khẳng định mọi hệ điều hành đều lưu tất cả các thành phần ở một cấu trúc duy nhất.

### 3.1. Định danh tiến trình

Hệ điều hành thường cấp cho tiến trình một **Process ID (PID)** hoặc định danh tương đương. PID giúp công cụ quản trị, giám sát và các thành phần hệ thống tham chiếu tới tiến trình cụ thể.

Một số thông tin thường đi cùng định danh:

- Thời điểm tạo hoặc thông tin phiên bản tiến trình.
- Tiến trình cha hoặc quan hệ tạo ra tiến trình.
- Trạng thái hiện tại và mã kết thúc khi đã thoát.
- Người dùng, nhóm hoặc ngữ cảnh bảo mật.
- Thông tin tài nguyên và giới hạn được áp dụng.

PID có thể được tái sử dụng sau khi một tiến trình kết thúc. Vì vậy, trong hệ thống giám sát lâu dài, chỉ lưu một con số PID có thể không đủ để phân biệt hai lần chạy ở những thời điểm khác nhau; nên kết hợp thêm thời điểm tạo hoặc định danh ổn định do nền tảng cung cấp.

### 3.2. Không gian địa chỉ ảo

Mỗi tiến trình thường được cấp một **không gian địa chỉ ảo** (*virtual address space*). Đây là cách tiến trình nhìn thấy vùng nhớ của nó, không phải toàn bộ RAM vật lý mà nó sở hữu độc quyền.

Một mô hình thường gặp có những vùng logic:

| Vùng | Vai trò khái quát |
|---|---|
| **Mã chương trình** | Chứa chỉ lệnh có thể thực thi theo quyền được thiết lập |
| **Dữ liệu tĩnh** | Chứa dữ liệu tồn tại lâu dài theo vòng đời tiến trình |
| **Heap** | Vùng thường dùng cho cấp phát động |
| **Stack của luồng** | Lưu khung lời gọi và dữ liệu cục bộ của từng luồng |
| **Vùng ánh xạ** | Có thể ánh xạ thư viện, tệp, vùng nhớ chia sẻ hoặc tài nguyên khác |

Đây chỉ là cách mô tả khái niệm; thứ tự địa chỉ và bố cục thật phụ thuộc kiến trúc CPU, ABI, hệ điều hành và cơ chế bảo vệ bộ nhớ. Một tiến trình có nhiều luồng thường có **không gian địa chỉ chung**, nhưng mỗi luồng có ngăn xếp và ngữ cảnh thực thi riêng.

Không gian địa chỉ ảo hỗ trợ:

- Tách biệt cách các tiến trình nhìn thấy bộ nhớ.
- Bảo vệ quyền đọc/ghi/thực thi của từng vùng.
- Ánh xạ mã/thư viện và dữ liệu theo nhu cầu.
- Hỗ trợ bộ nhớ ảo, phân trang và các cơ chế quản lý bộ nhớ khác.

**Không gian địa chỉ riêng không đồng nghĩa bộ nhớ vật lý riêng.** Hệ điều hành và phần cứng có thể ánh xạ các địa chỉ ảo của nhiều tiến trình tới cùng một trang vật lý khi đó là mã hoặc dữ liệu được chia sẻ hợp lệ.

### 3.3. Luồng thực thi

Một tiến trình thường có ít nhất một luồng. Luồng là đơn vị thực thi mà bộ lập lịch của hệ điều hành hoặc runtime có thể điều phối. Các luồng trong cùng tiến trình thường chia sẻ:

- Mã chương trình và thư viện đã nạp.
- Heap và nhiều vùng dữ liệu toàn cục.
- Tài nguyên tiến trình như bảng handle hoặc cấu hình chung, theo quy tắc nền tảng.

Mỗi luồng thường có:

- Vị trí lệnh và các thanh ghi CPU được bảo toàn khi chuyển ngữ cảnh.
- Stack riêng.
- Trạng thái lập lịch và thông tin đồng bộ riêng.
- Dữ liệu cục bộ theo luồng nếu mô hình hỗ trợ.

Vì chia sẻ nhiều dữ liệu, luồng trong cùng tiến trình giao tiếp thuận tiện hơn nhưng cũng có nguy cơ **tranh chấp dữ liệu**, race condition và deadlock. Nếu một luồng làm hỏng dữ liệu dùng chung, các luồng khác có thể bị ảnh hưởng.

### 3.4. Tài nguyên và handle

Tiến trình có thể nắm các tham chiếu tới tài nguyên hệ thống:

| Tài nguyên | Mục đích | Lưu ý về vòng đời |
|---|---|---|
| **Tệp đang mở** | Đọc/ghi dữ liệu | Cần đóng hoặc để hệ điều hành thu hồi khi tiến trình kết thúc |
| **Socket** | Giao tiếp qua mạng | Đầu bên kia có thể phát hiện kết nối đóng hoặc hết hạn |
| **Pipe / kênh liên tiến trình** | Truyền dữ liệu giữa các thành phần | Cần quản lý đầu đọc/ghi và điều kiện kết thúc |
| **Handle thiết bị** | Truy cập thiết bị hoặc đối tượng hệ thống | Phụ thuộc quyền và driver |
| **Vùng nhớ chia sẻ** | Trao đổi dữ liệu trực tiếp giữa các tiến trình | Cần giao thức đồng bộ và quyền truy cập |
| **Khóa hoặc đối tượng đồng bộ** | Điều phối truy cập dữ liệu chung | Có thể làm tiến trình khác chờ nếu không được nhả đúng |
| **Bộ định thời/tài nguyên kernel khác** | Thực hiện hoạt động nền | Cần hủy hoặc thu hồi theo hợp đồng API |

Tên gọi và cách quản lý handle khác nhau giữa các hệ điều hành. Có nền tảng dùng file descriptor, có nền tảng dùng handle đối tượng; không nên giả định mọi tài nguyên đều được biểu diễn bằng cùng một loại số nguyên.

## 4. Tiến trình và hệ điều hành: ai làm gì?

**Hệ điều hành** chịu trách nhiệm tạo và quản lý tiến trình ở mức hệ thống: cấp định danh, thiết lập không gian địa chỉ, quản lý luồng, lập lịch, áp dụng quyền và theo dõi tài nguyên. Ứng dụng và runtime sử dụng những dịch vụ này thông qua API phù hợp.

### 4.1. Vai trò của kernel

Kernel thường tham gia:

- Tạo và kết thúc tiến trình/luồng theo yêu cầu hợp lệ.
- Quản lý cấu trúc trạng thái và thông tin lập lịch.
- Bảo vệ không gian địa chỉ và kiểm soát quyền truy cập.
- Xử lý lời gọi hệ thống liên quan đến tệp, mạng, thiết bị và bộ nhớ.
- Lập lịch các luồng có thể chạy lên CPU.
- Ghi nhận mã kết thúc và thu hồi tài nguyên thuộc quyền quản lý của kernel.

Một số dịch vụ hỗ trợ nằm trong thư viện hệ thống hoặc thành phần user-space, nên không phải mọi thao tác mà lập trình viên gọi đều đi vào kernel. Tuy nhiên, ranh giới bảo vệ và những tài nguyên cốt lõi thường được kernel kiểm soát.

### 4.2. Vai trò của runtime ứng dụng

Runtime ứng dụng có thể cung cấp:

- Cấu trúc quản lý bộ nhớ và đối tượng.
- Bộ lập lịch tác vụ hoặc luồng do runtime quản lý.
- Cơ chế xử lý lỗi và dọn dẹp.
- Thư viện hỗ trợ nhập/xuất, đồng bộ, thời gian và dữ liệu.
- Cơ chế nạp mô-đun, kiểm tra hoặc tối ưu mã lúc chạy.

Runtime thường hoạt động **bên trong tiến trình** hoặc phối hợp với tiến trình. Nó không phải một tiến trình riêng trong mọi kiến trúc. Một ứng dụng có thể có runtime rất mỏng, dùng nhiều dịch vụ trực tiếp của hệ điều hành; ứng dụng khác có thể dùng runtime phong phú để quản lý phần lớn hoạt động.

### 4.3. Vai trò của ứng dụng

Ứng dụng quyết định logic nghiệp vụ: cần làm gì, dữ liệu nào có ý nghĩa, khi nào mở/đóng tài nguyên, khi nào thử lại và điều gì được xem là hoàn tất. Hệ điều hành cung cấp cơ chế, runtime cung cấp hỗ trợ thực thi, nhưng **tính đúng đắn nghiệp vụ vẫn cần được thiết kế ở tầng ứng dụng**.

| Vấn đề | Hệ điều hành | Runtime ứng dụng | Mã ứng dụng |
|---|---|---|---|
| Tạo tiến trình | Cung cấp cơ chế và định danh | Có thể yêu cầu tạo tiến trình qua API | Quyết định cần tiến trình phụ hay không |
| Lập lịch CPU | Lập lịch luồng hệ thống | Có thể điều phối tác vụ/fiber riêng | Xác định đơn vị công việc và mức đồng thời |
| Bộ nhớ | Quản lý không gian địa chỉ và trang nhớ | Cấp phát/thu hồi đối tượng theo mô hình | Quyết định dữ liệu cần giữ và thời gian sống |
| Tài nguyên | Kiểm soát quyền và đối tượng hệ thống | Cung cấp wrapper/pool/dọn dẹp | Quyết định mở, chia sẻ, đóng và xử lý lỗi |
| Kết thúc | Thu hồi trạng thái hệ thống theo quy tắc | Có thể chạy mã dọn dẹp runtime | Hoàn tất giao dịch, lưu trạng thái và trả kết quả |

## 5. Vòng đời cơ bản của một tiến trình

Một tiến trình thường trải qua các giai đoạn từ khi được tạo đến khi kết thúc. Tên trạng thái cụ thể khác nhau giữa hệ điều hành, nhưng mô hình sau giúp hình dung:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Khởi tạo hoàn tất
    Ready --> Running: Được cấp CPU
    Running --> Ready: Bị lấy CPU / nhường lượt
    Running --> Waiting: Chờ I/O hoặc sự kiện
    Waiting --> Ready: Điều kiện chờ được đáp ứng
    Running --> Terminated: Thoát / bị kết thúc
    Ready --> Terminated: Bị kết thúc trước khi chạy tiếp
    Waiting --> Terminated: Bị kết thúc khi đang chờ
    Terminated --> [*]
```

Đây là sơ đồ rút gọn, không biểu diễn mọi trạng thái đặc thù như stopped, suspended, zombie hoặc các pha nội bộ khác.

### 5.1. Tạo tiến trình

Khi có yêu cầu khởi chạy, hệ điều hành và bộ nạp có thể:

1. Kiểm tra quyền và định dạng chương trình.
2. Tạo cấu trúc quản lý và định danh tiến trình.
3. Thiết lập không gian địa chỉ và nạp/ánh xạ mã, dữ liệu cần thiết.
4. Thiết lập luồng ban đầu và ngữ cảnh khởi chạy.
5. Thiết lập môi trường, tham số, quyền và tài nguyên ban đầu.
6. Đưa luồng vào hàng đợi sẵn sàng để được lập lịch.

Thứ tự chi tiết phụ thuộc nền tảng. Việc tạo tiến trình cũng có thể bắt đầu từ một tiến trình cha, dịch vụ hệ thống, trình quản lý phiên hoặc cơ chế khởi chạy khác.

### 5.2. Ready, Running và Waiting

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Ready/Runnable** | Có thể chạy nhưng đang chờ được cấp CPU | Luồng sẵn sàng xử lý yêu cầu nhưng CPU đang phục vụ luồng khác |
| **Running** | Đang được CPU thực thi tại thời điểm quan sát | Luồng đang tính toán hoặc xử lý dữ liệu |
| **Waiting/Blocked** | Chưa thể tiến tiếp vì đang chờ một điều kiện | Chờ dữ liệu mạng, tệp, khóa hoặc sự kiện |

Một tiến trình có thể được xem là đang hoạt động dù không có luồng nào đang chạy CPU tại đúng thời điểm quan sát. Nếu các luồng đều chờ I/O, tiến trình vẫn tồn tại và giữ tài nguyên.

### 5.3. Kết thúc tiến trình

Tiến trình có thể kết thúc bình thường sau khi hoàn tất, hoặc bị chấm dứt do lỗi, yêu cầu quản trị, giới hạn tài nguyên hay sự cố hệ thống.

Khi kết thúc:

- Luồng không còn được lập lịch thực thi.
- Hệ điều hành thu hồi phần lớn tài nguyên thuộc quyền quản lý của tiến trình.
- Tệp, socket và handle được đóng/giải phóng theo hợp đồng của nền tảng.
- Mã kết thúc và một số thông tin có thể được giữ tạm để tiến trình cha hoặc công cụ quản trị thu thập.
- Trạng thái còn lại có thể được dọn khi quan hệ theo dõi kết thúc.

Không nên trông chờ mọi mã dọn dẹp ứng dụng đều chạy khi tiến trình bị cưỡng chế kết thúc hoặc hệ thống mất điện. Tính nhất quán của dữ liệu cần có thiết kế riêng.

## 6. Tiến trình cha, tiến trình con và quan hệ quản lý

Nhiều hệ điều hành hỗ trợ quan hệ **cha/con** giữa các tiến trình. Một tiến trình có thể yêu cầu tạo tiến trình khác để tách công việc, chạy công cụ phụ hoặc tổ chức dịch vụ.

```mermaid
flowchart TD
    P["Tiến trình cha: bộ điều phối"]
    P --> C1["Tiến trình con A: xử lý tệp"]
    P --> C2["Tiến trình con B: nén dữ liệu"]
    P --> C3["Tiến trình con C: gửi báo cáo"]
```

Quan hệ cha/con có thể giúp:

- Theo dõi và thu thập trạng thái kết thúc của tiến trình con.
- Tổ chức công việc thành những đơn vị độc lập.
- Thiết lập hoặc truyền một số cấu hình, môi trường và tài nguyên ban đầu.
- Quản lý vòng đời nhóm tiến trình trong những nền tảng hỗ trợ.

### 6.1. Tiến trình cha không nhất thiết luôn sống lâu hơn con

Tùy hệ điều hành, nếu tiến trình cha kết thúc trước, tiến trình con có thể được chuyển cho một tiến trình quản lý khác, tiếp tục chạy độc lập hoặc chịu chính sách kết thúc theo nhóm. Không có quy tắc phổ quát rằng **cha chết thì mọi con tự động chết**.

Ứng dụng cần thiết kế rõ:

- Ai chịu trách nhiệm giám sát tiến trình con?
- Ai thu thập mã kết thúc và lỗi?
- Nếu cha dừng, con cần tiếp tục, dừng theo hay được chuyển giao?
- Tài nguyên và kênh giao tiếp giữa cha/con được đóng khi nào?

### 6.2. Tiến trình mồ côi và trạng thái chờ thu thập

Một số hệ Unix-like có khái niệm **orphan process** cho tiến trình không còn cha ban đầu và **zombie process** cho tiến trình con đã kết thúc nhưng thông tin kết thúc chưa được cha thu thập. Đây là chi tiết của mô hình hệ điều hành cụ thể, không phải trạng thái bắt buộc ở mọi nền tảng.

Zombie không còn thực thi mã như một tiến trình đang hoạt động; nó giữ lại một phần thông tin kết thúc để tiến trình cha có thể nhận. Việc không thu thập thông tin này có thể làm tích lũy mục trạng thái trong bảng tiến trình.

## 7. Tiến trình và luồng: miền tài nguyên chung, dòng thực thi riêng

Tiến trình thường là **miền quản lý và bảo vệ tài nguyên**; luồng là **đơn vị thực thi** bên trong miền đó. Đây là cách phân biệt hữu ích khi phân tích hiệu năng và lỗi.

| Khía cạnh | Tiến trình | Luồng trong tiến trình |
|---|---|---|
| Không gian địa chỉ | Thường có không gian địa chỉ riêng | Thường dùng chung không gian địa chỉ với luồng cùng tiến trình |
| Mã và thư viện | Có các vùng mã/thư viện đã nạp | Cùng truy cập mã và thư viện của tiến trình |
| Stack và ngữ cảnh CPU | Quản lý miền chứa các luồng | Mỗi luồng có stack/ngữ cảnh thực thi riêng |
| Tài nguyên hệ thống | Sở hữu hoặc tham chiếu các handle/tài nguyên | Thường sử dụng tài nguyên chung của tiến trình và có thể có tài nguyên riêng theo OS |
| Giao tiếp | Thường cần IPC hoặc cơ chế chia sẻ được thiết lập | Có thể trao đổi qua dữ liệu chung, cần đồng bộ |
| Lỗi bộ nhớ | Không gian riêng hỗ trợ giới hạn ảnh hưởng giữa tiến trình | Lỗi ghi dữ liệu chung có thể làm nhiều luồng trong tiến trình bị ảnh hưởng |
| Chi phí tạo/chuyển | Thường cần thiết lập miền quản lý mới | Thường nhẹ hơn tiến trình mới, nhưng vẫn có chi phí |

Các đặc điểm trên là mô hình thường gặp. Có những hệ thống dùng luồng do runtime quản lý, hoặc ánh xạ luồng người dùng sang luồng hệ điều hành theo nhiều cách.

### 7.1. Một tiến trình nhiều luồng

```mermaid
flowchart TB
    P["Tiến trình dịch vụ"]
    P --> A["Không gian địa chỉ chung"]
    P --> T1["Luồng nhận yêu cầu"]
    P --> T2["Luồng xử lý"]
    P --> T3["Luồng ghi kết quả"]
    A --> D["Heap / dữ liệu dùng chung / thư viện"]
    T1 --> D
    T2 --> D
    T3 --> D
```

Ví dụ một dịch vụ có một luồng nhận yêu cầu, nhiều luồng xử lý và một luồng ghi kết quả. Các luồng có thể phối hợp qua hàng đợi, khóa, sự kiện hoặc cấu trúc đồng bộ. Nếu một luồng giữ khóa quá lâu, các luồng khác có thể chờ; nếu một luồng ghi sai vùng nhớ dùng chung, nhiều luồng có thể gặp lỗi.

### 7.2. Nhiều tiến trình

Một hệ thống cũng có thể tách công việc thành nhiều tiến trình:

```text
Tiến trình điều phối
    ├── Tiến trình API
    ├── Tiến trình xử lý nền
    └── Tiến trình chuyển đổi dữ liệu
```

Các tiến trình thường có không gian địa chỉ tách biệt, giúp giảm một số loại ảnh hưởng trực tiếp giữa chúng. Đổi lại, giao tiếp cần cơ chế IPC, dữ liệu có thể phải sao chép hoặc đồng bộ, và việc triển khai/giám sát có thêm chi phí.

## 8. Tiến trình như một ranh giới bảo vệ

Không gian địa chỉ riêng và quyền truy cập của tiến trình giúp hệ điều hành ngăn mã ở tiến trình này tự do đọc/ghi vùng nhớ riêng của tiến trình khác. Nếu một tiến trình truy cập địa chỉ không hợp lệ, hệ điều hành/phần cứng có thể chặn và báo lỗi thay vì cho phép ghi tùy ý vào mọi vùng nhớ.

### 8.1. Cô lập bộ nhớ

```text
Không gian địa chỉ tiến trình A
    mã A | heap A | stack A | thư viện A

Không gian địa chỉ tiến trình B
    mã B | heap B | stack B | thư viện B

Kernel quản lý ánh xạ và quyền truy cập giữa các miền.
```

Hai tiến trình có thể cùng nạp một thư viện hoặc cùng ánh xạ một vùng nhớ chia sẻ có chủ đích. Trong trường hợp đó, hệ thống thiết lập ánh xạ và quyền tương ứng. Việc chia sẻ phải được thiết kế rõ, không xảy ra chỉ vì hai tiến trình có cùng tên chương trình.

### 8.2. Cô lập bảo mật

Tiến trình thường chạy trong một **ngữ cảnh bảo mật** xác định danh tính và quyền của nó. Tùy nền tảng, ngữ cảnh này có thể gồm:

- Người dùng và nhóm.
- Token, quyền hoặc capability.
- Quyền đọc/ghi/thực thi trên tệp.
- Quyền sử dụng socket, thiết bị và dịch vụ hệ thống.
- Chính sách sandbox, kiểm soát truy cập hoặc giới hạn bổ sung.

Hai tiến trình cùng chạy một executable có thể có quyền khác nhau nếu được khởi chạy bằng danh tính hoặc chính sách khác nhau. Ngược lại, hai tiến trình cùng một người dùng vẫn có thể có mức cô lập hạn chế nếu được cấp quyền rộng hoặc cùng truy cập tài nguyên dùng chung.

### 8.3. Tiến trình không phải sandbox hoàn chỉnh

Ranh giới tiến trình giúp bảo vệ bộ nhớ và kiểm soát truy cập, nhưng không tự bảo đảm an toàn tuyệt đối. Các tiến trình có thể chia sẻ kernel, hệ thống tệp, mạng và dịch vụ nền. Lỗ hổng kernel, quyền quá rộng, tài nguyên dùng chung cấu hình sai hoặc dữ liệu không được xác thực vẫn có thể gây ảnh hưởng chéo.

Khi cần cô lập mạnh hơn, hệ thống có thể kết hợp:

- Quyền người dùng tối thiểu và chính sách kiểm soát truy cập.
- Namespaces, cgroups, sandbox hoặc cơ chế giới hạn hệ điều hành.
- VM với kernel khách riêng.
- Ranh giới mạng và lưu trữ.
- Giám sát, cập nhật và kiểm soát mã được nạp.

Không nên đồng nhất **process isolation**, **container isolation** và **VM isolation**. Chúng tạo ra những ranh giới khác nhau và có thể được xếp chồng.

## 9. Tiến trình sử dụng và chia sẻ tài nguyên như thế nào?

### 9.1. Bộ nhớ

Tiến trình thường có không gian địa chỉ riêng, nhưng bộ nhớ vật lý được hệ điều hành phân phối theo nhu cầu và chính sách. Khi cần bộ nhớ, runtime hoặc thư viện cấp phát có thể yêu cầu thêm vùng địa chỉ; kernel quản lý ánh xạ trang và các điều kiện hệ thống.

Các tình huống thường gặp:

- **Thiếu bộ nhớ:** cấp phát thất bại hoặc hệ điều hành can thiệp theo chính sách.
- **Rò rỉ bộ nhớ:** tiến trình giữ dữ liệu không còn cần thiết.
- **Tăng bộ nhớ đỉnh:** nhiều dữ liệu/tác vụ cùng tồn tại.
- **Chia sẻ có chủ đích:** ánh xạ vùng nhớ giữa tiến trình hoặc dùng cơ chế chia sẻ trang.

Một tiến trình có mức dùng RAM cao không nhất thiết đang có lỗi; cần so sánh với workload, cache, bộ nhớ chia sẻ, bộ nhớ ảo và giới hạn được áp dụng.

### 9.2. CPU

Hệ điều hành lập lịch các luồng có thể chạy trên CPU. Tiến trình có nhiều luồng runnable có thể tận dụng nhiều CPU logic, nhưng còn phụ thuộc số CPU, giới hạn tài nguyên, mức ưu tiên và tải của hệ thống.

Tiến trình có thể có CPU thấp vì:

- Đang chờ I/O hoặc khóa.
- Không có công việc trong hàng đợi.
- Các luồng bị đình chỉ hoặc chưa được cấp CPU.
- Bị giới hạn CPU theo chính sách.

CPU cao có thể đến từ tính toán nặng, vòng lặp lỗi, xử lý quá nhiều dữ liệu hoặc tranh chấp đồng bộ. Cần xem cả mức sử dụng theo tiến trình và theo luồng.

### 9.3. Tệp, mạng và thiết bị

Một tiến trình có thể mở nhiều tệp, tạo socket, dùng thiết bị hoặc truy cập dịch vụ bên ngoài. Hệ điều hành kiểm soát các thao tác theo quyền và giới hạn. Các tài nguyên này có thể tồn tại lâu hơn một thao tác đơn lẻ, nên ứng dụng cần quản lý vòng đời rõ ràng.

Ví dụ, một dịch vụ mở kết nối cơ sở dữ liệu và giữ trong pool. Nếu số kết nối không có giới hạn, nhiều tiến trình có thể cùng tạo quá nhiều kết nối, khiến cơ sở dữ liệu hết khả năng phục vụ. Vấn đề này liên quan cả quản lý tài nguyên của tiến trình và chính sách ở tầng ứng dụng.

### 9.4. Giới hạn tài nguyên

Hệ điều hành hoặc nền tảng có thể áp dụng giới hạn như:

- CPU hoặc thời gian xử lý.
- Bộ nhớ.
- Số tiến trình/luồng.
- Số tệp hoặc handle đang mở.
- Dung lượng tệp, I/O hoặc các tài nguyên khác.

Các giới hạn có thể áp dụng trực tiếp cho tiến trình, cho người dùng, nhóm tiến trình, container, VM hoặc toàn máy. Cần xác định đúng tầng giới hạn trước khi tăng tài nguyên hoặc tối ưu ứng dụng.

## 10. Giao tiếp giữa các tiến trình

Do không gian địa chỉ thường được tách biệt, hai tiến trình không thể tùy ý đọc/ghi biến của nhau như hai luồng trong cùng một tiến trình. Chúng cần **giao tiếp liên tiến trình** (*Inter-Process Communication — IPC*).

| Cơ chế IPC | Ý tưởng | Tình huống sử dụng |
|---|---|---|
| **Pipe** | Truyền luồng dữ liệu theo một hướng hoặc hai hướng tùy loại | Kết nối đầu ra của tiến trình này với đầu vào tiến trình khác |
| **Message queue** | Gửi/nhận thông điệp qua hàng đợi | Tách bên gửi và bên nhận theo thời gian |
| **Socket** | Giao tiếp qua endpoint cục bộ hoặc mạng | Client/server, dịch vụ độc lập |
| **Shared memory** | Nhiều tiến trình cùng ánh xạ vùng nhớ | Trao đổi lượng dữ liệu lớn với chi phí sao chép thấp hơn trong một số trường hợp |
| **Signal/event** | Thông báo sự kiện hoặc yêu cầu điều khiển | Báo dừng, đánh thức hoặc báo tình trạng |
| **File/storage** | Trao đổi qua dữ liệu được ghi vào nơi lưu trữ | Giao tiếp bền vững hoặc trao đổi theo lô |

Mỗi cơ chế có đặc điểm về độ trễ, độ bền, thứ tự, bảo mật và đồng bộ. Chọn IPC cần cân nhắc cả cách xử lý khi bên gửi hoặc bên nhận kết thúc đột ngột.

### 10.1. Shared memory cần đồng bộ

Vùng nhớ chia sẻ giúp nhiều tiến trình truy cập cùng dữ liệu, nhưng cũng làm phát sinh nguy cơ race condition. Nếu hai tiến trình cùng cập nhật một cấu trúc mà không có giao thức đồng bộ, dữ liệu có thể bị ghi đè hoặc ở trạng thái không nhất quán.

Cần thiết kế:

- Ai có quyền ghi và ai chỉ đọc?
- Cấu trúc dữ liệu được cập nhật nguyên tử ra sao?
- Khóa/primitive đồng bộ được tạo, sở hữu và thu hồi thế nào?
- Nếu một tiến trình chết khi đang giữ khóa, tiến trình còn lại xử lý ra sao?
- Phiên bản và tính hợp lệ của dữ liệu được xác định như thế nào?

### 10.2. IPC khác với chia sẻ thư viện

Hai tiến trình cùng nạp một thư viện chia sẻ không có nghĩa chúng đã có kênh truyền dữ liệu cho nhau. Thư viện cung cấp mã/chức năng; IPC cung cấp cơ chế trao đổi trạng thái giữa các miền thực thi. Nếu cần giao tiếp, ứng dụng phải dùng API IPC hoặc một dịch vụ chung được thiết kế cho mục đích đó.

## 11. Tạo tiến trình và khởi chạy chương trình

Các hệ điều hành có API và mô hình tạo tiến trình khác nhau. Ở mức khái niệm, một yêu cầu khởi chạy cần xác định:

- Chương trình hoặc lệnh cần thực thi.
- Tham số và môi trường ban đầu.
- Danh tính/quyền của tiến trình mới.
- Thư mục làm việc và các tài nguyên kế thừa hoặc được cấp.
- Cách cha/con hoặc bộ quản lý theo dõi tiến trình mới.

### 11.1. Tạo tiến trình không chỉ là nạp tệp

Khi một tiến trình mới được tạo, hệ điều hành không chỉ đọc mã từ đĩa. Nó còn phải thiết lập định danh, quyền, không gian địa chỉ, luồng ban đầu, bảng handle và trạng thái lập lịch. Bộ nạp xử lý định dạng thực thi và phụ thuộc theo cơ chế nền tảng.

Một số hệ điều hành có mô hình tạo tiến trình từ tiến trình hiện hữu rồi thay nội dung thực thi; nền tảng khác có API tạo tiến trình mới với cấu hình trực tiếp. Đây là chi tiết triển khai khác nhau, không làm thay đổi khái niệm tổng quát rằng **một tiến trình là một miền thực thi được hệ điều hành quản lý**.

### 11.2. Tài nguyên kế thừa

Tùy API và cấu hình, tiến trình con có thể kế thừa hoặc nhận bản sao tham chiếu tới một số tài nguyên từ tiến trình cha, như:

- Handle/tệp đang mở.
- Môi trường và tham số.
- Một số thiết lập quyền, thư mục làm việc hoặc cấu hình tín hiệu.
- Kênh IPC được thiết lập trước.

Kế thừa tài nguyên phải được kiểm soát. Một handle không cần thiết bị kế thừa có thể khiến tệp hoặc pipe không bao giờ được đóng theo kỳ vọng, làm tiến trình khác tiếp tục chờ.

## 12. Kết thúc tiến trình và thu hồi tài nguyên

Khi một tiến trình kết thúc, hệ điều hành cần giải phóng những tài nguyên do nó quản lý. Tuy nhiên, **kết thúc tiến trình** và **hoàn tất công việc nghiệp vụ** không luôn là một.

### 12.1. Kết thúc bình thường

Một luồng hoặc chương trình có thể kết thúc sau khi:

1. Hoàn tất công việc được giao.
2. Ghi nhận kết quả hoặc mã thoát.
3. Thực hiện các bước dọn dẹp được thiết kế và có thể chạy.
4. Trả/đóng tài nguyên theo hợp đồng.
5. Kết thúc tiến trình; hệ điều hành thu hồi các cấu trúc còn lại.

Một tiến trình có thể có nhiều luồng; hành vi khi luồng chính kết thúc phụ thuộc API và mô hình runtime. Không nên giả định mọi luồng nền đều tự động hoàn tất công việc hoặc mọi thao tác dọn dẹp đều chạy theo thứ tự ứng dụng mong muốn.

### 12.2. Bị kết thúc bất thường

Tiến trình có thể bị kết thúc do lỗi nghiêm trọng, bị quản trị dừng, vượt giới hạn hoặc hệ thống gặp sự cố. Trong những trường hợp này:

- Mã dọn dẹp của ứng dụng có thể không chạy.
- Dữ liệu đang ghi có thể chưa hoàn chỉnh.
- Đối tác mạng có thể phát hiện kết nối bị đóng.
- Khóa hoặc lease bên ngoài có thể chỉ được giải phóng sau timeout.
- Một giao dịch có thể cần rollback hoặc phục hồi theo cơ chế lưu trữ.

Vì vậy, các hệ thống quan trọng nên thiết kế thao tác có thể phục hồi, checkpoint, transaction hoặc idempotency theo yêu cầu, thay vì dựa vào việc tiến trình luôn kết thúc bình thường.

### 12.3. Exit code và trạng thái kết thúc

Nhiều nền tảng cho phép tiến trình trả **mã kết thúc** (*exit code/status*) để báo kết quả tổng quát cho tiến trình cha, shell hoặc bộ quản lý. Mã 0 thường được dùng để chỉ thành công trong nhiều môi trường dòng lệnh, nhưng quy ước và cách diễn giải phụ thuộc nền tảng/ứng dụng.

Exit code không thay thế log hoặc dữ liệu chẩn đoán. Nó thường chỉ là một tín hiệu gọn về kết quả; muốn biết nguyên nhân, cần kết hợp mã lỗi, nhật ký, trạng thái dịch vụ và thông tin tài nguyên.

## 13. Tiến trình trong máy ảo và container

Tiến trình là khái niệm của hệ điều hành, nên nó vẫn tồn tại khi chương trình chạy bên trong VM hoặc container. Điều thay đổi là **kernel nào quản lý tiến trình** và **ranh giới tài nguyên nào đang được áp dụng**.

```mermaid
flowchart TB
    HW["Máy vật lý"] --> HV["Hypervisor"]
    HV --> VM["VM: Guest OS + kernel"]
    VM --> P1["Process A"]
    VM --> P2["Process B"]
    P1 --> C["Có thể chạy trong container / namespace"]
    P2 --> C2["Có thể chạy trong miền khác"]
```

Sơ đồ chỉ minh họa quan hệ tầng. Một VM có thể chạy nhiều tiến trình trực tiếp hoặc các tiến trình được phân phạm vi trong container. Trong container Linux thông dụng, tiến trình được kernel host thực sự chạy container quản lý; nếu container nằm trong VM, kernel đó thường là kernel guest OS của VM.

### 13.1. Container không phải một tiến trình đơn lẻ theo định nghĩa

Container là một **môi trường cô lập/nhóm tiến trình** được thiết lập bằng các cơ chế của nền tảng. Một container thường có tiến trình chính và có thể có tiến trình con hoặc nhiều tiến trình liên quan. Engine/container runtime quản lý vòng đời instance, nhưng kernel vẫn là bên lập lịch các luồng và quản lý tài nguyên hệ điều hành.

Một số công cụ triển khai khuyến nghị một tiến trình chính cho mỗi container để đơn giản hóa giám sát và kết thúc, nhưng đó là quy ước vận hành, không phải định nghĩa nền tảng rằng container chỉ có đúng một process.

### 13.2. VM có kernel riêng

VM hệ thống khởi động guest OS với kernel riêng. Những tiến trình bên trong VM được kernel guest quản lý như các tiến trình của hệ điều hành đó. Hypervisor quản lý việc ảo hóa CPU, bộ nhớ và thiết bị ở tầng dưới.

Vì vậy, một lỗi trong tiến trình thường ảnh hưởng miền tiến trình; lỗi kernel guest có thể ảnh hưởng VM; lỗi host/hypervisor có thể ảnh hưởng nhiều VM cùng lúc. Cần phân loại sự cố theo tầng thay vì chỉ nhìn PID.

## 14. Quan sát và chẩn đoán tiến trình

Khi một chương trình chậm hoặc không phản hồi, thông tin tiến trình giúp khoanh vùng nguyên nhân.

| Triệu chứng | Câu hỏi cần đặt ra | Nhóm thông tin cần xem |
|---|---|---|
| Tiến trình không khởi chạy | Có lỗi nạp, quyền, định dạng hay phụ thuộc không? | Exit status, log bộ nạp, cấu hình, quyền và thư viện |
| CPU cao | Luồng nào đang chạy? Có vòng lặp hoặc tính toán nặng không? | CPU theo tiến trình/luồng, stack, profiler |
| CPU thấp nhưng không phản hồi | Đang chờ I/O, khóa hay không có công việc? | Trạng thái luồng, wait reason, I/O, hàng đợi |
| RAM tăng liên tục | Heap, cache, bộ đệm hay vùng nhớ native tăng? | Bộ nhớ ảo, resident memory, heap profile, số đối tượng |
| Nhiều handle mở | Có quên đóng tệp/socket hoặc giữ pool quá lớn? | Số handle, danh sách tệp/socket, vòng đời tài nguyên |
| Tiến trình con tồn đọng | Cha có thu thập trạng thái kết thúc hoặc quản lý vòng đời đúng? | Quan hệ cha/con, exit status, process table |
| Một tiến trình làm ảnh hưởng tiến trình khác | Có tranh chấp CPU, RAM, I/O hay tài nguyên chung? | Giới hạn, mức sử dụng, lock, IPC và dịch vụ phụ thuộc |

### 14.1. Không chỉ nhìn PID và CPU

PID cho biết tiến trình nào đang được quan sát; CPU cho biết mức sử dụng xử lý trong một khoảng thời gian. Hai chỉ số này chưa đủ để hiểu toàn bộ trạng thái. Cần kết hợp:

- Thời điểm tạo và thời gian sống.
- Trạng thái của từng luồng.
- Mức dùng RAM, vùng nhớ chia sẻ và xu hướng tăng.
- Số tệp/handle/socket đang mở.
- Danh tính và quyền truy cập.
- Quan hệ cha/con và tiến trình giám sát.
- Nhật ký, exit code, lỗi kernel/runtime và kết quả nghiệp vụ.

Một tiến trình có thể chiếm ít CPU nhưng giữ hàng nghìn kết nối; tiến trình khác có CPU cao nhưng không rò tài nguyên. Chẩn đoán nên dựa trên **triệu chứng kết hợp bằng chứng ở nhiều chiều**.

### 14.2. Một số lỗi thiết kế phổ biến

- **Rò rỉ handle:** mở tài nguyên nhưng không đóng ở mọi đường thoát.
- **Tiến trình con mồ côi theo thiết kế quản lý:** tạo worker nhưng không giám sát, không thu thập trạng thái hoặc không có chính sách dừng.
- **Quá nhiều tiến trình:** tạo process cho từng đơn vị nhỏ, gây chi phí khởi tạo, bộ nhớ và quản trị lớn.
- **Tranh chấp tài nguyên:** nhiều tiến trình cùng tranh CPU, RAM, kết nối hoặc I/O.
- **Quyền quá rộng:** tiến trình được cấp nhiều quyền hơn công việc cần.
- **Phụ thuộc trạng thái RAM:** tiến trình chết làm mất tiến độ vì không có checkpoint hoặc trạng thái bền vững.

## 15. Ví dụ tổng hợp: dịch vụ xử lý tài liệu

Giả sử hệ thống có một dịch vụ nhận tài liệu, chuyển đổi nội dung và lưu kết quả. Một cách tổ chức:

```text
Tiến trình điều phối
    ├── Luồng nhận yêu cầu
    ├── Luồng theo dõi trạng thái
    ├── Tiến trình worker A
    │      ├── Luồng đọc dữ liệu
    │      └── Luồng chuyển đổi
    └── Tiến trình worker B
           ├── Luồng đọc dữ liệu
           └── Luồng ghi kết quả
```

Tiến trình điều phối nhận yêu cầu và phân công công việc. Worker A và B có miền bộ nhớ riêng nếu được tách thành tiến trình; mỗi worker có thể chứa nhiều luồng chia sẻ heap nội bộ. Các tiến trình trao đổi trạng thái qua queue hoặc socket, thay vì đọc trực tiếp biến trong bộ nhớ của nhau.

### 15.1. Khi một worker gặp lỗi

Nếu worker A lỗi:

1. Hệ điều hành ghi nhận tiến trình kết thúc và mã trạng thái theo cơ chế nền tảng.
2. Tài nguyên thuộc tiến trình A được thu hồi theo quy tắc hệ thống; thao tác bên ngoài có thể cần phục hồi riêng.
3. Tiến trình điều phối nhận biết worker đã kết thúc thông qua cơ chế giám sát/IPC.
4. Ứng dụng kiểm tra công việc A đã hoàn thành đến đâu và có thể retry hay không.
5. Nếu retry, hệ thống cần tránh ghi trùng hoặc công bố một tệp kết quả chưa hoàn chỉnh.

Ranh giới tiến trình giúp lỗi bộ nhớ trong worker A ít có khả năng ghi trực tiếp lên heap của worker B, nhưng không tự bảo vệ dữ liệu chung trên storage hoặc dịch vụ bên ngoài.

### 15.2. Khi toàn bộ dịch vụ bị dừng

Nếu tiến trình điều phối và worker đều kết thúc, các luồng trong những tiến trình đó không còn thực thi. Hệ điều hành thu hồi tài nguyên của chúng, nhưng dữ liệu đã ghi ra storage hoặc thông điệp đã gửi tới dịch vụ khác có thể vẫn tồn tại.

Khi dịch vụ khởi động lại, nó cần đọc trạng thái bền vững, xác định công việc nào đã hoàn tất, công việc nào cần retry và kiểm tra những tài nguyên bên ngoài còn hợp lệ hay không. Đây là sự phối hợp giữa **quản lý tiến trình** và **thiết kế vòng đời nghiệp vụ**.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Một tệp chương trình chỉ có một tiến trình.” | Có thể khởi chạy nhiều thể hiện từ cùng một chương trình. |
| “Tiến trình là một luồng đang chạy.” | Tiến trình là miền quản lý; có thể chứa nhiều luồng hoặc các đơn vị thực thi khác. |
| “Mỗi tiến trình có RAM vật lý riêng.” | Tiến trình thường có không gian địa chỉ ảo riêng; trang vật lý có thể được chia sẻ hoặc phân phối theo cơ chế hệ thống. |
| “CPU thấp nghĩa là tiến trình bị treo.” | Nó có thể đang chờ I/O, khóa, sự kiện hoặc không có công việc. |
| “Hai tiến trình cùng chạy một chương trình sẽ dùng chung biến toàn cục.” | Bộ nhớ tiến trình thường tách biệt; muốn chia sẻ cần cơ chế rõ ràng. |
| “Tiến trình kết thúc thì mọi dữ liệu đã ghi đều mất.” | Tài nguyên RAM/handle thuộc tiến trình được thu hồi, nhưng dữ liệu bền vững và tác động ngoài tiến trình có thể vẫn còn. |
| “Tiến trình con luôn kết thúc khi tiến trình cha kết thúc.” | Chính sách phụ thuộc hệ điều hành và cách quản lý tiến trình. |
| “Tiến trình là sandbox an toàn tuyệt đối.” | Nó tạo ranh giới bảo vệ hữu ích nhưng vẫn chia sẻ kernel và có thể chia sẻ tài nguyên hệ thống. |
| “Container chính là một tiến trình.” | Container là môi trường/nhóm tiến trình được cô lập; có thể có nhiều tiến trình bên trong. |
| “Runtime ứng dụng và tiến trình là một.” | Runtime hỗ trợ thực thi; tiến trình là miền hệ điều hành quản lý. Runtime thường hoạt động bên trong tiến trình. |

## 17. Ghi nhớ và áp dụng

Khi cần hiểu một chương trình đang chạy, hãy nhìn tiến trình qua bốn câu hỏi:

1. **Nó là thể hiện nào?** PID/định danh, thời điểm tạo, chương trình và quan hệ cha/con.
2. **Nó thực thi trong miền nào?** Không gian địa chỉ, số luồng, trạng thái lập lịch, runtime ứng dụng và môi trường OS.
3. **Nó đang sở hữu hoặc sử dụng tài nguyên gì?** Bộ nhớ, tệp, socket, handle, thiết bị, IPC và giới hạn.
4. **Điều gì xảy ra khi nó lỗi hoặc kết thúc?** Mã thoát, dọn dẹp, thu hồi, dữ liệu bền vững và khả năng phục hồi.

**Tiến trình** là một cách hệ điều hành tổ chức chương trình đang chạy thành một miền có định danh, trạng thái, bộ nhớ, quyền và tài nguyên. Nó cung cấp ranh giới quản lý hữu ích cho lập lịch, bảo vệ, kế toán và thu hồi tài nguyên; luồng thực thi bên trong tiến trình thực hiện công việc cụ thể, còn runtime và mã ứng dụng phối hợp để tạo hành vi phần mềm.

Trong **RUNTIME_FUNDAMENTALS**, hiểu đúng tiến trình giúp nối các khái niệm mã, bộ nhớ, tài nguyên, lỗi và vòng đời vào một mô hình chung. Dù phần mềm được viết bằng ngôn ngữ nào, nó vẫn cần một môi trường thực thi và một cơ chế quản lý trạng thái phù hợp để có thể chạy, giao tiếp, kết thúc và phục hồi một cách có kiểm soát.
