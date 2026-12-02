# Đồng thời, song song và khác biệt giữa tác vụ chờ I/O với tác vụ dùng CPU

Một máy chủ có thể xử lý nhiều yêu cầu cùng lúc dù chỉ có một lõi CPU. Trong khi một yêu cầu chờ dữ liệu từ mạng hoặc đĩa, hệ điều hành có thể cho luồng khác chạy. Trên máy có nhiều lõi, nhiều luồng còn có thể thực thi lệnh thực sự cùng thời điểm. Hai hiện tượng này liên quan nhưng không giống nhau: **đồng thời** (*concurrency*) nói về cách tổ chức nhiều công việc có tiến độ chồng lấp; **song song** (*parallelism*) nói về việc thực thi nhiều công việc cùng lúc trên các đơn vị xử lý khác nhau.

Tương tự, một tác vụ có thể chủ yếu tiêu tốn thời gian CPU để tính toán, hoặc chủ yếu chờ I/O như đọc tệp, truy vấn cơ sở dữ liệu và nhận dữ liệu mạng. Việc phân loại đúng tác vụ **CPU-bound** và **I/O-bound** giúp chọn cách tổ chức luồng, tiến trình, async và số lượng worker phù hợp.

Bài này thuộc chương **Luồng và lập lịch** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ phân biệt concurrency với parallelism, nhận diện đặc điểm tác vụ chờ I/O và tác vụ dùng CPU, giải thích vai trò bộ lập lịch, rồi chọn mô hình thực thi dựa trên mục tiêu độ trễ và thông lượng.

## 1. Đồng thời (concurrency) là gì?

**Concurrency** là khả năng một hệ thống quản lý nhiều công việc đang tiến triển trong cùng một khoảng thời gian. Công việc có thể thay phiên nhau chạy trên CPU, chờ sự kiện, rồi tiếp tục khi có tài nguyên.

Trên một lõi CPU, tại một thời điểm lõi chỉ thực thi một luồng lệnh thông thường. Tuy nhiên, hệ điều hành có thể chuyển CPU giữa các luồng:

1. Luồng A chạy một đoạn mã.
2. A chờ đọc dữ liệu hoặc hết lượt CPU.
3. Bộ lập lịch chuyển CPU sang luồng B.
4. B thực thi trong khi A đang chờ.
5. Khi dữ liệu của A sẵn sàng, A trở lại trạng thái runnable và có thể được chạy tiếp.

~~~mermaid
flowchart TD
    A["Công việc A"] --> A1["Chạy một đoạn"]
    A1 --> AW["Chờ I/O"]
    AW --> A2["Tiếp tục sau khi I/O xong"]
    B["Công việc B"] --> B1["Chạy khi A đang chờ"]
    B1 --> B2["Hoàn tất"]
~~~

Concurrency giúp chương trình không phải dừng toàn bộ tiến độ chỉ vì một công việc đang chờ. Nó cũng giúp tổ chức phần mềm thành các tác vụ độc lập, ví dụ xử lý kết nối, nhận sự kiện giao diện, ghi log và truy vấn dữ liệu.

Concurrency không yêu cầu có nhiều lõi CPU. Nó có thể được xây dựng bằng luồng hệ điều hành, tiến trình, coroutine, event loop hoặc một mô hình lập lịch khác.

## 2. Song song (parallelism) là gì?

**Parallelism** là việc thực thi nhiều phần công việc tại cùng một thời điểm trên nhiều đơn vị xử lý. Ví dụ, hai luồng chạy trên hai lõi CPU khác nhau có thể thực hiện lệnh đồng thời theo nghĩa vật lý.

~~~mermaid
flowchart LR
    subgraph ONE["Một lõi CPU: thay phiên"]
        A1["A"] --> B1["B"] --> A2["A"] --> B2["B"]
    end
    subgraph TWO["Hai lõi CPU: thực thi song song"]
        C1["Lõi 0: A"] 
        C2["Lõi 1: B"]
    end
~~~

