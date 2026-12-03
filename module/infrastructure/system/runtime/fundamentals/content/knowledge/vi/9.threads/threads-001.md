# Luồng và các thành phần ngữ cảnh thực thi riêng

Một chương trình có thể thực hiện nhiều công việc trong cùng một khoảng thời gian: nhận yêu cầu mạng trong khi xử lý dữ liệu, ghi log trong khi các luồng khác tính toán, hoặc cập nhật giao diện trong khi tải tài nguyên. Để tổ chức những công việc đó, môi trường thực thi có thể sử dụng **luồng (thread)**.

Một tiến trình có thể chứa một hoặc nhiều luồng. Các luồng trong cùng tiến trình thường chia sẻ mã chương trình, không gian địa chỉ và nhiều tài nguyên của tiến trình, nhưng mỗi luồng cần có **ngữ cảnh thực thi riêng** để có thể tiếp tục công việc tại vị trí và trạng thái của chính nó. Ngữ cảnh này giúp hệ điều hành hoặc runtime tạm dừng một luồng, cho luồng khác sử dụng CPU, rồi tiếp tục luồng đầu mà không nhầm lẫn trạng thái.

Bài học thuộc chương **Luồng thực thi** của module **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các khái niệm được trình bày ở mức hệ thống và phần mềm; chi tiết tạo luồng, lập lịch, đồng bộ và thu hồi có thể khác giữa hệ điều hành, runtime và kiến trúc phần cứng.

## 1. Luồng thực thi là gì?

**Thread (luồng thực thi)** là một dòng thực hiện lệnh có trạng thái và tiến trình thực thi riêng, được lập lịch hoặc điều phối để chạy trên tài nguyên xử lý. Một tiến trình có thể chỉ có một luồng hoặc có nhiều luồng cùng hoạt động.

Trong một tiến trình đa luồng:

- Mỗi luồng có vị trí thực thi riêng: nó đang ở bước/lệnh nào và sẽ tiếp tục từ đâu.
- Mỗi luồng có trạng thái CPU riêng khi đang chạy hoặc khi bị tạm dừng.
- Mỗi luồng thường có stack riêng để lưu ngữ cảnh lời gọi và dữ liệu cục bộ theo luồng.
- Các luồng có thể truy cập cùng mã, heap, dữ liệu toàn cục và nhiều tài nguyên chung của tiến trình.

Ví dụ một dịch vụ nhận yêu cầu có thể tổ chức:

| Luồng / nhóm công việc | Trách nhiệm minh họa |
| --- | --- |
| Luồng nhận kết nối | Chờ và tiếp nhận kết nối mới. |
| Luồng xử lý | Đọc yêu cầu, kiểm tra và tính toán kết quả. |
| Luồng ghi dữ liệu | Ghi log hoặc lưu kết quả ra kho dữ liệu. |
| Luồng giám sát | Theo dõi trạng thái, thời hạn và sức khỏe của dịch vụ. |

Đây chỉ là một cách tổ chức. Một máy chủ khác có thể dùng event loop, pool luồng, tác vụ bất đồng bộ hoặc nhiều tiến trình thay cho các luồng riêng theo từng trách nhiệm.

## 2. Phân biệt chương trình, tiến trình và luồng

Ba khái niệm mô tả ba lớp khác nhau:

| Khái niệm | Ý nghĩa | Câu hỏi được trả lời |
| --- | --- | --- |
| **Program (chương trình)** | Mã và tài nguyên mô tả công việc có thể được thực thi. | Phần mềm cần làm gì? |
| **Process (tiến trình)** | Một lần thực thi được hệ điều hành quản lý, thường có không gian địa chỉ và tập tài nguyên riêng. | Phiên thực thi nào đang tồn tại và sở hữu tài nguyên nào? |
| **Thread (luồng)** | Một dòng thực thi bên trong tiến trình hoặc môi trường tương đương. | Ai đang thực hiện lệnh, với trạng thái riêng nào? |

Có thể hình dung:

```mermaid
flowchart TB
    P["Chương trình / ứng dụng"]
    P --> PR["Tiến trình A"]
    P --> PR2["Tiến trình B (nếu ứng dụng tạo thêm)"]
    subgraph A["Không gian tiến trình A"]
        T1["Luồng chính"]
        T2["Luồng xử lý"]
        T3["Luồng ghi log"]
        SH["Mã, heap, dữ liệu và tài nguyên chung"]
        T1 --- SH
        T2 --- SH
        T3 --- SH
    end
    PR --> A
    PR2 --> T4["Các luồng của tiến trình B"]
```

Sơ đồ chỉ minh họa quan hệ thường gặp trong hệ điều hành có process/thread. Một ứng dụng có thể tạo nhiều tiến trình; mỗi tiến trình lại có nhiều luồng. Một mô-đun chạy trong host có thể không có tiến trình riêng. Trong firmware bare-metal, mô hình thực thi cũng có thể không dùng process theo nghĩa hệ điều hành đa dụng.

**Tiến trình thường là ranh giới tài nguyên và cách ly; luồng là đơn vị thực thi được lập lịch hoặc điều phối.** Đây là cách nhớ hữu ích, nhưng các chi tiết về quyền sở hữu và lập lịch còn phụ thuộc nền tảng.

## 3. Ngữ cảnh thực thi riêng của một luồng gồm những gì?

Khi một luồng bị tạm dừng, hệ thống phải có đủ thông tin để tiếp tục nó sau này. Tập thông tin này thường được gọi là **thread execution context (ngữ cảnh thực thi của luồng)**.

