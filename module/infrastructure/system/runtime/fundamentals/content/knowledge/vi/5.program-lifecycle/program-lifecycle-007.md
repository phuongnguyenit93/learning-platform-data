# Tạm dừng, tiếp tục và thay đổi trạng thái trong khi chạy

Một chương trình đang hoạt động không có nghĩa là CPU liên tục thực thi chỉ lệnh của chương trình đó. Nó có thể đang chờ dữ liệu từ mạng, đợi một khóa được nhả, bị bộ lập lịch tạm thời chuyển khỏi CPU, được người dùng yêu cầu tạm dừng công việc, hoặc bị công cụ gỡ lỗi đình chỉ tại một điểm kiểm tra. Sau đó, chương trình có thể tiếp tục công việc đang dở, nhận lỗi hoặc kết thúc. Những tình huống trên đều có liên quan đến **trạng thái trong vòng đời thực thi**, nhưng chúng khác nhau về nguyên nhân, cách lưu giữ trạng thái, khả năng tiếp tục và mức độ an toàn.

Bài này thuộc chương **Vòng đời chương trình** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong phạm vi này, *runtime* là các cơ chế hỗ trợ **chương trình và phần mềm nói chung trong khi thực thi**; không phải runtime riêng của bất kỳ ngôn ngữ nào. Vì các cơ chế tạm dừng có thể nằm ở hệ điều hành, runtime ứng dụng, chương trình hoặc hạ tầng máy ảo/container, bài sẽ luôn chỉ rõ **tầng nào điều khiển trạng thái nào**.

Sau bài học, bạn có thể:

- Phân biệt **đang chạy**, **sẵn sàng chạy**, **đang chờ**, **bị đình chỉ**, **tạm dừng nghiệp vụ** và **đã kết thúc**.
- Giải thích vì sao một tiến trình còn sống có thể không sử dụng CPU.
- Mô tả trạng thái nào được giữ khi dừng ngắn hạn và điều gì có thể thay đổi trong lúc chương trình không thực thi.
- Thiết kế luồng **pause/resume** có điểm dừng an toàn, không làm mất công việc hoặc giữ tài nguyên vô thời hạn.
- Phân biệt **tiếp tục tiến trình**, **khôi phục từ checkpoint/snapshot** và **khởi động lại**.
- Phân tích sự cố về timeout, khóa, tác vụ đang dở hoặc trạng thái sau khi tiếp tục.

## 1. Trạng thái của một chương trình là gì?

Trong lúc thực thi, **trạng thái** (*state*) là tập hợp thông tin cho biết chương trình đang ở đâu, đã xử lý những gì và có thể làm gì tiếp theo. Tùy góc nhìn, trạng thái bao gồm:

- **Trạng thái điều khiển:** vị trí đang thực thi, ngữ cảnh luồng, dữ liệu lời gọi hàm, vị trí tiếp tục.
- **Trạng thái bộ nhớ:** dữ liệu cục bộ, heap, bộ đệm, đối tượng, cấu trúc quản lý tác vụ.
- **Trạng thái tài nguyên:** tệp, socket, kết nối, khóa, tay nắm hệ điều hành, bộ định thời.
- **Trạng thái công việc:** mục nào đã xử lý, mục nào chưa, kết quả trung gian, giao dịch đang mở.
- **Trạng thái ngoài tiến trình:** bản ghi trong cơ sở dữ liệu, thông điệp đã gửi, tệp đã ghi, dịch vụ bên ngoài đã phản hồi.

Không phải một tầng duy nhất nắm toàn bộ trạng thái đó. **Kernel** quản lý nhiều trạng thái liên quan đến tiến trình/luồng và tài nguyên hệ thống; **runtime ứng dụng** có thể quản lý tác vụ, bộ nhớ, lịch chạy hoặc cơ chế chờ; **mã ứng dụng** quản lý trạng thái nghiệp vụ; còn hệ thống lưu trữ và dịch vụ khác sở hữu những phần trạng thái ở ngoài tiến trình.

Ví dụ một chương trình đang gửi báo cáo qua mạng:

```text
Trạng thái công việc:   đã tạo báo cáo, chưa biết bên nhận đã lưu hay chưa
Trạng thái mã:          đang chờ kết quả thao tác gửi
Trạng thái bộ nhớ:      bộ đệm chứa một phần dữ liệu
Trạng thái hệ điều hành: socket còn mở, luồng có thể đang chờ I/O
Trạng thái phía nhận:  có thể đã nhận dữ liệu, dù phía gửi chưa thấy phản hồi
```

Chỉ nói “chương trình đang dừng” không trả lời được những trạng thái trên có còn tồn tại và còn hợp lệ hay không.

### 1.1. Phân biệt đơn vị đang được theo dõi

| Đơn vị | Hiểu đơn giản | Ai thường quản lý trạng thái? |
|---|---|---|
| **Tiến trình** (*process*) | Một thể hiện chương trình đang có không gian địa chỉ và tài nguyên tiến trình | Hệ điều hành, phối hợp với thư viện/runtime |
| **Luồng thực thi** (*thread*) | Một dòng thực thi được hệ điều hành hoặc một cơ chế khác lập lịch | Hệ điều hành và/hoặc runtime tùy loại luồng |
| **Tác vụ ứng dụng** (*task/job*) | Một đơn vị công việc như xử lý một yêu cầu hoặc một tệp | Runtime hoặc logic ứng dụng |
| **Phiên ứng dụng** (*session*) | Ngữ cảnh tương tác đang được theo dõi | Ứng dụng và dịch vụ lưu trữ |
| **Máy ảo/container** | Môi trường hạ tầng chạy tiến trình | Hypervisor, hệ điều hành và công cụ quản lý container/VM |

Một tiến trình có thể có nhiều luồng; một luồng có thể xử lý nhiều tác vụ theo thời gian; một tác vụ có thể tiếp tục ở luồng khác tùy runtime. Vì vậy, **tiến trình còn chạy** không đồng nghĩa **mọi tác vụ bên trong đều đang tiến triển**.

## 2. Những nghĩa khác nhau của “tạm dừng”

Trong thực tế, từ *pause* được sử dụng cho nhiều hành vi rất khác nhau:

| Tình huống | Điều gì tạm dừng? | Nguyên nhân | Điều kiện để tiếp tục |
|---|---|---|---|
| **Bị lấy CPU tạm thời** (*preemption*) | Luồng không còn thực thi trên CPU | Bộ lập lịch chọn công việc khác | Được bộ lập lịch cấp CPU trở lại |
| **Chờ I/O hoặc sự kiện** (*waiting/blocked*) | Luồng/tác vụ chưa thể tiến tiếp | Đợi dữ liệu, bộ định thời, khóa hoặc thông báo | Sự kiện hoàn tất hoặc có kết quả lỗi/hủy |
| **Tạm dừng công việc ở tầng ứng dụng** | Tiến độ của công việc được chọn | Người dùng hoặc dịch vụ điều khiển yêu cầu pause | Có yêu cầu resume và điều kiện công việc phù hợp |
| **Dừng tại điểm gỡ lỗi** | Một hoặc nhiều luồng theo cấu hình debugger | Breakpoint, thao tác đơn bước, lỗi được bắt | Debugger cho chạy tiếp |
| **Đình chỉ ở tầng hệ điều hành** | Một hay nhiều luồng/tiến trình không được tiếp tục thực thi | Yêu cầu quản trị hoặc cơ chế OS | Có thao tác cho phép thực thi trở lại |
| **Tạm dừng do runtime quản lý** | Một số luồng/tác vụ hoặc toàn bộ luồng quản lý | Ví dụ phối hợp quản lý bộ nhớ, đồng bộ nội bộ | Runtime hoàn tất công việc và cho tiếp tục |
| **Đình chỉ VM hoặc đóng băng container** | Nhóm tiến trình/môi trường hạ tầng | Công cụ ảo hóa hoặc container điều khiển | Hạ tầng khôi phục/cho tiếp tục theo cơ chế hỗ trợ |