Song song thường cần nhiều lõi CPU hoặc nhiều đơn vị thực thi phần cứng. Một bộ xử lý có nhiều lõi có thể chạy nhiều luồng độc lập cùng lúc; một lõi cũng có thể hỗ trợ SMT/Hyper-Threading để duy trì nhiều luồng phần cứng, nhưng các luồng đó vẫn chia sẻ một số tài nguyên thực thi.

Parallelism thường được dùng để giảm thời gian hoàn thành một công việc có thể chia thành các phần độc lập, hoặc tăng tổng số công việc xử lý được trong một khoảng thời gian.

## 3. Phân biệt concurrency và parallelism

| Tiêu chí | Concurrency (đồng thời) | Parallelism (song song) |
|---|---|---|
| Ý nghĩa | Nhiều công việc có tiến độ chồng lấp và được điều phối | Nhiều công việc thực thi cùng thời điểm |
| Có cần nhiều lõi? | Không | Thường cần nhiều lõi hoặc đơn vị thực thi |
| Trên một lõi | Có thể thay phiên theo lát thời gian hoặc khi chờ | Không có hai luồng lệnh độc lập thực thi cùng lúc trên cùng lõi thông thường |
| Mục tiêu phổ biến | Giữ hệ thống phản hồi, tận dụng thời gian chờ, quản lý nhiều tác vụ | Tăng năng lực tính toán và giảm thời gian xử lý song song |
| Ví dụ | Server xử lý nhiều kết nối bằng event loop | Chia ma trận thành các khối chạy trên nhiều lõi |

Hai khái niệm có thể xuất hiện cùng nhau. Một máy chủ nhiều lõi có thể vừa chạy nhiều yêu cầu song song trên các lõi, vừa điều phối hàng nghìn kết nối đồng thời bằng event loop. Ngược lại, một chương trình có concurrency nhưng không có parallelism nếu mọi công việc thay phiên nhau trên một lõi.

**Cách ghi nhớ:** concurrency là cách sắp xếp và quản lý nhiều công việc; parallelism là cách thực thi nhiều công việc cùng lúc.

## 4. Tác vụ CPU-bound và I/O-bound

Hai nhãn CPU-bound và I/O-bound mô tả tài nguyên thường giới hạn tốc độ của tác vụ trong một workload cụ thể.

### CPU-bound: chủ yếu bị giới hạn bởi năng lực tính toán

Một tác vụ **CPU-bound** dành phần lớn thời gian chạy để thực hiện lệnh trên CPU. Ví dụ:

- Nén hoặc giải nén dữ liệu bằng thuật toán tiêu tốn tính toán.
- Mã hóa, băm hoặc kiểm tra chữ ký trên lượng dữ liệu lớn.
- Render hình ảnh, mô phỏng vật lý hoặc tính toán ma trận.
- Phân tích dữ liệu trong bộ nhớ bằng nhiều phép toán.

Nếu tác vụ CPU-bound không bị giới hạn bởi bộ nhớ hoặc tài nguyên khác, thêm CPU có thể tăng throughput hoặc giảm thời gian hoàn thành khi công việc chia được thành phần song song. Nhưng nếu thuật toán tuần tự, có tranh chấp khóa hoặc bị giới hạn bởi băng thông bộ nhớ, thêm luồng có thể không giúp nhiều.

### I/O-bound: chủ yếu bị giới hạn bởi thời gian chờ I/O

Một tác vụ **I/O-bound** dành phần đáng kể thời gian chờ thiết bị hoặc dịch vụ bên ngoài. Ví dụ:

- Đọc dữ liệu từ đĩa hoặc hệ thống tệp mạng.
- Gửi yêu cầu HTTP và chờ phản hồi.
- Truy vấn cơ sở dữ liệu qua mạng.
- Chờ người dùng nhập dữ liệu hoặc chờ socket có sự kiện.

Trong lúc một luồng bị chặn chờ I/O, nó thường không tiêu thụ CPU liên tục. Hệ điều hành có thể chạy luồng khác. Vì vậy, concurrency thường giúp hệ thống xử lý nhiều yêu cầu I/O cùng lúc và tận dụng CPU trong khoảng chờ.

### Tác vụ thực tế thường pha trộn

