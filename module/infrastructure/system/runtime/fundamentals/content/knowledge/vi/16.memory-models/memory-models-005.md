# Quan hệ xảy ra trước và cách công bố dữ liệu an toàn

## Mục tiêu học tập

Trong chương **Mô hình bộ nhớ** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích vì sao thứ tự lệnh trong mã nguồn không phải lúc nào cũng là thứ tự mà các luồng khác quan sát được.
2. Hiểu **happens-before** như một quan hệ thứ tự bộ phận dùng để suy luận về thứ tự và khả năng quan sát dữ liệu.
3. Phân biệt program order, synchronization order, synchronizes-with, happens-before và tính nhất quán của từng vị trí nhớ.
4. Nhận biết vai trò của mutex, atomic operation, release/acquire, thread start/join và message passing.
5. Hiểu **safe publication**: cách công bố một đối tượng hoặc cấu trúc dữ liệu để bên nhận quan sát được trạng thái đã khởi tạo theo đúng hợp đồng.
6. Phân tích data race, visibility bug, reordering và các lỗi thường gặp khi chia sẻ dữ liệu giữa các luồng.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Happens-before là khái niệm phổ biến trong mô hình bộ nhớ đồng thời, nhưng quy tắc chính xác về data race, atomic, volatile và đồng bộ khác nhau giữa ngôn ngữ, runtime, compiler và hệ điều hành. Các ví dụ dưới đây mô tả nguyên tắc chung; khi triển khai phải theo hợp đồng của nền tảng đang dùng.

## 1. Vì sao cần mô hình bộ nhớ?

Trong chương trình một luồng, ta thường suy luận theo thứ tự câu lệnh: thực hiện bước A rồi bước B, nên B sử dụng kết quả của A. Nhưng khi nhiều luồng cùng chạy, mỗi luồng có thể quan sát dữ liệu được cập nhật bởi luồng khác.

Một chương trình đồng thời có ít nhất ba lớp hoạt động:

- **Mã nguồn và compiler/runtime:** có thể tối ưu, sắp xếp lại hoặc loại bỏ thao tác khi vẫn bảo toàn hành vi được mô hình bộ nhớ cho phép.
- **CPU và hệ thống bộ nhớ:** có thể thực hiện hoặc làm cho thao tác load/store được quan sát theo thứ tự khác với thứ tự trực quan của mã nguồn.
- **Các luồng và bộ xử lý khác:** có thể quan sát những cập nhật ở các thời điểm khác nhau, tùy cơ chế đồng bộ và mô hình bộ nhớ.

Ví dụ, luồng A khởi tạo một cấu trúc rồi ghi một cờ ready; luồng B thấy cờ ready và đọc cấu trúc. Nếu không có quan hệ đồng bộ phù hợp, việc B nhìn thấy cờ mới **không tự bảo đảm** B cũng nhìn thấy mọi trường dữ liệu đã khởi tạo trước đó.

Mô hình bộ nhớ xác định những hành vi nào được phép và những quan hệ thứ tự nào chương trình có thể dựa vào. Nó giúp trả lời:

- Khi nào một luồng được bảo đảm quan sát dữ liệu do luồng khác ghi?
- Thao tác nào phải xảy ra trước thao tác nào?
- Khi nào compiler/CPU được phép thay đổi thứ tự quan sát?
- Cần đồng bộ ở đâu để công bố một cấu trúc dữ liệu an toàn?

## 2. Thứ tự trong một luồng và thứ tự giữa nhiều luồng

Trong cùng một luồng, có **program order**: thứ tự được mô hình của nền tảng bảo đảm đối với các thao tác của luồng đó. Nhưng program order không có nghĩa mọi thao tác vật lý luôn diễn ra đúng tuần tự như cách đọc mã nguồn; compiler và CPU có thể tối ưu nếu không làm thay đổi hành vi được phép quan sát trong ngữ cảnh đó.

Giữa hai luồng, chỉ nhìn vào vị trí các câu lệnh trong hai đoạn mã không đủ để xác định thứ tự toàn cục.

~~~text
Thread A:                    Thread B:
    data = 42                    value = data
    ready = true                 seen = ready
~~~

Không có đồng bộ, Thread B có thể đọc ready trước khi thấy giá trị mới, hoặc thấy ready mới nhưng vẫn đọc data cũ, tùy mô hình bộ nhớ và cách truy cập. Chương trình không thể dựa vào thứ tự mong muốn chỉ vì Thread A viết data trước ready.

