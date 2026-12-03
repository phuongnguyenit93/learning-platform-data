# Race condition và kết quả phụ thuộc vào thứ tự thực thi

Khi nhiều luồng, tiến trình hoặc tác vụ cùng tiến triển, các thao tác của chúng có thể xen kẽ theo nhiều cách. Nếu kết quả quan sát được thay đổi theo thứ tự xen kẽ đó, hệ thống có thể gặp **race condition**. Một bộ đếm có thể bị mất lượt tăng; hai request có thể cùng tạo một bản ghi; một thành phần có thể đóng tài nguyên đúng lúc thành phần khác vẫn đang dùng; hoặc một thao tác kiểm tra quyền có thể trở nên lỗi thời trước khi hành động thực sự diễn ra.

Race condition không chỉ là vấn đề của một ngôn ngữ hay một loại CPU. Nó xuất hiện ở mọi nơi có nhiều hoạt động cùng tương tác với trạng thái chung: trong một tiến trình đa luồng, giữa các tiến trình, trong event loop có callback bất đồng bộ, giữa service qua mạng hoặc giữa phần mềm và thiết bị.

Bài học thuộc chương **Đồng thời và song song** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là hiểu cách thứ tự thực thi ảnh hưởng kết quả, phân biệt race condition với data race, và lựa chọn cách phối hợp phù hợp với hợp đồng của hệ thống.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích race condition và vì sao thứ tự xen kẽ có thể làm thay đổi kết quả.
2. Phân biệt concurrency, parallelism, race condition và data race.
3. Mô tả interleaving của thao tác đọc, tính toán, ghi và các hành động kiểm tra rồi sử dụng.
4. Nhận diện lost update, check-then-act, TOCTOU, double processing và use-after-close.
5. Giải thích vai trò của atomicity, visibility, ordering và quan hệ happens-before.
6. Chọn mutex, atomic operation, message passing, transaction hoặc cơ chế khác để bảo vệ bất biến.
7. Phân tích race trong một tiến trình và race giữa nhiều tiến trình/dịch vụ.
8. Thiết kế kiểm thử và quan sát để phát hiện lỗi phụ thuộc timing hoặc thứ tự.
9. Đánh giá giới hạn của việc chỉ tăng số lần chạy thử hoặc chỉ dùng atomic cho một biến.

## 1. Race condition là gì?

**Race condition** là tình huống kết quả hoặc hành vi của hệ thống phụ thuộc vào thứ tự, thời điểm hoặc cách xen kẽ của các hoạt động có thể diễn ra đồng thời. Một race thường xuất hiện khi nhiều hoạt động cùng đọc, thay đổi hoặc quyết định dựa trên một trạng thái chung mà không có giao thức phối hợp đủ mạnh.

Từ “race” gợi ý các hoạt động đang cạnh tranh để tác động tới trạng thái hoặc giành quyền thực hiện trước. Tuy nhiên, race condition không nhất thiết có nghĩa hai lệnh chạy đúng cùng một thời điểm trên hai lõi CPU. Chỉ cần các bước của hai hoạt động có thể xen kẽ theo những thứ tự khác nhau và tạo ra kết quả khác nhau là đã có thể xảy ra race.

### 1.1. Ví dụ bộ đếm

Giả sử hai tác vụ cùng tăng bộ đếm từ 10 lên 11. Ở mức ý tưởng, thao tác tăng có thể gồm ba bước: đọc giá trị, tính giá trị mới và ghi lại.

```text
Giá trị ban đầu: counter = 10

Tác vụ A: đọc counter -> 10
Tác vụ B: đọc counter -> 10
Tác vụ A: tính 10 + 1 -> 11
Tác vụ B: tính 10 + 1 -> 11
Tác vụ A: ghi counter = 11
Tác vụ B: ghi counter = 11

Giá trị cuối: 11
Kết quả mong đợi nếu cả hai lượt tăng được ghi nhận: 12
```

Cả hai tác vụ đều đã thực hiện phép tăng, nhưng một cập nhật bị ghi đè. Đây là **lost update** (mất cập nhật), một dạng race condition phổ biến.

### 1.2. Không cần chạy song song mới có race

Trên một CPU đơn lõi, scheduler có thể tạm dừng tác vụ A sau khi A đọc dữ liệu, chạy B, rồi quay lại A. Thứ tự này vẫn tạo ra interleaving gây lỗi.

Trên nhiều lõi, các thao tác có thể thực sự diễn ra song song, nhưng vấn đề cốt lõi vẫn là quan hệ giữa các thao tác và trạng thái chung.

### 1.3. Kết quả phụ thuộc thứ tự

```mermaid
sequenceDiagram
    participant A as Tác vụ A
    participant S as Trạng thái chung
    participant B as Tác vụ B
    A->>S: Đọc giá trị 10
    B->>S: Đọc giá trị 10
    A->>S: Ghi giá trị 11
    B->>S: Ghi giá trị 11
    Note over S: Một cập nhật bị ghi đè
```

Sơ đồ là một thứ tự xen kẽ có thể xảy ra. Nếu B chỉ bắt đầu sau khi A đã ghi xong, kết quả có thể là 12. Hai lịch chạy khác nhau tạo ra kết quả khác nhau dù đầu vào ban đầu giống nhau.

## 2. Concurrency, parallelism và race condition

Ba khái niệm có liên quan nhưng không đồng nghĩa.

- **Concurrency (đồng thời):** nhiều hoạt động có thời gian thực thi chồng lấn; hệ thống điều phối tiến triển của chúng, có thể xen kẽ trên một lõi hoặc chạy trên nhiều lõi.
- **Parallelism (song song):** nhiều hoạt động thực sự được thực thi cùng lúc trên các tài nguyên xử lý khác nhau.
- **Race condition:** kết quả hoặc hành vi phụ thuộc thứ tự/thời điểm tương tác giữa các hoạt động.
- **Data race:** một loại truy cập bộ nhớ đồng thời vi phạm quy tắc đồng bộ của memory model.

