# Các trạng thái mới tạo, sẵn sàng, đang chạy, chờ và kết thúc

> **Chương:** Tiến trình  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học sử dụng mô hình trạng thái tiến trình quen thuộc để giải thích một đơn vị thực thi được tạo ra, chờ được cấp tài nguyên xử lý, chạy, tạm dừng chờ sự kiện và kết thúc như thế nào. Các hệ thống thực tế có thể dùng tên trạng thái và chi tiết chuyển trạng thái khác nhau.

## 1. Vì sao cần mô hình trạng thái?

Khi một chương trình đã được khởi chạy, nó không nhất thiết liên tục sử dụng CPU cho đến khi kết thúc. Nó có thể phải chờ bộ lập lịch cấp thời gian xử lý, chờ dữ liệu từ tệp hoặc mạng, chờ khóa, chờ một tác vụ khác hoặc chờ bộ định thời. Trong lúc đó, những đơn vị thực thi khác có thể được chạy.

Mô hình trạng thái giúp trả lời những câu hỏi vận hành:

- Một tiến trình đã được tạo nhưng tại sao chưa chạy?
- Vì sao tiến trình đang hoạt động lại không sử dụng CPU?
- Điều gì khiến một tiến trình đang chạy phải nhường CPU?
- Khi thao tác I/O hoàn tất, tiến trình có chạy ngay không?
- Kết thúc thực thi có đồng nghĩa mọi tài nguyên đã được thu hồi không?

Năm trạng thái khái niệm thường dùng là:

1. **New — Mới tạo:** đơn vị thực thi vừa được tạo, còn đang được thiết lập hoặc chờ được đưa vào hệ thống lập lịch.
2. **Ready — Sẵn sàng:** đã đủ điều kiện để chạy, nhưng đang chờ được cấp CPU hoặc năng lực thực thi.
3. **Running — Đang chạy:** hiện đang được cấp năng lực xử lý để thực thi.
4. **Waiting/Blocked — Đang chờ/bị chặn:** chưa thể tiếp tục vì đang chờ một sự kiện hoặc điều kiện khác.
5. **Terminated/Exited — Đã kết thúc:** quá trình thực thi đã kết thúc do hoàn thành, lỗi hoặc bị yêu cầu dừng.

Đây là **mô hình tư duy về vòng đời**, không phải danh sách trạng thái bắt buộc mà mọi hệ điều hành, VM, runtime hay framework đều công khai.

Sau bài học, bạn cần có khả năng:

- Phân biệt trạng thái Ready với Waiting và Running.
- Giải thích những sự kiện làm đơn vị thực thi chuyển từ trạng thái này sang trạng thái khác.
- Hiểu vai trò của scheduler, dispatcher, preemption và hàng đợi chờ.
- Phân biệt trạng thái tiến trình với trạng thái luồng và tác vụ.
- Phân tích việc kết thúc thực thi, thu hồi tài nguyên và ghi nhận kết quả.

## 2. Phân biệt chương trình, tiến trình và đơn vị thực thi

Trước khi học trạng thái, cần xác định đối tượng nào đang mang trạng thái.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Chương trình (program)** | Mã và dữ liệu được chuẩn bị để thực hiện một công việc | Tệp thực thi, module, bytecode hoặc gói mã |
| **Tiến trình (process)** | Một phiên thực thi có ngữ cảnh, tài nguyên và ranh giới quản lý riêng theo mô hình của môi trường | Một dịch vụ đang chạy hoặc một công cụ xử lý tệp |
| **Luồng (thread)** | Một dòng thực thi có thể được lập lịch; trong cùng tiến trình thường chia sẻ phần lớn tài nguyên và không gian địa chỉ | Luồng nhận yêu cầu, luồng nền |
| **Tác vụ (task/job/coroutine)** | Đơn vị công việc do ứng dụng hoặc runtime quản lý | Một tác vụ xử lý yêu cầu, coroutine chờ phản hồi |
| **Worker/executor** | Thành phần nhận và thực hiện tác vụ | Luồng worker hoặc tiến trình worker |

Một chương trình có thể được chạy nhiều lần, tạo ra nhiều tiến trình hoặc nhiều phiên thực thi. Một tiến trình có thể chứa nhiều luồng; một runtime có thể điều phối nhiều tác vụ trên một hoặc vài luồng worker.

**Trạng thái tiến trình** không nhất thiết là trạng thái chi tiết của từng tác vụ bên trong. Ví dụ, một tiến trình máy chủ có thể đang Running vì một luồng đang xử lý CPU, trong khi nhiều tác vụ khác của cùng tiến trình đang chờ I/O. Ở một hệ thống khác, runtime có thể hiển thị trạng thái từng task nhưng không công khai một trạng thái process theo đúng năm tên trên.