Các hàng này **không phải các từ đồng nghĩa**. Một chương trình đang chờ I/O không nhất thiết bị người dùng tạm dừng; một ứng dụng đã nhận yêu cầu “tạm dừng tải xuống” có thể vẫn sử dụng CPU để xử lý giao diện hoặc gửi tín hiệu điều khiển.

Trong bài, khi nói **dừng ở tầng ứng dụng**, ta hiểu đây là **quyết định logic nhằm ngừng tiến độ một công việc**. Khi nói **đình chỉ cưỡng chế**, ta nói đến việc tầng ngoài ngăn luồng/tiến trình tiếp tục thực thi, có thể không cho ứng dụng chọn thời điểm an toàn.

## 3. Các trạng thái cơ bản của luồng/tiến trình

Một mô hình khái niệm thông dụng cho **đơn vị được hệ điều hành lập lịch** gồm:

- **New/Created:** đang được tạo và chuẩn bị các cấu trúc cần thiết.
- **Ready/Runnable:** có thể chạy nhưng đang chờ đến lượt nhận CPU.
- **Running:** đang được CPU thực thi tại thời điểm quan sát.
- **Waiting/Blocked:** chưa thể tiếp tục cho đến khi một điều kiện hoặc sự kiện được đáp ứng.
- **Terminated/Exited:** đã hoàn tất hoặc bị chấm dứt, không còn thực thi như trước.

Một số hệ điều hành còn mô tả riêng trạng thái **Suspended/Stopped** hoặc các trạng thái chuyên biệt. Không có **một sơ đồ trạng thái chung bắt buộc** cho mọi hệ điều hành, loại luồng hay runtime. Các tên dưới đây dùng để học quy luật, không thay thế tài liệu của nền tảng cụ thể.

```mermaid
flowchart TD
    N["New / Created"] --> R["Ready / Runnable"]
    R -- "Được cấp CPU" --> X["Running"]
    X -- "Hết lượt CPU / bị ngắt để lập lịch" --> R
    X -- "Cần I/O, khóa hoặc sự kiện" --> W["Waiting / Blocked"]
    W -- "Sự kiện hoàn tất hoặc có kết quả" --> R
    X -- "Hoàn tất / bị chấm dứt" --> T["Terminated"]
    R -. "Có thể bị đình chỉ tùy OS" .-> S["Suspended / Stopped"]
    W -. "Có thể bị đình chỉ tùy OS" .-> S
    S -. "Được cho phép tiếp tục" .-> R
```

Đường về từ **Suspended** được rút gọn: khi khôi phục, một luồng trước đó đang đợi sự kiện có thể **vẫn cần chờ** thay vì lập tức trở thành runnable. Trạng thái đình chỉ và trạng thái chờ điều kiện có thể được hệ điều hành biểu diễn bằng những thông tin riêng.

### 3.1. Ready khác Running

Giả sử một máy có một CPU logic đang được nhiều luồng chia sẻ. Luồng A được cấp CPU và đang chạy. Luồng B đã đủ điều kiện chạy nhưng chưa có lượt: B ở trạng thái **ready**, không phải **blocked**.

Ngay cả trên máy có nhiều CPU logic, tại một thời điểm vẫn có thể có nhiều luồng sẵn sàng hơn số vị trí chạy. Một luồng dùng ít CPU có thể vì **không được cấp lượt**, hoặc vì **đang chờ**. Hai nguyên nhân cần được chẩn đoán khác nhau.

### 3.2. Waiting khác Suspended

Một luồng gọi thao tác chờ dữ liệu có thể chuyển vào trạng thái **waiting**: nó chưa có dữ liệu để xử lý; khi kết quả đến, luồng có thể được đánh thức và đưa vào hàng đợi runnable.

Ngược lại, luồng **suspended** do lệnh điều khiển bên ngoài có thể vẫn có dữ liệu sẵn, nhưng bị ngăn không được tiếp tục thực thi. Chỉ có dữ liệu đến **không đủ** để nó chạy lại nếu trạng thái đình chỉ chưa được gỡ.

### 3.3. Không phải lúc nào ngừng tiến độ cũng ngừng sử dụng CPU

Một chương trình có thể đợi theo hai cách:

```text
Cách A: trong khi chưa có dữ liệu thì liên tục kiểm tra
    → có thể tiêu tốn CPU (busy waiting / spinning)

Cách B: đăng ký điều kiện chờ, nhường quyền thực thi
    → CPU có thể dành cho công việc khác cho đến khi có tín hiệu
```

Hai cách đều tạo cảm giác “đang đợi”, nhưng chi phí và hành vi lập lịch khác nhau. Khi có thể, nên dùng cơ chế chờ phù hợp do hệ điều hành hoặc runtime cung cấp.

## 4. Tại sao chương trình có thể bị tạm dừng rồi chạy tiếp?

### 4.1. Lưu và khôi phục ngữ cảnh thực thi

Khi hệ điều hành chuyển CPU từ luồng A sang luồng B, nó cần bảo toàn đủ thông tin liên quan đến luồng A để sau đó luồng A tiếp tục thực thi đúng chỗ. Tập thông tin này thường được gọi là **ngữ cảnh thực thi** (*execution context*).

Tùy CPU và hệ điều hành, ngữ cảnh có thể liên quan đến:

- Vị trí lệnh tiếp theo, các thanh ghi CPU và cờ trạng thái.
- Con trỏ ngăn xếp và các thông tin phục vụ khung thực thi.
- Danh tính tiến trình/luồng, không gian địa chỉ và cấu trúc lập lịch.
- Trạng thái CPU mở rộng hoặc thông tin xử lý đặc biệt cần bảo toàn.

```mermaid
sequenceDiagram
    participant A as Luồng A
    participant K as Kernel / bộ lập lịch
    participant B as Luồng B
    A->>K: Bị ngắt hoặc nhường CPU
    K->>K: Lưu đủ ngữ cảnh A
    K->>B: Khôi phục ngữ cảnh B
    Note over A,B: A không chạy trong khoảng này
    B->>K: Bị ngắt hoặc nhường CPU
    K->>K: Chọn A khi đủ điều kiện
    K->>A: Khôi phục ngữ cảnh A; tiếp tục
```