### Quan hệ thứ tự là thứ tự bộ phận

Trong một chương trình đồng thời, không phải mọi thao tác đều có quan hệ trước/sau được xác định. Hai thao tác độc lập có thể không được sắp thứ tự bởi mô hình. Đây là **partial order (thứ tự bộ phận)**.

~~~mermaid
flowchart LR
    A1["A: khởi tạo data"] --> A2["A: công bố ready"]
    A2 -->|"đồng bộ"| B1["B: quan sát ready"]
    B1 --> B2["B: đọc data"]
    X["Tác vụ độc lập"]
~~~

Đường nối biểu thị quan hệ thứ tự có căn cứ. Tác vụ độc lập X không có quan hệ thứ tự với các bước khác nếu chương trình không tạo ra quan hệ đó.

## 3. Happens-before là gì?

**Happens-before (HB)** là quan hệ thứ tự logic giữa các thao tác. Nếu thao tác A happens-before thao tác B, mô hình bộ nhớ yêu cầu các hiệu ứng của A phải được tính đến trước B theo các quy tắc quan sát và đồng bộ của mô hình đó.

Happens-before không phải đồng hồ thời gian và cũng không nhất thiết có nghĩa A hoàn tất ở thời điểm vật lý sớm hơn B trên mọi lõi CPU. Nó là quan hệ được suy ra từ các quy tắc của chương trình và cơ chế đồng bộ.

Trong cách mô hình hóa phổ biến, HB được tạo từ:

1. **Program order:** thứ tự được bảo đảm giữa các thao tác trong cùng luồng.
2. **Synchronization edge:** quan hệ đồng bộ do các primitive hoặc sự kiện được mô hình bộ nhớ định nghĩa.
3. **Transitivity:** nếu A happens-before B và B happens-before C, thì A happens-before C.

~~~text
A --program order--> B --synchronizes-with--> C --program order--> D

Suy ra:
A happens-before D
B happens-before D
A happens-before C
~~~

Không phải mọi thao tác xảy ra gần nhau hoặc trên cùng máy đều tự tạo synchronization edge. Phải có primitive, giao thức hoặc quy tắc nền tảng được công nhận.

### HB không phải thứ tự toàn cục cho tất cả thao tác

Nếu A và B không được nối bởi program order, synchronization edge hoặc quan hệ bắc cầu, chúng có thể unordered đối với nhau. Khi đó, không nên tự suy ra một thứ tự toàn cục chỉ từ cách log được in ra hoặc thời điểm quan sát trên một lần chạy.

## 4. Program order, synchronizes-with và transitivity

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Program order** | Thứ tự thao tác trong cùng luồng theo hợp đồng của mô hình | Ghi cấu trúc rồi thực hiện thao tác công bố trong cùng thread |
| **Synchronizes-with** | Cạnh đồng bộ giữa các thao tác thuộc các luồng/ngữ cảnh khác nhau theo quy tắc primitive | Unlock mutex được một lần lock phù hợp tiếp nhận |
| **Happens-before** | Quan hệ được suy ra từ program order, synchronization edges và tính bắc cầu | Khởi tạo trong A HB lần đọc sau khi B nhận đồng bộ |

### Ví dụ dùng mutex

~~~text
Thread A:
    lock(mutex)
    shared_data = 42
    unlock(mutex)

Thread B:
    lock(mutex)
    value = shared_data
    unlock(mutex)
~~~

Khi Thread B lấy được cùng mutex sau lần unlock tương ứng của Thread A theo hợp đồng mutex, thao tác unlock và lock tạo quan hệ đồng bộ. Kết hợp với program order:

- Ghi shared_data xảy ra trước unlock trong Thread A.
- Unlock đồng bộ với lần lock tương ứng của Thread B.
- Lần lock xảy ra trước thao tác đọc trong Thread B.

Do tính bắc cầu, thao tác ghi shared_data happens-before thao tác đọc. Bên đọc được bảo đảm thấy trạng thái được công bố qua mutex, miễn là dữ liệu không bị thay đổi đồng thời trái quy tắc.

### Tính bắc cầu là điểm quan trọng

Giả sử:

