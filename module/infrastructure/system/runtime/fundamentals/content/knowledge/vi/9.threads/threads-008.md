# Nhóm luồng, hàng đợi công việc và tái sử dụng luồng

Một chương trình có thể cần xử lý nhiều yêu cầu, sự kiện hoặc tác vụ trong cùng một khoảng thời gian. Nếu mỗi công việc đều tạo một luồng mới rồi kết thúc luồng ngay khi hoàn tất, chi phí tạo/hủy luồng có thể tăng cao, số lượng luồng khó kiểm soát và tài nguyên hệ thống dễ bị tiêu thụ quá mức. Một cách tổ chức phổ biến là **đưa công việc vào hàng đợi, để một nhóm luồng xử lý công việc và tái sử dụng các luồng sau khi chúng hoàn tất**.

Trong module **RUNTIME_FUNDAMENTALS**, chủ đề này thuộc phạm vi runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các khái niệm có thể xuất hiện trong máy chủ, ứng dụng desktop, dịch vụ nền, hệ thống xử lý dữ liệu, runtime của máy ảo hoặc firmware có hệ điều hành thời gian thực. API và cách triển khai cụ thể khác nhau, nhưng các vấn đề về vòng đời luồng, phân phối công việc, đồng bộ và giới hạn tài nguyên có tính tổng quát.

## 1. Tách công việc khỏi luồng thực thi

### 1.1. Công việc là gì, luồng là gì?

**Công việc** (*work item* hoặc *task*) là một đơn vị xử lý mà chương trình muốn hoàn thành: xử lý một yêu cầu, đọc một tệp, tính toán một phần dữ liệu, gửi thông báo hoặc phản ứng với một sự kiện.

**Luồng thực thi** (*thread*) là một dòng điều khiển có trạng thái thực thi riêng, được hệ điều hành hoặc bộ thực thi quản lý. Luồng có thể chạy các lệnh, chờ tài nguyên, bị tạm dừng và tiếp tục. Một luồng có stack và trạng thái CPU riêng; các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên khác.

Hai khái niệm này không đồng nhất:

- Một luồng có thể xử lý nhiều công việc trong suốt vòng đời của nó.
- Một công việc có thể được thực hiện bởi một luồng hoặc chia thành nhiều phần việc.
- Một tác vụ logic có thể tồn tại trong hàng đợi khi chưa có luồng nào thực hiện nó.
- Một luồng có thể chờ mà không có công việc đang chạy, hoặc tạm ngừng để chờ I/O rồi tiếp tục.

Nếu gắn mỗi công việc với một luồng riêng, chương trình tạo ra mối quan hệ gần như một-một. Nếu tách hai khái niệm, chương trình có thể quản lý một tập công việc lớn hơn số luồng đang hoạt động và phân phối chúng theo khả năng xử lý.

### 1.2. Mô hình tổng quát

~~~text
Nguồn công việc
 (yêu cầu, sự kiện, tác vụ nền)
            │
            ▼
      Hàng đợi công việc
            │
            ▼
     Bộ điều phối / scheduler
            │
      ┌─────┼─────┐
      ▼     ▼     ▼
    Luồng  Luồng  Luồng
      1      2      3
      │      │      │
      ▼      ▼      ▼
   Công việc được lấy ra và xử lý
            │
            ▼
   Hoàn tất / lỗi / thử lại / hủy
~~~

Hàng đợi lưu các công việc đang chờ. Bộ điều phối quyết định công việc nào được giao cho luồng nào. Khi một luồng hoàn thành công việc, nó có thể quay lại chờ và nhận công việc tiếp theo.

Mô hình này thường được gọi là **thread pool** khi một tập luồng được tạo trước hoặc được quản lý theo giới hạn, rồi tái sử dụng để thực hiện nhiều công việc. Hàng đợi có thể nằm trong pool hoặc được quản lý bởi một thành phần riêng.

## 2. Nhóm luồng và nhóm tác vụ

### 2.1. Thread group: nhóm luồng

**Nhóm luồng** (*thread group*) là một tập hợp các luồng được quản lý như một nhóm theo một số thuộc tính chung, chẳng hạn:

- Cùng phục vụ một loại công việc hoặc một thành phần hệ thống.
- Có giới hạn số luồng hoặc chính sách ưu tiên chung.
- Cùng thuộc một phạm vi quản lý, giám sát hoặc dừng.
- Được phân chia theo vai trò như nhận kết nối, xử lý tính toán hoặc ghi dữ liệu.

Tên gọi *thread group* không phải lúc nào cũng là một đối tượng chuẩn có cùng ngữ nghĩa ở mọi nền tảng. Trong một số hệ thống, nó chỉ là khái niệm kiến trúc; trong hệ thống khác, API cung cấp đối tượng nhóm luồng với khả năng quản lý vòng đời hoặc quyền hạn.

Ví dụ, một dịch vụ có thể tổ chức:

| Nhóm luồng | Vai trò | Loại công việc |
|---|---|---|
| Nhóm tiếp nhận | Nhận sự kiện hoặc yêu cầu mới | Đọc socket, tiếp nhận thông điệp |
| Nhóm xử lý | Thực hiện logic và tính toán | Phân tích yêu cầu, biến đổi dữ liệu |
| Nhóm I/O nền | Thực hiện thao tác chờ hoặc ghi dữ liệu | Đọc/ghi tệp, giao tiếp dịch vụ |
| Nhóm bảo trì | Thực hiện công việc định kỳ | Dọn dữ liệu hết hạn, kiểm tra sức khỏe |

Việc chia nhóm giúp tách chính sách và tránh một loại công việc chiếm toàn bộ khả năng xử lý của loại khác. Nhưng chia quá nhiều nhóm có thể làm tăng độ phức tạp, tạo thêm hàng đợi và gây khó khăn khi cân bằng tải.

### 2.2. Task group: nhóm tác vụ logic

**Nhóm tác vụ** (*task group*) tập hợp các công việc có liên hệ với nhau theo một mục tiêu hoặc một phạm vi quản lý. Ví dụ, khi xử lý một yêu cầu lớn, chương trình có thể tạo ba tác vụ con để đọc dữ liệu, tính toán và tổng hợp kết quả.

Task group thường giúp:

- Theo dõi tất cả công việc con của một thao tác cha.
- Chờ đến khi các công việc con hoàn tất.
- Thu thập kết quả và lỗi từ các công việc con.
- Hủy hoặc yêu cầu dừng các công việc còn lại khi mục tiêu không còn cần thiết.
- Giới hạn phạm vi tài nguyên và thời gian sống của tác vụ.

**Task group không đồng nghĩa thread group.** Một nhóm tác vụ có thể được thực hiện lần lượt bởi một luồng, phân phối cho nhiều luồng hoặc chạy trên nhiều bộ thực thi khác nhau. Ngược lại, một thread pool có thể phục vụ các công việc từ nhiều nhóm tác vụ không liên quan.

### 2.3. Phân biệt các nhóm khái niệm

| Khái niệm | Tập hợp cái gì? | Câu hỏi chính |
|---|---|---|
| **Thread group** | Các luồng thực thi | Những luồng nào được quản lý chung? |
| **Thread pool** | Tập luồng có thể tái sử dụng cùng cơ chế phân phối việc | Luồng nào sẵn sàng nhận công việc tiếp theo? |
| **Task group** | Các tác vụ logic có quan hệ | Những công việc con nào thuộc cùng một mục tiêu? |
| **Work queue** | Các công việc đang chờ | Công việc nào chưa được xử lý? |
| **Scheduler** | Quy tắc và thành phần phân phối/lập lịch | Khi nào và ai được thực hiện công việc? |

Các khái niệm này có thể cùng tồn tại nhưng giải quyết những vấn đề khác nhau. Một hệ thống có thể dùng một task group để theo dõi công việc của yêu cầu, đưa các tác vụ vào work queue, rồi giao chúng cho thread pool theo chính sách scheduler.

## 3. Hàng đợi công việc (work queue)

### 3.1. Vai trò của hàng đợi

**Work queue** là cấu trúc lưu các công việc đang chờ được xử lý. Nó tạo một ranh giới giữa nơi phát sinh công việc và nơi thực thi công việc.

Ví dụ, một máy chủ có thể nhận nhiều yêu cầu trong thời gian ngắn. Thay vì bắt buộc phải bắt đầu xử lý ngay lập tức từng yêu cầu, thành phần tiếp nhận có thể tạo work item và đưa vào hàng đợi. Các worker lấy công việc khi có khả năng xử lý.

~~~text
Yêu cầu A ─┐
Yêu cầu B ─┼──► [A] [B] [C] [D] ───► Worker lấy từng việc
Yêu cầu C ─┤       Work queue
Yêu cầu D ─┘
~~~

Hàng đợi giúp hấp thụ dao động tải ngắn hạn. Khi tốc độ nhận việc lớn hơn tốc độ xử lý, số công việc chờ sẽ tăng. Vì vậy hàng đợi cần có chính sách về dung lượng, ưu tiên, thời hạn và hành vi khi quá tải.

### 3.2. FIFO, ưu tiên và các chính sách lấy việc

Một số cách tổ chức hàng đợi thường gặp:

| Chính sách | Cách hoạt động | Khi phù hợp |
|---|---|---|
| **FIFO** | Công việc vào trước được lấy ra trước | Công việc có mức ưu tiên tương đương và cần thứ tự dễ dự đoán |
| **Priority queue** | Công việc có mức ưu tiên cao được chọn trước | Có công việc khẩn cấp hoặc cấp độ dịch vụ khác nhau |
| **Deadline-aware** | Ưu tiên dựa vào thời hạn hoàn thành | Công việc có deadline rõ ràng |
| **Round-robin giữa nhóm** | Luân phiên lấy việc từ các hàng đợi/nhóm | Tránh một nhóm liên tục chiếm quyền xử lý |
| **Work stealing** | Worker rảnh lấy việc từ hàng đợi cục bộ của worker khác | Tải được chia thành nhiều tác vụ nhỏ và có thể mất cân bằng |