| Khái niệm | Câu hỏi trọng tâm | Có thể xảy ra trên một lõi? |
| --- | --- | --- |
| Concurrency | Các hoạt động có thể tiến triển xen kẽ ra sao? | Có. |
| Parallelism | Các hoạt động có chạy cùng lúc trên nhiều đơn vị xử lý không? | Không, theo nghĩa thực thi vật lý cùng lúc. |
| Race condition | Thứ tự tương tác có làm thay đổi kết quả không? | Có. |
| Data race | Có truy cập bộ nhớ xung đột mà thiếu quan hệ đồng bộ được công nhận không? | Có, nếu các hoạt động được xen kẽ và memory model xem là xung đột. |

Một chương trình chạy trên nhiều lõi không nhất thiết có race nếu trạng thái được phân vùng hoặc đồng bộ đúng. Một chương trình chỉ có một lõi vẫn có thể có race nếu các callback, tín hiệu, interrupt hoặc tác vụ được xen kẽ.

## 3. Race condition và data race khác nhau thế nào?

Hai thuật ngữ thường được dùng thay thế nhau trong hội thoại, nhưng chúng không hoàn toàn giống nhau.

### 3.1. Race condition là khái niệm rộng

Race condition mô tả lỗi ở cấp hành vi hoặc kết quả. Nó có thể liên quan đến:
- Bộ nhớ dùng chung.
- Thứ tự thao tác trên tệp hoặc tài nguyên.
- Nhiều request cập nhật cùng một bản ghi.
- Trạng thái xác thực và quyền truy cập.
- Trình tự sự kiện trong giao thức.
- Tác vụ bất đồng bộ và callback.
- Nhiều service cùng xử lý một công việc.

Không phải mọi race condition đều là data race theo nghĩa memory model.

### 3.2. Data race là trường hợp cụ thể

Data race thường được dùng cho tình huống:
1. Hai hoặc nhiều luồng truy cập cùng một vị trí bộ nhớ.
2. Có ít nhất một truy cập ghi.
3. Các truy cập không được phối hợp bằng cơ chế đồng bộ mà memory model công nhận.

Quy tắc chính xác tùy nền tảng. Trong một số mô hình, data race làm hành vi chương trình không được xác định hoặc không còn được bảo đảm. Trong mô hình khác, quy tắc về truy cập không đồng bộ được định nghĩa riêng. Vì vậy, cần dựa vào hợp đồng của runtime, API và memory model cụ thể.

### 3.3. Race condition không nhất thiết có data race

Ví dụ hai request cùng kiểm tra một tài khoản còn đủ hạn mức rồi cùng gửi lệnh trừ tiền. Các thao tác đọc/ghi cơ sở dữ liệu có thể đều được hệ thống database xử lý hợp lệ, nhưng nếu quy trình kiểm tra và cập nhật không nằm trong một transaction hoặc thao tác nguyên tử, cả hai request có thể cùng vượt qua kiểm tra.

Đây là race condition ở cấp nghiệp vụ, dù ứng dụng không nhất thiết có data race trên RAM.

### 3.4. Data race có thể gây nhiều kết quả bất thường

Nếu một chương trình truy cập bộ nhớ không đồng bộ trái với memory model, compiler hoặc CPU có thể áp dụng những tối ưu và thứ tự mà chương trình không thể dựa vào. Hành vi lỗi không chỉ là “một phép ghi bị mất”; nó có thể gồm giá trị cũ, trạng thái không nhất quán hoặc hành vi không được đặc tả.

Không nên chỉ dựa vào việc chạy thử thấy kết quả có vẻ đúng để kết luận không có data race.

## 4. Các kiểu race condition thường gặp

### 4.1. Lost update

Hai hoạt động cùng đọc một giá trị cũ, tự tính kết quả và ghi lại. Cập nhật sau có thể ghi đè cập nhật trước.

Ví dụ:
- Hai worker cùng tăng số lượng tồn kho.
- Hai request cùng cập nhật số dư dựa trên snapshot cũ.
- Hai tác vụ cùng ghi lại cấu hình từ bản đã đọc trước đó.

### 4.2. Check-then-act

Một hoạt động kiểm tra điều kiện rồi mới thực hiện hành động. Trạng thái có thể thay đổi giữa hai bước.

```text
if resource_is_available():
    use_resource()
```

Nếu một tác vụ khác lấy tài nguyên sau bước kiểm tra nhưng trước khi use_resource chạy, điều kiện không còn đúng. Cần một thao tác kiểm tra-và-chiếm quyền nguyên tử hoặc một khóa bao phủ cả hai bước.

### 4.3. TOCTOU

**TOCTOU** (*time-of-check to time-of-use*) là dạng check-then-act trong đó trạng thái hoặc đối tượng được kiểm tra có thể thay đổi trước lúc sử dụng.

Ví dụ:
- Kiểm tra một đường dẫn tệp có an toàn, sau đó mở lại đường dẫn; đối tượng ở đường dẫn có thể đã bị thay thế.
- Kiểm tra quyền truy cập, rồi thực hiện thao tác sau khi quyền hoặc đối tượng đích đã thay đổi.
- Kiểm tra phiên bản bản ghi rồi ghi đè bằng dữ liệu cũ.

Cách giảm rủi ro là gắn kiểm tra và hành động vào cùng một thao tác có tính nguyên tử hoặc dùng handle/định danh ổn định tới đúng đối tượng đã kiểm tra. Cách triển khai cụ thể phụ thuộc API và hệ thống.

