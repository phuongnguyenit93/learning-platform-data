# Phân biệt kết thúc bình thường, thất bại và bị chấm dứt từ bên ngoài

## 1. Một chương trình kết thúc theo những cách nào?

Một chương trình không chỉ có trạng thái “đang chạy” hoặc “đã đóng”. Khi vòng đời thực thi đi đến điểm kết thúc, cần biết **chương trình đã hoàn thành công việc dự kiến, tự dừng vì gặp lỗi, hay bị một thành phần bên ngoài yêu cầu dừng**. Ba tình huống có thể để lại dấu vết, trạng thái dữ liệu và mức độ dọn dẹp rất khác nhau.

Bài học thuộc chương **Vòng đời chương trình** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong phạm vi module này, runtime là các cơ chế phục vụ việc thực thi chương trình và phần mềm nói chung, không gắn với một ngôn ngữ lập trình cụ thể. Runtime có thể khởi tạo trạng thái chạy, điều phối công việc, chuyển tiếp lỗi và thực hiện một phần quy trình kết thúc; hệ điều hành, firmware, bộ giám sát hoặc phần cứng cũng tham gia quản lý vòng đời tùy môi trường.

Ba kết cục cần phân biệt:

- **Kết thúc bình thường (normal termination):** chương trình hoàn thành luồng công việc hoặc chủ động yêu cầu kết thúc theo một đường đi được thiết kế.
- **Kết thúc do thất bại (failure/crash):** chương trình không thể tiếp tục đúng như dự kiến vì lỗi trong xử lý, dữ liệu, tài nguyên hoặc trạng thái thực thi.
- **Bị chấm dứt từ bên ngoài (external termination):** một tác nhân ngoài luồng điều khiển thông thường của chương trình yêu cầu hoặc buộc chương trình dừng, chẳng hạn người vận hành, tiến trình cha, bộ giám sát, hệ điều hành hay sự cố nguồn điện.

Ba nhãn này mô tả **nguyên nhân và cách kết thúc**, không phải lúc nào cũng là ba nhóm loại trừ tuyệt đối. Ví dụ, chương trình gặp lỗi nghiêm trọng khiến hệ điều hành kết thúc tiến trình; nguyên nhân là thất bại bên trong, còn cơ chế chấm dứt được thực hiện từ bên ngoài. Cần ghi nhận cả hai góc nhìn khi phân tích sự cố.

Sau bài này, người học có thể đọc trạng thái và dấu vết kết thúc, phân biệt yêu cầu dừng mềm với chấm dứt cưỡng bức, giải thích phần dọn dẹp nào có thể được đảm bảo, và thiết kế phần mềm chịu được lỗi hoặc bị dừng giữa chừng.

## 2. Các khái niệm cần tách biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Chương trình (program)** | Phần mềm/mã được chuẩn bị để thực hiện một chức năng. Nó có thể chưa chạy. |
| **Tiến trình (process)** | Một thực thể đang được hệ điều hành quản lý khi chương trình chạy trong mô hình có tiến trình. |
| **Luồng (thread)** | Một luồng thực thi bên trong tiến trình; một tiến trình có thể có một hoặc nhiều luồng. |
| **Runtime** | Các cơ chế hỗ trợ thực thi và quản lý vòng đời phần mềm theo mô hình của môi trường. |
| **Yêu cầu kết thúc (termination request)** | Thông báo hoặc yêu cầu một thành phần dừng hoạt động theo quy trình. Nhận yêu cầu chưa có nghĩa đã kết thúc. |
| **Kết thúc (termination)** | Việc thực thể thực thi không còn tiếp tục hoạt động; tài nguyên thuộc quyền quản lý của nó được xử lý theo cơ chế nền tảng. |
| **Mã/trạng thái thoát (exit status/code)** | Thông tin kết quả mà chương trình hoặc môi trường trả lại khi kết thúc, nếu mô hình hỗ trợ. |
| **Nguyên nhân kết thúc (termination reason)** | Lý do hoặc tác nhân dẫn đến kết cục: hoàn tất, lỗi, yêu cầu dừng, hết tài nguyên, mất nguồn… |

**Kết thúc một luồng không nhất thiết kết thúc toàn bộ tiến trình.** Một worker có thể dừng sau khi hoàn tất tác vụ trong khi các luồng khác vẫn tiếp tục. Ngược lại, khi tiến trình bị chấm dứt, các luồng thuộc tiến trình đó thường cũng không còn tiếp tục thực thi. Trong hệ nhúng bare-metal, có thể không có khái niệm tiến trình tách biệt như trên máy tính đa nhiệm; firmware có thể chạy liên tục cho đến khi reset hoặc mất nguồn.

Vì vậy, khi nói “chương trình bị dừng”, hãy xác định **đang nói về hàm/tác vụ, luồng, tiến trình, dịch vụ hay toàn bộ thiết bị**.

## 3. Vòng đời tổng quát từ khởi chạy đến kết thúc

Một tiến trình hoặc thành phần thực thi thường trải qua các giai đoạn: được tạo, khởi tạo, hoạt động, nhận yêu cầu dừng (nếu có), dọn dẹp và kết thúc. Thất bại hoặc chấm dứt cưỡng bức có thể làm bỏ qua một số giai đoạn.