## 3. Bản đồ năm trạng thái cơ bản

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: Được tạo và chấp nhận
    Ready --> Running: Được dispatcher cấp CPU
    Running --> Ready: Hết quantum / bị preempt / nhường CPU
    Running --> Waiting: Chờ I/O, khóa hoặc sự kiện
    Waiting --> Ready: Sự kiện chờ hoàn tất
    Running --> Terminated: Hoàn tất / lỗi / bị dừng
    Ready --> Terminated: Bị hủy trước khi chạy tiếp
    Waiting --> Terminated: Bị hủy hoặc kết thúc theo chính sách
    Terminated --> [*]
~~~

Sơ đồ mô tả các chuyển trạng thái thường gặp. Một môi trường thực tế có thể có thêm trạng thái như **Created, Suspended, Stopped, Zombie, Sleeping, Parked** hoặc nhiều trạng thái nội bộ khác. Một số đường chuyển cũng không được hỗ trợ trực tiếp hoặc được triển khai qua nhiều bước.

### Trạng thái không phải là mức độ ưu tiên

Ready không có nghĩa là tiến trình có ưu tiên cao; Waiting không có nghĩa là tiến trình ít quan trọng. **Trạng thái** mô tả điều kiện thực thi hiện tại. **Priority** và chính sách lập lịch mô tả cách hệ thống lựa chọn đơn vị nào được chạy trước trong số các đơn vị đủ điều kiện.

## 4. New — Trạng thái mới tạo

New mô tả một đơn vị thực thi vừa được yêu cầu tạo ra nhưng chưa bước vào trạng thái sẵn sàng chạy theo mô hình đang xét.

Các việc có thể diễn ra trong giai đoạn này:

- Tạo định danh tiến trình hoặc phiên thực thi.
- Thiết lập cấu trúc quản lý trạng thái, quyền và giới hạn tài nguyên.
- Chuẩn bị không gian địa chỉ hoặc ngữ cảnh runtime.
- Nạp ảnh chương trình, module hay biểu diễn cần thực thi.
- Chuẩn bị tham số, môi trường và dữ liệu ban đầu.
- Đăng ký đơn vị thực thi với bộ lập lịch hoặc runtime.

Không phải mọi hệ thống đều làm tất cả các việc này trong trạng thái New. Có môi trường nạp mã trước khi tạo đối tượng process; có môi trường tạo đối tượng trước rồi mới nạp module; có runtime chỉ tạo một task trong một tiến trình đã chạy từ lâu.

### Khi nào New chuyển sang Ready?

Một đơn vị thực thi có thể được xem là Ready khi:

- Các bước thiết lập bắt buộc đã hoàn tất.
- Không có điều kiện chờ bên ngoài ngăn nó bắt đầu.
- Nó đã được đưa vào cơ chế lập lịch hoặc hàng đợi có thể chạy.

Nếu không thể hoàn tất khởi tạo, đơn vị thực thi có thể thất bại ngay trong giai đoạn New. Khi đó cần ghi nhận nguyên nhân, giải phóng tài nguyên đã tạo và báo lỗi cho bên yêu cầu.

### New không đồng nghĩa với “chưa có mã”

Mã có thể đã tồn tại trên đĩa, trong cache, trong bộ nhớ hoặc trong kho module. New nói về **vòng đời của đơn vị thực thi**, không phải trạng thái tồn tại của mã nguồn hay tạo tác.

## 5. Ready — Trạng thái sẵn sàng

Ready có nghĩa là đơn vị thực thi **đủ điều kiện tiếp tục nhưng đang chờ được cấp năng lực xử lý**. Trong mô hình CPU cổ điển, nó đang chờ một lõi CPU và lượt chạy của bộ lập lịch.

Ví dụ:

- Một tiến trình đã được nạp và đăng ký với scheduler, nhưng CPU đang bận với tiến trình khác.
- Một luồng đã hết quantum và bị đưa về hàng đợi Ready.
- Một task trong executor đã có đủ dữ liệu đầu vào và đang chờ worker nhận.

### Ready khác Waiting như thế nào?

Đây là phân biệt quan trọng nhất:

- **Ready:** nếu được cấp CPU/worker ngay, đơn vị thực thi có thể tiếp tục.
- **Waiting:** dù có CPU/worker ngay, nó vẫn chưa thể tiếp tục vì còn thiếu một sự kiện hoặc điều kiện.

Ví dụ, một tiến trình đã đọc xong dữ liệu và đang chờ CPU là Ready. Một tiến trình đang đợi dữ liệu mạng chưa về là Waiting.

### Hàng đợi Ready