Không có chính sách nào phù hợp cho mọi hệ thống. FIFO dễ hiểu nhưng một công việc lâu có thể làm các việc ngắn phía sau phải chờ. Priority queue có thể khiến việc ưu tiên thấp bị đói (*starvation*) nếu liên tục có việc ưu tiên cao. Deadline scheduling cần ước lượng thời gian và quy tắc xử lý khi không thể đạt hạn.

### 3.3. Hàng đợi có giới hạn và backpressure

Một hàng đợi không giới hạn có thể tiếp tục nhận công việc cho đến khi bộ nhớ cạn. Khi tốc độ đầu vào duy trì cao hơn năng lực xử lý, tăng dung lượng hàng đợi chỉ trì hoãn thời điểm quá tải.

**Bounded queue** giới hạn số công việc hoặc lượng dữ liệu đang chờ. Khi hàng đợi đầy, hệ thống cần một chính sách rõ ràng:

- **Từ chối công việc mới:** trả lỗi hoặc báo quá tải cho nguồn gửi.
- **Backpressure:** làm chậm hoặc tạm ngừng nguồn phát sinh công việc.
- **Chờ có thời hạn:** chỉ chờ trong một khoảng thời gian rồi từ chối nếu chưa có chỗ.
- **Loại bỏ theo chính sách:** bỏ công việc cũ, mới hoặc ít ưu tiên hơn nếu nghiệp vụ cho phép.
- **Ghi bền vững:** chuyển công việc sang kho lưu trữ hoặc hàng đợi ngoài tiến trình nếu yêu cầu độ bền.

~~~text
Nguồn phát sinh việc
        │
        ▼
   Bounded queue ───── còn chỗ? ─────► Có: nhận công việc
        │
        └──── đầy ───────────────────► Backpressure /
                                       từ chối / chờ /
                                       loại bỏ theo chính sách
~~~

**Backpressure** là tín hiệu hoặc cơ chế điều chỉnh tốc độ đầu vào theo khả năng tiêu thụ. Nó giúp tránh việc hệ thống nhận thêm công việc mà không có tài nguyên để xử lý trong thời gian hợp lý.

Hàng đợi cần đo ít nhất: số việc đang chờ, tuổi của công việc lâu nhất, tốc độ nhận, tốc độ hoàn tất và số lần từ chối. Độ dài hàng đợi thấp không tự động chứng minh hệ thống khỏe; worker có thể bị kẹt hoặc công việc bị mất ở một giai đoạn khác.

### 3.4. Công việc có thể bị hủy, hết hạn hoặc thử lại

Một work item nên có trạng thái và chính sách vòng đời. Công việc có thể:

- Chưa được nhận, đang chờ.
- Đã được worker lấy và đang thực hiện.
- Hoàn tất thành công.
- Thất bại và có thể thử lại.
- Bị hủy vì yêu cầu không còn cần thiết.
- Hết hạn vì vượt deadline.

Thử lại cần thận trọng. Nếu một công việc thực hiện thao tác không có tính lặp an toàn, chạy lại sau lỗi không rõ kết quả có thể gây tác động hai lần. Ví dụ, một yêu cầu thanh toán có thể đã được hệ thống ngoài xử lý nhưng phản hồi bị mất; thử lại mù quáng có thể tạo giao dịch trùng.

Các hệ thống thường dùng mã định danh công việc, idempotency key, giới hạn số lần thử lại, khoảng chờ tăng dần (*backoff*) và hàng đợi lỗi riêng (*dead-letter queue*) để kiểm soát tình huống.

## 4. Thread pool và tái sử dụng luồng

### 4.1. Vì sao tái sử dụng luồng?

Tạo một luồng mới có thể cần cấp phát stack, tạo cấu trúc quản lý, thiết lập trạng thái hệ điều hành và tham gia bộ lập lịch. Kết thúc luồng cũng cần thu hồi tài nguyên. Nếu công việc rất ngắn nhưng việc tạo/hủy luồng diễn ra liên tục, chi phí quản lý có thể chiếm tỷ lệ lớn so với thời gian xử lý thực tế.

**Thread pool** giữ một tập worker threads để xử lý nhiều công việc qua thời gian:

1. Tạo hoặc khởi tạo một số luồng worker.
2. Worker chờ công việc trong hàng đợi hoặc tại bộ điều phối.
3. Khi có công việc, một worker nhận việc và thực hiện.
4. Khi hoàn tất, worker ghi nhận kết quả rồi quay lại trạng thái chờ.
5. Khi tải thay đổi, pool có thể tăng/giảm số luồng trong giới hạn chính sách.
6. Khi hệ thống dừng, pool ngừng nhận việc mới và xử lý hoặc hủy các việc còn lại theo quy tắc.

~~~text
Khởi tạo pool
   │
   ▼
Worker 1 ── chờ ──► nhận A ── xử lý ──► chờ ──► nhận D
Worker 2 ── chờ ──► nhận B ── xử lý ──► chờ ──► nhận E
Worker 3 ── chờ ──► nhận C ── xử lý ──► chờ

Các worker được giữ lại để xử lý nhiều công việc.
~~~

Tái sử dụng giúp giảm chi phí tạo/hủy luồng và giới hạn số luồng hoạt động. Nó cũng giúp đặt một điểm kiểm soát chung cho việc đo lường, ưu tiên và dừng công việc.