| Thành phần | Vai trò | Riêng theo luồng hay dùng chung? |
| --- | --- | --- |
| **Program counter / instruction pointer** | Chỉ vị trí lệnh tiếp theo hoặc vị trí tiếp tục theo kiến trúc. | Riêng theo luồng. |
| **CPU registers** | Giữ giá trị trung gian, địa chỉ, trạng thái tính toán và các thanh ghi cần bảo toàn. | Trạng thái được lưu riêng cho mỗi luồng. |
| **Stack** | Lưu khung lời gọi, địa chỉ quay lại và dữ liệu cục bộ theo quy ước thực thi. | Thường có stack riêng. |
| **Thread-local storage (TLS)** | Lưu dữ liệu có phạm vi một luồng, không chia sẻ như biến chung thông thường. | Riêng theo luồng. |
| **Scheduling state** | Cho biết luồng đang sẵn sàng, chạy, chờ, bị tạm dừng hoặc kết thúc. | Riêng theo luồng. |
| **Thông tin ưu tiên/affinity** | Có thể ảnh hưởng cách luồng được lập lịch hoặc CPU nào được phép chạy. | Thường gắn với luồng, tùy hệ thống. |
| **Trạng thái đồng bộ/chờ** | Ghi nhận luồng đang đợi khóa, sự kiện, I/O hoặc điều kiện nào. | Trạng thái chờ thuộc luồng; đối tượng đồng bộ có thể được chia sẻ. |
| **Không gian địa chỉ và heap của tiến trình** | Chứa mã, dữ liệu toàn cục, vùng cấp phát động và nhiều tài nguyên chung. | Thường dùng chung giữa các luồng trong tiến trình. |

Danh sách trên là mô hình khái quát. Một số trạng thái được giữ trong cấu trúc của kernel, một số trong runtime hoặc vùng dữ liệu của luồng; cách lưu thanh ghi và trạng thái phụ thuộc CPU, ABI và hệ điều hành.

### 3.1. Program counter và thanh ghi CPU

CPU thực hiện lệnh theo một luồng điều khiển. **Program counter (PC)** hoặc **instruction pointer (IP)** xác định vị trí thực thi hiện tại theo kiến trúc. Các thanh ghi khác có thể chứa:

- Giá trị đang tính toán.
- Địa chỉ vùng nhớ đang truy cập.
- Tham số và kết quả trung gian.
- Trạng thái điều kiện hoặc cờ của CPU.
- Thông tin cần bảo toàn theo quy ước gọi hàm.

Khi chuyển CPU từ luồng A sang luồng B, trạng thái cần thiết của A phải được lưu; trạng thái của B được khôi phục để B tiếp tục đúng vị trí và dữ liệu của nó.

Một luồng không có PC riêng thì không thể duy trì một dòng thực thi độc lập với luồng khác. Đây là điểm cốt lõi phân biệt nhiều luồng với việc chỉ có nhiều hàm hoặc nhiều dữ liệu trong cùng một lần thực thi tuần tự.

### 3.2. Stack riêng theo luồng

Mỗi luồng thường có stack riêng để lưu các khung gọi hàm (*call frames*), biến cục bộ theo quy ước thực thi, địa chỉ quay lại và dữ liệu tạm. Khi một luồng gọi hàm, stack của luồng đó thay đổi; luồng khác có stack riêng nên việc gọi hàm của nó không ghi đè trực tiếp lên stack của luồng đầu.

Ví dụ:

```text
Luồng A:
  main()
    -> process_order()
         -> calculate_total()

Luồng B:
  main()
    -> write_log()
         -> format_message()
```

Hai luồng có thể đang ở các vị trí lời gọi khác nhau. Khi A chờ I/O, B có thể tiếp tục dùng CPU; stack của A vẫn giữ các khung gọi để A quay lại khi được đánh thức.

Stack có dung lượng hữu hạn. Đệ quy quá sâu, cấp phát dữ liệu cục bộ quá lớn hoặc vòng gọi không kết thúc có thể gây tràn stack. Kích thước mặc định, cách cấp phát và cách báo lỗi khác nhau theo môi trường.

### 3.3. Thread-local storage

**Thread-local storage (TLS)** là cơ chế cho phép mỗi luồng có một bản dữ liệu riêng dưới cùng một tên hoặc giao diện truy cập. Ví dụ, một hệ thống có thể giữ mã định danh yêu cầu hiện tại, vùng dữ liệu phục vụ thư viện hoặc trạng thái chẩn đoán riêng cho mỗi luồng.

Nếu hai luồng cùng truy cập một biến toàn cục thông thường, chúng có thể đang đọc/ghi cùng một vùng nhớ. Nếu dữ liệu được đặt trong TLS, mỗi luồng nhìn thấy bản riêng của nó theo quy tắc TLS.

TLS hữu ích để tránh phải truyền một số trạng thái qua nhiều tầng gọi, nhưng không thay thế dữ liệu chia sẻ. Nếu cần chia sẻ kết quả giữa các luồng, TLS không tự đồng bộ hoặc hợp nhất những bản riêng đó.

### 3.4. Trạng thái lập lịch

Hệ điều hành hoặc runtime cần biết luồng có thể chạy ngay, đang sử dụng CPU hay phải chờ một điều kiện. Trạng thái này giúp scheduler quyết định luồng nào được thực thi tiếp theo.