Hệ thống có thể duy trì một hoặc nhiều hàng đợi Ready. Scheduler lựa chọn đơn vị tiếp theo theo chính sách:

- **FIFO/FCFS:** lựa chọn theo thứ tự đến.
- **Priority scheduling:** xét mức ưu tiên.
- **Round-robin:** phân chia lượt chạy theo quantum.
- **Multilevel feedback:** điều chỉnh nhóm hoặc mức ưu tiên dựa trên hành vi.

Đây là các ví dụ về chính sách lập lịch, không phải mọi runtime đều dùng chúng. Một runtime cấp task cho worker cũng có thể có hàng đợi riêng, độc lập với scheduler của hệ điều hành.

### Ready không đảm bảo sẽ chạy ngay

Một đơn vị thực thi có thể nằm trong Ready khá lâu do:

- Có nhiều đơn vị khác đang chờ CPU.
- Mức ưu tiên thấp hoặc chính sách công bằng.
- CPU bị giới hạn hoặc chia sẻ với công việc khác.
- Bộ worker có số lượng giới hạn.
- Tài nguyên lập lịch bị phân vùng hoặc bị quota.

Thời gian chờ trong Ready có thể làm tăng độ trễ, dù bản thân tiến trình không bị block bởi I/O.

## 6. Running — Trạng thái đang chạy

Running có nghĩa là đơn vị thực thi đang được cấp năng lực xử lý và các chỉ thị hoặc bước thực thi của nó đang được tiến hành.

Trong mô hình hệ điều hành, một luồng Running đang chiếm một CPU logic trong một khoảng thời gian. Trong runtime cấp task, một task có thể được worker thực thi. Một coroutine có thể được gọi để tiến triển cho đến khi hoàn tất, nhường quyền hoặc chờ một sự kiện.

### Running có thể kết thúc theo nhiều cách

1. **Hoàn tất công việc:** hàm hoặc chương trình kết thúc bình thường.
2. **Chờ một sự kiện:** gọi thao tác I/O đồng bộ, chờ khóa hoặc đợi điều kiện.
3. **Bị preempt:** scheduler thu hồi CPU để cấp cho đơn vị khác.
4. **Tự nhường:** đơn vị thực thi chủ động yield hoặc trả quyền.
5. **Gặp lỗi:** lỗi không được xử lý khiến đơn vị thực thi kết thúc hoặc chuyển sang trạng thái lỗi.
6. **Bị yêu cầu dừng:** runtime, hệ điều hành hoặc bên quản lý yêu cầu hủy.

### Preemption và quantum

Trong hệ thống lập lịch có chia lát thời gian, mỗi đơn vị có thể nhận một khoảng chạy gọi là **time slice/quantum**. Khi quantum hết, scheduler có thể preempt đơn vị đang chạy và đưa nó về Ready nếu nó vẫn còn công việc.

~~~mermaid
flowchart TD
    A["Ready queue"] --> B["Dispatcher chọn đơn vị"]
    B --> C["Running trên CPU"]
    C --> D{"Kết quả lượt chạy"}
    D -->|Còn việc, hết quantum| E["Ready queue"]
    D -->|Chờ I/O hoặc khóa| F["Waiting queue"]
    D -->|Hoàn tất hoặc lỗi kết thúc| G["Terminated"]
    E --> A
    F --> H["Sự kiện hoàn tất"]
    H --> A
~~~

Preemption không đồng nghĩa tiến trình bị lỗi. Đây là cơ chế chia sẻ năng lực xử lý và giúp nhiều đơn vị thực thi có cơ hội tiến triển.

### Đang chạy không đồng nghĩa CPU luôn bận

Ở một số mô hình trừu tượng, Running mô tả task đang được worker thực thi. Nhưng nếu task gọi một thao tác blocking, luồng thực thi có thể chuyển sang trạng thái chờ; runtime có thể tách task khỏi worker hoặc giữ worker bị chặn tùy cách triển khai.

Vì vậy, khi đo hiệu năng, hãy phân biệt:

- Thời gian CPU thực sự tiêu thụ.
- Thời gian thực (wall-clock) từ bắt đầu đến kết thúc.
- Thời gian task ở Ready.
- Thời gian task ở Waiting.
- Thời gian worker hoặc luồng bị block.

## 7. Waiting/Blocked — Trạng thái đang chờ

Waiting hoặc Blocked mô tả một đơn vị thực thi chưa thể tiến triển vì một điều kiện cần chưa xảy ra. Nó không đủ điều kiện để được scheduler cấp CPU và tiếp tục công việc hiện tại.

### Những nguyên nhân chờ phổ biến

