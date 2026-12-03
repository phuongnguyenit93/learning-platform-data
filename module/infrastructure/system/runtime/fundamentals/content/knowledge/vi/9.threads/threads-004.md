# Ánh xạ một một, nhiều một và nhiều nhiều giữa các loại luồng

Trong một chương trình, có thể tồn tại nhiều đơn vị công việc cần được thực thi đồng thời: nhận kết nối, xử lý dữ liệu, ghi log, cập nhật giao diện hoặc chạy tác vụ nền. Hệ thống phải quyết định những đơn vị công việc đó được ánh xạ lên các đơn vị thực thi mà hệ điều hành có thể lập lịch như thế nào.

Một cách phân tích quan trọng là phân biệt **luồng do runtime hoặc chương trình quản lý ở user space** với **luồng được hệ điều hành quản lý và lập lịch**. Từ đó hình thành ba mô hình ánh xạ phổ biến: **một-một (1:1)**, **nhiều-một (N:1)** và **nhiều-nhiều (M:N)**.

Bài học thuộc chương **Luồng thực thi** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các khái niệm user-level thread, kernel thread, fiber hoặc green thread được dùng để mô tả vai trò thực thi, không phải tên riêng của một ngôn ngữ.

## 1. Trước hết, phân biệt tiến trình, luồng và tác vụ

Ba khái niệm này có liên hệ nhưng không đồng nhất:

- **Tiến trình (process):** ngữ cảnh thực thi được hệ điều hành quản lý, thường có không gian địa chỉ và tập tài nguyên riêng.
- **Luồng hệ điều hành (kernel-supported thread):** đơn vị thực thi được kernel nhận diện và lập lịch trên CPU. Nhiều luồng hệ điều hành có thể thuộc cùng một tiến trình và chia sẻ phần lớn tài nguyên của tiến trình đó.
- **Luồng do runtime quản lý (user-level thread):** đơn vị thực thi mà runtime tạo, lập lịch và chuyển đổi ở user space. Hệ điều hành có thể không biết từng luồng loại này tồn tại.
- **Tác vụ (task/job):** đơn vị công việc cấp cao cần được thực hiện. Một tác vụ có thể chạy trên một luồng, được chia thành nhiều bước hoặc chuyển qua nhiều worker.

Ví dụ, một máy chủ có một tiến trình, trong đó runtime quản lý hàng nghìn tác vụ xử lý kết nối. Những tác vụ này có thể được thực thi trên một nhóm nhỏ luồng hệ điều hành. Vì vậy:

**Số tiến trình ≠ số luồng hệ điều hành ≠ số luồng runtime ≠ số tác vụ.**

Trong bài, để nói ngắn gọn:

- **U (user thread):** một luồng do runtime quản lý ở user space.
- **K (kernel thread):** một luồng mà hệ điều hành có thể lập lịch độc lập.

“User thread” ở đây không có nghĩa là luồng chạy với quyền người dùng đối lập với quyền quản trị. Nó mô tả **ai quản lý và lập lịch luồng**. Tương tự, kernel thread không có nghĩa mã ứng dụng chạy trong kernel; mã ứng dụng vẫn thường chạy ở user mode trên một luồng được kernel lập lịch.

## 2. Vì sao cần ánh xạ giữa hai loại luồng?

CPU thực thi các luồng mà hệ điều hành đưa vào lịch chạy. Trong khi đó, chương trình hoặc runtime có thể muốn tạo nhiều đơn vị thực thi nhẹ để tổ chức công việc. Cần một cơ chế nối hai lớp:

1. Ứng dụng hoặc runtime tạo các luồng công việc.
2. Runtime quyết định luồng nào được chạy, luồng nào chờ.
3. Các luồng runtime được ánh xạ lên một hoặc nhiều luồng hệ điều hành.
4. Kernel lập lịch các luồng hệ điều hành trên những CPU logic khả dụng.

Sự ánh xạ này ảnh hưởng tới:

- **Đồng thời (concurrency):** nhiều công việc có thể cùng tồn tại và luân phiên tiến triển.
- **Song song (parallelism):** nhiều luồng có thể thực sự chạy cùng lúc trên nhiều CPU logic.
- **Chi phí chuyển đổi:** ai lưu/khôi phục trạng thái thực thi và chuyển từ luồng này sang luồng khác.
- **Hành vi khi chờ hoặc bị chặn:** một thao tác I/O chặn một luồng hay làm dừng nhiều luồng khác.
- **Khả năng mở rộng:** hệ thống có tận dụng được nhiều lõi CPU hay không.
- **Độ phức tạp vận hành:** đồng bộ, stack, hủy tác vụ, tín hiệu và quan sát luồng.

Không có mô hình nào tối ưu cho mọi workload. Mô hình phù hợp phụ thuộc vào loại công việc, cách runtime triển khai, đặc tính hệ điều hành và yêu cầu về độ trễ, thông lượng, tài nguyên.

## 3. Mô hình một-một (1:1)

Trong mô hình **1:1**, mỗi luồng mà ứng dụng tạo tương ứng với một luồng hệ điều hành:

```text
User/runtime threads       Kernel threads

       U1  -------------------- K1
       U2  -------------------- K2
       U3  -------------------- K3
       U4  -------------------- K4
```

Mỗi luồng ứng dụng có một luồng kernel tương ứng để hệ điều hành lập lịch. Khi U2 cần chờ một thao tác blocking, K2 có thể bị chặn; các luồng K1, K3, K4 vẫn có thể được lập lịch nếu chúng sẵn sàng và còn tài nguyên CPU.

### 3.1. Cách hoạt động

1. Runtime hoặc API hệ điều hành yêu cầu tạo luồng.
2. Hệ điều hành tạo một kernel thread và thiết lập trạng thái cần thiết.
3. Runtime gắn luồng ứng dụng với kernel thread đó.
4. Kernel lập lịch từng kernel thread trên CPU logic.
5. Khi một luồng chờ I/O, ngủ hoặc bị chặn, kernel có thể lập lịch luồng khác.

Trong nhiều hệ thống, việc chuyển đổi giữa các kernel thread có chi phí do phải đi qua cơ chế của hệ điều hành và có thể liên quan đến chuyển ngữ cảnh, quản lý stack, bộ nhớ và lập lịch. Mức chi phí cụ thể tùy OS và triển khai; không nên coi mọi thao tác chuyển luồng đều có một con số cố định.

### 3.2. Ưu điểm

- **Tận dụng nhiều lõi CPU:** nhiều kernel thread có thể chạy song song trên nhiều CPU logic.
- **Cách ly khi blocking:** một luồng bị chặn thường không tự động chặn các luồng khác trong cùng tiến trình.
- **Tương tác tự nhiên với OS:** các công cụ hệ điều hành thường có thể quan sát, lập lịch và quản lý từng kernel thread.
- **Mô hình tương đối trực tiếp:** dễ liên hệ giữa luồng ứng dụng và đơn vị được kernel lập lịch.

### 3.3. Đánh đổi

- Mỗi luồng thường có chi phí tài nguyên cho kernel bookkeeping, stack và cấu trúc quản lý.
- Tạo quá nhiều luồng có thể làm tăng bộ nhớ, chi phí lập lịch và chuyển ngữ cảnh.
- Số luồng đồng thời hữu ích có thể bị giới hạn bởi tài nguyên hoặc chính sách hệ điều hành.
- Việc đồng bộ dữ liệu dùng chung giữa nhiều luồng vẫn cần mutex, atomic hoặc cơ chế thích hợp.

1:1 thường phù hợp khi số luồng ở mức vừa phải, cần song song thực sự hoặc cần hành vi blocking dễ dự đoán. Tuy nhiên, nếu mỗi kết nối tạo một luồng riêng và số kết nối tăng rất lớn, hệ thống có thể cần giới hạn số luồng hoặc chuyển sang mô hình điều phối khác.

## 4. Mô hình nhiều-một (N:1)

Trong mô hình **N:1**, nhiều luồng do runtime quản lý được ghép lên **một kernel thread**:

```text
User/runtime threads       Kernel threads

       U1  ---+
       U2  ---+
       U3  ---+---------------- K1
       U4  ---+
       U5  ---+
```

Runtime tự quản lý lịch chạy của U1, U2, U3... trên cùng một luồng K1. Khi U1 nhường quyền hoặc chờ theo cơ chế mà runtime kiểm soát, runtime có thể chuyển sang U2 mà không cần tạo thêm kernel thread.

### 4.1. Cách hoạt động

1. Runtime tạo nhiều user-level thread, mỗi luồng có trạng thái thực thi riêng theo triển khai.
2. Runtime duy trì hàng đợi các luồng sẵn sàng.
3. Một scheduler ở user space chọn luồng tiếp theo.
4. Runtime lưu trạng thái luồng hiện tại và chuyển sang luồng được chọn.
5. Kernel chỉ nhìn thấy K1; nó không biết U1 hay U2 đang được runtime chọn bên trong K1.

Việc chuyển giữa các user thread có thể nhanh hơn chuyển kernel thread trong một số triển khai, vì runtime kiểm soát trực tiếp trạng thái và lịch chạy. Nhưng đây không phải bảo đảm tuyệt đối: quản lý stack, đồng bộ, cache và cơ chế runtime vẫn có chi phí.

### 4.2. Ưu điểm

- Có thể tạo số lượng lớn luồng nhẹ với chi phí quản lý thấp hơn mô hình tạo một kernel thread cho mỗi luồng.
- Scheduler ở user space có thể tùy chỉnh theo đặc điểm ứng dụng.
- Chuyển đổi luồng có thể không cần gọi vào kernel nếu chỉ đổi trạng thái user-space.
- Runtime có thể tích hợp việc lập lịch với coroutine, tác vụ và hàng đợi sự kiện.

### 4.3. Hạn chế quan trọng

**Một kernel thread là giới hạn song song.** Dù có nhiều user thread, tại một thời điểm chỉ một luồng trong nhóm đó có thể chạy trên K1. Mô hình vẫn hỗ trợ concurrency bằng cách luân phiên, nhưng không tận dụng nhiều lõi CPU để chạy đồng thời các user thread thuộc cùng nhóm.

**Blocking system call có thể chặn tất cả.** Nếu U1 thực hiện một thao tác hệ điều hành chặn K1, runtime không còn cơ hội chạy U2, U3... cho đến khi K1 được đánh thức. Những luồng user khác có thể bị đình trệ dù bản thân chúng không cần chờ thao tác đó.

Một runtime có thể giảm vấn đề bằng cách:

- Dùng I/O không chặn và event notification.
- Chuyển thao tác blocking sang một nhóm kernel thread phụ.
- Chỉ cho phép các user thread nhường quyền tại điểm kiểm soát.
- Dùng cơ chế async hoặc continuation để biểu diễn công việc đang chờ.

Những giải pháp này có thể bổ sung kernel thread cho I/O hoặc worker, nhưng khi đó toàn bộ hệ thống không còn là mô hình N:1 thuần túy.

### 4.4. Ví dụ

Giả sử một runtime có 1.000 user thread xử lý các yêu cầu mạng. Nếu tất cả được ánh xạ lên một kernel thread và mỗi yêu cầu dùng I/O không chặn, runtime có thể luân phiên tiến triển giữa nhiều yêu cầu. Nhưng nếu một user thread gọi thao tác đọc tệp blocking trên K1, toàn bộ nhóm có thể bị dừng theo.

N:1 có thể phù hợp với môi trường hạn chế, ứng dụng có tác vụ ngắn và nhường quyền có kiểm soát, hoặc một runtime đơn luồng cần nhiều đơn vị công việc nhẹ. Nó ít phù hợp nếu yêu cầu CPU-bound cần chạy song song trên nhiều lõi.

## 5. Mô hình nhiều-nhiều (M:N)