Ví dụ, một luồng đang chờ dữ liệu từ socket có thể chuyển sang trạng thái chờ; khi dữ liệu sẵn sàng, hệ thống đánh thức nó và đưa nó về trạng thái có thể được lập lịch. Trạng thái này không có nghĩa dữ liệu đã được xử lý; nó chỉ cho biết điều kiện thực thi đã thay đổi.

## 4. Những gì các luồng chia sẻ trong cùng tiến trình

Trong mô hình tiến trình đa luồng thông dụng, các luồng thường chia sẻ:

- Mã chương trình và thư viện đã nạp.
- Không gian địa chỉ của tiến trình.
- Heap và các vùng dữ liệu toàn cục/tĩnh.
- Nhiều handle hoặc tài nguyên tiến trình, tùy hệ điều hành.
- Cấu hình và trạng thái chung do ứng dụng quản lý.

Điều này giúp các luồng trao đổi dữ liệu nhanh qua bộ nhớ chung, không phải sao chép toàn bộ dữ liệu qua một ranh giới tiến trình. Nhưng nó cũng tạo ra nguy cơ **tranh chấp dữ liệu**: hai luồng có thể đọc và ghi cùng một đối tượng cùng lúc.

| Thành phần | Luồng trong cùng tiến trình thường có |
| --- | --- |
| Mã thực thi đã nạp | Dùng chung |
| Heap / dữ liệu toàn cục | Dùng chung |
| Stack | Riêng |
| PC và trạng thái thanh ghi | Riêng |
| TLS | Riêng |
| Bộ đếm/trạng thái scheduler | Riêng theo luồng |
| Quyền và không gian địa chỉ | Thường kế thừa/chia sẻ theo tiến trình |
| Tài nguyên mở | Nhiều loại được chia sẻ hoặc tham chiếu qua bảng tài nguyên tiến trình; chi tiết tùy OS |

**Chia sẻ tài nguyên không có nghĩa các luồng tự động truy cập an toàn.** Một đối tượng dùng chung cần quy tắc đồng bộ hoặc thiết kế tránh ghi đồng thời. Ngoài ra, một số hệ thống có cơ chế trạng thái gắn với luồng hoặc handle riêng, nên không nên giả định mọi thứ ngoài stack đều chia sẻ.

## 5. Scheduler và việc chuyển đổi ngữ cảnh

### 5.1. Scheduler chọn luồng nào được chạy

Trên máy có nhiều luồng sẵn sàng hơn số CPU logic có thể thực thi cùng lúc, hệ điều hành hoặc runtime phải lựa chọn luồng nào được cấp thời gian xử lý. Thành phần này thường được gọi là **scheduler (bộ lập lịch)**.

Quyết định lập lịch có thể phụ thuộc:

- Trạng thái ready/running/waiting.
- Mức ưu tiên và chính sách lập lịch.
- CPU affinity hoặc nhóm tài nguyên được phép sử dụng.
- Tính công bằng, deadline hoặc yêu cầu thời gian thực.
- Tải hệ thống, số lõi và các luồng đang chờ.

Một số runtime còn có scheduler ở cấp tác vụ; scheduler của runtime quyết định tác vụ nào chạy trên luồng, còn scheduler của hệ điều hành quyết định luồng nào được CPU thực thi. Đây là hai tầng điều phối khác nhau.

### 5.2. Context switch là gì?

**Context switch (chuyển đổi ngữ cảnh)** là quá trình dừng thực thi một luồng/đơn vị xử lý và chuyển sang một đơn vị khác. Với chuyển đổi giữa các luồng hệ điều hành, hệ thống thường cần lưu trạng thái CPU của luồng đang rời CPU và khôi phục trạng thái của luồng tiếp theo.

```mermaid
sequenceDiagram
    participant CPU as CPU
    participant OS as Hệ điều hành / scheduler
    participant A as Luồng A
    participant B as Luồng B
    A->>CPU: Đang thực thi
    CPU->>OS: Sự kiện lập lịch / A phải chờ
    OS->>OS: Lưu PC, thanh ghi và trạng thái cần thiết của A
    OS->>OS: Chọn luồng B và khôi phục trạng thái của B
    OS->>B: Tiếp tục thực thi
    B->>CPU: Chạy trên CPU
```

Sơ đồ giản lược quá trình; nguyên nhân chuyển đổi có thể là hết quantum, luồng chờ I/O, bị ngắt, nhường CPU hoặc scheduler có quyết định khác.

Context switch có chi phí: lưu/khôi phục trạng thái, thay đổi dữ liệu scheduler, có thể ảnh hưởng cache CPU và TLB, cũng như làm tăng thời gian chuyển tiếp không tạo ra kết quả nghiệp vụ trực tiếp. Tuy nhiên, context switch là cơ chế cần thiết để chia sẻ CPU giữa các luồng có thể chạy.

Không nên kết luận rằng **mọi lần đổi từ tác vụ A sang tác vụ B đều cần context switch của kernel**. Một runtime có thể chuyển giữa các tác vụ người dùng trên cùng một luồng mà không chuyển luồng kernel.

### 5.3. Preemptive và cooperative scheduling

Hai cách tổ chức lập lịch thường được phân biệt:

- **Preemptive scheduling:** scheduler có thể tạm dừng một luồng đang chạy để cấp CPU cho luồng khác, theo chính sách và điều kiện của hệ thống.
- **Cooperative scheduling:** đơn vị thực thi chủ động nhường quyền hoặc trả quyền điều khiển tại những điểm xác định.

Một hệ điều hành có thể lập lịch preemptive cho các luồng kernel, trong khi một runtime lại điều phối coroutine theo kiểu cooperative ở bên trong mỗi luồng. Hai cơ chế có thể cùng tồn tại ở các tầng khác nhau.

