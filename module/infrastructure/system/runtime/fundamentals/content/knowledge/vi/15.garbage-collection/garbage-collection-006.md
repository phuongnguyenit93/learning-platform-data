# Thu gom dừng toàn bộ, tăng dần và đồng thời

Garbage collection (GC) là một cách quản lý bộ nhớ tự động: runtime xác định những object không còn cần thiết theo mô hình truy cập của nó rồi thu hồi vùng nhớ có thể tái sử dụng. Nhưng GC không chỉ khác nhau ở thuật toán tìm object sống. **Thời điểm và cách collector chạy so với chương trình đang sử dụng bộ nhớ** cũng ảnh hưởng lớn tới độ trễ, throughput và mức tiêu thụ tài nguyên.

Ba cách tổ chức thường gặp là:

- **Stop-the-world (STW):** tạm dừng các luồng ứng dụng liên quan trong một khoảng thời gian để collector thực hiện một hoặc nhiều pha thu gom.
- **Incremental:** chia công việc thu gom thành nhiều lát nhỏ, xen kẽ với thời gian chương trình tiếp tục chạy.
- **Concurrent:** cho collector chạy đồng thời với các luồng ứng dụng, thay vì yêu cầu ứng dụng dừng trong toàn bộ pha thu gom.

Ba thuật ngữ này mô tả cách sắp xếp công việc theo thời gian. Chúng không phải ba thuật toán đánh dấu độc lập và cũng không loại trừ nhau. Một collector có thể dùng nhiều pha STW ngắn, thực hiện một phần công việc incremental và chạy những pha khác concurrent.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. GC chỉ là một trong các cách quản lý vòng đời bộ nhớ; không phải mọi runtime đều có GC, và một runtime có GC vẫn có thể dùng allocator thủ công hoặc cơ chế quản lý tài nguyên khác.

## 1. Vì sao cách chạy GC quan trọng?

Collector cần thời gian và tài nguyên CPU để tìm object còn sống, thu hồi object không còn được tham chiếu và đôi khi di chuyển object để giảm phân mảnh. Trong lúc đó, chương trình ứng dụng vẫn có thể cần cấp phát object, xử lý request, vẽ giao diện hoặc thực hiện tính toán.

Nếu collector dừng ứng dụng quá lâu, người dùng có thể thấy giao diện khựng, request có độ trễ cao hoặc tác vụ thời gian thực trễ deadline. Nếu collector chạy song song với ứng dụng, hai bên có thể tranh CPU, băng thông bộ nhớ và cache CPU. Nếu chia nhỏ công việc, tổng chi phí GC có thể tăng do phải phối hợp nhiều lần.

Vì vậy, thiết kế GC thường cân bằng các mục tiêu:

- **Pause time:** thời gian ứng dụng bị tạm dừng vì GC.
- **Throughput:** phần thời gian và tài nguyên còn lại dành cho công việc ứng dụng.
- **CPU overhead:** tổng CPU collector tiêu thụ, kể cả khi chạy concurrent.
- **Memory footprint:** lượng heap, metadata và vùng nhớ phụ trợ cần giữ.
- **Allocation latency:** thời gian cấp phát có thể bị kéo dài khi GC cần thu hồi hoặc cấp thêm vùng.
- **Predictability:** khả năng giới hạn và dự đoán độ trễ trong workload cụ thể.

Không có một chế độ luôn tốt nhất. Ứng dụng cần latency thấp có thể ưu tiên pause ngắn; batch job có thể ưu tiên throughput; thiết bị có CPU/RAM hạn chế có thể cần một chính sách khác.

## 2. GC làm việc với chương trình đang chạy như thế nào?

Trong tài liệu GC, chương trình ứng dụng thường được gọi là **mutator** vì nó làm thay đổi object graph: tạo object, cập nhật field, thay đổi reference và làm một số object trở nên reachable hoặc unreachable.

Collector cần xác định object nào còn sống. Với tracing GC, cách khái quát là bắt đầu từ các **GC roots** như stack/register của thread, biến toàn cục, handle được runtime đăng ký và những root đặc biệt khác; sau đó lần theo các reference tới object khác.