Một API có thể đọc yêu cầu từ mạng, truy vấn cơ sở dữ liệu, xử lý JSON, mã hóa phản hồi rồi gửi dữ liệu về. Các đoạn chờ mạng và database là I/O-bound; đoạn parse, nén hoặc mã hóa có thể CPU-bound.

Do đó, không nên gắn nhãn một ứng dụng là CPU-bound hay I/O-bound vĩnh viễn. Hãy phân tích từng giai đoạn, kích thước dữ liệu, tải đồng thời và môi trường triển khai.

## 5. Dòng thời gian của tác vụ CPU-bound và I/O-bound

Một tác vụ CPU-bound thường có các khoảng chạy liên tục dài hơn. Một tác vụ I/O-bound thường xen kẽ các khoảng chạy ngắn với các khoảng chờ.

~~~mermaid
gantt
    title Mẫu hoạt động minh họa theo thời gian
    dateFormat X
    axisFormat %s
    section CPU-bound
    Chạy CPU       :active, c1, 0, 8
    section I/O-bound
    Chuẩn bị CPU   :active, i1, 0, 1
    Chờ I/O        :crit, i2, 1, 5
    Xử lý kết quả  :active, i3, 5, 7
    Chờ phản hồi   :crit, i4, 7, 10
~~~

Sơ đồ là mô hình khái niệm, không phải số đo thực tế. Một tác vụ CPU-bound cũng có thể chờ bộ nhớ, khóa hoặc I/O; một tác vụ I/O-bound vẫn cần CPU để chuẩn bị yêu cầu và xử lý kết quả.

## 6. Trạng thái luồng và vai trò bộ lập lịch

Trong mô hình đơn giản, luồng có thể ở các trạng thái:

- **Running:** đang được CPU thực thi.
- **Runnable/Ready:** đã sẵn sàng chạy nhưng đang chờ được cấp CPU.
- **Blocked/Waiting:** đang chờ I/O, khóa, timer hoặc một sự kiện khác.
- **Terminated:** đã kết thúc.

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Running: Được scheduler chọn
    Running --> Ready: Bị preempt / hết lượt
    Running --> Blocked: Chờ I/O hoặc sự kiện
    Blocked --> Ready: Sự kiện hoàn tất
    Running --> Terminated: Kết thúc
    Terminated --> [*]
~~~

Bộ lập lịch (*scheduler*) chọn luồng runnable để chạy trên CPU. Khi một luồng bị chặn, nó không cần tiếp tục chiếm CPU; khi sự kiện hoàn tất, kernel đánh thức luồng và đưa nó trở lại hàng đợi sẵn sàng.

Trên Linux, trạng thái được hiển thị bởi ps có thể gồm R, S, D, T và Z. R gộp cả đang chạy lẫn runnable; S thường là interruptible sleep; D là uninterruptible sleep. Các trạng thái này là cách quan sát ở cấp kernel, không hoàn toàn trùng với sơ đồ khái niệm bốn trạng thái.

## 7. Vì sao concurrency giúp tác vụ I/O-bound?

Giả sử một máy chủ nhận 100 yêu cầu. Mỗi yêu cầu cần 10 ms CPU và chờ phản hồi từ dịch vụ khác trong 90 ms. Nếu xử lý tuần tự, thời gian mỗi yêu cầu có thể gần 100 ms, và máy chủ không tận dụng CPU trong phần lớn thời gian chờ.

Nếu cho phép nhiều yêu cầu tiến triển đồng thời, trong lúc yêu cầu A chờ phản hồi, hệ thống có thể xử lý CPU cho yêu cầu B, C hoặc D. Tổng thời gian hoàn tất cả nhóm yêu cầu có thể giảm đáng kể, dù mỗi yêu cầu vẫn cần thời gian chờ dịch vụ bên ngoài.

Mô hình đơn giản:

\[
T_{\text{mỗi yêu cầu}}=T_{\text{CPU}}+T_{\text{I/O wait}}.
\]

Với 100 yêu cầu tuần tự và không có chồng lấp, ước lượng thời gian lý tưởng là:

\[
100\times(10+90)\text{ ms}=10.000\text{ ms}.
\]

Nếu hệ thống chồng lấp được phần lớn thời gian I/O của các yêu cầu, thời gian tổng có thể tiến gần giới hạn do tổng CPU demand hoặc dịch vụ I/O bên ngoài quyết định, thay vì cộng toàn bộ thời gian chờ của từng yêu cầu. Đây là ước lượng minh họa; thực tế còn phụ thuộc giới hạn kết nối, hàng đợi, băng thông, tải phía server và chi phí điều phối.

**Concurrency không làm một truy vấn từ xa tự nhiên nhanh hơn.** Nó giúp hệ thống làm việc khác trong lúc truy vấn đang chờ và tăng số yêu cầu có thể tiến triển đồng thời.

## 8. Vì sao parallelism giúp tác vụ CPU-bound?

Giả sử một phép tính lớn có thể chia thành bốn phần độc lập. Trên một lõi, bốn phần phải lần lượt sử dụng CPU. Trên bốn lõi, chúng có thể chạy đồng thời và hoàn thành nhanh hơn.

Tuy nhiên, phần việc có thể song song thường không chiếm 100% chương trình. Có phần tuần tự như khởi tạo, chia dữ liệu, tổng hợp kết quả và đồng bộ.

### Định luật Amdahl

Định luật Amdahl ước lượng mức tăng tốc khi chỉ một phần chương trình có thể song song:

\[
S(N)=\frac{1}{(1-P)+\frac{P}{N}}
\]

Trong đó:

- \(P\) là tỷ lệ thời gian có thể song song hóa.
- \(N\) là số bộ xử lý/lõi được dùng.
- \(S(N)\) là mức tăng tốc lý tưởng so với chạy trên một bộ xử lý.

Ví dụ, nếu 90% công việc có thể chạy song song và 10% vẫn tuần tự, với 4 lõi:

\[
S(4)=\frac{1}{0,1+\frac{0,9}{4}}\approx3,08.
\]

Tăng từ 1 lên 4 lõi không tạo ra tốc độ gấp 4 lần vì phần tuần tự vẫn phải chạy lần lượt. Chi phí tạo luồng, đồng bộ, chuyển dữ liệu và tranh chấp bộ nhớ còn có thể làm mức tăng tốc thực tế thấp hơn.

## 9. Các mô hình tổ chức concurrency

### Nhiều tiến trình (multiprocessing)

Mỗi tiến trình có không gian địa chỉ riêng. Các tiến trình có thể chạy song song trên nhiều lõi và thường cách ly lỗi bộ nhớ tốt hơn giữa các đơn vị. Đổi lại, tạo tiến trình và trao đổi dữ liệu giữa tiến trình có thể tốn chi phí hơn, cần IPC như pipe, socket hoặc shared memory.

Multiprocessing thường phù hợp với công việc CPU-bound có thể chia thành phần độc lập, hoặc khi cần cách ly môi trường và lỗi.

### Nhiều luồng (multithreading)

Các luồng trong cùng tiến trình chia sẻ không gian địa chỉ và nhiều tài nguyên. Việc trao đổi dữ liệu có thể thuận tiện, nhưng cần đồng bộ khi nhiều luồng truy cập dữ liệu chung.

Multithreading phù hợp cho server xử lý nhiều kết nối, chương trình giao diện cần giữ luồng chính phản hồi, hoặc tác vụ có thể chạy song song. Cần tránh race condition, deadlock và false sharing.

### Event loop và asynchronous I/O

Event loop quản lý nhiều tác vụ không chặn. Khi một tác vụ chờ I/O, nó nhường quyền cho event loop để tác vụ khác tiến triển. Khi I/O hoàn tất, callback hoặc coroutine được tiếp tục.

Mô hình này có thể quản lý nhiều kết nối với ít luồng hơn, nhưng đòi hỏi thao tác I/O phải hỗ trợ non-blocking hoặc async. Một thao tác CPU dài chạy ngay trên event loop có thể chặn mọi tác vụ khác trong cùng loop.