### 4.4. Double processing

Hai worker cùng nhận hoặc cùng cho rằng mình sở hữu một công việc, dẫn tới xử lý hai lần.

Ví dụ:
- Hai consumer cùng lấy một job do cơ chế claim không nguyên tử.
- Một message được gửi lại sau timeout dù worker đầu đã xử lý.
- Một retry xảy ra khi phản hồi bị mất nhưng thao tác ban đầu đã thành công.

Trong hệ thống phân tán, không thể luôn suy ra “không nhận được phản hồi” nghĩa là “thao tác chưa xảy ra”. Cần idempotency key, claim có lease, deduplication hoặc transaction phù hợp.

### 4.5. Race khi đóng và sử dụng tài nguyên

Một luồng đóng file, socket hoặc object trong lúc luồng khác đang đọc/ghi. Tác vụ đang dùng có thể thất bại hoặc vô tình thao tác lên một handle đã được tái sử dụng cho đối tượng khác.

Cần một giao thức ownership và shutdown: ngăn thao tác mới, chờ borrower hiện tại kết thúc, rồi mới đóng tài nguyên.

### 4.6. Publication race

Một tác vụ công bố tham chiếu tới đối tượng trước khi khởi tạo đầy đủ. Tác vụ khác nhìn thấy tham chiếu và đọc trạng thái chưa hoàn chỉnh.

Ví dụ, một registry nhận object mới trước khi các trường bắt buộc được thiết lập. Consumer tra registry có thể nhận object ở trạng thái dở dang.

Giải pháp là khởi tạo hoàn chỉnh trước khi công bố và dùng cơ chế đồng bộ bảo đảm visibility theo memory model.

### 4.7. Bảng tổng hợp

| Dạng race | Tình huống | Hậu quả thường gặp |
| --- | --- | --- |
| Lost update | Ghi đè cập nhật dựa trên dữ liệu cũ. | Mất thay đổi. |
| Check-then-act | Điều kiện thay đổi giữa kiểm tra và hành động. | Dùng tài nguyên không còn khả dụng hoặc không còn quyền. |
| TOCTOU | Đối tượng/trạng thái bị thay đổi sau kiểm tra. | Thao tác sai đối tượng hoặc sai trạng thái. |
| Double processing | Hai worker cùng xử lý một công việc. | Giao dịch/lệnh bị thực hiện lặp. |
| Close/use race | Đóng tài nguyên trong lúc còn người dùng. | Lỗi I/O, handle sai hoặc trạng thái không nhất quán. |
| Publication race | Tham chiếu được công bố trước khi khởi tạo xong. | Consumer đọc trạng thái dở dang. |

## 5. Vì sao thứ tự thực thi không cố định?

Thứ tự chạy thực tế phụ thuộc nhiều yếu tố:
- Scheduler và chính sách lập lịch.
- Số lõi CPU và tải hệ thống.
- Timer, interrupt và sự kiện đánh thức.
- Thời điểm I/O hoàn tất.
- Cache miss, page fault và tranh chấp bộ nhớ.
- Lock contention và thời gian giữ khóa.
- Runtime task scheduler và event loop.
- Garbage collection, cấp phát và các điểm dừng runtime.
- Độ trễ mạng, database hoặc dịch vụ bên ngoài.

Một thay đổi nhỏ như thêm log, chạy debugger, thay đổi tối ưu hóa hoặc tăng tải có thể làm lịch chạy khác đi. Đó là lý do race condition thường khó tái hiện: lỗi có thể phụ thuộc một interleaving hiếm.

### 5.1. Interleaving

**Interleaving** là thứ tự xen kẽ các bước của nhiều hoạt động. Giả sử hai hoạt động A và B đều có ba bước:

```text
A1: đọc trạng thái
A2: tính giá trị mới
A3: ghi trạng thái

B1: đọc trạng thái
B2: tính giá trị mới
B3: ghi trạng thái
```

Nếu tất cả bước A chạy xong trước B, kết quả có thể khác với lịch A1, B1, A2, B2, A3, B3. Không phải mọi thứ tự xen kẽ đều hợp lệ; khóa, atomic operation, quan hệ happens-before và các ràng buộc khác giới hạn những lịch chạy được phép.

### 5.2. Một lỗi có thể chỉ xuất hiện dưới tải

Khi chỉ có một request, không có hoạt động cạnh tranh nên đường chạy có vẻ ổn định. Khi có nhiều request, thời gian xử lý chồng lấn, cửa sổ race xuất hiện. Tải càng cao có thể làm xác suất interleaving lỗi tăng, nhưng không phải lúc nào cũng tăng tuyến tính.

### 5.3. Log có thể làm thay đổi timing

Ghi log, breakpoint hoặc thêm delay có thể vô tình khiến lỗi biến mất hoặc xuất hiện. Đây là một dạng Heisenbug: hành vi thay đổi khi ta quan sát hoặc thay đổi timing.

Log vẫn hữu ích, nhưng cần kết hợp trace, timestamp, correlation ID, stress test và công cụ phát hiện race. Không nên coi “thêm log thì không còn lỗi” là bằng chứng đã sửa xong.

## 6. Atomicity, visibility và ordering

Để hiểu cách ngăn race, cần phân biệt ba tính chất.

- **Atomicity (tính nguyên tử):** một thao tác được quan sát như một đơn vị không bị xen giữa theo hợp đồng đã định.
- **Visibility (tính hiển thị):** thay đổi của một tác vụ có được tác vụ khác quan sát theo quy tắc đồng bộ hay không.
- **Ordering (thứ tự):** những thao tác nào được bảo đảm xảy ra trước hoặc được quan sát trước những thao tác khác.