| Nguyên nhân | Ví dụ | Điều kiện để rời Waiting |
|---|---|---|
| **I/O** | Chờ đọc tệp, nhận dữ liệu mạng hoặc thiết bị hoàn tất | Kết quả I/O hoặc sự kiện tương ứng được báo |
| **Đồng bộ** | Chờ mutex, semaphore hoặc lock | Khóa được nhả hoặc quyền truy cập được cấp |
| **Điều kiện** | Chờ condition variable hoặc tín hiệu | Điều kiện được báo và đơn vị được đánh thức |
| **Bộ định thời** | Sleep đến một thời điểm | Timer hết hạn |
| **Tác vụ khác** | Chờ task/tiến trình con hoàn tất | Tác vụ được chờ đã kết thúc hoặc trả kết quả |
| **Tài nguyên** | Chờ connection pool, buffer hoặc worker | Tài nguyên được giải phóng/cấp phát |
| **Sự kiện runtime** | Chờ callback, message hoặc completion event | Runtime nhận và xử lý sự kiện |

### Waiting không sử dụng CPU để tiến triển công việc đó

Trong thời gian chờ, hệ thống có thể chạy các đơn vị khác. Đây là lý do I/O bất đồng bộ và các cơ chế chờ sự kiện có thể tăng khả năng sử dụng tài nguyên: worker không cần ngồi chờ nếu runtime có thể lưu trạng thái và thực hiện công việc khác.

Tuy nhiên, **Waiting không phải lúc nào cũng tiết kiệm tài nguyên**. Một thao tác blocking có thể giữ lại một luồng hệ điều hành; một task đang chờ có thể vẫn giữ bộ nhớ, tham chiếu, buffer, kết nối hoặc tài nguyên khác.

### Khi sự kiện hoàn tất, đơn vị thực thi về Ready

Một tiến trình chờ I/O không nhất thiết chuyển thẳng từ Waiting sang Running. Khi dữ liệu sẵn sàng:

1. Thiết bị, kernel hoặc runtime phát hiện sự kiện.
2. Kết quả được ghi nhận và trạng thái chờ được cập nhật.
3. Đơn vị thực thi được đánh thức và chuyển về Ready.
4. Scheduler lựa chọn nó khi có năng lực xử lý.
5. Nó chuyển sang Running và tiếp tục từ vị trí phù hợp.

Việc phân tách này giải thích vì sao “I/O đã hoàn tất” không có nghĩa “chương trình chạy tiếp ngay lập tức”.

### Chờ khác với bận đợi (busy waiting)

**Waiting/Blocked** thường có nghĩa đơn vị thực thi được đưa vào trạng thái chờ và không tiếp tục tiêu thụ CPU để liên tục kiểm tra điều kiện.

**Busy waiting** là vòng lặp liên tục kiểm tra một điều kiện. Nó vẫn đang thực thi và tiêu thụ CPU, dù chưa làm được công việc hữu ích. Busy waiting đôi khi có ích trong vùng rất ngắn hoặc hệ thống đặc thù, nhưng không thể gọi đó là trạng thái Blocked chỉ vì chương trình đang chờ về mặt ý nghĩa.

## 8. Terminated/Exited — Trạng thái kết thúc

Terminated có nghĩa là đơn vị thực thi đã dừng thực hiện công việc và sẽ không tiếp tục chạy theo luồng thực thi đó.

Các nguyên nhân thường gặp:

- Hoàn thành công việc bình thường.
- Trả về từ điểm kết thúc hoặc gửi mã kết quả.
- Gặp lỗi không thể tiếp tục.
- Bị yêu cầu hủy hoặc chấm dứt.
- Bị hệ thống dừng do vi phạm giới hạn hoặc điều kiện vận hành.

### Kết thúc thực thi và thu hồi tài nguyên là hai việc liên quan

Sau khi chương trình kết thúc, môi trường có thể còn phải:

- Ghi nhận mã thoát hoặc trạng thái lỗi.
- Đóng handle, tệp, socket và tài nguyên còn sở hữu.
- Giải phóng bộ nhớ và cấu trúc runtime.
- Thông báo cho tiến trình cha, bộ quản lý hoặc bên gọi.
- Thu thập và lưu kết quả để công cụ khác truy vấn.

Ở một số hệ điều hành, tiến trình con đã kết thúc nhưng vẫn giữ một mục thông tin ngắn hạn để tiến trình cha thu thập trạng thái. Trạng thái này thường được gọi là **zombie** trong mô hình Unix-like. Zombie không còn thực thi mã; nó tồn tại để giữ thông tin kết thúc cho đến khi được thu thập (*reaped*).

Không phải mọi môi trường có khái niệm zombie hoặc quy trình parent/reaper giống nhau. Nhưng bài học chung là **đã kết thúc thực thi không nhất thiết đồng nghĩa mọi dấu vết quản lý đã biến mất ngay lập tức**.