~~~mermaid
flowchart TD
    LOOP["Event loop"] --> A["Coroutine A"]
    LOOP --> B["Coroutine B"]
    LOOP --> C["Coroutine C"]
    A -->|"await I/O"| WAIT["Đăng ký chờ sự kiện"]
    WAIT --> LOOP
    LOOP --> B
    B -->|"Hoàn tất một bước"| LOOP
    WAIT -->|"I/O sẵn sàng"| RESUME["Tiếp tục coroutine A"]
    RESUME --> LOOP
~~~

Async là mô hình concurrency, không tự động đồng nghĩa với parallelism. Nếu event loop chạy trên một luồng, các đoạn mã của coroutine thường thực thi lần lượt trên luồng đó; phần cứng có thể xử lý I/O độc lập trong lúc coroutine tạm dừng.

## 10. Chọn thread pool, process pool hay async

Không có một mô hình duy nhất tốt nhất cho mọi workload:

| Đặc điểm workload | Mô hình thường cân nhắc | Lý do |
|---|---|---|
| Nhiều yêu cầu I/O chờ mạng | Async/event loop hoặc thread pool | Cho phép chồng lấp thời gian chờ |
| I/O blocking từ thư viện đồng bộ | Thread pool | Một luồng chờ không chặn toàn bộ ứng dụng |
| Tính toán CPU nặng, độc lập | Process pool hoặc thread pool có khả năng chạy song song thực sự | Tận dụng nhiều lõi |
| Cần cách ly lỗi hoặc bộ nhớ | Nhiều tiến trình | Không gian địa chỉ riêng |
| Công việc nhẹ, nhiều sự kiện | Event loop hoặc mô hình actor | Giảm chi phí quản lý luồng nếu thao tác không chặn |
| Tác vụ hỗn hợp CPU và I/O | Kết hợp event loop với worker pool | Giữ event loop phản hồi trong khi worker xử lý việc nặng |

Trong Python, asyncio phù hợp cho I/O bất đồng bộ khi thư viện hỗ trợ async. Thread pool hữu ích để đưa lời gọi blocking ra khỏi event loop. Với CPython có GIL truyền thống, nhiều luồng Python thuần CPU-bound thường không chạy bytecode Python song song trên nhiều lõi; process pool thường được cân nhắc cho CPU-bound. Một số bản dựng Python mới có chế độ free-threaded, và thư viện native có thể giải phóng GIL, nên cần xem phiên bản/runtime thực tế.

Ví dụ dùng asyncio cho nhiều tác vụ chờ I/O:

~~~python
import asyncio

async def fetch_one(name):
    print("start", name)
    await asyncio.sleep(1)  # Minh họa thời gian chờ I/O
    print("done", name)

async def main():
    await asyncio.gather(
        fetch_one("A"),
        fetch_one("B"),
        fetch_one("C"),
    )

asyncio.run(main())
~~~

Ba coroutine có thể cùng tiến triển trong khoảng một giây vì chúng nhường event loop khi chờ. asyncio.sleep chỉ mô phỏng khoảng chờ; nó không thực hiện truy cập mạng thật và không chứng minh một phép tính CPU được chạy song song.

## 11. Blocking I/O và non-blocking I/O

Với **blocking I/O**, luồng gọi thao tác đọc có thể bị chặn cho tới khi dữ liệu sẵn sàng hoặc thao tác hoàn tất. Kernel đưa luồng sang trạng thái chờ và chạy công việc khác.

Với **non-blocking I/O**, thao tác trả về ngay nếu hiện chưa thể hoàn tất, thường báo rằng cần thử lại khi có sự kiện. Ứng dụng dùng poll, select, epoll hoặc cơ chế tương đương để chờ nhiều file descriptor.

Với **asynchronous I/O**, ứng dụng đăng ký thao tác và nhận thông báo hoàn tất sau đó theo API và hệ điều hành hỗ trợ. Chi tiết async I/O khác nhau giữa socket, tệp và nền tảng; không nên đồng nhất mọi API có từ async trong tên với cùng một cơ chế kernel.