Một cơ chế có thể bảo đảm một tính chất mà không tự bảo đảm tất cả các tính chất còn lại.

### 6.1. Atomicity

Một phép tăng bộ đếm thông thường có thể gồm đọc, cộng và ghi. Atomic increment cung cấp một thao tác nguyên tử trên biến hỗ trợ. Nhưng nếu nghiệp vụ cần cập nhật đồng thời hai trường hoặc kiểm tra một điều kiện rồi mới tăng, atomic trên một biến chưa chắc đủ.

### 6.2. Visibility

Một tác vụ ghi dữ liệu vào bộ nhớ rồi đặt cờ báo “ready”. Tác vụ khác thấy cờ nhưng không có quan hệ đồng bộ phù hợp; theo memory model, nó có thể không có bảo đảm quan sát payload đúng như kỳ vọng.

### 6.3. Ordering và happens-before

**Happens-before** là quan hệ thứ tự được memory model hoặc cơ chế đồng bộ xác định giữa các thao tác. Nếu thao tác A happens-before thao tác B, hệ thống phải bảo đảm những hiệu ứng liên quan của A được quan sát theo quy tắc trước B.

```mermaid
sequenceDiagram
    participant A as Tác vụ A
    participant M as Bộ nhớ chung
    participant B as Tác vụ B
    A->>M: Ghi payload
    A->>M: Công bố ready bằng release
    B->>M: Đọc ready bằng acquire
    B->>M: Đọc payload sau khi thấy ready
```

Sơ đồ mô tả mẫu release/acquire ở mức khái niệm. Tên API và bảo đảm cụ thể thay đổi giữa runtime, CPU và memory model. Ý chính là cần một cạnh đồng bộ được công nhận để công bố dữ liệu; chỉ dựa vào thứ tự dòng mã hoặc một biến cờ không đồng bộ có thể không đủ.

### 6.4. Đồng bộ không chỉ là “đợi một chút”

Thêm sleep hoặc delay có thể làm race ít xuất hiện trong một số lần chạy, nhưng không tạo ra bảo đảm atomicity, visibility hoặc ordering. Thời gian chờ không phải giao thức đồng bộ.

## 7. Bảo vệ bất biến bằng critical section

**Critical section** là đoạn thao tác trên trạng thái dùng chung mà hệ thống cần bảo vệ để giữ một hoặc nhiều bất biến.

Một **invariant** là điều kiện phải luôn đúng đối với trạng thái hợp lệ. Ví dụ:
- Số lượng phần tử trong queue không âm và không vượt capacity.
- Tổng số dư của hai tài khoản được cập nhật theo một giao dịch chuyển tiền.
- Nếu trạng thái job là Completed thì kết quả đã được ghi.
- Một connection không thể vừa được trả về pool vừa đang được worker sử dụng.

### 7.1. Mutex

Mutex cho phép một tác vụ giữ quyền truy cập độc quyền trong critical section. Các tác vụ khác cần khóa phải chờ hoặc thử lại theo API.

```text
lock(state_mutex)
    kiểm tra invariant
    cập nhật các trường liên quan
    kiểm tra invariant sau cập nhật
unlock(state_mutex)
```

Mutex chỉ bảo vệ khi mọi đường truy cập liên quan đều tuân thủ cùng giao thức. Nếu một thành phần đọc dữ liệu mà không lấy khóa trong khi thành phần khác đang sửa, invariant vẫn có thể bị quan sát ở trạng thái dở dang.

### 7.2. Phạm vi khóa

Khóa phải bao phủ toàn bộ chuỗi thao tác cần được xem là một đơn vị. Nếu chỉ khóa bước đọc nhưng mở khóa trước bước ghi, lost update vẫn có thể xảy ra.

Ngược lại, giữ khóa quá lâu làm tăng contention và có thể gây deadlock nếu gọi code khác hoặc chờ I/O trong critical section.

### 7.3. Read-write lock

Read-write lock có thể cho phép nhiều reader đồng thời nhưng writer cần quyền độc quyền. Nó phù hợp khi đọc nhiều, ghi ít và chi phí khóa phù hợp. Tuy nhiên, chính sách ưu tiên reader/writer có thể dẫn tới starvation nếu không cân bằng.

### 7.4. Condition variable và semaphore

Condition variable giúp một tác vụ chờ điều kiện trên trạng thái được bảo vệ bởi mutex. Tác vụ phải kiểm tra lại điều kiện trong vòng lặp sau khi thức dậy; tín hiệu không tự bảo đảm điều kiện vẫn đúng khi tác vụ chạy lại.

Semaphore quản lý số lượng quyền hoặc slot. Nó phù hợp với giới hạn tài nguyên như số kết nối đồng thời hoặc số phần tử được phép đưa vào buffer. Cần xác định ai tăng/giảm bộ đếm và tránh mất cân bằng acquire/release.

## 8. Atomic operation và giới hạn của nó

Atomic operation cung cấp thao tác nguyên tử trên một giá trị hoặc cấu trúc được hỗ trợ. Ví dụ:
- Atomic increment/decrement.
- Compare-and-swap (CAS).
- Exchange.
- Atomic load/store với memory ordering xác định.

### 8.1. Compare-and-swap

CAS so sánh giá trị hiện tại với giá trị kỳ vọng; nếu khớp thì thay bằng giá trị mới như một thao tác nguyên tử. Nếu không khớp, caller có thể đọc lại và thử lại.

```text
repeat:
    old = atomic_load(state)
    new = calculate_next(old)
until compare_exchange(state, old, new) succeeds
```