## 6. Luồng hệ điều hành và luồng do runtime quản lý

Từ "thread" đôi khi được dùng cho nhiều loại đơn vị thực thi. Cần xác định **ai lập lịch** và **đơn vị nào được ánh xạ tới CPU**.

### 6.1. Kernel thread (luồng hệ điều hành)

Kernel thread là luồng mà hệ điều hành nhận biết và quản lý trong cơ chế lập lịch. Nó có thể được scheduler đưa lên CPU, chờ I/O hoặc bị tạm dừng theo trạng thái hệ thống.

Ưu điểm:

- Hệ điều hành có thể lập lịch các luồng trên nhiều CPU logic.
- Một luồng chờ I/O thường không buộc toàn bộ luồng khác trong tiến trình phải chờ theo.
- Có thể tận dụng nhiều lõi khi công việc thực sự song song và hệ thống cho phép.

Chi phí có thể gồm tạo luồng, stack, cấu trúc quản lý, chuyển đổi ngữ cảnh và đồng bộ. Số lượng luồng lớn không phải lúc nào cũng tăng hiệu năng.

### 6.2. User-level thread / green thread

Một số runtime quản lý đơn vị thực thi ở không gian người dùng. Runtime có thể tạo nhiều tác vụ hoặc luồng nhẹ rồi điều phối chúng trên một hoặc nhiều luồng hệ điều hành.

Ưu điểm tiềm năng:

- Chi phí tạo/chuyển giữa đơn vị thực thi có thể thấp hơn luồng kernel trong một số triển khai.
- Runtime có thể điều phối công việc theo đặc điểm ứng dụng.
- Có thể quản lý số lượng lớn tác vụ chờ mà không cần một kernel thread cho từng tác vụ.

Giới hạn:

- Nếu nhiều user-level task cùng chạy trên một kernel thread và một thao tác chặn làm chặn thread đó, những task khác trên thread có thể bị ảnh hưởng nếu runtime không chuyển được thao tác chờ thành bất đồng bộ.
- Việc chạy song song phụ thuộc số luồng kernel mà runtime sử dụng và cách ánh xạ.
- Runtime phải quản lý scheduler, stack, trạng thái và cơ chế chờ/đánh thức.

### 6.3. Các mô hình ánh xạ

| Mô hình | Quan hệ | Đặc điểm |
| --- | --- | --- |
| **N:1** | N user-level thread trên 1 kernel thread | Chuyển tác vụ có thể nhẹ; không tận dụng nhiều CPU song song qua một kernel thread, và thao tác chặn có thể ảnh hưởng toàn bộ nhóm. |
| **1:1** | Mỗi thread ứng dụng tương ứng một kernel thread | OS trực tiếp lập lịch; có thể chạy song song, nhưng số luồng chịu chi phí và giới hạn hệ thống. |
| **M:N** | M user-level thread ánh xạ lên N kernel thread | Runtime phân phối nhiều tác vụ trên một nhóm luồng OS; linh hoạt hơn nhưng quản lý phức tạp. |

Đây là các mô hình khái quát. Hệ điều hành và runtime thực tế có thể có cách triển khai khác hoặc thay đổi theo phiên bản.

### 6.4. Thread, fiber và coroutine không hoàn toàn đồng nghĩa

| Đơn vị | Mô tả |
| --- | --- |
| **Thread** | Dòng thực thi có ngữ cảnh riêng; có thể là kernel thread hoặc đơn vị được runtime quản lý. |
| **Fiber** | Đơn vị thực thi nhẹ thường được lập lịch ở user space; cách chuyển quyền có thể mang tính cooperative. |
| **Coroutine** | Đơn vị có thể tạm dừng và tiếp tục từ trạng thái đã lưu; cách ánh xạ lên thread phụ thuộc runtime. |
| **Task / job** | Đơn vị công việc được lập lịch; có thể không có stack hoặc thread riêng liên tục. |

Tên gọi giữa các nền tảng không luôn thống nhất. Khi đọc tài liệu, hãy xác định **đơn vị nào có stack riêng, ai lập lịch, thao tác chờ ảnh hưởng đến ai và có thể chạy song song trên nhiều CPU hay không**.

## 7. Concurrency và parallelism

**Concurrency (đồng thời)** là khả năng quản lý nhiều công việc có thời gian thực hiện chồng lấn; **parallelism (song song)** là việc thực sự thực hiện nhiều công việc cùng lúc trên nhiều tài nguyên xử lý.

```mermaid
flowchart TB
    subgraph C["Đồng thời trên một CPU logic"]
        A1["A chạy"] --> A2["A chờ"]
        A2 --> B1["B chạy"]
        B1 --> B2["B nhường"]
        B2 --> A3["A tiếp tục"]
    end
    subgraph P["Song song trên nhiều CPU logic"]
        X1["CPU 1: A chạy"] --- X2["CPU 2: B chạy"]
    end
```

Một chương trình có nhiều luồng có thể tạo concurrency ngay cả khi máy chỉ có một CPU logic; scheduler luân phiên cấp thời gian. Muốn parallelism, hệ thống cần nhiều tài nguyên xử lý có thể thực thi đồng thời và công việc phải được phân chia phù hợp.

| Tình huống | Concurrency | Parallelism |
| --- | --- | --- |
| Một CPU luân phiên giữa A và B | Có | Không tại cùng thời điểm |
| Hai CPU chạy A và B cùng lúc | Có | Có |
| Một luồng tuần tự xử lý A rồi B | Không nhất thiết | Không |
| Nhiều tác vụ bất đồng bộ cùng chờ mạng | Có | Có thể không, nếu chủ yếu chờ |