Trong mô hình **M:N**, nhiều user-level thread được ghép lên một nhóm kernel thread. Runtime quản lý các user thread và phân phối chúng lên nhóm kernel thread; kernel tiếp tục lập lịch các kernel thread trên CPU:

```text
User/runtime threads       Kernel threads

       U1  ---+
       U2  ---+------------- K1
       U3  ---+
                             
       U4  ---+------------- K2
       U5  ---+
       U6  ---+------------- K3
       U7  ---+
```

Ở đây, nhiều U có thể được phân phối lên K1, K2, K3. Số lượng user thread có thể lớn hơn số kernel thread; một user thread đang chờ có thể được runtime thay bằng user thread khác trên kernel thread sẵn sàng.

### 5.1. Cách hoạt động

1. Runtime tạo và quản lý tập user-level thread.
2. Runtime duy trì hàng đợi hoặc trạng thái của các user thread: ready, running, waiting, blocked hoặc completed.
3. Runtime có một nhóm kernel thread làm nền để thực thi.
4. Scheduler phân phối user thread sẵn sàng lên kernel thread còn khả dụng.
5. Kernel lập lịch các kernel thread trên CPU logic.
6. Khi một user thread chờ theo cơ chế mà runtime nhận biết, runtime có thể cho kernel thread chạy user thread khác.
7. Khi một kernel thread bị chặn bởi thao tác không được runtime chuyển đổi, các kernel thread khác vẫn có thể tiếp tục thực thi các user thread còn lại.

### 5.2. Ưu điểm

- **Kết hợp số lượng lớn tác vụ nhẹ với song song đa lõi:** nhiều user thread có thể được phân phối lên nhiều kernel thread.
- **Tận dụng tài nguyên tốt hơn:** một user thread chờ không nhất thiết làm kernel thread nhàn rỗi nếu runtime có thể chuyển sang công việc khác.
- **Điều khiển lịch chạy ở user space:** runtime có thể áp dụng ưu tiên, nhóm tác vụ hoặc chính sách theo workload.
- **Tách số lượng tác vụ khỏi số lượng kernel thread:** không cần tạo một kernel thread cho mọi đơn vị công việc.

### 5.3. Đánh đổi và độ phức tạp

- Runtime phải phối hợp hai tầng scheduler: scheduler user-space và scheduler kernel.
- Cần xử lý trạng thái khi user thread bị chặn, được đánh thức, bị hủy hoặc chuyển giữa kernel thread.
- Các primitive đồng bộ, thread-local state, tín hiệu và API OS có thể có giả định gắn với kernel thread; runtime phải bảo đảm ngữ nghĩa phù hợp.
- Debugger, profiler và công cụ quan sát có thể cần ánh xạ user thread tới kernel thread theo thời gian.
- Số kernel thread quá ít có thể gây nghẽn; quá nhiều có thể làm mất lợi ích tài nguyên.
- Nếu một kernel thread bị chặn ở thao tác mà runtime không kiểm soát, năng lực thực thi của pool có thể giảm.

M:N có thể mang lại khả năng mở rộng tốt, nhưng không tự động nhanh hơn 1:1. Kết quả phụ thuộc scheduler, workload, blocking behavior, số CPU, độ dài tác vụ và chi phí đồng bộ.

## 6. So sánh ba mô hình

| Tiêu chí | 1:1 | N:1 | M:N |
| --- | --- | --- | --- |
| Ánh xạ | Mỗi user/application thread có một kernel thread | Nhiều user thread dùng một kernel thread | Nhiều user thread dùng một nhóm kernel thread |
| Đơn vị kernel được tạo | Tương ứng số luồng ứng dụng | Một cho cả nhóm | Một nhóm, thường ít hơn số user thread |
| Song song trên nhiều lõi | Có thể, nếu có nhiều kernel thread và tài nguyên | Không đối với nhóm chỉ có một kernel thread | Có thể qua nhiều kernel thread |
| Blocking syscall | Thường chỉ chặn kernel thread tương ứng | Có thể chặn cả nhóm user thread | Có thể chỉ làm mất một worker kernel; runtime cần nhận biết/điều phối đúng |
| Chi phí chuyển user thread | Thường đi cùng cơ chế kernel thread | Có thể thấp trong user space | Có thể thấp cho chuyển user thread; thêm chi phí điều phối hai tầng |
| Số lượng tác vụ nhẹ | Bị giới hạn thực tế bởi tài nguyên kernel thread | Có thể rất lớn | Có thể rất lớn |
| Độ phức tạp runtime | Tương đối đơn giản hơn ở lớp ánh xạ | Scheduler user-space cần quản lý blocking | Scheduler và tích hợp kernel phức tạp hơn |
| Trường hợp phù hợp | Luồng độc lập, cần song song và blocking tự nhiên | Công việc nhẹ, nhường quyền, môi trường một kernel thread | Nhiều tác vụ nhẹ, cần tận dụng nhiều lõi và quản lý blocking |