~~~mermaid
stateDiagram-v2
    [*] --> Created: tạo thực thể thực thi
    Created --> Initializing: bắt đầu khởi tạo
    Initializing --> Running: sẵn sàng hoạt động
    Initializing --> Failed: lỗi khởi tạo
    Running --> ShutdownRequested: nhận yêu cầu dừng
    ShutdownRequested --> CleaningUp: chấp nhận dừng mềm
    CleaningUp --> Terminated: hoàn tất dọn dẹp
    Running --> CleaningUp: hoàn thành bình thường
    Running --> Failed: lỗi nghiêm trọng
    Initializing --> ExternallyStopped: bị dừng từ ngoài
    Running --> ExternallyStopped: bị dừng cưỡng bức
    ShutdownRequested --> ExternallyStopped: hết thời hạn dừng mềm
    Failed --> Terminated: ghi nhận kết quả và thu hồi
    ExternallyStopped --> Terminated: nền tảng thu hồi thực thể
    Terminated --> [*]
~~~

Sơ đồ mô tả các trạng thái khái niệm. Một nền tảng cụ thể có thể không biểu diễn đủ mọi trạng thái hoặc có tên gọi khác. **Created, Initializing, Running** mô tả quá trình bắt đầu và hoạt động; **CleaningUp** là khoảng thời gian xử lý việc kết thúc; **Terminated** là trạng thái cuối.

Điểm quan trọng là **đã nhận yêu cầu dừng khác với đã kết thúc**. Trong thời gian shutdown, chương trình có thể ngừng nhận công việc mới, hoàn thành việc đang làm, lưu trạng thái và giải phóng tài nguyên. Nếu tác nhân bên ngoài không thể chờ thêm, nó có thể chuyển sang cách chấm dứt cưỡng bức.

## 4. Kết thúc bình thường: hoàn thành theo đường đi dự kiến

### 4.1. Khi nào được xem là bình thường?

Kết thúc bình thường thường xảy ra khi:

- Chương trình hoàn thành tác vụ chính và không còn công việc cần giữ tiến trình.
- Người dùng chọn thoát và chương trình xử lý yêu cầu thoát hợp lệ.
- Một dịch vụ được yêu cầu dừng mềm và đã hoàn thành quy trình đóng.
- Một tác vụ độc lập hoàn tất, trả kết quả cho bên gọi rồi kết thúc.

Ví dụ, công cụ chuyển đổi một tệp có thể đọc đầu vào, kiểm tra dữ liệu, ghi tệp kết quả, xác nhận ghi thành công rồi trả mã thoát thể hiện thành công. Một dịch vụ máy chủ có thể không kết thúc sau mỗi yêu cầu; nó tiếp tục nhận yêu cầu cho đến khi có chỉ thị shutdown.

### 4.2. Quy trình dừng mềm

Một quy trình kết thúc có kiểm soát thường gồm:

1. **Ngừng nhận việc mới:** không tiếp nhận thêm yêu cầu hoặc tác vụ mới nếu đang đóng dịch vụ.
2. **Xử lý công việc đang dang dở:** hoàn thành, lưu trạng thái có thể tiếp tục hoặc từ chối/hủy theo chính sách.
3. **Đóng các tài nguyên:** hoàn tất ghi dữ liệu, đóng tệp, kết nối, phiên giao tiếp hoặc tài nguyên thiết bị.
4. **Ghi nhận kết quả:** lưu log cần thiết, trạng thái hoàn tất và mã kết quả nếu môi trường hỗ trợ.
5. **Trả quyền điều khiển:** kết thúc luồng/tác vụ chính để runtime và nền tảng hoàn tất quy trình thu hồi.

~~~mermaid
flowchart TD
    A["Hoàn tất công việc hoặc nhận yêu cầu thoát"]
    B["Ngừng nhận công việc mới"]
    C["Hoàn thành / lưu / hủy việc đang chạy theo chính sách"]
    D["Đóng tài nguyên và ghi trạng thái"]
    E["Trả kết quả kết thúc"]
    F["Runtime / OS thu hồi phần tài nguyên còn lại"]
    A --> B --> C --> D --> E --> F
~~~

Không phải chương trình nào cũng cần tất cả bước. Một công cụ nhỏ có thể không có queue hay dịch vụ cần đóng; một hệ thống xử lý giao dịch có thể cần quy trình đóng phức tạp hơn nhiều.

### 4.3. Mã thoát và ý nghĩa thành công

Trong nhiều môi trường tiến trình, chương trình trả một **exit code/status** cho bên khởi chạy hoặc bộ giám sát. Quy ước phổ biến là giá trị 0 biểu thị thành công và giá trị khác 0 biểu thị một dạng không thành công. Tuy nhiên, ý nghĩa chính xác của từng giá trị phụ thuộc ứng dụng và nền tảng; có hệ thống còn phân biệt kết thúc do tín hiệu, ngoại lệ hay mã trạng thái riêng.