### 4.2. Vòng đời của một worker

Một worker trong pool có thể có các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| **Starting** | Đang tạo luồng và chuẩn bị trạng thái worker. |
| **Idle / Waiting** | Đang chờ công việc hoặc tín hiệu điều phối. |
| **Busy / Running** | Đang thực hiện một công việc. |
| **Blocked** | Đang chờ I/O, khóa, điều kiện hoặc tài nguyên khác. |
| **Stopping** | Đang hoàn tất dọn dẹp và chuẩn bị kết thúc. |
| **Terminated** | Luồng đã kết thúc và tài nguyên được thu hồi theo cơ chế nền tảng. |

~~~text
Starting ──► Idle ──► Busy ──► Idle
               ▲        │
               │        ├──► Blocked ──► Busy
               │        │
               │        └──► Stopping ──► Terminated
               │
               └── nhận tín hiệu có việc

Idle ──► Stopping ──► Terminated
       khi pool đóng hoặc thu nhỏ
~~~

Trạng thái Blocked không phải lúc nào cũng được pool quản lý trực tiếp như một trạng thái riêng; đây là trạng thái khái niệm để mô tả worker đang không tiến triển vì phải chờ.

### 4.3. Tái sử dụng không có nghĩa tái sử dụng trạng thái công việc

Khi worker hoàn thành một công việc, nó có thể tiếp tục tồn tại, nhưng **trạng thái riêng của công việc trước phải được kết thúc hoặc tách biệt đúng cách**. Nếu dữ liệu cục bộ, bộ đệm, danh tính người dùng hoặc thông tin bảo mật bị giữ lại ngoài ý muốn, công việc tiếp theo có thể đọc nhầm dữ liệu cũ.

Ví dụ, một worker xử lý yêu cầu của người dùng A rồi được giao yêu cầu của người dùng B. Nếu ngữ cảnh xác thực hoặc biến tạm của A không được xóa/reset, dữ liệu có thể rò rỉ sang B.

Các nguyên tắc:

- Khởi tạo trạng thái cần thiết cho từng work item.
- Giải phóng tài nguyên thuộc công việc khi hoàn tất hoặc thất bại.
- Xóa hoặc đặt lại dữ liệu nhạy cảm nếu cần.
- Không giữ tham chiếu đến đối tượng đã hết thời gian sống.
- Xử lý ngoại lệ để worker không bị bỏ lại trong trạng thái không nhất quán.
- Chỉ tái sử dụng buffer hoặc cấu trúc có quy tắc sở hữu và reset rõ ràng.

## 5. Chọn kích thước pool và loại công việc

### 5.1. Công việc CPU-bound

**CPU-bound work** chủ yếu tiêu tốn thời gian tính toán trên CPU. Nếu có nhiều luồng CPU-bound hơn số lõi xử lý hữu dụng, các luồng phải cạnh tranh thời gian CPU, chuyển ngữ cảnh và gây thêm chi phí lập lịch.

Một điểm bắt đầu thường dùng là đặt số worker gần với số lõi CPU hữu dụng, rồi đo và điều chỉnh theo tải thực tế. Đây chỉ là heuristic; hiệu quả còn phụ thuộc bộ nhớ, cache, số lõi được cấp quota, các tiến trình khác và mức độ song song của thuật toán.

### 5.2. Công việc I/O-bound

**I/O-bound work** dành nhiều thời gian chờ mạng, đĩa hoặc dịch vụ khác. Trong lúc một worker chờ, nó không sử dụng CPU liên tục; một pool có thể cần nhiều worker hơn số lõi để giữ CPU bận khi các công việc khác sẵn sàng.

Tuy nhiên, tăng số worker không phải giải pháp vô hạn. Quá nhiều luồng có thể làm tăng bộ nhớ stack, số kết nối, áp lực lên dịch vụ ngoài và chi phí lập lịch. Với hệ thống có hỗ trợ, mô hình I/O bất đồng bộ hoặc event loop có thể phù hợp hơn cho số lượng lớn thao tác chờ.

### 5.3. Không trộn mọi loại công việc vào một pool

Một công việc chờ mạng lâu có thể chiếm worker trong pool chung và khiến công việc tính toán ngắn phải chờ. Ngược lại, một đợt tính toán nặng có thể làm chậm các thao tác cần phản hồi nhanh.

Một số kiến trúc tách pool theo loại công việc:

| Pool | Đặc tính | Chính sách có thể dùng |
|---|---|---|
| CPU pool | Công việc tính toán, thời gian tương đối ổn định | Số worker giới hạn theo CPU/quota |
| I/O pool | Công việc có thời gian chờ dài | Giới hạn kết nối và số thao tác đồng thời |
| Priority pool | Công việc có mức ưu tiên khác nhau | Hàng đợi riêng và chính sách chống starvation |
| Background pool | Công việc không cần phản hồi ngay | Ưu tiên thấp, giới hạn tài nguyên và tốc độ |