Mẫu này có thể hữu ích cho trạng thái đơn giản. Nhưng vòng retry có thể gây contention hoặc starvation; thuật toán còn phải xem xét ABA problem nếu giá trị thay đổi A → B → A khiến phép so sánh không nhận ra lịch sử trung gian.

### 8.2. Atomic không tự bảo vệ bất biến nhiều trường

Giả sử một đối tượng có trường balance và version. Nếu cần cập nhật cả hai như một giao dịch, atomic trên balance riêng lẻ không bảo đảm version được cập nhật đồng bộ. Có thể cần mutex, transaction, CAS trên một trạng thái gói chung hoặc thiết kế immutable snapshot.

### 8.3. Lock-free không đồng nghĩa không có race

Cấu trúc lock-free vẫn có truy cập đồng thời và cần memory ordering đúng. Nó tránh một số hình thức khóa nhưng có thể khó chứng minh đúng, có retry, contention và lỗi ABA. “Không dùng mutex” không có nghĩa “không cần đồng bộ”.

## 9. Message passing và single-writer

Một cách giảm race là hạn chế chia sẻ mutable state trực tiếp. Thay vì để nhiều tác vụ cùng sửa một cấu trúc, một tác vụ sở hữu cấu trúc và các bên khác gửi thông điệp yêu cầu thay đổi.

### 9.1. Single-writer

Một luồng hoặc actor duy nhất chịu trách nhiệm ghi một vùng trạng thái. Các reader có thể nhận snapshot hoặc gửi yêu cầu đọc. Vì chỉ có một writer, một số loại tranh chấp ghi được loại bỏ.

### 9.2. Message passing

```mermaid
flowchart LR
    A["Producer A"] --> Q["Message queue"]
    B["Producer B"] --> Q
    Q --> W["Single owner / worker"]
    W --> S["Trạng thái dùng chung"]
    W --> R["Kết quả / phản hồi"]
```

Message passing giúp xác định thứ tự xử lý thông điệp trong một queue theo hợp đồng của nó. Tuy nhiên, cần xử lý:
- Queue có giới hạn hay không.
- Thông điệp bị gửi lặp thế nào.
- Thứ tự có được bảo đảm giữa nhiều producer không.
- Worker chết giữa xử lý ra sao.
- Backpressure và retry.
- Thông điệp có chứa bản sao dữ liệu hay tham chiếu dùng chung.

### 9.3. Immutable snapshot

Một thành phần có thể tạo phiên bản trạng thái mới rồi công bố snapshot bất biến. Reader dùng snapshot mà không sửa; writer thay phiên bản hiện tại bằng phiên bản mới theo cơ chế đồng bộ.

Cách này giảm tranh chấp đọc/ghi nhưng có chi phí tạo phiên bản, sao chép hoặc thu hồi phiên bản cũ. Cần đảm bảo reader không còn dùng snapshot cũ trước khi thu hồi nếu runtime không tự quản lý lifetime.

## 10. Race condition ở cấp transaction và dịch vụ

Race không dừng ở bộ nhớ trong một tiến trình. Nhiều request, tiến trình hoặc service có thể cạnh tranh trên cùng một tài nguyên logic.

### 10.1. Lost update trong dữ liệu bền vững

Hai request cùng đọc số lượng tồn kho là 5. Mỗi request muốn trừ 1. Nếu cả hai đọc trước khi một request ghi, cả hai có thể ghi kết quả 4. Kết quả cuối là 4 thay vì 3.

Các cách xử lý:
- Transaction với isolation phù hợp.
- Atomic update ở phía database.
- Optimistic concurrency control bằng version.
- Pessimistic lock khi phù hợp.
- Serialize cập nhật qua một owner duy nhất.

Chỉ dùng mutex trong một tiến trình không bảo vệ được khi nhiều process hoặc service cùng truy cập database.

### 10.2. Optimistic concurrency control

Một bản ghi có thể mang version. Client đọc version v rồi cập nhật với điều kiện version vẫn là v. Nếu một bên khác đã cập nhật, thao tác bị từ chối và caller phải đọc lại hoặc xử lý xung đột.

```text
read record -> value, version = 7
compute updated value
write only if current version is still 7

if version check fails:
    reload and resolve conflict
```

Cơ chế này biến xung đột thành kết quả có thể phát hiện thay vì âm thầm ghi đè. Nó không tự quyết định cách hòa giải nghiệp vụ; ứng dụng cần quy tắc retry hoặc conflict resolution.

### 10.3. Idempotency và xử lý lặp

Trong hệ thống mạng, client có thể timeout sau khi server đã thực hiện thao tác. Khi retry, cùng một yêu cầu có thể được xử lý lần nữa. Idempotency key giúp server nhận diện yêu cầu lặp và trả lại kết quả đã ghi nhận hoặc ngăn thực hiện trùng theo hợp đồng.

Idempotency không thay thế transaction cho mọi tình huống, nhưng rất hữu ích khi không thể biết chắc phản hồi đầu tiên có tới client hay không.

### 10.4. Race giữa nhiều service

Ví dụ một service kiểm tra đơn hàng chưa được thanh toán, service khác cùng lúc đánh dấu đã thanh toán. Nếu không có một nguồn trạng thái có quyền quyết định duy nhất hoặc một thao tác nguyên tử, cả hai có thể phát sinh hành động không tương thích.

Cần xác định:
- Nguồn dữ liệu nào là authoritative?
- Thao tác claim/update có nguyên tử không?
- Có version hoặc fencing token không?
- Retry và message delivery có thể lặp không?
- Có compensation nếu hai tác động đã xảy ra không?

## 11. Deadlock, livelock và starvation liên quan đến race

Các vấn đề này thường xuất hiện cùng lúc trong hệ thống đồng thời, nhưng không phải là cùng một loại lỗi.

