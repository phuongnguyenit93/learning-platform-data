# Ngắt phần cứng, ngoại lệ bộ xử lý và công việc trì hoãn trong nhân

CPU không chỉ chạy lần lượt các lệnh của chương trình. Trong lúc chương trình đang thực thi, thiết bị có thể cần CPU xử lý dữ liệu mới, bộ xử lý có thể phát hiện một điều kiện đặc biệt khi thực hiện lệnh, hoặc bộ định thời có thể báo đã đến lúc lập lịch lại. Những sự kiện này được đưa vào hệ điều hành thông qua **ngắt (interrupt)** và **ngoại lệ (exception)**.

Khi sự kiện xảy ra, CPU tạm dừng luồng thực thi hiện tại và chuyển sang mã xử lý của nhân. Tuy nhiên, không phải công việc nào cũng nên làm ngay trong ngữ cảnh ngắt: một số thao tác cần chờ I/O, lấy mutex hoặc xử lý lượng dữ liệu lớn. Nhân hệ điều hành vì vậy cung cấp các cơ chế **công việc trì hoãn (deferred work)** để phần xử lý nặng tiếp tục ở ngữ cảnh phù hợp.

## 1. Ngắt và ngoại lệ là gì?

Ngắt và ngoại lệ đều làm thay đổi luồng thực thi bình thường để CPU chuyển tới một trình xử lý sự kiện. Khác biệt cơ bản nằm ở nguyên nhân và thời điểm phát sinh:

- **Ngắt phần cứng (hardware interrupt):** thường là sự kiện bất đồng bộ do thiết bị hoặc bộ điều khiển ngắt phát ra. Nó có thể xảy ra giữa hai lệnh mà chương trình đang thực hiện.
- **Ngoại lệ bộ xử lý (processor exception):** thường phát sinh đồng bộ khi CPU thực hiện một lệnh hoặc phát hiện điều kiện liên quan tới lệnh đó, ví dụ chia cho 0 hoặc truy cập trang nhớ chưa được ánh xạ.
- **Ngắt phần mềm hoặc cơ chế gọi hệ thống:** chương trình chủ động yêu cầu chuyển quyền điều khiển vào nhân bằng một lệnh hoặc cơ chế kiến trúc. Tùy kiến trúc, thao tác này được mô tả như trap, software interrupt hoặc system-call instruction.

| Đặc điểm | Ngắt phần cứng | Ngoại lệ bộ xử lý |
| --- | --- | --- |
| Nguồn phát sinh | Thiết bị, timer hoặc interrupt controller | CPU phát hiện khi thực hiện lệnh |
| Quan hệ với lệnh đang chạy | Bất đồng bộ; không nhất thiết do lệnh hiện tại gây ra | Đồng bộ với lệnh hoặc điều kiện thực thi cụ thể |
| Ví dụ | Card mạng nhận gói tin, timer hết hạn, thiết bị hoàn tất DMA | Page fault, chia cho 0, breakpoint, lệnh không hợp lệ |
| Mục tiêu xử lý | Phục vụ thiết bị, cập nhật thời gian hoặc điều phối CPU | Xử lý lỗi, điều kiện đặc biệt hoặc chuyển sang dịch vụ nhân |

Ngắt bất đồng bộ thường được xử lý tại ranh giới lệnh do CPU quy định. Ngoại lệ gắn với lệnh cụ thể nên CPU phải cung cấp đủ thông tin để hệ điều hành xác định lệnh hoặc điều kiện gây ra ngoại lệ.

## 2. Các loại ngoại lệ: fault, trap và abort

Trên kiến trúc x86, ngoại lệ thường được phân loại thành **fault**, **trap** và **abort**. Cách phân loại này giúp hiểu CPU sẽ báo vị trí lệnh nào và hệ điều hành có thể tiếp tục chương trình ra sao.

- **Fault:** được báo trước khi lệnh hoàn tất về mặt kiến trúc. Địa chỉ lệnh lưu lại thường trỏ tới lệnh gây fault, vì vậy sau khi hệ điều hành xử lý điều kiện, CPU có thể thử thực hiện lại lệnh đó. Page fault là ví dụ điển hình.
- **Trap:** được báo sau khi lệnh liên quan đã thực thi. Địa chỉ lệnh lưu lại thường trỏ tới lệnh tiếp theo. Breakpoint là ví dụ thường gặp trong gỡ lỗi.
- **Abort:** báo một lỗi nghiêm trọng mà vị trí hoặc trạng thái thực thi có thể không đủ tin cậy để tiếp tục bình thường. Machine check là ví dụ trên x86.