Đây là mô hình rút gọn. Bộ lập lịch không bắt buộc chọn lại A ngay sau B. Việc chuyển ngữ cảnh cũng không đồng nghĩa hệ điều hành phải sao chép toàn bộ **heap** hoặc toàn bộ RAM của tiến trình mỗi lần chuyển CPU. Bộ nhớ chương trình có thể giữ nguyên trong không gian địa chỉ của nó; kernel chỉ lưu những thông tin cần thiết cho việc chuyển thực thi.

### 4.2. Đang chờ sự kiện cũng cần cơ chế tiếp tục

Ví dụ, một chương trình yêu cầu đọc dữ liệu từ thiết bị. Nếu kết quả chưa sẵn sàng:

1. Thành phần thực thi ghi nhận rằng luồng/tác vụ đang đợi một điều kiện.
2. Kernel hoặc runtime cho công việc khác chạy, nếu mô hình cho phép.
3. Khi I/O hoàn tất hoặc có lỗi, cơ chế thông báo đánh dấu công việc đã đủ điều kiện tiến tiếp.
4. Công việc được lập lịch và tiếp tục tại vị trí thích hợp, sau đó **kiểm tra kết quả**.

Điều cuối cùng rất quan trọng: được đánh thức **không nhất thiết là thao tác đã thành công**. Nó có thể hoàn tất với lỗi, bị hủy, quá hạn hoặc cần kiểm tra lại điều kiện vì tín hiệu đánh thức không đồng nghĩa điều kiện vẫn còn đúng.

### 4.3. Phân biệt thời gian thực và thời gian sử dụng CPU

Một tác vụ có thể chạy CPU trong 50 mili giây, chờ mạng trong 3 giây rồi tiếp tục chạy thêm 20 mili giây. Khi đó:

- **Thời gian CPU** dành cho công việc có thể xấp xỉ 70 mili giây.
- **Thời gian trôi qua** (*elapsed/wall-clock time*) có thể lớn hơn 3 giây.

Các con số chỉ là ví dụ minh họa. Nếu hệ thống tạm dừng tiến trình trong một khoảng dài, bộ đếm thời gian bên ngoài và thời hạn của dịch vụ khác **vẫn có thể tiến lên** dù luồng ứng dụng không dùng CPU.

## 5. Tạm dừng trong runtime ứng dụng

Ngoài việc kernel lập lịch luồng, một runtime ứng dụng có thể tự quản lý các đơn vị công việc nhỏ hơn: tác vụ, coroutine, fiber, continuation hoặc vòng lặp sự kiện. Cách tổ chức cụ thể phụ thuộc mô hình runtime, không bắt buộc có ở mọi ngôn ngữ hoặc nền tảng.

### 5.1. Nhường quyền hợp tác

Trong mô hình **lập lịch hợp tác** (*cooperative scheduling*), một tác vụ tự nhường quyền tại các điểm do hệ thống thiết kế: chờ I/O, chờ một sự kiện, nhường lượt hoặc chờ kết quả của tác vụ khác.

```text
Tác vụ A: xử lý phần 1 → [chờ kết quả mạng] ... → xử lý phần 2
                                |
                                v
                 Runtime cho tác vụ B thực thi
```

Runtime có thể lưu **trạng thái logic để tiếp tục**, như vị trí tiếp theo và dữ liệu còn sống của tác vụ. Cách lưu này không nhất thiết giống việc kernel lưu thanh ghi khi chuyển luồng. Một tác vụ bất đồng bộ có thể tạm dừng mà không làm dừng cả luồng hệ điều hành đang phục vụ runtime.

### 5.2. Chờ bất đồng bộ không tự động có nghĩa “ứng dụng đã pause”

Một tác vụ đang chờ phản hồi mạng có thể ở trạng thái đợi, nhưng **vòng lặp sự kiện và các tác vụ khác vẫn hoạt động**. Nếu người dùng bấm nút “Tạm dừng”, ứng dụng phải có **chính sách riêng** để quyết định những tác vụ nào không được khởi động hoặc tiến tiếp.

Ngược lại, nếu một tác vụ CPU chạy quá lâu mà không nhường quyền trong mô hình hợp tác, nó có thể cản trở các tác vụ khác tiến triển. Cần có điểm nhường hoặc cơ chế phân chia công việc phù hợp.

### 5.3. Tạm dừng do runtime nội bộ

Một số môi trường thực thi có thể yêu cầu những luồng quản lý **tạm dừng tại điểm an toàn** để thực hiện công việc nội bộ như thu gom rác hoặc xử lý cấu trúc runtime. Có môi trường dùng kiểu phối hợp này, có môi trường làm đồng thời hoặc có nhiều pha khác nhau.

Những khoảng dừng này thường **không phải pause do người dùng yêu cầu**, và độ dài của chúng không đồng nghĩa ứng dụng đã ngừng hoạt động vĩnh viễn. Cũng không nên khẳng định runtime nào cũng có cơ chế “stop-the-world”.

## 6. Tạm dừng ở tầng ứng dụng là một hợp đồng nghiệp vụ

Hãy xét một ứng dụng xử lý 10.000 tệp. Người dùng bấm **Pause** sau khi chương trình đã hoàn thành 2.000 tệp. “Pause thành công” có thể được định nghĩa theo nhiều cách:

- Không bắt đầu thêm tệp mới, nhưng để tệp đang xử lý hoàn tất.
- Dừng tại ranh giới giữa các khối dữ liệu của tệp hiện tại.
- Cố hủy các thao tác đang chạy, lưu trạng thái trung gian để xử lý sau.
- Chỉ ngừng giao diện báo tiến độ, trong khi tác vụ nền vẫn tiếp tục.

Các lựa chọn này có **hành vi khác nhau**, nên ứng dụng phải chọn và công bố rõ hợp đồng của mình. Thông thường, một lựa chọn dễ thiết kế là **tạm dừng hợp tác tại điểm an toàn**.

### 6.1. Máy trạng thái cho một công việc có thể Pause/Resume

Một mô hình ứng dụng có thể gồm:

| Trạng thái | Ý nghĩa | Hành động hợp lệ thường gặp |
|---|---|---|
| **PENDING** | Công việc đã được ghi nhận nhưng chưa bắt đầu | Start, Cancel |
| **RUNNING** | Công việc đang được phép tiến triển | RequestPause, Cancel, Fail, Complete |
| **PAUSING** | Đã nhận lệnh pause nhưng còn xử lý để đến điểm an toàn | Xác nhận đã tạm dừng hoặc báo không thể dừng |
| **PAUSED** | Công việc đã dừng tiến độ theo hợp đồng, có thể tiếp tục | Resume, Cancel |
| **RESUMING** | Đang xác nhận điều kiện và chuẩn bị tiếp tục | Chuyển RUNNING hoặc báo lỗi |
| **COMPLETED** | Đã hoàn thành theo điều kiện thành công | Thường không Resume |
| **CANCELLED / FAILED** | Bị hủy hoặc thất bại | Có thể cần tạo lần chạy mới hoặc cơ chế retry riêng |