- **Deadlock:** các tác vụ chờ nhau theo vòng phụ thuộc và không tiến triển.
- **Livelock:** các tác vụ vẫn hoạt động nhưng liên tục phản ứng/thử lại mà không đạt kết quả hữu ích.
- **Starvation:** một tác vụ liên tục không được cấp tài nguyên cần thiết.
- **Race condition:** kết quả phụ thuộc vào thứ tự hoặc timing của các hoạt động.

### 11.1. Deadlock do thứ tự khóa

```mermaid
flowchart LR
    A["Tác vụ A giữ Lock 1"] -->|"chờ"| L2["Lock 2"]
    B["Tác vụ B giữ Lock 2"] -->|"chờ"| L1["Lock 1"]
    L1 --> A
    L2 --> B
```

Có thể giảm deadlock bằng thứ tự khóa toàn cục, giảm số khóa giữ đồng thời, tránh chờ I/O khi đang giữ khóa và dùng timeout có chính sách phục hồi. Timeout không tự sửa bất biến; sau timeout phải biết cách rollback hoặc tiếp tục an toàn.

### 11.2. Race khi retry

Nếu hai tác vụ cùng thất bại rồi retry ngay theo cùng một nhịp, chúng có thể tiếp tục va chạm. Backoff ngẫu nhiên hoặc điều phối retry có thể giảm va chạm, nhưng phải kết hợp với thao tác nguyên tử và idempotency; chỉ delay không bảo đảm tính đúng.

## 12. Cách phòng ngừa race condition

Không có một cơ chế duy nhất phù hợp mọi loại trạng thái. Bắt đầu bằng việc xác định bất biến và quyền sở hữu.

### 12.1. Giảm chia sẻ mutable state

- Dùng dữ liệu bất biến sau khi công bố.
- Chia trạng thái theo owner hoặc partition.
- Ưu tiên single-writer nếu phù hợp.
- Dùng message passing thay cho nhiều bên sửa trực tiếp.
- Dùng thread-local hoặc request-local state cho dữ liệu không cần chia sẻ.
- Tạo snapshot thay vì cho reader truy cập cấu trúc đang thay đổi.

### 12.2. Đồng bộ đúng phạm vi

- Khóa toàn bộ chuỗi thao tác cần atomic.
- Dùng atomic operation khi thao tác và memory order phù hợp.
- Bảo vệ tất cả đường đọc/ghi liên quan bằng cùng một giao thức.
- Giữ critical section ngắn nhưng không mở khóa trước khi invariant được khôi phục.
- Quy định thứ tự khóa để giảm deadlock.
- Không gọi code tùy ý hoặc chờ I/O lâu khi giữ khóa nếu có thể tránh.

### 12.3. Thiết kế thao tác nguyên tử ở cấp hệ thống

Một thao tác nghiệp vụ gồm nhiều bước có thể cần transaction hoặc API cung cấp check-and-set nguyên tử. Ví dụ, thay vì “đọc trạng thái rồi cập nhật”, dùng một lệnh cập nhật có điều kiện ở nơi lưu trạng thái.

### 12.4. Ownership và vòng đời

- Xác định ai sở hữu tài nguyên.
- Ngăn owner thu hồi khi borrower còn sử dụng.
- Dừng nhận thao tác mới trước shutdown.
- Chờ task/callback kết thúc trước khi đóng resource.
- Dùng generation hoặc version để phát hiện tham chiếu/trạng thái cũ.
- Có quy tắc retry, cancellation và cleanup rõ.

### 12.5. Bảng lựa chọn nhanh

| Vấn đề | Cơ chế thường cân nhắc |
| --- | --- |
| Nhiều luồng tăng một bộ đếm | Atomic increment hoặc mutex. |
| Nhiều trường phải đổi cùng nhau | Mutex, transaction hoặc atomic trên trạng thái gói phù hợp. |
| Nhiều producer cập nhật một cấu trúc | Queue và single-writer, hoặc khóa bảo vệ cấu trúc. |
| Kiểm tra rồi chiếm tài nguyên | Atomic claim, lock hoặc API check-and-act. |
| Nhiều request cập nhật bản ghi | Transaction, conditional update, version/CAS. |
| Tác vụ có thể được giao lặp | Idempotency key và deduplication. |
| Đóng tài nguyên có borrower | Stop new work, drain, await/join, rồi close. |
| Đọc nhiều, ghi ít | Immutable snapshot hoặc read-write lock. |

## 13. Kiểm thử và phát hiện race condition

Race condition khó kiểm thử vì kết quả phụ thuộc lịch chạy. Một bài test chạy một lần thành công không chứng minh hệ thống không có race.

### 13.1. Stress test

Chạy nhiều hoạt động đồng thời với số lượng và timing khác nhau:
- Tăng số worker hoặc request.
- Thay đổi độ trễ giữa các bước.
- Lặp lại cùng workload nhiều lần.
- Dùng dữ liệu biên và trạng thái cạnh tranh.
- Kiểm tra invariant sau mỗi lượt chạy.

Stress test có thể làm tăng khả năng lộ race nhưng không bảo đảm tái hiện mọi interleaving.

### 13.2. Deterministic scheduling và fault injection

Nếu runtime hoặc test harness hỗ trợ, có thể điều khiển điểm chuyển tác vụ hoặc chèn barrier để ép một interleaving cụ thể.

Ví dụ muốn tái hiện lost update:
1. Cho A đọc giá trị.
2. Dừng A tại barrier.
3. Cho B đọc cùng giá trị.
4. Cho A và B lần lượt ghi.
5. Kiểm tra kết quả và invariant.

Fault injection có thể chèn timeout, delay, lỗi mạng, hủy task hoặc lỗi sau một bước cập nhật để kiểm tra đường phục hồi.