Tách pool tạo ranh giới tài nguyên và chính sách rõ hơn, nhưng cũng có thể làm tăng số luồng tổng và tạo mất cân bằng nếu một pool rảnh trong khi pool khác quá tải. Cần dựa trên số liệu vận hành.

### 5.4. Pool cố định và pool co giãn

| Kiểu pool | Đặc điểm | Đánh đổi |
|---|---|---|
| **Fixed-size pool** | Giữ số worker cố định | Dễ dự đoán tài nguyên; có thể không tận dụng đủ tải thấp/cao. |
| **Elastic pool** | Tăng hoặc giảm worker theo nhu cầu trong giới hạn | Linh hoạt hơn; cần chính sách co giãn để tránh dao động và tạo/hủy liên tục. |
| **Cached / on-demand pool** | Tạo worker khi cần, tái sử dụng khi rảnh, có thể loại bỏ worker nhàn rỗi | Phù hợp tải biến động; nếu giới hạn kém có thể tăng số luồng quá mức. |

Một pool tốt cần giới hạn tối đa và tối thiểu phù hợp, thời gian chờ nhàn rỗi, chính sách mở rộng, thu nhỏ và cách xử lý khi không thể tạo thêm worker.

## 6. Scheduler và phân phối công việc

### 6.1. Scheduler quyết định ai làm việc gì

**Scheduler** là thành phần hoặc tập quy tắc quyết định thứ tự và thời điểm công việc được thực hiện. Trong kiến trúc thread pool, scheduler có thể:

- Lấy công việc tiếp theo từ queue.
- Chọn worker đang rảnh.
- Ưu tiên công việc theo loại, deadline hoặc mức quan trọng.
- Chuyển công việc sang pool khác.
- Giới hạn số việc đồng thời.
- Cân bằng tải giữa các worker.

Không nên đồng nhất scheduler của **work queue** với scheduler của **CPU**. Scheduler của ứng dụng/runtime quyết định công việc nào được giao cho worker; scheduler của hệ điều hành quyết định luồng nào được cấp thời gian CPU. Hai tầng phối hợp nhưng không phải một.

### 6.2. Hàng đợi chung và hàng đợi cục bộ

Một thiết kế đơn giản có một queue chung cho tất cả worker. Mỗi worker lấy việc từ queue đó. Thiết kế này dễ hình dung nhưng có thể tạo điểm tranh chấp khi nhiều worker đồng thời lấy và đưa công việc.

Một thiết kế khác dùng queue cục bộ cho mỗi worker hoặc mỗi nhóm worker. Worker ưu tiên lấy việc từ queue của mình; khi rảnh, nó có thể lấy việc từ worker khác. Cơ chế đó được gọi là **work stealing**.

~~~text
Queue 1 ──► Worker 1
   │
   └──────► Worker 2 có thể steal khi rảnh

Queue 2 ──► Worker 2
   │
   └──────► Worker 3 có thể steal khi rảnh

Queue 3 ──► Worker 3
~~~

Work stealing có thể giúp cân bằng tải khi công việc được chia thành nhiều phần nhỏ, nhưng cần xử lý đồng bộ và chi phí chuyển việc. Nó không phải lựa chọn bắt buộc cho mọi thread pool.

### 6.3. Fairness, starvation và ưu tiên

Một scheduler có thể ưu tiên thông lượng tổng thể, độ trễ thấp, công bằng giữa nhóm hoặc deadline. Các mục tiêu này đôi khi xung đột.

- **Fairness:** cơ hội xử lý được phân phối hợp lý giữa các công việc/nhóm.
- **Starvation:** một công việc chờ quá lâu vì liên tục bị công việc khác vượt lên.
- **Priority inversion:** công việc ưu tiên cao phải chờ tài nguyên đang bị công việc ưu tiên thấp giữ.
- **Head-of-line blocking:** công việc đứng đầu hàng đợi chặn các công việc ngắn phía sau.

Biện pháp có thể gồm nhiều mức ưu tiên, aging (tăng ưu tiên theo thời gian chờ), chia queue theo nhóm, timeout, giới hạn thời gian giữ khóa và tránh giữ tài nguyên trong lúc chờ I/O.

## 7. Đồng bộ và chia sẻ trạng thái giữa worker

### 7.1. Vì sao cần đồng bộ?

Các worker trong cùng tiến trình có thể truy cập cùng bộ nhớ. Nếu nhiều luồng đồng thời đọc/ghi một cấu trúc mà không có quy tắc đồng bộ, kết quả có thể phụ thuộc thứ tự thực thi và trở nên không xác định theo ý định của chương trình.

Ví dụ, hai worker cùng tăng một bộ đếm:

~~~text
counter = counter + 1
~~~

Phép đọc, cộng và ghi có thể gồm nhiều thao tác. Nếu hai worker cùng đọc giá trị 10 trước khi một worker ghi kết quả, cả hai có thể cùng ghi 11 thay vì kết quả kỳ vọng 12.

### 7.2. Công cụ đồng bộ thường gặp