Mã thoát chỉ là **một tín hiệu kết quả**, không phải bằng chứng đầy đủ rằng mọi dữ liệu đã được ghi bền vững hoặc mọi tác dụng phụ đã hoàn tất. Chương trình có thể trả thành công sau khi chỉ xếp công việc vào queue; khi đó công việc nền vẫn chưa hoàn tất. Hợp đồng của chương trình phải nói rõ “thành công” nghĩa là đã nhận yêu cầu, đã xử lý xong hay đã lưu bền vững.

## 5. Kết thúc do thất bại: chương trình không thể tiếp tục đúng

### 5.1. Các nguồn thất bại thường gặp

Thất bại có thể xuất phát từ nhiều lớp:

| Nguồn | Ví dụ | Dấu hiệu có thể quan sát |
| --- | --- | --- |
| **Logic ứng dụng** | Dữ liệu không hợp lệ, trạng thái nghiệp vụ không thể xử lý, điều kiện bắt buộc không được đáp ứng. | Kết quả báo lỗi, log nghiệp vụ, mã trạng thái ứng dụng. |
| **Lỗi thực thi** | Truy cập bộ nhớ sai, vi phạm bảo vệ, lỗi runtime nghiêm trọng, assertion thất bại. | Exception/fault, stack trace, mã lỗi hệ thống hoặc crash dump nếu có. |
| **Tài nguyên** | Không cấp phát được bộ nhớ, hết tài nguyên hệ thống, giới hạn quota bị vượt. | Lỗi cấp phát, thông báo hết tài nguyên, tiến trình bị hệ thống kết thúc. |
| **Phụ thuộc bên ngoài** | Dịch vụ dữ liệu không khả dụng, thiết bị I/O lỗi, cấu hình hoặc chứng chỉ sai. | Timeout, lỗi kết nối, lỗi thiết bị, phản hồi thất bại. |
| **Hạ tầng/thiết bị** | Kernel hoặc driver gặp lỗi nghiêm trọng, phần cứng báo lỗi, firmware phát hiện trạng thái không thể phục hồi. | Sự kiện hệ thống, reset, log thiết bị hoặc dấu vết chẩn đoán. |

Không phải mọi lỗi đều phải kết thúc chương trình. Một ứng dụng có thể bắt lỗi của một yêu cầu, trả thông báo thất bại rồi tiếp tục phục vụ yêu cầu khác. Chỉ khi lỗi làm mất khả năng tiếp tục an toàn hoặc chính sách quy định phải dừng thì thực thể thực thi mới kết thúc.

### 5.2. Lỗi được xử lý và lỗi không thể phục hồi

Hãy phân biệt:

- **Lỗi cục bộ có thể xử lý:** một thao tác thất bại nhưng chương trình có thể chuyển sang nhánh thay thế, thử lại có giới hạn hoặc trả lỗi cho bên gọi.
- **Lỗi tác vụ:** một tác vụ thất bại, nhưng tiến trình/worker hoặc dịch vụ vẫn có thể tiếp tục xử lý tác vụ khác.
- **Lỗi nghiêm trọng của tiến trình:** trạng thái thực thi không còn đáng tin cậy, hoặc lỗi không được xử lý dẫn tới runtime/OS chấm dứt tiến trình.
- **Lỗi hệ thống/thiết bị:** phạm vi ảnh hưởng có thể lớn hơn một tiến trình, chẳng hạn kernel panic, reset thiết bị hoặc mất nguồn.

Ví dụ, nếu một tệp đầu vào không hợp lệ, công cụ chuyển đổi có thể báo lỗi cho riêng tệp ấy rồi tiếp tục với tệp khác. Nếu vùng nhớ quan trọng của tiến trình bị hỏng, tiếp tục chạy có thể gây sai dữ liệu hoặc nguy hiểm; nền tảng có thể dừng tiến trình.

### 5.3. Dấu vết kết thúc do thất bại

Khi có thể, hệ thống ghi nhận:

- Loại lỗi và thông điệp chẩn đoán.
- Vị trí phát sinh: thành phần, luồng, tác vụ hoặc bước xử lý.
- Mã thoát, ngoại lệ, tín hiệu hay mã lỗi nền tảng.
- Stack trace, dump hoặc thông tin trạng thái bộ nhớ nếu được cấu hình.
- Mã tương quan để liên kết lỗi với yêu cầu/tác vụ ban đầu.

Những dấu vết này hỗ trợ tìm nguyên nhân, nhưng không phải nền tảng nào cũng tạo được dump hoặc giữ đầy đủ log. Lỗi nghiêm trọng có thể khiến bộ đệm log chưa kịp ghi ra lưu trữ; do đó **không nên dựa vào một thông điệp cuối cùng duy nhất để kết luận toàn bộ diễn biến**.

## 6. Bị chấm dứt từ bên ngoài: ai đó hoặc điều gì đó yêu cầu dừng

### 6.1. Những tác nhân có thể yêu cầu chấm dứt

Một thực thể thực thi có thể bị dừng bởi:

- Người dùng đóng ứng dụng hoặc chọn lệnh thoát.
- Tiến trình cha hoặc công cụ quản lý kết thúc tiến trình con.
- Bộ giám sát dịch vụ yêu cầu dừng để cập nhật hoặc thay thế phiên bản.
- Quản trị viên dừng tiến trình.
- Hệ điều hành kết thúc tiến trình do vượt giới hạn tài nguyên, chính sách hoặc điều kiện hệ thống.
- Nền tảng điều phối thu hồi môi trường chạy hoặc máy ảo/container.
- Watchdog, firmware hoặc phần cứng kích hoạt reset.
- Mất điện, mất nguồn hoặc thiết bị bị ngắt đột ngột.