| Cơ chế | Khi chưa có dữ liệu | Cách tiến triển |
|---|---|---|
| Blocking I/O | Luồng có thể bị chặn | Luồng tiếp tục khi thao tác hoàn tất hoặc bị đánh thức |
| Non-blocking I/O | Trả về ngay với trạng thái chưa sẵn sàng | Ứng dụng chờ sự kiện rồi thử thao tác lại |
| Async I/O | Đăng ký yêu cầu và nhận hoàn tất sau | Callback, future hoặc completion event tiếp tục xử lý |

Non-blocking không có nghĩa là không phải chờ; nó thay đổi cách chờ và cách ứng dụng điều phối các thao tác.

## 12. Thread pool và số lượng worker

**Thread pool** là tập luồng được tạo sẵn hoặc tái sử dụng để thực hiện công việc từ hàng đợi. Khi có yêu cầu, scheduler của pool giao việc cho worker rảnh. Pool tránh tạo và hủy luồng liên tục, đồng thời có thể giới hạn số công việc đồng thời.

Nếu số worker quá ít, hàng đợi có thể dài dù CPU còn rảnh. Nếu số worker quá nhiều, hệ thống có thể tốn bộ nhớ stack, tăng context switch, tranh chấp khóa và làm quá tải dịch vụ phụ trợ.

Với CPU-bound, số worker thường bắt đầu quanh số CPU logic có thể sử dụng, sau đó đo và điều chỉnh theo workload. Với I/O-bound, có thể cần nhiều tác vụ hơn số lõi vì nhiều tác vụ đang chờ I/O; tuy nhiên cần giới hạn theo connection pool, file descriptor, băng thông và năng lực dịch vụ đích.

Không nên dùng một công thức cố định như số worker bằng số lõi nhân một hằng số cho mọi hệ thống. Cần đo:

- Queueing time và thời gian chờ worker.
- CPU utilization và thời gian chờ CPU scheduler.
- I/O latency và số kết nối đang mở.
- Bộ nhớ cho mỗi worker.
- Throughput và latency p95/p99.

## 13. Chi phí và rủi ro khi tăng concurrency

Tăng số luồng hoặc số tác vụ đồng thời có thể cải thiện throughput tới một giới hạn. Sau giới hạn đó, lợi ích giảm hoặc đảo chiều.

- **Context switch:** nhiều luồng runnable tranh CPU làm tăng chi phí lưu/khôi phục trạng thái.
- **Lock contention:** nhiều luồng chờ cùng một khóa khiến phần lớn thời gian bị tiêu tốn cho đồng bộ.
- **Race condition:** kết quả phụ thuộc thứ tự thực thi khi dữ liệu chia sẻ không được bảo vệ đúng.
- **Deadlock:** các luồng chờ tài nguyên theo vòng phụ thuộc và không thể tiến triển.
- **Oversubscription:** số luồng runnable vượt quá năng lực CPU đáng kể, gây cạnh tranh và giảm hiệu quả.
- **Bottleneck phía sau:** tăng số yêu cầu đồng thời có thể làm database, storage hoặc dịch vụ từ xa quá tải.
- **Backpressure:** hệ thống cần giới hạn tốc độ nhận công việc khi hàng đợi hoặc tài nguyên phía sau đã gần đầy.

~~~mermaid
flowchart TD
    MORE["Tăng số tác vụ đồng thời"] --> GAIN["Ban đầu: tận dụng thời gian chờ, tăng throughput"]
    GAIN --> LIMIT["Tài nguyên đạt ngưỡng"]
    LIMIT --> CONTEND["Tranh chấp CPU, khóa, bộ nhớ, I/O"]
    CONTEND --> QUEUE["Hàng đợi và latency tăng"]
    QUEUE --> DEG["Throughput có thể chững hoặc giảm"]
~~~

Concurrency tốt cần đi cùng giới hạn hàng đợi, timeout, retry có kiểm soát, cancellation và backpressure. Nếu không, một sự cố ở dịch vụ phụ trợ có thể làm hàng nghìn yêu cầu chờ tích tụ và tiêu thụ bộ nhớ.