Đây là **máy trạng thái gợi ý**, không phải chuẩn chung cho mọi ứng dụng. Một hệ thống có thể cần thêm trạng thái STOPPING, RETRYING, RECOVERING hoặc những trạng thái riêng khác.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Start
    RUNNING --> PAUSING: RequestPause
    PAUSING --> PAUSED: AllWorkersSafe
    PAUSING --> FAILED: PauseError
    PAUSED --> RESUMING: Resume
    RESUMING --> RUNNING: ReadyToContinue
    RESUMING --> FAILED: ResumeError
    RUNNING --> COMPLETED: Done
    RUNNING --> FAILED: Error
    RUNNING --> CANCELLED: Cancel
    PAUSED --> CANCELLED: Cancel
    PENDING --> CANCELLED: Cancel
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Sự khác biệt quan trọng là **PAUSING chưa phải PAUSED**. Nếu có 8 tác vụ con, lệnh pause vừa được nhận nhưng 3 tác vụ vẫn đang ghi tệp, hệ thống không được xác nhận “đã dừng hoàn toàn” nếu hợp đồng yêu cầu mọi tác vụ đều tới điểm an toàn.

### 6.2. Hai khái niệm cần tách: yêu cầu và xác nhận

Một API điều khiển nên phân biệt:

- **Yêu cầu dừng:** đã ghi nhận ý định dừng và sẽ hạn chế việc khởi động công việc mới.
- **Đã dừng:** những điều kiện của trạng thái PAUSED thực sự được đáp ứng.

Nếu công việc có nhiều worker, “đã dừng” có thể chỉ được công bố khi **mọi worker liên quan** đã xác nhận tới điểm an toàn. Một phép đếm worker hoặc sự kiện đồng bộ có thể giúp thực hiện hợp đồng đó. Cần xác định điều gì xảy ra nếu một worker không phản hồi hoặc một thao tác I/O bị kẹt.

## 7. Thiết kế điểm dừng an toàn và tiếp tục đúng chỗ

### 7.1. Safe point trong công việc chia nhỏ

Một **điểm dừng an toàn** (*safe point*) là vị trí mà công việc có thể tạm ngừng mà không làm hỏng bất biến đã cam kết. Chẳng hạn, khi xử lý từng bản ghi, có thể chọn dừng **sau khi bản ghi hiện tại đã được ghi nhận hoàn chỉnh** và trước khi nhận bản ghi tiếp theo.

```text
Nhận yêu cầu pause
        |
        v
Ngăn khởi động phần việc mới
        |
        v
Đợi các phần đang chạy đến điểm an toàn
        |
        v
Lưu vị trí tiếp tục và xác nhận PAUSED
        |
        | lệnh resume
        v
Kiểm tra lại điều kiện, tài nguyên, thời hạn
        |
        v
Tiếp tục phần việc chưa hoàn thành
```

Điểm dừng an toàn **không nhất thiết** là nơi hệ điều hành có thể lưu toàn bộ trạng thái CPU. Đây trước hết là ranh giới do **logic ứng dụng** định nghĩa để bảo đảm dữ liệu và tài nguyên đang ở trạng thái chấp nhận được.

### 7.2. Mã giả độc lập với ngôn ngữ

Mã giả sau minh họa việc tạm dừng công việc theo từng đơn vị xử lý. Nó mô tả **hợp đồng hành vi**, không đại diện cho một API đa nền tảng có sẵn:

```text
state = RUNNING
next_index = 0

worker():
    loop:
        lock(state_guard):
            while state != RUNNING:
                if state == CANCELLED or state == FAILED or state == COMPLETED:
                    return
                if state == PAUSING:
                    acknowledge_safe_point_once_for_current_pause_request()
                wait_for_state_change_releasing_lock_atomically()

            if next_index == total_items:
                maybe_mark_completed_when_all_workers_done()
                return

            item_index = claim_next_item_atomically()

        process_item_to_safe_boundary(item_index)
        record_completed_item(item_index)

request_pause():
    lock(state_guard):
        if state != RUNNING:
            return invalid_transition
        state = PAUSING
        prevent_new_work_claims()
        notify_workers()

    await_safe_point_acknowledgements()
    lock(state_guard):
        if still_valid_to_pause_and_all_workers_safe():
            state = PAUSED

request_resume():
    lock(state_guard):
        if state != PAUSED:
            return invalid_transition
        state = RESUMING

    validate_dependencies_and_timeouts()
    lock(state_guard):
        if can_continue():
            state = RUNNING
            notify_all_waiting_workers()
        else:
            state = FAILED
            notify_all_waiting_workers()
```

Trong cài đặt thực tế, cần bảo đảm những thao tác đánh dấu, kiểm tra và chuyển trạng thái được **đồng bộ đúng**, đồng thời worker không tiếp tục lấy công việc mới trong lúc chuyển PAUSING. Mã giả chưa thể hiện đầy đủ cơ chế ghi nhận worker đang bận, xử lý lỗi phát sinh trong lúc PAUSING hoặc quy tắc dọn dẹp khi hủy.

### 7.3. Tại sao phải chờ và phát tín hiệu đúng cách?

Giả sử một worker kiểm tra “có được chạy không?”, thấy **PAUSED**, nhưng trước khi worker đăng ký đợi, một luồng khác đã chuyển sang **RUNNING** và gửi thông báo. Nếu worker sau đó đi ngủ mà không kiểm tra lại điều kiện theo giao thức đồng bộ đúng, nó có thể **bỏ lỡ tín hiệu đánh thức** (*lost wake-up*) và chờ vô thời hạn.

Giải pháp khái niệm là kiểm tra điều kiện và đi vào trạng thái chờ bằng **cơ chế phối hợp nguyên tử với khóa hoặc primitive đồng bộ phù hợp**, sau đó luôn kiểm tra lại điều kiện sau khi được đánh thức. Đừng dựa vào một lần kiểm tra cờ và một lệnh sleep không được đồng bộ.

Không nên giữ một **khóa độc quyền** trong suốt thời gian PAUSED nếu khóa đó ngăn luồng điều khiển thay đổi trạng thái trở lại RUNNING. Điều đó có thể khiến chính lệnh Resume bị chặn.

### 7.4. Công việc có thể không thể dừng ngay lập tức

Một thao tác ghi dữ liệu xuống thiết bị có thể đang chờ hệ thống; một yêu cầu mạng đã được gửi không phải lúc nào cũng hủy tức thì; một đoạn tính toán lớn có thể không kiểm tra cờ pause trong thời gian dài. Vì thế, hợp đồng ứng dụng cần quy định:

- **Độ trễ chấp nhận được** từ lúc yêu cầu đến lúc xác nhận pause.
- **Đơn vị nhỏ nhất** có thể dừng: mỗi bản ghi, mỗi lô, mỗi tệp hay sau mỗi giao dịch.
- **Chính sách khi không đạt điểm dừng:** báo lỗi, tiếp tục chờ có hạn hoặc thực hiện quy trình hủy riêng.
- **Thời điểm ghi trạng thái:** trước hoặc sau thao tác nào, để khi tiếp tục không xử lý sai phần đã hoàn thành.

## 8. Điều gì được giữ lại khi tạm dừng?