### Hình dung khả năng chạy đồng thời

```mermaid
flowchart TB
    subgraph A["1:1"]
        A1["U1 → K1"] --> AC1["CPU 1"]
        A2["U2 → K2"] --> AC2["CPU 2"]
    end
    subgraph B["N:1"]
        B1["U1, U2, U3, U4"] --> BK["K1"]
        BK --> BC["Một CPU tại một thời điểm"]
    end
    subgraph C["M:N"]
        C1["U1, U2, U3, U4, U5"] --> CK1["K1"]
        C1 --> CK2["K2"]
        CK1 --> CC1["CPU 1"]
        CK2 --> CC2["CPU 2"]
    end
```

Sơ đồ chỉ minh họa khả năng phân phối. Thực tế một kernel thread có thể chuyển qua CPU khác theo lịch kernel, và một user thread có thể lần lượt chạy trên kernel thread khác nếu runtime hỗ trợ migration.

## 7. Blocking, non-blocking và điểm nhường quyền

Khả năng một luồng chờ mà không kéo theo đình trệ các luồng khác là khác biệt rất quan trọng giữa các mô hình.

### 7.1. Blocking operation

Một thao tác blocking khiến luồng gọi phải chờ cho đến khi điều kiện hoàn tất hoặc bị hủy/timeout. Ví dụ:

- Đọc dữ liệu từ socket chưa có dữ liệu.
- Chờ một khóa mutex đang được giữ.
- Đợi tiến trình con kết thúc.
- Đọc thiết bị hoặc tệp theo cơ chế đồng bộ.

Trong 1:1, kernel biết luồng nào đang chờ và có thể lập lịch kernel thread khác. Trong N:1, nếu thao tác chặn kernel thread duy nhất, toàn bộ user thread trên đó có thể bị dừng. Trong M:N, nếu runtime có thể phát hiện và chuyển trạng thái chờ đúng cách, kernel thread khác có thể chạy công việc khác; nhưng một syscall chặn không được runtime kiểm soát vẫn có thể chiếm một worker.

### 7.2. Non-blocking và asynchronous I/O

Với non-blocking I/O, thao tác có thể trả về ngay nếu dữ liệu chưa sẵn sàng. Chương trình đăng ký quan tâm tới sự kiện và tiếp tục công việc khác. Khi hệ thống báo sự kiện, runtime đưa tác vụ tương ứng trở lại hàng đợi ready.

Asynchronous I/O mô tả cơ chế hoàn tất được thông báo sau, nhưng cách triển khai có thể dùng kernel facility, worker thread hoặc kết hợp. **Async không đồng nghĩa không có luồng, và cũng không tự động có nghĩa song song.**

### 7.3. Cooperative và preemptive scheduling

- **Cooperative scheduling:** user thread chủ động nhường quyền tại điểm được thiết kế, ví dụ khi chờ I/O hoặc gọi yield. Một tác vụ chạy CPU quá lâu mà không nhường có thể làm các tác vụ khác bị đói.
- **Preemptive scheduling:** hệ điều hành hoặc scheduler có khả năng tạm dừng một luồng đang chạy để cho luồng khác thực thi. Kernel thread thường được lập lịch theo cơ chế preemptive của hệ điều hành; runtime user-space có thể có cơ chế preemption riêng nếu hỗ trợ.