### Mã thoát và nguyên nhân kết thúc

Một mã thoát có thể cho biết thành công/thất bại hoặc phân loại lỗi theo quy ước của ứng dụng. Mã thoát không nhất thiết đủ để xác định nguyên nhân gốc. Khi điều tra, cần ghép mã thoát với log, tín hiệu dừng, sự kiện runtime, giới hạn tài nguyên và trạng thái trước đó.

## 9. Các chuyển trạng thái quan trọng

| Trạng thái hiện tại | Sự kiện | Trạng thái tiếp theo | Ý nghĩa |
|---|---|---|---|
| New | Thiết lập bắt buộc hoàn tất và được chấp nhận lập lịch | Ready | Đã đủ điều kiện chạy |
| New | Nạp/khởi tạo thất bại hoặc bị hủy | Terminated/Failed | Không thể bắt đầu phiên |
| Ready | Scheduler/dispatcher cấp CPU hoặc worker | Running | Bắt đầu tiến triển |
| Running | Hết quantum hoặc bị preempt | Ready | Vẫn còn việc, chờ lượt tiếp |
| Running | Chủ động yield | Ready hoặc trạng thái hàng đợi tương ứng | Nhường quyền thực thi |
| Running | Gặp thao tác blocking hoặc cần sự kiện | Waiting | Chưa thể tiếp tục |
| Waiting | I/O, timer, khóa hoặc sự kiện hoàn tất | Ready | Có thể tiếp tục khi được lập lịch |
| Running | Hoàn tất, lỗi kết thúc hoặc bị dừng | Terminated | Kết thúc thực thi |
| Ready/Waiting | Bị hủy trước khi được chạy lại | Terminated hoặc trạng thái hủy | Không tiếp tục công việc |

### 9.1. Ví dụ timeline

Giả sử một công cụ xử lý tệp cần đọc dữ liệu, tính toán và ghi kết quả:

~~~text
09:00:00.000  New       phiên được tạo
09:00:00.010  Ready     nạp và thiết lập hoàn tất
09:00:00.012  Running   được cấp CPU
09:00:00.020  Waiting   chờ đọc tệp
09:00:00.035  Ready     dữ liệu đọc xong
09:00:00.040  Running   tiếp tục tính toán
09:00:00.060  Ready     bị preempt, còn việc
09:00:00.070  Running   được cấp CPU lần nữa
09:00:00.080  Waiting   chờ ghi kết quả
09:00:00.095  Ready     thao tác ghi hoàn tất
09:00:00.100  Running   hoàn tất xử lý
09:00:00.105  Terminated trả kết quả và kết thúc
~~~

Timeline chỉ là ví dụ minh họa. Thời điểm sự kiện, cách ghi log và trạng thái được công khai phụ thuộc công cụ và runtime.

### 9.2. Vì sao Waiting → Running không phải đường chuyển chuẩn?

Trong mô hình lập lịch CPU cổ điển, khi sự kiện chờ hoàn tất, đơn vị thực thi được đưa về Ready. Sau đó scheduler quyết định khi nào nó được chạy. Điều này tránh giả định rằng một thiết bị vừa báo hoàn tất thì CPU lập tức chuyển sang chạy chính đơn vị đó.

Một runtime cấp task có thể đánh thức task và xếp nó vào hàng đợi worker; ý nghĩa tương tự vẫn tồn tại dù tên trạng thái nội bộ khác.

## 10. Scheduler, dispatcher và hàng đợi

### Scheduler

**Scheduler** quyết định đơn vị thực thi nào được chọn để chạy tiếp. Tùy môi trường, nó có thể xét:

- Mức ưu tiên.
- Thời gian đã chờ.
- Quantum hoặc giới hạn CPU.
- Mức công bằng giữa nhóm công việc.
- Affinity hoặc phân vùng tài nguyên.
- Deadline hoặc loại công việc.

### Dispatcher

**Dispatcher** thực hiện việc chuyển quyền chạy sang đơn vị đã được chọn. Trong mô hình hệ điều hành, nó có thể bao gồm lưu trạng thái đơn vị hiện tại, khôi phục trạng thái đơn vị tiếp theo và chuyển CPU sang ngữ cảnh được chọn. Trong runtime cấp task, dispatcher có thể chọn task và gọi tiếp hàm/coroutine trên worker.

### Hàng đợi Ready và hàng đợi chờ

Một mô hình đơn giản:

~~~mermaid
flowchart LR
    N["New"] --> RQ["Ready queue"]
    RQ --> S["Scheduler"]
    S --> CPU["Running"]
    CPU -->|Preempt / yield| RQ
    CPU -->|Block| WQ["Waiting queue"]
    WQ -->|Event completed| RQ
    CPU -->|Exit| T["Terminated"]