Ví dụ, khi tiến trình truy cập một trang nhớ hợp lệ nhưng chưa được nạp vào RAM, CPU phát sinh page fault. Kernel có thể nạp trang từ bộ nhớ phụ hoặc cấp phát trang mới, cập nhật page table rồi cho tiến trình chạy lại lệnh. Ngược lại, nếu tiến trình truy cập vùng nhớ không có quyền, kernel có thể gửi tín hiệu như `SIGSEGV` thay vì sửa lỗi và tiếp tục.

Các tên gọi và chi tiết lưu trạng thái phụ thuộc kiến trúc. Không phải mọi kiến trúc đều dùng đúng thuật ngữ fault/trap/abort theo cách x86 sử dụng.

## 3. Ví dụ về các sự kiện CPU thường gặp

| Sự kiện | Loại điển hình | Cách hệ điều hành có thể xử lý |
| --- | --- | --- |
| Page fault | Fault | Ánh xạ trang, nạp trang từ đĩa, copy-on-write hoặc báo lỗi truy cập. |
| Chia số nguyên cho 0 | Fault trên x86 | Chuyển thành tín hiệu hoặc ngoại lệ ngôn ngữ tùy môi trường. |
| Breakpoint | Trap | Dừng tại điểm gỡ lỗi và trao quyền cho debugger. |
| Lệnh không hợp lệ | Fault trên x86 | Báo lỗi tiến trình hoặc xử lý theo chính sách hệ thống. |
| Machine check | Thường thuộc nhóm abort trên x86 | Ghi nhận lỗi phần cứng; có thể cô lập CPU/bộ nhớ hoặc dừng hệ thống. |
| System call | Chuyển vào kernel có chủ đích | Kiểm tra tham số và thực hiện dịch vụ nhân được yêu cầu. |

Một system call không phải lỗi của chương trình. Nó là một điểm chuyển quyền có chủ đích để ứng dụng yêu cầu dịch vụ mà chỉ kernel có quyền thực hiện, chẳng hạn tạo tiến trình, đọc tệp hoặc gửi dữ liệu qua socket.

## 4. Phần cứng đưa ngắt tới CPU như thế nào?

Thiết bị thường không tự quyết định CPU nào sẽ xử lý sự kiện. Một **interrupt controller** nhận tín hiệu hoặc thông điệp ngắt, áp dụng chính sách ưu tiên và định tuyến sự kiện tới CPU phù hợp.

Trên các hệ thống PC x86 hiện đại, các thành phần thường gặp gồm:

- **Local APIC:** nhận và quản lý các ngắt được định tuyến tới một CPU logic cụ thể, đồng thời hỗ trợ một số ngắt nội bộ và timer.
- **I/O APIC:** nhận các đường ngắt từ thiết bị kiểu pin-based và định tuyến chúng tới local APIC phù hợp.
- **MSI/MSI-X:** thiết bị phát ngắt bằng cách gửi một thông điệp ghi tới địa chỉ được cấu hình, thay vì kéo một đường tín hiệu ngắt vật lý. MSI-X hỗ trợ nhiều vector hơn và cấu hình linh hoạt hơn MSI.

Trên hệ thống ARM, **Generic Interrupt Controller (GIC)** đảm nhiệm việc nhận, ưu tiên và phân phối ngắt tới các lõi CPU. Tên gọi và cấu trúc bộ điều khiển khác nhau, nhưng mục tiêu chung là quản lý sự kiện và định tuyến chúng tới CPU xử lý.

### Vector ngắt và IRQ không nhất thiết là một số

CPU thường nhận diện loại sự kiện qua một **vector** hoặc mã sự kiện. Trên x86, IDT (Interrupt Descriptor Table) ánh xạ vector tới entry point của trình xử lý. IRQ là số định danh ngắt ở lớp thiết bị hoặc interrupt controller. Kernel có thể ánh xạ một IRQ sang vector CPU; hai con số này không nhất thiết giống nhau.

Vì vậy, khi đọc log hoặc tài liệu phần cứng, cần phân biệt IRQ line, interrupt vector và số thứ tự handler mà kernel hiển thị.

### Ngắt edge-triggered và level-triggered

Hai cách báo hiệu thường gặp:

- **Edge-triggered:** ngắt được nhận diện khi tín hiệu có cạnh chuyển trạng thái. Nếu sự kiện xuất hiện trong lúc ngắt bị che hoặc xử lý chưa đúng, thiết kế phần cứng/driver phải bảo đảm sự kiện không bị bỏ sót.
- **Level-triggered:** ngắt được duy trì ở mức kích hoạt cho tới khi thiết bị được phục vụ hoặc trạng thái yêu cầu ngắt được xóa. Nếu handler không xử lý hoặc không xác nhận đúng, CPU có thể nhận lại ngắt liên tục.

Driver phải tuân theo quy tắc của thiết bị và interrupt controller để xác nhận hoặc xóa nguồn ngắt. Việc gửi EOI (End Of Interrupt) cho controller và việc xóa trạng thái ngắt bên trong thiết bị là hai thao tác có thể khác nhau; thứ tự đúng phụ thuộc phần cứng và driver.

## 5. CPU chuyển sang trình xử lý như thế nào?

Khi nhận một ngắt hoặc ngoại lệ, CPU dùng thông tin vector hoặc loại sự kiện để tìm entry point của handler. CPU lưu một phần trạng thái cần thiết theo kiến trúc, chuyển mức đặc quyền nếu cần và chuyển điều khiển tới mã nhân.

Trên x86, bảng IDT mô tả entry cho các vector. Entry có thể là interrupt gate hoặc trap gate với quy tắc khác nhau về trạng thái cho phép ngắt. Kernel entry code tiếp tục lưu các thanh ghi cần thiết, thiết lập ngữ cảnh nhân rồi gọi handler phù hợp.

Luồng khái quát:

```mermaid
flowchart TD
    A[Thiết bị phát sự kiện] --> B[Interrupt controller nhận và định tuyến]
    B --> C[CPU nhận vector ngắt]
    C --> D[CPU chuyển tới entry của kernel]
    D --> E[Kernel lưu trạng thái cần thiết]
    E --> F[Interrupt handler / top half]
    F --> G{Có công việc cần trì hoãn?}
    G -->|Không| H[Hoàn tất, xác nhận ngắt và trở về]
    G -->|Có| I[Đưa công việc vào hàng đợi]
    I --> H
    I --> J[Softirq / workqueue / IRQ thread]
    J --> K[Xử lý phần việc còn lại]
```

Đây là mô hình khái quát. Một số sự kiện như exception đồng bộ không đi qua interrupt controller; CPU tạo ngoại lệ trực tiếp. Đường vào kernel và cách lưu trạng thái cũng khác giữa x86, ARM và các kiến trúc khác.

## 6. Interrupt handler cần làm gì?

**Interrupt handler** (trình xử lý ngắt) là mã nhân được gọi để xử lý một sự kiện ngắt. Phần chạy ngay trong ngữ cảnh ngắt thường được gọi là **top half**.

Handler thường thực hiện các việc ngắn và cần thiết ngay:

1. Xác định thiết bị hoặc nguồn ngắt có thực sự cần xử lý hay không.
2. Đọc trạng thái thiết bị và lấy thông tin tối thiểu cần thiết.
3. Xác nhận hoặc xóa nguồn ngắt theo yêu cầu của phần cứng.
4. Ghi nhận sự kiện, cập nhật cấu trúc dữ liệu hoặc đưa phần việc còn lại vào hàng đợi.
5. Trả về để kernel tiếp tục điều phối CPU.

Ví dụ, card mạng có thể báo rằng một hàng đợi nhận đã có gói tin. Handler có thể xác nhận nguồn ngắt và lên lịch cho cơ chế NAPI xử lý một lô gói tin sau đó. Việc phân tích giao thức và xử lý nội dung gói tin không nên làm toàn bộ trong hard interrupt handler.

### Vì sao handler phải ngắn?

Trong khi CPU đang xử lý ngắt, một số ngắt khác có thể bị che hoặc bị trì hoãn tùy loại ngắt và chính sách kernel. Handler kéo dài làm tăng **interrupt latency** cho sự kiện khác, có thể khiến thiết bị tràn buffer hoặc làm giảm khả năng đáp ứng của hệ thống.

Một handler nhanh giúp:

- Giảm thời gian CPU bị giữ trong ngữ cảnh ngắt.
- Giảm nguy cơ bỏ lỡ sự kiện từ thiết bị tốc độ cao.
- Cho phép scheduler và các tiến trình khác có cơ hội chạy sớm hơn.
- Giảm thời gian giữ khóa và nguy cơ tranh chấp giữa CPU.

## 7. Những điều không nên làm trong hard interrupt context