Không nên mặc định mọi user-level thread đều cooperative hoặc mọi kernel thread đều có một chính sách preemption giống nhau. Cần xem mô hình thực tế của runtime và nền tảng.

## 8. Scheduler ở hai tầng trong mô hình M:N

M:N có hai quyết định lập lịch:

1. **User scheduler:** chọn user thread nào được chạy trên một kernel thread.
2. **Kernel scheduler:** chọn kernel thread nào được chạy trên CPU logic.

Hai tầng có mục tiêu và thông tin khác nhau. User scheduler hiểu trạng thái tác vụ, mức ưu tiên nghiệp vụ hoặc hàng đợi ứng dụng. Kernel scheduler hiểu khả năng CPU, mức ưu tiên OS, trạng thái chờ kernel và tài nguyên hệ thống.

Ví dụ, runtime có thể có 10.000 user thread nhưng chỉ duy trì 8 kernel thread trên một máy được cấp 8 CPU logic cho tiến trình. Nếu 3 kernel thread bị chặn ở thao tác không được runtime chuyển đổi, chỉ còn 5 worker có thể chạy user thread khác cho tới khi một worker được đánh thức. Một runtime có thể bổ sung worker hoặc chuyển blocking operation sang pool khác, nhưng việc đó cần giới hạn để tránh tạo quá nhiều luồng.

### Một số chính sách user scheduler

- **FIFO:** chạy tác vụ theo thứ tự sẵn sàng.
- **Round-robin:** chia lượt thực thi cho các tác vụ, thường có quantum hoặc điểm yield.
- **Work stealing:** worker rỗi lấy công việc từ hàng đợi worker khác để cân bằng tải.
- **Priority-based:** ưu tiên nhóm tác vụ quan trọng, cần tránh starvation của nhóm thấp ưu tiên.
- **Deadline-aware:** xét hạn hoàn thành, hữu ích với một số hệ thống cần phản hồi đúng hạn.

Đây là những chính sách có thể kết hợp; không phải mọi runtime đều triển khai tất cả.

## 9. Stack, trạng thái luồng và thread-local data

Mỗi đơn vị thực thi cần giữ trạng thái để có thể tạm dừng rồi tiếp tục. Trạng thái thường liên quan:

- Instruction pointer hoặc vị trí tiếp tục thực thi.
- Thanh ghi cần lưu/khôi phục theo quy ước.
- Stack hoặc trạng thái tương đương để giữ lời gọi hàm và biến cục bộ.
- Trạng thái chờ, hủy, ưu tiên và thông tin scheduler.
- Dữ liệu gắn với luồng, nếu mô hình hỗ trợ.

### 9.1. Stack của user thread

Trong 1:1, mỗi kernel thread thường có stack riêng theo cơ chế OS/runtime. Trong N:1 và M:N, mỗi user thread cũng cần trạng thái stack hoặc cơ chế lưu trạng thái tương đương; runtime có thể cấp stack nhỏ hơn, tăng/giảm theo chiến lược riêng hoặc dùng biểu diễn continuation.

Stack nhỏ giúp tiết kiệm bộ nhớ khi có nhiều tác vụ nhẹ, nhưng cần kiểm soát tràn stack và cách mở rộng. Không nên giả định mọi user thread đều có stack độc lập theo cùng cách.

### 9.2. Thread-local storage (TLS)

**Thread-local storage** là dữ liệu gắn với một luồng thực thi theo ngữ nghĩa của nền tảng. Trong mô hình 1:1, TLS thường gắn với kernel thread. Trong runtime có user thread, cần phân biệt:

- **Kernel-thread-local:** dữ liệu gắn với worker/kernel thread.
- **User-task-local:** dữ liệu cần đi theo user thread khi nó chuyển từ worker này sang worker khác.

Nếu runtime di chuyển user thread giữa nhiều kernel thread nhưng ứng dụng lại lưu trạng thái nghiệp vụ trong TLS của kernel, dữ liệu đó có thể không đi theo user thread. Runtime cần cung cấp cơ chế task-local/context-local nếu muốn trạng thái theo tác vụ.