Kết quả phụ thuộc loại pause. Với một tiến trình còn sống, bộ nhớ và một số handle vẫn có thể tồn tại; nhưng **môi trường bên ngoài không dừng lại theo tiến trình**.

| Thành phần | Khi chỉ ngừng cấp CPU/đình chỉ tiến trình còn sống | Khi tạm dừng hợp tác ở tầng ứng dụng |
|---|---|---|
| **Vị trí thực thi** | Hệ điều hành lưu đủ ngữ cảnh để luồng có thể chạy lại | Ứng dụng/runtime quản lý mốc công việc và trạng thái cần tiếp tục |
| **Heap và dữ liệu trong RAM** | Thường còn tồn tại khi tiến trình chưa bị kết thúc | Thường vẫn tồn tại; có thể chủ động giảm bộ đệm |
| **Khóa đồng bộ** | Khóa do luồng giữ có thể vẫn bị giữ, kể cả khi luồng không chạy | Có thể chọn điểm an toàn sau khi nhả khóa |
| **Tệp/socket/handle** | Có thể vẫn mở; tài nguyên hoặc đối tác bên ngoài có thể đổi trạng thái | Ứng dụng quyết định giữ hay đóng theo hợp đồng |
| **Thao tác I/O đang dở** | Có thể tiếp tục tiến triển ở kernel hoặc bên ngoài, tùy thao tác và nền tảng | Có thể chờ hoàn tất, hủy hoặc để tiếp tục theo thiết kế |
| **Timeout, deadline, lease** | Có thể hết hạn trong lúc tiến trình không chạy | Cần quyết định cách kiểm tra, điều chỉnh hoặc tái thiết lập |
| **Trạng thái lưu bền** | Không tự được cập nhật chỉ vì tiến trình dừng | Có thể ghi checkpoint hay kết quả trung gian nếu ứng dụng thiết kế |

**Khả năng tiếp tục không chỉ phụ thuộc bộ nhớ còn nguyên.** Một đối tác mạng có thể đã đóng kết nối; một khóa phân tán có thể hết hạn; một tệp trên hệ thống lưu trữ ngoài có thể bị thay đổi; một thông điệp đã được hệ thống khác xử lý. Khi tiếp tục, ứng dụng cần đối chiếu lại các giả định quan trọng.

### 8.1. “Đã lưu ngữ cảnh” không phải “đã sao lưu bền vững”

Khi kernel chuyển ngữ cảnh luồng, thông tin được giữ trong **trạng thái hoạt động của hệ thống**. Nếu nguồn điện mất hoặc tiến trình bị chấm dứt và bộ nhớ bị thu hồi, không thể mặc định tiếp tục từ vị trí lệnh cũ.

Ngược lại, **checkpoint bền vững** là dữ liệu trạng thái được ghi vào nơi có thể đọc lại sau khi tiến trình cũ biến mất. Việc xây dựng checkpoint cần xác định những gì được ghi, cách ghi nhất quán và cách khôi phục phụ thuộc.

## 9. Pause, Cancel, Stop, Resume, Restart và Restore

Các thao tác này hay bị gom chung vào từ “dừng” nhưng có những mục tiêu khác nhau:

| Thao tác | Mục đích | Có thể tiếp tục đúng ngữ cảnh cũ không? |
|---|---|---|
| **Pause** | Ngừng tiến độ tạm thời theo một hợp đồng được xác định | Có thể, nếu trạng thái và điều kiện cần thiết được giữ |
| **Resume** | Cho phép tiến độ tiếp tục từ trạng thái đang được giữ | Phụ thuộc trạng thái trước đó, thời hạn và tài nguyên còn hợp lệ |
| **Cancel** | Chấm dứt một công việc và dọn dẹp theo chính sách | Thường không tiếp tục cùng một lần chạy; có thể tạo lần thử mới |
| **Stop/Terminate** | Kết thúc tiến trình, dịch vụ hoặc công việc | Không mặc định giữ được ngữ cảnh thực thi để resume |
| **Restart** | Khởi động một lần chạy mới từ đầu hoặc từ dữ liệu đã lưu | Không giống tiếp tục nguyên trạng một tiến trình còn sống |
| **Restore from checkpoint** | Tạo lại công việc từ dữ liệu trạng thái đã lưu | Tiếp tục được phần công việc còn lại nếu dữ liệu/checkpoint đủ và tương thích |
| **Restore VM snapshot** | Khôi phục trạng thái VM theo khả năng snapshot | Có thể khôi phục nhiều trạng thái hạ tầng, nhưng tính nhất quán với hệ thống bên ngoài không tự được bảo đảm |

### 9.1. Tiếp tục sau pause và khởi động lại là hai cơ chế khác nhau

Một ứng dụng tạm dừng trong RAM có thể tiếp tục nhờ các biến, luồng và cấu trúc còn tồn tại. Sau khi tiến trình bị kết thúc, RAM đó không còn là một hợp đồng khôi phục. Nếu muốn tiếp tục sau khi máy khởi động lại, ứng dụng phải ghi được **mốc tiến độ và dữ liệu cần thiết ra nơi lưu bền**, rồi xây lại tài nguyên phù hợp.

Ví dụ, dịch vụ đọc một tệp lớn có thể lưu:

```text
job_id: JOB-1042
input_version: version-17
next_chunk: 125
completed_chunks: 0..124
output_location: storage/report-1042.tmp
checkpoint_version: 2
```

Đây chỉ là ví dụ dữ liệu khái niệm. Khi khôi phục, ứng dụng cần xác nhận đúng phiên bản đầu vào, nội dung đã ghi, quyền truy cập và rằng phần việc trước đó không bị xử lý trùng ngoài ý muốn.

### 9.2. Checkpoint nhất quán

Ghi số “đã xử lý 125 phần” vào dữ liệu bền vững không đủ nếu kết quả phần 125 **chưa thực sự được ghi bền**. Ngược lại, nếu đầu ra đã được gửi nhưng checkpoint chưa cập nhật, chạy lại từ mốc cũ có thể gây **xử lý trùng**.

Để giảm vấn đề này, hệ thống thường cần một hoặc kết hợp nhiều cơ chế:

- Ghi checkpoint **sau điểm hoàn tất đã được xác nhận** theo hợp đồng lưu trữ.
- Gắn **định danh công việc/định danh thao tác** để phát hiện xử lý trùng.
- Thiết kế thao tác **idempotent**: thực hiện lặp lại không làm kết quả sai thêm.
- Dùng giao dịch hoặc giao thức ghi nhận nhất quán khi hệ thống hỗ trợ.
- Kiểm tra phiên bản dữ liệu và xử lý trường hợp trạng thái ngoài tiến trình đã thay đổi.

Vì vậy, câu hỏi “có thể resume không?” thường quan trọng hơn việc chỉ có một nút Resume: **resume từ đâu, với dữ liệu nào và lặp lại điều gì được phép?**

## 10. Đình chỉ cưỡng chế có thể gây rủi ro gì?

Khác với pause hợp tác, đình chỉ một luồng/tiến trình từ bên ngoài có thể xảy ra ở vị trí mà ứng dụng chưa kịp dọn dẹp hoặc chưa đến điểm an toàn.

### 10.1. Giữ khóa và gây bế tắc