Không phải mọi tác nhân đều có cùng cách dừng. Có nơi gửi **yêu cầu shutdown có thể xử lý**, có nơi gửi tín hiệu kết thúc, có nơi gọi thao tác cưỡng bức, và có tình huống nguồn điện mất khiến phần mềm không nhận được cơ hội thực hiện bất kỳ mã dọn dẹp nào.

### 6.2. Dừng mềm và dừng cưỡng bức

| Cách dừng | Hành vi mong đợi | Mức đảm bảo dọn dẹp |
| --- | --- | --- |
| **Yêu cầu dừng mềm (graceful shutdown)** | Chương trình nhận thông báo, ngừng nhận việc mới, xử lý phần đang chạy và đóng tài nguyên trong thời hạn cho phép. | Có cơ hội chạy quy trình dọn dẹp, nhưng vẫn có thể thất bại hoặc bị hết thời hạn. |
| **Chấm dứt cưỡng bức (forced termination)** | Nền tảng dừng thực thể thực thi mà không chờ chương trình hoàn tất quy trình của nó. | Không đảm bảo các handler, callback hay bước dọn dẹp cấp ứng dụng/runtime được chạy. |
| **Mất nguồn/reset phần cứng** | CPU ngừng thực thi hoặc khởi động lại theo cơ chế thiết bị. | Không có bảo đảm mã ứng dụng kịp lưu trạng thái hoặc đóng tài nguyên. |

Một kịch bản thường gặp:

~~~mermaid
sequenceDiagram
    participant M as Bộ quản lý / người vận hành
    participant P as Chương trình
    participant O as Hệ điều hành / nền tảng
    M->>P: Yêu cầu shutdown mềm
    P->>P: Ngừng nhận việc mới
    P->>P: Hoàn tất hoặc lưu việc đang chạy
    P->>O: Trả kết quả kết thúc
    O-->>M: Xác nhận thực thể đã kết thúc
    Note over M,O: Nếu hết thời hạn, bộ quản lý có thể yêu cầu dừng cưỡng bức
~~~

Trình tự trong sơ đồ là một trường hợp dừng mềm thành công. Nếu chương trình không phản hồi, bộ quản lý có thể chuyển sang chấm dứt cưỡng bức theo chính sách. **Không nên giả định yêu cầu dừng luôn được chương trình tiếp nhận**, nhất là khi tiến trình đang treo, hỏng bộ nhớ hoặc không còn được CPU cấp thời gian.

### 6.3. Bị dừng từ ngoài không đồng nghĩa với lỗi nội bộ

Một chương trình đang khỏe mạnh có thể bị người dùng đóng theo yêu cầu; đây không nhất thiết là lỗi. Ngược lại, hệ điều hành có thể chấm dứt tiến trình do nó vi phạm giới hạn tài nguyên, dù mã ứng dụng không chủ động gọi lệnh thoát. Một tác nhân bên ngoài có thể là **cơ chế thực thi việc dừng**, trong khi nguyên nhân gốc là lỗi hoặc tình trạng quá tải bên trong.

Khi báo cáo, nên ghi riêng:

1. **Tác nhân/cơ chế:** ai gửi yêu cầu hoặc cơ chế nào thực hiện chấm dứt?
2. **Lý do:** hoàn tất, người dùng yêu cầu, cập nhật, hết tài nguyên, treo, lỗi nghiêm trọng hay mất nguồn?
3. **Cách kết thúc:** mềm, cưỡng bức, crash, reset hay mất điện?
4. **Kết quả:** exit status, tín hiệu, mã lỗi, trạng thái cuối hoặc không có dữ liệu do dừng đột ngột.

## 7. Dọn dẹp tài nguyên: phần nào được bảo đảm?

Đây là khác biệt thực tế rất quan trọng. Khi kết thúc bình thường, chương trình có cơ hội đóng tài nguyên theo đúng trình tự. Khi thất bại hoặc bị dừng cưỡng bức, một phần thao tác dọn dẹp có thể không diễn ra.