Hard interrupt handler chạy trong ngữ cảnh đặc biệt của kernel, không phải một tiến trình bình thường. Trong Linux, handler loại này thường không được phép ngủ (sleep) hoặc chờ một thao tác có thể block.

Tránh thực hiện các việc sau trong hard IRQ handler:

- Gọi hàm có thể ngủ hoặc chờ I/O hoàn tất.
- Lấy mutex hoặc semaphore dạng có thể block.
- Chờ một tiến trình hay worker khác hoàn thành.
- Thực hiện vòng lặp dài hoặc xử lý lượng dữ liệu lớn.
- Giữ khóa quá lâu hoặc thực hiện thao tác cấp phát không phù hợp với ngữ cảnh nguyên tử.

Nếu cần đồng bộ với mã tiến trình có thể chạy trên CPU khác, driver thường dùng spinlock hoặc cơ chế đồng bộ phù hợp. Khi cùng một dữ liệu được truy cập từ cả process context và hard IRQ context, có thể cần biến thể khóa có lưu trạng thái ngắt như `spin_lock_irqsave()` để tránh deadlock do handler ngắt ngược đoạn mã đang giữ khóa.

Các quy tắc chính xác phụ thuộc kernel và API. Nguyên tắc quan trọng là phải biết mã đang chạy trong hard IRQ, softirq hay process context trước khi gọi hàm có thể ngủ.

## 8. Công việc trì hoãn trong nhân (deferred work)

Nhiều sự kiện cần một phản ứng tức thì để xác nhận phần cứng, nhưng phần xử lý chính có thể mất nhiều thời gian hơn. **Deferred work** tách phần việc tối thiểu trong handler khỏi phần việc còn lại.

Ví dụ khi card mạng nhận dữ liệu:

- Hard IRQ xác nhận sự kiện và thông báo rằng hàng đợi nhận cần được xử lý.
- Kernel lên lịch một cơ chế xử lý trì hoãn.
- Phần xử lý trì hoãn lấy các descriptor và gói tin, cập nhật trạng thái hàng đợi rồi chuyển dữ liệu lên lớp mạng.

Tách công việc giúp handler ngắn, giảm độ trễ và cho phép kernel gom nhiều sự kiện thành một lượt xử lý. Tuy nhiên, cơ chế deferred work cũng cần quản lý hàng đợi, thứ tự, đồng bộ và áp lực tải.

## 9. Các cơ chế deferred work phổ biến trong Linux

Linux có nhiều cơ chế thực thi công việc sau khi handler ngắt kết thúc. Chúng khác nhau về ngữ cảnh, khả năng ngủ và cách lập lịch.

| Cơ chế | Ngữ cảnh chạy | Có thể ngủ? | Công dụng điển hình |
| --- | --- | --- | --- |
| Hard IRQ handler | Ngữ cảnh ngắt cứng | Không | Xác nhận sự kiện, xử lý tối thiểu, lên lịch phần việc khác. |
| Softirq | Ngữ cảnh softirq/atomic | Không | Xử lý công việc cần độ trễ thấp và có thể chạy với tải cao, ví dụ một số phần của mạng. |
| Tasklet | Được thực thi dựa trên softirq | Không | Cơ chế bottom half lịch sử cho công việc ngắn; cùng một tasklet được tuần tự hóa khi chạy. |
| Workqueue | Ngữ cảnh worker thread | Có | Công việc có thể ngủ, chờ I/O hoặc dùng mutex. |
| Threaded IRQ | Ngữ cảnh kernel thread | Có trong thread handler | Xử lý ngắt cần phần việc dài hơn hoặc cần thao tác có thể ngủ. |
| NAPI poll | Thường chạy trong softirq context hoặc cơ chế poll được điều phối | Không trong phần poll nguyên tử thông thường | Gom và xử lý lô gói tin mạng theo budget. |

### Softirq

**Softirq** là cơ chế bottom half có mức ưu tiên và cách thực thi được kernel quản lý. Softirq thường dùng cho những công việc cần phản hồi nhanh, có thể chạy trên nhiều CPU và phải được thiết kế an toàn khi truy cập dữ liệu đồng thời.

Softirq chạy trong ngữ cảnh nguyên tử nên không được ngủ. Nếu khối lượng công việc kéo dài, Linux có thể chuyển phần xử lý sang kernel thread `ksoftirqd` để tránh giữ CPU quá lâu trong ngữ cảnh softirq.

### Tasklet

**Tasklet** là một cơ chế xây dựng trên softirq, từng được dùng rộng rãi để trì hoãn phần việc ngắn của driver. Cùng một tasklet không chạy đồng thời trên nhiều CPU, nhưng các tasklet khác nhau có thể chạy song song. Tasklet không được ngủ và không phù hợp cho công việc cần chờ lâu.