### 13.3. Race detector và công cụ phân tích

Một số công cụ có thể phát hiện truy cập bộ nhớ xung đột, data race, lock misuse hoặc luồng chờ bất thường. Phạm vi hỗ trợ phụ thuộc runtime, compiler, nền tảng và loại mã.

Công cụ phát hiện data race không nhất thiết phát hiện mọi race condition nghiệp vụ như double processing qua nhiều service. Cần kết hợp:
- Race detector.
- Thread/task sanitizer hoặc công cụ tương đương.
- Lock-order checker.
- Transaction conflict logs.
- Distributed tracing và correlation ID.
- Heap/resource metrics.
- Kiểm tra invariant ở cấp ứng dụng.

### 13.4. Log và trace

Ghi nhận:
- Request/job ID.
- Worker/task ID.
- Version trước và sau cập nhật.
- Thời điểm claim, commit, retry và release.
- Chủ sở hữu tài nguyên.
- Kết quả lock/transaction.
- Cancellation và timeout state.

Timestamp riêng lẻ không luôn đủ để chứng minh thứ tự nhân quả giữa nhiều máy. Distributed tracing có trace/span relationship và correlation ID giúp phân tích đường đi, nhưng cũng cần hiểu clock skew và độ trễ truyền.

### 13.5. Kiểm tra invariant thay vì chỉ so sánh output

Một hệ thống có thể cho output đúng trong phần lớn lần chạy nhưng vẫn vi phạm invariant ở một thời điểm trung gian. Ví dụ tổng số dư phải được bảo toàn trong một chuyển khoản; một job không thể đồng thời ở hai trạng thái terminal; một resource không thể được release khi borrower còn hoạt động.

Kiểm tra invariant tại các điểm chuyển trạng thái thường giúp phát hiện lỗi sớm hơn.

## 14. Ví dụ tổng hợp: queue công việc và cập nhật trạng thái

Giả sử hai worker cùng lấy công việc từ một queue và cập nhật trạng thái job trong kho dữ liệu.

### 14.1. Thiết kế có race

```text
Worker A:
    đọc job.status
    nếu status == "queued":
        xử lý job
        ghi status = "completed"

Worker B:
    đọc job.status
    nếu status == "queued":
        xử lý job
        ghi status = "completed"
```

Nếu cả hai cùng đọc queued trước khi một worker ghi completed, cả hai đều xử lý. Dù trạng thái cuối cùng là completed, side effect có thể đã chạy hai lần.

### 14.2. Claim nguyên tử

Có thể thay bằng thao tác claim có điều kiện:

```text
claim job only if status == "queued"

if claim succeeds:
    process job
    commit result and completed status
else:
    another worker owns the job
```

Claim phải được thực hiện nguyên tử ở nguồn trạng thái có thẩm quyền. Nếu worker chết sau claim, cần lease/timeout hoặc cơ chế phục hồi để job không bị giữ mãi.

### 14.3. Idempotency cho side effect

Nếu xử lý job gọi dịch vụ thanh toán hoặc gửi thông báo, claim một lần chưa chắc đủ. Worker có thể thực hiện side effect rồi chết trước khi ghi trạng thái completed. Khi retry, side effect có thể lặp.

Dùng idempotency key hoặc transaction/outbox pattern phù hợp có thể giúp hệ thống nhận diện thao tác đã được thực hiện. Cần xác định ranh giới giao dịch và nguồn dữ liệu authoritative; không có một kỹ thuật duy nhất bảo đảm exactly-once cho mọi hệ thống phân tán.

### 14.4. Trạng thái và quyền sở hữu

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Claimed: claim nguyên tử
    Claimed --> Completed: xử lý và commit
    Claimed --> Retryable: lỗi có thể thử lại
    Retryable --> Queued: hết lease / được requeue
    Claimed --> Failed: lỗi cuối cùng
    Completed --> [*]
    Failed --> [*]