~~~text
Thread A: khởi tạo cấu hình -> unlock(M1)
Thread B: lock(M1) -> cập nhật trạng thái -> unlock(M2)
Thread C: lock(M2) -> đọc cấu hình và trạng thái
~~~

Nếu các lần lock/unlock tạo đúng quan hệ đồng bộ theo mô hình, thông tin có thể được truyền qua Thread B tới Thread C. C không cần trực tiếp đồng bộ với A; quan hệ HB được suy ra qua chuỗi.

## 5. Visibility, ordering và atomicity là ba vấn đề khác nhau

Các từ này thường được dùng chung, nhưng chúng trả lời những câu hỏi riêng:

| Thuộc tính | Câu hỏi | Cơ chế thường liên quan |
| --- | --- | --- |
| **Visibility** | Luồng khác có quan sát được cập nhật không? | Synchronization, release/acquire, lock |
| **Ordering** | Những thao tác nào được bảo đảm có thứ tự trước/sau? | Happens-before, memory order, barrier |
| **Atomicity** | Một thao tác có được quan sát như một đơn vị không bị chia nhỏ theo hợp đồng không? | Atomic operation, lock hoặc primitive tương ứng |

Một phép ghi có thể atomic nhưng không công bố các phép ghi khác trước nó. Ngược lại, một cơ chế đồng bộ có thể bảo đảm ordering và visibility cho dữ liệu được bảo vệ, nhưng không biến mọi phép toán phức tạp thành atomic nếu chúng nằm ngoài vùng bảo vệ.

Ví dụ, một cờ atomic có thể được cập nhật nguyên tử, nhưng nếu dùng memory order quá yếu hoặc không có giao thức phù hợp, nó chưa chắc công bố đúng dữ liệu khác. **Atomic flag không tự động làm toàn bộ cấu trúc dữ liệu atomic.**

## 6. Safe publication — công bố dữ liệu an toàn

**Safe publication** là cách đưa một đối tượng hoặc cấu trúc dữ liệu từ bên tạo sang bên dùng sao cho bên nhận quan sát được trạng thái đã khởi tạo theo đúng hợp đồng bộ nhớ.

Quy trình khái niệm:

1. Một luồng tạo đối tượng.
2. Luồng đó khởi tạo đầy đủ các trường và bất biến cần thiết.
3. Luồng đó công bố tham chiếu qua một cơ chế đồng bộ phù hợp.
4. Luồng nhận quan sát tham chiếu bằng thao tác tương ứng với cơ chế công bố.
5. Luồng nhận chỉ sử dụng đối tượng sau khi quan hệ ordering/visibility đã được thiết lập.

~~~mermaid
sequenceDiagram
    participant A as Thread A - publisher
    participant S as Cơ chế đồng bộ
    participant B as Thread B - consumer
    A->>A: Cấp phát và khởi tạo object
    A->>S: Công bố tham chiếu bằng release/unlock
    S-->>B: Acquire/lock nhận công bố
    B->>B: Đọc tham chiếu và các trường đã khởi tạo
~~~

Điểm cốt yếu là cơ chế công bố và tiếp nhận phải tạo ra quan hệ đồng bộ theo mô hình bộ nhớ đang dùng. Chỉ lưu tham chiếu vào một biến chia sẻ không đủ.

### Ví dụ công bố an toàn bằng mutex

~~~text
Publisher:
    object = tạo_object()
    object.field_a = 10
    object.field_b = 20

    lock(publication_mutex)
    shared_reference = object
    unlock(publication_mutex)

Consumer:
    lock(publication_mutex)
    local = shared_reference
    unlock(publication_mutex)

    nếu local khác null:
        dùng(local.field_a, local.field_b)
~~~

Mutex bảo vệ thao tác công bố và đọc tham chiếu. Việc khởi tạo object diễn ra trước unlock trong cùng luồng; consumer lấy lock phù hợp trước khi sử dụng tham chiếu. Nếu object còn bị sửa sau khi công bố, những lần sửa đó cũng cần giao thức đồng bộ riêng.

## 7. Release/acquire: công bố qua thao tác atomic

Một số mô hình bộ nhớ cung cấp **release** và **acquire** cho thao tác atomic:

- **Release operation:** công bố các thao tác trước nó theo quy tắc memory model.
- **Acquire operation:** khi quan sát giá trị được công bố bởi release operation (hoặc quan hệ tương ứng được mô hình định nghĩa), nó thiết lập thứ tự để các thao tác sau acquire có thể thấy các hiệu ứng đã được release công bố.

Ví dụ khái niệm:

~~~text
Publisher:
    data = 42
    atomic_store(ready, true, release)

Consumer:
    nếu atomic_load(ready, acquire) == true:
        value = data
~~~

Nếu thao tác acquire đọc giá trị được công bố bởi release store theo đúng quan hệ của mô hình, việc ghi data trước release happens-before lần đọc data sau acquire. Bên nhận có thể sử dụng dữ liệu đã được công bố.

**Không phải bất kỳ acquire load nào cũng tự đồng bộ với bất kỳ release store nào.** Cần có quan hệ đọc/ghi hoặc release sequence đúng theo mô hình cụ thể. Nếu acquire đọc giá trị cũ, điều kiện đồng bộ có thể không được thỏa mãn.

### Release/acquire không thay thế mọi atomic operation

Release/acquire tạo ordering và visibility qua một giao thức. Nó không tự:

- Bảo vệ nhiều writer cùng cập nhật một cấu trúc phức tạp.
- Ngăn hai thread ghi đè cùng dữ liệu nếu không có quy tắc loại trừ.
- Biến các trường không atomic thành an toàn khi vẫn có data race.
- Đảm bảo object không bị giải phóng trong khi consumer đang dùng.
- Đảm bảo dữ liệu được lưu xuống đĩa hoặc thiết bị.

Để bảo đảm lifetime, cần ownership/reference hoặc cơ chế thu hồi an toàn; để bảo vệ cập nhật đồng thời, có thể cần mutex, atomic protocol hoặc message passing.

## 8. Thread start, join và các điểm đồng bộ vòng đời

Một số sự kiện vòng đời thread có thể tạo quan hệ đồng bộ:

- Các thao tác khởi tạo trước khi tạo/start thread có thể được công bố cho thread mới theo hợp đồng của API.
- Khi một thread kết thúc và thread khác join/wait thành công, các thao tác trước khi thread kết thúc có thể được quan sát sau điểm join theo hợp đồng nền tảng.

Ví dụ:

~~~text
Main thread:
    config = load_and_initialize()
    start(worker)
    join(worker)
    đọc_kết_quả_worker()

Worker:
    đọc(config)
    result = process(config)
~~~

Thread mới không nên tự suy luận rằng mọi dữ liệu toàn cục đều an toàn; quan hệ đồng bộ xuất phát từ cách thread được tạo và dữ liệu được chia sẻ theo API. Tương tự, join giúp main thread đợi worker hoàn tất và quan sát kết quả theo hợp đồng đồng bộ.

Không được truy cập kết quả trước khi worker hoàn tất nếu dữ liệu được worker ghi mà chưa có cơ chế đồng bộ khác.

## 9. Message passing và queue

Thay vì chia sẻ một cấu trúc mutable giữa nhiều luồng, chương trình có thể gửi thông điệp qua queue hoặc channel:

~~~mermaid
flowchart LR
    A["Producer thread"] -->|"gửi message"| Q["Queue / channel"]
    Q -->|"nhận message"| B["Consumer thread"]
    B --> C["Xử lý dữ liệu"]
~~~

Một queue/channel được triển khai đúng có thể cung cấp đồng bộ ở điểm gửi và nhận. Dữ liệu được truyền có thể là:

- Bản sao độc lập.
- Handle có ownership được chuyển giao.
- Tham chiếu tới dữ liệu immutable.
- Buffer từ pool với giao thức mượn/trả rõ ràng.

Message passing thường giảm nhu cầu chia sẻ mutable state, nhưng không xóa mọi vấn đề lifetime. Nếu message chỉ chứa pointer tới buffer mà producer giải phóng quá sớm, consumer vẫn gặp use-after-free. Cần xác định message truyền bản sao hay chuyển quyền sở hữu.

## 10. Data race và hành vi không được bảo đảm

**Data race** thường chỉ tình huống nhiều luồng truy cập cùng vị trí nhớ, có ít nhất một thao tác ghi, và không có quan hệ đồng bộ cần thiết giữa các thao tác đó. Định nghĩa pháp lý chính xác tùy memory model của ngôn ngữ/runtime.

Ví dụ:

~~~text
Thread A: shared_counter = shared_counter + 1
Thread B: shared_counter = shared_counter + 1
~~~

Phép tăng gồm đọc, tính toán và ghi; nếu không atomic hoặc khóa, hai luồng có thể ghi đè kết quả của nhau. Đây là lost update. Trong một số memory model như C/C++, data race trên biến không atomic có thể dẫn tới undefined behavior; mô hình khác có thể quy định hành vi khác nhưng vẫn không bảo đảm kết quả mong muốn.

### Data race khác race condition

- **Data race** là khái niệm kỹ thuật về truy cập bộ nhớ không được đồng bộ theo định nghĩa của memory model.
- **Race condition** là lỗi logic khi kết quả phụ thuộc vào thứ tự hoặc thời điểm các sự kiện đồng thời.

Một chương trình có thể tránh data race nhưng vẫn có race condition logic, ví dụ hai task hợp lệ cùng cập nhật trạng thái theo thứ tự không mong muốn. Ngược lại, một data race thường là dấu hiệu nghiêm trọng cần xử lý ngay.

## 11. Reordering: compiler và CPU có thể thay đổi thứ tự quan sát

Khi tối ưu, compiler có thể di chuyển thao tác nếu điều đó không vi phạm hành vi được bảo đảm trong mô hình của chương trình. CPU cũng có thể thực hiện load/store theo cách cho phép nhiều thao tác chồng lấp hoặc được quan sát khác thứ tự, miễn tuân theo kiến trúc và memory ordering.

Ví dụ minh họa:

~~~text
Thread A:                    Thread B:
    x = 1                        r1 = y
    y = 1                        r2 = x
~~~

Nếu không có đồng bộ và các biến được truy cập theo cách cho phép reordering, một số mô hình yếu có thể cho phép Thread B quan sát r1 = 1 nhưng r2 = 0, dù mã nguồn Thread A ghi x trước y. Khả năng cụ thể phụ thuộc mô hình bộ nhớ, atomicity và cách truy cập.

### Cache coherence không thay thế memory ordering

Nhiều CPU có cơ chế cache coherence để điều phối các bản sao cache của cùng một vị trí nhớ. Nhưng coherence của từng vị trí không tự bảo đảm thứ tự quan sát giữa **nhiều vị trí nhớ khác nhau**.

Vì vậy:

- “CPU có cache coherence” không có nghĩa mọi phép ghi đều tự động được công bố đúng thứ tự.
- “Đã ghi một cờ” không có nghĩa mọi dữ liệu khác được ghi trước đó tự động hiển thị theo ý muốn.
- Compiler cũng có thể tối ưu thứ tự; chỉ dựa vào giả định phần cứng là không đủ.

Mô hình bộ nhớ và primitive đồng bộ là hợp đồng chung giữa compiler, runtime và phần cứng.

## 12. Memory barrier và fence

**Memory barrier/fence** là cơ chế giới hạn cách các thao tác bộ nhớ có thể được sắp xếp hoặc quan sát qua một điểm trong chương trình.

Một fence có thể:

- Ngăn một số thao tác load/store bị di chuyển qua ranh giới fence theo quy tắc của memory model.
- Phối hợp với atomic operation để thiết lập quan hệ ordering.
- Được runtime/compiler ánh xạ thành lệnh phần cứng hoặc cơ chế khác.

Fence không phải phép “flush toàn bộ cache” theo nghĩa đơn giản, và không tự tạo mọi quan hệ đồng bộ nếu không có giao thức tương ứng. Một memory barrier cũng không thay thế lock khi cần loại trừ tương hỗ hoặc bảo vệ một invariant gồm nhiều trường.

### Nên dùng primitive cấp cao khi có thể

Mutex, semaphore, condition variable, channel hoặc API atomic chuẩn thường diễn đạt ý định rõ hơn việc tự đặt fence. Tự thiết kế memory ordering mức thấp dễ tạo lỗi khó tái hiện và phụ thuộc nền tảng.

## 13. Vì sao volatile thường không đủ?

Từ khóa hoặc thuộc tính volatile có ý nghĩa khác nhau giữa các ngôn ngữ, compiler và API:

- Trong một số môi trường, nó yêu cầu compiler thực hiện các lần truy cập quan sát được theo quy tắc riêng.
- Trong các môi trường khác, nó có thể liên quan đến MMIO hoặc truy cập thiết bị.
- Một số ngôn ngữ có semantics volatile liên quan đến thứ tự/visibility nhất định, nhưng vẫn khác atomic và lock.

Do đó, **không được giả định volatile là primitive đồng bộ đa luồng phổ quát**. Nó không tự bảo đảm một thao tác read-modify-write là atomic, không nhất thiết thiết lập quan hệ happens-before đầy đủ, và không tự bảo vệ cấu trúc gồm nhiều trường.

Khi cần công bố dữ liệu giữa thread, hãy dùng primitive đồng bộ được memory model của nền tảng định nghĩa: mutex, atomic release/acquire, channel hoặc cơ chế tương ứng. Chỉ dùng volatile theo đúng mục đích và hợp đồng cụ thể của nền tảng.

## 14. Công bố đối tượng immutable

Đối tượng **immutable** không thay đổi trạng thái quan sát được sau khi hoàn tất khởi tạo. Điều này giảm đáng kể nhu cầu đồng bộ cho các lần đọc sau, vì không có writer cạnh tranh.

Nhưng immutable **không tự giải quyết việc công bố ban đầu**. Bên nhận vẫn phải có cách quan sát tham chiếu và các trường đã khởi tạo theo đúng memory model.

Quy trình phù hợp:

1. Tạo đối tượng chưa chia sẻ ra ngoài.
2. Thiết lập tất cả trường và bất biến.
3. Công bố qua cơ chế có quan hệ đồng bộ.
4. Sau khi công bố, không sửa trạng thái bất biến.
5. Quản lý lifetime để đối tượng còn tồn tại trong mọi lần đọc.

Nếu một trường được sửa sau khi công bố, đối tượng không còn immutable theo nghĩa đó; cần đồng bộ cho trường thay đổi hoặc thay toàn bộ object bằng phiên bản mới theo giao thức an toàn.

## 15. Mẫu double-checked locking và các rủi ro

Một mẫu thường gặp là chỉ khởi tạo singleton khi cần, rồi kiểm tra một cờ trước và sau khi lấy khóa. Mẫu này có thể sai nếu việc công bố tham chiếu không có ordering phù hợp.

Ví dụ ý tưởng không an toàn:

~~~text
if instance == null:
    lock(mutex)
    if instance == null:
        instance = create_and_initialize()
    unlock(mutex)
return instance
~~~

Nếu lần đọc ngoài khóa không atomic hoặc không có quy tắc acquire/visibility phù hợp, một thread có thể quan sát trạng thái công bố không đúng theo memory model của nền tảng. Trong một số triển khai, nó có thể thấy tham chiếu trước khi mọi trường được khởi tạo được quan sát đúng.

Cách triển khai an toàn tùy nền tảng:

- Dùng cơ chế khởi tạo một lần (once/lazy initialization) do runtime cung cấp.
- Dùng atomic reference với release/acquire đúng quy tắc và đồng bộ các lần ghi.
- Dùng khóa cho cả đường đọc nếu cần đơn giản và đúng.
- Dùng static/module initialization nếu nền tảng bảo đảm thứ tự và thread-safety.

Không sao chép mẫu double-checked locking từ một ngôn ngữ sang ngôn ngữ khác mà không kiểm tra semantics của atomic, volatile và initialization.

## 16. Lifetime và safe publication phải đi cùng nhau

Một tham chiếu được công bố an toàn vẫn có thể trỏ tới đối tượng bị giải phóng quá sớm. Vì thế cần giải quyết đồng thời:

- **Publication safety:** bên nhận thấy trạng thái đã khởi tạo.
- **Lifetime safety:** đối tượng vẫn tồn tại trong suốt thời gian bên nhận sử dụng.
- **Mutation safety:** các thay đổi sau công bố được đồng bộ.

~~~mermaid
flowchart TD
    A["Tạo và khởi tạo object"] --> B["Công bố an toàn"]
    B --> C["Consumer nhận tham chiếu"]
    C --> D["Giữ lifetime trong khi sử dụng"]
    D --> E["Đồng bộ nếu có cập nhật"]
    E --> F["Tất cả consumer ngừng sử dụng"]
    F --> G["Owner thu hồi object"]
~~~