Ví dụ:

```text
Luồng A: lấy khóa L → [đang sửa dữ liệu] → sẽ nhả khóa L
                         ^
                         | bị đình chỉ tại đây

Luồng B: cần khóa L → chờ A nhả khóa
```

Nếu chỉ A bị đình chỉ mà B phải đợi khóa do A giữ, B sẽ không tiến triển. Nếu luồng có quyền Resume A lại đang chờ B hoặc phụ thuộc vào chính khóa đó, hệ thống có nguy cơ **deadlock**.

Ngay cả khi cả tiến trình bị đình chỉ, tiến trình khác hoặc dịch vụ bên ngoài có thể vẫn đang chờ một khóa liên tiến trình, kết nối hoặc lease mà tiến trình bị đình chỉ sở hữu. Đình chỉ từ bên ngoài thường phù hợp cho **kiểm tra ngắn hạn hoặc điều khiển chuyên dụng**, nhưng không phải cách thay thế mặc định cho ứng dụng cần pause an toàn ở mức nghiệp vụ.

### 10.2. Đang ghi dữ liệu dở

Ứng dụng có thể bị đình chỉ sau khi ghi một phần dữ liệu nhưng trước khi hoàn tất giao dịch hoặc flush. Khi Resume, kết quả có thể vẫn đúng **nếu những điều kiện liên quan còn phù hợp**; tuy nhiên hệ thống khác có thể đã quan sát dữ liệu một phần, hết hạn yêu cầu hoặc thay đổi trạng thái.

Một ứng dụng muốn công bố “đã tạm dừng an toàn” nên xác định ranh giới mà tại đó dữ liệu đã đạt tính nhất quán cần thiết, thay vì tùy ý ngừng một luồng giữa thao tác.

### 10.3. Tác động tới các thành phần khác

Đình chỉ ứng dụng không đình chỉ toàn bộ thế giới. Trong lúc đó:

- Máy chủ bên kia kết nối mạng có thể đóng phiên do quá hạn.
- Bộ cân bằng tải có thể coi dịch vụ không phản hồi.
- Khóa phân tán/lease có thể hết hiệu lực.
- Lịch tác vụ ở tiến trình khác vẫn được thực hiện.
- Một thông điệp có thể được hệ thống hàng đợi giao lại theo cơ chế xác nhận/timeout.
- Đồng hồ hệ thống và hạn mức của hạ tầng tiếp tục biến đổi theo quy tắc riêng.

Lệnh Resume chỉ **cho phép mã tiếp tục chạy**; nó không hồi sinh một phiên mạng đã bị đóng hoặc tự động khôi phục quyền sở hữu khóa phân tán đã hết hạn.

## 11. Thời gian và thời hạn khi chương trình tạm dừng

Cần phân biệt những khái niệm thường ảnh hưởng trực tiếp đến kết quả sau khi tiếp tục:

| Khái niệm | Dùng để làm gì? | Nguy cơ khi pause kéo dài |
|---|---|---|
| **Elapsed time** | Đo khoảng thời gian thực đã trôi qua | Thời gian công việc nhìn từ bên ngoài vẫn tăng |
| **CPU time** | Đo lượng thời gian CPU dành cho xử lý | Có thể không tăng nhiều khi luồng không được chạy |
| **Timeout** | Giới hạn thời gian chờ cho một thao tác | Có thể hết hạn khi chương trình tạm dừng |
| **Deadline** | Thời điểm muộn nhất mà công việc còn được chấp nhận | Sau resume, kết quả có thể đã quá hạn |
| **Lease/TTL** | Quyền tạm thời hoặc thời gian sống của trạng thái/tài nguyên | Quyền sở hữu có thể đã bị thu hồi hoặc trao cho bên khác |
| **Timer** | Kích hoạt hoạt động sau một khoảng/đến một mốc | Có thể đã đến hạn; cách giao sự kiện sau resume phụ thuộc runtime/OS |

### 11.1. Ví dụ về thời hạn

Giả sử chương trình nhận quyền xử lý một công việc trong **30 giây**. Sau 10 giây, tiến trình bị đình chỉ trong 40 giây rồi tiếp tục. Nếu lease vẫn được tính theo thời gian thực:

- Tổng thời gian trôi qua từ lúc nhận quyền đã vượt 30 giây.
- Hệ thống quản lý có thể đã thu hồi lease và giao việc cho một tiến trình khác.
- Chương trình vừa Resume **không được giả định nó vẫn sở hữu quyền xử lý**.

Đây là nguyên nhân phổ biến của lỗi khó tái hiện: mã ở trong RAM vẫn còn, nhưng **hợp đồng với hệ thống bên ngoài đã thay đổi**.

### 11.2. Đồng hồ nào phù hợp?

Việc đo thời lượng và đặt timeout thường cần một nguồn thời gian không bị ảnh hưởng bởi điều chỉnh lịch dân sự, theo khả năng nền tảng. Tuy nhiên, đồng hồ **monotonic**, đồng hồ thời gian thực, bộ đếm CPU và quy tắc cộng thời gian khi máy ngủ hoặc VM bị đình chỉ **không hoàn toàn giống nhau trên mọi hệ điều hành**.

Trong ứng dụng đa nền tảng, hãy dùng API thời gian theo đúng mục đích, hiểu hợp đồng của runtime/OS và kiểm thử tình huống tạm dừng, ngủ máy, đổi thời gian hệ thống hoặc thay đổi trạng thái VM khi liên quan.

## 12. Các tầng tạm dừng trong hệ điều hành, container và máy ảo

### 12.1. Đình chỉ tiến trình ở hệ điều hành

Một số hệ điều hành hỗ trợ cơ chế tạm ngừng tiến trình/luồng để phục vụ quản trị hoặc gỡ lỗi. Trên nhiều hệ thống Unix-like, ví dụ cơ chế tín hiệu như **SIGSTOP** và **SIGCONT** cho phép điều khiển việc dừng/tiếp tục tiến trình theo quy tắc nền tảng. Nền tảng khác có API hoặc mô hình điều khiển riêng.

Những ví dụ này **không phải lệnh chung cho tất cả phần mềm**. Khi bị dừng, tiến trình không tự chạy mã dọn dẹp ứng dụng để xác nhận “tôi đã tới điểm an toàn”. Nếu muốn dừng một dịch vụ có giao dịch đang thực hiện, nên xem xét giao thức phối hợp ở tầng ứng dụng hoặc dịch vụ quản lý.

### 12.2. Container được “pause” ở tầng hạ tầng

Một số công cụ container hỗ trợ đóng băng nhóm tiến trình bằng cơ chế kernel phù hợp. Khi đó, các tiến trình có thể tạm ngừng được lập lịch nhưng **kernel của host và các dịch vụ bên ngoài vẫn tiếp tục hoạt động**. Tài nguyên, kết nối hoặc bộ định thời có thể chịu tác động khi môi trường bị đóng băng lâu.

Container pause khác với việc gửi **lệnh nghiệp vụ** tới ứng dụng để tạm ngừng xử lý ở một điểm an toàn. Nó cũng không đồng nghĩa tự ghi một checkpoint bền vững để có thể tái tạo container sau khi host mất điện.