Ví dụ, một request ID cần đi cùng yêu cầu qua nhiều lần yield. Nếu chỉ lưu vào TLS của worker, request có thể tiếp tục trên worker khác và quan sát sai ID hoặc không thấy giá trị. Đây là một trong những khác biệt quan trọng khi chuyển từ mô hình 1:1 sang M:N hoặc các mô hình task scheduling.

## 10. Đồng bộ và dữ liệu dùng chung

Ánh xạ luồng không tự loại bỏ race condition. Dù 1:1, N:1 hay M:N, nhiều đơn vị thực thi có thể truy cập cùng trạng thái:

- Hai kernel thread có thể chạy song song trên hai CPU.
- Hai user thread trong N:1 có thể luân phiên và xen kẽ ở các điểm yield.
- Trong M:N, user thread có thể chạy song song nếu được phân phối lên nhiều kernel thread.

Do đó cần sử dụng primitive đồng bộ phù hợp: mutex, semaphore, condition variable, atomic operation hoặc message passing. Với M:N, primitive có thể phải tương thích với việc user thread bị chuyển sang worker khác. Một thao tác chờ mutex blocking ở kernel có thể chặn kernel worker; runtime-aware lock có thể chuyển user thread sang trạng thái waiting và giải phóng worker cho tác vụ khác.

### Tránh giữ khóa qua điểm chờ dài

Ví dụ:

```text
khóa(shared_state)
    cập nhật một phần trạng thái
    chờ mạng phản hồi
    cập nhật phần còn lại
mở khóa(shared_state)
```

Nếu chờ mạng kéo dài trong khi vẫn giữ khóa, các luồng khác cần shared_state có thể bị chặn. Nên thiết kế vùng tới hạn ngắn, tách I/O khỏi thao tác cập nhật chung hoặc dùng mô hình thông điệp để chuyển quyền sở hữu dữ liệu.

Không phải lúc nào cũng có thể bỏ khóa, nhưng cần xác định rõ:

- Luồng nào sở hữu khóa.
- Khóa có thể được giữ qua yield/blocking hay không.
- Runtime có nhận biết thao tác chờ không.
- Nếu tác vụ bị hủy hoặc lỗi, khóa và tài nguyên được giải phóng như thế nào.

## 11. Khi nào cân nhắc từng mô hình?

| Đặc điểm workload | Mô hình đáng cân nhắc | Lý do |
| --- | --- | --- |
| Số luồng vừa phải, công việc độc lập, cần chạy song song | 1:1 | Kernel lập lịch từng luồng, blocking cô lập tương đối tự nhiên |
| Nhiều công việc rất nhẹ, thường xuyên nhường quyền, một worker đủ | N:1 | Giảm số kernel thread và có thể chuyển user thread rẻ |
| Rất nhiều tác vụ đồng thời, cần sử dụng nhiều lõi | M:N | Tách số lượng user thread khỏi nhóm kernel thread |
| I/O blocking không thể chuyển sang async, cần cô lập từng luồng | 1:1 hoặc M:N với pool xử lý blocking | Hạn chế tác động của thao tác chặn |
| Hệ thống nhúng hoặc môi trường giới hạn tài nguyên | Tùy scheduler/runtime; N:1 hoặc cơ chế task riêng có thể phù hợp | Cần xét CPU, stack, deadline và khả năng của RTOS |
| Tải CPU-bound cần song song | Nhiều kernel thread; 1:1 hoặc M:N | Một kernel thread đơn không thể chạy song song trên nhiều lõi |

Đây là gợi ý phân tích, không phải quy tắc chọn cứng. Cần đo với workload thực tế, bao gồm thời gian chờ I/O, thời gian CPU, kích thước stack, số tác vụ đồng thời và chi phí đồng bộ.

## 12. Các nhầm lẫn thường gặp

**“Nhiều user thread nghĩa là chạy song song trên nhiều CPU.”** Không đúng với N:1. Nhiều user thread có thể luân phiên nhưng chỉ có một kernel thread cho nhóm đó.