~~~

Hệ thống có thể có nhiều hàng đợi theo CPU, mức ưu tiên, loại sự kiện hoặc nhóm tác vụ. Một task có thể chờ trong hàng đợi event loop, trong khi worker thực thi nó lại thuộc một luồng khác.

## 11. Trạng thái tiến trình và trạng thái luồng/tác vụ

Đây là điểm dễ nhầm khi phân tích ứng dụng nhiều luồng hoặc bất đồng bộ.

### 11.1. Một tiến trình có thể chứa nhiều trạng thái luồng

Ví dụ một tiến trình máy chủ có ba luồng:

| Luồng | Trạng thái | Công việc |
|---|---|---|
| T1 | Running | Đang xử lý một yêu cầu trên CPU |
| T2 | Waiting | Chờ dữ liệu mạng |
| T3 | Ready | Đã có việc nhưng chờ CPU |

Không thể mô tả chính xác tiến trình này bằng cách nói đơn giản “nó đang Waiting”. Ở cấp tiến trình, nó còn hoạt động và có một luồng đang chạy; ở cấp luồng, mỗi luồng có trạng thái riêng.

Trên máy nhiều lõi, nhiều luồng của cùng tiến trình có thể Running đồng thời. Khi đó một tiến trình có thể có nhiều đơn vị thực thi đang chạy trên các CPU logic khác nhau.

### 11.2. Task và coroutine có trạng thái riêng

Một runtime có thể có task với các trạng thái:

~~~text
CREATED -> QUEUED -> RUNNING -> SUSPENDED -> QUEUED -> COMPLETED
~~~

SUSPENDED có thể tương ứng về mặt khái niệm với việc chờ sự kiện, nhưng nó không nhất thiết làm luồng hệ điều hành chuyển sang Blocked. Task được lưu trạng thái và nhường worker; worker có thể nhận task khác.

### 11.3. Không gộp trạng thái của mọi lớp

| Lớp | Trạng thái mô tả | Ví dụ |
|---|---|---|
| Process | Vòng đời phiên thực thi/quản lý tài nguyên | Created, active, exited |
| OS thread | Điều kiện được scheduler hệ điều hành lập lịch | Ready, Running, Blocked |
| Runtime task | Công việc logic được runtime điều phối | Queued, Running, Suspended, Completed |
| I/O request | Trạng thái một thao tác trao đổi dữ liệu | Submitted, Pending, Completed, Failed |

Một task có thể đang chờ I/O trong khi tiến trình và worker vẫn hoạt động. Khi nhận được kết quả, task được xếp lại vào hàng đợi thực thi; trạng thái của request I/O cũng có thể đã Completed trước đó.

## 12. Các trạng thái mở rộng và biến thể

Năm trạng thái cơ bản là đủ để học vòng đời, nhưng hệ thống thực tế có thể chia nhỏ hơn:

| Trạng thái mở rộng | Ý nghĩa thường gặp | Cần phân biệt |
|---|---|---|
| **Suspended** | Đã bị tạm dừng theo yêu cầu quản lý | Có thể chưa đủ điều kiện chạy dù trước đó Ready hoặc Running |
| **Ready Suspended** | Đủ điều kiện chạy nhưng đang bị tạm dừng/đưa khỏi vùng thực thi hiện tại | Không giống Ready thông thường |
| **Blocked Suspended** | Đang chờ sự kiện và đồng thời bị tạm dừng | Cần cả sự kiện lẫn việc tiếp tục mới có thể chạy |
| **Stopped** | Đang bị dừng hoặc chờ thao tác tiếp tục | Ý nghĩa phụ thuộc nền tảng |
| **Zombie** | Đã kết thúc thực thi nhưng thông tin kết thúc chưa được thu thập | Không còn chạy CPU |
| **Degraded** | Trạng thái dịch vụ suy giảm năng lực | Đây thường là trạng thái sức khỏe ứng dụng, không phải trạng thái CPU |
| **Parked** | Task/luồng được giữ lại cho đến khi được đánh thức | Cách dùng tùy runtime |

Tên trạng thái giống nhau giữa hai công cụ không đảm bảo ý nghĩa giống hệt nhau. Khi đọc dashboard hoặc tài liệu hệ điều hành, hãy tra định nghĩa chính xác của trạng thái được báo.

## 13. Đọc số liệu trạng thái để tìm điểm nghẽn

Một ứng dụng phản hồi chậm có thể do nhiều nguyên nhân. Tỷ lệ thời gian ở mỗi trạng thái giúp đặt giả thuyết:

| Quan sát | Giả thuyết có thể có | Cần kiểm chứng thêm |
|---|---|---|
| Ready time cao | Thiếu CPU, nhiều việc cạnh tranh, quota hoặc ưu tiên chưa phù hợp | CPU usage, run queue, quota, số worker |
| Waiting time cao | I/O chậm, khóa tranh chấp, dịch vụ ngoài hoặc timer | Loại sự kiện chờ, I/O latency, lock wait, trace |
| Running time/CPU cao | Công việc tính toán nhiều hoặc vòng lặp tốn CPU | Profiler, số công việc hoàn tất, CPU time |
| New kéo dài | Khởi tạo/nạp mã/phụ thuộc chậm | Startup timeline, loader và dependency logs |
| Terminated bất thường | Lỗi không xử lý, bị hủy, hết tài nguyên hoặc tín hiệu dừng | Exit status, log lỗi, sự kiện hệ thống, memory/CPU limit |

### Ví dụ: Ready cao và Waiting cao khác nhau

- Nếu task liên tục ở Ready, nó đã có thể làm việc nhưng chưa được cấp worker/CPU. Tăng số lần retry I/O không giải quyết được vấn đề lập lịch.
- Nếu task ở Waiting vì chờ phản hồi mạng, thêm CPU có thể không làm thời gian chờ giảm. Cần xem dịch vụ bên ngoài, timeout, kết nối và khả năng xử lý song song.

Một hệ thống có thể có cả hai hiện tượng cùng lúc: nhiều task chờ I/O, nhưng khi chúng đồng loạt sẵn sàng, CPU hoặc worker pool lại trở thành điểm nghẽn.

### Thời gian phản hồi không chỉ là CPU time

Với một yêu cầu:

~~~text
Response time =
    Ready wait
  + Running / CPU work
  + Waiting for I/O or synchronization
  + Runtime and queueing overhead
~~~

Đây là cách phân tích khái niệm. Các khoảng thời gian có thể chồng lấp nếu yêu cầu gồm nhiều tác vụ chạy song song; không nên cộng số đo của các luồng như thể chúng luôn tuần tự.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
|---|---|
| “Ready và Running đều là đang hoạt động nên có thể xem như nhau.” | Ready đang chờ được cấp năng lực thực thi; Running đang được cấp năng lực đó. |
| “Waiting chỉ có nghĩa là chương trình đang ngủ.” | Waiting có thể do I/O, khóa, tài nguyên, sự kiện, timer hoặc tác vụ khác. |
| “I/O hoàn tất thì tiến trình chạy ngay.” | Nó thường trở lại Ready trước, sau đó chờ scheduler/worker. |
| “Waiting luôn giải phóng mọi tài nguyên.” | Nó có thể vẫn giữ bộ nhớ, handle, kết nối và thậm chí một luồng bị block. |
| “Preempt nghĩa là tiến trình bị lỗi.” | Preempt là cơ chế chia sẻ CPU; đơn vị thực thi có thể trở lại Ready bình thường. |
| “Một tiến trình chỉ có một trạng thái cho mọi luồng.” | Mỗi luồng/task có thể có trạng thái riêng; tiến trình chứa nhiều đơn vị thực thi. |
| “Running nghĩa là CPU luôn bận hữu ích.” | Phải đo CPU time và phân biệt thao tác blocking, busy waiting hoặc overhead. |
| “Terminated nghĩa là mọi thông tin đã bị xóa ngay.” | Có thể còn exit status, zombie record hoặc tài nguyên chờ được thu thập. |
| “Năm trạng thái là chuẩn bắt buộc của mọi runtime.” | Đây là mô hình khái niệm; tên và trạng thái thực tế tùy hệ thống. |
| “Tiến trình mới tạo là một chương trình chưa có mã.” | Mã có thể đã tồn tại; New mô tả vòng đời phiên thực thi. |

## 15. Bài tập vận dụng

### Bài 1 — Xác định trạng thái

Một công cụ xử lý dữ liệu trải qua các sự kiện:

1. Runtime tạo phiên và đang thiết lập tham số.
2. Phiên đã sẵn sàng nhưng CPU đang bận.
3. Phiên được cấp CPU và bắt đầu tính toán.
4. Chương trình yêu cầu đọc tệp đồng bộ và phải chờ.
5. Dữ liệu đọc xong, phiên có thể tiếp tục nhưng đang chờ CPU.
6. Scheduler cấp CPU và chương trình tính toán tiếp.
7. Chương trình trả kết quả và kết thúc.

Hãy gán một trạng thái trong năm trạng thái cơ bản cho từng mốc. Giải thích vì sao mốc 4 là Waiting còn mốc 5 là Ready.

**Đáp án định hướng:** New → Ready → Running → Waiting → Ready → Running → Terminated.