Tasklet vẫn xuất hiện trong mã kernel và tài liệu cũ. Khi thiết kế driver mới, cần cân nhắc liệu softirq, workqueue, threaded IRQ hoặc một cơ chế chuyên biệt có phù hợp hơn không; lựa chọn phụ thuộc loại công việc và phiên bản kernel.

### Workqueue

**Workqueue** đưa công việc vào hàng đợi để một hoặc nhiều kernel worker thread thực hiện. Vì worker chạy trong process context, hàm xử lý có thể ngủ, lấy mutex, chờ I/O hoặc thực hiện thao tác kéo dài hơn.

Ví dụ, handler ngắt chỉ ghi nhận sự kiện rồi gọi `schedule_work()`. Worker sau đó đọc trạng thái mở rộng của thiết bị, gửi lệnh quản lý hoặc chờ tài nguyên cần thiết.

Workqueue có chi phí lập lịch và chuyển ngữ cảnh. Không nên đưa mọi thao tác nhỏ vào workqueue nếu có thể xử lý nhanh hơn trong cơ chế phù hợp; cần chọn hàng đợi và mức đồng thời dựa trên yêu cầu.

## 10. Threaded interrupt

Linux hỗ trợ **threaded IRQ** để tách một phần handler chạy trong hard IRQ khỏi phần xử lý chạy trong kernel thread. Driver có thể cung cấp một primary handler ngắn và một thread function.

Luồng khái quát:

1. Primary handler chạy trong hard IRQ context, kiểm tra nguồn ngắt và thực hiện thao tác tối thiểu.
2. Nếu cần xử lý thêm, handler trả `IRQ_WAKE_THREAD`.
3. Kernel đánh thức IRQ thread tương ứng.
4. Thread function chạy trong process context và có thể thực hiện công việc có thể ngủ.

Ví dụ API (đã lược bỏ phần khởi tạo thiết bị và xử lý lỗi):

```c
static irqreturn_t device_irq_top(int irq, void *data)
{
    struct device_state *dev = data;

    if (!device_has_pending_irq(dev))
        return IRQ_NONE;

    acknowledge_minimal_irq(dev);
    return IRQ_WAKE_THREAD;
}

static irqreturn_t device_irq_thread(int irq, void *data)
{
    struct device_state *dev = data;

    process_device_events(dev); /* Có thể ngủ nếu API cho phép */
    return IRQ_HANDLED;
}

/* Trong bước đăng ký driver: */
request_threaded_irq(irq, device_irq_top, device_irq_thread,
                     IRQF_ONESHOT, "example-device", dev);
```

`IRQF_ONESHOT` thường được dùng khi cần giữ nguồn ngắt bị che trong lúc thread handler xử lý, theo ngữ nghĩa của loại IRQ và controller. Driver phải tuân theo cách xác nhận ngắt của thiết bị; ví dụ trên chỉ minh họa cấu trúc API, không phải mã dùng trực tiếp cho phần cứng bất kỳ.

Threaded IRQ hữu ích khi xử lý cần ngữ cảnh có thể ngủ nhưng vẫn gắn chặt với sự kiện ngắt. Nếu công việc không cần chạy ngay hoặc có thể gom nhóm, workqueue có thể phù hợp hơn.

## 11. Ví dụ: handler ngắt đưa công việc vào workqueue

Giả sử một thiết bị có thanh ghi trạng thái và cần thực hiện thêm thao tác quản lý sau khi phát ngắt. Driver có thể xử lý theo mô hình:

```c
static void device_deferred_work(struct work_struct *work)
{
    struct device_state *dev =
        container_of(work, struct device_state, work);

    /* Process context: có thể chờ hoặc dùng mutex khi phù hợp. */
    process_pending_events(dev);
}

static irqreturn_t device_irq_handler(int irq, void *data)
{
    struct device_state *dev = data;
    u32 status = readl(dev->regs + STATUS_REG);

    if (!(status & DEVICE_IRQ_PENDING))
        return IRQ_NONE;

    acknowledge_device_irq(dev, status);
    queue_work(dev->workqueue, &dev->work);
    return IRQ_HANDLED;
}
```