Một số cơ chế quản lý lifetime: ownership chuyển giao, reference counting, lock trong lúc truy cập, join task, epoch-based reclamation hoặc hazard pointer. Chọn cơ chế phù hợp với mô hình chia sẻ và yêu cầu độ trễ.

## 17. Ranh giới giữa thread, process và thiết bị

Happens-before thường được giới thiệu qua các luồng trong cùng process, nhưng không nên mặc định mọi cơ chế đồng bộ có cùng phạm vi:

- Mutex/atomic trong bộ nhớ process thường điều phối các thread thuộc phạm vi mà API hỗ trợ.
- Shared memory giữa process cần primitive liên tiến trình hoặc giao thức IPC được thiết kế cho nhiều process.
- Queue/network message có thể tạo thứ tự ở mức giao thức, nhưng không tự động có cùng semantics với memory barrier trong một process.
- GPU/DSP/accelerator có memory model, command queue và fence riêng; cần đồng bộ giữa host và device theo API của thiết bị.

Một thao tác ghi vào shared memory và một thao tác đọc ở process khác chỉ tạo quan hệ đồng bộ khi giao thức và primitive liên tiến trình quy định điều đó. Không thể chỉ dựa vào việc hai process cùng map một tệp hoặc cùng nhìn thấy một vùng vật lý.

## 18. Cách phân tích một lỗi visibility

Khi một thread đọc giá trị cũ hoặc thấy đối tượng chưa hoàn chỉnh, hãy kiểm tra:

1. Dữ liệu được ghi ở thread nào và được đọc ở thread nào?
2. Có program order nào bảo đảm việc khởi tạo xảy ra trước thao tác công bố không?
3. Primitive công bố/nhận là gì: unlock/lock, release/acquire, queue send/receive, start/join hay API khác?
4. Hai thao tác có thực sự tạo synchronizes-with theo memory model không?
5. Có đường HB bắc cầu từ mọi lần khởi tạo liên quan tới lần đọc không?
6. Có data race hoặc non-atomic access nào còn tồn tại không?
7. Đối tượng có còn sống trong suốt thời gian đọc không?
8. Dữ liệu có bị sửa tiếp sau khi công bố mà không đồng bộ không?
9. Có nhầm lẫn giữa memory visibility và durability xuống đĩa/thiết bị không?

### Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Thread B thấy cờ mới nhưng trường dữ liệu cũ | Thiếu quan hệ release/acquire hoặc lock | Kiểm tra synchronization edge và HB từ khởi tạo tới đọc |
| Bộ đếm bị mất lần tăng | Read-modify-write không atomic/không khóa | Dùng atomic increment hoặc mutex |
| Đối tượng đôi khi ở trạng thái khởi tạo dở | Công bố tham chiếu quá sớm hoặc thiếu ordering | Công bố sau initialization bằng primitive đúng |
| Lỗi chỉ xuất hiện trên CPU khác/kiến trúc khác | Giả định memory ordering quá mạnh | Kiểm tra memory model và chạy trên kiến trúc yếu hơn |
| Dữ liệu đọc đúng nhưng object đã bị thu hồi | Lifetime không được giữ | Ownership/reference/epoch/join |
| Mỗi field có giá trị hợp lệ riêng nhưng tổ hợp không nhất quán | Snapshot không nguyên tử hoặc cập nhật nhiều field thiếu giao thức | Lock, immutable snapshot hoặc versioned protocol |
| Log cho thấy thứ tự khác dự kiến | Log không phải bằng chứng đầy đủ về HB; buffering và timestamp có thể gây nhiễu | Phân tích primitive và quan hệ bộ nhớ, không chỉ dựa log |

## 19. Các nguyên tắc thực hành

1. **Công bố sau khi khởi tạo:** không để bên khác quan sát object khi invariant còn dang dở.
2. **Tạo quan hệ đồng bộ rõ ràng:** dùng mutex, release/acquire, channel hoặc primitive được tài liệu nền tảng bảo đảm.
3. **Suy luận bằng HB:** nối program order với synchronization edges rồi dùng tính bắc cầu.
4. **Phân biệt visibility, ordering và atomicity:** một cờ atomic không bảo vệ toàn bộ cấu trúc.
5. **Giữ lifetime:** tham chiếu được công bố an toàn vẫn cần owner giữ đối tượng sống.
6. **Đồng bộ mọi mutation:** safe publication ban đầu không tự làm các lần cập nhật sau an toàn.
7. **Tránh tự viết fence nếu không cần:** ưu tiên primitive cấp cao có hợp đồng rõ.
8. **Không dựa vào volatile chung chung:** kiểm tra semantics chính xác của runtime/ngôn ngữ/thiết bị.
9. **Đừng suy từ một lần chạy:** race và reordering có thể hiếm xuất hiện; dùng stress test, sanitizer hoặc công cụ phân tích phù hợp.
10. **Tách process/device boundary:** dùng IPC hoặc API đồng bộ riêng thay vì áp dụng máy móc mô hình thread trong một process.