## 14. Đo để biết tác vụ đang CPU-bound hay I/O-bound

Không nên chỉ nhìn một chỉ số. Hãy kết hợp elapsed time, CPU time, mức sử dụng CPU, trạng thái luồng và thời gian I/O.

Trên Linux, có thể bắt đầu bằng:

~~~bash
time ./program
~~~

Lệnh time thường cho biết real (elapsed), user và sys (CPU time ở user mode và kernel mode). Nếu real lớn hơn nhiều so với user + sys, chương trình có thể dành nhiều thời gian chờ hoặc không được cấp CPU. Cần thêm dữ liệu để phân biệt chờ I/O, khóa, timer và scheduler.

Quan sát tiến trình:

~~~bash
top -H -p PID
pidstat -u -w -p PID 1
~~~

top -H hiển thị luồng riêng lẻ. pidstat có thể báo mức sử dụng CPU và số lần chuyển ngữ cảnh. Thay PID bằng mã tiến trình của workload do bạn khởi chạy.

Quan sát I/O và system call:

~~~bash
iostat -xz 1
strace -T -tt -p PID
~~~

iostat giúp quan sát thiết bị lưu trữ; strace hiển thị system call và thời gian thực thi từng lời gọi theo cách công cụ đo. Tracing có thể tạo overhead, nên dùng có chọn lọc và đối chiếu với phép đo không tracing.

Một số dấu hiệu gợi ý:

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| CPU sử dụng cao, user time lớn | Có thể CPU-bound |
| CPU thấp, nhiều thời gian chờ socket | Có thể I/O-bound hoặc phụ thuộc dịch vụ mạng |
| Run queue dài, luồng runnable chờ | CPU contention hoặc giới hạn CPU |
| I/O latency và hàng đợi thiết bị cao | Có thể nghẽn lưu trữ |
| Nhiều luồng chờ mutex | Lock contention |
| Event loop bận ở một hàm tính toán dài | Công việc CPU đang chặn event loop |

Đây là dấu hiệu để hình thành giả thuyết, không phải kết luận tự động. Ví dụ CPU thấp cũng có thể do quota, deadlock, sleep có chủ đích hoặc tiến trình không nhận được công việc.

## 15. Ví dụ so sánh xử lý tuần tự và đồng thời cho I/O

Giả sử cần gọi ba dịch vụ độc lập, mỗi dịch vụ phản hồi sau khoảng một giây. Nếu chờ lần lượt, thời gian tổng gần ba giây:

~~~python
import time

def request(name):
    time.sleep(1)  # Mô phỏng I/O blocking
    return name

start = time.perf_counter()
results = [request("A"), request("B"), request("C")]
print(results, time.perf_counter() - start)
~~~

Với thread pool, các lời gọi blocking có thể chờ đồng thời:

~~~python
import time
from concurrent.futures import ThreadPoolExecutor

def request(name):
    time.sleep(1)  # Mô phỏng I/O blocking
    return name

start = time.perf_counter()
with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(request, ["A", "B", "C"]))
print(results, time.perf_counter() - start)
~~~

Trong mô phỏng này, elapsed time của phiên bản thread pool có thể gần một giây thay vì ba giây, chưa tính overhead. Các hàm sleep mô phỏng thời gian chờ; chúng không đo tốc độ mạng hay chứng minh CPU chạy ba hàm song song. Lợi ích đến từ việc chồng lấp khoảng chờ.

## 16. Ví dụ CPU-bound và giới hạn của tăng số luồng

Với tác vụ CPU-bound, tạo thêm luồng chỉ hữu ích nếu runtime và phần cứng thực sự cho phép mã tính toán chạy song song. Trên một lõi, nhiều luồng CPU-bound thường thay phiên và còn phải trả chi phí context switch. Trên nhiều lõi, chúng có thể chạy song song nếu không bị giới hạn bởi runtime, khóa, bộ nhớ hoặc tài nguyên khác.

Trong Python CPython truyền thống có GIL, các luồng thực thi bytecode Python thuần thường không chạy song song trên nhiều lõi tại cùng thời điểm. Process pool có thể dùng nhiều tiến trình để tận dụng nhiều lõi:

~~~python
from concurrent.futures import ProcessPoolExecutor

def square_sum(start):
    total = 0
    for value in range(start, start + 1_000_000):
        total += value * value
    return total

if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(square_sum, [0, 1_000_000, 2_000_000, 3_000_000]))
    print(sum(results))
~~~

Ví dụ chia phép tính thành bốn phần độc lập. Trên hệ thống có nhiều CPU logic, process pool có thể thực thi các phần song song. Nhưng với bài toán nhỏ, chi phí khởi tạo tiến trình và truyền dữ liệu có thể lớn hơn lợi ích; cần đo trên kích thước công việc thực tế.

## 17. Quy trình chọn mô hình thực thi

Khi thiết kế một chương trình hoặc dịch vụ, hãy trả lời theo trình tự:

1. **Xác định nút thắt:** thời gian chủ yếu nằm ở CPU, mạng, lưu trữ, khóa hay hàng đợi?
2. **Xác định mục tiêu:** cần giảm latency của một yêu cầu, tăng throughput tổng thể hay giữ giao diện phản hồi?
3. **Chọn mô hình concurrency:** thread, process, event loop hoặc kết hợp.
4. **Xác định phần có thể song song:** chia công việc độc lập, đo phần tuần tự và chi phí đồng bộ.
5. **Đặt giới hạn tài nguyên:** số worker, kích thước hàng đợi, số kết nối, timeout và backpressure.
6. **Đo trước và sau:** giữ cùng workload, dữ liệu và môi trường; so sánh throughput, p95/p99, CPU time, context switch và I/O.
7. **Kiểm tra tính đúng đắn:** chạy kiểm thử đồng thời để phát hiện race condition, deadlock và lỗi thứ tự.

## 18. Những nhầm lẫn thường gặp

1. **Đồng nhất concurrency với parallelism:** nhiều tác vụ tiến triển đồng thời không có nghĩa chúng luôn chạy cùng thời điểm.
2. **Cho rằng async tự động dùng nhiều lõi:** event loop một luồng thường điều phối tác vụ bằng cách nhường khi chờ.
3. **Cho rằng nhiều thread luôn nhanh hơn:** oversubscription, khóa và context switch có thể làm chương trình chậm hơn.
4. **Cho rằng I/O-bound không dùng CPU:** tác vụ vẫn cần CPU để chuẩn bị yêu cầu, xử lý dữ liệu và phản hồi.
5. **Cho rằng CPU-bound luôn tăng tốc tuyến tính theo số lõi:** phần tuần tự, đồng bộ và băng thông bộ nhớ giới hạn speedup.
6. **Cho rằng mọi I/O đều blocking:** hệ điều hành và thư viện có thể cung cấp non-blocking hoặc asynchronous I/O.
7. **Cho rằng CPU utilization thấp chứng minh ứng dụng hiệu quả:** nó cũng có thể đang chờ, bị giới hạn hoặc không tiến triển.
8. **Cho rằng tăng concurrency không ảnh hưởng dịch vụ phía sau:** số yêu cầu đồng thời quá cao có thể làm database và mạng quá tải.

## 19. Ghi nhớ

Concurrency là khả năng quản lý nhiều công việc có tiến độ chồng lấp; parallelism là thực thi nhiều công việc cùng lúc. Tác vụ CPU-bound chủ yếu cần năng lực tính toán, còn tác vụ I/O-bound chủ yếu chờ thiết bị hoặc dịch vụ bên ngoài. Concurrency giúp chồng lấp thời gian chờ của I/O; parallelism giúp chia công việc tính toán qua nhiều đơn vị xử lý.

Thread, process và event loop là các cách tổ chức concurrency với chi phí và đặc điểm khác nhau. Chọn đúng mô hình cần dựa trên nút thắt, mục tiêu latency/throughput, khả năng song song hóa, giới hạn tài nguyên và phép đo thực tế. **Tăng số tác vụ đồng thời chỉ có ích khi hệ thống còn tài nguyên để tiến triển và các hàng đợi phía sau được kiểm soát.**