| Cơ chế | Vai trò | Lưu ý |
|---|---|---|
| **Mutex / lock** | Bảo vệ vùng dữ liệu chỉ cho một luồng truy cập tại một thời điểm | Giữ khóa quá lâu có thể giảm song song hoặc gây deadlock. |
| **Semaphore** | Giới hạn số lượt truy cập tài nguyên hoặc báo hiệu số lượng sự kiện | Cần cân bằng thao tác tăng/giảm và xử lý hủy. |
| **Condition variable** | Cho luồng chờ đến khi điều kiện chia sẻ thay đổi | Điều kiện phải được kiểm tra lại trong vòng lặp sau khi thức dậy. |
| **Atomic operation** | Thực hiện thao tác nguyên tử trên giá trị chia sẻ | Không tự bảo vệ mọi cấu trúc dữ liệu phức tạp. |
| **Message passing** | Trao đổi thông tin qua thông điệp thay vì chia sẻ trực tiếp trạng thái | Cần quản lý queue, bản sao dữ liệu và vòng đời thông điệp. |

Đối với work queue, thao tác lấy việc và cập nhật trạng thái thường phải được đồng bộ để không có hai worker nhận cùng một work item ngoài ý muốn. Queue thread-safe có thể cung cấp các thao tác này; nếu tự triển khai, cần đặc biệt chú ý race condition và memory visibility.

### 7.3. Tránh giữ khóa khi thực hiện công việc dài

Một lỗi thiết kế thường gặp là lấy khóa bảo vệ queue hoặc trạng thái chung rồi giữ khóa trong suốt thời gian xử lý công việc. Khi đó worker khác không thể lấy việc hoặc cập nhật trạng thái dù công việc không liên quan.

Mô hình tốt hơn thường là:

1. Khóa ngắn để lấy work item và cập nhật queue.
2. Nhả khóa.
3. Thực hiện công việc bên ngoài vùng khóa.
4. Khóa ngắn để ghi nhận kết quả hoặc cập nhật trạng thái cần bảo vệ.

Đây là nguyên tắc thiết kế, không phải công thức áp dụng máy móc. Nếu một công việc cần bảo vệ một tài nguyên chung trong thời gian xử lý, phải chọn cơ chế đồng bộ phù hợp với tính nhất quán mong muốn.

## 8. Kết quả, lỗi và vòng đời công việc

### 8.1. Một work item nên có trạng thái rõ

Một hệ thống có thể mô hình hóa trạng thái:

~~~text
Created
   │
   ▼
Queued ───────► Rejected / Expired / Cancelled
   │
   ▼
Running
   │
   ├──────────► Succeeded
   │
   ├──────────► Failed ───► Retry queued (nếu được phép)
   │
   └──────────► Cancel requested ───► Cancelled / Completed
~~~

Việc hủy công việc đang chạy thường là **yêu cầu hợp tác** (*cooperative cancellation*): worker cần kiểm tra tín hiệu dừng ở các điểm an toàn và tự giải phóng tài nguyên. Buộc dừng một luồng ngay lập tức có thể để lại khóa đang giữ, dữ liệu dở dang hoặc tài nguyên chưa được đóng.

### 8.2. Trả kết quả cho nơi gửi công việc

Khi một worker hoàn thành, hệ thống cần chuyển kết quả hoặc lỗi đến thành phần quan tâm. Cơ chế có thể là:

- Future hoặc promise đại diện cho kết quả sẽ có trong tương lai.
- Callback hoặc sự kiện hoàn tất.
- Ghi kết quả vào kho dữ liệu hoặc bảng trạng thái.
- Gửi thông điệp đến một queue khác.
- Cập nhật trạng thái task group để bên gọi chờ toàn bộ công việc con.

Kết quả cần được gắn với đúng work item, không dựa vào thứ tự hoàn tất. Nếu công việc A được đưa vào trước B nhưng B hoàn thành trước, hệ thống vẫn phải trả kết quả đúng cho A và B.

### 8.3. Thử lại và tính lặp an toàn

Thử lại hữu ích với lỗi tạm thời như mất kết nối hoặc dịch vụ quá tải. Tuy nhiên, phải phân biệt:

- **Lỗi chắc chắn xảy ra trước tác động:** có thể thử lại an toàn hơn.
- **Không rõ tác động đã xảy ra hay chưa:** cần mã định danh/idempotency hoặc cơ chế đối soát.
- **Lỗi vĩnh viễn:** thử lại không giúp ích, cần đánh dấu thất bại.

Một chính sách thử lại nên có số lần tối đa, timeout, backoff, jitter nếu có nhiều worker cùng thử lại và điểm chuyển sang dead-letter queue. Thử lại vô hạn có thể làm hàng đợi ngày càng quá tải.

## 9. Dừng pool và đóng ứng dụng

Thread pool là tài nguyên có vòng đời. Khi ứng dụng cần dừng, cần quyết định điều gì xảy ra với công việc đang chờ và đang chạy.

### 9.1. Graceful shutdown

**Dừng có trật tự** thường gồm:

1. Ngừng nhận công việc mới.
2. Thông báo cho các thành phần phát sinh công việc rằng pool đang đóng.
3. Cho các worker hoàn tất công việc đang chạy trong thời hạn cho phép.
4. Xử lý hàng đợi còn lại theo chính sách: hoàn tất, lưu bền vững, hủy hoặc chuyển giao.
5. Đánh thức worker đang chờ để chúng biết cần dừng.
6. Chờ worker kết thúc và giải phóng tài nguyên.