Thêm luồng không tự động làm chương trình nhanh hơn. Nếu mọi luồng tranh chấp một khóa hoặc cùng chờ một thiết bị I/O, throughput có thể không tăng; chi phí đồng bộ và context switch thậm chí có thể làm chương trình chậm hơn.

## 8. Vì sao chia sẻ dữ liệu giữa các luồng cần đồng bộ?

Giả sử hai luồng cùng tăng một biến đếm dùng chung. Phép tăng có thể gồm nhiều thao tác: đọc giá trị, cộng một và ghi lại. Nếu hai luồng xen kẽ các bước, một lần cập nhật có thể bị mất.

Ví dụ:

```text
Giá trị ban đầu: counter = 10

Luồng A: đọc counter -> 10
Luồng B: đọc counter -> 10
Luồng A: tính 10 + 1 -> 11
Luồng B: tính 10 + 1 -> 11
Luồng A: ghi counter = 11
Luồng B: ghi counter = 11

Kết quả thực tế: 11
Kết quả mong đợi nếu cả hai lần tăng được tính: 12
```

Đây là **race condition**: kết quả phụ thuộc thứ tự hoặc thời điểm các luồng truy cập trạng thái chung. Một dạng phổ biến là **data race**, khi nhiều luồng truy cập cùng vùng nhớ, có ít nhất một thao tác ghi và thiếu cơ chế đồng bộ theo mô hình bộ nhớ liên quan.

Không phải mọi race condition đều là data race: thứ tự sự kiện có thể gây lỗi nghiệp vụ ngay cả khi từng thao tác đọc/ghi riêng lẻ là an toàn theo cơ chế bộ nhớ. Ví dụ hai giao dịch cùng kiểm tra số dư rồi cùng trừ tiền có thể vi phạm quy tắc nghiệp vụ nếu không được phối hợp.

## 9. Các cơ chế đồng bộ thường gặp

### 9.1. Mutex / lock

Mutex bảo vệ một vùng dữ liệu hoặc thao tác bằng cách cho phép một luồng sở hữu khóa tại một thời điểm theo quy tắc của cơ chế. Luồng khác cần chờ hoặc xử lý tình huống khóa đang bận.

```text
lock(counter_mutex)
    counter = counter + 1
unlock(counter_mutex)
```

Mã giả thể hiện vùng tới hạn (*critical section*). Trong triển khai thực tế, phải bảo đảm khóa được mở kể cả khi thao tác gặp lỗi hoặc rời khỏi hàm sớm.

### 9.2. Atomic operation

Thao tác nguyên tử cung cấp hành vi đọc/ghi/cập nhật không bị quan sát như một chuỗi bước rời rạc theo bảo đảm của API và mô hình bộ nhớ. Atomic phù hợp với bộ đếm, cờ trạng thái hoặc cấu trúc đồng bộ nhất định, nhưng không tự biến một chuỗi nhiều thao tác nghiệp vụ thành giao dịch nguyên tử.

### 9.3. Condition variable / sự kiện

Condition variable cho phép một luồng chờ đến khi điều kiện được thỏa mãn. Luồng chờ thường kết hợp condition variable với mutex và phải kiểm tra lại điều kiện sau khi được đánh thức; việc được đánh thức không tự chứng minh điều kiện mong đợi vẫn đúng.

### 9.4. Semaphore

Semaphore duy trì một bộ đếm đồng bộ để giới hạn số lượng quyền truy cập hoặc báo hiệu số đơn vị tài nguyên/sự kiện sẵn có. Ví dụ một semaphore có giá trị tối đa 8 có thể giới hạn số công việc đồng thời truy cập một nhóm tài nguyên.

### 9.5. Read-write lock và barrier

- **Read-write lock:** cho phép nhiều bên đọc đồng thời trong khi việc ghi cần quyền độc quyền theo quy tắc khóa.
- **Barrier:** yêu cầu các luồng trong một nhóm chờ cho đến khi đủ thành viên tới một điểm đồng bộ.

### 9.6. Message passing

Thay vì cùng ghi vào dữ liệu chung, các luồng có thể gửi thông điệp qua hàng đợi hoặc kênh giao tiếp. Cách này giúp xác định rõ bên gửi, bên nhận và quyền sở hữu dữ liệu, nhưng vẫn cần quy tắc về thứ tự, dung lượng hàng đợi, backpressure và vòng đời thông điệp.

Không có cơ chế đồng bộ nào luôn phù hợp. Mutex đơn giản cho vùng tới hạn; atomic hữu ích cho thao tác nhỏ; message passing phù hợp khi muốn tách quyền sở hữu trạng thái. Chọn cơ chế dựa trên dữ liệu, tần suất truy cập và yêu cầu hiệu năng.

## 10. Những lỗi đồng thời thường gặp