| Loại tài nguyên/trạng thái | Kết thúc bình thường có kiểm soát | Thất bại hoặc dừng cưỡng bức |
| --- | --- | --- |
| **Bộ nhớ riêng của tiến trình** | Runtime/OS có thể giải phóng khi thực thể kết thúc. | OS thường thu hồi vùng nhớ thuộc tiến trình khi dọn thực thể; không cần mã ứng dụng tự chạy để giải phóng từng trang riêng. |
| **Handle/descriptor của OS** | Chương trình có thể đóng tường minh để báo hoàn tất và xử lý lỗi. | OS thường thu hồi các handle/descriptor thuộc tiến trình, nhưng thao tác đóng ở cấp ứng dụng không được đảm bảo đã chạy. |
| **Buffer ghi dữ liệu** | Có thể flush và xác nhận theo API trước khi thoát. | Dữ liệu còn trong buffer có thể mất; việc đã gọi ghi chưa chắc dữ liệu đã bền vững trên thiết bị. |
| **Khóa hoặc lease** | Có thể nhả có trật tự. | Khóa gắn với tiến trình có thể được hệ thống thu hồi; khóa logic/lease trong dịch vụ ngoài có thể tồn tại đến khi timeout hoặc được dọn riêng. |
| **Giao dịch/dữ liệu từ xa** | Có thể commit/rollback theo giao thức. | Kết thúc tiến trình không tự hoàn tác thay đổi đã gửi sang hệ thống khác. |
| **Tài nguyên thiết bị** | Có thể gửi lệnh dừng/đặt thiết bị về trạng thái an toàn. | Thiết bị có thể còn ở trạng thái trước đó nếu không có watchdog hoặc cơ chế an toàn độc lập. |
| **Log và báo cáo cuối** | Có cơ hội flush/ghi trạng thái kết thúc. | Log cuối có thể thiếu hoặc chỉ được ghi một phần. |

### 7.1. Thu hồi tài nguyên của OS không đồng nghĩa với cleanup nghiệp vụ

Khi một tiến trình kết thúc, hệ điều hành thường thu hồi tài nguyên **do nó quản lý và gắn với tiến trình** như bộ nhớ riêng, handle hoặc socket. Điều đó không tự xử lý các tài nguyên ở hệ thống khác.

Ví dụ, ứng dụng gửi yêu cầu tạo đơn hàng đến dịch vụ từ xa. Dịch vụ đã lưu đơn thành công nhưng ứng dụng bị dừng trước khi nhận phản hồi. Việc tiến trình ứng dụng kết thúc không xóa đơn hàng đã lưu. Nếu ứng dụng khởi động lại và gửi lại yêu cầu, hệ thống cần cơ chế nhận diện yêu cầu trùng hoặc truy vấn trạng thái trước khi thực hiện lại.

### 7.2. Không phải mọi thủ tục dọn dẹp đều chạy

Các cơ chế như finally, destructor, finalizer, callback thoát hoặc hàm kết thúc có thể hữu ích trong những đường đi bình thường hoặc những loại lỗi mà runtime còn kiểm soát được. Tuy nhiên, **không nên coi chúng là bảo đảm khi tiến trình bị chấm dứt cưỡng bức, crash nghiêm trọng, reset hoặc mất nguồn**.

Thiết kế an toàn cần có khả năng phục hồi từ trạng thái dở dang: ghi dữ liệu theo cách nguyên tử khi cần, dùng transaction, lưu checkpoint, phát hiện lease hết hạn, và kiểm tra trạng thái thực tế sau khi khởi động lại.

## 8. Mã thoát, tín hiệu và dấu vết kết thúc

### 8.1. Mã thoát không kể hết câu chuyện

Trong môi trường tiến trình, exit status thường là một giá trị nhỏ được trả về khi chương trình kết thúc. Bên gọi hoặc bộ giám sát dùng nó để quyết định ghi nhận thành công, thử lại hay báo lỗi. Tuy nhiên:

- Một mã khác 0 có thể biểu thị lỗi đầu vào, lỗi vận hành, yêu cầu dừng hoặc nhiều trạng thái ứng dụng khác.
- Một số hệ thống phân biệt tiến trình tự trả mã thoát với tiến trình bị kết thúc bởi tín hiệu hay ngoại lệ.
- Một bộ quản lý có thể ánh xạ nhiều nguyên nhân khác nhau về cùng một trạng thái tổng quát.
- Khi mất nguồn hoặc reset, có thể không tồn tại exit status để đọc.

Vì vậy, hãy kết hợp mã thoát với log, thông tin bộ giám sát, sự kiện OS, trạng thái tác vụ và dữ liệu lưu bền vững.

### 8.2. Tín hiệu hoặc thông báo kết thúc

Một số hệ điều hành có cơ chế **signal** hoặc thông điệp điều khiển để báo cho tiến trình biết cần dừng, nạp lại cấu hình hay xử lý sự kiện hệ thống. Có loại tín hiệu có thể được chương trình bắt và xử lý; có loại không thể được xử lý theo cách đó hoặc có thể dừng ngay tiến trình. Tên gọi, ngữ nghĩa và hành vi phụ thuộc hệ điều hành.

Không nên đưa một tên tín hiệu hay một mã thoát cụ thể thành quy tắc chung cho mọi nền tảng. Khi phân tích, cần xem tài liệu của hệ điều hành và công cụ giám sát đang dùng.

### 8.3. Bằng chứng cần thu thập

Một báo cáo kết thúc hữu ích nên có:

| Trường thông tin | Câu hỏi trả lời |
| --- | --- |
| Thực thể và phiên bản | Chương trình/tiến trình/tác vụ nào đã kết thúc? |
| Thời điểm | Bắt đầu, nhận yêu cầu dừng và kết thúc lúc nào? |
| Tác nhân | Người dùng, tiến trình cha, OS, supervisor, watchdog hay nguồn điện? |
| Lý do | Hoàn tất, lỗi, hết tài nguyên, cập nhật, timeout hay không rõ? |
| Cách kết thúc | Dừng mềm, cưỡng bức, crash, reset hay mất nguồn? |
| Exit status/reason | Có mã thoát, tín hiệu, mã lỗi hoặc trạng thái cuối nào? |
| Công việc dang dở | Có tác vụ đang chạy, giao dịch chưa xác nhận hay dữ liệu chưa flush? |
| Dấu vết | Log, stack trace, crash dump, sự kiện OS, trạng thái thiết bị. |