~~~text
Pool hoạt động
    │
    ▼
Đóng tiếp nhận công việc mới
    │
    ▼
Worker hoàn tất việc đang chạy
    │
    ▼
Queue được xử lý theo chính sách
    │
    ▼
Đánh thức worker đang chờ
    │
    ▼
Worker dọn dẹp và kết thúc
    │
    ▼
Pool đã đóng
~~~

### 9.2. Dừng khẩn cấp

Trong tình huống khẩn cấp, hệ thống có thể cần dừng nhanh hơn. Công việc đang chờ có thể bị hủy; công việc đang chạy có thể nhận tín hiệu hủy hoặc bị tiến trình kết thúc. Cách dừng cưỡng bức có nguy cơ bỏ dở thao tác và không hoàn tất dọn dẹp.

Nếu công việc có tác động bên ngoài, hệ thống cần thiết kế khả năng phục hồi, ghi trạng thái bền vững hoặc đối soát sau khi khởi động lại. Một worker kết thúc bất ngờ không nên khiến công việc biến mất mà không có dấu vết nếu nghiệp vụ yêu cầu đảm bảo hoàn tất.

### 9.3. Worker bị lỗi thì pool xử lý ra sao?

Một lỗi không được xử lý có thể làm worker kết thúc hoặc làm hỏng trạng thái công việc. Pool có thể cần:

- Ghi nhận lỗi gắn với work item.
- Giải phóng khóa và tài nguyên.
- Đánh dấu công việc thất bại hoặc đưa vào retry.
- Tạo worker thay thế nếu pool giảm dưới ngưỡng.
- Cập nhật số liệu và cảnh báo nếu lỗi lặp lại.

Không phải lỗi nào cũng nên thử lại. Lỗi dữ liệu sai hoặc vi phạm điều kiện bất biến có thể là lỗi vĩnh viễn; thử lại chỉ lặp lại thất bại và làm tăng tải.

## 10. Ví dụ tổng hợp: xử lý yêu cầu trong một dịch vụ

Giả sử một dịch vụ nhận yêu cầu tạo báo cáo. Mỗi yêu cầu cần xác thực, đọc dữ liệu, tính toán và lưu kết quả. Có thể tổ chức như sau:

~~~text
Client gửi yêu cầu
       │
       ▼
Luồng tiếp nhận kiểm tra sơ bộ
       │
       ▼
Tạo work item + request ID
       │
       ▼
Đưa vào bounded work queue
       │
       ▼
Worker pool lấy việc
       │
       ├─ xác thực / kiểm tra quyền
       ├─ đọc dữ liệu nguồn
       ├─ tính toán
       ├─ lưu báo cáo
       └─ ghi trạng thái hoàn tất
       │
       ▼
Trả kết quả hoặc thông báo trạng thái
~~~

Một số quyết định thiết kế:

| Vấn đề | Quyết định minh họa |
|---|---|
| Số lượng yêu cầu tăng đột biến | Bounded queue và backpressure để giới hạn bộ nhớ chờ. |
| Báo cáo lớn chiếm CPU lâu | Pool xử lý tính toán riêng hoặc giới hạn số tác vụ nặng đồng thời. |
| Đọc dữ liệu mạng thường xuyên chờ | Giới hạn I/O đồng thời, cân nhắc cơ chế bất đồng bộ. |
| Yêu cầu hết hạn | Deadline được kiểm tra trước khi bắt đầu và tại các điểm xử lý phù hợp. |
| Worker gặp lỗi tạm thời | Retry có giới hạn và backoff; dùng request ID để tránh tác động trùng. |
| Dịch vụ dừng | Ngừng nhận việc mới, xử lý hoặc lưu trạng thái các việc đang chờ theo chính sách. |

Điểm cốt lõi là worker không sở hữu vòng đời của yêu cầu. Nó chỉ nhận một work item, thực hiện phần việc được giao, trả kết quả rồi quay về pool. Yêu cầu có thể được theo dõi bởi task group hoặc một bộ quản lý trạng thái độc lập.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xem xét |
|---|---|---|
| Pool không giới hạn số worker | Tốn stack, bộ nhớ và gây tranh chấp CPU | Đặt giới hạn theo tài nguyên và loại công việc |
| Queue không giới hạn | Bộ nhớ tăng, độ trễ chờ kéo dài | Bounded queue, backpressure và chính sách từ chối |
| Worker chờ I/O lâu trong pool CPU | Công việc tính toán bị thiếu worker | Tách pool hoặc dùng I/O bất đồng bộ |
| Một loại việc ưu tiên cao liên tục chiếm pool | Công việc khác bị starvation | Aging, phân chia quota hoặc queue theo nhóm |
| Giữ lock trong suốt công việc dài | Giảm song song, tăng nguy cơ deadlock | Giữ critical section ngắn và xác định quyền sở hữu dữ liệu |
| Không reset trạng thái worker | Rò rỉ dữ liệu hoặc trạng thái giữa các công việc | Dọn dẹp theo từng work item và kiểm thử tái sử dụng |
| Retry không giới hạn | Tăng tải khi hệ thống đang lỗi | Giới hạn số lần, backoff, dead-letter queue |
| Không có chính sách shutdown | Công việc bị mất hoặc ứng dụng không thoát | Thiết kế graceful shutdown và deadline dừng |
| Không đo queue wait time | Chỉ thấy CPU bận/rảnh mà không thấy việc bị kẹt | Đo tuổi queue, thời gian chờ và thời gian xử lý |