| Lỗi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Race condition** | Kết quả phụ thuộc thứ tự hoặc thời điểm các công việc. | Hai yêu cầu cập nhật cùng trạng thái mà không phối hợp. |
| **Data race** | Truy cập bộ nhớ đồng thời có ghi mà thiếu đồng bộ cần thiết. | Một luồng ghi biến trong khi luồng khác đọc không có bảo đảm. |
| **Deadlock** | Các luồng chờ nhau theo vòng khiến không bên nào tiến triển. | A giữ khóa X chờ Y; B giữ Y chờ X. |
| **Starvation** | Một luồng liên tục không được cấp tài nguyên hoặc cơ hội chạy. | Luồng ưu tiên thấp bị các luồng khác chiếm tài nguyên. |
| **Livelock** | Các luồng vẫn hoạt động nhưng liên tục phản ứng khiến không đạt tiến triển hữu ích. | Hai bên liên tục nhường nhau và thử lại. |
| **Priority inversion** | Luồng ưu tiên cao phải chờ tài nguyên do luồng ưu tiên thấp giữ, trong khi luồng trung gian cản trở. | Tác vụ thời gian thực chờ mutex. |
| **False sharing** | Các luồng sửa các dữ liệu khác nhau nhưng nằm trên cùng cache line, gây giao tranh cache. | Bộ đếm độc lập đặt sát nhau trong bộ nhớ. |

Ví dụ deadlock:

```text
Luồng A:
    lock(X)
    lock(Y)

Luồng B:
    lock(Y)
    lock(X)
```

Nếu A giữ X và đợi Y, đồng thời B giữ Y và đợi X, cả hai có thể chờ vô hạn. Một biện pháp phổ biến là **thống nhất thứ tự lấy khóa** ở mọi đường thực thi, hoặc thiết kế lại để giảm số khóa cần giữ đồng thời.

## 11. Vòng đời của một luồng

Một luồng thường trải qua các giai đoạn khái quát:

1. **Created:** cấu trúc quản lý và ngữ cảnh ban đầu được tạo.
2. **Ready:** đủ điều kiện để được scheduler cấp CPU.
3. **Running:** đang thực hiện lệnh trên CPU.
4. **Blocked / Waiting:** chờ I/O, khóa, sự kiện hoặc điều kiện.
5. **Ready again:** điều kiện chờ được đáp ứng và luồng có thể chạy tiếp.
6. **Terminating:** hoàn tất hàm công việc, bị yêu cầu hủy hoặc gặp lỗi không thể tiếp tục.
7. **Terminated / joined / resources reclaimed:** trạng thái kết thúc được ghi nhận và tài nguyên quản lý luồng được thu hồi theo quy tắc môi trường.

Tên và số lượng trạng thái thực tế tùy hệ thống. Một số runtime biểu diễn nhiều trạng thái chờ riêng; một số API dùng trạng thái joinable/detached để quản lý việc thu nhận kết quả kết thúc.

### 11.1. Tạo và bắt đầu luồng

Khi tạo luồng, hệ thống/runtime thường cần thiết lập stack, trạng thái ban đầu, hàm hoặc điểm vào công việc và thông tin scheduler. Việc tạo luồng có thể thất bại do hết tài nguyên, vượt giới hạn hệ thống hoặc cấu hình không phù hợp.

Một chương trình nên xử lý trường hợp không tạo được luồng. Không nên giả định yêu cầu tạo luồng luôn thành công, đặc biệt khi số lượng công việc tăng theo dữ liệu đầu vào.

### 11.2. Chờ luồng hoàn tất (join)

Một luồng có thể đợi luồng khác kết thúc để thu nhận trạng thái hoặc kết quả. Cơ chế này thường được gọi là **join**.

Ví dụ:

```text
worker = create_thread(process_batch, batch)
result = wait_for_thread_completion(worker)
combine(result)
```

Join tạo điểm đồng bộ: sau khi chờ thành công, bên gọi biết luồng kia đã kết thúc theo hợp đồng của API. Nếu chờ một luồng bị kẹt vô hạn, luồng gọi cũng có thể bị chặn; vì vậy hệ thống cần timeout hoặc cơ chế hủy nếu bài toán yêu cầu.

### 11.3. Luồng detached hoặc không cần thu nhận kết quả

Một số API cho phép đánh dấu luồng không cần được join tường minh; tài nguyên kết thúc được thu hồi theo quy tắc nền tảng. Cách gọi là detached hoặc tương đương. Điều đó không có nghĩa luồng có thể tiếp tục truy cập tài nguyên của tiến trình sau khi tiến trình đã kết thúc.

Luồng detached phù hợp với công việc nền có vòng đời được quản lý rõ, nhưng cần có cơ chế báo lỗi và giám sát; nếu không, lỗi của luồng nền có thể bị bỏ sót.

### 11.4. Hủy và kết thúc luồng

Hủy luồng cần được thiết kế cẩn thận. Nếu dừng tại một thời điểm bất kỳ, luồng có thể đang giữ khóa, cập nhật dữ liệu dở dang hoặc sở hữu tài nguyên chưa đóng.

Một thiết kế thường ưu tiên **cooperative cancellation**:

- Bên quản lý đặt cờ hoặc gửi tín hiệu hủy.
- Luồng kiểm tra yêu cầu tại các điểm an toàn.
- Luồng ngừng nhận công việc mới.
- Luồng hoàn tất hoặc hủy phần việc đang làm theo hợp đồng.
- Luồng giải phóng tài nguyên và báo kết thúc.

Không phải mọi môi trường đều hỗ trợ hủy an toàn tại bất kỳ lệnh nào. Cơ chế cưỡng bức có thể làm trạng thái chung không nhất quán hoặc để lại tài nguyên đang khóa.

## 12. Ví dụ: xử lý một lô công việc bằng nhiều luồng

Giả sử ứng dụng cần xử lý 1.000 bản ghi. Một cách tổ chức là chia dữ liệu thành các lô, giao cho một nhóm worker và tổng hợp kết quả.