Ví dụ giả định driver đã khởi tạo `workqueue`, `work_struct`, thanh ghi và quy tắc xác nhận ngắt. Cách đọc/ghi thanh ghi, xử lý nhiều sự kiện trước khi worker chạy và cách tránh mất sự kiện phải tuân theo đặc tả thiết bị. `queue_work()` không có nghĩa mỗi lần gọi luôn tạo một bản sao công việc mới; một work item đang được xếp hàng hoặc đang chạy có thể được gộp theo ngữ nghĩa của API.

Điểm chính là handler đọc trạng thái tối thiểu, xác nhận nguồn ngắt và lên lịch công việc. Phần xử lý dài chạy ở worker thread thay vì giữ CPU trong hard IRQ context.

## 12. NAPI: xử lý ngắt và polling trong mạng

Card mạng tốc độ cao có thể nhận hàng nghìn hoặc hàng triệu gói tin mỗi giây. Nếu mỗi gói tin đều gây một hard IRQ và kernel xử lý toàn bộ gói ngay trong handler, chi phí ngắt có thể quá lớn.

Linux dùng **NAPI (New API)** để kết hợp thông báo bằng ngắt với polling theo lô:

1. Thiết bị phát ngắt khi có dữ liệu nhận hoặc sự kiện cần xử lý.
2. Handler lên lịch NAPI poll và thường tạm che ngắt của hàng đợi tương ứng.
3. NAPI poll lấy nhiều descriptor/gói tin theo một **budget** giới hạn.
4. Nếu đã dùng hết budget và vẫn còn việc, poll tiếp tục được lên lịch.
5. Khi hàng đợi đã được xử lý hết, NAPI hoàn tất chu kỳ và cho phép bật lại ngắt theo quy tắc driver.

```mermaid
flowchart TD
    A[Card mạng có gói tin] --> B[Phát IRQ]
    B --> C[Handler lên lịch NAPI]
    C --> D[Che ngắt hàng đợi phù hợp]
    D --> E[NAPI poll xử lý tối đa budget]
    E --> F{Còn gói tin hoặc hết budget?}
    F -->|Còn việc| E
    F -->|Đã xử lý hết| G[Hoàn tất NAPI]
    G --> H[Bật lại ngắt]
```

Polling theo budget giúp kernel xử lý nhiều gói trong một lượt và hạn chế số lần ngắt. Budget cũng ngăn một hàng đợi mạng chiếm CPU vô hạn. Cơ chế thực tế có thể liên quan tới nhiều hàng đợi, CPU affinity, RSS và các tùy chọn của driver.

## 13. Đồng bộ giữa handler và phần việc trì hoãn

Handler và deferred worker có thể chạy trên các CPU khác nhau hoặc xen kẽ với tiến trình khác. Chúng thường chia sẻ cấu trúc dữ liệu như ring buffer, danh sách sự kiện, bộ đếm hoặc trạng thái thiết bị.

Driver cần xác định rõ:

- Thành phần nào ghi và thành phần nào đọc từng trường dữ liệu.
- Có thể có nhiều handler chạy đồng thời hay không.
- Worker có thể được xếp lịch nhiều lần trong khi một lượt đang chạy không.
- Khi tháo driver, làm sao ngăn handler hoặc worker truy cập vùng nhớ đã giải phóng.
- Thứ tự cập nhật dữ liệu và thông báo cho CPU khác cần được bảo đảm bằng cơ chế nào.

Các công cụ đồng bộ thường gặp trong Linux:

- **Spinlock:** bảo vệ vùng dữ liệu ngắn trong ngữ cảnh không được ngủ.
- **`spin_lock_irqsave()`:** lưu trạng thái ngắt cục bộ rồi khóa spinlock; hữu ích khi dữ liệu được chia sẻ giữa process context và hard IRQ trên cùng CPU.
- **Mutex:** bảo vệ vùng dữ liệu trong process context khi có thể ngủ; không dùng trong hard IRQ hoặc softirq context.
- **Atomic operations:** cập nhật một số giá trị đơn giản theo thao tác nguyên tử; không thay thế khóa khi cần bảo vệ một cấu trúc nhiều trường.
- **Per-CPU data:** giảm tranh chấp khi mỗi CPU có vùng dữ liệu riêng, nhưng cần xử lý tổng hợp và truy cập từ CPU khác đúng cách.

Không nên giữ spinlock trong lúc xử lý dài hoặc gọi hàm có thể ngủ. Khi dùng khóa, phải thiết kế cả thứ tự lấy khóa và đường thoát khi lỗi để tránh deadlock.

## 14. Ngắt chia sẻ, ngắt giả và interrupt storm