## 12. Quan sát và đánh giá một thread pool

Để biết pool có vận hành tốt, cần quan sát cả **worker**, **queue** và **công việc**:

| Chỉ số | Ý nghĩa |
|---|---|
| Worker count | Số worker đang hoạt động, rảnh hoặc bị chặn. |
| Queue depth | Số công việc đang chờ. |
| Queue wait time | Thời gian từ khi công việc được đưa vào queue đến khi bắt đầu xử lý. |
| Execution time | Thời gian worker thực hiện công việc. |
| Completion rate / throughput | Số công việc hoàn tất trong một đơn vị thời gian. |
| Rejection / timeout count | Số công việc bị từ chối hoặc hết hạn. |
| Retry / failure rate | Tỷ lệ thử lại và thất bại. |
| Worker utilization | Mức độ worker bận, chờ hoặc bị chặn. |
| Shutdown duration | Thời gian cần để pool dừng có trật tự. |

Không nên chỉ tăng số worker khi queue dài. Queue có thể dài do công việc chậm vì I/O, do lock contention, do dịch vụ ngoài quá tải hoặc do worker bị kẹt. Cần so sánh queue wait time với execution time và xem loại công việc đang chiếm worker.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Một work item có bắt buộc tương ứng với một thread riêng không?

**Trả lời:** Không. Work item là đơn vị công việc logic; một worker thread có thể xử lý nhiều work item theo thời gian, và một công việc cũng có thể được chia thành nhiều phần.

**Câu 2.** Thread pool giúp giảm loại chi phí nào?

**Trả lời:** Nó giảm việc tạo và hủy luồng liên tục bằng cách tái sử dụng worker, đồng thời cung cấp giới hạn và điểm điều phối số luồng.

**Câu 3.** Task group và thread group khác nhau thế nào?

**Trả lời:** Task group gom các công việc logic thuộc cùng mục tiêu; thread group gom các luồng được quản lý chung. Task group có thể được thực hiện bởi nhiều worker khác nhau.

**Câu 4.** Vì sao hàng đợi không giới hạn nguy hiểm?

**Trả lời:** Nếu tốc độ nhận việc lâu dài lớn hơn tốc độ xử lý, số việc chờ và bộ nhớ sử dụng có thể tăng không giới hạn. Bounded queue và backpressure giúp kiểm soát quá tải.

**Câu 5.** Worker hoàn tất một việc có nên kết thúc ngay không?

**Trả lời:** Trong thread pool, thông thường worker quay về trạng thái chờ để nhận công việc tiếp theo. Pool chỉ kết thúc hoặc giảm worker theo chính sách vòng đời.

**Câu 6.** Có thể dùng cùng một pool cho mọi loại công việc không?

**Trả lời:** Có thể trong hệ thống đơn giản, nhưng công việc CPU-bound, I/O-bound và công việc ưu tiên khác nhau có thể gây ảnh hưởng lẫn nhau. Tách pool hoặc chính sách giới hạn có thể cải thiện khả năng dự đoán.

**Câu 7.** Vì sao phải reset trạng thái giữa hai công việc được cùng worker xử lý?

**Trả lời:** Worker được tái sử dụng, nên dữ liệu cục bộ hoặc ngữ cảnh của công việc trước có thể còn tồn tại. Nếu không dọn đúng, dữ liệu có thể rò rỉ hoặc làm sai công việc tiếp theo.

**Câu 8.** Dừng pool có nên lập tức kết thúc mọi worker không?

**Trả lời:** Thông thường nên ngừng nhận việc mới, cho công việc đang chạy hoàn tất trong thời hạn phù hợp, xử lý queue còn lại và đánh thức worker đang chờ. Dừng cưỡng bức có thể bỏ dở thao tác.

## 14. Tóm lược tư duy

**Nhóm luồng** tổ chức các luồng thực thi; **nhóm tác vụ** tổ chức các công việc logic; **hàng đợi công việc** giữ những việc chưa được xử lý; **scheduler** phân phối việc; **thread pool** giữ và tái sử dụng worker để thực hiện nhiều công việc qua thời gian.

Thiết kế hiệu quả cần cân đối kích thước pool, loại công việc, giới hạn queue, chính sách ưu tiên, đồng bộ, thử lại và dừng hệ thống. Tái sử dụng luồng giảm chi phí quản lý nhưng yêu cầu dọn sạch trạng thái giữa các công việc. Hàng đợi hấp thụ dao động tải nhưng phải có giới hạn và backpressure. Các nguyên tắc này giúp runtime duy trì khả năng xử lý ổn định mà không phụ thuộc vào một ngôn ngữ lập trình riêng.