```text
records = load_records()
batches = split_into_batches(records, batch_size)
results = create_result_slots(batches.count)

for each batch in batches:
    submit_task(worker_pool, process_batch, batch, results)

wait_until_all_tasks_complete()
report = combine(results)
write_report(report)
```

Ví dụ này mô tả một **worker pool**: số luồng được tạo và tái sử dụng, thay vì tạo một luồng mới cho từng bản ghi. Pool giúp kiểm soát số lượng luồng và giới hạn tài nguyên. Cách chia lô và tổng hợp cần bảo đảm các worker không ghi đè cùng vùng dữ liệu nếu không có đồng bộ.

### 12.1. Điều gì xảy ra khi một worker lỗi?

Cần định nghĩa:

- Worker có thể thử lại công việc không?
- Kết quả một phần có được giữ không?
- Công việc có tác dụng phụ bên ngoài như ghi database hay gửi thông điệp không?
- Khi một worker thất bại, các worker khác tiếp tục hay bị hủy?
- Ai chịu trách nhiệm thu nhận lỗi và giải phóng tài nguyên?

Nếu mỗi worker cập nhật một kết quả riêng, tổng hợp sau khi tất cả hoàn tất có thể đơn giản hơn việc nhiều worker cùng sửa một biến tổng. Thiết kế dữ liệu giảm chia sẻ thường làm giảm nhu cầu khóa và nguy cơ race.

## 13. Hiệu năng và chi phí khi dùng nhiều luồng

Thêm luồng có thể tăng throughput khi công việc có thể chia nhỏ và tài nguyên xử lý còn dư. Nhưng lợi ích bị giới hạn bởi:

- Chi phí tạo, quản lý và chuyển đổi ngữ cảnh.
- Đồng bộ và tranh chấp khóa.
- Băng thông bộ nhớ và cache.
- I/O hoặc dịch vụ ngoài vốn đã là nút thắt.
- Số CPU logic và chính sách scheduler.
- Công việc tuần tự không thể chia song song.

Ví dụ, nếu 90% thời gian có thể song song và 10% bắt buộc tuần tự, tăng số CPU không thể làm toàn bộ công việc nhanh lên vô hạn. Phần tuần tự vẫn là giới hạn. Ngoài ra, nếu chia thành quá nhiều luồng nhỏ, chi phí điều phối có thể vượt lợi ích tính toán.

### 13.1. Thread pool và giới hạn số luồng

Thread pool duy trì một số luồng worker để nhận nhiều công việc. Pool giúp tránh tạo/hủy luồng liên tục và kiểm soát mức concurrency.

Kích thước pool cần dựa trên loại công việc:

- Công việc CPU-bound thường cần cân nhắc số CPU logic và phần việc song song.
- Công việc I/O-bound có thể có nhiều tác vụ chờ, nhưng tạo quá nhiều luồng vẫn tốn bộ nhớ và chi phí quản lý.
- Công việc có giới hạn dịch vụ ngoài cần backpressure để không gửi quá nhiều yêu cầu đồng thời.

Không có con số luồng tối ưu cho mọi ứng dụng. Cần đo trên tải thực tế và theo dõi hàng đợi, thời gian chờ, throughput, latency và RAM.

### 13.2. Khi nào không cần thêm thread?

Nếu công việc chủ yếu chờ I/O, event loop hoặc tác vụ bất đồng bộ có thể phù hợp hơn một luồng hệ điều hành cho mỗi kết nối. Nếu dữ liệu cần chia sẻ phức tạp và phần tính toán không đủ lớn, một luồng đơn giản có thể dễ kiểm chứng và đạt hiệu năng tốt hơn.

Chọn luồng nên dựa trên nhu cầu thực: tách công việc độc lập, tận dụng CPU song song, cô lập thao tác chặn hoặc đáp ứng deadline. Đừng tạo luồng chỉ vì chương trình có nhiều chức năng.

## 14. Quan sát và chẩn đoán vấn đề liên quan đến luồng

| Dấu hiệu | Điều cần kiểm tra | Câu hỏi chẩn đoán |
| --- | --- | --- |
| CPU thấp, công việc không tiến triển | Trạng thái chờ, I/O, khóa và phụ thuộc | Luồng đang chờ điều gì? |
| CPU cao, throughput thấp | Vòng lặp, lock contention, context switch | CPU đang làm công việc hữu ích hay điều phối/lặp lại? |
| Số luồng tăng liên tục | Thread creation, pool, vòng đời task | Có luồng nào không kết thúc hoặc bị rò rỉ không? |
| Kết quả sai khi tăng concurrency | Race condition, data race, memory ordering | Dữ liệu dùng chung được bảo vệ thế nào? |
| Một luồng chờ vô hạn | Deadlock, condition không được báo, I/O không timeout | Ai cần đánh thức luồng và điều kiện có thể xảy ra không? |
| p99 tăng đột biến | GC/runtime pause, lock, scheduler, I/O | Có đợt chờ hoặc tác vụ nền nào trùng thời điểm không? |
| Tiến trình không thoát | Worker nền, join vô hạn, handle chưa đóng | Luồng nào còn sống và vì sao chưa kết thúc? |

Các công cụ quan sát có thể hiển thị ID luồng, trạng thái, stack trace, CPU time, thời gian chờ và các khóa đang giữ. Khi phân tích, cần đối chiếu với mã và tài nguyên dùng chung; chỉ nhìn số lượng luồng chưa đủ giải thích nguyên nhân.

### 14.1. Đọc stack của nhiều luồng

Một lần chụp stack có thể cho biết:

- Luồng nào đang chạy tính toán.
- Luồng nào đang đợi I/O hoặc timer.
- Luồng nào đang chờ mutex hoặc condition.
- Các luồng có đang chờ nhau theo vòng hay không.
- Luồng chính đang chờ một worker nào đó hoàn tất không.

Một ảnh chụp đơn lẻ chỉ là trạng thái tại một thời điểm. Để xác nhận deadlock hoặc nghẽn kéo dài, có thể cần nhiều ảnh chụp theo thời gian và đối chiếu trạng thái khóa/tiến triển.

## 15. Những ngộ nhận thường gặp

**“Một tiến trình chỉ có một stack.”** Không. Trong mô hình đa luồng, mỗi luồng thường có stack riêng.

**“Các luồng cùng tiến trình có bộ nhớ riêng biệt hoàn toàn.”** Không. Chúng thường chia sẻ không gian địa chỉ và heap, vì vậy có thể trao đổi dữ liệu trực tiếp nhưng cũng có nguy cơ tranh chấp.

**“Mỗi thread có một bản sao riêng của toàn bộ dữ liệu chương trình.”** Không. PC, thanh ghi, stack và TLS là những trạng thái riêng thường gặp; mã và nhiều dữ liệu tiến trình được dùng chung.

**“Nhiều thread luôn chạy song song.”** Không. Chúng có thể chỉ luân phiên trên một CPU logic; parallelism cần nhiều tài nguyên thực thi cùng lúc.

**“Tạo càng nhiều thread càng nhanh.”** Không. Chi phí quản lý, chuyển đổi ngữ cảnh, bộ nhớ và đồng bộ có thể làm hiệu năng giảm.

**“Coroutine và thread là một.”** Không. Coroutine có thể tạm dừng/tiếp tục theo runtime và được ánh xạ lên thread theo nhiều cách; không nhất thiết có thread hệ điều hành riêng.

**“Có mutex là không còn lỗi đồng thời.”** Không. Có thể khóa sai phạm vi, deadlock, starvation hoặc lỗi thứ tự nghiệp vụ dù từng vùng dữ liệu có khóa.

**“Kết thúc thread nghĩa là tiến trình cũng kết thúc.”** Không. Tiến trình có thể tiếp tục khi các luồng khác còn hoạt động; quy tắc cụ thể khi luồng chính kết thúc tùy môi trường.

## 16. Câu hỏi tự kiểm tra

**Tình huống 1.** Hai luồng cùng tiến trình đang thực hiện hai hàm khác nhau. Vì sao một luồng có thể bị tạm dừng rồi tiếp tục đúng vị trí trước đó?

Vì hệ thống/runtime lưu ngữ cảnh riêng của luồng, gồm vị trí lệnh, trạng thái thanh ghi và thông tin thực thi cần thiết; khi được lập lịch lại, trạng thái được khôi phục.

**Tình huống 2.** Hai luồng có stack riêng. Chúng có thể cùng sửa một đối tượng trên heap không?

Có. Heap thường thuộc không gian địa chỉ chung của tiến trình. Stack riêng không làm dữ liệu heap tự động riêng hoặc an toàn; cần quy tắc đồng bộ hoặc quyền sở hữu rõ.

**Tình huống 3.** Một máy có một CPU logic nhưng chương trình dùng nhiều luồng. Chương trình có concurrency không?

Có thể có. Scheduler luân phiên các luồng để nhiều công việc cùng tiến triển theo thời gian. Tuy nhiên, chúng không thực sự thực thi song song cùng một thời điểm trên một CPU logic.

**Tình huống 4.** Một worker pool có 100 luồng nhưng chỉ có 4 CPU logic. Có chắc chắn tăng số luồng lên 200 sẽ tăng throughput?

Không. Cần xét công việc CPU-bound hay I/O-bound, mức chờ, contention, chi phí chuyển đổi, bộ nhớ và giới hạn dịch vụ ngoài. Đo tải thực tế mới xác định được điểm phù hợp.

**Tình huống 5.** Một luồng bị hủy khi đang giữ mutex. Điều gì có thể xảy ra?

Nếu cơ chế hủy không bảo đảm giải phóng khóa, các luồng khác có thể chờ vô hạn. Thiết kế nên dùng hủy có phối hợp và bảo đảm khóa/tài nguyên được giải phóng tại các điểm an toàn.

## Tổng kết

Một luồng là một dòng thực thi có **ngữ cảnh riêng**, thường gồm program counter, trạng thái thanh ghi, stack, TLS và thông tin lập lịch. Các luồng trong cùng tiến trình thường chia sẻ mã, heap và nhiều tài nguyên, nhờ đó có thể trao đổi dữ liệu nhanh nhưng phải xử lý đồng bộ và quyền sở hữu dữ liệu.

Scheduler quyết định luồng nào được cấp CPU; context switch lưu và khôi phục trạng thái để các luồng thay phiên hoặc chạy trên nhiều CPU. Cần phân biệt thread hệ điều hành với đơn vị thực thi do runtime quản lý, đồng thời phân biệt concurrency với parallelism. Khi thiết kế đa luồng, hãy xác định dữ liệu nào dùng chung, cách đồng bộ, vòng đời tạo/chờ/hủy luồng và cách quan sát các trạng thái chờ hoặc tranh chấp.

Hiểu ngữ cảnh thực thi riêng và tài nguyên dùng chung là nền tảng để giải thích cách chương trình đa luồng hoạt động, vì sao race condition hoặc deadlock xuất hiện và khi nào thêm luồng thực sự cải thiện hiệu năng.