### Bài 2 — Phân biệt chờ và bận đợi

Hai chương trình cùng chờ một sự kiện:

- A đăng ký chờ sự kiện và nhường quyền thực thi.
- B lặp liên tục để kiểm tra cờ trạng thái.

Chương trình nào có thể ở Waiting/Blocked? Chương trình nào vẫn Running và tiêu thụ CPU? Nêu trường hợp busy waiting có thể hợp lý và rủi ro khi dùng lâu.

### Bài 3 — Đọc timeline scheduler

~~~text
T0: task A Ready
T1: task A Running
T2: task A bị preempt
T3: task B Running
T4: task A Ready
T5: task A được chọn và Running
T6: task A chờ I/O
T7: I/O hoàn tất
T8: task A Ready
~~~

Trả lời:

1. Sự kiện nào làm A chuyển Running → Ready?
2. Sự kiện nào làm A chuyển Running → Waiting?
3. Vì sao tại T7 A chưa nhất thiết Running?
4. Thời gian A ở Ready có thể phản ánh vấn đề gì?

### Bài 4 — Tiến trình có nhiều luồng

Một tiến trình có bốn luồng:

| Luồng | Trạng thái |
|---|---|
| T1 | Running |
| T2 | Waiting for network |
| T3 | Ready |
| T4 | Waiting for lock |

Hãy giải thích vì sao nói “tiến trình đang Running” có thể đúng ở góc nhìn tổng quát nhưng không mô tả đủ trạng thái của mọi luồng. Nếu T1 kết thúc nhưng T2/T3/T4 còn hoạt động, tiến trình đã Terminated chưa?

### Bài 5 — Chẩn đoán độ trễ

Một dịch vụ có số đo:

| Chỉ số | Giá trị minh họa |
|---|---:|
| Thời gian phản hồi trung vị | 800 ms |
| CPU time cho mỗi yêu cầu | 40 ms |
| Ready wait | 120 ms |
| Waiting for I/O | 500 ms |

Hãy đưa ra giả thuyết ban đầu về điểm nghẽn và liệt kê ít nhất ba dữ liệu cần thu thập thêm. Không kết luận toàn bộ độ trễ đến từ I/O nếu chưa biết cách đo, các khoảng thời gian có chồng lấp hay không và phần overhead còn lại.

### Bài 6 — Kết thúc và thu hồi

Một tiến trình con đã trả mã thoát nhưng tiến trình cha chưa thu thập trạng thái. Hãy giải thích khác biệt giữa **kết thúc thực thi** và **được thu hồi hoàn toàn** trong mô hình có zombie/reaping. Mô tả vì sao cần xử lý trạng thái kết thúc của tiến trình con.

## 16. Checklist khảo sát trạng thái thực thi

Khi gặp một chương trình, tiến trình hoặc runtime mới, hãy hỏi:

1. **Đơn vị nào mang trạng thái?** Process, OS thread, runtime task, coroutine hay I/O request?
2. **New được định nghĩa ở đâu?** Những bước nạp và thiết lập nào đã hoàn tất?
3. **Ready có nghĩa gì?** Đơn vị đã đủ điều kiện chạy hay còn chờ tài nguyên khác?
4. **Running được đo ở lớp nào?** CPU của hệ điều hành, worker của runtime hay task đang được gọi?
5. **Waiting đang chờ điều kiện gì?** I/O, lock, timer, tài nguyên hay sự kiện?
6. **Sự kiện nào đánh thức đơn vị thực thi?** Nó trở lại hàng đợi nào và ai lập lịch tiếp?
7. **Preemption/yield xảy ra theo quy tắc nào?** Có quantum, priority, quota hoặc deadline không?
8. **Terminated có nghĩa gì trong hệ thống này?** Exit status, cleanup và reaping được xử lý thế nào?
9. **Có trạng thái mở rộng không?** Suspended, zombie, parked, degraded hoặc trạng thái riêng của runtime?
10. **Dữ liệu quan sát có tách thời gian CPU, Ready và Waiting không?** Đơn vị đo và phạm vi của từng chỉ số là gì?

Mô hình **New → Ready → Running → Waiting/Ready → Terminated** giúp diễn giải vòng đời một đơn vị thực thi. Điều quan trọng là xác định đúng **đối tượng đang được mô tả, sự kiện gây chuyển trạng thái và lớp runtime/hệ điều hành chịu trách nhiệm**. Khi phân biệt được những yếu tố đó, ta có thể giải thích vì sao chương trình chờ, vì sao chưa được chạy, khi nào nó tiếp tục và điều gì còn tồn tại sau khi thực thi kết thúc — bất kể mã được viết bằng ngôn ngữ nào.