Một số bus hoặc thiết bị cho phép nhiều thiết bị chia sẻ cùng đường IRQ. Khi đó, handler phải kiểm tra trạng thái của thiết bị mình quản lý. Nếu không có sự kiện thuộc thiết bị đó, handler trả `IRQ_NONE`; nếu đã xử lý nguồn ngắt của mình, trả `IRQ_HANDLED`.

**Spurious interrupt (ngắt giả)** là ngắt mà tại thời điểm handler kiểm tra không có nguồn hợp lệ tương ứng hoặc controller báo một sự kiện không còn chờ xử lý. Driver và kernel phải xử lý theo quy tắc nền tảng, tránh xác nhận nhầm nguồn ngắt của thiết bị khác.

**Interrupt storm** xảy ra khi một nguồn ngắt liên tục được kích hoạt mà hệ thống không xử lý hoặc xóa được điều kiện gây ngắt. CPU có thể dành phần lớn thời gian xử lý ngắt, khiến tiến trình bình thường gần như không chạy.

Nguyên nhân thường gặp:

- Driver quên xóa bit trạng thái hoặc xác nhận nguồn ngắt.
- Thiết bị tiếp tục báo ngắt vì hàng đợi chưa được xử lý.
- Cấu hình edge/level không phù hợp.
- Handler trả kết quả sai hoặc không xác định đúng thiết bị chia sẻ IRQ.
- Phần cứng hoặc firmware có lỗi.

Khi điều tra, cần xem số lần ngắt tăng nhanh bất thường, CPU time trong IRQ/softirq, trạng thái thanh ghi thiết bị và log kernel. Che ngắt có thể là biện pháp bảo vệ tạm thời, nhưng không thay thế việc tìm nguyên nhân gốc.

## 15. Độ trễ ngắt và khả năng đáp ứng

**Interrupt latency** là khoảng thời gian từ khi sự kiện ngắt xảy ra đến khi CPU bắt đầu hoặc hoàn thành một phần xử lý tương ứng, tùy cách đo. Độ trễ phụ thuộc vào:

- Thời gian CPU đang che hoặc trì hoãn ngắt.
- Handler khác đang chạy và thời gian giữ khóa.
- Ưu tiên, định tuyến và affinity của ngắt.
- Thời gian CPU chuyển vào kernel và lưu trạng thái.
- Tải của softirq, workqueue và các vCPU/CPU khác.
- Việc thiết bị phải chờ DMA, bus hoặc bộ điều khiển hoàn tất.

Hệ thống thời gian thực thường cần giới hạn độ trễ xấu nhất (worst-case latency), không chỉ độ trễ trung bình. Kernel có cấu hình preemption và cơ chế threaded IRQ để cải thiện khả năng đáp ứng, nhưng vẫn phải đánh giá toàn bộ đường xử lý.

Ngắt ưu tiên cao hoặc NMI có thể được xử lý theo quy tắc riêng. **NMI (Non-Maskable Interrupt)** không bị che bởi cơ chế maskable interrupt thông thường trên x86, nhưng vẫn có thể bị ảnh hưởng bởi các điều kiện kiến trúc khác. NMI thường dành cho sự kiện đặc biệt như watchdog hoặc lỗi phần cứng nghiêm trọng, không phải lựa chọn thay thế cho IRQ thông thường.

## 16. Timer interrupt và lập lịch tiến trình

Timer là nguồn ngắt quan trọng của hệ điều hành. Timer có thể tạo sự kiện định kỳ hoặc one-shot để kernel cập nhật thời gian, kiểm tra timeout và quyết định có cần lập lịch lại hay không.

Trong hệ thống cũ, timer tick định kỳ thường được dùng để lấy lại CPU từ tiến trình đang chạy. Các kernel hiện đại có thể dùng tickless operation và high-resolution timer để giảm ngắt định kỳ không cần thiết, đồng thời vẫn cung cấp thời điểm đánh thức chính xác hơn cho tác vụ cần thiết.

Khi timer interrupt xảy ra, kernel có thể cập nhật bộ đếm thời gian và đánh dấu một tác vụ cần chạy. Việc chuyển sang tiến trình khác thường diễn ra tại điểm an toàn theo quy tắc preemption và scheduler; không phải mọi timer interrupt đều lập tức chuyển tiến trình.

Timer callback cũng thường chạy trong ngữ cảnh không được ngủ. Nếu callback cần thao tác có thể block, nó nên lên lịch công việc sang workqueue hoặc một ngữ cảnh phù hợp khác.

## 17. Chẩn đoán vấn đề liên quan đến ngắt