Nếu không đủ bằng chứng, nên ghi **“không xác định được nguyên nhân”** thay vì suy luận chỉ từ việc tiến trình không còn tồn tại.

## 9. Dịch vụ và bộ giám sát: kết thúc một lần có thể dẫn đến khởi động lại

Một chương trình chạy như dịch vụ có thể được quản lý bởi supervisor, service manager hoặc bộ điều phối. Thành phần quản lý có thể theo dõi tiến trình, phát hiện nó kết thúc, rồi quyết định khởi động lại, giữ trạng thái lỗi hoặc chuyển lưu lượng sang bản chạy khác.

~~~mermaid
flowchart TD
    A["Supervisor khởi chạy dịch vụ"]
    B["Dịch vụ hoạt động"]
    C{"Dịch vụ kết thúc"}
    D["Ghi nhận exit status / reason"]
    E{"Chính sách phục hồi"}
    F["Khởi động lại"]
    G["Giữ trạng thái lỗi / chờ can thiệp"]
    H["Đánh dấu hoàn tất có chủ đích"]
    A --> B --> C --> D --> E
    E -->|"Lỗi có thể phục hồi"| F --> B
    E -->|"Vượt giới hạn thử lại"| G
    E -->|"Dừng theo kế hoạch"| H
~~~

Việc **tự khởi động lại** không biến lần kết thúc trước thành kết thúc bình thường. Nếu dịch vụ liên tục crash rồi được khởi động lại, đó có thể là vòng lặp lỗi (crash loop). Bộ giám sát cần giới hạn tốc độ thử lại, ghi lại lịch sử và có thể áp dụng khoảng chờ tăng dần để tránh tạo thêm tải.

Khi triển khai phiên bản mới, bộ điều phối thường yêu cầu bản cũ dừng mềm, đợi trong thời hạn, sau đó mới cưỡng bức nếu cần. Một hệ thống cần phục vụ liên tục có thể chạy song song phiên bản cũ và mới trong thời gian chuyển giao. Điều này đặt ra yêu cầu về tương thích dữ liệu, trạng thái dùng chung và việc xử lý yêu cầu đang dang dở.

## 10. Vòng đời trong môi trường nhúng và thiết bị

Không phải phần mềm nào cũng chạy như tiến trình trên một OS đa nhiệm. Firmware của thiết bị nhúng có thể chạy liên tục, được kích hoạt theo ngắt, điều khiển qua RTOS hoặc khởi động lại cùng thiết bị.

| Tình huống | Cách kết thúc có thể gặp | Lưu ý |
| --- | --- | --- |
| **Ứng dụng trên thiết bị có OS** | Tiến trình thoát, lỗi hoặc bị OS/supervisor dừng. | Có thể có exit status và log hệ thống như máy tính thông thường. |
| **Tác vụ trên RTOS** | Một task hoàn tất, tự xóa hoặc bị scheduler/firmware dừng theo API nền tảng. | Task kết thúc không nhất thiết dừng toàn bộ firmware. |
| **Firmware bare-metal** | Vòng lặp chính dừng, chuyển sang trạng thái an toàn, reset hoặc watchdog khởi động lại thiết bị. | Có thể không có process/exit code; trạng thái phần cứng cần được xét riêng. |
| **Mất nguồn** | CPU ngừng thực thi; khi có nguồn trở lại, thiết bị khởi động theo cơ chế reset/boot. | Mã dọn dẹp không chạy; dữ liệu chưa lưu có thể mất hoặc hỏng nếu thiết kế lưu trữ không chịu được mất nguồn. |

### 10.1. Watchdog và trạng thái an toàn

Watchdog là cơ chế giám sát tiến trình hoạt động hoặc tín hiệu sống của hệ thống. Nếu chương trình không còn đáp ứng theo điều kiện cấu hình, watchdog có thể kích hoạt reset hoặc hành động phục hồi. Đây là một tác nhân bên ngoài luồng xử lý thông thường của ứng dụng.

Trong thiết bị điều khiển, chỉ reset chưa chắc đã đủ an toàn. Thiết kế cần xác định thiết bị chấp hành sẽ ở trạng thái nào khi firmware dừng: ngắt nguồn, giữ trạng thái cuối, chuyển về giá trị an toàn hay chờ bộ điều khiển độc lập. Quyết định này phụ thuộc thiết bị và yêu cầu an toàn của sản phẩm.

### 10.2. Khởi động lại không phải phục hồi dữ liệu

Sau reset, chương trình có thể chạy lại nhưng dữ liệu RAM đã mất. Nếu cần tiếp tục công việc, thiết bị phải lưu trạng thái quan trọng vào vùng lưu trữ phù hợp, kiểm tra tính toàn vẹn khi boot và có quy trình phục hồi. Một thao tác ghi flash hoặc bộ nhớ không mất điện có thể vẫn bị gián đoạn giữa chừng; cần thiết kế bản ghi nguyên tử, phiên bản hoặc cơ chế khôi phục.