~~~mermaid
flowchart TD
    R["GC roots<br/>stack, registers, globals, handles"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    X["Object X"]
    Y["Object Y"]
    R --> A
    A --> B
    B --> C
    X --> Y
    Y --> X
    style X fill:#fdd,stroke:#b44
    style Y fill:#fdd,stroke:#b44
~~~

Trong sơ đồ, A, B, C reachable từ root nên được giữ lại. X và Y tạo chu trình nhưng không reachable từ root; tracing collector có thể thu hồi chúng. Đây là lý do tracing GC xử lý được chu trình mà reference counting đơn thuần có thể bỏ sót.

Một collector cần biết graph tham chiếu tại một thời điểm nhất quán hoặc phải có cơ chế theo dõi những thay đổi xảy ra trong lúc nó đang quét. Chính yêu cầu này dẫn tới khác biệt giữa STW, incremental và concurrent.

## 3. Stop-the-world (STW) là gì?

**Stop-the-world** là cách tổ chức trong đó runtime tạm dừng các luồng ứng dụng có thể làm thay đổi heap trong một pha GC. Khi mutator đã dừng tại những điểm an toàn, collector có thể quan sát trạng thái bộ nhớ mà không phải xử lý những thay đổi đồng thời từ chương trình.

Một chu kỳ STW minh họa:

~~~mermaid
sequenceDiagram
    participant A as Application threads
    participant R as Runtime
    participant G as Garbage collector

    A->>R: Tiếp tục thực thi và cấp phát
    R->>A: Yêu cầu dừng tại safepoint
    A-->>R: Các thread đã dừng
    R->>G: Bắt đầu pha GC STW
    G->>G: Xác định object sống / thu hồi
    G-->>R: Pha GC hoàn tất
    R-->>A: Cho phép tiếp tục
    A->>A: Tiếp tục xử lý công việc
~~~

Trong khoảng pause, các thread ứng dụng bị ảnh hưởng không tiếp tục chạy logic thông thường. Collector có thể quét roots, đánh dấu object, sweep vùng nhớ hoặc thực hiện compaction tùy thuật toán.

**STW không có nghĩa toàn bộ process hoặc hệ điều hành bị dừng.** Các thread GC, thread hệ thống hoặc thành phần được runtime loại trừ có thể vẫn hoạt động theo thiết kế. Điều bị dừng chủ yếu là các mutator cần phối hợp để collector có trạng thái nhất quán.

### 3.1. Vì sao STW dễ bảo đảm tính nhất quán?

Khi mutator đã dừng, object graph không còn thay đổi bởi những thread đó. Collector có thể:

- Quét stack và register của các thread đã dừng.
- Tìm GC roots và bắt đầu đánh dấu.
- Theo dõi reference mà không phải xử lý write barrier cho các thay đổi mới trong pha đó.
- Thu hồi object không sống.
- Di chuyển object hoặc cập nhật reference nếu thuật toán cần và runtime hỗ trợ.

Đổi lại, thời gian ứng dụng không chạy trong pause có thể trở nên đáng kể khi heap lớn, số lượng object nhiều hoặc cần di chuyển nhiều dữ liệu.

### 3.2. STW không nhất thiết là một pause duy nhất

Một collector có thể có nhiều pha STW ngắn trong một chu kỳ, chẳng hạn:

1. Dừng ngắn để ghi nhận roots hoặc bắt đầu marking.
2. Cho mutator chạy trong lúc collector xử lý phần còn lại.
3. Dừng ngắn để hoàn tất marking và xử lý các thay đổi còn lại.
4. Dừng để compact hoặc cập nhật reference nếu thuật toán yêu cầu.

Vì vậy, khi đọc log GC, cần xem từng pha pause và tổng thời gian pause, không chỉ tìm một dòng “GC started”.

## 4. Ưu điểm và giới hạn của STW

**Ưu điểm:**

- Mô hình thực thi dễ lý giải vì mutator không thay đổi object graph trong pha dừng.
- Có thể thực hiện marking, sweeping hoặc compaction với ít cơ chế phối hợp đồng thời hơn.
- Tổng CPU overhead có thể thấp hơn collector concurrent trong một số workload.
- Phù hợp với batch hoặc ứng dụng có thể chấp nhận pause.

**Giới hạn:**

- Pause có thể tăng theo lượng dữ liệu cần quét hoặc di chuyển.
- Một pause dài gây latency spike và có thể làm timeout request.
- Thread cần dừng tại safepoint có thể mất thời gian để tới điểm an toàn.
- Tác vụ có deadline chặt có thể bị trễ dù throughput trung bình vẫn tốt.
- Heap lớn hoặc live set lớn có thể làm pha STW tốn thời gian đáng kể.

STW không đồng nghĩa với thuật toán kém hiệu quả. Một collector STW có thể đạt throughput cao và phù hợp với nhiều ứng dụng. Câu hỏi là pause dài nhất và phân phối pause có phù hợp yêu cầu của hệ thống hay không.

## 5. Safepoint và thời gian chờ dừng thread

Runtime thường cần một cơ chế để đưa các thread tới trạng thái mà GC có thể quan sát an toàn. Một điểm như vậy thường được gọi là **safepoint** hoặc một cơ chế tương đương.

Khi runtime yêu cầu dừng, thread có thể:

- Đi tới safepoint trong luồng thực thi.
- Đang chờ I/O hoặc ở trạng thái block mà runtime có thể xác định.
- Đang chạy trong native code và cần một quy tắc phối hợp riêng.
- Bị trì hoãn vì đoạn code không thể dừng an toàn ngay lập tức.

Thời gian từ lúc yêu cầu dừng tới lúc mọi thread cần thiết đã dừng thường được gọi là **time to safepoint** hoặc thời gian rendezvous tùy công cụ. Nó khác với thời gian collector thực sự làm việc.

~~~text
GC request
   |
   +-- Thread A: tới safepoint sau 0.2 ms
   +-- Thread B: tới safepoint sau 0.8 ms
   +-- Thread C: đang native call, tới safepoint sau 6.0 ms
   |
All required threads stopped
   |
GC pause work: 12.0 ms
   |
Resume application threads
~~~

Các con số trên chỉ minh họa. Nếu pause tổng là 18 ms nhưng collector chỉ làm việc 12 ms, phần còn lại có thể đến từ việc chờ thread dừng, đồng bộ runtime hoặc resume. Tối ưu thuật toán GC không giải quyết được mọi vấn đề nếu một thread thường xuyên trì hoãn safepoint.

## 6. Parallel GC không đồng nghĩa với concurrent GC

Hai thuật ngữ này rất dễ nhầm:

- **Parallel collection:** nhiều worker/GC thread cùng thực hiện công việc collector.
- **Concurrent collection:** collector chạy trong lúc mutator cũng tiếp tục chạy.

Một collector có thể parallel nhưng vẫn STW: tất cả mutator dừng, nhiều GC worker chia nhau đánh dấu hoặc sweep. Đây là một cách tăng tốc pha GC nhưng không loại bỏ pause.

~~~mermaid
flowchart TB
    A["GC work"]
    A --> B["Parallel STW"]
    A --> C["Concurrent GC"]
    B --> B1["Mutator dừng"]
    B1 --> B2["Nhiều GC worker chạy cùng lúc"]
    C --> C1["Mutator tiếp tục chạy"]
    C1 --> C2["GC worker chạy đồng thời"]
~~~

| Cách tổ chức | Mutator có chạy trong pha GC? | Nhiều GC worker có thể cùng chạy? |
| --- | --- | --- |
| STW tuần tự | Không | Không nhất thiết |
| STW parallel | Không | Có |
| Concurrent | Có | Có thể có hoặc không |
| Concurrent parallel | Có | Có |

Parallel là cách sử dụng nhiều đơn vị thực thi cho công việc collector; concurrent mô tả sự chồng lấp thời gian giữa collector và mutator. Chúng là hai trục khác nhau.

## 7. Incremental GC: chia công việc thành nhiều lát

**Incremental garbage collection** chia công việc thu gom thành những bước hoặc lát nhỏ (increment). Runtime thực hiện một phần công việc, cho ứng dụng chạy tiếp, rồi quay lại xử lý phần tiếp theo.

Mục tiêu thường là giới hạn thời gian một lần collector chiếm quyền hoặc tạm dừng mutator, thay vì thực hiện một khối công việc dài liên tục.

~~~mermaid
flowchart LR
    subgraph Timeline["Trục thời gian minh họa"]
        direction LR
        A["GC slice 1"] --> B["Application"]
        B --> C["GC slice 2"]
        C --> D["Application"]
        D --> E["GC slice 3"]
        E --> F["Application"]
        F --> G["GC slice 4"]
    end
~~~

Mỗi slice có thể là một đoạn STW ngắn, một đoạn cooperative work hoặc một phần việc được scheduler xen kẽ. Incremental mô tả **cách chia công việc theo thời gian**, không nhất thiết khẳng định collector chạy đồng thời với mutator ở cùng một thời điểm.

### 7.1. Vì sao phải chia nhỏ?

Nếu một chu kỳ GC cần 60 ms công việc, chạy liên tục có thể tạo một pause dài. Chia thành sáu lát khoảng 10 ms và xen giữa các khoảng ứng dụng có thể làm giảm pause đơn lẻ.

Tuy nhiên, tổng thời gian collector vẫn có thể xấp xỉ hoặc lớn hơn 60 ms. Thêm vào đó, runtime cần quản lý trạng thái giữa các lát và bảo đảm mutator không làm sai kết quả marking.

### 7.2. Incremental không đảm bảo pause cố định

Một slice có thể vượt ngân sách dự kiến vì:

- Một object có rất nhiều field hoặc cạnh tham chiếu.
- Cần quét một vùng lớn không thể chia nhỏ tùy ý.
- Runtime phải xử lý barrier buffer hoặc metadata.
- Thread cần tới safepoint.
- Có thao tác compact hoặc copy không dễ chia thành lát nhỏ.
- Hệ thống đang chịu tải CPU hoặc memory bandwidth cao.

Do đó, “incremental” không tự động đồng nghĩa với real-time hoặc hard pause bound. Cần đo pause thực tế và hiểu công việc nào còn không thể chia nhỏ.

## 8. Incremental marking và tri-color abstraction

Một cách phổ biến để giải thích marking incremental là **tri-color abstraction**. Collector khái niệm hóa object thành ba nhóm:

- **White:** chưa được xác định là sống; nếu vẫn white khi kết thúc marking thì có thể được xem là ứng viên thu hồi.
- **Gray:** đã được phát hiện là sống nhưng các reference đi ra từ object chưa được quét hết.
- **Black:** đã được quét; các reference đi ra đã được xử lý theo invariant của thuật toán.

Ban đầu, roots được quét và object được đưa vào gray. Collector lấy object gray, quét các reference của nó, chuyển object sang black và đưa những object white được phát hiện vào gray. Khi không còn gray, pha marking có thể hoàn tất nếu invariant được giữ.

~~~mermaid
flowchart TD
    R["Roots"]
    G["Gray: đã phát hiện, chưa quét hết"]
    B["Black: đã quét"]
    W["White: chưa được phát hiện"]
    R --> G
    G -->|"Quét outgoing references"| B
    G -->|"Phát hiện object mới"| G
    B -.->|"Có thể trỏ tới"| W
~~~

Sơ đồ cuối chỉ ra một tình huống cần quan tâm: nếu mutator thay đổi reference trong lúc collector làm việc, một object black có thể trỏ tới object white mà collector chưa phát hiện. Nếu không có cơ chế bảo vệ, collector có thể kết luận sai rằng object white không sống.

### 8.1. Invariant quan trọng

Một số thuật toán đặt mục tiêu duy trì invariant như:

- Không để cạnh từ black tới white xuất hiện mà collector không được thông báo.
- Hoặc bảo đảm object từng được tham chiếu tại thời điểm bắt đầu chu kỳ vẫn được giữ nếu mutator thay đổi graph theo một cách nhất định.

Các invariant cụ thể phụ thuộc thuật toán marking. Barrier và cách xử lý reference mutation được thiết kế để giữ invariant trong khi collector chia nhỏ công việc hoặc chạy concurrent.

## 9. Write barrier: theo dõi thay đổi của mutator

Khi mutator ghi một reference vào field của object, runtime có thể chèn một thao tác phụ gọi là **write barrier**. Barrier ghi nhận hoặc xử lý thay đổi đó để collector không bỏ sót object sống.

Ví dụ khái niệm:

~~~text
store_reference(owner, field, new_target):
    old_target = owner.field

    collector_barrier_before_or_after_write(
        owner,
        old_target,
        new_target
    )

    owner.field = new_target
~~~

Đây là giả mã khái quát; vị trí barrier và dữ liệu được ghi nhận phụ thuộc thuật toán.

Một số chiến lược:

- **Snapshot-at-the-beginning (SATB):** ghi nhận những reference bị xóa hoặc những object cần được bảo toàn theo snapshot ban đầu, để collector không bỏ sót object đã sống ở thời điểm bắt đầu.
- **Incremental update:** theo dõi reference mới được tạo hoặc thay đổi để collector xử lý những cạnh có thể vi phạm invariant.
- **Remembered set/card table:** ghi nhận vùng hoặc object có quan hệ tham chiếu cần được quét lại, thường dùng trong generational hoặc collector theo vùng.

Barrier giúp collector làm việc trong khi heap tiếp tục thay đổi, nhưng tạo thêm chi phí trên đường ghi reference. Runtime có thể tối ưu barrier bằng cách ghi vào buffer, đánh dấu card hoặc dùng fast path.

## 10. Concurrent GC: collector chạy cùng mutator

**Concurrent garbage collection** cho phép một phần công việc collector diễn ra đồng thời với các luồng ứng dụng. Mutator tiếp tục cấp phát và thay đổi object graph trong khi collector đánh dấu, quét hoặc xử lý vùng nhớ.

~~~mermaid
flowchart TB
    subgraph Time["Trục thời gian"]
        direction LR
        A["Application work"] --> B["Concurrent GC work"]
        B --> C["Application + GC"]
        C --> D["Concurrent GC"]
        D --> E["Application work"]
    end
    N["Có thể vẫn có các pha STW ngắn<br/>để bắt đầu, kết thúc hoặc đồng bộ"]
~~~

Concurrent không có nghĩa **không bao giờ pause**. Nhiều collector concurrent vẫn cần dừng ngắn để:

- Đồng bộ và ghi nhận GC roots.
- Bắt đầu hoặc kết thúc một pha marking.
- Xử lý reference mutation còn tồn đọng.
- Di chuyển object hoặc cập nhật pointer trong pha cần tính nhất quán.
- Thực hiện những thao tác runtime không thể chạy đồng thời an toàn.

Mục tiêu thường là giảm thời gian pause dài, chứ không xóa mọi pause.

## 11. Concurrent marking và vấn đề object graph thay đổi

Khi collector chạy cùng mutator, object graph có thể thay đổi ngay trong lúc collector quét.

Ví dụ:

1. Collector đánh dấu object A là black.
2. Mutator ghi một reference từ A tới object X.
3. X vẫn white vì collector chưa thấy nó.
4. Nếu collector kết thúc marking mà không ghi nhận thay đổi, X có thể bị thu hồi dù A còn sống và đang trỏ tới X.

Đây là lý do concurrent collector cần write barrier, read barrier, remembered set hoặc một cơ chế tương đương.

~~~mermaid
sequenceDiagram
    participant M as Mutator
    participant G as Concurrent collector
    participant H as Heap

    G->>H: Quét object A và đánh dấu black
    M->>H: Ghi reference A -> X
    M->>G: Write barrier ghi nhận thay đổi
    G->>H: Xử lý barrier buffer / rescan
    G->>H: Đánh dấu X sống nếu invariant yêu cầu
    Note over M,G: Hai bên tiếp tục làm việc đồng thời
~~~

Nếu barrier bỏ sót thay đổi, collector có thể thu hồi nhầm object còn sống. Nếu barrier ghi nhận quá nhiều, collector phải làm thêm việc, tăng overhead và có thể kéo dài chu kỳ.

## 12. Chi phí của concurrent GC

Concurrent GC giảm thời gian ứng dụng phải dừng nhưng không miễn phí. Collector và mutator tranh chấp tài nguyên phần cứng:

- **CPU:** collector dùng core hoặc time slice mà ứng dụng cũng cần.
- **Memory bandwidth:** marking và quét object graph tạo nhiều thao tác đọc bộ nhớ.
- **CPU cache:** collector có thể làm thay đổi cache locality của mutator.
- **Write barrier:** mỗi lần cập nhật reference có thể phát sinh thêm công việc.
- **Metadata:** card table, mark bitmap, queue và buffer cần bộ nhớ.
- **Allocation headroom:** collector cần đủ vùng trống để ứng dụng tiếp tục cấp phát trong khi GC chưa hoàn tất.
- **Coordination:** pha khởi đầu/kết thúc vẫn có thể cần đồng bộ hoặc pause.

Do đó, một collector concurrent có pause thấp hơn nhưng throughput tổng thể thấp hơn trong một số workload. Nếu CPU đã bão hòa, collector chạy concurrent có thể làm request chậm dù không dừng ứng dụng.

## 13. Incremental và concurrent khác nhau thế nào?

Hai khái niệm có liên quan nhưng không đồng nghĩa:

| Tiêu chí | Incremental | Concurrent |
| --- | --- | --- |
| Trọng tâm | Chia công việc collector thành nhiều lát. | Collector chạy chồng thời gian với mutator. |
| Mutator có thể chạy giữa các lát? | Có thể. | Có, trong pha concurrent. |
| Collector có chạy đồng thời với mutator? | Không bắt buộc. | Có, theo định nghĩa. |
| Cần xử lý object graph thay đổi? | Cần nếu mutator được phép chạy giữa các lát marking. | Cần trong pha concurrent. |
| Pause | Có thể nhiều pause ngắn. | Có thể có pause ngắn và chi phí concurrent. |
| Overhead | Scheduling/state management và có thể nhiều lần phối hợp. | Barrier, metadata, CPU/memory contention và phối hợp. |

Một collector incremental có thể thực hiện mỗi slice khi mutator tạm dừng, rồi cho mutator chạy giữa các slice. Một collector concurrent cũng có thể chia công việc thành các đoạn nhỏ và phối hợp nhiều pha. Vì vậy, một implementation có thể vừa incremental vừa concurrent.

## 14. Parallel, incremental, concurrent và generational là các trục khác nhau

Không nên coi các thuật ngữ này là một danh sách chế độ loại trừ lẫn nhau.

- **Parallel:** số worker collector cùng thực hiện công việc.
- **Concurrent:** collector và mutator chạy chồng thời gian.
- **Incremental:** công việc collector được chia thành các lát.
- **Generational:** heap được chia theo tuổi hoặc thế hệ object để khai thác thực tế nhiều object chết sớm.
- **Region-based:** heap được chia thành vùng để thu gom hoặc di chuyển theo vùng.
- **Compacting:** di chuyển object sống để gom vùng trống, giảm phân mảnh.

Một collector có thể là generational, parallel trong một pha STW, concurrent trong pha marking và incremental ở một số thao tác. Các đặc tính này mô tả những chiều thiết kế khác nhau.

### 14.1. Ma trận tổ chức công việc

| Mô hình | Mutator | Collector worker | Đặc điểm |
| --- | --- | --- | --- |
| STW tuần tự | Dừng | Một worker | Đơn giản, pause phụ thuộc khối lượng công việc. |
| STW parallel | Dừng | Nhiều worker | Có thể rút ngắn thời gian collector bằng nhiều CPU core. |
| Incremental STW | Chạy giữa các lát, dừng trong từng lát | Một hoặc nhiều | Giới hạn công việc mỗi lát, nhưng có thể có nhiều pause. |
| Concurrent | Tiếp tục chạy | Một hoặc nhiều | Giảm pause dài, cần phối hợp với mutator. |
| Hybrid | Tùy từng pha | Tùy từng pha | Kết hợp pause ngắn, lát nhỏ và pha concurrent. |

## 15. Các pha GC thường gặp trong một collector lai

Một collector hiện đại có thể chia chu kỳ thành các pha như:

1. **Initial pause / initial mark:** dừng ngắn để ghi nhận roots hoặc bắt đầu marking.
2. **Concurrent marking:** collector quét object graph trong lúc mutator chạy.
3. **Remark / final mark:** dừng ngắn để xử lý các thay đổi còn lại và hoàn tất marking.
4. **Cleanup / sweep:** thu hồi vùng không sống; có thể diễn ra concurrent hoặc STW tùy thiết kế.
5. **Evacuation / compaction:** di chuyển object sống khỏi vùng được chọn; có thể cần pause hoặc cơ chế read/write barrier đặc biệt.
6. **Finalization / reference processing:** xử lý weak reference, finalizer hoặc hàng đợi cleanup theo chính sách runtime.

Không phải collector nào cũng có đủ các pha hoặc dùng tên này. Một số pha có thể gộp, lặp lại hoặc chạy theo vùng.

~~~mermaid
flowchart LR
    A["Initial pause"] --> B["Concurrent marking"]
    B --> C["Remark / final mark"]
    C --> D["Cleanup / sweep"]
    D --> E["Evacuation / compaction nếu cần"]
    E --> F["Chu kỳ hoàn tất"]
    style A fill:#fdd,stroke:#b44
    style C fill:#fdd,stroke:#b44
~~~

Các vùng màu trong sơ đồ chỉ nhấn mạnh hai pha pause minh họa; số pha STW và vị trí thực tế phụ thuộc collector. Một số collector cần pause khi evacuation hoặc cập nhật reference, một số khác có cơ chế giảm hoặc tránh pause dài đó.

## 16. Ví dụ timeline: cùng workload, ba cách tổ chức

Giả sử ứng dụng có một lượng object cần quét tương đương và có thời gian ứng dụng phải tiếp tục phục vụ request. Timeline sau chỉ minh họa cách công việc được sắp xếp, không phải benchmark.

~~~text
STW:
Application:  RUN RUN RUN | PAUSE: GC work (long) | RUN RUN RUN

Incremental:
Application:  RUN | pause slice 1 | RUN | pause slice 2 | RUN | pause slice 3 | RUN

Concurrent:
Application:  RUN RUN RUN RUN RUN RUN RUN RUN
GC worker:        MARK MARK MARK MARK CLEAN
Short pauses:  |start|                         |remark|
~~~

Cách đọc:

- STW gom nhiều công việc vào một khoảng pause liên tục.
- Incremental chia phần việc thành nhiều lát, thường để giảm pause đơn lẻ.
- Concurrent cho collector chạy song song theo thời gian với application, nhưng vẫn có thể có pause ở các điểm đồng bộ.

Nếu workload ứng dụng chạy liên tục và CPU đã bận, concurrent GC có thể kéo dài thời gian xử lý request do tranh CPU. Nếu ứng dụng có khoảng idle tự nhiên, incremental hoặc concurrent work có thể tận dụng các khoảng đó tốt hơn.

## 17. Tác động tới latency, throughput và bộ nhớ

| Đại lượng | STW | Incremental | Concurrent |
| --- | --- | --- | --- |
| Pause đơn lẻ | Có thể dài nếu pha lớn. | Có thể ngắn hơn, nhưng có nhiều lát. | Thường nhắm giảm pause dài; vẫn có pha dừng. |
| Tổng CPU collector | Có thể thấp hơn trong một số thiết kế. | Có thêm chi phí chia lát/phối hợp. | Có thể cao hơn do barrier và chạy song song với mutator. |
| Throughput ứng dụng | Mất thời gian trong pause. | Mất thời gian ở các lát và phối hợp. | Có thể giảm vì collector cạnh tranh tài nguyên. |
| Memory headroom | Có thể cần đủ chỗ cho pha cấp phát và thu gom. | Có thể cần giữ trạng thái/metadata giữa các lát. | Có thể cần thêm headroom vì mutator tiếp tục cấp phát trong khi GC chạy. |
| Độ phức tạp | Tương đối dễ bảo đảm consistency trong pha dừng. | Cần duy trì trạng thái giữa các lát. | Cần barrier và phối hợp với mutation. |
| Khả năng dự đoán | Pause phụ thuộc khối lượng công việc. | Có thể đặt ngân sách lát nhưng không đảm bảo cứng. | Pause có thể thấp hơn nhưng tổng tải CPU khó đoán hơn. |

Không nên so sánh chỉ bằng pause trung bình. Một ứng dụng tương tác có thể bị ảnh hưởng bởi p99 hoặc pause dài nhất. Một batch service có thể quan tâm tổng throughput và CPU-hours. Một hệ thống có deadline cần xem worst-case latency và jitter.

## 18. Các chỉ số cần theo dõi

Khi đánh giá collector, nên quan sát đồng thời các nhóm:

### 18.1. Pause và thời gian GC

- Pause count và pause duration.
- p50, p95, p99 và maximum pause.
- Time to safepoint / rendezvous nếu có.
- Tổng thời gian GC trong mỗi chu kỳ.
- Thời gian từng pha: initial mark, remark, sweep, evacuation.

### 18.2. Throughput và CPU

- Application throughput trước/trong/sau GC.
- CPU time của GC worker.
- CPU time của mutator.
- Mức CPU toàn process và toàn máy.
- Memory bandwidth hoặc contention nếu công cụ hỗ trợ.

### 18.3. Heap và allocation

- Heap used, committed, reserved và free.
- Live set sau GC.
- Allocation rate.
- Số byte được thu hồi mỗi chu kỳ.
- Promotion/tenuring nếu có generational GC.
- Fragmentation và vùng cần compaction.
- Concurrent allocation headroom.

### 18.4. Coordination và barrier

- Số safepoint và thời gian chờ.
- Barrier count hoặc buffer flush nếu runtime cung cấp.
- Remembered set/card table size.
- Concurrent mark backlog.
- Mutator utilization hoặc thời gian ứng dụng thực sự được chạy.

Một số chỉ số chỉ có trong runtime hoặc profiler cụ thể. Không cần có tất cả; hãy chọn chỉ số giải thích được hiện tượng đang điều tra.

## 19. Đọc ví dụ log GC

Giả sử log minh họa:

~~~text
GC cycle 42
  initial-pause:       3.2 ms
  concurrent-mark:    28.0 ms
  remark-pause:        5.1 ms
  cleanup:             7.0 ms
  total-wall-time:    43.3 ms
  gc-cpu-time:        31.5 ms
  heap-before:       900 MiB
  heap-after:        540 MiB
  allocation-during: 120 MiB
  reclaimed:         360 MiB
~~~

Cách diễn giải:

- Tổng wall time của chu kỳ khoảng 43.3 ms.
- Hai pause được liệt kê có tổng khoảng 8.3 ms.
- Phần concurrent mark/cleanup chiếm thời gian còn lại và có thể chồng lấp với ứng dụng.
- GC CPU time không nhất thiết bằng wall time vì collector có thể dùng nhiều worker hoặc chạy song song.
- Heap after giảm so với heap before, nhưng vẫn cần hiểu heap used/committed và allocator policy.
- Allocation trong lúc GC cho thấy mutator vẫn cấp phát trong một phần chu kỳ.

Đây là dữ liệu giả định. Không nên suy ra mọi collector dùng đúng các pha hoặc cách tính log như vậy.

### 19.1. Vì sao total wall time khác tổng pause?

Trong concurrent GC, collector có thể làm việc trong khi application chạy. Total wall time đo khoảng thời gian chu kỳ kéo dài; pause time đo phần thời gian mutator bị dừng vì GC. GC CPU time đo tài nguyên xử lý collector tiêu thụ. Ba số này trả lời ba câu hỏi khác nhau.

## 20. Khi nào nên ưu tiên từng cách tổ chức?

### 20.1. STW có thể phù hợp khi

- Workload thiên về batch hoặc xử lý nền, ít nhạy với pause.
- Ưu tiên throughput và implementation đơn giản.
- Heap/live set đủ nhỏ để pause nằm trong ngân sách.
- Có thể lên lịch GC vào khoảng ít tải.
- Runtime có collector STW đã được đo và đáp ứng SLO.

### 20.2. Incremental có thể phù hợp khi

- Cần tránh một pause dài.
- Công việc collector có thể chia thành những lát nhỏ.
- Ứng dụng có thể nhường thời gian giữa các lát.
- Có ngân sách để duy trì metadata và phối hợp.
- Độ trễ quan trọng nhưng không đòi hỏi hard real-time guarantee.

### 20.3. Concurrent có thể phù hợp khi

- Ứng dụng cần duy trì khả năng phản hồi trong khi heap được quét.
- Có đủ CPU và memory bandwidth cho collector chạy song song.
- Chấp nhận write/read barrier và chi phí metadata.
- Heap/live set lớn khiến pause STW dài.
- Độ trễ pause quan trọng hơn throughput tuyệt đối.

Không nên chọn chế độ chỉ theo tên “low-latency” hoặc “concurrent”. Hãy benchmark trên workload đại diện, với tải cao điểm và dữ liệu có phân phối tương tự production.

## 21. Các tình huống dễ chẩn đoán nhầm

### 21.1. Pause ngắn nhưng request vẫn chậm

Concurrent GC có thể làm giảm pause nhưng dùng CPU và memory bandwidth. Nếu CPU bão hòa, request latency vẫn tăng. Hãy xem GC CPU time, application CPU, run queue và throughput.

### 21.2. Pause dài do chờ safepoint

Collector có thể chỉ cần vài ms nhưng thread mất nhiều thời gian để tới safepoint. Hãy xem safepoint log, native call, thread state và các đoạn code trì hoãn polling/safepoint.

### 21.3. Incremental nhưng tổng thời gian GC tăng

Nhiều lát nhỏ có thể tạo coordination overhead, lặp lại công việc hoặc kéo dài chu kỳ. Hãy xem tổng GC CPU/wall time, số lát, thời gian mỗi lát và allocation rate.

### 21.4. Concurrent cycle không hoàn tất kịp

Nếu mutator cấp phát nhanh hơn tốc độ collector thu hồi, heap có thể cạn trước khi chu kỳ kết thúc. Runtime có thể phải kích hoạt allocation stall, fallback sang pha STW hoặc báo lỗi bộ nhớ. Hãy xem allocation rate, live set, marking progress và headroom.

### 21.5. Pause tăng sau khi live set tăng

Collector phải giữ nhiều object sống hơn và có thể quét nhiều reference hơn. Việc tăng heap capacity không nhất thiết giảm thời gian quét live set; cần xem object count, graph density và allocation profile.

## 22. Tuning: đừng chỉ chỉnh một con số pause target

Một số runtime cho phép cấu hình mục tiêu pause, mức đồng thời, kích thước heap hoặc số worker. Những tham số này thường tạo đánh đổi:

- Pause target thấp có thể khiến collector làm việc thường xuyên hơn, tăng CPU hoặc giảm throughput.
- Heap lớn hơn có thể giảm tần suất GC nhưng tăng footprint và lượng dữ liệu phải quét.
- Nhiều GC worker có thể tăng tốc marking nhưng tranh CPU với application.
- Giảm số worker có thể bảo vệ CPU cho request nhưng kéo dài chu kỳ.
- Tăng headroom có thể giúp concurrent collector hoàn tất nhưng cần thêm RAM.
- Giới hạn allocation hoặc queue có thể giảm áp lực GC nhưng làm backpressure xuất hiện sớm hơn.

Một quy trình tuning có trách nhiệm:

1. Xác định SLO: latency, throughput, memory limit và deadline.
2. Thu thập baseline dưới workload đại diện.
3. Phân tích pause theo pha và phân phối, không chỉ trung bình.
4. Đối chiếu GC CPU, allocation rate, live set và memory headroom.
5. Thay đổi một nhóm tham số có kiểm soát.
6. Lặp lại cùng workload và so sánh cả hiệu năng lẫn độ ổn định.
7. Kiểm tra tải cao điểm, warm-up, deploy và memory pressure.

Không có tham số GC phổ quát. Cấu hình phù hợp trên máy phát triển có thể không phù hợp trong container có CPU quota và memory limit khác.

## 23. GC và hệ thống có deadline nghiêm ngặt

Incremental hoặc concurrent GC có thể giảm pause, nhưng không tự động tạo ra **hard real-time guarantee**. Để đáp ứng deadline cứng, cần giới hạn được thời gian của các pha không thể chia nhỏ, chi phí barrier, thời gian safepoint, allocation latency và những tương tác với OS.

Một số hệ thống có thể chọn:

- Heap và object lifetime được giới hạn.
- Allocation theo pool/region.
- Tránh cấp phát trong critical section.
- GC theo vùng hoặc theo ngân sách thời gian.
- Preallocate tài nguyên trước khi vào pha deadline.
- Dùng ownership/explicit memory management cho đường xử lý quan trọng.
- Giám sát worst-case latency và jitter trong điều kiện xấu.

Một collector có pause trung bình 1 ms vẫn có thể có outlier 30 ms. Hệ thống deadline phải đánh giá worst case và giới hạn có thể chứng minh, không dựa vào số trung bình.

## 24. Không phải mọi quản lý bộ nhớ đều là GC

Reference counting, explicit allocation/free, arena/region, pool allocator và tracing GC có đặc điểm khác nhau. Một runtime có thể kết hợp chúng.

- **Reference counting:** cập nhật bộ đếm khi strong reference được tạo/bỏ; chu trình cần weak reference hoặc cycle collector.
- **Explicit management:** chương trình hoặc subsystem quyết định khi nào giải phóng.
- **Arena/region:** thu hồi theo nhóm khi vùng hoặc giai đoạn kết thúc.
- **Pool allocator:** tái sử dụng block theo kích thước/loại.
- **Tracing GC:** xác định object reachable từ roots và thu hồi phần còn lại.
- **Hybrid:** kết hợp nhiều cách theo loại object hoặc tài nguyên.

STW, incremental và concurrent thường được thảo luận trong bối cảnh tracing collector, nhưng ý tưởng chia nhỏ hoặc chạy song song cũng có thể xuất hiện trong quản lý bộ nhớ và tài nguyên khác. Đừng giả định mọi runtime đều có tracing GC chỉ vì có heap.

## 25. Checklist khi đánh giá một collector

- [ ] Đã xác định GC thuộc runtime nào và loại heap/object nào được quản lý.
- [ ] Đã phân biệt pause time, total GC wall time và GC CPU time.
- [ ] Đã biết collector là STW, parallel, incremental, concurrent hay hybrid ở từng pha.
- [ ] Đã đo p95/p99/max pause và thời gian chờ safepoint.
- [ ] Đã theo dõi allocation rate, live set, heap committed/reserved và reclaimed bytes.
- [ ] Với concurrent GC, đã quan sát barrier, concurrent CPU và memory headroom nếu có.
- [ ] Đã kiểm tra fallback, allocation stall hoặc full collection khi collector không theo kịp.
- [ ] Workload benchmark có phân phối dữ liệu, tải và concurrency gần môi trường thật.
- [ ] Cấu hình được đánh giá dưới CPU quota, memory limit và tải cao điểm.
- [ ] Không suy luận memory leak chỉ từ RSS hoặc heap committed.
- [ ] Có phương án phù hợp cho đường xử lý có deadline nghiêm ngặt.

## 26. Những nhầm lẫn cần tránh

**“STW nghĩa là toàn bộ máy tính dừng.”** Không. Runtime dừng các mutator cần thiết cho pha GC; OS và các thành phần khác vẫn hoạt động.

**“Parallel GC là concurrent GC.”** Không. Parallel mô tả nhiều collector worker; concurrent mô tả collector chạy trong lúc mutator chạy.

**“Incremental luôn chạy đồng thời với ứng dụng.”** Không. Incremental có thể chia thành nhiều lát STW, cho ứng dụng chạy giữa các lát.

**“Concurrent GC không có pause.”** Không. Nhiều collector concurrent vẫn có initial pause, remark hoặc pha di chuyển/đồng bộ.

**“Pause thấp đồng nghĩa throughput cao.”** Không. Collector concurrent có thể tiêu thụ CPU và memory bandwidth làm application chậm hơn.

**“GC chạy lâu nghĩa là leak.”** Không. Có thể do live set lớn, allocation rate cao, heap pressure, barrier overhead hoặc cấu hình không phù hợp.

**“Tăng heap luôn làm GC nhanh hơn.”** Không. Có thể giảm tần suất nhưng tăng footprint và lượng object cần quét.

**“Incremental GC đảm bảo real-time.”** Không. Cần giới hạn worst-case của mọi pha và chi phí phối hợp; chia nhỏ không tự tạo hard deadline guarantee.

## 27. Ghi nhớ

**STW** tạm dừng mutator trong một pha GC để collector làm việc trên trạng thái ổn định. Cách này có thể đơn giản và hiệu quả về throughput, nhưng pause có thể dài.

**Incremental** chia công việc collector thành nhiều lát để tránh một khối pause lớn. Nó có thể giảm pause đơn lẻ, nhưng vẫn cần phối hợp giữa các lát và không tự bảo đảm pause bound.

**Concurrent** cho collector chạy đồng thời với mutator. Cách này có thể giảm pause dài, nhưng cần barrier hoặc cơ chế theo dõi thay đổi object graph, tiêu thụ thêm CPU/băng thông và vẫn có thể cần các pha STW ngắn.

Hãy nhớ thêm ba phân biệt:

1. **Parallel khác concurrent:** nhiều GC worker có thể cùng chạy trong một pha STW.
2. **Incremental khác concurrent:** chia công việc thành lát không bắt buộc collector chạy cùng lúc với mutator.
3. **Các chế độ có thể kết hợp:** một collector có thể dùng STW ngắn, incremental work và concurrent marking trong cùng chu kỳ.

Khi đánh giá GC, hãy nhìn cả pause distribution, throughput, GC CPU, allocation rate, live set và memory headroom dưới workload thực tế. Cách tổ chức thu gom chỉ là một phần của runtime; mục tiêu cuối cùng là quản lý bộ nhớ phù hợp với yêu cầu của chương trình và hệ thống.