Khi hệ thống có độ trễ cao, CPU usage bất thường hoặc thiết bị phản hồi chậm, có thể kiểm tra:

| Dấu hiệu | Khả năng cần xem xét |
| --- | --- |
| Số IRQ tăng đột biến | Thiết bị phát nhiều ngắt, cấu hình sai hoặc interrupt storm. |
| Softirq CPU cao | Mạng, block I/O hoặc một cơ chế bottom half đang xử lý nhiều việc. |
| CPU dành nhiều thời gian ở `ksoftirqd` | Softirq backlog kéo dài hoặc tải xử lý trì hoãn cao. |
| Workqueue bị tồn đọng | Worker thiếu CPU, handler quá chậm hoặc công việc bị chặn chờ tài nguyên. |
| Độ trễ tăng khi tải mạng cao | IRQ affinity, RSS, NAPI budget, hàng đợi hoặc driver cần xem xét. |
| Thiết bị báo ngắt liên tục | Nguồn ngắt chưa được xác nhận hoặc trạng thái phần cứng còn pending. |

Trên Linux, các nguồn thông tin hữu ích gồm:

```bash
cat /proc/interrupts
cat /proc/softirqs
watch -n 1 cat /proc/interrupts
```

`/proc/interrupts` hiển thị số lần ngắt theo CPU và nguồn IRQ; `/proc/softirqs` hiển thị số lần xử lý các loại softirq. Các công cụ như `top`, `mpstat`, `perf`, tracepoint/ftrace và log kernel có thể giúp xác định CPU đang dành thời gian ở hard IRQ, softirq hay worker thread.

Số đếm cao không tự động chứng minh có lỗi: card mạng tải lớn có thể tạo nhiều ngắt hợp lệ. Cần so sánh tốc độ tăng, mức tải thực tế, phân bố theo CPU, độ trễ ứng dụng và trạng thái thiết bị.

## 18. Ví dụ tổng hợp: card mạng nhận một gói tin

Giả sử card mạng nhận dữ liệu và ghi gói tin vào vùng nhớ được driver chuẩn bị bằng DMA:

1. Thiết bị ghi dữ liệu vào buffer và cập nhật descriptor trong receive ring.
2. Thiết bị báo sự kiện bằng MSI-X hoặc cơ chế ngắt được cấu hình.
3. Interrupt controller định tuyến vector tới CPU phù hợp.
4. CPU chuyển vào kernel; handler của driver xác nhận nguồn ngắt và lên lịch NAPI poll.
5. NAPI poll xử lý các descriptor theo budget, tạo cấu trúc packet và chuyển lên network stack.
6. Nếu còn nhiều gói, NAPI tiếp tục poll ở lượt sau; khi hàng đợi đã hết, driver hoàn tất NAPI và bật lại ngắt theo quy tắc thiết bị.
7. Network stack tiếp tục xử lý giao thức và chuyển dữ liệu tới socket của tiến trình nhận.

Trong ví dụ này, hard IRQ handler chỉ khởi động chu kỳ xử lý. Công việc nhận và xử lý nhiều gói được trì hoãn để giảm số lần vào/ra ngữ cảnh ngắt và tránh giữ CPU quá lâu trong handler.

## Ghi nhớ

- Ngắt phần cứng thường bất đồng bộ; ngoại lệ bộ xử lý thường đồng bộ với lệnh gây ra điều kiện.
- Fault, trap và abort mô tả những loại ngoại lệ khác nhau; khả năng tiếp tục lệnh phụ thuộc loại sự kiện và kiến trúc.
- Interrupt controller nhận, ưu tiên và định tuyến sự kiện; vector CPU không nhất thiết giống số IRQ ở lớp thiết bị.
- Hard IRQ handler cần ngắn và không được ngủ; nó nên xác nhận nguồn ngắt và lên lịch phần việc dài hơn.
- Deferred work tách xử lý tức thời khỏi công việc còn lại; softirq/tasklet không được ngủ, còn workqueue và threaded IRQ chạy trong process context có thể ngủ.
- NAPI kết hợp ngắt với polling theo budget để xử lý hiệu quả các luồng gói tin mạng tốc độ cao.
- Handler và worker phải đồng bộ đúng cách khi chia sẻ dữ liệu; spinlock, mutex, atomic và per-CPU data có ngữ cảnh sử dụng khác nhau.
- Interrupt storm, softirq backlog và workqueue backlog có thể làm hệ thống chậm; cần đọc số đếm và đo độ trễ trong bối cảnh tải thực tế.