**“Một kernel thread bị block thì toàn bộ tiến trình luôn bị block.”** Không đúng. Trong 1:1, các kernel thread khác của tiến trình vẫn có thể chạy. Trong M:N, kernel worker khác vẫn có thể chạy user thread khác nếu runtime có khả năng điều phối phù hợp.

**“M:N luôn nhanh hơn 1:1.”** Không đúng. M:N có chi phí scheduler, migration, đồng bộ và tích hợp OS. Nó có thể phù hợp với workload nhiều tác vụ nhẹ, nhưng kết quả phụ thuộc triển khai.

**“User thread là một process.”** Không đúng. User thread là đơn vị thực thi do runtime quản lý; nhiều user thread có thể cùng nằm trong một tiến trình.

**“Async I/O và M:N là một khái niệm.”** Không đúng. Async I/O là cách tổ chức thao tác I/O; M:N là cách ánh xạ user thread lên kernel thread. Một runtime có thể dùng async I/O trong cả 1:1, N:1 hoặc M:N.

**“TLS luôn đi theo tác vụ khi task chuyển worker.”** Không đúng. TLS thường gắn với kernel thread; muốn dữ liệu đi theo user task cần task-local/context-local theo hợp đồng runtime.

## 13. Tự kiểm tra

**Câu 1.** Một tiến trình có 500 user thread nhưng chỉ một kernel thread. Nó có thể chạy hai user thread cùng lúc trên hai CPU không?

**Trả lời:** Không, không trong mô hình N:1 thuần túy. Runtime chỉ có một kernel thread làm nền nên các user thread trong nhóm luân phiên trên một luồng được kernel lập lịch.

**Câu 2.** Trong mô hình 1:1, một luồng chờ đọc socket blocking. Những luồng khác trong cùng tiến trình có nhất thiết dừng không?

**Trả lời:** Không. Kernel thread tương ứng có thể bị chặn trong khi kernel vẫn lập lịch các luồng khác đang sẵn sàng.

**Câu 3.** M:N có thể vừa tạo nhiều user thread vừa giới hạn số kernel thread không?

**Trả lời:** Có. Đây là mục tiêu chính của mô hình: runtime quản lý nhiều user thread và phân phối chúng lên một nhóm kernel thread.

**Câu 4.** Vì sao một thao tác blocking không được runtime nhận biết có thể làm giảm năng lực của pool M:N?

**Trả lời:** Vì kernel thread thực hiện thao tác đó có thể bị chặn, không thể chạy user thread khác cho đến khi được đánh thức. Nếu nhiều worker cùng bị chặn, pool còn ít năng lực thực thi.

**Câu 5.** Một request ID được lưu trong TLS của worker có chắc đi theo user thread khi runtime chuyển nó sang worker khác không?

**Trả lời:** Không. TLS có thể gắn với kernel worker; cần task-local/context-local nếu dữ liệu phải đi theo user task.

**Câu 6.** Một ứng dụng dùng một event loop và nhiều worker kernel thread có nhất thiết là mô hình N:1 không?

**Trả lời:** Không. Event loop là cơ chế điều phối sự kiện; ánh xạ luồng phụ thuộc cách runtime tổ chức các đơn vị thực thi và worker. Nếu nhiều user task chạy trên một nhóm kernel thread, phần đó gần với M:N hoặc một mô hình pool tương tự.

**Ghi nhớ:** **1:1** gắn mỗi luồng ứng dụng với một kernel thread; **N:1** ghép nhiều user thread lên một kernel thread nên không có song song đa lõi cho nhóm đó và dễ bị ảnh hưởng bởi blocking; **M:N** ghép nhiều user thread lên một nhóm kernel thread, kết hợp quản lý tác vụ nhẹ với khả năng chạy song song nhưng cần scheduler và tích hợp phức tạp hơn. Muốn chọn đúng phải xem workload, I/O, blocking, đồng bộ, tài nguyên và cách runtime thực sự triển khai.