## 20. Bài tập tự kiểm tra

**Câu 1.** Happens-before có nghĩa là hai thao tác luôn xảy ra tuần tự theo thời gian vật lý trên CPU không?

**Gợi ý trả lời:** Không. Đây là quan hệ thứ tự logic được memory model định nghĩa; nó ràng buộc hành vi quan sát và ordering chứ không phải đồng hồ thời gian.

**Câu 2.** Nếu Thread A ghi dữ liệu rồi ghi cờ ready = true, Thread B đọc ready == true, B có chắc thấy dữ liệu mới không?

**Gợi ý trả lời:** Chỉ khi việc công bố và quan sát cờ tạo ra quan hệ đồng bộ phù hợp, chẳng hạn release/acquire đúng cặp hoặc mutex. Chỉ dùng biến thường không đủ.

**Câu 3.** Nếu A happens-before B và B happens-before C, quan hệ nào được suy ra?

**Gợi ý trả lời:** A happens-before C theo tính bắc cầu.

**Câu 4.** Một atomic store có luôn công bố mọi dữ liệu được ghi trước nó không?

**Gợi ý trả lời:** Không. Cần memory order phù hợp như release và một thao tác acquire quan sát giá trị được công bố theo quy tắc mô hình.

**Câu 5.** Mutex có thể giúp công bố dữ liệu như thế nào?

**Gợi ý trả lời:** Thread ghi dữ liệu rồi unlock; thread khác lock cùng mutex theo quan hệ đồng bộ rồi đọc. Program order, synchronizes-with và transitivity tạo HB từ ghi tới đọc.

**Câu 6.** Data race và race condition có giống nhau không?

**Gợi ý trả lời:** Không. Data race là truy cập bộ nhớ xung đột thiếu đồng bộ theo định nghĩa memory model; race condition là lỗi logic do kết quả phụ thuộc thứ tự/thời điểm sự kiện.

**Câu 7.** Đối tượng immutable có cần safe publication không?

**Gợi ý trả lời:** Có. Immutable giảm nhu cầu đồng bộ cho các lần đọc sau, nhưng lần công bố ban đầu vẫn phải bảo đảm bên nhận thấy trạng thái đã khởi tạo.

**Câu 8.** Shared memory giữa hai process tự tạo happens-before như mutex giữa hai thread không?

**Gợi ý trả lời:** Không. Cần primitive liên tiến trình hoặc giao thức IPC được nền tảng hỗ trợ để tạo ordering và visibility.

**Câu 9.** Vì sao safe publication chưa đủ để bảo đảm sử dụng an toàn?

**Gợi ý trả lời:** Đối tượng còn phải sống trong toàn bộ thời gian sử dụng, và mọi thay đổi sau công bố phải được đồng bộ. Publication, lifetime và mutation safety là các vấn đề riêng.

## 21. Ghi nhớ

**Happens-before** là quan hệ thứ tự bộ phận được suy ra từ program order, các cạnh đồng bộ và tính bắc cầu. Nó giúp xác định khi nào thao tác khởi tạo/cập nhật được công bố để luồng khác quan sát theo đúng memory model. Mutex, release/acquire, thread start/join và message passing có thể tạo các cạnh đồng bộ khi được sử dụng đúng hợp đồng.

**Safe publication** yêu cầu khởi tạo hoàn tất trước khi công bố bằng cơ chế đồng bộ phù hợp; bên nhận phải quan sát tham chiếu qua cơ chế tương ứng. Sau đó vẫn cần quản lý lifetime và đồng bộ mọi thay đổi tiếp theo. Đừng nhầm atomicity với visibility, cache coherence với memory ordering, hoặc một lần chạy thành bằng chứng rằng chương trình không có data race.