```

State machine làm rõ chuyển trạng thái hợp lệ. Mỗi cạnh cần một thao tác có quyền quyết định duy nhất hoặc kiểm tra version để tránh hai worker cùng thực hiện chuyển trạng thái không tương thích.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Race chỉ xảy ra khi hai thread chạy trên hai lõi." | Interleaving trên một lõi cũng có thể tạo race. |
| "Race condition và data race là một." | Data race là một dạng xung đột truy cập bộ nhớ; race condition rộng hơn, gồm cả lỗi nghiệp vụ và tài nguyên. |
| "Một lần chạy đúng nghĩa là không có race." | Lịch chạy khác có thể làm lỗi xuất hiện; cần kiểm thử và phân tích đồng bộ. |
| "Thêm sleep sẽ sửa race." | Delay chỉ thay đổi timing, không tạo bảo đảm đồng bộ. |
| "Atomic cho mọi biến là đủ." | Atomic trên từng biến không tự bảo vệ invariant gồm nhiều trường hoặc nhiều bước. |
| "Mutex chỉ cần khóa lúc ghi." | Nếu reader cần thấy trạng thái nhất quán, mọi truy cập liên quan phải theo cùng giao thức. |
| "Dùng lock-free thì không có race." | Lock-free vẫn cần atomicity, memory ordering và thuật toán đúng. |
| "Một mutex trong process bảo vệ database khỏi mọi process khác." | Mutex cục bộ không điều phối các process/service khác nếu chúng không dùng chung giao thức khóa. |
| "Không nhận được phản hồi nghĩa là server chưa xử lý." | Server có thể đã commit rồi nhưng phản hồi bị mất; retry cần idempotency hoặc tra cứu trạng thái. |
| "Kết quả cuối đúng thì không có race." | Side effect có thể bị lặp hoặc trạng thái trung gian đã vi phạm invariant. |
| "Race detector phát hiện mọi race condition." | Nhiều công cụ tập trung vào data race; lỗi nghiệp vụ và distributed race cần kiểm tra riêng. |
| "Event loop đơn luồng không thể có race." | Callback, reentrancy, async continuation và trạng thái bên ngoài vẫn có thể tạo race condition. |

## 16. Bài tập tự kiểm tra

### Bài 1. Lost update

Hai worker cùng tăng bộ đếm từ 20 lên 21 bằng chuỗi đọc-tính-ghi.

- Hãy viết một interleaving khiến một lượt tăng bị mất.
- Nêu hai cách sửa.
- Khi nào atomic increment đủ và khi nào cần mutex?

**Gợi ý:** Cả hai đọc 20 rồi cùng ghi 21. Atomic increment đủ nếu chỉ cập nhật độc lập một bộ đếm; mutex cần thiết nếu phép tăng là một phần của invariant nhiều trường.

### Bài 2. Check-then-act

Một dịch vụ kiểm tra file tồn tại rồi mở file để ghi.

- Trạng thái nào có thể đổi giữa hai bước?
- Vì sao đây là TOCTOU?
- Cần dùng kiểu API hoặc giao thức nào để giảm cửa sổ race?

**Gợi ý:** File hoặc đường dẫn có thể bị thay thế sau kiểm tra. Dùng thao tác mở với cờ/điều kiện nguyên tử phù hợp, handle ổn định và kiểm tra quyền trên chính đối tượng đã mở.

### Bài 3. Race condition nhưng không phải data race

Hai request cùng kiểm tra số lượng tồn kho trong database rồi cùng tạo đơn hàng. Giả sử database xử lý từng truy vấn hợp lệ.

- Vì sao vẫn có thể oversell?
- Cơ chế đồng bộ nào nên đặt ở đâu?
- Vì sao mutex trong một instance service chưa đủ nếu có nhiều instance?

**Gợi ý:** Cả hai đọc cùng snapshot trước khi cập nhật. Dùng transaction/isolation, conditional update hoặc lock ở database; mutex cục bộ không điều phối instance khác.

### Bài 4. Publication race

Một task tạo object, gán các trường rồi đưa tham chiếu vào registry. Một task khác đọc registry đồng thời.

- Điều gì xảy ra nếu object được công bố trước khi khởi tạo xong?
- Cần bảo đảm nào giữa writer và reader?
- Nêu một cách thiết kế giảm rủi ro.

**Gợi ý:** Reader có thể thấy trạng thái dở dang hoặc không thấy các ghi theo memory model. Khởi tạo hoàn chỉnh rồi công bố qua mutex hoặc release/acquire; có thể dùng immutable object.

### Bài 5. Double processing sau timeout

Client gửi yêu cầu tạo giao dịch. Server xử lý thành công nhưng phản hồi bị mất; client gửi lại.

- Vì sao retry có thể tạo giao dịch hai lần?
- Idempotency key giải quyết phần nào?
- Cần lưu trạng thái nào để trả kết quả nhất quán?

**Gợi ý:** Client không biết thao tác đầu đã commit. Server lưu key cùng kết quả/transaction trong một ranh giới bền vững và trả lại kết quả cũ khi nhận key lặp.

### Bài 6. Đóng tài nguyên trong lúc sử dụng

Một worker đóng socket khi worker khác đang gửi dữ liệu.

- Race xảy ra giữa những hành động nào?
- Cần xác định owner và borrower ra sao?
- Trình tự shutdown an toàn gồm những bước nào?

**Gợi ý:** Close và send có thể xen kẽ. Ngăn thao tác mới, chờ send đang chạy kết thúc hoặc hủy có kiểm soát, rồi close một lần theo owner.

### Bài 7. Kiểm thử interleaving

Một race chỉ xuất hiện một lần trong vài nghìn lần chạy stress test.

- Vì sao tăng số lần chạy có thể vẫn không tìm ra lỗi?
- Barrier hoặc deterministic scheduler giúp gì?
- Ngoài output, nên kiểm tra invariant nào?

**Gợi ý:** Interleaving lỗi có thể hiếm. Điều khiển điểm dừng giúp ép thứ tự cụ thể; kiểm tra invariant như không mất cập nhật, không xử lý job hai lần, không release khi còn borrower.

## Ghi nhớ

- **Race condition** xuất hiện khi kết quả hoặc hành vi phụ thuộc thứ tự/thời điểm tương tác giữa các hoạt động.
- Concurrency có thể tạo interleaving ngay trên một lõi; parallelism làm các hoạt động chạy cùng lúc trên nhiều tài nguyên xử lý.
- **Data race** là một trường hợp cụ thể liên quan tới truy cập bộ nhớ xung đột thiếu đồng bộ theo memory model; race condition rộng hơn.
- Lost update, check-then-act, TOCTOU, double processing, publication race và close/use race là các dạng lỗi thường gặp.
- Atomicity, visibility và ordering là những bảo đảm khác nhau; cần cơ chế đồng bộ và happens-before phù hợp.
- Mutex bảo vệ critical section khi mọi đường truy cập tuân thủ cùng giao thức; atomic operation trên một biến không tự bảo vệ invariant phức hợp.
- Message passing, single-writer, immutable snapshot, transaction, version/CAS và idempotency có thể giảm race ở các lớp khác nhau.
- Delay hoặc sleep không thay thế đồng bộ; stress test không chứng minh mọi interleaving đều an toàn.
- Phân tích race cần xem cả bộ nhớ, scheduler, task, tài nguyên hệ thống, database và giao tiếp giữa service.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