## 11. Thiết kế phần mềm có thể dừng và khởi động lại an toàn

Không thể ngăn mọi lỗi hoặc mọi yêu cầu dừng từ bên ngoài. Mục tiêu thực tế là **giảm mất mát và đưa hệ thống về trạng thái nhất quán sau khi thực thể thực thi kết thúc**.

### 11.1. Thiết kế quy trình shutdown

- Có điểm tiếp nhận yêu cầu dừng rõ ràng.
- Ngừng nhận công việc mới trước khi đóng tài nguyên.
- Xác định chính sách với công việc đang chạy: hoàn tất, lưu checkpoint, trả lại queue hay hủy.
- Đặt thời hạn cho shutdown để supervisor không phải chờ vô hạn.
- Đóng tài nguyên theo thứ tự phụ thuộc; ghi trạng thái kết thúc khi có thể.
- Cho phép dừng lại nhiều lần mà không làm hỏng trạng thái (shutdown idempotent ở mức phù hợp).

### 11.2. Thiết kế khả năng phục hồi

- Lưu dữ liệu quan trọng theo transaction hoặc thao tác nguyên tử nếu nền tảng hỗ trợ.
- Dùng checkpoint hoặc nhật ký để nhận diện công việc đã hoàn tất đến đâu.
- Đặt mã định danh cho yêu cầu để tránh tạo tác dụng phụ trùng khi retry.
- Có timeout và cơ chế phát hiện tác vụ/lease bị bỏ dở.
- Khi khởi động lại, kiểm tra trạng thái thực tế thay vì giả định lần chạy trước đã kết thúc sạch.
- Ghi log ra nơi đủ bền vững nếu thông tin cần tồn tại sau crash.

### 11.3. Ví dụ: ghi một báo cáo

Một chương trình tạo báo cáo lớn có thể ghi thẳng vào tệp đích. Nếu bị dừng giữa lúc ghi, tệp cuối có thể chỉ chứa một phần nội dung. Một cách thiết kế chịu gián đoạn tốt hơn là ghi vào tệp tạm, xác minh hoàn tất rồi thay thế tên đích bằng thao tác phù hợp của hệ thống tệp. Cách này giảm nguy cơ người dùng nhìn thấy tệp cuối chưa hoàn chỉnh; mức đảm bảo cuối cùng còn phụ thuộc tính nguyên tử và độ bền của hệ thống lưu trữ.

Với dịch vụ từ xa, thay vì chỉ giữ kết quả trong RAM, chương trình có thể lưu trạng thái tác vụ và kết quả ở kho bền vững trước khi báo hoàn tất. Khi khởi động lại, nó có thể tiếp tục hoặc xác nhận tác vụ đã xong. Thiết kế phải xác định rõ điểm commit để tránh xử lý trùng.

## 12. Phân biệt các trường hợp qua ví dụ

| Tình huống | Phân loại chính | Vì sao? |
| --- | --- | --- |
| Công cụ xử lý xong tất cả tệp, ghi kết quả và trả trạng thái thành công. | Kết thúc bình thường. | Công việc dự kiến hoàn tất và chương trình chủ động kết thúc theo đường đi hợp lệ. |
| Ứng dụng gặp lỗi nghiêm trọng khi truy cập bộ nhớ và bị dừng. | Kết thúc do thất bại. | Trạng thái thực thi không thể tiếp tục đúng; OS/runtime có thể thực hiện việc chấm dứt. |
| Người dùng chọn thoát, ứng dụng lưu dữ liệu rồi đóng. | Kết thúc bình thường theo yêu cầu bên ngoài. | Nguồn yêu cầu là người dùng nhưng chương trình hoàn tất quy trình dừng mềm. |
| Quản trị viên buộc dừng tiến trình đang treo. | Bị chấm dứt từ bên ngoài. | Tiến trình không hoàn tất shutdown theo yêu cầu trước khi bị dừng. |
| OS kết thúc tiến trình do vượt giới hạn bộ nhớ. | Chấm dứt bởi OS; nguyên nhân liên quan tài nguyên. | Cần ghi nhận cả tác nhân thực hiện và nguyên nhân gốc. |
| Thiết bị mất nguồn đột ngột khi đang ghi dữ liệu. | Dừng do sự kiện nguồn/phần cứng. | Không có cơ hội bảo đảm chương trình chạy mã dọn dẹp. |
| Dịch vụ chủ động trả lỗi cho một yêu cầu nhưng tiếp tục phục vụ yêu cầu khác. | Lỗi tác vụ/yêu cầu, không phải kết thúc tiến trình. | Một công việc thất bại không đồng nghĩa toàn chương trình kết thúc. |
| Worker hoàn thành tác vụ rồi kết thúc, các worker khác vẫn chạy. | Kết thúc tác vụ/worker. | Phạm vi kết thúc nhỏ hơn tiến trình hoặc toàn dịch vụ. |

## 13. Chẩn đoán khi một chương trình biến mất hoặc tự khởi động lại

Khi một tiến trình không còn tồn tại, không nên kết luận ngay là crash. Hãy lần lượt kiểm tra:

1. **Có yêu cầu dừng được ghi nhận không?** Người dùng, công cụ triển khai hoặc supervisor có yêu cầu shutdown không?
2. **Chương trình có kịp chạy quy trình dọn dẹp không?** Có log “shutdown started”, “shutdown complete” hoặc trạng thái tương đương không?
3. **Có kết quả thoát không?** Exit status, signal, exception, mã lỗi hoặc thông tin hệ thống ghi gì?
4. **Có dấu hiệu tài nguyên bị cạn không?** Bộ nhớ, quota, giới hạn CPU, dung lượng lưu trữ hoặc tài nguyên thiết bị.
5. **Có tác vụ/giao dịch dang dở không?** Queue, transaction, tệp tạm, trạng thái thiết bị hoặc dữ liệu từ xa.
6. **Ai khởi động lại?** Supervisor, hệ điều hành, watchdog hay người vận hành? Chính sách retry có giới hạn không?

Một bảng sự kiện theo thời gian có thể giúp ghép các dấu vết:

~~~text
10:00:00  Tiến trình bắt đầu
10:02:14  Nhận yêu cầu dừng mềm
10:02:14  Ngừng nhận công việc mới
10:02:16  Còn 2 tác vụ đang xử lý
10:02:20  Một tác vụ hoàn tất, một tác vụ quá thời hạn
10:02:24  Bộ quản lý yêu cầu chấm dứt cưỡng bức
10:02:24  Tiến trình kết thúc; không có log cleanup hoàn tất
10:02:28  Supervisor khởi chạy phiên bản mới
~~~

Đây là dữ liệu minh họa. Trong một sự cố thật, cần dùng timestamp và log thực tế; sự vắng mặt của dòng “cleanup complete” chỉ là dấu hiệu, không tự chứng minh chính xác nguyên nhân.

## 14. Tình huống tự kiểm tra

**Tình huống A — Yêu cầu thoát.** Người dùng bấm nút đóng, ứng dụng lưu tài liệu, đóng kết nối và kết thúc thành công. Có phải đây là bị chấm dứt cưỡng bức vì tác nhân yêu cầu dừng nằm bên ngoài? **Không.** Nguồn yêu cầu là bên ngoài nhưng chương trình thực hiện quy trình dừng mềm và kết thúc có kiểm soát.

**Tình huống B — Supervisor hết thời hạn.** Một dịch vụ nhận yêu cầu shutdown nhưng không phản hồi; supervisor chấm dứt cưỡng bức. Có thể giả định mọi callback dọn dẹp đã chạy? **Không.** Chấm dứt cưỡng bức không đảm bảo chương trình có cơ hội chạy các bước cleanup.

**Tình huống C — Một yêu cầu thất bại.** API trả lỗi do đầu vào không hợp lệ nhưng tiến trình vẫn phục vụ yêu cầu khác. Có phải chương trình đã kết thúc do thất bại? **Không.** Yêu cầu/tác vụ thất bại; thực thể chương trình vẫn chạy.

**Tình huống D — Mã thoát bằng 0.** Một tiến trình trả mã 0 sau khi đưa công việc vào queue. Công việc nền đã hoàn tất chưa? **Chưa thể kết luận.** Mã 0 có thể chỉ biểu thị bước tiếp nhận thành công theo hợp đồng của chương trình.

**Tình huống E — OS kết thúc do thiếu bộ nhớ.** Đây là lỗi ứng dụng hay bị dừng từ bên ngoài? **Cần ghi nhận cả hai chiều.** Cơ chế kết thúc do OS thực hiện; nguyên nhân có thể liên quan mức dùng bộ nhớ của ứng dụng, giới hạn môi trường hoặc áp lực tài nguyên toàn hệ thống.

**Tình huống F — Mất điện.** Firmware đang ghi dữ liệu thì thiết bị mất nguồn. Có thể trông đợi hàm kết thúc chạy để đóng tệp? **Không.** Mất nguồn không cho mã ứng dụng cơ hội chạy; dữ liệu phải được bảo vệ bằng thiết kế lưu trữ chịu gián đoạn.

## 15. Ghi nhớ

**Kết thúc bình thường** nghĩa là thực thể thực thi đi đến điểm kết thúc theo một quy trình được thiết kế. **Kết thúc do thất bại** xảy ra khi lỗi khiến chương trình không thể tiếp tục đúng hoặc chính sách yêu cầu dừng. **Bị chấm dứt từ bên ngoài** mô tả tác nhân hoặc cơ chế bên ngoài yêu cầu/buộc thực thể dừng. Một sự cố có thể đồng thời mang nguyên nhân thất bại và cơ chế chấm dứt từ OS.

Hãy luôn tách **yêu cầu dừng, thời gian cleanup, thời điểm thực sự kết thúc, exit status và nguyên nhân gốc**. Dọn dẹp tài nguyên do OS quản lý không đồng nghĩa dữ liệu nghiệp vụ hay tác dụng phụ từ xa được hoàn tác. Một runtime hoặc ứng dụng vững chắc cần xử lý được cả đường kết thúc bình thường lẫn khả năng bị gián đoạn, để khi khởi động lại có thể xác định trạng thái và phục hồi an toàn.