### 12.3. VM suspend và snapshot

Ở tầng máy ảo, hypervisor có thể hỗ trợ **đình chỉ VM**, và một số hệ thống còn cho phép lưu trạng thái VM để tiếp tục sau đó. Khả năng lưu RAM, trạng thái CPU ảo, thiết bị ảo hoặc nội dung đĩa phụ thuộc chế độ và sản phẩm.

**Snapshot đĩa** chỉ ghi trạng thái lưu trữ ở mức được hỗ trợ; không mặc nhiên ghi đầy đủ CPU, RAM và trạng thái kết nối. **Snapshot có bộ nhớ** có thể giúp tiếp tục từ một trạng thái gần trước đó, nhưng vẫn cần xem xét tính nhất quán của cơ sở dữ liệu, I/O đang dở và các hệ thống bên ngoài.

Một VM được khôi phục từ snapshot cũ không khiến thời gian, thông điệp đã gửi, trạng thái của một dịch vụ khác hoặc dữ liệu trên kho lưu trữ bên ngoài tự quay về cùng thời điểm.

### 12.4. So sánh theo mục tiêu

| Mục tiêu | Cơ chế nên cân nhắc | Giới hạn quan trọng |
|---|---|---|
| Tạm ngừng một luồng để debugger xem trạng thái | Debugger/OS suspend | Có thể giữ khóa, thay đổi timing và tác động luồng khác |
| Dừng xử lý một tác vụ rồi Resume | Pause hợp tác ở tầng ứng dụng | Phải có điểm an toàn và lưu mốc tiến độ |
| Tạm ngừng nhóm tiến trình container | Cơ chế pause/freeze của nền tảng container | Không dừng các đối tác ngoài container; không tự tạo checkpoint |
| Đình chỉ toàn VM | Hypervisor suspend | Trạng thái thiết bị, mạng, thời gian và khả năng phục hồi phụ thuộc sản phẩm |
| Khôi phục sau tiến trình/máy bị mất | Checkpoint bền vững hoặc trạng thái đã lưu phù hợp | Phải xử lý tương thích và tính nhất quán với ngoại hệ |

Điều cần tránh là lựa chọn một cơ chế chỉ vì cùng mang tên “pause”, trong khi kỳ vọng thực sự là **giữ tiến độ nghiệp vụ an toàn** hay **có thể phục hồi sau sự cố**.

## 13. Quan sát và chẩn đoán trạng thái trong khi chạy

Khi dịch vụ “đứng im”, không nên kết luận ngay là deadlock hay lỗi runtime. Cần quan sát **trạng thái ở đúng tầng**.

| Biểu hiện | Những khả năng cần phân biệt | Hướng kiểm tra |
|---|---|---|
| CPU thấp, không có kết quả mới | Đang chờ I/O, chờ khóa, ứng dụng PAUSED, không có công việc, bị đình chỉ | Trạng thái luồng, log chuyển trạng thái, hàng đợi công việc, I/O |
| CPU cao, không có kết quả mới | Vòng lặp chờ chủ động, tính toán nặng, vòng lặp lỗi, tranh chấp | CPU theo luồng/tác vụ, vị trí thực thi, lượng công việc hoàn tất |
| Pause lâu không xác nhận | Worker chưa đến safe point, thao tác I/O treo, thiếu tín hiệu, worker đã lỗi | Số worker đã xác nhận, thao tác đang dở, timeout |
| Resume không chạy tiếp | Điều kiện chờ chưa được đáp ứng, mất tín hiệu đánh thức, trạng thái không hợp lệ, khóa không được nhả | Log state transition, chờ đồng bộ, owner của khóa |
| Sau resume mất kết nối | Timeout, đối tác đã đóng, lease hết hạn, mạng đổi | Trạng thái socket, deadline, kiểm tra lại phiên/lease |
| Sau resume xử lý trùng | Checkpoint và kết quả không nhất quán, công việc bị giao lại | ID thao tác, log ghi nhận kết quả, cơ chế idempotency |
| Một luồng đình chỉ làm cả tiến trình kẹt | Luồng giữ khóa hoặc tài nguyên cần cho các luồng khác | Đường sở hữu khóa, phụ thuộc giữa luồng và người điều khiển Resume |

### 13.1. Trạng thái công bố phải phản ánh thực tế

Một màn hình quản lý chỉ hiển thị “Paused” khi **đã nhận yêu cầu** sẽ tạo nhận thức sai nếu worker vẫn đang chạy. Nên có hai thông tin tách biệt:

- **Trạng thái mong muốn:** người dùng đã yêu cầu PAUSED.
- **Trạng thái thực tế:** RUNNING, PAUSING hay PAUSED theo xác nhận của các thành phần tham gia.

Trong hệ thống phân tán, trạng thái mong muốn và trạng thái thực tế có thể khác nhau trong một khoảng thời gian; không nên giả định việc thay đổi một trường dữ liệu sẽ dừng tức thì mọi worker.

### 13.2. Các chỉ số hữu ích

Tùy kiến trúc, có thể theo dõi:

- Số công việc RUNNING, PAUSING, PAUSED và thời gian lưu ở mỗi trạng thái.
- Thời gian từ lúc yêu cầu Pause đến khi xác nhận.
- Số worker đang bận, đã đến safe point, chưa phản hồi.
- Số giao dịch/I/O/handle còn mở khi trạng thái công việc là PAUSED.
- Số lần Resume thất bại do timeout, lease hoặc phụ thuộc không còn hợp lệ.
- Tiến độ đã cam kết bền vững so với tiến độ chỉ có trong RAM.

Chỉ số giúp đặt giả thuyết, nhưng phải được đọc cùng hợp đồng runtime, hệ điều hành và ứng dụng đang chạy.

## 14. Kịch bản minh họa: tạm dừng tác vụ xử lý dữ liệu

Giả sử một dịch vụ gồm bốn worker, mỗi worker nhận một khối dữ liệu, chuyển đổi và ghi kết quả vào nơi lưu trữ. Người quản trị muốn tạm dừng để thay đổi cấu hình.

### 14.1. Cách dừng có thể gây lỗi

Người quản trị đình chỉ cưỡng chế toàn bộ tiến trình ngay khi một worker vừa nhận khóa và đang ghi dở. Một dịch vụ bên ngoài chờ kết quả ghi; sau một khoảng, lease xử lý hết hạn. Khi tiếp tục, worker vẫn giữ trạng thái trong RAM nhưng quyền sở hữu công việc đã thuộc về nơi khác. Nếu không kiểm tra, hai bên có thể cùng ghi một kết quả.

Điểm yếu không phải riêng cơ chế lưu ngữ cảnh CPU; vấn đề nằm ở **tính nhất quán của trạng thái ngoài tiến trình** và **quyền sở hữu công việc**.

### 14.2. Cách dừng có phối hợp

Một giao thức phù hợp có thể là:

1. Chuyển trạng thái mong muốn sang **PAUSING** và ngừng giao việc mới.
2. Cho các worker hoàn thành đơn vị xử lý đã nhận hoặc đi tới ranh giới dừng an toàn được quy định.
3. Ghi nhận kết quả đã hoàn thành và mốc tiếp tục theo hợp đồng lưu trữ; trả hoặc xử lý lease, khóa và kết nối theo thiết kế.
4. Chỉ xác nhận **PAUSED** khi những điều kiện đã cam kết đều thỏa.
5. Cập nhật cấu hình trong phạm vi được phép và ghi nhận phiên bản cấu hình mới.
6. Khi Resume, xác minh phiên bản dữ liệu, quyền sở hữu, cấu hình và tài nguyên; khởi động lại những phần việc chưa hoàn thành hoặc tiếp tục đúng mốc.

```mermaid
flowchart TD
    A["RUNNING: đang nhận và xử lý khối dữ liệu"] --> B["Nhận yêu cầu PAUSE"]
    B --> C["PAUSING: ngừng giao việc mới"]
    C --> D{"Mọi worker đã tới safe point?"}
    D -- "Chưa" --> E["Theo dõi / chờ có giới hạn"]
    E --> D
    D -- "Đã" --> F["Ghi mốc / xác nhận trạng thái nhất quán"]
    F --> G["PAUSED"]
    G --> H["Yêu cầu RESUME"]
    H --> I{"Dữ liệu, lease, tài nguyên còn hợp lệ?"}
    I -- "Có" --> J["RUNNING: tiếp tục phần việc cần xử lý"]
    I -- "Không" --> K["Phục hồi / retry có kiểm soát hoặc báo lỗi"]
```

**Chú ý:** vòng chờ trong sơ đồ phải có chính sách hết hạn và xử lý lỗi, không phải vòng chờ vô hạn. Hệ thống còn phải dự phòng trường hợp một worker thất bại hoặc bị hủy trước khi gửi xác nhận.

### 14.3. Câu hỏi kiểm tra cách hiểu

**Câu 1.** Một công việc ở trạng thái PAUSED nhưng vẫn giữ kết nối mạng mở. Điều đó có bất thường không?

Không nhất thiết. Hợp đồng Pause có thể cho phép giữ kết nối, nhưng phải cân nhắc timeout, tài nguyên bị chiếm và việc kết nối có còn dùng được sau khi Resume.

**Câu 2.** Một tác vụ đang đợi một lời gọi I/O bất đồng bộ. Có thể nói toàn bộ ứng dụng đã tạm dừng chưa?

Không thể kết luận như vậy. Runtime có thể tiếp tục phục vụ những tác vụ khác trong khi tác vụ này chờ kết quả.

**Câu 3.** Tiến trình bị dừng 2 phút rồi chạy lại đúng vị trí lệnh cũ. Có bảo đảm token truy cập hoặc lease vẫn còn hiệu lực?

Không. Quyền hạn và thời hạn bên ngoài có thể đã thay đổi; cần kiểm tra hoặc gia hạn theo hợp đồng của hệ thống.

**Câu 4.** Chương trình bị kết thúc và khởi động mới, nhưng có mốc checkpoint lưu trên đĩa. Đây là Resume một tiến trình cũ?

Không. Đây là **khôi phục/khởi động lại công việc từ trạng thái đã lưu**, khác việc tiếp tục ngữ cảnh tiến trình vẫn sống.

**Câu 5.** Tại sao không nên giữ khóa điều khiển suốt lúc PAUSED?

Vì luồng hoặc tác vụ cần thay đổi trạng thái sang RUNNING có thể phải lấy cùng khóa đó, dẫn đến bế tắc hoặc không thể đánh thức worker.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu chính xác hơn |
|---|---|
| “Ứng dụng không dùng CPU nghĩa là đã tạm dừng.” | Có thể đang chờ I/O, chờ khóa, không có công việc, hoặc chưa được lập lịch. |
| “Ready nghĩa là đang chạy.” | Ready là đủ điều kiện chạy; Running là đang được CPU thực thi tại thời điểm quan sát. |
| “Bị ngắt để lập lịch đồng nghĩa có lỗi.” | Preemption là một hoạt động bình thường của hệ điều hành. |
| “Pause bất đồng bộ là dừng toàn bộ tiến trình.” | Một tác vụ có thể nhường quyền trong khi các tác vụ khác vẫn tiến triển. |
| “Đã nhận lệnh Pause nghĩa là mọi worker đã dừng.” | Cần phân biệt yêu cầu PAUSING và xác nhận PAUSED theo hợp đồng. |
| “Đình chỉ tiến trình sẽ tự dọn dẹp và đóng tài nguyên.” | Đình chỉ cưỡng chế không mặc nhiên chạy logic dọn dẹp ứng dụng. |
| “Resume là chạy tiếp và mọi thứ bên ngoài còn nguyên.” | Timeout, lease, kết nối và trạng thái dịch vụ khác có thể thay đổi. |
| “Kernel lưu ngữ cảnh tức là đã có bản sao lưu khôi phục sau mất điện.” | Chuyển ngữ cảnh khác checkpoint lưu bền vững. |
| “Suspend VM, pause container và pause ứng dụng giống nhau.” | Đây là các tầng điều khiển khác nhau với trạng thái và rủi ro khác nhau. |
| “Có checkpoint thì không bao giờ xử lý trùng.” | Cần đồng bộ checkpoint với kết quả đã cam kết và thiết kế idempotency/giao dịch khi cần. |

## 16. Ghi nhớ và áp dụng

Khi nghe câu “chương trình đang tạm dừng”, trước tiên hãy hỏi **đơn vị nào bị dừng**: luồng, tác vụ, tiến trình, container hay VM? Sau đó hỏi **ai điều khiển**: bộ lập lịch hệ điều hành, runtime, mã ứng dụng hay hạ tầng? Cuối cùng xác định **điều kiện để tiếp tục** và liệu trạng thái được giữ còn hợp lệ trong thế giới bên ngoài hay không.

Các cơ chế thường gặp có thể nhớ theo ba nhóm:

1. **Ngừng thực thi tạm thời:** luồng mất lượt CPU, bị đình chỉ hoặc chờ điều kiện; hệ thống lưu đủ ngữ cảnh phù hợp để nó có thể chạy lại.
2. **Ngừng tiến độ có chủ đích:** ứng dụng phối hợp các worker tại điểm an toàn, xác nhận PAUSED và tiếp tục theo máy trạng thái đã thiết kế.
3. **Phục hồi sau khi lần chạy cũ không còn:** checkpoint, snapshot hoặc trạng thái bền vững giúp tạo lại hoạt động, nhưng phải giải quyết tính nhất quán với tài nguyên và hệ thống bên ngoài.

Trong **RUNTIME_FUNDAMENTALS**, ý nghĩa cốt lõi là: **tạm dừng thực thi không đồng nghĩa tạm dừng mọi thay đổi của hệ thống**. Một thiết kế vòng đời chương trình đáng tin cậy cần hiểu rõ **trạng thái nào được giữ, trạng thái nào có thể hết hạn, ai có quyền thay đổi trạng thái và cần kiểm tra điều gì trước khi tiếp tục**. Những nguyên tắc này áp dụng cho chương trình và phần mềm nói chung, không lệ thuộc vào ngôn ngữ lập trình.
